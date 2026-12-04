"""Blocky low-poly avatars. Local units: feet at (0,0), ~420 tall at scale 1.
Limbs are rigid blocks pivoting at shoulders / hips."""
import math
from gfx import *

SKIN_K = hx("#e9b88b")
SKIN_D = hx("#b97a4f")
SKIN_W = hx("#f3cfaa")


def P(**kw):
    d = dict(x=0, y=0, s=1.0, flip=1, lean=0.0, sq=1.0, bob=0.0,
             armL=0.15, armR=0.15, elbowless=True, legL=0.0, legR=0.0, liftL=0.0, liftR=0.0,
             tilt=0.0, hx=0.0, eyes="droopy", eye_s=1.0, look=(0.0, 0.0), lid=0.55,
             mouth=0.0, mtype="talk", brow=0.0, browy=0.0, sweat=0.0, steam=0.0, blush=0.0,
             pom=(0.0, 0.0), sit=False, back=False, twitch=0.0, beard_up=0.0, glowgem=0.0,
             star_eyes=0.0, wink=0.0, hand_mouth=0.0, props=None, staff=True, dust=0.0)
    d.update(kw)
    return d


def _limb(c, px, py, ang, w, h, col, col2=None, split=0.55, shoe=None):
    c.save()
    c.translate(px, py)
    c.rotate(ang)
    if col2 is None:
        block(c, -w / 2, 0, w, h, col, d=w * .22)
    else:
        block(c, -w / 2, 0, w, h * split, col, d=w * .22)
        block(c, -w / 2, h * split, w, h * (1 - split), col2, d=w * .22, top=False)
    if shoe:
        block(c, -w / 2 - 3, h - 16, w + 6, 18, shoe, d=6, facet=False)
    c.restore()


def _hand(c, px, py, ang, h, skin):
    c.save()
    c.translate(px, py)
    c.rotate(ang)
    block(c, -19, h - 4, 38, 30, skin, d=6, facet=False)
    c.restore()


def eyes(c, p, cx, cy, sep, base=24, red=True, lidcol=SKIN_K):
    """Flat decal eyes. droopy = red half-lidded; shock = up to 3x; closed; normal."""
    s = p["eye_s"]
    lx, ly = p["look"]
    sep = sep * (1 + 0.5 * max(0.0, s - 1))
    for side in (-1, 1):
        ex = cx + side * sep
        mode = p["eyes"]
        if p["wink"] > 0.5 and side == 1 and mode != "closed":
            mode = "closed"
        if p["twitch"] and side == 1:
            s2 = s * (1 + 0.25 * p["twitch"])
        else:
            s2 = s
        if mode == "closed":
            poly(c, [(ex - base * .9, cy), (ex + base * .9, cy), (ex + base * .8, cy + 6), (ex - base * .8, cy + 6)],
                 hx("#2b1414"), outline=False)
            continue
        w = base * 1.15 * s2
        h = base * (0.95 if mode != "shock" else 1.2) * s2
        white = hx("#ffd9d6") if red else hx("#ffffff")
        rect(c, ex - w / 2, cy - h / 2, w, h, white, lw=3)
        if red and mode != "shock":
            # red veins
            c.set_source_rgba(*T(hx("#e0262b")), 0.9)
            c.set_line_width(2)
            c.move_to(ex - w / 2 + 2, cy + h * .1); c.line_to(ex - w * .15, cy + h * .02)
            c.move_to(ex + w / 2 - 2, cy + h * .2); c.line_to(ex + w * .18, cy + h * .08)
            c.stroke()
        elif red:
            c.set_source_rgba(*T(hx("#ff3b3b")), 0.85)
            c.set_line_width(2.5)
            for k in range(3):
                a = k * 2.1 + .4
                c.move_to(ex + math.cos(a) * w * .48, cy + math.sin(a) * h * .45)
                c.line_to(ex + math.cos(a) * w * .25, cy + math.sin(a) * h * .22)
            c.stroke()
        pw = w * (0.38 if mode != "shock" else 0.2)
        rect(c, ex - pw / 2 + lx * w * .2, cy - pw / 2 + ly * h * .2 + (h * .12 if mode == "droopy" else 0),
             pw, pw, hx("#1a0f14"), outline=False)
        if mode != "shock":
            rect(c, ex - pw / 2 + lx * w * .2 + pw * .15, cy - pw / 2 + ly * h * .2 + h * .1, pw * .3, pw * .3,
                 (1, 1, 1), outline=False)
        if p["star_eyes"] > 0:
            sparkle(c, ex + w * .25, cy - h * .2, 10 * p["star_eyes"], (1, 1, .7))
        if mode == "droopy":
            lid = p["lid"]
            drop = side * 0.18  # outer corner droops
            poly(c, [(ex - w / 2 - 2, cy - h / 2 - 2), (ex + w / 2 + 2, cy - h / 2 - 2),
                     (ex + w / 2 + 2, cy - h / 2 + h * lid + h * drop * side * (1 if side > 0 else -1)),
                     (ex - w / 2 - 2, cy - h / 2 + h * lid - h * 0.12)],
                 shade(lidcol, 0.92), lw=3)
            # red bags under the eyes
            poly(c, [(ex - w / 2, cy + h / 2 + 3), (ex + w / 2, cy + h / 2 + 3), (ex + w * .35, cy + h / 2 + 8),
                     (ex - w * .35, cy + h / 2 + 8)], hx("#d2585a"), outline=False, alpha=.7)
        elif mode == "narrow":
            poly(c, [(ex - w / 2 - 2, cy - h / 2 - 2), (ex + w / 2 + 2, cy - h / 2 - 2),
                     (ex + w / 2 + 2, cy), (ex - w / 2 - 2, cy + side * 4)], shade(lidcol, .92), lw=3)


