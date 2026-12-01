"""Sumi-e world: paper sky, huge red sun, ink-wash mountains, misty city of tiled roofs and pagodas, red lanterns,
a temple-roof terrace (wooden cistern, fire-watch pole, stone lanterns, pines), petals, ink rain and puddles."""
import math
import random
import cairo
from gfx import (W, H, SS, GS, OUTLINE, cel, flat, poly, smooth_path, ellipse, hexc, darker, mix, lerp, clamp,
                 ease_out, FONT, PAPER, INK, RED, brush_line, enso)

GROUND = 1560
PARAPET = 1330
NEON = [hexc("e8321e"), hexc("ff7a2a"), hexc("ffb43a"), hexc("d3271b"), hexc("ff5a3c"), hexc("f08a3a")]
SKY_TOP, SKY_MID, SKY_LOW = hexc("d9cdb6"), hexc("efd6b4"), hexc("f3b98a")
LANTERN = hexc("e8321e")
WOOD = hexc("8c6a4c")
STONE = hexc("a39c90")
_STORM = [0.0]


def cam_for(cam, f):
    cx, cy, z = cam["cx"], cam["cy"], cam.get("zoom", 1.0)
    return dict(cx=W / 2 + (cx - W / 2) * f, cy=H / 2 + (cy - H / 2) * f, zoom=1 + (z - 1) * f,
                rot=cam.get("rot", 0.0), sx=cam.get("sx", 0.0), sy=cam.get("sy", 0.0))


def apply_cam(L, cam, f=1.0):
    c = cam_for(cam, f)
    L.camera(c["cx"], c["cy"], c["zoom"], c["rot"], c["sx"] * (0.5 + 0.5 * f), c["sy"] * (0.5 + 0.5 * f))


def erase_glow(L, pathfn):
    g = L.g
    g.save(); g.set_operator(cairo.OPERATOR_CLEAR); g.new_path(); pathfn(g); g.fill(); g.restore()


# ------------------------------------------------------------------ prerendered layers
class Skyline:
    def __init__(self, x0, y0, w, h, seed, build):
        self.x0, self.y0, self.w, self.h = x0, y0, w, h
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * SS), int(h * SS))
        self.glow = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * GS), int(h * GS))
        m = cairo.Context(self.surf); m.scale(SS, SS); m.translate(-x0, -y0)
        g = cairo.Context(self.glow); g.scale(GS, GS); g.translate(-x0, -y0)
        for c in (m, g):
            c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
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


def ridge(x0, x1, base, amp, rnd, step=12):
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]
    fr = [rnd.uniform(0.002, 0.004), rnd.uniform(0.006, 0.01), rnd.uniform(0.02, 0.03), rnd.uniform(0.05, 0.08)]
    am = [1.0, 0.45, 0.15, 0.05]
    pts = []
    x = x0
    while x <= x1:
        y = base - amp * sum(a * (0.5 + 0.5 * math.sin(x * f + p)) for a, f, p in zip(am, fr, ph))
        pts.append((x, y)); x += step
    return pts


def mountain(m, pts, bottom, ink_a):
    poly(m, pts + [(pts[-1][0], bottom), (pts[0][0], bottom)])
    top = min(p[1] for p in pts)
    g = cairo.LinearGradient(0, top, 0, bottom)
    g.add_color_stop_rgba(0, *INK, ink_a); g.add_color_stop_rgba(0.35, *INK, ink_a * 0.55)
    g.add_color_stop_rgba(1, *INK, 0.0)
    m.set_source(g); m.fill()
    # dry-brush ridge line
    brush_line(m, pts[::3], 10, INK, ink_a * 0.9, seed=int(top), taper=False)


