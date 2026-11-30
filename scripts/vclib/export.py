"""Stage 8: render each clip (one ffmpeg pass), write metadata, thumbnail and index.html."""
from __future__ import annotations

import hashlib
import html
import json
import random
import re
import shutil
import time
from pathlib import Path

from . import reframe, sfx, subtitles
from .common import (PLUGIN_ROOT, PipelineError, ffprobe, fmt_ts, info, read_json, require_binary, run, warn,
                     write_json)
from .moments import STOPWORDS, clean_word

PLATFORM_TAGS = {"tiktok": ["fyp", "foryou"], "instagram": ["reels", "reelsinstagram"], "youtube_shorts": ["shorts"]}


# ---------------------------------------------------------------- metadata

def hashtags_for(moment: dict) -> list[str]:
    tags = []
    for t in moment.get("hashtags") or []:
        t = re.sub(r"[^\w]", "", str(t).lstrip("#"))
        if t:
            tags.append(t.lower())
    for k in (moment.get("keywords_for_sfx") or []) + (moment.get("emphasis_words") or []):
        k = re.sub(r"[^\w]", "", k)
        if k and k not in STOPWORDS and len(k) > 2 and not k.isdigit():
            tags.append(k.lower())
    out = list(dict.fromkeys(tags))[:4]
    if len(out) < 3:
        out += [t for t in ["viral", "clips", "podcast"] if t not in out][: 3 - len(out)]
    return out[:5]


def captions_for(moment: dict, tags: list[str]) -> dict:
    given = moment.get("captions") or {}
    title = moment["suggested_title"]
    hook = moment["hook_line"]
    base = " ".join(f"#{t}" for t in tags)
    out = {
        "tiktok": given.get("tiktok") or f"{hook} 👀 Wait for it...\n\n{base} #{' #'.join(PLATFORM_TAGS['tiktok'])}",
        "instagram": given.get("instagram") or f"{title}\n\n\"{hook}\"\n\nWould you agree? Drop your take below 👇\n\n{base} #{' #'.join(PLATFORM_TAGS['instagram'])}",
        "youtube_shorts": given.get("youtube_shorts") or f"{title} #shorts {base}",
    }
    return out


def write_metadata(moment: dict, ident: dict, out_base: Path) -> dict:
    tags = hashtags_for(moment)
    caps = captions_for(moment, tags)
    meta = {
        "clip": out_base.name,
        "title": moment["suggested_title"],
        "hook_line": moment["hook_line"],
        "score": moment["score"],
        "reason": moment["reason"],
        "hashtags": [f"#{t}" for t in tags],
        "captions": caps,
        "source": {"title": ident.get("title"), "url_or_path": ident.get("webpage_url") or ident.get("source"),
                   "start": moment["start"], "end": moment["end"],
                   "start_ts": fmt_ts(moment["start"]), "end_ts": fmt_ts(moment["end"])},
        "duration": round(moment["end"] - moment["start"], 2),
        "transcript": moment["text"],
    }
    write_json(out_base.with_suffix(".json"), meta)
    txt = [
        f"TITLE: {meta['title']}",
        f"SCORE: {meta['score']}",
        f"HOOK: {meta['hook_line']}",
        f"SOURCE: {meta['source']['url_or_path']} [{meta['source']['start_ts']} - {meta['source']['end_ts']}]",
        f"WHY: {meta['reason']}",
        f"HASHTAGS: {' '.join(meta['hashtags'])}",
        "",
        "--- TikTok ---", caps["tiktok"], "",
        "--- Instagram Reels ---", caps["instagram"], "",
        "--- YouTube Shorts ---", caps["youtube_shorts"], "",
        "--- Transcript ---", meta["transcript"],
    ]
    out_base.with_suffix(".txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    return meta


# ---------------------------------------------------------------- rendering

def _ffmpeg_path_escape(p: str) -> str:
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def render_clip(moment: dict, ctx: dict, cfg: dict, out_base: Path) -> dict:
    require_binary("ffmpeg")
    video = Path(ctx["video"])
    probe = ctx["probe"]
    words = ctx["words"]
    start, end = moment["start"], moment["end"]
    dur = round(end - start, 3)
    work = ctx["run_dir"] / "render" / out_base.name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    # 5. reframe
    vgraph, mode = reframe.plan_reframe(video, probe, start, end, cfg, ctx["scene_cuts"], work)
    info(f"reframe: {mode}")

    # 6. subtitles
    subtitles.detect_emphasis(moment, words)
    kw_times = subtitles.build_ass(moment, words, cfg, work / "subs.ass")
    font, fonts_dir = subtitles.resolve_font(cfg)
    ass_opt = "ass=subs.ass"
    if fonts_dir:
        ass_opt += f":fontsdir='{_ffmpeg_path_escape(str(fonts_dir.resolve()))}'"
    info(f"subtitles: style={cfg['subtitles']['style']} font='{font}' ({len(kw_times)} keyword hits)")

    # 7. sfx + music
    seed = int(hashlib.md5(f"{ctx['ident']['id']}-{moment['id']}".encode()).hexdigest()[:8], 16)
    laugh_times = [w["t"] - start for w in ctx["windows"] if start <= w["t"] <= end and w["laugh"] >= 0.7]
    events = sfx.plan(moment, kw_times, laugh_times, cfg, seed)
    if str(cfg["sfx"]["intensity"]).lower() not in ("off", "false", "none") and not events:
        if not sfx.library(Path(cfg["sfx"]["folder"])):
            warn(f"no SFX files in ./{cfg['sfx']['folder']}/<category>/ - rendering without sound effects")
    music = None
    if cfg["music"].get("enabled", True):
        tracks = sfx.music_tracks(Path(cfg["music"]["folder"]))
        if tracks:
            music = random.Random(seed).choice(tracks).resolve()
            info(f"music bed: {music.name}")
    extra_inputs, agraph = sfx.build_audio_graph(events, music, dur, cfg, first_input=1)

    e = cfg["export"]
    graph = f"{vgraph};[vbase]{ass_opt}[vout];{agraph}"
    (work / "filter.txt").write_text(graph, encoding="utf-8")
    tmp_out = work / "clip.mp4"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-stats",
           "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(video),
           *extra_inputs,
           "-filter_complex", graph, "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", str(e.get("preset", "veryfast")), "-crf", str(e.get("crf", 20)),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(e.get("fps", 30)),
           "-c:a", "aac", "-b:a", str(e.get("audio_bitrate", "192k")), "-ar", "48000",
           "-movflags", "+faststart", "-t", f"{dur:.3f}", str(tmp_out)]
    write_json(work / "ffmpeg_cmd.json", cmd)
    t0 = time.time()
    run(cmd, cwd=work, desc=f"ffmpeg render of {out_base.name}")
    tmp_out = _loudness_touchup(tmp_out, float(e.get("loudness_lufs", -14)), str(e.get("audio_bitrate", "192k")))
    final = out_base.with_suffix(".mp4")
    shutil.move(str(tmp_out), final)
    info(f"encoded {final.name} in {time.time() - t0:.1f}s")

    # thumbnail: a frame shortly after the hook lands
    thumb_t = min(max(0.8, dur * 0.15), dur - 0.1)
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{thumb_t:.2f}", "-i", str(final), "-frames:v", "1", "-q:v", "3",
         str(out_base.with_suffix(".jpg"))], desc="thumbnail")
    meta = write_metadata(moment, ctx["ident"], out_base)
    meta.update({"reframe": mode, "sfx": events, "music": music.name if music else None})
    write_json(out_base.with_suffix(".json"), meta)
    return meta


