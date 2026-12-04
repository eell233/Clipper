"""Characters & props, all built from faceted polygons."""
import math
import random
from lowpoly import *

SUIT = (0.95, 0.95, 0.99)
PANEL = hexc('ff8a1c')
VISOR = (0.10, 0.10, 0.24)
DECAL = (0.45, 1.0, 0.86)
GLOVE = (0.90, 0.91, 0.96)
BOOT = (0.55, 0.58, 0.72)
SWEAT = (0.55, 0.85, 1.0)
COMP = (0.36, 0.40, 0.56)
COMP_EYE = (0.20, 0.92, 1.0)
RED = hexc('f0202e')
STONE = (0.56, 0.56, 0.62)
WOOD = hexc('e9b96a')
PAINT = hexc('d81420')

ZIP_DEFAULT = dict(x=500.0, y=1300.0, facing=1, sc=1.0, sx=1.0, sy=1.0, rot=0.0, pivot=(0.0, -110.0),
                   flip=0.0, armL=0.15, armR=0.15, armL_len=60.0, armR_len=60.0, legL=0.0, legR=0.0,
                   kneel=0.0, point=0.0, finger=0.45, eye_sc=1.0, lookx=0.2, looky=0.1, eye_mode='normal',
                   lid=0.0, mouth=0.0, mouth_mode='smile', sweat=0.0, ant=0.0, blink=0.0, bodyy=0.0,
                   squint=0.0, dizzy=0.0)

SHOULDER_R = (54.0, -128.0)
SHOULDER_L = (-54.0, -128.0)
ANT_TIP = (-20.0, -314.0)


def zip_state(**kw):
    d = dict(ZIP_DEFAULT)
    d.update(kw)
    return d


def zip_local_to_world(st, p):
    """map a local Zip point (unscaled) to world, ignoring flip."""
    f = st['facing']
    sc = st['sc']
    x = p[0] * f * sc * st['sx']
    y = p[1] * sc * st['sy']
    P = (st['pivot'][0] * f * sc, st['pivot'][1] * sc)
    r = st['rot']
    dx, dy = x - P[0], y - P[1]
    xr = dx * math.cos(r) - dy * math.sin(r) + P[0]
    yr = dx * math.sin(r) + dy * math.cos(r) + P[1]
    return (st['x'] + xr, st['y'] + yr)


def set_reach(st, side, target, finger=None):
    """IK-lite: aim arm at world target (glove centre), stretching length (cartoon)."""
    f = st['facing']
    sc = st['sc']
    sh = SHOULDER_R if side == 'R' else SHOULDER_L
    shw = (st['x'] + sh[0] * f * sc, st['y'] + (sh[1] + st['bodyy'] + 26 * st['kneel']) * sc)
    dx = (target[0] - shw[0]) * f / sc
    dy = (target[1] - shw[1]) / sc
    ang = math.atan2(dx, dy)
    ln = math.hypot(dx, dy)
    st['arm' + side] = ang
    st['arm' + side + '_len'] = ln
    if finger is not None:
        st['finger'] = finger
    return st


def blend_state(a, b, w):
    if w <= 0:
        return dict(a)
    if w >= 1:
        return dict(b)
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and k != 'facing':
            out[k] = va + (vb - va) * w
        elif isinstance(va, tuple):
            out[k] = lerp(va, vb, w)
        else:
            out[k] = vb if w > 0.5 else va
    return out


# ------------------------------------------------------------------ ZIP
def _limb(ctx, origin, ang, length, width, col, lw):
    ctx.save()
    ctx.translate(*origin)
    ctx.rotate(-ang)   # angle measured from straight down, + = forward (+x)
    facet_poly(ctx, rect_pts(-width / 2, 0, width / 2, length), col, lw=lw)
    ctx.restore()


def _glove(ctx, origin, ang, length, point, finger_ang, lw):
    ctx.save()
    ctx.translate(*origin)
    ctx.rotate(-ang)
    ctx.translate(0, length)
    ctx.rotate(ang)  # back to body frame for finger
    if point > 0.01:
        ctx.save()
        ctx.rotate(-finger_ang)
        fl = 30 * point
        facet_poly(ctx, [(-6.5, 0), (6.5, 0), (6.5, 14 + fl), (0, 18 + fl), (-6.5, 14 + fl)], GLOVE, lw=lw * 0.9)
        ctx.restore()
    facet_poly(ctx, ngon(0, 0, 17, 16, 6, 0.3), GLOVE, lw=lw)
    facet_poly(ctx, [(-6, -10), (2, -14), (8, -6), (0, -2)], GLOVE, lw=lw * 0.8)   # cuff
    ctx.restore()


