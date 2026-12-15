"""H7: Is money or publication pressure linked to retraction rates?

Across OpenAlex subfields (journal articles 2000-2022, >=50k articles):
  funded_share  = share of articles that name a funder (a proxy for how much money flows in)
  cn_share      = share with a China-affiliated author (a proxy for publish-or-perish quota
                  pressure, which is well documented there; this is about incentives, not people)
Spearman correlation of each with the retraction rate, plus retraction rates of funded vs
unfunded papers within the same subfield.
"""
import json, os
from scipy import stats
from retractions import group

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
BY = "primary_topic.subfield.id"
BASE = "type:article,publication_year:2000-2022"
RET = ",is_retracted:true"
FUND = ",funders.id:!null"
NOFUND = ",funders.id:null"
CN = ",authorships.countries:CN"
NOCN = ",authorships.countries:!CN"

if __name__ == "__main__":
    q = {k: group(BASE + f, BY) for k, f in {
        "n": "", "r": RET, "nf": FUND, "rf": RET + FUND, "nu": NOFUND, "ru": RET + NOFUND,
        "ncn": CN, "rcn": RET + CN, "nx": NOCN, "rx": RET + NOCN}.items()}
    rows = []
    for s, n in q["n"].items():
        if n < 50000 or s == "unknown":
            continue
        g = lambda k: q[k].get(s, 0)
        per = lambda r, n: 1e4 * r / n if n else float("nan")
        rows.append({"subfield": s, "articles": n, "ret_per_10k": per(g("r"), n),
                     "funded_share": g("nf") / n, "cn_share": g("ncn") / n,
                     "ret_funded": per(g("rf"), g("nf")), "ret_unfunded": per(g("ru"), g("nu")),
                     "ret_cn": per(g("rcn"), g("ncn")), "ret_non_cn": per(g("rx"), g("nx"))})
    rate = [r["ret_per_10k"] for r in rows]
    res = {"n_subfields": len(rows)}
    for k in ("funded_share", "cn_share"):
        rho, p = stats.spearmanr([r[k] for r in rows], rate)
        res[f"spearman_{k}"] = {"rho": rho, "p": p}
    nonc = [r["ret_non_cn"] for r in rows]
    rho, p = stats.spearmanr([r["funded_share"] for r in rows], nonc)
    res["spearman_funded_share_vs_non_cn_rate"] = {"rho": rho, "p": p}
    fu = [r for r in rows if r["ret_funded"] == r["ret_funded"] and r["ret_unfunded"] == r["ret_unfunded"]]
    res["subfields_funded_higher"] = sum(r["ret_funded"] > r["ret_unfunded"] for r in fu)
    res["subfields_compared"] = len(fu)
    rows.sort(key=lambda r: -r["ret_per_10k"])
    json.dump({"summary": res, "rows": rows}, open(os.path.join(OUT, "funding_pressure.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    print(f"{'subfield':38}{'ret':>7}{'fund%':>7}{'cn%':>6}{'rFund':>7}{'rUnf':>7}{'rCN':>7}{'rNonCN':>7}")
    for r in rows[:20]:
        print(f"{r['subfield'][:37]:38}{r['ret_per_10k']:7.1f}{100*r['funded_share']:7.0f}{100*r['cn_share']:6.0f}"
              f"{r['ret_funded']:7.1f}{r['ret_unfunded']:7.1f}{r['ret_cn']:7.1f}{r['ret_non_cn']:7.1f}")
