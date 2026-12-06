"""Tiny low-poly 2D drawing engine on top of pycairo.

Everything is drawn in a 1080x1920 "design space". A camera transform
(pan / zoom / rotate / shake) is applied on top for scene framing.
"""
import math
import cairo

W, H = 1080, 1920
FPS = 30
DURATION = 60.0
N_FRAMES = int(FPS * DURATION)  # 1800

FONT = "Inter Black"
LIGHT = (-0.55, -0.83)  # light comes from upper-left


# ----------------------------------------------------------------- math utils
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, a, b):
    """0..1 progress of t through the interval [a, b]."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp((t - a) / (b - a))


def ease_in(x):
    return x * x * x


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out_back(x, s=1.9):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def ease_out_elastic(x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi / 3)) + 1


def hash01(*args):
    """Deterministic pseudo-random number in [0,1) from integer-ish args."""
    h = 2166136261
    for a in args:
        for ch in repr(a).encode():
            h ^= ch
            h = (h * 16777619) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / float(0x1000000)


def wobble(t, freq=1.0, seed=0):
    """Smooth-ish noise in [-1, 1]."""
    return (math.sin(t * freq * 2.1 + seed * 1.7) * 0.6
            + math.sin(t * freq * 3.7 + seed * 2.9) * 0.4)


def shake(t, amount, seed=0):
    if amount <= 0:
        return 0.0, 0.0
    return (wobble(t, 23, seed) * amount, wobble(t, 29, seed + 5) * amount)


# --------------------------------------------------------------------- colors
def hexc(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def shade(c, f):
    """f>1 brightens toward white, f<1 darkens."""
    if f >= 1:
        k = f - 1
        return tuple(clamp(v + (1 - v) * k) for v in c)
    return tuple(clamp(v * f) for v in c)


def mix(c1, c2, t):
    return tuple(lerp(a, b, t) for a, b in zip(c1, c2))


def C(c):
    return hexc(c) if isinstance(c, str) else c


# -------------------------------------------------------------------- drawing
def new_surface():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, ctx


def path(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if close:
        ctx.close_path()


def poly(ctx, pts, color, alpha=1.0):
    c = C(color)
    ctx.set_source_rgba(c[0], c[1], c[2], alpha)
    path(ctx, pts)
    ctx.fill()


def outline(ctx, pts, color=(0.07, 0.05, 0.1), lw=5, alpha=1.0, close=True):
    c = C(color)
    ctx.set_source_rgba(c[0], c[1], c[2], alpha)
    ctx.set_line_width(lw)
    path(ctx, pts, close)
    ctx.stroke()


def line(ctx, p0, p1, color, lw=4, alpha=1.0):
    c = C(color)
    ctx.set_source_rgba(c[0], c[1], c[2], alpha)
    ctx.set_line_width(lw)
    ctx.move_to(*p0)
    ctx.line_to(*p1)
    ctx.stroke()


def ngon(cx, cy, rx, ry=None, n=8, rot=0.0):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(rot + i * 2 * math.pi / n),
             cy + ry * math.sin(rot + i * 2 * math.pi / n)) for i in range(n)]


def rect(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def centroid(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def lowpoly(ctx, pts, color, edge=True, lw=5, strength=0.22, seed=0,
            alpha=1.0, explode=0.0):
    """Fill a polygon as a fan of flat-shaded triangles (low-poly 2D look)."""
    c = C(color)
    cx, cy = centroid(pts)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    # fan apex shifted toward the light so the facets read as a faceted dome
    ax, ay = cx + LIGHT[0] * bw * 0.12, cy + LIGHT[1] * bh * 0.12
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        dx, dy = mx - ax, my - ay
        d = math.hypot(dx, dy) or 1.0
        lit = (dx * LIGHT[0] + dy * LIGHT[1]) / d
        f = 1 + strength * lit * (0.8 if lit < 0 else 0.6)
        f += (hash01(seed, i) - 0.5) * 0.06
        col = shade(c, f)
        ctx.new_path()
        ctx.set_source_rgba(col[0], col[1], col[2], alpha)
        path(ctx, [(ax, ay), p0, p1])
        ctx.fill_preserve()
        ctx.set_line_width(1.2)
        ctx.stroke()
    if edge:
        outline(ctx, pts, shade(c, 0.35), lw, alpha)


def quad_limb(p0, p1, w0, w1):
    """Tapered quad from p0 to p1."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d, dx / d
    return [(p0[0] + nx * w0 / 2, p0[1] + ny * w0 / 2),
            (p1[0] + nx * w1 / 2, p1[1] + ny * w1 / 2),
            (p1[0] - nx * w1 / 2, p1[1] - ny * w1 / 2),
            (p0[0] - nx * w0 / 2, p0[1] - ny * w0 / 2)]


