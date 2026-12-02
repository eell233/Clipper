"""Sound design (all synthesized with numpy/scipy) + mix. Output: build/mix.wav (48 kHz stereo).
Every bed is built to wrap seamlessly at the loop point, and nothing fades in or out at the ends."""
import json, os, subprocess, numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import butter, sosfilt, sosfiltfilt, fftconvolve

HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, "build")
SR = 48000; FPS = 30
TL = json.load(open(os.path.join(B, "timeline.json")))
NF = int(round(TL["length"] * FPS)); D = NF / FPS; N = int(round(D * SR))
TAG = {s["tag"]: s for s in TL["segs"] if s["tag"]}; T = {k: v["start"] for k, v in TAG.items()}
def WT(tag, word, which="start"):
    """Time of a word (first match) inside the line with this tag."""
    for w in TAG[tag]["words"]:
        if w["w"].strip('".,…?!').lower() == word.lower(): return w[which]
    raise KeyError((tag, word))
CHOICE_ON = TAG["choice"]["end"] + 0.05; TAP = T["answer"] - 0.5
SLOW_END = TAG["knocks"]["end"]; KNOCKS = [SLOW_END + 0.15, SLOW_END + 0.95, SLOW_END + 1.75]
BUZZ = T["text"] + 0.15; FLIP = T["clock306"] + 0.12; THUMB_TAP = WT("thumb", "thumb", "end") + 0.05
rng = np.random.default_rng(7)
t_all = np.arange(N) / SR

def filt(x, kind, f, order=4, zero=False):
    sos = butter(order, f, btype=kind, fs=SR, output="sos")
    return sosfiltfilt(sos, x) if zero else sosfilt(sos, x)

def seamless(x):
    """Make a bed of length N+L wrap: crossfade its tail onto its head."""
    L = len(x) - N; out = x[:N].copy(); fade = np.linspace(0, 1, L)
    out[:L] = x[:L] * fade + x[N:N + L] * (1 - fade)
    return out

def place(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf): return
    j = min(len(buf), i + len(sig)); buf[i:j] += sig[: j - i] * gain

def env(n, a, d):
    e = np.exp(-np.arange(n) / SR / d); k = int(a * SR)
    if k > 0: e[:k] *= np.linspace(0, 1, k)
    return e

def room(x, size=0.6, wet=0.3, seed=0):
    r = np.random.default_rng(seed); n = int(size * SR)
    ir = r.normal(0, 1, n) * np.exp(-np.linspace(0, 8, n)); ir = filt(ir, "low", 3000)
    ir /= np.sqrt((ir ** 2).sum())
    w = fftconvolve(x, ir)[: len(x)]
    return x * (1 - wet) + w * wet * 2.0

def norm(x, peak=1.0):
    m = np.abs(x).max(); return x / m * peak if m > 0 else x

# ---------------------------------------------------------------- beds
def rain_bed():
    L = N + 2 * SR
    n = rng.normal(0, 1, L)
    hiss = filt(filt(n, "high", 900), "low", 9000) * 0.5
    body = filt(rng.normal(0, 1, L), "band", [200, 1200]) * 0.35
    mod = 1 + 0.15 * np.sin(2 * np.pi * np.arange(L) / SR * 0.13)
    x = (hiss + body) * mod
    drops = np.zeros(L)        # droplets hitting the glass
    for i in range(int(L / SR * 26)):
        p = rng.integers(0, L - 2000); f = rng.uniform(2500, 6500)
        k = np.arange(1200); drops[p:p + 1200] += np.sin(2 * np.pi * f * k / SR) * np.exp(-k / 180) * rng.uniform(0.2, 1)
    x += drops * 0.25
    x = seamless(x)
    # flatten slow level drift (cyclic 1.5 s RMS) so every second of the bed, incl. both loop ends, sits at the same level
    from scipy.ndimage import uniform_filter1d
    e = np.sqrt(uniform_filter1d(x ** 2, int(1.5 * SR), mode="wrap"))
    return norm(x / (e / e.mean()))

