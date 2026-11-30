---
description: Turn a YouTube URL or local video into finished vertical clips (9:16, subtitles, SFX, captions) in ./output/<video-title>/
argument-hint: <url-or-path> [--count N] [--min 15] [--max 60] [--style bold|minimal|karaoke] [--no-sfx] [--auto]
allowed-tools: Bash, Read, Agent
---

# /clip: full viral-clipper pipeline

Arguments: `$ARGUMENTS`

The pipeline CLI is `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vc.sh"` (below: **VC**). Run every VC command from
the user's current working directory. Outputs go to `./output/`, and the cache and resume state go to
`./.viral-clipper/`.

## 0. Parse arguments

- The first argument that is not a flag is the **source**: a URL or a local file path. If it is missing, ask
  the user for one and stop.
- Pass these flags through to VC unchanged: `--count N`, `--min S`, `--max S`, `--style bold|minimal|karaoke`,
  `--no-sfx`, plus optional extras `--sfx off|low|medium|high`, `--reframe track|center|blur`, `--model <whisper-model>`.
- `--auto` means "no AI moment finding": skip to the **Auto mode** section.
- Quote the source in shell commands.

Before starting, if the source is a URL, remind the user in one line to clip only videos they own or have
permission to use.

## 1. Prepare (download, transcribe, signal analysis)

Run `VC prepare "<source>" <flags>` with the Bash tool. Use `run_in_background: true` when the source is a URL
or a file longer than about 10 minutes. Transcription can take a while on CPU. Wait for it to finish.
Otherwise use a 600000 ms timeout. If a foreground run times out, run the exact same command again. Every stage
is checkpointed, so it resumes.

If it fails, show the user the `✗ ERROR` and `Hint` lines. If the problem is a missing dependency, suggest
`/viral-clipper:clip-setup`. Then stop.

From the output, read `RUN_DIR=`, `CLIP_RULES=` and every `CHUNK <name> ... INPUT=<path> OUTPUT=<path>` line.

## 2. Find viral moments (moment-finder agents)

For **each pending CHUNK line**, launch the `viral-clipper:moment-finder` agent with the Agent tool. Launch them
in parallel, at most 6 per message, and wait for each batch before the next. Give each agent this prompt
(fill in the values):

```
INPUT: <INPUT path>
OUTPUT: <OUTPUT path>
Clip length: <min>-<max> seconds. Propose at most 4 candidates.
Read INPUT, score candidate clips per your instructions, and Write the JSON array to OUTPUT.
```

If the prepare output says that all chunks already have candidates, skip this step (it is a resumed run).
If an agent fails, retry it once. If it still fails, continue with the other chunks.

## 3. Select and rank

Run `VC select <flags>`. It merges the candidates, snaps each one to sentence and word boundaries, enforces
min/max, drops overlaps and ranks the rest. If it reports no candidates, fall back to `VC select --auto <flags>`
and tell the user.

## 4. Render

Run `VC render <flags>`. It renders the top `--count` moments (default from config: 5). Use
`run_in_background: true` if more than 3 clips will be rendered, and wait for it to finish. Each clip
is checkpointed, so re-running the command only renders the missing clips. If some clips fail, run the same
command once more. If they still fail, report the failure.

## 5. Report

Give the user:
- the output folder and the `index.html` review page (from `OUTPUT_DIR=` and `INDEX=`)
- a compact table: clip file, score, length, title, source timestamps
- one line on what was skipped, if anything: no SFX files in `./sfx`, fallback reframing, captions used instead of whisper
- a tip: `/viral-clipper:clip-find` lets them choose moments, and `config.yaml` tunes the look

## Auto mode (`--auto`)

Run `VC auto "<source>" <flags>` (in the background for long sources), then report as in step 5. The moments
are then chosen by a heuristic scorer (hook words plus loudness and laughter signals) instead of Claude.
