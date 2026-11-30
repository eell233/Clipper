"""Shared helpers: errors, progress output, run state, subprocess + ffprobe wrappers."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[2]

STAGES = ["download", "transcribe", "signals", "chunk", "moments", "render"]
STAGE_LABELS = {
    "download": "DOWNLOAD",
    "transcribe": "TRANSCRIBE",
    "signals": "SIGNAL ANALYSIS",
    "chunk": "CHUNK TRANSCRIPT",
    "moments": "FIND VIRAL MOMENTS",
    "render": "REFRAME + SUBTITLES + SFX + EXPORT",
}


class PipelineError(Exception):
    """An error with a human-friendly hint about how to fix it."""

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.hint = hint


# ---------------------------------------------------------------- output

_LOG_FILE: Path | None = None


def set_log_file(path: Path | None) -> None:
    global _LOG_FILE
    _LOG_FILE = path
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)


def log(msg: str = "", *, err: bool = False) -> None:
    stream = sys.stderr if err else sys.stdout
    print(msg, file=stream, flush=True)
    if _LOG_FILE:
        with open(_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def stage_banner(stage: str, note: str = "") -> float:
    idx = STAGES.index(stage) + 1 if stage in STAGES else 0
    label = STAGE_LABELS.get(stage, stage.upper())
    log(f"\n[{idx}/{len(STAGES)}] {label}{(' - ' + note) if note else ''}")
    return time.time()


def stage_done(t0: float, msg: str = "done") -> None:
    log(f"      ✓ {msg} ({time.time() - t0:.1f}s)")


def stage_skip(msg: str) -> None:
    log(f"      ↺ {msg} (cached - resuming)")


def info(msg: str) -> None:
    log(f"      · {msg}")


def warn(msg: str) -> None:
    log(f"      ! {msg}")


# ---------------------------------------------------------------- json/state

def read_json(path: Path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        raise PipelineError(f"Corrupt JSON file {path}: {e}",
                            "Delete the file and re-run the command; that stage will be redone.")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


class RunState:
    """Tracks which stages finished for a run so a failed run can resume."""

    def __init__(self, run_dir: Path):
        self.path = run_dir / "state.json"
        self.data = read_json(self.path, {}) or {}
        self.data.setdefault("stages", {})

    def done(self, stage: str) -> bool:
        return bool(self.data["stages"].get(stage, {}).get("done"))

    def mark(self, stage: str, **extra) -> None:
        self.data["stages"][stage] = {"done": True, "at": time.strftime("%Y-%m-%d %H:%M:%S"), **extra}
        self.save()

    def reset(self, stage: str) -> None:
        """Invalidate a stage and every later stage."""
        if stage in STAGES:
            for s in STAGES[STAGES.index(stage):]:
                self.data["stages"].pop(s, None)
        self.save()

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value) -> None:
        self.data[key] = value
        self.save()

    def save(self) -> None:
        write_json(self.path, self.data)


# ---------------------------------------------------------------- subprocess

def require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise PipelineError(
            f"'{name}' was not found on PATH.",
            "Run /viral-clipper:clip-setup for install instructions "
            "(macOS: brew install ffmpeg | Ubuntu/Debian: sudo apt install ffmpeg | Windows: winget install ffmpeg).",
        )
    return path


def run(cmd: list[str], *, cwd: Path | None = None, desc: str = "command", capture: bool = True,
        input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(cmd, cwd=cwd, input=input_bytes,
                              stdout=subprocess.PIPE if capture else None,
                              stderr=subprocess.PIPE if capture else None)
    except FileNotFoundError as e:
        raise PipelineError(f"Could not run {cmd[0]}: {e}", "Run /viral-clipper:clip-setup.")
    if proc.returncode != 0:
        tail = ""
        if capture and proc.stderr:
            lines = proc.stderr.decode("utf-8", "replace").strip().splitlines()
            tail = "\n".join(lines[-15:])
        raise PipelineError(f"{desc} failed (exit {proc.returncode}).\n{tail}")
    return proc


def ffprobe(path: Path) -> dict:
    require_binary("ffprobe")
    proc = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
               desc=f"ffprobe {path.name}")
    data = json.loads(proc.stdout or b"{}")
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if v is None:
        raise PipelineError(f"{path} has no video stream.")
    fps = 30.0
    for key in ("avg_frame_rate", "r_frame_rate"):
        num, _, den = (v.get(key) or "0/1").partition("/")
        try:
            val = float(num) / float(den or 1)
            if 1 < val < 241:
                fps = val
                break
        except (ValueError, ZeroDivisionError):
            pass
    duration = float(data.get("format", {}).get("duration") or v.get("duration") or 0)
    rotation = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rotation = int(sd["rotation"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rotation) in (90, 270):
        w, h = h, w
    return {"width": w, "height": h, "fps": fps, "duration": duration, "has_audio": a is not None}


# ---------------------------------------------------------------- misc

def slugify(text: str, max_len: int = 60) -> str:
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE).strip()
    text = re.sub(r"[\s_-]+", "-", text)
    return (text[:max_len].strip("-") or "video")


def fmt_ts(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_ids(spec: str) -> list[int]:
    """'1,3,5-7' -> [1,3,5,6,7]"""
    ids: list[int] = []
    for part in re.split(r"[,\s]+", (spec or "").strip()):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            ids.extend(range(int(a), int(b) + 1))
        else:
            ids.append(int(part))
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out
