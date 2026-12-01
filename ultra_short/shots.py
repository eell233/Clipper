"""FOX vs FROG: ULTRA. Beat-synced (140 BPM) 60-second action cut with a fighting-game HUD, special moves,
fire vs lightning power-ups, impact post-FX and a cliffhanger. Builds on the ink-edition shots (base_shots)."""
import math
import random
import cairo
import numpy as np
from PIL import Image

import base_shots as bs
from base_shots import *
import characters as ch

FPS = 30
DUR = 60.0
BPM = 140
B = 60 / BPM            # one beat
BAR = 4 * B             # one bar = 1.714 s


def bt(n):
    """Time of beat n."""
    return n * B


# ------------------------------------------------------------------ story-level timing
DROP = bt(28)                   # 12.0  fight starts
RAIN_T = bt(56)                 # 24.0
FIRE_T = bt(64) + 0.55          # fox fire ignites
ZAP_T = bt(84) + 0.4            # frog lightning
TANK = bt(76) + 0.35
bs.RAIN_START = RAIN_T
bs.TANK_T = TANK + 1.0
bs.CRACK_T = bt(52) + 0.1
CUR = {"T": 0.0}

# hits: (time, target, damage)  target: "fox" | "frog"
HITS = []


def hit(t, who, dmg):
    HITS.append((t, who, dmg))
    return t


# ------------------------------------------------------------------ blade FX (monkeypatched into the rig)
_orig_katana = ch.draw_katana


def flames_along(L, pts, T, seed, scale=1.0, alpha=1.0):
    """Flame tongues rising from a list of points (current coords)."""
    m, g = L.m, L.g
    rnd = random.Random(seed)
    for i, (x, y) in enumerate(pts):
        ph = rnd.random() * 6.28
        h = (40 + 50 * rnd.random()) * scale * (0.7 + 0.3 * math.sin(T * 17 + ph))
        w = (12 + 8 * rnd.random()) * scale
        sway = math.sin(T * 11 + ph) * 10 * scale
        for col, k, c in ((hexc("ff3a12"), 1.0, m), (hexc("ffb21a"), 0.62, m), (hexc("fff2a8"), 0.3, m),
                          (hexc("ff5a12"), 1.4, g)):
            c.move_to(x - w * k, y)
            c.curve_to(x - w * k, y - h * k * 0.5, x + sway * k, y - h * k * 0.7, x + sway * 1.3 * k, y - h * k)
            c.curve_to(x + sway * k * 0.6, y - h * k * 0.6, x + w * k, y - h * k * 0.4, x + w * k, y)
            c.close_path()
            c.set_source_rgba(*col, alpha * (0.85 if c is g else 0.95)); c.fill()
    # embers
    for i in range(10):
        e = (T * 1.7 + i * 0.137) % 1.0
        x, y = pts[rnd.randrange(len(pts))]
        ex, ey = x + math.sin(i * 3 + T * 3) * 30 * scale, y - e * 200 * scale
        m.arc(ex, ey, 3 * scale, 0, 6.29); m.set_source_rgba(*hexc("ffcf4a"), alpha * (1 - e)); m.fill()
        g.arc(ex, ey, 7 * scale, 0, 6.29); g.set_source_rgba(*hexc("ff6a1a"), alpha * (1 - e)); g.fill()


def zap(L, a, b, T, seed, col=None, width=1.0, branches=True, alpha=1.0):
    """Jagged electric arc a->b, re-randomised every frame."""
    col = col or hexc("9dff3a")
    rnd = random.Random(seed * 7919 + int(T * 30))
    n = 9
    pts = [a]
    for i in range(1, n):
        u = i / n
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1
        off = rnd.uniform(-1, 1) * ln * 0.12
        pts.append((a[0] + dx * u - dy / ln * off, a[1] + dy * u + dx / ln * off))
    pts.append(b)
    for c, w, cc, al in ((L.g, 14 * width, col, 1.0), (L.m, 6 * width, col, 0.9), (L.m, 2.2 * width, (1, 1, 1), 1.0)):
        poly(c, pts, close=False); c.set_line_width(w); c.set_source_rgba(*cc, al * alpha); c.stroke()
    if branches:
        for k in range(2):
            p = pts[rnd.randrange(2, n - 1)]
            q = (p[0] + rnd.uniform(-90, 90), p[1] + rnd.uniform(-90, 90))
            zap(L, p, q, T + k * 0.01, seed + 31 + k, col, width * 0.6, False, alpha)


def fx_katana(L, g, ang, blade_len, glow_col, blade_vis=1.0, curve=10, glow=1.0, hilt_col=None):
    _orig_katana(L, g, ang, blade_len, glow_col, blade_vis, curve, glow, hilt_col)
    if glow <= 0 or blade_vis <= 0.05:
        return
    T = CUR["T"]
    dx, dy = math.cos(ang), math.sin(ang)
    tsu = (g[0] + dx * 34, g[1] + dy * 34)
    bl = blade_len * blade_vis
    if glow_col == FOX["blade"] and T >= FIRE_T and T < bt(118):
        pts = [(tsu[0] + dx * bl * u, tsu[1] + dy * bl * u) for u in np.linspace(0.05, 1.0, 9)]
        flames_along(L, pts, T, 3, 0.8, clamp((T - FIRE_T) / 0.3))
    if glow_col == FROG["blade"] and T >= ZAP_T and T < bt(119):
        tip = (tsu[0] + dx * bl, tsu[1] + dy * bl)
        for k in range(2):
            zap(L, tsu, tip, T, 11 + k, width=0.8)


