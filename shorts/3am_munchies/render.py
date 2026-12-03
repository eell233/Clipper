"""Render frames (multiprocess) and pipe them to ffmpeg.

usage:
  python3 render.py stills OUTDIR f1 f2 ...      # PNG stills for checking
  python3 render.py video OUT.mp4 AUDIO.wav       # full 60 s render + mux
"""
import os
import subprocess
import sys
import time
from multiprocessing import Pool

from timeline import NF, FPS


def _frame_bytes(f):
    from scenes import frame
    return frame(f).tobytes()


def _still(args):
    f, outdir = args
    from scenes import frame
    frame(f).save(os.path.join(outdir, "f%04d.png" % f))
    return f


def stills(outdir, frames):
    os.makedirs(outdir, exist_ok=True)
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        for f in pool.imap_unordered(_still, [(f, outdir) for f in frames]):
            pass


def video(out, audio):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920",
           "-r", str(FPS), "-i", "-", "-i", audio,
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", "5600k", "-maxrate", "6400k", "-bufsize", "12800k", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-t", "60", "-movflags", "+faststart", out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        for i, b in enumerate(pool.imap(_frame_bytes, range(NF), chunksize=4)):
            ff.stdin.write(b)
            if i % 100 == 0:
                print("frame %d/%d  %.0fs" % (i, NF, time.time() - t0), flush=True)
    ff.stdin.close()
    ff.wait()
    print("done in %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if sys.argv[1] == "stills":
        stills(sys.argv[2], [int(x) for x in sys.argv[3:]])
    else:
        video(sys.argv[2], sys.argv[3])
