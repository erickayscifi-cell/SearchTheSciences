"""Field-level rigor proxies from PMC full text.

1. statcheck-style consistency: recompute p from reported t/F/r/chi2/z + df; flag
   inconsistent p, and "gross" errors where the recomputed p flips significance at .05.
2. p-hacking bump: exact p in (.045,.050] vs (.040,.045]. Under an honest, smooth
   p-curve the ratio should be <= ~1; a ratio well above 1 suggests nudging toward .05.
3. Open-data: repository links / accessions vs "available on request" only.
"""
import html, json, math, os, re, sys
from collections import defaultdict
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "results")

NUM = r"(-?\d*\.?\d+)"
PREL = r"p\s*([=<>≤≥])\s*(0?\.\d+|1(?:\.0+)?)"
SEP = r"\s*,\s*"
PAT = {
    "t": re.compile(r"\bt\s*\(\s*(\d+\.?\d*)\s*\)\s*=\s*" + NUM + SEP + PREL),
    "F": re.compile(r"\bF\s*\(\s*(\d+\.?\d*)\s*,\s*(\d+\.?\d*)\s*\)\s*=\s*" + NUM + SEP + PREL),
    "r": re.compile(r"\br\s*\(\s*(\d+)\s*\)\s*=\s*" + NUM + SEP + PREL),
    "chi2": re.compile(r"(?:χ2|χ\^?2|chi2|chi-square|X2)\s*\(\s*(\d+)\s*(?:,\s*N\s*=\s*\d+\s*)?\)\s*=\s*" + NUM + SEP + PREL),
    "z": re.compile(r"\b[zZ]\s*=\s*" + NUM + SEP + PREL),
}
EXACT_P = re.compile(r"\bp\s*=\s*(0?\.\d{3})\b")
ANY_P = re.compile(r"\bp\s*([=<>≤≥])\s*0?\.\d+")
REPO = re.compile(r"github\.com|gitlab\.com|zenodo|osf\.io|figshare|datadryad|dryad|dataverse|"
                  r"mendeley data|\bGSE\d{3,}|\bPRJNA\d+|\bSRP\d+|ebi\.ac\.uk/(?:arrayexpress|pride|ena)|"
                  r"icpsr|openneuro|clinicaltrials\.gov/ct2/show/results", re.I)
ONREQ = re.compile(r"(?:available|provided|obtained)\s+(?:from|by)\s+the\s+(?:corresponding\s+)?author[s]?\s+(?:up)?on\s+(?:reasonable\s+)?request", re.I)
DAS = re.compile(r"data availability|availability of data|data sharing statement|data access statement", re.I)


def text_of(xml):
    body = xml.split("<body", 1)[1] if "<body" in xml else ""
    body = re.sub(r"<sup>\s*2\s*</sup>", "2", body)
    body = re.sub(r"<[^>]+>", " ", body)
    t = html.unescape(body)
    t = t.replace("−", "-").replace("–", "-").replace("\xa0", " ").replace(" ", " ")
    return re.sub(r"\s+", " ", t), html.unescape(re.sub(r"<[^>]+>", " ", xml))


def dec(s):
    return len(s.split(".")[1]) if "." in s else 0


def pval(kind, dfs, x):
    x = abs(x)
    if kind == "t": return 2 * stats.t.sf(x, dfs[0])
    if kind == "F": return stats.f.sf(x, dfs[0], dfs[1])
    if kind == "z": return 2 * stats.norm.sf(x)
    if kind == "chi2": return stats.chi2.sf(x, dfs[0])
    if kind == "r":
        if x >= 1: return 0.0
        t = x * math.sqrt(dfs[0] / (1 - x * x)); return 2 * stats.t.sf(t, dfs[0])


def check(kind, m):
    g = m.groups()
    dfs = [float(v) for v in g[:-3]]
    xs, rel, ps = g[-3], g[-2], g[-1]
    x, p = float(xs), float(ps)
    if any(d <= 0 for d in dfs) or (kind == "r" and abs(x) > 1):
        return None
    h = 0.5 * 10 ** -dec(xs.lstrip("-"))
    lo_x, hi_x = abs(x) - h, abs(x) + h
    cands = [pval(kind, dfs, max(lo_x, 1e-12)), pval(kind, dfs, hi_x)]
    pmax, pmin = max(cands), min(cands)
    pc = pval(kind, dfs, x)
    if rel in "=":
        hp = 0.5 * 10 ** -dec(ps)
        ok = (pmin <= p + hp) and (pmax >= p - hp)
        ok_one = (pmin / 2 <= p + hp) and (pmax / 2 >= p - hp)
    elif rel in "<≤":
        ok, ok_one = pmin < p or (pmin <= p and rel == "≤"), pmin / 2 < p
    else:
        ok, ok_one = pmax > p, pmax / 2 > p
    ok = ok or (kind in "tz" and ok_one)  # tolerate one-tailed tests
    sig_rep = p <= 0.05 if rel in "=<≤" else False
    gross = (not ok) and (sig_rep != (pc < 0.05)) and rel != ">"
    return {"kind": kind, "ok": bool(ok), "gross": bool(gross), "p_rep": ps, "rel": rel, "p_calc": pc, "stat": m.group(0)}


