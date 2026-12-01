"""Shot list: FOX vs FROG. Each shot draws one frame given local time t and global time T."""
import math
import random
import cairo
from gfx import *
from characters import *
from world import *

FPS = 30
DUR = 60.0
RAIN_START = 27.55
TANK_T = 1e9
CRACK_T = 1e9
CRACK_POS = (560, 1572, 1.0)

ORANGE, GREEN = FOX["blade"], FROG["blade"]


def rain_k(T):
    return smooth((T - RAIN_START) / 1.4)


def wet_k(T):
    return smooth((T - RAIN_START - 0.4) / 2.5)


def shake(t, t0, amp, dur=0.5, seed=0):
    if t < t0 or t > t0 + dur:
        return 0.0, 0.0
    k = (1 - (t - t0) / dur) ** 2
    a = amp * k
    return (a * math.sin(t * 97.0 + seed) * math.cos(t * 23.0), a * math.cos(t * 83.0 + seed * 2) * math.sin(t * 31.0 + 1))


def add_shake(cam, *sh):
    sx = sum(s[0] for s in sh); sy = sum(s[1] for s in sh)
    cam = dict(cam); cam["sx"] = cam.get("sx", 0) + sx; cam["sy"] = cam.get("sy", 0) + sy
    return cam


def lerp2(a, b, k):
    return (lerp(a[0], b[0], k), lerp(a[1], b[1], k))


def world_scene(L, T, cam, actors=None, front=None, wet=None, rk=None, petal_d=None, tower_split=0.0, crack=None,
                splash=True, lightning=0.0, moon=True, show_tower=True, show_antenna=True):
    wet = wet_k(T) if wet is None else wet
    rk = rain_k(T) if rk is None else rk
    import world as _w
    _w._STORM[0] = rk
    if T > TANK_T:
        tower_split = 1.0
    if crack is None and T > CRACK_T:
        crack = CRACK_POS
    draw_sky(L, T, cam, moon=moon, lightning=lightning)
    draw_city(L, T, cam)
    draw_roof(L, T, cam, wet=wet, tower_split=tower_split, crack=crack, show_tower=show_tower,
              show_antenna=show_antenna)
    L.save(); apply_cam(L, cam)
    if actors:
        actors(L)
    if splash and rk > 0:
        splashes(L, T, rk)
    if front:
        front(L)
    L.restore()
    pd = (1.0 - 0.6 * rk) if petal_d is None else petal_d
    petals(L, T, pd)
    rain(L, T, rk)


def caption(L, txt, x, y, size, p=1.0, fill=(1, 1, 1), extra=None, typed=False, tracking=0.02):
    if p <= 0:
        return
    m = L.m
    if typed:
        n = int(len(txt) * clamp(p))
        txt2 = txt[:n]
        if n < len(txt):
            txt2 += "|"
        # measure full text for stable centering: draw left-aligned from full-width start
        m.save(); m.select_font_face(FONT, cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL); m.set_font_size(size)
        widths = [m.text_extents(ch).x_advance for ch in txt]
        total = sum(widths) + tracking * size * (len(txt) - 1)
        m.restore()
        text_outlined(m, txt2, x - total / 2, y, size, fill=fill, align="left", extra=extra, tracking=tracking)
    else:
        text_outlined(m, txt, x, y, size, fill=fill, extra=extra, alpha=clamp(p), tracking=tracking)


def grad_fill(c1, c2):
    def f(c, x, y, w, h):
        g = cairo.LinearGradient(0, y, 0, y + h * 1.2)
        g.add_color_stop_rgb(0, *c1); g.add_color_stop_rgb(1, *c2)
        c.set_source(g)
    return f


def run_pose(base, phase, stride=1.0):
    p = dict(base)
    s = math.sin(phase); c = math.cos(phase)
    p["fF"] = (base["fF"][0] * 0.4 + 90 * s * stride, min(0, -55 * max(0, c)) * stride)
    p["fB"] = (base["fB"][0] * 0.4 - 90 * s * stride, min(0, -55 * max(0, -c)) * stride)
    p["hip"] = (base["hip"][0], base["hip"][1] - abs(s) * 14)
    return p


def bokeh_bg(L, t, col1, col2, seed=2):
    """Ink-wash close-up background: paper, drifting grey washes, a blurred red sun."""
    m = L.m
    m.rectangle(0, 0, W, H); m.set_source_rgb(*PAPER); m.fill()
    rnd = random.Random(seed)
    for i in range(9):
        x, y = rnd.uniform(-100, W + 100), rnd.uniform(0, H)
        r = rnd.uniform(160, 420)
        x += math.sin(t * 0.5 + i) * 30
        g = cairo.RadialGradient(x, y, 10, x, y, r)
        g.add_color_stop_rgba(0, *INK, 0.35); g.add_color_stop_rgba(1, *INK, 0.0)
        m.rectangle(0, 0, W, H); m.set_source(g); m.fill()
    g = cairo.RadialGradient(800, 400, 30, 800, 400, 380)
    g.add_color_stop_rgba(0, *RED, 0.9); g.add_color_stop_rgba(0.6, *RED, 0.5); g.add_color_stop_rgba(1, *RED, 0.0)
    m.rectangle(0, 0, W, H); m.set_source(g); m.fill()
    speed_lines_radial(m, W / 2, H / 2, t, INK, n=40, inner=700, seed=seed, alpha=0.25, lw_max=8)


# ------------------------------------------------------------------ the climactic midair clash (used twice)
CLASH_FOX = {**FOX_POSES["air"], "grip": (95, -10), "sword": -0.55, "lean": 0.35, "fF": (40, -40),
             "fB": (-90, -10), "eyes": "narrow", "mouth": "open", "head": -0.15}
CLASH_FROG = {**FROG_POSES["tuck"], "grip": (95, -20), "sword": -0.55, "lean": 0.35, "fF": (30, -50),
              "fB": (-80, -20), "eyes": "narrow", "mouth": "open", "head": -0.1}


def midair_clash(L, T, k, freeze=False, approach=1.0, apart=0.0):
    """k: time since impact (s). approach: 0..1 fly-in; apart: 0..1 fly past each other."""
    tt = 0.9 if freeze else T
    cam = dict(cx=540, cy=900, zoom=1.0, rot=-0.08)
    if not freeze:
        cam = add_shake(cam, shake(k, 0, 28, 0.7))
    # sky with a huge moon right behind the contact point
    L.save(); L.camera(cam["cx"], cam["cy"], 1, cam["rot"], cam.get("sx", 0), cam.get("sy", 0))
    m = L.m
    gr = cairo.LinearGradient(0, -300, 0, 2000)
    gr.add_color_stop_rgb(0, *mix(SKY_TOP, INK, 0.2)); gr.add_color_stop_rgb(0.5, *SKY_MID); gr.add_color_stop_rgb(1, *SKY_LOW)
    m.rectangle(-1000, -1000, 3000, 4000); m.set_source(gr); m.fill()
    draw_moon(L, 540, 760, 330)
    # radial speed lines behind (only around impact)
    if k > 0:
        speed_lines_radial(m, 540, 760, tt, INK, n=70, inner=430, seed=4, alpha=0.6 * clamp(1.4 - k * 0.3), lw_max=14)
    # city far below, tilted
    lay = layers()
    L.save(); L.translate(0, 700)
    lay["far"].paint(L)
    L.restore()
    L.restore()

    L.save(); L.camera(cam["cx"], cam["cy"], 1, cam["rot"], cam.get("sx", 0), cam.get("sy", 0))
    off = (1 - ease_out(approach, 2)) * 700 - ease_in(apart, 2) * 0  # fly-in offset
    pass_ = ease_io(apart)
    fx = 330 - off + pass_ * 420
    gx = 760 + off - pass_ * 420
    fy = 1180 + off * 0.5
    gy = 1185 + off * 0.5
    fp = dict(CLASH_FOX); gp = dict(CLASH_FROG)
    if apart > 0:
        fp = interp_pose(CLASH_FOX, FOX_POSES["slash"] | {"fF": (60, -40), "fB": (-90, -20)}, ease_out(apart))
        gp = interp_pose(CLASH_FROG, FROG_POSES["slash"] | {"fF": (60, -40), "fB": (-90, -20)}, ease_out(apart))

    def actors(LL):
        draw_frog(LL, gx, gy, gp, tt, s=1.45, facing=-1)
        draw_fox(LL, fx, fy, fp, tt, s=1.3, facing=1)

    if 0 <= k < 4 / FPS and not freeze:
        # impact frames: black bg, white silhouettes, starburst
        m.save(); m.identity_matrix(); m.scale(SS, SS)
        inv = int(k * FPS) % 2 == 1
        m.rectangle(0, 0, W, H); m.set_source_rgb(*(INK if inv else RED)); m.fill()
        m.restore()
        starburst(m, 540, 760, 60, 900, n=22, rot=k * 3, col=RED if inv else PAPER, seed=int(k * 99))
        silhouette(L, actors, PAPER if inv else INK)
        L.restore()
        return
    actors(L)
    cx, cy = 540, 760
    if k > 0 and apart <= 0:
        ink_splatter(L, cx, cy, k / 0.25, seed=5, scale=1.3)
        starburst(L.m, cx, cy, 20, 160 + 40 * math.sin(tt * 40), n=12, rot=tt * 2, col=PAPER, seed=3)
        starburst(L.g, cx, cy, 30, 160, n=12, rot=tt * 2, col=(1, .7, .9), seed=3)
        for i, (col, sd) in enumerate(((ORANGE, 1), (GREEN, 2), ((1, 1, .8), 3))):
            Sparks(cx, cy, 0.0, n=26, col=col, speed=900, seed=sd, life=2.2, grav=300).draw(L, k * (0.25 if freeze else 0.5))
        shockwave(L, cx, cy, k / 0.9, INK, rmax=900, squash=0.5, rot=-0.3)
    L.restore()
    if not freeze:
        flash(L, 1 - (k - 4 / FPS) / 0.18 if k >= 4 / FPS else 0)


