# viral-clipper

A Claude Code plugin that turns a long video (a YouTube URL or a local file) into **ready-to-post vertical
clips** for TikTok, Instagram Reels and YouTube Shorts:

- finds the most clip-worthy moments with a Claude **moment-finder** agent (hook, emotion, standalone, payoff),
  helped by audio and video signals (loudness spikes, laughter-like bursts, scene cuts, speech rate)
- cuts on sentence boundaries using word-level timestamps (no mid-word cuts) and never overlaps clips
- reframes to **1080×1920** and follows the active speaker with a smoothed, jitter-free virtual camera
  (falls back to a blurred-background letterbox or a centre crop when nobody is on screen)
- burns in **animated subtitles**: 1–3 words at a time, the word being spoken highlighted, keywords in a
  second colour, placed in the lower-middle third clear of platform buttons
- adds **sound effects** from your own local library (whoosh on the hook, pop/ding on keywords, a hit on the
  punchline), ducked under the voice, plus an optional music bed
- exports H.264/AAC at 30 fps, loudness-normalised to about **-14 LUFS**, with a thumbnail, per-platform
  captions, hashtags, and an `index.html` page for reviewing everything

> ⚠️ **Only clip videos you own or have permission to use.** Downloading or re-uploading other people's
> content can violate copyright law and the platforms' terms of service. You are responsible for the
> content you process and publish.

---

## Installation

### 1. Add the plugin to Claude Code

**Option A: as a local marketplace (persistent).** This folder contains a `.claude-plugin/marketplace.json`,
so Claude Code can install it directly:

```
/plugin marketplace add /path/to/viral-clipper
/plugin install viral-clipper@viral-clipper-marketplace
```

From a shell, the equivalent is `claude plugin marketplace add /path/to/viral-clipper && claude plugin install viral-clipper@viral-clipper-marketplace`.
If you push this folder to GitHub, others can use `/plugin marketplace add <owner>/<repo>` in the same way.

**Option B: just for one session (to try it out or develop it):**

```bash
claude --plugin-dir /path/to/viral-clipper
```

After editing plugin files in a running session, run `/reload-plugins`.

### 2. Install the dependencies

Open Claude Code in the folder where you want your clips, then run:

```
/viral-clipper:clip-setup
```

This checks for `ffmpeg`, `yt-dlp` and the Python packages. Missing Python packages are installed into a
private virtualenv at `~/.viral-clipper/venv`, which `scripts/vc.sh` then uses automatically. It also creates
`config.yaml`, `sfx/` and `music/` in the current folder. If ffmpeg is missing, it prints the install command
for your OS:

| OS | ffmpeg |
|---|---|
| macOS | `brew install ffmpeg` |
| Ubuntu/Debian | `sudo apt install ffmpeg` |
| Windows | `winget install Gyan.FFmpeg` |

Requirements: Python 3.9+, and ffmpeg with libass, libx264, loudnorm and sidechaincompress (standard builds have them all).
The whisper model (`small`, about 500 MB) downloads from huggingface.co on first use.

To do it manually instead: `pip install -r scripts/requirements.txt` (plus `pip install mediapipe` if you want it).

### 3. Add sound effects (optional but recommended)

viral-clipper **never downloads sound effects**. Put your own royalty-free files into:

```
sfx/whoosh/  sfx/pop/  sfx/ding/  sfx/boom/  sfx/laugh/  sfx/record-scratch/  sfx/bass-drop/
```

`sfx/README.md` lists sources (Pixabay, Freesound CC0, Mixkit, YouTube Audio Library). For a background bed, drop
music you have the rights to into `music/`. Without any files, clips render without SFX and music.

---

## Usage

Commands are namespaced by the plugin name:

```text
/viral-clipper:clip https://www.youtube.com/watch?v=VIDEO_ID
/viral-clipper:clip ./podcast-ep12.mp4 --count 8 --min 20 --max 45
/viral-clipper:clip ./talk.mov --style karaoke --no-sfx
/viral-clipper:clip ./interview.mp4 --style minimal --reframe blur
/viral-clipper:clip ./stream.mp4 --auto          # heuristic scoring, no AI agents
```

