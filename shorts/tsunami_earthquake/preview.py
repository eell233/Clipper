"""Render selected timestamps to PNG: python preview.py OUTDIR t1 t2 ..."""
import sys, time
from PIL import Image
import scenes
from gfx import W, H, FPS
out = sys.argv[1]
for tt in sys.argv[2:]:
    fi = min(int(round(float(tt) * FPS)), scenes.NFRAMES - 1)
    t0 = time.time()
    Image.frombytes("RGB", (W, H), scenes.render_frame(fi)).save(f"{out}/f_{float(tt):05.2f}.png")
    print(tt, f"{time.time()-t0:.3f}s")
