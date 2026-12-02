"""Word-by-word TikTok-style captions + 2D overlays (counter, labels, end card), composited with numpy.

Captions: 2-4 words per group, uppercase heavy font, white with a dark outline; the word being spoken is
yellow and pops in scale; big numbers get their own extra-large line. Kept between y=10% and y=80%.
"""
import re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from timing import WORDS, TL, ENDCARD

W, H = 1080, 1920
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FONT2 = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
YELLOW = (255, 226, 60); WHITE = (255, 255, 255); CYAN = (60, 230, 255)
SAFE_TOP, SAFE_BOT = int(H * 0.10), int(H * 0.80)
CAP_Y = 1250          # caption block centre
_fc = {}


def font(size, path=FONT):
    key = (path, int(size))
    if key not in _fc: _fc[key] = ImageFont.truetype(path, int(size))
    return _fc[key]


def is_big(text):
    t = re.sub(r"[^\w,.+]", "", text)
    return bool(re.search(r"\d{3}|MILLION", t))


def build_groups():
    groups = []
    for sc in TL["scenes"]:
        for si, se in enumerate(sc["sentences"]):
            if sc["key"] == "outro" and si == len(sc["sentences"]) - 1:
                continue  # last sentence is rendered as the animated end card
            cur = []
            words = se["words"]
            for i, w in enumerate(words):
                cur.append(w)
                punct = bool(re.search(r"[,.:;!?…”]$", w["text"]))
                nxt_big = i + 1 < len(words) and is_big(words[i + 1]["text"])
                big_in = sum(is_big(x["text"]) for x in cur)
                full = len(cur) >= 3
                last = i == len(words) - 1
                rem = len(words) - i - 1
                if last or full or (punct and len(cur) >= 2):
                    if not last and rem == 1 and len(cur) < 4 :
                        continue  # avoid a dangling single word
                    groups.append(cur); cur = []
            if cur: groups.append(cur)
    # timing: show from first word start to next group's start (or +0.4s after last word)
    out = []
    for gi, g in enumerate(groups):
        t0 = g[0]["start"] - 0.06
        t1 = g[-1]["end"] + 0.45
        if gi + 1 < len(groups): t1 = min(t1, groups[gi + 1][0]["start"] - 0.06)
        out.append(dict(words=g, t0=t0, t1=max(t1, g[-1]["end"])))
    return out


GROUPS = build_groups()


def _ease_pop(x):
    """0..1 -> scale overshoot curve."""
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    return 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2


def _layout(words, sizes):
    """Return list of lines: each line = list of (word, size). Big tokens get their own line."""
    lines, cur, cur_w = [], [], 0
    for w, s in zip(words, sizes):
        txt = w["text"].upper()
        if is_big(w["text"]):
            if cur: lines.append(cur); cur, cur_w = [], 0
            lines.append([(w, s)]); continue
        ww = font(s).getlength(txt + " ")
        if cur and cur_w + ww > 940:
            lines.append(cur); cur, cur_w = [], 0
        cur.append((w, s)); cur_w += ww
    if cur: lines.append(cur)
    return lines


