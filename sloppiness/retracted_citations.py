"""H6: Do fields keep citing papers after they are retracted?

Retraction dates come from the Retraction Watch data in Crossref (update-type:retraction,
source "retraction-watch" only: some publisher-deposited records carry the original publication date).
Fields and yearly citation counts (counts_by_year, 2012+) come from OpenAlex.

For papers published 2010-2017 and retracted 2014-2019 (year R):
  pre  = mean citations/yr from max(pub, 2012) to R-1
  post = mean citations/yr from R+2 to 2024 (one-year grace for papers in press)
Control: non-retracted articles with the same field and publication year, given the same R,
to remove normal citation ageing. "retained" = (post/pre retracted) / (post/pre control).
retained = 1 means the retraction changed nothing; 0 means citations stopped.
"""
import json, os, random, sys, time
from collections import defaultdict
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "results")
KEY = os.environ.get("OPENALEX_API_KEY", "")
MAIL = os.environ.get("CONTACT_EMAIL", "")
END = 2024
S = requests.Session()


def get(url, **params):
    for a in range(5):
        try:
            r = S.get(url, params=params, timeout=90)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(2 ** a)
    raise RuntimeError(url)


def crossref_retractions():
    path = os.path.join(DATA, "rw_retractions.json")
    if os.path.exists(path):
        return json.load(open(path))
    out, cursor = {}, "*"
    while cursor:
        d = get("https://api.crossref.org/works", filter="update-type:retraction", rows=1000,
                cursor=cursor, select="update-to", mailto=MAIL)["message"]
        for it in d["items"]:
            for u in it.get("update-to", []):
                if u.get("type") == "retraction" and u.get("source") == "retraction-watch" and u.get("DOI"):
                    y = u["updated"]["date-parts"][0][0]
                    out[u["DOI"].lower()] = min(y, out.get(u["DOI"].lower(), 9999))
        cursor = d.get("next-cursor") if d["items"] else None
        print("crossref", len(out), end="\r", flush=True)
    json.dump(out, open(path, "w"))
    return out


SEL = "id,doi,publication_year,primary_topic,counts_by_year,type"


def openalex_by_doi(dois):
    res = []
    for i in range(0, len(dois), 50):
        chunk = dois[i:i + 50]
        d = get("https://api.openalex.org/works", filter="doi:" + "|".join(chunk), per_page=50,
                select=SEL, api_key=KEY)
        res += d["results"]
    return res


def rates(w, R):
    c = {x["year"]: x["cited_by_count"] for x in w.get("counts_by_year", [])}
    pre_years = list(range(max(w["publication_year"], 2012), R))
    post_years = list(range(R + 2, END + 1))
    if not pre_years or not post_years:
        return None
    return (sum(c.get(y, 0) for y in pre_years) / len(pre_years),
            sum(c.get(y, 0) for y in post_years) / len(post_years))


def field(w):
    return ((w.get("primary_topic") or {}).get("field") or {}).get("display_name")


def fid(w):
    return ((w.get("primary_topic") or {}).get("field") or {}).get("id", "").split("/")[-1]


if __name__ == "__main__":
    random.seed(1)
    rw = crossref_retractions()
    print("\nretraction records:", len(rw))
    cand = [d for d, y in rw.items() if 2014 <= y <= 2019]
    random.shuffle(cand)
    cache = os.path.join(DATA, "rw_openalex.json")
    works = json.load(open(cache)) if os.path.exists(cache) else openalex_by_doi(cand[:12000])
    json.dump(works, open(cache, "w"))
    by_field = defaultdict(list)
    for w in works:
        R = rw.get((w.get("doi") or "").replace("https://doi.org/", "").lower())
        if not R or not field(w) or not (2010 <= w["publication_year"] <= 2017) or w["publication_year"] >= R:
            continue
        r = rates(w, R)
        if r and r[0] > 0:  # need some pre-retraction citations to measure a drop
            by_field[(field(w), fid(w))].append((w["publication_year"], R, r))
    rows = []
    for (fname, f), items in sorted(by_field.items(), key=lambda kv: -len(kv[1])):
        if len(items) < 40:
            continue
        # control: per publication year, sample non-retracted articles from the field
        ctrl = defaultdict(list)
        for y in sorted({p for p, _, _ in items}):
            d = get("https://api.openalex.org/works", api_key=KEY, per_page=200, sample=200, seed=y,
                    filter=f"primary_topic.field.id:{f},publication_year:{y},type:article,is_retracted:false,cited_by_count:>0",
                    select=SEL)
            ctrl[y] = d["results"]
        pre = post = cpre = cpost = 0.0
        still = 0
        for y, R, (a, b) in items:
            pre += a; post += b; still += b >= 1
            for w in ctrl[y]:
                r = rates(w, R)
                if r and r[0] > 0:
                    cpre += r[0] / len(ctrl[y]); cpost += r[1] / len(ctrl[y])
        ratio, cratio = post / pre, (cpost / cpre if cpre else float("nan"))
        rows.append({"field": fname, "n_retracted": len(items), "pre_cites_per_yr": pre / len(items),
                     "post_cites_per_yr": post / len(items), "post_over_pre": ratio,
                     "control_post_over_pre": cratio, "retained_vs_control": ratio / cratio,
                     "pct_still_cited_1plus_per_yr": 100 * still / len(items)})
        print(f"{fname[:30]:31}{len(items):5d} pre {pre/len(items):5.2f} post {post/len(items):5.2f} "
              f"ratio {ratio:4.2f} ctrl {cratio:4.2f} retained {ratio/cratio:4.2f} still {100*still/len(items):4.0f}%", flush=True)
    rows.sort(key=lambda r: -r["retained_vs_control"])
    json.dump(rows, open(os.path.join(OUT, "retracted_citations_by_field.json"), "w"), indent=1)
