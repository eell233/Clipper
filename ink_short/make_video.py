"""Render FOX vs FROG: frames (multiprocess) -> H.264, synth audio -> AAC, mux to a TikTok/Reels-ready MP4.

usage: python3 make_video.py [out.mp4] [--workers N] [--start S --end E]   (start/end in seconds for previews)
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import wave
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

_L = None


def _init():
    global _L
    from gfx import Layers
    from world import layers
    layers()
    _L = Layers()


def _frame(i):
    from shots import render_frame
    return render_frame(_L, i).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="fox_vs_frog.mp4")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=60.0)
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()
    from gfx import W, H
    from shots import FPS
    import audio

    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "audio.wav")
    snd = audio.build()
    i0, i1 = int(a.start * audio.SR), int(a.end * audio.SR)
    with wave.open(wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(audio.SR)
        w.writeframes((snd[i0:i1] * 32767).astype("int16").tobytes())

    frames = range(int(round(a.start * FPS)), int(round(a.end * FPS)))
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav,
           "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-profile:v", "high", "-level", "4.2",
           "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-g", str(FPS * 2), "-r", str(FPS),
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", a.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(a.workers, initializer=_init) as pool:
        for k, buf in enumerate(pool.imap(_frame, frames, chunksize=4)):
            ff.stdin.write(buf)
            if k % 60 == 0:
                el = time.time() - t0
                print(f"frame {k}/{len(frames)}  {el:.0f}s elapsed", flush=True)
    ff.stdin.close()
    ff.wait()
    print("done", a.out, f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
