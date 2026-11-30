"""Stage 2: word-level transcript via faster-whisper, with a captions fallback.

Output schema (transcript.json):
{
  "language": "en", "engine": "whisper:small" | "captions:<file>",
  "words":    [{"w": "Hello", "s": 0.12, "e": 0.40}, ...],
  "segments": [{"s": 0.12, "e": 3.1, "text": "..."}]
}
"""
from __future__ import annotations

import html
import re
import time
from pathlib import Path

from .common import PipelineError, info, warn


# ---------------------------------------------------------------- whisper

def _whisper(audio: Path, cfg: dict) -> dict:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise PipelineError("faster-whisper is not installed.", "Run /viral-clipper:clip-setup.")
    t = cfg["transcribe"]
    device = t.get("device") or "auto"
    compute = t.get("compute_type") or "auto"
    if compute == "auto":
        compute = "default"
    model_name = t.get("whisper_model") or "small"
    info(f"loading faster-whisper model '{model_name}' (first use downloads it) ...")
    try:
        model = WhisperModel(model_name, device=device, compute_type=compute)
    except Exception as e:  # network errors, bad model names, CUDA issues
        raise PipelineError(f"Could not load whisper model '{model_name}': {str(e).splitlines()[0][:300]}",
                            "Check your internet connection (the model is downloaded from huggingface.co on first use), "
                            "or set transcribe.whisper_model to a model you already have.")
    try:
        # Pass decoded 16 kHz mono samples instead of a path: avoids faster-whisper's PyAV decoding, which breaks
        # with some PyAV releases (e.g. av>=17 removed open(metadata_errors=...)).
        import soundfile as sf
        samples, sr = sf.read(str(audio), dtype="float32", always_2d=False)
        if getattr(samples, "ndim", 1) > 1:
            samples = samples.mean(axis=1)
        if sr != 16000:
            raise PipelineError(f"expected 16 kHz audio, got {sr} Hz")
        segments, inf = model.transcribe(samples, word_timestamps=True, vad_filter=True,
                                         beam_size=int(t.get("beam_size") or 5), language=t.get("language") or None)
        return _collect(segments, inf, model_name)
    except PipelineError:
        raise
    except Exception as e:
        raise PipelineError(f"Whisper transcription failed: {type(e).__name__}: {str(e)[:300]}",
                            "Try another transcribe.whisper_model, or update: pip install -U faster-whisper")


def _collect(segments, inf, model_name: str) -> dict:
    total = max(1.0, float(inf.duration or 1.0))
    words, segs = [], []
    last_report = time.time()
    for seg in segments:
        segs.append({"s": round(seg.start, 3), "e": round(seg.end, 3), "text": seg.text.strip()})
        for w in seg.words or []:
            txt = w.word.strip()
            if txt:
                words.append({"w": txt, "s": round(w.start, 3), "e": round(max(w.end, w.start + 0.02), 3),
                              "p": round(float(w.probability or 0), 3)})
        if time.time() - last_report > 5:
            info(f"transcribed {seg.end:.0f}s / {total:.0f}s ({100 * seg.end / total:.0f}%)")
            last_report = time.time()
    return {"language": inf.language, "engine": f"whisper:{model_name}", "words": words, "segments": segs}


# ---------------------------------------------------------------- captions

TS = r"(\d+:)?\d{1,2}:\d{2}[.,]\d{3}"


def _ts(s: str) -> float:
    s = s.replace(",", ".")
    parts = s.split(":")
    sec = float(parts[-1])
    mins = int(parts[-2]) if len(parts) >= 2 else 0
    hrs = int(parts[-3]) if len(parts) >= 3 else 0
    return hrs * 3600 + mins * 60 + sec


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"\[[^\]]*\]|\([^)]*music[^)]*\)", " ", text, flags=re.I)  # [Music], (music)
    return re.sub(r"\s+", " ", text).strip()


