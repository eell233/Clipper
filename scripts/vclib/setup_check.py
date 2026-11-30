"""Dependency check / install + project scaffolding for /clip-setup."""
from __future__ import annotations

import importlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .common import PLUGIN_ROOT, log
from .sfx import CATEGORIES

VENV_DIR = Path(os.environ.get("VIRAL_CLIPPER_VENV", Path.home() / ".viral-clipper" / "venv"))

PY_PACKAGES = [
    # (import name, pip name, required, purpose)
    ("yaml", "PyYAML", True, "config file"),
    ("numpy", "numpy", True, "signal math"),
    ("yt_dlp", "yt-dlp", True, "YouTube download"),
    ("faster_whisper", "faster-whisper", True, "transcription"),
    ("librosa", "librosa", True, "audio energy / laughter signals"),
    ("soundfile", "soundfile", True, "audio loading"),
    ("scenedetect", "scenedetect", True, "scene cuts"),
    ("cv2", "opencv-python-headless", True, "face tracking"),
    ("mediapipe", "mediapipe", False, "optional alternative face detector"),
]


def _ffmpeg_report() -> list[tuple[str, bool, str]]:
    rows = []
    ff = shutil.which("ffmpeg")
    rows.append(("ffmpeg", bool(ff), ff or "missing"))
    rows.append(("ffprobe", bool(shutil.which("ffprobe")), shutil.which("ffprobe") or "missing"))
    if ff:
        try:
            filters = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=30).stdout
            enc = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=30).stdout
            for name, needle, src in (("ffmpeg: libass (ass filter)", " ass ", filters),
                                      ("ffmpeg: loudnorm", " loudnorm ", filters),
                                      ("ffmpeg: sidechaincompress", " sidechaincompress ", filters),
                                      ("ffmpeg: sendcmd", " sendcmd ", filters),
                                      ("ffmpeg: libx264", "libx264", enc),
                                      ("ffmpeg: aac", " aac ", enc)):
                ok = needle in src
                rows.append((name, ok, "ok" if ok else "missing - install a full ffmpeg build"))
        except Exception as e:
            rows.append(("ffmpeg capabilities", False, str(e)))
    return rows


def _install_hint() -> str:
    sysname = platform.system()
    if sysname == "Darwin":
        return "brew install ffmpeg"
    if sysname == "Windows":
        return "winget install Gyan.FFmpeg   (or: choco install ffmpeg-full)"
    return "sudo apt install ffmpeg   (Fedora: sudo dnf install ffmpeg | Arch: sudo pacman -S ffmpeg)"


def check() -> dict:
    log("viral-clipper dependency check")
    log(f"  python: {sys.executable} ({platform.python_version()})")
    missing_req, missing_opt, bin_missing = [], [], []
    log("\n  System tools")
    for name, ok, detail in _ffmpeg_report():
        log(f"   {'✓' if ok else '✗'} {name:32s} {detail}")
        if not ok:
            bin_missing.append(name)
    log("\n  Python packages")
    for mod, pipname, req, purpose in PY_PACKAGES:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, "__version__", "")
            log(f"   ✓ {pipname:32s} {ver}  ({purpose})")
        except Exception:
            log(f"   {'✗' if req else '-'} {pipname:32s} {'MISSING' if req else 'not installed (optional)'}  ({purpose})")
            (missing_req if req else missing_opt).append(pipname)
    log("\n  Fonts")
    fc = shutil.which("fc-list")
    if fc:
        from .subtitles import resolve_font
        from .config import load_config
        try:
            cfg, _ = load_config()
            font, _ = resolve_font(cfg)
            log(f"   ✓ subtitle font: {font}")
            if font in ("DejaVu Sans", "Liberation Sans", "Sans"):
                log("     tip: install a heavy display font (e.g. Montserrat ExtraBold or Anton from Google Fonts)")
                log("          or drop .ttf files into ./fonts/ for punchier subtitles")
        except Exception as e:
            log(f"   - could not resolve font: {e}")
    else:
        log("   - fc-list not found; libass will use its default font")

    log("")
    if bin_missing:
        log(f"  ✗ ffmpeg is missing or incomplete. Install it with:\n      {_install_hint()}")
    if missing_req:
        log("  ✗ Missing Python packages. Install them with:")
        log(f"      bash {PLUGIN_ROOT}/scripts/vc.sh setup --install")
        log(f"    (creates a private virtualenv at {VENV_DIR}), or into your own environment:")
        log(f"      {sys.executable} -m pip install -r {PLUGIN_ROOT}/scripts/requirements.txt")
    if not bin_missing and not missing_req:
        log("  ✓ All required dependencies are installed.")
    return {"ok": not bin_missing and not missing_req, "missing_python": missing_req, "missing_bin": bin_missing,
            "missing_optional": missing_opt}


