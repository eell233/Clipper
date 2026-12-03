"""The guy: a layered paper-cutout rig (front view) with hips, torso,
head + jaw, upper/lower arms, hands, upper/lower legs, feet."""
import math

import numpy as np

from paper import C, shade, rot, ease_back, ease_out, ease_io, clamp, lerp

# palette
SKIN = C("#d9a07c")
SKIN_D = C("#c2876a")
LID = C("#c98d6c")
HAIR = C("#2f2230")
HAIR_H = C("#4a3446")
HOOD = C("#d6a04a")          # muted mustard hoodie
HOOD_D = C("#b07f35")
HOOD_DD = C("#8c6330")
PANTS = C("#858aa3")
PANTS_D = C("#6c708a")
SOCK_L = C("#e98fae")        # pink striped
SOCK_L2 = C("#fbe3ec")
SOCK_R = C("#6fbf9a")        # mint dotted
SOCK_R2 = C("#2f7d64")
SCLERA = C("#f0a39b")
VEIN = C("#d63e3a")
RIM = C("#c84a48")
IRIS = C("#4b2f25")
DARK = C("#24172a")
BAG = C("#a8708a", 120)
MOUTH = C("#5a2a33")

TORSO = 200.0
SHW = 70.0
UA, LA = 92.0, 84.0
THIGH, SHIN = 118.0, 108.0
NECK2HEAD = 76.0

DEFAULT = dict(x=0.0, y=0.0, rot=0.0, lean=0.0, head=0.0, face=0.0, lid=0.55, wide=0.0,
               lookx=0.0, looky=0.0, jaw=0.0, brow=0.0,
               uaL=12.0, laL=8.0, uaR=12.0, laR=8.0,
               ulL=6.0, llL=0.0, ulR=6.0, llR=0.0,
               hL="open", hR="open", bkL=0.0, bkR=0.0, s=1.0, gy=None, air=0.0, spin=0.0)

NUMERIC = [k for k, v in DEFAULT.items() if isinstance(v, float)]


def interp(a, b, u):
    out = dict(b)
    for k in NUMERIC:
        out[k] = a[k] + (b[k] - a[k]) * u
    if u < 0.5:
        for k in ("hL", "hR", "gy"):
            out[k] = a[k]
    return out


class Track:
    """Keyframed pose track. keys: (frame_land, partial_pose, move_frames, ease, arc)."""

    def __init__(self, base=None):
        self.base = dict(DEFAULT)
        if base:
            self.base.update(base)
        self.keys = []
        self.cur = dict(self.base)

    def key(self, f, dur=5, ease="snap", arc=0.0, gy=None, **pose):
        tgt = dict(self.cur)
        tgt.update(pose)
        if gy is not None:          # solve hip height so the lowest foot touches the floor
            q = dict(tgt)
            q["gy"] = gy
            pose["y"] = float(fk(q)["hip"][1])
            tgt["y"] = pose["y"]
        self.cur = tgt
        self.keys.append((f, pose, dur, ease, arc))
        return self

    def at(self, f):
        pose = dict(self.base)
        for (fl, part, dur, ease, arc) in self.keys:
            target = dict(pose)
            target.update(part)
            fs = fl - dur
            if f >= fl:
                pose = target
                continue
            if f <= fs:
                break
            u = (f - fs) / max(dur, 1e-6)
            if ease == "snap":
                e = ease_back(u, 1.3)
            elif ease == "out":
                e = ease_out(u)
            elif ease == "lin":
                e = u
            else:
                e = ease_io(u)
            pose = interp(pose, target, e)
            if arc:
                pose["y"] -= arc * math.sin(math.pi * clamp(u))
            break
        return pose


def V(a):
    return math.radians(a)


