"""Paper-cutout drawing kit: wobbly hand-cut shapes, stop-motion boil,
stacked drop shadows, lighting, grain, captions."""
import math
import os
import zlib
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
SS = 2                      # supersampling factor for crisp anti-aliased edges
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "fredoka-latin-700-normal.woff2")
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"


# ------------------------------------------------------------------ colour
def C(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def shade(c, k, a=None):
    return (min(255, int(c[0] * k)), min(255, int(c[1] * k)), min(255, int(c[2] * k)),
            c[3] if a is None else a)


def mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(4))


def alpha(c, a):
    return (c[0], c[1], c[2], int(a))


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(u):            # snappy expo-ish
    u = clamp(u)
    return 1 - (1 - u) ** 4


def ease_back(u, s=1.9):    # snap with a little overshoot
    u = clamp(u)
    u -= 1
    return u * u * ((s + 1) * u + s) + 1


def ease_io(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_io5(u):
    u = clamp(u)
    return u * u * u * (u * (u * 6 - 15) + 10)


def lerp(a, b, t):
    return a + (b - a) * t


def rng(seed):
    return np.random.default_rng(seed & 0xFFFFFFFF)


def sid_of(name):
    return zlib.crc32(name.encode())


def rot(v, a):
    """rotate vector(s) clockwise on screen (y down) by a radians"""
    v = np.asarray(v, float)
    c, s = math.cos(a), math.sin(a)
    if v.ndim == 1:
        return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])
    return np.stack([v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c], 1)


# ------------------------------------------------------------------ geometry
def subdivide(pts, seg, closed=True):
    out = []
    n = len(pts)
    m = n if closed else n - 1
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % n]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(d / seg))
        for j in range(k):
            out.append(a + (b - a) * (j / k))
    if not closed:
        out.append(pts[-1])
    return np.array(out)


def ellipse_pts(cx, cy, rx, ry, ang=0.0, n=None):
    if n is None:
        n = int(clamp(math.pi * (rx + ry) / 9, 14, 72))
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    p = np.stack([np.cos(t) * rx, np.sin(t) * ry], 1)
    if ang:
        p = rot(p, ang)
    return p + [cx, cy]


def rrect_pts(x0, y0, x1, y1, r=0):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    if r <= 0.5:
        return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(5):
            a = math.radians(a0 + k * 22.5)
            pts.append([cx + math.cos(a) * r, cy + math.sin(a) * r])
    return np.array(pts)


def capsule_pts(p1, p2, r1, r2):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    d = p2 - p1
    L = math.hypot(*d) + 1e-6
    ang = math.atan2(d[1], d[0])
    pts = []
    for k in range(9):
        a = ang + math.pi / 2 + k * math.pi / 8
        pts.append(p1 + [math.cos(a) * r1, math.sin(a) * r1])
    for k in range(9):
        a = ang - math.pi / 2 + k * math.pi / 8
        pts.append(p2 + [math.cos(a) * r2, math.sin(a) * r2])
    return np.array(pts)


