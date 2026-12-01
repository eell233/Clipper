"""Procedural soundtrack + SFX for FOX vs FROG (no samples: everything is synthesized)."""
import numpy as np
from scipy.signal import butter, lfilter

SR = 44100
DUR = 60.0
N = int(SR * DUR)
rng = np.random.default_rng(7)


def t_(d):
    return np.arange(int(SR * d)) / SR


def bp(x, lo, hi, order=2):
    b, a = butter(order, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], "band")
    return lfilter(b, a, x)


def lp(x, f, order=2):
    b, a = butter(order, min(f / (SR / 2), 0.99), "low")
    return lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = butter(order, f / (SR / 2), "high")
    return lfilter(b, a, x)


def env(n, a=0.005, d=0.3, curve=4.0):
    tt = np.arange(n) / SR
    e = np.minimum(1, tt / max(a, 1e-4)) * np.exp(-np.maximum(0, tt - a) * curve / max(d, 1e-4))
    return e


class Mix:
    def __init__(self):
        self.L = np.zeros(N + SR * 4)
        self.R = np.zeros(N + SR * 4)

    def add(self, t, x, gain=1.0, pan=0.0):
        i = int(t * SR)
        if i < 0:
            x = x[-i:]; i = 0
        n = len(x)
        gl, gr = gain * np.sqrt((1 - pan) / 2) * 1.414, gain * np.sqrt((1 + pan) / 2) * 1.414
        self.L[i:i + n] += x * gl
        self.R[i:i + n] += x * gr


# ------------------------------------------------------------------ instruments
def taiko(big=False):
    d = 0.9 if big else 0.5
    tt = t_(d)
    f = (55 if big else 85) * (1 + 1.2 * np.exp(-tt * 30))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.002, d * 0.5, 5)
    slap = bp(rng.standard_normal(len(tt)), 200, 2500) * env(len(tt), 0.001, 0.04, 6) * 0.5
    return (body + slap) * (1.2 if big else 0.9)


def rim():
    tt = t_(0.08)
    return bp(rng.standard_normal(len(tt)), 1500, 6000) * env(len(tt), 0.0005, 0.03, 6) * 0.5


def hat():
    tt = t_(0.06)
    return hp(rng.standard_normal(len(tt)), 7000) * env(len(tt), 0.0005, 0.02, 6) * 0.25


def pluck(freq, d=0.7, bright=0.5):
    """Karplus-Strong: shamisen/koto-ish."""
    n = int(SR * d)
    p = int(SR / freq)
    buf = rng.uniform(-1, 1, p)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = (buf[i % p] + buf[(i + 1) % p]) * 0.5 * (0.994 + bright * 0.005)
    return out * env(n, 0.001, d, 3) * 0.6


def bass(freq, d):
    tt = t_(d)
    x = np.sign(np.sin(2 * np.pi * freq * tt)) * 0.5 + np.sin(2 * np.pi * freq * tt)
    return lp(x, 500) * env(len(tt), 0.005, d, 3) * 0.45


def saw(freq, d, cut=2500):
    tt = t_(d)
    x = sum(np.sin(2 * np.pi * freq * k * tt + k) / k for k in range(1, 14) if freq * k < 12000)
    x2 = sum(np.sin(2 * np.pi * freq * 1.007 * k * tt) / k for k in range(1, 14) if freq * k < 12000)
    return lp((x + x2) * 0.25, cut) * env(len(tt), 0.01, d, 2)


def pad(freqs, d):
    tt = t_(d)
    x = sum(np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.003 * tt) for f in freqs)
    a = np.minimum(1, tt / 0.6) * np.minimum(1, (d - tt) / 0.6)
    return lp(x, 1800) * a * 0.12


def noise(d):
    return rng.standard_normal(int(SR * d))


# ------------------------------------------------------------------ sfx
def whoosh(d=0.35, lo=400, hi=3000, up=True):
    x = noise(d)
    n = len(x)
    out = np.zeros(n)
    seg = 8
    for k in range(seg):
        a, b = k * n // seg, (k + 1) * n // seg
        f = lo + (hi - lo) * (k / seg if up else 1 - k / seg)
        out[a:b] = bp(x[a:b], f * 0.6, f * 1.5)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return out * e * 1.2


