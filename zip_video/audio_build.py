"""Builds the full 60 s looping soundtrack: VO + synthesized SFX + 120 BPM music.
Everything is mixed into a circular buffer so tails wrap around -> sample-continuous loop.
Outputs: audio/mix_raw.wav (float), audio/vo_meta.json (clip lengths, words, envelopes)."""
import json, subprocess, os
import numpy as np
from scipy.signal import butter, sosfilt, lfilter
from timeline import *

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, 'audio')
N = int(T * SR)
rng = np.random.default_rng(7)


def read_audio(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def write_wav(path, x, ch=1):
    x = np.asarray(x, np.float32)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ac', str(ch), '-ar', str(SR), '-i', '-',
                    '-c:a', 'pcm_f32le', path], input=x.tobytes(), check=True)


def tt(d):
    return np.arange(int(d * SR)) / SR


def env_ad(n, a=0.005, d=None, curve=4.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    if d is None:
        d = n / SR
    e *= np.exp(-curve * t / d)
    return e


def fade_edges(x, ms=4):
    k = min(len(x) // 2, int(SR * ms / 1000))
    if k > 0:
        r = np.linspace(0, 1, k)
        x[:k] *= r
        x[-k:] *= r[::-1]
    return x


def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype='band', fs=SR, output='sos')
    return sosfilt(sos, x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, btype='low', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, btype='high', fs=SR, output='sos'), x)


def osc(freq, wave='sine'):
    ph = 2 * np.pi * np.cumsum(freq) / SR
    if wave == 'sine':
        return np.sin(ph)
    if wave == 'square':
        return np.tanh(4 * np.sin(ph))
    if wave == 'saw':
        return 2 * ((ph / (2 * np.pi)) % 1.0) - 1
    if wave == 'tri':
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1.0) - 1) - 1


class Bus:
    def __init__(self):
        self.x = np.zeros(N)

    def add(self, sig, t0, gain=1.0):
        sig = fade_edges(np.array(sig, dtype=np.float64)) * gain
        i0 = int(round(t0 * SR)) % N
        idx = (i0 + np.arange(len(sig))) % N   # circular -> wraps across loop point
        np.add.at(self.x, idx, sig)


# ---------------------------------------------------------------- SFX
def sfx_boop():
    t = tt(0.13)
    f = 980 * np.exp(-2.5 * t)
    return osc(f) * env_ad(len(t), 0.004, 0.13, 3) * 0.55


def sfx_cricket():
    out = []
    for g in range(2):
        t = tt(0.32)
        carrier = np.sin(2 * np.pi * 4600 * t) + 0.3 * np.sin(2 * np.pi * 9200 * t)
        pulses = (np.sin(2 * np.pi * 28 * t) > 0.2).astype(float)
        pulses = lp(pulses, 300)
        e = np.minimum(1, t / 0.02) * np.minimum(1, (0.32 - t) / 0.05)
        out.append(carrier * pulses * e * 0.35)
        out.append(np.zeros(int(0.15 * SR)))
    return np.concatenate(out)


def sfx_pop():
    n = int(0.35 * SR)
    noise = rng.standard_normal(n)
    e = env_ad(n, 0.0005, 0.06, 5)
    crack = hp(noise, 1200) * e
    t = tt(0.35)
    thump = np.sin(2 * np.pi * 110 * np.exp(-6 * t) * t * 3) * env_ad(n, 0.001, 0.15, 6)
    return np.tanh(1.6 * (crack * 1.1 + thump * 0.9)) * 0.9


def sfx_whoosh(d=0.9, up=True):
    n = int(d * SR)
    noise = rng.standard_normal(n)
    t = tt(d)
    out = np.zeros(n)
    segs = 24
    for s in range(segs):
        a, b = s * n // segs, (s + 1) * n // segs
        u = s / (segs - 1)
        fc = 300 * (14 ** (u if up else 1 - u))
        seg = bp(noise, fc * 0.6, min(fc * 1.6, 20000))[a:b]
        out[a:b] = seg
    e = np.sin(np.pi * t / d) ** 1.5
    return out * e * 1.3


def sfx_bonk():
    t = tt(0.6)
    n = len(t)
    pitch = np.exp(-1.0 * t)
    s = (np.sin(2 * np.pi * 420 * pitch * t) * 1.0 + np.sin(2 * np.pi * 1130 * t) * 0.5 * np.exp(-12 * t)
         + np.sin(2 * np.pi * 2310 * t) * 0.3 * np.exp(-20 * t))
    click = hp(rng.standard_normal(n), 2000) * env_ad(n, 0.0003, 0.01, 6)
    boing = np.sin(2 * np.pi * (180 + 40 * np.sin(2 * np.pi * 9 * t)) * t) * np.exp(-4 * t) * 0.6
    return np.tanh(1.5 * (s * env_ad(n, 0.001, 0.6, 5) + click * 0.8 + boing)) * 0.95