# ------------------------------------------------------------------ ACT 1
def s01_hook(L, t, T):
    midair_clash(L, T, 0.9, freeze=True)
    # freeze-frame treatment: slight zoom handled by tint bars + caption
    m = L.m
    m.rectangle(0, 0, W, H); m.set_source_rgba(*hexc("5a3a1a"), 0.15); m.fill()
    flash(L, 0.85 * (1 - t / 0.25) if t < 0.25 else 0)
    # "PAUSE" style frame lines
    m.set_source_rgba(*INK, 0.9); m.set_line_width(8)
    for (x, y, dx, dy) in ((60, 220, 1, 1), (W - 60, 220, -1, 1), (60, H - 520, 1, -1), (W - 60, H - 520, -1, -1)):
        m.move_to(x, y + dy * 70); m.line_to(x, y); m.line_to(x + dx * 70, y); m.stroke()
    caption(L, "10 MINUTES EARLIER...", W / 2, 1440, 74, p=(t - 0.35) / 0.8, typed=True,
            extra=RED)


def s02_tilt(L, t, T):
    k = ease_io((t - 0.0) / 1.7)
    cy = lerp(-650, 960, k)
    land_t = 1.95
    sh = shake(t, land_t, 34, 0.45)
    cam = add_shake(dict(cx=540, cy=cy), sh)
    # frog falling in
    if t < land_t:
        fall = (t - 1.0) / (land_t - 1.0)
        gy = lerp(-700, GROUND, clamp(fall) ** 2) if fall > 0 else -2000
        gp = dict(FROG_POSES["tuck"])
        sy = 1.0
    else:
        dt = t - land_t
        gy = GROUND
        gp = keyed([(0, FROG_POSES["land"]), (0.25, FROG_POSES["land"]), (0.9, FROG_POSES["idle"])], dt)
        sy = 1 - 0.18 * math.exp(-dt * 14) * math.cos(dt * 30)
    fp = dict(FOX_POSES["idle"]); fp["eyes"] = "narrow"

    def actors(LL):
        draw_fox(LL, 290, GROUND, fp, T, facing=1)
        draw_frog(LL, 800, gy, gp, T, facing=-1, scale_y=sy)
        if t > land_t:
            dust(LL, 800, GROUND, (t - land_t) / 0.9, n=12, spread=320)
    world_scene(L, T, cam, actors)
    if land_t <= t < land_t + 0.07:
        flash(L, 0.35)


def s03_split(L, t, T):
    m = L.m
    slide = ease_out(t / 0.35, 3)
    # diagonal: top-left Kaen, bottom-right Gekko
    def topleft(c):
        c.move_to(-50, -50); c.line_to(W + 50, -50); c.line_to(W + 50, 700); c.line_to(-50, 1180); c.close_path()

    def botright(c):
        c.move_to(-50, 1220); c.line_to(W + 50, 740); c.line_to(W + 50, H + 50); c.line_to(-50, H + 50); c.close_path()
    # Kaen panel
    for pathfn, col, who in ((topleft, ORANGE, "fox"), (botright, GREEN, "frog")):
        L.save()
        m.new_path(); pathfn(m); m.clip()
        L.g.new_path(); pathfn(L.g); L.g.clip()
        dx = (1 - slide) * (-W if who == "fox" else W)
        L.translate(dx, 0)
        speedline_bg(L, T, col, center=(300, 450) if who == "fox" else (780, 1450), seed=11 if who == "fox" else 12)
        if who == "fox":
            p = dict(FOX_POSES["idle"]); p["eyes"] = "narrow"; p["mouth"] = "smirk"; p["head"] = -0.1
            s = 3.0
            hx, hy = head_center("fox", p, 0, 0, s, 1)
            draw_fox(L, 430 - hx, 520 - hy, p, T, s=s, facing=1)
            ex, ey = 430 + 40 * s, 520 - 30 * s
        else:
            p = dict(FROG_POSES["idle"]); p["eyes"] = "narrow"; p["mouth"] = "grin"; p["head"] = -0.05
            s = 2.7
            hx, hy = head_center("frog", p, 0, 0, s * 1.0, -1)
            draw_frog(L, 640 - hx, 1520 - hy, p, T, s=s, facing=-1)
            ex, ey = 640 - 42 * s, 1520 - 58 * s
        L.restore()
        if who == "fox":
            lens_flare(L, ex, ey, (t - 0.55) / 0.6, hexc("ffd28a"), 90)
        else:
            lens_flare(L, ex, ey, (t - 1.15) / 0.6, hexc("e6ff9a"), 90)
    # white divider
    m.move_to(-50, 1200); m.line_to(W + 50, 720)
    m.set_source_rgb(*OUTLINE); m.set_line_width(40); m.stroke()
    m.move_to(-50, 1200); m.line_to(W + 50, 720)
    m.set_source_rgb(*PAPER); m.set_line_width(22); m.stroke()
    # names
    pk = ease_out((t - 0.35) / 0.25)
    if pk > 0:
        sc = 1 + (1 - pk) * 0.8
        m.save(); m.translate(300, 960); m.rotate(-0.42); m.scale(sc, sc)
        text_outlined(m, "KAEN", 0, 0, 150, fill=grad_fill(hexc("fff1c2"), hexc("ff8a1f")), extra=hexc("ff3b00"),
                      alpha=pk)
        text_outlined(m, "THE CRIMSON FOX", 0, 92, 40, fill=(1, 1, 1), alpha=pk, tracking=0.08)
        m.restore()
    pg = ease_out((t - 0.95) / 0.25)
    if pg > 0:
        sc = 1 + (1 - pg) * 0.8
        m.save(); m.translate(770, 1000); m.rotate(-0.42); m.scale(sc, sc)
        text_outlined(m, "GEKKO", 0, 0, 150, fill=grad_fill(hexc("f4ffc2"), hexc("5cc13a")), extra=hexc("1f9b2a"),
                      alpha=pg)
        text_outlined(m, "THE IRON FROG", 0, -100, 40, fill=(1, 1, 1), alpha=pg, tracking=0.08)
        m.restore()


