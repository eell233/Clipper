"""All sound generated with numpy: music bed + synthesized SFX (no voice). Writes a 16-bit stereo WAV."""
import math
import wave

import numpy as np

from scenes import SFX, DURATION, M1, M2, T_RESPAWN1, T_RECAP, T_QUAKE_END, T_JOLT, T_SUMMIT

SR = 44100
N = int(DURATION * SR)
rng = np.random.default_rng(7)


def tt(d):
    return np.arange(int(d * SR)) / SR


def env_exp(d, k):
    return np.exp(-tt(d) * k)


def adsr(n, a=0.01, r=0.05):
    e = np.ones(n)
    na, nr = max(1, min(n // 2, int(a * SR))), max(1, min(n // 2, int(r * SR)))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def noise(d):
    return rng.standard_normal(int(d * SR))


def fft_filter(x, lo=0.0, hi=None, soft=0.15):
    n = len(x)
    if n == 0:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    m = np.ones_like(f)
    if lo > 0:
        m *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        m *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, n)


def sweep_noise(d, f0, f1, bw=0.5):
    """Band-passed noise whose centre sweeps f0->f1 (overlap-add)."""
    n = int(d * SR)
    out = np.zeros(n + 4096)
    hop, win = 1024, 2048
    w = np.hanning(win)
    src = rng.standard_normal(n + 4096)
    for i in range(0, n, hop):
        k = i / max(1, n)
        fc = f0 * (f1 / f0) ** k
        seg_ = src[i:i + win] * w
        out[i:i + win] += fft_filter(seg_, fc * (1 - bw), fc * (1 + bw))
    return out[:n]


def sine_sweep(d, f0, f1, curve="exp"):
    t = tt(d)
    if curve == "exp":
        f = f0 * (f1 / f0) ** (t / d)
    else:
        f = f0 + (f1 - f0) * t / d
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def saw(f, d, nh=12):
    t = tt(d)
    y = np.zeros_like(t)
    for k in range(1, nh + 1):
        if f * k > 15000:
            break
        y += np.sin(2 * np.pi * f * k * t) / k
    return y * 0.6


def square(f, d, nh=9):
    t = tt(d)
    y = np.zeros_like(t)
    for k in range(1, 2 * nh, 2):
        if f * k > 15000:
            break
        y += np.sin(2 * np.pi * f * k * t) / k
    return y * 0.8


def norm(x, p=1.0):
    m = np.max(np.abs(x)) or 1
    return x / m * p


# ----------------------------------------------------------------- SFX library
def s_pop(pitch=1.0, **_):
    d = 0.07
    return sine_sweep(d, 520 * pitch, 1400 * pitch) * env_exp(d, 45) * 0.8


def s_blip(pitch=1.0, **_):
    d = 0.12
    y = sine_sweep(d, 700 * pitch, 1500 * pitch) * env_exp(d, 30)
    y += 0.3 * square(1050 * pitch, d, 3) * env_exp(d, 50)
    return y * 0.7


def s_whoosh(d=0.45, **_):
    y = sweep_noise(d, 250, 3500, 0.6)
    e = np.sin(np.pi * np.linspace(0, 1, len(y))) ** 2
    return norm(y * e, 0.8)


def s_whoosh_small(**_):
    return s_whoosh(0.22) * 0.6


def s_impact(**_):
    d = 0.9
    t = tt(d)
    boom = np.sin(2 * np.pi * np.cumsum(40 + 120 * np.exp(-t * 25)) / SR) * env_exp(d, 5)
    n = fft_filter(noise(d), 0, 2500) * env_exp(d, 14)
    return norm(boom + 0.5 * norm(n), 1.0)


def s_impact_small(**_):
    return s_impact()[:int(0.35 * SR)] * env_exp(0.35, 6)[:int(0.35 * SR)] * 0.7


def s_slam(**_):
    y = s_impact()
    sh = sweep_noise(0.5, 4000, 9000, 0.3) * env_exp(0.5, 8)
    y[:len(sh)] += norm(sh, 0.35)
    return y


def s_thud(**_):
    d = 0.3
    return (sine_sweep(d, 110, 45) * env_exp(d, 14) + 0.3 * fft_filter(noise(d), 0, 600) * env_exp(d, 30)) * 0.9


def s_ding(**_):
    d = 1.0
    t = tt(d)
    y = np.sin(2 * np.pi * 1568 * t) + 0.45 * np.sin(2 * np.pi * 3136 * t) * np.exp(-t * 3) + \
        0.2 * np.sin(2 * np.pi * 4704 * t) * np.exp(-t * 5)
    return y * env_exp(d, 4.5) * 0.6


def s_buzzer(**_):
    d = 0.6
    y = square(116, d, 12) + square(122, d, 12)
    y = np.tanh(y * 2) * adsr(len(y), 0.005, 0.05)
    return y * 0.55


def s_sparkle(**_):
    d = 0.9
    y = np.zeros(int(d * SR))
    for i in range(9):
        st = int(i * 0.07 * SR)
        f = 2400 + 300 * ((i * 5) % 7)
        dd = 0.25
        y[st:st + int(dd * SR)] += np.sin(2 * np.pi * f * tt(dd)) * env_exp(dd, 18)
    return y * 0.35


def chord_tone(freqs, d, nh=10, a=0.02, r=0.2):
    y = sum(saw(f, d, nh) for f in freqs)
    return y * adsr(len(y), a, r) / len(freqs)


def s_sting(**_):
    notes = [523.25, 659.25, 783.99]
    y = np.zeros(int(1.6 * SR))
    for i, f in enumerate(notes):
        st = int(i * 0.09 * SR)
        tone = chord_tone([f, f * 1.003], 0.18, 10)
        y[st:st + len(tone)] += tone
    fin = chord_tone([523.25, 659.25, 783.99, 1046.5], 1.2, 10, 0.01, 0.5) * env_exp(1.2, 1.5)
    st = int(0.3 * SR)
    y[st:st + len(fin)] += fin * 1.3
    y += s_sparkle()[:len(y)] if len(s_sparkle()) >= len(y) else np.pad(s_sparkle(), (0, len(y) - len(s_sparkle())))
    return norm(y, 0.9)


def s_round_sting(**_):
    d = 1.6
    t = tt(d)
    y = s_impact()
    y = np.pad(y, (0, len(t) - len(y)))
    gong = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((86, 1), (141, 0.6), (229, 0.4), (377, 0.25))) * env_exp(d, 2.2)
    shing = sweep_noise(d, 3000, 9000, 0.25) * env_exp(d, 4)
    stab = chord_tone([110, 164.8, 220], d, 14, 0.005, 0.4) * env_exp(d, 2.5)
    return norm(y + 0.6 * gong + 0.25 * norm(shing) + 0.6 * stab, 1.0)


