"""Graphics core for MUNCHIES LOOP: flat-shaded low-poly blocks drawn with Pillow at 2x supersampling.

World units are logical 1080x1920 pixels. A Cam maps world -> screen; the Renderer draws polygons,
extruded 'prisms' (front face + light top face + dark side face, the fake low-poly depth) and decals.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFont

S = 2                      # supersampling factor
W, H = 1080, 1920
FONT_PATH = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
DEPTH = (7.0, -7.0)        # oblique extrusion direction for every block (light from top-left)

# ----------------------------------------------------------------------------- math / easing

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, a, b):
    return clamp((t - a) / (b - a)) if b != a else (1.0 if t >= b else 0.0)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_io(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = clamp(t)
    return t * t * t


def ease_back(t, s=1.9):
    t = clamp(t)
    c3 = s + 1
    return 1 + c3 * (t - 1) ** 3 + s * (t - 1) ** 2


def ease_elastic(t):
    t = clamp(t)
    if t in (0.0, 1.0):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1


def bump(t, a, b):
    """0 -> 1 -> 0 over [a, b]."""
    if t <= a or t >= b:
        return 0.0
    return math.sin(math.pi * (t - a) / (b - a))


def hop(t, a, b, height):
    """parabolic hop height over [a, b]."""
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return 4 * height * u * (1 - u)


def wave(t, period, phase=0.0):
    """periodic sine; every period used divides 60 s so the loop stays seamless."""
    return math.sin(2 * math.pi * (t / period + phase))


def keyframes(t, keys, ease=ease_io):
    """keys: [(time, value_tuple)...] -> eased interpolation."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1
            if isinstance(v0, (tuple, list)):
                return tuple(lerp(a, b, u) for a, b in zip(v0, v1))
            return lerp(v0, v1, u)
    return keys[-1][1]


def hash01(*args):
    h = 2166136261
    for a in args:
        for ch in str(a):
            h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return (h % 100000) / 100000.0

# ----------------------------------------------------------------------------- colour

def mixc(c1, c2, t):
    return tuple(int(round(lerp(a, b, t))) for a, b in zip(c1[:3], c2[:3]))


def lightc(c, k=0.3):
    return mixc(c, (255, 255, 255), k)


def darkc(c, k=0.32):
    return mixc(c, (8, 4, 24), k)


def outc(c):
    return mixc(c, (14, 6, 30), 0.68)

# ----------------------------------------------------------------------------- affine transforms

class Xf:
    __slots__ = ("a", "b", "c", "d", "e", "f")

    def __init__(self, a=1.0, b=0.0, c=0.0, d=0.0, e=1.0, f=0.0):
        self.a, self.b, self.c, self.d, self.e, self.f = a, b, c, d, e, f

    def __matmul__(self, o):
        return Xf(self.a * o.a + self.b * o.d, self.a * o.b + self.b * o.e, self.a * o.c + self.b * o.f + self.c,
                  self.d * o.a + self.e * o.d, self.d * o.b + self.e * o.e, self.d * o.c + self.e * o.f + self.f)

    def ap(self, x, y):
        return (self.a * x + self.b * y + self.c, self.d * x + self.e * y + self.f)

    def pts(self, ps):
        return [self.ap(x, y) for x, y in ps]

    def scale(self):
        return math.sqrt(abs(self.a * self.e - self.b * self.d))


def T(x, y):
    return Xf(1, 0, x, 0, 1, y)


