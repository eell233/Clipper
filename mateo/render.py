"""Mateo's Space Dream - procedural blocky 2D animation rendered with pycairo.

Usage: python3 render.py preview T1 T2 ...   -> writes preview_T.png
       python3 render.py video               -> renders video_silent.mp4
"""
import cairo, math, random, json, subprocess, sys, os
from multiprocessing import Pool

W, H, FPS = 1080, 1920, 30
OLD_DUR = 58.0  # length of the scene timeline the animation was authored on
_TIMING = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'timing.json')))
DUR = _TIMING['dur']
NF = int(round(DUR * FPS))
_ANCH = _TIMING['anchors']  # [new_t, old_t] pairs, increasing


def warp(T):
    """Map output time (new narration) to authored scene time."""
    for i in range(len(_ANCH) - 1):
        (n0, o0), (n1, o1) = _ANCH[i], _ANCH[i + 1]
        if T <= n1:
            return o0 + (o1 - o0) * (T - n0) / max(n1 - n0, 1e-6)
    return _ANCH[-1][1]
pi = math.pi
sin, cos = math.sin, math.cos


def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


OUT = rgb('1B1A2B')
SKIN = rgb('E3A876'); HAIR = rgb('4B2A14'); RED = rgb('E8413B'); YEL = rgb('FFD23F')
BLUE = rgb('3A6FD8'); JEANS = rgb('2D4E9E'); SHOE = rgb('2B2B3A'); WHITE = rgb('F4F6FA')
GREY = rgb('A9B1C2'); ORANGE = rgb('F28C28'); GOLD = rgb('F7C531'); PINK = rgb('F28FA0')


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x); return x * x * (3 - 2 * x)


def back(x):  # overshoot ease-out
    x = clamp(x); s = 1.9
    x -= 1; return x * x * ((s + 1) * x + s) + 1


def lerp(a, b, x):
    return a + (b - a) * x


def shade(col, f):
    return tuple(clamp(v * f) for v in col)


def mix(a, b, x):
    return tuple(lerp(a[i], b[i], x) for i in range(3))


# ---------------------------------------------------------------- primitives
def box(c, x, y, w, h, col, oc=OUT, lw=4, sh=0.0, alpha=1.0):
    c.rectangle(x, y, w, h)
    c.set_source_rgba(*col, alpha); c.fill()
    if sh:
        c.rectangle(x, y + h * (1 - sh), w, h * sh)
        c.set_source_rgba(*shade(col, 0.82), alpha); c.fill()
        c.rectangle(x, y, w, min(h * 0.12, 10))
        c.set_source_rgba(*shade(col, 1.12), alpha); c.fill()
    if oc:
        c.rectangle(x, y, w, h); c.set_source_rgba(*oc, alpha); c.set_line_width(lw)
        c.set_line_join(cairo.LINE_JOIN_MITER); c.stroke()


def poly(c, pts, col, oc=OUT, lw=4, alpha=1.0):
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()
    c.set_source_rgba(*col, alpha)
    if oc:
        c.fill_preserve(); c.set_source_rgba(*oc, alpha); c.set_line_width(lw)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    else:
        c.fill()


def star_pts(x, y, r, rot=-pi / 2, inner=0.45):
    return [(x + (r if i % 2 == 0 else r * inner) * cos(rot + i * pi / 5),
             y + (r if i % 2 == 0 else r * inner) * sin(rot + i * pi / 5)) for i in range(10)]


def star(c, x, y, r, col=YEL, oc=OUT, lw=3, rot=-pi / 2, alpha=1.0):
    poly(c, star_pts(x, y, r, rot), col, oc, lw, alpha)


def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, pi / 2)
    c.arc(x + r, y + h - r, r, pi / 2, pi); c.arc(x + r, y + r, r, pi, 1.5 * pi)
    c.close_path()


def vdisc(c, cx, cy, r, cell, colfn):
    n = int(r / cell) + 1
    for gy in range(-n, n + 1):
        for gx in range(-n, n + 1):
            px, py = gx * cell, gy * cell
            if px * px + py * py <= r * r:
                c.rectangle(cx + px - cell / 2, cy + py - cell / 2, cell + 0.8, cell + 0.8)
                c.set_source_rgb(*colfn(px / r, py / r)); c.fill()


def fill_bg(c, col):
    c.rectangle(-2000, -2000, W + 4000, H + 4000); c.set_source_rgb(*col); c.fill()


def vgrad(c, x, y, w, h, top, bot):
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot)
    c.rectangle(x, y, w, h); c.set_source(g); c.fill()


def cam(c, zoom=1.0, cx=W / 2, cy=H / 2, rot=0.0, sx=0.0, sy=0.0):
    c.translate(W / 2 + sx, H / 2 + sy); c.scale(zoom, zoom); c.rotate(rot); c.translate(-cx, -cy)


rnd = random.Random(42)
STARS = [(rnd.uniform(-600, 1700), rnd.uniform(-900, 2800), rnd.uniform(2, 7), rnd.uniform(0, 6.28), rnd.uniform(1.5, 4))
         for _ in range(420)]


def starfield(c, t, x0, y0, w, h, scroll=0.0, streak=0.0, density=1.0):
    for i, (sx, sy, sz, ph, sp) in enumerate(STARS):
        if i > len(STARS) * density:
            break
        x = x0 + (sx % w)
        y = y0 + ((sy + scroll * (0.5 + sz / 7)) % h)
        tw = 0.55 + 0.45 * sin(t * sp + ph)
        c.set_source_rgba(1, 1, 0.92, tw)
        if streak > 0:
            c.rectangle(x - sz / 2, y - streak * sz, sz, streak * sz * 2 + sz)
        else:
            c.rectangle(x - sz / 2, y - sz / 2, sz, sz)
        c.fill()


# ---------------------------------------------------------------- characters
MATEO = dict(skin=SKIN, hair=HAIR, shirt=RED, pants=BLUE, shoe=SHOE, hairstyle='mateo', emblem=True, glasses=False, chub=1.0)
MATEO_V2 = dict(skin=rgb('7A4A2E'), hair=rgb('17100C'), shirt=rgb('F2652E'), pants=rgb('2E5AA8'), shoe=rgb('F2F2F2'),
                hairstyle='buzz', emblem=False, glasses=False, chub=1.0, stripes=rgb('B8321E'), blush=rgb('C9604A'))
MATEO = MATEO_V2
TEACHER = dict(skin=rgb('C98B5E'), hair=rgb('8E3B1E'), shirt=rgb('3FAE6A'), pants=rgb('4A4E69'), shoe=SHOE,
               hairstyle='bun', emblem=False, glasses=True)


