"""Audio mix: voice-over clips + cartoon blip voice + synthesized SFX + generated music bed.

Everything except the voice-over clips is synthesized here with numpy (no stock audio).
"""
import os
import re
import subprocess
import numpy as np
from timeline import VO, SFX, MUSIC, DURATION, MANUAL

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(42)


def load_mp3(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def env(n, a=0.005, r=None, curve=3.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    if r is None:
        r = n / SR - a
    e *= np.exp(-np.maximum(0, t - a) * curve / max(r, 1e-3))
    return e


def tone(freq, dur, kind="sine", f_end=None):
    n = int(dur * SR)
    f = np.linspace(freq, f_end if f_end else freq, n)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if kind == "sine":
        return np.sin(ph)
    if kind == "square":
        return np.tanh(np.sin(ph) * 4)
    if kind == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if kind == "tri":
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    raise ValueError(kind)


def noise(dur):
    return rng.uniform(-1, 1, int(dur * SR))


def LP(x, cutoff):
    """One-pole lowpass, vectorised in blocks (numpy only)."""
    x = np.asarray(x, float)
    a = float(np.exp(-2 * np.pi * cutoff / SR))
    if a <= 1e-9:
        return x.copy()
    L = int(max(1, min(2048, 30.0 / -np.log(a))))
    n = len(x)
    pad = (-n) % L
    xb = np.concatenate([x, np.zeros(pad)]).reshape(-1, L) * (1 - a)
    k = np.arange(L)
    apow = a ** k                      # a^k
    ainv = a ** (-k.astype(float))     # a^-k (bounded by e^30)
    part = np.cumsum(xb * ainv, axis=1) * apow   # response within each block (zero initial state)
    y = np.empty_like(part)
    carry = 0.0
    decay = a ** (k + 1)
    for i in range(part.shape[0]):
        y[i] = part[i] + carry * decay
        carry = y[i, -1]
    return y.reshape(-1)[:n]


def _mix(out, s, b, g=1.0):
    s = int(s)
    e = min(len(out), s + len(b))
    if 0 <= s < len(out):
        out[s:e] += b[:e - s] * g


def hp(x, cutoff):
    return x - LP(x, cutoff)


def pluck(freq, dur, bright=0.5, decay=0.996):
    """Karplus-Strong string, vectorised per period."""
    N = max(2, int(SR / freq))
    n = int(dur * SR)
    buf = rng.uniform(-1, 1, N)
    buf = LP(buf, 1500 + bright * 6000)
    out = np.zeros(n + N)
    out[:N] = buf
    i = N
    while i < n + N:
        j = min(i + N, n + N)
        k = j - i
        prev = out[i - N:i - N + k]
        prev2 = out[i - N - 1:i - N - 1 + k] if i - N - 1 >= 0 else np.concatenate([[0], prev[:-1]])
        if len(prev2) < k:
            prev2 = np.concatenate([prev2, prev[-(k - len(prev2)):]])
        out[i:j] = 0.5 * (prev + prev2) * decay
        i = j
    return out[:n] * env(n, 0.002, dur, 2.0)


# ------------------------------------------------------------------ sound effects
def sfx(name):
    if name == "whoosh":
        d = 0.45
        x = noise(d)
        cut = np.linspace(300, 3000, len(x)) * np.sin(np.linspace(0, np.pi, len(x))) + 200
        return LP(x, 1800) * np.sin(np.linspace(0, np.pi, len(x))) ** 2 * 0.8 + 0 * cut[:1].sum()
    if name == "pat":
        x = LP(noise(0.08), 900) * env(int(0.08 * SR), 0.002, 0.06, 6)
        return x * 2.5
    if name == "pop":
        return tone(500, 0.09, "sine", 1100) * env(int(0.09 * SR), 0.002, 0.08, 6) * 0.7
    if name == "slip":
        return tone(300, 0.35, "sine", 1400) * env(int(0.35 * SR), 0.01, 0.3, 2) * 0.5
    if name == "crack":
        x = hp(noise(0.25), 1500) * env(int(0.25 * SR), 0.001, 0.2, 7)
        return x * 1.4
    if name == "flap":
        out = np.zeros(int(0.5 * SR))
        for k in range(5):
            s = int(k * 0.09 * SR)
            b = LP(noise(0.06), 700) * env(int(0.06 * SR), 0.004, 0.05, 4)
            _mix(out, s, b, 2.0)
        return out
    if name == "chomp":
        return (LP(noise(0.12), 1200) * env(int(0.12 * SR), 0.002, 0.1, 6) * 2 +
                tone(140, 0.12, "sine", 90) * env(int(0.12 * SR), 0.002, 0.1, 5))
    if name == "step":
        return LP(noise(0.07), 500) * env(int(0.07 * SR), 0.002, 0.06, 6) * 2.5
    if name == "wave":
        out = np.zeros(int(0.7 * SR))
        for k in range(4):
            s = int(k * 0.16 * SR)
            b = LP(noise(0.12), 1500) * np.sin(np.linspace(0, np.pi, int(0.12 * SR))) * 0.5
            _mix(out, s, b)
        return out
    if name == "ding":
        d = 1.0
        n = int(d * SR)
        return (np.sin(2 * np.pi * 1318 * np.arange(n) / SR) + 0.5 * np.sin(2 * np.pi * 1975 * np.arange(n) / SR)) \
            * env(n, 0.002, d, 4) * 0.45
    if name == "slide":
        x = LP(noise(0.45), 600) * np.sin(np.linspace(0, np.pi, int(0.45 * SR))) * 0.8
        return x + tone(90, 0.45, "sine") * 0.15 * np.sin(np.linspace(0, np.pi, int(0.45 * SR)))
    if name in ("bonk", "bonk_big"):
        d = 0.35 if name == "bonk" else 0.6
        n = int(d * SR)
        f0 = 700 if name == "bonk" else 520
        x = tone(f0, d, "sine", f0 * 0.45) * env(n, 0.001, d, 5)
        x += 0.5 * tone(f0 * 2.7, d, "sine", f0 * 1.2) * env(n, 0.001, d * 0.5, 7)
        x += LP(noise(d), 2000) * env(n, 0.001, 0.03, 8) * 0.8
        return x * (0.8 if name == "bonk" else 1.1)
    if name == "fall":
        d = 1.0
        return tone(1600, d, "sine", 300) * np.minimum(1, np.linspace(0, 3, int(d * SR))) * 0.25
    if name == "smash":
        d = 0.6
        n = int(d * SR)
        x = hp(noise(d), 1200) * env(n, 0.001, d, 5) * 0.9
        x += tone(180, d, "sine", 60) * env(n, 0.001, 0.25, 5) * 0.8
        return x
    if name == "choir":
        d = 2.4
        n = int(d * SR)
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t * (1 + 0.004 * np.sin(2 * np.pi * 5 * t))) for f in (523, 659, 784, 1046))
        return LP(x / 4, 2500) * np.sin(np.linspace(0, np.pi, n)) ** 0.5 * 0.35
    if name == "wind":
        d = 2.4
        x = LP(noise(d), 500) * np.sin(np.linspace(0, np.pi, int(d * SR))) * 1.2
        return x
    if name == "sparkle":
        out = np.zeros(int(0.8 * SR))
        for k, f in enumerate((2093, 2637, 3136, 4186)):
            s = int(k * 0.06 * SR)
            b = np.sin(2 * np.pi * f * np.arange(int(0.4 * SR)) / SR) * env(int(0.4 * SR), 0.002, 0.4, 5)
            _mix(out, s, b, 0.25)
        return out
    if name == "trip":
        return tone(800, 0.25, "square", 300) * env(int(0.25 * SR), 0.005, 0.25, 3) * 0.25
    if name == "thud":
        d = 0.45
        n = int(d * SR)
        return tone(110, d, "sine", 45) * env(n, 0.001, d, 5) * 1.3 + LP(noise(d), 400) * env(n, 0.001, .1, 6) * 1.5
    if name == "zoom":
        d = 0.3
        return LP(noise(d), 3000) * np.linspace(0, 1, int(d * SR)) ** 2 * 0.7
    if name == "alert":
        out = np.zeros(int(0.4 * SR))
        for k in range(2):
            b = tone(1046, 0.12, "square") * env(int(0.12 * SR), 0.003, 0.12, 2) * 0.22
            s = int(k * 0.15 * SR)
            _mix(out, s, b)
        return out
    if name == "harp":
        out = np.zeros(int(2.2 * SR))
        notes = [523, 659, 784, 988, 1046, 1318, 1568, 1976]
        for k, f in enumerate(notes):
            s = int(k * 0.07 * SR)
            b = pluck(f, 1.2, 0.8, 0.998) * 0.35
            _mix(out, s, b)
        return out
    if name == "swish":
        d = 0.25
        return hp(noise(d), 2000) * np.sin(np.linspace(0, np.pi, int(d * SR))) ** 2 * 0.6
    if name == "boing":
        d = 0.7
        n = int(d * SR)
        t = np.arange(n) / SR
        f = 220 + 160 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 4)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, d, 3) * 0.6
    if name == "scratch":
        d = 0.5
        n = int(d * SR)
        t = np.arange(n) / SR
        f = 400 + 900 * np.abs(np.sin(2 * np.pi * 3 * t))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + LP(noise(d), 2500) * 0.5
        return x * env(n, 0.002, d, 2)
    if name == "glass":
        d = 0.9
        n = int(d * SR)
        x = hp(noise(d), 3000) * env(n, 0.001, d, 6) * 0.8
        for f in (2400, 3100, 4200, 5300):
            x += np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, 0.001, d, 6) * 0.12
        return x
    if name == "dun":
        out = np.zeros(int(1.2 * SR))
        for k, (f, dd) in enumerate(((98, 0.25), (92, 0.25), (82, 0.7))):
            s = int(k * 0.28 * SR)
            b = (tone(f, dd, "saw") * 0.4 + tone(f * 2, dd, "saw") * 0.2)
            b = LP(b, 900) * env(len(b), 0.005, dd, 2)
            _mix(out, s, b)
        return out * 1.2
    if name == "rimshot":
        out = np.zeros(int(1.0 * SR))
        for s_, kind in ((0.0, "snare"), (0.16, "snare"), (0.36, "cym")):
            s = int(s_ * SR)
            if kind == "snare":
                b = hp(noise(0.15), 800) * env(int(0.15 * SR), 0.001, 0.15, 5) * 0.8
                b += tone(200, 0.15, "sine", 150) * env(int(0.15 * SR), 0.001, 0.1, 6) * 0.5
            else:
                b = hp(noise(0.6), 5000) * env(int(0.6 * SR), 0.001, 0.6, 4) * 0.7
            _mix(out, s, b)
        return out
    if name == "crickets":
        d = 3.0
        out = np.zeros(int(d * SR))
        for k in range(10):
            s = int((0.1 + k * 0.29) * SR)
            for j in range(3):
                b = np.sin(2 * np.pi * 4300 * np.arange(int(0.03 * SR)) / SR) * env(int(0.03 * SR), 0.002, 0.03, 3)
                ss = s + int(j * 0.045 * SR)
                _mix(out, ss, b, 0.25)
        return out
    if name == "fistbump":
        d = 0.3
        return LP(noise(d), 1500) * env(int(d * SR), 0.001, 0.08, 6) * 2 + tone(160, d, "sine", 90) * env(int(d * SR), .001, .15, 5)
    if name == "aww":
        return np.zeros(10)
    raise KeyError(name)


