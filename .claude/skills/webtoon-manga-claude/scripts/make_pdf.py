#!/usr/bin/env python3
"""Join pages or strips into one reading PDF with Pillow (no other dependency).

Usage: make_pdf.py --out episode.pdf page1.png page2.png ...   (files in reading order)
For right-to-left manga pass the pages in the order they should be turned (page 1 first).
"""
import argparse
from PIL import Image

p = argparse.ArgumentParser()
p.add_argument("pages", nargs="+"); p.add_argument("--out", required=True)
a = p.parse_args()
ims = [Image.open(f).convert("RGB") for f in a.pages]
ims[0].save(a.out, save_all=True, append_images=ims[1:], resolution=150)
print(a.out, len(ims), "pages")