def draw_head(c, cx, cy, Hs, face, look, helmet=False, t=0.0):
    """Head centred at cx,cy (local units), side Hs."""
    h2 = Hs / 2
    sk = look['skin']
    box(c, cx - h2, cy - h2, Hs, Hs, sk, lw=4, sh=0.12)
    hair = look['hair']
    if look['hairstyle'] == 'mateo':
        box(c, cx - h2 - 6, cy - h2 - 14, Hs + 12, Hs * 0.30, hair, lw=4)
        # fringe blocks (signature swoop to the right)
        box(c, cx - h2 - 6, cy - h2 + Hs * 0.16, Hs * 0.42, Hs * 0.16, hair, oc=None)
        box(c, cx - h2 + Hs * 0.36, cy - h2 + Hs * 0.16, Hs * 0.30, Hs * 0.09, hair, oc=None)
        box(c, cx - h2 - 6, cy - h2 + Hs * 0.16, Hs * 0.13, Hs * 0.36, hair, oc=None)
        box(c, cx + h2 - Hs * 0.07, cy - h2 + Hs * 0.16, Hs * 0.13, Hs * 0.22, hair, oc=None)
        # little tuft on top
        box(c, cx - Hs * 0.05, cy - h2 - 30, Hs * 0.18, 18, hair, lw=4)
    elif look['hairstyle'] == 'buzz':
        box(c, cx - h2 - 4, cy - h2 - 10, Hs + 8, Hs * 0.24, hair, lw=4)
        box(c, cx - h2 - 4, cy - h2 + Hs * 0.12, Hs * 0.10, Hs * 0.22, hair, oc=None)
        box(c, cx + h2 - Hs * 0.06, cy - h2 + Hs * 0.12, Hs * 0.10, Hs * 0.22, hair, oc=None)
        for k in range(6):
            box(c, cx - h2 + 8 + k * Hs * 0.16, cy - h2 + Hs * 0.10, Hs * 0.08, 6, hair, oc=None)
        box(c, cx - h2 + 10, cy - h2 - 4, Hs * 0.35, 6, (1, 1, 1), oc=None, alpha=0.15)
    elif look['hairstyle'] == 'bun':
        box(c, cx - Hs * 0.18, cy - h2 - 52, Hs * 0.36, 42, hair, lw=4)
        box(c, cx - h2 - 8, cy - h2 - 12, Hs + 16, Hs * 0.26, hair, lw=4)
        box(c, cx - h2 - 8, cy - h2 + Hs * 0.1, Hs * 0.16, Hs * 0.55, hair, oc=None)
        box(c, cx + h2 - Hs * 0.08, cy - h2 + Hs * 0.1, Hs * 0.16, Hs * 0.55, hair, oc=None)
    f = face or {}
    lx, ly = f.get('look', (0, 0))
    blink = f.get('blink', False)
    ey = cy + Hs * 0.04
    for sd in (-1, 1):
        ex = cx + sd * Hs * 0.2
        if blink:
            box(c, ex - 13, ey + 4, 26, 6, OUT, oc=None)
        else:
            sc = f.get('eyescale', 1.0)
            box(c, ex - 13 * sc, ey - 15 * sc, 26 * sc, 30 * sc, (1, 1, 1), lw=3)
            box(c, ex - 8 * sc + lx * 5, ey - 10 * sc + ly * 6, 16 * sc, 20 * sc, OUT, oc=None)
            box(c, ex - 5 * sc + lx * 5, ey - 8 * sc + ly * 6, 6, 6, (1, 1, 1), oc=None)
    br = f.get('brows')
    if br:
        c.set_source_rgb(*OUT); c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_SQUARE)
        for sd in (-1, 1):
            ex = cx + sd * Hs * 0.2
            if br == 'worried':
                c.move_to(ex - sd * 14, ey - 22); c.line_to(ex + sd * 14, ey - 30)
            elif br == 'angry':
                c.move_to(ex - sd * 14, ey - 18); c.line_to(ex + sd * 14, ey - 28)
            else:  # raised
                c.move_to(ex - 14, ey - 32); c.line_to(ex + 14, ey - 32)
            c.stroke()
    if look.get('glasses'):
        c.set_source_rgb(*OUT); c.set_line_width(5)
        for sd in (-1, 1):
            c.rectangle(cx + sd * Hs * 0.2 - 20, ey - 20, 40, 38)
        c.move_to(cx - Hs * 0.2 + 20, ey - 4); c.line_to(cx + Hs * 0.2 - 20, ey - 4); c.stroke()
    # cheeks
    for sd in (-1, 1):
        cw_ = 18 + 10 * look.get('chub', 0); chh = 9 + 6 * look.get('chub', 0)
        c.rectangle(cx + sd * Hs * 0.33 - cw_ / 2, ey + 18, cw_, chh); c.set_source_rgba(*look.get('blush', PINK), 0.8); c.fill()
    if look.get('chub'):
        box(c, cx - Hs * 0.3, cy + h2 - 4, Hs * 0.6, 12, shade(sk, 0.9), lw=3)
    m = f.get('mouth', 'smile')
    my = cy + Hs * 0.3
    if m == 'talk':
        m = 'open' if int(t * 9) % 2 == 0 else 'smile'
    if m == 'smile':
        c.set_source_rgb(*OUT); c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(cx - 20, my - 5); c.line_to(cx - 12, my + 4); c.line_to(cx + 12, my + 4); c.line_to(cx + 20, my - 5)
        c.stroke()
    elif m == 'grin':
        poly(c, [(cx - 26, my - 8), (cx + 26, my - 8), (cx + 18, my + 12), (cx - 18, my + 12)], OUT, lw=3)
        box(c, cx - 20, my - 8, 40, 7, (1, 1, 1), oc=None)
    elif m == 'open':
        box(c, cx - 11, my - 6, 22, 16, OUT, oc=None)
        box(c, cx - 7, my + 4, 14, 5, RED, oc=None)
    elif m == 'o':
        box(c, cx - 7, my - 4, 14, 12, OUT, oc=None)
    elif m == 'scream':
        box(c, cx - 22, my - 14, 44, 34, OUT, oc=None)
        box(c, cx - 14, my + 8, 28, 10, RED, oc=None)
        box(c, cx - 18, my - 14, 36, 6, (1, 1, 1), oc=None)
    elif m == 'flat':
        box(c, cx - 18, my, 36, 6, OUT, oc=None)
    if helmet:
        hw = Hs + 54
        rrect(c, cx - hw / 2, cy - hw / 2 - 6, hw, hw + 4, 28)
        c.set_source_rgba(0.65, 0.85, 1.0, 0.28); c.fill_preserve()
        c.set_source_rgb(*WHITE); c.set_line_width(12); c.stroke_preserve()
        c.set_source_rgb(*OUT); c.set_line_width(3); c.stroke()
        c.set_source_rgba(1, 1, 1, 0.65)
        c.rectangle(cx - hw / 2 + 16, cy - hw / 2 + 12, 12, 46); c.fill()
        c.rectangle(cx - hw / 2 + 34, cy - hw / 2 + 12, 8, 20); c.fill()


