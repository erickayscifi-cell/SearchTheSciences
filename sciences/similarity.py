"""Find verbatim and near-duplicate text across a folder of papers, and sort copying from shared boilerplate.

    python -m sciences.similarity corpus/food_deserts --report reports/food_deserts

Method
  1. Clean each text (fix hyphenation, drop the reference list).
  2. Verbatim: shared 8-word shingles, merged into maximal passages per paper pair.
  3. Near-duplicate sentences: TF-IDF (word 1-2 grams) cosine >= 0.75 between sentences of different papers.
  4. Each match is labelled: boilerplate (licence, funding, COI...), citation (reference-like),
     stock (the same sentence appears in 4+ papers: commonly parroted definition or claim), or text.
  5. Pairs are scored on "text" matches only, and checked for shared authors / same work.
"""
import argparse, collections, csv, json, re
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

K = 8                 # shingle size (words)
MIN_PASSAGE = 12      # min words for a verbatim passage
SIM = 0.75            # near-duplicate sentence threshold
PARA = 0.5           # looser threshold for "same claim, reworded" (parroting)
STOCK_DOCS = 4        # a sentence/passage shared by this many papers is "stock"

BOILER = re.compile(r"creative commons|licen[cs]e|copyright|conflicts? of interest|competing interest|funding|"
                    r"grant (no|number)|author contributions|data availability|acknowledg|institutional review board|"
                    r"informed consent|publisher'?s note|mdpi|open access article|distributed under|"
                    r"permits unrestricted|declare(s)? (that )?(they have )?no|supplementary|"
                    r"thesis|dissertation|in partial fulfillment|all rights reserved|doi\.org|https?://|brought to you for free|"
                    r"accepted for inclusion|authorized administrator|agecon|follow this and additional works|"
                    r"original signatures|credit authorship|prisma|statistical analys[ie]s were (performed|conducted)|"
                    r"\b(sas|stata|spss|arcgis|r) (software|version|statistical)|to the best of our knowledge|"
                    r"this (study|research) (was|has been) (approved|supported)", re.I)
CITE = re.compile(r"et al\.?|\(\d{4}[a-z]?\)|\b(19|20)\d{2}[a-z]?\b.*\b(19|20)\d{2}[a-z]?\b|vol\.|pp\.|journal of", re.I)
REFLIKE = re.compile(r"^[a-z]+ [a-z]( [a-z])? (19|20)\d{2}|\b(19|20)\d{2} [a-z]|(journal|health|nutrition|studies|review|"
                     r"medicine|sociology|research|policy|geography|planning)( \d+){1,4}$|^(19|20)\d{2}\b")
REFHEAD = re.compile(r"(?:^|\n)\s*(?:\d+\.?\s*)?(references?( cited)?|bibliography|works cited|literature cited|reference list|sources)\s*[:\n]", re.I)


def clean(text):
    m = list(REFHEAD.finditer(text))
    if m and m[-1].start() > 0.4 * len(text):
        text = text[:m[-1].start()]
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    text = re.sub(r"\[[\d,\s–-]+\]", " ", text)           # numeric citation brackets
    return re.sub(r"\s+", " ", text).strip()


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if len(s.split()) >= 12 and len(s) < 1500]


def label(s, ndocs):
    if BOILER.search(s):
        return "boilerplate"
    if REFLIKE.search(s):
        return "citation"
    if len(CITE.findall(s)) >= 2 or (s.count(";") >= 3 and CITE.search(s)):
        return "citation"
    if ndocs >= STOCK_DOCS:
        return "stock"
    return "text"


