#!/usr/bin/env python3
"""Generate a short synthetic test video for the viral-clipper pipeline.

  python3 tests/make_sample.py out_dir/

Produces out_dir/sample.mp4 (1920x1080, ~2 min) and out_dir/sample.srt (sidecar captions):
  * speech from espeak-ng (falls back to tones if espeak-ng is missing, which means no transcript)
  * a face (scikit-image's public-domain astronaut photo, if installed) that drifts left/right,
    so speaker tracking has something to follow; otherwise an ffmpeg test pattern
  * a hard scene cut halfway, plus loud laughter-like bursts after the punchlines
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import wave
from pathlib import Path

LINES = [
    "Have you ever wondered why most people never finish what they start?",
    "I spent ten years studying this, and the answer shocked me.",
    "It is not laziness. It is not motivation. It is something much simpler.",
    "Most people quit because they set goals that are way too big.",
    "So here is the secret. Make the first step so small that it feels ridiculous.",
    "One push up. One page. One minute.",
    "That is it. That is the whole trick, and it works every single time!",
    "Now let me tell you about the worst advice I ever got.",
    "My first boss told me to never ask questions in meetings.",
    "He said questions make you look stupid.",
    "So I stayed quiet for two whole years, and guess what happened?",
    "I got fired, because nobody knew what I was working on!",
    "The lesson is simple. Ask the question. The smartest people in the room ask the most questions.",
    "Here is a crazy fact about money that nobody talks about.",
    "If you save just five dollars a day, you will have over one hundred thousand dollars in thirty years.",
    "Five dollars. That is one coffee.",
    "Compound interest is the most powerful force in the universe, and it is completely free!",
    "Thanks for watching, and remember, start small and ask questions.",
]
LAUGH_AFTER = {6, 11, 16}   # loud burst after these lines
FPS = 30
W, H = 1920, 1080


def run(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def wav_duration(p: Path) -> float:
    with wave.open(str(p)) as w:
        return w.getnframes() / float(w.getframerate())


def srt_ts(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_out").resolve()
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "_build"
    tmp.mkdir(exist_ok=True)
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if not espeak:
        print("! espeak-ng not found - the sample will have tones only (no speech). "
              "Install espeak-ng (apt install espeak-ng / brew install espeak-ng) for a realistic test.")

    pieces, cues, t = [], [], 0.6
    silence = tmp / "sil.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", "0.6", silence])
    pieces.append(silence)
    for i, line in enumerate(LINES):
        p = tmp / f"line_{i:02d}.wav"
        if espeak:
            run([espeak, "-v", "en-us", "-s", "155", "-a", "160", "-w", str(p), line])
            run(["ffmpeg", "-y", "-v", "error", "-i", p, "-ar", "22050", "-ac", "1", str(p) + ".r.wav"])
            Path(str(p) + ".r.wav").replace(p)
        else:
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f={300 + 20 * i}:r=22050", "-t", "2.5", p])
        d = wav_duration(p)
        cues.append((t, t + d, line))
        pieces.append(p)
        t += d
        gap = 0.45
        if i in LAUGH_AFTER:
            # laughter-like: rhythmic (5 Hz) bursts of filtered noise, loud
            lp = tmp / f"laugh_{i:02d}.wav"
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "anoisesrc=color=pink:r=22050:a=0.9,highpass=f=300,lowpass=f=3500,"
                 "volume='0.25+0.75*gt(sin(2*PI*5*t),0)':eval=frame", "-t", "1.6", "-ac", "1", lp])
            pieces.append(lp)
            t += wav_duration(lp)
            gap = 0.3
        sp = tmp / f"gap_{i:02d}.wav"
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", str(gap), sp])
        pieces.append(sp)
        t += gap
    total = t + 0.5
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in pieces))
    audio = tmp / "audio.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "2", audio])

    # ---- video
    half = round(total / 2, 2)
    face = None
    try:
        from skimage import data
        import numpy as np  # noqa: F401
        import cv2
        img = data.astronaut()[:, :, ::-1]  # RGB->BGR
        face = tmp / "face.png"
        cv2.imwrite(str(face), cv2.resize(img, (620, 620)))
    except Exception:
        print("! scikit-image/opencv not available - using a test pattern (no face; tests the no-face fallback)")
    if face:
        # face drifts left -> right in the first half, sits at the right in the second half (after a cut)
        x_expr = (f"if(lt(t,{half}),200+(W-w-400)*(0.5-0.5*cos(2*PI*t/{half})),W-w-180)")
        vf = (f"[0:v][1:v]overlay=x='{x_expr}':y=(H-h)/2+20*sin(t*1.3):eval=frame,"
              f"drawbox=enable='gte(t,{half})':x=0:y=0:w=iw:h=ih:color=0x203050@0.35:t=fill[v]")
        inputs = ["-f", "lavfi", "-i", f"color=c=0x3a5a40:s={W}x{H}:r={FPS}:d={total:.2f}", "-loop", "1", "-i", str(face)]
    else:
        vf = f"[0:v]drawbox=enable='gte(t,{half})':x=0:y=0:w=iw:h=ih:color=red@0.4:t=fill[v]"
        inputs = ["-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r={FPS}:d={total:.2f}"]
    video = out / "sample.mp4"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-i", str(audio), "-filter_complex", vf, "-map", "[v]",
         "-map", f"{2 if face else 1}:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", "-shortest", str(video)])
    srt = out / "sample.srt"
    srt.write_text("".join(f"{i + 1}\n{srt_ts(a)} --> {srt_ts(b)}\n{txt}\n\n" for i, (a, b, txt) in enumerate(cues)))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"✓ {video} ({total:.1f}s)\n✓ {srt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