def s_boing(**_):
    d = 0.6
    t = tt(d)
    f = 220 + 260 * t / d + 90 * np.sin(2 * np.pi * 18 * t) * np.exp(-t * 4)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(d, 4) * 0.8


def s_slide_up(**_):
    return sine_sweep(0.5, 450, 1500) * adsr(int(0.5 * SR), 0.03, 0.1) * 0.5


def s_slide_down(**_):
    return sine_sweep(0.6, 1500, 380) * adsr(int(0.6 * SR), 0.03, 0.1) * 0.5


def s_squawk(**_):
    out = np.zeros(int(0.8 * SR))
    for st, d in ((0.0, 0.3), (0.36, 0.38)):
        t = tt(d)
        fc = 1100 - 500 * t / d
        mod = np.sin(2 * np.pi * np.cumsum(fc * 0.5) / SR) * 3.5
        y = np.sin(2 * np.pi * np.cumsum(fc) / SR + mod)
        y += 0.3 * fft_filter(noise(d), 1500, 5000)
        y *= np.sin(np.pi * t / d) ** 0.5 * (0.7 + 0.3 * np.sin(2 * np.pi * 35 * t))
        i = int(st * SR)
        out[i:i + len(y)] += y
    return norm(np.tanh(out * 1.5), 0.7)


def s_snatch(**_):
    return s_whoosh(0.2) * 0.8 + np.pad(s_pop(0.6), (0, int(0.2 * SR) - len(s_pop(0.6))))