def install(with_optional: bool = False) -> int:
    req = PLUGIN_ROOT / "scripts" / "requirements.txt"
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    if in_venv:
        py = sys.executable
        log(f"Installing into the active virtualenv: {sys.prefix}")
    else:
        py = str(VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
        if not Path(py).exists():
            log(f"Creating virtualenv at {VENV_DIR} ...")
            VENV_DIR.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)])
            if r.returncode != 0:
                log("✗ Could not create a virtualenv (on Debian/Ubuntu: sudo apt install python3-venv).")
                return r.returncode
        subprocess.run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"])
    log("Installing Python packages (this can take a few minutes) ...")
    r = subprocess.run([py, "-m", "pip", "install", "-r", str(req)])
    if r.returncode != 0:
        log("✗ pip install failed - see the output above.")
        return r.returncode
    if with_optional:
        subprocess.run([py, "-m", "pip", "install", "mediapipe"])
    log("✓ Python packages installed. scripts/vc.sh will use this interpreter automatically.")
    return 0


def init_project(cwd: Path) -> None:
    src = PLUGIN_ROOT / "config.default.yaml"
    target = cwd / "config.yaml"
    if target.exists():
        import yaml
        try:
            data = yaml.safe_load(target.read_text()) or {}
        except Exception:
            data = {}
        if isinstance(data, dict) and data.get("viral_clipper"):
            log(f"  ✓ config exists: {target}")
            target = None
        else:
            target = cwd / "viral-clipper.yaml"
    if target is not None:
        if target.exists():
            log(f"  ✓ config exists: {target}")
        else:
            shutil.copy(src, target)
            log(f"  ✓ created {target}")
    sfx_dir = cwd / "sfx"
    for cat in CATEGORIES:
        (sfx_dir / cat).mkdir(parents=True, exist_ok=True)
    readme = sfx_dir / "README.md"
    if not readme.exists():
        shutil.copy(PLUGIN_ROOT / "templates" / "sfx-README.md", readme)
    log(f"  ✓ sfx folders ready: {sfx_dir}/{{{','.join(CATEGORIES)}}}")
    music = cwd / "music"
    music.mkdir(exist_ok=True)
    mreadme = music / "README.md"
    if not mreadme.exists():
        mreadme.write_text("# Background music (optional)\n\nDrop royalty-free music tracks (.mp3/.wav/.m4a/.ogg) here.\n"
                           "viral-clipper picks one per clip, plays it quietly (music.volume_db) and ducks it under the voice.\n"
                           "Only use music you have the rights to use. Leave this folder empty to disable music.\n")
    log(f"  ✓ music folder ready: {music}")
    counts = {c: len([f for f in (sfx_dir / c).iterdir() if f.suffix.lower() in ('.wav', '.mp3', '.ogg', '.m4a', '.flac')])
              for c in CATEGORIES}
    if not any(counts.values()):
        log("  ! ./sfx is empty - add royalty-free sound effects (see sfx/README.md) or clips render without SFX")
    else:
        log("  ✓ sfx files: " + ", ".join(f"{c}={n}" for c, n in counts.items()))