def pagoda(m, x, base, s, a, tiers=5):
    col = (*INK, a)
    y = base
    w = 120 * s
    for k in range(tiers):
        h = 70 * s
        m.rectangle(x - w * 0.32, y - h, w * 0.64, h); m.set_source_rgba(*col); m.fill()
        # sweeping roof
        m.move_to(x - w * 0.75, y - h + 6 * s)
        m.curve_to(x - w * 0.45, y - h - 4 * s, x - w * 0.25, y - h - 24 * s, x, y - h - 30 * s)
        m.curve_to(x + w * 0.25, y - h - 24 * s, x + w * 0.45, y - h - 4 * s, x + w * 0.75, y - h + 6 * s)
        m.line_to(x + w * 0.55, y - h + 12 * s); m.line_to(x - w * 0.55, y - h + 12 * s); m.close_path()
        m.set_source_rgba(*col); m.fill()
        y -= h + 14 * s
        w *= 0.86
    m.move_to(x, y + 10 * s); m.line_to(x, y - 80 * s); m.set_line_width(5 * s); m.set_source_rgba(*col); m.stroke()


def house_roof(m, x, base, w, h, a, rnd):
    """A gabled tiled roof seen from the side, with a little wall underneath."""
    m.rectangle(x - w * 0.42, base - h * 0.6, w * 0.84, h); m.set_source_rgba(*INK, a * 0.7); m.fill()
    m.move_to(x - w * 0.6, base - h * 0.55)
    m.curve_to(x - w * 0.4, base - h * 0.62, x - w * 0.2, base - h * 1.15, x, base - h * 1.2)
    m.curve_to(x + w * 0.2, base - h * 1.15, x + w * 0.4, base - h * 0.62, x + w * 0.6, base - h * 0.55)
    m.close_path(); m.set_source_rgba(*INK, a); m.fill()


def build_far(sk, m, g, rnd):
    for base, amp, a in ((1250, 520, 0.22), (1350, 380, 0.32), (1450, 260, 0.45)):
        mountain(m, ridge(sk.x0, sk.x0 + sk.w, base, amp, rnd), sk.y0 + sk.h, a)
    pagoda(m, 380, 1240, 0.9, 0.5)
    pagoda(m, 1650, 1300, 0.7, 0.45, 4)


def build_mid(sk, m, g, rnd):
    # rows of roofs receding into mist
    for row, (base, a, sc) in enumerate(((1120, 0.3, 0.7), (1220, 0.5, 0.9), (1320, 0.72, 1.1))):
        x = sk.x0
        while x < sk.x0 + sk.w:
            w = rnd.uniform(150, 260) * sc
            h = rnd.uniform(70, 120) * sc
            b = base + rnd.uniform(-20, 20)
            if rnd.random() < 0.08:
                pagoda(m, x, b + 40, 0.8 * sc, a, rnd.randint(3, 5))
            else:
                house_roof(m, x, b, w, h, a, rnd)
            if rnd.random() < 0.5:
                lx, ly = x + rnd.uniform(-w * 0.3, w * 0.3), b - h * 0.2
                sk.signs.append(dict(x=lx, y=ly, s=0.5 + 0.3 * row, ph=rnd.random() * 9))
            x += w * rnd.uniform(0.7, 1.0)
        # mist band
        gr = cairo.LinearGradient(0, base - 40, 0, base + 160)
        gr.add_color_stop_rgba(0, *PAPER, 0.0); gr.add_color_stop_rgba(0.6, *PAPER, 0.75)
        gr.add_color_stop_rgba(1, *PAPER, 0.0)
        m.rectangle(sk.x0, base - 40, sk.w, 200); m.set_source(gr); m.fill()


