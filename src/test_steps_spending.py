"""Do I spend more on days I walk more - or is it just that trip days are both?

1) Spearman correlation steps vs everyday spending on all days I paid myself.
2) Same, but trip days removed (normal life only), overall and inside each city.
3) Regression: log(spend+1) ~ steps(thousands) + trip + city  -> does steps still matter
   once we know whether it was a trip day and which city?
"""
import os
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf

HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "..", "data", "processed", "daily.csv"), parse_dates=["date"])
d = d[d.spending_reliable & ~d.health_missing & d.day_type.isin(["base", "trip"])].copy()
d["trip"] = (d.day_type == "trip").astype(int)
d["steps_k"] = d.steps / 1000
d["log_spend"] = np.log1p(d.spend_eur_everyday.clip(lower=0))   # refund days -> 0

def sp(x, label):
    r, p = stats.spearmanr(x.steps, x.spend_eur_everyday)
    print(f"{label:34s} n={len(x):3d}  Spearman rho={r:+.2f}  p={p:.2g}")

print("=== 1) all days I paid myself (incl. trips)")
sp(d, "all days")
print("\n=== 2) normal days only (no trips)")
b = d[d.trip == 0]
sp(b, "all cities")
for c in ["Istanbul", "Leoben", "Stockholm"]:
    sp(b[b.base == c], c)
print("\ntrip vs normal (abroad):", d[d.base != "Istanbul"].groupby("trip")[["steps", "spend_eur_everyday"]].mean().round(0).to_dict())

print("\n=== 3) regression  log(spend+1) ~ steps_k + trip + city")
m = smf.ols("log_spend ~ steps_k + trip + C(base, Treatment('Istanbul'))", data=d).fit()
print(m.summary().tables[1])
for k in ["steps_k", "trip"]:
    lo, hi = m.conf_int().loc[k]
    print(f"{k}: x{np.exp(m.params[k]):.2f} spending (95% CI x{np.exp(lo):.2f} - x{np.exp(hi):.2f}), p={m.pvalues[k]:.2g}")
m0 = smf.ols("log_spend ~ steps_k", data=d).fit()
print(f"steps alone: x{np.exp(m0.params.steps_k):.2f} per 1000 steps, p={m0.pvalues.steps_k:.2g}")
