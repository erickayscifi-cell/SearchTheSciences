"""Find highly cited studies whose headline result only just cleared p < .05.

Corpus: OpenAlex articles 1995-2018 with >= MINCITES citations and an abstract, in Psychology,
Neuroscience, Medicine, Biochem/Genetics/MolBio, Social Sciences, Economics.
"Marginal premise": the abstract reports p-values and every one of them is between .01 and .05
(or reported as "p < .05"), i.e. no headline result is stronger than p = .01.
For each candidate: sample size if the abstract states one, and replication signals among
citing papers (titles mentioning replication; and "failed / no evidence / not replicate").
"""
import json, os, re, sys
from collections import Counter
from retracted_citations import get, KEY
from case_piperlongumine import abstract

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "results")
FIELDS = {32: "Psychology", 28: "Neuroscience", 27: "Medicine", 13: "Biochem/Genetics/MolBio", 33: "Social Sciences", 20: "Economics"}
MINCITES = int(sys.argv[1]) if len(sys.argv) > 1 else 300
SEL = "id,doi,title,publication_year,cited_by_count,abstract_inverted_index,primary_topic,type"

P = re.compile(r"\b[pP]\s*(?:value\s*)?([=<>≤≥])\s*(0?\.\d+|\d\.\d+\s*[x×]\s*10\s*[-−–]\s*\d+|\d(?:\.\d+)?\s*[eE]\s*-\s*\d+)")
N = re.compile(r"\b(?:[nN]\s*=\s*(\d[\d,]*)|(\d[\d,]*)\s+(?:participants|subjects|patients|volunteers|adults|children|students|women|men|individuals))")


def pvals(text):
    out = []
    for rel, v in P.findall(text):
        v = v.replace("×", "x").replace("−", "-").replace("–", "-").replace(" ", "")
        try:
            if "x10" in v: m, e = v.split("x10"); x = float(m) * 10 ** float(e)
            else: x = float(v)
        except ValueError:
            continue
        out.append((rel, x))
    return out


def marginal(ps):
    if not ps: return False
    for rel, x in ps:
        if rel in "<≤":
            if x < 0.05: return False  # p < .01, < .001 ... strong
        elif rel == "=":
            if x < 0.01 or x > 0.05: return False
        else:
            return False
    return True


def fetch():
    cache = os.path.join(DATA, f"weak_corpus_{MINCITES}.json")
    if os.path.exists(cache): return json.load(open(cache))
    out = []
    for fid in FIELDS:
        cur = "*"
        while cur:
            d = get("https://api.openalex.org/works", filter=f"primary_topic.field.id:{fid},publication_year:1995-2018,type:article,has_abstract:true,cited_by_count:>{MINCITES}",
                    per_page=200, cursor=cur, select=SEL, api_key=KEY)
            out += d["results"]; cur = d["meta"].get("next_cursor") if d["results"] else None
        print(FIELDS[fid], len(out), flush=True)
    json.dump(out, open(cache, "w"))
    return out


def citers_count(wid, extra):
    return get("https://api.openalex.org/works", filter=f"cites:{wid.split('/')[-1]}," + extra, per_page=1, select="id", api_key=KEY)["meta"]["count"]


if __name__ == "__main__":
    works = fetch()
    stats = Counter(); cands = []
    for w in works:
        fid = ((w.get("primary_topic") or {}).get("field") or {}).get("id", "").split("/")[-1]
        f = FIELDS.get(int(fid)) if fid.isdigit() else None
        if not f: continue
        a = abstract(w)
        ps = pvals(a)
        stats[(f, "with_p")] += bool(ps); stats[(f, "all")] += 1
        if marginal(ps):
            stats[(f, "marginal")] += 1
            ns = [int((x or y).replace(",", "")) for x, y in N.findall(a)]
            cands.append({"id": w["id"], "doi": (w.get("doi") or "").replace("https://doi.org/", ""), "title": w["title"],
                          "year": w["publication_year"], "field": f, "cites": w["cited_by_count"],
                          "p_values": [f"{r}{x:g}" for r, x in ps], "max_n_in_abstract": max(ns) if ns else None})
    cands.sort(key=lambda c: -c["cites"])
    cache2 = os.path.join(DATA, f"weak_citers_{MINCITES}.json")
    cc = json.load(open(cache2)) if os.path.exists(cache2) else {}
    for c in cands[:120]:
        if c["id"] in cc: c.update(cc[c["id"]]); continue
        c["citers_replication_title"] = citers_count(c["id"], "title.search:replicat|replication")
        c["citers_failed_replication"] = citers_count(c["id"], 'title.search:"failed to replicate"|"failure to replicate"|"no evidence"|"not replicate"|"does not replicate"|"fails to replicate"|"null"')
        cc[c["id"]] = {k: c[k] for k in ("citers_replication_title", "citers_failed_replication")}
    json.dump(cc, open(cache2, "w"))
    field_rows = []
    for f in FIELDS.values():
        a, wp, m = stats[(f, "all")], stats[(f, "with_p")], stats[(f, "marginal")]
        field_rows.append({"field": f, "highly_cited": a, "abstract_reports_p": wp, "all_p_marginal": m,
                           "pct_of_those_with_p": round(100 * m / wp, 1) if wp else None})
    json.dump({"min_cites": MINCITES, "by_field": field_rows, "candidates": cands[:120]},
              open(os.path.join(OUT, "weak_premises.json"), "w"), indent=1)
    for r in field_rows: print(r)
    for c in cands[:40]:
        print(c["cites"], c["year"], c["field"][:12], c["p_values"][:4], c["max_n_in_abstract"], c.get("citers_replication_title"), c.get("citers_failed_replication"), c["title"][:80])