def s04_title(L, t, T):
    m = L.m
    hit1, hit2 = 0.12, 0.42
    sh = shake(t, hit1, 40, 0.4)
    sh2 = shake(t, hit2, 50, 0.6, seed=3)
    sx, sy = sh[0] + sh2[0], sh[1] + sh2[1]
    L.save(); L.translate(sx, sy)
    # split diagonal background
    m.save(); m.move_to(-100, -100); m.line_to(W + 200, -100); m.line_to(-100, H + 200); m.close_path(); m.clip()
    speedline_bg(L, T, ORANGE, center=(540, 900), seed=21)
    m.restore()
    m.save(); m.move_to(W + 200, -100); m.line_to(W + 200, H + 200); m.line_to(-100, H + 200); m.close_path(); m.clip()
    speedline_bg(L, T + 0.3, GREEN, center=(540, 900), seed=22)
    m.restore()
    brush_line(m, [(W + 200, -100), (-100, H + 200)], 40, INK, 1.0, seed=8, taper=False)
    # silhouettes of the two
    fp = dict(FOX_POSES["slash"]); gp = dict(FROG_POSES["slash"])
    L.save(); L.translate(0, 0)
    silhouette(L, lambda LL: draw_fox(LL, 120, 1900, fp, T, s=1.5), hexc("3a0c06"))
    silhouette(L, lambda LL: draw_frog(LL, 980, 1900, gp, T, s=1.7, facing=-1), hexc("08300c"))
    L.restore()
    # FOX
    p1 = clamp(t / hit1)
    if p1 > 0:
        sc = lerp(3.2, 1.0, ease_in(p1, 2))
        m.save(); m.translate(lerp(-300, 330, ease_out(p1)), 720); m.rotate(-0.12); m.scale(sc, sc)
        text_outlined(m, "FOX", 0, 0, 230, fill=grad_fill(hexc("fff3c8"), hexc("ff7a00")), extra=hexc("e3202c"),
                      lw=30)
        m.restore()
    pv = clamp((t - 0.3) / 0.1)
    if pv > 0:
        sc = 1 + 0.6 * (1 - ease_out(pv))
        m.save(); m.translate(540, 920); m.rotate(-0.12); m.scale(sc, sc)
        text_outlined(m, "vs", 0, 0, 170, fill=PAPER, extra=RED, lw=26)
        m.restore()
        L.g.arc(540, 920, 160, 0, 6.29); L.g.set_source_rgba(*RED, 0.5 * pv); L.g.fill()
    p2 = clamp((t - 0.3) / (hit2 - 0.3))
    if p2 > 0:
        sc = lerp(3.2, 1.0, ease_in(p2, 2))
        m.save(); m.translate(lerp(1400, 720, ease_out(p2)), 1120); m.rotate(-0.12); m.scale(sc, sc)
        text_outlined(m, "FROG", 0, 0, 230, fill=grad_fill(hexc("f2ffc8"), hexc("3fae2a")), extra=hexc("8b3cff"),
                      lw=30)
        m.restore()
    ps = ease_out((t - 0.9) / 0.3)
    if ps > 0:
        text_outlined(m, "ROOFTOP DUEL AT SUNSET", 540, 1330, 46, fill=(1, 1, 1), alpha=ps, tracking=0.1)
    L.restore()
    for h in (hit1, hit2):
        if h <= t < h + 0.2:
            flash(L, 1 - (t - h) / 0.2)


def petal_path(T):
    """The 'single petal' that drifts between them in 10.0-14.4."""
    k = clamp((T - 10.0) / 4.4)
    x = 760 - 230 * k + math.sin(k * 9) * 60
    y = 1000 + 560 * k
    return x, y, k * 8


def s05a_wide(L, t, T):
    z = lerp(1.0, 1.08, t / 1.4)
    cam = dict(cx=540, cy=1150, zoom=z)
    fp = dict(FOX_POSES["low"]); gp = dict(FROG_POSES["idle"]); gp["eyes"] = "narrow"

    def actors(LL):
        draw_fox(LL, 260, GROUND, fp, T, facing=1)
        draw_frog(LL, 820, GROUND, gp, T, facing=-1)
        px, py, r = petal_path(T)
        single_petal(LL, px, py, r, 20)
    world_scene(L, T, cam, actors, petal_d=0.0)


def s05b_hand(L, t, T):
    bokeh_bg(L, T, hexc("2a0d45"), hexc("120626"))
    m = L.m
    squeeze = smooth((t - 0.35) / 0.3)
    L.save(); L.translate(540, 980); L.rotate(-0.5); L.scale(4.2)
    draw_katana(L, (0, 0), 0.0, 270, ORANGE, curve=10)
    # paw gripping: fingers wrap
    for i, dx in enumerate((-22, -4, 14)):
        r = 15 - squeeze * 1.5
        cel(m, lambda c, dx=dx, r=r: ellipse(c, dx, -2 + squeeze * 2, r * 0.75, r), FOX["fur"], lw=3)
    cel(m, lambda c: ellipse(c, -38, 6, 18, 14), FOX["fur"], lw=3)
    cel(m, lambda c: capsule(c, (-120, 40), (-40, 8), 22, 20), FOX["gi"], lw=3)
    L.restore()
    # tension marks
    if squeeze > 0.5:
        for i in range(3):
            a = -1.2 + i * 0.35
            m.move_to(540 + math.cos(a) * 230, 980 + math.sin(a) * 230)
            m.line_to(540 + math.cos(a) * 300, 980 + math.sin(a) * 300)
        m.set_source_rgb(1, 1, 1); m.set_line_width(8); m.stroke()
    m.rectangle(0, 0, W, H); m.set_source_rgba(0, 0, 0, 0.0); m.fill()


def s05c_throat(L, t, T):
    bokeh_bg(L, T, hexc("0f2a2a"), hexc("071414"), seed=5)
    p = dict(FROG_POSES["idle"]); p["eyes"] = "narrow"; p["mouth"] = "flat"
    p["throat"] = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2.2)
    s = 4.4
    hx, hy = head_center("frog", p, 0, 0, s, -1)
    draw_frog(L, 560 - hx, 820 - hy, p, T, s=s, facing=-1)
    # sweat bead
    sweat_drop(L.m, 330, 640 + t * 120, 1.3)


def s05d_petal(L, t, T):
    # low close angle at roof level: petal touches down, they vanish in a gust
    cam = dict(cx=520, cy=1520, zoom=2.4)
    land = 0.85
    gust = t > land + 0.1

    def actors(LL):
        if not gust:
            fx = 260
        px, py, r = petal_path(min(T, 14.42))
        if t > land:
            py = GROUND
            r = 8 * 0.98
            if gust:
                g = (t - land - 0.1)
                px += g * 1800; py -= g * 500 + 80 * math.sin(g * 20); r += g * 20
        single_petal(LL, px, py, r, 34)
        if t > land:
            # ripple on the roof
            q = (t - land) / 0.5
            if q < 1:
                ellipse(LL.m, 530, GROUND, 120 * q, 18 * q)
                LL.m.set_source_rgba(1, 1, 1, 1 - q); LL.m.set_line_width(4); LL.m.stroke()
        if gust:
            dust(LL, 300, GROUND, (t - land - 0.1) / 0.5, n=8, spread=200, seed=3)
            dust(LL, 760, GROUND, (t - land - 0.1) / 0.5, n=8, spread=200, seed=4)
    world_scene(L, T, cam, actors, petal_d=0.0)
    if gust:
        speed_lines_dir(L.m, 0.0, T, INK, n=40, alpha=0.7)


# ------------------------------------------------------------------ ACT 2
def s06a_dash(L, t, T):
    # abstract magenta streak background with both converging
    m = L.m
    speedline_bg(L, T, RED, angle=0.0, seed=31)
    k = ease_in(t / 1.0, 1.6)
    fx = lerp(-150, 430, k); gx = lerp(1230, 650, k)
    fp = run_pose(FOX_POSES["dash"], T * 26)
    gp = run_pose(FROG_POSES["dash"], T * 24 + 1)
    L.save()
    draw_frog(L, gx, 1250, gp, T, s=1.35, facing=-1)
    draw_fox(L, fx, 1260, fp, T, s=1.25, facing=1)
    L.restore()
    speed_lines_dir(m, 0.0, T, INK, n=30, alpha=0.6, seed=8)


CLASH1_FOX = {**FOX_POSES["slash"], "grip": (110, -10), "sword": -0.45}
CLASH1_FROG = {**FROG_POSES["slash"], "grip": (105, -10), "sword": -0.45}


