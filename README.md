# One year, four cities, one me

Within one year I lived in four different cities: **Istanbul → Leoben → Stockholm → Manisa → Istanbul**.
This project treats that as a **natural experiment**: the person stays the same (me), and the one big
thing that changes is the city. The question: *Does the city I live in change how much I move (steps)
and how I spend money?*

## Data sources

| Source | Period | What it contains | Note |
|---|---|---|---|
| Garanti (TRY) | Oct 2025–Nov 2026 | card purchases, FAST transfers, bank labels | days in Turkey + online subscriptions |
| TEB EUR account | Feb–Aug 2026 | card purchases in Austria, Helsinki/Tallinn | **no merchant names**, only amount + time |
| TEB TRY account | May–Sep 2026 | Budapest trip (paid from the TRY account) | merchant names truncated |
| Wise SEK / EUR / TRY | Jul–Oct 2026 | card purchases in Stockholm, rent | merchant name + city |
| Apple Health | Oct 2025–Nov 2026 | steps, walking distance, flights climbed | single source (iPhone), no double counting |
| Open-Meteo archive | Oct 2025–Nov 2026 | daily temperature, rain, sunshine, daylight (4 main cities) | `data/raw/weather/`, one CSV per city |
| ECB reference rates | 2025–2026 | EUR/TRY, EUR/SEK, EUR/HUF … | the last rate (30 Oct 2026) is carried forward |

## Folder structure

```
data/raw/         original exports (NOT on GitHub, see .gitignore)
data/interim/     parsed table before city / FX are added (.gitignore)
data/processed/   analysis tables (anonymised)
  transactions.csv  one row per transaction
  daily.csv         one row per day: city + steps + spending
results/          model outputs
src/
  extract_health.py     Apple Health XML -> hourly steps / distance (UTC)
  parse_transactions.py bank / Wise files -> one transaction table
  timeline.py           which city I was in on each day (with evidence)
  build_dataset.py      FX conversion, categories, city, daily table
  test_*.py, explore_bins.py   hypothesis tests
  ml_models.py          machine learning part
```

Run order:
```
python src/extract_health.py "path/to/export.xml"
python src/parse_transactions.py
cd src && python build_dataset.py
```

## Currency (FX) method

- **Source:** European Central Bank (ECB) *euro foreign exchange reference rates*, daily.
  File: `data/raw/fx/eurofxref-hist.csv` (the official ECB `eurofxref-hist` file, taken from the copy
  shipped inside the open-source `CurrencyConverter` Python package).
- **Which rate:** every transaction is converted with the ECB rate **of its own date** (that day's rate,
  not an average). The ECB publishes no rates on weekends and holidays, so those days use the previous
  business day's rate. The last rate in the file is 30 Oct 2026; transactions from 31 Oct to 21 Nov 2026
  use that last rate.
- **Formula:** ECB rates are quoted as "1 EUR = x units". `amount_eur = amount / rate(currency, date)`,
  `amount_try = amount_eur × EUR/TRY(date)`. The rate used for each row is stored in `fx_eur_per_unit`.
- **Rate ranges over the period (Oct 2025 – Nov 2026):**
  EUR/TRY 48.32 → 56.49 · EUR/SEK 10.52 – 11.33 · EUR/CZK 24.08 – 24.56 · EUR/HUF 349.5 – 396.4
- **Why EUR is the main unit:** TRY lost ~17% against EUR in this period; comparing in TRY would make
  inflation look like "spending more".
- **Note:** these are market reference rates, not the rates my banks applied. The real bank rates
  (TEB FX sale, Wise conversion, Turkish FX tax) can differ by a few %; fees paid are kept separately
  in the `fees_taxes` category.

## Key decisions (and why)

- **City assignment (`timeline.py`):** the city of each day comes from traces in the bank data. For
  example, the Garanti *departure fee* (15 Feb, 17 May, 2 Jul) marks the days I left Turkey; a Wise
  purchase at Arlanda airport (5 Sep) marks the return from Stockholm. Every row has a `confidence`
  and an `evidence` column.
- **`base` vs `city`:** `base` is the main city of that period (the "group" in the analysis); `city` is
  where I actually was that day. Trip days (`trip`), visits to Turkey (`home_visit`) and travel days
  (`travel`) are marked separately and can be left out of the main tests.
- **Time zones:** Apple Health writes every timestamp with the +03:00 offset of the export. Steps are
  converted to UTC first and then to the local time of the city I was in, so a "day" is really a local day.
- **Currency:** the main unit is **EUR** (comparing in TRY would mislead because TRY lost value fast this
  year). Every transaction has `amount_eur` and `amount_try`, both at that day's ECB rate.
- **`is_everyday`:** everyday-life spending (food, groceries, local transport, shopping …). Rent, flights,
  subscriptions, large one-off payments and online shopping are excluded, because they reflect planning,
  not everyday behaviour in a city.
- **Privacy:** names in person-to-person transfers are replaced with `person (masked)`; card numbers,
  IBANs and account numbers are not in the processed files.

## Known limitations

1. **Cash spending** is mostly not in any data.
2. **Prague trip** (13–15 Mar) was paid with my father's card / cash, so there is no bank trace. The
   expenses were entered by hand from my phone notes (`data/raw/manual/prague_notes.csv`, CZK,
   `source = manual_notes`).
3. **Housing (rent / dorm) cannot be compared:** most of the Leoben and Stockholm dorm fees were paid
   directly by my father. Wise has only one UNITY Kista payment (~7,000 SEK per month). That is why
   `housing` is not part of the everyday spending analysis (`is_everyday`).
4. **Manisa = family home:** on Manisa days (and on visits to Turkey) my family paid for most things.
   `spending_reliable = False` in `daily.csv` marks these days; they are dropped from spending tests but
   kept in step tests.
5. Large card top-ups from Garanti to Wise (via Moka United: 74k / 30k / 20k / 5k TL) are counted as
   transfers to my own account (`internal`); otherwise the same money would be counted twice.
6. **The TEB EUR export has no merchant names** → ~96% of Leoben spending has no category, so the
   category comparison (chi-square) cannot include Leoben.
7. Some payments in Turkey go to masked business names via QR / FAST → `unknown_masked_merchant`.
8. Bolt (taxi / scooter) is a Tallinn-based company, so its receipts say "Tallinn" even for rides in
   Stockholm; these rows are flagged.
9. Oct–Dec 2025 is covered only by the Garanti export (I was in Istanbul the whole time), so this
   period mainly adds extra Istanbul days to the baseline.
10. Amount groups (`amount_bin`) partly reflect each country's **price level** (Stockholm is expensive):
    "bigger purchases" does not always mean "consuming more".
11. Times: Garanti / TEB times are Turkish server time → converted to the city's local time. Wise times
    are already local (Arlanda 11:00 + Sabiha Gökçen 17:18 Turkish time on 5 Sep only fits this way).
12. **First weeks:** in my first week in Stockholm (3–9 Jul) a friend was visiting and I paid for two,
    plus I bought things for the dorm; the first week in Leoben (17–23 Feb) was also a settling-in period.
    These days are marked with `spend_note` and dropped from spending tests (`spending_reliable = False`).
13. **Trips** (Graz, Vienna, Venice, Barcelona, Madrid, Bratislava, Salzburg, Munich, Maribor …) come
    from my own list in `timeline.py` → `TRIPS`, with `day_type = trip`. The main city comparison uses
    only `day_type = base` days; trips are looked at as a separate group.
