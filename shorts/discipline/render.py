"""Frame renderer: pycairo draws each frame (main layer + glow layer), numpy/PIL add bloom,
vignette and flashes, frames are piped to ffmpeg. Every visual is keyed to word timestamps
from build/timeline.json, so editing script.py and re-running tts.py re-times everything.

usage: python3 render.py [--preview] [--frames a:b] [--still t1,t2,...]
"""
import os, sys, json, math, argparse, subprocess
from functools import lru_cache
import numpy as np, cairo
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
W, H, FPS = 1080, 1920, 30
RED = (1.0, 0x3B / 255, 0x30 / 255)
GREY = (0x8A / 255,) * 3
WHITE = (1, 1, 1)
GROUND = 1180
CX = 470                      # horizontal centre of the safe zone (0..940)
F_HEAD = "Inter Display ExtraBold"
F_BOLD = "Inter ExtraBold"
F_SEMI = "Inter SemiBold"

TL = json.load(open(os.path.join(BUILD, "timeline.json")))
T_TOTAL = TL["duration"]
SHOTS = {s["name"]: s for s in TL["shots"]}
ORDER = [s["name"] for s in TL["shots"]]
for s in TL["shots"]:
    s["words"] = [w for w in TL["words"] if w["shot"] == s["name"]]

# ---------------------------------------------------------------- easing helpers
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, t): return a + (b - a) * t
def prog(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def ease_in(t): t = clamp(t); return t ** 3
def ease_io(t): t = clamp(t); return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2
def ease_back(t, s=1.9):
    t = clamp(t); return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2
def pop(t, t0, d=0.28): return ease_back(prog(t, t0, t0 + d))
def fade(t, t0, d=0.2): return ease_out(prog(t, t0, t0 + d))
def loopsin(t, k, ph=0.0): return math.sin(2 * math.pi * k * t / T_TOTAL + ph)  # periodic over the loop

# ---------------------------------------------------------------- drawing context
class Ctx:
    """Two cairo contexts with identical transforms: `m` (visible) and `g` (glow source)."""
    def __init__(self, scale):
        self.R = scale
        self.sm = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * scale), int(H * scale))
        self.sg = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * scale), int(H * scale))
        self.m = cairo.Context(self.sm); self.g = cairo.Context(self.sg)
        for c in (self.m, self.g):
            c.scale(scale, scale); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        self.m.set_source_rgb(0, 0, 0); self.m.paint()
        self.flash = 0.0

    def both(self, glow=True):
        return (self.m, self.g) if glow else (self.m,)

    def push(self, cx, cy, s, rot=0.0):
        for c in (self.m, self.g):
            c.save(); c.translate(cx, cy); c.rotate(rot); c.scale(s, s); c.translate(-cx, -cy)

    def pop_(self):
        for c in (self.m, self.g): c.restore()


def rrect(c, x, y, w, h, r):
    r = min(r, h / 2, w / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def set_font(c, face, size):
    c.select_font_face(face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)


_measure = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4))
@lru_cache(maxsize=4096)
def text_width(text, face, size, spacing=0.0):
    set_font(_measure, face, size)
    if not spacing: return _measure.text_extents(text).x_advance
    return sum(_measure.text_extents(ch).x_advance for ch in text) + spacing * size * (len(text) - 1)


def draw_text(cx, ctxs, text, x, y, size, face=F_HEAD, color=WHITE, alpha=1.0, spacing=0.0,
              anchor="c", glow_alpha=None):
    """y is the vertical centre of capital letters. glow_alpha draws a copy on the glow layer."""
    if alpha <= 0.003: return
    w = text_width(text, face, size, spacing)
    x0 = x - w / 2 if anchor == "c" else (x - w if anchor == "r" else x)
    base = y + size * 0.36
    targets = [(cx.m, alpha)]
    if glow_alpha: targets.append((cx.g, glow_alpha))
    for c, a in targets:
        set_font(c, face, size); c.set_source_rgba(*color, a)
        if not spacing:
            c.move_to(x0, base); c.show_text(text)
        else:
            xx = x0; set_font(_measure, face, size)
            for ch in text:
                c.move_to(xx, base); c.show_text(ch)
                xx += _measure.text_extents(ch).x_advance + spacing * size
    return w


def fit_size(text, face, max_w, max_size):
    return min(max_size, max_size * max_w / max(1, text_width(text, face, max_size)))

# ---------------------------------------------------------------- reusable props
def headline(cx, text, t, t0, y=470, red=False, max_size=165, max_w=840):
    """Huge word that pops (0.85 -> 1.0 + fade) with a glow flash."""
    if t < t0: return
    size = fit_size(text, F_HEAD, max_w, max_size)
    p = ease_back(prog(t, t0, t0 + 0.22), 1.4)
    s = lerp(0.85, 1.0, p)
    a = fade(t, t0, 0.12)
    flash = math.exp(-max(0, t - t0) / 0.25)
    col = RED if red else WHITE
    cx.push(CX, y, s)
    draw_text(cx, None, text, CX, y, size, F_HEAD, col, a, glow_alpha=a * (0.55 + 0.9 * flash))
    cx.pop_()


def small_caption(cx, text, t, t0, y=330, alpha=1.0):
    """Widely letter-spaced uppercase 'stage direction'."""
    if t < t0: return
    a = fade(t, t0, 0.25) * 0.85 * alpha
    dy = (1 - ease_out(prog(t, t0, t0 + 0.35))) * 14
    size = min(34, 34 * 820 / max(1, text_width(text, F_SEMI, 34, 0.3)))
    draw_text(cx, None, text, CX, y + dy, size, F_SEMI, WHITE, a, spacing=0.3)


def pill(cx, text, x, y, t, t0, color=RED, text_color=WHITE, size=40, glow=True, alpha=1.0, outline=False):
    if t < t0: return
    s = pop(t, t0, 0.3); a = fade(t, t0, 0.12) * alpha
    tw = text_width(text, F_BOLD, size, 0.08); pw, ph = tw + size * 1.3, size * 1.75
    cx.push(x, y, max(0.01, s))
    targets = [(cx.m, a)] + ([(cx.g, a * (0.8 + 1.2 * math.exp(-max(0, t - t0) / 0.3)))] if glow else [])
    for c, aa in targets:
        rrect(c, x - pw / 2, y - ph / 2, pw, ph, ph / 2)
        if outline:
            c.set_source_rgba(*color, aa); c.set_line_width(4); c.stroke()
        else:
            c.set_source_rgba(*color, aa); c.fill()
    draw_text(cx, None, text, x, y, size, F_BOLD, text_color, a, spacing=0.08)
    cx.pop_()
    return pw


