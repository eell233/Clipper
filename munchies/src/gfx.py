"""Shared drawing helpers: easing, colour, flat-shaded low-poly primitives, camera,
captions, effects. Everything is a pure function of time -> deterministic frames."""
import math, random
import cairo

W, H = 1080, 1920
SAFE_TOP = int(H * 0.12)        # 230
SAFE_BOT = int(H * 0.80)        # 1536
SAFE_RIGHT = W - 150            # like/comment rail
AX, AY = 495, 900               # camera anchor (slightly left of centre: right rail)
FONT = "Inter Display Black"
TAU = math.tau

# ---------------------------------------------------------------- easing / math

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def lerp(a, b, u):
    return a + (b - a) * u

def seg(t, a, b):
    return clamp((t - a) / (b - a)) if b != a else float(t >= a)

def ss(u):
    u = clamp(u); return u * u * (3 - 2 * u)

def eio(u):
    u = clamp(u); return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2

def eout(u):
    u = clamp(u); return 1 - (1 - u) ** 3

def ein(u):
    u = clamp(u); return u ** 3

def eback(u, s=1.9):
    u = clamp(u); return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2

def eelastic(u):
    u = clamp(u)
    if u in (0, 1):
        return u
    return 2 ** (-10 * u) * math.sin((u * 10 - .75) * TAU / 3) + 1

def bump(t, a, b):
    """0 -> 1 -> 0 smooth hump across [a, b]."""
    if t <= a or t >= b:
        return 0.0
    return math.sin(math.pi * (t - a) / (b - a))

