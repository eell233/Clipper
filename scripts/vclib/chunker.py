"""Stage 3b: split the transcript into sentences (with signal tags) and write chunk files that the
moment-finder agent reads.

sentences.json: [{"i": 0, "s": 0.12, "e": 3.4, "w0": 0, "w1": 11, "text": "...", "tags": "LOUD+2.1 LAUGH"}]
chunks/chunk_01.txt: human/LLM-readable sentence list for one transcript window.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import fmt_ts, write_json

END_PUNCT = re.compile(r"[.!?…][\"'”’)\]]*$")


def build_sentences(words: list[dict], max_words: int = 40) -> list[dict]:
    sents, cur = [], []

    def flush():
        if cur:
            w0 = cur[0]
            w1 = cur[-1]
            sents.append({"i": len(sents), "s": words[w0]["s"], "e": words[w1]["e"], "w0": w0, "w1": w1,
                          "text": " ".join(words[k]["w"] for k in cur)})
            cur.clear()

    for k, w in enumerate(words):
        if cur and w["s"] - words[cur[-1]]["e"] > 1.2:  # long pause = boundary
            flush()
        cur.append(k)
        if END_PUNCT.search(w["w"]):
            flush()
        elif len(cur) >= max_words and w["w"].endswith((",", ";", ":")):
            flush()
        elif len(cur) >= max_words + 15:
            flush()
    flush()
    return sents


def tag_sentences(sents: list[dict], signals: dict) -> None:
    win = signals["window"]
    W = signals["windows"]
    for s in sents:
        a, b = int(s["s"] / win), int(s["e"] / win) + 1
        ws = W[a:b] or W[max(0, a - 1):a + 1]
        if not ws:
            s["tags"] = ""
            continue
        tags = []
        ez = max(w["ez"] for w in ws)
        if ez >= 1.0:
            tags.append(f"LOUD+{ez:.1f}")
        if any(w["spike"] for w in ws):
            tags.append("SPIKE")
        lg = max(w["laugh"] for w in ws)
        if lg >= 0.6:
            tags.append(f"LAUGH{lg:.1f}")
        if sum(w["cut"] for w in ws):
            tags.append("CUT")
        rz = sum(w["rz"] for w in ws) / len(ws)
        if rz >= 1.0:
            tags.append("FAST")
        elif -2.0 < rz <= -1.0:
            tags.append("SLOW")
        # pause right before this sentence (dramatic beat)
        s["tags"] = " ".join(tags)
        s["ez"] = round(ez, 2)
        s["laugh"] = round(lg, 2)


def write_chunks(sents: list[dict], run_dir: Path, cfg: dict, title: str) -> list[dict]:
    chunk_len = float(cfg["moments"]["chunk_seconds"])
    overlap = float(cfg["moments"]["chunk_overlap_seconds"])
    cdir = run_dir / "chunks"
    cdir.mkdir(parents=True, exist_ok=True)
    for old in cdir.glob("chunk_*"):
        old.unlink()
    chunks = []
    if not sents:
        return chunks
    start = sents[0]["s"]
    end_all = sents[-1]["e"]
    while True:
        stop = start + chunk_len
        members = [s for s in sents if s["s"] >= start - 0.01 and s["s"] < stop]
        if members:
            chunks.append(members)
        if stop >= end_all:
            break
        start = stop - overlap
    out = []
    n = len(chunks)
    c = cfg["clips"]
    for idx, members in enumerate(chunks, 1):
        name = f"chunk_{idx:02d}"
        lines = [
            f"# VIDEO: {title}",
            f"# CHUNK {idx} of {n}: {fmt_ts(members[0]['s'])} - {fmt_ts(members[-1]['e'])}",
            f"# Clip length must be {c['min_seconds']:.0f}-{c['max_seconds']:.0f}s. "
            f"Propose up to {cfg['moments']['candidates_per_chunk']} candidates.",
            "# Format: [sentence_id] start-end (seconds) | signal tags | text",
            "# Tags: LOUD+z=louder than usual, SPIKE=sudden energy jump, LAUGH=laughter-like burst,",
            "#       CUT=scene cut, FAST/SLOW=speech rate vs normal",
            "",
        ]
        for s in members:
            lines.append(f"[{s['i']}] {s['s']:.2f}-{s['e']:.2f} | {s.get('tags', '')} | {s['text']}")
        (cdir / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        out.append({"name": name, "file": str(cdir / f"{name}.txt"),
                    "output": str(run_dir / "candidates" / f"{name}.json"),
                    "start": members[0]["s"], "end": members[-1]["e"], "sentences": len(members)})
    write_json(run_dir / "chunks.json", out)
    return out
