"""Rigged, cel-shaded characters: KAEN (fox) and GEKKO (frog).

Each character is drawn in a local frame: origin = ground point between the feet, +x = facing direction,
y down. A pose dict drives hip position, torso lean, hand grip point, sword angle, feet (two-bone IK for
arms and legs), expression and whole-body rotation. Cloth (scarf, ribbons) and the tail move with time."""
import math
import cairo
from gfx import (CtxPair, cel, flat, poly, smooth_path, ellipse, ribbon_pts, hexc, darker, mix, lerp, OUTLINE, clamp)

# ------------------------------------------------------------------ palettes
FOX = dict(fur=hexc("ff8a1f"), white=hexc("fff4e6"), gi=hexc("262a40"), gi_trim=hexc("3c4266"),
           scarf=hexc("e3202c"), belt=hexc("ff6a00"), eye=hexc("ffb300"), glow=hexc("ff8a10"),
           blade=hexc("ff7a1a"), ear_in=hexc("4a1c22"), boot=hexc("191a26"), saya=hexc("3a1418"))
FROG = dict(skin=hexc("5cc13a"), belly=hexc("d9f28c"), gi=hexc("1f2d2e"), gi_trim=hexc("335052"),
            band=hexc("8b3cff"), eye=hexc("c2ff2e"), glow=hexc("7dff2a"), blade=hexc("5dff3a"),
            mouth=hexc("6b1730"), tongue=hexc("ff6b9a"), belt=hexc("8b3cff"))
STEEL = hexc("dfe6f2")
LIGHT = (-1.0, -0.7)   # world light (upper-left: moon); shadow falls on the right