def _eye(ctx, cx, cy, s, mode, lid, blink, squint):
    w, h = 8.5 * s, 11.5 * s
    pts = ngon(cx, cy, w, h, 6, PI / 6)
    if mode == 'x':
        for sgn in (-1, 1):
            ctx.save()
            ctx.translate(cx, cy)
            ctx.rotate(sgn * PI / 4)
            glow_poly(ctx, rect_pts(-11 * s, -3 * s, 11 * s, 3 * s), DECAL, 0.25, 1.5)
            ctx.restore()
        return
    if mode == 'happy' or squint > 0.6:   # ^ shape
        pts = [(cx - w * 1.2, cy + 3), (cx, cy - h * 0.7), (cx + w * 1.2, cy + 3), (cx + w * 1.2, cy + 8),
               (cx, cy - h * 0.7 + 6), (cx - w * 1.2, cy + 8)]
        glow_poly(ctx, pts, DECAL, 0.25, 1.4)
        return
    close = max(blink, lid)
    if close > 0.85:
        glow_poly(ctx, rect_pts(cx - w, cy - 2.5, cx + w, cy + 2.5), DECAL, 0.25, 1.5)
        return
    if close > 0.02:
        top = cy - h + 2 * h * close
        pts = [(x, max(y, top)) for x, y in pts]
    glow_poly(ctx, pts, DECAL, 0.28, 1.6)
    if mode in ('wide', 'normal', 'side'):
        # tiny dark pupil glint keeps the decal readable at 3x
        poly_fill(ctx, ngon(cx + 2.2 * s, cy - 3 * s, 2.2 * s, 2.6 * s, 6), (0.85, 1, 0.97))


def _mouth(ctx, cx, cy, mode, m, t):
    if mode == 'talk' or mode == 'scream' or mode == 'open':
        if mode == 'scream':
            m = max(m, 0.75)
        if mode == 'open':
            m = max(m, 0.9)
        h = 4 + 34 * m
        w = 14 + 8 * m
        pts = [(cx - w, cy - 3), (cx - w * 0.6, cy - 3 - h * 0.15), (cx + w * 0.6, cy - 3 - h * 0.15),
               (cx + w, cy - 3), (cx + w * 0.55, cy + h), (cx - w * 0.55, cy + h)]
        glow_poly(ctx, pts, DECAL, 0.25, 1.35)
        inner = [(cx + (x - cx) * 0.72, cy + (y - cy) * 0.72 + h * 0.05) for x, y in pts]
        poly_fill(ctx, inner, (0.03, 0.25, 0.28))
        return
    if mode == 'grin':
        w = 30 + 6 * m
        pts = [(cx - w, cy - 6), (cx + w, cy - 6), (cx + w * 0.8, cy + 8), (cx + w * 0.35, cy + 16),
               (cx - w * 0.35, cy + 16), (cx - w * 0.8, cy + 8)]
        glow_poly(ctx, pts, DECAL, 0.25, 1.3)
        poly_stroke(ctx, [(cx - w * 0.85, cy + 3), (cx + w * 0.85, cy + 3)], (0.05, 0.35, 0.35), 2.5, closed=False)
        for k in (-0.4, 0, 0.4):
            poly_stroke(ctx, [(cx + w * k, cy - 5), (cx + w * k, cy + 12)], (0.05, 0.35, 0.35), 2, closed=False)
        return
    if mode == 'o':
        glow_poly(ctx, ngon(cx, cy + 3, 5 + 2 * m, 6 + 2 * m, 6), DECAL, 0.3, 1.5)
        poly_fill(ctx, ngon(cx, cy + 3, 2.5, 3, 6), (0.03, 0.25, 0.28))
        return
    if mode == 'nervous':
        pts = []
        for i in range(7):
            x = cx - 18 + i * 6
            pts.append((x, cy + (3 if i % 2 else -3) + 1.5 * math.sin(TAU * 6 * t + i)))
        ctx.set_line_join(cairo.LINE_JOIN_MITER)
        poly_stroke(ctx, pts, DECAL, 9, 0.25, closed=False)
        poly_stroke(ctx, pts, DECAL, 4.5, closed=False)
        return
    if mode == 'flat':
        poly_stroke(ctx, [(cx - 14, cy), (cx + 14, cy)], DECAL, 9, 0.25, closed=False)
        poly_stroke(ctx, [(cx - 14, cy), (cx + 14, cy)], DECAL, 4.5, closed=False)
        return
    # smile
    pts = [(cx - 16, cy - 4), (cx - 9, cy + 3), (cx, cy + 5), (cx + 9, cy + 3), (cx + 16, cy - 4)]
    poly_stroke(ctx, pts, DECAL, 9, 0.25, closed=False)
    poly_stroke(ctx, pts, DECAL, 4.5, closed=False)


