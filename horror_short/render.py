"""Layered 2D vector renderer (pycairo) for the looping horror short.
Every shot is drawn procedurally per frame: background / character / foreground layers,
camera push-ins with parallax, rain, flickering lamp, phone glow, blinks, knock shake.
Captions are drawn last. Frames are piped to ffmpeg in parallel chunks."""
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
import cairo

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(HERE, "build")
W, H, FPS = 1080, 1920, 30
TL = json.load(open(os.path.join(B, "timeline.json")))
D = TL["length"]
NF = int(round(D * FPS))
D = NF / FPS
SEG = TL["segs"]
TAG = {s["tag"]: s for s in SEG if s["tag"]}
T = {k: v["start"] for k, v in TAG.items()}
def WT(tag, word, which="start"):
    """Time of a word (first match) inside the line with this tag."""
    for w in TAG[tag]["words"]:
        if w["w"].strip('".,…?!').lower() == word.lower(): return w[which]
    raise KeyError((tag, word))
CHOICE_ON = TAG["choice"]["end"] + 0.05
TAP = T["answer"] - 0.5
SLOW_END = TAG["knocks"]["end"]
KNOCKS = [SLOW_END + 0.15, SLOW_END + 0.95, SLOW_END + 1.75]
BUZZ = T["text"] + 0.15
FLIP = T["clock306"] + 0.12
THUMB_TAP = WT("thumb", "thumb", "end") + 0.05
REVEAL = D - 0.25        # clock on the calling screen ticks to 3:07 -> becomes frame 0
LW = 7.0

# ---------------------------------------------------------------- helpers
def hx(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

INK = hx("#121016")
SKIN, SKIN_SH = hx("#f3efe8"), hx("#bdb6c6")
BEANIE, BEANIE_SH = hx("#85868d"), hx("#62636c")
HOOD, HOOD_SH = hx("#6a2333"), hx("#461521")
PINK, PURPLE, BLUE, WARM = hx("#ff4fa8"), hx("#8b5cff"), hx("#6fb8ff"), hx("#ffcf7a")

def setc(ctx, c, a=None):
    ctx.set_source_rgba(c[0], c[1], c[2], c[3] if a is None else a)

def fs(ctx, fill, lw=LW, line=INK):
    if fill is not None:
        setc(ctx, fill); ctx.fill_preserve()
    if lw:
        setc(ctx, line); ctx.set_line_width(lw); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    else:
        ctx.new_path()

def rr(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()

def ell(ctx, x, y, rx, ry):
    ctx.save(); ctx.translate(x, y); ctx.scale(rx, ry); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()

def poly(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    ctx.close_path()

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def eout(x): x = clamp(x); return 1 - (1 - x) ** 3
def eback(x):
    x = clamp(x); c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def lerp(a, b, x): return a + (b - a) * x

def radial(ctx, x, y, r, c, a0, a1=0.0, op=cairo.OPERATOR_OVER, r0=0):
    g = cairo.RadialGradient(x, y, r0, x, y, r)
    g.add_color_stop_rgba(0, c[0], c[1], c[2], a0); g.add_color_stop_rgba(1, c[0], c[1], c[2], a1)
    ctx.save(); ctx.set_operator(op); ctx.set_source(g); ctx.paint(); ctx.restore()

def multiply_light(ctx, lights, ambient):
    """Darken the whole frame (multiply) except where lights are: one cel-like light pass."""
    ctx.push_group()
    setc(ctx, ambient); ctx.paint()
    ctx.set_operator(cairo.OPERATOR_LIGHTEN)
    for (x, y, r, c, inner) in lights:
        g = cairo.RadialGradient(x, y, 0, x, y, r)
        g.add_color_stop_rgba(0, c[0], c[1], c[2], 1)
        g.add_color_stop_rgba(inner, c[0], c[1], c[2], 1)
        g.add_color_stop_rgba(1, ambient[0], ambient[1], ambient[2], 1)
        ctx.set_source(g); ctx.paint()
    pat = ctx.pop_group()
    ctx.save(); ctx.set_operator(cairo.OPERATOR_MULTIPLY); ctx.set_source(pat); ctx.paint(); ctx.restore()

def lamp_flicker(t):
    f = 1 - 0.035 * (math.sin(t * 13.1) * 0.5 + math.sin(t * 29.7 + 1.3) * 0.5)
    for c in (8.3, 21.4, 37.9, 46.2, 53.1):   # a few brief dips
        d = t - c
        if 0 < d < 0.22: f -= 0.28 * math.sin(d / 0.22 * math.pi) * (0.6 + 0.4 * math.sin(d * 90))
    return f

def shake(t, amp=26):
    dx = dy = rot = 0.0
    for k in KNOCKS:
        d = t - k
        if 0 <= d < 0.45:
            e = math.exp(-d * 9) * amp
            dx += e * math.sin(d * 71); dy += e * math.cos(d * 53) * 0.8; rot += e * 0.0009 * math.sin(d * 61)
    return dx, dy, rot

class Cam:
    """Camera with zoom around a focus point, pan, and per-layer parallax depth."""
    def __init__(self, ctx, zoom=1.0, fx=W / 2, fy=H / 2, px=0, py=0, rot=0, shk=(0, 0, 0)):
        self.ctx, self.z, self.fx, self.fy, self.px, self.py, self.rot, self.shk = ctx, zoom, fx, fy, px, py, rot, shk
    def layer(self, depth=1.0):
        c = self.ctx; c.save()
        z = 1 + (self.z - 1) * depth
        c.translate(W / 2 + self.shk[0] * depth, H / 2 + self.shk[1] * depth)
        c.rotate(self.rot + self.shk[2])
        c.scale(z, z)
        c.translate(-self.fx + self.px * depth, -self.fy + self.py * depth)
        return self
    def __enter__(self): return self
    def __exit__(self, *a): self.ctx.restore()

# ---------------------------------------------------------------- world pieces
def periodic_rain(ctx, x0, y0, w, h, t, n=70, seed=3, color=(0.75, 0.82, 1.0), alpha=0.35, length=60, lw=2.2):
    """Rain streaks; each streak loops an integer number of times over the video so the loop is seamless."""
    rng = np.random.default_rng(seed)
    ctx.save(); rr(ctx, x0, y0, w, h, 0); ctx.clip()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n):
        xs = rng.uniform(0, 1); ph = rng.uniform(0, 1); k = int(rng.integers(30, 55)); L = length * rng.uniform(0.6, 1.3)
        y = ((ph + k * t / D) % 1.0) * (h + L) - L
        x = x0 + xs * w + (y / h) * 18
        ctx.set_source_rgba(color[0], color[1], color[2], alpha * rng.uniform(0.4, 1))
        ctx.set_line_width(lw * rng.uniform(0.6, 1.2))
        ctx.move_to(x, y0 + y); ctx.line_to(x + 5, y0 + y + L); ctx.stroke()
    ctx.restore()

def droplets(ctx, x0, y0, w, h, t, n=40, seed=5):
    rng = np.random.default_rng(seed)
    ctx.save(); rr(ctx, x0, y0, w, h, 0); ctx.clip()
    for i in range(n):
        x = x0 + rng.uniform(0, w); r = rng.uniform(3, 9); k = int(rng.integers(1, 4)); ph = rng.uniform(0, 1)
        slide = ((ph + k * t / D) % 1.0)
        y = y0 + rng.uniform(0, h) + (slide ** 6) * h * 0.4
        ctx.set_source_rgba(0.9, 0.85, 1, 0.22); ell(ctx, x, y, r * 0.8, r); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35); ell(ctx, x - r * 0.3, y - r * 0.35, r * 0.25, r * 0.25); ctx.fill()
    ctx.restore()

def night_window(ctx, x, y, w, h, t, blinds=True, open_frac=0.55, frame_lw=LW):
    """Window: night sky, neon sign bokeh (pink/purple), rain, droplets, blinds slats."""
    ctx.save(); rr(ctx, x, y, w, h, 4); ctx.clip()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, 0.10, 0.08, 0.20, 1); g.add_color_stop_rgba(1, 0.24, 0.10, 0.28, 1)
    ctx.set_source(g); ctx.paint()
    pulse = 0.85 + 0.15 * math.sin(t * 2 * math.pi * 7 / D * 10)
    radial(ctx, x + w * 0.7, y + h * 0.35, w * 0.7, PINK, 0.85 * pulse)
    radial(ctx, x + w * 0.2, y + h * 0.75, w * 0.6, PURPLE, 0.6)
    radial(ctx, x + w * 0.85, y + h * 0.8, w * 0.3, hx("#ffb36b"), 0.35)
    # distant building silhouettes
    setc(ctx, hx("#140d22", 0.8))
    for i, (bx, bw, bh) in enumerate([(0.0, .22, .45), (.2, .16, .62), (.38, .25, .38), (.62, .2, .55), (.82, .2, .42)]):
        ctx.rectangle(x + bx * w, y + h * (1 - bh), bw * w, bh * h + 2); ctx.fill()
    for i in range(18):
        rng = np.random.default_rng(100 + i)
        wx = x + rng.uniform(0.02, 0.95) * w; wy = y + h * rng.uniform(0.55, 0.95)
        ctx.set_source_rgba(1, 0.85, 0.5, 0.35 * (0.5 + 0.5 * math.sin(i * 2.1))); ctx.rectangle(wx, wy, 8, 10); ctx.fill()
    periodic_rain(ctx, x, y, w, h, t, n=int(w * h / 5000), alpha=0.32)
    droplets(ctx, x, y, w, h, t, n=int(w * h / 9000))
    if blinds:
        n = int(h / 34)
        for i in range(n):
            sy = y + i * h / n
            th = (h / n) * (1 - open_frac)
            setc(ctx, hx("#2b2433")); ctx.rectangle(x, sy, w, th); ctx.fill()
            setc(ctx, hx("#5a4a63", 0.9)); ctx.rectangle(x, sy, w, 3); ctx.fill()
        setc(ctx, hx("#1a1520")); ctx.rectangle(x + w * 0.3 - 2, y, 4, h); ctx.rectangle(x + w * 0.7 - 2, y, 4, h); ctx.fill()
    ctx.restore()
    rr(ctx, x, y, w, h, 4); fs(ctx, None, frame_lw * 1.6, hx("#2a2230"))
    rr(ctx, x, y, w, h, 4); fs(ctx, None, frame_lw)

