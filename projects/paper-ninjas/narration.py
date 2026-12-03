"""Storybook narrator track (Piper TTS, local).
Usage: python3 narration.py <voice.onnx> build/narration   -> segment wavs + build/narration/segments.json
Each segment: (target start s, text, max length s, bubble index or None)
"""
import json, os, sys, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

# start, text, latest end
SCRIPT = [
    (0.15, "Four paper ninjas… tiptoed through the night…", 3.0),
    (3.45, "…right into four paper samurai! Nobody moved.", 7.3),
    (7.25, "The boss sniffed, “Nice outfit. Get dressed in the dark?”", 10.15),
    (10.2, "“That's literally the point.”", 12.15),
    (12.2, "“Your armor's louder than a drawer of forks!”", 14.6),
    (14.6, "“At least people can SEE us!”", 16.45),
    (16.5, "“Can they? I've been here the whole time.”", 19.4),
    (19.4, "“Your sneaking is so bad, I heard you two scenes ago!”", 22.05),
    (22.1, "“Big talk, for someone paper-thin.”", 24.3),
    (24.3, "“We're ALL paper-thin!”", 26.1),
    (26.1, "“Then this'll be a folding match.”", 28.65),
    (28.7, "The boss cried, “Charge!”", 30.3),
    (30.0, "Swords swung… and bonked the wrong samurai!", 32.4),
    (32.5, "One tripped, flipped, and crumpled!", 35.3),
    (35.8, "One spun like a pinwheel!", 38.4),
    (38.7, "One got swept clean off his feet!", 41.6),
    (41.8, "Then… the ninja boss opened his fan… WHOOSH!", 44.3),
    (44.5, "The boss charged… and bonked his own helmet!", 47.2),
    (47.3, "Fold, fold, fold… into a paper crane!", 49.65),
    (49.7, "The others blew away! The crane flew off!", 52.4),
    (52.45, "“Was the crane necessary?”", 54.05),
    (54.1, "“Style points.”", 55.45),
    (56.0, "And so… the ninjas went back to sneaking.", 59.6),
]


import io, re

# voice character (overridden by flags)
PITCH, WOBBLE = 1.27, 0.004
BASE_LS = 0.84                      # brisk pace
PAUSE = {'…': 0.42, ',': 0.17, '.': 0.30, '!': 0.28, '?': 0.30, ':': 0.2}
MIN_PAUSE_SCALE = 0.45


def synth(voice, text, ls):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=ls, noise_scale=0.9, noise_w_scale=0.9))
    buf.seek(0)
    with wave.open(buf) as r:
        sr = r.getframerate(); a = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(float) / 32768
    nz = np.where(np.abs(a) > 0.01)[0]
    if len(nz) == 0:
        return np.zeros(int(0.05 * sr)), sr
    return a[max(0, nz[0] - int(0.015 * sr)): nz[-1] + int(0.04 * sr)], sr


def contour_for(phrase):
    """excitement: per-phrase pitch shape as a function of u in [0,1], plus gain"""
    end = phrase.rstrip('”"\' ')[-1:] if phrase.strip() else ''
    loud = any(w.isupper() and len(w) > 1 for w in re.findall(r"[A-Za-z']+", phrase))
    if end == '!':
        lift = 1.10 + (0.05 if loud else 0)
        return (lambda u: lift * (1 + 0.09 * u - 0.05 * np.clip((u - 0.85) / 0.15, 0, 1))), 1.4
    if end == '?':
        return (lambda u: 1.02 + 0.15 * np.clip((u - 0.55) / 0.45, 0, 1) ** 1.5), 1.15
    if end == '…':
        return (lambda u: 1.04 - 0.09 * u), 0.85
    return (lambda u: 1.0 + 0.06 * np.sin(np.pi * u)), 1.05