def person(c, x, y, s, age=0.0, outfit='kid', pose=None, face=None, helmet=False, flip=1, t=0.0, look=MATEO,
           hold=None):
    ch_ = look.get('chub', 0.0)
    p = dict(la=0.12 + 0.14 * ch_, ra=-0.12 - 0.14 * ch_, ll=0.0, rl=0.0, tilt=0.0, ht=0.0, bob=0.0, sq=1.0)
    if pose:
        p.update(pose)
    lg = (62 + 58 * age) * (1 - 0.12 * ch_); lw_ = 46 + 14 * ch_
    th = 100 + 40 * age; tw = 132 - 6 * age + 44 * ch_
    al = 86 + 42 * age; aw = 38 + 10 * ch_
    Hs = 118 - 6 * age
    lk = dict(look)
    if outfit == 'suit':
        shirt, pants, sleeve, hand, shoe = WHITE, WHITE, WHITE, GREY, GREY
    elif outfit == 'train':
        shirt, pants, sleeve, hand, shoe = ORANGE, ORANGE, ORANGE, lk['skin'], SHOE
    else:
        shirt, pants, sleeve, hand, shoe = lk['shirt'], lk['pants'], lk['shirt'], lk['skin'], lk['shoe']
    c.save()
    c.translate(x, y); c.scale(s * flip, s * p['sq']); c.rotate(p['tilt'])
    c.translate(0, p['bob'])
    hip = -lg
    # legs
    for sd, rot in ((-1, p['ll']), (1, p['rl'])):
        c.save(); c.translate(sd * max(lw_ / 2 + 1, tw * 0.21), hip); c.rotate(rot)
        box(c, -lw_ / 2, -6, lw_, lg + 6, pants, lw=4, sh=0.1)
        box(c, -lw_ / 2 - 2, lg - 18, lw_ + 6, 20, shoe, lw=4)
        if shoe == lk.get('shoe') and lk.get('hairstyle') == 'buzz':
            box(c, -lw_ / 2 + 4, lg - 12, lw_ * 0.5, 5, RED, oc=None)
        c.restore()
    # torso
    ty = hip - th
    box(c, -tw / 2, ty, tw, th, shirt, lw=4, sh=0.14)
    if ch_:
        bw = 16 * ch_
        box(c, -tw / 2 - bw, ty + th * 0.40, tw + 2 * bw, th * 0.47, shirt, lw=4, sh=0.22)
        box(c, -tw / 2 - bw * 0.5, ty + th * 0.30, tw + bw, th * 0.12, shirt, oc=None)
        box(c, -tw * 0.30, ty + th * 0.58, tw * 0.6, th * 0.06, shade(shirt, 1.12), oc=None)
    if lk.get('stripes') and outfit == 'kid':
        bw = 16 * ch_
        y = ty + 12
        while y < hip - th * 0.14 - 4:
            inb = ch_ and ty + th * 0.40 <= y <= ty + th * 0.87
            ww = tw + 2 * bw if inb else tw
            box(c, -ww / 2 + 2, y, ww - 4, 9, lk['stripes'], oc=None)
            y += 24
        c.rectangle(-tw / 2, ty, tw, th); c.set_source_rgb(*OUT); c.set_line_width(4); c.stroke()
        if ch_:
            c.rectangle(-tw / 2 - bw, ty + th * 0.40, tw + 2 * bw, th * 0.47); c.stroke()
    box(c, -tw / 2, hip - th * 0.14, tw, th * 0.14 + 2, pants, lw=4)
    if outfit == 'suit':
        box(c, -tw * 0.28, ty + th * 0.30, tw * 0.56, th * 0.28, GREY, lw=3)
        for i, col in enumerate((RED, YEL, BLUE)):
            box(c, -tw * 0.2 + i * tw * 0.14, ty + th * 0.38, tw * 0.1, th * 0.1, col, lw=2)
        star(c, -tw * 0.30, ty + th * 0.16, 12, RED, lw=2)
        box(c, -tw / 2, ty + th * 0.68, tw, 10, RED, oc=None)
    elif outfit == 'train':
        star(c, -tw * 0.22, ty + th * 0.3, 15, YEL, lw=2)
        box(c, -4, ty + 6, 8, th * 0.7, shade(ORANGE, 0.8), oc=None)
    elif lk.get('emblem'):
        star(c, 0, ty + th * 0.42, 22, YEL, lw=3)
    # arms
    for sd, rot in ((-1, p['la']), (1, p['ra'])):
        c.save(); c.translate(sd * (tw / 2 + aw / 2 - 3), ty + 14); c.rotate(rot)
        sl = al * (0.45 if outfit == 'kid' else 0.82)
        box(c, -aw / 2, -10, aw, al + 10, hand, lw=4)
        box(c, -aw / 2, -10, aw, sl + 10, sleeve, lw=4, sh=0.1)
        if lk.get('stripes') and outfit == 'kid':
            for k in range(int((sl + 4) // 24)):
                box(c, -aw / 2 + 2, 2 + k * 24, aw - 4, 9, lk['stripes'], oc=None)
            c.rectangle(-aw / 2, -10, aw, sl + 10); c.set_source_rgb(*OUT); c.set_line_width(4); c.stroke()
        box(c, -aw / 2 - 3, al - 22, aw + 6, 26, hand, lw=4)
        if hold and ((hold[0] == 'L' and sd == -1) or (hold[0] == 'R' and sd == 1)):
            hold[1](c, 0, al)
        c.restore()
    # head
    if outfit == 'suit':
        box(c, -Hs * 0.42, ty - 18, Hs * 0.84, 22, GREY, lw=3)
    c.save(); c.translate(0, ty); c.rotate(p['ht'])
    draw_head(c, 0, -Hs / 2 + 2, Hs, face, lk, helmet=helmet, t=t)
    c.restore()
    c.restore()


def walk_pose(ph, amp=0.55, arm=0.6, run=False):
    s_ = sin(ph)
    return dict(ll=amp * s_, rl=-amp * s_, la=0.1 - arm * s_, ra=-0.1 - arm * s_,
                bob=-abs(cos(ph)) * (14 if run else 7), tilt=(-0.12 if run else 0))


def blink_at(t, off=0.0, per=3.3):
    return ((t + off) % per) < 0.13


# ---------------------------------------------------------------- props
def toy_rocket(c, x, y, s=1.0, ang=0.0):
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    box(c, -14, -60, 28, 60, WHITE, lw=3)
    poly(c, [(-14, -60), (0, -86), (14, -60)], RED, lw=3)
    poly(c, [(-14, -16), (-26, 2), (-14, 0)], RED, lw=3)
    poly(c, [(14, -16), (26, 2), (14, 0)], RED, lw=3)
    box(c, -7, -46, 14, 14, BLUE, lw=2)
    c.restore()


def rocket(c, x, y, s, t, flame=0.0, face=None, door=0.0, shake=0.0):
    c.save(); c.translate(x + shake * sin(t * 61), y); c.scale(s, s)
    if flame > 0:
        fl = flame * (190 + 40 * sin(t * 47) + 25 * sin(t * 83))
        poly(c, [(-62, 30), (0, 30 + fl), (62, 30)], ORANGE, oc=None)
        poly(c, [(-44, 30), (0, 30 + fl * 0.75), (44, 30)], YEL, oc=None)
        poly(c, [(-22, 30), (0, 30 + fl * 0.45), (22, 30)], (1, 1, 0.9), oc=None)
    poly(c, [(-100, -170), (-175, -40), (-175, 40), (-100, 10)], RED, lw=5)
    poly(c, [(100, -170), (175, -40), (175, 40), (100, 10)], RED, lw=5)
    box(c, -62, 0, 124, 42, GREY, lw=5)
    box(c, -100, -520, 200, 530, WHITE, lw=5, sh=0.0)
    box(c, -100, -520, 30, 530, shade(WHITE, 0.88), oc=None)
    box(c, 70, -520, 30, 530, shade(WHITE, 0.92), oc=None)
    box(c, -100, -125, 200, 32, RED, oc=None)
    box(c, -100, -455, 200, 26, RED, oc=None)
    c.rectangle(-100, -520, 200, 530); c.set_source_rgb(*OUT); c.set_line_width(5); c.stroke()
    for (bx, by, bw, bh) in ((-84, -582, 168, 64), (-60, -636, 120, 56), (-36, -680, 72, 46), (-14, -706, 28, 28)):
        box(c, bx, by, bw, bh, RED, lw=5, sh=0.15)
    star(c, 0, -60, 24, YEL, lw=3)
    # porthole
    box(c, -66, -398, 132, 132, GREY, lw=5)
    box(c, -52, -384, 104, 104, rgb('7FC8F8'), lw=4)
    if face is not None:
        c.save(); c.rectangle(-52, -384, 104, 104); c.clip()
        c.translate(0, -322); c.scale(0.62, 0.62)
        draw_head(c, 0, 18, 112, face, MATEO, helmet=True, t=t)
        c.restore()
        c.rectangle(-52, -384, 104, 104); c.set_source_rgb(*OUT); c.set_line_width(4); c.stroke()
    c.set_source_rgba(1, 1, 1, 0.5); c.rectangle(-44, -376, 12, 36); c.fill()
    if door > 0:
        box(c, -40, -240, 80 * door, 120, shade(GREY, 0.45), lw=4)
    c.restore()


def key(c, x, y, s, t, ph, flip=1, ang=0.0, chomp=None):
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s * flip, s)
    f = sin(t * 26 + ph)
    # wings
    for sd in (-1, 1):
        poly(c, [(sd * 20, -40), (sd * 95, -95 - 35 * f), (sd * 112, -40 - 20 * f), (sd * 55, -20)],
             rgb('E9EEF7'), lw=4)
    # blade
    box(c, 40, -16, 190, 32, GOLD, lw=5, sh=0.25)
    teeth = [(110, 16), (140, 16), (170, 16), (200, 16)]
    for (tx, ty) in teeth:
        poly(c, [(tx, ty - 2), (tx + 13, ty + 30), (tx + 26, ty - 2)], GOLD, lw=4)
    # bow (head)
    rrect(c, -62, -62, 124, 124, 22); c.set_source_rgb(*GOLD); c.fill_preserve()
    c.set_source_rgb(*OUT); c.set_line_width(6); c.stroke()
    rrect(c, -50, 30, 100, 22, 8); c.set_source_rgb(*shade(GOLD, 0.85)); c.fill()
    box(c, -10, -54, 20, 14, shade(GOLD, 0.55), lw=3)
    # angry face
    for sd in (-1, 1):
        box(c, sd * 26 - 13, -22, 26, 24, (1, 1, 1), lw=3)
        box(c, sd * 26 - 6 + sd * 3, -14, 12, 14, rgb('C0161A'), oc=None)
    c.set_source_rgb(*OUT); c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_SQUARE)
    for sd in (-1, 1):
        c.move_to(sd * 44, -38); c.line_to(sd * 10, -24); c.stroke()
    ch = chomp if chomp is not None else 0.5 + 0.5 * sin(t * 18 + ph * 2)
    mh = 8 + 26 * ch
    box(c, -36, 10, 72, mh, rgb('5A0E12'), lw=4)
    for i in range(5):
        tx = -36 + i * 14.4
        poly(c, [(tx, 10), (tx + 7.2, 10 + 11), (tx + 14.4, 10)], (1, 1, 1), lw=2)
        poly(c, [(tx, 10 + mh), (tx + 7.2, 10 + mh - 10), (tx + 14.4, 10 + mh)], (1, 1, 1), lw=2)
    c.restore()


def cloud_block(c, x, y, s, col=(1, 1, 1), alpha=1.0):
    for (bx, by, bw, bh) in ((0, 0, 160, 50), (30, -40, 90, 45), (90, -25, 60, 30)):
        box(c, x + bx * s, y + by * s, bw * s, bh * s, col, oc=None, alpha=alpha)


def puff(c, x, y, r, col=(0.95, 0.95, 0.97), alpha=1.0):
    box(c, x - r, y - r, 2 * r, 2 * r, col, lw=3, alpha=alpha, oc=shade(col, 0.7))


