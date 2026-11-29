# One year, four cities, one me

> **Presentation site: https://cerenatilkan.github.io/dsa210-one-year-four-cities/**  
> The story, all figures and the interactive "Which city am I in?" game. This README is the full technical report.

Between October 2025 and November 2026 I lived in four places: **Istanbul → Manisa → Leoben (Austria, Erasmus semester) →
Stockholm (Sweden) → Manisa → Istanbul**. The person stayed the same, the city changed. This project uses
that as a **natural experiment**, with my own phone step counter and my own bank statements as data.

**Research question:** *Does the city I live in change how much I move and how I spend money?*

## TL;DR

| Question | Answer | Evidence |
|---|---|---|
| Do I walk a different amount in different cities? | **Yes.** Stockholm most (median 7,509 steps/day), Manisa least (1,671). Istanbul and Leoben are the same (~5,800). | Kruskal–Wallis p = 4e-20; 5 of 6 city pairs differ (Mann–Whitney, Bonferroni) |
| Is that just the weather / season? | **No.** Weather explains 7% of the variation, city 33%. Adding weather to the city model changes almost nothing. | OLS on log(steps): Stockholm ×1.45, Manisa ×0.32 vs Istanbul after weather control |
| Do I spend differently in different cities? | **Yes.** Bigger purchases in Stockholm (median €8.75 vs €4.02 in Istanbul); in Leoben spending stops early in the evening. | Chi-square: purchase size p = 3e-11, time of day p = 8e-5 |
| Do steps and spending go together? | **Yes, in every city.** +1,000 steps ≈ +9% everyday spending. Trips add nothing beyond the walking. | Spearman ρ = 0.37 (p = 8e-11); regression ×1.09 per 1k steps (95% CI 1.06–1.13) |
| Can a model tell the city from one day of activity? | **Often.** 65% accuracy vs 44% baseline. The strongest clue is **flights of stairs climbed**. | Decision tree, 5-fold CV; 63% with week-blocked CV |
| Can a model recover what I bought in Leoben? | **No.** Amount + time do not predict the category better than chance. Reported as a negative result. | 67% vs 67% majority baseline |

## Data

| Source | Period | What it contains | Note |
|---|---|---|---|
| Apple Health | Oct 2025–Nov 2026 | steps, walking distance, flights climbed | single source (iPhone), no double counting |
| Garanti (TRY) | Oct 2025–Nov 2026 | card purchases, FAST transfers, bank labels | days in Turkey + online subscriptions |
| TEB EUR account | Feb–Aug 2026 | card purchases in Austria, Helsinki/Tallinn | **no merchant names**, only amount + time |
| TEB TRY account | May–Sep 2026 | Budapest trip | merchant names truncated |
| Wise SEK / EUR / TRY | Jul–Oct 2026 | card purchases in Stockholm, rent | merchant name + city |
| Phone notes | 13–15 Mar 2026 | Prague trip, paid with a supplementary card / cash (no statement available) | entered by hand, `data/raw/manual/prague_notes.csv` |
| Open-Meteo archive | Oct 2025–Nov 2026 | daily temperature, rain, sunshine, daylight for the 4 cities | only used to control for weather |
| ECB reference rates | 2025–2026 | EUR/TRY, EUR/SEK, EUR/CZK, EUR/HUF | currency conversion |

After cleaning: **417 days** (`data/processed/daily.csv`) and **1,600 transactions**
(`data/processed/transactions.csv`) in 5 currencies. 364 "normal" days have step data; 33 trip days
(Graz, Vienna, Prague, Barcelona, Madrid, Budapest …) are kept apart.

![A year of steps](figures/02_steps_timeline.png)

## Finding 1: the city changes how much I walk

![Steps by city](figures/01_steps_by_city.png)

| City | Days | Median steps | Mean steps |
|---|---|---|---|
| Stockholm | 62 | 7,509 | 8,619 |
| Leoben | 86 | 5,834 | 6,542 |
| Istanbul | 159 | 5,790 | 5,980 |
| Manisa | 57 | 1,671 | 2,644 |

- **H0:** daily steps have the same distribution in all four cities. **H1:** at least one city differs.
- Steps are not normal (Shapiro–Wilk p < 0.03 in every city) and variances differ (Levene p = 0.0004),
  so the main test is **Kruskal–Wallis**: H = 93.3, **p = 4.3e-20** → reject H0. (One-way ANOVA agrees, p = 8e-22.)