def blind_stripes(ctx, x0, y0, angle, count, spacing, thick, length, alpha, color=PINK, t=0):
    """Neon light through blinds projected across the room (screen blend)."""
    ctx.save(); ctx.set_operator(cairo.OPERATOR_SCREEN)
    ctx.translate(x0, y0); ctx.rotate(angle)
    for i in range(count):
        g = cairo.LinearGradient(0, 0, length, 0)
        a = alpha * (0.85 + 0.15 * math.sin(i * 1.7 + t * 0.9))
        g.add_color_stop_rgba(0, color[0], color[1], color[2], a)
        g.add_color_stop_rgba(0.7, color[0], color[1], color[2], a * 0.6)
        g.add_color_stop_rgba(1, color[0], color[1], color[2], 0)
        ctx.set_source(g); poly(ctx, [(0, i * spacing), (length, i * spacing * 1.35), (length, i * spacing * 1.35 + thick * 1.6), (0, i * spacing + thick)]); ctx.fill()
    ctx.restore()

def wallpaper(ctx, x, y, w, h, base="#4d4656", stripe="#433d4c", seed=1):
    setc(ctx, hx(base)); ctx.rectangle(x, y, w, h); ctx.fill()
    setc(ctx, hx(stripe))
    sx = x - (x % 60)
    while sx < x + w:
        ctx.rectangle(sx, y, 22, h); sx += 60
    ctx.fill()
    # small damask dots
    setc(ctx, hx("#5b5364", 0.55))
    for i in range(int(w / 60) + 2):
        for j in range(int(h / 90) + 1):
            ell(ctx, x - (x % 60) + i * 60 + 41, y + j * 90 + (i % 2) * 45, 5, 8); ctx.fill()
    rng = np.random.default_rng(seed)    # grime / water stains
    for i in range(7):
        sxp, syp, r = x + rng.uniform(0, w), y + rng.uniform(0, h), rng.uniform(40, 160)
        radial_area(ctx, sxp, syp, r, hx("#2d2733"), 0.35)

def radial_area(ctx, x, y, r, c, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, c[0], c[1], c[2], a); g.add_color_stop_rgba(1, c[0], c[1], c[2], 0)
    ctx.set_source(g); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()

def carpet(ctx, pts, base="#4a3a3a"):
    poly(ctx, pts); setc(ctx, hx(base)); ctx.fill_preserve(); ctx.save(); ctx.clip()
    rng = np.random.default_rng(9)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    for i in range(500):
        x = rng.uniform(min(xs), max(xs)); y = rng.uniform(min(ys), max(ys))
        ctx.set_source_rgba(0.2, 0.14, 0.14, 0.35); ctx.rectangle(x, y, 3, 2); ctx.fill()
    radial_area(ctx, (min(xs) + max(xs)) * 0.4, max(ys) * 0.95, 160, hx("#2f2424"), 0.5)
    ctx.restore(); ctx.new_path()

def lamp(ctx, x, y, s, on=1.0):
    """Small bedside lamp: base at (x,y)."""
    poly(ctx, [(x - 40 * s, y), (x + 40 * s, y), (x + 28 * s, y - 22 * s), (x - 28 * s, y - 22 * s)]); fs(ctx, hx("#3b3036"))
    ctx.rectangle(x - 6 * s, y - 120 * s, 12 * s, 100 * s); fs(ctx, hx("#8a7a5e"))
    poly(ctx, [(x - 95 * s, y - 115 * s), (x + 95 * s, y - 115 * s), (x + 62 * s, y - 225 * s), (x - 62 * s, y - 225 * s)])
    fs(ctx, (1.0 * on + 0.3, 0.82 * on + 0.25, 0.5 * on + 0.2, 1))
    ctx.save(); poly(ctx, [(x - 95 * s, y - 115 * s), (x + 95 * s, y - 115 * s), (x + 62 * s, y - 225 * s), (x - 62 * s, y - 225 * s)]); ctx.clip()
    setc(ctx, hx("#c8963f", 0.6)); poly(ctx, [(x + 20 * s, y - 115 * s), (x + 95 * s, y - 115 * s), (x + 62 * s, y - 225 * s), (x + 15 * s, y - 225 * s)]); ctx.fill()
    ctx.restore()

def nightstand(ctx, x, y, w, h):
    rr(ctx, x, y, w, 34, 6); fs(ctx, hx("#6e4a33"))
    ctx.rectangle(x + 12, y + 34, w - 24, h); fs(ctx, hx("#563826"))
    rr(ctx, x + 30, y + 60, w - 60, h * 0.38, 6); fs(ctx, hx("#664430"))
    ell(ctx, x + w / 2, y + 60 + h * 0.19, 10, 10); fs(ctx, hx("#c9a56a"), 4)

# ---------------------------------------------------------------- character "YOU"
def mitten(ctx, x, y, s, rot=0.0, thumb=1, fill=SKIN):
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s)
    ctx.move_to(-30, 30); ctx.curve_to(-38, -10, -30, -48, 0, -50); ctx.curve_to(30, -48, 38, -10, 30, 30)
    ctx.curve_to(20, 44, -20, 44, -30, 30); ctx.close_path()
    ctx.restore(); fs(ctx, fill)
    if thumb:
        ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s)
        ctx.move_to(-28, 8); ctx.curve_to(-58, 0, -62, -26, -46, -32); ctx.curve_to(-36, -36, -30, -20, -26, -10)
        ctx.restore(); fs(ctx, fill)