def badge(cx, x, y, r, kind, t, t0, color=RED, alpha=1.0, filled=True, flip=1.0, glow=True):
    """Circular ✕ / ✓ badge with overshoot pop. flip (-1..1) squashes horizontally for card flips."""
    if t < t0: return
    s = pop(t, t0, 0.3); a = fade(t, t0, 0.1) * alpha
    if s <= 0.01 or a <= 0.01: return
    for c in cx.both(glow):
        aa = a if c is cx.m else a * (0.7 + 1.0 * math.exp(-max(0, t - t0) / 0.3))
        c.save(); c.translate(x, y); c.scale(s * max(0.02, abs(flip)), s)
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.set_source_rgba(*color, aa)
        if filled: c.fill()
        else: c.set_line_width(r * 0.12); c.stroke()
        mark = (0, 0, 0) if (filled and color == WHITE) else WHITE
        c.set_source_rgba(*mark, aa); c.set_line_width(r * 0.2)
        k = r * 0.38
        if kind == "x":
            c.move_to(-k, -k); c.line_to(k, k); c.move_to(k, -k); c.line_to(-k, k)
        else:
            c.move_to(-k * 1.05, 0.05 * r); c.line_to(-k * 0.25, k * 0.85); c.line_to(k * 1.15, -k * 0.75)
        c.stroke(); c.restore()


def floor_ring(cx, x, y, t, t0, alpha=1.0):
    """Red glowing ellipse on the floor, pulsing outward."""
    if t < t0: return
    a = fade(t, t0, 0.2) * alpha
    for k in range(3):
        ph = ((t - t0) * 0.8 + k / 3) % 1.0
        rr = lerp(60, 230, ease_out(ph)); aa = a * (1 - ph) * 0.9
        for c in cx.both():
            c.save(); c.translate(x, y); c.scale(1, 0.22); c.arc(0, 0, rr, 0, 2 * math.pi); c.restore()
            c.set_source_rgba(*RED, aa); c.set_line_width(6); c.stroke()
    for c in cx.both():
        c.save(); c.translate(x, y); c.scale(1, 0.22); c.arc(0, 0, 120, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(*RED, a); c.set_line_width(7); c.stroke()


def battery(cx, x, y, level, t, alpha=1.0, scale=1.0, xbadge_t=None):
    """Horizontal battery icon (thin white outline) with fill; turns red when low."""
    if alpha <= 0.01: return
    w, h = 230 * scale, 108 * scale
    level = clamp(level)
    for c in cx.both():
        aa = alpha if c is cx.m else alpha * 0.6
        rrect(c, x - w / 2, y - h / 2, w, h, 18 * scale); c.set_source_rgba(1, 1, 1, aa)
        c.set_line_width(6 * scale); c.stroke()
        rrect(c, x + w / 2 + 4 * scale, y - h * 0.22, 14 * scale, h * 0.44, 5 * scale); c.fill()
    pad = 14 * scale
    fw = (w - 2 * pad) * level
    col = RED if level < 0.3 else WHITE
    if fw > 1:
        for c in cx.both():
            aa = alpha if c is cx.m else alpha * 0.9
            rrect(c, x - w / 2 + pad, y - h / 2 + pad, fw, h - 2 * pad, 8 * scale)
            c.set_source_rgba(*col, aa * (0.95 if col == WHITE else 1)); c.fill()
    pct = f"{int(round(level * 100))}%"
    draw_text(cx, None, pct, x, y + h / 2 + 44 * scale, 36 * scale, F_BOLD, WHITE, alpha * 0.8)
    if xbadge_t is not None:
        badge(cx, x + w / 2 + 10 * scale, y - h / 2 - 6 * scale, 40 * scale, "x", t, xbadge_t)


def ground(cx, x_main, alpha=1.0, dash_offset=0.0):
    c = cx.m
    c.set_source_rgba(1, 1, 1, 0.13 * alpha); c.set_line_width(2)
    c.move_to(40, GROUND + 4); c.line_to(1040, GROUND + 4); c.stroke()
    if x_main is not None:
        for cc in cx.both():
            cc.set_source_rgba(1, 1, 1, (0.55 if cc is cx.m else 0.3) * alpha); cc.set_line_width(4)
            cc.set_dash([18, 14], dash_offset); cc.move_to(x_main - 110, GROUND + 4); cc.line_to(x_main + 110, GROUND + 4)
            cc.stroke(); cc.set_dash([])


def spotlight(cx, x, alpha=1.0, width=230, y_floor=GROUND):
    if alpha <= 0.01: return
    c = cx.m
    c.move_to(x - 45, -20); c.line_to(x + 45, -20); c.line_to(x + width, y_floor); c.line_to(x - width, y_floor); c.close_path()
    g = cairo.LinearGradient(0, 0, 0, y_floor)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.13 * alpha); g.add_color_stop_rgba(0.7, 1, 1, 1, 0.055 * alpha)
    g.add_color_stop_rgba(1, 1, 1, 1, 0.03 * alpha)
    c.set_source(g); c.fill()
    c.save(); c.translate(x, y_floor); c.scale(1, 0.18)
    rg = cairo.RadialGradient(0, 0, 0, 0, 0, width * 1.25)
    rg.add_color_stop_rgba(0, 1, 1, 1, 0.16 * alpha); rg.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(rg); c.arc(0, 0, width * 1.25, 0, 2 * math.pi); c.fill(); c.restore()

# ---------------------------------------------------------------- stick figure
L_TORSO, L_UA, L_FA, L_TH, L_SH, HEAD_R = 118, 62, 58, 80, 78, 34
STAND = dict(tor=0, tilt=0, lua=-9, lfa=4, rua=9, rfa=-4, lth=-6, lsh=0, rth=6, rsh=0, lift=0, hip=None)

def pose(**kw):
    p = dict(STAND); p.update(kw); return p

def mix(a, b, t):
    out = {}
    for k in a:
        if a[k] is None or b[k] is None: out[k] = b[k] if t > 0.5 else a[k]
        else: out[k] = lerp(a[k], b[k], t)
    return out

def P_idle(t):
    return pose(lua=-9 + 2 * loopsin(t, 31), rua=9 - 2 * loopsin(t, 31), tilt=2 * loopsin(t, 23))

