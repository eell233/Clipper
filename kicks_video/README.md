# K-1 vs Muay Thai — animated loop short

A 74.8 s vertical (1080x1920, 30 fps) explainer comparing the K-1 kick with the Muay Thai roundhouse,
built entirely in code. Every visual and sound is original and generated; no logos, real fighters or
samples are used.

## Deliverables (`deliverables/`)
| File | What |
|---|---|
| `kicks_loop.mp4` | Final video with voiceover (H.264 High, yuv420p, CRF 16, AAC 48 kHz stereo, faststart) |
| `kicks_loop_novoice.mp4` | Same video with music, SFX and captions only (for recording your own voice in-app) |
| `script.txt` | Voiceover script with section timestamps |
| `word_timings.json` | Per-word start/end times (useful for re-recording the voice in sync) |
| `cover.png` | 1080x1920 cover: "K-1 vs MUAY THAI: Whose kick hits harder?" |

## Pipeline
```
pip install piper-tts onnx pycairo scipy numpy
# voice model: en_US-ryan-high from huggingface.co/rhasspy/piper-voices -> /home/user/voices/
python3 tts.py      # Piper neural TTS, pitch -2.5 st (rubberband, formants kept), word timings from phoneme alignments
python3 audio.py    # generated combat beat, synced SFX, ducking, 0.3 s loop crossfade, -14 LUFS
python3 render.py   # pycairo frames + numpy bloom -> build/video.mp4 (4 processes)
python3 make.py     # mux both versions, cover, script
```

| Module | Role |
|---|---|
| `rig.py` | Articulated fighter rig: poses, keyframed moves (roundhouse variants, combos, clinch/knee/elbow, catch-and-sweep, shin check), FK, shaded drawing |
| `timeline.py` | Scenes, choreography, callouts, camera, sound events and caption chunks, all keyed to the real TTS word timings |
| `render.py` | Backgrounds, perspective floor, trails, shockwaves, bloom, UI, captions, transitions |
| `audio.py` | Music and SFX synthesis plus the mix |

The loop is seamless: the last frame is rendered from the exact state of frame 0, and the audio tail folds
back onto the head (the music bed uses an equal-power 0.3 s crossfade).
