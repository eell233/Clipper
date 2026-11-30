"""Stage 1: get the source video (yt-dlp or local file) into the cache, plus captions."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from .common import PipelineError, info, read_json, require_binary, run, warn, write_json, ffprobe

URL_RE = re.compile(r"^https?://", re.I)
CAPTION_EXTS = (".vtt", ".srt")


def is_url(src: str) -> bool:
    return bool(URL_RE.match(src.strip()))


def _ytdlp_cmd() -> list[str]:
    # Use the same interpreter so a venv install of yt-dlp is picked up.
    return [sys.executable, "-m", "yt_dlp"]


def _check_ytdlp() -> None:
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        raise PipelineError("yt-dlp is not installed.", "Run /viral-clipper:clip-setup (or: pip install -U yt-dlp).")


def identify(src: str) -> dict:
    """Return {id, title, kind, source} without downloading the media."""
    if is_url(src):
        _check_ytdlp()
        try:
            proc = run(_ytdlp_cmd() + ["-J", "--no-playlist", "--no-warnings", src], desc="yt-dlp metadata lookup")
        except PipelineError as e:
            raise PipelineError(str(e), "Check the URL and your internet connection. If YouTube changed something, "
                                "update yt-dlp: pip install -U yt-dlp (in ~/.viral-clipper/venv if you used setup --install). "
                                "Private or age-restricted videos need cookies: download the file yourself and pass its path.")
        try:
            meta = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise PipelineError("yt-dlp returned unreadable metadata.", "Try updating yt-dlp: pip install -U yt-dlp")
        vid = re.sub(r"[^\w-]", "_", str(meta.get("id") or hashlib.sha1(src.encode()).hexdigest()[:12]))
        return {"id": f"yt-{vid}", "title": meta.get("title") or vid, "kind": "url", "source": src,
                "duration": meta.get("duration"), "uploader": meta.get("uploader"), "webpage_url": meta.get("webpage_url", src)}
    p = Path(src).expanduser()
    if not p.is_file():
        raise PipelineError(f"Input not found: {src}", "Pass a YouTube URL or the path to a local video file.")
    p = p.resolve()
    st = p.stat()
    digest = hashlib.sha1(f"{p}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:10]
    return {"id": f"local-{re.sub(r'[^\w-]', '_', p.stem)[:40]}-{digest}", "title": p.stem, "kind": "local", "source": str(p)}


def _find_sidecar_captions(video: Path) -> list[Path]:
    out = []
    for f in sorted(video.parent.glob(video.stem + "*")):
        if f.suffix.lower() in CAPTION_EXTS:
            out.append(f)
    return out


def fetch(ident: dict, cache_root: Path, cfg: dict) -> dict:
    """Make sure the media exists locally. Returns {video, captions:[...], probe}."""
    require_binary("ffmpeg")
    cache = cache_root / ident["id"]
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "download.json"
    manifest = read_json(manifest_path)
    if manifest and Path(manifest["video"]).is_file():
        info(f"already downloaded: {manifest['video']}")
        manifest["cached"] = True
        return manifest

    if ident["kind"] == "local":
        video = Path(ident["source"])
        captions = [str(c) for c in _find_sidecar_captions(video)]
    else:
        _check_ytdlp()
        h = int(cfg["download"]["max_height"])
        fmt = (f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/b[height<={h}][ext=mp4]/"
               f"bv*[height<={h}]+ba/b[height<={h}]/b")
        info(f"downloading best mp4 up to {h}p with yt-dlp ...")
        run(_ytdlp_cmd() + [
            "--no-playlist", "--no-warnings", "--newline", "-f", fmt,
            "--merge-output-format", "mp4", "-o", str(cache / "video.%(ext)s"), ident["source"],
        ], desc="yt-dlp download", capture=False)
        candidates = sorted(cache.glob("video.*"), key=lambda p: p.stat().st_size, reverse=True)
        candidates = [c for c in candidates if c.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
        if not candidates:
            raise PipelineError("yt-dlp finished but no video file was produced.")
        video = candidates[0]
        # Captions are best-effort: a missing or rate-limited subtitle track must not fail the run.
        try:
            run(_ytdlp_cmd() + [
                "--no-playlist", "--no-warnings", "--skip-download", "--write-subs", "--write-auto-subs",
                "--sub-langs", cfg["download"]["subtitle_langs"], "--sub-format", "vtt/best",
                "-o", str(cache / "captions.%(ext)s"), ident["source"],
            ], desc="yt-dlp captions")
        except PipelineError as e:
            warn(f"captions not downloaded ({str(e).splitlines()[0]}) - continuing without them")
        captions = [str(c) for c in sorted(cache.glob("captions*")) if c.suffix.lower() in CAPTION_EXTS]

    probe = ffprobe(video)
    if not probe["has_audio"]:
        raise PipelineError(f"{video.name} has no audio track - there is nothing to transcribe.")
    manifest = {"video": str(video), "captions": captions, "probe": probe, "title": ident["title"]}
    write_json(manifest_path, manifest)
    info(f"video: {video.name}  {probe['width']}x{probe['height']} @ {probe['fps']:.2f}fps, {probe['duration']:.1f}s")
    if captions:
        info(f"captions: {', '.join(Path(c).name for c in captions)}")
    return manifest


def extract_audio(video: Path, out_wav: Path) -> Path:
    if out_wav.is_file() and out_wav.stat().st_size > 1000:
        return out_wav
    tmp = out_wav.with_name(out_wav.stem + ".tmp.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
         str(tmp)], desc="audio extraction")
    tmp.replace(out_wav)
    return out_wav