Pick moments yourself:

```text
/viral-clipper:clip-find https://www.youtube.com/watch?v=VIDEO_ID
#  ID  Score  Start  End   Len  Hook                                   Why
#  1   88     12:04  12:41 37s  "Nobody tells you this about money..."  bold claim + payoff
#  2   81     33:10  33:52 42s  ...
/viral-clipper:clip-render 1,2,5
/viral-clipper:clip-render 3-4 --style karaoke
```

You can also ask in plain language ("make 3 shorts from ~/Videos/talk.mp4"). The bundled `viral-clipping`
skill tells Claude how to run the pipeline.

### Flags

| Flag | Meaning | Default |
|---|---|---|
| `--count N` | clips to render | 5 |
| `--min S` / `--max S` | clip length range in seconds | 15 / 60 |
| `--style bold\|minimal\|karaoke` | subtitle style | bold |
| `--no-sfx` | no sound effects (same as `--sfx off`) | |
| `--sfx off\|low\|medium\|high` | SFX intensity | medium |
| `--reframe track\|center\|blur` | 9:16 framing mode | track |
| `--model NAME` | whisper model (tiny … large-v3) | small |
| `--auto` | (`/clip` only) heuristic scoring without Claude agents | |

### Output

```
output/<video-title>/
  clip_01.mp4    1080x1920 H.264/AAC, 30 fps, about -14 LUFS
  clip_01.json   title, hook, score, reason, captions per platform, hashtags, source timestamps
  clip_01.txt    the same, ready to copy and paste
  clip_01.jpg    thumbnail
  ...
  index.html     preview page: every clip with its score, hook, reason and copyable captions
```

Clip numbers are moment ids, so `clip_03` is moment #3 from the ranked list. Clips from `/clip` are therefore
`clip_01`… in score order.

---

## How it works

```
prepare ─┬─ 1 DOWNLOAD     yt-dlp best mp4 ≤1080p + captions (cached in .viral-clipper/cache/<id>/)
         ├─ 2 TRANSCRIBE   faster-whisper, word timestamps (falls back to captions; YouTube auto-captions keep per-word timing)
         ├─ 3 SIGNALS      librosa loudness / spikes / laughter-like bursts, PySceneDetect cuts, speech rate (1 s windows)
         └─   CHUNK        sentences + signal tags, ~4 min chunks → chunks/chunk_XX.txt
agents ─── 4 MOMENTS      moment-finder agent per chunk → candidates/chunk_XX.json (scores 0-100)
select ───   RANK         snap to sentence + word edges, enforce min/max, drop overlaps → moments.json
render ─┬─ 5 REFRAME      face detection → active speaker (size + mouth motion, hysteresis) → deadzone +
        │                 smoothing + speed limit + zero-phase average, reset at scene cuts → ffmpeg sendcmd crop
        ├─ 6 SUBTITLES    ASS, 1-3 words, active-word highlight, keyword colour, optional emoji
        ├─ 7 SFX          whoosh@hook, pop/ding@keywords, hit@punchline, ≥3 s apart, sidechain-ducked; music bed
        └─ 8 EXPORT       single ffmpeg pass, loudnorm -14 LUFS (+ measured correction), thumbnail, metadata, index.html
```

**Resume:** every stage writes a checkpoint to `.viral-clipper/runs/<video-id>/state.json`. If anything fails
(network drop, Ctrl-C, a crash), re-run the same command and it continues from the last finished stage.
Finished clips are not re-rendered. Downloads are cached per video id, so a video is never fetched twice.
Useful commands:

```bash
bash scripts/vc.sh status                 # which stages of the last run are done
bash scripts/vc.sh list                   # ranked moments of the last run
bash scripts/vc.sh render --ids 2 --force # re-render one clip after changing the config
bash scripts/vc.sh prepare <src> --force transcribe   # redo transcription (and later stages)
```

---

## Tuning the results

All settings live in `config.yaml` (created by `/clip-setup`; see `config.default.yaml` for every key with comments).

