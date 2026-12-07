# Alexander the Great in 60 seconds: looping block-animation short

| File | What it is |
|---|---|
| `alexander_loop.mp4` | Final video: 1080x1920, 30 fps, 60.0 s, H.264 + AAC. Seamless loop. |
| `narration.txt` | Narration script (167 words) with per-line cue times. |
| `captions.srt` | Subtitles, same timings as the burned-in captions. |
| `make_alexander.py` | The whole renderer (Python + Pillow + NumPy + ffmpeg). |
| `contact_sheet.png` | 24-frame overview of the film. |

## Re-render
```bash
python3 make_alexander.py                 # full render (~1.5 min on 4 cores)
python3 make_alexander.py --preview 27.7  # one frame -> preview.png
python3 make_alexander.py --contact       # contact_sheet.png
python3 make_alexander.py --ss 1          # fast draft (no supersampling)
python3 make_alexander.py --voice vo.wav  # mix in a recorded voiceover (record to captions.srt cues)
python3 make_alexander.py --tts espeak    # or: pico | piper (PIPER_MODEL=...) | none; default auto-detects
```

## What to tweak (all near the top of `make_alexander.py`)
- `C`: palette (Macedonian blue/gold, Persian purple/red, sand, Aegean blue).
- `TIMELINE`: scene and map start/end times.
- `CAPTIONS`: narration + captions in one list; `*word*` = gold highlight. narration.txt and captions.srt are generated from it.
- `SFX_CUES`: the few subtle synthesized sound effects (set gains to 0 for voice-only).
- `TAGS`: the date/place chips. `CAPTION_Y` / `CAPTION_SIZE`: caption placement.
- Each scene is a function `scene_<name>(R, t)` with local time `t` in seconds.

The loop shot is `horse_shot(R, th)`: the opening uses `th = t`, and the ending uses
`th = t - last_frame_time`, so the last frame is rendered from exactly the same state as frame 0.
