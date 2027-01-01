#!/usr/bin/env python3
"""Voiceover + original music + sound effects for one video.

usage: audio.py <video_dir>     reads video.json, writes build/timeline.json and build/audio.wav

The voice is a Google Gemini stock voice ("voice": "gemini:Sadaltager") or Kokoro ("voice": "bm_george", also the free
backup when Gemini is unavailable); neither is a clone of a real person. The music is synthesised with numpy, and effects are synthesised here or come from lib/sounds.py (free to use, CC0).
"""
import base64, hashlib, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve
import clubbeat, sounds

SR = 48000
KOKORO = os.environ.get("KOKORO_DIR", "/opt/kokoro")


# ---------- voice ----------
def norm(w):
    return re.sub(r"[^a-z']", "", w.lower())


# rough letter-to-sound rules: only used to time captions for names the dictionary does not know
G2P = [("tch", "CH"), ("sch", "SH"), ("ch", "CH"), ("sh", "SH"), ("th", "TH"), ("ph", "F"), ("ck", "K"), ("ng", "NG"), ("qu", "K W"), ("ee", "IY"), ("ea", "IY"), ("oo", "UW"), ("ou", "AW"), ("ai", "EY"), ("ay", "EY"), ("ei", "EY"),
       ("a", "AA"), ("b", "B"), ("c", "K"), ("d", "D"), ("e", "EH"), ("f", "F"), ("g", "G"), ("h", "HH"), ("i", "IH"), ("j", "JH"), ("k", "K"), ("l", "L"), ("m", "M"), ("n", "N"), ("o", "OW"), ("p", "P"), ("q", "K"), ("r", "R"), ("s", "S"), ("t", "T"), ("u", "UW"), ("v", "V"), ("w", "W"), ("x", "K S"), ("y", "IY"), ("z", "Z")]


def rough_phones(w):
    out, i = [], 0
    while i < len(w):
        g = next((g for g in G2P if w.startswith(g[0], i)), None)
        if g and (not out or out[-1] != g[1]): out.append(g[1])
        i += len(g[0]) if g else 1
    return " ".join(out)


class Aligner:
    def __init__(self):
        from pocketsphinx import Decoder
        self.d = Decoder(samprate=16000, loglevel="FATAL", lm=None)

    def align(self, audio16, words):
        """[(start, end)] per word, or None when a word is unknown or alignment fails."""
        parts = [[norm(p) for p in w.split("-") if norm(p)] for w in words]
        ws = [p for g in parts for p in g] if all(parts) else [""]
        if any(not w for w in ws): return None
        for w in ws:
            if self.d.lookup_word(w) is None: self.d.add_word(w, rough_phones(w), True)
        try:
            self.d.set_align_text(" ".join(ws))
            self.d.start_utt(); self.d.process_raw(audio16.tobytes(), full_utt=True); self.d.end_utt()
            seg = [s for s in self.d.seg() if not s.word.startswith(("<", "[", "("))]
        except Exception:
            return None
        if len(seg) != len(ws):
            return None
        out, i = [], 0
        for g in parts:
            out.append((seg[i].start_frame / 100, (seg[i + len(g) - 1].end_frame + 1) / 100)); i += len(g)
        return out


def proportional(words, dur):
    weight = [len(norm(w)) + 1.5 + (3 if w[-1] in ",.?!:;" else 0) for w in words]
    total, t, out = sum(weight), 0.0, []
    for w in weight:
        d = dur * w / total
        out.append((t, t + d)); t += d
    return out


def phonemes(k, text): return k._prepare(text, "am_michael", 1.0, "en-us", False, .25, .1)[1]


GEMINI = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
DIRECTION = "warm, curious, confident documentary storyteller, lively pace"      # sent as a style note, never as words to say
BACKUP = "bm_george"


class NoGemini(Exception): pass


