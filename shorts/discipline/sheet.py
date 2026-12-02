"""Contact sheet from build/still_*.png (or from a video with --video every N seconds), safe zone drawn in green."""
import sys, glob, os, subprocess
from PIL import Image, ImageDraw
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build")
if len(sys.argv) > 1:
    vid, every = sys.argv[1], float(sys.argv[2]); d = os.path.join(B, "sheetframes"); os.makedirs(d, exist_ok=True)
    for f in glob.glob(d + "/*.png"): os.remove(f)
    subprocess.run(["ffmpeg", "-v", "error", "-i", vid, "-vf", f"fps=1/{every}", d + "/f_%03d.png"], check=True)
    fs = sorted(glob.glob(d + "/*.png")); labels = [f"{i*every:.0f}s" for i in range(len(fs))]
else:
    fs = sorted(glob.glob(B + "/still_*.png")); labels = [os.path.basename(f)[6:-4] for f in fs]
cols = 8; rows = (len(fs) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 274, rows * 500), (40, 40, 40)); dr = ImageDraw.Draw(sheet)
for i, (f, l) in enumerate(zip(fs, labels)):
    im = Image.open(f).convert("RGB").resize((270, 480)); x, y = (i % cols) * 274, (i // cols) * 500
    sheet.paste(im, (x, y)); dr.rectangle([x, y + 250 / 4, x + 270 - 140 / 4, y + 480 - 420 / 4], outline=(0, 255, 0))
    dr.text((x + 4, y + 482), l, fill=(255, 255, 255))
out = os.path.join(B, sys.argv[3] if len(sys.argv) > 3 else "sheet.png"); sheet.save(out); print(out)
