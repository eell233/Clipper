"""Synthesises every sound effect for the short with numpy and writes a 60.0 s stereo WAV.

    python audio.py OUT.wav VOICE_DIR   (VOICE_DIR from voices.py)
"""
import math
import os
import sys
import wave

import numpy as np

from timeline import (TOTAL, FLASH, SHIFT, FLASH_CAPTIONS, FLASH_GLITCHES)
from timeline import (SR, DUR, CAPTIONS, TYPE_CPS, GLITCHES, ALARM_START, ALARM_END, ALARM_PERIOD,
                      QUESO_STEP, QUESO_RUN, POOF_TIMES)

N = int(SR * DUR)
rng = np.random.default_rng(2011)
OUT = np.zeros((N, 2), np.float64)


def T(d):
    return np.arange(int(d * SR)) / SR


def filt(x, lo=None, hi=None, order=4):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    m = np.ones_like(f)
    if lo:
        m *= 1 / (1 + (lo / f) ** order)
    if hi:
        m *= 1 / (1 + (f / hi) ** order)
    return np.fft.irfft(X * m, len(x))


def norm(x):
    p = np.max(np.abs(x)) + 1e-9
    return x / p


def env(n, a=0.005, r=0.05, sustain=True):
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    if nr < n:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def add(t0, sig, gain=1.0, pan=0.0, buf=None):
    buf = OUT if buf is None else buf
    i0 = int(round(t0 * SR))
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    if n <= 0:
        return
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i0:i0 + n, 0] += sig[:n] * gain * l * 1.414
    buf[i0:i0 + n, 1] += sig[:n] * gain * r * 1.414


def sweep_tone(f0, f1, d, shape="sine", log=True):
    t = T(d)
    u = t / d
    f = f0 * (f1 / f0) ** u if log else f0 + (f1 - f0) * u
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == "square":
        return np.tanh(np.sin(ph) * 4)
    if shape == "saw":
        return sum(np.sin(ph * k) / k for k in range(1, 7)) * 0.6
    return np.sin(ph)


def noise(d):
    return rng.standard_normal(int(d * SR))