ch.draw_katana = fx_katana


# ------------------------------------------------------------------ helpers
def scaled(fn, scale=1.0, off=0.0, Tmap=None, xf=None):
    """Re-time a base shot: local tt = off + t*scale. Tmap(tt) can override the global time it sees.
    xf=(zoom, rot, dx, dy) adds a dutch-angle/zoom variant."""
    def f(L, t, T):
        tt = off + t * scale
        if xf:
            z, r, dx, dy = xf
            L.save(); L.translate(W / 2 + dx, H / 2 + dy); L.rotate(r); L.scale(z); L.translate(-W / 2, -H / 2)
        fn(L, tt, Tmap(tt) if Tmap else T)
        if xf:
            L.restore()
    f.__name__ = fn.__name__
    return f


def big_text(L, txt, y, size, p, fill, extra=RED, rot=-0.08, x=W / 2, pop=1.8):
    if p <= 0:
        return
    m = L.m
    k = ease_out(clamp(p / 0.12), 3)
    sc = 1 + (1 - k) * pop
    m.save(); m.translate(x, y); m.rotate(rot); m.scale(sc, sc)
    text_outlined(m, txt, 0, 0, size, fill=fill, extra=extra, lw=size * 0.16, alpha=clamp(p / 0.06))
    m.restore()


FIREFILL = grad_fill(hexc("fff3b0"), hexc("ff4a12"))
ZAPFILL = grad_fill(hexc("f4ffd0"), hexc("5fd02a"))
PAPERFILL = grad_fill(PAPER, hexc("e9d9b8"))


def aura_fire(L, x, y, w, h, T, k, seed=1):
    pts = []
    rnd = random.Random(seed)
    for i in range(16):
        a = rnd.uniform(0, math.pi)
        pts.append((x + math.cos(a) * w * rnd.uniform(0.6, 1.0) * (1 if i % 2 else -1) * 0.9,
                    y - math.sin(a) * h * rnd.uniform(0.2, 1.0)))
    flames_along(L, pts, T, seed, 1.6 * k, k)


def aura_zap(L, x, y, w, h, T, k, seed=1):
    rnd = random.Random(seed * 13 + int(T * 15))
    for i in range(int(6 * k) + 1):
        a = rnd.uniform(0, 6.28); b = a + rnd.uniform(0.4, 1.2)
        p1 = (x + math.cos(a) * w, y + math.sin(a) * h)
        p2 = (x + math.cos(b) * w, y + math.sin(b) * h)
        zap(L, p1, p2, T, seed + i, width=0.9, alpha=k)


# ------------------------------------------------------------------ NEW SHOTS
def n_hook(L, t, T):
    # 3 rapid cuts: impact frame -> blazing eyes -> frozen clash + WHO WINS?
    if t < B:
        bs.midair_clash(L, T, 1 / FPS)       # impact-frame look (red/black silhouettes)
        big_text(L, "WHO WINS?", 1500, 120, t - 0.15, PAPERFILL)
        return
    if t < 2 * B:
        m = L.m
        speedline_bg(L, T, RED, seed=3)
        p = dict(FOX_POSES["idle"]); p["eyes"] = "narrow"; p["mouth"] = "grit"
        s = 7.0
        hx, hy = head_center("fox", p, 0, 0, s, 1)
        draw_fox(L, 380 - hx, 820 - hy, p, T, s=s, facing=1)
        flames_along(L, [(x, 1500) for x in range(-50, 1150, 90)], T, 9, 3.0)
        return
    bs.midair_clash(L, T, 0.9, freeze=True)
    m = L.m
    k = t - 2 * B
    big_text(L, "WHO WINS?", 1420, 140, k, PAPERFILL)
    if k > 0.25:
        text_outlined(m, "FOX OR FROG  -  COMMENT", W / 2, 1560, 44, fill=PAPER, extra=RED, alpha=clamp((k - 0.25) / 0.1),
                      tracking=0.06)
    flash(L, 0.9 * (1 - k / 0.15) if k < 0.15 else 0)


def n_round(L, t, T):
    scaled(bs.s05a_wide, 1.4 / (2 * B), 0, lambda tt: 10.0 + tt)(L, t, T)
    big_text(L, "ROUND 1", 820, 170, t - 0.05, PAPERFILL)


def n_fight(L, t, T):
    scaled(bs.s05d_petal, 0.85 / (2 * B) * 1.0, 0, lambda tt: 13.6 + tt)(L, t, T)
    k = t - 2 * B
    big_text(L, "FIGHT!", 900, 260, k, FIREFILL, pop=2.6)
    if 0 <= k < 0.1:
        flash(L, 0.8)


def n_exchange(kind, variant):
    base = {"a": (bs.s08a_crescent, 0.9), "b": (bs.s08b_parry, 0.8), "c": (bs.s08c_spin, 0.9),
            "d": (bs.s08d_counter, 0.7)}[kind]
    fn, d = base
    xf = [(1.0, 0.0, 0, 0), (1.25, -0.12, 0, 40), (1.15, 0.1, -30, 0), (1.35, -0.06, 20, 60)][variant]
    return scaled(fn, d / B, 0, None, xf)


