"""Case study A: can we find look-alikes of known paper-mill papers before they are retracted?

Positives: Retraction Watch records with reason "Paper Mill", subject cancer/molecular/cellular
biology, retracted up to 2022 (training only uses what was known by end of 2022).
Background: random OpenAlex sample of 2016-2021 articles in Cancer Research, Oncology,
Molecular Biology, Cell Biology.
Model: TF-IDF (title + abstract) + logistic regression.

Time-split test: score paper-mill papers retracted in 2023 or later (unseen in training) and
compare with the background. If they score high, the screen would have flagged them early.
(OpenAlex's sample contains essentially no retracted papers, so the background is close to
"not known to be retracted".)
Output lists the top-scoring background papers that are still not retracted, as candidates for
a human to look at (image checks, reagent checks). A high score is NOT evidence of misconduct:
it means "written like known paper-mill output".

Needs /tmp/rw/rw.csv (Retraction Watch dataset from gitlab.com/crossref/retraction-watch-data)
or pass its path as argv[1].
"""
import csv, json, os, re, sys
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_score
from retracted_citations import get, KEY
from case_piperlongumine import abstract

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "results")
RW = sys.argv[1] if len(sys.argv) > 1 else "/tmp/rw/rw.csv"
SUBF = "1306|2730|1312|1307"
SEL = "id,doi,title,publication_year,is_retracted,abstract_inverted_index,primary_location,authorships"
csv.field_size_limit(10**9)


def ryear(r):
    return int(r["RetractionDate"].split("/")[-1][:4])


def load_rw():
    mill, anyret = {}, {}
    for r in csv.DictReader(open(RW, encoding="utf-8", errors="ignore")):
        d = r["OriginalPaperDOI"].lower().strip()
        if not d or d == "unavailable": continue
        if "Retraction" in r["RetractionNature"]:
            anyret[d] = min(ryear(r), anyret.get(d, 9999))
        if "Paper Mill" in r["Reason"] and any(s in r["Subject"] for s in ("Cancer", "Molecular", "Cellular")):
            mill[d] = ryear(r)
    return mill, anyret


def doi(w):
    return (w.get("doi") or "").replace("https://doi.org/", "").lower()


LEAK = re.compile(r"retracted article|retracted|retraction|withdrawn|expression of concern|this article has been", re.I)


def text(w):
    return LEAK.sub(" ", (w.get("title") or "") + " . " + abstract(w))


def main():
    mill, anyret = load_rw()
    cache = os.path.join(DATA, "papermill_works.json")
    if os.path.exists(cache):
        pos, bg = json.load(open(cache))
    else:
        train_dois = [d for d, y in mill.items() if y <= 2022]
        pos = []
        for i in range(0, len(train_dois), 50):
            pos += get("https://api.openalex.org/works", filter="doi:" + "|".join(train_dois[i:i + 50]),
                       per_page=50, select=SEL, api_key=KEY)["results"]
        bg, seen = [], set()
        for seed in range(1, 120):
            for w in get("https://api.openalex.org/works", filter=f"primary_topic.subfield.id:{SUBF},publication_year:2016-2021,type:article,has_abstract:true",
                         sample=200, seed=seed, per_page=200, select=SEL, api_key=KEY)["results"]:
                if w["id"] not in seen: seen.add(w["id"]); bg.append(w)
        json.dump([pos, bg], open(cache, "w"))
    cache2 = os.path.join(DATA, "papermill_test.json")
    if os.path.exists(cache2):
        test = json.load(open(cache2))
    else:
        test_dois = [d for d, y in mill.items() if y >= 2023]
        test = []
        for i in range(0, len(test_dois), 50):
            test += get("https://api.openalex.org/works", filter="doi:" + "|".join(test_dois[i:i + 50]),
                        per_page=50, select=SEL, api_key=KEY)["results"]
        json.dump(test, open(cache2, "w"))
    test = [w for w in test if abstract(w)]
    pos = [w for w in pos if abstract(w)]
    posd = {doi(w) for w in pos}
    bg = [w for w in bg if doi(w) not in posd]
    # labels as known at end of 2022
    def known_ret(w): return anyret.get(doi(w), 9999) <= 2022
    bg_train = [w for w in bg if not known_ret(w)]
    X_text = [text(w) for w in pos] + [text(w) for w in bg_train]
    y = np.array([1] * len(pos) + [0] * len(bg_train))
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=200000, sublinear_tf=True, stop_words="english")
    X = vec.fit_transform(X_text)
    clf = LogisticRegression(C=4, max_iter=2000, class_weight="balanced")
    cv_auc = cross_val_score(clf, X, y, cv=5, scoring="roc_auc").mean()
    # out-of-fold scores for the background, so each paper is scored by a model that never saw it
    from sklearn.model_selection import cross_val_predict
    oof = cross_val_predict(clf, X, y, cv=5, method="predict_proba")[:, 1][len(pos):]
    clf.fit(X, y)
    order = np.argsort(-oof)
    res = {"positives_train": len(pos), "background": len(bg_train), "cv_auc": cv_auc,
           "background_known_retracted": sum(doi(w) in anyret for w in bg_train)}
    # time-split test: paper-mill papers retracted 2023+ (never seen in training) vs background
    ts = clf.predict_proba(vec.transform([text(w) for w in test]))[:, 1]
    res["test_papermill_2023plus"] = len(test)
    res["time_split_auc_future_papermill_vs_background"] = roc_auc_score([1] * len(ts) + [0] * len(oof), np.r_[ts, oof])
    for q in (0.99, 0.95, 0.90):
        thr = np.quantile(oof, q)
        res[f"recall_future_mills_at_top{round(100*(1-q))}pct_of_background"] = float((ts >= thr).mean())
    feats = np.array(vec.get_feature_names_out()); coef = clf.coef_[0]
    res["top_terms"] = list(feats[np.argsort(-coef)[:40]])
    # candidates: top-scoring, still not retracted, with the evidence behind each score:
    # the 3 most similar retracted paper-mill papers (cosine similarity of title+abstract)
    # and the words that pushed the score up most
    Xp, Xb = X[:len(pos)], X[len(pos):]
    cands = []
    for i in order[:1000]:
        w = bg_train[i]
        if doi(w) in anyret: continue
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
        sims = (Xp @ Xb[i].T).toarray().ravel()
        nn = np.argsort(-sims)[:3]
        row = Xb[i].tocoo()
        contrib = sorted(zip(row.col, row.data * coef[row.col]), key=lambda t: -t[1])[:8]
        c = {"score": round(float(oof[i]), 3), "doi": doi(w), "year": w["publication_year"], "journal": src, "title": w["title"],
             "top_words": "; ".join(feats[j] for j, v in contrib if v > 0)}
        for k, j in enumerate(nn, 1):
            c[f"similar_retracted_{k}_doi"] = doi(pos[j]); c[f"similar_retracted_{k}_sim"] = round(float(sims[j]), 2)
            c[f"similar_retracted_{k}_title"] = pos[j]["title"]
        cands.append(c)
    res["unretracted_candidates_in_top1000"] = len(cands)
    jc = {}
    for c in cands: jc[c["journal"]] = jc.get(c["journal"], 0) + 1
    res["candidate_journals_top"] = sorted(jc.items(), key=lambda x: -x[1])[:12]
    json.dump(res, open(os.path.join(OUT, "case_papermill.json"), "w"), indent=1)
    with open(os.path.join(DATA, "papermill_lookalike_candidates.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(cands[0])); wr.writeheader(); wr.writerows(cands)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