def s_fish_flop(**_):
    d = 0.18
    y = np.zeros(int(d * SR))
    for st in (0.0, 0.07):
        dd = 0.06
        n = fft_filter(noise(dd), 200, 1800) * env_exp(dd, 60)
        th = np.sin(2 * np.pi * 180 * tt(dd)) * env_exp(dd, 50)
        i = int(st * SR)
        y[i:i + len(n)] += n * 0.6 + th
    return y * 0.8


def s_steps(dur=1.0, **_):
    y = np.zeros(int(dur * SR) + 4000)
    k = 0
    tpos = 0.0
    while tpos < dur:
        dd = 0.04
        n = fft_filter(noise(dd), 150, 1500) * env_exp(dd, 90)
        i = int(tpos * SR)
        y[i:i + len(n)] += n * (0.8 if k % 2 else 1.0)
        tpos += 0.13
        k += 1
    return y[:int(dur * SR)] * 0.7


def s_gulp(**_):
    a = sine_sweep(0.12, 240, 110) * env_exp(0.12, 15)
    b = sine_sweep(0.08, 300, 700) * env_exp(0.08, 25)
    return np.concatenate([a, np.zeros(int(0.03 * SR)), b]) * 0.7


def s_sweat(**_):
    return sine_sweep(0.1, 1800, 900) * env_exp(0.1, 25) * 0.4


def s_headshake(**_):
    y = np.zeros(int(0.45 * SR))
    for i in range(4):
        w = s_whoosh(0.1) * 0.5
        st = int(i * 0.1 * SR)
        y[st:st + len(w)] += w
    return y


def s_thought(**_):
    y = np.zeros(int(0.5 * SR))
    for i, f in enumerate((880, 1175, 1568)):
        p = np.sin(2 * np.pi * f * tt(0.25)) * env_exp(0.25, 12)
        st = int(i * 0.08 * SR)
        y[st:st + len(p)] += p
    return y * 0.4


def s_drain(dur=1.7, **_):
    d = dur
    t = tt(d)
    base = sweep_noise(d, 1200, 180, 0.5)
    base = norm(base) * (0.3 + 0.7 * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 0.7)
    gurg = np.zeros_like(t)
    nb = int(d * 28)
    for i in range(nb):
        st = rng.uniform(0, d - 0.06)
        f0 = rng.uniform(250, 700)
        dd = rng.uniform(0.03, 0.07)
        b = sine_sweep(dd, f0, f0 * 2.2) * env_exp(dd, 40)
        j = int(st * SR)
        gurg[j:j + len(b)] += b
    suck = sine_sweep(d, 160, 55) * 0.5 * np.clip(t / d * 2, 0, 1)
    y = 0.55 * base + 0.35 * gurg + 0.35 * suck
    y *= adsr(len(y), 0.15, 0.25)
    return y


def s_roar(dur=7.0, **_):
    d = dur
    t = tt(d)
    w = noise(d)
    brown = np.cumsum(w)
    brown = fft_filter(brown, 25, 380)
    brown = norm(brown)
    hiss = norm(fft_filter(noise(d), 900, 4000)) * 0.25
    rum = np.sin(2 * np.pi * 48 * t) * 0.3 * (1 + 0.4 * np.sin(2 * np.pi * 0.7 * t))
    grow = (t / d) ** 1.4
    y = (brown + hiss * (0.3 + grow) + rum) * (0.15 + 0.85 * grow)
    return y * adsr(len(y), 0.3, 0.4) * 0.9


def s_wave_rise(**_):
    d = 0.8
    return norm(sweep_noise(d, 300, 2000, 0.6)) * np.sin(np.pi * np.linspace(0, 1, int(d * SR))) * 0.8


