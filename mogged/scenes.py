"""Scene functions (one per segment, each takes global time t) + overlays + frame compositor."""
import math, cairo
from toon import *
import toon
STYLE = toon.STYLE
from timeline import talk, speaking, CAPTIONS, COLORS

SAFE_TOP, SAFE_BOT, SAFE_RIGHT = int(H * .12), int(H * .80), 940
CAP_X, CAP_Y = 495, 1350
STAMPS = [(1.75, 0), (20.65, 1), (23.60, 2), (26.70, 3), (28.75, 4)]


# ============================================================================ camera / util
def cam(ctx, cx, cy, z, rot=0.0, sh=(0, 0)):
    ctx.translate(W / 2 + sh[0], H / 2 + sh[1]); ctx.scale(z, z); ctx.rotate(rot); ctx.translate(-cx, -cy)

SHAKES = [(1.75, 26, .5), (2.85, 16, .4), (7.55, 30, .6), (20.65, 18, .35), (23.6, 18, .35), (26.7, 18, .35),
          (28.75, 18, .35), (24.5, 22, .4), (34.05, 26, .45), (35.85, 14, .3), (37.55, 16, .3), (38.3, 14, .8),
          (38.75, 20, .6), (39.2, 22, 1.0), (45.5, 12, .3), (51.82, 26, .45), (57.0, 10, .5), (22.3, 22, .45)]
def shake(t, scale=1.0):
    x = y = 0.0
    for (t0, amp, d) in SHAKES:
        if t0 <= t < t0 + d:
            k = (1 - (t - t0) / d) ** 2 * amp * scale
            x += k * math.sin((t - t0) * 83 + t0); y += k * math.cos((t - t0) * 71 + t0 * 2)
    return (x, y)

def blink(t, period=4.0, phase=0.0):
    ph = ((t / period + phase) % 1.0) * period
    return 1.0 if ph < 0.1 else 0.0

def pblend(a, b, k):
    out = dict(a)
    for key, vb in b.items():
        va = a.get(key)
        if isinstance(vb, (int, float)) and isinstance(va, (int, float)) and not isinstance(vb, bool):
            out[key] = lerp(va, vb, k)
        elif isinstance(vb, tuple) and isinstance(va, tuple):
            out[key] = tuple(lerp(x, y, k) for x, y in zip(va, vb))
        elif isinstance(vb, dict) and isinstance(va, dict) and key == 'arms':
            arms = dict(va)
            for s2, ab in vb.items():
                aa = va.get(s2, (8, 6)); arms[s2] = (lerp(aa[0], ab[0], k), lerp(aa[1], ab[1], k))
            out[key] = arms
        else:
            out[key] = vb if (k >= .5 or va is None) else va
    return out

def piece_prop(col=hexc('#5cc8ff'), s=.9):
    return lambda ctx, h, ang: draw_puzzle_piece(ctx, h[0], h[1] - 26, s, col, -.3)

def cup_prop(label=None, hearts=0.0, lid_dy=0.0, lid_rot=0.0, lid=True, s=.7):
    return lambda ctx, h, ang: draw_cup(ctx, h[0] + 6, h[1] - 40, s, label, hearts, lid, 0, lid_dy, lid_rot)

def bag_prop(ctx, h, ang): draw_trash_bag(ctx, h[0], h[1] + 8, .9)

def jacket_prop(ctx, h, ang):
    ctx.save(); ctx.translate(h[0], h[1])
    shape(ctx, lambda: (ctx.move_to(-20, 0), ctx.curve_to(-80, 40, -90, 180, -50, 220), ctx.line_to(60, 220),
                        ctx.curve_to(90, 160, 70, 40, 20, 0), ctx.close_path()), hexc('#ff6a2b'), hexc('#d24a14'), hexc('#ffb38a', .8))
    for k in range(3):
        outline_only(ctx, lambda k=k: (ctx.move_to(-70, 60 + k * 50), ctx.curve_to(-20, 70 + k * 50, 30, 70 + k * 50, 75, 60 + k * 50)), 5, alpha(INK, .6))
    ctx.restore()

_PROBE = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))
def probe_hand(who, x, y, s, p, t, side):
    """World position of a character's hand (draws to a throwaway 1x1 surface)."""
    p = dict(p); p['props'] = {}
    return draw_guy(_PROBE, who, x, y, s, p, t)[side][0]

def group_paint(ctx, fn, a):
    if a <= 0: return
    if a >= 1: fn(); return
    ctx.push_group(); fn(); ctx.pop_group_to_source(); ctx.paint_with_alpha(a)


