# Tsunami vs Earthquake: survival short (generated in code)

1080x1920, 30 fps, 60 s, H.264 + AAC. Pillow + numpy draw every frame, numpy synthesizes every sound (no voice), ffmpeg encodes.

```
python3 build.py ../../tsunami_earthquake_short.mp4   # full render (~2 min on 4 cores)
python3 preview.py OUTDIR 12.5 26.4                   # render single timestamps to PNG
```

- `gfx.py`: palette, easing, camera, low-poly meshes, text and emoji, and the characters (Steve, seagull, The Mogger)
- `scenes.py`: timeline (captions, bubbles, thought clouds, cards), scenes (beach, mountain, room, recap), post FX, `render_frame`
- `audio.py`: music bed and SFX built from the same event list, wrapping around so the video loops cleanly