def draw_you(ctx, x, y, R, p, t=0.0):
    """Head centered at (x,y), radius R. p: dict with worry, surprise, blink, look, face, mouth, body, light."""
    worry = p.get("worry", 0.3); sur = p.get("surprise", 0.0); blink = p.get("blink", 0.0)
    lx, ly = p.get("look", (0, 0)); fx = p.get("face", 0.0); light = p.get("light", 1)
    lw = max(3.0, R * 0.055)
    if p.get("body", True):
        # hood behind head
        ell(ctx, x, y + R * 0.78, R * 0.92, R * 0.42); fs(ctx, HOOD_SH, lw)
        # torso
        ctx.move_to(x - R * 0.85, y + R * 0.75)
        ctx.curve_to(x - R * 1.35, y + R * 1.1, x - R * 1.5, y + R * 2.4, x - R * 1.4, y + R * 3.3)
        ctx.line_to(x + R * 1.4, y + R * 3.3)
        ctx.curve_to(x + R * 1.5, y + R * 2.4, x + R * 1.35, y + R * 1.1, x + R * 0.85, y + R * 0.75)
        ctx.close_path(); fs(ctx, HOOD, lw)
        ctx.save()
        ctx.move_to(x - R * 0.85, y + R * 0.75); ctx.curve_to(x - R * 1.35, y + R * 1.1, x - R * 1.5, y + R * 2.4, x - R * 1.4, y + R * 3.3)
        ctx.line_to(x + R * 1.4, y + R * 3.3); ctx.curve_to(x + R * 1.5, y + R * 2.4, x + R * 1.35, y + R * 1.1, x + R * 0.85, y + R * 0.75); ctx.close_path(); ctx.clip()
        setc(ctx, HOOD_SH)
        sx = -light
        ctx.move_to(x + sx * R * 0.3, y + R * 0.7); ctx.curve_to(x + sx * R * 0.9, y + R * 1.5, x + sx * R * 0.9, y + R * 2.6, x + sx * R * 0.7, y + R * 3.4)
        ctx.line_to(x + sx * R * 1.8, y + R * 3.4); ctx.line_to(x + sx * R * 1.8, y + R * 0.6); ctx.close_path(); ctx.fill()
        # pocket
        rr(ctx, x - R * 0.7, y + R * 2.35, R * 1.4, R * 0.6, R * 0.2); fs(ctx, None, lw * 0.8, hx("#2a0c14"))
        ctx.restore()
        # hood collar + drawstrings
        ctx.move_to(x - R * 0.75, y + R * 0.72); ctx.curve_to(x - R * 0.4, y + R * 1.12, x + R * 0.4, y + R * 1.12, x + R * 0.75, y + R * 0.72)
        fs(ctx, None, lw * 0.9)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for s in (-1, 1):
            ctx.move_to(x + s * R * 0.28, y + R * 1.0); ctx.line_to(x + s * R * 0.32, y + R * 1.55)
            setc(ctx, INK); ctx.set_line_width(lw * 1.9); ctx.stroke_preserve(); setc(ctx, hx("#e9e3dc")); ctx.set_line_width(lw * 0.9); ctx.stroke()
    # head
    ell(ctx, x, y, R, R * 0.97); setc(ctx, SKIN); ctx.fill_preserve()
    ctx.save(); ctx.clip()
    setc(ctx, SKIN_SH); ctx.paint()
    setc(ctx, SKIN); ell(ctx, x + light * R * 0.22 - fx * R * 0.05, y - R * 0.12, R * 0.98, R * 0.97); ctx.fill()
    ctx.restore()
    ell(ctx, x, y, R, R * 0.97); fs(ctx, None, lw)
    # beanie
    bx = x - fx * R * 0.04
    ctx.move_to(bx - R * 1.04, y - R * 0.22)
    ctx.curve_to(bx - R * 1.1, y - R * 1.25, bx + R * 1.1, y - R * 1.25, bx + R * 1.04, y - R * 0.22)
    ctx.close_path(); fs(ctx, BEANIE, lw)
    ctx.save()
    ctx.move_to(bx - R * 1.04, y - R * 0.22); ctx.curve_to(bx - R * 1.1, y - R * 1.25, bx + R * 1.1, y - R * 1.25, bx + R * 1.04, y - R * 0.22); ctx.close_path(); ctx.clip()
    setc(ctx, BEANIE_SH); ell(ctx, bx - light * R * 0.75, y - R * 0.55, R * 0.6, R * 0.9); ctx.fill()
    setc(ctx, hx("#55565e", 0.8)); ctx.set_line_width(lw * 0.5)
    for i in range(-4, 5):
        ctx.move_to(bx + i * R * 0.2, y - R * 0.95); ctx.curve_to(bx + i * R * 0.23, y - R * 0.7, bx + i * R * 0.24, y - R * 0.5, bx + i * R * 0.24, y - R * 0.3); ctx.stroke()
    ctx.restore()
    # cuff band
    ctx.move_to(bx - R * 1.07, y - R * 0.48); ctx.curve_to(bx - R * 0.5, y - R * 0.66, bx + R * 0.5, y - R * 0.66, bx + R * 1.07, y - R * 0.48)
    ctx.line_to(bx + R * 1.05, y - R * 0.17); ctx.curve_to(bx + R * 0.5, y - R * 0.33, bx - R * 0.5, y - R * 0.33, bx - R * 1.05, y - R * 0.17); ctx.close_path()
    fs(ctx, hx("#7a7b83"), lw)
    setc(ctx, hx("#5d5e66")); ctx.set_line_width(lw * 0.45)
    for i in range(-9, 10):
        xx = bx + i * R * 0.105
        ctx.move_to(xx, y - R * 0.58 + abs(i) * R * 0.006); ctx.line_to(xx, y - R * 0.26 + abs(i) * R * 0.005); ctx.stroke()
    # face features
    sp = R * 0.33 * (1 - 0.28 * abs(fx)); cx = x + fx * R * 0.38
    ey = y + R * 0.1
    ew, eh = R * 0.085 * (1 + 0.35 * sur), R * 0.135 * (1 + 0.55 * sur)
    for s in (-1, 1):
        ex = cx + s * sp
        h = eh * (1 - blink * 0.92)
        setc(ctx, INK); ell(ctx, ex + lx * R * 0.05, ey + ly * R * 0.05, ew, max(h, R * 0.012)); ctx.fill()
        if blink < 0.5:
            setc(ctx, hx("#ffffff", 0.9)); ell(ctx, ex + lx * R * 0.05 - ew * 0.35, ey + ly * R * 0.05 - h * 0.4, ew * 0.28, ew * 0.28); ctx.fill()
        # brows: inner end raised by worry, whole brow lifted by surprise
        by = y - R * 0.13 - sur * R * 0.12
        inner = (cx + s * sp * 0.35, by - worry * R * 0.13)
        outer = (cx + s * sp * 1.45, by + worry * R * 0.05)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); setc(ctx, INK); ctx.set_line_width(R * 0.085)
        ctx.move_to(*inner); ctx.curve_to(inner[0] + s * sp * 0.4, inner[1] - R * 0.04, outer[0] - s * sp * 0.3, outer[1] - R * 0.03, *outer); ctx.stroke()
    m = p.get("mouth", "line"); my = y + R * 0.47
    setc(ctx, INK)
    if m == "o":
        ell(ctx, cx, my, R * 0.06, R * 0.08 * (1 + sur * 0.4)); ctx.fill()
    elif m == "frown":
        ctx.set_line_width(R * 0.04); ctx.arc(cx, my + R * 0.06, R * 0.07, math.pi * 1.15, math.pi * 1.85); ctx.stroke()
    else:
        ctx.set_line_width(R * 0.04); ctx.move_to(cx - R * 0.06, my); ctx.line_to(cx + R * 0.06, my + R * 0.005); ctx.stroke()

def blink_at(t, times, dur=0.16):
    for b in times:
        d = t - b
        if 0 <= d < dur: return math.sin(d / dur * math.pi)
    return 0.0

def mini_face(ctx, x, y, r):
    """Contact photo: tiny YOU portrait in a circle."""
    ctx.save(); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.clip()
    setc(ctx, hx("#3b3550")); ctx.paint()
    radial(ctx, x - r * 0.4, y - r * 0.5, r * 1.6, PINK, 0.35)
    draw_you(ctx, x, y + r * 0.1, r * 0.52, dict(worry=0.0, mouth="line", light=1), 0)
    ctx.restore()
    ctx.arc(x, y, r, 0, 2 * math.pi); fs(ctx, None, max(3, r * 0.05), hx("#f4f1ff", 0.9))

# ---------------------------------------------------------------- phone UI
def font(ctx, size, bold=True, italic=False, family="Montserrat"):
    ctx.select_font_face(family, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def text_c(ctx, s, x, y, size, c=(1, 1, 1, 1), bold=True, family="Montserrat", italic=False):
    font(ctx, size, bold, italic, family); e = ctx.text_extents(s)
    ctx.move_to(x - e.x_advance / 2, y); setc(ctx, c); ctx.show_text(s)

def phone_body(ctx, x, y, w, h, glow=1.0):
    rr(ctx, x - 10, y - 10, w + 20, h + 20, 70); fs(ctx, hx("#1c1a22"), LW)
    rr(ctx, x, y, w, h, 60); setc(ctx, hx("#0b0b12")); ctx.fill()

def call_screen(ctx, x, y, w, h, t, clock="3:07", label="mobile", glow=1.0):
    ctx.save(); rr(ctx, x, y, w, h, 60); ctx.clip()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, 0.16 * glow + .05, 0.30 * glow + .05, 0.55 * glow + .08, 1)
    g.add_color_stop_rgba(1, 0.06, 0.08, 0.20 * glow + 0.05, 1)
    ctx.set_source(g); ctx.paint()
    radial(ctx, x + w / 2, y + h * 0.33, w * 0.8, BLUE, 0.35 * glow)
    cx = x + w / 2
    text_c(ctx, clock, cx, y + h * 0.13, w * 0.2, (1, 1, 1, 0.95))
    text_c(ctx, "TUESDAY, OCT 13", cx, y + h * 0.17, w * 0.036, (1, 1, 1, 0.6), family="Inter")
    mini_face(ctx, cx, y + h * 0.32, w * 0.17)
    text_c(ctx, "ME", cx, y + h * 0.47, w * 0.135, (1, 1, 1, 1))
    text_c(ctx, label, cx, y + h * 0.51, w * 0.045, (1, 1, 1, 0.7), bold=False, family="Inter")
    for s, c, lab in ((-1, hx("#e5484d"), "Decline"), (1, hx("#30c46c"), "Accept")):
        bx = cx + s * w * 0.27; by = y + h * 0.86
        ctx.arc(bx, by, w * 0.1, 0, 2 * math.pi); setc(ctx, c); ctx.fill()
        ctx.save(); ctx.translate(bx, by); ctx.rotate(2.3 if s < 0 else 0)  # handset glyph
        setc(ctx, (1, 1, 1, 1)); ctx.set_line_width(w * 0.022); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(0, w * 0.06, w * 0.06, math.pi * 1.2, math.pi * 1.8); ctx.stroke(); ctx.restore()
    ctx.restore()