def draw_zip(ctx, st, t):
    lw = 3.5
    f = st['facing']
    sc = st['sc']
    ctx.save()
    ctx.translate(st['x'], st['y'])
    P = (st['pivot'][0] * f * sc, st['pivot'][1] * sc)
    ctx.translate(*P)
    ctx.rotate(st['rot'])
    ctx.translate(-P[0], -P[1])
    if st['flip']:
        ctx.translate(0, -110 * sc)
        ctx.rotate(PI * st['flip'])
        ctx.translate(0, 110 * sc)
    ctx.scale(f * sc * st['sx'], sc * st['sy'])

    by = st['bodyy'] + 26 * st['kneel']
    # legs (pivot at hips)
    leg_len = 50 - 20 * st['kneel']
    for side, ang in ((-1, st['legL']), (1, st['legR'])):
        a = ang + st['kneel'] * (0.9 if side > 0 else -0.5)
        ox, oy = side * 22, -50 + by * 0.6
        _limb(ctx, (ox, oy), a, leg_len, 30, SUIT, lw)
        ctx.save()
        ctx.translate(ox, oy)
        ctx.rotate(-a)
        ctx.translate(0, leg_len)
        ctx.rotate(a)
        facet_poly(ctx, [(-17, -6), (14, -6), (24, 4), (24, 12), (-17, 12)], BOOT, lw=lw)
        ctx.restore()

    ctx.save()
    ctx.translate(0, by)
    # back arm
    _limb(ctx, SHOULDER_L, st['armL'], st['armL_len'], 24, SUIT, lw)
    _glove(ctx, SHOULDER_L, st['armL'], st['armL_len'], 0, 0, lw)
    # body
    body = ngon(0, -108, 66, 60, 10, PI / 10)
    facet_poly(ctx, body, SUIT, lw=lw, center=(-8, -114))
    # belt
    facet_poly(ctx, [(-58, -80), (58, -80), (50, -66), (-50, -66)], (0.45, 0.48, 0.66), lw=2.5)
    # chest panel
    panel = [(-12, -134), (30, -134), (40, -112), (30, -90), (-12, -90), (-20, -112)]
    facet_poly(ctx, panel, PANEL, lw=2.5, center=(8, -116))
    for i, c in enumerate(((0.3, 1, 0.5), (1, 0.95, 0.3), (1, 0.3, 0.3))):
        on = 0.55 + 0.45 * per(t, 1.0, i * 2.1)
        poly_fill(ctx, rect_pts(-4 + i * 12, -118, 4 + i * 12, -110), mix((0.2, 0.1, 0.1), c, on))
    # neck ring
    facet_poly(ctx, [(-44, -168), (44, -168), (40, -154), (-40, -154)], (0.62, 0.64, 0.80), lw=2.5)
    # antenna (behind helmet top)
    ctx.save()
    ctx.translate(-20, -276)
    ctx.rotate(st['ant'])
    poly_stroke(ctx, [(0, 0), (0, -36)], INK, 6, closed=False)
    poly_stroke(ctx, [(0, 0), (0, -36)], (0.7, 0.72, 0.85), 3, closed=False)
    c = 8.5
    top = [(0, -36 - c * 1.6), (c, -36 - c * 1.1), (0, -36 - c * 0.6), (-c, -36 - c * 1.1)]
    left = [(-c, -36 - c * 1.1), (0, -36 - c * 0.6), (0, -36 + c * 0.4), (-c, -36 - c * 0.1)]
    right = [(c, -36 - c * 1.1), (0, -36 - c * 0.6), (0, -36 + c * 0.4), (c, -36 - c * 0.1)]
    L, M, D = tones(PANEL)
    for pts, col in ((top, L), (left, M), (right, D)):
        poly_fill(ctx, pts, col)
    poly_stroke(ctx, [(0, -36 - c * 1.6), (c, -36 - c * 1.1), (c, -36 - c * 0.1), (0, -36 + c * 0.4),
                      (-c, -36 - c * 0.1), (-c, -36 - c * 1.1)], INK, 2.2)
    ctx.restore()
    # helmet
    helm = ngon(0, -206, 74, 72, 12, PI / 12)
    facet_poly(ctx, helm, SUIT, lw=lw, center=(-10, -214))
    # visor
    vx, vy = 8, -204
    visor = [(vx - 56, vy - 8), (vx - 42, vy - 40), (vx + 44, vy - 40), (vx + 58, vy - 8), (vx + 46, vy + 32),
             (vx - 46, vy + 32)]
    facet_poly(ctx, visor, VISOR, lw=3, center=(vx - 6, vy - 10), ink=INK, split=0.2)
    # two-tone shine
    poly_fill(ctx, [(vx - 46, vy - 10), (vx - 36, vy - 34), (vx - 18, vy - 34), (vx - 36, vy - 4)], (0.45, 0.72, 1.0), 0.9)
    poly_fill(ctx, [(vx - 14, vy - 34), (vx - 4, vy - 34), (vx - 24, vy - 12)], (0.80, 0.93, 1.0), 0.9)
    # decals
    lx, ly = st['lookx'], st['looky']
    es = st['eye_sc']
    ex = vx + lx * 10
    ey = vy - 6 + ly * 7
    mode = st['eye_mode']
    if mode == 'side':
        ex = vx + 14
    _eye(ctx, ex - 22, ey, es, mode, st['lid'] if mode != 'side' else max(0.45, st['lid']), st['blink'], st['squint'])
    _eye(ctx, ex + 22, ey, es, mode, st['lid'] if mode != 'side' else max(0.45, st['lid']), st['blink'], st['squint'])
    _mouth(ctx, vx + lx * 5, vy + 18 + ly * 2, st['mouth_mode'], st['mouth'], t)
    if st['dizzy'] > 0:
        for i in range(3):
            a = TAU * (1.2 * t + i / 3)
            sx_, sy_ = math.cos(a) * 70, -300 + math.sin(a) * 16
            star = []
            for k in range(10):
                r = 13 if k % 2 == 0 else 5.5
                star.append((sx_ + r * math.cos(PI / 2 + k * PI / 5), sy_ - r * math.sin(PI / 2 + k * PI / 5)))
            ctx.save()
            facet_poly(ctx, star, (1.0, 0.88, 0.25), lw=2, alpha=min(1, st['dizzy']))
            ctx.restore()
    # front arm
    _limb(ctx, SHOULDER_R, st['armR'], st['armR_len'], 24, SUIT, lw)
    _glove(ctx, SHOULDER_R, st['armR'], st['armR_len'], st['point'], st['finger'], lw)
    # sweat drops
    if st['sweat'] > 0.01:
        for i, (sx_, sy_) in enumerate(((66, -250), (-68, -230), (58, -170))):
            ph = (t * 1.0 + i * 0.37) % 1.0
            yy = sy_ + 46 * ph * ph
            a = st['sweat'] * (1 - ph) ** 0.5
            s = 1.0 + 0.2 * i
            drop = [(sx_, yy - 15 * s), (sx_ + 8 * s, yy), (sx_ + 5 * s, yy + 7 * s), (sx_, yy + 9 * s),
                    (sx_ - 5 * s, yy + 7 * s), (sx_ - 8 * s, yy)]
            facet_poly(ctx, drop, SWEAT, lw=2.2, alpha=a)
            poly_fill(ctx, [(sx_ - 3 * s, yy - 2 * s), (sx_ - 1 * s, yy - 8 * s), (sx_ + 0.5 * s, yy - 1 * s)], (1, 1, 1), a)
    ctx.restore()
    ctx.restore()


