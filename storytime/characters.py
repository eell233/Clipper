"""The three original characters plus small props, drawn procedurally.

All characters use local coordinates with the origin between their feet (y grows downward, so the
body lives at negative y). Draw them with c.push(x, y, sx, sy) for placement, flipping and
squash-and-stretch.
"""
import math
import numpy as np
from engine import (INK, ellipse_pts, arc_pts, smooth, quad_pts, star_pts, heart_pts, rrect_pts,
                    lerp, clamp, wob)

# palette ------------------------------------------------------------------------
ME_SKIN = (242, 208, 182)
ME_SKIN_D = (220, 178, 150)
ME_HAIR = (64, 48, 32)
ME_HAIR_SHINE = (128, 112, 84)
HOODIE = (138, 146, 120)
HOODIE_D = (112, 120, 96)
JEANS = (88, 108, 150)
ACNE = (222, 64, 64)
ACNE_HI = (255, 150, 140)

CHAD_SKIN = (226, 174, 128)
CHAD_SKIN_D = (196, 142, 100)
CHAD_HAIR = (246, 200, 84)
CHAD_HAIR_HI = (255, 236, 160)
SHIRT = (236, 244, 255)
SHIRT_D = (196, 210, 232)
CHINOS = (198, 170, 122)
AURA = (255, 226, 140)

GIRL_SKIN = (156, 102, 74)
GIRL_SKIN_D = (128, 80, 58)
GIRL_HAIR = (44, 30, 34)
JACKET = (236, 178, 58)
JACKET_D = (204, 146, 36)
TEE = (250, 250, 246)
WIDE_JEANS = (158, 190, 228)
SCRUNCHIE = (255, 112, 80)
LIPS = (204, 92, 104)

WHITE = (255, 255, 255)
BLUSH = (255, 140, 150)


def _arm_path(S, Hd, bend=0.25, n=18):
    S, Hd = np.asarray(S, float), np.asarray(Hd, float)
    mid = (S + Hd) / 2
    d = Hd - S
    perp = np.array([-d[1], d[0]])
    ctrl = mid + perp * bend
    return quad_pts(S, ctrl, Hd, n)


def _eye(c, x, y, rx, ry, look=(0, 0), lid=0.0, pupil=5.5, sparkle=False, w=4.5, lid_col=None,
         closed=False, x_eye=False, wide=False):
    if closed:
        c.line(arc_pts(x, y, rx, ry * 0.6, 0.15 * math.pi, 0.85 * math.pi, 10), INK, 5)
        return
    if x_eye:
        c.line([(x - rx * .7, y - ry * .7), (x + rx * .7, y + ry * .7)], INK, 5)
        c.line([(x - rx * .7, y + ry * .7), (x + rx * .7, y - ry * .7)], INK, 5)
        return
    c.ellipse(x, y, rx, ry, WHITE, w)
    px, py = x + look[0] * rx * 0.45, y + look[1] * ry * 0.4
    pr = pupil * (0.6 if wide else 1.0)
    if sparkle:
        c.dot(px, py, pupil * 1.7, INK)
        c.dot(px - pupil * 0.6, py - pupil * 0.7, pupil * 0.7, WHITE)
        c.dot(px + pupil * 0.6, py + pupil * 0.5, pupil * 0.35, WHITE)
    else:
        c.dot(px, py, pr, INK)
    if lid > 0 and lid_col is not None:
        top = y - ry
        yy = top + 2 * ry * lid
        pts = list(arc_pts(x, y, rx + 1, ry + 1, math.pi, 2 * math.pi, 14))
        pts = [(px_, min(py_, yy)) for px_, py_ in pts]
        pts += [(x + rx + 1, yy), (x - rx - 1, yy)]
        c.poly(pts, lid_col, 0)
        c.line([(x - rx - 2, yy), (x + rx + 2, yy)], INK, 4.5)


# ================================================================== ME (the sub 5)
ACNE_SPOTS = [(-50, 22), (-40, 36), (-58, 38), (-32, 28), (50, 26), (60, 16), (44, 40), (58, 40),
              (-12, -58), (16, -64), (34, -52), (-34, -48)]