def s06b_impact(L, t, T):
    cx, cy = 540, 1060
    fp, gp = CLASH1_FOX, CLASH1_FROG

    def actors(LL):
        draw_frog(LL, 760, GROUND, gp, T, facing=-1)
        draw_fox(LL, 300, GROUND, fp, T, facing=1)

    if t < 4 / FPS:
        m = L.m
        inv = int(t * FPS) % 2 == 1
        m.rectangle(0, 0, W, H); m.set_source_rgb(*(INK if inv else RED)); m.fill()
        starburst(m, cx, cy, 50, 1000, n=24, rot=t * 5, col=RED if inv else PAPER, seed=int(t * 99) + 1)
        L.save(); L.camera(540, 1180, 1.25)
        silhouette(L, actors, PAPER if inv else INK)
        L.restore()
        return
    k = t - 4 / FPS
    cam = add_shake(dict(cx=540, cy=1180, zoom=1.25), shake(k, 0, 45, 0.8))
    contact = (548, 1078)

    def front(LL):
        ink_splatter(LL, contact[0], contact[1], k / 0.25, seed=9, scale=1.1)
        shockwave(LL, contact[0], contact[1], k / 0.7, INK, rmax=900, squash=0.42)
        shockwave(LL, contact[0], GROUND, (k - 0.05) / 0.8, RED, rmax=700, squash=0.18)
        Sparks(contact[0], contact[1], 0, n=40, col=ORANGE, speed=1500, seed=1, direction=math.pi, spread=2.4).draw(LL, k)
        Sparks(contact[0], contact[1], 0, n=40, col=GREEN, speed=1500, seed=2, direction=0, spread=2.4).draw(LL, k)
        dust(LL, 300, GROUND, k / 0.9, n=6, spread=150, seed=2)
        dust(LL, 760, GROUND, k / 0.9, n=6, spread=150, seed=5)
    world_scene(L, T, cam, actors, front=front)
    flash(L, 1 - k / 0.22)


def s07_lock(L, t, T):
    z = lerp(1.7, 2.35, ease_io(t / 3.0))
    trem = math.sin(T * 60) * 3
    fp = dict(FOX_POSES["lock"]); gp = dict(FROG_POSES["lock"])
    push = smooth((t - 2.6) / 0.3)
    fx = 330 + trem - push * 60; gx = 760 - trem + push * 60
    contact = (548, 1070)
    cam = add_shake(dict(cx=545, cy=1080, zoom=z), (math.sin(T * 71) * 10 * (1 - t / 3), math.cos(T * 53) * 8 * (1 - t / 3)))

    def actors(LL):
        draw_frog(LL, gx, GROUND, gp, T, facing=-1)
        draw_fox(LL, fx, GROUND, fp, T, facing=1)

    def front(LL):
        for i in range(int(t / 0.14) + 1):
            t0 = i * 0.14
            Sparks(contact[0], contact[1] - 10, t0, n=14, col=(ORANGE, GREEN, (1, 1, .7))[i % 3], speed=900,
                   seed=40 + i, direction=-math.pi / 2, spread=2.6, life=0.6).draw(LL, t)
        LL.g.arc(contact[0], contact[1], 50 + 10 * math.sin(T * 40), 0, 6.29)
        LL.g.set_source_rgba(1, 1, 0.9, 0.9); LL.g.fill()
        starburst(LL.m, contact[0], contact[1], 6, 40 + 8 * math.sin(T * 50), n=10, rot=T * 3, seed=int(T * 30))
    world_scene(L, T, cam, actors, front=front)
    # dramatic letterbox for the push-in
    m = L.m
    bh = 120 * ease_out(t / 0.4)
    m.rectangle(0, 0, W, bh); m.rectangle(0, H - bh, W, bh); m.set_source_rgb(0, 0, 0); m.fill()


def s08a_crescent(L, t, T):
    speedline_bg(L, T, ORANGE, seed=41, center=(600, 900))
    p = keyed([(0, FOX_POSES["overhead"]), (0.3, FOX_POSES["overhead"]), (0.5, FOX_POSES["slash"] | {"grip": (110, 80), "sword": 0.9})], t)
    draw_fox(L, 360, 1500, p, T, s=1.6, facing=1)
    sp = clamp((t - 0.3) / 0.2)
    if sp > 0:
        slash_arc(L, 520, 920, 420, -2.2, lerp(-2.2, 1.1, sp), ORANGE, width=110, alpha=1 - clamp((t - 0.6) / 0.3))


def s08b_parry(L, t, T):
    speedline_bg(L, T, GREEN, seed=42, center=(500, 900))
    p = keyed([(0, FROG_POSES["idle"]), (0.15, FROG_POSES["guard"])], t)
    draw_frog(L, 640, 1520, p, T, s=1.9, facing=-1)
    gpt = grip_point("frog", p, 640, 1520, 1.9 * 1.0, -1, along=170)
    if t > 0.18:
        k = t - 0.18
        ink_splatter(L, gpt[0], gpt[1], k / 0.2, seed=13, scale=0.8)
        starburst(L.m, gpt[0], gpt[1], 15, 150, n=12, seed=7, col=PAPER, alpha=clamp(1 - k * 3))
        Sparks(gpt[0], gpt[1], 0, n=40, col=(1, .9, .5), speed=1400, seed=9).draw(L, k)
        if k < 0.08:
            flash(L, 0.6)


def s08c_spin(L, t, T):
    speedline_bg(L, T, ORANGE, seed=43, center=(540, 1000))
    rot = ease_out(t / 0.8, 2) * math.pi * 2.2
    p = dict(FOX_POSES["slash"]); p["rot"] = rot; p["eyes"] = "narrow"
    p["fF"] = (60, -30); p["fB"] = (-60, -10)
    draw_fox(L, 520, 1350 - math.sin(clamp(t / 0.8) * math.pi) * 120, p, T, s=1.5, facing=1)
    a1 = -0.5 + rot
    slash_arc(L, 540, 1020, 380, a1 - 2.8, a1, ORANGE, width=90, alpha=1 - clamp((t - 0.6) / 0.3))


def s08d_counter(L, t, T):
    speedline_bg(L, T, GREEN, seed=44, angle=math.pi)
    p = keyed([(0, FROG_POSES["dash"]), (0.25, FROG_POSES["slash"] | {"grip": (130, 40), "sword": 0.05})], t)
    draw_frog(L, lerp(820, 700, ease_out(t / 0.3)), 1450, p, T, s=1.8, facing=-1)
    gpt = grip_point("frog", p, lerp(820, 700, ease_out(t / 0.3)), 1450, 1.8, -1, along=300)
    if t > 0.25:
        speed_lines_radial(L.m, gpt[0], gpt[1], T, INK, n=30, inner=60, alpha=0.6, seed=9)


def s09a_leap(L, t, T):
    launch = 0.35
    cam = dict(cx=540, cy=lerp(1150, 900, smooth((t - launch) / 0.8)), zoom=1.05)
    cam = add_shake(cam, shake(t, launch, 20, 0.3))
    if t < launch:
        gp = keyed([(0, FROG_POSES["idle"]), (launch, FROG_POSES["land"] | {"eyes": "wide"})], t)
        gy = GROUND
    else:
        gp = dict(FROG_POSES["tuck"]); gp["rot"] = -(t - launch) * 3
        gy = GROUND - (t - launch) * 2600
    fp = dict(FOX_POSES["guard"]); fp["head"] = -0.6 * smooth((t - launch) / 0.3)

    def actors(LL):
        draw_fox(LL, 330, GROUND, fp, T, facing=1)
        draw_frog(LL, 780, gy, gp, T, facing=-1)
        if t > launch:
            dust(LL, 780, GROUND, (t - launch) / 0.7, n=10, spread=260, seed=8)
            # vertical speed streaks behind the frog
            for i in range(6):
                LL.m.move_to(700 + i * 30, gy + 100 + i * 20); LL.m.line_to(700 + i * 30, gy + 500 + i * 30)
            LL.m.set_source_rgba(*INK, 0.8); LL.m.set_line_width(5); LL.m.stroke()
    world_scene(L, T, cam, actors)