def fk(p):
    s = p["s"]
    a = V(p["rot"])
    ta = a + V(p["lean"])
    hip = np.array([p["x"], p["y"]], float)
    up = rot((0, -1), ta)
    rt = rot((1, 0), ta)
    brt = rot((1, 0), a)
    J = {"hip": hip, "ta": ta, "a": a, "up": up, "rt": rt, "s": s}
    # legs first (for ground solve)
    for side, sg in (("L", 1), ("R", -1)):
        hj = hip + brt * (-38 * s if side == "L" else 38 * s)
        d1 = rot((0, 1), a + sg * V(p["ul" + side]))
        knee = hj + d1 * THIGH * s
        d2 = rot((0, 1), a + sg * V(p["ul" + side] + p["ll" + side]))
        ank = knee + d2 * SHIN * s
        J["hj" + side], J["knee" + side], J["ank" + side], J["d2" + side] = hj, knee, ank, d2
    if p.get("gy") is not None:
        low = max(J["ankL"][1], J["ankR"][1]) + 14 * s
        dy = p["gy"] - low - p["air"]
        for k in ("hip", "hjL", "kneeL", "ankL", "hjR", "kneeR", "ankR"):
            J[k] = J[k] + [0, dy]
        hip = J["hip"]
    neck = hip + up * TORSO * s
    J["neck"] = neck
    J["head"] = neck + rot((0, -1), ta + V(p["head"])) * NECK2HEAD * s
    J["ha"] = ta + V(p["head"])
    for side, sg in (("L", 1), ("R", -1)):
        sh = neck + rt * (-SHW * s if side == "L" else SHW * s) - up * 24 * s
        d1 = rot((0, 1), ta + sg * V(p["ua" + side]))
        el = sh + d1 * UA * s
        d2 = rot((0, 1), ta + sg * V(p["ua" + side] + p["la" + side]))
        wr = el + d2 * LA * s
        J["sh" + side], J["el" + side], J["wr" + side], J["fd" + side] = sh, el, wr, d2
        J["hand" + side] = wr + d2 * 15 * s
    hc, ha = J["head"], J["ha"]
    J["mouth"] = hc + rot((p["face"] * 12, 40), ha) * s
    J["eyes"] = hc + rot((p["face"] * 14, -4), ha) * s
    return J


def hp(J, x, y):
    """head-local -> world"""
    return J["head"] + rot((x, y), J["ha"]) * J["s"]


def hpa(J, pts):
    return J["head"] + rot(np.asarray(pts, float), J["ha"]) * J["s"]


def tp(J, x, y):
    """torso-local (origin hip, +x screen right, -y up) -> world"""
    s = J["s"]
    return J["hip"] + J["rt"] * x * s + J["up"] * y * s


def tpa(J, pts):
    return np.array([tp(J, x, y) for x, y in pts])


# ------------------------------------------------------------------ drawing
def draw_leg(cv, n, J, p, side):
    s = J["s"]
    hj, kn, an = J["hj" + side], J["knee" + side], J["ank" + side]
    cv.capsule(n + "thigh" + side, hj, kn, 33 * s, 29 * s, PANTS)
    cv.capsule(n + "shin" + side, kn, an, 29 * s, 24 * s, PANTS)
    cv.ellipse(n + "kneeS" + side, kn[0], kn[1], 6 * s, 9 * s, PANTS_D, rim=False)
    d2 = J["d2" + side]
    cv.capsule(n + "cuff" + side, an - d2 * 10 * s, an + d2 * 2 * s, 23 * s, 22 * s, PANTS_D)
    sg = -1 if side == "L" else 1
    sock, sock2 = (SOCK_L, SOCK_L2) if side == "L" else (SOCK_R, SOCK_R2)
    fc = an + d2 * 16 * s + np.array([sg * 16 * s, 6 * s])
    cv.capsule(n + "sock" + side, an, fc, 19 * s, 17 * s, sock)
    cv.ellipse(n + "foot" + side, fc[0] + sg * 10 * s, fc[1] + 4 * s, 32 * s, 16 * s, sock,
               ang=math.atan2(d2[1], d2[0]) - math.pi / 2 + sg * 0.25)
    if side == "L":
        for k in range(2):
            q = an + d2 * (4 + 9 * k) * s
            cv.line(n + "str%d" % k, [q - [16 * s, 0], q + [16 * s, 0]], 4.2 * s, sock2)
    else:
        for k, (dx, dy) in enumerate(((-7, 4), (6, 10), (sg * 22, 14))):
            q = fc + [dx * s, dy * s]
            cv.ellipse(n + "dot%d" % k, q[0], q[1], 3.6 * s, 3.6 * s, sock2, rim=False)