def contacts_screen(ctx, x, y, w, h, t, press=0.0):
    ctx.save(); rr(ctx, x, y, w, h, 60); ctx.clip()
    setc(ctx, hx("#0f1424")); ctx.paint()
    radial(ctx, x + w / 2, y + h * 0.3, w, BLUE, 0.22)
    text_c(ctx, "3:06", x + w * 0.16, y + h * 0.05, w * 0.05, (1, 1, 1, .9), family="Inter")
    font(ctx, w * 0.1); setc(ctx, (1, 1, 1, 1)); ctx.move_to(x + w * 0.08, y + h * 0.14); ctx.show_text("Contacts")
    names = ["Landlord", "Mom", "ME", "Night Pharmacy", "Work"]
    for i, n in enumerate(names):
        ry = y + h * (0.22 + i * 0.12)
        if n == "ME":
            rr(ctx, x + w * 0.04, ry, w * 0.92, h * 0.1, 26)
            setc(ctx, (0.35 + 0.4 * press, 0.55 + 0.3 * press, 1, 0.35 + 0.4 * press)); ctx.fill()
            mini_face(ctx, x + w * 0.16, ry + h * 0.05, h * 0.035)
        else:
            ctx.arc(x + w * 0.16, ry + h * 0.05, h * 0.035, 0, 2 * math.pi); setc(ctx, hx("#3a4060")); ctx.fill()
            text_c(ctx, n[0], x + w * 0.16, ry + h * 0.064, h * 0.035, (1, 1, 1, .8))
        font(ctx, w * 0.065, bold=(n == "ME")); setc(ctx, (1, 1, 1, 1 if n == "ME" else 0.75))
        ctx.move_to(x + w * 0.27, ry + h * 0.063); ctx.show_text(n)
        setc(ctx, (1, 1, 1, 0.08)); ctx.rectangle(x + w * 0.27, ry + h * 0.11, w * 0.7, 2); ctx.fill()
    ctx.restore()

def messages_screen(ctx, x, y, w, h, t, mode="text"):
    ctx.save(); rr(ctx, x, y, w, h, 60); ctx.clip()
    setc(ctx, hx("#0d1120")); ctx.paint()
    radial(ctx, x + w / 2, y + h * 0.35, w, BLUE, 0.2)
    setc(ctx, hx("#161c33")); ctx.rectangle(x, y, w, h * 0.17); ctx.fill()
    mini_face(ctx, x + w / 2, y + h * 0.075, w * 0.07)
    text_c(ctx, "ME", x + w / 2, y + h * 0.145, w * 0.06, (1, 1, 1, 1))
    if mode == "ended":
        text_c(ctx, "Call ended", x + w / 2, y + h * 0.36, w * 0.09, (1, 0.45, 0.45, 1))
        text_c(ctx, "00:09", x + w / 2, y + h * 0.42, w * 0.06, (1, 1, 1, 0.6), bold=False, family="Inter")
    else:
        text_c(ctx, "Today 3:07 AM", x + w / 2, y + h * 0.215, w * 0.035, (1, 1, 1, .45), bold=False, family="Inter")
        tt = t - T["text"]
        appear = WT("text", "One")   # bubble pops on "One new text"
        if t < appear:
            if tt > 0.25:
                bx, by = x + w * 0.07, y + h * 0.25
                rr(ctx, bx, by, w * 0.27, h * 0.065, 40); setc(ctx, hx("#2c3352")); ctx.fill()
                for i in range(3):
                    a = 0.35 + 0.65 * max(0, math.sin(t * 7 - i * 0.9))
                    ctx.arc(bx + w * (0.07 + i * 0.065), by + h * 0.0325, w * 0.022, 0, 2 * math.pi); setc(ctx, (1, 1, 1, a)); ctx.fill()
        else:
            k = eback((t - appear) / 0.3)
            bx, by = x + w * 0.07, y + h * 0.25
            ctx.save(); ctx.translate(bx, by + h * 0.12); ctx.scale(k, k); ctx.translate(-bx, -(by + h * 0.12))
            rr(ctx, bx, by, w * 0.8, h * 0.155, 46); setc(ctx, hx("#2c3352")); ctx.fill()
            font(ctx, w * 0.072)
            for i, line in enumerate(["Good. Now you", "know what to say."]):
                ctx.move_to(bx + w * 0.06, by + h * (0.065 + i * 0.058)); setc(ctx, (1, 1, 1, 1)); ctx.show_text(line)
            ctx.restore()
            text_c(ctx, "Delivered", x + w * 0.2, y + h * 0.435, w * 0.032, (1, 1, 1, .4), bold=False, family="Inter")
        # input bar
        rr(ctx, x + w * 0.06, y + h * 0.9, w * 0.88, h * 0.055, 40); setc(ctx, hx("#1c2240")); ctx.fill()
    ctx.restore()

# ---------------------------------------------------------------- shots
def shot_phone_nightstand(ctx, t, zoom, screen="call", clock="3:07", press=0.0, hand=None, vib=True):
    """Shot 1 / 11. High angle on the phone lying on the nightstand, rainy neon window behind."""
    cam = Cam(ctx, zoom, 540, 1000)
    with cam.layer(0.55):   # background: wall + window (blurred feel)
        wallpaper(ctx, -400, -500, 1900, 1100, seed=4)
        night_window(ctx, 60, -330, 960, 700, t, blinds=True, open_frac=0.62)
        radial(ctx, 540, 0, 900, PINK, 0.18, op=cairo.OPERATOR_SCREEN)
    with cam.layer(1.0):   # mid: nightstand top
        poly(ctx, [(-500, 420), (1580, 420), (2000, 2600), (-900, 2600)]); fs(ctx, hx("#6b4732"), LW)
        setc(ctx, hx("#7a5239")); ctx.rectangle(-500, 420, 2100, 18); ctx.fill()
        ctx.save(); poly(ctx, [(-500, 438), (1580, 438), (2000, 2600), (-900, 2600)]); ctx.clip()
        ctx.set_line_width(3)
        for i in range(26):   # wood grain
            yy = 470 + i * 75 + 12 * math.sin(i * 1.3)
            setc(ctx, hx("#5a3a28", 0.55)); ctx.move_to(-900, yy)
            ctx.curve_to(0, yy + 25 * math.sin(i), 700, yy - 20 * math.cos(i * 0.7), 2000, yy + 8); ctx.stroke()
        # reflections of the window neon on the varnish
        radial(ctx, 700, 600, 500, PINK, 0.22, op=cairo.OPERATOR_SCREEN)
        ctx.restore()
        # lamp base at upper right, clutter
        ell(ctx, 960, 560, 150, 52); fs(ctx, hx("#3b3036"))
        ell(ctx, 960, 548, 30, 14); fs(ctx, hx("#8a7a5e"))
        ell(ctx, 140, 620, 75, 30); fs(ctx, hx("#d9d2c4")); ell(ctx, 140, 612, 55, 20); fs(ctx, hx("#3a2a22"), 4)  # mug
        # phone
        ph_w, ph_h = 560, 1090
        vx = vy = 0.0
        if vib:
            on = (t % 2.0) < 1.15 and t < T["scene"] - 0.3
            if on: vx, vy = 3.2 * math.sin(t * 2 * math.pi * 31), 2.4 * math.cos(t * 2 * math.pi * 27)
        ctx.save(); ctx.translate(540 + vx, 1060 + vy); ctx.rotate(-0.045); ctx.translate(-ph_w / 2, -ph_h / 2)
        setc(ctx, (0, 0, 0, 0.45)); rr(ctx, 26, 34, ph_w + 20, ph_h + 20, 70); ctx.fill()  # drop shadow
        phone_body(ctx, 0, 0, ph_w, ph_h)
        glow = 0.85 + 0.15 * math.sin(t * 2 * math.pi * 0.5 * 8 / 8)
        if screen == "call": call_screen(ctx, 14, 14, ph_w - 28, ph_h - 28, t, clock=clock, glow=glow)
        else: contacts_screen(ctx, 14, 14, ph_w - 28, ph_h - 28, t, press)
        ctx.restore()
    # lighting: warm lamp from top right, cold phone glow
    fl = lamp_flicker(t)
    multiply_light(ctx, [(980 + 0, 300, 1400 * fl, (1.0, 0.86 * fl, 0.62 * fl, 1), 0.15),
                         (540, 1060, 900, (0.7, 0.85, 1.0, 1), 0.45)], hx("#3a2f4f"))
    radial(ctx, 540, 1060, 760, BLUE, 0.22 + 0.06 * math.sin(t * 3), op=cairo.OPERATOR_SCREEN)
    if hand is not None:  # thumb coming in from bottom right (foreground layer)
        hxp, hyp = hand
        with Cam(ctx, zoom, 540, 1000).layer(1.15):
            ctx.save()
            ctx.move_to(hxp + 60, hyp + 60); ctx.line_to(hxp + 420, hyp + 380); ctx.line_to(hxp + 260, hyp + 620); ctx.line_to(hxp - 80, hyp + 260); ctx.close_path()
            fs(ctx, HOOD)
            mitten(ctx, hxp + 20, hyp + 80, 2.6, rot=-0.75, thumb=0)
            # thumb reaching up-left
            ctx.move_to(hxp - 40, hyp + 40); ctx.curve_to(hxp - 70, hyp - 10, hxp - 60, hyp - 70, hxp - 20, hyp - 70)
            ctx.curve_to(hxp + 20, hyp - 70, hxp + 30, hyp - 20, hxp + 30, hyp + 20); fs(ctx, SKIN)
            ctx.restore()
            radial(ctx, hxp - 30, hyp - 60, 260, BLUE, 0.25, op=cairo.OPERATOR_SCREEN)

