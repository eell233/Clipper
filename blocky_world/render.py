"""Frame renderer: draws a texel-resolution canvas around the camera, lights it,
then resamples to 1080x1920 with nearest-neighbour (hard pixel edges)."""
import math
import sys
import numpy as np
from tex import *
from world import *
from timeline import *

OW, OH = 1080, 1920
K = 2                          # canvas sub-pixels per texel
F32 = np.float32

STORY = None
G = {}


def R(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s], [s, c]])


# ------------------------------------------------------------------ sky / time of day
TOD_KEYS = [(0, 0.30), (12, 0.38), (26, 0.48), (38, 0.56), (45.5, 0.64), (46.3, 0.71), (50.4, 0.745),
            (52.4, 0.80), (53.0, 0.86), (54.6, 0.90), (58.3, 1.245), (T_END, 1.30)]
_kt = np.array([k[0] for k in TOD_KEYS])
_kv = np.array([k[1] for k in TOD_KEYS])


def tod_at(t):
    return float(np.interp(t, _kt, _kv))


PAL = [  # tod, top, bottom, ambient, stars
    (0.00, '#070b24', '#18204a', (0.30, 0.34, 0.52), 1.0),
    (0.20, '#141c48', '#3a3a70', (0.36, 0.38, 0.58), 0.8),
    (0.25, '#3d5aa8', '#f2a46e', (0.85, 0.72, 0.66), 0.15),
    (0.30, '#4b8ee6', '#cfe6ff', (1.00, 0.96, 0.90), 0.0),
    (0.50, '#3a88e6', '#aad8ff', (1.00, 1.00, 1.00), 0.0),
    (0.66, '#3e86e0', '#b8dcff', (1.00, 0.98, 0.94), 0.0),
    (0.72, '#4a70c8', '#ffc078', (1.00, 0.86, 0.68), 0.0),
    (0.76, '#3e3c8e', '#ff7a3a', (0.95, 0.68, 0.52), 0.1),
    (0.80, '#241a58', '#b0507e', (0.58, 0.47, 0.68), 0.55),
    (0.86, '#0a0e2c', '#1e2452', (0.32, 0.35, 0.54), 1.0),
    (1.00, '#070b24', '#18204a', (0.30, 0.34, 0.52), 1.0)]


def palette(tod):
    tod = tod % 1.0
    for i in range(len(PAL) - 1):
        a, b = PAL[i], PAL[i + 1]
        if a[0] <= tod <= b[0]:
            u = (tod - a[0]) / (b[0] - a[0])
            top = lerp(hexc(a[1]), hexc(b[1]), u)
            bot = lerp(hexc(a[2]), hexc(b[2]), u)
            amb = lerp(np.array(a[3]), np.array(b[3]), u)
            return top, bot, amb, lerp(a[4], b[4], u)
    return hexc(PAL[0][1]), hexc(PAL[0][2]), np.array(PAL[0][3]), 1.0


def cloud_progress(t):
    """Monotone 0..1 over the loop; faster during time-lapses. Clouds wrap exactly once."""
    def W(t):  # integral of speed weight
        w = t
        for (a, b, k) in ((12.0, 21.7, 3.0), (54.6, 58.3, 6.0)):
            w += k * min(max(t - a, 0), b - a)
        return w
    return W(t) / W(T_END)


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, ox, oy, wt, ht, camx, camy, s):
        self.ox, self.oy, self.wt, self.ht = ox, oy, wt, ht
        self.W, self.H = wt * K, ht * K
        self.rgb = np.zeros((self.H, self.W, 3), F32)
        self.L = np.zeros((self.H, self.W), F32)
        self.emit = np.zeros((self.H, self.W, 3), F32)
        self.camx, self.camy, self.s = camx, camy, s

    def s2w(self, X, Y):
        return self.camx + (X - 540) / self.s, self.camy + (Y - 960) / self.s


def blit(cv, spr, M, b, alpha=1.0, emit=False, lit=True, clip_y=None, gain=1.0):
    """Affine nearest-neighbour blit. M,b map sprite pixel coords -> world texels."""
    h, w = spr.shape[:2]
    corners = np.array([[0, 0], [w, 0], [0, h], [w, h]], float)
    wc = corners @ M.T + b
    u0 = int(math.floor((wc[:, 0].min() - cv.ox) * K)) - 1
    u1 = int(math.ceil((wc[:, 0].max() - cv.ox) * K)) + 1
    v0 = int(math.floor((wc[:, 1].min() - cv.oy) * K)) - 1
    v1 = int(math.ceil((wc[:, 1].max() - cv.oy) * K)) + 1
    u0, v0 = max(u0, 0), max(v0, 0)
    u1, v1 = min(u1, cv.W), min(v1, cv.H)
    if u1 <= u0 or v1 <= v0:
        return
    if abs(np.linalg.det(M)) < 1e-3:
        return
    try:
        Mi = np.linalg.inv(M)
    except np.linalg.LinAlgError:
        return
    wx = cv.ox + (np.arange(u0, u1) + 0.5) / K - b[0]
    wy = cv.oy + (np.arange(v0, v1) + 0.5) / K - b[1]
    sx = Mi[0, 0] * wx[None, :] + Mi[0, 1] * wy[:, None]
    sy = Mi[1, 0] * wx[None, :] + Mi[1, 1] * wy[:, None]
    ix = np.floor(sx).astype(np.int32)
    iy = np.floor(sy).astype(np.int32)
    valid = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    if not valid.any():
        return
    px = spr[np.clip(iy, 0, h - 1), np.clip(ix, 0, w - 1)]
    a = px[..., 3] * valid * alpha
    if clip_y is not None:
        a = a * ((wy[:, None] + b[1]) < clip_y)
    if emit:
        cv.emit[v0:v1, u0:u1] += px[..., :3] * (a * gain)[..., None]
        return
    reg = cv.rgb[v0:v1, u0:u1]
    reg += (px[..., :3] - reg) * a[..., None]
    if lit:
        Lr = cv.L[v0:v1, u0:u1]
        Lr += (1 - Lr) * a
    else:
        Lr = cv.L[v0:v1, u0:u1]
        Lr *= (1 - a)


