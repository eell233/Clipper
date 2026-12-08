"""Narrator voice-over, spoken by the local Kokoro TTS model in /opt/kokoro (offline, nothing downloaded).

Returns a mono 48 kHz track for the full 60 s, plus a 0..1 "voice active" envelope for ducking."""
import os

import numpy as np

from timeline import SR, DUR, NARRATION, NARRATOR_VOICE, NARRATOR_SPEED

MODEL = "/opt/kokoro/kokoro-v1.0.onnx"
VOICES = "/opt/kokoro/voices-v1.0.bin"


def resample(x, sr_in, sr_out):
    n_out = int(round(len(x) * sr_out / sr_in))
    X = np.fft.rfft(x)
    Y = np.zeros(n_out // 2 + 1, complex)
    m = min(len(X), len(Y))
    Y[:m] = X[:m]
    return np.fft.irfft(Y, n_out) * (n_out / len(x))


def trim(x, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    return x[max(0, idx[0] - 200): idx[-1] + 2400] if len(idx) else x


def voice_line(k, text, max_len):
    speed = NARRATOR_SPEED
    for _ in range(6):
        s, sr = k.create(text, voice=NARRATOR_VOICE, speed=speed, lang="en-us")
        s = trim(np.asarray(s, np.float64))
        if len(s) / sr <= max_len or speed >= 1.35:
            break
        speed = min(1.35, speed * (len(s) / sr) / max_len * 1.02)
    return resample(s, sr, SR), speed


def build_narration(verbose=True):
    from kokoro_onnx import Kokoro
    k = Kokoro(MODEL, VOICES)
    n = int(SR * DUR)
    track = np.zeros(n)
    active = np.zeros(n)
    for (st, en, text) in NARRATION:
        s, speed = voice_line(k, text, en - st)
        s = s / (np.percentile(np.abs(s), 99.9) + 1e-9) * 0.9  # even loudness line to line
        i0 = int(st * SR)
        m = min(len(s), n - i0)
        track[i0:i0 + m] += s[:m]
        active[i0:i0 + m] = 1.0
        if verbose:
            print(f"  {st:5.2f}-{st + len(s) / SR:5.2f}s (limit {en:5.2f}) speed {speed:.2f}  {text}")
        assert st + len(s) / SR <= DUR, "narration would run past the loop point"
    # smooth the ducking envelope: 60 ms attack, 350 ms release
    a = int(0.06 * SR)
    r = int(0.35 * SR)
    sm = np.convolve(active, np.ones(a) / a, "same")
    rel = np.convolve(active, np.ones(r) / r, "full")[:n]
    env = np.clip(np.maximum(sm, rel), 0, 1)
    return track, env
