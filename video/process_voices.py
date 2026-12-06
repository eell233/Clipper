#!/usr/bin/env python3
"""Make the raw TTS lines more energetic: faster, higher, with pitch sway.

    python video/process_voices.py      # assets/voice_raw/*.mp3 -> assets/voice/*.wav

Per line: optional trim -> rubberband tempo + pitch (ffmpeg) -> a slow
sinusoidal pitch "sway" (varispeed wobble) so the delivery rises and falls.
"""
import os
import subprocess
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "assets", "voice_raw")
OUT = os.path.join(HERE, "assets", "voice")
SR = 44100

# name: (tempo, semitones, sway_depth, sway_hz, trim_start_s)
SETTINGS = {
    "kai_hate":    (1.12, 2.0, 0.045, 1.6, 0.0),
    "kai_story":   (1.15, 2.0, 0.045, 1.4, 0.0),
    "kai_million": (1.12, 2.0, 0.05, 1.8, 0.0),
    "kai_behind":  (1.15, 2.0, 0.05, 1.3, 0.0),
    "kai_hideme":  (1.10, 2.0, 0.05, 2.0, 0.0),
    "kai_scream":  (1.08, 2.5, 0.05, 2.2, 0.0),
    "kai_over":    (1.12, 2.0, 0.045, 1.3, 1.70),  # skip the breathy lead-in
    "jynx_drink":  (1.12, 1.5, 0.045, 1.5, 0.0),
    "jynx_fridge": (1.08, 2.0, 0.05, 2.0, 0.0),
    "joe_pattern": (1.12, 1.5, 0.045, 1.4, 0.0),
    "blud_heyyy":  (1.08, 0.5, 0.06, 1.0, 0.0),    # creepier: keep it lowish, big slow sway
}


def decode(path, trim, tempo, semis):
    ratio = 2 ** (semis / 12)
    af = f"rubberband=tempo={tempo}:pitch={ratio:.5f}:formant=preserved"
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", str(trim), "-i", path, "-af", af,
           "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def sway(x, depth, hz):
    """Varispeed wobble: playback rate = 1 + depth*sin(2*pi*hz*t)."""
    n = len(x)
    t = np.arange(n) / SR
    rate = 1 + depth * np.sin(2 * np.pi * hz * t)
    pos = np.cumsum(rate)
    pos = pos[pos < n - 1]
    return np.interp(pos, np.arange(n), x)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (tempo, semis, depth, hz, trim) in SETTINGS.items():
        x = decode(os.path.join(RAW, name + ".mp3"), trim, tempo, semis)
        y = sway(x, depth, hz)
        y = y / (np.max(np.abs(y)) or 1) * 0.95
        pcm = (y * 32767).astype(np.int16)
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        print(f"{name:12s} {len(x) / SR:5.2f}s -> {len(y) / SR:5.2f}s")


if __name__ == "__main__":
    main()
