"""Aggregate batch claim-chain results (data/chains_batch/*.json) into results/chains_batch_summary.json.

Per retracted paper: direct citers carrying the claim, chains of 3+ papers, "relay" chains (every
middle link is a review, so the last paper got the claim second-hand from a review), how many of
those end after the retraction, and how many of those never mention the retraction/doubts.
"""
import glob, json, os, random, re
STOPW = set("the of and in to a is that for with by as are on was be this from or an at it which were has have been can also its their these than both into may not such other".split())


def words(t):
    return {w[:7] for w in re.findall(r"[a-z0-9\-]{4,}", (t or "").lower()) if w not in STOPW}


def strict(n, C, parent):
    """Stricter claim check: >= 3 title terms (all if fewer than 3) and, after the first link,
    real wording overlap with the sentence of the paper it cites (the claim is carried, not just the topic)."""
    pats = [re.compile(r"\b" + re.escape(t[:7]), re.I) for t in C["terms"]]
    if sum(bool(p.search(n["sentence"] or "")) for p in pats) < min(3, len(pats)): return False
    if n["hop"] >= 2 and parent and parent.get("sentence"):
        a, b = words(n["sentence"]), words(parent["sentence"])
        if not a or len(a & b) / len(a | b) < 0.15: return False
    return True

HERE = os.path.dirname(os.path.abspath(__file__))
LOOSE = os.environ.get("LOOSE") == "1"   # LOOSE=1: keep every keyword match (topic-level)
cases = json.load(open(os.path.join(HERE, "data", "chains_cases.json")))
rows, examples = [], []
for f in sorted(glob.glob(os.path.join(HERE, "data", "chains_batch", "long_chains_*.json"))):
    cid = os.path.basename(f)[12:-5]
    d = json.load(open(f)); C = cases[cid]
    allby = {n["id"]: n for n in d["nodes"]}
    keep = set()
    for n in sorted(d["nodes"], key=lambda n: n["hop"]):
        if n["hop"] == 0 or (n["parent"] in keep and (LOOSE or strict(n, C, allby.get(n["parent"])))): keep.add(n["id"])
    d["nodes"] = [n for n in d["nodes"] if n["id"] in keep]
    by = {n["id"]: n for n in d["nodes"]}
    chains = []
    for n in d["nodes"]:
        if n["hop"] < 2: continue
        path, x = [], n
        while x: path.append(x); x = by.get(x["parent"]) if x["parent"] else None
        path = path[::-1]
        relay = all(p.get("type") == "review" for p in path[1:-1])
        chains.append({"len": len(path), "relay": relay, "after": n["after_retraction"], "critical": n["critical"], "path": path})
    r = {"id": cid, "label": C["label"], "doi": C["doi"], "retracted": C["retracted"], "cites": C["cites"], "terms": C["terms"],
         "direct": sum(1 for n in d["nodes"] if n["hop"] == 1),
         "chains3": len(chains), "chains4plus": sum(c["len"] >= 4 for c in chains),
         "relay": sum(c["relay"] for c in chains),
         "relay_after": sum(c["relay"] and c["after"] for c in chains),
         "relay_after_silent": sum(c["relay"] and c["after"] and not c["critical"] for c in chains),
         "longest": max((c["len"] for c in chains), default=0)}
    rows.append(r)
    for c in chains:
        if c["relay"] and c["after"] and not c["critical"]:
            examples.append({"case": C["label"], "retracted": C["retracted"],
                             "steps": [{k: p.get(k) for k in ("year", "type", "title", "doi", "sentence")} for p in c["path"]]})
tot = {k: sum(r[k] for r in rows) for k in ("direct", "chains3", "chains4plus", "relay", "relay_after", "relay_after_silent")}
tot["papers"] = len(rows); tot["with_any_chain"] = sum(r["chains3"] > 0 for r in rows)
tot["with_silent_relay"] = sum(r["relay_after_silent"] > 0 for r in rows)
rows.sort(key=lambda r: -r["relay_after_silent"])
random.seed(5); random.shuffle(examples)
json.dump({"totals": tot, "rows": rows, "examples": examples[:60]}, open(os.path.join(HERE, "results", "chains_batch_summary_loose.json" if LOOSE else "chains_batch_summary.json"), "w"), indent=1)
print(json.dumps(tot, indent=1))
for r in rows[:15]: print(r["relay_after_silent"], r["relay"], r["chains3"], r["chains4plus"], r["longest"], r["label"][:70])