def draw_hand(cv, n, J, p, side):
    s = J["s"]
    hc, d = J["hand" + side], J["fd" + side]
    shape = p["h" + side]
    sg = 1 if side == "L" else -1
    perp = np.array([-d[1], d[0]]) * sg
    if shape == "point":
        tip = hc + d * 30 * s
        cv.capsule(n + "fing" + side, hc, tip, 7 * s, 6 * s, SKIN)
        cv.ellipse(n + "hand" + side, hc[0], hc[1], 17 * s, 17 * s, SKIN)
    elif shape == "flat":
        cv.capsule(n + "hand" + side, hc - d * 4 * s, hc + d * 18 * s, 17 * s, 13 * s, SKIN)
    else:
        cv.ellipse(n + "hand" + side, hc[0], hc[1], 19 * s, 19 * s, SKIN)
        if shape == "open":
            for k in (-1, 0, 1):
                q = hc + d * 15 * s + perp * k * 9 * s
                cv.ellipse(n + "f%d%s" % (k, side), q[0], q[1], 6.5 * s, 7.5 * s, SKIN, rim=False)
        else:
            q = hc + d * 6 * s
            cv.line(n + "knk" + side, [q - perp * 10 * s, q + perp * 10 * s], 2.2 * s, SKIN_D)
    th = hc - perp * 15 * s + d * 2 * s
    cv.ellipse(n + "thumb" + side, th[0], th[1], 7 * s, 9 * s, SKIN)


def draw_arm(cv, n, J, p, side):
    s = J["s"]
    sh, el, wr = J["sh" + side], J["el" + side], J["wr" + side]
    cv.capsule(n + "ua" + side, sh, el, 27 * s, 24 * s, HOOD)
    cv.capsule(n + "la" + side, el, wr, 24 * s, 21 * s, HOOD)
    cv.ellipse(n + "elb" + side, el[0], el[1], 9 * s, 6 * s, HOOD_D, rim=False)
    d = J["fd" + side]
    cv.capsule(n + "cuf" + side, wr - d * 8 * s, wr + d * 2 * s, 21 * s, 20 * s, HOOD_D)
    draw_hand(cv, n, J, p, side)


def draw_torso(cv, n, J, p):
    s = J["s"]
    body = [(-74, 202), (-90, 176), (-96, 90), (-94, 6), (-88, -24), (88, -24), (94, 6), (96, 90),
            (90, 176), (74, 202), (30, 214), (-30, 214)]
    cv.poly(n + "torso", tpa(J, body), HOOD)
    cv.poly(n + "hem", tpa(J, [(-90, 2), (90, 2), (88, -26), (-88, -26)]), HOOD_D)
    cv.poly(n + "pocket", tpa(J, [(-52, 82), (52, 82), (64, 16), (-64, 16)]), HOOD_D)
    cv.line(n + "pk1", tpa(J, [(-52, 80), (-64, 18)]), 2.5 * s, HOOD_DD)
    cv.line(n + "pk2", tpa(J, [(52, 80), (64, 18)]), 2.5 * s, HOOD_DD)
    # neck + hood
    cv.capsule(n + "neck", J["neck"] + J["up"] * 6 * s, J["neck"] + J["up"] * 40 * s, 22 * s, 22 * s, SKIN_D)
    cv.poly(n + "hood", tpa(J, [(-70, 200), (-56, 236), (0, 250), (56, 236), (70, 200), (40, 186), (0, 194), (-40, 186)]), HOOD_D)
    for sg in (-1, 1):
        cv.line(n + "str%d" % sg, tpa(J, [(sg * 16, 196), (sg * 20, 160), (sg * 17, 136)]), 3.2 * s, C("#f2e6cf"))
        q = tp(J, sg * 17, 132)
        cv.ellipse(n + "aglet%d" % sg, q[0], q[1], 4 * s, 6 * s, C("#e8d6b0"), rim=False)


