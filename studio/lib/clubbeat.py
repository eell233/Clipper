"""The channel's signature music: "Club Classic", an original Jersey-club-style beat (sample 11, chosen by the owner on 27 December 2026 for every video).
All synthesised with numpy: no samples, no recordings, no real voices. beat(total) returns stereo sound of that length, ready for audio.py."""
import numpy as np
from scipy.signal import butter, fftconvolve, iirpeak, lfilter, sosfilt
SR = 48000
def tt(d): return np.arange(int(d * SR)) / SR
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def lp(x, f): return sosfilt(butter(2, min(f, SR * .45), fs=SR, output="sos"), x)
def hp(x, f): return sosfilt(butter(2, f, "highpass", fs=SR, output="sos"), x)
def saw(f, d, n=14, det=(0,)):
    t = tt(d); x = 0
    for c in det: g = f * 2 ** (c / 1200); x = x + sum(np.sin(2 * np.pi * g * k * t + k * c) / k for k in range(1, n + 1) if g * k < 16000)
    return x / len(det)
def crash(r): t = tt(2.6); return lp(hp(r.standard_normal(len(t)), 3600), 11000) * np.exp(-t * 2.6) * .24
sin = lambda x: np.sin(2 * np.pi * x)
att = lambda t, a: np.clip(t / a, 0, 1)
rel = lambda t, d, r: np.clip((d - t) / r, 0, 1)
def upright(m, d): t = tt(d); f = hz(m); return np.tanh(1.5 * (sin(f * t) + .5 * sin(2 * f * t) * np.exp(-t * 5) + .25 * sin(3 * f * t) * np.exp(-t * 9))) * np.exp(-t * 2.6) * att(t, .005) * rel(t, d, .04) * .8
def b808(m, d): t = tt(d); f = hz(m); return np.tanh(2.1 * sin(np.cumsum(f * (1 + 1.2 * np.exp(-t * 45))) / SR)) * np.exp(-t * 1.9) * rel(t, d, .05) * .75
def saws(ms, d, cut=2200, det=9): return lp(sum(saw(hz(m), d, 14, (-det, 0, det)) for m in ms), cut) / len(ms) * att(tt(d), .008) * rel(tt(d), d, .05)
def clap(r): t = tt(.26); e = sum(np.where(t >= o, np.exp(-(t - o) * 130), 0) for o in (0, .011, .023)) * .55 + np.where(t >= .03, np.exp(-(t - .03) * 21), 0) * .6; return lp(hp(r.standard_normal(len(t)), 850), 6500) * e
def hat(r, o=0): d = .28 if o else .06; t = tt(d); return hp(r.standard_normal(len(t)), 7500) * np.exp(-t * (13 if o else 75)) * .5
class Mix:
    def __init__(s, bars, bpm, swing=0, seed=1): s.b = 60 / bpm; s.n = int((bars * 4 * s.b + 3) * SR); s.x = {k: np.zeros((s.n, 2)) for k in ("dry", "wet", "duck")}; s.k = []; s.sw = swing; s.r = np.random.default_rng(seed); s.bars = bars
    def at(s, q): e = q * 4 % 2; return (q + (s.sw / 4 if abs(e - 1) < .01 else 0)) * s.b       # swing pushes the off sixteenths
    def put(s, x, q, g=1., p=0., bus="wet"):
        i = int((s.at(q) + s.r.uniform(0, .004)) * SR); x = x[:max(0, s.n - i)]; o = s.x[bus]; o[i:i + len(x), 0] += x * g * (1 - max(0, p)); o[i:i + len(x), 1] += x * g * (1 + min(0, p))
        return s
    def kick(s, q, g=.9): s.put(kick(), q, g, 0, "dry"); s.k.append(s.at(q))
    def done(s, room=.03, dec=5, secs=None):
        g = np.ones(s.n); t = np.arange(s.n) / SR
        for k in s.k: g = np.minimum(g, 1 - .5 * np.exp(-np.clip(t - k, 0, 9) * 9) * (t >= k))
        ir = s.r.standard_normal((2, int(1.3 * SR))) * np.exp(-tt(1.3) * dec); w = s.x["wet"] + s.x["duck"] * g[:, None]
        w = np.stack([w[:, c] + room * lp(fftconvolve(w[:, c], ir[c])[:s.n], 5000) for c in (0, 1)], 1); y = w + s.x["dry"]
        y = np.tanh(y / (np.percentile(np.abs(y), 99.7) + 1e-9) * 1.05); y = y[:int(s.bars * 4 * s.b * SR)]; return y / np.abs(y).max() * .92