def drone_bed():
    L = N + 3 * SR; tt = np.arange(L) / SR
    x = np.zeros(L)
    for f, a in ((41.2, 1.0), (61.7, 0.6), (82.4, 0.45), (98.0, 0.18), (123.5, 0.12)):
        x += a * np.sin(2 * np.pi * f * tt + 0.3 * np.sin(2 * np.pi * 0.07 * tt * f / 41.2))
    x *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.05 * tt)
    x += filt(rng.normal(0, 1, L), "band", [60, 300]) * 0.4
    return seamless(norm(x))

# ---------------------------------------------------------------- one-shots
def vibration(dur):
    tt = np.arange(int(dur * SR)) / SR
    x = np.sign(np.sin(2 * np.pi * 165 * tt)) * 0.5 + np.sin(2 * np.pi * 82 * tt)
    x = filt(x, "low", 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * tt))
    a = int(0.02 * SR); x[:a] *= np.linspace(0, 1, a); x[-a:] *= np.linspace(1, 0, a)
    return x

def ring_note(f, dur):
    tt = np.arange(int(dur * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * h * tt) * a for h, a in ((1, 1), (2, 0.35), (3.01, 0.18), (4.2, 0.08)))
    return x * env(len(tt), 0.004, 0.22)

def ringtone(t0, t1):
    out = np.zeros(int((t1 - t0) * SR) + SR)
    pat = [(0, 659.3), (0.14, 880), (0.28, 659.3), (0.42, 987.8)]
    c = 0.0
    while c < t1 - t0 - 0.5:
        for dt, f in pat: place(out, ring_note(f, 0.5), c + dt, 0.6)
        place(out, vibration(1.0), c, 0.5)
        c += 2.0
    return out

def tick(high):
    k = np.arange(int(0.05 * SR))
    x = rng.normal(0, 1, len(k)) * np.exp(-k / (SR * 0.004)) + np.sin(2 * np.pi * (3200 if high else 2500) * k / SR) * np.exp(-k / (SR * 0.01))
    return filt(x, "high", 1200)

def tap():
    k = np.arange(int(0.12 * SR))
    x = np.sin(2 * np.pi * (900 * np.exp(-k / (SR * 0.03))) * k / SR) * np.exp(-k / (SR * 0.025))
    return x + rng.normal(0, 1, len(k)) * np.exp(-k / (SR * 0.003)) * 0.4

def click():
    k = np.arange(int(0.04 * SR))
    return filt(rng.normal(0, 1, len(k)) * np.exp(-k / (SR * 0.003)), "band", [800, 5000])

def busy_tone():
    tt = np.arange(int(0.9 * SR)) / SR
    x = (np.sin(2 * np.pi * 480 * tt) + np.sin(2 * np.pi * 620 * tt)) * ((tt % 0.36) < 0.2)
    x = filt(x, "band", [300, 3400]); return np.tanh(x * 2) * 0.5

def knock():
    n = int(1.6 * SR); k = np.arange(n)
    thump = np.sin(2 * np.pi * (75 + 40 * np.exp(-k / (SR * 0.02))) * k / SR) * np.exp(-k / (SR * 0.09))
    modes = sum(np.sin(2 * np.pi * f * k / SR + ph) * np.exp(-k / (SR * d)) * a
                for f, d, a, ph in ((180, 0.06, .8, 0), (310, 0.04, .6, 1), (520, 0.03, .45, 2), (870, 0.018, .3, .5)))
    hit = filt(rng.normal(0, 1, n) * np.exp(-k / (SR * 0.006)), "band", [300, 2500])
    x = thump * 1.2 + modes + hit * 0.8
    return norm(room(x, 0.9, 0.35, seed=4))

def heartbeat_track(t0, t1):
    out = np.zeros(N)
    def beat(g):
        n = int(0.25 * SR); k = np.arange(n)
        return np.sin(2 * np.pi * (48 + 22 * np.exp(-k / (SR * 0.02))) * k / SR) * np.exp(-k / (SR * 0.05)) * g
    c = t0
    while c < t1:
        u = (c - t0) / (t1 - t0)
        bpm = 62 + 40 * u; g = 0.25 + 0.75 * u
        place(out, beat(g), c); place(out, beat(g * 0.7), c + 0.16 + 0.04 * (1 - u))
        c += 60 / bpm
    return out

