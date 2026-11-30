"""Stage 7: automatic sound-effect placement + audio mix graph (SFX/music ducked under the voice)."""
from __future__ import annotations

import random
from pathlib import Path

from .common import info

AUDIO_EXTS = (".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aac")
CATEGORIES = ["whoosh", "pop", "ding", "boom", "laugh", "record-scratch", "bass-drop"]
HIT_CATS = ["boom", "bass-drop", "record-scratch"]
POP_CATS = ["pop", "ding"]

INTENSITY = {
    #           gap floor, max keyword pops, gain offset dB, use laugh
    "low":    {"gap": 6.0, "pops": 0, "gain": -4.0, "laugh": False},
    "medium": {"gap": 3.0, "pops": 3, "gain": 0.0, "laugh": False},
    "high":   {"gap": 3.0, "pops": 6, "gain": 2.0, "laugh": True},
}


def library(folder: Path) -> dict[str, list[Path]]:
    lib = {}
    for cat in CATEGORIES:
        d = folder / cat
        if d.is_dir():
            files = sorted(f for f in d.iterdir() if f.suffix.lower() in AUDIO_EXTS and f.stat().st_size > 0)
            if files:
                lib[cat] = files
    return lib


def music_tracks(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(f for f in folder.rglob("*") if f.suffix.lower() in AUDIO_EXTS and f.stat().st_size > 0)


def plan(moment: dict, kw_times: list[float], laugh_times: list[float], cfg: dict, seed: int) -> list[dict]:
    """Return [{t, file, gain_db, category}] for this clip (times relative to clip start)."""
    level = str(cfg["sfx"]["intensity"]).lower()
    if level not in INTENSITY:
        return []
    lib = library(Path(cfg["sfx"]["folder"]))
    if not lib:
        return []
    p = INTENSITY[level]
    gap = max(p["gap"], float(cfg["sfx"].get("min_gap_seconds", 3.0)))
    dur = moment["end"] - moment["start"]
    rng = random.Random(seed)
    base = float(cfg["sfx"].get("volume_db", -10)) + p["gain"]
    wanted: list[tuple[int, float, list[str], float]] = []  # (priority, t, categories, gain)
    wanted.append((0, 0.0, ["whoosh"], base))
    punch = moment.get("punchline_time", moment["end"]) - moment["start"]
    if 3.0 <= punch <= dur - 0.3:
        wanted.append((1, punch, HIT_CATS, base + 1))
    if p["laugh"]:
        for t in laugh_times:
            wanted.append((2, t, ["laugh"], base - 4))
    for t in kw_times[: p["pops"] * 3]:
        wanted.append((3, t, POP_CATS, base - 2))

    chosen: list[dict] = []
    pops = 0
    for prio, t, cats, gain in sorted(wanted, key=lambda x: (x[0], x[1])):
        if t < 0 or t > dur - 0.2:
            continue
        if any(abs(t - c["t"]) < gap for c in chosen):
            continue
        avail = [c for c in cats if c in lib]
        if not avail:
            continue
        if prio == 3:
            if pops >= p["pops"]:
                continue
            pops += 1
        cat = rng.choice(avail)
        chosen.append({"t": round(t, 3), "file": str(rng.choice(lib[cat]).resolve()), "gain_db": round(gain, 1),
                       "category": cat})
    chosen.sort(key=lambda c: c["t"])
    return chosen


def build_audio_graph(events: list[dict], music: Path | None, dur: float, cfg: dict, first_input: int) -> tuple[list[str], str]:
    """Return (extra ffmpeg input args, filtergraph producing [aout]); voice is input 0."""
    args: list[str] = []
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    duck = bool(cfg["sfx"].get("duck", True))
    idx = first_input
    sfx_labels = []
    parts = []
    for k, ev in enumerate(events):
        args += ["-i", ev["file"]]
        ms = int(ev["t"] * 1000)
        parts.append(f"[{idx}:a]{fmt},volume={ev['gain_db']}dB,adelay={ms}:all=1[s{k}]")
        sfx_labels.append(f"[s{k}]")
        idx += 1
    mus_label = None
    if music is not None:
        args += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", str(music)]
        fade_st = max(0.0, dur - 1.5)
        parts.append(f"[{idx}:a]{fmt},volume={float(cfg['music'].get('volume_db', -24))}dB,"
                     f"afade=t=in:d=0.8,afade=t=out:st={fade_st:.2f}:d=1.5[mus]")
        mus_label = "[mus]"
        idx += 1

    need_sc = duck and (sfx_labels or mus_label)
    n_split = 1 + (1 if duck and sfx_labels else 0) + (1 if duck and mus_label else 0)
    voice_chain = f"[0:a]{fmt},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS"
    if n_split > 1:
        outs = "[voice]" + ("[scs]" if duck and sfx_labels else "") + ("[scm]" if duck and mus_label else "")
        parts.insert(0, f"{voice_chain},asplit={n_split}{outs}")
    else:
        parts.insert(0, f"{voice_chain}[voice]")

    mix_inputs = ["[voice]"]
    if sfx_labels:
        if len(sfx_labels) > 1:
            parts.append(f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:normalize=0:duration=longest[sfxmix]")
        else:
            parts.append(f"{sfx_labels[0]}anull[sfxmix]")
        if need_sc:
            parts.append("[sfxmix][scs]sidechaincompress=threshold=0.04:ratio=5:attack=5:release=220:makeup=1[sfxd]")
            mix_inputs.append("[sfxd]")
        else:
            mix_inputs.append("[sfxmix]")
    if mus_label:
        if duck:
            parts.append("[mus][scm]sidechaincompress=threshold=0.02:ratio=9:attack=20:release=400:makeup=1[musd]")
            mix_inputs.append("[musd]")
        else:
            mix_inputs.append("[mus]")
    lufs = float(cfg["export"].get("loudness_lufs", -14))
    if len(mix_inputs) > 1:
        parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0:duration=first:dropout_transition=0[mix]")
        src = "[mix]"
    else:
        src = "[voice]"
    parts.append(f"{src}loudnorm=I={lufs}:TP=-1.5:LRA=11,aresample=48000[aout]")
    if events:
        info("sfx: " + ", ".join(f"{e['category']}@{e['t']:.1f}s" for e in events))
    return args, ";".join(parts)