def s09b_descend(L, t, T):
    # looking up: frog drops toward camera against the moon, overhead -> chop
    m = L.m
    gr = cairo.LinearGradient(0, 0, 0, H)
    gr.add_color_stop_rgb(0, *SKY_TOP); gr.add_color_stop_rgb(1, *SKY_LOW)
    m.rectangle(0, 0, W, H); m.set_source(gr); m.fill()
    draw_moon(L, 540, 640, 330)
    speed_lines_dir(m, math.pi / 2, T, INK, n=60, alpha=0.5, speed=8000)
    s = lerp(1.6, 3.0, ease_in(t / 1.0, 2))
    p = keyed([(0, FROG_POSES["overhead"]), (0.55, FROG_POSES["overhead"]), (0.8, FROG_POSES["chop"])], t)
    p["mouth"] = "open"
    draw_frog(L, 560, lerp(1150, 1900, ease_in(t, 2)), p, T, s=s, facing=-1)
    if t > 0.6:
        slash_arc(L, 500, 900, 520, -2.6, lerp(-2.6, 0.6, clamp((t - 0.6) / 0.2)), GREEN, width=140,
                  alpha=1 - clamp((t - 0.85) / 0.15))


def s09c_crack(L, t, T):
    hit = 0.05
    cam = add_shake(dict(cx=480, cy=1200, zoom=1.12), shake(t, hit, 55, 0.7))
    gp = dict(FROG_POSES["chop"]); gp["fF"] = (80, 0); gp["fB"] = (-90, 0); gp["hip"] = (0, -105)
    gp["grip"] = (110, 110); gp["sword"] = 1.05
    if t > 0.8:
        gp = interp_pose(gp, FROG_POSES["land"] | {"eyes": "narrow"}, smooth((t - 0.8) / 0.5))
    tip = grip_point("frog", dict(FROG_POSES["chop"]) | {"hip": (0, -105), "grip": (110, 110), "sword": 1.05}, 600,
                     GROUND, 1.15, -1, along=255 + 34)
    # Kaen back-flips away
    fk = clamp(t / 0.6)
    fx = lerp(420, 150, ease_out(fk))
    fy = GROUND - math.sin(fk * math.pi) * 260
    fp = dict(FOX_POSES["air"]); fp["rot"] = -fk * math.pi * 2 if fk < 1 else 0
    if fk >= 1:
        fp = keyed([(0, FOX_POSES["crouch"]), (0.6, FOX_POSES["guard"])], t - 0.6)

    def actors(LL):
        draw_fox(LL, fx, fy, fp, T, facing=1)
        draw_frog(LL, 600, GROUND, gp, T, facing=-1)
        dust(LL, tip[0], GROUND + 10, (t - hit) / 0.9, n=12, spread=300, seed=11)
    world_scene(L, T, cam, actors, crack=(tip[0], GROUND + 12, (t - hit) / 0.4))
    if hit <= t < hit + 0.08:
        flash(L, 0.6)


def s10a_rain(L, t, T):
    bolt = 0.15
    lt = 1 - clamp((t - bolt) / 0.35) if t >= bolt else 0
    cam = dict(cx=540, cy=lerp(1000, 1120, t / 1.1), zoom=1.0)
    fp = dict(FOX_POSES["guard"]); fp["eyes"] = "narrow"
    gp = keyed([(0, FROG_POSES["land"]), (0.8, FROG_POSES["idle"] | {"eyes": "narrow", "mouth": "grin"})], t)

    def actors(LL):
        draw_fox(LL, 200, GROUND, fp, T, facing=1)
        draw_frog(LL, 620, GROUND, gp, T, facing=-1)
    world_scene(L, T, cam, actors, crack=(560, GROUND + 12, 1.0), lightning=lt)
    if bolt <= t < bolt + 0.25:
        L.save(); apply_cam(L, cam, 0.12)
        lightning_bolt(L, 260, -200, 3, a=1 - (t - bolt) / 0.25)
        L.restore()
        flash(L, 0.5 * (1 - (t - bolt) / 0.25), hexc("e6d6ff"))


def s10b_tongue(L, t, T):
    cam = dict(cx=560, cy=1150, zoom=1.12)
    shoot, grab, pull_end = 0.0, 0.3, 1.8
    gp = dict(FROG_POSES["tongue"])
    fpose = dict(FOX_POSES["guard"]); fpose["eyes"] = "wide"
    pull = clamp((t - grab) / (pull_end - grab))
    fx = lerp(230, 380, ease_in(pull, 1.5))
    if t > grab:
        fpose = interp_pose(FOX_POSES["guard"], FOX_POSES["guard"] | {"lean": -0.4, "fF": (40, -30), "fB": (-90, 0),
                                                                       "head": 0.5, "eyes": "wide", "mouth": "open"},
                            smooth((t - grab) / 0.3))
        fpose["lean"] += math.sin(T * 20) * 0.05
    gx = 760
    frog_mouth = head_center("frog", gp, gx, GROUND, 1.15, -1)
    frog_mouth = (frog_mouth[0] - 100, frog_mouth[1] + 18)
    scarf_end = (fx - 190, GROUND - 400)
    tip = lerp2(frog_mouth, scarf_end, ease_out(clamp(t / grab), 2)) if t < grab else lerp2(
        scarf_end, lerp2(frog_mouth, scarf_end, 0.65), ease_in(pull, 1.2))

    def actors(LL):
        dtip = LL.m.user_to_device(*tip)
        draw_fox(LL, fx, GROUND, fpose, T, facing=1, scarf_free=True, scarf_pull=dtip if t >= grab else None)
        draw_frog(LL, gx, GROUND, gp, T, facing=-1, tongue=(dtip, 1.0))
    world_scene(L, T, cam, actors)
    if t < 0.25:
        speed_lines_dir(L.m, math.pi, T, INK, n=20, alpha=0.4)


def s10c_comedy(L, t, T):
    m = L.m
    # flat comedic backdrop with diagonal stripes
    m.rectangle(0, 0, W, H); m.set_source_rgb(*hexc("ffd7a8")); m.fill()
    m.save(); m.translate(540, 960); m.rotate(-0.5)
    for i in range(-20, 20):
        m.rectangle(i * 120, -2000, 50, 4000)
    m.set_source_rgb(*hexc("ffc48a")); m.fill(); m.restore()
    p = dict(FOX_POSES["idle"]); p["eyes"] = "annoyed"; p["mouth"] = "none"; p["head"] = 0.05
    s = 3.2
    hx, hy = head_center("fox", p, 0, 0, s, 1)
    bob = math.sin(t * 6) * 4
    # scarf pulled sideways off-frame
    draw_fox(L, 470 - hx, 900 - hy + bob, p, T, s=s, facing=1, scarf_pull=L.m.user_to_device(1300, 1500))
    sweat_drop(m, 760, 520 + ease_out(clamp((t - 0.2) / 1.0)) * 90, 2.0)
    if t > 0.5:
        anger_vein(m, 640, 400, 2.4 * ease_out(clamp((t - 0.5) / 0.15)) * (1 + 0.08 * math.sin(t * 30)))
    caption(L, "...seriously?", 540, 1350, 70, p=(t - 0.7) / 0.2, fill=(1, 1, 1), extra=hexc("e3202c"))


def s11a_afterimage(L, t, T):
    cam = dict(cx=560, cy=1150, zoom=1.12)
    gx = 760
    gp = dict(FROG_POSES["tongue"]); gp["eyes"] = "wide"
    frog_mouth = head_center("frog", gp, gx, GROUND, 1.15, -1)
    frog_mouth = (frog_mouth[0] - 100, frog_mouth[1] + 18)
    scarf_tip = lerp2((380 - 190, GROUND - 400), frog_mouth, 0.65)
    dash_t = 0.55
    k = clamp((t - dash_t) / 0.45)

    def fox_at(tt):
        kk = clamp((tt - dash_t) / 0.45)
        x = lerp(380, 1060, ease_in(kk, 1.3))
        p = dict(FOX_POSES["dash"]) if kk > 0 else dict(FOX_POSES["low"])
        if kk > 0.45:
            p = dict(FOX_POSES["slash"]); p["grip"] = (120, -30); p["sword"] = -0.6
        return x, p

    def actors(LL):
        gpp = dict(gp)
        draw_frog(LL, gx, GROUND, gpp, T, facing=-1,
                  tongue=(LL.m.user_to_device(*scarf_tip), 1.0))
        # afterimages first
        for j in (4, 3, 2, 1):
            tt = t - j * 0.06
            if tt > dash_t:
                x, p = fox_at(tt)
                tint_group(LL, lambda NL, x=x, p=p: draw_fox(NL, x, GROUND, p, T - j * 0.06, facing=1, glow=0),
                           hexc("ff8a1f"), 0.5 - j * 0.09)
        x, p = fox_at(t)
        if t < dash_t:
            p["eyes"] = "narrow"
            draw_fox(LL, x, GROUND, p, T, facing=1, scarf_pull=LL.m.user_to_device(*scarf_tip))
        else:
            draw_fox(LL, x, GROUND, p, T, facing=1, scarf_len=0.7)
            # severed scarf piece in tongue
            pts, _ = ribbon_pts(scarf_tip, math.pi * 0.6, 120, T, 30, amp=0.2, speed=12)
            cel(LL.m, lambda c: smooth_path(c, pts), FOX["scarf"], lw=6)
        if 0.5 < k < 1:
            slash_arc(LL, 560, 1150, 260, -2.6, lerp(-2.6, 0.2, (k - 0.5) * 2), ORANGE, width=70)
    world_scene(L, T, cam, actors)
    if t > dash_t:
        speed_lines_dir(L.m, 0.0, T, INK, n=25, alpha=0.5 * (1 - k * 0.5))


