"""2D articulated fighter rig: poses, moves (keyframed pose sequences), FK and cairo drawing.

Angle convention (degrees, absolute): direction vector = (sin a, cos a) in screen space
(y down) for a fighter facing right.  0 = straight down, 90 = forward, 180 = up, -90 = back.
"""
import math
import cairo

L = dict(torso=1.0, neck=0.16, head=0.25, uarm=0.52, farm=0.48, thigh=0.66, shin=0.64, foot=0.24)

STANCE = dict(tor=172, hd=0, fsa=45, fea=172, bsa=28, bea=178,
              fha=18, fka=0, ffa=90, bha=-20, bka=-14, bfa=84,
              rot=0, dx=0, dy=0, pf=1.0, pb=1.0, lift=0.0)
ANGLES = {"tor", "hd", "fsa", "fea", "bsa", "bea", "fha", "fka", "ffa", "bha", "bka", "bfa", "rot"}


def ease(x, kind="io"):
    x = min(1.0, max(0.0, x))
    if kind == "lin": return x
    if kind == "in": return x * x * x
    if kind == "out": return 1 - (1 - x) ** 3
    if kind == "snap": return 1 - (1 - x) ** 4
    return x * x * (3 - 2 * x) if kind == "io" else x


def lerp_pose(a, b, u):
    return {k: a[k] + (b[k] - a[k]) * u for k in a}


class Move:
    """Keyframed pose sequence on phase p in [0,1]. Each key: (p, partial_pose, ease).
    Partial poses accumulate (each key overrides the previous key's values)."""

    def __init__(self, name, keys, impact=None, start=None, end=None):
        self.name = name
        full, cur = [], dict(start or STANCE)
        for p, part, e in keys:
            cur = dict(cur); cur.update(part); full.append((p, cur, e))
        if full[0][0] > 0:
            full.insert(0, (0.0, dict(start or STANCE), "io"))
        self.keys = full
        self.impact = impact   # list of impact phases

    def pose(self, p):
        ks = self.keys
        if p <= ks[0][0]: return dict(ks[0][1])
        for (p0, a, _), (p1, b, e) in zip(ks, ks[1:]):
            if p <= p1:
                return lerp_pose(a, b, ease((p - p0) / max(1e-6, p1 - p0), e))
        return dict(ks[-1][1])


# ----------------------------------------------------------------------------- moves
def mt_kick(height=0.0, through=True):
    """Muay Thai rear roundhouse: rise on ball of foot, hips over, arm swings down,
    shin contact, continues through.  height: -1 low kick .. 0 body .. +1 high."""
    hi = height
    imp = dict(bha=88 + 28 * hi, bka=96 + 30 * hi, bfa=110 + 30 * hi, tor=208 + 10 * hi,
               ffa=38, fka=-4, fha=4, bsa=-70, bea=-55, fsa=75, fea=150, pf=1, pb=0, hd=-18)
    keys = [
        (0.12, dict(tor=178, bha=-8, bka=-30, bfa=60, fsa=50, fea=165, pb=0.0), "io"),
        (0.30, dict(tor=192, bha=55, bka=-5, bfa=40, ffa=55, fha=10, fka=-2, bsa=-35, bea=-30,
                    fsa=62, fea=160, hd=-8), "io"),
        (0.45, imp, "out"),
    ]
    if through:
        keys += [(0.62, dict(bha=50 + 10 * hi, bka=70, bfa=100, tor=196, bsa=-50, bea=-40), "lin"),
                 (0.80, dict(bha=5, bka=-25, bfa=70, tor=180, ffa=70, fha=12, bsa=10, bea=150,
                             fsa=48, fea=170, hd=0), "io"),
                 (1.00, dict(STANCE), "io")]
    else:
        keys += [(0.75, dict(bha=30, bka=-20, bfa=70, tor=185, bsa=20, bea=170), "io"),
                 (1.00, dict(STANCE), "io")]
    return Move("mt_kick", keys, impact=[0.45])