# ------------------------------------------------------------------ SHIP COMPUTER
def draw_comp(ctx, cs, t):
    S = 58
    lw = 3.5
    ctx.save()
    ctx.translate(cs['x'], cs['y'])
    ctx.rotate(cs.get('rot', 0.0))
    ctx.scale(cs.get('sc', 1.0) * cs.get('sx', 1.0), cs.get('sc', 1.0) * cs.get('sy', 1.0))
    # thruster flicker (integer Hz -> loops)
    fl = 0.75 + 0.25 * per(t, 12.0) * per(t, 7.0, 0.5)
    poly_fill(ctx, [(-16, S + 6), (16, S + 6), (0, S + 34 * fl)], (1.0, 0.55, 0.15), 0.9)
    poly_fill(ctx, [(-8, S + 6), (8, S + 6), (0, S + 20 * fl)], (1.0, 0.95, 0.5))
    d = 18
    L, M, D = tones(COMP)
    top = [(-S, -S), (-S + d, -S - d), (S + d, -S - d), (S, -S)]
    side = [(S, -S), (S + d, -S - d), (S + d, S - d), (S, S)]
    poly_fill(ctx, top, L)
    poly_fill(ctx, side, D)
    front = rect_pts(-S, -S, S, S)
    facet_poly(ctx, front, COMP, lw=lw, center=(-6, -6), ink=INK)
    poly_stroke(ctx, [(-S, -S), (-S + d, -S - d), (S + d, -S - d), (S + d, S - d), (S, S)], INK, lw, closed=False)
    poly_stroke(ctx, [(S, -S), (S + d, -S - d)], INK, 2.5, closed=False)
    # bevel facets
    poly_fill(ctx, [(-S, -S), (S, -S), (S - 12, -S + 12), (-S + 12, -S + 12)], mix(L, (1, 1, 1), 0.2), 0.5)
    # antenna fin
    poly_fill(ctx, [(-10 + d / 2, -S - d / 2), (0 + d / 2, -S - d / 2 - 26), (8 + d / 2, -S - d / 2)], D)
    poly_stroke(ctx, [(-10 + d / 2, -S - d / 2), (0 + d / 2, -S - d / 2 - 26), (8 + d / 2, -S - d / 2)], INK, 2.5)
    # eye
    talk = cs.get('talk', 0.0)
    socket = ngon(0, -6, 34, 32, 8, PI / 8)
    facet_poly(ctx, socket, (0.10, 0.10, 0.20), lw=3, ink=INK)
    eye_c = mix(COMP_EYE, (0.85, 1, 1), 0.5 * talk)
    lx, ly = cs.get('lookx', 0.0), cs.get('looky', 0.0)
    iris = ngon(lx * 7, -6 + ly * 6, 23 * cs.get('eye_sc', 1.0), 23 * cs.get('eye_sc', 1.0), 8, PI / 8)
    glow_poly(ctx, iris, eye_c, 0.3 + 0.3 * talk, 1.5)
    poly_fill(ctx, ngon(lx * 11, -6 + ly * 9, 9, 9, 6), (0.05, 0.15, 0.25))
    poly_fill(ctx, ngon(lx * 7 - 8, -14 + ly * 6, 4, 4, 6), (1, 1, 1), 0.9)
    lid = cs.get('lid', 0.45)
    if lid > 0.01:
        ly0 = -38 + 62 * lid
        poly_fill(ctx, [(-36, -40), (36, -40), (36, ly0 + 4), (-36, ly0 - 2)], mix(COMP, SHADOW, 0.15))
        poly_stroke(ctx, [(-34, ly0 - 2), (34, ly0 + 4)], INK, 3.5, closed=False)
    # speaker grille = "mouth", driven by voice loudness
    for i in range(5):
        h = 3 + 16 * talk * (0.6 + 0.4 * math.sin(i * 1.7 + t * 31))
        x0 = -24 + i * 12
        poly_fill(ctx, rect_pts(x0, 42 - h / 2, x0 + 7, 42 + h / 2), mix((0.15, 0.2, 0.3), COMP_EYE, 0.3 + 0.7 * talk))
    ctx.restore()
    # grab beam
    g = cs.get('grab')
    if g is not None:
        bx, by = cs['x'], cs['y'] + 58 * cs.get('sc', 1.0)
        poly_fill(ctx, [(bx - 14, by), (bx + 14, by), (g[0] + 9, g[1]), (g[0] - 9, g[1])], COMP_EYE, 0.35)
        poly_stroke(ctx, [(bx, by), (g[0], g[1])], (0.8, 1, 1), 3, 0.8, closed=False)
        facet_poly(ctx, [(g[0] - 12, g[1] - 4), (g[0] + 12, g[1] - 4), (g[0] + 7, g[1] + 8), (g[0] - 7, g[1] + 8)],
                   (0.55, 0.6, 0.75), lw=2.5)


