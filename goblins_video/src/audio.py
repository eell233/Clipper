"""Music bed + cartoon SFX (all synthesised with numpy) + mix + loudness normalisation.

Everything is rendered into a circular buffer exactly one video-length long, so note tails, SFX
tails and the music phrase wrap from the last sample straight into the first: the loop is seamless.
"""
import os, sys, math, json
import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as TL

SR = 48000
L = int(round(TL.DURATION * SR))
BUILD = os.path.join(HERE, '..', 'build')
rng = np.random.default_rng(1234)


def T(n):
    return np.arange(n) / SR


def env_exp(n, decay, attack=0.002):
    t = T(n)
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / decay)


def put(buf, x, t0, gain=1.0, pan=0.0):
    """Add mono x into stereo circular buffer at time t0 (seconds), wrapping around."""
    if x.ndim == 1:
        lg, rg = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        x = np.stack([x * lg * 1.414, x * rg * 1.414], 1)
    i0 = int(round(t0 * SR)) % L
    n = len(x)
    pos = 0
    while pos < n:
        a = (i0 + pos) % L
        k = min(n - pos, L - a)
        buf[a:a + k] += x[pos:pos + k] * gain
        pos += k


def lp(x, fc, order=2):
    b, a = signal.butter(order, fc / (SR / 2), 'low')
    return signal.lfilter(b, a, x)


def hp(x, fc, order=2):
    b, a = signal.butter(order, fc / (SR / 2), 'high')
    return signal.lfilter(b, a, x)


def bp(x, f1, f2, order=2):
    b, a = signal.butter(order, [f1 / (SR / 2), f2 / (SR / 2)], 'band')
    return signal.lfilter(b, a, x)


def noise(n):
    return rng.standard_normal(n)


def norm(x, peak=1.0):
    m = np.max(np.abs(x)) + 1e-9
    return x / m * peak


# ============================================================================ instruments
def pluck(freq, dur, bright=0.5, decay=0.996):
    """Karplus-Strong plucked string."""
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = (rng.random(p) * 2 - 1)
    buf = lp(buf, 1500 + 6000 * bright, 1) if p > 8 else buf
    out = np.zeros(n)
    b = buf.copy()
    idx = 0
    # vectorised-ish KS: process period blocks
    y = np.zeros(n + p)
    y[:p] = b
    for i in range(p, n + p):
        y[i] = decay * 0.5 * (y[i - p] + y[i - p + 1 if i - p + 1 < i else i - p])
    out = y[p:]
    out *= np.minimum(1, np.linspace(1.6, 0, n) ** 0.4)
    return out


_pluck_cache = {}


def pluck_c(freq, dur, bright=0.5, decay=0.996):
    key = (round(freq, 2), dur, bright, decay)
    if key not in _pluck_cache:
        _pluck_cache[key] = pluck(freq, dur, bright, decay)
    return _pluck_cache[key]


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def thump(dur=0.35, f0=120, f1=50, nz=0.3):
    n = int(dur * SR)
    t = T(n)
    f = f1 + (f0 - f1) * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t * 9) + nz * lp(noise(n), 900) * np.exp(-t * 40)
    return x


def jingle(dur=0.18):
    n = int(dur * SR)
    t = T(n)
    return hp(noise(n), 6000) * np.exp(-t * 28)


def shaker(dur=0.06):
    n = int(dur * SR)
    t = T(n)
    return bp(noise(n), 5000, 12000) * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2