def brows(c, p, cx, cy, sep, w=34, th=9, col=hx("#3a2216"), bushy=False):
    a = p["brow"]
    for side in (-1, 1):
        ex = cx + side * sep
        y = cy + p["browy"] - (12 if p["eyes"] == "shock" else 0) * p["eye_s"]
        c.save()
        c.translate(ex, y)
        c.rotate(-side * a)
        if bushy:
            poly(c, [(-w * .6, 4), (-w * .3, -th), (0, -th * .4), (w * .3, -th * 1.1), (w * .6, 4)], col, lw=2.5)
        else:
            rect(c, -w / 2, -th / 2, w, th, col, outline=False)
        c.restore()


def mouth(c, p, cx, cy, w=46, teeth=True):
    m = p["mouth"]
    mt = p["mtype"]
    dark = hx("#3a0c12")
    if mt == "grin":
        poly(c, [(cx - w * .8, cy - 6), (cx + w * .8, cy - 6), (cx + w * .55, cy + 16), (cx - w * .55, cy + 16)],
             dark, lw=3)
        rect(c, cx - w * .7, cy - 5, w * 1.4, 9, (1, 1, 1), outline=False)
        return
    if mt == "frown" and m < 0.1:
        poly(c, [(cx - w * .45, cy + 8), (cx - w * .3, cy), (cx + w * .3, cy), (cx + w * .45, cy + 8)], dark,
             outline=False)
        return
    if mt == "o":
        hh = 10 + 30 * m
        rect(c, cx - 12, cy - hh / 2, 24, hh, dark, lw=3)
        return
    hh = 5 + 62 * m
    ww = w * (0.7 + 0.35 * min(m, 1.2))
    poly(c, [(cx - ww / 2, cy - 3), (cx + ww / 2, cy - 3), (cx + ww * .42, cy + hh), (cx - ww * .42, cy + hh)],
         dark, lw=3)
    if m > 0.25:
        rect(c, cx - ww * .3, cy + hh * .55, ww * .6, hh * .4, hx("#e04a5a"), outline=False)
        if teeth:
            rect(c, cx - ww * .38, cy - 2, ww * .76, min(9, hh * .25), (1, 1, 1), outline=False)


def sweat(c, x, y, a, s=1.0):
    if a <= 0:
        return
    poly(c, [(x, y - 22 * s), (x + 11 * s, y), (x + 6 * s, y + 9 * s), (x - 6 * s, y + 9 * s), (x - 11 * s, y)],
         hx("#7fd4ff"), lw=2.5, alpha=a)
    poly(c, [(x - 3 * s, y - 8 * s), (x + 2 * s, y - 2 * s), (x - 3 * s, y + 2 * s)], (1, 1, 1), outline=False,
         alpha=a)


def steam(c, x, y, amt, t):
    if amt <= 0:
        return
    for k in range(3):
        ph = (t * 1.6 + k / 3) % 1
        r = 14 + 26 * ph
        poly(c, [(x + (k - 1) * 40 + r * math.cos(i * TAU / 6), y - 70 * ph + r * math.sin(i * TAU / 6))
                 for i in range(6)], (0.95, 0.95, 1), outline=False, alpha=amt * (1 - ph))