# ------------------------------------------------------------------ BUTTON + PEDESTAL
_rs = random.Random(3)
STONE_FACETS = []
for i in range(9):
    STONE_FACETS.append(_rs.uniform(-0.12, 0.12))


def draw_button(ctx, x, yg, press=0.0, t=0.0, sc=1.0, sy=1.0, glow=1.0):
    lw = 3.5
    ctx.save()
    ctx.translate(x, yg)
    ctx.scale(sc, sc * sy)
    pulse = 0.75 + 0.25 * per(t, 1.0)
    for k, a in ((2.6, 0.07), (2.0, 0.10), (1.5, 0.15)):
        poly_fill(ctx, ngon(0, -110, 50 * k, 34 * k, 12), (1.0, 0.25, 0.25), a * pulse * glow)
    # pedestal (gray stone, faceted)
    ped = [(-76, 0), (76, 0), (62, -66), (-62, -66)]
    facet_poly(ctx, ped, STONE, lw=lw, center=(-14, -54))
    L, M, D = tones(STONE)
    poly_fill(ctx, [(-62, -66), (-20, -42), (-40, 0), (-76, 0)], mix(L, M, 0.4))
    poly_fill(ctx, [(62, -66), (30, -36), (48, 0), (76, 0)], D)
    poly_fill(ctx, [(-20, -42), (30, -36), (10, -14)], mix(M, D, 0.3))
    poly_stroke(ctx, [(-10, -66), (-4, -50), (-14, -36)], mix(D, INK, 0.5), 2.5, closed=False)
    poly_stroke(ctx, [(40, -22), (52, -12)], mix(D, INK, 0.5), 2.5, closed=False)
    poly_stroke(ctx, ped, INK, lw)
    slab = [(-72, -66), (72, -66), (66, -82), (-66, -82)]
    facet_poly(ctx, slab, mix(STONE, (1, 1, 1), 0.1), lw=lw)
    # rim
    facet_poly(ctx, [(-54, -82), (54, -82), (48, -96), (-48, -96)], (0.35, 0.36, 0.44), lw=lw)
    # dome (squashes when pressed)
    h = 36 * (1 - 0.55 * press)
    dome = [(-46, -94)]
    for i in range(1, 6):
        a = PI * i / 6
        dome.append((-46 * math.cos(a), -94 - h * math.sin(a)))
    dome.append((46, -94))
    facet_poly(ctx, dome, RED, lw=lw, center=(-8, -94 - h * 0.35), split=0.15)
    # gloss
    poly_fill(ctx, [(-34, -100), (-26, -94 - h * 0.78), (-12, -94 - h * 0.92), (-22, -98)], (1, 1, 1), 0.85)
    poly_fill(ctx, [(-6, -94 - h * 0.95), (6, -94 - h * 0.97), (-2, -94 - h * 0.82)], (1, 0.85, 0.85), 0.9)
    ctx.restore()