def build_near(sk, m, g, rnd):
    # two big temple halls framing the shot, dark ink
    for bx, top, bw in ((-760, 640, 600), (1180, 700, 520), (1900, 600, 560), (-1300, 700, 420)):
        m.rectangle(bx + bw * 0.1, top, bw * 0.8, 1900 - top); m.set_source_rgba(*INK, 0.85); m.fill()
        for k in range(3):
            yy = top + k * 300
            ww = bw * (1.15 - k * 0.05)
            m.move_to(bx + bw / 2 - ww / 2 - 40, yy + 50)
            m.curve_to(bx + bw / 2 - ww * 0.2, yy + 20, bx + bw / 2 - ww * 0.1, yy - 40, bx + bw / 2, yy - 50)
            m.curve_to(bx + bw / 2 + ww * 0.1, yy - 40, bx + bw / 2 + ww * 0.2, yy + 20, bx + bw / 2 + ww / 2 + 40,
                       yy + 50)
            m.line_to(bx + bw / 2 + ww / 2, yy + 64); m.line_to(bx + bw / 2 - ww / 2, yy + 64); m.close_path()
            m.set_source_rgba(*INK, 0.92); m.fill()
            # paper windows glowing warm
            for j in range(5):
                wx = bx + bw * 0.18 + j * bw * 0.13
                m.rectangle(wx, yy + 110, bw * 0.08, 90); m.set_source_rgba(*hexc("f6c27a"), 0.85); m.fill()
                g.rectangle(wx - 6, yy + 104, bw * 0.08 + 12, 102); g.set_source_rgba(*hexc("ff9a3a"), 0.35); g.fill()
            for j in range(4):
                sk.signs.append(dict(x=bx + bw * (0.15 + 0.23 * j), y=yy + 78, s=1.3, ph=rnd.random() * 9))


_LAYERS = {}


def layers():
    if not _LAYERS:
        _LAYERS["far"] = Skyline(-1500, 700, 4200, 1000, 11, build_far)
        _LAYERS["mid"] = Skyline(-1600, 850, 4400, 800, 23, build_mid)
        _LAYERS["near"] = Skyline(-1500, 500, 4200, 1450, 37, build_near)
        rnd = random.Random(5)
        _LAYERS["stars"] = [(rnd.uniform(-1500, 2600), rnd.uniform(-2600, 1100), rnd.uniform(1, 3.2),
                             rnd.random() * 6.28) for _ in range(60)]
        _LAYERS["clouds"] = [(rnd.uniform(-1500, 2600), rnd.uniform(-1400, 700), rnd.uniform(300, 900),
                              rnd.uniform(14, 40), rnd.randint(0, 999)) for _ in range(26)]
    return _LAYERS


def lantern(L, x, y, s, t, ph):
    m, g = L.m, L.g
    sway = math.sin(t * 2 + ph) * 0.08
    m.save(); m.translate(x, y); m.rotate(sway); m.scale(s, s)
    flat(m, lambda c: ellipse(c, 0, 14, 12, 16), LANTERN)
    m.rectangle(-8, -4, 16, 4); m.rectangle(-8, 30, 16, 4); m.set_source_rgb(*INK); m.fill()
    m.restore()
    fl = 0.8 + 0.2 * math.sin(t * 9 + ph * 3)
    g.arc(x, y + 14 * s, 26 * s, 0, 6.29); g.set_source_rgba(*hexc("ff5a1a"), 0.55 * fl); g.fill()


# ------------------------------------------------------------------ sky
def draw_sky(L, t, cam, moon=True, lightning=0.0, moon_pos=None, moon_r=None, storm=None):
    lay = layers()
    storm = _STORM[0] if storm is None else storm
    L.save(); apply_cam(L, cam, 0.12)
    m = L.m
    gr = cairo.LinearGradient(0, -2600, 0, 1500)
    gr.add_color_stop_rgb(0, *mix(SKY_TOP, INK, 0.25)); gr.add_color_stop_rgb(0.45, *SKY_TOP)
    gr.add_color_stop_rgb(0.75, *SKY_MID); gr.add_color_stop_rgb(1, *SKY_LOW)
    m.rectangle(-3000, -4000, 7000, 7000); m.set_source(gr); m.fill()
    L.restore()
    if moon:
        L.save(); apply_cam(L, cam, 0.2)
        mx, my = moon_pos or (720, 360)
        draw_moon(L, mx, my, moon_r or 190)
        L.restore()
    # ink clouds drifting across the sun
    L.save(); apply_cam(L, cam, 0.15)
    for (x, y, ln, w, sd) in lay["clouds"]:
        xx = (x + t * 18) % 4200 - 1500
        pts = [(xx + i * ln / 10, y + math.sin(i * 0.7 + sd) * 8) for i in range(11)]
        brush_line(L.m, pts, w, INK, 0.18 + 0.5 * storm, seed=sd)
    if storm > 0:
        m.rectangle(-3000, -4000, 7000, 7000); m.set_source_rgba(*mix(INK, (0.3, 0.3, 0.4), 0.3), 0.5 * storm); m.fill()
    if lightning > 0:
        m.rectangle(-3000, -4000, 7000, 7000); m.set_source_rgba(1, 1, 1, 0.65 * lightning); m.fill()
    # crows
    if storm < 0.5:
        for i in range(7):
            bx = (200 + i * 140 + t * (60 + i * 7)) % 2200 - 400
            by = 200 + math.sin(i * 1.7) * 120 + math.sin(t * 2 + i) * 10
            fl = math.sin(t * 9 + i) * 8
            m.move_to(bx - 14, by - fl); m.curve_to(bx - 6, by - 6, bx - 2, by, bx, by + 2)
            m.curve_to(bx + 2, by, bx + 6, by - 6, bx + 14, by - fl)
            m.set_source_rgba(*INK, 0.7); m.set_line_width(3); m.stroke()
    L.restore()


