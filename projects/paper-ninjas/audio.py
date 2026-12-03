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
    if kind in ('tickN', 'tickS', 'tickB'):  # dialogue typewriter blips
        f = {'tickN': 880, 'tickS': 520, 'tickB': 390}[kind] * (1 + 0.08 * rng.standard_normal())
        x = tt(0.035); return np.sign(np.sin(2 * np.pi * f * x)) * np.exp(-x * 60) * 0.10
    if kind == 'rate':
        return mix(*(np.pad(pluck(f, 0.6, 0.6, 5) * 0.3, (int(i * 0.06 * SR), 0)) for i, f in enumerate((1047, 1319, 1568))))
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


# ---------------- music: original whimsical jazz-swing score ----------------
BPM = 120; B = 60 / BPM          # beat = 0.5 s, bar = 2 s
SW = 2 / 3                        # swing: off-beat eighth lands 2/3 through the beat
NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}
def hz(name):                     # 'A4' -> 440
    n, o = name[:-1], int(name[-1]); return 440 * 2 ** ((NOTE[n] + 12 * o - 57) / 12)
def mid(m): return 440 * 2 ** ((m - 69) / 12)

def bass(f, dur=0.45):            # plucked upright bass
    x = tt(dur + 0.2); e = np.exp(-x * 5) * np.minimum(1, x / 0.004)
    s = sum(a * np.sin(2 * np.pi * f * h * x) for h, a in ((1, 1), (2, .5), (3, .22), (4, .1)))
    thump = np.sin(2 * np.pi * 60 * x) * np.exp(-x * 40) * .5
    return (s * e + thump) * np.minimum(1, (dur + 0.2 - x) / 0.05)
def piano(fs, dur=0.6):           # chord stab, slightly inharmonic partials
    x = tt(dur + 0.3); out_ = np.zeros(len(x))
    for f in fs:
        for h, a in ((1, 1), (2, .45), (3, .2), (4, .12), (5, .06)):
            out_ += a * np.sin(2 * np.pi * f * h * (1 + 0.0004 * h * h) * x) * np.exp(-x * (2.2 + h * 1.2))
    return out_ * np.minimum(1, x / 0.003) * np.minimum(1, (dur + 0.3 - x) / 0.08) / len(fs)
def marimba(f, dur=0.5):
    x = tt(dur); return (np.sin(2 * np.pi * f * x) * np.exp(-x * 7) + .35 * np.sin(2 * np.pi * f * 4 * x) * np.exp(-x * 30)) * np.minimum(1, x / 0.002)
def clarinet(f, dur=0.4, vib=1.0):  # woody odd harmonics with delayed vibrato
    x = tt(dur); v = 1 + 0.006 * vib * np.sin(2 * np.pi * 5.5 * x) * np.minimum(1, x / 0.25)
    ph = 2 * np.pi * f * np.cumsum(v) / SR
    s = sum(a * np.sin(h * ph) for h, a in ((1, 1), (3, .45), (5, .22), (7, .1), (9, .05)))
    return s * np.minimum(1, x / 0.03) * np.minimum(1, (dur - x) / 0.06)
def brass(f, dur=0.3, bright=1.0):  # muted-trumpet-ish stab: brightness swells with the attack
    x = tt(dur); env = np.minimum(1, x / 0.02) * np.minimum(1, (dur - x) / 0.05)
    br = np.minimum(1, x / 0.06) * bright
    s = sum((br ** (h / 3)) / h * np.sin(2 * np.pi * f * h * x * (1 + 0.003 * np.sin(2 * np.pi * 6 * x))) for h in range(1, 9))
    return s * env
def ride(): x = tt(0.5); return norm(band(noise(0.5), 5000, 12000)) * np.exp(-x * 9) * .5 + np.sin(2 * np.pi * 3300 * x) * np.exp(-x * 12) * .08
def brush(): x = tt(0.18); return norm(band(noise(0.18), 1500, 7000)) * np.sin(np.pi * x / 0.18) ** 2 * .35
def snare(): x = tt(0.2); return norm(band(noise(0.2), 900, 6000)) * np.exp(-x * 22) * .7 + np.sin(2 * np.pi * 190 * x) * np.exp(-x * 30) * .4
def kick(): x = tt(0.3); return np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-x * 30)) / SR) * np.exp(-x * 10)
def snap(): x = tt(0.06); return norm(band(noise(0.06), 1800, 6000)) * np.exp(-x * 90)

def sw(bar, beat):  # time of a swung position inside a 2-s bar; beat may be k or k+0.5
    k = int(beat); return bar * 4 * B + (k + (SW if beat - k else 0)) * B

