"""Original procedural soundtrack: synthwave music bed + synthesized SFX + voiceover, ducked and
normalised to -14 LUFS (integrated) with a -1 dBTP true-peak limiter. Output: build/mix.wav (48 kHz stereo)."""
import os, sys
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy.signal import butter, sosfilt, resample_poly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timing import DUR, SC, BUILD, sfx_events, CUTS
from overlay import caption_pop_times

SR = 48000
N = int(DUR * SR)
rng = np.random.default_rng(42)


def t_(d): return np.arange(int(d * SR)) / SR
def env_exp(d, tau): return np.exp(-t_(d) / tau)
def bp(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], "band", fs=SR, output="sos"), x)
def lp(x, f, order=2): return sosfilt(butter(order, f, "low", fs=SR, output="sos"), x)
def hp(x, f, order=2): return sosfilt(butter(order, f, "high", fs=SR, output="sos"), x)
def note(m): return 440.0 * 2 ** ((m - 69) / 12)


def place(buf, x, t0, gain=1.0, pan=0.0):
    """mono or stereo x into stereo buf at t0 (s)."""
    i = int(t0 * SR)
    if i >= len(buf): return
    if x.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        x = np.stack([x * l * 1.414, x * r * 1.414], 1)
    j = min(len(buf), i + len(x))
    if i < 0: x = x[-i:]; i = 0
    buf[i:j] += x[: j - i] * gain


# ------------------------------------------------------------------ SFX
def sfx_whoosh(d=0.55):
    n = rng.normal(size=int(d * SR)); t = t_(d)
    out = np.zeros_like(n)
    # sweep a band-pass by processing in short blocks
    blk = 1024
    for k in range(0, len(n), blk):
        u = k / len(n); fc = 300 + 3200 * np.sin(np.pi * u) ** 2
        out[k:k + blk] = bp(n[max(0, k - 2048):k + blk], fc * 0.6, min(fc * 1.6, 20000))[-len(n[k:k + blk]):]
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    m = out * e
    pan = np.linspace(-0.8, 0.8, len(m))
    return np.stack([m * np.cos((pan + 1) * np.pi / 4), m * np.sin((pan + 1) * np.pi / 4)], 1) * 1.6


def sfx_impact():
    t = t_(1.0)
    f = 40 + 80 * np.exp(-t / 0.08)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.35)
    click = hp(rng.normal(size=len(t)), 2000) * np.exp(-t / 0.01)
    return boom * 0.9 + click * 0.25


def sfx_slice():
    d = 0.22; t = t_(d)
    n = hp(rng.normal(size=len(t)), 2500) * np.exp(-((t - 0.03) / 0.04) ** 2)
    ring = np.sin(2 * np.pi * (3100 + 600 * rng.random()) * t) * np.exp(-t / 0.05) * 0.25
    return (n * 0.6 + ring)


def sfx_blip():
    d = 0.09; t = t_(d)
    f = rng.choice([880, 1046.5, 1318.5, 1568, 1760, 2093])
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sign(np.sin(2 * np.pi * f * t))
    return x * np.exp(-t / 0.025) * 0.4


def sfx_zap():
    d = 0.32; t = t_(d)
    mod = np.cumsum(rng.normal(0, 1, len(t))) * 0.02
    car = np.sin(2 * np.pi * 700 * t + 6 * np.sin(2 * np.pi * 37 * t) + mod * 8)
    crack = bp(rng.normal(size=len(t)), 1500, 7000) * (rng.random(len(t)) < 0.05)
    x = (car * 0.5 + crack * 2.0) * np.exp(-t / 0.08)
    return bp(x, 300, 9000) * 0.8


def sfx_rise(d):
    t = t_(d)
    f = 180 * (8 ** (t / d))
    ph = 2 * np.pi * np.cumsum(f) / SR
    saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
    x = lp(saw, 4000) * (t / d) ** 1.5
    sh = np.sin(ph * 2.01) * 0.3 * (t / d) ** 2
    return (x * 0.35 + sh) * np.minimum(1, (d - t) / 0.03 + 0.0)