# ============================================================================ backgrounds
def city_window(ctx, x0, y0, x1, y1, t, night=True, rain=0.0, flash=0.0, truck=None):
    ctx.save(); ctx.new_path(); ctx.rectangle(x0, y0, x1 - x0, y1 - y0); ctx.clip()
    g = cairo.LinearGradient(0, y0, 0, y1)
    if night:
        g.add_color_stop_rgb(0, .05, .06, .2); g.add_color_stop_rgb(1, .27, .15, .42)
    else:
        g.add_color_stop_rgb(0, .45, .75, .98); g.add_color_stop_rgb(1, .85, .93, 1.0)
    ctx.set_source(g); ctx.paint()
    if night:
        ctx.new_path(); ctx.arc(x1 - 90, y0 + 90, 40, 0, TAU); src(ctx, hexc('#fff3c4')); ctx.fill()
        for i in range(30):
            sx, sy = x0 + (x1 - x0) * hsh('st', i), y0 + (y1 - y0) * .45 * hsh('sy', i)
            a = .4 + .4 * wave(t, [2, 3, 4, 5][i % 4], hsh('sp', i))
            ctx.new_path(); ctx.arc(sx, sy, 2.5, 0, TAU); src(ctx, hexc('#ffffff', a)); ctx.fill()
    else:
        for i in range(3):
            cx_ = x0 + (x1 - x0) * hsh('cl', i) + 10 * wave(t, 20, i * .3)
            for k in range(3):
                ctx.new_path(); ctx.arc(cx_ + k * 34, y0 + 70 + 40 * i, 30, 0, TAU)
            src(ctx, hexc('#ffffff', .9)); ctx.fill()
    n = 9
    for i in range(n):
        bw = (x1 - x0) / n * 1.3
        bx = x0 + i * (x1 - x0) / n - 20
        bh = (y1 - y0) * (.25 + .45 * hsh('bh', i, x0))
        col = hexc('#1b1838') if night else hexc('#8fa6c8')
        ctx.new_path(); ctx.rectangle(bx, y1 - bh, bw * .9, bh); src(ctx, col); ctx.fill()
        for r in range(int(bh // 30)):
            for c in range(3):
                on = hsh('w', i, r, c) > .45
                if not on: continue
                a = (.65 + .35 * wave(t, [3, 4, 5, 6][(r + c) % 4], hsh('wp', i, r, c))) if night else .5
                ctx.new_path(); ctx.rectangle(bx + 10 + c * bw * .27, y1 - bh + 14 + r * 30, bw * .16, 14)
                src(ctx, hexc('#ffd77a', a) if night else hexc('#dbe8ff', a)); ctx.fill()
    if truck is not None:
        tx, ty = truck
        shape(ctx, lambda: rrect(ctx, tx, ty - 150, 260, 150, 10), hexc('#ffffff'), hexc('#d8dbe6'))
        shape(ctx, lambda: rrect(ctx, tx + 260, ty - 100, 90, 100, 14), hexc('#ff8a3d'), hexc('#d9651f'))
        shape(ctx, lambda: rrect(ctx, tx + 285, ty - 88, 50, 40, 6), hexc('#9fd6ff'), lw=6)
        shape(ctx, lambda: rrect(ctx, tx, ty - 70, 260, 18, 0), hexc('#ff8a3d'), lw=5)
        plain_text(ctx, 'MOVING', tx + 130, ty - 110, 40, hexc('#2b3150'))
        for wx in (tx + 60, tx + 290):
            shape(ctx, lambda wx=wx: ellipse(ctx, wx, ty, 28, 28), hexc('#2a2a36'), lw=6)
    if rain > 0:
        ctx.set_line_width(3); src(ctx, hexc('#b8c8ff', .5 * rain))
        for i in range(60):
            rx = x0 + (x1 - x0) * hsh('rx', i)
            ry = y0 + ((hsh('ry', i) + t * 2.0) % 1.0) * (y1 - y0)
            ctx.new_path(); ctx.move_to(rx, ry); ctx.line_to(rx - 8, ry + 34); ctx.stroke()
    if flash > 0:
        ctx.new_path(); ctx.move_to(x0 + (x1 - x0) * .6, y0); ctx.line_to(x0 + (x1 - x0) * .5, y0 + (y1 - y0) * .35)
        ctx.line_to(x0 + (x1 - x0) * .58, y0 + (y1 - y0) * .38); ctx.line_to(x0 + (x1 - x0) * .42, y0 + (y1 - y0) * .8)
        ctx.set_line_width(8); src(ctx, hexc('#ffffff', flash)); ctx.stroke()
        src(ctx, hexc('#dfe6ff', .6 * flash)); ctx.paint()
    ctx.restore()
    # frame
    shape(ctx, lambda: (ctx.rectangle(x0 - 24, y0 - 24, x1 - x0 + 48, y1 - y0 + 48), ctx.rectangle(x1, y0, -(x1 - x0), y1 - y0)),
          hexc('#6b5a8c') if night else hexc('#f4efe6'), hexc('#4a3d66') if night else hexc('#cfc6b6'))
    ctx.set_line_width(16); src(ctx, hexc('#6b5a8c') if night else hexc('#f4efe6'))
    ctx.new_path(); ctx.move_to((x0 + x1) / 2, y0); ctx.line_to((x0 + x1) / 2, y1); ctx.move_to(x0, (y0 + y1) / 2); ctx.line_to(x1, (y0 + y1) / 2); ctx.stroke()
    outline_only(ctx, lambda: (ctx.move_to((x0 + x1) / 2 - 8, y0), ctx.line_to((x0 + x1) / 2 - 8, y1), ctx.move_to((x0 + x1) / 2 + 8, y0), ctx.line_to((x0 + x1) / 2 + 8, y1)), 4)
    shape(ctx, lambda: rrect(ctx, x0 - 40, y1 + 16, x1 - x0 + 80, 28, 6), hexc('#7a6a9c') if night else hexc('#ffffff'), hexc('#4a3d66') if night else hexc('#d6cec0'))


def lamp_level(t):
    return 1.0 + .035 * wave(t, .5) + .025 * wave(t, 1.2, .3) + .02 * wave(t, 7.5, .1)

def door(ctx, x0, y0, w, h, col, open_=0.0, inside=hexc('#120f22'), plate=None, light=0.0, shake_x=0.0):
    """Hinged on the left; open_ 0..1."""
    shape(ctx, lambda: rrect(ctx, x0 - 22, y0 - 22, w + 44, h + 22, 6), hexc('#efe2cf'), hexc('#c9b79c'))
    ctx.new_path(); ctx.rectangle(x0, y0, w, h); src(ctx, inside); ctx.fill()
    if light > 0:
        ctx.save(); ctx.new_path(); ctx.rectangle(x0, y0, w, h); ctx.clip()
        g = cairo.RadialGradient(x0 + w / 2, y0 + h * .45, 10, x0 + w / 2, y0 + h * .45, h * .8)
        g.add_color_stop_rgba(0, 1, .98, .85, light); g.add_color_stop_rgba(1, 1, .8, .3, light * .4)
        ctx.set_source(g); ctx.paint(); ctx.restore()
    ww = w * math.cos(open_ * 1.35)
    sk = 60 * math.sin(open_ * 1.35)
    def leaf():
        poly(ctx, [(x0 + shake_x, y0), (x0 + ww + shake_x, y0 - sk * .35), (x0 + ww + shake_x, y0 + h + sk * .35), (x0 + shake_x, y0 + h)])
    shape(ctx, leaf, col, mix(col, INK, .3), mix(col, WHITE, .3))
    if ww > w * .4:
        for (py, ph) in ((.08, .36), (.52, .38)):
            outline_only(ctx, lambda py=py, ph=ph: rrect(ctx, x0 + shake_x + ww * .15, y0 + h * py, ww * .7, h * ph, 10), 5, alpha(INK, .5))
        shape(ctx, lambda: ellipse(ctx, x0 + shake_x + ww * .86, y0 + h * .5, 16, 16), hexc('#ffd36b'), hexc('#c99a2e'), lw=6)
        if plate:
            shape(ctx, lambda: rrect(ctx, x0 + shake_x + ww * .5 - 46, y0 + h * .2 - 26, 92, 52, 10), hexc('#ffe9a8'), lw=5)
            plain_text(ctx, plate, x0 + shake_x + ww * .5, y0 + h * .2, 34, hexc('#2b2140'))


def apartment_bg(ctx, t, lamp=1.0, door_shake=0.0):
    src(ctx, hexc('#54446e')); ctx.paint()
    ctx.set_line_width(26)
    for i in range(-10, 30):
        ctx.new_path(); ctx.move_to(i * 90, -800); ctx.line_to(i * 90, 1600); src(ctx, hexc('#ffffff', .025)); ctx.stroke()
    ctx.new_path(); ctx.rectangle(-1200, 1560, 3600, 1200); src(ctx, hexc('#3b2b33')); ctx.fill()
    for i in range(-20, 40):
        ctx.new_path(); ctx.move_to(i * 140, 1560); ctx.line_to(i * 140 - 300, 2600); ctx.set_line_width(5); src(ctx, hexc('#000000', .2)); ctx.stroke()
    ctx.new_path(); ctx.rectangle(-1200, 1530, 3600, 34); src(ctx, hexc('#4b3b63')); ctx.fill()
    facets(ctx, -1200, -900, 2400, 1530, 170, seed='apw'); facets(ctx, -1200, 1564, 2400, 2800, 140, .1, 'apf')
    city_window(ctx, 600, 300, 1000, 860, t)
    door(ctx, -60, 560, 300, 1000, hexc('#7a4a2e'), 0, plate=None, shake_x=door_shake)
    # framed picture
    shape(ctx, lambda: rrect(ctx, 330, 360, 170, 140, 8), hexc('#f0d9a8'), hexc('#c7a970'))
    ctx.new_path(); ctx.rectangle(348, 378, 134, 104); src(ctx, hexc('#7fc8ff')); ctx.fill()
    ctx.new_path(); poly(ctx, [(348, 482), (400, 410), (440, 450), (482, 400), (482, 482)]); src(ctx, hexc('#4d9a6e')); ctx.fill()
    # floor lamp
    L = lamp * lamp_level(t)
    glow(ctx, 330, 760, 900, hexc('#ffb85a'), .42 * L)
    ctx.new_path(); ctx.move_to(330, 720); ctx.line_to(330, 1540); ctx.set_line_width(14); src(ctx, INK); ctx.stroke()
    shape(ctx, lambda: ellipse(ctx, 330, 1545, 70, 16), hexc('#3a3050'))
    shape(ctx, lambda: poly(ctx, [(270, 620), (390, 620), (430, 730), (230, 730)]), mix(hexc('#ffd88a'), hexc('#7a6a5a'), 1 - lamp), hexc('#e9b25e'), hexc('#fff3cf', .9))
    glow(ctx, 330, 735, 120, hexc('#fff1c2'), .55 * L)


def couch_back(ctx):
    shape(ctx, lambda: rrect(ctx, 120, 940, 860, 330, 70), hexc('#2f6f86'), hexc('#22526a'), hexc('#5aa3bd', .9), sd=(24, 20))
    for x in (130, 560):
        shape(ctx, lambda x=x: rrect(ctx, x, 1000, 410, 230, 50), hexc('#357c95'), hexc('#255b70'), hexc('#6db7cf', .7))
    shape(ctx, lambda: rrect(ctx, 110, 1180, 880, 150, 40), hexc('#2f6f86'), hexc('#22526a'), hexc('#5aa3bd', .8))

def couch_arms(ctx):
    for x in (60, 930):
        shape(ctx, lambda x=x: rrect(ctx, x, 1060, 120, 300, 50), hexc('#2b6479'), hexc('#1f4b5c'), hexc('#5aa3bd', .8))

PUZ_COLS = [hexc('#ff8a5b'), hexc('#ffb86b'), hexc('#ffd36b'), hexc('#7fd0ff'), hexc('#5aa8e6'), hexc('#3f6fbf'), hexc('#4d9a6e')]
def puzzle_mat(ctx, x0, y0, w, h, done=0.62, hole=None, t=0.0, skew=50):
    """Partially assembled puzzle on a table top, in slight perspective."""
    rows, cols = 7, 16
    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            if hsh('pz', idx) > done and not (r in (0, rows - 1) or c in (0, cols - 1)):
                continue
            if hole == (r, c): continue
            u0, u1 = c / cols, (c + 1) / cols
            v0, v1 = r / rows, (r + 1) / rows
            def P(u, v):
                return (x0 + skew * (1 - v) + u * (w - 2 * skew * (1 - v)), y0 + v * h)
            ky = v0 + .5 / rows
            col = PUZ_COLS[min(len(PUZ_COLS) - 1, int((ky + .15 * math.sin(u0 * 6)) * len(PUZ_COLS)))]
            ctx.new_path(); poly(ctx, [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)])
            src(ctx, col); ctx.fill_preserve(); ctx.set_line_width(2.5); src(ctx, alpha(INK, .45)); ctx.stroke()
    # loose pieces
    for i in range(10):
        px = x0 + w * (hsh('lx', i) * .9 + .05); py = y0 + h * (.35 + .65 * hsh('ly', i))
        ctx.save(); ctx.translate(px, py); ctx.scale(1, .55); ctx.rotate(hsh('lr', i) * 6)
        ctx.new_path(); ctx.rectangle(-12, -12, 24, 24); src(ctx, PUZ_COLS[i % 7]); ctx.fill_preserve(); ctx.set_line_width(3); src(ctx, INK); ctx.stroke()
        ctx.restore()

def puzzle_box(ctx, x, y, s, label='2000', open_lid=False, shine=0.0, t=0.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    def box(): rrect(ctx, -150, -95, 300, 190, 14)
    shape(ctx, box, hexc('#ffe9b8'), hexc('#e2c27e'))
    ctx.save(); ctx.new_path(); rrect(ctx, -132, -78, 264, 120, 8); ctx.clip()
    g = cairo.LinearGradient(0, -78, 0, 42); g.add_color_stop_rgb(0, 1, .55, .45); g.add_color_stop_rgb(1, 1, .85, .45)
    ctx.set_source(g); ctx.paint()
    ctx.new_path(); poly(ctx, [(-132, 42), (-60, -40), (-10, 10), (50, -60), (132, 42)]); src(ctx, hexc('#4b5fa8')); ctx.fill()
    ctx.new_path(); poly(ctx, [(-60, -40), (-40, -18), (-78, -20)]); src(ctx, WHITE); ctx.fill()
    ctx.restore()
    outline_only(ctx, lambda: rrect(ctx, -132, -78, 264, 120, 8), 5)
    plain_text(ctx, label + ' PIECES', 0, 70, 30, hexc('#2b2140'))
    if shine > 0:
        ctx.save(); ctx.new_path(); box(); ctx.clip()
        bx = -300 + ((t * .8) % 1.0) * 600
        ctx.new_path(); poly(ctx, [(bx, -120), (bx + 60, -120), (bx - 40, 120), (bx - 100, 120)]); src(ctx, hexc('#ffffff', .55 * shine)); ctx.fill()
        ctx.restore()
    ctx.restore()

def coffee_table(ctx, t, content='puzzle', box_shine=0.0):
    shape(ctx, lambda: poly(ctx, [(200, 1290), (880, 1290), (960, 1420), (120, 1420)]), hexc('#8a5a3a'), hexc('#6b4229'), hexc('#c08a5e', .9))
    shape(ctx, lambda: rrect(ctx, 120, 1416, 840, 56, 10), hexc('#6b4229'), hexc('#4e2f1c'))
    for x in (160, 890):
        shape(ctx, lambda x=x: rrect(ctx, x, 1468, 34, 100, 6), hexc('#4e2f1c'))
    if content == 'puzzle':
        puzzle_mat(ctx, 250, 1302, 560, 104, t=t, hole=(3, 9), skew=36)
        puzzle_box(ctx, 860, 1338, .42, '2000')
    elif content == 'box':
        puzzle_box(ctx, 540, 1340, .78, '2000', shine=box_shine, t=t)


# ============================================================================ couch shot (hook + ending share it)
MILO_COUCH = (560, 1232, 1.0)
P0 = dict(sit=True, hide_legs=True, arms={'L': (14, -58), 'R': (-24, 124)}, hands={'L': 'fist', 'R': 'fist'},
          lids=.42, look=(0, 0), brow=-.1, mouth='closed', turn=0.0, tilt=0.0, eye=1.0)

def cam_hook(t):
    """Frame-0 camera: slow push. Used at t>=0 and (as t-60) at the end so the loop is seamless."""
    return (560, 900, 1.45 + 0.03 * t)

def apartment_couch(ctx, t, pose, camv, content='puzzle', extra=None, before_table=None, door_shake=0.0, box_shine=0.0,
                    milo_draw=True, sh=(0, 0)):
    ctx.save(); cam(ctx, camv[0], camv[1], camv[2], camv[3] if len(camv) > 3 else 0, sh)
    apartment_bg(ctx, t, door_shake=door_shake)
    couch_back(ctx)
    if milo_draw:
        p = dict(pose); p.setdefault('props', {'R': piece_prop()})
        draw_guy(ctx, 'milo', MILO_COUCH[0], MILO_COUCH[1], MILO_COUCH[2], p, t)
    couch_arms(ctx)
    if before_table: before_table(ctx)
    coffee_table(ctx, t, content, box_shine)
    if extra: extra(ctx)
    ctx.restore()


def scene_hook(ctx, t):
    """0 - 3.5  Storytime. I got MOGGED... by MYSELF."""
    o = talk('milo', t)
    p = dict(P0); p['open'] = o; p['blink'] = blink(t, 5.0, .5)
    c = cam_hook(t)
    if t >= 1.72:
        k = back_out(seg(t, 1.72, 1.84), 1.4)
        c = (lerp(c[0], 560, k), lerp(c[1], 760, k), lerp(c[2], 1.9, k))
        p['brow'] = -.35; p['brow_angle'] = 10
    if t >= 2.80:
        k = back_out(seg(t, 2.80, 2.92), 1.6)
        c = (c[0], lerp(c[1], 730, k), lerp(c[2], 2.2, k), math.radians(-4) * k)
        p['twitch'] = 1.0; p['eye'] = 1.0 + .1 * k
    apartment_couch(ctx, t, p, c, sh=shake(t))
    a = pulse(t, 1.72, 3.5, .05, .3)
    speed_lines_radial(ctx, W / 2, 860, .55 * a * (1 - seg(t, 1.8, 2.4) * .6), t)


# ============================================================================ split screen party gag
def party_panel(ctx, t):
    g = cairo.LinearGradient(0, 0, 0, 960)
    g.add_color_stop_rgb(0, .12, .05, .3); g.add_color_stop_rgb(1, .55, .15, .45)
    ctx.set_source(g); ctx.paint()
    facets(ctx, -100, -100, 1200, 980, 150, .1, 'sky')
    # fireworks (period 1.5 s)
    for k in range(3):
        per = 1.5
        idx = int(math.floor(t / per + k / 3.0))
        ph = (t / per + k / 3.0) % 1.0
        fx = 120 + 800 * hsh('fx', idx % 40, k); fy = 140 + 260 * hsh('fy', idx % 40, k)
        col = [hexc('#ff4f7b'), hexc('#ffd21f'), hexc('#5cc8ff'), hexc('#7ef29a')][(idx + k) % 4]
        r = 40 + 170 * ease_out(ph)
        for i in range(16):
            a = TAU * i / 16
            ctx.new_path(); ctx.arc(fx + math.cos(a) * r, fy + math.sin(a) * r, 7 * (1 - ph) + 2, 0, TAU)
            src(ctx, alpha(col, 1 - ph)); ctx.fill()
    # skyline
    for i in range(12):
        bx = i * 100 - 20; bh = 200 + 260 * hsh('pb', i)
        ctx.new_path(); ctx.rectangle(bx, 760 - bh, 96, bh); src(ctx, hexc('#1a0f33')); ctx.fill()
        for r in range(int(bh // 34)):
            for c in range(3):
                if hsh('pw', i, r, c) > .5:
                    ctx.new_path(); ctx.rectangle(bx + 12 + c * 28, 760 - bh + 14 + r * 34, 14, 16)
                    src(ctx, hexc(['#ff5ea8', '#ffd76b', '#7ef2ff'][(r + c + i) % 3], .5 + .4 * wave(t, 2.0, hsh('pp', i, r)))); ctx.fill()
    # beams
    for k in range(3):
        ang = -TAU / 4 + .5 * wave(t, 3.0, k / 3)
        ctx.new_path(); ctx.move_to(200 + k * 340, 760)
        ctx.line_to(200 + k * 340 + math.cos(ang - .08) * 1200, 760 + math.sin(ang - .08) * 1200)
        ctx.line_to(200 + k * 340 + math.cos(ang + .08) * 1200, 760 + math.sin(ang + .08) * 1200)
        ctx.close_path(); src(ctx, hexc(['#ff5ea8', '#7ef2ff', '#ffd76b'][k], .18)); ctx.fill()
    # rooftop
    ctx.new_path(); ctx.rectangle(-10, 760, 1100, 220); src(ctx, hexc('#2a1846')); ctx.fill()
    ctx.new_path(); ctx.rectangle(-10, 750, 1100, 24); src(ctx, hexc('#4a2c70')); ctx.fill()
    # string lights
    ctx.new_path(); ctx.move_to(-10, 520); ctx.curve_to(300, 640, 700, 640, 1090, 520); ctx.set_line_width(4); src(ctx, INK); ctx.stroke()
    for i in range(14):
        u = i / 13
        x = -10 + 1100 * u; y = 520 + 4 * 120 * u * (1 - u) * 1.0
        on = .5 + .5 * wave(t, .6, i * .25)
        glow(ctx, x, y + 14, 34, hexc(['#ff5ea8', '#ffd76b', '#7ef2ff', '#7ef29a'][i % 4]), .7 * on)
        ctx.new_path(); ctx.arc(x, y + 14, 9, 0, TAU); src(ctx, hexc(['#ff5ea8', '#ffd76b', '#7ef2ff', '#7ef29a'][i % 4])); ctx.fill()
    # dancers (beat = 0.6 s = 100 BPM)
    for i in range(8):
        x = 70 + i * 128 + 10 * hsh('dx', i)
        b = abs(math.sin(TAU * (t / 1.2 + hsh('dp', i) * .5)))
        y = 900 - 30 * b
        col = hexc('#120a24')
        ctx.new_path(); ctx.arc(x, y - 190, 34, 0, TAU); src(ctx, col); ctx.fill()
        ctx.new_path(); rrect(ctx, x - 40, y - 155, 80, 150, 30); ctx.fill()
        up = wave(t, 1.2, hsh('da', i)) > 0
        for sgn in (-1, 1):
            ctx.new_path(); ctx.move_to(x + sgn * 30, y - 140)
            ctx.line_to(x + sgn * (60 + 20 * b), y - (260 if up else 60) - 20 * b)
            ctx.set_line_width(22); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()


def scene_split(ctx, t):
    """3.5 - 9.35  everybody goes out partying... except me. HUSS!"""
    freeze0, freeze1 = 7.55, 8.55
    tf = min(t, freeze0) if t < freeze1 else t - (freeze1 - freeze0)   # frozen action time
    full = ease_io(seg(t, 7.40, 7.60))              # bottom panel grows to full screen for the slam
    div = lerp(960, -40, full)
    # --- top: party
    ctx.save(); ctx.new_path(); ctx.rectangle(0, 0, W, div); ctx.clip()
    beat = 1 + .025 * max(0.0, math.cos(TAU * tf / .6)) ** 8          # 100 BPM thump
    pz = beat * (1 + .06 * seg(t, 3.6, 7.0))
    ctx.save(); ctx.translate(540, 480); ctx.scale(pz, pz); ctx.translate(-540, -480)
    ctx.translate(0, 120 * (1 - ease_out(seg(t, 3.45, 3.75))) - 60); party_panel(ctx, tf); ctx.restore()
    ctx.restore()
    # --- bottom: Milo + tiny desk lamp
    ctx.save(); ctx.new_path(); ctx.rectangle(0, div, W, H - div); ctx.clip()
    src(ctx, hexc('#171329')); ctx.paint()
    facets(ctx, 0, 0, W, H, 150, .1, 'den')
    zb = keys(t, [(3.5, 1.0), (6.9, 1.06), (7.02, 1.32, back_out), (7.3, 1.36), (7.55, 1.7, back_out), (8.55, 1.95, ease_out), (9.4, 1.6)])
    cyb = keys(t, [(3.5, 1440.0), (7.55, 1380.0, back_out), (8.6, 1360.0)])
    sh = shake(t)
    ctx.save(); ctx.translate(W / 2 + sh[0], cyb + sh[1]); ctx.scale(zb, zb); ctx.translate(-540, -1400)
    if full < 1:
        pass
    # desk + lamp
    glow(ctx, 700, 1330, 520, hexc('#ffcf7a'), .45 * lamp_level(t))
    shape(ctx, lambda: rrect(ctx, 120, 1520, 840, 60, 10), hexc('#7a4a2e'), hexc('#5a321c'), hexc('#b07a52', .8))
    lift = keys(tf, [(3.5, 0.0), (6.9, 0.0), (7.35, 1.0, ease_out), (7.55, 0.0, ease_in)])
    hunch = 1 - seg(tf, 7.3, 7.55)
    up = pulse(t, 5.1, 6.85, .25, .2)                                  # wistful glance up at the party
    p = dict(sit=True, hide_legs=True, lean=8 * hunch, tilt=10 * hunch * (1 - up) - 6 * up, look=(.1 + .3 * up, .9 * hunch * (1 - up) - .9 * up),
             lids=.25 + .15 * up, brow_angle=-14 * up, sweat=0,
             arms={'L': (20, -70), 'R': (lerp(20, 150, lift), lerp(-80, 10, lift))},
             hands={'R': 'fist'}, props={'R': piece_prop(hexc('#ffd36b'))}, mouth='closed', brow=.2)
    if t >= 7.55:
        p.update(arms={'L': (10, -60), 'R': (60, 40)}, lids=0, look=(0, -.1), tilt=-6, lean=-4, mouth='grin',
                 brow=.6, eye=1.15, eye_sparkle=1, blush=.6, props={})
        p['open'] = max(.6, talk('milo', t))
        if t > 8.55:
            p['arms'] = {'L': (150, 30 + 20 * wave(t, .6)), 'R': (150, 30 + 20 * wave(t, .6, .5))}
            p['bob'] = -20 * abs(wave(t, .6))
    draw_guy(ctx, 'milo', 540, 1800, 1.0, p, tf if t < freeze0 or t > freeze1 else t)
    # puzzle on desk (front), tiny lamp
    shape(ctx, lambda: poly(ctx, [(260, 1460), (820, 1460), (860, 1525), (220, 1525)]), hexc('#5a321c'))
    puzzle_mat(ctx, 250, 1462, 580, 60, done=1.0 if t >= 7.55 else .97, hole=None if t >= 7.55 else (3, 9), skew=26)
    shape(ctx, lambda: rrect(ctx, 880, 1400, 22, 122, 6), hexc('#3a3050'))
    shape(ctx, lambda: poly(ctx, [(840, 1360), (930, 1360), (950, 1410), (820, 1410)]), hexc('#ffd88a'), hexc('#e9b25e'))
    ctx.restore()
    if t >= 7.55:
        impact_burst(ctx, 540, 1480, 280 * ease_out(seg(t, 7.55, 7.75)), 1 - seg(t, 7.7, 8.0))
        confetti(ctx, 7.55, t, 90)
    ctx.restore()
    # divider
    if full < 1:
        ctx.new_path(); ctx.rectangle(-10, div - 10, W + 20, 20); src(ctx, WHITE); ctx.fill_preserve()
        ctx.set_line_width(6); src(ctx, INK); ctx.stroke()
        # labels
        a = pulse(t, 3.6, 7.4)
        group_paint(ctx, lambda: (text_center(ctx, 'THE CITY', 220, 300, 58, hexc('#ff5ea8'))), a)
        group_paint(ctx, lambda: (text_center(ctx, 'ME', 170, div + 90, 58, hexc('#7ef2ff'))), a)


# ============================================================================ hallway
HALL = dict(jaz=(220, 600), milo=(560, 600), win=(920, 560, 1260, 1000), m2=(1340, 600))

def hallway_bg(ctx, t, night=0.0, door_m2=0.0, door_m2_light=0.0, door_jaz=0.0, door_milo=0.0, flash=0.0, m2_shake=0.0):
    wall = mix(hexc('#e8c8a6'), hexc('#2a2f5c'), night)
    src(ctx, wall); ctx.paint()
    for i in range(-10, 40):
        ctx.new_path(); ctx.move_to(i * 110, -800); ctx.line_to(i * 110, 1250); ctx.set_line_width(40)
        src(ctx, hexc('#ffffff', .05 * (1 - night) + .02)); ctx.stroke()
    ctx.new_path(); ctx.rectangle(-1200, 1250, 4400, 310); src(ctx, mix(hexc('#b47c5c'), hexc('#1d2147'), night)); ctx.fill()
    ctx.new_path(); ctx.rectangle(-1200, 1236, 4400, 20); src(ctx, mix(hexc('#f3e3cf'), hexc('#3a4170'), night)); ctx.fill()
    ctx.new_path(); ctx.rectangle(-1200, 1560, 4400, 1200); src(ctx, mix(hexc('#8c2f3a'), hexc('#2a1430'), night)); ctx.fill()
    ctx.new_path(); ctx.rectangle(-1200, 1650, 4400, 30); src(ctx, mix(hexc('#e0b54a'), hexc('#5a4a2a'), night)); ctx.fill()
    facets(ctx, -1200, -900, 3200, 1236, 170, seed='hw'); facets(ctx, -1200, 1250, 3200, 1560, 120, seed='hwain')
    facets(ctx, -1200, 1560, 3200, 2800, 140, .1, 'hf')
    x0, y0, x1, y1 = HALL['win']
    city_window(ctx, x0, y0, x1, y1, t, night=night > .5, rain=night, flash=flash, truck=None if night > .5 else (x0 + 20, y1 - 30))
    door(ctx, HALL['jaz'][0], HALL['jaz'][1], 260, 960, hexc('#3f7fbf'), door_jaz, plate='4B')
    door(ctx, HALL['milo'][0], HALL['milo'][1], 260, 960, hexc('#7a4a2e'), door_milo, plate='4C')
    door(ctx, HALL['m2'][0], HALL['m2'][1], 260, 960, hexc('#2c2c40'), door_m2, plate='4D', light=door_m2_light, shake_x=m2_shake)
    for sx in (510, 1290):
        glow(ctx, sx, 520, 220, hexc('#ffd88a'), .35 + .25 * night)
        shape(ctx, lambda sx=sx: rrect(ctx, sx - 30, 480, 60, 80, 20), hexc('#ffe3a3'), hexc('#d9b062'))
    if night > 0:
        ctx.save(); ctx.set_operator(cairo.OPERATOR_MULTIPLY); src(ctx, mix(hexc('#ffffff'), hexc('#5a6ab8'), night * .6)); ctx.paint(); ctx.restore()
    if flash > 0:
        src(ctx, hexc('#e8eeff', .55 * flash)); ctx.paint()

def light_beam(ctx, x, y, w, h, a, t):
    if a <= 0: return
    ctx.save()
    g = cairo.LinearGradient(x, 0, x + w * 1.8, 0)
    g.add_color_stop_rgba(0, 1, .95, .7, .75 * a); g.add_color_stop_rgba(1, 1, .9, .5, 0)
    ctx.new_path(); poly(ctx, [(x, y), (x + w, y), (x + w * 2.2, y + h + 400), (x - w * 1.2, y + h + 400)])
    ctx.set_source(g); ctx.fill()
    ctx.restore()
    for i in range(10):
        ph = (t * 1.5 + hsh('wl', i)) % 1.0
        yy = y + h * hsh('wy', i)
        xx = x - 100 + ph * 900
        ctx.new_path(); ctx.move_to(xx, yy); ctx.curve_to(xx + 60, yy - 20, xx + 120, yy + 20, xx + 200, yy)
        ctx.set_line_width(5); src(ctx, hexc('#ffffff', .6 * a * math.sin(math.pi * ph))); ctx.stroke()

MILO_H = (900, 1560, 1.0)
M2_H = (1420, 1560, 1.0)

def head_world(who, base, p=None):
    from toon import CFG
    x, y, s = base
    return (x, y + CFG[who]['head_y'] * s)

def mole_world(who, base, turn=0.0):
    hx, hy = head_world(who, base)
    k, oy = (1.32, -34) if STYLE == 'avatar' else (1.0, 0)
    return (hx + (66 * (1 - .1 * abs(turn)) + turn * 46) * k * base[2], hy + (42 * k + oy) * base[2])


def scene_hallway(ctx, t):
    """9.35 - 17.95  the new neighbor."""
    door_open = ease_io(seg(t, 10.15, 11.0))
    beam = pulse(t, 10.2, 12.4, .3, .8)
    m2x = keys(t, [(10.6, 1470.0), (11.4, M2_H[0], ease_out)])
    # Milo pose
    froze = seg(t, 11.0, 11.15)
    mp = dict(arms={'L': (10, 10), 'R': (12, 12)}, hands={}, props={'R': bag_prop}, lids=.2, look=(.6, 0),
              mouth='closed', blink=blink(t, 4.0, .2), turn=.35)
    walk_ph = None
    mx = keys(t, [(9.35, 760.0), (10.1, MILO_H[0], ease_out)])
    if t < 10.1: mp['walk'] = (t * 1.6) % 1.0; mp['bob'] = -10 * abs(wave(t, .625))
    if froze > 0:
        mp.update(eye=lerp(1, 1.7, back_out(froze)), mouth='o', open=.4, look=(.9, -.1), lids=0, brow=.6, sweat=1.2 * froze,
                  arms={'L': (30, 40), 'R': (12, 12)}, turn=.5)
    if 11.5 <= t < 13.3:
        mp['twitch'] = 1.0 if t > 12.7 else 0.0
        mp['sweat'] = 2
    if 13.3 <= t < 14.6:
        mp.update(eye=1.2, mouth='frown', lids=.35, look=(1, 0))
    if t >= 14.6:
        mp.update(eye=1.3, look=(-1, 0), turn=-.4, mouth='o', open=.2)
    if t >= 16.3:
        mp.update(look=(1, 0), turn=.5, mouth='wavy', sweat=1.5)
    # Milo 2.0 pose
    o2 = talk('milo2', t)
    m2p = dict(hair_wind=1.0, lids=.32, mouth='smirk', open=o2, look=(-.4, 0), turn=-.25, aura=1.0 if t > 10.4 else 0.0,
               arms={'L': (14, 10), 'R': (16, 8)}, hands={}, blink=blink(t, 5.0, .7), brow=.1)
    if t < 11.4 and t > 10.6:
        m2p['walk'] = (t * 1.2) % 1.0; m2p['stride'] = .6
    if 16.3 <= t < 17.4:
        k = back_out(seg(t, 16.3, 16.45))
        m2p.update(arms={'L': (lerp(14, 38, k), lerp(10, 72, k)), 'R': (lerp(16, 38, k), lerp(8, 72, k))},
                   hands={'L': 'gun', 'R': 'gun'}, lids=.4, mouth='smirk', turn=-.1, look=(-.6, 0))
    # Jaz
    jaz_out = ease_out(seg(t, 14.6, 14.85))
    jo = talk('jaz', t)
    jp = dict(mouth='o', open=max(jo, .3 if t > 14.75 else 0), eye=1.25 + .25 * pulse(t, 15.3, 16.2), look=(1, 0), turn=.35,
              arms={'L': (40, 118), 'R': (40, 118)}, hands={'L': 'open', 'R': 'open'}, blush=.8, hair_bounce=1.0,
              lean=-14 * (1 - jaz_out) + 6, dx=-300 * (1 - jaz_out))
    # camera plan
    C = [(9.35, (800.0, 1040.0, 1.1)), (10.1, (1060.0, 960.0, 1.12)), (10.45, (1360.0, 1000.0, 1.15)),
         (11.4, (1300.0, 980.0, 1.08))]
    c = keys(t, [(a, b) for a, b in C])
    hm, h2 = head_world('milo', (mx, 1560, 1)), head_world('milo2', (m2x, 1560, 1))
    snaps = [(11.5, (hm[0], hm[1] + 40, 2.1)), (12.1, (h2[0], h2[1] + 40, 2.1)), (12.7, (hm[0], hm[1] + 40, 2.4)),
             (13.3, (1150.0, 1080.0, 1.0)), (14.6, (380.0, 1000.0, 1.45)), (16.3, (h2[0] - 40, h2[1] + 260, 1.35))]
    for ts, cv in snaps:
        if t >= ts:
            k = back_out(seg(t, ts, ts + .12), 1.3)
            prev = c
            c = tuple(lerp(a, b, k) for a, b in zip(prev, cv))
    sh = shake(t)
    def world():
        hallway_bg(ctx, t, door_m2=door_open, door_m2_light=beam, door_jaz=ease_out(seg(t, 14.55, 14.75)) * .9)
        light_beam(ctx, HALL['m2'][0], HALL['m2'][1], 260, 960, beam, t)
        if t >= 14.5:
            draw_guy(ctx, 'jaz', HALL['jaz'][0] + 150, 1560, 1.0, jp, t)
        if t >= 10.5:
            draw_guy(ctx, 'milo2', m2x, 1560, 1.0, m2p, t)
        draw_guy(ctx, 'milo', mx, 1560, 1.0, mp, t)
        # mystery marks
        a = pulse(t, 11.2, 13.2)
        if a > 0:
            for k2 in range(3):
                onomatopoeia(ctx, '?', hm[0] - 120 + k2 * 120, hm[1] - (300 if STYLE == 'avatar' else 230) - 20 * wave(t, .6, k2 / 3), 110, a, rot=(k2 - 1) * .2, col=hexc('#7ef2ff'))
        a = pulse(t, 13.9, 15.0, .08, .2)
        if a > 0:
            ctx.save(); ctx.translate(h2[0], h2[1] - 300); ctx.scale(back_out(seg(t, 13.9, 14.05)), back_out(seg(t, 13.9, 14.05)))
            group_paint(ctx, lambda: (shape(ctx, lambda: rrect(ctx, -170, -55, 340, 110, 30), hexc('#ffcf3a'), hexc('#e0a800')),
                                      plain_text(ctx, 'UPDATED  v2.0', 0, 0, 46, INK)), a)
            ctx.restore()
    if 17.38 <= t < 17.92:
        # mole glint split screen: same mole, both faces
        g = pulse(t, 17.42, 17.9, .06, .2)
        for side, (who, base) in enumerate((('milo', (mx, 1560, 1)), ('milo2', (m2x, 1560, 1)))):
            ctx.save(); ctx.new_path(); ctx.rectangle(side * W / 2, 0, W / 2, H); ctx.clip()
            mw = mole_world(who, base, mp['turn'] if who == 'milo' else m2p['turn'])
            ctx.save(); ctx.translate(W / 4 + side * W / 2 - W / 2, 0)
            cam(ctx, mw[0] - 20, mw[1] - 40, 3.2 + .3 * seg(t, 17.38, 17.92))
            hallway_bg(ctx, t, door_m2=1, door_m2_light=0)
            if who == 'milo':
                draw_guy(ctx, 'milo', mx, 1560, 1.0, dict(mp, glint=g), t)
            else:
                draw_guy(ctx, 'milo2', m2x, 1560, 1.0, dict(m2p, glint=g, open=0, aura=.4), t)
            ctx.restore(); ctx.restore()
        ctx.new_path(); ctx.rectangle(W / 2 - 8, 0, 16, H); src(ctx, WHITE); ctx.fill_preserve(); ctx.set_line_width(5); src(ctx, INK); ctx.stroke()
        return
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh); world(); ctx.restore()
    for ts in (11.5, 12.1, 12.7, 14.6, 16.3):
        speed_lines_radial(ctx, W / 2, H / 2 - 100, .5 * (1 - seg(t, ts, ts + .35)) * (t >= ts), t)


# ============================================================================ montage
def coffee_bg(ctx, t):
    src(ctx, hexc('#2f7d73')); ctx.paint()
    for i in range(-4, 16):
        ctx.new_path(); ctx.rectangle(i * 120, -400, 60, 2000); src(ctx, hexc('#ffffff', .04)); ctx.fill()
    facets(ctx, -600, -600, 1700, 2600, 160, seed='cof')
    shape(ctx, lambda: rrect(ctx, 140, 330, 800, 340, 20), hexc('#26262e'), hexc('#18181e'))
    for r in range(5):
        ctx.new_path(); ctx.move_to(190, 420 + r * 52); ctx.line_to(190 + 260 + 120 * hsh('m', r), 420 + r * 52)
        ctx.move_to(600, 420 + r * 52); ctx.line_to(600 + 200 * hsh('n', r), 420 + r * 52)
        ctx.set_line_width(12); src(ctx, hexc('#f4f1e8', .75)); ctx.stroke()
    plain_text(ctx, 'COFFEE', 540, 370, 40, hexc('#ffd36b'))
    for lx in (300, 780):
        ctx.new_path(); ctx.move_to(lx, -100); ctx.line_to(lx, 220); ctx.set_line_width(5); src(ctx, INK); ctx.stroke()
        glow(ctx, lx, 260, 200, hexc('#ffd88a'), .5)
        shape(ctx, lambda lx=lx: (ctx.move_to(lx - 60, 260), ctx.curve_to(lx - 60, 200, lx + 60, 200, lx + 60, 260), ctx.close_path()), hexc('#ffb84a'), hexc('#d98a1a'))
    shape(ctx, lambda: rrect(ctx, 760, 820, 220, 220, 20), hexc('#c9ccd6'), hexc('#8d91a0'), hexc('#ffffff', .8))
    shape(ctx, lambda: rrect(ctx, 800, 1040, 140, 30, 6), hexc('#8d91a0'))

def coffee_counter(ctx):
    shape(ctx, lambda: rrect(ctx, -100, 1150, 1280, 60, 10), hexc('#e9d2b0'), hexc('#c7ab83'), hexc('#ffffff', .6))
    shape(ctx, lambda: rrect(ctx, -100, 1206, 1280, 500, 0), hexc('#8a5a3a'), hexc('#6b4229'))
    for i in range(10):
        ctx.new_path(); ctx.move_to(i * 130, 1210); ctx.line_to(i * 130, 1700); ctx.set_line_width(6); src(ctx, hexc('#000000', .15)); ctx.stroke()

def scene_coffee(ctx, t):
    """17.95 - 20.95  barista: MYLO vs hearts."""
    sh = shake(t)
    hc = probe_hand('milo', 260, 1900, .95, dict(lids=.5, arms={'L': (10, 10), 'R': (22, 118)}), t, 'R')
    cx_, cy_ = hc[0] - 40, hc[1] - 90
    c = keys(t, [(17.95, (430.0, 1150.0, 1.2)), (18.75, (430.0, 1150.0, 1.25)), (18.9, (cx_, cy_, 2.3), back_out),
                 (19.45, (cx_, cy_ - 10, 2.45)), (19.55, (640.0, 1120.0, 1.2), back_out), (20.95, (640.0, 1110.0, 1.28))])
    hearts = ease_io(seg(t, 19.6, 20.2))
    see_m2 = seg(t, 19.5, 19.6)
    bp = dict(lids=.6 if see_m2 < 1 else 0.0, look=(0, .9) if see_m2 < 1 else (.8, -.2), mouth='closed' if see_m2 < 1 else 'grin',
              arms={'L': (30, 60), 'R': (lerp(20, 70, seg(t, 18.0, 18.4)) if t < 19.5 else 50, 40)}, blush=1.0 * see_m2,
              eye=1.0 + .4 * see_m2, eye_sparkle=see_m2, tilt=-8 * see_m2, turn=.3 * see_m2)
    cupx = keys(t, [(17.95, 470.0), (18.35, 470.0), (18.75, 300.0, back_out)])
    mp = dict(lids=.5, look=(.3, .4), mouth='closed', arms={'L': (10, 10), 'R': (22, 118)}, hands={}, turn=.2, brow=-.2)
    if t >= 19.55:
        mp.update(look=(1, 0), turn=.5, sweat=1, mouth='frown')
    o2 = talk('milo2', t)
    m2p = dict(hair_wind=1, lids=.3, mouth='smirk', open=o2, look=(-.8, 0), turn=-.4, arms={'L': (14, 10), 'R': (30, 60)},
               props={'R': cup_prop('MILO', hearts, s=.75)}, aura=1.0 if t > 19.45 else 0, walk=None)
    m2x = keys(t, [(19.3, 1150.0), (19.6, 800.0, ease_out)])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    coffee_bg(ctx, t)
    draw_guy(ctx, 'barista', 560, 1560, .88, bp, t)
    coffee_counter(ctx)
    if t < 18.75:
        draw_cup(ctx, cupx, 1100, .8, 'MYLO')
    draw_guy(ctx, 'milo', 260, 1900, .95, dict(mp, props={'R': cup_prop('MYLO', s=.75)} if t >= 18.75 else {}), t)
    if t >= 19.3:
        draw_guy(ctx, 'milo2', m2x, 1900, .95, m2p, t)
    if see_m2 > 0:
        for k in range(7):
            ph = (t * .8 + hsh('fh', k)) % 1.0
            heart(ctx, 560 + (hsh('hx2', k) - .5) * 400, 900 - ph * 400, 22 + 10 * hsh('hz', k), hexc('#ff4f7b'), a=math.sin(math.pi * ph) * see_m2)
    ctx.restore()
    speed_lines_radial(ctx, W / 2, H / 2, .45 * (1 - seg(t, 18.9, 19.3)) * (t >= 18.9), t)


def rack(ctx, x, y, s, rot=0.0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s)
    for sx in (-130, 130):
        shape(ctx, lambda sx=sx: rrect(ctx, sx - 14, -560, 28, 560, 8), hexc('#9aa0ab'), hexc('#6f7581'))
    shape(ctx, lambda: rrect(ctx, -170, -16, 340, 26, 8), hexc('#6f7581'))
    for row in range(4):
        yy = -470 + row * 120
        shape(ctx, lambda yy=yy: rrect(ctx, -150, yy - 6, 300, 12, 4), hexc('#c9ccd6'))
        for sx in (-1, 1):
            for k in range(2):
                shape(ctx, lambda yy=yy, sx=sx, k=k: ellipse(ctx, sx * (70 + k * 26), yy, 16, 52 - k * 10), hexc('#2a2a36'), hexc('#121219'), hexc('#6a6a80', .8), lw=6)
    ctx.restore()

def scene_gym(ctx, t):
    """20.95 - 23.95"""
    sh = shake(t)
    src(ctx, hexc('#454b62')); ctx.paint()
    c = keys(t, [(20.95, (360.0, 1150.0, 1.4)), (22.15, (380.0, 1150.0, 1.5)), (22.25, (660.0, 1000.0, 1.0), back_out), (22.8, (600.0, 1060.0, .95)), (23.95, (560.0, 1080.0, 1.02))])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    shape(ctx, lambda: rrect(ctx, 60, 360, 960, 760, 10), hexc('#cfe3f0'), hexc('#a8c2d4'), hexc('#ffffff', .7))
    for i in range(4):
        ctx.new_path(); ctx.move_to(200 + i * 200, 380); ctx.line_to(120 + i * 200, 1100); ctx.set_line_width(26); src(ctx, hexc('#ffffff', .25)); ctx.stroke()
    ctx.new_path(); ctx.rectangle(-800, 1560, 2800, 900); src(ctx, hexc('#24262e')); ctx.fill()
    facets(ctx, -800, -600, 2000, 2600, 160, seed='gym')
    plain_text(ctx, 'NO PAIN NO GAIN', 540, 300, 44, hexc('#ffd21f'))
    strain = wave(t, .1) * 6
    curl = ease_io(seg(t, 22.0, 22.35)) * (1 - .4 * ease_io(seg(t, 22.6, 23.2)))
    mp = dict(lids=0, eye=1.4, look=(0, -.6), mouth='teeth', red=ease_in(seg(t, 21.0, 21.9)), steam=seg(t, 21.3, 21.6), sweat=2,
              arms={'L': (40, 120), 'R': (40, 120)}, hands={}, stance=40, squash=.94 + .02 * wave(t, .2), dx=strain, brow=.5, brow_angle=-15)
    if t >= 22.3:
        mp.update(look=(1, 0), turn=.4, mouth='o', open=.5, eye=1.6, red=.4, steam=0)
    draw_guy(ctx, 'milo', 330, 1560, 1.0, mp, t)
    # the empty bar he can't lift
    bx0, by0 = 330 + strain, 1560 - 470 - 10 * wave(t, .2)
    shape(ctx, lambda: rrect(ctx, bx0 - 300, by0 - 9, 600, 18, 8), hexc('#c9ccd6'), hexc('#8d91a0'))
    o2 = talk('milo2', t)
    m2p = dict(hair_wind=1, lids=.35, mouth='smirk', open=o2, look=(-.7, 0), turn=-.3, aura=1,
               arms={'L': (10, 10), 'R': (lerp(20, 60, curl), lerp(20, 140, curl))}, hands={'R': 'fist'}, arm_order=('R', 'L'))
    hp = draw_guy(ctx, 'milo2', 800, 1560, 1.0, m2p, t)
    hx, hy = hp['R'][0]
    rack(ctx, hx + 10, lerp(1560, hy + 70, curl), .72, rot=-.08 * curl)
    if t >= 22.3: onomatopoeia(ctx, 'CLANK!', hx - 40, hy - 520, 96, pulse(t, 22.3, 23.2), .12, hexc('#ffd21f'))
    if t >= 22.3:
        impact_burst(ctx, hx, hy - 100, 160 * ease_out(seg(t, 22.3, 22.45)), 1 - seg(t, 22.45, 22.7))
    ctx.restore()


def scene_elevator(ctx, t):
    """23.95 - 26.95"""
    sh = shake(t)
    src(ctx, hexc('#b9b2d6')); ctx.paint()
    c = keys(t, [(23.95, (540.0, 1150.0, 1.1)), (24.35, (560.0, 1060.0, 1.15)), (24.48, (560.0, 1000.0, 1.7), back_out),
                 (25.15, (560.0, 1010.0, 1.75)), (25.3, (600.0, 1150.0, 1.08), back_out), (26.95, (600.0, 1150.0, 1.12))])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    for i in range(-4, 16):
        ctx.new_path(); ctx.rectangle(i * 140, -400, 70, 2000); src(ctx, hexc('#ffffff', .06)); ctx.fill()
    ctx.new_path(); ctx.rectangle(-800, 1560, 2800, 900); src(ctx, hexc('#6a5f8a')); ctx.fill()
    facets(ctx, -800, -600, 2000, 2600, 160, seed='elv')
    gap = keys(t, [(23.95, 220.0), (24.2, 220.0), (24.5, 0.0, ease_in), (25.25, 0.0), (25.6, 240.0, back_out)])
    x0, y0, w, h = 300, 640, 480, 920
    shape(ctx, lambda: rrect(ctx, x0 - 40, y0 - 40, w + 80, h + 40, 10), hexc('#d6dbe6'), hexc('#a7adbd'))
    ctx.new_path(); ctx.rectangle(x0, y0, w, h); src(ctx, hexc('#fff3cf')); ctx.fill()
    glow(ctx, x0 + w / 2, y0 + h / 2, 500, hexc('#fff3b0'), .6 * seg(gap, 0, 200) * (t > 25))
    for sgn in (-1, 1):
        def leaf(sgn=sgn):
            if sgn < 0: ctx.rectangle(x0, y0, w / 2 - gap / 2, h)
            else: ctx.rectangle(x0 + w / 2 + gap / 2, y0, w / 2 - gap / 2, h)
        shape(ctx, leaf, hexc('#c9ccd6'), hexc('#9298a8'), hexc('#ffffff', .8))
    # floor indicator
    shape(ctx, lambda: rrect(ctx, x0 + w / 2 - 80, y0 - 150, 160, 70, 20), hexc('#26262e'))
    plain_text(ctx, '4', x0 + w / 2, y0 - 115, 44, hexc('#ff5e5e') if t < 25.2 else hexc('#7ef29a'))
    # Milo runs in, door shuts on his face, he slides down
    mx = keys(t, [(23.95, -150.0), (24.45, 430.0, ease_in)])
    slide = ease_in(seg(t, 24.7, 25.3))
    mp = dict(walk=(t * 2.6) % 1.0, stride=1.2, lean=-10, mouth='open', open=.4, eye=1.3, look=(1, 0), turn=.6, lids=0,
              arms={'L': (60, 40), 'R': (70, 30 + 20 * wave(t, .4))}, hands={'R': 'open'})
    if t >= 24.45:
        mp = dict(squash=.82, lean=0, mouth='wavy', eye=1.0, look=(0, 0), turn=0, lids=.1, arms={'L': (30, 20), 'R': (30, 20)},
                  hands={'L': 'open', 'R': 'open'}, red=.5, head_dx=0)
        if slide > 0:
            mp.update(squash=.82 - .35 * slide, lean=-20 * slide, lids=.6, mouth='frown')
    ctx.save()
    if t >= 24.45:
        ctx.translate(0, 300 * slide)
    draw_guy(ctx, 'milo', mx if t < 24.45 else 470, 1560, 1.0, mp, t)
    ctx.restore()
    if t >= 24.5:
        impact_burst(ctx, 540, 960, 170 * ease_out(seg(t, 24.5, 24.62)), 1 - seg(t, 24.6, 24.85))
        for k in range(3):
            a = TAU * (t * .8 + k / 3)
            sparkle(ctx, 470 + math.cos(a) * 120, 760 + math.sin(a) * 30, 18, (t < 25.3) * 1.0, col=hexc('#ffe36b'))
    o2 = talk('milo2', t)
    m2x = keys(t, [(24.9, 1250.0), (25.35, 760.0, ease_out)])
    m2p = dict(hair_wind=1, lids=.3, mouth='smirk', open=o2, look=(-.9, .4), turn=-.45, aura=1, walk=(t * 1.4) % 1.0 if t < 25.35 else None,
               arms={'L': (12, 10), 'R': (14, 10)})
    if t >= 24.9:
        draw_guy(ctx, 'milo2', m2x, 1560, 1.0, m2p, t)
    if t >= 25.25:
        onomatopoeia(ctx, 'DING!', 540, 470, 90, pulse(t, 25.25, 26.0), .1, hexc('#7ef29a'))
    ctx.restore()


def scene_mirror(ctx, t):
    """26.95 - 29.97  even my reflection..."""
    sh = shake(t)
    src(ctx, hexc('#9fd3cf')); ctx.paint()
    c = keys(t, [(26.95, (540.0, 980.0, 1.05)), (27.9, (560.0, 960.0, 1.15)), (28.15, (600.0, 860.0, 1.45), back_out), (29.97, (590.0, 900.0, 1.4))])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    for i in range(-6, 16):
        for j in range(-4, 24):
            ctx.new_path(); ctx.rectangle(i * 110 + 4, j * 110 + 4, 102, 102); src(ctx, hexc('#ffffff', .18)); ctx.fill()
    facets(ctx, -600, -600, 1700, 2600, 150, .06, 'bath')
    mx0, my0, mx1, my1 = 130, 300, 950, 1360
    shape(ctx, lambda: rrect(ctx, mx0 - 30, my0 - 30, mx1 - mx0 + 60, my1 - my0 + 60, 40), hexc('#f2d27a'), hexc('#c9a24a'), hexc('#fff3c4', .9))
    ctx.save(); ctx.new_path(); rrect(ctx, mx0, my0, mx1 - mx0, my1 - my0, 24); ctx.clip()
    src(ctx, hexc('#86bdb9')); ctx.paint()
    for i in range(-2, 12):
        for j in range(0, 16):
            ctx.new_path(); ctx.rectangle(mx0 + i * 100 + 4, my0 + j * 100 + 4, 92, 92); src(ctx, hexc('#ffffff', .12)); ctx.fill()
    # window in the reflection, Milo 2.0 outside
    wx0, wy0, wx1, wy1 = 600, 380, 900, 760
    ctx.save(); ctx.new_path(); ctx.rectangle(wx0, wy0, wx1 - wx0, wy1 - wy0); ctx.clip()
    g = cairo.LinearGradient(0, wy0, 0, wy1); g.add_color_stop_rgb(0, .45, .75, .98); g.add_color_stop_rgb(1, .85, .93, 1)
    ctx.set_source(g); ctx.paint()
    ctx.new_path(); ctx.rectangle(wx0, wy1 - 60, 400, 60); src(ctx, hexc('#7bc47f')); ctx.fill()
    o2 = talk('milo2', t)
    draw_guy(ctx, 'milo2', 760, wy1 + 300, .55, dict(hair_wind=1, lids=.35, mouth='smirk', open=o2, aura=1, look=(-.5, .2),
                                                       arms={'L': (110, 80), 'R': (110, 80)}, hands={'L': 'fist', 'R': 'fist'}), t)
    ctx.restore()
    shape(ctx, lambda: (ctx.rectangle(wx0 - 14, wy0 - 14, wx1 - wx0 + 28, wy1 - wy0 + 28), ctx.rectangle(wx1, wy0, -(wx1 - wx0), wy1 - wy0)), hexc('#f4efe6'), hexc('#cfc6b6'))
    # the reflection
    turn = keys(t, [(26.95, 0.0), (27.45, 0.0), (27.75, 1.0, back_out)])
    thumbs = ease_out(seg(t, 28.05, 28.25))
    rp = dict(lids=.35, look=(lerp(0, 1, turn), lerp(0, -.6, turn)), turn=turn, tilt=-8 * turn, mouth='smile' if turn > .5 else 'closed',
              arms={'L': (10, 10), 'R': (lerp(10, 100, thumbs), lerp(10, 80, thumbs))}, hands={'R': 'thumb' if thumbs > .1 else 'fist'},
              eye_sparkle=thumbs, blush=.5 * turn)
    draw_guy(ctx, 'milo', 430, 1640, 1.05, rp, t)
    if thumbs > 0:
        sparkle(ctx, 640, 840, 40 * thumbs, thumbs)
    # glass sheen
    ctx.new_path(); poly(ctx, [(mx0 + 80, my0), (mx0 + 180, my0), (mx0 - 60, my1), (mx0 - 160, my1)]); src(ctx, hexc('#ffffff', .14)); ctx.fill()
    ctx.restore()
    shape(ctx, lambda: rrect(ctx, 60, 1380, 960, 80, 14), hexc('#ffffff'), hexc('#d5dbe3'))
    # real Milo (back of head) + reaction
    back_of_head(ctx, 470, 1560, 1.12, t)
    a = pulse(t, 27.6, 29.9)
    onomatopoeia(ctx, '?!', 660, 1330, 120, a, .15, hexc('#ff5e5e'))
    ctx.restore()


# ============================================================================ nonchalant
def scene_nonchalant(ctx, t):
    """29.97 - 38.25  acting nonchalant"""
    sh = shake(t)
    # cast positions
    m2x = keys(t, [(30.8, 1420.0), (36.3, 1180.0, lambda x: x), (38.3, 760.0, lambda x: x)])
    jx = m2x + 210
    walking = t > 30.8
    mx = 760.0
    fall = 0.0
    mp = dict(lids=.15, look=(1, 0), turn=.45, mouth='closed', arms={'L': (10, 10), 'R': (30, 70)}, hands={}, props={'R': cup_prop()},
              blink=blink(t, 4.0), brow=0)
    if 31.1 <= t < 33.0:
        k = back_out(seg(t, 31.1, 31.25))
        mp.update(eye=1 + .6 * k, sweat=2 * k, mouth='o', open=.3, steam=.6 * pulse(t, 31.6, 32.8), look=(1, 0), turn=.5)
    if 33.0 <= t < 34.3:      # lean on wall that isn't there
        lean = keys(t, [(33.0, 0.0), (33.3, -12.0, ease_out), (33.62, -14.0), (34.02, -92.0, ease_in), (34.3, -92.0)])
        mp.update(lean=lean, lids=.5, mouth='smirk', look=(1, 0), turn=.3, arms={'L': (95, 70), 'R': (30, 70)})
        if t > 33.62: mp.update(eye=1.8, mouth='o', open=.6, lids=0, arms={'L': (150, 30), 'R': (150, 20)})
        if t > 34.02: mp.update(squash=.9, eye=1.2, mouth='wavy', lids=.4)
    if 34.3 <= t < 35.15:     # whistle -> squeak
        k = back_out(seg(t, 34.3, 34.5))
        mp.update(lean=lerp(-92, 0, k), mouth='pucker', lids=.45, look=(.2, -.5), turn=.2, brow=.4)
    if 35.15 <= t < 36.3:     # coffee sip -> lid pops
        up = ease_out(seg(t, 35.15, 35.5))
        lid_dy = -800 * ease_out(seg(t, 35.85, 36.3)); lid_rot = 8 * seg(t, 35.85, 36.3)
        mp.update(arms={'L': (10, 10), 'R': (lerp(30, 40, up), lerp(70, 150, up))}, lids=.5, mouth='pucker', look=(1, -.2),
                  props={'R': cup_prop(lid_dy=lid_dy, lid_rot=lid_rot, lid=True)})
        if t > 35.85:
            mp.update(eye=1.9, lids=0, mouth='o', open=.5, steam=1.0, red=.6, blush=0)
    if 36.3 <= t < 37.45:     # stiff "chill" pose
        k = back_out(seg(t, 36.3, 36.45))
        mp.update(arms={'L': (lerp(10, 165, k), lerp(10, 80, k)), 'R': (lerp(30, 70, k), lerp(70, 10, k))}, hands={'R': 'gun'},
                  lids=.55, mouth='teeth', brow=.7, brow_angle=12, twitch=1.0, sweat=2.5, lean=6 * k, look=(1, 0), turn=.35,
                  props={}, eye=1.05)
    if t >= 37.45:            # collapse
        k = ease_in(seg(t, 37.45, 37.6))
        mp.update(squash=lerp(1, .55, k), lids=.7, mouth='wavy', look=(0, .5), turn=0, arms={'L': (20, 10), 'R': (20, 10)}, props={},
                  sweat=1, steam=0)
    # Milo 2.0 + Jaz walking past (in front of Milo)
    o2 = talk('milo2', t)
    m2p = dict(hair_wind=1, lids=.3, mouth='smirk', look=(-1, 0), turn=-.4, aura=1, walk=(t * 1.4) % 1.0 if walking else None, stride=.8,
               arms={'L': (12 + 8 * wave(t, 1 / 1.4), 8), 'R': (12 - 8 * wave(t, 1 / 1.4), 8)}, flip=1)
    jp = dict(mouth='closed', look=(-1, 0) if not (36.0 < t < 37.0) else (1, 0), lids=.45 if 36.0 < t < 37.0 else .1, turn=-.3,
              walk=((t * 1.4) + .5) % 1.0 if walking else None, stride=.8, arms={'L': (14, 8), 'R': (14, 8)}, brow=-.3, brow_angle=-10)
    c = keys(t, [(29.97, (760.0, 1080.0, 1.18)), (31.1, (800.0, 1060.0, 1.15)), (31.15, (900.0, 1020.0, 1.0), back_out), (33.0, (760.0, 1000.0, 1.15)),
                 (33.9, (700.0, 1150.0, 1.2)), (34.05, (600.0, 1250.0, 1.6), back_out), (34.3, (700.0, 1060.0, 1.25)),
                 (34.95, (740.0, 880.0, 1.9), back_out), (35.3, (760.0, 1000.0, 1.3)), (35.85, (790.0, 830.0, 2.1), back_out),
                 (36.3, (760.0, 1040.0, 1.1), back_out), (37.4, (700.0, 1040.0, 1.05)), (38.25, (720.0, 1100.0, 1.15))])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    hallway_bg(ctx, t)
    if walking:   # they stroll past along the back wall, Milo performs for them
        draw_guy(ctx, 'jaz', jx, 1500, .86, jp, t)
        draw_guy(ctx, 'milo2', m2x, 1505, .86, m2p, t)
    draw_guy(ctx, 'milo', mx, 1560, 1.0, mp, t)
    hm = head_world('milo', (mx, 1560, 1))
    if 34.0 <= t < 34.3:
        impact_burst(ctx, mx - 300, 1500, 200 * ease_out(seg(t, 34.05, 34.15)), 1 - seg(t, 34.15, 34.3))
        onomatopoeia(ctx, 'THUD', mx - 300, 1380, 110, pulse(t, 34.05, 34.6), -.15, hexc('#ff8a3d'))
    if 34.55 <= t < 35.5:
        for k in range(3):
            ph = seg(t, 34.6 + k * .12, 35.4 + k * .12)
            if ph <= 0: continue
            nx_, ny_ = hm[0] + 140 + ph * 160, hm[1] + 60 - ph * 220 + 20 * math.sin(ph * 8)
            a = math.sin(math.pi * ph) * (1 if t < 34.95 else .5)
            broken = t >= 34.95
            group_paint(ctx, lambda nx_=nx_, ny_=ny_, broken=broken: (shape(ctx, lambda: ellipse(ctx, nx_, ny_, 22, 16, -.4), hexc('#ffffff'), lw=6),
                                                     outline_only(ctx, lambda: (ctx.move_to(nx_ + 18, ny_), ctx.line_to(nx_ + 18, ny_ - 70) if not broken else ctx.curve_to(nx_ + 40, ny_ - 20, nx_ - 10, ny_ - 40, nx_ + 30, ny_ - 70)), 7)), a)
        onomatopoeia(ctx, 'sqweee', hm[0] + 220, hm[1] - 40, 70, pulse(t, 34.95, 35.5), -.2, hexc('#ff5ea8'))
    if t >= 35.85:   # coffee splash
        k = ease_out(seg(t, 35.85, 36.05)); fade = 1 - seg(t, 36.6, 37.3)
        for i in range(12):
            ang = TAU * i / 12
            r = 120 * k * (0.6 + .6 * hsh('sp', i))
            ctx.new_path(); ctx.arc(hm[0] + math.cos(ang) * r, hm[1] + 40 + math.sin(ang) * r * .7, 16 + 10 * hsh('ss', i), 0, TAU)
            src(ctx, hexc('#8a5230', .9 * fade)); ctx.fill()
        onomatopoeia(ctx, 'SPLASH', hm[0] - 60, hm[1] - 260, 100, pulse(t, 35.85, 36.5), .12, hexc('#c08a5e'))
    ctx.restore()
    # meme label
    a = pulse(t, 34.35, 37.45, .12, .2)
    if a > 0:
        s = back_out(seg(t, 34.35, 34.5))
        ctx.save(); ctx.translate(500, 470); ctx.scale(s, s); ctx.rotate(-.03)
        def lab():
            shape(ctx, lambda: rrect(ctx, -330, -62, 660, 124, 24), hexc('#ffffff'), hexc('#e3e3ec'))
            plain_text(ctx, 'acting nonchalant rn', -20, 0, 54, INK, font='Inter Display Black')
            ctx.save(); ctx.translate(290, -16)
            shape(ctx, lambda: (ctx.move_to(0, -30), ctx.curve_to(20, 0, 18, 18, 0, 18), ctx.curve_to(-18, 18, -20, 0, 0, -30), ctx.close_path()), hexc('#8fd8ff'), hexc('#4fa6e0'), lw=5)
            ctx.restore()
        group_paint(ctx, lab, a)
        ctx.restore()
    speed_lines_radial(ctx, W / 2, H / 2, .45 * pulse(t, 35.85, 36.3, .02, .3), t)


# ============================================================================ confrontation
def watch_insert(ctx, t):
    src(ctx, hexc('#0c0b1c')); ctx.paint()
    facets(ctx, -100, -100, 1200, 2100, 170, .12, 'wat')
    glow(ctx, 520, 900, 700, hexc('#ffd86b'), .35)
    z = 1 + .08 * seg(t, 44.5, 45.45)
    ctx.save(); ctx.translate(520, 900); ctx.scale(z, z); ctx.rotate(-.12)
    limb(ctx, [(-700, 160), (0, 60), (700, -40)], 300, hexc('#20222e'), hexc('#5c6177', .9))
    shape(ctx, lambda: rrect(ctx, -110, -330, 220, 660, 60), hexc('#c9ccd6'), hexc('#8d91a0'), hexc('#ffffff', .8))
    shape(ctx, lambda: rrect(ctx, -230, -210, 460, 420, 90), hexc('#d9dce6'), hexc('#9aa0b0'), hexc('#ffffff', .9))
    shape(ctx, lambda: rrect(ctx, -195, -175, 390, 350, 70), hexc('#0b0d16'))
    k = ease_out(seg(t, 44.65, 44.9))
    plain_text(ctx, 'DEC 4', 0, -70, 92, hexc('#7ef2ff', k))
    plain_text(ctx, '2027', 0, 50, 112, hexc('#ffcf3a', k))
    plain_text(ctx, '+1 YEAR', 0, 140, 34, hexc('#ff5ea8', k * (.6 + .4 * wave(t, .3))))
    ctx.restore()
    for k2 in range(6):
        sparkle(ctx, 520 + 330 * math.cos(TAU * (k2 / 6 + t * .3)), 900 + 330 * math.sin(TAU * (k2 / 6 + t * .3)), 26, 1, rot=t)

def scene_confront(ctx, t):
    """38.25 - 46.85"""
    if 44.55 <= t < 45.45:
        watch_insert(ctx, t); return
    sh = shake(t)
    flash = max(pulse(t, 38.72, 39.05, .02, .25), .6 * pulse(t, 39.15, 39.35, .02, .15))
    door_open = ease_io(seg(t, 40.4, 41.1))
    mx = 1080.0
    frozen = t >= 45.5
    tt = min(t, 45.5) if frozen else t
    pound = abs(math.sin(TAU * (tt - 38.3) / .28)) if 38.3 <= tt < 39.1 else 0
    mp = dict(lids=0, look=(1, 0), turn=.5, mouth='frown', brow=.3, brow_angle=18, eye=1.1, arms={'L': (20, 20), 'R': (lerp(70, 105, pound), lerp(20, 10, pound))},
              hands={'R': 'fist'}, sweat=1, lean=4 * pound)
    o = talk('milo', t)
    if 39.1 <= tt < 40.4:
        mp.update(mouth='scream' if o > .2 else 'open', open=max(o, .5), eye=1.35, brow_angle=26, turn=.2, look=(.4, 0),
                  arms={'L': (60, 60), 'R': (60, 60)}, hands={'L': 'fist', 'R': 'fist'}, steam=1.0, red=.4)
    if tt >= 40.4:
        mp.update(mouth='o', open=.2, eye=1.4, brow=.6, brow_angle=0, look=(1, 0), turn=.5, arms={'L': (15, 10), 'R': (15, 10)}, steam=0, red=0)
    if 43.6 <= tt:
        mp.update(eye=1.7, mouth='o', open=.4, sweat=2)
    if frozen:
        jd = ease_out(seg(t, 45.75, 46.0))
        mp.update(eye=1.7 + 1.3 * back_out(seg(t, 45.62, 45.78)), jaw_drop=560 * jd, pupil=.6, look=(0, 0), turn=.1, lids=0, brow=1.0)
    o2 = talk('milo2', t)
    shades = keys(t, [(40.9, 0.0), (41.9, 1.0, ease_io)])
    m2p = dict(hair_wind=1.3, lids=.3, mouth='smirk', open=o2, look=(-.9, 0), turn=-.35, aura=1.4, shades=shades if t < 42.3 else None,
               arms={'L': (12, 10), 'R': (lerp(14, 40, pulse(t, 40.9, 42.2)), lerp(10, 150, pulse(t, 40.9, 42.2)))}, hands={})
    if t < 42.3:
        m2p['lids'] = .3
    if t >= 46.4:
        m2p.update(arms={'L': (12, 10), 'R': (50, 130)}, hands={'R': 'one'}, look=(-1, 0), mouth='smirk')
    hm = head_world('milo', (mx, 1560, 1)); h2 = head_world('milo2', (1450, 1560, 1)); mw = mole_world('milo2', (1450, 1560, 1), -.35)
    c = keys(t, [(38.25, (1180.0, 1000.0, 1.25)), (38.9, (1200.0, 1020.0, 1.2)), (39.15, (hm[0] + 40, hm[1] + 90, 2.0), back_out),
                 (40.3, (hm[0] + 40, hm[1] + 100, 2.1)), (40.45, (1380.0, 1000.0, 1.2)), (40.95, (h2[0], h2[1] + 120, 1.9)),
                 (42.2, (h2[0], h2[1] + 60, 2.4)), (42.45, (mw[0] - 30, mw[1] - 20, 3.6), back_out), (43.55, (mw[0] - 30, mw[1] - 25, 4.0)),
                 (43.65, (hm[0] + 30, hm[1] + 80, 2.2), back_out), (44.5, (hm[0] + 30, hm[1] + 70, 2.35)),
                 (45.5, (1150.0, 1250.0, 1.3), back_out), (46.4, (1170.0, 1250.0, 1.25)), (46.48, (h2[0] - 60, h2[1] + 200, 1.5), back_out), (46.85, (h2[0] - 60, h2[1] + 190, 1.55))])
    ctx.save(); cam(ctx, c[0], c[1], c[2], 0, sh)
    hallway_bg(ctx, tt, night=1.0, door_m2=door_open, door_m2_light=.25 * door_open, flash=flash, m2_shake=8 * pound)
    if t >= 40.4:
        glow(ctx, 1450, 1000, 500, hexc('#ffd86b'), .35 * door_open)
        draw_guy(ctx, 'milo2', 1450, 1560, 1.0, dict(m2p, glint=pulse(t, 42.85, 43.6) if 42.4 < t < 43.6 else 0), tt if not frozen else 45.5)
    draw_guy(ctx, 'milo', mx, 1560, 1.0, mp, tt if not frozen else 45.5)
    if 38.3 <= t < 39.1:
        onomatopoeia(ctx, 'BANG!', 1330, 820, 110, pulse(t, 38.3, 39.1), -.1, hexc('#ffd21f'))
    if t >= 45.8:
        impact_burst(ctx, hm[0], 1560, 220 * ease_out(seg(t, 45.98, 46.08)), 1 - seg(t, 46.05, 46.3))
    ctx.restore()
    if frozen and t < 46.45:
        freeze_fx(ctx, t, 45.5)
    speed_lines_radial(ctx, W / 2, H / 2, .5 * pulse(t, 39.15, 40.3, .02, .5), t)
    if 42.45 <= t < 43.55:
        speed_lines_radial(ctx, W / 2, H / 2, .35 * (1 - seg(t, 42.45, 43.0)), t)


def scene_flashback(ctx, t):
    """46.85 - 48.4  one party -> glow-up spin"""
    src(ctx, hexc('#2a0f3d')); ctx.paint()
    ctx.save()
    for k in range(6):
        ang = TAU * (k / 6 + t * .25)
        ctx.new_path(); ctx.move_to(540, 300)
        ctx.line_to(540 + math.cos(ang - .1) * 1800, 300 + math.sin(ang - .1) * 1800)
        ctx.line_to(540 + math.cos(ang + .1) * 1800, 300 + math.sin(ang + .1) * 1800)
        ctx.close_path(); src(ctx, hexc(['#ff5ea8', '#7ef2ff', '#ffd76b'][k % 3], .16)); ctx.fill()
    facets(ctx, -100, -100, 1200, 2100, 170, .1, 'club')
    shape(ctx, lambda: ellipse(ctx, 540, 300, 70, 70), hexc('#d6dbe6'), hexc('#8d91a0'), hexc('#ffffff', .9))
    for i in range(6):
        x = 60 + i * 200
        b = abs(math.sin(TAU * (t / 1.2 + i * .3)))
        ctx.new_path(); ctx.arc(x, 1300 - 30 * b, 40, 0, TAU); src(ctx, hexc('#14061f')); ctx.fill()
        ctx.new_path(); rrect(ctx, x - 50, 1340 - 30 * b, 100, 300, 40); ctx.fill()
    ctx.new_path(); ctx.rectangle(-10, 1560, 1100, 400); src(ctx, hexc('#3b1658')); ctx.fill()
    spin_k = seg(t, 47.6, 48.15)
    spin = ease_io(spin_k) * 3 * TAU
    sx = math.cos(spin)
    who = 'milo' if spin_k < .5 else 'milo2'
    if t < 47.6:
        fl = wave(t, .4)
        p = dict(mouth='grin', open=.3, eye=1.2, lids=0, look=(0, -.3), tilt=12 * fl, lean=8 * fl, glasses_dy=10,
                 arms={'L': (120 + 40 * fl, 60 - 50 * fl), 'R': (60 - 40 * fl, 100 + 50 * fl)}, hands={'L': 'open', 'R': 'gun'},
                 walk=(t * 2.5) % 1.0, stride=.6, blush=.6, bob=-30 * abs(fl))
    elif who == 'milo':
        p = dict(mouth='o', eye=1.2, arms={'L': (100, 10), 'R': (100, 10)})
    else:
        p = dict(hair_wind=1.5, lids=.3, mouth='smirk', aura=1.5, arms={'L': (12, 10), 'R': (60, 140)}, hands={'R': 'gun'}, look=(.2, 0))
    ctx.save(); ctx.translate(540, 0); ctx.scale(sx if abs(sx) > .02 else .02, 1); ctx.translate(-540, 0)
    draw_guy(ctx, who, 540, 1640, 1.15, p, t)
    ctx.restore()
    if t >= 47.6:
        k = seg(t, 47.6, 48.4)
        for i in range(16):
            a = TAU * i / 16 + k * 3
            r = 150 + 500 * ease_out(k)
            sparkle(ctx, 540 + math.cos(a) * r, 950 + math.sin(a) * r, 40 * (1 - k) + 10, 1 - k * .7, rot=a)
        glow(ctx, 540, 950, 600, hexc('#fff3b0'), .7 * math.sin(math.pi * seg(t, 47.6, 48.3)))
    ctx.restore()
    # dreamy wobbly border + tint
    ctx.save(); ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT); src(ctx, hexc('#ff9ad5', .5)); ctx.paint(); ctx.restore()
    ctx.new_path(); ctx.rectangle(-50, -50, W + 100, H + 100)
    n = 60
    for i in range(n + 1):
        u = i / n
        pts = []
    ctx.new_sub_path()
    for i in range(n):
        u = i / n
        x = 40 + 10 * math.sin(u * 30 + t * 8)
        ctx.line_to(x if i == 0 else 40 + 10 * math.sin(u * 30 + t * 8), lerp(40, H - 40, u))
    for i in range(n):
        u = i / n
        ctx.line_to(W - 40 + 10 * math.sin(u * 30 + t * 8 + 1), lerp(H - 40, 40, u))
    ctx.close_path()
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); src(ctx, hexc('#fff3fb', .9)); ctx.fill(); ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    group_paint(ctx, lambda: text_center(ctx, 'ONE PARTY LATER...' if t >= 47.6 else 'THE ONE PARTY', 490, 330, 64, hexc('#ff5ea8')), 1.0)


# ============================================================================ choice + loop (one continuous apartment scene)
def m2_glitch(ctx, x, y, s, p, t, fade):
    """Milo 2.0 dissolving like a bad signal."""
    if fade >= 1: return
    ctx.push_group(); draw_guy(ctx, 'milo2', x, y, s, p, t); pat = ctx.pop_group()
    a = 1 - fade
    jit = math.floor(t * 30)
    ctx.save(); ctx.set_source_rgba(1, .1, .3, .55 * a); ctx.translate(14 + 30 * fade, 0); ctx.mask(pat); ctx.restore()
    ctx.save(); ctx.set_source_rgba(.1, .9, 1, .55 * a); ctx.translate(-14 - 30 * fade, 0); ctx.mask(pat); ctx.restore()
    bands = 24
    for b in range(bands):
        y0 = -400 + b * 110
        off = (hsh('gl', b, jit) - .5) * 160 * (fade + .15) * (hsh('on', b, jit) > .55)
        drop = hsh('dr', b, jit) < fade * .8
        if drop: continue
        ctx.save(); ctx.new_path(); ctx.rectangle(-2000, y0, 6000, 110); ctx.clip(); ctx.translate(off, 0)
        ctx.set_source(pat); ctx.paint_with_alpha(a * (.75 + .25 * hsh('fl', jit)))
        ctx.restore()
    # scanlines
    ctx.save(); ctx.set_source_rgba(1, 1, 1, .12 * a)
    for k in range(0, 2200, 14):
        ctx.new_path(); ctx.rectangle(x - 400, k - 300, 800, 4); ctx.fill()
    ctx.restore()

def scene_end(ctx, t):
    """48.4 - 60  the choice, 'Huss.', knock knock -> back into frame 0."""
    sh = shake(t)
    # ---- Milo staging
    standing = 48.62 <= t < 51.55
    if t < 48.62:
        k = ease_in(seg(t, 48.4, 48.62))
        p = dict(P0, squash=1 - .12 * k, brow=.5, brow_angle=18, lids=0, look=(-.5, 0), turn=-.4, mouth='closed', eye=1.1,
                 eye_sparkle=1, props={}, arms={'L': (20, 20), 'R': (20, 20)})
        mpos = MILO_COUCH; draw_mode = 'couch'
    elif standing:
        run = seg(t, 48.85, 49.6)
        x = keys(t, [(48.62, 560.0), (48.85, 520.0), (49.6, 250.0, ease_io)])
        p = dict(brow=.5, brow_angle=18, lids=.05, look=(-1, 0), turn=-.55, mouth='closed', eye=1.1, eye_sparkle=1,
                 arms={'L': (60, 40), 'R': (50, 60)}, hands={}, props={'R': jacket_prop})
        if 48.85 <= t < 49.6:
            p.update(walk=(t * 2.8) % 1.0, stride=1.3, lean=-12, bob=-18 * abs(wave(t, 1 / 2.8 / 2)))
        if t >= 49.6:
            p.update(arms={'L': (85, 10), 'R': (50, 60)}, hands={'L': 'open'})
        if t >= 50.0:
            look_back = back_out(seg(t, 50.0, 50.15))
            p.update(turn=lerp(-.55, .8, look_back), look=(lerp(-1, 1, look_back), .5), mouth='closed')
        if t >= 50.8:
            p.update(sweat=2, twitch=1, eye=1.15, mouth='wavy', brow=.2, brow_angle=-14, lids=.2)
        if t >= 51.35:
            p.update(arms={'L': (85, 10), 'R': (150, 20)}, props={}, mouth='grin', eye=1.2, lids=0, brow=.6, brow_angle=0)
        mpos = (x, 1560, 1.0); draw_mode = 'stand'
    elif t < 51.85:  # dive onto couch
        k = seg(t, 51.55, 51.85)
        x = lerp(250, 560, ease_io(k)); y = lerp(1300, 1232, k) - 260 * math.sin(math.pi * k)
        p = dict(lean=lerp(0, 80, ease_out(k)), mouth='grin', open=.6, eye=1.2, lids=0, look=(1, 0), turn=.3,
                 arms={'L': (170, 0), 'R': (170, 0)}, hands={'L': 'open', 'R': 'open'}, walk=.25, stride=1.5)
        mpos = (x, y, 1.0); draw_mode = 'dive'
    else:
        land = seg(t, 51.85, 52.15)
        p = dict(P0, squash=1 - .2 * math.sin(math.pi * land) * (land < 1), props={}, arms={'L': (14, -58), 'R': (-10, 100)},
                 mouth='smile', lids=.3, look=(.3, .6), turn=.2, blush=.5)
        if t >= 52.1 and t < 53.5:
            p.update(look=(-1, 0), turn=-.4, mouth='smile', lids=.35)
        if t >= 53.5:
            o = talk('milo', t)
            p.update(look=(0, 0), turn=0, lids=.4, mouth='closed', open=o, blush=0, props={'R': piece_prop()}, arms=P0['arms'])
            if 54.55 <= t < 55.4:
                p.update(look=(0, .2), lids=.35)
        if 55.4 <= t < 56.2:   # proud quiet "Huss."
            k = ease_out(seg(t, 55.4, 55.55)) * (1 - ease_in(seg(t, 56.0, 56.2)))
            p.update(lids=lerp(.4, .7, k), tilt=-6 * k, mouth='smile', open=talk('milo', t), brow=.4 * k)
        if 56.2 <= t < 57.05:  # back to the puzzle
            k = ease_io(seg(t, 56.2, 56.6))
            p.update(look=(0, .9 * k), tilt=8 * k, lids=.35, turn=-.15 * k, mouth='closed')
        if t >= 57.05:          # knock knock -> eyes dart to the door -> slow turn into frame 0
            dart = back_out(seg(t, 57.12, 57.25))
            back = ease_io(seg(t, 57.75, 59.7))
            look = (lerp(lerp(0, -1, dart), 0, back), lerp(lerp(.9, 0, dart), 0, back))
            p.update(look=look, turn=lerp(lerp(-.15, -.55, dart), 0, back), tilt=lerp(lerp(8, -3, dart), 0, back),
                     lids=lerp(lerp(.35, .05, dart), P0['lids'], back), eye=lerp(lerp(1, 1.25, dart), 1.0, back), mouth='closed', brow=lerp(lerp(0, .5, dart), P0['brow'], back))
        p['blink'] = blink(t, 5.0, .5) if 53.5 <= t < 57.0 else 0
        mpos = MILO_COUCH; draw_mode = 'couch'
    # ---- camera
    if t >= 57.6:
        cw = keys(t, [(57.6, (470.0, 960.0, 1.18))])
        k = ease_io(seg(t, 57.6, 59.6))
        ch = cam_hook(t - 60.0)
        c = tuple(lerp(a, b, k) for a, b in zip(cw, ch))
    else:
        hm = (mpos[0], mpos[1] - 622)
        c = keys(t, [(48.4, (560.0, 960.0, 1.25)), (48.62, (520.0, 990.0, 1.15)), (49.6, (330.0, 1010.0, 1.12)),
                     (49.75, (260.0, 930.0, 1.5), back_out), (50.25, (270.0, 920.0, 1.55)), (50.8, (540.0, 1340.0, 2.7)), (51.35, (230.0, 940.0, 2.6)),
                     (51.4, (480.0, 1030.0, 1.02), back_out), (51.9, (450.0, 1020.0, 1.02)), (53.4, (470.0, 1000.0, 1.05)),
                     (53.55, (560.0, 930.0, 1.32), back_out), (55.4, (560.0, 920.0, 1.4)), (55.5, (560.0, 860.0, 1.75), back_out),
                     (56.2, (560.0, 880.0, 1.7)), (56.6, (560.0, 960.0, 1.35)), (57.0, (540.0, 950.0, 1.32)), (57.12, (470.0, 960.0, 1.18), back_out)])
        # hard cuts in the long beat (box <-> sweaty face)
        if 50.25 <= t < 50.8:
            c = (540.0, 1340.0, 2.6 + .2 * seg(t, 50.25, 50.8))
        elif 50.8 <= t < 51.35:
            c = (240.0, 945.0, 2.5 + .25 * seg(t, 50.8, 51.35))
    content = 'box' if t < 53.5 else 'puzzle'
    def extra(ctx):
        if 51.9 <= t < 53.6:   # Milo 2.0 glitches out by the door, finger guns till the end
            fade = ease_in(seg(t, 52.15, 53.5))
            m2p = dict(hair_wind=1, lids=.45, mouth='frown', open=talk('milo2', t), look=(1, 0), turn=.4, aura=.8,
                       arms={'L': (38, 72), 'R': (38, 72)}, hands={'L': 'gun', 'R': 'gun'}, brow=-.3, brow_angle=-12)
            m2_glitch(ctx, 120, 1560, .95, m2p, t, fade)
        if 57.0 <= t < 57.9:
            a = pulse(t, 57.0, 57.9, .05, .3)
            onomatopoeia(ctx, 'KNOCK', 250 + 8 * wave(t, .1), 760, 96, a * (t >= 57.0), -.12, hexc('#ffd21f'))
            onomatopoeia(ctx, 'KNOCK', 270 - 8 * wave(t, .1), 900, 96, a * (t >= 57.25), .1, hexc('#ffd21f'))
        if 51.35 <= t < 51.9:   # jacket flies away
            k = seg(t, 51.35, 51.9)
            ctx.save(); ctx.translate(lerp(260, 1200, k), lerp(800, 200, k) + 600 * k * k); ctx.rotate(k * 8)
            jacket_prop(ctx, (0, 0), 0); ctx.restore()
    door_shake = 10 * math.sin((t - 57.0) * 60) * (1 - seg(t, 57.0, 57.8)) if 57.0 <= t < 57.8 else 0
    def before_table(ctx):
        if draw_mode != 'couch' and not (50.25 <= t < 50.8):
            draw_guy(ctx, 'milo', mpos[0], mpos[1], mpos[2], p, t)
    apartment_couch(ctx, t, p, c, content=content, extra=extra, before_table=before_table, door_shake=door_shake,
                    box_shine=1.0 if t < 53.5 else 0, milo_draw=(draw_mode == 'couch'), sh=sh)
    if 50.25 <= t < 50.8:
        glow(ctx, W / 2, H / 2, 700, hexc('#fff3b0'), .25)
        for k in range(6):
            sparkle(ctx, 540 + 330 * math.cos(TAU * (k / 6 + t * .4)), 960 + 200 * math.sin(TAU * (k / 6 + t * .4)), 24, 1)
    if 48.85 <= t < 49.6:
        speed_lines_h(ctx, .5, t, 400, 1500)
    if 51.55 <= t < 51.9:
        speed_lines_h(ctx, .6, t, 500, 1400)
    if 55.5 <= t < 55.9:
        speed_lines_radial(ctx, W / 2, 860, .3 * (1 - seg(t, 55.5, 55.9)), t)


# ============================================================================ overlays
def freeze_fx(ctx, t, t0):
    k = seg(t, t0, t0 + .08)
    ctx.save(); ctx.set_operator(cairo.OPERATOR_HSL_SATURATION); ctx.set_source_rgba(.5, .5, .5, .55 * k); ctx.paint(); ctx.restore()
    src(ctx, hexc('#ffffff', .8 * (1 - seg(t, t0, t0 + .15)))); ctx.paint()
    ctx.new_path(); ctx.rectangle(-20, -20, W + 40, H + 40); ctx.rectangle(W - 26, 26, -(W - 52), H - 52)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); src(ctx, hexc('#ffffff', k)); ctx.fill(); ctx.set_fill_rule(cairo.FILL_RULE_WINDING)

