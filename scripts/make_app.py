"""Build the app page and its price file.
Usage: python3 -I make_app.py <cat.json> <template> <index.html> <calle_date.txt> <systembolaget_date.txt> <vinmonopolet_date.txt> [prices.json]
       python3 -I make_app.py --page <template> <index.html>     (only the page; the Android build uses this)

prices.json holds the merged catalogue and the fetch dates: {"t": {"date", "calle", "sb", "vm"}, "d": [...]}.
The Android app ships one copy and downloads a fresh one from GitHub every night (data/prices.json in the repo).
Without the last argument it is written to prices.json next to the date files, i.e. data/prices.json.
index.html loads the prices from data.js, which the app builds from prices.json.
With FRAGMENT=1 the prices are inlined instead and only the bare page is written (the claude.ai copy)."""
import datetime, json, os, sys

if sys.argv[1] == "--page":
    tpl, out = sys.argv[2:4]
    data = prices_out = None
else:
    cat, tpl, out, calle_f, sb_f, vm_f = sys.argv[1:7]
    prices_out = sys.argv[7] if len(sys.argv) > 7 else os.path.join(os.path.dirname(os.path.abspath(calle_f)), "prices.json")
    day = lambda f: datetime.date.fromisoformat(open(f).read().strip()).isoformat()
    fp = {"t": {"date": datetime.date.today().isoformat(), "calle": day(calle_f), "sb": day(sb_f), "vm": day(vm_f)},
          "d": json.load(open(cat))}
    data = json.dumps(fp, ensure_ascii=False, separators=(",", ":"))
html = open(tpl, encoding="utf-8").read()

if os.environ.get("FRAGMENT") == "1":
    html = html.replace("__FP__", data.replace("</", "<\\/"), 1)
else:
    html = html.replace("__FP__", "window.FP", 1).replace("<script>\n", '<script src="data.js"></script>\n<script>\n', 1)
    head = """<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<title>Fehmarnshopping</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="format-detection" content="telephone=no">
<style>body{margin:0;font-size:14px;-webkit-text-size-adjust:100%;text-size-adjust:100%}img{max-width:100%}[hidden]{display:none!important}</style>
</head>
<body>
"""
    html = head + html.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "").replace("<title>Fehmarnshopping</title>\n", "", 1) + "\n</body>\n</html>\n"
    if prices_out:
        with open(prices_out + ".tmp", "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(prices_out + ".tmp", prices_out)
        print("wrote", prices_out, len(data.encode()), "bytes")
open(out, "w", encoding="utf-8").write(html)
print("wrote", out, len(html.encode()), "bytes")