def sfx_siren(d):
    t = tt(d)
    f = 700 + 450 * (0.5 - 0.5 * np.cos(2 * np.pi * t / 1.0))  # period 1 s
    s = osc(f, 'square') * 0.6 + osc(f * 2.01, 'sine') * 0.2
    s = lp(s, 3500)
    e = np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.05)
    return s * e * 0.35


def sfx_beep(f=1200, d=0.14):
    t = tt(d)
    return osc(np.full(len(t), f), 'square') * env_ad(len(t), 0.002, d, 1.5) * 0.4


def sfx_shatter():
    d = 3.2
    n = int(d * SR)
    t = tt(d)
    out = np.zeros(n)
    # boom
    out += np.sin(2 * np.pi * 55 * t * np.exp(-0.4 * t)) * np.exp(-1.8 * t) * 1.0
    # noise crash
    out += hp(rng.standard_normal(n), 2500) * np.exp(-2.2 * t) * 0.6
    # glass tinkles
    for _ in range(140):
        t0 = rng.uniform(0, 2.4) ** 1.6 / (2.4 ** 0.6)
        f = rng.uniform(2500, 5200)
        dd = rng.uniform(0.05, 0.3)
        tk = tt(dd)
        ping = (np.sin(2 * np.pi * f * tk) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tk)) * np.exp(-tk * 30 / dd * 0.25)
        i = int(t0 * SR)
        j = min(n, i + len(ping))
        out[i:j] += ping[:j - i] * rng.uniform(0.08, 0.3) * np.exp(-0.9 * t0)
    return np.tanh(1.3 * out) * 0.95


def sfx_rewind(d):
    t = tt(d)
    f = 250 * np.exp(np.log(7) * t / d) * (1 + 0.15 * np.sin(2 * np.pi * 11 * t))
    s = osc(f, 'saw') * 0.35 + osc(f * 1.5, 'square') * 0.15
    s = bp(s, 200, 6000)
    hiss = hp(rng.standard_normal(len(t)), 3000) * 0.08
    chop = 0.75 + 0.25 * np.sign(np.sin(2 * np.pi * 14 * t))
    chop = lp(chop, 200)
    e = np.minimum(1, t / 0.15) * np.minimum(1, (d - t) / 0.08)
    return (s * chop + hiss) * e * 0.8


def sfx_sigh():
    d = 1.0
    n = int(d * SR)
    t = tt(d)
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    segs = 16
    for s in range(segs):
        a, b = s * n // segs, (s + 1) * n // segs
        fc = 1300 - 700 * s / segs
        out[a:b] = bp(noise, fc * 0.5, fc * 1.5)[a:b]
    e = np.sin(np.pi * np.minimum(1, t / d)) ** 2
    return out * e * 0.25


def sfx_whistle():
    notes = [(0, 72), (0.18, 76), (0.36, 79), (0.54, 76), (0.72, 84), (1.05, 79)]
    out = np.zeros(int(1.4 * SR))
    for i, (t0, m) in enumerate(notes):
        d = 0.17 if i < 5 else 0.3
        t = tt(d)
        f = 440 * 2 ** ((m - 69) / 12) * (1 + 0.012 * np.sin(2 * np.pi * 6 * t))
        s = osc(f) * np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.03)
        s += 0.03 * hp(rng.standard_normal(len(t)), 4000) * np.minimum(1, t / 0.02)
        a = int(t0 * SR)
        out[a:a + len(s)] += s * 0.3
    return out


def sfx_swish(d=0.25):
    return sfx_whoosh(d, up=True) * 0.6


def sfx_crack():
    d = 1.6
    n = int(d * SR)
    t = tt(d)
    rumble = lp(rng.standard_normal(n), 120) * 6 * np.exp(-1.2 * t)
    cr = np.zeros(n)
    for _ in range(25):
        i = int(rng.uniform(0, 0.5) * SR)
        k = int(0.02 * SR)
        cr[i:i + k] += hp(rng.standard_normal(k), 1500) * np.exp(-np.arange(k) / k * 5) * rng.uniform(0.3, 0.8)
    return np.tanh(rumble + cr) * 0.9