def Rot(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return Xf(c, -s, 0, s, c, 0)


def Sc(sx, sy=None):
    return Xf(sx, 0, 0, 0, sx if sy is None else sy, 0)


ID = Xf()


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circle_pts(cx, cy, rx, ry, n=22, a0=0.0):
    return [(cx + rx * math.cos(a0 + 2 * math.pi * i / n), cy + ry * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def star_pts(cx, cy, r, inner=0.45, n=5, rot=-90):
    out = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180 / n)
        out.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return out

# ----------------------------------------------------------------------------- camera / renderer

class Cam:
    def __init__(self, cx=540.0, cy=960.0, zoom=1.0, rot=0.0, shx=0.0, shy=0.0):
        self.cx, self.cy, self.zoom, self.rot, self.shx, self.shy = cx, cy, zoom, rot, shx, shy

    def xf(self):
        return T((W / 2 + self.shx) * S, (H / 2 + self.shy) * S) @ Sc(self.zoom * S) @ Rot(self.rot) @ T(-self.cx, -self.cy)


class Renderer:
    def __init__(self, img, cam):
        self.img = img
        self.d = ImageDraw.Draw(img, "RGBA")
        self.set_cam(cam)
        # colour grade: c' = c*mul + add  (night, gold light, lightning flash...)
        self.mul = (1.0, 1.0, 1.0)
        self.add = (0.0, 0.0, 0.0)

    def set_cam(self, cam):
        self.cam = cam
        self.M = cam.xf()
        self.zs = cam.zoom * S

    def col(self, c):
        a = c[3] if len(c) > 3 else None
        r = tuple(int(clamp(c[i] * self.mul[i] + self.add[i], 0, 255)) for i in range(3))
        return r + (a,) if a is not None else r

    def screen(self, pts):
        M = self.M
        return [(M.a * x + M.b * y + M.c, M.d * x + M.e * y + M.f) for x, y in pts]

    def ow(self, w=2.6, sc=1.0):
        return max(1, int(round(w * self.zs * sc)))

    # --- primitives in world coords
    def poly(self, pts, fill, outline=None, w=2.6, sc=1.0):
        sp = self.screen(pts)
        if outline is None:
            self.d.polygon(sp, fill=self.col(fill))
        else:
            self.d.polygon(sp, fill=self.col(fill), outline=self.col(outline), width=self.ow(w, sc))

    def fpoly(self, pts, fill, sc=1.0, w=2.6):
        """flat face with its own darker outline."""
        self.poly(pts, fill, outc(fill), w, sc)

    def line(self, pts, fill, w=3.0, sc=1.0):
        sp = self.screen(pts)
        self.d.line(sp, fill=self.col(fill), width=max(1, int(round(w * self.zs * sc))), joint="curve")

    def circle(self, cx, cy, r, fill, outline=None, n=24, sc=1.0):
        self.poly(circle_pts(cx, cy, r, r, n), fill, outline, sc=sc)

    def prism(self, pts, color, depth=DEPTH, sc=1.0, tones=None, w=2.6):
        """Extruded convex polygon: back faces visible along `depth` drawn light (up) / dark (side)."""
        lt, md, dk = tones if tones else (lightc(color, 0.3), color, darkc(color, 0.3))
        dx, dy = depth[0] * sc, depth[1] * sc
        n = len(pts)
        area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        sgn = 1 if area > 0 else -1
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            ex, ey = x1 - x0, y1 - y0
            nx, ny = ey * sgn, -ex * sgn       # outward normal
            if nx * dx + ny * dy > 1e-6:
                ln = math.hypot(nx, ny) + 1e-9
                tone = lt if ny / ln < -0.35 else dk
                self.poly([(x0, y0), (x1, y1), (x1 + dx, y1 + dy), (x0 + dx, y0 + dy)], tone, outc(color), w, sc)
        self.poly(pts, md, outc(color), w, sc)

    def box(self, xf, x0, y0, x1, y1, color, sc=None, tones=None):
        """axis-aligned box in local coords of xf, extruded in world space."""
        s = xf.scale() if sc is None else sc
        self.prism(xf.pts(rect(x0, y0, x1, y1)), color, sc=s, tones=tones)

    def glow(self, cx, cy, r, color, alpha=90, rings=5):
        for i in range(rings):
            rr = r * (1 - i / rings)
            a = int(alpha * (i + 1) / rings * 0.45)
            self.d.polygon(self.screen(circle_pts(cx, cy, rr, rr, 28)), fill=self.col(tuple(color[:3]) + (a,)))

    def screen_rect(self, x0, y0, x1, y1, color):
        """fill in screen (logical) coords, unaffected by camera."""
        self.d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=color)

# ----------------------------------------------------------------------------- characters

CHARS = {
    "KEV": dict(skin=(232, 172, 120), shirt=(30, 190, 175), legs=(255, 196, 50), shins=(232, 172, 120),
                shoe=(240, 240, 240), hat="beanie", hatc=(240, 70, 85), pom=(255, 235, 90), hair=(140, 90, 40),
                red_eyes=True, necklace=True),
    "DOM": dict(skin=(250, 200, 160), shirt=(255, 128, 30), legs=(55, 85, 160), shins=(55, 85, 160),
                shoe=(90, 60, 40), hat="trucker", hatc=(50, 110, 70), hatfront=(245, 240, 225), hair=(110, 70, 40),
                red_eyes=True, hoodie=True, stubble=True),
    "WIZ": dict(skin=(250, 210, 180), shirt=(60, 110, 240), legs=(60, 110, 240), shins=(60, 110, 240),
                shoe=(120, 80, 50), hat="wizard", hatc=(45, 70, 200), robe=True, beard=True, sash=(255, 210, 60),
                red_eyes=False),
    "DWIZ": dict(skin=(205, 195, 220), shirt=(55, 35, 85), legs=(55, 35, 85), shins=(55, 35, 85),
                 shoe=(30, 20, 40), hat="spiky", hatc=(48, 28, 70), robe=True, sash=(150, 70, 200),
                 red_eyes=False, mask=True),
}

HEAD_W, HEAD_H = 96, 88


def default_pose(**kw):
    p = dict(x=540, y=1330, s=1.0, sx=1.0, sy=1.0, lift=0.0, lean=0.0, dir=0, armL=-8, armR=8, legL=0, legR=0,
             tilt=0.0, breath=0.0, eyes="lid", lid=0.0, droop=0.0, eye_scale=1.0, px=0.0, py=0.0, mouth="smile",
             mopen=0.0, brow=0.0, brow_y=0.0, sweat=0.0, steam=0.0, pom=(0.0, 0.0), beard_up=0.0, beard_sway=0.0,
             hold_l=None, hold_r=None, blush=0.0, flip=1)
    p.update(kw)
    return p


def eye_shape(r, hx, cx, cy, P, ch, side):
    kind = P["eyes"]
    sc = P["eye_scale"]
    red = ch.get("red_eyes", False)
    skin = ch["skin"]
    ink = (25, 12, 30)
    if kind == "closed" or (kind == "lid" and P["lid"] >= 0.97):
        r.line(hx.pts([(cx - 12, cy - 1), (cx - 6, cy + 4), (cx, cy + 5), (cx + 6, cy + 4), (cx + 12, cy - 1)]), ink, 3.6, hx.scale())
        return
    if kind == "happy":
        r.line(hx.pts([(cx - 12, cy + 4), (cx - 6, cy - 4), (cx, cy - 6), (cx + 6, cy - 4), (cx + 12, cy + 4)]), ink, 3.8, hx.scale())
        return
    if kind == "wink" and side > 0:
        r.line(hx.pts([(cx - 12, cy - 4), (cx + 10, cy + 1), (cx - 12, cy + 6)]), ink, 3.8, hx.scale())
        return
    rx, ry = 12 * sc, 12.5 * sc
    if kind in ("shock",):
        rx, ry = 12 * sc, 13 * sc
    sclera = (255, 196, 196) if red else (255, 255, 255)
    epts = circle_pts(cx, cy, rx, ry, 26)
    r.poly(hx.pts(epts), sclera, ink, 2.4, hx.scale())
    if red:   # bloodshot veins
        for a in (0.3, 2.6, 3.6, 5.9):
            x0, y0 = cx + rx * math.cos(a), cy + ry * math.sin(a)
            x1, y1 = cx + rx * 0.45 * math.cos(a + 0.25), cy + ry * 0.45 * math.sin(a + 0.25)
            r.line(hx.pts([(x0, y0), (x1, y1)]), (220, 40, 60), 1.6, hx.scale())
    pr = 5.2 if kind != "shock" else 3.6 * max(1.0, sc * 0.55)
    pxx = clamp(P["px"], -1, 1) * (rx - pr - 1)
    pyy = clamp(P["py"], -1, 1) * (ry - pr - 1) + (2.5 if kind == "lid" and red else 0)
    pcol = (150, 20, 40) if red and kind != "shock" else ink
    r.poly(hx.pts(circle_pts(cx + pxx, cy + pyy, pr, pr, 14)), pcol)
    if kind != "shock":
        r.poly(hx.pts(circle_pts(cx + pxx - 1.6, cy + pyy - 1.8, 1.6, 1.6, 8)), (255, 255, 255))
    # eyelid (droopy / half-lidded / angry)
    lid = P["lid"] if kind == "lid" else (0.35 if kind == "angry" else 0.0)
    if kind == "lid" and red:
        lid = max(lid, 0.5)
    if lid > 0.02:
        droop = P["droop"] if kind == "lid" else 0.0
        if red and kind == "lid":
            droop = max(droop, 0.35)
        if kind == "angry":
            droop = -0.6
        base_y = cy - ry + 2 * ry * lid
        slope = droop * ry * 0.6     # outer corner lower
        def ly(x):
            u = (x - cx) / rx * (-side)   # +1 at outer corner
            return base_y + slope * u
        top = []
        for (x, y) in epts:
            top.append((x, min(y, ly(x))))
        lidc = darkc(skin, 0.12)
        r.poly(hx.pts(top), lidc)
        r.line(hx.pts([(cx - rx - 1, ly(cx - rx - 1)), (cx + rx + 1, ly(cx + rx + 1))]), ink, 3.0, hx.scale())


def mouth_shape(r, hx, cx, cy, P, ch):
    kind, op = P["mouth"], clamp(P["mopen"], 0, 1.4)
    ink = (25, 12, 30)
    inside = (110, 20, 40)
    tongue = (240, 110, 130)
    s = hx.scale()
    if kind == "talk" and op < 0.08:
        kind = "smile"
    if kind == "smile":
        r.line(hx.pts([(cx - 14, cy - 3), (cx - 7, cy + 3), (cx + 7, cy + 3), (cx + 14, cy - 3)]), ink, 3.4, s)
    elif kind == "flat":
        r.line(hx.pts([(cx - 12, cy), (cx + 12, cy)]), ink, 3.4, s)
    elif kind == "frown":
        r.line(hx.pts([(cx - 13, cy + 4), (cx - 6, cy - 2), (cx + 6, cy - 2), (cx + 13, cy + 4)]), ink, 3.4, s)
    elif kind == "smirk":
        r.line(hx.pts([(cx - 12, cy + 1), (cx + 4, cy + 2), (cx + 14, cy - 5)]), ink, 3.4, s)
    elif kind == "wobble":
        r.line(hx.pts([(cx - 16, cy), (cx - 10, cy - 4), (cx - 4, cy + 3), (cx + 2, cy - 4), (cx + 8, cy + 3), (cx + 14, cy - 3)]), ink, 3.0, s)
    elif kind == "o":
        rr = 5 + 5 * op
        r.poly(hx.pts(circle_pts(cx, cy + 2, rr * 0.8, rr, 14)), inside, ink, 2.4, s)
    elif kind in ("talk", "open", "huge", "scream"):
        if kind == "huge" or kind == "scream":
            w2, h = 22 + 6 * op, 44 + 30 * op
        else:
            w2, h = 11 + 6 * op, 4 + 22 * op
        pts = [(cx - w2, cy - 3), (cx + w2, cy - 3), (cx + w2 * 0.85, cy - 3 + h * 0.6), (cx + w2 * 0.4, cy - 3 + h),
               (cx - w2 * 0.4, cy - 3 + h), (cx - w2 * 0.85, cy - 3 + h * 0.6)]
        r.poly(hx.pts(pts), inside, ink, 2.6, s)
        if h > 10:
            tp = [(cx - w2 * 0.5, cy - 3 + h * 0.72), (cx + w2 * 0.5, cy - 3 + h * 0.72), (cx + w2 * 0.35, cy - 3 + h * 0.97), (cx - w2 * 0.35, cy - 3 + h * 0.97)]
            r.poly(hx.pts(tp), tongue)
        if kind in ("huge", "scream"):
            r.poly(hx.pts([(cx - w2 + 3, cy - 2), (cx + w2 - 3, cy - 2), (cx + w2 - 5, cy + 5), (cx - w2 + 5, cy + 5)]), (255, 255, 255))
    elif kind == "grin":
        pts = [(cx - 24, cy - 6), (cx + 24, cy - 6), (cx + 18, cy + 8), (cx + 6, cy + 14), (cx - 6, cy + 14), (cx - 18, cy + 8)]
        r.poly(hx.pts(pts), inside, ink, 2.6, s)
        r.poly(hx.pts([(cx - 22, cy - 5), (cx + 22, cy - 5), (cx + 19, cy + 2), (cx - 19, cy + 2)]), (255, 255, 255))
    elif kind == "chew":
        h = 4 + 10 * op
        r.poly(hx.pts([(cx - 12, cy - 2), (cx + 12, cy - 2), (cx + 8, cy - 2 + h), (cx - 8, cy - 2 + h)]), inside, ink, 2.4, s)


def draw_face(r, hx, P, ch, t):
    fdx = 6 * P["dir"]
    s = hx.scale()
    ink = (25, 12, 30)
    # brows
    for side in (-1, 1):
        bx = fdx + side * 21
        by = -20 - P["brow_y"] - (8 * (P["eye_scale"] - 1) if P["eyes"] == "shock" else 0)
        ang = P["brow"] * side      # +: angry (inner end down)
        bxf = hx @ T(bx, by) @ Rot(ang)
        bc = (245, 245, 250) if ch.get("beard") else ink if not ch.get("mask") else (60, 40, 70)
        bw = 15 if ch.get("beard") else 12
        r.poly(bxf.pts(rect(-bw, -3.2, bw, 3.2)), bc, ink if ch.get("beard") else None, 1.6, s)
    spread = 21 + (9 * (P["eye_scale"] - 1) if P["eyes"] == "shock" else 0)
    for side in (-1, 1):
        eye_shape(r, hx, fdx + side * spread, -4, P, ch, side)
        if ch.get("red_eyes") and P["eyes"] in ("lid", "closed"):
            ex = fdx + side * spread
            r.line(hx.pts([(ex - 9, 12), (ex, 14), (ex + 9, 12)]), darkc(ch["skin"], 0.3), 2.0, hx.scale())
    if ch.get("stubble"):
        for i in range(9):
            a = math.pi * (0.1 + 0.8 * i / 8)
            r.poly(hx.pts(rect(fdx - 30 * math.cos(a) - 1.5, 30 + 10 * math.sin(a) - 1.5, fdx - 30 * math.cos(a) + 1.5, 30 + 10 * math.sin(a) + 1.5)), darkc(ch["skin"], 0.35))
    mouth_shape(r, hx, fdx, 24, P, ch)
    if P["blush"] > 0:
        for side in (-1, 1):
            r.poly(hx.pts(circle_pts(fdx + side * 32, 14, 8, 5, 12)), (255, 120, 140, int(150 * P["blush"])))


def draw_sweat(r, hx, amount, t, side=1):
    if amount <= 0:
        return
    for k in range(2):
        ph = (t * 1.2 + k * 0.5) % 1.0
        x = side * (40 + 6 * k)
        y = -30 + ph * 50
        a = int(255 * amount * (1 - ph * 0.6))
        pts = [(x, y - 14), (x + 7, y), (x + 4, y + 6), (x - 4, y + 6), (x - 7, y)]
        r.poly(hx.pts(pts), (120, 200, 255, a), (30, 60, 120, a), 2.0, hx.scale())
        r.poly(hx.pts(rect(x - 3, y - 2, x - 1, y + 2)), (255, 255, 255, a))


def draw_steam(r, hx, amount, t):
    if amount <= 0:
        return
    for k in range(5):
        ph = (t * 1.5 + k / 5) % 1.0
        side = -1 if k % 2 else 1
        x = side * (24 + 30 * ph)
        y = -70 - 80 * ph
        rr = 10 + 14 * ph
        a = int(220 * amount * (1 - ph))
        r.poly(hx.pts(circle_pts(x, y, rr, rr, 8, a0=ph)), (255, 255, 255, a))


def draw_hat(r, hx, P, ch, t):
    s = hx.scale()
    kind = ch["hat"]
    c = ch["hatc"]
    if kind == "beanie":
        # crown (faceted dome) + fold band + cube pom-pom on a springy offset
        r.prism(hx.pts([(-50, -30), (-44, -60), (-20, -72), (20, -72), (44, -60), (50, -30)]), c, sc=s)
        r.box(hx, -52, -38, 52, -22, darkc(c, 0.15), sc=s)
        for i in range(-44, 50, 12):
            r.line(hx.pts([(i, -36), (i, -24)]), darkc(c, 0.35), 1.6, s)
        px, py = P["pom"]
        r.line(hx.pts([(0, -72), (px * 0.5, -78 + py * 0.5)]), darkc(c, 0.2), 4, s)
        r.box(hx @ T(px, py) @ Rot(px * 0.8), -12, -100, 12, -76, ch["pom"], sc=s)
    elif kind == "trucker":
        front = ch["hatfront"]
        r.prism(hx.pts([(-50, -30), (-46, -64), (-30, -74), (30, -74), (46, -64), (50, -30)]), c, sc=s)
        r.prism(hx.pts([(-34, -32), (-32, -66), (32, -66), (34, -32)]), front, sc=s * 0.3)
        r.poly(hx.pts(rect(-12, -56, 12, -42)), (255, 140, 40), outc((255, 140, 40)), 2, s)
        dx = 10 * P["dir"]
        r.prism(hx.pts([(-50 + dx, -34), (52 + dx, -34), (64 + dx * 2, -22), (-62 + dx * 2, -22)]), c, sc=s * 0.6)
    elif kind == "wizard":
        sway = P.get("hat_sway", 0.0)
        r.prism(hx.pts([(-74, -40), (74, -40), (70, -28), (-70, -28)]), c, sc=s)
        tip = (16 + sway * 18, -230)
        bend = (8 + sway * 8, -150)
        left = [(-48, -40), (bend[0] - 18, bend[1]), tip, (bend[0], bend[1] + 2), (0, -40)]
        right = [(0, -40), (bend[0], bend[1] + 2), tip, (bend[0] + 18, bend[1]), (48, -40)]
        r.fpoly(hx.pts(left), lightc(c, 0.18), s)
        r.fpoly(hx.pts(right), darkc(c, 0.2), s)
        r.poly(hx.pts(rect(-48, -52, 48, -40)), (255, 210, 60), outc((255, 210, 60)), 2, s)
        for k, (sx, sy, rr) in enumerate(((-18, -80, 10), (14, -112, 8), (0, -160, 7), (24, -70, 6))):
            tw = 1 + 0.25 * wave(t, 1.5, k * 0.3)
            r.poly(hx.pts(star_pts(sx, sy, rr * tw)), (255, 240, 120), (150, 110, 20), 1.4, s)
    elif kind == "spiky":
        pts = [(-56, -34), (-62, -110), (-30, -66), (-8, -140), (14, -70), (44, -120), (40, -60), (66, -96), (56, -34)]
        r.prism(pts and hx.pts([(-56, -34), (56, -34), (52, -50), (-52, -50)]), c, sc=s)
        r.fpoly(hx.pts(pts), c, s)
        r.fpoly(hx.pts([(-8, -140), (14, -70), (-30, -66)]), lightc(c, 0.15), s)
        r.fpoly(hx.pts([(44, -120), (40, -60), (14, -70)]), darkc(c, 0.25), s)
        if ch.get("mask"):
            mc = (200, 170, 245)
            r.prism(hx.pts(rect(-50, -42, 50, -24)), mc, sc=s * 0.5)
            for side in (-1, 1):
                r.line(hx.pts([(side * 22 - 9, -34), (side * 22, -29), (side * 22 + 9, -34)]), (90, 60, 140), 2.6, s)
                r.line(hx.pts([(side * 22 - 8, -31), (side * 22 - 10, -27)]), (90, 60, 140), 1.6, s)


def draw_beard(r, hx, P, t):
    s = hx.scale()
    up = smooth(P["beard_up"])
    sway = P["beard_sway"]
    root = hx @ T(0, 30) @ Rot(180 * up)
    y = 0.0
    xf = root
    for k in range(5):
        w = 52 * (0.86 ** k)
        h = 40
        ang = sway * (k + 1) * 3.0 + 4 * wave(t, 2.0, -k * 0.12) * (1 - up)
        xf = xf @ Rot(ang * (1 - up * 0.8))
        left = [(-w, 0), (0, 0), (0, h)]
        right = [(0, 0), (w, 0), (0, h)]
        r.fpoly(xf.pts(left), (255, 255, 255), s)
        r.fpoly(xf.pts(right), (205, 212, 228), s)
        xf = xf @ T(0, h * 0.62)
    # moustache
    r.fpoly(hx.pts([(-34, 20), (-4, 14), (-4, 24), (-28, 30)]), (240, 242, 250), s)
    r.fpoly(hx.pts([(34, 20), (4, 14), (4, 24), (28, 30)]), (215, 220, 235), s)


def upright(xf, rot=0.0):
    """transform at xf's origin with xf's scale but no rotation (props held upright)."""
    x, y = xf.ap(0, 0)
    return T(x, y) @ Rot(rot) @ Sc(xf.scale())


def draw_staff(r, xf, t, glow=1.0):
    s = xf.scale()
    r.box(xf, -5, -170, 5, 150, (130, 85, 45), sc=s)
    gx, gy = xf.ap(0, -190)
    pulse = 0.75 + 0.25 * wave(t, 1.0)
    r.glow(gx, gy, 70 * s * pulse * glow, (120, 240, 255), 140)
    gem = [(0, -222), (16, -196), (0, -168), (-16, -196)]
    r.fpoly(xf.pts([(0, -222), (16, -196), (0, -196)]), (220, 255, 255), s)
    r.fpoly(xf.pts([(0, -222), (-16, -196), (0, -196)]), (150, 240, 255), s)
    r.fpoly(xf.pts([(-16, -196), (0, -168), (0, -196)]), (60, 190, 240), s)
    r.fpoly(xf.pts([(16, -196), (0, -168), (0, -196)]), (30, 140, 220), s)
    r.line(xf.pts(gem + [gem[0]]), (20, 60, 110), 2.0, s)


def draw_avatar(r, name, P, t):
    """Blocky avatar. P from default_pose(). Returns dict of useful anchor transforms."""
    ch = CHARS[name]
    s = P["s"]
    flip = P.get("flip", 1)
    base = T(P["x"], P["y"]) @ Sc(s * P["sx"] * flip, s * P["sy"]) @ T(0, -P["lift"])
    hip_y = -118
    robe = ch.get("robe")
    anchors = {}
    # legs
    if not robe:
        for side in (-1, 1):
            a = P["legL"] if side < 0 else P["legR"]
            xf = base @ T(side * 20, hip_y) @ Rot(-a)
            r.box(xf, -17, 0, 17, 70, ch["legs"])
            r.box(xf, -16, 70, 16, 104, ch["shins"])
            r.box(xf, -19, 104, 21, 120, ch["shoe"])
    # upper body pivots at the hips
    ub = base @ T(0, hip_y) @ Rot(-P["lean"]) @ T(0, -hip_y)
    th = 124 * (1 + 0.025 * P["breath"])
    top = hip_y - th
    if robe:
        sway = 6 * wave(t, 2.0) + P.get("robe_sway", 0.0)
        c = ch["shirt"]
        for side in (-1, 1):
            r.box(base @ T(side * 26, -16), -16, 0, 16, 16, ch["shoe"])
        hem = [(-58, top), (58, top), (80 + sway, 0), (-80 + sway, 0)]
        r.prism(ub.pts(hem[:2]) + base.pts(hem[2:]), c, sc=ub.scale())
        r.fpoly(ub.pts([(0, top), (58, top)]) + base.pts([(80 + sway, 0), (8 + sway, 0)]), darkc(c, 0.15), ub.scale())
        r.poly(ub.pts(rect(-56, top + 70, 56, top + 84)), ch["sash"], outc(ch["sash"]), 2, ub.scale())
        if name == "WIZ":
            for k, (sx, sy) in enumerate(((-30, top + 120), (26, top + 160), (-14, top + 200))):
                r.poly(base.pts(star_pts(sx, sy - top - th + top + th, 8)) if False else ub.pts(star_pts(sx, sy, 8)), (255, 240, 120))
    else:
        c = ch["shirt"]
        r.box(ub, -52, top, 52, hip_y, c)
        if ch.get("hoodie"):
            r.poly(ub.pts([(-32, hip_y - 46), (32, hip_y - 46), (38, hip_y - 8), (-38, hip_y - 8)]), darkc(c, 0.12), outc(c), 2, ub.scale())
            for side in (-1, 1):
                r.line(ub.pts([(side * 10, top + 4), (side * 12, top + 44)]), (250, 250, 250), 3, ub.scale())
            r.box(ub, -40, top - 10, 40, top + 6, darkc(c, 0.18))
        else:
            r.poly(ub.pts(rect(-52, top + 30, 52, top + 40)), lightc(c, 0.25))
        if ch.get("necklace"):
            for k in range(7):
                a = math.pi * (0.15 + 0.7 * k / 6)
                x, y = -34 * math.cos(a), top + 6 + 20 * math.sin(a)
                shell = [(x - 5, y - 3), (x + 5, y - 3), (x, y + 7)]
                r.poly(ub.pts(shell), (255, 245, 225) if k != 3 else (255, 190, 200), (120, 90, 70), 1.6, ub.scale())
    # head
    hx = ub @ T(0, top - 2) @ Rot(-P["tilt"]) @ T(0, -HEAD_H / 2)
    anchors["head"] = hx
    if ch.get("beard") and P["beard_up"] > 0.5:
        draw_beard(r, hx, P, t)
    # arms
    def arm(side):
        a = P["armL"] if side < 0 else P["armR"]
        xf = ub @ T(side * 67, top + 10) @ Rot(-a)
        sleeve = ch["shirt"]
        if robe:
            r.prism(xf.pts([(-16, -8), (16, -8), (20, 92), (-20, 92)]), sleeve, sc=xf.scale())
            r.box(xf, -12, 92, 12, 114, ch["skin"])
        else:
            r.box(xf, -15, -8, 15, 62, sleeve)
            r.box(xf, -14, 62, 14, 112, ch["skin"])
        hand = xf @ T(0, 104)
        anchors["handL" if side < 0 else "handR"] = hand
        hold = P["hold_l"] if side < 0 else P["hold_r"]
        if hold:
            hold(r, hand)
    arm(-1)
    # head block
    r.box(hx, -HEAD_W / 2, -HEAD_H / 2, HEAD_W / 2, HEAD_H / 2, ch["skin"])
    if name in ("KEV", "DOM"):
        hc = ch["hair"]
        r.poly(hx.pts(rect(-48, -44, -40, 0)), hc, outc(hc), 1.6, hx.scale())
        r.poly(hx.pts(rect(40, -44, 48, 0)), hc, outc(hc), 1.6, hx.scale())
    draw_face(r, hx, P, ch, t)
    if ch.get("beard") and P["beard_up"] <= 0.5:
        draw_beard(r, hx, P, t)
    if ch.get("beard") and P["mouth"] not in ("smile", "flat", "smirk"):
        mouth_shape(r, hx, 6 * P["dir"], 34, P, ch)     # mouth stays readable over the beard
    draw_hat(r, hx, P, ch, t)
    draw_sweat(r, hx, P["sweat"], t)
    draw_steam(r, hx, P["steam"], t)
    arm(1)
    return anchors

# ----------------------------------------------------------------------------- props: snacks, critters

SNACK_KINDS = ["chips", "donut", "pizza", "cookie", "candy", "soda"]


def draw_snack(r, kind, x, y, s=1.0, rot=0.0, t=0.0):
    xf = T(x, y) @ Rot(rot) @ Sc(s)
    sc = xf.scale()
    if kind == "chips":
        c = (240, 60, 70)
        pts = [(-30, -40), (-20, -46), (-10, -40), (0, -46), (10, -40), (20, -46), (30, -40), (34, 40), (24, 46), (12, 40), (0, 46), (-12, 40), (-24, 46), (-34, 40)]
        r.prism(xf.pts([(-30, -40), (30, -40), (34, 40), (-34, 40)]), c, sc=sc)
        r.fpoly(xf.pts(pts[:7] + [(30, -32), (-30, -32)]), lightc(c, 0.2), sc)
        r.fpoly(xf.pts(star_pts(0, 4, 18, 0.55, 6)), (255, 220, 60), sc)
        r.fpoly(xf.pts(rect(-22, 26, 22, 34)), (255, 255, 255), sc)
    elif kind == "donut":
        outer = circle_pts(0, 0, 34, 30, 8, 0.39)
        r.prism(xf.pts(outer), (220, 160, 90), sc=sc)
        r.fpoly(xf.pts(circle_pts(0, -2, 28, 24, 8, 0.39)), (255, 130, 190), sc)
        r.fpoly(xf.pts(circle_pts(0, -2, 10, 8, 8, 0.39)), (120, 70, 40), sc)
        for k in range(7):
            a = k * 0.9
            cx, cy = 19 * math.cos(a), -2 + 15 * math.sin(a)
            r.poly(xf.pts(rect(cx - 3, cy - 1.5, cx + 3, cy + 1.5)), [(255, 255, 255), (80, 220, 255), (255, 230, 60)][k % 3])
    elif kind == "pizza":
        r.prism(xf.pts([(-34, -30), (34, -30), (0, 44)]), (255, 205, 80), sc=sc)
        r.fpoly(xf.pts([(-36, -38), (36, -38), (34, -28), (-34, -28)]), (205, 130, 60), sc)
        for (cx, cy) in ((-12, -14), (12, -12), (0, 12)):
            r.fpoly(xf.pts(circle_pts(cx, cy, 7, 7, 6)), (220, 50, 50), sc)
    elif kind == "cookie":
        r.prism(xf.pts(circle_pts(0, 0, 30, 30, 8, 0.2)), (215, 160, 90), sc=sc)
        for (cx, cy) in ((-10, -8), (12, -4), (-2, 12), (10, 14), (-14, 10)):
            r.poly(xf.pts(rect(cx - 3.5, cy - 3.5, cx + 3.5, cy + 3.5)), (90, 50, 30))
    elif kind == "candy":
        c = (160, 90, 255)
        r.fpoly(xf.pts([(-22, 0), (-44, -16), (-44, 16)]), lightc(c, 0.2), sc)
        r.fpoly(xf.pts([(22, 0), (44, -16), (44, 16)]), darkc(c, 0.2), sc)
        r.prism(xf.pts(circle_pts(0, 0, 24, 18, 6)), c, sc=sc)
        r.poly(xf.pts(rect(-6, -14, 6, 14)), (255, 255, 255, 160))
    elif kind == "soda":
        c = (60, 200, 90)
        r.prism(xf.pts(rect(-18, -36, 18, 36)), c, sc=sc)
        r.fpoly(xf.pts(rect(-18, -8, 18, 8)), (255, 255, 255), sc)


def draw_wrapper(r, x, y, s, rot, color):
    xf = T(x, y) @ Rot(rot) @ Sc(s)
    pts = [(-22, -8), (-8, -14), (6, -9), (22, -12), (18, 4), (24, 12), (4, 10), (-10, 14), (-24, 8)]
    r.fpoly(xf.pts(pts), color, xf.scale())
    r.fpoly(xf.pts([(-8, -14), (6, -9), (4, 10), (-10, 14)]), lightc(color, 0.25), xf.scale())


def draw_moth(r, x, y, s, t, shades=0.0, cough=0.0):
    xf = T(x, y) @ Sc(s)
    sc = xf.scale()
    flap = abs(wave(t, 0.2))
    for side in (-1, 1):
        wing = [(0, -4), (side * 46, -30 + 20 * (1 - flap)), (side * 40, 10), (side * 8, 8)]
        r.fpoly(xf.pts(wing), (190, 175, 150) if side < 0 else (160, 145, 120), sc)
        r.poly(xf.pts(circle_pts(side * 26, -6, 6, 6, 8)), (230, 220, 200))
    r.prism(xf.pts(rect(-9, -16, 9, 22)), (140, 120, 95), sc=sc)
    r.prism(xf.pts(rect(-11, -34, 11, -14)), (170, 150, 120), sc=sc)
    for side in (-1, 1):
        r.line(xf.pts([(side * 4, -34), (side * 14, -50), (side * 22, -52)]), (60, 45, 35), 2.0, sc)
    # eyes
    if shades <= 0.01:
        for side in (-1, 1):
            r.poly(xf.pts(circle_pts(side * 5, -25, 3.5, 3.5, 8)), (20, 10, 20))
    else:
        dy = (1 - ease_out(shades)) * -60
        sg = [(-15, -30 + dy), (15, -30 + dy), (15, -26 + dy), (12, -26 + dy), (12, -22 + dy), (2, -22 + dy), (2, -26 + dy),
              (-2, -26 + dy), (-2, -22 + dy), (-12, -22 + dy), (-12, -26 + dy), (-15, -26 + dy)]
        r.poly(xf.pts(sg), (10, 10, 15))
        r.poly(xf.pts(rect(-10, -26 + dy, -7, -24 + dy)), (255, 255, 255))
        r.poly(xf.pts(rect(5, -26 + dy, 8, -24 + dy)), (255, 255, 255))
    if cough > 0:
        for k in range(3):
            ph = (cough * 3 + k / 3) % 1.0
            r.poly(xf.pts(circle_pts(16 + 30 * ph, -24 - 10 * ph, 4 + 8 * ph, 4 + 8 * ph, 8)), (200, 200, 200, int(200 * (1 - ph))))


def draw_possum_tux(r, x, y, s, t):
    """thought-bubble gag: a blocky possum in a tuxedo."""
    xf = T(x, y) @ Sc(s)
    sc = xf.scale()
    r.box(xf, -30, -10, 30, 60, (30, 30, 40))                    # tux body
    r.poly(xf.pts([(-12, -10), (12, -10), (0, 40)]), (255, 255, 255))
    r.poly(xf.pts([(-12, -6), (0, 0), (-12, 6)]), (220, 30, 60))
    r.poly(xf.pts([(12, -6), (0, 0), (12, 6)]), (220, 30, 60))
    hx = xf @ T(0, -40)
    r.box(hx, -28, -24, 28, 24, (180, 180, 190))
    r.prism(hx.pts([(-6, 4), (6, 4), (0, 26)]), (240, 230, 235), sc=sc)
    r.poly(hx.pts(circle_pts(0, 26, 4, 3, 8)), (255, 120, 150))
    for side in (-1, 1):
        r.fpoly(hx.pts([(side * 18, -24), (side * 32, -40), (side * 30, -18)]), (240, 170, 180), sc)
        r.poly(hx.pts(circle_pts(side * 12, -4, 4, 4, 8)), (20, 10, 20))
    tail = [(26, 50), (60, 40 + 6 * wave(t, 0.5)), (66, 30), (30, 42)]
    r.fpoly(xf.pts(tail), (230, 170, 180), sc)


def draw_unicorn(r, x, y, s, t, P):
    """Blocky unicorn. P keys: gait (phase float), wink, offended, head_turn, mane_blow, flip."""
    flip = P.get("flip", 1)
    xf = T(x, y) @ Sc(s * flip, s)
    sc = xf.scale()
    white, shade = (250, 248, 255), (215, 205, 240)
    ph = P.get("gait", 0.0)
    rainbow = [(255, 70, 80), (255, 160, 40), (255, 230, 60), (80, 220, 110), (70, 160, 255), (170, 100, 255)]
    # tail (stepped rainbow)
    for k, c in enumerate(rainbow):
        wv = 8 * math.sin(ph * 2 * math.pi + k * 0.5)
        r.fpoly(xf.pts(rect(-150 - k * 10, -170 + k * 12 + wv, -110, -158 + k * 12 + wv)), c, sc)
    legs = [(-80, 0.0), (-50, 0.5), (55, 0.5), (85, 0.0)]
    for lx, off in legs[::2]:
        a = 22 * math.sin(2 * math.pi * (ph + off))
        lxf = xf @ T(lx, -120) @ Rot(-a)
        r.box(lxf, -13, 0, 13, 110, shade)
        r.box(lxf, -14, 104, 14, 120, (200, 170, 90))
    r.box(xf, -120, -200, 120, -110, white)
    for lx, off in legs[1::2]:
        a = 22 * math.sin(2 * math.pi * (ph + off))
        lxf = xf @ T(lx, -120) @ Rot(-a)
        r.box(lxf, -13, 0, 13, 110, white)
        r.box(lxf, -14, 104, 14, 120, (220, 190, 110))
    bob = 6 * abs(math.sin(2 * math.pi * ph))
    turn = P.get("head_turn", 0.0)
    nx = xf @ T(95, -190 - bob) @ Rot(-20 - 10 * turn)
    r.box(nx, -24, -110, 24, 0, white)
    hx = nx @ T(10, -110) @ Rot(30 + 10 * turn)
    # mane: stepped rainbow blocks blowing back
    blow = P.get("mane_blow", 1.0)
    for k, c in enumerate(rainbow):
        wv = 10 * math.sin(2 * math.pi * (t * 1.0 + k * 0.12)) * blow
        mx = nx @ T(-26 - 14 * blow, -100 + k * 18)
        r.fpoly(mx.pts(rect(-30 - 10 * blow + wv, -9, 4, 9)), c, sc)
    r.box(hx, -36, -30, 60, 26, white)
    r.box(hx, 40, -10, 78, 26, shade)                     # snout
    r.poly(hx.pts(circle_pts(66, 6, 4, 3, 8)), (150, 120, 160))
    # pyramid horn (two facets) with cone stripes
    horn_l = [(-6, -30), (14, -30), (6, -110)]
    r.fpoly(hx.pts([(-12, -30), (6, -30), (8, -140)]), (255, 225, 140), sc)
    r.fpoly(hx.pts([(6, -30), (24, -30), (8, -140)]), (225, 180, 90), sc)
    for k in range(4):
        yy = -50 - k * 22
        r.line(hx.pts([(-9 + k * 2.6, yy + 7), (21 - k * 2.6, yy - 5)]), (190, 140, 60), 2.4, sc)
    r.fpoly(hx.pts([(-14, -30), (-4, -52), (2, -30)]), shade, sc)    # ear
    # eye
    ink = (30, 20, 40)
    if P.get("wink", 0) > 0.5:
        r.line(hx.pts([(8, -8), (20, -2), (32, -8)]), ink, 3.4, sc)
    elif P.get("offended", 0) > 0.3:
        r.poly(hx.pts(circle_pts(20, -4, 9, 9, 14)), (255, 255, 255), ink, 2, sc)
        r.poly(hx.pts(circle_pts(22, -1, 4, 4, 10)), ink)
        r.poly(hx.pts([(8, -16), (34, -10), (34, -4), (8, -6)]), white)        # flat lid = side-eye
        r.line(hx.pts([(8, -6), (34, -4)]), ink, 3, sc)
        r.line(hx.pts([(8, -22), (32, -14)]), ink, 3, sc)
    else:
        r.poly(hx.pts(circle_pts(20, -4, 9, 10, 14)), (255, 255, 255), ink, 2, sc)
        r.poly(hx.pts(circle_pts(22, -3, 5, 6, 10)), ink)
        for k in range(3):
            r.line(hx.pts([(14 + k * 6, -13), (12 + k * 8, -20)]), ink, 2, sc)
    if P.get("blush", 0) > 0:
        r.poly(hx.pts(circle_pts(30, 12, 8, 5, 10)), (255, 140, 180, 160))
    return hx


def draw_owl(r, x, y, s, t, eyes_open=1.0, hoot=0.0):
    xf = T(x, y) @ Sc(s)
    sc = xf.scale()
    c = (120, 85, 60)
    r.prism(xf.pts([(-34, -60), (34, -60), (38, 30), (-38, 30)]), c, sc=sc)
    r.fpoly(xf.pts([(-20, -10), (20, -10), (24, 26), (-24, 26)]), (200, 170, 130), sc)
    for side in (-1, 1):
        r.fpoly(xf.pts([(side * 34, -60), (side * 40, -84), (side * 14, -60)]), darkc(c, 0.2), sc)
        er = 16 * (1 + 0.5 * hoot)
        if eyes_open > 0.2:
            r.poly(xf.pts(circle_pts(side * 17, -38, er, er * eyes_open, 16)), (255, 220, 60), outc(c), 2, sc)
            r.poly(xf.pts(circle_pts(side * 17, -38, 6, 6 * eyes_open, 10)), (20, 10, 10))
        else:
            r.line(xf.pts([(side * 17 - 10, -38), (side * 17 + 10, -38)]), (20, 10, 10), 3, sc)
    r.fpoly(xf.pts([(-7, -28), (7, -28), (0, -14 + 6 * hoot)]), (255, 170, 40), sc)
