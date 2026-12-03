# Paper Ninjas vs. Paper Samurai (60 s seamless-loop short)

Vertical 1080×1920, 30 fps, 60.0 s, made entirely in code (HTML canvas → headless Chromium → ffmpeg).

- `src/` – drawing (characters, pop-up backgrounds) and the timeline (`scene.js`: lines, SFX words, camera, choreography)
- `index.html?t=12.3` – open in a browser to preview any moment
- `node render.js frames build/stills 0 3.3 48.2` – PNG stills
- `node render.js video build/silent.mp4 4` – full render (4 parallel workers)
- `node render.js sfx build/sfx.json && python3 audio.py build/sfx.json build/audio.wav` – procedural music + SFX
- `ffmpeg -i build/silent.mp4 -i build/audio.wav -c:v libx264 -crf 20 -af volume=-2.5dB -c:a aac -b:a 192k -movflags +faststart output/paper-ninjas-vs-samurai.mp4`

Loop rule: everything periodic is driven by `t` with periods that divide 60 s; the sneak path, camera and
flying crane use "story time" `tau = t < 30 ? t : t - 60`, so they run continuously across the cut.

## Look & sound
- Papercraft "sticker" characters: ink outline + thick white paper border + soft drop shadow, blob shadows on the floor,
  paper-flip turns, a theatre-stage frame (valance, drapes, footlights) and a sleepy paper moon.
- Expressions: `src/expressions.js` (eyes, mask/samurai mouths, emotes); per-moment emotions live in the `EMO` table in `src/scene.js`.
- Dialogue types out letter by letter with pitched blips (ninjas high, samurai low).
- Score: original jazz-swing written in code in `audio.py` (walking bass, piano comping, marimba/clarinet tunes, brushed drums,
  sneaky finger-snap theme, brassy battle swing, victory fanfare).
- `narration.py` (optional storybook narrator) is kept but not used in the current cut.
