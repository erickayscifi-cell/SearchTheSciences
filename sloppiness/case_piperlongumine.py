"""Case study B: the piperlongumine literature after the retraction of Raj et al., Nature 2011
(doi 10.1038/nature10167, "Selective killing of cancer cells by a small molecule targeting the
stress response to ROS"; retracted 2018 for data/image concerns, per Retraction Watch).

Checks (numbers refer to the food-desert plan):
 1 echo chamber: how much of the piperlongumine literature cites the retracted paper, and which
   sources the field leans on most
 2 claim drift: sentences claiming piperlongumine is *selective* for cancer cells, in PMC full
   text of 2019+ papers: firm vs hedged vs critical, and whether they cite the retracted paper
 3 retractions: retracted works anywhere in the corpus' reference lists
 4 stats: statcheck-style recomputation (reuses analyze_fulltext.py)
 6 spin: abstracts that claim selectivity vs whether the paper tested any normal/non-cancer cells
"""
import collections, html, json, os, re, sys, time
import requests
from retracted_citations import get, KEY
import analyze_fulltext as AF

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "piperlongumine"); OUT = os.path.join(HERE, "results")
os.makedirs(DATA, exist_ok=True)
TARGET = "https://openalex.org/W2010023860"
RETRACTED_YEAR = 2018
NCBI = os.environ.get("NCBI_API_KEY", "")
SEL = "id,doi,title,publication_year,type,is_retracted,ids,referenced_works,cited_by_count,primary_location,abstract_inverted_index"


def all_pages(filt):
    out, cur = [], "*"
    while cur:
        d = get("https://api.openalex.org/works", filter=filt, per_page=200, cursor=cur, select=SEL, api_key=KEY)
        out += d["results"]; cur = d["meta"].get("next_cursor") if d["results"] else None
    return out


def abstract(w):
    inv = w.get("abstract_inverted_index") or {}
    pos = sorted((p, t) for t, ps in inv.items() for p in ps)
    return " ".join(t for _, t in pos)


