"""Procedural score + SFX for the loop. Everything wraps modulo 60 s so the audio loops seamlessly.
Usage: python3 audio.py build/sfx.json build/audio.wav [build/narration/segments.json]
"""
import json, sys, wave
import numpy as np

SR = 44100
D = 60.0
N = int(SR * D)
rng = np.random.default_rng(3)
out = np.zeros((N, 2))


def add(sig, t, gain=1.0, pan=0.0):
    """mix mono sig at time t (seconds), wrapping around the loop point"""
    i0 = int(round(t * SR)) % N
    sig = sig * gain
    l, r = sig * (1 - max(0, pan)), sig * (1 + min(0, pan))
    n = len(sig)
    idx = (np.arange(n) + i0) % N
    np.add.at(out[:, 0], idx, l)
    np.add.at(out[:, 1], idx, r)


def tt(dur):
    return np.arange(int(dur * SR)) / SR


def env(dur, a=0.005, dec=8.0):
    x = tt(dur)
    return np.minimum(1, x / a) * np.exp(-x * dec)


def band(sig, lo, hi):
    F = np.fft.rfft(sig)
    f = np.fft.rfftfreq(len(sig), 1 / SR)
    F[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(F, len(sig))


def noise(dur):
    return rng.standard_normal(int(dur * SR))


def sweep(f0, f1, dur, shape='exp'):
    x = tt(dur)
    f = f0 * (f1 / f0) ** (x / dur) if shape == 'exp' else f0 + (f1 - f0) * x / dur
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def pluck(freq, dur=1.2, bright=1.0, dec=3.5):
    x = tt(dur)
    s = sum((bright ** (h - 1)) / h * np.sin(2 * np.pi * freq * h * x) * np.exp(-x * dec * h * 0.7) for h in range(1, 7))
    return s * np.minimum(1, x / 0.003)


def mix(*sigs):
    n = max(len(x) for x in sigs); o = np.zeros(n)
    for x in sigs: o[:len(x)] += x
    return o


def norm(s):
    return s / (np.max(np.abs(s)) + 1e-9)


# ---------------- SFX ----------------
def sfx(kind):
    if kind == 'tip':
        return mix(norm(band(noise(0.04), 2000, 6000)) * env(0.04, 0.001, 90) * 0.25, pluck(1760, 0.15, 0.3, 30) * 0.12)
    if kind == 'bump':
        return mix(sweep(110, 40, 0.35) * env(0.35, 0.002, 9), norm(band(noise(0.1), 100, 900)) * env(0.1, 0.001, 40) * 0.6)
    if kind == 'alert':
        return mix((pluck(1318, 0.6, 0.6, 5) + pluck(1976, 0.6, 0.5, 5)) * 0.5, sweep(300, 900, 0.25) * env(0.25, 0.01, 8) * 0.3)
    if kind == 'alert2':
        a = pluck(988, 0.4, .6, 6); b = pluck(1480, 0.5, .6, 6)
        s = np.zeros(int(0.65 * SR)); s[:len(a)] += a; s[int(.12 * SR):int(.12 * SR) + len(b)] += b
        return s * 0.6
    if kind == 'blip':
        return sweep(500, 1100, 0.07) * env(0.07, 0.002, 25) * 0.35
    if kind == 'shout':
        x = tt(0.5); return np.sign(np.sin(2 * np.pi * 220 * x * (1 + 0.03 * np.sin(30 * x)))) * env(0.5, 0.01, 6) * 0.12
    if kind == 'clank':
        s = np.zeros(int(0.8 * SR))
        for k, o in enumerate([0, 0.18, 0.33]):
            x = tt(0.4); h = sum(np.sin(2 * np.pi * f * x) for f in (1230 + 90 * k, 1870, 2650, 3310)) * np.exp(-x * 14)
            s[int(o * SR):int(o * SR) + len(h)] += h * 0.25
        return s
    if kind in ('fwip', 'whoosh', 'fan', 'flap'):
        d = {'fwip': 0.22, 'whoosh': 0.45, 'fan': 0.3, 'flap': 0.18}[kind]
        x = tt(d); e = np.sin(np.pi * x / d) ** 2
        lo, hi = (1500, 7000) if kind == 'fwip' else (400, 3500)
        return norm(band(noise(d), lo, hi)) * e * (0.55 if kind != 'flap' else 0.3)
    if kind == 'smack':
        return norm(band(noise(0.08), 600, 5000)) * env(0.08, 0.001, 50) * 0.7
    if kind == 'bonk':
        wood = sweep(820, 420, 0.18) * env(0.18, 0.001, 22)
        boing = np.sin(2 * np.pi * np.cumsum(260 + 60 * np.sin(2 * np.pi * 14 * tt(0.5)) * np.exp(-tt(0.5) * 3)) / SR) * env(0.5, 0.01, 6)
        return mix(wood, boing * 0.45) * 0.9
    if kind == 'boing':
        return np.sin(2 * np.pi * np.cumsum(500 - 250 * tt(0.4) + 40 * np.sin(2 * np.pi * 10 * tt(0.4))) / SR) * env(0.4, 0.01, 6) * 0.4
    if kind == 'crumple':
        s = np.zeros(int(0.6 * SR))
        for _ in range(40):
            o = int(rng.random() * 0.5 * SR); g = norm(band(noise(0.02), 1500, 8000)) * env(0.02, 0.001, 120)
            s[o:o + len(g)] += g * rng.random()
        return s * 0.5
    if kind == 'whirr':
        x = tt(1.6); return norm(band(noise(1.6), 300, 2500)) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * x)) * np.sin(np.pi * x / 1.6) * 0.45
    if kind == 'flop':
        return mix(sweep(140, 50, 0.3) * env(0.3, 0.002, 12) * 0.8, norm(band(noise(0.12), 200, 2000)) * env(0.12, 0.001, 30) * 0.4)
    if kind == 'gust':
        x = tt(1.8); return norm(band(noise(1.8), 150, 2200)) * np.sin(np.pi * x / 1.8) ** 1.5 * 0.6
    if kind == 'tap':
        return norm(band(noise(0.03), 1000, 5000)) * env(0.03, 0.001, 80) * 0.3
    if kind in ('fold', 'paper'):
        d = 0.3 if kind == 'fold' else 0.45
        s = norm(band(noise(d), 1200, 9000)) * env(d, 0.002, 10) * 0.45
        if kind == 'fold':
            s = mix(s, sweep(600, 1500, d) * env(d, 0.005, 14) * 0.2)
        return s
    if kind == 'tada':
        s = np.zeros(int(1.4 * SR))
        for k, f in enumerate([523, 659, 784, 1047]):
            p = pluck(f, 1.1, 0.7, 2.5); o = int(k * 0.07 * SR); s[o:o + len(p)] += p * 0.35
        return s
    if kind == 'pop2':
        return sweep(300, 1400, 0.06) * env(0.06, 0.001, 30) * 0.45
    if kind == 'fwump':
        return mix(sweep(120, 55, 0.3) * env(0.3, 0.003, 10) * 0.6, sfx('paper') * 0.6)
    if kind == 'poof':
        x = tt(0.4); return norm(band(noise(0.4), 200, 1800)) * np.sin(np.pi * x / 0.4) * np.exp(-x * 4) * 0.5
    if kind == 'leaf':
        x = tt(0.8); return norm(band(noise(0.8), 3000, 9000)) * np.sin(np.pi * x / 0.8) ** 2 * 0.12
    if kind == 'shing':
        x = tt(0.9); return mix(sum(np.sin(2 * np.pi * f * x) for f in (2400, 3150, 4100)) * env(0.9, 0.01, 5) * 0.12, norm(band(noise(0.25), 3000, 9000)) * env(0.25, 0.01, 10) * 0.2)
    if kind == 'taiko':
        return taiko(1.3)
    return sfx('pop2')


