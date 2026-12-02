"""Procedural sunny-desert arena (sky, clouds, mesas, dunes, palms, sand, rocks), rendered once per
panel into a high-res world-space image that the camera then frames."""
import math, random
import numpy as np
import cairo

SKY_TOP = (0.16, 0.52, 0.96)
SKY_MID = (0.42, 0.74, 1.0)
SKY_HZ = (0.80, 0.92, 1.0)
SAND_HZ = (0.99, 0.90, 0.72)
SAND_MID = (0.96, 0.80, 0.56)
SAND_FG = (0.90, 0.70, 0.45)


def mix(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def cloud(ctx, x, y, s, rnd):
    ctx.push_group()
    blobs = [(0, 0, 1.0)] + [(rnd.uniform(-1.6, 1.6), rnd.uniform(-0.35, 0.25), rnd.uniform(0.45, 0.85)) for _ in range(6)]
    for bx, by, br in blobs:
        ctx.save(); ctx.translate(x + bx * s, y + by * s); ctx.scale(1.0, 0.62)
        ctx.arc(0, 0, br * s, 0, 2 * math.pi); ctx.restore()
        ctx.set_source_rgba(1, 1, 1, 1); ctx.fill()
    mask = ctx.pop_group()
    g = cairo.LinearGradient(0, y - s * 0.8, 0, y + s * 0.6)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.97)
    g.add_color_stop_rgba(0.65, 0.97, 0.98, 1.0, 0.92)
    g.add_color_stop_rgba(1, 0.80, 0.87, 0.98, 0.85)
    ctx.set_source(g); ctx.mask(mask)


def palm(ctx, x, base, h, lean, haze, rnd, sky):
    """Stylised palm: tapered curved trunk with ring marks, 9 arching fronds, coconuts."""
    trunk_c = mix((0.52, 0.34, 0.20), sky, haze)
    ring_c = mix((0.40, 0.25, 0.14), sky, haze)
    top = (x + lean * h, base - h)
    c1 = (x + lean * h * 0.15, base - h * 0.45)
    w0, w1 = h * 0.075, h * 0.04
    # trunk polygon via sampled bezier
    pts = []
    for i in range(21):
        u = i / 20
        bx = (1 - u) ** 2 * x + 2 * (1 - u) * u * c1[0] + u * u * top[0]
        by = (1 - u) ** 2 * base + 2 * (1 - u) * u * c1[1] + u * u * top[1]
        pts.append((bx, by, w0 + (w1 - w0) * u))
    ctx.new_path()
    for bx, by, w in pts: ctx.line_to(bx - w / 2, by)
    for bx, by, w in reversed(pts): ctx.line_to(bx + w / 2, by)
    ctx.close_path()
    g = cairo.LinearGradient(x - w0, 0, x + w0, 0)
    g.add_color_stop_rgb(0, *mix(trunk_c, (1, 1, 1), 0.25)); g.add_color_stop_rgb(1, *mix(trunk_c, (0, 0, 0), 0.25))
    ctx.set_source(g); ctx.fill()
    ctx.set_line_width(max(1.0, h * 0.008)); ctx.set_source_rgb(*ring_c)
    for bx, by, w in pts[1:-1:2]:
        ctx.move_to(bx - w / 2, by); ctx.line_to(bx + w / 2, by + w * 0.15); ctx.stroke()
    # fronds
    leaf_d = mix((0.10, 0.40, 0.16), sky, haze)
    leaf_l = mix((0.36, 0.70, 0.24), sky, haze)
    for k in range(9):
        ang = math.pi + k / 8 * math.pi + rnd.uniform(-0.08, 0.08)     # left .. up .. right
        L = h * rnd.uniform(0.40, 0.55)
        side = abs(math.cos(ang))
        ex = top[0] + math.cos(ang) * L
        ey = top[1] + math.sin(ang) * L * 0.30 + h * 0.32 * side ** 1.3
        mx = top[0] + math.cos(ang) * L * 0.45
        my = top[1] + math.sin(ang) * L * 0.45 - h * 0.10
        wv = h * 0.055
        ctx.new_path()
        ctx.move_to(*top)
        ctx.curve_to(mx, my - wv, mx + (ex - mx) * 0.6, my + (ey - my) * 0.5 - wv * 0.4, ex, ey)
        ctx.curve_to(mx + (ex - mx) * 0.6, my + (ey - my) * 0.5 + wv * 0.5, mx, my + wv * 0.7, *top)
        ctx.close_path()
        g = cairo.LinearGradient(top[0], top[1] - wv * 2, top[0], top[1] + h * 0.3)
        g.add_color_stop_rgb(0, *leaf_l); g.add_color_stop_rgb(1, *leaf_d)
        ctx.set_source(g); ctx.fill()
        ctx.move_to(*top); ctx.curve_to(mx, my, mx + (ex - mx) * 0.6, my + (ey - my) * 0.5, ex, ey)
        ctx.set_source_rgba(*mix(leaf_d, (0, 0, 0), 0.3), 0.6); ctx.set_line_width(max(1, h * 0.006)); ctx.stroke()
    for j in range(3):
        ctx.arc(top[0] + (j - 1) * h * 0.035, top[1] + h * 0.03, h * 0.025, 0, 2 * math.pi)
        ctx.set_source_rgb(*mix((0.42, 0.28, 0.12), sky, haze)); ctx.fill()


