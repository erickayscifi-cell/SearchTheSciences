"""H1: Retraction rate by field and subfield, from OpenAlex (is_retracted uses Retraction Watch data).

Denominator: journal articles (type:article) published 2000-2022 with a primary topic.
Also computes the rate excluding Hindawi + IEEE (the two biggest mass-retraction publishers,
mostly paper-mill / special-issue / conference sweeps) to see how robust the ranking is.
"""
import json, os, sys, time
import requests

API = "https://api.openalex.org/works"
KEY = os.environ.get("OPENALEX_API_KEY", "")
OUT = os.path.join(os.path.dirname(__file__), "results")
# OpenAlex publisher ids: Hindawi P4310319869, IEEE P4310319808
EXCL = "primary_location.source.publisher_lineage:!P4310319869,primary_location.source.publisher_lineage:!P4310319808"


def group(filt, by):
    out, cursor = {}, "*"
    while cursor:
        r = requests.get(API, params={"filter": filt, "group_by": by, "per_page": 200,
                                       "cursor": cursor, "api_key": KEY}, timeout=60)
        r.raise_for_status()
        d = r.json()
        for x in d["group_by"]:
            out[x["key_display_name"]] = x["count"]
        cursor = d["meta"].get("next_cursor") if d["group_by"] else None
        time.sleep(0.2)
    return out


def table(by, min_n):
    base = "type:article,publication_year:2000-2022"
    tot = group(base, by)
    ret = group(base + ",is_retracted:true", by)
    tot_x = group(base + "," + EXCL, by)
    ret_x = group(base + ",is_retracted:true," + EXCL, by)
    rows = []
    for k, n in tot.items():
        if n < min_n or k in ("unknown", None):
            continue
        r = ret.get(k, 0)
        rows.append({"name": k, "articles": n, "retracted": r, "per_10k": 1e4 * r / n,
                     "per_10k_excl_hindawi_ieee": 1e4 * ret_x.get(k, 0) / max(tot_x.get(k, 1), 1)})
    rows.sort(key=lambda x: -x["per_10k"])
    return rows


if __name__ == "__main__":
    res = {"field": table("primary_topic.field.id", 1),
           "subfield": table("primary_topic.subfield.id", 50000)}
    json.dump(res, open(os.path.join(OUT, "retractions_by_field.json"), "w"), indent=1)
    for lvl in res:
        print(f"\n== {lvl} (per 10k articles, 2000-2022) ==")
        for x in res[lvl][: (26 if lvl == "field" else 25)]:
            print(f"{x['per_10k']:7.1f} {x['per_10k_excl_hindawi_ieee']:7.1f} {x['retracted']:6d} {x['articles']:9d}  {x['name']}")