def draw_stamp(ctx, t):
    for (t0, n) in STAMPS:
        if t0 - .02 <= t < t0 + 1.0:
            k = seg(t, t0, t0 + .12)
            s = lerp(3.2, 1.0, ease_in(k)) if k < 1 else 1 + .05 * (1 - seg(t, t0 + .12, t0 + .3))
            a = (1 - seg(t, t0 + .8, t0 + 1.0)) * min(1, k * 3 + .2)
            y = 1090 if n == 0 else 700
            ctx.save(); ctx.translate(490, y); ctx.rotate(math.radians(-11)); ctx.scale(s, s)
            def st():
                shape(ctx, lambda: rrect(ctx, -330, -96, 660, 192, 22), hexc('#e8303a'), hexc('#b81e28'), hexc('#ff8a8a', .8), lw=12)
                outline_only(ctx, lambda: rrect(ctx, -306, -72, 612, 144, 14), 7, hexc('#ffffff'))
                text_center(ctx, 'MOGGED', 0, 2, 132, hexc('#ffffff'), shadow=False)
            group_paint(ctx, st, a)
            ctx.restore()
            if k >= 1:
                r = 200 + 500 * ease_out(seg(t, t0 + .12, t0 + .45))
                ctx.new_path(); ctx.arc(490, y, r, 0, TAU); ctx.set_line_width(18 * (1 - seg(t, t0 + .12, t0 + .45)))
                src(ctx, hexc('#ffffff', .8 * (1 - seg(t, t0 + .12, t0 + .45)))); ctx.stroke()

