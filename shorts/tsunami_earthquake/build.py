"""Render the short: python build.py [out.mp4]"""
import os, subprocess, sys, time, tempfile
from multiprocessing import Pool
import audio, scenes
from gfx import W, H, FPS

def main(out):
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "mix.wav")
    audio.build(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-t", str(scenes.DURATION),
           "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(os.cpu_count()) as pool:
        for i, fr in enumerate(pool.imap(scenes.render_frame, range(scenes.NFRAMES), chunksize=6)):
            p.stdin.write(fr)
            if i % 300 == 0:
                print(f"frame {i}/{scenes.NFRAMES}  {time.time()-t0:.0f}s", flush=True)
    p.stdin.close()
    p.wait()
    print("done", out, f"{time.time()-t0:.0f}s")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tsunami_earthquake_short.mp4")
