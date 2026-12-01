"""Low-level drawing helpers: 2x supersampled main layer + low-res glow layer, cel shading,
outlines, text, particles and anime FX (speed lines, starbursts, shockwaves, sparks)."""
import math
import random
import cairo
import numpy as np
from PIL import Image, ImageFilter

W, H = 1080, 1920          # output size
SS = 2                     # main layer supersampling (draw at 2x, scale down)
GS = 0.25                  # glow layer scale (low-res)
OUTLINE = (0.04, 0.03, 0.06)
FONT = "Inter Display Black"


def hexc(h, a=None):
    h = h.lstrip("#")
    c = tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return c if a is None else c + (a,)


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t, p=3):
    t = clamp(t)
    return 1 - (1 - t) ** p


def ease_in(t, p=3):
    return clamp(t) ** p


def ease_io(t):
    t = clamp(t)
    return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2


def mix(c1, c2, t):
    return tuple(lerp(a, b, t) for a, b in zip(c1, c2))


def darker(c, f=0.62):
    """Shadow tone: darker and pushed slightly toward violet (night lighting)."""
    r, g, b = c[:3]
    return (r * f * 0.92, g * f * 0.88, min(1, b * f * 1.08 + 0.04))


class CtxPair:
    """Applies transforms to both the main and the glow context."""

    def save(self):
        self.m.save(); self.g.save()

    def restore(self):
        self.m.restore(); self.g.restore()

    def translate(self, x, y):
        self.m.translate(x, y); self.g.translate(x, y)

    def scale(self, sx, sy=None):
        sy = sx if sy is None else sy
        self.m.scale(sx, sy); self.g.scale(sx, sy)

    def rotate(self, a):
        self.m.rotate(a); self.g.rotate(a)