# ---------------------------------------------------------------- avatars

def _body_common(c, p, shirt, pants, shoe, skin, legsplit=None, legcol2=None, tw=120, th=150, t=0.0):
    """Draw legs + torso; return (shoulder_y)."""
    legh = 150
    if p["sit"]:
        legh = 95
    hipy = -150
    if not p["back"]:
        pass
    # legs
    for side, ang, lift in ((-1, p["legL"], p["liftL"]), (1, p["legR"], p["liftR"])):
        lh = legh * (1 - 0.45 * lift)
        _limb(c, side * 30, hipy + (0 if not p["sit"] else 55), side * ang, 48, lh, pants, legcol2,
              split=legsplit or 1.0, shoe=shoe)
    # torso
    block(c, -tw / 2, hipy - th, tw, th + 6, shirt, d=20)
    return hipy - th


def _arms(c, p, sy, col, skin, front=True, tw=120, sleeve2=None):
    for side, ang in ((-1, p["armL"]), (1, p["armR"])):
        px = side * (tw / 2 + 21)
        _limb(c, px, sy + 12, side * ang, 40, 140, col, sleeve2 or skin, split=0.62 if sleeve2 is None else .7)
        _hand(c, px, sy + 12, side * ang, 140, skin)


def _transform(c, p):
    c.translate(p["x"], p["y"] + p["bob"])
    c.scale(p["s"] * p["flip"], p["s"])
    c.rotate(p["lean"])
    sq = p["sq"]
    c.scale(1 / math.sqrt(sq), sq)


def draw_kev(c, p, t):
    c.save()
    _transform(c, p)
    shirt, shorts, skin = hx("#16b3a6"), hx("#e3a33d"), SKIN_K
    sy = _body_common(c, p, shirt, shorts, hx("#f4f4f4"), skin, legsplit=0.45, legcol2=skin, t=t)
    # shell necklace
    for i in range(7):
        a = (i - 3) / 3
        x = a * 40
        y = sy + 18 + 14 * (1 - a * a)
        poly(c, [(x - 7, y - 4), (x + 7, y - 4), (x, y + 9)], hx("#fff1dc") if i % 2 else hx("#ffb3c1"), lw=2)
    # shirt print: wave facet
    poly(c, [(-38, sy + 90), (-10, sy + 66), (18, sy + 86), (38, sy + 70), (38, sy + 100), (-38, sy + 104)],
         hx("#0d8c84"), outline=False)
    _arms(c, p, sy, shirt, skin)
    _head(c, p, sy, skin, t, hat="beanie")
    c.restore()


def draw_dom(c, p, t):
    c.save()
    _transform(c, p)
    hood, jeans, skin = hx("#ff8a1e"), hx("#33509a"), SKIN_D
    # hood lump behind the neck
    if not p["back"]:
        block(c, -54, -330, 108, 40, shade(hood, .8), d=10, facet=False)
    sy = _body_common(c, p, hood, jeans, hx("#6b3e1f"), skin, tw=130)
    # pocket + drawstrings
    poly(c, [(-40, sy + 92), (40, sy + 92), (48, sy + 140), (-48, sy + 140)], shade(hood, .85), lw=3)
    rect(c, -16, sy + 6, 6, 46, (1, 1, 1), outline=False)
    rect(c, 10, sy + 6, 6, 40, (1, 1, 1), outline=False)
    _arms(c, p, sy, hood, skin, tw=130, sleeve2=hood)
    _head(c, p, sy, skin, t, hat="cap", lidcol=skin)
    c.restore()