def moving_band(x, f0, f1, width=1.0, chunk=2048):
    """Band-pass noise whose centre glides f0 -> f1 (overlap-add)."""
    hop = chunk // 2
    win = np.hanning(chunk)
    out = np.zeros(len(x) + chunk)
    xp = np.concatenate([x, np.zeros(chunk)])
    f = np.fft.rfftfreq(chunk, 1 / SR) + 1e-6
    nchunks = max(1, len(x) // hop)
    for i in range(nchunks):
        u = i / max(1, nchunks - 1)
        fc = f0 * (f1 / f0) ** u
        m = np.exp(-(np.log(f / fc) / width) ** 2)
        seg = np.fft.irfft(np.fft.rfft(xp[i * hop:i * hop + chunk] * win) * m, chunk)
        out[i * hop:i * hop + chunk] += seg
    return out[:len(x)]


# ---------------------------------------------------------------- sound recipes
def beep(f, d=0.16):
    t = T(d)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.tanh(4 * np.sin(2 * np.pi * f * t))
    return s * env(len(t), 0.003, 0.03)


def rumble(d):
    x = filt(noise(d), hi=140) * 3 + filt(noise(d), 150, 700) * 0.6
    return norm(x) * env(len(x), 0.08, 0.6)


def whoosh(d, f0=300, f1=3000, width=0.6):
    x = moving_band(noise(d), f0, f1, width)
    t = T(d)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5
    return norm(x) * e


def bleeps(d):
    out = np.zeros(int(d * SR))
    t = 0.0
    while t < d - 0.1:
        f = rng.choice([880, 1175, 1480, 1760, 2093, 2349])
        L = rng.choice([0.05, 0.07, 0.09])
        s = np.tanh(3 * np.sin(2 * np.pi * f * T(L))) * env(int(L * SR), 0.002, 0.015)
        i = int(t * SR)
        out[i:i + len(s)] += s[:len(out) - i]
        t += L + rng.choice([0.03, 0.08, 0.2, 0.35])
    return out


def glitch_snd(inten):
    parts = []
    for _ in range(int(4 + inten * 6)):
        g = 0.012 + rng.random() * 0.03
        f = rng.choice([180, 330, 660, 1320, 2500])
        grain = np.tanh(6 * np.sin(2 * np.pi * f * T(g))) * 0.6 + noise(g) * 0.5
        grain = np.round(grain * 4) / 4  # bit-crush
        parts.append(np.tile(grain, rng.integers(1, 4)))
    x = np.concatenate(parts)
    x = np.repeat(x[::6], 6)[:len(x)]  # sample-rate crush
    return x * env(len(x), 0.001, 0.01)


def jingle(d, density=26.0, seed=0):
    """Key jingle: many short inharmonic metallic pings, clumped like a shaken key ring."""
    r = np.random.default_rng(seed)
    out = np.zeros(int(d * SR) + SR)
    t = 0.0
    while t < d:
        clump = r.integers(2, 6)
        for _ in range(clump):
            base = r.choice([2350, 2900, 3450, 4100, 4800]) * r.uniform(0.97, 1.03)
            L = 0.22
            tt = T(L)
            ping = np.zeros_like(tt)
            for ratio, amp, tau in ((1.0, 1.0, 0.07), (2.76, 0.55, 0.045), (5.40, 0.35, 0.025), (1.52, 0.4, 0.05)):
                ping += amp * np.sin(2 * np.pi * base * ratio * tt + r.random() * 6) * np.exp(-tt / tau)
            ping[:int(0.002 * SR)] += r.standard_normal(int(0.002 * SR)) * 0.8
            i = int((t + r.random() * 0.06) * SR)
            out[i:i + len(ping)] += ping * r.uniform(0.5, 1.0)
        t += r.exponential(clump / density) + 0.04
    return out[:int(d * SR)] * 0.5


def alarm(d):
    t = T(d)
    ph = (t % ALARM_PERIOD) / ALARM_PERIOD
    f = np.where(ph < 0.6, 520 + 420 * (ph / 0.6), 520)
    s = np.cumsum(2 * np.pi * f / SR)
    tone = sum(np.sin(s * k) / k for k in range(1, 6))
    gate = np.where(ph < 0.6, 1.0, np.clip(1 - (ph - 0.6) / 0.05, 0, 1))
    return tone * gate * 0.5


def radio_click():
    c = np.zeros(int(0.03 * SR))
    c[:40] = np.linspace(1, -1, 40)
    sq = filt(noise(0.18), 500, 3200) * np.exp(-T(0.18) / 0.05)
    return np.concatenate([c, norm(sq) * 0.7])


def radio_voice(d):
    """Muffled walkie-talkie chatter: buzzy formant-ish source, syllable gated, band-limited."""
    t = T(d)
    f0 = 150 + 35 * np.sin(2 * np.pi * 2.3 * t) + 20 * np.sin(2 * np.pi * 5.1 * t)
    ph = np.cumsum(2 * np.pi * f0 / SR)
    src = sum(np.sin(ph * k) * (1 / k) for k in range(1, 14))
    syl = (0.5 + 0.5 * np.sin(2 * np.pi * 6.5 * t + np.sin(2 * np.pi * 1.7 * t) * 2)) ** 2
    x = filt(src * syl, 450, 2600) + filt(noise(d), 800, 4000) * 0.15
    crackle = (rng.random(len(t)) < 0.002) * rng.standard_normal(len(t)) * 3
    x = np.tanh(norm(x) * 2.5) + filt(crackle, 1000, 6000)
    return x * env(len(t), 0.01, 0.03)


def static_burst(d):
    x = filt(noise(d), 300, 7000)
    crack = (rng.random(len(x)) < 0.01) * rng.standard_normal(len(x)) * 4
    return norm(x + crack)


def poof():
    a = whoosh(0.4, 3500, 250, 0.8)
    b = sweep_tone(520, 110, 0.22) * np.exp(-T(0.22) / 0.08)
    out = a.copy()
    out[:len(b)] += b * 0.8
    return out


def thud(heavy=1.0):
    d = 0.35
    t = T(d)
    body = sweep_tone(85, 32, d) * np.exp(-t / (0.09 * heavy))
    knock = filt(noise(d), hi=500) * np.exp(-t / 0.02)
    bwomp = sweep_tone(110, 70, d, "saw") * np.exp(-t / 0.06) * 0.4
    return norm(body * 1.3 + norm(knock) * 0.6 + bwomp)


def pop():
    d = 0.18
    t = T(d)
    c = sweep_tone(300, 1100, 0.05)
    out = np.zeros(len(t))
    out[:len(c)] += c * np.exp(-T(0.05) / 0.02)
    out += np.sin(2 * np.pi * 620 * t) * np.exp(-t / 0.025) * 0.8
    out[:60] += np.linspace(1, 0, 60)
    return out


def waves(d):
    t = T(d)
    x = filt(noise(d), 120, 1200)
    am = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * t / 2.6 - 1.5)) ** 2
    return norm(x) * am


