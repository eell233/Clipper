"""Draws every frame of the "2011 Jupiter Incident" short with Pillow + numpy.

    python video.py OUT.mp4            # render all 1800 frames, pipe to ffmpeg (video only)
    python video.py --stills DIR t...  # write PNG stills at the given times (seconds)
"""
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

from timeline import (W, H, FPS, NF, CAPTIONS, TYPE_CPS, MONTAGE, GLITCHES, ALARM_START,
                      ALARM_END, ALARM_PERIOD, QUESO_STEP, QUESO_RUN, POOF_TIMES, GREEN, AMBER,
                      TOTAL, NF_TOTAL, FLASH, SHIFT, FLASH_CAPTIONS, FLASH_GLITCHES)
import json

HERE = os.path.dirname(os.path.abspath(__file__))
TIMINGS_PATH = os.path.join(HERE, "..", "output", "voices", "timings.json")
TIMINGS = json.load(open(TIMINGS_PATH)) if os.path.exists(TIMINGS_PATH) else []
TAGS = {}         # per frame: character key -> name-tag box
HEADS = {}        # per frame: character key -> head box (for speech bubbles)
NOW = [0.0]       # per frame: time on the NEW (83 s) timeline


SPEAKING_KEYS = [set()]


def speaking_now():
    return {ln["speaker"].replace("_kid", "") for ln in TIMINGS
            if ln["speaker"] != "narrator" and ln["start"] <= NOW[0] < ln["end"]}

MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OL = (17, 17, 22)  # chunky outline colour


@lru_cache(maxsize=None)
def font(path, size):
    return ImageFont.truetype(path, int(size))


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


def hrand(*k):
    """Deterministic hash -> [0,1)."""
    h = 2166136261
    for v in k:
        h = (h ^ (int(v * 1000) & 0xFFFFFFFF)) * 16777619 & 0xFFFFFFFF
        h ^= h >> 13
    return (h % 100000) / 100000.0


def R(d, x0, y0, x1, y1, fill, ol=OL, w=5):
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    d.rectangle([x0, y0, x1, y1], fill=fill, outline=ol, width=w if ol else 0)


def text_c(d, xy, s, fnt, fill, stroke=0, sfill=(0, 0, 0), anchor="mm"):
    d.text(xy, s, font=fnt, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sfill)


# ----------------------------------------------------------------------------- characters
CHARS = {
    "queso": dict(tag="CASEOH (QUESO)", patch="QUESO", skin=(141, 92, 62), hair=(34, 24, 20),
                  hair_style="short", accent=(255, 140, 30), shirt=(250, 140, 40), scale=1.22, wide=1.8, cheese=True,
                  tagcol=(255, 205, 50)),
    "joe": dict(tag="JOE BARTOLOZZI", patch="JOE", skin=(240, 200, 166), hair=(112, 72, 40),
                hair_style="messy", accent=(40, 110, 235), shirt=(60, 120, 230), scale=1.0, wide=1.0),
    "speed": dict(tag="ISHOWSPEED", patch="SPEED", skin=(120, 76, 50), hair=(22, 16, 14),
                  hair_style="flat", accent=(225, 30, 45), shirt=(215, 25, 40), scale=0.98, wide=0.95),
    "kreek": dict(tag="KREEKCRAFT", patch="KREEK", skin=(244, 208, 178), hair=(66, 44, 28),
                  hair_style="side", accent=(40, 185, 85), shirt=(40, 175, 80), scale=1.0, wide=1.0),
    "mateo": dict(tag="MATEO O ALGO", patch="MATEO", skin=(214, 162, 120), hair=(26, 20, 18),
                  hair_style="curly", accent=(150, 75, 210), shirt=(150, 80, 210), scale=0.92, wide=0.92, headset=True),
}
SUIT = (232, 236, 243)
SUIT_SH = (196, 202, 214)
BOOT = (68, 72, 82)


def fit_font(text, maxw, start):
    s = start
    while s > 8 and font(SANS, s).getlength(text) > maxw:
        s -= 1
    return font(SANS, s)


def name_tag(d, text, cx, bottom, size=34, col=(255, 255, 255), dim=False, leader_to=None):
    f = font(SANS, size)
    tw = f.getlength(text)
    pw, ph = tw + 30, size + 22
    cx = clamp(cx, 16 + pw / 2, W - 16 - pw / 2)
    x0, y0 = cx - pw / 2, bottom - ph
    bg = (40, 40, 48) if dim else (10, 10, 14)
    fg = (150, 150, 160) if dim else (255, 255, 255)
    oc = (120, 120, 130) if dim else col
    if leader_to is not None:
        d.line([cx, bottom, leader_to[0], leader_to[1]], fill=oc, width=4)
    d.polygon([(cx - 12, bottom - 2), (cx + 12, bottom - 2), (cx, bottom + 12)], fill=oc)
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=10, fill=bg, outline=oc, width=4)
    text_c(d, (cx, y0 + ph / 2 + 1), text, f, fg)
    return (x0, y0, x0 + pw, y0 + ph)


def arm_poly(sx, sy, ang, L, w, side):
    a = math.radians(ang)
    dx, dy = (math.sin(a) * side, math.cos(a))
    px, py = -dy * w / 2, dx * w / 2
    ex, ey = sx + dx * L, sy + dy * L
    return [(sx + px, sy + py), (sx - px, sy - py), (ex - px, ey - py), (ex + px, ey + py)], (ex, ey), (dx, dy)


