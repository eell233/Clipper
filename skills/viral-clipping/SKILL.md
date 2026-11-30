---
name: viral-clipping
description: Turn long videos (YouTube URLs or local files) into vertical short-form clips for TikTok, Instagram Reels and YouTube Shorts with the viral-clipper pipeline. Use when the user asks to make shorts, reels, TikToks or highlight clips from a video, or asks to tune clip subtitles, sound effects, reframing or moment selection.
---

# Viral clipping with viral-clipper

This plugin ships a resumable pipeline: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vc.sh" <subcommand>`.

| Want | Do |
|---|---|
| Finished clips in one go | follow `/viral-clipper:clip <source> [flags]` |
| Pick moments first | `/viral-clipper:clip-find <source>`, then `/viral-clipper:clip-render 1,3` |
| Install or check dependencies | `/viral-clipper:clip-setup` |
| No-AI quick run | `vc.sh auto <source>` (heuristic moment scoring) |
| Stage status of last run | `vc.sh status` |

When the user asks in plain language ("make 3 shorts from this video"), run the same steps as the `/viral-clipper:clip`
command: `prepare`, then one `viral-clipper:moment-finder` agent per chunk, then `select`, then `render`.

## Pipeline map

1. `prepare`: yt-dlp download (cached in `.viral-clipper/cache/<id>`), faster-whisper word timestamps
   (falls back to captions), librosa loudness and laughter, PySceneDetect cuts, speech rate. Then sentence chunks
   go to `.viral-clipper/runs/<id>/chunks/`.
2. moment-finder agents write `candidates/chunk_XX.json`.
3. `select`: snaps to sentence and word edges, enforces min/max, removes overlaps, ranks into `moments.json`.
4. `render`: face-tracked 9:16 crop (or blur/centre fallback), ASS karaoke-style subtitles, SFX ducked under
   the voice, loudness at -14 LUFS, H.264/AAC 30 fps. Writes `clip_XX.mp4/.json/.txt/.jpg` and `index.html`.

## Tuning cheatsheet (config.yaml)

- Clips too long or short: `clips.min_seconds` / `clips.max_seconds`, or `--min/--max`.
- Too many weak clips: raise `clips.min_score` (default 40).
- Subtitles: `subtitles.style` (bold|minimal|karaoke), `font`, `font_size`, `highlight_color`,
  `keyword_color`, `position_y` (0.68 = lower-middle third, clear of the platform UI), `words_per_line` (1-3).
- Camera too jumpy: raise `reframe.smoothing` (up to 0.98) or `reframe.deadzone`. Too laggy: lower them.
- Wrong person framed: set `reframe.mode: center` or `blur` for that video.
- Too many sound effects: `sfx.intensity: low`, or raise `sfx.min_gap_seconds`.
- Better transcripts: `transcribe.whisper_model: medium` or `large-v3` (slower). Set `transcribe.language`.

Re-render after changing the look: `vc.sh render --ids 1,2 --force` (no re-download or re-transcription).
Re-analyse after changing the clip rules: `vc.sh select` (agent candidates are reused).

Remind users to clip only content they own or have permission to use.
