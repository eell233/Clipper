"""ULTRA soundtrack: 140 BPM drift-phonk (808 slides, cowbell riff, half-time claps, trap hat rolls) fused with
taiko and shakuhachi, plus frame-accurate SFX for every hit. Everything synthesized."""
import numpy as np
from sfxlib import *          # SR, N, Mix, filters, instruments and sfx from the ink edition
import sfxlib as S0

BPM = 140
B = 60 / BPM
BAR = 4 * B
S16 = B / 4


def bt(n):
    return n * B


def kick():
    tt = t_(0.45)
    f = 45 + 140 * np.exp(-tt * 28)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.001, 0.3, 4)
    x += hp(noise(0.45), 3000) * env(len(tt), 0.0003, 0.008, 6) * 0.4
    return np.tanh(x * 2.2) * 0.9


def clap():
    tt = t_(0.35)
    x = np.zeros(len(tt))
    for off in (0, 0.011, 0.022):
        i = int(off * SR)
        b = bp(noise(0.35 - off), 900, 3500) * env(int(SR * (0.35 - off)), 0.0005, 0.12, 4)
        x[i:i + len(b)] += b
    return x * 0.8


def cowbell(freq, d=0.28):
    tt = t_(d)
    x = np.sign(np.sin(2 * np.pi * freq * tt)) + np.sign(np.sin(2 * np.pi * freq * 1.48 * tt))
    return bp(x, freq * 0.7, freq * 4) * env(len(tt), 0.001, d * 0.5, 4) * 0.28


def b808(f0, d, f1=None):
    tt = t_(d)
    f = np.full(len(tt), f0) if f1 is None else f0 + (f1 - f0) * np.clip((tt - d * 0.55) / (d * 0.3), 0, 1)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    x = np.tanh(x * 2.5) * env(len(tt), 0.003, d, 1.2)
    return lp(x, 900) * 0.8


def reese(f, d):
    tt = t_(d)
    x = sum(np.sin(2 * np.pi * f * k * 1.0 * tt) / k for k in range(1, 12)) + \
        sum(np.sin(2 * np.pi * f * 1.012 * k * tt + 1) / k for k in range(1, 12))
    return np.tanh(lp(x, 700) * 0.8) * env(len(tt), 0.01, d, 0.8) * 0.35


def fire_roar(d=1.2):
    tt = t_(d)
    x = lp(noise(d), 900) * 1.5 + bp(noise(d), 2000, 7000) * (rng.random(len(tt)) < 0.004) * 6
    return x * np.minimum(1, tt / 0.08) * np.exp(-tt * 1.5) * 0.8


def zap_buzz(d=0.8):
    tt = t_(d)
    x = np.sign(np.sin(2 * np.pi * 70 * tt + 3 * np.sin(2 * np.pi * 9 * tt))) * 0.4
    x += hp(noise(d), 3000) * (np.sin(2 * np.pi * 23 * tt) > 0.3) * 0.8
    return x * env(len(tt), 0.002, d * 0.8, 2) * 0.7


def shing():
    tt = t_(1.0)
    f = np.linspace(2500, 5200, len(tt))
    return mixs(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.001, 0.7, 3) * 0.4, clang() * 0.3)


RIFF = [(0, 0), (3, 0), (6, 2), (8, 0), (10, 4), (12, 3), (14, 2)]      # (16th index, scale degree)
SCALE = [880.0, 1046.5, 1174.7, 1318.5, 1568.0]


def phonk_bar(mx, t0, level=1.0, hard=False, riff=True, bass_root=55.0, filt=None):
    k, c, h = kick(), clap(), hat()
    for s16 in range(16):
        tt = t0 + s16 * S16
        if s16 in (0, 10) or (hard and s16 == 7):
            mx.add(tt, k, 0.95 * level)
        if s16 == 8:
            mx.add(tt, c, 0.8 * level)
        if s16 % 2 == 0 or hard:
            mx.add(tt, h, (0.5 if s16 % 4 else 0.7) * level, 0.4)
    if hard:   # trap roll at bar end
        for r in range(6):
            mx.add(t0 + 14 * S16 + r * S16 / 3, h, 0.55 * level, -0.3)
    if riff:
        for s16, deg in RIFF:
            x = cowbell(SCALE[deg])
            if filt:
                x = lp(x, filt)
            mx.add(t0 + s16 * S16, x, 0.9 * level, 0.2)
    mx.add(t0, b808(bass_root, B * 2.2), 0.9 * level)
    mx.add(t0 + 10 * S16, b808(bass_root, B * 1.5, bass_root * 1.335), 0.8 * level)
    if hard:
        mx.add(t0, reese(bass_root, BAR), 0.6 * level)


