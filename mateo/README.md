# Mateo's Space Dream: 58s looping vertical short

- `mateo_final.mp4`: final 1080x1920, 30fps, 58.0s, H.264 + AAC
- `render.py`: draws every frame procedurally with pycairo (blocky characters, scenes, captions)
- `sfx.py`: generates sound effects with numpy; `mix.py` mixes the voice, SFX and pad
- `voice.mp3` / `words.json`: ElevenLabs narration and its word timings (used for captions)

Rebuild: `python3 sfx.py && ffmpeg -i voice.mp3 -ar 44100 -ac 1 voice.wav && python3 mix.py && python3 render.py video`,
then mux `video_silent.mp4` + `mix.wav` with ffmpeg (loudnorm I=-14).