def _head(c, p, sy, skin, t, hat, lidcol=SKIN_K):
    c.save()
    hy = sy - 6
    c.translate(p["hx"], hy)
    c.rotate(p["tilt"])
    hw, hh = 124, 112
    block(c, -hw / 2, -hh, hw, hh, skin, d=18)
    if not p["back"]:
        fy = -hh * .52
        eyes(c, p, 0, fy, 28, lidcol=lidcol)
        brows(c, p, 0, fy - 22, 28)
        mouth(c, p, 0, -hh * .2)
        if hat == "cap":  # stubble
            for i in range(7):
                rect(c, -26 + i * 8, -10, 3, 3, shade(skin, .7), outline=False)
        if p["blush"]:
            rect(c, -54, fy + 18, 16, 8, hx("#ff6b6b"), outline=False, alpha=p["blush"])
            rect(c, 38, fy + 18, 16, 8, hx("#ff6b6b"), outline=False, alpha=p["blush"])
        sweat(c, hw / 2 - 4, -hh * .7, p["sweat"])
        sweat(c, -hw / 2 + 2, -hh * .55, p["sweat"] * .8, .8)
    if hat == "beanie":
        bc = hx("#8a4dff")
        block(c, -hw / 2 - 4, -hh - 40, hw + 8, 46, bc, d=16)
        rect(c, -hw / 2 - 6, -hh - 4, hw + 12, 18, shade(bc, .8), lw=3)
        for i in range(5):
            rect(c, -hw / 2 + 8 + i * 24, -hh - 2, 6, 14, shade(bc, .65), outline=False)
        # cube pom-pom on a spring
        px, py = p["pom"]
        c.set_source_rgb(*T(shade(bc, .6)))
        c.set_line_width(5)
        c.move_to(4, -hh - 46)
        c.line_to(4 + px * .6, -hh - 56 + py * .6)
        c.stroke()
        c.save()
        c.translate(4 + px, -hh - 72 + py)
        c.rotate(px * 0.01)
        block(c, -17, -17, 34, 34, hx("#ffe14d"), d=8)
        c.restore()
    elif hat == "cap":
        red = hx("#d62828")
        block(c, -hw / 2 - 2, -hh - 34, hw + 4, 40, red, d=14)
        if not p["back"]:
            rect(c, -hw / 2 + 14, -hh - 32, hw - 28, 36, hx("#f4f1e8"), lw=3)
            rect(c, -16, -hh - 24, 32, 20, hx("#ff8a1e"), lw=2)
            poly(c, [(-hw / 2 - 6, -hh + 2), (hw / 2 + 6, -hh + 2), (hw / 2 + 22, -hh + 16), (-hw / 2 - 22, -hh + 16)],
                 shade(red, .85), lw=3)
        else:
            for i in range(6):
                rect(c, -hw / 2 + 6 + i * 20, -hh - 30, 3, 34, shade(red, .6), outline=False)
    steam(c, 0, -hh - 60, p["steam"], t)
    c.restore()


# ---------------------------------------------------------------- wizards

