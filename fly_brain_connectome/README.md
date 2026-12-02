# Fly brain connectome: 3D vertical short

A 70-second, 1080×1920 / 30 fps educational short about the FlyWire whole-brain connectome
(Dorkenwald et al., *Nature*, 2024). Everything is generated procedurally: the 3D scenes, voice, music and sound effects.

| File | What it is |
|---|---|
| `fly_brain_connectome.mp4` | Final video. H.264 High, yuv420p, AAC 48 kHz stereo, `+faststart` |
| `thumbnail.png` | 1080×1920 cover image |
| `post_caption.txt` | Caption + hashtags for TikTok / Reels / Shorts |
| `caption_frames/` | Frames extracted from the final MP4 showing the word-highlight captions |
| `build.sh` | Rebuilds everything from scratch |

## How it's made
- **3D**: a custom headless OpenGL renderer (`src/gfx.py`, moderngl on Mesa EGL, so no GPU is needed). It draws
  lit meshes (Blinn-Phong + fresnel rim, procedural compound-eye facets), neurons as geometry-shader ribbons
  with growth animation, depth-of-field point sprites (synapses, sparkles, bokeh), procedural electron-microscope
  slices, 4× MSAA, HDR, 5-level bloom and ACES tonemapping. Scenes and camera moves are in `src/render.py`.
- **Voice**: Piper neural TTS (`en_US-lessac-high`, US female). **Word timings**: forced alignment of each sentence with
  faster-whisper word timestamps, matched to the known script (`src/tts_align.py`).
- **Captions**: `src/overlay.py`. 2–4 words per group, current word in yellow with a pop, big numbers on their own line.
- **Audio**: `src/audio.py`. Original 124 BPM synthwave bed (A minor), ducked under the voice. Synthesized whooshes,
  slices, blips, zaps, rising tone, caption pops and an end ding. Loudness-normalized to −14 LUFS with a −1 dBTP limiter.
- **Sync**: `src/timing.py` derives every camera cut, growth animation and SFX hit from the aligned word times.
