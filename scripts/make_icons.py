# Draws the app icon (bottle over two waves on the app's teal) into icons/ (Play listing) and the Android app. Run: python3 -I scripts/make_icons.py
import os
from PIL import Image, ImageDraw
TEAL, WHITE, SOFT = (11, 110, 130), (255, 255, 255), (134, 205, 219)
S = 2048  # supersampled canvas

def draw(maskable, fg=False):
    # fg: motif only on a transparent canvas, scaled into the adaptive-icon safe zone (Android)
    im = Image.new("RGBA", (S, S), TEAL if maskable and not fg else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if not maskable and not fg:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=TEAL)
    k = 0.62 if fg else 0.78 if maskable else 1.0          # keep the motif inside the maskable safe zone
    c = S / 2
    P = lambda x, y: (c + (x - c) * k, c + (y - c) * k)
    # bottle: neck, shoulders and body
    body = [P(760, 820), P(1288, 1500)]
    d.rounded_rectangle([*body[0], *body[1]], radius=int(110 * k), fill=WHITE)
    d.polygon([P(760, 900), P(905, 640), P(1143, 640), P(1288, 900)], fill=WHITE)
    d.rounded_rectangle([*P(925, 330), *P(1123, 700)], radius=int(40 * k), fill=WHITE)
    d.rounded_rectangle([*P(905, 300), *P(1143, 380)], radius=int(30 * k), fill=WHITE)
    # label
    d.rounded_rectangle([*P(840, 1030), *P(1208, 1260)], radius=int(40 * k), fill=TEAL)
    # two waves
    import math
    for i, (y0, col) in enumerate(((1610, WHITE), (1760, SOFT))):
        r = 35 * k  # round stroke: a dot every 2 px along the curve
        for x in range(380, 1670, 2):
            px, py = P(x, y0 + 55 * math.sin((x - 380) / 1290 * 2 * math.pi * 2))
            d.ellipse([px - r, py - r, px + r, py + r], fill=col)
    return im

out = os.path.join(os.path.dirname(__file__), "..", "icons")
os.makedirs(out, exist_ok=True)
for name, size, m in (("icon-192.png", 192, False), ("icon-512.png", 512, False),
                      ("maskable-512.png", 512, True), ("apple-touch-icon.png", 180, True)):
    draw(m).resize((size, size), Image.LANCZOS).save(os.path.join(out, name))
# Android launcher icons
res = os.path.join(os.path.dirname(__file__), "..", "android", "app", "src", "main", "res")
if os.path.isdir(os.path.dirname(res)):
    for dpi, mult in (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4)):
        dd = os.path.join(res, "mipmap-" + dpi); os.makedirs(dd, exist_ok=True)
        draw(False).resize((int(48 * mult),) * 2, Image.LANCZOS).save(os.path.join(dd, "ic_launcher.png"))
        draw(True, fg=True).resize((int(108 * mult),) * 2, Image.LANCZOS).save(os.path.join(dd, "ic_launcher_foreground.png"))
print("icons written")
