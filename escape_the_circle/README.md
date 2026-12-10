# Escape the Circle

A 60 s, 1080x1920, 30 fps seamless-loop lo-fi pixel-art video, generated entirely in code
(numpy + Pillow + ffmpeg, no outside assets, fixed seeds).

```
python3 make_video.py   # ~2 min on 4 cores -> out/escape_the_circle.mp4 + 3 PNG stills
python3 verify.py       # duration, size, codecs, visual + audio loop seam checks
```

- `sim.py`: ball physics (wall splits, elastic collisions, paced to ~520 balls by 0:50, explosion at 0:52)
- `render.py`: 270x480 pixel-art renderer, nearest-neighbour x4, CRT scanlines + grain
- `audio.py`: 80 BPM lo-fi beat (20 bars = 60 s) rendered into a circular buffer, split bloops,
  explosion boom + tape stop, FFT low-pass