def rock(ctx, x, y, r, rnd):
    n = 9
    pts = []
    for i in range(n):
        a = math.pi + i / (n - 1) * math.pi
        rr = r * rnd.uniform(0.75, 1.1)
        pts.append((x + math.cos(a) * rr * 1.25, y + math.sin(a) * rr * 0.8))
    # shadow
    ctx.save(); ctx.translate(x + r * 0.5, y + r * 0.06); ctx.scale(1.6, 0.25)
    ctx.arc(0, 0, r, 0, 2 * math.pi); ctx.restore()
    ctx.set_source_rgba(0.45, 0.32, 0.30, 0.30); ctx.fill()
    ctx.new_path(); ctx.move_to(*pts[0])
    for p in pts[1:]: ctx.line_to(*p)
    ctx.close_path()
    g = cairo.LinearGradient(x - r, y - r, x + r, y)
    g.add_color_stop_rgb(0, 0.92, 0.82, 0.70); g.add_color_stop_rgb(0.5, 0.78, 0.64, 0.52)
    g.add_color_stop_rgb(1, 0.55, 0.42, 0.36)
    ctx.set_source(g); ctx.fill_preserve()
    ctx.set_source_rgba(0.35, 0.24, 0.18, 0.55); ctx.set_line_width(max(1.5, r * 0.06)); ctx.stroke()


def bush(ctx, x, y, s, rnd):
    for k in range(7):
        a = -math.pi / 2 + (k - 3) * 0.33
        ctx.move_to(x, y)
        ctx.curve_to(x + math.cos(a) * s * 0.5, y + math.sin(a) * s * 0.5, x + math.cos(a) * s, y + math.sin(a) * s * 0.9,
                     x + math.cos(a) * s * 1.1, y + math.sin(a) * s)
    ctx.set_source_rgb(0.55, 0.50, 0.24); ctx.set_line_width(max(1.5, s * 0.07)); ctx.stroke()


