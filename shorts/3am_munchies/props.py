"""Paper props: food, bottles, plate, knife, phone, sandwich stack, particles."""
import math

import numpy as np

from paper import C, shade, rot, rng, rrect_pts, ellipse_pts, clamp

CRUST = C("#b8743d")
BREAD = C("#f2d7a2")
CHEESE = C("#f3c544")
CHEESE_D = C("#d9a52c")
MEAT = C("#d8737c")
MEAT_L = C("#f0a3a6")
MAC = C("#f0a02e")
MAC_L = C("#ffc85a")
CHIP = C("#e9b94a")
CHIP_D = C("#c8902c")
BAG = C("#d9474f")
BAG_L = C("#f6d36b")
PLATE = C("#eef0f6")
PLATE_D = C("#c9cede")
STEEL = C("#c9d3e3")
WOOD = C("#a3693f")
WOOD_D = C("#7d4c2c")
PHONE = C("#1d1a2b")
KETCH = C("#d63c37")
MUST = C("#f0c43a")
SAUCE = C("#5fb36e")


def T(x, y, k, ang, pts):
    p = np.asarray(pts, float) * k
    if ang:
        p = rot(p, ang)
    return p + [x, y]


def bread_slice(cv, n, x, y, k=1.0, ang=0.0):
    out = [(-52, 46), (52, 46), (54, -18), (44, -44), (22, -56), (0, -54), (-22, -56), (-44, -44), (-54, -18)]
    cv.poly(n + "cr", T(x, y, k, ang, out), CRUST, seg=0)
    inn = [(a * 0.82, b * 0.8 + 2) for a, b in out]
    cv.poly(n + "in", T(x, y, k, ang, inn), BREAD, rim=False, seg=0)


def cheese(cv, n, x, y, k=1.0, ang=0.0):
    cv.poly(n + "c", T(x, y, k, ang, [(-48, -46), (48, -46), (50, 48), (-50, 46)]), CHEESE)
    for i, (hx, hy, r) in enumerate(((-20, -16, 9), (18, 6, 12), (-12, 26, 7), (28, -26, 6))):
        q = T(x, y, k, ang, [(hx, hy)])[0]
        cv.ellipse(n + "h%d" % i, q[0], q[1], r * k, r * k * 0.85, CHEESE_D, rim=False)