def P_slump(t):
    return pose(tor=10, tilt=34, lua=-3, lfa=2, rua=4, rfa=-2, lth=-4, rth=4)

def P_walk(ph, lean=6):
    s = math.sin(ph); c = math.cos(ph)
    return pose(tor=lean, tilt=4, lua=-24 * s, lfa=22, rua=24 * s, rfa=22,
                lth=26 * s, lsh=-42 * max(0, -c) - 6, rth=-26 * s, rsh=-42 * max(0, c) - 6,
                lift=-6 + 6 * abs(math.cos(ph)))

def P_bounce(t, t0):
    ph = (t - t0) * 2 * math.pi * 2.6
    up = abs(math.sin(ph))
    return pose(lua=-150 - 15 * math.sin(ph), lfa=-20, rua=150 + 15 * math.sin(ph), rfa=20,
                lth=-10 - 4 * up, rth=10 + 4 * up, lsh=4, rsh=-4, lift=46 * up, tilt=-6)

def P_victory(t, t0):
    w = math.sin((t - t0) * 6) * 4
    return pose(lua=-152 + w, lfa=-12, rua=152 - w, rfa=12, lth=-12, rth=12, tilt=-10, lift=0)

def P_sit_ground():
    # facing right, knees up, arms around knees, head down
    return pose(tor=20, tilt=40, lua=72, lfa=30, rua=80, rfa=26, lth=140, lsh=-140, rth=132, rsh=-134, hip=GROUND - 24)

def P_desk(t, typing=0.0, speed=9.0):
    a = math.sin(t * speed * 2 * math.pi / 1.0) * 9 * typing
    return pose(tor=10, tilt=8, lua=66, lfa=-2 + a, rua=72, rfa=-6 - a, lth=92, lsh=-92, rth=86, rsh=-86,
                hip=GROUND - 86)

def P_headdown():
    return pose(tor=52, tilt=48, lua=100, lfa=-14, rua=92, rfa=-20, lth=92, lsh=-92, rth=86, rsh=-86,
                hip=GROUND - 86)

def P_climb(ph):
    p = P_walk(ph, lean=10); p["lth"] *= 1.25; p["rth"] *= 1.25
    return p

def vec(angle_deg, L):
    a = math.radians(angle_deg); return math.sin(a) * L, math.cos(a) * L

def figure(cx, x, p, color=WHITE, glow=True, alpha=1.0, flip=False, scale=1.0, ground_y=GROUND):
    """Forward kinematics. Angles in degrees, 0 = pointing down, +90 = right. tor/tilt: 0 = upright."""
    sx = -1 if flip else 1
    def V(a, L): dx, dy = vec(a, L); return sx * dx * scale, dy * scale
    th, sh = V(p["lth"], L_TH), V(p["lth"] + p["lsh"], L_SH)
    th2, sh2 = V(p["rth"], L_TH), V(p["rth"] + p["rsh"], L_SH)
    if p["hip"] is None:
        drop = max(th[1] + sh[1], th2[1] + sh2[1])
        hy = ground_y - drop - 7 * scale - p["lift"] * scale
    else:
        hy = (p["hip"] - GROUND) * scale + ground_y - p["lift"] * scale
    hip = (x, hy)
    tv = (sx * math.sin(math.radians(p["tor"])) * L_TORSO * scale, -math.cos(math.radians(p["tor"])) * L_TORSO * scale)
    neck = (hip[0] + tv[0], hip[1] + tv[1])
    sho = (hip[0] + tv[0] * 0.9, hip[1] + tv[1] * 0.9)
    ha = math.radians(p["tor"] + p["tilt"])
    head = (neck[0] + sx * math.sin(ha) * (HEAD_R + 8) * scale, neck[1] - math.cos(ha) * (HEAD_R + 8) * scale)
    segs = []
    for ua, fa in ((p["lua"], p["lfa"]), (p["rua"], p["rfa"])):
        e = V(ua, L_UA); h = V(ua + fa, L_FA)
        el = (sho[0] + e[0], sho[1] + e[1]); segs.append([sho, el, (el[0] + h[0], el[1] + h[1])])
    for a, b in ((th, sh), (th2, sh2)):
        k = (hip[0] + a[0], hip[1] + a[1]); segs.append([hip, k, (k[0] + b[0], k[1] + b[1])])
    segs.append([hip, neck])
    for c in cx.both(glow):
        aa = alpha if c is cx.m else alpha * 0.95
        c.set_source_rgba(*color, aa); c.set_line_width(14 * scale)
        for s in segs:
            c.move_to(*s[0])
            for q in s[1:]: c.line_to(*q)
            c.stroke()
        c.arc(head[0], head[1], HEAD_R * scale, 0, 2 * math.pi); c.fill()
    return dict(hip=hip, head=head, neck=neck)


def desk(cx, x, alpha=1.0, laptop=True, screen_glow=0.0):
    """Side-view desk + chair for a figure sitting at hip x facing right."""
    c = cx.m
    c.set_source_rgba(*GREY, 0.9 * alpha); c.set_line_width(8)
    top = GROUND - 150
    c.move_to(x + 70, top); c.line_to(x + 300, top); c.stroke()
    c.move_to(x + 280, top); c.line_to(x + 280, GROUND); c.stroke()
    c.move_to(x + 100, top); c.line_to(x + 100, GROUND); c.stroke()
    # chair
    c.move_to(x - 40, GROUND - 80); c.line_to(x + 40, GROUND - 80); c.stroke()
    c.move_to(x - 36, GROUND - 80); c.line_to(x - 46, GROUND - 210); c.stroke()
    c.move_to(x, GROUND - 80); c.line_to(x, GROUND); c.stroke()
    if laptop:
        for cc in cx.both():
            aa = alpha if cc is cx.m else alpha * (0.4 + screen_glow)
            cc.set_source_rgba(1, 1, 1, aa); cc.set_line_width(5)
            cc.move_to(x + 130, top - 4); cc.line_to(x + 230, top - 4); cc.stroke()
            cc.move_to(x + 230, top - 4); cc.line_to(x + 262, top - 92); cc.stroke()