def splash():
    d = 0.7
    t = T(d)
    hiss = filt(noise(d), 600, 7000) * np.exp(-t / 0.18)
    low = sweep_tone(140, 50, d) * np.exp(-t / 0.08)
    return norm(norm(hiss) + low * 0.8)


def laser():
    d = 0.16
    return sweep_tone(2200, 260, d, "square") * env(int(d * SR), 0.002, 0.03)


def tick():
    d = 0.012
    return filt(noise(d), 2000, 7000) * env(int(d * SR), 0.0005, 0.008)


# ---------------------------------------------------------------- the mix
def build():
    # radio static bed under everything (same level at 0.0 and 60.0 so the loop is seamless)
    t = np.arange(N) / SR
    bed = filt(rng.standard_normal(N), 700, 5200)
    crk = (rng.random(N) < 0.0007) * rng.standard_normal(N) * 6
    bed = norm(bed) * 0.6 + filt(crk, 900, 6000)
    lvl = np.full(N, 0.06)
    lvl += np.interp(t, [19.5, 21.5, 46.6, 48.0], [0, 0.07, 0.07, 0], left=0, right=0)
    lvl[(t >= 35.0) & (t < 35.35)] = 0.0  # sharp cut when Joe's radio dies
    lvl *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.37 * t)
    OUT[:, 0] += bed * lvl
    OUT[:, 1] += np.roll(bed, 977) * lvl

    # launch-pad wind: 54-60 runs straight into 0-5 at the same level, so the loop point is seamless
    wind = filt(rng.standard_normal(N), 150, 900)
    wind = norm(wind) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 3.1) ** 2)
    wl = np.interp(t, [0, 4.8, 5.0, 53.9, 54.0, 60.0], [1, 1, 0, 0, 1, 1])
    OUT[:, 0] += wind * wl * 0.22
    OUT[:, 1] += np.roll(wind, 3001) * wl * 0.22

    # 0-5  countdown + liftoff
    add(0.0, beep(1000), 0.5)
    add(1.2, beep(1000), 0.5)
    add(2.4, beep(1500, 0.35), 0.55)
    add(2.4, rumble(3.2), 0.9)
    add(2.9, whoosh(2.4, 200, 2500), 0.35)
    # 5-12  flight
    r = rumble(7.2)
    r *= np.linspace(0.5, 0.25, len(r))
    add(4.9, r, 0.7)
    add(5.3, whoosh(1.6, 400, 1800), 0.18, -0.6)
    add(6.4, whoosh(1.6, 300, 1500), 0.18, 0.6)
    add(8.5, rumble(1.2) * np.exp(-T(1.2) / 0.3), 0.8)  # boom on REAL MISSION
    # 12-20 camera room
    add(12.05, bleeps(7.9), 0.12, 0.2)
    add(13.2, jingle(2.6, 14, seed=1), 0.25, -0.1)  # key on the monitor (quieter, through the speaker)
    add(13.6, beep(2400, 0.08), 0.25)
    for k in range(8):
        add(15.5 + k * 0.14, thud(0.4), 0.18, 0.2 + k * 0.08)
    for k in range(18):
        add(16.0 + k * (0.08 + k * 0.012), tick() * 3, 0.08 * (1 - k / 18), 0)  # chair creak-ticks
    for k in range(6):
        add(17.35 + k * 0.2, thud(0.3), 0.12, -0.5 + k * 0.08)
    # 20-30 armory
    add(20.2, radio_click(), 0.35, -0.4)
    # (Mateo's radio line is now voiced, see voices.py)
    add(22.65, radio_click(), 0.3, -0.4)
    al = alarm(ALARM_END - ALARM_START)
    al[-int(0.1 * SR):] *= np.linspace(1, 0, int(0.1 * SR))
    add(ALARM_START, al, 0.16)
    add(23.0, jingle(7.0, 30, seed=2), 0.5, 0.2)
    add(25.2, whoosh(2.2, 500, 2500, 1.0), 0.15, 0.4)
    # 30-40 montage
    add(30.45, pop() * 0.5 + 0, 0.4, 0)  # *click* of the blaster
    add(31.0, jingle(1.0, 60, seed=3), 0.55)
    add(32.0, jingle(1.0, 20, seed=4), 0.35, 0.4)
    for k, v in enumerate([1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 0]):
        if v:
            add(32.0 + k / 15, tick() * 4, 0.25)  # light relay clicks
    add(33.0, radio_click(), 0.35)
    # (Joe's radio line is now voiced, see voices.py)
    sb = static_burst(1.0)
    add(34.0, sb, 0.33)  # static ... then sharp cut at 35.0
    add(35.0, jingle(1.0, 6, seed=5), 0.18, -0.5)  # the dangling radio swaying
    add(36.0, jingle(1.0, 50, seed=6), 0.6)
    add(36.0, whoosh(1.0, 200, 1500), 0.3)
    for st in (37.1, 37.4, 37.7):
        add(st, laser(), 0.3, 0.3)
    add(37.0, jingle(1.0, 20, seed=7), 0.4, 0.5)
    add(38.0, jingle(0.6, 30, seed=8), 0.45)
    add(39.2, jingle(0.8, 15, seed=9), 0.4)
    add(39.3, beep(400, 0.25) * np.linspace(1, 0.3, int(0.25 * SR)), 0.2)
    for pt in POOF_TIMES:
        add(pt, poof(), 0.55)
    # 40-48 escape
    t0, t1 = QUESO_RUN
    k = 1
    while t0 + k * QUESO_STEP < t1:
        add(t0 + k * QUESO_STEP, thud(1.0), 0.8, 0.0)
        k += 1
    add(40.0, jingle(5.8, 24, seed=10), 0.45, -0.5)
    add(44.6, sweep_tone(200, 520, 1.1, "saw") * env(int(1.1 * SR), 0.02, 0.1), 0.1)  # squeeze strain
    add(45.7, pop(), 0.7)
    add(45.72, poof(), 0.3)
    add(45.75, thud(0.4), 0.4)  # hatch slam
    add(46.1, radio_click()[:300] * 3, 0.5)
    add(46.12, beep(880, 0.12), 0.3)
    add(46.55, rumble(1.5), 0.7)
    add(46.6, whoosh(1.4, 250, 3500), 0.55)
    # 48-54 ocean
    w = waves(6.0)
    w[:int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))
    w[-int(0.1 * SR):] *= np.linspace(1, 0, int(0.1 * SR))
    add(48.0, w, 0.5)
    add(48.0, whoosh(0.5, 2500, 600), 0.2)
    add(48.5, splash(), 0.6)
    add(50.4, filt(noise(1.5), 300, 3000) * np.sin(np.pi * T(1.5) / 1.5) ** 2 * 0.5, 0.35)
    add(51.55, whoosh(0.45, 600, 2500), 0.2)
    # 54-60 return, then lead into the opening beep
    add(54.0, rumble(5.4) * 0.2, 0.25)
    for nt in (57.0, 57.7):
        add(nt, thud(0.25), 0.15)
    ris = sweep_tone(380, 1000, 0.55) * np.linspace(0, 1, int(0.55 * SR)) ** 2
    add(60.0 - 0.55, ris, 0.3)

    # glitch stutters
    for (st, du, inten) in GLITCHES:
        add(st, glitch_snd(inten), 0.22 + 0.15 * inten, float(rng.uniform(-0.4, 0.4)))
    # typewriter ticks
    for (st, en, text, col) in CAPTIONS:
        for i, ch in enumerate(text):
            tt = st + i / TYPE_CPS
            if tt >= en:
                break
            if ch != " ":
                add(tt, tick(), 0.25, 0.3)

    return OUT.copy()