def n_tongue_whip(L, t, T):
    speedline_bg(L, T, hexc("6aa64c"), seed=77, center=(700, 900))
    p = dict(FROG_POSES["tongue"]); p["eyes"] = "wide"
    draw_frog(L, 760, 1500, p, T, s=1.9, facing=-1, tongue=(L.m.user_to_device(60, 700), ease_out(t / 0.2)))
    if t > 0.2:
        ink_splatter(L, 60, 700, (t - 0.2) / 0.15, seed=21, scale=0.8)


def n_flurry(L, t, T):
    """Kaen teleports around Gekko landing 12 slashes; combo counter climbs."""
    speedline_bg(L, T, RED, seed=88, center=(560, 1000))
    m = L.m
    cx, cy = 560, 1450
    hits = [0.08 + k * 0.105 for k in range(12)]
    n = sum(1 for h in hits if t >= h)
    stag = math.sin(T * 50) * 6 * (n > 0)
    gp = dict(FROG_POSES["guard"]); gp["eyes"] = "wide" if n % 2 else "narrow"; gp["mouth"] = "open"
    gp["lean"] = -0.15 - 0.02 * n
    if t > hits[-1]:
        gp = dict(FROG_POSES["land"]); gp["eyes"] = "dizzy"; gp["rot"] = -0.3
    draw_frog(L, cx + stag + (t > hits[-1]) * (t - hits[-1]) * 300, cy, gp, T, s=1.5, facing=-1)
    for k, h in enumerate(hits):
        age = t - h
        if age < 0:
            continue
        ang = k * 2.4
        px, py = cx + math.cos(ang) * 340, cy - 330 + math.sin(ang) * 260
        face = 1 if px < cx else -1
        fp = dict(FOX_POSES["slash"]); fp["grip"] = (120, -20); fp["sword"] = -0.3; fp["fF"] = (60, -30)
        fp["fB"] = (-70, -10)
        if age < 0.3:
            al = 0.75 * (1 - age / 0.3)
            if k == n - 1:
                draw_fox(L, px, py + 300, fp, T, s=1.15, facing=face)
            else:
                tint_group(L, lambda NL, px=px, py=py, fp=fp, face=face: draw_fox(NL, px, py + 300, fp, T, s=1.15,
                                                                                   facing=face, glow=0),
                           hexc("ff4a12"), al)
        if age < 0.18:
            a0 = ang + math.pi + 0.9
            slash_arc(L, cx, cy - 250, 230 + 20 * (k % 3), a0, a0 + 2.6 * (1 if k % 2 else -1), FOX["blade"],
                      width=60, alpha=1 - age / 0.18)
            Sparks(cx, cy - 250, h, n=12, col=hexc("ffb21a"), speed=900, seed=k).draw(L, t)
    if n:
        k = t - hits[n - 1]
        sc = 1 + 0.5 * math.exp(-k * 20)
        m.save(); m.translate(260, 520); m.rotate(-0.12); m.scale(sc, sc)
        text_outlined(m, f"{n} HITS", 0, 0, 120, fill=FIREFILL, extra=INK, lw=18)
        m.restore()
        if n == 12:
            big_text(L, "COMBO!", 660, 90, t - hits[-1], PAPERFILL, x=300)


for k in range(12):
    hit(bt(44) + 0.08 + k * 0.105, "frog", 2.2)


def n_tongue_slam(L, t, T):
    cam = add_shake(dict(cx=560, cy=1080, zoom=0.92), shake(t, 0.9, 60, 0.7))
    gx = 760
    gp = dict(FROG_POSES["tongue"]); gp["eyes"] = "wide" if t < 0.9 else "narrow"
    gp["mouth"] = "open"
    mouth = head_center("frog", gp, gx, GROUND, 1.15, -1)
    mouth = (mouth[0] - 100, mouth[1] + 18)
    if t < 0.22:                      # tongue shoots to the ankle
        fx, fy, rot = 300, GROUND, 0.0
        fp = dict(FOX_POSES["guard"]); fp["eyes"] = "wide"
        tip = lerp2(mouth, (fx + 20, fy - 10), ease_out(t / 0.22))
    elif t < 0.9:                     # swung overhead on an arc
        u = ease_io((t - 0.22) / 0.68)
        p0, p1, p2 = (300, GROUND), (420, 250), (430, GROUND)
        fx = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0]
        fy = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]
        rot = -u * math.pi * 1.5
        fp = dict(FOX_POSES["air"]); fp["eyes"] = "wide"; fp["mouth"] = "open"
        hipx, hipy = fx, fy - 205
        tip = (hipx + -math.sin(rot) * 205, hipy + math.cos(rot) * 205)
    else:                             # slammed
        fx, fy, rot = 430, GROUND, -math.pi / 2
        fp = dict(FOX_POSES["crouch"]); fp["eyes"] = "closed"; fp["mouth"] = "grit"
        r = ease_out(clamp((t - 0.9) / 0.25))
        tip = lerp2((fx + 200, fy - 40), mouth, r)
    fp["rot"] = rot if t < 0.9 else -1.45

    def actors(LL):
        if t >= 0.9:
            bs.draw_crack(LL, 470, GROUND + 10, (t - 0.9) / 0.35, seed=8)
        dtip = LL.m.user_to_device(*tip)
        draw_fox(LL, fx, fy - (20 if t >= 0.9 else 0), fp, T, facing=1)
        draw_frog(LL, gx, GROUND, gp, T, facing=-1, tongue=(dtip, 1.0) if t < 1.15 else None)
        if t >= 0.9:
            ink_splatter(LL, 470, GROUND - 30, (t - 0.9) / 0.2, seed=31, scale=1.4)
            dust(LL, 470, GROUND, (t - 0.9) / 0.8, n=14, spread=380, seed=4)
    world_scene(L, T, cam, actors)
    if 0.9 <= t < 0.98:
        flash(L, 0.85)
    if t > 1.15:
        caption(L, "TOO SLOW.", 760, 760, 70, p=(t - 1.15) / 0.12, fill=ZAPFILL, extra=INK)


