"""Drawing helpers, low-poly primitives, text, and characters (Steve, Seagull, The Mogger)."""
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30

FONT_BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
FONT_XB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FONT_EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"

# ---------------------------------------------------------------- palette
# Limited palette: ocean blue, sand, leaf green, sun yellow, alarm red, ink, white (+ shades).
INK = (24, 22, 38)
WHITE = (250, 250, 248)
YELLOW = (255, 214, 64)
RED = (232, 58, 64)
GREEN = (64, 196, 104)
BLUE = (40, 150, 205)
SAND = (242, 208, 138)
SKIN = [(255, 222, 190), (245, 202, 168), (230, 184, 150)]

# ---------------------------------------------------------------- global colour grade
GRADE = {"desat": 0.0, "dark": 0.0, "danger": 0.0}


def set_grade(desat=0.0, dark=0.0, danger=0.0):
    GRADE["desat"], GRADE["dark"], GRADE["danger"] = desat, dark, danger


def col(c, grade=True):
    """Apply the per-frame scene grade (desaturate / darken / danger tint) to a colour."""
    if not grade:
        return tuple(int(v) for v in c[:3])
    r, g, b = c[:3]
    ds, dk, dg = GRADE["desat"], GRADE["dark"], GRADE["danger"]
    if dg:
        # moody: towards dusky purple-red
        r, g, b = lerp(r, r * 0.75 + 40, dg), lerp(g, g * 0.55, dg), lerp(b, b * 0.6 + 25, dg)
    if ds:
        y = 0.3 * r + 0.59 * g + 0.11 * b
        r, g, b = lerp(r, y, ds), lerp(g, y, ds), lerp(b, y + 8, ds)
    if dk:
        k = 1 - dk
        r, g, b = r * k, g * k, b * (k + dk * 0.12)
    return (int(max(0, min(255, r))), int(max(0, min(255, g))), int(max(0, min(255, b))))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, k):
    return tuple(int(max(0, min(255, v * k))) for v in c[:3])


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp((t - a) / (b - a))


