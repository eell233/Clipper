"""Neon city rooftop at night: sky, moon, stars, parallax skyline with lit windows and neon signs,
rooftop props (water tower, AC units, antenna), cherry petals, rain, splashes and puddles."""
import math
import random
import cairo
from gfx import (W, H, SS, GS, OUTLINE, cel, flat, poly, smooth_path, ellipse, hexc, darker, mix, lerp, clamp,
                 ease_out, FONT)

GROUND = 1560          # y of the fighters' feet on the roof (world)
PARAPET = 1330         # back edge of the roof
NEON = [hexc("ff2fb0"), hexc("2ff3ff"), hexc("ffd23f"), hexc("a45bff"), hexc("ff5a3c"), hexc("5dff8a")]
SKY_TOP, SKY_MID, SKY_LOW = hexc("1a0b3d"), hexc("4a1670"), hexc("c2338f")


def cam_for(cam, f):
    cx, cy, z = cam["cx"], cam["cy"], cam.get("zoom", 1.0)
    return dict(cx=W / 2 + (cx - W / 2) * f, cy=H / 2 + (cy - H / 2) * f, zoom=1 + (z - 1) * f,
                rot=cam.get("rot", 0.0), sx=cam.get("sx", 0.0), sy=cam.get("sy", 0.0))


def apply_cam(L, cam, f=1.0):
    c = cam_for(cam, f)
    L.camera(c["cx"], c["cy"], c["zoom"], c["rot"], c["sx"] * (0.5 + 0.5 * f), c["sy"] * (0.5 + 0.5 * f))


# ------------------------------------------------------------------ prerendered skyline layers
class Skyline:
    def __init__(self, x0, y0, w, h, seed, build):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * SS), int(h * SS))
        self.glow = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * GS), int(h * GS))
        m = cairo.Context(self.surf); m.scale(SS, SS); m.translate(-x0, -y0)
        g = cairo.Context(self.glow); g.scale(GS, GS); g.translate(-x0, -y0)
        self.signs = []
        build(self, m, g, random.Random(seed))

    def paint(self, L, alpha=1.0):
        for c, s in ((L.m, self.surf), (L.g, self.glow)):
            c.save()
            c.translate(self.x0, self.y0)
            sc = SS if c is L.m else GS
            c.scale(1 / sc, 1 / sc)
            c.set_source_surface(s, 0, 0)
            c.get_source().set_filter(cairo.FILTER_GOOD)
            c.paint_with_alpha(alpha)
            c.restore()


