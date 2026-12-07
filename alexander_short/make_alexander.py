#!/usr/bin/env python3
"""
ALEXANDER THE GREAT IN 60 SECONDS: a seamlessly looping 2D block-animation short.

Renders 1080x1920 @ 30 fps frames with Pillow, mixes a (voice +) subtle-SFX
track with NumPy, and stitches everything with ffmpeg into an H.264/AAC MP4.

    python3 make_alexander.py                 # full render -> alexander_loop.mp4
    python3 make_alexander.py --preview 12.3  # write a single PNG frame at t=12.3 s
    python3 make_alexander.py --contact       # contact sheet of 24 frames
    python3 make_alexander.py --voice vo.wav  # mux your own recorded voiceover
    python3 make_alexander.py --tts kokoro    # Kokoro TTS voiceover (default when installed)

Everything you might want to tweak lives near the top: PALETTE, TIMELINE,
CAPTIONS (= the narration script, also used for narration.txt and captions.srt)
and SFX_CUES.  Scenes are plain functions `scene_xxx(R, t)` that get a drawing
handle and their local time in seconds.
"""
import argparse
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))

# ════════════════════════════════════════════════════════════════════════════
#  FORMAT
# ════════════════════════════════════════════════════════════════════════════
W, H, FPS = 1080, 1920, 30
HOOK = 3.1                                 # opening hook over the loop shot, before the story starts
DURATION = 60.0 + HOOK
N_FRAMES = int(round(DURATION * FPS))      # frame N-1 == frame 0
SS = 2                                     # supersampling factor (1 = fast draft)
AUDIO_SR = 48000

# ════════════════════════════════════════════════════════════════════════════
#  PALETTE: flat colours only, no gradients
# ════════════════════════════════════════════════════════════════════════════
C = dict(
    cream=(246, 233, 203),        # the "plain background" of the loop shot
    cream_dk=(228, 210, 172),
    mac=(28, 78, 168),            # Macedonian blue
    mac_dk=(18, 50, 112),
    mac_lt=(170, 196, 232),
    gold=(246, 190, 38),
    gold_dk=(196, 140, 18),
    cape=(212, 38, 44),
    skin=(242, 192, 146),
    skin_dk=(200, 140, 100),
    hair=(110, 64, 30),
    per=(112, 44, 142),           # Persian purple
    per_dk=(74, 26, 98),
    per_lt=(200, 176, 212),
    per_red=(196, 38, 62),
    sand=(238, 206, 148),
    sand_dk=(212, 172, 106),
    sand_lt=(248, 230, 192),
    sea=(36, 118, 196),           # Aegean blue
    sea_dk=(24, 88, 160),
    sea_lt=(110, 178, 228),
    sky=(156, 210, 238),
    stone=(226, 220, 204),
    stone_dk=(188, 178, 158),
    horse=(30, 30, 36),           # Bucephalus
    mane=(8, 8, 10),
    black=(22, 22, 26),
    white=(252, 250, 244),
    wood=(150, 96, 50),
    wood_dk=(110, 66, 32),
    grey=(150, 150, 160),
    ele=(146, 146, 156),
    ele_dk=(112, 112, 124),
    green=(112, 164, 78),
    green_dk=(78, 128, 56),
    saffron=(232, 136, 36),
    night=(22, 32, 74),
    rain=(196, 214, 226),
)

# ════════════════════════════════════════════════════════════════════════════
#  TIMELINE (absolute seconds).  Maps are short interstitials between scenes.
# ════════════════════════════════════════════════════════════════════════════
TIMELINE = [
    # name,        start, end
    ("horse",       0.0,  7.0),
    ("aristotle",   7.0, 12.5),
    ("philip",     12.5, 18.0),
    ("map1",       18.0, 19.1),
    ("granicus",   19.1, 24.6),
    ("map2",       24.6, 25.6),
    ("issus",      25.6, 31.0),
    ("map3",       31.0, 31.9),
    ("tyre",       31.9, 37.0),
    ("map4",       37.0, 37.9),
    ("egypt",      37.9, 43.0),
    ("map5",       43.0, 43.9),
    ("gaugamela",  43.9, 49.0),
    ("map6",       49.0, 50.2),
    ("hydaspes",   50.2, 55.0),
    ("map7",       55.0, 55.8),
    ("end",        55.8, 58.3),
    ("horse_end",  58.3, 60.0),
]
IRIS = (58.3, 58.85)          # iris wipe from the final scene into the loop shot
MAP_SLIDE = 0.22              # map panel slide-in / slide-out time

# ════════════════════════════════════════════════════════════════════════════
#  NARRATION / CAPTIONS (start, end, text).  *word* = highlighted in gold.
#  The last line flows straight into the first: "...with a horse— / —that nobody could ride."
# ════════════════════════════════════════════════════════════════════════════
CAPTIONS = [
    (0.12, 1.55, "—that nobody could *ride.*"),
    (1.55, 3.00, "Except a *12-year-old.*"),
    (3.00, 4.55, "He saw it feared its *shadow,*"),
    (4.55, 5.70, "turned it to the *sun—*"),
    (5.70, 7.00, "and rode *Bucephalus.*"),
    (7.00, 7.85, "His *tutor?*"),
    (7.85, 9.40, "*Aristotle.* Yes, THAT Aristotle."),
    (9.40, 10.90, "Philosophy, science, *Homer—*"),
    (10.90, 12.50, "the *Iliad* under his pillow."),
    (12.50, 14.20, "336 BC: his dad, *King Philip,*"),
    (14.20, 15.20, "is *assassinated.*"),
    (15.20, 17.00, "Alexander is king. At *20.*"),
    (17.00, 18.00, "Time to go *big.*"),
    (18.00, 19.80, "334 BC: he crosses into *Asia.*"),
    (19.80, 21.80, "First stop: the *Granicus.*"),
    (21.80, 23.20, "He charges in *first—*"),
    (23.20, 24.60, "nearly dies, *wins anyway.*"),
    (24.60, 26.30, "*Issus.* Darius III shows up"),
    (26.30, 27.50, "with a *huge* army..."),
    (27.50, 28.60, "...and *flees.*"),
    (28.60, 30.00, "Leaves his *family* behind."),
    (30.00, 31.00, "Very *awkward.*"),
    (31.00, 32.80, "Island city *Tyre* says no."),
    (32.80, 34.80, "So he builds a *causeway.*"),
    (34.80, 37.00, "Seven months later: *Tyre falls.*"),
    (37.00, 38.80, "Egypt hails him *pharaoh.*"),
    (38.80, 40.20, "He founds a city—"),
    (40.20, 41.70, "and names it *Alexandria.*"),
    (41.70, 43.00, "Then lots more. *Modest.*"),
    (43.00, 44.40, "331 BC: *Gaugamela.*"),
    (44.40, 45.60, "Darius brings *everything—*"),
    (45.60, 46.80, "and runs. *Again.*"),
    (46.80, 49.00, "The Persian Empire *crumbles.*"),
    (49.00, 50.40, "Then east. *Way* east."),
    (50.40, 51.80, "326 BC, India: *King Porus*"),
    (51.80, 53.00, "brings *war elephants.*"),
    (53.00, 54.00, "*Chaos.* Still a win."),
    (54.00, 55.00, "Porus keeps his *crown.*"),
    (55.00, 56.60, "Eight years in, his army *quits.*"),
    (56.60, 58.30, "The horizon? *Unfinished.*"),
    (58.35, 59.85, "And it all started with a *horse—*"),
]

# Subtle synthesized SFX: (time, kind, gain).  Keep gains low; voice is king.
SFX_CUES = [
    (22.95, "clang", 0.22), (23.35, "clang", 0.16),
    (27.85, "whoosh", 0.18),
    (35.00, "thud", 0.30), (35.35, "thud", 0.24), (35.75, "thud", 0.20),
    (45.75, "whoosh", 0.18),
    (47.00, "thud", 0.32), (47.40, "thud", 0.24),
    (51.95, "trumpet", 0.10),
    (53.05, "clang", 0.18),
]

# ── the opening hook: the story tables above are written from 0 s; shift them after the hook ──
HOOK_CAPTIONS = [
    (0.12, 2.25, "Alexander the Great was *truly great.*"),
    (2.25, 3.55, "It all started with a *horse*"),
    (3.55, HOOK + 1.55, "that nobody could *ride.*"),
]
CLOSING_LINE = "23 centuries later, we still *say—*"   # flows on replay into the hook
TIMELINE = [("hook", 0.0, HOOK)] + [(n, a + HOOK, b + HOOK) for n, a, b in TIMELINE]
CAPTIONS = HOOK_CAPTIONS + [(a + HOOK, b + HOOK, txt) for a, b, txt in CAPTIONS[1:-1]] + \
    [(CAPTIONS[-1][0] + HOOK, CAPTIONS[-1][1] + HOOK, CLOSING_LINE)]
SFX_CUES = [(t0 + HOOK, k, g) for t0, k, g in SFX_CUES]
IRIS = (IRIS[0] + HOOK, IRIS[1] + HOOK)

# Little date/place tags that slide in at the start of scenes (scene, text)
TAGS = {
    "horse": "c. 344 BC · MACEDON",
    "aristotle": "343 BC · MIEZA",
    "philip": "336 BC · AEGAE",
    "granicus": "334 BC · GRANICUS RIVER",
    "issus": "333 BC · ISSUS",
    "tyre": "332 BC · TYRE",
    "egypt": "332–331 BC · EGYPT",
    "gaugamela": "331 BC · GAUGAMELA",
    "hydaspes": "326 BC · HYDASPES, INDIA",
    "end": "326 BC · HYPHASIS RIVER",
}

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf",
    "/usr/share/fonts/opentype/inter/Inter-Black.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_PATH = next((f for f in FONT_CANDIDATES if os.path.exists(f)), None)

CAPTION_Y = 735          # centre of caption block (inside the middle third 640..1280)
CAPTION_SIZE = 96


# ════════════════════════════════════════════════════════════════════════════
#  MATH / EASING
# ════════════════════════════════════════════════════════════════════════════
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, u):
    return a + (b - a) * u


def prog(t, t0, t1):
    return clamp((t - t0) / (t1 - t0))


def ease_io(u):
    u = clamp(u)
    return 4 * u * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def ease_out(u):
    u = clamp(u)
    return 1 - (1 - u) ** 3


def ease_in(u):
    u = clamp(u)
    return u * u * u


def back_out(u, s=1.9):
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


def wobble(t, t0, dur=0.45, amp=0.22, freq=2.5):
    """Damped squash-and-stretch pulse triggered at t0 (returns signed squash)."""
    u = (t - t0) / dur
    if u < 0 or u > 1:
        return 0.0
    return amp * math.sin(u * math.pi * 2 * freq) * (1 - u) ** 2


def lerpc(c1, c2, u):
    u = clamp(u)
    return tuple(int(round(a + (b - a) * u)) for a, b in zip(c1, c2))


def shade(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def shake(t, t0, dur=0.4, amp=14):
    u = (t - t0) / dur
    if u < 0 or u > 1:
        return 0.0, 0.0
    a = amp * (1 - u) ** 2
    return a * math.sin(t * 91.0), a * math.cos(t * 77.0)


# ════════════════════════════════════════════════════════════════════════════
#  DRAWING HANDLE with an affine transform (so characters can rotate/squash)
# ════════════════════════════════════════════════════════════════════════════
class G:
    __slots__ = ("d", "m", "img")

    def __init__(self, img, d, m):
        self.img, self.d, self.m = img, d, m

    def sub(self, tx=0.0, ty=0.0, rot=0.0, sc=1.0, sx=1.0, sy=1.0):
        r = math.radians(rot)
        c, n = math.cos(r), math.sin(r)
        A, B, Cx = c * sc * sx, -n * sc * sy, tx
        D, E, F = n * sc * sx, c * sc * sy, ty
        a, b, cc, d, e, f = self.m
        return G(self.img, self.d,
                 (a * A + b * D, a * B + b * E, a * Cx + b * F + cc,
                  d * A + e * D, d * B + e * E, d * Cx + e * F + f))

    def P(self, x, y):
        a, b, c, d, e, f = self.m
        return (a * x + b * y + c, d * x + e * y + f)

    def poly(self, pts, fill):
        self.d.polygon([self.P(x, y) for x, y in pts], fill=fill)

    def rect(self, x, y, w, h, fill):
        a, b, c, d, e, f = self.m
        if b == 0 and d == 0:  # axis-aligned fast path
            x0, y0 = a * x + c, e * y + f
            x1, y1 = a * (x + w) + c, e * (y + h) + f
            if abs(x1 - x0) >= 1 and abs(y1 - y0) >= 1:
                self.d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1) - 1, max(y0, y1) - 1], fill=fill)
        else:
            self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fill)

    def crect(self, cx, cy, w, h, fill):
        self.rect(cx - w / 2, cy - h / 2, w, h, fill)

    def circle(self, cx, cy, r, fill, n=36):
        self.poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                   for i in range(n)], fill)

    def tri(self, p1, p2, p3, fill):
        self.poly([p1, p2, p3], fill)

    def seg(self, x1, y1, x2, y2, w, fill):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], fill)

    def text(self, x, y, s, size, fill, stroke=0, stroke_fill=(0, 0, 0), anchor="mm"):
        """Axis-aligned text in local coords (uses only scale+translation of the transform)."""
        a, b, c, d, e, f = self.m
        k = math.hypot(a, d)
        font = get_font(int(size * k))
        self.d.text(self.P(x, y), s, font=font, fill=fill, anchor=anchor,
                    stroke_width=int(stroke * k), stroke_fill=stroke_fill)