def ease_in_out(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = clamp(x)
    return x ** 3


def ease_out_back(x, s=1.9):
    x = clamp(x)
    x -= 1
    return 1 + x * x * ((s + 1) * x + s)


def ease_out_elastic(x):
    x = clamp(x)
    if x in (0, 1):
        return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1


def hash01(*a):
    """Deterministic pseudo random in [0,1)."""
    h = 0
    for v in a:
        h = (h * 1000003) ^ int(v * 7919 + 13)
        h &= 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / 0x1000000


def noise1(t, seed=0):
    """Smooth value noise in [-1,1]."""
    i = math.floor(t)
    f = t - i
    a = hash01(i, seed) * 2 - 1
    b = hash01(i + 1, seed) * 2 - 1
    f = f * f * (3 - 2 * f)
    return a + (b - a) * f


# ---------------------------------------------------------------- camera
class Cam:
    def __init__(self, cx=W / 2, cy=H / 2, z=1.0, rot=0.0, ox=0.0, oy=0.0):
        self.cx, self.cy, self.z, self.rot, self.ox, self.oy = cx, cy, z, rot, ox, oy
        self.c, self.s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def p(self, x, y):
        dx, dy = (x - self.cx) * self.z, (y - self.cy) * self.z
        return (dx * self.c - dy * self.s + W / 2 + self.ox, dx * self.s + dy * self.c + H / 2 + self.oy)

    def pts(self, P):
        P = np.asarray(P, dtype=np.float64)
        dx, dy = (P[..., 0] - self.cx) * self.z, (P[..., 1] - self.cy) * self.z
        X = dx * self.c - dy * self.s + W / 2 + self.ox
        Y = dx * self.s + dy * self.c + H / 2 + self.oy
        return np.stack([X, Y], -1)

    def L(self, v):
        return v * self.z

    def shifted(self, sx, sy):
        """Same camera, but output translated by (-sx,-sy) (for drawing into a cropped layer)."""
        return Cam(self.cx, self.cy, self.z, self.rot, self.ox - sx, self.oy - sy)


IDENT = Cam()


def poly(d, cam, pts, color, grade=True):
    P = cam.pts(pts)
    d.polygon([tuple(p) for p in P], fill=col(color, grade))


def line(d, cam, pts, color, width, grade=True, round_caps=True):
    P = [cam.p(*p) for p in pts]
    w = max(1, int(cam.L(width)))
    c = col(color, grade)
    d.line(P, fill=c, width=w, joint="curve")
    if round_caps:
        r = w / 2
        for (x, y) in (P[0], P[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=c)


def circle(d, cam, x, y, r, color, grade=True, outline=None, ow=0):
    X, Y = cam.p(x, y)
    R = cam.L(r)
    d.ellipse([X - R, Y - R, X + R, Y + R], fill=col(color, grade) if color else None,
              outline=col(outline, grade) if outline else None, width=int(cam.L(ow)) if ow else 0)


def ellipse(d, cam, x, y, rx, ry, color, grade=True):
    X, Y = cam.p(x, y)
    d.ellipse([X - cam.L(rx), Y - cam.L(ry), X + cam.L(rx), Y + cam.L(ry)], fill=col(color, grade))


def ngon(cx, cy, r, n, rot=0.0, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(rot + 2 * math.pi * i / n), cy + ry * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def star4(cx, cy, r, rot=0.0, inner=0.22):
    pts = []
    for i in range(8):
        a = rot + i * math.pi / 4
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def rot_pts(pts, cx, cy, ang):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


# ---------------------------------------------------------------- low poly mesh
def make_mesh(nx, ny, jitter=0.35, seed=1):
    rng = np.random.default_rng(seed)
    gx, gy = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1))
    V = np.stack([gx, gy], -1)
    J = (rng.random(V.shape) - 0.5) * jitter
    J[:, :, 0] /= nx
    J[:, :, 1] /= ny
    J[0, :, 1] = 0
    J[-1, :, 1] = 0
    J[:, 0, 0] = 0
    J[:, -1, 0] = 0
    V = V + J
    tris = []
    for j in range(ny):
        for i in range(nx):
            a, b, c, d_ = (j, i), (j, i + 1), (j + 1, i), (j + 1, i + 1)
            if (i + j) % 2:
                tris += [(a, b, c), (b, d_, c)]
            else:
                tris += [(a, b, d_), (a, d_, c)]
    shades = rng.random(len(tris))
    return V, tris, shades


def draw_mesh(d, cam, Vw, tris, colors, grade=True):
    """Vw: (ny+1,nx+1,2) world vertices. colors: list per triangle."""
    S = cam.pts(Vw)
    for k, (a, b, c) in enumerate(tris):
        d.polygon([tuple(S[a]), tuple(S[b]), tuple(S[c])], fill=col(colors[k], grade))


def pick3(palette, s):
    return palette[0] if s < 0.4 else palette[1] if s < 0.75 else palette[2]


# ---------------------------------------------------------------- text
@lru_cache(maxsize=512)
def font(size, path=FONT_BLACK):
    return ImageFont.truetype(path, max(4, int(size)))


@lru_cache(maxsize=16)
def _emoji_base(ch):
    f = ImageFont.truetype(FONT_EMOJI, 109)
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
    return im.crop(im.getbbox())


@lru_cache(maxsize=128)
def emoji_img(ch, h):
    b = _emoji_base(ch)
    h = max(4, int(h))
    return b.resize((max(1, int(b.width * h / b.height)), h), Image.LANCZOS)


EMOJIS = {"😤", "⚠️", "⚠"}


def is_emoji(w):
    return w in EMOJIS


def paste_emoji(img, ch, cx, cy, h):
    e = emoji_img(ch, h)
    img.paste(e, (int(cx - e.width / 2), int(cy - e.height / 2)), e)


def text_w(word, size, path=FONT_BLACK):
    if is_emoji(word):
        return size * 1.1
    return font(size, path).getlength(word)


def draw_word(img, d, word, cx, cy, size, fill, stroke=0, stroke_fill=INK, shadow=0, path=FONT_BLACK):
    if is_emoji(word):
        if shadow:
            pass
        paste_emoji(img, word, cx, cy, size * 1.05)
        return
    f = font(size, path)
    if shadow:
        d.text((cx + shadow, cy + shadow * 1.2), word, font=f, fill=INK, anchor="mm",
               stroke_width=stroke, stroke_fill=INK)
    d.text((cx, cy), word, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=stroke_fill)


def layout_words(words, size, max_w, path=FONT_BLACK, gap=0.28):
    """Greedy wrap. Returns list of lines; each line is list of (word, width)."""
    sp = size * gap
    lines, cur, cw = [], [], 0
    for w in words:
        if w == "\n":
            lines.append(cur)
            cur, cw = [], 0
            continue
        ww = text_w(w.replace("*", ""), size, path)
        if cur and cw + sp + ww > max_w:
            lines.append(cur)
            cur, cw = [], 0
        cur.append((w, ww))
        cw += (sp if len(cur) > 1 else 0) + ww
    if cur:
        lines.append(cur)
    return lines, sp


# ---------------------------------------------------------------- layer helper
def composite_layer(img, layer, alpha=1.0, box=(0, 0)):
    if alpha < 1.0:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    img.paste(layer, box, layer)


# ---------------------------------------------------------------- STEVE
LEG1, LEG2, TORSO, ARM1, ARM2, HR = 66, 64, 122, 66, 62, 58

POSES = {
    "stand": dict(hip=(0, 0), torso=0, la=(22, 12), ra=(-22, -12), ll=(9, 6), rl=(-9, -6), tilt=0),
    "hold": dict(hip=(0, 0), torso=0, la=(25, 95), ra=(-22, -12), ll=(9, 6), rl=(-9, -6), tilt=0),
    "arms_up": dict(hip=(0, 0), torso=-4, la=(150, 165), ra=(-150, -165), ll=(12, 8), rl=(-12, -8), tilt=-6),
    "flex": dict(hip=(0, 0), torso=0, la=(95, 175), ra=(-95, -175), ll=(12, 8), rl=(-12, -8), tilt=-5),
    "wobble": dict(hip=(0, 8), torso=0, la=(100, 80), ra=(-100, -80), ll=(22, 5), rl=(-22, -5), tilt=0),
    "crouch": dict(hip=(0, 30), torso=20, la=(60, 20), ra=(-30, 20), ll=(40, -20), rl=(-15, -30), tilt=10),
    "crawl": dict(hip=(0, 58), torso=66, la=(22, 4), ra=(30, 10), ll=(2, -88), rl=(-6, -92), tilt=40),
    "hold_on": dict(hip=(0, 58), torso=66, la=(22, 4), ra=(150, 175), ll=(2, -88), rl=(-6, -92), tilt=30),
    "hips": dict(hip=(0, 0), torso=0, la=(60, -30), ra=(-60, 30), ll=(12, 8), rl=(-12, -8), tilt=-8),
    "shrug": dict(hip=(0, 0), torso=0, la=(70, 140), ra=(-70, -140), ll=(9, 6), rl=(-9, -6), tilt=8),
}


def blend_pose(a, b, t):
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va, tuple):
            out[k] = tuple(lerp(x, y, t) for x, y in zip(va, vb))
        else:
            out[k] = lerp(va, vb, t)
    return out


