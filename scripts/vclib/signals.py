"""Stage 3: per-window supporting signals.

signals.json:
{
  "window": 1.0,
  "duration": 312.4,
  "scene_cuts": [12.3, 48.0, ...],
  "windows": [{"t": 0, "db": -23.1, "ez": 0.4, "spike": 0, "laugh": 0.12, "wps": 2.6, "rz": -0.3, "cut": 0}, ...]
}
  db    loudness of the window (dBFS, RMS)
  ez    loudness z-score vs the whole video (robust)
  spike 1 if the window is a sudden energy jump vs the preceding seconds
  laugh 0..1 laughter-like burst score (rhythmic 3-8 Hz energy bursts + noisy spectrum)
  wps   words per second (3 s smoothed)
  rz    speech-rate z-score (fast talking > 0, slow/pausing < 0)
  cut   number of scene cuts inside the window
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .common import PipelineError, info, warn


def _robust_z(x: np.ndarray) -> np.ndarray:
    med = np.median(x)
    mad = np.median(np.abs(x - med)) * 1.4826
    if mad < 1e-6:
        mad = np.std(x) or 1.0
    return (x - med) / mad


def _smooth(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 1 or len(x) < n:
        return x
    k = np.ones(n) / n
    return np.convolve(x, k, mode="same")


def audio_signals(wav: Path, win: float) -> dict:
    try:
        import soundfile as sf
        import librosa
    except ImportError:
        raise PipelineError("librosa/soundfile not installed.", "Run /viral-clipper:clip-setup.")
    y, sr = sf.read(str(wav), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if len(y) < sr:
        raise PipelineError("Audio track is shorter than one second.")
    duration = len(y) / sr
    n_win = int(np.ceil(duration / win))
    hop = 160  # 10 ms at 16 kHz
    rms = librosa.feature.rms(y=y, frame_length=640, hop_length=hop, center=True)[0]
    env_rate = sr / hop
    flat = librosa.feature.spectral_flatness(y=y, n_fft=1024, hop_length=hop * 4)[0]
    flat_rate = sr / (hop * 4)
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop, units="time")

    db = np.zeros(n_win)
    mod = np.zeros(n_win)
    fl = np.zeros(n_win)
    onset_rate = np.zeros(n_win)
    for i in range(n_win):
        a, b = int(i * win * env_rate), int((i + 1) * win * env_rate)
        seg = rms[a:b]
        if len(seg) == 0:
            db[i] = -80
            continue
        db[i] = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        # envelope modulation: share of envelope energy in the 3-8 Hz band, over a 2 s span
        a2, b2 = int(max(0, (i - 0.5) * win * env_rate)), int(min(len(rms), (i + 1.5) * win * env_rate))
        e = rms[a2:b2]
        if len(e) > 32 and e.std() > 1e-6:
            spec = np.abs(np.fft.rfft((e - e.mean()) * np.hanning(len(e)))) ** 2
            freqs = np.fft.rfftfreq(len(e), d=1 / env_rate)
            band = spec[(freqs >= 3) & (freqs <= 8)].sum()
            tot = spec[(freqs >= 0.5) & (freqs <= 20)].sum() + 1e-9
            mod[i] = band / tot
        fa, fb = int(i * win * flat_rate), int((i + 1) * win * flat_rate)
        fl[i] = float(np.median(flat[fa:fb])) if fb > fa else 0
        onset_rate[i] = np.sum((onsets >= i * win) & (onsets < (i + 1) * win)) / win

    ez = _robust_z(db)
    spike = np.zeros(n_win, dtype=int)
    for i in range(n_win):
        prev = db[max(0, i - 4):i]
        if len(prev) and ez[i] > 1.0 and db[i] - prev.mean() > 4.0:
            spike[i] = 1
    loud = np.clip((ez + 4.0) / 2.5, 0, 1)  # only excludes near-silence; laughter is often quieter than speech
    # Voiced speech keeps the window-median spectral flatness very low (~0.002); laughter and cheering are
    # breathy/noisy (median ~0.03-0.1). Rhythmic 3-8 Hz bursts alone are not enough (syllables do that too).
    noisy = np.clip((fl - 0.015) / 0.05, 0, 1)
    rhythm = np.clip(mod / 0.45, 0, 1)
    onset_n = np.clip(onset_rate / 5.0, 0, 1)
    laugh = np.clip(noisy * (0.6 + 0.4 * rhythm) * (0.8 + 0.2 * onset_n) * loud, 0, 1)
    return {"duration": duration, "n": n_win, "db": db, "ez": ez, "spike": spike, "laugh": laugh}


def scene_cuts(video: Path, threshold: float) -> list[float]:
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
    except ImportError:
        warn("PySceneDetect not installed - skipping scene cuts")
        return []
    try:
        v = open_video(str(video))
        sm = SceneManager()
        sm.auto_downscale = True
        sm.add_detector(ContentDetector(threshold=threshold, min_scene_len=15))
        sm.detect_scenes(v, show_progress=False)
        scenes = sm.get_scene_list()
        return [round(s[0].get_seconds(), 3) for s in scenes[1:]]
    except Exception as e:  # decoding problems should not kill the run
        warn(f"scene detection failed ({e}) - continuing without scene cuts")
        return []


def speech_rate(words: list[dict], n_win: int, win: float) -> tuple[np.ndarray, np.ndarray]:
    counts = np.zeros(n_win)
    for w in words:
        i = int(((w["s"] + w["e"]) / 2) / win)
        if 0 <= i < n_win:
            counts[i] += 1
    wps = _smooth(counts / win, 3)
    speaking = wps > 0.3
    rz = np.zeros(n_win)
    if speaking.sum() > 5:
        mu, sd = wps[speaking].mean(), wps[speaking].std() or 1.0
        rz = np.where(speaking, (wps - mu) / sd, -2.0)
    return wps, rz


def analyze(video: Path, wav: Path, transcript: dict, cfg: dict) -> dict:
    win = float(cfg["signals"]["window_seconds"])
    info("audio energy + laughter-like bursts (librosa) ...")
    a = audio_signals(wav, win)
    info("scene cuts (PySceneDetect) ...")
    cuts = scene_cuts(video, float(cfg["signals"]["scene_threshold"]))
    info("speech rate ...")
    wps, rz = speech_rate(transcript["words"], a["n"], win)
    # dense transcribed speech is unlikely to be laughter
    a["laugh"] = a["laugh"] * np.where(wps > 2.0, 0.5, 1.0)
    cut_counts = np.zeros(a["n"], dtype=int)
    for c in cuts:
        i = int(c / win)
        if 0 <= i < a["n"]:
            cut_counts[i] += 1
    windows = [{
        "t": round(i * win, 2), "db": round(float(a["db"][i]), 1), "ez": round(float(a["ez"][i]), 2),
        "spike": int(a["spike"][i]), "laugh": round(float(a["laugh"][i]), 2), "wps": round(float(wps[i]), 2),
        "rz": round(float(rz[i]), 2), "cut": int(cut_counts[i]),
    } for i in range(a["n"])]
    info(f"{len(windows)} windows, {len(cuts)} scene cuts, {int(a['spike'].sum())} energy spikes, "
         f"{int((a['laugh'] > 0.6).sum())} laughter-like windows")
    return {"window": win, "duration": round(a["duration"], 3), "scene_cuts": cuts, "windows": windows}
