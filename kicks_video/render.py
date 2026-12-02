"""Frame renderer (pycairo + numpy bloom) -> raw BGRA frames piped to ffmpeg."""
import math, os, sys, subprocess
import numpy as np
import cairo
from scipy.ndimage import uniform_filter
import rig
import desert
import timeline as TL
from timeline import COL, PANELS, W_, H_, FPS

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = "Inter Display Black"
BODY = "Inter"
CAP_Y = 1440
PALC = {"blue": COL["blue"], "red": COL["red"], "gold": COL["gold"], "white": COL["white"], "ice": COL["ice"]}


def sm(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)


def fade(t, t0, t1, fi=0.15, fo=0.15):
    if t < t0 or t >= t1: return 0.0
    return min(sm((t - t0) / fi) if fi > 0 else 1.0, sm((t1 - t) / fo) if fo > 0 else 1.0)


def popscale(age, dur=0.2):
    if age < 0: return 0.0
    if age >= dur: return 1.0
    u = age / dur
    return 0.55 + 0.45 * (1 - (1 - u) ** 3) + 0.18 * math.sin(math.pi * u)


# ----------------------------------------------------------------------------- backgrounds
def make_bg(kind):
    h, w = H_, W_
    y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None, :]
    base = np.zeros((h, w, 3), np.float32)
    top, bot = np.array([0.035, 0.04, 0.08]), np.array([0.012, 0.014, 0.03])
    base += top * (1 - y)[..., None] + bot * y[..., None]

    def glow(cx, cy, r, col, k):
        d = np.sqrt(((x * w - cx) / r) ** 2 + ((y * h - cy) / r) ** 2)
        return (np.exp(-d * d * 1.6) * k)[..., None] * np.array(col)[None, None, :]
    tints = {"neutral": [(540, 900, 900, (0.30, 0.22, 0.55), 0.22)],
             "red": [(540, 950, 950, (0.75, 0.12, 0.06), 0.26)],
             "blue": [(540, 950, 950, (0.08, 0.30, 0.85), 0.26)],
             "split": [(540, 590, 650, (0.08, 0.30, 0.85), 0.26), (540, 1100, 650, (0.75, 0.12, 0.06), 0.26)]}
    for g in tints[kind]: base += glow(*g)
    # diagonal energy lines
    diag = ((x * w * 0.94 + y * h * 0.34) % 90) < 2.0
    base += diag[..., None] * 0.012
    # vignette
    v = np.sqrt((x - 0.5) ** 2 * 1.6 + (y - 0.5) ** 2)
    base *= (1 - 0.65 * np.clip(v - 0.25, 0, 1))[..., None]
    rng = np.random.default_rng(7)
    base += rng.normal(0, 0.0035, (h, w, 1))  # fine dither to prevent banding
    img = np.clip(base * 255, 0, 255).astype(np.uint8)
    bgra = np.dstack([img[..., 2], img[..., 1], img[..., 0], np.full((h, w), 255, np.uint8)])
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, buffer=surf.get_data())[:, :w] = bgra
    surf.mark_dirty()
    return surf


BG = {}
WORLD = {}
WORLD_RECT = {"full": (-160, -120, 1400, 2160, 1.5), "top": (-60, 270, 1200, 635, 1.0),
              "bottom": (-60, 792, 1200, 620, 1.0)}


def init_worker():
    for pn, (x0, y0, w, h, sc) in WORLD_RECT.items():
        P = PANELS[pn]
        WORLD[pn] = desert.build(x0, y0, w, h, sc, P["ground"], P["U"], P["cx"])


def draw_world(ctx, pn):
    x0, y0, w, h, sc = WORLD_RECT[pn]
    ctx.save(); ctx.translate(x0, y0); ctx.scale(1 / sc, 1 / sc)
    ctx.set_source_surface(WORLD[pn], 0, 0); ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint(); ctx.restore()


# ----------------------------------------------------------------------------- text helpers
def font(ctx, size, face=HEAD):
    ctx.select_font_face(face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)


def text_w(ctx, s, size, face=HEAD):
    font(ctx, size, face); return ctx.text_extents(s).x_advance


INK = (0.16, 0.08, 0.04)


def text(ctx, s, x, y, size, col, align="c", outline=0.0, alpha=1.0, scale=1.0, face=HEAD, glow=0.0,
         ocol=INK, shadow=True):
    """Cartoon game-UI text: gradient fill, optional white inner rim (glow>0), dark outline, drop shadow."""
    if alpha <= 0.003 or scale <= 0: return
    ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale)
    font(ctx, size, face)
    adv = ctx.text_extents(s).x_advance
    x0 = -adv / 2 if align == "c" else (0 if align == "l" else -adv)
    yb = size * 0.36
    inner = max(2.5, size * 0.05) if glow > 0 else 0.0
    ow = outline + inner
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if shadow:
        ctx.move_to(x0, yb + size * 0.07); ctx.text_path(s)
        ctx.set_source_rgba(*INK, 0.55 * alpha); ctx.set_line_width(ow * 2 + 2); ctx.stroke_preserve(); ctx.fill()
    ctx.move_to(x0, yb); ctx.text_path(s)
    if ow > 0:
        ctx.set_source_rgba(*ocol, alpha); ctx.set_line_width(ow * 2); ctx.stroke_preserve()
    if inner > 0:
        ctx.set_source_rgba(1, 1, 1, alpha); ctx.set_line_width(inner * 2); ctx.stroke_preserve()
    lum = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2]
    g = cairo.LinearGradient(0, -size * 0.38, 0, size * 0.38)
    g.add_color_stop_rgba(0, *tuple(c + (1 - c) * (0.45 if lum < 0.9 else 0) for c in col), alpha)
    g.add_color_stop_rgba(0.55, *col, alpha)
    g.add_color_stop_rgba(1, *tuple(c * (0.82 if lum < 0.9 else 0.92) for c in col), alpha)
    ctx.set_source(g); ctx.fill()
    ctx.restore()


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def pill(ctx, s, x, y, size, col, alpha=1.0, align="c", face=HEAD, fill_a=0.95, scale=1.0, textcol=None):
    """Cream game badge with team-colour rim and dark outline."""
    if alpha <= 0.003: return
    ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale)
    w = text_w(ctx, s, size, face) + size * 1.1; h = size * 1.6
    x0 = -w / 2 if align == "c" else (0 if align == "l" else -w)
    rrect(ctx, x0 + 3, -h / 2 + 6, w, h, h / 2); ctx.set_source_rgba(*INK, 0.35 * alpha); ctx.fill()
    rrect(ctx, x0, -h / 2, w, h, h / 2)
    ctx.set_source_rgba(*INK, alpha); ctx.set_line_width(9); ctx.stroke_preserve()
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(5); ctx.stroke_preserve()
    g = cairo.LinearGradient(0, -h / 2, 0, h / 2)
    g.add_color_stop_rgba(0, 1, 0.99, 0.95, fill_a * alpha); g.add_color_stop_rgba(1, 0.97, 0.90, 0.78, fill_a * alpha)
    ctx.set_source(g); ctx.fill()
    text(ctx, s, x0 + w / 2, 0, size, textcol or INK, alpha=alpha, face=face, shadow=False)
    ctx.restore()


