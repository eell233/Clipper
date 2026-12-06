# Alexander the Great: 63-second looping block-animation short

| File | What it is |
|---|---|
| `alexander_loop.mp4` | Final video: 1080x1920, 30 fps, 63.0 s, H.264 + AAC. Built to loop seamlessly. |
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
`am_fenrir` voice (a younger, livelier male) at 1.2x speed. There's one clip per sentence, each starting at its caption's beat, and the
captions are re-timed to match the actual speech. The last sentence is placed so "...with a horse—" ends 0.15 s
before the cut, and "—that nobody could ride." starts 0.17 s after it. The mix is normalised to about -14 LUFS.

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
The opening 5 s make the payoff obvious right away. On frame 3 a headline slams in: "THIS HORSE BUILT AN EMPIRE".
The narration sets up the turn ("…Except a 12-year-old… who'd rule an empire by age 30."), and a 2 s flash-forward
map races the whole route from Greece to India while Persia flips to Macedonian blue. Then the story goes back to
the shadow trick. The headline is in `scene_horse(hook=True)`, and the flash-forward is the `teaser` shot.

## The loop
Frame 0 and the last frame are both drawn by `draw_plain_horse()` (Bucephalus on a plain background), with no
caption in either. The last line, "And it all started with a horse—", runs into the first,
"—that nobody could ride." The audio is digital silence for the first and last 5 ms, with 20 ms fades,
so there's no click at the cut.
