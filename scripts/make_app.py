"""Insert the merged catalogue into the app template.
Usage: python3 -I make_app.py <cat.json> <template> <out.html> [calle_date.txt] [systembolaget_date.txt]"""
import os, shutil
import sys, json, datetime
cat, tpl, out = sys.argv[1:4]
MON = {"sv": "januari februari mars april maj juni juli augusti september oktober november december",
       "da": "januar februar marts april maj juni juli august september oktober november december",
       "no": "januar februar mars april mai juni juli august september oktober november desember",
       "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember"}
def dstr(d, lang):
    m = MON[lang].split()[d.month - 1]
    return f"{d.day} {m} {d.year}" if lang == "sv" else f"{d.day}. {m} {d.year}"
today = datetime.date.today()
calle = datetime.date.fromisoformat(open(sys.argv[4]).read().strip()) if len(sys.argv) > 4 else today
sb = datetime.date.fromisoformat(open(sys.argv[5]).read().strip()) if len(sys.argv) > 5 else calle
vm = datetime.date.fromisoformat(open(sys.argv[6]).read().strip()) if len(sys.argv) > 6 else sb
data = json.dumps(json.load(open(cat)), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = open(tpl, encoding="utf-8").read().replace("__DATA__", data)
for lang in ("sv", "da", "no", "de"):
    html = html.replace(f"__DATE_{lang.upper()}__", dstr(today, lang)).replace(f"__CALLE_{lang.upper()}__", dstr(calle, lang)).replace(f"__SB_{lang.upper()}__", dstr(sb, lang)).replace(f"__VM_{lang.upper()}__", dstr(vm, lang))
# The claude.ai artifact viewer adds its own document skeleton, so FRAGMENT=1 writes the bare page.
# Otherwise (GitHub Pages) write a complete document and copy the PWA files from web/ next to it.
if os.environ.get("FRAGMENT") != "1":
    head = """<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<title>Fehmarnshopping</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0b6e82">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0e1a1f">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Fehmarn">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="format-detection" content="telephone=no">
<meta name="description" content="Jämför dryckespriser på BorderShop, Nielsen's och Calle på Fehmarn.">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon-192.png" type="image/png">
<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font-size:14px;-webkit-text-size-adjust:100%;text-size-adjust:100%}img{max-width:100%}[hidden]{display:none!important}</style>
</head>
<body>
"""
    tail = """
<script>if("serviceWorker" in navigator)addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));</script>
</body>
</html>
"""
    html = head + html.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "").replace("<title>Fehmarnshopping</title>\n", "", 1) + tail
    web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")
    if os.path.isdir(web):
        shutil.copytree(web, os.path.dirname(os.path.abspath(out)), dirs_exist_ok=True)
open(out, "w", encoding="utf-8").write(html)
print("wrote", out, len(html.encode()), "bytes")
