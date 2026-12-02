"""Verify the final MP4 and extract frames that show the word-highlight captions."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timing import WORDS
from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MP4 = os.path.join(ROOT, "fly_brain_connectome.mp4")
OUT = os.path.join(ROOT, "caption_frames"); os.makedirs(OUT, exist_ok=True)

pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", MP4]))
for s in pr["streams"]:
    keys = ["codec_type", "codec_name", "profile", "width", "height", "pix_fmt", "r_frame_rate", "sample_rate", "channels", "bit_rate"]
    print({k: s.get(k) for k in keys if k in s})
f = pr["format"]
print("duration", f["duration"], "s  total bitrate", round(int(f["bit_rate"]) / 1e6, 2), "Mbps  size", round(int(f["size"]) / 1e6, 1), "MB")

# frames mid-way through specific spoken words -> that word should be the highlighted one
picks = [("hook", "EVERY"), ("scale", "139,255"), ("slicing", "7,000+"), ("connectome", "54.5"),
         ("compare", "140,000"), ("outro", "CT1"), ("outro", "mind-blowing")]
shots = []
for scene, word in picks:
    w = next(w for w in WORDS if w["scene"] == scene and w["text"].startswith(word))
    t = w["start"] + min(0.18, (w["end"] - w["start"]) / 2)
    dst = os.path.join(OUT, f"{t:05.2f}s_{word.strip('+.,').replace(',', '')}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", MP4, "-frames:v", "1", dst], check=True)
    shots.append((dst, t, w["text"]))
    print(f"t={t:6.2f}s  word being spoken: {w['text']!r} -> {os.path.basename(dst)}")

# contact sheet with safe-zone guides (top 10% / bottom 20%)
cw, ch = 360, 640
sheet = Image.new("RGB", (cw * len(shots), ch + 40), (20, 20, 20))
for i, (p, t, txt) in enumerate(shots):
    im = Image.open(p).resize((cw, ch))
    d = ImageDraw.Draw(im)
    d.line([(0, ch * 0.10), (cw, ch * 0.10)], fill=(255, 60, 60), width=2)
    d.line([(0, ch * 0.80), (cw, ch * 0.80)], fill=(255, 60, 60), width=2)
    sheet.paste(im, (i * cw, 0))
    ImageDraw.Draw(sheet).text((i * cw + 8, ch + 10), f"{t:.2f}s spoken: {txt}", fill=(255, 255, 255))
sheet.save(os.path.join(OUT, "contact_sheet_safezones.png"))
print("sheet saved")