def draw_me(c, pose=None):
    p = dict(t=0.0, expr="meh", look=(0.3, 0.1), lh=None, rh=None, hair=0.0, walk=None, sit=False,
             blush=0.0, tear=0.0, lid=0.42, headtilt=0.0, mouth_open=0.0, twitch=0.0, legs=True,
             flat=False)
    if pose:
        p.update(pose)
    t = p["t"]
    breath = math.sin(t * 2 * math.pi * 0.5) * 3

    # ---- legs
    hipL, hipR = (-26, -168), (22, -168)
    if p["sit"]:
        kneeL, kneeR = (40, -150), (80, -150)
        ankL, ankR = (36, -20), (80, -20)
        c.limb(quad_pts(hipL, (-10, -150), kneeL, 8).tolist() + [list(ankL)], JEANS, 28)
        c.limb(quad_pts(hipR, (30, -150), kneeR, 8).tolist() + [list(ankR)], JEANS, 28)
        feet = [ankL, ankR]
    elif p["legs"]:
        ph = p["walk"]
        sw = 0 if ph is None else math.sin(ph)
        lift = 0 if ph is None else max(0, math.cos(ph))
        lift2 = 0 if ph is None else max(0, -math.cos(ph))
        ankL = (-28 + sw * 38, -16 - lift2 * 14)
        ankR = (24 - sw * 38, -16 - lift * 14)
        c.limb([hipL, ((hipL[0] + ankL[0]) / 2 - 6, -92), ankL], JEANS, 30)
        c.limb([hipR, ((hipR[0] + ankR[0]) / 2 + 6, -92), ankR], JEANS, 30)
        feet = [ankL, ankR]
    else:
        feet = []
    for fx, fy in feet:
        c.poly(rrect_pts(fx - 18, fy - 12, fx + 38, fy + 14, 12), (226, 222, 214), 6)
        c.line([(fx - 14, fy + 6), (fx + 34, fy + 6)], (170, 160, 150), 3, cap=False)

    # ---- hood (behind the head)
    c.ellipse(14, -352, 82, 34, HOODIE_D, 6)

    # ---- body (oversized hoodie, slumped)
    b = breath
    body = smooth([(-66, -340 + b), (0, -356 + b), (74, -338 + b), (104, -296), (114, -200),
                   (110, -150), (0, -138), (-104, -150), (-112, -210), (-100, -296)], True, 7)
    c.poly(body, HOODIE, 7)
    c.line(smooth([(-58, -232), (-50, -168), (60, -168), (66, -232)], False, 6), HOODIE_D, 5, cap=False)
    c.line([(-56, -232), (66, -232)], HOODIE_D, 5)
    c.line([(-6, -346 + b), (-12, -288)], (240, 240, 230), 4)
    c.line([(32, -346 + b), (38, -290)], (240, 240, 230), 4)

    # ---- arms (sleeves pushed up, noodle forearms)
    shL, shR = (-82, -318 + b), (92, -316 + b)
    lh = p["lh"] if p["lh"] is not None else (-104 + wob(t, .5) * 3, -182)
    rh = p["rh"] if p["rh"] is not None else (112 - wob(t, .5) * 3, -180)
    for sh, hd, bend in ((shL, lh, -0.22), (shR, rh, 0.22)):
        path = _arm_path(sh, hd, bend)
        c.limb(path, ME_SKIN, 10, 5)
        c.limb(path[:9], HOODIE, 30, 6)
        c.ellipse(hd[0], hd[1], 13, 13, ME_SKIN, 5)

    # ---- head
    tilt = p["headtilt"]
    c.push(26, -452, 1, 1, tilt)
    c.push(0, 0)
    _me_head(c, p)
    c.pop()
    c.pop()