def gemini(v, d):
    """One recording of the whole script (one request, to respect the free quota), kept in build/voice and reused while the
    words stay the same. The key is added to the request by the cloud environment; it is never read or stored here."""
    text = "\n\n".join(ln.get("say", ln["text"]) for ln in v["lines"]); style = v.get("direction", DIRECTION); name = v["voice"].split(":", 1)[1]
    os.makedirs(f"{d}/build/voice", exist_ok=True); f = f"{d}/build/voice/{hashlib.sha256((name + style + text + str(v.get('take', 0))).encode()).hexdigest()[:16]}.wav"
    body = lambda m: json.dumps({"model": m, "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                                 "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": name}]}}).encode()
    why = ""
    for m in () if os.path.exists(f) else MODELS:
        for attempt in (1, 2):
            try:
                with urllib.request.urlopen(urllib.request.Request(GEMINI, body(m), {"Content-Type": "application/json"}), timeout=180) as r: p = json.load(r)
                p = next(c for st in p["steps"] for c in st.get("content") or [] if c.get("type") == "audio")
                raw = base64.b64decode(p["data"])
                if raw[:4] != b"RIFF": w = io.BytesIO(); wavfile.write(w, 24000, np.frombuffer(raw, "<i2")); raw = w.getvalue()
                open(f + ".part", "wb").write(raw); os.replace(f + ".part", f); print(f"voice: {name} from {m}"); break
            except urllib.error.HTTPError as e:
                why = f"{m} answered {e.code}: {e.read()[:300].decode(errors='replace')}"
                if e.code < 500: break                       # a used-up quota or refusal will not change in seconds
            except (OSError, ValueError, LookupError, TypeError, StopIteration) as e: why = f"{m}: {e!r}"
            if attempt == 1: time.sleep(8)
        if os.path.exists(f): break
        print("  " + why)
    if not os.path.exists(f): raise NoGemini(why)
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    a = np.frombuffer(p.stdout, np.float32).astype(float); return a * .9 / (np.abs(a).max() + 1e-9)


def split_lines(a, v):
    """Cut the recording into the script's lines: cut at every pause, hear each piece with Whisper, and give each line the pieces that say it."""
    import difflib, sherpa_onnx
    m = os.environ.get("WHISPER_DIR", "/opt/whisper") + "/base.en-"
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=m + "encoder.int8.onnx", decoder=m + "decoder.int8.onnx", tokens=m + "tokens.txt", num_threads=4)
    want = [[x for x in (norm(w) for w in ln.get("say", ln["text"]).replace("-", " ").split()) if x] for ln in v["lines"]]
    lvl = uniform_filter1d(np.abs(a), int(.03 * SR)); loud = np.flatnonzero(lvl > .008)
    for gap in (.28, .18, .11):                             # shorter pauses only if the longer ones do not explain the script
        br = np.flatnonzero(np.diff(loud) > gap * SR); segs = list(zip(np.r_[loud[0], loud[br + 1]], np.r_[loud[br], loud[-1]] + 1)); n, L = len(segs), len(want)
        if n < L: continue
        heard = []
        for x, y in segs:
            st = rec.create_stream(); st.accept_waveform(16000, np.r_[np.zeros(4800), resample_poly(a[x:y], 1, 3), np.zeros(4800)].astype(np.float32)); rec.decode_stream(st)
            heard.append([q for q in (norm(w) for w in st.result.text.replace("-", " ").split()) if q])
        best = {(0, k): (-k * .5, []) for k in range(n)}     # (lines done, pieces used) -> score and cuts; anything said before line one is left out
        for i in range(L):
            for j in range(i + 1, n + 1):
                o = [(best[i, k][0] + len(want[i]) * difflib.SequenceMatcher(None, " ".join(want[i]), " ".join(sum(heard[k:j], [])), autojunk=False).ratio(), best[i, k][1] + [(k, j)]) for k in range(i, j) if (i, k) in best]
                if o: best[i + 1, j] = max(o)
        score, cuts = best[L, n]; score /= sum(map(len, want))
        if score > .85: break
    else: raise NoGemini("the recording could not be matched to the script")
    out = []
    for k, j in cuts:
        x, y = max(0, segs[k][0] - int(.03 * SR)), min(len(a), segs[j - 1][1] + int(.05 * SR)); z = a[x:y].copy(); q = int(.008 * SR); z[:q] *= np.linspace(0, 1, q); z[-q:] *= np.linspace(1, 0, q); out.append(z)
    for z, ln in zip(out, v["lines"]):
        if len(z) / SR > 1.5 + len(ln.get("say", ln["text"])) / 8: raise NoGemini(f"extra words were spoken around \"{ln['text']}\"")
    print(f"voice: {len(out)} lines found, match {score:.2f}"); return out


def tempo(a, k):
    if abs(k - 1) < .005: return a
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", f"atempo={k}", "-f", "f32le", "-"], input=a.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).astype(float)


def make_voice(v, d):
    if not v["voice"].startswith("gemini:"): return speak(v)
    try: parts = [tempo(x, v.get("speed", 1.0)) for x in split_lines(gemini(v, d), v)]
    except NoGemini as e:
        print(f"BACKUP VOICE: Gemini could not be used ({e}); narrating with {BACKUP}. Tell the owner.")
        return speak({**v, "voice": BACKUP, "speed": v.get("backup_speed", 1.05)})
    return speak(v, parts)


def speak(v, parts=None):
    if not parts:
        from kokoro_onnx import Kokoro
        k = Kokoro(f"{KOKORO}/kokoro-v1.0.onnx", f"{KOKORO}/voices-v1.0.bin")
    al = Aligner()
    t, chunks, lines, exact = v.get("lead", 0.12), [], [], 0
    for n, ln in enumerate(v["lines"]):
        text, ph = ln.get("say", ln["text"]), {}
        fix = {} if parts else {w: p for w, p in v.get("pron", {}).items() if w in text}      # "pron": {"Diomede": "dˈaɪəmiːd"}
        if fix:
            text = phonemes(k, text)
            for w, p in fix.items():
                bad = phonemes(k, w).strip()
                if bad not in text: raise SystemExit(f"cannot fix the pronunciation of {w}: {bad} not in {text}")
                text = text.replace(bad, p)
            ph = {"is_phonemes": True}
        if parts: a = parts[n]
        else:
            a, sr = k.create(text, **ph, voice=ln.get("voice", v["voice"]),
                             speed=ln.get("speed", v.get("speed", 1.0)))
            a = resample_poly(a, SR // sr, 1)
        dur = len(a) / SR
        shown, said = ln["text"].split(), ln.get("say", ln["text"]).split()
        a16 = (np.clip(resample_poly(a, 1, 3), -1, 1) * 32767).astype(np.int16)
        pos = al.align(a16, said) if len(shown) == len(said) else None
        exact += pos is not None
        pos = pos or proportional(shown, dur)
        lines.append({"text": ln["text"], "start": round(t, 3), "end": round(t + dur, 3),
                      "words": [{"w": w, "s": round(t + s, 3), "e": round(t + e, 3)} for w, (s, e) in zip(shown, pos)]})
        chunks.append((t, a)); t += dur + ln.get("gap", 0.18)
    total = t + v.get("tail", 0.5)
    out = np.zeros(int(total * SR))
    for s, a in chunks:
        i = int(s * SR); out[i:i + len(a)] += a[:len(out) - i]
    return out, {"duration": round(total, 3), "lines": lines, "aligned_lines": exact, **({"gemini": True} if parts else {})}


# ---------- synth ----------
def tt(d): return np.arange(int(d * SR)) / SR
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def lp(x, f): return sosfilt(butter(2, min(f, SR * .45), fs=SR, output="sos"), x)
def hp(x, f): return sosfilt(butter(2, f, "highpass", fs=SR, output="sos"), x)


def pluck(m, d=.9, bright=5):
    t = tt(d); f = hz(m)
    return sum(np.sin(2 * np.pi * f * n * t) * np.exp(-t * (4 + bright * n * .7)) / n ** 1.3 for n in range(1, 7)) * .5


def bell(m, d=1.8):
    t = tt(d); f = hz(m)
    return (np.sin(2 * np.pi * f * t + 1.6 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 5)) * np.exp(-t * 2.6)) * .5


def pad(ms, d):
    t = tt(d); env = np.clip(t / (d * .3), 0, 1) * np.clip((d - t) / (d * .3), 0, 1); x = 0
    for m in ms:
        for det in (-.06, .05):
            f = hz(m + det); x = x + sum(np.sin(2 * np.pi * f * n * t) / n ** 1.8 for n in (1, 2, 3, 4))
    return lp(x * env, 1400) / (len(ms) * 2)


def bass(m, d=.5):
    t = tt(d); f = hz(m)
    return np.tanh(1.6 * np.sin(2 * np.pi * f * t)) * np.exp(-t * 4) * .8


def kick():
    t = tt(.28); return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t * 32)))) * np.exp(-t * 13)