def place(cv, spr, x, y, ax, ay, sx=1.0, sy=1.0, rot=0.0, **kw):
    """Put sprite anchor (ax,ay) at world texel (x,y), scaled and rotated about the anchor."""
    M = R(rot) @ np.diag([sx, sy])
    b = np.array([x, y]) - M @ np.array([ax, ay])
    blit(cv, spr, M, b, **kw)


def rect(cv, x, y, w, h, col, alpha=1.0, emit=False, lit=True):
    """Axis-aligned filled rect in world texels."""
    u0 = int(math.floor((x - cv.ox) * K))
    v0 = int(math.floor((y - cv.oy) * K))
    u1 = int(math.floor((x + w - cv.ox) * K))
    v1 = int(math.floor((y + h - cv.oy) * K))
    u1, v1 = max(u1, u0 + 1), max(v1, v0 + 1)
    u0, v0 = max(u0, 0), max(v0, 0)
    u1, v1 = min(u1, cv.W), min(v1, cv.H)
    if u1 <= u0 or v1 <= v0:
        return
    col = np.asarray(col, F32)
    if emit:
        cv.emit[v0:v1, u0:u1] += col * alpha
        return
    reg = cv.rgb[v0:v1, u0:u1]
    reg += (col - reg) * alpha
    if lit:
        cv.L[v0:v1, u0:u1] += (1 - cv.L[v0:v1, u0:u1]) * alpha


# ------------------------------------------------------------------ setup (once per process)
def setup():
    global STORY
    if STORY is not None:
        return
    STORY = Story().build()
    G['TEX'], G['LIPT'], G['CRACK'] = STORY.TEX, STORY.LIP, STORY.CRACK
    G['SPR'] = build_sprites()
    T = STORY.T
    mini = {}
    rng = np.random.default_rng(1)
    for typ, tx in T.items():
        top = None
        if typ == LOG:
            top = t_logtop(rng)
        elif typ == GRASS:
            top = np.repeat(G['LIPT'][GRASS], 6, axis=0)[:16]
        mini[typ] = mini_item(tx, top)
    G['MINI'] = mini
    G['SLIME'] = {}
    rng = np.random.default_rng(21)
    G['CLOUDS'] = [cloud_sprite(rng, int(rng.integers(14, 26)), int(rng.integers(4, 7))) for _ in range(7)]
    G['CLOUD_POS'] = [(rng.uniform(0, 1), rng.uniform(560, 1100)) for _ in range(7)]
    G['STARS'] = [(rng.uniform(0, 1080), rng.uniform(150, 1450), rng.integers(0, 4), rng.uniform(0, 6.28))
                  for _ in range(140)]
    G['CURSOR'] = WorldCursor(STORY.wt)
    G['LIGHT'] = {}
    bigs = {}
    S = G['SPR']
    # sun / moon sprites (texel units)
    sun = np.zeros((14, 14, 4), F32)
    sun[..., :3] = hexc('#ffd24a')
    sun[..., 3] = 1
    sun[2:12, 2:12, :3] = hexc('#fff4b0')
    sun[4:6, 4:6, :3] = 255
    G['SUN'] = sun
    moon = np.zeros((12, 12, 4), F32)
    moon[..., :3] = hexc('#e8ecf8')
    moon[..., 3] = 1
    for (y, x) in ((3, 3), (3, 4), (4, 3), (7, 7), (7, 8), (8, 7), (8, 8), (5, 9), (9, 3)):
        moon[y, x, :3] = hexc('#c0c6d8')
    moon[0, :, :3] = moon[:, 0, :3] = hexc('#f8faff')
    G['MOON'] = moon
    glow = np.zeros((1, 1, 4), F32)
    glow[...] = (255, 255, 255, 1)
    G['PX'] = glow


def slime_spr(look, blink):
    key = (int(round(look * 2)), bool(blink))
    if key not in G['SLIME']:
        G['SLIME'][key] = slime_sprite(key[0] / 2, key[1])
    return G['SLIME'][key]


def light_grid(g, n):
    L = G['LIGHT']
    if n not in L:
        if len(L) > 40:
            L.clear()
        L[n] = sky_light(g)
    return L[n]


