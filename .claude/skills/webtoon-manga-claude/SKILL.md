---
name: webtoon-manga-claude
description: "Helper for manga-studio: script and pacing craft notes, lettering in non-Latin scripts (Bangla, Hindi, Arabic, Japanese, Chinese), webtoon strip stacking and PDF export. For a request to make a manga, webtoon or comic, use manga-studio instead."
license: MIT
compatibility: Needs Python 3 with Pillow. Free image backends need no key; an optional free Hugging Face token or a local Stable Diffusion server improves results.
metadata:
  version: "2.0"
---

# Webtoon and Manga Maker for Claude

> **In this repository, draw with the `manga-studio` skill, not with `scripts/gen_image.py`.** Its free hosted backend takes no character reference and is capped at 768 px. Changed from the original: this note and the description. Source: https://github.com/Ismail-Mirza/webtoon-manga-skills at commit fd9c685 (MIT).

Claude does not draw pixels itself: it writes the script, drives an image tool, **looks at every image**, letters it, and assembles the episode.

## Pick the format (ask once)

- **Webtoon:** a vertical scroll for phones. Tall panels, a pause is blank space, color by default, left to right, 800 px wide strips.
- **Manga:** pages read **right to left**, usually black and white with screentone, 4 to 7 panels a page, 2:3 portrait pages.

Ask in one message, each with a default, then work without asking again: format, story idea, language of the dialogue, reader age, mood, cast size (max 3), length (webtoon 24 panels, manga 8 pages), content rating.

## Workflow

1. **Script** (see `references/craft.md`). Numbered panels (webtoon) or pages with panels (manga). Read the words alone: the story must survive. Show it and wait for a yes.
2. **Style line and character blocks.** Draw each character sheet first, look at it, fix it. Free hosted backends take no reference images, so identity is held by a **character block** (40 to 70 words) pasted verbatim into every prompt, one style line, and nearby seeds. A local server (`a1111`) with a LoRA or IP-Adapter gives real consistency.
3. **Drawings.** `scripts/gen_image.py`: backend `pollinations` (hosted FLUX, no key, one request at a time), `hf` (free `HF_TOKEN`), `a1111` (local Forge/A1111/SD.Next). Webtoon: one tall panel per image (`--width 768 --height 1088`). Manga: one panel per image, or a whole page (`--width 768 --height 1152`) and check the layout. Generate `--count 3`, view them all with the file-read tool, keep the best. A flaw traces to one clause: replace that clause. Keep the `.json` seed file beside each image.
4. **Lettering** with `scripts/letter.py` (`references/lettering.md`): exact text in any script (Bangla, Hindi, Arabic, Urdu, Japanese, Chinese), balloons, captions, sound effects; right-to-left supported. Ask for art with no text and calm space for balloons.
5. **Assemble.** Webtoon: `scripts/stack_strips.py` stacks panels into tall JPEG strips. Manga: keep pages as images. `scripts/make_pdf.py` joins either into a reading PDF.
6. **Deliver** (`references/delivery.md`): files in order, alt texts, title, summary, language, format and reading direction.

Example:

```bash
python3 scripts/gen_image.py --prompt-file p01.txt --out work/p01.png --width 768 --height 1088 --count 3
python3 scripts/letter.py work/p01-2.png work/p01.balloons.json pages/001.png
python3 scripts/stack_strips.py --out strips pages/*.png     # webtoon only
python3 scripts/make_pdf.py --out episode.pdf pages/*.png
```

## Rules

- Never type the words into the image prompt: lettering is added with `scripts/letter.py`. Put "no text, no letters, no speech bubbles" in every art prompt.
- Never edit one image into the next. Redraw a flawed drawing from its prompt.
- One backend and model for the whole episode.
- Free endpoints are rate limited and change: on a 429 or 402 wait a minute, never run requests in parallel.
- The free hosted backend may return smaller images than asked, so plan for screens, not print.
- Alt text describes each picture for someone who cannot see it.
- The user must have the right to the pictures: no real people, no copyrighted characters, no living artist's name as the style.
