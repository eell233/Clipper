---
description: Find and rank the most clip-worthy moments in a video (timestamps, score, hook, reason) without rendering
argument-hint: <url-or-path> [--min 15] [--max 60] [--count N]
allowed-tools: Bash, Read, Agent
---

# /clip-find: find and rank moments only

Arguments: `$ARGUMENTS`

The pipeline CLI is `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vc.sh"` (below: **VC**). Run it from the user's current
working directory.

1. **Parse.** The first argument that is not a flag is the source (URL or file path). If it is missing, ask
   for it. Pass `--min`, `--max`, `--count` and `--model` through. If the source is a URL, remind the user in
   one line to clip only videos they own or have permission to use.

2. **Prepare.** Run `VC prepare "<source>" <flags>`. Run it in the background for URLs or long files and wait
   for it to finish. If it fails, show the `✗ ERROR` and `Hint` lines and stop. Collect the `CHUNK ... INPUT=...
   OUTPUT=...` lines and the `CLIP_RULES=` line.

3. **Moment-finder agents.** For each pending chunk, launch the `viral-clipper:moment-finder` agent (Agent tool,
   at most 6 in parallel per message) with this prompt:
   ```
   INPUT: <INPUT path>
   OUTPUT: <OUTPUT path>
   Clip length: <min>-<max> seconds. Propose at most 4 candidates.
   Read INPUT, score candidate clips per your instructions, and Write the JSON array to OUTPUT.
   ```
   Skip this step if every chunk already has candidates.

4. **Rank.** Run `VC select <flags>`. If there are no candidates, use `VC select --auto <flags>` and say so.

5. **Show the list.** Run `VC list` and present the moments as a markdown table:

   | ID | Score | Start | End | Length | Hook | Why |
   |----|-------|-------|-----|--------|------|-----|

   Keep hooks and reasons short (they can be truncated). Below the table, tell the user how to render, for example:
   `/viral-clipper:clip-render 1,3,5` (ranges work too: `1-4`). Rendering accepts `--style` and `--no-sfx`.

Do **not** render anything in this command.
