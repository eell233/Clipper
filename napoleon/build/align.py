"""Word-level timings: whisper word timestamps mapped onto the script's spoken tokens."""
import json, re, difflib, sys
from faster_whisper import WhisperModel
sys.path.insert(0, "build"); from tts import LINES  # noqa (tts.py guarded below)

wav, segs = "build/voice_raw.wav", json.load(open("build/voice_raw_segs.json"))
m = WhisperModel("base.en", device="cpu", compute_type="int8")
import soundfile as sf, numpy as np
from scipy.signal import resample_poly
_x, _sr = sf.read(wav, dtype="float32")
_x = resample_poly(_x, 16000, _sr).astype(np.float32)
res, _ = m.transcribe(_x, word_timestamps=True, beam_size=5, language="en")
W = [(w.word, w.start, w.end) for s in res for w in s.words]
json.dump(W, open("build/whisper_words.json", "w"), indent=0)
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())

# spoken tokens with the display word index they belong to
spoken, owner, disp_words = [], [], []
for li, line in enumerate(LINES):
    disp, sp, _, chap = line[:4]
    dtoks, stoks = disp.split(), sp.replace("-", " ").split()
    si = 0
    for dt in dtoks:
        di = len(disp_words); disp_words.append({"word": dt, "line": li, "chapter": chap})
        n = len({"1769": "Seventeen sixty nine", "1793": "Seventeen ninety three", "1796": "Seventeen ninety six",
                 "1804": "Eighteen oh four", "1805": "Eighteen oh five", "1812": "Eighteen twelve",
                 "1815": "Eighteen fifteen"}.get(norm(dt), "x").split())
        for _ in range(n):
            spoken.append(stoks[si]); owner.append(di); si += 1
    assert si == len(stoks), (disp, sp)

a = [norm(t) for t in spoken]; b = [norm(w[0]) for w in W]
times = [None]*len(spoken)
for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
    for k in range(blk.size): times[blk.a+k] = (W[blk.b+k][1], W[blk.b+k][2])
matched = sum(t is not None for t in times)
# interpolate unmatched tokens, constrained to their line's segment bounds
for i in range(len(times)):
    if times[i] is None:
        seg = segs[disp_words[owner[i]]["line"]]
        j = i
        while j < len(times) and times[j] is None: j += 1
        lo = max(times[i-1][1] if i > 0 and times[i-1] else seg["start"], seg["start"])
        hi = min(times[j][0] if j < len(times) else seg["end"], seg["end"]) if j < len(times) else seg["end"]
        if hi <= lo: hi = lo + 0.2*(j-i)
        n = j - i
        for k in range(n): times[i+k] = (lo+(hi-lo)*k/n, lo+(hi-lo)*(k+1)/n)
for di, w in enumerate(disp_words):
    ts = [times[i] for i in range(len(spoken)) if owner[i] == di]
    w["start"], w["end"] = round(ts[0][0], 3), round(ts[-1][1], 3)
json.dump(disp_words, open("build/words.json", "w"), indent=1)
print(f"whisper words: {len(W)}, spoken tokens: {len(spoken)}, matched: {matched}")
print("WHISPER:", " ".join(w[0].strip() for w in W))
