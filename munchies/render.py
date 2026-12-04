"""Render all 1800 frames (4 workers, ordered) straight into ffmpeg, mux the mastered audio."""
import os, subprocess, sys, time
from multiprocessing import Pool
from timeline import NFRAMES, FPS, W, H

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "munchies_loop.mp4")


def work(i):
    from scenes import render_frame
    return render_frame(i).tobytes()


def main():
    frames = range(NFRAMES) if len(sys.argv) < 2 else range(int(sys.argv[1]), int(sys.argv[2]))
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", os.path.join(HERE, "build", "mix.wav"),
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-g", "60", "-x264-params", "keyint=60:min-keyint=30",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-t", f"{NFRAMES / FPS:.3f}", "-movflags", "+faststart", OUT]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(4) as p:
        for n, buf in enumerate(p.imap(work, frames, chunksize=4)):
            ff.stdin.write(buf)
            if n % 150 == 0:
                print(f"  frame {n}/{len(frames)}  {time.time() - t0:.0f}s", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
