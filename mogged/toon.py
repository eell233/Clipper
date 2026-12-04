"""Shared drawing helpers for the MOGGED storytime short: easing, shading, characters, props, FX.
Everything is deterministic: randomness comes from hash-seeded functions only."""
import math, cairo

W, H = 1080, 1920
TAU = math.tau
LW = 6.0                        # outline width in model units
STYLE = 'avatar'                # 'avatar' | 'lowpoly' | 'storybook'


# ----------------------------------------------------------------------------- math / easing
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, k): return a + (b - a) * k
def seg(t, a, b): return clamp((t - a) / (b - a)) if b != a else float(t >= a)
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)
def ease_io(x): x = clamp(x); return 4 * x**3 if x < .5 else 1 - (-2 * x + 2)**3 / 2
def ease_out(x): x = clamp(x); return 1 - (1 - x)**3
def ease_in(x): x = clamp(x); return x**3
def back_out(x, s=1.9): x = clamp(x) - 1; return 1 + (s + 1) * x**3 + s * x**2
def elastic(x):
    x = clamp(x)
    if x in (0, 1): return x
    return 2**(-9 * x) * math.sin((x * 10 - .75) * TAU / 3) + 1
def pulse(t, a, b, up=.12, down=.18):
    """0..1 envelope that rises at a and falls at b."""
    return ease_out(seg(t, a, a + up)) * (1 - ease_in(seg(t, b - down, b)))
def wave(t, period, phase=0.0):
    """Periodic sine; callers must use periods that divide 60 s so the loop is seamless."""
    return math.sin(TAU * (t / period + phase))
def hsh(*a):
    """Deterministic hash -> [0,1)."""
    h = 2166136261
    for v in a:
        for ch in repr(v).encode():
            h = ((h ^ ch) * 16777619) & 0xffffffff
    return (h % 100003) / 100003.0
def keys(t, ks):
    """Piecewise keyframes: ks = [(t, value, ease_fn_into_this_key?), ...]; values may be tuples."""
    if t <= ks[0][0]: return ks[0][1]
    for i in range(1, len(ks)):
        if t <= ks[i][0]:
            t0, v0 = ks[i - 1][0], ks[i - 1][1]
            t1, v1 = ks[i][0], ks[i][1]
            e = ks[i][2] if len(ks[i]) > 2 else ease_io
            k = e(seg(t, t0, t1))
            if isinstance(v0, tuple): return tuple(lerp(a, b, k) for a, b in zip(v0, v1))
            return lerp(v0, v1, k)
    return ks[-1][1]


def _grade(r, g, b):
    """Storybook grade: soften saturation a touch, warm everything, lift the darks toward warm brown."""
    L = .3 * r + .59 * g + .11 * b
    r, g, b = (min(1.0, max(0.0, L + (c - L) * 1.06)) for c in (r, g, b))
    r, g, b = r * .95 + .05 * 1.0, g * .95 + .05 * .92, b * .95 + .05 * .78
    k = .07 * (1 - L)
    return (r * (1 - k) + k * .32, g * (1 - k) + k * .2, b * (1 - k) + k * .14)

def hexc(h, a=1.0, raw=False):
    h = h.lstrip('#')
    c = (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)
    if not raw and STYLE == 'storybook': c = _grade(*c)
    return (c[0], c[1], c[2], a)
def mix(c1, c2, k): return tuple(lerp(a, b, k) for a, b in zip(c1, c2))
def alpha(c, a): return (c[0], c[1], c[2], c[3] * a)

INK = hexc('#2b2a35', raw=True) if STYLE == 'avatar' else hexc('#241a33', raw=True)
WHITE = hexc('#ffffff', raw=True)


# ----------------------------------------------------------------------------- shading primitives
def src(ctx, c): ctx.set_source_rgba(*c)


# ----------------------------------------------------------------------------- low-poly renderer
def _bez(p0, p1, p2, p3, n):
    out = []
    for i in range(1, n + 1):
        u = i / n; v = 1 - u
        out.append((v**3 * p0[0] + 3 * v * v * u * p1[0] + 3 * v * u * u * p2[0] + u**3 * p3[0],
                    v**3 * p0[1] + 3 * v * v * u * p1[1] + 3 * v * u * u * p2[1] + u**3 * p3[1]))
    return out

def poly_subpaths(ctx, seg_len=52.0):
    """Current path -> list of polygons, curves cut into straight facets in USER space (stable under zoom)."""
    polys, cur, start = [], [], None
    for kind, pts in ctx.copy_path():
        if kind == cairo.PATH_MOVE_TO:
            if len(cur) > 2: polys.append(cur)
            cur = [pts]; start = pts
        elif kind == cairo.PATH_LINE_TO:
            if not cur: cur = [pts]
            else: cur.append(pts)
        elif kind == cairo.PATH_CURVE_TO:
            if not cur: continue
            p0 = cur[-1]; p1, p2, p3 = pts[0:2], pts[2:4], pts[4:6]
            L = math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)
            cur.extend(_bez(p0, p1, p2, p3, max(1, min(5, int(L / seg_len + .5)))))
        elif kind == cairo.PATH_CLOSE_PATH:
            if len(cur) > 2: polys.append(cur)
            cur = [start] if start else []
    if len(cur) > 2: polys.append(cur)
    return polys

LIGHT = (-.62, -.78)          # light from the top-left
def _facet_col(fill, dark, light, shade):
    if shade < 0: return mix(fill, dark, min(1.0, -shade))
    return mix(fill, light, min(1.0, shade))

def lowpoly_fill(ctx, path, fill, shadow=None, light=None, amp=1.0):
    ctx.new_path(); path()
    polys = poly_subpaths(ctx)
    dark = shadow if shadow else mix(fill, INK, .35)
    lite = (min(1, fill[0] * .55 + .45), min(1, fill[1] * .55 + .45), min(1, fill[2] * .55 + .42), fill[3])
    ctx.save(); ctx.clip()
    src(ctx, fill); ctx.paint()
    for pi, P in enumerate(polys):
        n = len(P)
        cx = sum(p[0] for p in P) / n; cy = sum(p[1] for p in P) / n
        inner = [(cx + (x - cx) * .5, cy + (y - cy) * .5) for x, y in P]
        tris = []
        for i in range(n):
            j = (i + 1) % n
            for tri, ring in (((P[i], P[j], inner[j]), 1.0), ((P[i], inner[j], inner[i]), .8), (((cx, cy), inner[i], inner[j]), .35)):
                tris.append((tri, ring, i))
        for tri, ring, i in tris:
            mx = sum(p[0] for p in tri) / 3 - cx; my = sum(p[1] for p in tri) / 3 - cy
            d = math.hypot(mx, my) + 1e-6
            facing = (mx * LIGHT[0] + my * LIGHT[1]) / d          # +1 lit side, -1 shadow side
            jit = (hsh('lp', round(tri[0][0]), round(tri[0][1]), i) - .5) * .5
            shade = amp * ring * (.62 * facing + jit)
            c = _facet_col(fill, dark, lite, shade * (1.0 if shade < 0 else .55))
            ctx.new_path(); poly(ctx, tri); src(ctx, c); ctx.fill_preserve()
            ctx.set_line_width(1.2); ctx.stroke()                 # seal hairline gaps between facets
    ctx.restore()
    return polys

def facets(ctx, x0, y0, x1, y1, cell=150.0, amp=.085, seed='bg'):
    """World-space low-poly mesh over flat backgrounds: jittered grid, each triangle lightened/darkened.
    Depends only on world coordinates, so it is stable while the camera moves."""
    if STYLE != 'lowpoly': return
    i0, i1 = int(math.floor(x0 / cell)), int(math.ceil(x1 / cell))
    j0, j1 = int(math.floor(y0 / cell)), int(math.ceil(y1 / cell))
    def P(i, j):
        return (i * cell + (hsh(seed, 'x', i, j) - .5) * cell * .7, j * cell + (hsh(seed, 'y', i, j) - .5) * cell * .7)
    ctx.save(); ctx.new_path(); ctx.rectangle(x0, y0, x1 - x0, y1 - y0); ctx.clip()
    ctx.set_line_width(1.0)
    for i in range(i0, i1):
        for j in range(j0, j1):
            a, b, c, d = P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)
            flip = hsh(seed, 'f', i, j) > .5
            for k, tri in enumerate(((a, b, c), (a, c, d)) if flip else ((a, b, d), (b, c, d))):
                cx = sum(p[0] for p in tri) / 3; cy = sum(p[1] for p in tri) / 3
                v = (hsh(seed, 'v', i, j, k) - .5) * 2 + .35 * math.sin(cx * .002 - cy * .0015)
                col = (1, 1, 1, amp * v) if v > 0 else (0, 0, 0, -amp * v)
                ctx.new_path(); poly(ctx, tri); src(ctx, col); ctx.fill()
    ctx.restore()

