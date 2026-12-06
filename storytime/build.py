"""Render the storytime short: python3 build.py [--preview SECONDS...] [--out PATH]

Frames: Pillow + numpy (engine/characters/backgrounds/scenes), captions from timeline.
Audio: audio.py mixes voice-over, blip voice, synthesized SFX and music.
Encode: ffmpeg (H.264 + AAC, 1080x1920, 30 fps).
"""
import argparse
import math
import os
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import Canvas, W, H, FPS, SS, INK, font, back_out, seg
from captions import draw_captions
from timeline import DURATION
import scenes as S

SHOTS = [
    (0.00, 2.70, S.s_hook),
    (2.70, 4.65, S.s_phone),
    (4.65, 6.35, S.s_pigeon),
    (6.35, 9.95, S.s_door),
    (9.95, 12.50, S.s_universe),
    (12.50, 15.30, S.s_walk),
    (15.30, 17.75, S.s_slowmo),
    (17.75, 20.00, S.s_trip),
    (20.00, 22.00, S.s_girl_walk),
    (22.00, 22.90, S.s_girl_look),
    (22.90, 23.75, S.s_me_shock),
    (23.75, 25.90, S.s_hearts),
    (25.90, 28.10, S.s_hairfix),
    (28.10, 30.80, S.s_twist),
    (30.80, 33.00, S.s_shatter),
    (33.00, 34.40, S.s_cool),
    (34.40, 36.10, S.s_shoot),
    (36.10, 37.90, S.s_joke1),
    (37.90, 40.30, S.s_joke2),
    (40.30, 41.60, S.s_joke3),
    (41.60, 44.60, S.s_silence),
    (44.60, 47.40, S.s_number),
    (47.40, 50.80, S.s_chad_line),
    (50.80, 52.85, S.s_subface),
    (52.85, 55.10, S.s_bestfriend),
    (55.10, DURATION, S.s_pot),
]

# small screen-space tags: (start, end, text, x, y, colour)
TAGS = [
    (15.30, 17.75, "SLOW-MO 0.25x", 230, 640, (255, 255, 255)),
    (23.75, 25.90, "time: slowed", 230, 640, (255, 240, 250)),
    (41.10, 41.60, "ba dum tss", 540, 650, (255, 230, 90)),
]

NFRAMES = int(round(DURATION * FPS))


def render_frame(i):
    T = i / FPS
    for a, b, fn in SHOTS:
        if a <= T < b:
            break
    c = Canvas(i)
    fn(c, T - a, T)
    # screen-space overlays (not affected by camera)
    for a2, b2, txt, x, y, col in TAGS:
        if a2 <= T < b2:
            sc = back_out(seg(T, a2, a2 + 0.2))
            f = font(40 * SS * sc)
            c.d.text((x * SS, y * SS), txt, font=f, fill=col, stroke_width=int(6 * SS * sc), stroke_fill=INK,
                     anchor="mm")
    draw_captions(c.img, T)
    return c.finish().tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                  "sub5_storytime.mp4"))
    ap.add_argument("--stills", nargs="*", type=float, help="render PNG stills at these times and exit")
    ap.add_argument("--stills-dir", default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--frames", type=int, default=None, help="render only the first N frames (test)")
    ap.add_argument("--speed", type=float, default=1.25, help="playback speed of the final video (1.0 = original)")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    if args.stills is not None:
        from PIL import Image
        sdir = args.stills_dir or os.path.join(here, "stills")
        os.makedirs(sdir, exist_ok=True)
        for t in args.stills:
            i = int(round(t * FPS))
            im = Image.frombytes("RGB", (W, H), render_frame(i))
            p = os.path.join(sdir, f"still_{t:05.2f}.png")
            im.save(p)
            print(p)
        return

    import audio
    wav = os.path.join(here, "build_audio.wav")
    audio.render(wav)

    n = args.frames or NFRAMES
    final = os.path.abspath(args.out)
    out = final if args.speed == 1.0 else os.path.join(here, "build_1x.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{n / FPS:.3f}", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(args.workers) as pool:
        for k, buf in enumerate(pool.imap(render_frame, range(n), chunksize=4)):
            proc.stdin.write(buf)
            if k % 150 == 0:
                print(f"frame {k}/{n}", flush=True)
    proc.stdin.close()
    proc.wait()
    if args.speed != 1.0:
        # speed up picture and sound together; atempo keeps voices at their normal pitch
        sp = args.speed
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out,
                        "-filter_complex", f"[0:v]setpts=PTS/{sp},fps={FPS}[v];[0:a]atempo={sp}[a]",
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-movflags", "+faststart", final], check=True)
        os.remove(out)
    print("wrote", final)


if __name__ == "__main__":
    main()