def punch(a, sr):
    """broadcast-style voice: fast compressor + gentle saturation for density and presence"""
    k = max(1, int(0.008 * sr))
    env = np.sqrt(np.convolve(a ** 2, np.ones(k) / k, 'same') + 1e-9)
    # smooth release (~80 ms)
    rel = np.exp(-1 / (0.08 * sr)); e = env.copy()
    for i in range(1, len(e)):
        e[i] = max(env[i], rel * e[i - 1])
    thr = 0.25 * np.max(e)
    gain = np.where(e > thr, (thr / e) ** (1 - 1 / 4.0), 1.0)  # 4:1 above threshold
    y = a * gain
    y = y / (np.max(np.abs(y)) + 1e-9)
    sat = np.tanh(2.2 * y) / np.tanh(2.2)
    return 0.6 * y + 0.4 * sat


def age(a, sr, contour):
    """time-varying resample: base PITCH x phrase contour x slight tremble, duration kept"""
    u_est = np.linspace(0, 1, 64)
    mean_c = float(np.mean(contour(u_est)))
    n_out = int(len(a) / (PITCH * mean_c))
    tt = np.arange(n_out) / sr
    u = np.arange(n_out) / max(1, n_out - 1)
    rate = PITCH * contour(u) * (1 + WOBBLE * np.sin(2 * np.pi * 5.2 * tt) + 0.5 * WOBBLE * np.sin(2 * np.pi * 2.3 * tt + 1))
    pos = np.clip(np.cumsum(rate) - rate[0], 0, len(a) - 1)
    b = np.interp(pos, np.arange(len(a)), a)
    F = np.fft.rfft(b); f = np.fft.rfftfreq(len(b), 1 / sr)
    F *= 1 / np.sqrt(1 + (f / 12000) ** 6)
    F *= 1 + 0.6 * np.exp(-((f - 3500) / 1300) ** 2)   # presence: crisp, forward articulation
    F *= 1 + 0.45 / (1 + np.exp(-(f - 5500) / 700))     # high shelf: sharper consonants
    F *= 1 - 0.25 * np.exp(-((f - 350) / 200) ** 2)     # trim low-mid boxiness
    return np.fft.irfft(F, len(b))


def phrases(text):
    parts = [p for p in re.split(r'(?<=[…,.!?:])\s+', text) if p.strip()]
    return parts


def synth_line(voice, text, ls, pause_scale):
    sr = 22050; chunks = []
    ps = phrases(text)
    for i, p in enumerate(ps):
        a, sr = synth(voice, p, ls * PITCH)  # synthesize faster; the pitch resample slows it back
        c, gain = contour_for(p)
        a = age(a, sr, c) * gain
        chunks.append(a)
        if i < len(ps) - 1:
            end = p.rstrip('”"\' ')[-1:]
            chunks.append(np.zeros(int(PAUSE.get(end, 0.12) * pause_scale * sr)))
    return punch(np.concatenate(chunks), sr), sr


def main(model, outdir):
    os.makedirs(outdir, exist_ok=True)
    voice = PiperVoice.load(model)
    segs = []
    for i, (t0, text, t1) in enumerate(SCRIPT):
        room = t1 - t0
        ls, psc = BASE_LS, 1.0
        a, sr = synth_line(voice, text, ls, psc)
        nat = len(a) / sr
        # fit: shrink pauses first, then speed up (never past a still-clear pace)
        while len(a) / sr > room and psc > MIN_PAUSE_SCALE:
            psc = max(MIN_PAUSE_SCALE, psc - 0.15); a, sr = synth_line(voice, text, ls, psc)
        if len(a) / sr > room:
            ls = max(0.7, ls * room / (len(a) / sr) * 0.98); a, sr = synth_line(voice, text, ls, psc)
        a = a / (np.max(np.abs(a)) + 1e-9) * 0.95
        dur = len(a) / sr
        path = os.path.join(outdir, f'seg{i:02d}.wav')
        with wave.open(path, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((a * 32767).astype(np.int16).tobytes())
        segs.append({'t': t0, 'file': path, 'dur': round(dur, 3), 'room': round(room, 3), 'natural': round(nat, 3), 'ls': round(ls, 3), 'pause': round(psc, 2), 'text': text, 'sr': sr})
        flag = '  OVER' if dur > room + 0.05 else ''
        print(f'{t0:6.2f}  nat {nat:4.2f}  fit {dur:4.2f} / {room:4.2f}  ls {ls:.2f} pauses x{psc:.2f}{flag}  {text}')
    json.dump(segs, open(os.path.join(outdir, 'segments.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