def bedroom_wide(ctx, t, lt):
    """Shot 2: YOU sitting up in bed, lamp on, rain on the blinds."""
    z = 1.0 + 0.05 * ease(lt / 4.6)
    cam = Cam(ctx, z, 560, 1050, px=-20 * lt)
    with cam.layer(0.35):
        wallpaper(ctx, -300, -200, 1700, 1600, seed=2)
        night_window(ctx, 90, 330, 470, 600, t, open_frac=0.5)
        ctx.rectangle(-300, 1330, 1700, 900); setc(ctx, hx("#3e3333")); ctx.fill()
        carpet(ctx, [(-300, 1330), (1400, 1330), (1400, 2300), (-300, 2300)])
        ctx.rectangle(-300, 1310, 1700, 26); fs(ctx, hx("#2d2630"), 0)
    with cam.layer(0.7):
        # bed
        rr(ctx, 120, 840, 760, 520, 30); fs(ctx, hx("#4a3328"))              # headboard
        rr(ctx, 160, 880, 680, 60, 20); fs(ctx, hx("#5b3f31"), 5)
        rr(ctx, 80, 1180, 860, 340, 30); fs(ctx, hx("#6d7186"))              # mattress
        rr(ctx, 210, 1040, 300, 140, 60); fs(ctx, hx("#c9c7cf"))             # pillow
        draw_you(ctx, 470, 1010, 92, dict(worry=0.55 + 0.2 * ease(lt / 4), surprise=0.15, blink=blink_at(lt, [1.2, 3.6]),
                                          look=(1.5, 1), face=0.35, mouth="line", light=1), t)
        # blanket over legs
        ctx.move_to(60, 1250); ctx.curve_to(300, 1215, 700, 1235, 960, 1230)
        ctx.line_to(980, 1560); ctx.line_to(40, 1560); ctx.close_path(); fs(ctx, hx("#34465e"))
        setc(ctx, hx("#2a3850")); ctx.set_line_width(4)
        for i in range(5):
            ctx.move_to(150 + i * 170, 1260); ctx.curve_to(170 + i * 170, 1380, 130 + i * 170, 1470, 160 + i * 170, 1560); ctx.stroke()
        mitten(ctx, 600, 1245, 0.95, rot=0.3)
        mitten(ctx, 380, 1250, 0.95, rot=-0.3)
        # nightstand + lamp + phone (glowing)
        nightstand(ctx, 860, 1130, 230, 380)
        lamp(ctx, 1010, 1130, 0.95, lamp_flicker(t))
        ring = (t % 2.0) < 1.15
        rr(ctx, 890, 1112, 70, 22, 6); fs(ctx, hx("#7fd0ff") if ring else hx("#2a3a55"), 4)
    fl = lamp_flicker(t)
    multiply_light(ctx, [(1010, 960, 900 * fl, (1.0, 0.85 * fl, 0.6 * fl, 1), 0.1), (330, 640, 520, (1, .6, .9, 1), 0.05)], hx("#2c2442"))
    radial(ctx, 1010, 950, 380 * fl, WARM, 0.32 * fl, op=cairo.OPERATOR_SCREEN)
    if (t % 2.0) < 1.15: radial(ctx, 925, 1110, 220, BLUE, 0.45, op=cairo.OPERATOR_SCREEN)
    blind_stripes(ctx, 560, 380, 0.22, 9, 46, 20, 900, 0.16, PINK, t)

def face_closeup(ctx, t, lt, dim=0.0):
    """Shot 3: worried face lit blue by the phone."""
    z = 1.0 + 0.09 * ease(lt / 7.5)
    cam = Cam(ctx, z, 540, 900)
    with cam.layer(0.4):
        wallpaper(ctx, -200, -200, 1500, 2400, seed=6)
        radial(ctx, 900, 600, 420, WARM, 0.35)
        blind_stripes(ctx, -100, 200, 0.18, 10, 70, 30, 1500, 0.18, PINK, t)
    with cam.layer(1.0):
        look = (-1.6, 1.8) if lt < 3.6 else (-0.3, 0.6)
        draw_you(ctx, 540, 900, 330, dict(worry=0.75 + 0.2 * ease((lt - 2) / 3), surprise=0.1 + 0.15 * ease((lt - 3) / 2),
                                          blink=blink_at(lt, [0.9, 3.1, 5.0]), look=look, face=-0.08, mouth="o" if lt > 3.4 else "line", light=-1), t)
    fl = lamp_flicker(t)
    multiply_light(ctx, [(980, 300, 1100 * fl, (0.95, 0.8 * fl, 0.6, 1), 0.05), (250, 1700, 1500, (0.7, 0.85, 1, 1), 0.3)], hx("#3d3658"))
    pulse = 0.4 + 0.12 * math.sin(t * 2 * math.pi / 2.0)
    radial(ctx, 260, 1720, 1200, BLUE, pulse, op=cairo.OPERATOR_SCREEN)

def choice_overlay(ctx, t):
    lt = t - CHOICE_ON
    out = clamp((t - (T["answer"] - 0.12)) / 0.12)
    a = 0.62 * eout(lt / 0.25) * (1 - out)
    setc(ctx, (0.03, 0.02, 0.07, a)); ctx.paint()
    if out >= 1: return
    ctx.save()
    ctx.translate(0, 900 * eout(out / 1.0) ** 2)
    # title
    k = eback(lt / 0.35)
    ctx.save(); ctx.translate(500, 560); ctx.scale(k, k)
    cap_text(ctx, "WHAT DO YOU DO?", 0, 0, 74, (1, 1, 1, 1))
    ctx.restore()
    # countdown ring
    rem = clamp(1 - (t - CHOICE_ON) / (TAP - CHOICE_ON))
    cx, cy, r = 500, 790, 105
    ctx.arc(cx, cy, r, 0, 2 * math.pi); setc(ctx, (0, 0, 0, 0.55)); ctx.fill_preserve(); setc(ctx, (1, 1, 1, 0.2)); ctx.set_line_width(18); ctx.stroke()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); setc(ctx, hx("#ffd84d")); ctx.set_line_width(18)
    if rem > 0.001: ctx.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * rem); ctx.stroke()
    secs = max(1, math.ceil(rem * 3)) if rem > 0 else 0
    cap_text(ctx, str(secs), cx, cy + 34, 96, (1, 1, 1, 1))
    for i, (lab, col, y0) in enumerate((("ANSWER", hx("#2fbf68"), 1030), ("IGNORE", hx("#d8434b"), 1250))):
        sl = eback((lt - 0.08 - i * 0.12) / 0.4)
        yy = y0 + (1 - sl) * 700
        s = 1.0
        if i == 0 and t > TAP:
            d = t - TAP; s = 1 - 0.08 * math.sin(clamp(d / 0.18) * math.pi) + 0.05 * clamp((d - 0.18) / 0.1)
        ctx.save(); ctx.translate(500, yy + 70); ctx.scale(s, s); ctx.translate(-500, -(yy + 70))
        setc(ctx, (0, 0, 0, 0.45)); rr(ctx, 190, yy + 12, 640, 150, 75); ctx.fill()
        rr(ctx, 180, yy, 640, 150, 75)
        lit = (i == 0 and t > TAP)
        fs(ctx, tuple(min(1, c * (1.35 if lit else 1)) for c in col[:3]) + (1,), 9)
        setc(ctx, (1, 1, 1, 0.18)); rr(ctx, 200, yy + 12, 600, 55, 40); ctx.fill()
        cap_text(ctx, lab, 500, yy + 103, 78, (1, 1, 1, 1))
        ctx.restore()
        if i == 0 and t > TAP:  # tap ripple
            d = t - TAP
            ctx.arc(560, yy + 75, 40 + 400 * eout(d / 0.45), 0, 2 * math.pi)
            setc(ctx, (1, 1, 1, 0.6 * (1 - clamp(d / 0.45)))); ctx.set_line_width(10); ctx.stroke()
            # fingertip (mitten) tapping
            mitten(ctx, 600 + 30 * (1 - eout(d / 0.15)), yy + 150 + 60 * (1 - eout(d / 0.15)), 1.6, rot=-0.4)
    ctx.restore()