**Which moments get picked**
- `clips.min_score`: raise it (for example 60) to keep only strong moments, lower it if too few clips come out.
- `clips.min_seconds` / `max_seconds`: 20–45 s is a good range for most platforms.
- `moments.chunk_seconds`: smaller chunks make the agents look closer, at the cost of more agent calls.
- Edit `agents/moment-finder.md` to change what "viral" means for your niche, for example "prefer educational
  explanations" or "prefer clips that end with a laugh".
- After changing clip rules, run `vc.sh select` to re-rank without re-running the agents.

**Subtitles**
- `subtitles.style`: `bold` (uppercase, pop animation), `minimal` (clean sentence case), `karaoke` (colour sweep).
- `font` / `font_preferences`: the first installed font wins. For the classic look install **Montserrat
  ExtraBold** or **Anton** (Google Fonts), or drop `.ttf` files into `./fonts/`.
- `highlight_color`, `keyword_color`, `primary_color`, `outline`, `font_size`, `words_per_line` (1–3).
- `position_y`: 0.68 sits in the lower-middle third. Move it up (0.6) if your platform's caption UI covers it.
- `emoji: true` adds emoji after some keywords. This needs a colour emoji font that libass can render.

**Camera**
- Jittery: raise `reframe.smoothing` (0.9) and `deadzone` (0.1). Laggy: lower them.
- Wrong person framed in a multi-person shot: `reframe.mode: center` or `blur` for that video.
- `reframe.no_face_fallback`: `blur` (letterbox over a blurred copy) or `center`.
- mediapipe 1.x needs a model file: download `blaze_face_short_range.tflite` and set `reframe.mediapipe_model`.
  OpenCV's bundled detectors are used otherwise.

**Sound**
- `sfx.intensity`: `low` gives only the whoosh and the punchline hit, `medium` adds up to 3 keyword pops,
  `high` adds 6 pops and laughs.
- `sfx.min_gap_seconds` (default 3) caps density. `sfx.volume_db` sets the overall SFX level.
- `music.volume_db` (-24 default) sets the bed level. It is ducked further whenever someone speaks.
- `export.loudness_lufs`: -14 is the common target for TikTok, Reels and Shorts.

**Speed and quality**
- `transcribe.whisper_model`: `tiny`/`base` are fast, `medium`/`large-v3` are more accurate. Use `device: cuda` on NVIDIA GPUs.
- `export.preset` (veryfast) and `export.crf` (20): use `medium` / 18 for higher quality at slower encodes.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ffmpeg not found` | install ffmpeg (see the table above), then run `/viral-clipper:clip-setup` |
| whisper model download fails | check your internet connection or proxy access to huggingface.co. With `transcribe.engine: auto`, existing captions are used instead. You can also place an `.srt`/`.vtt` named like the video next to it |
| YouTube download errors | `pip install -U yt-dlp` (inside `~/.viral-clipper/venv` if you used `--install`) |
| subtitles in a plain font | install a display font or put `.ttf` files in `./fonts/` |
| no sound effects | add files to `./sfx/<category>/`. The render log says when the folder is empty |
| camera on the wrong face | `--reframe center` or `--reframe blur` |

## Testing

```bash
bash tests/e2e_test.sh            # generates a sample video with ffmpeg (+ espeak-ng speech if installed) and
                                  # runs prepare → select --auto → render in all three styles, then checks the outputs
```

## Layout

```
.claude-plugin/plugin.json        manifest (+ marketplace.json for local install)
commands/                         /clip, /clip-find, /clip-render, /clip-setup
agents/moment-finder.md           the Claude subagent that scores moments
skills/viral-clipping/SKILL.md    lets Claude run the pipeline from plain-language requests
scripts/vc.sh, scripts/vc.py      pipeline CLI; scripts/vclib/ holds the stages
config.default.yaml               every setting, documented
templates/                        index.html template, sfx README
tests/                            sample generator + end-to-end test
```

## License

MIT. Third-party tools (ffmpeg, yt-dlp, faster-whisper, OpenCV, librosa, PySceneDetect) have their own licences.
Sound effects, music and fonts you add are subject to their own licences.