# ------------------------------------------------------------------ blip voice (in-scene lines by "me")
def syllables(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and n > 1 and not w.endswith("le"):
        n -= 1
    return max(1, n)


def blip_voice(words):
    out = np.zeros(int((DURATION + 1) * SR))
    for k, (tok, t0, t1) in enumerate(words):
        ns = syllables(tok)
        dur = (t1 - t0) / ns
        for j in range(ns):
            f = 240 * (1 + 0.12 * np.sin(k * 1.7 + j * 2.3)) * (1.15 if tok.endswith("?") and j == ns - 1 else 1)
            d = min(0.11, dur * 0.85)
            n = int(d * SR)
            t = np.arange(n) / SR
            ph = 2 * np.pi * np.cumsum(f * (1 + 0.05 * np.sin(2 * np.pi * 30 * t))) / SR
            v = np.tanh(np.sin(ph) * 2.2) + 0.35 * np.sin(ph * 2) + 0.15 * np.sin(ph * 3)
            v = LP(v, 2200) * env(n, 0.006, d, 2.5)
            s = int((t0 + j * dur) * SR)
            out[s:s + n] += v * 0.32
    return out


# ------------------------------------------------------------------ music
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


def kick(d=0.25):
    n = int(d * SR)
    return tone(120, d, "sine", 40) * env(n, 0.001, d, 6) * 0.9


def hat(d=0.05):
    return hp(noise(d), 7000) * env(int(d * SR), 0.001, d, 6) * 0.25


def music_track():
    out = np.zeros(int((DURATION + 2) * SR))

    def add(x, t, g=1.0):
        s = int(t * SR)
        e = min(len(out), s + len(x))
        if 0 <= s < len(out):
            out[s:e] += x[:e - s] * g

    for t0, t1, kind in MUSIC:
        if kind == "bouncy":
            bpm = 112
            beat = 60 / bpm
            prog = [(60, [60, 64, 67]), (55, [55, 59, 62]), (57, [57, 60, 64]), (53, [53, 57, 60])]
            nbeats = int((t1 - t0) / beat)
            for b in range(nbeats):
                t = t0 + b * beat
                root, chord = prog[(b // 4) % 4]
                add(kick(), t, 0.5 if b % 2 == 0 else 0.0)
                add(hat(), t + beat / 2, 1.0)
                if b % 2 == 1:
                    add(hp(noise(0.12), 1500) * env(int(0.12 * SR), 0.001, 0.12, 6) * 0.25, t)
                add(pluck(midi(root - 12), beat * 0.9, 0.3, 0.995) * 0.5, t)
                for k, nn in enumerate(chord):
                    add(pluck(midi(nn + 12), beat * 0.6, 0.6, 0.993) * 0.18, t + beat / 2 + k * 0.012)
                if b % 4 in (0, 3):
                    mel = chord[(b // 2) % 3] + 24
                    add(pluck(midi(mel), beat * 0.8, 0.9, 0.996) * 0.14, t + (beat * 0.75 if b % 4 == 3 else 0))
        elif kind == "romance":
            d = t1 - t0
            n = int(d * SR)
            tt = np.arange(n) / SR
            pad = np.zeros(n)
            for f in (midi(65), midi(69), midi(72), midi(76)):
                pad += np.sin(2 * np.pi * f * tt * (1 + 0.003 * np.sin(2 * np.pi * 4 * tt)))
            pad = LP(pad / 4, 1800) * np.minimum(1, tt / 0.5) * np.minimum(1, (d - tt) / 0.3) * 0.35
            add(pad, t0)
            for k in range(int(d / 0.25)):
                nn = [77, 81, 84, 88, 84, 81][k % 6]
                add(pluck(midi(nn), 0.9, 0.9, 0.998) * 0.12, t0 + k * 0.25)
        elif kind == "awkward":
            beat = 60 / 96
            line = [57, None, 60, None, 59, 58, 57, None, 52, None, 55, None, 53, 52, 50, None]
            nb = int((t1 - t0) / (beat / 2))
            for b in range(nb):
                nn = line[b % len(line)]
                t = t0 + b * beat / 2
                if nn is not None:
                    add(pluck(midi(nn), beat * 0.4, 0.4, 0.985) * 0.35, t)
                if b % 4 == 0:
                    add(pluck(midi(nn - 12 if nn else 45), beat, 0.2, 0.99) * 0.35, t)
    return out


# ------------------------------------------------------------------ mix
def render(path):
    total = int(DURATION * SR)
    vo = np.zeros(total + SR * 2)
    cache = {}
    for clip, s0, s1, dst, _text, _style in VO:
        if clip not in cache:
            cache[clip] = load_mp3(os.path.join(HERE, "assets", "vo", clip + ".mp3"))
        x = cache[clip][int(s0 * SR):int(s1 * SR)].copy()
        f = int(0.012 * SR)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        s = int(dst * SR)
        vo[s:s + len(x)] += x * (1.0 if clip[0] == "a" else 1.05)

    from captions import manual_word_times
    blips = np.zeros_like(vo)
    b = blip_voice(manual_word_times())
    blips[:min(len(b), len(vo))] = b[:len(vo)]

    fx = np.zeros_like(vo)
    for t, name, g in SFX:
        if g <= 0:
            continue
        x = sfx(name)
        s = int(t * SR)
        e = min(len(fx), s + len(x))
        fx[s:e] += x[:e - s] * g * 0.55

    mus = music_track()[:len(vo)]
    if len(mus) < len(vo):
        mus = np.concatenate([mus, np.zeros(len(vo) - len(mus))])
    # duck music under any voice
    voice = np.abs(vo) + np.abs(blips)
    venv = LP(LP(voice, 8), 8)
    venv = venv / (venv.max() + 1e-9)
    duck = 1 - np.clip(venv * 6, 0, 0.6)
    mix = vo * 1.0 + blips * 1.0 + fx * 0.9 + mus * 0.32 * duck
    mix = mix[:total]
    fade = int(0.3 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.9
    raw = path + ".raw.wav"
    _write_wav(raw, mix)
    # loudness normalise to about -14 LUFS (short-form platform target)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), path], check=True)
    os.remove(raw)
    return path


def _write_wav(path, x):
    import wave
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    print(render(os.path.join(HERE, "build_audio.wav")))
