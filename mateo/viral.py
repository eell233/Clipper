"""Mateo character still in a bold 'sticker cartoon' style (1080x1920)."""
import cairo, math, random
import numpy as np
from PIL import Image, ImageFilter

W, H = 1080, 1920
pi = math.pi
OL = (0.08, 0.04, 0.07)
LW = 10


def rgb(h, a=1.0):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def path(c, start, segs, close=True):
    c.new_path(); c.move_to(*start)
    for s in segs:
        c.line_to(*s) if len(s) == 2 else c.curve_to(*s)
    if close:
        c.close_path()


def ell(c, x, y, rx, ry, rot=0.0):
    c.new_path(); c.save(); c.translate(x, y); c.rotate(rot); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * pi); c.restore()


def blob(c, x, y, rx, ry, n=4.0):
    """superellipse (squircle)"""
    c.new_path()
    for i in range(121):
        t = i / 120 * 2 * pi
        ct, st = math.cos(t), math.sin(t)
        px = x + rx * math.copysign(abs(ct) ** (2 / n), ct)
        py = y + ry * math.copysign(abs(st) ** (2 / n), st)
        c.line_to(px, py) if i else c.move_to(px, py)
    c.close_path()


def paint(c, col, shadow=None, hi=None, lw=LW):
    """Fill current path flat, add hard cel shadow/highlight shapes (callables) clipped, then outline."""
    p = c.copy_path()
    c.set_source_rgba(*col); c.fill_preserve()
    c.save(); c.clip()
    if shadow:
        shadow[1](); c.set_source_rgba(*shadow[0]); c.fill()
    if hi:
        hi[1](); c.set_source_rgba(*hi[0]); c.fill()
    c.restore()
    c.new_path(); c.append_path(p)
    if lw:
        c.set_source_rgba(*OL); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    else:
        c.new_path()


def line(c, pts, w=LW, col=OL):
    path(c, pts[0], pts[1:], close=False)
    c.set_source_rgba(*col); c.set_line_width(w); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def sparkle(c, x, y, r, col=(1, 1, 1, 1), lw=0):
    path(c, (x, y - r), [(x + r * 0.18, y - r * 0.18), (x + r, y), (x + r * 0.18, y + r * 0.18), (x, y + r),
                          (x - r * 0.18, y + r * 0.18), (x - r, y), (x - r * 0.18, y - r * 0.18)])
    c.set_source_rgba(*col); c.fill_preserve()
    if lw:
        c.set_source_rgba(*OL); c.set_line_width(lw); c.stroke()
    c.new_path()