def sfx_pop():
    d = 0.08; t = t_(d)
    f = 900 * np.exp(-t / 0.015) + 300
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.02)
    return x * 0.5


def sfx_ding():
    d = 2.2; t = t_(d); f0 = 1318.5
    x = sum(a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t / tau)
            for r, a, tau in [(1, 1.0, 0.9), (2.0, 0.4, 0.5), (2.76, 0.35, 0.35), (5.4, 0.15, 0.15), (0.5, 0.3, 1.2)])
    return x * 0.35 * np.minimum(1, t / 0.002)


# ------------------------------------------------------------------ music (original, 124 BPM, A minor)
BPM = 124.0
BEAT = 60 / BPM
PROG = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]  # Am F C G


def saw(f, t, det=0.0):
    ph = f * (1 + det) * t
    return 2 * (ph % 1) - 1


def music():
    out = np.zeros((N + SR, 2))
    nbeats = int(DUR / BEAT) + 2
    # section energy: 0 hook intro? -> keep energetic all the way, breakdown during compare intro, outro fades
    drop = SC["connectome"]["start"]
    calm = (SC["simulation"]["start"], SC["simulation"]["start"] + 3.3)
    kick = None
    t = t_(0.35); f = 45 + 110 * np.exp(-t / 0.03)
    kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    clap_t = t_(0.2); clap = bp(rng.normal(size=len(clap_t)), 900, 4000) * np.exp(-clap_t / 0.06)
    hat_t = t_(0.05); hat = hp(rng.normal(size=len(hat_t)), 7000) * np.exp(-hat_t / 0.012)
    for b in range(nbeats):
        tb = b * BEAT
        if tb > DUR: break
        in_calm = calm[0] <= tb < calm[1]
        if not in_calm:
            place(out, kick, tb, 0.9)
        if b % 2 == 1 and not in_calm:
            place(out, clap, tb, 0.35, 0.1)
        for s in range(4 if tb >= drop else 2):
            sub = s * BEAT / (4 if tb >= drop else 2)
            place(out, hat, tb + sub, 0.16 if s % 2 else 0.1, 0.35)
    # crash at the drop
    ct = t_(2.0); crash = hp(rng.normal(size=len(ct)), 5000) * np.exp(-ct / 0.7)
    place(out, np.stack([crash, np.roll(crash, 300)], 1), drop, 0.18)
    # bass, pads, arp per bar
    bar = 4 * BEAT
    for k in range(int(DUR / bar) + 1):
        t0 = k * bar
        root, chord = PROG[k % 4]
        # pad
        tp = t_(bar)
        pad = sum(saw(note(m), tp, d) for m in chord for d in (-0.004, 0.004))
        padL = lp(pad, 1400) * 0.06; padR = lp(sum(saw(note(m), tp + 0.011, d) for m in chord for d in (-0.003, 0.005)), 1400) * 0.06
        fade = np.minimum(1, np.minimum(tp / 0.05, (bar - tp) / 0.05))
        place(out, np.stack([padL * fade, padR * fade], 1), t0, 1.0)
        # bass: offbeat 8ths
        for e in range(8):
            te = t0 + e * BEAT / 2
            tt = t_(BEAT / 2 * 0.9)
            bs = lp(saw(note(root - 12), tt), 600 + 500 * (e % 2)) * np.exp(-tt / 0.12)
            place(out, bs, te, 0.28 if e % 2 else 0.18)
        # arp (16ths) after the hook
        if t0 >= SC["scale"]["start"] - 0.5:
            seq = [chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[1] + 24]
            for s in range(16):
                ts = t0 + s * BEAT / 4
                tt = t_(BEAT / 4)
                m = seq[s % 4]
                pl = (np.sign(np.sin(2 * np.pi * note(m) * tt)) * 0.5 + np.sin(2 * np.pi * note(m) * tt)) * np.exp(-tt / 0.05)
                place(out, lp(pl, 3500), ts, 0.05, -0.5 if s % 2 else 0.5)
    out = out[:N]
    # sidechain pump from the kick
    tt = np.arange(N) / SR
    ph = (tt % BEAT) / BEAT
    pump = 0.55 + 0.45 * np.minimum(1, ph / 0.35)
    out[:, :] *= pump[:, None] ** 0.6
    # fade out at the very end
    fo = np.clip((DUR - tt) / 1.6, 0, 1)
    out *= fo[:, None]
    return out


