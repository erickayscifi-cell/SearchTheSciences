"""Sample open-access PMC articles per OpenAlex field and download their full-text JATS XML.

Usage: python fetch_fulltext.py [per_field]
Writes data/<field_id>/<pmcid>.xml (gitignored) and data/sample.jsonl.
"""
import json, os, sys, time
import requests

OA = "https://api.openalex.org/works"
EF = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
KEY = os.environ.get("OPENALEX_API_KEY", "")
NCBI = os.environ.get("NCBI_API_KEY", "")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

FIELDS = {32: "Psychology", 28: "Neuroscience", 27: "Medicine",
          13: "Biochem/Genetics/MolBio", 11: "Agri & Biological Sci",
          24: "Immunology & Microbiology", 30: "Pharmacology/Toxicology",
          33: "Social Sciences", 20: "Economics", 23: "Environmental Science",
          29: "Nursing", 35: "Dentistry", 17: "Computer Science", 22: "Engineering"}


def sample(fid, n):
    out = []
    for seed in range(1, 10):
        r = requests.get(OA, params={
            "filter": f"primary_topic.field.id:{fid},has_pmcid:true,publication_year:2015-2022,type:article,is_oa:true",
            "sample": 200, "seed": seed, "per_page": 200,
            "select": "id,ids,publication_year,cited_by_count,primary_location", "api_key": KEY}, timeout=60)
        r.raise_for_status()
        for w in r.json()["results"]:
            pmc = (w["ids"].get("pmcid") or "").rstrip("/").split("/")[-1].replace("PMC", "")
            if pmc and pmc not in {o["pmcid"] for o in out}:
                src = ((w.get("primary_location") or {}).get("source") or {})
                out.append({"field_id": fid, "field": FIELDS[fid], "openalex": w["id"], "pmcid": pmc,
                            "year": w["publication_year"], "journal": src.get("display_name")})
        if len(out) >= n:
            return out[:n]
    return out


def fetch(pmcids, d):
    todo = [p for p in pmcids if not os.path.exists(os.path.join(d, p + ".xml"))]
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        for attempt in range(4):
            try:
                r = requests.post(EF, data={"db": "pmc", "id": ",".join(chunk), "api_key": NCBI}, timeout=120)
                r.raise_for_status()
                break
            except Exception as e:
                time.sleep(2 ** attempt)
        else:
            continue
        # split on <article ...> elements
        txt = r.text
        parts = txt.split("<article ")[1:]
        for p in parts:
            body = "<article " + p.split("</article>")[0] + "</article>"
            import re
            m = re.search(r'<article-id pub-id-type="(?:pmc|pmcid)">(?:PMC)?(\d+)</article-id>', body)
            if m:
                open(os.path.join(d, m.group(1) + ".xml"), "w").write(body)
        time.sleep(0.15)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 250
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "sample.jsonl"), "w") as f:
        for fid in FIELDS:
            s = sample(fid, n)
            d = os.path.join(DATA, str(fid)); os.makedirs(d, exist_ok=True)
            fetch([x["pmcid"] for x in s], d)
            for x in s:
                f.write(json.dumps(x) + "\n")
            print(FIELDS[fid], len(s), len(os.listdir(d)), flush=True)
