"""Post-process long_chains_<case>.json: keep only chains where each middle link is a RELAY
(a review that passes on the claim, not a study with its own data), drop false keyword matches,
and summarise. Output: results/long_chains_summary.json (used by the visual)."""
import json, os, re
from retracted_citations import get, KEY

HERE = os.path.dirname(os.path.abspath(__file__))
FALSE = {"lox": re.compile(r"\b(?:5|12|15)-LOX|lipoxygenase|LOXL", re.I)}
CASES = ["pl", "lox", "crispr", "wakefield"]


def types(ids):
    out = {}
    for i in range(0, len(ids), 50):
        d = get("https://api.openalex.org/works", filter="openalex:" + "|".join(ids[i:i + 50]), per_page=50,
                select="id,type,cited_by_count", api_key=KEY)
        for w in d["results"]: out[w["id"].split("/")[-1]] = (w["type"], w["cited_by_count"])
    return out


res = {}
for c in CASES:
    d = json.load(open(os.path.join(HERE, "results", f"long_chains_{c}.json")))
    nodes = [n for n in d["nodes"] if not (FALSE.get(c) and n["sentence"] and FALSE[c].search(n["sentence"]))]
    keep = {n["id"] for n in nodes}
    nodes = [n for n in nodes if n["parent"] is None or n["parent"] in keep]
    T = types([n["id"] for n in nodes])
    for n in nodes:
        n["type"], n["cites"] = T.get(n["id"], ("?", 0))
    by = {n["id"]: n for n in nodes}
    root = next(n for n in nodes if n["hop"] == 0)
    chains = []
    for n in nodes:
        if n["hop"] < 2: continue
        path, x = [], n
        while x: path.append(x); x = by.get(x["parent"]) if x["parent"] else None
        if len(path) < 3: continue
        relay = all(p["type"] == "review" for p in path[1:-1])   # every middle link is a review
        chains.append({"ids": [p["id"] for p in reversed(path)], "relay_only": relay,
                       "end_year": n["year"], "after_retraction": n["after_retraction"], "critical": n["critical"]})
    s = d["summary"]
    res[c] = {"label": s["A"], "retracted": s["retracted"], "root_year": root["year"],
              "hop1": sum(1 for n in nodes if n["hop"] == 1),
              "chains": len(chains), "relay_chains": sum(ch["relay_only"] for ch in chains),
              "relay_after_retraction": sum(ch["relay_only"] and ch["after_retraction"] for ch in chains),
              "relay_uncritical_after_retraction": sum(ch["relay_only"] and ch["after_retraction"] and not ch["critical"] for ch in chains),
              "critical": sum(ch["critical"] for ch in chains), "longest": max((len(ch["ids"]) for ch in chains), default=0),
              "nodes": nodes, "chain_list": chains}
    print(c, {k: v for k, v in res[c].items() if k not in ("nodes", "chain_list")})
json.dump(res, open(os.path.join(HERE, "results", "long_chains_summary.json"), "w"), indent=1)