# ---------------------------------------------------------------- v2: school flashback sounds
def school_bell(d=1.1):
    t = T(d)
    s = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1180, 1.0), (2410, 0.6), (3720, 0.3)))
    return s * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 18 * t))) * env(len(t), 0.005, 0.25)


def sad_trombone():
    out = []
    for f, d in ((233, 0.38), (220, 0.38), (208, 0.38), (196, 1.0)):
        t = T(d)
        vib = 1 + (0.012 * np.sin(2 * np.pi * 5.5 * t) if d > 0.5 else 0)
        ph = np.cumsum(2 * np.pi * f * vib / SR)
        tone = sum(np.sin(ph * k) / k ** 1.1 for k in range(1, 9))
        out.append(filt(tone, 120, 1800) * env(len(t), 0.03, 0.12))
    return norm(np.concatenate(out))


def chirp():
    d = 0.09
    return sweep_tone(rng.uniform(2800, 3400), rng.uniform(4200, 5200), d) * np.sin(np.pi * T(d) / d)


def shutter():
    c = np.zeros(int(0.25 * SR))
    c[:30] = 1.0
    c[int(0.06 * SR):int(0.06 * SR) + 30] = -0.8
    c += filt(noise(0.25), 1500, 8000) * np.exp(-T(0.25) / 0.03) * 0.5
    whine = sweep_tone(1800, 7000, 0.6) * np.linspace(0.3, 0, int(0.6 * SR))
    return np.concatenate([c, np.zeros(0)]), whine