# ---------------------------------------------------------------- scenes
def sc_window(c, u, t):
    """Bedroom window at night. u is continuous loop time (0 at start, negative at the end)."""
    z = 1.04 + 0.011 * (u + 3.6)
    c.save(); cam(c, z, 560 + 6 * u, 1010 - 4 * u)
    fill_bg(c, rgb('2B2552'))
    # wallpaper blocks
    for i in range(-6, 16):
        for j in range(-6, 24):
            if (i + j) % 2 == 0:
                c.rectangle(i * 90, j * 90, 90, 90); c.set_source_rgba(1, 1, 1, 0.035); c.fill()
    # window
    wx, wy, ww, wh = 60, 260, 600, 900
    c.save(); c.rectangle(wx, wy, ww, wh); c.clip()
    vgrad(c, wx, wy, ww, wh, rgb('0B1033'), rgb('27306E'))
    starfield(c, u, wx, wy, ww, wh, density=0.5)
    # moon
    vdisc(c, wx + 470, wy + 170, 78, 13, lambda a, b: rgb('FFF3C4') if (a * 3 + b * 2) % 1.2 > 0.25 or a < 0 else rgb('E8D9A0'))
    for (mx, my, mr) in ((-20, -18, 13), (22, 20, 10), (-5, 30, 7)):
        box(c, wx + 470 + mx, wy + 170 + my, mr * 2, mr * 2, rgb('E2CF8E'), oc=None)
    cloud_block(c, wx + ((u * 18 + 200) % 900) - 250, wy + 360, 1.1, rgb('3A4486'))
    cloud_block(c, wx + ((u * 11 + 600) % 900) - 250, wy + 620, 0.8, rgb('333C7A'))
    # shooting star
    ss = (u + 10) % 9.9
    if 3.0 < ss < 4.1:
        k = (ss - 3.0) / 1.1
        sx, sy = wx + 560 - 520 * k, wy + 120 + 230 * k
        c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND)
        g = cairo.LinearGradient(sx, sy, sx + 160, sy - 70)
        g.add_color_stop_rgba(0, 1, 1, 0.8, 1); g.add_color_stop_rgba(1, 1, 1, 0.8, 0)
        c.set_source(g); c.move_to(sx, sy); c.line_to(sx + 160, sy - 70); c.stroke()
        star(c, sx, sy, 14, (1, 1, 0.85), oc=None)
    c.restore()
    WOOD = rgb('9A5B2E')
    for (bx, by, bw, bh) in ((wx - 30, wy - 30, ww + 60, 36), (wx - 30, wy + wh - 6, ww + 60, 36),
                             (wx - 30, wy - 30, 36, wh + 60), (wx + ww - 6, wy - 30, 36, wh + 60),
                             (wx + ww / 2 - 14, wy, 28, wh), (wx, wy + wh * 0.45 - 14, ww, 28)):
        box(c, bx, by, bw, bh, WOOD, lw=5, sh=0.25)
    # curtains
    sway = 6 * sin(u * 1.3)
    for sd, x0 in ((-1, wx - 90), (1, wx + ww + 10)):
        for k in range(4):
            box(c, x0 + k * 20 + sway * (k / 3), wy - 70, 22, wh + 150, rgb('5B8DEF') if k % 2 else rgb('4A79D6'), oc=None)
        box(c, x0, wy - 70, 80, wh + 150, rgb('4A79D6'), oc=OUT, lw=4, alpha=0.0)
    box(c, wx - 110, wy - 92, ww + 220, 34, rgb('6B4226'), lw=5)
    # sill + props
    box(c, wx - 60, wy + wh + 24, ww + 120, 40, rgb('B9733F'), lw=5, sh=0.3)
    box(c, wx + 60, wy + wh - 40, 70, 64, rgb('C8553D'), lw=4)
    for k in range(3):
        box(c, wx + 70 + k * 18, wy + wh - 90 - 15 * k, 18, 55 + 15 * k, rgb('3FAE6A'), lw=3)
    # bed
    box(c, -40, 1480, 560, 300, rgb('6B4226'), lw=5, sh=0.2)
    box(c, -40, 1430, 540, 110, rgb('5B8DEF'), lw=5, sh=0.25)
    for k in range(5):
        star(c, 40 + k * 100, 1484, 16, YEL, lw=2)
    box(c, -40, 1360, 200, 80, WHITE, lw=5)
    # poster
    box(c, 800, 250, 210, 270, rgb('1E2A5A'), lw=6)
    toy_rocket(c, 905, 460, 1.9, 0.35)
    star(c, 835, 290, 14, YEL, lw=2); star(c, 980, 330, 10, YEL, lw=2)
    # floor
    box(c, -400, 1780, 2000, 600, rgb('7A4B2A'), lw=5)
    for k in range(-4, 20):
        c.rectangle(k * 120, 1780, 4, 600); c.set_source_rgba(0, 0, 0, 0.2); c.fill()
    # Mateo
    talk = 0.0 <= u < 2.4
    whisper = -1.5 < u < -0.68
    mouth = 'talk' if talk else ('o' if whisper else 'smile')
    bob = 4 * sin(u * 2.6)
    raise_ = 2.55 + 0.08 * sin(u * 2.0)
    person(c, 715, 1800, 2.3, age=0.0, outfit='kid',
           pose=dict(la=raise_, ra=-0.15, bob=bob, ht=-0.06),
           face=dict(look=(-0.9, -0.9), blink=blink_at(u, 1.2), mouth=mouth), t=u,
           hold=('L', lambda cc, hx, hy: toy_rocket(cc, hx, hy + 10, 1.25, pi)))
    c.restore()


def sc_school(c, lt, t):
    z = 1.0 + 0.02 * lt
    c.save(); cam(c, z, 560, 1040)
    fill_bg(c, rgb('5FB8B0'))
    box(c, -400, 1250, 2000, 900, rgb('C68A55'), lw=5)
    for k in range(-4, 20):
        c.rectangle(k * 110 + 20, 1250, 4, 900); c.set_source_rgba(0, 0, 0, 0.18); c.fill()
    # chalkboard
    box(c, 60, 230, 960, 520, rgb('8B5A2B'), lw=6)
    box(c, 85, 255, 910, 470, rgb('2F4F3E'), lw=4)
    c.select_font_face('Inter Display Black'); c.set_font_size(84)
    c.set_source_rgba(1, 1, 1, 0.85)
    for i, s_ in enumerate(('1/2 + 1/4 = ?', '3/6 = 1/2')):
        n = clamp((lt - 0.3 - i * 1.4) * 2)
        c.save(); c.rectangle(110, 290 + i * 180, 820 * n, 160); c.clip()
        c.move_to(130, 400 + i * 180); c.show_text(s_); c.restore()
    # clock
    box(c, 860, 90, 110, 110, WHITE, lw=5)
    c.set_source_rgb(*OUT); c.set_line_width(6)
    c.move_to(915, 145); c.line_to(915 + 30 * cos(lt * 2), 145 + 30 * sin(lt * 2)); c.stroke()
    # teacher
    pnt = 0.9 + 0.35 * sin(lt * 3)
    person(c, 260, 1420, 1.95, age=1.0, look=TEACHER, pose=dict(ra=-pnt - 1.4, la=0.15, bob=3 * sin(lt * 4)),
           face=dict(mouth='talk', blink=blink_at(lt, 0.5, 2.7), look=(0.6, -0.4)), t=lt)
    # pointer stick
    # speech bubble
    bx, by = 420, 560
    rrect(c, bx, by, 330, 110, 20); c.set_source_rgb(1, 1, 1); c.fill_preserve()
    c.set_source_rgb(*OUT); c.set_line_width(5); c.stroke()
    c.set_font_size(44); c.set_source_rgb(*OUT)
    c.move_to(bx + 30, by + 72); c.show_text('blah blah...')
    # Mateo at desk
    sw = 0.15 * sin(lt * 14)
    person(c, 760, 1560, 2.0, age=0.1, pose=dict(la=0.5, ra=-1.15 + sw, bob=2 * sin(lt * 3), ht=0.05),
           face=dict(look=(0.2, 1.0), mouth='grin', blink=blink_at(lt, 0.2)), t=lt)
    box(c, 520, 1450, 500, 50, rgb('B9733F'), lw=5, sh=0.3)
    box(c, 560, 1500, 420, 260, rgb('9A5B2E'), lw=5, sh=0.2)
    box(c, 690, 1420, 170, 36, rgb('FFF8E1'), lw=4)
    # doodle thought bubbles
    for i in range(3):
        k = clamp((lt - 1.0 - i * 0.9) * 2.5)
        if k > 0:
            toy_rocket(c, 600 + i * 150, 1260 - i * 60 - 30 * k + 6 * sin(lt * 3 + i), 1.0 * back(k), 0.2 * sin(lt * 2 + i))
    c.restore()