def jkick(big=1): t = tt(.24); return np.tanh(1.8 * (sin(56 * t + 5.2 * (1 - np.exp(-t * 38))) * np.exp(-t * 12) + .45 * sin(190 * t) * np.exp(-t * 48) + .35 * np.exp(-t * 330) * sin(2300 * t))) * rel(t, .24, .03) * big
def squeak(up=1): t = tt(.085); f = np.where(np.ones_like(t) > 0, 1150 + (520 if up else -380) * np.sin(np.pi * t / .085 * .9), 0); ph = np.cumsum(f) / SR; return (sin(ph) + .5 * sin(2.02 * ph) + .28 * sin(3.4 * ph)) * np.sin(np.pi * t / .085) ** .6 * (.8 + .2 * sin(95 * t)) * .6
VOW = {"ah": ((760, 1.), (1180, .7), (2600, .28)), "oh": ((480, 1.), (860, .55), (2500, .14)), "eh": ((560, 1.), (1800, .6), (2550, .3)), "ee": ((320, 1.), (2250, .5), (3000, .35)), "oo": ((340, 1.), (780, .28), (2300, .08))}
def chop(m, d, v="ah", r=None, slide=0):                        # a sung syllable, chopped
    t = tt(d); g = hz(m) * 2 ** (slide / 12 * np.exp(-t * 28)) * (1 + .005 * sin(5.8 * t) * np.clip(t / .15, 0, 1)); ph = np.cumsum(g) / SR; x = sum(np.sin(2 * np.pi * k * (ph * c + k * .07)) / k ** 1.05 for c in (.996, 1.004) for k in range(1, 26) if hz(m) * k < 9000); y = .12 * lp(x, 600)
    for f, a in VOW[v]: b, q = iirpeak(f, 5.5, fs=SR); y = y + a * lfilter(b, q, x)
    if r is not None: y = y + .05 * hp(r.standard_normal(len(t)), 3500) * np.exp(-t * 26)
    return y / (np.abs(y).max() + 1e-9) * att(t, .008) * rel(t, d, .025)
BOUNCE = (0, 1, 2, 2.75, 3.5); ROLL = (0, 1, 2, 2.75, 3, 3 + 1 / 3, 3 + 2 / 3); TRIP = (0, 2 / 3, 4 / 3, 2, 2.75, 3.5)
def club(m, b, roots, sq=.30, hats=1, bass=.62):                # drums and bass shared by the whole style
    o = b * 4; K = ROLL if b % 4 == 3 else TRIP if b % 8 == 5 else BOUNCE; k = roots[b % len(roots)]
    for i, q in enumerate(K): m.put(jkick(), o + q, .95 if q in (0, 1, 2) else .82, 0, "dry"); m.k.append(m.at(o + q)); nx = (K[i + 1] if i + 1 < len(K) else 4) - q; m.put(b808(k, min(nx, .9) * m.b), o + q, bass, 0, "duck"); m.put(upright(k + 12, min(nx, .5) * m.b), o + q, bass * .5, 0, "duck")
    for q in (1, 3): m.put(clap(m.r), o + q, .72, 0, "dry")
    for q in (2.75, 3.5): m.put(clap(m.r), o + q, .28, .25, "dry")
    if sq: [m.put(squeak(i % 2), o + q, sq, (-.35, .35)[i % 2]) for i, q in enumerate((.5, .75, 1.5, 1.75, 2.5, 3.25))]
    if hats: [m.put(hat(m.r, q == 7), o + q / 2, .32 if q % 2 else .16, .2, "dry") for q in range(8)]
    if b % 8 == 0: m.put(crash(m.r), o, .7, 0, "dry")
def fillstop(m, b):                                              # the half-bar of nothing before the hook drops back in
    if b % 8 == 7: a, z = int(m.at(b * 4 + 3.0) * SR), int(m.at(b * 4 + 4) * SR); m.x["wet"][a:z] *= .25
def notes(m, o, L, f, g, p=0.): [m.put(f(n, d, i), o + q, g, p) for i, (q, n, d) in enumerate(L)]

def club_classic(bars=16):                                      # raw and vocal: the chops are the tune
    m = Mix(bars, 138, 0, 31); RT = [45, 45, 41, 43]; V = ("ah", "ah", "eh", "oh", "ah", "ee", "oh")
    H = [(0, 69, .3), (.5, 69, .2), (.75, 72, .3), (1.5, 76, .3), (2, 74, .2), (2.5, 72, .3), (3.25, 69, .4)]; E = [(0, 69, .3), (.5, 69, .2), (.75, 72, .3), (1.5, 76, .3), (2, 79, .2), (2.5, 76, .3), (3.25, 74, .4)]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .34); L = E if b % 4 == 3 else H
        notes(m, o, L, lambda n, d, i: chop(n, d * m.b * 1.5, V[i], m.r, 2 if i in (2, 5) else 0), .62, .05)
        if b // 4 % 2: notes(m, o, L, lambda n, d, i: chop(n + 12, d * m.b * 1.2, V[i], m.r), .20, -.4)
        for q in (0, 1.5, 2.75): m.put(saws([[57, 60, 64], [57, 60, 64], [53, 57, 60], [55, 59, 62]][b % 4], .22, 2200), o + q, .34, .3, "duck")
        fillstop(m, b)
    return m.done(.03)
def beat(total):                                                 # always the exact 16 bars the owner approved; the last bar is a drum fill, so it loops cleanly
    y = club_classic(16); y = np.tile(y, (int(total * SR) // len(y) + 1, 1))[:int(total * SR)]; f = int(1.2 * SR); y[-f:] *= np.linspace(1, .08, f)[:, None]
    return y * .3667 / np.sqrt((y ** 2).mean())
