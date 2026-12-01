"""BorderShop sometimes lists a product under a marketing sentence instead of its name
("Ett fylligt toskanskt rött vin, ..."). Find a real name: from the sentence itself
("Chill Out Malbec är ett ..."), else from the product page description, else brand + type."""
import re
V = (r"är|var|har|hade|bjuder|erbjuder|ger|passar|präglas|kombinerar|skapar|utmärker|kännetecknas|levererar|imponerar|"
     r"smakar|doftar|innehåller|viskar|kan|lagras|lagrades|mognar|mognade|framställs|tillverkas|produceras|kommer|visar|"
     r"öppnar|uppvisar|blir|utvecklas|släpptes|bjuds|serveras|går|is|has|offers")
OPENERS = r"En|Ett|Den|Det|Detta|Denna|Dessa|Denne|I|Här|Med|Från|Vår|Vårt|Våra|Nu|The"
START = re.compile(rf"^({OPENERS}|Fruktig|Fylligt?|Mjukt?|Frisk|Friskt|Färsk|Färskt|Elegant|Lätt|Torr|Kraftfull|Smakrik|Härligt?|"
                   r"Klassisk|Perfekt|Söt|Rund|Krämig|Krispig|Förföriskt|Intensiv|Djupröd|Ljusrosa|Livlig|Len|Rikt|Lagrad|Ung|"
                   r"Aromatisk|Traditionell|Toscanarött|Uppfriskande|Premium XO)\b")
SIZE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:cl|ml|l|liter|fl)\b\.?|\d+\s*%", re.I)
COMMON = set("""doften smaken färgen vinet viner vin whiskyn whiskey whisky gin ginen romen rommen likören cognacen portvinet druvorna
aromen eftersmaken bouquet näsan munnen glaset flaskan serien utgåvan""".split())
CONNECT = set("of the de di del della la le les du vom von da do dos das y & and zu am im".split())
GENERIC = re.compile(r"taster wine|wine brands|hubert|\ba/s\b|\bn/s\b|uncorked|sparkling", re.I)
TYPE = {"rott": "rött vin", "vitt": "vitt vin", "rose": "rosévin", "mouss": "mousserande vin", "whisky": "whisky",
        "gin": "gin", "rom": "rom", "likor": "likör", "vodka": "vodka"}

def is_desc(n):
    return not SIZE.search(n) and bool(START.search(n) or re.search(rf"\b({V})\b", n) or n.endswith("."))

def _cap(w):
    return w[:1].isupper() or w[:1].isdigit()

def candidate(text):
    """the run of capitalised words right before the first verb: 'Krispig, frisk och mjuk Dream Big! är' -> 'Dream Big!'"""
    if not text: return None
    m = re.search(rf"\s(?:{V})\b", text)
    if not m: return None
    words = re.split(r"\s+", text[:m.start()].strip())
    run = []
    for w in reversed(words):
        bare = w.strip(",;:")
        if w != bare and run: break                  # a comma ends the name
        if run and w.endswith(".") and not re.search(r"\.\w", w): break   # so does the end of a sentence
        if _cap(bare) or (bare.lower() in CONNECT and run): run.insert(0, bare)
        elif re.fullmatch(r"is|it|in|on", bare) and run: run.insert(0, bare)
        else: break
    while run and (re.fullmatch(OPENERS, run[0]) or run[0].lower() in CONNECT): run.pop(0)
    while run and run[-1].lower() in CONNECT: run.pop()
    if not run or run[0].lower() in COMMON: return None
    name = " ".join(run)
    if len(run) == 1 and not (name.isupper() and len(name) > 3) and "!" not in name: return None
    if len(run) > 8: return None
    return name

def kind(x):
    t = TYPE.get(x.get("sub"))
    if t: return t
    f = x["name"].lower()
    for k, v in (("cognac", "cognac"), ("port", "portvin"), ("marsala", "marsala"), ("madeira", "madeira")):
        if k in f: return v
    return ""

def fix(x, desc):
    n = x["name"]
    if not is_desc(n): return n, "keep"
    b = (x.get("brand") or "").strip()
    brand_ok = bool(b) and not GENERIC.search(b)
    for src, how in ((n, "name"), (desc or "", "page")):
        c = candidate(src)
        if c:
            if brand_ok and b.split()[0].lower() not in c.lower(): c = b + " " + c
            return c, how
    t = kind(x)
    if brand_ok: return b + (" · " + t if t else ""), "brand"
    imp = re.sub(r"\s*\b[AN]/S\b", "", b).strip()
    t = t[:1].upper() + t[1:] if t else n[:50]
    return (f"{t} ({imp})" if imp else t), "type"


def fetch_description(html_text):
    """the product description from the page's schema.org Product data"""
    import json
    m = re.search(r'"@type":"Product".*?"description":"((?:[^"\\]|\\.)*)"', html_text, re.S)
    return json.loads('"' + m.group(1) + '"') if m else ""