def draw_moon(L, mx, my, r):
    """The red sun: flat vermilion disc with a brushy edge and soft glow."""
    m, g = L.m, L.g
    g.arc(mx, my, r * 1.25, 0, 6.29); g.set_source_rgba(*hexc("ff3a12"), 0.35); g.fill()
    gr = cairo.RadialGradient(mx - r * 0.25, my - r * 0.25, r * 0.1, mx, my, r)
    gr.add_color_stop_rgb(0, *hexc("f0442a")); gr.add_color_stop_rgb(1, *hexc("c81f14"))
    m.arc(mx, my, r, 0, 6.29); m.set_source(gr); m.fill()
    enso(m, mx, my, r, 77, hexc("a3150e"), 0.55, r * 0.08, a0=0.3, sweep=6.28)


def lightning_bolt(L, x, y, seed, a=1.0, length=1300):
    rnd = random.Random(seed)
    pts = [(x, y)]
    for i in range(14):
        x += rnd.uniform(-70, 70); y += length / 14
        pts.append((x, y))
    for c, w, col in ((L.g, 26, (1, 1, 1)), (L.m, 14, INK), (L.m, 6, (1, 1, 1))):
        poly(c, pts, close=False); c.set_line_width(w); c.set_source_rgba(*col, a); c.stroke()


# ------------------------------------------------------------------ city layers
def draw_city(L, t, cam, wet=0.0):
    lay = layers()
    for name, f in (("far", 0.35), ("mid", 0.55)):
        L.save(); apply_cam(L, cam, f)
        lay[name].paint(L)
        for sg in lay[name].signs:
            lantern(L, sg["x"], sg["y"], sg["s"], t, sg["ph"])
        L.restore()
    L.save(); apply_cam(L, cam, 0.8)
    lay["near"].paint(L)
    for sg in lay["near"].signs:
        lantern(L, sg["x"], sg["y"], sg["s"], t, sg["ph"])
    L.restore()
    if _STORM[0] > 0:
        m = L.m
        m.save(); m.identity_matrix(); m.scale(SS, SS)
        m.rectangle(0, 0, W, H); m.set_source_rgba(*INK, 0.25 * _STORM[0]); m.fill(); m.restore()


