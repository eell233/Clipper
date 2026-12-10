"""Lo-fi pixel-art renderer: 270x480 internal canvas -> 1080x1920 nearest-neighbour."""
import numpy as np

from sim import (W, H, CX, CY, R, RING_HALF, FPS, N_FRAMES, PALETTE, CAP, V0, FIRST_COLOR,
                 T_STRAIN, T_BOOM, F_BOOM, F_DROP)

SCALE = 4
OW, OH = W * SCALE, H * SCALE
TAU = 2 * np.pi
LOOP = N_FRAMES / FPS        # 60 s: every periodic thing uses an integer number of cycles


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
DX, DY = XX + 0.5 - CX, YY + 0.5 - CY
DIST = np.sqrt(DX ** 2 + DY ** 2)
ANG = np.arctan2(DY, DX)

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16
BAYER = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]


def dither(v, levels):
    """Ordered-dither a 0..1 field to `levels` steps (pixel-art banding)."""
    return np.floor(np.clip(v, 0, 1) * levels + BAYER) / levels


def _background():
    top = np.array([62, 36, 88], np.float32)      # dusk purple
    mid = np.array([38, 30, 78], np.float32)
    bot = np.array([14, 18, 46], np.float32)      # navy
    g = dither(YY / (H - 1), 14)[..., None]
    a = np.clip(g * 2, 0, 1)
    b = np.clip(g * 2 - 1, 0, 1)
    img = np.where(g < 0.5, top + (mid - top) * a, mid + (bot - mid) * b)
    # soft vignette, dithered
    v = ((XX + 0.5 - W / 2) / (W / 2)) ** 2 * 0.6 + ((YY + 0.5 - H / 2) / (H / 2)) ** 2 * 0.4
    img *= (1 - 0.35 * dither(v * 0.9, 6))[..., None]
    return img.astype(np.float32)


BG = _background()

_srng = np.random.default_rng(1234)
N_STARS = 46
STAR_X = _srng.integers(3, W - 3, N_STARS)
STAR_Y = _srng.integers(3, H - 30, N_STARS)
STAR_K = _srng.integers(2, 9, N_STARS)            # cycles per loop -> seamless
STAR_PH = _srng.uniform(0, TAU, N_STARS)
STAR_B = _srng.uniform(0.35, 1.0, N_STARS)
STAR_BIG = _srng.random(N_STARS) < 0.18
STAR_COL = np.array([(255, 240, 220), (220, 220, 255), (255, 220, 240)], np.float32)[_srng.integers(0, 3, N_STARS)]

RING_COL = np.array([238, 228, 255], np.float32)
RING_DARK = np.array([168, 150, 215], np.float32)
GLOW_COL = np.array([190, 140, 255], np.float32)

# Canonical (un-wobbled) ring pixels, used for chunks and the re-formation.
RING_MASK0 = np.abs(DIST - R) < RING_HALF
RING_YS, RING_XS = np.nonzero(RING_MASK0)


def ring_shade(mask, rad):
    """Colour for ring pixels: dark outer edge, light from top-left."""
    edge = (DIST - rad) > 1.2
    light = 1.0 + 0.16 * np.cos(ANG + 2.36)       # brighter towards upper-left
    col = np.where(edge[..., None], RING_DARK, RING_COL) * light[..., None]
    return col


RING_COLOR0 = ring_shade(RING_MASK0, R)[RING_YS, RING_XS]