def build(x0, y0, w, h, scale, ground, U, cx, seed=3):
    """Return an ImageSurface covering world rect (x0,y0,w,h) at `scale` px per world unit."""
    rnd = random.Random(seed)
    W, H = int(w * scale), int(h * scale)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.scale(scale, scale); ctx.translate(-x0, -y0)
    s = U / 190.0
    hz = ground - 0.62 * U
    # sky
    g = cairo.LinearGradient(0, y0, 0, hz)
    g.add_color_stop_rgb(0, *SKY_TOP); g.add_color_stop_rgb(0.55, *SKY_MID); g.add_color_stop_rgb(1, *SKY_HZ)
    ctx.rectangle(x0, y0, w, hz - y0 + 2); ctx.set_source(g); ctx.fill()
    # sun glow
    sx, sy = x0 + w * 0.12, y0 + (hz - y0) * 0.12
    rg = cairo.RadialGradient(sx, sy, 0, sx, sy, (hz - y0) * 0.75)
    rg.add_color_stop_rgba(0, 1, 0.98, 0.88, 0.85); rg.add_color_stop_rgba(0.25, 1, 0.96, 0.85, 0.35)
    rg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.rectangle(x0, y0, w, hz - y0); ctx.set_source(rg); ctx.fill()
    # clouds (sky fraction positions)
    sky_h = hz - y0
    for fx, fy, fs in ((0.18, 0.30, 1.0), (0.78, 0.22, 1.25), (0.55, 0.52, 0.7), (0.05, 0.62, 0.6),
                       (0.92, 0.60, 0.8), (0.38, 0.12, 0.8)):
        cloud(ctx, x0 + w * fx, y0 + sky_h * fy, 70 * s * fs * (1.6 if U > 150 else 1.0), rnd)
    # far mesas
    for layer, (col, base_off, hmax) in enumerate((((0.80, 0.80, 0.90), 0.0, 0.42), ((0.88, 0.80, 0.80), 0.0, 0.26))):
        ctx.new_path(); ctx.move_to(x0, hz)
        xx = x0
        while xx < x0 + w:
            seg = rnd.uniform(60, 200) * s
            if rnd.random() < 0.45:
                hh = rnd.uniform(0.3, 1.0) * hmax * U
                ctx.line_to(xx + seg * 0.15, hz - hh); ctx.line_to(xx + seg * 0.85, hz - hh)
            ctx.line_to(xx + seg, hz - rnd.uniform(0, 0.05) * U)
            xx += seg
        ctx.line_to(x0 + w, hz); ctx.close_path()
        ctx.set_source_rgb(*mix(col, SKY_HZ, 0.2 - layer * 0.1)); ctx.fill()
    # dunes on the horizon
    ctx.new_path(); ctx.move_to(x0, hz + 2)
    xx = x0
    while xx < x0 + w:
        seg = rnd.uniform(160, 320) * s
        ctx.curve_to(xx + seg * 0.3, hz - 0.12 * U, xx + seg * 0.6, hz - 0.14 * U, xx + seg, hz + 2)
        xx += seg
    ctx.line_to(x0 + w, hz + 4); ctx.line_to(x0, hz + 4); ctx.close_path()
    ctx.set_source_rgb(*mix(SAND_HZ, (1, 1, 1), 0.15)); ctx.fill()
    # palms on the horizon (clusters at the sides, small far ones)
    for px, ph, haze in ((cx - 560 * s, 2.5, 0.10), (cx - 470 * s, 2.0, 0.18), (cx - 640 * s, 1.7, 0.22),
                         (cx + 470 * s, 2.3, 0.12), (cx + 560 * s, 2.7, 0.08), (cx + 640 * s, 1.9, 0.2),
                         (cx - 300 * s, 0.9, 0.45), (cx + 260 * s, 0.8, 0.5), (cx + 20 * s, 0.6, 0.55)):
        palm(ctx, px, hz + 0.03 * U, ph * U, rnd.uniform(-0.12, 0.12), haze, rnd, SKY_HZ)
    # sand
    g = cairo.LinearGradient(0, hz, 0, y0 + h)
    g.add_color_stop_rgb(0, *SAND_HZ); g.add_color_stop_rgb(min(0.9, (ground - hz) / (y0 + h - hz) * 1.3), *SAND_MID)
    g.add_color_stop_rgb(1, *SAND_FG)
    ctx.rectangle(x0, hz + 3, w, y0 + h - hz); ctx.set_source(g); ctx.fill()
    # horizon haze
    hg = cairo.LinearGradient(0, hz - 0.35 * U, 0, hz + 0.25 * U)
    hg.add_color_stop_rgba(0, 1, 1, 1, 0); hg.add_color_stop_rgba(0.6, 1, 0.98, 0.94, 0.45); hg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.rectangle(x0, hz - 0.35 * U, w, 0.6 * U); ctx.set_source(hg); ctx.fill()
    # darker sand patches + ripples (perspective: flatter near horizon)
    for k in range(26):
        yy = hz + (rnd.random() ** 1.6) * (y0 + h - hz)
        persp = (yy - hz) / max(1, ground - hz)
        ctx.save(); ctx.translate(rnd.uniform(x0, x0 + w), yy); ctx.scale(1, 0.12 + 0.05 * min(2, persp))
        ctx.arc(0, 0, rnd.uniform(80, 260) * s * (0.4 + 0.6 * min(1.5, persp)), 0, 2 * math.pi); ctx.restore()
        ctx.set_source_rgba(0.86, 0.66, 0.44, 0.18); ctx.fill()
    for k in range(40):
        yy = hz + 0.15 * U + (rnd.random() ** 1.3) * (y0 + h - hz)
        persp = min(2.0, (yy - hz) / max(1, ground - hz))
        xx = rnd.uniform(x0, x0 + w); L = rnd.uniform(60, 180) * s * (0.4 + persp * 0.6)
        ctx.move_to(xx - L / 2, yy); ctx.curve_to(xx - L / 4, yy - 6 * s * persp, xx + L / 4, yy - 6 * s * persp, xx + L / 2, yy)
        ctx.set_source_rgba(1, 0.96, 0.85, 0.45); ctx.set_line_width(max(1, 2.2 * s * persp)); ctx.stroke()
        ctx.move_to(xx - L / 2, yy + 3 * s * persp); ctx.curve_to(xx - L / 4, yy - 3 * s * persp, xx + L / 4, yy - 3 * s * persp, xx + L / 2, yy + 3 * s * persp)
        ctx.set_source_rgba(0.78, 0.58, 0.38, 0.35); ctx.set_line_width(max(1, 1.6 * s * persp)); ctx.stroke()
    # rocks & bushes, kept away from the fighters' footprint
    for k in range(16):
        yy = hz + 0.1 * U + (rnd.random() ** 1.2) * (y0 + h - hz - 0.1 * U)
        persp = min(2.2, 0.25 + (yy - hz) / max(1, ground - hz))
        xx = rnd.uniform(x0, x0 + w)
        if abs(xx - cx) < 3.0 * U and abs(yy - ground) < 0.5 * U: continue
        if rnd.random() < 0.65: rock(ctx, xx, yy, rnd.uniform(10, 26) * s * persp, rnd)
        else: bush(ctx, xx, yy, rnd.uniform(14, 26) * s * persp, rnd)
    surf.flush()
    # fine sand grain / dither
    st = surf.get_stride()
    arr = np.ndarray((H, st // 4, 4), np.uint8, buffer=surf.get_data())[:, :W]
    noise = np.random.default_rng(seed).normal(0, 2.2, (H, W, 1))
    hz_px = int((hz - y0) * scale)
    noise[:max(0, hz_px)] *= 0.35
    arr[..., :3] = np.clip(arr[..., :3].astype(np.float32) + noise, 0, 255).astype(np.uint8)
    surf.mark_dirty()
    return surf
