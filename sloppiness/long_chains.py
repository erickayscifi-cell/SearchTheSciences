"""Long claim chains that lead back to a retracted paper: A (retracted) <- B <- C <- D ...

A hop X -> Y counts only when a sentence in X's full text (PMC open access) cites Y AND carries
the claim (matches every keyword group of the case). From hop 2 on, X must not cite A at all,
i.e. its authors took the claim second-hand. We record whether X came out after A's retraction.

Usage: python long_chains.py <case> ; cases are defined in CASES.
Only extracted sentences and reference ids are cached (data/chains/<case>/), not full texts.
"""
import gzip, json, os, re, sys, time, html
import requests
from retracted_citations import get, KEY

HERE = os.path.dirname(os.path.abspath(__file__))
NCBI = os.environ.get("NCBI_API_KEY", "")
CASES = {
    "lox": {"A": None, "doi": "10.1038/nature04695", "retracted": 2020,
            "label": "Lysyl oxidase is essential for hypoxia-induced metastasis (Nature 2006)",
            "groups": [r"lysyl oxidase|\bLOX\b", r"hypox", r"metasta"]},
    "crispr": {"A": None, "doi": "10.1038/nmeth.4293", "retracted": 2018,
               "label": "Unexpected mutations after CRISPR-Cas9 editing in vivo (Nature Methods 2017)",
               "groups": [r"CRISPR|Cas9", r"unexpected|unintended|large number|hundreds|thousands|1,?397|1,?500|\b117\b", r"mutation|SNV|indel|variant", r"in vivo|mice|mouse|animal"]},
    "wakefield": {"A": None, "doi": "10.1016/s0140-6736(97)11096-0", "retracted": 2010,
                  "label": "Ileal-lymphoid-nodular hyperplasia, colitis and developmental disorder in children (Lancet 1998, MMR-autism)",
                  "groups": [r"MMR|measles", r"autis|developmental (?:disorder|regression)"]},
    "pl": {"A": "W2010023860", "doi": "10.1038/nature10167", "retracted": 2018,
           "label": "Selective killing of cancer cells by piperlongumine (Nature 2011)",
           "groups": [r"piperlongumine|piplartine|\bPL\b", r"selectiv|normal cell|non-?(?:cancer|tumou?r|malignant)|spar"]},
}
CRIT = re.compile(r"retract|discredit|fraud|debunk|refut|no (?:causal )?(?:link|association|evidence)|not (?:been )?(?:replicat|reproduc|confirm)|contrast|controvers|disput|fail", re.I)
CAP_CITERS = {1: 1000, 2: 250, 3: 250, 4: 150}   # PMC citers fetched per paper at each hop
CAP_EXPAND = {2: 60, 3: 60, 4: 40}            # papers expanded at each hop (most cited first)


def work(oid=None, doi=None):
    w = get(f"https://api.openalex.org/works/{oid}" if oid else f"https://api.openalex.org/works/doi:{doi}",
            select="id,doi,ids,title,publication_year,cited_by_count,is_retracted", api_key=KEY)
    return w


def keys_of(w):
    d = (w.get("doi") or "").replace("https://doi.org/", "").lower()
    pm = (w["ids"].get("pmid") or "").rstrip("/").split("/")[-1]
    return d, pm


def pmc_citers(oid, cap):
    out, cur = [], "*"
    while cur and len(out) < cap:
        d = get("https://api.openalex.org/works", filter=f"cites:{oid.split('/')[-1]},has_pmcid:true",
                sort="cited_by_count:desc", per_page=200, cursor=cur,
                select="id,doi,ids,title,publication_year,cited_by_count,is_retracted,type", api_key=KEY)
        out += d["results"]; cur = d["meta"].get("next_cursor") if d["results"] else None
    return out[:cap]


def parse(xml):
    """-> (refs: rid->(doi,pmid), sentences: [(text, [rids])])"""
    refs = {}
    for rid, b in re.findall(r'<ref id="([^"]+)"[^>]*>(.*?)</ref>', xml, re.S):
        d = re.search(r'pub-id-type="doi"[^>]*>([^<]+)<', b); p = re.search(r'pub-id-type="pmid"[^>]*>(\d+)<', b)
        refs[rid] = ((d.group(1).strip().lower() if d else ""), (p.group(1) if p else ""))
    body = xml.split("<body", 1)[1] if "<body" in xml else ""

    def xr(m):
        t = m.group(1)
        if 'ref-type="bibr"' not in t: return " "
        r = re.search(r'rid="([^"]+)"', t)
        return f" [[{r.group(1)}]] " if r else " "
    body = re.sub(r"<xref([^>]*)>.*?</xref>", xr, body, flags=re.S)
    body = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))
    sents = []
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[])", body):
        rids = [r for g in re.findall(r"\[\[([^\]]+)\]\]", s) for r in g.split()]
        if rids: sents.append((re.sub(r"\s*\[\[[^\]]+\]\]\s*", " ", s).strip(), rids))
    return refs, sents


