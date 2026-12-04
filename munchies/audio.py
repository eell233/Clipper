"""Audio build for MUNCHIES LOOP.

Everything is synthesized in code except the voices, which come from flite (via ffmpeg's flite filter)
pitch/tempo-shifted per character with rubberband. The whole mix lives in a *circular* 60 s buffer, so
anything that rings past 60 s wraps around to the start: the loop point is seamless by construction.

Outputs (in build/):
  dialogue.json  actual start/duration of every line + per-frame mouth envelope
  mix.wav        mastered 48 kHz stereo, exactly 60.000 s
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import DIALOGUE, SFX, MUSIC_MUTES, DURATION, FPS  # noqa: E402

SR = 48000
N = int(SR * DURATION)
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
TTS_DIR = os.path.join(BUILD, "tts")
RNG = np.random.default_rng(1234)

# ----------------------------------------------------------------------------- helpers

def tt(dur):
    return np.arange(int(dur * SR)) / SR


def env_adsr(n, a=0.005, d=0.05, s=0.6, r=0.05, sustain_time=None):
    """Simple ADSR envelope of length n samples."""
    a_n, d_n, r_n = int(a * SR), int(d * SR), int(r * SR)
    e = np.zeros(n)
    i = 0
    seg = min(a_n, n)
    e[:seg] = np.linspace(0, 1, max(seg, 1), endpoint=False)[:seg]
    i = seg
    seg = min(d_n, n - i)
    if seg > 0:
        e[i:i + seg] = np.linspace(1, s, seg, endpoint=False)
        i += seg
    if i < n:
        e[i:] = s
    rr = min(r_n, n)
    if rr > 0:
        e[-rr:] *= np.linspace(1, 0, rr)
    return e


def expdec(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def fft_filter(x, lo=None, hi=None, soft=1.4):
    """Zero-phase band filter via FFT with soft (log-spaced) edges. Circular."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if hi is not None:
        g *= 1 / (1 + (f / hi) ** (2 * 2 * soft))
    if lo is not None:
        ff = np.maximum(f, 1e-3)
        g *= 1 / (1 + (lo / ff) ** (2 * 2 * soft))
    return np.fft.irfft(X * g, len(x))


def noise(n):
    return RNG.standard_normal(n)


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-9
    return x * (peak / m)