def kf(t, keys, ease=eio):
    """Keyframes [(t, value), ...] -> eased interpolation. Values may be tuples."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1
            if isinstance(v0, tuple):
                return tuple(lerp(a, b, u) for a, b in zip(v0, v1))
            return lerp(v0, v1, u)
    return keys[-1][1]

def hash01(*a):
    h = 2166136261
    for x in a:
        h = (h ^ (int(x * 1000) & 0xffffffff)) * 16777619 & 0xffffffff
    return (h % 100000) / 100000.0

def jitter(t, amp, seed=0, rate=30):
    """Deterministic per-frame shake offset."""
    f = int(t * rate)
    return ((hash01(f, seed) - .5) * 2 * amp, (hash01(f, seed + 7) - .5) * 2 * amp)

def per(t, period, phase=0.0):
    """sin with a period that divides the 60 s loop (callers pass divisors of 60)."""
    return math.sin(TAU * (t / period + phase))

# ---------------------------------------------------------------- colour

def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

def mix(c1, c2, u):
    return tuple(lerp(a, b, u) for a, b in zip(c1, c2))

def shade(c, k):
    if k >= 1:
        return tuple(x + (1 - x) * (k - 1) for x in c)
    return tuple(x * k for x in c)

class Tint:
    col = (0, 0, 0)
    amt = 0.0
    mul = 1.0

def T(c):
    """Apply the current scene light (night tint / dimming) to a colour."""
    c = mix(c, Tint.col, Tint.amt) if Tint.amt else c
    return tuple(x * Tint.mul for x in c) if Tint.mul != 1 else c

def set_tint(col=(0, 0, 0), amt=0.0, mul=1.0):
    Tint.col, Tint.amt, Tint.mul = col, amt, mul

# ---------------------------------------------------------------- primitives

def path(c, pts):
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()

def poly(c, pts, col, outline=True, lw=3.5, ok=0.55, alpha=1.0):
    path(c, pts)
    col = T(col)
    if alpha < 1:
        c.set_source_rgba(*col, alpha)
    else:
        c.set_source_rgb(*col)
    if outline:
        c.fill_preserve()
        oc = shade(col, ok)
        c.set_source_rgba(*oc, alpha)
        c.set_line_width(lw)
        c.set_line_join(cairo.LINE_JOIN_MITER)
        c.stroke()
    else:
        c.fill()

def rect(c, x, y, w, h, col, outline=True, lw=3.5, alpha=1.0):
    poly(c, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, outline, lw, alpha=alpha)

def block(c, x, y, w, h, col, d=None, lw=3.5, facet=True, top=True, side=True):
    """Flat-shaded low-poly block: mid front face, light top facet, dark side facet,
    plus a subtle diagonal facet on the front face."""
    if d is None:
        d = min(w, h) * 0.16
    dy = d * 0.62
    if top:
        poly(c, [(x, y), (x + d, y - dy), (x + w + d, y - dy), (x + w, y)], shade(col, 1.28), lw=lw)
    if side:
        poly(c, [(x + w, y), (x + w + d, y - dy), (x + w + d, y + h - dy), (x + w, y + h)],
             shade(col, 0.68), lw=lw)
    rect(c, x, y, w, h, col, lw=lw)
    if facet and w > 30 and h > 30:
        poly(c, [(x + 2, y + 2), (x + w * 0.55, y + 2), (x + 2, y + h * 0.6)], shade(col, 1.07),
             outline=False)

def glow(c, x, y, r, col, a=0.5):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *col, a)
    g.add_color_stop_rgba(1, *col, 0)
    c.set_source(g)
    c.arc(x, y, r, 0, TAU)
    c.fill()

def gem(c, x, y, r, cols, rot=0.0, n=8):
    """Faceted gem / low-poly disc (used for the crystal moon, gems, eyes)."""
    pts = [(x + r * math.cos(rot + i * TAU / n), y + r * math.sin(rot + i * TAU / n)) for i in range(n)]
    inner = [(x + r * .55 * math.cos(rot + (i + .5) * TAU / n), y + r * .55 * math.sin(rot + (i + .5) * TAU / n))
             for i in range(n)]
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        ci = inner[i]
        poly(c, [a, b, ci], cols[i % len(cols)], outline=False)
        poly(c, [ci, (x, y), a], shade(cols[(i + 1) % len(cols)], 1.05), outline=False)
        poly(c, [ci, b, (x, y)], shade(cols[(i + 2) % len(cols)], 0.95), outline=False)
    path(c, pts)
    c.set_source_rgb(*T(shade(cols[0], 0.6)))
    c.set_line_width(3)
    c.stroke()

def star(c, x, y, r, col, rot=0.0, alpha=1.0, outline=False):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot - math.pi / 2 + i * math.pi / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    poly(c, pts, col, outline=outline, alpha=alpha)

def sparkle(c, x, y, r, col=(1, 1, .85), alpha=1.0):
    pts = [(x, y - r), (x + r * .2, y - r * .2), (x + r, y), (x + r * .2, y + r * .2),
           (x, y + r), (x - r * .2, y + r * .2), (x - r, y), (x - r * .2, y - r * .2)]
    poly(c, pts, col, outline=False, alpha=alpha)

# ---------------------------------------------------------------- camera

def camera(c, cx, cy, z=1.0, rot=0.0, shake=(0, 0)):
    c.translate(AX + shake[0], AY + shake[1])
    c.rotate(rot)
    c.scale(z, z)
    c.translate(-cx, -cy)

# ---------------------------------------------------------------- background mesh

_MESH = None

def mesh():
    global _MESH
    if _MESH is None:
        rnd = random.Random(7)
        cols, rows = 7, 12
        pts = {}
        for j in range(rows + 1):
            for i in range(cols + 1):
                jx = 0 if i in (0, cols) else rnd.uniform(-55, 55)
                jy = 0 if j in (0, rows) else rnd.uniform(-45, 45)
                pts[i, j] = (-60 + i * (W + 120) / cols + jx, -60 + j * (H + 120) / rows + jy)
        tris = []
        for j in range(rows):
            for i in range(cols):
                a, b, cc, d = pts[i, j], pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]
                if (i + j) % 2:
                    tris += [(a, b, cc), (a, cc, d)]
                else:
                    tris += [(a, b, d), (b, cc, d)]
        _MESH = [(t, sum(p[1] for p in t) / 3, rnd.uniform(-1, 1)) for t in tris]
    return _MESH

def sky(c, bands, jit=0.05, dy=0.0):
    """Low-poly faceted sky: bands = list of colours top->bottom."""
    for tri, yc, r in mesh():
        u = clamp((yc + dy) / H) * (len(bands) - 1)
        i = min(int(u), len(bands) - 2)
        col = mix(bands[i], bands[i + 1], u - i)
        col = shade(col, 1 + r * jit)
        poly(c, [(x, y) for x, y in tri], col, outline=False)
        # hairline seams keep facets crisp
    c.set_line_width(1.2)

# ---------------------------------------------------------------- text

def _font(c, size):
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)

def text_w(c, s, size):
    _font(c, size)
    return c.text_extents(s).x_advance

def chunky(c, s, x, y, size, col, scale=1.0, rot=0.0, alpha=1.0, ow=None,
           outline=(0.07, 0.03, 0.13), shadow=True, align="center"):
    """Bold game-style text: thick dark outline + drop shadow + flat fill + top facet."""
    if alpha <= 0 or scale <= 0.01:
        return
    _font(c, size)
    ext = c.text_extents(s)
    w = ext.x_advance
    ox = -w / 2 if align == "center" else 0
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(scale, scale)
    if ow is None:
        ow = size * 0.16
    if shadow:
        c.move_to(ox + size * 0.05, size * 0.09)
        c.text_path(s)
        c.set_source_rgba(0, 0, 0, 0.45 * alpha)
        c.set_line_width(ow * 2)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke_preserve()
        c.fill()
    c.move_to(ox, 0)
    c.text_path(s)
    c.set_source_rgba(*outline, alpha)
    c.set_line_width(ow * 2)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke_preserve()
    c.set_source_rgba(*col, alpha)
    c.fill()
    # lower dark facet band for a chunky bevelled look
    c.move_to(ox, 0)
    c.text_path(s)
    c.clip()
    c.rectangle(ox - 10, -size * 0.28, w + 20, size * 0.5)
    c.set_source_rgba(*shade(col, 0.78), alpha)
    c.fill()
    c.rectangle(ox - 10, -size * 0.8, w + 20, size * 0.18)
    c.set_source_rgba(*shade(col, 1.35), alpha * 0.8)
    c.fill()
    c.reset_clip()
    c.restore()

# ---------------------------------------------------------------- effects

def speed_lines(c, t, cx, cy, amt, col=(1, 1, 1), n=34, seed=1):
    if amt <= 0:
        return
    f = int(t * 30)
    for i in range(n):
        a = hash01(i, seed) * TAU + (hash01(f, i) - .5) * .05
        r0 = 380 + hash01(i, seed + 3) * 260 + hash01(f, i + 50) * 60
        r1 = 1500
        wdt = 0.006 + hash01(i, seed + 5) * 0.012
        pts = [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
               (cx + r1 * math.cos(a - wdt), cy + r1 * math.sin(a - wdt)),
               (cx + r1 * math.cos(a + wdt), cy + r1 * math.sin(a + wdt))]
        path(c, pts)
        c.set_source_rgba(*col, 0.75 * amt)
        c.fill()

def hspeed_lines(c, t, amt, y0=250, y1=1500, n=26, seed=3, col=(1, 1, 1)):
    if amt <= 0:
        return
    f = int(t * 30)
    for i in range(n):
        y = y0 + hash01(i, seed) * (y1 - y0)
        x = (hash01(f, i, seed) * 1.6 - .3) * W
        ln = 200 + hash01(i, seed + 2) * 400
        th = 3 + hash01(i, seed + 4) * 6
        path(c, [(x, y), (x + ln, y - th / 2), (x + ln, y + th / 2)])
        c.set_source_rgba(*col, 0.7 * amt)
        c.fill()

def flash(c, amt, col=(1, 1, 1)):
    if amt > 0:
        c.set_source_rgba(*col, clamp(amt))
        c.paint()

def vignette(c, amt=0.55):
    g = cairo.RadialGradient(W / 2, H / 2, H * 0.28, W / 2, H / 2, H * 0.75)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, amt)
    c.set_source(g)
    c.paint()

def puff(c, x, y, r, col=(0.85, 0.85, 0.9), alpha=1.0, rot=0.0):
    gem(c, x, y, r, [col, shade(col, 1.1), shade(col, 0.88)], rot=rot, n=6) if alpha >= 1 else \
        poly(c, [(x + r * math.cos(rot + i * TAU / 6), y + r * math.sin(rot + i * TAU / 6)) for i in range(6)],
             col, outline=False, alpha=alpha)
