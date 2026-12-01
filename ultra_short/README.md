# FOX vs FROG: ULTRA, a 60-second action cut (vertical short)

Output: `out/fox_vs_frog_ultra.mp4` (1080×1920, 30 fps, H.264 + AAC, ~−14 LUFS)

This is the hype version, built on the ink edition's art style (`../ink_short`) and cut to a 140 BPM phonk track.
Almost every cut lands on a beat, and there are ~45 cuts in 60 s.

## What's new
- **Fighting-game HUD:** health bars that drain on every hit (with a white damage-lag bar), a countdown timer
  that counts the video's remaining seconds, "ROUND 1 / FIGHT!", a combo counter and a big "K.O."
- **Special moves:**
  - Kaen's 12-hit teleport flurry, with afterimages and a "12 HITS / COMBO!" counter
  - Gekko's tongue grab that swings Kaen overhead and slams her into the roof ("TOO SLOW.")
  - **FOX FIRE**: Kaen's blade ignites and a fire aura turns the rain to steam
  - Kaen's iaido dash-through: a fire trail, delayed cut lines, then a "CRITICAL!" explosion
  - **THUNDER CROAK**: lightning strikes Gekko's raised blade and he crackles with green electricity
  - Midair trades between flame and lightning blades
  - A **beam struggle**: fire vs lightning in front of the sun, with the screen split orange/green
- **Hit feel:** a zoom punch and an RGB colour-split glitch on every impact, red/black impact frames, ink
  splatter and screen shake.
- **Hook and retention:** opens on "WHO WINS?" with a comment prompt, and ends on a cliffhanger: a giant owl
  ninja silhouette appears in a lightning flash ("A NEW CHALLENGER APPROACHES" → "PART 2?").
- **Sound:** drift phonk (distorted 808 slides, cowbell riff, half-time claps, trap hat rolls, reese bass)
  fused with taiko and shakuhachi. Fire roars, electric buzz, iaido "shing" and big braams are timed to the frame.

## Files
- `shots.py`: beat-grid timeline, new shots, the HUD, impact post-FX, and the fire/lightning blade effects
  (patched into the character rig)
- `base_shots.py`: ink-edition shots, re-timed and reused
- `audio.py`: phonk score and SFX; `sfxlib.py`: the synth/SFX library
- `gfx.py`, `characters.py`, `world.py`: ink-style renderer, rig and world (shared with the ink edition)

## Rebuild
```
python3 make_video.py out/fox_vs_frog_ultra.mp4      # ~8 min on 4 cores
```
