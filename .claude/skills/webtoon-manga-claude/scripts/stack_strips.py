#!/usr/bin/env python3
"""Stack webtoon panels into tall vertical strips that fit the story site's limits.

The story site takes at most 60 pictures per episode and 5 MB each. Panels are resized to one
width, stacked with a gap (white by default), and cut into strips no taller than --max-height
that never split a panel. Output is JPEG, quality lowered until each strip is under --max-mb.

Usage: stack_strips.py --out strips/ [--width 800] [--gap 24] [--max-height 4000]
                       [--max-mb 4.5] [--bg "#ffffff"] panel1.png panel2.png ...
Writes strips/strip-01.jpg, strip-02.jpg ... in reading order and prints their paths.
Requires Pillow.
"""
import argparse, io, os
from PIL import Image


def main():
    p = argparse.ArgumentParser()
    p.add_argument("panels", nargs="+"); p.add_argument("--out", required=True)
    p.add_argument("--width", type=int, default=800); p.add_argument("--gap", type=int, default=24)
    p.add_argument("--max-height", type=int, default=4000); p.add_argument("--max-mb", type=float, default=4.5)
    p.add_argument("--bg", default="#ffffff")
    a = p.parse_args()
    ims = []
    for f in a.panels:
        im = Image.open(f).convert("RGB")
        ims.append(im.resize((a.width, round(im.height * a.width / im.width)), Image.LANCZOS))
    groups, cur, h = [], [], 0
    for im in ims:
        add = im.height + (a.gap if cur else 0)
        if cur and h + add > a.max_height:
            groups.append(cur); cur, h = [], 0; add = im.height
        cur.append(im); h += add
    if cur:
        groups.append(cur)
    os.makedirs(a.out, exist_ok=True)
    for n, g in enumerate(groups, 1):
        canvas = Image.new("RGB", (a.width, sum(i.height for i in g) + a.gap * (len(g) - 1)), a.bg)
        y = 0
        for im in g:
            canvas.paste(im, (0, y)); y += im.height + a.gap
        for q in (90, 82, 74, 66, 58, 50):
            buf = io.BytesIO(); canvas.save(buf, "JPEG", quality=q, optimize=True)
            if len(buf.getvalue()) <= a.max_mb * 1024 * 1024:
                break
        path = os.path.join(a.out, f"strip-{n:02d}.jpg")
        open(path, "wb").write(buf.getvalue())
        print(path, f"{canvas.width}x{canvas.height}", f"{len(buf.getvalue()) // 1024} KB")


if __name__ == "__main__":
    main()