# ------------------------------------------------------------------ drawing parts
def draw_sky(cv, t, tod):
    top, bot, amb, stars = palette(tod)
    s = cv.s
    hY = (41 * 16 - cv.camy) * s + 960
    anchor = min(hY, 1250)
    vs = np.arange(cv.H)
    Y = (cv.oy + (vs + 0.5) / K - cv.camy) * s + 960
    gq = np.clip((anchor - Y) / 1500, 0, 1)
    gq = np.floor(gq * 12) / 12
    col = bot[None, :] + (top - bot)[None, :] * gq[:, None]
    cv.rgb[:] = col[:, None, :]
    # stars
    if stars > 0.02:
        for (X, dy, kind, ph) in G['STARS']:
            Yp = anchor - dy - 60
            Xs = (X + tod * 300) % 1080
            tw = 0.6 + 0.4 * math.sin(t * 3 + ph)
            wx, wy = cv.s2w(Xs, Yp)
            a = stars * tw
            c = (255, 255, 235) if kind else (200, 220, 255)
            rect(cv, wx, wy, 1, 1, c, alpha=min(a, 1), lit=False)
            if kind == 3:
                for (ddx, ddy) in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    rect(cv, wx + ddx, wy + ddy, 1, 1, c, alpha=min(a * 0.5, 1), lit=False)
    # sun and moon
    for body, phase, spr in (('sun', tod - 0.25, G['SUN']), ('moon', tod - 0.75, G['MOON'])):
        ang = phase * TAU
        sn = math.sin(ang)
        if sn < -0.08:
            continue
        X = 560 - 360 * math.cos(ang)
        Yc = anchor - 1100 * math.copysign(abs(sn) ** 0.7, sn)
        wx, wy = cv.s2w(X, Yc)
        sz = 14 if body == 'sun' else 12
        if body == 'sun':
            warm = max(0.0, 1 - abs(sn) * 3)
            spr = spr.copy()
            spr[..., 1] *= (1 - 0.25 * warm)
            spr[..., 2] *= (1 - 0.6 * warm)
            for r, a in ((11, 0.10), (8, 0.16)):
                rect(cv, wx - r - 1, wy - r - 1, 2 * r + 2, 2 * r + 2, spr[7, 7, :3], alpha=a, lit=False)
        else:
            for r, a in ((10, 0.06), (8, 0.08)):
                rect(cv, wx - r, wy - r, 2 * r, 2 * r, (220, 230, 255), alpha=a, lit=False)
        place(cv, spr, wx, wy, sz / 2, sz / 2, lit=False)
    # clouds
    cp = cloud_progress(t)
    span = 1080 + 700
    night = 1 - min(1, amb.mean())
    ctint = np.clip(amb * 1.05, 0, 1) * 0.75 + 0.25 * (bot / 255)
    for i, cl in enumerate(G['CLOUDS']):
        base, dy = G['CLOUD_POS'][i]
        X = (base * span + cp * span * (1 + (i % 3)) - cv.camx * s * 0.06) % span - 350
        Yp = anchor - dy
        wx, wy = cv.s2w(X, Yp)
        c = cl.copy()
        c[..., :3] *= ctint[None, None, :]
        place(cv, c, wx, wy, 0, 0, sx=2.0, sy=2.0, lit=False, alpha=0.9 - 0.35 * night)
    # far hills, two parallax layers of chunky columns
    us = np.arange(cv.W)
    X = (cv.ox + (us + 0.5) / K - cv.camx) * s + 540
    for (par, base_h, amp, colr, mixk, seed) in ((0.18, 300, 200, (96, 128, 160), 0.45, 1.3),
                                                 (0.4, 140, 150, (74, 140, 96), 0.62, 4.1)):
        colw = 8 * s
        idx = np.floor((X + cv.camx * s * par) / colw)
        hh = base_h + amp * (0.5 + 0.3 * np.sin(idx * 0.37 + seed) + 0.2 * np.sin(idx * 0.11 + seed * 2))
        hh = np.floor(hh / (2 * s)) * (2 * s)
        topY = anchor + 90 - hh
        vtop = ((topY - 960) / s + cv.camy - cv.oy) * K
        mask = vs[:, None] >= vtop[None, :]
        c = (bot * (1 - mixk) + np.array(colr) * mixk) * np.clip(amb * 1.1, 0, 1)
        cv.rgb[mask] = c
    return amb