def checklist(cx, x, y, t, tick_times, alpha=1.0, w=330, rows=5, labels=None):
    """Outline UI card with checkboxes that tick at given times."""
    if alpha <= 0.01: return
    h = rows * 74 + 40
    for c in cx.both():
        aa = alpha if c is cx.m else alpha * 0.35
        rrect(c, x - w / 2, y - h / 2, w, h, 22); c.set_source_rgba(1, 1, 1, aa); c.set_line_width(4); c.stroke()
    for i in range(rows):
        ry = y - h / 2 + 57 + i * 74
        bx = x - w / 2 + 50
        for c in cx.both(False):
            rrect(c, bx - 20, ry - 20, 40, 40, 9); c.set_source_rgba(1, 1, 1, 0.8 * alpha); c.set_line_width(4); c.stroke()
            c.set_source_rgba(1, 1, 1, 0.28 * alpha); c.set_line_width(10)
            c.move_to(bx + 50, ry); c.line_to(x + w / 2 - 40 - (i % 3) * 30, ry); c.stroke()
        if i < len(tick_times) and t >= tick_times[i]:
            k = pop(t, tick_times[i], 0.22)
            for c in cx.both():
                c.save(); c.translate(bx, ry); c.scale(k, k)
                c.set_source_rgba(*WHITE, alpha); c.set_line_width(7)
                c.move_to(-12, 0); c.line_to(-3, 10); c.line_to(14, -12); c.stroke(); c.restore()
            # strike the line
            pr = ease_out(prog(t, tick_times[i], tick_times[i] + 0.2))
            c = cx.m; c.set_source_rgba(1, 1, 1, 0.75 * alpha); c.set_line_width(4)
            x1 = x + w / 2 - 40 - (i % 3) * 30
            c.move_to(bx + 50, ry); c.line_to(lerp(bx + 50, x1, pr), ry); c.stroke()


def calendar(cx, x, y, num, t, flip_t, alpha=1.0, s=1.0):
    """Outline calendar page; the number flips (squash) when it changes at flip_t."""
    w, h = 300 * s, 300 * s
    for c in cx.both():
        aa = alpha if c is cx.m else alpha * 0.4
        rrect(c, x - w / 2, y - h / 2, w, h, 26 * s); c.set_source_rgba(1, 1, 1, aa); c.set_line_width(5 * s); c.stroke()
        c.move_to(x - w / 2, y - h / 2 + 70 * s); c.line_to(x + w / 2, y - h / 2 + 70 * s); c.stroke()
        for k in (-1, 1):
            c.move_to(x + k * 70 * s, y - h / 2 - 22 * s); c.line_to(x + k * 70 * s, y - h / 2 + 18 * s); c.stroke()
    draw_text(cx, None, "DAY", x, y - h / 2 + 36 * s, 30 * s, F_BOLD, WHITE, alpha * 0.85, spacing=0.3)
    fp = prog(t, flip_t, flip_t + 0.09)
    sy = abs(math.cos(fp * math.pi)) if fp < 1 else 1.0
    cx.push(x, y + 40 * s, 1.0)
    for c in (cx.m, cx.g): c.translate(x, y + 40 * s); c.scale(1, max(0.05, sy)); c.translate(-x, -(y + 40 * s))
    txt = str(num); size = fit_size(txt, F_HEAD, 240 * s, 150 * s)
    draw_text(cx, None, txt, x, y + 40 * s, size, F_HEAD, WHITE, alpha, glow_alpha=alpha * 0.6)
    cx.pop_()


def toggle(cx, x, y, label, on, t, t0, alpha=1.0, red=False):
    if t < t0: return
    a = fade(t, t0, 0.2) * alpha; dy = (1 - ease_out(prog(t, t0, t0 + 0.3))) * 30
    y = y + dy
    draw_text(cx, None, label, x - 40, y, 64, F_HEAD, WHITE, a, anchor="r", glow_alpha=a * 0.4)
    tw, th = 170, 92
    knob = ease_out(prog(t, t0 + 0.25, t0 + 0.5)) if on else 0.0
    col = RED if (on and red) else WHITE
    for c in cx.both():
        aa = a if c is cx.m else a * 0.6
        rrect(c, x, y - th / 2, tw, th, th / 2)
        if on and knob > 0.5:
            c.set_source_rgba(*col, aa * (0.9 if col == WHITE else 1)); c.fill()
        else:
            c.set_source_rgba(1, 1, 1, aa); c.set_line_width(5); c.stroke()
        kx = lerp(x + th / 2, x + tw - th / 2, knob)
        c.arc(kx, y, th / 2 - 12, 0, 2 * math.pi)
        c.set_source_rgba(*((0, 0, 0) if (on and knob > 0.5) else (1, 1, 1)), aa); c.fill()
    draw_text(cx, None, "ON" if (on and knob > 0.5) else "OFF", x + tw + 30, y, 34, F_BOLD, WHITE, a * 0.7,
              anchor="l", spacing=0.2)


def speech_bubble(cx, x, y, text, t, t0, alpha=1.0, tail_x=None):
    if t < t0: return
    s = pop(t, t0, 0.32); a = fade(t, t0, 0.12) * alpha
    size = 58
    tw = text_width(text, F_HEAD, size); w, h = tw + 100, 150
    cx.push(x, y, s)
    for c in cx.both():
        aa = a if c is cx.m else a * 0.5
        rrect(c, x - w / 2, y - h / 2, w, h, 40)
        tx = tail_x if tail_x is not None else x - w * 0.25
        c.move_to(tx + 30, y + h / 2 - 2); c.line_to(tx - 30, y + h / 2 + 60); c.line_to(tx - 10, y + h / 2 - 2)
        c.set_source_rgba(1, 1, 1, aa); c.set_line_width(6); c.stroke()
    draw_text(cx, None, text, x, y, size, F_HEAD, WHITE, a, glow_alpha=a * 0.5)
    cx.pop_()
    return w, h

# ---------------------------------------------------------------- background
_grid = None
def grid_surface():
    global _grid
    if _grid is None:
        gw, gh = W + 400, H + 400
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, gw, gh); c = cairo.Context(s)
        c.set_source_rgba(1, 1, 1, 0.06)
        for gx in range(0, gw, 40):
            for gy in range(0, gh, 40):
                c.arc(gx + 20, gy + 20, 1.5, 0, 2 * math.pi); c.fill()
        _grid = s
    return _grid

BOKEH = [  # x, y, r, grey, drift amplitude, harmonic
    (180, 520, 230, 0.15, 60, 1), (860, 380, 180, 0.12, 50, 2), (760, 1500, 270, 0.13, 70, 1),
    (120, 1650, 200, 0.10, 40, 3), (560, 860, 320, 0.07, 80, 2), (940, 1050, 150, 0.11, 45, 3)]