def run_pose(phase, lean=14):
    s = math.sin(phase)
    c = math.cos(phase)
    return dict(hip=(0, -6 * abs(c)), torso=lean,
                la=(55 * s, 55 * s + 70), ra=(-55 * s, -55 * s + 70),
                ll=(-45 * s, -45 * s - 35 - 25 * max(0, s)), rl=(45 * s, 45 * s - 35 - 25 * max(0, -s)),
                tilt=lean * 0.5)


HEAD_SHAPE = [(0.0, -1.0), (0.62, -0.86), (0.98, -0.32), (1.0, 0.25), (0.74, 0.78), (0.18, 1.04),
              (-0.42, 0.92), (-0.88, 0.5), (-1.0, -0.12), (-0.7, -0.78)]


def _vec(a_deg, f):
    a = math.radians(a_deg)
    return (math.sin(a) * f, math.cos(a))


def steve_joints(x, y, s, f, pose):
    hip = (x + pose["hip"][0] * s * f, y - (LEG1 + LEG2) * s + pose["hip"][1] * s)
    tv = _vec(180 - pose["torso"], f)  # torso upward
    neck = (hip[0] + tv[0] * TORSO * s, hip[1] + tv[1] * TORSO * s)
    head = (neck[0] + tv[0] * (HR + 8) * s, neck[1] + tv[1] * (HR + 8) * s)
    sh = (lerp(neck[0], hip[0], 0.12), lerp(neck[1], hip[1], 0.12))

    def limb(origin, angs, l1, l2):
        v1 = _vec(angs[0], f)
        j = (origin[0] + v1[0] * l1 * s, origin[1] + v1[1] * l1 * s)
        v2 = _vec(angs[1], f)
        e = (j[0] + v2[0] * l2 * s, j[1] + v2[1] * l2 * s)
        return [origin, j, e]

    return dict(hip=hip, neck=neck, head=head, sh=sh,
                la=limb(sh, pose["la"], ARM1, ARM2), ra=limb(sh, pose["ra"], ARM1, ARM2),
                ll=limb(hip, pose["ll"], LEG1, LEG2), rl=limb(hip, pose["rl"], LEG1, LEG2))


def draw_sandwich(d, cam, x, y, s, ang=0.0):
    w, h = 54 * s, 13 * s
    parts = [((236, 190, 110), -1.6), ((90, 190, 80), -0.55), ((230, 70, 60), 0.15), ((250, 220, 120), 0.75),
             ((236, 190, 110), 1.6)]
    for c, k in parts:
        yy = y + k * h
        pts = [(x - w, yy - h * 0.6), (x + w, yy - h * 0.8), (x + w * 1.05, yy + h * 0.5), (x - w * 0.95, yy + h * 0.6)]
        if c == (90, 190, 80):
            pts = [(x - w * 1.1, yy - h * 0.2), (x - w * 0.5, yy - h * 0.7), (x, yy - h * 0.1), (x + w * 0.5, yy - h * 0.7),
                   (x + w * 1.12, yy), (x, yy + h * 0.6)]
        poly(d, cam, rot_pts(pts, x, y, ang), c)


def draw_steve(img, d, cam, x, y, s=1.0, f=1, pose=None, expr="neutral", gray=0.0, t=0.0, look=(0.0, 0.0),
               sandwich=False, ghost=False, blink=True, grade=True):
    pose = pose or POSES["stand"]
    J = steve_joints(x, y, s, f, pose)
    ink = INK if not ghost else (205, 225, 250)
    if gray:
        ink = mix(ink, (120, 120, 125), gray)
    lw = 13 * s
    # back limbs first (slightly lighter)
    back_ink = mix(ink, (90, 90, 110), 0.35) if not ghost else (180, 205, 240)
    line(d, cam, J["rl"], back_ink, lw, grade)
    line(d, cam, J["ra"], back_ink, lw, grade)
    line(d, cam, [J["hip"], J["neck"]], ink, lw * 1.1, grade)
    line(d, cam, J["ll"], ink, lw, grade)
    line(d, cam, J["la"], ink, lw, grade)
    if sandwich:
        hx, hy = J["la"][2]
        draw_sandwich(d, cam, hx + 6 * s * f, hy - 10 * s, s * 0.9, ang=-0.15 * f)
    draw_head(img, d, cam, J["head"], s, f, pose.get("tilt", 0), expr, gray, t, look, ghost, blink, grade)
    return J


