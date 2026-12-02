"""Synthesize SFX + ambient pad with numpy, keyed to the same word timestamps as the visuals,
mix under the narration, duck, limit and normalize to -14 LUFS. Output: build/mix.wav (48k stereo).
The pad and any SFX tails wrap around circularly so the audio loops seamlessly."""
import os, sys, math
import numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import butter, sosfilt
from scipy.ndimage import minimum_filter1d, uniform_filter1d
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render as R

SR = 48000
N = int(round(round(R.T_TOTAL * R.FPS) / R.FPS * SR))     # exactly the video length
rng = np.random.default_rng(7)

def env_exp(n, tau): return np.exp(-np.arange(n) / (tau * SR))
def bp(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)
def lp(x, f, order=2): return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)
def hp(x, f, order=2): return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x)

def s_pop(gain=1.0, f0=950, f1=320):
    n = int(0.12 * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.018)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.035)
    y += 0.25 * hp(rng.standard_normal(n), 2000) * env_exp(n, 0.003)
    return y * 0.5 * gain

def s_tick(gain=1.0, f=2400):
    n = int(0.03 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * env_exp(n, 0.006) * 0.25 * gain

def s_key(gain=1.0):
    n = int(0.025 * SR)
    return bp(rng.standard_normal(n), 1500, 6000) * env_exp(n, 0.004) * 0.18 * gain

def s_thud(gain=1.0):
    n = int(0.9 * SR); t = np.arange(n) / SR
    f = 42 + 50 * np.exp(-t / 0.05)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.28)
    y += 0.5 * lp(rng.standard_normal(n), 300) * env_exp(n, 0.04)
    y[:int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return y * 0.9 * gain

def s_whoosh(gain=1.0, dur=0.42, peak=0.62):
    n = int(dur * SR); t = np.arange(n) / n
    e = np.where(t < peak, (t / peak) ** 2, ((1 - t) / (1 - peak)) ** 1.5)
    noise = rng.standard_normal(n)
    lo = bp(noise, 300, 1200); hi = bp(noise, 1200, 5000)
    mixw = np.clip(np.sin(np.pi * t), 0, 1)
    return (lo * (1 - mixw) + hi * mixw) * e * 0.35 * gain

def s_swell(dur, gain=1.0):
    n = int(dur * SR); t = np.arange(n) / n
    e = t ** 2.2
    noise = rng.standard_normal(n)
    y = (bp(noise, 400, 3000) * (0.3 + 0.7 * t)) * 0.5
    for fr in (220, 277.2, 329.6, 440):  # rising A major-ish chord shimmer
        ff = fr * (1 + 0.06 * t)
        y += 0.18 * np.sin(2 * np.pi * np.cumsum(ff) / SR)
    y *= e
    y[-int(0.01 * SR):] *= np.linspace(1, 0, int(0.01 * SR))
    return y * 0.5 * gain

def s_powerdown(gain=1.0):
    n = int(0.5 * SR); t = np.arange(n) / SR
    f = 180 * np.exp(-t / 0.18) + 40
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.2) * 0.35 * gain

def pad(total):
    """Soft evolving pad: detuned sines, chord changes every ~7.3s, crossfaded; made circular."""
    ext = 4.0; n = int((total + ext) * SR); t = np.arange(n) / SR
    chords = [[110, 164.8, 220, 261.6, 329.6],   # Am(add)
              [87.3, 130.8, 174.6, 220, 329.6],  # Fmaj7
              [130.8, 196, 261.6, 329.6, 392],   # C
              [98, 146.8, 196, 246.9, 293.7]]    # G
    seg = total / 8.0
    y = np.zeros(n)
    for k in range(9):
        ch = chords[k % 4]
        c0 = k * seg - 1.5; c1 = (k + 1) * seg + 1.5
        w = np.clip(np.minimum((t - c0) / 1.5, (c1 - t) / 1.5), 0, 1)
        w = np.sin(w * np.pi / 2) ** 2
        idx = w > 0
        if not idx.any(): continue
        part = np.zeros(idx.sum()); tt = t[idx]
        for j, f in enumerate(ch):
            for det in (-0.25, 0.25):
                part += np.sin(2 * np.pi * (f + det) * tt + j) * (0.6 if j == 0 else 0.35) / (1 + j * 0.3)
        y[idx] += part * w[idx]
    y *= 0.8 + 0.2 * np.sin(2 * np.pi * t / 6.5)
    y = lp(y, 1800)
    L = int(total * SR); X = int(ext * SR)
    out = y[:L].copy()
    fi = np.sin(np.linspace(0, np.pi / 2, X)) ** 2
    out[:X] = y[:X] * fi + y[L:L + X] * (1 - fi)     # wrap the tail onto the head -> seamless loop
    return out