def analyze(path):
    xml = open(path, encoding="utf-8", errors="ignore").read()
    body, full = text_of(xml)
    res = {"has_body": len(body) > 2000, "tests": [], "exact_p": [], "n_p": 0}
    if not res["has_body"]:
        return res
    for k, pat in PAT.items():
        for m in pat.finditer(body):
            c = check(k, m)
            if c: res["tests"].append(c)
    res["exact_p"] = [float(x) for x in EXACT_P.findall(body)]
    res["n_p"] = len(ANY_P.findall(body))
    res["n_p_eq"] = sum(1 for m in ANY_P.finditer(body) if m.group(1) == "=")
    res["repo"] = bool(REPO.search(full))
    res["onreq"] = bool(ONREQ.search(full))
    res["das"] = bool(DAS.search(full))
    return res


def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - s) / d, (c + s) / d)


if __name__ == "__main__":
    sample = [json.loads(l) for l in open(os.path.join(DATA, "sample.jsonl"))]
    agg = defaultdict(lambda: defaultdict(float)); flagged = []
    for s in sample:
        f = os.path.join(DATA, str(s["field_id"]), s["pmcid"] + ".xml")
        if not os.path.exists(f): continue
        r = analyze(f); A = agg[s["field"]]
        if not r["has_body"]: continue
        A["papers"] += 1
        A["papers_with_tests"] += bool(r["tests"])
        A["tests"] += len(r["tests"])
        A["inconsistent"] += sum(not t["ok"] for t in r["tests"])
        A["gross"] += sum(t["gross"] for t in r["tests"])
        A["papers_inconsistent"] += any(not t["ok"] for t in r["tests"])
        A["papers_gross"] += any(t["gross"] for t in r["tests"])
        A["p_any"] += r["n_p"]; A["p_eq"] += r["n_p_eq"]
        A["p_040_045"] += sum(.040 < p <= .045 for p in r["exact_p"])
        A["p_045_050"] += sum(.045 < p <= .050 for p in r["exact_p"])
        A["p_030_040"] += sum(.030 < p <= .040 for p in r["exact_p"])
        A["papers_with_p"] += r["n_p"] > 0
        A["repo"] += r["repo"]; A["onreq_only"] += r["onreq"] and not r["repo"]; A["das"] += r["das"]
        for t in r["tests"]:
            if not t["ok"]:
                flagged.append({"field": s["field"], "pmcid": "PMC" + s["pmcid"], **{k: t[k] for k in ("stat", "p_calc", "gross")}, "p_calc": float(t["p_calc"])})
    rows = []
    for fld, A in agg.items():
        n = A["papers"]; T = A["tests"]
        rows.append({"field": fld, "papers": int(n), "papers_with_tests": int(A["papers_with_tests"]), "tests": int(T),
                     "inconsistent_pct": 100 * A["inconsistent"] / T if T else None,
                     "inconsistent_ci": [100 * v for v in wilson(A["inconsistent"], T)],
                     "gross_pct": 100 * A["gross"] / T if T else None,
                     "papers_w_gross_pct": 100 * A["papers_gross"] / A["papers_with_tests"] if A["papers_with_tests"] else None,
                     "exact_p_share": 100 * A["p_eq"] / A["p_any"] if A["p_any"] else None,
                     "bump_ratio_045_050_vs_040_045": A["p_045_050"] / A["p_040_045"] if A["p_040_045"] else None,
                     "n_p_040_050": int(A["p_040_045"] + A["p_045_050"]),
                     "repo_link_pct": 100 * A["repo"] / n, "on_request_only_pct": 100 * A["onreq_only"] / n,
                     "das_pct": 100 * A["das"] / n})
    rows.sort(key=lambda r: -(r["inconsistent_pct"] or 0))
    json.dump(rows, open(os.path.join(OUT, "fulltext_by_field.json"), "w"), indent=1)
    with open(os.path.join(OUT, "flagged_tests.jsonl"), "w") as f:
        for x in flagged: f.write(json.dumps(x) + "\n")
    hdr = f"{'field':26}{'pap':>5}{'w/tst':>6}{'tests':>6}{'incon%':>8}{'gross%':>8}{'papG%':>7}{'exactP%':>8}{'bump':>6}{'nbump':>6}{'repo%':>7}{'req%':>6}{'DAS%':>6}"
    print(hdr)
    for r in rows:
        f = lambda v, w=8, d=1: f"{v:{w}.{d}f}" if v is not None else " " * (w - 2) + "NA"
        print(f"{r['field'][:25]:26}{r['papers']:5d}{r['papers_with_tests']:6d}{r['tests']:6d}{f(r['inconsistent_pct'])}{f(r['gross_pct'])}{f(r['papers_w_gross_pct'],7)}{f(r['exact_p_share'])}{f(r['bump_ratio_045_050_vs_040_045'],6,2)}{r['n_p_040_050']:6d}{f(r['repo_link_pct'],7)}{f(r['on_request_only_pct'],6)}{f(r['das_pct'],6)}")