def taiko(g=1.0):
    x = tt(0.8)
    return mix(np.sin(2 * np.pi * np.cumsum(90 * np.exp(-x * 3) + 55) / SR) * np.exp(-x * 5), norm(band(noise(0.8), 60, 600)) * np.exp(-x * 25) * 0.4) * g


# ---------------- music ----------------
# D minor pentatonic (yo/in flavour), 120 bpm => beat 0.5 s
SC = [146.83, 174.61, 196.0, 220.0, 261.63]
def note(deg, octv=0):
    return SC[deg % 5] * 2 ** (octv + deg // 5)

B = 0.5
def music():
    R = np.random.default_rng(11)
    # sneak: tiptoe pizzicato (t in [-4, 3] -> wraps)
    motif = [0, None, 2, None, 3, None, 2, 4]  # eighths
    for bt in np.arange(-4.0, 3.0, B / 2):
        k = int(round(bt / (B / 2))) % 8
        if motif[k] is not None:
            add(pluck(note(motif[k], 1), 0.25, 0.4, 14), bt, 0.22, -0.2)
        if k % 2 == 0:
            add(pluck(note(0 if k < 4 else 3, -1), 0.3, 0.3, 12), bt, 0.3, 0.1)
    # insults groove 7.5 .. 29.5
    for bt in np.arange(7.5, 29.5, B / 2):
        k = int(round((bt - 7.5) / (B / 2))) % 16
        if k % 4 == 0:
            add(pluck(note([0, 3, 2, 4][(k // 4)], -1), 0.5, 0.3, 6), bt, 0.28)
        if k in (2, 6, 7, 11, 14):
            add(pluck(note(int(R.integers(0, 7)), 1), 0.6, 0.6, 5), bt, 0.12, float(R.uniform(-.5, .5)))
        add(norm(band(noise(0.03), 5000, 10000)) * env(0.03, 0.001, 70), bt, 0.05 if k % 2 else 0.08, 0.3)
    # fight 29.5 .. 50
    for bt in np.arange(30.0, 50.0, B / 4):
        k = int(round((bt - 30.0) / (B / 4))) % 16
        if k in (0, 6, 8, 12):
            add(taiko(), bt, 0.55 if k == 0 else 0.4)
        if k % 2 == 0:
            add(pluck(note(int(R.integers(0, 10)), 1), 0.3, 0.7, 9), bt, 0.11, float(R.uniform(-.6, .6)))
        if k % 4 == 0:
            add(pluck(note([0, 0, 3, 4][(k // 4)], -1), 0.4, 0.4, 7), bt, 0.3)
        if k % 4 == 2:
            add(norm(band(noise(0.05), 2000, 8000)) * env(0.05, 0.001, 50), bt, 0.08)
    # victory 50.5 .. 55.5: gentle arpeggios
    for j, bt in enumerate(np.arange(50.5, 55.5, B / 2)):
        add(pluck(note([0, 2, 4, 5, 7, 5, 4, 2][j % 8], 0), 1.0, 0.6, 3), bt, 0.12, 0.3 * np.sin(j))


def load_narration(segfile):
    """storybook narrator: mono voice, lightly warmed with a small-room echo; returns (voice bus, duck envelope)"""
    voice = np.zeros(N); act = np.zeros(N)
    for s in json.load(open(segfile)):
        with wave.open(s['file']) as r:
            sr = r.getframerate(); v = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(float) / 32768
        v = np.interp(np.arange(0, len(v), sr / SR), np.arange(len(v)), v)  # resample to 44.1k
        v = v / (np.sqrt(np.mean(v ** 2)) + 1e-9) * 0.16
        room = v.copy()
        for d, g in ((0.031, 0.18), (0.047, 0.12), (0.073, 0.08), (0.11, 0.05)):
            k = int(d * SR); room[k:] += v[:-k] * g
        i0 = int(s['start'] * SR); idx = (np.arange(len(room)) + i0) % N
        np.add.at(voice, idx, room); act[idx] = 1
    # smooth duck envelope (attack/release ~120 ms)
    k = int(0.12 * SR); ker = np.ones(k) / k
    env = np.convolve(np.concatenate([act[-k:], act, act[:k]]), ker, 'same')[k:-k]
    return voice, np.clip(env, 0, 1)


def main(evfile, outfile, segfile=None):
    global out
    music()
    mus = out.copy(); out[:] = 0
    for t, kind in json.load(open(evfile)):
        add(sfx(kind), t, 0.9, float(rng.uniform(-0.25, 0.25)))
    fx = out.copy()
    if segfile:
        voice, duck = load_narration(segfile)
        mus *= (1 - 0.55 * duck)[:, None]
        fx *= (1 - 0.3 * duck)[:, None]
        out = mus * 0.8 + fx * 0.75 + voice[:, None] * 1.0
    else:
        out = mus + fx
    # gentle limiter
    peak = np.max(np.abs(out))
    y = np.tanh(out / peak * 1.4) / np.tanh(1.4) * 0.89
    pcm = (y * 32767).astype(np.int16)
    with wave.open(outfile, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print('wrote', outfile, 'peak', peak)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
