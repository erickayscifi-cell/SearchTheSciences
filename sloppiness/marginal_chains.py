"""Claim chains that start from a marginal result (headline p between .01 and .05, found by
weak_premises.py) and were later tested by larger trials.

For each case: citations per year of the original(s) and of the later trial(s), and, among
papers citing the original published at least a year after the later trial, the share that
also cite the later trial (i.e. at least show the reader the contradicting/confirming result).
"""
import json, os
from retracted_citations import get, KEY

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
CASES = [
    {"name": "Cooling after cardiac arrest", "claim": "Inducing hypothermia improves survival with good brain function after cardiac arrest",
     "orig": ["W2062642814", "W2104869294"], "orig_note": "Bernard 2002 (n=77, p=0.046) and HACA 2002 (n=275, p=0.009 for outcome, p=0.02 mortality)",
     "later": ["W3171604783"], "later_note": "TTM2 2021, n=1,850: no benefit of hypothermia vs normothermia", "later_year": 2021, "verdict": "contradicted"},
    {"name": "Tenofovir gel prevents HIV", "claim": "Tenofovir 1% vaginal gel cuts HIV infection in women by 39%",
     "orig": ["W2146634980"], "orig_note": "CAPRISA 004, 2010 (n=889, p=0.017)",
     "later": ["W2044369525", "W2898138831"], "later_note": "VOICE 2015 and FACTS 001 2018: no protection", "later_year": 2015, "verdict": "contradicted"},
    {"name": "Low vitamin D causes heart disease", "claim": "Vitamin D deficiency raises cardiovascular risk (so supplements should help)",
     "orig": ["W2113748378"], "orig_note": "Framingham Offspring analysis, 2008 (observational, p=0.01)",
     "later": ["W2899572198"], "later_note": "VITAL 2019, n=25,871 RCT: supplements did not cut cardiovascular events", "later_year": 2019, "verdict": "contradicted"},
    {"name": "PSA screening cuts prostate-cancer deaths", "claim": "PSA screening reduces prostate-cancer mortality",
     "orig": ["W2095761465"], "orig_note": "ERSPC 2009 (n=182,000, p=0.04)",
     "later": ["W2120357482"], "later_note": "ERSPC 13-year follow-up 2014: effect held and grew", "later_year": 2014, "verdict": "held up"},
]


def count(f):
    return get("https://api.openalex.org/works", filter=f, per_page=1, select="id", api_key=KEY)["meta"]["count"]


def by_year(ids):
    out = {}
    for i in ids:
        w = get(f"https://api.openalex.org/works/{i}", select="counts_by_year", api_key=KEY)
        for c in w["counts_by_year"]:
            out[c["year"]] = out.get(c["year"], 0) + c["cited_by_count"]
    return dict(sorted(out.items()))


if __name__ == "__main__":
    res = []
    for c in CASES:
        o, l, Y = "|".join(c["orig"]), "|".join(c["later"]), c["later_year"]
        post = count(f"cites:{o},publication_year:>{Y}")
        both = count(f"cites:{o},cites:{l},publication_year:>{Y}")
        r = dict(c, orig_by_year=by_year(c["orig"]), later_by_year=by_year(c["later"]),
                 citers_after=post, citers_after_also_cite_later=both, pct_acknowledge=round(100 * both / post, 1) if post else None)
        res.append(r)
        print(c["name"], post, both, r["pct_acknowledge"])
    json.dump(res, open(os.path.join(OUT, "marginal_chains.json"), "w"), indent=1)