# ============================================================================ music
def music():
    bars = max(4, int(round(TL.DURATION / 2.05 / 4)) * 4)  # multiple of 4 bars
    bar = TL.DURATION / bars
    beat = bar / 4
    bpm = 60 / beat
    print(f'music: {bars} bars, {bpm:.2f} bpm (exact loop)')
    buf = np.zeros((L, 2))
    # D mixolydian folk progression: D | C | G | A
    prog = [(62, [62, 66, 69]), (60, [60, 64, 67]), (55, [55, 59, 62]), (57, [57, 61, 64])]
    scale = [62, 64, 66, 67, 69, 71, 72, 74, 76, 78, 79, 81]
    mel_rng = np.random.default_rng(7)
    # two melodic phrases (4 bars each), alternate A A' B A ...
    phrases = []
    for ph in range(2):
        notes = []
        for b in range(4):
            root, chord = prog[b]
            pattern = [0, 1, 2, 3, 4, 5, 6, 7]
            for s in range(8):
                if mel_rng.random() < (0.25 if s % 2 else 0.08):
                    continue
                if s in (0, 4):
                    m = chord[mel_rng.integers(0, 3)] + 12
                else:
                    m = scale[mel_rng.integers(2, 10)]
                notes.append((b * 4 + s * 0.5, m, 0.5))
        phrases.append(notes)
    order = [0, 0, 1, 0, 0, 1, 0, 1, 0, 0]
    for cyc in range(bars // 4):
        t_c = cyc * 4 * bar
        # bass on 1 and 3 (+ walking pickup)
        for b in range(4):
            root, chord = prog[b]
            tb = t_c + b * bar
            put(buf, pluck_c(mtof(root - 24), 1.0, 0.3, 0.995), tb, 0.55, -0.1)
            put(buf, pluck_c(mtof(root - 24 + 7), 0.8, 0.3, 0.995), tb + 2 * beat, 0.42, -0.1)
            # lute arpeggio 8ths
            arp = [chord[0], chord[1], chord[2], chord[1] + 12, chord[2], chord[1], chord[0] + 12, chord[2]]
            for s, m in enumerate(arp):
                put(buf, pluck_c(mtof(m - 12), 0.7, 0.6, 0.993), tb + s * beat / 2, 0.22 + 0.06 * (s % 2 == 0), 0.35)
            # percussion: frame drum on 1 & 3 (+ the "and" of 4), tambourine on 2 & 4, shaker 8ths
            for k in (0, 2):
                put(buf, thump(0.35, 110, 55, 0.2), tb + k * beat, 0.5)
            put(buf, thump(0.25, 140, 70, 0.3), tb + 3.5 * beat, 0.25)
            for k in (1, 3):
                put(buf, jingle(0.2), tb + k * beat, 0.12, 0.3)
            for s in range(8):
                put(buf, shaker(), tb + s * beat / 2, 0.05 + 0.03 * (s % 2), -0.3)
        # melody (mandolin-like double pluck)
        for (pos, m, d) in phrases[order[cyc % len(order)]]:
            tn = t_c + pos * beat
            x = pluck_c(mtof(m), 0.6, 0.85, 0.992)
            put(buf, x, tn, 0.26, -0.25)
            put(buf, x, tn + 0.012, 0.12, 0.25)
    return buf


# ============================================================================ SFX
def bell(f0=520, dur=3.0):
    n = int(dur * SR); t = T(n)
    parts = [(0.5, 1.0, 1.2), (1.0, 0.8, 2.5), (1.19, 0.6, 1.8), (1.56, 0.4, 1.4), (2.0, 0.5, 1.2),
             (2.51, 0.3, 0.9), (2.66, 0.25, 0.8), (3.01, 0.2, 0.6), (4.07, 0.12, 0.4)]
    x = sum(a * np.sin(2 * np.pi * f0 * r * t + rng.random() * 6) * np.exp(-t / d) for r, a, d in parts)
    x += 0.4 * hp(noise(n), 3000) * np.exp(-t * 60)
    return norm(x)


def pan_dong(f0=310):
    n = int(1.0 * SR); t = T(n)
    x = sum(a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t / d) for r, a, d in
            [(1, 1, 0.35), (2.76, 0.6, 0.22), (5.4, 0.35, 0.12), (8.9, 0.2, 0.06)])
    x += 0.3 * bp(noise(n), 1500, 6000) * np.exp(-t * 80)
    return norm(x)