def s11b_freed(L, t, T):
    # tongue snaps back with the scrap; Kaen lands in follow-through behind the frog, scarf shorter
    cam = dict(cx=640, cy=1150, zoom=1.08)
    cam = add_shake(cam, shake(t, 0.0, 18, 0.3))
    gp = dict(FROG_POSES["idle"]); gp["eyes"] = "wide"; gp["mouth"] = "open"
    gx = 760
    frog_mouth = head_center("frog", gp, gx, GROUND, 1.15, -1)
    frog_mouth = (frog_mouth[0] - 100, frog_mouth[1] + 18)
    r = ease_out(clamp(t / 0.25))
    tip = lerp2(lerp2((190, GROUND - 400), frog_mouth, 0.65), frog_mouth, r)
    fp = keyed([(0, FOX_POSES["slash"] | {"grip": (120, -30), "sword": -0.6}), (0.6, FOX_POSES["idle"] | {"eyes": "narrow", "mouth": "smirk"})], t)

    def actors(LL):
        draw_frog(LL, gx, GROUND, gp, T, facing=-1, tongue=(LL.m.user_to_device(*tip), 1.0) if r < 1 else None)
        pts, _ = ribbon_pts(tip if r < 1 else (frog_mouth[0] - 20, frog_mouth[1]), math.pi * 0.55, 110, T, 28,
                            amp=0.2, speed=12)
        cel(LL.m, lambda c: smooth_path(c, pts), FOX["scarf"], lw=6)
        draw_fox(LL, 1100, GROUND, fp, T, facing=-1 if t > 0.3 else 1, scarf_len=0.7)
    world_scene(L, T, cam, actors)
    if t > 0.6:
        caption(L, "!!", 700, 700, 120, p=(t - 0.6) / 0.1, fill=hexc("fff04a"))


def s12a_wallrun(L, t, T):
    cam = dict(cx=lerp(240, 180, t / 2), cy=lerp(1150, 820, ease_io(t / 2)), zoom=0.95)
    ky = ease_io(clamp(t / 1.8))
    fy = lerp(1350, 620, ky)
    fpz = run_pose(FOX_POSES["dash"], T * 28, stride=0.8)
    gk = clamp((t - 0.6) / 1.4)
    gx = lerp(780, 560, gk); gy = lerp(GROUND, 1150, ease_out(gk))
    gp = dict(FROG_POSES["overhead"] if gk < 0.8 else FROG_POSES["chop"]); gp["fF"] = (40, -60); gp["fB"] = (-40, -30)

    def actors(LL):
        LL.save(); LL.translate(232, fy); LL.rotate(math.pi / 2)
        draw_fox(LL, 0, 0, fpz, T, facing=-1)
        LL.restore()
        if t > 0.6:
            draw_frog(LL, gx, gy, gp, T, facing=-1)
        # streaks along the wall
        for i in range(5):
            LL.m.move_to(300 + i * 26, fy + 200 + i * 30); LL.m.line_to(300 + i * 26, fy + 520 + i * 30)
        LL.m.set_source_rgba(*INK, 0.7); LL.m.set_line_width(4); LL.m.stroke()
    world_scene(L, T, cam, actors)


def s12b_split(L, t, T):
    cut = 0.35
    cam = add_shake(dict(cx=150, cy=860, zoom=1.05), shake(t, cut, 30, 0.6))
    split = clamp((t - cut) / 1.3)
    # Kaen flips off the top, frog's big slash
    fk = clamp(t / 0.7)
    fp = dict(FOX_POSES["air"]); fp["rot"] = -fk * math.pi * 1.6
    fx, fy = lerp(240, 420, fk), lerp(640, 420, ease_out(fk))
    gp = keyed([(0, FROG_POSES["overhead"] | {"fF": (40, -60), "fB": (-40, -30)}),
                (cut, FROG_POSES["chop"] | {"grip": (100, 120), "sword": 1.3, "fF": (40, -60), "fB": (-40, -30)})], t)
    gx, gy = lerp(420, 300, clamp(t / cut)), lerp(820, 1000, clamp(t / 1.2))
    cut_y = lerp(600, 1000, 0.42)

    def actors(LL):
        if split > 0:
            # water spray from the cut
            rnd = random.Random(5)
            for i in range(90):
                a = -math.pi * rnd.uniform(0.05, 0.95)
                v = rnd.uniform(300, 1100)
                life = rnd.uniform(0.3, 0.9)
                ph = ((t - cut) + rnd.random() * life) % life
                x0 = 70 + rnd.uniform(-150, 150)
                y0 = cut_y + (x0 - 70) * -0.4
                x = x0 + math.cos(a) * v * ph; y = y0 + math.sin(a) * v * ph + 1600 * ph * ph
                r = rnd.uniform(4, 10)
                LL.m.arc(x, y, r, 0, 6.29); LL.m.set_source_rgba(*hexc("4f6f8f"), 0.85); LL.m.fill()
                LL.g.arc(x, y, r * 1.5, 0, 6.29); LL.g.set_source_rgba(*hexc("6fb0ff"), 0.4); LL.g.fill()
        draw_frog(LL, gx, gy, gp, T, facing=-1)
        draw_fox(LL, fx, fy, fp, T, facing=1, scarf_len=0.7)
        if cut - 0.1 < t < cut + 0.25:
            slash_arc(LL, 120, 900, 300, -2.9, lerp(-2.9, -0.1, clamp((t - cut + 0.1) / 0.15)), GREEN, width=90,
                      alpha=1 - clamp((t - cut - 0.1) / 0.15))
    world_scene(L, T, cam, actors, tower_split=split)


def s12c_antenna(L, t, T):
    cam = dict(cx=lerp(400, 700, ease_io(t / 2.5)), cy=lerp(800, 760, t / 2.5), zoom=lerp(1.0, 0.82, ease_io(t / 2.5)))
    k = clamp(t / 1.3)
    fx = lerp(240, 985, ease_io(k)); fy = lerp(600, 380, k) - math.sin(k * math.pi) * 380
    if k < 1:
        fp = dict(FOX_POSES["air"]); fp["rot"] = k * math.pi * 2
    else:
        fp = keyed([(0, FOX_POSES["crouch"] | {"fF": (12, 0), "fB": (-12, 0)}),
                    (0.6, FOX_POSES["idle"] | {"fF": (10, 0), "fB": (-10, 0), "eyes": "narrow", "mouth": "smirk"})],
                   t - 1.3)
    gp = dict(FROG_POSES["idle"]); gp["eyes"] = "narrow"; gp["mouth"] = "grit"

    def actors(LL):
        rnd = random.Random(8)
        for i in range(60):  # water still gushing from the tank
            life = rnd.uniform(0.4, 1.0)
            ph = (T + rnd.random() * life) % life
            x = 70 + rnd.uniform(-140, 140) + rnd.uniform(-100, 100) * ph
            y = 760 + 1400 * ph * ph
            LL.m.arc(x, y, rnd.uniform(4, 9), 0, 6.29); LL.m.set_source_rgba(*hexc("4f6f8f"), 0.7); LL.m.fill()
        draw_frog(LL, 120, 790, gp, T, facing=1)
        draw_fox(LL, fx, fy, fp, T, facing=-1 if k >= 1 else 1, scarf_len=0.7)
    world_scene(L, T, cam, actors, tower_split=1.0)