def draw_head(img, d, cam, c, s, f, tilt, expr, gray, t, look, ghost, blink, grade):
    hx, hy = c
    r = HR * s
    ta = math.radians(tilt * f)
    ca, sa = math.cos(ta), math.sin(ta)

    def hp(u, v):
        u *= f
        return (hx + (u * ca - v * sa) * r, hy + (u * sa + v * ca) * r)

    if ghost:
        tones = [(235, 245, 255), (215, 230, 250), (195, 215, 245)]
    else:
        tones = SKIN
    if gray:
        tones = [mix(tc, (150, 150, 155), gray) for tc in tones]
    ctr = hp(-0.15, -0.2)
    pts = [hp(u, v) for u, v in HEAD_SHAPE]
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        mx, my = (a[0] + b[0]) / 2 - hx, (a[1] + b[1]) / 2 - hy
        k = (-mx * 0.7 - my * 0.7) / r  # light from top-left
        tone = tones[0] if k > 0.25 else tones[1] if k > -0.35 else tones[2]
        poly(d, cam, [ctr, a, b], tone, grade)
    # face
    ink = INK if not ghost else (90, 120, 170)
    if gray:
        ink = mix(ink, (90, 90, 95), gray)
    ex = [0.05, 0.55]  # eye u positions (towards facing)
    ey = -0.12
    lx, ly = look
    blink_now = blink and (hash01(int(t * 2.3), 7) > 0.86) and ((t * 2.3) % 1 < 0.18)
    E = expr
    eye_w, eye_h, pup = 0.2, 0.27, 0.11
    if E == "shock":
        eye_w, eye_h, pup = 0.25, 0.34, 0.06
    if E == "despair":
        eye_w, eye_h, pup = 0.22, 0.3, 0.13
    closed = E in ("relief", "dead") or blink_now
    for i, u in enumerate(ex):
        cx, cy = hp(u, ey)
        if closed:
            if E == "dead":
                line(d, cam, [hp(u - 0.12, ey - 0.1), hp(u + 0.12, ey + 0.1)], ink, 5 * s, grade)
                line(d, cam, [hp(u - 0.12, ey + 0.1), hp(u + 0.12, ey - 0.1)], ink, 5 * s, grade)
            else:
                line(d, cam, [hp(u - 0.14, ey + 0.04), hp(u, ey - 0.08), hp(u + 0.14, ey + 0.04)], ink, 5 * s, grade)
            continue
        hgt = eye_h * (0.45 if E == "focus" else 1.0)
        pe = [hp(u + eye_w * math.cos(k * math.pi / 4), ey + hgt * math.sin(k * math.pi / 4)) for k in range(8)]
        poly(d, cam, pe, WHITE if not ghost else (250, 252, 255), grade)
        px, py = hp(u + 0.06 + lx * 0.08, ey + 0.02 + ly * 0.1)
        circle(d, cam, px, py, pup * r if not ghost else pup * r * 0.8, ink, grade)
        if E == "smug":  # heavy eyelid
            lid = [hp(u - eye_w - 0.03, ey - hgt - 0.05), hp(u + eye_w + 0.03, ey - hgt - 0.05),
                   hp(u + eye_w + 0.04, ey + 0.02), hp(u - eye_w - 0.04, ey + 0.02)]
            poly(d, cam, lid, tones[1], grade)
            line(d, cam, [hp(u - eye_w, ey + 0.02), hp(u + eye_w, ey + 0.02)], ink, 4 * s, grade)
    # brows
    bw = 0.17
    by = ey - 0.36
    for i, u in enumerate(ex):
        inner = 1 if i == 0 else -1  # which side is towards face centre
        if E == "shock":
            a, b = (u - bw, by - 0.14), (u + bw, by - 0.14)
        elif E == "focus" or E == "angry":
            a, b = (u - bw, by + (0.1 if i == 1 else -0.04)), (u + bw, by + (0.1 if i == 0 else -0.04))
            if i == 0:
                a, b = (u - bw, by - 0.04), (u + bw, by + 0.12)
            else:
                a, b = (u - bw, by + 0.12), (u + bw, by - 0.04)
        elif E == "despair" or E == "worried":
            if i == 0:
                a, b = (u - bw, by + 0.06), (u + bw, by - 0.1)
            else:
                a, b = (u - bw, by - 0.1), (u + bw, by + 0.06)
        elif E == "smug":
            a, b = ((u - bw, by - (0.12 if i == 1 else 0.0)), (u + bw, by - (0.16 if i == 1 else 0.02)))
        else:
            a, b = (u - bw, by), (u + bw, by - 0.02)
        line(d, cam, [hp(*a), hp(*b)], ink, 6 * s, grade)
    # mouth
    mu, mv = 0.32, 0.42
    if E == "shock":
        pts = [hp(mu + 0.12 * math.cos(k * math.pi / 4), mv + 0.15 * math.sin(k * math.pi / 4)) for k in range(8)]
        poly(d, cam, pts, ink, grade)
    elif E in ("relief", "happy"):
        pts = [hp(mu - 0.26, mv - 0.06), hp(mu + 0.26, mv - 0.08), hp(mu + 0.14, mv + 0.16), hp(mu - 0.12, mv + 0.16)]
        poly(d, cam, pts, ink, grade)
        poly(d, cam, [hp(mu - 0.1, mv + 0.08), hp(mu + 0.1, mv + 0.07), hp(mu + 0.06, mv + 0.15), hp(mu - 0.06, mv + 0.15)],
             (230, 90, 90), grade)
    elif E == "smug":
        line(d, cam, [hp(mu - 0.2, mv + 0.04), hp(mu + 0.08, mv + 0.04), hp(mu + 0.24, mv - 0.08)], ink, 5 * s, grade)
    elif E == "despair" or E == "worried":
        line(d, cam, [hp(mu - 0.2, mv + 0.1), hp(mu - 0.07, mv), hp(mu + 0.07, mv + 0.04), hp(mu + 0.2, mv + 0.1)],
             ink, 5 * s, grade)
    elif E == "focus":
        line(d, cam, [hp(mu - 0.18, mv + 0.04), hp(mu + 0.18, mv + 0.02)], ink, 6 * s, grade)
    elif E == "dead":
        line(d, cam, [hp(mu - 0.15, mv + 0.06), hp(mu + 0.15, mv + 0.06)], ink, 4 * s, grade)
    else:
        line(d, cam, [hp(mu - 0.14, mv + 0.04), hp(mu + 0.12, mv + 0.02)], ink, 5 * s, grade)


