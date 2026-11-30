#!/usr/bin/env python3
"""viral-clipper pipeline CLI.

  vc.py setup [--install]           check / install dependencies
  vc.py init                        create config.yaml, sfx/ and music/ in the current folder
  vc.py prepare <url-or-path>       stages 1-3: download, transcribe, signals, chunk transcript
  vc.py select [--auto]             stage 4: merge moment-finder candidates (or heuristic) -> moments.json
  vc.py list                        show ranked moments of the last run
  vc.py render [--ids 1,3|--top N]  stages 5-8: reframe, subtitles, sfx, export + index.html
  vc.py auto <url-or-path>          the whole pipeline without Claude (heuristic moment scoring)
  vc.py status                      show stage status of the last run

Every stage checkpoints into .viral-clipper/runs/<video-id>/ so re-running resumes where it stopped.
"""
from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vclib.common import (STAGES, PipelineError, RunState, fmt_ts, info, log, parse_ids, read_json,  # noqa: E402
                          set_log_file, slugify, stage_banner, stage_done, stage_skip, warn, write_json)
from vclib.config import apply_overrides, load_config  # noqa: E402

CLIP_OPTS = ("count", "min", "max", "style", "no_sfx", "sfx", "reframe", "model", "output")


# ---------------------------------------------------------------- run helpers

def work_root(cfg: dict) -> Path:
    return Path(cfg["output"]["work_dir"]).resolve()


def last_run_file(cfg: dict) -> Path:
    return work_root(cfg) / "last_run.json"


def resolve_run(cfg: dict, run: str | None) -> Path:
    if run:
        p = Path(run)
        if not p.is_dir():
            p = work_root(cfg) / "runs" / run
        if not p.is_dir():
            raise PipelineError(f"Run not found: {run}")
        return p.resolve()
    last = read_json(last_run_file(cfg))
    if not last or not Path(last["run_dir"]).is_dir():
        raise PipelineError("No previous run found in this folder.",
                            "Run /viral-clipper:clip-find <url-or-path> (or /viral-clipper:clip) first.")
    return Path(last["run_dir"])


def effective_config(args, state: RunState | None = None) -> dict:
    cfg, _ = load_config(getattr(args, "config", None))
    # options remembered from the prepare/clip call, then explicit flags on this call
    if state is not None:
        saved = argparse.Namespace(**(state.get("clip_opts") or {}))
        cfg = apply_overrides(cfg, saved)
    return apply_overrides(cfg, args)


def remember_opts(state: RunState, args) -> None:
    opts = dict(state.get("clip_opts") or {})
    for k in CLIP_OPTS:
        v = getattr(args, k, None)
        if v not in (None, False):
            opts[k] = v
    state.set("clip_opts", opts)


# ---------------------------------------------------------------- commands

def cmd_setup(args) -> int:
    from vclib import setup_check
    if args.install:
        rc = setup_check.install(with_optional=args.optional)
        if rc:
            return rc
        log("\nRe-run without --install (through scripts/vc.sh) to verify.")
        return 0
    res = setup_check.check()
    return 0 if res["ok"] else 2


def cmd_init(args) -> int:
    from vclib import setup_check
    log(f"Initialising viral-clipper in {Path.cwd()}")
    setup_check.init_project(Path.cwd())
    return 0