hit(bt(60) + 0.9, "fox", 32)


def n_foxfire(L, t, T):
    cam = dict(cx=330, cy=lerp(1220, 1150, t / BAR), zoom=lerp(1.5, 1.8, ease_io(t / BAR)))
    rise = smooth(t / 0.45)
    fp = interp_pose(FOX_POSES["crouch"] | {"eyes": "closed"}, FOX_POSES["low"] | {"eyes": "narrow", "mouth": "grit"},
                     rise)
    k = clamp((t - 0.75) / 0.25)

    def actors(LL):
        if k > 0:
            aura_fire(LL, 330, GROUND, 230, 520, T, k, seed=5)
        draw_fox(LL, 330, GROUND, fp, T, facing=1)
        if k > 0:
            for i in range(8):  # steam where rain hits the aura
                ph = (T * 0.9 + i * 0.13) % 1
                LL.m.arc(330 + math.sin(i * 2.1) * 200, GROUND - 300 - ph * 600, 30 + ph * 40, 0, 6.29)
                LL.m.set_source_rgba(*PAPER, 0.35 * (1 - ph) * k); LL.m.fill()
    world_scene(L, T, cam, actors)
    if 0.75 <= t < 0.85:
        flash(L, 0.6, hexc("ffd08a"))
    big_text(L, "FOX FIRE", 520, 170, t - 0.85, FIREFILL, extra=INK)


def n_iaido(L, t, T):
    cam = add_shake(dict(cx=580, cy=1180, zoom=1.1), shake(t, 1.15, 50, 0.6))
    dash0, dash1, burst = 0.35, 0.45, 1.15
    gx = 760
    gp = dict(FROG_POSES["idle"]); gp["eyes"] = "narrow"
    if t > burst:
        q = t - burst
        gp = dict(FROG_POSES["land"]); gp["eyes"] = "dizzy"; gp["mouth"] = "open"; gp["rot"] = -0.35 * ease_out(q / 0.3)
        gx = 760 - 160 * ease_out(q / 0.4)
    if t < dash0:
        fp = dict(FOX_POSES["low"]); fx = 250
    else:
        fp = dict(FOX_POSES["slash"]); fp["grip"] = (130, 40); fp["sword"] = 0.05; fx = 1040
        if t > burst + 0.2:
            fp = interp_pose(fp, FOX_POSES["sheathe"] | {"eyes": "closed", "mouth": "smirk"}, smooth((t - burst - 0.2) / 0.3))

    def actors(LL):
        draw_frog(LL, gx, GROUND, gp, T, facing=-1)
        draw_fox(LL, fx, GROUND, fp, T, facing=1)
        if t >= dash0:
            q = clamp((t - dash0) / 0.6)
            a = 1 - q
            pts = [(220 + i * 70, GROUND - 330 + math.sin(i * 0.9) * 6) for i in range(13)]
            brush_line(LL.m, pts, 70 * a + 8, hexc("ff4a12"), a, seed=5, taper=False)
            poly(LL.g, pts, close=False); LL.g.set_source_rgba(*hexc("ff6a1a"), a); LL.g.set_line_width(80 * a + 10)
            LL.g.stroke()
            flames_along(LL, pts[::2], T, 7, 0.8 * a + 0.2, a)
        if dash1 < t < burst + 0.15:
            # delayed cut lines appear on the frog
            q = clamp((t - 0.8) / 0.3)
            for (a0, a1) in (((gx - 160, GROUND - 480), (gx + 140, GROUND - 120)),
                             ((gx + 150, GROUND - 470), (gx - 150, GROUND - 130)),
                             ((gx - 190, GROUND - 300), (gx + 190, GROUND - 310))):
                b = lerp2(a0, a1, q)
                for c, w, col in ((LL.g, 24, hexc("ff6a1a")), (LL.m, 8, hexc("fff2a8"))):
                    c.move_to(*a0); c.line_to(*b); c.set_line_width(w); c.set_source_rgba(*col, 1); c.stroke()
        if t >= burst:
            ink_splatter(LL, 760, GROUND - 300, (t - burst) / 0.2, seed=44, scale=1.5)
            Sparks(760, GROUND - 300, burst, n=60, col=hexc("ffb21a"), speed=1600, seed=3).draw(LL, t)
            flames_along(LL, [(760 + math.cos(i) * 120, GROUND - 300 + math.sin(i) * 120) for i in range(8)], T, 2,
                         1.2 * clamp(1 - (t - burst) / 0.5), clamp(1 - (t - burst) / 0.5))
    world_scene(L, T, cam, actors)
    if dash0 <= t < dash1:
        flash(L, 1.0, INK)
        L.m.save(); L.m.identity_matrix(); L.m.scale(SS, SS)
        L.m.rectangle(0, 900, W, 30); L.m.set_source_rgb(*hexc("ff4a12")); L.m.fill(); L.m.restore()
    if burst <= t < burst + 0.08:
        flash(L, 0.9, hexc("fff2c8"))
    if t > burst:
        big_text(L, "CRITICAL!", 640, 130, t - burst, FIREFILL, extra=INK)