def sc_notebook(c, lt, t):
    z = 1.05 + 0.025 * lt
    c.save(); cam(c, z, 540, 1100, rot=-0.03)
    fill_bg(c, rgb('B9733F'))
    box(c, 40, 380, 1000, 1500, rgb('FFF8E1'), lw=6)
    for k in range(18):
        c.rectangle(40, 470 + k * 80, 1000, 4); c.set_source_rgba(0.35, 0.55, 0.95, 0.5); c.fill()
    c.rectangle(170, 380, 5, 1500); c.set_source_rgba(0.9, 0.2, 0.2, 0.6); c.fill()
    PEN = rgb('2E4A9E')

    def doodle(x, y, s, k, snack=False):
        if k <= 0:
            return
        c.save(); c.translate(x, y); sc = s * back(k); c.scale(sc, sc); c.rotate(0.15 * sin(lt * 2 + x))
        c.set_line_width(8 / max(s, 0.3)); c.set_source_rgb(*PEN); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.rectangle(-40, -160, 80, 160); c.stroke()
        c.move_to(-40, -160); c.line_to(0, -230); c.line_to(40, -160); c.stroke()
        c.move_to(-40, -40); c.line_to(-80, 10); c.line_to(-40, 0); c.stroke()
        c.move_to(40, -40); c.line_to(80, 10); c.line_to(40, 0); c.stroke()
        c.rectangle(-18, -125, 36, 36); c.stroke()
        for j in range(3):
            c.move_to(-20 + j * 20, 10); c.line_to(-20 + j * 20 + 6 * sin(lt * 20 + j), 50 + 12 * sin(lt * 15 + j)); c.stroke()
        if snack:
            c.set_source_rgb(*rgb('7B3F1D')); c.rectangle(46, -150, 70, 130); c.fill()
            c.set_source_rgb(*RED); c.rectangle(46, -110, 70, 50); c.fill()
            c.set_source_rgb(1, 1, 1); c.set_font_size(30); c.move_to(54, -75); c.show_text('YUM')
            c.set_source_rgb(*PEN); c.move_to(40, -120); c.line_to(48, -120); c.stroke()
        c.restore()
    doodle(420, 1080, 2.0, (lt - 0.0) * 3)          # Big
    doodle(830, 760, 0.7, (lt - 1.0) * 3)          # Tiny
    doodle(640, 1680, 1.3, (lt - 2.25) * 3, True)  # snack
    # small stars
    for i in range(6):
        k = clamp((lt - 0.4 * i) * 3)
        if k > 0:
            c.set_source_rgb(*PEN); c.set_line_width(5)
            for p_ in [star_pts(260 + i * 130, 560 + 40 * (i % 2), 24 * back(k))]:
                c.move_to(*p_[0])
                for q in p_[1:]:
                    c.line_to(*q)
                c.close_path(); c.stroke()
    # hand with pencil
    tgt = [(420, 1000), (830, 720), (700, 1600)]
    idx = 0 if lt < 1.0 else (1 if lt < 2.25 else 2)
    hx, hy = tgt[idx]
    hx += 40 * sin(lt * 13) + 30; hy += 30 * cos(lt * 11) + 60
    c.save(); c.translate(hx, hy); c.rotate(-0.5)
    box(c, -14, -230, 28, 240, YEL, lw=4); poly(c, [(-14, -230), (0, -270), (14, -230)], SKIN, lw=3)
    c.restore()
    c.save(); c.translate(hx + 40, hy + 40); c.rotate(-0.5)
    box(c, -55, 0, 110, 110, SKIN, lw=5, sh=0.1)
    box(c, -60, 100, 120, 900, RED, lw=5, sh=0.08)
    c.restore()
    c.restore()


def sc_study(c, lt, t):
    c.save(); cam(c, 1.0 + 0.04 * lt, 540, 1060)
    fill_bg(c, rgb('3B2F63'))
    box(c, 640, 250, 380, 420, rgb('9A5B2E'), lw=6)
    c.save(); c.rectangle(660, 270, 340, 380); c.clip(); vgrad(c, 660, 270, 340, 380, rgb('0B1033'), rgb('27306E'))
    starfield(c, t, 660, 270, 340, 380, density=0.3); c.restore()
    # lamp glow
    g = cairo.RadialGradient(300, 1150, 20, 300, 1150, 650)
    g.add_color_stop_rgba(0, 1, 0.9, 0.5, 0.45); g.add_color_stop_rgba(1, 1, 0.9, 0.5, 0)
    c.rectangle(-500, 0, 2000, 2400); c.set_source(g); c.fill()
    box(c, -400, 1600, 2000, 800, rgb('5A3A22'), lw=5)
    nod = 0.06 * sin(lt * 5)
    person(c, 560, 1720, 2.1, age=0.3, pose=dict(la=0.9, ra=-0.9, ht=nod),
           face=dict(look=(0, 1), mouth='flat', blink=blink_at(lt, 0.4, 1.4), brows='raised'), t=lt)
    box(c, 200, 1420, 760, 50, rgb('B9733F'), lw=5, sh=0.3)
    box(c, 240, 1470, 680, 300, rgb('9A5B2E'), lw=5)
    cols = [RED, BLUE, rgb('3FAE6A'), YEL, ORANGE, rgb('8E5BD8')]
    for i in range(8):
        box(c, 230 + (i % 2) * 8, 1380 - i * 46, 230, 46, cols[i % 6], lw=4)
    box(c, 470, 1360, 230, 60, WHITE, lw=4)
    box(c, 840, 1150, 30, 270, GREY, lw=4)
    poly(c, [(780, 1150), (930, 1150), (900, 1080), (810, 1080)], YEL, lw=4)
    c.restore()


def sc_laps(c, lt, t):
    c.save(); cam(c, 1.0, 540, 960)
    vgrad(c, -400, -400, 2000, 1700, rgb('7EC8F8'), rgb('CBEFFF'))
    off = (lt * 900) % 240
    for k in range(-2, 8):
        cloud_block(c, k * 400 - (lt * 120) % 400, 300 + (k % 2) * 140, 1.3)
    # bleachers
    for r in range(4):
        box(c, -400, 1000 + r * 70, 2000, 70, shade(GREY, 1 - r * 0.06), lw=4)
    box(c, -400, 1280, 2000, 800, rgb('D9603B'), lw=5)
    for r in range(4):
        c.rectangle(-400, 1360 + r * 140, 2000, 6); c.set_source_rgb(1, 1, 1); c.fill()
    for k in range(-2, 9):
        box(c, k * 240 + off - 240, 1310, 40, 40, WHITE, oc=None, alpha=0.5)
    ph = lt * 14
    person(c, 520, 1700, 2.05, age=0.5, outfit='kid', pose=walk_pose(ph, 0.75, 0.9, run=True), flip=-1,
           face=dict(look=(-1, 0), mouth='grin', brows='angry', blink=False), t=lt)
    for i in range(3):
        k = (lt * 2 + i * 0.33) % 1
        box(c, 640 + 30 * k + i * 20, 1050 + 60 * k, 14, 20, rgb('9AD8FF'), lw=2, alpha=1 - k)
    c.restore()


def sc_grow(c, lt, t, d):
    c.save(); cam(c, 1.0, 540, 1000)
    fill_bg(c, rgb('F2C14E'))
    for i in range(-5, 16):
        c.rectangle(i * 140, -500, 70, 3000); c.set_source_rgba(1, 1, 1, 0.12); c.fill()
    box(c, -400, 1760, 2000, 600, rgb('7A4B2A'), lw=5)
    # height chart
    box(c, 230, 600, 110, 1160, WHITE, lw=5)
    for k in range(24):
        c.rectangle(230, 1760 - k * 48, 40 if k % 2 else 70, 5); c.set_source_rgb(*OUT); c.fill()
    steps = [0.0, 0.33, 0.66]
    k = sum(1 for s_ in steps if lt / d >= s_)
    prog = 0
    for i, s_ in enumerate(steps):
        prog += back(clamp((lt - s_ * d) * 4)) if lt >= s_ * d else 0
    age = 0.45 + 0.13 * prog
    lg = (62 + 58 * age) * 0.88; th = 100 + 40 * age; Hs = 118 - 6 * age
    sc_ = 1.85
    top = 1760 - (lg + th + Hs) * sc_
    for i in range(k):
        a_ = 0.45 + 0.13 * (i + 1)
        tt = 1760 - ((62 + 58 * a_) * 0.88 + 100 + 40 * a_ + 118 - 6 * a_) * sc_
        box(c, 220, tt, 140, 8, RED, oc=None)
    person(c, 600, 1760, sc_, age=age, pose=dict(la=0.1, ra=-2.6, bob=0),
           face=dict(look=(-0.6, -0.8), mouth='grin', blink=blink_at(lt, 0.7)), t=lt)
    # arrow to top of head
    star(c, 470, top - 30, 26 + 6 * sin(lt * 8), YEL, lw=3)
    c.restore()


