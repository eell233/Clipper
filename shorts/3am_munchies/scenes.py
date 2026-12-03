"""Sets, choreography, camera, captions -> one finished RGB frame."""
import math

import numpy as np
from PIL import Image

from paper import (W, H, C, Cam, Canvas, shade, mix, alpha, clamp, lerp, ease_io, ease_io5, ease_out,
                   ease_back, rng, down, drop_shadow, paper_grain, vignette, film_grain, light_map,
                   glow_add, paste_caption, rot)
from rig import Track, fk, draw_char, smears, DEFAULT, HOOD
import props as P
from timeline import *


# ======================================================================= poses
def M(p):
    """mirror a partial pose left<->right"""
    out = {}
    for k, v in p.items():
        if k.endswith("L") and k[:-1] in ("ua", "la", "ul", "ll", "h", "bk"):
            out[k[:-1] + "R"] = v
        elif k.endswith("R") and k[:-1] in ("ua", "la", "ul", "ll", "h", "bk"):
            out[k[:-1] + "L"] = v
        elif k in ("lean", "head", "face", "lookx", "rot"):
            out[k] = -v
        else:
            out[k] = v
    return out


STAND = dict(uaL=12, laL=8, uaR=12, laR=8, ulL=6, llL=0, ulR=6, llR=0, lean=0, head=0, rot=0, hL="open", hR="open", bkL=0, bkR=0)
LEGS0 = dict(ulL=6, llL=0, ulR=6, llR=0)
CROUCH = dict(ulL=64, llL=-118, ulR=64, llR=-118, uaL=36, laL=70, uaR=36, laR=70, lean=0, head=0, hL="flat", hR="flat")
SNEAK_A = dict(ulL=36, llL=-84, ulR=8, llR=-2, uaL=55, laL=95, uaR=30, laR=118, lean=7, head=-5, hL="flat", hR="flat")
SNEAK_B = M(SNEAK_A)
HOLD_PHONE = dict(uaL=8, laL=-128, uaR=8, laR=-128, hL="fist", hR="fist")


# ======================================================================= helpers
def beat_pulse(f, beats, length=12):
    """1 at the hit, decays to 0 over `length` frames"""
    best = 0.0
    for b in beats:
        d = f - B(b)
        if 0 <= d < length:
            best = max(best, 1 - d / length)
    return best


def punch(f, beats, amt=0.12):
    v = 0.0
    for b in beats:
        d = f - B(b)
        if 0 <= d <= 3:
            v = max(v, amt)
        elif 3 < d < 16:
            v = max(v, amt * (1 - ease_io((d - 3) / 13)))
    return v


def shake(f, beats, amp=14, length=7):
    for b in beats:
        d = f - B(b)
        if 0 <= d < length:
            r = rng(int(f) * 7 + 3)
            k = amp * (1 - d / length)
            return r.uniform(-k, k), r.uniform(-k, k)
    return 0.0, 0.0


class Layers:
    def __init__(self, cam, f):
        boil = f // 3
        self.cam = cam
        self.bg = Canvas(cam, boil)
        self.mid = Canvas(cam, boil)
        self.char = Canvas(cam, boil)
        self.fg = Canvas(cam, boil)
        self.emis = Canvas(cam, boil, rim=False)


def compose(L, ambient, lights, f, glow=1.0, base=C("#1a1a33")):
    img = Image.new("RGBA", (W, H), base)
    for cv, sh in ((L.bg, (4, 6, 5, 0.35)), (L.mid, (8, 12, 8, 0.5)), (L.char, (10, 14, 9, 0.55)), (L.fg, (8, 12, 8, 0.5))):
        if not cv.used:
            continue
        lay = down(cv)
        img.alpha_composite(drop_shadow(lay, sh[:2], sh[2], sh[3]))
        img.alpha_composite(lay)
    a = np.asarray(img.convert("RGB"), np.float32)
    g = paper_grain()
    ox = int(-L.cam.cx * L.cam.z) % 256
    oy = int(-L.cam.cy * L.cam.z) % 256
    a *= g[oy:oy + H, ox:ox + W, None]
    a *= light_map(L.cam, ambient, lights)
    if L.emis.used:
        a = glow_add(a, down(L.emis), strength=glow)
    a *= vignette()
    return a


def finish(a, f):
    a = a + film_grain(f)
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


# ======================================================================= BEDROOM set
WALL_B = C("#3d3f72")
WALL_B2 = C("#383a6a")
FLOOR_B = C("#4d3c55")
BED_WOOD = C("#6e4d72")
SHEET = C("#e7e0d6")
BLANKET = C("#8a6aa8")
BLANKET2 = C("#a283c0")
PILLOW = C("#dfe4f4")
PINK = C("#f2a7c3")
PINK_D = C("#d8789f")


def fairy_lights(L, n, x0, y0, x1, y1, sag, f, count=14, seed=1):
    pts = []
    for i in range(count + 1):
        t = i / count
        pts.append((lerp(x0, x1, t), lerp(y0, y1, t) + sag * 4 * t * (1 - t)))
    L.bg.line(n + "wire", pts, 2.5, C("#2a2440"))
    cols = [C("#ffcf7a"), C("#ffb0d0"), C("#ffe6a8"), C("#ff9fb8")]
    for i, (x, y) in enumerate(pts[1:-1]):
        tw = 0.65 + 0.35 * math.sin(2 * math.pi * (f / NF) * (3 + i % 4) + i * 1.7)
        c = cols[(i + seed) % 4]
        L.emis.ellipse(n + "b%d" % i, x, y + 9, 7, 10, alpha(c, 150 + 105 * tw))


def pink_tree(L, n, x, ybase, k, f):
    cv = L.mid
    cv.rect(n + "pot", x - 26 * k, ybase - 34 * k, x + 26 * k, ybase, C("#e8e0f0"), r=4)
    cv.rect(n + "trk", x - 8 * k, ybase - 52 * k, x + 8 * k, ybase - 30 * k, C("#8a5a5a"))
    for i, (w, y0, y1) in enumerate(((78, -50, -112), (62, -96, -150), (44, -136, -186))):
        cv.poly(n + "t%d" % i, [(x - w * k, ybase + y0 * k), (x + w * k, ybase + y0 * k), (x, ybase + y1 * k)], PINK if i % 2 == 0 else C("#f5b8cf"))
    P.sparkle(L.emis, n + "star", x, ybase - 190 * k, 20 * k, C("#ffe6a0"))
    for i, (dx, dy) in enumerate(((-30, -64), (24, -80), (-12, -112), (18, -128), (-6, -160), (40, -60))):
        tw = 0.6 + 0.4 * math.sin(2 * math.pi * f / NF * (5 + i) + i)
        L.emis.ellipse(n + "o%d" % i, x + dx * k, ybase + dy * k, 5 * k, 5 * k, alpha(C("#ffd6e6") if i % 2 else C("#fff0b0"), 140 + 115 * tw))


def rain(L, n, x0, y0, x1, y1, f, count=26):
    r = rng(5)
    hgt = y1 - y0
    for i in range(count):
        bx = r.uniform(x0 + 8, x1 - 8)
        ph = r.uniform(0, 1)
        sp = int(r.integers(18, 30))            # whole number of passes per 60 s -> loops
        y = y0 + ((ph + sp * f / NF) % 1.0) * hgt
        ln = r.uniform(18, 34)
        ya, yb = y, min(y + ln, y1 - 4)
        if yb - ya > 4:
            L.bg.line(n + "r%d" % i, [(bx, ya), (bx - 4, yb)], 2.2, C("#9fb6e8", 170), jit=0.6)
    for i in range(10):
        q = (r.uniform(x0 + 10, x1 - 10), r.uniform(y0 + 10, y1 - 10))
        L.bg.ellipse(n + "d%d" % i, q[0], q[1], 3.5, 4.5, C("#b9c9f0", 150), rim=False)