def boing(f0=180, dur=0.7):
    n = int(dur * SR); t = T(n)
    f = f0 * (1 + 0.6 * np.exp(-t * 6) * np.sin(2 * np.pi * 14 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 4.5) * np.clip(t / 0.005, 0, 1)


def wood_thunk(f0=140):
    n = int(0.45 * SR); t = T(n)
    f = 60 + f0 * np.exp(-t * 25)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    x += 0.7 * bp(noise(n), 300, 2500) * np.exp(-t * 45)
    return norm(x)


def bonk():
    a = wood_thunk(170)
    b = boing(220, 0.7)
    n = max(len(a), len(b))
    x = np.zeros(n); x[:len(a)] += a; x[:len(b)] += 0.55 * b
    return norm(x)


def boom(f0=70, dur=1.3):
    n = int(dur * SR); t = T(n)
    f = 32 + f0 * np.exp(-t * 7)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    x += 0.6 * lp(noise(n), 260, 2) * np.exp(-t * 4)
    x = np.tanh(2.2 * x)
    return norm(x)


def whoosh(dur=0.45, f_lo=400, f_hi=4000, up=True):
    n = int(dur * SR); t = T(n)
    nz = noise(n)
    out = np.zeros(n)
    hop = 256
    for i in range(0, n, hop):
        k = i / n
        fc = f_lo * (f_hi / f_lo) ** (k if up else 1 - k)
        seg_ = nz[max(0, i - 2048):i + hop]
        y = bp(seg_, max(60, fc * 0.6), min(SR / 2 - 100, fc * 1.4))[-hop:]
        out[i:i + len(y)] = y[:min(hop, n - i)]
    return norm(out * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5)


def pop(f0=500):
    n = int(0.09 * SR); t = T(n)
    f = f0 * (1 + 4 * t / 0.09)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)


def ting(f0=2600, dur=0.6):
    n = int(dur * SR); t = T(n)
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-t * 7) + 0.4 * np.sin(2 * np.pi * f0 * 2.7 * t) * np.exp(-t * 12)
    return norm(x)


def twinkle(f0=1800):
    out = np.zeros(int(0.7 * SR))
    for k, r in enumerate([1, 1.25, 1.5, 2.0]):
        x = ting(f0 * r, 0.5)
        i = int(k * 0.05 * SR)
        out[i:i + len(x)] += x[:len(out) - i] * (0.8 ** k)
    return norm(out)


def squeak_voice(f0, dur, glide=1.0, vib=8.0, nasal=True):
    """Little goblin voice syllable: buzzy pulse through formants."""
    n = int(dur * SR); t = T(n)
    f = f0 * (1 + (glide - 1) * t / dur) * (1 + 0.04 * np.sin(2 * np.pi * vib * t))
    ph = np.cumsum(f) / SR
    saw = 2 * (ph % 1.0) - 1
    x = bp(saw, 900, 3200) + (0.5 * bp(saw, 2500, 4500) if nasal else 0)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.6
    return x * e


def chatter(dur=2.0, voices=14, f_lo=500, f_hi=1100, rate=7, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR))
    for v in range(voices):
        t = r.uniform(0, 0.15)
        while t < dur - 0.05:
            sd = r.uniform(0.05, 0.16)
            f0 = r.uniform(f_lo, f_hi)
            x = squeak_voice(f0, sd, r.uniform(0.7, 1.5), r.uniform(5, 12))
            i = int(t * SR)
            k = min(len(x), len(out) - i)
            out[i:i + k] += x[:k] * r.uniform(0.4, 1.0)
            t += sd + r.uniform(0.01, 1.0 / rate)
    out *= np.minimum(1, np.minimum(T(len(out)) / 0.08, (dur - T(len(out))) / 0.15 + 0.0))
    return norm(np.clip(out, -50, 50))