def _windows(m, g, rnd, x, y, w, h, cell=(22, 30), lit=0.35, size=(10, 14), colors=None):
    colors = colors or [hexc("ffd98a"), hexc("8ff0ff"), hexc("ff9ad8"), hexc("fff2c4")]
    cx, cy = cell
    nx, ny = int((w - 12) // cx), int((h - 20) // cy)
    for i in range(nx):
        for j in range(ny):
            if rnd.random() < lit:
                col = rnd.choice(colors)
                wx, wy = x + 8 + i * cx, y + 14 + j * cy
                m.rectangle(wx, wy, size[0], size[1]); m.set_source_rgba(*col, 0.55 + 0.45 * rnd.random()); m.fill()
                if g is not None and rnd.random() < 0.5:
                    g.rectangle(wx - 2, wy - 2, size[0] + 4, size[1] + 4); g.set_source_rgba(*col, 0.5); g.fill()


def build_far(sk, m, g, rnd):
    x = sk.x0
    while x < sk.x0 + sk.w:
        bw = rnd.randint(70, 170)
        top = rnd.randint(860, 1230)
        col = mix(hexc("2b1450"), hexc("4a1d6a"), rnd.random() * 0.4)
        m.rectangle(x, top, bw, 1700 - top); m.set_source_rgb(*col); m.fill()
        if rnd.random() < 0.3:  # spire
            m.move_to(x + bw / 2, top - rnd.randint(40, 120)); m.line_to(x + bw / 2, top)
            m.set_source_rgb(*col); m.set_line_width(4); m.stroke()
        _windows(m, None, rnd, x, top, bw, 1700 - top, cell=(14, 20), lit=0.22, size=(6, 9),
                 colors=[hexc("c98cff"), hexc("ff9ad8"), hexc("ffd98a")])
        x += bw + rnd.randint(-10, 12)
    # haze
    gr = cairo.LinearGradient(0, 1000, 0, 1500)
    gr.add_color_stop_rgba(0, *SKY_LOW, 0.0); gr.add_color_stop_rgba(1, *SKY_LOW, 0.55)
    m.rectangle(sk.x0, 900, sk.w, 800); m.set_source(gr); m.fill()


def build_mid(sk, m, g, rnd):
    x = sk.x0
    k = 0
    while x < sk.x0 + sk.w:
        bw = rnd.randint(120, 240)
        top = rnd.randint(760, 1150)
        base = mix(hexc("1c0d33"), hexc("2a1248"), rnd.random())
        m.rectangle(x, top, bw, 1800 - top); m.set_source_rgb(*base); m.fill()
        # lit edge from sky
        m.rectangle(x, top, 5, 1800 - top); m.set_source_rgba(*SKY_LOW, 0.35); m.fill()
        m.rectangle(x, top, bw, 6); m.set_source_rgba(*SKY_LOW, 0.5); m.fill()
        _windows(m, g, rnd, x, top, bw, 1800 - top, cell=(20, 28), lit=0.3, size=(9, 13))
        if rnd.random() < 0.5:   # rooftop billboard frame
            m.rectangle(x + 20, top - 50, bw - 40, 50); m.set_source_rgb(*darker(base, 0.8)); m.fill()
        if rnd.random() < 0.8:
            sk.signs.append(dict(x=x + bw * rnd.uniform(0.3, 0.7), y=top + rnd.randint(40, 160), col=NEON[k % len(NEON)],
                                 kind=rnd.choice(["bar", "circle", "text", "vtext", "text"]), s=rnd.uniform(0.8, 1.15),
                                 ph=rnd.random() * 10, txt=rnd.choice(["BAR", "24H", "RAMEN", "LIVE", "HOTEL", "NOODLE",
                                                                       "OPEN", "CAFE", "ARCADE"])))
            k += 1
        x += bw + rnd.randint(4, 30)


def build_near(sk, m, g, rnd):
    # two tall buildings framing the shot + one behind the antenna
    blds = [(-700, 420, 560), (-160, 640, 260), (1020, 360, 420), (1440, 560, 400), (1840, 300, 480),
            (-1100, 500, 380)]
    k = 0
    for bx, top, bw in blds:
        base = hexc("140a26")
        m.rectangle(bx, top, bw, 1900 - top); m.set_source_rgb(*base); m.fill()
        m.rectangle(bx + bw - 8, top, 8, 1900 - top); m.set_source_rgba(*hexc("ff2fb0"), 0.25); m.fill()
        m.rectangle(bx, top, 6, 1900 - top); m.set_source_rgba(*hexc("6a3cff"), 0.35); m.fill()
        _windows(m, g, rnd, bx, top + 20, bw, 1900 - top, cell=(30, 40), lit=0.33, size=(14, 20))
        # ledges
        for yy in range(top + 120, 1900, 260):
            m.rectangle(bx - 6, yy, bw + 12, 10); m.set_source_rgb(*hexc("24123f")); m.fill()
        sk.signs.append(dict(x=bx + bw * 0.5, y=top + 160, col=NEON[(k * 2 + 1) % len(NEON)], kind="vtext",
                             s=1.25, ph=k * 1.7, txt=["NEON", "BAR", "ゲーム" and "GAME", "SUSHI", "CLUB", "HOTEL"][k]))
        k += 1


_LAYERS = {}


def layers():
    if not _LAYERS:
        _LAYERS["far"] = Skyline(-1500, 760, 4200, 960, 11, build_far)
        _LAYERS["mid"] = Skyline(-1600, 640, 4400, 1180, 23, build_mid)
        _LAYERS["near"] = Skyline(-1200, 260, 3600, 1660, 37, build_near)
        rnd = random.Random(5)
        _LAYERS["stars"] = [(rnd.uniform(-1500, 2600), rnd.uniform(-2600, 1100), rnd.uniform(1, 3.2),
                             rnd.random() * 6.28) for _ in range(420)]
    return _LAYERS


# ------------------------------------------------------------------ neon signs
def neon_sign(L, sg, t, flick=True):
    x, y, col, s = sg["x"], sg["y"], sg["col"], sg["s"]
    on = 1.0
    if flick:
        v = math.sin(t * 13 + sg["ph"] * 7) + math.sin(t * 31 + sg["ph"])
        if v > 1.85:
            on = 0.25
    m, g = L.m, L.g
    core = mix(col, (1, 1, 1), 0.6)
    kind = sg["kind"]

    def stroke_both(pathfn, w):
        for c, lw, cc, a in ((m, w, core, on), (g, w * 4, col, on)):
            c.new_path(); pathfn(c); c.set_line_width(lw); c.set_source_rgba(*cc, a); c.stroke()

    m.save(); g.save()
    for c in (m, g):
        c.translate(x, y); c.scale(s, s)
    if kind == "bar":
        flat(m, lambda c: c.rectangle(-70, -26, 140, 52), hexc("12081f"))
        stroke_both(lambda c: c.rectangle(-70, -26, 140, 52), 4)
        stroke_both(lambda c: (c.move_to(-50, 0), c.line_to(50, 0)), 6)
    elif kind == "circle":
        stroke_both(lambda c: c.arc(0, 0, 44, 0, 6.29), 5)
        stroke_both(lambda c: c.arc(0, 0, 26, 0.5, 5.2), 5)
    else:
        txt = sg["txt"]
        for c in (m, g):
            c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            c.set_font_size(40)
        if kind == "text":
            ext = m.text_extents(txt)
            flat(m, lambda c: c.rectangle(-ext.width / 2 - 18, -36, ext.width + 36, 56), hexc("12081f"))

            def tp(c):
                c.move_to(-ext.width / 2 - ext.x_bearing, 0); c.text_path(txt)
            stroke_both(tp, 2.6)
            stroke_both(lambda c: c.rectangle(-ext.width / 2 - 18, -36, ext.width + 36, 56), 3)
        else:
            n = len(txt)
            flat(m, lambda c: c.rectangle(-30, -40, 60, n * 46 + 14), hexc("12081f"))
            stroke_both(lambda c: c.rectangle(-30, -40, 60, n * 46 + 14), 3)
            for i, ch in enumerate(txt):
                e = m.text_extents(ch)

                def tp(c, ch=ch, e=e, i=i):
                    c.move_to(-e.width / 2 - e.x_bearing, i * 46); c.text_path(ch)
                stroke_both(tp, 2.6)
    m.restore(); g.restore()


# ------------------------------------------------------------------ sky
def draw_sky(L, t, cam, moon=True, lightning=0.0, moon_pos=None, moon_r=None):
    lay = layers()
    L.save(); apply_cam(L, cam, 0.12)
    m = L.m
    gr = cairo.LinearGradient(0, -2600, 0, 1500)
    gr.add_color_stop_rgb(0, *hexc("07041a")); gr.add_color_stop_rgb(0.45, *SKY_TOP)
    gr.add_color_stop_rgb(0.75, *SKY_MID); gr.add_color_stop_rgb(1, *SKY_LOW)
    m.rectangle(-3000, -4000, 7000, 7000); m.set_source(gr); m.fill()
    for (x, y, r, ph) in lay["stars"]:
        a = 0.5 + 0.5 * math.sin(t * 2.5 + ph * 3)
        m.arc(x, y, r * 0.8, 0, 6.29); m.set_source_rgba(1, 0.95, 1, 0.35 + 0.6 * a); m.fill()
        if r > 2.8:
            L.g.arc(x, y, 6, 0, 6.29); L.g.set_source_rgba(1, 0.8, 1, 0.5 * a); L.g.fill()
    if lightning > 0:
        m.rectangle(-3000, -4000, 7000, 7000); m.set_source_rgba(*hexc("e6d6ff"), 0.45 * lightning); m.fill()
    L.restore()
    if moon:
        L.save(); apply_cam(L, cam, 0.2)
        mx, my = moon_pos or (720, 360)
        draw_moon(L, mx, my, moon_r or 170)
        L.restore()


def draw_moon(L, mx, my, r):
    m, g = L.m, L.g
    g.arc(mx, my, r * 1.7, 0, 6.29); g.set_source_rgba(*hexc("ff7ad0"), 0.22); g.fill()
    g.arc(mx, my, r * 1.08, 0, 6.29); g.set_source_rgba(*hexc("ffc8ec"), 0.38); g.fill()
    gr = cairo.RadialGradient(mx - r * 0.3, my - r * 0.3, r * 0.1, mx, my, r)
    gr.add_color_stop_rgb(0, *hexc("fffdf2")); gr.add_color_stop_rgb(1, *hexc("ffd9ef"))
    m.arc(mx, my, r, 0, 6.29); m.set_source(gr); m.fill()
    rnd = random.Random(3)
    for _ in range(9):
        a = rnd.random() * 6.28; d = rnd.random() * r * 0.7; cr = r * rnd.uniform(0.06, 0.18)
        m.arc(mx + math.cos(a) * d, my + math.sin(a) * d, cr, 0, 6.29)
        m.set_source_rgba(*hexc("f2b8da"), 0.45); m.fill()


def lightning_bolt(L, x, y, seed, a=1.0, length=1300):
    rnd = random.Random(seed)
    pts = [(x, y)]
    for i in range(14):
        x += rnd.uniform(-70, 70); y += length / 14
        pts.append((x, y))
    for c, w, col in ((L.g, 26, hexc("c9a8ff")), (L.m, 6, (1, 1, 1))):
        poly(c, pts, close=False); c.set_line_width(w); c.set_source_rgba(*col, a); c.stroke()


# ------------------------------------------------------------------ city layers
def draw_city(L, t, cam, wet=0.0):
    lay = layers()
    for name, f in (("far", 0.35), ("mid", 0.55)):
        L.save(); apply_cam(L, cam, f)
        lay[name].paint(L)
        for sg in lay[name].signs:
            neon_sign(L, sg, t)
        L.restore()
    L.save(); apply_cam(L, cam, 0.8)
    lay["near"].paint(L)
    for sg in lay["near"].signs:
        neon_sign(L, sg, t)
    L.restore()


# ------------------------------------------------------------------ rooftop
def erase_glow(L, pathfn):
    g = L.g
    g.save(); g.set_operator(cairo.OPERATOR_CLEAR); g.new_path(); pathfn(g); g.fill(); g.restore()


def water_tower(L, x, t, split=0.0, split_dir=1, light=(-1, -0.7)):
    m = L.m
    wood, dark = hexc("6b3b4f"), hexc("2a1830")
    top, bot, w = 600, 1000, 300
    # legs + braces
    for lx in (x - w * 0.42, x - w * 0.14, x + w * 0.14, x + w * 0.42):
        cel(m, lambda c, lx=lx: c.rectangle(lx - 9, bot - 10, 18, PARAPET + 40 - bot), dark, lw=5)
    m.set_source_rgb(*OUTLINE); m.set_line_width(6)
    for yy in (bot + 80, bot + 200):
        m.move_to(x - w * 0.42, yy); m.line_to(x + w * 0.42, yy + 110); m.move_to(x + w * 0.42, yy)
        m.line_to(x - w * 0.42, yy + 110)
    m.stroke()
    cut_y = lerp(top, bot, 0.42)

    def tank(c, part):
        # part: 0 whole, 1 upper, 2 lower
        def body(cc):
            cc.move_to(x - w / 2, top); cc.line_to(x + w / 2, top); cc.line_to(x + w / 2, bot)
            cc.curve_to(x + w / 2, bot + 34, x - w / 2, bot + 34, x - w / 2, bot); cc.close_path()
        cel(c, body, wood, lw=7, light=light, shade=0.08, rim=hexc("ff3fb4"))
        c.save(); c.new_path(); body(c); c.clip()
        for i in range(1, 9):
            xx = x - w / 2 + i * w / 9
            c.move_to(xx, top); c.line_to(xx, bot + 40)
        c.set_source_rgba(*OUTLINE, 0.5); c.set_line_width(3); c.stroke()
        c.restore()
        for yy in (top + 70, top + 200, bot - 40):
            c.move_to(x - w / 2, yy); c.curve_to(x - w / 6, yy + 24, x + w / 6, yy + 24, x + w / 2, yy)
            c.set_source_rgb(*hexc("221a2c")); c.set_line_width(9); c.stroke()
        # cone roof
        cel(c, lambda cc: poly(cc, [(x - w / 2 - 20, top + 4), (x, top - 150), (x + w / 2 + 20, top + 4)]),
            hexc("3d2440"), lw=7, light=light)
        flat(c, lambda cc: ellipse(cc, x, top - 150, 10, 10), hexc("ff2a3a"), lw=4)

    erase_glow(L, lambda c: c.rectangle(x - w / 2 - 20, top - 150, w + 40, bot - top + 190))
    if split <= 0:
        tank(m, 0)
        return
    # sliced: lower part stays, upper part slides along the diagonal cut and tilts
    def cutline(c, above):
        c.move_to(x - w, cut_y + 60 * split_dir); c.line_to(x + w, cut_y - 60 * split_dir)
        if above:
            c.line_to(x + w, top - 400); c.line_to(x - w, top - 400)
        else:
            c.line_to(x + w, bot + 200); c.line_to(x - w, bot + 200)
        c.close_path()
    m.save(); m.new_path(); cutline(m, False); m.clip(); tank(m, 2); m.restore()
    s = ease_out(split, 2)
    m.save()
    m.translate(x, cut_y); m.translate(split_dir * 90 * s, -50 * s + 260 * s * s); m.rotate(split_dir * 0.35 * s)
    m.translate(-x, -cut_y)
    m.new_path(); cutline(m, True); m.clip(); tank(m, 1)
    m.restore()


def antenna(L, x, t, light=(-1, -0.7)):
    m = L.m
    top = 380
    col = hexc("3a3150")
    cel(m, lambda c: poly(c, [(x - 7, PARAPET + 30), (x - 3, top), (x + 3, top), (x + 7, PARAPET + 30)]), col, lw=5)
    for i, yy in enumerate(range(top + 80, PARAPET, 140)):
        hw = 30 + i * 8
        m.move_to(x - hw, yy); m.line_to(x + hw, yy)
        m.move_to(x - hw * 0.6, yy + 30); m.line_to(x + hw * 0.6, yy + 30)
    m.set_source_rgb(*OUTLINE); m.set_line_width(9); m.stroke_preserve()
    for i, yy in enumerate(range(top + 80, PARAPET, 140)):
        hw = 30 + i * 8
        m.move_to(x - hw, yy); m.line_to(x + hw, yy)
    m.set_source_rgb(*col); m.set_line_width(4); m.stroke()
    # guy wires
    m.move_to(x, top + 120); m.line_to(x - 180, PARAPET + 20); m.move_to(x, top + 120); m.line_to(x + 160,
                                                                                                 PARAPET + 20)
    m.set_source_rgba(*OUTLINE, 0.7); m.set_line_width(2.5); m.stroke()
    blink = 0.5 + 0.5 * math.sin(t * 4)
    flat(m, lambda c: ellipse(c, x, top - 6, 9, 9), mix(hexc("801020"), hexc("ff3040"), blink), lw=4)
    L.g.arc(x, top - 6, 30, 0, 6.29); L.g.set_source_rgba(*hexc("ff2040"), blink); L.g.fill()


def ac_unit(L, x, y, t, w=170, h=120, light=(-1, -0.7)):
    m = L.m
    cel(m, lambda c: c.rectangle(x, y - h, w, h), hexc("5d5674"), lw=6, light=light, shade=0.1)
    flat(m, lambda c: c.rectangle(x, y - h, w, 14), hexc("8a83a3"))
    m.rectangle(x, y - h, w, h); m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()
    cx, cy, r = x + w * 0.38, y - h * 0.48, h * 0.34
    flat(m, lambda c: c.arc(cx, cy, r, 0, 6.29), hexc("2a2538"), lw=5)
    m.save(); m.translate(cx, cy); m.rotate(t * 14)
    for k in range(3):
        m.rotate(2.094)
        m.move_to(0, 0); m.curve_to(r * 0.3, -r * 0.4, r * 0.8, -r * 0.2, r * 0.85, 0); m.close_path()
    m.set_source_rgb(*hexc("4a4460")); m.fill(); m.restore()
    for k in range(5):
        m.move_to(x + w * 0.72, y - h + 30 + k * 16); m.line_to(x + w - 12, y - h + 30 + k * 16)
    m.set_source_rgb(*OUTLINE); m.set_line_width(3); m.stroke()


PUDDLES = [(160, 1640, 150, 26), (620, 1700, 210, 34), (900, 1600, 120, 20), (360, 1820, 240, 40),
           (-200, 1720, 180, 30), (1250, 1760, 200, 34), (820, 1880, 170, 30)]


def draw_roof(L, t, cam, wet=0.0, tower_split=0.0, crack=None, show_tower=True, show_antenna=True):
    L.save(); apply_cam(L, cam, 1.0)
    m = L.m
    # parapet wall (back edge)
    flat(m, lambda c: c.rectangle(-2500, PARAPET - 40, 6000, 40), hexc("3a2c58"))
    flat(m, lambda c: c.rectangle(-2500, PARAPET - 40, 6000, 8), hexc("8a5cc0"))
    m.move_to(-2500, PARAPET - 40); m.line_to(3500, PARAPET - 40)
    m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()
    # floor
    gr = cairo.LinearGradient(0, PARAPET, 0, 2300)
    gr.add_color_stop_rgb(0, *hexc("3b2a5c")); gr.add_color_stop_rgb(1, *hexc("1b1230"))
    m.rectangle(-2500, PARAPET, 6000, 1600); m.set_source(gr); m.fill()
    m.move_to(-2500, PARAPET); m.line_to(3500, PARAPET); m.set_source_rgb(*OUTLINE); m.set_line_width(6); m.stroke()
    erase_glow(L, lambda c: c.rectangle(-2500, PARAPET - 40, 6000, 1700))
    # tile seams with perspective
    vp = (540, 1000)
    m.set_source_rgba(*hexc("120b22"), 0.7); m.set_line_width(3)
    yy, gap = PARAPET + 30, 34
    while yy < 2400:
        m.move_to(-2500, yy); m.line_to(3500, yy); yy += gap; gap *= 1.22
    for k in range(-30, 31):
        bx = 540 + k * 200
        tx = vp[0] + (bx - vp[0]) * 0.18
        m.move_to(tx, PARAPET); m.line_to(vp[0] + (bx - vp[0]) * 2.6, 2400)
    m.stroke()
    # props behind fighters
    if show_tower:
        water_tower(L, 70, t, tower_split)
    ac_unit(L, 470, PARAPET + 30, t)
    ac_unit(L, 660, PARAPET + 20, t * 1.3, w=130, h=100)
    ac_unit(L, -620, PARAPET + 30, t, w=200, h=140)
    ac_unit(L, 1500, PARAPET + 30, t, w=180, h=120)
    # vent pipe
    cel(m, lambda c: c.rectangle(1180, PARAPET - 130, 34, 160), hexc("4e4766"), lw=5)
    cel(m, lambda c: ellipse(c, 1197, PARAPET - 130, 30, 12), hexc("6b6388"), lw=5)
    if show_antenna:
        antenna(L, 985, t)
    # wet floor: sheen + puddles reflecting the neon
    if wet > 0:
        m.rectangle(-2500, PARAPET, 6000, 1600); m.set_source_rgba(*hexc("6a3cff"), 0.10 * wet); m.fill()
        for i, (px, py, rx, ry) in enumerate(PUDDLES):
            m.save(); m.new_path(); ellipse(m, px, py, rx, ry); m.clip()
            g2 = cairo.LinearGradient(px - rx, 0, px + rx, 0)
            g2.add_color_stop_rgba(0, *hexc("2a1050"), wet * 0.9)
            g2.add_color_stop_rgba(0.5, *hexc("5a2a8a"), wet * 0.9)
            g2.add_color_stop_rgba(1, *hexc("2a1050"), wet * 0.9)
            m.set_source(g2); m.paint()
            for j in range(4):
                col = NEON[(i + j) % len(NEON)]
                xx = px - rx + (j + 0.5) * rx / 2 + math.sin(t * 2 + j + i) * 6
                m.rectangle(xx - 6, py - ry, 12, ry * 2); m.set_source_rgba(*col, 0.55 * wet); m.fill()
                L.g.rectangle(xx - 8, py - ry * 0.6, 16, ry * 1.2); L.g.set_source_rgba(*col, 0.45 * wet); L.g.fill()
            # moon reflection
            m.arc(px + rx * 0.3, py, ry * 0.5, 0, 6.29); m.set_source_rgba(1, .9, .97, 0.5 * wet); m.fill()
            # ripples
            for j in range(3):
                ph = (t * 1.6 + j * 0.37 + i * 0.21) % 1.0
                ellipse(m, px + (j - 1) * rx * 0.4, py + (j % 2) * ry * 0.2, rx * 0.25 * ph + 4, ry * 0.25 * ph + 1.5)
                m.set_source_rgba(1, 1, 1, 0.5 * (1 - ph) * wet); m.set_line_width(2); m.stroke()
            m.restore()
            ellipse(m, px, py, rx, ry); m.set_source_rgba(*OUTLINE, 0.6 * wet); m.set_line_width(3); m.stroke()
    if crack is not None:
        draw_crack(L, *crack)
    L.restore()


def draw_crack(L, x, y, p, seed=4):
    if p <= 0:
        return
    m = L.m
    rnd = random.Random(seed)
    for k in range(7):
        a = math.pi + (k / 6) * math.pi + rnd.uniform(-0.2, 0.2)
        a = a if k % 2 else -a * 0.0 + a
        pts = [(x, y)]
        xx, yy = x, y
        ln = rnd.uniform(140, 300) * ease_out(p, 2)
        for i in range(6):
            aa = a + rnd.uniform(-0.5, 0.5)
            xx += math.cos(aa) * ln / 6; yy += math.sin(aa) * ln / 6 * 0.35
            pts.append((xx, yy))
        poly(m, pts, close=False)
        m.set_source_rgb(*OUTLINE); m.set_line_width(7 * (1 - k * 0.05)); m.stroke()
        poly(L.g, pts, close=False); L.g.set_source_rgba(*hexc("7dff2a"), 0.5 * (1 - p * 0.5)); L.g.set_line_width(10)
        L.g.stroke()
    flat(m, lambda c: ellipse(c, x, y, 70 * ease_out(p), 16 * ease_out(p)), OUTLINE, alpha=0.8)
    # debris chunks
    for k in range(10):
        a = -math.pi * rnd.uniform(0.1, 0.9)
        v = rnd.uniform(400, 900)
        tt = p * 0.8
        px, py = x + math.cos(a) * v * tt, y + math.sin(a) * v * tt + 1400 * tt * tt
        if py < y + 20:
            sz = rnd.uniform(8, 20)
            flat(m, lambda c, px=px, py=py, sz=sz: poly(c, [(px - sz, py), (px, py - sz * 0.8), (px + sz * 0.9, py + sz * 0.3)]),
                 hexc("4a3a6a"), lw=3)


def dust(L, x, y, p, n=9, spread=260, col=None, seed=1):
    if p <= 0 or p >= 1:
        return
    col = col or hexc("b9a6d6")
    m = L.m
    rnd = random.Random(seed)
    for k in range(n):
        side = 1 if k % 2 else -1
        d = spread * ease_out(p, 2.5) * rnd.uniform(0.5, 1.1)
        cx = x + side * d
        cy = y - rnd.uniform(10, 60) * ease_out(p) - 10
        r = (30 + rnd.uniform(0, 40)) * (0.5 + p)
        cel(m, lambda c, cx=cx, cy=cy, r=r: ellipse(c, cx, cy, r, r * 0.75), col, lw=5, alpha=1 - p, shade=0.2)


# ------------------------------------------------------------------ screen-space weather
def petals(L, t, density=1.0, seed=7, wind=1.0):
    m = L.m
    rnd = random.Random(seed)
    n = int(26 * density)
    for i in range(n):
        sp = rnd.uniform(80, 200) * wind
        y0 = rnd.uniform(-200, H)
        x0 = rnd.uniform(0, W + 400)
        ph = rnd.random() * 6.28
        sz = rnd.uniform(10, 22)
        x = (x0 - t * sp * 1.4) % (W + 400) - 200
        y = (y0 + t * sp * 0.6 + math.sin(t * 1.3 + ph) * 40) % (H + 300) - 150
        rot = t * rnd.uniform(1, 3) + ph
        flipf = abs(math.sin(t * 2.2 + ph)) * 0.8 + 0.2
        m.save(); m.translate(x, y); m.rotate(rot); m.scale(1, flipf)
        m.move_to(0, -sz); m.curve_to(sz * 0.9, -sz * 0.6, sz * 0.7, sz * 0.7, 0, sz)
        m.curve_to(-sz * 0.7, sz * 0.7, -sz * 0.9, -sz * 0.6, -sz * 0.25, -sz * 0.9)
        m.line_to(0, -sz * 0.6); m.close_path()
        m.set_source_rgba(*hexc("ffb3d4"), 0.95); m.fill_preserve()
        m.set_source_rgba(*hexc("b0306a"), 0.9); m.set_line_width(2); m.stroke()
        m.restore()


def single_petal(L, x, y, rot, sz=22, glow=True):
    m = L.m
    for c in ((m, L.g) if glow else (m,)):
        c.save(); c.translate(x, y); c.rotate(rot)
        c.move_to(0, -sz); c.curve_to(sz * 0.9, -sz * 0.6, sz * 0.7, sz * 0.7, 0, sz)
        c.curve_to(-sz * 0.7, sz * 0.7, -sz * 0.9, -sz * 0.6, -sz * 0.25, -sz * 0.9)
        c.line_to(0, -sz * 0.6); c.close_path()
        if c is m:
            c.set_source_rgb(*hexc("ffc0dc")); c.fill_preserve()
            c.set_source_rgb(*hexc("a02860")); c.set_line_width(3); c.stroke()
        else:
            c.set_source_rgba(*hexc("ff7ab8"), 0.4); c.fill()
        c.restore()


def rain(L, t, k=1.0, seed=9, angle=1.86):
    if k <= 0:
        return
    m = L.m
    rnd = random.Random(seed)
    dx, dy = math.cos(angle), math.sin(angle)
    n = int(230 * k)
    for i in range(n):
        x0, y0 = rnd.uniform(-300, W + 600), rnd.uniform(0, H + 400)
        sp = rnd.uniform(2600, 3600)
        ln = rnd.uniform(50, 120)
        d = (t * sp + y0) % (H + 400)
        x = x0 + dx / dy * d - 300
        y = d - 200
        m.move_to(x, y); m.line_to(x + dx * ln, y + dy * ln)
        m.set_source_rgba(*hexc("d9d0ff"), rnd.uniform(0.25, 0.6))
        m.set_line_width(rnd.uniform(1.5, 3.2)); m.stroke()


def splashes(L, t, k=1.0, seed=13, y0=1380, y1=2000, x0=-400, x1=1500):
    if k <= 0:
        return
    m = L.m
    n = int(40 * k)
    for i in range(n):
        rnd = random.Random(seed * 1000 + i * 7 + int(t * 7 + i * 0.37))
        life = (t * 7 + i * 0.37) % 1.0
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        s = 0.5 + (y - y0) / (y1 - y0)
        r = 18 * s * life
        m.save(); m.translate(x, y); m.scale(1, 0.35)
        m.arc(0, 0, r + 2, math.pi, 2 * math.pi)
        m.restore()
        m.set_source_rgba(*hexc("e6deff"), 0.7 * (1 - life)); m.set_line_width(2.4); m.stroke()
        if life < 0.5:
            for sgn in (-1, 1):
                m.move_to(x + sgn * 4 * s, y); m.line_to(x + sgn * 12 * s, y - 16 * s * (0.5 + life))
            m.set_source_rgba(1, 1, 1, 0.7 * (1 - life * 2)); m.set_line_width(2); m.stroke()
