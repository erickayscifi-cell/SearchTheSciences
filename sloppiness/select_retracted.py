"""Pick the most-cited papers retracted for data/image/results problems and auto-build a claim
pattern from each title. Writes data/chains_cases.json for long_chains.py batch mode.

Claim pattern: the 4 rarest content words of the title (rarity = how few of ~87k highly cited
titles contain the word); a sentence must contain at least 2 of them (word stems).
"""
import collections, csv, json, os, re, sys
from retracted_citations import get, KEY

HERE = os.path.dirname(os.path.abspath(__file__))
RW = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rw/rw.csv"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100
csv.field_size_limit(10**9)
DATA_REASONS = ("Data", "Image", "Results Not Reproducible", "Unreliable Results", "Error in Results",
                "Error in Analyses", "Concerns/Issues about Results")
STOP = set("""a an the of in on for to and or by with from via as at into is are be its their this that these those
using use used based study studies analysis new role effect effects novel human mice mouse rat cells cell
cancer patients patient associated association during through after between among within against than
regulates regulation induced induces mediated dependent promotes inhibits expression activity function
level levels model models high low increased decreased reduced potential identification evidence response
treatment therapy disease role pathway signaling signalling factor protein gene genes clinical risk""".split())


def stem(w): return w[:7]


def main():
    rw = {}
    for r in csv.DictReader(open(RW, encoding="utf-8", errors="ignore")):
        if "Retraction" not in r["RetractionNature"]: continue
        d = r["OriginalPaperDOI"].lower().strip()
        if d and any(k in r["Reason"] for k in DATA_REASONS) and "Review" not in r["ArticleType"]:
            rw[d] = {"year": int(r["RetractionDate"].split("/")[-1][:4]), "reason": r["Reason"]}
    cands, cur = [], "*"
    while cur and len(cands) < N:
        d = get("https://api.openalex.org/works", filter="is_retracted:true,type:article,has_pmid:true", sort="cited_by_count:desc",
                per_page=200, cursor=cur, select="id,doi,title,publication_year,cited_by_count", api_key=KEY)
        for w in d["results"]:
            doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
            if doi in rw and w["title"]:
                cands.append((w, rw[doi]))
        cur = d["meta"].get("next_cursor")
    cands = cands[:N]
    titles = [w["title"] for w in json.load(open(os.path.join(HERE, "data", "weak_corpus_500.json"))) if w.get("title")]
    df = collections.Counter(s for t in titles for s in {stem(x) for x in re.findall(r"[a-z0-9α-ω\-]{3,}", t.lower())})
    cases = {}
    for w, r in cands:
        t = re.sub(r"^(retracted( article)?|retraction)\s*:\s*", "", w["title"], flags=re.I)
        words = [x for x in re.findall(r"[A-Za-z0-9α-ωΑ-Ω\-]{3,}", t) if x.lower() not in STOP]
        uniq = []
        for x in words:
            if stem(x.lower()) not in {stem(u.lower()) for u in uniq}: uniq.append(x)
        terms = sorted(uniq, key=lambda x: df[stem(x.lower())])[:4]
        if len(terms) < 2: continue
        cases[w["id"].split("/")[-1]] = {"A": w["id"].split("/")[-1], "doi": (w.get("doi") or "").replace("https://doi.org/", ""),
                                          "retracted": r["year"], "label": f'{t} ({w["publication_year"]})', "cites": w["cited_by_count"],
                                          "reason": r["reason"], "terms": terms, "min_match": 2 if len(terms) >= 3 else len(terms)}
    json.dump(cases, open(os.path.join(HERE, "data", "chains_cases.json"), "w"), indent=1)
    print(len(cases))
    for c in list(cases.values())[:15]: print(c["cites"], c["retracted"], c["terms"], c["label"][:70])


if __name__ == "__main__":
    main()
