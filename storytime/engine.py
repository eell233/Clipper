"""Tiny 2D cartoon engine on top of Pillow + numpy.

- World space is a 1080x1920 design canvas; a camera (zoom, centre, shake) maps it to the frame.
- Everything is drawn at SS x resolution and reduced, which gives clean anti-aliased bold outlines.
- Outlines "boil": every vertex gets a small jitter that changes on threes (10 fps), the classic
  hand-drawn wobble.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
SS = 2
INK = (22, 18, 28)

_rng = np.random.default_rng(7)
NOISE = _rng.standard_normal((8192, 2))

FONT_PATH = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
_font_cache = {}


def font(size):
    size = max(8, int(size))
    if size not in _font_cache:
        _font_cache[size] = ImageFont.truetype(FONT_PATH, size)
    return _font_cache[size]


# ---------------------------------------------------------------- easing helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = clamp(t)
    return t ** 3


def ease_io(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def back_out(t, s=2.2):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def bounce_out(t):
    t = clamp(t)
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def seg(t, a, b):
    """0..1 progress of t through [a, b]."""
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def wob(t, f=1.0, ph=0.0):
    return math.sin(t * f * 2 * math.pi + ph)


# ---------------------------------------------------------------- shape point generators
def ellipse_pts(cx, cy, rx, ry, n=36, a0=0.0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + a0
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def arc_pts(cx, cy, rx, ry, a0, a1, n=20):
    a = np.linspace(a0, a1, n)
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def rrect_pts(x0, y0, x1, y1, r, n=6):
    r = min(r, abs(x1 - x0) / 2, abs(y1 - y0) / 2)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -np.pi / 2), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, np.pi / 2), (x0 + r, y0 + r, np.pi)):
        a = np.linspace(a0, a0 + np.pi / 2, n)
        pts.append(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1))
    return np.concatenate(pts)


def smooth(ctrl, closed=True, k=8):
    """Catmull-Rom through control points."""
    P = np.asarray(ctrl, float)
    n = len(P)
    if n < 3:
        return P
    out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = P[(i - 1) % n] if closed else P[max(i - 1, 0)]
        p1 = P[i]
        p2 = P[(i + 1) % n] if closed else P[i + 1]
        p3 = P[(i + 2) % n] if closed else P[min(i + 2, n - 1)]
        for s in np.linspace(0, 1, k, endpoint=False):
            s2, s3 = s * s, s * s * s
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * s3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


def quad_pts(p0, p1, p2, n=16):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.asarray, (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2


def star_pts(cx, cy, r1, r2, n=5, a0=-np.pi / 2):
    a = np.linspace(0, 2 * np.pi, 2 * n, endpoint=False) + a0
    r = np.where(np.arange(2 * n) % 2 == 0, r1, r2)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def heart_pts(cx, cy, s, n=40):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    return np.stack([cx + x * s / 16, cy + y * s / 16], 1)


# ---------------------------------------------------------------- canvas
def mat(tx=0, ty=0, sx=1, sy=1, rot=0):
    c, s = math.cos(rot), math.sin(rot)
    return np.array([[sx * c, -sy * s, tx], [sx * s, sy * c, ty], [0, 0, 1]], float)


class Canvas:
    def __init__(self, frame_idx, bg=(255, 255, 255)):
        self.img = Image.new("RGB", (W * SS, H * SS), bg)
        self.d = ImageDraw.Draw(self.img)
        self.boil = frame_idx // 3
        self.frame = frame_idx
        self.k = 0
        self.cam_zoom = 1.0
        self.cam_cx = W / 2
        self.cam_cy = H / 2
        self.cam_rot = 0.0
        self.shake = (0.0, 0.0)
        self.stack = [np.eye(3)]
        self.boil_amp = 2.2

    # camera ---------------------------------------------------------------
    def camera(self, zoom=1.0, cx=W / 2, cy=H / 2, shake=0.0, rot=0.0):
        self.cam_zoom, self.cam_cx, self.cam_cy, self.cam_rot = zoom, cx, cy, rot
        if shake > 0:
            f = self.frame
            self.shake = (shake * math.sin(f * 2.1) * math.cos(f * 0.7),
                          shake * math.cos(f * 1.7) * math.sin(f * 1.3 + 1))
        else:
            self.shake = (0.0, 0.0)

    def push(self, tx=0, ty=0, sx=1, sy=1, rot=0):
        self.stack.append(self.stack[-1] @ mat(tx, ty, sx, sy, rot))

    def pop(self):
        self.stack.pop()

    def scale_now(self):
        m = self.stack[-1]
        return math.sqrt(abs(m[0, 0] * m[1, 1] - m[0, 1] * m[1, 0])) * self.cam_zoom * SS

    def to_screen(self, pts):
        P = np.asarray(pts, float).reshape(-1, 2)
        m = self.stack[-1]
        X = P[:, 0] * m[0, 0] + P[:, 1] * m[0, 1] + m[0, 2]
        Y = P[:, 0] * m[1, 0] + P[:, 1] * m[1, 1] + m[1, 2]
        X = X - self.cam_cx
        Y = Y - self.cam_cy
        if self.cam_rot:
            c, s = math.cos(self.cam_rot), math.sin(self.cam_rot)
            X, Y = X * c - Y * s, X * s + Y * c
        X = (X * self.cam_zoom + W / 2 + self.shake[0]) * SS
        Y = (Y * self.cam_zoom + H / 2 + self.shake[1]) * SS
        return np.stack([X, Y], 1)

    def world_to_frame(self, x, y):
        p = self.to_screen([[x, y]])[0]
        return p[0] / SS, p[1] / SS

    def _jit(self, S, amp=None):
        self.k += 1
        a = (self.boil_amp if amp is None else amp) * SS
        if a <= 0:
            return S
        n = len(S)
        # smooth, low-frequency wobble along the outline (not per-vertex static)
        base = (self.k * 131 + self.boil * 977) % (len(NOISE) - 8)
        ph = NOISE[base:base + 4] * 3.0
        u = np.arange(n) / max(n, 1) * 2 * np.pi
        span = max(1.0, float(np.ptp(S[:, 0]) + np.ptp(S[:, 1])) / (SS * 220.0))
        hs = (1.0, 2.0, 3.0 + min(4.0, span))
        dx = sum(np.sin(u * h + ph[j, 0]) / (j + 1) for j, h in enumerate(hs))
        dy = sum(np.cos(u * h + ph[j, 1]) / (j + 1) for j, h in enumerate(hs))
        off = NOISE[base + 5] * 0.6
        return S + np.stack([dx + off[0], dy + off[1]], 1) * a * 0.75

    # primitives -----------------------------------------------------------
    def poly(self, pts, fill, w=7, outline=INK, boil=None):
        S = self._jit(self.to_screen(pts), boil)
        flat = [tuple(p) for p in S]
        if len(flat) < 3:
            return
        if fill is not None:
            self.d.polygon(flat, fill=fill)
        if w and outline is not None:
            lw = max(1, int(round(w * self.scale_now())))
            self.d.line(flat + [flat[0], flat[1]], fill=outline, width=lw, joint="curve")

    def line(self, pts, color=INK, w=7, boil=None, cap=True):
        S = self._jit(self.to_screen(pts), boil)
        flat = [tuple(p) for p in S]
        lw = max(1, int(round(w * self.scale_now())))
        self.d.line(flat, fill=color, width=lw, joint="curve")
        if cap and lw > 3:
            r = lw / 2
            for p in (flat[0], flat[-1]):
                self.d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)

    def limb(self, pts, color, w, ow=6, boil=None):
        """A noodle: thick ink line with a colored line on top (round caps)."""
        S = self._jit(self.to_screen(pts), boil)
        flat = [tuple(p) for p in S]
        sc = self.scale_now()
        lw_o = max(2, int(round((w + 2 * ow) * sc)))
        lw_i = max(1, int(round(w * sc)))
        for lw, col in ((lw_o, INK), (lw_i, color)):
            self.d.line(flat, fill=col, width=lw, joint="curve")
            r = lw / 2
            for p in (flat[0], flat[-1]):
                self.d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

    def ellipse(self, cx, cy, rx, ry, fill, w=7, outline=INK, n=None, boil=None):
        if n is None:
            n = int(clamp(max(rx, ry) * self.scale_now() / 6, 12, 60))
        self.poly(ellipse_pts(cx, cy, rx, ry, n), fill, w, outline, boil)

    def dot(self, cx, cy, r, fill):
        p = self.to_screen([[cx, cy]])[0]
        rr = r * self.scale_now()
        self.d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=fill)

    def rect_screen(self, x0, y0, x1, y1, fill):
        """Untransformed full-res rectangle in frame pixels (for overlays)."""
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=fill)

    def paste_glow(self, cx, cy, r, color, alpha=0.55):
        """Soft radial glow at a world point (aura)."""
        p = self.to_screen([[cx, cy]])[0]
        R = int(r * self.scale_now())
        if R < 4:
            return
        g = _glow_sprite(R, color, alpha)
        self.img.paste(g, (int(p[0] - R), int(p[1] - R)), g)

    def text(self, x, y, s, size, fill=(255, 255, 255), stroke=INK, sw=None, anchor="mm", rot=0):
        """Text in world coordinates (scaled by camera)."""
        p = self.to_screen([[x, y]])[0]
        sc = self.scale_now()
        f = font(size * sc)
        sw = int((size * 0.12 if sw is None else sw) * sc)
        if rot:
            draw_rotated_text(self.img, p, s, f, fill, stroke, sw, rot)
        else:
            self.d.text(tuple(p), s, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke, anchor=anchor)

    def finish(self):
        return self.img.reduce(SS)


_glow_cache = {}


def _glow_sprite(R, color, alpha):
    key = (R // 4, color, alpha)
    if key not in _glow_cache:
        R4 = (R // 4) * 4 + 4
        y, x = np.mgrid[-R4:R4, -R4:R4]
        d = np.sqrt(x * x + y * y) / R4
        a = np.clip(1 - d, 0, 1) ** 1.8 * alpha * 255
        arr = np.zeros((2 * R4, 2 * R4, 4), np.uint8)
        arr[..., 0], arr[..., 1], arr[..., 2] = color
        arr[..., 3] = a.astype(np.uint8)
        if len(_glow_cache) > 40:
            _glow_cache.clear()
        _glow_cache[key] = Image.fromarray(arr, "RGBA")
    g = _glow_cache[key]
    if g.size[0] != 2 * R:
        g = g.resize((2 * R, 2 * R), Image.BILINEAR)
    return g


def draw_rotated_text(img, p, s, f, fill, stroke, sw, rot):
    bbox = f.getbbox(s, stroke_width=sw)
    tw, th = bbox[2] - bbox[0] + 20, bbox[3] - bbox[1] + 20
    t = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((tw / 2, th / 2), s, font=f, fill=fill, stroke_width=sw,
                           stroke_fill=stroke, anchor="mm")
    t = t.rotate(math.degrees(rot), expand=True, resample=Image.BICUBIC)
    img.paste(t, (int(p[0] - t.size[0] / 2), int(p[1] - t.size[1] / 2)), t)


_grad_cache = {}


def vgradient(top, bottom, key=None):
    key = key or (top, bottom)
    if key not in _grad_cache:
        t = np.linspace(0, 1, H * SS)[:, None, None]
        a = np.array(top, float)[None, None, :]
        b = np.array(bottom, float)[None, None, :]
        col = (a * (1 - t) + b * t).astype(np.uint8)
        _grad_cache[key] = Image.fromarray(np.repeat(col, W * SS, axis=1), "RGB")
    return _grad_cache[key]


def radial_bg(c_in, c_out, key):
    if key not in _grad_cache:
        y, x = np.mgrid[0:H * SS:4, 0:W * SS:4]
        d = np.sqrt(((x - W * SS / 2) / (W * SS)) ** 2 + ((y - H * SS * 0.45) / (H * SS * 0.6)) ** 2)
        d = np.clip(d / 0.75, 0, 1)[..., None]
        col = (np.array(c_in) * (1 - d) + np.array(c_out) * d).astype(np.uint8)
        im = Image.fromarray(col, "RGB").resize((W * SS, H * SS), Image.BILINEAR)
        _grad_cache[key] = im
    return _grad_cache[key]