def lowpoly_outline(ctx, polys, lw, col):
    ctx.new_path()
    for P in polys:
        poly(ctx, P)
    ctx.set_line_join(cairo.LINE_JOIN_MITER); ctx.set_miter_limit(3); ctx.set_line_width(lw); src(ctx, col); ctx.stroke()

def _make_hatch(n=160):
    """Tileable colored-pencil hatching (alpha mask): diagonal strokes of varying pressure."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
    c = cairo.Context(surf); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(-14, 30):
        for k in (-n, 0, n):
            x0 = i * 7.5 + 3 * hsh('hx', i)
            a = .25 + .55 * hsh('ha', i)
            c.set_source_rgba(1, 1, 1, a); c.set_line_width(1.6 + 1.6 * hsh('hw', i))
            c.move_to(x0 + k, n + 4); c.line_to(x0 + k + n * .85, -4); c.stroke()
    pat = cairo.SurfacePattern(surf); pat.set_extend(cairo.EXTEND_REPEAT); pat.set_filter(cairo.FILTER_GOOD)
    return pat
_HATCH = None
def hatch():
    global _HATCH
    if _HATCH is None: _HATCH = _make_hatch()
    return _HATCH

def _wobble(ctx, amp, phase=0.0, step=14.0):
    """Replace the current path with a hand-drawn version: subdivided and displaced by smooth, position-based noise
    (stable from frame to frame because it depends only on the path's own coordinates)."""
    path = ctx.copy_path_flat(); ctx.new_path()
    def d(x, y):
        return (amp * (math.sin(x * .043 + y * .021 + phase) + .5 * math.sin(y * .11 - x * .07 + 2 * phase)),
                amp * (math.sin(y * .039 - x * .027 + phase * 1.7) + .5 * math.sin(x * .09 + y * .06 + phase)))
    cur = start = None
    for kind, pts in path:
        if kind == cairo.PATH_MOVE_TO:
            cur = start = pts; dx, dy = d(*pts); ctx.move_to(pts[0] + dx, pts[1] + dy)
        elif kind in (cairo.PATH_LINE_TO, cairo.PATH_CLOSE_PATH):
            tgt = pts if kind == cairo.PATH_LINE_TO else start
            if cur is None or tgt is None: continue
            L = math.hypot(tgt[0] - cur[0], tgt[1] - cur[1]); n = max(1, int(L / step))
            for i in range(1, n + 1):
                x = cur[0] + (tgt[0] - cur[0]) * i / n; y = cur[1] + (tgt[1] - cur[1]) * i / n
                dx, dy = d(x, y); ctx.line_to(x + dx, y + dy)
            cur = tgt
            if kind == cairo.PATH_CLOSE_PATH: ctx.close_path()

def pencil_stroke(ctx, lw, col):
    """Current path -> sketchy pencil line: a wobbly main stroke plus a fainter, offset second pass."""
    path = ctx.copy_path()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    amp = min(2.2, .2 + lw * .22)
    _wobble(ctx, amp, 0.0); ctx.set_line_width(lw); src(ctx, alpha(col, .92)); ctx.stroke()
    ctx.new_path(); ctx.append_path(path)
    _wobble(ctx, amp * 1.6, 2.1); ctx.set_line_width(lw * .42); src(ctx, alpha(col, .45)); ctx.stroke()

def shape(ctx, path, fill, shadow=None, light=None, lw=LW, sd=(16, 12), ld=(10, 9), outline=True):
    """Soft fill + colored-pencil shading crescent (bottom-right) + soft light (top-left) + pencil outline."""
    if STYLE == 'avatar':
        ctx.new_path(); path()
        if fill[3] < .99:
            src(ctx, fill); ctx.fill(); return
        x0, y0, x1, y1 = ctx.fill_extents(); w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0: ctx.new_path(); return
        dark = shadow if shadow else mix(fill, INK, .3)
        lite = mix(fill, WHITE, .32)
        r = max(w, h) * .9
        g = cairo.RadialGradient(x0 + w * .36, y0 + h * .3, r * .05, x0 + w * .45, y0 + h * .42, r)
        g.add_color_stop_rgb(0, *lite[:3]); g.add_color_stop_rgb(.45, *fill[:3]); g.add_color_stop_rgb(1, *mix(fill, dark, .85)[:3])
        ctx.set_source(g); ctx.fill_preserve()
        if w > 40 and h > 40 and w < 1400:     # soft specular sheen, like a smooth plastic toy
            ctx.save(); ctx.clip()
            ctx.translate(x0 + w * .34, y0 + h * .24); ctx.scale(w * .26, h * .14)
            sg = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
            sg.add_color_stop_rgba(0, 1, 1, 1, .38); sg.add_color_stop_rgba(1, 1, 1, 1, 0)
            ctx.set_source(sg); ctx.arc(0, 0, 1, 0, TAU); ctx.fill(); ctx.restore()
        else:
            ctx.new_path()
        if outline:   # whisper-thin edge in a darker tint, only to separate overlapping parts
            ctx.new_path(); path(); ctx.set_line_width(2.2); src(ctx, alpha(mix(fill, INK, .55), .35))
            ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
        return
    if STYLE == 'lowpoly':
        if fill[3] < .99:
            ctx.new_path(); path(); src(ctx, fill); ctx.fill()
            return
        polys = lowpoly_fill(ctx, path, fill, shadow, light)
        if outline: lowpoly_outline(ctx, polys, max(1.6, lw * .42), mix(INK, fill, .25))
        return
    lw = lw * .68
    ctx.new_path(); path(); src(ctx, fill); ctx.fill_preserve()
    x0, y0, x1, y1 = ctx.fill_extents()
    if x1 > x0 and fill[3] > .5:          # soft painted volume: warm light top-left, gentle falloff bottom-right
        g = cairo.LinearGradient(x0, y0, x0 + (x1 - x0) * .8, y1)
        g.add_color_stop_rgba(0, 1, .97, .86, .20); g.add_color_stop_rgba(.5, 1, .97, .86, 0)
        g.add_color_stop_rgba(1, .45, .25, .15, .14)
        ctx.save(); ctx.clip_preserve(); ctx.set_source(g); ctx.paint(); ctx.restore()
    if shadow or light:
        ctx.save(); ctx.clip()
        for col, d, is_sh in ((shadow, (-sd[0], -sd[1]), True), (light, (ld[0], ld[1]), False)):
            if not col: continue
            ctx.new_path(); ctx.rectangle(-20000, -20000, 40000, 40000)
            ctx.save(); ctx.translate(*d); path(); ctx.restore()
            ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            if is_sh:
                ctx.save(); ctx.clip()
                src(ctx, alpha(col, .7)); ctx.paint()
                src(ctx, alpha(mix(col, INK, .25), 1.0)); ctx.mask(hatch())
                ctx.restore()
            else:
                src(ctx, alpha(col, .55 * col[3])); ctx.fill()
            ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
        ctx.restore()
    ctx.new_path()
    if outline:
        path(); pencil_stroke(ctx, lw, INK)

def outline_only(ctx, path, lw=LW, col=INK):
    if STYLE == 'avatar':
        ctx.new_path(); path(); ctx.set_line_width(lw * .75); src(ctx, col)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke(); return
    if STYLE == 'lowpoly':
        ctx.new_path(); path()
        # open strokes (mouth lines, notes...) keep their open shape: re-trace as polylines
        _polyline(ctx, lw * .8, col)
        return
    ctx.new_path(); path(); pencil_stroke(ctx, lw * .68, col)

def _polyline(ctx, lw, col):
    """Current path re-traced with straight segments (curves -> 2-4 facets), bevel joins."""
    out = []; cur = None; start = None
    for kind, pts in ctx.copy_path():
        if kind == cairo.PATH_MOVE_TO: out.append(('m', pts)); cur = start = pts
        elif kind == cairo.PATH_LINE_TO: out.append(('l', pts)); cur = pts
        elif kind == cairo.PATH_CURVE_TO and cur:
            p1, p2, p3 = pts[0:2], pts[2:4], pts[4:6]
            L = math.dist(cur, p1) + math.dist(p1, p2) + math.dist(p2, p3)
            for q in _bez(cur, p1, p2, p3, max(1, min(4, int(L / 34 + .5)))): out.append(('l', q))
            cur = p3
        elif kind == cairo.PATH_CLOSE_PATH: out.append(('z', None)); cur = start
    ctx.new_path()
    for k, q in out:
        if k == 'm': ctx.move_to(*q)
        elif k == 'l': ctx.line_to(*q)
        else: ctx.close_path()
    ctx.set_line_join(cairo.LINE_JOIN_BEVEL); ctx.set_line_cap(cairo.LINE_CAP_SQUARE)
    ctx.set_line_width(lw); src(ctx, col); ctx.stroke()

def limb(ctx, pts, width, col, light=None, lw=LW, smooth_curve=True):
    def p():
        ctx.move_to(*pts[0])
        if len(pts) == 3 and smooth_curve:
            (x0, y0), (x1, y1), (x2, y2) = pts
            ctx.curve_to(x1, y1, x1, y1, x2, y2)
        else:
            for q in pts[1:]: ctx.line_to(*q)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if STYLE == 'avatar':      # smooth rounded tube: darker rim, body, soft highlight streak
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.new_path(); p(); ctx.set_line_width(width); src(ctx, mix(col, INK, .25)); ctx.stroke()
        ctx.save(); ctx.translate(-width * .08, -width * .06)
        ctx.new_path(); p(); ctx.set_line_width(width * .8); src(ctx, col); ctx.stroke(); ctx.restore()
        ctx.save(); ctx.translate(-width * .2, -width * .16)
        ctx.new_path(); p(); ctx.set_line_width(width * .22); src(ctx, alpha(mix(col, WHITE, .5), .6)); ctx.stroke(); ctx.restore()
        return
    if STYLE == 'lowpoly':
        ctx.set_line_join(cairo.LINE_JOIN_BEVEL); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        q = [pts[0]] + (_bez(pts[0], pts[1], pts[1], pts[2], 2) if len(pts) == 3 and smooth_curve else list(pts[1:]))
        def pl():
            ctx.move_to(*q[0])
            for r in q[1:]: ctx.line_to(*r)
        ctx.new_path(); pl(); ctx.set_line_width(width + 3); src(ctx, mix(INK, col, .25)); ctx.stroke()
        ctx.new_path(); pl(); ctx.set_line_width(width); src(ctx, mix(col, INK, .22)); ctx.stroke()       # shadow facet
        ctx.save(); ctx.translate(-width * .17, -width * .12)
        ctx.new_path(); pl(); ctx.set_line_width(width * .62); src(ctx, col); ctx.stroke(); ctx.restore()  # main facet
        ctx.save(); ctx.translate(-width * .3, -width * .24)
        ctx.new_path(); pl(); ctx.set_line_width(width * .2); src(ctx, mix(col, WHITE, .35)); ctx.stroke(); ctx.restore()
        return
    lw = lw * .68
    ctx.new_path(); p(); ctx.set_line_width(width + 2 * lw); src(ctx, alpha(INK, .9)); ctx.stroke()
    ctx.new_path(); p(); ctx.set_line_width(width); src(ctx, col); ctx.stroke()
    ctx.save(); ctx.translate(width * .22, width * .16)                 # soft shadow side
    ctx.new_path(); p(); ctx.set_line_width(width * .38); src(ctx, alpha(mix(col, INK, .3), .35)); ctx.stroke(); ctx.restore()
    if light:
        ctx.save(); ctx.translate(-width * .18, -width * .14)
        ctx.new_path(); p(); ctx.set_line_width(width * .28); src(ctx, light); ctx.stroke(); ctx.restore()

def ellipse(ctx, x, y, rx, ry, a=0.0):
    if STYLE == 'lowpoly':
        n = int(clamp(max(abs(rx), abs(ry)) / 6.0, 8, 16))
        ca, sa = math.cos(a), math.sin(a)
        for i in range(n):
            u = TAU * (i + .5) / n
            px, py = math.cos(u) * rx, math.sin(u) * ry
            (ctx.move_to if i == 0 else ctx.line_to)(x + px * ca - py * sa, y + px * sa + py * ca)
        ctx.close_path(); return
    ctx.save(); ctx.translate(x, y); ctx.rotate(a); ctx.scale(max(rx, .01), max(ry, .01)); ctx.arc(0, 0, 1, 0, TAU); ctx.restore()

def rrect(ctx, x, y, w, h, r):
    r = min(r, abs(w) / 2, abs(h) / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -TAU / 4, 0); ctx.arc(x + w - r, y + h - r, r, 0, TAU / 4)
    ctx.arc(x + r, y + h - r, r, TAU / 4, TAU / 2); ctx.arc(x + r, y + r, r, TAU / 2, 3 * TAU / 4)
    ctx.close_path()

def poly(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    if close: ctx.close_path()

def star4(ctx, x, y, r, rot=0.0, thin=.22):
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot)
    ctx.move_to(0, -r)
    for i in range(4):
        a1 = -TAU / 4 + i * TAU / 4
        a2 = a1 + TAU / 8
        a3 = a1 + TAU / 4
        ctx.curve_to(math.cos(a2) * r * thin, math.sin(a2) * r * thin, math.cos(a2) * r * thin, math.sin(a2) * r * thin,
                     math.cos(a3) * r, math.sin(a3) * r)
    ctx.close_path(); ctx.restore()

def sparkle(ctx, x, y, r, a=1.0, col=hexc('#fff6c2'), rot=0.0):
    if a <= 0 or r <= 0: return
    ctx.new_path(); star4(ctx, x, y, r * 1.25, rot); src(ctx, alpha(hexc('#ffcc33'), .55 * a)); ctx.fill()
    ctx.new_path(); star4(ctx, x, y, r, rot); src(ctx, alpha(col, a)); ctx.fill()

def glow(ctx, x, y, r, col, a=1.0):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, col[0], col[1], col[2], a)
    g.add_color_stop_rgba(1, col[0], col[1], col[2], 0)
    ctx.new_path(); ctx.set_source(g); ctx.arc(x, y, r, 0, TAU); ctx.fill()