def build():
    mx = Mix()
    A = mx.add
    ROOTS = [55.0, 55.0, 49.0, 61.7]

    # ---- hook 0-1.71
    A(0.0, braam(2.0, 55.0), 1.0); A(0.0, subdrop(1.4), 1.0); A(0.0, kick(), 1.0)
    A(bt(1), fire_roar(0.5), 0.6); A(bt(2), slam(), 0.9)
    for s in range(8):
        A(bt(2) + s * S16, lp(cowbell(SCALE[RIFF[s % 7][1]]), 2500), 0.5)
    # ---- intro 1.71-12: flute + taiko + filtered riff, building
    D = [440.0, 523.25, 587.33, 659.25, 783.99, 880.0]
    for t0, n, d in ((1.9, 2, 0.8), (2.8, 3, 0.5), (3.4, 1, 1.2), (5.2, 4, 0.7), (6.0, 3, 0.5)):
        A(t0, shakuhachi(D[n], d), 0.5)
    tk = taiko(); tkb = taiko(True)
    for b in range(4, 28):
        if b % 2 == 0:
            A(bt(b), tk, 0.55)
    for bar in range(4):
        phonk_bar(mx, bt(12 + bar * 4), 0.55, riff=True, filt=800 + bar * 600, bass_root=55.0)
    for k in range(16):  # snare build 8.57 -> 12
        A(bt(20) + k * (bt(8) / 16) * (1 - k / 40), clap(), 0.25 + k * 0.03)
    A(bt(22), riser(bt(6) - 0.1, 150, 6000), 0.8)
    # ---- drop A 12-24
    for bar in range(7):
        phonk_bar(mx, DROPT + bar * BAR, 1.0, hard=bar >= 4, bass_root=ROOTS[bar % 4])
    # ---- drop B (rain) 24-36: harder
    for bar in range(7):
        phonk_bar(mx, bt(56) + bar * BAR, 1.0, hard=True, bass_root=ROOTS[bar % 4])
        for b in range(4):
            A(bt(56) + bar * BAR + b * B, tk, 0.4, -0.3)
    # ---- 36-39.43 storm + aerial: groove continues, riff high
    for bar in range(2):
        phonk_bar(mx, bt(84) + bar * BAR, 1.0, hard=True, bass_root=49.0)
    # ---- 39.43-42.86 build: roll + riser, no kick
    for k in range(28):
        A(bt(92) + k * bt(8) / 28, clap(), 0.2 + k * 0.025)
    A(bt(92), riser(bt(8), 120, 8000), 1.0)
    A(bt(92), reese(41.2, bt(8)), 0.6)
    # ---- 42.86-48 climax
    for bar in range(3):
        phonk_bar(mx, bt(100) + bar * BAR, 1.15, hard=True, bass_root=[55.0, 49.0, 61.7][bar])
    A(bt(104), fire_roar(BAR), 0.7); A(bt(104), zap_buzz(BAR), 0.6); A(bt(104), riser(BAR, 300, 9000), 0.8)
    # ---- 48-50.57 silence (rain + heartbeat), 50.57+ tension
    for k in range(4):
        A(bt(112) + k * 0.7, heartbeat(), 0.9)
    A(bt(118), pad([55, 82.4, 110], BAR), 1.6)
    # ---- KO + victory 52.9-55.7
    A(bt(122) + 0.62, braam(2.4, 55.0), 1.1); A(bt(122) + 0.62, subdrop(1.5), 1.0)
    phonk_bar(mx, bt(126), 0.9, hard=True, bass_root=55.0)
    # ---- challenger 55.71-60
    A(bt(130), pad([41.2, 58.3, 82.4, 87.3], 2.4), 2.0)
    A(bt(135), braam(2.0, 41.2), 1.0)
    phonk_bar(mx, bt(135), 1.0, hard=True, bass_root=41.2)
    A(59.6, slam(), 0.9)

    # ---- ambience
    wind = bp(noise(DUR), 150, 900) * 0.15
    A(0.0, wind)
    rn = int((DUR - bt(56)) * SR)
    rainx = hp(noise(DUR - bt(56)), 1200) * 0.25 + bp(noise(DUR - bt(56)), 300, 1200) * 0.15
    rainx *= np.minimum(1, np.arange(rn) / (SR * 1.0))
    A(bt(56), rainx, 0.55)

    # ---- SFX (times match the picture)
    A(3.94, thud(), 1.1); A(3.94, boom(0.8), 0.7)
    A(5.36, slam(), 0.6, -0.3); A(5.48, ting(3400), 0.6); A(5.73, slam(), 0.6, 0.3); A(5.86, ting(2900), 0.6)
    A(bt(16) + 0.12, slam(), 1.0); A(bt(16) + 0.42, slam(), 1.0); A(bt(16) + 0.42, braam(1.6, 55.0), 0.7)
    A(bt(20) + 0.05, bp(noise(0.3), 200, 900) * env(int(SR * .3), .05, .2, 3), 0.7)
    A(bt(22) + 0.05, slam(), 0.9)
    A(bt(24) + 2 * B, slam(), 1.0); A(bt(24) + 2 * B, ting(4200), 0.6)
    A(DROPT, whoosh(0.4, 400, 4000), 0.9)
    A(bt(29), clang(True), 1.4); A(bt(29), subdrop(1.2), 0.9)
    grind = bp(noise(BAR), 2500, 7000) * (0.5 + 0.5 * np.abs(np.sin(t_(BAR) * 37))) * 0.3
    A(bt(32), grind, 0.8)
    for k in range(8):
        tt = bt(36 + k)
        if k == 5:
            A(tt, thwip(True), 1.0)
        else:
            A(tt, whoosh(0.2, 800, 5000), 0.7, -0.3 if k % 2 else 0.3)
            A(tt + 0.08, clang(), 0.75, 0.3 if k % 2 else -0.3)
    for k in range(12):
        tt = bt(44) + 0.08 + k * 0.105
        A(tt, clang() * 0.5, 0.6 + k * 0.03, (k % 3 - 1) * 0.5)
        A(tt, whoosh(0.12, 1500 + k * 200, 6000), 0.5)
    A(bt(44) + 0.08 + 11 * 0.105, boom(0.9), 0.9)
    A(bt(48), whoosh(0.5, 200, 2500), 0.9)
    A(bt(50), whoosh(0.6, 2500, 300, False), 1.0)
    A(bt(52) + 0.06, boom(1.5), 1.3); A(bt(52) + 0.06, bp(noise(0.8), 300, 4000) * env(int(SR * .8), .002, .4, 4), 0.8)
    A(bt(56) + 0.23, thunder(3.0), 1.0)
    A(bt(60), thwip(True), 1.0); A(bt(60) + 0.25, whoosh(0.65, 300, 2000), 0.9)
    A(bt(60) + 0.9, boom(1.2), 1.3); A(bt(60) + 0.9, thud(), 1.0); A(bt(60) + 0.9, splash(0.5), 0.8)
    A(bt(64) + 0.75, fire_roar(1.4), 1.1); A(bt(64) + 0.85, slam(), 0.7)
    A(bt(68) + 0.3, shing(), 0.9); A(bt(68) + 0.35, whoosh(0.2, 1000, 8000), 1.0)
    A(bt(68) + 1.15, boom(1.2), 1.3); A(bt(68) + 1.15, fire_roar(0.8), 0.9); A(bt(68) + 1.15, clang(), 0.8)
    for k in range(10):
        A(bt(72) + 0.1 + k * 0.12, thud() * 0.3, 0.6, -0.3)
    A(bt(76) + 0.3, whoosh(0.25, 800, 5000), 0.9); A(bt(76) + 0.3, clang(), 0.7)
    A(bt(76) + 0.32, bp(noise(1.2), 300, 1500) * env(int(SR * 1.2), .01, .8, 2), 0.9)
    A(bt(80), whoosh(0.8, 300, 1500), 0.7); A(bt(80) + 0.89, clang() * 0.6, 0.7, 0.4)
    A(bt(84) + 0.4, thunder(2.5), 1.2); A(bt(84) + 0.4, zap_buzz(1.2), 1.0); A(bt(84) + 0.55, slam(), 0.6)
    A(bt(88) + 0.25, clang(True), 1.0); A(bt(90) + 0.25, zap_buzz(0.5), 0.9); A(bt(90) + 0.25, whoosh(0.3, 600, 6000), 0.9)
    A(bt(92) + 0.86, thunder(2.0), 0.9)
    for k in range(9):
        A(bt(96) + k * 0.14, splash(0.18), 0.5, -0.4 if k % 2 else 0.4)
    A(bt(96) + 1.24, whoosh(0.5, 300, 3000), 1.0)
    A(bt(100), whoosh(0.45, 400, 5000), 0.9)
    A(bt(100) + 0.45, clang(True), 1.6); A(bt(100) + 0.45, boom(1.8), 1.2); A(bt(100) + 0.45, braam(2.0, 55.0), 0.9)
    A(bt(108), boom(2.0), 1.5); A(bt(108), subdrop(1.8), 1.0); A(bt(108), whoosh(1.2, 5000, 300, False), 0.8)
    A(bt(112) + 0.25, thud(), 1.0); A(bt(112) + 0.25, splash(0.4), 0.6)
    A(bt(118) + 0.46, snap(), 1.0); A(bt(118) + 0.99, clang() * 0.8, 0.9, -0.3)
    A(bt(122) + 0.86, thud(), 1.0); A(bt(122) + 0.86, splash(0.6), 1.0)
    A(bt(122) + 1.43, click(), 1.2, 0.3)
    A(bt(126), slam(), 0.8)
    A(bt(130) + 0.3, thunder(3.0), 1.1); A(bt(130) + 0.32, ting(5200), 0.6)
    for k in range(26):
        A(bt(130) + 1.2 + k * 0.7 / 26, tick(), 0.9)
    A(bt(135), slam(), 1.0)

    out = np.stack([mx.L[:N], mx.R[:N]], 1)
    tt = np.arange(N) / SR
    duck = 1 - 0.85 * np.clip((tt - bt(112) - 0.4) / 0.15, 0, 1) * np.clip((bt(118) - tt) / 0.15, 0, 1)
    out *= duck[:, None]
    out = np.tanh(out / np.max(np.abs(out)) * 2.0) * 0.9
    return out * np.clip((DUR - tt) / 0.15, 0, 1)[:, None]


DROPT = bt(28)

if __name__ == "__main__":
    import sys
    import wave
    a = build()
    with wave.open(sys.argv[1] if len(sys.argv) > 1 else "audio.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print("ok")
