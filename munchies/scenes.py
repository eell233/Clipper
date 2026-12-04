"""Environments, the nine story scenes, captions and the frame dispatcher for MUNCHIES LOOP."""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

from gfx import (S, W, H, FONT_PATH, Cam, Renderer, Xf, T, Rot, Sc, rect, circle_pts, star_pts, clamp, lerp, seg,
                 smooth, ease_io, ease_out, ease_in, ease_back, ease_elastic, bump, hop, wave, keyframes, hash01,
                 mixc, lightc, darkc, outc, default_pose, draw_avatar, draw_snack, draw_wrapper, draw_moth,
                 draw_possum_tux, draw_unicorn, draw_owl, draw_staff, upright, SNACK_KINDS)
from timeline import SPEAKER_COLORS, SFX_WORDS, SHAKES, FPS

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build", "dialogue.json")) as _f:
    LINES = json.load(_f)["lines"]

GY = 1330           # ground line for most scenes

# ----------------------------------------------------------------------------- shared helpers

def shake_at(t):
    x = y = 0.0
    for t0, d, amp in SHAKES:
        if t0 <= t < t0 + d:
            k = (1 - (t - t0) / d) ** 1.5 * amp
            x += k * math.sin(t * 91.0 + t0) * 0.9 + k * 0.4 * math.sin(t * 147.0)
            y += k * math.cos(t * 83.0 + t0 * 2) * 0.9
    return x, y


def setcam(r, t, cx, cy, zoom=1.0, rot=0.0, shake=1.0):
    sx, sy = shake_at(t)
    r.set_cam(Cam(cx, cy, zoom, rot, sx * shake, sy * shake))


def speaking(name, t):
    for L in LINES:
        if L["speaker"] == name and L["start"] <= t < L["start"] + L["dur"]:
            i = min(len(L["env"]) - 1, int((t - L["start"]) * FPS))
            e = L["env"][i]
            k = {"shout": 1.15, "crack": 1.3, "whisper": 0.55, "sleepy": 0.5, "squeak": 0.8}.get(L["style"], 0.9)
            return e * k
    return 0.0


def lipsync(P, name, t, idle="smile"):
    o = speaking(name, t)
    if o > 0.06:
        P["mouth"] = "talk"
        P["mopen"] = o
        P["tilt"] += 3.0 * o * math.sin(t * 17)
        P["brow_y"] += 3 * o
    else:
        P["mouth"] = idle
    return o


def breathe(P, t, period=3.0, phase=0.0):
    P["breath"] = wave(t, period, phase)
    return P


def pom_follow(P, t, vx=0.0, extra=(0.0, 0.0)):
    """secondary motion for Kev's cube pom-pom: lags opposite to velocity + idle wobble."""
    P["pom"] = (clamp(-vx * 0.012, -26, 26) + 3.5 * wave(t, 1.5) + extra[0], -abs(vx) * 0.002 + extra[1])


def run_pose(P, t, freq=3.0, amp=1.0):
    ph = 2 * math.pi * t * freq
    sn = math.sin(ph)
    P["legL"] = 42 * sn * amp
    P["legR"] = -42 * sn * amp
    P["armL"] = -55 * sn * amp - 10
    P["armR"] = 55 * sn * amp + 10
    P["lift"] += 22 * abs(math.cos(ph)) * amp
    P["lean"] += 9 * amp
    return P


def tiptoe_pose(P, t, freq=2.0):
    ph = 2 * math.pi * t * freq
    sn = math.sin(ph)
    P["legL"] = 55 * max(0.0, sn)
    P["legR"] = -55 * max(0.0, -sn)
    P["armL"] = -128 + 10 * sn
    P["armR"] = 128 + 10 * sn
    P["lift"] += 26 * abs(sn)
    P["lean"] += -6 + 4 * sn
    P["px"] = 0.8 * math.sin(ph * 0.5)
    P["sy"] *= 1 + 0.04 * abs(sn)
    return P


def speed_lines_h(r, t, alpha=150, n=26, seed=0, ymin=260, ymax=1520):
    d = r.d
    for k in range(n):
        y = lerp(ymin, ymax, hash01("sl", seed, k))
        ph = (t * 3.2 + hash01("sp", seed, k)) % 1.0
        x0 = 1200 - ph * 1800
        ln = 140 + 260 * hash01("sl2", seed, k)
        th = 3 + 5 * hash01("st", seed, k)
        d.polygon([((x0) * S, (y - th / 2) * S), ((x0 + ln) * S, (y - th / 4) * S), ((x0 + ln) * S, (y + th / 4) * S), (x0 * S, (y + th / 2) * S)],
                  fill=(255, 255, 255, alpha))


def speed_lines_radial(r, t, cx=540, cy=960, alpha=150, n=34, inner=330, seed=1):
    d = r.d
    for k in range(n):
        a = 2 * math.pi * (k + hash01("ra", seed, k) * 0.6) / n
        ph = (t * 4 + hash01("rp", seed, k)) % 1.0
        r0 = inner + 120 * ph + 80 * hash01("r0", seed, k)
        r1 = r0 + 260 + 300 * hash01("r1", seed, k)
        w = 0.022
        pts = [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a - w), cy + r1 * math.sin(a - w)),
               (cx + r1 * math.cos(a + w), cy + r1 * math.sin(a + w))]
        d.polygon([(x * S, y * S) for x, y in pts], fill=(255, 255, 255, alpha))


def flash(r, amount, color=(255, 255, 255)):
    if amount > 0.01:
        r.d.rectangle([0, 0, W * S, H * S], fill=tuple(color) + (int(255 * clamp(amount)),))


def vignette_bars(r, amount):
    """dark edge frame used on the freeze-frame beat."""
    if amount <= 0:
        return
    a = int(150 * amount)
    d = r.d
    d.rectangle([0, 0, W * S, 150 * S], fill=(0, 0, 0, a))
    d.rectangle([0, (H - 150) * S, W * S, H * S], fill=(0, 0, 0, a))


def grade(r, mul, add):
    r.mul, r.add = mul, add


