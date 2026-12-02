"""Word timings for each narration segment using faster-whisper word timestamps."""
import json, os, re, numpy as np, soundfile as sf
from scipy.signal import resample_poly
from faster_whisper import WhisperModel
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build")
d = json.load(open(os.path.join(B, "segs.json")))
a, sr = sf.read(os.path.join(B, "voice_dry.wav"))
a16 = resample_poly(a, 1, 3).astype(np.float32)
m = WhisperModel("small.en", device="cpu", compute_type="int8")
words = []
for s in d["segs"]:
    cap = s["text"].split()
    i0, i1 = int(s["start"] * 16000), int(s["end"] * 16000)
    clip = np.concatenate([np.zeros(4800, np.float32), a16[i0:i1], np.zeros(4800, np.float32)])
    res, _ = m.transcribe(clip, word_timestamps=True, language="en", initial_prompt=s["text"].replace("…", "..."))
    ww = [w for seg in res for w in seg.words]
    ts = [[max(0, w.start - .3) + s["start"], max(0, w.end - .3) + s["start"]] for w in ww]
    # merge split times like "3" ".07" into one token
    k = 1
    while k < len(ts):
        if re.match(r"^\s*[.:]\d", ww[k].word):
            ts[k - 1][1] = ts[k][1]; del ts[k]; ww = ww[:k] + ww[k + 1:]
        else: k += 1
    if len(ts) == len(cap):
        method = "whisper"
    else:  # proportional fallback over the detected speech region
        st = ts[0][0] if ts else s["start"]; en = ts[-1][1] if ts else s["end"]
        L = np.array([len(re.sub(r"\W", "", c)) + 1 for c in cap], float); cs = np.concatenate([[0], np.cumsum(L)]) / L.sum()
        ts = [(st + cs[j] * (en - st), st + cs[j + 1] * (en - st)) for j in range(len(cap))]
        method = f"proportional({len(ww)} vs {len(cap)})"
    s["words"] = [dict(w=c, start=round(max(t0, s["start"]), 3), end=round(min(t1, s["end"]), 3)) for c, (t0, t1) in zip(cap, ts)]
    print(f'{s["start"]:6.2f} {method:22s} {s["text"]}  ->  {" ".join(w.word.strip() for w in ww)}')
json.dump(d, open(os.path.join(B, "timeline.json"), "w"), indent=1)
