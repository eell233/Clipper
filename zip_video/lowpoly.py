"""Shared low-poly drawing helpers: easing, colours, faceted polygons, text."""
import math
import cairo

PI = math.pi
TAU = 2 * math.pi
LIGHT = (-0.6, -0.8)          # light from upper-left (device space, y down)
SHADOW = (0.10, 0.06, 0.24)   # cool shadow colour for dark facets
INK = (0.12, 0.08, 0.22)      # outline colour
FONT = "Inter Display Black"


# ------------------------------------------------------------------ math / easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, w):
    if isinstance(a, (tuple, list)):
        return tuple(lerp(x, y, w) for x, y in zip(a, b))
    return a + (b - a) * w


def prog(s, a, b):
    return clamp((s - a) / (b - a)) if b > a else float(s >= a)


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_io(x):
    x = clamp(x)
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = clamp(x)
    return x * x * x


def ease_out_expo(x):
    x = clamp(x)
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def ease_back(x, s=1.9):
    x = clamp(x)
    c3 = s + 1
    return 1 + c3 * (x - 1) ** 3 + s * (x - 1) ** 2


def spring(u, freq=3.0, damp=5.0):
    """0 -> 1 with overshoot & settle (u seconds since start)."""
    if u <= 0:
        return 0.0
    return 1 - math.exp(-damp * u) * math.cos(TAU * freq * u)


def wobble(u, freq=4.0, damp=4.0):
    """impulse response: 0 -> oscillation -> 0"""
    if u <= 0:
        return 0.0
    return math.exp(-damp * u) * math.sin(TAU * freq * u)


def per(t, hz, ph=0.0):
    """periodic sine; hz must be k/60 so the motion loops in 60 s"""
    return math.sin(TAU * hz * t + ph)


def mix(c1, c2, w):
    return tuple(a + (b - a) * w for a, b in zip(c1, c2))


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def tones(base):
    return (mix(base, (1, 1, 1), 0.30), base, mix(base, SHADOW, 0.38))


# ------------------------------------------------------------------ geometry
def ngon(cx, cy, rx, ry, n, rot=0.0):
    return [(cx + rx * math.cos(rot + TAU * i / n), cy + ry * math.sin(rot + TAU * i / n)) for i in range(n)]


def path(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def facet_tone(ctx, nx, ny):
    dx, dy = ctx.user_to_device_distance(nx, ny)
    l = math.hypot(dx, dy) or 1.0
    return (dx * LIGHT[0] + dy * LIGHT[1]) / l


def facet_poly(ctx, pts, base, outline=True, lw=3.5, center=None, alpha=1.0, ink=None, split=0.33):
    """Flat-shaded low-poly polygon: triangle fan, each facet picks light/mid/dark by its
    outward normal vs the upper-left light (computed in device space so it stays consistent
    under any rotation / flip)."""
    L, M, D = tones(base)
    if center is None:
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
    else:
        cx, cy = center
    ctx.set_source_rgba(*M, alpha)
    path(ctx, pts)
    ctx.fill()
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
        k = facet_tone(ctx, mx, my)
        if k > split:
            col = L
        elif k < -split:
            col = D
        else:
            continue
        ctx.set_source_rgba(*col, alpha)
        path(ctx, [(cx, cy), a, b])
        ctx.fill()
    if outline:
        ctx.set_source_rgba(*(ink or mix(base, INK, 0.75)), alpha)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_MITER)
        path(ctx, pts)
        ctx.stroke()


def tri_mesh_fill(ctx, tris, alpha=1.0):
    for pts, col in tris:
        ctx.set_source_rgba(*col, alpha)
        path(ctx, pts)
        ctx.fill_preserve()
        ctx.set_line_width(0.8)
        ctx.stroke()


def poly_fill(ctx, pts, col, alpha=1.0):
    ctx.set_source_rgba(*col, alpha)
    path(ctx, pts)
    ctx.fill()


def poly_stroke(ctx, pts, col, lw, alpha=1.0, closed=True):
    ctx.set_source_rgba(*col, alpha)
    ctx.set_line_width(lw)
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if closed:
        ctx.close_path()
    ctx.stroke()


def rect_pts(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def glow_poly(ctx, pts, col, glow=0.35, grow=1.7):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    for g, a in ((grow, glow * 0.45), ((1 + grow) / 2, glow)):
        poly_fill(ctx, [(cx + (x - cx) * g, cy + (y - cy) * g) for x, y in pts], col, a)
    poly_fill(ctx, pts, col)


# ------------------------------------------------------------------ text
def set_font(ctx, size):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def text_w(ctx, s, size):
    set_font(ctx, size)
    return ctx.text_extents(s).x_advance


def outlined_text(ctx, s, x, y, size, fill, outline=INK, ow=None, shadow=True, center=True, alpha=1.0):
    """x,y = centre-baseline-ish (we centre vertically on cap height)."""
    set_font(ctx, size)
    ext = ctx.text_extents(s)
    w = ext.x_advance
    capy = size * 0.36
    ox = x - (w / 2 if center else 0)
    oy = y + capy
    ow = ow or size * 0.16
    if shadow:
        ctx.move_to(ox + size * 0.05, oy + size * 0.08)
        ctx.text_path(s)
        ctx.set_source_rgba(0, 0, 0, 0.45 * alpha)
        ctx.set_line_width(ow)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
        ctx.fill()
    ctx.move_to(ox, oy)
    ctx.text_path(s)
    ctx.set_source_rgba(*outline, alpha)
    ctx.set_line_width(ow)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*fill, alpha)
    ctx.fill()
    return w
