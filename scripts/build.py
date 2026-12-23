"""Merge the three shops' drinks into one catalogue and match identical products.

Usage: python3 -I build.py <data-dir> <out-json>
Reads nielsen.json, bordershop.json, calle.tsv and aldi.json from data-dir.
"""
import html, json, re, sys, os, unicodedata
from collections import defaultdict

D, OUT = sys.argv[1], sys.argv[2]

def fold(s):
    s = s.lower().replace("ø", "o").replace("æ", "ae").replace("å", "a").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))

def num(x):
    return float(x.replace(",", "."))

def size_num(x):
    """A size figure; "033" (as in 24x033l) means 0.33."""
    return float("0." + x[1:]) if len(x) > 1 and x[0] == "0" and x[1].isdigit() else num(x)

def volume_from_text(t):
    """Total volume in litres from a product text, or None."""
    t = fold(t)
    m = re.search(r"(\d+)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*(cl|ml|l)\b", t)
    if m:
        n, v, u = int(m.group(1)), size_num(m.group(2)), m.group(3)
        return n * v * {"cl": .01, "ml": .001, "l": 1}[u]
    m = re.search(r"(?:bricka|kartong|tray|pack|forpackning|24-pack|pack)\s*(\d+)\s*\(?\s*(\d+(?:[.,]\d+)?)\s*(cl|ml|l)", t)
    if m:
        n, v, u = int(m.group(1)), size_num(m.group(2)), m.group(3)
        return n * v * {"cl": .01, "ml": .001, "l": 1}[u]
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(cl|ml|liter|litre|l)\b\.?", t)
    if m:
        v, u = size_num(m.group(1)), m.group(2)
        return v * {"cl": .01, "ml": .001}.get(u, 1)
    return None

SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(cl|ml|liter|litre|l)\b")
PACK_RE = [re.compile(r"(\d+)\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:cl|ml|l)\b"),
           re.compile(r"\b(?:bricka|platta|fack|kartong|karton|tray|kasse|kasten|kiste|pack)\s*(\d+)\b"),
           re.compile(r"\b(\d+)\s*(?:-?pack|st\b\.?|stk|burkar|flaskor|daser|dosen|flaschen)")]
def pack_count(names, vol):
    """Cans/bottles in a pack. 1) a count written in a name (24 x 33 cl, BRICKA 24, 6 st.);
    2) a name that states the whole volume (3l BIB) means a single item;
    3) else the total volume divided by a can size in a name (7.92 l and "0,33 l" -> 24)."""
    folded = [fold(t) for t in names]
    sizes = [size_num(m.group(1)) * {"cl": .01, "ml": .001}.get(m.group(2), 1) for t in folded for m in SIZE_RE.finditer(t)]
    sizes = [u for u in sizes if u > 0]
    whole = any(abs(u - vol) / vol < 0.03 for u in sizes)
    for t in folded:
        for p in PACK_RE:
            m = p.search(t)
            if not (m and 1 < int(m.group(1)) <= 48): continue
            n = int(m.group(1))
            # "KARTONG 4 (3L BIB)" priced as one 3 l box: the count is not what the price covers
            if whole and not any(abs(n * u - vol) / vol < 0.1 for u in sizes): continue
            return n
    if whole: return 1
    for u in sizes:
        n = vol / u; r = round(n)
        if 2 <= r <= 48 and abs(n - r) / r < 0.03: return r
    return 1

STOP = set("""
torr torrt torra rott rod rot rodvin vitt vit hvid hvidvin rose rosevin mousserande sparkling sot sott halvtorr halvsot medium
vin wine wein dry sweet red white l cl ml liter flaska fl ds burk burkar daase dase dose dosen bricka kartong tray pack st stk a x och og and the
med with i in pa fran af de la le du del vol alc alk presentforpackning gaveaeske gift box giftbox geschenkpackung ekologisk ekologiskt oko okologisk bio organic
returglas pet bib bag box in travel edition specialerbjudande ks pk bk ps gl kar sk ikke uden pant plus
olika old ny new edition limited
""".split())

