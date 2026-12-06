"""Procedural soundtrack: looping beat + synthesized SFX + voice lines.

Everything is rendered into a buffer slightly longer than 60 s; whatever rings
past the 60 s mark is wrapped around and added onto the start, so the loop
point is seamless (no gap, no click, no doubled music).
"""
import os
import subprocess
import wave

import numpy as np

from scenes import VOICE, SFX

SR = 44100
LOOP = 60.0
PAD = 3.0
HERE = os.path.dirname(os.path.abspath(__file__))
VOICE_DIR = os.path.join(HERE, "assets", "voice")
rng = np.random.default_rng(7)


def tt(d):
    return np.arange(int(d * SR)) / SR


def env(n, a=0.005, r=None, d=None):
    """Attack + exponential decay envelope of n samples."""
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    if d:
        e *= np.exp(-t / d)
    if r:
        e *= np.clip((n / SR - t) / r, 0, 1)
    return e


def lowpass(x, alpha):
    """One-pole lowpass; alpha 0..1 (smaller = darker). alpha may be an array."""
    y = np.empty_like(x)
    acc = 0.0
    a = np.broadcast_to(alpha, x.shape)
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def saw(f, t):
    ph = np.cumsum(np.broadcast_to(f, t.shape)) / SR
    return 2 * (ph % 1) - 1


def sine(f, t):
    ph = np.cumsum(np.broadcast_to(f, t.shape)) / SR
    return np.sin(2 * np.pi * ph)


def noise(n):
    return rng.uniform(-1, 1, n)


# ------------------------------------------------------------------- SFX
def sfx_whoosh():
    t = tt(0.55)
    n = noise(len(t))
    sweep = 0.02 + 0.25 * np.sin(np.pi * t / t[-1]) ** 2
    x = lowpass(n, sweep) - lowpass(n, sweep * 0.15)
    return x * np.sin(np.pi * t / t[-1]) ** 1.5 * 2.2


def sfx_pop():
    t = tt(0.12)
    return sine(900 * np.exp(-t * 30) + 200, t) * env(len(t), 0.001, d=0.04)


def sfx_ding():
    t = tt(0.6)
    return (sine(1320, t) + 0.5 * sine(1980, t)) * env(len(t), 0.002, d=0.15) * 0.6


def sfx_sting():
    t = tt(1.6)
    vib = 1 + 0.01 * np.sin(2 * np.pi * 6 * t)
    x = sum(saw(f * vib, t) for f in (220, 233.1, 311.1, 466.2)) / 4
    x = lowpass(x, 0.15)
    trem = 0.6 + 0.4 * np.sin(2 * np.pi * 9 * t)
    e = np.minimum(1, t / 0.25) * np.exp(-np.maximum(t - 0.6, 0) * 3)
    boom = sine(55 * np.exp(-t * 2) + 30, t) * env(len(t), 0.005, d=0.5)
    return (x * trem * e * 1.4 + boom * 0.9)


def sfx_shatter():
    t = tt(0.8)
    x = noise(len(t)) * env(len(t), 0.001, d=0.12) * 0.7
    for _ in range(14):
        st = int(rng.uniform(0, 0.35) * SR)
        f = rng.uniform(2500, 6000)
        tk = tt(0.25)
        ping = sine(f, tk) * env(len(tk), 0.001, d=0.05)
        x[st:st + len(ping)] += ping[:len(x) - st] * 0.4
    return x


def sfx_slam():
    t = tt(0.45)
    thump = sine(120 * np.exp(-t * 18) + 40, t) * env(len(t), 0.001, d=0.12)
    click = lowpass(noise(len(t)), 0.3) * env(len(t), 0.001, d=0.02)
    return thump * 1.6 + click * 0.8


