"""Fetch the European Central Bank's daily reference rates for SEK and NOK.
Usage: python3 -I rates.py <data dir>

Writes <data dir>/rates.json: {"date": "2026-12-23", "SEK": 11.08, "NOK": 11.79}  (1 EUR = x).
The ECB publishes once a working day around 16:00 CET, so the date can be a few days old.
On any error the old file is kept and the script exits with an error; make_app.py then uses the old rates."""
import json, os, sys, urllib.request, xml.etree.ElementTree as ET

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
RANGE = {"SEK": (6, 20), "NOK": (6, 20)}   # same limits as the page accepts

out = os.path.join(sys.argv[1], "rates.json")
req = urllib.request.Request(URL, headers={"User-Agent": "fehmarnshopping-rates/1.0"})
with urllib.request.urlopen(req, timeout=60) as r:
    root = ET.fromstring(r.read())

day = None
rates = {}
for el in root.iter():
    if el.get("time"):
        day = el.get("time")
    c = el.get("currency")
    if c in RANGE:
        rates[c] = float(el.get("rate"))

for c, (lo, hi) in RANGE.items():
    if not (c in rates and lo <= rates[c] <= hi):
        sys.exit(f"no usable {c} rate in the ECB file: {rates}")
if not day or len(day) != 10:
    sys.exit(f"no date in the ECB file: {day!r}")

data = {"date": day, **{c: rates[c] for c in RANGE}}
with open(out + ".tmp", "w", encoding="utf-8") as f:
    json.dump(data, f)
    f.write("\n")
os.replace(out + ".tmp", out)
print("wrote", out, data)
