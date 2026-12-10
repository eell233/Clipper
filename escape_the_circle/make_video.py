#!/usr/bin/env python3
"""Escape the Circle: a 60 s seamless-loop lo-fi pixel-art video.

Usage:  python3 make_video.py            (writes into ./out/)
Needs:  numpy, Pillow, ffmpeg/ffprobe on PATH. No external assets.
"""
import os
import subprocess
import sys
import time
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from sim import simulate, N_FRAMES, FPS   # noqa: E402
import render                              # noqa: E402
import audio                               # noqa: E402

OUT = os.path.join(HERE, "out")
MP4 = os.path.join(OUT, "escape_the_circle.mp4")
WAV = os.path.join(OUT, "audio.wav")
STILLS = {"still_1_start.png": 45, "still_2_crowded.png": 1485, "still_3_explosion.png": 1571}

FRAMES, SPLITS = simulate()
SPLITS_BY_FRAME = {}
for _i, (_f, _x, _y) in enumerate(SPLITS):
    SPLITS_BY_FRAME.setdefault(_f, []).append((_x, _y, _i))


def frame(f):
    return render.post(render.render_internal(f, FRAMES, SPLITS_BY_FRAME), f)


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(audio.SR)
        w.writeframes(pcm.tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    print(f"simulation: {len(SPLITS)} splits, peak {max(len(p) for p, _, _ in FRAMES)} balls")

    mix = audio.build_audio(SPLITS, FPS)
    write_wav(WAV, mix)
    print(f"audio done ({time.time() - t0:.0f}s)")

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{render.OW}x{render.OH}", "-r", str(FPS), "-i", "-",
           "-i", WAV,
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-g", "60",
           "-c:a", "aac", "-b:a", "192k", "-ar", str(audio.SR),
           "-t", "60", "-movflags", "+faststart", MP4]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for f, img in enumerate(pool.imap(frame, range(N_FRAMES), chunksize=8)):
            enc.stdin.write(img.tobytes())
            if f % 300 == 0:
                print(f"  frame {f}/{N_FRAMES}  ({time.time() - t0:.0f}s)")
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ffmpeg failed")
    for name, f in STILLS.items():
        Image.fromarray(frame(f)).save(os.path.join(OUT, name))
    print(f"wrote {MP4} ({os.path.getsize(MP4) / 1e6:.1f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