def draw_blocks(cv, g, t, hide):
    TEX, LIPT = G['TEX'], G['LIPT']
    tx = cv.ox + np.arange(cv.wt)
    ty = cv.oy + np.arange(cv.ht)
    bx, sxx = tx // 16, tx % 16
    by, syy = ty // 16, ty % 16
    bxc = np.clip(bx, 0, W - 1)
    byc = np.clip(by, 0, H - 1)
    b0, b1 = int(byc.min()), int(byc.max())
    c0, c1 = int(bxc.min()), int(bxc.max())
    win = g[max(b0 - 1, 0):b1 + 2, c0:c1 + 1].copy().astype(np.int32)
    roff = max(b0 - 1, 0)
    for (hx, hy) in hide:
        if c0 <= hx <= c1 and roff <= hy < roff + win.shape[0]:
            win[hy - roff, hx - c0] = AIR
    ri = byc - roff
    ci = bxc - c0
    rg = win[ri[:, None], ci[None, :]]
    rg[by < 0] = AIR
    rg[by >= H] = DEEP
    above = win[np.clip(ri - 1, 0, win.shape[0] - 1)[:, None], ci[None, :]]
    below = win[np.clip(ri + 1, 0, win.shape[0] - 1)[:, None], ci[None, :]]
    wf = int(t * 6) % WATER_FRAMES
    tmap = np.arange(N_TYPES + 2 * WATER_FRAMES)
    tmap[WATER] = N_TYPES + wf
    for k in (TORCH, SAPLING):
        tmap[k] = AIR
    ti = tmap[np.clip(rg, 0, N_TYPES - 1)]
    wtop = (rg == WATER) & (above != WATER) & ~np.isin(above, list(SOLID))
    ti = np.where(wtop, N_TYPES + WATER_FRAMES + wf, ti)
    fgc = TEX[ti, syy[:, None], sxx[None, :]]
    # lips: thin top face above exposed solid blocks
    lipable = np.isin(below, [GRASS, DIRT, STONE, LOG, PLANKS, SAND, COBBLE, ORE, ROOF, SANDSTONE,
                              DEEP, COAL, LEAVES])
    airish = np.isin(rg, [AIR, TORCH, SAPLING])
    lm = airish & lipable & (syy[:, None] >= 13)
    if lm.any():
        ly = np.clip(syy - 13, 0, 2)
        lipc = LIPT[np.clip(below, 0, N_TYPES - 1), ly[:, None], sxx[None, :]]
        fgc = np.where(lm[..., None], lipc, fgc)
    bgw = STORY.wt.bg[byc[:, None], bxc[None, :]]
    bgc = TEX[bgw, syy[:, None], sxx[None, :]].copy()
    bgc[..., :3] *= np.array([0.40, 0.41, 0.46], F32)
    bga = (bgw != 0).astype(F32)
    bga[by >= H] = 1
    # composite at texel res then expand
    rep = lambda a: np.repeat(np.repeat(a, K, axis=0), K, axis=1)
    fa = fgc[..., 3]
    sky = cv.rgb
    a_bg = rep(bga * (1 - np.where(fa > 0.99, 1, 0)))
    col = sky + (rep(bgc[..., :3]) - sky) * a_bg[..., None]
    fa_r = rep(fa)
    col = col + (rep(fgc[..., :3]) - col) * fa_r[..., None]
    cv.rgb[:] = col
    cv.L[:] = np.maximum(a_bg, fa_r)
    return rg, ti, syy, sxx


def tile_sprite(typ):
    return G['TEX'][typ]


def draw_tile(cv, typ, x, y, sx=1.0, sy=1.0, dx=0.0, dy=0.0, crack=None):
    spr = tile_sprite(typ)
    if crack is not None:
        spr = spr.copy()
        c = G['CRACK'][crack]
        a = c[..., 3:4]
        spr[..., :3] = spr[..., :3] * (1 - a) + c[..., :3] * a
    place(cv, spr, (x + 0.5) * 16 + dx, (y + 0.5) * 16 + dy, 8, 8, sx=sx, sy=sy)


def draw_hero(cv, d, alpha=1.0):
    S = G['SPR']
    face, sxs, sys_ = d['face'], d['sx'], d['sy']
    F = np.array([d['x'] * 16 + d.get('shake', 0) * 16 * math.sin(d['x'] * 999), d['y'] * 16])
    Sm = np.diag([face * sxs, sys_])
    sit = d['sit']
    hip = np.array([0.0, -8 + 7 * sit])
    Rl = R(d['lean'])

    def put(spr, P_, A, rot, upper=True):
        Rp = R(rot)
        if upper:
            M = Sm @ Rl @ Rp
            b = F + Sm @ (hip + Rl @ (np.array(P_) - Rp @ np.array(A) - hip))
        else:
            M = Sm @ Rp
            b = F + Sm @ (np.array(P_) - Rp @ np.array(A))
        blit(cv, spr, M, b, alpha=alpha)
        return M, b

    sh = (0.5, hip[1] - 9.5)
    put(S['leg_far'], (-0.5, hip[1]), (1.5, 0), -d['legF'], upper=False)
    put(S['arm_far'], (sh[0] - 1.0, sh[1]), (1.5, 1), -d['armF'])
    put(S['pack'], (-6.6, hip[1] - 10.5), (0, 0), 0)
    put(S['body'], (-3, hip[1] - 11), (0, 0), 0)
    put(S['leg'], (0.5, hip[1]), (1.5, 0), -d['legN'], upper=False)
    put(S['head_blink'] if d['blink'] else S['head'], (-4, hip[1] - 21), (0, 0), 0)
    ext = d['ext']
    armdir = R(-d['armN']) @ np.array([0.0, 1.0])
    pv = np.array(sh) + armdir * ext
    put(S['arm'], tuple(pv), (1.5, 1), -d['armN'])
    hand_local = pv + armdir * 9.0
    hand = F + Sm @ (hip + Rl @ (hand_local - hip))
    if d['hold'] is not None:
        draw_icon(cv, ('block', d['hold']), hand[0], hand[1], 0.0, 0.7, alpha)
    if d['rod']:
        rdir = R(-(d['armN'] + 55)) @ np.array([0.0, 1.0])
        tip_local = hand_local + rdir * 17
        tip = F + Sm @ (hip + Rl @ (tip_local - hip))
        n = 18
        for k in range(n):
            p = hand + (tip - hand) * k / n
            rect(cv, p[0] - 0.5, p[1] - 0.5, 1, 1, (122, 82, 48) if k < n - 2 else (240, 240, 240))
        return hand, tip
    return hand, None