def osc(freq_t, kind="sine", harmonics=12, phase0=0.0):
    """Band-limited oscillator from an instantaneous frequency array."""
    ph = 2 * np.pi * np.cumsum(freq_t) / SR + phase0
    if kind == "sine":
        return np.sin(ph)
    fmax = float(np.max(freq_t)) + 1
    K = int(max(1, min(harmonics, 9000 / fmax)))
    out = np.zeros_like(ph)
    for k in range(1, K + 1):
        if kind == "saw":
            out += np.sin(k * ph) / k
        elif kind == "square":
            if k % 2 == 1:
                out += np.sin(k * ph) / k
        elif kind == "tri":
            if k % 2 == 1:
                out += ((-1) ** ((k - 1) // 2)) * np.sin(k * ph) / (k * k)
    return out


def drive(x, amt=2.5):
    return np.tanh(x * amt) / np.tanh(amt)


def read_wav(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes()
        ch = w.getnchannels()
        data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768
        if ch > 1:
            data = data.reshape(-1, ch).mean(axis=1)
    return data


def write_wav(path, stereo):
    s = np.clip(stereo, -1, 1)
    pcm = (s * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def add_circ(buf, x, t0, gain=1.0):
    """Add mono or stereo clip x into circular buffer buf at time t0 (wraps past 60 s)."""
    start = int(round(t0 * SR)) % N
    n = x.shape[0]
    pos = 0
    while pos < n:
        s = (start + pos) % N
        take = min(n - pos, N - s)
        buf[s:s + take] += gain * x[pos:pos + take]
        pos += take


def pan_st(x, pan):
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([x * l * 1.414, x * r * 1.414], axis=1) * 0.75


def db(g):
    return 10 ** (g / 20)

# ----------------------------------------------------------------------------- TTS

VOICES = {
    #        flite voice, pitch, base tempo
    "KEV": ("rms", 1.14, 1.22),
    "DOM": ("kal16", 0.84, 1.08),   # slower = stretched drawl
    "WIZ": ("awb", 1.02, 1.18),
    "DWIZ": ("slt", 1.45, 1.00),
}


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def tts_raw(text, voice, pitch, tempo, out, extra_af=""):
    txt = out + ".txt"
    with open(txt, "w") as f:
        f.write(text)
    af = (f"aresample=48000,rubberband=pitch={pitch:.3f}:tempo={tempo:.3f},"
          "silenceremove=start_periods=1:start_threshold=-42dB:"
          "stop_periods=-1:stop_duration=0.10:stop_threshold=-42dB:stop_silence=0.06")
    if extra_af:
        af += "," + extra_af
    ffmpeg("-f", "lavfi", "-i", f"flite=textfile='{txt}':voice={voice}", "-af", af,
           "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", out)
    x = read_wav(out)
    # trim leading/trailing near-silence precisely
    a = np.abs(x)
    idx = np.where(a > 0.02 * a.max())[0]
    if len(idx):
        x = x[max(0, idx[0] - 120): idx[-1] + 600]
    return x


def voice_fx(x, style):
    x = norm(x, 0.9)
    if style in ("shout", "crack"):
        pre = np.append(x[0], x[1:] - 0.55 * x[:-1])          # presence boost
        x = 0.55 * x + 0.75 * pre
        x = drive(norm(x, 1.0), 2.6)
    elif style == "whisper":
        k = int(0.012 * SR)
        envl = np.convolve(np.abs(x), np.ones(k) / k, mode="same")
        hiss = fft_filter(noise(len(x)), lo=1800, hi=9000) * envl * 5.0
        x = 0.45 * x + hiss
        x = drive(norm(x, 1.0), 1.6)
    elif style == "sleepy":
        x = fft_filter(x, hi=3500)
        x = drive(norm(x, 1.0), 1.4)
    elif style == "squeak":
        t = np.arange(len(x)) / SR
        x = x * (0.8 + 0.2 * np.sin(2 * np.pi * 5.5 * t))
        x = drive(norm(x, 1.0), 1.5)
    else:
        x = drive(norm(x, 1.0), 1.8)
    return norm(x, 0.95)


def build_dialogue():
    os.makedirs(TTS_DIR, exist_ok=True)
    out = []
    for lid, spk, start, slot_end, caption, text, style in DIALOGUE:
        voice, pitch, tempo = VOICES[spk]
        if style == "crack":
            pitch *= 1.55
        if style == "sleepy":
            tempo *= 0.92
        path = os.path.join(TTS_DIR, f"{lid}.wav")
        x = tts_raw(text, voice, pitch, 1.0, path)
        nat = len(x) / SR
        slot = slot_end - start
        t_final = tempo
        if nat / t_final > slot:
            t_final = min(1.85, nat / slot)
        extra = "vibrato=f=6:d=0.35" if style == "squeak" else ""
        x = tts_raw(text, voice, pitch, t_final, path, extra)
        if len(x) / SR > slot:      # last-resort fit
            x = x[: int(slot * SR)]
            x[-480:] *= np.linspace(1, 0, 480)
        x = voice_fx(x, style)
        dur = len(x) / SR
        # per-frame mouth envelope
        hop = SR // FPS
        nfr = int(np.ceil(dur * FPS))
        envf = []
        for i in range(nfr):
            seg = x[i * hop:(i + 1) * hop]
            envf.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
        mx = max(envf) + 1e-9
        envf = [round(min(1.0, (e / mx) ** 0.7 * 1.15), 3) for e in envf]
        out.append(dict(id=lid, speaker=spk, start=start, dur=round(dur, 4), caption=caption,
                        style=style, tempo=round(t_final, 3), env=envf, audio=x))
        print(f"  {lid} {spk:4s} {start:6.2f}s dur {dur:5.2f}s (slot {slot:4.2f}) tempo {t_final:.2f}")
    return out


def build_scream():
    """Dom's falsetto + Kev's scream, from flite, pitched way up with vibrato."""
    d = tts_raw("Aaaaaaaaaaaaaaaaaaaah!", "kal16", 2.6, 1.0, os.path.join(TTS_DIR, "scream_dom.wav"),
                "vibrato=f=9:d=0.6")
    k = tts_raw("Waaaaaaaaaaaaaaah!", "rms", 1.35, 1.0, os.path.join(TTS_DIR, "scream_kev.wav"),
                "vibrato=f=7:d=0.4")
    n = int(0.95 * SR)

    def fit(x):
        x = np.resize(x, n) if len(x) < n else x[:n]
        return x
    d, k = fit(d), fit(k)
    e = np.ones(n)
    e[-int(0.15 * SR):] = np.linspace(1, 0, int(0.15 * SR))
    e[:240] = np.linspace(0, 1, 240)
    return drive(norm(d * 1.0 + 0.6 * k, 1.0) * e, 2.2)

# ----------------------------------------------------------------------------- SFX synthesis

def sfx_growl():
    t = tt(1.45)
    n = len(t)
    f = 48 + 22 * np.sin(2 * np.pi * 3.1 * t) + 14 * np.sin(2 * np.pi * 11 * t) + 30 * t
    body = osc(f, "saw", 30)
    gurg = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * (13 + 6 * np.sin(2 * np.pi * 1.7 * t)) * t))
    gurg = np.convolve(gurg, np.ones(300) / 300, mode="same")
    rumble = fft_filter(noise(n), hi=260) * 3
    bubbles = np.zeros(n)
    for _ in range(14):
        p = RNG.uniform(0.05, 1.3)
        i = int(p * SR)
        bt = tt(0.07)
        bf = RNG.uniform(180, 420) * (1 + 3 * bt)
        b = np.sin(2 * np.pi * np.cumsum(bf) / SR) * expdec(len(bt), 0.02)
        bubbles[i:i + len(b)] += b[: max(0, n - i)][: len(bubbles[i:i + len(b)])]
    x = (body * gurg * 1.0 + rumble * 0.7) * env_adsr(n, 0.02, 0.2, 0.85, 0.35)
    x = fft_filter(x, hi=900) * 2.2 + 0.5 * bubbles
    boom = np.sin(2 * np.pi * np.cumsum(60 * np.exp(-tt(0.6) * 3)) / SR) * expdec(int(0.6 * SR), 0.18)
    x[: len(boom)] += 1.3 * boom
    return drive(norm(x, 1.0), 3.0)


def sfx_boing(f0=260, f1=520, dur=0.5):
    t = tt(dur)
    f = (f0 + (f1 - f0) * (1 - np.exp(-t * 18))) * (1 + 0.35 * np.sin(2 * np.pi * 14 * t) * np.exp(-t * 5))
    x = osc(f, "tri", 9) + 0.3 * np.sin(2 * np.pi * np.cumsum(2 * f) / SR)
    return norm(x * expdec(len(t), dur / 3.5) * env_adsr(len(t), 0.002, 0.01, 1, 0.03))


def sfx_pop():
    t = tt(0.09)
    f = 500 + 1800 * t / 0.09
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(len(t), 0.025)
    return norm(x)


def sfx_crash():
    n = int(0.9 * SR)
    x = fft_filter(noise(n), lo=1500, hi=9000) * expdec(n, 0.12)
    for _ in range(18):
        i = int(RNG.uniform(0, 0.35) * SR)
        bt = tt(0.3)
        p = np.sin(2 * np.pi * RNG.uniform(2500, 6500) * bt) * expdec(len(bt), 0.06)
        x[i:i + len(p)] += 0.5 * p[: n - i]
    x[: int(0.03 * SR)] += fft_filter(noise(int(0.03 * SR)), hi=800) * 2
    return norm(x)


def sfx_thud():
    t = tt(0.35)
    f = 110 * np.exp(-t * 9) + 38
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(len(t), 0.09)
    x += fft_filter(noise(len(t)), hi=400) * expdec(len(t), 0.03) * 0.8
    return drive(norm(x), 1.8)


def sfx_whoosh(dur=0.45, lo=300, hi=3500, rising=False):
    n = int(dur * SR)
    t = np.arange(n) / n
    base = noise(n)
    out = np.zeros(n)
    bands = np.geomspace(lo, hi, 6)
    for k, fc in enumerate(bands):
        layer = fft_filter(base, lo=fc / 1.5, hi=fc * 1.5)
        center = (k / 5) if rising else (0.5 if k in (2, 3) else (k / 5))
        w = np.exp(-((t - center) / 0.22) ** 2)
        out += layer * w
    shape = np.sin(np.pi * t) ** 1.5
    return norm(out * shape)


def sfx_whoosh_big():
    x = sfx_whoosh(0.6, 200, 4000)
    x[: int(0.25 * SR)] += 0.6 * sfx_thud()[: int(0.25 * SR)]
    return norm(x)


def sfx_fridge():
    n = int(0.7 * SR)
    t = np.arange(n) / SR
    pop = np.sin(2 * np.pi * np.cumsum(200 * np.exp(-t * 20) + 60) / SR) * expdec(n, 0.05)
    hum = (np.sin(2 * np.pi * 120 * t) * 0.15 + fft_filter(noise(n), lo=2000, hi=6000) * 0.25) * env_adsr(n, 0.05, 0.1, 1, 0.2)
    return norm(pop * 1.2 + hum)


def sfx_flutter():
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    x = fft_filter(noise(n), lo=600, hi=3000) * (0.5 + 0.5 * np.sin(2 * np.pi * 28 * t)) ** 2
    return norm(x * np.sin(np.pi * t / 0.6))


def sfx_cough():
    out = np.zeros(int(0.55 * SR))
    for k, p in enumerate((0.0, 0.17, 0.32)):
        n = int(0.11 * SR)
        t = np.arange(n) / SR
        c = fft_filter(noise(n), lo=1400, hi=5000) * expdec(n, 0.03)
        c += 0.5 * np.sin(2 * np.pi * (1300 - 2000 * t) * t) * expdec(n, 0.03)
        i = int(p * SR)
        out[i:i + n] += c * (1 - 0.15 * k)
    return norm(out)


def bell(f, dur=0.8, tau=0.25):
    t = tt(dur)
    x = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 6) + 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 10)
    return x * expdec(len(t), tau) * env_adsr(len(t), 0.002, 0.01, 1, 0.05)