# ------------------------------------------------------------------ camera
class Cam:
    def __init__(self, cx, cy, z, sx=0.0, sy=0.0):
        self.cx, self.cy, self.z, self.sx, self.sy = cx, cy, z, sx, sy

    def ts(self, pts):
        pts = np.asarray(pts, float)
        return (pts - [self.cx, self.cy]) * self.z + [W / 2 + self.sx, H / 2 + self.sy]

    def ts1(self, x, y):
        return ((x - self.cx) * self.z + W / 2 + self.sx, (y - self.cy) * self.z + H / 2 + self.sy)


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, cam, boil, rim=True):
        self.cam = cam
        self.boil = boil
        self.img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")
        self.rim = rim
        self.used = False
        self.pre = None          # optional world-space pre-transform (e.g. paper "spin" flip)

    # wobble: static "hand-cut" irregularity (world units) + boil jitter (screen px)
    def _prep(self, name, pts, seg=26, cut=1.4, jit=1.3, closed=True):
        pts = np.asarray(pts, float)
        if seg:
            pts = subdivide(pts, seg, closed)
        if self.pre is not None:
            pts = self.pre(pts)
        sid = sid_of(name)
        z = self.cam.z
        n = len(pts)
        cutoff = rng(sid).normal(0, 1, (n, 2)) * (cut / math.sqrt(max(z, 0.3)))
        sp = self.cam.ts(pts + cutoff)
        sp += rng(sid * 31 + self.boil * 7919 + 17).uniform(-jit, jit, (n, 2))
        return sp

    def _visible(self, sp, pad=40):
        return not (sp[:, 0].max() < -pad or sp[:, 0].min() > W + pad or
                    sp[:, 1].max() < -pad or sp[:, 1].min() > H + pad)

    def poly(self, name, pts, fill, rim=None, seg=26, cut=1.4, jit=1.3, rimoff=(3, 4)):
        sp = self._prep(name, pts, seg, cut, jit)
        if not self._visible(sp):
            return
        self.used = True
        rim = self.rim if rim is None else rim
        if rim and fill[3] > 200:
            sh = (sp + rimoff) * SS
            self.d.polygon([tuple(p) for p in sh], fill=(18, 12, 30, 110))
        self.d.polygon([tuple(p) for p in sp * SS], fill=fill)

    def ellipse(self, name, cx, cy, rx, ry, fill, ang=0.0, rim=None, cut=1.0, jit=1.2, n=None):
        self.poly(name, ellipse_pts(cx, cy, rx, ry, ang, n), fill, rim, seg=0, cut=cut, jit=jit)

    def rect(self, name, x0, y0, x1, y1, fill, r=0, rim=None, cut=1.4, jit=1.3):
        self.poly(name, rrect_pts(x0, y0, x1, y1, r), fill, rim, cut=cut, jit=jit)

    def capsule(self, name, p1, p2, r1, r2, fill, rim=None, jit=1.2):
        self.poly(name, capsule_pts(p1, p2, r1, r2), fill, rim, seg=0, cut=0.8, jit=jit)

    def line(self, name, pts, width, fill, jit=1.0):
        sp = self._prep(name, pts, seg=0, cut=0.5, jit=jit, closed=False)
        if not self._visible(sp):
            return
        self.used = True
        w = max(1, int(width * self.cam.z * SS))
        self.d.line([tuple(p) for p in sp * SS], fill=fill, width=w, joint="curve")
        r = w / 2
        for p in (sp[0] * SS, sp[-1] * SS):
            self.d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=fill)

    def text(self, name, s, x, y, size, fill, ang=0.0):
        sx, sy = self.cam.ts1(x, y)
        j = rng(sid_of(name) + self.boil * 13).uniform(-1.3, 1.3, 2)
        px = int(size * self.cam.z * SS)
        if px < 4:
            return
        img = _text_sprite(s, px, fill)
        if ang:
            img = img.rotate(ang, resample=Image.BICUBIC, expand=True)
        self.used = True
        comp(self.img, img, (sx + j[0]) * SS - img.width / 2, (sy + j[1]) * SS - img.height / 2)


@lru_cache(maxsize=256)
def _text_sprite(s, px, fill):
    f = ImageFont.truetype(FONT, px)
    bb = f.getbbox(s)
    pad = px // 6
    im = Image.new("RGBA", (bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((pad - bb[0] + px * 0.03, pad - bb[1] + px * 0.05), s, font=f, fill=(18, 12, 30, 110))
    d.text((pad - bb[0], pad - bb[1]), s, font=f, fill=fill)
    return im


# ------------------------------------------------------------------ compositing
def comp(base, img, x, y):
    """alpha_composite with clipping (negative / overflowing offsets allowed)"""
    x, y = int(x), int(y)
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(img.width, base.width - x), min(img.height, base.height - y)
    if x1 <= x0 or y1 <= y0:
        return
    if (x0, y0, x1, y1) != (0, 0, img.width, img.height):
        img = img.crop((x0, y0, x1, y1))
    base.alpha_composite(img, (x + x0, y + y0))


def down(canvas):
    return canvas.img.reduce(SS)


def drop_shadow(layer, off=(7, 11), blur=7, opacity=0.5):
    a = layer.getchannel("A")
    small = a.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur / 4 + 0.5))
    a2 = small.resize((W, H), Image.BILINEAR)
    a2 = a2.point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", (W, H), (14, 8, 28, 0))
    sh.putalpha(a2)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(sh, (off[0], off[1]))
    return out


_GRAIN = None
_VIG = None
_FILM = None