def draw_halo(d, cam, x, y, s, t):
    X, Y = cam.p(x, y)
    rx, ry = cam.L(46 * s), cam.L(13 * s)
    w = max(2, int(cam.L(9 * s)))
    d.ellipse([X - rx, Y - ry, X + rx, Y + ry], outline=(255, 226, 90), width=w)


def ghost_layer(img, cam, x, y, s, t, f=1, alpha=0.78, pose=None):
    """Draw a translucent ghost Steve with a halo."""
    bx0, by0 = cam.p(x - 220 * s, y - 520 * s)
    bx1, by1 = cam.p(x + 220 * s, y + 40 * s)
    bx0, by0 = int(max(0, bx0)), int(max(0, by0))
    bx1, by1 = int(min(W, bx1)), int(min(H, by1))
    if bx1 <= bx0 or by1 <= by0:
        return
    layer = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    c2 = cam.shifted(bx0, by0)
    p = pose or dict(hip=(0, 0), torso=0, la=(40 + 10 * math.sin(t * 4), 70), ra=(-40 - 10 * math.sin(t * 4), -70),
                     ll=(10, 30), rl=(-6, 25), tilt=6 * math.sin(t * 2))
    J = draw_steve(layer, ld, c2, x, y, s, f, p, expr="relief", ghost=True, t=t, grade=False)
    hx, hy = J["head"]
    draw_halo(ld, c2, hx, hy - HR * s * 1.25, s, t)
    # wispy tail instead of feet
    composite_layer(img, layer, alpha, (bx0, by0))


# ---------------------------------------------------------------- SEAGULL
def draw_seagull(d, cam, x, y, s, t, f=1, flap_speed=14.0, carrying=False):
    fl = math.sin(t * flap_speed)
    wy = -60 * fl * s
    body = [(-55, 0), (-20, -22), (35, -20), (60, -6), (40, 14), (-30, 16)]
    B = [(x + u * s * f, y + v * s) for u, v in body]
    # far wing
    poly(d, cam, [(x - 5 * s * f, y - 12 * s), (x + 25 * s * f, y - 14 * s), (x - 30 * s * f, y + wy * 0.8 - 30 * s)],
         (150, 160, 175))
    poly(d, cam, [B[0], B[1], B[5]], (220, 225, 232))
    poly(d, cam, [B[1], B[2], B[4], B[5]], (250, 250, 250))
    poly(d, cam, [B[2], B[3], B[4]], (232, 236, 240))
    # head
    hx, hy = x + 48 * s * f, y - 26 * s
    poly(d, cam, ngon(hx, hy, 20 * s, 6, 0.3), (250, 250, 252))
    poly(d, cam, [(hx + 14 * s * f, hy - 4 * s), (hx + 44 * s * f, hy + 2 * s), (hx + 14 * s * f, hy + 8 * s)], (250, 160, 40))
    circle(d, cam, hx + 6 * s * f, hy - 6 * s, 4.5 * s, INK)
    # angry brow
    line(d, cam, [(hx - 2 * s * f, hy - 16 * s), (hx + 14 * s * f, hy - 10 * s)], INK, 3.5 * s)
    # near wing
    poly(d, cam, [(x - 12 * s * f, y - 10 * s), (x + 22 * s * f, y - 12 * s), (x - 20 * s * f, y + wy - 40 * s)],
         (190, 198, 210))
    poly(d, cam, [(x - 20 * s * f, y + wy - 40 * s), (x - 4 * s * f, y + wy * 0.6 - 22 * s),
                  (x - 48 * s * f, y + wy * 1.2 - 58 * s)], (60, 60, 70))
    # tail
    poly(d, cam, [(x - 50 * s * f, y - 4 * s), (x - 85 * s * f, y - 16 * s), (x - 78 * s * f, y + 10 * s)], (60, 60, 70))
    # legs
    line(d, cam, [(x + 0, y + 14 * s), (x - 8 * s * f, y + 34 * s)], (250, 160, 40), 4 * s)
    if carrying:
        draw_sandwich(d, cam, x + 70 * s * f, y + 6 * s, s * 0.7, ang=0.25 * f)