def screech(dur=1.2, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR))
    for v in range(6):
        f0 = r.uniform(900, 1500)
        x = squeak_voice(f0, dur * r.uniform(0.6, 1.0), r.uniform(0.6, 0.9), 11)
        out[:len(x)] += x
    return norm(out)


def footsteps(dur, rate=9, f=900, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR))
    t = 0
    while t < dur:
        n = int(0.05 * SR)
        x = bp(noise(n), f * 0.5, f * 2) * np.exp(-T(n) * 70)
        i = int(t * SR)
        k = min(n, len(out) - i)
        if k > 0:
            out[i:i + k] += x[:k] * r.uniform(0.5, 1)
        t += 1 / rate * r.uniform(0.6, 1.4)
    return norm(out)


def gallop(dur, rate=2.5, muffled=False):
    out = np.zeros(int(dur * SR))
    pat = [0.0, 0.11, 0.2, 0.31]
    t = 0
    while t < dur:
        for k, p in enumerate(pat):
            tt = t + p / (rate / 2.5)
            n = int(0.07 * SR)
            x = bp(noise(n), 500, 2500) * np.exp(-T(n) * 55) + 0.6 * np.sin(2 * np.pi * 180 * T(n)) * np.exp(-T(n) * 40)
            i = int(tt * SR)
            kk = min(n, len(out) - i)
            if kk > 0:
                out[i:i + kk] += x[:kk] * (1.0 if k in (0, 2) else 0.7)
        t += 1 / rate
    if muffled:
        out = bp(out, 300, 2500)
    return norm(out)


def cheer(dur=1.6, voices=18, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int(dur * SR))
    for v in range(voices):
        f0 = r.uniform(140, 330)
        st = r.uniform(0, 0.2)
        d = dur - st - r.uniform(0, 0.3)
        n = int(d * SR); t = T(n)
        f = f0 * (1 + 0.25 * np.sin(np.pi * t / d)) * (1 + 0.02 * np.sin(2 * np.pi * 6 * t))
        saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1
        vow = bp(saw, 600, 1300) + 0.6 * bp(saw, 1800, 2800)
        e = np.minimum(1, t / 0.06) * np.minimum(1, (d - t) / 0.3)
        i = int(st * SR)
        out[i:i + n] += vow * e * r.uniform(0.5, 1)
    # claps
    for k in range(int(dur * 14)):
        n = int(0.03 * SR)
        x = bp(noise(n), 1000, 5000) * np.exp(-T(n) * 120)
        i = int(r.uniform(0, dur - 0.05) * SR)
        out[i:i + n] += x * 1.5
    out += 0.3 * lp(noise(len(out)), 2500) * np.minimum(1, T(len(out)) / 0.1) * np.minimum(1, (dur - T(len(out))) / 0.4)
    return norm(out)


def rumble(dur=2.0, rise=True):
    n = int(dur * SR); t = T(n)
    x = lp(noise(n), 120, 3) * 3 + 0.3 * lp(noise(n), 500, 2) * (np.abs(np.sin(t * 23)) > 0.7)
    e = (t / dur) ** 0.7 if rise else np.exp(-t * 2)
    return norm(x * e * np.minimum(1, (dur - t) / 0.25))


def tom(f0=95):
    n = int(0.7 * SR); t = T(n)
    f = f0 * (1 + 0.6 * np.exp(-t * 30))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) + 0.25 * bp(noise(n), 200, 1200) * np.exp(-t * 35)
    return norm(np.tanh(1.5 * x))


def brass_stab(notes, dur=0.5):
    n = int(dur * SR); t = T(n)
    out = np.zeros(n)
    for m in notes:
        f = mtof(m)
        saw = 2 * ((f * t) % 1.0) - 1 + 2 * ((f * 1.004 * t) % 1.0) - 1
        out += saw
    e = np.minimum(1, t / 0.02) * np.exp(-t * 3) * np.minimum(1, (dur - t) / 0.05)
    return norm(lp(out, 2500, 2) * e)


