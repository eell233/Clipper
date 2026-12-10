"""Sound effects (split bloops, riser, explosion, re-form pings), all synthesised with numpy.

The lo-fi beat code (build_music, vinyl, tape_stop) is kept but no longer mixed in.

Everything is rendered into a *circular* 60 s buffer (note tails wrap around to the
start) and every modulation has an integer number of cycles per 60 s, and the global
low-pass is done with an FFT (which is circular too). So the loop has no seam at all.
"""
import numpy as np

SR = 48000
LOOP = 60.0
N = int(SR * LOOP)
BPM = 80
BEAT = 60.0 / BPM            # 0.75 s
BAR = 4 * BEAT               # 3 s  -> 20 bars = 60 s
SWING = 0.62                 # swung 8ths
TAU = 2 * np.pi
T_BOOM = 52.0

rng = np.random.default_rng(2024)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(buf, t0, sig, pan=0.0):
    """Add a mono signal into a stereo circular buffer at time t0 (s)."""
    s0 = int(round(t0 * SR)) % N
    n = len(sig)
    gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    st = np.stack([sig * gl, sig * gr], 1) * np.sqrt(2)
    end = s0 + n
    if end <= N:
        buf[s0:end] += st
    else:
        k = N - s0
        buf[s0:] += st[:k]
        rest = st[k:]
        while len(rest):
            m = min(len(rest), N)
            buf[:m] += rest[:m]
            rest = rest[m:]


def env_adsr(n, a, d_tau, rel=0.02, hold=None):
    t = np.arange(n) / SR
    e = np.minimum(t / a, 1.0) * np.exp(-np.maximum(t - a, 0) / d_tau)
    if hold is not None:
        r = np.clip((t - hold) / rel, 0, 1)
        e *= 1 - r
    tail = int(0.004 * SR)
    e[-tail:] *= np.linspace(1, 0, tail)
    return e


def fft_filter(x, fn):
    """Zero-phase, circular filter: x (n, ch); fn(freqs) -> gain."""
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= fn(f)[:, None] if X.ndim == 2 else fn(f)
    return np.fft.irfft(X, n=len(x), axis=0)


def lp(fc, order=4):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order))


def hp(fc, order=2):
    return lambda f: (f / fc) ** order / np.sqrt(1 + (f / fc) ** (2 * order))


def noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n)


def short_filter(x, fn):
    return fft_filter(x[:, None], fn)[:, 0]


# ------------------------------------------------------------ instruments
def kick(vel):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 46 + 70 * np.exp(-t / 0.03)
    ph = TAU * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / 0.22) + 0.25 * short_filter(noise(n, 1), lp(900)) * np.exp(-t / 0.008)
    s *= np.minimum(t / 0.002, 1)
    return np.tanh(1.6 * s) * vel


def snare(vel, seed):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    body = np.sin(TAU * 185 * t) * np.exp(-t / 0.05) * 0.5
    nz = short_filter(noise(n, seed), lambda f: lp(4200)(f) * hp(900, 1)(f)) * np.exp(-t / 0.09)
    rim = np.sin(TAU * 1700 * t) * np.exp(-t / 0.006) * 0.4
    s = (body + nz * 0.8 + rim) * np.minimum(t / 0.001, 1)
    return s * vel


def hat(vel, seed, open_=False):
    n = int((0.22 if open_ else 0.07) * SR)
    t = np.arange(n) / SR
    nz = short_filter(noise(n, seed), lambda f: hp(6500, 2)(f) * lp(11000)(f))
    return nz * np.exp(-t / (0.07 if open_ else 0.018)) * vel * np.minimum(t / 0.0007, 1)


def rhodes(m, vel, dur):
    f = mtof(m)
    n = int((dur + 1.2) * SR)
    t = np.arange(n) / SR
    idx = 1.4 * np.exp(-t / 0.18) + 0.25
    tine = np.sin(TAU * f * t + idx * np.sin(TAU * f * t))
    bell = 0.12 * np.sin(TAU * 7.03 * f * t) * np.exp(-t / 0.05)
    body = 0.35 * np.sin(TAU * 2 * f * t + 0.5) * np.exp(-t / 0.6)
    e = env_adsr(n, 0.004, 2.2, rel=0.35, hold=dur)
    return (tine + bell + body) * e * vel


def bass(m, vel, dur):
    f = mtof(m)
    n = int((dur + 0.15) * SR)
    t = np.arange(n) / SR
    s = np.sin(TAU * f * t) + 0.18 * np.sin(TAU * 2 * f * t) + 0.05 * np.sin(TAU * 3 * f * t)
    e = env_adsr(n, 0.012, 1.4, rel=0.08, hold=dur)
    return np.tanh(1.3 * s) * e * vel