def sfx_sparkle():
    out = np.zeros(int(1.2 * SR))
    for i, m in enumerate([84, 88, 91, 96, 91, 96, 100]):
        t = tt(0.5)
        f = 440 * 2 ** ((m - 69) / 12)
        s = np.sin(2 * np.pi * f * t) * np.exp(-6 * t)
        a = int(i * 0.09 * SR)
        out[a:a + len(s)] += s * 0.22
    return out


def sfx_fall(d=0.7):
    t = tt(d)
    f = 2200 * np.exp(-np.log(3) * t / d)
    return osc(f) * np.minimum(1, t / 0.05) * 0.25


def sfx_boing():
    t = tt(0.7)
    f = 160 + 120 * np.exp(-3 * t) * np.sin(2 * np.pi * 12 * t) + 220 * (1 - np.exp(-8 * t))
    return osc(f, 'tri') * env_ad(len(t), 0.003, 0.7, 3) * 0.6


def sfx_scratch():
    d = 0.35
    t = tt(d)
    f = 900 * (1 + 0.8 * np.sin(2 * np.pi * 7 * t))
    s = bp(osc(f, 'saw') + 0.5 * rng.standard_normal(len(t)), 300, 4000)
    return s * env_ad(len(t), 0.003, d, 2) * 0.35


def sfx_thud():
    t = tt(0.3)
    return np.sin(2 * np.pi * 90 * np.exp(-4 * t) * t * 2) * env_ad(len(t), 0.001, 0.25, 5) * 0.7


# ---------------------------------------------------------------- MUSIC (120 BPM, 30 bars x 2 s)
BEAT = 0.5


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def inst_pluck(m, d, bright=1.0):
    t = tt(d + 0.25)
    f = mtof(m)
    s = osc(np.full(len(t), f), 'square') * 0.5 + osc(np.full(len(t), f * 2), 'tri') * 0.3
    s = lp(s, 2500 * bright)
    return s * env_ad(len(t), 0.003, d + 0.2, 5)


def inst_bass(m, d):
    t = tt(d + 0.05)
    f = mtof(m)
    s = osc(np.full(len(t), f), 'tri') + 0.25 * osc(np.full(len(t), f), 'square')
    e = np.minimum(1, t / 0.005) * np.clip((d + 0.05 - t) / 0.05, 0, 1)
    return lp(s, 900) * e * 0.8


def inst_kick():
    t = tt(0.25)
    return np.sin(2 * np.pi * (50 + 90 * np.exp(-30 * t)) * t) * np.exp(-12 * t) * 0.9


def inst_snare():
    n = int(0.18 * SR)
    t = tt(0.18)
    return (bp(rng.standard_normal(n), 1500, 7000) * 0.5 + np.sin(2 * np.pi * 190 * t) * 0.4) * np.exp(-22 * t) * 0.7


def inst_hat():
    n = int(0.05 * SR)
    return hp(rng.standard_normal(n), 7000) * np.exp(-np.arange(n) / n * 6) * 0.25


def inst_pad(ms, d):
    t = tt(d)
    s = sum(osc(np.full(len(t), mtof(m)) * (1 + 0.003 * k), 'saw') for k, m in enumerate(ms))
    s = lp(s / len(ms), 1200)
    e = np.minimum(1, t / 0.3) * np.minimum(1, (d - t) / 0.3)
    return s * e * 0.25