AGE = re.compile(r"\b(\d{1,2})\s*-?\s*(?:years?|yrs?|yo|y|ar|arig|ariga|ars|aar|arsgammal|jahre|j)\b(?:\s*(?:old|gammal))?")
def tokens(name):
    t = fold(name)
    t = AGE.sub(r" \1y ", t)   # 12y, 12 yo, 12-arig, 12 ar, 12 Years -> one word "12y"
    t = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", t)
    t = re.sub(r"\d+\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:cl|ml|l)\b", " ", t)
    t = re.sub(r"\d+(?:[.,]\d+)?\s*(?:cl|ml|liter|l)\b", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return [w for w in t.split() if w not in STOP and len(w) > 1]

def abv(name, extra=""):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", name + " " + (extra or ""))
    return num(m.group(1)) if m else None

# ---- category mapping -------------------------------------------------------
KW = [("whisky", r"whisk|bourbon|scotch|single malt"), ("gin", r"\bgin\b"), ("vodka", r"vodka|wodka"),
      ("rom", r"\brum\b|\brom\b|\bron\b|rhum"), ("cognac", r"cognac|brandy|calvados|armagnac|metaxa"),
      ("akvavit", r"akvavit|aquavit|snaps|brannvin"), ("tequila", r"tequila|mezcal"),
      ("likor", r"likor|liqueur|likoer|creme|cream|amaretto|baileys|bitter|jagermeister|shot")]

def sprit_sub(name):
    f = fold(name)
    for k, rx in KW:
        if re.search(rx, f):
            return k
    return "ovr"

def nielsen_cat(x):
    h, tags, f = x["id"], set(x["tags"]), fold(x["name"] + " " + x.get("pack", ""))
    if h[0] == "1":
        return "lask", "lask"
    if h[0] == "2":
        return ("cider", "cider") if "cider" in f or "Cider" in tags else ("ol", "ol")
    if h[0] == "3":
        if tags & {"Schaumweine / Sekt", "Champagner", "Schaumwein"} or re.search(r"champagne|cava|prosecco|cremant|sekt|brut|spumante", f):
            return "vin", "mouss"
        if tags & {"Rotwein", "Rødvin"}: return "vin", "rott"
        if tags & {"Weißwein", "Hvidvin"}: return "vin", "vitt"
        if tags & {"Rosewein", "rosévin"}: return "vin", "rose"
        if re.search(r"port|sherry|madeira|dessert", f): return "vin", "stark"
        return "vin", "ovr"
    return "sprit", sprit_sub(x["name"] + " " + " ".join(tags))

BS_SUB = {"rott": "rott", "vitt": "vitt", "rose": "rose", "mouss": "mouss", "ovr": "ovr"}
def bs_cat(x):
    c, s = x["cat"], x["sub"]
    if c == "ol": return "ol", "ol"
    if c == "cider": return "cider", "cider"
    if c == "lask": return "lask", "vatten" if s == "vatten" else ("energi" if s == "energi" else "lask")
    if c == "vin":
        if s == "ovr" and re.search(r"port|sherry|madeira", fold(x["name"])): return "vin", "stark"
        return "vin", BS_SUB[s]
    sub = s if s in ("whisky", "gin", "vodka", "rom") else ("likor" if s == "likor" else sprit_sub(x["name"]))
    return "sprit", sub

CALLE_SUB = {"roedvin": ("vin", "rott"), "hvidvin": ("vin", "vitt"), "rosevin": ("vin", "rose"), "champagne-og-mousserende": ("vin", "mouss"),
  "dessertvin": ("vin", "stark"), "portvin-og-sherry": ("vin", "stark"), "gin": ("sprit", "gin"), "rom": ("sprit", "rom"), "vodka": ("sprit", "vodka"),
  "whisky": ("sprit", "whisky"), "likoer": ("sprit", "likor"), "shots": ("sprit", "likor"), "bitter": ("sprit", "likor"),
  "snaps-og-akvavit": ("sprit", "akvavit"), "cognac-brandy-og-calvados": ("sprit", "cognac"), "tequila-og-mezcal": ("sprit", "tequila"),
  "danskvand-og-vand": ("lask", "vatten"), "energidrikke-og-sportsdrikke": ("lask", "energi")}
def calle_cat(x):
    for s in x["subs"]:
        if s in CALLE_SUB: return CALLE_SUB[s]
    c = x["cat"]
    if c == "oel": return "ol", "ol"
    if c == "cider": return "cider", "cider"
    if c == "vand": return "lask", "lask"
    if c == "vin": return "vin", "ovr"
    return "sprit", sprit_sub(x["name"])

ALDI_SUB = {"bier": ("ol", "ol"), "rotwein": ("vin", "rott"), "weisswein-rosewein": ("vin", "vitt"), "sekt-weinhaltige-getraenke": ("vin", "mouss"),
  "cola-limo-schorlen": ("lask", "lask"), "eistee": ("lask", "lask"), "mineralwasser": ("lask", "vatten"), "sport-energydrinks": ("lask", "energi")}
def aldi_cat(x):
    last, f = x["cat"].rsplit("/", 1)[-1], fold(x["brand"] + " " + x["name"])
    if last == "weisswein-rosewein" and re.search(r"\bros(e|ato)\b|rosado", f): return "vin", "rose"
    if last == "bier" and "cider" in f: return "cider", "cider"
    if last in ALDI_SUB: return ALDI_SUB[last]
    if last == "spirituosen-likoere": return "sprit", sprit_sub(x["brand"] + " " + x["name"])
    if last == "drink":   # weekly offer: only the name and description tell what it is
        a = abv(x.get("desc", ""))
        if re.search(r"\bbier\b|pils|radler|weizen|helles|lager|\bale\b", f): return "ol", "ol"
        if re.search(r"cider", f): return "cider", "cider"
        if re.search(r"sekt|prosecco|cava|cremant|champagne|spumante|secco", f): return "vin", "mouss"
        if a and a >= 15 or re.search(r"gin\b|vodka|whisk|rum\b|likor|likoer|liqueur|aperitif|brandy|korn\b", f): return "sprit", sprit_sub(x["brand"] + " " + x["name"])
        if re.search(r"\bros(e|ato)\b|rosado", f): return "vin", "rose"
        if a: return ("vin", "rott") if re.search(r"\brot\b|rosso|tinto|merlot|cabernet|shiraz|primitivo|rioja|amarone", f) else \
                     ("vin", "vitt") if re.search(r"weiss|bianco|blanc|riesling|chardonnay|grauburgunder|sauvignon", f) else ("vin", "ovr")
        return ("lask", "vatten") if "wasser" in f else ("lask", "energi") if "energy" in f else ("lask", "lask")
    if last == "alkoholfreie-getraenke":
        if re.search(r"bier|pils|radler|weizen|helles", f): return "ol", "ol"
        if re.search(r"wein|sekt|secco", f): return "vin", "ovr"
        return "lask", "lask"
    if re.search(r"\brot\b|rosso|tinto|merlot|cabernet|shiraz|primitivo|rioja", f): return "vin", "rott"
    if re.search(r"weiss|bianco|blanc|riesling|chardonnay|grauburgunder", f): return "vin", "vitt"
    return "vin", "ovr"

# ---- load -------------------------------------------------------------------
items = []  # dicts: shop, id, name, cat, sub, vol, p, o, m, cur, note, tok, abv
# Items a shop marks as sold out ("avail": false) are left out: they cannot be bought, so they are never the best buy
for x in (json.load(open(os.path.join(D, "nielsen.json"))) if os.path.getsize(os.path.join(D, "nielsen.json")) > 2 else []):
    if x.get("avail") is False: continue
    if not x.get("p"): continue
    vol = round(x["p"] / x["up"], 3) if x.get("up") and x.get("uu") == "l" else volume_from_text(x.get("pack", ""))
    c, s = nielsen_cat(x)
    disp = (x["name"] + " " + x.get("pack", "")).strip()
    items.append(dict(shop="N", id=x["id"], name=disp, base=x["name"], cat=c, sub=s, vol=vol, p=x["p"], o=x.get("o"), m=None, cur="EUR",
                      note="", abv=num(x["alc"]) if x.get("alc") else None, ean=x.get("ean", ""), ref=f'{x["id"]}|{x.get("vid", "")}'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script dir off sys.path
import bs_names
try:
    BS_DESC = json.load(open(os.path.join(D, "bordershop_desc.json")))
except Exception:
    BS_DESC = {}
for x in json.load(open(os.path.join(D, "bordershop.json"))):
    x = dict(x, name=bs_names.fix(x, BS_DESC.get(x["id"]))[0])   # a real name instead of a marketing sentence
    vol = round(x["p"] / x["up"], 3) if x.get("up") and x.get("uu") == "l" else volume_from_text(x["name"])
    c, s = bs_cat(x)
    items.append(dict(shop="B", id=x["id"], name=x["name"], base=x["name"], cat=c, sub=s, vol=vol, p=x["p"], o=x.get("o"), m=x.get("m"), cur="DKK",
                      note="te" if x.get("te") else "", abv=abv(x["name"]), ean="", ref=x.get("url", "")))
CURL = json.load(open(os.path.join(D, "calle_urls.json"))) if os.path.exists(os.path.join(D, "calle_urls.json")) else {}
NONDRINK = re.compile(r"pumpe|vingavepose|champagnekoler|poloshirt|patronbaelte")
for i, line in enumerate(open(os.path.join(D, "calle.tsv"), encoding="utf-8")):
    f = line.rstrip("\n").split("\t") + [""] * 6
    cs, name = f[0], f[1]
    if not f[2] or NONDRINK.search(fold(name)): continue
    c, s = cs.split(":")
    if s == "?":
        s = sprit_sub(name)
        if s == "ovr" and re.search(r"sirup|mix|juice|tonic|lemonade", fold(name)): c, s = "lask", "mixer"
    m = [int(f[4]), float(f[5])] if f[4] else None
    items.append(dict(shop="C", id=str(i), name=name, base=name, cat=c, sub=s, vol=volume_from_text(name), p=float(f[2]),
                      o=float(f[3]) if f[3] else None, m=m, cur="DKK", note=f[6], abv=abv(name), ean="", ref=CURL.get(name, "")))

# ALDI Nord: prices without the German deposit on the shelf; it is added here (note "pf<deposit>"),
# since a buyer taking the cans home cannot get it back.
# NO_ALDI=1 leaves ALDI out: data/prices.json is built that way for app versions from before ALDI, whose page
# has no ALDI column; data/prices-v2.json has ALDI.
ALDI_FILE = os.path.join(D, "aldi.json")
for x in (json.load(open(ALDI_FILE)) if os.path.exists(ALDI_FILE) and os.environ.get("NO_ALDI") != "1" else []):
    if not x.get("p") or x.get("avail") is False or re.search(r"zylinder|sirup", fold(x["name"])): continue
    unit = re.sub(r"(?<=\d)-|-(?=[A-Za-zÄÖÜäöü])", " ", x.get("unit") or "")
    x["brand"] = html.unescape(x["brand"])   # older aldi.json files have "CLARKE&apos;S"
    base = (x["brand"] + " " + x["name"]).strip() if x["brand"].lower() not in x["name"].lower() else x["name"]
    vol = round(x["p"] / x["base"], 3) if x.get("base") and x.get("scale", "").lower() in ("l", "liter") else volume_from_text(unit)
    c, sub = aldi_cat(x)
    dep = x.get("dep") or 0
    items.append(dict(shop="A", id=x["id"], name=(base + " " + unit).strip(), base=base, cat=c, sub=sub, vol=vol, p=round(x["p"] + dep, 2),
                      o=None, m=None, cur="EUR", note=f"pf{dep:g}" if dep else "", abv=abv(x["name"] + " " + x.get("desc", "")), ean="", ref=x.get("url", ""),
                      brand=bool(x["brand"])))

for it in items:
    it["tok"] = tokens(it["base"])

# ---- matching ---------------------------------------------------------------
def sim(a, b):
    A, B = set(a["tok"]), set(b["tok"])
    if not A or not B: return 0
    if a["tok"][0] not in B and b["tok"][0] not in A: return 0  # brand word must be shared
    s = len(A & B) / len(A | B)
    if a["abv"] and b["abv"] and abs(a["abv"] - b["abv"]) > 0.6: s -= 0.5
    return s

def same_vol(a, b):
    if not a["vol"] or not b["vol"]: return False
    return abs(a["vol"] - b["vol"]) / max(a["vol"], b["vol"]) < 0.03

by_shop = defaultdict(list)
for it in items: by_shop[it["shop"]].append(it)
index = defaultdict(list)  # (shop, cat, first token) -> items
for it in items:
    for t in it["tok"][:2]:
        index[(it["shop"], it["cat"], t)].append(it)

used = set()
groups = []
TH = 0.5
order = by_shop["B"] + by_shop["N"] + by_shop["C"] + by_shop["A"]
for it in order:
    if id(it) in used: continue
    used.add(id(it))
    g = {it["shop"]: it}
    for other in ("B", "N", "C", "A"):
        if other in g: continue
        best, bs = None, TH
        cands = {id(c): c for t in it["tok"][:2] for c in index[(other, it["cat"], t)]}
        for c in cands.values():
            if id(c) in used or not same_vol(it, c): continue
            # ALDI sells mostly its own labels with generic names ("Grauer Burgunder"): pair only a branded
            # ALDI product, and only when the names hold the same words
            if "A" in (it["shop"], c["shop"]):
                a = it if it["shop"] == "A" else c
                if not a.get("brand") or set(it["tok"]) != set(c["tok"]): continue
                kind = lambda x: {w for w in re.findall(r"[a-z]+", fold(x["base"])) if w in ("rose", "rosato", "rosado", "rot", "rosso", "weiss", "blanc", "zero", "light")}
                if kind(it) != kind(c): continue
            s = sim(it, c)
            # a candidate must also agree with members already in the group
            if any(not same_vol(c, m) for m in g.values()): continue
            if s > bs: best, bs = c, s
        if best:
            g[other] = best; used.add(id(best))
    groups.append(g)

# ---- Reference prices (Systembolaget SE, Vinmonopolet NO; never shops on Fehmarn) ----
# data/systembolaget.tsv: nr, cat (s/v/o/c/a), name, ml, abv, price SEK.
# data/vinmonopolet.tsv:  code, main_category, name, ml, abv, price NOK, url path.
# Both are collected by hand in the browser; see memory notes.
SB_CATS = {"s": {"sprit"}, "v": {"vin", "sprit"}, "o": {"ol"}, "c": {"cider", "ol"}, "a": {"lask", "ol", "vin", "cider"}}
WINE = {"vin", "sprit"}
VM_CATS = {"brennevin": {"sprit"}, "rødvin": WINE, "hvitvin": WINE, "rosévin": WINE, "musserende_vin": WINE, "perlende_vin": WINE,
           "sterkvin": WINE, "aromatisert_vin": WINE, "fruktvin": WINE, "øl": {"ol"}, "sider": {"cider", "ol"},
           "mjød": WINE, "alkoholfritt": {"lask", "ol", "vin", "cider"}}
NOALC = re.compile(r"alkoholfri|alcohol.?free|non.?alc|0[.,]0\s*%?|\bzero\b|alkoholfrei|\bcero\b")
def mtok(name):
    return [w for w in tokens(name) if not re.fullmatch(r"(19|20)\d\d", w)]

VM_COL = {"rødvin": "rott", "hvitvin": "vitt", "rosévin": "rose"}
def colour(name):
    w = set(re.findall(r"[a-z]+", fold(name)))
    if "zinfandel" in w and "white" in w: return "rose"   # White Zinfandel is a rosé
    if w & {"rose", "rosado", "rosato", "rosevin"}: return "rose"
    if w & {"rod", "rot", "red", "rodvin", "tinto", "rosso", "rouge", "rode"}: return "rott"
    if w & {"vit", "vitt", "hvid", "hvidvin", "white", "blanc", "bianco", "blanco", "weiss", "weisswein", "hvitvin"}: return "vitt"
    return None

def load_ref(fname, catmap, noalc_cat, ref_col):
    path = os.path.join(D, fname); res = []
    if not os.path.exists(path): return res
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 6 or not f[5]: continue
        nr, c, name, ml, ab, p = f[:6]
        if c not in catmap: continue
        res.append(dict(nr=f[ref_col], cats=catmap[c], col=VM_COL.get(c) or colour(name), fizz={"musserende_vin": True, "perlende_vin": True, "rødvin": False, "hvitvin": False, "rosévin": False}.get(c), noalc=c == noalc_cat or bool(NOALC.search(fold(name))),
                        name=name, tok=mtok(name), vol=int(ml) / 1000 if ml else None,
                        abv=float(ab) if ab else None, p=float(p)))
    return res

# words that may differ between two names for the same product (descriptions, not variants)
SB_IGN = set("""original classic premium london gin vodka whisky whiskey rum rom liqueur likor likoer cognac bourbon
single malt scotch irish cream tequila years year yo lager pilsner pils beer ol oel cider export
reserve reserva rosso tinto pet kombipack multipack ekologisk eko oko bio cl bitter dram aquavit akvavit
blandad skotsk irlandsk kanadensisk amerikansk ortlikor spritdryck lagerol
akevitt sider brennevin vin rodvin hvitvin rosevin musserende boks flaske
rosado rosato blanco bianco blanc rouge red white
kentucky straight tennessee blended distillers distiller select selection gp present presentkartong presentask""".split())
KIND = {"gin": "gin", "vodka": "vodka", "whisky": "whisky", "whiskey": "whisky", "bourbon": "whisky", "scotch": "whisky",
        "rum": "rum", "rom": "rum", "cognac": "cognac", "tequila": "tequila",
        "aquavit": "akv", "akvavit": "akv", "akevitt": "akv"}
def nums(name):
    # stand-alone numbers left after sizes and strengths are removed ("No.1" vs "No.3", "1664"), years excluded
    t = fold(name)
    t = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", t)
    t = re.sub(r"\d+\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:cl|ml|l)\b", " ", t)
    t = re.sub(r"\d+(?:[.,]\d+)?\s*(?:cl|ml|liter|l)\b", " ", t)
    return {n for n in re.findall(r"\d+", t) if not re.fullmatch(r"(19|20)\d\d", n)}
def sb_sim(it, s):
    a = mtok(it["base"]); A, B = set(a), set(s["tok"])
    if not A or not B: return 0
    # rum is not vodka, No.1 is not No.3, even though those words are otherwise ignorable
    ka, kb = {KIND[w] for w in A if w in KIND}, {KIND[w] for w in B if w in KIND}
    if ka and kb and not ka & kb: return 0
    na, nb = nums(it["base"]), nums(s["name"])
    if na and nb and na != nb: return 0
    # a vintage a year or two apart is the same wine; a 1975 colheita is not the 2015
    ya, yb = [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", it["base"])], [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", s["name"])]
    tol = 0 if {"colheita", "vintage"} & (A | B) else 3
    if ya and yb and min(abs(x - y) for x in ya for y in yb) > tol: return 0
    if s["tok"][0] not in A and a[0] not in B: return 0
    if s["abv"] and it["abv"] and abs(s["abv"] - it["abv"]) > 0.6: return 0
    # wine colours are stopwords for shop matching, but white must never meet rosé here
    fcol = it["sub"] if it["sub"] in ("rott", "vitt", "rose") else colour(it["base"])
    if s["col"] and fcol and s["col"] != fcol: return 0
    if it["cat"] == "vin" and (s["col"] == "rose") != (fcol == "rose"): return 0   # Prosecco is not Prosecco Rosé
    if s["fizz"] is not None and it["sub"] in ("rott", "vitt", "rose", "mouss") and s["fizz"] != (it["sub"] == "mouss"): return 0   # sparkling is not still
    j = len(A & B) / len(A | B)
    # every word that differs must be a plain description, so "Pinot Noir" never meets "Riesling"
    # an age on one side only is fine up to 5 years (Bushmills Original 5 YO = Bushmills Original, Kilbeggan 4 Years is the
    # plain bottle) but not Bushmills 10 vs Bushmills Original or Loch Lomond vs Loch Lomond 21; 12y vs 18y is caught by nums()
    if {w for w in (A ^ B) - SB_IGN if not re.fullmatch(r"\d+y", w)}: return 0
    if any(re.fullmatch(r"\d+y", w) and int(w[:-1]) > 5 for w in A ^ B): return 0
    # "Export" is often just a label (Norrlands Guld Export) but can be a different beer (Carlsberg Export): let the strength decide
    if "export" in A ^ B and not (s["abv"] and it["abv"]): return 0
    return j or 0.01

def match_ref(key, ref_items):
    index = defaultdict(list)
    for s in ref_items:
        for t in s["tok"][:2]: index[t].append(s)
    hits = 0
    for g in groups:
        best, bkey = None, None
        for k, it in g.items():
            if k in ("S", "V"): continue
            noalc = bool(NOALC.search(fold(it["base"])))
            cands = {id(s): s for t in mtok(it["base"])[:2] for s in index[t]}
            for s in cands.values():
                if it["cat"] not in s["cats"] or s["noalc"] != noalc: continue
                sc = sb_sim(it, s)
                if not sc: continue
                target = it["vol"] or {"sprit": 0.7, "vin": 0.75}.get(it["cat"], 0.33)
                same = bool(s["vol"] and abs(target - s["vol"]) / max(target, s["vol"]) < 0.03)
                # prefer the same bottle size, then the best name match, then the nearest size
                kk = (same, round(sc, 2), -abs(target - (s["vol"] or 0)))
                if bkey is None or kk > bkey: best, bkey = s, kk
        if best:
            g[key] = best; hits += 1
    return hits

sb_items = load_ref("systembolaget.tsv", SB_CATS, "a", 0)
sb_hits = match_ref("S", sb_items)
vm_items = load_ref("vinmonopolet.tsv", VM_CATS, "alkoholfritt", 6)
vm_hits = match_ref("V", vm_items)

# ---- output -----------------------------------------------------------------
def entry(it):
    e = [it["p"], it["o"] or 0]
    if it["m"]: e += [it["m"][0], it["m"][1]]
    else: e += [0, 0]
    e.append(it["note"] or "")
    e.append(it["name"])
    e.append(it.get("ref", ""))
    return e

def sb_entry(s):
    # same layout as a shop entry, plus the bottle size in litres at index 7
    return [s["p"], 0, 0, 0, "", s["name"], s["nr"], s["vol"] or 0]

out = []
for g in groups:
    lead = g.get("B") or g.get("N") or g.get("C") or g.get("A")
    n = pack_count([v["name"] for k, v in g.items() if k not in ("S", "V")], lead["vol"]) if lead["vol"] else 1
    out.append({"c": lead["cat"], "s": lead["sub"], "v": lead["vol"] or 0, **({"u": n} if n > 1 else {}),
                **{k: (sb_entry(v) if k in ("S", "V") else entry(v)) for k, v in g.items()}})
stats = defaultdict(int)
for g in groups: stats[len([k for k in g if k not in ("S", "V")])] += 1
print("systembolaget", len(sb_items), "items, matched to", sb_hits, "groups")
print("vinmonopolet", len(vm_items), "items, matched to", vm_hits, "groups")
json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
print("items", len(items), "groups", len(groups), "by size", dict(stats), "bytes", os.path.getsize(OUT))
for g in [g for g in groups if len(g) == 3 and "S" not in g and "V" not in g][:15]:
    print(" | ".join(f"{k}:{v['name'][:45]} {v['p']}" for k, v in g.items()))