def arrowhead(ctx, tip, ang, size, col, alpha):
    ctx.save(); ctx.translate(*tip); ctx.rotate(ang)
    ctx.move_to(0, 0); ctx.line_to(-size, -size * 0.6); ctx.line_to(-size * 0.75, 0); ctx.line_to(-size, size * 0.6)
    ctx.close_path(); ctx.set_source_rgba(*col, alpha); ctx.fill(); ctx.restore()


def glow_stroke(ctx, col, alpha, w):
    """Cartoon stroke: dark outline under a coloured line (reads on bright daylight scenes)."""
    ctx.set_source_rgba(*INK, 0.85 * alpha); ctx.set_line_width(w + 5); ctx.stroke_preserve()
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(w); ctx.stroke()


# ----------------------------------------------------------------------------- world
def cam_tf(S, panel, t, shake=(0, 0)):
    z, cx, cy = TL.cam_at(S, panel, t)
    P = PANELS[panel]
    return z, cx, cy, P["cx"] + shake[0], P["cy"] + shake[1]


def to_screen(tf, p):
    z, cx, cy, ox, oy = tf
    return ((p[0] - cx) * z + ox, (p[1] - cy) * z + oy)


def apply_tf(ctx, tf):
    z, cx, cy, ox, oy = tf
    ctx.translate(ox, oy); ctx.scale(z, z); ctx.translate(-cx, -cy)


SHAKE = {"thud": 12, "thud_big": 24, "clash": 30, "crack": 20, "punch": 4, "catch": 7}
RING = {"thud": (1.0, 0.45), "thud_big": (1.5, 0.6), "clash": (1.4, 1.2), "crack": (1.3, 0.55),
        "punch": (0.45, 0.3), "catch": (0.6, 0.35)}


def shake_at(t, scene):
    sx = sy = 0.0
    for e in TL.EVENTS:
        if e.get("scene") != scene or e["type"] not in SHAKE or t >= e.get("until", 1e9): continue
        age = t - e["t"]
        if age < 0 or age > 0.8: continue
        amp = SHAKE[e["type"]] * (0.5 if e.get("slow") else 1.0)
        k = 6 if e.get("slow") else 11
        a = amp * math.exp(-age * k)
        sx += a * math.sin(age * 83 + e["t"] * 7); sy += a * math.cos(age * 71 + e["t"] * 3)
    return sx, sy


def draw_floor(ctx, P, pal_col):
    g, U = P["ground"], P["U"]
    x0, y0, w, h = P["clip"]
    hz = g - 0.55 * U
    grad = cairo.LinearGradient(0, hz, 0, y0 + h + 300)
    grad.add_color_stop_rgba(0, *pal_col, 0.0)
    grad.add_color_stop_rgba(0.15, *pal_col, 0.10)
    grad.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    ctx.rectangle(-600, hz, w + 1200, h + 800); ctx.set_source(grad); ctx.fill()
    # spotlight pool
    rg = cairo.RadialGradient(P["cx"], g, 10, P["cx"], g, 3.4 * U)
    rg.add_color_stop_rgba(0, 1, 1, 1, 0.10); rg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.save(); ctx.translate(P["cx"], g); ctx.scale(1, 0.22); ctx.translate(-P["cx"], -g)
    ctx.arc(P["cx"], g, 3.4 * U, 0, 2 * math.pi); ctx.set_source(rg); ctx.fill(); ctx.restore()
    # perspective grid
    vpx, vpy = P["cx"], hz - 2.2 * U
    ctx.set_line_width(1.6)
    for k in range(-14, 15):
        xb = P["cx"] + k * 0.75 * U
        yb = y0 + h + 300
        # line from horizon to bottom along ray from vanishing point
        u0 = (hz - vpy) / (yb - vpy)
        ctx.move_to(vpx + (xb - vpx) * u0, hz); ctx.line_to(xb, yb)
    ctx.set_source_rgba(*pal_col, 0.10); ctx.stroke()
    for k in range(12):
        yy = hz + (0.08 * U) * (1.32 ** k) * 2.2
        ctx.move_to(-600, yy); ctx.line_to(w + 600, yy)
    ctx.set_source_rgba(*pal_col, 0.09); ctx.stroke()
    ctx.move_to(-600, hz); ctx.line_to(w + 600, hz)
    ctx.set_source_rgba(*pal_col, 0.22); ctx.set_line_width(2.5); ctx.stroke()


def draw_shadow(ctx, J, U, ground):
    xs = [J[k][0] for k in ("ftoe", "btoe", "fank", "bank", "hip")]
    lo = min(xs) - 0.2 * U; hi = max(xs) + 0.2 * U
    lift = ground - max(J["fank"][1], J["bank"][1], J["ftoe"][1], J["btoe"][1])
    a = 0.55 * max(0.25, 1 - lift / (2 * U))
    cx, rx = (lo + hi) / 2, max(0.5 * U, (hi - lo) / 2)
    rg = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    rg.add_color_stop_rgba(0, 0, 0, 0, a); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
    ctx.save(); ctx.translate(cx, ground + 0.02 * U); ctx.scale(rx, 0.12 * U)
    ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.set_source(rg); ctx.fill(); ctx.restore()


TRAIL_WIN = {"mt_kick": (0.10, 0.80), "k1_kick": (0.10, 0.62), "k1_combo": (0.40, 0.70),
             "caught_fall": (0.08, 0.30), "kick_checked": (0.10, 0.48)}