hit(bt(68) + 1.15, "frog", 24)


def n_storm(L, t, T):
    strike = 0.4
    cam = add_shake(dict(cx=700, cy=lerp(1150, 1100, t / BAR), zoom=1.35), shake(t, strike, 40, 0.5))
    gp = dict(FROG_POSES["overhead"]); gp["grip"] = (20, -150); gp["sword"] = -1.57; gp["fF"] = (70, 0)
    gp["fB"] = (-75, 0); gp["eyes"] = "narrow" if t < strike else "wide"; gp["mouth"] = "grin"
    k = clamp((t - strike) / 0.2)
    tip = grip_point("frog", gp, 760, GROUND, 1.15, -1, along=34 + 255)

    def actors(LL):
        if k > 0:
            aura_zap(LL, 760, GROUND - 260, 230, 300, T, k, seed=3)
        draw_frog(LL, 760, GROUND, gp, T, facing=-1)
        if strike <= t < strike + 0.3:
            zap(LL, (tip[0] + 60, tip[1] - 1600), tip, T, 5, col=(1, 1, 1), width=2.5)
        if k > 0:
            for i in range(3):
                zap(LL, tip, (tip[0] + math.cos(T * 5 + i * 2) * 160, tip[1] + 60 + math.sin(T * 7 + i) * 120),
                    T, 40 + i, width=0.8)
    world_scene(L, T, cam, actors, lightning=1 - clamp((t - strike) / 0.3) if t >= strike else 0)
    if strike <= t < strike + 0.07:
        flash(L, 0.9)
    big_text(L, "THUNDER CROAK", 520, 96, t - 0.55, ZAPFILL, extra=INK)


def n_aerial(variant):
    def f(L, t, T):
        speedline_bg(L, T, hexc("3a3f46") if variant == 0 else hexc("8a2a1a"), seed=60 + variant,
                     center=(540, 900))
        cx, cy = 540, 900
        if variant == 0:
            fx, fy, gx, gy = 330, 1250 - t * 120, 760, 1260 - t * 120
            fp = dict(FOX_POSES["air"]); fp["grip"] = (100, -20); fp["sword"] = -0.5
            gp = dict(FROG_POSES["tuck"]); gp["grip"] = (100, -30); gp["sword"] = -0.5
            draw_frog(L, gx, gy, gp, T, s=1.35, facing=-1)
            draw_fox(L, fx, fy, fp, T, s=1.25, facing=1)
            if t > 0.25:
                ink_splatter(L, cx, cy - 20, (t - 0.25) / 0.15, seed=71, scale=0.9)
                Sparks(cx, cy - 20, 0.25, n=40, col=hexc("ffb21a"), speed=1300, seed=4, direction=math.pi,
                       spread=2).draw(L, t)
                Sparks(cx, cy - 20, 0.25, n=40, col=hexc("9dff3a"), speed=1300, seed=5, direction=0, spread=2).draw(L, t)
                if t < 0.32:
                    flash(L, 0.5)
        else:
            gp = keyed([(0, FROG_POSES["overhead"]), (0.3, FROG_POSES["chop"])], t)
            gp["fF"] = (50, -40); gp["fB"] = (-50, -20)
            draw_frog(L, 700, 1450, gp, T, s=2.0, facing=-1)
            if t > 0.25:
                slash_arc(L, 520, 950, 420, -2.4, lerp(-2.4, 0.9, clamp((t - 0.25) / 0.15)), FROG["blade"],
                          width=120, alpha=1 - clamp((t - 0.55) / 0.3))
                for i in range(4):
                    zap(L, (520 + math.cos(-2.4 + i) * 420, 950 + math.sin(-2.4 + i) * 420),
                        (520 + math.cos(-2.0 + i) * 380, 950 + math.sin(-2.0 + i) * 380), T, 80 + i)
    return f