def _me_head(c, p):
    hx, hy = 0, 0
    # neck
    c.poly(rrect_pts(-20, 70, 20, 112, 8), ME_SKIN_D, 6)
    # ears
    c.ellipse(-84, 4, 16, 22, ME_SKIN, 6)
    c.ellipse(86, 4, 16, 22, ME_SKIN, 6)
    # head shape: slightly lumpy egg
    head = smooth([(0, -98), (60, -82), (90, -20), (84, 44), (48, 88), (0, 98), (-50, 88),
                   (-86, 44), (-90, -24), (-58, -84)], True, 6)
    c.poly(head, ME_SKIN, 7)

    expr = p["expr"]
    fx = 8
    # acne
    for ax, ay in ACNE_SPOTS:
        c.dot(ax + fx, ay, 6, ACNE)
        c.dot(ax + fx - 1.5, ay - 1.8, 2, ACNE_HI)
    if p["blush"] > 0:
        a = p["blush"]
        col = tuple(int(lerp(ME_SKIN[i], BLUSH[i], a)) for i in range(3))
        c.ellipse(-46 + fx, 34, 22, 11, col, 0)
        c.ellipse(52 + fx, 34, 22, 11, col, 0)
        for ax, ay in ACNE_SPOTS[:8]:
            c.dot(ax + fx, ay, 5.5, ACNE)

    # eyes
    look = p["look"]
    lid = p["lid"]
    ey = -8
    tw = p["twitch"]
    if expr == "shock":
        _eye(c, -30 + fx, ey, 19, 21, look, 0, 4, wide=True)
        _eye(c, 30 + fx, ey, 19, 21, look, 0, 4, wide=True)
    elif expr in ("hope", "happy"):
        _eye(c, -30 + fx, ey, 17, 17, look, 0, 6, sparkle=True)
        _eye(c, 30 + fx, ey, 17, 17, look, 0, 6, sparkle=True)
    elif expr == "wink":
        _eye(c, -30 + fx, ey, 15, 13, look, 0.25, 5.5, lid_col=ME_SKIN_D)
        _eye(c, 30 + fx, ey, 15, 13, closed=True)
    elif expr == "dizzy":
        _eye(c, -30 + fx, ey, 14, 14, x_eye=True)
        _eye(c, 30 + fx, ey, 14, 14, x_eye=True)
    elif expr == "blank":
        c.ellipse(-30 + fx, ey, 14, 13, WHITE, 4.5)
        c.ellipse(30 + fx, ey + tw * 3, 14, 13 - tw * 4, WHITE, 4.5)
        c.dot(-30 + fx, ey, 3, INK)
        c.dot(30 + fx, ey + tw * 3, 3, INK)
    else:
        _eye(c, -30 + fx, ey, 15, 13, look, lid, 5.5, lid_col=ME_SKIN_D)
        _eye(c, 30 + fx, ey, 15, 13, look, lid, 5.5, lid_col=ME_SKIN_D)
    # eye bags
    if expr not in ("hope", "happy"):
        c.line(arc_pts(-30 + fx, ey + 8, 14, 12, 0.2 * math.pi, 0.8 * math.pi, 8), ME_SKIN_D, 3.5, cap=False)
        c.line(arc_pts(30 + fx, ey + 8, 14, 12, 0.2 * math.pi, 0.8 * math.pi, 8), ME_SKIN_D, 3.5, cap=False)
    # brows
    if expr == "smug" or expr == "wink":
        c.line([(-48 + fx, -36), (-14 + fx, -34)], INK, 6)
        c.line([(14 + fx, -46), (48 + fx, -40)], INK, 6)
    elif expr == "shock":
        c.line([(-48 + fx, -44), (-14 + fx, -48)], INK, 6)
        c.line([(14 + fx, -48), (48 + fx, -44)], INK, 6)
    elif expr in ("sad", "meh", "blank"):
        c.line([(-46 + fx, -30), (-14 + fx, -36)], INK, 6)
        c.line([(14 + fx, -36), (46 + fx, -30)], INK, 6)
    # nose
    c.line(arc_pts(6 + fx, 18, 9, 9, -0.3 * math.pi, 0.7 * math.pi, 8), ME_SKIN_D, 4.5, cap=False)

    # mouth
    mx, my = 4 + fx, 52
    mo = p["mouth_open"]
    if expr == "shock":
        c.ellipse(mx, my + 2, 12, 16 + mo * 4, (120, 40, 50), 5)
    elif expr == "happy":
        pts = [(mx - 34, my - 6)] + list(arc_pts(mx, my - 6, 34, 28, 0, math.pi, 14))[::-1]
        pts = list(arc_pts(mx, my - 6, 34, 28, 0, math.pi, 14)) + [(mx - 34, my - 6)]
        c.poly(pts, (130, 40, 52), 5)
        c.poly(rrect_pts(mx - 22, my - 6, mx + 22, my + 4, 3), WHITE, 0)
        c.line([(mx - 34, my - 6), (mx + 34, my - 6)], INK, 5)
    elif expr == "hope":
        c.line(arc_pts(mx, my - 14, 18, 14, 0.2 * math.pi, 0.8 * math.pi, 10), INK, 5)
    elif expr == "sad":
        c.line(arc_pts(mx, my + 12, 18, 12, 1.2 * math.pi, 1.8 * math.pi, 10), INK, 5)
    elif expr in ("smug", "wink"):
        c.line(smooth([(mx - 22, my), (mx, my + 4), (mx + 18, my - 4), (mx + 26, my - 12)], False, 5), INK, 5)
    elif expr == "dizzy":
        c.line(smooth([(mx - 20, my), (mx - 10, my - 5), (mx, my), (mx + 10, my - 5), (mx + 20, my)], False, 4), INK, 5)
    elif expr == "blank":
        c.line([(mx - 16, my), (mx + 16, my)], INK, 5)
    elif mo > 0.05:
        c.ellipse(mx, my, 14, 4 + 10 * mo, (120, 40, 50), 5)
    else:
        c.line(smooth([(mx - 18, my + 2), (mx, my - 1), (mx + 16, my + 3)], False, 4), INK, 5)
    if p["tear"] > 0:
        ty = 6 + p["tear"] * 40
        c.poly(heart_pts(-34 + fx, ty, 7)[::-1] if False else ellipse_pts(-34 + fx, ty, 6, 9, 12), (150, 210, 255), 3)

    # hair (messy, greasy; hair=1 means freshly swept to the side)
    _me_hair(c, p["hair"])


