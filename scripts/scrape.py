import json, re, sys, time, html, os
import urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script dir off sys.path
import bs_names

def save(name, res):
    """Replace data/<name> only if the new result is not much smaller than the old one."""
    path = os.path.join(OUT, name)
    try:
        old = len(json.load(open(path)))
    except Exception:
        old = 0
    if len(res) < 0.6 * old:
        print(f"KEEP old {name}: new {len(res)} < 60% of {old}", flush=True)
        return
    json.dump(res, open(path, "w"), ensure_ascii=False)

OUT = sys.argv[2]
UA = {"User-Agent": "fehmarnshopping-price-check/1.0 (nightly price comparison, low request rate)"}

def get(url, tries=8):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            if i == tries - 1:
                print("FAIL", url, e, flush=True)
                return ""
            time.sleep(60 if "429" in str(e) else (2 + i * 3))

def strip(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S)
    h = re.sub(r"<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h))

NIELSEN_COLS = ["ol-cider", "softdrinks-energydrinks", "vin", "spiritus"]
PAUSE = float(os.environ.get("PAUSE", "3"))      # seconds between Nielsen's requests
MAXPAGES = int(os.environ.get("MAXPAGES", "80"))  # lower it for a quick test

def polite(url):
    """One request at a time with a pause. On a block (429) wait a minute, try twice more, then give up."""
    time.sleep(PAUSE)
    return get(url, tries=3)

def parse_collection(h):
    """Variant data embedded in a Shopify collection page: price, unit price, size, barcode, pack label."""
    dec, out = json.JSONDecoder(), {}
    for m in re.finditer(r'\{"id":(\d{10,}),"title"', h):
        try:
            v, _ = dec.raw_decode(h, m.start())
        except ValueError:
            continue
        if not v.get("sku") or v["id"] in out:
            continue
        pack = ""
        c = re.search(r'class="current-variant hidden"\s*>\s*' + str(v["id"]) + r'\s*</div>(.{0,1500})', h, re.S)
        if c:
            seg = [t.strip() for t in re.split(r"<[^>]+>", c.group(1)) if t.strip()]
            pack = html.unescape(seg[0]) if seg else ""
        um = v.get("unit_price_measurement") or {}
        f = {"l": 1, "cl": .01, "ml": .001}.get(um.get("quantity_unit"))
        vol = float(um["quantity_value"]) * f if f and um.get("quantity_value") else None
        out[v["id"]] = {"sku": v["sku"], "name": v.get("name", ""), "pack": pack, "p": v["price"] / 100,
                        "o": (v.get("compare_at_price") or 0) / 100, "vol": vol, "ean": v.get("barcode") or "",
                        "avail": v.get("available", True)}
    return out

def nielsen():
    # 1) whole product list, 250 per request: title, tags (wine colour), variant id, prices
    allp = []
    for p in range(1, 40):
        txt = polite(f"https://nielsen.discount/products.json?limit=250&page={p}")
        if not txt:
            print("nielsen: product list blocked, stopping", flush=True)
            return
        j = json.loads(txt)
        if not j["products"]:
            break
        allp += j["products"]
    drinks = {x["handle"]: x for x in allp if re.fullmatch(r"[1-4]\d{6}", x["handle"])}
    print("nielsen drinks", len(drinks), flush=True)

    # 2) category pages, 30 per request: size, unit price, barcode, pack label
    time.sleep(120)  # let the shop's rate limit cool down between the two phases
    info, fails = {}, 0
    for col in NIELSEN_COLS:
        for p in range(1, MAXPAGES + 1):
            h = polite(f"https://nielsen.discount/sv/collections/{col}?page={p}")
            if not h:
                fails += 1
                if fails >= 3:
                    print("nielsen: blocked on category pages, using what we have", flush=True)
                    break
                continue
            got = parse_collection(h)
            new = {k: v for k, v in got.items() if v["sku"] not in info}
            for v in new.values():
                info[v["sku"]] = v
            print("nielsen", col, p, len(info), flush=True)
            if not new:
                break
        if fails >= 3:
            break

    res = []
    for hnd, x in drinks.items():
        v = x["variants"][0]
        i = info.get(hnd, {})
        price = float(v["price"])
        cmp = float(v["compare_at_price"]) if v.get("compare_at_price") else 0
        vol = i.get("vol")
        res.append({"id": hnd, "name": x["title"], "pack": i.get("pack", ""), "type": x["product_type"], "tags": x["tags"],
                    "p": price, "o": cmp if cmp > price else None,
                    "up": round(price / vol, 2) if vol else None, "uu": "l" if vol else None,
                    "vid": v["id"], "ean": i.get("ean", ""), "alc": "", "avail": v.get("available", True)})
    sized = sum(1 for r in res if r["up"])
    print("nielsen with size", sized, "of", len(res), flush=True)
    try:
        old_sized = sum(1 for r in json.load(open(os.path.join(OUT, "nielsen.json"))) if r.get("up"))
    except Exception:
        old_sized = 0
    if sized < 0.6 * old_sized:
        print(f"KEEP old nielsen.json: only {sized} sizes now vs {old_sized} before", flush=True)
        return
    save("nielsen.json", res)
    print("nielsen done", len(res), flush=True)

BS_CATS = [("ol","dk","ol/dansk-ol/c/scacat_5101"),("ol","se","ol/svensk-ol/c/scacat_5102"),("ol","ovr","ol/fler-olsorter/c/scacat_5103"),
  ("lask","lask","lask/lask/c/scacat_5401"),("lask","vatten","lask/mineralvatten/c/scacat_5402"),("lask","energi","lask/energi-dryck/c/scacat_5403"),("lask","kakao","lask/cacao/c/scacat_5404"),
  ("vin","rott","vin-och-cider/vin/rott-vin/c/scacat_5202"),("vin","vitt","vin-och-cider/vin/vitt-vin/c/scacat_5203"),("vin","rose","vin-och-cider/vin/rosevin/c/scacat_5204"),
  ("vin","mouss","vin-och-cider/mousserande-vin/c/scacat_5205"),("cider","cider","vin-och-cider/cider/c/scacat_5206"),
  ("sprit","whisky","spirit/whisky/c/scacat_5302"),("sprit","gin","spirit/gin/c/scacat_5301"),("sprit","vodka","spirit/vodka/c/scacat_5303"),
  ("sprit","likor","spirit/likor/c/scacat_5305"),("sprit","rom","spirit/rom/c/scacat_5304"),("sprit","ovr","spirit/fler-spritdrycker/c/scacat_5306"),
  ("vin","ovr","vin-och-cider/vin/c/scacat_5201")]

def bordershop():
    res, seen = [], set()
    for cat, sub, path in BS_CATS:
        for p in range(0, 80):
            h = get(f"https://www.bordershop.com/sv/puttgarden/{path}/?q=%3Arelevance&page={p}")
            cards = re.split(r'<div class="c-product-card js-wishlist-anchor', h)[1:]
            new = 0
            for c in cards:
                pl = re.search(r'<script type="application/json" class="js-wishlist-payload js-track-payload">(.*?)</script>', c, re.S)
                try:
                    pl = json.loads(pl.group(1)) if pl else {}
                except Exception:
                    pl = {}
                pid = pl.get("id")
                if not pid or pid in seen:
                    continue
                seen.add(pid); new += 1
                name = re.search(r'itemprop="name"[^>]*>(.*?)</h2>', c, re.S)
                href = re.search(r'href="([^"]+/p/\d+/)"', c)
                t = strip(c)
                up = re.search(r"\(([\d.,]+) DKK / 1 (l|kg)\)", t)
                multi = re.search(r"[A-Z-]+BUY (\d+) FOR ([\d.]+)", t)
                price = float(pl.get("price") or 0)
                old = float(pl.get("metric1") or 0)
                res.append({"id": pid, "cat": cat, "sub": sub, "name": html.unescape(name.group(1).strip()) if name else pl.get("name"),
                            "brand": pl.get("brand"), "p": price, "o": old if old > price else None,
                            "up": float(up.group(1).replace(".", "").replace(",", ".")) if up else None, "uu": up.group(2) if up else None,
                            "m": [int(multi.group(1)), float(multi.group(2))] if multi else None,
                            "te": "Travel Edition" in t, "url": href.group(1) if href else ""})
            print("bordershop", cat, sub, p, len(res), flush=True)
            if not new:
                break
    save("bordershop.json", res)
    print("bordershop done", len(res), flush=True)
    bordershop_descriptions(res)

def bordershop_descriptions(res, limit=150):
    """For products listed under a marketing sentence instead of a name, keep the product page's
    description (the real name is usually at its start). Cached, so only new products are fetched."""
    path = os.path.join(OUT, "bordershop_desc.json")
    try:
        cache = json.load(open(path))
    except Exception:
        cache = {}
    todo = [x for x in res if bs_names.is_desc(x["name"]) and x["id"] not in cache and x.get("url")][:limit]
    for x in todo:
        h = get("https://www.bordershop.com" + x["url"], tries=3)
        if h:
            cache[x["id"]] = bs_names.fetch_description(h)
        time.sleep(3)
    json.dump(dict(sorted(cache.items())), open(path, "w"), ensure_ascii=False, indent=0)
    print("bordershop descriptions fetched", len(todo), "cached", len(cache), flush=True)

# ---- ALDI Nord (Burg auf Fehmarn, Ehlers Kamp 8; prices are the same in every ALDI Nord store) ----
# The product range is listed in a sitemap; each product page carries its category (breadcrumb), brand, name,
# price, pack ("0,5-L-Dose"), deposit and price per litre. aldi_cats.json remembers every page's category,
# so a night only fetches the drink pages plus pages that are new in the sitemap.
ALDI = "https://www.aldi-nord.de"
ALDI_DRINKS = {"alkoholische-getraenke", "getraenke-heissgetraenke/cola-limo-schorlen", "getraenke-heissgetraenke/mineralwasser",
               "getraenke-heissgetraenke/sport-energydrinks", "getraenke-heissgetraenke/eistee", "getraenke-heissgetraenke/alkoholfreie-getraenke",
               "angebote/drink"}
# weekly offers have no shop category, only "Angebote": a drink is told by its strength ("11 % Vol.") or by a deposit on a bottle or can
ALDI_NOT_DRINK = re.compile(r"torte|kuchen|praline|schokolade|trüffel|eis\b|pralin|gummi|bonbon|marmelade|sauce|soße|aroma|essig|öl\b|duft|kerze", re.I)
ALDI_PAUSE = float(os.environ.get("ALDI_PAUSE", "1"))

def aldi_page(h):
    """(category path, product dict or None) from a product page."""
    cat, prod = "", None
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', h, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if d.get("@type") == "BreadcrumbList":
            ids = [e["item"]["@id"] for e in d["itemListElement"] if "/sortiment/" in e["item"]["@id"]]
            if ids:
                cat = ids[-1].split("/sortiment/", 1)[1].removesuffix(".html")
        elif d.get("@type") == "Product":
            prod = d
    if not cat and prod and re.search(r'mainCategoryID\\?":\\?"Angebote', h):
        text = (prod.get("name", "") + " " + prod.get("description", ""))
        drinkish = re.search(r"\d+(?:[.,]\d+)?\s*%\s*Vol", text) or re.search(r'tag-deposit-product', h)
        bottle = re.search(r'data-testid="tag-sales-unit"[^>]*>[^<]*(?:L|Liter)-(?:Flasche|Dose|Tetra)', h)
        cat = "angebote/drink" if drinkish and bottle and not ALDI_NOT_DRINK.search(text) else "angebote/other"
    if not prod or not cat:
        return cat, None
    offer = prod.get("offers") or {}
    if isinstance(offer, list):
        offer = offer[0] if offer else {}
    tag = lambda t: (re.search(r'data-testid="%s"[^>]*>(.*?)</span>' % t, h, re.S) or [None, ""])[1]
    unit = html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", "", tag("tag-sales-unit"))).strip()
    dep = re.search(r"(\d+(?:[.,]\d+)?)", re.sub(r"<!--.*?-->", "", tag("tag-deposit-product")))
    base = re.search(r"=\s*(\d+(?:[.,]\d+)?)", re.sub(r"<!--.*?-->", "", tag("tag-base-price")))
    scale = re.sub(r"<!--.*?-->|<[^>]+>", "", tag("tag-base-price")).split("=")[0].strip()
    num = lambda m: float(m.group(1).replace(",", ".")) if m else None
    # an offer counts only while it is valid (offers are often published a few days early)
    now = time.time()
    for a, b in re.findall(r'promotionPrices\\?":\[\{\\?"validFrom\\?":(\d+),\\?"validUntil\\?":(\d+)', h)[:1]:
        if not int(a) <= now <= int(b):
            return cat, None
    return cat, {"id": str(prod.get("sku", "")), "cat": cat, "desc": html.unescape(prod.get("description", "")).strip(), "brand": html.unescape((prod.get("brand") or {}).get("name") or "").strip(),
                 "name": html.unescape(prod.get("name", "")).strip(), "p": offer.get("price"), "unit": unit,
                 "dep": num(dep) or 0, "base": num(base), "scale": scale,
                 # schema.org availability: InStock, or OutOfStock/SoldOut when sold out
                 "avail": not re.search(r"OutOfStock|SoldOut|Discontinued", str(offer.get("availability", "")))}

def aldi():
    sm = get(ALDI + "/sitemaps/.aldi-nord-sitemap-products.xml")
    urls = sorted(set(re.findall(r"<loc>(https://www\.aldi-nord\.de/produkt/[^<]+)</loc>", sm)))
    if not urls:
        print("aldi: empty sitemap, keeping old prices", flush=True)
        return
    path = os.path.join(OUT, "aldi_cats.json")
    try:
        cats = json.load(open(path))
    except Exception:
        cats = {}
    key = lambda u: u.rsplit("/", 1)[1].removesuffix(".html")
    drink = lambda c: any(c == d or c.startswith(d + "/") for d in ALDI_DRINKS)
    todo = [u for u in urls if not cats.get(key(u)) or drink(cats[key(u)])]
    res = []
    for i, u in enumerate(todo):
        time.sleep(ALDI_PAUSE)
        h = get(u, tries=3)
        if not h:
            continue
        cat, prod = aldi_page(h)
        cats[key(u)] = cat
        if prod and drink(cat) and prod["p"]:
            prod["url"] = u.removeprefix(ALDI)
            res.append(prod)
        if i % 100 == 0:
            print("aldi", i, "/", len(todo), "drinks", len(res), flush=True)
            json.dump(dict(sorted(cats.items())), open(path, "w"), ensure_ascii=False, indent=0)
    # forget pages that left the sitemap
    live = {key(u) for u in urls}
    json.dump(dict(sorted((k, v) for k, v in cats.items() if k in live)), open(path, "w"), ensure_ascii=False, indent=0)
    save("aldi.json", res)
    print("aldi done", len(res), "drinks of", len(urls), "products", flush=True)

if __name__ == "__main__":
    {"nielsen": nielsen, "bordershop": bordershop, "aldi": aldi}[sys.argv[1]]()