def draw_sign(ctx, x, y, rot, t, text=("DO NOT", "PRESS"), sc=1.0, post_to=None):
    """board centred at (x,y); swings about the post top."""
    lw = 3.5
    ctx.save()
    if post_to is not None:
        facet_poly(ctx, rect_pts(x - 9 * sc, y, x + 9 * sc, post_to), hexc('8a5a2b'), lw=lw)
    ctx.translate(x, y - 70 * sc)
    ctx.rotate(rot)
    ctx.translate(0, 70 * sc)
    ctx.scale(sc, sc)
    W, H = 150, 72
    board = [(-W, -H), (W - 6, -H - 4), (W, H - 4), (-W + 4, H)]
    facet_poly(ctx, board, WOOD, lw=lw, center=(-30, -20), split=0.1)
    L, M, D = tones(WOOD)
    # plank seams + facets
    poly_fill(ctx, [(-W, -H), (-40, -H - 1), (-W + 2, 0)], L, 0.8)
    poly_fill(ctx, [(W, H - 4), (60, H - 2), (W - 3, 10)], D, 0.8)
    poly_stroke(ctx, [(-W + 2, -2), (W - 3, -6)], mix(D, INK, 0.3), 2.5, closed=False)
    for nx_, ny_ in ((-W + 16, -H + 14), (W - 20, -H + 12), (-W + 18, H - 14), (W - 18, H - 16)):
        poly_fill(ctx, ngon(nx_, ny_, 4, 4, 6), (0.35, 0.3, 0.3))
    # hand-painted letters
    rr = random.Random(11)
    for li, line in enumerate(text):
        size = 58 if len(line) <= 6 else 46
        set_font(ctx, size)
        total = ctx.text_extents(line).x_advance * 1.04
        cx = -total / 2
        yy = -18 + li * 62 if len(text) == 2 else 12
        for ch in line:
            adv = ctx.text_extents(ch).x_advance * 1.04
            ctx.save()
            ctx.translate(cx + adv / 2, yy + rr.uniform(-3, 3))
            ctx.rotate(rr.uniform(-0.09, 0.09))
            ctx.move_to(-adv / 2, size * 0.36)
            ctx.text_path(ch)
            ctx.set_source_rgb(*PAINT)
            ctx.fill()
            if ch not in ' ' and rr.random() < 0.35:   # paint drip
                dx = rr.uniform(-adv * 0.2, adv * 0.2)
                poly_fill(ctx, [(dx - 3, size * 0.3), (dx + 3, size * 0.3), (dx, size * 0.3 + rr.uniform(8, 16))], PAINT)
            ctx.restore()
            cx += adv
    ctx.restore()