def background(cx, t, zoom, shift=(0.0, 0.0), dark=0.0):
    c = cx.m
    c.save(); c.translate(CX, 900); c.scale(1 + (zoom - 1) * 0.5, 1 + (zoom - 1) * 0.5); c.translate(-CX, -900)
    ox = -200 - (shift[0] % 40); oy = -200 - (shift[1] % 40)
    c.set_source_surface(grid_surface(), ox, oy); c.paint_with_alpha(1 - dark)
    for i, (bx, by, r, gv, amp, k) in enumerate(BOKEH):
        x = bx + amp * loopsin(t, k, i) + shift[0] * 0.3; y = by + amp * 0.7 * loopsin(t, k, i * 2.1 + 1)
        rg = cairo.RadialGradient(x, y, 0, x, y, r)
        rg.add_color_stop_rgba(0, gv, gv, gv, 0.55 * (1 - dark)); rg.add_color_stop_rgba(0.55, gv, gv, gv, 0.35 * (1 - dark))
        rg.add_color_stop_rgba(1, gv, gv, gv, 0)
        c.set_source(rg); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
    c.restore()

# ---------------------------------------------------------------- captions
HEADLINE_WORDS = {("hook", 0), ("diligence", 3), ("discipline", 0)}
BUBBLE_WORDS = {("ask", i) for i in range(4, 9)}

def caption_groups():
    """2-4 word groups, breaking on punctuation, inside each narration segment."""
    groups = []
    for si, seg in enumerate(TL["segments"]):
        ws = [(i, w) for i, w in enumerate(TL["words"]) if w["seg"] == si]
        cur = []
        for j, (i, w) in enumerate(ws):
            cur.append(i)
            end_punct = w["w"][-1] in ",.?!" or w["w"].endswith("...")
            rem = len(ws) - j - 1
            if (len(cur) >= 3 and rem != 1) or len(cur) == 4 or (end_punct and len(cur) >= 2) or rem == 0:
                groups.append(cur); cur = []
        if cur: groups.append(cur)
    out = []
    for gi, g in enumerate(groups):
        start = TL["words"][g[0]]["start"]
        nxt = TL["words"][groups[gi + 1][0]]["start"] if gi + 1 < len(groups) else T_TOTAL
        end = min(nxt, TL["words"][g[-1]]["end"] + 0.6)
        out.append(dict(idx=g, start=start, end=end))
    return out

GROUPS = caption_groups()
SHOT_WORD_INDEX = {}
for i, w in enumerate(TL["words"]):
    k = sum(1 for v in TL["words"][:i] if v["shot"] == w["shot"]); SHOT_WORD_INDEX[i] = (w["shot"], k)

def hidden_word(i): return SHOT_WORD_INDEX[i] in HEADLINE_WORDS | BUBBLE_WORDS
def disp(w): return w.upper().replace("...", "…")

def draw_captions(cx, t):
    g = next((g for g in GROUPS if g["start"] <= t < g["end"]), None)
    if not g: return
    idx = [i for i in g["idx"] if not hidden_word(i)]
    if not idx: return
    words = [disp(TL["words"][i]["w"]) for i in idx]
    size = 74; gap = 0.28
    total = sum(text_width(w, F_BOLD, size) for w in words) + gap * size * (len(words) - 1)
    if total > 840:
        size *= 840 / total; total = 840
    y = 1395
    p = ease_out(prog(t, g["start"], g["start"] + 0.12)); s = lerp(0.9, 1.0, p)
    x = CX - total / 2
    cx.push(CX, y, s)
    for i, w in zip(idx, words):
        ww = text_width(w, F_BOLD, size)
        wd = TL["words"][i]
        active = wd["start"] <= t < max(wd["end"], wd["start"] + 0.12) or (
            t >= wd["start"] and i == idx[-1])
        spoken = t >= wd["start"]
        col = RED if active else WHITE
        a = 1.0 if spoken else 0.55
        # dark outline for legibility
        set_font(cx.m, F_BOLD, size); cx.m.move_to(x, y + size * 0.36); cx.m.text_path(w)
        cx.m.set_source_rgba(0, 0, 0, 0.85); cx.m.set_line_width(10); cx.m.stroke()
        draw_text(cx, None, w, x, y, size, F_BOLD, col, a, anchor="l", glow_alpha=(0.9 if active else 0.12))
        x += ww + gap * size
    cx.pop_()

# ---------------------------------------------------------------- shots
def S(name): return SHOTS[name]
def wt(name, i): return S(name)["words"][i]["start"]
def we(name, i): return S(name)["words"][i]["end"]
FIG_Y_BATT = 700

def battery_level_loop(t):
    """Battery for the loop bridge: loop shot drains 100% -> 72%, hook continues 72% -> 34%."""
    lp = S("loop"); hk = S("hook")
    if lp["start"] <= t:
        u = prog(t, lp["start"], lp["end"]); return lerp(1.0, 0.72, u * u * 0.5 + u * 0.5)
    u = prog(t, hk["start"], hk["end"]); return lerp(0.72, 0.34, u)

def scene_hook(cx, t, sh):
    figure(cx, CX, mix(P_idle(t), P_slump(t), ease_io(prog(t, wt("hook", 2), sh["end"])) * 0.6))
    battery(cx, CX, FIG_Y_BATT, battery_level_loop(t), t)
    headline(cx, "MOTIVATION", t, sh["start"] - 0.10, red=True)   # already mid-slam on frame 0

def scene_monday(cx, t, sh):
    small_caption(cx, "MONDAY", t, sh["start"] + 0.05)
    t0 = wt("monday", 0)
    figure(cx, CX, mix(P_idle(t), P_bounce(t, t0), ease_out(prog(t, t0, t0 + 0.25))))
    lvl = lerp(0.34, 1.0, ease_out(prog(t, sh["start"], sh["start"] + 0.35)))
    by = lerp(FIG_Y_BATT, 540, ease_io(prog(t, sh["start"], sh["start"] + 0.4)))
    battery(cx, CX, by, lvl, t)
    pill(cx, "LET'S GO", 735, 800, t, wt("monday", 4))