# ------------------------------------------------------------------ ACT 3
def s13_pant(L, t, T):
    cam = dict(cx=540, cy=lerp(1160, 1200, t / 3), zoom=lerp(1.0, 1.08, t / 3))
    br = math.sin(T * 7)
    fp = dict(FOX_POSES["pant"]); fp["hip"] = (0, -205 + br * 5); fp["lean"] = 0.42 + br * 0.03
    gp = dict(FROG_POSES["pant"]); gp["hip"] = (0, -140 + math.sin(T * 6 + 1) * 5); gp["throat"] = 0.4 + 0.4 * br

    def actors(LL):
        draw_fox(LL, 200, GROUND, fp, T, facing=1, scarf_len=0.7)
        draw_frog(LL, 880, GROUND, gp, T, facing=-1)
        # breath puffs
        for who, (hx, hy), d in (("fox", head_center("fox", fp, 200, GROUND, 1, 1), 1),
                                 ("frog", head_center("frog", gp, 880, GROUND, 1.15, -1), -1)):
            ph = (T * 1.1 + (0.5 if who == "frog" else 0)) % 1.0
            for j in range(3):
                LL.m.arc(hx + d * (110 + ph * 90 + j * 22), hy + 10 - ph * 30, 10 + ph * 22 + j * 4, 0, 6.29)
            LL.m.set_source_rgba(1, 1, 1, 0.45 * (1 - ph)); LL.m.fill()
    lt = 1 - clamp((t - 1.6) / 0.3) if t > 1.6 else 0
    world_scene(L, T, cam, actors, lightning=lt)


def s14_eyes(L, t, T):
    m = L.m
    m.rectangle(0, 0, W, H); m.set_source_rgb(0, 0, 0); m.fill()
    bolt = 1.0
    for idx, (y0, y1) in enumerate(((330, 900), (1020, 1590))):
        L.save()
        m.new_path(); m.rectangle(0, y0, W, y1 - y0); m.clip()
        L.g.new_path(); L.g.rectangle(0, y0, W, y1 - y0); L.g.clip()
        slide = (1 - ease_out(t / 0.3)) * (W if idx == 0 else -W)
        L.translate(slide, 0)
        if idx == 0:
            speedline_bg(L, T, darker(ORANGE, 0.5), angle=0.0, seed=51)
            p = dict(FOX_POSES["idle"]); p["eyes"] = "narrow" if t > 0.9 else "normal"; p["mouth"] = "grit"
            s = 7.5
            hx, hy = head_center("fox", p, 0, 0, s, 1)
            draw_fox(L, 300 - hx + 0, 640 - hy + 140, p, T, s=s, facing=1, scarf_len=0.7)
        else:
            speedline_bg(L, T, darker(GREEN, 0.5), angle=math.pi, seed=52)
            p = dict(FROG_POSES["idle"]); p["eyes"] = "narrow" if t > 1.1 else "normal"; p["mouth"] = "grit"
            s = 6.5
            hx, hy = head_center("frog", p, 0, 0, s, -1)
            draw_frog(L, 780 - hx, 1300 - hy + 380, p, T, s=s, facing=-1)
        rain(L, T, 0.6, seed=60 + idx)
        L.restore()
        m.rectangle(0, y0, W, y1 - y0); m.set_source_rgb(1, 1, 1); m.set_line_width(10); m.stroke()
    if bolt <= t < bolt + 0.3:
        flash(L, 0.9 * (1 - (t - bolt) / 0.3), hexc("efe6ff"))


def s15_charge(L, t, T):
    leap = 1.45
    k = clamp(t / leap)
    fx = lerp(150, 460, ease_in(k, 1.5)); gx = lerp(930, 640, ease_in(k, 1.5))
    cam = dict(cx=540, cy=lerp(1250, 1150, t / 2), zoom=1.15)
    if t < leap:
        fp = run_pose(FOX_POSES["dash"], T * 26); gp = run_pose(FROG_POSES["dash"], T * 24)
        fy = gy = GROUND
    else:
        q = t - leap
        fp = dict(FOX_POSES["air"]); gp = dict(FROG_POSES["tuck"])
        fy = GROUND - q * 2400; gy = GROUND - q * 2300
    cam = add_shake(cam, shake(t, leap, 22, 0.3))

    def actors(LL):
        draw_fox(LL, fx, fy, fp, T, facing=1, scarf_len=0.7)
        draw_frog(LL, gx, gy, gp, T, facing=-1)
        # water kicked up by the feet
        rnd = random.Random(int(T * 15))
        for x in (fx, gx):
            for i in range(10):
                a = -math.pi * rnd.uniform(0.2, 0.8)
                rr = rnd.uniform(20, 120)
                LL.m.arc(x + math.cos(a) * rr, GROUND + math.sin(a) * rr * 0.7, rnd.uniform(3, 8), 0, 6.29)
            LL.m.set_source_rgba(*hexc("5f6a78"), 0.75); LL.m.fill()
        if t > leap:
            dust(LL, 550, GROUND, (t - leap) / 0.5, n=10, spread=250)
    world_scene(L, T, cam, actors)
    speed_lines_dir(L.m, 0.0, T, INK, n=24, alpha=0.4)


def s16_clash(L, t, T):
    impact = 0.45
    if t < impact:
        midair_clash(L, T, -1, approach=t / impact)
    elif t < 2.3:
        midair_clash(L, T, t - impact)
    else:
        midair_clash(L, T, t - impact, apart=(t - 2.3) / 0.7)
    rain(L, T, 0.8)


def s17_backtoback(L, t, T):
    land = 0.25
    cam = dict(cx=540, cy=lerp(1180, 1160, t / 2.5), zoom=lerp(1.12, 1.18, t / 2.5))
    cam = add_shake(cam, shake(t, land, 24, 0.35))
    # after passing: Kaen on the right facing right, Gekko on the left facing left
    fp = dict(FOX_POSES["slash"]); fp["grip"] = (120, 70); fp["sword"] = 0.5; fp["hip"] = (10, -170)
    fp["eyes"] = "closed"; fp["mouth"] = "none"
    gp = dict(FROG_POSES["slash"]); gp["grip"] = (110, 60); gp["sword"] = 0.45; gp["hip"] = (10, -120)
    gp["eyes"] = "narrow"; gp["mouth"] = "grit"
    if t < land:
        q = t / land
        fy = GROUND - (1 - q) * 500; gy = GROUND - (1 - q) * 500
        fx, gx = lerp(560, 690, q), lerp(520, 390, q)
    else:
        fy = gy = GROUND; fx, gx = 690, 390

    def actors(LL):
        draw_frog(LL, gx, gy, gp, T, facing=-1)
        draw_fox(LL, fx, fy, fp, T, facing=1, scarf_len=0.7)
        if t > land:
            dust(LL, 540, GROUND, (t - land) / 0.9, n=12, spread=320)
            single_petal(LL, 540 + math.sin(T * 2) * 30, lerp(1050, 1500, clamp((t - 0.5) / 2.0)), T * 2, 18)
    world_scene(L, T, cam, actors, petal_d=0.0)
    # freeze-frame bars
    m = L.m
    bh = 140 * ease_out((t - land) / 0.3)
    m.rectangle(0, 0, W, bh); m.rectangle(0, H - bh, W, bh); m.set_source_rgb(0, 0, 0); m.fill()