@lru_cache(maxsize=64)
def get_font(px):
    return ImageFont.truetype(FONT_PATH, max(6, px)) if FONT_PATH else ImageFont.load_default()


def new_canvas(bg):
    img = Image.new("RGB", (W * SS, H * SS), bg)
    d = ImageDraw.Draw(img)
    return img, G(img, d, (SS, 0, 0, 0, SS, 0))


def fill_bg(R, color):
    R.rect(-50, -50, W + 100, H + 100, color)


# ════════════════════════════════════════════════════════════════════════════
#  CHARACTERS
# ════════════════════════════════════════════════════════════════════════════
def person(g, x, y, sc=1.0, facing=1, body=None, legs_c=None, skin=None, walk=0.0, walk_amp=0.0,
           squash=0.0, lean=0.0, arm_f=8, arm_b=-8, hat=None, beard=None, cape=None, cape_ang=6,
           sit=False, eyes="open", held=None, belt=None, hair=None, mouth=None):
    """Chunky block person.  (x, y) = feet.  ~190 units tall at sc=1."""
    body = body or C["mac"]
    legs_c = legs_c or shade(body, 0.7)
    skin = skin or C["skin"]
    p = g.sub(x, y, rot=lean, sc=sc, sx=facing * (1 + 0.6 * squash), sy=(1 - squash))
    if cape:
        cg = p.sub(-6, -126, rot=cape_ang)
        cg.poly([(-26, 0), (14, 0), (-2, 96), (-50, 92)], cape)
    # back arm
    ab = p.sub(-4, -122, rot=arm_b)
    ab.rect(-8, 0, 16, 56, shade(skin, 0.88))
    # legs
    sw = math.sin(walk * 2 * math.pi) * walk_amp
    for i, (hx, ang) in enumerate(((-12, sw), (12, -sw))):
        if sit:
            ang = -78 + (6 if i else 0)
        lg = p.sub(hx, -52, rot=ang)
        lg.rect(-10, 0, 20, 52, shade(legs_c, 0.85 if i == 0 else 1.0))
        lg.rect(-11, 44, 24, 9, C["black"])
    # body
    p.rect(-30, -134, 60, 86, body)
    p.poly([(-30, -66), (30, -66), (36, -44), (-36, -44)], shade(body, 0.85))  # tunic skirt
    if belt:
        p.rect(-30, -78, 60, 9, belt)
    # head
    p.rect(-27, -190, 54, 56, skin)
    if hair:
        p.rect(-29, -194, 58, 16, hair)
        p.rect(-29, -194, 14, 40, hair)
    if eyes == "open":
        p.rect(6, -170, 7, 10, C["black"])
        p.rect(18, -170, 7, 10, C["black"])
    elif eyes == "wide":
        p.rect(2, -176, 13, 15, C["white"])
        p.rect(17, -176, 13, 15, C["white"])
        p.rect(8, -171, 6, 7, C["black"])
        p.rect(23, -171, 6, 7, C["black"])
    elif eyes == "closed":
        p.rect(5, -166, 9, 3, C["black"])
        p.rect(17, -166, 9, 3, C["black"])
    elif eyes == "x":
        for ex in (9, 21):
            p.sub(ex, -166, rot=45).crect(0, 0, 12, 3, C["black"])
            p.sub(ex, -166, rot=-45).crect(0, 0, 12, 3, C["black"])
    elif eyes == "smug":
        p.rect(5, -168, 9, 4, C["black"])
        p.rect(17, -168, 9, 4, C["black"])
        p.rect(4, -175, 11, 3, C["black"])
        p.rect(16, -175, 11, 3, C["black"])
    if mouth == "o":
        p.rect(14, -152, 9, 9, C["black"])
    elif mouth == "smile":
        p.rect(10, -150, 16, 4, C["black"])
    if beard:
        beard(p)
    if hat:
        hat(p)
    # front arm (+ held item)
    af = p.sub(4, -122, rot=arm_f)
    if held:
        held(af)
    af.rect(-8, 0, 16, 56, skin)
    return p


# ── headgear / beards ─────────────────────────────────────────────────────────
def hat_alex_helmet(p, crest=True):
    p.rect(-30, -200, 60, 30, C["gold"])
    p.rect(-30, -200, 14, 48, C["gold"])          # back neck guard
    p.rect(-30, -176, 60, 6, C["gold_dk"])
    if crest:
        p.rect(-20, -222, 34, 22, C["gold_dk"])
        p.rect(-26, -232, 30, 12, C["cape"])        # red plume top


def hat_alex_nocrest(p):
    hat_alex_helmet(p, crest=False)


def hat_circlet(p):
    p.rect(-29, -198, 58, 10, C["gold"])
    for cx in (-16, 0, 16):
        p.tri((cx - 7, -198), (cx + 7, -198), (cx, -212), C["gold"])


def hat_crown(p):
    p.rect(-30, -206, 60, 18, C["gold"])
    for cx in (-21, 0, 21):
        p.tri((cx - 9, -206), (cx + 9, -206), (cx, -230), C["gold"])
    p.rect(-4, -202, 8, 8, C["cape"])


def hat_nemes(p):
    p.poly([(-34, -200), (30, -200), (40, -136), (-40, -120)], C["gold"])
    for i in range(4):
        p.rect(-36, -188 + i * 16, 72, 6, C["mac"])
    p.rect(-27, -190, 54, 10, C["mac_dk"])
    p.rect(-6, -214, 12, 16, C["gold_dk"])          # uraeus


def hat_kidaris(p):
    p.rect(-26, -246, 52, 58, C["per_red"])
    p.rect(-26, -214, 52, 10, C["gold"])
    p.rect(-26, -246, 52, 8, C["gold"])


def hat_persian(p):
    p.rect(-28, -214, 56, 28, C["per_red"])
    p.rect(-28, -196, 56, 8, C["per_dk"])


def hat_hood(p):
    p.rect(-30, -196, 60, 20, C["mac_dk"])


def beard_aristotle(p):
    p.rect(-14, -156, 50, 62, C["white"])            # big square beard
    p.rect(-4, -148, 26, 6, C["stone_dk"])           # mouth line
    p.rect(-30, -178, 10, 24, C["white"])            # side hair
    p.rect(-6, -182, 34, 5, C["stone_dk"])           # brow


def beard_philip(p):
    p.rect(-8, -156, 38, 28, C["hair"])
    p.rect(3, -176, 14, 14, C["black"])              # eyepatch (lost an eye at Methone)
    p.seg(-28, -184, 30, -164, 4, C["black"])


def beard_dark(p):
    p.rect(-6, -156, 36, 30, C["black"])


def beard_porus(p):
    p.rect(-6, -154, 34, 22, C["black"])


def held_spear(ag, length=230, color=None):
    ag.seg(0, 52, 0, 52 - length, 6, color or C["wood"])
    ag.tri((-8, 52 - length), (8, 52 - length), (0, 52 - length - 22), C["stone_dk"])


def held_sword(ag):
    ag.rect(-4, 48, 8, 10, C["gold_dk"])
    ag.rect(-12, 46, 24, 5, C["gold_dk"])
    ag.rect(-4, 50, 8, 70, C["stone"])


def held_scroll(ag):
    ag.rect(-22, 44, 44, 20, C["sand_lt"])
    ag.rect(-26, 42, 8, 24, C["sand_dk"])
    ag.rect(18, 42, 8, 24, C["sand_dk"])


def alexander(g, x, y, sc=1.0, facing=1, t=0.0, hat=hat_alex_helmet, **kw):
    kw.setdefault("cape", C["cape"])
    kw.setdefault("cape_ang", 8 + 5 * math.sin(t * 7))
    kw.setdefault("belt", C["gold"])
    return person(g, x, y, sc, facing, body=C["mac"], hat=hat, **kw)


# ── horse ─────────────────────────────────────────────────────────────────────
def horse(g, x, y, sc=1.0, facing=1, t=0.0, rear=0.0, gallop=0.0, gait=2.4, color=None,
          mane=None, star=True, rider=None, toss=0.0, squash=0.0, cloth=None, eye="open", kick=0.0):
    """Block horse, feet at (x, y), faces +x at facing=1.  rear = degrees (front up)."""
    color = color or C["horse"]
    mane = mane or C["mane"]
    far = shade(color, 0.72) if color != C["horse"] else (20, 20, 24)
    p = g.sub(x, y, sc=sc, sx=facing * (1 + 0.5 * squash), sy=1 - squash)
    bob = -abs(math.sin(t * gait * math.pi)) * 14 * gallop
    q = p.sub(-80, bob, rot=-rear).sub(80, 0)
    ph = t * gait * 2 * math.pi
    rr = clamp(rear / 25.0)

    def leg_ang(i):
        offs = (0.0, 0.6, math.pi, math.pi + 0.6)[i]
        a = math.sin(ph + offs) * 42 * gallop
        if i >= 2:          # front legs paw when rearing
            a = lerp(a, -55 - 30 * math.sin(t * 13 + i) * kick, rr)
        else:               # hind legs stay planted
            a += rear
        return a

    hips = ((-74, -112), (-60, -112), (72, -112), (86, -112))
    # far legs
    for i in (1, 3):
        lg = q.sub(hips[i][0], hips[i][1], rot=leg_ang(i))
        lg.rect(-10, 0, 20, 112, far)
        lg.rect(-11, 100, 22, 12, C["black"])
    # tail
    tg = q.sub(-100, -160, rot=38 + 14 * math.sin(t * 6.0) + 20 * gallop)
    tg.rect(-9, 0, 18, 78, mane)
    # body
    q.rect(-104, -172, 208, 76, color)
    if cloth:
        q.rect(-40, -174, 70, 52, cloth)
        q.rect(-40, -130, 70, 8, C["gold"])
    if rider:
        rider(q)
    # near legs
    for i in (0, 2):
        lg = q.sub(hips[i][0], hips[i][1], rot=leg_ang(i))
        lg.rect(-11, 0, 22, 112, color)
        lg.rect(-12, 100, 24, 12, C["black"])
    # neck + head
    ng = q.sub(84, -150, rot=28 - toss)
    ng.rect(-22, -96, 44, 110, color)
    ng.rect(-32, -98, 14, 96, mane)                   # mane
    hg = ng.sub(0, -86, rot=62)
    hg.rect(-14, -20, 84, 40, color)
    hg.rect(50, -18, 22, 36, shade(color, 1.35) if color == C["horse"] else shade(color, 0.85))
    hg.tri((-12, -20), (6, -20), (-6, -42), color)    # ear
    hg.rect(2, -30, 18, 12, mane)                     # forelock
    if star:
        hg.poly([(14, -14), (20, -8), (14, -2), (8, -8)], C["white"])   # white star
    if eye == "wide":
        hg.rect(26, -14, 14, 14, C["white"])
        hg.rect(31, -10, 6, 6, C["black"])
    else:
        hg.rect(28, -12, 9, 8, C["white"])
        hg.rect(32, -10, 4, 5, C["black"])
    return q


def rider_alex(t, hat=hat_alex_helmet, arm_f=-40, held=None, eyes="open", hat_cb=None, sc=0.92):
    def _r(q):
        alexander(q, 2, -170 + 52 * sc, sc, 1, t, hat=hat_cb or hat, sit=True, arm_f=arm_f, held=held,
                  eyes=eyes, cape_ang=28 + 8 * math.sin(t * 14))
    return _r


# ── elephant ─────────────────────────────────────────────────────────────────
def elephant(g, x, y, sc=1.0, facing=1, t=0.0, walk=0.0, rear=0.0, trunk_up=0.0, howdah=None,
             color=None, eye="open"):
    color = color or C["ele"]
    dk = shade(color, 0.8)
    p = g.sub(x, y, sc=sc, sx=facing)
    bob = -abs(math.sin(t * 5)) * 8 * walk
    q = p.sub(-130, bob, rot=-rear).sub(130, 0)
    ph = t * 5
    legs = ((-120, 1.0), (40, 0.0), (-80, 0.0), (90, 1.0))
    for i, (lx, o) in enumerate(legs):
        a = math.sin(ph + o * math.pi) * 16 * walk
        if i == 3 or i == 1:
            a = lerp(a, -40, clamp(rear / 20))
        lg = q.sub(lx, -120, rot=a)
        lg.rect(-26, 0, 52, 120, dk if i < 2 else color)
        lg.rect(-26, 108, 52, 12, shade(color, 1.15))
    q.rect(-160, -300, 300, 190, color)
    q.rect(-160, -300, 300, 22, dk)
    tg = q.sub(-160, -270, rot=25 + 10 * math.sin(t * 4))
    tg.rect(-5, 0, 10, 70, dk)
    # head
    q.rect(110, -330, 110, 150, color)
    eg = q.sub(112, -312, rot=-8 * math.sin(t * 6))
    eg.rect(-20, 0, 66, 120, dk)                      # ear
    if eye == "wide":
        q.rect(176, -296, 22, 20, C["white"])
        q.rect(184, -290, 9, 9, C["black"])
    else:
        q.rect(182, -294, 12, 12, C["black"])
    q.tri((196, -200), (262, -168), (202, -184), C["white"])   # tusk
    # trunk: chain of segments
    sg = q.sub(196, -200)
    ang = 0.0
    for i in range(5):
        a = 8 + 6 * math.sin(t * 4 + i * 0.7)
        a = lerp(a, -38, trunk_up)
        ang += a
        sg = sg.sub(0, 0, rot=-ang if trunk_up > 0.5 else a)
        sg.rect(-16 + i, 0, 32 - 2 * i, 38, color)
        sg = sg.sub(0, 34)
    if howdah:
        q.rect(-110, -340, 180, 44, C["per_red"])
        q.rect(-110, -330, 180, 8, C["gold"])
        howdah(q)
        q.rect(-110, -312, 180, 22, C["saffron"])
    return q