def draw_char(img, key, x, yf, pose=None, t=0.0):
    """Blocky Roblox-ish astronaut.  yf = feet y.  Returns head box."""
    p = pose or {}
    c = CHARS[key]
    d = ImageDraw.Draw(img)
    s = c["scale"] * p.get("smul", 1.0)
    wf = c["wide"]
    qx, qy = p.get("squash", (1.0, 1.0))
    ow = max(3, round(6 * s))
    bw, bh = 112 * s * wf * qx, 132 * s * qy
    lw, lh = 46 * s * wf ** 0.6 * qx, 86 * s * qy
    hw, hh = 106 * s * wf ** 0.4 * qx, 102 * s * qy
    aw, al = 36 * s * wf ** 0.5 * qx, 116 * s * qy
    bob = p.get("bob", 0.0)
    yb1 = yf - lh + bob
    yb0 = yb1 - bh
    yh1 = yb0 + 10 * s + p.get("head_dy", 0.0)
    yh0 = yh1 - hh
    back = p.get("back", False)
    accent = c["accent"]
    casual = p.get("casual", False)
    suitc = c["shirt"] if casual else SUIT
    legc = (62, 92, 150) if casual else SUIT_SH
    bootc = (235, 235, 240) if casual else BOOT
    glovec = c["skin"] if casual else accent

    # legs
    ph = p.get("walk", None)
    for side in (-1, 1):
        lift = 0.0
        if ph is not None:
            sn = math.sin(ph)
            lift = max(0.0, sn if side < 0 else -sn) * 24 * s
        lx = x + side * bw * 0.24
        R(d, lx - lw / 2, yb1 - 8, lx + lw / 2, yf - lift, legc, w=ow)
        R(d, lx - lw / 2, yf - lift - 24 * s, lx + lw / 2, yf - lift, bootc, w=ow)
    # body
    R(d, x - bw / 2, yb0, x + bw / 2, yb1, suitc, w=ow)
    if not casual:
        R(d, x - bw / 2, yb0 + bh * 0.62, x + bw / 2, yb0 + bh * 0.62 + 17 * s, accent, w=ow)
    if casual and not back:
        if key == "speed":  # red #7 jersey
            R(d, x - bw / 2, yb0, x + bw / 2, yb0 + 12 * s, (255, 255, 255), ol=None)
            text_c(d, (x, yb0 + bh * 0.5), "7", font(SANS, int(64 * s)), (255, 255, 255), stroke=max(2, int(3 * s)), sfill=OL)
        elif key == "kreek":  # hoodie
            d.line([x - 12 * s, yb0 + 4, x - 12 * s, yb0 + 44 * s], fill=(235, 235, 235), width=max(2, int(4 * s)))
            d.line([x + 12 * s, yb0 + 4, x + 12 * s, yb0 + 44 * s], fill=(235, 235, 235), width=max(2, int(4 * s)))
            R(d, x - bw * 0.3, yb0 + bh * 0.62, x + bw * 0.3, yb0 + bh * 0.9, (30, 150, 70), w=max(2, ow - 2))
        elif key == "joe":
            R(d, x - bw / 2, yb0 + bh * 0.4, x + bw / 2, yb0 + bh * 0.5, (255, 255, 255), ol=None)
        elif key == "queso":
            cx0, cy0 = x - bw * 0.17, yb0 + bh * 0.25
            cw, ch = bw * 0.34, 50 * s
            d.polygon([(cx0, cy0 + ch), (cx0 + cw, cy0 + ch), (cx0 + cw, cy0)], fill=(255, 214, 40),
                      outline=(150, 100, 0), width=max(2, round(3 * s)))
    if not back and not casual:
        # name patch (left chest)
        px0, py0 = x - bw * 0.43, yb0 + 28 * s
        pw_, ph_ = bw * 0.42, 28 * s
        R(d, px0, py0, px0 + pw_, py0 + ph_, (255, 255, 255), ol=accent, w=max(2, round(3 * s)))
        f = fit_font(c["patch"], pw_ - 6, int(22 * s))
        text_c(d, (px0 + pw_ / 2, py0 + ph_ / 2 + 1), c["patch"], f, (20, 20, 30))
        if c.get("cheese"):
            cx0, cy0 = x + bw * 0.06, yb0 + 22 * s
            cw, ch = bw * 0.34, 40 * s
            d.polygon([(cx0, cy0 + ch), (cx0 + cw, cy0 + ch), (cx0 + cw, cy0)],
                      fill=(255, 214, 40), outline=(150, 100, 0), width=max(2, round(3 * s)))
            for hx, hy, hs in ((0.72, 0.62, 0.11), (0.86, 0.35, 0.08), (0.5, 0.82, 0.08)):
                q = hs * cw
                R(d, cx0 + cw * hx - q, cy0 + ch * hy - q / 2, cx0 + cw * hx + q * 0.4,
                  cy0 + ch * hy + q / 2, (220, 150, 20), ol=None)
    if key == "speed" and not casual and not back:  # #7 badge
        R(d, x + bw * 0.1, yb0 + 22 * s, x + bw * 0.42, yb0 + 62 * s, (225, 30, 45), w=max(2, round(3 * s)))
        text_c(d, (x + bw * 0.26, yb0 + 43 * s), "7", font(SANS, int(32 * s)), (255, 255, 255))
    # collar ring
    if not casual:
        R(d, x - hw * 0.5, yb0 - 4 * s, x + hw * 0.5, yb0 + 14 * s, (150, 158, 172), w=ow)

    # arms
    hands = {}
    for side, ang in ((-1, p.get("al", 8.0)), (1, p.get("ar", 8.0))):
        sx = x + side * (bw / 2 + aw / 2 - 4 * s)
        sy = yb0 + 16 * s
        poly, (ex, ey), (dx, dy) = arm_poly(sx, sy, ang, al, aw, side)
        d.polygon(poly, fill=suitc, outline=OL, width=ow)
        gpoly, _, _ = arm_poly(sx + dx * al * 0.74, sy + dy * al * 0.74, ang, al * 0.30, aw * 1.08, side)
        d.polygon(gpoly, fill=glovec, outline=OL, width=ow)
        hands[side] = (ex, ey)

    hold = p.get("hold")
    if hold == "radio":
        ex, ey = hands[1]
        rw, rh = 26 * s, 46 * s
        R(d, ex - rw / 2, ey - rh, ex + rw / 2, ey, (30, 30, 36), w=max(2, ow - 2))
        d.line([ex + rw * 0.3, ey - rh, ex + rw * 0.3, ey - rh - 26 * s], fill=OL, width=max(3, ow - 2))
        R(d, ex - rw * 0.3, ey - rh * 0.8, ex + rw * 0.3, ey - rh * 0.55, (120, 255, 140), ol=None)
    elif hold == "tray":
        ty = yb0 + bh * 0.72
        R(d, x - bw * 0.85, ty - 10 * s, x + bw * 0.85, ty + 10 * s, (170, 175, 185), w=max(2, ow - 2))
        R(d, x - bw * 0.6, ty - 34 * s, x - bw * 0.15, ty - 10 * s, (230, 170, 60), w=max(2, ow - 3))
        R(d, x + bw * 0.1, ty - 28 * s, x + bw * 0.5, ty - 10 * s, (90, 180, 80), w=max(2, ow - 3))
    elif hold == "blaster":
        by = yb0 + bh * 0.42 + p.get("blaster_dy", 0.0)
        x0, x1 = x - bw * 0.75, x + bw * 1.25
        R(d, x0, by - 30 * s, x1, by + 30 * s, (250, 130, 30), w=ow)
        R(d, x0 + 20 * s, by - 44 * s, x0 + 110 * s, by - 30 * s, (90, 96, 110), w=ow)
        R(d, x1, by - 16 * s, x1 + 60 * s, by + 16 * s, (90, 96, 110), w=ow)
        R(d, x - bw * 0.1, by + 30 * s, x + bw * 0.15, by + 70 * s, (90, 96, 110), w=ow)
        for k in range(3):
            R(d, x0 + (130 + 40 * k) * s, by - 12 * s, x0 + (150 + 40 * k) * s, by + 12 * s, (255, 230, 80), ol=None)

    # head
    R(d, x - hw / 2, yh0, x + hw / 2, yh1, c["skin"], w=ow)
    hair = c["hair"]
    if back:
        R(d, x - hw / 2, yh0, x + hw / 2, yh1 - hh * 0.22, hair, w=ow)
    else:
        st = c["hair_style"]
        R(d, x - hw / 2, yh0, x + hw / 2, yh0 + hh * 0.22, hair, w=ow)
        if st == "messy":
            for k, hx in enumerate((-0.4, -0.15, 0.1, 0.32)):
                R(d, x + hx * hw, yh0 - (10 + 6 * (k % 2)) * s, x + (hx + 0.2) * hw, yh0 + 8 * s, hair, w=ow)
            R(d, x - hw / 2, yh0, x - hw * 0.34, yh0 + hh * 0.42, hair, w=ow)
        elif st == "flat":
            R(d, x - hw / 2, yh0 - 16 * s, x + hw / 2, yh0 + hh * 0.2, hair, w=ow)
        elif st == "side":
            d.polygon([(x - hw / 2, yh0), (x + hw * 0.2, yh0), (x - hw * 0.2, yh0 + hh * 0.36),
                       (x - hw / 2, yh0 + hh * 0.36)], fill=hair, outline=OL, width=ow)
        elif st == "curly":
            for k in range(5):
                bx = x - hw / 2 + k * hw / 4.2
                R(d, bx, yh0 - 12 * s, bx + hw / 4.6, yh0 + 10 * s, hair, w=ow)
        elif st == "short":
            R(d, x - hw / 2, yh0, x - hw * 0.4, yh0 + hh * 0.38, hair, w=ow)
            R(d, x + hw * 0.4, yh0, x + hw / 2, yh0 + hh * 0.38, hair, w=ow)
        # face
        lx, ly = p.get("look", (0, 0))
        eyes = p.get("eyes", "normal")
        es = 15 * s
        ey_ = yh0 + hh * 0.48
        for side in (-1, 1):
            ex_ = x + side * hw * 0.21
            if eyes == "wide":
                R(d, ex_ - 14 * s, ey_ - 14 * s, ex_ + 14 * s, ey_ + 14 * s, (255, 255, 255), w=max(2, ow - 2))
                R(d, ex_ - 6 * s + lx * 6 * s, ey_ - 6 * s + ly * 6 * s, ex_ + 6 * s + lx * 6 * s,
                  ey_ + 6 * s + ly * 6 * s, OL, ol=None)
            elif eyes == "closed":
                R(d, ex_ - es * 0.7, ey_ - 2 * s, ex_ + es * 0.7, ey_ + 3 * s, OL, ol=None)
            else:
                R(d, ex_ - es / 2 + lx * 5 * s, ey_ - es / 2 + ly * 5 * s, ex_ + es / 2 + lx * 5 * s,
                  ey_ + es / 2 + ly * 5 * s, OL, ol=None)
            brows = p.get("brows")
            if brows:
                by_ = ey_ - 22 * s
                tilt = (7 if brows == "angry" else -7) * s * side
                d.line([ex_ - 12 * s, by_ - tilt, ex_ + 12 * s, by_ + tilt], fill=OL, width=max(3, round(5 * s)))
        mouth = p.get("mouth", "smile")
        if key in SPEAKING_KEYS[0] and not p.get("no_talk"):
            mouth = "open" if (NOW[0] * 9) % 1 < 0.5 else "o"
        my = yh0 + hh * 0.74
        mw = hw * 0.36
        if mouth == "smile":
            R(d, x - mw / 2, my, x + mw / 2, my + 7 * s, OL, ol=None)
            R(d, x - mw / 2 - 7 * s, my - 8 * s, x - mw / 2, my + 2 * s, OL, ol=None)
            R(d, x + mw / 2, my - 8 * s, x + mw / 2 + 7 * s, my + 2 * s, OL, ol=None)
        elif mouth == "open":
            R(d, x - mw / 2, my - 8 * s, x + mw / 2, my + 20 * s, (40, 10, 14), ol=None)
            R(d, x - mw / 3, my + 10 * s, x + mw / 3, my + 20 * s, (220, 70, 80), ol=None)
        elif mouth == "o":
            R(d, x - 8 * s, my - 6 * s, x + 8 * s, my + 12 * s, (40, 10, 14), ol=None)
        elif mouth == "grin":
            R(d, x - mw / 2, my - 4 * s, x + mw / 2, my + 12 * s, (255, 255, 255), w=max(2, round(3 * s)))
        elif mouth == "sad":
            R(d, x - mw / 2, my + 4 * s, x + mw / 2, my + 11 * s, OL, ol=None)
            R(d, x - mw / 2 - 7 * s, my + 8 * s, x - mw / 2, my + 18 * s, OL, ol=None)
            R(d, x + mw / 2, my + 8 * s, x + mw / 2 + 7 * s, my + 18 * s, OL, ol=None)
        else:  # flat
            R(d, x - mw * 0.4, my, x + mw * 0.4, my + 6 * s, OL, ol=None)
        if p.get("sweat"):
            for k in range(2):
                ph_ = (t * 1.3 + k * 0.5) % 1.0
                sx_ = x + (hw * 0.56 if k == 0 else -hw * 0.6)
                sy_ = yh0 + hh * 0.2 + ph_ * hh * 0.6
                R(d, sx_ - 5 * s, sy_, sx_ + 5 * s, sy_ + 13 * s, (120, 200, 255), ol=(40, 90, 160), w=2)
    if c.get("headset"):
        R(d, x - hw * 0.62, yh0 + hh * 0.3, x - hw * 0.46, yh0 + hh * 0.66, (50, 50, 60), w=ow)
        R(d, x + hw * 0.46, yh0 + hh * 0.3, x + hw * 0.62, yh0 + hh * 0.66, (50, 50, 60), w=ow)
        R(d, x - hw * 0.56, yh0 - 10 * s, x + hw * 0.56, yh0 + 2 * s, (50, 50, 60), w=ow)
        if not back:
            d.line([x - hw * 0.5, yh0 + hh * 0.62, x - hw * 0.2, yh0 + hh * 0.8], fill=(50, 50, 60), width=max(3, ow))
    # helmet bubble (astronauts, or kids playing astronaut)
    m = 18 * s
    vb = (x - hw / 2 - m, yh0 - m - (10 * s if c["hair_style"] in ("flat", "curly", "messy") else 0),
          x + hw / 2 + m, yh1 + 6 * s)
    if not casual or p.get("toy_helmet"):
        d.rounded_rectangle(vb, radius=30 * s, outline=(190, 240, 255), width=max(3, round(5 * s)))
        d.line([vb[0] + 14 * s, vb[1] + 30 * s, vb[0] + 14 * s, vb[1] + 62 * s], fill=(255, 255, 255), width=max(3, round(6 * s)))
        d.line([vb[0] + 30 * s, vb[1] + 14 * s, vb[0] + 58 * s, vb[1] + 14 * s], fill=(255, 255, 255), width=max(3, round(6 * s)))
    if img.size == (W, H):
        HEADS[key] = vb
    # floating name tag
    if not p.get("no_tag"):
        lift = p.get("tag_lift", 0)
        bottom = vb[1] - 16 - lift
        tb = name_tag(d, c["tag"], x, bottom, size=p.get("tag_size", int(34 * max(1.0, min(1.25, p.get("smul", 1.0))))), col=c.get("tagcol", (255, 255, 255)),
                      leader_to=(x, vb[1] - 4) if lift else None)
        if img.size == (W, H):
            TAGS[key] = tb
    return vb