def scene_wednesday(cx, t, sh):
    small_caption(cx, "WEDNESDAY", t, sh["start"] + 0.05)
    tg = wt("wednesday", 3)
    lvl = lerp(1.0, 0.0, ease_in(prog(t, sh["start"] + 0.1, tg)) * 0.8 + 0.2 * prog(t, sh["start"] + 0.1, tg))
    sit = ease_io(prog(t, tg + 0.05, tg + 0.7))
    p = mix(mix(P_idle(t), P_slump(t), ease_io(prog(t, sh["start"], tg))), P_sit_ground(), sit)
    figure(cx, CX, p)
    battery(cx, CX, 540, lvl, t, xbadge_t=tg)

def scene_diligence(cx, t, sh):
    t0 = wt("diligence", 3)
    headline(cx, "DILIGENCE", t, t0)
    k = 5; ticks = [sh["start"] + 0.25 + i * 0.32 for i in range(k)]
    checklist(cx, 700, 830, t, ticks, alpha=fade(t, sh["start"], 0.2))
    desk(cx, 250); figure(cx, 250, P_desk(t, 1.0))

GRID = [(c, r) for r in range(4) for c in range(5)]
def grid_pos(i):
    c, r = GRID[i]; return 150 + c * 160, 410 + r * 136

def scene_grind(cx, t, sh):
    n = len(GRID)
    t_a, t_b = sh["start"] + 0.15, wt("grind", 6) - 0.1
    times = [lerp(t_a, t_b, (i / (n - 1)) ** 0.85) for i in range(n)]
    done = sum(1 for x in times if t >= x)
    small_caption(cx, f"TASKS DONE  {done:02d}/{n}", t, sh["start"], y=310)
    for i in range(n):
        x, y = grid_pos(i)
        cx.m.arc(x, y, 52, 0, 2 * math.pi); cx.m.set_source_rgba(1, 1, 1, 0.22); cx.m.set_line_width(3); cx.m.stroke()
        badge(cx, x, y, 52, "v", t, times[i], color=WHITE, filled=False)
    # "every single day": the whole grid pulses
    if t > wt("grind", 6):
        pr = prog(t, wt("grind", 6), we("grind", 8))
        pill(cx, "EVERY DAY", 730, 960, t, wt("grind", 6), color=WHITE, outline=True, glow=False, size=36)
    desk(cx, 250, screen_glow=0.4); figure(cx, 250, P_desk(t, 1.0, speed=16))

def scene_burnout(cx, t, sh):
    n = len(GRID)
    t_a, t_b = wt("burnout", 1), we("burnout", 7)
    order = sorted(range(n), key=lambda i: (GRID[i][0] + GRID[i][1]) * 10 + i)
    flip_t = {i: lerp(t_a, t_b, k / (n - 1)) for k, i in enumerate(order)}
    tb = wt("burnout", 8)
    grid_a = 1 - fade(t, tb - 0.15, 0.25)
    if grid_a > 0.01:
        small_caption(cx, "NO DIRECTION", t, sh["start"], y=310, alpha=grid_a)
        for i in range(n):
            x, y = grid_pos(i); ft = flip_t[i]
            fp = prog(t, ft, ft + 0.18)
            if fp <= 0:
                badge(cx, x, y, 52, "v", t, -1, color=WHITE, filled=False, alpha=grid_a)
            elif fp < 0.5:
                badge(cx, x, y, 52, "v", t, -1, color=WHITE, filled=False, flip=math.cos(fp * math.pi), alpha=grid_a)
            else:
                badge(cx, x, y, 52, "x", t, -1, color=RED, flip=-math.cos(fp * math.pi), alpha=grid_a, glow=False)
    else:
        small_caption(cx, "BUSY ≠ BETTER", t, tb, y=310)
    toggle(cx, 500, 560, "BUSY", True, t, tb)
    toggle(cx, 500, 760, "BETTER", False, t, wt("burnout", 9) + 0.2)
    down = ease_io(prog(t, wt("burnout", 4), wt("burnout", 7) + 0.3))
    desk(cx, 250, screen_glow=0.3 * (1 - down))
    figure(cx, 250, mix(P_desk(t, 1.0 - down, speed=14), P_headdown(), down))

def scene_discipline(cx, t, sh):
    t0 = wt("discipline", 0)
    headline(cx, "DISCIPLINE", t, t0, red=True)
    figure(cx, CX, P_idle(t))
    small_caption(cx, "DIFFERENT", t, wt("discipline", 2), y=330)

def scene_days(cx, t, sh):
    t1 = sh["start"]; t_dont = we("days", 14)
    tday1, tday100 = wt("days", 15), wt("days", 17)
    # calendar: flips 1 -> 100 during the first sentence, then shows 1, then 100 on the VO beats
    if t < tday1 - 0.05:
        u = ease_io(prog(t, t1 + 0.2, t_dont - 0.2)); num = 1 + int(round(99 * u)); ft = t1 + 0.2 + (math.floor(u * 99) / 99) * 0
        # flip time: when the number last changed (approx) -> constant flicker while fast
        ft = t - ((t * 30) % 3) / 30
    elif t < tday100:
        num, ft = 1, tday1
    else:
        num, ft = 100, tday100
    small_caption(cx, "DAY 1  →  DAY 100", t, t1 + 0.05)
    calendar(cx, CX, 560, num, t, ft, alpha=fade(t, t1, 0.2))
    # same path every day: walk in place, ground + background scroll
    speed = 260.0
    scroll = (t - t1) * speed
    ph = (t - t1) * 2 * math.pi * 1.55
    # grey NOT TODAY figure scrolls past during "even on the days you don't"
    tg = wt("days", 9) - 0.6
    gx = 1150 - (t - tg) * speed
    if -200 < gx < 1250 and t >= tg:
        figure(cx, gx, P_sit_ground(), color=GREY, glow=False, flip=True)
        pill(cx, "NOT TODAY", gx + 10, 765, t, tg + 0.5, color=(0.22, 0.22, 0.22), text_color=GREY, glow=False, size=34)
    figure(cx, CX, P_walk(ph))
    # Same walk / Same choice ticks
    for k, i in enumerate((21, 23)):
        badge(cx, 215 + 510 * k, 930, 40, "v", t, wt("days", i), color=RED)
        draw_text(cx, None, ["SAME WALK", "SAME CHOICE"][k], 215 + 510 * k, 998, 26, F_SEMI, WHITE,
                  0.85 * fade(t, wt("days", i)), spacing=0.2)
    return scroll

CH = dict(x0=110, x1=870, y0=1130, y1=430)  # chart box (y0 = baseline)
def chart_pt(u, v): return CH["x0"] + (CH["x1"] - CH["x0"]) * u, CH["y0"] - (CH["y0"] - CH["y1"]) * v

