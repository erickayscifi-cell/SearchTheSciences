"""H4: Paper-mill fingerprint. Count articles whose title/abstract contains known "tortured
phrases" (synonym-spun jargon, Cabanac et al. 2021), grouped by OpenAlex field, per million articles.
Only phrases with no legitimate meaning in any field are used.
"""
import json, os, time
from collections import Counter
import requests

API = "https://api.openalex.org/works"
KEY = os.environ.get("OPENALEX_API_KEY", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
PHRASES = ["counterfeit consciousness", "profound learning", "irregular woodland", "bosom malignancy",
           "colossal information", "flag to commotion", "arbitrary woodland", "profound neural organization",
           "fake neural organization", "bunch knowledge", "versatile figuring", "inquiry motor",
           "mind boggling", "choice tree calculation", "haze figuring", "cloud figuring",
           "malignant growth cells", "clamor proportion", "lung malignant growth", "kidney disappointment",
           "heart assault", "stomach organ", "parkinson's ailment", "irritation markers"]
# drop phrases that could be legitimate English: keep the list above but skip ambiguous ones below
AMBIG = {"profound learning", "mind boggling", "malignant growth cells", "stomach organ"}


def grp(filt):
    r = requests.get(API, params={"filter": filt, "group_by": "primary_topic.field.id", "per_page": 200,
                                  "api_key": KEY}, timeout=60)
    r.raise_for_status()
    return {g["key_display_name"]: g["count"] for g in r.json()["group_by"]}


if __name__ == "__main__":
    base = "type:article,publication_year:2010-2023"
    tot = grp(base)
    hits, per_phrase = Counter(), {}
    for p in PHRASES:
        if p in AMBIG: continue
        g = grp(base + f',title_and_abstract.search:"{p}"')
        per_phrase[p] = sum(g.values()); hits.update(g); time.sleep(0.2)
    rows = sorted(({"field": k, "articles": tot[k], "hits": hits.get(k, 0),
                    "per_million": 1e6 * hits.get(k, 0) / tot[k]} for k in tot if k != "unknown"),
                  key=lambda r: -r["per_million"])
    json.dump({"phrases": per_phrase, "by_field": rows}, open(os.path.join(OUT, "tortured_by_field.json"), "w"), indent=1)
    print(per_phrase)
    for r in rows: print(f"{r['per_million']:8.1f} {r['hits']:6d} {r['field']}")
