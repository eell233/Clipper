#!/usr/bin/env python3
"""Draw exact speech balloons, captions and sound effects on a page image (Pillow + Raqm).

Text is typeset, never generated, so every letter is exact in any script (Bangla,
Hindi, Arabic and Chinese shape correctly when Pillow has Raqm).

Spec JSON:
  {"font": "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",  (default for every balloon)
   "balloons": [
     {"box": [x, y, w, h], "text": "Hello!", "shape": "ellipse|rect|caption|none",
      "tail": [tx, ty], "size": 40, "color": "#000", "fill": "#fff", "direction": "ltr|rtl", "font": "per-balloon font, needed when a script lacks Latin letters"}
   ]}
Coordinates are fractions (0 to 1) of the page, or pixels if any value is above 1.
`size` is the maximum font size; the text shrinks until it fits inside the box.

Usage: letter.py page.png spec.json out.png
"""
import json, sys
from PIL import Image, ImageDraw, ImageFont


def px(v, total):
    return v * total if v <= 1 else v


def wrap(draw, text, font, width, direction):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font, direction=direction) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + [cur] if cur else lines


def fit(draw, text, fontpath, size, w, h, direction):
    for s in range(int(size), 9, -2):
        f = ImageFont.truetype(fontpath, s, layout_engine=ImageFont.Layout.RAQM)
        lines = wrap(draw, text, f, w, direction)
        lh = int(s * 1.35)
        if len(lines) * lh <= h and all(draw.textlength(l, font=f, direction=direction) <= w for l in lines):
            return f, lines, lh
    raise SystemExit(f"text does not fit its box, enlarge it or shorten: {text[:40]!r}")


def main(page, spec, out):
    img = Image.open(page).convert("RGBA")
    W, H = img.size
    sp = json.load(open(spec, encoding="utf8"))
    d = ImageDraw.Draw(img)
    for b in sp["balloons"]:
        x, y, w, h = (px(b["box"][0], W), px(b["box"][1], H), px(b["box"][2], W), px(b["box"][3], H))
        shape, fill, col = b.get("shape", "ellipse"), b.get("fill", "#ffffff"), b.get("color", "#000000")
        dr = b.get("direction", "ltr")
        if shape == "ellipse":
            if b.get("tail"):
                tx, ty = px(b["tail"][0], W), px(b["tail"][1], H)
                cx, cy = x + w / 2, y + h / 2
                d.polygon([(cx - w * .12, cy), (cx + w * .12, cy), (tx, ty)], fill=fill, outline="black")
            d.ellipse([x, y, x + w, y + h], fill=fill, outline="black", width=3)
            if b.get("tail"):
                d.polygon([(cx - w * .10, cy), (cx + w * .10, cy), (tx, ty)], fill=fill)
            tw, th = w * .72, h * .66
        elif shape in ("rect", "caption"):
            d.rectangle([x, y, x + w, y + h], fill=("#fff6c8" if shape == "caption" else fill), outline="black", width=3)
            tw, th = w * .92, h * .86
        else:
            tw, th = w, h
        f, lines, lh = fit(d, b["text"], b.get("font", sp["font"]), b.get("size", 40), tw, th, dr)
        ty0 = y + (h - len(lines) * lh) / 2
        for i, l in enumerate(lines):
            lw = d.textlength(l, font=f, direction=dr)
            d.text((x + (w - lw) / 2, ty0 + i * lh), l, font=f, fill=col, direction=dr)
    img.convert("RGB").save(out)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
