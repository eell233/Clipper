# Lettering

`python3 scripts/letter.py page.png spec.json out.png`

```json
{
  "font": "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
  "balloons": [
    {"box": [0.05, 0.04, 0.5, 0.2], "text": "আজ আমি বাংলা টাইপ শিখব!", "tail": [0.3, 0.4]},
    {"box": [0.45, 0.8, 0.5, 0.14], "text": "Practice makes perfect.", "shape": "caption",
     "font": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "size": 34}
  ]
}
```

- `box` is [x, y, width, height] as fractions of the page (or pixels). `tail` points at the speaker's mouth.
- `shape`: `ellipse` (speech), `rect`, `caption` (yellow narration box), `none` (loose text such as a sound effect).
- `direction`: `rtl` for Arabic and Urdu. Needs Pillow with Raqm so Bangla, Hindi and Arabic shape correctly.
- A font must have the script. Noto Sans Bengali has no Latin letters: give Latin text its own `font` per balloon. The script stops with an error if the text does not fit its box: enlarge the box or shorten the line.
- Look at every lettered page at 100%.
- Japanese and Chinese need a CJK font (for example Noto Sans CJK); vertical text is not supported, use horizontal lines.
