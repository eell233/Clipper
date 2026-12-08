import sys, glob
from PIL import Image
fs = sorted(glob.glob(sys.argv[1] + "/frame_*.png"))
n = len(fs); cols = 5; rows = (n + cols - 1) // cols
tw, th = 432, 768
sheet = Image.new("RGB", (cols * tw, rows * th), (255, 255, 255))
for i, f in enumerate(fs):
    sheet.paste(Image.open(f).resize((tw - 6, th - 6)), ((i % cols) * tw, (i // cols) * th))
sheet.save(sys.argv[2])