def draw_wizard(c, p, t, lag=(0.0, 0.0)):
    """Tall LIGHT WIZARD: blue block-robe, stacked-triangle beard, starry hat, gem staff."""
    c.save()
    _transform(c, p)
    robe = hx("#2f6fd6")
    skin = SKIN_W
    # feet
    block(c, -50, -14, 40, 16, hx("#5b3a1e"), d=6, facet=False)
    block(c, 14, -14, 40, 16, hx("#5b3a1e"), d=6, facet=False)
    # robe trapezoid (faceted)
    sway = per(t, 2.0) * 4 + lag[0] * 0.5
    L, R, TY = -66, 66, -330
    hemL, hemR = -110 + sway, 110 + sway
    poly(c, [(L, TY), (R, TY), (hemR, -10), (hemL, -10)], robe, lw=4)
    poly(c, [(L, TY), (0, TY), (hemL * .2, -10), (hemL, -10)], shade(robe, 1.18), outline=False)
    poly(c, [(R, TY), (hemR * .5, -10), (hemR, -10)], shade(robe, .75), outline=False)
    rect(c, -12, TY, 24, 320, hx("#ffd34d"), outline=False)  # gold trim
    for i in range(4):
        star(c, -50 + i * 34, -90 - (i % 2) * 70, 9, hx("#ffe27a"))
    sy = TY
    # arms with wide sleeves
    for side, ang in ((-1, p["armL"]), (1, p["armR"])):
        c.save()
        c.translate(side * 80, sy + 14)
        c.rotate(side * ang)
        poly(c, [(-20, 0), (20, 0), (34, 140), (-34, 140)], robe, lw=3.5)
        poly(c, [(-20, 0), (0, 0), (-34, 140)], shade(robe, 1.15), outline=False)
        block(c, -18, 136, 36, 30, skin, d=6, facet=False)
        if side == 1 and p["staff"]:
            # staff held in right hand
            rect(c, -6, -150, 12, 420, hx("#7a4a22"), lw=3)
            g = 0.6 + 0.4 * p["glowgem"] + 0.15 * per(t, 1.0)
            glow(c, 0, -175, 90 + 60 * p["glowgem"], (0.4, 0.95, 1), 0.55 * g)
            gem(c, 0, -175, 30, [hx("#7ff3ff"), hx("#36c6e8"), hx("#c8fbff"), hx("#1f9fc2")], rot=t * .5, n=6)
        c.restore()
    # head
    c.save()
    c.translate(p["hx"], sy - 4)
    c.rotate(p["tilt"])
    hw, hh = 112, 108
    block(c, -hw / 2, -hh, hw, hh, skin, d=16)
    fy = -hh * .58
    eyes(c, p, 0, fy, 26, red=False, lidcol=skin)
    brows(c, p, 0, fy - 22, 30, w=44, th=14, col=hx("#f4f4f4"), bushy=True)
    # nose
    poly(c, [(-10, fy + 8), (10, fy + 8), (14, fy + 32), (-14, fy + 32)], shade(skin, .9), lw=2.5)
    # beard: stacked triangles; beard_up -> stands straight up (lightning gag)
    bu = p["beard_up"]
    c.save()
    c.translate(0, -hh * .22)
    c.rotate(math.pi * bu + lag[0] * 0.004 * (1 - bu))
    rows = [(110, 70), (90, 75), (64, 80), (34, 70)]
    y = 0
    for i, (bw, bh) in enumerate(rows):
        sw = per(t, 1.0, i * .2) * 4 * (1 - bu)
        poly(c, [(-bw / 2 + sw, y), (bw / 2 + sw, y), (sw * 2, y + bh)], hx("#f6f6f6"), lw=3)
        poly(c, [(sw, y), (bw / 2 + sw, y), (sw * 2, y + bh)], hx("#d4d9e2"), outline=False)
        y += bh * 0.62
    c.restore()
    # mouth sits over the beard top
    if p["mouth"] > 0.05 or p["mtype"] != "talk":
        mouth(c, p, 0, -hh * .24, w=40)
    else:
        rect(c, -18, -hh * .24, 36, 6, hx("#3a0c12"), outline=False)
    steam(c, 0, -hh - 200, p["steam"], t)
    # hat: tall faceted cone with bent tip
    hatc = hx("#2a4fb8")
    tip = 0.45 * (1 - bu) + lag[0] * .002
    poly(c, [(-hw / 2 - 30, -hh + 6), (hw / 2 + 30, -hh + 6), (hw / 2 + 36, -hh - 14), (-hw / 2 - 36, -hh - 14)],
         shade(hatc, .9), lw=3.5)
    apex = (30 * tip + 8, -hh - 210)
    poly(c, [(-hw / 2 - 10, -hh - 12), (hw / 2 + 10, -hh - 12), apex], hatc, lw=3.5)
    poly(c, [(-hw / 2 - 10, -hh - 12), (0, -hh - 12), apex], shade(hatc, 1.2), outline=False)
    poly(c, [apex, (apex[0] + 60 * tip, apex[1] + 20 * tip - 30 * (1 - tip)), (apex[0] - 6, apex[1] + 30)],
         hatc, lw=3)
    for i, (sx, syy) in enumerate([(-24, -40), (20, -80), (-6, -130), (26, -30)]):
        star(c, sx, -hh + syy - 10, 11, hx("#ffe27a"), rot=per(t, 3.0, i * .3) * .3)
    c.restore()
    sweat(c, 70, -400, p["sweat"])
    c.restore()


