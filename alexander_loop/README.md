# Alexander the Great: 60-second looping block-animation short

| File | What it is |
|---|---|
| `alexander_loop.mp4` | Final video: 1080x1920, 30 fps, 60.0 s, H.264 + AAC. Built to loop seamlessly. |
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
If a local TTS engine is installed (`piper` with `PIPER_MODEL=/path/voice.onnx`, `espeak-ng`, `espeak`,
`pico2wave`, or macOS `say`), it is used automatically. Each narration line is placed at its caption start
and sped up if it runs over its slot. With no engine installed, the video has captions plus subtle
generated sound effects only (no music).

## Where to tweak
* **Colours**: the `PALETTE` block at the top (`MAC_BLUE`, `GOLD`, `PER_PURPLE`, `SEA`, ...).
* **Text and caption timing**: `NARRATION`. Each line holds the words to speak and `(start_seconds, "caption")`
  chunks. `*word*` makes a word gold.
* **Scene timing**: `SHOTS` (name, start, end, function). Each `scene_*` function takes local time `t`.
* **Map route**: `ROUTE_LEGS` (lon/lat waypoints). Map titles: `MAP_CHIPS`.
* **Sound effects**: `build_sfx()`.

## The loop
Frame 0 and the last frame are both drawn by `draw_plain_horse()` (Bucephalus on a plain background), with no
caption in either. The last line, "And it all started with a horse—", runs into the first,
"—that nobody could ride." The audio is digital silence for the first and last 5 ms, with 20 ms fades,
so there's no click at the cut.