def sfx_bling():
    out = np.zeros(int(0.9 * SR))
    for k, f in enumerate((1568, 2093, 2637, 3136)):
        b = bell(f, 0.8, 0.18)
        i = int(k * 0.04 * SR)
        out[i:i + len(b)] += b[: len(out) - i]
    return norm(out)


def sfx_quest():
    out = np.zeros(int(0.8 * SR))
    for k, m in enumerate((72, 76, 79, 84, 88)):
        f = 440 * 2 ** ((m - 69) / 12)
        n = int(0.16 * SR)
        x = osc(np.full(n, f), "square", 10) * expdec(n, 0.08)
        i = int(k * 0.07 * SR)
        out[i:i + n] += x[: len(out) - i]
    sp = sfx_sparkle(0.8)
    out += 0.3 * sp[: len(out)]
    return norm(out)


def sfx_sparkle(dur=0.7, count=14):
    out = np.zeros(int(dur * SR))
    for _ in range(count):
        b = bell(RNG.uniform(2500, 6000), 0.3, 0.06)
        i = int(RNG.uniform(0, dur - 0.3) * SR)
        out[i:i + len(b)] += b * RNG.uniform(0.4, 1.0)
    return norm(out)


def sfx_shimmer():
    out = sfx_sparkle(1.6, 40)
    t = np.arange(len(out)) / SR
    gl = np.sin(2 * np.pi * np.cumsum(800 + 1500 * t) / SR) * np.sin(np.pi * t / 1.6) * 0.3
    return norm(out + gl)


def sfx_twinkle():
    out = np.zeros(int(0.9 * SR))
    b1, b2 = bell(2637, 0.8, 0.2), bell(3520, 0.7, 0.2)
    out[: len(b1)] += b1
    i = int(0.09 * SR)
    out[i:i + len(b2)] += b2[: len(out) - i]
    return norm(out)


def sfx_huff():
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    x = fft_filter(noise(n), lo=200, hi=2500) * (0.6 + 0.4 * np.sin(2 * np.pi * 30 * t)) * expdec(n, 0.12)
    return norm(x)


def sfx_whinny():
    t = tt(1.0)
    f = (900 - 450 * t) * (1 + 0.12 * np.sin(2 * np.pi * 17 * t))
    x = osc(f, "saw", 20)
    x = fft_filter(x, lo=400, hi=4500)
    am = 0.6 + 0.4 * np.sin(2 * np.pi * 17 * t)
    return norm(drive(x * am * env_adsr(len(t), 0.03, 0.1, 0.9, 0.3), 1.5))


def sfx_boom():
    t = tt(1.0)
    f = 90 * np.exp(-t * 5) + 35
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * expdec(len(t), 0.25) * 1.4
    x += fft_filter(noise(len(t)), hi=1500) * expdec(len(t), 0.12)
    crack = fft_filter(noise(int(0.08 * SR)), lo=800, hi=6000) * expdec(int(0.08 * SR), 0.02)
    x[: len(crack)] += 1.5 * crack
    return drive(norm(x), 2.5)


def sfx_scratch():
    t = tt(0.35)
    rate = 1 + 0.9 * np.sin(2 * np.pi * 7 * t)
    x = fft_filter(noise(len(t)), lo=500, hi=4000)
    tone = np.sin(2 * np.pi * np.cumsum(600 * rate) / SR)
    return norm((x * 0.6 + tone * 0.5) * np.abs(np.sin(2 * np.pi * 3.5 * t)) * expdec(len(t), 0.2))


