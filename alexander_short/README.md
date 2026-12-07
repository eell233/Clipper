# Alexander the Great in 60 seconds: looping block-animation short

| File | What it is |
|---|---|
| `alexander_loop.mp4` | Final video: 1080x1920, 30 fps, 60.0 s, H.264 + AAC, Kokoro voiceover (`af_heart`). Seamless loop. |
| `narration.txt` | Narration script (167 words) with per-line cue times. |
| `captions.srt` | Subtitles, timed to the generated voiceover (same as the burned-in captions). |
| `make_alexander.py` | The whole renderer (Python + Pillow + NumPy + ffmpeg). |
| `contact_sheet.png` | 24-frame overview of the film. |

## Voiceover setup (Kokoro, free and local)
```bash
pip install kokoro-onnx soundfile
mkdir -p models && cd models
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```
(`models/` is git-ignored. The script also finds the models in `/opt/kokoro`, which this cloud environment's setup script fills automatically; or set `KOKORO_DIR`.) With these present, Kokoro is used automatically.

## Re-render
```bash
python3 make_alexander.py                 # full render (~1.5 min on 4 cores)
python3 make_alexander.py --preview 27.7  # one frame -> preview.png
python3 make_alexander.py --contact       # contact_sheet.png
python3 make_alexander.py --ss 1          # fast draft (no supersampling)
python3 make_alexander.py --voice vo.wav  # mix in a recorded voiceover (record to captions.srt cues)
python3 make_alexander.py --tts-voice am_michael --tts-speed 1.15   # other Kokoro voice / pace
python3 make_alexander.py --tts none      # captions + SFX only (also: espeak | pico | piper)
```

## What to tweak (all near the top of `make_alexander.py`)
- `C`: palette (Macedonian blue/gold, Persian purple/red, sand, Aegean blue).
- `TIMELINE`: scene and map start/end times.
- `CAPTIONS`: narration + captions in one list; `*word*` = gold highlight. narration.txt and captions.srt are generated from it.
- `SPOKEN`: how a line is read aloud when it differs from the caption (e.g. "336 BC" -> "three thirty-six B.C.").
- `TTS_VOICE`, `TTS_SPEED`, `MAX_TEMPO`: voice settings. Each line starts on its caption cue, or right after the
  previous line if that ran long; captions and captions.srt are retimed to the actual voice, and the last line always
  ends by 59.85 s so the loop stays exact.
- `VISUAL_DELAY`: small per-scene nudges so gags land on the default voice's timing. Retune if you change voice/speed.
- `SFX_CUES`: the few subtle synthesized sound effects (set gains to 0 for voice-only).
- `TAGS`: the date/place chips. `CAPTION_Y` / `CAPTION_SIZE`: caption placement.
- Each scene is a function `scene_<name>(R, t)` with local time `t` in seconds.

The loop shot is `horse_shot(R, th)`: the opening uses `th = t`, and the ending uses
`th = t - last_frame_time`, so the last frame is rendered from exactly the same state as frame 0.