def s_crash(**_):
    d = 2.2
    t = tt(d)
    n = noise(d)
    lo = norm(fft_filter(n, 30, 900)) * env_exp(d, 1.6)
    hi = norm(fft_filter(noise(d), 1500, 7000)) * env_exp(d, 3.0) * 0.5
    thump = np.sin(2 * np.pi * np.cumsum(35 + 60 * np.exp(-t * 10)) / SR) * env_exp(d, 3)
    y = lo + hi + thump
    y[:int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
    return norm(y, 1.0)


def s_rumble(dur=3.0, **_):
    d = dur
    t = tt(d)
    brown = norm(fft_filter(np.cumsum(noise(d)), 20, 140))
    am = 0.6 + 0.4 * np.interp(t, np.linspace(0, d, int(d * 6) + 2), rng.uniform(0, 1, int(d * 6) + 2))
    sub = np.sin(2 * np.pi * 36 * t) * 0.6 + np.sin(2 * np.pi * 52 * t) * 0.3
    y = (brown + sub) * am
    return y * adsr(len(y), 0.03, 0.4) * 0.9


def s_rattle(dur=2.0, **_):
    d = dur
    y = np.zeros(int(d * SR))
    nclick = int(d * 26)
    for _ in range(nclick):
        st = rng.uniform(0, d - 0.04)
        f = rng.uniform(1400, 4200)
        dd = 0.03
        c = np.sin(2 * np.pi * f * tt(dd)) * env_exp(dd, 120) * rng.uniform(0.4, 1)
        c += fft_filter(noise(dd), 2000, 8000) * env_exp(dd, 150) * 0.3
        j = int(st * SR)
        y[j:j + len(c)] += c
    return y * adsr(len(y), 0.02, 0.3) * 0.6


def s_alert(**_):
    """Emergency-alert-like dual tone (853 Hz + 960 Hz), pulsed."""
    d = 2.0
    t = tt(d)
    y = np.sin(2 * np.pi * 853 * t) + np.sin(2 * np.pi * 960 * t)
    gate = ((t % 0.5) < 0.38).astype(float)
    gate = np.convolve(gate, np.ones(200) / 200, mode="same")
    return y * gate * 0.35


def s_scratch(**_):
    d = 0.4
    t = tt(d)
    f = 320 + 260 * np.sin(2 * np.pi * 7 * t) * np.exp(-t * 2)
    y = saw(1, d)  # placeholder shape
    ph = np.cumsum(f) / SR
    y = 2 * (ph % 1) - 1
    y = fft_filter(y, 100, 3000) + 0.4 * fft_filter(noise(d), 800, 5000) * (0.5 + 0.5 * np.sin(2 * np.pi * 7 * t))
    return norm(y * adsr(len(y), 0.005, 0.06), 0.7)


def s_hum(dur=3.0, **_):
    d = dur
    t = tt(d)
    y = np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 55.6 * t) + 0.35 * np.sin(2 * np.pi * 110.3 * t) + \
        0.15 * np.sin(2 * np.pi * 82.4 * t)
    y *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.8 * t)
    y += 0.08 * norm(fft_filter(noise(d), 100, 400))
    return y * adsr(len(y), 0.25, 0.6) * 0.45


def s_bass_drop(**_):
    d = 1.8
    t = tt(d)
    f = 30 + 140 * np.exp(-t * 3.5)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR)
    y = np.tanh(y * 2.2) * env_exp(d, 1.4)
    y += s_impact()[:len(y)] * 0.5 if len(s_impact()) >= len(y) else 0
    return norm(y, 1.0)


def s_crack(**_):
    d = 0.6
    y = np.zeros(int(d * SR))
    for i in range(14):
        st = rng.uniform(0, 0.25) if i > 2 else 0.0
        dd = rng.uniform(0.01, 0.04)
        c = fft_filter(noise(dd), 2500, 12000) * env_exp(dd, 120)
        j = int(st * SR)
        y[j:j + len(c)] += c * rng.uniform(0.5, 1.2)
    for i in range(6):
        f = rng.uniform(3000, 6500)
        dd = 0.35
        st = rng.uniform(0.05, 0.25)
        tink = np.sin(2 * np.pi * f * tt(dd)) * env_exp(dd, 14) * 0.3
        j = int(st * SR)
        y[j:j + len(tink)] += tink[:len(y) - j]
    return norm(y, 0.9)


def s_shatter(**_):
    y = s_crack()
    lo = fft_filter(noise(0.6), 300, 2000) * env_exp(0.6, 9) * 0.4
    return norm(y + lo, 0.9)


def s_shard(**_):
    return s_crack()[:int(0.3 * SR)] * 0.6


