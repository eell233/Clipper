"""Original generated soundtrack: combat beat + synced SFX + voice, ducking, loop crossfade.

Writes build/mix_voice.wav and build/mix_novoice.wav (48 kHz stereo, -14 LUFS)."""
import json, os, subprocess, wave
import numpy as np
from scipy import signal
import timeline as TL

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
SR = 48000
XF = 0.3                         # loop crossfade length (s)
T = TL.TOTAL
N = int(round(T * SR))
NX = int(round(XF * SR))
LEN = N + NX + SR                # generate past the end for the wrap tail
rng = np.random.default_rng(1234)


def tvec(d): return np.arange(int(d * SR)) / SR


def env_exp(d, tau): return np.exp(-tvec(d) / tau)


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], "bandpass", fs=SR, output="sos"); return signal.sosfilt(sos, x)


def lp(x, f, order=2):
    sos = signal.butter(order, f, "lowpass", fs=SR, output="sos"); return signal.sosfilt(sos, x)


def hp(x, f, order=2):
    sos = signal.butter(order, f, "highpass", fs=SR, output="sos"); return signal.sosfilt(sos, x)


def norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1.0; return x / m * peak


def sweep_filter(x, f0, f1, q=1.2, curve=1.0):
    """Time-varying band-pass (block-wise biquad) sweeping f0 -> f1."""
    out = np.zeros_like(x); blk = 256
    zi = np.zeros(2)
    n = len(x)
    for i in range(0, n, blk):
        u = (i / max(1, n - 1)) ** curve
        fc = f0 * (f1 / f0) ** u
        w0 = 2 * np.pi * fc / SR; alpha = np.sin(w0) / (2 * q)
        b = np.array([alpha, 0, -alpha]); a = np.array([1 + alpha, -2 * np.cos(w0), 1 - alpha])
        y, zi = signal.lfilter(b / a[0], a / a[0], x[i:i + blk], zi=zi)
        out[i:i + blk] = y
    return out


IR = None


def reverb(x, mix=0.25, dur=1.2):
    global IR
    if IR is None:
        t = tvec(dur)
        IR = rng.normal(0, 1, len(t)) * np.exp(-t / (dur / 5)); IR = lp(IR, 5000); IR /= np.sqrt(np.sum(IR ** 2))
    wet = signal.fftconvolve(x, IR)[:len(x) + len(IR)]
    y = np.zeros(len(wet)); y[:len(x)] = x * (1 - mix)
    return y + wet * mix


# ----------------------------------------------------------------------------- SFX
def whoosh(dur, slow=False):
    d = dur + (0.35 if slow else 0.12)
    n = rng.normal(0, 1, int(d * SR))
    f0, f1 = (120, 900) if slow else (250, 2600)
    x = sweep_filter(n, f0, f1, q=0.9, curve=0.8)
    t = tvec(d)
    pk = dur / d
    e = np.where(t / d < pk, (t / d / pk) ** 2.2, np.exp(-(t / d - pk) * (18 if not slow else 7)))
    rumble = lp(rng.normal(0, 1, len(t)), 180 if not slow else 110) * 3.0
    x = norm(x * e) + norm(rumble * e) * 0.6
    return norm(x, 0.9 if not slow else 0.8)


def thud(big=False, slow=False):
    k = 0.6 if slow else 1.0
    d = (1.2 if big else 0.6) * (1.8 if slow else 1)
    t = tvec(d)
    f = (40 + 75 * np.exp(-t / 0.05)) * k * (0.85 if big else 1)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / ((0.33 if big else 0.22) * (1.7 if slow else 1)))
    click = lp(rng.normal(0, 1, len(t)), 1800 * k) * np.exp(-t / 0.012)
    smack = bp(rng.normal(0, 1, len(t)), 300 * k, 2200 * k) * np.exp(-t / 0.04)
    x = body * 1.0 + click * 0.5 + smack * 0.35
    x = np.tanh(x * 2.2) / np.tanh(2.2)
    if slow or big: x = reverb(x, 0.3 if slow else 0.18)
    return norm(x, 1.0)


def punch():
    t = tvec(0.25)
    f = 65 + 90 * np.exp(-t / 0.03)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09)
    snap = bp(rng.normal(0, 1, len(t)), 800, 4000) * np.exp(-t / 0.015)
    return norm(np.tanh(2 * (body + snap * 0.6)), 0.7)