def draw_bedroom(L, f, blanket_front=True, phone_on_bed=False, plate_on_stand=False, sandwich_on_stand=False):
    bg, mid, fg = L.bg, L.mid, L.fg
    bg.rect("bwall", -400, -300, 1500, 1260, WALL_B, rim=False)
    for i in range(8):
        bg.rect("bstripe%d" % i, -340 + i * 240, -300, -250 + i * 240, 1260, WALL_B2, rim=False, cut=2.5)
    # window + rain
    bg.rect("winf", 52, 330, 392, 742, C("#e6d7bf"), r=6)
    bg.rect("wing", 72, 350, 372, 722, C("#1b2350"), rim=False)
    bg.ellipse("moon", 300, 420, 36, 36, C("#f4ecd0"), rim=False)
    bg.ellipse("moonc", 316, 410, 32, 32, C("#1b2350"), rim=False)
    rain(L, "rn", 72, 350, 372, 722, f)
    bg.rect("winx", 214, 350, 230, 722, C("#e6d7bf"), rim=False)
    bg.rect("winy", 72, 528, 372, 544, C("#e6d7bf"), rim=False)
    bg.rect("sill", 36, 738, 410, 760, C("#d8c6aa"))
    bg.poly("curL", [(20, 300), (96, 300), (70, 520), (90, 800), (10, 800)], C("#b06f93"))
    bg.poly("curR", [(350, 300), (424, 300), (434, 800), (356, 800), (378, 520)], C("#b06f93"))
    bg.rect("rod", 0, 292, 450, 304, C("#2c2440"), rim=False)
    # poster (original art: moon over waves)
    bg.rect("post", 820, 380, 1010, 640, C("#e9dcc6"), r=3)
    bg.rect("posti", 836, 396, 994, 600, C("#556aa8"), rim=False)
    bg.ellipse("postm", 915, 470, 34, 34, C("#f3c98a"), rim=False)
    bg.poly("postw", [(836, 560), (870, 540), (905, 560), (940, 540), (994, 560), (994, 600), (836, 600)], C("#3d4c86"), rim=False)
    fairy_lights(L, "fl", -20, 250, 1100, 260, 120, f)
    # floor + rug
    bg.rect("bfloor", -400, 1250, 1500, 2400, FLOOR_B, rim=False)
    for i in range(6):
        bg.line("plank%d" % i, [(-400, 1300 + i * 110), (1500, 1300 + i * 110)], 2.5, C("#3f3147"))
    bg.ellipse("rug", 540, 1520, 380, 70, C("#93608a"))
    bg.ellipse("rug2", 540, 1520, 320, 50, C("#a87298"), rim=False)
    # nightstand left with the pink tree, lamp-stand right
    mid.rect("ns", 20, 1010, 190, 1290, C("#5b4466"), r=6)
    mid.rect("nsd", 36, 1070, 174, 1150, C("#4e3a58"), r=4)
    pink_tree(L, "tree", 105, 1010, 0.9, f)
    mid.rect("ns2", 880, 1010, 1060, 1290, C("#5b4466"), r=6)
    mid.rect("ns2d", 896, 1070, 1044, 1150, C("#4e3a58"), r=4)
    if plate_on_stand:
        mid.ellipse("nsplate", 960, 1004, 70, 12, P.PLATE)
    if sandwich_on_stand:
        y = 996
        for kd in ("bread", "cheese", "meat", "mac", "chips", "top"):
            y = P.stack_layer(mid, "nss" + kd, kd, 960, y, 0.42)
    # bed
    mid.rect("hb", 210, 800, 870, 1120, BED_WOOD, r=26)
    mid.rect("hbp", 240, 830, 840, 1000, shade(BED_WOOD, 1.12), r=18, rim=False)
    mid.ellipse("pil", 540, 985, 190, 58, PILLOW)
    mid.rect("mat", 196, 1060, 884, 1140, SHEET, r=14)
    mid.rect("bedL", 214, 1240, 244, 1290, C("#4a344e"), rim=False)
    mid.rect("bedR", 836, 1240, 866, 1290, C("#4a344e"), rim=False)
    if phone_on_bed:
        mid.rect("pob", 700, 1066, 770, 1080, P.PHONE, r=4)
    cv = fg if blanket_front else mid
    cv.poly("blk", [(186, 1094), (360, 1080), (540, 1092), (720, 1078), (894, 1094), (900, 1252), (180, 1252)], BLANKET)
    cv.poly("blkf", [(180, 1180), (900, 1180), (900, 1252), (180, 1252)], BLANKET2, rim=False)
    for i in range(5):
        cv.line("blkl%d" % i, [(260 + i * 140, 1100), (250 + i * 140, 1176)], 3, shade(BLANKET, 0.85))


BED_BASE = dict(x=540.0, y=1104.0, s=1.0, lid=0.55, looky=0.75, lookx=0.0, head=3.0, **HOLD_PHONE,
                ulL=80, llL=-80, ulR=80, llR=-80)
_J0 = fk(dict(DEFAULT, **BED_BASE))
EYES0 = _J0["eyes"]
HOOK_CAM = (float(EYES0[0]), float(EYES0[1]) + 12.0, 9.6)
ROOM_CAM = (540.0, 960.0, 1.0)


def phone_pos(J):
    return (J["handL"] + J["handR"]) / 2 + np.array([0, -18.0]) * J["s"]


def bed_track_intro():
    t = Track(BED_BASE)
    t.key(B(EYES_SNAP), dur=3, lid=0.0, wide=1.0, looky=-0.1, brow=1.0, head=0)
    t.key(B(6.2), dur=14, ease="io", lid=0.42, wide=0.0, brow=0.0, looky=0.0)
    t.key(B(8), dur=5, uaL=20, laL=-70, uaR=40, laR=-40, hR="open", hL="flat")       # puts phone down
    t.key(B(9), dur=4, head=-2, lookx=0.0, uaR=18, laR=-60, hR="flat")
    # one smooth silent roll out of bed -> crouch
    t.key(B(ROLL_LAND), dur=B(ROLL_LAND - ROLL_START), ease="io", arc=170, gy=1530, x=540, rot=-360, s=1.12, **CROUCH)
    t.key(B(12), dur=4, face=0.8, lookx=1.0, head=4)
    t.key(B(13), dur=4, gy=1530, **SNEAK_A, face=0.7)
    t.key(B(14), dur=5, gy=1530, x=860, **SNEAK_B, face=0.7)
    t.key(B(14.6), dur=5, gy=1530, x=1300, **SNEAK_A, face=0.7)
    return t


def bed_track_outro():
    t = Track(dict(dict(BED_BASE, **SNEAK_B), x=1300.0, s=1.12, face=-0.7, lid=0.42, looky=0.0, uaR=-20, laR=-110, hR="fist"))
    t.key(B(80), dur=1, gy=1530, x=1300)
    t.key(B(80.5), dur=6, ease="out", gy=1530, x=760, **dict(SNEAK_A, uaR=-20, laR=-110, hR="fist"))
    land = dict(BED_BASE)
    land.update(face=0.0, lookx=0.0, looky=0.0, lid=0.42, uaR=-10, laR=-150, hR="fist", uaL=20, laL=-60, hL="flat")
    t.key(B(BED_SLIDE), dur=10, ease="out", arc=140, **land)
    t.key(B(BITE - 0.25), dur=4, uaR=-25, laR=-150, jaw=0.9, head=-3)
    t.key(B(BITE), dur=2, ease="out", jaw=0.0, head=2)
    t.key(B(BITE + 0.25), dur=3, jaw=0.35)
    t.key(B(BITE + 0.5), dur=3, jaw=0.0)
    t.key(B(BITE + 0.75), dur=3, jaw=0.3)
    t.key(B(EXHALE), dur=10, ease="io", jaw=0.0, lid=0.78, lean=-4, head=7, uaR=8, laR=-100)
    t.key(B(84), dur=6, uaR=95, laR=0, hR="open", lean=-2)                 # sandwich onto the nightstand
    t.key(B(84.6), dur=6, uaR=60, laR=-60, hR="fist")
    t.key(B(PHONE_UP), dur=10, ease="io", **dict(DEFAULT, **{k: v for k, v in BED_BASE.items()}))
    return t