def draw_trail(ctx, A, t):
    info = A.phase_info(t)
    if not info: return
    e, p = info
    win = TRAIL_WIN.get(e["move"].name)
    if not win: return
    lo, hi = win
    a, b = max(lo, p - 0.2), min(p, hi)
    if b - a < 0.01: return
    n = 18
    toes, mids = [], []
    for i in range(n + 1):
        pp = a + (b - a) * i / n
        J = rig.fk(e["move"].pose(pp), A.x, A.ground, A.U, A.face)
        toes.append(J["btoe"]); mids.append(TL.joint(J, "shin_b"))
    # fade the whole trail as it ages out of the window
    age_fade = sm((hi + 0.2 - p) / 0.2) if p > hi else 1.0
    pal = rig.PAL[A.pal]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n):
        u = (i + 1) / n
        ctx.move_to(*mids[i]); ctx.line_to(*mids[i + 1]); ctx.line_to(*toes[i + 1]); ctx.line_to(*toes[i]); ctx.close_path()
        ctx.set_source_rgba(1, 1, 1, 0.42 * u * u * age_fade); ctx.fill()
    for off, wmul, col, al in ((0.0, 1.0, pal["core"], 0.75), (0.0, 0.55, (1, 1, 1), 1.0)):
        for i in range(n):
            u = (i + 1) / n
            ctx.move_to(*toes[i]); ctx.line_to(*toes[i + 1])
            ctx.set_source_rgba(*col, al * u * age_fade); ctx.set_line_width((3 + 0.13 * A.U * u) * wmul); ctx.stroke()
    # streak lines (speed lines) trailing the shin
    for k, f in enumerate((0.35, 0.7)):
        pts = [(m[0] + (t_[0] - m[0]) * f, m[1] + (t_[1] - m[1]) * f) for m, t_ in zip(mids, toes)]
        for i in range(n // 3, n):
            u = (i + 1) / n
            ctx.move_to(*pts[i]); ctx.line_to(*pts[i + 1])
            ctx.set_source_rgba(1, 1, 1, 0.8 * u * age_fade); ctx.set_line_width(2.5); ctx.stroke()


def star_path(ctx, x, y, r0, r1, n, rot):
    ctx.new_path()
    for i in range(2 * n):
        rr = r1 if i % 2 == 0 else r0
        a = rot + i * math.pi / n
        ctx.line_to(x + math.cos(a) * rr, y + math.sin(a) * rr)
    ctx.close_path()


def draw_impacts(ctx, t, S, panel):
    for e in TL.EVENTS:
        if e.get("scene") != S.name or e.get("panel") != panel or e["type"] not in RING: continue
        if t >= e.get("until", 1e9): continue
        age = t - e["t"]
        k, life = RING[e["type"]]
        rate = 0.45 if e.get("slow") else 1.0
        ae = age * rate
        if ae < 0 or ae > life * 1.6: continue
        x, y = e["pos"]; U = PANELS[panel]["U"]
        u = min(1.0, ae / life)
        team = rig.PAL[e.get("pal", "gray")]["core"]
        accent = (0.65, 0.88, 1.0) if e["type"] == "crack" else ((1.0, 0.80, 0.15) if e["type"] in ("clash", "thud_big", "thud") else (1, 0.95, 0.7))
        if u < 1:
            # comic starburst (pops then shrinks)
            sc = (0.6 + 0.6 * math.sin(min(1, u * 3) * math.pi / 2)) * (1 - u) ** 0.6
            if e["type"] == "crack": sc *= 0.55 * (1 - u)      # keep the cracked shin visible
            if e["type"] != "punch" or u < 0.6:
                star_path(ctx, x, y, U * k * 0.28 * sc, U * k * 0.62 * sc, 10, e["t"] * 5)
                ctx.set_source_rgba(*INK, 0.9 * (1 - u)); ctx.set_line_width(6); ctx.stroke_preserve()
                ctx.set_source_rgba(*accent, (1 - u) ** 0.8); ctx.fill()
                star_path(ctx, x, y, U * k * 0.14 * sc, U * k * 0.38 * sc, 10, e["t"] * 5 + 0.3)
                ctx.set_source_rgba(1, 1, 1, (1 - u) ** 0.8); ctx.fill()
            # white shock rings
            for j in range(2):
                uj = u * 1.1 - j * 0.18
                if uj <= 0 or uj >= 1: continue
                r = U * k * (0.3 + 1.5 * (1 - (1 - uj) ** 2))
                ctx.save(); ctx.translate(x, y); ctx.scale(1, 0.75); ctx.arc(0, 0, r, 0, 2 * math.pi); ctx.restore()
                ctx.set_source_rgba(1, 1, 1, 0.9 * (1 - uj)); ctx.set_line_width(max(2, 0.08 * U * k * (1 - uj))); ctx.stroke()
            # speed streaks
            if e["type"] != "punch":
                for j in range(10):
                    ang = j * 2.399 + e["t"] * 3
                    r0 = U * k * (0.35 + 1.1 * u); r1 = r0 + U * k * 0.5 * (1 - u)
                    ctx.move_to(x + math.cos(ang) * r0, y + math.sin(ang) * r0)
                    ctx.line_to(x + math.cos(ang) * r1, y + math.sin(ang) * r1)
                glow_stroke(ctx, (1, 1, 1), 0.9 * (1 - u), 4)
        # sand dust puffs for heavy hits / falls
        if e["type"] in ("thud_big", "clash", "catch") or (e["type"] == "thud" and e.get("slow")):
            g = PANELS[panel]["ground"]
            ud = min(1.0, ae / (life * 1.6))
            for j in range(7):
                dx = (j - 3) * 0.32 * U * (0.6 + ud)
                rr = 0.18 * U * (0.6 + 1.6 * ud) * (1.2 - abs(j - 3) * 0.12)
                ctx.arc(x * 0.3 + (x if e["type"] != "thud_big" else x) * 0.7 + dx, g - rr * 0.5 - ud * 0.25 * U, rr, 0, 2 * math.pi)
                ctx.set_source_rgba(0.96, 0.86, 0.66, 0.55 * (1 - ud)); ctx.fill()
        # porcelain shards on the checked kick
        if e["type"] == "crack":
            ud = min(1.0, ae / (life * 1.6))
            import random as _r
            rnd = _r.Random(int(e["t"] * 1000))
            for j in range(16):
                ang = rnd.uniform(-math.pi, math.pi * 0.1)
                sp = rnd.uniform(1.2, 3.2) * U
                px = x + math.cos(ang) * sp * ud
                py = y + math.sin(ang) * sp * ud + 2.5 * U * ud * ud
                sz = rnd.uniform(0.04, 0.09) * U
                rot = rnd.uniform(0, 6) + ud * rnd.uniform(-12, 12)
                ctx.save(); ctx.translate(px, py); ctx.rotate(rot)
                ctx.move_to(-sz, -sz * 0.4); ctx.line_to(sz * 0.8, -sz * 0.7); ctx.line_to(sz * 0.5, sz * 0.8); ctx.close_path()
                ctx.restore()
                col = rig.PAL["blue"]["core"] if j % 2 else (0.98, 0.97, 0.95)
                ctx.set_source_rgba(*INK, 0.8 * (1 - ud)); ctx.set_line_width(2); ctx.stroke_preserve()
                ctx.set_source_rgba(*col, 1 - ud); ctx.fill()


def mix(c1, c2, u):
    return tuple(a + (b - a) * u for a, b in zip(c1, c2))


def kick_front(A, t):
    info = A.phase_info(t)
    if not info: return False
    e, p = info
    if e["move"].name in ("mt_kick", "k1_kick", "kick_checked", "caught_fall"): return 0.08 < p < 0.97
    if e["move"].name == "k1_combo": return 0.36 < p < 0.97
    if e["move"].name in ("clinch_knee", "elbow"): return 0.1 < p < 0.95
    return False


def cracks_for(S, A, t):
    out = {}
    for o in S.ov:
        if o["kind"] == "crack" and o["actor"] is A:
            for (a, b) in o["wins"]:
                if a <= t < b:
                    out[o["part"]] = (min(1.0, (t - a) / o.get("grow", 0.12)) * o.get("amount", 1.0), o["seed"])
    return out


def highlights_for(S, A, t):
    parts, a = [], 0.0
    for o in S.ov:
        if o["kind"] == "callout" and o["actor"] is A:
            f = fade(t, o["t0"], o["t1"])
            if f > 0:
                parts += o["parts"]; a = max(a, f * (0.55 + 0.3 * math.sin(t * 12)))
    return parts, a


def bloom(frame_ctx, layer, strength=0.95):
    small = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_ // 4, H_ // 4)
    c = cairo.Context(small); c.scale(0.25, 0.25); c.set_source_surface(layer, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD); c.paint()
    small.flush()
    st = small.get_stride()
    arr = np.ndarray((H_ // 4, st // 4, 4), np.uint8, buffer=small.get_data())
    a = arr[:, :W_ // 4].astype(np.float32)
    b1 = uniform_filter(uniform_filter(a, (5, 5, 1)), (5, 5, 1))
    b2 = uniform_filter(uniform_filter(b1, (21, 21, 1)), (21, 21, 1))
    out = np.clip(b1 * 0.45 + b2 * 0.35, 0, 255)
    arr[:, :W_ // 4] = out.astype(np.uint8)
    small.mark_dirty()
    frame_ctx.save(); frame_ctx.scale(4, 4)
    frame_ctx.set_source_surface(small, 0, 0); frame_ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
    frame_ctx.set_operator(cairo.OPERATOR_ADD); frame_ctx.paint_with_alpha(strength)
    frame_ctx.restore()


# ----------------------------------------------------------------------------- UI pieces
def draw_title(ctx, S, t):
    if S.title is None: return
    y = 252
    if S.title == "vs":
        spans = [("K-1", COL["blue"]), ("  vs  ", (1, 1, 1)), ("MUAY THAI", COL["red"])]
        size = 84
    else:
        spans = [(s, PALC[c]) for s, c in S.title]; size = 76
    ws = [text_w(ctx, s, size) for s, _ in spans]
    x = 540 - sum(ws) / 2
    age = t - S.t0
    sc = 1.0 if S.title == "vs" else popscale(age - 0.1, 0.25)
    for (s, c), w in zip(spans, ws):
        text(ctx, s, 540 + (x + w / 2 - 540) * sc, y, size, c, outline=5, glow=10 if c != (1, 1, 1) else 0, scale=sc)
        x += w
    # underline bar
    tw = sum(ws) * sc
    g = cairo.LinearGradient(540 - tw / 2, 0, 540 + tw / 2, 0)
    c1 = spans[0][1]; c2 = spans[-1][1]
    g.add_color_stop_rgba(0, *c1, 0); g.add_color_stop_rgba(0.2, *c1, 0.9)
    g.add_color_stop_rgba(0.8, *c2, 0.9); g.add_color_stop_rgba(1, *c2, 0)
    ctx.rectangle(540 - tw / 2, y + 52, tw, 5); ctx.set_source(g); ctx.fill()


def draw_meter(ctx, o, t, S):
    a = fade(t - S.t0, o["t0"], o["t1"], 0.25, 0.2)
    if a <= 0: return
    pal = o["actor"].pal
    col = COL[pal]
    lt = t - S.t0
    if o["panel"] == "full":
        x0, y0, bw = 70, 345, 330
    else:
        P = PANELS[o["panel"]]; x0, y0, bw = 690, P["clip"][1] + 34, 250
    for k, (lab, val) in enumerate((("POWER", o["power"]), ("SPEED", o["speed"]))):
        y = y0 + k * 42
        u = sm((lt - o["tf"] - k * 0.12) / 0.6)
        v = val * u * (1 + 0.04 * math.sin(max(0, lt - o["tf"]) * 9) * (1 - u))
        text(ctx, lab, x0, y, 26, (0.85, 0.88, 0.95), align="l", face=BODY, alpha=a, outline=2)
        bx = x0 + 120
        rrect(ctx, bx, y - 11, bw, 22, 11); ctx.set_source_rgba(*INK, 0.9 * a); ctx.set_line_width(5); ctx.stroke_preserve()
        ctx.set_source_rgba(0.12, 0.08, 0.06, 0.45 * a); ctx.fill()
        if v > 0.01:
            g = cairo.LinearGradient(bx, 0, bx + bw, 0)
            g.add_color_stop_rgba(0, *mix(col, (0, 0, 0), 0.3), a); g.add_color_stop_rgba(1, *mix(col, (1, 1, 1), 0.35), a)
            rrect(ctx, bx, y - 11, bw * v, 22, 11)
            for gw, ga in ((16, 0.10), (8, 0.2)):
                ctx.set_source_rgba(*col, ga * a); ctx.set_line_width(gw); ctx.stroke_preserve()
            ctx.set_source(g); ctx.fill()
        # segment ticks
        for i in range(1, 10):
            ctx.rectangle(bx + bw * i / 10 - 1, y - 11, 2, 22)
        ctx.set_source_rgba(0, 0, 0, 0.35 * a); ctx.fill()


def draw_speed(ctx, o, t, S, panel):
    a = fade(t - S.t0, o["t0"], o["t1"], 0.08, 0.08)
    if a <= 0: return
    P = PANELS[panel]
    x, y = 1010, (350 if panel == "full" else P["clip"][1] + 40)
    s = o["text"]
    if s == "FREEZE":
        pill(ctx, "FREEZE", x, y, 34, COL["ice"], a, align="r")
    else:
        pill(ctx, "SLOW-MO  " + s, x, y, 34, COL["gold"], a, align="r")


def draw_replay_frame(ctx, t, o, S):
    a = fade(t - S.t0, o["t0"], o["t1"], 0.1, 0.2)
    if a <= 0: return
    col = COL[S.color] if S.color in COL else COL["gold"]
    x0, y0, x1, y1 = 34, 415, 1046, 1335
    L = 70
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        ctx.move_to(cx + dx * L, cy); ctx.line_to(cx, cy); ctx.line_to(cx, cy + dy * L)
        glow_stroke(ctx, (1, 1, 1), 0.8 * a, 4)
    # REC dot + REPLAY label
    blink = 0.5 + 0.5 * math.sin(t * 8)
    ctx.arc(x0 + 32, y0 + 40, 11, 0, 2 * math.pi); ctx.set_source_rgba(1, 0.2, 0.2, a * (0.4 + 0.6 * blink)); ctx.fill()
    text(ctx, "REPLAY", x0 + 52, y0 + 40, 30, (1, 1, 1), align="l", alpha=a, face=HEAD, outline=3)


def draw_rot_arrow(ctx, c, r, t, col, a, face=1):
    start = t * 4.0
    ctx.new_path()
    ctx.save(); ctx.translate(*c); ctx.scale(1, 0.55)
    ctx.arc(0, 0, r, start, start + 4.6)
    ctx.restore()
    glow_stroke(ctx, col, a, 6)
    ang = start + 4.6
    tip = (c[0] + math.cos(ang) * r, c[1] + math.sin(ang) * r * 0.55)
    tang = math.atan2(math.cos(ang) * 0.55, -math.sin(ang))
    arrowhead(ctx, tip, tang, 26, col, a)


def draw_callout(ctx, o, t, S, tf_by_panel, J_by_actor):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"])
    if a <= 0: return
    A = o["actor"]; tf = tf_by_panel[A.panel]; J = J_by_actor[id(A)]
    jp = to_screen(tf, TL.joint(J, o["joint"]))
    col = COL["gold"]
    ly = 560
    sc = popscale(lt - o["t0"], 0.22)
    # leader line
    prog = sm((lt - o["t0"]) / 0.3)
    lx = 540
    ex, ey = lx + (jp[0] - lx) * prog, ly + 40 + (jp[1] - ly - 40) * prog
    if o.get("arrow") not in ("through",):
        ctx.move_to(lx, ly + 40); ctx.line_to(ex, ey)
        ctx.set_dash([10, 8], -lt * 60); glow_stroke(ctx, col, 0.8 * a, 3); ctx.set_dash([])
        ctx.arc(jp[0], jp[1], 12 + 4 * math.sin(lt * 10), 0, 2 * math.pi); glow_stroke(ctx, col, a * prog, 4)
    arrow = o.get("arrow")
    U = A.U * tf[0]
    if arrow == "rot":
        draw_rot_arrow(ctx, jp, 0.55 * U, lt, col, a * prog)
    elif arrow == "swing":
        sh = to_screen(tf, J["sho"])
        f = A.face
        r = 1.05 * U
        a0 = math.radians(-60 if f > 0 else -120); a1 = math.radians(100 if f < 0 else 80) if True else 0
        # sweep from up-front down to back
        start, end = (-1.2, 2.3) if f > 0 else (math.pi + 1.2, math.pi - 2.3)
        cur = start + (end - start) * sm((lt - o["t0"]) / 0.8)
        ctx.new_path()
        if f > 0: ctx.arc(sh[0], sh[1], r, start, cur)
        else: ctx.arc_negative(sh[0], sh[1], r, start, cur)
        glow_stroke(ctx, col, a, 7)
        tip = (sh[0] + math.cos(cur) * r, sh[1] + math.sin(cur) * r)
        tang = cur + (math.pi / 2 if f > 0 else -math.pi / 2)
        arrowhead(ctx, tip, tang, 28, col, a)
    elif arrow == "through":
        y = jp[1]
        x0 = jp[0] - 0.8 * U * A.face
        x1 = jp[0] + 3.2 * U * A.face * sm((lt - o["t0"]) / 0.6)
        ctx.move_to(x0, y); ctx.line_to(x1, y); glow_stroke(ctx, col, a, 10)
        arrowhead(ctx, (x1, y), 0 if A.face > 0 else math.pi, 40, col, a)
    elif arrow == "return":
        hp = to_screen(tf, J["hip"])
        ctx.move_to(*jp); ctx.curve_to(jp[0], jp[1] + 0.8 * U, hp[0] + 0.5 * U * A.face, hp[1] + 1.4 * U, hp[0], hp[1] + 1.3 * U)
        glow_stroke(ctx, col, a * prog, 6)
        arrowhead(ctx, (hp[0], hp[1] + 1.3 * U), math.pi if A.face > 0 else 0, 26, col, a * prog)
    pill(ctx, o["label"], lx, ly, 44, col, a, scale=sc)
    if o.get("mark") == "check":
        draw_sym(ctx, "check", (jp[0], jp[1] - 0.55 * U), a, 1.0)


def draw_sym(ctx, sym, p, a, s=1.0):
    x, y = p
    if sym == "x":
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        r = 34 * s
        ctx.move_to(x - r, y - r); ctx.line_to(x + r, y + r); ctx.move_to(x + r, y - r); ctx.line_to(x - r, y + r)
        ctx.set_source_rgba(0, 0, 0, 0.6 * a); ctx.set_line_width(22 * s); ctx.stroke_preserve()
        glow_stroke(ctx, (1, 0.2, 0.2), a, 11 * s)
    elif sym == "check":
        r = 34 * s
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(x - r, y); ctx.line_to(x - r * 0.25, y + r * 0.7); ctx.line_to(x + r, y - r * 0.8)
        ctx.set_source_rgba(0, 0, 0, 0.6 * a); ctx.set_line_width(22 * s); ctx.stroke_preserve()
        glow_stroke(ctx, COL["green"], a, 11 * s)


def draw_mark(ctx, o, t, S, tf_by_panel, J_by_actor):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"])
    if a <= 0: return
    A = o["actor"]; tf = tf_by_panel[A.panel]; J = J_by_actor[id(A)]
    p = to_screen(tf, TL.joint(J, o["joint"]))
    sc = popscale(lt - o["t0"], 0.2)
    small = o.get("small")
    sym = o["sym"]
    if sym == "target":
        r = (30 if small else 46) * sc
        ctx.save(); ctx.translate(*p); ctx.rotate(lt * 2)
        ctx.arc(0, 0, r, 0, 2 * math.pi); glow_stroke(ctx, COL["gold"], a, 4)
        for k in range(4):
            ctx.save(); ctx.rotate(k * math.pi / 2)
            ctx.move_to(r * 0.55, 0); ctx.line_to(r * 1.35, 0); glow_stroke(ctx, COL["gold"], a, 4); ctx.restore()
        ctx.restore()
        if o.get("label"):
            dx = -1 if A.face < 0 else 1
            pill(ctx, o["label"], p[0] + dx * (r + 20) + (90 if dx > 0 else -90) * 0 + (r + 70) * dx * 0.6, p[1],
                 26 if small else 34, COL["gold"], a, align="l" if dx > 0 else "l")
    elif sym == "x":
        draw_sym(ctx, "x", p, a, sc)
        if o.get("label"):
            pill(ctx, o["label"], p[0], p[1] + 85, 34, (1, 0.25, 0.25), a, scale=sc)
    elif sym == "eye":
        y = p[1] - 105 * sc
        ctx.save(); ctx.translate(p[0], y); ctx.scale(sc, sc)
        ctx.move_to(-48, 0); ctx.curve_to(-20, -32, 20, -32, 48, 0); ctx.curve_to(20, 32, -20, 32, -48, 0)
        glow_stroke(ctx, COL["gold"], a, 5)
        ctx.arc(0, 0, 13, 0, 2 * math.pi); ctx.set_source_rgba(*COL["gold"], a); ctx.fill(); ctx.restore()
        if o.get("label"): pill(ctx, o["label"], p[0], y - 70, 34, COL["gold"], a, scale=sc)
    elif sym == "?":
        bob = 6 * math.sin(lt * 8)
        text(ctx, "?", p[0], p[1] - 80 + bob, 96, COL["gold"], outline=5, glow=12, alpha=a, scale=sc)


def draw_pop(ctx, o, t, S):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"], 0.06, 0.12)
    if a <= 0: return
    sc = popscale(lt - o["t0"], 0.22)
    if o["kind"] == "pop":
        size = o["size"]
        while text_w(ctx, o["text"], size) > 1000: size -= 4
        text(ctx, o["text"], 540, o["y"], size, o["color"], outline=7, glow=14, alpha=a, scale=sc)
    else:  # pop2: two-tone two lines
        text(ctx, o["a"], 540, o["y"] - 52, o["size"], COL["blue"], outline=7, glow=14, alpha=a, scale=sc)
        sc2 = popscale(lt - o["t0"] - 0.35, 0.22)
        text(ctx, o["b"], 540, o["y"] + 48, int(o["size"] * 1.3), COL["red"], outline=7, glow=14,
             alpha=a * (1 if sc2 > 0 else 0), scale=sc2)


def draw_ppop(ctx, o, t, S):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"], 0.06, 0.12)
    if a <= 0: return
    P = PANELS[o["panel"]]
    sc = popscale(lt - o["t0"], 0.22)
    words = o["text"].split()
    size = 46
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_w(ctx, trial, size) > 330 and cur: lines.append(cur); cur = w
        else: cur = trial
    lines.append(cur)
    x, y = 885, P["clip"][1] + 230 - (len(lines) - 1) * 27
    if o.get("sym") == "x":
        draw_sym(ctx, "x", (x, y - 75), a, 0.9 * sc)
    for i, ln in enumerate(lines):
        text(ctx, ln, x, y + i * 54, size, o["color"], outline=5, glow=10, alpha=a, scale=sc)


def draw_chip(ctx, o, t, S):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"], 0.05, 0.15)
    if a <= 0: return
    sc = popscale(lt - o["t0"], 0.18)
    if o.get("panel"):
        P = PANELS[o["panel"]]; x, y = 885, P["clip"][1] + 150 + o["idx"] * 78
        size = 40
    else:
        x, y = 920, 720 + o["idx"] * 100; size = 52
    pill(ctx, o["text"], x, y, size, o["color"], a, scale=sc)


def draw_stamp(ctx, o, t, S):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"], 0.04, 0.12)
    if a <= 0: return
    age = lt - o["t0"]
    sc = 1.0 + 0.8 * (1 - sm(age / 0.14))
    ctx.save(); ctx.translate(540, o["y"]); ctx.rotate(-0.12); ctx.scale(sc, sc)
    size = 120
    w = text_w(ctx, o["text"], size) + 80; h = 170
    rrect(ctx, -w / 2, -h / 2, w, h, 22)
    ctx.set_source_rgba(0.02, 0.03, 0.06, 0.75 * a); ctx.fill_preserve()
    glow_stroke(ctx, o["color"], a, 9)
    text(ctx, o["text"], 0, 0, size, o["color"], outline=4, alpha=a, glow=12)
    ctx.restore()


def draw_tags(ctx, S, t):
    pill(ctx, "K-1", 330, 1300, 36, COL["blue"], 1.0)
    pill(ctx, "MUAY THAI", 750, 1300, 36, COL["red"], 1.0)


def draw_bigarc(ctx, o, t, S, tf, J):
    lt = t - S.t0
    a = fade(lt, o["t0"], o["t1"], 0.05, 0.25)
    if a <= 0: return
    hp = to_screen(tf, J["hip"])
    U = o["actor"].U * tf[0]
    u = sm((lt - o["t0"]) / 0.35)
    r = 2.0 * U
    start = math.radians(-150); end = start + math.radians(230) * u
    ctx.new_path(); ctx.arc(hp[0], hp[1] - 0.2 * U, r, start, end)
    glow_stroke(ctx, COL["gold"], a * 0.9, 16)
    ctx.new_path(); ctx.arc(hp[0], hp[1] - 0.2 * U, r * 0.9, start, end)
    glow_stroke(ctx, (1, 1, 1), a * 0.6, 4)


def draw_frost(ctx, o, t, S):
    a = fade(t - S.t0, o["t0"], o["t1"], 0.15, 0.05) * 0.8
    if a <= 0: return
    for (x0, y0, x1, y1) in ((0, 0, 0, 240), (0, H_, 0, H_ - 240)):
        pass
    g = cairo.RadialGradient(540, 900, 500, 540, 900, 1250)
    g.add_color_stop_rgba(0, *COL["ice"], 0); g.add_color_stop_rgba(1, *COL["ice"], 0.35 * a)
    ctx.rectangle(0, 0, W_, H_); ctx.set_source(g); ctx.fill()


def draw_split_chrome(ctx, S, t):
    for name, col, lab in (("top", COL["blue"], "K-1"), ("bottom", COL["red"], "MUAY THAI")):
        x, y, w, h = PANELS[name]["clip"]
        rrect(ctx, 22, y + 4, W_ - 44, h - 8, 26)
        glow_stroke(ctx, col, 0.75, 3)
        pill(ctx, lab, 46, y + 40, 32, col, 1.0, align="l")
    # divider + VS badge
    y = 848
    ctx.arc(540, y, 40, 0, 2 * math.pi); ctx.set_source_rgba(0.02, 0.03, 0.06, 1); ctx.fill_preserve()
    g = cairo.LinearGradient(500, y - 40, 580, y + 40)
    g.add_color_stop_rgb(0, *COL["blue"]); g.add_color_stop_rgb(1, *COL["red"])
    ctx.set_source(g); ctx.set_line_width(5); ctx.stroke()
    text(ctx, "VS", 540, y, 36, (1, 1, 1), shadow=False)


def draw_dim(ctx, o, t, S):
    a = fade(t - S.t0, o["t0"], o["t1"], 0.25, 0.25)
    if a <= 0: return
    x, y, w, h = PANELS[o["panel"]]["clip"]
    rrect(ctx, 22, y + 4, W_ - 44, h - 8, 26)
    ctx.set_source_rgba(0, 0, 0, 0.55 * a); ctx.fill()


# ----------------------------------------------------------------------------- captions
def active_chunk(t):
    for c in TL.CHUNKS:
        if c["t_show"] <= t < c["t_hide"]: return c
    return None


def draw_captions(ctx, t):
    c = active_chunk(t)
    if not c: return
    ws = c["words"]
    age = t - c["t_show"]
    a = min(1.0, sm(age / 0.06), sm((c["t_hide"] - t) / 0.08))
    sc = popscale(age, 0.16)
    size = 88
    labels = [w["w"].upper().rstrip(",.:") for w in ws]
    space = size * 0.28
    widths = [text_w(ctx, s, size) for s in labels]
    lines = [list(range(len(ws)))]
    total = sum(widths) + space * (len(ws) - 1)
    if total > 960:
        best = None
        for k in range(1, len(ws)):
            w1 = sum(widths[:k]) + space * (k - 1); w2 = sum(widths[k:]) + space * (len(ws) - k - 1)
            m = max(w1, w2)
            if best is None or m < best[0]: best = (m, k)
        lines = [list(range(best[1])), list(range(best[1], len(ws)))]
    ys = [CAP_Y] if len(lines) == 1 else [CAP_Y - 49, CAP_Y + 49]
    # current word
    cur = None
    for i, w in enumerate(ws):
        nxt = ws[i + 1]["s"] if i + 1 < len(ws) else w["e"] + 0.3
        if w["s"] - 0.02 <= t < max(nxt, w["e"]): cur = i
    def wscale(i):
        if i != cur: return 1.0
        return 1.0 + 0.12 * min(1.0, (t - ws[i]["s"] + 0.02) / 0.08)
    for li, idxs in enumerate(lines):
        lw0 = sum(widths[i] for i in idxs) + space * (len(idxs) - 1)
        scale_fit = min(1.0, 960 / (lw0 * 1.06))
        lw = (sum(widths[i] * wscale(i) for i in idxs) + space * (len(idxs) - 1)) * scale_fit
        x = 540 - lw / 2
        for i in idxs:
            ws_i = wscale(i)
            wpx = widths[i] * scale_fit * ws_i
            cx = x + wpx / 2
            is_cur = (i == cur)
            col = PALC[ws[i]["col"]] if is_cur else (1, 1, 1)
            alpha = a if (cur is None or i <= cur) else a * 0.85
            text(ctx, labels[i], 540 + (cx - 540) * sc, CAP_Y + (ys[li] - CAP_Y) * sc - (5 if is_cur else 0), size,
                 col, outline=8, alpha=alpha, scale=sc * scale_fit * ws_i, glow=10 if is_cur else 0)
            x += wpx + space * scale_fit


def draw_transition(ctx, t):
    for S in TL.SCENES[1:]:
        tb = S.t0
        if abs(t - tb) < 0.2:
            u = (t - (tb - 0.2)) / 0.4
            col = PALC.get(S.color, COL["gold"]) if S.color != "white" else COL["gold"]
            x = -2300 + u * 4600
            sl = 700
            for off, alpha, wdt in ((0, 0.92, 2000), (-60, 0.9, 40), (2040, 0.9, 30)):
                ctx.move_to(x + off, 0); ctx.line_to(x + off + wdt, 0); ctx.line_to(x + off + wdt - sl, H_)
                ctx.line_to(x + off - sl, H_); ctx.close_path()
                c = col if off == 0 else (1, 1, 1)
                ctx.set_source_rgba(*(mix(c, (0, 0, 0), 0.55) if off == 0 else c), alpha); ctx.fill()


def draw_flash(ctx, o, t, S):
    lt = t - S.t0
    if not (o["t0"] <= lt < o["t1"]): return
    u = (lt - o["t0"]) / (o["t1"] - o["t0"])
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.rectangle(0, 0, W_, H_); ctx.set_source_rgba(*o["color"], o["a"] * (1 - u) ** 2); ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)


# ----------------------------------------------------------------------------- frame
def render(t, cover=False):
    S = TL.scene_at(t)
    lt = t - S.t0
    frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
    ctx = cairo.Context(frame)
    if S.mode == "full":
        ctx.set_source_rgb(*desert.SKY_MID); ctx.paint()
    else:
        draw_world(ctx, "full")
        ctx.set_source_rgba(0.10, 0.05, 0.02, 0.30); ctx.paint()
    shake = shake_at(t, S.name)
    panels = ["full"] if S.mode == "full" else ["top", "bottom"]
    tf_by_panel, J_by_actor, actors_by_panel = {}, {}, {}

    def enter(c, pn):
        c.save()
        x, y, w, h = PANELS[pn]["clip"]
        if pn != "full":
            rrect(c, 22, y + 4, W_ - 44, h - 8, 26); c.clip()
        apply_tf(c, tf_by_panel[pn])

    # pass 1: floor, polished-floor reflections, contact shadows
    for pn in panels:
        P = PANELS[pn]
        tf_by_panel[pn] = cam_tf(S, pn, lt, shake)
        pcol = COL["blue"] if pn == "top" else COL["red"] if pn == "bottom" else \
            (COL[S.color] if S.color in ("red", "blue") else (0.6, 0.5, 1.0))
        enter(ctx, pn)
        draw_world(ctx, pn)
        actors = [A for A in S.actors if A.panel == pn and A.visible(lt)]
        actors_by_panel[pn] = actors
        for A in actors:
            J = A.J(lt); J_by_actor[id(A)] = J
            # sun cast shadow: the figure's silhouette projected onto the sand (down-right)
            ctx.push_group()
            ctx.save()
            g_, k_, s_ = A.ground, 0.55, 0.26
            ctx.transform(cairo.Matrix(1, 0, -k_, -s_, k_ * g_, g_ * (1 + s_)))
            rig.draw_fighter(ctx, J, A.U, A.pal, kick_leg_front=kick_front(A, lt))
            ctx.restore()
            pat = ctx.pop_group()
            ctx.set_source_rgba(0.42, 0.30, 0.32, 0.30); ctx.mask(pat)
        for A in actors:
            draw_shadow(ctx, J_by_actor[id(A)], A.U, A.ground)
        ctx.restore()
    # pass 2: glowing motion trails (bloomed), behind the figures
    layer = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
    lc = cairo.Context(layer)
    for pn in panels:
        enter(lc, pn)
        for A in actors_by_panel[pn]: draw_trail(lc, A, lt)
        lc.restore()
    ctx.set_source_surface(layer, 0, 0); ctx.paint()
    bloom(ctx, layer, 0.25)
    # pass 3: porcelain figures (no bloom: glazed ceramic, not neon)
    for pn in panels:
        enter(ctx, pn)
        for A in actors_by_panel[pn]:
            parts, ha = highlights_for(S, A, lt)
            rig.draw_fighter(ctx, J_by_actor[id(A)], A.U, A.pal, kick_leg_front=kick_front(A, lt),
                             highlight=parts or None, hl_alpha=ha, cracks=cracks_for(S, A, lt))
        ctx.restore()
    # pass 4: impacts (bloomed) on top
    layer2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
    l2 = cairo.Context(layer2)
    for pn in panels:
        enter(l2, pn)
        draw_impacts(l2, t, S, pn)
        l2.restore()
    ctx.set_source_surface(layer2, 0, 0); ctx.paint()
    bloom(ctx, layer2, 0.3)
    # ---- UI
    if S.mode == "split":
        for o in S.ov:
            if o["kind"] == "dim": draw_dim(ctx, o, t, S)
        draw_split_chrome(ctx, S, t)
    for o in S.ov:
        k = o["kind"]
        if k == "bigarc": draw_bigarc(ctx, o, t, S, tf_by_panel["full"], J_by_actor[id(o["actor"])])
    if not cover:
        draw_title(ctx, S, t)
    if S.name in ("hook", "loop") and not cover:
        draw_tags(ctx, S, t)
    for o in S.ov:
        k = o["kind"]
        if k == "meter": draw_meter(ctx, o, t, S)
        elif k == "speed" and not cover: draw_speed(ctx, o, t, S, o["panel"])
        elif k == "replay": draw_replay_frame(ctx, t, o, S)
        elif k == "frost": draw_frost(ctx, o, t, S)
    for o in S.ov:
        k = o["kind"]
        if k == "callout": draw_callout(ctx, o, t, S, tf_by_panel, J_by_actor)
        elif k == "mark":
            if o["actor"].visible(lt) and id(o["actor"]) in J_by_actor:
                draw_mark(ctx, o, t, S, tf_by_panel, J_by_actor)
    for o in S.ov:
        k = o["kind"]
        if k in ("pop", "pop2") and not cover: draw_pop(ctx, o, t, S)
        elif k == "ppop": draw_ppop(ctx, o, t, S)
        elif k == "chip": draw_chip(ctx, o, t, S)
        elif k == "stamp": draw_stamp(ctx, o, t, S)
    if not cover and TL.CAPTIONS:
        draw_captions(ctx, t)
    for o in S.ov:
        if o["kind"] == "flash" and not cover: draw_flash(ctx, o, t, S)
    if not cover:
        draw_transition(ctx, t)
    frame.flush()
    return frame


def frame_bytes(i):
    t = i / FPS
    if i == TL.NFRAMES - 1:
        t = 0.0  # seamless loop: last frame is rendered from exactly the same state as the first
    surf = render(t)
    st = surf.get_stride()
    arr = np.ndarray((H_, st // 4, 4), np.uint8, buffer=surf.get_data())[:, :W_]
    return arr.tobytes()


def main(out, start=0, end=None, workers=4):
    import multiprocessing as mp
    end = end or TL.NFRAMES
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W_}x{H_}",
           "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int",
           "-c:v", "libx264", "-preset", "slow", "-tune", "animation", "-crf", "15", "-profile:v", "high",
           "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-x264-params", f"keyint={2 * FPS}:min-keyint={FPS}", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.Pool(workers, initializer=init_worker) as pool:
        for k, b in enumerate(pool.imap(frame_bytes, range(start, end), chunksize=4)):
            p.stdin.write(b)
            if k % 600 == 0: print(f"  frame {start + k}/{end}", flush=True)
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        init_worker()
        outdir = sys.argv[2]
        for ts in sys.argv[3:]:
            render(float(ts)).write_to_png(os.path.join(outdir, f"still_{float(ts):06.2f}.png"))
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "build", "video.mp4"))