def bloop(m, vel):
    f = mtof(m)
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    fs = f * (1 + 0.06 * np.exp(-t / 0.012))          # tiny pitch drop -> "bloop"
    ph = TAU * np.cumsum(fs) / SR
    s = np.sin(ph) + 0.25 * np.sin(2 * ph) * np.exp(-t / 0.03)
    e = np.minimum(t / 0.003, 1) * np.exp(-t / 0.09)
    e[-200:] *= np.linspace(1, 0, 200)
    return s * e * vel


# ------------------------------------------------------------ arrangement
CHORDS = [  # Fmaj7 - Em7 - Dm7 - Cmaj7
    [53, 57, 60, 64],
    [52, 55, 59, 62],
    [50, 53, 57, 60],
    [48, 52, 55, 59],
]
ROOTS = [41, 40, 38, 36]
PENTA = [72, 74, 76, 79, 81, 84]   # C major pentatonic, C5..C6


def swung(beat_pos):
    """beat_pos in 8ths -> seconds within a bar, with swing on the off-8ths."""
    b, half = divmod(beat_pos, 2)
    return b * BEAT + (SWING * BEAT if half else 0.0)


def build_music():
    drums = np.zeros((N, 2))
    keys = np.zeros((N, 2))
    low = np.zeros((N, 2))
    for bar in range(20):
        t0 = bar * BAR
        # kick: 1, and-of-2, (3), with variations
        kpat = [(0, 1.0), (3, 0.6), (4, 0.85)] if bar % 2 == 0 else [(0, 1.0), (4, 0.8), (7, 0.45)]
        for p, v in kpat:
            add(drums, t0 + swung(p) + rng.normal(0, 0.004), kick(0.9 * v))
        # snare on 2 & 4, laid back
        for p in (2, 6):
            add(drums, t0 + swung(p) + 0.018 + rng.normal(0, 0.004), snare(0.55 * rng.uniform(0.85, 1.0), bar * 10 + p), 0.05)
        if bar % 4 == 3:
            add(drums, t0 + swung(7) + 0.02, snare(0.18, 999 + bar), 0.05)    # ghost
        # hats: swung 8ths, quiet, accent on the off-beats
        for p in range(8):
            v = (0.16 if p % 2 else 0.11) * rng.uniform(0.7, 1.05)
            add(drums, t0 + swung(p) + rng.normal(0, 0.003), hat(v, bar * 100 + p, open_=(p == 7 and bar % 4 == 1)), 0.25)
        # chords: strummed on 1, soft re-hit on the and-of-2
        ch = CHORDS[bar % 4]
        for k, m in enumerate(ch):
            add(keys, t0 + k * 0.014 + 0.01, rhodes(m, 0.17 * rng.uniform(0.85, 1), 1.9), -0.15 + 0.1 * k)
        for k, m in enumerate(ch[1:]):
            add(keys, t0 + swung(3) + k * 0.012 + 0.01, rhodes(m + 12 if k == 2 else m, 0.08, 1.0), 0.1 * k)
        # bass
        r = ROOTS[bar % 4]
        add(low, t0, bass(r, 0.42, 1.15))
        add(low, t0 + swung(3), bass(r, 0.3, 0.35))
        add(low, t0 + swung(5), bass(r + 7, 0.3, 0.3))
        add(low, t0 + swung(7), bass(r + 12 if bar % 2 else r + 10, 0.22, 0.2))
    # tremolo / auto-pan on keys: 2 cycles per beat -> 160 cycles per loop
    tt = np.arange(N) / SR
    trem = 2 / BEAT
    keys[:, 0] *= 1 - 0.18 * (0.5 + 0.5 * np.sin(TAU * trem * tt))
    keys[:, 1] *= 1 - 0.18 * (0.5 + 0.5 * np.sin(TAU * trem * tt + np.pi))
    return drums, keys, low


def wow(x, depth=0.0018, rate=0.5):
    """Tape wow: circular time-varying delay; 0.5 Hz = 30 cycles per loop."""
    tt = np.arange(N)
    d = (depth * SR) * (1 + np.sin(TAU * rate * tt / SR)) * 0.5
    pos = (tt - d) % N
    i0 = np.floor(pos).astype(int)
    fr = (pos - i0)[:, None]
    return x[i0] * (1 - fr) + x[(i0 + 1) % N] * fr