def crack(slow=False):
    k = 0.55 if slow else 1.0
    d = 0.6 if not slow else 1.2
    t = tvec(d)
    snap = hp(rng.normal(0, 1, len(t)), 1500 * k) * np.exp(-t / (0.012 / k))
    wood = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t / (0.05 / k)) * a for f, a in ((780, 0.9), (1650, 0.6), (2900, 0.3)))
    knock = np.sin(2 * np.pi * (90 + 120 * np.exp(-t / 0.02)) * k * t) * np.exp(-t / 0.12)
    x = snap * 1.2 + wood * 0.5 + knock * 0.8
    x = np.tanh(1.8 * x)
    x = reverb(x, 0.22 if not slow else 0.35)
    return norm(x, 1.0)


def catch():
    t = tvec(0.35)
    slap = lp(rng.normal(0, 1, len(t)), 1200) * np.exp(-t / 0.05)
    body = np.sin(2 * np.pi * (70 + 50 * np.exp(-t / 0.04)) * t) * np.exp(-t / 0.12)
    return norm(slap + body * 0.8, 0.75)


def bassdrop():
    d = 1.8
    t = tvec(d)
    f = 30 + 95 * np.exp(-t / 0.35)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.9)
    x = np.tanh(3 * x) * 0.9 + np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * np.exp(-t / 0.4) * 0.15
    hit = lp(rng.normal(0, 1, len(t)), 400) * np.exp(-t / 0.08)
    x = x + hit * 0.5
    x[:200] *= np.linspace(0, 1, 200)
    return norm(reverb(x, 0.2), 1.0)


def pop():
    t = tvec(0.07)
    f = 500 + 900 * (t / 0.07)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.018)
    return norm(x, 0.5)


def bell():
    d = 2.2
    t = tvec(d)
    f0 = 830
    x = sum(a * np.sin(2 * np.pi * f0 * r * t + r) * np.exp(-t / tau)
            for r, a, tau in ((1, 1.0, 0.9), (2.76, 0.5, 0.5), (5.40, 0.3, 0.25), (8.93, 0.15, 0.12), (0.5, 0.25, 1.2)))
    strike = hp(rng.normal(0, 1, len(t)), 2000) * np.exp(-t / 0.005)
    return norm(reverb(x + strike * 0.3, 0.25), 0.9)


def swoosh():
    d = 0.42
    x = sweep_filter(rng.normal(0, 1, int(d * SR)), 400, 6000, q=0.8, curve=0.6)
    t = tvec(d); e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return norm(x * e, 0.7)


def clash():
    a = thud(big=True); b = crack()
    n = max(len(a), len(b)); x = np.zeros(n); x[:len(a)] += a; x[:len(b)] += b * 0.6
    return norm(x, 1.0)


GAIN = {"whoosh": 0.55, "thud": 0.85, "thud_big": 1.0, "punch": 0.45, "crack": 0.9, "catch": 0.6,
        "bassdrop": 0.8, "pop": 0.16, "bell": 0.45, "swoosh": 0.32, "clash": 1.0}


def sfx_for(e):
    ty = e["type"]
    if ty == "whoosh": return whoosh(e["dur"], e.get("slow", False))
    if ty == "thud": return thud(False, e.get("slow", False))
    if ty == "thud_big": return thud(True, e.get("slow", False))
    if ty == "punch": return punch()
    if ty == "crack": return crack(e.get("slow", False))
    if ty == "catch": return catch()
    if ty == "bassdrop": return bassdrop()
    if ty == "pop": return pop()
    if ty == "bell": return bell()
    if ty == "swoosh": return swoosh()
    if ty == "clash": return clash()
    raise KeyError(ty)


def build_sfx():
    out = np.zeros((LEN, 2))
    for e in TL.EVENTS:
        x = sfx_for(e) * GAIN[e["type"]]
        i0 = int(round(e["t"] * SR))
        if e["type"] == "whoosh": pass
        pan = float(e.get("pan", 0.0)) * 0.6
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        i1 = min(LEN, i0 + len(x))
        if i0 < 0: x = x[-i0:]; i0 = 0
        out[i0:i1, 0] += x[:i1 - i0] * l * 1.41
        out[i0:i1, 1] += x[:i1 - i0] * r * 1.41
    return out


# ----------------------------------------------------------------------------- music
BPM = 124
BEAT = 60 / BPM
STEP = BEAT / 4


def kick_drum():
    t = tvec(0.45); f = 48 + 110 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.18)
    return np.tanh(2.5 * x) * 0.9


def snare():
    t = tvec(0.35)
    n = bp(rng.normal(0, 1, len(t)), 1200, 8000) * np.exp(-t / 0.07)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05)
    return norm(reverb(n * 0.8 + tone * 0.5, 0.3, 0.8), 0.6)