def limiter(x, ceiling_db=-1.0, look=0.004, rel=0.08):
    c = 10 ** (ceiling_db / 20)
    up = resample_poly(x, 4, 1, axis=0)
    pk = np.abs(up).max(1).reshape(-1, 4).max(1)[: len(x)]
    if len(pk) < len(x): pk = np.pad(pk, (0, len(x) - len(pk)))
    w = int(look * SR)
    from scipy.ndimage import maximum_filter1d
    pkw = maximum_filter1d(pk, size=2 * w + 1)
    g = np.minimum(1.0, c / np.maximum(pkw, 1e-9))
    # smooth: instant attack (already looked-ahead), exponential release
    a = np.exp(-1 / (rel * SR))
    gs = g.copy()
    for i in range(1, len(gs)):
        if gs[i] > gs[i - 1]: gs[i] = a * gs[i - 1] + (1 - a) * gs[i]
    return x * gs[:, None]


def main():
    vo, sr = sf.read(os.path.join(BUILD, "vo.wav")); assert sr == SR
    vo = vo[:N] if len(vo) >= N else np.pad(vo, (0, N - len(vo)))
    # gentle voice EQ: high-pass rumble, presence lift
    vo = hp(vo, 90) + 0.25 * bp(vo, 2500, 6000)
    voice = np.stack([vo, vo], 1)

    mus = music()
    # ducking from voice envelope
    env = np.sqrt(np.maximum(lp(vo ** 2, 6), 0))
    env = np.clip(env / (env.max() * 0.25), 0, 1)
    duck = 1 - 0.62 * env
    mus *= duck[:, None]

    fx = np.zeros((N + SR * 3, 2))
    for kind, t0, g in sfx_events():
        if kind == "whoosh": place(fx, sfx_whoosh(), t0, 0.32 * g)
        elif kind == "impact": place(fx, sfx_impact(), t0, 0.55 * g)
        elif kind == "slice": place(fx, sfx_slice(), t0, 0.42 * g, rng.uniform(-0.6, 0.6))
        elif kind == "blip": place(fx, sfx_blip(), t0, 0.38 * g, rng.uniform(-0.5, 0.5))
        elif kind == "zap": place(fx, sfx_zap(), t0, 0.3 * g, rng.uniform(-0.4, 0.4))
        elif kind == "rise": place(fx, sfx_rise(g), t0, 0.22)
        elif kind == "ding": place(fx, sfx_ding(), t0, 0.55 * g)
    for t0 in caption_pop_times():
        place(fx, sfx_pop(), t0, 0.16, rng.uniform(-0.2, 0.2))
    fx = fx[:N]

    mix = voice * 1.0 + mus * 0.36 + fx * 0.6
    meter = pyln.Meter(SR)
    for _ in range(3):
        L = meter.integrated_loudness(mix)
        mix *= 10 ** ((-14.0 - L) / 20)
        mix = limiter(mix, -1.0)
    L = meter.integrated_loudness(mix)
    tp = 20 * np.log10(np.abs(resample_poly(mix, 4, 1, axis=0)).max())
    print(f"integrated {L:.2f} LUFS, true peak {tp:.2f} dBTP")
    sf.write(os.path.join(BUILD, "mix.wav"), mix.astype(np.float32), SR, subtype="FLOAT")
    # stems for checking
    sf.write(os.path.join(BUILD, "music.wav"), (mus * 0.36).astype(np.float32), SR, subtype="FLOAT")
    sf.write(os.path.join(BUILD, "sfx.wav"), (fx * 0.6).astype(np.float32), SR, subtype="FLOAT")


if __name__ == "__main__":
    main()