# ---------------------------------------------------------------- FISH
def draw_fish(d, cam, x, y, s, t, seed=0, color=(250, 140, 60)):
    ph = t * 9 + seed * 2.1
    hop = abs(math.sin(ph)) * 34 * s
    ang = math.sin(ph * 1.0) * 0.6
    cy = y - hop
    body = [(-40, 0), (-10, -18), (25, -14), (42, 0), (25, 14), (-10, 18)]
    P = rot_pts([(x + u * s, cy + v * s) for u, v in body], x, cy, ang)
    tail = rot_pts([(x - 38 * s, cy), (x - 64 * s, cy - 18 * s), (x - 60 * s, cy + 18 * s)], x, cy, ang)
    poly(d, cam, tail, shade(color, 0.8))
    poly(d, cam, [P[0], P[1], P[2], P[3]], color)
    poly(d, cam, [P[0], P[3], P[4], P[5]], shade(color, 0.85))
    e = rot_pts([(x + 24 * s, cy - 5 * s)], x, cy, ang)[0]
    circle(d, cam, e[0], e[1], 4.5 * s, INK)


# ---------------------------------------------------------------- THE MOGGER
MOG_SKIN = [(236, 190, 150), (214, 166, 128), (186, 140, 106), (250, 214, 178)]
MOG_TOP = [(40, 40, 54), (58, 58, 76), (28, 28, 40)]
MOG_PANTS = [(46, 54, 92), (36, 42, 74), (58, 68, 112)]


def _limb_quad(a, b, wa, wb):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    return [(a[0] + nx * wa, a[1] + ny * wa), (b[0] + nx * wb, b[1] + ny * wb),
            (b[0] - nx * wb, b[1] - ny * wb), (a[0] - nx * wa, a[1] - ny * wa)]


def _faceted_limb(d, cam, a, b, wa, wb, tones, grade=False):
    q = _limb_quad(a, b, wa, wb)
    m1 = ((q[0][0] + q[3][0]) / 2, (q[0][1] + q[3][1]) / 2)
    m2 = ((q[1][0] + q[2][0]) / 2, (q[1][1] + q[2][1]) / 2)
    mid = ((m1[0] + m2[0]) / 2 + (wa - wb) * 0.3, (m1[1] + m2[1]) / 2)
    poly(d, cam, [q[0], q[1], mid], tones[0], grade)
    poly(d, cam, [q[1], q[2], mid], tones[1], grade)
    poly(d, cam, [q[2], q[3], mid], tones[2], grade)
    poly(d, cam, [q[3], q[0], mid], tones[1], grade)


def mogger_points(x, y, s):
    """Key world points for the Mogger (for camera targeting)."""
    return dict(jaw=(x + 70 * s, y - 800 * s), head=(x, y - 860 * s), top=(x, y - 1010 * s),
                chin=(x, y - 750 * s))


