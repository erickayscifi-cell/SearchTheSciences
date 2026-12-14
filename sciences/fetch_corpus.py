"""Download open-access full texts for a topic into a folder (one .txt + metadata per paper).

    python -m sciences.fetch_corpus "food desert" --out corpus/food_deserts --pmc 60 --core 60

Sources: PubMed Central (full-text XML via NCBI E-utilities) and CORE (fullText field).
Papers are de-duplicated by DOI and normalized title.
"""
import argparse, json, re, time
import xml.etree.ElementTree as ET
from pathlib import Path
import requests
from sciences.config import require, get

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
CORE = "https://api.core.ac.uk/v3/search/works/"  # trailing slash required


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def pmc_papers(query, n):
    key = require("NCBI_API_KEY")
    term = f'("{query}"[tiab] OR "{query}s"[tiab]) AND open access[filter]'
    ids = requests.get(EUTILS + "esearch.fcgi", params=dict(
        db="pmc", term=term, retmax=n, retmode="json", api_key=key), timeout=60).json()["esearchresult"]["idlist"]
    for i in range(0, len(ids), 20):
        xml = requests.get(EUTILS + "efetch.fcgi", params=dict(
            db="pmc", id=",".join(ids[i:i + 20]), retmode="xml", api_key=key), timeout=120).content
        for art in ET.fromstring(xml).iter("article"):
            meta = art.find("front/article-meta")
            title = "".join(meta.find("title-group/article-title").itertext()) if meta is not None else ""
            doi = next((e.text for e in art.iter("article-id") if e.get("pub-id-type") == "doi"), None)
            pmcid = next((e.text for e in art.iter("article-id") if e.get("pub-id-type") in ("pmc", "pmcid")), None)
            year = next((e.text for e in art.iter("year")), None)
            journal = next(("".join(e.itertext()) for e in art.iter("journal-title")), "")
            authors = [" ".join(filter(None, [(c.findtext("name/surname") or ""), (c.findtext("name/given-names") or "")]))
                       for c in art.iter("contrib") if c.get("contrib-type") == "author"]
            body = art.find("body")
            if body is None:
                continue
            paras = []
            for el in body.iter():
                if el.tag in ("title", "p"):
                    # drop tables/figures inline content
                    paras.append(" ".join("".join(el.itertext()).split()))
            text = "\n".join(p for p in paras if p)
            if len(text) > 3000:
                yield dict(source="pmc", id=f"PMC{pmcid}".replace("PMCPMC", "PMC"), title=title, doi=doi,
                           year=year, journal=journal, authors=authors[:8], text=text)
        time.sleep(0.2)


def core_papers(query, n):
    key = require("CORE_API_KEY")
    got, offset = 0, 0
    while got < n and offset < n * 4:
        r = requests.get(CORE, params=dict(q=f'title:"{query}"', limit=25, offset=offset),
                         headers={"Authorization": "Bearer " + key}, timeout=120)
        if r.status_code == 429:
            time.sleep(10); continue
        r.raise_for_status()
        res = r.json().get("results", [])
        if not res:
            break
        offset += len(res)
        for w in res:
            text = w.get("fullText") or ""
            if len(text) < 3000 or query.split()[-1] not in (w.get("title") or "").lower():
                continue
            got += 1
            yield dict(source="core", id=f"CORE{w['id']}", title=w.get("title"), doi=w.get("doi"),
                       year=w.get("yearPublished"), journal=(w.get("publisher") or ""),
                       authors=[a.get("name") for a in (w.get("authors") or [])][:8], text=text)
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pmc", type=int, default=60)
    ap.add_argument("--core", type=int, default=60)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    seen_doi, seen_title, index = set(), set(), []
    for gen in (pmc_papers(a.query, a.pmc), core_papers(a.query, a.core)):
        for p in gen:
            doi = (p["doi"] or "").lower(); nt = norm_title(p["title"])
            if (doi and doi in seen_doi) or nt in seen_title:
                continue
            seen_doi.add(doi); seen_title.add(nt)
            (out / f"{p['id']}.txt").write_text(p.pop("text"), encoding="utf-8")
            index.append(p)
            print(f"{p['id']:16s} {str(p['year']):5s} {p['title'][:80]}")
    (out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(len(index), "papers saved to", out)


if __name__ == "__main__":
    main()