def n_beam(L, t, T):
    """Fire vs lightning beam struggle in front of the sun."""
    m = L.m
    cam_sh = shake(t, 0, 22, 99)
    L.save(); L.translate(cam_sh[0] + math.sin(T * 61) * 8, cam_sh[1] + math.cos(T * 47) * 8)
    push = math.sin(t * 9) * 45 + (ease_in(clamp((t - 1.1) / 0.6), 2) * 180)
    px, py = 540 + push, 820
    # split backgrounds
    m.save(); m.rectangle(-200, -200, px + 200, H + 400); m.clip()
    speedline_bg(L, T, hexc("e8501e"), center=(px, py), seed=91)
    m.restore()
    m.save(); m.rectangle(px, -200, W + 400, H + 400); m.clip()
    speedline_bg(L, T + 0.2, hexc("3f8a3a"), center=(px, py), seed=92)
    m.restore()
    draw_moon(L, px, py, 260)
    fp = dict(FOX_POSES["lock"]); fp["fF"] = (80, -40); fp["fB"] = (-110, -10); fp["grip"] = (110, 0); fp["sword"] = -0.35
    gp = dict(FROG_POSES["lock"]); gp["fF"] = (70, -40); gp["fB"] = (-100, -10); gp["grip"] = (105, 0); gp["sword"] = -0.35
    fx, fy, gx, gy = 120 + push * 0.3, 1330, 960 + push * 0.3, 1340
    aura_fire(L, fx + 60, fy - 40, 220, 560, T, 1.0, seed=8)
    aura_zap(L, gx - 60, fy - 300, 240, 320, T, 1.0, seed=9)
    draw_frog(L, gx, gy, gp, T, s=1.45, facing=-1)
    draw_fox(L, fx, fy, fp, T, s=1.3, facing=1)
    ftip = grip_point("fox", fp, fx, fy, 1.3, 1, along=34 + 270)
    gtip = grip_point("frog", gp, gx, gy, 1.45 * 1.0, -1, along=34 + 255)
    # beams
    for k in range(5):
        pts = []
        for i in range(13):
            u = i / 12
            x = lerp(ftip[0], px, u); y = lerp(ftip[1], py, u) + math.sin(u * 9 - T * 30 + k) * 18 * (1 - u * 0.5)
            pts.append((x, y))
        poly(L.g, pts, close=False); L.g.set_source_rgba(*hexc("ff5a12"), 0.9); L.g.set_line_width(60); L.g.stroke()
        poly(m, pts, close=False); m.set_source_rgba(*(hexc("ffb21a") if k % 2 else hexc("fff2a8")), 0.9)
        m.set_line_width(26 - k * 4); m.stroke()
    for k in range(4):
        zap(L, gtip, (px, py), T, 100 + k, width=1.4)
    starburst(m, px, py, 30, 220 + 30 * math.sin(T * 40), n=16, rot=T * 3, col=PAPER, seed=int(T * 30))
    starburst(L.g, px, py, 40, 300, n=16, rot=T * 3, col=(1, .9, .7), seed=int(T * 30))
    for i in range(6):
        Sparks(px, py, i * 0.28, n=20, col=hexc("ffb21a") if i % 2 else hexc("9dff3a"), speed=1400,
               seed=200 + i, life=0.5).draw(L, t)
        shockwave(L, px, py, (t - i * 0.28) / 0.5, INK, rmax=600, squash=1.0)
    L.restore()
    if t > 0.2:
        text_outlined(m, "!!!", 540, 1650, 110, fill=PAPERFILL, extra=RED, alpha=clamp((t - 0.2) / 0.1))


def n_explode(L, t, T):
    bs.midair_clash(L, T, 2.0, apart=clamp(t / (2 * B)))
    flash(L, 1.0 - clamp(t / 0.35))


def n_ko(L, t, T):
    scaled(bs.s18b_fall, 0.7, 0)(L, t, T)
    k = t - 0.62
    if k > 0:
        m = L.m
        sc = 1 + 2.5 * (1 - ease_out(clamp(k / 0.12)))
        m.save(); m.translate(540, 820); m.rotate(-0.1); m.scale(sc, sc)
        text_outlined(m, "K.O.", 0, 0, 330, fill=grad_fill(hexc("ffe8a0"), RED), extra=INK, lw=44)
        m.restore()
        if k < 0.1:
            flash(L, 0.8, RED)


hit(bt(122) + 0.62, "frog", 100)


def n_winner(L, t, T):
    cam = dict(cx=760, cy=lerp(400, 380, t / BAR), zoom=0.9)
    fp = dict(FOX_POSES["idle"]); fp["fF"] = (10, 0); fp["fB"] = (-10, 0); fp["eyes"] = "narrow"
    fp["mouth"] = "smirk"; fp["blade"] = 0.0; fp["grip"] = (13, 125); fp["sword"] = 2.75; fp["arms"] = "one"
    fp["free"] = (40, 110)
    world_scene(L, T, cam, lambda LL: draw_fox(LL, 985, 380, fp, T, facing=-1, scarf_len=0.7))
    big_text(L, "KAEN WINS", 330, 140, t, FIREFILL, extra=INK)
    if t > 0.5:
        text_outlined(L.m, "FLAWLESS? NOT EVEN CLOSE.", W / 2, 470, 44, fill=PAPER, extra=RED,
                      alpha=clamp((t - 0.5) / 0.1), tracking=0.05)


def owl(L, x, y, s, T, eyes=1.0):
    """Mysterious challenger: a huge horned-owl ninja silhouette with a cape and glowing eyes."""
    m = L.m
    m.save(); m.translate(x, y); m.scale(s, s)
    cape, _ = ribbon_pts((0, -260), math.pi * 0.62, 420, T, 300, amp=0.08, speed=5, taper=1.3)
    smooth_path(m, cape); m.set_source_rgb(*INK); m.fill()
    pts = [(-120, 0), (-150, -160), (-130, -300), (-150, -420), (-100, -380), (-60, -400), (0, -410), (60, -400),
           (100, -380), (150, -420), (130, -300), (150, -160), (120, 0)]
    smooth_path(m, pts); m.set_source_rgb(*INK); m.fill()
    m.move_to(-60, -260); m.line_to(260, -560); m.set_line_width(14); m.set_source_rgb(*INK); m.stroke()  # katana
    m.restore()
    for ex in (-48, 48):
        for c, r, col, a in ((L.g, 40, hexc("9fd8ff"), 1.0), (L.m, 22, (1, 1, 1), 1.0)):
            ellipse(c, x + ex * s, y - 320 * s, r * s, r * s * 0.8); c.set_source_rgba(*col, a * eyes); c.fill()
        flat(m, lambda c, ex=ex: ellipse(c, x + ex * s, y - 320 * s, 5 * s, 16 * s), INK, alpha=eyes)