def flip_sound():
    n = int(0.3 * SR); k = np.arange(n)
    x = click()[:n] if False else np.zeros(n)
    x[:len(click())] += click() * 1.5
    flap = filt(rng.normal(0, 1, n) * np.exp(-((k / SR - 0.07) / 0.02) ** 2), "band", [600, 4000])
    x += flap * 0.6
    x[int(0.13 * SR):int(0.13 * SR) + len(click())] += click() * 1.2
    return x

def whoosh(dur=0.7):
    n = int(dur * SR); k = np.arange(n); u = k / n
    x = rng.normal(0, 1, n)
    out = np.zeros(n); seg = 2048
    for s in range(0, n, seg):   # sweeping band-pass
        fc = 300 + 2500 * np.sin(np.pi * min(1, s / n)) ** 2
        out[s:s + seg] = filt(x[s:s + seg + 0], "band", [fc * 0.6, fc * 1.6], 2)
    return out * np.sin(np.pi * u) ** 1.5

def swell(t0, t1):
    n = int((t1 - t0) * SR); tt = np.arange(n) / SR; u = tt / tt[-1]
    f = 55 * 2 ** (u * 1.5)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.5 * np.sin(ph * 1.5) + 0.3 * np.sin(ph * 2.01)
    x += filt(rng.normal(0, 1, n), "band", [400, 4000]) * 0.5 * u
    return x * u ** 1.6

# ---------------------------------------------------------------- organic voice touches
def breath(dur, seed):
    """Soft nasal/mouth inhale: noise through two broad formants, rise-and-fall envelope."""
    r = np.random.default_rng(seed); n = int(dur * SR); u = np.linspace(0, 1, n)
    x = r.normal(0, 1, n)
    x = filt(x, "band", [900, 2400], 2) * 0.35 + filt(x, "band", [2500, 6000], 2) * 0.6   # airy, no vowel-like low formant
    e = np.sin(np.pi * u ** 0.6) ** 3
    return x * e

def close_room(x):
    """Very small, dark room: a few early reflections at ~5-8% wet so the voice sits in a space."""
    n = int(0.09 * SR); ir = np.zeros(n); r = np.random.default_rng(31)
    for d, g in ((0.007, .5), (0.013, .35), (0.021, .3), (0.034, .22), (0.047, .15), (0.061, .1)):
        ir[int(d * SR)] = g * r.choice([-1, 1])
    ir = filt(ir, "low", 4000)
    return x + fftconvolve(x, ir)[: len(x)] * 0.35

def organic(voice):
    voice = close_room(voice)
    rms = np.sqrt(np.mean(voice[np.abs(voice) > 1e-4] ** 2))
    segs = TL["segs"]
    for i, s in enumerate(segs):
        if s["kind"] != "n" or len(s["words"]) < 4: continue   # breathe before long phrases only
        prev_end = segs[i - 1]["end"] - (D if i == 0 else 0)   # line 0: the breath sits in the loop gap at the end
        gap = s["start"] - prev_end
        if gap < 0.3: continue
        dur = min(0.42, gap - 0.12)
        b = breath(dur, i) ; b *= rms * 0.07 / (np.sqrt(np.mean(b ** 2)) + 1e-9)
        t0 = s["start"] - dur - 0.06
        idx = (int(round(t0 * SR)) + np.arange(len(b))) % N   # wraps into the end of the file for line 0
        np.add.at(voice, idx, b)
    return voice

# ---------------------------------------------------------------- build
def lufs_gain(x, target):
    m = pyln.Meter(SR); l = m.integrated_loudness(x); return 10 ** ((target - l) / 20), l