def draw_dark_wizard(c, p, t):
    """DARK WIZARD reclined asleep: purple-black robes, spiky hat, sleep mask on forehead."""
    c.save()
    _transform(c, p)
    robe, robe2 = hx("#3b1f62"), hx("#1c1030")
    skin = hx("#cfc3e8")
    poly(c, [(-80, -300), (80, -300), (120, 0), (-120, 0)], robe, lw=4)
    poly(c, [(-80, -300), (0, -300), (-120, 0)], shade(robe, 1.2), outline=False)
    poly(c, [(80, -300), (120, 0), (40, 0)], robe2, outline=False)
    for i in range(5):  # jagged hem
        x = -110 + i * 50
        poly(c, [(x, -4), (x + 25, 18), (x + 50, -4)], robe2, lw=2.5)
    for side, ang in ((-1, p["armL"]), (1, p["armR"])):
        c.save()
        c.translate(side * 86, -286)
        c.rotate(side * ang)
        poly(c, [(-20, 0), (20, 0), (30, 130), (-30, 130)], robe2, lw=3)
        block(c, -16, 126, 32, 28, skin, d=6, facet=False)
        c.restore()
    c.save()
    c.translate(0, -304)
    c.rotate(p["tilt"])
    hw, hh = 112, 104
    block(c, -hw / 2, -hh, hw, hh, skin, d=16)
    fy = -hh * .5
    eyes(c, p, 0, fy, 26, red=False, lidcol=skin)
    m = p["mouth"]
    mouth(c, p, 0, -hh * .2, w=34, teeth=False)
    # sleep mask pushed up on the forehead
    rect(c, -hw / 2 - 4, -hh + 6, hw + 8, 26, hx("#b07ad9"), lw=3)
    for side in (-1, 1):
        poly(c, [(side * 26 - 18, -hh + 8), (side * 26 + 18, -hh + 8), (side * 26 + 12, -hh + 30), (side * 26 - 12, -hh + 30)],
             hx("#e6c8ff"), lw=2)
        rect(c, side * 26 - 10, -hh + 18, 20, 3, hx("#6b3f8c"), outline=False)
    # spiky hat
    hc = hx("#24123d")
    rect(c, -hw / 2 - 16, -hh - 22, hw + 32, 26, shade(hc, 1.2), lw=3)
    for i, (dx, hgt) in enumerate([(-50, 90), (-20, 150), (12, 120), (44, 80)]):
        poly(c, [(dx - 22, -hh - 20), (dx + 22, -hh - 20), (dx + 6 * (i - 1.5), -hh - 20 - hgt)], hc, lw=3)
        poly(c, [(dx - 22, -hh - 20), (dx, -hh - 20), (dx + 6 * (i - 1.5), -hh - 20 - hgt)], shade(hc, 1.5),
             outline=False)
    c.restore()
    c.restore()


# ---------------------------------------------------------------- creatures

