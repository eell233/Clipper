# FOX vs FROG: INK EDITION, a 60-second sumi-e rooftop duel (vertical short)

A fully procedural, code-drawn anime short: 1080×1920, 30 fps, H.264 + AAC, ~60 s, loudness-normalised to
about −14 LUFS. Ready for TikTok / Instagram Reels / YouTube Shorts.

Output: `out/fox_vs_frog_ink.mp4`

This is a restyled version of `../anime_short`, with the same story and timing in a new look:
**sumi-e ink wash on aged paper**. It uses black ink and vermilion red, a huge red sun, ink-wash mountains and
pagodas in the mist, a temple-roof terrace (wooden cistern, fire-watch pole with a bell, stone lanterns, pines),
brush outlines of uneven thickness, watercolour washes with wet edges, ink-splatter hits, red/black impact
frames, ensō brush circles behind the speed lines, and ink rain under a darkening sky. The score adds a breathy
shakuhachi melody, deep "braam" hits and sub drops on the big moments.

## Characters (original designs)
- **KAEN**: a sleek orange ninja fox with a big white-tipped tail, a red scarf, a dark gi, glowing amber eyes and an orange blade glow.
- **GEKKO**: a stocky green ninja frog with big round lime-glowing eyes, a purple headband with trailing ribbons, a dark gi, a green blade glow and a long tongue.

## How it's made
- `gfx.py`: rendering core. The main layer is drawn at **2× (2160×3840)** with Cairo and box-filtered down to
  1080×1920. Glow is drawn on a separate **quarter-res layer**, blurred twice (wide + tight) and screen-added on top.
  Also holds cel shading (flat base, darker violet-shifted shadow on the side away from the moon, thick black outline),
  text, speed lines, starbursts, shockwaves, sparks, flashes and lens flares.
- `characters.py`: rigged characters (two-bone IK arms/legs, katana, keyed poses, expressions). Scarf, ribbons and
  tail move continuously as travelling waves. Includes afterimages and impact-frame silhouettes, and each character
  cuts its own silhouette out of the glow layer so bright backgrounds don't wash it out.
- `world.py`: purple-to-magenta sky, stars, big moon, three parallax skyline layers with lit windows, flickering neon
  signs, the rooftop (water tower, AC units, antenna), cherry petals, rain, splashes and neon-reflecting puddles.
- `shots.py`: the 34-cut shot list (19 story beats in 3 acts, no shot longer than 3 s).
- `audio.py`: synthesized score (taiko, bass, Karplus-Strong koto plucks, saw lead, pads) and all SFX
  (whooshes, clangs, booms, thunder, rain, tongue "thwip", sheath click…).
- `make_video.py`: multiprocess frame renderer piped into ffmpeg, then muxed with the audio.

## Story
| Time | Beat |
|---|---|
| 0–2 s | Hook: frozen midair clash in front of the moon, with a "10 MINUTES EARLIER..." caption |
| 2–5 | Tilt down from the moon; Gekko lands with a thud and dust; Kaen waits, scarf blowing |
| 5–8 | Diagonal split-screen close-ups with lens-flare glints and names |
| 8–10 | "FOX vs FROG" title slam with flash and screen shake |
| 10–15 | Standoff: drifting petal, hand on the hilt, throat pulsing; the petal lands and they move |
| 15–17.5 | Dash, impact frames, flash, shockwave, sparks |
| 17.5–20.5 | Blade lock with slow push-in and spark streams |
| 20.5–23.8 | Fast cuts on speed-line backgrounds: crescent slash, parry, spinning slash, counter |
| 23.8–27.5 | Gekko's high leap and overhead slash; Kaen dodges and the roof cracks |
| 27.5–32 | Lightning and rain begin; the tongue snatches Kaen's scarf; annoyed face with sweat drop ("...seriously?") |
| 32–35.5 | Afterimage dash slices the scarf free |
| 35.5–42 | Wall-run up the water tower, the tank is sliced open and sprays water, Kaen lands on the antenna |
| 42–45 | Both panting on opposite sides of the roof in the rain |
| 45–47 | Eye close-ups and a lightning flash |
| 47–49 | Charge through puddles, both leap |
| 49–52 | The midair clash in front of the moon (the hook, now in full) |
| 52–54.5 | They land back to back; frozen silence |
| 54.5–57 | Gekko's headband falls and his blade snaps; he faceplants; Kaen sheathes her sword (*click*) |
| 57–60 | End card: "KAEN WINS!" / "REMATCH? FOLLOW FOR PART 2" |

## Rebuild
```
pip install pycairo numpy pillow scipy      # plus ffmpeg with libx264
python3 make_video.py out/fox_vs_frog_ink.mp4   # ~7 min on 4 cores
python3 make_video.py preview.mp4 --start 15 --end 25   # render a section
```
