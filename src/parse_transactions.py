"""Parse all bank / Wise exports into one transactions table.

Sources
- Garanti (TRY, Turkey): real .xls (BIFF) -> xlrd
- TEB EUR account (Austria + Helsinki/Tallinn trip): .xls that is really an HTML table
- TEB TRY account (Budapest trip + a few TRY card payments): HTML table
- Wise SEK / EUR / TRY balances (Stockholm): CSV

Output: data/interim/transactions_raw.csv (no city yet, no FX yet)
Person names in P2P transfers are replaced with a generic label so the
processed data can live in a public repo.
"""
import os, re, glob
import pandas as pd
import xlrd
import lxml.html

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "data", "raw")
OUT = os.path.join(HERE, "..", "data", "interim")


# My own name is needed to recognise transfers between my own accounts, but it
# should not be hard-coded in a public repo -> read it from a local, git-ignored file.
_OWNER_FILE = os.path.join(RAW, "owner_name.txt")
OWNER = open(_OWNER_FILE, encoding="utf-8").read().strip().lower() if os.path.exists(_OWNER_FILE) else ""


def is_owner(name):
    n = str(name).lower().replace("ı", "i").replace("İ".lower(), "i")
    o = OWNER.replace("ı", "i")
    return bool(o) and all(part in n for part in o.split())


def mask_card(text):
    """'İADE -123456******1234' -> 'İADE -card'"""
    return re.sub(r"\d{4,6}\*+\d{4}", "card", str(text))


def tr_num(s):
    """'1.534,11' -> 1534.11"""
    s = str(s).strip().replace(".", "").replace(",", ".")
    return float(s) if s else None


# ---------------------------------------------------------------- TEB (HTML)
def parse_teb(path, currency, source):
    doc = lxml.html.parse(path).getroot()
    rows = []
    for tr in doc.xpath("//tr"):
        cells = [c.text_content().strip() for c in tr.xpath("./td|./th")]
        if len(cells) == 7 and re.match(r"\d\d/\d\d/\d{4}$", cells[0]):
            rows.append(cells)
    df = pd.DataFrame(rows, columns=["tarih", "valor", "saat", "aciklama", "tutar", "bakiye", "dekont"])
    out = []
    for r in df.itertuples():
        desc = re.sub(r"[\x00-\x1f]", "", r.aciklama).strip()
        amount = tr_num(r.tutar)
        posted = pd.to_datetime(r.tarih, format="%d/%m/%Y")
        valor = pd.to_datetime(r.valor, format="%d/%m/%Y")
        # card rows: "POS 4290 13:36:47 <masked card no> 20260526 Pichler Ku" (TRY)
        #            "13:36:47 <masked card no> 20260526"                    (EUR, no merchant!)
        m = re.match(r"(?:POS \d+ )?(\d\d:\d\d:\d\d) \d{6}\*+\d+ \d{8}\s*(.*)$", desc)
        merchant, ttype, time = "", "other", r.saat + ":00"
        if m:
            ttype = "card"
            time = m.group(1)
            merchant = m.group(2).strip()
        elif "PsnIade" in desc or "ters işlemidir" in desc:
            ttype = "refund"
            merchant = desc.split("/V/")[-1].strip() if "/V/" in desc else ""
        elif "Kambiyo Gider Vergisi" in desc:
            ttype = "fee"; merchant = "Kambiyo Gider Vergisi (FX tax)"
        elif "Döviz satış" in desc:
            ttype = "fx_conversion"
        elif "para yatırma" in desc.lower():
            ttype = "top_up"; merchant = "deposit (family)" if desc != "Hesaba para yatırma" else "deposit"
        elif re.match(r"^\d\d:\d\d:\d\d \d{6}\*", desc):  # reversal-like row with no date
            ttype = "refund"
        # For card rows the value date ("valör") is usually the real purchase day
        # and the posting date can lag a few days (offline / batch settlement).
        date = min(posted, valor) if ttype in ("card", "fee") else posted
        out.append(dict(source=source, date=date.date(), time=time,
                        time_tz="Europe/Istanbul (bank server time)",
                        amount=amount, currency=currency, txn_type=ttype,
                        merchant_raw=merchant, description=desc if ttype != "top_up" else "deposit",
                        posted_date=posted.date(), ref=r.dekont))
    return pd.DataFrame(out)