def s_shrink(**_):
    return sine_sweep(0.35, 900, 250) * adsr(int(0.35 * SR), 0.01, 0.05) * 0.4


def s_grip(**_):
    return np.concatenate([s_thud()[:int(0.15 * SR)] * 0.6, s_pop(0.8)])


def s_trombone(**_):
    notes = [(293.66, 0.38), (277.18, 0.38), (261.63, 0.38), (246.94, 1.15)]
    out = []
    for i, (f, d) in enumerate(notes):
        t = tt(d)
        vib = 1 + (0.025 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.3, 0, 1) if i == 3 else 0)
        ph = np.cumsum(f * vib) / SR
        y = np.zeros_like(t)
        bright = np.clip(t / 0.08, 0, 1) * (1 - 0.5 * t / d)
        for k in range(1, 14):
            y += np.sin(2 * np.pi * k * ph) / k ** (1.0 + 1.2 * (1 - bright))
        y *= adsr(len(y), 0.03, 0.08 if i < 3 else 0.35)
        out.append(y)
    return norm(np.concatenate(out), 0.8)


def s_beep(pitch=1.0, **_):
    d = 0.08
    return square(1000 * pitch, d, 4) * adsr(int(d * SR), 0.003, 0.02) * 0.35


def s_respawn(**_):
    d = 0.6
    y = sine_sweep(d, 300, 1800) * adsr(int(d * SR), 0.01, 0.1) * 0.4
    ch = s_ding()[:int(d * SR)]
    return y + np.pad(ch, (0, len(y) - len(ch))) * 0.6


LIB = {k[2:]: v for k, v in globals().items() if k.startswith("s_")}


# ----------------------------------------------------------------- music
CHORDS = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62), (53, 57, 60), (52, 56, 59)]  # Am F C G F E


def midi(m):
    return 440 * 2 ** ((m - 69) / 12)


def music_level(t):
    """0 silent, 1 light, 2 groove, 3 drive, 4 swell, 5 soft pad (heaven)."""
    if t < 0.9:
        return 1
    if t < 3.0:
        return 2
    if t < 4.3:
        return 0
    if t < 12.7:
        return 2
    if t < 14.6:
        return 3
    if t < 16.15:
        return 2
    if t < T_SUMMIT:
        return 3
    if t < M1:
        return 4
    if t < 31.5:
        return 0
    if t < T_JOLT:
        return 1
    if t < 40.3:
        return 2
    if t < T_QUAKE_END:
        return 3
    if t < T_QUAKE_END + 0.25:
        return 0
    if t < M2:
        return 4
    if t < T_RECAP:
        return 0
    if t < 56.0:
        return 5
    if t < 57.2:
        return 0
    return 1


def place(buf, y, t0, gain=1.0, wrap=True):
    i0 = int(round(t0 * SR))
    n = len(y)
    if wrap:
        idx = (np.arange(n) + i0) % N
        np.add.at(buf, idx, y * gain)
    else:
        a = max(0, i0)
        b = min(N, i0 + n)
        if b > a:
            buf[a:b] += y[a - i0:b - i0] * gain


def kick():
    d = 0.3
    t = tt(d)
    return np.sin(2 * np.pi * np.cumsum(45 + 110 * np.exp(-t * 30)) / SR) * env_exp(d, 9)


def snare():
    d = 0.2
    return (fft_filter(noise(d), 900, 8000) * 0.7 + 0.5 * np.sin(2 * np.pi * 190 * tt(d))) * env_exp(d, 22)


def hat(open_=False):
    d = 0.18 if open_ else 0.045
    return fft_filter(noise(d), 6000, 15000) * env_exp(d, 18 if open_ else 80) * 0.5