def clang(big=False):
    d = 1.6 if big else 0.8
    tt = t_(d)
    parts = [(1870, 1), (2730, .6), (3920, .5), (5210, .35), (1210, .5), (6800, .2)]
    x = sum(a * np.sin(2 * np.pi * f * tt + f) * np.exp(-tt * (3 + f / 1500)) for f, a in parts)
    hit = bp(noise(d), 1000, 9000) * env(len(tt), 0.0005, 0.05, 6)
    bm = np.sin(2 * np.pi * 60 * tt * (1 + np.exp(-tt * 20))) * env(len(tt), 0.001, 0.5, 4) if big else 0
    return (x * 0.5 + hit * 0.8 + bm * 1.2) * (1.2 if big else 0.8)


def boom(d=1.2):
    tt = t_(d)
    f = 45 * (1 + 2.5 * np.exp(-tt * 12))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.002, d * 0.6, 4)
    x += lp(noise(d), 800) * env(len(tt), 0.001, 0.3, 5) * 0.6
    return x * 1.3


def thud():
    tt = t_(0.6)
    f = 70 * (1 + np.exp(-tt * 25))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) + lp(noise(0.6), 400) * 0.6) * env(len(tt), 0.001, 0.25, 5)


def thunder(d=3.0):
    x = lp(noise(d), 300, 3) * 4
    tt = t_(d)
    crack = hp(noise(d), 1500) * env(len(tt), 0.002, 0.15, 6) * 0.6
    rum = np.exp(-tt * 1.2) * (0.6 + 0.4 * np.sin(tt * 9) ** 2)
    return x * rum + crack


def ting(f=3200):
    tt = t_(0.9)
    return (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt)) * env(len(tt), 0.001, 0.6, 4) * 0.35


def mixs(*xs):
    n = max(len(x) for x in xs)
    out = np.zeros(n)
    for x in xs:
        out[:len(x)] += x
    return out


def slam():
    return mixs(boom(0.9) * 0.9, clang() * 0.3, whoosh(0.2, 2000, 300, False) * 0.4)


def thwip(up=True):
    tt = t_(0.18)
    f = np.linspace(300, 1600, len(tt)) if up else np.linspace(1600, 250, len(tt))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.002, 0.15, 3) * 0.6


def boing():
    tt = t_(0.5)
    f = 220 + 120 * np.sin(tt * 40) * np.exp(-tt * 5)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.002, 0.45, 3) * 0.5


def plip():
    tt = t_(0.15)
    f = np.linspace(900, 2400, len(tt))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.001, 0.1, 4) * 0.45


def splash(d=0.5):
    tt = t_(d)
    return bp(noise(d), 600, 6000) * env(len(tt), 0.003, d * 0.6, 4) * 0.8


def click():
    tt = t_(0.12)
    return (bp(noise(0.12), 2000, 8000) * env(len(tt), 0.0003, 0.02, 6) +
            np.sin(2 * np.pi * 2400 * tt) * env(len(tt), 0.0005, 0.05, 5) * 0.4)


def tick():
    tt = t_(0.03)
    return bp(noise(0.03), 2500, 7000) * env(len(tt), 0.0003, 0.01, 6) * 0.35


def riser(d, lo=200, hi=4000):
    x = whoosh(d, lo, hi, True)
    tt = t_(d)
    tone = np.sin(2 * np.pi * np.cumsum(np.geomspace(lo / 2, hi / 4, len(tt))) / SR) * 0.15
    return (x * 0.6 + tone) * np.linspace(0.1, 1, len(tt)) ** 2


def heartbeat():
    out = np.zeros(int(SR * 0.6))
    for off, g in ((0, 1), (0.18, 0.7)):
        tt = t_(0.25)
        b = np.sin(2 * np.pi * 50 * tt) * env(len(tt), 0.003, 0.12, 4) * g
        i = int(off * SR)
        out[i:i + len(b)] += b
    return out


def snap():
    return mixs(bp(noise(0.15), 1500, 7000) * env(int(SR * 0.15), 0.0005, 0.05, 5), clang() * 0.2)


def shakuhachi(freq, d, bend=True, vib=5.5):
    """Breathy bamboo flute: pitch slides up into the note, vibrato grows, air noise on top."""
    tt = t_(d)
    f = freq * (1 - 0.06 * np.exp(-tt * 9)) if bend else np.full(len(tt), freq)
    f = f * (1 + 0.012 * np.minimum(1, tt / (d * 0.6)) * np.sin(2 * np.pi * vib * tt))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    air = bp(noise(d), freq * 0.8, freq * 3.5) * 0.35
    a = np.minimum(1, tt / 0.12) * np.minimum(1, (d - tt) / 0.25)
    a = a * (0.75 + 0.25 * np.sin(np.pi * np.clip(tt / d, 0, 1)))
    return (tone * 0.6 + air) * a * 0.5