def hat(open_=False):
    t = tvec(0.25 if open_ else 0.06)
    return norm(hp(rng.normal(0, 1, len(t)), 7000) * np.exp(-t / (0.08 if open_ else 0.015)), 0.25)


def taiko():
    t = tvec(0.8); f = 70 + 40 * np.exp(-t / 0.06)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.3)
    skin = lp(rng.normal(0, 1, len(t)), 900) * np.exp(-t / 0.03)
    return norm(reverb(x + skin * 0.4, 0.25), 0.8)


def place(buf, x, t, g=1.0):
    i0 = int(round(t * SR))
    if i0 >= len(buf): return
    i1 = min(len(buf), i0 + len(x)); buf[i0:i1] += x[:i1 - i0] * g


def build_music():
    drums = np.zeros(LEN); bass = np.zeros(LEN); pad = np.zeros(LEN); perc = np.zeros(LEN)
    K, Sn, Hc, Ho, Tk = kick_drum(), snare(), hat(), hat(True), taiko()
    # E minor progression: Em C D Bm? -> roots (Hz) for bass, chord tones for pad
    prog = [(41.20, [164.81, 196.00, 246.94]), (32.70, [130.81, 164.81, 196.00]),
            (36.71, [146.83, 185.00, 220.00]), (30.87, [123.47, 146.83, 185.00])]
    bar = BEAT * 4
    nbars = int(LEN / SR / bar) + 2
    kick_steps = [0, 3, 6, 8, 10, 11, 14]
    for b in range(nbars):
        t0 = b * bar
        root, chord = prog[b % 4]
        for s in range(16):
            ts = t0 + s * STEP
            if s in kick_steps: place(drums, K, ts, 0.95 if s in (0, 8) else 0.7)
            if s in (4, 12): place(drums, Sn, ts, 0.8)
            if s % 2 == 0: place(drums, Hc, ts, 0.5 if s % 4 == 2 else 0.3)
            elif b % 2 == 1: place(drums, Hc, ts, 0.18)
            if s == 14 and b % 2 == 1: place(drums, Ho, ts, 0.5)
        # taiko pattern every 2 bars + fill every 4
        for s in ((0, 6, 10) if b % 2 == 0 else (0, 3, 6, 9, 12, 13, 14, 15) if b % 4 == 3 else (0, 8)):
            place(perc, Tk, t0 + s * STEP, 0.7)
        # galloping bass (16ths: x.xx pattern)
        for s in range(16):
            if s % 4 in (0, 2, 3):
                d = STEP * 0.9
                tt = tvec(d)
                f = root * 2 * (2 if s in (14,) else 1)
                saw = signal.sawtooth(2 * np.pi * f * tt) + 0.5 * signal.sawtooth(2 * np.pi * f * 1.005 * tt)
                e = np.minimum(1, tt / 0.004) * np.exp(-tt / 0.09)
                place(bass, saw * e, t0 + s * STEP, 0.5)
        # pad: detuned saw chord, whole bar
        tt = tvec(bar)
        x = sum(signal.sawtooth(2 * np.pi * f * dt * tt) for f in chord for dt in (0.997, 1.003))
        e = np.minimum(1, tt / 0.3) * np.minimum(1, (bar - tt) / 0.2)
        place(pad, x * e, t0, 0.08)
    bass = lp(bass, 420, 4); pad = lp(pad, 1400, 2); pad = reverb(pad, 0.4, 1.5)[:LEN]
    drums = drums[:LEN]
    music = drums * 0.9 + perc * 0.55 + bass * 0.8 + pad[:LEN] * 0.9
    return music


def slowmo_env():
    """1 during slow-mo / replay windows (music gets muffled)."""
    e = np.zeros(LEN)
    for S in TL.SCENES:
        for o in S.ov:
            if o["kind"] in ("replay",) or (o["kind"] == "speed"):
                a, b = int((S.t0 + o["t0"]) * SR), int((S.t0 + o["t1"]) * SR)
                e[max(0, a):max(0, b)] = 1
    k = int(0.15 * SR)
    return np.convolve(e, np.ones(k) / k, "same")


