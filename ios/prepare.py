#!/usr/bin/env python3
"""Förbereder iPhone-bygget: sidan, prisfilen och ikonen, i mappen ios/Generated.

  python3 -I ios/prepare.py

Samma sida som Android-appen (scripts/app_template.html via scripts/make_app.py --page) och samma prisfil
(data/prices-v2.json, prisfilen med ALDI). Texterna om köpet ändras från Google Play/Google-kontot till App Store/Apple-ID.
"""
import json
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "Generated")
WEB = os.path.join(OUT, "Web")

# (Android-text, iPhone-text) – sidans texter om köpet på svenska, tyska, danska och norska
IOS_TEXT = [
    ("det här Google-kontot", "det här Apple-ID:t"),
    ("dieses Google-Konto", "diese Apple-ID"),
    ("denne Google-konto", "dette Apple-id"),
    ("denne Google-kontoen", "denne Apple-ID-en"),
    ("bei Google Play angemeldet", "im App Store angemeldet"),
    ("einmaligen Kauf bei Google Play", "einmaligen Kauf im App Store"),
    ("Google Play", "App Store"),
]


def page():
    os.makedirs(WEB, exist_ok=True)
    index = os.path.join(WEB, "index.html")
    subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "make_app.py"), "--page",
                    os.path.join(ROOT, "scripts", "app_template.html"), index], check=True)
    html = open(index, encoding="utf-8").read()
    for a, b in IOS_TEXT:
        html = html.replace(a, b)
    html = html.replace("// Android app only:", "// In the app only:")
    left = [w for w in ("Google-kont", "Google Play") if w in html]
    if left:
        sys.exit(f"Texter om Google finns kvar i sidan: {left}")
    open(index, "w", encoding="utf-8").write(html)
    prices = open(os.path.join(ROOT, "data", "prices-v2.json"), encoding="utf-8").read()
    json.loads(prices)
    open(os.path.join(WEB, "prices.json"), "w", encoding="utf-8").write(prices)


def icon():
    """Appikonen i 1024×1024 utan genomskinlighet, ritad med samma kod som Android-ikonen (scripts/make_icons.py)."""
    src = open(os.path.join(ROOT, "scripts", "make_icons.py"), encoding="utf-8").read()
    ns = {"__file__": os.path.join(ROOT, "scripts", "make_icons.py")}
    exec(src.split("\nfor name, size, m in")[0], ns)        # bara ritfunktionen, inte filskrivningen
    im = ns["draw"](True).resize((1024, 1024), Image.LANCZOS)
    bg = Image.new("RGB", im.size, ns["TEAL"])
    bg.paste(im, mask=im.split()[3])
    d = os.path.join(OUT, "Assets.xcassets", "AppIcon.appiconset")
    os.makedirs(d, exist_ok=True)
    bg.save(os.path.join(d, "AppIcon.png"))
    json.dump({"images": [{"filename": "AppIcon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}],
               "info": {"author": "xcode", "version": 1}}, open(os.path.join(d, "Contents.json"), "w"), indent=2)
    json.dump({"info": {"author": "xcode", "version": 1}},
              open(os.path.join(OUT, "Assets.xcassets", "Contents.json"), "w"), indent=2)


def colors():
    """Brand (fältet under statusraden, startskärmen) och PageBackground (sidans bakgrund i ljust och mörkt läge),
    samma som Android-appens colors.xml."""
    def comp(hexv):
        return {"red": f"0x{hexv[0:2]}", "green": f"0x{hexv[2:4]}", "blue": f"0x{hexv[4:6]}", "alpha": "1.000"}

    def colorset(name, light, dark=None):
        d = os.path.join(OUT, "Assets.xcassets", f"{name}.colorset")
        os.makedirs(d, exist_ok=True)
        colors = [{"idiom": "universal", "color": {"color-space": "srgb", "components": comp(light)}}]
        if dark:
            colors.append({"idiom": "universal", "appearances": [{"appearance": "luminosity", "value": "dark"}],
                           "color": {"color-space": "srgb", "components": comp(dark)}})
        json.dump({"colors": colors, "info": {"author": "xcode", "version": 1}},
                  open(os.path.join(d, "Contents.json"), "w"), indent=2)

    colorset("Brand", "0B6E82")
    colorset("PageBackground", "F3F6F7", "0E1A1F")


if __name__ == "__main__":
    page()
    icon()
    colors()
    print("ok:", os.path.relpath(OUT, ROOT))
