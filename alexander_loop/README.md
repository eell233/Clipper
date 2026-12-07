# Alexander the Great: 65-second looping block-animation short

| File | What it is |
|---|---|
| `alexander_loop.mp4` | Final video: 1080x1920, 30 fps, 65.0 s, H.264 + AAC. Built to loop seamlessly. |
| `narration.txt` | Voice-over script with a timestamp for each line (~150 words). |
| `captions.srt` | The on-screen captions as SRT subtitles. |
| `render.py` | The whole animation: scenes, map, captions, sound effects, encoding. |

## Re-render

Needs Python 3, Pillow, numpy and ffmpeg (with libx264). No network or paid APIs.

```bash
python3 render.py                         # full quality, about 1 min on 4 cores
python3 render.py --fast                  # quick draft (no anti-aliasing, fast encode)
python3 render.py --preview 0,21.3,45.8   # save PNG stills of those seconds to ./preview/
python3 render.py --voice my_vo.wav       # mix in your own narration, recorded to captions.srt timing
```

Every run rewrites `alexander_loop.mp4`, `captions.srt` and `narration.txt`, and prints
`first frame == last frame: True` to confirm the loop.

### Voice-over
The narration is read by **Kokoro-82M**, a free, open-source TTS model that runs locally (Apache-2.0). It uses the
`am_michael` voice at 1.1x speed, with an "epic trailer" effects chain (`voice_fx()`): about 1.4 semitones deeper
at the same timing, a warm low end, softened upper-mids and highs, gentle compression and a hall echo. There's one clip per sentence,
each starting at its caption's beat, and the captions are re-timed to the actual speech. The mix is normalised to
about -14 LUFS. To hear the voice without effects, use `VOICE_FX=none`.

To regenerate the voice after changing `NARRATION`:
```bash
pip install kokoro-onnx soundfile
mkdir -p models && cd models
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
cd .. && python3 render.py
```
You can choose another voice or speed with `KOKORO_VOICE=bm_george KOKORO_SPEED=1.1 python3 render.py`. Other
voices include `am_michael` (deeper, older), `am_puck` and `bm_fable`.

If the model isn't installed, `render.py` reuses the committed `voiceover.wav` and `voice_timing.json`, as long as the
narration text hasn't changed. Otherwise it falls back to piper, espeak-ng, pico2wave or macOS `say`. Use `--tts none`
to render with no voice, or `--voice file.wav` to use your own recording.

## Where to tweak
* **Colours**: the `PALETTE` block at the top (`MAC_BLUE`, `GOLD`, `PER_PURPLE`, `SEA`, ...).
* **Text and caption timing**: `NARRATION`. Each line holds the words to speak and `(start_seconds, "caption")`
  chunks. `*word*` makes a word gold.
* **Scene timing**: `SHOTS` (name, start, end, function). Each `scene_*` function takes local time `t`.
* **Map route**: `ROUTE_LEGS` (lon/lat waypoints). Map titles: `MAP_CHIPS`.
* **Sound effects**: `build_sfx()`.

## The hook
Frame 0 is a title card: Bucephalus under **"THIS HORSE BUILT AN EMPIRE"**. On frame 3, **"ALEXANDER THE GREAT"**
slams in with a low boom. A "RIDERS THROWN" counter ticks up as the king's riders get thrown one after another.
On "Then… a 12-year-old." the lights cut out and a spotlight lands on the kid. Next comes a 2 s flash-forward map
from Greece to India ("By 30, he'd rule from Greece to India."), and then the story starts. The code is in
`scene_hook()`, `HOOK_LINES` and the `teaser` shot.

## The loop
Frame 0 and the last frame are the same title frame: `draw_plain_horse()` plus the settled headline, with no caption. The last line, "And it all started with a horse—", runs into the first,
"—that nobody could ride." The audio is digital silence for the first and last 5 ms, with 20 ms fades,
so there's no click at the cut.