def paper_grain():
    global _GRAIN
    if _GRAIN is None:
        r = rng(4242)
        GW, GH = W + 256, H + 256
        fine = r.normal(0, 1, (GH, GW)).astype(np.float32)
        im = Image.fromarray(np.uint8(np.clip(fine * 40 + 128, 0, 255)))
        fib = np.asarray(im.resize((GW // 6, GH // 2), Image.BILINEAR).resize((GW, GH), Image.BICUBIC), np.float32) - 128
        blot = np.asarray(im.resize((GW // 40, GH // 40), Image.BILINEAR).resize((GW, GH), Image.BICUBIC), np.float32) - 128
        g = 1 + fine * 0.018 + fib / 40 * 0.035 + blot / 40 * 0.05
        _GRAIN = g.astype(np.float32)
    return _GRAIN


def vignette():
    global _VIG
    if _VIG is None:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
        _VIG = (1 - 0.42 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
    return _VIG


def film_grain(f):
    global _FILM
    if _FILM is None:
        r = rng(99)
        _FILM = [r.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    g = _FILM[f % 6]
    r = rng(f * 3 + 1)
    g = np.roll(g, (int(r.integers(0, H // 2)), int(r.integers(0, W // 2))), (0, 1))
    g = np.repeat(np.repeat(g, 2, 0), 2, 1)
    return g[..., None] * 5.0


def light_map(cam, ambient, lights):
    """lights: list of (wx, wy, radius_world, (r,g,b) intensity, power)."""
    h4, w4 = H // 4, W // 4
    y, x = np.mgrid[0:h4, 0:w4].astype(np.float32)
    x = x * 4 + 2
    y = y * 4 + 2
    m = np.empty((h4, w4, 3), np.float32)
    m[:] = ambient
    for (wx, wy, rad, col, pw) in lights:
        sx, sy = cam.ts1(wx, wy)
        rs = rad * cam.z
        d2 = ((x - sx) ** 2 + (y - sy) ** 2) / (rs * rs)
        fall = np.clip(1 - d2, 0, 1) ** pw
        m += fall[..., None] * np.array(col, np.float32)
    im = Image.fromarray(np.uint8(np.clip(m * 100, 0, 255)))
    return np.asarray(im.resize((W, H), Image.BILINEAR), np.float32) / 100.0


def glow_add(base_f, emis_layer, strength=1.0, blur=18):
    a = np.asarray(emis_layer, np.float32)
    small = emis_layer.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur / 4))
    g = np.asarray(small.resize((W, H), Image.BILINEAR), np.float32)
    base_f += g[..., :3] * (g[..., 3:4] / 255.0) * strength
    al = a[..., 3:4] / 255.0
    base_f[:] = base_f * (1 - al) + a[..., :3] * al
    return base_f


# ------------------------------------------------------------------ captions
EMOJI = {"🤫", "🥋", "🔥"}


@lru_cache(maxsize=64)
def caption_sprite(text, size):
    f = ImageFont.truetype(FONT, size)
    ef = ImageFont.truetype(EMOJI_FONT, 109)
    stroke = max(4, int(size * 0.14))
    maxw = 840
    # word wrap (emoji counts as a word)
    words = text.split(" ")

    def wlen(w):
        if w in EMOJI:
            return size * 1.05
        return f.getlength(w)
    space = f.getlength(" ")
    lines, cur, cw = [], [], 0
    for w in words:
        l = wlen(w)
        if cur and cw + space + l > maxw:
            lines.append(cur)
            cur, cw = [w], l
        else:
            cw = cw + (space if cur else 0) + l
            cur.append(w)
    lines.append(cur)
    lh = int(size * 1.12)
    width = int(max(sum(wlen(w) for w in ln) + space * (len(ln) - 1) for ln in lines)) + stroke * 2 + 40
    height = lh * len(lines) + stroke * 2 + 40
    txt = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    y = 20 + stroke
    emo_layer = []
    for ln in lines:
        lw = sum(wlen(w) for w in ln) + space * (len(ln) - 1)
        x = (width - lw) / 2
        for w in ln:
            if w in EMOJI:
                emo_layer.append((w, x, y))
            else:
                d.text((x, y), w, font=f, fill=(255, 255, 255, 255), stroke_width=stroke,
                       stroke_fill=(27, 20, 48, 255))
            x += wlen(w) + space
        y += lh
    for (w, x, yy) in emo_layer:
        e = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
        ImageDraw.Draw(e).text((0, 0), w, font=ef, embedded_color=True)
        e = e.crop(e.getbbox()).resize((int(size * 0.98), int(size * 0.98)), Image.LANCZOS)
        txt.alpha_composite(e, (int(x), int(yy + size * 0.12)))
    # soft shadow
    sh = Image.new("RGBA", txt.size, (10, 6, 22, 0))
    sh.putalpha(txt.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.75)))
    out = Image.new("RGBA", (width + 16, height + 20), (0, 0, 0, 0))
    out.alpha_composite(sh, (12, 16))
    out.alpha_composite(txt, (2, 2))
    return out


def paste_caption(frame, text, size, cx, cy, scale=1.0, ang=0.0, op=1.0):
    spr = caption_sprite(text, size)
    if abs(scale - 1) > 1e-3:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BICUBIC)
    if ang:
        spr = spr.rotate(ang, resample=Image.BICUBIC, expand=True)
    if op < 1:
        a = spr.getchannel("A").point(lambda v: int(v * op))
        spr = spr.copy()
        spr.putalpha(a)
    comp(frame, spr, cx - spr.width / 2, cy - spr.height / 2)
