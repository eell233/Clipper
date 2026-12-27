"""Five original background beats for the owner to choose from. Written from scratch with numpy: no samples, no recordings, nothing copied.
usage: beats.py <video_dir> <out_dir>    puts each beat under the start of a finished video, then lets it play alone"""
import json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
from scipy.signal import fftconvolve
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import audio as A, sounds
SR, tt, hz, lp, hp = A.SR, A.tt, A.hz, A.lp, A.hp
sin = lambda x: np.sin(2 * np.pi * x)
att = lambda t, a: np.clip(t / a, 0, 1)
rel = lambda t, d, r: np.clip((d - t) / r, 0, 1)

# ---------- instruments ----------
def string(m, d, bright=.5, damp=.995, seed=0):      # plucked string: exact harmonics, each fading faster the higher it is
    t = tt(d); f = hz(m); dec = 1.6 + (1 - damp) * 260; x = 0
    for k in range(1, 15):
        if f * k * 1.01 > 15000: break
        x = x + np.sin(np.pi * k * .19) / k ** (1.5 - .7 * bright) * sin(f * k * (1 + .00006 * k * k) * t + seed * .13 * k) * np.exp(-t * dec * (1 + .22 * k))
    return x / (np.abs(x).max() + 1e-9) * att(t, .0015) * rel(t, d, .05)
def marimba(m, d=.7): t = tt(d); f = hz(m); return (sin(f * t) * np.exp(-t * 6) + .35 * sin(3.93 * f * t) * np.exp(-t * 16) + .12 * sin(9.2 * f * t) * np.exp(-t * 34)) * att(t, .002) * rel(t, d, .05)
def kalimba(m, d=1.1): t = tt(d); f = hz(m); return (sin(f * t) * np.exp(-t * 4) + .25 * sin(2 * f * t) * np.exp(-t * 7) + .22 * sin(5.4 * f * t) * np.exp(-t * 22)) * att(t, .002) * rel(t, d, .06)
def whistle(m, d, r): t = tt(d); f = hz(m); v = .006 * np.clip((t - .12) / .2, 0, 1); ph = np.cumsum(f * (1 - .03 * np.exp(-t * 40)) * (1 + v * sin(5.6 * t))) / SR; b = lp(hp(r.standard_normal(len(t)), f * .8), f * 1.3) * .10; return (sin(ph) + .05 * sin(2 * ph) + b) * att(t, .03) * rel(t, d, .06)
def rhodes(m, d): t = tt(d); f = hz(m); return sin(f * t + .9 * np.exp(-t * 3) * sin(f * t) + .25 * np.exp(-t * 12) * sin(14 * f * t)) * np.exp(-t * 1.5) * att(t, .004) * rel(t, d, .12) * (1 + .12 * sin(4.6 * t))
def upright(m, d): t = tt(d); f = hz(m); return np.tanh(1.5 * (sin(f * t) + .5 * sin(2 * f * t) * np.exp(-t * 5) + .25 * sin(3 * f * t) * np.exp(-t * 9))) * np.exp(-t * 2.6) * att(t, .005) * rel(t, d, .04) * .8
def b808(m, d): t = tt(d); f = hz(m); return np.tanh(2.1 * sin(np.cumsum(f * (1 + 1.2 * np.exp(-t * 45))) / SR)) * np.exp(-t * 1.9) * rel(t, d, .05) * .75
def saws(ms, d, cut=2200, det=9): return lp(sum(A.saw(hz(m), d, 14, (-det, 0, det)) for m in ms), cut) / len(ms) * att(tt(d), .008) * rel(tt(d), d, .05)
def kick(hard=1): t = tt(.34); return (sin(47 * t + 4.6 * (1 - np.exp(-t * 34))) * np.exp(-t * 11) + .25 * hard * np.exp(-t * 260) * sin(1800 * t))
def snare(r): t = tt(.24); return .55 * sin(185 * t) * np.exp(-t * 26) + .8 * hp(r.standard_normal(len(t)), 1700) * np.exp(-t * 20)
def rim(r): t = tt(.09); return .8 * sin(820 * t) * np.exp(-t * 70) + .5 * hp(r.standard_normal(len(t)), 2500) * np.exp(-t * 95)
def clap(r): t = tt(.26); e = sum(np.where(t >= o, np.exp(-(t - o) * 130), 0) for o in (0, .011, .023)) * .55 + np.where(t >= .03, np.exp(-(t - .03) * 21), 0) * .6; return lp(hp(r.standard_normal(len(t)), 850), 6500) * e
def snap(r): t = tt(.12); return (sin(2100 * t) * .5 + lp(hp(r.standard_normal(len(t)), 1500), 4500)) * np.exp(-t * 60)
def hat(r, o=0): d = .28 if o else .06; t = tt(d); return hp(r.standard_normal(len(t)), 7500) * np.exp(-t * (13 if o else 75)) * .5
def shaker(r): t = tt(.1); return hp(r.standard_normal(len(t)), 5500) * np.sin(np.pi * t / .1) ** 2 * .35
def frame(r, hi=0): t = tt(.5); f = 190 if hi else 88; return sin(f * t + .8 * (1 - np.exp(-t * 40))) * np.exp(-t * (20 if hi else 9)) + .35 * lp(r.standard_normal(len(t)), 3000 if hi else 1200) * np.exp(-t * 45)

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

