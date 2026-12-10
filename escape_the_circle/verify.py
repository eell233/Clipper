#!/usr/bin/env python3
"""Checks the finished video: duration, size, codecs, visual loop seam and audio loop seam."""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MP4 = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "escape_the_circle.mp4")
W, H, SR = 1080, 1920, 48000
ok = True


def check(cond, msg):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + msg)


probe = json.loads(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-count_frames", "-of", "json", MP4]))
v = next(s for s in probe["streams"] if s["codec_type"] == "video")
a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
dur = float(probe["format"]["duration"])
check(abs(dur - 60.0) < 0.05, f"container duration {dur:.3f} s")
check(abs(float(v["duration"]) - 60.0) < 0.001, f"video duration {float(v['duration']):.3f} s")
check(abs(float(a["duration"]) - 60.0) < 0.05, f"audio duration {float(a['duration']):.3f} s")
check(v["width"] == W and v["height"] == H, f"resolution {v['width']}x{v['height']}")
check(v["r_frame_rate"] == "30/1" and int(v["nb_read_frames"]) == 1800,
      f"frame rate {v['r_frame_rate']}, {v['nb_read_frames']} frames")
check(v["codec_name"] == "h264" and a["codec_name"] == "aac", f"codecs {v['codec_name']} + {a['codec_name']}")


def frames(select):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", MP4, "-vf", f"select='{select}'",
                                   "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32)


fr = frames("lt(n,2)+gte(n,1798)")          # frames 0, 1, 1798, 1799
f0, f1, f1798, f1799 = fr
seam = np.abs(f1799 - f0).mean()
inner = np.abs(f1 - f0).mean()
inner2 = np.abs(f1799 - f1798).mean()
print(f"     mean |diff|: 1799->0 (seam) {seam:.2f}   0->1 {inner:.2f}   1798->1799 {inner2:.2f}")
check(seam < 1.5 * max(inner, inner2) + 0.5, "first and last frames match closely (seam diff ~ ordinary frame step)")
big = (np.abs(f1799 - f0).max(-1) > 40).mean() * 100
check(big < 0.1, f"pixels changing strongly across the seam: {big:.3f}%")

pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", MP4, "-f", "s16le", "-ac", "2", "-ar", str(SR), "-"])
x = np.frombuffer(pcm, "<i2").reshape(-1, 2).astype(np.float32) / 32768
print(f"     decoded audio: {len(x)} samples ({len(x) / SR:.4f} s), peak {np.abs(x).max():.3f}")
check(np.abs(x).max() < 0.999, "audio does not clip")
n = min(len(x), 60 * SR)
x = x[:n]
step = np.abs(x[0] - x[-1]).max()
d = np.abs(np.diff(x, axis=0)).max(1)
# the loop point is a downbeat (kick), so compare with the same spot in every other bar
bar = 3 * SR
others = [d[k * bar - 1] for k in range(1, 20)]
print(f"     wrap step {step:.4f}; same spot in other bars: median {np.median(others):.4f} max {max(others):.4f}; "
      f"99.99th pct step overall {np.percentile(d, 99.99):.4f}")
check(step <= max(others) * 1.25 + 0.005, "no click at the audio loop point")
# a click is a spike in the 2nd difference; measure it across the wrap (circularly)
xc = np.concatenate([x[-2:], x[:2]])
seam_d2 = np.abs(np.diff(xc, 2, axis=0)).max()
d2 = np.abs(np.diff(x, 2, axis=0)).max(1)
p999 = np.percentile(d2, 99.9)
print(f"     2nd-difference across the wrap {seam_d2:.4f}; 99.9th pct inside the file {p999:.4f}")
check(seam_d2 <= p999 + 1e-4, "audio wrap is as smooth as ordinary audio (no click)")
print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