# ------------------------------------------------------------------ rooftop props
def water_tower(L, x, t, split=0.0, split_dir=1, light=(-1, -0.7)):
    """Wooden water cistern on stilts (keeps the old name/API)."""
    m = L.m
    wood, dark = WOOD, hexc("3a2c22")
    top, bot, w = 600, 1000, 300
    for lx in (x - w * 0.42, x - w * 0.14, x + w * 0.14, x + w * 0.42):
        cel(m, lambda c, lx=lx: c.rectangle(lx - 10, bot - 10, 20, PARAPET + 40 - bot), dark, lw=5)
    for yy in (bot + 80, bot + 200):
        brush_line(m, [(x - w * 0.42, yy), (x + w * 0.42, yy + 110)], 10, INK, 0.9, seed=yy)
        brush_line(m, [(x + w * 0.42, yy), (x - w * 0.42, yy + 110)], 10, INK, 0.9, seed=yy + 1)
    cut_y = lerp(top, bot, 0.42)
    erase_glow(L, lambda c: c.rectangle(x - w / 2 - 40, top - 150, w + 80, bot - top + 190))

    def tank(c, part):
        def body(cc):
            cc.move_to(x - w / 2, top); cc.line_to(x + w / 2, top); cc.line_to(x + w / 2, bot)
            cc.curve_to(x + w / 2, bot + 34, x - w / 2, bot + 34, x - w / 2, bot); cc.close_path()
        cel(c, body, wood, lw=7, light=light, shade=0.08)
        c.save(); c.new_path(); body(c); c.clip()
        for i in range(1, 9):
            xx = x - w / 2 + i * w / 9
            c.move_to(xx, top); c.line_to(xx, bot + 40)
        c.set_source_rgba(*INK, 0.45); c.set_line_width(3); c.stroke()
        c.restore()
        for yy in (top + 70, top + 200, bot - 40):
            c.move_to(x - w / 2, yy); c.curve_to(x - w / 6, yy + 24, x + w / 6, yy + 24, x + w / 2, yy)
            c.set_source_rgb(*INK); c.set_line_width(9); c.stroke()
        # little tiled roof hat
        def hat(cc):
            cc.move_to(x - w / 2 - 50, top + 10)
            cc.curve_to(x - w / 4, top - 10, x - w / 8, top - 90, x, top - 110)
            cc.curve_to(x + w / 8, top - 90, x + w / 4, top - 10, x + w / 2 + 50, top + 10)
            cc.close_path()
        cel(c, hat, hexc("2a2a2e"), lw=7, light=light)
        flat(c, lambda cc: ellipse(cc, x, top - 112, 10, 10), RED, lw=4)

    if split <= 0:
        tank(m, 0)
        return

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
    """Fire-watch pole: tall bamboo mast with ladder, a tiny roof and a bell; platform top at y=380."""
    m = L.m
    top = 380
    for dx in (-16, 16):
        cel(m, lambda c, dx=dx: poly(c, [(x + dx * 1.6 - 6, PARAPET + 30), (x + dx - 4, top), (x + dx + 4, top),
                                         (x + dx * 1.6 + 6, PARAPET + 30)]), hexc("6b5a3a"), lw=5)
    yy = top + 40
    while yy < PARAPET:
        k = (yy - top) / (PARAPET - top)
        hw = 16 + 10 * k
        m.move_to(x - hw, yy); m.line_to(x + hw, yy)
        yy += 46
    m.set_source_rgb(*INK); m.set_line_width(6); m.stroke()
    cel(m, lambda c: c.rectangle(x - 40, top - 4, 80, 12), hexc("4a3a2a"), lw=5)
    # tiny roof + bell
    def roof(c):
        c.move_to(x - 70, top - 120); c.curve_to(x - 30, top - 135, x - 10, top - 175, x, top - 180)
        c.curve_to(x + 10, top - 175, x + 30, top - 135, x + 70, top - 120); c.close_path()
    m.move_to(x - 30, top - 4); m.line_to(x - 30, top - 122); m.move_to(x + 30, top - 4); m.line_to(x + 30, top - 122)
    m.set_source_rgb(*INK); m.set_line_width(5); m.stroke()
    cel(m, roof, hexc("2a2a2e"), lw=6)
    sw = math.sin(t * 3) * 0.15
    m.save(); m.translate(x, top - 118); m.rotate(sw)
    cel(m, lambda c: (c.move_to(-14, 40), c.curve_to(-14, 10, -8, 4, 0, 4), c.curve_to(8, 4, 14, 10, 14, 40),
                      c.close_path()), hexc("b08a3a"), lw=4)
    m.restore()
    # red streamer
    from gfx import ribbon_pts
    pts, _ = ribbon_pts((x + 70, top - 120), math.pi * 0.95, 160, t, 18, amp=0.15, speed=8)
    cel(m, lambda c: smooth_path(c, pts), RED, lw=4)


