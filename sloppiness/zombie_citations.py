"""Checker 1: papers published in 2023-2024 that cite work retracted before they were written.

Scope: retracted papers in OpenAlex subfields Cancer Research, Oncology, Molecular Biology,
Cell Biology. Retraction year from Retraction Watch via Crossref (data/rw_retractions.json,
built by retracted_citations.py). A citation counts as "post-retraction" only if the citing
paper was published at least 2 calendar years after the retraction year (conservative: allows
for long review/production times). Some such citations are critical mentions; the hand check
estimates how many.

Outputs (results/):
  zombie_citing_papers.csv  citing paper, journal, cited retracted paper, years
  zombie_by_journal.csv     per journal: flagged papers / its 2023-24 articles in scope
  zombie_top_cited.csv      retracted papers most cited after retraction
"""
import csv, json, os, time
from collections import Counter, defaultdict
import requests
from retracted_citations import get, crossref_retractions, KEY

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "results")
SUBF = "1306|2730|1312|1307"
YEARS = "2023-2024"
GAP = 2


def all_pages(filt, select):
    out, cursor = [], "*"
    while cursor:
        d = get("https://api.openalex.org/works", filter=filt, per_page=200, cursor=cursor, select=select, api_key=KEY)
        out += d["results"]
        cursor = d["meta"].get("next_cursor") if d["results"] else None
    return out


def doi(w):
    return (w.get("doi") or "").replace("https://doi.org/", "").lower()


def src(w):
    s = ((w.get("primary_location") or {}).get("source") or {})
    return s.get("id", "").split("/")[-1], s.get("display_name") or "?"


if __name__ == "__main__":
    rw = crossref_retractions()
    cache = os.path.join(DATA, "zombie_retracted.json")
    if os.path.exists(cache):
        retracted = json.load(open(cache))
    else:
        retracted = all_pages(f"is_retracted:true,primary_topic.subfield.id:{SUBF},cited_by_count:>0",
                              "id,doi,title,publication_year,cited_by_count,primary_location")
        json.dump(retracted, open(cache, "w"))
    R = {}
    for w in retracted:
        y = rw.get(doi(w))
        if y and y <= 2022:
            R[w["id"]] = (y, w)
    print("retracted in scope:", len(retracted), "with RW date <=2022:", len(R), flush=True)

    cache2 = os.path.join(DATA, "zombie_citing.json")
    citing = json.load(open(cache2)) if os.path.exists(cache2) else {}
    ids = sorted(R)
    for i in range(0, len(ids), 50):
        key = str(i)
        if key in citing:
            continue
        chunk = "|".join(x.split("/")[-1] for x in ids[i:i + 50])
        citing[key] = all_pages(f"cites:{chunk},publication_year:{YEARS},type:article",
                                "id,doi,title,publication_year,primary_location,primary_topic,referenced_works,is_retracted")
        if i % 1000 == 0:
            json.dump(citing, open(cache2, "w")); print("batches", i, flush=True)
    json.dump(citing, open(cache2, "w"))

    seen, rows = set(), []
    for batch in citing.values():
        for c in batch:
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            for ref in c.get("referenced_works") or []:
                if ref in R and c["publication_year"] - R[ref][0] >= GAP:
                    y, rwk = R[ref]
                    sid, sname = src(c)
                    rows.append({"citing_doi": doi(c), "citing_title": c.get("title"), "citing_year": c["publication_year"],
                                 "journal": sname, "journal_id": sid,
                                 "citing_subfield": ((c.get("primary_topic") or {}).get("subfield") or {}).get("display_name"),
                                 "retracted_doi": doi(rwk), "retracted_title": rwk.get("title"),
                                 "retracted_pub_year": rwk["publication_year"], "retraction_year": y})
    with open(os.path.join(OUT, "zombie_citing_papers.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)

    papers = {r["citing_doi"] or r["citing_title"]: r for r in rows}
    in_scope = [r for r in papers.values() if r["citing_subfield"] in ("Cancer Research", "Oncology", "Molecular Biology", "Cell Biology")]
    by_j = Counter(r["journal_id"] for r in in_scope)
    names = {r["journal_id"]: r["journal"] for r in in_scope}
    # denominators: journal's 2023-24 articles in the same subfields
    jtot = {}
    cur = "*"
    while cur:
        d = get("https://api.openalex.org/works", filter=f"primary_topic.subfield.id:{SUBF},publication_year:{YEARS},type:article",
                group_by="primary_location.source.id", per_page=200, cursor=cur, api_key=KEY)
        for g in d["group_by"]:
            jtot[g["key"].split("/")[-1]] = g["count"]
        cur = d["meta"].get("next_cursor") if d["group_by"] else None
    total_scope = sum(jtot.values())
    jrows = sorted(({"journal": names[j], "flagged_papers": n, "articles_2023_24": jtot.get(j, 0),
                     "per_1000": 1000 * n / jtot[j] if jtot.get(j) else None}
                    for j, n in by_j.items()), key=lambda r: -(r["per_1000"] or 0) if r["articles_2023_24"] >= 300 else 0)
    with open(os.path.join(OUT, "zombie_by_journal.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(jrows[0])); wr.writeheader(); wr.writerows(jrows)
    top = Counter((r["retracted_doi"], r["retracted_title"], r["retraction_year"]) for r in rows)
    with open(os.path.join(OUT, "zombie_top_cited.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["retracted_doi", "title", "retraction_year", "citations_2023_24"])
        for (d, t, y), n in top.most_common(100): wr.writerow([d, t, y, n])
    summ = {"retracted_in_scope": len(R), "citing_papers_any_field": len(papers), "citations": len(rows),
            "citing_papers_in_scope": len(in_scope), "scope_articles_2023_24": total_scope,
            "in_scope_rate_per_1000": 1000 * len(in_scope) / total_scope,
            "distinct_retracted_cited": len(top)}
    json.dump(summ, open(os.path.join(OUT, "zombie_summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))
    for r in jrows[:15]: print(r)
    for (d, t, y), n in top.most_common(10): print(n, y, d, (t or "")[:70])