def lerp3(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


NIGHT = ((0.5, 0.54, 0.76), (6, 4, 18))
LAMP = ((1.0, 0.93, 0.86), (16, 8, 0))


def sky_facets(r, top, bot, seed=0, cols=6, rows=11, par=(0.0, 0.0), var=0.05):
    """low-poly sky: jittered triangle grid in screen space."""
    d = r.d
    cw, chh = W / cols, H / rows
    ox = -((r.cam.cx * par[0]) % cw)
    oy = -((r.cam.cy * par[1]) % chh)
    pts = {}
    for i in range(-1, cols + 3):
        for j in range(-1, rows + 3):
            jx = (hash01("sx", seed, i, j) - 0.5) * cw * 0.5
            jy = (hash01("sy", seed, i, j) - 0.5) * chh * 0.5
            pts[(i, j)] = (i * cw + jx + ox, j * chh + jy + oy)
    for i in range(-1, cols + 2):
        for j in range(-1, rows + 2):
            a, b, c, e = pts[(i, j)], pts[(i + 1, j)], pts[(i, j + 1)], pts[(i + 1, j + 1)]
            for tri, tag in (((a, b, e), 0), ((a, e, c), 1)):
                yc = sum(p[1] for p in tri) / 3 / H
                col = mixc(top, bot, clamp(yc))
                v = 1 + (hash01("sv", seed, i, j, tag) - 0.5) * 2 * var
                col = tuple(clamp(int(cc * v), 0, 255) for cc in col)
                d.polygon([(x * S, y * S) for x, y in tri], fill=r.col(col))


def crystal_moon(r, cx, cy, rad, t, glow=1.0):
    r.glow(cx, cy, rad * 1.7, (220, 210, 255), int(120 * glow))
    n = 8
    rot = 2 * math.pi * t / 60.0        # one facet-turn per loop: seamless
    outer = [(cx + rad * math.cos(rot + 2 * math.pi * i / n), cy + rad * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]
    inner = [(cx + rad * 0.55 * math.cos(rot + 2 * math.pi * (i + 0.5) / n), cy + rad * 0.55 * math.sin(rot + 2 * math.pi * (i + 0.5) / n)) for i in range(n)]
    base = [(250, 248, 255), (225, 220, 255), (200, 195, 245), (235, 230, 255), (185, 180, 235), (215, 210, 250), (245, 240, 255), (205, 200, 240)]
    for i in range(n):
        a, b = outer[i], outer[(i + 1) % n]
        m = inner[i]
        r.poly([a, b, m], base[i], (150, 140, 200), 1.6)
        r.poly([b, inner[(i + 1) % n], m], base[(i + 3) % n], (150, 140, 200), 1.6)
    r.poly(inner, (240, 238, 255), (150, 140, 200), 1.6)
    r.poly([inner[0], inner[2], inner[4], inner[6]], (255, 255, 255), (170, 160, 220), 1.2)


def tree(r, x, y, h, c_leaf, c_light, c_trunk, jag=0.0, seed=0, sway=0.0):
    tw = h * 0.12
    r.prism(rect(x - tw / 2, y - h * 0.38, x + tw / 2, y), c_trunk, sc=0.8)
    for k in range(3):
        cy = y - h * 0.3 - k * h * 0.22
        w = h * (0.42 - k * 0.09)
        th = h * 0.38
        apex = (x + sway * (k + 1) * 4, cy - th)
        L = [(x - w, cy), apex, (x, cy)]
        R = [(x, cy), apex, (x + w, cy)]
        if jag > 0.01:
            jj = jag * w * 0.35
            L = [(x - w, cy), (x - w * 0.62 - jj, cy - th * 0.36), (x - w * 0.5, cy - th * 0.4), (x - w * 0.3 - jj * 0.6, cy - th * 0.68), (x - w * 0.18, cy - th * 0.66), apex, (x, cy)]
            R = [(x, cy), apex, (x + w * 0.18, cy - th * 0.66), (x + w * 0.3 + jj * 0.6, cy - th * 0.68), (x + w * 0.5, cy - th * 0.4), (x + w * 0.62 + jj, cy - th * 0.36), (x + w, cy)]
        r.poly(L, c_light, outc(c_leaf), 2.2)
        r.poly(R, c_leaf, outc(c_leaf), 2.2)


def mushroom(r, x, y, sz, cap, stem, squash=0.0, glow=0.0):
    sy = 1 - 0.35 * squash
    sx = 1 + 0.25 * squash
    r.prism(rect(x - sz * 0.18, y - sz * 0.62 * sy, x + sz * 0.18, y), stem, sc=0.9)
    top = y - sz * 0.6 * sy
    w = sz * 0.62 * sx
    hh = sz * 0.5 * sy
    pts = [(x - w, top), (x - w * 0.8, top - hh * 0.6), (x - w * 0.35, top - hh), (x + w * 0.35, top - hh), (x + w * 0.8, top - hh * 0.6), (x + w, top)]
    if glow > 0:
        r.glow(x, top - hh * 0.4, sz * 0.9, (255, 200, 230), int(90 * glow))
    r.poly([pts[0], pts[1], pts[2], (x - w * 0.2, top)], lightc(cap, 0.25), outc(cap), 2.4)
    r.poly([(x - w * 0.2, top), pts[2], pts[3], (x + w * 0.3, top)], cap, outc(cap), 2.4)
    r.poly([(x + w * 0.3, top), pts[3], pts[4], pts[5]], darkc(cap, 0.25), outc(cap), 2.4)
    for k, (u, v) in enumerate(((-0.55, 0.45), (0.0, 0.75), (0.5, 0.4), (-0.15, 0.25))):
        cx, cy = x + u * w, top - v * hh
        rs = sz * 0.06
        r.poly(rect(cx - rs, cy - rs * 0.8, cx + rs, cy + rs * 0.8), (255, 250, 245))


def rock(r, x, y, sz, c):
    pts = [(x - sz, y), (x - sz * 0.8, y - sz * 0.6), (x - sz * 0.1, y - sz * 0.85), (x + sz * 0.7, y - sz * 0.55), (x + sz, y)]
    r.poly([pts[0], pts[1], pts[2], (x, y)], lightc(c, 0.2), outc(c), 2.2)
    r.poly([(x, y), pts[2], pts[3], pts[4]], darkc(c, 0.15), outc(c), 2.2)


def glow_cube(r, x, y, sz, t, c=(255, 250, 170), phase=0.0, alpha=1.0):
    a = 2 * math.pi * (t / 3.0 + phase)
    r.glow(x, y, sz * 3.2, c, int(110 * alpha))
    pts = [(x + sz * math.cos(a + k * math.pi / 2), y + sz * 0.9 * math.sin(a + k * math.pi / 2)) for k in range(4)]
    r.poly(pts, lightc(c, 0.5), outc(c), 1.6)
    r.poly([pts[0], pts[1], (x, y)], (255, 255, 255))


PAL_LIGHT = dict(sky_t=(140, 215, 255), sky_b=(255, 214, 238), hill=(150, 228, 190), hill2=(115, 200, 175),
                 leaf=(95, 205, 140), leaf_l=(165, 245, 180), trunk=(175, 120, 90), ground=(150, 225, 130),
                 ground2=(125, 205, 115), cap=(255, 105, 140), stem=(255, 240, 220), rock=(190, 200, 225),
                 cube=(255, 250, 170), plant=(110, 220, 120))
PAL_DARK = dict(sky_t=(14, 10, 40), sky_b=(58, 26, 88), hill=(40, 28, 80), hill2=(30, 22, 64),
                leaf=(38, 36, 96), leaf_l=(66, 58, 138), trunk=(52, 34, 62), ground=(36, 36, 78),
                ground2=(28, 28, 64), cap=(118, 48, 150), stem=(140, 130, 170), rock=(62, 62, 104),
                cube=(140, 255, 210), plant=(50, 70, 120))


def pal(m):
    return {k: mixc(PAL_LIGHT[k], PAL_DARK[k], m) for k in PAL_LIGHT}


def par_x(r, x, p):
    """parallax: element at world x on a layer with factor p (1 = moves with world)."""
    return x + (r.cam.cx - 540) * (1 - p)


def forest(r, t, m=0.0, lit_x=-9999, squash=None, eyes=0.0, cubes=1.0, seed=0, x0=-900, x1=2900, glow_plants=True):
    P = pal(m)
    sky_facets(r, P["sky_t"], P["sky_b"], seed=3 + seed, par=(0.05, 0.0))
    if m > 0.5:
        for k in range(26):
            sx, sy = hash01("st", k) * W, 260 + hash01("sy", k) * 700
            a = int(255 * (m - 0.5) * 2 * (0.6 + 0.4 * wave(t, 2.0, hash01("sp", k))))
            r.d.polygon([(p[0] * S, p[1] * S) for p in star_pts(sx, sy, 6, 0.35, 4)], fill=(255, 255, 230, a))
    # far hills
    for k in range(-3, 9):
        hx = par_x(r, k * 420 + 100 * hash01("hx", seed, k), 0.3)
        hh = 260 + 160 * hash01("hh", seed, k)
        c = P["hill"] if k % 2 else P["hill2"]
        r.poly([(hx - 360, 1260), (hx - 60, 1260 - hh), (hx + 360, 1260)], c, outc(c), 2)
        r.poly([(hx - 60, 1260 - hh), (hx + 360, 1260), (hx + 40, 1260)], darkc(c, 0.12), None)
    # mid trees
    jag = m
    for k in range(-4, 16):
        tx = par_x(r, k * 230 + 90 * hash01("tx", seed, k), 0.7)
        th = 330 + 190 * hash01("th", seed, k)
        tree(r, tx, 1262, th, P["leaf"], P["leaf_l"], P["trunk"], jag, k, sway=wave(t, 4.0, k * 0.1))
    # ground band
    gpts = []
    for k in range(-8, 20):
        gx = k * 180
        gpts.append(gx)
    for k, gx in enumerate(gpts[:-1]):
        c = P["ground"] if k % 2 else P["ground2"]
        r.poly([(gx, 1250), (gx + 180, 1250), (gx + 120, 2000), (gx - 60, 2000)], c)
        r.poly([(gx, 1250), (gx + 180, 1250), (gx + 90, 1300)], lightc(c, 0.12))
    r.line([(x0 - 2000, 1250), (x1 + 2000, 1250)], outc(P["ground"]), 2.5)
    # bush eyes (dark forest)
    if eyes > 0.01:
        for k in range(7):
            bx = par_x(r, -200 + k * 260 + 80 * hash01("bx", k), 0.85)
            by = 1150 + 60 * hash01("by", k)
            bc = mixc(P["leaf"], (20, 15, 40), 0.3)
            r.poly(circle_pts(bx, by, 95, 55, 9), bc, outc(bc), 2)
            r.poly(circle_pts(bx + 50, by + 15, 70, 45, 8), darkc(bc, 0.1), outc(bc), 2)
            blink = (t / 4.0 + hash01("bl", k)) % 1.0
            op = 0.0 if 0.0 < blink < 0.05 else 1.0
            if op > 0:
                a = int(255 * eyes)
                for side in (-1, 1):
                    ex, ey = bx + side * 16 + 10, by - 5
                    r.glow(ex, ey, 22, (255, 230, 80), int(90 * eyes), 3)
                    r.poly(circle_pts(ex, ey, 9, 6, 10), (255, 240, 90, a))
                    r.poly(rect(ex - 1.5, ey - 5, ex + 1.5, ey + 5), (20, 10, 10, a))
    # floating glowing cubes (periodic: 3 s)
    if cubes > 0.01:
        for k in range(14):
            cx = par_x(r, -300 + k * 190 + 60 * hash01("cx", k), 0.9)
            cy = 420 + 700 * hash01("cy", k) + 26 * wave(t, 3.0, hash01("cp", k))
            glow_cube(r, cx, cy, 9 + 6 * hash01("cs", k), t, P["cube"], hash01("ca", k), cubes)
    return P


def forest_front(r, t, P, lit_x=-9999, squash=None, mush=((380, 300), (720, 340), (1060, 310)), plants=True):
    """near layer: mushrooms, rocks, glowing plants (in world space)."""
    for k, (mx, ms) in enumerate(mush):
        sq = squash[k] if squash else 0.0
        mushroom(r, mx, GY + 10, ms, P["cap"], P["stem"], sq, glow=0.4 if P is not None and P["cap"][0] > 200 else 0.0)
    for k in range(-2, 12):
        rx = k * 260 + 130 * hash01("rx", k)
        if k % 3 == 0:
            rock(r, rx, GY + 40 + 20 * hash01("ry", k), 30 + 20 * hash01("rs", k), P["rock"])
    if plants:
        for k in range(-4, 24):
            px = k * 110 + 40 * hash01("px", k)
            py = GY + 70 + 50 * hash01("py", k)
            lit = smooth((lit_x - px) / 80.0)
            c = mixc(P["plant"], (255, 250, 150), lit)
            if lit > 0.05:
                r.glow(px, py - 30, 50, (255, 250, 160), int(120 * lit), 3)
            for side in (-1, 1):
                r.poly([(px, py), (px + side * 26, py - 40 - 10 * lit), (px + side * 6, py - 18)], c, outc(c), 1.8)
            r.poly([(px - 3, py), (px, py - 46 - 14 * lit), (px + 3, py)], lightc(c, 0.2), outc(c), 1.6)

# ----------------------------------------------------------------------------- living room

FRAME_POS = [(650, 520, 150, 120), (860, 700, 110, 90)]
WRAPPERS = [(250, 1395, 1.3, 20, (255, 80, 90)), (470, 1440, 1.2, -35, (255, 200, 50)), (700, 1410, 1.35, 70, (90, 200, 255)),
            (850, 1455, 1.1, -10, (180, 110, 255)), (360, 1490, 1.0, 50, (90, 230, 120)), (590, 1500, 1.15, -60, (255, 140, 40))]
COUCH_C = (128, 86, 205)
SEAT_Y = 1172


def living_room_bg(r, t, frame_fall=(0.0, 0.0), lamp=0.0, couch_lift=0.0, couch_sy=1.0, wrappers=True):
    wall = (78, 80, 150)
    for i in range(-3, 10):
        for j in range(0, 10):
            x0, y0 = i * 180, j * 130 - 20
            v = 1 + (hash01("wall", i, j) - 0.5) * 0.08
            c = tuple(int(cc * v) for cc in wall)
            r.poly(rect(x0, y0, x0 + 180, y0 + 130), c, darkc(wall, 0.25), 1.6)
    r.poly(rect(-600, 1040, 1700, 1250), (60, 58, 115), darkc(wall, 0.4), 2)
    for i in range(-6, 20):
        r.line([(i * 90, 1050), (i * 90, 1250)], darkc(wall, 0.35), 2)
    r.prism(rect(-600, 1030, 1700, 1050), (95, 95, 170), sc=0.6)
    # window with crystal moon
    r.prism(rect(110, 380, 400, 760), (120, 90, 70), sc=1.0)
    r.poly(rect(130, 400, 380, 740), (30, 36, 92), (20, 20, 50), 2)
    for k in range(8):
        sx, sy = 150 + 220 * hash01("ws", k), 420 + 300 * hash01("wy", k)
        r.poly(star_pts(sx, sy, 5, 0.35, 4), (255, 255, 220))
    crystal_moon(r, 300, 500, 55, t, 0.6)
    r.poly(rect(250, 400, 260, 740), (120, 90, 70))
    r.poly(rect(130, 565, 380, 575), (120, 90, 70))
    # picture frames (fall on the growl)
    for k, (fx, fy, fw, fh) in enumerate(FRAME_POS):
        f = frame_fall[k]
        if f <= 0:
            rot, dy = 0.0, 0.0
        elif f < 0.3:
            rot, dy = 12 * math.sin(f / 0.3 * math.pi * 2) * (1 if k else -1), 0.0
        else:
            u = (f - 0.3) / 0.7
            rot, dy = (1 if k else -1) * 70 * ease_in(u), (1290 - fy - fh / 2) * ease_in(u)
        xf = T(fx, fy + dy) @ Rot(rot)
        r.prism(xf.pts(rect(-fw / 2, -fh / 2, fw / 2, fh / 2)), (210, 160, 70), sc=0.8)
        r.poly(xf.pts(rect(-fw / 2 + 12, -fh / 2 + 12, fw / 2 - 12, fh / 2 - 12)), (140, 200, 255))
        if k == 0:
            r.poly(xf.pts([(-fw / 2 + 12, fh / 2 - 12), (-15, -fh / 2 + 30), (20, fh / 2 - 12)]), (90, 160, 110))
            r.poly(xf.pts([(-10, fh / 2 - 12), (25, -fh / 2 + 40), (fw / 2 - 12, fh / 2 - 12)]), (70, 130, 95))
            r.poly(xf.pts(circle_pts(fw / 2 - 35, -fh / 2 + 32, 10, 10, 8)), (255, 230, 90))
        else:
            r.prism(xf.pts(rect(-18, -14, 18, 18)), (255, 120, 150), sc=0.6)
    # floor
    for j in range(0, 14):
        y0 = 1250 + j * (40 + j * 9)
        y1 = 1250 + (j + 1) * (40 + (j + 1) * 9)
        off = (j % 2) * 110
        for i in range(-6, 14):
            x0 = i * 220 + off
            c = (128, 86, 64) if (i + j) % 2 else (142, 96, 70)
            r.poly(rect(x0, y0, x0 + 220, y1), c, (80, 50, 40), 1.6)
    # rug
    r.poly([(140, 1300), (940, 1300), (1010, 1420), (70, 1420)], (200, 70, 90), (110, 30, 50), 2)
    r.poly([(180, 1318), (900, 1318), (950, 1402), (130, 1402)], (230, 110, 120))
    # lamp (left)
    lx = 70
    r.prism(rect(lx - 6, 880, lx + 6, 1290), (60, 50, 60), sc=0.6)
    r.prism(rect(lx - 40, 1280, lx + 40, 1296), (60, 50, 60), sc=0.6)
    shade = (255, 220, 140) if lamp > 0.5 else (170, 150, 120)
    r.prism([(lx - 50, 880), (lx + 50, 880), (lx + 32, 800), (lx - 32, 800)], shade, sc=0.8)
    if lamp > 0.01:
        r.glow(lx, 860, 320, (255, 220, 150), int(110 * lamp))
    # wrappers on the floor (frame-0 positions)
    if wrappers:
        for (wx, wy, ws, wr, wc) in WRAPPERS:
            draw_wrapper(r, wx, wy, ws, wr, wc)


def couch_back(r, lift=0.0, sy=1.0):
    xf = T(540, SEAT_Y + 90 - lift) @ Sc(1 + (1 - sy) * 0.5, sy) @ T(-540, -(SEAT_Y + 90))
    r.prism(xf.pts(rect(200, 960, 880, 1160)), COUCH_C, sc=1.2)
    for k in range(3):
        x0 = 220 + k * 216
        r.prism(xf.pts(rect(x0, 985, x0 + 208, 1150)), lightc(COUCH_C, 0.08), sc=0.6)


def couch_front(r, lift=0.0, sy=1.0):
    xf = T(540, SEAT_Y + 90 - lift) @ Sc(1 + (1 - sy) * 0.5, sy) @ T(-540, -(SEAT_Y + 90))
    r.prism(xf.pts(rect(190, SEAT_Y, 890, SEAT_Y + 100)), darkc(COUCH_C, 0.05), sc=1.2)
    r.prism(xf.pts(rect(140, 1060, 230, SEAT_Y + 110)), COUCH_C, sc=1.2)
    r.prism(xf.pts(rect(850, 1060, 940, SEAT_Y + 110)), COUCH_C, sc=1.2)
    for x in (200, 860):
        r.prism(xf.pts(rect(x - 10, SEAT_Y + 100, x + 12, SEAT_Y + 128)), (90, 60, 50), sc=0.6)


SLEEP_KEV = dict(x=420, y=SEAT_Y + 120, s=1.05, lean=-9, tilt=-16, armL=-14, armR=24, legL=-6, legR=8,
                 eyes="closed", mouth="o", mopen=0.35, dir=0)
SLEEP_DOM = dict(x=665, y=SEAT_Y + 120, s=1.05, lean=10, tilt=18, armL=-26, armR=10, legL=-10, legR=4,
                 eyes="closed", mouth="o", mopen=0.55, dir=0)
CAM0 = (540, 1095, 1.25)


def sleepers(t):
    k = default_pose(**SLEEP_KEV)
    d = default_pose(**SLEEP_DOM)
    breathe(k, t, 3.0, 0.0)
    breathe(d, t, 3.0, 0.4)
    k["mopen"] = 0.3 + 0.12 * wave(t, 3.0)
    d["mopen"] = 0.5 + 0.15 * wave(t, 3.0, 0.4)
    k["lift"] = 2 * wave(t, 3.0)
    d["lift"] = 2 * wave(t, 3.0, 0.4)
    pom_follow(k, t)
    return k, d


def zzz(r, t, amount=1.0, anchors=((420, 870), (690, 850))):
    if amount <= 0.01:
        return
    for j, (ax, ay) in enumerate(anchors):
        for k in range(3):
            ph = (t / 2.0 + k / 3 + j * 0.17) % 1.0      # 2 s period: loop-safe
            x = ax + 40 * ph + 12 * math.sin(ph * 6)
            y = ay - 150 * ph
            sz = 14 + 22 * ph
            a = int(255 * amount * math.sin(math.pi * ph))
            pts = [(x - sz, y - sz), (x + sz, y - sz), (x + sz, y - sz * 0.6), (x - sz * 0.35, y + sz * 0.6), (x + sz, y + sz * 0.6),
                   (x + sz, y + sz), (x - sz, y + sz), (x - sz, y + sz * 0.6), (x + sz * 0.35, y - sz * 0.6), (x - sz, y - sz * 0.6)]
            r.poly(pts, (235, 240, 255, a), (40, 40, 90, a), 1.8)


def bro_pose_mix(A, B, u):
    """blend two pose dicts numerically (strings switch at u >= 0.5)."""
    out = dict(A)
    for k, v in B.items():
        a = A.get(k, v)
        if isinstance(v, (int, float)) and isinstance(a, (int, float)):
            out[k] = lerp(a, v, u)
        elif isinstance(v, tuple) and isinstance(a, tuple) and len(v) == len(a):
            out[k] = tuple(lerp(x, y, u) for x, y in zip(a, v))
        else:
            out[k] = v if u >= 0.5 else a
    return out

# ----------------------------------------------------------------------------- SCENE 1: HOOK (0 - 2.75)

def scene_hook(r, t):
    # camera
    if t < 1.5:
        cx, cy, z = CAM0
    else:
        u = ease_back(seg(t, 1.5, 1.68), 1.4)
        cx, cy, z = lerp(540, 545, u), lerp(1080, 905, u), lerp(1.0, 2.05, u)
        z += 0.04 * (t - 1.68) if t > 1.68 else 0
    whip = ease_in(seg(t, 2.55, 2.75))
    cx += whip * 900
    setcam(r, t, cx, cy, z)
    lamp = smooth(seg(t, 1.42, 1.5))
    lamp *= 0.6 + 0.4 * (1 if (t > 1.62 or int(t * 30) % 2) else 0)
    g = lerp3(NIGHT[0], LAMP[0], lamp), lerp3(NIGHT[1], LAMP[1], lamp)
    grade(r, *g)
    clift = hop(t, 0.14, 0.72, 120) + hop(t, 0.72, 0.98, 26)
    csy = 1 - 0.14 * bump(t, 0.70, 0.86) - 0.05 * bump(t, 0.96, 1.08)
    ff = (seg(t, 0.32, 1.0), seg(t, 0.55, 1.12))
    living_room_bg(r, t, ff, lamp, clift, csy)
    couch_back(r, clift, csy)
    k, d = sleepers(t)
    for P, extra, ph in ((k, 0.0, 0.0), (d, 0.04, 0.5)):
        jump = hop(t, 0.16 + extra, 0.86 + extra, 210)
        P["lift"] += clift + jump
        if 0.16 < t < 1.05:
            fl = math.sin((t - 0.16) * 30 + ph * 3)
            P["armL"] = -120 + 40 * fl
            P["armR"] = 120 - 40 * fl
            P["legL"], P["legR"] = -30 + 20 * fl, 30 - 20 * fl
            P["lean"] *= 0.3
            P["tilt"] *= 0.3
        if 0.72 < t < 0.95:
            P["sy"] = 1 - 0.1 * bump(t, 0.72, 0.95)
            P["sx"] = 1 + 0.06 * bump(t, 0.72, 0.95)
        if t >= 0.55:
            u = ease_back(seg(t, 0.55, 0.68), 2.5)
            P["eyes"] = "shock"
            P["eye_scale"] = lerp(1.0, 3.0, u) + 0.12 * math.sin(t * 40)
            P["px"] = 0.4 * math.sin(t * 23 + ph)
            P["py"] = 0.3 * math.cos(t * 19)
            P["mouth"] = "huge" if t > 0.6 else "o"
            P["mopen"] = 0.6 + 0.3 * math.sin(t * 12)
            P["brow_y"] = 6
        if t > 1.05:
            P["lean"] *= 0.2
            P["tilt"] = 0
            P["armL"], P["armR"] = -30, 30
        if t > 1.9:
            # they turn to each other in horror
            side = 1 if P is k else -1
            P["px"] = side * 0.9
            P["tilt"] = side * -6
            P["sweat"] = 1.0
            P["mouth"] = "huge" if P is k else "wobble"
            P["dir"] = side
        if t > 2.35:
            P["px"] = 0.0
            P["py"] = 0.6
            P["eye_scale"] = 3.3 + 0.2 * math.sin(t * 50)
    pom_follow(k, t, extra=(0, -40 * bump(t, 0.16, 0.86)))
    k["pom"] = (k["pom"][0] + 20 * math.sin(t * 25) * bump(t, 0.16, 1.2), k["pom"][1])
    draw_avatar(r, "KEV", k, t)
    draw_avatar(r, "DOM", d, t)
    couch_front(r, clift, csy)
    zzz(r, t, 1 - smooth(seg(t, 0.12, 0.3)))
    if whip > 0:
        speed_lines_h(r, t, int(200 * whip), seed=2)

# ----------------------------------------------------------------------------- SCENE 2: FRIDGE (2.75 - 7.98)

FRIDGE = (600, 640, 900, GY)


def kitchen_bg(r, t, door=0.0, cube=True):
    tile_a, tile_b = (120, 200, 190), (100, 180, 175)
    for i in range(-6, 14):
        for j in range(0, 14):
            x0, y0 = i * 110, 120 + j * 100
            r.poly(rect(x0, y0, x0 + 110, y0 + 100), tile_a if (i + j) % 2 else tile_b, (70, 130, 125), 1.4)
    for j in range(0, 14):
        y0 = GY - 10 + j * (40 + j * 8)
        for i in range(-6, 14):
            r.poly(rect(i * 160 + (j % 2) * 80, y0, i * 160 + 160 + (j % 2) * 80, GY - 10 + (j + 1) * (40 + (j + 1) * 8)),
                   (225, 220, 210) if (i + j) % 2 else (150, 140, 165), (90, 80, 100), 1.4)
    # counter + cabinets
    r.prism(rect(-600, 980, 520, GY), (200, 130, 90), sc=1.0)
    r.prism(rect(-620, 950, 540, 985), (240, 240, 245), sc=0.8)
    for k in range(-4, 3):
        r.poly(rect(k * 180 + 20, 1010, k * 180 + 180, GY - 20), (215, 145, 100), (120, 70, 50), 2)
        r.poly(rect(k * 180 + 90, 1040, k * 180 + 110, 1050), (90, 70, 60))
    r.prism(rect(-600, 360, 500, 600), (200, 130, 90), sc=1.0)
    # fridge
    x0, y0, x1, y1 = FRIDGE
    fc = (225, 240, 245)
    r.prism(rect(x0, y0, x1, y1), fc, sc=1.4)
    if door > 0.02:
        r.poly(rect(x0 + 14, y0 + 14, x1 - 14, y1 - 14), (230, 248, 255), (120, 150, 170), 2)
        r.glow((x0 + x1) / 2, (y0 + y1) / 2, 360 * door, (200, 240, 255), int(130 * door))
        for k, yy in enumerate((820, 980, 1140)):
            r.prism(rect(x0 + 20, yy, x1 - 20, yy + 10), (180, 220, 240), sc=0.5)
        if cube:
            r.prism(rect(740, 966, 756, 980), (200, 150, 90), sc=0.4)
        # door swung out to the right (hinged at x1)
        a = clamp(door, 0, 1.15) * 105
        wd = (x1 - x0) * abs(math.cos(math.radians(a)))
        off = 40 * math.sin(math.radians(a))
        r.prism([(x1, y0), (x1 + wd + 4, y0 - off), (x1 + wd + 4, y1 + off), (x1, y1)], (205, 225, 235), sc=0.8)
    else:
        r.line([(x0 + 10, 900), (x1 - 10, 900)], (150, 170, 180), 3)
        r.prism(rect(x0 + 22, 720, x0 + 36, 860), (160, 170, 180), sc=0.5)
        r.prism(rect(x0 + 22, 940, x0 + 36, 1080), (160, 170, 180), sc=0.5)


def scene_fridge(r, t):
    door = ease_back(seg(t, 3.05, 3.3), 2.2)
    shades = seg(t, 4.12, 4.32)
    cough = seg(t, 3.8, 4.15) if 3.8 < t < 4.15 else 0
    # moth path: out of the fridge, cough, sunglasses, then chill hovering
    mx = keyframes(t, [(3.45, 750), (3.75, 700), (5.4, 690)])
    my = keyframes(t, [(3.45, 975), (3.75, 800), (5.4, 790)]) + 12 * wave(t, 1.0)
    # shots
    if t < 3.3:
        cxw = lerp(-700, 0, ease_out(seg(t, 2.75, 2.98)))
        setcam(r, t, 520 + cxw, 1000, 1.05)
    elif t < 3.75:
        u = ease_back(seg(t, 3.3, 3.45), 1.5)
        setcam(r, t, lerp(560, 735, u), lerp(1000, 920, u), lerp(1.05, 2.3, u))
    elif t < 5.4:
        z = 1.35 + 0.28 * bump(t, 4.62, 5.1)          # punch on "MID"
        setcam(r, t, 560, 1000, z)
    elif t < 7.42:
        z = 1.75 + 0.05 * (t - 5.4) + 0.3 * ease_back(seg(t, 6.55, 6.75))
        setcam(r, t, 330 + 40 * seg(t, 6.55, 6.75), 950 - 60 * seg(t, 6.55, 6.75), z)
    else:
        setcam(r, t, 540, 1010, 1.05 + 0.2 * ease_back(seg(t, 7.42, 7.55)))
    grade(r, (1, 1, 1), (0, 0, 0))
    kitchen_bg(r, t, door, cube=True)
    # bros
    run_in = ease_out(seg(t, 2.75, 3.05))
    k = default_pose(x=lerp(-200, 470, run_in), y=GY, s=1.05, eyes="lid", dir=1)
    d = default_pose(x=lerp(-420, 230, run_in), y=GY, s=1.05, eyes="lid", dir=1)
    breathe(k, t)
    breathe(d, t, 3.0, 0.4)
    if t < 3.05:
        run_pose(k, t, 4)
        run_pose(d, t, 4, 0.9)
    elif t < 3.4:
        u = bump(t, 3.0, 3.4)
        k["lean"] = -14 * u
        k["armR"] = 80 - 40 * u
        d["armL"] = -40
    if t >= 3.3:
        k["eyes"] = "lid"
        k["px"] = 0.8
        d["px"] = 0.8
    if 3.75 <= t < 5.4:
        k["armR"] = 95 + 6 * math.sin(t * 9)   # pointing at the sad fridge
        k["lean"] = -4
        k["brow"] = -10
        d["armL"], d["armR"] = -20, 30
        d["mouth"] = "frown"
        d["px"] = -0.6
    if 5.4 <= t < 7.42:
        d["armL"], d["armR"] = 18 + 6 * math.sin(t * 6), -18 - 6 * math.sin(t * 6)   # hands on belly
        d["lean"] = 4 * math.sin(t * 5)
        d["steam"] = 0.0
        d["brow"] = -12
        d["eyes"] = "lid"
        d["py"] = -0.4
        k["px"] = -0.8
        d["sy"] = 1 + 0.03 * math.sin(t * 25) * bump(t, 5.4, 5.9)
    if t >= 7.42:
        # stiff "quest accepted" pose, then zoom off
        pop = ease_back(seg(t, 7.42, 7.52), 3)
        for P, sd in ((k, 1), (d, -1)):
            P["armL"] = lerp(P["armL"], -165, pop)
            P["armR"] = lerp(P["armR"], 165, pop)
            P["legL"], P["legR"] = -18 * pop, 18 * pop
            P["eyes"] = "lid"
            P["mouth"] = "grin"
            P["lift"] = 30 * pop
        zoom_off = ease_in(seg(t, 7.68, 7.8))
        if t >= 7.68:
            # dust outlines left behind
            for P, nm in ((k, "KEV"), (d, "DOM")):
                ghost = dict(P)
                a = 1 - seg(t, 7.68, 7.98)
                r.mul, r.add = (0, 0, 0), (215, 185, 140)
                r_alpha_draw(r, nm, ghost, t, int(170 * a))
                r.mul, r.add = (1, 1, 1), (0, 0, 0)
                for j in range(6):
                    ph = seg(t, 7.68, 7.98)
                    px = P["x"] - 60 + j * 25 - ph * 60
                    py = GY - 20 - 20 * hash01("dp", j) - ph * 40
                    rr = 20 + 40 * ph
                    r.poly(circle_pts(px, py, rr, rr * 0.8, 8), (230, 205, 160, int(200 * a)))
            k["x"] += zoom_off * 1400
            d["x"] += zoom_off * 1600
            run_pose(k, t, 6)
            run_pose(d, t, 6)
    lipsync(k, "KEV", t, k["mouth"])
    lipsync(d, "DOM", t, d["mouth"])
    pom_follow(k, t, vx=(4000 if 7.68 <= t else (2000 if t < 3.05 else 0)))
    if t < 7.68 or t < 7.85:
        draw_avatar(r, "DOM", d, t)
        draw_avatar(r, "KEV", k, t)
    if t > 3.42:
        draw_moth(r, mx, my, 1.1 if t < 3.75 else 0.9, t, shades=shades, cough=cough)
    # thought bubble: possum in a tuxedo
    tb = ease_back(seg(t, 6.45, 6.62), 2) * (1 - seg(t, 7.3, 7.42))
    if tb > 0.01:
        bx, by = 470, 700
        for j, (ox, oy, rr) in enumerate(((330 - bx, 880 - by, 10), (360 - bx, 830 - by, 16))):
            r.poly(circle_pts(bx + ox, by + oy, rr * tb, rr * tb, 10), (255, 255, 255), (60, 60, 80), 2)
        r.poly(circle_pts(bx, by, 150 * tb, 110 * tb, 12), (255, 255, 255), (60, 60, 80), 2.4)
        draw_possum_tux(r, bx, by + 10, 0.9 * tb, t)
    if t > 7.68:
        speed_lines_h(r, t, 190, seed=4)


def r_alpha_draw(r, name, P, t, alpha):
    """draw an avatar as a translucent flat silhouette (dust outline)."""
    old = r.col

    def col(c):
        base = old(tuple(c[:3]))
        return base + (alpha,)
    r.col = col
    draw_avatar(r, name, P, t)
    r.col = old

# ----------------------------------------------------------------------------- SCENE 3: LIGHT FOREST (7.98 - 16.0)

def unicorn_state(t):
    """unicorn struts in slow-mo, stops, winks, gets offended, struts off."""
    if t < 10.15:
        u = seg(t, 9.0, 10.15)
        x = lerp(1250, 720, ease_out(u))
        gait = (t - 9.0) * 0.6
        flip = -1
    elif t < 15.25:
        x = 720
        gait = (10.15 - 9.0) * 0.6
        flip = -1
    else:
        x = 720 + 1100 * ease_in(seg(t, 15.25, 16.0))
        gait = (t - 15.25) * 1.8
        flip = 1
    return x, gait, flip


def scene_forest(r, t):
    P = None
    if t < 9.0:
        # running + bouncing on the boing mushrooms
        u = seg(t, 7.98, 9.0)
        camx = lerp(300, 820, u)
        setcam(r, t, camx, 980, 1.1)
        grade(r, (1, 1, 1), (0, 0, 0))
        boings = (8.22, 8.55, 8.88)
        squash = [bump(t, b - 0.02, b + 0.16) for b in boings]
        kx = lerp(-100, 1250, u)
        P = forest(r, t, 0.0)
        forest_front(r, t, P, lit_x=kx, squash=squash)
        for name, dx, delay in (("DOM", -170, 0.06), ("KEV", 0, 0.0)):
            A = default_pose(x=kx + dx, y=GY, s=1.0, dir=1, eyes="lid")
            breathe(A, t)
            run_pose(A, t, 4)
            hb = 0.0
            for b0, b1 in zip((7.98,) + boings, boings + (9.2,)):
                hb += hop(t - delay, b0, b1, 300)
            A["lift"] += hb
            A["mouth"] = "grin"
            A["armL"], A["armR"] = -150 + 20 * math.sin(t * 8), 150 - 20 * math.sin(t * 8)
            if name == "KEV":
                pom_follow(A, t, 1500, (0, -20 if hb > 40 else 0))
            draw_avatar(r, name, A, t)
        return
    ux, gait, flip = unicorn_state(t)
    # camera per shot
    if t < 10.55:
        setcam(r, t, 520, 1050, 1.22 + 0.05 * (t - 9))
    elif t < 12.45:
        z = 1.25 + 0.22 * bump(t, 11.45, 12.2)       # punch on AURA FARMING
        setcam(r, t, 470, 990, z)
    elif t < 14.55:
        hz = ease_io(seg(t, 13.25, 13.55))
        setcam(r, t, lerp(470, 633, hz), lerp(1020, 960, hz), lerp(1.3, 2.6, hz))
    else:
        setcam(r, t, 560, 1040, 1.25)
    slowmo = bump(t, 9.0, 10.7)
    grade(r, (1, 1, 1), (18 * slowmo, 0, 22 * slowmo))
    P = forest(r, t * (1 - 0.6 * slowmo), 0.0)
    forest_front(r, t, P, lit_x=2000, mush=((60, 150), (980, 200)))
    # rainbow trail behind the unicorn (stepped bands)
    rainbow = [(255, 70, 80), (255, 160, 40), (255, 230, 60), (80, 220, 110), (70, 160, 255), (170, 100, 255)]
    trail_len = 520 if t < 15.25 else 900
    for k, c in enumerate(rainbow):
        for st in range(6):
            sx0 = ux - flip * (120 + st * trail_len / 6)
            sx1 = sx0 - flip * (trail_len / 6 + 2)
            yy = GY - 175 + k * 13 - st * 6 + 4 * wave(t, 1.0, st * 0.15)
            a = int(255 * (1 - st / 7))
            r.poly(rect(min(sx0, sx1), yy, max(sx0, sx1), yy + 13), c + (a,))
    # bros watching
    k = default_pose(x=360, y=GY, s=1.0, dir=1, eyes="lid")
    d = default_pose(x=210, y=GY, s=1.0, dir=1, eyes="lid")
    breathe(k, t)
    breathe(d, t, 3.0, 0.4)
    k["px"], d["px"] = 0.9, 0.9
    if t < 10.55:
        for A in (k, d):
            A["mouth"] = "o"
            A["mopen"] = 0.7
            A["eyes"] = "lid"
            A["lean"] = 4 * slowmo
        k["blush"] = d["blush"] = slowmo
    elif t < 12.45:
        k["armR"] = 100 + 8 * math.sin(t * 7)
        k["mouth"] = "grin"
    elif t < 14.55:
        d["armR"] = 120 + 10 * math.sin(t * 8)
        d["mouth"] = "grin"
        k["mouth"] = "grin"
    else:
        for A in (k, d):
            A["armL"], A["armR"] = -70, 70           # shrug
            A["mouth"] = "flat"
            A["brow"] = -8
            A["tilt"] = 8 * math.sin(t * 3)
    lipsync(k, "KEV", t, k["mouth"])
    lipsync(d, "DOM", t, d["mouth"])
    pom_follow(k, t)
    # unicorn
    U = dict(gait=gait, flip=flip, mane_blow=1.0, wink=1.0 if 10.25 <= t < 10.6 else 0.0,
             offended=1.0 if 14.55 <= t < 15.25 else 0.0, head_turn=1.0 if 10.2 < t < 10.6 else 0.0)
    uy = GY + 5 - (6 * abs(math.sin(2 * math.pi * gait)))
    if 14.95 < t < 15.3:   # rears up in a huff
        uy -= 30 * bump(t, 14.95, 15.3)
    if 11.0 < t < 12.5:   # aura farming: rays behind
        a = bump(t, 11.0, 12.5)
        for j in range(12):
            ang = 2 * math.pi * j / 12 + t * 0.8
            r.poly([(ux, GY - 200), (ux + 700 * math.cos(ang - 0.08), GY - 200 + 700 * math.sin(ang - 0.08)),
                    (ux + 700 * math.cos(ang + 0.08), GY - 200 + 700 * math.sin(ang + 0.08))], (255, 240, 180, int(90 * a)))
    hx = draw_unicorn(r, ux, uy, 0.95, t, U)
    if 14.6 < t < 15.2:   # nostril steam puffs
        for j in range(3):
            ph = seg(t, 14.6 + j * 0.1, 15.0 + j * 0.1)
            if 0 < ph < 1:
                px, py = hx.ap(80, 10)
                r.poly(circle_pts(px - 60 * ph, py - 20 * ph, 10 + 22 * ph, 10 + 22 * ph, 8), (255, 255, 255, int(220 * (1 - ph))))
    if 10.2 < t < 10.7:     # wink sparkle
        px, py = hx.ap(20, -4)
        sp = bump(t, 10.2, 10.7)
        r.poly(star_pts(px - 30, py - 30, 34 * sp, 0.3, 4, rot=t * 200), (255, 255, 220), (200, 160, 60), 2)
    draw_avatar(r, "DOM", d, t)
    draw_avatar(r, "KEV", k, t)
    if 9.0 < t < 10.6:
        for j in range(16):      # slow-mo sparkle dust
            ph = (t * 0.25 + hash01("sm", j)) % 1.0
            x = 100 + 880 * hash01("smx", j)
            y = 1200 - 800 * ph
            r.poly(star_pts(x, y, 9, 0.35, 4, rot=ph * 180), (255, 255, 240, int(220 * math.sin(math.pi * ph))))

# ----------------------------------------------------------------------------- SCENE 4: LIGHT WIZARD (16.0 - 25.95)

WIZ_X = 720


def cottage(r, t, door_off=0.0):
    wc, roof = (240, 220, 180), (220, 90, 80)
    r.prism(rect(500, 900, 940, GY - 70), wc, sc=1.4)
    for i in range(6):
        r.line([(500, 930 + i * 55), (940, 930 + i * 55)], darkc(wc, 0.15), 2)
    r.prism([(460, 910), (980, 910), (720, 640)], roof, sc=1.4)
    r.poly([(720, 640), (980, 910), (720, 910)], darkc(roof, 0.15))
    r.prism(rect(830, 640, 880, 780), (170, 110, 90), sc=1.0)
    for wx in (560, 820):
        r.prism(rect(wx, 980, wx + 80, 1070), (255, 220, 120), sc=0.6)
        r.line([(wx + 40, 980), (wx + 40, 1070)], (120, 80, 60), 3)
        r.line([(wx, 1025), (wx + 80, 1025)], (120, 80, 60), 3)
    r.poly(rect(660, 1060, 780, GY - 70), (60, 30, 60))      # doorway
    if door_off <= 0:
        r.prism(rect(660, 1060, 780, GY - 70), (150, 95, 60), sc=0.8)
        r.circle(760, 1170, 6, (255, 210, 60))


def flying_door(r, u):
    if u <= 0 or u >= 1:
        return
    x = lerp(720, 380, u)
    y = lerp(1160, 1500, u) - 300 * math.sin(math.pi * u)
    sc = lerp(1.0, 4.0, ease_in(u))
    xf = T(x, y) @ Rot(-360 * u) @ Sc(sc)
    r.prism(xf.pts(rect(-60, -100, 60, 100)), (150, 95, 60), sc=sc * 0.8)


def smoke(r, t, t0, x, y, n=9, spread=220, color=(235, 235, 245)):
    ph = seg(t, t0, t0 + 1.0)
    if ph <= 0 or ph >= 1:
        return
    for j in range(n):
        a = 2 * math.pi * j / n + hash01("sm", j)
        rr = spread * ease_out(ph) * (0.6 + 0.4 * hash01("sr", j))
        sz = 40 + 80 * ph
        r.poly(circle_pts(x + rr * math.cos(a), y + rr * math.sin(a) * 0.6, sz, sz, 8, a0=j), color + (int(230 * (1 - ph)),))


def wizard_pose(t):
    W_ = default_pose(x=WIZ_X, y=GY - 60, s=1.15, dir=-1, eyes="open", mouth="smile")
    breathe(W_, t, 3.0, 0.2)
    pop = ease_back(seg(t, 16.05, 16.3), 2.5)
    W_["sy"] *= lerp(0.6, 1.0, pop)
    W_["sx"] *= lerp(1.3, 1.0, pop)
    W_["armL"], W_["armR"] = -150, 150          # dramatic pose
    W_["hold_r"] = lambda r, h: draw_staff(r, upright(h, 0), t, 1.0 + bump(t, 20.7, 22.6))
    W_["beard_sway"] = 0.0
    if t < 16.65:
        W_["mouth"] = "grin"
        W_["lift"] = 40 * bump(t, 16.05, 16.4)
    elif t < 18.3:
        u = ease_io(seg(t, 16.65, 17.1))
        W_["armL"] = lerp(-150, -20, u)
        W_["armR"] = lerp(150, 25, u)
        W_["eyes"] = "open"
        W_["px"] = -0.6
    elif t < 20.3:
        # outrage: twitchy, stomping, steaming
        W_["eyes"] = "shock"
        W_["eye_scale"] = 1.8 + (0.5 if int(t * 15) % 3 == 0 else 0)
        W_["brow"] = 22
        W_["steam"] = 1.0
        W_["armL"] = -120 + 30 * math.sin(t * 20)
        W_["armR"] = 140 + 20 * math.sin(t * 17)
        W_["lift"] = hop((t - 18.6) % 0.36, 0, 0.36, 40) if t > 18.6 else 0
        W_["beard_sway"] = 3 * math.sin(t * 30)
        W_["hat_sway"] = math.sin(t * 25)
        W_["robe_sway"] = 10 * math.sin(t * 24)
        W_["mouth"] = "huge"
        W_["mopen"] = 0.8
    elif t < 20.7:
        u = seg(t, 20.3, 20.7)        # deep calming breath
        W_["eyes"] = "closed"
        W_["sy"] *= 1 + 0.05 * bump(t, 20.3, 20.7)
        W_["armL"], W_["armR"] = -30, 30
        W_["mouth"] = "flat"
    elif t < 22.45:
        W_["eyes"] = "open"
        W_["brow"] = 14
        W_["lean"] = -8 * seg(t, 20.7, 22.4)
        W_["armL"] = -60 - 30 * seg(t, 20.7, 22.4)
        W_["armR"] = 150
        W_["px"] = -0.8
    else:
        up = 1.0 - seg(t, 23.1, 23.5)
        W_["beard_up"] = up
        W_["eyes"] = "shock" if t < 23.2 else "open"
        W_["eye_scale"] = 1.6 if t < 23.2 else 1.0
        W_["hat_sway"] = 1.2 * up
        W_["armL"], W_["armR"] = -150 * up - 20, 160
        W_["px"] = -0.7
        if t > 24.0:
            W_["brow"] = 18
            W_["eyes"] = "angry"
            W_["px"] = -1
    return W_


def scene_wizard(r, t):
    tf = t
    frozen = 18.3 <= t < 18.6
    if frozen:
        tf = 18.3
    # camera
    if t < 16.65:
        u = ease_back(seg(t, 16.0, 16.15), 1.6)
        setcam(r, t, lerp(540, 690, u), lerp(1000, 930, u), lerp(1.0, 1.5, u))
    elif t < 18.3:
        setcam(r, t, 470, 1000, 1.1 + 0.03 * (t - 16.65))
    elif frozen:
        setcam(r, t, 470, 1000, 1.15 + 0.4 * ease_out(seg(t, 18.3, 18.6)), shake=0)
    elif t < 19.2:
        setcam(r, t, WIZ_X - 6, 950, 4.6)
    elif t < 20.7:
        setcam(r, t, WIZ_X - 40, 950, 1.5 + 0.1 * math.sin(t * 3))
    elif t < 22.45:
        z = lerp(1.3, 2.1, ease_in(seg(t, 20.7, 22.45)))
        setcam(r, t, lerp(WIZ_X - 40, WIZ_X + 10, seg(t, 20.7, 22.4)), lerp(970, 900, seg(t, 20.7, 22.4)), z)
    elif t < 22.85:
        setcam(r, t, WIZ_X - 20, 860, 1.4)
    elif t < 24.05:
        setcam(r, t, 290, 990, 1.55 + 0.2 * bump(t, 23.5, 24.0))
    elif t < 25.1:
        setcam(r, t, 270, 950, 1.95)
    else:
        setcam(r, t, 300, 940, 1.95)
    dark = smooth(seg(tf, 20.7, 22.4)) * (1 - seg(tf, 22.45, 23.0))
    grade(r, (1 - 0.35 * dark, 1 - 0.4 * dark, 1 - 0.15 * dark), (0, 0, 10 * dark))
    if frozen:
        grade(r, (0.85, 0.8, 0.95), (30, 20, 40))
    P = forest(r, tf, 0.0, cubes=1 - dark)
    if 22.45 <= tf < 22.8:      # lightning bolt
        a = 1 - seg(tf, 22.45, 22.8)
        pts = [(880, 240), (820, 450), (900, 470), (790, 760), (860, 770), (760, 1000)]
        r.line(pts, (255, 255, 255, int(255 * a)), 14)
        r.line(pts, (180, 220, 255, int(255 * a)), 6)
    cottage(r, tf, door_off=1.0 if tf >= 16.0 else 0.0)
    forest_front(r, tf, P, lit_x=3000, mush=((100, 140), (980, 160)), plants=True)
    W_ = wizard_pose(tf)
    lipsync(W_, "WIZ", tf, W_["mouth"])
    if 18.6 <= tf < 19.2:
        W_["mouth"] = "huge"
        W_["mopen"] = 1.0
    k = default_pose(x=330, y=GY, s=1.0, dir=1, eyes="lid", px=0.7)
    d = default_pose(x=150, y=GY, s=1.0, dir=1, eyes="lid", px=0.7)
    breathe(k, tf)
    breathe(d, tf, 3.0, 0.4)
    if 16.0 <= tf < 16.65:
        for A in (k, d):
            A["eyes"] = "shock"
            A["eye_scale"] = 2.2
            A["mouth"] = "o"
            A["mopen"] = 0.8
            A["lean"] = -10
    elif tf < 18.6:
        k["armR"] = 150 + 18 * math.sin(tf * 12)    # casual wave
        k["mouth"] = "grin"
    elif tf < 20.7:
        for A in (k, d):
            A["eyes"] = "shock"
            A["eye_scale"] = 1.5
            A["lean"] = -6
            A["sweat"] = 1.0
            A["mouth"] = "wobble"
    elif tf < 22.85:
        for A in (k, d):
            A["mouth"] = "o"
            A["mopen"] = 0.4
            A["lean"] = 4
        if tf > 22.45:
            for A in (k, d):
                A["eyes"] = "shock"
                A["eye_scale"] = 2.5
                A["lift"] = hop(tf, 22.45, 22.75, 60)
    elif tf < 24.05:
        d["armR"] = 150
        d["mouth"] = "grin"
        k["px"] = -0.8
    else:
        k["lean"] = 14
        k["armL"] = -165
        k["px"] = -1.0
        k["tilt"] = -10
        d["px"] = 1.0
        d["tilt"] = 6
        if tf >= 25.1:
            k["eyes"] = "shock"
            k["eye_scale"] = 2.6
            k["sweat"] = 1
            k["mouth"] = "wobble"
            k["lean"] = 10
            k["px"] = 1.0
            d["eyes"] = "shock"
            d["eye_scale"] = 2.0
    lipsync(k, "KEV", tf, k["mouth"])
    lipsync(d, "DOM", tf, d["mouth"])
    pom_follow(k, tf)
    if tf < 25.1:
        if tf >= 16.05:
            draw_avatar(r, "WIZ", W_, tf)
    draw_avatar(r, "DOM", d, tf)
    draw_avatar(r, "KEV", k, tf)
    smoke(r, tf, 16.0, 720, 1180, 10, 260)
    if 16.0 <= tf < 16.7:
        for j in range(14):
            ph = seg(tf, 16.0, 16.7)
            a = 2 * math.pi * j / 14
            x, y = 720 + 380 * ph * math.cos(a), 1100 + 300 * ph * math.sin(a)
            r.poly(star_pts(x, y, 16 * (1 - ph) + 4, 0.35, 4, rot=ph * 300), (255, 250, 180))
    flying_door(r, seg(tf, 16.0, 16.45))
    if tf >= 25.1:
        # the wizard ZOOMS in, inches from Kev's face
        u = ease_back(seg(tf, 25.1, 25.25), 1.2)
        Z = wizard_pose(24.5)
        Z.update(x=lerp(1250, 480, u), y=1030 + 2.2 * 288, s=2.2, eyes="angry", brow=24, armL=-30, armR=30, hold_r=None,
                 lean=-12, tilt=-8, px=-1.0, beard_sway=-2 * (1 - u))
        lipsync(Z, "WIZ", tf, "flat")
        if Z["mouth"] == "talk":
            Z["mouth"] = "huge"
            Z["mopen"] = 0.6 + 0.4 * speaking("WIZ", tf)
        draw_avatar(r, "WIZ", Z, tf)
        if tf < 25.35:
            speed_lines_radial(r, tf, 540, 960, 200)
    if frozen:
        vignette_bars(r, 1.0)
    flash(r, (1 - seg(t, 22.45, 22.62)) ** 2 * (1 if t >= 22.45 else 0) * 0.7)

# ----------------------------------------------------------------------------- SCENE 5: DARK FOREST (25.95 - 34.0)

def scene_dark(r, t):
    m = smooth(seg(t, 25.95, 27.4))
    if t < 27.25:
        setcam(r, t, lerp(380, 460, seg(t, 25.95, 27.25)), 1040, 1.3)
    elif t < 29.45:
        setcam(r, t, 440, 1010, 1.45 + 0.04 * (t - 27.25))
    elif t < 30.0:
        setcam(r, t, 560, 1000, lerp(1.2, 1.45, ease_in(seg(t, 29.45, 30.0))))
    elif t < 30.25:
        setcam(r, t, 790, 600, 2.8 + 0.6 * ease_back(seg(t, 30.0, 30.1)))
    elif t < 32.0:
        setcam(r, t, 420, 900, 1.4)
    elif t < 33.8:
        setcam(r, t, 330, 960, 1.75)
    else:
        u = ease_in(seg(t, 33.8, 34.0))
        setcam(r, t, 330 + 600 * u, 960, 1.75)
    grade(r, (1, 1, 1), (0, 0, 0))
    P = forest(r, t, m, eyes=smooth(seg(t, 26.6, 27.4)), cubes=1.0)
    forest_front(r, t, P, lit_x=-9999, mush=((90, 150), (1000, 190)), plants=True)
    # owl in the tree
    owl_x, owl_y = 790, 600
    branch = mixc(PAL_LIGHT["trunk"], PAL_DARK["trunk"], m)
    r.prism(rect(560, owl_y + 30, 1100, owl_y + 50), branch, sc=0.8)
    hoot = bump(t, 30.0, 30.4)
    draw_owl(r, owl_x, owl_y + 30, 1.1, t, eyes_open=1.0 if t > 29.9 else 0.15 + 0.85 * (int(t * 2) % 7 == 0), hoot=hoot)
    walk = seg(t, 25.95, 29.45)
    bx = lerp(250, 470, walk)
    k = default_pose(x=bx + 90, y=GY, s=1.0, dir=1, eyes="lid", px=0.5)
    d = default_pose(x=bx - 60, y=GY, s=1.0, dir=1, eyes="lid", px=0.5)
    breathe(k, t, 1.5)
    breathe(d, t, 1.5, 0.3)
    if t < 29.45:
        # inching forward, clinging to each other
        ph = t * 1.6
        for A in (k, d):
            A["legL"] = 12 * math.sin(2 * math.pi * ph)
            A["legR"] = -12 * math.sin(2 * math.pi * ph)
            A["lift"] = 5 * abs(math.sin(2 * math.pi * ph))
            A["sweat"] = m
            A["mouth"] = "wobble"
            A["brow"] = -14
            A["px"] = math.sin(t * 2.2)
        k["armL"] = -60
        d["armR"] = 70
        d["lean"] = 8
        k["lean"] = -4
    elif t < 30.25:
        for A in (k, d):
            A["eyes"] = "lid"
            A["px"], A["py"] = 0.8, -0.8
            A["sweat"] = 1
            A["mouth"] = "wobble"
            A["sy"] = 1 - 0.03 * seg(t, 29.45, 30.0)
    elif t < 31.3:
        # SCREAM: leap into each other's arms
        u = ease_out(seg(t, 30.25, 30.45))
        jump = hop(t, 30.25, 31.35, 230)
        mid = (k["x"] + d["x"]) / 2
        k["x"] = lerp(k["x"], mid + 42, u)
        d["x"] = lerp(d["x"], mid - 42, u)
        for A, sd in ((k, -1), (d, 1)):
            A["lift"] = jump + (40 if A is d else 0)
            A["eyes"] = "shock"
            A["eye_scale"] = 3.0 + 0.3 * math.sin(t * 50)
            A["mouth"] = "scream"
            A["mopen"] = 1.0
            A["armL"], A["armR"] = (-50, -70) if sd < 0 else (70, 50)
            A["legL"], A["legR"] = -25 + 15 * math.sin(t * 40), 25 - 15 * math.sin(t * 40)
            A["sweat"] = 1
            A["brow_y"] = 10
        d["tilt"] = -10
        k["tilt"] = 10
    elif t < 32.0:
        # drop, then act casual
        sq = bump(t, 31.3, 31.5)
        for A in (k, d):
            A["sy"] = 1 - 0.15 * sq
            A["sx"] = 1 + 0.1 * sq
        if t > 31.45:
            k["armL"], k["armR"] = -160, 160        # hands behind head
            k["eyes"] = "lid"
            k["px"] = -1
            k["mouth"] = "o"
            k["mopen"] = 0.2
            k["tilt"] = -8
            d["armL"], d["armR"] = 30, -30           # arms crossed-ish
            d["eyes"] = "lid"
            d["px"] = 1
            d["mouth"] = "smirk"
            d["tilt"] = 8
    else:
        d["sweat"] = 1
        d["eyes"] = "lid"
        d["armR"] = 140 + 10 * math.sin(t * 7)     # fanning himself
        d["px"] = -0.6
        k["armL"], k["armR"] = -160, 160
        k["px"] = -1
        k["mouth"] = "smirk"
    lipsync(k, "KEV", t, k["mouth"])
    lipsync(d, "DOM", t, d["mouth"])
    pom_follow(k, t, extra=(0, -30 if 30.3 < t < 31.2 else 0))
    draw_avatar(r, "DOM", d, t)
    draw_avatar(r, "KEV", k, t)
    if t > 33.8:
        speed_lines_h(r, t, 180, seed=7)

# ----------------------------------------------------------------------------- SCENE 6: CASTLE REVEAL (34.0 - 37.0)

def castle(r, t, x=540, y=930, s=1.0):
    xf = T(x, y) @ Sc(s)
    sc = xf.scale()
    stone, roofc = (95, 85, 130), (70, 40, 110)
    r.prism(xf.pts(rect(-150, -260, 150, 0)), stone, sc=sc)
    for i in range(-150, 150, 40):
        r.prism(xf.pts(rect(i + 4, -290, i + 28, -260)), stone, sc=sc * 0.6)
    for tx in (-200, 200):
        r.prism(xf.pts(rect(tx - 50, -360, tx + 50, 0)), stone, sc=sc)
        r.poly(xf.pts([(tx - 66, -360), (tx, -500), (tx, -360)]), lightc(roofc, 0.15), outc(roofc), 2.4, sc)
        r.poly(xf.pts([(tx, -360), (tx, -500), (tx + 66, -360)]), darkc(roofc, 0.15), outc(roofc), 2.4, sc)
        r.line(xf.pts([(tx, -500), (tx, -550)]), (60, 40, 50), 3, sc)
        fl = 8 * wave(t, 0.5, tx / 400)
        r.poly(xf.pts([(tx, -550), (tx + 40, -538 + fl), (tx, -526)]), (200, 60, 255))
        for wy in (-300, -200):
            r.poly(xf.pts(rect(tx - 10, wy, tx + 10, wy + 30)), (255, 220, 100))
    r.prism(xf.pts([(-50, -380), (50, -380), (40, -260), (-40, -260)]), stone, sc=sc)
    r.poly(xf.pts([(-62, -380), (0, -480), (0, -380)]), lightc(roofc, 0.15), outc(roofc), 2.4, sc)
    r.poly(xf.pts([(0, -380), (0, -480), (62, -380)]), darkc(roofc, 0.15), outc(roofc), 2.4, sc)
    r.poly(xf.pts([(-45, 0), (-45, -90), (-25, -115), (25, -115), (45, -90), (45, 0)]), (40, 25, 50), outc(stone), 2, sc)
    for wx in (-100, 100, -10):
        r.poly(xf.pts(rect(wx - 12, -200, wx + 12, -165)), (255, 220, 100))


def scene_castle(r, t):
    if t < 35.7:
        z = 1.0 + 0.1 * seg(t, 34.0, 35.7)
        setcam(r, t, 540, 960, z)
    else:
        setcam(r, t, 480, 1225, 2.1 + 0.2 * bump(t, 35.85, 36.2))
    grade(r, (1, 1, 1), (0, 0, 0))
    sky_facets(r, (12, 8, 36), (70, 30, 100), seed=11)
    for k in range(30):
        sx, sy = hash01("cs", k) * W, 240 + hash01("cy", k) * 800
        a = int(200 + 55 * wave(t, 2.0, hash01("cp", k)))
        r.d.polygon([(p[0] * S, p[1] * S) for p in star_pts(sx, sy, 7, 0.3, 4)], fill=(255, 255, 230, a))
    crystal_moon(r, 560, 560, 250, t, 1.0)
    # bats
    for j in range(4):
        ph = (t / 3.0 + j * 0.25) % 1.0
        bx, by = -100 + 1300 * ph, 520 + 160 * math.sin(ph * 6 + j)
        fl = 18 * wave(t, 0.3, j * 0.2)
        r.poly([(bx - 30, by - fl), (bx - 8, by), (bx, by - 6), (bx + 8, by), (bx + 30, by - fl), (bx, by + 8)], (20, 10, 30))
    hill = (40, 34, 74)
    r.poly([(-600, 1600), (-100, 1080), (280, 930), (800, 930), (1180, 1080), (1700, 1600)], hill, outc(hill), 2.4)
    r.poly([(280, 930), (540, 930), (300, 1600), (-100, 1600), (-100, 1080)], lightc(hill, 0.08))
    r.poly([(800, 930), (1180, 1080), (1700, 1600), (900, 1600)], darkc(hill, 0.18))
    castle(r, t, 540, 940, 1.0)
    # path
    r.poly([(500, 940), (580, 940), (720, 1600), (360, 1600)], (60, 50, 90), outc(hill), 2)
    for j in range(6):
        tx = [60, 160, 260, 820, 920, 1010][j]
        tree(r, tx, 1330 + 30 * (j % 2), 360, PAL_DARK["leaf"], PAL_DARK["leaf_l"], PAL_DARK["trunk"], 1.0, j)
    k = default_pose(x=560, y=1520, s=0.95, dir=1, eyes="lid", py=-1, px=0.3)
    d = default_pose(x=400, y=1520, s=0.95, dir=1, eyes="lid", py=-1, px=0.3)
    breathe(k, t, 1.5)
    breathe(d, t, 1.5, 0.3)
    for A in (k, d):
        A["mouth"] = "o"
        A["mopen"] = 0.5
        if t > 35.7:
            A["py"] = 0.0
            A["px"] = 0.0
            A["eyes"] = "shock"
            A["eye_scale"] = 1.7
            A["sweat"] = 1
            A["mouth"] = "flat"
            g = bump(t, 35.85, 36.25)
            A["sy"] = 1 - 0.07 * g
            A["sx"] = 1 + 0.04 * g
            A["tilt"] = 0
            if 35.85 < t < 36.25:
                A["mouth"] = "o"
                A["mopen"] = 0.3
                A["eyes"] = "closed"
    pom_follow(k, t)
    draw_avatar(r, "DOM", d, t)
    draw_avatar(r, "KEV", k, t)
    if 35.85 < t < 36.3:        # gulp lumps
        for A in (k, d):
            ph = seg(t, 35.9, 36.25)
            hx = A["x"]
            hy = A["y"] - 0.95 * (242 + 4) + ph * 60
            r.poly(circle_pts(hx, hy, 16, 12, 10), (250, 200, 160) if A is d else (232, 172, 120), (60, 30, 30), 2)

# ----------------------------------------------------------------------------- SCENE 7: CASTLE SNEAK (37.0 - 51.0)

def hall_bg(r, t, warm=1.0, x0=-800, x1=2400, torches=True, silhouette=False):
    stone = (70, 64, 100) if not silhouette else (255, 140, 60)
    for j in range(0, 18):
        y0 = -370 + j * 90
        off = (j % 2) * 75
        for i in range(-8, 22):
            bx = i * 150 + off
            v = 1 + (hash01("br", i, j) - 0.5) * 0.12
            c = tuple(int(clamp(cc * v, 0, 255)) for cc in stone)
            r.poly(rect(bx, y0, bx + 150, y0 + 90), c, darkc(stone, 0.35), 2)
    for j in range(0, 14):
        y0 = 1250 + j * (40 + j * 10)
        for i in range(-8, 20):
            r.poly(rect(i * 200 + (j % 2) * 100, y0, i * 200 + 200 + (j % 2) * 100, 1250 + (j + 1) * (40 + (j + 1) * 10)),
                   (52, 46, 74) if (i + j) % 2 else (44, 40, 64), (25, 20, 40), 1.6)
    if torches:
        for i in range(-2, 6):
            tx = i * 420 + 120
            ty = 760
            r.glow(tx, ty - 40, 260, (255, 170, 80), int(120 * warm))
            r.prism(rect(tx - 12, ty, tx + 12, ty + 70), (90, 70, 60), sc=0.6)
            for k in range(3):
                f = 0.75 + 0.25 * wave(t, 0.5, k * 0.33 + i * 0.1)
                hh = (70 - k * 18) * f
                ww = 26 - k * 7
                c = [(255, 120, 40), (255, 190, 60), (255, 245, 170)][k]
                r.poly([(tx - ww, ty), (tx + 4 * wave(t, 0.25, k * 0.2 + i * 0.3), ty - hh), (tx + ww, ty)], c)
            if i % 2 == 0:
                bx = tx + 210
                r.prism(rect(bx - 50, 420, bx + 50, 640), (170, 40, 70), sc=0.6)
                r.poly([(bx - 50, 640), (bx, 690), (bx + 50, 640)], (170, 40, 70), outc((170, 40, 70)), 2)
                r.poly(star_pts(bx, 520, 26, 0.45, 5), (255, 210, 70))


def throne(r, x, y):
    c, cush = (60, 40, 70), (150, 60, 190)
    r.prism(rect(x - 140, y - 520, x + 140, y), c, sc=1.2)
    for k in range(5):
        sx = x - 120 + k * 60
        r.poly([(sx - 18, y - 520), (sx, y - 590 - 20 * (k % 2)), (sx + 18, y - 520)], lightc(c, 0.1), outc(c), 2)
    r.prism(rect(x - 110, y - 480, x + 110, y - 180), cush, sc=0.8)
    r.prism(rect(x - 170, y - 240, x - 120, y), c, sc=1.0)
    r.prism(rect(x + 120, y - 240, x + 170, y), c, sc=1.0)
    r.prism(rect(x - 140, y - 190, x + 140, y - 140), cush, sc=0.8)


DW_X = 760


def snore_phase(t):
    """returns (inhale 0..1, exhale 0..1) for the dark wizard's snores."""
    inh = exh = 0.0
    for t0 in (39.2, 42.0, 43.4, 49.8):
        inh = max(inh, bump(t, t0 - 0.9, t0))
        exh = max(exh, bump(t, t0, t0 + 1.0))
    return inh, exh


def dark_wizard_pose(t, rolled=0.0):
    Dw = default_pose(x=DW_X, y=GY - 80, s=1.1, eyes="closed", mouth="o", mopen=0.3)
    inh, exh = snore_phase(t)
    Dw["breath"] = 2.5 * inh - 1.0 * exh
    Dw["sx"] *= 1 + 0.06 * inh
    Dw["mopen"] = 0.2 + 1.0 * exh
    Dw["lean"] = 8 - 22 * rolled
    Dw["tilt"] = 20 - 44 * rolled + 3 * wave(t, 3.0)
    Dw["armL"], Dw["armR"] = -10, 12
    Dw["flip"] = 1 if rolled < 0.5 else -1
    return Dw


def wind_lines(r, t, amount, x0, y0):
    if amount <= 0.02:
        return
    for j in range(9):
        ph = (t * 2.5 + hash01("wl", j)) % 1.0
        x = x0 - 700 * ph
        y = y0 - 150 + 300 * hash01("wy", j)
        r.line([(x, y), (x - 90, y + 6 * math.sin(ph * 8)), (x - 180, y)], (220, 220, 255, int(200 * amount * math.sin(math.pi * ph))), 4)


def scene_sneak(r, t):
    if t < 39.0:
        # tiptoe montage: two quick shots
        sil = t >= 38.0
        u = seg(t, 37.0, 38.0) if not sil else seg(t, 38.0, 39.0)
        setcam(r, t, lerp(400, 700, u), 1000, 1.15 if not sil else 1.3)
        grade(r, (0.8, 0.75, 1.0), (0, 0, 10))
        hall_bg(r, t, silhouette=sil, torches=not sil)
        bx = lerp(150, 900, u)
        for name, dx in (("DOM", -170), ("KEV", 0)):
            A = default_pose(x=bx + dx, y=GY, s=1.0, dir=1, eyes="lid", mouth="wobble", sweat=0.6)
            breathe(A, t)
            tiptoe_pose(A, t, 2.0)
            if name == "KEV":
                pom_follow(A, t, 300)
            if sil:
                r.mul, r.add = (0, 0, 0), (25, 12, 30)
            draw_avatar(r, name, A, t)
            r.mul, r.add = (0.8, 0.75, 1.0), (0, 0, 10)
        return
    if t < 44.0 or 48.9 <= t < 50.0:
        # throne room
        rolled = smooth(seg(t, 49.3, 49.6))
        if t < 40.0:
            setcam(r, t, 540, 1000, 1.0)
        elif t < 41.8:
            setcam(r, t, DW_X + 20, GY - 80 - 380, 2.2)
        elif t < 44.0:
            setcam(r, t, 400, 1000, 1.45)
        else:
            setcam(r, t, DW_X - 30, 880, 1.6 + 0.3 * ease_back(seg(t, 48.95, 49.1)))
        grade(r, (0.8, 0.75, 1.0), (0, 0, 10))
        hall_bg(r, t)
        throne(r, DW_X, GY)
        Dw = dark_wizard_pose(t, rolled)
        lipsync(Dw, "DWIZ", t, Dw["mouth"])
        if speaking("DWIZ", t) > 0:
            Dw["eyes"] = "closed"
            Dw["blush"] = 0.8
        if 48.95 < t < 49.3:
            Dw["eyes"] = "lid"
            Dw["lid"] = 0.6
            Dw["mouth"] = "open"
            Dw["mopen"] = 0.8
            Dw["tilt"] = -6
        draw_avatar(r, "DWIZ", Dw, t)
        inh, exh = snore_phase(t)
        if t < 44.0:
            bx = lerp(290, 500, seg(t, 39.0, 44.0))
            for name, dx in (("DOM", -150), ("KEV", 30)):
                A = default_pose(x=bx + dx, y=GY, s=1.0, dir=1, eyes="lid", mouth="wobble", sweat=0.5)
                breathe(A, t)
                if exh > 0.05:
                    A["lean"] = -14 * exh
                    A["eyes"] = "lid"
                    A["px"] = 1
                    A["mouth"] = "grin"
                else:
                    tiptoe_pose(A, t, 1.6)
                if 41.8 <= t < 44.0 and name == "DOM":
                    A["armR"] = 110      # thumb at the sleeping wizard
                    A["px"] = 1
                    A["mouth"] = "smirk"
                lipsync(A, name, t, A["mouth"])
                if name == "KEV":
                    pom_follow(A, t, extra=(-34 * exh + 6 * exh * math.sin(t * 30), -6 * exh))
                draw_avatar(r, name, A, t)
            wind_lines(r, t, exh, DW_X - 80, 900)
        return
    if t < 47.15:
        # pantry door creak + golden light + snack mountain
        open_u = ease_in(seg(t, 44.0, 44.6))
        gold = smooth(seg(t, 44.55, 44.8))
        if t < 44.6:
            setcam(r, t, 560, 980, 1.25)
        elif t < 45.5:
            u = ease_out(seg(t, 44.6, 45.5))
            setcam(r, t, 650, lerp(880, 950, u), lerp(1.9, 1.15, u))
        else:
            setcam(r, t, 470, 960, 1.55)
        grade(r, (0.8 + 0.25 * gold, 0.75 + 0.2 * gold, 1.0 - 0.15 * gold), (20 * gold, 10 * gold, 0))
        hall_bg(r, t, torches=True)
        pantry(r, t, open_u, gold)
        bx = 300
        for name, dx in (("DOM", -170), ("KEV", 0)):
            A = default_pose(x=bx + dx, y=GY, s=1.0, dir=1, eyes="lid", px=1)
            breathe(A, t)
            if t < 44.6:
                A["eyes"] = "lid"
                A["mouth"] = "grin"
                A["lean"] = -6
                A["sy"] = 0.97
                A["armL"], A["armR"] = -40, 40
            else:
                A["eyes"] = "happy" if t < 45.5 else "lid"
                A["mouth"] = "o" if t < 45.5 else "grin"
                A["mopen"] = 0.8
                A["lean"] = 6
                A["lift"] = 20 * bump(t, 44.6, 45.0)
                A["armL"], A["armR"] = -90, 90
            lipsync(A, name, t, A["mouth"])
            if name == "KEV":
                pom_follow(A, t)
            draw_avatar(r, name, A, t)
        if gold > 0:
            for j in range(10):     # sparkles in the golden light
                ph = (t * 0.8 + hash01("gs", j)) % 1.0
                x = 620 + 300 * hash01("gx", j)
                y = 1200 - 600 * ph
                r.poly(star_pts(x, y, 10, 0.35, 4, rot=ph * 200), (255, 250, 200, int(255 * math.sin(math.pi * ph) * gold)))
        return
    # 47.15 - 48.9: anticipation, CRINKLE, frozen stiff poses
    tf = min(t, 47.66)
    z = 1.5 if t < 47.6 else 1.95
    setcam(r, t, 420 if t < 47.6 else 400, 960 if t < 47.6 else 930, z)
    grade(r, (1.05, 0.95, 0.85), (20, 10, 0))
    hall_bg(r, tf, torches=True)
    pantry(r, tf, 1.0, 1.0)
    k = default_pose(x=330, y=GY, s=1.0, dir=1, eyes="lid", px=0.3)
    d = default_pose(x=150, y=GY, s=1.0, dir=1, eyes="lid", px=1)
    breathe(k, tf)
    breathe(d, tf, 3.0, 0.4)
    bag = lambda rr, h: draw_snack(rr, "chips", *h.ap(0, 0), 0.9 * h.scale(), 10 * math.sin(tf * 40) * (tf > 47.6))
    k["hold_r"] = bag
    if t < 47.6:
        u = seg(t, 47.15, 47.6)
        k["armR"] = 60 + 20 * u
        k["armL"] = -60 + 10 * u
        k["lean"] = 6 * u
        k["mouth"] = "grin"
        k["eyes"] = "lid"
        k["py"] = 0.6
        d["mouth"] = "o"
        d["mopen"] = 0.4
        d["px"] = 1
    else:
        # frozen in ridiculous stiff poses
        k.update(armL=-140, armR=50, legR=75, legL=-6, lean=8, eyes="shock", eye_scale=3.0, mouth="grin", lift=20, tilt=6, sweat=1)
        d.update(armL=-100, armR=100, legL=-60, legR=10, lean=-6, eyes="shock", eye_scale=2.8, mouth="grin", lift=40, tilt=-8, sweat=1)
    pom_follow(k, tf)
    if t >= 47.6:
        k["pom"] = (14 * math.sin(t * 60), -10)
    draw_avatar(r, "DOM", d, tf)
    draw_avatar(r, "KEV", k, tf)
    if t >= 47.6:
        for j in range(4):      # sound rings
            ph = (seg(t, 47.6, 48.9) * 3 + j / 4) % 1.0
            px, py = 420, 1080
            rr = 60 + 420 * ph
            r.line(circle_pts(px, py, rr, rr * 0.8, 28) + [circle_pts(px, py, rr, rr * 0.8, 28)[0]], (255, 255, 160, int(200 * (1 - ph))), 6)


def pantry(r, t, open_u, gold):
    dx0, dx1, dy0, dy1 = 600, 900, 820, GY
    r.prism(rect(dx0 - 30, dy0 - 30, dx1 + 30, dy1), (90, 70, 60), sc=1.0)
    if gold > 0:
        r.poly(rect(dx0, dy0, dx1, dy1), (255, 210, 90))
        # mountain of snacks inside
        kinds = SNACK_KINDS
        idx = 0
        for row in range(5):
            n = 6 - row
            for j in range(n):
                x = dx0 + 40 + (j + row * 0.5) * 48
                y = dy1 - 30 - row * 70
                draw_snack(r, kinds[(idx * 7 + row) % len(kinds)], x, y, 0.75, (hash01("sk", idx) - 0.5) * 40, t)
                idx += 1
        # light rays pouring out
        for j in range(7):
            a = (j - 3) * 0.22
            ln = 1200
            cx, cy = (dx0 + dx1) / 2, (dy0 + dy1) / 2
            p0 = (cx, cy)
            p1 = (cx - ln * math.cos(a) * 0.9, cy - ln * math.sin(a) * 0.6 + 200)
            p2 = (cx - ln * math.cos(a + 0.12) * 0.9, cy - ln * math.sin(a + 0.12) * 0.6 + 200)
            r.poly([p0, p1, p2], (255, 230, 140, int(60 * gold * (0.7 + 0.3 * wave(t, 1.0, j * 0.1)))))
        r.glow((dx0 + dx1) / 2, (dy0 + dy1) / 2, 380, (255, 220, 120), int(150 * gold))
    else:
        r.poly(rect(dx0, dy0, dx1, dy1), (30, 20, 30))
    # door (hinged on the right edge) swinging open
    wd = (dx1 - dx0) * (1 - 0.88 * open_u)
    door = [(dx1 - wd, dy0 - 20 * open_u), (dx1, dy0), (dx1, dy1), (dx1 - wd, dy1 + 20 * open_u)]
    r.prism(door, (140, 90, 55), sc=0.8)
    for yy in (0.2, 0.75):
        y = lerp(dy0, dy1, yy)
        r.poly([(dx1 - wd, y - 10), (dx1, y - 10), (dx1, y + 10), (dx1 - wd, y + 10)], (70, 70, 80))

# ----------------------------------------------------------------------------- SCENE 7b: relief (50.0 - 51.0)

def scene_relief(r, t):
    setcam(r, t, 420, 960, lerp(1.7, 1.45, ease_out(seg(t, 50.0, 51.0))))
    grade(r, (1.05, 0.95, 0.85), (20, 10, 0))
    hall_bg(r, t, torches=True)
    pantry(r, t, 1.0, 1.0)
    k = default_pose(x=330, y=GY, s=1.0, dir=1, eyes="closed", mouth="smile")
    d = default_pose(x=150, y=GY, s=1.0, dir=1, eyes="closed", mouth="smile")
    breathe(k, t)
    breathe(d, t, 3.0, 0.4)
    defl = bump(t, 50.1, 50.9)
    for A in (k, d):
        A["sy"] = 1 - 0.1 * defl
        A["sx"] = 1 + 0.05 * defl
        A["armR"] = 160 - 30 * defl     # wipe forehead
        A["armL"] = -20
        A["mouth"] = "o" if 50.1 < t < 50.7 else "grin"
        A["mopen"] = 0.4
        A["tilt"] = -6 * defl
        A["sweat"] = 1 - seg(t, 50.0, 50.8)
    k["hold_l"] = lambda rr, h: draw_snack(rr, "chips", *h.ap(0, 0), 0.9 * h.scale(), -20)
    pom_follow(k, t)
    draw_avatar(r, "DOM", d, t)
    draw_avatar(r, "KEV", k, t)

# ----------------------------------------------------------------------------- SCENE 8: GETAWAY (51.0 - 55.0)

def snack_stack(kinds, wob):
    def f(r, h):
        x, y = h.ap(0, 0)
        sc = h.scale()
        for j, kd in enumerate(kinds):
            draw_snack(r, kd, x + 10 * math.sin(wob + j), y - 30 * sc - j * 46 * sc, 0.75 * sc, 15 * math.sin(wob * 1.3 + j))
    return f


def scene_getaway(r, t):
    if t < 52.5 or t >= 53.8:
        # side tracking run, trees whipping past
        tt0 = 51.0 if t < 52.5 else 53.8
        camx = 540 + (t - tt0) * 2600
        setcam(r, t, camx, 1040, 1.3)
        m = 0.8
        grade(r, (1, 1, 1), (0, 0, 0))
        P = forest(r, t, m, eyes=0.4, cubes=0.6, seed=5)
        forest_front(r, t, P, lit_x=-9999, mush=(), plants=True)
        if t >= 53.8:
            # home in sight: a lit window in the distance
            hx = par_x(r, camx + 300, 0.4)
            r.prism(rect(hx - 120, 1000, hx + 120, 1250), (110, 100, 170), sc=1.0)
            r.prism([(hx - 150, 1000), (hx + 150, 1000), (hx, 880)], (170, 70, 90), sc=1.0)
            r.poly(rect(hx - 40, 1060, hx + 40, 1130), (255, 220, 120))
            r.glow(hx, 1095, 120, (255, 220, 120), 120)
        for name, dx in (("DOM", -170), ("KEV", 150)):
            A = default_pose(x=camx - 60 + dx, y=GY, s=1.0, dir=1, eyes="lid", mouth="grin")
            breathe(A, t)
            run_pose(A, t, 5)
            A["armL"], A["armR"] = 100, 120      # both arms carrying the pile
            A["hold_r"] = snack_stack(["pizza", "donut", "chips", "candy"] if name == "KEV" else ["cookie", "soda", "chips", "donut"], t * 9)
            A["lean"] = 10
            hits = (51.6, 52.45, 53.3, 54.3)
            for h in hits:
                if h - 0.35 < t < h + 0.25:
                    ph = seg(t, h - 0.35, h + 0.25)
                    sxx = A["x"] + 20
                    syy = A["y"] - 520 + 200 * abs(math.cos(ph * math.pi)) - 120 * (1 - abs(1 - 2 * ph))
                    draw_snack(r, SNACK_KINDS[int(h * 10) % 6], sxx + 40 * ph, syy, 0.8, ph * 500)
                    if abs(t - h) < 0.08:
                        A["eyes"] = "closed"
                        A["sy"] = 0.92
            if name == "KEV":
                pom_follow(A, t, 2600)
            draw_avatar(r, name, A, t)
        # whipping foreground trees
        for j in range(2):
            fx = ((j * 1050 - (t * 3800)) % 2100) - 500
            r.set_cam(Cam(540, 1000, 1.05, 0, *shake_at(t)))
            tree(r, fx + 540 - 540, 1600, 900, PAL_DARK["leaf"], PAL_DARK["leaf_l"], PAL_DARK["trunk"], 1.0, j)
        speed_lines_h(r, t, 160, seed=9)
    else:
        # running toward camera
        setcam(r, t, 540, 960, 1.0)
        grade(r, (1, 1, 1), (0, 0, 0))
        P = pal(0.8)
        sky_facets(r, P["sky_t"], P["sky_b"], seed=8)
        crystal_moon(r, 540, 520, 110, t, 0.8)
        r.poly([(0, 1180), (1080, 1180), (1080, 1920), (0, 1920)], P["ground"])
        r.poly([(470, 1180), (610, 1180), (980, 1920), (100, 1920)], (70, 60, 110), outc((70, 60, 110)), 2)
        for j in range(10):
            ph = (t * 1.6 + j / 10) % 1.0
            side = -1 if j % 2 else 1
            x = 540 + side * (120 + 900 * ph * ph)
            y = 1180 + 600 * ph * ph
            sz = 120 + 1100 * ph * ph
            tree(r, x, y, sz, P["leaf"], P["leaf_l"], P["trunk"], 1.0, j)
        u = seg(t, 52.5, 53.8)
        for name, dx in (("DOM", -120), ("KEV", 120)):
            A = default_pose(x=540 + dx * lerp(0.8, 1.4, u), y=lerp(1330, 1500, u), s=lerp(0.85, 1.25, u), dir=0, eyes="lid", mouth="grin")
            breathe(A, t)
            ph = 2 * math.pi * t * 5
            A["lift"] = 30 * abs(math.sin(ph))
            A["legL"] = 20 * math.sin(ph)
            A["legR"] = -20 * math.sin(ph)
            A["armL"], A["armR"] = -40, 40
            A["hold_r"] = snack_stack(["chips", "pizza", "donut"], t * 9)
            A["tilt"] = 6 * math.sin(ph)
            if name == "KEV":
                pom_follow(A, t, extra=(0, -30))
            draw_avatar(r, name, A, t)
        speed_lines_radial(r, t, 540, 1000, 170, inner=380)

# ----------------------------------------------------------------------------- SCENE 9: COUCH (55.0 - 60.0) -> back to frame 0

def scene_couch(r, t):
    # camera: medium -> push on Kev -> eases exactly into the frame-0 framing
    if t < 57.0:
        cam = (540, 1010, 1.25)
    elif t < 58.0:
        u = ease_io(seg(t, 57.0, 57.4))
        cam = (lerp(540, 470, u), lerp(1010, 960, u), lerp(1.25, 1.5, u))
    else:
        u = ease_io(seg(t, 58.0, 59.2))
        cam = (lerp(470, CAM0[0], u), lerp(960, CAM0[1], u), lerp(1.5, CAM0[2], u))
    shake = 1.0
    setcam(r, t, *cam, shake=shake)
    lamp = 1.0 - smooth(seg(t, 58.25, 59.3))
    grade(r, lerp3(NIGHT[0], LAMP[0], lamp), lerp3(NIGHT[1], LAMP[1], lamp))
    clift = -14 * bump(t, 55.0, 55.25) + hop(t, 55.25, 55.5, 18)
    csy = 1 - 0.12 * bump(t, 55.0, 55.22)
    living_room_bg(r, t, (0, 0), lamp, wrappers=False)
    # wrappers flutter to exactly their frame-0 spots
    for j, (wx, wy, ws, wrot, wc) in enumerate(WRAPPERS):
        t0 = 57.35 + j * 0.2
        u = seg(t, t0, t0 + 1.25)
        if u <= 0:
            continue
        sx0 = 420 + (j % 2) * 245 + 60 * math.sin(j)
        sy0 = 1060
        e = ease_io(u)
        x = lerp(sx0, wx, e) + 40 * math.sin(u * math.pi * 3 + j) * (1 - e)
        y = lerp(sy0, wy, e)
        rot = wrot + 140 * math.sin(u * math.pi * 2.5 + j) * (1 - e)
        draw_wrapper(r, x, y, ws, rot, wc)
    couch_back(r, clift, csy)
    S0k, S0d = sleepers(t)
    # eating poses
    eat_k = default_pose(x=420, y=SEAT_Y + 120, s=1.05, lean=0, tilt=0, eyes="lid", mouth="chew", dir=0)
    eat_d = default_pose(x=665, y=SEAT_Y + 120, s=1.05, lean=0, tilt=0, eyes="lid", mouth="chew", dir=0)
    for A, ph, nm in ((eat_k, 0.0, "KEV"), (eat_d, 0.5, "DOM")):
        breathe(A, t, 3.0, ph * 0.8)
        cyc = (t * 3.3 + ph) % 1.0
        A["armR"] = 150 - 60 * abs(math.sin(math.pi * cyc))     # hand to mouth
        A["armL"] = -30 - 20 * math.sin(t * 5 + ph)
        A["mopen"] = 0.4 + 0.5 * abs(math.sin(t * 13 + ph))
        A["hold_r"] = (lambda kd: (lambda rr, h: draw_snack(rr, kd, *h.ap(0, 0), 0.7 * h.scale(), 20)))("chips" if nm == "KEV" else "pizza")
        A["hold_l"] = (lambda kd: (lambda rr, h: draw_snack(rr, kd, *h.ap(0, 0), 0.7 * h.scale(), -15)))("donut" if nm == "KEV" else "cookie")
        A["blush"] = 0.4
    if t < 55.25:
        fall = 1 - ease_in(seg(t, 55.0 - 0.3, 55.0)) if t < 55.0 else 0
        for A in (eat_k, eat_d):
            A["lift"] = 0 if t >= 55.0 else 400 * fall
            A["sy"] = 1 - 0.18 * bump(t, 55.0, 55.25)
            A["sx"] = 1 + 0.1 * bump(t, 55.0, 55.25)
            A["armL"], A["armR"] = -150, 150
            A["eyes"] = "happy"
            A["mouth"] = "grin"
    # sleepy talk + eyelids closing
    for A, nm in ((eat_k, "KEV"), (eat_d, "DOM")):
        if t > 56.7:
            A["lid"] = lerp(0.5, 0.85, seg(t, 56.7, 58.0))
            A["droop"] = 0.6
            A["mouth"] = "smile"
            A["hold_r"] = None
            A["armR"] = lerp(A["armR"], 20, seg(t, 57.3, 57.8))
            A["hold_l"] = None
        lipsync(A, nm, t, A["mouth"])
    u = ease_io(seg(t, 57.9, 59.2))
    k = bro_pose_mix(eat_k, S0k, u)
    d = bro_pose_mix(eat_d, S0d, u)
    if 58.6 <= t < 59.2:
        for A in (k, d):
            A["eyes"] = "closed"
    if t >= 59.2:
        k, d = S0k, S0d
    k["pom"] = S0k["pom"] if t >= 59.2 else tuple(lerp(a, b, u) for a, b in zip((3.5 * wave(t, 1.5), 0.0), S0k["pom"]))
    draw_avatar(r, "KEV", k, t)
    draw_avatar(r, "DOM", d, t)
    couch_front(r, clift, csy)
    if 55.4 < t < 57.3:          # crumbs flying
        for j in range(10):
            ph = (t * 2.2 + hash01("cr", j)) % 1.0
            sx = (420 if j % 2 else 665) + 80 * (hash01("cx", j) - 0.5)
            x = sx + 120 * (hash01("cv", j) - 0.5) * ph
            y = 960 - 120 * ph + 500 * ph * ph
            r.poly(rect(x - 5, y - 5, x + 5, y + 5), (230, 180, 90))
    zzz(r, t, smooth(seg(t, 58.9, 59.3)))

# ----------------------------------------------------------------------------- captions

_font_cache = {}
_sprite_cache = {}


def font(size):
    if size not in _font_cache:
        _font_cache[size] = ImageFont.truetype(FONT_PATH, size)
    return _font_cache[size]


def word_sprite(text, size, fill, ext, stroke=None):
    key = (text, size, fill, ext)
    if key in _sprite_cache:
        return _sprite_cache[key]
    px = int(size * S)
    f = font(px)
    sw = stroke if stroke is not None else max(3, int(px * 0.09))
    depth = max(3, int(px * 0.07))
    bbox = f.getbbox(text, stroke_width=sw)
    w = bbox[2] - bbox[0] + depth + 8
    h = bbox[3] - bbox[1] + depth + 8
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ox, oy = -bbox[0] + 4, -bbox[1] + 4
    for k in range(depth, 0, -1):      # chunky extruded 3D game-text
        d.text((ox + k * 0.6, oy + k), text, font=f, fill=ext, stroke_width=sw, stroke_fill=ext)
    d.text((ox, oy), text, font=f, fill=fill, stroke_width=sw, stroke_fill=(20, 10, 30))
    _sprite_cache[key] = im
    return im


def paste_sprite(img, sp, cx, cy, scale=1.0, rot=0.0):
    if scale <= 0.02:
        return
    if abs(scale - 1) > 0.01:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if abs(rot) > 0.3:
        sp = sp.rotate(rot, resample=Image.BILINEAR, expand=True)
    x = int(cx * S - sp.width / 2)
    y = int(cy * S - sp.height / 2)
    img.paste(sp, (x, y), sp)


def parse_caption(text):
    words = []
    for tok in text.split():
        kind = "n"
        if len(tok) > 2 and tok[0] == "!" and tok[-1] == "!":
            kind, tok = "s", tok[1:-1]
        elif len(tok) > 2 and tok[0] == "*" and tok[-1] == "*":
            kind, tok = "k", tok[1:-1]
        words.append((tok, kind))
    return words


CAP_CENTER_X = 500          # left of the right-edge button column
CAP_MAX_W = 840
CAP_BOTTOM = 1500           # bottom 20 % (1536+) stays clear


class Captions:
    def __init__(self, lines):
        self.lines = []
        for i, L in enumerate(lines):
            words = parse_caption(L["caption"])
            wts = [len(w.strip(".,!?'\"")) + 1.6 for w, _ in words]
            tot = sum(wts)
            times, acc = [], 0.0
            for wgt in wts:
                times.append(L["start"] + L["dur"] * acc / tot - 0.04)
                acc += wgt
            nxt = lines[i + 1]["start"] if i + 1 < len(lines) else 999
            end = min(L["start"] + L["dur"] + 0.45, nxt - 0.02)
            self.lines.append(dict(L=L, words=words, times=times, end=end))

    def sizes(self, L, words):
        base = 68 if L["style"] not in ("whisper", "sleepy") else 58
        if len(words) <= 2:
            base *= 1.45
        out = []
        for w, kind in words:
            out.append(base * (1.0 if kind == "n" else 1.22 if kind == "k" else 1.38))
        return out

    def draw(self, img, t, frame):
        for C in self.lines:
            L = C["L"]
            if not (L["start"] - 0.06 <= t < C["end"]):
                continue
            col = SPEAKER_COLORS[L["speaker"]]
            ext = darkc(col, 0.55)
            words = C["words"]
            sizes = self.sizes(L, words)
            sprites = []
            for (w, kind), sz in zip(words, sizes):
                fill = col if kind == "n" else (255, 255, 255)
                sprites.append(word_sprite(w, int(sz), fill, ext if kind == "n" else darkc(col, 0.25)))
            # wrap into rows
            gap = 16 * S
            rows, cur, cw = [], [], 0
            for i, sp in enumerate(sprites):
                if cur and cw + gap + sp.width > CAP_MAX_W * S:
                    rows.append(cur)
                    cur, cw = [], 0
                cur.append(i)
                cw += (gap if len(cur) > 1 else 0) + sp.width
            if cur:
                rows.append(cur)
            row_h = [max(sprites[i].height for i in row) * 0.86 for row in rows]
            total_h = sum(row_h)
            y = CAP_BOTTOM * S - total_h
            exit_k = 1 - ease_in(seg(t, C["end"] - 0.08, C["end"]))
            shx, shy = shake_at(t)
            # speaker tag
            tag = L["speaker"] if L["speaker"] != "DWIZ" else "DARK WIZ"
            if L["speaker"] == "WIZ":
                tag = "WIZARD"
            if L["style"] == "whisper":
                tag += " (whispering)"
            if L["style"] == "sleepy":
                tag += " (sleepy)"
            tsp = word_sprite(tag, 44, (255, 255, 255), darkc(col, 0.3))
            tag_k = ease_back(seg(t, L["start"] - 0.06, L["start"] + 0.08))
            paste_sprite(img, tsp, 90 + tsp.width / S / 2 + shx * 0.3, y / S - 40 + shy * 0.3, tag_k * exit_k)
            for row, rh in zip(rows, row_h):
                rw = sum(sprites[i].width for i in row) + gap * (len(row) - 1)
                x = CAP_CENTER_X * S - rw / 2
                for i in row:
                    sp = sprites[i]
                    tw = C["times"][i]
                    if t >= tw:
                        k = 0.35 + 0.65 * ease_back(seg(t, tw, tw + 0.16), 2.6)
                        dx = dy = 0.0
                        rot = 0.0
                        if words[i][1] == "s":
                            dx = (hash01("sh", frame, i) - 0.5) * 10
                            dy = (hash01("sv", frame, i) - 0.5) * 10
                            rot = (hash01("sr", frame, i) - 0.5) * 6
                        cx = (x + sp.width / 2) / S + dx + shx * 0.3
                        cy = (y + rh / 2) / S + dy + shy * 0.3
                        paste_sprite(img, sp, cx, cy, k * exit_k, rot)
                    x += sp.width + gap
                y += rh


def draw_sfx_words(img, t, frame):
    for (t0, text, dur, x, y, size, col, rot) in SFX_WORDS:
        if not (t0 <= t < t0 + dur):
            continue
        sp = word_sprite(text, size, col, darkc(col, 0.55))
        fit = min(1.0, 840 * S / sp.width)
        slam = 1 + 1.4 * (1 - ease_out(seg(t, t0, t0 + 0.12)))
        out = 1 - ease_in(seg(t, t0 + dur - 0.12, t0 + dur))
        wob = rot + 3 * math.sin((t - t0) * 30) * (1 - seg(t, t0, t0 + 0.5))
        jx = (hash01("wx", frame, text) - 0.5) * 12
        jy = (hash01("wy", frame, text) - 0.5) * 12
        xx = clamp(x, 80 + sp.width * fit / S / 2, 940 - sp.width * fit / S / 2)
        paste_sprite(img, sp, xx + jx, y + jy, fit * slam * out, wob)

# ----------------------------------------------------------------------------- dispatcher

SCENES = [
    (0.0, 2.75, scene_hook),
    (2.75, 7.98, scene_fridge),
    (7.98, 16.0, scene_forest),
    (16.0, 25.95, scene_wizard),
    (25.95, 34.0, scene_dark),
    (34.0, 37.0, scene_castle),
    (37.0, 50.0, scene_sneak),
    (50.0, 51.0, scene_relief),
    (51.0, 55.0, scene_getaway),
    (55.0, 60.01, scene_couch),
]

CAPTIONS = Captions(LINES)


def render_frame(frame):
    t = frame / FPS
    img = Image.new("RGB", (W * S, H * S), (0, 0, 0))
    r = Renderer(img, Cam())
    for a, b, fn in SCENES:
        if a <= t < b:
            fn(r, t)
            break
    draw_sfx_words(img, t, frame)
    CAPTIONS.draw(img, t, frame)
    return img.reduce(S)