def measure_lufs(path: Path) -> float | None:
    proc = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a", "-af", "ebur128", "-f", "null", "-"],
               desc="loudness measurement")
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr.decode("utf-8", "replace"))
    return float(m[-1]) if m else None


def _loudness_touchup(path: Path, target: float, bitrate: str) -> Path:
    """Single-pass loudnorm undershoots on short clips; measure and apply a small linear correction
    (with a limiter) so the clip lands within ~0.5 LU of the target. Video is stream-copied."""
    try:
        lufs = measure_lufs(path)
    except PipelineError:
        return path
    if lufs is None or abs(lufs - target) <= 0.5 or lufs < -60:
        if lufs is not None:
            info(f"loudness {lufs:.1f} LUFS")
        return path
    gain = max(-10.0, min(10.0, target - lufs))
    fixed = path.with_name("clip_ln.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-map", "0:v", "-map", "0:a", "-c:v", "copy",
         "-af", f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false", "-c:a", "aac", "-b:a", bitrate, "-ar", "48000",
         "-movflags", "+faststart", str(fixed)], desc="loudness correction")
    new = measure_lufs(fixed)
    info(f"loudness {lufs:.1f} -> {new:.1f} LUFS" if new is not None else f"loudness corrected by {gain:+.1f} dB")
    return fixed


def verify_clip(path: Path, cfg: dict) -> dict:
    p = ffprobe(path)
    e = cfg["export"]
    if (p["width"], p["height"]) != (int(e["width"]), int(e["height"])):
        raise PipelineError(f"{path.name} is {p['width']}x{p['height']}, expected {e['width']}x{e['height']}")
    if not p["has_audio"]:
        raise PipelineError(f"{path.name} has no audio")
    return p


# ---------------------------------------------------------------- index.html

def write_index(out_dir: Path, title: str) -> Path:
    metas = []
    for j in sorted(out_dir.glob("clip_*.json")):
        m = read_json(j)
        if m and (out_dir / (j.stem + ".mp4")).is_file():
            metas.append((j.stem, m))
    tmpl = (PLUGIN_ROOT / "templates" / "index.html.tmpl").read_text(encoding="utf-8")
    cards = []
    for stem, m in metas:
        caps = m.get("captions", {})
        cap_html = "".join(
            f'<details><summary>{html.escape(label)}</summary><pre>{html.escape(caps.get(k, ""))}</pre>'
            f'<button onclick="copyText(this)">Copy</button></details>'
            for k, label in (("tiktok", "TikTok"), ("instagram", "Instagram Reels"), ("youtube_shorts", "YouTube Shorts")))
        cards.append(f"""
    <article class="card">
      <video src="{stem}.mp4" poster="{stem}.jpg" controls preload="none" playsinline></video>
      <div class="body">
        <div class="row"><span class="score s{int(m.get('score', 0)) // 20}">{m.get('score', 0):.0f}</span>
          <h2>{html.escape(m.get('title', stem))}</h2></div>
        <p class="hook">“{html.escape(m.get('hook_line', ''))}”</p>
        <p class="meta">{stem} · {m.get('duration', 0):.0f}s · source {html.escape(m['source']['start_ts'])}–{html.escape(m['source']['end_ts'])}</p>
        <p class="reason">{html.escape(m.get('reason', ''))}</p>
        <p class="tags">{html.escape(' '.join(m.get('hashtags', [])))}</p>
        {cap_html}
      </div>
    </article>""")
    page = tmpl.replace("{{TITLE}}", html.escape(title)).replace("{{COUNT}}", str(len(metas))).replace(
        "{{CARDS}}", "\n".join(cards) or "<p>No clips rendered yet.</p>")
    idx = out_dir / "index.html"
    idx.write_text(page, encoding="utf-8")
    return idx