def n_challenger(L, t, T):
    m = L.m
    if t < 1.0:
        cam = dict(cx=760, cy=700, zoom=0.85)
        bolt = 0.3
        lt = 1 - clamp((t - bolt) / 0.4) if t > bolt else 0
        fp = dict(FOX_POSES["idle"]); fp["eyes"] = "wide"; fp["blade"] = 0.0; fp["grip"] = (13, 125)
        fp["sword"] = 2.75; fp["arms"] = "one"; fp["head"] = -0.4

        def actors(LL):
            draw_fox(LL, 520, GROUND, fp, T, facing=1, scarf_len=0.7)
            owl(LL, 985, 390, 0.75, T, eyes=1.0)
        world_scene(L, T, cam, actors, lightning=lt)
        m.rectangle(0, 0, W, H); m.set_source_rgba(*INK, 0.45 * (1 - lt)); m.fill()
        if bolt <= t < bolt + 0.25:
            L.save(); apply_cam(L, cam, 0.12); lightning_bolt(L, 700, -400, 9, a=1 - (t - bolt) / 0.25); L.restore()
        return
    if t < 2.4:
        k = t - 1.0
        m.rectangle(0, 0, W, H); m.set_source_rgb(*INK); m.fill()
        rain(L, T, 0.7)
        owl(L, 540, 1500 + 1200, 4.2 + k * 0.3, T)
        caption(L, "A NEW CHALLENGER APPROACHES", W / 2, 1380, 54, p=(k - 0.2) / 0.7, typed=True, fill=PAPER,
                extra=RED)
        return
    k = t - 2.4
    speedline_bg(L, T, RED, seed=99)
    owl(L, 540, 1900, 3.0, T)
    big_text(L, "PART 2?", 640, 200, k, PAPERFILL, extra=INK)
    if k > 0.4:
        pulse = 1 + 0.05 * math.sin(T * 9)
        m.save(); m.translate(W / 2, 880); m.scale(pulse, pulse)
        text_outlined(m, "FOLLOW SO YOU DON'T MISS IT", 0, 0, 56, fill=PAPER, extra=INK, tracking=0.03,
                      alpha=clamp((k - 0.4) / 0.1))
        m.restore()


# ------------------------------------------------------------------ timeline (beats)
def seg(b0, b1, fn):
    return (bt(b0), bt(b1), fn)


SHOTS = [
    seg(0, 4, n_hook),
    seg(4, 12, scaled(bs.s02_tilt, 3.0 / (8 * B))),
    seg(12, 16, scaled(bs.s03_split, 1.6)),
    seg(16, 20, scaled(bs.s04_title, 1.0)),
    seg(20, 21, scaled(bs.s05b_hand, 1.2, 0.3)),
    seg(21, 22, scaled(bs.s05c_throat, 1.0)),
    seg(22, 24, n_round),
    seg(24, 28, n_fight),
    # DROP
    seg(28, 29, scaled(bs.s06a_dash, 1.0, 0.57)),
    seg(29, 32, scaled(bs.s06b_impact, 1.5 / (3 * B))),
    seg(32, 36, scaled(bs.s07_lock, 3.0 / BAR)),
    seg(36, 37, n_exchange("a", 0)), seg(37, 38, n_exchange("b", 0)), seg(38, 39, n_exchange("c", 0)),
    seg(39, 40, n_exchange("d", 0)), seg(40, 41, n_exchange("a", 1)), seg(41, 42, n_tongue_whip),
    seg(42, 43, n_exchange("c", 2)), seg(43, 44, n_exchange("b", 3)),
    seg(44, 48, n_flurry),
    seg(48, 50, scaled(bs.s09a_leap, 1.2 / (2 * B))),
    seg(50, 52, scaled(bs.s09b_descend, 1.0 / (2 * B))),
    seg(52, 56, scaled(bs.s09c_crack, 0.88)),
    seg(56, 60, scaled(bs.s10a_rain, 0.64)),
    seg(60, 64, n_tongue_slam),
    seg(64, 68, n_foxfire),
    seg(68, 72, n_iaido),
    seg(72, 76, scaled(bs.s12a_wallrun, 2.0 / BAR)),
    seg(76, 80, scaled(bs.s12b_split, 2.0 / BAR)),
    seg(80, 84, scaled(bs.s12c_antenna, 2.5 / BAR)),
    seg(84, 88, n_storm),
    seg(88, 90, n_aerial(0)), seg(90, 92, n_aerial(1)),
    seg(92, 96, scaled(bs.s14_eyes, 2.0 / BAR)),
    seg(96, 100, scaled(bs.s15_charge, 2.0 / BAR)),
    seg(100, 104, scaled(bs.s16_clash, 1.0)),
    seg(104, 108, n_beam),
    seg(108, 112, n_explode),
    seg(112, 118, scaled(bs.s17_backtoback, 1.0)),
    seg(118, 122, scaled(bs.s18a_snap, 1.3 / BAR)),
    seg(122, 126, n_ko),
    seg(126, 130, n_winner),
    (bt(130), 60.0, n_challenger),
]

# remaining hits for the HUD
for b, who, d in ((29.1, "frog", 5), (36.5, "frog", 4), (37.5, "fox", 3), (38.6, "frog", 5), (39.5, "fox", 5),
                  (40.6, "frog", 4), (41.5, "fox", 4), (42.6, "frog", 4), (51.6, "fox", 6), (52.2, "fox", 4),
                  (88.6, "fox", 6), (90.6, "fox", 8), (101.1, "frog", 6), (101.1, "fox", 6), (108.0, "frog", 20),
                  (108.0, "fox", 10)):
    hit(bt(b), who, d)