def draw_icon(cv, kind, x, y, spin, scale, alpha=1.0):
    S = G['SPR']
    if kind[0] == 'block':
        typ = kind[1]
        if typ == TORCH:
            place(cv, S['torch'], x, y, 1, 4.5, sx=scale, sy=scale, alpha=alpha)
            place(cv, S['flames'][int(x) % 3], x, y - 4.5 * scale, 2, 5, sx=scale, sy=scale, emit=True)
            return
        if typ == SAPLING:
            place(cv, S['sapling'], x, y, 4, 4.5, sx=scale, sy=scale, alpha=alpha)
            return
        spr = G['MINI'].get(typ)
        if spr is None:
            return
    elif kind[0] == 'sapling':
        place(cv, S['sapling'], x, y, 4, 4.5, sx=scale * math.cos(spin), sy=scale, alpha=alpha)
        return
    else:
        return
    c = math.cos(spin)
    sp = spr if c >= 0 else spr * np.array([0.75, 0.75, 0.75, 1], F32)
    place(cv, sp, x, y, 4, 4, sx=scale * max(abs(c), 0.15), sy=scale, alpha=alpha)


def draw_pet(cv, d, alpha=1.0):
    S = G['SPR']
    spr = S['pet_blink'] if d['blink'] else S['pet']
    F = np.array([d['x'] * 16, d['y'] * 16])
    Sm = np.diag([d['face'] * d['sx'], d['sy']])
    c = np.array([0.0, -5.0])
    Rr = R(d['rot'] * d['face'])
    clip = d['clip'] * 16 if d['clip'] is not None else None

    def put(sp, P_):
        M = Sm @ Rr
        b = F + Sm @ (c + Rr @ (np.array(P_) - c))
        blit(cv, sp, M, b, alpha=alpha, clip_y=clip)
    ph = d['legph']
    for i, lx in enumerate((-5, -3, 1, 3)):
        lift = max(0.0, math.sin(ph + (0 if i in (0, 3) else math.pi))) * 1.2
        put(S['pet_leg'], (lx, -2 - lift))
    put(spr, (-8, -11))


def draw_slime(cv, d):
    spr = slime_spr(d['look'], d['blink'])
    place(cv, spr, d['x'] * 16, d['y'] * 16, 7, 13, sx=d['sx'], sy=d['sy'])


def draw_spark(cv, x, y, size, col, a=1.0):
    n = max(1, int(round(size)))
    c = np.array(col, F32) * a
    rect(cv, x - 1, y - 1, 2, 2, c * 1.0, emit=True)
    for k in range(1, n):
        f = 1 - k / n
        for (dx, dy) in ((k, 0), (-k, 0), (0, k), (0, -k)):
            rect(cv, x - 0.5 + dx, y - 0.5 + dy, 1, 1, c * f, emit=True)


def hsh(*v):
    h = 0
    for x in v:
        h = (h * 1000003 + int(x) * 7919 + 12345) & 0xFFFFFFFF
    return (h % 10007) / 10007.0