def tri_background(ctx, x0, y0, x1, y1, top, bottom, cols=7, rows=10, seed=1,
                   jitter=0.35, var=0.07, studs=False):
    """Low-poly triangulated gradient panel. studs=True adds a toy-brick stud grid."""
    top, bottom = C(top), C(bottom)
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    grid = []
    for r in range(rows + 1):
        row = []
        for c in range(cols + 1):
            jx = (hash01(seed, r, c) - 0.5) * cw * jitter * (0 < c < cols)
            jy = (hash01(seed, c, r, 3) - 0.5) * ch * jitter * (0 < r < rows)
            row.append((x0 + c * cw + jx, y0 + r * ch + jy))
        grid.append(row)
    for r in range(rows):
        for c in range(cols):
            a, b = grid[r][c], grid[r][c + 1]
            d, e = grid[r + 1][c], grid[r + 1][c + 1]
            flip = hash01(seed, r, c, 9) > 0.5
            tris = [(a, b, e), (a, e, d)] if flip else [(a, b, d), (b, e, d)]
            for k, tri in enumerate(tris):
                cy = sum(p[1] for p in tri) / 3
                base = mix(top, bottom, clamp((cy - y0) / (y1 - y0)))
                col = shade(base, 1 + (hash01(seed, r, c, k) - 0.5) * var * 2)
                ctx.new_path()
                ctx.set_source_rgb(*col)
                path(ctx, tri)
                ctx.fill_preserve()
                ctx.set_line_width(1.5)
                ctx.stroke()
    if studs:  # flat low-poly studs (hexagons with a lit facet)
        sp = 60
        for r in range(int((y1 - y0) // sp)):
            for c in range(int((x1 - x0) // sp) + 1):
                sx, sy = x0 + sp / 2 + c * sp, y0 + sp / 2 + r * sp
                base = mix(top, bottom, clamp((sy - y0) / (y1 - y0)))
                hexa = [(sx + 15 * math.cos(i * math.pi / 3), sy + 13 * math.sin(i * math.pi / 3))
                        for i in range(6)]
                ctx.new_path()
                path(ctx, hexa)
                ctx.set_source_rgb(*shade(base, 0.84))
                ctx.fill()
                ctx.new_path()
                path(ctx, [hexa[3], hexa[4], hexa[5], (sx, sy)])
                ctx.set_source_rgb(*shade(base, 1.12))
                ctx.fill()


# ----------------------------------------------------------------------- text
def set_font(ctx, size):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)


def wrap_lines(ctx, text, size, max_w):
    set_font(ctx, size)
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if ctx.text_extents(test).x_advance > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def text(ctx, s, x, y, size, fill="#ffffff", stroke="#000000", sw=None,
         align="center", max_w=None, alpha=1.0, line_h=1.08, rot=0.0, scale=1.0):
    """Meme-style text: fill with heavy outline. (x, y) = center of block."""
    sw = size * 0.16 if sw is None else sw
    lines = wrap_lines(ctx, s, size, max_w) if max_w else [s]
    set_font(ctx, size)
    total_h = len(lines) * size * line_h
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    for i, ln in enumerate(lines):
        ext = ctx.text_extents(ln)
        if align == "center":
            lx = -ext.x_advance / 2
        elif align == "left":
            lx = 0
        else:
            lx = -ext.x_advance
        ly = -total_h / 2 + (i + 0.78) * size * line_h
        ctx.new_path()
        ctx.move_to(lx, ly)
        ctx.text_path(ln)
        if stroke:
            sc = C(stroke)
            ctx.set_source_rgba(sc[0], sc[1], sc[2], alpha)
            ctx.set_line_width(sw * 2)
            ctx.stroke_preserve()
        fc = C(fill)
        ctx.set_source_rgba(fc[0], fc[1], fc[2], alpha)
        ctx.fill()
    ctx.restore()


# --------------------------------------------------------------------- camera
class Camera:
    """Looks at world point (x, y) with zoom/rotation; (540, 960, 1) = identity."""

    def __init__(self, x=W / 2, y=H / 2, zoom=1.0, rot=0.0, shake=(0, 0)):
        self.x, self.y, self.zoom, self.rot, self.shake = x, y, zoom, rot, shake

    def apply(self, ctx):
        # overscan a little while shaking, and never look past the world edges
        z = max(self.zoom, 1.0) * (1 + 2.4 * max(abs(self.shake[0]), abs(self.shake[1])) / W)
        hw, hh = W / (2 * z), H / (2 * z)
        x = min(max(self.x, hw), W - hw)
        y = min(max(self.y, hh), H - hh)
        self.x, self.y, self.zoom = x, y, z
        ctx.translate(W / 2 + self.shake[0], H / 2 + self.shake[1])
        ctx.scale(self.zoom, self.zoom)
        ctx.rotate(self.rot)
        ctx.translate(-self.x, -self.y)


def cam_lerp(a, b, t):
    return Camera(lerp(a.x, b.x, t), lerp(a.y, b.y, t), lerp(a.zoom, b.zoom, t),
                  lerp(a.rot, b.rot, t))
