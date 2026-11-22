"""Apple Health export.xml -> daily steps / distance / flights CSV.

Usage: python src/extract_health.py "path/to/dışa aktarılan.xml"

Apple Health writes every timestamp with the phone's *current* UTC offset
at export time (+0300 here), so we first convert to UTC; the daily
aggregation by local date happens in build_dataset.py, once we know which
city (and so which time zone) each moment belongs to.
We aggregate per hour in UTC so the local-day split can be done later.
"""
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
import csv
import os

TYPES = {
    "HKQuantityTypeIdentifierStepCount": "steps",
    "HKQuantityTypeIdentifierDistanceWalkingRunning": "distance_km",
    "HKQuantityTypeIdentifierFlightsClimbed": "flights",
}
START = "2025-10-01"  # keep a few months before the move as a baseline

def main(xml_path, out_path):
    agg = defaultdict(float)      # (utc_hour_iso, metric, source) -> value
    for _, el in ET.iterparse(xml_path, events=("end",)):
        if el.tag != "Record":
            continue
        t = el.get("type")
        if t in TYPES and el.get("startDate", "") >= START:
            st = datetime.strptime(el.get("startDate"), "%Y-%m-%d %H:%M:%S %z").astimezone(timezone.utc)
            v = float(el.get("value"))
            if TYPES[t] == "distance_km" and el.get("unit") == "mi":
                v *= 1.609344
            key = (st.strftime("%Y-%m-%dT%H:00:00Z"), TYPES[t], el.get("sourceName"))
            agg[key] += v
        el.clear()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["utc_hour", "metric", "source", "value"])
        for (h, m, s), v in sorted(agg.items()):
            w.writerow([h, m, s, round(v, 4)])
    print(f"wrote {len(agg)} hourly rows -> {out_path}")

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    main(sys.argv[1], os.path.join(here, "..", "data", "raw", "health_hourly_utc.csv"))
