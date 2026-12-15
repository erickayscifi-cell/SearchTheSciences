"""Hand-check helper: for a random sample of flagged citations whose citing paper is in PMC open access,
print the sentence(s) that cite the retracted paper, so a person can judge if the citation is critical."""
import csv, html, json, os, random, re, sys, requests
from retracted_citations import get, KEY
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
rows = [r for r in csv.DictReader(open(os.path.join(OUT, "zombie_citing_papers.csv"))) if r["citing_doi"]]
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 7); random.shuffle(rows)
res, n = [], int(sys.argv[2]) if len(sys.argv) > 2 else 25
for r in rows:
    if len(res) >= n: break
    w = get("https://api.openalex.org/works/doi:" + r["citing_doi"], select="ids", api_key=KEY)
    pmc = (w["ids"].get("pmcid") or "").rstrip("/").split("/")[-1].replace("PMC", "")
    if not pmc: continue
    x = requests.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                     params={"db": "pmc", "id": pmc, "api_key": os.environ.get("NCBI_API_KEY", "")}, timeout=60).text
    refs = re.findall(r'<ref id="([^"]+)">(.*?)</ref>', x, re.S)
    rid = next((i for i, body in refs if r["retracted_doi"] in body.lower()), None)
    if not rid:
        t = (r["retracted_title"] or "").lower().replace("retracted article: ", "").replace("retracted: ", "")[:40]
        rid = next((i for i, body in refs if t and t in html.unescape(re.sub("<[^>]+>", "", body)).lower()), None)
    if not rid or "<body" not in x: continue
    body = x.split("<body", 1)[1]
    ctx = [html.unescape(re.sub(r"<[^>]+>", "", m.group(0))) for m in re.finditer(r'[^.]{0,300}rid="[^"]*\b' + re.escape(rid) + r'\b[^"]*"[^.]{0,200}', body)]
    refbody = dict(refs)[rid]
    res.append({"pmcid": "PMC" + pmc, "retracted_doi": r["retracted_doi"], "retraction_year": r["retraction_year"],
                "ref_marked_retracted": "retract" in refbody.lower(),
                "context_mentions_retraction": any("retract" in c.lower() for c in ctx), "context": ctx[:2]})
    print(json.dumps(res[-1])[:700], flush=True)
json.dump(res, open(os.path.join(OUT, "zombie_spotcheck.json"), "w"), indent=1)