def kid_murmur(d):
    """Distant classroom chatter: several pitched, syllable-gated buzzes, heavily filtered."""
    t = T(d)
    out = np.zeros(len(t))
    for k in range(5):
        f0 = rng.uniform(230, 330) * (1 + 0.08 * np.sin(2 * np.pi * rng.uniform(1, 3) * t + k))
        ph = np.cumsum(2 * np.pi * f0 / SR)
        src = sum(np.sin(ph * h) / h for h in range(1, 8))
        gate = np.clip(np.sin(2 * np.pi * rng.uniform(3, 6) * t + rng.uniform(0, 6)), 0, 1) ** 2
        out += src * gate * rng.uniform(0.5, 1.0)
    return norm(filt(out, 300, 1600))


def flash_sfx():
    n = int(SR * (FLASH[1] - FLASH[0]))
    B = np.zeros((n, 2))
    tl = np.arange(n) / SR
    bed = filt(rng.standard_normal(n), 700, 5200)
    B[:, 0] += norm(bed) * 0.6 * 0.05
    B[:, 1] += norm(np.roll(bed, 977)) * 0.6 * 0.05
    # rewind (local 0-1.2)
    add(0.0, whoosh(1.2, 3500, 150, 0.9), 0.5, 0, B)
    add(0.0, sweep_tone(900, 120, 1.2, "saw") * env(int(1.2 * SR), 0.01, 0.2), 0.12, 0, B)
    for k in range(5):
        add(0.1 + k * 0.2, glitch_snd(0.6), 0.2, float(rng.uniform(-0.5, 0.5)), B)
    # classroom (1.2-7.0)
    add(1.2, school_bell(), 0.25, 0, B)
    m = kid_murmur(5.8)
    m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
    add(1.2, m, 0.07, 0, B)
    for k in range(5):
        add(2.0 + k * 0.33, thud(0.3), 0.15, 0.6 - k * 0.15, B)  # Queso walking in
    add(3.9, thud(0.4), 0.2, 0, B)  # sits
    # lunch (7.0-12.5)
    add(7.0, jingle(0.5, 40, seed=21) * 0.4, 0.25, 0.3, B)  # cutlery / tray clatter
    m = kid_murmur(5.5)
    add(7.0, m, 0.08, 0, B)
    for k in range(3):
        add(10.9 + k * 0.2, thud(0.25), 0.12, -0.3, B)
    add(11.5, filt(noise(1.0), 1500, 7000) * env(int(1.0 * SR), 0.1, 0.1), 0.06, -0.3, B)  # rain
    add(11.6, sad_trombone(), 0.3, -0.2, B)
    # recess (12.5-17.5)
    m = kid_murmur(5.0)
    add(12.5, m, 0.06, 0, B)
    for k in range(9):
        add(12.7 + k * 0.55 + rng.uniform(0, 0.2), chirp(), 0.12, float(rng.uniform(-0.8, 0.8)), B)
    add(12.5, filt(noise(5.0), 200, 1200) * 0.4, 0.05, 0, B)  # breeze
    # class photos (17.5, 18.7, 19.9)
    for st in (17.5, 18.7, 19.9):
        c, w = shutter()
        add(st - 0.05, c, 0.5, 0, B)
        add(st, w, 0.06, 0, B)
    for (st, du, inten) in FLASH_GLITCHES:
        if st >= FLASH[0]:
            add(st - FLASH[0], glitch_snd(inten), 0.22 + 0.15 * inten, 0, B)
    for (st, en, text, col) in FLASH_CAPTIONS:
        for i, ch in enumerate(text):
            tt = st + i / TYPE_CPS
            if tt >= en:
                break
            if ch != " ":
                add(tt - FLASH[0], tick(), 0.25, 0.3, B)
    return B