- Pairwise Mann–Whitney with Bonferroni correction: every pair differs except **Istanbul vs Leoben (p = 1)**.
- Trip days are a different world: 19,542 steps on average vs 7,412 on normal days abroad (Welch t-test, p = 2e-11).
- Weekends do not differ from weekdays in any city (all p ≥ 0.1).

**City or weather?** Each city is also a season (Stockholm in summer, Leoben in winter and spring), so I
added the weather of each day to a regression on log(steps) (`src/test_city_vs_weather.py`):

| Model | R² |
|---|---|
| city only | 0.33 |
| weather only (temperature, rain, sunshine, daylight, weekend) | 0.07 |
| city + weather (without daylight) | 0.34 |

With weather held fixed, Stockholm days still have **×1.45** the steps of Istanbul days (95% CI 1.20–1.74),
Manisa **×0.32**, Leoben ×1.00. Temperature, rain and sunshine are not significant once the city is known.
Daylight hours are left out of the main model because they are almost the same thing as the season,
which is collinear with the city (with daylight in, the city effects get larger, not smaller).

## Finding 2: stairs give the city away

![Flights climbed by city](figures/05_flights_by_city.png)

A median Istanbul day has 11 flights of stairs (a hilly campus), Stockholm 4, Leoben 2, Manisa 1.
This is the feature the machine learning model relies on most (see below).

## Finding 3: I spend differently in each city

![Spending mix](figures/04_spending_mix.png)

Everyday card purchases on normal days I paid myself (Manisa, visits to Turkey and the first week in each
new city are excluded, see limitations):

- **Purchase size** (chi-square test of independence, groups <€5 / €5–15 / €15+): χ² = 55.2, dof = 4,
  **p = 3e-11**. Median purchase: Istanbul €4.02, Leoben €6.52, Stockholm €8.75.
- **Time of day** (morning / midday / afternoon / evening+night): χ² = 28.3, dof = 6, **p = 8e-5**.
  Only 15% of Leoben purchases happen after 19:00, against ~30% in Istanbul and Stockholm. Shops in a
  small Austrian town close early.
- **Category, Istanbul vs Stockholm** (Leoben has no shop names): χ² = 21.3, dof = 5, **p = 0.0007**.
  Food & drink is 57% of Istanbul purchases vs 43% in Stockholm; local transport 5% vs 15%.
- All expected cell counts are ≥ 14, so the chi-square approximation is valid.

## Finding 4: more walking, more spending

![Steps vs spending](figures/03_steps_vs_spending.png)

- Spearman correlation between daily steps and everyday spending on normal days: **ρ = 0.37, p = 8e-11**
  (n = 294). It is positive inside every city: Istanbul 0.22 (p = 0.005), Leoben 0.24 (p = 0.03),
  Stockholm 0.59 (p = 2e-6).
- Regression `log(spend + 1) ~ steps (thousands) + trip + city`: each extra 1,000 steps goes with
  **×1.09 spending** (95% CI 1.06–1.13, p = 5e-7). Being on a trip adds nothing on top (×0.95, p = 0.87):
  trips are expensive because I walk a lot, not because they are trips.
- This is a correlation. Walking more and spending more can both come from "being out of the house".

## Machine learning

`src/ml_models.py`, scikit-learn, 5-fold stratified cross-validation, compared with a majority-class baseline.

**Model A: which city was this day?** Features: steps, distance, flights climbed, weekday.

| Model | Accuracy |
|---|---|
| Baseline (always "Istanbul") | 0.44 |
| Decision tree (depth 3) | **0.65** |
| k-NN (k = 7, scaled) | 0.61 |
| Decision tree, week-blocked CV (whole weeks held out) | 0.63 |
| Decision tree + my own spending (3 cities) | 0.70 (baseline 0.54) |

Feature importance: flights 0.68, distance 0.32, steps and weekday 0. Istanbul is recognised best
(126 of 159 days); Stockholm is often confused with Leoben. The week-blocked result shows the score is not
just neighbouring days leaking into each other.

**Model B: what did I buy in Leoben?** The Austrian bank export has no shop names. I trained a model on
Istanbul + Stockholm purchases (category known) using amount relative to the city's median, hour and
weekday, to label Leoben purchases. It scored 0.67, the same as always guessing "food & drink".
**Negative result:** amount and time alone cannot recover what was bought, so Leoben stays uncategorised.

## Limitations

1. **City and season are mixed.** I was in each city in a different season. The weather control helps,
   but it cannot fully separate "Stockholm" from "summer".