def build_music():
    buf = np.zeros(N)
    K, S, Hh, Ho = kick(), snare(), hat(), hat(True)
    step = 0.125  # 16ths at 120 bpm
    nsteps = int(DURATION / step)
    cache = {}
    for i in range(nsteps):
        t0 = i * step
        lv = music_level(t0 + 0.01)
        if lv == 0:
            continue
        bar = int(t0 // 2.0)
        ch = CHORDS[bar % len(CHORDS)]
        s16 = i % 16
        # drums
        if lv in (2, 3, 4):
            if s16 in (0, 8) or (lv >= 3 and s16 in (6, 10, 14)):
                place(buf, K, t0, 0.9)
            if s16 in (4, 12):
                place(buf, S, t0, 0.55)
            if lv >= 3 and s16 in (15,) and bar % 2 == 1:
                place(buf, S, t0, 0.35)
        if lv in (1, 2, 3, 4):
            if s16 % 2 == 0:
                place(buf, Hh, t0, 0.35 if s16 % 4 else 0.5)
            elif lv >= 3:
                place(buf, Hh, t0, 0.22)
            if lv == 1 and s16 == 0:
                place(buf, K, t0, 0.5)
        # bass (8ths)
        if lv in (1, 2, 3, 4) and s16 % 2 == 0:
            root = ch[0] - 24
            if lv >= 3 and s16 % 4 == 2:
                root += 12
            key = ("b", root)
            if key not in cache:
                y = saw(midi(root), 0.24, 8)
                y = fft_filter(y, 0, 900) * adsr(len(y), 0.005, 0.06)
                cache[key] = y
            place(buf, cache[key], t0, 0.5 if lv >= 2 else 0.35)
        # arp lead
        if lv in (3, 4):
            note = ch[[0, 1, 2, 1][s16 % 4]] + 12 + (12 if s16 >= 8 else 0)
            key = ("a", note)
            if key not in cache:
                y = square(midi(note), 0.11, 5) * env_exp(0.11, 16)
                cache[key] = y
            place(buf, cache[key], t0, 0.16)
        # pads
        if lv in (4, 5) and s16 == 0:
            key = ("p", bar % len(CHORDS), lv)
            if key not in cache:
                fr = [midi(n + 12) for n in ch] + [midi(n + 12) * 1.004 for n in ch]
                y = chord_tone(fr, 2.0, 8, 0.25 if lv == 5 else 0.05, 0.4)
                cache[key] = fft_filter(y, 0, 2500)
            place(buf, cache[key], t0, 0.8 if lv == 5 else 0.3)
        if lv == 5 and s16 % 4 == 0:
            note = ch[(s16 // 4) % 3] + 24
            y = np.sin(2 * np.pi * midi(note) * tt(0.4)) * env_exp(0.4, 6)
            place(buf, y, t0, 0.4)
    # swells: crash + riser into survival moments
    for ts in (T_SUMMIT, T_QUAKE_END + 0.25):
        cr = fft_filter(noise(2.0), 3000, 14000) * env_exp(2.0, 2.2)
        place(buf, cr, ts, 0.35)
        rs = sweep_noise(1.0, 300, 4000, 0.4) * np.linspace(0, 1, SR) ** 2
        place(buf, rs, ts - 1.0, 0.25)
    # hard cut before each Mogger reveal (silence)
    for a, b in ((M1, T_RESPAWN1 + 0.4), (M2, T_RECAP)):
        ia, ib = int(a * SR), int(b * SR)
        fade = int(0.02 * SR)
        buf[ia - fade:ia] *= np.linspace(1, 0, fade)
        buf[ia:ib] = 0
    return buf


def build_sfx():
    buf = np.zeros(N)
    for (t0, name, gain, kw) in SFX:
        fn = LIB[name]
        y = fn(**kw)
        place(buf, y, t0, gain, wrap=True)
    return buf


def build(path):
    music = build_music()
    fx = build_sfx()
    mix = music * 0.55 + fx * 0.9
    # soft limiter, then peak-normalize to -1 dBFS
    mix = mix / (np.percentile(np.abs(mix), 99.9) + 1e-9)
    mix = np.tanh(mix * 0.9)
    mix = mix / np.max(np.abs(mix)) * 0.89
    # tiny stereo width: delayed copy on right channel
    L = mix
    R = np.roll(mix, 12) * 0.98 + mix * 0.02
    st = np.stack([L, R], 1)
    pcm = (st * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return mix


if __name__ == "__main__":
    import sys
    m = build(sys.argv[1] if len(sys.argv) > 1 else "audio.wav")
    print("peak", np.max(np.abs(m)))
