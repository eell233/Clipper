"""Word-by-word pop-in captions in the upper-middle safe area."""
import math
from PIL import ImageDraw
from engine import W, H, SS, INK, font, back_out, clamp
from timeline import VO, WORDS, MANUAL

CAP_Y = 430           # caption centre (frame px); top 10% (192 px) stays clear
MAX_W = 940
BASE = 110
STYLE = {
    "n": dict(size=BASE, fill=(255, 255, 255), label=None),
    "girl": dict(size=BASE, fill=(255, 255, 255), label=("HER", (255, 150, 190))),
    "chad": dict(size=BASE, fill=(255, 255, 255), label=("CHAD", (255, 220, 110))),
    "me": dict(size=BASE, fill=(255, 255, 255), label=("ME", (150, 220, 255))),
    "sfx": dict(size=120, fill=(255, 226, 80), label=None),
    "end": dict(size=150, fill=(255, 255, 255), label=None),
}


def build_chunks():
    chunks = []  # dict(words=[(text, t)], start, end, style)
    for clip, s0, s1, dst, text, style in VO:
        words = [w for w in WORDS[clip] if w[0] >= s0 - 0.02 and w[0] < s1]
        groups = [g.split() for g in text.split("|")]
        n = sum(len(g) for g in groups)
        assert n == len(words), (text, n, len(words), [w[2] for w in words])
        i = 0
        seg_end = dst + (s1 - s0)
        local = []
        for g in groups:
            ws = []
            for tok in g:
                ws.append((tok, dst + words[i][0] - s0))
                i += 1
            local.append(ws)
        for j, ws in enumerate(local):
            end = local[j + 1][0][1] if j + 1 < len(local) else seg_end + 0.25
            chunks.append(dict(words=ws, start=ws[0][1], end=end, style=style))
    for text, times, end, style, _voice in MANUAL:
        groups = [g.split() for g in text.split("|")]
        i = 0
        local = []
        for g in groups:
            ws = []
            for tok in g:
                ws.append((tok, times[min(i, len(times) - 1)]))
                i += 1
            local.append(ws)
        for j, ws in enumerate(local):
            e = local[j + 1][0][1] if j + 1 < len(local) else end
            chunks.append(dict(words=ws, start=ws[0][1], end=e, style=style))
    chunks.sort(key=lambda c: c["start"])
    # never overlap: a chunk ends when the next begins
    for a, b in zip(chunks, chunks[1:]):
        a["end"] = min(a["end"], b["start"])
    return chunks


CHUNKS = build_chunks()


def manual_word_times():
    """word start times for in-scene blip lines, used by the audio blip voice."""
    out = []
    for text, times, end, style, voice in MANUAL:
        if voice == "me":
            toks = text.replace("|", " ").split()
            for k, tok in enumerate(toks):
                t0 = times[min(k, len(times) - 1)]
                t1 = times[k + 1] if k + 1 < len(times) else end - 0.2
                out.append((tok, t0, max(t0 + 0.12, t1 - 0.05)))
    return out


def _layout(words, size):
    f = font(size * SS)
    space = f.getlength(" ")
    lines, cur, cw = [], [], 0
    for w in words:
        wl = f.getlength(w)
        if cur and cw + space + wl > MAX_W * SS:
            lines.append(cur)
            cur, cw = [], 0
        cur.append((w, wl))
        cw += wl + (space if len(cur) > 1 else 0)
    if cur:
        lines.append(cur)
    return lines, space


def draw_captions(img, T):
    d = ImageDraw.Draw(img)
    for ch in CHUNKS:
        if not (ch["start"] <= T < ch["end"]):
            continue
        st = STYLE[ch["style"]]
        size = st["size"]
        texts = [w for w, _ in ch["words"]]
        lines, space = _layout(texts, size)
        lh = size * 1.12 * SS
        y0 = CAP_Y * SS - (len(lines) - 1) * lh / 2
        if ch["style"] == "end":
            y0 = CAP_Y * SS
        k = 0
        if st["label"]:
            lab, col = st["label"]
            lf = font(40 * SS)
            d.text((W * SS / 2, y0 - lh * 0.5 - 34 * SS), lab, font=lf, fill=col, stroke_width=7 * SS // 2,
                   stroke_fill=INK, anchor="mm")
        for li, line in enumerate(lines):
            total = sum(wl for _, wl in line) + space * (len(line) - 1)
            x = W * SS / 2 - total / 2
            y = y0 + li * lh
            for w, wl in line:
                t0 = ch["words"][k][1]
                k += 1
                if T >= t0:
                    a = clamp((T - t0) / 0.16)
                    sc = back_out(a, 3.0) if a < 1 else 1.0
                    sc = max(0.3, sc)
                    fs = size * sc * SS
                    f = font(fs)
                    sw = max(2, int(fs * 0.14))
                    cx = x + wl / 2
                    rot_y = y + (1 - min(1, sc)) * 20 * SS
                    d.text((cx, rot_y), w, font=f, fill=st["fill"], stroke_width=sw, stroke_fill=INK, anchor="mm")
                x += wl + space
