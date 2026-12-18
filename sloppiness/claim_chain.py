"""Claim chain for "piperlongumine (PL) kills cancer cells but spares normal cells".

For every PL paper with PMC full text (data/piperlongumine, from case_piperlongumine.py):
  * find sentences that make the selectivity claim
  * record which references each such sentence cites -> edge (citing paper -> cited source)
  * mark whether the paper also shows its own evidence (it tested normal/non-cancer cells and
    states the claim about its own results without a citation)
Cited sources without PMC full text are classified from their OpenAlex title/abstract.
Then every claim-making paper is traced back through the edges to its roots:
  - retracted root (Raj et al., Nature 2011)
  - independent primary evidence (a study that tested normal cells itself)
  - other / untraceable
Output: results/claim_chain.json (nodes, edges, summary) for the visual.
"""
import collections, html, json, os, re
from retracted_citations import get, KEY
from case_piperlongumine import abstract, NORMAL_TEST, HEDGE, CRITICAL

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "piperlongumine"); OUT = os.path.join(HERE, "results")
RAJ = "https://openalex.org/W2010023860"

CLAIM = re.compile(
    r"(?:selective(?:ly)?|preferential(?:ly)?|specific(?:ally)?|spar(?:e|es|ing)|"
    r"(?:no|little|minimal|negligible|low|without)\s+(?:obvious\s+|significant\s+|apparent\s+)?(?:cyto)?toxic\w*|"
    r"(?:did|does|do) not (?:affect|harm|kill|induce)|not (?:in|on|to)? ?normal|unaffected|but not (?:in )?normal|while normal|whereas normal)",
    re.I)
NORMAL = re.compile(r"\bnormal\b|non-?(?:cancer|tumou?r|malignant|transformed)|healthy cells|MCF-?10A|BJ fibroblast|HEK-?293|L-?02|GES-?1|HaCaT|IMR-?90|WI-?38", re.I)
CANCER = re.compile(r"cancer|tumou?r|malignan|carcinoma|leuk|lymphoma|glioma|melanoma|myeloma|sarcoma", re.I)
OWN = re.compile(r"\b(?:we|our|present study|this study|these results|these data|herein|in the current study)\b", re.I)
SEL_ABS = re.compile(r"selective(?:ly)?|preferential(?:ly)?|spar(?:e|es|ing) normal|(?:little|no|minimal|low) (?:cyto)?toxic\w* (?:to|in|on|against|toward) normal|not (?:affect|harm)\w* normal|but not (?:in )?normal", re.I)


def claim_sentences(xml):
    """Sentences (with their xref rids) that claim cancer-vs-normal selectivity."""
    body = xml.split("<body", 1)[1] if "<body" in xml else ""
    def xr(m):
        tag = m.group(1)
        if 'ref-type="bibr"' not in tag: return " "
        rid = re.search(r'rid="([^"]+)"', tag)
        return f" [[{rid.group(1)}]] " if rid else " "
    body = re.sub(r'<xref([^>]*)>.*?</xref>', xr, body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    body = re.sub(r"\s+", " ", html.unescape(body))
    out = []
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[])", body):
        if CLAIM.search(s) and NORMAL.search(s) and CANCER.search(s) and re.search(r"\bPL\b|PLX|piperlongumine|piplartine", s, re.I):
            rids = [r for g in re.findall(r"\[\[([^\]]+)\]\]", s) for r in g.split()]
            out.append((re.sub(r"\s*\[\[[^\]]+\]\]\s*", " ", s).strip(), rids))
    return out


def refs(xml):
    """rid -> (doi, pmid, title snippet)"""
    out = {}
    for rid, b in re.findall(r'<ref id="([^"]+)"[^>]*>(.*?)</ref>', xml, re.S):
        doi = re.search(r'pub-id-type="doi"[^>]*>([^<]+)<', b)
        pmid = re.search(r'pub-id-type="pmid"[^>]*>(\d+)<', b)
        out[rid] = ((doi.group(1).strip().lower() if doi else None), (pmid.group(1) if pmid else None))
    return out


def resolve(keys):
    """map ('doi',x)/('pmid',x) -> openalex work"""
    res = {}
    for kind in ("doi", "pmid"):
        vals = sorted({v for k, v in keys if k == kind})
        for i in range(0, len(vals), 50):
            d = get("https://api.openalex.org/works", filter=f"{kind}:" + "|".join(vals[i:i + 50]), per_page=50,
                    select="id,doi,ids,title,publication_year,is_retracted,abstract_inverted_index,cited_by_count,type", api_key=KEY)
            for w in d["results"]:
                if kind == "doi":
                    res[("doi", (w.get("doi") or "").replace("https://doi.org/", "").lower())] = w
                else:
                    res[("pmid", (w["ids"].get("pmid") or "").rstrip("/").split("/")[-1])] = w
    return res


