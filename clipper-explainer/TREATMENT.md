# One Long Video — a viral-clipper explainer (Whiteboard Explainer)

60 s · 1920×1080 · 30 fps · English voice + burned subtitles + `.srt` · −14 LUFS

## Three candidate structures

1. **A proof.** Claim at the top ("2 hours → 5 shorts"), the board fills downward one stage per line, each stage boxed when done. Clear, but static: it is a list, and the pipeline loses its sense of travel.
2. **A debate.** Two pens, two halves: "by hand" (an afternoon, a clock, a pile of crossed-out timecodes) against "viral-clipper" (one command). Strong hook, but half the film is spent on the wrong side and the mechanism gets squeezed.
3. **A ribbon ridden left to right (chosen).** The long video is literally a very long waveform ribbon running across an 8000-px board. The film starts on one tiny 9:16 phone drawn at the far left and pulls back to show how small a short is against the whole ribbon. The pen then rides the ribbon: words are written under it (transcribe), blue spikes rise from it (signals), orange circles land on the best moments with scores (Claude moment-finder). Each chosen moment becomes a magnet that lifts off the ribbon and slides down into a row of phones, where the reframe, subtitles and sound are drawn. Distance on the board = time in the video, which is exactly the app's idea. Chosen because the app *is* a pipeline over a timeline, and this layout gives the camera a real journey and a full-board payoff.

## Logline and arc

A two-hour podcast hides a few forty-second gems; viral-clipper finds them, cuts them cleanly and turns each into a ready-to-post vertical short with one command.

- **Setup (0–9 s):** one tiny phone → pull back to the endless ribbon. The problem: finding the gems by hand takes an afternoon.
- **Mechanism (9–44 s):** listen → measure → Claude scores → cut on sentence edges → reframe → subtitles → sound. Each stage adds one instrument.
- **Turn (44–48 s):** near-silence; the magnets drop into five phones with five clacks.
- **Ending (48–60 s):** export details, then pull back to the full board — the whole pipeline is one picture; the command is written under it; the answer "5 shorts" is circled twice and the pen is capped.

## Benchmark

- **RSA Animate (Cognitive Media)**: learn the continuous board and camera travel, the full-board payoff. Don't take their hand, characters or drawings.
- **Kurzgesagt-length product explainers / minutephysics**: one sentence = one drawing, the simplest geometry that carries the idea. Don't take their look or music.

## Board layout (board 8000 × 4500)

```
 y≈900   [title + phone]  ~~~~~~~~ waveform ribbon (x 600 → 7600) ~~~~~~~~
 y≈1350              words under ribbon       blue spikes      orange circles + scores
 y≈2400   region A: REFRAME (wide 16:9 frame + 9:16 crop following a face)
          region B: SUBTITLES (phone with 1–3 words, highlight)
          region C: SOUND (whoosh / pop / hit icons on a mini timeline, duck curve)
 y≈3500   row of five phones (the output) · export notes · command line
```

## Colours (three markers)

- Black `#23262c`: things and structure (ribbon, phones, labels).
- Blue `#2a5cb3`: signals and process (spikes, transcription marks, the crop box path, arrows).
- Orange `#d97757`: the thing that matters — the chosen moments, highlighted subtitle word, the circled answer. One accent per region.

## Shot list