def ots_phone(ctx, t, lt):
    """Shot 5: tight over-the-shoulder 3/4 view, phone at his ear, eyes widening."""
    z = 1.0 + 0.12 * ease(lt / 9.7)
    cam = Cam(ctx, z, 560, 880)
    with cam.layer(0.35):
        wallpaper(ctx, -300, -300, 1700, 2500, seed=8)
        night_window(ctx, -120, 260, 420, 760, t, open_frac=0.55)
        radial(ctx, 950, 1250, 500, WARM, 0.3)
    voice_on = any(s["start"] <= t <= s["end"] for s in SEG if s["kind"] == "p")
    sur = 0.05 + 0.75 * ease((t - WT("voice", "voice")) / 0.6) + 0.25 * ease((t - T["phone"]) / 2.5)
    with cam.layer(1.0):
        draw_you(ctx, 520, 880, 300, dict(worry=0.55 + 0.4 * ease((t - T["phone"]) / 1.5), surprise=sur,
                                          blink=blink_at(lt, [1.0, 2.7]) if lt < 3.2 else 0, look=(-1.2, 0.2), face=-0.55,
                                          mouth="o" if t > WT("voice", "voice") else "line", light=1), t)
        # phone pressed to the side of the head, held by mitten
        ctx.save(); ctx.translate(805, 820); ctx.rotate(0.18)
        rr(ctx, -55, -170, 110, 300, 26); fs(ctx, hx("#1c1a22"))
        rr(ctx, -45, -160, 18, 280, 9); setc(ctx, (0.45, 0.7, 1.0, 0.9 if voice_on else 0.55)); ctx.fill()
        ctx.restore()
        mitten(ctx, 830, 930, 2.3, rot=-0.15)
    with cam.layer(1.5):   # out-of-focus foreground shoulder/beanie edge for an OTS feel
        ell(ctx, -60, 1700, 420, 520); setc(ctx, hx("#2a0d16")); ctx.fill()
        ell(ctx, 1180, 300, 160, 420); setc(ctx, hx("#16121c", 0.92)); ctx.fill()
    fl = lamp_flicker(t)
    multiply_light(ctx, [(950, 1300, 1000 * fl, (1, 0.85 * fl, 0.62 * fl, 1), 0.1), (860, 800, 520, (0.65, 0.85, 1, 1), 0.2)], hx("#2a2242"))
    radial(ctx, 830, 800, 420, BLUE, (0.5 if voice_on else 0.3) + 0.08 * math.sin(t * 20), op=cairo.OPERATOR_SCREEN)
    blind_stripes(ctx, -100, 250, 0.2, 8, 80, 34, 1500, 0.15, PINK, t)

def phone_in_hand(ctx, t, lt, mode):
    """Shots: call-ended insert and the text-message screen."""
    z = 1.0 + 0.06 * ease(lt / 5.5)
    vx = vy = 0
    if mode == "text" and 0 <= t - BUZZ < 0.7 and ((t - BUZZ) % 0.35) < 0.22:
        vx, vy = 4 * math.sin(t * 190), 3 * math.cos(t * 170)
    cam = Cam(ctx, z, 540, 1000)
    with cam.layer(0.4):
        setc(ctx, hx("#1b1626")); ctx.paint()
        wallpaper(ctx, -300, -300, 1700, 2600, seed=11)
        radial(ctx, 200, 300, 600, PINK, 0.35)
        radial(ctx, 950, 1500, 600, WARM, 0.25)
    with cam.layer(1.0):
        ctx.save(); ctx.translate(540 + vx, 1000 + vy); ctx.rotate(0.03)
        pw, ph = 640, 1260
        ctx.translate(-pw / 2, -ph / 2)
        phone_body(ctx, 0, 0, pw, ph)
        messages_screen(ctx, 14, 14, pw - 28, ph - 28, t, mode)
        ctx.restore()
        # hoodie sleeve + mitten hand holding the phone
        ctx.move_to(700, 2000); ctx.line_to(980, 1500); ctx.line_to(1250, 1620); ctx.line_to(1100, 2100); ctx.close_path(); fs(ctx, HOOD)
        mitten(ctx, 860, 1560, 3.0, rot=-0.5, thumb=0)
        ctx.move_to(-200, 1700); ctx.line_to(120, 1430); ctx.line_to(330, 1640); ctx.line_to(0, 2100); ctx.close_path(); fs(ctx, HOOD)
        mitten(ctx, 230, 1500, 2.2, rot=0.7, thumb=0)
    multiply_light(ctx, [(540, 1000, 1000, (0.85, 0.92, 1, 1), 0.3)], hx("#2d2645"))
    radial(ctx, 540, 900, 900, BLUE, 0.25 + 0.05 * math.sin(t * 2.5), op=cairo.OPERATOR_SCREEN)
    blind_stripes(ctx, -200, 100, 0.25, 9, 90, 30, 1700, 0.10, PINK, t)

def door_wide(ctx, t, lt, z0=1.0, z1=1.08, dur=4.0, feet_shift=0.0):
    """Shot 6: hallway door from inside, light under it, shadows of two feet."""
    z = lerp(z0, z1, ease(lt / dur))
    sk = shake(t, 10)
    cam = Cam(ctx, z, 540, 1050, shk=sk)
    with cam.layer(0.6):
        wallpaper(ctx, -400, -400, 1900, 1900, base="#3f3a48", stripe="#37323f", seed=12)
        ctx.rectangle(-400, 1480, 1900, 900); setc(ctx, hx("#3a2e2c")); ctx.fill()
        carpet(ctx, [(-400, 1480), (1500, 1480), (1500, 2400), (-400, 2400)], base="#3f3130")
        ctx.rectangle(-400, 1450, 1900, 34); fs(ctx, hx("#2a2228"), 4)  # baseboard
    with cam.layer(1.0):
        rr(ctx, 230, 330, 620, 1160, 6); fs(ctx, hx("#5a4636"), LW * 1.2)   # frame
        ctx.rectangle(270, 370, 540, 1100); fs(ctx, hx("#6b5241"))           # door
        for (yy, hh) in ((430, 420), (900, 500)):
            rr(ctx, 320, yy, 440, hh, 8); fs(ctx, hx("#634b3b"), 5)
            setc(ctx, hx("#4c392d", 0.6)); ctx.rectangle(330, yy + 10, 12, hh - 20); ctx.fill()
        ell(ctx, 740, 950, 26, 26); fs(ctx, hx("#b8955a"), 5)                # knob
        ell(ctx, 540, 600, 12, 12); fs(ctx, hx("#1a1418"), 4)                # peephole
        # chain lock
        setc(ctx, hx("#a88b55")); ctx.set_line_width(5)
        ctx.move_to(770, 760); ctx.curve_to(720, 820, 680, 820, 640, 780); ctx.stroke()
        # light line under door with feet shadows
        fl = 0.85 + 0.15 * math.sin(t * 17) * math.sin(t * 5.3)
        ctx.rectangle(270, 1468, 540, 14); setc(ctx, (1.0, 0.92, 0.7, fl)); ctx.fill()
        for fxp in (430 + feet_shift, 590 + feet_shift * 0.6):
            ctx.rectangle(fxp, 1466, 80, 18); setc(ctx, hx("#0d0a0e")); ctx.fill()
    with cam.layer(1.0):
        g = cairo.LinearGradient(0, 1482, 0, 1800)
        g.add_color_stop_rgba(0, 1, 0.9, 0.65, 0.45 * fl); g.add_color_stop_rgba(1, 1, 0.9, 0.65, 0)
        ctx.set_source(g); poly(ctx, [(270, 1482), (810, 1482), (980, 1800), (100, 1800)]); ctx.fill()
        for fxp in (430 + feet_shift, 590 + feet_shift * 0.6):  # feet shadows stretching into the room
            g2 = cairo.LinearGradient(0, 1482, 0, 1760)
            g2.add_color_stop_rgba(0, 0.03, 0.02, 0.04, 0.9); g2.add_color_stop_rgba(1, 0.03, 0.02, 0.04, 0)
            ctx.set_source(g2); poly(ctx, [(fxp, 1482), (fxp + 80, 1482), (fxp + 80 + (fxp - 540) * 0.5 + 40, 1760), (fxp + (fxp - 540) * 0.5 - 20, 1760)]); ctx.fill()
    multiply_light(ctx, [(540, 1560, 760, (1, 0.9, 0.7, 1), 0.05), (1100, 200, 900, (1, .55, .85, 1), 0.0)], hx("#1e1a30"))
    blind_stripes(ctx, -300, 150, 0.32, 7, 110, 40, 1800, 0.13, PINK, t)
    radial(ctx, 540, 1480, 300, WARM, 0.25 * fl, op=cairo.OPERATOR_SCREEN)

