---
description: Render selected moments (by ID) from the last /clip-find run into finished vertical clips
argument-hint: <ids e.g. 1,3,5-7> [--style bold|minimal|karaoke] [--no-sfx]
allowed-tools: Bash, Read
---

# /clip-render: render chosen moments

Arguments: `$ARGUMENTS`

The pipeline CLI is `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vc.sh"` (below: **VC**). Run it from the same working
directory as the earlier `/viral-clipper:clip-find`.

1. Split the arguments into **ids** (for example `1,3`, `2 4 6` or `1-3`, the non-flag parts joined with commas)
   and pass-through flags (`--style`, `--no-sfx`, `--sfx`, `--reframe`, `--force`).
2. If no ids were given, run `VC list`, show the table, ask which ids to render, and stop.
3. Run `VC render --ids <ids> <flags>`. Use `run_in_background: true` if more than 3 clips will be rendered,
   then wait for it to finish. Otherwise use a 600000 ms timeout. Finished clips are checkpointed, so
   re-running the same command continues where it stopped.
4. If it says there is no previous run, tell the user to run `/viral-clipper:clip-find <url-or-path>` first.
   If it reports unknown ids, show the valid range.
5. Report the output folder, the `index.html` path, and one line per clip (file, score, length, title).
   Clip files are named after the moment id: `clip_03.mp4` is moment 3.