def draw_unicorn(c, x, y, s, t, walk=0.0, head=0.0, wink=0.0, offended=0.0, flip=1, mane_wind=1.0,
                 cone=0.0, huff=0.0, trail=1.0):
    """Blocky unicorn (side view) with pyramid horn and stepped rainbow trail."""
    c.save()
    c.translate(x, y)
    c.scale(s * flip, s)
    white, white2, white3 = hx("#fbf7ff"), hx("#e3dcf5"), hx("#c8bde6")
    # rainbow trail (stepped bands) behind the rump
    if trail > 0:
        rb = [hx("#ff4d6d"), hx("#ff9f1c"), hx("#ffe14d"), hx("#4cd964"), hx("#3fa9ff"), hx("#9b5cff")]
        for i, col in enumerate(rb):
            for k in range(6):
                step = (k * 0.9 + (k % 2) * 6)
                rect(c, -190 - k * 60, -250 + i * 14 + step * 1.2 + per(t, 1.0, k * .15) * 6, 62, 15, col,
                     outline=False, alpha=trail * (1 - k / 7))
    # legs (walk cycle)
    for i, (lx, ph) in enumerate([(-95, 0), (-55, .5), (70, .5), (105, 0)]):
        a = math.sin(TAU * (walk + ph)) * 0.45
        col = white2 if i in (1, 2) else white
        c.save()
        c.translate(lx, -150)
        c.rotate(a)
        block(c, -14, 0, 28, 140, col, d=6)
        block(c, -16, 128, 32, 16, hx("#c7a7ff"), d=5, facet=False)
        c.restore()
    # body
    block(c, -140, -260, 280, 125, white, d=24)
    poly(c, [(-140, -260), (40, -260), (-140, -170)], shade(white, 1.05), outline=False)
    # tail: stepped mane blocks
    for i in range(5):
        col = [hx("#ff7ac8"), hx("#b26bff"), hx("#6ec6ff"), hx("#ff9fd8"), hx("#9b7bff")][i]
        sw = per(t, 0.75, i * .12) * 10 * mane_wind
        rect(c, -170 - i * 10 + sw, -250 + i * 22, 40, 26, col, lw=2.5)
    # neck + head
    c.save()
    c.translate(110, -240)
    c.rotate(-0.55 - head * 0.25 - offended * 0.25)
    block(c, -30, -150, 70, 170, white, d=12)
    # mane on neck
    for i in range(6):
        col = [hx("#ff7ac8"), hx("#b26bff"), hx("#6ec6ff")][i % 3]
        sw = per(t, 0.6, i * .15) * 12 * mane_wind - 10 * mane_wind
        rect(c, -52 + sw, -150 + i * 28, 28, 30, col, lw=2.5)
    c.translate(0, -150)
    c.rotate(0.95 + head * 0.15 + offended * 0.1)
    block(c, -20, -40, 150, 78, white, d=12)
    rect(c, 96, 6, 34, 30, white3, lw=3)  # muzzle
    rect(c, 116, 10, 8, 8, hx("#5a4a70"), outline=False)  # nostril
    if huff > 0:
        for k in range(3):
            ph = (huff * 2 + k / 3) % 1
            poly(c, [(150 + 60 * ph + 14 * math.cos(i * TAU / 6), 20 + 10 * ph + 14 * math.sin(i * TAU / 6))
                     for i in range(6)], (1, 1, 1), outline=False, alpha=(1 - ph) * huff)
    # eye: wink / offended / normal
    ex, ey = 40, -10
    if wink > 0.5:
        rect(c, ex - 12, ey, 26, 5, hx("#2a1840"), outline=False)
        for k in range(3):
            rect(c, ex - 12 + k * 10, ey - 8, 3, 8, hx("#2a1840"), outline=False)
    else:
        rect(c, ex - 12, ey - 13, 26, 26, (1, 1, 1), lw=3)
        rect(c, ex - 2, ey - 8, 13, 16, hx("#4b2a7a"), outline=False)
        rect(c, ex + 1, ey - 6, 5, 5, (1, 1, 1), outline=False)
        if offended > 0:
            poly(c, [(ex - 16, ey - 16), (ex + 18, ey - 16), (ex + 18, ey - 16 + 16 * offended), (ex - 16, ey - 4)],
                 white2, lw=2.5)
        rect(c, ex - 14, ey - 24 - 6 * offended, 30, 6, hx("#c7a7ff"), outline=False)
    # ear
    poly(c, [(0, -40), (20, -40), (8, -78)], white, lw=3)
    # pyramid horn (two facets) -> optional ice-cream scoop gag
    hx0, hy0 = 30, -40
    poly(c, [(hx0 - 18, hy0), (hx0 + 18, hy0), (hx0 + 4, hy0 - 120)], hx("#ffd36b"), lw=3)
    poly(c, [(hx0, hy0), (hx0 + 18, hy0), (hx0 + 4, hy0 - 120)], hx("#f0a93a"), outline=False)
    for k in range(4):
        yy = hy0 - 20 - k * 24
        c.set_source_rgb(*T(hx("#c97d1e")))
        c.set_line_width(3)
        c.move_to(hx0 - 14 + k * 3.5, yy)
        c.line_to(hx0 + 14 - k * 3, yy - 10)
        c.stroke()
    if cone > 0:
        c.save()
        c.translate(hx0 + 4, hy0 + 6)
        c.scale(cone, cone)
        c.rotate(math.pi)
        gem(c, 0, -14, 30, [hx("#ffb3d9"), hx("#ff8cc6"), hx("#ffd1e8")], n=7)
        c.restore()
    c.restore()
    c.restore()