# ---------------------------------------------------------------- Garanti (xls)
def parse_garanti(path):
    sh = xlrd.open_workbook(path).sheets()[0]
    rows = [sh.row_values(i) for i in range(sh.nrows)]
    rows = [r for r in rows if re.match(r"\d\d/\d\d/\d{4}$", str(r[0]))]
    out = []
    for tarih, aciklama, etiket, tutar, bakiye, dekont in rows:
        ts = pd.to_datetime(dekont[:19], format="%Y-%m-%d-%H.%M.%S", errors="coerce")
        date = pd.to_datetime(tarih, format="%d/%m/%Y").date()
        desc = aciklama.strip()
        merchant = ""
        if etiket == "Alışveriş":
            ttype = "card"
            m = re.match(r"SATIŞ-\d+\*\d+-(.*)$", desc)
            if m:
                merchant = m.group(1).strip()
            else:  # "7646-        129.99TL -APPLE.COM/BI-SATIŞ"
                m = re.search(r"(?:TL|EUR|USD)\s*-(.*?)-SATIŞ", desc)
                merchant = m.group(1).strip() if m else desc
            if desc.startswith("İADE"):
                ttype = "refund"
        elif desc.startswith("İade"):
            ttype = "refund"; merchant = desc.split("-", 2)[-1]
        elif etiket == "Para Transferi":
            ttype = "transfer_in" if tutar > 0 else "transfer_out"
            name = desc.split("-")[0].strip()
            # masked company names that are obviously businesses (… GI**** SA**** VE**** Tİ****)
            if "Moka United" in desc and tutar <= -5000:
                # big Moka payments = card top-ups to my own Wise account (dorm rent was
                # then paid from Wise) -> internal, otherwise it would be double counted
                merchant = "top-up to own Wise (via Moka)"; ttype = "internal"
            elif "Moka United" in desc:
                merchant = "Moka United (payment provider)"; ttype = "card"
            elif is_owner(name) or "YURT DIŞI FAST" in name:
                merchant = "own account"; ttype = "internal"
            elif "****" in name and (len(name.split()) >= 3 or re.search(r"\b(GI|Tİ|İŞ|LT|RE|TU|A\.)\*", name)):
                # Garanti masks the receiver; long masked names with GIDA / TİCARET /
                # İŞLETME / LTD / RESTORAN / TURİZM fragments are shops paid by FAST/QR
                merchant = "business via FAST (masked)"; ttype = "transfer_business"
            elif name.upper().startswith("MOBIL"):
                merchant = "unknown receiver (mobile FAST)"
            else:
                merchant = "person (masked)"
            desc = f"FAST/EFT transfer ({'in' if tutar > 0 else 'out'})"
        elif etiket == "Vergi" and "Y.DIŞI" in desc:
            ttype = "tax"; merchant = "Yurt dışı çıkış harcı (departure fee)"
        elif etiket == "Para Çekme":
            ttype = "cash_withdrawal"; merchant = "ATM"
        elif desc.startswith("PK0"):
            ttype = "card"; merchant = "QR/PK payment (unknown merchant)"
        else:
            ttype = "fee"; merchant = "bank fee"
        out.append(dict(source="garanti_try", date=date,
                        time=ts.strftime("%H:%M:%S") if pd.notna(ts) else "",
                        time_tz="Europe/Istanbul (bank server time)",
                        amount=float(tutar), currency="TRY", txn_type=ttype,
                        merchant_raw=merchant, description=desc if ttype not in ("transfer_in", "transfer_out") else desc,
                        posted_date=date, ref=dekont))
    return pd.DataFrame(out)