def build_v2(voice_dir):
    old = build()  # the original 60 s mission timeline
    a, b = int(FLASH[0] * SR), int(FLASH[1] * SR)
    flash = flash_sfx()
    x = np.concatenate([old[:a], flash, old[a:]])
    assert len(x) == int(TOTAL * SR), len(x)
    x -= x.mean(axis=0)
    ref = np.percentile(np.abs(x), 99.98)
    x = x / ref * 0.8
    x = np.tanh(x / 0.9) * 0.9
    # narrator + cast on top; effects and static duck ~8 dB under speech
    voice = np.load(os.path.join(voice_dir, "voice_track.npy")).astype(np.float64)
    active = np.load(os.path.join(voice_dir, "voice_active.npy")).astype(np.float64)
    voice = voice / (np.max(np.abs(voice)) + 1e-9) * 0.66
    duck = 1.0 - 0.6 * active
    x = x * duck[:, None] + voice[:, None]
    x = np.tanh(x / 0.95) * 0.95
    x *= 0.78 / np.max(np.abs(x))  # headroom for AAC overshoot
    return x


def main():
    out = sys.argv[1]
    x = build_v2(sys.argv[2])
    pk = np.max(np.abs(x))
    print(f"samples {len(x)} = {len(x) / SR:.3f}s, peak {pk:.3f} ({20 * math.log10(pk):.2f} dBFS)")
    pcm = (x * 32767).astype(np.int16)
    with wave.open(out, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


if __name__ == "__main__":
    main()