def k1_kick(height=0.0):
    """K-1 style roundhouse: little windup, snap, straight back to guard (arms stay high)."""
    hi = height
    imp = dict(bha=86 + 26 * hi, bka=92 + 30 * hi, bfa=105 + 30 * hi, tor=196 + 8 * hi,
               ffa=55, fha=8, fka=-2, bsa=20, bea=150, fsa=55, fea=165, pf=1, pb=0, hd=-8)
    keys = [
        (0.18, dict(tor=184, bha=50, bka=-25, bfa=50, ffa=65, pb=0.0, bsa=30, bea=165), "io"),
        (0.40, imp, "snap"),
        (0.62, dict(bha=45, bka=-30, bfa=60, tor=186, ffa=70), "io"),
        (1.00, dict(STANCE), "io"),
    ]
    return Move("k1_kick", keys, impact=[0.40])


def k1_combo(height=0.0):
    """Jab - cross - rear roundhouse - back to guard."""
    hi = height
    keys = [
        (0.08, dict(fsa=92, fea=91, tor=166, dx=0.05), "snap"),          # jab out
        (0.16, dict(fsa=45, fea=172, tor=172, dx=0.0), "io"),             # jab back
        (0.24, dict(bsa=94, bea=92, tor=160, fsa=40, fea=175, bha=-28, bka=-8, bfa=70, dx=0.08), "snap"),
        (0.34, dict(bsa=28, bea=178, tor=176, dx=0.02, bha=-15, bka=-25, bfa=60, pb=0.2), "io"),
        (0.44, dict(tor=186, bha=50, bka=-25, bfa=50, ffa=62, fha=8, pb=0.0, dx=0.02), "io"),
        (0.56, dict(bha=86 + 26 * hi, bka=92 + 30 * hi, bfa=105 + 30 * hi, tor=196 + 8 * hi,
                    ffa=55, fha=8, fka=-2, bsa=24, bea=150, fsa=52, fea=168, pf=1, pb=0, hd=-8), "snap"),
        (0.72, dict(bha=40, bka=-30, bfa=60, tor=184, ffa=70), "io"),
        (1.00, dict(STANCE), "io"),
    ]
    return Move("k1_combo", keys, impact=[0.08, 0.24, 0.56])


def punches():
    keys = [
        (0.18, dict(fsa=92, fea=91, tor=166, dx=0.05), "snap"),
        (0.36, dict(fsa=45, fea=172, tor=172, dx=0.0), "io"),
        (0.56, dict(bsa=94, bea=92, tor=160, bha=-28, bka=-8, bfa=70, dx=0.08), "snap"),
        (0.80, dict(STANCE), "io"),
        (1.00, dict(STANCE), "io"),
    ]
    return Move("punches", keys, impact=[0.18, 0.56])


def clinch_knee():
    clinch = dict(fsa=118, fea=95, bsa=112, bea=98, tor=168, dx=0.25, hd=10)
    keys = [
        (0.15, clinch, "io"),
        (0.35, dict(bha=95, bka=-35, bfa=40, tor=190, pb=0, fha=6, ffa=60, dx=0.3), "snap"),  # knee 1
        (0.50, dict(bha=-15, bka=-20, bfa=75, tor=170, pb=0.3, fha=18, ffa=90), "io"),
        (0.65, dict(bha=98, bka=-35, bfa=40, tor=190, pb=0, fha=6, ffa=60), "snap"),          # knee 2
        (0.80, dict(bha=-18, bka=-15, bfa=80, tor=170, pb=1, fha=18, ffa=90), "io"),
        (1.00, dict(STANCE), "io"),
    ]
    return Move("clinch_knee", keys, impact=[0.35, 0.65])


def clinch_hold():
    clinch = dict(fsa=118, fea=95, bsa=112, bea=98, tor=168, dx=0.25, hd=10)
    return Move("clinch_hold", [(0.2, clinch, "io"), (0.8, clinch, "io"), (1.0, dict(STANCE), "io")])


def elbow():
    keys = [
        (0.25, dict(bsa=60, bea=-60, tor=178, dx=0.1), "io"),
        (0.45, dict(bsa=108, bea=-100, tor=162, dx=0.25, bha=-30, bka=-6, bfa=72), "snap"),
        (0.70, dict(bsa=60, bea=150, tor=168, dx=0.1), "io"),
        (1.00, dict(STANCE), "io"),
    ]
    return Move("elbow", keys, impact=[0.45])