def main():
    # voice: no pitch shifting (artifacts read as robotic). Gentle warmth EQ, de-harsh, light 2:1 compression.
    vin, vout = os.path.join(B, "voice_wet_raw.wav"), os.path.join(B, "voice_proc.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vin, "-af",
                    "highpass=f=70,equalizer=f=180:t=q:w=1:g=2.5,equalizer=f=3200:t=q:w=2:g=-1.5,equalizer=f=7500:t=q:w=1.5:g=-3,"
                    "acompressor=threshold=-22dB:ratio=2:attack=15:release=200:knee=6", "-ar", str(SR), "-ac", "1", vout], check=True)
    v, _ = sf.read(vout)
    voice = np.zeros(N); voice[: min(N, len(v))] = v[:N]
    voice = organic(voice)
    g, l0 = lufs_gain(voice, -14.0); voice *= g
    print(f"voice loudness {l0:.1f} -> -14.0 LUFS")

    rain, drone = rain_bed(), drone_bed()
    sfx = np.zeros(N)
    # phone ringing over the hook
    place(sfx, ringtone(0, T["scene"] + 0.0), 0.0, 0.5)
    place(sfx, ringtone(0, T["answer"] - T["keeps"] - 3), T["keeps"], 0.3)  # still ringing during close-up
    # choice: ticking + tap
    c = CHOICE_ON; i = 0
    while c < TAP: place(sfx, tick(i % 2 == 0), c, 0.5); c += 0.5; i += 1
    place(sfx, tap(), TAP, 0.7)
    place(sfx, click(), T["answer"] + 0.25, 0.8)                 # pickup
    place(sfx, click(), TAG["dead"]["end"] + 0.05, 0.8)          # line dies
    place(sfx, busy_tone(), TAG["dead"]["end"] + 0.12, 0.5)
    for k in KNOCKS: place(sfx, knock(), k, 1.0)
    hb = heartbeat_track(T["knockintro"] + 0.3, WT("frozen", "stops", "end"))
    place(sfx, vibration(0.22), BUZZ, 0.8); place(sfx, vibration(0.22), BUZZ + 0.35, 0.8)
    place(sfx, flip_sound(), FLIP, 0.9)
    place(sfx, tap() * 0.6, THUMB_TAP, 0.6)
    for wt in (T["scene"], CHOICE_ON, T["answer"], T["knockintro"], T["hallway"], T["frozen"], T["clock"]):
        place(sfx, whoosh(), wt - 0.35, 0.35)
    sw = np.zeros(N); place(sw, swell(T["clock306"] + 0.6, D), T["clock306"] + 0.6)

    # sidechain duck (cyclic so the loop point is continuous)
    e = np.abs(voice); e = np.concatenate([e[-SR:], e, e[:SR]])
    e = sosfiltfilt(butter(2, 4, btype="low", fs=SR, output="sos"), e)[SR:-SR]
    duck = 1 - 0.3 * np.clip(e / (np.percentile(e, 95) + 1e-9), 0, 1)   # about -3 dB under speech

    vl = 10 ** (-14 / 20)
    def at(x, lufs):
        g, _ = lufs_gain(x, lufs); return x * g
    rain_l = at(rain, -32)            # rain is NOT ducked: identical level at both ends of the loop
    bed = rain_l + at(drone, -33) * duck
    fx = at(sfx, -22) + at(hb, -26) + at(sw, -27)
    mono = voice + bed + fx
    # stereo: voice centered, rain decorrelated
    rain_r = np.roll(rain_l, SR // 3)
    L = mono; R = voice + fx + rain_r + at(drone, -33) * duck
    st = np.stack([L, R], 1)
    g, l = lufs_gain(st, -14.0); st *= g
    # soft limiter to -1 dBFS
    lim = 10 ** (-1.2 / 20)
    pk = np.abs(st).max(); print("pre-limiter peak dBFS", 20*np.log10(pk), "samples over:", int((np.abs(st) > lim*0.8).sum()))
    # look-ahead brickwall limiter (gain envelope = running min, smoothed), cyclic at the loop point
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    a = np.abs(st).max(1); need = np.minimum(1.0, lim / np.maximum(a, 1e-9))
    gk = minimum_filter1d(need, 480, mode="wrap"); gk = uniform_filter1d(gk, 480, mode="wrap")
    gk = np.minimum(gk, minimum_filter1d(need, 9, mode="wrap"))
    st = st * gk[:, None]
    m = pyln.Meter(SR)
    print(f"mix loudness {m.integrated_loudness(st):.2f} LUFS, peak {20*np.log10(np.abs(st).max()):.2f} dBFS")
    print("rain RMS first/last second (dB): %.2f %.2f" % (20 * np.log10(np.sqrt((rain_l[:SR] ** 2).mean())), 20 * np.log10(np.sqrt((rain_l[-SR:] ** 2).mean()))))
    sf.write(os.path.join(B, "mix.wav"), st.astype(np.float32), SR, subtype="FLOAT")

if __name__ == "__main__":
    main()