# ── chariot ──────────────────────────────────────────────────────────────────
def chariot(g, x, y, sc=1.0, facing=1, t=0.0, speed=0.0, driver=None, scythe=False, eye="open",
            hcolor=(236, 228, 212)):
    p = g.sub(x, y, sc=sc, sx=facing)
    horse(p, 230, 0, 0.78, 1, t, gallop=clamp(speed), color=hcolor, mane=(140, 120, 90), star=False,
          eye=eye)
    p.seg(40, -70, 170, -90, 10, C["wood_dk"])
    if driver:
        driver(p)
    p.rect(-80, -130, 130, 84, C["per"])
    p.rect(-80, -130, 130, 12, C["gold"])
    p.rect(-80, -60, 130, 10, C["gold"])
    wg = p.sub(-20, -44, rot=-t * 600 * speed)
    wg.circle(0, 0, 44, C["wood_dk"])
    wg.circle(0, 0, 34, C["wood"])
    wg.rect(-34, -4, 68, 8, C["wood_dk"])
    wg.rect(-4, -34, 8, 68, C["wood_dk"])
    if scythe:
        p.tri((-20, -50), (-110, -36), (-20, -38), C["stone"])
        p.tri((-20, -50), (70, -36), (-20, -38), C["stone"])
    if speed > 0.4:
        for i in range(5):
            ly = -150 + i * 32
            L = 120 + 60 * math.sin(i * 2.3 + t * 30)
            p.rect(-120 - L, ly, L, 8, C["white"])
    return p


def darius_driver(t, eyes="open", hat=True, arm_f=-20):
    def _d(p):
        person(p, -15, -64, 0.9, 1, body=C["per"], hat=hat_kidaris if hat else None,
               beard=beard_dark, eyes=eyes, arm_f=arm_f, arm_b=-30, belt=C["gold"])
    return _d


# ── simple soldiers & formations ─────────────────────────────────────────────
def soldier(g, x, y, sc, side, facing=1, t=0.0, phase=0.0, march=1.0, squash=0.0, spear=True,
            run=0.0, sit=False, sweat=False):
    bob = abs(math.sin((t * 4 + phase) * math.pi)) * 8 * max(march, run)
    p = g.sub(x, y - bob, sc=sc, sx=facing * (1 + 0.5 * squash), sy=1 - squash)
    if side == "mac":
        body, helm, legc = C["mac"], C["gold"], C["mac_dk"]
    elif side == "per":
        body, helm, legc = C["per"], C["per_red"], C["per_dk"]
    elif side == "egy":
        body, helm, legc = C["white"], C["black"], C["skin_dk"]
    elif side == "ind":
        body, helm, legc = C["saffron"], C["white"], C["wood"]
    else:
        body, helm, legc = C["grey"], C["stone_dk"], C["black"]
    sw = math.sin((t * 4 + phase) * math.pi) * (22 * march + 40 * run)
    if sit:
        p.rect(-26, -40, 60, 18, legc)
    else:
        p.sub(-10, -50, rot=sw).rect(-9, 0, 18, 50, legc)
        p.sub(10, -50, rot=-sw).rect(-9, 0, 18, 50, legc)
    yo = 40 if sit else 0
    if spear and side in ("mac", "per", "ind") and not sit:
        L = 300 if side == "mac" else 200
        p.seg(22, -40, 22 + L * 0.18, -40 - L, 6, C["wood"])
        p.tri((22 + L * 0.18 - 7, -40 - L), (22 + L * 0.18 + 7, -40 - L), (22 + L * 0.18 + 3, -62 - L),
              C["stone_dk"])
    p.rect(-26, -128 + yo, 52, 80, body)
    p.rect(-23, -178 + yo, 46, 50, C["skin"] if side != "egy" else C["skin_dk"])
    p.rect(8, -160 + yo, 6, 8, C["black"])
    if side == "mac":
        p.rect(-25, -184 + yo, 50, 24, helm)
        p.rect(-10, -198 + yo, 20, 14, C["gold_dk"])
        if not sit:
            p.circle(18, -92, 26, C["gold"])
            p.circle(18, -92, 12, C["mac_dk"])
    elif side == "per":
        p.rect(-25, -200 + yo, 50, 36, helm)
        if not sit:
            p.rect(6, -124, 30, 64, C["sand_dk"])
    elif side == "egy":
        p.rect(-25, -184 + yo, 50, 20, helm)
        p.rect(-25, -184 + yo, 10, 44, helm)
    elif side == "ind":
        p.rect(-25, -192 + yo, 50, 22, helm)
    if sweat:
        p.poly([(-30, -170 + yo), (-24, -160 + yo), (-30, -152 + yo), (-36, -160 + yo)], C["sea_lt"])
    return p


def formation(g, x0, y0, rows, cols, dx, dy, sc, side, facing=1, t=0.0, march=1.0, run=0.0,
              stagger=0.5, offset_fn=None, spear=True):
    for r in range(rows):
        for c in range(cols):
            x = x0 + c * dx + (r % 2) * dx * stagger
            y = y0 + r * dy
            ox, oy, sq = (0, 0, 0)
            if offset_fn:
                res = offset_fn(r, c)
                if res is None:
                    continue
                ox, oy, sq = res
            soldier(g, x + ox, y + oy, sc, side, facing, t, phase=(r * 0.37 + c * 0.53),
                    march=march, run=run, squash=sq, spear=spear)


def debris(g, t, t0, n, x0, y0, seed, colors, size=26, spread=700, vy=(-1300, -500), grav=2600,
           life=1.6, xspread=30):
    dt = t - t0
    if dt < 0 or dt > life:
        return
    rng = random.Random(seed)
    for i in range(n):
        vx = rng.uniform(-spread, spread)
        v = rng.uniform(*vy)
        x = x0 + rng.uniform(-xspread, xspread) + vx * dt
        y = y0 + v * dt + 0.5 * grav * dt * dt
        s = size * rng.uniform(0.6, 1.3)
        g.sub(x, y, rot=rng.uniform(-500, 500) * dt).crect(0, 0, s, s, colors[i % len(colors)])


def flying_man(g, t, t0, x0, y0, vx, vy, side="mac", seed=1, sc=0.5, grav=2600, spin=700):
    dt = t - t0
    if dt < 0 or dt > 1.6:
        return
    x = x0 + vx * dt
    y = y0 + vy * dt + 0.5 * grav * dt * dt
    gg = g.sub(x, y, rot=spin * dt)
    soldier(gg, 0, 90, sc, side, 1, t, spear=False, march=0)


def exclaim(g, x, y, t, t0, dur=0.9, s=1.0, txt="!"):
    u = t - t0
    if u < 0 or u > dur:
        return
    k = back_out(u / 0.18) * s
    gg = g.sub(x, y, sc=k)
    gg.rect(-34, -44, 68, 88, C["white"])
    gg.text(0, 0, txt, 70, C["cape"])


def sun(g, x, y, r, t, color=None):
    color = color or C["gold"]
    for i in range(8):
        a = i * 45 + t * 25
        rg = g.sub(x, y, rot=a)
        rg.rect(r + 14, -9, 40, 18, color)
    g.circle(x, y, r, color)


def ground(R, y, color, top_color=None):
    R.rect(-50, y, W + 100, H - y + 50, color)
    if top_color:
        R.rect(-50, y, W + 100, 14, top_color)


def sign(g, x, y, txt, size=40, t=0.0, t0=-9, color=None, tcolor=None, post=True, w=None):
    u = t - t0
    if u < 0:
        return
    k = back_out(u / 0.25)
    gg = g.sub(x, y, sc=1, sy=k)
    w = w or (len(txt) * size * 0.68 + 40)
    if post:
        gg.rect(-7, -110, 14, 110, C["wood_dk"])
    gg.rect(-w / 2, -170, w, size + 34, color or C["wood"])
    gg.text(0, -170 + (size + 34) / 2, txt, size, tcolor or C["white"])


# ════════════════════════════════════════════════════════════════════════════
#  THE LOOP SHOT: Bucephalus on a plain background.  th = 0 is the loop point.
# ════════════════════════════════════════════════════════════════════════════
REAR_PERIOD = 1.5


def horse_wild_params(th, amp=1.0):
    ph = 2 * math.pi * th / REAR_PERIOD
    rear = 26 * (0.5 - 0.5 * math.cos(ph)) * amp
    toss = 14 * math.sin(ph) * amp
    sq = 0.07 * ((0.5 + 0.5 * math.cos(ph)) ** 8) * amp
    return rear, toss, sq


def horse_shot(R, th, facing=-1, x=560, amp=1.0, eye="wide"):
    rear, toss, sq = horse_wild_params(th, amp)
    R.rect(x - 230, 1428, 470, 26, C["cream_dk"])          # ground shadow
    horse(R, x, 1440, 1.6, facing, th, rear=rear, toss=toss, squash=sq, kick=amp, eye=eye)


# ════════════════════════════════════════════════════════════════════════════
#  SCENES (t = local seconds)
# ════════════════════════════════════════════════════════════════════════════
def scene_horse(R, t):
    fill_bg(R, C["cream"])
    # sun pops in at 3.0 (right side) -> shadow falls to the left
    sun_k = back_out(prog(t, 3.0, 3.35))
    if sun_k > 0:
        sun(R.sub(860, 470, sc=sun_k), 0, 0, 80, t)
    amp = 1.0 - ease_io(prog(t, 4.7, 5.3))
    hx = 560 + ease_in(prog(t, 6.05, 6.95)) * 1000
    facing = lerp(-1, 1, ease_io(prog(t, 4.7, 5.2)))
    if abs(facing) < 0.06:
        facing = 0.06 if facing >= 0 else -0.06
    # scary shadow in front of the horse
    sh = ease_out(prog(t, 3.05, 3.5))
    if sh > 0:
        R.rect(hx - 90 - 420 * sh, 1432, 420 * sh + 150, 22, C["cream_dk"])
        R.poly([(hx - 90 - 420 * sh, 1432), (hx - 90 - 300 * sh, 1432), (hx - 90 - 360 * sh, 1380 + 40 * (1 - sh))],
               C["cream_dk"])
    else:
        R.rect(hx - 230, 1428, 470, 26, C["cream_dk"])
    rear, toss, sq = horse_wild_params(t + HOOK, amp)
    mounted = t >= 5.95
    gallop = ease_io(prog(t, 5.95, 6.3))
    rider = rider_alex(t, hat=hat_circlet, arm_f=-120, sc=0.72) if mounted else None
    horse(R, hx, 1440, 1.6, facing, t + HOOK, rear=rear, toss=toss, squash=sq + wobble(t, 5.95, 0.4, 0.12),
          kick=amp, eye="wide" if t < 5.0 else "open", rider=rider, gallop=gallop,
          cloth=C["mac"] if mounted else None)
    exclaim(R, 330, 980, t, 3.2, 1.2)
    # bucked-off groom gag
    if 0.3 < t < 1.6:
        dt = t - 0.3
        gx, gy = 640 + 760 * dt, 1120 - 1500 * dt + 1300 * dt * dt
        gg = R.sub(gx, gy, rot=-520 * dt)
        person(gg, 0, 95, 0.9, 1, body=(150, 120, 90), eyes="x", arm_f=-150, arm_b=150)
    # young Alexander walks in
    if 1.5 <= t < 5.95:
        ax = lerp(-120, 250, ease_out(prog(t, 1.55, 2.6)))
        ax = lerp(ax, 330, ease_io(prog(t, 4.45, 4.75)))
        walking = (1.55 < t < 2.6) or (4.45 < t < 4.75)
        jump = prog(t, 5.6, 5.95)
        ay = 1440
        arm = -20 if t < 4.5 else -95
        if jump > 0:
            ax = lerp(330, 520, ease_io(jump))
            ay = 1440 - math.sin(jump * math.pi) * 260 - jump * 230
            arm = -160
        alexander(R, ax, ay, 1.15, 1, t, hat=hat_circlet, walk=t * 2.2, walk_amp=28 if walking else 0,
                  squash=wobble(t, 2.6, 0.4, 0.15) + wobble(t, 5.55, 0.25, 0.2), arm_f=arm)
    # dust as they ride off
    for i in range(6):
        u = t - 6.1 - i * 0.1
        if 0 < u < 0.6:
            s = 50 * (1 - u / 0.6)
            R.crect(hx - 170 - i * 60 - 120 * u, 1420 - 60 * u, s, s, C["cream_dk"])