def _me_hair(c, fixed):
    # messy spiky cap
    rng = np.random.default_rng(3)
    n = 15
    angs = np.linspace(math.pi * 1.02, math.pi * 1.98, n)
    pts = []
    for i, a in enumerate(angs):
        r = 1.0 if i % 2 else 1.18 + rng.uniform(-0.04, 0.08)
        r = lerp(r, 1.07, fixed * 0.85)
        x = math.cos(a) * 92 * r
        y = math.sin(a) * 102 * r - 6
        x += fixed * 26 * (1 - abs(math.sin(a)))  # sweep sideways
        pts.append((x, y))
    pts += [(84, -40), (60, -58 + fixed * 4), (20, -64 + fixed * 6), (-30, -60), (-70, -44), (-92, -30)]
    c.poly(smooth(pts, True, 4), ME_HAIR, 7)
    # greasy shine streaks
    c.line(smooth([(-46, -78), (-20, -90), (10, -92)], False, 5), ME_HAIR_SHINE, 6)
    c.line(smooth([(26, -86), (44, -80)], False, 3), ME_HAIR_SHINE, 5)
    # strands drooping on the forehead (swept away when fixed)
    for sx, ln in ((-30, 34), (-4, 42), (22, 30)):
        tip = (sx + lerp(10, 70, fixed), -60 + lerp(ln, 4, fixed))
        base1, base2 = (sx - 10, -62), (sx + 12, -62)
        c.poly([base1, ((base1[0] + tip[0]) / 2 - 3, (base1[1] + tip[1]) / 2), tip,
                ((base2[0] + tip[0]) / 2 + 3, (base2[1] + tip[1]) / 2), base2], ME_HAIR, 5)


