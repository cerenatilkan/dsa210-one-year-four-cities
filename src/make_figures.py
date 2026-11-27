"""Exploratory figures for the README and the project site.

Output: figures/*.png
Every chart uses the same colour per city (identity colour, never re-ordered):
    Istanbul = blue, Leoben = orange, Stockholm = aqua, Manisa = yellow.
Base days only (day_type == "base") unless stated, so trips do not mix into a city.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data", "processed")
OUT = os.path.join(HERE, "..", "figures")
os.makedirs(OUT, exist_ok=True)

CITY_COL = {"Istanbul": "#2a78d6", "Leoben": "#eb6834", "Stockholm": "#1baf7a", "Manisa": "#eda100"}
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#8a8984", "#e6e5e0", "#fcfcfb"
TRIP_GRAY = "#b9b8b2"
# ordered (ordinal) blue ramp for ordered bins: light = small / early, dark = large / late
RAMP = {4: ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"],
        5: ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#0d366b"]}

if any("Inter" in f.name for f in font_manager.fontManager.ttflist):
    plt.rcParams["font.family"] = "Inter"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "font.size": 11, "axes.titlesize": 14,
    "axes.titleweight": "semibold", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "axes.titlepad": 14, "legend.frameon": False,
})


def title(ax, main, sub):
    ax.set_title(main, loc="left", pad=30)
    ax.text(0, 1.025, sub, transform=ax.transAxes, color=INK2, fontsize=10, va="bottom")


DOCS = os.path.join(HERE, "..", "docs", "figures")  # the website serves its own copy
os.makedirs(DOCS, exist_ok=True)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(DOCS, name), dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("saved figures/" + name)


def load():
    d = pd.read_csv(os.path.join(D, "daily.csv"), parse_dates=["date"])
    t = pd.read_csv(os.path.join(D, "transactions.csv"), parse_dates=["date"])
    return d, t


# ------------------------------------------------------------------ 1. steps by city
def fig_steps_by_city(d):
    b = d[(d.day_type == "base") & ~d.health_missing]
    order = b.groupby("base").steps.median().sort_values().index.tolist()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    rng = np.random.default_rng(0)
    for i, c in enumerate(order):
        s = b.loc[b.base == c, "steps"]
        ax.scatter(s, i + rng.uniform(-0.18, 0.18, len(s)), s=10, color=CITY_COL[c], alpha=0.35, lw=0)
        q1, med, q3 = s.quantile([.25, .5, .75])
        ax.plot([q1, q3], [i, i], color=CITY_COL[c], lw=7, solid_capstyle="round")
        ax.plot([med, med], [i - .28, i + .28], color=INK, lw=2)
        ax.text(q3 + 600, i + .3, f"median {med:,.0f}  (n={len(s)} days)", color=INK2, fontsize=9.5, va="center")
    ax.set_yticks(range(len(order)), order, fontsize=12, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("steps per day")
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(2000))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:g}k"))
    ax.set_xlim(0, None)
    title(ax, "Stockholm days were the most active, Manisa days the least",
          "Daily steps on normal days in each city (trips excluded). Bar = middle 50% of days, black tick = median.")
    save(fig, "01_steps_by_city.png")


# ------------------------------------------------------------------ 2. timeline
def fig_timeline(d):
    d = d[~d.health_missing].copy()
    fig, ax = plt.subplots(figsize=(12, 4.4))
    other = d[d.day_type != "base"]
    ax.scatter(other.date, other.steps, s=14, facecolor="none", edgecolor=TRIP_GRAY, lw=1, label="trip / travel / visit")
    base = d[d.day_type == "base"]
    for c, col in CITY_COL.items():
        s = base[base.base == c]
        ax.scatter(s.date, s.steps, s=10, color=col, alpha=0.55, lw=0)
    # 14-day rolling median per continuous stay, drawn as a line in the city colour
    base = base.sort_values("date")
    seg = (base.base != base.base.shift()).cumsum()
    for _, g in base.groupby(seg):
        if len(g) < 5:
            continue
        r = g.set_index("date").steps.rolling("14D", min_periods=3).median()
        ax.plot(r.index, r.values, color=CITY_COL[g.base.iloc[0]], lw=2.2)
        mid = g.date.iloc[len(g) // 2]
        ax.text(mid, 1.0, g.base.iloc[0], transform=ax.get_xaxis_transform(), ha="center", va="bottom",
                fontsize=9.5, color=INK, fontweight="semibold")
    ax.set_ylabel("steps per day")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    ax.set_xlim(d.date.min(), d.date.max())
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.1), ncol=1, fontsize=9.5, labelcolor=INK2)
    ax.text(1, -0.13, "dots = days, line = 14-day rolling median", transform=ax.transAxes,
            ha="right", color=INK2, fontsize=9.5)
    ax.set_title("A year of steps, Oct 2025 – Nov 2026", loc="left", pad=28)
    save(fig, "02_steps_timeline.png")


# ------------------------------------------------------------------ 3. steps vs spending
def fig_steps_vs_spending(d):
    r = d[d.spending_reliable & (d.day_type == "base") & ~d.health_missing & (d.base != "Manisa")]
    rho, p = stats.spearmanr(r.steps, r.spend_eur_everyday)
    cities = ["Istanbul", "Leoben", "Stockholm"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharex=True, sharey=True)
    for ax, c in zip(axes, cities):
        g = r[r.base == c]
        y = g.spend_eur_everyday.clip(lower=0) + 1
        ax.scatter(g.steps, y, s=14, color=CITY_COL[c], alpha=0.6, lw=0)
        # median spending per 2k-step bin
        bins = (g.steps // 2000) * 2000 + 1000
        m = (g.spend_eur_everyday.clip(lower=0) + 1).groupby(bins).median()
        n = bins.value_counts()
        m = m[n.reindex(m.index) >= 5]
        ax.plot(m.index, m.values, color=INK, lw=2, marker="o", ms=4)
        cr, cp = stats.spearmanr(g.steps, g.spend_eur_everyday)
        ax.set_title(c, loc="left", fontsize=12)
        ax.text(0.02, 0.97, f"ρ = {cr:.2f}, p = {cp:.1g}  (n={len(g)})", transform=ax.transAxes, va="top", color=INK2, fontsize=9.5)
        ax.set_yscale("log")
        ax.set_xlabel("steps per day")
    axes[0].set_ylabel("everyday spending + 1 (EUR, log scale)")
    axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    axes[0].xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    fig.suptitle("More walking, more spending: positive in every city, strongest in Stockholm", x=0.06, ha="left",
                 fontsize=14, fontweight="semibold", color=INK, y=1.08)
    fig.text(0.06, 0.985, f"Each dot is a normal day (trips, Manisa and unreliable spending days removed). "
             f"Black line = median per 2k steps. Overall Spearman ρ = {rho:.2f}, p = {p:.0e}.",
             color=INK2, fontsize=10)
    save(fig, "03_steps_vs_spending.png")


# ------------------------------------------------------------------ 4. spending mix
def fig_spending_mix(t, d):
    ok = d.loc[d.spending_reliable, "date"]
    x = t[t.is_everyday & (t.spend_eur > 0) & (t.day_type == "base") & t.date.isin(ok)
          & t.base.isin(["Istanbul", "Leoben", "Stockholm"])]
    amount = ["<5", "5-15", "15-40", "40+"]
    times = ["morning_06_11", "midday_11_15", "afternoon_15_19", "evening_19_24", "night_00_06"]
    tlab = ["06–11", "11–15", "15–19", "19–24", "00–06"]
    cities = ["Stockholm", "Leoben", "Istanbul"]
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6))
    for ax, col, cats, labels, name in [(axes[0], "amount_bin", amount, [f"€{a}" for a in amount], "Purchase size"),
                                        (axes[1], "time_bin", times, tlab, "Time of day")]:
        sub = x.dropna(subset=[col])
        share = pd.crosstab(sub.base, sub[col], normalize="index").reindex(index=cities, columns=cats).fillna(0) * 100
        n = sub.base.value_counts()
        colors = RAMP[len(cats)]
        left = np.zeros(len(cities))
        for k, c in enumerate(cats):
            v = share[c].values
            ax.barh(range(len(cities)), v, left=left, color=colors[k], height=0.62,
                    edgecolor=SURFACE, linewidth=2, label=labels[k])
            for i, (l, w) in enumerate(zip(left, v)):
                if w >= 7:
                    ax.text(l + w / 2, i, f"{w:.0f}%", ha="center", va="center", fontsize=9,
                            color="white" if k >= 1 else INK)
            left += v
        ax.set_yticks(range(len(cities)), [f"{c}  (n={n[c]})" for c in cities], color=INK)
        ax.tick_params(axis="y", length=0)
        ax.set_xlim(0, 100)
        ax.grid(False)
        ax.spines[["left", "bottom"]].set_visible(False)
        ax.set_xticks([])
        ax.set_title(name, loc="left", fontsize=12, pad=6)
        ax.legend(ncol=len(cats), loc="lower right", bbox_to_anchor=(1, 1.0), fontsize=9, labelcolor=INK2,
                  handlelength=1.2, columnspacing=1.0)
    fig.suptitle("Bigger purchases in Stockholm; in Leoben spending stops early", x=0.02, ha="left", fontsize=14,
                 fontweight="semibold", color=INK, y=0.995)
    fig.text(0.02, 0.905, "Share of everyday card purchases (local time). Leoben shops close early, "
             "so few purchases happen after 19:00.", color=INK2, fontsize=10)
    fig.subplots_adjust(left=0.17, right=0.98, top=0.79, bottom=0.03, hspace=0.45)
    save(fig, "04_spending_mix.png")


# ------------------------------------------------------------------ 5. flights climbed
def fig_flights(d):
    b = d[(d.day_type == "base") & ~d.health_missing]
    med = b.groupby("base").flights.median().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(7.5, 4))
    bars = ax.bar(range(len(med)), med.values, color=[CITY_COL[c] for c in med.index], width=0.6)
    for i, v in enumerate(med.values):
        ax.text(i, v + 0.25, f"{v:.0f}", ha="center", va="bottom", color=INK, fontsize=11, fontweight="semibold")
    ax.set_xticks(range(len(med)), med.index, color=INK, fontsize=11)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("floors climbed per day (median)")
    ax.set_ylim(0, med.max() * 1.15)
    title(ax, "Istanbul is the city of stairs",
          "Median flights of stairs climbed per normal day. The ML model's most useful clue for guessing the city.")
    save(fig, "05_flights_by_city.png")


if __name__ == "__main__":
    d, t = load()
    fig_steps_by_city(d)
    fig_timeline(d)
    fig_steps_vs_spending(d)
    fig_spending_mix(t, d)
    fig_flights(d)
