#!/usr/bin/env python3
"""Checks a finished video. usage: qa.py <video_dir>   exit 0 = pass, 1 = fail
Also writes build/sheet.jpg (frames across the whole video) for a visual check, which is still required."""
import difflib, hashlib, json, os, re, subprocess, sys
import numpy as np
d = sys.argv[1].rstrip("/"); b = f"{d}/build"; f = f"{b}/final.mp4"; bad = []; info = {}
run = lambda *a: subprocess.run(a, capture_output=True, text=True)
def need(ok, msg):
    if not ok: bad.append(msg)

p = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f).stdout or "{}")
if not p.get("streams"): sys.exit("FAIL: no readable final.mp4")
v = next((s for s in p["streams"] if s["codec_type"] == "video"), {}); a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
dur = float(p["format"]["duration"]); tl = json.load(open(f"{b}/timeline.json"))
info.update(size=f"{v.get('width')}x{v.get('height')}", seconds=round(dur, 1), mb=round(int(p["format"]["size"]) / 1e6, 1))
need((v.get("width"), v.get("height")) == (1080, 1920), "not 1080x1920"); need(v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", "wrong codec")
need(14 <= dur <= 46, f"length {dur:.1f}s is outside 15-45s"); need(abs(dur - tl["duration"]) < .3, "picture and sound lengths differ"); need(tl["lines"][0]["end"] < 6 and tl["lines"][0]["start"] < .5, "hook starts late")
need(a is not None, "no audio track")

e = run("ffmpeg", "-hide_banner", "-i", f, "-vf", "blackdetect=d=0.4:pix_th=0.05,freezedetect=n=-60dB:d=1.5", "-af", "ebur128=peak=true,silencedetect=n=-45dB:d=1.2", "-f", "null", "-").stderr
l = re.findall(r"I:\s+(-?[\d.]+) LUFS", e); k = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", e)
info["loudness"], info["peak"] = float(l[-1]) if l else None, float(k[-1]) if k else None
need(l and -17 < float(l[-1]) < -11.5, "loudness off"); need(k and float(k[-1]) < -.3, "audio clipping"); need("black_start" not in e, "black section"); need("freeze_start" not in e, "frozen section"); need("silence_start" not in e, "silent gap")

try:                                    # listen to the finished file and compare with the script
    import sherpa_onnx
    m = os.environ.get("WHISPER_DIR", "/opt/whisper") + "/base.en-"
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=m + "encoder.int8.onnx", decoder=m + "decoder.int8.onnx", tokens=m + "tokens.txt", num_threads=4)
    raw = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    parts, s0, L = [], 0.0, tl["lines"]          # Whisper hears at most 30 s at a time, so cut between lines
    for i, x in enumerate(L):
        nxt = L[i + 1] if i + 1 < len(L) else None
        if nxt is None or nxt["end"] - s0 > 24:
            e0 = dur if nxt is None else (x["end"] + nxt["start"]) / 2; st = rec.create_stream(); st.accept_waveform(16000, raw[int(s0 * 16000):int(e0 * 16000)]); rec.decode_stream(st); parts.append(st.result.text.strip()); s0 = e0
    heard = " ".join(parts); n = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower().replace("-", " ")).split()
    want = " ".join(x["text"] for x in tl["lines"]); sm = difflib.SequenceMatcher(None, n(want), n(heard), autojunk=False); info["speech_match"] = round(sm.ratio(), 3)
    info["differences"] = [(" ".join(n(want)[i:j]), " ".join(n(heard)[x:y])) for t, i, j, x, y in sm.get_opcodes() if t != "equal"]
    need(sm.ratio() > .9, "voice does not match the script")
except ImportError: bad.append("speech check not installed")
cap = [w["w"] for x in tl["lines"] for w in x["words"]]; need(" ".join(cap) == " ".join(x["text"] for x in tl["lines"]), "captions differ from script")

# sound effects: enough of them, all audible, none over the narrator; then earshot listens to the finished file
fx = json.load(open(f"{b}/sounds.json")) if os.path.exists(f"{b}/sounds.json") else []; hits = [x for x in fx if not x.get("bed")]
info["sound_effects"] = len(hits); need(len(hits) >= 5 and len({x["sound"] for x in hits}) >= 4, "needs at least 5 sound effects of 4 different kinds")
for x in fx: need(not x["problem"], f"sound '{x['sound']}' at {x['at']}s: {x['problem']}")
try:
    r = subprocess.run(["earshot", "timeline", f], capture_output=True, text=True, timeout=400)
    if r.returncode or "SECTIONS" not in r.stdout: raise OSError(r.stderr[-200:])
    open(f"{b}/sound.txt", "w").write(r.stdout); info["listened"] = True; info["cuts_without_sound"] = re.findall(r"^\s*(\d+:[\d.]+)\s+CUT\s+no onset within", r.stdout, re.M)
except (OSError, subprocess.TimeoutExpired) as x: info["listened"] = f"no: {str(x)[:200]}"

run("ffmpeg", "-v", "error", "-y", "-i", f, "-vf", f"fps={20/dur:.4f},scale=300:-1,tile=10x2:padding=5", "-frames:v", "1", f"{b}/sheet.jpg")
json.dump({"pass": not bad, "sha256": hashlib.sha256(open(f, "rb").read()).hexdigest(), "problems": bad, **info}, open(f"{b}/qa.json", "w"), indent=1); print(d, "PASS" if not bad else "FAIL", bad, info); sys.exit(bool(bad))