| # | t (s) | Framing / move | Content | Why |
|---|---|---|---|---|
| 1 | 0.0–4.0 | Close on a tiny phone (zoom 2.4), then pull back to wide (0.35) | A 9:16 phone is drawn; pull back reveals the ribbon running far off right; "2 h" written at ribbon end | scale: a short is a sliver of the whole |
| 2 | 4.0–9.0 | Hold wide, slight drift | A clock with a big "4 h?" crossed out; "1 command" written beside it | the problem and the promise |
| 3 | 9.0–14.0 | Ride the ribbon (medium, 1.1) | Pen writes words beneath the waveform with tick marks: "nobody · tells · you · this…" | transcription with timestamps |
| 4 | 14.0–19.5 | Continue riding | Blue spikes, a "ha ha" squiggle, scene-cut dashed lines, "speech rate" | signals |
| 5 | 19.5–26.5 | Pull to medium-wide over the right half | Ribbon cut into chunks (blue brackets); orange circles land on 5 moments with scores 88, 81, 76, 72, 69; "hook · payoff · standalone" | the Claude moment-finder |
| 6 | 26.5–31.0 | Slow push on one circled moment | Scissors marks snap to sentence edges, "never mid-word" | clean cuts |
| 7 | 31.0–36.0 | Whip down to region A | Wide frame with two faces; a 9:16 box (magnet) slides to the speaking face | reframe |
| 8 | 36.0–40.5 | Track right to region B | Phone with subtitles written 1–3 words at a time, active word orange | subtitles |
| 9 | 40.5–44.0 | Track right to region C | Mini timeline: whoosh at the hook, pops, a hit at the punchline; duck curve under voice | sound |
| 10 | 44.0–48.0 | Pull back over the phone row; near-silence | Five orange magnets lift from the ribbon and slide down into five phones: five clacks | the turn: clips are made |
| 11 | 48.0–53.5 | Medium on the phone row | "1080×1920 · −14 LUFS · captions + #hashtags" written under the phones | what you get |
| 12 | 53.5–60.0 | Pull back to the full board | Whole pipeline as one picture; `/viral-clipper:clip <url>` written; "5 shorts" circled twice; pen capped | the answer, the whole idea in one picture |

## Beat sheet / voice

| Line | Text |
|---|---|
| L1 | Somewhere in this two-hour podcast is a forty-second clip that could take off. |
| L2 | Finding it by hand takes an afternoon. viral-clipper takes one command. |
| L3 | First, it listens. Every word is transcribed, with its exact timestamp. |
| L4 | Then it reads the room: loudness spikes, laughter, scene cuts, how fast you talk. |
| L5 | Claude reads the transcript in chunks and scores every moment. Is there a hook? A payoff? Does it stand on its own? |
| L6 | The best ones are cut on sentence edges. Never mid-word. |
| L7 | Each clip goes vertical, and a virtual camera follows whoever is talking. |
| L8 | Subtitles pop in a few words at a time, with the spoken word lit up. |
| L9 | A whoosh on the hook, a hit on the punchline, tucked under your voice. |
| L10 | (silence — the five clacks) |
| L11 | Out come ready-to-post shorts, with captions and hashtags for every platform. |
| L12 | One long video in. Five shorts out. |

Voice: Kokoro `af_heart`, warm and clear, speed ~1.0. Exact line starts are fitted to the TTS durations and written into `timeline.js`.

## Cue map

120 BPM, 4/4, one bar = 2 s, 30 bars. Clockwork minimalism, **one instrument added per stage of the pipeline**:

| Section | Bars | Instruments |
|---|---|---|
| Hook (0–9) | 1–4½ | solo marimba figure (two notes, open fifth) |
| Listen (9–14) | | + pizzicato bass |
| Measure (14–19.5) | | + woodblock pulse |
| Score (19.5–31) | | + glockenspiel pings on each circle landing |
| Reframe/Subtitles/Sound (31–44) | | + vibraphone chords, kick-like low thump on downbeats |
| Turn (44–48) | | full stop into near-silence: room tone + clock tick; five clacks, then the figure returns |
| Out (48–60) | | everything back, resolving to the tonic; final ping on "circled", cap click |

Picture hits on beats: circle landings on beats, magnet drops on the beats of bar 23–24, the final circle on the downbeat of bar 30.

## Sound design

| Section | Ambience | Foley | Music |
|---|---|---|---|
| all | low room tone | every stroke: felt-on-gloss hiss enveloped by its speed, nib tick, occasional squeak; pen park whoosh | as cue map |
| Score | | glock ping per circle (mickey-mouse) | |
| Reframe | | magnet slide (felt + metal) | |
| Turn | wall-clock tick owns the silence | 5 magnet clacks (click + metal mode + low thump) | stop |
| End | | cap click | final ping |

Silences: (1) 0.6 s before L2's "one command" landing; (2) the turn at 44–48 s. Sound as transition: the clock tick J-cuts into shot 2 before the clock is drawn; the magnet slide L-cuts across the whip into region A.

## Subtitles and titles

- Board text in a single-line hand (EMS-style Hershey single-stroke font, hand-jittered), written in stroke order, finishing on the spoken word.
- Title "viral-clipper" written on the board next to the first phone; end card is the board itself with the command and the circled answer.
- Burned subtitles: off-white rounded label, Architects Daughter ~44 px, dark text, orange marker dash, bottom 12 % kept clear, ≤ 44 characters per line.