def main():
    corpus = {w["id"]: w for w in json.load(open(os.path.join(DATA, "corpus.json")))}
    pmc2w = {}
    for w in corpus.values():
        p = (w["ids"].get("pmcid") or "").rstrip("/").split("/")[-1].replace("PMC", "")
        if p and os.path.exists(os.path.join(DATA, p + ".xml")): pmc2w[p] = w
    papers, wanted = {}, set()
    for p, w in pmc2w.items():
        xml = open(os.path.join(DATA, p + ".xml")).read()
        sents = claim_sentences(xml)
        if not sents: continue
        R = refs(xml)
        own = any(not rids and OWN.search(s) for s, rids in sents) and bool(NORMAL_TEST.search(xml))
        cited = []
        for s, rids in sents:
            for r in rids:
                if r in R:
                    d, pm = R[r]
                    k = ("doi", d) if d else (("pmid", pm) if pm else None)
                    if k: cited.append((k, s)); wanted.add(k)
        papers[w["id"]] = {"w": w, "pmc": "PMC" + p, "sents": sents, "own": own, "cited": cited}
    ow = resolve(wanted)
    nodes, edges = {}, collections.Counter()
    nodes_w = {w["id"]: w for w in ow.values()}
    ex_sent = {}

    def node(w, **kw):
        n = nodes.setdefault(w["id"], {"id": w["id"], "title": w.get("title"), "year": w.get("publication_year"),
                                        "doi": (w.get("doi") or "").replace("https://doi.org/", ""),
                                        "retracted": bool(w.get("is_retracted")) or w["id"] == RAJ,
                                        "has_fulltext": False, "makes_claim": False, "own_evidence": False,
                                        "abstract_claims_selectivity": bool(SEL_ABS.search(abstract(w) + " " + (w.get("title") or "")))})
        n.update(kw); return n

    for pid, P in papers.items():
        n = node(P["w"], has_fulltext=True, makes_claim=True, own_evidence=P["own"], pmc=P["pmc"],
                 hedged_only=all(HEDGE.search(s) for s, _ in P["sents"]),
                 notes_retraction=any(CRITICAL.search(s) for s, _ in P["sents"]),
                 example=P["sents"][0][0][:400])
        for k, s in P["cited"]:
            t = ow.get(k)
            if not t or t["id"] == pid: continue
            node(t); edges[(pid, t["id"])] += 1
            ex_sent.setdefault((pid, t["id"]), s[:300])
    # sources without full text: treat as primary evidence if their own abstract/title claims selectivity
    for n in nodes.values():
        w = nodes_w.get(n["id"], {})
        if not n["has_fulltext"] and n["abstract_claims_selectivity"] and w.get("type") == "article" \
                and NORMAL.search(abstract(w) + " " + (w.get("title") or "")):
            n["own_evidence"] = True; n["evidence_basis"] = "abstract"
        elif n["own_evidence"]:
            n["evidence_basis"] = "full text"
        elif re.search(r"selectively kill|selective killing|spar\w* normal", n["title"] or "", re.I) and nodes_w.get(n["id"], {}).get("type", "article") == "article" and not n["retracted"]:
            n["own_evidence"] = True; n["evidence_basis"] = "title"
    # same research group as the retracted paper? (shared author with Raj et al. 2011)
    ids = list(nodes)
    auth = {}
    for i in range(0, len(ids), 50):
        d = get("https://api.openalex.org/works", filter="openalex:" + "|".join(x.split("/")[-1] for x in ids[i:i + 50]),
                per_page=50, select="id,authorships", api_key=KEY)
        for w in d["results"]:
            auth[w["id"]] = {a["author"]["id"] for a in w["authorships"] if a["author"].get("id")}
    raj_auth = auth.get(RAJ, set())
    for x, n in nodes.items():
        n["same_group_as_retracted"] = x != RAJ and bool(auth.get(x, set()) & raj_auth)
        if n["own_evidence"] and n["same_group_as_retracted"]:
            n["evidence_basis"] = n.get("evidence_basis", "") + " (same group as retracted paper)"
    out = collections.defaultdict(set)
    for a, b in edges: out[a].add(b)

    def roots(x, seen=None):
        seen = seen or set()
        if x in seen: return set()
        seen.add(x)
        r = set()
        n = nodes[x]
        if n["retracted"]: r.add(("retracted", x))
        elif n["own_evidence"] and n["same_group_as_retracted"]: r.add(("same group", x))
        elif n["own_evidence"]: r.add(("primary", x))
        for y in out.get(x, ()):
            r |= roots(y, seen)
        if not r and not out.get(x): r.add(("dead end", x))
        return r

    cats = collections.Counter()
    for x, n in nodes.items():
        if not n["makes_claim"]: continue
        rs = roots(x)
        kinds = {k for k, _ in rs}
        n["roots"] = sorted(y for _, y in rs)
        if n["own_evidence"]: n["status"] = "has own evidence"
        elif kinds and kinds <= {"retracted", "same group"}: n["status"] = "rests only on retracted paper / its group"
        elif "retracted" in kinds and "primary" in kinds: n["status"] = "mixed: retracted + independent"
        elif "primary" in kinds: n["status"] = "rests on independent evidence"
        else: n["status"] = "no traceable source"
        cats[n["status"]] += 1
        P = papers.get(x)
        if P and n["status"] == "no traceable source":
            n["why_untraced"] = "claim stated with no citation" if all(not r for _, r in P["sents"]) else "cited refs not resolvable or lead nowhere"
    prim = [n for n in nodes.values() if n["own_evidence"] and not n["retracted"]]
    indeg = collections.Counter(b for (_, b) in edges)
    summ = {"claim_papers_with_fulltext": len(papers), "nodes": len(nodes), "edges": len(edges),
            "status_counts": dict(cats),
            "untraced_reasons": dict(collections.Counter(n.get("why_untraced") for n in nodes.values() if n.get("why_untraced"))), "independent_primary_sources": len(prim),
            "raj_direct_citers_for_claim": indeg[RAJ],
            "top_cited_sources_for_claim": [{"title": nodes[b]["title"], "year": nodes[b]["year"], "doi": nodes[b]["doi"],
                                             "retracted": nodes[b]["retracted"], "own_evidence": nodes[b]["own_evidence"], "claim_citations": c}
                                            for b, c in indeg.most_common(12)]}
    json.dump({"summary": summ, "nodes": list(nodes.values()),
               "edges": [{"from": a, "to": b, "n": c, "sentence": ex_sent.get((a, b))} for (a, b), c in edges.items()]},
              open(os.path.join(OUT, "claim_chain.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