def parse_captions(path: Path) -> dict:
    """Parse VTT/SRT. YouTube auto-captions carry inline <00:00:01.234> word timings which we use
    directly; otherwise word times are interpolated across each cue by character length."""
    raw = path.read_text(encoding="utf-8", errors="replace").replace("\r", "")
    blocks = re.split(r"\n\s*\n", raw)
    cues = []
    for b in blocks:
        m = re.search(rf"({TS})\s*-->\s*({TS})", b)
        if not m:
            continue
        start, end = _ts(m.group(1)), _ts(m.group(3))
        body = b[m.end():].split("\n", 1)[1] if "\n" in b[m.end():] else ""
        cues.append((start, end, body.strip()))

    words: list[dict] = []
    has_inline = any(re.search(rf"<{TS}>", c[2]) for c in cues)
    if has_inline:
        # Auto-captions repeat each line twice (rolling); only lines with inline stamps carry new words.
        for start, end, body in cues:
            for line in body.split("\n"):
                if not re.search(rf"<{TS}>", line):
                    continue
                parts = re.split(rf"<({TS})>", line)
                # parts: [text0, ts1, _grp, text1, ts2, _grp, text2 ...]
                cur_t = start
                chunks = [(cur_t, parts[0])]
                i = 1
                while i < len(parts):
                    t = _ts(parts[i])
                    txt = parts[i + 2] if i + 2 < len(parts) else ""
                    chunks.append((t, txt))
                    i += 3
                for j, (t, txt) in enumerate(chunks):
                    txt = _clean(txt)
                    if not txt:
                        continue
                    t_end = chunks[j + 1][0] if j + 1 < len(chunks) else end
                    toks = txt.split()
                    dur = max(0.05, (t_end - t) / max(1, len(toks)))
                    for k, tok in enumerate(toks):
                        words.append({"w": tok, "s": round(t + k * dur, 3), "e": round(t + (k + 1) * dur, 3)})
    else:
        prev_text = ""
        for start, end, body in cues:
            text = _clean(body.replace("\n", " "))
            if not text or text == prev_text:
                continue
            # rolling captions: drop the prefix already emitted by the previous cue
            if prev_text and text.startswith(prev_text):
                text = text[len(prev_text):].strip()
            prev_text = _clean(body.replace("\n", " "))
            toks = text.split()
            if not toks:
                continue
            total_chars = sum(len(t) + 1 for t in toks)
            t = start
            for tok in toks:
                d = (end - start) * (len(tok) + 1) / total_chars
                words.append({"w": tok, "s": round(t, 3), "e": round(t + d, 3)})
                t += d
    words.sort(key=lambda w: w["s"])
    # de-duplicate overlapping repeats
    dedup: list[dict] = []
    for w in words:
        if dedup and w["w"] == dedup[-1]["w"] and abs(w["s"] - dedup[-1]["s"]) < 0.05:
            continue
        if dedup and w["s"] < dedup[-1]["e"]:
            dedup[-1]["e"] = max(dedup[-1]["s"] + 0.02, w["s"])
        dedup.append(w)
    if not dedup:
        raise PipelineError(f"No usable words found in captions file {path.name}.")
    return {"language": None, "engine": f"captions:{path.name}", "words": dedup, "segments": _segments(dedup)}


def _segments(words: list[dict]) -> list[dict]:
    segs, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > 1.0 or len(cur) > 25):
            segs.append({"s": cur[0]["s"], "e": cur[-1]["e"], "text": " ".join(x["w"] for x in cur)})
            cur = []
        cur.append(w)
    if cur:
        segs.append({"s": cur[0]["s"], "e": cur[-1]["e"], "text": " ".join(x["w"] for x in cur)})
    return segs


def _pick_caption(captions: list[str]) -> Path | None:
    if not captions:
        return None
    paths = [Path(c) for c in captions if Path(c).is_file()]
    # prefer manual English subs, then anything English, then whatever exists
    def rank(p: Path):
        n = p.name.lower()
        return (0 if ".en." in n and "orig" not in n else 1 if "en" in n else 2, len(n))
    return sorted(paths, key=rank)[0] if paths else None


def transcribe(audio: Path, captions: list[str], cfg: dict) -> dict:
    engine = (cfg["transcribe"].get("engine") or "auto").lower()
    cap = _pick_caption(captions)
    if engine == "captions":
        if not cap:
            raise PipelineError("transcribe.engine is 'captions' but no captions were found.",
                                "Use engine: auto, or place an .srt/.vtt next to the video with the same name.")
        info(f"using captions file {cap.name}")
        return parse_captions(cap)
    try:
        return _whisper(audio, cfg)
    except PipelineError as e:
        if engine == "auto" and cap:
            warn(f"{e}")
            warn(f"falling back to captions file {cap.name} (word timings approximated)")
            return parse_captions(cap)
        raise