# ================================================================== CHAD
def draw_chad(c, pose=None):
    p = dict(t=0.0, lh=None, rh=None, wind=0.0, sparkle=0.0, walk=None, aura=True, look=(0.2, 0),
             expr="smile", flex=0.0)
    if pose:
        p.update(pose)
    t = p["t"]
    if p["aura"]:
        c.paste_glow(0, -520, 560, AURA, 0.5)
    # legs
    ph = p["walk"]
    sw = 0 if ph is None else math.sin(ph)
    lift = 0 if ph is None else max(0, math.cos(ph))
    lift2 = 0 if ph is None else max(0, -math.cos(ph))
    hipL, hipR = (-44, -400), (44, -400)
    ankL = (-46 + sw * 60, -24 - lift2 * 18)
    ankR = (46 - sw * 60, -24 - lift * 18)
    c.limb([hipL, ((hipL[0] + ankL[0]) / 2, -210), ankL], CHINOS, 62)
    c.limb([hipR, ((hipR[0] + ankR[0]) / 2, -210), ankR], CHINOS, 62)
    for fx, fy in (ankL, ankR):
        c.poly(rrect_pts(fx - 30, fy - 14, fx + 52, fy + 20, 14), WHITE, 6)
    # belt
    c.poly(rrect_pts(-82, -420, 82, -392, 6), (110, 80, 60), 6)
    c.poly(rrect_pts(-14, -420, 14, -392, 3), (230, 200, 90), 4)
    # torso (V shape, fitted shirt)
    torso = smooth([(-168, -690), (-60, -716), (60, -716), (168, -690), (180, -630), (100, -470),
                    (82, -410), (-82, -410), (-100, -470), (-180, -630)], True, 7)
    c.poly(torso, SHIRT, 7)
    # pecs / abs hints
    c.line(smooth([(-110, -610), (-60, -580), (-8, -592)], False, 5), SHIRT_D, 5)
    c.line(smooth([(8, -592), (60, -580), (110, -610)], False, 5), SHIRT_D, 5)
    c.line([(0, -600), (0, -470)], SHIRT_D, 4)
    for yy in (-540, -500):
        c.line([(-34, yy), (-10, yy + 4)], SHIRT_D, 4)
        c.line([(10, yy + 4), (34, yy)], SHIRT_D, 4)
    # collar
    c.poly([(-50, -712), (0, -660), (50, -712), (36, -722), (0, -684), (-36, -722)], SHIRT_D, 5)
    # arms: big, with bicep bulge
    shL, shR = (-170, -668), (170, -668)
    lh = p["lh"] if p["lh"] is not None else (-200, -420 + wob(t, .5) * 3)
    rh = p["rh"] if p["rh"] is not None else (200, -420 - wob(t, .5) * 3)
    for sh, hd, bend, sgn in ((shL, lh, -0.12, -1), (shR, rh, 0.12, 1)):
        path = _arm_path(sh, hd, bend)
        c.limb(path, CHAD_SKIN, 58, 6)
        bi = path[5]
        c.ellipse(bi[0] + sgn * 6, bi[1], 44 + p["flex"] * 10, 40 + p["flex"] * 10, CHAD_SKIN, 6)
        c.limb(path[:3], SHIRT, 76, 6)
        c.ellipse(hd[0], hd[1], 30, 30, CHAD_SKIN, 6)
    # neck
    c.poly([(-52, -770), (52, -770), (60, -706), (-60, -706)], CHAD_SKIN_D, 6)
    # head (square jaw)
    c.push(4, -760 * (1 - 1.18), 1.18, 1.18)
    head = smooth([(-66, -940), (0, -956), (66, -940), (74, -870), (72, -816), (46, -770), (0, -760),
                   (-46, -770), (-72, -816), (-74, -870)], True, 6)
    c.ellipse(-76, -862, 13, 20, CHAD_SKIN, 6)
    c.ellipse(80, -862, 13, 20, CHAD_SKIN, 6)
    c.poly(head, CHAD_SKIN, 7)
    # jaw line + chin dimple
    c.line(smooth([(-56, -808), (-30, -778), (0, -772), (30, -778), (56, -808)], False, 6), CHAD_SKIN_D, 4)
    c.line([(0, -786), (0, -776)], CHAD_SKIN_D, 4)
    fx = 6
    lx, ly = p["look"]
    # smolder eyes
    for ex in (-28, 30):
        c.ellipse(ex + fx, -870, 15, 10, WHITE, 4)
        c.dot(ex + fx + lx * 6, -869 + ly * 4, 6, (60, 110, 160))
        c.dot(ex + fx + lx * 6, -869 + ly * 4, 3, INK)
        c.line([(ex + fx - 17, -876), (ex + fx + 17, -878)], INK, 5)
        c.line([(ex + fx - 20, -898), (ex + fx + 18, -902)], (150, 110, 40), 8)
    c.line(smooth([(4 + fx, -862), (10 + fx, -836), (0 + fx, -830)], False, 4), CHAD_SKIN_D, 4)
    # confident grin with perfect teeth
    if p["expr"] == "smile":
        pts = list(arc_pts(6 + fx, -818, 30, 16, 0, math.pi, 12)) + [(6 + fx - 30, -818)]
        c.poly(pts, WHITE, 5)
        c.line([(6 + fx - 30, -818), (6 + fx + 30, -818)], INK, 4)
    else:
        c.line(arc_pts(6 + fx, -824, 22, 10, 0.15 * math.pi, 0.85 * math.pi, 10), INK, 5)
    # hair (perfect swoop, blows in the wind)
    wd = p["wind"]
    flow = math.sin(t * 9) * 10 * wd
    hair = smooth([(-74, -880), (-80, -940), (-40, -990), (20, -1004), (80, -990 + flow * 0.4),
                   (110 + wd * 40, -960 + flow), (88 + wd * 20, -930), (60, -942), (10, -936),
                   (-30, -920), (-60, -900)], True, 6)
    c.poly(hair, CHAD_HAIR, 7)
    c.line(smooth([(-40, -970), (10, -988), (70, -976)], False, 5), CHAD_HAIR_HI, 7)
    c.line(smooth([(-20, -950), (40, -962), (90 + wd * 20, -952)], False, 5), CHAD_HAIR_HI, 5)
    if p["sparkle"] > 0:
        s = p["sparkle"]
        c.poly(star_pts(36 + fx, -820, 30 * s, 6 * s, 4), WHITE, 4)
        c.poly(star_pts(70 + fx, -850, 14 * s, 3 * s, 4), WHITE, 3)
    c.pop()