def build_music():
    mb = Bus()

    def bar_hook(b, g=1.0):
        t0 = b * 2.0
        # tense staccato low pulse + trembling high pluck (finger tremble)
        for i in range(8):
            mb.add(inst_bass(36 if i % 4 else 36, 0.12), t0 + i * 0.25, 0.55 * g)
        for i in range(8):
            mb.add(inst_pluck(79 if i % 2 == 0 else 80, 0.08, 0.8), t0 + i * 0.25, 0.10 * g)
        mb.add(inst_pad([60, 63, 67], 2.0), t0, 0.5 * g)

    prog_play = [(48, [60, 64, 67]), (53, [60, 65, 69]), (55, [59, 62, 67]), (48, [60, 64, 67])]
    mel_play = [[72, None, 76, 79, 76, None, 74, 72], [77, None, 76, 74, 72, None, 69, None],
                [71, 74, 79, None, 77, 74, 71, None], [72, 76, 79, 84, 79, None, 72, None]]

    def bar_play(b, g=1.0):
        t0 = b * 2.0
        root, ch = prog_play[b % 4]
        mel = mel_play[b % 4]
        for i in range(4):  # oom-pah
            mb.add(inst_bass(root if i % 2 == 0 else root + 7, 0.2), t0 + i * BEAT, 0.6 * g)
            if i % 2 == 1:
                for m in ch:
                    mb.add(inst_pluck(m, 0.1, 0.6), t0 + i * BEAT, 0.05 * g)
        for i, m in enumerate(mel):
            if m:
                mb.add(inst_pluck(m, 0.18), t0 + i * 0.25, 0.16 * g)
        for i in range(4):
            if i % 2 == 0:
                mb.add(inst_kick(), t0 + i * BEAT, 0.6 * g)
            else:
                mb.add(inst_snare(), t0 + i * BEAT, 0.45 * g)
        for i in range(8):
            mb.add(inst_hat(), t0 + i * 0.25, 0.5 * g)

    prog_chaos = [45, 45, 41, 44]
    def bar_chaos(b, g=1.0, intense=False):
        t0 = b * 2.0
        root = prog_chaos[b % 4]
        for i in range(16):
            mb.add(inst_bass(root + (12 if i % 4 == 2 else 0), 0.1), t0 + i * 0.125, 0.5 * g)
        for i in range(4):
            mb.add(inst_kick(), t0 + i * BEAT, 0.7 * g)
            mb.add(inst_snare(), t0 + i * BEAT + 0.25, 0.25 * g)
            if i % 2 == 1:
                mb.add(inst_snare(), t0 + i * BEAT, 0.5 * g)
        for i in range(16):
            mb.add(inst_hat(), t0 + i * 0.125, 0.4 * g)
        lead = [root + 24, root + 27, root + 31, root + 30, root + 27, root + 24, root + 23, root + 24]
        if intense:
            lead = [root + 36 if i % 2 == 0 else root + 35 for i in range(8)]
        for i, m in enumerate(lead):
            mb.add(inst_pluck(m, 0.2, 1.2), t0 + i * 0.25, 0.13 * g)

    def bar_soft(b, g=1.0):
        t0 = b * 2.0
        root, ch = prog_play[b % 4]
        mb.add(inst_pad(ch, 2.0), t0, 0.7 * g)
        for i, m in enumerate([ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 12]):
            mb.add(inst_pluck(m, 0.3, 0.5), t0 + i * BEAT, 0.08 * g)
        mb.add(inst_bass(root, 1.8), t0, 0.35 * g)

    bar_hook(0)
    for b in range(1, 5):          # 2-10 s playful
        bar_play(b)
    # 10-12: freeze -> pad only; 12-18: silence (freeze silence, press, crickets)
    mb.add(inst_pad([60, 63, 66], 2.6), 10.2, 0.6)
    for b in range(9, 15):         # 18-30 chaos
        bar_chaos(b)
    for b in range(15, 21):        # 30-41 meltdown
        bar_chaos(b, 1.1, intense=(b >= 18))
    music = mb.x.copy()
    # hard drop for shatter: zero 41.0 -> 44.6 (with short fades)
    def gate(x, a, b, f=0.03):
        t = np.arange(N) / SR
        g = np.ones(N)
        g[(t >= a) & (t < b)] = 0
        g = np.minimum(g, np.clip((np.abs(t - a)) / f, 0, 1) if True else 1)
        return x * g
    t = np.arange(N) / SR
    mask = np.ones(N)
    mask[(t >= 40.98) & (t < 50.0)] = 0
    mask[(t >= 12.8) & (t < 18.0)] = 0
    k = int(0.02 * SR)
    mask = np.convolve(mask, np.ones(k) / k, mode='same')
    music *= mask
    # backward music during rewind: reverse a 4.8 s chunk of the playful section
    chunk = mb.x[int(2.0 * SR):int(6.8 * SR)][::-1].copy()
    chunk = fade_edges(chunk, 60)
    i0 = int(REWIND[0] * SR)
    music[i0:i0 + len(chunk)] += chunk * 0.9
    # soft ending bars 25..28 and hook bar 29 == bar 0
    mb2 = Bus()
    mb_saved = mb
    mb = mb2
    for b in range(25, 29):
        bar_soft(b)
    bar_hook(29)
    mb = mb_saved
    music += mb2.x
    return music, mb2


