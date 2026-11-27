"""Where was I on each day? (local dates, inclusive)

Built from evidence in the bank data; `confidence` says how sure it is and
`evidence` says why. Rows marked confidence="to_confirm" need my own check.

base      = the long-stay city of that period (the "treatment" in the study)
city      = where I actually was that day (differs on trips / home visits)
day_type  = base | trip | home_visit | travel
"""
TZ = {"TR": "Europe/Istanbul", "AT": "Europe/Vienna", "CZ": "Europe/Prague",
      "HU": "Europe/Budapest", "SE": "Europe/Stockholm", "FI": "Europe/Helsinki",
      "EE": "Europe/Tallinn", "IT": "Europe/Rome", "ES": "Europe/Madrid",
      "SK": "Europe/Bratislava", "DE": "Europe/Berlin", "SI": "Europe/Ljubljana"}


def seg(start, end, city, country, base, day_type, confidence, evidence):
    return dict(start=start, end=end, city=city, country=country, base=base,
                day_type=day_type, confidence=confidence, evidence=evidence, tz=TZ[country])


SEGMENTS = [
    seg("2025-10-01", "2025-12-31", "Istanbul", "TR", "Istanbul", "base", "high",
        "confirmed Istanbul; Garanti Q4 2025 export"),
    seg("2026-01-01", "2026-01-16", "Istanbul", "TR", "Istanbul", "base", "high",
        "confirmed; Garanti card at Sabancı campus"),
    seg("2026-01-17", "2026-02-13", "Manisa", "TR", "Manisa", "base", "high",
        "confirmed; family home, family paid most expenses"),
    seg("2026-02-14", "2026-02-15", "Istanbul", "TR", "Istanbul", "base", "high",
        "confirmed; Akasya / Istanbulkart 14 Feb, departure fee 15 Feb"),
    seg("2026-02-16", "2026-02-16", "Istanbul->Leoben", "AT", "Leoben", "travel", "high",
        "airport duty free 16 Feb 07:53 (TR time); first TEB EUR swipes 16 Feb afternoon"),
    seg("2026-02-17", "2026-03-12", "Leoben", "AT", "Leoben", "base", "high", "TEB EUR card daily"),
    seg("2026-03-13", "2026-03-15", "Prague", "CZ", "Leoben", "trip", "high",
        "confirmed; paid with supplementary card/cash -> spending from my phone notes (manual_notes)"),
    seg("2026-03-16", "2026-05-11", "Leoben", "AT", "Leoben", "base", "high", "TEB EUR card daily"),
    seg("2026-05-12", "2026-05-12", "Leoben->Istanbul", "TR", "Leoben", "travel", "high",
        "confirmed Istanbul 12-18 May; TEB EUR swipes until 17:37 -> evening flight"),
    seg("2026-05-13", "2026-05-17", "Istanbul", "TR", "Leoben", "home_visit", "high",
        "Garanti: Sabancı, Zorlu, Viaport; departure fee 17 May"),
    seg("2026-05-18", "2026-05-18", "Istanbul->Leoben", "AT", "Leoben", "travel", "high",
        "duty free 18 May 09:00, TEB EUR again 14:18"),
    seg("2026-05-19", "2026-05-23", "Leoben", "AT", "Leoben", "base", "high", "TEB EUR card"),
    seg("2026-05-24", "2026-05-26", "Budapest", "HU", "Leoben", "trip", "high",
        "TEB TRY card: BKK (Budapest transit) 24-26 May, Festipay, Hungarian merchants"),
    seg("2026-05-27", "2026-06-21", "Leoben", "AT", "Leoben", "base", "high", "TEB EUR card; last txn 21 Jun"),
    seg("2026-06-22", "2026-06-22", "Leoben->Manisa", "TR", "Manisa", "travel", "medium", "gap day between last TEB and first Garanti"),
    seg("2026-06-23", "2026-07-01", "Manisa", "TR", "Manisa", "base", "high",
        "Garanti: Yurtiçi Kargo Manisa, 5M Magnesia, Hilltown (İzmir); family home, family paid most expenses"),
    seg("2026-07-02", "2026-07-02", "Manisa->Stockholm", "SE", "Stockholm", "travel", "high", "departure fee 2 Jul; eSIM bought 23:55"),
    seg("2026-07-03", "2026-08-14", "Stockholm", "SE", "Stockholm", "base", "high", "Wise SEK card daily"),
    seg("2026-08-15", "2026-08-15", "Helsinki", "FI", "Stockholm", "trip", "high",
        "confirmed; Uber + Arlanda 15 Aug morning, TEB EUR card"),
    seg("2026-08-16", "2026-08-16", "Tallinn", "EE", "Stockholm", "trip", "high",
        "confirmed; TEB EUR card, airport bus back 16 Aug 22:26"),
    seg("2026-08-17", "2026-09-04", "Stockholm", "SE", "Stockholm", "base", "high", "Wise SEK card daily"),
    seg("2026-09-05", "2026-09-05", "Stockholm->Istanbul", "TR", "Manisa", "travel", "high", "Arlanda 10:53, Sabiha Gökçen 17:18"),
    seg("2026-09-06", "2026-09-25", "Manisa", "TR", "Manisa", "base", "high",
        "confirmed; living in family home, family paid most expenses"),
    seg("2026-09-26", "2026-10-26", "Istanbul", "TR", "Istanbul", "base", "high",
        "Garanti: Kurtköy, Kadıköy, Sabancı campus vending from 26 Sep"),
    seg("2026-10-27", "2026-10-30", "Manisa", "TR", "Istanbul", "home_visit", "high",
        "confirmed: visited family in Manisa 27-31 Oct"),
    seg("2026-10-31", "2026-10-31", "Manisa->Istanbul", "TR", "Istanbul", "travel", "high",
        "confirmed: returned to Istanbul around midnight 31 Oct"),
    seg("2026-11-01", "2026-11-21", "Istanbul", "TR", "Istanbul", "base", "high", "Garanti card"),
]