def draw_eye(cv, n, J, p, ex):
    s = J["s"]
    f = p["face"] * 14
    cx, cy = ex + f, -4
    wide = p["wide"]
    rx, ry = 18 + 2 * wide, 13 + 5 * wide
    # under-eye bags (crescent)
    bag = [(cx + math.cos(t) * 17, cy + 9 + math.sin(t) * 10) for t in np.linspace(0.25, math.pi - 0.25, 7)]
    bag += [(cx + math.cos(t) * 15, cy + 9 + math.sin(t) * 5) for t in np.linspace(math.pi - 0.3, 0.3, 7)]
    cv.poly(n + "bag", hpa(J, bag), BAG, rim=False, seg=0, cut=0.2, jit=0.5)
    sc = hp(J, cx, cy)
    cv.ellipse(n + "scl", sc[0], sc[1], rx * s, ry * s, SCLERA, ang=J["ha"], rim=False, cut=0.4, jit=0.8)
    # veins
    for k, (a, b) in enumerate((((-15, 1), (-8, -1)), ((-14, 4), (-7, 5)), ((15, 0), (8, 2)), ((14, 5), (8, 4)))):
        cv.line(n + "v%d" % k, hpa(J, [(cx + a[0], cy + a[1]), (cx + b[0], cy + b[1])]), 1.4 * s, VEIN, jit=0.4)
    ic = hp(J, cx + p["lookx"] * 6, cy + 1 + p["looky"] * 3)
    ir = (7.5 - 1.5 * wide) * s
    cv.ellipse(n + "iris", ic[0], ic[1], ir, ir, IRIS, rim=False, cut=0.2, jit=0.5)
    cv.ellipse(n + "pup", ic[0], ic[1], ir * 0.48, ir * 0.48, DARK, rim=False, cut=0.1, jit=0.3)
    hl = hp(J, cx + p["lookx"] * 6 + 2.5, cy - 1.5 + p["looky"] * 3)
    cv.ellipse(n + "hl", hl[0], hl[1], 1.8 * s, 1.8 * s, C("#fff6ee"), rim=False, cut=0, jit=0.3)
    # upper lid: covers from top down to lid line
    lid = clamp(p["lid"])
    ly = cy - ry + lid * 2 * ry
    pts = []
    for t in np.linspace(math.pi, 2 * math.pi, 13):     # upper arc of a slightly larger ellipse
        pts.append((cx + math.cos(t) * (rx + 3), min(cy + math.sin(t) * (ry + 4), ly)))
    for k in range(9):
        t = k / 8
        xx = cx + rx + 3 - t * (2 * rx + 6)
        pts.append((xx, ly + math.sin(t * math.pi) * (2.5 - 1.5 * lid)))
    cv.poly(n + "lid", hpa(J, pts), LID, rim=False, seg=0, cut=0.2, jit=0.5)
    lash = [hp(J, cx + rx + 2 - t * (2 * rx + 4), ly + math.sin(t * math.pi) * (2.5 - 1.5 * lid)) for t in np.linspace(0, 1, 7)]
    cv.line(n + "lash", lash, 2.6 * s, DARK, jit=0.5)
    low = [hp(J, cx - rx + 2 + t * (2 * rx - 4), cy + ry * 0.92 + math.sin(t * math.pi) * 2.2) for t in np.linspace(0, 1, 7)]
    cv.line(n + "rim", low, 3.2 * s, RIM, jit=0.5)