def braam(d=2.2, root=55.0):
    """Huge low brass-like hit for the big moments."""
    tt = t_(d)
    x = np.zeros(len(tt))
    for f in (root, root * 1.5, root * 2, root * 1.006, root * 2.01):
        x += sum(np.sin(2 * np.pi * f * k * tt + k) / k for k in range(1, 18) if f * k < 6000)
    cut = 300 + 2200 * np.exp(-tt * 2.2)
    out = np.zeros(len(tt))
    seg = 16
    for k in range(seg):
        a, b = k * len(tt) // seg, (k + 1) * len(tt) // seg
        out[a:b] = lp(x[a:b], cut[a])
    out = np.tanh(out * 0.35) * env(len(tt), 0.01, d * 0.8, 2.2)
    return out * 0.9


def subdrop(d=1.5):
    tt = t_(d)
    f = 30 + 60 * np.exp(-tt * 3)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.005, d * 0.9, 2.5) * 0.9


# ------------------------------------------------------------------ score
A_MIN = [220.0, 261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33]   # A minor pentatonic-ish
BPM = 140
B = 60 / BPM


def build():
    mx = Mix()
    tk, tkb, r, h = taiko(), taiko(True), rim(), hat()

    # --- music
    # hook: hit + riser into the tilt
    mx.add(0.0, tkb, 0.9)
    mx.add(0.0, pad([110, 164.8, 220], 2.0), 1.0)
    # intro 2-10: taiko + koto motif
    motif = [0, 2, 3, 4, 3, 2, 0, 1]
    t = 2.0
    while t < 10.0:
        beat = int(round((t - 2.0) / B))
        if beat % 4 in (0, 3):
            mx.add(t, tk, 0.7, -0.2)
        if beat % 2 == 1:
            mx.add(t, r, 0.5, 0.3)
        if beat % 2 == 0:
            mx.add(t, pluck(A_MIN[motif[(beat // 2) % 8]] * 2, 0.6), 0.45, 0.25)
        if beat % 4 == 0:
            mx.add(t, bass(55, B * 3.5), 0.8)
        t += B
    mx.add(2.0, pad([110, 130.8, 164.8], 8.0), 1.0)
    # tension 10-15: drone + clock ticks + heartbeat
    mx.add(10.0, pad([55, 82.4, 110, 116.5], 5.2), 1.6)
    for k in range(int(5 / (B))):
        mx.add(10.0 + k * B, tick(), 0.8, 0.5 if k % 2 else -0.5)
    for k in range(5):
        mx.add(12.4 + k * 0.45, heartbeat(), 0.9)
    mx.add(13.8, riser(1.2, 150, 3000), 0.6)
    # fight 15-27.5 and rain 27.5-42: driving groove
    t = 15.0
    prog = [55, 55, 65.4, 49.0, 55, 55, 73.4, 61.7]
    while t < 42.0:
        beat = int(round((t - 15.0) / B))
        bar = beat // 4
        intense = t >= 27.5
        if beat % 2 == 0 or (intense and beat % 4 == 3):
            mx.add(t, tk, 0.75, -0.15)
        if beat % 4 == 2:
            mx.add(t, tkb, 0.55, 0.1)
        mx.add(t + B / 2, r, 0.35, 0.35)
        for s in range(2):
            mx.add(t + s * B / 2, h, 0.6, 0.5)
        root = prog[bar % 8]
        mx.add(t, bass(root, B / 2 * 0.9), 0.75)
        mx.add(t + B / 2, bass(root * 2 if beat % 2 else root, B / 2 * 0.9), 0.6)
        if beat % 2 == 0:
            mx.add(t, pluck(A_MIN[(beat // 2 * 3) % 8] * 2, 0.4, 0.8), 0.35, -0.3)
        if intense:
            note = A_MIN[[0, 4, 3, 5, 4, 7, 6, 4][beat % 8]] * 2
            mx.add(t, saw(note, B * 0.9, 3500), 0.12, 0.2)
        t += B
    for t0, d in ((27.5, 7.4), (34.9, 7.1)):
        mx.add(t0, pad([110, 130.8, 164.8, 196], d), 1.2)
    # breakdown 42-47
    mx.add(42.0, pad([55, 82.4, 110], 5.0), 1.8)
    for k in range(6):
        mx.add(42.2 + k * 0.75, heartbeat(), 0.8)
    # build 47-49.45: taiko roll accelerating + riser
    t = 47.0
    step = 0.25
    while t < 49.4:
        mx.add(t, tk, 0.4 + 0.5 * (t - 47) / 2.4, 0.2 if int(t * 8) % 2 else -0.2)
        t += step
        step = max(0.06, step * 0.9)
    mx.add(47.2, riser(2.25, 120, 6000), 0.9)
    # climax 49.45-52: big hits
    for k, tt in enumerate(np.arange(49.45, 52.0, B)):
        mx.add(tt, tkb if k % 2 == 0 else tk, 0.8)
        mx.add(tt, bass(55 if k < 4 else 49, B * 0.9), 0.8)
    mx.add(49.45, pad([110, 164.8, 220, 261.6], 2.6), 1.6)
    # silence 52-54.5 (rain only); comedy 54.5-57
    for k, n in enumerate([4, 3, 2, 0]):
        mx.add(55.0 + k * 0.28, pluck(A_MIN[n] * 2, 0.4), 0.4)
    # victory 57-60
    mx.add(57.0, tkb, 1.0)
    mx.add(57.0, pad([220, 277.2, 329.6, 440], 3.0), 1.8)
    for k, n in enumerate([0, 2, 4, 5, 7]):
        mx.add(57.0 + k * B / 2, pluck(A_MIN[n] * 2 * 1.122, 0.9, 0.9), 0.5)
    for k in range(4):
        mx.add(58.0 + k * B, tk, 0.7)
    mx.add(59.7, tkb, 0.9)

    # --- ink edition: flute melody + cinematic hits
    D = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0]
    for t0, n, d in ((2.3, 2, 0.9), (3.3, 3, 0.6), (4.0, 1, 1.4), (5.6, 4, 0.8), (6.5, 3, 0.5), (7.0, 2, 0.9),
                     (8.9, 5, 1.0), (10.3, 0, 2.4), (12.9, 1, 1.8), (42.3, 3, 1.4), (43.8, 2, 1.0), (44.9, 0, 2.0),
                     (54.6, 2, 0.6), (55.3, 1, 0.6), (57.15, 3, 0.5), (57.65, 4, 0.5), (58.15, 5, 1.8)):
        mx.add(t0, shakuhachi(D[n], d), 0.55, 0.15)
    for k, n in enumerate([0, 2, 3, 4, 3, 2, 3, 5, 4, 3, 2, 0]):  # rain-section lead over the groove
        mx.add(27.6 + k * 1.2, shakuhachi(D[n], 1.0, vib=6.5), 0.35, -0.15)
    for tb, root in ((0.0, 55.0), (8.12, 55.0), (16.0, 49.0), (26.05, 41.2), (49.45, 55.0), (57.0, 55.0)):
        mx.add(tb, braam(2.4, root), 0.9)
    for tb in (0.0, 16.0, 26.05, 49.45):
        mx.add(tb, subdrop(1.6), 0.9)

    # --- ambience
    wind = bp(noise(DUR), 150, 900) * (0.5 + 0.5 * np.sin(t_(DUR) * 0.7) ** 2)
    wenv = np.ones(N)
    mx.add(0.0, wind * 0.18)
    rain_n = int((DUR - 27.55) * SR)
    rainx = hp(noise(DUR - 27.55), 1200) * 0.25 + bp(noise(DUR - 27.55), 300, 1200) * 0.15
    rainx *= np.minimum(1, np.arange(rain_n) / (SR * 1.5))
    mx.add(27.55, rainx, 0.6)

    # --- sfx
    S = mx.add
    S(0.0, slam(), 0.8)
    for k in range(20):
        S(0.35 + k * 0.8 / 20, tick(), 0.9, 0.2)
    S(2.9, whoosh(1.0, 300, 1200, False), 0.5)
    S(3.95, thud(), 1.1); S(3.95, boom(0.8), 0.6)
    S(5.0, whoosh(0.3, 500, 4000), 0.7, -0.4); S(5.35, slam(), 0.6, -0.3); S(5.55, ting(3400), 0.6, -0.4)
    S(5.95, slam(), 0.6, 0.3); S(6.15, ting(2900), 0.6, 0.4)
    S(8.0, whoosh(0.15, 800, 4000), 0.7, -0.5); S(8.12, slam(), 1.0, -0.3)
    S(8.3, plip(), 0.6); S(8.42, slam(), 1.0, 0.3)
    S(11.75, bp(noise(0.3), 200, 900) * env(int(SR * 0.3), 0.05, 0.2, 3), 0.6)
    S(14.45, ting(4200), 0.6); S(14.55, whoosh(0.5, 300, 2500), 0.9)
    S(15.0, whoosh(0.9, 400, 3000), 0.8, -0.5); S(15.1, whoosh(0.9, 300, 2600), 0.8, 0.5)
    S(16.0, clang(True), 1.3)
    grind = bp(noise(3.0), 2500, 7000) * (0.5 + 0.5 * np.abs(np.sin(t_(3.0) * 37))) * 0.25
    S(17.5, grind, 0.8)
    for k in range(20):
        S(17.5 + k * 0.14, clang() * 0.15, 0.6, (k % 3 - 1) * 0.4)
    S(20.2, whoosh(0.25, 600, 2000), 0.6)
    S(20.75, whoosh(0.25, 800, 5000), 0.9, -0.3); S(21.58, clang(), 1.0, 0.3)
    S(22.3, whoosh(0.6, 500, 4000), 0.9); S(23.3, whoosh(0.25, 900, 5000), 0.9, 0.3)
    S(24.15, whoosh(0.5, 200, 2500), 0.8); S(24.15, thud(), 0.5)
    S(25.55, whoosh(0.4, 2500, 300, False), 0.9)
    S(26.05, boom(1.5), 1.2); S(26.05, bp(noise(0.8), 300, 4000) * env(int(SR * .8), .002, .4, 4), 0.7)
    S(27.65, thunder(3.0), 0.9)
    S(28.6, thwip(True), 0.9, 0.3); S(28.9, splash(0.15) * 0.6, 0.6); S(29.1, whoosh(1.0, 300, 900), 0.5)
    S(30.45, boing(), 0.8); S(30.6, plip(), 0.6); S(30.95, plip(), 0.5)
    S(32.55, whoosh(0.4, 400, 5000), 1.0); S(32.85, mixs(clang() * 0.4, whoosh(0.15, 3000, 6000)), 0.9)
    S(33.8, thwip(False), 0.9, 0.3)
    for k in range(14):
        S(35.6 + k * 0.13, thud() * 0.3, 0.6, -0.3)
    S(37.75, whoosh(0.3, 800, 4000), 0.9); S(37.85, clang(), 0.7)
    S(37.9, bp(noise(1.2), 300, 1500) * env(int(SR * 1.2), .01, .8, 2), 0.8)
    water = bp(noise(4.1), 400, 3500) * 0.3
    S(37.9, water * np.minimum(1, np.linspace(4, 0, len(water))), 0.7, -0.4)
    S(39.6, whoosh(0.8, 300, 1500), 0.7); S(40.8, clang() * 0.6, 0.6, 0.4)
    S(43.6, thunder(2.5), 0.6)
    S(46.0, thunder(2.5), 1.0)
    for k in range(10):
        S(47.0 + k * 0.145, splash(0.18), 0.5, -0.4 if k % 2 else 0.4)
    S(48.45, whoosh(0.5, 300, 3000), 0.9)
    S(49.0, whoosh(0.45, 400, 5000), 0.8)
    S(49.45, clang(True), 1.5); S(49.45, boom(1.8), 1.1)
    S(51.3, whoosh(0.6, 600, 5000), 1.0)
    S(52.25, thud(), 1.0); S(52.25, splash(0.4), 0.6)
    S(54.85, snap(), 0.9); S(55.25, clang() * 0.8, 0.9, -0.3)
    S(55.6, clang() * 0.3, 0.6, -0.5)
    S(56.15, thud(), 0.9); S(56.15, splash(0.6), 1.0)
    S(56.8, click(), 1.2, 0.3)
    S(57.0, slam(), 0.7)

    out = np.stack([mx.L[:N], mx.R[:N]], 1)
    # silence window: duck everything except rain-ish highs during the back-to-back freeze
    tt = np.arange(N) / SR
    duck = 1 - 0.85 * np.clip((tt - 52.6) / 0.2, 0, 1) * np.clip((54.4 - tt) / 0.2, 0, 1)
    out *= duck[:, None]
    out = np.tanh(out / np.max(np.abs(out)) * 1.8) * 0.9
    fade = np.clip((DUR - tt) / 0.25, 0, 1)
    return out * fade[:, None]


if __name__ == "__main__":
    import sys
    import wave
    a = build()
    path = sys.argv[1] if len(sys.argv) > 1 else "audio.wav"
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print("wrote", path)
