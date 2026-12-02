"""Final assembly: mux video + audio, cover image, script.txt, verification.

Pipeline (run in order):
  python3 tts.py      # Piper voiceover + word timings
  python3 audio.py    # music, sfx, ducking, loop crossfade, loudness
  python3 render.py   # frames -> build/video.mp4
  python3 make.py     # deliverables in ./deliverables
"""
import json, os, subprocess, sys
import render as R
import timeline as TL
from tts import SCRIPT, ORDER

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
OUT = os.path.join(HERE, "deliverables")


def mux(audio, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(BUILD, "video.mp4"), "-i", audio,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                    "-ac", "2", "-t", f"{TL.TOTAL:.3f}", "-movflags", "+faststart", out], check=True)


def cover_v2():
    """Cleaner layout: title block top, question bottom, clash freeze-frame in the middle."""
    R.init_worker()
    surf = R.render(0.62, cover=True)
    ctx = R.cairo.Context(surf)
    g = R.cairo.LinearGradient(0, 150, 0, 760)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.6); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.rectangle(0, 0, 1080, 760); ctx.set_source(g); ctx.fill()
    w1 = R.text_w(ctx, "K-1 ", 150); w2 = R.text_w(ctx, "vs", 100)
    x = 540 - (w1 + w2) / 2
    R.text(ctx, "K-1 ", x + w1 / 2, 320, 150, TL.COL["blue"], outline=8, glow=18)
    R.text(ctx, "vs", x + w1 + w2 / 2, 330, 100, (1, 1, 1), outline=7)
    size = 150
    while R.text_w(ctx, "MUAY THAI:", size) > 1000: size -= 4
    R.text(ctx, "MUAY THAI:", 540, 480, size, TL.COL["red"], outline=8, glow=18)
    g = R.cairo.LinearGradient(0, 1300, 0, 1650)
    g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(0.4, 0, 0, 0, 0.55); g.add_color_stop_rgba(1, 0, 0, 0, 0.3)
    ctx.rectangle(0, 1300, 1080, 400); ctx.set_source(g); ctx.fill()
    R.text(ctx, "WHOSE KICK", 540, 1395, 108, (1, 1, 1), outline=8)
    R.text(ctx, "HITS HARDER?", 540, 1515, 108, TL.COL["gold"], outline=8, glow=14)
    surf.write_to_png(os.path.join(OUT, "cover.png"))


def script_txt():
    names = {"hook": "1. HOOK", "muay": "2. THE MUAY THAI KICK", "k1": "3. THE K-1 KICK",
             "why": "4. WHY THEY'RE DIFFERENT", "strength": "5. STRENGTHS", "weak": "6. WEAKNESSES",
             "loop": "7. LOOP ENDING"}
    lines = ["K-1 vs MUAY THAI: Whose kick hits harder?", "Voiceover script with timestamps (mm:ss.s)", ""]
    for s in ORDER:
        t0 = TL.SPANS[s][0] + TL.VO[s]
        lines.append(f"[{int(t0 // 60):02d}:{t0 % 60:04.1f}] {names[s]}")
        lines.append("    " + " ".join(SCRIPT[s]))
        lines.append("")
    lines.append("(The video loops: \"...ask yourself...\" flows straight back into \"K-1 or Muay Thai?\")")
    lines.append("")
    lines.append("Word-level timings for recording your own voice: see word_timings.json")
    with open(os.path.join(OUT, "script.txt"), "w") as f: f.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "word_timings.json"), "w") as f:
        json.dump([dict(word=w["w"], start=round(w["s"], 3), end=round(w["e"], 3)) for w in TL.WORDS], f, indent=0)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    mux(os.path.join(BUILD, "mix_voice.wav"), os.path.join(OUT, "kicks_loop.mp4"))
    mux(os.path.join(BUILD, "mix_novoice.wav"), os.path.join(OUT, "kicks_loop_novoice.mp4"))
    cover_v2()
    script_txt()
    print("done:", os.listdir(OUT))