def scene_aristotle(R, t):
    if t < 3.9:
        fill_bg(R, C["sky"])
        ground(R, 1450, C["sand"], C["sand_dk"])
        # temple facade
        R.tri((110, 1010), (970, 1010), (540, 900), C["stone"])
        R.rect(110, 1010, 860, 34, C["stone_dk"])
        for cx in (170, 370, 710, 910):
            R.rect(cx - 34, 1044, 68, 406, C["stone"])
            R.rect(cx - 44, 1044, 88, 18, C["stone_dk"])
            R.rect(cx - 12, 1070, 8, 370, C["stone_dk"])
        R.rect(90, 1430, 900, 24, C["stone_dk"])
        # stool + young Alexander
        R.rect(250, 1360, 150, 90, C["wood"])
        nod = math.sin(t * 9) * 3 if t > 2.4 else 0
        alexander(R, 330, 1360 + nod, 1.25, 1, t, hat=hat_circlet, sit=True, arm_f=-20)
        # Aristotle slides in
        ax = lerp(1300, 740, back_out(prog(t, 0.0, 0.7)))
        gest = math.sin(t * 7) * 30 if t > 0.9 else 0
        person(R, ax, 1450, 1.5, -1, body=C["stone"], legs_c=C["stone_dk"], beard=beard_aristotle,
               arm_f=-70 + gest, arm_b=10, held=held_scroll, squash=wobble(t, 0.7, 0.4, 0.15) + wobble(t, 0.9, 0.5, 0.12))
        # "THAT Aristotle" sparkles
        for i in range(6):
            u = t - 0.95 - i * 0.07
            if 0 < u < 0.6:
                a = i * 60
                r = 160 + 160 * u
                s = 28 * (1 - u / 0.6)
                R.sub(ax + math.cos(math.radians(a)) * r, 1220 + math.sin(math.radians(a)) * r, rot=45).crect(
                    0, 0, s, s, C["gold"])
        # topic icons pop in (philosophy / science / Homer)
        icons = [(2.4, 300), (2.85, 540), (3.3, 780)]
        for i, (t0, ix) in enumerate(icons):
            k = back_out(prog(t, t0, t0 + 0.3))
            if k <= 0:
                continue
            ig = R.sub(ix, 1160, sc=k)
            ig.rect(-80, -80, 160, 160, C["white"])
            if i == 0:   # philosophy: a big "?"
                ig.text(0, 0, "?", 120, C["mac"])
            elif i == 1:  # science: flask
                ig.rect(-12, -56, 24, 40, C["mac_dk"])
                ig.poly([(-12, -16), (12, -16), (50, 52), (-50, 52)], C["mac"])
                ig.rect(-34, 22, 68, 30, C["sea_lt"])
            else:         # Homer: scroll
                held_scroll(ig.sub(0, -100, sc=2.6))
    else:
        # night: the Iliad under his pillow (Plutarch)
        fill_bg(R, C["night"])
        R.circle(840, 1000, 70, C["sand_lt"])
        R.circle(870, 985, 62, C["night"])
        for i, (sx, sy) in enumerate(((150, 960), (300, 1010), (620, 940), (980, 1120), (480, 1080))):
            k = 6 + 3 * math.sin(t * 8 + i)
            R.crect(sx, sy, k, k, C["white"])
        R.rect(0, 1560, W, 400, (40, 44, 90))
        R.rect(170, 1380, 760, 110, C["wood"])
        R.rect(150, 1300, 40, 260, C["wood_dk"])
        R.rect(910, 1340, 40, 220, C["wood_dk"])
        R.rect(180, 1340, 150, 50, C["white"])                       # pillow
        R.rect(210, 1376, 120, 26, C["sand_lt"])                       # the Iliad scroll
        R.rect(204, 1372, 10, 34, C["sand_dk"])
        R.text(270, 1389, "ILIAD", 20, C["wood_dk"])
        R.rect(150, 1392, 70, 8, C["stone"])                          # dagger
        R.rect(212, 1386, 10, 20, C["gold_dk"])
        breathe = math.sin(t * 3) * 4
        R.rect(330, 1340 - breathe, 600, 66 + breathe, C["mac"])        # blanket over Alexander
        R.rect(330, 1340 - breathe, 600, 12, C["gold"])
        hg = R.sub(262, 1342, sc=1.15)                                   # his head on the pillow
        hg.rect(-27, -56, 54, 56, C["skin"])
        hg.rect(-29, -60, 58, 14, C["hair"])
        hg.rect(6, -30, 9, 3, C["black"])
        hg.rect(18, -30, 9, 3, C["black"])
        hat_circlet(hg.sub(0, 134))
        for i in range(3):
            u = ((t - 3.9) * 0.9 + i * 0.33) % 1.0
            R.text(360 + i * 30 + u * 140, 1260 - u * 220, "Z", 50 + i * 12, C["white"])


def scene_philip(R, t):
    fill_bg(R, C["sky"])
    # theatre at Aegae: stone seating rows
    for i in range(5):
        R.rect(-20, 960 + i * 70, W + 40, 52, C["stone"] if i % 2 == 0 else C["stone_dk"])
    ground(R, 1310, C["sand"], C["sand_dk"])
    R.rect(0, 1310, W, 30, C["wood_dk"])
    # army marches in behind for "Time to go big"
    army = ease_out(prog(t, 4.45, 5.0))
    if army > 0:
        formation(R, -200 + 220 * army, 1250, 3, 9, 150, 55, 0.55, "mac", 1, t, march=1)
    # Philip
    fall = ease_in(prog(t, 1.95, 2.35))
    if t < 2.9:
        px = 690
        pg = R.sub(px - 60, 1450, rot=-95 * fall).sub(60, 0)
        crown_on = t < 1.95
        person(pg, 0, 0, 1.45, -1, body=(150, 40, 60), hat=hat_crown if crown_on else None,
               beard=beard_philip, eyes="x" if t > 1.95 else "open",
               arm_f=-140 + 40 * math.sin(t * 8) if t < 1.7 else -20, arm_b=20, belt=C["gold"],
               mouth="o" if 1.75 < t < 2.4 else "smile", squash=wobble(t, 2.35, 0.4, 0.14))
        # dagger flies in
        if 1.65 < t < 1.95:
            dx = lerp(1150, 720, prog(t, 1.65, 1.95))
            R.rect(dx, 1260, 70, 10, C["stone"])
            R.rect(dx + 70, 1252, 12, 26, C["black"])
        exclaim(R, 700, 1100, t, 1.75, 0.6)
    # curtain drops (tasteful exit)
    cur = ease_out(prog(t, 2.55, 2.95)) * (1 - ease_io(prog(t, 4.2, 4.6)))
    if cur > 0:
        cy = lerp(-40, 1470, cur)
        R.rect(470, -40, 700, cy + 40, C["cape"])
        for i in range(6):
            R.rect(500 + i * 105, -40, 18, cy + 40, shade(C["cape"], 0.8))
        R.rect(470, cy - 30, 700, 30, C["gold"])
    # crown flight to Alexander
    if 1.95 <= t < 3.2:
        u = prog(t, 1.95, 3.2)
        cx = lerp(690, 330, ease_io(u))
        cy = lerp(1170, 1195, u) - math.sin(u * math.pi) * 420
        cg = R.sub(cx, cy, rot=u * 720, sc=1.4)
        cg.rect(-30, -14, 60, 18, C["gold"])
        for c0 in (-21, 0, 21):
            cg.tri((c0 - 9, -14), (c0 + 9, -14), (c0, -38), C["gold"])
    # Alexander
    grow = back_out(prog(t, 4.5, 5.0))
    ax = lerp(330, 540, ease_io(prog(t, 4.4, 4.8)))
    sc = lerp(1.35, 2.0, grow)
    hat = hat_crown if t >= 3.2 else hat_circlet
    alexander(R, ax, 1450, sc, 1, t, hat=hat, arm_f=-150 if t > 4.6 else -15,
              squash=wobble(t, 3.2, 0.45, 0.2) + wobble(t, 4.9, 0.5, 0.18),
              eyes="wide" if 2.0 < t < 3.0 else "open", held=held_sword if t > 4.6 else None)
    # AGE 20 badge
    k = back_out(prog(t, 3.3, 3.6))
    if k > 0 and t < 4.4:
        bg = R.sub(330, 1000, sc=k, rot=-8)
        bg.rect(-120, -60, 240, 120, C["gold"])
        bg.text(0, 0, "AGE 20", 60, C["black"])


def scene_granicus(R, t):
    sx, sy = shake(t, 3.75, 0.5, 18)
    R = R.sub(sx, sy)
    fill_bg(R, C["sky"])
    ground(R, 1000, C["sand_dk"])
    R.rect(-50, 1235, W + 100, 150, C["sea"])
    for i in range(7):
        x = ((i * 190 + t * 160) % (W + 200)) - 100
        R.rect(x, 1270 + (i % 3) * 36, 90, 8, C["sea_lt"])
    R.rect(-50, 1385, W + 100, H, C["sand"])
    # Persian army on the far bank
    flee = prog(t, 4.5, 5.6)

    def per_off(r, c):
        if flee > 0:
            return (ease_in(flee) * 1300 * (1 + 0.15 * ((r + c) % 3)), 0, 0)
        return (0, 0, 0)
    formation(R, 380, 1080, 3, 6, 120, 55, 0.5, "per", -1 if flee <= 0 else 1, t, march=0.3,
              run=1.0 if flee > 0 else 0, offset_fn=per_off)
    # axe man & crest chop
    if t < 4.6:
        axg = person(R, 640, 1200, 0.95, -1, body=C["per"], hat=hat_persian, beard=beard_dark,
                     arm_f=lerp(-170, 40, ease_in(prog(t, 4.05, 4.25))) if t > 3.9 else -170,
                     eyes="wide" if t > 4.3 else "open",
                     held=lambda ag: (ag.rect(-4, 40, 8, 90, C["wood"]), ag.rect(-30, 104, 30, 34, C["stone"])))
    # Macedonian cavalry & Alexander charge
    ch = ease_io(prog(t, 2.7, 3.8))
    ax = lerp(260, 520, ch)
    ay = lerp(1640, 1215, ch)
    asc = lerp(0.95, 0.8, ch)
    splash = 3.0 < t < 3.6
    crest = t < 4.2
    hat = hat_alex_helmet if crest else hat_alex_nocrest
    formation(R, -60 + 120 * ch, 1700 - 60 * ch, 2, 4, 140, 70, 0.6, "mac", 1, t, march=1)
    horse(R, ax, ay, asc, 1, t, gallop=1.0 if 2.6 < t < 4.0 else 0.15, cloth=C["mac"],
          rider=rider_alex(t, hat=hat, arm_f=-150 if t > 2.6 else -30, held=held_sword,
                           eyes="wide" if 4.15 < t < 4.6 else "open"))
    if splash:
        debris(R, t, 3.0, 14, ax, 1300, 7, [C["sea_lt"], C["white"]], 22, 380, (-900, -300), 2600, 0.6)
    debris(R, t, 3.75, 12, 560, 1150, 3, [C["per"], C["per_red"], C["gold"]], 26)
    # chopped crest flies off
    if t >= 4.2:
        dt = t - 4.2
        cg = R.sub(ax + 40 + 500 * dt, ay - 230 - 900 * dt + 1500 * dt * dt, rot=600 * dt)
        cg.rect(-17, -15, 34, 22, C["gold_dk"])
        cg.rect(-15, -27, 30, 12, C["cape"])
    exclaim(R, ax + 10, ay - 360, t, 4.2, 0.5)


def scene_issus(R, t):
    fill_bg(R, C["sky"])
    for mx, mh, c in ((120, 260, (150, 140, 170)), (420, 330, (130, 120, 155)), (780, 280, (150, 140, 170)),
                      (1040, 220, (130, 120, 155))):
        R.tri((mx - 260, 1000), (mx + 260, 1000), (mx, 1000 - mh), c)
    ground(R, 1000, C["sand"])
    # huge Persian army: rows pop in for "with a huge army"
    run = prog(t, 2.6, 3.6)
    rows_shown = 2 + int(clamp((t - 0.6) / 0.25, 0, 5))

    def off(r, c):
        if r >= rows_shown:
            return None
        sq = wobble(t, 0.6 + (r - 2) * 0.25, 0.3, 0.2) if r >= 2 else 0
        return (ease_in(run) * 1400 * (1 + 0.2 * ((r * 3 + c) % 4)), 0, sq)
    formation(R, 60, 1030, 7, 9, 115, 34, 0.42, "per", -1 if run <= 0 else 1, t, march=0.2,
              run=1.0 if run > 0 else 0, offset_fn=off)
    # Macedonian phalanx
    formation(R, -40, 1560, 3, 5, 120, 60, 0.6, "mac", 1, t, march=0.6)
    alexander(R, 250, 1700, 1.2, 1, t, arm_f=-20 if t < 4.4 else -170,
              held=None, eyes="wide" if 1.9 < t < 2.6 else "open", squash=wobble(t, 4.4, 0.4, 0.12))
    # Darius chariot: proud -> panic -> zoom off right
    flee = ease_in(prog(t, 2.2, 2.75))
    face = -1 if t < 2.2 else 1
    dx = lerp(720 if face == -1 else 560, 1700, flee)
    chariot(R, dx, 1430, 1.0, face, t, speed=1.0 if t > 2.2 else 0.0,
            driver=darius_driver(t, eyes="wide" if t > 1.9 else "open", hat=t < 2.35,
                                 arm_f=-170 if t > 1.9 else -40),
            eye="wide" if t > 1.9 else "open")
    exclaim(R, 690, 1120, t, 1.9, 0.5)
    # hat flies off & floats down
    if t >= 2.35:
        dt = t - 2.35
        hx = 640 + 180 * dt
        hy = min(1440, 1180 - 700 * dt + 900 * dt * dt)
        hg = R.sub(hx, hy, rot=min(dt, 1.4) * 400 if hy < 1440 else 560)
        hg.rect(-26, -58, 52, 58, C["per_red"])
        hg.rect(-26, -26, 52, 10, C["gold"])
    # dust trail
    for i in range(8):
        u = t - 2.3 - i * 0.06
        if 0 < u < 0.7:
            s = 60 * (1 - u / 0.7)
            R.crect(dx - 200 - i * 70, 1410 - 40 * u, s, s, C["sand_dk"])
    # the family left behind
    k = back_out(prog(t, 3.0, 3.35))
    if k > 0:
        tg = R.sub(830, 1500, sy=k)
        tg.tri((-170, 0), (170, 0), (0, -260), C["per"])
        tg.tri((-50, 0), (50, 0), (0, -130), C["per_dk"])
        tg.rect(-170, -30, 340, 14, C["gold"])
        for i, (fx, fs, col) in enumerate(((-120, 0.75, C["per"]), (-40, 0.7, C["per_red"]),
                                           (50, 0.45, C["per"]), (110, 0.4, C["per_red"]))):
            if t > 3.15 + i * 0.12:
                person(R, 830 + fx, 1640, fs, -1, body=col, eyes="wide",
                       squash=wobble(t, 3.15 + i * 0.12, 0.3, 0.2),
                       hat=hat_persian if i == 0 else None)
        if t > 3.6:
            R.rect(760, 1200, 140, 100, C["white"])
            R.text(830, 1250, "?!", 64, C["per"])
    if t > 4.4:
        R.rect(260, 1290, 140, 90, C["white"])
        R.text(330, 1335, "...", 64, C["black"])