# ----------------------------------------------------------------------------- the Keis
@lru_cache(maxsize=64)
def key_sprite(size, blink):
    S = size
    w, h = int(S * 1.25), int(S * 2.55)
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ox, oy = 20, 20
    cx = ox + w / 2
    red, dark = (232, 30, 40), (120, 8, 16)
    ow = max(3, S // 13)
    sw = S * 0.28
    d.rectangle([cx - sw / 2, oy + S - 6, cx + sw / 2, oy + h], fill=red, outline=OL, width=ow)
    d.rectangle([cx + sw / 2 - ow, oy + h - S * 0.62, cx + sw / 2 + S * 0.30, oy + h - S * 0.44], fill=red, outline=OL, width=ow)
    d.rectangle([cx + sw / 2 - ow, oy + h - S * 0.30, cx + sw / 2 + S * 0.22, oy + h - S * 0.10], fill=red, outline=OL, width=ow)
    d.rounded_rectangle([cx - S / 2, oy, cx + S / 2, oy + S], radius=S * 0.2, fill=red, outline=OL, width=ow)
    d.rectangle([cx - S * 0.36, oy + S * 0.1, cx - S * 0.12, oy + S * 0.18], fill=(255, 120, 120))  # shine
    d.rectangle([cx - S * 0.07, oy + S * 0.08, cx + S * 0.07, oy + S * 0.2], fill=dark)  # key-ring hole
    for side in (-1, 1):
        ex, ey = cx + side * S * 0.2, oy + S * 0.56
        g = S * 0.15
        d.rectangle([ex - g, ey - g * 1.2, ex + g, ey + g * 1.2], fill=(255, 170, 170, 150))
        if blink:
            d.rectangle([ex - g * 0.6, ey - 2, ex + g * 0.6, ey + 4], fill=(255, 255, 255))
        else:
            d.rectangle([ex - g * 0.6, ey - g * 0.8, ex + g * 0.6, ey + g * 0.8], fill=(255, 255, 255))
        bx = ex - side * 0.0
        d.line([bx - S * 0.12, ey - S * 0.2 - side * side * 0 + (-S * 0.05 if side < 0 else S * 0.05) * -1,
                bx + S * 0.12, ey - S * 0.2 + (S * 0.05 if side < 0 else -S * 0.05) * -1], fill=OL, width=ow)
    return im


def draw_key(img, cx, cy, size, t, seed=0.0, angle_amp=12.0):
    size = max(20, int(round(size / 10.0) * 10))
    bob = math.sin(t * 3.1 + seed * 2.3) * size * 0.12
    ang = math.sin(t * 4.3 + seed * 1.7) * angle_amp
    blink = ((t * 0.6 + seed * 0.37) % 2.7) < 0.12
    sp = key_sprite(size, blink).rotate(ang, resample=Image.BICUBIC, expand=True)
    img.paste(sp, (int(cx - sp.width / 2), int(cy + bob - sp.height / 2)), sp)
    return (cx, cy + bob)


# ----------------------------------------------------------------------------- backgrounds
def gradient(top, bot, h=H, w=W):
    tt = np.linspace(0, 1, h)[:, None]
    a = np.array(top)[None, :] * (1 - tt) + np.array(bot)[None, :] * tt
    arr = np.repeat(a[:, None, :], w, axis=1).astype(np.uint8)
    return Image.fromarray(arr)


rng0 = np.random.default_rng(7)
STARS = [(int(rng0.integers(0, W)), int(rng0.integers(0, H)), int(rng0.choice([4, 6, 8, 10])),
          float(rng0.random() * 6.28)) for _ in range(170)]


def draw_stars(d, t, scroll=0.0, ymax=H):
    for (x, y, s, ph) in STARS:
        yy = (y + scroll * (0.5 + s / 20)) % H
        if yy > ymax:
            continue
        b = int(170 + 85 * math.sin(t * 2.0 + ph))
        d.rectangle([x, yy, x + s, yy + s], fill=(b, b, min(255, b + 20)))


@lru_cache(maxsize=1)
def bg_space():
    return gradient((4, 8, 28), (18, 36, 86))


@lru_cache(maxsize=1)
def bg_pad():
    img = gradient((8, 12, 40), (70, 50, 110), h=H)
    d = ImageDraw.Draw(img)
    for (x, y, s, ph) in STARS:
        if y < 1150:
            d.rectangle([x, y, x + s, y + s], fill=(220, 220, 240))
    # distant hills
    for k in range(14):
        x0 = k * 90 - 20
        hh = 40 + 50 * hrand(k, 3)
        R(d, x0, 1440 - hh, x0 + 110, 1500, (34, 30, 64), ol=None)
    # control tower (right)
    R(d, 790, 820, 950, 1500, (120, 128, 140))
    for row in range(8):
        for col in range(2):
            R(d, 812 + col * 74, 960 + row * 62, 856 + col * 74, 996 + row * 62, (255, 220, 120), w=3)
    R(d, 740, 700, 1000, 830, (150, 158, 170))
    R(d, 756, 724, 984, 790, (70, 170, 255), w=4)
    for k in range(4):
        d.line([756 + k * 57, 724, 756 + k * 57, 790], fill=OL, width=4)
    R(d, 740, 640, 1000, 700, (30, 60, 140))
    text_c(d, (870, 671), "MISSION CONTROL", font(SANS, 26), (255, 255, 255))
    R(d, 860, 560, 876, 640, (90, 96, 110))
    d.polygon([(820, 540), (920, 540), (900, 575), (840, 575)], fill=(200, 205, 215), outline=OL, width=5)
    # gantry (red lattice) right of rocket
    gx0, gx1 = 440, 500
    R(d, gx0, 640, gx1, 1500, None, ol=(190, 40, 40), w=8)
    for y in range(640, 1500, 60):
        d.line([gx0, y, gx1, y + 60], fill=(190, 40, 40), width=6)
        d.line([gx1, y, gx0, y + 60], fill=(190, 40, 40), width=6)
    # ground
    R(d, -10, 1500, W + 10, H + 10, (92, 96, 104), ol=None)
    for k in range(0, W, 80):
        d.polygon([(k, 1500), (k + 40, 1500), (k + 20, 1520), (k - 20, 1520)], fill=(240, 200, 40))
    R(d, -10, 1520, W + 10, 1528, (60, 62, 70), ol=None)
    for k in range(6):
        R(d, k * 200 - 40, 1600 + 60 * (k % 2), k * 200 + 60, 1608 + 60 * (k % 2), (110, 114, 122), ol=None)
    return img


def panel_wall(d, x_off=0.0, y0=520, y1=1640, base=(112, 118, 128)):
    R(d, -10, y0, W + 10, y1, base, ol=None)
    tile = 180
    start = -((x_off % tile) + tile)
    x = start
    while x < W + tile:
        for y in range(y0, y1, tile):
            R(d, x + 4, y + 4, x + tile - 4, y + tile - 4, (126, 132, 142), ol=(80, 86, 96), w=4)
            for rx, ry in ((14, 14), (tile - 22, 14), (14, tile - 22), (tile - 22, tile - 22)):
                R(d, x + rx, y + ry, x + rx + 8, y + ry + 8, (90, 96, 106), ol=None)
        x += tile
    # ceiling + floor
    R(d, -10, 0, W + 10, y0, (58, 62, 70), ol=None)
    R(d, -10, y0 - 24, W + 10, y0, (40, 42, 48), ol=None)
    R(d, -10, y1, W + 10, H + 10, (70, 72, 80), ol=None)
    for k in range(-1, 8):
        xx = k * 160 - (x_off * 1.3) % 160
        R(d, xx, y1 + 20, xx + 120, y1 + 34, (95, 98, 108), ol=None)
    R(d, -10, y1, W + 10, y1 + 10, (240, 200, 40), ol=None)


@lru_cache(maxsize=4)
def bg_interior(kind):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    panel_wall(d)
    if kind == "armory":
        R(d, 360, 820, 720, 1640, (70, 74, 84), w=6)
        for k in range(10):
            y = 820 + k * 82
            d.polygon([(360, y), (380, y), (380, y + 40), (360, y + 60)], fill=(240, 200, 40))
            d.polygon([(700, y), (720, y), (720, y + 60), (700, y + 40)], fill=(240, 200, 40))
        R(d, 400, 900, 680, 1600, (96, 100, 112), w=5)
        d.line([540, 900, 540, 1600], fill=OL, width=6)
        R(d, 400, 740, 680, 810, (20, 20, 24), ol=(255, 60, 60), w=4)
        text_c(d, (540, 776), "ARMORY", font(MONO, 48), (255, 70, 70))
        for vx in (130, 770):
            R(d, vx, 600, vx + 180, 680, (40, 42, 48), w=5)
            for k in range(5):
                d.line([vx + 15 + k * 36, 608, vx + 15 + k * 36, 672], fill=(100, 104, 114), width=6)
    elif kind == "closet":
        for row in range(4):
            y = 760 + row * 210
            R(d, 120, y + 150, 960, y + 172, (120, 80, 40))
            for k in range(6):
                bx = 150 + k * 135 + int(20 * hrand(row, k))
                bh = 70 + int(60 * hrand(k, row, 2))
                col = [(200, 160, 90), (170, 130, 70), (80, 140, 90), (200, 70, 60)][(row + k) % 4]
                R(d, bx, y + 150 - bh, bx + 100, y + 150, col, w=4)
        R(d, 380, 640, 700, 710, (20, 20, 24), ol=(240, 200, 40), w=4)
        text_c(d, (540, 676), "SUPPLY", font(MONO, 46), (240, 200, 40))
    elif kind == "camera":
        R(d, 50, 560, 1030, 1270, (36, 38, 44), w=6)
        R(d, 60, 1240, 1020, 1360, (70, 74, 84), w=6)
    elif kind == "pod":
        R(d, 380, 1090, 880, 1660, (88, 92, 102), w=6)
        R(d, 400, 1060, 860, 1100, (240, 200, 40), w=4)
        text_c(d, (630, 1081), "ESCAPE POD", font(MONO, 30), (20, 20, 20))
    return img


# ----------------------------------------------------------------------------- props
def draw_rocket(d, cx, base, s, label="ODYSSEY 9", accent=(220, 40, 40), body=(238, 240, 245)):
    bw, bh = 170 * s, 660 * s
    top = base - bh
    for k, wfac in enumerate((0.86, 0.66, 0.46, 0.26)):
        y1 = top - k * 40 * s
        R(d, cx - bw * wfac / 2, y1 - 42 * s, cx + bw * wfac / 2, y1 + 2, accent, w=max(3, round(6 * s)))
    R(d, cx - bw / 2 - 64 * s, base - 120 * s, cx - bw / 2 + 4, base + 24 * s, accent, w=max(3, round(6 * s)))
    R(d, cx + bw / 2 - 4, base - 120 * s, cx + bw / 2 + 64 * s, base + 24 * s, accent, w=max(3, round(6 * s)))
    R(d, cx - bw * 0.3, base - 4, cx + bw * 0.3, base + 34 * s, (80, 84, 96), w=max(3, round(6 * s)))
    R(d, cx - bw / 2, top, cx + bw / 2, base, body, w=max(3, round(6 * s)))
    R(d, cx - bw / 2, base - 70 * s, cx + bw / 2, base - 40 * s, accent, w=max(3, round(5 * s)))
    R(d, cx - bw / 2, top + 30 * s, cx + bw / 2, top + 50 * s, accent, w=max(3, round(5 * s)))
    R(d, cx - 30 * s, top + 74 * s, cx + 30 * s, top + 134 * s, (120, 210, 255), w=max(3, round(6 * s)))
    f = font(MONO, 36 * s)
    step = 40 * s
    y = top + 190 * s
    for ch in label:
        if ch != " ":
            text_c(d, (cx, y), ch, f, (20, 30, 70))
        y += step


def draw_flame(d, cx, y, s, t, power=1.0):
    bw = 170 * s
    for k, (col, wf, lf) in enumerate((((255, 90, 30), 0.62, 1.0), ((255, 160, 40), 0.44, 0.75), ((255, 240, 140), 0.24, 0.5))):
        L = (180 + 60 * math.sin(t * 40 + k)) * s * lf * power
        w0 = bw * wf
        steps = 4
        for i in range(steps):
            ww = w0 * (1 - i / steps * 0.7)
            R(d, cx - ww / 2, y + L * i / steps, cx + ww / 2, y + L * (i + 1) / steps, col, ol=None)


@lru_cache(maxsize=16)
def planet_sprite(r, kind):
    px = 8
    n = int(2 * r / px)
    pad = n if kind == "ringed" else 0
    yy, xx = np.mgrid[0:n, 0:n + pad].astype(np.float32)
    cx, cy = (n + pad) / 2, n / 2
    dx, dy = (xx - cx) / (n / 2), (yy - cy) / (n / 2)
    rr = np.sqrt(dx * dx + dy * dy)
    rgba = np.zeros((n, n + pad, 4), np.uint8)
    inside = rr <= 1.0
    if kind == "jupiter":
        cols = np.array([(200, 140, 96), (236, 210, 166), (172, 106, 68), (242, 224, 188), (190, 128, 84),
                         (228, 192, 142), (158, 98, 62), (238, 216, 176), (205, 150, 104)], np.float32)
        band = ((dy + 1) * 6.5 + 0.18 * np.sin(dx * 7 + dy * 3)).astype(int) % len(cols)
        col = cols[band]
        spot = ((dx - 0.3) / 0.22) ** 2 + ((dy - 0.32) / 0.12) ** 2 <= 1
        col[spot] = (196, 72, 52)
    elif kind == "mars":
        col = np.zeros(dx.shape + (3,), np.float32) + (200, 80, 50)
        col[np.sin(dx * 9) * np.cos(dy * 7) > 0.55] = (160, 60, 40)
    elif kind == "europa":
        col = np.zeros(dx.shape + (3,), np.float32) + (226, 214, 190)
        col[np.abs(np.sin(dx * 6 + dy * 9)) < 0.15] = (170, 120, 90)
    elif kind == "ringed":
        col = np.zeros(dx.shape + (3,), np.float32) + (90, 170, 210)
        col[((dy * 5).astype(int) % 2) == 0] = (120, 200, 230)
    else:  # earth-ish
        col = np.zeros(dx.shape + (3,), np.float32) + (50, 110, 200)
        col[np.sin(dx * 5 + 1) * np.cos(dy * 4) > 0.3] = (70, 160, 80)
    shade = np.clip(1.15 - 0.6 * np.clip(dx * 0.7 + dy * 0.4 + 0.3, 0, 2), 0.35, 1.1)[..., None]
    col = np.clip(col * shade, 0, 255)
    rgba[inside, :3] = col[inside].astype(np.uint8)
    rgba[inside, 3] = 255
    edge = inside & (rr > 1.0 - 1.6 / (n / 2))
    rgba[edge, :3] = OL
    if kind == "ringed":
        rx = dx / 1.9
        ry = dy / 0.42
        er = np.sqrt(rx * rx + ry * ry)
        ring = (er > 0.72) & (er < 0.98) & ((dy > 0) | ~inside)
        rgba[ring] = (230, 210, 150, 255)
    im = Image.fromarray(rgba, "RGBA")
    return im.resize((im.width * px, im.height * px), Image.NEAREST)


def paste_c(img, sp, cx, cy):
    img.paste(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)), sp)