def ac_unit(L, x, y, t, w=170, h=120, light=(-1, -0.7)):
    """Stone lantern (keeps the old API)."""
    m = L.m
    cx = x + w / 2
    s = h / 120
    cel(m, lambda c: c.rectangle(cx - 22 * s, y - 70 * s, 44 * s, 70 * s), STONE, lw=5, light=light)
    cel(m, lambda c: c.rectangle(cx - 40 * s, y - 112 * s, 80 * s, 46 * s), STONE, lw=5, light=light)
    m.rectangle(cx - 16 * s, y - 104 * s, 32 * s, 30 * s); m.set_source_rgb(*hexc("ffcf7a")); m.fill()
    L.g.arc(cx, y - 89 * s, 30 * s, 0, 6.29); L.g.set_source_rgba(*hexc("ff8a2a"), 0.6); L.g.fill()

    def cap(c):
        c.move_to(cx - 70 * s, y - 108 * s); c.curve_to(cx - 30 * s, y - 118 * s, cx - 12 * s, y - 150 * s, cx,
                                                         y - 156 * s)
        c.curve_to(cx + 12 * s, y - 150 * s, cx + 30 * s, y - 118 * s, cx + 70 * s, y - 108 * s); c.close_path()
    cel(m, cap, STONE, lw=5, light=light)
    flat(m, lambda c: ellipse(c, cx, y - 160 * s, 9 * s, 9 * s), STONE, lw=4)


def pine(L, x, y, s, t, seed=3):
    m = L.m
    rnd = random.Random(seed)
    trunk = [(x, y), (x - 30 * s, y - 120 * s), (x + 20 * s, y - 240 * s), (x - 40 * s, y - 360 * s),
             (x + 10 * s, y - 470 * s)]
    brush_line(m, trunk, 40 * s, hexc("2a2220"), 1.0, seed=seed, taper=False)
    for i in range(7):
        bx, by = trunk[1 + i % 4]
        bx += rnd.uniform(-160, 160) * s; by += rnd.uniform(-60, 20) * s
        sway = math.sin(t * 1.3 + i) * 6
        for j in range(3):
            ellipse(m, bx + sway + (j - 1) * 50 * s, by - j % 2 * 14 * s, 80 * s, 26 * s)
            m.set_source_rgba(*mix(hexc("2f4a2a"), INK, 0.3 * j), 0.92); m.fill()
        brush_line(m, [(bx - 90 * s, by + 10 * s), (bx + 90 * s, by + 10 * s)], 12 * s, INK, 0.7, seed=i)


PUDDLES = [(160, 1640, 150, 26), (620, 1700, 210, 34), (900, 1600, 120, 20), (360, 1820, 240, 40),
           (-200, 1720, 180, 30), (1250, 1760, 200, 34), (820, 1880, 170, 30)]


