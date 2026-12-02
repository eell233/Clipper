"""Narration: Kokoro (local neural TTS, ONNX) phrase-by-phrase, then word timings via faster-whisper.
Produces build/voice.wav (48 kHz mono, filtered) and build/timeline.json."""
import json, os, sys, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(HERE, "build"); os.makedirs(B, exist_ok=True)
MODELS = os.environ.get("KOKORO_DIR", "/home/user/models/kokoro")
VOICE = os.environ.get("VOICE", "am_michael:0.65,am_fenrir:0.35")
SPEED = float(os.environ.get("SPEED", "0.86"))
SR = 48000

# Whole breath-group lines (synthesized in one pass so intonation flows across the phrase).
# (caption text, tts text or None, kind, pause after in s, tag, speed factor)
SEGS = [
 ("Your phone rings at 3:07 AM… and the caller ID… is your own number.",
  "Your phone rings at three oh seven A.M... and the caller I.D.... is your own number.", "n", .6, "hook", 1.0),
 ("You live alone. The apartment's dark. Rain is hitting the window.", None, "n", .5, "scene", 1.0),
 ("And it just… keeps… ringing.", "And it just... keeps... ringing.", "n", .55, "keeps", 0.92),
 ("So what do you do? Do you answer it?", None, "n", 2.55, "choice", 1.02),
 ("You answer.", None, "n", .5, "answer", 0.98),
 ("Silence.", None, "n", .75, "silence", 0.9),
 ("Then… your voice. Out of breath.", "Then... your voice. Out of breath.", "n", .36, "voice", 0.97),
 ("\"Don't open the door. Whatever you hear… do NOT open it.\"",
  "Don't open the door! Whatever you hear... do not. open it.", "p", .35, "phone", 1.06),
 ("The line goes dead.", None, "n", .95, "dead", 0.96),
 ("Then… three knocks.", "Then... three knocks.", "n", .14, "knockintro", 0.96),
 ("Slow.", None, "n", 2.45, "knocks", 0.85),
 ("And from the hallway, someone says your name… in your voice.",
  "And from the hallway, someone says your name... in your voice.", "n", .5, "hallway", 1.0),
 ("\"It's me. Please. Let me in. I can explain.\"", "It's me. Please... Let me in. I can explain.", "d", .45, "door", 0.97),
 ("You don't move. You don't breathe. The knocking stops.", None, "n", .65, "frozen", 0.95),
 ("Your phone buzzes. One new text. From you.", None, "n", .5, "text", 1.0),
 ("\"Good. Now you know what to say.\"", "Good. Now you know what to say.", "n", .48, "textread", 0.9),
 ("You look at the clock.", None, "n", .24, "clock", 1.0),
 ("It's 3:06.", "It's three oh six.", "n", .5, "clock306", 0.95),
 ("And your thumb… is already dialing your own number…",
  "And your thumb... is already dialing your own number...", "n", .32, "thumb", 0.95),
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

def blended_voice():
    """Blend two male style vectors for a warmer, less 'preset' timbre."""
    v = np.load(os.path.join(MODELS, "voices.npz"))
    mix = {k: float(w) for k, w in (p.split(":") for p in VOICE.split(","))}
    return sum(v[k] * w for k, w in mix.items()) / sum(mix.values())

def main():
    k = Kokoro(os.path.join(MODELS, "model.onnx"), os.path.join(MODELS, "voices.npz"))
    dry, wet, segs = [], [], []
    t = 0.0
    vox = blended_voice()
    for cap, tts, kind, pause, tag, sp in SEGS:
        a, sr, _ = k.create_timed(tts or cap.replace("…", "...").replace('"', ""), voice=vox, speed=SPEED * sp)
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
