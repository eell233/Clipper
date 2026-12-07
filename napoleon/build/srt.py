"""Write napoleon_short.srt from the same caption chunks burned into the video."""
import sys, re
sys.path.insert(0, "build")
from render import chunks, chunk_times, words
def ts(t):
    ms = int(round(t*1000)); return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
out = []
for k, (ch, (a, b)) in enumerate(zip(chunks, chunk_times), 1):
    txt = " ".join(words[i]["word"] for i in ch)
    if k == 1: txt = "..." + txt
    out.append(f"{k}\n{ts(a)} --> {ts(b)}\n{txt}\n")
open("napoleon_short.srt", "w").write("\n".join(out)); print(len(out), "cues")
