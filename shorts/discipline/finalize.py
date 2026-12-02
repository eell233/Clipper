"""Mux video + mix, write SRT (same caption groups as burned-in), export thumbnail.
usage: python3 finalize.py [--preview]"""
import os, sys, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render as R
from PIL import Image

OUT = os.path.join(HERE, "output"); os.makedirs(OUT, exist_ok=True)
NAME = "discipline_vs_diligence_vs_motivation"

def ts(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def write_srt(path):
    lines = []
    for k, g in enumerate(R.GROUPS, 1):
        text = " ".join(R.TL["words"][i]["w"] for i in g["idx"])
        lines += [str(k), f"{ts(g['start'])} --> {ts(g['end'])}", text, ""]
    open(path, "w").write("\n".join(lines))

def main():
    preview = "--preview" in sys.argv
    vid = os.path.join(R.BUILD, "video_preview.mp4" if preview else "video.mp4")
    out = os.path.join(OUT if not preview else R.BUILD, f"{NAME}{'_preview' if preview else ''}.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vid, "-i", os.path.join(R.BUILD, "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", out], check=True)
    print("wrote", out)
    if preview: return
    write_srt(os.path.join(OUT, f"{NAME}.srt"))
    # thumbnail: the chart payoff (all three lines drawn, DISCIPLINE pill up) at full res
    t_thumb = R.SHOTS["chart"]["end"] - 0.2
    Image.fromarray(R.render_frame(int(round(t_thumb * R.FPS)))).save(os.path.join(OUT, f"{NAME}_thumbnail.png"))
    print("thumbnail @", round(t_thumb, 2))

if __name__ == "__main__":
    main()
