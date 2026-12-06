# sub5_storytime

Code-built vertical 2D storytime short (1080x1920, 30 fps; rendered at 58.6 s and sped up 1.25x to about 47 s, see `--speed`), saved as `../sub5_storytime.mp4`.

```
cd storytime && python3 build.py            # full render (Pillow + numpy frames -> ffmpeg)
python3 build.py --stills 1.0 29.5          # preview PNG stills
```

- `engine.py`: canvas, camera (zoom/shake), boiling outlines, 2x supersampling
- `characters.py`: "me" (the sub 5), Chad, the girl, and props (all original, drawn procedurally)
- `backgrounds.py`, `scenes.py`: locations and the 26 shots (none longer than ~3.6 s)
- `timeline.py`: voice-over placement, word timings, SFX cues, music sections
- `captions.py`: word-by-word pop-in captions in the upper-middle safe area
- `audio.py`: mixes the voice-over with a synthesized blip voice and SFX (numpy only; no background music), loudness-normalised

Voice-over clips in `assets/vo/` were generated with ElevenLabs TTS (narrator, the girl, Chad).