def draw_roof(L, t, cam, wet=0.0, tower_split=0.0, crack=None, show_tower=True, show_antenna=True):
    L.save(); apply_cam(L, cam, 1.0)
    m = L.m
    # tiled parapet (row of kawara tile ends)
    flat(m, lambda c: c.rectangle(-2500, PARAPET - 60, 6000, 60), hexc("3a3a40"))
    for k in range(-60, 90):
        xx = k * 44
        flat(m, lambda c, xx=xx: c.arc(xx, PARAPET - 58, 18, math.pi, 2 * math.pi), hexc("55555c"), lw=3)
    brush_line(m, [(-2500, PARAPET - 60), (3500, PARAPET - 60)], 10, INK, 1.0, taper=False, seed=2)
    erase_glow(L, lambda c: c.rectangle(-2500, PARAPET - 80, 6000, 1800))
    # wooden deck
    gr = cairo.LinearGradient(0, PARAPET, 0, 2300)
    gr.add_color_stop_rgb(0, *hexc("c4b293")); gr.add_color_stop_rgb(1, *hexc("8a7458"))
    m.rectangle(-2500, PARAPET, 6000, 1600); m.set_source(gr); m.fill()
    vp = (540, 1000)
    for k in range(-40, 41):
        bx = 540 + k * 110
        tx = vp[0] + (bx - vp[0]) * 0.18
        m.move_to(tx, PARAPET); m.line_to(vp[0] + (bx - vp[0]) * 2.6, 2400)
    m.set_source_rgba(*INK, 0.45); m.set_line_width(3); m.stroke()
    yy, gap = PARAPET + 40, 50
    rnd = random.Random(4)
    while yy < 2400:
        for k in range(-20, 30):  # staggered plank joints
            jx = k * 260 + (130 if int(yy) % 2 else 0) + rnd.uniform(-20, 20)
            m.move_to(jx, yy); m.line_to(jx + 6, yy + gap * 0.9)
        yy += gap; gap *= 1.18
    m.set_source_rgba(*INK, 0.25); m.set_line_width(2); m.stroke()
    m.move_to(-2500, PARAPET); m.line_to(3500, PARAPET); m.set_source_rgb(*INK); m.set_line_width(6); m.stroke()
    # props behind fighters
    pine(L, -560, PARAPET + 20, 1.1, t, 3)
    pine(L, 1330, PARAPET + 20, 0.9, t, 7)
    if show_tower:
        water_tower(L, 70, t, tower_split)
    ac_unit(L, 450, PARAPET + 30, t, w=160, h=140)
    ac_unit(L, 700, PARAPET + 20, t, w=120, h=100)
    ac_unit(L, 1530, PARAPET + 30, t, w=180, h=150)
    if show_antenna:
        antenna(L, 985, t)
    if wet > 0:
        m.rectangle(-2500, PARAPET, 6000, 1600); m.set_source_rgba(*INK, 0.18 * wet); m.fill()
        for i, (px, py, rx, ry) in enumerate(PUDDLES):
            m.save(); m.new_path(); ellipse(m, px, py, rx, ry); m.clip()
            m.set_source_rgba(*mix(INK, (0.3, 0.3, 0.38), 0.4), 0.85 * wet); m.paint()
            # reflected red sun + lanterns
            m.arc(px + rx * 0.25, py, ry * 0.7, 0, 6.29); m.set_source_rgba(*RED, 0.8 * wet); m.fill()
            L.g.arc(px + rx * 0.25, py, ry * 0.8, 0, 6.29); L.g.set_source_rgba(*hexc("ff3a12"), 0.4 * wet); L.g.fill()
            for j in range(3):
                xx = px - rx * 0.6 + j * rx * 0.3 + math.sin(t * 2 + j + i) * 4
                m.rectangle(xx - 3, py - ry * 0.7, 6, ry * 1.4); m.set_source_rgba(*hexc("ffb45a"), 0.6 * wet); m.fill()
            for j in range(3):
                ph = (t * 1.6 + j * 0.37 + i * 0.21) % 1.0
                ellipse(m, px + (j - 1) * rx * 0.4, py + (j % 2) * ry * 0.2, rx * 0.25 * ph + 4, ry * 0.25 * ph + 1.5)
                m.set_source_rgba(*PAPER, 0.7 * (1 - ph) * wet); m.set_line_width(2); m.stroke()
            m.restore()
            ellipse(m, px, py, rx, ry); m.set_source_rgba(*INK, 0.7 * wet); m.set_line_width(4); m.stroke()
    if crack is not None:
        draw_crack(L, *crack)
    L.restore()


def draw_crack(L, x, y, p, seed=4):
    if p <= 0:
        return
    m = L.m
    rnd = random.Random(seed)
    for k in range(8):
        a = math.pi + (k / 7) * math.pi + rnd.uniform(-0.2, 0.2)
        pts = [(x, y)]
        xx, yy = x, y
        ln = rnd.uniform(160, 340) * ease_out(p, 2)
        for i in range(6):
            aa = a + rnd.uniform(-0.5, 0.5)
            xx += math.cos(aa) * ln / 6; yy += math.sin(aa) * ln / 6 * 0.35
            pts.append((xx, yy))
        brush_line(m, pts, 12 * (1 - k * 0.05), INK, 1.0, seed=k)
        poly(L.g, pts, close=False); L.g.set_source_rgba(*hexc("8cff2a"), 0.5 * (1 - p * 0.5)); L.g.set_line_width(10)
        L.g.stroke()
    flat(m, lambda c: ellipse(c, x, y, 80 * ease_out(p), 18 * ease_out(p)), INK, alpha=0.9)
    for k in range(12):
        a = -math.pi * rnd.uniform(0.1, 0.9)
        v = rnd.uniform(400, 900)
        tt = p * 0.8
        px, py = x + math.cos(a) * v * tt, y + math.sin(a) * v * tt + 1400 * tt * tt
        if py < y + 20:
            sz = rnd.uniform(8, 22)
            flat(m, lambda c, px=px, py=py, sz=sz: poly(c, [(px - sz, py), (px, py - sz * 0.8), (px + sz * 0.9, py + sz * 0.3)]),
                 hexc("6a5a44"), lw=3)


