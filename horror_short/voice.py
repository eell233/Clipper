"""Narration: Kokoro (local neural TTS, ONNX) phrase-by-phrase, then word timings via faster-whisper.
Produces build/voice.wav (48 kHz mono, filtered) and build/timeline.json."""
import json, os, sys, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(HERE, "build"); os.makedirs(B, exist_ok=True)
MODELS = os.environ.get("KOKORO_DIR", "/home/user/models/kokoro")
VOICE = os.environ.get("VOICE", "am_michael")
SPEED = float(os.environ.get("SPEED", "1.07"))
SR = 48000

# (caption text, tts text or None, kind, pause after in s, tag)
SEGS = [
 ("Your phone rings at 3:07 AM…", "Your phone rings at three oh seven, A.M...", "n", .42, "hook"),
 ("and the caller ID…", None, "n", .36, ""),
 ("is your own number.", None, "n", .55, ""),
 ("You live alone.", None, "n", .28, "scene"),
 ("The apartment's dark.", None, "n", .28, ""),
 ("Rain is hitting the window.", None, "n", .34, ""),
 ("And it just…", None, "n", .30, "keeps"),
 ("keeps…", None, "n", .30, ""),
 ("ringing.", None, "n", .42, ""),
 ("So what do you do?", None, "n", .22, "question"),
 ("Do you answer it?", None, "n", 2.55, "choice"),
 ("You answer.", None, "n", .40, "answer"),
 ("Silence.", None, "n", .55, ""),
 ("Then…", None, "n", .28, ""),
 ("your voice.", None, "n", .18, ""),
 ("Out of breath.", None, "n", .34, ""),
 ("\"Don't open the door.", "Don't open the door.", "p", .26, "phone"),
 ("Whatever you hear…", None, "p", .26, ""),
 ("do NOT open it.\"", "do. not. open it.", "p", .32, ""),
 ("The line goes dead.", None, "n", .95, "dead"),
 ("Then…", None, "n", .26, "knockintro"),
 ("three knocks.", None, "n", .18, ""),
 ("Slow.", None, "n", 2.45, "knocks"),
 ("And from the hallway, someone says your name…", None, "n", .30, "hallway"),
 ("in your voice.", None, "n", .40, ""),
 ("\"It's me.", "It's me.", "d", .22, "door"),
 ("Please.", None, "d", .24, ""),
 ("Let me in.", None, "d", .22, ""),
 ("I can explain.\"", "I can explain.", "d", .50, ""),
 ("You don't move.", None, "n", .26, "frozen"),
 ("You don't breathe.", None, "n", .34, ""),
 ("The knocking stops.", None, "n", .55, ""),
 ("Your phone buzzes.", None, "n", .28, "text"),
 ("One new text.", None, "n", .26, ""),
 ("From you.", None, "n", .40, ""),
 ("\"Good. Now you know what to say.\"", "Good. Now you know what to say.", "n", .50, "textread"),
 ("You look at the clock.", None, "n", .26, "clock"),
 ("It's 3:06.", "It's three oh six.", "n", .55, "clock306"),
 ("And your thumb…", None, "n", .30, "thumb"),
 ("is already dialing your own number…", None, "n", .30, "end"),
]

def bp(x, lo, hi, order=4):
    return sosfilt(butter(order, [lo, hi], btype="band", fs=SR, output="sos"), x)

def lp(x, f, order=4):
    return sosfilt(butter(order, f, btype="low", fs=SR, output="sos"), x)

def trim(a, thr=0.012):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0: return a
    s = max(0, idx[0] - int(0.02 * SR)); e = min(len(a), idx[-1] + int(0.06 * SR))
    return a[s:e]

def phone_fx(x):
    y = bp(x, 300, 3400, 4)
    y = np.tanh(y * 3.2) / np.tanh(3.2)           # light distortion
    y = bp(y, 300, 3400, 2)
    rng = np.random.default_rng(1); y += rng.normal(0, 0.004, len(y))  # line hiss
    return y

def door_fx(x):
    y = lp(x, 800, 4)
    rng = np.random.default_rng(2); n = int(0.45 * SR)
    ir = rng.normal(0, 1, n) * np.exp(-np.linspace(0, 7, n)); ir = lp(ir, 1500); ir /= np.abs(ir).sum() ** .5 * 6
    ir[0] = 1.0
    y = fftconvolve(y, ir)[: len(y) + n // 2]
    return y

def main():
    k = Kokoro(os.path.join(MODELS, "model.onnx"), os.path.join(MODELS, "voices.npz"))
    dry, wet, segs = [], [], []
    t = 0.0
    for cap, tts, kind, pause, tag in SEGS:
        a, sr, _ = k.create_timed(tts or cap.replace("…", "...").replace('"', ""), voice=VOICE, speed=SPEED * (0.97 if kind == "d" else 1.0))
        a = resample_poly(a, 2, 1).astype(np.float64)  # 24k -> 48k
        a = trim(a)
        w = phone_fx(a) if kind == "p" else door_fx(a) if kind == "d" else a
        if kind == "d": a = np.concatenate([a, np.zeros(len(w) - len(a))])
        d = len(w) / SR
        segs.append(dict(text=cap, kind=kind, tag=tag, start=round(t, 3), end=round(t + d, 3)))
        gap = np.zeros(int(pause * SR))
        dry += [a, gap]; wet += [w, gap]
        t += d + pause
    dry = np.concatenate(dry); wet = np.concatenate(wet)
    sf.write(os.path.join(B, "voice_dry.wav"), dry.astype(np.float32), SR)
    sf.write(os.path.join(B, "voice_wet_raw.wav"), wet.astype(np.float32), SR)
    print("voice length", len(dry) / SR)
    json.dump(dict(segs=segs, length=len(dry) / SR), open(os.path.join(B, "segs.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