def sfx_sting_short():
    t = tt(0.5)
    out = np.zeros(len(t))
    for m in (48, 51, 55, 60, 63):
        out += osc(np.full(len(t), 440 * 2 ** ((m - 69) / 12)), "saw", 18)
    return norm(drive(out * env_adsr(len(t), 0.005, 0.1, 0.5, 0.2), 1.6))


def sfx_lightning():
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    crack = fft_filter(noise(n), lo=300) * expdec(n, 0.05)
    rumble = fft_filter(noise(n), hi=180) * expdec(n, 0.7) * 3
    x = crack * 1.5 + rumble
    chord = np.zeros(n)
    for m in (36, 43, 48, 51, 55, 60):
        chord += osc(np.full(n, 440 * 2 ** ((m - 69) / 12)), "saw", 16)
    chord *= env_adsr(n, 0.01, 0.3, 0.5, 0.8) * expdec(n, 0.9)
    timp = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 2) + 40) / SR) * expdec(n, 0.4)
    return drive(norm(x + 0.35 * chord + timp), 2.0)


def sfx_hoot():
    out = np.zeros(int(0.7 * SR))
    for p, d, f0 in ((0.0, 0.28, 430), (0.32, 0.32, 400)):
        t = tt(d)
        f = f0 * (1 - 0.08 * t / d)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.15 * fft_filter(noise(len(t)), lo=300, hi=1200)
        x *= np.sin(np.pi * t / d) ** 0.7
        i = int(p * SR)
        out[i:i + len(x)] += x
    return norm(out)


def sfx_whistle():
    out = np.zeros(int(0.7 * SR))
    for k, m in enumerate((84, 88, 83)):
        n = int(0.2 * SR)
        t = np.arange(n) / SR
        f = 440 * 2 ** ((m - 69) / 12) * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_adsr(n, 0.02, 0.05, 0.8, 0.05)
        i = int(k * 0.21 * SR)
        out[i:i + n] += x
    return norm(out)


def choir(midis, dur, vowel="ah", bright=1.0):
    """Additive formant choir."""
    t = tt(dur)
    n = len(t)
    F = {"ah": [(800, 80), (1150, 90), (2900, 120)], "oo": [(350, 60), (600, 80), (2700, 100)]}[vowel]
    out = np.zeros(n)
    for m in midis:
        for v in range(3):   # 3 singers per note
            f0 = 440 * 2 ** ((m - 69) / 12) * (1 + RNG.uniform(-0.004, 0.004))
            vib = 1 + 0.008 * np.sin(2 * np.pi * (5 + v * 0.4) * t + v)
            ph = 2 * np.pi * np.cumsum(f0 * vib) / SR
            K = int(5000 / f0)
            for k in range(1, K + 1):
                fk = k * f0
                a = sum(np.exp(-((fk - fc) / (bw * 2.5)) ** 2) * (1.0 if j == 0 else 0.6 / j) for j, (fc, bw) in enumerate(F))
                a += 0.02 / k
                if a > 1e-3:
                    out += a * np.sin(k * ph) * bright
    return out


def sfx_choir_dark():
    x = choir([36, 48, 51, 55], 2.2, "ah")
    n = len(x)
    return norm(x * env_adsr(n, 0.08, 0.3, 0.8, 0.8))


def sfx_choir():
    x = choir([67, 72, 76, 79, 84], 1.9, "ah")
    n = len(x)
    sh = sfx_shimmer()
    sh = np.pad(sh, (0, max(0, n - len(sh))))[:n]
    x = x * env_adsr(n, 0.12, 0.2, 0.9, 0.6) + 0.25 * sh
    return norm(x)


def sfx_rumble():
    n = int(2.2 * SR)
    return norm(fft_filter(noise(n), hi=120) * env_adsr(n, 0.3, 0.3, 0.8, 1.0))


def sfx_gulp():
    out = np.zeros(int(0.5 * SR))
    t = tt(0.22)
    f = 320 * np.exp(-t * 7) + 90
    g = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.22)
    i = int(0.04 * SR)
    out[i:i + len(g)] += g
    click = fft_filter(noise(int(0.015 * SR)), lo=800, hi=5000) * 0.8
    out[: len(click)] += click
    b = sfx_boing(160, 120, 0.25) * 0.35
    j = int(0.2 * SR)
    out[j:j + len(b)] += b[: len(out) - j]
    return drive(norm(out), 1.8)


def sfx_creak():
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    rate = 45 + 35 * np.sin(2 * np.pi * 1.3 * t) + 15 * np.sin(2 * np.pi * 5.1 * t)
    ph = np.cumsum(rate) / SR
    pulses = (np.diff(np.floor(ph), prepend=0) > 0).astype(float)
    x = np.zeros(n)
    k = np.exp(-np.arange(300) / 40) * np.sin(2 * np.pi * 1100 * np.arange(300) / SR)
    x = np.convolve(pulses, k, mode="same")
    return norm(fft_filter(x, lo=400, hi=3500) * np.sin(np.pi * t / 0.75) ** 0.5)


