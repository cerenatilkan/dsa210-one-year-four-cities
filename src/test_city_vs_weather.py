"""City or weather? Do city differences in steps survive once weather is controlled?

Model 1: log(steps) ~ city                         (raw city gap)
Model 2: log(steps) ~ city + temp + rain + sunshine + daylight + weekend
If the city coefficients barely move from model 1 to model 2, the gap is not explained by weather.
Coefficients are on log scale -> exp(coef) = multiplicative effect (x1.30 = 30% more steps).
Normal days in the base city only; days with <100 steps dropped.
"""
import os
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "..", "data", "processed", "daily.csv"), parse_dates=["date"])
d = d[(d.day_type == "base") & ~d.health_missing].copy()
d["log_steps"] = np.log(d.steps)
d["rainy"] = (d.rain_mm >= 1).astype(int)
d["weekend"] = d.is_weekend.astype(int)
CITY = "C(base, Treatment('Istanbul'))"

def show(m, title):
    print(f"\n=== {title}   (n={int(m.nobs)}, R²={m.rsquared:.2f})")
    ci = m.conf_int()
    for k in m.params.index:
        if k == "Intercept":
            continue
        name = k.replace(CITY, "city").replace("[T.", "=").replace("]", "")
        print(f"{name:22s} x{np.exp(m.params[k]):.2f}  (95% CI x{np.exp(ci.loc[k,0]):.2f}-x{np.exp(ci.loc[k,1]):.2f})  p={m.pvalues[k]:.2g}")

m1 = smf.ols(f"log_steps ~ {CITY}", data=d).fit(cov_type="HC3")
m2 = smf.ols(f"log_steps ~ {CITY} + temp_c + rainy + sunshine_h + daylight_h + weekend", data=d).fit(cov_type="HC3")
m3 = smf.ols("log_steps ~ temp_c + rainy + sunshine_h + daylight_h + weekend", data=d).fit(cov_type="HC3")
show(m1, "Model 1: city only")
show(m2, "Model 2: city + weather + weekend")
show(m3, "Model 3: weather only (no city)")
# daylight is almost a copy of "Stockholm in summer" (16h vs 10-13h), which makes model 2's
# city coefficients unstable (collinearity). Robustness check without daylight:
m4 = smf.ols(f"log_steps ~ {CITY} + temp_c + rainy + sunshine_h + weekend", data=d).fit(cov_type="HC3")
show(m4, "Model 2b: city + weather (no daylight) + weekend")
print(f"\nR²: city only {m1.rsquared:.3f} | weather only {m3.rsquared:.3f} | both {m2.rsquared:.3f} | both, no daylight {m4.rsquared:.3f}")