# ---- explosion chunks: split the ring into blocky arcs
_crng = np.random.default_rng(99)
N_CHUNK = 26
_blk_noise = _crng.uniform(-0.09, 0.09, (H // 3 + 1, W // 3 + 1))
_a = (ANG[RING_YS, RING_XS] + np.pi + _blk_noise[RING_YS // 3, RING_XS // 3]) % TAU
CHUNK_ID = (np.floor(_a / (TAU / N_CHUNK)).astype(int)) % N_CHUNK
_mid = (np.arange(N_CHUNK) + 0.5) * TAU / N_CHUNK - np.pi
CHUNK_V = np.stack([np.cos(_mid), np.sin(_mid)], 1) * _crng.uniform(1.4, 3.0, (N_CHUNK, 1)) \
    + _crng.normal(0, 0.35, (N_CHUNK, 2))
CHUNK_FADE = _crng.uniform(0.0, 0.8, N_CHUNK)
# little debris bits
N_BITS = 160
_bi = _crng.integers(0, len(RING_YS), N_BITS)
BIT_P0 = np.stack([RING_XS[_bi], RING_YS[_bi]], 1).astype(np.float32)
_ba = np.arctan2(BIT_P0[:, 1] - CY, BIT_P0[:, 0] - CX) + _crng.normal(0, 0.4, N_BITS)
BIT_V = np.stack([np.cos(_ba), np.sin(_ba)], 1) * _crng.uniform(2.0, 6.0, (N_BITS, 1))
BIT_COL = np.vstack([RING_COL, PALETTE])[_crng.integers(0, 6, N_BITS)]
BIT_LIFE = _crng.uniform(25, 60, N_BITS)

# ---- re-formation: ring pixels fall as 2x2 blocks and stack up bottom-first
_keys = (RING_YS // 2) * 1000 + (RING_XS // 2)
_uk, BLOCK_OF = np.unique(_keys, return_inverse=True)
_by = (_uk // 1000) * 2 + 1.0
_frac = (CY + R - _by) / (2 * R)                    # 0 at the bottom, 1 at the top
F_REFORM = 1668                                    # 55.6 s
FALL = 22
BLOCK_LAND = F_REFORM + FALL + _frac * 52 + np.random.default_rng(5).uniform(0, 5, len(_uk))
BLOCK_LAND = np.minimum(BLOCK_LAND, F_DROP - 8)
BLOCK_FALL_D = _by + 6 + np.random.default_rng(6).uniform(0, 30, len(_uk))

# ---- glow field
GLOW_FIELD = np.exp(-((DIST - R) / 9.0) ** 2) + 0.25 * np.exp(-((DIST - R) / 26.0) ** 2)

# ---------------------------------------------------------------- pixel font 5x7
FONT = {
    'B': ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    'A': [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    'L': ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    'S': [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    ':': [".", "#", "#", ".", "#", "#", "."],
    ' ': ["...", "...", "...", "...", "...", "...", "..."],
    '0': [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    '1': ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    '2': [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    '3': ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    '4': ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    '5': ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    '6': [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    '7': ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    '8': [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    '9': [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    'w': [".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#."],
    'i': ["#", ".", "#", "#", "#", "#", "#"],
    'l': ["##.", ".#.", ".#.", ".#.", ".#.", ".#.", ".##"],
    't': [".#..", ".#..", "####", ".#..", ".#..", ".#..", "..##"],
    'h': ["#...", "#...", "###.", "#..#", "#..#", "#..#", "#..#"],
    'o': ["....", "....", ".##.", "#..#", "#..#", "#..#", ".##."],
    'd': ["...#", "...#", ".###", "#..#", "#..#", "#..#", ".###"],
    'n': ["....", "....", "###.", "#..#", "#..#", "#..#", "#..#"],
    '?': [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    '.': [".", ".", ".", ".", ".", ".", "#"],
    "'": ["#", "#", ".", ".", ".", ".", "."],
}


def text_mask(s, scale=1):
    cols = []
    for ch in s:
        g = np.array([[c == '#' for c in row] for row in FONT[ch]], bool)
        cols.append(g)
        cols.append(np.zeros((7, 1), bool))
    m = np.hstack(cols[:-1])
    return np.kron(m, np.ones((scale, scale), bool))


def draw_text(img, s, cx, y, col, alpha=1.0, scale=1):
    if alpha <= 0:
        return
    m = text_mask(s, scale)
    h, w = m.shape
    x0 = int(round(cx - w / 2))
    for (ox, oy, c, a) in ((scale, scale, np.array([20, 14, 40], np.float32), 0.7 * alpha), (0, 0, col, alpha)):
        ys, xs = np.nonzero(m)
        ys, xs = ys + y + oy, xs + x0 + ox
        ok = (ys >= 0) & (ys < H) & (xs >= 0) & (xs < W)
        img[ys[ok], xs[ok]] = img[ys[ok], xs[ok]] * (1 - a) + c * a


# ---------------------------------------------------------------- dynamic pieces
BALL_SHADE = np.ones((4, 4), np.float32)
BALL_SHADE[3, :] = 0.80
BALL_SHADE[:, 3] = 0.80
BALL_SHADE[0, 0:2] = 1.22
BALL_SHADE[1, 0] = 1.22
BALL_SHADE[0, 2] = 1.1


def draw_balls(img, pos, colidx, alpha, jitter=None, white=0.0):
    if len(pos) == 0:
        return
    x0 = np.floor(pos[:, 0] - 2).astype(int)
    y0 = np.floor(pos[:, 1] - 2).astype(int)
    if jitter is not None:
        x0 += jitter[:, 0]
        y0 += jitter[:, 1]
    base = PALETTE[colidx]
    if white > 0:
        base = base + (255 - base) * white
    a = alpha[:, None]
    for dy in range(4):
        for dx in range(4):
            xs, ys = x0 + dx, y0 + dy
            ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H) & (alpha > 0.01)
            c = np.minimum(base[ok] * BALL_SHADE[dy, dx], 255)
            img[ys[ok], xs[ok]] = img[ys[ok], xs[ok]] * (1 - a[ok]) + c * a[ok]


def add_px(img, xs, ys, col, a):
    xs = np.asarray(xs, int)
    ys = np.asarray(ys, int)
    ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
    img[ys[ok], xs[ok]] += np.asarray(col, np.float32) * a


SPARK_LIFE = 10
SPARK_COLS = np.array([(255, 255, 240), (255, 236, 200), (240, 225, 255)], np.float32)


def draw_sparkle(img, x, y, age, k):
    x, y = int(round(x)), int(round(y))
    col = SPARK_COLS[k % 3]
    fade = 1 - age / SPARK_LIFE
    if age < 3:
        r = 1 + age
        add_px(img, [x], [y], col, 0.9)
        for i in range(1, r + 1):
            add_px(img, [x + i, x - i, x, x], [y, y, y + i, y - i], col, 0.75 * (1 - i / (r + 1.5)))
    else:
        d = 2 + (age - 3) // 2
        add_px(img, [x + d, x - d, x + d, x - d], [y + d, y + d, y - d, y - d], col, 0.8 * fade)
        add_px(img, [x + d + 1, x - d - 1, x, x], [y, y, y + d + 1, y - d - 1], col, 0.5 * fade)


def drop_ball_pos(f):
    """Single ball dropping back in; lands exactly on frame 0's state at f = N_FRAMES."""
    T = N_FRAMES - F_DROP
    s = (f - F_DROP) / T
    p1 = np.array([CX, CY])
    d = V0 / np.linalg.norm(V0)
    p0 = p1 - d * 72
    m1 = V0 * T
    h01 = -2 * s ** 3 + 3 * s ** 2
    h11 = s ** 3 - s ** 2
    return p0 + (p1 - p0) * h01 + m1 * h11


# ---------------------------------------------------------------- frame
def glow_base(n):
    """Ring glow grows with crowding (identical value for 1 ball at the loop point)."""
    return 0.28 + 0.62 * min(n / CAP, 1.0) ** 0.8


def render_internal(f, frames, splits_by_frame):
    t = f / FPS
    img = BG.copy()
    rng = np.random.default_rng(10_000 + f)

    # stars (integer cycles per 60 s -> loop-safe)
    tw = 0.5 + 0.5 * np.sin(TAU * STAR_K * t / LOOP + STAR_PH)
    b = STAR_B * (0.25 + 0.75 * tw ** 2)
    for i in range(N_STARS):
        add_px(img, [STAR_X[i]], [STAR_Y[i]], STAR_COL[i], b[i] * 0.85)
        if STAR_BIG[i]:
            x, y = STAR_X[i], STAR_Y[i]
            add_px(img, [x + 1, x - 1, x, x], [y, y, y + 1, y - 1], STAR_COL[i], b[i] * 0.35)

    pos, colidx, alpha = frames[f]
    n_alive = len(pos)
    strain = float(smoothstep((t - T_STRAIN) / (T_BOOM - T_STRAIN))) if f < F_BOOM else 0.0

    # ---------------- circle (intact, straining, exploded or re-forming)
    if f < F_BOOM:
        pulse = 0.5 + 0.5 * np.sin(TAU * (2.0 + 4.0 * strain) * (t - T_STRAIN))
        glow_i = glow_base(n_alive) + strain * (0.35 + 0.55 * pulse)
        wob = strain * 2.6
        rad = R + wob * (0.6 * np.sin(3 * ANG + 11 * t) + 0.4 * np.sin(5 * ANG - 17 * t)) \
            + strain * 1.2 * pulse
        glow = dither(GLOW_FIELD * glow_i * 0.55, 7)
        gcol = GLOW_COL + (np.array([255, 170, 200]) - GLOW_COL) * strain * pulse
        img += glow[..., None] * gcol * 0.55
        mask = np.abs(DIST - rad) < RING_HALF
        rc = ring_shade(mask, rad)
        rc = rc + (255 - rc) * (strain * pulse * 0.45)
        img[mask] = np.minimum(rc[mask], 255)
    elif f < F_REFORM - 10:
        k = f - F_BOOM
        drag = (1 - 0.988 ** k) / 0.012
        offs = CHUNK_V * drag + np.array([0, 0.006]) * k * k
        fade = np.clip(1 - (t - 53.4 - CHUNK_FADE) / 1.6, 0, 1)
        if k < 4:  # bright crack flash on the chunks
            flick = 0.7 * (1 - k / 4)
        else:
            flick = 0.0
        o = np.round(offs[CHUNK_ID]).astype(int)
        xs, ys = RING_XS + o[:, 0], RING_YS + o[:, 1]
        a = fade[CHUNK_ID]
        ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H) & (a > 0)
        c = RING_COLOR0 + (255 - RING_COLOR0) * flick
        img[ys[ok], xs[ok]] = img[ys[ok], xs[ok]] * (1 - a[ok, None]) + c[ok] * a[ok, None]
        # debris bits
        life = np.clip(1 - k / BIT_LIFE, 0, 1)
        bp = BIT_P0 + BIT_V * ((1 - 0.97 ** k) / 0.03)
        for j in range(N_BITS):
            if life[j] > 0:
                x, y = int(bp[j, 0]), int(bp[j, 1])
                add_px(img, [x, x + 1, x, x + 1], [y, y, y + 1, y + 1], BIT_COL[j], 0.8 * life[j])
    else:
        # re-formation from falling blocks
        landed_frac = 0.0
        k = f - (BLOCK_LAND - FALL)          # frames since this block started falling
        vis = k >= 0
        prog = np.clip(k / FALL, 0, 1)
        dy = -BLOCK_FALL_D * (1 - prog) ** 2
        landed = prog >= 1
        landed_frac = landed.mean()
        glow_i = glow_base(1) * smoothstep((landed_frac - 0.6) / 0.4)
        if glow_i > 0:
            img += dither(GLOW_FIELD * glow_i * 0.55, 7)[..., None] * GLOW_COL * 0.55
        bvis = vis[BLOCK_OF]
        ys = np.round(RING_YS + dy[BLOCK_OF]).astype(int)
        xs = RING_XS
        since = (f - BLOCK_LAND)[BLOCK_OF]
        c = RING_COLOR0 + (255 - RING_COLOR0) * np.clip(1 - since / 4, 0, 1)[:, None] * (since >= 0)[:, None] * 0.8
        ok = bvis & (ys >= 0) & (ys < H)
        img[ys[ok], xs[ok]] = c[ok]

    # ---------------- balls
    if f < F_DROP:
        jit = None
        if strain > 0:
            jit = np.round(rng.normal(0, strain * 0.8, (n_alive, 2))).astype(int)
        draw_balls(img, pos, colidx, alpha, jit)
    else:
        p = drop_ball_pos(f)
        white = max(0.0, 1 - (f - F_DROP) / 4)
        draw_balls(img, p[None, :].astype(np.float32), np.array([FIRST_COLOR]), np.ones(1, np.float32), white=white)

    # ---------------- sparkles
    for age in range(SPARK_LIFE):
        for (x, y, k) in splits_by_frame.get(f - age, ()):
            draw_sparkle(img, x, y, age, k)
    if F_DROP <= f < F_DROP + SPARK_LIFE:
        p0 = drop_ball_pos(F_DROP)
        draw_sparkle(img, p0[0], p0[1], f - F_DROP, 0)

    # ---------------- flash
    if F_BOOM <= f < F_BOOM + 8:
        k = f - F_BOOM
        brng = np.random.default_rng(77)
        thr = brng.random((H // 6 + 1, W // 6 + 1))
        # blocky dissolve, centred on the circle so it bursts outward
        rr = np.clip(DIST / 260.0, 0, 1)
        keep = thr[(YY // 6).astype(int), (XX // 6).astype(int)] * 0.7 + rr * 0.3 < (1 - k / 8) ** 1.6
        a = 0.85 * (1 - k / 10)
        fc = np.array([255, 240, 248], np.float32)
        img[keep] = img[keep] * (1 - a) + fc * a

    # ---------------- UI
    if f < F_BOOM:
        count = n_alive
    elif f < F_DROP:
        on = (alpha > 0.05) & (pos[:, 0] > -2) & (pos[:, 0] < W + 2) & (pos[:, 1] > -2) & (pos[:, 1] < H + 2)
        count = int(on.sum())
    else:
        count = 1
    ui_col = np.array([255, 236, 214], np.float32)
    draw_text(img, f"BALLS: {count}", W / 2, 34, ui_col, 0.95, scale=2)
    cap_col = np.array([214, 200, 240], np.float32)
    a_hold = 0.6 * (1 - smoothstep((t - 52.3) / 0.6) + smoothstep((t - 57.6) / 0.6))
    a_fail = 0.6 * smoothstep((t - 53.0) / 0.5) * (1 - smoothstep((t - 57.0) / 0.5))
    draw_text(img, "will it hold?", W / 2, 428, cap_col, a_hold)
    draw_text(img, "it didn't.", W / 2, 428, cap_col, a_fail)

    # ---------------- screen shake
    amp = 0.0
    if F_BOOM <= f < F_BOOM + 36:
        amp = 7.0 * np.exp(-(f - F_BOOM) / 8.0)
    elif strain > 0:
        amp = 1.1 * strain
    if amp > 0.3:
        sx, sy = np.round(rng.normal(0, amp, 2)).astype(int)
        img = np.roll(img, (sy, sx), axis=(0, 1))
        if sy > 0: img[:sy] = BG[:sy]
        if sy < 0: img[sy:] = BG[sy:]
        if sx > 0: img[:, :sx] = BG[:, :sx]
        if sx < 0: img[:, sx:] = BG[:, sx:]
    return np.clip(img, 0, 255)


# output-resolution post: CRT scanlines + film grain
SCAN = np.ones((OH, 1, 1), np.float32)
SCAN[3::4] = 0.84
SCAN[2::4] = 0.96


def post(img_small, f):
    # film grain on the pixel grid (blocky, so it stays crisp and compresses well)
    g = np.random.default_rng(50_000 + f).normal(0, 2.5, (H, W, 1)).astype(np.float32)
    small = img_small.astype(np.float32) + g
    big = np.repeat(np.repeat(small, SCALE, 0), SCALE, 1)
    big *= SCAN
    return np.clip(big, 0, 255).astype(np.uint8)