# ----------------------------------------------------------------------------- voice
def load_wav(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        assert w.getframerate() == SR
    return x


def build_voice():
    v = np.zeros(LEN)
    for s in TL.ORDER:
        x = load_wav(os.path.join(BUILD, f"voice_{s}.wav"))
        place(v, x, TL.SPANS[s][0] + TL.VO[s], 1.0)
    return v


def wrap(x):
    """Fold the material past T back onto the start (additive, for decaying tails)."""
    y = x[:N].copy(); tail = x[N:N + NX]
    fo = np.cos(np.linspace(0, np.pi / 2, NX)) ** 2
    y[:NX] += (tail.T * fo).T if tail.ndim == 2 else tail * fo
    return y


def wrap_xfade(x):
    """Equal-power crossfade of a continuous bed: last 0.3 s flows into the first 0.3 s."""
    y = x[:N].copy()
    u = np.linspace(0, 1, NX)
    fi, fo = np.sin(u * np.pi / 2), np.cos(u * np.pi / 2)
    if x.ndim == 2: fi, fo = fi[:, None], fo[:, None]
    y[:NX] = x[:NX] * fi + x[N:N + NX] * fo
    return y


def follower(x, att=0.02, rel=0.3):
    a = np.abs(x)
    a = np.concatenate([a[-SR:], a])   # circular (loop)
    ea, er = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    out = np.zeros_like(a); s = 0.0
    # vectorised-ish: block peak then smooth
    blk = 64
    pk = a[: len(a) // blk * blk].reshape(-1, blk).max(1)
    sm = np.zeros_like(pk)
    ea, er = np.exp(-blk / (att * SR)), np.exp(-blk / (rel * SR))
    for i, p in enumerate(pk):
        s = ea * s + (1 - ea) * p if p > s else er * s + (1 - er) * p
        sm[i] = s
    env = np.repeat(sm, blk)
    env = np.pad(env, (0, len(a) - len(env)), mode="edge")
    return env[SR:]


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    js = r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1]
    d = json.loads(js); return float(d["input_i"]), float(d["input_tp"])


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def finish(x, path, target=-14.0):
    tmp = path + ".tmp.wav"
    write(tmp, x / (np.max(np.abs(x)) + 1e-9) * 0.5)
    li, _ = loudness(tmp)
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.5 * 10 ** ((target - li) / 20)
    # soft limiter at about -1 dBFS (keeps loop continuity: memoryless)
    k, c = 0.42, 0.60    # ceiling ~ -4.4 dBFS leaves headroom for AAC overshoot on sharp SFX
    P = 2048
    xp = np.concatenate([x[-P:], x, x[:P]])               # circular padding keeps the loop seamless
    up = signal.resample_poly(xp, 4, 1, axis=0)          # 4x oversampled soft limiter (true-peak safe)
    a = np.abs(up); over = a > k
    up[over] = np.sign(up[over]) * (k + (c - k) * np.tanh((a[over] - k) / (c - k)))
    x = signal.resample_poly(up, 1, 4, axis=0)[P:P + len(x)]
    write(path, x); os.remove(tmp)
    li2, tp2 = loudness(path)
    print(f"  {os.path.basename(path)}: {li2:.1f} LUFS, TP {tp2:.1f} dBTP")


def main():
    print("music..."); music = build_music()
    lpm = lp(music, 600, 2)
    se = slowmo_env()
    music = music * (1 - se * 0.75) + lpm * se * 0.9
    music = np.stack([music, music], 1)
    # light stereo widening of hats/pad via tiny delay on one side
    music[:, 1] = np.roll(music[:, 1], 240) * 0.5 + music[:, 1] * 0.5
    print("sfx..."); sfx = build_sfx()
    print("voice..."); voice = build_voice()
    # loop: music bed crossfaded, voice/sfx tails folded onto the head
    music_w = wrap_xfade(music); sfx_w = wrap(sfx); voice_w = wrap(voice)
    env = follower(voice_w)
    duck = np.clip(env / 0.12, 0, 1)
    vs = np.stack([voice_w, voice_w], 1)
    mus_level = 0.30
    mix_v = vs * 0.95 + (music_w.T * (mus_level * (1 - 0.62 * duck))).T + sfx_w * 0.55
    mix_n = (music_w.T * (mus_level * 1.15 * (1 - 0.25 * duck))).T + sfx_w * 0.6
    finish(mix_v, os.path.join(BUILD, "mix_voice.wav"))
    finish(mix_n, os.path.join(BUILD, "mix_novoice.wav"))
    # continuity check at the loop point
    for nm in ("mix_voice.wav", "mix_novoice.wav"):
        with wave.open(os.path.join(BUILD, nm)) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(float) / 32768
        jump = np.abs(a[0] - a[-1]).max(); typ = np.percentile(np.abs(np.diff(a[:, 0])), 99.9)
        print(f"  {nm}: seam jump {jump:.4f} (99.9th pct sample step {typ:.4f}), {len(a) / SR:.3f}s")


if __name__ == "__main__":
    main()