# ------------------------------------------------------------------ ROCKET / ROCKS / CRYSTALS
def draw_rocket(ctx, x, y, t, rot=0.0, lift=0.0):
    lw = 3.5
    ctx.save()
    ctx.translate(x, y - lift)
    ctx.translate(0, -170)
    ctx.rotate(rot)
    ctx.translate(0, 170)
    # fins
    facet_poly(ctx, [(-62, -110), (-108, -10), (-100, 4), (-58, -30)], RED, lw=lw)
    facet_poly(ctx, [(62, -110), (108, -10), (100, 4), (58, -30)], RED, lw=lw)
    # body
    body = [(-62, -20), (-70, -150), (-58, -260), (0, -300), (58, -260), (70, -150), (62, -20)]
    facet_poly(ctx, body, SUIT, lw=lw, center=(-14, -160))
    # nose
    facet_poly(ctx, [(-58, -260), (0, -370), (58, -260), (0, -296)], RED, lw=lw, center=(-6, -300))
    # stripe
    facet_poly(ctx, [(-68, -120), (68, -120), (68, -96), (-68, -96)], PANEL, lw=2.5)
    # window
    facet_poly(ctx, ngon(0, -190, 32, 32, 8, PI / 8), (0.55, 0.58, 0.74), lw=lw)
    facet_poly(ctx, ngon(0, -190, 22, 22, 8, PI / 8), (0.2, 0.55, 0.95), lw=2.5, split=0.15)
    poly_fill(ctx, [(-14, -196), (-8, -206), (0, -204), (-10, -190)], (1, 1, 1), 0.85)
    # nozzle
    facet_poly(ctx, [(-34, -20), (34, -20), (44, 0), (-44, 0)], (0.4, 0.42, 0.55), lw=lw)
    ctx.restore()


def make_rock(seed, r):
    rr = random.Random(seed)
    n = rr.randint(6, 8)
    pts = []
    for i in range(n):
        a = PI + PI * i / (n - 1)
        rad = r * rr.uniform(0.75, 1.1)
        pts.append((rad * math.cos(a) * 1.25, min(0, rad * math.sin(a))))
    return pts


def draw_rock(ctx, pts, x, y, col, rot=0.0, lift=0.0):
    ctx.save()
    ctx.translate(x, y - lift)
    ctx.rotate(rot)
    facet_poly(ctx, pts, col, lw=3.2, center=(-8, -min(-p[1] for p in pts) * 0.0 - 20))
    ctx.restore()


def draw_crystal(ctx, x, y, h, w, col, lean=0.0):
    L, M, D = tones(col)
    top = (x + lean * h, y - h)
    left = [(x - w, y), top, (x - w * 0.2, y - h * 0.25)]
    right = [(x + w, y), top, (x - w * 0.2, y - h * 0.25)]
    mid = [(x - w, y), (x - w * 0.2, y - h * 0.25), (x + w, y)]
    poly_fill(ctx, left, L)
    poly_fill(ctx, right, D)
    poly_fill(ctx, mid, M)
    poly_stroke(ctx, [(x - w, y), top, (x + w, y)], mix(col, INK, 0.7), 3, closed=False)
    poly_stroke(ctx, [top, (x - w * 0.2, y - h * 0.25)], mix(col, INK, 0.4), 2, closed=False)