def news_sting():
    out = np.zeros(int(1.4 * SR))
    for k, (ch, st) in enumerate([([62, 69, 74], 0.0), ([62, 69, 74], 0.16), ([65, 72, 77], 0.32)]):
        x = brass_stab(ch, 0.5 if k < 2 else 1.0)
        i = int(st * SR)
        out[i:i + len(x)] += x
    return norm(out)


def fanfare():
    out = np.zeros(int(1.4 * SR))
    for (ch, st, d) in [([67, 74], 0.0, 0.18), ([67, 74], 0.2, 0.18), ([72, 79], 0.4, 0.8)]:
        x = brass_stab(ch, d)
        i = int(st * SR)
        out[i:i + len(x)] += x
    return norm(out)


def doom_hit():
    out = np.zeros(int(1.6 * SR))
    for (ch, st, d) in [([38, 45, 50], 0.0, 0.3), ([38, 45, 50], 0.34, 0.3), ([37, 44, 49], 0.7, 0.9)]:
        x = brass_stab(ch, d)
        i = int(st * SR)
        out[i:i + len(x)] += x
    b = boom(55, 1.2)
    i = int(0.7 * SR)
    out[i:i + len(b)] += 0.6 * b[:len(out) - i]
    return norm(out)


def yawn(dur=1.4):
    n = int(dur * SR); t = T(n)
    f = 85 * (1 + 0.5 * np.sin(np.pi * t / dur))
    saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1
    form = np.zeros(n)
    hop = 512
    for i in range(0, n, hop):
        k = i / n
        f1 = 500 + 300 * math.sin(math.pi * k)
        y = bp(saw[max(0, i - 2048):i + hop], f1 * 0.7, f1 * 1.5)[-hop:]
        form[i:i + len(y)] = y[:min(hop, n - i)]
    return norm(form * np.sin(np.pi * t / dur) ** 0.8)


def cricket(dur=1.0):
    n = int(dur * SR); t = T(n)
    car = np.sin(2 * np.pi * 4300 * t)
    gate = (np.sin(2 * np.pi * 30 * t) > 0) * ((t % 0.33) < 0.15)
    return norm(car * gate * 0.8)


def creak(dur=0.6):
    n = int(dur * SR); t = T(n)
    f = 300 + 200 * np.sin(2 * np.pi * 1.5 * t)
    pulses = (np.sin(2 * np.pi * np.cumsum(f) / SR) > 0.95).astype(float)
    return norm(bp(pulses, 400, 3000) * np.sin(np.pi * t / dur))


def rooster():
    out = np.zeros(int(1.3 * SR))
    segs = [(0.0, 0.14, 700, 900), (0.16, 0.12, 900, 1000), (0.3, 0.14, 1000, 1100), (0.46, 0.6, 1150, 800)]
    for st, d, f0, f1 in segs:
        n = int(d * SR); t = T(n)
        f = f0 + (f1 - f0) * t / d
        saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1
        x = bp(saw, 800, 2600) + 0.5 * bp(saw, 2600, 4200)
        x *= np.sin(np.pi * t / d) ** 0.5
        i = int(st * SR)
        out[i:i + n] += x
    return norm(out)


def tweet():
    out = np.zeros(int(0.5 * SR))
    for k in range(2):
        n = int(0.09 * SR); t = T(n)
        f = 3000 + 1500 * t / 0.09
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.09)
        i = int(k * 0.15 * SR)
        out[i:i + n] += x
    return out


def crackle(dur):
    n = int(dur * SR)
    out = np.zeros(n)
    for k in range(int(dur * 25)):
        i = rng.integers(0, n - 500)
        out[i:i + 400] += hp(noise(400), 2000) * np.exp(-T(400) * 200) * rng.uniform(0.3, 1)
    return norm(out)


