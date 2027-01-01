---
name: viral-2d
description: The channel's one recipe for every automatic video - what popular 2D animated Shorts do, turned into rules for our own paper style. An odd moving picture in the first frame, short captions clear of the app buttons, a sound for every action, big acting, a true surprise turn, something new every two seconds, scenes that change through an object, one silent joke, plus the loop and short-length tests. Use for EVERY video made in studio/, daily or by request, and whenever someone asks for a more viral, catchy or engaging video, or "like the stolen beach video".
---

# Viral 2D: the recipe for every video

The owner asked on 30 December 2026 that **every automatic video is made with this skill**, and that the inspector checks it. It was built from a study of 18 popular 2D Shorts (last section).
It says **what every video must contain**. `flying-camera` says how things move and `depth-3d` how the space works: read this one first, then those two, and use all three. Order of authority: `studio/DAILY.md`, then this file, then the other two.
Example to open: `viral-2d-test/stolen-beach/scene.js` and its `video.json` (finished film: `viral-2d-test/stolen-beach.mp4`). Learn from it; never reuse its scenes, characters, jokes or script.
Borrow techniques only. Never copy another creator's characters, art, script, jokes or audio.

## The eight things every video has
The word in brackets is the key for `post.json` and for the inspector. "Seen in" = how many of the 18 studied videos did it.

1. **An odd picture in the first second** (`odd-opening`, seen in 10). Frame one already shows the strangest true image of the story, big and moving, with the first words on it. The picture alone should make a stranger ask "wait, what?". Not a title card, an empty landscape or a slow arrival.
2. **Short captions, clear of the app buttons** (`short-captions`, seen in 13). At most 3 words at a time, one steady place, the spoken word in the accent color, there from the first frame. `groups(ctx, CAPTION.font, 690, 3)` with the style's own `captions` does all of it: at most 690 px of text, near y=1440. Never move, widen or restyle them.
3. **Every action has its own sound** (`own-sounds`, seen in 17). What lands, rips, rolls, opens or honks is heard on the exact moment it happens: the 6-9 moments that matter most, soft and short. Place sounds are barely there or absent (the owner, 31 December 2026: less background noise). No music.
4. **Big faces and snappy poses** (`acting`, seen in 12). Wind up, snap, hold, settle, react. **The biggest face goes on the biggest word:** when the story turns, one close reaction (face at least 200 px wide) held for about half a second.
5. **A turn nobody expects** (`turn`, seen in 12). At least one moment where the story flips: not the towel, the whole beach. It must be true, and shown, not only said.
6. **Something new about every two seconds** (`new-often`, seen in 11). A new action, place, sign or face every 1.5-2.5 s. No stretch over 3 s where nothing new happens, also not in the last scene.
7. **Scenes change through something in the picture** (`object-change`, seen in 6). At least twice per video the camera leaves one place through a thing in it: sand sweeps the screen, a dive into a thought bubble, through a lens, a door, a page, smoke, a truck's headlights. A video that is one long flight does it by flying through or behind two things. Make it a different object each time, not yesterday's.
8. **One silent joke with a reaction** (`joke`). A small visual gag that needs no words: the thief politely hands back the towel, the stolen beach wears a hat and moustache. Never a made-up fact, never at the cost of a people, a victim or a real person. **Sad or serious story:** replace it with one small, quiet, human gesture (a hand on a shoulder, a cat asleep on the wall).

## Two tests, 31 December 2026 to 13 January 2027
The evidence for these is weak, so they are tests. Each day, two of the four videos carry one test each; the other two carry none, so they can be compared. Rotate the time slots from day to day so a slot does not decide the result. They count as the day's experiment.
- `loop`: **one a day.** The last picture becomes the first: same place, same poses, same camera, so it replays without a jump. Build the first scene as a function of time and call it with `t` at the start and `t - DATA.duration` at the end. The last line should lead back into the first. The payoff still comes before the loop.
- `short`: **one a day.** 20-25 seconds long, with fewer lines, not faster speech. The other three keep the usual length (about 26-42 s).
From 14 January 2027 do neither on purpose, unless `studio/log/learnings.md` says it did better.
**Judging:** the Monday report compares videos with and without each. Decide on the first Monday when each test has at least 7 videos with 48 hours of numbers, and write the result and what to keep in `learnings.md`.

## How to work
1. **Before drawing**, write a line for each of the eight: what it is in this story and at which second. If one has no good answer, change the script or the topic.
2. Build it with `flying-camera` and `depth-3d`.
3. **Before the full render**, pull a still every half second and find all eight. Look hardest at the last scene (it goes quiet), at raised arms (they cover faces) and at the first frame.
4. Write what is really in the finished film in `post.json`:
   `"techniques": ["odd-opening", "short-captions", "own-sounds", "acting", "turn", "new-often", "object-change", "joke"]`, plus `"loop"` or `"short"` when the video carries that test. `autopilot.py` refuses a post without all eight. Never list one that is not there: the inspector looks for each in the film itself.

## For the inspector: check `viral techniques`
Find each of the eight in the finished film yourself; the list in `post.json` is only a claim. In `found`, name all eight, each with its time and what you saw (sound from measurements only). `ok` is true only if all eight are really there.
- `odd-opening`: `start_0s` alone, no sound. An ordinary view, title card or empty scene is not enough.
- `short-captions`: never over 3 words (a single short word may be joined as a fourth), box between about x 160 and 920 and y 1370 and 1475, same place throughout, present in the first frame.
- `own-sounds`: 6-9 effects in `build/sounds.json`, each on something you can see happen.
- `acting`: a strip shows wind-up, snap and settle, and one close reaction at the turn.
- `turn`: name the moment and what the viewer expected before it.
- `new-often`: go through pictures half a second apart; a stretch over 3 s with nothing new is a fail.
- `object-change`: name two places left through an object, with times. A plain cut, or a fade, does not count.
- `joke`: a gag understood without words, or the quiet gesture in a serious story.
- If `loop` is claimed: the first and last frame must match in place, camera and poses (the caption may differ). If `short` is claimed: 20-25 s. Claimed but not true is a problem.
Anything missing means FAIL, with the exact fix.

## The look it must keep
The style sheet of the channel (full rules in `DAILY.md` and `lib/style.js`, `lib/vox.js`):
- **Storybook Atlas:** layered cut paper, no black outlines, soft shadow and light inner edge on each sheet, warm grain, darker corners. Ink brown, cream paper, brick red, blue, gold, green; teal seas, tan land, amber or dusk skies. Round heads, dot eyes, rosy cheeks, simple robes and hats. Ink captions on a cream box, spoken word red.
- **Vox collage:** printed cut-outs with white edges, torn cards, tape, yellow highlighter, red pen, pale maps, black caption box, spoken word yellow.
- Two narrators taking turns, bright and curious, 3.0-3.4 words a second. 4-8 long flying shots, 15-42 s.

## Where this comes from
18 Shorts from July to December 2026, 11 channels, hand-made and AI, about 1.5 to 32 million views each. View counts were read on each video's own page on 30 December 2026; an AI video tool watched the films and described them, with still pictures checked by hand. Every video with its link and notes: `viral-2d-test/research.md`.
Popular videos share these habits; that does not prove the habits cause the views. Our own numbers decide. Most of the 18 use music: we do not, by the owner's rule. None of the 18 had a clean loop (two older ones did), and they ran from 16 seconds to over 2 minutes, which is why loop and length are tests.