def draw_mogger(d, cam, x, y, s, t, walk=0.0, flex=0.0, breathe=1.0):
    """Front view. walk: phase in radians (animates legs and arms). flex: 0..1 raises arms into a flex."""
    def P(u, v):
        return (x + u * s, y + v * s)

    sw = math.sin(walk)
    bob = (abs(math.cos(walk)) * 10 + math.sin(t * 2.2) * 4 * breathe) * s
    y0 = y
    y = y - bob
    # legs (front view, knees lift alternately)
    for side, ph in ((-1, sw), (1, -sw)):
        lift = max(0, ph) * 70
        hip = P(side * 62, -420)
        knee = P(side * 70, -215 - lift)
        ank = (x + side * 66 * s, y0 - 30 * s - lift * 0.5 * s)
        _faceted_limb(d, cam, hip, knee, 52 * s, 44 * s, MOG_PANTS)
        _faceted_limb(d, cam, knee, ank, 44 * s, 34 * s, MOG_PANTS)
        poly(d, cam, [(ank[0] - 40 * s, ank[1] - 4 * s), (ank[0] + 40 * s, ank[1] - 4 * s),
                      (ank[0] + 52 * s, ank[1] + 30 * s), (ank[0] - 46 * s, ank[1] + 30 * s)], (22, 22, 30), False)
    # torso V
    chestL, chestR = P(-205, -700), P(205, -700)
    shL, shR = P(-210, -742), P(210, -742)
    wL, wR = P(-82, -420), P(82, -420)
    nL, nR = P(-62, -770), P(62, -770)
    mid = P(0, -560)
    pec = P(0, -665)
    poly(d, cam, [wL, mid, chestL], MOG_TOP[0], False)
    poly(d, cam, [wR, mid, chestR], MOG_TOP[2], False)
    poly(d, cam, [wL, wR, mid], MOG_TOP[1], False)
    poly(d, cam, [chestL, mid, pec], MOG_TOP[1], False)
    poly(d, cam, [chestR, mid, pec], MOG_TOP[0], False)
    # traps / shoulders skin (tank top straps)
    poly(d, cam, [nL, shL, chestL, P(-120, -720)], MOG_SKIN[0], False)
    poly(d, cam, [nR, shR, chestR, P(120, -720)], MOG_SKIN[1], False)
    poly(d, cam, [nL, nR, P(95, -722), pec, P(-95, -722)], MOG_SKIN[3], False)
    poly(d, cam, [P(-95, -722), pec, P(-120, -720), P(-150, -700), P(-60, -655)], MOG_TOP[1], False)
    poly(d, cam, [P(95, -722), pec, P(120, -720), P(150, -700), P(60, -655)], MOG_TOP[0], False)
    # arms
    for side in (-1, 1):
        swing = (-sw if side < 0 else sw) * 18
        sh = P(side * 215, -728)
        if flex > 0:
            ua = lerp(10 + swing, 95, flex)
            la = lerp(5 + swing * 1.3, 175, flex)
        else:
            ua, la = 10 + swing, 5 + swing * 1.3
        a1, a2 = math.radians(ua), math.radians(la)
        el = (sh[0] + side * math.sin(a1) * 190 * s, sh[1] + math.cos(a1) * 190 * s)
        wr = (el[0] + side * math.sin(a2) * 170 * s, el[1] + math.cos(a2) * 170 * s)
        tones = [MOG_SKIN[0], MOG_SKIN[1], MOG_SKIN[2]] if side < 0 else [MOG_SKIN[1], MOG_SKIN[2], MOG_SKIN[2]]
        _faceted_limb(d, cam, sh, el, 52 * s, 44 * s, tones)
        # bicep bulge
        bm = ((sh[0] + el[0]) / 2, (sh[1] + el[1]) / 2)
        poly(d, cam, ngon(bm[0] + side * 14 * s, bm[1], 52 * s, 6, 0.4 + walk * 0.0), tones[0], False)
        _faceted_limb(d, cam, el, wr, 42 * s, 32 * s, tones)
        poly(d, cam, ngon(wr[0], wr[1] + 10 * s, 40 * s, 6, 0.2), tones[1], False)
    # neck
    poly(d, cam, [P(-62, -770), P(62, -770), P(54, -820), P(-54, -820)], MOG_SKIN[2], False)
    poly(d, cam, [P(-62, -770), P(0, -770), P(-30, -820), P(-54, -820)], MOG_SKIN[1], False)
    # head: absurd jaw
    hv = {"tl": (-58, -965), "tr": (58, -965), "Tl": (-90, -925), "Tr": (90, -925), "cl": (-100, -862),
          "cr": (100, -862), "jl": (-122, -792), "jr": (122, -792), "kl": (-62, -742), "kr": (62, -742),
          "n": (8, -850), "ml": (-40, -790), "mr": (40, -790), "fc": (0, -912)}
    Hh = {k: P(*v) for k, v in hv.items()}
    faces = [("tl", "tr", "fc", 3), ("tl", "fc", "Tl", 0), ("tr", "Tr", "fc", 1), ("Tl", "fc", "cl", 0),
             ("Tr", "cr", "fc", 1), ("fc", "cl", "n", 3), ("fc", "cr", "n", 0), ("cl", "jl", "ml", 1),
             ("cl", "ml", "n", 0), ("cr", "mr", "jr", 2), ("cr", "n", "mr", 1), ("jl", "kl", "ml", 2),
             ("jr", "mr", "kr", 2), ("ml", "kl", "kr", 1), ("ml", "kr", "mr", 0), ("n", "ml", "mr", 3)]
    for a, b, c, k in faces:
        poly(d, cam, [Hh[a], Hh[b], Hh[c]], MOG_SKIN[k], False)
    # jaw edge highlight
    line(d, cam, [Hh["jr"], Hh["kr"]], (255, 236, 206), 5 * s, False)
    line(d, cam, [Hh["jl"], Hh["kl"]], (160, 118, 90), 4 * s, False)
    # ears
    poly(d, cam, [P(-100, -880), P(-118, -870), P(-112, -830), P(-98, -838)], MOG_SKIN[2], False)
    poly(d, cam, [P(100, -880), P(118, -870), P(112, -830), P(98, -838)], MOG_SKIN[1], False)
    # hair
    poly(d, cam, [P(-96, -918), P(-90, -985), P(-20, -1012), P(60, -1004), P(100, -975), P(98, -920), P(70, -950),
                  P(-30, -955)], (30, 26, 34), False)
    poly(d, cam, [P(-20, -1012), P(60, -1004), P(100, -975), P(20, -985)], (62, 54, 70), False)
    # brows
    poly(d, cam, [P(-62, -900), P(-14, -896), P(-14, -886), P(-62, -886)], (30, 26, 34), False)
    poly(d, cam, [P(62, -904), P(14, -896), P(14, -886), P(62, -890)], (30, 26, 34), False)
    # TINY sunglasses
    poly(d, cam, [P(-46, -878), P(-18, -878), P(-20, -866), P(-44, -866)], (10, 10, 16), False)
    poly(d, cam, [P(46, -878), P(18, -878), P(20, -866), P(44, -866)], (10, 10, 16), False)
    line(d, cam, [P(-18, -875), P(18, -875)], (10, 10, 16), 3 * s, False)
    poly(d, cam, [P(26, -877), P(32, -877), P(28, -869)], (255, 255, 255), False)
    # nose + smirk + chin cleft
    poly(d, cam, [P(4, -870), P(16, -828), P(-6, -828)], MOG_SKIN[2], False)
    line(d, cam, [P(-26, -800), P(18, -800), P(34, -810)], (120, 70, 60), 4.5 * s, False)
    line(d, cam, [P(0, -760), P(0, -748)], (160, 118, 90), 3 * s, False)