# ============================================================================ event list
def sfx_events():
    S = TL.SHOT_BY_NAME
    E = []  # (time, sound array, gain, pan)
    lw = TL.wt

    def at(shot, local_t):
        return S[shot]['t0'] + local_t

    # heads pop
    for k in range(7):
        E.append((at('heads_pop', 0.03 + k * 0.07 + 0.12), pop(rng.uniform(400, 700)), 0.35, rng.uniform(-0.5, 0.5)))
    E.append((at('heads_pop', 0.35), chatter(0.9, 6, 900, 1500, 9, seed=1), 0.16, 0.0))
    # tower: ladder patter, bell clangs
    E.append((at('tower_bell', 0.0), footsteps(lw(2, 4) - S['tower_bell']['t0'] - 0.3, 14, 700, 2), 0.25, 0))
    for tc in (lw(2, 4), lw(2, 7)):
        E.append((tc, bell(520), 0.55, -0.15))
    # goblin ear: distant bell echoes + ear flicks + evil giggle
    for te in (0.15, 0.75, 1.35):
        E.append((at('goblin_ear', te - 0.05), lp(bell(520), 1800), 0.12, 0.4))
        E.append((at('goblin_ear', te), boing(600, 0.25), 0.12, 0.2))
    th = lw(3, 4)
    E.append((th, ting(1400, 0.4), 0.18, 0))
    E.append((th + 0.35, chatter(0.7, 2, 700, 900, 10, seed=3), 0.18, 0))
    # horde
    E.append((at('horde_wide', 0.0), chatter(2.1, 26, 500, 1300, 8, seed=4), 0.32, 0))
    E.append((at('horde_wide', 0.1), screech(1.2, seed=5), 0.12, 0))
    E.append((at('horde_wide', 0.0), footsteps(2.0, 40, 600, 6), 0.22, 0))
    # plank
    tY = lw(4, 9)
    E.append((tY - 0.75, creak(0.7), 0.22, -0.2))
    E.append((tY, pop(300), 0.4, -0.2))
    E.append((tY, wood_thunk(260), 0.3, -0.2))
    # gate
    tg, tb = lw(5, 4), lw(5, 5)
    E.append((tg - 0.32, whoosh(0.3, 300, 1500), 0.18, 0))
    E.append((tg, wood_thunk(110), 0.55, 0))
    E.append((tb - 1.0, footsteps(1.0, 11, 1000, 7), 0.22, 0.2))
    E.append((tb, bonk(), 0.75, 0))
    E.append((tb + 0.55, tweet(), 0.12, 0.3))
    E.append((tb + 1.0, tweet(), 0.1, -0.3))
    # climb over
    E.append((at('climb_deadpan', 0.0), chatter(1.6, 12, 800, 1400, 9, seed=8), 0.22, 0))
    E.append((at('climb_deadpan', 0.0), footsteps(1.6, 24, 700, 9), 0.18, 0))
    # knights
    E.append((at('knights_gallop', 0.0), fanfare(), 0.32, 0))
    E.append((at('knights_gallop', 0.0), gallop(S['knights_gallop']['dur'] + 0.2, 2.6) *
              np.linspace(0.4, 1.0, int((S['knights_gallop']['dur'] + 0.2) * SR)), 0.42, 0))
    tsw = lw(8, 3)
    E.append((tsw - 0.4, whoosh(0.35, 2000, 9000), 0.18, 0.2))
    E.append((tsw - 0.05, ting(3200, 0.8), 0.25, 0.3))
    dst = S['horses_stolen']['dur']
    E.append((at('horses_stolen', 0.0), gallop(dst, 2.7) * np.linspace(1.0, 0.15, int(dst * SR)), 0.35, 0))
    E.append((at('horses_stolen', 0.1), chatter(1.0, 3, 900, 1300, 8, seed=10), 0.2, 0.3))
    E.append((at('horses_stolen', 0.95), cricket(0.9), 0.08, 0.6))
    # TV
    E.append((at('tv_wide', 0.0), news_sting(), 0.32, 0))
    tvd = S['tv_wide']['dur'] + S['tv_close']['dur']
    E.append((at('tv_wide', 0.3), gallop(tvd - 0.3, 2.6, muffled=True), 0.12, 0))
    # bigger + stomps
    E.append((lw(10, 4) - 0.12, whoosh(0.18, 800, 5000), 0.25, 0))
    E.append((lw(10, 4), thump(0.4, 150, 60, 0.4), 0.4, 0))
    for k in range(3):
        E.append((lw(10, 6 + k), boom(80, 1.0), 0.5, 0))
    # hill + giant
    E.append((at('hill_opens', 0.0), rumble(S['hill_opens']['dur'] + 0.4), 0.5, 0))
    E.append((at('giant_rises', 0.0), rumble(S['giant_rises']['dur'] + 0.3, rise=False), 0.5, 0))
    E.append((at('giant_rises', 0.25), yawn(1.3), 0.45, 0))
    # kick
    tk, tgo = lw(12, 1), lw(12, 4)
    E.append((tk - 0.25, whoosh(0.4, 200, 3000), 0.45, 0))
    E.append((tk, boom(110, 0.6), 0.35, 0))
    E.append((tk + 0.05, screech(1.4, seed=12) * np.linspace(1, 0.1, int(1.4 * SR)), 0.18, 0))
    for i in range(12):
        E.append((tgo + i * 0.025, twinkle(1600 + 90 * i), 0.07, rng.uniform(-0.6, 0.6)))
    # king
    w0 = TL.local('king_low', 13, 2) - 0.42
    E.append((at('king_low', w0), whoosh(0.35, 300, 6000), 0.4, 0))
    E.append((lw(13, 2) - 0.05, doom_hit(), 0.42, 0))
    E.append((lw(13, 8), ting(2400, 0.35), 0.18, 0))
    E.append((lw(13, 9), thump(0.6, 90, 40, 0.5), 0.45, 0))
    E.append((lw(13, 9), brass_stab([38, 45, 50, 57], 0.7), 0.3, 0))
    # grandma
    E.append((lw(14, 2) - 0.05, ting(3000, 0.9), 0.28, 0.2))
    E.append((lw(14, 6), ting(2100, 0.25), 0.25, -0.1))
    E.append((lw(14, 6) + 0.02, ting(2900, 0.2), 0.12, -0.1))
    # charge
    E.append((at('charge_track', 0.0), cheer(S['charge_track']['dur'] + S['epic_wide']['dur'], 22, 13), 0.3, 0))
    E.append((at('charge_track', 0.0), footsteps(3.2, 22, 500, 14), 0.2, 0))
    E.append((lw(15, 5), pan_dong(310), 0.38, -0.3))
    E.append((lw(15, 6), whoosh(0.25, 1500, 6000), 0.18, 0.3))
    E.append((lw(15, 8), pan_dong(260), 0.38, 0.3))
    for n in range(4):
        E.append((at('epic_wide', n / 1.3 / 2), boom(60, 0.8), 0.22, 0))
    # flee
    E.append((at('goblins_flee', 0.0), screech(1.4, seed=15), 0.18, 0))
    E.append((at('goblins_flee', 0.0), chatter(1.4, 16, 900, 1600, 10, seed=16), 0.18, 0))
    E.append((at('goblins_flee', 0.35), boing(500, 0.4), 0.12, 0))
    # saved + party
    E.append((at('saved_cheer', 0.0), cheer(1.6, 24, 17), 0.38, 0))
    E.append((at('saved_cheer', 0.1), pan_dong(330), 0.3, -0.4))
    E.append((at('saved_cheer', 0.55), pan_dong(280), 0.28, 0.4))
    E.append((at('party_night', 0.0), cheer(S['party_night']['dur'], 14, 18), 0.18, 0))
    E.append((at('party_night', 0.0), crackle(S['party_night']['dur'] + 0.2), 0.12, 0))
    # morning
    E.append((at('wake_up', 0.0), rooster(), 0.22, 0.3))
    E.append((at('wake_up', 0.45), yawn(0.8), 0.18, 0))
    # forest drums: continue through the last shot right up to the loop point (tails wrap into the hook)
    for b in TL.drum_beats(S['drums_forest']['t0'], TL.DURATION):
        E.append((b, tom(92 if (round((b - S['drums_forest']['t0']) * 100) % 100) < 30 else 120), 0.45, 0))
    return E