def draw_counter(ctx, t):
    if not (20.65 <= t < 38.2): return
    n = sum(1 for (t0, k) in STAMPS if k > 0 and t >= t0 + .1)
    if n == 0: return
    last = max(t0 for (t0, k) in STAMPS if k > 0 and t >= t0 + .1)
    bump = 1 + .35 * (1 - ease_out(seg(t, last + .1, last + .45)))
    a = seg(t, 20.75, 20.95) * (1 - seg(t, 37.9, 38.2))
    ctx.save(); ctx.translate(70, SAFE_TOP + 70); ctx.scale(bump, bump)
    def c():
        shape(ctx, lambda: rrect(ctx, 0, -46, 330, 92, 46), hexc('#e8303a'), hexc('#b81e28'), lw=8)
        plain_text(ctx, 'MOGGED x%d' % n, 165, 0, 50, hexc('#ffffff'))
    group_paint(ctx, c, a)
    ctx.restore()

def draw_captions(ctx, t):
    for page in CAPTIONS:
        if not (page['t0'] <= t < page['t1']): continue
        fade = 1 - seg(t, page['t1'] - .08, page['t1'])
        words = page['words']
        sizes = []
        for w in words:
            base = 96
            if w['key']: base = 124
            if w['shout']: base = 140
            sizes.append(base)
        # layout into lines (max width ~ 860)
        lines, cur, cw = [], [], 0
        gap = 34
        for w, s in zip(words, sizes):
            ww = text_width(ctx, w['w'].upper(), s) + s * .24   # include the outline
            if cur and cw + gap + ww > 850:
                lines.append((cur, cw)); cur, cw = [], 0
            cur.append((w, s, ww)); cw += (gap if cw else 0) + ww
        lines.append((cur, cw))
        lh = [max(s for (_, s, _) in ln) * 1.08 for ln, _ in lines]
        y = CAP_Y - sum(lh) / 2
        for (ln, width), h in zip(lines, lh):
            x = CAP_X - width / 2
            for (w, s, ww) in ln:
                if t >= w['t0'] - .03:
                    k = seg(t, w['t0'] - .03, w['t0'] + .13)
                    sc = lerp(.35, 1.0, back_out(k, 2.6))
                    a = min(1, k * 4) * fade
                    dx = dy = 0
                    if w['shout'] and t < w['t1'] + .2:
                        dx, dy = 6 * math.sin(t * 90 + x), 6 * math.cos(t * 77 + x)
                    col = hexc(COLORS[w['who']])
                    cx_, cy_ = x + ww / 2 + dx, y + h / 2 + dy
                    ctx.save(); ctx.translate(cx_, cy_); ctx.scale(sc, sc); ctx.rotate(-.04 if w['shout'] else 0)
                    def draw_word(w=w, s=s, ww=ww, col=col):
                        text_center(ctx, w['w'].upper(), 0, 0, s, col, olw=s * .2)
                        if w['who'] == 'milo2':   # gold shimmer sweep
                            ctx.save()
                            ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(s)
                            xb, yb, tw, th, xa, ya = ctx.text_extents(w['w'].upper())
                            ctx.new_path(); ctx.move_to(-(xb + tw / 2), -(yb + th / 2)); ctx.text_path(w['w'].upper()); ctx.clip()
                            bx = -tw + ((t * 1.25 + hsh('sh', w['t0'])) % 1.0) * tw * 2.4
                            ctx.new_path(); poly(ctx, [(bx, -s), (bx + 40, -s), (bx - 20, s), (bx - 60, s)]); src(ctx, hexc('#ffffff', .75)); ctx.fill()
                            ctx.restore()
                    group_paint(ctx, draw_word, a)
                    ctx.restore()
                x += ww + gap
            y += h


