"""Hypothesis tests: does my daily step count depend on the city I live in?

H0: mean (or distribution of) daily steps is the same in every base city.
H1: at least one city differs.

Only normal days in the base city are used (no trips, home visits, travel days),
and days with <100 steps are dropped (phone not carried).
"""
import os
import itertools
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "..", "data", "processed", "daily.csv"), parse_dates=["date"])
ORDER = ["Istanbul", "Manisa", "Leoben", "Stockholm"]
x = d[(d.day_type == "base") & ~d.health_missing]   # Oct 2025 - Nov 2026
groups = {c: x.loc[x.base == c, "steps"].values for c in ORDER}

print("=== descriptive")
print(x.groupby("base").steps.agg(["size", "mean", "median", "std"]).loc[ORDER].round(0).to_string())

print("\n=== assumptions")
for c, g in groups.items():
    print(f"Shapiro-Wilk {c:16s} p={stats.shapiro(g).pvalue:.2g}")   # p<0.05 -> not normal
print(f"Levene (equal variances)      p={stats.levene(*groups.values()).pvalue:.2g}")

print("\n=== overall tests")
f = stats.f_oneway(*groups.values())
print(f"one-way ANOVA   F={f.statistic:.1f}  p={f.pvalue:.2g}")
k = stats.kruskal(*groups.values())
print(f"Kruskal-Wallis  H={k.statistic:.1f}  p={k.pvalue:.2g}")

print("\n=== pairwise (Mann-Whitney U, Bonferroni-corrected)")
pairs = list(itertools.combinations(ORDER, 2))
for a, b in pairs:
    p = stats.mannwhitneyu(groups[a], groups[b]).pvalue
    p_adj = min(1, p * len(pairs))
    print(f"{a:16s} vs {b:10s} median {pd.Series(groups[a]).median():6.0f} vs {pd.Series(groups[b]).median():6.0f}"
          f"  p_adj={p_adj:.2g} {'*' if p_adj < 0.05 else ''}")

print("\n=== Leoben vs Stockholm (Welch t-test, the two 'abroad' cities)")
t = stats.ttest_ind(groups["Leoben"], groups["Stockholm"], equal_var=False)
print(f"t={t.statistic:.2f}  p={t.pvalue:.2g}")

print("\n=== trip days vs normal days abroad (Welch t-test)")
abroad = d[d.base.isin(["Leoben", "Stockholm"]) & ~d.health_missing]
trip, normal = abroad[abroad.day_type == "trip"].steps, abroad[abroad.day_type == "base"].steps
t = stats.ttest_ind(trip, normal, equal_var=False)
print(f"trip mean {trip.mean():.0f} (n={len(trip)}) vs normal {normal.mean():.0f} (n={len(normal)})  t={t.statistic:.1f}  p={t.pvalue:.2g}")

print("\n=== weekend vs weekday, per city (Mann-Whitney)")
for c in ORDER:
    g = x[x.base == c]
    we, wd = g[g.is_weekend].steps, g[~g.is_weekend].steps
    print(f"{c:16s} weekend {we.median():6.0f}  weekday {wd.median():6.0f}  p={stats.mannwhitneyu(we, wd).pvalue:.2g}")