2. **Price level.** Bigger purchases in Stockholm partly reflect Swedish prices, not more consumption.
   Comparisons use EUR at the daily ECB rate, not purchasing power.
3. **Cash** is not in any data. Prague was paid with a supplementary card (no statement available) and cash, so it was entered from phone notes.
4. **Housing cannot be compared.** Most dorm rent in Leoben and Stockholm was paid directly by my father,
   so rent is excluded from everyday spending.
5. **Manisa = family home.** My family paid there (and on visits to Turkey), so these days
   (`spending_reliable = False`) are dropped from spending tests but kept in step tests.
6. **First weeks:** the first week in Leoben (settling in) and in Stockholm (a friend visited and I paid
   for two) are flagged and dropped from spending tests.
7. **No shop names in Leoben** (TEB EUR export), so no category comparison there.
8. Some Turkish payments go to masked business names (QR / FAST); Bolt receipts say "Tallinn" even for
   Stockholm rides (company address). Both are flagged.
9. **One person, one year.** The results describe me, not people in these cities in general, and days are
   not independent of each other.

## Methods and decisions

- **City of each day** (`src/timeline.py`): from bank traces, e.g. the Turkish departure fee on the days I
  left Turkey or a purchase at Arlanda airport on the day I left Stockholm, plus my own trip list. Each day
  has `base` (the city I lived in, the group in the tests), `city` (where I actually was), `day_type`
  (base / trip / home_visit / travel), `confidence` and `evidence`.
- **Time zones:** Apple Health writes every timestamp with the +03:00 offset of the export. Steps are
  converted to UTC and then to the local time of the city I was in, so a "day" is a local day. Bank times
  (Turkish server time) are converted the same way; Wise times are already local.
- **Currency:** every transaction is converted to EUR with the ECB reference rate **of its own date**
  (previous business day on weekends; the last rate, 30 Oct 2026, is carried forward).
  `amount_eur = amount / rate`, and the rate used is stored in `fx_eur_per_unit`. EUR is the main unit
  because TRY lost ~17% against EUR during the year. Rate ranges: EUR/TRY 48.32 → 56.49,
  EUR/SEK 10.52–11.33, EUR/CZK 24.08–24.56, EUR/HUF 349.5–396.4.
- **Everyday spending** (`is_everyday`): food, groceries, local transport, shopping and similar. Rent,
  flights, subscriptions, large one-off and online purchases are left out because they reflect planning,
  not daily life in a city. Top-ups from my Turkish bank to my own Wise account are `internal`, so the
  same money is not counted twice.
- **Privacy:** raw exports (IBANs, full names, card numbers) are never committed (`.gitignore`). Names in
  transfers are replaced with `person (masked)` and card numbers with `card`.

## Repository

```
data/raw/         original exports, NOT on GitHub (only weather, FX, phone notes and hourly steps are)
data/processed/   daily.csv (one row per day), transactions.csv (one row per transaction)
figures/          charts used in this README
results/          model outputs
src/
  extract_health.py      Apple Health XML -> hourly steps / distance / flights (UTC)
  parse_transactions.py  bank + Wise exports -> one transaction table
  timeline.py            which city I was in on each day, with evidence
  build_dataset.py       FX, categories, city, weather -> daily.csv + transactions.csv
  test_steps.py          Finding 1 (Kruskal–Wallis, Mann–Whitney, Welch)
  test_city_vs_weather.py  city vs weather regression
  explore_bins.py        Finding 3 (chi-square tests)
  test_steps_spending.py Finding 4 (Spearman, regression)
  ml_models.py           machine learning
  export_tree.py         exports the decision tree for the site game (docs/city_tree.json)
  make_figures.py        all figures
```

**How to run** (tested with Python 3.13, pandas 3.0, scikit-learn 1.9):
```
pip install -r requirements.txt
python src/extract_health.py "path/to/export.xml"   # needs my Health export
python src/parse_transactions.py                   # needs my bank exports
cd src && python build_dataset.py
```
The processed tables are in the repository, so every test, model and figure can be reproduced without the
raw files:
```
cd src
python test_steps.py
python test_city_vs_weather.py
python explore_bins.py
python test_steps_spending.py
python ml_models.py
python make_figures.py
```

## AI usage

I used Claude (Anthropic) through Claude Code as an assistant throughout this project; commits it helped with are marked `Co-Authored-By: Claude`. It wrote most of the code, figures and site and helped explain the results. The topic, all of the data and the project decisions are my own.