# ---- opponent reactions / defences (opponent uses the same rig) ----
def hit_react(strength=1.0):
    s = strength
    return Move("hit", [(0.25, dict(tor=172 + 18 * s, hd=-14 * s, dx=-0.12 * s, fsa=30, fea=150), "out"),
                        (1.0, dict(STANCE), "io")])


def cover_up():
    cov = dict(fsa=62, fea=176, bsa=55, bea=179, hd=12, tor=166)
    return Move("cover", [(0.15, cov, "out"), (0.85, cov, "io"), (1.0, dict(STANCE), "io")])


def arm_block():
    blk = dict(bsa=12, bea=150, fsa=40, fea=176, tor=168)
    return Move("block", [(0.2, blk, "out"), (0.8, blk, "io"), (1.0, dict(STANCE), "io")])


def shin_check():
    chk = dict(fha=72, fka=6, ffa=70, pf=0, pb=1, tor=176, fsa=50, fea=175, bsa=30, bea=178)
    return Move("check", [(0.3, chk, "snap"), (0.75, chk, "io"), (1.0, dict(STANCE), "io")], impact=[0.3])


def catch_sweep():
    """Opponent catches the kick (arms wrap) then sweeps with the front... rear leg."""
    catch = dict(fsa=55, fea=110, bsa=40, bea=120, tor=176, hd=8)
    sweep = dict(bha=62, bka=58, bfa=95, pb=0, pf=1, tor=160, dx=0.1)
    return Move("catch_sweep", [(0.15, catch, "snap"), (0.55, catch, "io"),
                                (0.70, sweep, "snap"), (0.82, dict(bha=-20, bka=-14, bfa=84, pb=1, tor=176), "io"),
                                (1.0, dict(STANCE), "io")], impact=[0.15, 0.7])


def counter_cross():
    return Move("counter", [(0.3, dict(bsa=94, bea=92, tor=160, dx=0.06), "snap"),
                            (1.0, dict(STANCE), "io")], impact=[0.3])


def caught_fall():
    """Kicker: leg caught at body height, then swept and falls on the back."""
    caught = dict(bha=88, bka=96, bfa=110, tor=200, ffa=60, fha=6, fka=-2, bsa=-40, bea=-20,
                  fsa=80, fea=140, pf=1, pb=0, hd=-10)
    flail = dict(caught, tor=212, fsa=150, fea=120, bsa=-110, bea=-80, hd=-20, pf=0, pb=0, dx=0.35)
    down = dict(caught, dx=0.9, rot=-78, tor=195, fha=30, fka=40, bha=100, bka=60, fsa=170, fea=200,
                bsa=-130, bea=-120, pf=0, pb=0, hd=-5)
    k1 = mt_kick(0.0, through=False)
    keys = [(0.18, k1.pose(0.30), "io"), (0.30, caught, "out"), (0.62, caught, "io"),
            (0.70, flail, "in"), (0.82, down, "in"), (1.0, down, "io")]
    return Move("caught_fall", keys, impact=[0.30, 0.82])


def kick_checked():
    """Blue kick that slams into a checking shin and bounces back."""
    imp = dict(bha=70, bka=60, bfa=90, tor=192, ffa=58, fha=8, fka=-2, bsa=24, bea=150,
               fsa=52, fea=168, pf=1, pb=0, hd=-6)
    keys = [(0.18, dict(tor=184, bha=45, bka=-25, bfa=50, ffa=65, pb=0.0), "io"),
            (0.40, imp, "snap"),
            (0.55, dict(bha=20, bka=-40, bfa=60, tor=176, dx=-0.10, hd=10), "out"),
            (1.0, dict(STANCE), "io")]
    return Move("kick_checked", keys, impact=[0.40])


def get_up():
    down = caught_fall().pose(1.0)
    return Move("get_up", [(1.0, dict(STANCE), "io")], start=down)