def dust(L, x, y, p, n=9, spread=260, col=None, seed=1):
    if p <= 0 or p >= 1:
        return
    col = col or hexc("cfc2aa")
    m = L.m
    rnd = random.Random(seed)
    for k in range(n):
        side = 1 if k % 2 else -1
        d = spread * ease_out(p, 2.5) * rnd.uniform(0.5, 1.1)
        cx = x + side * d
        cy = y - rnd.uniform(10, 60) * ease_out(p) - 10
        r = (30 + rnd.uniform(0, 40)) * (0.5 + p)
        cel(m, lambda c, cx=cx, cy=cy, r=r: ellipse(c, cx, cy, r, r * 0.75), col, lw=4, alpha=1 - p, shade=0.2)


# ------------------------------------------------------------------ weather
def _petal(c, sz):
    c.move_to(0, -sz); c.curve_to(sz * 0.9, -sz * 0.6, sz * 0.7, sz * 0.7, 0, sz)
    c.curve_to(-sz * 0.7, sz * 0.7, -sz * 0.9, -sz * 0.6, -sz * 0.25, -sz * 0.9)
    c.line_to(0, -sz * 0.6); c.close_path()


def petals(L, t, density=1.0, seed=7, wind=1.0):
    m = L.m
    rnd = random.Random(seed)
    n = int(30 * density)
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
        _petal(m, sz)
        m.set_source_rgba(*hexc("f39aa6"), 0.95); m.fill_preserve()
        m.set_source_rgba(*hexc("9a1a2a"), 0.9); m.set_line_width(2); m.stroke()
        m.restore()


def single_petal(L, x, y, rot, sz=22, glow=True):
    m = L.m
    for c in ((m, L.g) if glow else (m,)):
        c.save(); c.translate(x, y); c.rotate(rot)
        _petal(c, sz)
        if c is m:
            c.set_source_rgb(*hexc("f5a6b0")); c.fill_preserve()
            c.set_source_rgb(*hexc("8a1424")); c.set_line_width(3); c.stroke()
        else:
            c.set_source_rgba(*hexc("ff6a8a"), 0.4); c.fill()
        c.restore()


def rain(L, t, k=1.0, seed=9, angle=1.86):
    if k <= 0:
        return
    m = L.m
    rnd = random.Random(seed)
    dx, dy = math.cos(angle), math.sin(angle)
    n = int(240 * k)
    for i in range(n):
        x0, y0 = rnd.uniform(-300, W + 600), rnd.uniform(0, H + 400)
        sp = rnd.uniform(2600, 3600)
        ln = rnd.uniform(60, 140)
        d = (t * sp + y0) % (H + 400)
        x = x0 + dx / dy * d - 300
        y = d - 200
        m.move_to(x, y); m.line_to(x + dx * ln, y + dy * ln)
        light = rnd.random() < 0.35
        m.set_source_rgba(*(PAPER if light else INK), rnd.uniform(0.25, 0.55))
        m.set_line_width(rnd.uniform(1.5, 3.4)); m.stroke()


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
        m.set_source_rgba(*PAPER, 0.8 * (1 - life)); m.set_line_width(2.4); m.stroke()
        if life < 0.5:
            for sgn in (-1, 1):
                m.move_to(x + sgn * 4 * s, y); m.line_to(x + sgn * 12 * s, y - 16 * s * (0.5 + life))
            m.set_source_rgba(*PAPER, 0.8 * (1 - life * 2)); m.set_line_width(2); m.stroke()
