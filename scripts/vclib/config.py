"""Config loading: built-in defaults <- config file <- CLI overrides."""
from __future__ import annotations

import copy
from pathlib import Path

from .common import PLUGIN_ROOT, PipelineError

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

DEFAULT_CONFIG_PATH = PLUGIN_ROOT / "config.default.yaml"


def _load_yaml(path: Path) -> dict:
    if yaml is None:
        raise PipelineError("PyYAML is not installed.", "Run /viral-clipper:clip-setup.")
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        raise PipelineError(f"Could not parse {path}: {e}", "Fix the YAML syntax or delete the file.")


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def find_user_config(cwd: Path) -> Path | None:
    for name in ("viral-clipper.yaml", "viral-clipper.yml"):
        if (cwd / name).is_file():
            return cwd / name
    for name in ("config.yaml", "config.yml"):
        p = cwd / name
        if p.is_file():
            try:
                data = _load_yaml(p)
            except PipelineError:
                continue
            if isinstance(data, dict) and data.get("viral_clipper"):
                return p
    return None


def load_config(config_path: str | None = None, cwd: Path | None = None) -> tuple[dict, Path | None]:
    cwd = cwd or Path.cwd()
    cfg = _load_yaml(DEFAULT_CONFIG_PATH)
    path = Path(config_path) if config_path else find_user_config(cwd)
    if path:
        if not path.is_file():
            raise PipelineError(f"Config file not found: {path}")
        cfg = deep_merge(cfg, _load_yaml(path))
    validate(cfg)
    return cfg, path


def validate(cfg: dict) -> None:
    c = cfg["clips"]
    if c["min_seconds"] <= 0 or c["max_seconds"] <= c["min_seconds"]:
        raise PipelineError(f"Invalid clip length range: min={c['min_seconds']} max={c['max_seconds']}",
                            "max must be greater than min, and both positive.")
    if cfg["subtitles"]["style"] not in ("bold", "minimal", "karaoke"):
        raise PipelineError(f"Unknown subtitle style '{cfg['subtitles']['style']}'", "Use bold, minimal or karaoke.")
    if str(cfg["sfx"]["intensity"]).lower() not in ("off", "low", "medium", "high", "false", "none"):
        raise PipelineError(f"Unknown sfx intensity '{cfg['sfx']['intensity']}'", "Use off, low, medium or high.")
    if cfg["reframe"]["mode"] not in ("track", "center", "blur"):
        raise PipelineError(f"Unknown reframe mode '{cfg['reframe']['mode']}'", "Use track, center or blur.")
    wpl = int(cfg["subtitles"]["words_per_line"])
    cfg["subtitles"]["words_per_line"] = min(3, max(1, wpl))


def apply_overrides(cfg: dict, args) -> dict:
    """Apply CLI flags (argparse Namespace) on top of config."""
    g = lambda n: getattr(args, n, None)  # noqa: E731
    if g("count") is not None:
        cfg["clips"]["count"] = int(g("count"))
    if g("min") is not None:
        cfg["clips"]["min_seconds"] = float(g("min"))
    if g("max") is not None:
        cfg["clips"]["max_seconds"] = float(g("max"))
    if g("style"):
        cfg["subtitles"]["style"] = g("style")
    if g("no_sfx"):
        cfg["sfx"]["intensity"] = "off"
    if g("sfx"):
        cfg["sfx"]["intensity"] = g("sfx")
    if g("model"):
        cfg["transcribe"]["whisper_model"] = g("model")
    if g("reframe"):
        cfg["reframe"]["mode"] = g("reframe")
    if g("output"):
        cfg["output"]["folder"] = g("output")
    validate(cfg)
    return cfg
