"""Synthesize the voiceover with Piper (neural TTS) and get word timings by forced alignment.

Alignment: each sentence clip is transcribed by faster-whisper with word timestamps; the recognised words
are matched to the known script words with difflib.  Matched words take Whisper's timings directly; any
unmatched run (e.g. digits vs spelled-out numbers) is given the time span of the corresponding Whisper
words, split in proportion to character length.  Output: build/vo.wav + build/timeline.json
"""
import json, re, sys, wave, difflib, os
import numpy as np
from piper import PiperVoice, SynthesisConfig
from faster_whisper import WhisperModel
sys.path.insert(0, os.path.dirname(__file__))
from script_data import SCENES, tokenize, spoken_text

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "build")
os.makedirs(BUILD, exist_ok=True)
VOICE = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user-Clipper/158382ec-7675-5614-a532-95ec049ec250/scratchpad/voices/en_US-lessac-high.onnx"
LENGTH_SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 0.97

voice = PiperVoice.load(VOICE)
cfg = SynthesisConfig(length_scale=LENGTH_SCALE, noise_scale=0.6, noise_w_scale=0.7)
wmodel = WhisperModel("small.en", device="cpu", compute_type="int8")

def synth(text):
    path = os.path.join(BUILD, "_tmp.wav")
    with wave.open(path, "wb") as wf:
        voice.synthesize_wav(text, wf, syn_config=cfg)
    with wave.open(path) as wf:
        sr = wf.getframerate()
        a = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    # resample to 48 kHz (linear interp is fine for speech at 22.05k -> 48k after the model's own band limit)
    n = int(round(len(a) * SR / sr))
    a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    # trim silence
    env = np.abs(a) > 0.01
    idx = np.where(env)[0]
    a = a[max(0, idx[0] - 480): idx[-1] + 2400]
    return a

def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())

def align(audio, tokens):
    from scipy.signal import resample_poly
    a16 = resample_poly(audio, 1, 3).astype(np.float32)
    segs, _ = wmodel.transcribe(a16, word_timestamps=True, language="en", beam_size=5,
                                initial_prompt=" ".join(sp for _, sp in tokens))
    ww = [w for s in segs for w in s.words]
    rec = [norm(w.word) for w in ww]
    # expand script tokens into spoken words
    sw, owner = [], []
    for ti, (_, sp) in enumerate(tokens):
        for w in re.split(r"[\s-]+", sp):
            if norm(w):
                sw.append(norm(w)); owner.append(ti)
    st = [None] * len(sw); en = [None] * len(sw)
    sm = difflib.SequenceMatcher(a=sw, b=rec, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                st[i1 + k] = ww[j1 + k].start; en[i1 + k] = ww[j1 + k].end
        elif op == "replace":
            t0, t1 = ww[j1].start, ww[j2 - 1].end
            L = np.array([len(sw[i]) + 1 for i in range(i1, i2)], float)
            c = np.concatenate([[0], np.cumsum(L)]) / L.sum()
            for k, i in enumerate(range(i1, i2)):
                st[i] = t0 + c[k] * (t1 - t0); en[i] = t0 + c[k + 1] * (t1 - t0)
    # fill deletions by interpolation between neighbours
    dur = len(audio) / SR
    for i in range(len(sw)):
        if st[i] is None:
            prev = en[i - 1] if i > 0 and en[i - 1] is not None else 0.0
            j = i
            while j < len(sw) and st[j] is None: j += 1
            nxt = st[j] if j < len(sw) else dur
            n = j - i
            for k in range(n):
                st[i + k] = prev + (nxt - prev) * k / n; en[i + k] = prev + (nxt - prev) * (k + 1) / n
    matched = sum(1 for op in sm.get_opcodes() if op[0] == "equal" for _ in range(op[2] - op[1]))
    out = []
    for ti, (disp, _) in enumerate(tokens):
        ks = [k for k in range(len(sw)) if owner[k] == ti]
        out.append(dict(text=disp, start=float(st[ks[0]]), end=float(en[ks[-1]])))
    # enforce monotonic
    for i in range(1, len(out)):
        out[i]["start"] = max(out[i]["start"], out[i - 1]["start"] + 0.04)
        out[i]["end"] = max(out[i]["end"], out[i]["start"] + 0.08)
    return out, matched / max(1, len(sw)), " ".join(w.word.strip() for w in ww)

GAP = 0.32
timeline, vo, t = [], [], 0.0
lead = {"hook": 0.05}
for sc in SCENES:
    t_scene = t
    t += lead.get(sc["key"], 0.12)
    sents = []
    for si, s in enumerate(sc["sentences"]):
        toks = tokenize(s)
        a = synth(spoken_text(s))
        words, score, heard = align(a, toks)
        print(f"[{sc['key']}] match={score:.2f} heard: {heard}")
        vo.append((t, a))
        for w in words: w["start"] += t; w["end"] += t
        sents.append(dict(text=s, start=t, end=t + len(a) / SR, words=words))
        t += len(a) / SR + (GAP if si < len(sc["sentences"]) - 1 else 0)
    t += 0.5 + {"connectome": 1.3, "compare": 0.7, "simulation": 1.1, "slicing": 0.4, "tracing": 0.4}.get(sc["key"], 0)
    timeline.append(dict(key=sc["key"], start=t_scene, end=t, sentences=sents))
total = t + 2.4  # end-card hold
timeline[-1]["end"] = total
buf = np.zeros(int(total * SR) + SR, np.float32)
for t0, a in vo:
    i = int(t0 * SR); buf[i:i + len(a)] += a
buf = buf[: int(total * SR)]
import soundfile as sf
sf.write(os.path.join(BUILD, "vo.wav"), buf, SR)
json.dump(dict(duration=total, scenes=timeline), open(os.path.join(BUILD, "timeline.json"), "w"), indent=1)
for sc in timeline:
    print(f"{sc['key']:11s} {sc['start']:6.2f} -> {sc['end']:6.2f}  ({sc['end']-sc['start']:.2f}s)")
print("TOTAL", round(total, 2))