def curve_motivation(u):  # spike then crash
    return 0.82 * math.exp(-((u - 0.18) / 0.07) ** 2) + 0.04 + 0.02 * math.sin(u * 40) * (u > 0.3)
def curve_diligence(u):   # climbs then flatlines
    return 0.48 * (1 - math.exp(-u / 0.16)) + 0.02
def curve_discipline(u):  # steady rise, keeps going
    return 0.05 + 0.95 * u ** 1.15

def draw_curve(cx, f, frac, color, width=8, glow=True, u_max=1.0, alpha=1.0, extend=0.0):
    if frac <= 0: return None
    n = 160; us = [u_max * frac * k / n for k in range(n + 1)]
    pts = [chart_pt(u, f(u)) for u in us]
    for c in cx.both(glow):
        c.set_source_rgba(*color, alpha if c is cx.m else alpha); c.set_line_width(width)
        c.move_to(*pts[0])
        for p in pts[1:]: c.line_to(*p)
        c.stroke()
    end = pts[-1]
    for c in cx.both(glow):
        c.set_source_rgba(*color, alpha); c.arc(end[0], end[1], width * 1.3, 0, 2 * math.pi); c.fill()
    return end

def scene_chart(cx, t, sh):
    small_caption(cx, "SPARK  ·  FUEL  ·  ENGINE", t, sh["start"] + 0.05, y=330)
    c = cx.m
    a = fade(t, sh["start"], 0.25)
    c.set_source_rgba(1, 1, 1, 0.5 * a); c.set_line_width(3)
    c.move_to(CH["x0"], CH["y1"] - 20); c.line_to(CH["x0"], CH["y0"]); c.line_to(CH["x1"] + 40, CH["y0"]); c.stroke()
    for k in range(1, 4):
        y = CH["y0"] - (CH["y0"] - CH["y1"]) * k / 4
        c.set_source_rgba(1, 1, 1, 0.08 * a); c.set_dash([6, 10]); c.move_to(CH["x0"], y); c.line_to(CH["x1"], y); c.stroke(); c.set_dash([])
    draw_text(cx, None, "TIME →", CH["x1"] - 40, CH["y0"] + 40, 26, F_SEMI, WHITE, 0.6 * a, spacing=0.25)
    tm, td, tq = wt("chart", 0), wt("chart", 4), wt("chart", 7)
    fm = ease_io(prog(t, tm, tm + 1.6)); fd = ease_io(prog(t, td, td + 1.5))
    fq = ease_io(prog(t, tq, sh["end"] - 0.25))
    dim = 0.45 if t > tq + 0.3 else 1.0
    e = draw_curve(cx, curve_motivation, fm, WHITE, alpha=lerp(1, 0.6, 1 - dim) if dim < 1 else 1)
    if fm > 0.12: pill(cx, "MOTIVATION", chart_pt(0.18, 0.86)[0] + 175, chart_pt(0.18, 0.86)[1] + 10, t, tm + 0.3,
                       color=WHITE, size=32, outline=True, glow=False)
    draw_curve(cx, curve_diligence, fd, GREY, glow=False)
    if fd > 0.3: pill(cx, "DILIGENCE", chart_pt(0.80, 0.5)[0], chart_pt(0.80, 0.5)[1] + 52, t, td + 0.45,
                      color=GREY, text_color=(0, 0, 0), size=32, glow=False)
    # discipline extends past the chart (u up to 1.12) -> "keeps going"
    e = draw_curve(cx, curve_discipline, fq, RED, width=10, u_max=1.06)
    if e and fq > 0.35:
        pill(cx, "DISCIPLINE", 590, 470, t, tq + 0.5, size=34)

def scene_ask(cx, t, sh):
    fx = 300
    figure(cx, fx, mix(P_idle(t), pose(lua=-9, rua=40, rfa=110, tilt=-6), ease_io(prog(t, wt("ask", 4), wt("ask", 4) + 0.3))))
    t0 = wt("ask", 4); tx = we("ask", 8) - 0.05
    shake = math.sin((t - tx) * 70) * 10 * math.exp(-max(0, t - tx) / 0.15) if t > tx else 0
    al = 1 - 0.5 * fade(t, tx + 0.2, 0.3)
    small_caption(cx, "THE WRONG QUESTION", t, sh["start"] + 0.05)
    r = speech_bubble(cx, 545 + shake, 640, "DO I FEEL LIKE IT?", t, t0, alpha=al, tail_x=420)
    if r: badge(cx, 545 + r[0] / 2 - 20, 640 - r[1] / 2 + 10, 50, "x", t, tx)

STEPS = 5
def step_geom(i):  # top-left of each step block
    sw, shh = 128, 56
    return 150 + i * sw, GROUND - (i + 1) * shh, sw, shh

def stairs_height(x):
    for i in range(STEPS - 1, -1, -1):
        sx, sy, sw, _ = step_geom(i)
        if x >= sx + 10: return sy
    return GROUND

def scene_becoming(cx, t, sh):
    small_caption(cx, "THE RIGHT QUESTION", t, sh["start"] + 0.05)
    # glowing steps appear one by one
    for i in range(STEPS):
        sx, sy, sw, shh = step_geom(i)
        ta = sh["start"] + 0.08 * i
        a = fade(t, ta, 0.2)
        for c in cx.both():
            aa = a if c is cx.m else a * 0.8
            c.set_source_rgba(1, 1, 1, aa); c.set_line_width(5)
            c.move_to(sx, sy); c.line_to(sx + sw, sy); c.stroke()
            c.set_source_rgba(1, 1, 1, aa * 0.25); c.set_line_width(3)
            c.move_to(sx, sy); c.line_to(sx, sy + shh); c.stroke()
    tb = wt("becoming", 5)
    t_start, t_top = sh["start"] + 0.15, tb + 0.15
    u = ease_io(prog(t, t_start, t_top))
    x0, x1 = 90, step_geom(STEPS - 1)[0] + 70
    x = lerp(x0, x1, u)
    # smooth step heights
    gy = stairs_height(x)
    gy_prev = stairs_height(x - 40)
    gy = lerp(gy_prev, gy, 0.5)
    vic = ease_out(prog(t, t_top, t_top + 0.35))
    ph = (t - t_start) * 2 * math.pi * 1.7
    p = mix(P_climb(ph), P_victory(t, t_top), vic) if t > t_start else P_idle(t)
    if t >= t_top:
        floor_ring(cx, x1, step_geom(STEPS - 1)[1] + 2, t, t_top)
    figure(cx, x, p, ground_y=gy)
    pill(cx, "BECOMING", min(x1, 780), step_geom(STEPS - 1)[1] - 450, t, tb + 0.05, size=46)