# ------------------------------------------------------------------ background
def background():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    g = cairo.RadialGradient(540, 820, 50, 540, 820, 1300)
    g.add_color_stop_rgba(0, *rgb('B04CFF')); g.add_color_stop_rgba(0.45, *rgb('6A22D6')); g.add_color_stop_rgba(1, *rgb('1C0A4A'))
    c.set_source(g); c.paint()
    # sunburst rays
    for i in range(28):
        a0 = i / 28 * 2 * pi; a1 = a0 + pi / 28
        c.move_to(540, 820)
        c.line_to(540 + 2600 * math.cos(a0), 820 + 2600 * math.sin(a0))
        c.line_to(540 + 2600 * math.cos(a1), 820 + 2600 * math.sin(a1)); c.close_path()
        c.set_source_rgba(1, 1, 1, 0.06); c.fill()
    # halftone dots in corners
    for y in range(0, H, 26):
        for x in range(0, W, 26):
            d = min(math.hypot(x, y), math.hypot(W - x, H - y)) / 900
            r = max(0, 7 * (1 - d))
            if r > 0.6:
                c.arc(x + (13 if (y // 26) % 2 else 0), y, r, 0, 2 * pi); c.set_source_rgba(0.1, 0.02, 0.25, 0.5); c.fill()
    # ringed planet
    ell(c, 880, 330, 95, 95); paint(c, rgb('FF9E3D'), shadow=(rgb('E0702A'), lambda: ell(c, 910, 350, 95, 95)), lw=8)
    ell(c, 880, 335, 170, 40, -0.25); c.set_source_rgba(*OL); c.set_line_width(22); c.stroke()
    ell(c, 880, 335, 170, 40, -0.25); c.set_source_rgba(*rgb('FFD84D')); c.set_line_width(10); c.stroke()
    ell(c, 880, 330, 95, 95); c.save(); c.clip_preserve(); c.restore(); c.new_path()
    # small moon
    ell(c, 170, 520, 55, 55); paint(c, rgb('C9D6FF'), shadow=(rgb('9DAAE0'), lambda: ell(c, 190, 535, 55, 55)), lw=7)
    # sparkles
    r_ = random.Random(5)
    for _ in range(26):
        x, y = r_.uniform(30, 1050), r_.uniform(80, 1850)
        if 260 < x < 820 and 380 < y < 1700:
            continue
        sparkle(c, x, y, r_.uniform(8, 26), (1, 1, 0.85, r_.uniform(0.6, 1)))
    s.flush(); return s


# ------------------------------------------------------------------ character
SK, SK_SH, SK_HI = rgb('8C5233'), rgb('6A3920'), rgb('B57651')
SHIRT, STRIPE, SHIRT_SH = rgb('FF6B2C'), rgb('D8341A'), rgb('C8401C')
JEAN, JEAN_SH = rgb('3B6AD6'), rgb('284CA6')


def rocket(c, x, y, s, rot):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    # flame
    path(c, (-30, 70), [(-40, 140, 0, 200, 0, 220), (0, 200, 40, 140, 30, 70)]); paint(c, rgb('FFB300'), lw=8)
    path(c, (-15, 70), [(-18, 120, 0, 160, 0, 170), (0, 160, 18, 120, 15, 70)]); paint(c, rgb('FFF1A6'), lw=0)
    # fins
    path(c, (-45, 10), [(-95, 60), (-90, 95), (-40, 70)]); paint(c, rgb('FF3B5C'), lw=8)
    path(c, (45, 10), [(95, 60), (90, 95), (40, 70)]); paint(c, rgb('FF3B5C'), lw=8)
    # body
    path(c, (0, -170), [(70, -110, 62, 30, 45, 78), (-45, 78), (-62, 30, -70, -110, 0, -170)])
    paint(c, rgb('F5F7FF'), shadow=(rgb('C9CEE6'), lambda: c.rectangle(15, -200, 100, 300)), lw=9)
    path(c, (0, -170), [(30, -145, 46, -120, 52, -100), (-52, -100), (-46, -120, -30, -145, 0, -170)]); paint(c, rgb('FF3B5C'), lw=8)
    ell(c, 0, -30, 26, 26); paint(c, rgb('59D3FF'), hi=((1, 1, 1, 0.9), lambda: ell(c, -8, -38, 8, 8)), lw=8)
    c.restore()


def character():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    cx = 540
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    # legs
    for sd in (-1, 1):
        lx = cx + sd * 105
        blob(c, lx, 1470, 82, 115, 3.0)
        paint(c, JEAN, shadow=(JEAN_SH, lambda: blob(c, lx + 30, 1480, 82, 115, 3.0)))
        line(c, [(lx - 50, 1500), (lx - 10, 1508)], 5, rgb('1E3577'))
        # sneakers
        blob(c, lx + sd * 15, 1585, 112, 52, 3.2)
        paint(c, rgb('FFFFFF'), shadow=(rgb('D5D8E6'), lambda: c.rectangle(lx - 200, 1600, 400, 80)))
        line(c, [(lx + sd * 15 - 60, 1580), (lx + sd * 15 + 40, 1566)], 9, rgb('FF3B5C'))

    # right arm (fist pump down by side)
    path(c, (cx + 225, 1040), [(cx + 320, 1060, cx + 350, 1160, cx + 330, 1230),
                              (cx + 300, 1265, cx + 255, 1250, cx + 250, 1210),
                              (cx + 260, 1150, cx + 240, 1110, cx + 200, 1095)])
    paint(c, SK, shadow=(SK_SH, lambda: c.rectangle(cx + 300, 1000, 100, 300)))
    ell(c, cx + 300, 1245, 52, 48); paint(c, SK, shadow=(SK_SH, lambda: ell(c, cx + 325, 1262, 52, 48)))
    line(c, [(cx + 270, 1238), (cx + 300, 1232)], 6)

    # body
    def body():
        blob(c, cx, 1180, 285, 255, 2.4)
    body()
    p = c.copy_path()
    c.set_source_rgba(*SHIRT); c.fill_preserve(); c.save(); c.clip()
    for i in range(-6, 8):
        y = 1180 + i * 62
        path(c, (cx - 320, y), [(cx - 120, y + 30, cx + 120, y + 30, cx + 320, y), (cx + 320, y + 26),
                                (cx + 120, y + 56, cx - 120, y + 56, cx - 320, y + 26)])
        c.set_source_rgba(*STRIPE); c.fill()
    blob(c, cx + 110, 1180, 285, 270, 2.4); c.set_source_rgba(0.35, 0.05, 0.0, 0.28); c.fill()
    ell(c, cx - 130, 1060, 70, 34, -0.5); c.set_source_rgba(1, 1, 1, 0.35); c.fill()
    c.restore(); c.new_path(); c.append_path(p); c.set_source_rgba(*OL); c.set_line_width(LW); c.stroke()
    # collar
    path(c, (cx - 120, 948), [(cx - 60, 1000, cx + 60, 1000, cx + 120, 948), (cx + 100, 935), (cx + 50, 975, cx - 50, 975, cx - 100, 935)])
    paint(c, rgb('C8301A'), lw=8)
    # belly button-ish fold
    line(c, [(cx - 30, 1300), (cx, 1312), (cx + 30, 1300)], 6, rgb('7A1A0A'))

    # left arm raised with rocket
    path(c, (cx - 215, 1040), [(cx - 300, 1000, cx - 350, 900, cx - 360, 800),
                              (cx - 365, 760, cx - 300, 750, cx - 290, 790),
                              (cx - 280, 870, cx - 240, 940, cx - 175, 975)])
    paint(c, SK, shadow=(SK_SH, lambda: c.rectangle(cx - 300, 700, 120, 400)))
    # sleeves
    for sd in (-1, 1):
        if sd < 0:
            path(c, (cx - 165, 965), [(cx - 230, 960, cx - 290, 990, cx - 300, 1030), (cx - 230, 1100, cx - 180, 1090, cx - 140, 1060)])
        else:
            path(c, (cx + 165, 965), [(cx + 240, 975, cx + 305, 1020, cx + 320, 1075), (cx + 260, 1130, cx + 200, 1120, cx + 150, 1080)])
        paint(c, SHIRT, shadow=(SHIRT_SH, lambda: ell(c, cx + sd * 250, 1110, 90, 40)))
    rocket(c, cx - 330, 640, 1.0, -0.25)
    ell(c, cx - 325, 770, 58, 54); paint(c, SK, shadow=(SK_SH, lambda: ell(c, cx - 300, 790, 58, 54)))
    line(c, [(cx - 365, 760), (cx - 290, 752)], 6)

    # head
    hx, hy = cx, 640
    for sd in (-1, 1):
        ell(c, hx + sd * 262, hy + 30, 46, 58); paint(c, SK, shadow=(SK_SH, lambda: ell(c, hx + sd * 262 + 18, hy + 44, 46, 58)))
        line(c, [(hx + sd * 250, hy + 10), (hx + sd * 272, hy + 30), (hx + sd * 255, hy + 54)], 6, rgb('4A2414'))
    # chin roll behind
    ell(c, hx, hy + 238, 150, 48); paint(c, SK, shadow=(SK_SH, lambda: ell(c, hx + 40, hy + 258, 150, 48)), lw=8)

    def head():
        path(c, (hx, hy - 255), [(hx + 190, hy - 255, hx + 270, hy - 150, hx + 272, hy - 10),
                                 (hx + 275, hy + 130, hx + 200, hy + 255, hx, hy + 262),
                                 (hx - 200, hy + 255, hx - 275, hy + 130, hx - 272, hy - 10),
                                 (hx - 270, hy - 150, hx - 190, hy - 255, hx, hy - 255)])
    head(); hp = c.copy_path()
    c.set_source_rgba(*SK); c.fill_preserve(); c.save(); c.clip()
    # hard cel shadow on right + under jaw
    path(c, (hx + 140, hy - 300), [(hx + 230, hy - 100, hx + 230, hy + 150, hx + 60, hy + 300), (hx + 400, hy + 300), (hx + 400, hy - 300)])
    c.set_source_rgba(*SK_SH); c.fill()
    # hair: buzz cut cap
    path(c, (hx - 285, hy - 40), [(hx - 280, hy - 220, hx - 160, hy - 275, hx, hy - 275), (hx + 160, hy - 275, hx + 280, hy - 220, hx + 285, hy - 40),
                                  (hx + 240, hy - 110, hx + 180, hy - 140, hx + 120, hy - 140),
                                  (hx + 40, hy - 150, hx - 40, hy - 150, hx - 120, hy - 140),
                                  (hx - 180, hy - 140, hx - 240, hy - 110, hx - 285, hy - 40)])
    c.set_source_rgba(*rgb('1A100E')); c.fill()
    path(c, (hx - 170, hy - 205), [(hx - 90, hy - 248, hx + 40, hy - 250, hx + 120, hy - 222), (hx + 40, hy - 228, hx - 90, hy - 226, hx - 170, hy - 205)])
    c.set_source_rgba(1, 1, 1, 0.22); c.fill()
    # forehead shine
    ell(c, hx - 110, hy - 95, 50, 18, -0.3); c.set_source_rgba(*SK_HI); c.fill()
    c.restore(); c.new_path(); c.append_path(hp); c.set_source_rgba(*OL); c.set_line_width(LW); c.stroke()
    line(c, [(hx - 285, hy - 40), (hx - 240, hy - 110), (hx - 120, hy - 140), (hx + 120, hy - 140), (hx + 240, hy - 110), (hx + 285, hy - 40)], 6, rgb('0D0807'))

    # brows (hopeful, raised)
    for sd in (-1, 1):
        path(c, (hx + sd * 45, hy - 112), [(hx + sd * 90, hy - 140, hx + sd * 150, hy - 138, hx + sd * 182, hy - 100), (hx + sd * 168, hy - 90),
                                          (hx + sd * 140, hy - 116, hx + sd * 95, hy - 118, hx + sd * 52, hy - 94)])
        c.set_source_rgba(*rgb('1A100E')); c.fill()
    # big sparkly eyes
    for sd in (-1, 1):
        ex, ey = hx + sd * 108, hy + 5
        ell(c, ex, ey, 62, 76); paint(c, rgb('FFFFFF'), lw=9)
        ell(c, ex + sd * 4, ey - 6, 50, 62); paint(c, rgb('3A1B10'), lw=0)
        ell(c, ex + sd * 4, ey + 10, 38, 40); c.set_source_rgba(*rgb('7A3A1E')); c.fill()
        ell(c, ex + sd * 4, ey - 4, 24, 30); c.set_source_rgba(*rgb('0E0604')); c.fill()
        ell(c, ex - 16, ey - 30, 18, 22); c.set_source_rgba(1, 1, 1, 1); c.fill()
        ell(c, ex + 20, ey + 22, 9, 9); c.set_source_rgba(1, 1, 1, 1); c.fill()
        sparkle(c, ex + 18, ey - 26, 12)
    # blush
    for sd in (-1, 1):
        ell(c, hx + sd * 175, hy + 105, 52, 26); c.set_source_rgba(*rgb('E0503F', 0.55)); c.fill()
        for k in range(3):
            line(c, [(hx + sd * 150 + k * 18 - 10, hy + 92), (hx + sd * 150 + k * 18 - 18, hy + 116)], 4, rgb('FFFFFF', 0.7))
    # nose
    line(c, [(hx - 22, hy + 98), (hx - 10, hy + 110), (hx + 10, hy + 110), (hx + 22, hy + 98)], 7, rgb('3A1A0E'))
    # big happy open mouth
    path(c, (hx - 95, hy + 145), [(hx - 40, hy + 160, hx + 40, hy + 160, hx + 95, hy + 145), (hx + 80, hy + 250, hx - 80, hy + 250, hx - 95, hy + 145)])
    mp = c.copy_path(); c.set_source_rgba(*rgb('4A0E14')); c.fill_preserve(); c.save(); c.clip()
    c.rectangle(hx - 100, hy + 140, 200, 30); c.set_source_rgba(1, 1, 1, 1); c.fill()
    ell(c, hx + 10, hy + 240, 60, 42); c.set_source_rgba(*rgb('FF6F7D')); c.fill()
    c.restore(); c.new_path(); c.append_path(mp); c.set_source_rgba(*OL); c.set_line_width(9); c.stroke()
    s.flush(); return s


def to_pil(s):
    a = np.frombuffer(bytes(s.get_data()), np.uint8).reshape(H, W, 4)
    return Image.fromarray(a[:, :, [2, 1, 0, 3]].copy(), 'RGBA')


def title(img):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    c.select_font_face('Inter Display Black'); c.set_font_size(200)
    txt = 'MATEO'
    ext = c.text_extents(txt)
    c.translate(540, 250); c.rotate(-0.05)
    c.move_to(-ext.x_advance / 2, 70); c.text_path(txt); p = c.copy_path()
    c.translate(10, 12); c.new_path(); c.append_path(p); c.set_source_rgba(*OL); c.fill()
    c.translate(-10, -12); c.new_path(); c.append_path(p)
    c.set_source_rgba(*OL); c.set_line_width(26); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
    g = cairo.LinearGradient(0, -80, 0, 80); g.add_color_stop_rgba(0, *rgb('FFF27A')); g.add_color_stop_rgba(1, *rgb('FFB000'))
    c.set_source(g); c.fill()
    s.flush(); img.alpha_composite(to_pil(s))


bg = to_pil(background())
ch = to_pil(character())
# sticker border + drop shadow
alpha = ch.split()[3]
border = alpha.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(1.2))
white = Image.new('RGBA', (W, H), (255, 255, 255, 255)); white.putalpha(border)
shadow = Image.new('RGBA', (W, H), (20, 0, 40, 255)); shadow.putalpha(border.point(lambda v: int(v * 0.55)))
shadow = shadow.transform((W, H), Image.AFFINE, (1, 0, -18, 0, 1, -26)).filter(ImageFilter.GaussianBlur(10))
out = bg.copy()
out.alpha_composite(shadow); out.alpha_composite(white); out.alpha_composite(ch)
title(out)
# film grain
noise = (np.random.default_rng(1).normal(0, 9, (H, W, 1))).astype(np.int16)
arr = np.clip(np.asarray(out.convert('RGB')).astype(np.int16) + noise, 0, 255).astype(np.uint8)
Image.fromarray(arr).save('mateo_viral_style.png')
print('saved')