def s18a_snap(L, t, T):
    # close on Gekko: headband slips off, blade snaps
    cam = dict(cx=390, cy=1220, zoom=2.0)
    gp = dict(FROG_POSES["slash"]); gp["grip"] = (110, 60); gp["sword"] = 0.45; gp["hip"] = (10, -120)
    gp["eyes"] = "narrow" if t < 0.6 else "wide"; gp["mouth"] = "grit" if t < 0.6 else "open"
    snap = 0.35
    gp["band"] = 0 if t > snap else 1
    if t > 0.75:
        gp["blade"] = 0.45

    def actors(LL):
        draw_frog(LL, 390, GROUND, gp, T, facing=-1)
        hc = head_center("frog", gp, 390, GROUND, 1.15, -1)
        if t > snap:
            q = t - snap
            # falling headband pieces + ribbons
            for side, ph in ((-1, 0.0), (1, 1.3)):
                bx = hc[0] + side * (60 + q * 120); by = hc[1] - 20 + q * 300 + 400 * q * q
                pts, _ = ribbon_pts((bx, by), -math.pi / 2 + side * 0.4, 150, T, 24, amp=0.25, phase=ph, speed=9)
                cel(LL.m, lambda c, pts=pts: smooth_path(c, pts), FROG["band"], lw=5)
        if t > 0.75:
            q = t - 0.75
            tipb = grip_point("frog", gp, 390, GROUND, 1.15, -1, along=34 + 255 * 0.45)
            # broken blade piece spins and falls
            px, py = tipb[0] - 120 - q * 200, tipb[1] - 150 * q + 900 * q * q
            LL.save(); LL.translate(px, py); LL.rotate(q * 14)
            cel(LL.m, lambda c: poly(c, [(-70, -5), (70, -2), (60, 6), (-70, 6)]), STEEL, lw=4)
            LL.restore()
            if q < 0.1:
                starburst(LL.m, tipb[0], tipb[1], 8, 90, n=10, seed=3)
    world_scene(L, T, cam, actors, petal_d=0.0)
    if snap <= t < snap + 0.06:
        flash(L, 0.4)


def s18b_fall(L, t, T):
    cam = dict(cx=540, cy=1200, zoom=1.12)
    fall = 0.25
    gp = dict(FROG_POSES["kneel"]); gp["band"] = 0; gp["blade"] = 0.45
    q = clamp((t - fall) / 0.35)
    gp["rot"] = -ease_in(q, 2) * 1.35
    if q >= 1:
        gp["rot"] = -1.35
    fp = keyed([(0, FOX_POSES["slash"] | {"grip": (120, 70), "sword": 0.5, "hip": (10, -170), "eyes": "closed"}),
                (0.5, FOX_POSES["sheathe"])], t)
    fp["blade"] = 1 - smooth((t - 0.55) / 0.45)
    fp["grip"] = (13, 125) if t > 0.5 else fp["grip"]
    fp["eyes"] = "closed"; fp["mouth"] = "smirk"

    def actors(LL):
        draw_frog(LL, 390, GROUND, gp, T, facing=-1)
        draw_fox(LL, 690, GROUND, fp, T, facing=1, scarf_len=0.7)
        if t > fall + 0.35:
            k = (t - fall - 0.35) / 0.6
            rnd = random.Random(2)
            for i in range(24):
                a = -math.pi * rnd.uniform(0.1, 0.9); v = rnd.uniform(200, 600)
                x = 240 + math.cos(a) * v * k; y = GROUND + math.sin(a) * v * k + 1500 * k * k
                if y < GROUND + 20:
                    LL.m.arc(x, y, rnd.uniform(4, 9), 0, 6.29); LL.m.set_source_rgba(*hexc("5f6a78"), 0.85); LL.m.fill()
    world_scene(L, T, cam, actors, petal_d=0.3)
    if t > 1.0:
        caption(L, "*click*", 820, 900, 60, p=(t - 1.0) / 0.1, fill=(1, 1, 1), extra=ORANGE)


def s19_end(L, t, T):
    cam = dict(cx=760, cy=lerp(400, 370, t / 3), zoom=0.9)
    fp = dict(FOX_POSES["idle"]); fp["fF"] = (10, 0); fp["fB"] = (-10, 0); fp["eyes"] = "narrow"
    fp["mouth"] = "smirk"; fp["blade"] = 0.0; fp["grip"] = (13, 125); fp["sword"] = 2.75; fp["arms"] = "one"
    fp["free"] = (40, 110)

    def actors(LL):
        draw_fox(LL, 985, 380, fp, T, facing=-1, scarf_len=0.7)
    world_scene(L, T, cam, actors, tower_split=1.0)
    m = L.m
    p1 = ease_out(t / 0.25)
    sc = 1 + (1 - p1) * 1.5
    m.save(); m.translate(540, 330); m.rotate(-0.08); m.scale(sc, sc)
    text_outlined(m, "KAEN WINS!", 0, 0, 132, fill=grad_fill(hexc("fff3c8"), hexc("ff7a00")), extra=hexc("e3202c"),
                  alpha=p1, lw=22)
    m.restore()
    if t < 0.15:
        flash(L, 0.7 * (1 - t / 0.15))
    p2 = ease_out((t - 0.7) / 0.3)
    if p2 > 0:
        pulse = 1 + 0.04 * math.sin(T * 8)
        m.save(); m.translate(540, 1380); m.scale(pulse, pulse)
        text_outlined(m, "REMATCH?", 0, -60, 92, fill=grad_fill(hexc("f2ffc8"), hexc("5cc13a")), extra=hexc("8b3cff"),
                      alpha=p2)
        text_outlined(m, "FOLLOW FOR PART 2", 0, 50, 60, fill=PAPER, extra=RED, alpha=p2,
                      tracking=0.04)
        m.restore()


# ------------------------------------------------------------------ timeline
SHOTS = [
    (0.00, 2.00, s01_hook),
    (2.00, 5.00, s02_tilt),
    (5.00, 8.00, s03_split),
    (8.00, 10.00, s04_title),
    (10.00, 11.40, s05a_wide),
    (11.40, 12.50, s05b_hand),
    (12.50, 13.60, s05c_throat),
    (13.60, 15.00, s05d_petal),
    (15.00, 16.00, s06a_dash),
    (16.00, 17.50, s06b_impact),
    (17.50, 20.50, s07_lock),
    (20.50, 21.40, s08a_crescent),
    (21.40, 22.20, s08b_parry),
    (22.20, 23.10, s08c_spin),
    (23.10, 23.80, s08d_counter),
    (23.80, 25.00, s09a_leap),
    (25.00, 26.00, s09b_descend),
    (26.00, 27.50, s09c_crack),
    (27.50, 28.60, s10a_rain),
    (28.60, 30.40, s10b_tongue),
    (30.40, 32.00, s10c_comedy),
    (32.00, 33.80, s11a_afterimage),
    (33.80, 35.50, s11b_freed),
    (35.50, 37.50, s12a_wallrun),
    (37.50, 39.50, s12b_split),
    (39.50, 42.00, s12c_antenna),
    (42.00, 45.00, s13_pant),
    (45.00, 47.00, s14_eyes),
    (47.00, 49.00, s15_charge),
    (49.00, 52.00, s16_clash),
    (52.00, 54.50, s17_backtoback),
    (54.50, 55.80, s18a_snap),
    (55.80, 57.00, s18b_fall),
    (57.00, 60.00, s19_end),
]


_TEX = None


def grade(img):
    """Aged paper: fibre/blotch texture multiplied in, warm sepia vignette, slight ink grain."""
    import numpy as np
    from PIL import Image, ImageFilter
    global _TEX
    if _TEX is None:
        rng = np.random.default_rng(3)
        blot = Image.fromarray((rng.random((H // 16, W // 16)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        blot = np.asarray(blot.filter(ImageFilter.GaussianBlur(30)), np.float32) / 255
        fib = rng.random((H, W)).astype(np.float32)
        fib = np.asarray(Image.fromarray((fib * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)),
                         np.float32) / 255
        # horizontal fibres
        streak = np.asarray(Image.fromarray((rng.random((H, W // 8)) * 255).astype(np.uint8)).resize((W, H)),
                            np.float32) / 255
        tex = 0.93 + 0.07 * blot + 0.05 * (fib - 0.5) + 0.03 * (streak - 0.5)
        yy, xx = np.mgrid[0:H, 0:W]
        d = ((xx - W / 2) / (W * 0.72)) ** 2 + ((yy - H / 2) / (H * 0.66)) ** 2
        vig = 1 - 0.30 * np.clip(d, 0, 1.5) ** 1.4
        t3 = np.stack([tex * vig, tex * vig * 0.985, tex * vig * 0.95], 2)
        _TEX = t3.astype(np.float32)
    return img * _TEX


def render_frame(L, i):
    T = i / FPS
    for a, b, fn in SHOTS:
        if a <= T < b or (fn is SHOTS[-1][2] and T >= a):
            L.reset()
            fn(L, T - a, T)
            return L.finish(grade=grade)
    raise ValueError(T)