# ----------------------------------------------------------------------------- text
FONT = "Inter Display Black"

def text_center(ctx, s, x, y, size, fill, ol=None, olw=None, font=FONT, shadow=True):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, ya = ctx.text_extents(s)
    tx, ty = x - (xb + w / 2), y - (yb + h / 2)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if shadow:
        ctx.new_path(); ctx.move_to(tx + size * .05, ty + size * .08); ctx.text_path(s)
        ctx.set_line_width(olw or size * .22); src(ctx, alpha(INK, .55 * fill[3])); ctx.stroke_preserve(); ctx.fill()
    ctx.new_path(); ctx.move_to(tx, ty); ctx.text_path(s)
    ctx.set_line_width(olw or size * .2); src(ctx, ol or alpha(INK, fill[3])); ctx.stroke_preserve()
    src(ctx, fill); ctx.fill()
    return w

def text_width(ctx, s, size, font=FONT):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    return ctx.text_extents(s)[4]

def plain_text(ctx, s, x, y, size, col, font=FONT, anchor='c'):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, ya = ctx.text_extents(s)
    tx = x - (xb + w / 2) if anchor == 'c' else x
    ctx.new_path(); ctx.move_to(tx, y - (yb + h / 2)); ctx.text_path(s); src(ctx, col); ctx.fill()


# ----------------------------------------------------------------------------- palette
SKIN = hexc('#f4c49c'); SKIN_SH = hexc('#dc9a74'); SKIN_LT = hexc('#ffe1c8', .7)
HAIR = hexc('#5b3419'); HAIR_SH = hexc('#3d220f'); HAIR_LT = hexc('#a2683c', .9)
CFG = {
    'milo':  dict(skin=SKIN, skin_sh=SKIN_SH, hair='messy', jaw=0.0, glasses=True, mole=True, lids=0.0,
                  shoulder=(112, -458), head_y=-622, hip_y=-238, lips=None),
    'milo2': dict(skin=SKIN, skin_sh=SKIN_SH, hair='styled', jaw=1.0, glasses=False, mole=True, lids=0.28,
                  shoulder=(128, -548), head_y=-712, hip_y=-300, lips=None),
    'jaz':   dict(skin=hexc('#b9774c'), skin_sh=hexc('#955733'), hair='curly', jaw=0.0, glasses=False, mole=False,
                  lids=0.0, shoulder=(108, -470), head_y=-630, hip_y=-250, lips=hexc('#d9405a')),
    'barista': dict(skin=hexc('#e9b083'), skin_sh=hexc('#c98a60'), hair='bun', jaw=0.2, glasses=False, mole=False,
                    lids=0.55, shoulder=(108, -470), head_y=-630, hip_y=-250, lips=None),
}


# ----------------------------------------------------------------------------- head
def head_path(ctx, s, sx=1.0):
    """Shared skull; s in [0,1] morphs a soft round jaw into a razor jawline."""
    jx, jy = lerp(96, 112, s), lerp(118, 98, s)
    c, cy = lerp(0, 26, s), lerp(150, 162, s)
    ctx.move_to(-130 * sx, 0)
    ctx.curve_to(-130 * sx, -96, -76 * sx, -152, 0, -152)
    ctx.curve_to(76 * sx, -152, 130 * sx, -96, 130 * sx, 0)
    ctx.curve_to(130 * sx, lerp(70, 52, s), lerp(118, 126, s) * sx, lerp(104, 84, s), jx * sx, jy)
    ctx.curve_to((jx - 32 * (1 - s)) * sx, jy + 32 * (1 - s), (c + 42 * (1 - s)) * sx, cy, c * sx, cy)
    ctx.line_to(-c * sx, cy)
    ctx.curve_to(-(c + 42 * (1 - s)) * sx, cy, -(jx - 32 * (1 - s)) * sx, jy + 32 * (1 - s), -jx * sx, jy)
    ctx.curve_to(-lerp(118, 126, s) * sx, lerp(104, 84, s), -130 * sx, lerp(70, 52, s), -130 * sx, 0)
    ctx.close_path()