def sfx_glass():
    t = tt(1.0)
    x = lowpass(noise(len(t)), 0.6) * env(len(t), 0.001, d=0.1) * 0.6
    for _ in range(30):
        st = int(rng.uniform(0, 0.6) * SR)
        f = rng.uniform(3000, 9000)
        tk = tt(0.3)
        ping = sine(f, tk) * env(len(tk), 0.001, d=0.06)
        x[st:st + len(ping)] += ping[:len(x) - st] * 0.3
    return x


def sfx_door():
    t = tt(0.5)
    f = 180 + 120 * np.sin(np.pi * t / t[-1]) + 30 * rng.standard_normal(len(t)).cumsum() / 300
    x = lowpass(saw(np.abs(f), t), 0.2)
    return x * np.sin(np.pi * t / t[-1]) * 0.6


def sfx_kick():
    t = tt(0.2)
    return sine(200 * np.exp(-t * 25) + 60, t) * env(len(t), 0.001, d=0.05) * 1.2


def sfx_boing():
    t = tt(0.5)
    f = 180 + 260 * np.exp(-t * 4) * (1 + 0.35 * np.sin(2 * np.pi * 14 * t))
    return sine(f, t) * env(len(t), 0.002, d=0.25)


def sfx_clang():
    t = tt(0.8)
    x = sum(sine(f, t) * a for f, a in ((523, 1), (1187, 0.6), (1693, 0.5), (2711, 0.3)))
    return x * env(len(t), 0.001, d=0.2) * 0.5


def sfx_thud():
    t = tt(0.35)
    return (sine(90 * np.exp(-t * 10) + 40, t) * 1.2 + lowpass(noise(len(t)), 0.08) * 0.8) * \
        env(len(t), 0.001, d=0.08)


def _bark():
    t = tt(0.2)
    f = 520 * np.exp(-t * 4) + 120
    x = saw(f, t)
    x = lowpass(x, 0.35) - lowpass(x, 0.05)  # crude formant band
    x += lowpass(noise(len(t)), 0.3) * 0.25
    return x * env(len(t), 0.004, d=0.07) * 2.0


def sfx_bark2():
    b = _bark()
    out = np.zeros(int(0.55 * SR))
    for k in (0, 0.26):
        st = int(k * SR)
        out[st:st + len(b)] += b
    return out


def sfx_bark3():
    b = _bark()
    out = np.zeros(int(0.85 * SR))
    for k in (0, 0.26, 0.52):
        st = int(k * SR)
        out[st:st + len(b)] += b
    return out


def sfx_rewind():
    t = tt(0.9)
    f = 900 + 700 * np.sin(2 * np.pi * 7 * t) * (1 - t)
    x = lowpass(saw(f, t), 0.3) * 0.5 + lowpass(noise(len(t)), 0.5) * 0.25
    return x * env(len(t), 0.01, r=0.1)


def sfx_scratch():
    t = tt(0.45)
    f = 300 + 1600 * np.abs(np.sin(2 * np.pi * 3.2 * t))
    x = lowpass(saw(f, t), 0.4) + lowpass(noise(len(t)), 0.25) * 0.6
    return x * env(len(t), 0.002, r=0.08) * 0.8


SFX_FUNCS = {k[4:]: v for k, v in globals().items() if k.startswith("sfx_")}


# ----------------------------------------------------------------- music
BPM = 100  # 100 beats per 60 s -> the beat loops exactly
BEAT = 60.0 / BPM
CHORDS = [(110.0, (220.0, 261.6, 329.6)),   # Am
          (87.31, (174.6, 220.0, 261.6)),   # F
          (130.8, (261.6, 329.6, 392.0)),   # C
          (98.0, (196.0, 246.9, 293.7))]    # G


