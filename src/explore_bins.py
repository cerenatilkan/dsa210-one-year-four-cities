"""First look: does the size / timing of everyday card payments depend on the city?

Chi-square needs every *expected* cell count >= 5, so:
- Manisa is left out (only 17 own purchases; family paid most things there),
- 40+ EUR is merged into 15+ and 00-06 into the evening group.
"""
import os
import pandas as pd
from scipy.stats import chi2_contingency

HERE = os.path.dirname(os.path.abspath(__file__))
t = pd.read_csv(os.path.join(HERE, "..", "data", "processed", "transactions.csv"))
x = t[t.is_everyday & (t.spend_eur > 0) & (t.day_type == "base")
      & t.base.isin(["Leoben", "Stockholm", "Istanbul"])].copy()
x["amount_grp"] = x.amount_bin.replace({"40+": "15+", "15-40": "15+"})
x["time_grp"] = x.time_bin.replace({"night_00_06": "evening_19_06", "evening_19_24": "evening_19_06"})
order = {"amount_grp": ["<5", "5-15", "15+"],
         "time_grp": ["morning_06_11", "midday_11_15", "afternoon_15_19", "evening_19_06"]}
for col, cats in order.items():
    tab = pd.crosstab(x.base, x[col])[cats].loc[["Leoben", "Stockholm", "Istanbul"]]
    chi2, p, dof, exp = chi2_contingency(tab)
    print(f"\n=== city x {col}  (n={tab.values.sum()})")
    print(tab.to_string())
    print("row %:\n" + (tab.div(tab.sum(axis=1), axis=0) * 100).round(0).to_string())
    print(f"chi2={chi2:.1f}  dof={dof}  p={p:.2g}  min expected={exp.min():.1f}")
print("\nmedian purchase (EUR):", x.groupby("base").spend_eur.median().round(2).to_dict())

# --- real categories: only Stockholm and Istanbul have merchant names
known = x[x.base.isin(["Stockholm", "Istanbul"]) & ~x.category.str.startswith("unknown")].copy()
known["cat"] = known.category.replace({"health": "other", "public_services": "other",
                                       "entertainment_culture": "other"})
tab = pd.crosstab(known.base, known.cat)
chi2, p, dof, exp = chi2_contingency(tab)
print(f"\n=== Stockholm vs Istanbul x category  (n={tab.values.sum()})")
print((tab.div(tab.sum(axis=1), axis=0) * 100).round(0).to_string())
print(f"chi2={chi2:.1f}  dof={dof}  p={p:.2g}  min expected={exp.min():.1f}")