# ============================================================================ mix
def compressor(x, thr_db=-20, ratio=3.0, att=0.005, rel=0.12):
    env = np.abs(x)
    a1 = math.exp(-1 / (att * SR)); r1 = math.exp(-1 / (rel * SR))
    e = signal.lfilter([1 - r1], [1, -r1], env)
    db = 20 * np.log10(e + 1e-9)
    over = np.maximum(0, db - thr_db)
    g = 10 ** (-(over - over / ratio) / 20)
    return x * g


def limiter_circular(x, ceiling=0.89, rel=0.08):
    pad = int(0.5 * SR)
    xx = np.concatenate([x[-pad:], x, x[:pad]])
    peak = np.max(np.abs(xx), axis=1)
    # look-ahead 3 ms via max filter, then smooth release
    la = int(0.003 * SR)
    from scipy.ndimage import maximum_filter1d
    pk = maximum_filter1d(peak, size=2 * la + 1)
    need = np.minimum(1.0, ceiling / (pk + 1e-9))
    r = math.exp(-1 / (rel * SR))
    g = need.copy()
    # release smoothing (forward), attack instantaneous thanks to look-ahead
    for i in range(1, len(g)):
        g[i] = min(need[i], r * g[i - 1] + (1 - r) * need[i])
    out = xx * g[:, None]
    return out[pad:pad + len(x)]