def music(n_total):
    out = np.zeros(n_total)

    def put(sig, start):
        st = int(start * SR)
        end = min(st + len(sig), n_total)
        out[st:end] += sig[:end - st]

    kick = sfx_kick() * 0.9
    tk = tt(0.18)
    clap = (lowpass(noise(len(tk)), 0.5) - lowpass(noise(len(tk)), 0.08)) * env(len(tk), 0.001, d=0.05)
    th = tt(0.05)
    hat = (noise(len(th)) - lowpass(noise(len(th)), 0.3)) * env(len(th), 0.0005, d=0.012)
    n_beats = int(round(LOOP / BEAT))
    for b in range(n_beats):
        t0 = b * BEAT
        bar, beat = divmod(b, 4)
        root, chord = CHORDS[bar % 4]
        if beat in (0, 2) or (beat == 3 and bar % 2):
            put(kick, t0)
        if beat in (1, 3):
            put(clap * 0.5, t0)
        for h in range(2):
            put(hat * (0.25 if h else 0.18), t0 + h * BEAT / 2)
        # 808-ish bass on beats 0 and 2.5
        if beat in (0, 2):
            tb = tt(BEAT * 1.4)
            bass = sine(root * (1 + 0.3 * np.exp(-tb * 30)), tb) * env(len(tb), 0.005, d=0.4)
            put(np.tanh(bass * 1.8) * 0.45, t0 + (BEAT / 2 if beat == 2 else 0))
        # goofy pluck arpeggio
        for s in range(2):
            f = chord[(b * 2 + s) % 3] * (2 if (b + s) % 4 == 3 else 1)
            tp = tt(0.25)
            pl = lowpass(saw(f, tp), 0.25) * env(len(tp), 0.002, d=0.07)
            put(pl * 0.12, t0 + s * BEAT / 2)
    return out


# ----------------------------------------------------------------- voice
def load_voice(name):
    path = os.path.join(VOICE_DIR, name + ".mp3")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def build(path):
    n_total = int((LOOP + PAD) * SR)
    voice_bus = np.zeros(n_total)
    sfx_bus = np.zeros(n_total)
    cache = {}
    for name, start, maxlen in VOICE:
        if name not in cache:
            cache[name] = load_voice(name)
        v = cache[name].copy()
        # strip leading silence so lines land on cue
        nz = np.flatnonzero(np.abs(v) > 0.02)
        if len(nz):
            v = v[max(nz[0] - int(0.02 * SR), 0):]
        if maxlen:
            v = v[:int(maxlen * SR)]
            fade = min(len(v), int(0.15 * SR))
            v[-fade:] *= np.linspace(1, 0, fade)
        peak = np.max(np.abs(v)) or 1
        v = v / peak * 0.9
        st = int(start * SR)
        voice_bus[st:st + len(v)] += v
    sfx_cache = {}
    for name, start, gain in SFX:
        if name not in sfx_cache:
            s = SFX_FUNCS[name]()
            sfx_cache[name] = s / (np.max(np.abs(s)) or 1)
        s = sfx_cache[name] * gain * 0.55
        st = int(start * SR)
        sfx_bus[st:st + len(s)] += s[:n_total - st]

    mus = music(n_total)

    def wrap(x):
        y = x[:int(LOOP * SR)].copy()
        tail = x[int(LOOP * SR):]
        y[:len(tail)] += tail
        return y

    voice_bus, sfx_bus, mus = wrap(voice_bus), wrap(sfx_bus), wrap(mus)
    # duck the music under dialogue (envelope computed circularly for the loop)
    lvl = np.abs(voice_bus)
    k = int(0.05 * SR)
    lvl = np.convolve(np.concatenate([lvl[-k:], lvl, lvl[:k]]), np.ones(k) / k, "same")[k:-k]
    duck = 1 - 0.55 * np.clip(lvl * 12, 0, 1)
    duck = np.convolve(np.concatenate([duck[-k * 4:], duck, duck[:k * 4]]),
                       np.ones(k * 4) / (k * 4), "same")[k * 4:-k * 4]
    mix = voice_bus * 1.0 + sfx_bus * 0.9 + mus * 0.5 * duck
    mix = np.tanh(mix * 1.1) * 0.92
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
