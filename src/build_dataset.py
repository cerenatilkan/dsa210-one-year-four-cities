"""Build the final analysis tables.

Inputs  : data/interim/transactions_raw.csv   (parse_transactions.py)
          data/raw/health_hourly_utc.csv       (extract_health.py)
          data/raw/fx/eurofxref-hist.csv       (ECB reference rates)
          src/timeline.py                      (where I was on each day)
Outputs : data/processed/transactions.csv      one row per transaction
          data/processed/daily.csv             one row per day (steps + spending + city)
"""
import os, re
import pandas as pd
from zoneinfo import ZoneInfo

from timeline import SEGMENTS, TZ, TRIPS, SPEND_NOTES

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "data")
FIRST_DAY, LAST_DAY = "2025-10-01", "2026-11-21"   # 22 Nov = export day, incomplete


# ------------------------------------------------------------------ timeline
def timeline_table():
    rows = []
    for s in SEGMENTS:
        for day in pd.date_range(s["start"], s["end"]):
            rows.append(dict(date=day.date(), **{k: v for k, v in s.items() if k not in ("start", "end")}))
    t = pd.DataFrame(rows)
    for day, (city, country) in TRIPS.items():
        i = t.index[t.date == pd.Timestamp(day).date()]
        assert len(i) == 1, day
        t.loc[i, ["city", "country", "day_type", "confidence", "evidence", "tz"]] = \
            [city, country, "trip", "high", "confirmed trip (my own list)", TZ[country]]
    t["spend_note"] = t.date.astype(str).map(SPEND_NOTES).fillna("")
    dup = t[t.date.duplicated()]
    assert dup.empty, f"overlapping segments: {dup.date.tolist()}"
    full = pd.date_range(FIRST_DAY, LAST_DAY).date
    missing = set(full) - set(t.date)
    assert not missing, f"days without a city: {sorted(missing)[:5]}"
    return t.set_index("date")


# ------------------------------------------------------------------ FX
def fx_table():
    fx = pd.read_csv(os.path.join(D, "raw", "fx", "eurofxref-hist.csv"), usecols=["Date", "TRY", "SEK", "HUF", "CZK", "USD"])
    fx["Date"] = pd.to_datetime(fx["Date"])
    fx = fx[fx.Date >= "2025-09-01"].sort_values("Date").set_index("Date").astype(float)
    # ECB publishes on working days only -> carry the last rate forward
    # (weekends / holidays, and everything after the bundled file's last date)
    days = pd.date_range(fx.index.min(), LAST_DAY)
    fx = fx.reindex(days).ffill()
    fx["EUR"] = 1.0
    return fx