def sfx_crinkle():
    n = int(1.0 * SR)
    t = np.arange(n) / SR
    imp = (RNG.random(n) < 0.02) * RNG.uniform(-1, 1, n) * (RNG.random(n) < 0.6)
    burst = (0.5 + 0.5 * (RNG.random(n // 600 + 1) > 0.4)).repeat(600)[:n]
    x = fft_filter(imp, lo=1200, hi=11000) * burst * 6
    x += fft_filter(noise(n), lo=2500, hi=9000) * 0.25 * burst
    x *= env_adsr(n, 0.003, 0.05, 1.0, 0.25)
    out = np.zeros(int(2.0 * SR))
    for k, (d, g) in enumerate(((0, 1.0), (0.17, 0.55), (0.34, 0.33), (0.51, 0.2), (0.68, 0.12))):
        i = int(d * SR)
        seg = x if k == 0 else fft_filter(x, hi=5000 - 700 * k)
        out[i:i + n] += g * seg
    return drive(norm(out, 1.0), 2.4)


def sfx_snort():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    pulses = osc(80 + 40 * np.sin(2 * np.pi * 3 * t), "saw", 20)
    x = (fft_filter(noise(n), lo=150, hi=1400) * 0.7 + pulses * 0.6) * env_adsr(n, 0.01, 0.1, 0.7, 0.15)
    return drive(norm(x), 2.0)


def sfx_rustle():
    n = int(0.6 * SR)
    burst = (RNG.random(n // 900 + 1) * 1.0).repeat(900)[:n]
    return norm(fft_filter(noise(n), lo=1500, hi=7000) * burst * np.sin(np.pi * np.arange(n) / n))


def sfx_phew():
    n = int(0.8 * SR)
    t = np.arange(n) / n
    x = sum(fft_filter(noise(n), lo=fc / 1.4, hi=fc * 1.4) * np.exp(-((t - c) / 0.25) ** 2)
            for fc, c in ((2500, 0.1), (1500, 0.4), (900, 0.75)))
    tone = np.sin(2 * np.pi * np.cumsum(700 - 350 * t) / SR) * 0.25
    return norm((x + tone) * np.sin(np.pi * t) ** 0.6)


def sfx_snore():
    """inhale (0.0-0.9 s) then the rattly exhale snore (0.9-1.9 s)."""
    n_in, n_ex = int(0.9 * SR), int(1.0 * SR)
    ti = np.arange(n_in) / n_in
    inhale = fft_filter(noise(n_in), lo=500, hi=2500) * np.sin(np.pi * ti) * 0.35
    te = np.arange(n_ex) / SR
    rattle = osc(38 + 8 * np.sin(2 * np.pi * 1.2 * te), "saw", 40)
    rattle = fft_filter(rattle, hi=1200)
    ex = (rattle * 1.2 + fft_filter(noise(n_ex), lo=100, hi=900) * 0.8) * np.sin(np.pi * te / 1.0) ** 0.6
    wh = sfx_whistle()[: int(0.4 * SR)] * 0.15
    ex[-len(wh):] += wh
    return drive(norm(np.concatenate([inhale, ex]), 1.0), 2.2)


def sfx_crunch():
    n = int(0.22 * SR)
    imp = (RNG.random(n) < 0.03) * RNG.uniform(-1, 1, n)
    x = fft_filter(imp, lo=300, hi=6000) * 5 * expdec(n, 0.07)
    x += fft_filter(noise(n), lo=200, hi=2500) * expdec(n, 0.04) * 0.5
    return drive(norm(x), 1.6)


def sfx_click():
    n = int(0.05 * SR)
    return norm(fft_filter(noise(n), lo=1000, hi=6000) * expdec(n, 0.006))


def sfx_plink():
    m = int(RNG.choice([79, 81, 84, 86, 88]))
    return pluck(440 * 2 ** ((m - 69) / 12), 0.35, 0.06)


def sfx_wind():
    n = int(3.5 * SR)
    t = np.arange(n) / SR
    x = sum(fft_filter(noise(n), lo=fc / 1.3, hi=fc * 1.3) * (0.5 + 0.5 * np.sin(2 * np.pi * r * t + p))
            for fc, r, p in ((300, 0.4, 0), (600, 0.27, 1), (1100, 0.6, 2)))
    return norm(x * env_adsr(n, 0.8, 0.3, 0.9, 1.2))


SFX_FUNCS = {
    "growl": sfx_growl, "boing": lambda: sfx_boing(), "boing_low": lambda: sfx_boing(110, 220, 0.6),
    "pop": sfx_pop, "crash": sfx_crash, "thud": sfx_thud, "whoosh": lambda: sfx_whoosh(),
    "whoosh_big": sfx_whoosh_big, "whoosh_zoom": lambda: sfx_whoosh(0.55, 300, 6000, rising=True),
    "fridge": sfx_fridge, "flutter": sfx_flutter, "cough": sfx_cough, "bling": sfx_bling,
    "quest": sfx_quest, "sparkle": lambda: sfx_sparkle(), "shimmer": sfx_shimmer, "twinkle": sfx_twinkle,
    "huff": sfx_huff, "whinny": sfx_whinny, "boom": sfx_boom, "scratch": sfx_scratch,
    "sting_short": sfx_sting_short, "lightning": sfx_lightning, "hoot": sfx_hoot,
    "whistle": sfx_whistle, "choir_dark": sfx_choir_dark, "rumble": sfx_rumble, "gulp": sfx_gulp,
    "creak": sfx_creak, "choir": sfx_choir, "crinkle": sfx_crinkle, "snort": sfx_snort,
    "rustle": sfx_rustle, "phew": sfx_phew, "snore": sfx_snore, "crunch": sfx_crunch,
    "click": sfx_click, "plink": sfx_plink, "wind": sfx_wind,
}
SFX_OFFSET = {"snore": -0.9}   # snore clip starts with its inhale

# ----------------------------------------------------------------------------- music (120 BPM, 30 bars)

BEAT = 0.5
BAR = 2.0


def mf(m):
    return 440 * 2 ** ((m - 69) / 12)


def pluck(f, dur=0.3, tau=0.08, kind="tri"):
    n = int(dur * SR)
    x = osc(np.full(n, f), kind, 12) * expdec(n, tau)
    x[:96] *= np.linspace(0, 1, 96)
    x[-200:] *= np.linspace(1, 0, 200)
    return x


def inst(name, f, dur, vel=1.0):
    n = int(dur * SR)
    if n <= 0:
        return np.zeros(1)
    if name == "bass":
        x = osc(np.full(n, f), "square", 14) * 0.6 + np.sin(2 * np.pi * f * np.arange(n) / SR) * 0.6
        x *= env_adsr(n, 0.004, 0.08, 0.6, 0.04)
    elif name == "lead":
        vib = 1 + 0.006 * np.sin(2 * np.pi * 6 * np.arange(n) / SR)
        x = osc(f * vib, "square", 10) * env_adsr(n, 0.004, 0.06, 0.55, 0.05)
    elif name == "glock":
        x = bell(f, max(dur, 0.6), 0.25)
        n = len(x)
    elif name == "pad":
        t = np.arange(n) / SR
        x = (osc(np.full(n, f * 1.003), "saw", 10) + osc(np.full(n, f * 0.997), "saw", 10))
        x = fft_filter(x, hi=2200) * env_adsr(n, 0.25, 0.2, 0.8, 0.35) * 0.5
        x *= 1 + 0.0 * t
    elif name == "tremolo":
        t = np.arange(n) / SR
        x = (osc(np.full(n, f), "saw", 10)) * (0.6 + 0.4 * np.sin(2 * np.pi * 8 * t)) * env_adsr(n, 0.2, 0.2, 0.8, 0.3)
        x = fft_filter(x, hi=1800) * 0.6
    elif name == "pizz":
        x = pluck(f, max(dur, 0.25), 0.05, "saw") * 0.8
        n = len(x)
    elif name == "harp":
        x = pluck(f, max(dur, 0.5), 0.15, "saw") * 0.6
        n = len(x)
    elif name == "organ":
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * k * t) / k for k in (1, 2, 3, 4, 6, 8)) * env_adsr(n, 0.05, 0.1, 0.9, 0.3) * 0.5
    elif name == "musicbox":
        x = bell(f, max(dur, 1.0), 0.45) * 0.8
        n = len(x)
    else:
        raise ValueError(name)
    return x * vel


def drum(name, vel=1.0):
    if name == "kick":
        t = tt(0.3)
        x = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 25) + 45) / SR) * expdec(len(t), 0.09)
        return drive(x, 1.5) * vel
    if name == "snare":
        n = int(0.18 * SR)
        x = fft_filter(noise(n), lo=1200, hi=9000) * expdec(n, 0.05) + np.sin(2 * np.pi * 190 * np.arange(n) / SR) * expdec(n, 0.03) * 0.6
        return x * vel * 0.8
    if name == "clap":
        n = int(0.2 * SR)
        x = fft_filter(noise(n), lo=900, hi=6000)
        e = np.zeros(n)
        for d in (0, 0.012, 0.024):
            i = int(d * SR)
            e[i:] += expdec(n - i, 0.012 if d < 0.02 else 0.06)
        return x * e * vel * 0.6
    if name == "hat":
        n = int(0.05 * SR)
        return fft_filter(noise(n), lo=7000) * expdec(n, 0.012) * vel * 0.5
    if name == "snap":
        n = int(0.06 * SR)
        return fft_filter(noise(n), lo=1800, hi=5000) * expdec(n, 0.01) * vel * 0.8
    if name == "timp":
        t = tt(0.9)
        return np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 3) + 55) / SR) * expdec(len(t), 0.3) * vel
    raise ValueError(name)