def fetch_pmc(pmcids):
    todo = [p for p in pmcids if not os.path.exists(os.path.join(DATA, p + ".xml"))]
    for i in range(0, len(todo), 40):
        r = requests.post("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                          data={"db": "pmc", "id": ",".join(todo[i:i + 40]), "api_key": NCBI}, timeout=120)
        for p in r.text.split("<article ")[1:]:
            body = "<article " + p.split("</article>")[0] + "</article>"
            m = re.search(r'<article-id pub-id-type="(?:pmc|pmcid)">(?:PMC)?(\d+)</article-id>', body)
            if m: open(os.path.join(DATA, m.group(1) + ".xml"), "w").write(body)
        time.sleep(0.2)


SELECTIVE = re.compile(r"[^.]*\b(?:selective(?:ly)?|preferential(?:ly)?|specifically)\b[^.]*\b(?:cancer|tumou?r)[^.]*\b(?:normal|non-?(?:cancer|tumou?r|malignant|transformed))[^.]*\.", re.I)
HEDGE = re.compile(r"\b(?:may|might|could|suggest|reported|has been reported|was reported|appears?|potential(?:ly)?|proposed|claimed)\b", re.I)
CRITICAL = re.compile(r"retract|could not (?:be )?(?:reproduc|replicat)|fail(?:ed)? to (?:reproduc|replicat)|controvers|not (?:been )?(?:reproduc|replicat)", re.I)
NORMAL_TEST = re.compile(r"\b(?:normal|non-?(?:cancerous|tumou?rigenic|malignant|transformed)|healthy)\s+(?:human\s+)?(?:cells?|fibroblasts?|epithelial|hepatocytes?|cell lines?|keratinocytes?|PBMCs?|lymphocytes?)|\b(?:MCF-?10A|HEK-?293T?|BJ fibroblasts?|IMR-?90|WI-?38|HUVECs?|L-?02|GES-?1|HaCaT|RWPE-?1|BEAS-?2B|NHBE|MRC-?5)\b", re.I)


def main():
    cache = os.path.join(DATA, "corpus.json")
    corpus = json.load(open(cache)) if os.path.exists(cache) else all_pages("title_and_abstract.search:piperlongumine,publication_year:2012-2026")
    json.dump(corpus, open(cache, "w"))
    arts = [w for w in corpus if w["type"] in ("article", "review")]
    res = {"corpus": len(arts)}

    # 1 echo chamber
    cites_t = lambda w: TARGET in (w.get("referenced_works") or [])
    yr = collections.defaultdict(lambda: [0, 0])
    for w in arts:
        yr[w["publication_year"]][0] += 1; yr[w["publication_year"]][1] += cites_t(w)
    res["share_citing_retracted_by_year"] = {y: f"{c}/{n}" for y, (n, c) in sorted(yr.items())}
    pre = [w for w in arts if w["publication_year"] <= RETRACTED_YEAR]
    post = [w for w in arts if w["publication_year"] >= RETRACTED_YEAR + 2]
    res["pct_citing_pre"] = 100 * sum(map(cites_t, pre)) / len(pre)
    res["pct_citing_post2020"] = 100 * sum(map(cites_t, post)) / len(post)
    refc = collections.Counter(r for w in arts for r in set(w.get("referenced_works") or []))
    top = refc.most_common(12)
    meta = {}
    ids = [r.split("/")[-1] for r, _ in top]
    d = get("https://api.openalex.org/works", filter="openalex:" + "|".join(ids), per_page=50,
            select="id,title,publication_year,is_retracted", api_key=KEY)
    for x in d["results"]: meta[x["id"]] = x
    res["top_sources"] = [{"pct_of_corpus": round(100 * n / len(arts), 1), "title": meta.get(r, {}).get("title"),
                           "year": meta.get(r, {}).get("publication_year"), "retracted": meta.get(r, {}).get("is_retracted")} for r, n in top]

    # 3 retracted references anywhere in the corpus
    allrefs = sorted({r for w in arts for r in (w.get("referenced_works") or [])})
    retr = set()
    for i in range(0, len(allrefs), 50):
        d = get("https://api.openalex.org/works", filter="is_retracted:true,openalex:" + "|".join(r.split("/")[-1] for r in allrefs[i:i + 50]),
                per_page=50, select="id", api_key=KEY)
        retr |= {x["id"] for x in d["results"]}
    with_ret = [w for w in post if set(w.get("referenced_works") or []) & retr]
    res["retracted_refs_distinct"] = len(retr)
    res["pct_post2020_citing_any_retracted"] = 100 * len(with_ret) / len(post)
    res["corpus_papers_retracted"] = sum(w["is_retracted"] for w in arts)

    # full text for 2019+ papers
    pmc = {}
    for w in arts:
        p = (w["ids"].get("pmcid") or "").rstrip("/").split("/")[-1].replace("PMC", "")
        if p: pmc[p] = w
    fetch_pmc(list(pmc))
    drift = collections.Counter(); examples = []; stat = collections.Counter(); spin = collections.Counter()
    for p, w in pmc.items():
        f = os.path.join(DATA, p + ".xml")
        if not os.path.exists(f): continue
        xml = open(f).read()
        body, _ = AF.text_of(xml)
        if len(body) < 2000: continue
        # 4 stats
        r = AF.analyze(f)
        stat["papers"] += 1; stat["with_tests"] += bool(r["tests"]); stat["tests"] += len(r["tests"])
        stat["inconsistent"] += sum(not t["ok"] for t in r["tests"]); stat["gross"] += sum(t["gross"] for t in r["tests"])
        # 6 spin
        ab = abstract(w)
        claims_sel = bool(re.search(r"\bselective(?:ly)?\b|\bpreferential(?:ly)?\b|without (?:affecting|harming|toxicity to) normal|sparing normal|not (?:toxic|affect\w*) (?:to )?normal", ab, re.I))
        tested = bool(NORMAL_TEST.search(body))
        if w["publication_year"] >= 2019 and w["type"] == "article":
            spin["articles"] += 1; spin["abstract_claims_selective"] += claims_sel
            spin["claims_selective_no_normal_cells_in_text"] += claims_sel and not tested
        # 2 claim drift (2019+)
        if w["publication_year"] < 2019: continue
        rid = None
        for m in re.finditer(r'<ref id="([^"]+)">(.*?)</ref>', xml, re.S):
            if "nature10167" in m.group(2).lower() or "selective killing of cancer cells by a small molecule" in m.group(2).lower():
                rid = m.group(1)
        sents = SELECTIVE.findall(body)
        if not sents: continue
        drift["papers_with_selectivity_claim"] += 1
        firm = [s for s in sents if not HEDGE.search(s) and not CRITICAL.search(s)]
        drift["papers_firm"] += bool(firm); drift["papers_critical"] += any(CRITICAL.search(s) for s in sents)
        drift["papers_cite_retracted_paper"] += bool(rid)
        if rid:
            cs = [html.unescape(re.sub("<[^>]+>", "", m.group(0))) for m in re.finditer(r'[^.]{0,300}rid="[^"]*\b' + re.escape(rid) + r'\b[^"]*"[^.]{0,150}', xml.split("<body", 1)[-1])]
            drift["retracted_cited_and_noted"] += any(CRITICAL.search(c) for c in cs)
            examples.append({"pmcid": "PMC" + p, "year": w["publication_year"], "cites_retracted_as": [re.sub(r"\s+", " ", c)[:300] for c in cs[:2]]})
    res["claim_drift_2019plus"] = dict(drift); res["stats"] = dict(stat); res["spin_2019plus"] = dict(spin)
    json.dump({"summary": res, "retracted_citation_contexts": examples}, open(os.path.join(OUT, "case_piperlongumine.json"), "w"), indent=1)
    print(json.dumps(res, indent=1, default=str))
    for e in examples[:8]: print(e)


if __name__ == "__main__":
    main()
