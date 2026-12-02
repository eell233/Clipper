"""Word timings per narration line: faster-whisper word timestamps, matched to the caption words
with a sequence alignment (handles '3:07' being heard as '3' '.07', etc.); unmatched words are interpolated."""
import json, os, re, difflib, numpy as np, soundfile as sf
from scipy.signal import resample_poly
from faster_whisper import WhisperModel
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build")
d = json.load(open(os.path.join(B, "segs.json")))
a, sr = sf.read(os.path.join(B, "voice_dry.wav"))
a16 = resample_poly(a, 1, 3).astype(np.float32)
m = WhisperModel("small.en", device="cpu", compute_type="int8")
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower().replace("3:07", "307").replace("3:06", "306"))
for s in d["segs"]:
    cap = s["text"].split()
    i0, i1 = int(s["start"] * 16000), int(s["end"] * 16000)
    clip = np.concatenate([np.zeros(4800, np.float32), a16[i0:i1], np.zeros(4800, np.float32)])
    res, _ = m.transcribe(clip, word_timestamps=True, language="en", initial_prompt=s["text"].replace("…", "..."))
    ww = [[w.word, max(0, w.start - .3) + s["start"], max(0, w.end - .3) + s["start"]] for seg in res for w in seg.words]
    k = 1
    while k < len(ww):     # merge "3" ".07" -> "3.07"
        if re.match(r"^\s*[.:]\d", ww[k][0]): ww[k - 1][0] += ww[k][0].strip(); ww[k - 1][2] = ww[k][2]; del ww[k]
        else: k += 1
    hn = [norm(w[0]) for w in ww]; cn = [norm(c) for c in cap]
    st = [None] * len(cap); en = [None] * len(cap)
    for blk in difflib.SequenceMatcher(None, cn, hn, autojunk=False).get_matching_blocks():
        for j in range(blk.size):
            st[blk.a + j], en[blk.a + j] = ww[blk.b + j][1], ww[blk.b + j][2]
    s0 = ww[0][1] if ww else s["start"]; s1 = ww[-1][2] if ww else s["end"]
    known = [i for i in range(len(cap)) if st[i] is not None]
    for i in range(len(cap)):   # interpolate gaps between matched neighbours
        if st[i] is None:
            prv = max([j for j in known if j < i], default=None); nxt = min([j for j in known if j > i], default=None)
            t0 = en[prv] if prv is not None else s0; t1 = st[nxt] if nxt is not None else s1
            lo = prv if prv is not None else -1; hi = nxt if nxt is not None else len(cap)
            f0 = (i - lo - 1) / (hi - lo - 1); f1 = (i - lo) / (hi - lo - 1)
            st[i], en[i] = t0 + (t1 - t0) * f0, t0 + (t1 - t0) * f1
    s["words"] = [dict(w=c, start=round(max(x, s["start"]), 3), end=round(min(y, s["end"]), 3)) for c, x, y in zip(cap, st, en)]
    print(f'{s["start"]:6.2f} matched {len(known)}/{len(cap)}  {s["text"][:50]}  ->  {" ".join(w[0].strip() for w in ww)[:70]}')
json.dump(d, open(os.path.join(B, "timeline.json"), "w"), indent=1)
