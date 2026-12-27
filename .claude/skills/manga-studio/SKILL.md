---
name: manga-studio
description: Make finished manga pages, anime-style comic panels and vertical webtoons, from a story idea to lettered pages, with a free image model that runs on this machine (no key, no account, no limit). Keeps each character's face, hair and outfit the same in every panel. Use whenever the user asks for a manga, webtoon, comic, anime panels, a comic page, speech bubbles, "my next page" or a new episode, even if they do not name this skill.
---

# Manga studio

You write the story and check every picture. The scripts do the rest: `draw.py` draws with FLUX.2 klein 4B on the CPU, and `manga.ts` lays out, letters and exports with Panelsmith's code.

The user is on an iPhone and has no computer. Do every step yourself, and send the finished pictures with SendUserFile.

## Free means free
- Draw only with this skill. The Gemini key on this environment bills for images (Google's price page lists image models as "Not available" on the free tier), and ElevenLabs images spend credits. Never use them for panels unless the user asks for that by name.
- FLUX.2 klein **4B** is Apache-2.0, so its pictures may be sold. The 9B version is non-commercial: do not swap it in.

## Steps

1. **Set up**: `.claude/skills/manga-studio/scripts/setup.sh`. It takes about a minute in a new session and returns at once after that. It needs 20 GB of free disk and reaches huggingface.co, download.pytorch.org, pypi.org and registry.npmjs.org.
2. **Write** `manga/<short-title>/story.json` (format below). Read `../webtoon-manga-claude/references/craft.md` first for pacing and dialogue. One idea per panel, at most 8 to 10 words a balloon. For a new episode, copy the character blocks and the `sheets/` folder from the last one, so nobody changes.
3. **Characters**: `scripts/manga.sh sheet manga/<title>` draws a face and a full body for each. Look at both. If one is wrong, fix the words or redraw with `--only Name --seed 21`. Do not go on until the face, hair and outfit are right: every panel copies them.
4. **Panels**: `scripts/manga.sh draw manga/<title>`. Allow about 2 minutes a panel at full size. Run more than 3 panels in the background.
5. **Check every panel** against the sheet: hair, face marks, each part of the outfit, hands, and that nobody appears twice. Redraw the wrong ones: `draw manga/<title> --only 1.3 --seed 55`. If one detail keeps going missing, name it in that panel's `description` too. Old versions are kept in `old/`.
   - **One small thing wrong** in a good picture: `fix manga/<title> --only 1.4 --say "erase the patch on her cheek, leaving clean skin. She is still shouting with her mouth wide open"`. It keeps the pose and background. Say which expression to keep, or the face may go neutral.
   - Do not write "no scar" or "clean cheeks" in a description: naming a thing tends to draw it. If one eye takes the colour of the light, write "both eyes amber".
6. **Head positions**: look at each panel and write `heads` into story.json. Balloons then keep off faces and tails point at mouths.
7. **Finish**: `scripts/manga.sh page manga/<title>` (pages and a PDF), or `scripts/manga.sh webtoon manga/<title>` (strips 1080 px wide). Both take seconds, so words can be changed without redrawing.
8. **Look at the result** at full size: spelling, tails, faces covered, reading order. Then send it, and commit the story folder.

Tell the user honestly what is still off in a picture. Never call a character consistent without having compared the panels.

## story.json

```json
{
  "title": "The Night Courier",
  "style": "manga-bw",
  "styleExtra": "dramatic chiaroscuro lighting, deep solid blacks",
  "direction": "rtl",
  "characters": [{
    "name": "Rei", "role": "courier",
    "hair": "short black bob", "build": "young woman aged 19, slim", "outfit": "dark bomber jacket over a white hoodie",
    "colours": "black hair, navy jacket",
    "mark": "one thick pure white lock in her black hair, and a small bandage across her nose"
  }],
  "pages": [{ "template": "t4-bands", "panels": [{
    "shot": "close-up",
    "description": "Rei looks down at a small box held in both hands.",
    "characters": ["Rei"],
    "camera": "slightly high angle",
    "light": "the only light comes from the box, from below; the background is black",
    "effect": "focus-lines", "effectAt": [0.5, 0.4],
    "heads": { "Rei": [0.3, 0.05, 0.4, 0.4] },
    "bubbles": [{ "kind": "speech", "speaker": "Rei", "text": "Why is it warm?" }]
  }]}]
}
```

- `style`: `manga-bw`, `webtoon-soft`, `western-ink`, `storybook`, `noir`. `styleExtra` adds words to every picture: "anime key visual, cel shading" gives an anime look. Never name a living artist or an existing series.
- `direction`: `rtl` reads like Japanese manga (panel 1 is top right). Leave it out for left to right.
- `mark`: one to three details that make the character recognisable. This matters most for consistency. Simple, high-contrast things hold best.
- `reference` (optional): a picture to base the character on, such as the user's own drawing or a face from another story folder, as a path from this folder.
- `template`: how panels sit on a page. 3 panels: `t3-stack`, `t3-wide-top`, `t3-wide-bottom`. 4: `t4-grid`, `t4-bands`, `t4-triptych`. 5: `t5-top`, `t5-middle`, `t5-stagger`. 6: `t6-grid`, `t6-bands`, `t6-columns`. Left out, one is picked from the shots.
- `shot`: `establishing`, `wide`, `medium`, `close-up`, `extreme-close-up`, `over-shoulder`.
- `bubbles.kind`: `speech`, `thought`, `shout`, `caption`, `sfx`. In reading order. `box` [x, y, w, h], `tail` [x, y] and `size` (pixels) override the automatic choice; all positions are fractions of the panel.
- `heads`: [x, y, w, h] of each head, as fractions of the panel picture.
- `effect`: `focus-lines` (shock, centred on `effectAt`) or `speed-lines` (motion; `effectAt[1]` is the height left clear).
- `screentone`: `true` turns the greys of a `manga-bw` page into printed dots.

**Webtoon**: leave out `direction` and `template`, and give every panel `tall` (`"3:4"`, `"2:3"`, `"9:16"`, `"1:1"`) and `gap` (blank pixels above it, on a strip 2000 wide: 100 is a beat, 400 a long pause). `background` is the colour between panels.

## Camera and light words that work
- Camera: low angle, high angle, bird's eye view, tilted dutch angle, over the shoulder, strong foreshortening, wide lens.
- Light: rim light from behind, light from below, hard side light with half the face in shadow, silhouette against lightning, single lamp in a black room. Give one light source per panel.

## Limits
- Letters are Latin only (Comic Neue and Bangers fonts). For other scripts use `../webtoon-manga-claude/scripts/letter.py`.
- Each character adds two reference pictures, so panels with two people take longer. Not tested with three.
- Signs and logos inside the art come out garbled. Ask for none.
- Each new session downloads the model again (about 15 GB). Hugging Face warns that heavy downloads without a login may be slowed or blocked. If setup.sh fails with 429 or 403 from huggingface.co: the user makes a free Hugging Face account and a "Read" token, then saves it through `request_credential` (host `huggingface.co`, bearer). Never put the token in the repo or the chat. This route is not tested yet. Making several pages in one session avoids repeat downloads.