class Layers(CtxPair):
    """Main (2x) and glow (low-res) surfaces that share one world->screen transform."""

    def __init__(self):
        self.ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * SS, H * SS)
        self.gs = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * GS), int(H * GS))
        self.m = cairo.Context(self.ms)
        self.g = cairo.Context(self.gs)
        for c in (self.m, self.g):
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.set_line_cap(cairo.LINE_CAP_ROUND)

    def reset(self):
        for c, s in ((self.m, SS), (self.g, GS)):
            c.identity_matrix()
            c.set_operator(cairo.OPERATOR_SOURCE)
            c.set_source_rgba(0, 0, 0, 0 if c is self.g else 1)
            c.paint()
            c.set_operator(cairo.OPERATOR_OVER)
            c.scale(s, s)

    def camera(self, cx, cy, zoom=1.0, rot=0.0, sx=0.0, sy=0.0):
        """Look at world point (cx,cy) placed at screen centre."""
        self.translate(W / 2 + sx, H / 2 + sy)
        self.rotate(rot)
        self.scale(zoom)
        self.translate(-cx, -cy)

    def finish(self, glow_strength=1.0, grade=None):
        """Downscale main 2x->1x (box filter), blur glow, add on top. Returns HxWx3 uint8."""
        self.ms.flush(); self.gs.flush()
        a = np.ndarray((H * SS, W * SS, 4), np.uint8, self.ms.get_data()).astype(np.float32)
        a = a.reshape(H, SS, W, SS, 4).mean(axis=(1, 3))
        rgb = a[:, :, [2, 1, 0]]
        g = np.ndarray((int(H * GS), int(W * GS), 4), np.uint8, self.gs.get_data())
        gi = Image.fromarray(g[:, :, [2, 1, 0]].copy())
        wide = np.asarray(gi.filter(ImageFilter.GaussianBlur(9)), np.float32)
        tight = np.asarray(gi.filter(ImageFilter.GaussianBlur(2.2)), np.float32)
        glow = wide * 1.5 + tight * 1.1
        glow = np.asarray(Image.fromarray(np.clip(glow, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                          np.float32)
        # soft additive (screen-like) so glow doesn't clip harshly
        out = 255 - (255 - rgb) * (255 - glow * glow_strength).clip(0, 255) / 255
        if grade is not None:
            out = grade(out)
        return np.clip(out, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- paths & cel shading

def poly(c, pts, close=True):
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    if close:
        c.close_path()


def smooth_path(c, pts, close=True):
    """Catmull-Rom through points -> beziers."""
    n = len(pts)
    if n < 3:
        poly(c, pts, close)
        return
    P = list(pts)
    c.move_to(*P[0])
    rng = range(n) if close else range(n - 1)
    for i in rng:
        p0 = P[(i - 1) % n] if (close or i > 0) else P[0]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        p3 = P[(i + 2) % n] if (close or i + 2 < n) else P[-1]
        c.curve_to(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
                   p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1])
    if close:
        c.close_path()


def cel(c, pathfn, base, lw=7, light=(-1, -0.6), shade=0.16, shadow=None, outline=True, alpha=1.0, rim=None):
    """Anime cel shading: flat base, darker crescent on the side away from the light, thick outline.
    pathfn(c) builds the path (in current coords). shade is the shift (in fraction of ~shape size, absolute px)."""
    sh = shadow or darker(base)
    if outline and lw > 0:
        c.new_path(); pathfn(c)
        c.set_source_rgba(*OUTLINE, alpha)
        c.set_line_width(lw * 2)
        c.stroke()
    c.save()
    c.new_path(); pathfn(c)
    x1, y1, x2, y2 = c.path_extents()
    size = max(x2 - x1, y2 - y1, 1)
    c.clip()
    if alpha < 1:
        c.push_group()
    c.set_source_rgb(*sh[:3]); c.paint()
    d = min(min(x2 - x1, y2 - y1) * shade * 1.6, size * shade)
    ln = math.hypot(*light)
    c.translate(light[0] / ln * d, light[1] / ln * d)
    c.new_path(); pathfn(c)
    c.set_source_rgb(*base[:3]); c.fill()
    c.translate(-light[0] / ln * d, -light[1] / ln * d)
    if rim:  # thin neon rim light on shadow side
        rw = min(6.0, d * 0.6)
        c.translate(-light[0] / ln * rw, -light[1] / ln * rw)
        c.new_path(); c.rectangle(x1 - size, y1 - size, size * 3, size * 3); pathfn(c)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.set_source_rgba(*rim[:3], 0.45); c.fill()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
    if alpha < 1:
        c.pop_group_to_source(); c.paint_with_alpha(alpha)
    c.restore()


def flat(c, pathfn, col, lw=0, alpha=1.0):
    c.new_path(); pathfn(c)
    c.set_source_rgba(*col[:3], alpha * (col[3] if len(col) > 3 else 1))
    if lw:
        c.fill_preserve(); c.set_source_rgba(*OUTLINE, alpha); c.set_line_width(lw); c.stroke()
    else:
        c.fill()


def ellipse(c, x, y, rx, ry, rot=0.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, max(ry, 0.01)); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()


def ribbon_pts(anchor, angle, length, t, width, amp=0.12, freq=1.25, speed=7.0, seg=14, taper=0.35, phase=0.0,
               droop=0.0):
    """A cloth strip blowing in the wind as a travelling wave. Returns outline polygon."""
    ax, ay = anchor
    dx, dy = math.cos(angle), math.sin(angle)
    px, py = -dy, dx
    spine = []
    for i in range(seg + 1):
        s = i / seg
        w = math.sin(s * freq * math.pi * 2 - t * speed + phase) * amp * length * s
        w += math.sin(s * 3.1 * math.pi - t * speed * 1.7 + phase * 2) * amp * 0.25 * length * s
        x = ax + dx * length * s + px * w
        y = ay + dy * length * s + py * w + droop * (s ** 2) * length
        spine.append((x, y))
    left, right = [], []
    for i, (x, y) in enumerate(spine):
        s = i / seg
        j = min(i + 1, seg); k = max(i - 1, 0)
        tx, ty = spine[j][0] - spine[k][0], spine[j][1] - spine[k][1]
        l = math.hypot(tx, ty) or 1
        nx, ny = -ty / l, tx / l
        ww = width * (1 - s * (1 - taper)) / 2
        left.append((x + nx * ww, y + ny * ww))
        right.append((x - nx * ww, y - ny * ww))
    return left + right[::-1], spine


# ---------------------------------------------------------------- text

def text_outlined(c, txt, x, y, size, fill=(1, 1, 1), stroke=OUTLINE, lw=None, align="center", slant=True,
                  alpha=1.0, extra=None, tracking=0.0, font=FONT):
    c.save()
    c.select_font_face(font, cairo.FONT_SLANT_ITALIC if slant else cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    # measure (with tracking)
    widths = [c.text_extents(ch).x_advance for ch in txt]
    total = sum(widths) + tracking * size * (len(txt) - 1)
    xb, yb, tw, th, _, _ = c.text_extents(txt)
    x0 = x - total / 2 if align == "center" else (x - total if align == "right" else x)
    y0 = y + th / 2
    c.new_path()
    cx = x0
    for ch, wch in zip(txt, widths):
        c.move_to(cx, y0); c.text_path(ch); cx += wch + tracking * size
    lw = lw or size * 0.16
    if extra:  # outer coloured stroke
        c.set_source_rgba(*extra[:3], alpha); c.set_line_width(lw * 2.1); c.stroke_preserve()
    c.set_source_rgba(*stroke[:3], alpha); c.set_line_width(lw); c.stroke_preserve()
    if callable(fill):
        fill(c, x0, y0 - th, total, th)
    else:
        c.set_source_rgba(*fill[:3], alpha)
    c.fill()
    c.restore()
    return total


# ---------------------------------------------------------------- FX

def speed_lines_radial(c, cx, cy, t, col=(1, 1, 1), n=90, inner=260, seed=1, alpha=0.9, lw_max=26):
    rnd = random.Random(seed + int(t * 24))
    c.save()
    for i in range(n):
        a = rnd.random() * 2 * math.pi
        r0 = inner * (0.7 + rnd.random() * 0.8)
        r1 = 2400
        w = rnd.random() * lw_max + 2
        da = w / r1
        c.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        c.line_to(cx + math.cos(a + da) * r1, cy + math.sin(a + da) * r1)
        c.line_to(cx + math.cos(a - da) * r1, cy + math.sin(a - da) * r1)
        c.close_path()
    c.set_source_rgba(*col[:3], alpha)
    c.fill()
    c.restore()


def speed_lines_dir(c, angle, t, col=(1, 1, 1), n=70, seed=3, alpha=0.8, area=(0, 0, W, H), speed=6000, maxw=10):
    """Parallel streaks moving along angle."""
    rnd = random.Random(seed)
    x0, y0, w, h = area
    dx, dy = math.cos(angle), math.sin(angle)
    diag = math.hypot(w, h)
    c.save()
    for i in range(n):
        off = (rnd.random() - 0.5) * diag
        L = 200 + rnd.random() * 900
        pos = ((rnd.random() * diag * 2 + t * speed * (0.6 + rnd.random())) % (diag * 2)) - diag
        cx, cy = x0 + w / 2 + (-dy) * off + dx * pos, y0 + h / 2 + dx * off + dy * pos
        lw = 1.5 + rnd.random() * maxw
        c.move_to(cx - dx * L / 2, cy - dy * L / 2)
        c.line_to(cx + dx * L / 2, cy + dy * L / 2)
        c.set_line_width(lw)
        c.set_source_rgba(*col[:3], alpha * (0.4 + 0.6 * rnd.random()))
        c.stroke()
    c.restore()


def speedline_bg(L, t, col, angle=None, seed=0, center=None):
    """Abstract anime background: tinted gradient + streaks."""
    m = L.m
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgb(0, *mix(col, (1, 1, 1), 0.35))
    g.add_color_stop_rgb(0.5, *col)
    g.add_color_stop_rgb(1, *darker(col, 0.35))
    m.rectangle(-W, -H, W * 3, H * 3); m.set_source(g); m.fill()
    if angle is None:
        cx, cy = center or (W / 2, H / 2)
        speed_lines_radial(m, cx, cy, t, (1, 1, 1), n=110, inner=330, seed=seed, alpha=0.55)
        speed_lines_radial(m, cx, cy, t + 0.5, darker(col, 0.4), n=60, inner=420, seed=seed + 9, alpha=0.6)
    else:
        speed_lines_dir(m, angle, t, (1, 1, 1), n=80, seed=seed, alpha=0.6, area=(-200, -200, W + 400, H + 400))
        speed_lines_dir(m, angle, t, darker(col, 0.4), n=50, seed=seed + 5, alpha=0.5,
                        area=(-200, -200, W + 400, H + 400))


def starburst(c, cx, cy, r_in, r_out, n=18, rot=0.0, col=(1, 1, 1), seed=0, alpha=1.0):
    rnd = random.Random(seed)
    c.save()
    pts = []
    for i in range(n * 2):
        a = rot + i * math.pi / n
        r = (r_out * (0.6 + 0.6 * rnd.random())) if i % 2 == 0 else r_in * (0.8 + 0.4 * rnd.random())
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    poly(c, pts)
    c.set_source_rgba(*col[:3], alpha)
    c.fill()
    c.restore()


def shockwave(L, cx, cy, p, col=(1, 1, 1), rmax=700, squash=0.45, rot=0.0):
    if p <= 0 or p >= 1:
        return
    r = rmax * ease_out(p, 2.5)
    a = (1 - p) ** 1.5
    for c, mul in ((L.m, 1.0), (L.g, 1.6)):
        c.save()
        c.translate(cx, cy); c.rotate(rot); c.scale(1, squash)
        c.arc(0, 0, r, 0, 2 * math.pi)
        c.restore()
        c.set_line_width((40 * (1 - p) + 4) * mul)
        c.set_source_rgba(*col[:3], a * (0.9 if c is L.m else 1))
        c.stroke()


class Sparks:
    """Deterministic spark bursts: streaks with gravity, drawn to main + glow."""

    def __init__(self, x, y, t0, n=40, col=(1, .8, .3), speed=1400, seed=0, spread=math.pi * 2, direction=0.0,
                 life=0.7, grav=1600):
        rnd = random.Random(seed)
        self.t0, self.x, self.y, self.col, self.life, self.grav = t0, x, y, col, life, grav
        self.p = []
        for _ in range(n):
            a = direction + (rnd.random() - 0.5) * spread
            v = speed * (0.3 + rnd.random())
            self.p.append((math.cos(a) * v, math.sin(a) * v, life * (0.4 + 0.6 * rnd.random())))

    def draw(self, L, t):
        dt = t - self.t0
        if dt < 0 or dt > self.life:
            return
        for vx, vy, lf in self.p:
            if dt > lf:
                continue
            k = dt / lf
            x = self.x + vx * dt
            y = self.y + vy * dt + 0.5 * self.grav * dt * dt
            tail = 0.035
            x2 = self.x + vx * (dt - tail)
            y2 = self.y + vy * (dt - tail) + 0.5 * self.grav * (dt - tail) ** 2
            for c, lw, col in ((L.m, 5 * (1 - k) + 1.5, mix(self.col, (1, 1, 1), 0.6)), (L.g, 14 * (1 - k) + 3, self.col)):
                c.move_to(x2, y2); c.line_to(x, y)
                c.set_line_width(lw); c.set_source_rgba(*col[:3], 1 - k * 0.7); c.stroke()


def flash(L, a, col=(1, 1, 1)):
    if a <= 0:
        return
    m = L.m
    m.save(); m.identity_matrix(); m.scale(SS, SS)
    m.rectangle(0, 0, W, H); m.set_source_rgba(*col[:3], clamp(a)); m.fill()
    m.restore()


def lens_flare(L, x, y, p, col=(1, 1, 1), size=140):
    """Eye glint: 4-point star + streak on both layers (screen coords)."""
    if p <= 0 or p >= 1:
        return
    s = math.sin(p * math.pi)
    for c, mul, a in ((L.m, 1.0, 0.95), (L.g, 2.2, 1.0)):
        c.save(); c.translate(x, y); c.rotate(p * 0.6)
        r = size * s * mul
        pts = []
        for i in range(8):
            ang = i * math.pi / 4
            rr = r if i % 2 == 0 else r * 0.12
            if i % 4 == 0:
                rr = r * 1.7
            pts.append((math.cos(ang) * rr, math.sin(ang) * rr))
        poly(c, pts)
        c.set_source_rgba(*col[:3], a * s); c.fill()
        c.restore()
    c = L.g
    c.move_to(x - size * 6 * s, y); c.line_to(x + size * 6 * s, y)
    c.set_line_width(6); c.set_source_rgba(*col[:3], s); c.stroke()


def sweat_drop(c, x, y, s=1.0):
    def p(cc):
        cc.move_to(x, y - 40 * s)
        cc.curve_to(x + 8 * s, y - 15 * s, x + 22 * s, y, x + 22 * s, y + 12 * s)
        cc.curve_to(x + 22 * s, y + 28 * s, x - 22 * s, y + 28 * s, x - 22 * s, y + 12 * s)
        cc.curve_to(x - 22 * s, y, x - 8 * s, y - 15 * s, x, y - 40 * s)
        cc.close_path()
    cel(c, p, hexc("8fd3ff"), lw=4 * s, shade=0.2)
    ellipse(c, x - 8 * s, y + 10 * s, 5 * s, 8 * s, -0.3)
    c.set_source_rgb(1, 1, 1); c.fill()


def anger_vein(c, x, y, s=1.0, col=None):
    col = col or hexc("ff2a3a")
    c.save(); c.translate(x, y); c.scale(s, s)
    c.set_line_width(9)
    for k in range(4):
        c.save(); c.rotate(k * math.pi / 2)
        c.move_to(6, -22); c.curve_to(10, -10, 10, -8, 22, -6)
        c.set_source_rgb(*col); c.stroke()
        c.restore()
    c.restore()
