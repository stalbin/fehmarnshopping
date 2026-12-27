"""Build the app page and its price file.
Usage: python3 -I make_app.py <cat.json> <template> <index.html> <calle_date.txt> <systembolaget_date.txt> <vinmonopolet_date.txt> [prices.json]
       python3 -I make_app.py --page <template> <index.html>     (only the page; the Android build uses this)

prices.json holds the merged catalogue and the fetch dates: {"t": {"date", "calle", "sb", "vm", "fx"}, "d": [...]}.
"fx" holds the ECB rates from data/rates.json ({"date", "SEK", "NOK"}) when that file exists.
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
    # ECB reference rates for SEK and NOK from rates.py, if there are any: {"date", "SEK", "NOK"}
    rates_f = os.path.join(os.path.dirname(os.path.abspath(calle_f)), "rates.json")
    if os.path.exists(rates_f):
        fx = json.load(open(rates_f))
        if all(isinstance(fx.get(c), (int, float)) and 6 <= fx[c] <= 20 for c in ("SEK", "NOK")):
            fp["t"]["fx"] = {"date": datetime.date.fromisoformat(fx["date"]).isoformat(), "SEK": fx["SEK"], "NOK": fx["NOK"]}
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

# The published site also gets privacy.html, made from PRIVACY.md (Play and the App Store link to it).
if os.path.basename(out) == "index.html" and data is not None and os.environ.get("FRAGMENT") != "1":
    import html as H, re
    md = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PRIVACY.md"), encoding="utf-8").read()
    def inline(s):
        s = H.escape(s, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', s)
        return re.sub(r'(?<!href=")(?<!">)(https?://[^\s<)]+?)([.,]?)(?=\s|$|<)', r'<a href="\1">\1</a>\2', s)
    body, lst = [], False
    for block in re.split(r"\n\s*\n", md.strip()):
        b = block.strip()
        if b == "---": body.append("<hr>"); continue
        m = re.match(r"(#+)\s+(.*)", b)
        if m:
            n = len(m.group(1)); body.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); continue
        if b.startswith("- "):
            items = [inline(x.strip()) for x in re.split(r"(?m)^- ", b) if x.strip()]
            body.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"); continue
        body.append(f"<p>{inline(' '.join(b.split()))}</p>")
    page = ('<!doctype html>\n<html lang="sv">\n<head>\n<meta charset="utf-8">\n'
            '<title>Integritetspolicy – Fehmarnshopping</title>\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<style>body{font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:42rem;margin:0 auto;'
            'padding:1.5rem 1rem 3rem;color:#1d2a33;background:#fff}h1{font-size:1.5rem;line-height:1.25}'
            'h2{font-size:1.1rem;margin-top:1.8rem}a{color:#0a5c8a}hr{margin:2.5rem 0;border:0;border-top:1px solid #ccd}'
            '@media(prefers-color-scheme:dark){body{color:#e6edf2;background:#121a20}a{color:#7cc4ee}hr{border-top-color:#345}}</style>\n'
            '</head>\n<body>\n' + "\n".join(body) + "\n</body>\n</html>\n")
    pf = os.path.join(os.path.dirname(os.path.abspath(out)), "privacy.html")
    open(pf, "w", encoding="utf-8").write(page)
    print("wrote", pf, len(page.encode()), "bytes")
