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
    """Fill a polygon as a glossy plastic part (toy-brick look).

    (Name kept from the low-poly version so scene code is unchanged.)
    """
    c = C(color)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    g = cairo.LinearGradient(x0, y0, x0 + (x1 - x0) * 0.6, y1)
    k = 0.6 + strength
    g.add_color_stop_rgba(0, *shade(c, 1 + 0.2 * k), alpha)
    g.add_color_stop_rgba(0.5, *c, alpha)
    g.add_color_stop_rgba(1, *shade(c, 1 - 0.3 * k), alpha)
    ctx.new_path()
    path(ctx, pts)
    ctx.set_source(g)
    ctx.fill()
    # specular highlight along the top edge
    top = sorted(pts, key=lambda p: p[1])[:2]
    if len(pts) >= 3 and (x1 - x0) > 20:
        ctx.set_source_rgba(1, 1, 1, 0.18 * alpha)
        ctx.set_line_width(max(3, min(8, (y1 - y0) * 0.06)))
        cx = (x0 + x1) / 2
        ty = y0 + (y1 - y0) * 0.1
        ctx.move_to(x0 + (cx - x0) * 0.35, ty)
        ctx.line_to(cx, ty)
        ctx.stroke()
    if edge:
        outline(ctx, pts, shade(c, 0.32), lw * 0.9, alpha)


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
    """Plastic block-panel wall/floor: smooth gradient tiles with seams.

    studs=True adds a toy-brick stud grid (used for grass / baseplates).
    """
    top, bottom = C(top), C(bottom)
    rows = max(2, rows // 2)
    cols = max(2, cols // 2)
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    for r in range(rows):
        for c in range(cols):
            off = (cw / 2) * (r % 2)
            for half in (0, 1) if r % 2 else (0,):
                bx = x0 + c * cw - off + half * cols * cw if r % 2 else x0 + c * cw
                bx0, bx1 = max(bx, x0), min(bx + cw, x1)
                if bx1 <= bx0:
                    continue
                by = y0 + r * ch
                base = mix(top, bottom, clamp((by + ch / 2 - y0) / (y1 - y0)))
                base = shade(base, 1 + (hash01(seed, r, c, half) - 0.5) * var * 1.6)
                g = cairo.LinearGradient(bx0, by, bx0, by + ch)
                g.add_color_stop_rgb(0, *shade(base, 1.07))
                g.add_color_stop_rgb(1, *shade(base, 0.93))
                ctx.new_path()
                ctx.rectangle(bx0, by, bx1 - bx0, ch)
                ctx.set_source(g)
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.07)
                ctx.set_line_width(3)
                ctx.move_to(bx0 + 3, by + 3)
                ctx.line_to(bx1 - 3, by + 3)
                ctx.stroke()
                ctx.set_source_rgba(0, 0, 0, 0.22)
                ctx.set_line_width(3)
                ctx.rectangle(bx0, by, bx1 - bx0, ch)
                ctx.stroke()
    if studs:
        sp = 54
        ny, nx = int((y1 - y0) // sp), int((x1 - x0) // sp)
        for r in range(ny):
            for c in range(nx + 1):
                sx = x0 + sp / 2 + c * sp
                sy = y0 + sp / 2 + r * sp
                base = mix(top, bottom, clamp((sy - y0) / (y1 - y0)))
                ctx.new_path()
                ctx.arc(sx, sy, 15, 0, math.tau)
                ctx.set_source_rgb(*shade(base, 0.82))
                ctx.fill()
                ctx.arc(sx - 2, sy - 3, 14, 0, math.tau)
                ctx.set_source_rgb(*shade(base, 1.1))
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