# ================================================================== THE GIRL
def draw_girl(c, pose=None):
    p = dict(t=0.0, lh=None, rh=None, walk=None, expr="smile", look=(0, 0), blink=False, phone=False)
    if pose:
        p.update(pose)
    t = p["t"]
    ph = p["walk"]
    sw = 0 if ph is None else math.sin(ph)
    lift = 0 if ph is None else max(0, math.cos(ph))
    lift2 = 0 if ph is None else max(0, -math.cos(ph))
    # wide-leg jeans
    hipL, hipR = (-26, -250), (26, -250)
    ankL = (-32 + sw * 34, -20 - lift2 * 12)
    ankR = (32 - sw * 34, -20 - lift * 12)
    for hip, ank in ((hipL, ankL), (hipR, ankR)):
        leg = [(hip[0] - 22, hip[1]), (hip[0] + 22, hip[1]), (ank[0] + 30, ank[1]), (ank[0] - 30, ank[1])]
        c.poly(leg, WIDE_JEANS, 6)
        c.poly(rrect_pts(ank[0] - 24, ank[1] - 6, ank[0] + 36, ank[1] + 20, 10), WHITE, 6)
    # tee
    c.poly(smooth([(-62, -430), (62, -430), (70, -330), (58, -246), (-58, -246), (-70, -330)], True, 5), TEE, 6)
    # cropped jacket (open)
    for sgn in (-1, 1):
        c.poly(smooth([(sgn * 20, -438), (sgn * 78, -432), (sgn * 92, -380), (sgn * 86, -300),
                       (sgn * 34, -296), (sgn * 26, -360)], True, 5), JACKET, 6)
    c.line([(-74, -300), (-34, -300)], JACKET_D, 4)
    c.line([(34, -300), (74, -300)], JACKET_D, 4)
    # arms (jacket sleeves)
    shL, shR = (-82, -420), (82, -420)
    lh = p["lh"] if p["lh"] is not None else (-92, -270 + wob(t, .5) * 2)
    rh = p["rh"] if p["rh"] is not None else (92, -270 - wob(t, .5) * 2)
    for sh, hd, bend in ((shL, lh, -0.15), (shR, rh, 0.15)):
        path = _arm_path(sh, hd, bend)
        c.limb(path[:-3], JACKET, 30, 6)
        c.limb(path[-5:], GIRL_SKIN, 14, 5)
        c.ellipse(hd[0], hd[1], 14, 14, GIRL_SKIN, 5)
    if p["phone"]:
        hx, hy = rh
        c.poly(rrect_pts(hx - 18, hy - 54, hx + 18, hy + 6, 8), (40, 40, 60), 5)
        c.poly(rrect_pts(hx - 12, hy - 48, hx + 12, hy - 2, 4), (120, 200, 255), 0)
    # neck + head
    c.poly(rrect_pts(-16, -470, 16, -428, 6), GIRL_SKIN_D, 5)
    hy = -540
    # hair puff behind
    c.ellipse(0, hy - 96, 78, 62, GIRL_HAIR, 7)
    for a in np.linspace(0, 2 * math.pi, 9, endpoint=False):
        c.ellipse(math.cos(a) * 60, hy - 96 + math.sin(a) * 44, 26, 24, GIRL_HAIR, 6)
    c.poly(rrect_pts(-40, hy - 52, 40, hy - 32, 9), SCRUNCHIE, 5)
    c.ellipse(-70, hy + 4, 13, 18, GIRL_SKIN, 5)
    c.ellipse(70, hy + 4, 13, 18, GIRL_SKIN, 5)
    c.ellipse(-72, hy + 30, 8, 10, None, 3, outline=(240, 200, 80))
    c.ellipse(72, hy + 30, 8, 10, None, 3, outline=(240, 200, 80))
    c.poly(smooth([(0, hy - 76), (52, hy - 60), (70, hy), (52, hy + 56), (0, hy + 72), (-52, hy + 56),
                   (-70, hy), (-52, hy - 60)], True, 6), GIRL_SKIN, 7)
    # hairline curls
    c.poly(smooth([(-68, hy - 8), (-66, hy - 54), (-30, hy - 80), (20, hy - 82), (62, hy - 56), (70, hy - 10),
                   (52, hy - 40), (14, hy - 50), (-24, hy - 46), (-52, hy - 30)], True, 5), GIRL_HAIR, 6)
    lx, ly = p["look"]
    for ex in (-26, 26):
        if p["blink"]:
            c.line(arc_pts(ex, hy, 13, 8, 0.1 * math.pi, 0.9 * math.pi, 8), INK, 5)
        else:
            c.ellipse(ex, hy, 13, 15, WHITE, 4)
            c.dot(ex + lx * 5, hy + 1 + ly * 4, 7, (70, 40, 30))
            c.dot(ex + lx * 5, hy + 1 + ly * 4, 3.5, INK)
            c.dot(ex + lx * 5 - 3, hy - 3, 2.2, WHITE)
        c.line([(ex - 15 * (1 if ex < 0 else -1), hy - 10), (ex - 20 * (1 if ex < 0 else -1), hy - 16)], INK, 4)
    if p["expr"] == "awkward":
        c.line([(-40, hy - 28), (-12, hy - 24)], INK, 5)
        c.line([(12, hy - 24), (40, hy - 30)], INK, 5)
        c.line(smooth([(-14, hy + 40), (-4, hy + 36), (6, hy + 40), (16, hy + 36)], False, 4), LIPS, 5)
        c.line([(70, hy - 50), (76, hy - 30)], (140, 200, 255), 6)  # sweat drop
    elif p["expr"] == "flat":
        c.line([(-40, hy - 26), (-12, hy - 26)], INK, 5)
        c.line([(12, hy - 26), (40, hy - 26)], INK, 5)
        c.line([(-12, hy + 40), (12, hy + 40)], LIPS, 5)
    else:
        c.line(smooth([(-40, hy - 30), (-26, hy - 36), (-12, hy - 32)], False, 4), INK, 5)
        c.line(smooth([(12, hy - 32), (26, hy - 36), (40, hy - 30)], False, 4), INK, 5)
        pts = list(arc_pts(0, hy + 30, 20, 16, 0.05 * math.pi, 0.95 * math.pi, 10))
        c.poly(pts, LIPS, 5)
    c.ellipse(-40, hy + 24, 12, 6, (196, 110, 100), 0)
    c.ellipse(40, hy + 24, 12, 6, (196, 110, 100), 0)


