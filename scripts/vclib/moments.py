"""Stage 4: merge moment-finder candidates (or score heuristically), snap to sentence/word boundaries,
enforce length, drop overlaps, rank. Writes moments.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .common import PipelineError, info, read_json, warn, write_json

STOPWORDS = set("""a an the and or but so if then than that this these those to of in on at by for with from as is
are was were be been being it its it's i i'm im me my we our you your you're he she they them their his her him
do does did doing done have has had having not no yes just like really very can could would should will
what when where who whom which why how all any some more most other into out up down over about again
there here than too also only own same such get got go going gonna wanna kind sort thing things lot um uh
yeah okay ok oh well right know mean think actually literally basically one two""".split())

HOOK_WORDS = ["you", "why", "how", "never", "secret", "nobody", "truth", "mistake", "crazy", "insane", "stop",
              "what if", "here's", "imagine", "biggest", "worst", "best", "most", "everyone", "nobody", "wrong",
              "actually", "million", "billion", "fired", "died", "hate", "love", "shocking", "honestly", "listen"]
CONTEXT_STARTS = ("and ", "but ", "so ", "because ", "which ", "or ")
WEAK_STARTS = ("it ", "that ", "this ", "he ", "she ", "they ", "him ", "them ")


def clean_word(w: str) -> str:
    return re.sub(r"[^\w'-]", "", w.lower())


def keywords(text: str, n: int = 4) -> list[str]:
    seen, out = set(), []
    toks = [clean_word(t) for t in text.split()]
    scored = sorted(((len(t) + (3 if t.isdigit() else 0), i, t) for i, t in enumerate(toks)
                     if t and t not in STOPWORDS and (len(t) > 4 or t.isdigit())), reverse=True)
    for _, _, t in scored:
        if t not in seen:
            seen.add(t)
            out.append(t)
        if len(out) >= n:
            break
    return out


# ---------------------------------------------------------------- candidate loading

def _sentence_at(sents: list[dict], t: float, prefer: str) -> int:
    for s in sents:
        if s["s"] - 0.05 <= t <= s["e"] + 0.05:
            return s["i"]
    if prefer == "start":
        nxt = [s for s in sents if s["s"] >= t]
        return nxt[0]["i"] if nxt else sents[-1]["i"]
    prv = [s for s in sents if s["e"] <= t]
    return prv[-1]["i"] if prv else sents[0]["i"]


def load_candidates(run_dir: Path, sents: list[dict]) -> list[dict]:
    out = []
    files = sorted((run_dir / "candidates").glob("*.json"))
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            warn(f"skipping unreadable candidate file {f.name}: {e}")
            continue
        items = data.get("candidates", data) if isinstance(data, dict) else data
        if not isinstance(items, list):
            warn(f"skipping {f.name}: expected a list of candidates")
            continue
        for c in items:
            if not isinstance(c, dict):
                continue
            try:
                if "start_sentence" in c and "end_sentence" in c:
                    si, ei = int(c["start_sentence"]), int(c["end_sentence"])
                else:
                    si = _sentence_at(sents, float(c["start"]), "start")
                    ei = _sentence_at(sents, float(c["end"]), "end")
            except (KeyError, ValueError, TypeError):
                warn(f"skipping malformed candidate in {f.name}: {str(c)[:80]}")
                continue
            si = max(0, min(si, len(sents) - 1))
            ei = max(si, min(ei, len(sents) - 1))
            c = dict(c)
            c["s_idx"], c["e_idx"] = si, ei
            c["source_file"] = f.name
            out.append(c)
    return out


# ---------------------------------------------------------------- snapping

def fit_length(si: int, ei: int, sents: list[dict], mn: float, mx: float) -> tuple[int, int]:
    dur = lambda a, b: sents[b]["e"] - sents[a]["s"]  # noqa: E731
    while dur(si, ei) < mn:
        can_fwd = ei + 1 < len(sents) and dur(si, ei + 1) <= mx
        can_back = si > 0 and dur(si - 1, ei) <= mx
        if can_fwd:
            ei += 1
        elif can_back:
            si -= 1
        else:
            break
    while dur(si, ei) > mx and ei > si:
        ei -= 1
    return si, ei


def word_bounds(si: int, ei: int, sents: list[dict], words: list[dict], cfg: dict, mx: float) -> tuple[float, float, int, int]:
    """Return (start, end, w0, w1) snapped to word edges with padding that never cuts into a neighbour word."""
    w0, w1 = sents[si]["w0"], sents[ei]["w1"]
    # a single sentence longer than max: cut at the biggest pause before the limit
    if words[w1]["e"] - words[w0]["s"] > mx:
        limit = words[w0]["s"] + mx
        best, best_gap = None, -1.0
        for k in range(w0 + 1, w1 + 1):
            if words[k]["e"] > limit:
                break
            gap = (words[k + 1]["s"] - words[k]["e"]) if k + 1 < len(words) else 0
            bonus = 0.5 if words[k]["w"].endswith((",", ";", ":", ".", "!", "?")) else 0
            if gap + bonus > best_gap and words[k]["e"] - words[w0]["s"] > mx * 0.5:
                best, best_gap = k, gap + bonus
        w1 = best if best is not None else w1
    pad_s, pad_e = float(cfg["clips"]["pad_start"]), float(cfg["clips"]["pad_end"])
    prev_end = words[w0 - 1]["e"] if w0 > 0 else 0.0
    next_start = words[w1 + 1]["s"] if w1 + 1 < len(words) else words[w1]["e"] + pad_e
    start = max(prev_end + 0.02, words[w0]["s"] - pad_s, 0.0)
    start = min(start, words[w0]["s"])
    end = min(next_start - 0.02, words[w1]["e"] + pad_e)
    end = max(end, words[w1]["e"])
    return round(start, 3), round(end, 3), w0, w1


def overlaps(a: dict, b: dict) -> bool:
    """Clips overlap if they share any spoken word (padding/breathing room may touch)."""
    return a["w0"] <= b["w1"] and b["w0"] <= a["w1"]


def finalize(cands: list[dict], sents: list[dict], words: list[dict], cfg: dict) -> list[dict]:
    mn, mx = float(cfg["clips"]["min_seconds"]), float(cfg["clips"]["max_seconds"])
    min_score = float(cfg["clips"].get("min_score", 0))
    prepared = []
    for c in cands:
        try:
            score = float(c.get("score", 0))
        except (TypeError, ValueError):
            score = 0
        if score < min_score:
            continue
        si, ei = fit_length(c["s_idx"], c["e_idx"], sents, mn, mx)
        start, end, w0, w1 = word_bounds(si, ei, sents, words, cfg, mx)
        dur = end - start
        if dur < mn * 0.8:  # could not be made long enough (e.g. end of video)
            continue
        text = " ".join(w["w"] for w in words[w0:w1 + 1])
        hook = (c.get("hook_line") or sents[si]["text"]).strip()
        kw = c.get("keywords_for_sfx") or keywords(text)
        if isinstance(kw, str):
            kw = [k.strip() for k in kw.split(",") if k.strip()]
        punch = c.get("punchline_time")
        try:
            punch = float(punch) if punch is not None else None
        except (TypeError, ValueError):
            punch = None
        if punch is None or not (start <= punch <= end):
            punch = sents[ei]["s"] if ei > si else max(start, end - 3)
        prepared.append({
            "start": start, "end": end, "duration": round(dur, 2), "score": round(min(100, max(0, score)), 1),
            "scores": c.get("scores") or {}, "hook_line": hook, "reason": (c.get("reason") or "").strip(),
            "suggested_title": (c.get("suggested_title") or hook[:70]).strip(),
            "keywords_for_sfx": [clean_word(k) for k in kw if clean_word(k)][:8],
            "emphasis_words": [clean_word(k) for k in (c.get("emphasis_words") or []) if clean_word(k)][:10],
            "punchline_time": round(punch, 3),
            "captions": c.get("captions") or {}, "hashtags": c.get("hashtags") or [],
            "emotion": c.get("emotion") or "", "s_idx": si, "e_idx": ei, "w0": w0, "w1": w1, "text": text,
        })
    prepared.sort(key=lambda m: (-m["score"], m["start"]))
    chosen: list[dict] = []
    for m in prepared:
        if any(overlaps(m, o) for o in chosen):
            continue
        chosen.append(m)
    for i, m in enumerate(chosen, 1):
        m["id"] = i
    return chosen


# ---------------------------------------------------------------- heuristic scorer (no-AI mode)

def heuristic_candidates(sents: list[dict], cfg: dict, signals: dict) -> list[dict]:
    mn, mx = float(cfg["clips"]["min_seconds"]), float(cfg["clips"]["max_seconds"])
    win = signals["window"]
    W = signals["windows"]
    cands = []
    for i, s in enumerate(sents):
        first = s["text"].lower().strip()
        hook = 0.0
        if first.endswith("?"):
            hook += 20
        hook += min(25, 5 * sum(1 for h in HOOK_WORDS if re.search(rf"\b{re.escape(h)}\b", first)))
        if any(ch.isdigit() for ch in first):
            hook += 6
        if first.startswith(CONTEXT_STARTS):
            hook -= 15
        if first.startswith(WEAK_STARTS):
            hook -= 8
        hook += 4 * max(0.0, s.get("ez", 0))
        for j in range(i, len(sents)):
            dur = sents[j]["e"] - s["s"]
            if dur > mx:
                break
            if dur < mn:
                continue
            ws = W[int(s["s"] / win):int(sents[j]["e"] / win) + 1]
            if not ws:
                continue
            emo = 5 * max(w["ez"] for w in ws) + 20 * max(w["laugh"] for w in ws) + 3 * sum(w["spike"] for w in ws)
            body = " ".join(x["text"] for x in sents[i:j + 1])
            emo += 3 * body.count("!")
            tail = ws[int(len(ws) * 0.7):] or ws[-1:]
            payoff = 10 * (max(w["laugh"] for w in tail) > 0.5) + 6 * any(w["spike"] for w in tail)
            payoff += 5 * sents[j]["text"].rstrip().endswith(("!", "?"))
            ctx = -10 * bool(re.search(r"\b(as i said|like i said|earlier|mentioned before)\b", body.lower()))
            length = 5 if 25 <= dur <= 45 else 0
            score = 30 + hook + min(30, emo) + payoff + ctx + length
            cands.append({"s_idx": i, "e_idx": j, "score": max(0, min(100, score)),
                          "hook_line": s["text"], "reason": "heuristic: hook words + loudness/laughter signals",
                          "suggested_title": s["text"][:70], "keywords_for_sfx": keywords(body),
                          "scores": {"hook": round(hook, 1), "emotion": round(min(30, emo), 1), "payoff": payoff}})
    return cands


# ---------------------------------------------------------------- entry points

def select(run_dir: Path, cfg: dict, auto: bool = False) -> dict:
    sents = read_json(run_dir / "sentences.json")
    transcript = read_json(run_dir / "transcript.json")
    if not sents or not transcript:
        raise PipelineError("No transcript for this run yet.", "Run the prepare step first.")
    words = transcript["words"]
    if auto:
        signals = read_json(run_dir / "signals.json")
        cands = heuristic_candidates(sents, cfg, signals)
        info(f"heuristic scorer produced {len(cands)} candidate windows")
    else:
        cands = load_candidates(run_dir, sents)
        info(f"loaded {len(cands)} candidates from moment-finder output")
        if not cands:
            raise PipelineError("No moment candidates found in candidates/*.json.",
                                "Run the moment-finder agents on the chunk files first, or use 'select --auto'.")
    moments = finalize(cands, sents, words, cfg)
    if not moments:
        raise PipelineError("No clip-worthy moments survived filtering.",
                            "Lower clips.min_score or widen --min/--max in config.yaml.")
    data = {"auto": auto, "count": int(cfg["clips"]["count"]), "moments": moments}
    write_json(run_dir / "moments.json", data)
    info(f"{len(moments)} non-overlapping moments ranked (top score {moments[0]['score']})")
    return data
