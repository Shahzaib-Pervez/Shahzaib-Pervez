"""
Turns assets/portrait.jpg into a *coloured* ASCII portrait for the profile card.

    photo ──► person mask ──► tone stretch + detail ──► cell average ──► glyph (by tone) + colour (by photo)

Writes portrait.json, which today.py reads every day to draw dark_mode.svg / light_mode.svg:
    { "cols", "rows",
      "dark":  { "palette": ["#rrggbb", ...], "text": [row, ...], "color": [row of palette keys, ...] },
      "light": { ... } }

Usage:  python ascii_portrait.py [--preview]        (needs Pillow)
"""
import argparse
import colorsys
import json
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "assets", "portrait.jpg")
FONTS = [r"C:\Windows\Fonts\consola.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
FONT = next((f for f in FONTS if os.path.exists(f)), None)

COLS, ROWS = 160, 112
CELL_ASPECT = 0.602 / 1.15            # glyph advance ÷ line height used in the SVG
RAMP = " .'`:-~=+*ixcoaz#%XO0B&@"      # light → dense; hand-tuned so hair & suit keep texture
KEYS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
N_COLORS = 56

# Silhouette in the coordinates of the 460×460 photo (head ellipse + neck + blazer polygon).
HEAD = (141, 88, 279, 296)
BODY = [(176, 262), (150, 280), (112, 300), (94, 335), (82, 460),
        (430, 460), (418, 345), (398, 312), (352, 288), (286, 268), (262, 252)]
CROP_TOP, CROP_BOTTOM, CROP_CX = 72, 412, 224


def mask_for(size):
    sx, sy = size[0] / 460, size[1] / 460
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.ellipse([HEAD[0] * sx, HEAD[1] * sy, HEAD[2] * sx, HEAD[3] * sy], fill=255)
    d.polygon([(x * sx, y * sy) for x, y in BODY], fill=255)
    return m.filter(ImageFilter.GaussianBlur(2.5 * sx))


def build():
    im = Image.open(IMG).convert("RGB")
    W, H = im.size
    mask = mask_for(im.size)

    top, bottom = int(CROP_TOP * H / 460), int(CROP_BOTTOM * H / 460)
    ch = bottom - top
    cw = int(round(ch * COLS * CELL_ASPECT / ROWS))
    x0 = max(0, min(W - cw, int(CROP_CX * W / 460 - cw / 2)))
    box = (x0, top, x0 + cw, bottom)
    im, mask = im.crop(box), mask.crop(box)

    # tone: local contrast + sharpening for the face, stretched only over the person
    gray = ImageOps.grayscale(im).filter(ImageFilter.MedianFilter(3))
    gray = Image.blend(gray, ImageOps.equalize(gray, mask=mask), 0.55)   # local detail in face & hair
    gray = gray.filter(ImageFilter.UnsharpMask(radius=2, percent=170, threshold=2))
    vals = sorted(v for v, m in zip(gray.get_flattened_data(), mask.get_flattened_data()) if m > 128)
    lo, hi = vals[int(len(vals) * 0.02)], vals[int(len(vals) * 0.995)]

    col = ImageEnhance.Color(im).enhance(1.35)
    tone = gray.resize((COLS, ROWS), Image.Resampling.BOX).load()
    rgb = col.resize((COLS, ROWS), Image.Resampling.BOX).load()
    cover = mask.resize((COLS, ROWS), Image.Resampling.BOX).load()

    out = {"cols": COLS, "rows": ROWS}
    top_i = len(RAMP) - 1
    for theme in ("dark", "light"):
        chars, colors = [], []
        for r in range(ROWS):
            crow, ccol = [], []
            for c in range(COLS):
                if cover[c, r] < 120:
                    crow.append(" ")
                    ccol.append((0, 0, 0))
                    continue
                t = max(0.0, min(1.0, (tone[c, r] - lo) / (hi - lo + 1e-6)))
                h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in rgb[c, r]))
                if theme == "dark":                     # bright pixel → dense glyph, lifted colour
                    d = t ** 0.8
                    s, v = min(1.0, s * 1.15), 0.42 + 0.58 * t ** 0.9
                else:                                   # dense glyphs everywhere; the photo colour carries the image
                    d = 0.30 + 0.70 * (1 - t)
                    s, v = min(1.0, s * 1.5 + 0.06), 0.05 + 0.62 * t ** 1.25
                crow.append(RAMP[max(1, min(top_i, round(1 + d * (top_i - 1))))])
                ccol.append(tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, s, v)))
            chars.append(crow)
            colors.append(ccol)

        # shared palette so the SVG can use short CSS classes and long same-colour runs
        flat = [px for row in colors for px in row]
        q = Image.new("RGB", (COLS, ROWS))
        q.putdata(flat)
        q = q.quantize(colors=N_COLORS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal = q.getpalette()[:N_COLORS * 3]
        idx = list(q.get_flattened_data())
        palette = ["#%02x%02x%02x" % tuple(pal[i * 3:i * 3 + 3]) for i in range(N_COLORS)]
        text = ["".join(row).rstrip() for row in chars]
        ckeys = ["".join(KEYS[idx[r * COLS + c]] for c in range(len(text[r]))) for r in range(ROWS)]
        out[theme] = {"palette": palette, "text": text, "color": ckeys}

    with open(os.path.join(HERE, "portrait.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    return out


def preview(data, path, theme="dark", size=10):
    font = ImageFont.truetype(FONT, size)
    lh = size * 1.15
    bg = (13, 17, 23) if theme == "dark" else (255, 255, 255)
    t = data[theme]
    img = Image.new("RGB", (int(COLS * size * 0.602) + 20, int(ROWS * lh) + 20), bg)
    d = ImageDraw.Draw(img)
    for r, (row, keys) in enumerate(zip(t["text"], t["color"])):
        for c, ch in enumerate(row):
            if ch != " ":
                d.text((10 + c * size * 0.602, 10 + r * lh), ch, font=font, fill=t["palette"][KEYS.index(keys[c])])
    img.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="folder to write portrait_dark.png / portrait_light.png into")
    a = ap.parse_args()
    data = build()
    if a.preview:
        for th in ("dark", "light"):
            preview(data, os.path.join(a.preview, f"portrait_{th}.png"), th)
    print(f"wrote portrait.json · {COLS}×{ROWS} · {N_COLORS} colours")