# ================================================================== props
def leaf(c, x, y, rot=0.0, s=1.0, col=(230, 140, 40)):
    c.push(x, y, s, s, rot)
    c.poly(smooth([(-40, 0), (-10, -18), (30, -10), (44, 0), (30, 10), (-10, 18)], True, 5), col, 5)
    c.line([(-50, 0), (36, 0)], (150, 80, 20), 4)
    c.pop()


def feather(c, x, y, rot=0.0, s=1.0):
    c.push(x, y, s, s, rot)
    c.poly(smooth([(-50, 0), (-10, -14), (40, -8), (50, 0), (40, 8), (-10, 14)], True, 5), (200, 204, 214), 5)
    c.line([(-60, 0), (46, 0)], (110, 110, 120), 4)
    for xx in (-20, 0, 20):
        c.line([(xx, 0), (xx + 10, -9)], (150, 152, 166), 3, cap=False)
    c.pop()


def flower_pot(c, x, y, rot=0.0, s=1.0, broken=False, flower=True):
    c.push(x, y, s, s, rot)
    if broken:
        c.poly([(-60, 0), (-30, -26), (-8, -6)], (204, 102, 64), 5)
        c.poly([(10, -4), (40, -30), (62, -2)], (204, 102, 64), 5)
        c.poly([(-26, 2), (0, -18), (24, 2)], (180, 86, 50), 5)
        c.ellipse(0, 4, 80, 10, (110, 76, 50), 4)
        c.pop()
        return
    if flower:
        c.line([(0, -60), (0, -110)], (60, 140, 60), 7)
        c.ellipse(-22, -96, 20, 10, (80, 170, 80), 4)
        for a in np.linspace(0, 2 * math.pi, 6, endpoint=False):
            c.ellipse(math.cos(a) * 18, -124 + math.sin(a) * 18, 14, 14, (255, 120, 170), 4)
        c.ellipse(0, -124, 10, 10, (255, 220, 80), 4)
    c.poly([(-50, -60), (50, -60), (36, 30), (-36, 30)], (204, 102, 64), 6)
    c.poly(rrect_pts(-58, -70, 58, -48, 6), (220, 118, 76), 6)
    c.pop()


def phone(c, x, y, rot=0.0, s=1.0, cracked=False):
    c.push(x, y, s, s, rot)
    c.poly(rrect_pts(-24, -44, 24, 44, 9), (40, 40, 52), 6)
    c.poly(rrect_pts(-18, -36, 18, 36, 4), (90, 170, 230) if not cracked else (70, 120, 170), 0)
    if cracked:
        c.line([(-16, -30), (0, -4), (-8, 12), (14, 32)], WHITE, 3)
        c.line([(0, -4), (16, -14)], WHITE, 3)
    c.pop()


def fries(c, x, y, rot=0.0, s=1.0, n=7):
    c.push(x, y, s, s, rot)
    for i in range(n):
        xx = -26 + i * 9
        c.poly(rrect_pts(xx - 5, -70 - (i % 3) * 8, xx + 5, -10, 2), (255, 210, 80), 3)
    c.poly([(-36, -30), (36, -30), (28, 30), (-28, 30)], (220, 50, 50), 6)
    c.poly(heart_pts(0, 0, 8), (255, 220, 80), 0)
    c.pop()


