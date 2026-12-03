"""100% synthesized soundtrack: lo-fi beat + foley + whispered 'huss'.

Everything is rendered into a buffer longer than 60 s; the overhang is
wrapped onto the start and all filters are circular (FFT), so the WAV
loops sample-seamlessly and ends on the same beat phase it starts on.
"""
import math
import sys
import wave

import numpy as np

from timeline import *

SR = 44100
N = int(SR * DUR)
TAIL = SR * 4
rng = np.random.default_rng(2026)


def ts(b):
    return int(round(T(b) * SR))


def buf():
    return np.zeros(N + TAIL, np.float64)


def add(dst, x, start):
    start = int(start)
    if start < 0:
        x = x[-start:]
        start = 0
    end = min(len(dst), start + len(x))
    dst[start:end] += x[:end - start]


def fft_filter(x, gain):
    """circular FFT filter; gain(freqs)->array"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X * gain(f), len(x))


def bp(f, lo, hi, order=2):
    g = 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    return g


def env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def noise(n):
    return rng.standard_normal(n)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# ======================================================================= instruments
def rhodes(freq, dur, vel=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    idx = 1.6 * np.exp(-t / 0.25) + 0.25
    car = np.sin(2 * np.pi * freq * t + idx * np.sin(2 * np.pi * freq * t))
    bell = 0.18 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t / 0.12)
    a = np.minimum(1, t / 0.006) * np.exp(-t / 1.6)
    rel = np.minimum(1, (dur - t) / 0.08)
    trem = 1 + 0.12 * np.sin(2 * np.pi * 4.5 * t)
    return vel * (car + bell) * a * rel * trem


def bass(freq, dur, vel=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(4 * np.pi * freq * t) + 0.08 * np.sin(6 * np.pi * freq * t)
    a = np.minimum(1, t / 0.01) * np.exp(-t / 0.7) * np.minimum(1, (dur - t) / 0.05)
    return vel * np.tanh(1.4 * x * a)


def kick(vel=1.0):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 46 + 110 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / 0.18)
    click = fft_filter(noise(n), lambda fr: bp(fr, 1500, 6000)) * np.exp(-t / 0.004) * 0.5
    return vel * np.tanh(1.6 * (x + click))


def snare(vel=1.0):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.6
    nz = fft_filter(noise(n), lambda fr: bp(fr, 1200, 7000)) * np.exp(-t / 0.09)
    crack = fft_filter(noise(n), lambda fr: bp(fr, 3000, 9000)) * np.exp(-t / 0.012) * 0.8
    return vel * (body + nz * 0.9 + crack) * 0.8


def hat(vel=0.3, open_=False):
    n = int((0.2 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    x = fft_filter(noise(n), lambda fr: bp(fr, 6500, 14000, 3))
    return vel * x * np.exp(-t / (0.06 if open_ else 0.012))


# ======================================================================= foley
def whoosh(dur=0.16, lo=600, hi=3500, vel=0.35):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    x = noise(n)
    # sweep: crossfade a low band into a high band
    a = fft_filter(x, lambda f: bp(f, lo, lo * 2.2, 2))
    b = fft_filter(x, lambda f: bp(f, hi * 0.6, hi, 2))
    y = a * (1 - t) + b * t
    e = np.sin(np.pi * t) ** 2 * (0.5 + 0.5 * t)
    return vel * y * e / (np.abs(y).max() + 1e-9)


def tap(vel=0.25):
    n = int(0.07 * SR)
    t = np.arange(n) / SR
    x = fft_filter(noise(n), lambda f: bp(f, 700, 2600)) * np.exp(-t / 0.01)
    x += np.sin(2 * np.pi * 240 * t) * np.exp(-t / 0.02) * 0.5
    return vel * x / (np.abs(x).max() + 1e-9)


def thud(vel=0.6, f0=70, tau=0.12):
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    f = f0 + 60 * np.exp(-t / 0.02)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tau)
    x += fft_filter(noise(n), lambda fr: bp(fr, 150, 1200)) * np.exp(-t / 0.02) * 0.4
    return vel * x / (np.abs(x).max() + 1e-9)


def slap(vel=0.9):
    """meaty slap: low thump + fleshy mid smack + short crack"""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    low = np.sin(2 * np.pi * np.cumsum(55 + 90 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.16)
    smack = fft_filter(noise(n), lambda f: bp(f, 280, 1800)) * np.exp(-t / 0.03)
    smack /= np.abs(smack).max() + 1e-9
    crack = fft_filter(noise(n), lambda f: bp(f, 2000, 8000)) * np.exp(-t / 0.006)
    crack /= np.abs(crack).max() + 1e-9
    x = low * 0.9 + smack * 0.8 + crack * 0.45
    return vel * np.tanh(1.5 * x) / 0.95


def clink(vel=0.35, base=2200):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * base * k * t) * np.exp(-t / d) for k, a, d in ((1, 1, 0.12), (1.47, 0.6, 0.08), (2.43, 0.4, 0.05), (3.1, 0.25, 0.03)))
    return vel * x / 2.2


def pop(vel=0.5):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    x = fft_filter(noise(n), lambda f: bp(f, 300, 3000)) * np.exp(-t / 0.008)
    x /= np.abs(x).max() + 1e-9
    rustle = fft_filter(noise(n), lambda f: bp(f, 2500, 9000)) * (np.exp(-t / 0.12) * (rng.random(n) < 0.05))
    x = x + 0.5 * np.sin(2 * np.pi * 520 * t) * np.exp(-t / 0.02) + 3 * rustle
    return vel * x / (np.abs(x).max() + 1e-9)


def chime(vel=0.3):
    n = int(2.2 * SR)
    out = np.zeros(n)
    for i, m in enumerate((84, 88, 91, 96, 100)):
        st = int(i * 0.06 * SR)
        t = np.arange(n - st) / SR
        out[st:] += np.sin(2 * np.pi * mtof(m) * t) * np.exp(-t / 0.7) * (1 + 0.3 * np.sin(2 * np.pi * 7 * t))
    return vel * out / 3


def growl(dur=1.4, vel=0.8):
    n = int(dur * SR)
    t = np.arange(n) / SR
    slow = np.interp(t, np.linspace(0, dur, 12), rng.uniform(-1, 1, 12))
    f = 78 + 30 * slow + 14 * np.sin(2 * np.pi * 5 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    pulse = np.sign(np.sin(ph)) * 0.5 + np.sin(ph) * 0.5 + 0.6 * np.sin(2 * ph + 1)
    gurg = 0.6 + 0.4 * np.sin(2 * np.pi * (6 + 4 * slow) * t) ** 2
    x = fft_filter(pulse * gurg + 0.3 * noise(n), lambda fr: bp(fr, 50, 520, 2))
    e = np.sin(np.pi * np.minimum(1, t / dur)) ** 0.7 * np.minimum(1, t / 0.08)
    bumps = 0.65 + 0.35 * np.abs(np.sin(np.pi * t / dur * 3.5))
    x = x * e * bumps
    return vel * np.tanh(2 * x / (np.abs(x).max() + 1e-9))


def creak(dur=1.5, vel=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    rate = 38 + 50 * np.sin(np.pi * t / dur) + 10 * np.sin(2 * np.pi * 1.7 * t)
    ph = np.cumsum(rate) / SR
    imp = (np.diff(np.floor(ph), prepend=0) > 0).astype(float) * (0.6 + 0.4 * rng.random(n))
    x = np.zeros(n)
    for fc, q in ((520, 0.004), (910, 0.003), (1500, 0.002)):
        k = np.arange(int(0.02 * SR)) / SR
        ir = np.sin(2 * np.pi * fc * k) * np.exp(-k / q)
        x += np.convolve(imp, ir)[:n]
    e = np.sin(np.pi * t / dur) ** 0.5
    return vel * x * e / (np.abs(x).max() + 1e-9)


def crunch(dur=0.35, vel=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    grains = (rng.random(n) < 0.012) * rng.uniform(0.3, 1, n)
    k = np.arange(int(0.006 * SR))
    x = np.convolve(grains, np.exp(-k / (0.0012 * SR)) * rng.standard_normal(len(k)))[:n]
    x = fft_filter(x, lambda f: bp(f, 900, 9000))
    x *= np.exp(-t / (dur * 0.5))
    return vel * x / (np.abs(x).max() + 1e-9)


def breath(dur=0.9, vel=0.25, lo=300, hi=2200):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    x = fft_filter(noise(n), lambda f: bp(f, lo, hi))
    e = np.minimum(1, t / 0.12) * (1 - t) ** 1.5
    return vel * x * e / (np.abs(x).max() + 1e-9)


def formant_noise(n, formants):
    def g(f):
        out = np.zeros_like(f)
        for fc, bw, a in formants:
            out += a / (1 + ((f - fc) / (bw / 2)) ** 2)
        return out
    return fft_filter(noise(n), g)


def huss_voice(vel=0.55):
    """whispered 'huss': breathy h -> whispered vowel ʌ -> crisp s"""
    n = int(0.46 * SR)
    t = np.arange(n) / SR
    h = fft_filter(noise(n), lambda f: bp(f, 400, 3500)) * 0.35
    v = formant_noise(n, ((640, 160, 1.0), (1190, 200, 0.7), (2390, 260, 0.35), (3400, 400, 0.15)))
    s = fft_filter(noise(n), lambda f: bp(f, 4200, 11000, 3) * (1 + 1.5 * np.exp(-((f - 6800) / 1500) ** 2)))
    norm = lambda x: x / (np.abs(x).max() + 1e-9)
    h, v, s = norm(h), norm(v), norm(s)
    eh = np.clip(t / 0.01, 0, 1) * np.clip((0.07 - t) / 0.03, 0, 1)
    ev = np.clip((t - 0.035) / 0.02, 0, 1) * np.clip((0.2 - t) / 0.06, 0, 1)
    es = np.clip((t - 0.15) / 0.04, 0, 1) * np.clip((0.46 - t) / 0.2, 0, 1) ** 1.3
    x = 0.45 * h * eh + 1.0 * v * ev + 0.6 * s * es
    # short slap-back room so it sits in the mix
    d = int(0.023 * SR)
    x[d:] += 0.25 * x[:-d]
    return vel * x / (np.abs(x).max() + 1e-9)


# ======================================================================= arrangement
FM7, EM7, DM7, CM7 = [53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]
CHORDS = [FM7, EM7, DM7, CM7]
ROOTS = [41, 40, 38, 36]


def bars():
    out = []
    for i in range(18):
        out.append((i * 4, 4, i % 4))
    for j, b in enumerate((74, 78, 82, 86)):
        out.append((b, 4, j))
    return out


def full_at(b):
    return 40 <= b < 72


def music():
    keys, bs, dr = buf(), buf(), buf()
    for (b0, ln, ci) in bars():
        chord = CHORDS[ci]
        # rhodes: strike on 1 and a softer push on the "and" of 2
        for (off, vel, d) in ((0, 0.22, ln * SPB), (2.5 * 1.0, 0.13, 1.5 * SPB)):
            for k, m in enumerate(chord + [chord[0] + 12]):
                add(keys, rhodes(mtof(m), d + 0.25, vel * (0.9 if k else 1.0)), ts(b0 + off) + k * int(0.012 * SR))
        if 36 <= b0 < 40:      # "shhh." bar: keys only
            continue
        r = ROOTS[ci]
        for (off, m, d, v) in ((0, r, 1.4, 0.55), (1.5, r, 0.4, 0.35), (2.5, r + 7, 0.9, 0.45), (3.5, r + 12, 0.4, 0.35)):
            add(bs, bass(mtof(m), d * SPB, v), ts(b0 + off))
        full = full_at(b0)
        kpat = (0, 0.75, 2.5, 3.25) if full else (0, 2.5)
        for off in kpat:
            add(dr, kick(0.95 if off == 0 else 0.75), ts(b0 + off))
        for off in (1, 3):
            add(dr, snare(0.85 if full else 0.7), ts(b0 + off))
        for beat in range(4):
            if full:       # double-time 16ths, light swing
                for j, (o, v) in enumerate(((0, 0.28), (0.27, 0.12), (0.5, 0.2), (0.77, 0.12))):
                    add(dr, hat(v), ts(b0 + beat + o))
                if beat == 3:
                    add(dr, hat(0.14, True), ts(b0 + beat + 0.5))
            else:          # swung 8ths
                add(dr, hat(0.2), ts(b0 + beat))
                add(dr, hat(0.11), ts(b0 + beat + 2 / 3))
    # intro: a simple bar-1 hat pattern starts right away so loop seam is identical
    return keys, bs, dr


def wrap(x):
    y = x[:N].copy()
    y[:TAIL] += x[N:N + TAIL]
    return y


def lowpass(x, fc):
    return fft_filter(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** 4))


def tape_wobble(x):
    t = np.arange(N) / SR
    d = 0.0016 * np.sin(2 * np.pi * 0.5 * t) + 0.0004 * np.sin(2 * np.pi * 3.0 * t + 1)
    idx = (np.arange(N) + d * SR) % N
    i0 = np.floor(idx).astype(int)
    fr = idx - i0
    return x[i0] * (1 - fr) + x[(i0 + 1) % N] * fr


def sfx_track():
    from scenes import TR_HALL, TR_FRIDGE, TR_ROUT, TR_BACK, TR_BED_IN, TR_BED_OUT
    sx = buf()
    fps_s = lambda fr: int(round(fr / FPS * SR))
    # whooshes on every fast move (taken straight from the choreography keys)
    ranges = [(TR_BED_IN, B(11.5), B(15)), (TR_HALL, 300, 510), (TR_FRIDGE, 510, 800), (TR_ROUT, 800, 1530),
              (TR_BACK, 1530, 1600), (TR_BED_OUT, 1600, B(84.8))]
    for tr, a, b in ranges:
        for (fl, pose, dur, ease, arc) in tr.keys:
            if a <= fl < b and dur <= 8 and len(pose) > 2:
                w = whoosh(0.13 + 0.02 * rng.random(), lo=rng.uniform(400, 800), hi=rng.uniform(2800, 4500), vel=0.22)
                add(sx, w, fps_s(fl) - len(w) + int(0.02 * SR))
    # hook
    add(sx, growl(1.45, 0.62), ts(GROWL))
    add(sx, whoosh(0.1, 1500, 6000, 0.25), ts(EYES_SNAP) - int(0.08 * SR))
    add(sx, thud(0.18, 120, 0.05), ts(EYES_SNAP))
    # roll + soft landing
    add(sx, whoosh(0.9, 300, 1600, 0.16), ts(ROLL_START) + int(0.1 * SR))
    add(sx, thud(0.3, 80, 0.08), ts(ROLL_LAND))
    for b in (13, 14, 14.6):
        add(sx, tap(0.2), ts(b))
    for b in HALL_STEPS:
        add(sx, tap(0.24), ts(b))
    for b in BACK_STEPS:
        add(sx, tap(0.22), ts(b))
    add(sx, breath(1.6, 0.32, 1500, 7000), ts(SLIDE[0]))           # sock slide
    add(sx, tap(0.2), ts(80.5))
    # fridge
    add(sx, thud(0.45, 60, 0.1), ts(FRIDGE_OPEN))
    add(sx, pop(0.12), ts(FRIDGE_OPEN))
    n_hum = ts(FRIDGE_CLOSE) - ts(FRIDGE_OPEN)
    th = np.arange(n_hum) / SR
    hum = (np.sin(2 * np.pi * 60 * th) + 0.5 * np.sin(2 * np.pi * 120 * th) + 0.2 * np.sin(2 * np.pi * 180 * th))
    hum *= np.minimum(1, th / 0.3) * np.minimum(1, (th[-1] - th) / 0.2) * 0.05
    add(sx, hum, ts(FRIDGE_OPEN))
    add(sx, thud(0.5, 55, 0.09), ts(FRIDGE_CLOSE) + int(0.12 * SR))
    for g in GRABS:
        add(sx, thud(0.18, 140, 0.04), int((B(g) + 14) / FPS * SR))     # item lands on counter
    for i, c in enumerate(CATCHES):
        add(sx, clink(0.32, 2000 + i * 260), ts(c))
    for i in range(3):
        add(sx, clink(0.3, 2400 + i * 300), int((B(STACK) + 3 + i * 2) / FPS * SR))
    add(sx, pop(0.42), ts(CONFETTI))
    add(sx, whoosh(0.32, 300, 5000, 0.35), ts(39.5))                 # whip pan
    # routine
    for b in INGR:
        add(sx, thud(0.35, 110, 0.05), ts(b))
    for b in HUSS:
        add(sx, slap(0.9), ts(b))
        add(sx, huss_voice(0.5), ts(b) - int(0.01 * SR))
    add(sx, slap(1.0), ts(FINALE))
    add(sx, huss_voice(0.55), ts(FINALE))
    add(sx, chime(0.28), ts(SPARKLE))
    add(sx, creak(T(CREAK[1] - CREAK[0]), 0.42), ts(CREAK[0]))
    # bed
    add(sx, thud(0.3, 70, 0.12), ts(BED_SLIDE))
    add(sx, crunch(0.38, 0.6), ts(BITE))
    for b in (82.25, 82.5, 82.75):
        add(sx, crunch(0.15, 0.25), ts(b))
    add(sx, breath(1.0, 0.28), ts(EXHALE))
    return sx


def ambience():
    t = np.arange(N) / SR
    rain = fft_filter(noise(N), lambda f: bp(f, 500, 7000) * (1 / np.sqrt(np.maximum(f, 50) / 500)))
    rain = rain / np.abs(rain).max() * 0.05
    drops = np.zeros(N)
    pos = rng.integers(0, N, 900)
    k = np.arange(int(0.004 * SR))
    for p in pos:
        g = rng.uniform(0.2, 1) * np.exp(-k / 30.0) * np.sin(2 * np.pi * rng.uniform(2000, 5000) * k / SR)
        idx = (p + k) % N
        drops[idx] += g
    crack = np.zeros(N)
    pos = rng.integers(0, N, 1400)
    crack[pos] = rng.uniform(-1, 1, len(pos)) * rng.uniform(0.2, 1, len(pos)) ** 3
    crack = fft_filter(crack, lambda f: bp(f, 1000, 9000))
    crack = crack / np.abs(crack).max() * 0.06
    hiss = fft_filter(noise(N), lambda f: bp(f, 3000, 12000)) * 0.004
    return rain + drops * 0.012 + crack + hiss


def circ_smooth(x, win):
    k = np.ones(win) / win
    return np.real(np.fft.ifft(np.fft.fft(x) * np.fft.fft(k, len(x))))


def main(out):
    keys, bs, dr = music()
    keys, bs, dr = wrap(keys), wrap(bs), wrap(dr)
    # stop bar (creak): hard mute music
    gate = np.ones(N)
    a, b = ts(STOP_BAR[0]), ts(STOP_BAR[1])
    gate[a:b] = 0
    fade = int(0.01 * SR)
    gate[a - fade:a] = np.linspace(1, 0, fade)
    mus = lowpass(keys * 0.9 + bs * 0.75 + dr * 0.8, 5200)
    mus = tape_wobble(mus) * gate
    sfx = wrap(sfx_track())
    env = circ_smooth(np.abs(sfx), int(0.05 * SR))
    duck = 1 - 0.5 * np.clip(env / 0.15, 0, 1)
    duck = circ_smooth(duck, int(0.03 * SR))
    mix = mus * duck + sfx + ambience()
    stereo = np.stack([mix, mix], 1)
    # loudness to -14 LUFS, then a gentle soft limiter
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    for _ in range(3):
        lu = meter.integrated_loudness(stereo)
        stereo *= 10 ** ((-14 - lu) / 20)
        stereo = np.where(np.abs(stereo) > 0.8, np.sign(stereo) * (0.8 + 0.18 * np.tanh((np.abs(stereo) - 0.8) / 0.18)), stereo)
    print("integrated loudness: %.2f LUFS, peak %.3f" % (meter.integrated_loudness(stereo), np.abs(stereo).max()))
    pcm = np.int16(np.clip(stereo, -1, 1) * 32767)
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    main(sys.argv[1])