def vinyl():
    v = np.zeros((N, 2))
    hiss = fft_filter(np.random.default_rng(7).normal(0, 1, (N, 2)), lambda f: lp(5000, 2)(f) * hp(300, 1)(f))
    v += hiss * 0.012
    r = np.random.default_rng(8)
    n_pops = int(LOOP * 9)
    pos = r.integers(0, N, n_pops)
    amps = r.exponential(0.06, n_pops)
    for p, a in zip(pos, amps):
        ln = r.integers(20, 90)
        click = r.normal(0, 1, ln) * np.exp(-np.arange(ln) / (ln / 4)) * a
        add(v, p / SR, click, r.uniform(-0.6, 0.6))
    return v


def tape_stop(x, t0=T_BOOM, dur=0.75):
    """Slow the playback to a halt from t0, then silence (until the fade-in)."""
    out = x.copy()
    s0, n = int(t0 * SR), int(dur * SR)
    u = np.arange(n) / n
    rate = (1 - u) ** 1.6
    pos = s0 + np.cumsum(rate)
    i0 = np.floor(pos).astype(int)
    fr = (pos - i0)[:, None]
    seg = x[i0] * (1 - fr) + x[i0 + 1] * fr
    seg *= np.minimum(1, (1 - u) / 0.12)[:, None]   # avoid a DC step at the end
    out[s0:s0 + n] = seg
    out[s0 + n:] = 0
    tt = np.arange(N) / SR
    g = np.clip((tt - 55.6) / (59.2 - 55.6), 0, 1)
    g = g * g * (3 - 2 * g)
    gate = np.where(tt < t0 + dur, 1.0, g)
    return out * gate[:, None]


def build_fx(splits, fps):
    fx = np.zeros((N, 2))
    # split bloops: at most one per frame, at most ~12 per second, quieter when busy
    last_t = -1.0
    by_frame = {}
    for f, x, y in splits:
        by_frame.setdefault(f, []).append((x, y))
    br = np.random.default_rng(31)
    recent = []
    prev_note = 2
    for f in sorted(by_frame):
        t = f / fps
        if t - last_t < 1 / 12:
            continue
        x, y = by_frame[f][0]
        recent = [r for r in recent if t - r < 1.0] + [t]
        dens = len(recent)
        step = br.choice([-2, -1, 1, 1, 2])
        prev_note = int(np.clip(prev_note + step, 0, len(PENTA) - 1))
        vel = 0.3 / (1 + 0.12 * dens)
        add(fx, t, bloop(PENTA[prev_note], vel), pan=float(np.clip((x - 135) / 135, -1, 1)) * 0.6)
        last_t = t
    # strain riser 50 -> 52 s
    n = int(2.0 * SR)
    t = np.arange(n) / SR
    rise = (t / 2.0) ** 2
    nz = short_filter(noise(n, 41), lambda f: lp(1800, 2)(f) * hp(150, 1)(f))
    wob = np.sin(TAU * np.cumsum(55 + 35 * t + 6 * np.sin(TAU * (3 + 3 * t) * t)) / SR)
    riser = (nz * 0.25 + wob * 0.18) * rise
    riser[-int(0.01 * SR):] *= np.linspace(1, 0.3, int(0.01 * SR))
    add(fx, 50.0, riser)
    # explosion: muffled boom
    n = int(2.6 * SR)
    t = np.arange(n) / SR
    f0 = 30 + 70 * np.exp(-t / 0.12)
    boom = np.sin(TAU * np.cumsum(f0) / SR) * np.exp(-t / 0.7)
    rumble = short_filter(noise(n, 42), lp(320, 3)) * np.exp(-t / 0.5) * 2.2
    crack = short_filter(noise(n, 43), lp(2200, 2)) * np.exp(-t / 0.05) * 0.6
    b = np.tanh(1.8 * (boom + rumble + crack)) * np.minimum(t / 0.002, 1)
    b[-2000:] *= np.linspace(1, 0, 2000)
    add(fx, T_BOOM, b * 0.9)
    # re-formation: soft ascending pentatonic pings as the blocks land
    for k in range(10):
        add(fx, 55.95 + k * 0.24, bloop(PENTA[k % 6] + (12 if k >= 6 else 0) - 12, 0.08), pan=(-0.5 + k / 9))
    # ball reappears
    add(fx, 58.3, bloop(84, 0.12))
    return fx


def build_audio(splits, fps=30):
    """Sound effects only (no background music): split bloops, strain riser, boom, re-form pings."""
    mix = build_fx(splits, fps)
    mix = np.tanh(mix * 1.2) / 1.2                     # gentle saturation
    mix = fft_filter(mix, lambda f: lp(6000, 2)(f) * hp(28, 2)(f))   # soft, warm top end (circular)
    mix -= mix.mean(0)
    mix *= 0.89 / np.abs(mix).max()                    # normalise to about -1 dBFS
    return mix.astype(np.float32)