def draw_poof(d, cx, cy, u):
    if u < 0 or u > 1:
        return
    for k in range(10):
        a = k / 10 * 6.283 + 0.3
        rr = 30 + 190 * smooth(u)
        sz = 90 * (1 - u * 0.7)
        px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.8
        g = int(255 - 60 * u)
        R(d, px - sz / 2, py - sz / 2, px + sz / 2, py + sz / 2, (g, g, g), ol=(120, 120, 130), w=4)
    sz = 140 * (1 - u)
    if sz > 4:
        R(d, cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2, (255, 255, 255), ol=None)
    if u < 0.85:
        sc = 1.0 + 0.4 * math.sin(min(1, u * 4) * math.pi)
        text_c(d, (cx, cy - 240), "POOF!", font(SANS, int(96 * sc)), (255, 230, 60), stroke=9, sfill=OL)


def comic(d, s, cx, cy, size, col=(255, 230, 60)):
    text_c(d, (cx, cy), s, font(SANS, int(size)), col, stroke=max(6, int(size / 10)), sfill=OL)


def red_tint(img, strength):
    if strength <= 0:
        return img
    g = int(255 * (1 - 0.42 * strength))
    return ImageChops.multiply(img, Image.new("RGB", img.size, (255, g, g)))


def darken(img, k):
    v = int(255 * k)
    return ImageChops.multiply(img, Image.new("RGB", img.size, (v, v, v)))


def alarm_pulse(t):
    if not (ALARM_START <= t < ALARM_END):
        return 0.0
    ph = ((t - ALARM_START) % ALARM_PERIOD) / ALARM_PERIOD
    return 0.45 + 0.55 * math.sin(math.pi * min(1, ph / 0.6)) if ph < 0.6 else 0.45


def beacon(d, cx, cy, t):
    a = (t * 6.0) % 6.283
    R(d, cx - 40, cy - 10, cx + 40, cy + 40, (200, 20, 20), w=5)
    sx = math.cos(a)
    if abs(sx) > 0.15:
        L = 520 * sx
        d.polygon([(cx, cy + 15), (cx + L, cy - 10), (cx + L, cy + 90)], fill=(255, 70, 60))
    R(d, cx - 28, cy, cx + 28, cy + 30, (255, 120, 100), ol=None)


# ----------------------------------------------------------------------------- captions
def wrap(text, fnt, maxw):
    lines, cur = [], ""
    for wd in text.split(" "):
        test = (cur + " " + wd).strip()
        if fnt.getlength(test) <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = wd
    lines.append(cur)
    return lines


def caption_panel(img, lines, shown=None, t=0.0, size=70, y0=230, cursor=True):
    """lines: list of (text, colour).  shown: number of characters revealed (typewriter)."""
    d = ImageDraw.Draw(img)
    f = font(MONO, size)
    lh = int(size * 1.18)
    pad = 26
    hgt = lh * len(lines) + pad * 2
    R(d, 36, y0, W - 36, y0 + hgt, (6, 12, 10), ol=(90, 200, 110), w=4)
    R(d, 36, y0 - 34, 236, y0, (90, 200, 110), ol=None)
    text_c(d, (52, y0 - 17), "■ LOG", font(MONO, 26), (6, 12, 10), anchor="lm")
    remaining = 10 ** 9 if shown is None else shown
    last = None
    for i, (txt, col) in enumerate(lines):
        part = txt[:max(0, remaining)]
        remaining -= len(txt) + 1
        y = y0 + pad + i * lh + lh / 2
        if part:
            d.text((60, y), part, font=f, fill=col, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0))
            last = (60 + f.getlength(part), y, col)
        elif last is None or (shown is not None and remaining + len(txt) + 1 > 0 and not part):
            if last is None:
                last = (60, y, col)
    if cursor and last is not None and (t * 2.5) % 1.0 < 0.6:
        x, y, col = last
        R(d, x + 8, y - size * 0.42, x + 8 + size * 0.5, y + size * 0.42, col, ol=None)


def typed_caption(img, t):
    for (st, en, text, col) in CAPTIONS:
        if st <= t < en:
            f = font(MONO, 70)
            lines = [(ln, col) for ln in wrap(text, f, W - 150)]
            caption_panel(img, lines, shown=int((t - st) * TYPE_CPS) + 1, t=t)
            return


# ----------------------------------------------------------------------------- scenes
CREW_PAD = [("speed", 115, 0), ("joe", 318, 140), ("queso", 540, 0), ("kreek", 765, 140), ("mateo", 962, 0)]


def scene_launch(img, lt, t):
    """0-5s, and the loop tail (lt in [-0.5, 0))."""
    img.paste(bg_pad())
    d = ImageDraw.Draw(img)
    blink = (lt % 1.0) < 0.5
    R(d, 862, 545, 874, 557, (255, 40, 40) if blink else (90, 20, 20), ol=None)
    up = 0.0
    shake = 0.0
    if lt >= 2.4:
        u = (lt - 2.4) / 2.6
        up = (u ** 2) * 1900
        shake = 14 * max(0.0, 1 - (lt - 2.4) / 2.2)
        draw_flame(d, 300, 1534 - up, 1.0, lt, power=1.0 + 0.6 * min(1, u * 3))
        for k in range(12):
            a = k / 12 * 6.283
            rr = 40 + 380 * smooth((lt - 2.4) / 1.6) * (0.6 + 0.4 * hrand(k))
            sz = 110 + 40 * hrand(k, 1)
            sx, sy = 300 + math.cos(a) * rr * 1.3, 1500 + abs(math.sin(a)) * -rr * 0.35
            g = int(200 + 30 * hrand(k, 2))
            R(d, sx - sz / 2, sy - sz / 2, sx + sz / 2, sy + sz / 2, (g, g, g + 8), ol=(140, 140, 150), w=4)
    draw_rocket(d, 300, 1500 - up, 1.0)
    for i, (k, x, lift) in enumerate(CREW_PAD):
        wav = math.sin(lt * 7 + i * 1.3)
        pose = dict(ar=150 + 22 * wav, al=12, mouth="smile", tag_lift=lift)
        if k == "speed":
            pose.update(al=150 + 25 * math.sin(lt * 11), ar=150 + 25 * math.sin(lt * 11 + 3), mouth="open")
        if k == "mateo":
            pose.update(mouth="flat", brows="worried", ar=130 + 15 * wav)
        if lt >= 2.4:
            pose.update(look=(-1, -1), mouth="open" if k != "mateo" else "o")
        draw_char(img, k, x, 1835, pose, lt)
    if lt < 1.2:
        cd = "COUNTDOWN: 3..."
    elif lt < 2.4:
        cd = "COUNTDOWN: 3... 2..."
    else:
        cd = "1... LIFTOFF!"
    return shake, [("2011", AMBER), (cd, GREEN)]


def scene_flight(img, lt, t):
    img.paste(bg_space())
    d = ImageDraw.Draw(img)
    draw_stars(d, t, scroll=lt * 420)
    paste_c(img, planet_sprite(96, "mars"), 820, lerp(-200, 2200, lt / 3.2))
    paste_c(img, planet_sprite(128, "ringed"), 230, lerp(-300, 2300, (lt - 1.0) / 3.6))
    jy = lerp(-760, 600, smooth(lt / 7.0))
    paste_c(img, planet_sprite(560, "jupiter"), 540, jy)
    ang = 0.0
    if lt >= 3.8:
        ex, ey = 900, jy + 690
        paste_c(img, planet_sprite(64, "europa"), ex, ey)
        k = 0.5 + 0.5 * math.sin(t * 10)
        col = (255, int(60 + 80 * k), 60)
        for sx in (-1, 1):
            for sy in (-1, 1):
                d.line([ex + sx * 90, ey + sy * 90, ex + sx * 50, ey + sy * 90], fill=col, width=7)
                d.line([ex + sx * 90, ey + sy * 90, ex + sx * 90, ey + sy * 50], fill=col, width=7)
        text_c(d, (ex, ey + 125), "EUROPA", font(MONO, 40), col, stroke=3, sfill=OL)
        ang = -22 * smooth((lt - 3.8) / 1.2)
    sp = rocket_sprite(0.55, int(t * 20) % 4)
    sp = sp.rotate(ang, resample=Image.BICUBIC, expand=True)
    paste_c(img, sp, 540 + 60 * smooth((lt - 3.8) / 2), 1430)
    return 2.0, None