def draw_outlined(draw, xy, text, fnt, fill, stroke=9, anchor="ls", shadow=True):
    x, y = xy
    if shadow:
        draw.text((x + 4, y + 7), text, font=fnt, fill=(0, 0, 0, 150), anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
    draw.text((x, y), text, font=fnt, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(8, 6, 20, 255))


def caption_layer(t, layer, draw):
    g = next((g for g in GROUPS if g["t0"] <= t < g["t1"]), None)
    if g is None: return
    ga = min(1.0, (t - g["t0"]) / 0.10)
    gscale = 0.82 + 0.18 * _ease_pop(min(1, (t - g["t0"]) / 0.16))
    base = 96
    sizes, cols, ys = [], [], []
    for w in g["words"]:
        big = is_big(w["text"])
        s = (168 if len(w["text"]) < 9 else 150) if big else base
        while font(s).getlength(w["text"].upper()) > 900: s -= 4
        active = w["start"] - 0.03 <= t < w["end"] + 0.02 or (w is g["words"][-1] and t >= w["end"])
        spoken = t >= w["start"] - 0.03
        sc = 1.0
        if active:
            k = (t - w["start"]) / 0.14
            sc = 1.0 + 0.16 * np.sin(np.clip(k, 0, 1) * np.pi) + 0.06 * (k > 0)
        sizes.append(s * sc * gscale)
        cols.append(YELLOW if active else (WHITE if spoken or True else WHITE))
    lines = _layout(g["words"], sizes)
    gap = 18
    heights = [max(s for _, s in ln) for ln in lines]
    total = sum(heights) + gap * (len(lines) - 1)
    y = CAP_Y - total / 2
    y = max(SAFE_TOP + 20, min(y, SAFE_BOT - 40 - total))
    alpha = int(255 * ga)
    for ln, hgt in zip(lines, heights):
        widths = [font(s).getlength(w["text"].upper()) for w, s in ln]
        space = 0.28 * base
        lw = sum(widths) + space * (len(ln) - 1)
        x = W / 2 - lw / 2
        baseline = y + hgt * 0.84
        for (w, s), wd in zip(ln, widths):
            i = g["words"].index(w)
            c = cols[i]
            big = is_big(w["text"])
            if big and c == WHITE: c = (255, 255, 255)
            fill = c + (alpha,)
            draw_outlined(draw, (x, baseline), w["text"].upper(), font(s), fill, stroke=12 if big else 9)
            x += wd + space
        y += hgt + gap


def label(draw, x, y, text, size, color=WHITE, alpha=1.0, anchor="ms", fnt=FONT, stroke=7):
    a = int(255 * max(0, min(1, alpha)))
    if a <= 0: return
    y = max(SAFE_TOP + size, min(y, SAFE_BOT - 10))
    draw_outlined(draw, (x, y), text, font(size, fnt), color + (a,), stroke=stroke, anchor=anchor, shadow=True)


_emoji_img = None


def emoji_brain(size):
    global _emoji_img
    if _emoji_img is None:
        f = ImageFont.truetype(EMOJI, 109)
        im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((0, 0), "🧠", font=f, embedded_color=True)
        _emoji_img = im.crop(im.getbbox())
    return _emoji_img.resize((size, int(size * _emoji_img.height / _emoji_img.width)), Image.LANCZOS)


def endcard(t, layer, draw):
    if t < ENDCARD - 0.05: return
    sent = TL["scenes"][-1]["sentences"][-1]
    words = sent["words"]
    k = min(1.0, (t - ENDCARD + 0.05) / 0.25)
    pop = _ease_pop(k)
    lines = [["Follow", "for", "more"], ["mind-blowing"], ["science!"]]
    sizes = [104, 118, 140]
    y = 1020
    for li, ln in enumerate(lines):
        s = sizes[li] * (0.7 + 0.3 * pop)
        ws = [w for w in words if any(w["text"].startswith(x) for x in ln)]
        txts = [w["text"].upper() for w in ws]
        curs = [w["start"] - 0.03 <= t < w["end"] + 0.05 for w in ws]
        while True:   # fit the line (including the popped, highlighted word) inside 920 px
            widths = [font(s * (1.12 if c else 1.0)).getlength(x) for x, c in zip(txts, curs)]
            sp = 0.28 * s
            lw = sum(widths) + sp * (len(txts) - 1) + (180 if li == 2 else 0)
            if lw <= 920: break
            s -= 3
        lw -= (180 if li == 2 else 0)
        x = W / 2 - lw / 2
        if li == 2: x -= 80
        for w, tx, wd in zip(ws, txts, widths):
            active = t >= w["start"] - 0.03
            cur = w["start"] - 0.03 <= t < w["end"] + 0.05
            ss = s * (1.12 if cur else 1.0)
            c = (YELLOW if cur else (CYAN if active else WHITE)) + (int(255 * k),)
            draw_outlined(draw, (x, y + s * 0.84), tx, font(ss), c, stroke=11)
            x += wd + sp
        if li == 2:
            e = emoji_brain(int(150 * (0.7 + 0.3 * pop)))
            layer.alpha_composite(e, (int(x + 10), int(y + s * 0.84 - e.height * 0.85)))
        y += s + 22
    a2 = min(1, (t - ENDCARD - 0.6) / 0.4)
    if a2 > 0:
        label(draw, W / 2, 1490, "Source: Dorkenwald et al., Nature (2024) · FlyWire Consortium", 30, (200, 210, 230), a2, fnt=FONT2, stroke=4)


def compose(img, t, extra=None):
    """img: HxWx3 uint8. extra: list of callables(draw, layer)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if extra:
        for fn in extra: fn(draw, layer)
    caption_layer(t, layer, draw)
    endcard(t, layer, draw)
    arr = np.asarray(layer)
    ys = np.where(arr[:, :, 3].max(1) > 0)[0]
    if len(ys) == 0: return img
    y0, y1 = ys[0], ys[-1] + 1
    a = arr[y0:y1, :, 3:4].astype(np.float32) / 255
    out = img.copy()
    out[y0:y1] = (img[y0:y1] * (1 - a) + arr[y0:y1, :, :3] * a).astype(np.uint8)
    return out


def caption_pop_times():
    return [g["t0"] + 0.04 for g in GROUPS]