def draw_moth(c, x, y, s, t, shades=0.0, cough=0.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    f = math.sin(t * TAU * 7)
    for side in (-1, 1):
        poly(c, [(0, 0), (side * 70, -40 - 30 * f), (side * 60, 25)], hx("#b8a99a"), lw=3)
        poly(c, [(0, 0), (side * 45, -10 - 20 * f), (side * 40, 20)], hx("#968676"), outline=False)
    block(c, -16, -24, 32, 52, hx("#8a7a6a"), d=6)
    rect(c, -10, -12, 7, 7, (1, 1, 1), outline=False)
    rect(c, 4, -12, 7, 7, (1, 1, 1), outline=False)
    c.set_source_rgb(*T(hx("#5c4c3c")))
    c.set_line_width(3)
    c.move_to(-6, -24); c.line_to(-16, -46)
    c.move_to(6, -24); c.line_to(16, -46)
    c.stroke()
    if shades > 0:
        dy = -60 * (1 - shades)
        for side in (-1, 1):
            rect(c, side * 11 - 9, -16 + dy, 18, 11, hx("#111111"), outline=False)
            rect(c, side * 11 - 6, -14 + dy, 4, 4, (1, 1, 1), outline=False)
        rect(c, -4, -14 + dy, 8, 4, hx("#111111"), outline=False)
    if cough > 0:
        for k in range(3):
            ph = (cough + k * .2) % 1
            poly(c, [(20 + 60 * ph + 8 * math.cos(i * TAU / 6), 8 - 10 * k + 8 * math.sin(i * TAU / 6)) for i in range(6)],
                 hx("#d8d0c4"), outline=False, alpha=1 - ph)
    c.restore()


def draw_owl(c, x, y, s, eyes_open, t):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    br = hx("#6b4a2f")
    poly(c, [(-50, 0), (50, 0), (56, -110), (30, -140), (-30, -140), (-56, -110)], br, lw=4)
    poly(c, [(-50, 0), (0, 0), (0, -140), (-30, -140), (-56, -110)], shade(br, 1.2), outline=False)
    poly(c, [(-40, -140), (-30, -170), (-14, -140)], br, lw=3)
    poly(c, [(40, -140), (30, -170), (14, -140)], br, lw=3)
    for side in (-1, 1):
        r = 20 + 10 * eyes_open
        gem(c, side * 24, -100, r, [hx("#ffe14d"), hx("#ffc400"), hx("#fff1a0")], n=8)
        if eyes_open > 0.2:
            rect(c, side * 24 - 6, -106, 12, 12, hx("#111111"), outline=False)
        else:
            rect(c, side * 24 - r, -102, 2 * r, 6, br, outline=False)
    poly(c, [(-8, -82), (8, -82), (0, -66)], hx("#ffb020"), lw=2)
    c.restore()


# ---------------------------------------------------------------- snacks

def snack(c, kind, x, y, s=1.0, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    if kind == "chips":
        poly(c, [(-34, -48), (34, -48), (40, 0), (34, 48), (-34, 48), (-40, 0)], hx("#ff3d3d"), lw=3.5)
        poly(c, [(-34, -48), (0, -48), (-40, 0)], hx("#ff6b6b"), outline=False)
        rect(c, -24, -16, 48, 30, hx("#ffd23f"), lw=2.5)
        for i in range(4):
            poly(c, [(-36 + i * 18, -48), (-27 + i * 18, -56), (-18 + i * 18, -48)], hx("#c42828"), outline=False)
    elif kind == "donut":
        gem(c, 0, 0, 40, [hx("#ff8ac2"), hx("#ff6fb0"), hx("#ffb3d9")], n=8)
        gem(c, 0, 0, 14, [hx("#3a2250"), hx("#2a1840")], n=6)
        for i in range(6):
            a = i * 1.1
            rect(c, 24 * math.cos(a) - 3, 24 * math.sin(a) - 3, 7, 4,
                 [hx("#4dd2ff"), hx("#ffe14d"), hx("#7cff6b")][i % 3], outline=False)
    elif kind == "pizza":
        poly(c, [(-40, -36), (40, -36), (0, 50)], hx("#ffcc4d"), lw=3.5)
        poly(c, [(-40, -36), (0, -36), (0, 50)], hx("#ffd970"), outline=False)
        rect(c, -44, -48, 88, 16, hx("#c97b2e"), lw=3)
        for px, py in [(-14, -18), (12, -14), (0, 12)]:
            rect(c, px - 7, py - 7, 14, 14, hx("#d9342b"), lw=2)
    elif kind == "cookie":
        gem(c, 0, 0, 36, [hx("#d9a066"), hx("#c98d4f"), hx("#e8b77d")], n=7)
        for px, py in [(-12, -10), (10, -14), (4, 10), (-10, 14), (16, 6)]:
            rect(c, px - 4, py - 4, 8, 8, hx("#4a2a14"), outline=False)
    elif kind == "candy":
        poly(c, [(-50, -18), (-24, 0), (-50, 18)], hx("#ff4dd2"), lw=3)
        poly(c, [(50, -18), (24, 0), (50, 18)], hx("#ff4dd2"), lw=3)
        block(c, -26, -20, 52, 40, hx("#9b5cff"), d=8)
    elif kind == "wrapper":
        poly(c, [(-30, -10), (-8, -18), (26, -12), (32, 8), (6, 16), (-24, 12)], hx("#ffd23f"), lw=3)
        poly(c, [(-30, -10), (-8, -18), (0, 0), (-24, 12)], hx("#ff3d3d"), outline=False)
    elif kind == "wrapper2":
        poly(c, [(-26, -12), (20, -16), (30, 6), (-6, 14), (-30, 6)], hx("#4dd2ff"), lw=3)
        poly(c, [(-26, -12), (2, -14), (-6, 14), (-30, 6)], hx("#9b5cff"), outline=False)
    c.restore()