def draw_head(cv, n, J, p):
    s = J["s"]
    hc = J["head"]
    ha = J["ha"]
    f = p["face"]
    for sg in (-1, 1):
        q = hp(J, sg * 63 + f * 6, 4)
        cv.ellipse(n + "ear%d" % sg, q[0], q[1], 12 * s, 17 * s, SKIN_D, ang=ha)
    # jaw piece (drops when mouth opens)
    jw = p["jaw"]
    jc = hp(J, f * 8, 34 + jw * 16)
    cv.ellipse(n + "jaw", jc[0], jc[1], 44 * s, 34 * s, SKIN, ang=ha, rim=jw > 0.1)
    cv.ellipse(n + "face", hc[0], hc[1], 64 * s, 72 * s, SKIN, ang=ha)
    # hair back mass + messy spikes
    spikes = []
    r = np.random.default_rng(7)
    for k in range(15):
        t = math.pi + k / 14 * math.pi
        rad = 74 + (22 if k % 2 else 4) + r.uniform(-5, 6)
        spikes.append((math.cos(t) * rad * 0.98 + f * 4, -10 + math.sin(t) * rad * 0.9))
    spikes += [(70, -4), (58, -30), (30, -40), (6, -34), (-18, -42), (-44, -36), (-66, -26), (-72, -4)]
    cv.poly(n + "hair", hpa(J, spikes), HAIR, seg=0, cut=0.8)
    for k, pts in enumerate(([(-40, -52), (-22, -50), (-34, -22)], [(-12, -54), (10, -52), (-2, -26)], [(16, -50), (40, -48), (32, -28)])):
        cv.poly(n + "bang%d" % k, hpa(J, [(x + f * 10, y) for x, y in pts]), HAIR, seg=0, cut=0.6, rim=False)
    for ex in (-25, 25):
        draw_eye(cv, n + "e%d" % ex, J, p, ex)
        by = -27 - p["brow"] * 6
        cv.line(n + "brow%d" % ex, hpa(J, [(ex - 13 + f * 14, by + (1 if ex < 0 else 0)), (ex + 13 + f * 14, by + (0 if ex < 0 else 1))]), 5.5 * s, HAIR)
    # nose
    cv.poly(n + "nose", hpa(J, [(f * 18 - 6, 14), (f * 18 + 6, 14), (f * 20 + 1, 21)]), SKIN_D, rim=False, seg=0)
    # mouth
    mx = f * 14
    if jw > 0.06:
        mc = hp(J, mx, 40 + jw * 6)
        cv.ellipse(n + "mo", mc[0], mc[1], 15 * s, (3 + jw * 14) * s, MOUTH, ang=ha, rim=False)
        t1 = hp(J, mx, 40 + jw * 6 - (3 + jw * 14) * 0.6)
        cv.ellipse(n + "teeth", t1[0], t1[1], 11 * s, 3 * s, C("#fbf3e6"), ang=ha, rim=False)
    else:
        cv.line(n + "mouth", hpa(J, [(mx - 13, 40), (mx, 40.5), (mx + 12, 41.5)]), 3.4 * s, MOUTH)


def draw_char(cv, p, n="g"):
    J = fk(p)
    sp = p.get("spin", 0.0)
    if abs(math.cos(math.radians(sp)) - 1) > 1e-4:
        hx = float(J["hip"][0])
        k = math.cos(math.radians(sp))
        k = math.copysign(max(abs(k), 0.04), k)
        cv.pre = lambda pts: np.stack([hx + (pts[:, 0] - hx) * k, pts[:, 1]], 1)
    for side in ("L", "R"):
        draw_leg(cv, n, J, p, side)
    for side in ("L", "R"):
        if p["bk" + side] > 0.5:
            draw_arm(cv, n, J, p, side)
    draw_torso(cv, n, J, p)
    draw_head(cv, n, J, p)
    for side in ("L", "R"):
        if p["bk" + side] <= 0.5:
            draw_arm(cv, n, J, p, side)
    cv.pre = None
    return J


def smears(cv, track, f, n="g", thresh=26.0, color=None):
    """paper speed-streaks behind fast-moving hands/feet/head."""
    p1 = track.at(f)
    p0 = track.at(f - 2.0)
    J1, J0 = fk(p1), fk(p0)
    z = cv.cam.z
    col = color or C("#f3e3c4", 150)
    for k, rr in (("handL", 20), ("handR", 20), ("ankL", 22), ("ankR", 22), ("head", 50), ("elL", 22), ("elR", 22)):
        a, b = J0[k], J1[k]
        d = b - a
        L = math.hypot(*d)
        if L * z < thresh or L > 450 * p1["s"]:      # ignore cuts / teleports
            continue
        nrm = np.array([-d[1], d[0]]) / (L + 1e-6)
        r = rr * p1["s"] * (0.9 if k != "head" else 0.8)
        tail = a - d * 0.25
        pts = [b + nrm * r, b - nrm * r, tail - nrm * r * 0.15, tail + nrm * r * 0.15]
        cv.poly(n + "sm" + k, pts, col, rim=False, seg=0, cut=0.5, jit=1.6)
        for j in (-1, 1):
            q0 = a + nrm * r * 1.25 * j - d * 0.1
            q1 = b + nrm * r * 1.25 * j - d * 0.45
            cv.line(n + "sl%s%d" % (k, j), [q0, q1], 2.2, C("#fff4dc", 140), jit=1.0)
    return J1