def draw_hair_back(ctx, cfg, p, t):
    kind = cfg['hair']
    if kind == 'curly':
        ctx.new_path()
        for i in range(16):
            a = TAU * i / 16
            r = 168 + 14 * math.sin(i * 2.3)
            bx = math.cos(a) * r * 1.0; by = -40 + math.sin(a) * r * .85
            b = 4 * wave(t, 1.5, i * .13) * p.get('hair_bounce', 0.3)
            ctx.new_sub_path(); ctx.arc(bx, by + b, 58 + 8 * math.sin(i), 0, TAU)
        src(ctx, hexc('#2b1a12')); ctx.fill_preserve(); ctx.set_line_width(LW); src(ctx, INK); ctx.stroke()
    elif kind == 'bun':
        shape(ctx, lambda: ellipse(ctx, 0, -175, 70, 58), hexc('#2f2118'), hexc('#1e140e'))


def draw_hair_front(ctx, cfg, p, t):
    kind = cfg['hair']
    wind = p.get('hair_wind', 0.0)
    if kind == 'messy':
        sway = 6 * wave(t, 2.5) + p.get('hair_sway', 0)
        def path():
            pts = [(-142, -10), (-150, -70), (-170, -96), (-128, -118), (-140, -165), (-88, -160), (-74, -205),
                   (-30, -172), (6, -214), (34, -170), (82, -200), (88, -150), (140, -160), (128, -110),
                   (162, -88), (140, -60), (146, -6), (120, -54), (96, -70), (72, -58), (54, -84), (24, -62),
                   (-2, -88), (-30, -62), (-56, -84), (-84, -60), (-112, -72)]
            q = [(x + sway * (-y / 200), y) for x, y in pts]
            ctx.move_to(*q[0])
            for i in range(1, len(q)):
                ctx.line_to(*q[i])
            ctx.close_path()
        shape(ctx, path, HAIR, HAIR_SH, HAIR_LT, sd=(14, 18), ld=(8, 10))
    elif kind == 'styled':
        bw = wind * (8 * wave(t, 1.2) + 5 * wave(t, .6, .3))
        def path():
            ctx.move_to(-138, -10)
            ctx.curve_to(-150, -110, -110, -170, -40, -186)
            ctx.curve_to(10, -235 + bw * .4, 120 + bw, -250 + bw * .6, 165 + bw * 1.6, -205 + bw)
            ctx.curve_to(150 + bw, -190, 132, -176, 120, -168)
            ctx.curve_to(150, -140, 150, -80, 140, -12)
            ctx.curve_to(128, -70, 110, -100, 70, -112)
            ctx.curve_to(30, -120, -20, -104, -60, -96)
            ctx.curve_to(-100, -90, -128, -60, -138, -10)
            ctx.close_path()
        shape(ctx, path, HAIR, HAIR_SH, hexc('#c38a55', .95), sd=(10, 16), ld=(10, 12))
        # combed strands
        ctx.save(); ctx.set_line_width(5); src(ctx, alpha(HAIR_SH, .9)); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for k in range(3):
            ctx.new_path(); ctx.move_to(-80 + k * 50, -110 - k * 8)
            ctx.curve_to(-30 + k * 50, -160 - k * 10, 60 + k * 30 + bw, -200 - k * 6, 110 + k * 18 + bw * 1.2, -196 + k * 8 + bw * .5)
            ctx.stroke()
        ctx.restore()
    elif kind == 'curly':
        ctx.new_path()
        for i in range(9):
            a = TAU * (0.53 + i * 0.055)
            bx, by = math.cos(a) * 150, math.sin(a) * 150 - 40
            b = 5 * wave(t, 1.5, i * .21) * p.get('hair_bounce', .3)
            ctx.new_sub_path(); ctx.arc(bx, by + b, 50, 0, TAU)
        src(ctx, hexc('#2b1a12')); ctx.fill_preserve(); ctx.set_line_width(LW); src(ctx, INK); ctx.stroke()
        ctx.new_path()
        for i in range(9):
            a = TAU * (0.53 + i * 0.055)
            bx, by = math.cos(a) * 150, math.sin(a) * 150 - 40
            ctx.new_sub_path(); ctx.arc(bx - 10, by - 12, 18, 0, TAU)
        src(ctx, hexc('#5a3a28', .9)); ctx.fill()
    elif kind == 'bun':
        def path():
            ctx.move_to(-136, 0); ctx.curve_to(-140, -140, 140, -140, 136, 0)
            ctx.curve_to(100, -90, -100, -90, -136, 0); ctx.close_path()
        shape(ctx, path, hexc('#2f2118'), hexc('#1e140e'), hexc('#5b4636', .8))


def draw_eye(ctx, ex, ey, p, side, cfg, t):
    sc = p.get('eye', 1.0)
    rx, ry = 30 * sc, 37 * sc
    lids = clamp(p.get('lids', cfg['lids']) + (p.get('blink', 0)))
    look = p.get('look', (0, 0))
    tw = p.get('twitch', 0.0) * (side == 1)
    if tw: ry *= 1 - .35 * abs(wave(t, .1))
    if lids >= .9:   # closed: a soft downward lid curve instead of an empty socket
        ctx.new_path(); ctx.move_to(ex - rx * 1.05, ey + 2); ctx.curve_to(ex - rx * .4, ey + ry * .45, ex + rx * .4, ey + ry * .45, ex + rx * 1.05, ey + 2)
        ctx.set_line_width(LW * 1.0); ctx.set_line_cap(cairo.LINE_CAP_ROUND); src(ctx, INK); ctx.stroke()
        return
    def eye():
        ellipse(ctx, ex, ey, rx, ry)
    ctx.new_path(); eye(); src(ctx, WHITE); ctx.fill()
    ctx.save(); ctx.new_path(); eye(); ctx.clip()
    pr = 14 * p.get('pupil', 1.0) * (sc ** .5)
    px, py = ex + look[0] * rx * .45, ey + look[1] * ry * .4
    if STYLE == 'avatar':
        ir = pr * 1.3
        ctx.new_path(); ctx.arc(px, py, ir, 0, TAU); src(ctx, hexc('#1f1b24', raw=True)); ctx.fill()
        ctx.new_path(); ctx.arc(px - ir * .32, py - ir * .36, ir * .36, 0, TAU); src(ctx, WHITE); ctx.fill()
        ctx.new_path(); ctx.arc(px + ir * .34, py + ir * .3, ir * .13, 0, TAU); src(ctx, alpha(WHITE, .8)); ctx.fill()
    else:
        ir = pr * 1.4                                         # storybook eye: warm brown iris, dark pupil, two catchlights
        g = cairo.RadialGradient(px, py - ir * .3, ir * .1, px, py, ir)
        g.add_color_stop_rgb(0, .62, .40, .22); g.add_color_stop_rgb(1, .36, .21, .11)
        ctx.new_path(); ellipse(ctx, px, py, ir, ir); ctx.set_source(g); ctx.fill()
        ctx.new_path(); ellipse(ctx, px, py, pr * .72, pr * .72); src(ctx, hexc('#24140c', raw=True)); ctx.fill()
        ctx.new_path(); ellipse(ctx, px - ir * .38, py - ir * .42, ir * .32, ir * .32); src(ctx, WHITE); ctx.fill()
        ctx.new_path(); ctx.arc(px + ir * .38, py + ir * .36, ir * .14, 0, TAU); src(ctx, alpha(WHITE, .85)); ctx.fill()
    if p.get('eye_sparkle', 0):
        sparkle(ctx, px + pr * .4, py + pr * .3, pr * .9, p['eye_sparkle'])
    if lids > 0.01:
        la = p.get('lid_angle', 0) * side
        ctx.save(); ctx.translate(ex, ey - ry); ctx.rotate(math.radians(la))
        ctx.new_path(); ctx.rectangle(-rx * 1.6, -ry, rx * 3.2, ry + 2 * ry * lids)
        src(ctx, cfg['skin']); ctx.fill()
        ctx.new_path(); ctx.move_to(-rx * 1.6, 2 * ry * lids); ctx.line_to(rx * 1.6, 2 * ry * lids)
        ctx.set_line_width(LW * .9); src(ctx, INK); ctx.stroke(); ctx.restore()
    ctx.restore()
    ctx.new_path(); eye(); ctx.set_line_width(LW * .85); src(ctx, INK); ctx.stroke()
    if cfg['lips'] is not None:  # lashes for Jaz
        ctx.set_line_width(5); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for k in range(3):
            a = -TAU / 4 + side * (0.35 + k * .22)
            ctx.new_path(); ctx.move_to(ex + math.cos(a) * rx, ey + math.sin(a) * ry)
            ctx.line_to(ex + math.cos(a) * (rx + 16), ey + math.sin(a) * (ry + 14)); ctx.stroke()


