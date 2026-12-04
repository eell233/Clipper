"""Mux video + mix into final_video.mp4, then verify length, A/V-caption sync and the loop seam."""
import json
import os
import subprocess
import sys

import numpy as np

from audio import SR, read_wav_any
from timeline import BUILD, DUR, FPS, Timeline

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "final_video.mp4")


def probe(path):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration:stream=codec_type,duration,width,height,r_frame_rate,nb_frames",
                                   "-of", "json", path], capture_output=True, text=True, check=True).stdout)
    return j


def frame_at(path, idx):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"select=eq(n\\,{idx})", "-vframes", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(np.float32)


def main():
    vid = os.path.join(BUILD, "video_silent.mp4")
    mixp = os.path.join(BUILD, "mix.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", mixp, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{DUR}", "-movflags", "+faststart", OUT],
                   check=True)
    j = probe(OUT)
    dur = float(j["format"]["duration"])
    streams = {s["codec_type"]: s for s in j["streams"]}
    v, a = streams["video"], streams["audio"]
    print(f"final: {OUT}")
    print(f"  container duration {dur:.3f}s | video {float(v['duration']):.3f}s ({v.get('nb_frames')} frames, "
          f"{v['r_frame_rate']}, {v['width']}x{v['height']}) | audio {float(a['duration']):.3f}s")
    ok_len = abs(dur - 60) <= 0.5 and abs(float(v["duration"]) - float(a["duration"])) < 0.1
    print(f"  length check (60 +/- 0.5 s, A/V equal): {'PASS' if ok_len else 'FAIL'}")

    # --- sync: every caption word must sit on voiced audio in the final mix's voice stem
    tl = Timeline()
    voice = read_wav_any(os.path.join(BUILD, "voice.wav"))
    hop = int(0.005 * SR)
    rms = np.sqrt(np.convolve(voice ** 2, np.ones(hop) / hop, "same"))
    thr = 0.02
    offs, misses = [], 0
    for s in tl.timing["sentences"]:
        t = s["start"]
        i = int(t * SR)
        seg = rms[max(0, i - int(0.3 * SR)): i + int(0.3 * SR)]
        sent = rms[int(s["start"] * SR): int(s["end"] * SR) + 1]
        lthr = 0.08 * sent.max()
        on = np.argmax(seg > lthr)
        if seg[on] <= lthr:
            misses += 1
            continue
        offs.append((on - min(i, int(0.3 * SR))) / SR)
    offs = np.array(offs) * 1000
    print(f"  caption/voice onset offset over {len(offs)} sentences: mean {offs.mean():+.0f} ms, "
          f"max |{np.abs(offs).max():.0f}| ms, unmatched {misses}")
    covered = 0
    for w in tl.words:
        a0, b0 = int(w["s"] * SR), int(max(w["e"], w["s"] + 0.05) * SR)
        covered += rms[a0:b0].max() > thr
    print(f"  words whose caption window contains speech: {covered}/{len(tl.words)}")
    ok_sync = np.abs(offs).max() < 80 and misses == 0
    print(f"  sync check (onsets within 80 ms): {'PASS' if ok_sync else 'FAIL'}")

    # --- loop seam: first vs last frame, and music level at both ends
    f0, fl = frame_at(OUT, 0), frame_at(OUT, int(DUR * FPS) - 1)
    art = slice(0, 1150)  # compare the picture above the caption band
    diff = np.abs(f0[art] - fl[art]).mean()
    print(f"  first vs last frame mean pixel difference (art area): {diff:.2f} / 255")
    g = np.load(os.path.join(BUILD, "music_gain.npy"))
    print(f"  music gain at frame 0: {20 * np.log10(g[0]):.2f} dB, at the last sample: {20 * np.log10(g[-1]):.2f} dB")
    mixw = read_wav_any(mixp)
    jump = abs(float(mixw[0]) - float(mixw[-1]))
    print(f"  sample jump across the loop point: {jump:.4f}")
    return 0 if ok_len and ok_sync else 1


if __name__ == "__main__":
    sys.exit(main())