def pigeon(c, x, y, s=1.0, flap=0.0, flip=False, fries_in_beak=False):
    c.push(x, y, -s if flip else s, s)
    c.poly(smooth([(-50, 0), (-20, -30), (30, -28), (56, -6), (30, 22), (-30, 18)], True, 5), (150, 156, 170), 6)
    c.poly([(-50, -2), (-80, -14), (-76, 12)], (110, 116, 130), 5)
    c.ellipse(46, -40, 22, 20, (120, 126, 146), 6)
    c.ellipse(40, -26, 14, 8, (110, 170, 150), 0)
    c.dot(52, -44, 4, INK)
    c.poly([(66, -42), (84, -36), (66, -32)], (240, 170, 60), 4)
    if fries_in_beak:
        c.poly(rrect_pts(74, -46, 120, -38, 2), (255, 210, 80), 3)
        c.poly(rrect_pts(72, -38, 112, -30, 2), (255, 210, 80), 3)
    ang = -0.4 - flap * 1.2
    c.push(0, -16, 1, 1, ang)
    c.poly(smooth([(0, 0), (-20, -20), (-70, -26), (-40, 6)], True, 4), (130, 136, 152), 5)
    c.pop()
    c.line([(-6, 20), (-10, 40)], (240, 140, 80), 4)
    c.line([(10, 20), (12, 40)], (240, 140, 80), 4)
    c.pop()


def squirrel(c, x, y, s=1.0, hop=0.0, flip=False):
    c.push(x, y - hop, -s if flip else s, s)
    c.poly(smooth([(-30, -10), (-70, -60), (-60, -120), (-20, -130), (-30, -90), (-10, -40)], True, 5), (176, 110, 60), 6)
    c.poly(smooth([(-20, 0), (-30, -40), (10, -60), (40, -40), (40, 0)], True, 5), (196, 128, 70), 6)
    c.ellipse(40, -66, 24, 22, (196, 128, 70), 6)
    c.ellipse(32, -90, 8, 12, (196, 128, 70), 4)
    c.dot(48, -70, 4, INK)
    c.dot(64, -64, 3, INK)
    c.pop()


def sparkle(c, x, y, s=1.0, col=WHITE):
    c.poly(star_pts(x, y, 26 * s, 6 * s, 4), col, 4)


def heart(c, x, y, s=1.0, col=(255, 70, 110), crack=0.0, rot=0.0):
    c.push(x, y, 1, 1, rot)
    if crack <= 0:
        c.poly(heart_pts(0, 0, 36 * s), col, 6)
        c.ellipse(-14 * s, -12 * s, 6 * s, 4 * s, (255, 190, 210), 0)
    else:
        off = crack * 18 * s
        hp = heart_pts(0, 0, 36 * s, 60)
        left = hp[hp[:, 0] <= 0.5]
        right = hp[hp[:, 0] >= -0.5]
        zig = [(0, 30 * s), (-6 * s, 14 * s), (6 * s, 0), (-6 * s, -14 * s), (0, -22 * s)]
        c.push(-off, off * 0.3, 1, 1, -crack * 0.3)
        c.poly(np.concatenate([left, np.array(zig)]), col, 6)
        c.pop()
        c.push(off, off * 0.3, 1, 1, crack * 0.3)
        c.poly(np.concatenate([right, np.array(zig[::-1])]), col, 6)
        c.pop()
    c.pop()


def half_heart(c, x, y, s=1.0, side=-1, rot=0.0, col=(255, 70, 110)):
    c.push(x, y, 1, 1, rot)
    hp = heart_pts(0, 0, 36 * s, 60)
    zig = [(0, 30 * s), (-6 * s, 14 * s), (6 * s, 0), (-6 * s, -14 * s), (0, -22 * s)]
    if side < 0:
        part = hp[hp[:, 0] <= 0.5]
        c.poly(np.concatenate([part, np.array(zig)]), col, 6)
    else:
        part = hp[hp[:, 0] >= -0.5]
        c.poly(np.concatenate([part, np.array(zig[::-1])]), col, 6)
    c.pop()


def impact_stars(c, x, y, t, r=90, n=3):
    for i in range(n):
        a = t * 5 + i * 2 * math.pi / n
        sparkle(c, x + math.cos(a) * r, y + math.sin(a) * r * 0.35, 0.8, (255, 230, 90))


def tumbleweed(c, x, y, rot, s=1.0):
    c.push(x, y, s, s, rot)
    rng = np.random.default_rng(11)
    for i in range(7):
        a0 = rng.uniform(0, 6.28)
        c.line(arc_pts(rng.uniform(-10, 10), rng.uniform(-10, 10), 46 + rng.uniform(-10, 10),
                       40 + rng.uniform(-10, 10), a0, a0 + 4.2, 14), (150, 110, 60), 5, cap=False)
    c.pop()


def bubble(c, x, y, wdt, hgt, tail=(-40, 60)):
    pts = rrect_pts(x - wdt / 2, y - hgt / 2, x + wdt / 2, y + hgt / 2, 40)
    c.poly([(x - 20, y + hgt / 2 - 4), (x + tail[0], y + hgt / 2 + tail[1]), (x + 20, y + hgt / 2 - 4)], WHITE, 6)
    c.poly(pts, WHITE, 6)