# ------------------------------------------------------------------ categories
CATS = [  # (category, regex on merchant) – first match wins
    ("housing", r"unity kista|wohnraum|airbnb|hotel"),
    ("travel_flights_bus", r"pegasus|sunexpress|thy|scandinavian airlines|flixbus|tallink|gur-sel turizm|departure fee|kentas"),
    ("transport_local", r"sehir hatlari|\bsl app|uber \*trip|uberride|bolt|voi |voi tech|bkk automa|istanbulkart|izmirimkart|flygbussarna|toplu tasi|estram|beltur|yandex go"),
    ("groceries", r"kuruyemis|sarkuteri|\bica\b|hemkop|coop |willys|lidl|file f|file market|şok-|migros|macrocenter|getir|orkoy mandira|lennon gida|baskent ak gida|kurtkoy m m m"),
    ("convenience_vending", r"petrol|7-eleven|pressbyran|otomat|mopas"),
    ("food_drink", r"gida|kafe|kebap|dondurma|\bsam et\b|kunefe|katmer|potato lab|molecule|saltbae|nata|pilav|pacotta|pizza restaurant|boop|kurnakoy bahc|harmande|fika|burger|kfc|starbucks|sbx |espresso|gelato|glass|pizza|kahve|cafe|caff|coffee|konditori|bakery|boulangerie|bullar|brod|krumel|mr cake|poke|subway|taco|restaurang|ristorante|italiano|mangal|tantuni|grek|balkan|five guys|max burgers|greasy|fishery|pickwick|bubs|frankys|funky chicken|kladdkakan|deglabbet|fabrique|evas|lindqvist|pascal|honeycomb|ben & jerry|holy greens|don felice|delselius|omnipollo|caffeine|yemeksepet|yemekpay|uber eats|simit|hafiz mustafa|helvaci|kurabiyeci|pastane|muhallebi|borekci|künefe|tuzla iskele|tavuk d|sinop manti|bubble truck|coj kahve|zula|kucuk ev|küçük ev|lezzona|kopuklu|salt fried|cibo|cay bahcesi|amata|aybah|gelateria|blue bird|zero point|butykay|i love bp|roni abc|magyar|pichler|kd kadikoy|sabanci ün|sabanci univ|kasdas|lezzet|kebab|helopay|fadya|foodcourt|gkikungshallen|bastard burger|guntherska|thelins|dregs|paganini|lager 157|le sthlm|glr gamla|kennys|random bag|tayfun parlak"),
    ("shopping_clothes_beauty", r"victorias secret|boyner|flying tiger|kozmetik|watson|\bhm se|h&m|uniqlo|zara|pull ?& ?bear|bershka|stradivarius|gina tricot|brandy|ahlens|normal |kicks|lyko|body shop|sephora|watsons|gratis|rossmann|yves rocher|korendy|mavi|chakra|eceninbutigi|mall of scand|nordic designs|subdued|lens avm|hilltown avm|work-square|mrdiy|urart|tobacco|take off|sweshop|arlanda walk|trendyol|amazon\.com|teknosa|ikea|rusta|kcl cayirova|viaport avm|magnesia|kirmizi kedi|stor sweshop|atm shop"),
    ("entertainment_culture", r"biletix|filmstaden|museum|museet|nobelmuseet|vikingaliv|sightseeing|festipay|fotograf"),
    ("health", r"apotek|eczane|apoteket"),
    ("public_services", r"belediye|parki|sabiha gokcen hd"),
    ("subscriptions_digital", r"apple\.com|amazonprime|amazonprİme|google|youtube|mobimatter|aws\.amazon|paypal|rnd yazilim|osym"),
    ("cargo_services", r"kargo|mng - spil|yeni manisa yapi|gateway"),
    ("fees_taxes", r"kambiyo|wise fee|bank fee|yurt dışı çıkış"),
]


def categorize(row):
    m = norm(row.merchant_raw)
    if isinstance(row.get("category_hint"), str):
        return row.category_hint
    if row.txn_type not in SPENDING_TYPES:
        return "not_spending"                 # transfers to people/self, top-ups, FX
    if row.txn_type == "cash_withdrawal":
        return "cash"
    if row.txn_type == "rent":
        return "housing"
    if row.txn_type in ("fee", "tax"):
        return "fees_taxes"
    if row.source == "teb_eur" and row.txn_type in ("card", "refund"):
        return "unknown_no_merchant"          # TEB EUR export has no merchant names
    if "moka united" in m or "business via fast" in m or "qr/pk" in m:
        return "unknown_masked_merchant"
    for cat, rx in CATS:
        if re.search(rx, m):
            return cat
    if row.txn_type == "refund":
        return "refund_unknown"
    return "other"


def norm(x):
    """lower-case that copes with Turkish İ/I (str.lower turns 'İ' into 'i' + dot)."""
    if pd.isna(x):
        return ""
    return str(x).replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")


SPENDING_TYPES = {"manual", "card", "refund", "rent", "transfer_business", "fee", "tax", "cash_withdrawal"}
EVERYDAY_CATS = {"public_services", "groceries", "convenience_vending", "food_drink", "transport_local",
                 "shopping_clothes_beauty", "entertainment_culture", "health",
                 "unknown_no_merchant", "unknown_masked_merchant", "other"}
ONLINE_RX = r"korendy|moka united|paytr|apple\.com|amazon|google|youtube|mobimatter|aws|paypal|trendyol|sephora\.com|watsons\.com|bershka\.com|pullandbear\.com|eceninbutigi|pegasus|sunexpress|thy|flixbus|airbnb|hotel|scandinavian airlines|tallink|rnd yazilim|osym|yemeksepet|yemekpay|uber eats|getir|gateway"