def meat(cv, n, x, y, k=1.0, ang=0.0):
    pts = [(math.cos(t) * (56 + 5 * math.sin(t * 7)), math.sin(t) * (42 + 4 * math.sin(t * 6))) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    cv.poly(n + "m", T(x, y, k, ang, pts), MEAT, seg=0)
    cv.line(n + "ml", T(x, y, k, ang, [(-30, -10), (-6, 4), (24, -6)]), 4 * k, MEAT_L)


def mac_box(cv, n, x, y, k=1.0, ang=0.0):
    cv.poly(n + "b", T(x, y, k, ang, rrect_pts(-50, -30, 50, 36, 10)), C("#dfeaf2", 235))
    cv.poly(n + "f", T(x, y, k, ang, rrect_pts(-44, -14, 44, 30, 8)), MAC, rim=False)
    cv.poly(n + "l", T(x, y, k, ang, rrect_pts(-54, -40, 54, -26, 6)), C("#5aa0d8"))
    for i in range(5):
        q = T(x, y, k, ang, [(-30 + i * 15, 0 + (i % 2) * 10)])[0]
        cv.ellipse(n + "n%d" % i, q[0], q[1], 6 * k, 4 * k, MAC_L, rim=False)


def chips_bag(cv, n, x, y, k=1.0, ang=0.0):
    cv.poly(n + "b", T(x, y, k, ang, [(-40, -62), (40, -62), (46, -54), (42, 58), (46, 66), (-46, 66), (-42, 58), (-46, -54)]), BAG)
    cv.poly(n + "z", T(x, y, k, ang, [(-40, -62), (40, -62), (40, -50), (-40, -50)]), shade(BAG, 0.75), rim=False)
    cv.ellipse(n + "lab", *T(x, y, k, ang, [(0, 2)])[0], 30 * k, 24 * k, BAG_L, ang=ang, rim=False)
    q = T(x, y, k, ang, [(0, 2)])[0]
    cv.poly(n + "chp", T(q[0], q[1], k, ang, [(-14, 8), (0, -12), (16, 6)]), CHIP, rim=False, seg=0)


def bottle(cv, n, x, y, k=1.0, ang=0.0, col=KETCH, cap=C("#f4f0e8")):
    cv.poly(n + "bd", T(x, y, k, ang, rrect_pts(-20, -26, 20, 44, 12)), col)
    cv.poly(n + "nk", T(x, y, k, ang, [(-12, -26), (12, -26), (7, -40), (-7, -40)]), col, rim=False, seg=0)
    cv.poly(n + "cp", T(x, y, k, ang, rrect_pts(-8, -52, 8, -38, 3)), cap, seg=0)
    cv.poly(n + "lb", T(x, y, k, ang, rrect_pts(-20, -4, 20, 22, 2)), C("#f7efe0"), rim=False)
    cv.line(n + "lbl", T(x, y, k, ang, [(-10, 9), (10, 9)]), 3 * k, shade(col, 0.8))


def plate(cv, n, x, y, k=1.0):
    cv.ellipse(n + "p", x, y, 150 * k, 26 * k, PLATE)
    cv.ellipse(n + "pi", x, y - 3 * k, 112 * k, 15 * k, PLATE_D, rim=False)


def knife(cv, n, x, y, k=1.0, ang=0.0):
    cv.poly(n + "bl", T(x, y, k, ang, [(-4, -10), (70, -8), (88, 0), (70, 6), (-4, 8)]), STEEL)
    cv.poly(n + "hd", T(x, y, k, ang, rrect_pts(-48, -9, -2, 9, 4)), WOOD_D)


def phone(cv, emis, n, x, y, k=1.0, ang=0.0, glow=1.0):
    cv.poly(n + "ph", T(x, y, k, ang, rrect_pts(-26, -44, 26, 44, 8)), PHONE)
    if glow > 0:
        emis.poly(n + "scr", T(x, y, k, ang, rrect_pts(-21, -38, 21, 38, 5)), C("#bfe2ff", int(255 * glow)), rim=False)


def loaf(cv, n, x, y, k=1.0):
    cv.poly(n + "l", [(x - 70 * k, y), (x + 70 * k, y), (x + 74 * k, y - 50 * k), (x + 40 * k, y - 76 * k), (x - 40 * k, y - 76 * k), (x - 74 * k, y - 50 * k)], CRUST)
    cv.poly(n + "bagl", [(x - 80 * k, y + 2), (x - 60 * k, y + 2), (x - 60 * k, y - 80 * k), (x - 80 * k, y - 70 * k)], C("#e8eef6", 200), rim=False)


# ------------------------------------------------------------------ sandwich stack (front view)
LAYERS = [  # name, thickness
    ("bread", 44), ("cheese", 20), ("meat", 38), ("mac", 64), ("chips", 42), ("top", 74)]


def stack_layer(cv, n, kind, x, ybot, k=1.0, w=118):
    """draw one slab whose bottom sits at ybot; returns its top y"""
    th = dict(LAYERS)[kind] * k
    yt = ybot - th
    W = w * k
    if kind == "bread":
        cv.poly(n, rrect_pts(x - W, yt, x + W, ybot, 10 * k), CRUST)
        cv.poly(n + "i", rrect_pts(x - W + 8 * k, yt + 5 * k, x + W - 8 * k, ybot - 6 * k, 6 * k), BREAD, rim=False)
    elif kind == "cheese":
        cv.poly(n, [(x - W - 6 * k, yt), (x + W + 6 * k, yt), (x + W + 10 * k, ybot), (x + W - 6 * k, ybot + 22 * k),
                    (x + W - 24 * k, ybot), (x - W + 30 * k, ybot), (x - W + 4 * k, ybot + 26 * k), (x - W - 10 * k, ybot)], CHEESE, seg=0)
    elif kind == "meat":
        pts = [(x - W - 10 * k + i * (2 * W + 20 * k) / 10, yt + (4 if i % 2 else -2) * k) for i in range(11)]
        pts += [(x + W + 12 * k - i * (2 * W + 24 * k) / 10, ybot + (6 if i % 2 else 0) * k) for i in range(11)]
        cv.poly(n, pts, MEAT, seg=0)
        cv.line(n + "l", [(x - W * 0.6, yt + th * 0.5), (x + W * 0.5, yt + th * 0.45)], 3 * k, MEAT_L)
    elif kind == "mac":
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((x - W - 4 * k + t * (2 * W + 8 * k), yt - (8 * k if i % 2 else 0)))
        pts += [(x + W + 8 * k, ybot), (x - W - 8 * k, ybot)]
        cv.poly(n, pts, MAC, seg=0)
        r = rng(77)
        for i in range(9):
            q = (x - W * 0.85 + i * W * 0.21, yt + th * (0.3 + 0.4 * r.random()))
            cv.ellipse(n + "n%d" % i, q[0], q[1], 9 * k, 5 * k, MAC_L, rim=False, ang=r.uniform(-1, 1))
    elif kind == "chips":
        r = rng(55)
        for i in range(9):
            cx = x - W + i * W * 0.25
            cy = ybot - th * 0.5 + r.uniform(-6, 6) * k
            a = r.uniform(-0.6, 0.6)
            pts = [(cx + math.cos(a + j * 2.1) * 30 * k, cy + math.sin(a + j * 2.1) * 18 * k) for j in range(3)]
            cv.poly(n + "c%d" % i, pts, CHIP if i % 3 else CHIP_D, seg=0, rim=(i % 2 == 0))
    elif kind == "top":
        pts = [(x - W - 4 * k, ybot), (x + W + 4 * k, ybot), (x + W, yt + 20 * k), (x + W * 0.6, yt + 2 * k),
               (x, yt - 4 * k), (x - W * 0.6, yt + 2 * k), (x - W, yt + 20 * k)]
        cv.poly(n, pts, CRUST, seg=12)
        cv.line(n + "hl", [(x - W * 0.5, yt + 12 * k), (x, yt + 6 * k), (x + W * 0.4, yt + 10 * k)], 5 * k, C("#d39a5c"))
        for i in range(5):
            cv.ellipse(n + "sd%d" % i, x - W * 0.6 + i * W * 0.3, yt + (14 + (i % 2) * 8) * k, 3 * k, 2 * k, C("#f6e7c4"), rim=False)
    return yt


def stack_top(kinds, ybot, k=1.0):
    y = ybot
    d = dict(LAYERS)
    for kd in kinds:
        y -= d[kd] * k
    return y


# ------------------------------------------------------------------ particles
def burst(cv, n, x, y, age, count=14, speed=16.0, cols=None, grav=0.0, size=10, life=16, seed=0, spread=(0, 2 * math.pi)):
    """paper bits flying out from (x,y); age in frames"""
    if age < 0 or age > life:
        return
    r = rng(seed + 991)
    cols = cols or [C("#f3e6c8"), C("#e9d6ae"), C("#fff6e2")]
    fade = 1 - (age / life) ** 2
    for i in range(count):
        a = r.uniform(*spread)
        v = speed * r.uniform(0.5, 1.2)
        dist = v * (1 - math.exp(-age / 5.0)) * 5
        px = x + math.cos(a) * dist
        py = y + math.sin(a) * dist + grav * age * age * 0.5
        sz = size * r.uniform(0.6, 1.3) * (0.4 + 0.6 * fade)
        spin = r.uniform(-0.4, 0.4) * age + r.uniform(0, 6)
        col = cols[i % len(cols)]
        col = (col[0], col[1], col[2], int(255 * clamp(fade * 1.3)))
        pts = [(px + math.cos(spin + j * math.pi / 2) * sz * (1 if j % 2 else 0.6), py + math.sin(spin + j * math.pi / 2) * sz * (1 if j % 2 else 0.6)) for j in range(4)]
        cv.poly(n + "%d" % i, pts, col, rim=False, seg=0, cut=0.3, jit=0.8)


def sparkle(cv, n, x, y, r, col=C("#fff7d6")):
    pts = []
    for j in range(8):
        rr = r if j % 2 == 0 else r * 0.28
        a = j * math.pi / 4 - math.pi / 2
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    cv.poly(n, pts, col, rim=False, seg=0, cut=0.2, jit=0.6)
