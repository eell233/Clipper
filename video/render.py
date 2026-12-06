#!/usr/bin/env python3
"""Render "Why does Kai Cenat hate Diddy Bluds?" (60 s seamless loop).

    python video/render.py            # full render -> output/diddy_bluds_loop.mp4
    python video/render.py --stills   # key stills + storyboard only (fast)
    python video/render.py --workers 4

Requires: numpy, pycairo, Pillow, ffmpeg on PATH.
"""
import argparse
import os
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "output")

from engine import W, H, FPS, N_FRAMES, new_surface  # noqa: E402
import scenes  # noqa: E402
import audio  # noqa: E402

STILL_TIMES = [0.0, 2.0, 6.5, 9.6, 11.0, 13.2, 16.2, 17.8, 18.9, 21.5, 24.7, 26.4, 27.5,
               31.8, 34.0, 35.9, 37.8, 38.9, 42.2, 45.5, 46.9, 48.1, 49.4, 51.8, 53.5,
               55.5, 57.3, 58.1, 58.6, 59.1, 59.6, 59.9667]
STORYBOARD_TIMES = [0.0, 6.5, 13.2, 17.8, 24.7, 27.5, 34.0, 35.9, 38.9, 45.5, 47.0, 51.8,
                    55.5, 58.1, 59.6]


def frame_rgb(t):
    surf, ctx = new_surface()
    ctx.set_source_rgb(0, 0, 0)
    ctx.paint()
    scenes.render_frame(ctx, t)
    surf.flush()
    buf = np.ndarray((H, W, 4), np.uint8, buffer=surf.get_data()).copy()
    return buf  # BGRA


def render_index(i):
    return frame_rgb(i / FPS).tobytes()


def save_png(t, path):
    from PIL import Image
    a = frame_rgb(t)
    Image.fromarray(a[:, :, [2, 1, 0]]).save(path)


def storyboard(path):
    from PIL import Image, ImageDraw, ImageFont
    cols = 5
    tw, th = 216, 384
    rows = (len(STORYBOARD_TIMES) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 12) + 12, rows * (th + 52) + 12), (18, 14, 26))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 22)
    except OSError:
        font = ImageFont.load_default()
    for k, t in enumerate(STORYBOARD_TIMES):
        a = frame_rgb(t)
        im = Image.fromarray(a[:, :, [2, 1, 0]]).resize((tw, th), Image.LANCZOS)
        x = 12 + (k % cols) * (tw + 12)
        y = 12 + (k // cols) * (th + 52)
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + th + 10), f"{t:05.2f}s  {scenes.scene_at(t)}", fill=(230, 230, 240),
                  font=font)
    sheet.save(path)


def loop_check():
    a = frame_rgb(0.0).astype(np.int16)
    b = frame_rgb(60.0).astype(np.int16)
    diff = np.abs(a - b)[:, :, :3]
    return int(diff.max()), float(diff.mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true", help="only render stills + storyboard")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--out", default=os.path.join(OUT, "diddy_bluds_loop.mp4"))
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    if args.stills:
        sdir = os.path.join(OUT, "stills")
        os.makedirs(sdir, exist_ok=True)
        for t in STILL_TIMES:
            save_png(t, os.path.join(sdir, f"t{t:06.2f}.png"))
        storyboard(os.path.join(OUT, "storyboard.png"))
        print("loop check (max, mean abs diff frame0 vs t=60):", loop_check())
        return

    t0 = time.time()
    wav = os.path.join(OUT, "audio_loop.wav")
    audio.build(wav)
    print(f"audio done ({time.time() - t0:.1f}s)")

    silent = args.out.replace(".mp4", "_video.mp4")
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", silent], stdin=subprocess.PIPE)
    with Pool(args.workers) as pool:
        for i, fr in enumerate(pool.imap(render_index, range(N_FRAMES), chunksize=8)):
            ff.stdin.write(fr)
            if i % 150 == 0:
                print(f"frame {i}/{N_FRAMES}  ({time.time() - t0:.0f}s)", flush=True)
    ff.stdin.close()
    ff.wait()

    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "60", "-shortest",
        "-movflags", "+faststart", args.out], check=True)
    os.remove(silent)
    storyboard(os.path.join(OUT, "storyboard.png"))
    mx, mean = loop_check()
    print(f"done in {time.time() - t0:.0f}s -> {args.out}")
    print(f"loop check: frame 0 vs t=60 max diff {mx}, mean {mean:.4f}")


if __name__ == "__main__":
    main()