@lru_cache(maxsize=8)
def rocket_sprite(s, ph):
    im = Image.new("RGBA", (int(320 * s), int(1250 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = im.width / 2
    base = 860 * s
    draw_flame(d, cx, base + 34 * s, s, ph * 0.9, power=1.2)
    draw_rocket(d, cx, base, s)
    return im


MON = [(80 + c * 315, 590 + r * 215) for r in range(3) for c in range(3)]


def draw_monitors(img, d, t, key_on):
    for i, (mx, my) in enumerate(MON):
        R(d, mx, my, mx + 290, my + 195, (28, 30, 36), w=6)
        sx0, sy0, sx1, sy1 = mx + 14, my + 14, mx + 276, my + 172
        flick = 0.85 + 0.15 * hrand(int(t * 15), i)
        g = int(40 * flick)
        R(d, sx0, sy0, sx1, sy1, (10, g + 20, 18), ol=None)
        cxm = (sx0 + sx1) / 2
        for k in range(4):
            d.line([sx0 + k * 30, sy1, cxm - 30 + k * 20, sy0 + 60], fill=(60, 160, 80), width=3)
            d.line([sx1 - k * 30, sy1, cxm + 30 - k * 20, sy0 + 60], fill=(60, 160, 80), width=3)
        for y in range(sy0, sy1, 8):
            d.line([sx0, y, sx1, y], fill=(6, 14, 10), width=2)
        d.text((sx0 + 8, sy0 + 6), f"CAM {i + 1}", font=font(MONO, 22), fill=(150, 255, 160))
        if i == 4 and key_on:
            draw_key(img, cxm, (sy0 + sy1) / 2 + 8, 60, t, 1.0)
            if (t * 2) % 1 < 0.6:
                d.text((sx1 - 70, sy0 + 6), "●", font=font(SANS, 24), fill=(255, 40, 40))
    for k in range(10):
        on = hrand(int(t * 6), k) > 0.4
        col = [(255, 60, 60), (60, 255, 90), (255, 210, 60), (80, 160, 255)][k % 4]
        R(d, 110 + k * 88, 1280, 150 + k * 88, 1312, col if on else (50, 52, 60), w=4)


def draw_chair(d, cx, ang):
    w = max(14, abs(math.cos(ang)) * 170)
    col = (40, 44, 60) if math.cos(ang) > 0 else (60, 66, 84)
    R(d, cx - 10, 1660, cx + 10, 1760, (60, 62, 70))
    R(d, cx - 110, 1760, cx + 110, 1778, (50, 52, 60))
    R(d, cx - w / 2, 1430, cx + w / 2, 1640, col)
    R(d, cx - 120, 1630, cx + 120, 1670, (40, 44, 60))


def scene_camera(img, lt, t):
    img.paste(bg_interior("camera"))
    d = ImageDraw.Draw(img)
    key_on = t >= 13.2
    draw_monitors(img, d, t, key_on)
    spin = 0.0
    if t >= 16.0:
        tt = t - 16.0
        spin = 22 * (1 - math.exp(-tt * 0.8))
    draw_chair(d, 540, spin)
    if t < 16.7:
        x = 540
        pose = dict(look=(0.4, -1), mouth="flat", al=14 + 10 * math.sin(t * 9), ar=14 + 10 * math.sin(t * 9 + 2))
        if t >= 13.6:
            pose = dict(eyes="wide", mouth="open", look=(0, -1), brows="worried",
                        al=125 + 45 * math.sin(t * 15), ar=125 + 45 * math.sin(t * 15 + 3.1))
            x += 6 * math.sin(t * 60)
        if t >= 15.5:
            u = (t - 15.5) / 1.2
            x = 540 + 820 * u ** 1.4
            pose.update(walk=(t - 15.5) * 26, look=(1, 0))
        pose["smul"] = 1.35
        draw_char(img, "speed", x, 1830, pose, t)
    if t >= 17.3:
        u = smooth((t - 17.3) / 1.1)
        x = lerp(-180, 330, u)
        walking = u < 1
        look = (1 if math.sin(t * 5) > 0 else -1, 0)
        pose = dict(look=look, mouth="o" if t >= 18.1 else "flat", brows="worried",
                    walk=(t - 17.3) * 14 if walking else None)
        if t >= 18.1:
            pose.update(ar=150, al=10)
        pose["smul"] = 1.35
        draw_char(img, "joe", x, 1830, pose, t)
    return 0.0, None


def armory_keys(t):
    """Positions of the six Keis during the armory scene."""
    out = []
    for k in range(6):
        st = 23.0 + 0.35 * k
        if t < st:
            continue
        vx = 220 if k % 2 == 0 else 860
        tx = 140 + k * 160
        ty = 900 + 120 * (k % 3)
        u = smooth((t - st) / 1.2)
        x, y = lerp(vx, tx, u), lerp(640, ty, u)
        sz = lerp(30, 90, u)
        if 25.2 <= t < 27.45:
            w = smooth((t - 25.2) / 2.0)
            a = k / 6 * 6.283 + (t - 25.2) * 3.2
            rr = lerp(330, 120, w)
            ox, oy = 820 + math.cos(a) * rr * 1.2, 1430 + math.sin(a) * rr * 1.1
            m = smooth((t - 25.2) / 0.6)
            x, y = lerp(x, ox, m), lerp(y, oy, m)
        elif t >= 27.45:
            a = k / 6 * 6.283 + (27.45 - 25.2) * 3.2
            u2 = smooth((t - 27.45) / 0.8)
            rr = lerp(120, 330, u2)
            x, y = 820 + math.cos(a) * rr * 1.1, lerp(1430 + math.sin(a) * 130, 1050 + math.sin(a) * 200, u2)
        out.append((x, y, sz, k))
    return out


def scene_armory(img, lt, t):
    img.paste(bg_interior("armory"))
    d = ImageDraw.Draw(img)
    if t >= ALARM_START:
        beacon(d, 540, 560, t)
    talking = 20.3 <= t < 22.6
    jit = 4 * math.sin(t * 70)
    pose = dict(hold="radio", ar=140, al=20, eyes="wide", brows="worried", sweat=True,
                mouth=("open" if (t * 8) % 1 < 0.5 else "o") if talking else "o", look=(1, 0))
    if t >= 25.2:
        pose["look"] = (1, 0)
    pose["smul"] = 1.35
    draw_char(img, "mateo", 240 + jit, 1830, pose, t)
    if t < 27.45:
        kp = dict(look=(-1, 0) if t < 23 else (0, -1), mouth="flat" if t < 23 else "o", brows="worried")
        if t >= 25.2:
            kp.update(eyes="wide", mouth="open", al=150 + 20 * math.sin(t * 16), ar=150 + 20 * math.sin(t * 16 + 3))
        kp["smul"] = 1.35
        draw_char(img, "kreek", 820 + (5 * math.sin(t * 50) if t >= 25.2 else 0), 1830, kp, t)
    for (x, y, sz, k) in armory_keys(t):
        draw_key(img, x, y, sz, t, k)
    if 27.45 <= t < 28.4:
        draw_poof(d, 820, 1500, (t - 27.45) / 0.95)
    return (8.0 * max(0, 1 - (t - 27.45) * 3) if t >= 27.45 else 0.0), None


KPOS = [(int(80 + 920 * hrand(i, 11)), int(640 + 1150 * hrand(i, 12)), 60 + int(60 * hrand(i, 13))) for i in range(48)]


def corridor(img, x_off=0.0):
    d = ImageDraw.Draw(img)
    panel_wall(d, x_off)
    for k in range(4):
        lx = (k * 300 - x_off * 1.0) % 1200 - 60
        R(d, lx, 500, lx + 160, 516, (255, 250, 220), ol=None)
    return d


def scene_montage(img, lt, t):
    i = min(9, int(lt))
    u = lt - i
    kind, cap = MONTAGE[i]
    shake = 0.0
    if kind == "closet":
        img.paste(bg_interior("closet"))
        dy = 60 * (1 - smooth(u / 0.5))
        draw_char(img, "joe", 540, 1820, dict(smul=1.35, hold="blaster", al=40, ar=40, blaster_dy=dy, eyes="normal",
                                              brows="angry", mouth="grin", look=(0, 0)), t)
        if u > 0.45:
            comic(ImageDraw.Draw(img), "*CLICK*", 820, 1050, 70)
    elif kind == "multiply":
        corridor(img)
        n = min(48, 2 ** (1 + int(u * 6)))
        for j in range(n):
            x, y, sz = KPOS[j]
            draw_key(img, x, y, sz, t, j)
    elif kind == "flicker":
        corridor(img)
        draw_char(img, "joe", 330, 1830, dict(smul=1.3, hold="blaster", al=40, ar=40, brows="worried", look=(1, -1), mouth="o", sweat=True), t)
        ks = [(760, 1050), (880, 1350), (700, 1500)]
        for j, (x, y) in enumerate(ks):
            draw_key(img, x, y, 90, t, j)
        pat = [1, 0.08, 1, 0.05, 0.05, 0.7, 0.06, 1, 0.08, 0.08, 0.9, 0.05, 1, 0.06, 0.06]
        k = pat[int(u * 15) % len(pat)]
        if k < 0.5:
            dimg = darken(img, k)
            img.paste(dimg)
            d = ImageDraw.Draw(img)
            for j, (x, y) in enumerate(ks):
                for sd in (-1, 1):
                    ex, ey = x + sd * 18, y - 95 + math.sin(t * 3.1 + j * 2.3) * 11
                    R(d, ex - 10, ey - 12, ex + 10, ey + 12, (255, 255, 255), ol=None)
            name_tag(d, CHARS["joe"]["tag"], 330, 1340, size=42)
    elif kind == "joe_radio":
        corridor(img)
        draw_char(img, "joe", 540, 2120, dict(smul=1.75, hold="radio", ar=140, al=15, brows="worried", sweat=True,
                                              mouth="open" if (t * 9) % 1 < 0.5 else "o", look=(1, 0)), t)
        d = ImageDraw.Draw(img)
        for k in range(3):
            x0 = 830 + k * 40
            pts = [(x0 + (12 if j % 2 else -12), 1080 + j * 30) for j in range(8)]
            if hrand(int(t * 20), k) > 0.4:
                d.line(pts, fill=(255, 255, 255), width=5)
    elif kind == "static":
        rng = np.random.default_rng(int(t * 1000))
        sn = rng.integers(0, 255, (H // 6, W // 6), dtype=np.uint8)
        im = Image.fromarray(np.stack([sn] * 3, -1)).resize((W, H), Image.NEAREST)
        img.paste(im)
        d = ImageDraw.Draw(img)
        R(d, 140, 1150, 940, 1330, (0, 0, 0), ol=(255, 255, 255), w=6)
        text_c(d, (540, 1240), "NO SIGNAL", font(MONO, 96), (255, 255, 255))
        shake = 6
    elif kind == "mateo_gone":
        img.paste(bg_interior("armory"))
        d = ImageDraw.Draw(img)
        piv = (250, 690)
        ang = math.radians(28 * math.sin(u * 5.0) * (1 - u * 0.5))
        L = 760
        rx, ry = piv[0] + math.sin(ang) * L, piv[1] + math.cos(ang) * L
        d.line([piv, (rx, ry)], fill=(30, 30, 30), width=6)
        R(d, rx - 30, ry, rx + 30, ry + 96, (30, 30, 36))
        d.line([rx + 12, ry, rx + 12, ry - 50], fill=OL, width=6)
        R(d, rx - 16, ry + 20, rx + 16, ry + 48, (120, 255, 140), ol=None)
        R(d, 180, 1690, 330, 1716, (50, 50, 60))  # headset on the floor
        R(d, 170, 1660, 205, 1716, (50, 50, 60))
        R(d, 305, 1660, 340, 1716, (50, 50, 60))
        name_tag(d, "MATEO O ALGO", 560, 1300, dim=True)
        text_c(d, (560, 1340), "(DISCONNECTED)", font(MONO, 30), (190, 190, 200), stroke=2, sfill=OL)
    elif kind == "swarm":
        corridor(img)
        for j in range(20):
            x, y, sz = KPOS[j]
            draw_key(img, x, y, sz, t, j)
        draw_key(img, 540, 1200, 200 + 520 * smooth(u), t, 3, angle_amp=6)
        shake = 6
    elif kind == "blast":
        corridor(img)
        d = ImageDraw.Draw(img)
        draw_char(img, "joe", 250, 1830, dict(smul=1.3, hold="blaster", al=40, ar=40, brows="angry", mouth="open", look=(1, 0)), t)
        firing = any(0 <= u - st < 0.12 for st in (0.1, 0.4, 0.7))
        for j, (bx, by) in enumerate([(820, 1200), (900, 1450), (760, 950)]):
            dodge = 140 * math.sin(u * 12 + j) if firing else 0
            draw_key(img, bx, by + dodge, 90, t, j + 5)
        if firing:
            y = 1830 - (86 + 132 - 132 * 0.42) * 1.3
            R(d, 560, y - 22, W + 20, y + 22, (255, 250, 160), ol=(255, 160, 40), w=6)
            comic(d, "PEW!", 700, y - 120, 90)
            shake = 7
    elif kind == "joe_gone":
        corridor(img)
        d = ImageDraw.Draw(img)
        if u < 0.55:
            draw_char(img, "joe", 500, 1830, dict(smul=1.3, hold="blaster", al=40, ar=40, eyes="wide", mouth="open", brows="worried", sweat=True), t)
        else:
            R(d, 420, 1760, 720, 1810, (250, 130, 30))
            R(d, 720, 1772, 780, 1798, (90, 96, 110))
        for j in range(6):
            a = j / 6 * 6.283 + u * 4
            draw_key(img, 540 + math.cos(a) * 300, 1450 + math.sin(a) * 260, 90, t, j)
        img.paste(darken(img, 0.45))
        d = ImageDraw.Draw(img)
        draw_poof(d, 540, 1550, (u - 0.55) / 0.45)
    elif kind == "queso_turn":
        corridor(img)
        back = u < 0.35
        pose = dict(smul=1.2, back=back, eyes="wide", mouth="o", brows="worried", sweat=True, look=(-1, 0))
        if 0.33 < u < 0.4:
            pose["squash"] = (0.7, 1.0)
        for j, (bx, by) in enumerate([(120, 1100), (960, 1000), (180, 1500)]):
            ap = smooth((u - 0.2 - j * 0.1) / 0.4)
            if ap > 0:
                draw_key(img, bx, by, 90 * ap, t, j)
        draw_char(img, "queso", 560, 1835, pose, t)
    return shake, [(ln, (255, 220, 120)) for ln in wrap(cap, font(MONO, 70), W - 150)]


def draw_pod(img, d, cx, cy, s, t, with_tag=True):
    r = 120 * s
    R(d, cx - r, cy - r * 0.9, cx + r, cy + r * 0.9, (200, 206, 216), w=max(3, int(6 * s)))
    R(d, cx - r * 0.7, cy - r * 1.2, cx + r * 0.7, cy - r * 0.85, (200, 206, 216), w=max(3, int(6 * s)))
    R(d, cx - r * 0.7, cy + r * 0.85, cx + r * 0.7, cy + r * 1.2, (200, 206, 216), w=max(3, int(6 * s)))
    R(d, cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55, (110, 190, 240), w=max(3, int(6 * s)))
    hs = r * 0.7
    c = CHARS["queso"]
    R(d, cx - hs / 2, cy - hs / 2, cx + hs / 2, cy + hs / 2, c["skin"], w=max(2, int(4 * s)))
    R(d, cx - hs / 2, cy - hs / 2, cx + hs / 2, cy - hs * 0.28, c["hair"], ol=None)
    for sd in (-1, 1):
        R(d, cx + sd * hs * 0.22 - 5 * s, cy - 5 * s, cx + sd * hs * 0.22 + 5 * s, cy + 5 * s, OL, ol=None)
    R(d, cx - 8 * s, cy + hs * 0.18, cx + 8 * s, cy + hs * 0.34, (40, 10, 14), ol=None)
    R(d, cx + r * 0.6, cy - 15 * s, cx + r * 0.95, cy + 15 * s, (255, 214, 40), ol=None)
    if with_tag:
        name_tag(d, c["tag"], cx, cy - r * 1.2 - 18, col=c["tagcol"])
    HEADS["queso"] = (cx - r * 0.6, cy - r * 0.6, cx + r * 0.6, cy + r * 0.6)


def scene_escape(img, lt, t):
    shake = 0.0
    if t < QUESO_RUN[1]:
        rt = t - QUESO_RUN[0]
        off = rt * 280
        d = corridor(img, off)
        for k in range(3):
            sx = 1000 + k * 900 - off * 1.0
            if -400 < sx < W + 400:
                R(d, sx, 720, sx + 360, 800, (20, 120, 50), ol=(255, 255, 255), w=4)
                text_c(d, (sx + 180, 761), "ESCAPE POD →", font(MONO, 34), (255, 255, 255))
        ph = rt / QUESO_STEP * math.pi
        since = rt % QUESO_STEP
        shake = 13 * math.exp(-since * 22)
        for j in range(3):
            kx = 110 + j * 130 + rt * 14 + 20 * math.sin(t * 2 + j)
            draw_key(img, kx, 1080 + j * 230, 92, t, j)
        draw_char(img, "queso", 640, 1840, dict(smul=1.2, walk=ph, bob=-abs(math.sin(ph)) * 18, al=30 + 35 * math.sin(ph),
                                                ar=30 - 35 * math.sin(ph), eyes="wide", mouth="open",
                                                brows="worried", sweat=True, look=(-1, 0)), t)
    elif t < 45.85:
        img.paste(bg_interior("pod"))
        d = ImageDraw.Draw(img)
        # hatch
        R(d, 470, 1150, 790, 1600, (40, 44, 52), w=6)
        close = smooth((t - 45.7) / 0.15)
        if close > 0:
            R(d, 470, 1150, 470 + 320 * close, 1600, (150, 156, 168), w=6)
            if close > 0.95:
                R(d, 590, 1330, 670, 1410, (110, 190, 240), w=5)
        u = (t - QUESO_RUN[1]) / (45.7 - QUESO_RUN[1])
        for j in range(3):
            kx = lerp(-150, 350, smooth((t - 45.0) / 0.8)) - j * 120
            draw_key(img, kx, 1100 + j * 220, 92, t, j)
        if t < 45.7:
            wob = math.sin(t * 38) * 0.05
            qx = lerp(1.0, 0.5, smooth(u)) + wob
            qy = lerp(1.0, 1.12, smooth(u)) - wob
            draw_char(img, "queso", 630, 1660, dict(smul=1.1, squash=(qx, qy), eyes="closed", mouth="flat", al=160, ar=160,
                                                    brows="worried", sweat=True), t)
            shake = 3
            if u > 0.25:
                comic(d, "SQUEEZE...", 630, 980, 64, (255, 255, 255))
        else:
            comic(d, "POP!", 630, 1000, 150)
            draw_poof(d, 630, 1380, (t - 45.7) / 0.5)
            shake = 10
    elif t < 46.6:
        d = ImageDraw.Draw(img)
        R(d, -10, -10, W + 10, H + 10, (84, 88, 98), ol=None)
        R(d, 120, 600, 960, 1740, (70, 74, 84), w=8)
        R(d, 330, 640, 750, 980, (8, 14, 40), w=8)
        draw_stars(d, t) if False else None
        for k in range(10):
            R(d, 350 + (k * 37) % 380, 660 + (k * 53) % 300, 358 + (k * 37) % 380, 668 + (k * 53) % 300, (230, 230, 255), ol=None)
        pressed = t >= 46.1
        R(d, 780, 1180, 940, 1340, (60, 60, 70), w=6)
        R(d, 800, 1200 + (16 if pressed else 0), 920, 1300 + (10 if pressed else 0), (230, 30, 30), w=6)
        text_c(d, (860, 1370), "LAUNCH", font(MONO, 30), (255, 255, 255))
        ar = lerp(20, 95, smooth((t - 45.9) / 0.2))
        draw_char(img, "queso", 480, 1760, dict(smul=1.3, squash=(0.88, 0.96), ar=ar, al=15, eyes="normal",
                                                brows="angry", mouth="grin", look=(1, 0)), t)
        if pressed:
            shake = 6 + 6 * math.sin(t * 50)
    else:
        img.paste(bg_space())
        d = ImageDraw.Draw(img)
        draw_stars(d, t)
        pulse = 0.5 + 0.5 * math.sin(t * 2 * math.pi)
        for g in range(4, 0, -1):
            e = g * 18
            R(d, 140 - e, 760 - e, 940 + e, 960 + e, (int(60 + 40 * pulse) + 10 * (4 - g), 10, 20), ol=None)
        R(d, 140, 760, 940, 960, (120, 126, 140), w=7)
        R(d, 60, 800, 140, 920, (90, 96, 110), w=6)
        R(d, 940, 820, 1020, 900, (90, 96, 110), w=6)
        for k in range(7):
            R(d, 190 + k * 105, 810, 240 + k * 105, 850, (255, int(40 + 60 * pulse), 40), w=4)
        text_c(d, (540, 910), "ODYSSEY 9", font(MONO, 54), (30, 34, 50))
        for j in range(8):
            a = j / 8 * 6.283 + t * 1.5
            draw_key(img, 540 + math.cos(a) * 470, 860 + math.sin(a) * 170, 40, t, j)
        u = smooth((t - 46.6) / 1.4)
        px, py = lerp(540, 760, u), lerp(1000, 1560, u)
        s = lerp(0.45, 1.3, u)
        for k in range(6):
            fx, fy = lerp(540, px, k / 6), lerp(1000, py, k / 6)
            sz = 20 + 50 * (k / 6) * s
            R(d, fx - sz / 2, fy - sz / 2 - 30 * s, fx + sz / 2, fy + sz / 2 - 30 * s, (255, 180 - 15 * k, 60), ol=None)
        draw_pod(img, d, px, py, s, t)
        shake = 4
    return shake, None


def scene_beach(img, lt, t):
    img.paste(bg_beach())
    d = ImageDraw.Draw(img)
    for k in range(9):
        y = 1040 + k * 52
        off = (t * (30 + k * 12)) % 160
        for x in range(-160, W + 160, 160):
            R(d, x + off, y, x + off + 90, y + 10, (120, 180, 230), ol=None)
    foam = 1560 + 55 * math.sin(t * 2.4)
    d.polygon([(-10, 1500), (W + 10, 1500), (W + 10, foam + 20 * math.sin(t * 3 + 2)), (-10, foam)], fill=(40, 110, 170))
    for x in range(0, W, 60):
        y = foam + (W - x) / W * 0 + 20 * math.sin(t * 3 + 2) * x / W
        R(d, x, y - 8, x + 50, y + 10, (240, 250, 255), ol=None)
    # black box path
    if t < 48.5:
        u = (t - 48.0) / 0.5
        bx, by, s = 720, lerp(520, 1080, u * u), 0.4
        rot = 0
    elif t < 50.6:
        u = smooth((t - 48.6) / 2.0)
        bx, by, s = lerp(720, 540, u), lerp(1080, 1640, u), lerp(0.4, 1.0, u)
        by += 12 * math.sin(t * 5) * (1 - u)
    else:
        bx, by, s = 540, 1640, 1.0
    draw_blackbox(d, bx, by, s, t)
    if 48.5 <= t < 49.3:
        u = (t - 48.5) / 0.8
        for k in range(10):
            a = math.pi * (0.1 + 0.8 * k / 9)
            rr = 260 * u
            sx, sy = 720 + math.cos(a) * rr, 1080 - math.sin(a) * rr * 1.2 + 500 * u * u
            R(d, sx - 14, sy - 14, sx + 14, sy + 14, (220, 240, 255), ol=(60, 120, 180), w=3)
        comic(d, "SPLASH!", 720, 940, 80 * (1 - u * 0.3), (220, 240, 255))
    if t >= 51.55:
        u = smooth((t - 51.55) / 0.45)
        card = Image.new("RGB", (400, 500), (250, 248, 240))
        cd = ImageDraw.Draw(card)
        R(cd, 18, 18, 382, 410, (40, 60, 110), ol=None)
        draw_char(card, "queso", 200, 640, dict(smul=0.92, mouth="smile", no_tag=True), t)
        R(cd, 0, 410, 400, 500, (250, 248, 240), ol=None)
        text_c(cd, (200, 452), "CASEOH (QUESO)", font(SANS, 34), (20, 20, 30))
        R(cd, 2, 2, 397, 497, None, ol=OL, w=6)
        card = card.rotate(-6, expand=True, fillcolor=(0, 0, 0))
        mask = Image.new("L", (400, 500), 255).rotate(-6, expand=True)
        img.paste(card, (int(lerp(W + 40, 650, u)), 980), mask)
        d = ImageDraw.Draw(img)
        if u >= 1:
            text_c(d, (870, 1545), "SURVIVOR", font(MONO, 46), (220, 30, 30), stroke=3, sfill=(255, 255, 255))
    return 0.0, None


@lru_cache(maxsize=1)
def bg_beach():
    img = gradient((70, 110, 170), (250, 190, 150), h=H)
    d = ImageDraw.Draw(img)
    for k in range(6):
        R(d, 760 - k * 6, 760 + k * 22, 900 + k * 6, 782 + k * 22, (255, 230, 150), ol=None)
    R(d, -10, 1020, W + 10, 1500, (30, 90, 150), ol=None)
    R(d, -10, 1500, W + 10, H + 10, (232, 205, 150), ol=None)
    for k in range(40):
        x, y = int(1080 * hrand(k, 21)), int(1520 + 380 * hrand(k, 22))
        R(d, x, y, x + 10, y + 10, (210, 180, 125), ol=None)
    return img


def draw_blackbox(d, cx, cy, s, t):
    w, h = 300 * s, 180 * s
    R(d, cx - w / 2, cy - h, cx + w / 2, cy, (26, 26, 30), w=max(3, int(6 * s)))
    R(d, cx - w / 2, cy - h * 0.62, cx + w / 2, cy - h * 0.45, (255, 120, 20), ol=None)
    R(d, cx - w * 0.3, cy - h - 18 * s, cx + w * 0.3, cy - h, (60, 60, 66), w=max(2, int(4 * s)))
    if s > 0.55:
        text_c(d, (cx, cy - h * 0.8), "ODYSSEY 9", font(MONO, 34 * s), (255, 255, 255))
        text_c(d, (cx, cy - h * 0.25), "FLIGHT RECORDER", font(MONO, 22 * s), (255, 160, 60))
    if (t * 1.5) % 1 < 0.5:
        R(d, cx + w * 0.38, cy - h * 0.95, cx + w * 0.46, cy - h * 0.82, (255, 40, 40), ol=None)


def scene_return(img, lt, t):
    img.paste(bg_pad())
    d = ImageDraw.Draw(img)
    blink = (t % 1.0) < 0.5
    R(d, 862, 545, 874, 557, (255, 40, 40) if blink else (90, 20, 20), ol=None)
    draw_rocket(d, 300, 1500, 1.0, label="ODYSSEY 10", accent=(240, 170, 30), body=(250, 250, 255))
    for k in range(5):
        a = t * 1.3 + k * 1.25
        sx, sy = 300 + math.cos(a) * 130, 900 + math.sin(a * 1.7) * 380
        R(d, sx - 5, sy - 5, sx + 5, sy + 5, (255, 255, 220), ol=None)
    back = t < 56.4
    pose = dict(smul=1.15, back=back, head_dy=-6 if back else 0, mouth="flat", brows="angry", look=(0, 0))
    if 56.4 <= t < 56.55:
        pose["squash"] = (0.72, 1.0)
    if t >= 57.0:
        tt = t - 57.0
        if tt < 1.4:
            pose["head_dy"] = 16 * max(0.0, math.sin(tt / 0.7 * 2 * math.pi)) if tt < 1.4 else 0
    draw_char(img, "queso", 560, 1835, pose, t)
    return 0.0, None


SCENES = [(0, 5, scene_launch), (5, 12, scene_flight), (12, 20, scene_camera), (20, 30, scene_armory),
          (30, 40, scene_montage), (40, 48, scene_escape), (48, 54, scene_beach), (54, 60, scene_return)]


def compose(t, scene=None, lt=None):
    if scene is None:
        for (a, b, fn) in SCENES:
            if a <= t < b:
                scene, lt = fn, t - a
                break
    img = Image.new("RGB", (W, H))
    HEADS.clear()
    TAGS.clear()
    shake, own_cap = scene(img, lt, t)
    if shake > 0.5:
        dx = int((hrand(t, 1) - 0.5) * 2 * shake)
        dy = int((hrand(t, 2) - 0.5) * 2 * shake)
        img = ImageChops.offset(img, dx, dy)
    tint = alarm_pulse(t) if 20 <= t < 46.6 else 0.0
    if tint > 0:
        img = red_tint(img, tint)
    draw_bubbles(img)
    if own_cap:
        caption_panel(img, own_cap, cursor=False)
    else:
        typed_caption(img, t)
    return img



# ----------------------------------------------------------------------------- dialogue bubbles
SPEAKER_NAME = {"speed": "SPEED", "queso": "QUESO", "joe": "JOE", "kreek": "KREEK", "mateo": "MATEO"}


def draw_bubbles(img):
    d = ImageDraw.Draw(img)
    f = font(SANS, 40)
    fh = font(SANS, 28)
    for ln in TIMINGS:
        if ln["speaker"] == "narrator" or not (ln["start"] <= NOW[0] < ln["end"] + 0.15):
            continue
        key = ln["speaker"].replace("_kid", "")
        radio = ln.get("fx") == "radio"
        head = HEADS.get(key)
        lines = wrap(ln["text"], f, 470)
        tw = max(f.getlength(x) for x in lines)
        bw_, bh_ = tw + 44, len(lines) * 48 + 62
        tag = TAGS.get(key)
        if head is not None and tag is not None and tag[1] - 30 - bh_ >= 500:
            hx = (head[0] + head[2]) / 2
            bx0 = clamp(hx - bw_ / 2, 24, W - 24 - bw_)
            by0 = tag[1] - 30 - bh_
            tail = (clamp(hx, bx0 + 50, bx0 + bw_ - 50), tag[1] - 4)
        elif head is not None:
            hx, hy = (head[0] + head[2]) / 2, head[1] + (head[3] - head[1]) * 0.45
            if hx < W / 2:
                bx0 = head[2] + 26
            else:
                bx0 = head[0] - 26 - bw_
            bx0 = clamp(bx0, 24, W - 24 - bw_)
            by0 = clamp(hy - bh_ - 40, 520, H - 120 - bh_)
            tail = (hx + (30 if hx < bx0 else -30), hy + 30)
        else:
            bx0, by0 = (W - bw_) / 2, 1560 - bh_
            tail = None
        fill = (220, 255, 225) if radio else (255, 255, 255)
        col = CHARS[key]["accent"]
        if tail:
            tx = clamp(tail[0], bx0 + 30, bx0 + bw_ - 30) if False else tail[0]
            base_x = clamp(tail[0], bx0 + 40, bx0 + bw_ - 40)
            d.polygon([(base_x - 22, by0 + bh_ - 4), (base_x + 22, by0 + bh_ - 4), (tx, tail[1])],
                      fill=fill, outline=OL, width=5)
        d.rounded_rectangle([bx0, by0, bx0 + bw_, by0 + bh_], radius=22, fill=fill, outline=OL, width=5)
        if tail:
            d.rectangle([base_x - 17, by0 + bh_ - 9, base_x + 17, by0 + bh_ - 1], fill=fill)
        hdr = SPEAKER_NAME[key] + (" (RADIO)" if radio else "")
        d.text((bx0 + 22, by0 + 12), hdr, font=fh, fill=col, stroke_width=2, stroke_fill=OL)
        for k, x in enumerate(lines):
            d.text((bx0 + 22, by0 + 46 + k * 48), x, font=f, fill=(15, 15, 20))


# ----------------------------------------------------------------------------- school flashback (new 5-28 s)
def kid(img, key, x, yf, pose, t, smul=0.95, **kw):
    q = dict(casual=True, smul=smul, tag_size=30)
    q.update(pose)
    q.update(kw)
    return draw_char(img, key, x, yf, q, t)


@lru_cache(maxsize=1)
def bg_classroom():
    img = gradient((236, 224, 176), (226, 210, 160))
    d = ImageDraw.Draw(img)
    R(d, -10, 0, W + 10, 520, (196, 182, 140), ol=None)
    R(d, -10, 1480, W + 10, H + 10, (160, 108, 64), ol=None)
    for k in range(0, H, 70):
        d.line([0, 1480 + k, W, 1480 + k], fill=(130, 86, 50), width=4)
    R(d, 110, 580, 970, 960, (44, 84, 62), ol=(120, 80, 40), w=16)
    cf = font(MONO, 44)
    d.text((150, 610), "MRS. ORBIT - 2ND GRADE", font=cf, fill=(235, 240, 230))
    d.text((150, 680), "JUPITER = BIGGEST", font=font(MONO, 40), fill=(235, 240, 230))
    d.text((150, 740), "PLANET!!", font=font(MONO, 40), fill=(235, 240, 230))
    d.ellipse([700, 700, 900, 900], outline=(235, 240, 230), width=6)
    for y in (750, 790, 830, 860):
        d.line([712, y, 888, y], fill=(235, 240, 230), width=4)
    d.text((150, 850), "2 + 2 = 4", font=font(MONO, 40), fill=(235, 240, 230))
    R(d, 470, 990, 610, 1010, (120, 80, 40), ol=None)
    for k, (col, lbl) in enumerate([((200, 80, 60), "MARS"), ((80, 140, 210), "EARTH"), ((210, 160, 90), "JUPITER")]):
        R(d, 40 + k * 350, 1060, 300 + k * 350, 1200, col, w=5)
        text_c(d, (170 + k * 350, 1130), lbl, font(SANS, 36), (255, 255, 255), stroke=3, sfill=OL)
    return img


def desk(d, x, y, w=230):
    R(d, x - w / 2, y, x + w / 2, y + 30, (196, 150, 90), w=5)
    R(d, x - w / 2 + 10, y + 30, x + w / 2 - 10, y + 165, (150, 110, 64), w=5)


def scene_rewind(img, lt, t):
    img.paste(darken(bg_classroom(), 0.5))
    d = ImageDraw.Draw(img)
    comic(d, "◀◀ REWIND", 540, 1100, 130, (255, 255, 255))
    for k in range(8):
        y = (k * 260 + t * 2400) % H
        R(d, -10, y, W + 10, y + 26, (230, 230, 230), ol=None)
    return 4.0, None


def scene_classroom(img, lt, t):
    img.paste(bg_classroom())
    d = ImageDraw.Draw(img)
    back_y = 1500
    # Queso walks in from the right and takes the empty seat
    if t < 8.9:
        u = smooth((t - 7.0) / 1.7)
        qx, qwalk = lerp(1250, 600, u), (t - 7.0) * 12 if u < 1 else None
    else:
        qx, qwalk = 600, None
    joe_sad = t >= 11.2
    kid(img, "speed", 130, back_y, dict(al=150 + 20 * math.sin(t * 12) if t < 9 else 20, ar=20, mouth="open" if t < 9 else "smile", look=(1, 0)), t)
    kid(img, "kreek", 350, back_y, dict(tag_lift=60, look=(0, 1) if 9.8 < t < 12 else (1, 0), mouth="smile"), t)
    kid(img, "mateo", 860, back_y, dict(tag_lift=60, hold="radio", ar=60, look=(-1, 0), mouth="smile"), t)
    for x in (130, 350, 860):
        desk(d, x, back_y - 150)
    desk(d, 600, back_y - 150, 300)
    kid(img, "queso", qx, back_y + (0 if qwalk is None else 40), dict(walk=qwalk, mouth="smile", look=(-1, 0)), t)
    if qwalk is None:
        desk(d, 600, back_y - 150, 300)
    # Joe alone at the front
    kid(img, "joe", 780, 1880, dict(look=(-1, -1), mouth="sad" if joe_sad else "smile", tag_lift=0,
                                    ar=150 if 9.75 < t < 11.0 else 10), t, smul=1.0)
    desk(d, 780, 1740, 260)
    desk(d, 250, 1740, 260)
    return 0.0, None


@lru_cache(maxsize=1)
def bg_cafeteria():
    img = gradient((190, 222, 236), (170, 205, 225))
    d = ImageDraw.Draw(img)
    R(d, -10, 0, W + 10, 520, (120, 150, 170), ol=None)
    for y in range(520, 1480, 80):
        for x in range(0, W, 80):
            R(d, x + 3, y + 3, x + 77, y + 77, (205, 230, 240), ol=(160, 190, 205), w=2)
    R(d, -10, 1480, W + 10, H + 10, (150, 150, 160), ol=None)
    for x in range(0, W, 120):
        for y in range(1480, H, 120):
            if (x // 120 + y // 120) % 2 == 0:
                R(d, x, y, x + 120, y + 120, (120, 120, 132), ol=None)
    R(d, 260, 580, 820, 680, (30, 40, 60), ol=(240, 200, 40), w=6)
    text_c(d, (540, 631), "CAFETERIA", font(MONO, 60), (240, 200, 40))
    R(d, 300, 720, 780, 900, (20, 20, 24), ol=(160, 120, 70), w=10)
    text_c(d, (540, 775), "TODAY:", font(MONO, 40), (255, 255, 255))
    text_c(d, (540, 840), "TACO TUESDAY", font(MONO, 44), (255, 200, 90))
    return img


def rain_cloud(d, cx, cy, t, u):
    if u <= 0:
        return
    sc = smooth(u)
    for k, (dx, dy, sz) in enumerate([(-60, 0, 80), (0, -30, 100), (70, 0, 80), (20, 20, 90)]):
        z = sz * sc
        R(d, cx + dx * sc - z / 2, cy + dy * sc - z / 2, cx + dx * sc + z / 2, cy + dy * sc + z / 2, (120, 124, 140), ol=(70, 72, 84), w=4)
    if u >= 1:
        for k in range(8):
            px = cx - 80 + k * 22
            py = cy + 40 + ((t * 600 + k * 53) % 160)
            R(d, px, py, px + 6, py + 18, (110, 170, 255), ol=None)


def scene_lunch(img, lt, t):
    img.paste(bg_cafeteria())
    d = ImageDraw.Draw(img)
    by = 1500
    kid(img, "speed", 130, by, dict(mouth="smile", look=(1, 0), ar=60 + 30 * math.sin(t * 8)), t)
    kid(img, "queso", 360, by, dict(mouth="smile", look=(1, 1) if t > 12.5 else (0, 0), tag_lift=60), t)
    kid(img, "kreek", 600, by, dict(mouth="smile", look=(1, 1)), t)
    kid(img, "mateo", 930, by, dict(mouth="smile", look=(-1, 0), tag_lift=60), t)
    # backpack on the "saved" seat
    R(d, 705, 1180, 835, 1370, (150, 80, 210), w=6)
    R(d, 728, 1250, 812, 1310, (120, 60, 180), w=4)
    R(d, 30, by - 150, W - 30, by - 120, (200, 160, 100), w=6)  # table top
    R(d, 50, by - 120, W - 50, by + 20, (170, 130, 80), w=6)
    for x in (130, 360, 600, 930):
        R(d, x - 60, by - 170, x + 60, by - 150, (170, 175, 185), w=4)
        R(d, x - 40, by - 192, x, by - 170, (230, 170, 60), w=3)
    # Joe with his tray
    if t < 15.9:
        jx, jwalk = 780, None
    else:
        u = smooth((t - 15.9) / 0.6)
        jx, jwalk = lerp(780, 230, u), (t - 15.9) * 12 if u < 1 else None
    sad = t >= 14.3
    if t >= 15.9:
        R(d, 110, 1720, 350, 1752, (200, 160, 100), w=5)
        R(d, 220, 1752, 240, 1880, (150, 110, 64), ol=None)
    kid(img, "joe", jx, 1880, dict(hold="tray", al=25, ar=25, walk=jwalk, mouth="sad" if sad else "smile",
                                   look=(-1, -1) if t < 15.9 else (0, 0)), t, smul=1.0)
    if t >= 16.5:
        rain_cloud(d, jx, TAGS["joe"][1] - 45, t, (t - 16.5) / 0.35)
    return 0.0, None


@lru_cache(maxsize=1)
def bg_playground():
    img = gradient((110, 180, 240), (190, 225, 250))
    d = ImageDraw.Draw(img)
    for k, (x, y) in enumerate([(160, 620), (700, 560), (900, 700)]):
        for j in range(3):
            R(d, x + j * 60, y - (20 if j == 1 else 0), x + j * 60 + 90, y + 50, (255, 255, 255), ol=None)
    R(d, -10, 1420, W + 10, H + 10, (90, 170, 80), ol=None)
    for k in range(60):
        x, y = int(1080 * hrand(k, 31)), int(1430 + 480 * hrand(k, 32))
        R(d, x, y, x + 8, y + 16, (70, 140, 60), ol=None)
    # swing set
    R(d, 760, 1000, 780, 1430, (200, 60, 60))
    R(d, 1000, 1000, 1020, 1430, (200, 60, 60))
    R(d, 740, 990, 1040, 1015, (200, 60, 60))
    for sx in (830, 940):
        d.line([sx, 1015, sx, 1260], fill=(60, 60, 60), width=4)
        d.line([sx + 40, 1015, sx + 40, 1260], fill=(60, 60, 60), width=4)
        R(d, sx - 5, 1258, sx + 45, 1272, (90, 60, 40))
    # cardboard rocket
    R(d, 250, 900, 520, 1430, (196, 150, 96), w=6)
    R(d, 250, 1120, 520, 1135, (170, 125, 75), ol=None)
    d.polygon([(250, 900), (520, 900), (385, 720)], fill=(196, 150, 96), outline=OL, width=6)
    for k, ch in enumerate("ODYSSEY 1"):
        if ch != " ":
            text_c(d, (385, 960 + k * 46), ch, font(MONO, 40), (40, 40, 160))
    d.ellipse([340, 1260, 430, 1350], fill=(150, 210, 250), outline=OL, width=5)
    return img


def scene_recess(img, lt, t):
    img.paste(bg_playground())
    d = ImageDraw.Draw(img)
    yf = 1740
    kid(img, "kreek", 115, yf, dict(toy_helmet=True, al=150 if 17.8 < t < 19.9 else 15, ar=150 if 17.8 < t < 19.9 else 15,
                                    mouth="grin"), t)
    kid(img, "speed", 320, yf, dict(toy_helmet=True, tag_lift=60, al=140 + 25 * math.sin(t * 13), ar=140 + 25 * math.sin(t * 13 + 3),
                                    mouth="open"), t)
    kid(img, "queso", 555, yf, dict(toy_helmet=True, ar=160 if t >= 21.1 else 15, mouth="smile", look=(1, 0)), t)
    kid(img, "mateo", 800, yf, dict(toy_helmet=True, tag_lift=60, hold="radio", ar=110, mouth="smile"), t)
    joe_sad = t >= 21.4
    kid(img, "joe", 985, 1900, dict(tag_lift=150, ar=160 if 20.0 < t < 21.1 else 10, mouth="sad" if joe_sad else "smile",
                                    look=(-1, -1)), t, smul=0.95)
    if t >= 21.1:
        comic(d, "4", 600, 1150, 90, (255, 255, 255))
    return 0.0, None


@lru_cache(maxsize=1)
def bg_photo():
    img = gradient((60, 90, 150), (30, 50, 100))
    d = ImageDraw.Draw(img)
    for k in range(120):
        x, y = int(1080 * hrand(k, 41)), int(520 + 1300 * hrand(k, 42))
        z = 30 + int(60 * hrand(k, 43))
        R(d, x, y, x + z, y + z, (70, 100, 160), ol=None)
    return img


def scene_photos(img, lt, t):
    img.paste(bg_photo())
    d = ImageDraw.Draw(img)
    if t < 23.7:
        yr, sm, casual, st = "CLASS PHOTO: 2003", 1.0, True, 22.5
        xs = [170, 390, 640, 880]
        joe = (1060, 1700, dict(look=(-1, 0), mouth="smile", tag_lift=0))
        yf = 1640
    elif t < 24.9:
        yr, sm, casual, st = "CLASS PHOTO: 2007", 1.1, True, 23.7
        xs = [290, 500, 750, 985]
        joe = (20, 1760, dict(look=(1, 0), mouth="smile", tag_lift=0))
        yf = 1700
    else:
        yr, sm, casual, st = "2011: ODYSSEY 9 CREW", 1.05, False, 24.9
        xs = [95, 285, 500, 712]
        joe = (970, 1760, dict(ar=160, al=10, mouth="smile" if t < 27.6 else "flat", look=(-1, 0), tag_lift=0))
        yf = 1740
    lifts = [0, 140, 0, 150]
    for k, (key, x) in enumerate(zip(["speed", "kreek", "queso", "mateo"], xs)):
        pose = dict(smul=sm, casual=casual, al=150, ar=150, mouth="grin" if key != "mateo" else "smile",
                    tag_lift=lifts[k], tag_size=30 if casual else 32)
        if key == "queso":
            pose.update(al=40, ar=40)
        draw_char(img, key, x, yf, pose, t)
    jx, jy, jp = joe
    jp.update(smul=sm, casual=casual, tag_size=30 if casual else 32)
    draw_char(img, "joe", jx, jy, jp, t)
    R(d, 14, 520, W - 14, H - 14, None, ol=(250, 250, 245), w=22)
    fl = 1 - (t - st) / 0.18
    if fl > 0:
        img.paste(Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), clamp(fl)))
    return 0.0, [(yr, AMBER)]


FLASH_SCENES = [(5.0, 6.2, scene_rewind), (6.2, 12.0, scene_classroom), (12.0, 17.5, scene_lunch),
                (17.5, 22.5, scene_recess), (22.5, 28.0, scene_photos)]


def compose_flash(t):
    for (a, b, fn) in FLASH_SCENES:
        if a <= t < b:
            break
    img = Image.new("RGB", (W, H))
    HEADS.clear()
    TAGS.clear()
    shake, own_cap = fn(img, t - a, t)
    if shake > 0.5:
        img = ImageChops.offset(img, int((hrand(t, 1) - 0.5) * 2 * shake), int((hrand(t, 2) - 0.5) * 2 * shake))
    if t < 24.9:  # warm "old tape" grade for childhood memories
        img = ImageChops.multiply(img, Image.new("RGB", img.size, (255, 236, 206)))
    draw_bubbles(img)
    if own_cap:
        caption_panel(img, own_cap, cursor=False)
    else:
        for (st, en, text, col) in FLASH_CAPTIONS:
            if st <= t < en:
                lines = [(ln, col) for ln in wrap(text, font(MONO, 70), W - 150)]
                caption_panel(img, lines, shown=int((t - st) * TYPE_CPS) + 1, t=t)
    return img


# ----------------------------------------------------------------------------- post / overlay
@lru_cache(maxsize=1)
def post_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1.0 - 0.28 * (((xx - W / 2) / (W / 2)) ** 2 * 0.6 + ((yy - H / 2) / (H / 2)) ** 2 * 0.6)
    scan = np.where((yy.astype(int) % 4) == 0, 0.80, 1.0)
    return ((v * scan).clip(0, 1) * 256).astype(np.uint16)[..., None]


def overlay(img, t):
    d = ImageDraw.Draw(img)
    f = font(MONO, 30)
    d.text((32, 50), "ODYSSEY 9 // BLACK BOX // 2011", font=f, fill=(235, 235, 235), anchor="lm",
           stroke_width=3, stroke_fill=(0, 0, 0))
    on = ((t + 0.5) % 1.0) < 0.6
    if on:
        d.text((W - 150, 50), "●", font=font(SANS, 34), fill=(255, 40, 40), anchor="mm")
    d.text((W - 126, 50), "REC", font=f, fill=(235, 235, 235), anchor="lm", stroke_width=3, stroke_fill=(0, 0, 0))
    for (x0, y0, sx, sy) in ((20, 20, 1, 1), (W - 20, 20, -1, 1), (20, H - 20, 1, -1), (W - 20, H - 20, -1, -1)):
        d.line([x0, y0, x0 + sx * 60, y0], fill=(235, 235, 235), width=5)
        d.line([x0, y0, x0, y0 + sy * 60], fill=(235, 235, 235), width=5)


def glitch(arr, inten, seed):
    rng = np.random.default_rng(seed)
    for _ in range(int(4 + inten * 12)):
        y0 = int(rng.integers(0, H - 40))
        hh = int(rng.integers(8, int(30 + inten * 140)))
        sh = int(rng.integers(-int(20 + inten * 140), int(20 + inten * 140)))
        arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], sh, axis=1)
    s = int(4 + inten * 16)
    arr[:, :, 0] = np.roll(arr[:, :, 0], s, axis=1)
    arr[:, :, 2] = np.roll(arr[:, :, 2], -s, axis=1)
    for _ in range(int(inten * 7)):
        x0, y0 = int(rng.integers(0, W - 100)), int(rng.integers(0, H - 30))
        arr[y0:y0 + int(rng.integers(6, 30)), x0:x0 + int(rng.integers(60, 400))] = rng.integers(0, 255, 3)
    return arr


def glitch_at(t, f):
    for (st, du, inten) in GLITCHES:
        if st <= t < st + du:
            return inten
    if 1.0 < t < 59.0 and f % 157 in (0, 1):
        return 0.3
    return 0.0


def render_frame(f):
    tn = f / FPS                     # new (83 s) timeline
    NOW[0] = tn
    SPEAKING_KEYS[0] = speaking_now()
    if FLASH[0] <= tn < FLASH[1]:
        img = compose_flash(tn)
        t = None
        overlay(img, tn)
        ImageDraw.Draw(img).text((40, H - 70), "▶ ARCHIVE TAPE", font=font(MONO, 34), fill=(255, 230, 150),
                                 stroke_width=3, stroke_fill=(0, 0, 0))
        g = 0.0
        for (st, du, inten) in FLASH_GLITCHES:
            if st <= tn < st + du:
                g = inten
    else:
        t = tn if tn < FLASH[0] else tn - SHIFT   # original ("old") 60 s timeline
        if t >= 59.5:
            a = smooth((t - 59.5) / 0.25)
            b1 = compose(t - 60.0, scene_launch, t - 60.0)
            img = b1 if a >= 1 else Image.blend(compose(t, scene_return, t - 54), b1, a)
        else:
            img = compose(t)
        overlay(img, t - 60.0 if t >= 59.5 else t)
        g = glitch_at(t, f)
        if FLASH[1] - 0.15 <= tn < FLASH[1] + 0.1:
            g = max(g, 0.9)
    arr = np.asarray(img, dtype=np.uint8)
    arr = ((arr.astype(np.uint16) * post_mask()) >> 8).astype(np.uint8)
    if g > 0:
        arr = glitch(arr.copy(), g, f)
    return arr.tobytes()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--stills":
        outdir = sys.argv[2]
        os.makedirs(outdir, exist_ok=True)
        for ts in sys.argv[3:]:
            f = min(NF_TOTAL - 1, int(round(float(ts) * FPS)))
            arr = np.frombuffer(render_frame(f), np.uint8).reshape(H, W, 3)
            Image.fromarray(arr).save(os.path.join(outdir, f"frame_{float(ts):05.1f}s.png"))
        return
    out = sys.argv[1]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-r", str(FPS), out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for i, buf in enumerate(pool.imap(render_frame, range(NF_TOTAL), chunksize=6)):
            proc.stdin.write(buf)
            if i % 300 == 0:
                print(f"frame {i}/{NF_TOTAL}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("video done", out)


if __name__ == "__main__":
    main()