# chords as MIDI root + quality
CH = {
    "C": (48, [0, 4, 7]), "Am": (45, [0, 3, 7]), "F": (41, [0, 4, 7]), "G": (43, [0, 4, 7]),
    "Em": (40, [0, 3, 7]), "Dm": (38, [0, 3, 7]), "G7": (43, [0, 4, 7, 10]), "Fm": (41, [0, 3, 7]),
    "Cm": (48, [0, 3, 7]), "Ab": (44, [0, 4, 7]), "Bb": (46, [0, 4, 7]), "Cmaj7": (48, [0, 4, 7, 11]),
    "Fmaj7": (41, [0, 4, 7, 11]),
}


def build_music():
    """Return (stereo buffer, list of notes for reference)."""
    mus = np.zeros((N, 2))
    drums = np.zeros(N)
    voices = {k: np.zeros(N) for k in ("bass", "lead", "glock", "pad", "pizz", "harp", "organ", "musicbox", "tremolo")}

    def note(name, t0, m, dur, vel=1.0):
        add_circ(voices[name], inst(name, mf(m), dur, vel), t0)

    def hit(name, t0, vel=1.0):
        add_circ(drums, drum(name, vel), t0)

    def chord_tones(ch, octave=0):
        root, iv = CH[ch]
        return [root + 12 * octave + i for i in iv]

    # --- hook + fridge: bars 0-3 (0-8 s), groove enters at 1.0 s
    hook = ["C", "Am", "F", "G"]
    lead_motif = [0, 2, 4, 2, 7, 4, 2, 4]   # scale-degree-ish offsets over chord root (semitones mapped below)
    for b, ch in enumerate(hook):
        t0 = b * BAR
        root, iv = CH[ch]
        for s in range(8):
            ts = t0 + s * BEAT / 2
            if ts < 1.0:
                continue
            note("bass", ts, root - 12 + (12 if s % 2 else 0), 0.2, 0.9)
            hit("hat", ts, 0.6 if s % 2 else 0.9)
        for q in range(4):
            tq = t0 + q * BEAT
            if tq < 1.0:
                continue
            hit("kick" if q % 2 == 0 else "clap", tq, 1.0)
        if t0 + 1.0 >= 1.0 and b >= 1:
            tones = chord_tones(ch, 2)
            pat = [tones[0], tones[1], tones[2], tones[1], tones[2] + 12 - 12, tones[1], tones[0], tones[2]]
            for s, m in enumerate(pat):
                note("lead", t0 + s * BEAT / 2, m, 0.18, 0.45)
    # opening stab synced with the growl
    for m in (36, 48, 52, 55):
        note("organ", 0.12, m, 0.5, 0.8)
    hit("timp", 0.12, 1.0)

    # --- light forest: bars 4-7 (8-16 s)
    forest = ["C", "G", "Am", "F"]
    for i, ch in enumerate(forest):
        t0 = (4 + i) * BAR
        root, iv = CH[ch]
        tones = chord_tones(ch, 2)
        for s in range(16):
            ts = t0 + s * BEAT / 4
            m = tones[[0, 1, 2, 1][s % 4]] + (12 if s >= 8 else 0)
            note("glock", ts, m, 0.25, 0.35)
        for s in range(4):
            note("bass", t0 + s * BEAT, root - 12, 0.35, 0.8)
            hit("kick" if s % 2 == 0 else "snap", t0 + s * BEAT, 0.8)
            hit("hat", t0 + s * BEAT + 0.25, 0.6)
        for m in chord_tones(ch, 1):
            note("pad", t0, m, BAR, 0.35)

    # --- wizard: bars 8-12 (16-26 s)
    wiz = ["F", "G", "Em", "Am", "G7"]
    for i, ch in enumerate(wiz):
        t0 = (8 + i) * BAR
        root, iv = CH[ch]
        tones = chord_tones(ch, 1)
        for s in range(8):
            ts = t0 + s * BEAT / 2
            note("harp", ts, tones[s % len(tones)] + (12 if s >= 4 else 0), 0.3, 0.55)
        for s in range(4):
            note("bass", t0 + s * BEAT, root - 12 + (7 if s == 2 else 0), 0.3, 0.75)
            if s in (0, 2):
                hit("kick", t0 + s * BEAT, 0.8)
            else:
                hit("snap", t0 + s * BEAT, 0.7)
        hit("timp", t0, 0.7)
        for m in tones:
            note("pad", t0, m + 12, BAR, 0.25)
    # after the lightning: dramatic low organ
    for m in (29, 41, 44, 48):
        note("organ", 22.45, m, 1.5, 0.6)

    # --- dark forest: bars 13-16 (26-34 s)
    dark = ["Cm", "Ab", "Fm", "G"]
    for i, ch in enumerate(dark):
        t0 = (13 + i) * BAR
        root, iv = CH[ch]
        tones = chord_tones(ch, 1)
        for m in tones:
            note("tremolo", t0, m, BAR, 0.3)
        note("bass", t0, root - 12, BAR * 0.9, 0.5)
        for q in range(4):
            note("harp", t0 + q * BEAT, tones[[0, 2, 1, 2][q]] + 12, 0.5, 0.45)
        hit("kick", t0, 0.6)
        hit("kick", t0 + 0.25, 0.35)    # heartbeat
        hit("kick", t0 + BAR / 2, 0.6)
        hit("kick", t0 + BAR / 2 + 0.25, 0.35)
        note("glock", t0 + 1.75, tones[2] + 24, 0.4, 0.2)

    # --- castle reveal: bars 17-18 (34-38 s)
    for i, ch in enumerate(["Cm", "Ab"]):
        t0 = (17 + i) * BAR
        root, iv = CH[ch]
        for m in chord_tones(ch, 0) + [root - 12]:
            note("organ", t0, m, BAR, 0.5)
        hit("timp", t0, 1.0)
        hit("timp", t0 + 1.5, 0.6)

    # --- sneak: bars 19-23 (38-47.15 s): pizzicato tiptoe
    sneak = ["Cm", "Fm", "Cm", "G", "Cm"]
    walk = [0, None, 7, None, 3, None, 7, 5]
    for i, ch in enumerate(sneak):
        t0 = (19 + i) * BAR
        root, iv = CH[ch]
        for s, d in enumerate(walk):
            if d is None:
                continue
            note("pizz", t0 + s * BEAT / 2, root - 12 + d, 0.2, 0.9)
        for s in (1, 3):
            hit("snap", t0 + s * BEAT, 0.6)
        for s in (3, 7):
            note("pizz", t0 + s * BEAT / 2, root + 24 + iv[s % 3], 0.15, 0.4)
    # relief + build (50-51 s)
    for m in chord_tones("Ab", 1):
        note("pad", 50.0, m, 1.0, 0.45)
    for k in range(8):
        hit("snare", 50.5 + k * 0.0625, 0.3 + 0.08 * k)

    # --- getaway: 51-55 s fast chase
    chase = ["Cm", "Bb", "Ab", "G", "Cm", "Bb", "Ab", "G"]
    for i, ch in enumerate(chase):
        t0 = 51.0 + i * 0.5
        root, iv = CH[ch]
        tones = chord_tones(ch, 2)
        for s in range(4):
            ts = t0 + s * 0.125
            note("bass", ts, root - 12 + (12 if s % 2 else 0), 0.1, 0.9)
            note("lead", ts, tones[s % 3] + (12 if i >= 4 else 0), 0.11, 0.35)
            hit("hat", ts, 0.7)
        hit("kick", t0, 1.0)
        hit("snare" if i % 2 else "kick", t0 + 0.25, 0.9)

    # --- cozy ending: 55-60 s music box lullaby, fading to near-silence by 59.6 s
    cozy = [("Fmaj7", 55.0), ("Cmaj7", 57.0)]
    for ch, t0 in cozy:
        for m in chord_tones(ch, 1):
            note("pad", t0, m, 2.0, 0.3)
    melody = [(55.0, 76), (55.5, 77), (56.0, 81), (56.5, 79), (57.0, 76), (57.5, 74), (58.0, 72), (58.75, 67)]
    for t0, m in melody:
        note("musicbox", t0, m, 0.5, 0.45)
    note("bass", 55.0, 29, 1.8, 0.4)
    note("bass", 57.0, 36, 1.8, 0.35)

    # mix the music bus
    lvl = {"bass": 0.55, "lead": 0.32, "glock": 0.4, "pad": 0.35, "pizz": 0.55, "harp": 0.4, "organ": 0.4,
           "musicbox": 0.5, "tremolo": 0.35}
    pans = {"bass": 0.0, "lead": 0.25, "glock": -0.3, "pad": 0.0, "pizz": -0.15, "harp": 0.3, "organ": 0.0,
            "musicbox": 0.2, "tremolo": -0.2}
    for k, v in voices.items():
        mus += pan_st(v * lvl[k], pans[k])
    mus += pan_st(drums * 0.7, 0.0)

    # light reverb (circular FFT convolution -> loops cleanly)
    ir_n = int(1.1 * SR)
    ir = noise(ir_n) * expdec(ir_n, 0.28)
    ir[:int(0.01 * SR)] = 0
    ir = ir / np.sqrt(np.sum(ir ** 2)) * 0.35
    IR = np.fft.rfft(np.concatenate([ir, np.zeros(N - ir_n)]))
    for c in range(2):
        mus[:, c] += np.fft.irfft(np.fft.rfft(mus[:, c]) * IR, N)

    # section dynamics + mutes (silence beats), smooth gain curve, periodic (g(0) == g(60))
    t = np.arange(N) / SR
    g = np.ones(N)
    g[t < 1.0] = 0.0
    g[(t >= 0.12) & (t < 1.0)] = 1.0       # the stab rings over the growl
    g *= np.where(t > 58.2, np.clip(1 - (t - 58.2) / 1.4, 0, 1) ** 1.5, 1)
    for a, b in MUSIC_MUTES:
        g[(t >= a) & (t < b)] = 0.0
    k = int(0.03 * SR)
    g = np.real(np.fft.irfft(np.fft.rfft(g) * np.fft.rfft(np.concatenate([np.ones(k) / k, np.zeros(N - k)])), N))
    g = np.roll(g, -k // 2)
    mus *= g[:, None]
    return mus

# ----------------------------------------------------------------------------- mastering

def measure_lufs(stereo):
    tmp = os.path.join(BUILD, "_measure.wav")
    write_wav(tmp, stereo)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    txt = r.stderr
    j = json.loads(txt[txt.rfind("{"): txt.rfind("}") + 1])
    os.remove(tmp)
    return float(j["input_i"]), float(j["input_tp"])


def circ_min_filter(x, radius):
    """Sliding minimum over [n-radius, n+radius], circular."""
    out = x.copy()
    span = 1
    cur = x.copy()
    # doubling trick: cur = min over window of length span (forward)
    while span * 2 <= 2 * radius + 1:
        cur = np.minimum(cur, np.roll(cur, -span))
        span *= 2
    rem = 2 * radius + 1 - span
    out = np.minimum(cur, np.roll(cur, -rem)) if rem > 0 else cur
    return np.roll(out, radius)


def limiter(stereo, ceiling=0.84):
    peak = np.max(np.abs(stereo), axis=1)
    req = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    R = int(0.004 * SR)
    m = circ_min_filter(req, R)
    k = R  # moving average of width <= window keeps the guarantee
    ker = np.concatenate([np.ones(k) / k, np.zeros(N - k)])
    sm = np.fft.irfft(np.fft.rfft(m) * np.fft.rfft(ker), N)
    sm = np.roll(sm, -k // 2)
    sm = np.minimum(sm, m + 1e-6)
    return stereo * sm[:, None]


def main():
    os.makedirs(BUILD, exist_ok=True)
    print("TTS dialogue ...")
    lines = build_dialogue()
    scream = build_scream()

    dia = np.zeros((N, 2))
    voice_mono = np.zeros(N)
    pans = {"KEV": -0.12, "DOM": 0.12, "WIZ": 0.0, "DWIZ": 0.0}
    for L in lines:
        x = L["audio"]
        gain = {"whisper": 0.85, "sleepy": 0.8, "squeak": 0.9}.get(L["style"], 1.0)
        add_circ(dia, pan_st(x * gain, pans[L["speaker"]]), L["start"])
        add_circ(voice_mono, np.abs(x), L["start"])
    add_circ(dia, pan_st(scream, 0.0), 30.25, 0.95)

    print("SFX ...")
    fx = np.zeros((N, 2))
    cache = {}
    for t0, name, gdb, pan in SFX:
        if name == "scream":      # built from TTS above
            continue
        if name in ("plink", "sparkle", "crunch") or name not in cache:
            cache[name] = SFX_FUNCS[name]()
        x = cache[name]
        add_circ(fx, pan_st(x, pan), t0 + SFX_OFFSET.get(name, 0.0), db(gdb))

    print("music ...")
    mus = build_music()

    # ducking: music dips under dialogue (smoothed, circular)
    k = int(0.12 * SR)
    ker = np.concatenate([np.ones(k) / k, np.zeros(N - k)])
    env = np.fft.irfft(np.fft.rfft(voice_mono) * np.fft.rfft(ker), N)
    env = np.roll(env, -k // 2)
    env = np.clip(env / (np.percentile(env[env > 1e-4], 60) + 1e-9), 0, 1)
    k2 = int(0.25 * SR)
    ker2 = np.concatenate([np.ones(k2) / k2, np.zeros(N - k2)])
    env = np.clip(np.roll(np.fft.irfft(np.fft.rfft(env) * np.fft.rfft(ker2), N), -k2 // 2) * 1.6, 0, 1)
    duck = 1.0 - 0.62 * env
    mix = dia * 1.0 + fx * 0.75 + mus * duck[:, None] * 0.55

    # master to -14 LUFS with a circular look-ahead limiter
    target = -14.0
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.5
    for it in range(4):
        lufs, tp = measure_lufs(mix)
        print(f"  pass {it}: {lufs:.2f} LUFS, true peak {tp:.2f} dBTP")
        if abs(lufs - target) < 0.25 and tp <= -1.0:
            break
        mix = limiter(mix * db(target - lufs), ceiling=db(-1.6))
    lufs, tp = measure_lufs(mix)
    print(f"  final: {lufs:.2f} LUFS, true peak {tp:.2f} dBTP")
    write_wav(os.path.join(BUILD, "mix.wav"), mix)

    # seam check: sample-to-sample jump across the loop point vs typical jumps
    jump = np.abs(mix[0] - mix[-1]).max()
    typ = np.percentile(np.abs(np.diff(mix[:, 0])), 99)
    print(f"  loop seam jump {jump:.4f} (99th pct of normal jumps {typ:.4f})")

    meta = [{k: v for k, v in L.items() if k != "audio"} for L in lines]
    with open(os.path.join(BUILD, "dialogue.json"), "w") as f:
        json.dump(dict(lines=meta, lufs=lufs, true_peak=tp), f)
    print("wrote build/mix.wav and build/dialogue.json")


if __name__ == "__main__":
    main()
