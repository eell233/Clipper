"""Low-poly 2D drawing kit: camera, pen, faceted characters, props, text."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SS = 2  # supersampling factor for anti-aliased polygons

FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"


@lru_cache(maxsize=256)
def font(px):
    return ImageFont.truetype(FONT_BLACK, max(4, int(px)))


# ----------------------------------------------------------------- palette
INK = (20, 18, 28)
WHITE = (255, 255, 255)
YELLOW = (255, 214, 0)
RED = (235, 40, 50)

SKINS = [
    [(246, 204, 164), (229, 180, 136), (203, 149, 106)],
    [(214, 160, 112), (192, 137, 92), (160, 108, 70)],
    [(150, 98, 64), (128, 80, 50), (100, 62, 38)],
    [(250, 214, 180), (236, 190, 152), (210, 160, 122)],
    [(186, 126, 84), (164, 106, 68), (134, 84, 52)],
]


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ----------------------------------------------------------------- camera
class Cam:
    def __init__(self, cx=W / 2, cy=H / 2, z=1.0, rot=0.0, ox=0.0, oy=0.0):
        self.cx, self.cy, self.z, self.rot, self.ox, self.oy = cx, cy, z, rot, ox, oy


class Pen:
    """Draws world-space shapes through a camera onto a supersampled image."""

    def __init__(self, bg=(0, 0, 0)):
        self.img = Image.new("RGB", (W * SS, H * SS), bg)
        self.d = ImageDraw.Draw(self.img)
        self.cam = Cam()

    def T(self, pts):
        c = self.cam
        p = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
        x = p[:, 0] - c.cx
        y = p[:, 1] - c.cy
        if c.rot:
            cs, sn = math.cos(c.rot), math.sin(c.rot)
            x, y = x * cs - y * sn, x * sn + y * cs
        x = (x * c.z + W / 2 + c.ox) * SS
        y = (y * c.z + H / 2 + c.oy) * SS
        return list(zip(x.tolist(), y.tolist()))

    def poly(self, pts, col):
        self.d.polygon(self.T(pts), fill=col)

    def poly_ol(self, pts, col, ol=INK, w=6):
        """Polygon with a flat outline (drawn as a slightly fattened copy)."""
        p = np.asarray(pts, float)
        ctr = p.mean(axis=0)
        v = p - ctr
        n = np.linalg.norm(v, axis=1, keepdims=True) + 1e-6
        self.poly(p + v / n * w, ol)
        self.poly(p, col)

    def rect(self, x0, y0, x1, y1, col):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col)

    def ngon(self, cx, cy, r, n, col, rot=0.0, ry=None):
        ry = r if ry is None else ry
        pts = [(cx + r * math.cos(rot + 2 * math.pi * i / n),
                cy + ry * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
        self.poly(pts, col)

    def seg(self, p0, p1, w, col):
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) + 1e-6
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col)

    def text(self, s, x, y, size, col, stroke=0, stroke_col=INK, anchor="mm", scale=1.0):
        (px, py), = self.T([(x, y)])
        f = font(size * self.cam.z * SS * scale)
        sw = int(stroke * self.cam.z * SS * scale)
        self.d.text((px, py), s, font=f, fill=col, anchor=anchor,
                    stroke_width=sw, stroke_fill=stroke_col)

    def frame(self):
        return self.img.resize((W, H), Image.LANCZOS)


# ----------------------------------------------------------------- easing / motion
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def back_out(x, s=1.9):
    x = clamp(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def lerp(a, b, k):
    return a + (b - a) * k


def shake(t, amp, seed=0.0):
    if amp <= 0:
        return 0.0, 0.0
    return (amp * (math.sin(t * 61.0 + seed) * 0.6 + math.sin(t * 37.3 + 2 * seed) * 0.4),
            amp * (math.sin(t * 53.7 + 1.3 + seed) * 0.6 + math.sin(t * 29.1 + seed) * 0.4))


# ----------------------------------------------------------------- characters
class Look:
    def __init__(self, skin, hair, hair_style, shirt, pants=(44, 52, 92), shoes=(30, 30, 36),
                 glasses=False, hood=False, shirt_text=None):
        self.skin, self.hair, self.hair_style = skin, hair, hair_style
        self.shirt, self.pants, self.shoes = shirt, pants, shoes
        self.glasses, self.hood, self.shirt_text = glasses, hood, shirt_text


BRAYDEN = Look(SKINS[0], (255, 196, 0), "spiky", (255, 112, 20), hood=True)
TEACHER = Look(SKINS[1], (92, 52, 36), "bun", (140, 82, 190), pants=(60, 50, 70), glasses=True)
KIDS = [
    Look(SKINS[2], (30, 24, 26), "curly", (46, 160, 220)),
    Look(SKINS[3], (170, 90, 40), "long", (230, 70, 120)),
    Look(SKINS[4], (40, 30, 30), "short", (90, 190, 110), glasses=True),
    Look(SKINS[1], (24, 20, 22), "cap", (250, 210, 60)),
    Look(SKINS[0], (120, 70, 40), "long", (120, 110, 230)),
    Look(SKINS[2], (20, 18, 20), "short", (240, 120, 70)),
    Look(SKINS[3], (230, 180, 70), "bob", (60, 200, 190)),
]

# head outline relative to head centre (unit = px at scale 1); jagged jaw = low-poly
HEAD = [(-58, -62), (-12, -80), (36, -74), (64, -40), (66, 4), (52, 46), (22, 74), (-18, 74),
        (-50, 48), (-66, 6), (-68, -30)]
FACET_C = (8, -6)


def _rot(pts, a, ox=0.0, oy=0.0):
    cs, sn = math.cos(a), math.sin(a)
    return [(ox + x * cs - y * sn, oy + x * sn + y * cs) for x, y in pts]


def draw_head(P, x, y, s, lk, mouth="flat", eyes="normal", look=(0.0, 0.0), tilt=0.0,
              brow=0.0, blush=False):
    """Faceted head centred at (x, y). mouth: grin|flat|open|frown|laugh|smirk|talk.
    eyes: normal|half|closed|wide|down. look: pupil offset (-1..1). brow: -1 angry .. +1 raised."""
    def tf(pts):
        return _rot([(px * s, py * s) for px, py in pts], tilt, x, y)

    sk = lk.skin
    # back hair (behind head)
    hc, hd = lk.hair, shade(lk.hair, 0.78)
    if lk.hair_style == "long":
        P.poly(tf([(-74, -50), (74, -50), (84, 70), (40, 96), (-40, 96), (-84, 70)]), hd)
    if lk.hair_style == "bun":
        P.poly(tf([(-30, -118), (0, -136), (30, -118), (26, -88), (-26, -88)]), hd)
    if lk.hair_style == "curly":
        for i in range(9):
            a = math.pi + i * math.pi / 8
            P.poly(tf([(60 * math.cos(a), 60 * math.sin(a) - 22),
                       (88 * math.cos(a - 0.2), 88 * math.sin(a - 0.2) - 26),
                       (88 * math.cos(a + 0.2), 88 * math.sin(a + 0.2) - 26)]), hc if i % 2 else hd)
    if lk.hood:  # hood collar folded behind the neck (kept low so it doesn't read as hair)
        P.poly(tf([(-80, 60), (-50, 30), (50, 30), (80, 60), (60, 96), (-60, 96)]), shade(lk.shirt, 0.72))
    # ears
    P.poly(tf([(-66, -14), (-84, -4), (-80, 24), (-64, 22)]), sk[1])
    P.poly(tf([(66, -14), (84, -4), (80, 24), (64, 22)]), sk[2])
    # faceted face: triangle fan from an off-centre point, light on the left, shadow on the right
    n = len(HEAD)
    for i in range(n):
        a, b = HEAD[i], HEAD[(i + 1) % n]
        mx = (a[0] + b[0]) / 2
        tone = sk[0] if mx < -20 else sk[1] if mx < 30 else sk[2]
        if i in (0, 1) and mx < 20:
            tone = sk[0]
        P.poly(tf([FACET_C, a, b]), tone)
    # nose shadow triangle
    P.poly(tf([(6, -8), (20, 22), (2, 24)]), sk[2])
    # blush
    if blush:
        P.poly(tf([(-50, 14), (-30, 10), (-34, 24)]), (240, 120, 120))
        P.poly(tf([(50, 14), (30, 10), (34, 24)]), (230, 110, 110))
    # eyes
    for side in (-1, 1):
        ex, ey = side * 27, -18
        if eyes == "closed":
            P.poly(tf([(ex - 14, ey + 4), (ex, ey - 8), (ex + 14, ey + 4), (ex + 11, ey + 8), (ex, ey - 2),
                       (ex - 11, ey + 8)]), INK)
            continue
        r = 16 if eyes == "wide" else 13
        P.poly(tf([(ex - r, ey), (ex - r * 0.5, ey - r * 0.85), (ex + r * 0.5, ey - r * 0.85),
                   (ex + r, ey), (ex + r * 0.5, ey + r * 0.85), (ex - r * 0.5, ey + r * 0.85)]), WHITE)
        lx, ly = look
        if eyes == "down":
            ly = 0.8
        pr = 7.5 if eyes != "wide" else 6
        px, py = ex + lx * 6, ey + ly * 5
        P.poly(tf([(px - pr, py), (px, py - pr), (px + pr, py), (px, py + pr)]), INK)
        if eyes in ("half", "down"):  # heavy tired lids
            P.poly(tf([(ex - r - 2, ey - r - 2), (ex + r + 2, ey - r - 2), (ex + r + 2, ey + 1),
                       (ex - r - 2, ey + 1)]), sk[1] if side < 0 else sk[2])
            P.poly(tf([(ex - r - 2, ey - 1), (ex + r + 2, ey - 1), (ex + r + 2, ey + 3), (ex - r - 2, ey + 3)]),
                   INK)
    # brows
    for side in (-1, 1):
        by = -42 - 8 * brow          # raised brows sit higher
        inner_dy = -8 * brow         # angry (<0) pulls inner ends down
        ix, ox_ = side * 11, side * 44
        P.poly(tf([(ix, by - inner_dy * -1), (ox_, by), (ox_, by + 7), (ix, by + 7 - inner_dy * -1)]),
               shade(hc, 0.55))
    if lk.glasses:
        for side in (-1, 1):
            ex = side * 27
            P.poly(tf([(ex - 20, -32), (ex + 20, -32), (ex + 20, -4), (ex - 20, -4)]), INK)
            P.poly(tf([(ex - 16, -28), (ex + 16, -28), (ex + 16, -8), (ex - 16, -8)]), (200, 230, 255))
            # re-draw pupil inside lens
            if eyes not in ("closed",):
                lx, ly = look
                if eyes == "down":
                    ly = 0.8
                P.poly(tf([(ex - 6 + lx * 5, -18 + ly * 4), (ex + lx * 5, -24 + ly * 4), (ex + 6 + lx * 5, -18 + ly * 4),
                           (ex + lx * 5, -12 + ly * 4)]), INK)
                if eyes in ("half", "down"):
                    P.poly(tf([(ex - 16, -28), (ex + 16, -28), (ex + 16, -18), (ex - 16, -18)]), (160, 190, 215))
        P.poly(tf([(-7, -20), (7, -20), (7, -16), (-7, -16)]), INK)
    # mouth
    my = 40
    MR = (150, 30, 50)
    if mouth == "grin":
        P.poly(tf([(-40, my - 10), (40, my - 14), (30, my + 12), (6, my + 22), (-24, my + 14)]), MR)
        P.poly(tf([(-36, my - 9), (37, my - 13), (33, my - 3), (-32, my)]), WHITE)
    elif mouth == "laugh":
        P.poly(tf([(-38, my - 14), (38, my - 14), (28, my + 22), (0, my + 32), (-28, my + 22)]), MR)
        P.poly(tf([(-34, my - 13), (34, my - 13), (31, my - 4), (-31, my - 4)]), WHITE)
        P.poly(tf([(-14, my + 18), (14, my + 18), (0, my + 28)]), (230, 90, 110))
    elif mouth == "open":
        P.poly(tf([(-16, my - 6), (0, my - 14), (16, my - 6), (14, my + 14), (-14, my + 14)]), MR)
    elif mouth == "talk":
        P.poly(tf([(-24, my - 8), (24, my - 8), (16, my + 10), (-16, my + 10)]), MR)
    elif mouth == "frown":
        P.poly(tf([(-24, my + 8), (0, my - 2), (24, my + 8), (24, my + 13), (0, my + 4), (-24, my + 13)]), INK)
    elif mouth == "smirk":
        P.poly(tf([(-22, my + 4), (24, my - 6), (26, my - 1), (-20, my + 9)]), INK)
    else:  # flat
        P.poly(tf([(-22, my), (22, my), (22, my + 6), (-22, my + 6)]), INK)
    # front hair
    if lk.hair_style == "spiky":
        spikes = [(-74, -20), (-80, -78), (-44, -70), (-34, -128), (-6, -82), (14, -136), (30, -80),
                  (66, -116), (60, -64), (88, -54), (70, -24), (40, -52), (-20, -50), (-50, -40)]
        P.poly(tf(spikes), hc)
        P.poly(tf([(-6, -82), (14, -136), (30, -80), (10, -62)]), hd)
        P.poly(tf([(-80, -78), (-44, -70), (-60, -40)]), hd)
        P.poly(tf([(60, -64), (88, -54), (70, -24)]), hd)
    elif lk.hair_style in ("short", "curly"):
        P.poly(tf([(-70, -26), (-62, -70), (-16, -92), (40, -86), (70, -50), (68, -26), (36, -56), (-30, -54)]), hc)
        P.poly(tf([(-16, -92), (40, -86), (12, -62)]), hd)
    elif lk.hair_style == "cap":
        P.poly(tf([(-70, -30), (-60, -76), (0, -100), (60, -76), (70, -30)]), (220, 40, 60))
        P.poly(tf([(-70, -30), (70, -30), (120, -20), (110, -10), (-70, -18)]), (180, 30, 50))
    elif lk.hair_style in ("long", "bob", "bun"):
        P.poly(tf([(-74, 10), (-70, -60), (-20, -92), (40, -88), (74, -56), (76, 10), (58, -36), (10, -60),
                   (-40, -50), (-58, -20)]), hc)
        P.poly(tf([(-20, -92), (40, -88), (10, -60)]), hd)
        if lk.hair_style == "bob":
            P.poly(tf([(-80, 0), (-60, 40), (-50, 0)]), hd)
            P.poly(tf([(80, 0), (60, 40), (50, 0)]), hd)


def draw_person(P, x, y, s, lk, mouth="flat", eyes="normal", look=(0, 0), walk=None, arms="down",
                tilt=0.0, seated=False, bob=0.0, brow=0.0, blush=False, lean=0.0):
    """Standing (or seated) blocky person with feet at (x, y). Height ~ 560*s."""
    y = y - bob * s
    def p(px, py):
        return (x + (px + lean * (-py) * 0.15) * s, y + py * s)

    sh, shd = lk.shirt, shade(lk.shirt, 0.78)
    sk = lk.skin
    ph = 0.0 if walk is None else walk
    swing = math.sin(ph) * 34 if walk is not None else 0
    # legs
    if not seated:
        for side, sw in ((-1, swing), (1, -swing)):
            hip = p(side * 26, -210)
            foot = p(side * 26 + sw, 0)
            P.seg(hip, foot, 40 * s, lk.pants if side < 0 else shade(lk.pants, 0.8))
            fx, fy = foot
            P.poly([(fx - 24 * s, fy - 6 * s), (fx + 34 * s, fy - 6 * s), (fx + 30 * s, fy + 10 * s),
                    (fx - 24 * s, fy + 10 * s)], lk.shoes)
    # torso (blocky trapezoid, two-tone facets)
    tl, tr = p(-80, -380), p(80, -380)
    bl, br = p(-66, -196), p(66, -196)
    P.poly([tl, tr, br, bl], sh)
    P.poly([p(10, -380), tr, br, p(20, -196)], shd)
    P.poly([tl, p(-30, -380), p(-66, -300)], shade(sh, 1.12))
    if lk.hood:
        P.poly([p(-40, -250), p(40, -250), p(34, -205), p(-34, -205)], shd)  # pocket
        P.seg(p(-14, -378), p(-18, -320), 6 * s, WHITE)
        P.seg(p(14, -378), p(18, -320), 6 * s, WHITE)
    if lk.shirt_text:
        P.text(lk.shirt_text, x, y - 300 * s, 34 * s, WHITE, stroke=5 * s)
    # arms
    def arm(side, ang_shoulder, ang_elbow):
        sx, sy = side * 78, -366
        ex_ = sx + math.sin(ang_shoulder) * 92 * side
        ey_ = sy + math.cos(ang_shoulder) * 92
        hx = ex_ + math.sin(ang_shoulder + ang_elbow) * 86 * side
        hy = ey_ + math.cos(ang_shoulder + ang_elbow) * 86
        col = sh if side < 0 else shd
        P.seg(p(sx, sy), p(ex_, ey_), 36 * s, col)
        P.seg(p(ex_, ey_), p(hx, hy), 32 * s, col)
        hxw, hyw = p(hx, hy)
        P.ngon(hxw, hyw, 19 * s, 6, sk[1] if side < 0 else sk[2])

    if arms == "down":
        arm(-1, 0.12 + swing * 0.006, 0.1)
        arm(1, 0.12 - swing * 0.006, 0.1)
    elif arms == "up":  # both arms raised (celebrate / laugh)
        arm(-1, 2.6, 0.3)
        arm(1, 2.6, 0.3)
    elif arms == "point":
        arm(-1, 0.12, 0.1)
        arm(1, 1.75, 0.0)
    elif arms == "wave":
        arm(-1, 0.12, 0.1)
        arm(1, 2.5 + 0.25 * math.sin(bob * 0.3), -0.6)
    elif arms == "flex":
        arm(-1, 1.6, 1.7)
        arm(1, 1.6, 1.7)
    elif arms == "desk":  # forearms resting on the desk in front of the body
        arm(-1, 0.22, -1.25)
        arm(1, 0.22, -1.25)
    elif arms == "belly":
        arm(-1, 0.5, 1.6)
        arm(1, 0.5, 1.6)
    # neck + head
    P.rect(x - 20 * s, y - 410 * s, x + 20 * s, y - 376 * s, sk[1])
    hx, hy = p(0, -470)
    draw_head(P, hx, hy, s, lk, mouth=mouth, eyes=eyes, look=look, tilt=tilt, brow=brow, blush=blush)


# ----------------------------------------------------------------- props
def bubble(P, x, y, text, size=64, tail=(0, 1), col=WHITE, txt=INK, scale=1.0, pad=36, wobble=0.0):
    """Low-poly speech bubble centred at (x, y); tail points toward tail direction."""
    if scale <= 0.01:
        return
    f = font(size)
    bw = f.getlength(text) + pad * 2
    bh = size * 1.25 + pad * 1.2
    bw, bh = bw * scale, bh * scale
    pts = []
    for i in range(10):
        a = 2 * math.pi * i / 10 + 0.31
        pts.append((x + math.cos(a) * bw * 0.6 * (1 + 0.04 * math.sin(i * 7 + wobble)),
                    y + math.sin(a) * bh * 0.62))
    tx, ty = tail
    tip = (x + tx * bw * 0.45, y + ty * bh * 1.05)
    base = [(x + tx * bw * 0.18 - 26 * scale, y + bh * 0.4 * (1 if ty > 0 else -1)),
            (x + tx * bw * 0.18 + 26 * scale, y + bh * 0.4 * (1 if ty > 0 else -1))]
    P.poly_ol([base[0], tip, base[1]], col, w=7)
    P.poly_ol(pts, col, w=7)
    P.poly([base[0], tip, base[1]], col)
    P.text(text, x, y, size, txt, scale=scale)


def burst_bg(P, cx, cy, ang, cols, n=18, R=3000):
    for i in range(n):
        a0 = ang + 2 * math.pi * i / n
        a1 = ang + 2 * math.pi * (i + 1) / n
        P.poly([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)),
                (cx + R * math.cos(a1), cy + R * math.sin(a1))], cols[i % len(cols)])


def tri_floor(P, x0, x1, y0, y1, c1, c2, cell=120):
    P.rect(x0, y0, x1, y1, c1)
    j = 0
    yy = y0
    while yy < y1:
        xx = x0 + (j % 2) * cell / 2 - cell
        while xx < x1:
            P.poly([(xx, yy), (xx + cell, yy), (xx + cell / 2, yy + cell * 0.6)], c2)
            xx += cell
        yy += cell * 0.6
        j += 1


def desk(P, x, y, w=260, col=(176, 116, 64)):
    """Desk front block with top surface; (x, y) = top-centre."""
    P.poly([(x - w / 2 - 14, y - 22), (x + w / 2 + 14, y - 22), (x + w / 2, y), (x - w / 2, y)], shade(col, 1.15))
    P.rect(x - w / 2, y, x + w / 2, y + 120, col)
    P.poly([(x + w / 2 - 50, y), (x + w / 2, y), (x + w / 2, y + 120), (x + w / 2 - 80, y + 120)], shade(col, 0.85))
    P.rect(x - w / 2 + 10, y + 120, x - w / 2 + 30, y + 200, shade(col, 0.6))
    P.rect(x + w / 2 - 30, y + 120, x + w / 2 - 10, y + 200, shade(col, 0.6))


def clock(P, x, y, r, t):
    P.ngon(x, y, r + 10, 8, INK, rot=math.pi / 8)
    P.ngon(x, y, r, 8, WHITE, rot=math.pi / 8)
    a1 = t * 0.25 - math.pi / 2
    a2 = t * 3.0 - math.pi / 2
    P.seg((x, y), (x + math.cos(a1) * r * 0.5, y + math.sin(a1) * r * 0.5), 10, INK)
    P.seg((x, y), (x + math.cos(a2) * r * 0.8, y + math.sin(a2) * r * 0.8), 6, RED)
