"""Render chosen timestamps into a labelled grid: python3 preview.py out.png 0.0 1.0 ..."""
import sys, time
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont
from scenes import render_frame
from timeline import FPS

def one(t):
    return render_frame(int(round(t * FPS)))

if __name__ == "__main__":
    out = sys.argv[1]
    ts = [float(x) for x in sys.argv[2:]]
    t0 = time.time()
    with Pool(4) as p:
        frames = p.map(one, ts)
    cols = min(6, len(ts))
    rows = (len(ts) + cols - 1) // cols
    tw, th = 360, 640
    sheet = Image.new("RGB", (cols * tw, rows * (th + 30)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 22)
    for i, (t, fr) in enumerate(zip(ts, frames)):
        x, y = (i % cols) * tw, (i // cols) * (th + 30)
        sheet.paste(fr.resize((tw, th), Image.LANCZOS), (x, y + 30))
        d.text((x + 8, y + 3), f"t={t:.2f}s  f={int(round(t*FPS))}", font=f, fill=(255, 255, 255))
    sheet.save(out)
    print(f"{len(ts)} frames in {time.time()-t0:.1f}s")