def shaker(r, d=.07): t = tt(d); return hp(r.standard_normal(len(t)), 6500) * np.exp(-t * 55) * .35


MOODS = {
    "curious":    dict(bpm=104, prog=[[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], root=57),
    "mechanical": dict(bpm=116, prog=[[0, 3, 7], [0, 3, 8], [-2, 2, 7], [-4, 0, 3]], root=52),
    "space":      dict(bpm=84,  prog=[[0, 4, 7], [-3, 0, 4], [5, 9, 12], [-5, -1, 2]], root=60),
    "sunny":      dict(bpm=112, prog=[[0, 4, 7], [5, 9, 12], [-3, 0, 4], [7, 11, 14]], root=55),
    "mystery":    dict(bpm=92,  prog=[[0, 3, 7], [1, 5, 8], [-2, 2, 5], [0, 3, 7]], root=50),
}


# ---------- epic score: strings, brass, choir and big drums that build through the video ----------
def saw(f, d, n=14, det=(0,)):
    t = tt(d); x = 0
    for c in det:
        g = f * 2 ** (c / 1200); x = x + sum(np.sin(2 * np.pi * g * k * t + k * c) / k for k in range(1, n + 1) if g * k < 16000)
    return x / len(det)


def spicc(m, d=.2): t = tt(d); return lp(saw(hz(m), d, 10, (-9, 0, 8)), 3200) * np.exp(-t * 15) * np.clip(t / .006, 0, 1) * .6
def brass(m, d, g=1.):
    t = tt(d); x = saw(hz(m), d, 12, (-6, 5)); e = np.clip(t / .09, 0, 1) * np.clip((d - t) / .25, 0, 1) * (.75 + .25 * np.clip(t / d, 0, 1))
    return (lp(x, 700) * .6 + lp(x, 2100) * .5 * np.clip(t / .3, 0, 1)) * e * .45 * g
def choir(ms, d):
    t = tt(d); e = np.clip(t / .6, 0, 1) * np.clip((d - t) / .7, 0, 1); v = 1 + .004 * np.sin(2 * np.pi * 5.1 * t); x = 0
    for m in ms:
        y = saw(hz(m), d, 16, (-11, -3, 6, 12)); x = x + lp(hp(y, 500), 1150) + .35 * lp(hp(y, 2300), 3000) + .4 * lp(y, 400)
    return x * e * v / len(ms) * .7
def taiko(r, big=True):
    d = .9 if big else .35; t = tt(d); f = 58 if big else 105
    return np.sin(2 * np.pi * (f * t + 2.6 * (1 - np.exp(-t * 26)))) * np.exp(-t * (5 if big else 13)) + .4 * lp(r.standard_normal(len(t)), 1300) * np.exp(-t * 34)
def swell(r, d): t = tt(d); return hp(r.standard_normal(len(t)), 4200) * (t / d) ** 3 * .32
def crash(r): t = tt(2.6); return lp(hp(r.standard_normal(len(t)), 3600), 11000) * np.exp(-t * 2.6) * .24


def make_epic(cfg, total):
    r = np.random.default_rng(cfg.get("seed", 1)); bpm = cfg.get("bpm", 104); beat = 60 / bpm; root = 50 + cfg.get("transpose", 0)
    n = int((total + 3) * SR); L, R = np.zeros(n), np.zeros(n)
    def put(x, t, g=1., p=0.):
        i = int(t * SR)
        if 0 <= i < n: x = x[:n - i]; L[i:i + len(x)] += x * g * (1 - max(0, p)); R[i:i + len(x)] += x * g * (1 + min(0, p))
    prog = [[[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], [[0, 3, 7], [-2, 2, 5], [-4, 0, 3], [-5, -1, 2]], [[0, 3, 7], [5, 8, 12], [-4, 0, 3], [-5, -1, 2]]][int(r.integers(3))]
    ost = [[0, 0, 2, 0, 1, 0, 2, 1], [0, 1, 0, 2, 0, 1, 2, 1], [0, 0, 1, 0, 2, 0, 1, 2]][int(r.integers(3))]; mel = r.choice([7, 10, 12, 14, 15], 8)
    bars = int(np.ceil(total / (beat * 4))); drop = cfg.get("drop"); hit = max(1, round(drop / (beat * 4))) if drop else max(1, round(bars * .35))   # bar where everything comes in
    if drop: beat = drop / (hit * 4); bars = int(np.ceil(total / (beat * 4)))      # land exactly on the big moment
    for b in range(bars):
        t0 = b * beat * 4; ch = [root + x for x in prog[b % 4]]; full = b >= hit; soft = b < max(1, hit // 2)
        put(choir([c + 12 for c in ch], beat * 4.3), t0, .30 if full else .20); put(saw(hz(ch[0] - 12), beat * 4, 6, (-4, 4)) * np.clip(tt(beat * 4) / .1, 0, 1) * .5, t0, .20)
        for i in range(16):
            if soft and i % 2: continue
            m = ch[ost[i % 8]]; put(spicc(m), t0 + i * beat / 4, (.40 if i % 4 == 0 else .24) * (1.2 if full else .8), -.35); 
            if full: put(spicc(m + 12), t0 + i * beat / 4, .17 if i % 4 else .28, .4)
        put(taiko(r), t0, .75 if full else .5)
        if not soft:
            for q, big in ((1.5, 0), (2, 1), (3, 0), (3.5, 0)): put(taiko(r, big), t0 + q * beat, .6 if big else .42, r.uniform(-.4, .4))
        if full:
            for q in (.75, 1.75, 2.75, 3.25, 3.75): put(taiko(r, False), t0 + q * beat, .26, r.uniform(-.6, .6))
            put(brass(ch[0], beat * 3.8), t0, .42, -.2); put(brass(ch[2], beat * 3.8), t0, .30, .25)
            for h in (0, 1): put(brass(root + int(mel[(b * 2 + h) % 8]) + (0 if b % 4 else 0), beat * 1.9), t0 + h * beat * 2, .34, .1)
    th = hit * beat * 4; put(swell(r, beat * 3), th - beat * 3, 1.); put(crash(r), th, 1.); put(taiko(r), th, 1.1)
    if total > 8: put(crash(r), max(th + beat * 8, (bars - 2) * beat * 4), .7)
    ir_t = tt(2.4); ir = r.standard_normal((2, len(ir_t))) * np.exp(-ir_t * 2.6)
    out = np.stack([x + .028 * lp(fftconvolve(x, i)[:n], 5200) for x, i in zip((L, R), ir)], 1)[:int(total * SR)]
    out = np.stack([.3 * x + 1.8 * hp(x, 400) + 1.9 * hp(x, 1800) for x in out.T], 1)      # stay big on phone speakers, which cannot play deep bass
    out = np.tanh(out / (np.percentile(np.abs(out), 99.5) + 1e-9) * .8); f = int(1.2 * SR); out[-f:] *= np.linspace(1, .1, f)[:, None] ** 1.5
    return out * .9 / np.abs(out).max()


def make_music(cfg, total):
    mood = cfg.get("mood", "none")
    if mood == "none": return np.zeros((int(total * SR), 2))      # the owner's choice: no background music
    if mood == "club": return clubbeat.beat(total)
    if cfg.get("mood") == "epic": return make_epic(cfg, total)

    r = np.random.default_rng(cfg.get("seed", 1)); m = MOODS[cfg.get("mood", "curious")]
    bpm = cfg.get("bpm", m["bpm"]); beat = 60 / bpm; root = m["root"] + cfg.get("transpose", 0)
    n = int((total + 3) * SR); L = np.zeros(n); R = np.zeros(n); mood = cfg.get("mood", "curious")

    def put(x, t, g=1., p=0.):
        i = int(t * SR)
        if i >= n: return
        x = x[:n - i]; L[i:i + len(x)] += x * g * (1 - max(0, p)); R[i:i + len(x)] += x * g * (1 + min(0, p))

    motif = r.integers(0, 3, 8); rest = r.random(8) < .28; octv = r.choice([0, 12], 8, p=[.6, .4])
    for b in range(int(total / (beat * 4)) + 1):
        t0 = b * beat * 4; ch = [root + x for x in m["prog"][b % 4]]
        put(pad(ch, beat * 4.4), t0, .20 if mood != "space" else .38)
        for s in (0, 1.5, 2.5) if mood != "space" else (0,):
            put(bass(ch[0] - 24 + (12 if ch[0] - 24 < 28 else 0)), t0 + s * beat, .42)
        for i in range(8):
            if rest[i] and b % 4 != 3: continue
            note = ch[motif[i]] + octv[i] + (12 if mood in ("space", "mystery") else 0)
            v = bell(note) if mood in ("space", "mystery") else pluck(note, bright=8 if mood == "mechanical" else 5)
            put(v, t0 + i * beat / 2, .24 * (1 if i % 2 == 0 else .7), r.uniform(-.5, .5))
        if b >= 1 and mood != "space":
            for q in (0, 2): put(kick(), t0 + q * beat, .5)
            for e in range(8): put(shaker(r), t0 + e * beat / 2, .5 if e % 2 else .25, .3)
    ir_t = tt(1.4); ir = r.standard_normal((2, len(ir_t))) * np.exp(-ir_t * 4.5)
    out = np.stack([x + .035 * lp(fftconvolve(x, i)[:n], 4500) for x, i in zip((L, R), ir)], 1)[:int(total * SR)]
    out *= .9 / (np.abs(out).max() + 1e-9)
    f = int(1.0 * SR); out[-f:] *= np.linspace(1, .15, f)[:, None]
    return out


def sfx(kind, r):
    if kind == "whoosh":
        t = tt(.5); x = r.standard_normal(len(t)); e = np.sin(np.pi * t / .5) ** 2
        return (lp(x, 900) * (1 - t / .5) + hp(lp(x, 5000), 900) * (t / .5)) * e * .8
    if kind == "pop": t = tt(.12); return np.sin(2 * np.pi * (420 * t + 1400 * t * t)) * np.exp(-t * 32)
    if kind == "click": t = tt(.05); return (hp(r.standard_normal(len(t)), 2500) * np.exp(-t * 190) + .5 * np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 130))
    if kind == "thunk": t = tt(.3); return np.sin(2 * np.pi * 92 * t) * np.exp(-t * 19) + .35 * lp(r.standard_normal(len(t)), 1500) * np.exp(-t * 65)
    if kind == "ding": return bell(84, 1.5) + .5 * bell(91, 1.5)
    if kind == "boing": t = tt(.42); return np.sin(2 * np.pi * (170 * t + 260 * t * t + 2.2 * np.sin(2 * np.pi * 13 * t))) * np.exp(-t * 6)
    if kind == "rise": t = tt(1.1); return np.sin(2 * np.pi * (180 * t + 340 * t ** 2)) * (t / 1.1) ** 2 * np.clip((1.1 - t) / .1, 0, 1) * .5
    if kind == "boom": t = tt(1.6); return np.sin(2 * np.pi * (38 * t + 3.2 * (1 - np.exp(-t * 14)))) * np.exp(-t * 3) + .4 * lp(r.standard_normal(len(t)), 700) * np.exp(-t * 9)
    if kind == "wind": t = tt(2.6); return lp(hp(r.standard_normal(len(t)), 250), 900) * np.sin(np.pi * t / 2.6) * (.7 + .3 * np.sin(2 * np.pi * .9 * t)) * .7
    if kind == "horn": return brass(57, 1.3) + brass(50, 1.3)
    if kind == "stamp": t = tt(.25); return np.sin(2 * np.pi * 70 * t) * np.exp(-t * 24) + .7 * lp(r.standard_normal(len(t)), 2600) * np.exp(-t * 85)
    raise SystemExit(f"unknown sfx {kind}")


BED = 10 ** (-42 / 20)      # loudest a place sound (wind, crowd, sea) may be on average; the voice sits near -15 dB


def main(d):
    v = json.load(open(f"{d}/video.json")); b = f"{d}/build"; os.makedirs(b, exist_ok=True)
    sounds.prepare(v.get("sfx", []), d)
    voice, tl = make_voice(v, d); n = len(voice); r = np.random.default_rng(7)
    voice = hp(voice, 70); voice /= np.abs(voice).max() + 1e-9
    fx, cues = np.zeros(n), []
    for c in v.get("sfx", []):
        if "t" in c: t = c["t"]
        else: ln = tl["lines"][c["line"]]; t = ln["words"][c["word"]]["s"] if "word" in c else ln[c.get("at", "start")]
        x, hit = (sfx(c["kind"], r), 0) if "kind" in c else sounds.load(c, d)
        x = x * c.get("gain", .35)
        if c.get("bed"): x = x * min(1, BED / (np.sqrt(np.mean(x ** 2)) + 1e-9))      # the owner, 31 December 2026: less background noise
        i = int((t + c.get("offset", 0) - hit) * SR)
        cues.append((next(str(c[k]) for k in ("make", "ui", "file", "kind") if k in c), i, x, bool(c.get("bed"))))
        x = x[max(-i, 0):]; i = max(i, 0); x = x[:max(0, n - i)]; fx[i:i + len(x)] += x
    # duck the music under the voice
    env = np.abs(voice); w = int(.12 * SR); env = uniform_filter1d(env, w)
    env = np.clip(env / .07, 0, 1); env = uniform_filter1d(env, w * 2)
    music = make_music(v.get("music", {}), tl["duration"])[:n]
    if len(music) < n: music = np.pad(music, ((0, n - len(music)), (0, 0)))
    mg = v.get("music", {}).get("gain", .30)
    under = music * mg * (1 - v.get("music", {}).get("duck", .52 if v.get("music", {}).get("mood", "none") == "club" else .55) * env[:, None])      # "duck": how far the beat dips while the narrator speaks
    mix = voice[:, None] * .85 + fx[:, None] + under
    heard = sounds.measure(cues, voice * .85, under.mean(1)); json.dump(heard, open(f"{b}/sounds.json", "w"), indent=1)
    for h in heard: print(" ", h["at"], h["sound"], f"{h.get('stands_out_db')} dB", h["problem"] or "ok")
    mix *= .95 / np.abs(mix).max()
    wavfile.write(f"{b}/voice16.wav", 16000, (np.clip(resample_poly(voice, 1, 3), -1, 1) * 30000).astype(np.int16))
    wavfile.write(f"{b}/raw.wav", SR, (mix * 32767).astype(np.int16))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{b}/raw.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
                    "-ar", str(SR), f"{b}/audio.wav"], check=True)
    tl["voice"] = v["voice"] if not v["voice"].startswith("gemini:") or tl.pop("gemini", False) else BACKUP
    json.dump(tl, open(f"{b}/timeline.json", "w"), indent=1)
    print(f"{d}: {tl['duration']}s, {tl['aligned_lines']}/{len(tl['lines'])} lines word-aligned")


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"))
