"""Narrator + cast voices, spoken by the local Kokoro TTS model in /opt/kokoro (offline).

    python voices.py OUTDIR     # writes OUTDIR/voice_track.npy, voice_active.npy, timings.json
Kid lines are pitched up; "radio" lines get a walkie-talkie filter."""
import json
import os
import sys

import numpy as np

from timeline import SR, TOTAL, SCRIPT, VOICES, KID_PITCH

MODEL = "/opt/kokoro/kokoro-v1.0.onnx"
VOICEBIN = "/opt/kokoro/voices-v1.0.bin"


def resample(x, sr_in, sr_out):
    n_out = int(round(len(x) * sr_out / sr_in))
    X = np.fft.rfft(x)
    Y = np.zeros(n_out // 2 + 1, complex)
    m = min(len(X), len(Y))
    Y[:m] = X[:m]
    return np.fft.irfft(Y, n_out) * (n_out / len(x))


def band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    return np.fft.irfft(X / (1 + (lo / f) ** 4) / (1 + (f / hi) ** 4), len(x))


def trim(x, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    return x[max(0, idx[0] - 200): idx[-1] + 2400] if len(idx) else x


def speak(k, speaker, text, max_len):
    base = speaker.replace("_kid", "")
    kid = speaker.endswith("_kid")
    voice, speed = VOICES[base]
    pitch = KID_PITCH if kid else 1.0
    speed /= pitch  # resampling up for pitch also speeds it up
    for _ in range(6):
        s, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
        s = trim(np.asarray(s, np.float64))
        dur = len(s) / sr / pitch
        if dur <= max_len or speed * pitch >= 1.4:
            break
        speed = min(1.4 / pitch, speed * dur / max_len * 1.02)
    return resample(s, sr * pitch, SR), speed * pitch


def main(outdir):
    from kokoro_onnx import Kokoro
    os.makedirs(outdir, exist_ok=True)
    k = Kokoro(MODEL, VOICEBIN)
    n = int(SR * TOTAL)
    track = np.zeros(n)
    active = np.zeros(n)
    rng = np.random.default_rng(5)
    timings = []
    for (st, en, speaker, spoken, shown, fx) in SCRIPT:
        s, speed = speak(k, speaker, spoken, en - st)
        if fx == "radio":
            s = np.tanh(band(s, 380, 3200) * 3.0) * 0.6 + band(rng.standard_normal(len(s)), 800, 5000) * 0.03
        else:
            s = band(s, 80, 10000)
        s = s / (np.percentile(np.abs(s), 99.9) + 1e-9) * (0.8 if speaker == "narrator" else 0.9)
        i0 = int(st * SR)
        m = min(len(s), n - i0)
        track[i0:i0 + m] += s[:m]
        active[i0:i0 + m] = 1.0
        end = st + len(s) / SR
        timings.append(dict(start=st, end=round(end, 3), speaker=speaker, text=shown, fx=fx))
        flag = "  <-- past limit" if end > en + 0.05 else ""
        print(f"  {st:5.2f}-{end:5.2f}s (limit {en:5.2f}) x{speed:.2f} {speaker:10s} {spoken}{flag}")
        assert end <= TOTAL - 0.4, "a line would run into the loop point"
    a, r = int(0.06 * SR), int(0.35 * SR)
    sm = np.convolve(active, np.ones(a) / a, "same")
    rel = np.convolve(active, np.ones(r) / r, "full")[:n]
    np.save(os.path.join(outdir, "voice_track.npy"), track.astype(np.float32))
    np.save(os.path.join(outdir, "voice_active.npy"), np.clip(np.maximum(sm, rel), 0, 1).astype(np.float32))
    with open(os.path.join(outdir, "timings.json"), "w") as f:
        json.dump(timings, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