def cmd_prepare(args) -> int:
    from vclib import chunker, download, signals, transcribe

    cfg, cfg_path = load_config(args.config)
    cfg = apply_overrides(cfg, args)
    root = work_root(cfg)
    t_all = time.time()
    log(f"viral-clipper · source: {args.source}" + (f" · config: {cfg_path}" if cfg_path else " · config: defaults"))

    # 1. DOWNLOAD
    t0 = stage_banner("download")
    ident = download.identify(args.source)
    run_dir = root / "runs" / ident["id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    set_log_file(run_dir / "progress.log")
    state = RunState(run_dir)
    state.set("ident", ident)
    remember_opts(state, args)
    write_json(last_run_file(cfg), {"run_dir": str(run_dir), "id": ident["id"], "title": ident["title"]})
    if args.force:
        state.reset(args.force if args.force in STAGES else "download")
    manifest = download.fetch(ident, root / "cache", cfg)
    state.set("video", manifest["video"])
    state.set("probe", manifest["probe"])
    state.mark("download")
    stage_done(t0, f"'{ident['title']}'")

    # 2. TRANSCRIBE
    t0 = stage_banner("transcribe")
    tpath = run_dir / "transcript.json"
    wav = download.extract_audio(Path(manifest["video"]), run_dir / "audio.wav")
    if state.done("transcribe") and tpath.is_file():
        stage_skip(f"transcript ({read_json(tpath)['engine']})")
    else:
        state.reset("transcribe")
        tr = transcribe.transcribe(wav, manifest.get("captions", []), cfg)
        if not tr["words"]:
            raise PipelineError("The transcript is empty - no speech detected.",
                                "viral-clipper needs spoken content to find moments.")
        write_json(tpath, tr)
        state.mark("transcribe", engine=tr["engine"], words=len(tr["words"]))
        stage_done(t0, f"{len(tr['words'])} words via {tr['engine']}")
    transcript = read_json(tpath)

    # 3. SIGNALS
    t0 = stage_banner("signals")
    spath = run_dir / "signals.json"
    if state.done("signals") and spath.is_file():
        stage_skip("signals")
    else:
        state.reset("signals")
        sig = signals.analyze(Path(manifest["video"]), wav, transcript, cfg)
        write_json(spath, sig)
        state.mark("signals")
        stage_done(t0)
    sig = read_json(spath)

    # 3b. CHUNK
    t0 = stage_banner("chunk")
    sents = chunker.build_sentences(transcript["words"])
    chunker.tag_sentences(sents, sig)
    write_json(run_dir / "sentences.json", sents)
    chunks = chunker.write_chunks(sents, run_dir, cfg, ident["title"])
    (run_dir / "candidates").mkdir(exist_ok=True)
    state.mark("chunk", chunks=len(chunks))
    stage_done(t0, f"{len(sents)} sentences in {len(chunks)} chunk(s)")

    pending = [c for c in chunks if not Path(c["output"]).is_file()]
    log("\n=== PREPARE COMPLETE ({:.0f}s) ===".format(time.time() - t_all))
    log(f"RUN_DIR={run_dir}")
    log(f"TITLE={ident['title']}")
    c = cfg["clips"]
    log(f"CLIP_RULES=min {c['min_seconds']:.0f}s, max {c['max_seconds']:.0f}s, count {c['count']}")
    log(f"CHUNKS_TOTAL={len(chunks)} CHUNKS_PENDING={len(pending)}")
    for ch in pending:
        log(f"CHUNK {ch['name']} {fmt_ts(ch['start'])}-{fmt_ts(ch['end'])} INPUT={ch['file']} OUTPUT={ch['output']}")
    if not pending:
        log("All chunks already have moment-finder candidates (resuming) - go straight to 'select'.")
    return 0


def cmd_select(args) -> int:
    from vclib import moments
    cfg0, _ = load_config(args.config)
    run_dir = resolve_run(cfg0, args.run)
    set_log_file(run_dir / "progress.log")
    state = RunState(run_dir)
    cfg = effective_config(args, state)  # options from the original prepare call + flags given now
    t0 = stage_banner("moments", "heuristic scorer" if args.auto else "merging moment-finder results")
    data = moments.select(run_dir, cfg, auto=args.auto)
    state.mark("moments", n=len(data["moments"]), auto=args.auto)
    stage_done(t0)
    print_list(data["moments"], limit=args.limit or max(cfg["clips"]["count"] * 3, 10))
    return 0


def print_list(ms: list[dict], limit: int = 15) -> None:
    log("")
    log(f"{'ID':>3}  {'SCORE':>5}  {'START':>8}  {'END':>8}  {'LEN':>4}  HOOK / REASON")
    for m in ms[:limit]:
        log(f"{m['id']:>3}  {m['score']:>5.0f}  {fmt_ts(m['start']):>8}  {fmt_ts(m['end']):>8}  {m['duration']:>3.0f}s  "
            f"\"{m['hook_line'][:90]}\"")
        if m.get("reason"):
            log(f"{'':>36}  ↳ {m['reason'][:110]}")
    if len(ms) > limit:
        log(f"  ... {len(ms) - limit} more (use --limit)")


def cmd_list(args) -> int:
    cfg, _ = load_config(args.config)
    run_dir = resolve_run(cfg, args.run)
    data = read_json(run_dir / "moments.json")
    if not data:
        raise PipelineError("This run has no ranked moments yet.", "Run the find step first.")
    ident = RunState(run_dir).get("ident", {})
    log(f"Moments for '{ident.get('title')}'  (run: {run_dir.name})")
    print_list(data["moments"], limit=args.limit or 50)
    return 0


def cmd_render(args) -> int:
    from vclib import export
    cfg0, _ = load_config(args.config)
    run_dir = resolve_run(cfg0, args.run)
    set_log_file(run_dir / "progress.log")
    state = RunState(run_dir)
    cfg = effective_config(args, state)  # options from the original prepare call + flags given now
    data = read_json(run_dir / "moments.json")
    if not data:
        raise PipelineError("No ranked moments for this run.", "Run the find/select step first.")
    ms = {m["id"]: m for m in data["moments"]}
    if args.ids:
        ids = parse_ids(args.ids)
        bad = [i for i in ids if i not in ms]
        if bad:
            raise PipelineError(f"Unknown moment id(s): {bad}. Valid ids: 1-{max(ms)}",
                                "Run /viral-clipper:clip-find again to see the list.")
    else:
        ids = sorted(ms)[: int(args.top or cfg["clips"]["count"])]
    ident = state.get("ident")
    transcript = read_json(run_dir / "transcript.json")
    sig = read_json(run_dir / "signals.json")
    ctx = {"video": state.get("video"), "probe": state.get("probe"), "words": transcript["words"],
           "scene_cuts": sig.get("scene_cuts", []), "windows": sig["windows"], "ident": ident, "run_dir": run_dir}
    out_dir = Path(cfg["output"]["folder"]).resolve() / slugify(ident["title"])
    out_dir.mkdir(parents=True, exist_ok=True)
    t_stage = stage_banner("render", f"{len(ids)} clip(s) -> {out_dir}")
    done, failed = [], []
    for n, i in enumerate(ids, 1):
        m = dict(ms[i])
        base = out_dir / f"clip_{i:02d}"
        prev = read_json(base.with_suffix(".json"))
        if (not args.force and base.with_suffix(".mp4").is_file() and prev
                and abs(prev["source"]["start"] - m["start"]) < 0.01 and abs(prev["source"]["end"] - m["end"]) < 0.01
                and prev.get("render_opts") == _render_sig(cfg)):
            stage_skip(f"clip {n}/{len(ids)} {base.name}.mp4")
            done.append(base)
            continue
        log(f"   ▶ clip {n}/{len(ids)}: {base.name}  [{fmt_ts(m['start'])}-{fmt_ts(m['end'])}] score {m['score']:.0f} - "
            f"\"{m['suggested_title'][:60]}\"")
        t0 = time.time()
        try:
            meta = export.render_clip(m, ctx, cfg, base)
            export.verify_clip(base.with_suffix(".mp4"), cfg)
            meta["render_opts"] = _render_sig(cfg)
            write_json(base.with_suffix(".json"), meta)
            done.append(base)
            info(f"✓ {base.name}.mp4 ({time.time() - t0:.1f}s)")
        except PipelineError as e:
            failed.append((base.name, str(e)))
            warn(f"✗ {base.name} failed: {str(e).splitlines()[0]}")
            if args.verbose:
                log(str(e))
    idx = export.write_index(out_dir, ident["title"])
    renders = state.get("renders") or {}
    renders.update({b.name: str(b.with_suffix(".mp4")) for b in done})
    state.set("renders", renders)
    state.set("output_dir", str(out_dir))
    if failed:
        log(f"\n✗ {len(failed)} clip(s) failed: " + "; ".join(f"{n}: {e.splitlines()[0]}" for n, e in failed))
        log("  Re-run the same command to retry only the failed clips (finished clips are kept).")
    if done:
        state.mark("render", clips=len(done))
        stage_done(t_stage, f"{len(done)} clip(s) ready")
    log(f"\nOUTPUT_DIR={out_dir}")
    log(f"INDEX={idx}")
    for b in done:
        meta = read_json(b.with_suffix(".json"))
        log(f"  {b.name}.mp4  score {meta['score']:.0f}  {meta['duration']:.0f}s  \"{meta['title'][:70]}\"")
    return 1 if failed and not done else (3 if failed else 0)


def _render_sig(cfg: dict) -> dict:
    return {"style": cfg["subtitles"]["style"], "sfx": str(cfg["sfx"]["intensity"]), "reframe": cfg["reframe"]["mode"],
            "w": cfg["export"]["width"], "h": cfg["export"]["height"]}


def cmd_auto(args) -> int:
    rc = cmd_prepare(args)
    if rc:
        return rc
    args.run = None
    args.auto = True
    args.limit = None
    rc = cmd_select(args)
    if rc:
        return rc
    args.ids = None
    args.top = None
    return cmd_render(args)


def cmd_status(args) -> int:
    cfg, _ = load_config(args.config)
    run_dir = resolve_run(cfg, args.run)
    st = RunState(run_dir)
    log(f"run: {run_dir}\ntitle: {st.get('ident', {}).get('title')}")
    for s in STAGES:
        d = st.data["stages"].get(s)
        log(f"  {'✓' if d else '·'} {s:10s} {d.get('at', '') if d else ''}")
    chunks = read_json(run_dir / "chunks.json", []) or []
    have = sum(1 for c in chunks if Path(c["output"]).is_file())
    log(f"  moment-finder candidates: {have}/{len(chunks)} chunks")
    return 0


# ---------------------------------------------------------------- argparse

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vc.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--verbose", action="store_true", help="print tracebacks")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, clip=True):
        sp.add_argument("--config", help="path to config.yaml")
        sp.add_argument("--run", help="run directory or id (default: last run)")
        sp.add_argument("--verbose", action="store_true")
        if clip:
            sp.add_argument("--count", type=int)
            sp.add_argument("--min", type=float)
            sp.add_argument("--max", type=float)
            sp.add_argument("--style", choices=["bold", "minimal", "karaoke"])
            sp.add_argument("--no-sfx", dest="no_sfx", action="store_true")
            sp.add_argument("--sfx", choices=["off", "low", "medium", "high"])
            sp.add_argument("--reframe", choices=["track", "center", "blur"])
            sp.add_argument("--model", help="whisper model")
            sp.add_argument("--output", help="output folder")

    sp = sub.add_parser("setup")
    sp.add_argument("--install", action="store_true")
    sp.add_argument("--optional", action="store_true", help="also install mediapipe")
    sp.set_defaults(fn=cmd_setup)
    sub.add_parser("init").set_defaults(fn=cmd_init)

    for name, fn in (("prepare", cmd_prepare), ("auto", cmd_auto)):
        sp = sub.add_parser(name)
        sp.add_argument("source")
        common(sp)
        sp.add_argument("--force", nargs="?", const="download", help="redo from this stage (default: everything)")
        sp.set_defaults(fn=fn)
        if name == "auto":
            sp.set_defaults(ids=None, top=None)

    sp = sub.add_parser("select")
    common(sp)
    sp.add_argument("--auto", action="store_true", help="heuristic scoring instead of moment-finder output")
    sp.add_argument("--limit", type=int)
    sp.set_defaults(fn=cmd_select)

    sp = sub.add_parser("list")
    common(sp, clip=False)
    sp.add_argument("--limit", type=int)
    sp.set_defaults(fn=cmd_list)

    sp = sub.add_parser("render")
    common(sp)
    sp.add_argument("--ids", help="moment ids, e.g. 1,3,5-7")
    sp.add_argument("--top", type=int, help="render the N best moments")
    sp.add_argument("--force", action="store_true", help="re-render even if the clip exists")
    sp.set_defaults(fn=cmd_render)

    sp = sub.add_parser("status")
    common(sp, clip=False)
    sp.set_defaults(fn=cmd_status)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "auto":
        args.force = getattr(args, "force", None)
    try:
        return args.fn(args)
    except PipelineError as e:
        log(f"\n✗ ERROR: {e}", err=True)
        if e.hint:
            log(f"  Hint: {e.hint}", err=True)
        log("  Finished stages are cached - re-running the same command resumes from the failed stage.", err=True)
        return 1
    except KeyboardInterrupt:
        log("\n✗ Interrupted. Re-run the same command to resume.", err=True)
        return 130
    except Exception as e:  # unexpected bug: show a traceback so it can be reported
        log(f"\n✗ Unexpected error: {type(e).__name__}: {e}", err=True)
        traceback.print_exc()
        log("  Finished stages are cached - re-running resumes. Please report this with the traceback above.", err=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