# ---------------------------------------------------------------- Wise (csv)
def parse_wise(path):
    d = pd.read_csv(path)
    out = []
    for _, r in d.iterrows():
        dt = pd.to_datetime(r["Date Time"], format="%d-%m-%Y %H:%M:%S.%f")
        kind = r["Transaction Details Type"]
        tid = r["TransferWise ID"]
        desc = str(r["Description"])
        merchant = "" if pd.isna(r["Merchant"]) else re.sub(r"\s+", " ", r["Merchant"]).strip()
        if tid.startswith("FEE-"):
            ttype = "fee"; merchant = "Wise fee"
        elif kind == "CARD":
            ttype = "card" if r["Amount"] < 0 else "refund"
        elif kind == "CONVERSION":
            ttype = "fx_conversion"
        elif kind in ("MONEY_ADDED",):
            ttype = "top_up"
        elif kind == "DEPOSIT":
            ttype = "transfer_in"; merchant = str(r["Payer Name"])
        elif kind == "TRANSFER":
            payee = str(r["Payee Name"])
            if "UNITY" in payee.upper():
                ttype = "rent"; merchant = "Unity Kista Campus (student housing)"
            elif is_owner(payee):
                ttype = "internal"; merchant = "own account"
            else:
                ttype = "transfer_out"; merchant = "person (masked)"
        else:
            ttype = "other"
        if ttype in ("transfer_out", "internal", "top_up"):
            desc = ttype
        out.append(dict(source="wise_" + r["Currency"].lower(), date=dt.date(),
                        time=dt.strftime("%H:%M:%S"), time_tz="as exported by Wise (likely UTC)",
                        amount=float(r["Amount"]), currency=r["Currency"], txn_type=ttype,
                        merchant_raw=merchant, description=desc, posted_date=dt.date(), ref=tid))
    return pd.DataFrame(out)


# ---------------------------------------------------------------- manual notes
def parse_manual_prague(path):
    """Prague trip 13-15 Mar 2026 was paid with a supplementary card (no statement available) / cash, so no
    bank has it. I had written every expense in my phone notes (CZK)."""
    m = pd.read_csv(path)
    return pd.DataFrame(dict(source="manual_notes", date=pd.to_datetime(m.date).dt.date, time="",
                             time_tz="", amount=-m.amount_czk.astype(float), currency="CZK",
                             txn_type="manual", merchant_raw=m["item"], description="phone notes (supplementary card / cash)",
                             posted_date=pd.to_datetime(m.date).dt.date, ref="notes", category_hint=m.category_hint))


def main():
    parts = [
        parse_manual_prague(os.path.join(RAW, "manual", "prague_notes.csv")),
        parse_garanti(os.path.join(RAW, "garanti_2025q4.xls")),   # Oct-Dec 2025 (overlaps 1 Jan)
        parse_garanti(os.path.join(RAW, "garanti.xls")),
        parse_teb(os.path.join(RAW, "teb_eur.xls"), "EUR", "teb_eur"),
        parse_teb(os.path.join(RAW, "teb_try.xls"), "TRY", "teb_try"),
    ] + [parse_wise(p) for p in sorted(glob.glob(os.path.join(RAW, "wise", "*.csv")))]
    df = pd.concat(parts, ignore_index=True)
    # the two Garanti exports overlap on 1 Jan 2026 -> drop exact duplicates
    df = df.drop_duplicates(subset=["source", "ref", "amount", "description"])
    # Wise TRY account: the outgoing transfer to my own TR bank account is internal
    df.loc[(df.source == "wise_try") & (df.txn_type == "transfer_out"), "txn_type"] = "internal"
    df["merchant_raw"] = df.merchant_raw.map(lambda x: mask_card(x) if isinstance(x, str) else x)
    df["description"] = df.description.map(mask_card)
    df = df.sort_values(["date", "time"]).reset_index(drop=True)
    df.insert(0, "txn_id", [f"T{i:05d}" for i in range(len(df))])
    os.makedirs(OUT, exist_ok=True)
    df.to_csv(os.path.join(OUT, "transactions_raw.csv"), index=False)
    print(df.groupby(["source", "txn_type"]).size().to_string())
    print(len(df), "rows")


if __name__ == "__main__":
    main()