def main():
    meter = pyln.Meter(SR)
    voice, vsr = sf.read(os.path.join(BUILD, 'voice.wav'), dtype='float64')
    assert vsr == SR
    voice = np.pad(voice, (0, max(0, L - len(voice))))[:L]
    voice = hp(voice, 80)
    voice = compressor(voice, -22, 2.5)
    vs = np.stack([voice, voice], 1)
    vs *= 10 ** ((-16 - meter.integrated_loudness(vs)) / 20)
    mus = music()
    mus *= 10 ** ((-24 - meter.integrated_loudness(mus)) / 20)   # bed sits well under the voice
    sfx = np.zeros((L, 2))
    for (t0, x, g, pan) in sfx_events():
        put(sfx, np.asarray(x, float), t0, g, pan)
    sfx *= 10 ** ((-19 - meter.integrated_loudness(sfx)) / 20)
    mix = vs + mus + sfx
    lufs = meter.integrated_loudness(mix)
    mix *= 10 ** ((-14 - lufs) / 20)
    mix = limiter_circular(mix, 0.89)
    lufs2 = meter.integrated_loudness(mix)
    mix *= 10 ** ((-14 - lufs2) / 20)
    mix = limiter_circular(mix, 0.891)
    print('voice LUFS', round(meter.integrated_loudness(vs), 1), 'music', round(meter.integrated_loudness(mus), 1),
          'sfx', round(meter.integrated_loudness(sfx), 1), 'final', round(meter.integrated_loudness(mix), 2),
          'peak dB', round(20 * np.log10(np.max(np.abs(mix))), 2))
    sf.write(os.path.join(BUILD, 'mix.wav'), mix.astype(np.float32), SR, subtype='FLOAT')
    sf.write(os.path.join(BUILD, 'music.wav'), mus.astype(np.float32), SR, subtype='FLOAT')
    jump = np.abs(mix[0] - mix[-1]).max()
    print('wrap discontinuity (sample delta):', round(float(jump), 4), ' typical delta:',
          round(float(np.median(np.abs(np.diff(mix[:, 0])))), 4))


if __name__ == '__main__':
    main()