class Store:
    def __init__(self, case):
        self.dir = os.path.join(HERE, "data", "chains", case); os.makedirs(self.dir, exist_ok=True)

    def path(self, pmc): return os.path.join(self.dir, pmc + ".json.gz")

    def get(self, pmcs):
        todo = [p for p in pmcs if not os.path.exists(self.path(p))]
        for i in range(0, len(todo), 40):
            chunk = todo[i:i + 40]
            for a in range(4):
                try:
                    r = requests.post("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                                      data={"db": "pmc", "id": ",".join(chunk), "api_key": NCBI}, timeout=180)
                    r.raise_for_status(); break
                except Exception:
                    time.sleep(2 ** a)
            else:
                continue
            got = set()
            for part in r.text.split("<article ")[1:]:
                x = "<article " + part.split("</article>")[0]
                m = re.search(r'<article-id pub-id-type="(?:pmc|pmcid)">(?:PMC)?(\d+)</article-id>', x)
                if not m: continue
                refs, sents = parse(x)
                with gzip.open(self.path(m.group(1)), "wt") as f: json.dump({"refs": refs, "sents": sents}, f)
                got.add(m.group(1))
            for p in chunk:
                if p not in got:
                    with gzip.open(self.path(p), "wt") as f: json.dump({"refs": {}, "sents": []}, f)
            time.sleep(0.15)
        out = {}
        for p in pmcs:
            with gzip.open(self.path(p), "rt") as f: out[p] = json.load(f)
        return out


def pmcid(w):
    return (w["ids"].get("pmcid") or "").rstrip("/").split("/")[-1].replace("PMC", "")


def rids_for(doc, key):
    d, pm = key
    return {rid for rid, (rd, rp) in doc["refs"].items() if (d and rd == d) or (pm and rp == pm)}


def main(case, C=None, store=None, out_dir=None):
    C = C or CASES[case]; store = store or Store(case)
    A = work(C["A"]) if C["A"] else work(doi=C["doi"])
    akey = keys_of(A)
    if "groups" in C:
        pats = [re.compile(g, re.I) for g in C["groups"]]
        claim = lambda s: all(p.search(s) for p in pats)
    else:
        pats = [re.compile(r"\b" + re.escape(t[:7]), re.I) for t in C["terms"]]
        claim = lambda s: sum(bool(p.search(s)) for p in pats) >= C["min_match"]
    level = {A["id"]: (0, None, None)}          # id -> (hop, parent id, sentence)
    meta = {A["id"]: A}
    frontier = [A]
    for hop in range(1, 5):
        nxt = []
        expand = frontier if hop == 1 else sorted(frontier, key=lambda w: (w.get("type") != "review", -w["cited_by_count"]))[:CAP_EXPAND[hop]]
        for Y in expand:
            ykey = keys_of(Y)
            cit = [w for w in pmc_citers(Y["id"], CAP_CITERS[hop]) if w["id"] not in level]
            docs = store.get([pmcid(w) for w in cit if pmcid(w)])
            for w in cit:
                doc = docs.get(pmcid(w))
                if not doc or not doc["sents"]: continue
                yr = rids_for(doc, ykey)
                if not yr: continue
                hit = next((s for s, r in doc["sents"] if set(r) & yr and len(s) < 450 and claim(s)), None)
                if not hit: continue
                if hop >= 2 and rids_for(doc, akey): continue   # cites A itself: not second-hand
                if w["id"] in level: continue
                level[w["id"]] = (hop, Y["id"], hit); meta[w["id"]] = w; nxt.append(w)
        print(f"hop {hop}: {len(nxt)} papers carry the claim", flush=True)
        if not nxt: break
        frontier = nxt
    nodes = []
    for i, (h, par, s) in level.items():
        w = meta[i]
        nodes.append({"id": i.split("/")[-1], "hop": h, "parent": par.split("/")[-1] if par else None, "sentence": s,
                      "title": w.get("title"), "year": w.get("publication_year"), "doi": (w.get("doi") or "").replace("https://doi.org/", ""),
                      "pmcid": "PMC" + pmcid(w) if pmcid(w) else None, "type": w.get("type"),
                      "critical": bool(s and CRIT.search(s)), "after_retraction": (w.get("publication_year") or 0) > C["retracted"]})
    by = {n["id"]: n for n in nodes}
    chains = []
    for n in nodes:
        if n["hop"] >= 3:
            c, x = [], n
            while x: c.append(x); x = by.get(x["parent"]) if x["parent"] else None
            chains.append([y["id"] for y in c])
    summ = {"case": case, "A": C["label"], "retracted": C["retracted"],
            "per_hop": {h: sum(1 for n in nodes if n["hop"] == h) for h in range(1, 5)},
            "per_hop_after_retraction": {h: sum(1 for n in nodes if n["hop"] == h and n["after_retraction"]) for h in range(1, 5)},
            "chains_3plus": len(chains),
            "hop2plus_critical": sum(1 for n in nodes if n["hop"] >= 2 and n["critical"]),
            "hop2plus_total": sum(1 for n in nodes if n["hop"] >= 2)}
    json.dump({"summary": summ, "nodes": nodes, "chains": chains},
              open(os.path.join(out_dir or os.path.join(HERE, "results"), f"long_chains_{case}.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


def batch(shard, nshards):
    """Batch mode over data/chains_cases.json (from select_retracted.py), shared full-text cache."""
    global CAP_CITERS, CAP_EXPAND
    CAP_CITERS = {1: 500, 2: 100, 3: 80, 4: 60}
    CAP_EXPAND = {2: 12, 3: 10, 4: 6}
    cases = json.load(open(os.path.join(HERE, "data", "chains_cases.json")))
    out = os.path.join(HERE, "data", "chains_batch"); os.makedirs(out, exist_ok=True)
    store = Store("_shared")
    for k, (cid, C) in enumerate(sorted(cases.items())):
        if k % nshards != shard or "Retract and Replace" in C["reason"]: continue
        if os.path.exists(os.path.join(out, f"long_chains_{cid}.json")): continue
        print("==", cid, C["label"][:70], flush=True)
        try:
            main(cid, C, store, out)
        except Exception as e:
            print("failed", cid, e, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "batch":
        batch(int(sys.argv[2]), int(sys.argv[3]))
    else:
        main(sys.argv[1])