def door_ecu(ctx, t, lt):
    """Shot 7: extreme close-up of the door shaking on every knock (+camera shake)."""
    sk = shake(t, 38)
    jolt = 0.0
    for k in KNOCKS:
        d = t - k
        if 0 <= d < 0.3: jolt += math.exp(-d * 18) * 10
    z = 1.0 + 0.05 * ease(lt / 3.0)
    cam = Cam(ctx, z, 540, 960, shk=sk)
    with cam.layer(1.0):
        ctx.save(); ctx.translate(0, jolt * 0.6); ctx.rotate(jolt * 0.0015)
        setc(ctx, hx("#6b5241")); ctx.rectangle(-200, -200, 1500, 2400); ctx.fill()
        ctx.set_line_width(4)
        for i in range(40):
            xx = -150 + i * 38 + 10 * math.sin(i * 2.7)
            setc(ctx, hx("#5b4435", 0.7)); ctx.move_to(xx, -200)
            ctx.curve_to(xx + 30 * math.sin(i), 600, xx - 25 * math.cos(i * 1.3), 1300, xx + 10, 2200); ctx.stroke()
        rr(ctx, 120, 380, 760, 1200, 14); fs(ctx, None, LW * 1.4)
        rr(ctx, 150, 410, 700, 1140, 10); fs(ctx, hx("#634b3b", 0.6), 6)
        # knots
        for (kx, ky) in ((380, 760), (690, 1260)):
            ell(ctx, kx, ky, 34, 16); fs(ctx, hx("#4a3528"), 4)
        ell(ctx, 540, 250, 30, 30); fs(ctx, hx("#1a1418"), 6)   # peephole
        radial(ctx, 540, 250, 30, WARM, 0.5 * (0.6 + 0.4 * math.sin(t * 9)))
        ctx.restore()
        # dust shaken loose from the frame top
        rng = np.random.default_rng(21)
        for k in KNOCKS:
            d = t - k
            if 0 <= d < 1.2:
                for i in range(26):
                    x = rng.uniform(80, 1000); vy = rng.uniform(250, 600)
                    setc(ctx, (0.95, 0.9, 0.8, 0.5 * (1 - d / 1.2))); ctx.arc(x + 30 * math.sin(d * 3 + i), 120 + vy * d, rng.uniform(2, 5), 0, 2 * math.pi); ctx.fill()
    fl = 1.0
    multiply_light(ctx, [(540, 2000, 1700, (1, 0.9, 0.7, 1), 0.15), (540, 250, 500, (1, .85, .7, 1), 0.0)], hx("#4a3c55"))
    g = cairo.LinearGradient(0, 1500, 0, 1920)
    g.add_color_stop_rgba(0, 1, 0.85, 0.6, 0); g.add_color_stop_rgba(1, 1, 0.85, 0.6, 0.3)
    ctx.save(); ctx.set_operator(cairo.OPERATOR_SCREEN); ctx.set_source(g); ctx.paint(); ctx.restore()
    for k in KNOCKS:   # impact flash
        d = t - k
        if 0 <= d < 0.12: setc(ctx, (1, 1, 1, 0.12 * (1 - d / 0.12))); ctx.paint()

def frozen_room(ctx, t, lt):
    """Shot 8: YOU frozen in the middle of the room, small, neon stripes across him."""
    z = 1.0 + 0.08 * ease(lt / 4.2)
    cam = Cam(ctx, z, 540, 1150)
    with cam.layer(0.8):
        wallpaper(ctx, -300, -100, 1700, 1500, seed=14)
        ctx.rectangle(-300, 1380, 1700, 1000); setc(ctx, hx("#3e3232")); ctx.fill()
        carpet(ctx, [(-300, 1380), (1400, 1380), (1400, 2400), (-300, 2400)])
        ctx.rectangle(-300, 1360, 1700, 26); fs(ctx, hx("#2a2228"), 4)
        night_window(ctx, 40, 560, 330, 520, t, open_frac=0.5)
        # hallway door at right with light under it
        rr(ctx, 760, 760, 300, 620, 4); fs(ctx, hx("#5a4636"))
        ctx.rectangle(780, 780, 260, 600); fs(ctx, hx("#614a3a"), 5)
        ctx.rectangle(780, 1370, 260, 8); setc(ctx, (1, 0.9, 0.7, 0.9 * (0.8 + 0.2 * math.sin(t * 13)))); ctx.fill()
        ell(ctx, 1010, 1080, 14, 14); fs(ctx, hx("#b8955a"), 4)
        # bed corner + nightstand + lamp far left
        rr(ctx, -200, 1240, 330, 300, 20); fs(ctx, hx("#6d7186"))
        nightstand(ctx, 130, 1210, 170, 220); lamp(ctx, 215, 1210, 0.7, lamp_flicker(t))
    with cam.layer(1.0):
        R = 58; cx, cy = 540, 1150
        # stick legs
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); setc(ctx, INK); ctx.set_line_width(7)
        for s in (-1, 1):
            ctx.move_to(cx + s * 26, cy + R * 3.1); ctx.line_to(cx + s * 30, cy + R * 4.35); ctx.stroke()
            ell(ctx, cx + s * 40, cy + R * 4.4, 20, 9); ctx.fill()
        setc(ctx, (0, 0, 0, 0.35)); ell(ctx, cx, cy + R * 4.45, 110, 18); ctx.fill()
        breathe = 0.0  # holding breath: no motion except a tiny tremble
        tr = 1.2 * math.sin(t * 40)
        draw_you(ctx, cx + tr, cy, R, dict(worry=0.95, surprise=0.45, blink=0, look=(1.6, -0.2), face=0.3, mouth="line", light=-1), t)
        mitten(ctx, cx - R * 1.45, cy + R * 2.6, 0.62, rot=0.2)
        mitten(ctx, cx + R * 1.45, cy + R * 2.6, 0.62, rot=-0.2)
    fl = lamp_flicker(t)
    multiply_light(ctx, [(215, 1050, 600 * fl, (1, 0.84 * fl, 0.6, 1), 0.1), (910, 1400, 380, (1, 0.9, 0.7, 1), 0.05), (200, 800, 600, (1, .6, .9, 1), 0.0)], hx("#221c35"))
    blind_stripes(ctx, 280, 640, 0.28, 10, 54, 26, 1300, 0.22, PINK, t)
    blind_stripes(ctx, 280, 700, 0.36, 6, 70, 18, 1200, 0.10, PURPLE, t)

def flip_clock(ctx, t, lt):
    """Shot 10: the alarm clock flips from 3:07 to 3:06."""
    z = 1.0 + 0.1 * ease(lt / 3.0)
    cam = Cam(ctx, z, 540, 1000)
    with cam.layer(0.4):
        wallpaper(ctx, -300, -300, 1700, 1700, seed=17)
        blind_stripes(ctx, -200, 150, 0.2, 8, 90, 40, 1700, 0.2, PINK, t)
        radial(ctx, 1000, 500, 600, WARM, 0.3)
    with cam.layer(1.0):
        poly(ctx, [(-300, 1250), (1400, 1250), (1700, 2400), (-600, 2400)]); fs(ctx, hx("#6b4732"))
        setc(ctx, hx("#7a5239")); ctx.rectangle(-300, 1250, 1700, 16); ctx.fill()
        # clock body
        rr(ctx, 110, 700, 860, 600, 70); fs(ctx, hx("#3b2f35"), LW * 1.2)
        rr(ctx, 150, 740, 780, 520, 50); fs(ctx, hx("#251d22"))
        ell(ctx, 220, 1320, 40, 18); fs(ctx, hx("#2b2228")); ell(ctx, 860, 1320, 40, 18); fs(ctx, hx("#2b2228"))
        # digits on flap cards: [3] : [0][7]
        digits = ["3", "0", "7"]
        cards = [(190, 270), (530, 180), (730, 180)]
        p = clamp((t - FLIP) / 0.32)
        for i, ((x0, w), d) in enumerate(zip(cards, digits)):
            y0, h = 790, 420
            if i == 2:
                old, new = "7", "6"
                draw_card(ctx, x0, y0, w, h, new if p >= 1 else old, flip=p, newd=new)
            else:
                draw_card(ctx, x0, y0, w, h, d)
        for yy in (930, 1070):
            ell(ctx, 495, yy, 14, 14); setc(ctx, hx("#e8dccb")); ctx.fill()
        text_c(ctx, "AM", 870, 1288, 34, (1, 0.6, 0.4, 0.9), family="Inter")
    fl = lamp_flicker(t)
    multiply_light(ctx, [(1050, 500, 1300 * fl, (1, 0.86 * fl, 0.62, 1), 0.1)], hx("#2a2242"))
    if 0 <= t - FLIP < 0.12: setc(ctx, (1, 1, 1, 0.1)); ctx.paint()

def draw_card(ctx, x, y, w, h, d, flip=None, newd=None):
    def half(digit, top, sy=1.0, shade=0.0):
        ctx.save()
        mid = y + h / 2
        ctx.translate(0, mid); ctx.scale(1, sy); ctx.translate(0, -mid)
        rr(ctx, x, y if top else mid, w, h / 2, 18); ctx.clip_preserve()
        setc(ctx, hx("#141016")); ctx.fill()
        font(ctx, h * 0.9, family="Inter"); e = ctx.text_extents(digit)
        ctx.move_to(x + w / 2 - e.x_advance / 2, y + h / 2 + e.height / 2 - 4); setc(ctx, hx("#f1e9dc")); ctx.show_text(digit)
        if shade: setc(ctx, (0, 0, 0, shade)); ctx.paint()
        ctx.restore()
    if flip is None or flip <= 0 or flip >= 1:
        half(d, True); half(d, False)
    else:
        old = d
        half(newd, True)                         # new top revealed behind
        half(old, False)                         # old bottom stays until covered
        if flip < 0.5: half(old, True, sy=math.cos(flip * math.pi), shade=flip)          # old top falling
        else: half(newd, False, sy=-math.cos(flip * math.pi), shade=(1 - flip) * 0.6)    # new bottom landing
    ctx.rectangle(x, y + h / 2 - 3, w, 6); setc(ctx, hx("#0a080a")); ctx.fill()
    rr(ctx, x, y, w, h, 18); fs(ctx, None, 5)