def draw_mouth(ctx, cfg, p, t, mx, my):
    kind = p.get('mouth', 'closed')
    o = clamp(p.get('open', 0.0))
    jd = p.get('jaw_drop', 0.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if jd > 2:
        w = 70 + min(jd, 300) * .12
        def path():
            ctx.move_to(mx - w, my - 4); ctx.curve_to(mx - w * .6, my - 22, mx + w * .6, my - 22, mx + w, my - 4)
            ctx.line_to(mx + w * .9, my + jd); ctx.curve_to(mx + w * .5, my + jd + 40, mx - w * .5, my + jd + 40, mx - w * .9, my + jd)
            ctx.close_path()
        shape(ctx, path, hexc('#4a1626'))
        ctx.save(); ctx.new_path(); path(); ctx.clip()
        ellipse(ctx, mx, my + jd + 10, w * .7, 34); src(ctx, hexc('#e8687a')); ctx.fill()
        ctx.new_path(); ctx.rectangle(mx - w * .7, my - 18, w * 1.4, 16); src(ctx, WHITE); ctx.fill()
        ctx.restore()
        return
    if o > 0.06 or kind in ('open', 'grin', 'o', 'teeth', 'scream'):
        oo = max(o, {'open': .7, 'grin': .55, 'o': .5, 'teeth': .45, 'scream': 1.0}.get(kind, 0))
        if kind == 'o':
            ww, hh = 22 + 14 * oo, 18 + 36 * oo
        elif kind == 'scream':
            ww, hh = 60, 70
        else:
            ww, hh = 42 + 14 * oo + (14 if kind == 'grin' else 0), 8 + 48 * oo
        smile = p.get('smile', 0.3 if kind == 'grin' else 0.0)
        def path():
            ctx.move_to(mx - ww, my - smile * 10)
            ctx.curve_to(mx - ww * .5, my - hh * .35 + smile * 8, mx + ww * .5, my - hh * .35 + smile * 8, mx + ww, my - smile * 10)
            ctx.curve_to(mx + ww * .8, my + hh, mx - ww * .8, my + hh, mx - ww, my - smile * 10)
            ctx.close_path()
        shape(ctx, path, hexc('#4a1626'), lw=LW * .9)
        ctx.save(); ctx.new_path(); path(); ctx.clip()
        ellipse(ctx, mx, my + hh * .75, ww * .62, hh * .38); src(ctx, hexc('#e8687a')); ctx.fill()
        if kind in ('grin', 'teeth') or oo > .5:
            ctx.new_path(); ctx.rectangle(mx - ww, my - hh, ww * 2, hh * .55 + 4); src(ctx, WHITE); ctx.fill()
        ctx.restore()
        outline_only(ctx, path, LW * .9)
        if cfg['lips'] is not None:
            outline_only(ctx, path, 6, cfg['lips'])
        return
    smile = p.get('smile', 0.0)
    if kind == 'smirk':
        ctx.new_path(); ctx.move_to(mx - 36, my + 4); ctx.curve_to(mx - 5, my + 10, mx + 22, my + 4, mx + 44, my - 16)
    elif kind == 'smile':
        ctx.new_path(); ctx.move_to(mx - 44, my - 8); ctx.curve_to(mx - 20, my + 22, mx + 20, my + 22, mx + 44, my - 8)
    elif kind == 'frown':
        ctx.new_path(); ctx.move_to(mx - 36, my + 10); ctx.curve_to(mx - 15, my - 12, mx + 15, my - 12, mx + 36, my + 10)
    elif kind == 'wavy':
        ctx.new_path(); ctx.move_to(mx - 42, my)
        for i in range(1, 7):
            ctx.line_to(mx - 42 + i * 14, my + (8 if i % 2 else -8))
    elif kind == 'pucker':
        ctx.new_path(); ctx.arc(mx + 6, my, 11, 0, TAU)
        src(ctx, hexc('#4a1626')); ctx.fill_preserve()
    else:
        ctx.new_path(); ctx.move_to(mx - 34, my + smile * -6); ctx.curve_to(mx - 12, my + smile * 14, mx + 12, my + smile * 14, mx + 34, my + smile * -6)
    ctx.set_line_width(LW * .95); src(ctx, cfg['lips'] or INK); ctx.stroke()


def draw_head(ctx, cfg, p, t):
    """Origin = head centre. Feature placement is shared so Milo and Milo 2.0 read as the same face."""
    turn = p.get('turn', 0.0)
    sx = 1 - .1 * abs(turn)
    fx = turn * 46
    draw_hair_back(ctx, cfg, p, t)
    # ears
    for side in (-1, 1):
        ex = side * 128 * sx + fx * .2
        vis = 1 - clamp(side * turn * 1.5)
        if vis > .1:
            shape(ctx, lambda: ellipse(ctx, ex, 14, 26 * vis, 34), cfg['skin'], cfg['skin_sh'], sd=(6, 6))
    shape(ctx, lambda: head_path(ctx, cfg['jaw'], sx), cfg['skin'], cfg['skin_sh'], SKIN_LT, sd=(20, 14), ld=(10, 10))
    # jaw contour line for milo2
    if cfg['jaw'] > .8:
        ctx.save(); ctx.new_path(); head_path(ctx, cfg['jaw'], sx); ctx.clip()
        ctx.new_path(); ctx.move_to(70 * sx + fx * .3, 112); ctx.line_to(26, 150)
        ctx.set_line_width(5); src(ctx, alpha(cfg['skin_sh'], .8)); ctx.stroke(); ctx.restore()
    if STYLE == 'storybook': p = dict(p); p['blush'] = max(p.get('blush', 0), .32)    # storybook rosy cheeks, always
    if p.get('blush', 0) > 0:
        for side in (-1, 1):
            ctx.save(); ctx.translate(side * 82 * sx + fx, 54); ctx.scale(1, .6)
            glow(ctx, 0, 0, 40, hexc('#ff6f7a'), .5 * p['blush']); ctx.restore()
    if p.get('red', 0) > 0:
        ctx.save(); ctx.new_path(); head_path(ctx, cfg['jaw'], sx); ctx.clip()
        ctx.new_path(); ctx.rectangle(-200, -200 + 360 * (1 - p['red']), 400, 400); src(ctx, hexc('#ff3b3b', .45)); ctx.fill(); ctx.restore()
    # eyes
    for side in (-1, 1):
        draw_eye(ctx, side * 52 * sx + fx, -8, p, side, cfg, t)
    # brows
    br = p.get('brow', 0.0); ba = p.get('brow_angle', 0.0)
    sc = p.get('eye', 1.0)
    for side in (-1, 1):
        bx = side * 54 * sx + fx; by = -8 - 37 * sc - 24 - br * 22
        ctx.save(); ctx.translate(bx, by); ctx.rotate(math.radians(-ba * side))
        ctx.new_path(); ctx.move_to(-28, 4); ctx.curve_to(-10, -6, 10, -6, 28, 2)
        ctx.set_line_width(13 if cfg['hair'] != 'curly' else 9); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        src(ctx, HAIR_SH if cfg['hair'] in ('messy', 'styled') else INK); ctx.stroke(); ctx.restore()
    # glasses
    if cfg['glasses'] and not p.get('no_glasses'):
        gs = min(sc, 1.25)
        gy = -8 + p.get('glasses_dy', 0)
        ctx.set_line_width(7.5); src(ctx, INK)
        for side in (-1, 1):
            ctx.new_path(); ctx.arc(side * 54 * sx + fx, gy, 46 * gs, 0, TAU); ctx.stroke()
            ctx.new_path(); ctx.arc(side * 54 * sx + fx - 14, gy - 16, 12 * gs, TAU * .55, TAU * .8)
            ctx.set_line_width(5); src(ctx, hexc('#ffffff', .7)); ctx.stroke(); ctx.set_line_width(7.5); src(ctx, INK)
        ctx.new_path(); ctx.move_to(-10 * sx + fx, gy - 4); ctx.curve_to(-4 + fx, gy - 12, 4 + fx, gy - 12, 10 * sx + fx, gy - 4); ctx.stroke()
    # sunglasses
    sg = p.get('shades', None)
    if sg is not None:
        gy = -14 + sg * 46
        for side in (-1, 1):
            def lens(side=side):
                rrect(ctx, side * 54 * sx + fx - 44, gy - 26, 88, 54, 22)
            shape(ctx, lens, hexc('#141420'), None, None, lw=7)
            ctx.new_path(); ctx.move_to(side * 54 * sx + fx - 26, gy - 14); ctx.line_to(side * 54 * sx + fx - 6, gy - 20)
            ctx.set_line_width(6); src(ctx, hexc('#ffffff', .6)); ctx.stroke()
        ctx.new_path(); ctx.move_to(-10 + fx, gy - 10); ctx.line_to(10 + fx, gy - 10); ctx.set_line_width(7); src(ctx, INK); ctx.stroke()
    # nose
    ctx.new_path(); ctx.move_to(fx * 1.15 - 6, 22); ctx.curve_to(fx * 1.15 + 10, 42, fx * 1.15 + 8, 50, fx * 1.15 - 8, 50)
    ctx.set_line_width(6); src(ctx, alpha(INK, .85)); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    # mole: under the character's LEFT eye (viewer's right), identical spot on Milo and Milo 2.0
    if cfg['mole']:
        mx, my = 66 * sx + fx, 42
        g = p.get('glint', 0)
        if g > 0:
            glow(ctx, mx, my, 46 * g, hexc('#fff3b0'), .7 * g)
        ctx.new_path(); ctx.arc(mx, my, 6.5, 0, TAU); src(ctx, hexc('#4a2a1a')); ctx.fill()
        if g > 0:
            sparkle(ctx, mx + 17, my - 15, 15 * g, g, rot=t * 3)
    draw_mouth(ctx, cfg, p, t, fx * 1.1, 92)
    draw_hair_front(ctx, cfg, p, t)
    # FX on head
    sw = p.get('sweat', 0)
    if sw > 0:
        for k in range(int(math.ceil(sw))):
            ph = ((t * 1.25 + k * .37) % 1.0)
            a = clamp(sw - k) * (1 - ph)
            x0 = (150 if k % 2 == 0 else -150) + fx * .5; y0 = -70 + ph * 120 + k * 20
            def drop(x0=x0, y0=y0):
                ctx.move_to(x0, y0 - 34); ctx.curve_to(x0 + 22, y0, x0 + 18, y0 + 18, x0, y0 + 18)
                ctx.curve_to(x0 - 18, y0 + 18, x0 - 22, y0, x0, y0 - 34); ctx.close_path()
            ctx.push_group(); shape(ctx, drop, hexc('#8fd8ff'), hexc('#4fa6e0'), lw=6); ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
    st = p.get('steam', 0)
    if st > 0:
        for k in range(4):
            ph = (t * 1.25 + k * .25) % 1.0
            for side in (-1, 1):
                x0 = side * (110 + ph * 60); y0 = -150 - ph * 140
                ctx.new_path(); ctx.arc(x0, y0, 22 + 30 * ph, 0, TAU)
                src(ctx, hexc('#ffffff', .75 * st * (1 - ph))); ctx.fill()
    if p.get('twitch', 0) > 0:
        a = p['twitch']
        ctx.set_line_width(6); src(ctx, alpha(INK, a))
        for k in range(3):
            ang = -0.6 + k * .45
            ctx.new_path(); ctx.move_to(130 + math.cos(ang) * 40, -60 + math.sin(ang) * 40)
            ctx.line_to(130 + math.cos(ang) * 64, -60 + math.sin(ang) * 64); ctx.stroke()


# ----------------------------------------------------------------------------- hands & props
def draw_hand(ctx, x, y, ang, kind, cfg, s=1.0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(ang); ctx.scale(s, s)
    skin, sh = cfg['skin'], cfg['skin_sh']
    if kind == 'point' or kind == 'gun':
        shape(ctx, lambda: rrect(ctx, -10, 8, 20, 56, 10), skin, sh, lw=7)       # index finger
        if kind == 'gun':
            shape(ctx, lambda: rrect(ctx, -34, -10, 18, 38, 9), skin, sh, lw=7)  # thumb up
    if kind == 'thumb':
        shape(ctx, lambda: rrect(ctx, -40, -30, 22, 50, 11), skin, sh, lw=7)
    if kind == 'one':
        shape(ctx, lambda: rrect(ctx, -10, 6, 20, 60, 10), skin, sh, lw=7)
    shape(ctx, lambda: ellipse(ctx, 0, 0, 30, 28), skin, sh, lw=7.5, sd=(8, 6))
    if kind == 'open':
        for k in range(4):
            a = -0.6 + k * .4
            shape(ctx, lambda a=a: rrect(ctx, math.sin(a) * 24 - 8, 14, 16, 30, 8), skin, sh, lw=6)
    ctx.restore()

def draw_puzzle_piece(ctx, x, y, s, col=hexc('#5cc8ff'), rot=0.0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s)
    def path():
        ctx.move_to(-30, -30); ctx.line_to(-8, -30); ctx.arc(0, -36, 11, TAU * .45, TAU * 1.05); ctx.line_to(30, -30)
        ctx.line_to(30, -8); ctx.arc(38, 0, 11, TAU * .7, TAU * 1.3); ctx.line_to(30, 30)
        ctx.line_to(8, 30); ctx.arc(0, 24, 10, TAU * .05, TAU * .45, ); ctx.line_to(-30, 30)
        ctx.line_to(-30, 8); ctx.arc(-24, 0, 10, TAU * .25, TAU * .75); ctx.close_path()
    shape(ctx, path, col, mix(col, INK, .3), hexc('#ffffff', .5), lw=6, sd=(6, 6), ld=(4, 4))
    ctx.restore()

def draw_cup(ctx, x, y, s, label=None, hearts=0.0, lid=True, t=0.0, lid_dy=0.0, lid_rot=0.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    def body(): poly(ctx, [(-48, -60), (48, -60), (38, 70), (-38, 70)])
    shape(ctx, body, hexc('#fbf3e6'), hexc('#d9cdb8'), lw=7, sd=(10, 0))
    shape(ctx, lambda: poly(ctx, [(-46, -20), (46, -20), (42, 26), (-42, 26)]), hexc('#a8693e'), hexc('#8a5230'), lw=6, sd=(6, 0))
    if lid:
        ctx.save(); ctx.translate(0, -62 + lid_dy); ctx.rotate(lid_rot)
        shape(ctx, lambda: rrect(ctx, -56, -14, 112, 22, 8), hexc('#ffffff'), hexc('#cfcfd6'), lw=7)
        shape(ctx, lambda: rrect(ctx, -40, -30, 80, 18, 6), hexc('#ffffff'), hexc('#cfcfd6'), lw=7)
        ctx.restore()
    if label:
        ctx.save(); ctx.rotate(-.08)
        ctx.select_font_face("Inter Display Black", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        plain_text(ctx, label, 0, 2, 30, hexc('#1b1b2a'))
        ctx.restore()
    if hearts > 0:
        for k in range(9):
            if hearts * 9 < k: break
            hx = (hsh('hx', k) - .5) * 80; hy = (hsh('hy', k) - .5) * 110
            heart(ctx, hx, hy, 10 + 6 * hsh('hs', k), hexc('#ff4f7b'), lw=3)
    ctx.restore()

def heart(ctx, x, y, r, col, lw=5, a=1.0):
    def path():
        ctx.move_to(x, y + r * .9)
        ctx.curve_to(x - r * 1.6, y - r * .2, x - r * .9, y - r * 1.5, x, y - r * .55)
        ctx.curve_to(x + r * .9, y - r * 1.5, x + r * 1.6, y - r * .2, x, y + r * .9)
        ctx.close_path()
    if a < 1:
        ctx.push_group(); shape(ctx, path, col, mix(col, INK, .25), lw=lw, sd=(r * .2, r * .2)); ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
    else:
        shape(ctx, path, col, mix(col, INK, .25), lw=lw, sd=(r * .2, r * .2))

def draw_trash_bag(ctx, x, y, s):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    def path():
        ctx.move_to(-10, -8); ctx.curve_to(-70, 10, -80, 120, -40, 150); ctx.curve_to(0, 165, 50, 160, 70, 130)
        ctx.curve_to(95, 80, 60, 10, 10, -8); ctx.close_path()
    shape(ctx, path, hexc('#2d3340'), hexc('#1c2029'), hexc('#5a6478', .8))
    shape(ctx, lambda: ellipse(ctx, 0, -12, 18, 10), hexc('#2d3340'), lw=6)
    ctx.restore()


# ----------------------------------------------------------------------------- full characters
def arm_points(sh, sgn, a1, a2, l1, l2):
    r1, r2 = math.radians(a1), math.radians(a1 + a2)
    e = (sh[0] + sgn * math.sin(r1) * l1, sh[1] + math.cos(r1) * l1)
    h = (e[0] + sgn * math.sin(r2) * l2, e[1] + math.cos(r2) * l2)
    ang = math.atan2(h[1] - e[1], h[0] - e[0]) - TAU / 4
    return e, h, ang

def draw_guy(ctx, who, x, y, s, p, t):
    """Milo / Milo 2.0 / Jaz / Barista. Origin at feet. p: pose dict (see toon fields)."""
    cfg = CFG[who]
    ctx.save()
    ctx.translate(x, y)
    flip = p.get('flip', 1)
    sq = p.get('squash', 1.0)
    ctx.scale(s * flip / math.sqrt(sq), s * sq)
    ctx.rotate(math.radians(p.get('lean', 0)))
    ctx.translate(p.get('dx', 0), p.get('bob', 0))
    breathe = wave(t, 3.0, p.get('bphase', 0)) * p.get('breath', 1.0)
    shx, shy = cfg['shoulder']
    shy += breathe * 4
    hip = cfg['hip_y']
    sit = p.get('sit', False)
    hide_legs = p.get('hide_legs', False)
    is2 = who == 'milo2'
    # ---- aura (behind everything)
    if is2 and p.get('aura', 1.0) > 0:
        a = p.get('aura', 1.0) * (0.75 + .25 * wave(t, 1.5))
        glow(ctx, 0, -420, 520, hexc('#ffd86b'), .32 * a)
        glow(ctx, 0, cfg['head_y'], 260, hexc('#fff2b8'), .35 * a)
    # ---- legs
    if not hide_legs:
        if sit:
            for sgn in (-1, 1):
                kx, ky = sgn * 92, hip + 40
                fx_, fy_ = sgn * 102, hip + 240
                col = hexc('#c2353b') if who == 'milo' else hexc('#2c3e6b')
                limb(ctx, [(sgn * 52, hip), (kx, ky), (fx_, fy_)], 78, col, hexc('#ffffff', .18), smooth_curve=False)
                draw_foot(ctx, who, fx_, fy_ + 6, sgn)
        else:
            ph = p.get('walk', None)
            for sgn in (-1, 1):
                fx_ = sgn * 58 + p.get('stance', 0) * sgn
                fy_ = 0
                kx = sgn * 54
                ky = hip * .5
                if ph is not None:
                    sw = math.sin(TAU * ph + (0 if sgn > 0 else TAU / 2))
                    fx_ += sw * 60 * p.get('stride', 1.0)
                    fy_ -= max(0, -math.cos(TAU * ph + (0 if sgn > 0 else TAU / 2))) * 30
                    kx += sw * 30
                draw_leg(ctx, who, (sgn * 50, hip), (kx, ky), (fx_, fy_), sgn)
    # ---- torso
    if who == 'milo':
        def torso():
            ctx.move_to(-shx - 18, shy + 10)
            ctx.curve_to(-shx - 10, shy - 40, shx + 10, shy - 40, shx + 18, shy + 10)
            ctx.curve_to(shx + 40, shy + 120, shx + 44, hip - 40, shx + 30, hip + 30)
            ctx.curve_to(60, hip + 52, -60, hip + 52, -shx - 30, hip + 30)
            ctx.curve_to(-shx - 44, hip - 40, -shx - 40, shy + 120, -shx - 18, shy + 10)
            ctx.close_path()
        shape(ctx, torso, hexc('#9aa1ae'), hexc('#767d8b'), hexc('#d3d8e0', .9), sd=(22, 10))
        # pocket + hem ribbing
        outline_only(ctx, lambda: (ctx.move_to(-80, hip - 70), ctx.curve_to(-60, hip - 120, 60, hip - 120, 80, hip - 70)), 6)
        outline_only(ctx, lambda: (ctx.move_to(-shx - 26, hip + 4), ctx.curve_to(-60, hip + 26, 60, hip + 26, shx + 26, hip + 4)), 5, alpha(INK, .6))
    elif who == 'milo2':
        def torso():
            ctx.move_to(-shx - 22, shy + 6)
            ctx.curve_to(-shx, shy - 34, shx, shy - 34, shx + 22, shy + 6)
            ctx.curve_to(shx + 20, shy + 120, shx - 10, hip - 50, shx - 22, hip + 30)
            ctx.line_to(-shx + 22, hip + 30)
            ctx.curve_to(-shx + 10, hip - 50, -shx - 20, shy + 120, -shx - 22, shy + 6)
            ctx.close_path()
        shape(ctx, torso, hexc('#20222e'), hexc('#121319'), hexc('#5c6177', .95), sd=(20, 10))
        # white tee V + lapels + zipper line
        shape(ctx, lambda: poly(ctx, [(-44, shy - 18), (44, shy - 18), (0, shy + 120)]), hexc('#f7f7fb'), hexc('#d6d6e2'), lw=7)
        for sgn in (-1, 1):
            outline_only(ctx, lambda sgn=sgn: (ctx.move_to(sgn * 46, shy - 18), ctx.line_to(sgn * 8, shy + 140), ctx.line_to(sgn * 20, hip + 30)), 6, hexc('#5c6177'))
    elif who == 'jaz':
        def torso():
            ctx.move_to(-shx - 16, shy + 10); ctx.curve_to(-shx, shy - 36, shx, shy - 36, shx + 16, shy + 10)
            ctx.curve_to(shx + 30, shy + 120, shx + 30, hip - 20, shx + 20, hip + 30)
            ctx.line_to(-shx - 20, hip + 30); ctx.curve_to(-shx - 30, hip - 20, -shx - 30, shy + 120, -shx - 16, shy + 10)
            ctx.close_path()
        shape(ctx, torso, hexc('#ffd21f'), hexc('#e0a800'), hexc('#fff3a6', .9))
        shape(ctx, lambda: poly(ctx, [(-34, shy - 16), (34, shy - 16), (0, shy + 90)]), hexc('#7a3cff'), hexc('#5a22cc'), lw=7)
    else:  # barista
        def torso():
            ctx.move_to(-shx - 12, shy + 10); ctx.curve_to(-shx, shy - 36, shx, shy - 36, shx + 12, shy + 10)
            ctx.line_to(shx + 18, hip + 30); ctx.line_to(-shx - 18, hip + 30); ctx.close_path()
        shape(ctx, torso, hexc('#f1eee8'), hexc('#cfc9bf'))
        shape(ctx, lambda: rrect(ctx, -76, shy + 24, 152, hip - shy + 10, 18), hexc('#2f9e5e'), hexc('#227a47'), hexc('#7fdba3', .6))
        shape(ctx, lambda: rrect(ctx, 20, shy + 60, 44, 18, 4), hexc('#ffffff'), lw=4)   # tiny name tag
    # ---- arms
    arms = p.get('arms', {})
    hands = p.get('hands', {})
    sleeve = {'milo': (hexc('#9aa1ae'), hexc('#d3d8e0', .8)), 'milo2': (hexc('#20222e'), hexc('#5c6177', .9)),
              'jaz': (hexc('#ffd21f'), hexc('#fff3a6', .8)), 'barista': (hexc('#f1eee8'), None)}[who]
    l1 = l2 = 150 if is2 else 142
    hand_pos = {}
    order = p.get('arm_order', ('L', 'R'))
    for side in order:
        sgn = -1 if side == 'L' else 1
        a1, a2 = arms.get(side, (8, 6))
        sh = (sgn * (shx - 6), shy + 28)
        e, h, ang = arm_points(sh, sgn, a1, a2, l1, l2)
        limb(ctx, [sh, e, h], 64 if who == 'milo' else 54, sleeve[0], sleeve[1], smooth_curve=False)
        if is2 and side == 'L':   # sleek watch
            wx, wy = lerp(e[0], h[0], .82), lerp(e[1], h[1], .82)
            ctx.save(); ctx.translate(wx, wy); ctx.rotate(ang)
            shape(ctx, lambda: rrect(ctx, -32, -12, 64, 24, 8), hexc('#c9ccd6'), hexc('#8d91a0'), lw=6)
            shape(ctx, lambda: ellipse(ctx, 0, 0, 16, 16), hexc('#101018'), lw=5)
            ctx.restore()
        hk = hands.get(side, 'fist')
        hand_pos[side] = (ctx.user_to_device(*h), ang)
        draw_hand(ctx, h[0], h[1], ang, hk, cfg)
        prop = p.get('props', {}).get(side)
        if prop: prop(ctx, h, ang)
    # ---- hood (Milo) around neck / collar
    if who == 'milo':
        shape(ctx, lambda: (ctx.move_to(-104, shy - 6), ctx.curve_to(-120, shy - 70, 120, shy - 70, 104, shy - 6),
                            ctx.curve_to(60, shy + 24, -60, shy + 24, -104, shy - 6), ctx.close_path()),
              hexc('#8a91a0'), hexc('#6a717e'), sd=(12, 10))
    # ---- head
    hy = cfg['head_y'] + breathe * 5 + p.get('head_dy', 0)
    ctx.save(); ctx.translate(p.get('head_dx', 0), hy); ctx.rotate(math.radians(p.get('tilt', 0)))
    if STYLE == 'avatar':      # chunky big-head avatar proportions
        ctx.translate(0, -34); ctx.scale(1.32, 1.32)
    draw_head(ctx, cfg, p, t)
    ctx.restore()
    # hoodie strings (secondary motion, in front of chest)
    if who == 'milo':
        sw = p.get('string_swing', 0) + 5 * wave(t, 1.5)
        for sgn in (-1, 1):
            x0 = sgn * 30
            ctx.new_path(); ctx.move_to(x0, shy - 4)
            ctx.curve_to(x0 + sw * .3, shy + 40, x0 + sw, shy + 80, x0 + sw * 1.2, shy + 116)
            ctx.set_line_width(8); src(ctx, INK); ctx.stroke()
            ctx.new_path(); ctx.arc(x0 + sw * 1.2, shy + 122, 8, 0, TAU); src(ctx, hexc('#e8e8ee')); ctx.fill_preserve()
            ctx.set_line_width(4); src(ctx, INK); ctx.stroke()
    # ---- sparkles orbiting Milo 2.0
    if is2 and p.get('aura', 1.0) > 0:
        a = p.get('aura', 1.0)
        for k in range(9):
            per = [1.0, 1.2, 1.5, 2.0, 2.4, 3.0][k % 6]
            ph = (t / per + hsh('sp', k)) % 1.0
            sx_ = (hsh('sx', k) - .5) * 560
            sy_ = -120 - hsh('sy', k) * 820 - ph * 60
            sparkle(ctx, sx_, sy_, (14 + 16 * hsh('sr', k)) * math.sin(math.pi * ph), a * .95, rot=ph)
    ctx.restore()
    return {k: (ctx.device_to_user(*v[0]), v[1]) for k, v in hand_pos.items()}


def draw_leg(ctx, who, hip, knee, foot, sgn):
    if who == 'milo':
        col = hexc('#c2353b')
        foot_l = (foot[0], foot[1] - 30)
        limb(ctx, [hip, knee, foot_l], 80, col, None)
        # plaid: clip to a quad along the leg and draw stripes
        ctx.save()
        dx, dy = foot[0] - hip[0], foot[1] - hip[1]
        L = math.hypot(dx, dy); nx, ny = -dy / L * 38, dx / L * 38
        ctx.new_path(); poly(ctx, [(hip[0] + nx, hip[1] + ny), (foot[0] + nx, foot[1] + ny - 30), (foot[0] - nx, foot[1] - ny - 30), (hip[0] - nx, hip[1] - ny)])
        ctx.clip()
        ctx.set_line_width(9); src(ctx, hexc('#2a2f6b', .55))
        for k in range(-6, 12):
            ctx.new_path(); ctx.move_to(hip[0] - 80, hip[1] + k * 34); ctx.line_to(hip[0] + 80, hip[1] + k * 34); ctx.stroke()
        ctx.set_line_width(5); src(ctx, hexc('#ffd0b0', .35))
        for k in range(-2, 3):
            ctx.new_path(); ctx.move_to(hip[0] + k * 26, hip[1] - 50); ctx.line_to(foot[0] + k * 26, foot[1] + 50); ctx.stroke()
        ctx.restore()
    elif who == 'milo2':
        limb(ctx, [hip, knee, (foot[0], foot[1] - 34)], 66, hexc('#2c3e6b'), hexc('#5c79b8', .6))
    else:
        limb(ctx, [hip, knee, (foot[0], foot[1] - 26)], 64, hexc('#3a3a52'), None)
    draw_foot(ctx, who, foot[0], foot[1], sgn)


def draw_foot(ctx, who, x, y, sgn):
    if who == 'milo':   # fuzzy slippers
        def path():
            n = 14
            for i in range(n + 1):
                a = TAU * i / n
                r = 1 + .08 * math.sin(i * 3.1)
                px, py = x + sgn * 14 + math.cos(a) * 62 * r, y - 6 + math.sin(a) * 30 * r
                (ctx.move_to if i == 0 else ctx.line_to)(px, py)
            ctx.close_path()
        shape(ctx, path, hexc('#6fb6ff'), hexc('#4a8ad6'), hexc('#cfe7ff', .8), sd=(10, 8))
    elif who == 'milo2':
        shape(ctx, lambda: rrect(ctx, x - 40 + sgn * 12, y - 30, 80, 38, 16), hexc('#ffffff'), hexc('#d5d8e2'), lw=8)
        outline_only(ctx, lambda: (ctx.move_to(x - 36 + sgn * 12, y), ctx.line_to(x + 36 + sgn * 12, y)), 5, hexc('#b8bcc8'))
    else:
        shape(ctx, lambda: ellipse(ctx, x + sgn * 10, y - 10, 46, 22), hexc('#2a2a36'), lw=7)


def back_of_head(ctx, x, y, s, t):
    """Milo seen from behind (used in the mirror shot)."""
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    shape(ctx, lambda: (ctx.move_to(-240, 260), ctx.curve_to(-230, 120, 230, 120, 240, 260), ctx.line_to(240, 400), ctx.line_to(-240, 400), ctx.close_path()),
          hexc('#9aa1ae'), hexc('#767d8b'))
    shape(ctx, lambda: (ctx.move_to(-140, 150), ctx.curve_to(-150, 60, 150, 60, 140, 150), ctx.curve_to(80, 200, -80, 200, -140, 150), ctx.close_path()),
          hexc('#8a91a0'), hexc('#6a717e'))
    for sgn in (-1, 1):
        shape(ctx, lambda sgn=sgn: ellipse(ctx, sgn * 128, 10, 24, 32), SKIN, SKIN_SH)
    shape(ctx, lambda: ellipse(ctx, 0, -10, 132, 150), SKIN, SKIN_SH)
    sway = 5 * wave(t, 2.5)
    def hair():
        pts = [(-140, 40), (-150, -60), (-120, -140), (-60, -175), (0, -190), (60, -175), (125, -140), (150, -60), (140, 40),
               (110, 70), (80, 50), (50, 80), (20, 56), (-10, 84), (-40, 58), (-70, 82), (-100, 56)]
        ctx.move_to(*pts[0])
        for q in pts[1:]: ctx.line_to(q[0] + sway * (-q[1] / 200), q[1])
        ctx.close_path()
    shape(ctx, hair, HAIR, HAIR_SH, HAIR_LT)
    ctx.restore()


# ----------------------------------------------------------------------------- FX
def speed_lines_radial(ctx, cx, cy, a, t, n=46, r0=420, col=WHITE):
    if a <= 0: return
    ctx.save()
    for i in range(n):
        ang = TAU * i / n + hsh('rl', i) * .1
        jit = (math.floor(t * 30) + i) % 3
        r1 = r0 + 60 * hsh('r1', i, jit)
        r2 = 1600
        w = .012 + .01 * hsh('w', i)
        ctx.new_path()
        ctx.move_to(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        ctx.line_to(cx + math.cos(ang + w) * r2, cy + math.sin(ang + w) * r2)
        ctx.line_to(cx + math.cos(ang - w) * r2, cy + math.sin(ang - w) * r2)
        ctx.close_path(); src(ctx, alpha(col, a * (.5 + .5 * hsh('al', i, jit)))); ctx.fill()
    ctx.restore()

def speed_lines_h(ctx, a, t, y0=0, y1=H, col=WHITE, n=40):
    if a <= 0: return
    for i in range(n):
        jit = math.floor(t * 30)
        y = y0 + (y1 - y0) * hsh('hy', i, jit % 4)
        x = W * hsh('hx', i, jit) - 300
        ln = 300 + 700 * hsh('hl', i)
        ctx.new_path(); rrect(ctx, x, y, ln, 6 + 10 * hsh('hw', i), 4)
        src(ctx, alpha(col, a * (.35 + .5 * hsh('ha', i)))); ctx.fill()

def confetti(ctx, t0, t, n=70, area=(0, 0, W, H), gravity=900):
    if t < t0: return
    dt = t - t0
    cols = [hexc('#ff4f7b'), hexc('#ffd21f'), hexc('#5cc8ff'), hexc('#7ef29a'), hexc('#b47cff'), hexc('#ff8a3d')]
    for i in range(n):
        x = area[0] + area[2] * hsh('cx', i) + (hsh('cvx', i) - .5) * 300 * dt
        y = area[1] - 50 - 400 * hsh('cy', i) + (-500 * hsh('cvy', i)) * dt + gravity * .5 * dt * dt * (0.4 + .6 * hsh('cg', i))
        if y > area[1] + area[3] + 60: continue
        sz = 16 + 14 * hsh('cs', i)
        ctx.save(); ctx.translate(x, y); ctx.rotate(dt * (4 + 6 * hsh('cr', i)) + i)
        sq = abs(math.cos(dt * (5 + 3 * hsh('cf', i)) + i))
        ctx.scale(1, .25 + .75 * sq)
        ctx.new_path(); ctx.rectangle(-sz / 2, -sz / 2, sz, sz); src(ctx, cols[i % len(cols)]); ctx.fill_preserve()
        ctx.set_line_width(3); src(ctx, INK); ctx.stroke()
        ctx.restore()

def impact_burst(ctx, x, y, r, a, col=hexc('#fff3a6'), n=12):
    if a <= 0: return
    ctx.new_path()
    for i in range(n * 2):
        ang = TAU * i / (n * 2)
        rr = r if i % 2 == 0 else r * .55
        (ctx.move_to if i == 0 else ctx.line_to)(x + math.cos(ang) * rr, y + math.sin(ang) * rr)
    ctx.close_path()
    ctx.push_group(); src(ctx, col); ctx.fill_preserve(); ctx.set_line_width(8); src(ctx, INK); ctx.stroke()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(a)

def onomatopoeia(ctx, s, x, y, size, a, rot=0.0, col=hexc('#ffd21f')):
    if a <= 0: return
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot)
    ctx.push_group(); text_center(ctx, s, 0, 0, size, col); ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
    ctx.restore()
