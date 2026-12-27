---
name: depth-3d
description: Give the channel's flat paper-cut animations the illusion of 3D depth (camera moving through layers, near things big and fast, folded-paper ships, tilted maps, thick cut-outs, roads to the horizon, blur by distance). Use for EVERY video made in studio/, daily or by request, and whenever someone asks for depth, perspective, parallax, 3D or a more cinematic look.
---

# Depth: fake 3D for paper art

The owner saw a five-second test (`studio/samples/ships-depth`) and asked for this look in all videos from 24 December 2026 on.
It applies to both daily styles (atlas, vox). The toon style is paused by the owner: do not use it. Everything stays a flat drawing: never use a real 3D engine or solid 3D models (the owner turned that down on 25 December 2026). **The camera, distance and thickness make the 3D.** The tools are in `studio/lib/depth.js` (`import * as D from '../../lib/depth.js'`).

How things and people move in that space: see the `flying-camera` skill, also used in every video.

Depth is the default. Stay flat only in a shot, or rarely a whole video, where flat truly tells it better (see the end), and say so in `look`.

## What made the approved shot work
A camera glided past a hill while a galley was hauled over it. Copy these ideas, not the scene:
1. **The camera never stops.** A slow slide plus a push in, eased, with a small hand-held sway. Without camera movement there is no depth.
2. **Near slides fast, far barely moves.** A soldier right by the lens crossed the screen in two seconds; the moon hardly moved.
3. **Size grows with nearness.** The crew walked toward the viewer on a rope: tiny by the ship, huge at the front. One line of people, ropes, trucks or torches running from far to near is the strongest cue there is.
4. **The hero object has volume.** The ship was a folded-paper hull made of small faces, each lit by the angle it has to the sun, with crew standing inside: rail behind them, rail in front.
5. **Things overlap** in true order: far to near, every time.
6. **Focus.** Sharp subject, soft far background, very soft things by the lens.
7. **Air.** Far layers are paler and closer to the sky colour; specks of dust or snow float at every distance.
8. **Ground contact.** Every standing thing has a soft shadow at its feet, on the ground it stands on.

## Tool 1: layers (use in every scene)
Draw each layer in normal screen coordinates; `z` says how far away it is. Subject 0, crowd 300-500, buildings 900-1500, hills 2000, sky 4000-5000, foreground -430.
```js
const m = easeIO(prog(a, -.6, dur + .5)), [sx, sy] = D.sway(a);          // a = time inside the scene
D.view({ x: lerp(-75, 75, m) + sx, y: sy, z: lerp(-100, 140, m) });       // slide + push in
D.layer(c, 5000, c => sky(c),    { over: 1.12, soft: 0 });
D.layer(c, 1500, c => town(c),   { over: 1.18 });
D.layer(c, 0,    c => hero(c),   { soft: 0 });
D.layer(c, -430, c => leaves(c), { soft: 7 });                            // blurred, at a corner or along the bottom
```
- `over` enlarges a layer so its edge never shows. Anything with an edge (sea, hills, ground, walls) needs 1.12-1.3; the more the camera pulls back or slides, the more.
- `D.at3(x, y, z)` gives where a point in a layer lands: use it to keep faces, labels and arrows attached.
- Cards, stamps, captions and numbers go on last, **outside** the layers, so they stay sharp and still.
- Slides of 60-95 px suit pictures; 20-45 px when wide things must stay in frame.
- Split old one-piece drawings: sky, far hills, near hills, people behind, subject, something in front.

## Tool 2: pictures turned in space
Maps, posters, phones, cards, boards. Draw the picture on `D.canvas(w, h)` made once in `setup`, then:
```js
const o = { x: 540, y: 880, w: 1080, h: 1500, pitch: .6, s: 1.3, step: 3, f: 1900 };   // pitch lays it back like a table; or yaw turns it
const P = D.tilt(c, mapCanvas, o);          // P(u, v, lift) -> [x, y, scale] on screen
```
- Use `P` to stand trees, cities, pins, ships and trains **upright on the map** (scale by the third value, shadow at lift 0), and to fly dust, planes or clouds above it with `lift` and a shadow below.
- `D.slab(c, shape, sideColour, tall, o)` makes a cut-out with real thickness (countries, "?", icons). `from` floats it.
- Hide the far edge of a map with a fade into the background colour.
- Let the angle change slowly during the shot; that movement is the 3D.

## Tool 3: a true world (one or two hero shots per video)
`setCam(x, y, z, [target], screenX, screenY)` keeps the target at that spot while the camera moves. Units: a person is about 170 tall.
`Stage` sorts far to near; add with `stand` (flat drawing at a world point), `ground`, `rope`, `box`, `motes`, or `st.add(z, c => ...)` with `D.pj([x, y, z])`; then `st.draw(c)`. Finish with `D.vignette`.
Good for: a road or row vanishing at the horizon, an army, a huge number shown as real objects, a ship, a street, a descent.
Folded objects: list the corner points, make faces, sort them, colour each with `D.lit(D.norm(a, b, c))`.

## Examples to open (learn from them, never reuse a scene)
`studio/samples/shark-toon` (toon: camera sliding past rows of a crowd, a floor running back, plants by the lens). In `studio/videos/`: `2026-12-24-map-stretch` (turned wall map, thick countries, spinning phone) · `2026-12-24-ships-over-land` with `world.js` (folded ship, log road, table map with pop-up city, harbor descent) · `2026-12-24-desert-feeds-jungle` (trucks to the horizon, dust over a map, trees popping up) · `2026-12-24-longest-marathon` (stopwatch, night harbor, swinging poster, scoreboard).

## Vary it
Each day's four videos should not share the same move. Rotate: slide past, push in, pull back to reveal, rise over the ground, descend, circle a turned object, look down on a table, follow a runner. Change what is in the foreground: leaves, helmets, candles, reeds, rope, grass, books.

## Check in stills (start, middle and end of every scene)
- Nothing important cropped: the camera moves, so a label that fits at the start may be cut at the end.
- No layer edges: a straight line at the side or bottom of a sea, hill or road means raise `over`; foreground plants must run past the bottom of the screen.
- Foreground pieces never cover captions, faces, labels or the thing being talked about.
- Nothing floats: feet and hulls touch their ground or water. Camera above the ground, never inside a hill.
- Heads and masts stay inside y 170-1400.
- **Pull two stills one second apart: near things must have moved clearly more than far things.** If not, it is still flat.

## Speed
- Blur a whole layer once (`layer` and `blur` do). Never set `filter` or a big shadow on each stroke in a loop.
- Build pictures in `setup`; draw a turned picture once and stack whole images (`slab` does).
- Aim under 1 s per still. Never run two full renders at once.

## When flat is better
- **Honest comparisons.** Never let distance or tilt change a size, length or area being compared: put both things in the same layer, face on. Say or show sizes only from the flat view.
- Exact diagrams, timelines and small text: face on, with depth only behind and in front.
- Handmade printed looks where the flatness is the joke or the period.
Even then, keep a slow camera, shadows and one foreground layer.