# ----------------------------------------------------------------------------- FK
def d(a):
    r = math.radians(a)
    return math.sin(r), math.cos(r)


def fk(pose, x, ground, U, face=1):
    """Return dict of joint positions in screen pixels.  Root placed so that the lowest
    point rests on `ground` (plus pose['lift']), and pinned feet stay planted."""
    def chain(o, segs):
        pts, p = [o], o
        for ang, ln in segs:
            v = d(ang); p = (p[0] + v[0] * ln, p[1] + v[1] * ln); pts.append(p)
        return pts

    def build(P):
        H = (0.0, 0.0)
        t = P["tor"]
        N = chain(H, [(t, L["torso"])])[1]
        S = chain(H, [(t, L["torso"] * 0.92)])[1]
        HD = chain(N, [(t + P["hd"], L["neck"] + L["head"])])[1]
        fa = chain(S, [(P["fsa"], L["uarm"]), (P["fea"], L["farm"])])
        ba = chain(S, [(P["bsa"], L["uarm"]), (P["bea"], L["farm"])])
        fl = chain(H, [(P["fha"], L["thigh"]), (P["fka"], L["shin"]), (P["ffa"], L["foot"])])
        bl = chain(H, [(P["bha"], L["thigh"]), (P["bka"], L["shin"]), (P["bfa"], L["foot"])])
        J = dict(hip=H, neck=N, sho=S, head=HD, chest=chain(H, [(t, 0.62)])[1],
                 felb=fa[1], fhand=fa[2], belb=ba[1], bhand=ba[2],
                 fknee=fl[1], fank=fl[2], ftoe=fl[3], bknee=bl[1], bank=bl[2], btoe=bl[3])
        if P["rot"]:
            c, s = math.cos(math.radians(P["rot"])), math.sin(math.radians(P["rot"]))
            J = {k: (v[0] * c - v[1] * s, v[0] * s + v[1] * c) for k, v in J.items()}
        return J

    J = build(pose)
    ref = _ref_cache.get("j") or _ref_cache.setdefault("j", build(STANCE))
    # vertical: lowest point on the ground
    low = max(p[1] + (L["head"] if k == "head" else 0.0) for k, p in J.items())
    oy = -low - pose["lift"] + pose["dy"]
    # horizontal: pin feet (weighted)
    wsum = pose["pf"] + pose["pb"]
    ox = pose["dx"]
    if wsum > 1e-3:
        ox += (pose["pf"] * (ref["fank"][0] - J["fank"][0]) + pose["pb"] * (ref["bank"][0] - J["bank"][0])) / wsum
    out = {k: (x + face * (v[0] + ox) * U, ground + (v[1] + oy) * U) for k, v in J.items()}
    out["_face"] = face
    return out


_ref_cache = {}

# ----------------------------------------------------------------------------- drawing
PAL = {
    # glazed porcelain: cobalt glaze, copper-red glaze, white porcelain
    "blue": dict(core=(0.13, 0.38, 0.86), light=(0.70, 0.84, 1.0), dark=(0.04, 0.13, 0.38),
                 glove=(0.20, 0.48, 0.95), trunk=(0.96, 0.80, 0.42)),
    "red": dict(core=(0.80, 0.13, 0.10), light=(1.0, 0.78, 0.70), dark=(0.33, 0.04, 0.04),
                glove=(0.90, 0.22, 0.16), trunk=(0.96, 0.80, 0.42)),
    "gray": dict(core=(0.90, 0.90, 0.92), light=(1.0, 1.0, 1.0), dark=(0.50, 0.53, 0.62),
                 glove=(0.94, 0.94, 0.96), trunk=(0.96, 0.80, 0.42)),
}
GOLD = (0.95, 0.76, 0.36)
ENV = (0.62, 0.70, 0.88)     # cool environment colour reflected in the glaze