TR_BED_IN = bed_track_intro()
TR_BED_OUT = bed_track_outro()


def scene_bedroom(f, outro):
    if not outro:
        tr = TR_BED_IN
        if f < 92:
            cx, cy, z = HOOK_CAM
        else:
            u = ease_io5((f - 92) / 40)
            cx = lerp(HOOK_CAM[0], ROOM_CAM[0], u)
            cy = lerp(HOOK_CAM[1], ROOM_CAM[1], u)
            z = HOOK_CAM[2] * (ROOM_CAM[2] / HOOK_CAM[2]) ** u
        sx = sy = 0.0
        # stomach growl: shake
        g0, g1 = B(GROWL), B(2.6)
        if g0 <= f < g1:
            r = rng(f * 13)
            k = 7 * math.sin(math.pi * (f - g0) / (g1 - g0))
            sx, sy = r.uniform(-k, k), r.uniform(-k, k)
        pk = punch(f, [EYES_SNAP], 0.06)
        z *= 1 + pk
    else:
        tr = TR_BED_OUT
        b = f / FPB
        if f < B(81.4):
            cx, cy, z = ROOM_CAM
        else:
            mcam = (540.0, 900.0, 2.1)
            u = ease_out((f - B(81.4)) / 5)
            cam1 = tuple(lerp(ROOM_CAM[i], mcam[i], u) for i in range(2)) + (ROOM_CAM[2] * (mcam[2] / ROOM_CAM[2]) ** u,)
            if f >= B(PUSH[0]):
                u2 = ease_io5((f - B(PUSH[0])) / (B(PUSH[1]) - B(PUSH[0])))
                cx = lerp(mcam[0], HOOK_CAM[0], u2)
                cy = lerp(mcam[1], HOOK_CAM[1], u2)
                z = mcam[2] * (HOOK_CAM[2] / mcam[2]) ** u2
            else:
                cx, cy, z = cam1
        sx = sy = 0.0
    cam = Cam(cx, cy, z, sx, sy)
    L = Layers(cam, f)
    p = tr.at(f)
    if not outro and B(GROWL) <= f < B(2.6):
        p["rot"] += 1.2 * math.sin(f * 2.3)
    in_bed = (not outro and f < B(ROLL_START) + 4) or (outro and f >= B(BED_SLIDE) - 1)
    phone_hand = (not outro and f < B(8)) or (outro and f >= B(PHONE_UP) - 4)
    draw_bedroom(L, f, blanket_front=in_bed, phone_on_bed=(not outro and f >= B(8)),
                 plate_on_stand=outro, sandwich_on_stand=(outro and f >= B(84.4)))
    J = smears(L.char, tr, f) if not in_bed else fk(p)
    J = draw_char(L.char, p)
    lights = [(220, 520, 700, (0.10, 0.14, 0.28), 1.3), (540, 280, 820, (0.24, 0.15, 0.06), 1.2),
              (105, 900, 260, (0.22, 0.08, 0.14), 1.5)]
    glow_amt = 0.0
    if phone_hand:
        pp = phone_pos(J)
        glow_amt = 1.0
        if outro:
            glow_amt = clamp((f - (B(PHONE_UP) - 6)) / 6)
        P.phone(L.char, L.emis, "phone", pp[0], pp[1] + 6, 0.62 * p["s"], ang=0.0, glow=glow_amt)
        lights.append((float(pp[0]), float(pp[1]) - 30, 250, (0.50 * glow_amt, 0.62 * glow_amt, 0.88 * glow_amt), 1.4))
    if outro and f < B(84.4):
        # sandwich in right hand
        h = J["handR"]
        y = h[1] + 24
        for kd in ("bread", "cheese", "meat", "mac", "chips", "top"):
            y = P.stack_layer(L.char, "hs" + kd, kd, h[0], y, 0.42)
        if f >= B(BITE):
            P.burst(L.fg, "crumb", J["mouth"][0], J["mouth"][1] + 10, f - B(BITE), count=12, speed=7, grav=0.5,
                    cols=[P.CRUST, P.CHIP, P.BREAD], size=5, life=18, seed=3)
    # growl shake lines (hook)
    if not outro and B(GROWL) <= f < B(2.8):
        e = EYES0
        a = math.sin(math.pi * (f - B(GROWL)) / (B(2.8) - B(GROWL)))
        for i, (dx, dy, ang) in enumerate(((-58, 70, 0.9), (60, 72, -0.9), (-64, 40, 1.2), (66, 42, -1.2), (-44, 104, 0.6), (46, 104, -0.6))):
            ln = 18 * a
            ox, oy = e[0] + dx, e[1] + dy
            jj = rng(f // 2 * 31 + i).uniform(-2, 2, 2)
            zig = [(ox + jj[0], oy + jj[1])]
            for k in range(1, 5):
                zig.append((ox + math.cos(ang) * ln * k / 4 * (1 if dx > 0 else -1) + (2.4 if k % 2 else -2.4),
                            oy - math.sin(abs(ang)) * ln * k / 4 + (2.4 if k % 2 else -2.4)))
            L.fg.line("shk%d" % i, zig, 1.6, C("#fff3d6", 230), jit=0.4)
    ambient = (0.36, 0.38, 0.62)
    return L, ambient, lights


# ======================================================================= HALLWAY set
def draw_hall(L, f):
    bg, mid = L.bg, L.mid
    bg.rect("hwall", -600, -300, 3200, 1480, C("#3a3a6c"), rim=False)
    bg.rect("hwain", -600, 1160, 3200, 1480, C("#323260"), rim=False)
    bg.rect("htrim", -600, 1150, 3200, 1166, C("#cbbfae"))
    bg.rect("hbase", -600, 1450, 3200, 1484, C("#cbbfae"))
    bg.rect("hfloor", -600, 1480, 3200, 2400, C("#4a3a50"), rim=False)
    for i in range(5):
        bg.line("hpl%d" % i, [(-600, 1540 + i * 120), (3200, 1540 + i * 120)], 2.5, C("#3e3045"))
    # pink garland (pinksmas)
    pts = []
    for i in range(41):
        t = i / 40
        x = lerp(-500, 3100, t)
        pts.append((x, 560 + 50 * abs(math.sin(t * math.pi * 9))))
    bg.line("gar", pts, 7, PINK_D)
    for i, (x, y) in enumerate(pts[::3]):
        bg.ellipse("gb%d" % i, x, y + 18, 13, 13, PINK if i % 2 else C("#fbd3e2"))
    # pictures
    for i, (x, y) in enumerate(((330, 830), (1880, 810), (2280, 860))):
        bg.rect("pf%d" % i, x - 90, y - 70, x + 90, y + 70, C("#d9c7a8"), r=3)
        bg.rect("pi%d" % i, x - 74, y - 54, x + 74, y + 54, C("#5f6fb0") if i != 1 else C("#9a6fa8"), rim=False)
        if i == 0:
            bg.poly("mtn", [(x - 74, y + 54), (x - 20, y - 20), (x + 20, y + 20), (x + 40, y), (x + 74, y + 54)], C("#3c4a86"), rim=False)
        elif i == 1:
            bg.ellipse("hrt1", x - 14, y - 6, 18, 18, PINK, rim=False)
            bg.ellipse("hrt2", x + 14, y - 6, 18, 18, PINK, rim=False)
            bg.poly("hrt3", [(x - 31, y), (x + 31, y), (x, y + 34)], PINK, rim=False)
        else:
            bg.ellipse("sun", x, y, 26, 26, C("#f2c47a"), rim=False)
    # bedroom door with Zzz
    mid.rect("dfr", 1080, 690, 1390, 1480, C("#d6c7b0"))
    mid.rect("door", 1102, 712, 1368, 1480, C("#7b5c80"))
    mid.rect("dp1", 1130, 750, 1340, 1060, C("#6e5074"), r=4, rim=False)
    mid.rect("dp2", 1130, 1100, 1340, 1440, C("#6e5074"), r=4, rim=False)
    mid.ellipse("knob", 1140, 1110, 14, 14, C("#e2c27a"))
    for i in range(3):
        ph = ((f / 40.0) + i / 3.0) % 1.0
        x = 1380 + ph * 90 + math.sin(ph * 6 + i) * 12
        y = 760 - ph * 230
        op = clamp(min(ph * 5, (1 - ph) * 3))
        L.mid.text("z%d_%d" % (i, int(f / 40.0 + i / 3.0)), "Z", x, y, 40 + 34 * ph, C("#e2dcf6", int(255 * op)), ang=12)
    # nightlight
    mid.rect("nl", 640, 1376, 676, 1420, C("#e8e0d0"), r=6)
    L.emis.ellipse("nlg", 658, 1392, 12, 14, C("#ffd78f"))
    # kitchen doorway at the end
    mid.rect("kdf", 2580, 690, 2880, 1480, C("#d6c7b0"))
    mid.rect("kd", 2600, 712, 2860, 1480, C("#1d2246"), rim=False)
    lights = [(658, 1390, 420, (0.45, 0.30, 0.12), 1.6), (2730, 1200, 600, (0.06, 0.10, 0.22), 1.2)]
    return lights


def hall_track():
    t = Track(dict(DEFAULT, x=-220.0, s=1.25, face=0.75, lookx=0.6, lid=0.45, **SNEAK_B))
    t.key(B(15), dur=1, gy=1480)
    x = -220
    for i, b in enumerate(HALL_STEPS):
        x += 240
        pose = SNEAK_A if i % 2 == 0 else SNEAK_B
        t.key(B(b), dur=5, gy=1480, x=x, **dict(pose, lean=(7 if i % 2 == 0 else -3)))
    surf = dict(ulL=26, llL=-6, ulR=26, llR=-6, uaL=82, laL=10, uaR=82, laR=-10, lean=-9, head=-4, hL="flat", hR="flat")
    t.key(B(SLIDE[0]) + 3, dur=4, gy=1480, x=x + 120, **surf)
    t.key(B(SLIDE[1]), dur=B(SLIDE[1] - SLIDE[0]) - 3, ease="out", gy=1480, x=x + 980, **dict(surf, lean=-14))
    return t


def back_track():
    holdR = dict(uaR=30, laR=-80, hR="fist")
    t = Track(dict(DEFAULT, x=2500.0, s=1.25, face=-0.75, lookx=-0.6, lid=0.45, **dict(SNEAK_A, **holdR)))
    t.key(B(76.5), dur=1, gy=1480)
    x = 2500
    for i, b in enumerate(BACK_STEPS):
        x -= 330
        pose = dict(SNEAK_B if i % 2 == 0 else SNEAK_A)
        pose.update(holdR)
        t.key(B(b), dur=4, gy=1480, x=x, **pose)
    return t


TR_HALL = hall_track()
TR_BACK = back_track()


def smooth_x(tr, f, win=14):
    return sum(tr.at(f + d)["x"] for d in range(-win, win + 1, 2)) / (win + 1)


def scene_hall(f, back):
    tr = TR_BACK if back else TR_HALL
    cx = smooth_x(tr, f) + (-90 if back else 110)
    cam = Cam(cx, 1000, 1.0)
    L = Layers(cam, f)
    lights = draw_hall(L, f)
    p = tr.at(f)
    smears(L.char, tr, f, thresh=22)
    J = draw_char(L.char, p)
    if back:
        h = J["handR"]
        P.plate(L.char, "bpl", h[0], h[1] - 6, 0.55)
        y = h[1] - 12
        for kd in ("bread", "cheese", "meat", "mac", "chips", "top"):
            y = P.stack_layer(L.char, "bs" + kd, kd, h[0], y, 0.5)
    # sock-slide speed lines
    if not back and B(SLIDE[0]) <= f < B(SLIDE[1]):
        for i in range(5):
            y = 1300 + i * 40
            x1 = p["x"] - 110
            ln = 260 * (1 - (f - B(SLIDE[0])) / B(SLIDE[1] - SLIDE[0]))
            L.fg.line("ssl%d" % i, [(x1 - ln - i * 30, y), (x1 - i * 20, y)], 4, C("#f1e4c8", 170))
    return L, (0.34, 0.36, 0.60), lights


# ======================================================================= KITCHEN set
KWALL = C("#353a6c")
CAB = C("#5d507f")
COUNTER_TOP = C("#e4d3b7")
COUNTER_F = C("#6a5a8c")
FRIDGE = C("#cfd9e9")
FRIDGE_IN = C("#8fbfe6")
ITEM_SPOTS = [(990, 1166), (1062, 1166), (1130, 1166), (1196, 1166), (2010, 1166)]   # where tossed items land
TOWER_X = 900
SANDX, SANDY = 1330, 1170
KCHAR_X = 1560


def draw_kitchen_bg(L, f, door=0.0, shelf_items=(True,) * 5, door_bottles=(True,) * 3):
    bg, mid = L.bg, L.mid
    bg.rect("kwall", -400, -300, 2600, 1500, KWALL, rim=False)
    bg.rect("tiles", 870, 860, 2140, 1172, C("#454c84"), rim=False)
    for i in range(1, 5):
        bg.line("th%d" % i, [(870, 860 + i * 62), (2140, 860 + i * 62)], 2, C("#3a4176"))
    for i in range(1, 21):
        off = 31 if (i % 2) else 0
        bg.line("tv%d" % i, [(870 + i * 63, 860), (870 + i * 63, 1172)], 2, C("#3a4176"))
    bg.rect("ucab", 870, 360, 2140, 650, CAB, r=6)
    for i in range(5):
        bg.rect("ucd%d" % i, 890 + i * 250, 380, 1110 + i * 250, 630, shade(CAB, 1.1), r=4, rim=False)
        bg.ellipse("uck%d" % i, 1090 + i * 250 - (180 if i % 2 else 0), 600, 8, 8, C("#e0c27c"), rim=False)
    L.emis.rect("ucl", 900, 650, 2110, 662, C("#ffd28c"), rim=False)
    fairy_lights(L, "kfl", 860, 344, 2150, 344, 40, f, count=16, seed=2)
    # clock at 3:00
    bg.ellipse("clk", 690, 300, 56, 56, C("#efe4cf"))
    bg.line("clkh", [(690, 300), (726, 300)], 7, C("#2a2238"))
    bg.line("clkm", [(690, 300), (690, 256)], 5, C("#2a2238"))
    bg.ellipse("clkc", 690, 300, 6, 6, C("#d95b6a"), rim=False)
    bg.rect("kfloor", -400, 1496, 2600, 2400, C("#3f3b5e"), rim=False)
    for i in range(-3, 22):
        for j in range(4):
            if (i + j) % 2 == 0:
                bg.rect("tl%d_%d" % (i, j), i * 120, 1500 + j * 110, i * 120 + 120, 1610 + j * 110, C("#4a4670"), rim=False, cut=0.6)
    # fridge
    mid.rect("fbody", 116, 556, 504, 1500, shade(FRIDGE, 0.86), r=18)
    if door > 0.02:
        mid.rect("fin", 140, 584, 480, 1474, FRIDGE_IN, r=10, rim=False)
        for y in (800, 1020, 1240):
            mid.rect("fsh%d" % y, 146, y, 474, y + 10, C("#eaf6ff"), rim=False)
        mid.rect("fcr", 160, 1270, 460, 1460, C("#9dcbef"), r=8, rim=False)
        if shelf_items[0]:
            P.loaf(mid, "sl0", 230, 800, 0.8)
        if shelf_items[1]:
            P.cheese(mid, "sl1", 380, 970, 0.6)
        if shelf_items[2]:
            P.meat(mid, "sl2", 240, 984, 0.62)
        if shelf_items[3]:
            P.mac_box(mid, "sl3", 240, 1200, 0.8)
        if shelf_items[4]:
            P.chips_bag(mid, "sl4", 390, 1186, 0.75)
        mid.ellipse("jug", 420, 760, 30, 40, C("#f4f7fb"))
    x0 = lerp(120, 18, door)
    x1 = lerp(500, 136, door)
    mid.rect("fdoor", x0, 560, x1, 1496, FRIDGE if door < 0.5 else C("#e4ecf6"), r=16)
    if door < 0.5:
        mid.line("fsplit", [(x0 + 6, 860), (x1 - 6, 860)], 3, shade(FRIDGE, 0.8))
        hx = x1 - 30 * (1 - door)
        mid.rect("fh1", hx - 8, 640, hx + 8, 820, C("#9aa6bd"), r=6)
        mid.rect("fh2", hx - 8, 900, hx + 8, 1140, C("#9aa6bd"), r=6)
        # magnets: pink bow, a doodle, a star
        mid.ellipse("mg1", x0 + 80, 960, 18, 12, PINK)
        mid.ellipse("mg1b", x0 + 104, 960, 18, 12, PINK)
        mid.rect("mg2", x0 + 150, 1000, x0 + 240, 1100, C("#f6f1e6"), r=2)
        mid.line("mg2l", [(x0 + 165, 1080), (x0 + 190, 1030), (x0 + 220, 1070)], 3, C("#5a7bd0"))
        P.sparkle(mid, "mg3", x0 + 110, 1200, 22, C("#f2c84b"))
    else:
        for y in (700, 940, 1180):
            mid.rect("fds%d" % y, x0 + 6, y, x1 - 6, y + 12, C("#c9d6e6"), rim=False)
        for i, (bx, col) in enumerate(((44, P.KETCH), (77, P.MUST), (110, P.SAUCE))):
            if door_bottles[i]:
                P.bottle(mid, "db%d" % i, bx, 664, 0.62, col=col)
    return


def draw_counter(L, f, items_on_counter, tower, stack, glow=0.0):
    fg = L.fg
    fg.rect("ctop", 856, 1162, 2140, 1196, COUNTER_TOP, r=4)
    fg.rect("cfront", 868, 1196, 2128, 1580, COUNTER_F)
    fg.rect("ckick", 880, 1550, 2116, 1580, shade(COUNTER_F, 0.7), rim=False)
    for i in range(5):
        fg.rect("cd%d" % i, 886 + i * 250, 1216, 1106 + i * 250, 1480, shade(COUNTER_F, 1.08), r=6, rim=False)
        fg.rect("ch%d" % i, 1060 + i * 250 - (130 if i % 2 else 0), 1236, 1074 + i * 250 - (130 if i % 2 else 0), 1300, C("#e0c27c"), r=4, rim=False)
    drawers = {0: P.loaf, 1: P.cheese, 2: P.meat, 3: P.mac_box, 4: P.chips_bag}
    for i, on in enumerate(items_on_counter):
        if on:
            x, y = ITEM_SPOTS[i]
            if i == 0:
                P.loaf(fg, "ci0", x, y, 0.62)
            elif i == 1:
                P.cheese(fg, "ci1", x, y - 30, 0.55)
            elif i == 2:
                P.meat(fg, "ci2", x, y - 26, 0.6)
            elif i == 3:
                P.mac_box(fg, "ci3", x, y - 34, 0.75)
            elif i == 4:
                P.chips_bag(fg, "ci4", x, y - 48, 0.7)
    for i, (bx, by, ang, col) in enumerate(tower):
        P.bottle(fg, "tw%d" % i, bx, by, 0.9, ang=ang, col=col)
    if stack is not None:
        P.plate(fg, "splate", SANDX, SANDY, 0.95)
        y = SANDY - 8
        kinds, drop = stack
        for j, kd in enumerate(kinds):
            dy = drop[j] if j < len(drop) else 0.0
            y = P.stack_layer(fg, "st" + kd, kd, SANDX, y + 0, 1.0) if dy == 0 else _drop_layer(fg, kd, y, dy)
        if glow > 0:
            top = y
            L.emis.poly("sglow", [(SANDX - 130, SANDY - 6), (SANDX + 130, SANDY - 6), (SANDX + 120, top - 6), (SANDX - 120, top - 6)],
                        C("#ffd9a0", int(70 * glow)), rim=False)
    return


def _drop_layer(cv, kd, ybot, dy):
    yt = P.stack_layer(cv, "st" + kd, kd, SANDX, ybot - dy, 1.0)
    return yt + dy


# ---- fridge choreography
REACH = dict(uaL=94, laL=2, uaR=34, laR=-70, lean=-12, head=4, hL="open", hR="fist", ulL=22, llL=-6, ulR=6, llR=0, rot=0)
GRAB_POSES = [
    dict(uaL=165, laL=8, uaR=78, laR=-96, ulR=46, llR=-92, ulL=4, llL=0, lean=-5, head=-4, hL="fist", hR="flat"),
    dict(uaL=96, laL=-4, uaR=96, laR=-110, ulL=42, llL=-44, ulR=42, llR=-44, lean=0, head=3, hL="fist", hR="fist"),
    dict(uaL=140, laL=36, uaR=26, laR=-120, ulL=-4, llL=0, ulR=24, llR=-30, lean=9, head=-6, hL="fist", hR="flat", rot=3),
    dict(uaL=166, laL=-24, uaR=166, laR=-24, ulL=30, llL=-20, ulR=30, llR=-20, lean=0, head=0, hL="fist", hR="fist", rot=0),
    dict(uaL=122, laL=20, uaR=58, laR=36, ulL=6, llL=0, ulR=84, llR=-6, lean=-12, head=6, hL="fist", hR="flat", rot=0),
]
CATCH_POSES = [
    dict(uaL=58, laL=-20, uaR=30, laR=-60, ulL=30, llL=-30, ulR=30, llR=-30, lean=-4, head=0, hL="fist", hR="fist", rot=0),
    dict(uaL=58, laL=-20, uaR=100, laR=10, ulL=30, llL=-30, ulR=30, llR=-30, lean=4, head=0, hL="fist", hR="fist"),
    dict(uaL=58, laL=-20, uaR=100, laR=10, ulL=62, llL=-126, ulR=4, llR=0, lean=2, head=0, hL="fist", hR="fist"),
]
STACK_POSE = dict(uaL=60, laL=-150, uaR=88, laR=-4, ulL=34, llL=-30, ulR=34, llR=-30, lean=8, head=-3, hL="flat", hR="flat")
SHH_POSE = dict(uaR=-28, laR=-152, hR="point", uaL=24, laL=40, hL="flat", head=-6, face=-0.75, lookx=-1.0, lean=-3,
                ulL=26, llL=-50, ulR=8, llR=-4, rot=0)
FCHAR_X = 760
FGY = 1500


def fridge_track():
    t = Track(dict(DEFAULT, x=-120.0, s=1.25, lid=0.45, face=0.0, **dict(ulL=26, llL=-6, ulR=26, llR=-6, uaL=82, laL=10, uaR=82, laR=-10, lean=-12, hL="flat", hR="flat")))
    t.key(510, dur=1, gy=FGY)
    t.key(B(25.6), dur=10, ease="out", gy=FGY, x=FCHAR_X, lean=-4)
    t.key(B(FRIDGE_OPEN), dur=4, gy=FGY, **REACH)
    t.key(B(FRIDGE_OPEN + 0.5), dur=4, gy=FGY, **dict(STAND, uaR=20, laR=-30))
    for i, g in enumerate(GRABS):
        t.key(B(g - 0.5), dur=4, gy=FGY, **REACH)
        t.key(B(g), dur=4, gy=FGY, **GRAB_POSES[i])
    for i, c in enumerate(CATCHES):
        t.key(B(c), dur=4, gy=FGY, **CATCH_POSES[i])
    t.key(B(STACK), dur=4, gy=FGY, **STACK_POSE)
    t.key(B(CONFETTI) + 2, dur=4, gy=FGY, **SHH_POSE)
    t.key(B(FRIDGE_CLOSE), dur=4, gy=FGY, **dict(REACH, face=-0.3, lookx=0))
    t.key(B(39.75), dur=5, gy=FGY, x=FCHAR_X + 260, **dict(SNEAK_A, face=0.7, lookx=1))
    return t


TR_FRIDGE = fridge_track()
BOTTLE_COLS = [P.KETCH, P.MUST, P.SAUCE]


def bottle_state(f, J_of):
    """returns list of (x, y, ang) per bottle or None (in door/in tower)"""
    out = []
    for i in range(3):
        bstart = B(BOTTLE_FALL) + i * 4
        catch_f = B(CATCHES[i])
        door = (44 + 33 * i, 664)
        if f < bstart:
            out.append(("door", None))
            continue
        tw_f = B(STACK) - 2 + i * 2
        tower_pos = (TOWER_X, 1180 - 44 * 0.9 - i * 88, 0.0)
        if f >= tw_f + 5:
            out.append(("tower", tower_pos))
            continue
        if f >= catch_f:
            Jc = J_of(f)
            if i == 0:
                h = Jc["handL"]
            elif i == 1:
                h = Jc["handR"]
            else:
                h = Jc["ankL"] + np.array([-6, -30])
            if f >= tw_f:
                u = ease_out((f - tw_f) / 5)
                out.append(("air", (lerp(h[0], tower_pos[0], u), lerp(h[1] - 10, tower_pos[1], u) - 120 * math.sin(math.pi * u), (1 - u) * 6.28)))
            else:
                out.append(("held", (h[0], h[1] - 14, 0.0)))
            continue
        # tumbling fall toward the catch point
        Jc = J_of(catch_f)
        tgt = Jc["handL"] if i == 0 else Jc["handR"] if i == 1 else Jc["ankL"] + np.array([-6, -30])
        u = (f - bstart) / max(1, catch_f - bstart)
        x = lerp(door[0], tgt[0], u)
        y = lerp(door[1], tgt[1] - 14, u * u) - 220 * math.sin(math.pi * u) * (1 - u)
        out.append(("air", (x, y, u * (7 + 2 * i))))
    return out


def scene_fridge(f):
    # whip pan toward the counter at the end
    cx = 570
    if f >= B(39.5):
        cx = lerp(570, 1450, ease_io((f - B(39.5)) / 10))
    cam = Cam(cx, 1000, 1.0)
    L = Layers(cam, f)
    door = 0.0
    if f >= B(FRIDGE_OPEN):
        door = ease_back((f - B(FRIDGE_OPEN)) / 5, 1.4)
    if f >= B(FRIDGE_CLOSE):
        door = 1 - ease_out((f - B(FRIDGE_CLOSE)) / 5)
    door = clamp(door, 0, 1.05)
    shelf = tuple(f < B(GRABS[i] - 0.5) + 3 for i in range(5))
    tr = TR_FRIDGE
    bst = bottle_state(f, lambda ff: fk(tr.at(ff)))
    draw_kitchen_bg(L, f, door=min(door, 1.0), shelf_items=shelf, door_bottles=tuple(b[0] == "door" for b in bst))
    landed = []
    for i, g in enumerate(GRABS):
        landed.append(f >= B(g) + 14)
    tower = [(p[0], p[1], p[2], BOTTLE_COLS[i]) for i, (st, p) in enumerate(bst) if st == "tower"]
    draw_counter(L, f, landed, tower, None)
    p = tr.at(f)
    smears(L.char, tr, f, thresh=24)
    J = draw_char(L.char, p)
    # items: in hand / flying to the counter
    drawers = [lambda cv, n, x, y, a: P.loaf(cv, n, x, y + 30, 0.6),
               lambda cv, n, x, y, a: P.cheese(cv, n, x, y, 0.55, a),
               lambda cv, n, x, y, a: P.meat(cv, n, x, y, 0.6, a),
               lambda cv, n, x, y, a: P.mac_box(cv, n, x, y, 0.72, a),
               lambda cv, n, x, y, a: P.chips_bag(cv, n, x, y, 0.66, a)]
    for i, g in enumerate(GRABS):
        f0, f1, f2 = B(g - 0.5) + 3, B(g) + 4, B(g) + 14
        if f0 <= f < f1:
            h = J["handL"]
            drawers[i](L.char, "it%d" % i, h[0], h[1] - 28, 0.0)
        elif f1 <= f < f2:
            hs = fk(tr.at(f1))["handL"]
            u = (f - f1) / (f2 - f1)
            tx, ty = ITEM_SPOTS[i][0], ITEM_SPOTS[i][1] - 40
            x = lerp(hs[0], tx, u)
            y = lerp(hs[1] - 28, ty, u) - 260 * math.sin(math.pi * u)
            drawers[i](L.fg, "itf%d" % i, x, y, u * 9)
    for i, (st, pp) in enumerate(bst):
        if st in ("air", "held"):
            P.bottle(L.fg, "bt%d" % i, pp[0], pp[1], 0.9, ang=pp[2], col=BOTTLE_COLS[i])
    # confetti puff + dust in fridge light
    P.burst(L.fg, "conf", 330, 900, f - B(CONFETTI), count=26, speed=22, grav=0.35, size=9, life=36, seed=8,
            cols=[PINK, C("#ffd56b"), C("#8fe0c0"), C("#ffffff"), C("#b9a0ff")], spread=(-math.pi * 0.9, math.pi * 0.25))
    if door > 0.05:
        r = rng(21)
        for i in range(26):
            x = 160 + r.uniform(0, 600) + 18 * math.sin(f / 30 + i)
            y = 600 + ((r.uniform(0, 900) - f * r.uniform(0.3, 0.9)) % 900)
            L.emis.ellipse("dust%d" % i, x, y, 2.4, 2.4, C("#eaf6ff", int(180 * min(door, 1))), cut=0, jit=0.6)
    lights = [(1490, 760, 760, (0.42, 0.29, 0.14), 1.4)]
    a = min(door, 1.0)
    if a > 0:
        lights += [(330, 1000, 760, (0.26 * a, 0.40 * a, 0.62 * a), 1.0), (560, 1480, 560, (0.16 * a, 0.26 * a, 0.48 * a), 1.3)]
    # whip-pan streaks
    if f >= B(39.5):
        k = math.sin(math.pi * clamp((f - B(39.5)) / 10))
        r = rng(f)
        for i in range(14):
            y = r.uniform(400, 1500)
            x = cx + r.uniform(-500, 500)
            L.fg.line("wp%d" % i, [(x - 400 * k, y), (x + 400 * k, y)], r.uniform(6, 26) * k + 1, C("#f3e6cc", int(200 * k)))
    return L, (0.34, 0.36, 0.60), lights


# ---- routine choreography (behind the counter)
RGY = None
R_BASE = dict(DEFAULT, x=float(KCHAR_X), y=1214.0, s=1.3, lid=0.45, face=0.0, ulL=6, ulR=6)
READY = dict(uaL=30, laL=-40, uaR=30, laR=-40, lean=4, head=0, hL="flat", hR="flat", rot=0, spin=0)
HUSS_POSES = [
    dict(uaL=120, laL=-110, uaR=120, laR=-110, lean=0, head=-4, hL="fist", hR="fist", rot=0),                # double flex
    dict(uaL=70, laL=-6, uaR=40, laR=-150, lean=-10, head=6, hL="point", hR="fist", rot=-4),                  # point at stack
    dict(uaL=92, laL=0, uaR=92, laR=0, lean=0, head=0, hL="flat", hR="flat", rot=0),                          # T
    dict(uaL=150, laL=10, uaR=40, laR=10, lean=12, head=-8, hL="point", hR="flat", rot=5),                    # disco
    dict(uaL=-18, laL=-150, uaR=-18, laR=-150, lean=-12, head=8, hL="fist", hR="fist", rot=-6),               # crossed arms lean
    dict(uaL=60, laL=-118, uaR=60, laR=-118, lean=6, head=-6, hL="flat", hR="flat", rot=4),                   # frame it
]
FINAL_POSE = dict(uaL=58, laL=-30, uaR=158, laR=6, lean=-10, head=-9, hL="flat", hR="point", rot=-7, spin=0)
REACH_L = dict(uaL=84, laL=10, uaR=40, laR=-60, lean=-14, head=4, hL="open", hR="fist", rot=-4)
OVER_STACK = dict(uaL=56, laL=-62, uaR=34, laR=-50, lean=-8, head=2, hL="flat", hR="fist", rot=-3)
KNIFE_UP = dict(uaR=130, laR=40, uaL=30, laL=-50, lean=4, head=-3, hR="fist", hL="flat", rot=2)


def routine_track():
    t = Track(dict(R_BASE, **READY))
    k = t.key
    k(B(40), dur=3, **READY)
    k(B(41), dur=4, uaL=72, laL=-120, uaR=72, laR=-120, hL="fist", hR="fist", lean=0)            # knuckle crack
    k(B(41.5), dur=4, uaR=96, laR=0, uaL=20, laL=-30, hR="flat", hL="flat", lean=6)             # plate out right
    k(B(42), dur=4, bkL=1, bkR=1, uaL=-6, laL=-30, uaR=-6, laR=-30, lean=0)                       # behind the back
    k(B(42.5), dur=4, bkL=0, bkR=0, uaL=96, laL=0, uaR=20, laR=-30, lean=-6)                      # out left
    k(B(43), dur=4, **OVER_STACK)                                                                 # plate down
    k(B(43.5), dur=4, **REACH_L)
    # 1 bread
    k(B(44), dur=4, **OVER_STACK)
    k(B(45), dur=3, **HUSS_POSES[0])
    k(B(46), dur=4, **KNIFE_UP)
    k(B(46.5), dur=4, **dict(KNIFE_UP, uaR=150, laR=20, lean=-4))
    k(B(47), dur=4, **dict(OVER_STACK, hR="fist", uaR=60, laR=-80))
    k(B(47.5), dur=4, uaL=100, laL=4, uaR=30, laR=-40, lean=-16, head=6, hL="open", rot=-6)        # cheese wind-up far left
    # 2 cheese (flicked from a distance)
    k(B(48), dur=3, uaL=74, laL=-20, uaR=30, laR=-40, lean=-6, head=-4, hL="flat", rot=-2)
    k(B(49), dur=3, **HUSS_POSES[1])
    k(B(50), dur=4, **REACH_L)
    k(B(50.5), dur=4, uaL=160, laL=-10, uaR=40, laR=-60, lean=6, hL="fist", rot=3)                # meat twirl overhead
    k(B(51), dur=4, uaL=120, laL=-40, uaR=96, laR=-20, lean=-2, hL="fist", hR="open", rot=0)
    k(B(51.5), dur=4, uaL=150, laL=10, uaR=60, laR=-40, lean=-8, hL="fist", rot=-3)
    # 3 meat
    k(B(52), dur=3, **OVER_STACK)
    k(B(53), dur=3, **HUSS_POSES[2])
    k(B(54), dur=4, **KNIFE_UP)
    k(B(54.5), dur=4, **dict(KNIFE_UP, uaR=60, laR=-20, hR="point", lean=-6))
    k(B(55), dur=4, **REACH_L)
    k(B(55.5), dur=4, uaL=130, laL=40, uaR=40, laR=-60, lean=4, hL="fist", rot=2)
    # 4 mac
    k(B(56), dur=3, **OVER_STACK)
    k(B(57), dur=3, **HUSS_POSES[3])
    k(B(58), dur=8, ease="out", spin=360, uaL=40, laL=-20, uaR=40, laR=-20, lean=0, rot=0, hL="flat", hR="flat")   # quick spin
    k(B(58.5), dur=3, spin=360, uaR=150, laR=10, uaL=40, laL=-40, hR="fist", lean=6)              # chips up
    k(B(59), dur=3, uaR=70, laR=-110, uaL=70, laL=-110, hR="fist", hL="fist", lean=0)            # crush
    k(B(59.5), dur=3, uaR=60, laR=-60, uaL=96, laL=0, hL="open", lean=-6)
    # 5 chips (faster)
    k(B(60), dur=3, **dict(OVER_STACK, uaR=60, laR=-70))
    k(B(60.5), dur=3, **REACH_L)
    k(B(61), dur=2, **HUSS_POSES[4])
    k(B(61.5), dur=3, uaL=150, laL=-10, uaR=40, laR=-40, lean=4, hL="flat")                       # toss top bread up
    # 6 top bread
    k(B(62), dur=2, **OVER_STACK)
    k(B(62.5), dur=2, **dict(KNIFE_UP, uaL=96, laL=0))
    k(B(63), dur=2, **HUSS_POSES[5])
    # finale combo
    k(B(64), dur=3, uaL=60, laL=-118, uaR=60, laR=-118, lean=0, head=0, hL="flat", hR="flat", rot=0)
    k(B(64.5), dur=3, uaL=70, laL=-6, uaR=40, laR=-10, hL="point", hR="point", lean=-10, rot=-4)
    k(B(65), dur=7, ease="out", spin=720, uaL=96, laL=0, uaR=96, laR=0, lean=0, rot=0)
    k(B(65.5), dur=3, uaL=30, laL=-90, uaR=30, laR=-90, lean=6, head=4, hL="fist", hR="fist")
    k(B(FINALE), dur=3, **FINAL_POSE)
    # creak: freeze, eyes dart
    k(B(72.5), dur=2, lookx=-1.0)
    k(B(72.9), dur=3, face=-0.35, head=-11)
    k(B(74.15), dur=3, lookx=0.0, face=0.0, head=-9)
    k(B(75.5), dur=5, uaR=40, laR=-70, hR="fist", uaL=30, laL=-40, hL="flat", lean=0, rot=0, head=0)
    k(B(76.2), dur=4, face=-0.75, lookx=-1.0, **dict(SNEAK_B, uaR=30, laR=-80, hR="fist"))
    return t


TR_ROUT = routine_track()
STACK_KINDS = ["bread", "cheese", "meat", "mac", "chips", "top"]


def scene_routine(f):
    tr = TR_ROUT
    z = 1.22
    cx, cy = 1430.0, 1010.0
    pk = punch(f, HUSS, 0.12) + punch(f, [FINALE], 0.16)
    if f >= B(FINALE) + 4:
        z *= 1 + 0.07 * ease_io((f - B(FINALE) - 4) / B(5))
    z *= 1 + pk
    cy -= pk * 120
    cx -= pk * 90
    sx, sy = shake(f, HUSS + [FINALE], 13, 7)
    if f < 804:      # tail of the whip pan
        cx += (1 - ease_out((f - 800) / 4)) * -200
    cam = Cam(cx, cy, z, sx, sy)
    L = Layers(cam, f)
    draw_kitchen_bg(L, f, door=0.0)
    p = tr.at(f)
    smears(L.char, tr, f, thresh=24)
    J = draw_char(L.char, p)
    # sandwich stack: placed layers + the one dropping in
    kinds, drops = [], []
    for j, b in enumerate(INGR):
        land = B(b)
        if f >= land - 4:
            kinds.append(STACK_KINDS[j])
            drops.append(0.0 if f >= land else 140 * (1 - ease_out((f - (land - 4)) / 4)))
    have_plate = f >= B(43)
    used = [f >= B(43.5) + 3, f >= B(47.5), f >= B(50) + 3, f >= B(55) + 3, f >= B(58.5)]
    counter_items = [not u for u in used]
    tower = [(TOWER_X, 1180 - 44 * 0.9 - i * 88, 0.0, BOTTLE_COLS[i]) for i in range(3)]
    glow = clamp((f - B(FINALE)) / 8) if f >= B(FINALE) else 0.0
    if f >= B(75.5):
        stack = None
    elif have_plate:
        stack = (kinds, drops)
    else:
        stack = None
    draw_counter(L, f, counter_items, tower, stack, glow=glow)
    # props in hands
    hL, hR = J["handL"], J["handR"]
    if B(41.5) - 2 <= f < B(42) - 1:
        P.plate(L.char, "hp", hR[0], hR[1], 0.6)
    elif B(42.5) - 1 <= f < B(43):
        P.plate(L.char, "hp", hL[0], hL[1], 0.6)
    if B(43.5) + 3 <= f < B(44):
        P.bread_slice(L.char, "hb", hL[0], hL[1] - 30, 0.8)
    if B(46) - 1 <= f < B(47.25) or B(54) - 1 <= f < B(55):
        spinning = (B(46.25) <= f < B(46.75)) or (B(54) <= f < B(54.4))
        ang = (f * 1.3) if spinning else -1.2
        P.knife(L.char, "kn", hR[0], hR[1], 1.1, ang=ang)
    if B(47.5) - 2 <= f < B(47.75):
        P.cheese(L.char, "hc", hL[0], hL[1] - 24, 0.7)
    if B(47.75) <= f < B(48) - 1:          # flicked across like a frisbee
        u = (f - B(47.75)) / 4
        h0 = fk(tr.at(B(47.5)))["handL"]
        P.cheese(L.fg, "fc", lerp(h0[0], SANDX, u), lerp(h0[1] - 24, SANDY - 80, u) - 90 * math.sin(math.pi * u), 0.7, u * 9)
    if B(50) + 3 <= f < B(52) - 3:
        P.meat(L.char, "hm", hL[0], hL[1] - 26, 0.7, f * 0.4 if B(50.5) <= f < B(51) else 0)
    if B(55) + 3 <= f < B(56) - 3:
        P.mac_box(L.char, "hmac", hL[0], hL[1] - 30, 0.75)
    if B(58.5) - 2 <= f < B(59.5):
        sq = 0.6 if f >= B(59) else 1.0
        P.chips_bag(L.char, "hch", (hR[0] + (hL[0] if f >= B(59) else hR[0])) / 2, hR[1] - 40, 0.75 * sq)
    if B(60.5) + 2 <= f < B(61.5):
        P.bread_slice(L.char, "htop", hL[0], hL[1] - 30, 0.8)
    if B(61.5) <= f < B(62) - 4:             # top bread tossed up, spinning
        u = (f - B(61.5)) / (B(0.5) - 4)
        h0 = fk(tr.at(B(61.5)))["handL"]
        P.bread_slice(L.fg, "ftop", lerp(h0[0], SANDX, u), lerp(h0[1], SANDY - 300, u) - 260 * math.sin(math.pi * u), 0.8, u * 12)
    if f >= B(75.5):                          # takes the sandwich to go
        P.plate(L.char, "tgp", hR[0], hR[1] - 6, 0.55)
        y = hR[1] - 12
        for kd in STACK_KINDS:
            y = P.stack_layer(L.char, "tg" + kd, kd, hR[0], y, 0.5)
    # dust puffs on every hit
    for j, b in enumerate(INGR):
        P.burst(L.fg, "pi%d" % j, SANDX, SANDY - 40 - j * 20, f - B(b), count=8, speed=10, size=7, life=12, seed=j * 5)
    for j, b in enumerate(HUSS):
        P.burst(L.fg, "ph%d" % j, SANDX + 60, SANDY - 10, f - B(b), count=16, speed=20, size=10, life=16, seed=40 + j,
                spread=(-math.pi, 0))
    P.burst(L.fg, "pfin", SANDX, SANDY - 10, f - B(FINALE), count=22, speed=26, size=11, life=20, seed=77, spread=(-math.pi, 0))
    lights = [(1490, 740, 780, (0.48, 0.33, 0.16), 1.4), (150, 1000, 500, (0.04, 0.06, 0.12), 1.2)]
    if glow > 0 and stack is not None:
        lights.append((SANDX, SANDY - 160, 300, (0.45 * glow, 0.32 * glow, 0.16 * glow), 1.5))
        top = P.stack_top(STACK_KINDS, SANDY - 8)
        for i, (dx, dy, ph) in enumerate(((70, -10, 0), (-90, 60, 9), (110, 90, 17))):
            tw = (f - B(SPARKLE) - ph) % 40
            if f >= B(SPARKLE) + ph and tw < 22:
                r = 26 * math.sin(math.pi * tw / 22)
                P.sparkle(L.emis, "spk%d" % i, SANDX + dx, top + dy, r)
    # creak: sound-lines from the hallway side
    if B(CREAK[0]) <= f < B(CREAK[1]):
        a = math.sin(math.pi * (f - B(CREAK[0])) / (B(CREAK[1]) - B(CREAK[0])))
        for i in range(3):
            x0 = cam.cx - 540 / cam.z + 30 + i * 22
            L.fg.line("crk%d" % i, [(x0, 780 + i * 8 - 60 * a), (x0 + 14, 820), (x0, 860 - i * 8 + 60 * a)], 3.2, C("#f3e7cf", int(200 * a)))
    return L, (0.33, 0.35, 0.60), lights


# ======================================================================= captions
CAPS = [
    # (start_f, end_f, text, size, y, kind, angle)
    (3, 88, "POV: 3 AM munchies while everyone's asleep 🤫", 74, 420, "pop", 0),
    (100, 296, "everybody's asleep… except me:", 80, 410, "pop", 0),
    (306, 506, "stealth mode: unc edition", 82, 400, "pop", 0),
    (B(26.5), B(36) - 1, "kung fu fighting the condiments 🥋", 78, 400, "pop", 0),
    (B(36) + 2, B(39.6), "shhh.", 110, 420, "pop", 0),
]
_sizes = [118, 128, 140, 152, 166, 184]
_angs = [-4, 6, -8, 10, -12, 14]
for _i, _b in enumerate(HUSS):
    _end = INGR[_i + 1] - 0.2 if _i + 1 < len(INGR) else 64
    CAPS.append((B(_b), B(_end), "HUSS!", _sizes[_i], 470, "slam", _angs[_i]))
CAPS += [
    (B(FINALE), B(72) - 1, "HUSS. 🔥", 170, 440, "slam", -6),
    (B(74.4), B(76.5), "…we're good.", 86, 410, "pop", 0),
    (B(83.5), B(86.8), "…peak.", 110, 420, "pop", 0),
]


def caption_at(f):
    for (s, e, text, size, y, kind, ang) in CAPS:
        if s <= f < e:
            d = f - s
            op = 1.0
            if kind == "pop":
                if d < 3:
                    sc = lerp(0.8, 1.05, ease_out(d / 3))
                elif d < 6:
                    sc = lerp(1.05, 1.0, (d - 3) / 3)
                else:
                    sc = 1.0
            else:
                sc = lerp(1.4, 1.0, ease_out(d / 4)) if d < 4 else 1.0
            out = e - f
            if out <= 3:
                op = out / 4
                sc *= 0.96 + 0.04 * out / 3
            return text, size, y, sc, ang, op, kind, d
    return None


def frame(f):
    if f < S_ROOM[1]:
        L, amb, lights = scene_bedroom(f, outro=False)
    elif f < S_HALL[1]:
        L, amb, lights = scene_hall(f, back=False)
    elif f < S_FRIDGE[1]:
        L, amb, lights = scene_fridge(f)
    elif f < S_CREAK[1]:
        L, amb, lights = scene_routine(f)
    elif f < S_BACK[1]:
        L, amb, lights = scene_hall(f, back=True)
    else:
        L, amb, lights = scene_bedroom(f, outro=True)
    a = compose(L, amb, lights, f)
    img = Image.fromarray(np.uint8(np.clip(a, 0, 255))).convert("RGBA")
    cap = caption_at(f)
    if cap:
        text, size, y, sc, ang, op, kind, d = cap
        sx = sy = 0
        if kind == "slam" and d < 6:
            r = rng(f * 5 + 1)
            k = 10 * (1 - d / 6)
            sx, sy = r.uniform(-k, k), r.uniform(-k, k)
        paste_caption(img, text, size, 470 + sx, y + sy, sc, ang, op)
    return finish(np.asarray(img.convert("RGB"), np.float32), f)