def scene_loop(cx, t, sh):
    figure(cx, CX, P_idle(t))
    battery(cx, CX, FIG_Y_BATT, battery_level_loop(t), t)

SCENES = dict(hook=scene_hook, monday=scene_monday, wednesday=scene_wednesday, diligence=scene_diligence,
              grind=scene_grind, burnout=scene_burnout, discipline=scene_discipline, days=scene_days,
              chart=scene_chart, ask=scene_ask, becoming=scene_becoming, loop=scene_loop)

# events that get a 2-3 frame white glow flash
def flash_times():
    return [wt("diligence", 3), wt("discipline", 0), wt("chart", 7), wt("becoming", 5) + 0.15]
FLASHES = flash_times()

def camera_zoom(name, t, sh):
    u = prog(t, sh["start"], sh["end"])
    if name == "loop":           # zoom back down onto the battery: 1.16 -> 1.00, lands exactly on frame 0
        return lerp(1.16, 1.0, ease_io(u))
    return 1.0 + 0.06 * ease_io(u) if name == "hook" else 1.0 + 0.06 * ease_out(u)

def spot_alpha(name, t, sh):
    if name == "burnout":       # lights go out before "Discipline is different"
        return 1 - ease_in(prog(t, sh["end"] - 0.45, sh["end"] - 0.05))
    if name == "discipline":
        return 1.0 if t >= wt("discipline", 0) else 0.0
    return 1.0

def spot_x(name):
    return {"diligence": 270, "grind": 270, "burnout": 270, "ask": 300}.get(name, CX)

# ---------------------------------------------------------------- frame assembly
_vig = {}
def vignette(scale):
    if scale not in _vig:
        h, w = int(H * scale), int(W * scale)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = (xx / w - 0.45) / 0.75; dy = (yy / h - 0.47) / 0.75
        r = np.sqrt(dx * dx + dy * dy)
        _vig[scale] = np.clip(1.0 - 0.75 * np.clip(r - 0.35, 0, None) ** 1.4, 0.25, 1.0)[..., None]
    return _vig[scale]

def shot_at(t):
    for name in ORDER:
        if SHOTS[name]["start"] <= t < SHOTS[name]["end"]: return name
    return ORDER[-1]

def render_frame(i, scale=1.0):
    t = i / FPS
    name = shot_at(t); sh = SHOTS[name]
    cx = Ctx(scale)
    z = camera_zoom(name, t, sh)
    dark = 0.0
    if name == "burnout": dark = 0.85 * ease_in(prog(t, sh["end"] - 0.45, sh["end"] - 0.05))
    if name == "discipline": dark = 0.0 if t >= wt("discipline", 0) else 0.85
    shift = (0.0, 0.0)
    if name == "days": shift = ((t - sh["start"]) * 260.0, 0.0)
    background(cx, t, z, shift, dark)
    # world (pushed-in) layer
    zc = (CX, 860)
    cx.push(zc[0], zc[1], z)
    sa = spot_alpha(name, t, sh)
    if name not in ("chart",):
        spotlight(cx, spot_x(name) if name != "becoming" else 600, sa)
        has_fig = name not in ("chart",)
        ground(cx, None if name == "becoming" else spot_x(name), alpha=1.0 - dark,
               dash_offset=-shift[0])
    if dark > 0:
        # whole scene dims for the lights-out moment
        pass
    SCENES[name](cx, t, sh)
    cx.pop_()
    draw_captions(cx, t)
    # ---- composite: main + bloom (additive) -> vignette -> flash
    stride = cx.sm.get_stride()
    hh, ww = int(H * scale), int(W * scale)
    m = np.ndarray((hh, stride // 4, 4), np.uint8, cx.sm.get_data())[:, :ww, :3][..., ::-1].astype(np.float32)
    g = np.ndarray((hh, stride // 4, 4), np.uint8, cx.sg.get_data())[:, :ww, :3][..., ::-1]
    gi = Image.fromarray(np.ascontiguousarray(g))
    small = gi.resize((ww // 4, hh // 4), Image.BILINEAR)
    b1 = np.asarray(small.filter(ImageFilter.GaussianBlur(5 * scale)).resize((ww, hh), Image.BILINEAR), np.float32)
    b2 = np.asarray(small.filter(ImageFilter.GaussianBlur(16 * scale)).resize((ww, hh), Image.BILINEAR), np.float32)
    out = m * (1 - dark * 0.6) + b1 * 1.1 + b2 * 0.9
    out *= vignette(scale)
    fl = 0.0
    for ft in FLASHES:
        d = t - ft
        if 0 <= d < 3.5 / FPS: fl = max(fl, [0.55, 0.32, 0.12, 0.05][int(d * FPS)])
    if fl: out = out + (255 - out) * fl
    return np.clip(out, 0, 255).astype(np.uint8)


def _worker(args):
    i, scale = args
    return render_frame(i, scale).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--still", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    a = ap.parse_args()
    if a.still:
        for ts in a.still.split(","):
            fr = render_frame(int(round(float(ts) * FPS)), 0.5 if a.preview else 1.0)
            Image.fromarray(fr).save(os.path.join(BUILD, f"still_{float(ts):06.2f}.png"))
        return
    scale = 0.5 if a.preview else 1.0
    n = int(round(T_TOTAL * FPS))
    out = a.out or os.path.join(BUILD, "video_preview.mp4" if a.preview else "video.mp4")
    ww, hh = int(W * scale), int(H * scale)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ww}x{hh}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast" if a.preview else "slow",
                           "-crf", "26" if a.preview else "17", "-pix_fmt", "yuv420p", "-tune", "animation", out],
                          stdin=subprocess.PIPE)
    from multiprocessing import Pool
    with Pool(a.jobs) as pool:
        for k, buf in enumerate(pool.imap(_worker, [(i, scale) for i in range(n)], chunksize=4)):
            ff.stdin.write(buf)
            if k % 150 == 0: print(f"  frame {k}/{n}", flush=True)
    ff.stdin.close(); ff.wait()
    print("wrote", out, n, "frames")


if __name__ == "__main__":
    main()