def glaze(x0, y0, x1, y1, col, alpha=1.0):
    """Gradient across a glazed porcelain form, from the lit edge (x0,y0) to the shadow edge (x1,y1):
    thin-glaze edge, sharp white specular streak, deep glaze body, core shadow, cool reflected rim."""
    g = cairo.LinearGradient(x0, y0, x1, y1)
    lum = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]
    sh = 0.42 if lum < 0.6 else 0.30
    g.add_color_stop_rgba(0.00, *mix(col, (1, 1, 1), 0.30), alpha)
    g.add_color_stop_rgba(0.10, *mix(col, (1, 1, 1), 0.55), alpha)
    g.add_color_stop_rgba(0.17, *mix(col, (1, 1, 1), 0.96), alpha)
    g.add_color_stop_rgba(0.22, 1, 1, 1, alpha)
    g.add_color_stop_rgba(0.28, *mix(col, (1, 1, 1), 0.40), alpha)
    g.add_color_stop_rgba(0.42, *mix(col, (1, 1, 1), 0.08), alpha)
    g.add_color_stop_rgba(0.62, *col, alpha)
    g.add_color_stop_rgba(0.84, *mix(col, (0, 0, 0), sh), alpha)
    g.add_color_stop_rgba(0.95, *mix(mix(col, (0, 0, 0), sh * 0.6), ENV, 0.35), alpha)
    g.add_color_stop_rgba(1.00, *mix(col, (0, 0, 0), sh * 0.8), alpha)
    return g


def _seg(ctx, a, b, w, col, alpha=1.0, flat=False):
    if flat or w < 6:
        ctx.set_source_rgba(*col, alpha)
    else:
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / n, dx / n
        if ny > 0 or (abs(ny) < 1e-3 and nx > 0): nx, ny = -nx, -ny   # normal toward light (up)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ctx.set_source(glaze(mx + nx * w / 2, my + ny * w / 2, mx - nx * w / 2, my - ny * w / 2, col, alpha))
    ctx.set_line_width(w)
    ctx.move_to(*a); ctx.line_to(*b); ctx.stroke()


def _poly(ctx, pts, w, col, alpha=1.0, flat=True):
    if not flat:
        for a, b in zip(pts, pts[1:]): _seg(ctx, a, b, w, col, alpha)
        return
    ctx.set_source_rgba(*col, alpha)
    ctx.set_line_width(w)
    ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    ctx.stroke()


def _ball(ctx, c, r, col, alpha=1.0):
    """Glossy porcelain sphere: body shading, cool reflected rim, sharp specular + soft sheen."""
    lum = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]
    sh = 0.45 if lum < 0.6 else 0.32
    g = cairo.RadialGradient(c[0] - r * 0.3, c[1] - r * 0.35, r * 0.05, c[0], c[1], r)
    g.add_color_stop_rgba(0, *mix(col, (1, 1, 1), 0.35), alpha)
    g.add_color_stop_rgba(0.55, *col, alpha)
    g.add_color_stop_rgba(0.86, *mix(col, (0, 0, 0), sh), alpha)
    g.add_color_stop_rgba(0.96, *mix(mix(col, (0, 0, 0), sh * 0.5), ENV, 0.4), alpha)
    g.add_color_stop_rgba(1, *mix(col, (0, 0, 0), sh * 0.8), alpha)
    ctx.set_source(g); ctx.arc(c[0], c[1], r, 0, 2 * math.pi); ctx.fill()
    # soft sheen
    sx, sy = c[0] - r * 0.38, c[1] - r * 0.42
    g2 = cairo.RadialGradient(sx, sy, 0, sx, sy, r * 0.55)
    g2.add_color_stop_rgba(0, 1, 1, 1, 0.55 * alpha); g2.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(g2); ctx.arc(c[0], c[1], r, 0, 2 * math.pi); ctx.fill()
    # sharp specular glint
    g3 = cairo.RadialGradient(sx, sy, 0, sx, sy, r * 0.2)
    g3.add_color_stop_rgba(0, 1, 1, 1, 0.98 * alpha); g3.add_color_stop_rgba(0.6, 1, 1, 1, 0.85 * alpha)
    g3.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(g3); ctx.arc(sx, sy, r * 0.2, 0, 2 * math.pi); ctx.fill()


def mix(c1, c2, u):
    return tuple(a + (b - a) * u for a, b in zip(c1, c2))