def verbatim(docs):
    """Return {(a,b): [passage words...]} of maximal shared runs >= MIN_PASSAGE words."""
    shingle_docs = collections.defaultdict(set)
    toks = {d: words(t) for d, t in docs.items()}
    for d, w in toks.items():
        for i in range(len(w) - K + 1):
            shingle_docs[" ".join(w[i:i + K])].add(d)
    shared = {s: ds for s, ds in shingle_docs.items() if len(ds) > 1}
    pairs = collections.defaultdict(list)
    for a, w in toks.items():
        # walk paper a, for each partner b extend runs of consecutive shared shingles
        run = collections.defaultdict(lambda: None)
        for i in range(len(w) - K + 1):
            ds = shared.get(" ".join(w[i:i + K]), ())
            for b in list(run):
                if b not in ds:
                    s = run.pop(b)
                    if i - 1 + K - s >= MIN_PASSAGE and a < b:
                        pairs[(a, b)].append((s, i - 1 + K))
            for b in ds:
                if b != a and b not in run:
                    run[b] = i
        for b, s in run.items():
            if len(w) - s >= MIN_PASSAGE and a < b:
                pairs[(a, b)].append((s, len(w)))
    out = {}
    for (a, b), spans in pairs.items():
        out[(a, b)] = [" ".join(toks[a][s:e]) for s, e in spans]
    return out, shingle_docs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("--report", required=True)
    a = ap.parse_args()
    folder, rep = Path(a.folder), Path(a.report); rep.mkdir(parents=True, exist_ok=True)
    meta = {p["id"]: p for p in json.loads((folder / "index.json").read_text())}
    docs = {d: clean((folder / f"{d}.txt").read_text(encoding="utf-8")) for d in meta}
    nwords = {d: len(words(t)) for d, t in docs.items()}

    # ---- verbatim passages
    passages, shingle_docs = verbatim(docs)
    vrows = []
    for (x, y), ps in passages.items():
        for p in ps:
            sh = [" ".join(p.split()[i:i + K]) for i in range(0, len(p.split()) - K + 1, K)]
            nd = max(len(shingle_docs.get(s, ())) for s in sh) if sh else 2
            vrows.append(dict(a=x, b=y, words=len(p.split()), ndocs=nd, kind=label(p, nd), text=p))

    # ---- near-duplicate sentences
    sents, owner = [], []
    for d, t in docs.items():
        for s in sentences(t):
            sents.append(s); owner.append(d)
    owner = np.array(owner)
    X = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, stop_words="english").fit_transform(sents)
    srows, sent_docs = [], collections.defaultdict(set)
    hits = []
    for i0 in range(0, X.shape[0], 2000):
        S = (X[i0:i0 + 2000] @ X.T).tocoo()
        for i, j, v in zip(S.row + i0, S.col, S.data):
            if i < j and v >= SIM and owner[i] != owner[j]:
                hits.append((i, j, v))
                sent_docs[i].add(owner[j]); sent_docs[j].add(owner[i])
    for i, j, v in hits:
        nd = len(sent_docs[i] | {owner[i]})
        srows.append(dict(a=owner[i], b=owner[j], sim=round(float(v), 3), ndocs=nd,
                          kind=label(sents[i] + " " + sents[j], nd), sent_a=sents[i], sent_b=sents[j]))

    # ---- pair scores on "text" matches only
    pair = collections.defaultdict(lambda: dict(verb_words=0, verb_all=0, near=0, longest=0))
    for r in vrows:
        k = tuple(sorted((r["a"], r["b"]))); pair[k]["verb_all"] += r["words"]
        if r["kind"] == "text":
            pair[k]["verb_words"] += r["words"]; pair[k]["longest"] = max(pair[k]["longest"], r["words"])
    for r in srows:
        if r["kind"] == "text":
            pair[tuple(sorted((r["a"], r["b"])))]["near"] += 1

    def surnames(d):
        return {re.split(r"[ ,]", n.strip())[0].lower() for n in meta[d].get("authors") or [] if n and n.strip()}

    prow = []
    for (x, y), s in pair.items():
        share = s["verb_all"] / min(nwords[x], nwords[y])
        same_auth = sorted(surnames(x) & surnames(y))
        if share > 0.4:
            verdict = "same work (version/duplicate record)"
        elif s["longest"] >= 40 or s["verb_words"] >= 150:
            verdict = "likely copying" + (" (text recycling: shared authors)" if same_auth else "")
        elif s["verb_words"] >= 40 or s["near"] >= 3:
            verdict = "some reuse / close paraphrase" + (" (shared authors)" if same_auth else "")
        else:
            continue
        prow.append(dict(a=x, b=y, verdict=verdict, verbatim_words=s["verb_words"], longest=s["longest"],
                         near_sents=s["near"], share_of_shorter=round(share, 3), shared_authors=";".join(same_auth),
                         title_a=meta[x]["title"], title_b=meta[y]["title"],
                         year_a=meta[x].get("year"), year_b=meta[y].get("year")))
    prow.sort(key=lambda r: (-r["verbatim_words"], -r["near_sents"]))

    # parroting: sentences whose claim recurs (reworded, sim >= PARA) across many papers
    reach = collections.defaultdict(set)
    for i0 in range(0, X.shape[0], 2000):
        S = (X[i0:i0 + 2000] @ X.T).tocoo()
        for i, j, v in zip(S.row + i0, S.col, S.data):
            if v >= PARA and owner[i] != owner[j]:
                reach[i].add(owner[j])
    cand = sorted(((len(ds) + 1, i) for i, ds in reach.items()
                   if len(ds) + 1 >= 3 and not BOILER.search(sents[i])), reverse=True)
    stock_top, used = [], []
    for n, i in cand:
        if any((X[i] @ X[k].T).toarray()[0, 0] >= PARA for k in used):
            continue
        used.append(i)
        stock_top.append(dict(papers=n, sentence=sents[i], from_paper=owner[i],
                              also_in=sorted(reach[i])))
        if len(stock_top) >= 60:
            break

    for name, rows in (("pairs.csv", prow), ("verbatim_passages.csv", vrows), ("near_sentences.csv", srows)):
        if rows:
            with open(rep / name, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    json.dump(stock_top, open(rep / "parroted_claims.json", "w"), indent=1)

    kinds_v = collections.Counter(r["kind"] for r in vrows)
    kinds_s = collections.Counter(r["kind"] for r in srows)
    print(f"{len(docs)} papers, {len(sents)} sentences")
    print("verbatim passages by kind:", dict(kinds_v))
    print("near-duplicate sentence pairs by kind:", dict(kinds_s))
    print(collections.Counter(r["verdict"] for r in prow))


if __name__ == "__main__":
    main()