# ============================================================================ compositor
SCENES = [(0.0, 3.5, scene_hook), (3.5, 9.35, scene_split), (9.35, 17.95, scene_hallway), (17.95, 20.95, scene_coffee),
          (20.95, 23.95, scene_gym), (23.95, 26.95, scene_elevator), (26.95, 29.97, scene_mirror), (29.97, 38.25, scene_nonchalant),
          (38.25, 46.85, scene_confront), (46.85, 48.4, scene_flashback), (48.4, 60.0, scene_end)]
WHIPS = [3.5, 9.35, 17.95, 20.95, 23.95, 26.95, 29.97, 38.25, 46.85, 48.4]
WHIP_HALF = 0.1

def scene_at(t):
    for a, b, fn in SCENES:
        if a <= t < b: return fn
    return SCENES[-1][2]

def render_frame(ctx, t, post=None):
    """Art, then an optional post pass (paper texture) on the art only, then the crisp overlays on top."""
    render_art(ctx, t)
    if post: post()
    render_overlays(ctx, t)

def render_art(ctx, t):
    ctx.save()
    whip = None
    for c in WHIPS:
        if c - WHIP_HALF <= t < c + WHIP_HALF:
            whip = c
    fn = scene_at(t)
    if whip is None:
        fn(ctx, t)
    else:
        k = (t - (whip - WHIP_HALF)) / (2 * WHIP_HALF)
        off = -W * 1.1 * ease_in(k * 2) if k < .5 else W * 1.1 * (1 - ease_out((k - .5) * 2))
        ctx.push_group(); fn(ctx, t); pat = ctx.pop_group()
        for g, ga in ((-.12, .35), (.12, .35), (0, 1.0)):
            ctx.save(); ctx.translate(off + g * W * (1 - abs(k - .5) * 2), 0); ctx.set_source(pat); ctx.paint_with_alpha(ga); ctx.restore()
        speed_lines_h(ctx, .8 * (1 - abs(k - .5) * 2), t)
    ctx.restore()
    if 7.55 <= t < 8.6:
        freeze_fx(ctx, t, 7.55)

def render_overlays(ctx, t):
    draw_stamp(ctx, t)
    draw_counter(ctx, t)
    draw_captions(ctx, t)