def draw_fighter(ctx, J, U, palname, alpha=1.0, kick_leg_front=False, highlight=None, hl_alpha=0.0,
                 hl_col=(1.0, 0.86, 0.25)):
    """Draw a sleek silhouette.  highlight: list of part names to outline in glowing gold."""
    pal = PAL[palname]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    core, light, dark = pal["core"], pal["light"], pal["dark"]
    back = mix(core, dark, 0.55)
    wt, ws, wa, wf = 0.25 * U, 0.19 * U, 0.165 * U, 0.12 * U
    OL = mix(mix(core, (0.0, 0.0, 0.03), 0.72), ENV, 0.08)   # soft contact-edge outline (porcelain, not ink)
    ow = max(2.5, 0.04 * U)

    parts = {
        "fleg": [J["hip"], J["fknee"], J["fank"], J["ftoe"]],
        "bleg": [J["hip"], J["bknee"], J["bank"], J["btoe"]],
        "farm": [J["sho"], J["felb"], J["fhand"]],
        "barm": [J["sho"], J["belb"], J["bhand"]],
    }

    def leg(pts, col, name):
        if highlight and (name in highlight or (name + "_shin") in highlight or (name + "_foot") in highlight):
            hw = 0.16 * U
            sel = pts if name in highlight else (pts[1:3] if (name + "_shin") in highlight else pts[2:4])
            _poly(ctx, sel, (wt if name in highlight else ws) + hw * 2.2, hl_col, hl_alpha * 0.25)
            _poly(ctx, sel, (wt if name in highlight else ws) + hw, hl_col, hl_alpha)
        tp = (pts[0][0] + (pts[1][0] - pts[0][0]) * 0.45, pts[0][1] + (pts[1][1] - pts[0][1]) * 0.45)
        for a_, b_, w_ in ((pts[0], pts[1], wt), (pts[1], pts[2], ws), (pts[2], pts[3], wf), (pts[0], tp, wt * 1.18)):
            _seg(ctx, a_, b_, w_ + ow, OL, alpha, flat=True)
        _seg(ctx, pts[0], pts[1], wt, col, alpha)
        _seg(ctx, pts[1], pts[2], ws, col, alpha)
        _seg(ctx, pts[2], pts[3], wf, col, alpha)
        # trunks on upper thigh
        _seg(ctx, pts[0], tp, wt * 1.18, mix(col, dark, 0.35), alpha)
        # sheen
        k0 = (pts[1][0] + (pts[2][0] - pts[1][0]) * 0.86, pts[1][1] + (pts[2][1] - pts[1][1]) * 0.86)
        k1 = (pts[1][0] + (pts[2][0] - pts[1][0]) * 0.94, pts[1][1] + (pts[2][1] - pts[1][1]) * 0.94)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        _seg(ctx, k0, k1, ws * 1.06, mix(GOLD, dark, 0.25) if col is not core else GOLD, alpha)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    def arm(pts, col, name):
        if highlight and name in highlight:
            _poly(ctx, pts, wa + 0.36 * U, hl_col, hl_alpha * 0.25)
            _poly(ctx, pts, wa + 0.16 * U, hl_col, hl_alpha)
        _poly(ctx, pts, wa + ow, OL, alpha)
        ctx.set_source_rgba(*OL, alpha); ctx.arc(pts[2][0], pts[2][1], 0.155 * U + ow / 2, 0, 2 * math.pi); ctx.fill()
        _poly(ctx, pts, wa, col, alpha, flat=False)
        c0 = (pts[1][0] + (pts[2][0] - pts[1][0]) * 0.72, pts[1][1] + (pts[2][1] - pts[1][1]) * 0.72)
        c1 = (pts[1][0] + (pts[2][0] - pts[1][0]) * 0.82, pts[1][1] + (pts[2][1] - pts[1][1]) * 0.82)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        _seg(ctx, c0, c1, wa * 1.08, mix(GOLD, dark, 0.25) if col is not core else GOLD, alpha)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        # glove
        gcol = pal["glove"] if col is core else mix(pal["glove"], dark, 0.5)
        _ball(ctx, pts[2], 0.155 * U, gcol, alpha)

    def torso():
        H, C, N = J["hip"], J["chest"], J["neck"]
        vx, vy = C[0] - H[0], C[1] - H[1]
        n = math.hypot(vx, vy) or 1
        nx, ny = -vy / n, vx / n
        pts = [(H[0] + nx * 0.15 * U, H[1] + ny * 0.15 * U), (C[0] + nx * 0.23 * U, C[1] + ny * 0.23 * U),
               (N[0] + nx * 0.10 * U, N[1] + ny * 0.10 * U), (N[0] - nx * 0.10 * U, N[1] - ny * 0.10 * U),
               (C[0] - nx * 0.23 * U, C[1] - ny * 0.23 * U), (H[0] - nx * 0.15 * U, H[1] - ny * 0.15 * U)]
        if highlight and "hips" in highlight:
            ctx.set_source_rgba(*hl_col, hl_alpha)
            ctx.arc(H[0], H[1], 0.36 * U, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgba(*hl_col, hl_alpha * 0.25); ctx.arc(H[0], H[1], 0.52 * U, 0, 2 * math.pi); ctx.fill()
        if highlight and "body" in highlight:
            ctx.set_source_rgba(*hl_col, hl_alpha * 0.8)
            ctx.move_to(*pts[0])
            for p in pts[1:]: ctx.line_to(*p)
            ctx.close_path(); ctx.set_line_width(0.3 * U); ctx.stroke()
        ln, lny = (nx, ny) if ny < 0 else (-nx, -ny)
        g = glaze(C[0] + ln * 0.32 * U, C[1] + lny * 0.32 * U, C[0] - ln * 0.32 * U, C[1] - lny * 0.32 * U, core, alpha)
        ctx.move_to(*pts[0])
        for p in pts[1:]: ctx.line_to(*p)
        ctx.close_path(); ctx.set_source_rgba(*OL, alpha); ctx.set_line_width(0.1 * U + ow); ctx.stroke()
        ctx.set_source(g)
        ctx.move_to(*pts[0])
        for p in pts[1:]: ctx.line_to(*p)
        ctx.close_path(); ctx.fill_preserve()
        ctx.set_line_width(0.1 * U); ctx.stroke()
        # waistband
        wb = (H[0] + vx * 0.12, H[1] + vy * 0.12)
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        _seg(ctx, (wb[0] + nx * 0.165 * U, wb[1] + ny * 0.165 * U), (wb[0] - nx * 0.165 * U, wb[1] - ny * 0.165 * U),
             0.08 * U, GOLD, alpha)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)

    def head():
        Hd = J["head"]
        if highlight and "head" in highlight:
            ctx.set_source_rgba(*hl_col, hl_alpha)
            ctx.arc(Hd[0], Hd[1], L["head"] * U + 0.1 * U, 0, 2 * math.pi); ctx.fill()
        _seg(ctx, J["neck"], Hd, 0.17 * U + ow, OL, alpha, flat=True)
        ctx.set_source_rgba(*OL, alpha); ctx.arc(Hd[0], Hd[1], L["head"] * U + ow / 2, 0, 2 * math.pi); ctx.fill()
        _seg(ctx, J["neck"], Hd, 0.17 * U, core, alpha)
        _ball(ctx, Hd, L["head"] * U, core, alpha)
        # face glint (shows facing direction)
        dirx = J.get("_face", 1)
        ctx.set_source_rgba(*mix(dark, (0, 0, 0), 0.4), alpha * 0.85)
        ctx.save(); ctx.translate(Hd[0] + dirx * 0.13 * U, Hd[1] + 0.0 * U); ctx.scale(1, 0.55)
        ctx.arc(0, 0, 0.045 * U, 0, 2 * math.pi); ctx.restore(); ctx.fill()

    arm(parts["barm"], back, "barm")
    if kick_leg_front:
        leg(parts["fleg"], back, "fleg")
        torso()
        leg(parts["bleg"], core, "bleg")
    else:
        leg(parts["bleg"], back, "bleg")
        torso()
        leg(parts["fleg"], core, "fleg")
    head()
    arm(parts["farm"], core, "farm")