# ---------------------------------------------------------------- VO
def vo_meta():
    meta = {}
    vo = Bus()
    for k, t0 in VO_START.items():
        raw = read_audio(os.path.join(A, 'raw', k + '.mp3'))
        thr = 10 ** (-45 / 20)
        lead = np.argmax(np.abs(raw) > thr) / SR
        tempo = VO_TEMPO.get(k, 1.15)
        clip = read_audio(os.path.join(A, 'vo', k + '.wav'))
        dur = len(clip) / SR
        # loudness envelope at 30 fps
        hop = SR // FPS
        nfr = int(np.ceil(len(clip) / hop))
        env = [float(np.sqrt(np.mean(clip[i * hop:(i + 1) * hop] ** 2) + 1e-12)) for i in range(nfr)]
        mx = max(env)
        env = [min(1.0, e / mx * 1.3) for e in env]
        words = [(w, max(0, (s - lead) / tempo), max(0, (e - lead) / tempo)) for w, s, e in VO_WORDS_RAW[k]]
        meta[k] = dict(start=t0, dur=dur, env=env, words=words, speaker=VO_SPEAKER[k])
        vo.add(clip / (np.max(np.abs(clip)) + 1e-9) * 0.8, t0)
    return meta, vo.x


def main():
    meta, vo = vo_meta()
    json.dump(meta, open(os.path.join(A, 'vo_meta.json'), 'w'), indent=1)
    for k, m in meta.items():
        print(f"{k:12s} start {m['start']:6.2f} dur {m['dur']:.3f} end {m['start'] + m['dur']:6.2f}")

    sfx = Bus()
    sfx.add(sfx_whistle(), WALK_AWAY[0] + 0.1, 0.9)
    sfx.add(sfx_swish(0.3), MOONWALK[0], 0.7)
    for t0 in (BLOCK1, BLOCK2):
        sfx.add(sfx_whoosh(0.3), t0 - 0.15, 0.8)
        sfx.add(sfx_boing(), t0 + 0.08, 0.35)
    sfx.add(sfx_whoosh(0.35, up=False), TRIP[0], 0.7)
    sfx.add(sfx_boing(), CATCH, 0.6)
    sfx.add(sfx_scratch(), FREEZE[0], 1.0)
    sfx.add(sfx_boop(), BOOP, 0.9)
    sfx.add(sfx_cricket(), CRICKET[0], 1.0)
    sfx.add(sfx_pop(), POP, 1.0)
    sfx.add(sfx_whoosh(1.0), FLIP - 0.2, 1.0)
    sfx.add(sfx_sparkle(), WHY, 0.9)
    sfx.add(sfx_fall(BONK - MOONFALL), MOONFALL, 1.0)
    sfx.add(sfx_bonk(), BONK, 1.0)
    sfx.add(sfx_boing(), SPROUT + 0.1, 0.9)
    sfx.add(sfx_crack(), CRACK, 1.0)
    sfx.add(sfx_siren(SIREN[1] - SIREN[0]), SIREN[0], 0.8)
    for t0, s in COUNT:
        sfx.add(sfx_beep(1400 if s in '321' else 1000, 0.16), t0, 1.0 if s in '321' else 0.7)
    sfx.add(sfx_shatter(), SHATTER, 1.0)
    sfx.add(sfx_rewind(REWIND[1] - REWIND[0]), REWIND[0], 0.8)
    sfx.add(sfx_sigh(), VO_START['c_sighdont'] - 0.1, 0.35)
    sfx.add(sfx_thud(), 23.65, 0.9)
    sfx.add(sfx_whoosh(0.4), 29.5, 0.6)
    sfx.add(sfx_thud(), 5.78, 0.5)
    sfx.add(sfx_whoosh(0.4), HOOK_ZOOM[0] - 0.1, 0.8)
    sfx.add(sfx_whoosh(1.6) * 0.3, 58.2, 1.0)

    music, _ = build_music()

    # duck music under dialogue (sidechain from VO envelope)
    venv = np.abs(vo)
    k = int(0.05 * SR)
    venv = np.convolve(venv, np.ones(k) / k, mode='same')
    duck = 1.0 - 0.6 * np.clip(venv / 0.08, 0, 1)
    k2 = int(0.15 * SR)
    duck = np.convolve(np.pad(duck, (k2, k2), mode='wrap'), np.ones(k2) / k2, mode='same')[k2:-k2]
    mix = vo * 1.0 + sfx.x * 0.75 + music * 0.42 * duck
    # gentle circular-safe soft clip
    peak = np.max(np.abs(mix))
    print('pre peak', peak)
    mix = np.tanh(mix / max(peak, 1e-9) * 1.2) / np.tanh(1.2) * 0.7
    mix = np.concatenate([mix[-4800:], mix, mix[:4800]])
    mix = lp(mix, 17000, 4)[4800:-4800]
    write_wav(os.path.join(A, 'mix_raw.wav'), mix)
    print('wrote mix_raw.wav')


if __name__ == '__main__':
    main()