# ------------------------------------------------------------------ the frame
def render(i):
    setup()
    st = STORY
    t = i / FPS
    fx, fy, s = st.camera[i]
    camx = fx * 16 + 40 / s
    camy = fy * 16 + 60 / s
    ox = int(math.floor(camx - 540 / s)) - 2
    oy = int(math.floor(camy - 960 / s)) - 2
    wt = int(math.ceil(1080 / s)) + 5
    ht = int(math.ceil(1920 / s)) + 5
    cv = Canvas(ox, oy, wt, ht, camx, camy, s)
    tod = tod_at(t)
    g, n = G['CURSOR'].at(t)
    amb = draw_sky(cv, t, tod)

    # ---- animated cells (hidden from the tile pass, drawn as sprites)
    hide = []
    anims = []
    for (tp, x, y, typ) in st.places:
        if 0 <= t - tp < 0.24 and typ not in (TORCH, SAPLING):
            hide.append((x, y))
            u = (t - tp) / 0.24
            dy = -6 * (1 - min((t - tp) / 0.04, 1)) ** 2
            sc = 1 + 0.12 * math.exp(-u * 4) * math.cos(u * 10)
            if typ == LEAVES:
                sc = 0.3 + 0.7 * min(u * 3, 1) + 0.12 * math.exp(-u * 4) * math.sin(u * 9)
            anims.append((typ, x, y, sc, sc, 0, dy, None))
    for br in st.breaks:
        if br['t0'] <= t < br['t1']:
            hide.append((br['x'], br['y']))
            k = sum(1 for h_ in br['hits'] if h_ <= t)
            stage = min(9, int(10 * (t - br['t0']) / (br['t1'] - br['t0'])))
            lasthit = max([h_ for h_ in br['hits'] if h_ <= t], default=-9)
            pulse = 1 - 0.07 * math.exp(-(t - lasthit) * 25) if lasthit > 0 else 1
            anims.append((br['typ'], br['x'], br['y'], pulse, pulse, 0, 0, stage))
    for (tk, x, y, typ, amp) in st.wobbles:
        if 0 <= t - tk < 0.45:
            d = t - tk
            hide.append((x, y))
            e = math.exp(-d * 9)
            anims.append((typ, x, y, 1 + 0.1 * e * amp, 1 - 0.08 * e * amp, 2.5 * amp * e * math.sin(d * 70),
                          -3 * amp * e, None))
    for fl in st.falls:
        if fl['t0'] <= t < fl['t1']:
            u = (t - fl['t0']) / (fl['t1'] - fl['t0'])
            for (x, y, typ) in fl['cells']:
                anims.append((typ, x, y, 1, 1, 0, fl['dy'] * u * u * 16, None))

    rg, ti, syy, sxx = draw_blocks(cv, g, t, hide)
    for (typ, x, y, scx, scy, dx, dy, crack) in anims:
        draw_tile(cv, typ, x, y, scx, scy, dx, dy, crack)

    # ---- sprite blocks: torches and saplings
    S = G['SPR']
    lights = []
    bx0, bx1 = max(ox // 16 - 1, 0), min((ox + wt) // 16 + 2, W)
    by0, by1 = max(oy // 16 - 1, 0), min((oy + ht) // 16 + 2, H)
    sub = g[by0:by1, bx0:bx1]
    for (yy, xx) in zip(*np.where(sub == TORCH)):
        x, y = xx + bx0, yy + by0
        tp = st.torch_t.get((x, y), -9)
        pop = 1 + 0.5 * math.exp(-(t - tp) * 12) if t - tp < 0.4 else 1.0
        cx, base = (x + 0.5) * 16, (y + 1) * 16
        place(cv, S['torch'], cx, base, 1, 9, sx=pop, sy=pop)
        fr = S['flames'][int(t * 11 + x * 3) % 3]
        place(cv, fr, cx, base - 9 * pop + 1, 2, 5, sx=pop, sy=pop, emit=True, gain=1.0)
        inten = smooth((t - tp) / 0.35) if tp > 0 else 1.0
        fl = 1 + 0.05 * math.sin(t * 17 + x) + 0.03 * math.sin(t * 31 + y)
        lights.append((cx, base - 11, 5.5 * 16 * fl, inten))
    for (yy, xx) in zip(*np.where(sub == SAPLING)):
        x, y = xx + bx0, yy + by0
        sc = 1.6
        tp = next((p[0] for p in st.places if p[1] == x and p[2] == y and p[3] == SAPLING), -9)
        if 0 <= t - tp < 0.3:
            sc *= 1 + 0.3 * math.exp(-(t - tp) * 10) * math.cos((t - tp) * 20)
        if st.sapgrow and st.sapgrow[0] <= t:
            sc *= 1 + 0.7 * smooth((t - st.sapgrow[0]) / (st.sapgrow[1] - st.sapgrow[0]))
        sway = 3 * math.sin(t * 2.2)
        place(cv, S['sapling'], (x + 0.5) * 16, (y + 1) * 16, 4, 9, sx=sc, sy=sc, rot=sway)

    # ---- items
    for it in st.items:
        if it['t0'] <= t < it['t1']:
            x, y, spin, sc = it['pos'](t)
            draw_icon(cv, it['kind'], x * 16, y * 16, spin, sc)

    # ---- characters
    pd = st.pet(t)
    sd = st.slime(t)
    hd = st.hero(t)
    if pd.get('ghost') or hd.get('ghost'):
        for lag, a in ((0.12, 0.16), (0.06, 0.32)):
            if hd.get('ghost'):
                draw_hero(cv, st.hero(t - lag), alpha=a)
            if pd.get('ghost'):
                draw_pet(cv, st.pet(t - lag), alpha=a)
    draw_pet(cv, pd)
    if sd is not None:
        draw_slime(cv, sd)
    hand, tip = draw_hero(cv, hd)

    # ---- fishing: bobber, line, fish
    bb = st.bobber
    if tip is not None and bb is not None:
        tl, tc = bb['t_land'], bb['t_cast']
        fish = st.fish
        if t < tc:
            bp = tip + np.array([0, 6])
        elif t < tl:
            u = (t - tc) / (tl - tc)
            p0 = tip
            p1 = np.array([bb['x'] * 16, bb['y'] * 16])
            bp = p0 + (p1 - p0) * u + np.array([0, -40 * 4 * u * (1 - u)])
        elif t < fish['t0']:
            yy = bb['y'] + 0.03 * math.sin(TAU * 1.2 * t)
            for tn in bb['nibbles']:
                yy += 0.13 * math.exp(-((t - tn) / 0.07) ** 2)
            yy += 0.35 * smooth((t - (bb['bite'] - 0.08)) / 0.08) if t > bb['bite'] - 0.08 else 0
            bp = np.array([bb['x'] * 16, yy * 16])
        elif t < fish['t1']:
            u = (t - fish['t0']) / (fish['t1'] - fish['t0'])
            bp = None
        else:
            bp = tip + np.array([0, 8])
        fpos = None
        if fish['t0'] <= t < fish['t1'] + 0.12:
            u = min((t - fish['t0']) / (fish['t1'] - fish['t0']), 1.0)
            fx_ = lerp(fish['x0'], fish['x1'], u)
            fy_ = lerp(fish['y0'], fish['y1'], u) - 1.6 * 4 * u * (1 - u)
            sc = 1.0 if t < fish['t1'] else 1 - (t - fish['t1']) / 0.12
            fpos = np.array([fx_ * 16, fy_ * 16])
            place(cv, S['fish'], fpos[0], fpos[1], 5, 2.5, sx=1.4 * sc, sy=1.4 * sc, rot=-u * 540)
            if bp is None:
                bp = fpos
        if bp is not None:
            n = 26
            sag = 10 if t > tl else 2
            for k in range(1, n):
                u = k / n
                p = tip + (bp - tip) * u + np.array([0, sag * 4 * u * (1 - u)])
                rect(cv, p[0] - 0.5, p[1] - 0.5, 1, 1, (235, 235, 235), alpha=0.8)
            if fpos is None or not (fish['t0'] <= t < fish['t1']):
                clipy = (41.22 * 16) if t >= tl else None
                place(cv, S['bobber'], bp[0], bp[1], 1.5, 2, clip_y=clipy)

    # ---- particles
    P = st.parts
    if len(P):
        dt = t - P[:, 0]
        al = (dt >= 0) & (dt < P[:, 1])
        for row, d in zip(P[al], dt[al]):
            t0, life, x0, y0, vx, vy, gg, flo, sz, r, gcol, b, kind = row
            if gg > 0:
                disc = vy * vy + 2 * gg * (flo - y0)
                tl_ = (-vy + math.sqrt(max(disc, 0))) / gg if disc > 0 else 1e9
                if d > tl_ and flo > y0 - 1:
                    x, y = x0 + vx * tl_, flo
                else:
                    x, y = x0 + vx * d, y0 + vy * d + 0.5 * gg * d * d
            else:
                x, y = x0 + vx * d, y0 + vy * d + 0.5 * gg * d * d
            u = d / life
            col = (r, gcol, b)
            szz = sz * (1 - max(0, (u - 0.7) / 0.3) * 0.8)
            if kind == 2:
                szz = sz * (1 + u)
                rect(cv, x * 16 - szz / 2, y * 16 - szz / 2, szz, szz, col, alpha=0.75 * (1 - u))
            elif kind == 1:
                rect(cv, x * 16 - szz / 2, y * 16 - szz / 2, szz, szz, col, emit=True)
            else:
                rect(cv, x * 16 - szz / 2, y * 16 - szz / 2, szz, szz, col, alpha=0.95 if kind == 3 else 1.0)

    # ripples
    for (tr, x, y) in st.ripples:
        d = t - tr
        if 0 <= d < 0.8:
            u = d / 0.8
            r_ = 3 + 20 * u
            for sgn in (-1, 1):
                rect(cv, x * 16 + sgn * r_ - 2, y * 16, 4, 1, (210, 235, 255), alpha=0.9 * (1 - u))

    # ---- lighting
    SL = light_grid(g, n)
    txs = (ox + np.arange(wt) + 0.5) / 16 - 0.5
    tys = (oy + np.arange(ht) + 0.5) / 16 - 0.5
    ix0 = np.clip(np.floor(txs).astype(int), 0, W - 1)
    ix1 = np.clip(ix0 + 1, 0, W - 1)
    wx_ = np.clip(txs - np.floor(txs), 0, 1)
    iy0 = np.clip(np.floor(tys).astype(int), 0, H - 1)
    iy1 = np.clip(iy0 + 1, 0, H - 1)
    wy_ = np.clip(tys - np.floor(tys), 0, 1)
    A = SL[iy0][:, ix0] * (1 - wx_) + SL[iy0][:, ix1] * wx_
    B = SL[iy1][:, ix0] * (1 - wx_) + SL[iy1][:, ix1] * wx_
    sl = A * (1 - wy_[:, None]) + B * wy_[:, None]
    sl = np.round(sl * 14) / 14
    TL = np.zeros((ht, wt), F32)
    TX = ox + np.arange(wt) + 0.5
    TY = oy + np.arange(ht) + 0.5
    for (lx, ly, rad, inten) in lights:
        if lx < ox - rad or lx > ox + wt + rad or ly < oy - rad or ly > oy + ht + rad:
            continue
        d = np.sqrt((TX[None, :] - lx) ** 2 + (TY[:, None] - ly) ** 2)
        lev = np.clip(1 - d / rad, 0, 1)
        lev = np.ceil(lev * 6) / 6 * inten
        TL = np.maximum(TL, lev)
    warm = np.array([1.0, 0.70, 0.38], F32)
    solid = G['TEX'][ti, syy[:, None], sxx[None, :]][..., 3] > 0.99
    TL = TL * np.where(solid, 0.55, 1.0)
    day = float(amb.mean())
    tw = 1.15 * (1 - 0.65 * day * float(sl.mean() > 0.5))
    light = amb[None, None, :].astype(F32) * sl[..., None] + warm * TL[..., None] * tw * (1 - 0.6 * sl[..., None] * day)
    light = np.clip(light, 0.035, 1.35)
    rep = lambda a: np.repeat(np.repeat(a, K, axis=0), K, axis=1)
    Lr = rep(light)
    cv.rgb *= 1 + cv.L[..., None] * (Lr - 1)
    if lights:
        halo = rep(TL)[..., None] * warm * 30
        cv.emit += halo

    # ---- emissive extras
    # ore and glass twinkles
    for (yy, xx) in zip(*np.where((sub == ORE) | (sub == GLASS))):
        x, y = xx + bx0, yy + by0
        isore = sub[yy, xx] == ORE
        for k in range(3 if isore else 1):
            ph = hsh(x, y, k)
            period = 1.1 if isore else 2.3
            u = ((t + ph * period) % period) / period
            if u < 0.3:
                sc = math.sin(math.pi * u / 0.3)
                px_ = x * 16 + 2 + hsh(x, y, k, 1) * 12
                py_ = y * 16 + 2 + hsh(x, y, k, 2) * 12
                col = (150, 255, 235) if isore else (255, 255, 255)
                if isore or t > 23.3:
                    draw_spark(cv, px_, py_, 1 + 3 * sc, col, a=sc * (1.0 if isore else 0.8))
    for (t0, life, x, y, size, col) in st.sparks:
        d = t - t0
        if 0 <= d < life:
            u = d / life
            draw_spark(cv, x * 16, y * 16 - u * 6, size * math.sin(math.pi * u) + 1, col, a=1.0)
    for (t0, x, y) in st.marks:
        d = t - t0
        if 0 <= d < 0.5:
            a = 1 - d / 0.5
            for ang in (-35, 0, 35):
                dr = R(ang) @ np.array([0, -1.0])
                p = np.array([x * 16, y * 16]) + dr * (6 + d * 14)
                place(cv, G['PX'], p[0], p[1], 0.5, 0.5, sx=1.4, sy=4.5, rot=ang, emit=True, gain=a)
    for (t0, x, y, dur) in st.rings:
        d = t - t0
        if 0 <= d < dur:
            u = d / dur
            r_ = 4 + 36 * u
            c = np.array([255, 250, 220]) * (1 - u)
            cx, cy = x * 16, y * 16
            rect(cv, cx - r_, cy - r_, 2 * r_, 1.5, c, emit=True)
            rect(cv, cx - r_, cy + r_, 2 * r_, 1.5, c, emit=True)
            rect(cv, cx - r_, cy - r_, 1.5, 2 * r_, c, emit=True)
            rect(cv, cx + r_, cy - r_, 1.5, 2 * r_, c, emit=True)
    for (t0, dur) in st.streaks:
        d = t - t0
        if 0 <= d < dur:
            u = d / dur
            for k in range(10):
                uu = u - k * 0.025
                if uu < 0:
                    continue
                X = 820 - 560 * uu
                Y = 330 + 220 * uu
                wx, wy = cv.s2w(X, Y)
                a = (1 - k / 10) * (1 - u * 0.5)
                rect(cv, wx, wy, 1, 1, (255, 255, 230), alpha=a, emit=True)
    # sunset glints on water surfaces
    sunset = max(0.0, 1 - abs((tod % 1) - 0.74) / 0.05)
    if sunset > 0:
        wt_mask = (ti >= N_TYPES + WATER_FRAMES) & (syy[:, None] >= 3) & (syy[:, None] <= 6)
        if wt_mask.any():
            TXi = (ox + np.arange(wt))[None, :]
            gl = ((TXi * 7 + (oy + np.arange(ht))[:, None] * 3 + int(t * 9) * 13) % 13 == 0) & wt_mask
            emask = rep(gl.astype(F32))
            cv.emit += emask[..., None] * np.array([255, 170, 80], F32) * sunset

    # ---- post
    img = cv.rgb + cv.emit
    for (t0, dur, strength) in st.flashes:
        d = t - t0
        if 0 <= d < dur:
            img += 255 * strength * (1 - d / dur) ** 2
    vig = 0.0
    if fy > 42.3:
        vig = 0.45 * smooth((fy - 42.3) / 1.5)
    night = 1 - min(1.0, float(amb.mean()))
    vig = max(vig, 0.35 * night)
    if vig > 0:
        us = (cv.ox + (np.arange(cv.W) + 0.5) / K - camx) * s / 540
        vv = (cv.oy + (np.arange(cv.H) + 0.5) / K - camy) * s / 960
        r2 = us[None, :] ** 2 * 0.8 + vv[:, None] ** 2
        img *= (1 - vig * np.clip(r2 - 0.25, 0, 1.2))[..., None]
    img = np.clip(img, 0, 255).astype(np.uint8)
    # nearest-neighbour resample to the output frame
    Xs = np.arange(OW) + 0.5
    Ys = np.arange(OH) + 0.5
    ui = np.clip(np.floor(((camx + (Xs - 540) / s) - ox) * K).astype(int), 0, cv.W - 1)
    vi = np.clip(np.floor(((camy + (Ys - 960) / s) - oy) * K).astype(int), 0, cv.H - 1)
    out = img[vi][:, ui]
    return out


def render_bytes(i):
    return render(i).tobytes()


if __name__ == '__main__':
    from PIL import Image
    setup()
    for a in sys.argv[1:]:
        i = int(float(a) * FPS) if '.' in a else int(a)
        i = min(i, NF - 1)
        Image.fromarray(render(i)).save(f'/tmp/claude-0/-home-user-Clipper/5ca6960c-c367-5861-a07c-e7861df09048/scratchpad/f_{i:04d}.png')
        print('saved', i)
