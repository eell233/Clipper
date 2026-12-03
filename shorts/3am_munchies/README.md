# "POV: 3 AM munchies" — kitchen-ninja short (60 s, 1080x1920, 30 fps)

Everything is drawn and synthesized in code: no stock footage, samples or fonts beyond
Fredoka (SIL OFL, `fonts/`) and the system Noto Color Emoji.

| file | what |
|---|---|
| `timeline.py` | shared timing. 90 BPM @ 30 fps = 20 frames/beat; 60 s = 90 beats with one 2/4 "stop" bar (the creak) so the loop closes on bar 1 |
| `paper.py` | paper-cutout kit: wobbly hand-cut polygons, 3-frame stop-motion boil, stacked drop shadows, paper grain, light maps, glow, vignette, film grain, captions |
| `rig.py` | the character rig (hips, torso, head + jaw, upper/lower arms, hands, upper/lower legs, feet), keyframe tracks with snap/overshoot easing, paper speed-streak smears, paper "spin" flip |
| `props.py` | food, bottles, plate, knife, phone, sandwich stack, paper-bit particles, sparkles |
| `scenes.py` | bedroom / hallway / kitchen sets, all choreography, cameras, HUSS punch-ins, captions |
| `audio.py` | lo-fi beat (Rhodes FM, bass, kick/snare, swung → double-time hats), rain, vinyl, tape wobble, low-pass, foley, whispered "huss", ducking, -14 LUFS |
| `render.py` | multiprocess frame render piped into ffmpeg |

```
python3 audio.py ../../output/audio.wav
python3 render.py video ../../output/3am_munchies_ninja.mp4 ../../output/audio.wav
python3 render.py stills /tmp/stills 0 900 1799
```

Needs python3, numpy, Pillow, pyloudnorm, ffmpeg.