def events():
    E = []; wt, we, S = R.wt, R.we, R.S
    for name in R.ORDER:
        if name != "hook": E.append((S(name)["start"] - 0.06, "whoosh", 0.8))
    E += [(0.0, "thud", 1.0), (wt("diligence", 3), "thud", 0.9), (wt("discipline", 0), "thud", 1.1),
          (wt("wednesday", 3), "thud", 0.5)]
    E += [(wt("monday", 4), "pop", 1.0), (wt("wednesday", 3), "pop", 1.0)]
    sh = S("diligence"); E += [(sh["start"] + 0.25 + i * 0.32, "tick", 0.8) for i in range(5)]
    sh = S("grind"); n = len(R.GRID)
    ta, tb = sh["start"] + 0.15, wt("grind", 6) - 0.1
    E += [(R.lerp(ta, tb, (i / (n - 1)) ** 0.85), "pop_soft", 0.45) for i in range(n)]
    E.append((wt("grind", 6), "pop", 0.9))
    ta, tb = wt("burnout", 1), we("burnout", 7)
    E += [(R.lerp(ta, tb, k / (n - 1)), "pop_low", 0.45) for k in range(n)]
    E += [(wt("burnout", 8), "pop", 0.8), (wt("burnout", 9) + 0.2, "pop", 0.6),
          (S("burnout")["end"] - 0.45, "powerdown", 1.0)]
    # typing
    for name in ("diligence", "grind"):
        sh = S(name); t = sh["start"] + 0.05
        rate = 9 if name == "diligence" else 16
        while t < sh["end"] - 0.05:
            E.append((t, "key", 0.7)); t += (1 / rate) * (0.6 + 0.8 * rng.random())
    sh = S("burnout"); t = sh["start"]
    while t < wt("burnout", 4): E.append((t, "key", 0.5)); t += 0.08 * (0.6 + 0.8 * rng.random())
    # calendar flips
    sh = S("days"); t = sh["start"] + 0.2
    while t < we("days", 14) - 0.2: E.append((t, "tick", 0.35)); t += 0.1
    E += [(wt("days", 15), "tick", 0.9), (wt("days", 17), "tick", 0.9),
          (wt("days", 9) - 0.1, "pop_low", 0.5), (wt("days", 21), "pop", 0.8), (wt("days", 23), "pop", 0.8)]
    # chart pills
    E += [(wt("chart", 0) + 0.3, "pop", 0.8), (wt("chart", 4) + 0.45, "pop", 0.8), (wt("chart", 7) + 0.5, "pop", 1.0),
          (wt("chart", 7), "thud", 0.6)]
    # ask
    E += [(wt("ask", 4), "pop", 0.9), (we("ask", 8) - 0.05, "pop_low", 1.0)]
    # becoming: swell into the payoff, then impact + pill pop
    tb = wt("becoming", 5)
    E += [(tb + 0.15, "thud", 0.9), (tb + 0.05, "pop", 1.0)]
    E.append((wt("ask", 4) + 0.2, ("swell", tb + 0.15 - (wt("ask", 4) + 0.2)), 0.9))
    return E

def main():
    voice, sr = sf.read(os.path.join(R.BUILD, "narration.wav")); assert sr == SR
    voice = np.pad(voice, (0, max(0, N - len(voice))))[:N]
    meter = pyln.Meter(SR)
    voice *= 10 ** ((-16 - meter.integrated_loudness(voice)) / 20)
    sfx = np.zeros(N)
    gen = dict(pop=s_pop, tick=s_tick, key=s_key, thud=s_thud, whoosh=s_whoosh, powerdown=s_powerdown,
               pop_soft=lambda g: s_pop(g, 1300, 600), pop_low=lambda g: s_pop(g, 520, 180))
    for t, kind, g in events():
        y = s_swell(kind[1], g) if isinstance(kind, tuple) else gen[kind](g)
        i0 = int(round(t * SR)) % N
        idx = (np.arange(len(y)) + i0) % N           # circular: tails wrap into the start
        np.add.at(sfx, idx, y)
    sfx *= 0.55
    p = pad(N / SR)
    p *= 10 ** ((-27 - meter.integrated_loudness(p)) / 20)
    # duck pad ~3 dB under speech
    venv = uniform_filter1d(np.abs(voice), int(0.15 * SR), mode="wrap")
    duck = 1 - 0.3 * np.clip(venv / (venv.max() * 0.25), 0, 1)
    duck = uniform_filter1d(duck, int(0.2 * SR), mode="wrap")
    mix = voice + sfx + p * duck
    # gentle stereo: pad wide, voice centre
    pw = lp(p * duck, 1800)
    left = mix + 0.12 * np.roll(pw, int(0.011 * SR)); right = mix + 0.12 * np.roll(pw, -int(0.013 * SR))
    st = np.stack([left, right], 1)
    st *= 10 ** ((-14 - meter.integrated_loudness(st)) / 20)
    # look-ahead peak limiter at -1.5 dBFS
    thr = 10 ** (-1.5 / 20)
    pk = np.abs(st).max(1)
    g = np.minimum(1, thr / np.maximum(pk, 1e-9))
    g = minimum_filter1d(g, int(0.004 * SR), mode="wrap")
    g = uniform_filter1d(g, int(0.004 * SR), mode="wrap"); g = np.minimum(g, thr / np.maximum(pk, 1e-9))
    st *= g[:, None]
    st *= 10 ** ((-14 - meter.integrated_loudness(st)) / 20)
    st = np.clip(st, -0.98, 0.98)
    sf.write(os.path.join(R.BUILD, "mix.wav"), st.astype(np.float32), SR, subtype="PCM_24")
    print(f"mix: {N/SR:.3f}s  LUFS={meter.integrated_loudness(st):.2f}  peak={20*np.log10(np.abs(st).max()):.2f} dBFS"
          f"  pad LUFS={meter.integrated_loudness(p):.1f}")

if __name__ == "__main__":
    main()