def sc_train(c, lt, t):
    c.save(); cam(c, 1.02 + 0.02 * lt, 540, 1040)
    fill_bg(c, rgb('3E4C7A'))
    for i in range(-5, 16):
        for j in range(-3, 22):
            if (i + j) % 2 == 0:
                c.rectangle(i * 120, j * 120, 120, 120); c.set_source_rgba(1, 1, 1, 0.04); c.fill()
    box(c, 190, 220, 700, 640, rgb('101A3D'), lw=7)
    starfield(c, t, 200, 230, 680, 620, density=0.25)
    vdisc(c, 740, 420, 90, 18, lambda a, b: rgb('E8A15A') if int((b + 1) * 5) % 2 else rgb('C77A3A'))
    toy_rocket(c, 420, 760, 4.0, 0.3)
    c.select_font_face('Inter Display Black'); c.set_font_size(58); c.set_source_rgb(*YEL)
    c.move_to(250, 830); c.show_text('SPACE ACADEMY')
    box(c, -400, 1720, 2000, 700, rgb('6D7BA8'), lw=5)
    for k in range(-4, 20):
        c.rectangle(k * 160, 1720, 4, 700); c.set_source_rgba(0, 0, 0, 0.2); c.fill()
    jj = 0.5 - 0.5 * cos(lt * 2 * pi * 1.8)
    person(c, 540, 1740, 1.9, age=0.9, outfit='train',
           pose=dict(la=0.2 + 2.6 * jj, ra=-0.2 - 2.6 * jj, ll=-0.25 * jj, rl=0.25 * jj, bob=-30 * jj),
           face=dict(mouth='grin', blink=blink_at(lt, 0.3), brows='angry'), t=lt)
    c.restore()


def sc_suit(c, lt, t):
    c.save(); cam(c, 1.0 + 0.03 * lt, 540, 1060)
    fill_bg(c, rgb('5A6B8C'))
    for i in range(7):
        box(c, -60 + i * 180, 300, 170, 1300, rgb('7F92B5'), lw=5, sh=0.08)
        box(c, -60 + i * 180 + 120, 900, 20, 70, GREY, lw=3)
        for k in range(3):
            box(c, -40 + i * 180, 360 + k * 26, 120, 10, shade(rgb('7F92B5'), 0.8), oc=None)
    box(c, -400, 1600, 2000, 800, rgb('3C4660'), lw=5)
    box(c, 0, 1640, 1080, 50, rgb('9A5B2E'), lw=5)
    hel_t = 2.7
    hk = ease((lt - hel_t) / 0.45)
    on = hk >= 1
    thumb = lt > 1.2
    person(c, 540, 1800, 1.85, age=1.0, outfit='suit', helmet=on,
           pose=dict(la=0.2, ra=(-2.3 if thumb else -0.2) + 0.1 * sin(lt * 6), bob=3 * sin(lt * 3)),
           face=dict(mouth='grin', blink=blink_at(lt, 0.9), look=(0, -0.3 if not on else 0)), t=lt)
    if not on:
        # helmet descending
        hy = lerp(-300, 1800 - (120 + 140 + 110) * 1.85 + 105 * 1.85 / 2 * 0 + 0, hk)
        Hs = 112 * 1.85
        hw = (Hs + 54 * 1.85)
        cy_ = 1800 - (120 + 140) * 1.85 - Hs / 2 + 2 * 1.85
        y_ = lerp(-300, cy_, hk)
        rrect(c, 540 - hw / 2, y_ - hw / 2 - 11, hw, hw + 8, 50)
        c.set_source_rgba(0.65, 0.85, 1.0, 0.3); c.fill_preserve()
        c.set_source_rgb(*WHITE); c.set_line_width(22); c.stroke_preserve()
        c.set_source_rgb(*OUT); c.set_line_width(5); c.stroke()
    for i in range(6):
        a = lt * 2 + i * 1.05
        k = (lt * 1.5 + i / 6) % 1
        star(c, 540 + 330 * cos(a), 1250 + 380 * sin(a), 20 * sin(pi * k), (1, 1, 0.8), oc=None)
    c.restore()


def pad_bg(c, t, sky_k=0.0):
    vgrad(c, -600, -1600, 2400, 3500, mix(rgb('FF9E6B'), rgb('5C7CFA'), sky_k), mix(rgb('FFD6A0'), rgb('9AC6FF'), sky_k))
    vdisc(c, 860, 520, 110, 22, lambda a, b: rgb('FFE08A') if a + b < 0.6 else rgb('FFC94D'))
    for k in range(4):
        cloud_block(c, k * 330 - 120 + 20 * sin(t * 0.3 + k), 250 + (k % 2) * 220, 1.4, (1, 0.93, 0.9))


def gantry(c):
    box(c, 70, 520, 140, 1300, rgb('D04A3A'), lw=6)
    c.set_source_rgb(*OUT); c.set_line_width(5)
    for k in range(13):
        c.move_to(70, 520 + k * 100); c.line_to(210, 620 + k * 100); c.stroke()
        c.move_to(210, 520 + k * 100); c.line_to(70, 620 + k * 100); c.stroke()
    box(c, 210, 930, 260, 34, GREY, lw=5)


def sc_pad(c, lt, t):
    shake = clamp((lt - 0.9) / 1.3) * 10
    c.save(); cam(c, 1.0 + 0.02 * lt, 540, 1000, sx=shake * sin(t * 53), sy=shake * cos(t * 47))
    pad_bg(c, t)
    box(c, -500, 1720, 2100, 700, rgb('6A6F7E'), lw=5)
    box(c, 260, 1660, 560, 70, GREY, lw=5, sh=0.3)
    gantry(c)
    enter = lt < 0.9
    rocket(c, 540, 1620, 1.4, t, face=None if enter else dict(mouth='grin', look=(0, 0), blink=blink_at(lt, 0.4)),
           door=1.0 if enter else 0.0, shake=shake * 0.4)
    if enter:
        k = ease(lt / 0.8)
        px = lerp(200, 500, k)
        person(c, px, 930, 0.75, age=1.0, outfit='suit', helmet=True, pose=walk_pose(lt * 12),
               face=dict(mouth='grin'), t=lt)
    # countdown lights
    for i in range(3):
        on = lt > 0.3 + i * 0.75
        box(c, 880 + 0 * i, 1180 + i * 120, 90, 90, rgb('3FAE6A') if on else rgb('2B3A2E'), lw=5)
    c.restore()