def main():
    tl = timeline_table()
    fx = fx_table()
    tx = pd.read_csv(os.path.join(D, "interim", "transactions_raw.csv"), parse_dates=["date"])
    tx = tx[tx.date <= LAST_DAY].copy()

    # --- FX normalisation
    rate = lambda cur, day: fx.at[pd.Timestamp(day), cur]
    tx["fx_eur_per_unit"] = [1 / rate(c, d) for c, d in zip(tx.currency, tx.date)]
    tx["amount_eur"] = (tx.amount * tx.fx_eur_per_unit).round(2)
    tx["amount_try"] = (tx.amount_eur * [rate("TRY", d) for d in tx.date]).round(2)
    # Large unexplained one-off payments (tuition/rent paid through Moka etc.)
    tx["category"] = tx.apply(categorize, axis=1)
    tx.loc[(tx.category == "unknown_masked_merchant") & (tx.amount_eur.abs() >= 150), "category"] = "large_payment_unknown"

    tx["is_spending"] = tx.txn_type.isin(SPENDING_TYPES)
    tx["is_online"] = tx.merchant_raw.map(norm).str.contains(ONLINE_RX)
    tx["is_everyday"] = tx.is_spending & tx.category.isin(EVERYDAY_CATS) & ~tx.is_online
    tx["spend_eur"] = (-tx.amount_eur).where(tx.is_spending, 0.0)   # positive = money out

    # --- where was I?
    d = tx.date.dt.date
    tx["city"] = d.map(tl.city)
    tx["base"] = d.map(tl.base)
    tx["day_type"] = d.map(tl.day_type)
    # A Garanti card swipe (non-online) on a day I was abroad is suspicious -> flag
    abroad = d.map(tl.country) != "TR"
    tx["flag"] = ""
    tx.loc[(tx.source == "garanti_try") & abroad & tx.is_everyday & (tx.day_type != "travel"), "flag"] = "TR card used while abroad?"
    tx.loc[(tx.source.str.startswith("wise_sek")) & (tx.merchant_raw.str.contains("Tallinn", na=False)) & tx.merchant_raw.str.contains("Bolt", na=False), "flag"] = "Bolt bills from Tallinn HQ; ride was in Stockholm"

    # --- local time of day
    # Bank times (Garanti, TEB) are Turkish server time -> convert to the city's zone.
    # Wise times are already local: Arlanda purchase 11:00 on 5 Sep + Sabiha Gökçen
    # purchase 17:18 TR time only fits a ~3.5h flight if 11:00 was Stockholm time.
    tz_city = d.map(tl.tz)
    def local_hour(row, tzname):
        if not isinstance(row.time, str) or not row.time:
            return None
        t = pd.Timestamp(f"{row.date.date()} {row.time}")
        if row.time_tz.startswith("Europe/Istanbul"):
            t = t.tz_localize("Europe/Istanbul").tz_convert(tzname)
        return t.hour + t.minute / 60
    tx["local_hour"] = [local_hour(r, z) for r, z in zip(tx.itertuples(), tz_city)]
    tx["time_bin"] = pd.cut(tx.local_hour, [0, 6, 11, 15, 19, 24], right=False,
                            labels=["night_00_06", "morning_06_11", "midday_11_15", "afternoon_15_19", "evening_19_24"])
    tx["amount_bin"] = pd.cut(tx.spend_eur, [0, 5, 15, 40, float("inf")], right=False,
                              labels=["<5", "5-15", "15-40", "40+"]).where(tx.spend_eur > 0)

    cols = ["txn_id", "date", "time", "time_tz", "local_hour", "time_bin", "amount_bin", "source", "txn_type", "amount", "currency",
            "amount_eur", "amount_try", "fx_eur_per_unit", "merchant_raw", "category",
            "is_spending", "is_everyday", "is_online", "spend_eur", "city", "base", "day_type", "flag", "posted_date"]
    tx["date"] = tx.date.dt.date
    tx[cols].to_csv(os.path.join(D, "processed", "transactions.csv"), index=False)

    # --- health: UTC hours -> local day of the city I was in
    h = pd.read_csv(os.path.join(D, "raw", "health_hourly_utc.csv"), parse_dates=["utc_hour"])
    approx_day = (h.utc_hour + pd.Timedelta(hours=2)).dt.date
    h = h[(approx_day >= pd.Timestamp(FIRST_DAY).date()) & (approx_day <= pd.Timestamp(LAST_DAY).date())]
    approx_day = (h.utc_hour + pd.Timedelta(hours=2)).dt.date
    tzs = approx_day.map(tl.tz)
    h["local_date"] = [u.tz_convert(ZoneInfo(z)).date() for u, z in zip(h.utc_hour, tzs)]
    hd = h.pivot_table(index="local_date", columns="metric", values="value", aggfunc="sum")

    # --- daily table
    days = pd.Index(pd.date_range(FIRST_DAY, LAST_DAY).date, name="date")
    daily = tl.reindex(days).copy()
    for m in ("steps", "distance_km", "flights"):
        daily[m] = hd[m].reindex(days) if m in hd else None
    daily["steps"] = daily.steps.fillna(0).round().astype(int)
    daily["distance_km"] = daily.distance_km.fillna(0).round(2)
    daily["flights"] = daily.flights.fillna(0).round().astype(int)
    daily["health_missing"] = daily.steps < 100     # phone not carried / off

    sp = tx[tx.is_spending].copy()
    g = sp.groupby("date")
    daily["spend_eur_total"] = g.spend_eur.sum().reindex(days).fillna(0).round(2)
    ev = sp[sp.is_everyday]
    daily["spend_eur_everyday"] = ev.groupby("date").spend_eur.sum().reindex(days).fillna(0).round(2)
    daily["n_card_txns"] = sp[sp.txn_type.isin(["card", "transfer_business"]) & ~sp.is_online].groupby("date").size().reindex(days).fillna(0).astype(int)
    cat = ev.pivot_table(index="date", columns="category", values="spend_eur", aggfunc="sum")
    for c in sorted(EVERYDAY_CATS):
        daily["eur_" + c] = (cat[c].reindex(days).fillna(0).round(2) if c in cat else 0.0)

    # --- weather of the base city (Open-Meteo archive, downloaded as CSV per city)
    # On trip days I was elsewhere, so weather columns are left empty there.
    w = []
    for city in ["Istanbul", "Manisa", "Leoben", "Stockholm"]:
        x = pd.read_csv(os.path.join(D, "raw", "weather", f"{city.lower()}.csv"), skiprows=3)
        x.columns = ["date", "temp_c", "rain_mm", "sunshine_s", "daylight_s"]
        x["base"] = city
        w.append(x)
    w = pd.concat(w)
    w["date"] = pd.to_datetime(w.date).dt.date
    w["sunshine_h"] = (w.sunshine_s / 3600).round(1)
    w["daylight_h"] = (w.daylight_s / 3600).round(1)
    w = w.set_index(["date", "base"])[["temp_c", "rain_mm", "sunshine_h", "daylight_h"]]
    keys = list(zip(daily.index, daily.base))
    for col in w.columns:
        daily[col] = [w[col].get(k) for k in keys]
        daily.loc[daily.day_type.isin(["trip", "travel"]), col] = None

    # Days where my own cards do NOT reflect what I consumed:
    # Manisa = family home (family paid), home visits/travel, first weeks.
    daily["spending_reliable"] = ~((daily.base == "Manisa") | daily.day_type.isin(["home_visit", "travel"])
                                   | (daily.spend_note != ""))
    dt = pd.to_datetime(daily.index)
    daily.insert(0, "weekday", dt.day_name())
    daily.insert(1, "is_weekend", dt.weekday >= 5)
    daily.insert(2, "month", dt.strftime("%Y-%m"))
    daily.to_csv(os.path.join(D, "processed", "daily.csv"))
    print(daily.groupby("base").agg(days=("steps", "size"), steps_mean=("steps", "mean"),
                                    eur_everyday_mean=("spend_eur_everyday", "mean")).round(1))


if __name__ == "__main__":
    main()