# chord tables (MIDI)
CH = {'F6': [53, 57, 60, 62], 'Dm7': [50, 53, 57, 60], 'Gm7': [55, 58, 62, 65], 'C7': [48, 52, 55, 58],
      'Bb6': [46, 50, 53, 55], 'Dm': [50, 53, 57], 'Bb7': [46, 50, 53, 56], 'A7': [45, 49, 52, 55], 'Gm': [55, 58, 62]}
BASS_WALK = {'F6': [41, 45, 48, 50], 'Dm7': [38, 41, 45, 44], 'Gm7': [43, 46, 50, 49], 'C7': [36, 40, 43, 42],
             'Bb6': [34, 38, 41, 40], 'Dm': [38, 41, 45, 44], 'Bb7': [34, 38, 41, 44], 'A7': [33, 37, 40, 39], 'Gm': [43, 46, 50, 49]}

def music():
    # --- sneak (story time -4 .. 3, wraps across the loop): tiptoe staccato bass + finger snaps, D minor
    sneak_bass = [38, None, 41, None, 42, None, 43, None]  # D . F . F# . G .  (chromatic creep)
    sneak_mel = [74, None, None, 77, None, 76, 74, None]
    for j, bt in enumerate(np.arange(-4.0, 3.0, B / 2)):
        k = j % 8; bar_k = (j // 8) % 2
        if sneak_bass[k] is not None: add(bass(mid(sneak_bass[k] + (2 if bar_k else 0)), 0.18), bt, 0.55)
        if k in (2, 6): add(snap(), bt, 0.35, 0.4)
        if sneak_mel[k] is not None and bar_k == 1: add(clarinet(mid(sneak_mel[k] - 12), 0.16, 0.2), bt + 0.02, 0.13, -0.3)
        if k == 0: add(piano([mid(m) for m in CH['Dm']], 0.12), bt + 0.01, 0.12, 0.2)
    # bump stinger at 3.0: piano cluster + crash
    add(piano([mid(m) for m in (50, 56, 62, 63, 68)], 0.9), 3.0, 0.5)
    add(norm(band(noise(1.5), 3000, 11000)) * np.exp(-tt(1.5) * 3), 3.0, 0.25)
    # tiny suspense: low tremolo bass note while the leaf falls (4.4 - 7.0)
    x = tt(2.6); add(np.sin(2 * np.pi * mid(38) * x) * (0.5 + 0.5 * np.sin(2 * np.pi * 8 * x)) * np.sin(np.pi * x / 2.6), 4.4, 0.1)

    # --- banter swing 7.2 .. 29.5 (bars start 7.5): F6 Dm7 Gm7 C7 ; walking bass, piano comp, brushes, melody
    prog = ['F6', 'Dm7', 'Gm7', 'C7']
    melA = [(0, 72, .4), (0.5, 74, .2), (1, 77, .45), (2.5, 76, .2), (3, 74, .4),  # bar 1
            (0, 72, .25), (0.5, 69, .25), (1, 65, .6), (3, 67, .3), (3.5, 69, .2),  # bar 2
            (0, 70, .4), (1, 74, .25), (1.5, 72, .25), (2, 70, .45), (3, 67, .4),   # bar 3
            (0, 72, .7), (2, 64, .25), (2.5, 65, .25), (3, 67, .25), (3.5, 69, .25)]  # bar 4
    bar_of = [0] * 5 + [1] * 5 + [2] * 5 + [3] * 5
    t0 = 7.5
    nb = int((29.4 - t0) / (4 * B))
    for b_ in range(nb):
        c = prog[b_ % 4]; base = t0 + b_ * 4 * B
        for k, m in enumerate(BASS_WALK[c]): add(bass(mid(m)), base + k * B, 0.5)
        for beat in (1.5, 3):  # Charleston-ish comp
            add(piano([mid(m + 12) for m in CH[c]], 0.25), base + (sw(0, beat)), 0.22, 0.25)
        for beat in (0, 1, 1.5, 2, 3, 3.5):
            add(ride() if beat in (0, 1, 2, 3) else brush(), base + sw(0, beat), 0.12 if beat in (1, 3) else 0.08, -0.3)
        for k in (1, 3): add(brush(), base + k * B, 0.18, 0.3)
        phrase = b_ // 4
        inst = marimba if phrase % 2 == 0 else (lambda f, d: clarinet(f, d + 0.1))
        for (beat, m, d), bi in zip(melA, bar_of):
            if bi != b_ % 4: continue
            if phrase == 2 and bi == 3: m += 5 if m < 70 else 0  # small variation
            add(inst(mid(m), d + 0.05), base + sw(0, beat), 0.2 if inst is marimba else 0.11, 0.15)

    # --- battle swing 30 .. 49 : Dm Bb7 Gm A7, driving bass in eighths, snare backbeat, brass riff
    prog = ['Dm', 'Bb7', 'Gm', 'A7']
    riff = [(0, 62, .15), (0.5, 65, .15), (1, 69, .3), (2, 67, .15), (2.5, 65, .15), (3, 62, .3), (3.5, 61, .12)]
    t0 = 29.5
    add(snare(), 29.5, 0.6); add(kick(), 29.5, 0.8)
    for b_ in range(int((49.0 - t0) / (4 * B))):
        c = prog[b_ % 4]; base = t0 + b_ * 4 * B
        walk = BASS_WALK[c]
        for k in range(8): add(bass(mid(walk[k // 2] + (12 if k % 2 else 0)), 0.2), base + sw(0, k / 2), 0.45)
        for k in (0, 2): add(kick(), base + k * B, 0.55)
        for k in (1, 3): add(snare(), base + k * B, 0.4, 0.1)
        for beat in (0, 1, 1.5, 2, 3, 3.5): add(ride(), base + sw(0, beat), 0.13, -0.3)
        add(piano([mid(m + 12) for m in CH[c]], 0.18), base + sw(0, 1.5), 0.2, 0.25)
        tr = 0 if b_ % 4 != 1 else -4
        if b_ % 2 == 0:
            for beat, m, d in riff: add(brass(mid(m + tr), d + 0.05), base + sw(0, beat), 0.16, -0.15)
        else:
            for beat in (0.5, 1.5, 3): add(brass(mid(CH[c][-1] + 12), 0.14), base + sw(0, beat), 0.12, -0.15)
    # --- victory fanfare at 48.75 then gentle outro until 55.4
    fan = [(0, 65, .14), (0.17, 69, .14), (0.34, 72, .14), (0.51, 77, .7)]
    for dt, m, d in fan: add(brass(mid(m), d, 1.2), 48.75 + dt, 0.25); add(brass(mid(m - 12), d, 0.8), 48.75 + dt, 0.12)
    add(norm(band(noise(1.2), 3000, 11000)) * np.exp(-tt(1.2) * 3), 49.26, 0.2)
    for k in range(10): add(snare(), 48.3 + k * 0.045, 0.12 + k * 0.02)
    prog = ['F6', 'Bb6', 'F6', 'C7', 'F6']
    for b_, c in enumerate(prog[:3]):
        base = 50.0 + b_ * 4 * B
        for k, m in enumerate(BASS_WALK[c]): add(bass(mid(m)), base + k * B, 0.4)
        add(piano([mid(m + 12) for m in CH[c]], 0.5), base, 0.2, 0.25)
        for k, m in enumerate([72, 77, 81, 77, 74, 72, 69, 72]):
            add(marimba(mid(m + (5 if c == 'Bb6' else 0) - (12 if k > 5 else 0)), 0.3), base + sw(0, k / 2), 0.14, 0.2)
        for beat in (1, 3): add(brush(), base + beat * B, 0.15)
    # final tag at 55.4: little "ba-dum" then silence into the sneak
    add(piano([mid(m) for m in (53, 57, 60, 65)], 0.4), 55.25, 0.35); add(bass(mid(41), 0.3), 55.25, 0.5)


def load_narration(segfile):
    """storybook narrator: mono voice, lightly warmed with a small-room echo; returns (voice bus, duck envelope)"""
    voice = np.zeros(N); act = np.zeros(N)
    for s in json.load(open(segfile)):
        with wave.open(s['file']) as r:
            sr = r.getframerate(); v = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(float) / 32768
        v = np.interp(np.arange(0, len(v), sr / SR), np.arange(len(v)), v)  # resample to 44.1k
        v = v / (np.sqrt(np.mean(v ** 2)) + 1e-9) * 0.2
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
        mus *= (1 - 0.68 * duck)[:, None]
        fx *= (1 - 0.4 * duck)[:, None]
        out = mus * 0.8 + fx * 0.75 + voice[:, None] * 1.0
    else:
        out = mus + fx
    # gentle limiter
    peak = np.percentile(np.abs(out), 99.97)
    y = np.tanh(out / peak * 1.4) * 0.93  # soft-clip, never exceeds full scale
    pcm = (y * 32767).astype(np.int16)
    with wave.open(outfile, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print('wrote', outfile, 'peak', peak)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