def scene_tyre(R, t):
    sx, sy = shake(t, 3.1, 0.9, 12)
    R = R.sub(sx, sy)
    fill_bg(R, C["sky"])
    R.rect(-50, 1120, W + 100, H, C["sea"])
    for i in range(9):
        x = ((i * 170 + t * 90) % (W + 200)) - 100
        R.rect(x, 1180 + (i % 4) * 90, 80, 8, C["sea_lt"])
    R.rect(-50, 1080, 250, H, C["sand"])                         # mainland
    # island city of Tyre
    R.rect(650, 1180, 430, 300, C["sand_dk"])
    crumble = t >= 3.1
    rng = random.Random(5)
    for i in range(7):
        bx = 680 + i * 56
        for j in range(4):
            if crumble and (i + j) % 2 == 0:
                continue
            R.rect(bx, 1180 - (j + 1) * 46, 50, 44, C["stone"] if (i + j) % 3 else C["stone_dk"])
    for tx in (680, 980):
        if not crumble or tx == 980:
            R.rect(tx, 900, 70, 280, C["stone_dk"])
            for k in range(3):
                R.rect(tx + k * 26, 880, 18, 20, C["stone_dk"])
    if crumble:
        for n, t0 in enumerate((3.1, 3.45, 3.85)):
            debris(R, t, t0, 10, 780 + n * 90, 1000, 20 + n, [C["stone"], C["stone_dk"]], 44, 260,
                   (-700, -200), 2600, 1.4)
    # Tyrians say NO (Tyrian purple!)
    if t < 3.1:
        for i in range(3):
            soldier(R, 760 + i * 90, 996, 0.45, "per", -1, t, march=0.2, spear=False)
        sign(R, 865, 1160, "NO", 70, t, -1.0, color=C["white"], tcolor=C["per"], post=False, w=200)
    # causeway (the mole) grows
    cw = ease_io(prog(t, 0.6, 3.0))
    L = 450 * cw
    R.rect(200, 1290, L, 70, C["sand"])
    R.rect(200, 1356, L, 14, C["sand_dk"])
    for i in range(int(L // 60)):
        R.rect(205 + i * 60, 1296, 50, 6, C["sand_dk"])
    # workers carrying blocks along the causeway
    if 0.6 < t < 3.2:
        for i in range(3):
            u = ((t - 0.6) * 0.8 + i * 0.33) % 1.0
            wx = 210 + u * max(40, L - 20)
            soldier(R, wx, 1300, 0.42, "mac", 1, t, phase=i, march=1, spear=False)
            R.rect(wx - 22, 1220 - 8, 44, 30, C["stone_dk"])
    # siege tower at the end of the causeway
    tw = ease_out(prog(t, 2.6, 3.0))
    if tw > 0:
        sg = R.sub(200 + L - 60, 1300, sy=tw)
        sg.rect(-50, -330, 100, 330, C["wood"])
        for k in range(4):
            sg.rect(-50, -320 + k * 80, 100, 10, C["wood_dk"])
        sg.rect(-4, -420, 8, 90, C["wood_dk"])
        sg.rect(4, -420, 70, 44, C["mac"])
    # month counter
    if 0.7 < t < 3.4:
        m = 1 + int(clamp((t - 0.7) / 2.2, 0, 0.999) * 7)
        cg = R.sub(870, 1650)
        cg.rect(-150, -70, 300, 150, C["white"])
        cg.rect(-150, -70, 300, 36, C["cape"])
        cg.text(0, 28, f"MONTH {m}", 52, C["black"])
    # Macedonian flag raised on the island
    fk = back_out(prog(t, 4.0, 4.4))
    if fk > 0:
        fg = R.sub(860, 1180, sy=fk)
        fg.rect(-6, -300, 12, 300, C["wood_dk"])
        fg.rect(6, -300, 150, 96, C["mac"])
        sun(fg, 81, -252, 22, t * 0)
        soldier(R, 780, 1180, 0.5, "mac", 1, t, march=0, squash=wobble(t, 4.2, 0.4, 0.2))


def scene_egypt(R, t):
    fill_bg(R, (250, 214, 150))
    R.rect(560, 1100, 600, 120, C["sea"])                         # Mediterranean behind Alexandria
    for px, ph in ((150, 330), (360, 240)):
        R.tri((px - ph, 1220), (px + ph, 1220), (px, 1220 - ph), C["sand_dk"])
        R.tri((px, 1220 - ph), (px + ph, 1220), (px, 1220), shade(C["sand_dk"], 0.85))
    ground(R, 1220, C["sand"])
    R.rect(-50, 1760, W + 100, 60, C["sea"])                      # the Nile
    # bowing Egyptians
    for i, ex in enumerate((90, 200, 640, 760)):
        bow = 25 + 20 * math.sin(t * 5 + i) if t < 2.0 else 10
        person(R, ex, 1560 + (i % 2) * 40, 0.75, 1 if ex < 400 else -1, body=C["white"], skin=C["skin_dk"],
               legs_c=C["skin_dk"], lean=bow if ex < 400 else -bow,
               hat=lambda p: (p.rect(-30, -198, 60, 22, C["black"]), p.rect(-30, -198, 12, 48, C["black"])))
    # nemes drops on at 0.2
    drop = ease_out(prog(t, 0.0, 0.3))
    pose = "smug" if t > 3.8 else "open"
    hands = t > 3.8
    alexander(R, 420, 1640, 1.45, 1, t, hat=hat_nemes if t > 0.3 else hat_alex_helmet,
              arm_f=-90 if 0.9 < t < 2.3 else (40 if hands else -10), arm_b=-40 if hands else -8,
              eyes=pose, squash=wobble(t, 0.3, 0.45, 0.2))
    if t <= 0.3:
        hg = R.sub(420, 1640 - 600 * (1 - drop), sc=1.45)
        hat_nemes(hg)
    # city rises (blocks stack up)
    blocks = [(640, 0), (640, 1), (740, 0), (740, 1), (740, 2), (840, 0), (840, 1), (940, 0), (940, 1), (940, 2),
              (1030, 0), (1030, 1)]
    for i, (bx, lvl) in enumerate(blocks):
        t0 = 0.9 + i * 0.1
        u = prog(t, t0, t0 + 0.25)
        if u <= 0:
            continue
        yb = 1220 - lvl * 70 - (1 - ease_in(u)) * 600
        sq = wobble(t, t0 + 0.25, 0.3, 0.15)
        R.sub(bx, yb, sx=1 + sq, sy=1 - sq).rect(-45, -70, 90, 70, C["white"] if (i % 3) else C["stone"])
        R.sub(bx, yb, sx=1 + sq, sy=1 - sq).rect(-12, -46, 24, 46, C["mac"])
    sign(R, 880, 1460, "ALEXANDRIA", 44, t, 2.3, color=C["mac"], tcolor=C["gold"])
    # ...then lots more Alexandrias
    extra = [(150, 1430, 3.8), (960, 1700, 3.95), (700, 1320, 4.1), (300, 1300, 4.25)]
    for x, y, t0 in extra:
        sign(R, x, y, "ALEXANDRIA", 30, t, t0, color=C["mac"], tcolor=C["gold"])


PERSIA_BLOCKS = [(-160 + c * 80, r) for r in range(4) for c in range(5 - r % 2)]


def scene_gaugamela(R, t):
    sx, sy = shake(t, 2.95, 1.0, 16)
    R = R.sub(sx, sy)
    fill_bg(R, C["sky"])
    ground(R, 1250, C["sand_lt"])
    # PERSIA tower in the background, crumbling from 2.9
    base_y, tx = 1250, 560
    for i, (bx, r) in enumerate(PERSIA_BLOCKS):
        x = tx + bx + (r % 2) * 40
        y = base_y - r * 74
        col = C["per"] if (i % 2) else C["per_dk"]
        if t > 2.9:
            rng = random.Random(i)
            dt = t - 2.9 - rng.uniform(0, 0.4)
            if dt > 0:
                x += rng.uniform(-260, 260) * dt
                y = min(base_y - 20 - (i % 3) * 30, y - rng.uniform(100, 500) * dt + 2200 * dt * dt)
                R.sub(x, y - 37, rot=rng.uniform(-300, 300) * min(dt, 0.6)).crect(0, 0, 76, 70, col)
                continue
        R.rect(x - 38, y - 74, 76, 70, col)
    if t < 2.9:
        R.rect(tx - 170, base_y - 4 * 74 - 70, 340, 66, C["gold"])
        R.text(tx, base_y - 4 * 74 - 37, "PERSIA", 50, C["per_dk"])
    else:
        dt = t - 2.9
        cy = min(base_y - 30, base_y - 333 - 300 * dt + 2200 * dt * dt)
        cg = R.sub(tx + 160 * dt, cy, rot=min(dt, 0.8) * 160)
        cg.crect(0, 0, 340, 70, C["gold"])
        cg.text(0, 0, "PERSIA", 50, C["per_dk"])
    # Macedonian lines open lanes for the scythed chariots (true story)
    gap = ease_io(prog(t, 0.4, 0.8)) * (1 - ease_io(prog(t, 2.0, 2.4)))

    def lane(r, c):
        return (0, (-70 if r < 2 else 70) * gap, 0)
    formation(R, 40, 1350, 4, 4, 115, 62, 0.55, "mac", 1, t, march=0.4, offset_fn=lane)
    for i in range(2):
        u = prog(t, 0.6 + i * 0.25, 1.9 + i * 0.25)
        if 0 < u < 1:
            chariot(R, lerp(1300, -500, u), 1490 + i * 10, 0.7, -1, t, speed=1.0, scythe=True,
                    driver=lambda p: soldier(p, -15, -60, 0.8, "per", 1, t, march=0, spear=False))
    # Darius flees, again
    fl = ease_in(prog(t, 1.9, 2.5))
    face = -1 if t < 1.9 else 1
    dx = lerp(900, 1600, fl)
    chariot(R, dx, 1280, 0.62, face, t, speed=1.0 if t > 1.9 else 0.0,
            driver=darius_driver(t, eyes="wide" if t > 1.7 else "open", arm_f=-170 if t > 1.7 else -40),
            eye="wide" if t > 1.7 else "open")
    if 1.75 < t < 2.9:
        k = back_out(prog(t, 1.75, 2.0))
        bg = R.sub(880, 1060, sc=k, rot=10)
        bg.rect(-70, -45, 140, 90, C["cape"])
        bg.text(0, 0, "x2", 56, C["white"])
    # Alexander rides in, triumphant
    ak = ease_out(prog(t, 3.7, 4.2))
    if ak > 0:
        horse(R, lerp(-300, 540, ak), 1820, 1.25, 1, t, gallop=1 - ak * 0.85, cloth=C["mac"],
              rider=rider_alex(t, arm_f=-165, held=held_sword), squash=wobble(t, 4.2, 0.4, 0.12))


def scene_hydaspes(R, t):
    sx, sy = shake(t, 2.8, 0.9, 18)
    R = R.sub(sx, sy)
    fill_bg(R, (150, 168, 180))                                   # monsoon sky
    ground(R, 1180, C["green"], C["green_dk"])
    R.rect(-50, 1260, W + 100, 50, C["sea"])                       # river Hydaspes
    # Porus' elephants
    chaos = t > 2.8
    turn = prog(t, 2.9, 3.0)
    for i, (ex, ey, s) in enumerate(((980, 1250, 0.6), (240, 1250, 0.55))):
        elephant(R, ex, ey, s, -1 if i == 0 else 1, t + i, walk=1, color=C["ele_dk"], trunk_up=0.3 * (i == 1))
    stomp = ease_io(prog(t, 1.6, 2.6))
    ex = lerp(860, 700, stomp)
    if t < 3.75:
        elephant(R, ex, 1620, 1.05, -1, t, walk=1 if 1.6 < t < 3.7 else 0.2,
                 rear=18 * math.sin(clamp((t - 2.0) / 0.8) * math.pi), trunk_up=1.0 if 1.9 < t < 2.8 else 0,
                 eye="wide" if chaos else "open",
                 howdah=lambda q: person(q, -20, -320, 0.95, 1, body=C["saffron"], hat=hat_crown,
                                         beard=beard_porus, skin=C["skin_dk"], arm_f=-150,
                                         eyes="wide" if chaos else "open"))
    # panicked elephant stampedes back through its own lines (true!)
    if 2.8 < t:
        u = ease_in(prog(t, 2.95, 3.8))
        elephant(R, lerp(820, 1500, u), 1500, 0.75, 1, t, walk=1.5, eye="wide")
        exclaim(R, lerp(820, 1500, u) + 120, 1120, t, 2.95, 0.8, txt="!!")
    # flying soldiers of both sides
    for k, (side, vx) in enumerate((("mac", -500), ("ind", 400), ("mac", 650), ("ind", -700), ("mac", 200))):
        flying_man(R, t, 2.8 + k * 0.08, 600 + k * 40, 1560, vx, -1500, side, k, 0.5)
    # Alexander on Bucephalus
    if t < 3.75:
        horse(R, 230, 1700, 1.05, 1, t, gallop=1 if 2.0 < t < 3.0 else 0.2, cloth=C["mac"],
              rider=rider_alex(t, arm_f=-140, held=held_sword, eyes="wide" if 2.8 < t < 3.4 else "open"))
    else:
        # Porus keeps his crown: Alexander (on tiptoes) hands it back to the very tall king
        u = t - 3.75
        person(R, 680, 1700, 2.1, -1, body=C["saffron"], beard=beard_porus, skin=C["skin_dk"],
               hat=hat_crown if u > 0.4 else None, arm_f=-40, eyes="open",
               squash=wobble(t, 3.75 + 0.4, 0.4, 0.12))
        alexander(R, 420, 1700 - 30 * math.sin(clamp(u / 0.4) * math.pi), 1.3, 1, t, arm_f=-160,
                  held=(lambda ag: hat_crown(ag.sub(0, 260, sc=1.0))) if u < 0.4 else None,
                  squash=wobble(t, 3.75, 0.4, 0.15))
        if u > 0.45:
            R.rect(470, 1250, 120, 80, C["white"])
            R.text(530, 1290, "<3", 50, C["cape"])
    # rain
    for i in range(46):
        rx = (i * 97 + t * 260) % (W + 200) - 100
        ry = (i * 211 + t * 1400) % (H + 200) - 100
        R.seg(rx, ry, rx - 14, ry + 60, 4, C["rain"])


def scene_end(R, t):
    # sunset: flat colour bands (no gradients)
    bands = [(250, 140, 84), (244, 112, 80), (214, 84, 92), (160, 64, 104), (100, 50, 108)]
    for i, c in enumerate(bands[::-1]):
        R.rect(-50, -50 + i * 260, W + 100, 300, c)
    R.circle(760, 1260, 150, C["gold"])
    R.rect(-50, 1260, W + 100, 900, (66, 40, 76))
    R.rect(-50, 1260, W + 100, 16, (90, 56, 100))
    # unfinished route: solid gold to his feet, then dotted toward the horizon
    R.rect(-50, 1525, 470, 14, C["gold"])
    for i in range(7):
        R.rect(470 + i * 85, 1525 - i * 36, 40, 14, C["gold"])
    # exhausted army sits down
    for i in range(6):
        sitk = ease_out(prog(t, 0.0 + i * 0.07, 0.35 + i * 0.07))
        x = 40 + (i % 3) * 95
        y = 1640 + (i // 3) * 110
        if sitk < 1:
            soldier(R, x, y, 0.62, "mac", 1, t, march=0, squash=0.25 * sitk, spear=False)
        else:
            soldier(R, x, y, 0.62, "mac", 1, t, march=0, sit=True, sweat=True,
                    squash=0.05 * math.sin(t * 4 + i), spear=False)
    sign(R, 230, 1880, "<- HOME", 38, t, 0.4, color=C["wood"], tcolor=C["white"])
    # Alexander on the ridge, looking at the horizon
    R.rect(320, 1530, 260, 60, (52, 30, 60))
    alexander(R, 450, 1530, 1.4, 1, t, arm_f=-100 + 6 * math.sin(t * 3), arm_b=10,
              cape_ang=30 + 12 * math.sin(t * 5), squash=wobble(t, 0.9, 0.5, 0.08))


SCENES = {
    "horse": scene_horse, "aristotle": scene_aristotle, "philip": scene_philip,
    "granicus": scene_granicus, "issus": scene_issus, "tyre": scene_tyre, "egypt": scene_egypt,
    "gaugamela": scene_gaugamela, "hydaspes": scene_hydaspes, "end": scene_end,
}


# ════════════════════════════════════════════════════════════════════════════
#  MAP of the ancient world (blocky), with the gold route
# ════════════════════════════════════════════════════════════════════════════
# Block-grid map: each cell = 2° longitude x 1° latitude, lon 12..80E, lat 20..47N.
MAP_LON0, MAP_COLS = 12, 34
MAP_LAT_TOP, MAP_ROWS = 47, 27
MAP_CELL = W / MAP_COLS
MAP_Y0 = 905
# sea columns per latitude band  (band L covers lat L..L+1) -> inclusive column ranges
SEA_ROWS = {
    46: [(17, 19)],
    45: [(0, 0), (8, 10), (17, 19)],
    44: [(0, 1), (8, 13), (17, 19), (24, 24)],
    43: [(1, 2), (8, 14), (18, 19)],
    42: [(1, 2), (8, 14), (18, 19)],
    41: [(2, 3), (9, 13), (18, 19)],
    40: [(2, 3), (6, 6), (18, 20)],
    39: [(1, 3), (6, 6), (18, 20)],
    38: [(0, 3), (6, 6), (18, 20)],
    37: [(0, 3), (6, 6), (19, 20)],
    36: [(0, 3), (5, 6), (8, 11)],
    35: [(0, 4), (7, 9), (11, 11)],
    34: [(0, 10)],
    33: [(0, 4), (6, 10)],
    32: [(1, 4), (6, 10)],
    31: [(2, 3), (7, 10)],
    30: [(3, 3)],
    29: [(10, 10), (18, 18)],
    28: [(10, 11), (18, 19)],
    27: [(10, 11), (19, 20)],
    26: [(11, 12), (19, 21)],
    25: [(11, 12), (20, 21), (22, 23)],
    24: [(11, 12), (20, 20), (22, 27)],
    23: [(12, 12), (24, 28)],
    22: [(12, 13), (24, 27)],
    21: [(12, 13), (23, 27), (29, 29)],
    20: [(13, 13), (22, 29)],
}
RIVERS = [[(31.2, 20.5), (31.2, 30.2), (30.4, 31.4)],                      # Nile
          [(38.5, 38.8), (40.5, 35.5), (44.4, 32.5), (47.8, 30.2)],       # Euphrates
          [(42.0, 37.8), (43.2, 36.3), (46.0, 32.8), (47.8, 30.2)],       # Tigris
          [(73.5, 35.8), (71.5, 30.0), (68.3, 24.2)],                     # Indus
          [(74.5, 34.0), (73.5, 32.9), (72.2, 31.0)]]                     # Hydaspes

ROUTE = [
    ("PELLA", 22.5, 40.75), (None, 26.4, 40.2), ("GRANICUS", 27.4, 40.25),
    (None, 32.0, 39.6), ("ISSUS", 36.2, 36.8),
    ("TYRE", 35.4, 33.3),
    (None, 34.45, 31.6), (None, 31.25, 29.85), ("ALEXANDRIA", 29.9, 31.2),
    ("SIWA", 25.6, 29.2), (None, 31.25, 29.85), (None, 35.2, 33.0), (None, 38.2, 36.0), ("GAUGAMELA", 43.4, 36.4),
    ("BABYLON", 44.4, 32.5), (None, 48.25, 32.2), ("PERSEPOLIS", 52.9, 29.9), (None, 48.5, 34.8),
    (None, 58.0, 37.0), (None, 62.0, 35.2), (None, 66.9, 36.8), (None, 64.0, 39.4), (None, 67.0, 39.7),
    (None, 69.5, 41.0), (None, 65.0, 38.0), (None, 68.6, 40.6), (None, 66.0, 36.6), (None, 70.2, 38.6),
    (None, 69.2, 35.2), (None, 72.8, 33.75), ("HYDASPES", 73.5, 32.9), ("HYPHASIS", 75.5, 31.5),
]


def MX(lon):
    return (lon - MAP_LON0) / 2.0 * MAP_CELL


def MY(lat):
    return MAP_Y0 + (MAP_LAT_TOP - lat) * MAP_CELL


ROUTE_XY = [(MX(lo), MY(la)) for _, lo, la in ROUTE]
_cum = [0.0]
for (x0, y0), (x1, y1) in zip(ROUTE_XY, ROUTE_XY[1:]):
    _cum.append(_cum[-1] + math.hypot(x1 - x0, y1 - y0))
ROUTE_CUM = _cum

# map name -> (from waypoint idx, to waypoint idx)
MAPS = {"map1": (0, 2), "map2": (2, 4), "map3": (4, 5), "map4": (5, 8),
        "map5": (8, 13), "map6": (13, 30), "map7": (30, 31)}


def _cell_kind(c, L):
    for c0, c1 in SEA_ROWS.get(L, []):
        if c0 <= c <= c1:
            return "sea"
    lon, lat = MAP_LON0 + 2 * c + 1, L + 0.5
    if 20 <= lon <= 26 and 37 <= lat <= 42.5:
        return "home"                                 # Macedon & Greece
    if lon < 24.5 or lon > 75.5 or lat > 43.5:
        return "land"
    if lat > 42 and not (58 <= lon <= 71):
        return "land"
    if 36 <= lon <= 50 and lat < 30 or 50 <= lon <= 57 and lat < 26 or lon > 57 and lat < 24.5:
        return "land"                                 # Arabia / south: not Persian
    if lon < 26 and lat > 31.6:
        return "land"
    return "empire"                                   # Achaemenid Persian Empire


MAP_CELLS = []
for r in range(MAP_ROWS):
    L = MAP_LAT_TOP - 1 - r
    for c in range(MAP_COLS):
        k = _cell_kind(c, L)
        if k != "sea":
            MAP_CELLS.append((c * MAP_CELL, MAP_Y0 + r * MAP_CELL, k))
_EMP = np.array([(x + MAP_CELL / 2, y + MAP_CELL / 2) for x, y, k in MAP_CELLS if k == "empire"])
_EMP_IDX = [i for i, (_, _, k) in enumerate(MAP_CELLS) if k == "empire"]


def route_at(s):
    s = clamp(s, 0, ROUTE_CUM[-1])
    for i in range(len(ROUTE_CUM) - 1):
        if s <= ROUTE_CUM[i + 1]:
            seg = ROUTE_CUM[i + 1] - ROUTE_CUM[i]
            u = (s - ROUTE_CUM[i]) / seg if seg else 0
            (x0, y0), (x1, y1) = ROUTE_XY[i], ROUTE_XY[i + 1]
            return i, (lerp(x0, x1, u), lerp(y0, y1, u))
    return len(ROUTE_XY) - 1, ROUTE_XY[-1]


def conquered_mask(s):
    """Empire cells within ~4 cells of the route travelled so far turn Macedonian blue."""
    pts = [route_at(x)[1] for x in np.arange(0, s + 1e-6, MAP_CELL * 0.8)]
    if not pts:
        return set()
    P = np.array(pts)
    d = np.min(np.hypot(_EMP[:, None, 0] - P[None, :, 0], _EMP[:, None, 1] - P[None, :, 1]), axis=1)
    return {_EMP_IDX[i] for i in np.nonzero(d < MAP_CELL * 3.6)[0]}


def draw_map(R, name, t, dur):
    a, b = MAPS[name]
    u = ease_io(prog(t, 0.12, dur - 0.18))
    s = lerp(ROUTE_CUM[a], ROUTE_CUM[b], u)
    idx, head = route_at(s)
    fill_bg(R, C["sea"])
    for i in range(14):   # little wave dashes
        wx = (i * 233 + t * 60) % (W + 100) - 50
        R.rect(wx, 1000 + (i * 137) % 700, 40, 6, C["sea_lt"])
    conq = conquered_mask(s)
    gap = 3
    for i, (x, y, k) in enumerate(MAP_CELLS):
        col = {"land": C["sand"], "home": C["mac_lt"], "empire": C["per_lt"]}[k]
        if i in conq:
            col = C["mac_lt"]
        R.rect(x + gap / 2, y + gap / 2, MAP_CELL - gap, MAP_CELL - gap, col)
    for rv in RIVERS:
        for (lo0, la0), (lo1, la1) in zip(rv, rv[1:]):
            R.seg(MX(lo0), MY(la0), MX(lo1), MY(la1), 5, C["sea"])
    # legend
    R.rect(60, 1790, 34, 34, C["per_lt"])
    R.text(104, 1807, "PERSIAN EMPIRE", 26, C["white"], anchor="lm")
    R.rect(560, 1790, 34, 34, C["mac_lt"])
    R.text(604, 1807, "ALEXANDER'S", 26, C["white"], anchor="lm")
    # route so far
    pts = ROUTE_XY[:idx + 1] + [head]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        R.seg(x0, y0, x1, y1, 13, C["black"])
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        R.seg(x0, y0, x1, y1, 7, C["gold"])
        R.crect(x1, y1, 7, 7, C["gold"])
    # dots: every named stop passed so far; label = Pella + current destination
    for i, (nm, lo, la) in enumerate(ROUTE):
        if nm and s >= ROUTE_CUM[i] - 1:
            x, y = ROUTE_XY[i]
            R.crect(x, y, 18, 18, C["black"])
            R.crect(x, y, 10, 10, C["cape"])
    _, src = route_at(ROUTE_CUM[a])
    for i in (0, b):
        nm, lo, la = ROUTE[i]
        x, y = ROUTE_XY[i]
        if i == b:
            k = back_out(prog(t, dur - 0.45, dur - 0.25))
            if k <= 0:
                continue
        else:
            k = 1
        wdt = len(nm) * 19 + 26
        lx = clamp(x, wdt / 2 + 12, W - wdt / 2 - 12)
        lab = R.sub(lx, y - 34 if i == 0 else y + 46, sc=k)
        lab.rect(-wdt / 2, -22, wdt, 40, C["black"])
        lab.text(0, -2, nm, 28, C["gold"] if i == b else C["white"])
    if name == "map6" and t > 0.45:
        R.text(MX(66), MY(44.6), "(it got complicated)", 30, C["white"], stroke=5, stroke_fill=C["black"])
    if name == "map7" and t > 0.45:
        R.text(MX(70), MY(27.8), "END OF THE ROAD", 32, C["cape"], stroke=5, stroke_fill=C["white"])
    # marker: Alexander's helmeted head
    hb = abs(math.sin(t * 14)) * 12
    hg = R.sub(head[0], head[1] - 22 - hb, sc=0.5)
    hg.rect(-27, -56, 54, 56, C["skin"])
    hat_alex_helmet(hg.sub(0, 134))
    hg.rect(6, -36, 7, 10, C["black"])
    hg.rect(18, -36, 7, 10, C["black"])
    # header chip
    R.rect(60, 520, 420, 64, C["black"])
    R.rect(60, 520, 10, 64, C["gold"])
    R.text(275, 552, "THE ROUTE · 334–326 BC", 34, C["gold"])


# ════════════════════════════════════════════════════════════════════════════
#  CAPTIONS & TAGS
# ════════════════════════════════════════════════════════════════════════════
def parse_words(text):
    """Split caption into (WORD, highlighted) pairs; *...* spans (possibly multi-word) are gold."""
    res, inside = [], False
    for raw in text.split(" "):
        n = raw.count("*")
        starts = raw.startswith("*")
        hl = inside or n > 0
        if n % 2 == 1:
            inside = not inside
        res.append((raw.replace("*", "").upper(), hl and (inside or n > 0 or starts)))
    return res


@lru_cache(maxsize=96)
def caption_image(text):
    size = CAPTION_SIZE * SS
    font = get_font(size)
    stroke = int(11 * SS)
    words = parse_words(text)
    max_w = int((W - 120) * SS)
    space = font.getlength(" ") + stroke * 1.3
    lines, cur, cur_w = [], [], 0
    for w, hl in words:
        ww = font.getlength(w)
        if cur and cur_w + space + ww > max_w:
            lines.append(cur)
            cur, cur_w = [], 0
        cur.append((w, hl, ww))
        cur_w += (space if cur_w else 0) + ww
    if cur:
        lines.append(cur)
    lh = int(size * 1.12)
    img_w = max_w + 4 * stroke
    img_h = lh * len(lines) + 6 * stroke + int(12 * SS)
    im = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for li, line in enumerate(lines):
        tw = sum(w for _, _, w in line) + space * (len(line) - 1)
        x = (img_w - tw) / 2
        y = 3 * stroke + li * lh
        for w, hl, ww in line:
            # flat drop "block" shadow then stroked word
            d.text((x, y + int(10 * SS)), w, font=font, fill=(0, 0, 0, 255), stroke_width=stroke,
                   stroke_fill=(0, 0, 0, 255))
            d.text((x, y), w, font=font, fill=(C["gold"] if hl else C["white"]) + (255,),
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += ww + space
    return im


def draw_caption(img, t):
    for (t0, t1, text) in CAPTIONS:
        if t0 <= t < t1:
            u = t - t0
            k = lerp(0.72, 1.0, back_out(u / 0.16)) if u < 0.16 else 1.0
            ci = caption_image(text)
            if k != 1.0:
                ci = ci.resize((max(1, int(ci.width * k)), max(1, int(ci.height * k))), Image.BILINEAR)
            x = int(W * SS / 2 - ci.width / 2)
            y = int(CAPTION_Y * SS - ci.height / 2)
            img.paste(ci, (x, y), ci)
            return


def draw_tag(R, name, lt):
    txt = TAGS.get(name)
    if not txt:
        return
    u = ease_out(prog(lt, 0.05, 0.35))
    out = ease_in(prog(lt, 3.6, 3.9))
    if u <= 0 or out >= 1:
        return
    x = lerp(-600, 60, u) - out * 700
    wdt = len(txt) * 24 + 50
    R.rect(x, 520, wdt, 64, C["black"])
    R.rect(x, 520, 10, 64, C["gold"])
    R.text(x + 30 + (wdt - 30) / 2 - 10, 552, txt, 34, C["gold"])


# ════════════════════════════════════════════════════════════════════════════
#  FRAME COMPOSITION
# ════════════════════════════════════════════════════════════════════════════
def segment_at(t):
    for i, (name, a, b) in enumerate(TIMELINE):
        if a <= t < b:
            return i, name, a, b
    name, a, b = TIMELINE[-1]
    return len(TIMELINE) - 1, name, a, b


# Optional hand nudges: scene -> (warp start, warp end, seconds of delay).  Usually not needed:
# with a generated voice the whole animation is time-mapped to the narration (see TIME_MAP).
VISUAL_DELAY = {}

# Time map (actual video time -> planned story time).  Identity unless a voice was generated, in which case each
# line's planned cue is pinned to where the voice actually says it, so the visuals follow the narration.
TIME_MAP = None


def story_time(t):
    if TIME_MAP is None:
        return t
    return float(np.interp(t, TIME_MAP[0], TIME_MAP[1]))


def build_time_map(starts):
    pts = [(0.0, 0.0)] + [(st, c[0]) for st, c in zip(starts, CAPTIONS)] + \
          [(IRIS[1], IRIS[1]), ((N_FRAMES - 1) / FPS, (N_FRAMES - 1) / FPS), (DURATION, DURATION)]
    ax, px = [], []
    for a_, p_ in sorted(pts):
        if not ax or (a_ > ax[-1] + 1e-6 and p_ > px[-1] + 1e-6):
            ax.append(a_)
            px.append(p_)
    return (ax, px)


def warp(name, lt):
    if name in VISUAL_DELAY:
        a, b, amt = VISUAL_DELAY[name]
        return lt - amt * ease_io(prog(lt, a, b))
    return lt


def render_named(name, lt, dur):
    if name == "hook":
        img, R = new_canvas(C["cream"])
        horse_shot(R, lt)
        return img
    if name.startswith("map"):
        img, R = new_canvas(C["sea"])
        draw_map(R, name, lt, dur)
        return img
    img, R = new_canvas(C["cream"])
    SCENES[name](R, warp(name, lt))
    draw_tag(R, name, lt)
    return img


def horse_end_image(t):
    th = (t - (N_FRAMES - 1) / FPS)          # 0 exactly on the last frame -> identical to frame 0
    img, R = new_canvas(C["cream"])
    horse_shot(R, th)
    return img


def render_frame(fi):
    t_real = fi / FPS
    t = story_time(t_real)
    if fi == N_FRAMES - 1 or fi == 0:
        img, R = new_canvas(C["cream"])
        horse_shot(R, 0.0)
    else:
        i, name, a, b = segment_at(t)
        lt = t - a
        if name == "horse_end" and t >= IRIS[1]:
            img = horse_end_image(t)
        elif name == "horse_end" or (IRIS[0] <= t < IRIS[1]):
            end_start = next(a_ for n_, a_, _ in TIMELINE if n_ == "end")
            base = render_named("end", t - end_start, 0)
            top = horse_end_image(t)
            u = ease_in(prog(t, *IRIS))
            r = u * 1250 * SS
            mask = Image.new("L", base.size, 0)
            cx, cy = 560 * SS, 1200 * SS
            ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
            base.paste(top, (0, 0), mask)
            img = base
        elif name.startswith("map"):
            dur = b - a
            mimg = render_named(name, lt, dur)
            if lt < MAP_SLIDE:          # slide in over the previous scene
                pn, pa, pb = TIMELINE[i - 1]
                img = render_named(pn, t - pa, pb - pa)
                off = int((1 - ease_out(lt / MAP_SLIDE)) * W * SS)
                img.paste(mimg.crop((0, 0, W * SS - off, H * SS)), (off, 0))
                ImageDraw.Draw(img).rectangle([off - 12 * SS, 0, off, H * SS], fill=C["gold"])
            elif lt > dur - MAP_SLIDE:  # slide out revealing the next scene
                nn, na, nb = TIMELINE[i + 1]
                img = render_named(nn, 0.0, nb - na)
                off = int(ease_in((lt - (dur - MAP_SLIDE)) / MAP_SLIDE) * W * SS)
                img.paste(mimg.crop((off, 0, W * SS, H * SS)), (0, 0))
                ImageDraw.Draw(img).rectangle([W * SS - off, 0, W * SS - off + 12 * SS, H * SS], fill=C["gold"])
            else:
                img = mimg
        else:
            img = render_named(name, lt, b - a)
    draw_caption(img, t_real)
    if SS != 1:
        img = img.resize((W, H), Image.LANCZOS)
    return img


def render_frame_bytes(fi):
    return render_frame(fi).tobytes()


# ════════════════════════════════════════════════════════════════════════════
#  AUDIO: subtle synthesized SFX (+ optional voice), loop-safe edges
# ════════════════════════════════════════════════════════════════════════════
def synth(kind, sr=AUDIO_SR):
    rng = np.random.default_rng(abs(hash(kind)) % 2 ** 32)
    if kind == "clang":
        n = int(0.7 * sr)
        tt = np.arange(n) / sr
        sig = sum(a * np.sin(2 * np.pi * f * tt) * np.exp(-tt * d)
                  for f, a, d in ((587, 1.0, 7), (1423, 0.6, 9), (2210, 0.45, 12), (3170, 0.3, 16)))
        sig += rng.normal(0, 1, n) * np.exp(-tt * 60) * 0.6
    elif kind == "whoosh":
        n = int(0.55 * sr)
        tt = np.arange(n) / sr
        noise = rng.normal(0, 1, n)
        k = 40
        noise = np.convolve(noise, np.ones(k) / k, mode="same")
        env = np.sin(np.pi * tt / tt[-1]) ** 2
        sig = noise * env * 6
    elif kind == "thud":
        n = int(0.5 * sr)
        tt = np.arange(n) / sr
        f = 80 * np.exp(-tt * 3) + 40
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-tt * 9)
        sig += np.convolve(rng.normal(0, 1, n), np.ones(60) / 60, mode="same") * np.exp(-tt * 25) * 2
    elif kind == "trumpet":
        n = int(0.6 * sr)
        tt = np.arange(n) / sr
        f = 300 + 160 * np.minimum(tt / 0.15, 1) + 12 * np.sin(2 * np.pi * 7 * tt)
        ph = 2 * np.pi * np.cumsum(f) / sr
        sig = sum(np.sin(ph * h) / h for h in range(1, 7))
        sig *= np.minimum(tt / 0.05, 1) * np.exp(-np.maximum(tt - 0.35, 0) * 10)
    else:
        return np.zeros(1)
    sig = sig / (np.max(np.abs(sig)) + 1e-9)
    fade = min(len(sig), int(0.004 * sr))
    sig[:fade] *= np.linspace(0, 1, fade)
    sig[-fade:] *= np.linspace(1, 0, fade)
    return sig


def ffmpeg_decode(path, sr=AUDIO_SR, extra_filter=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path]
    if extra_filter:
        cmd += ["-af", extra_filter]
    cmd += ["-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse")

# ── narration voice ──────────────────────────────────────────────────────────
KOKORO_DIR = os.environ.get("KOKORO_DIR") or next(
    (d for d in (os.path.join(HERE, "models"), "/opt/kokoro") if os.path.exists(os.path.join(d, "kokoro-v1.0.onnx"))),
    os.path.join(HERE, "models"))
KOKORO_MODEL = os.path.join(KOKORO_DIR, "kokoro-v1.0.onnx")
KOKORO_VOICES = os.path.join(KOKORO_DIR, "voices-v1.0.bin")
TTS_VOICE = "am_michael"        # Kokoro voice (e.g. af_heart, af_bella, am_michael, am_fenrir, am_puck, bm_george)
TTS_SPEED = 1.2               # Kokoro speaking rate
MAX_TEMPO = 1.15              # max extra pitch-preserving speed-up used to fit a line into its slot
LINE_GAP = 0.07               # min silence between consecutive lines (s)
LAST_END = DURATION - 0.15              # the last line must finish by here (the final frame stays caption-free)

# How a line is read aloud when it should differ from the on-screen caption
SPOKEN = {
    "336 BC": "three thirty-six B.C.", "334 BC": "three thirty-four B.C.",
    "331 BC": "three thirty-one B.C.", "326 BC": "three twenty-six B.C.",
    "Darius III": "Darius the Third", "23 centuries": "Twenty-three centuries", "THAT Aristotle": "that Aristotle", "12-year-old": "twelve-year-old",
}


def plain(text):
    return text.replace("*", "")


def spoken_text(text):
    s = plain(text)
    for a, b in SPOKEN.items():
        s = s.replace(a, b)
    trailing = s.rstrip().endswith(("—", "...", ","))
    s = s.replace("—", ", ").replace("...", ", ").replace(" ,", ",").strip(" ,")
    return s + ("," if trailing else "")     # comma keeps a rising, "to be continued" intonation


def ffmpeg_filter(x, sr_in, filt=None, sr_out=AUDIO_SR):
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1", "-i", "-"]
    if filt:
        cmd += ["-af", filt]
    cmd += ["-ar", str(sr_out), "-ac", "1", "-f", "f32le", "-"]
    raw = subprocess.run(cmd, input=np.asarray(x, dtype=np.float32).tobytes(), check=True,
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def trim_silence(x, sr, th=0.012, pad=0.02):
    idx = np.nonzero(np.abs(x) > th * max(1e-9, np.max(np.abs(x))) / 0.5)[0]
    if not len(idx):
        return x
    p = int(pad * sr)
    return x[max(0, idx[0] - p):idx[-1] + p]


def kokoro_available():
    try:
        import kokoro_onnx  # noqa: F401
    except ImportError:
        return False
    return os.path.exists(KOKORO_MODEL) and os.path.exists(KOKORO_VOICES)


def tts_engine(choice):
    if choice == "none":
        return None
    engines = []
    if kokoro_available():
        engines.append("kokoro")
    if os.environ.get("PIPER_MODEL") and shutil.which("piper"):
        engines.append("piper")
    for e in ("espeak-ng", "espeak", "pico2wave"):
        if shutil.which(e):
            engines.append(e)
    if choice == "auto":
        return engines[0] if engines else None
    want = {"espeak": ["espeak-ng", "espeak"], "pico": ["pico2wave"], "piper": ["piper"],
            "kokoro": ["kokoro"]}.get(choice, [choice])
    for e in want:
        if e in engines:
            return e
    hint = (" (pip install kokoro-onnx soundfile, and put kokoro-v1.0.onnx + voices-v1.0.bin in "
            f"{KOKORO_DIR})") if choice == "kokoro" else ""
    sys.exit(f"TTS engine '{choice}' not available on this machine{hint}.")


def tts_lines(engine, voice_name, speed):
    """Synthesize every caption line; returns a list of mono float arrays at AUDIO_SR, silence-trimmed."""
    out = []
    if engine == "kokoro":
        from kokoro_onnx import Kokoro
        k = Kokoro(KOKORO_MODEL, KOKORO_VOICES)
        for _, _, text in CAPTIONS:
            x, sr = k.create(spoken_text(text), voice=voice_name, speed=speed, lang="en-us")
            out.append(ffmpeg_filter(trim_silence(np.asarray(x, dtype=np.float64), sr), sr))
        return out
    with tempfile.TemporaryDirectory() as td:
        for i, (_, _, text) in enumerate(CAPTIONS):
            f = os.path.join(td, f"l{i}.wav")
            txt = spoken_text(text)
            if engine == "piper":
                subprocess.run(["piper", "--model", os.environ["PIPER_MODEL"], "--output_file", f],
                               input=txt.encode(), check=True, capture_output=True)
            elif engine in ("espeak-ng", "espeak"):
                subprocess.run([engine, "-v", "en-us", "-s", "175", "-w", f, txt], check=True, capture_output=True)
            elif engine == "pico2wave":
                subprocess.run(["pico2wave", "-l", "en-US", "-w", f, txt], check=True, capture_output=True)
            out.append(ffmpeg_decode(f, extra_filter=TRIM))
    return out


def schedule_lines(lines):
    """Place each line at its caption cue, or right after the previous line if that one ran long.
    Lines longer than their own slot are sped up by at most MAX_TEMPO first.  Returns (lines, starts)."""
    n = len(CAPTIONS)
    cues = [c[0] for c in CAPTIONS]
    lines = list(lines)
    for i in range(n):
        slot = (cues[i + 1] if i + 1 < n else LAST_END) - cues[i] - LINE_GAP
        d = len(lines[i]) / AUDIO_SR
        if d > slot:
            r = min(d / slot, MAX_TEMPO)
            lines[i] = ffmpeg_filter(lines[i], AUDIO_SR, f"atempo={r:.4f}")
    dur = [len(x) / AUDIO_SR for x in lines]
    starts, t = [], None
    for i in range(n):
        st = cues[i] if t is None else max(cues[i], t + LINE_GAP)
        starts.append(st)
        t = st + dur[i]
    if t > LAST_END:      # pull lines earlier from the end so the loop point stays clean
        limit = LAST_END
        for i in reversed(range(n)):
            starts[i] = min(starts[i], limit - dur[i])
            limit = starts[i] - LINE_GAP
    if starts[0] < 0.04:
        sys.exit("narration does not fit in the loop: raise --tts-speed or shorten CAPTIONS")
    return lines, starts, dur


def build_audio(path, voice=None, tts=None, tts_voice=TTS_VOICE, tts_speed=TTS_SPEED):
    """Mixes SFX (+ voice) into a loop-safe WAV.  Returns the caption list retimed to the voice."""
    n = int(DURATION * AUDIO_SR)
    mix = np.zeros(n)
    sfx_gain = 1.0
    captions = list(CAPTIONS)
    tmap = None
    if voice:
        v = ffmpeg_decode(voice)[:n]
        mix[:len(v)] += v
        print(f"  voice: mixed {voice} ({len(v) / AUDIO_SR:.2f}s)")
    elif tts:
        print(f"  voice: synthesizing {len(CAPTIONS)} lines with {tts}"
              + (f" ({tts_voice}, speed {tts_speed})" if tts == "kokoro" else ""))
        lines, starts, dur = schedule_lines(tts_lines(tts, tts_voice, tts_speed))
        peak = max(np.max(np.abs(x)) for x in lines) or 1.0
        for x, st in zip(lines, starts):
            i = int(round(st * AUDIO_SR))
            seg = x * (0.85 / peak)
            f = min(len(seg) // 2, int(0.005 * AUDIO_SR))       # tiny fades: no clicks at line edges
            seg[:f] *= np.linspace(0, 1, f)
            seg[len(seg) - f:] *= np.linspace(1, 0, f)
            mix[i:i + len(seg)] += seg[:max(0, n - i)]
        # captions follow the voice: each shows from its line's start until the next line starts
        captions = []
        for k, (c0, c1, text) in enumerate(CAPTIONS):
            end = starts[k + 1] if k + 1 < len(CAPTIONS) else min(LAST_END, starts[k] + dur[k] + 0.25)
            captions.append((round(starts[k], 3), round(end, 3), text))
        tmap = build_time_map(starts)
        drift = max(abs(st - c[0]) for st, c in zip(starts, CAPTIONS))
        print(f"  voice: speech {sum(dur):.1f}s, last line ends {starts[-1] + dur[-1]:.2f}s, "
              f"max shift vs. planned cue {drift:.2f}s (animation time-mapped to follow the voice)")
        sfx_gain = 0.8
    for t0, kind, gain in SFX_CUES:
        s_ = synth(kind) * gain * sfx_gain
        if tmap:   # planned story time -> actual time
            t0 = float(np.interp(t0, tmap[1], tmap[0]))
        i = int(t0 * AUDIO_SR)
        mix[i:i + len(s_)] += s_[:max(0, n - i)]
    peak = np.max(np.abs(mix))
    if peak > 0.98:
        mix *= 0.98 / peak
    # loop-safe edges: both ends fade to exact digital silence (no click at the wrap)
    f = int(0.012 * AUDIO_SR)
    mix[:f] *= np.linspace(0, 1, f) ** 2
    mix[-f:] *= np.linspace(1, 0, f) ** 2
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(AUDIO_SR)
        w.writeframes(np.repeat(pcm, 2).tobytes())
    return captions, tmap


# ════════════════════════════════════════════════════════════════════════════
#  TEXT DELIVERABLES
# ════════════════════════════════════════════════════════════════════════════
def srt_time(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(path):
    with open(path, "w", encoding="utf-8") as f:
        for i, (t0, t1, text) in enumerate(CAPTIONS, 1):
            f.write(f"{i}\n{srt_time(t0)} --> {srt_time(t1)}\n{plain(text)}\n\n")


def write_narration(path):
    beats = [("0 · HOOK", -HOOK, 0), ("1 · BUCEPHALUS", 0, 7), ("2 · ARISTOTLE", 7, 12.5),
             ("3 · KING AT 20", 12.5, 18), ("4 · GRANICUS", 18, 24.6), ("5 · ISSUS", 24.6, 31), ("6 · TYRE", 31, 37),
             ("7 · EGYPT", 37, 43), ("8 · GAUGAMELA", 43, 49), ("9 · HYDASPES", 49, 55),
             ("10 · THE END OF THE ROAD", 55, 60)]
    beats = [(n, a + HOOK, b + HOOK) for n, a, b in beats]
    words = sum(len(plain(c[2]).split()) for c in CAPTIONS)
    with open(path, "w", encoding="utf-8") as f:
        f.write("ALEXANDER THE GREAT IN 60 SECONDS: narration script\n")
        f.write(f"Runtime {DURATION:.0f}s · {words} words · brisk read (~{words / DURATION * 60:.0f} wpm)\n")
        f.write("LOOP: the last line runs straight into the first:\n"
                "  \"...23 centuries later, we still say—\" / \"Alexander the Great was truly great.\"\n")
        f.write("Timecodes match captions.srt (and the voiceover, when one was generated).\n\n")
        for title, a, b in beats:
            f.write(f"[{title}]  {a:05.2f}s–{b:05.2f}s\n")
            for t0, t1, text in CAPTIONS:
                if a <= t0 < b:
                    f.write(f"  {srt_time(t0)[3:]}  {plain(text)}\n")
            f.write("\n")
        f.write("Full read:\n")
        f.write(" ".join(plain(c[2]) for c in CAPTIONS).replace("... ...", "...") + "\n")


# ════════════════════════════════════════════════════════════════════════════
#  MAIN
# ════════════════════════════════════════════════════════════════════════════
def main():
    global SS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "alexander_loop.mp4"))
    ap.add_argument("--preview", type=float, help="render one frame at this time (s) to preview.png")
    ap.add_argument("--contact", action="store_true", help="render a contact sheet of the whole film")
    ap.add_argument("--voice", help="WAV/MP3 voiceover to mix in (timed to captions.srt)")
    ap.add_argument("--tts", default="auto", help="auto | none | kokoro | espeak | pico | piper (default auto)")
    ap.add_argument("--tts-voice", default=TTS_VOICE, help=f"Kokoro voice (default {TTS_VOICE})")
    ap.add_argument("--tts-speed", type=float, default=TTS_SPEED, help=f"Kokoro speed (default {TTS_SPEED})")
    ap.add_argument("--ss", type=int, default=SS, help="supersampling factor (1 = fast draft, 2 = default)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()
    SS = args.ss

    if args.preview is not None:
        fi = min(N_FRAMES - 1, int(round(args.preview * FPS)))
        out = os.path.join(HERE, "preview.png")
        render_frame(fi).save(out)
        print(f"wrote {out} (frame {fi})")
        return
    if args.contact:
        times = np.linspace(0, DURATION - 1 / FPS, 24)
        thumbs = [render_frame(int(round(x * FPS))).resize((270, 480)) for x in times]
        sheet = Image.new("RGB", (270 * 6, 480 * 4), "white")
        for i, im in enumerate(thumbs):
            sheet.paste(im, ((i % 6) * 270, (i // 6) * 480))
        out = os.path.join(HERE, "contact_sheet.png")
        sheet.save(out)
        print(f"wrote {out}")
        return

    global CAPTIONS, TIME_MAP
    engine = None if args.voice else tts_engine(args.tts)
    if not args.voice and not engine:
        print("  voice: no local TTS engine found -> captions + SFX only (add one later with --voice)")
    audio = os.path.join(tempfile.gettempdir(), "alexander_audio.wav")
    CAPTIONS, TIME_MAP = build_audio(audio, voice=args.voice, tts=engine, tts_voice=args.tts_voice,
                           tts_speed=args.tts_speed)
    write_srt(os.path.join(HERE, "captions.srt"))
    write_narration(os.path.join(HERE, "narration.txt"))
    print("wrote captions.srt, narration.txt")

    cmd = ["ffmpeg", "-y", "-v", "error", "-stats",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", audio,
           "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-tune", "animation",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR),
           "-t", f"{DURATION:.3f}", "-movflags", "+faststart", args.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(args.jobs, initializer=_init_worker, initargs=(SS, CAPTIONS, TIME_MAP)) as pool:
        for k, buf in enumerate(pool.imap(render_frame_bytes, range(N_FRAMES), chunksize=4)):
            ff.stdin.write(buf)
            if k % 150 == 0:
                print(f"  frame {k}/{N_FRAMES}", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    print(f"done -> {args.out}")


def _init_worker(ss, captions, tmap):
    global SS, CAPTIONS, TIME_MAP
    SS = ss
    CAPTIONS = captions
    TIME_MAP = tmap


if __name__ == "__main__":
    main()