# Day trips / short trips from the base city, confirmed by me (22 Nov 2026).
# These override `city`/`country` and set day_type="trip" on top of SEGMENTS.
TRIPS = {
    "2026-02-21": ("Graz", "AT"),
    "2026-03-06": ("Graz", "AT"),
    "2026-03-07": ("Vienna", "AT"),
    "2026-03-21": ("Vienna", "AT"),
    "2026-03-28": ("Venice", "IT"),
    "2026-03-29": ("Barcelona", "ES"),
    "2026-03-30": ("Barcelona", "ES"),
    "2026-03-31": ("Barcelona", "ES"),
    "2026-04-01": ("Madrid", "ES"),
    "2026-04-02": ("Madrid", "ES"),
    "2026-04-03": ("Madrid", "ES"),
    "2026-04-09": ("Bratislava", "SK"),
    "2026-04-18": ("Klagenfurt", "AT"),
    "2026-04-29": ("Salzburg", "AT"),
    "2026-04-30": ("Salzburg", "AT"),
    "2026-05-01": ("Graz", "AT"),
    "2026-05-02": ("Vienna", "AT"),
    "2026-05-03": ("Graz", "AT"),
    "2026-05-07": ("Munich", "DE"),
    "2026-05-08": ("Munich", "DE"),
    "2026-05-09": ("Salzburg", "AT"),
    "2026-05-31": ("Graz", "AT"),
    "2026-06-04": ("Hallstatt", "AT"),
    "2026-06-06": ("Vienna", "AT"),
    "2026-06-07": ("Maribor", "SI"),
}

# Days whose spending is inflated for reasons other than the city itself.
SPEND_NOTES = {
    **{f"2026-02-{d:02d}": "first week in Leoben: setting up the room" for d in range(17, 24)},
    **{f"2026-07-{d:02d}": "first week in Stockholm: friend visiting, I paid for two + dorm shopping" for d in range(3, 10)},
}