def ik(root, target, l1, l2, pref):
    rx, ry = root
    tx, ty = target
    dx, dy = tx - rx, ty - ry
    d = math.hypot(dx, dy)
    d = clamp(d, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    a = math.atan2(dy, dx)
    c1 = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
    th = math.acos(c1)
    best = None
    for s in (1, -1):
        j = (rx + l1 * math.cos(a + s * th), ry + l1 * math.sin(a + s * th))
        mx, my = (rx + tx) / 2, (ry + ty) / 2
        score = (j[0] - mx) * pref[0] + (j[1] - my) * pref[1]
        if best is None or score > best[0]:
            best = (score, j)
    j = best[1]
    # end point actually reached
    ang2 = math.atan2(ty - j[1], tx - j[0])
    e = (j[0] + l2 * math.cos(ang2), j[1] + l2 * math.sin(ang2))
    return j, e


def capsule(c, a, b, wa, wb):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    c.arc(b[0], b[1], wb, ang - math.pi / 2, ang + math.pi / 2)
    c.arc(a[0], a[1], wa, ang + math.pi / 2, ang + 3 * math.pi / 2)
    c.close_path()


def limb_path(a, j, e, w0, w1, w2):
    def p(c):
        capsule(c, a, j, w0, w1)
        c.new_sub_path()
        capsule(c, j, e, w1, w2)
    return p


def interp_pose(a, b, t):
    out = {}
    for k in set(a) | set(b):
        va, vb = a.get(k, b.get(k)), b.get(k, a.get(k))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and not isinstance(va, bool):
            out[k] = lerp(va, vb, t)
        elif isinstance(va, tuple) and isinstance(vb, tuple):
            out[k] = tuple(lerp(x, y, t) for x, y in zip(va, vb))
        else:
            out[k] = vb if t >= 0.5 else va
    return out


def keyed(keys, t, ease=None):
    """keys: list of (time, pose). Linear/eased interpolation."""
    from gfx import ease_io
    ease = ease or ease_io
    if t <= keys[0][0]:
        return dict(keys[0][1])
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t <= t1:
            return interp_pose(p0, p1, ease((t - t0) / max(t1 - t0, 1e-6)))
    return dict(keys[-1][1])


# ------------------------------------------------------------------ shared parts

def draw_katana(L, g, ang, blade_len, glow_col, blade_vis=1.0, curve=10, glow=1.0, hilt_col=None):
    """Grip centre g, angle ang. Draws on main + glow."""
    m = L.m
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    pom = (g[0] - dx * 48, g[1] - dy * 48)
    tsu = (g[0] + dx * 34, g[1] + dy * 34)
    if blade_vis > 0:
        bl = blade_len * blade_vis
        tip = (tsu[0] + dx * bl, tsu[1] + dy * bl)
        mid = (tsu[0] + dx * bl * 0.55 + nx * curve, tsu[1] + dy * bl * 0.55 + ny * curve)

        def blade(c):
            c.move_to(tsu[0] + nx * 7, tsu[1] + ny * 7)
            c.curve_to(mid[0] + nx * 7, mid[1] + ny * 7, tip[0] + nx * 4, tip[1] + ny * 4, tip[0], tip[1])
            c.curve_to(mid[0] - nx * 3, mid[1] - ny * 3, tsu[0] - nx * 6, tsu[1] - ny * 6, tsu[0] - nx * 6,
                       tsu[1] - ny * 6)
            c.close_path()
        # glow
        if glow > 0:
            g2 = L.g
            g2.move_to(*tsu); g2.curve_to(mid[0], mid[1], tip[0], tip[1], tip[0], tip[1])
            g2.set_source_rgba(*glow_col, glow); g2.set_line_width(26); g2.stroke()
            g2.move_to(*tsu); g2.curve_to(mid[0], mid[1], tip[0], tip[1], tip[0], tip[1])
            g2.set_source_rgba(*mix(glow_col, (1, 1, 1), .4), glow); g2.set_line_width(9); g2.stroke()
        cel(m, blade, mix(STEEL, glow_col, 0.18), lw=4, shade=0.12)
        # bright edge
        m.move_to(tsu[0] + nx * 4, tsu[1] + ny * 4)
        m.curve_to(mid[0] + nx * 4, mid[1] + ny * 4, tip[0] + nx * 2, tip[1] + ny * 2, tip[0], tip[1])
        m.set_source_rgba(*mix((1, 1, 1), glow_col, 0.25), 0.9 * glow + 0.1); m.set_line_width(3.5); m.stroke()
    # handle
    hc = hilt_col or hexc("2a1c2e")
    cel(m, lambda c: capsule(c, pom, tsu, 8, 8), hc, lw=4, shade=0.2)
    m.save()
    for i in range(5):
        k = (i + 0.5) / 5
        px, py = lerp(pom[0], tsu[0], k * 0.85), lerp(pom[1], tsu[1], k * 0.85)
        m.move_to(px + nx * 8 + dx * 5, py + ny * 8 + dy * 5); m.line_to(px - nx * 8 - dx * 5, py - ny * 8 - dy * 5)
    m.set_source_rgba(*mix(hc, (1, 1, 1), 0.35), 1); m.set_line_width(2.5); m.stroke()
    m.restore()
    # tsuba
    cel(m, lambda c: ellipse(c, tsu[0], tsu[1], 6, 17, ang), hexc("c9a24a"), lw=4, shade=0.25)


def slash_arc(L, cx, cy, r, a0, a1, col, width=60, alpha=1.0, wobble=0.0):
    """Crescent swoosh trail from angle a0 to a1 (thick at a1)."""
    if alpha <= 0:
        return
    n = 28
    outer, inner = [], []
    for i in range(n + 1):
        k = i / n
        a = lerp(a0, a1, k)
        w = width * math.sin(k * math.pi * 0.92 + 0.08) * (0.3 + 0.7 * k)
        outer.append((cx + math.cos(a) * (r + w * 0.5), cy + math.sin(a) * (r + w * 0.5)))
        inner.append((cx + math.cos(a) * (r - w * 0.5), cy + math.sin(a) * (r - w * 0.5)))
    pts = outer + inner[::-1]
    for c, colr, a in ((L.g, col, 1.0), (L.m, mix(col, (1, 1, 1), 0.75), 0.92)):
        smooth_path(c, pts)
        c.set_source_rgba(*colr, a * alpha); c.fill()
    # thin core line
    m = L.m
    m.new_path()
    m.arc(cx, cy, r, min(a0, a1), max(a0, a1))
    m.set_source_rgba(1, 1, 1, alpha); m.set_line_width(4); m.stroke()


class NullG(CtxPair):
    """Glow sink for afterimages (draws nowhere)."""

    def __init__(self, L):
        self.m = L.m
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
        self.g = cairo.Context(s)


# ------------------------------------------------------------------ KAEN (fox)
FOX_POSES = {
    "idle": dict(hip=(0, -222), lean=0.08, grip=(42, 78), sword=-1.05, fF=(58, 0), fB=(-62, 0), arms="two",
                 head=0.0, eyes="normal", mouth="none", rot=0.0, free=(-40, 120), blade=1.0, tailamp=1.0),
    "low": dict(hip=(0, -200), lean=0.28, grip=(5, 108), sword=2.55, fF=(80, 0), fB=(-85, 0), arms="one",
                free=(60, 70), head=-0.08, eyes="narrow", mouth="none"),
    "dash": dict(hip=(0, -175), lean=0.75, grip=(-20, 105), sword=2.75, fF=(120, -10), fB=(-150, -40), arms="one",
                 free=(-70, 90), head=-0.45, eyes="narrow", mouth="grit"),
    "slash": dict(hip=(10, -195), lean=0.45, grip=(120, 40), sword=0.15, fF=(115, 0), fB=(-90, 0), arms="two",
                  head=-0.2, eyes="narrow", mouth="grit"),
    "lock": dict(hip=(0, -190), lean=0.42, grip=(100, 15), sword=-0.75, fF=(105, 0), fB=(-115, 0), arms="two",
                 head=-0.25, eyes="narrow", mouth="grit"),
    "overhead": dict(hip=(0, -215), lean=-0.05, grip=(5, -95), sword=-2.4, fF=(65, 0), fB=(-70, 0), arms="two",
                     head=0.1, eyes="narrow", mouth="open"),
    "guard": dict(hip=(0, -205), lean=0.0, grip=(45, -40), sword=-0.12, fF=(65, 0), fB=(-75, 0), arms="two",
                  head=0.15, eyes="wide", mouth="grit"),
    "air": dict(hip=(0, -230), lean=0.25, grip=(80, 30), sword=-0.3, fF=(70, -70), fB=(-40, -40), arms="two",
                head=-0.1, eyes="narrow", mouth="grit"),
    "crouch": dict(hip=(0, -150), lean=0.5, grip=(70, 105), sword=0.9, fF=(100, 0), fB=(-110, 0), arms="one",
                   free=(-60, 150), head=-0.3, eyes="narrow", mouth="none"),
    "pant": dict(hip=(0, -205), lean=0.42, grip=(70, 125), sword=1.05, fF=(70, 0), fB=(-80, 0), arms="one",
                 free=(55, 140), head=-0.1, eyes="narrow", mouth="open"),
    "sheathe": dict(hip=(0, -222), lean=0.05, grip=(-30, 135), sword=2.75, fF=(50, 0), fB=(-60, 0), arms="one",
                    free=(-25, 145), head=0.05, eyes="closed", mouth="smirk", blade=1.0),
}
for k, v in FOX_POSES.items():
    if k != "idle":
        FOX_POSES[k] = {**FOX_POSES["idle"], **v}


def fox_head(L, p, t, glow=1.0, light=LIGHT):
    m = L.m
    P = FOX
    eyes, mouth = p.get("eyes", "normal"), p.get("mouth", "none")
    ear_w = math.sin(t * 9) * 0.04
    # back ear
    cel(m, lambda c: poly(c, [(-36, -36), (-56 + ear_w * 100, -128), (2, -56)]), darker(P["fur"], 0.8), lw=6,
        light=light)
    # cranium + muzzle
    head_pts = [(-58, 6), (-54, -36), (-24, -62), (18, -60), (50, -40), (72, -16), (104, -4), (110, 5), (100, 14),
                (64, 22), (30, 30), (-20, 34), (-52, 26)]
    cel(m, lambda c: smooth_path(c, head_pts), P["fur"], lw=7, light=light, shade=0.1)
    # white cheek fluff (spiky)
    fl = [(104, 9), (70, 20), (42, 38), (30, 60), (12, 44), (-4, 66), (-18, 46), (-40, 60), (-44, 30), (0, 22),
          (60, 12)]
    cel(m, lambda c: poly(c, fl), P["white"], lw=5, light=light, shade=0.08)
    # forehead tuft
    cel(m, lambda c: poly(c, [(-10, -60), (8, -78), (14, -60), (30, -74), (34, -54)]), P["fur"], lw=5, light=light)
    # nose
    flat(m, lambda c: ellipse(c, 106, 2, 9, 7), OUTLINE)
    flat(m, lambda c: ellipse(c, 104, -1, 3, 2), (1, 1, 1), alpha=0.8)
    # eyes
    eye_cy = -18
    if eyes in ("normal", "narrow", "wide"):
        hgt = {"normal": 1.0, "narrow": 0.6, "wide": 1.3}[eyes]
        near = [(18, eye_cy - 2), (36, eye_cy - 14 * hgt), (62, eye_cy - 10 * hgt), (58, eye_cy + 7 * hgt),
                (30, eye_cy + 8 * hgt)]
        far = [(72, eye_cy - 6 * hgt), (84, eye_cy - 12 * hgt), (90, eye_cy - 4), (78, eye_cy + 3 * hgt)]
        for pts in (near, far):
            def eyep(c, pts=pts):
                poly(c, pts)
            g = cairo.LinearGradient(0, eye_cy - 14, 0, eye_cy + 8)
            g.add_color_stop_rgb(0, *mix(P["eye"], (1, 1, 1), 0.5)); g.add_color_stop_rgb(1, *P["eye"])
            m.new_path(); eyep(m); m.set_source(g); m.fill_preserve()
            m.set_source_rgb(*OUTLINE); m.set_line_width(4); m.stroke()
            if glow:
                L.g.new_path(); eyep(L.g); L.g.set_source_rgba(*P["glow"], glow); L.g.fill()
        # slit pupils + highlight
        flat(m, lambda c: ellipse(c, 44, eye_cy - 1, 3.5, 9 * hgt), OUTLINE)
        flat(m, lambda c: ellipse(c, 82, eye_cy - 4, 2, 5 * hgt), OUTLINE)
        flat(m, lambda c: ellipse(c, 38, eye_cy - 6 * hgt, 4, 3), (1, 1, 1))
        # brow (angry)
        m.move_to(14, eye_cy - 10); m.line_to(40, eye_cy - 22 * min(hgt, 1)); m.line_to(66, eye_cy - 16)
        m.set_source_rgb(*OUTLINE); m.set_line_width(7); m.stroke()
    elif eyes == "annoyed":
        # flat half-lidded eyes
        for x0, x1, s in ((18, 62, 1), (72, 90, 0.6)):
            m.move_to(x0, eye_cy - 4); m.line_to(x1, eye_cy - 6)
            m.set_source_rgb(*OUTLINE); m.set_line_width(7); m.stroke()
            flat(m, lambda c, x0=x0, x1=x1: ellipse(c, (x0 + x1) / 2 + 4, eye_cy + 1, 4 * s, 4), P["eye"])
            if glow:
                L.g.arc((x0 + x1) / 2 + 4, eye_cy + 1, 7, 0, 7); L.g.set_source_rgba(*P["glow"], glow); L.g.fill()
    elif eyes == "closed":
        m.move_to(20, eye_cy); m.curve_to(34, eye_cy + 8, 50, eye_cy + 8, 62, eye_cy - 2)
        m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()
    # mouth
    m.set_source_rgb(*OUTLINE); m.set_line_width(5)
    if mouth == "none":
        m.move_to(100, 15); m.curve_to(88, 20, 74, 20, 64, 17); m.stroke()
    elif mouth == "smirk":
        m.move_to(100, 15); m.curve_to(88, 20, 74, 16, 62, 10); m.stroke()
    elif mouth in ("grit", "open"):
        h = 9 if mouth == "grit" else 20

        def mp(c):
            c.move_to(102, 13); c.curve_to(90, 16 + h, 72, 18 + h, 60, 12); c.curve_to(76, 16, 90, 14, 102, 13)
            c.close_path()
        flat(m, mp, hexc("5a0f1e"), lw=5)
        m.save(); m.new_path(); mp(m); m.clip()
        m.rectangle(55, 8, 50, 7 if mouth == "grit" else 5); m.set_source_rgb(1, 1, 1); m.fill()
        m.restore()
        # fang
        flat(m, lambda c: poly(c, [(90, 14), (94, 24), (97, 14)]), (1, 1, 1), lw=2)
    # front ear
    ear = [(4, -54), (34 + ear_w * 120, -142), (58, -42)]
    cel(m, lambda c: poly(c, ear), P["fur"], lw=7, light=light)
    flat(m, lambda c: poly(c, [(16, -56), (34 + ear_w * 110, -122), (46, -50)]), P["ear_in"])
    flat(m, lambda c: poly(c, [(30 + ear_w * 110, -128), (34 + ear_w * 120, -142), (40 + ear_w * 110, -127)]),
         hexc("2a1218"))


def fox_tail(L, base, t, amp=1.0, light=LIGHT, hide=False):
    m = L.m
    n = 18
    spine = []
    for i in range(n + 1):
        s = i / n
        a = math.pi * 0.97 + s * 2.2 + math.sin(t * 5.5 - s * 3.2) * 0.3 * amp * s
        if i == 0:
            x, y = base
        else:
            x += math.cos(a) * 17
            y += math.sin(a) * 17
        spine.append((x, y))
    left, right = [], []
    for i, (x, y) in enumerate(spine):
        s = i / n
        j = min(i + 1, n); k = max(i - 1, 0)
        tx, ty = spine[j][0] - spine[k][0], spine[j][1] - spine[k][1]
        l = math.hypot(tx, ty) or 1
        nx, ny = -ty / l, tx / l
        w = 12 + 46 * math.sin(min(s, 0.97) * math.pi * 0.95) ** 0.8 if s < 0.97 else 6
        fluff = 5 * math.sin(i * 2.7 + t * 7) if 0.1 < s < 0.95 else 0
        left.append((x + nx * (w + fluff), y + ny * (w + fluff)))
        right.append((x - nx * w, y - ny * w))
    left[-1] = right[-1] = spine[-1]
    outline = left + right[::-1]
    cel(m, lambda c: smooth_path(c, outline), FOX["fur"], lw=7, light=light, shade=0.12)
    # white tip: zig-zag boundary
    k0 = int(n * 0.72)
    tip = left[k0:] + right[k0:][::-1]
    zig = []
    for q in range(5):
        u = q / 4
        zx = lerp(right[k0][0], left[k0][0], u)
        zy = lerp(right[k0][1], left[k0][1], u)
        if q % 2 == 1:
            dx, dy = spine[k0 - 1][0] - spine[k0][0], spine[k0 - 1][1] - spine[k0][1]
            zx += dx * 1.2; zy += dy * 1.2
        zig.append((zx, zy))
    tipp = left[k0:] + right[k0:][::-1] + zig
    m.save(); m.new_path(); smooth_path(m, outline); m.clip()
    cel(m, lambda c: poly(c, tipp), FOX["white"], lw=5, light=light, shade=0.1)
    m.restore()
    m.new_path(); smooth_path(m, outline); m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()


def draw_fox(L, x, y, p, t, s=1.0, facing=1, glow=1.0, scarf_free=True, scarf_pull=None, scale_y=1.0, scarf_len=1.0,
             occlude=True):
    if occlude and not isinstance(L, (NullG, GlowProxy)):
        occlude_glow(L, lambda PL: draw_fox(PL, x, y, p, t, s, facing, 0, scarf_free, None, scale_y, scarf_len,
                                            occlude=False))
    """scarf_pull: if set, (wx, wy) world point the scarf end is being pulled toward (tongue)."""
    m = L.m
    P = FOX
    light = (LIGHT[0] * facing, LIGHT[1])
    L.save()
    L.translate(x, y)
    L.scale(facing * s, s * scale_y)
    hip = p["hip"]
    if p.get("rot", 0):
        L.translate(hip[0], hip[1]); L.rotate(p["rot"]); L.translate(-hip[0], -hip[1])
    lean = p["lean"]
    u = (math.sin(lean), -math.cos(lean))
    f = (math.cos(lean), math.sin(lean))
    H = hip
    S = (H[0] + u[0] * 160, H[1] + u[1] * 160)
    N = (S[0] + u[0] * 18, S[1] + u[1] * 18)
    hl = lean * 0.6 + p.get("head", 0)
    C = (N[0] + u[0] * 52 + f[0] * 6, N[1] + u[1] * 52 + f[1] * 6)
    SF = (S[0] + f[0] * 16, S[1] + f[1] * 16 + 6)
    SB = (S[0] - f[0] * 20, S[1] - f[1] * 20 + 2)
    HF = (H[0] + f[0] * 14, H[1] + f[1] * 14)
    HB = (H[0] - f[0] * 14, H[1] - f[1] * 14)
    G = (S[0] + p["grip"][0], S[1] + p["grip"][1])
    sa = p["sword"]
    d = (math.cos(sa), math.sin(sa))
    two = p.get("arms", "two") == "two"
    G1 = (G[0] + d[0] * 13, G[1] + d[1] * 13)
    G2 = (G[0] - d[0] * 15, G[1] - d[1] * 15) if two else (S[0] + p["free"][0], S[1] + p["free"][1])

    gi, trim = P["gi"], P["gi_trim"]
    # --- scarf trailing ends (behind everything)
    sc_anchor = (N[0] - f[0] * 26, N[1] - f[1] * 26 + 8)
    if scarf_pull is None:
        for ph, ln, wd in ((0.0, 230, 38), (1.7, 190, 30)):
            pts, _ = ribbon_pts(sc_anchor, math.pi + 0.18 - lean * 0.5, ln * scarf_len, t, wd, amp=0.12, phase=ph, speed=8, droop=0.08,
                                taper=0.45)
            cel(m, lambda c, pts=pts: smooth_path(c, pts), P["scarf"], lw=6, light=light, shade=0.15)
    # --- back leg
    kB, aB = ik(HB, p["fB"], 118, 116, (1, -0.3))
    cel(m, limb_path(HB, kB, aB, 24, 19, 15), darker(gi, 0.85), lw=7, light=light)
    fox_boot(m, aB, kB, darker(P["boot"], 0.9), light)
    # --- back arm
    eB, hB = ik(SB, G2, 92, 86, (-0.4, 1))
    cel(m, limb_path(SB, eB, hB, 18, 15, 12), darker(gi, 0.85), lw=7, light=light)
    cel(m, lambda c: ellipse(c, hB[0], hB[1], 16, 14), darker(P["fur"], 0.85), lw=6, light=light)
    # --- saya (scabbard)
    sb0 = (H[0] - f[0] * 10 + u[0] * 22, H[1] - f[1] * 10 + u[1] * 22)
    sang = math.atan2(f[1], f[0]) + math.pi - 0.45
    sb1 = (sb0[0] + math.cos(sang) * 230, sb0[1] + math.sin(sang) * 230)
    cel(m, lambda c: capsule(c, sb0, sb1, 9, 7), P["saya"], lw=5, light=light)
    # --- tail
    fox_tail(L, (H[0] - f[0] * 30, H[1] - f[1] * 30 + 10), t, p.get("tailamp", 1.0), light)
    # --- torso
    tor = [(H[0] - f[0] * 40, H[1] - f[1] * 40 + 8), (H[0] + f[0] * 38, H[1] + f[1] * 38 + 8),
           (S[0] + f[0] * 40 - u[0] * 30, S[1] + f[1] * 40 - u[1] * 30), (S[0] + f[0] * 26, S[1] + f[1] * 26 + 2),
           (N[0] + f[0] * 8, N[1] + f[1] * 8), (N[0] - f[0] * 18, N[1] - f[1] * 18),
           (S[0] - f[0] * 34, S[1] - f[1] * 34 + 6), (S[0] - f[0] * 38 - u[0] * 60, S[1] - f[1] * 38 - u[1] * 60)]
    cel(m, lambda c: smooth_path(c, tor), gi, lw=7, light=light, shade=0.14, rim=hexc("ff3fb4"))
    # lapels + belt
    m.move_to(N[0] - f[0] * 10, N[1] - f[1] * 10)
    m.line_to(H[0] + f[0] * 22 + u[0] * 40, H[1] + f[1] * 22 + u[1] * 40)
    m.move_to(N[0] + f[0] * 8, N[1] + f[1] * 8)
    m.line_to(H[0] + f[0] * 4 + u[0] * 60, H[1] + f[1] * 4 + u[1] * 60)
    m.set_source_rgb(*trim); m.set_line_width(8); m.stroke()
    bl = [(H[0] - f[0] * 42 + u[0] * 20, H[1] - f[1] * 42 + u[1] * 20 + 6),
          (H[0] + f[0] * 40 + u[0] * 20, H[1] + f[1] * 40 + u[1] * 20 + 6),
          (H[0] + f[0] * 40 + u[0] * 42, H[1] + f[1] * 40 + u[1] * 42 + 4),
          (H[0] - f[0] * 40 + u[0] * 42, H[1] - f[1] * 40 + u[1] * 42 + 4)]
    cel(m, lambda c: poly(c, bl), P["belt"], lw=5, light=light)
    # --- front leg
    kF, aF = ik(HF, p["fF"], 118, 116, (1, -0.3))
    cel(m, limb_path(HF, kF, aF, 25, 20, 16), gi, lw=7, light=light, rim=hexc("ff3fb4"))
    fox_boot(m, aF, kF, P["boot"], light)
    # --- head
    L.save()
    L.translate(*C); L.rotate(hl)
    fox_head(L, p, t, glow, light)
    L.restore()
    # --- scarf wrap at neck
    wrap = [(N[0] - f[0] * 30 + u[0] * 4, N[1] - f[1] * 30 + u[1] * 4 + 10),
            (N[0] + f[0] * 30 + u[0] * 2, N[1] + f[1] * 30 + u[1] * 2 + 8),
            (N[0] + f[0] * 28 - u[0] * 26, N[1] + f[1] * 28 - u[1] * 26 + 6),
            (N[0] - f[0] * 32 - u[0] * 24, N[1] - f[1] * 32 - u[1] * 24 + 10)]
    if scarf_free:
        cel(m, lambda c: smooth_path(c, wrap), P["scarf"], lw=6, light=light, shade=0.18)
    if scarf_pull is not None:
        # scarf pulled taut toward a world point: convert to local
        mx = L.m.get_matrix()
        inv = cairo.Matrix(*mx); inv.invert()
        # scarf_pull is in device space of main ctx
        tx, ty = inv.transform_point(*scarf_pull)
        _scarf_taut(L, sc_anchor, (tx, ty), t, light)
        cel(m, lambda c: smooth_path(c, wrap), P["scarf"], lw=6, light=light, shade=0.18)
    # --- sword + front arm
    draw_katana(L, G, sa, 270, P["blade"], p.get("blade", 1.0), glow=glow, hilt_col=hexc("3b1420"))
    eF, hF = ik(SF, G1, 92, 86, (-0.3, 1))
    cel(m, limb_path(SF, eF, hF, 20, 16, 13), gi, lw=7, light=light)
    cel(m, lambda c: ellipse(c, hF[0], hF[1], 17, 15), P["fur"], lw=6, light=light)
    L.restore()
    return dict(C=C, G=G, N=N)


def _scarf_taut(L, a, b, t, light):
    m = L.m
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    ang = math.atan2(dy, dx)
    pts, _ = ribbon_pts(a, ang, ln, t, 34, amp=0.03, speed=20, taper=0.8)
    cel(m, lambda c: smooth_path(c, pts), FOX["scarf"], lw=6, light=light, shade=0.15)


def fox_boot(m, ankle, knee, col, light):
    ax, ay = ankle
    pts = [(ax - 16, ay - 18), (ax + 14, ay - 16), (ax + 40, ay - 4), (ax + 42, ay + 4), (ax - 18, ay + 4)]
    cel(m, lambda c: smooth_path(c, pts), col, lw=6, light=light)


# ------------------------------------------------------------------ GEKKO (frog)
FROG_POSES = {
    "idle": dict(hip=(0, -158), lean=0.05, grip=(55, 70), sword=-0.85, fF=(62, 0), fB=(-66, 0), arms="two",
                 head=0.0, eyes="normal", mouth="flat", rot=0.0, free=(40, 110), blade=1.0, throat=0.0, crouch=0),
    "land": dict(hip=(0, -110), lean=0.35, grip=(80, 95), sword=0.6, fF=(95, 0), fB=(-100, 0), arms="one",
                 free=(-60, 120), eyes="narrow", mouth="grit"),
    "dash": dict(hip=(0, -130), lean=0.7, grip=(-10, 95), sword=2.8, fF=(105, -10), fB=(-130, -30), arms="one",
                 free=(-60, 80), head=-0.35, eyes="narrow", mouth="grit"),
    "slash": dict(hip=(10, -140), lean=0.4, grip=(115, 30), sword=0.1, fF=(100, 0), fB=(-85, 0), arms="two",
                  head=-0.15, eyes="narrow", mouth="grit"),
    "lock": dict(hip=(0, -138), lean=0.4, grip=(95, 10), sword=-0.8, fF=(95, 0), fB=(-105, 0), arms="two",
                 head=-0.2, eyes="narrow", mouth="grit"),
    "guard": dict(hip=(0, -148), lean=0.0, grip=(55, -50), sword=-0.1, fF=(65, 0), fB=(-70, 0), arms="two",
                  head=0.12, eyes="wide", mouth="grit"),
    "overhead": dict(hip=(0, -150), lean=-0.15, grip=(0, -120), sword=-2.5, fF=(50, -30), fB=(-50, -30),
                     arms="two", head=0.15, eyes="wide", mouth="open"),
    "chop": dict(hip=(0, -130), lean=0.5, grip=(110, 70), sword=0.75, fF=(70, -10), fB=(-70, -20), arms="two",
                 head=-0.1, eyes="narrow", mouth="open"),
    "tuck": dict(hip=(0, -160), lean=0.2, grip=(60, 40), sword=-1.6, fF=(40, -70), fB=(-30, -60), arms="two",
                 eyes="narrow", mouth="grit"),
    "tongue": dict(hip=(0, -150), lean=0.25, grip=(20, 90), sword=2.4, fF=(70, 0), fB=(-80, 0), arms="one",
                   free=(70, 60), head=-0.05, eyes="wide", mouth="open"),
    "pant": dict(hip=(0, -140), lean=0.4, grip=(70, 105), sword=1.1, fF=(70, 0), fB=(-75, 0), arms="one",
                 free=(50, 120), head=-0.05, eyes="narrow", mouth="open"),
    "kneel": dict(hip=(0, -80), lean=0.55, grip=(70, 90), sword=1.35, fF=(70, 0), fB=(-60, 0), arms="one",
                  free=(55, 110), head=-0.2, eyes="dizzy", mouth="grin"),
}
for k, v in FROG_POSES.items():
    if k != "idle":
        FROG_POSES[k] = {**FROG_POSES["idle"], **v}

FROG_HEAD = [(-84, 12), (-80, -26), (-48, -52), (16, -58), (70, -42), (98, -8), (94, 24), (54, 42), (-20, 46),
             (-68, 38)]


def frog_eye(L, x, y, r, p, glow, light, back=False):
    m = L.m
    P = FROG
    cel(m, lambda c: ellipse(c, x, y, r, r * 0.95), darker(P["skin"], 0.85) if back else P["skin"], lw=6,
        light=light)
    eyes = p.get("eyes", "normal")
    ir = r * 0.72
    if eyes == "dizzy":
        m.save(); m.translate(x, y + 2)
        m.set_source_rgb(*OUTLINE); m.set_line_width(4)
        for i in range(36):
            a = i * 0.5
            rr = 2 + i * ir / 36
            (m.move_to if i == 0 else m.line_to)(math.cos(a) * rr, math.sin(a) * rr)
        m.stroke(); m.restore()
        return
    g = cairo.RadialGradient(x - ir * .3, y - ir * .3, 1, x, y, ir)
    g.add_color_stop_rgb(0, *mix(P["eye"], (1, 1, 1), .55)); g.add_color_stop_rgb(1, *P["eye"])
    m.new_path(); ellipse(m, x, y + 2, ir, ir); m.set_source(g); m.fill_preserve()
    m.set_source_rgb(*OUTLINE); m.set_line_width(4); m.stroke()
    if glow:
        L.g.new_path(); ellipse(L.g, x, y + 2, ir * 0.9, ir * 0.9); L.g.set_source_rgba(*P["glow"], glow * 0.7); L.g.fill()
    ph = {"normal": 0.32, "narrow": 0.22, "wide": 0.4}.get(eyes, 0.3)
    flat(m, lambda c: ellipse(c, x + r * 0.12, y + 2, ir * 0.62, ir * ph), OUTLINE)
    flat(m, lambda c: ellipse(c, x - ir * 0.35, y - ir * 0.38, ir * 0.22, ir * 0.18), (1, 1, 1))
    if eyes == "narrow":   # heavy lid
        def lid(c):
            c.arc(x, y, r + 1, math.pi * 1.05, math.pi * 1.95); c.line_to(x + r, y - r * 0.15); c.line_to(x - r,
                                                                                                    y - r * 0.05)
            c.close_path()
        cel(m, lid, P["skin"], lw=5, light=light)


def frog_head(L, p, t, glow=1.0, light=LIGHT):
    m = L.m
    P = FROG
    # ribbons from knot at back
    knot = (-82, -18)
    band = p.get("band", 1)
    for ph, ln, wd in (((0.6, 210, 26), (2.1, 170, 22)) if band else ()):
        pts, _ = ribbon_pts(knot, math.pi + 0.25, ln, t, wd, amp=0.13, phase=ph, speed=8.5, taper=0.5, droop=0.1)
        cel(m, lambda c, pts=pts: smooth_path(c, pts), P["band"], lw=5, light=light, shade=0.16)
    # back eye (behind head)
    frog_eye(L, -12, -60, 34, p, glow, light, back=True)
    # head
    cel(m, lambda c: smooth_path(c, FROG_HEAD), P["skin"], lw=7, light=light, shade=0.1, rim=hexc("ff3fb4"))
    # pale jaw
    jaw = [(96, 6), (94, 24), (54, 43), (-20, 47), (-66, 38), (-40, 24), (20, 20), (70, 12)]
    m.save(); m.new_path(); smooth_path(m, FROG_HEAD); m.clip()
    cel(m, lambda c: smooth_path(c, jaw), P["belly"], lw=0, light=light, shade=0.12)
    m.restore()
    if band:
        m.save(); m.new_path(); smooth_path(m, FROG_HEAD); m.clip()
        m.new_path(); m.rectangle(-120, -36, 260, 22)
        m.set_source_rgb(*P["band"]); m.fill()
        m.rectangle(-120, -36, 260, 8); m.set_source_rgba(1, 1, 1, 0.22); m.fill()
        m.rectangle(40, -36, 120, 22); m.set_source_rgba(0, 0, 0.1, 0.3); m.fill()
        for yy in (-36, -14):
            m.move_to(-120, yy); m.line_to(140, yy); m.set_source_rgb(*OUTLINE); m.set_line_width(5); m.stroke()
        m.restore()
        cel(m, lambda c: poly(c, [(40, -34), (72, -32), (74, -16), (42, -17)]), hexc("b9c3d6"), lw=4, shade=0.2)
        cel(m, lambda c: ellipse(c, knot[0], knot[1], 14, 12), P["band"], lw=5, light=light)
    # outline again (so the band doesn't cover it)
    m.new_path(); smooth_path(m, FROG_HEAD); m.set_source_rgb(*OUTLINE); m.set_line_width(7); m.stroke()
    # mouth
    mouth = p.get("mouth", "flat")
    if mouth in ("open", "grit"):
        h = 30 if mouth == "open" else 12

        def mp(c):
            c.move_to(96, 6); c.curve_to(80, 18 + h, 20, 26 + h, -16, 14); c.curve_to(20, 20, 70, 14, 96, 6)
            c.close_path()
        flat(m, mp, P["mouth"], lw=5)
        if mouth == "open":
            m.save(); m.new_path(); mp(m); m.clip()
            flat(m, lambda c: ellipse(c, 40, 22 + h, 34, 14), P["tongue"])
            m.restore()
        else:
            m.save(); m.new_path(); mp(m); m.clip()
            m.rectangle(-20, 8, 120, 8); m.set_source_rgb(1, 1, 1); m.fill(); m.restore()
    else:
        m.move_to(96, 6)
        if mouth == "grin":
            m.curve_to(70, 24, 10, 28, -18, 6)
        else:
            m.curve_to(70, 14, 20, 20, -16, 12)
        m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()
    # nostrils
    flat(m, lambda c: ellipse(c, 88, -6, 3, 2), OUTLINE)
    # throat sac
    th = p.get("throat", 0)
    if th > 0.01:
        cel(m, lambda c: ellipse(c, 30, 52, 44 * th + 6, 26 * th + 3), mix(P["belly"], (1, .9, .95), .3), lw=5,
            light=light, shade=0.1)
    # front eye
    frog_eye(L, 42, -60, 40, p, glow, light)


def frog_foot(m, ankle, col, light):
    ax, ay = ankle
    pts = [(ax - 22, ay - 8), (ax + 10, ay - 14), (ax + 30, ay - 6), (ax + 52, ay - 2), (ax + 40, ay + 4),
           (ax + 52, ay + 6), (ax + 22, ay + 6), (ax + 28, ay + 8), (ax - 24, ay + 6)]
    cel(m, lambda c: smooth_path(c, pts), col, lw=6, light=light)
    for dx in (52, 52, 28):
        pass


def frog_hand(m, h, col, light, r=17):
    cel(m, lambda c: ellipse(c, h[0], h[1], r, r * 0.9), col, lw=6, light=light)
    for a in (-0.6, 0.1, 0.8):
        cel(m, lambda c, a=a: ellipse(c, h[0] + math.cos(a) * r, h[1] + math.sin(a) * r, 7, 7),
            mix(col, FROG["belly"], 0.3), lw=4, light=light)


def draw_tongue(L, mouth_world, tip_world, p=1.0, thick=18):
    """Tongue in current transform coordinates."""
    m = L.m
    ax, ay = mouth_world
    bx, by = tip_world
    tx, ty = lerp(ax, bx, p), lerp(ay, by, p)
    mx_, my_ = (ax + tx) / 2, (ay + ty) / 2 - 60 * math.sin(p * math.pi)

    def tp(c):
        c.move_to(ax, ay); c.curve_to(mx_, my_, mx_, my_, tx, ty)
    for col, w in ((OUTLINE, thick + 10), (FROG["tongue"], thick), (mix(FROG["tongue"], (1, 1, 1), .4), thick * .3)):
        m.new_path(); tp(m); m.set_source_rgb(*col); m.set_line_width(w); m.stroke()
    cel(m, lambda c: ellipse(c, tx, ty, thick * 1.2, thick * 1.0), FROG["tongue"], lw=5)
    return (tx, ty)


def draw_frog(L, x, y, p, t, s=1.15, facing=-1, glow=1.0, tongue=None, scale_y=1.0, occlude=True):
    if occlude and not isinstance(L, (NullG, GlowProxy)):
        occlude_glow(L, lambda PL: draw_frog(PL, x, y, p, t, s, facing, 0, None, scale_y, occlude=False))
    """tongue: (target_local_xy, progress) or None."""
    m = L.m
    P = FROG
    light = (LIGHT[0] * facing, LIGHT[1])
    L.save()
    L.translate(x, y)
    L.scale(facing * s, s * scale_y)
    hip = p["hip"]
    if p.get("rot", 0):
        L.translate(hip[0], hip[1]); L.rotate(p["rot"]); L.translate(-hip[0], -hip[1])
    lean = p["lean"]
    u = (math.sin(lean), -math.cos(lean))
    f = (math.cos(lean), math.sin(lean))
    H = hip
    S = (H[0] + u[0] * 112, H[1] + u[1] * 112)
    C = (S[0] + u[0] * 58 + f[0] * 18, S[1] + u[1] * 58 + f[1] * 18)
    SF = (S[0] + f[0] * 34, S[1] + f[1] * 34 + 10)
    SB = (S[0] - f[0] * 40, S[1] - f[1] * 40 + 8)
    HF = (H[0] + f[0] * 26, H[1] + f[1] * 26)
    HB = (H[0] - f[0] * 26, H[1] - f[1] * 26)
    G = (S[0] + p["grip"][0], S[1] + p["grip"][1])
    sa = p["sword"]
    d = (math.cos(sa), math.sin(sa))
    two = p.get("arms", "two") == "two"
    G1 = (G[0] + d[0] * 13, G[1] + d[1] * 13)
    G2 = (G[0] - d[0] * 15, G[1] - d[1] * 15) if two else (S[0] + p["free"][0], S[1] + p["free"][1])
    gi, trim = P["gi"], P["gi_trim"]
    # back leg
    kB, aB = ik(HB, p["fB"], 86, 82, (1, -0.2))
    cel(m, limb_path(HB, kB, aB, 28, 22, 17), darker(gi, 0.85), lw=7, light=light)
    frog_foot(m, aB, darker(P["skin"], 0.85), light)
    # back arm
    eB, hB = ik(SB, G2, 78, 72, (-0.4, 1))
    cel(m, limb_path(SB, eB, hB, 20, 17, 14), darker(gi, 0.85), lw=7, light=light)
    frog_hand(m, hB, darker(P["skin"], 0.85), light)
    # torso (stocky barrel)
    tor = [(H[0] - f[0] * 66, H[1] - f[1] * 66 + 6), (H[0] + f[0] * 62, H[1] + f[1] * 62 + 6),
           (S[0] + f[0] * 70 - u[0] * 40, S[1] + f[1] * 70 - u[1] * 40),
           (S[0] + f[0] * 50, S[1] + f[1] * 50 + 6), (S[0] - f[0] * 54, S[1] - f[1] * 54 + 6),
           (S[0] - f[0] * 72 - u[0] * 50, S[1] - f[1] * 72 - u[1] * 50)]
    cel(m, lambda c: smooth_path(c, tor), gi, lw=7, light=light, shade=0.14, rim=hexc("ff3fb4"))
    # belly showing in V of the gi
    vee = [(S[0] - f[0] * 8, S[1] - f[1] * 8 + 4), (S[0] + f[0] * 40, S[1] + f[1] * 40 + 4),
           (H[0] + f[0] * 14 + u[0] * 46, H[1] + f[1] * 14 + u[1] * 46)]
    cel(m, lambda c: poly(c, vee), P["belly"], lw=5, light=light)
    m.move_to(*vee[0]); m.line_to(*vee[2]); m.line_to(*vee[1])
    m.set_source_rgb(*trim); m.set_line_width(9); m.stroke()
    bl = [(H[0] - f[0] * 66 + u[0] * 18, H[1] - f[1] * 66 + u[1] * 18 + 6),
          (H[0] + f[0] * 64 + u[0] * 18, H[1] + f[1] * 64 + u[1] * 18 + 6),
          (H[0] + f[0] * 66 + u[0] * 42, H[1] + f[1] * 66 + u[1] * 42 + 2),
          (H[0] - f[0] * 68 + u[0] * 42, H[1] - f[1] * 68 + u[1] * 42 + 2)]
    cel(m, lambda c: poly(c, bl), P["belt"], lw=5, light=light)
    # front leg
    kF, aF = ik(HF, p["fF"], 86, 82, (1, -0.2))
    cel(m, limb_path(HF, kF, aF, 29, 23, 18), gi, lw=7, light=light, rim=hexc("ff3fb4"))
    frog_foot(m, aF, P["skin"], light)
    # head
    hl = lean * 0.5 + p.get("head", 0)
    L.save(); L.translate(*C); L.rotate(hl)
    frog_head(L, p, t, glow, light)
    mouth_local = None
    if tongue is not None:
        # tongue target given in device coords of main ctx -> convert
        mx = m.get_matrix(); inv = cairo.Matrix(*mx); inv.invert()
        tgt = inv.transform_point(*tongue[0])
        mouth_local = draw_tongue(L, (90, 14), tgt, tongue[1])
        mouth_local = m.user_to_device(*mouth_local)
    L.restore()
    # sword + front arm
    draw_katana(L, G, sa, 255, P["blade"], p.get("blade", 1.0), glow=glow, hilt_col=hexc("2b1a3c"), curve=8)
    eF, hF = ik(SF, G1, 78, 72, (-0.3, 1))
    cel(m, limb_path(SF, eF, hF, 22, 18, 15), gi, lw=7, light=light)
    frog_hand(m, hF, P["skin"], light)
    L.restore()
    return dict(tongue_tip=mouth_local)


def tint_group(L, drawfn, tint, alpha):
    """Draw something into a group, tint it and composite translucently (afterimages)."""
    m = L.m
    m.push_group()
    drawfn(NullG(L))
    m.set_operator(cairo.OPERATOR_ATOP)
    m.set_source_rgba(*tint, 0.55)
    m.paint()
    m.set_operator(cairo.OPERATOR_OVER)
    m.pop_group_to_source()
    m.paint_with_alpha(alpha)


def silhouette(L, drawfn, col=(1, 1, 1)):
    m = L.m
    m.push_group()
    drawfn(NullG(L))
    pat = m.pop_group()
    m.set_source_rgb(*col)
    m.mask(pat)


def head_center(kind, p, x=0.0, y=0.0, s=None, facing=1):
    """World position of the head centre for framing close-ups."""
    H = p["hip"]; lean = p["lean"]
    u = (math.sin(lean), -math.cos(lean)); f = (math.cos(lean), math.sin(lean))
    if kind == "fox":
        s = s or 1.0
        S = (H[0] + u[0] * 160, H[1] + u[1] * 160)
        N = (S[0] + u[0] * 18, S[1] + u[1] * 18)
        C = (N[0] + u[0] * 52 + f[0] * 6, N[1] + u[1] * 52 + f[1] * 6)
    else:
        s = s or 1.15
        S = (H[0] + u[0] * 112, H[1] + u[1] * 112)
        C = (S[0] + u[0] * 58 + f[0] * 18, S[1] + u[1] * 58 + f[1] * 18)
    return (x + facing * s * C[0], y + s * C[1])


def grip_point(kind, p, x=0.0, y=0.0, s=None, facing=1, along=0.0):
    """World position of the grip (or a point `along` px down the blade from the grip)."""
    H = p["hip"]; lean = p["lean"]
    u = (math.sin(lean), -math.cos(lean))
    s = s or (1.0 if kind == "fox" else 1.15)
    L_ = 160 if kind == "fox" else 112
    S = (H[0] + u[0] * L_, H[1] + u[1] * L_)
    G = (S[0] + p["grip"][0], S[1] + p["grip"][1])
    a = p["sword"]
    G = (G[0] + math.cos(a) * along, G[1] + math.sin(a) * along)
    return (x + facing * s * G[0], y + s * G[1])


class GlowProxy(CtxPair):
    """Draws a character onto the low-res glow context (used to punch it out of the glow)."""

    def __init__(self, L):
        self.m = L.g
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
        self.g = cairo.Context(s)


def occlude_glow(L, drawfn):
    g = L.g
    g.push_group()
    drawfn(GlowProxy(L))
    pat = g.pop_group()
    g.save(); g.set_operator(cairo.OPERATOR_DEST_OUT); g.set_source_rgba(0, 0, 0, 0.92); g.mask(pat); g.restore()