# ---------- the five tunes: (beat, note, length) ----------
def whistle_walk(bars=16):
    m = Mix(bars, 104, .16, 3); CH = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]; BS = [36, 43, 45, 41]
    A1 = [(0, 79, .5), (.5, 76, .5), (1, 79, .5), (1.75, 81, .25), (2, 79, 1), (3, 76, .75), (4, 74, .5), (4.5, 71, .5), (5, 74, .5), (5.75, 76, .25), (6, 74, 1.6), (8, 72, .5), (8.5, 76, .5), (9, 79, .5), (9.75, 81, .25), (10, 79, 1), (11, 76, .75), (12, 77, .5), (12.5, 76, .5), (13, 74, .5), (13.5, 72, .5), (14, 72, 1.6)]
    for b in range(bars):
        c, o, full = CH[b % 4], b * 4, b % 8 >= 0
        for q in (0, 1, 2, 3): m.put(string(c[0] + 12, .3, .3, .985), o + q, .12, -.3); [m.put(string(n + 12, .28, .6, .985, i), o + q + .5 + i * .012, .20, .3) for i, n in enumerate(c)]
        for q, d in ((0, 0), (1.5, 0), (2, 7 if b % 4 != 3 else -5), (3, 0)): m.put(upright(BS[b % 4] + d, .5), o + q, .62, 0, "duck")
        m.kick(o); m.kick(o + 2); 
        for q in (1, 3): m.put(snap(m.r), o + q, .55, .1); m.put(clap(m.r), o + q, .16, -.1)
        for q in range(8): m.put(shaker(m.r), o + q / 2 + .25 * (q % 2), .35 if q % 2 else .22, .4)
    for rep in range(bars // 4):
        for q, n, d in A1: m.put(whistle(n, d * m.b, m.r), rep * 16 + q, .34, .05); (rep % 2) and m.put(marimba(n - 12), rep * 16 + q, .22, -.35)
    return m.done(.035)
def cozy_lofi(bars=12):
    m = Mix(bars, 86, .30, 5); CH = [[53, 60, 64, 67, 69], [52, 59, 62, 67, 69], [50, 57, 60, 65, 69], [48, 55, 59, 64, 67]]; BS = [41, 40, 38, 36]
    ML = [(0, 76, .75), (.75, 79, .75), (1.5, 81, 1), (3, 79, .5), (3.5, 76, .5), (4, 74, 1), (5.5, 71, .5), (6, 74, 1.5), (8, 72, .75), (8.75, 76, .75), (9.5, 77, 1), (11, 76, .5), (11.5, 72, .5), (12, 74, .5), (12.5, 76, .5), (13, 71, .5), (13.5, 67, 2)]
    for b in range(bars):
        o = b * 4; c = CH[b % 4]
        for i, n in enumerate(c): m.put(rhodes(n, 2.3 * m.b), o + i * .02, .16, (i - 2) * .15, "duck"); m.put(rhodes(n, 1.2 * m.b), o + 2.5 + i * .02, .12, (i - 2) * .15, "duck")
        for q, n in ((0, 0), (1.75, 0), (2.5, 7), (3.5, 12)): m.put(upright(BS[b % 4] + n, .6), o + q, .6 if q < 3 else .4, 0, "duck")
        for q in (0, 1.75, 2.5): m.kick(o + q, .85)
        for q in (1, 3): m.put(snare(m.r), o + q, .42, 0, "dry"); m.put(rim(m.r), o + q, .25)
        for q in range(8): m.put(hat(m.r, q == 7 and b % 2), o + q / 2, .30 if q % 2 == 0 else .20, .25, "dry")
        m.put(hat(m.r), o + 1.25, .12, .25, "dry")
    for rep in range(bars // 4):
        for q, n, d in ML: m.put(kalimba(n, 1.2), rep * 16 + q, .36, .12); rep and m.put(kalimba(n - 12, 1.), rep * 16 + q, .13, -.4)
    y = m.done(.05, 4); return y + .006 * lp(np.random.default_rng(1).standard_normal(y.shape[0]), 3000)[:, None]
def marimba_bounce(bars=16):
    m = Mix(bars, 112, .06, 7); RT = [45, 41, 48, 43]; CH = [[69, 72, 76], [65, 69, 72], [67, 72, 76], [67, 71, 74]]
    H = [(0, 81), (.75, 84), (1.5, 81), (2, 79), (2.75, 76), (3.5, 79), (4, 81), (4.75, 84), (5.5, 86), (6, 84), (6.75, 81), (8, 79), (8.75, 84), (9.5, 79), (10, 76), (10.75, 79), (11.5, 81), (12, 83), (12.75, 81), (13.5, 79), (14, 74), (14.75, 79)]
    for b in range(bars):
        o = b * 4; c = CH[b % 4]
        for q, d in ((0, 1.2), (1.5, .8), (2.5, .5), (3.25, .6)): m.put(b808(RT[b % 4] + (12 if q == 3.25 else 0), d * m.b), o + q, .62, 0, "duck")
        for q in (0, 1.5, 2.5): m.kick(o + q, .9)
        for q in (1, 3): m.put(clap(m.r), o + q, .5)
        for q in range(16): m.put(shaker(m.r), o + q / 4, (.42, .16, .28, .16)[q % 4], .35)
        for q in (.5, 1.25, 2, 3.5): m.put(rim(m.r), o + q, .16, -.4)
        for q in (.5, 1.5, 2.5, 3.5): [m.put(string(n, .22, .7, .98, i), o + q, .11, -.35) for i, n in enumerate(c)]
    for rep in range(bars // 4):
        for q, n in H: m.put(marimba(n), rep * 16 + q, .46, .1); m.put(marimba(n - 12), rep * 16 + q, .22, -.25); (rep % 2) and m.put(A.bell(n + 12, .6), rep * 16 + q, .06, .4)
    return m.done(.03)
def funky_detective(bars=16):
    m = Mix(bars, 102, .18, 9); R = [38, 38, 43, 45]; LICK = [(0, 0, .4), (.75, 0, .2), (1, 12, .2), (1.5, 10, .25), (2.25, 7, .2), (2.5, 5, .25), (3, 3, .25), (3.5, 5, .2), (3.75, 7, .2)]; ST = [[65, 69, 72], [65, 69, 72], [65, 70, 74], [64, 67, 73]]
    TUNE = [(0, 74, .5), (.5, 77, .25), (.75, 79, .25), (1, 80, .25), (1.25, 79, .5), (2, 77, .5), (2.5, 74, 1), (4, 74, .5), (4.5, 77, .25), (4.75, 79, .25), (5, 81, .75), (6, 79, .25), (6.25, 77, .75), (8, 82, .5), (8.5, 81, .25), (8.75, 79, .5), (9.5, 77, .5), (10, 79, 1), (12, 81, .5), (12.5, 79, .25), (12.75, 77, .25), (13, 76, .5), (13.5, 73, .5), (14, 74, 1.5)]
    for b in range(bars):
        o = b * 4; k = R[b % 4]
        for q, n, d in LICK: m.put(upright(k + n, d * m.b + .12), o + q, .66, 0, "duck")
        for q in (0, 1.75, 2.5): m.kick(o + q, .85)
        for q in (1, 3): m.put(snare(m.r), o + q, .5, 0, "dry"); m.put(snap(m.r), o + q, .3, .2)
        for q in range(8): m.put(hat(m.r, q == 3), o + q / 2, .30 if q % 2 == 0 else .22, .25, "dry")
        for q in (.5, 1.25, 2.75): [m.put(string(n, .11, .8, .97, i), o + q, .17, .4) for i, n in enumerate(ST[b % 4])]
        if b % 2: m.put(saws(ST[b % 4], .16, 2600), o + 3.5, .30, -.3); m.put(saws([n + 12 for n in ST[b % 4]], .1, 3000), o + 3.75, .2, -.3)
    for rep in range(bars // 4):
        for q, n, d in TUNE:
            x = string(n, d * m.b + .15, .75, .994) + .5 * lp(A.saw(hz(n), d * m.b + .15, 9), 1800) * .6; m.put(x * rel(tt(d * m.b + .15)[:len(x)], d * m.b + .15, .08), rep * 16 + q, .30, .05); (rep % 2) and m.put(A.bell(n, .8), rep * 16 + q, .12, -.4)
    return m.done(.035)
def treasure_map(bars=16):
    m = Mix(bars, 108, 0, 11); RT = [38, 38, 36, 34]; PAD = [[62, 65, 69], [62, 65, 69], [60, 64, 67], [58, 62, 65]]
    TUNE = [(0, 74, .5), (.5, 76, .5), (1, 77, .5), (1.5, 76, .25), (1.75, 74, .25), (2, 81, 1), (3, 79, .5), (3.5, 77, .5), (4, 76, .5), (4.5, 77, .5), (5, 74, 1), (6, 69, .5), (6.5, 72, .5), (7, 74, 1), (8, 76, .5), (8.5, 77, .5), (9, 79, .5), (9.5, 77, .25), (9.75, 76, .25), (10, 84, 1), (11, 81, .5), (11.5, 79, .5), (12, 77, .5), (12.5, 79, .25), (12.75, 77, .25), (13, 74, .5), (13.5, 72, .5), (14, 74, 1.6)]
    for b in range(bars):
        o = b * 4
        m.put(A.pad(PAD[b % 4], 4.3 * m.b), o, .5, 0, "duck")
        for q in (0, .75, 1.5, 2.5, 3): m.put(upright(RT[b % 4] + (7 if q == 2.5 else 0), .42), o + q, .5, 0, "duck")
        m.kick(o, .8); m.kick(o + 2.5, .7)
        for q, h, g in ((0, 0, .8), (.75, 1, .45), (1, 1, .6), (1.5, 0, .6), (2, 1, .5), (2.75, 1, .4), (3, 1, .65), (3.5, 1, .4)): m.put(frame(m.r, h), o + q, g * .7, (-.3, .3)[h])
        for q in (1, 3): m.put(clap(m.r), o + q, .34)
        for q in range(8): m.put(shaker(m.r), o + q / 2, .4 if q % 2 else .2, .45)
        for i, q in enumerate((.5, 1.25, 2.25, 3.25)): m.put(string(PAD[b % 4][i % 3] + 12, .35, .5, .988), o + q, .16, -.45)
    for rep in range(bars // 4):
        for q, n, d in TUNE:
            m.put(string(n, max(.5, d * m.b + .3), .85, .9955), rep * 16 + q, .42, .1); m.put(string(n, .4, .7, .99, 5), rep * 16 + q + .012, .15, -.3)
            (rep % 2) and m.put(whistle(n, d * m.b, m.r), rep * 16 + q, .10, .3)
    return m.done(.05, 4)
BEATS = [("1", "Whistle Walk", whistle_walk), ("2", "Cozy Lo-Fi", cozy_lofi), ("3", "Marimba Bounce", marimba_bounce), ("4", "Funky Detective", funky_detective), ("5", "Treasure Map", treasure_map)]

def one(job):
    num, name, f, d, out, voice, env, lift, n, secs = job
    y = f(); y = np.tile(y, (int(np.ceil(n / len(y))), 1))[:n]; y *= .11 / np.sqrt((y ** 2).mean()); fade = np.clip((n - np.arange(n)) / (1.2 * SR), 0, 1)
    mix = voice[:, None] * .85 + y * ((1 - .42 * env) * lift * fade)[:, None]; mix *= .95 / np.abs(mix).max()
    w = f"{out}/{num}.wav"; wavfile.write(w, SR, (mix * 32767).astype(np.int16)); o = f"{out}/Sample {num} - {name}.mp4"
    font = subprocess.run(["fc-match", "-f", "%{file}", "Inter:weight=210"], capture_output=True, text=True).stdout
    box = f"drawtext=fontfile={font}:text='{num}. {name}':fontsize=62:fontcolor=white:box=1:boxcolor=black@0.85:boxborderw=24:x=(w-tw)/2:y=1640"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{d}/build/final.mp4", "-i", w, "-t", str(secs), "-map", "0:v", "-map", "1:a", "-vf", box + ",scale=720:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", o], check=True); os.remove(w); return o
def export(beats, d, out, cut=13.9, tail=9.0):
    from concurrent.futures import ProcessPoolExecutor
    d = d.rstrip("/"); os.makedirs(out, exist_ok=True); v = json.load(open(f"{d}/video.json")); voice, tl = A.make_voice(v, d); voice = hp(voice, 70); voice /= np.abs(voice).max(); n = int((cut + tail) * SR); voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]; voice[int(cut * SR):] = 0
    env = uniform_filter1d(np.clip(uniform_filter1d(np.abs(voice), int(.12 * SR)) / .07, 0, 1), int(.24 * SR)); lift = np.interp(np.arange(n) / SR, [cut - .2, cut + .5], [1, 1.75])
    with ProcessPoolExecutor(3) as ex:
        for o in ex.map(one, [(*b, d, out, voice, env, lift, n, cut + tail) for b in beats]): print(o)
if __name__ == "__main__": export(BEATS, sys.argv[1], sys.argv[2])