def final_thumb(ctx, t):
    """Shot 11: thumb presses ME, hand withdraws, camera pushes in to exactly the shot-1 framing."""
    t0, t1 = T["thumb"], D
    u = clamp((t - t0) / (t1 - t0))
    # cubic Hermite from 0.80 to 1.0, ending with the same push-in speed shot 1 starts with
    v1 = 0.06 / 6.0 * (t1 - t0)
    z = (2 * u ** 3 - 3 * u ** 2 + 1) * 0.80 + (-2 * u ** 3 + 3 * u ** 2) * 1.0 + (u ** 3 - u ** 2) * v1 + (u ** 3 - 2 * u ** 2 + u) * 0.05
    press = clamp((t - THUMB_TAP) / 0.12)
    screen = "contacts" if t < THUMB_TAP + 0.12 else "call"
    clock = "3:07" if t >= REVEAL else "3:06"
    # thumb path: in -> press on "ME" row -> withdraw out of frame
    tx, ty = 600, 980
    if t < THUMB_TAP:
        k = eout((t - t0) / (THUMB_TAP - t0)); hand = (lerp(900, tx, k), lerp(1700, ty, k))
    else:
        k = ease((t - THUMB_TAP - 0.15) / 0.9); hand = (lerp(tx, 1000, k), lerp(ty, 2300, k))
    if hand[1] > 2250: hand = None
    shot_phone_nightstand(ctx, t, z, screen=screen, clock=clock, press=press, hand=hand, vib=False)

# ---------------------------------------------------------------- captions
def cap_text(ctx, s, x, y, size, color, italic=False, stroke=16):
    font(ctx, size, italic=italic)
    e = ctx.text_extents(s)
    ctx.move_to(x - e.x_advance / 2, y); ctx.text_path(s)
    path = ctx.copy_path(); ctx.new_path()
    for i, (o, a) in enumerate(((10, 0.10), (7, 0.16), (4, 0.24))):  # soft shadow
        ctx.save(); ctx.translate(0, 7); ctx.append_path(path)
        ctx.set_source_rgba(0, 0, 0, a); ctx.set_line_width(stroke + o * 2); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke(); ctx.restore()
    ctx.append_path(path); setc(ctx, INK); ctx.set_line_width(stroke); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    ctx.append_path(path); setc(ctx, color); ctx.fill()

def build_chunks():
    chunks = []
    for s in SEG:
        ws = s["words"]; cur = []
        for i, w in enumerate(ws):
            cur.append(w)
            txt = " ".join(x["w"] for x in cur)
            brk = len(cur) >= 3 or w["w"][-1] in ".,?!…\"" or (i + 1 < len(ws) and len(txt + " " + ws[i + 1]["w"]) > 15)
            if brk or i == len(ws) - 1:
                chunks.append(dict(words=cur, kind=s["kind"], start=cur[0]["start"], seg_end=s["end"])); cur = []
    for i, c in enumerate(chunks):
        nxt = chunks[i + 1]["start"] if i + 1 < len(chunks) else D
        c["end"] = min(nxt, c["words"][-1]["end"] + 0.6)
    return chunks

CHUNKS = build_chunks()
CAP_Y = int(H * 0.62)

def clean(w): return w.replace("\"", "")

def draw_captions(ctx, t):
    for c in CHUNKS:
        if c["start"] - 0.03 <= t < c["end"]:
            italic = c["kind"] in ("p", "d")
            words = [clean(w["w"]) for w in c["words"]]
            size = 96
            font(ctx, size, italic=italic)
            space = ctx.text_extents(" ").x_advance
            widths = [ctx.text_extents(w).x_advance for w in words]
            total = sum(widths) + space * (len(words) - 1)
            maxw = 760   # keeps text inside x 160..920 (right 150 px safe zone, centred)
            if total > maxw:
                size *= maxw / total; font(ctx, size, italic=italic)
                space = ctx.text_extents(" ").x_advance; widths = [ctx.text_extents(w).x_advance for w in words]; total = sum(widths) + space * (len(words) - 1)
            k = eback((t - c["start"]) / 0.13) * 0.18 + 0.82 if t - c["start"] < 0.13 else 1.0
            cx = 540
            ctx.save(); ctx.translate(cx, CAP_Y); ctx.scale(k, k); ctx.translate(-cx, -CAP_Y)
            x = cx - total / 2
            for w, wd, wo in zip(words, widths, c["words"]):
                active = wo["start"] - 0.02 <= t
                last_active = active and (t < wo["end"] + 0.25 or wo is c["words"][-1])
                cur = None
                for ww in c["words"]:
                    if ww["start"] - 0.02 <= t: cur = ww
                col = hx("#FFD84D") if wo is cur else (1, 1, 1, 1)
                cap_text(ctx, w, x + wd / 2, CAP_Y + size * 0.35, size, col, italic=italic)
                x += wd + space
            ctx.restore()
            break

def write_srt():
    def ts(x):
        ms = int(round(x * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    out = []
    for i, c in enumerate(CHUNKS):
        txt = " ".join(clean(w["w"]) for w in c["words"])
        if c["kind"] in ("p", "d"): txt = f"<i>{txt}</i>"
        out.append(f"{i + 1}\n{ts(c['start'])} --> {ts(c['end'])}\n{txt}\n")
    os.makedirs(os.path.join(HERE, "..", "output"), exist_ok=True)
    open(os.path.join(HERE, "..", "output", "captions.srt"), "w").write("\n".join(out))

# ---------------------------------------------------------------- frame assembly
def draw_frame(ctx, t):
    if t < T["scene"]:
        shot_phone_nightstand(ctx, t, 1.0 + 0.06 * (t / 6.0))
    elif t < T["keeps"]:
        bedroom_wide(ctx, t, t - T["scene"])
    elif t < T["answer"]:
        face_closeup(ctx, t, t - T["keeps"])
        if t >= CHOICE_ON: choice_overlay(ctx, t)
    elif t < T["dead"]:
        ots_phone(ctx, t, t - T["answer"])
    elif t < T["knockintro"]:
        phone_in_hand(ctx, t, t - T["dead"], "ended")
    elif t < KNOCKS[0] - 0.12:
        door_wide(ctx, t, t - T["knockintro"], 1.0, 1.1, KNOCKS[0] - T["knockintro"])
    elif t < T["hallway"]:
        door_ecu(ctx, t, t - KNOCKS[0])
    elif t < T["frozen"]:
        fs_ = 30 * ease((t - T["door"]) / 0.6) - 30 * ease((t - T["door"] - 3.0) / 0.8)   # feet shift as it speaks
        door_wide(ctx, t, t - T["hallway"], 1.12, 1.32, T["frozen"] - T["hallway"], feet_shift=fs_)
    elif t < T["text"]:
        frozen_room(ctx, t, t - T["frozen"])
    elif t < T["clock"]:
        phone_in_hand(ctx, t, t - T["text"], "text")
    elif t < T["thumb"]:
        flip_clock(ctx, t, t - T["clock"])
    else:
        final_thumb(ctx, t)
    draw_captions(ctx, t)

def post(frame_idx):
    rng = np.random.default_rng(1000 + frame_idx % 8)
    return rng.integers(-11, 12, size=(H // 2, W // 2, 1), dtype=np.int16)

_VIG = None
def vignette():
    global _VIG
    if _VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
        _VIG = np.clip(1.08 - 0.42 * d ** 2.2, 0.5, 1.0).astype(np.float32)[..., None]
    return _VIG

def render_frame(i):
    t = i / FPS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    setc(ctx, (0, 0, 0, 1)); ctx.paint()
    draw_frame(ctx, t)
    surf.flush()
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    rgb = a[..., :3].astype(np.float32) * vignette()
    g = post(i)
    g = np.repeat(np.repeat(g, 2, axis=0), 2, axis=1)   # slightly coarse film grain
    rgb = np.clip(rgb + g, 0, 255).astype(np.uint8)
    a[..., :3] = rgb
    return a

def render_chunk(args):
    ci, a, b = args
    out = os.path.join(B, f"chunk_{ci:02d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(a, b):
        p.stdin.write(render_frame(i).tobytes())
    p.stdin.close(); p.wait()
    return out

def main():
    write_srt()
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for tt in sys.argv[2:]:
            i = int(round(float(tt) * FPS)); i = min(i, NF - 1)
            a = render_frame(i)
            from PIL import Image
            Image.fromarray(a[..., [2, 1, 0]]).save(os.path.join(B, f"still_{float(tt):06.2f}.png"))
        return
    n = int(os.environ.get("JOBS", os.cpu_count() or 4)) * 3
    edges = np.linspace(0, NF, n + 1).astype(int)
    jobs = [(i, edges[i], edges[i + 1]) for i in range(n)]
    with Pool(os.cpu_count()) as pool:
        outs = pool.map(render_chunk, jobs)
    with open(os.path.join(B, "chunks.txt"), "w") as f:
        for o in outs: f.write(f"file '{o}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(B, "chunks.txt"), "-c", "copy", os.path.join(B, "video.mp4")], check=True)
    print("frames", NF, "duration", NF / FPS)

if __name__ == "__main__":
    main()
