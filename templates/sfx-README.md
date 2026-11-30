# Sound effects for viral-clipper

viral-clipper **never downloads sound effects**. Put your own **royalty-free** files here, one
category per folder. Supported formats: `.wav`, `.mp3`, `.ogg`, `.m4a`, `.flac`.

| Folder            | Used for                                   | Tips                               |
|-------------------|--------------------------------------------|------------------------------------|
| `whoosh/`         | the opening hook (t = 0)                   | short swooshes, 0.3–1 s            |
| `pop/`            | emphasized keywords                        | tiny, punchy, < 0.3 s              |
| `ding/`           | emphasized keywords (alternates with pop)  | bright bell / notification sounds  |
| `boom/`           | the punchline hit                          | sub-heavy impacts                  |
| `bass-drop/`      | the punchline hit (alternative)            | keep it under 2 s                  |
| `record-scratch/` | the punchline hit (alternative, comedic)   |                                    |
| `laugh/`          | laughter peaks (only at `sfx.intensity: high`) | subtle audience laughs         |

Several files per folder is best: one is picked at random for each clip, using a fixed seed per clip so re-renders are consistent.

## Where to get royalty-free SFX

Use sources whose licence allows commercial social-media use, and check each file's licence:
- Pixabay Sound Effects (Pixabay Content License)
- Freesound.org: filter by **CC0** licence
- Mixkit free sound effects
- YouTube Audio Library (Sound effects tab)
- Your own recordings

## How placement works

- **whoosh** on the opening hook
- **pop/ding** on emphasized keywords (up to 3 per clip at `medium`, 6 at `high`)
- **boom / bass-drop / record-scratch** on the punchline
- never more than one effect per `sfx.min_gap_seconds` (default 3 s)
- every effect is side-chain **ducked under the voice** so speech stays clear
- `sfx.intensity`: `off` | `low` (whoosh + hit only) | `medium` | `high`