def mogger_layer(img, cam, x, y, s, t, walk=0.0, flex=0.0, glow=1.0, rim=(170, 240, 255)):
    """Draw the Mogger onto an RGBA layer with a glowing rim light, then composite."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    draw_mogger(ld, cam, x, y, s, t, walk, flex)
    a = layer.getchannel("A")
    bbox = a.getbbox()
    if not bbox:
        return
    if glow > 0:
        small = a.resize((W // 6, H // 6), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
        g = small.resize((W, H), Image.BILINEAR)
        pulse = 0.75 + 0.25 * math.sin(t * 5)
        ga = np.asarray(g, dtype=np.float32) * (1.1 * glow * pulse)
        ga = np.clip(ga, 0, 255).astype(np.uint8)
        glow_im = Image.new("RGBA", (W, H), rim + (0,))
        glow_im.putalpha(Image.fromarray(ga))
        img.paste(glow_im, (0, 0), glow_im)
        # rim edge: pixels whose neighbour (down-right) is empty
        an = np.asarray(a) > 0
        sh = int(max(3, cam.L(9 * s)))
        shifted = np.zeros_like(an)
        shifted[sh:, sh:] = an[:-sh, :-sh]
        edge = an & ~shifted
        la = np.asarray(layer).copy()
        la[edge, 0] = rim[0]
        la[edge, 1] = rim[1]
        la[edge, 2] = rim[2]
        layer = Image.fromarray(la, "RGBA")
    img.paste(layer, (0, 0), layer)


# ---------------------------------------------------------------- misc shapes
def cloud_shape(cx, cy, w, h, seed=0, n=14):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        bump = 1 + 0.14 * math.sin(a * 5 + seed) * (1 if i % 2 else 0.6)
        pts.append((cx + math.cos(a) * w / 2 * bump, cy + math.sin(a) * h / 2 * bump))
    return pts


def draw_poly_cloud(d, cam, cx, cy, w, h, tones, seed=0, grade=True):
    pts = cloud_shape(cx, cy, w, h, seed)
    n = len(pts)
    c = (cx - w * 0.08, cy - h * 0.12)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        my = (a[1] + b[1]) / 2 - cy
        tone = tones[0] if my < -h * 0.1 else tones[1] if my < h * 0.2 else tones[2]
        poly(d, cam, [c, a, b], tone, grade)


def red_x(d, cx, cy, r, ang=0.0):
    for k in (math.pi / 4, -math.pi / 4):
        a = k + ang
        L, Wd = r, r * 0.26
        ux, uy = math.cos(a), math.sin(a)
        vx, vy = -uy, ux
        pts = [(cx + ux * L + vx * Wd, cy + uy * L + vy * Wd), (cx + ux * L - vx * Wd, cy + uy * L - vy * Wd),
               (cx - ux * L - vx * Wd, cy - uy * L - vy * Wd), (cx - ux * L + vx * Wd, cy - uy * L + vy * Wd)]
        sh = [(x + 8, y + 10) for x, y in pts]
        d.polygon(sh, fill=INK)
    for k in (math.pi / 4, -math.pi / 4):
        a = k + ang
        L, Wd = r, r * 0.26
        ux, uy = math.cos(a), math.sin(a)
        vx, vy = -uy, ux
        pts = [(cx + ux * L + vx * Wd, cy + uy * L + vy * Wd), (cx + ux * L - vx * Wd, cy + uy * L - vy * Wd),
               (cx - ux * L - vx * Wd, cy - uy * L - vy * Wd), (cx - ux * L + vx * Wd, cy - uy * L + vy * Wd)]
        d.polygon(pts, fill=RED, outline=WHITE, width=6)


def green_check(d, cx, cy, r, ang=0.0):
    base = [(-0.95, 0.0), (-0.6, -0.35), (-0.25, 0.05), (0.62, -0.85), (0.98, -0.5), (-0.25, 0.75)]
    pts = rot_pts([(cx + u * r, cy + v * r) for u, v in base], cx, cy, ang)
    d.polygon([(x + 8, y + 10) for x, y in pts], fill=INK)
    d.polygon(pts, fill=GREEN, outline=WHITE, width=6)