HITS.sort()
IMPACTS = sorted(set([bt(29) + 4 / FPS, bt(52) + 0.05, bt(60) + 0.9, bt(68) + 1.15, bt(84) + 0.4, bt(100) + 0.45,
                      bt(108), bt(122) + 0.62, bt(28), bt(24) + 2 * B, bt(16) + 0.12, bt(16) + 0.42, 0.0, bt(2)] +
                     [h[0] for h in HITS if h[2] >= 4]))


def hp(who, T):
    v = 100.0
    for t, w, d in HITS:
        if t <= T and w == who:
            v -= d
    if who == "frog" and T >= bt(122) + 0.62:
        return 0.0
    return max(v, 0.0 if who == "frog" else 8.0)


# ------------------------------------------------------------------ HUD + post
_HUD = {}


def draw_hud(T, img):
    if not (DROP - 0.4 <= T < bt(126)):
        return img
    if "s" not in _HUD:
        _HUD["s"] = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, 420)
    s = _HUD["s"]
    c = cairo.Context(s)
    c.set_operator(cairo.OPERATOR_CLEAR); c.paint(); c.set_operator(cairo.OPERATOR_OVER)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    slide = ease_out(clamp((T - (DROP - 0.4)) / 0.35))
    y0 = 250 - (1 - slide) * 200
    bw, bh = 400, 40
    for who, side in (("fox", -1), ("frog", 1)):
        v = hp(who, T) / 100
        lag = hp(who, T - 0.45) / 100
        x_in = W / 2 - 70 if side < 0 else W / 2 + 70
        x_out = x_in + side * bw

        def bar(cc, frac):
            xa = x_in; xb = x_in + side * bw * frac
            cc.move_to(xa, y0); cc.line_to(xb, y0); cc.line_to(xb + side * 14, y0 + bh); cc.line_to(xa + side * 14, y0 + bh)
            cc.close_path()
        bar(c, 1.0); c.set_source_rgba(*INK, 0.85); c.fill()
        bar(c, max(lag, v)); c.set_source_rgb(*PAPER); c.fill()
        col1, col2 = (hexc("ffd04a"), hexc("ff4a12")) if who == "fox" else (hexc("e8ff8a"), hexc("3fae2a"))
        if v < 0.3:
            col1, col2 = hexc("ff8a6a"), RED
        gr = cairo.LinearGradient(0, y0, 0, y0 + bh)
        gr.add_color_stop_rgb(0, *col1); gr.add_color_stop_rgb(1, *col2)
        if v > 0:
            bar(c, v); c.set_source(gr); c.fill()
        bar(c, 1.0); c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
        c.select_font_face(FONT, cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(40)
        name = "KAEN" if who == "fox" else "GEKKO"
        e = c.text_extents(name)
        tx = x_out - (0 if side < 0 else e.width) + (side * -10)
        tx = x_out + 10 if side < 0 else x_out - e.width - 10
        c.move_to(tx, y0 + bh + 48); c.text_path(name)
        c.set_source_rgb(*INK); c.set_line_width(8); c.stroke_preserve(); c.set_source_rgb(*PAPER); c.fill()
    # timer
    c.arc(W / 2, y0 + 20, 58, 0, 6.29); c.set_source_rgb(*INK); c.fill_preserve()
    c.set_source_rgb(*RED); c.set_line_width(6); c.stroke()
    num = str(max(0, int(math.ceil(DUR - T))))
    c.set_font_size(62); e = c.text_extents(num)
    c.move_to(W / 2 - e.width / 2 - e.x_bearing, y0 + 20 + e.height / 2); c.text_path(num)
    c.set_source_rgb(*PAPER); c.fill()
    s.flush()
    a = np.ndarray((420, W, 4), np.uint8, s.get_data()).astype(np.float32)
    al = a[:, :, 3:4] / 255
    img[:420] = img[:420] * (1 - al) + a[:, :, [2, 1, 0]]
    return img


def post(T, img):
    k = 0.0
    for ti in IMPACTS:
        if 0 <= T - ti < 0.35:
            k = max(k, math.exp(-(T - ti) * 11))
    if k < 0.03:
        return img
    z = 1 + 0.06 * k
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    cw, chh = int(W / z), int(H / z)
    x0, y0 = (W - cw) // 2, (H - chh) // 2
    im = im.crop((x0, y0, x0 + cw, y0 + chh)).resize((W, H), Image.BILINEAR)
    out = np.asarray(im, np.float32).copy()
    d = int(14 * k)
    if d > 0:
        out[:, :, 0] = np.roll(out[:, :, 0], -d, axis=1)
        out[:, :, 2] = np.roll(out[:, :, 2], d, axis=1)
    return out


def render_frame(L, i):
    T = i / FPS
    CUR["T"] = T
    for a, b, fn in SHOTS:
        if a <= T < b or (fn is SHOTS[-1][2] and T >= a):
            L.reset()
            fn(L, T - a, T)
            img = L.finish(grade=lambda x: x)
            img = post(T, img.astype(np.float32))
            img = draw_hud(T, img)
            img = bs.grade(img)
            return np.clip(img, 0, 255).astype(np.uint8)
    raise ValueError(T)
