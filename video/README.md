# "Why does Kai Cenat hate Diddy Bluds?" — 60 s looping parody short

A procedurally drawn 1080x1920 / 30 fps cartoon in a low-poly 2D blocky-avatar
style (Roblox-inspired proportions, flat faceted shading). Kai opens with
"I HATE Diddy Bluds!" and tells chat the story; Joe Bart is his friend who cracks
the case on a corkboard. It's an obvious parody:
a "PARODY – not real events" tag stays on screen the whole time, and the Diddy
Blud is a made-up lurker character who isn't based on any real person.

```bash
pip install numpy pycairo pillow   # plus ffmpeg on PATH
python video/render.py --stills    # key stills + output/storyboard.png (seconds)
python video/render.py             # full render -> output/diddy_bluds_loop.mp4
python video/process_voices.py     # only after replacing raw TTS lines
```

| file | what it does |
|------|--------------|
| `engine.py` | cairo drawing helpers: low-poly facets, triangulated backgrounds, meme text, camera |
| `characters.py` | low-poly block-avatar rigs (head/torso/limbs, face decals, outfits) and the cast |
| `scenes.py` | every scene, the master timeline, captions, voice and SFX cue lists |
| `audio.py` | synthesized beat + SFX, voice mixing, ducking, wraparound loop |
| `render.py` | parallel frame rendering, ffmpeg encode/mux, storyboard, loop check |
| `process_voices.py` | speeds up, pitches up and adds a rising/falling pitch sway to each line |
| `assets/voice_raw/` | original TTS lines (generic ElevenLabs voices, not voice clones) |
| `assets/voice/` | processed lines the renderer actually uses |

## The loop

- Video: the last 1.25 s whip-zooms back into the exact frame-0 composition.
  `render.py` renders t = 60 s and checks that it is pixel-identical to frame 0.
- Audio: the beat is 100 BPM (exactly 100 beats in 60 s). Anything still ringing
  after 60 s is wrapped around and mixed onto the start, so there's no gap or click.

To retime anything, edit the `VOICE`, `SFX` and `CAPTIONS` tables and the scene
windows in `SCENES` at the top and bottom of `scenes.py`.
