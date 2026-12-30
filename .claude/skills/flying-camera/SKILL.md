---
name: flying-camera
description: The channel's animation style, approved by the owner on 27 December 2026 - long flowing shots with a camera that flies through the scene, paper characters who really act (wind up, snap, settle, react with their faces), dust and debris, and real motion blur. Use for EVERY video made in studio/, daily or by request, and whenever someone asks for livelier, more fluid, more animated or more cinematic movement, or "like the Chicago sample".
---

# Flying camera, acting characters

The owner sent a reel and asked for our own paper art **animated like that**. They approved the result: `studio/samples/chicago-acting` (one 17-second take; `scene.js` is the best example to read). The art style does not change (atlas, vox or a mix); this skill is about **how things move**. It works together with `depth-3d` (the space the camera flies through); read `viral-2d` first (what every video must contain). Tools: `studio/lib/alive.js` and `studio/lib/depth.js`.
Borrow the movement only: never copy the reel's characters, scenes, jokes or look. Everything stays flat paper drawings: never a real 3D engine or solid models. No paid AI video tools.

## What makes it work
1. **Few cuts, long takes.** A shot lasts 4-8 seconds or more and the camera travels from one idea to the next. A 40-second video has about 4-8 shots, not 15. Something new still appears every 1.5-2.5 s, because the camera *finds* it or a character *does* it.
2. **The camera flies with a purpose.** Start close on a face or a hand, pull back past people to reveal the size, whip in to a window, dive through a gap, race along a row, burst out again and rise. It speeds up and slows down; it never drifts at one speed.
3. **Characters act.** Every action has three parts: **wind-up** (lean the other way, crouch; .2-.4 s), **snap** (.05-.13 s, with stretch and blur), **settle** (overshoot, wobble, hat and hands arrive late). Then a **reaction**: eyes, eyebrows, mouth, a look at the viewer.
4. **The story is told by doing.** Each spoken line has an action that shows it without words, with a small joke or surprise where it fits (the guest catches his tea). Fewer labels: only names, dates and numbers that acting cannot show.
5. **Everyone has their own clock.** Offset each person's timing; nobody moves in step unless that is the point. Nobody ever stands frozen: breathe, blink, look around.
6. **Things react to things.** A heavy jolt shakes the camera, raises dust, drops crumbs, scares birds, swings signs.
7. **Motion blur** on fast moves: render with `--smooth`.

## How to build one
1. **Plan the flight before drawing.** For each line: where the camera is, who acts, what they do, how it leads to the next place. Lay the places out in one world (x right, y up, z away; a person is about 170 tall) so the camera can really travel between them. Change of time or country: cut on a fast move, or fly through something (a door, a cloud, a map, smoke).
2. **Camera:** `const CAM = path([[time, x, y, z, horizonY], ...])`, then `fly(CAM, t, shake)`. It flows through the keys and rests only where two keys are equal. Leave resting time (1-2 s) where a face or a word must be read. Put keys on word times from `build/timeline.json`.
3. **World:** add everything to a `D.Stage` with `D.stand` (people, trees), `S1.add(z, ...)` and `D.pj` (buildings, objects), floor and ceiling as strips of `D.poly`. Skip anything nearer than about 130. Copy the clipping idea (`clipIn`) from the sample when flying through an opening.
4. **People:** `actor(c, { ...look, ...pose })`. Ready poses: `heavePose(h)`, `jumpPose(t, t0)`, `walkPose(t*7)`, `runPose(t*15)`, `gaspPose(t, t0)`. Look at `samples/alive-poses` for what they look like. Mix in your own numbers with `key`, `damp` and `pulse`, and write new poses for each story (rowing, digging, sewing, falling). New clothes, hats, hair and props every time, drawn in `prop` and `front`; a nightcap or red hat must not look like Santa's.
   Animals, carts and machines get the same treatment: wind-up, snap, settle, reaction.
5. **Hits:** list the big moments (`SNAP = [...]`), best on the word that names them (there is no music). Use the same list for the action, the camera shake, `dust`, `chip` and the sound effects.
6. **Vox parts:** pages, maps and cards can be flown over, through or into. A cut-out person who must act: draw the `actor`, or make 8-12 `clip` poses and step through them.
7. **Render:** stills first, at the start, middle and end of each action and each fast move. Then `node lib/render.mjs <dir> --smooth`. A 40-second video takes about 7 minutes: run it in the background, one video at a time.

## Check in stills and strips
- Pull 8-12 stills across one second of each main action: can you see wind-up, snap and settle? If the poses look alike, push them further.
- Arms and props do not cover faces; feet stay on the ground they stand on; nobody floats or walks through a wall.
- The subject is big: a face that acts is at least 200 px wide on screen when it matters.
- Nothing important happens during a whip move; captions and faces have time to be read.
- No holes at the edges when the camera is low, close or passing through something.
- Different from yesterday: another route, another first action, other characters.

## When to hold back
Honest size comparisons, exact maps and diagrams rest face-on for a moment (see depth-3d); fly in before and out after. Sad or serious facts get calm acting, no gags.