def sc_liftoff(c, lt, t, d):
    k = ease(lt / d)
    shake = 16 * (1 - 0.4 * k)
    rise = (lt ** 2) * 420
    c.save(); cam(c, 1.0 - 0.12 * k, 540, 1000 - rise * 0.55, sx=shake * sin(t * 59), sy=shake * cos(t * 43))
    pad_bg(c, t, sky_k=k * 0.6)
    box(c, -800, 1720, 2700, 900, rgb('6A6F7E'), lw=5)
    box(c, 260, 1660, 560, 70, GREY, lw=5, sh=0.3)
    gantry(c)
    rocket(c, 540, 1620 - rise, 1.4, t, flame=1.0 + 0.5 * k, face=dict(mouth='scream' if lt < 0.6 else 'grin', blink=False),
           shake=6)
    rr = random.Random(int(t * 30) // 3)
    for i in range(16):
        a = i / 16 * pi
        r = 60 + 380 * clamp(lt * 1.3) + 30 * sin(t * 5 + i)
        puff(c, 540 + cos(a) * r * 1.4 - 0 * (i % 2), 1700 - abs(sin(a)) * r * 0.35 + 30, 50 + 40 * clamp(lt) + (i % 3) * 14,
             alpha=0.95)
    c.restore()


def sc_space(c, lt, t, d):
    c.save(); cam(c, 1.0, 540, 960)
    fill_bg(c, rgb('090B24'))
    g = cairo.RadialGradient(300, 600, 50, 300, 600, 900)
    g.add_color_stop_rgba(0, 0.45, 0.2, 0.7, 0.35); g.add_color_stop_rgba(1, 0.45, 0.2, 0.7, 0)
    c.rectangle(-500, -500, 2100, 2900); c.set_source(g); c.fill()
    starfield(c, t, -100, -100, 1300, 2200, scroll=lt * 1600, streak=3.0)
    # moon passes on left
    def pass_y(t0, t1):
        return lerp(-400, 2400, (lt - t0) / (t1 - t0))
    if 0.0 < lt < 2.4:
        vdisc(c, 230, pass_y(0.0, 2.4), 190, 24, lambda a, b: rgb('D9DCE6') if (int(a * 6 + 3) * 3 + int(b * 6)) % 5 else rgb('A7ADBE'))
    if 1.5 < lt < 3.6:
        vdisc(c, 850, pass_y(1.5, 3.6), 150, 24, lambda a, b: rgb('E0613A') if (int(a * 5) + int(b * 5 + 9)) % 3 else rgb('B8432A'))
    if lt > 2.6:
        kk = ease((lt - 2.6) / (d - 2.6))
        r = lerp(120, 900, kk)
        jcy = lerp(-200, 260, kk)
        vdisc(c, 540, jcy, r, max(18, r / 14), jup_col)
    # rocket flying up
    rocket(c, 540 + 40 * sin(lt * 2.2), 1450 + 20 * sin(lt * 5), 1.05, t, flame=1.3,
           face=dict(mouth='grin' if lt < 1.0 or lt > 1.8 else 'open', look=(-1 if lt < 1.9 else 1, 0), blink=blink_at(lt, 0.2)))
    c.restore()


def jup_col(a, b):
    bands = [rgb('F3D9B1'), rgb('E3A86A'), rgb('C9773F'), rgb('F0C795'), rgb('B5653A'), rgb('EBC08C'), rgb('D08A50')]
    i = int((b + 1 + 0.06 * sin(a * 6)) * 5) % len(bands)
    col = bands[i]
    if (a - 0.25) ** 2 * 2 + (b - 0.3) ** 2 * 6 < 0.03:
        col = rgb('C0392B')
    return shade(col, 1 - 0.25 * clamp(a + b * 0.3))


JBANDS = [rgb('F3D9B1'), rgb('E3A86A'), rgb('C9773F'), rgb('F0C795'), rgb('B5653A'), rgb('EBC08C'), rgb('D08A50'), rgb('F6E3C4')]


def jupiter_sky(c, t, y0=-600, y1=1500):
    bh = 110
    n = int((y1 - y0) / bh) + 2
    for i in range(n):
        col = JBANDS[i % len(JBANDS)]
        top = y0 + i * bh
        c.move_to(-700, y1 + 400)
        step = 60
        for xs in range(-700, 1800, step):
            yy = top + 22 * sin(xs * 0.006 + t * (0.5 + 0.15 * (i % 3)) * (1 if i % 2 else -1) + i)
            yy = round(yy / 12) * 12
            c.line_to(xs, yy); c.line_to(xs + step, yy)
        c.line_to(1800, y1 + 400); c.close_path(); c.set_source_rgb(*col); c.fill()
    # Great storm: blocky swirling ellipse
    cx, cy = 700, 360
    rx, ry, cell = 330, 200, 22
    cols = [rgb('FBD6B5'), rgb('F2A779'), rgb('E87A4F'), rgb('D4553A'), rgb('B5432F'), rgb('9E3426')]
    for gy in range(-int(ry / cell) - 1, int(ry / cell) + 2):
        for gx in range(-int(rx / cell) - 1, int(rx / cell) + 2):
            px, py = gx * cell, gy * cell
            r = math.hypot(px / rx, py / ry)
            if r > 1:
                continue
            th = math.atan2(py / ry, px / rx)
            v = r * 5.2 + 0.9 * sin(th * 2 - t * 1.6 + r * 7)
            col = cols[int(clamp(v, 0, 5.99))]
            c.rectangle(cx + px - cell / 2, cy + py - cell / 2, cell + 0.8, cell + 0.8)
            c.set_source_rgb(*col); c.fill()


def jup_ground(c, t, scroll=0.0):
    base = 1560
    for i in range(-10, 30):
        x = i * 120 - (scroll % 120)
        hh = 80 + 40 * ((i + int(scroll // 120)) * 7 % 3)
        box(c, x, base - hh + 80, 120, 800, rgb('C98A55'), lw=4)
        box(c, x, base - hh + 80, 120, 26, rgb('E0A86F'), oc=None)
    box(c, -800, 1700, 2700, 800, rgb('A86B3E'), lw=5)
    for i in range(-10, 30):
        x = i * 200 - (scroll * 1.0 % 200)
        box(c, x + 30, 1760 + (i % 3) * 60, 60, 30, rgb('8E5530'), oc=None)


def sc_land(c, lt, t, d):
    c.save(); cam(c, 1.0, 540, 1000)
    jupiter_sky(c, t)
    jup_ground(c, t)
    k = ease(lt / 1.1)
    ry = lerp(-200, 1600, k)
    rocket(c, 540, ry, 1.05, t, flame=0.8 * (1 - k) + 0.3,
           face=dict(mouth='grin', look=(0, 1), blink=False))
    if lt > 1.1:
        q = clamp((lt - 1.1) / 0.5)
        for i in range(10):
            puff(c, 540 + (i - 4.5) * (60 + 140 * q), 1640 - 20 * sin(i), 30 + 20 * q, rgb('E8C9A0'), alpha=1 - q)
    c.restore()


def sc_jwalk(c, lt, t, d):
    c.save(); cam(c, 1.0 + 0.015 * lt, 540, 1040)
    walking = lt < 4.6
    step_t = 4.6
    scroll = min(lt, 4.6) * 140
    jupiter_sky(c, t)
    jup_ground(c, t, scroll)
    rocket(c, 260 - scroll, 1600, 0.75, t)
    if walking:
        pose = walk_pose(lt * 9, 0.5, 0.5)
        pose['bob'] += 0
    else:
        kk = clamp((lt - step_t) / 0.6)
        pose = dict(ll=-0.5 * sin(pi * kk), rl=0, la=0.4, ra=-0.4, bob=-30 * sin(pi * kk))
    looking = lt > d - 0.9
    face = dict(mouth='o' if looking else 'grin', look=((1 if int(lt * 3) % 2 else -1) if looking else (0.6, -0.5)),
                blink=blink_at(lt, 0.6), brows='raised' if looking else None)
    if isinstance(face['look'], int):
        face['look'] = (face['look'], 0)
    person(c, 560, 1700, 1.6, age=1.0, outfit='suit', helmet=True, pose=pose, face=face, t=lt)
    if looking:
        c.select_font_face('Inter Display Black'); c.set_font_size(120)
        c.set_source_rgb(1, 1, 1); c.move_to(700, 1180); c.text_path('?')
        c.set_line_width(10); c.set_source_rgb(*OUT); c.stroke_preserve(); c.set_source_rgb(1, 1, 1); c.fill()
    c.restore()


KEYS = [(random.Random(i).uniform(0, 6.28), random.Random(i + 99).uniform(0.6, 1.4), random.Random(i + 7).uniform(-1, 1),
         random.Random(i + 3).uniform(0.7, 1.15)) for i in range(40)]


def swarm(c, t, cx, cy, n, spread, lt, enter_t=0.0, scale=0.55, chase=False, layer=None):
    for i in range(n):
        if layer is not None and i % 2 != layer:
            continue
        ph, sp, side, sz = KEYS[i]
        appear = enter_t + i * 0.09
        a = clamp((lt - appear) / 0.8)
        if a <= 0:
            continue
        ang = t * sp * 1.6 + ph
        rx, ry = spread * (0.55 + 0.45 * sp / 1.4), spread * 0.65
        tx = cx + rx * cos(ang) + 40 * sin(t * 3.1 + ph * 3)
        ty = cy + ry * sin(ang * 1.3) + 35 * sin(t * 4.3 + ph)
        sx_ = cx + (1100 if side > 0 else -1100) * (1 + abs(side))
        sy_ = cy - 900 * (0.5 + 0.5 * sin(ph))
        e = ease(a)
        x = lerp(sx_, tx, e); y = lerp(sy_, ty, e)
        vx = -rx * sin(ang)
        flip = -1 if vx < 0 else 1
        if chase:
            flip = -1
        key(c, x, y, scale * sz, t, ph, flip=flip, ang=0.25 * sin(t * 5 + ph))


def sc_keys(c, lt, t, d):
    c.save(); cam(c, 1.0 + 0.04 * lt, 540, 1100, sx=4 * sin(t * 9) * clamp(lt - 1), sy=0)
    jupiter_sky(c, t)
    jup_ground(c, t, 4.6 * 140)
    shock = lt > 0.6
    n = int(min(26, 2 + lt * 10))
    swarm(c, t, 540, 1200, n, 470, lt, enter_t=0.0, scale=0.68, layer=0)
    person(c, 540, 1700, 1.6, age=1.0, outfit='suit', helmet=True,
           pose=dict(la=0.6 if shock else 0.2, ra=-0.6 if shock else -0.2, bob=-6 * abs(sin(t * 10)) if shock else 0),
           face=dict(mouth='scream' if lt > 1.8 else 'o', eyescale=1.3 if shock else 1.0,
                     brows='worried', look=(0.8 * sin(t * 3), -0.6)), t=lt)
    swarm(c, t, 540, 1200, n, 470, lt, enter_t=0.0, scale=0.68, layer=1)
    c.restore()


def sc_teeth(c, lt, t, d):
    c.save(); cam(c, 1.0 + 0.1 * lt, 540, 960, sx=6 * sin(t * 40), sy=6 * cos(t * 37))
    jupiter_sky(c, t)
    swarm(c, t, 540, 1100, 14, 560, 10, scale=0.5)
    ch = 0.5 + 0.5 * sin(lt * 22)
    key(c, 400, 1300, 2.5, t, 0.3, flip=1, ang=-0.1, chomp=ch)
    c.restore()


def sc_shrug(c, lt, t, d):
    c.save(); cam(c, 1.15, 540, 1100)
    jupiter_sky(c, t)
    jup_ground(c, t, 4.6 * 140)
    swarm(c, t, 540, 1200, 22, 470, 10, scale=0.6, layer=0)
    sh = 0.5 - 0.5 * cos(clamp(lt / 0.5) * pi)
    person(c, 540, 1700, 1.6, age=1.0, outfit='suit', helmet=True,
           pose=dict(la=0.2 + 1.2 * sh, ra=-0.2 - 1.2 * sh, bob=-8 * sh),
           face=dict(mouth='flat', look=(0, 0), brows='raised', blink=blink_at(lt, 1.0, 1.5)), t=lt)
    swarm(c, t, 540, 1200, 22, 470, 10, scale=0.6, layer=1)
    c.restore()


def sc_chase(c, lt, t, d):
    c.save(); cam(c, 1.05, 540, 1150, sx=5 * sin(t * 30), sy=5 * cos(t * 27))
    jupiter_sky(c, t * 1.5)
    scroll = lt * 900
    jup_ground(c, t, -scroll)
    ph = lt * 16
    pose = walk_pose(ph, 0.85, 0.3, run=True)
    pose['la'] = 2.6 + 0.4 * sin(ph * 1.3); pose['ra'] = -2.6 + 0.4 * sin(ph * 1.1); pose['tilt'] = 0.0
    person(c, 400, 1700, 1.55, age=1.0, outfit='suit', helmet=True, pose=pose, flip=-1,
           face=dict(mouth='scream', eyescale=1.35, brows='worried', look=(-0.8, 0)), t=lt)
    swarm(c, t, 900 - 50 * sin(lt * 2), 1180, 24, 260, 10, scale=0.6, chase=True)
    c.restore()


def iris(c, x, y, r):
    c.save(); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(0, 0, W, H); c.arc(x, y, max(r, 0.01), 0, 2 * pi)
    c.set_source_rgb(0, 0, 0); c.fill(); c.restore()


# ---------------------------------------------------------------- timeline
SCENES = [
    (0.0, 6.3, 'window0'), (6.3, 11.2, 'school'), (11.2, 15.3, 'notebook'), (15.3, 16.8, 'study'),
    (16.8, 18.4, 'laps'), (18.4, 20.75, 'grow'), (20.75, 23.2, 'train'), (23.2, 26.9, 'suit'),
    (26.9, 29.15, 'pad'), (29.15, 30.6, 'liftoff'), (30.6, 34.85, 'space'), (34.85, 36.6, 'land'),
    (36.6, 42.3, 'jwalk'), (42.3, 46.35, 'keys'), (46.35, 47.45, 'teeth'), (47.45, 49.75, 'shrug'),
    (49.75, 53.35, 'chase'), (53.35, 54.5, 'black'), (54.5, 58.0, 'window1'),
]


def draw_scene(c, t):
    for (a, b, name) in SCENES:
        if a <= t < b:
            break
    lt, d = t - a, b - a
    if name == 'window0':
        sc_window(c, t, t)
    elif name == 'window1':
        sc_window(c, t - OLD_DUR, t)
        k = clamp((t - 54.5) / 0.6)
        c.set_source_rgba(0, 0, 0, 1 - ease(k)); c.paint()
    elif name == 'school': sc_school(c, lt, t)
    elif name == 'notebook': sc_notebook(c, lt, t)
    elif name == 'study': sc_study(c, lt, t)
    elif name == 'laps': sc_laps(c, lt, t)
    elif name == 'grow': sc_grow(c, lt, t, d)
    elif name == 'train': sc_train(c, lt, t)
    elif name == 'suit': sc_suit(c, lt, t)
    elif name == 'pad': sc_pad(c, lt, t)
    elif name == 'liftoff': sc_liftoff(c, lt, t, d)
    elif name == 'space': sc_space(c, lt, t, d)
    elif name == 'land': sc_land(c, lt, t, d)
    elif name == 'jwalk': sc_jwalk(c, lt, t, d)
    elif name == 'keys': sc_keys(c, lt, t, d)
    elif name == 'teeth': sc_teeth(c, lt, t, d)
    elif name == 'shrug': sc_shrug(c, lt, t, d)
    elif name == 'chase':
        sc_chase(c, lt, t, d)
        if lt > d - 1.0:
            k = ease((lt - (d - 1.0)) / 0.9)
            # head position of running Mateo in screen space (approx)
            iris(c, 393, 1025, lerp(1400, 0, k))
    elif name == 'black':
        c.set_source_rgb(0, 0, 0); c.paint()
    # scene entry flash/punch for hard cuts (not at loop seam or into black)
    if name not in ('window0', 'window1', 'black') and lt < 0.12:
        c.set_source_rgba(1, 1, 1, 0.35 * (1 - lt / 0.12)); c.paint()


# ---------------------------------------------------------------- captions
WORDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'words.json')))
CHUNK_SIZES = _TIMING['chunks']
assert sum(CHUNK_SIZES) == len(WORDS)
CHUNKS = []
_i = 0
for n in CHUNK_SIZES:
    CHUNKS.append(WORDS[_i:_i + n]); _i += n
CAPS = []
for k, ch in enumerate(CHUNKS):
    st = max(0.0, ch[0]['start'] - 0.06)
    if k + 1 < len(CHUNKS):
        nxt = CHUNKS[k + 1][0]['start'] - 0.06
        en = nxt if nxt - ch[-1]['end'] < 0.9 else ch[-1]['end'] + 0.45
    else:
        en = DUR
    CAPS.append((st, en, ch))
CAP_Y = 800
FONT = 'Inter Display Black'


def captions(c, t):
    for (st, en, ch) in CAPS:
        if st <= t < en:
            break
    else:
        return
    words = [w['text'].upper() for w in ch]
    size = 112
    c.select_font_face(FONT); c.set_font_size(size)
    space = c.text_extents(' ').x_advance
    widths = [c.text_extents(w).x_advance for w in words]
    # line breaking (max width 940)
    lines, cur, cw = [], [], 0
    for i, w in enumerate(words):
        add = widths[i] + (space if cur else 0)
        if cur and cw + add > 940:
            lines.append(cur); cur, cw = [], 0; add = widths[i]
        cur.append(i); cw += add
    lines.append(cur)
    age = t - st
    pop = 0.78 + 0.22 * back(age / 0.16) if st > 0.01 else 1.0
    lh = size * 1.12
    c.save(); c.translate(W / 2, CAP_Y); c.scale(pop, pop)
    y0 = -lh * (len(lines) - 1) / 2 + size * 0.36
    for li, ln in enumerate(lines):
        lw_ = sum(widths[i] for i in ln) + space * (len(ln) - 1)
        x = -lw_ / 2
        for i in ln:
            active = ch[i]['start'] - 0.05 <= t and (i + 1 >= len(ch) or t < ch[i + 1]['start'] - 0.05)
            c.move_to(x, y0 + li * lh); c.text_path(words[i])
            c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(22); c.set_source_rgb(0, 0, 0)
            c.stroke_preserve()
            c.set_source_rgb(*(rgb('FFE14D') if active else (1, 1, 1))); c.fill()
            x += widths[i] + space
    c.restore()


def render_frame(t):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    c.set_source_rgb(0, 0, 0); c.paint()
    c.save(); draw_scene(c, warp(t)); c.restore()
    captions(c, t)
    surf.flush()
    return surf


def render_chunk(args):
    idx, f0, f1 = args
    out = f'seg_{idx:02d}.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                          '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        s = render_frame(f / FPS)
        p.stdin.write(bytes(s.get_data()))
    p.stdin.close(); p.wait()
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'preview':
        for a in sys.argv[2:]:
            t = float(a)
            render_frame(t).write_to_png(f'prev/p_{t:06.2f}.png')
    elif sys.argv[1] == 'video':
        nseg = 16
        bounds = [round(NF * i / nseg) for i in range(nseg + 1)]
        jobs = [(i, bounds[i], bounds[i + 1]) for i in range(nseg)]
        with Pool(4) as pool:
            outs = pool.map(render_chunk, jobs)
        with open('segs.txt', 'w') as f:
            for o in outs:
                f.write(f"file '{o}'\n")
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', 'segs.txt', '-c', 'copy',
                        'video_silent.mp4'], check=True)
        print('done')
