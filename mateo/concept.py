"""Concept still: Mateo in a semi-realistic 2D animation style (1080x1920)."""
import cairo, math
from PIL import Image, ImageFilter
import numpy as np

W, H = 1080, 1920
pi = math.pi


def rgb(h, a=1.0):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


SKIN, SKIN_SH, SKIN_DK, SKIN_HI = rgb('7A4A2E'), rgb('5E3620'), rgb('44261A'), rgb('A06A45')
LINE = rgb('2A170E')


def path(c, start, segs, close=True):
    c.move_to(*start)
    for s in segs:
        if len(s) == 2:
            c.line_to(*s)
        else:
            c.curve_to(*s)
    if close:
        c.close_path()


def fill(c, col, preserve=False):
    c.set_source_rgba(*col)
    c.fill_preserve() if preserve else c.fill()


def stroke(c, col=LINE, w=4.0, preserve=False):
    c.set_source_rgba(*col); c.set_line_width(w)
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke_preserve() if preserve else c.stroke()


def lin(x0, y0, x1, y1, stops):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for o, col in stops:
        g.add_color_stop_rgba(o, *col)
    return g


def rad(x, y, r0, r1, stops):
    g = cairo.RadialGradient(x, y, r0, x, y, r1)
    for o, col in stops:
        g.add_color_stop_rgba(o, *col)
    return g


# ------------------------------------------------------------------ background
def background():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    vx, vy = 560, 760
    # ceiling
    path(c, (0, 0), [(W, 0), (680, 640), (440, 640)]); c.set_source(lin(0, 0, 0, 640, [(0, rgb('D9D4C6')), (1, rgb('EFEBDF'))])); c.fill()
    # far wall
    c.rectangle(440, 640, 240, 260); c.set_source(lin(0, 640, 0, 900, [(0, rgb('E9DCC0')), (1, rgb('D8C7A6'))])); c.fill()
    # left wall (cinder block)
    path(c, (0, 0), [(440, 640), (440, 900), (0, 1560)]); c.set_source(lin(0, 0, 440, 0, [(0, rgb('E8DDC4')), (1, rgb('F1E8D2'))])); c.fill()
    c.set_source_rgba(0.55, 0.48, 0.38, 0.35); c.set_line_width(2)
    for i in range(1, 22):
        t = i / 22
        y0, y1 = 0 + 1560 * t, 640 + 260 * t
        c.move_to(0, y0); c.line_to(440, y1); c.stroke()
    for j in range(1, 12):
        x = 440 * (1 - (0.82 ** j))
        tt = x / 440
        c.move_to(x, 0 + 640 * tt); c.line_to(x, 1560 - 660 * tt); c.stroke()
    # left doorway frame
    path(c, (120, 300), [(230, 450), (230, 1290), (120, 1380)]); fill(c, rgb('8A3A22'))
    path(c, (150, 330), [(215, 430), (215, 1300), (150, 1360)]); fill(c, rgb('C79A62'))
    # right wall
    path(c, (W, 0), [(680, 640), (680, 900), (W, 1560)]); c.set_source(lin(W, 0, 680, 0, [(0, rgb('D7CBB0')), (1, rgb('EAE0C8'))])); c.fill()
    # big wooden door on right
    path(c, (W, 120), [(820, 470), (820, 1150), (W, 1380)]); c.set_source(lin(W, 0, 820, 0, [(0, rgb('C9772F')), (1, rgb('E39A4F'))])); c.fill()
    path(c, (W, 120), [(820, 470), (820, 1150), (W, 1380)]); stroke(c, rgb('7A3E18'), 6)
    path(c, (1040, 300), [(980, 360), (980, 520), (1040, 470)]); fill(c, rgb('5D7A86'))  # window slit
    c.set_source_rgba(*rgb('B9B9B9')); c.set_line_width(12)
    c.move_to(1080, 770); c.line_to(860, 790); c.stroke()  # push bar
    # posters on far right wall
    for (x, y, w_, h_, col) in ((700, 690, 40, 70, rgb('C9473C')), (748, 700, 34, 56, rgb('3E64A8')), (705, 770, 36, 40, rgb('E1B23A'))):
        c.rectangle(x, y, w_, h_); fill(c, col)
    # far hallway: lockers + door
    for i in range(6):
        c.rectangle(450 + i * 38, 720, 34, 170); fill(c, rgb('6B8FB5') if i % 2 else rgb('7BA0C4'))
    c.rectangle(560, 700, 60, 200); fill(c, rgb('8E5A2E'))
    # ceiling lights
    for k in range(5):
        t = 1 - 0.78 ** (k + 1)
        y = 640 * t * 0.95; wdt = 360 * (1 - t) + 30
        c.rectangle(vx - wdt / 2, y, wdt, 16 * (1 - t) + 4); fill(c, rgb('FFFFF4'))
    # floor
    path(c, (0, 1560), [(440, 900), (680, 900), (W, 1560), (W, H), (0, H)])
    c.set_source(lin(0, 900, 0, H, [(0, rgb('CFC6B4')), (0.5, rgb('BDB3A0')), (1, rgb('A89E8B'))])); c.fill()
    # floor glare (reflections of lights)
    for k in range(4):
        y = 980 + k * 170
        c.set_source(rad(vx, y, 5, 160 + k * 60, [(0, rgb('FFFFFF', 0.45)), (1, rgb('FFFFFF', 0))]))
        c.save(); c.translate(vx, y); c.scale(1, 0.22); c.arc(0, 0, 160 + k * 60, 0, 2 * pi); c.restore(); c.fill()
    # floor tile lines
    c.set_source_rgba(0.4, 0.36, 0.3, 0.18); c.set_line_width(2)
    for i in range(-8, 9):
        c.move_to(vx + i * 30, 900); c.line_to(vx + i * 260, H); c.stroke()
    # warm atmosphere
    c.set_source(rad(560, 820, 50, 1100, [(0, rgb('FFF4D6', 0.25)), (1, rgb('FFF4D6', 0))])); c.paint()
    s.flush()
    return s


# ------------------------------------------------------------------ character
def character():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    cx = 540

    # ground shadow
    c.save(); c.translate(cx, 1838); c.scale(1, 0.16)
    c.arc(0, 0, 260, 0, 2 * pi); c.restore()
    c.set_source(rad(cx, 1838, 10, 260, [(0, rgb('000000', 0.35)), (1, rgb('000000', 0))])); c.fill()

    # ---- legs (jeans)
    JEAN, JEAN_SH, JEAN_HI = rgb('2E4F86'), rgb('1F3762'), rgb('4C70A8')
    for sd in (-1, 1):
        x0 = cx + sd * 8
        xo = cx + sd * 205
        if sd < 0:
            pts = ((x0, 1390), [(xo, 1390), (xo + 8, 1550, xo + 18, 1700, xo + 26, 1800), (x0 - 18, 1806), (x0 - 4, 1600, x0, 1500, x0, 1390)])
        else:
            pts = ((x0, 1390), [(xo, 1390), (xo - 8, 1550, xo - 18, 1700, xo - 26, 1800), (x0 + 18, 1806), (x0 + 4, 1600, x0, 1500, x0, 1390)])
        path(c, *pts)
        c.set_source(lin(xo, 0, x0, 0, [(0, JEAN_SH), (0.35, JEAN), (0.8, JEAN_HI), (1, JEAN_SH)])); c.fill_preserve()
        stroke(c, rgb('16233F'), 4)
        # creases
        c.set_source_rgba(0.08, 0.13, 0.25, 0.55); c.set_line_width(3)
        for k in range(4):
            yy = 1600 + k * 48
            c.move_to(cx + sd * 40, yy); c.curve_to(cx + sd * 90, yy + 14, cx + sd * 140, yy - 6, cx + sd * 185, yy + 10); c.stroke()
        c.set_source_rgba(0.75, 0.82, 0.95, 0.25); c.set_line_width(4)
        c.move_to(cx + sd * 120, 1430); c.curve_to(cx + sd * 125, 1520, cx + sd * 130, 1600, cx + sd * 128, 1680); c.stroke()
    # ---- sneakers
    for sd in (-1, 1):
        sx = cx + sd * 120
        path(c, (sx - 100, 1800), [(sx + 100, 1800), (sx + 125, 1812, sx + 128, 1846, sx + 100, 1852), (sx - 100, 1852), (sx - 128, 1846, sx - 125, 1812, sx - 100, 1800)])
        fill(c, rgb('EDEDED'), True); stroke(c, rgb('3A3A3A'), 4)
        c.rectangle(sx - 104, 1838, 208, 12); fill(c, rgb('C9C9C9'))
        c.rectangle(sx - 70, 1806, 50, 8); fill(c, rgb('C0392B'))

    # ---- arms behind (upper arms)
    def arm(sd):
        sh_x = cx + sd * 205
        # upper arm skin
        path(c, (sh_x - sd * 10, 830), [(sh_x + sd * 60, 900, sh_x + sd * 78, 1000, sh_x + sd * 60, 1060),
                                       (sh_x + sd * 20, 1100, sh_x - sd * 40, 1100, sh_x - sd * 60, 1060),
                                       (sh_x - sd * 50, 980, sh_x - sd * 40, 900, sh_x - sd * 10, 830)])
        c.set_source(lin(sh_x + sd * 80, 0, sh_x - sd * 60, 0, [(0, SKIN_DK), (0.45, SKIN), (1, SKIN_SH)])); c.fill_preserve()
        stroke(c, LINE, 4)
        # forearm toward tray
        path(c, (sh_x + sd * 50, 1030), [(sh_x + sd * 30, 1090, sh_x - sd * 40, 1110, sh_x - sd * 95, 1100),
                                        (sh_x - sd * 100, 1050), (sh_x - sd * 40, 1040, sh_x - sd * 10, 1010, sh_x - sd * 40, 990)])
        c.set_source(lin(0, 1000, 0, 1110, [(0, SKIN_HI), (0.5, SKIN), (1, SKIN_SH)])); c.fill_preserve()
        stroke(c, LINE, 4)

    # ---- torso / striped shirt
    def torso_path():
        path(c, (cx - 150, 772), [(cx - 215, 790, cx - 248, 830, cx - 255, 900),
                                 (cx - 290, 1040, cx - 300, 1220, cx - 250, 1330),
                                 (cx - 225, 1400, cx - 200, 1430, cx - 175, 1440),
                                 (cx, 1462, cx, 1462, cx + 175, 1440),
                                 (cx + 200, 1430, cx + 225, 1400, cx + 250, 1330),
                                 (cx + 300, 1220, cx + 290, 1040, cx + 255, 900),
                                 (cx + 248, 830, cx + 215, 790, cx + 150, 772),
                                 (cx + 80, 800, cx - 80, 800, cx - 150, 772)])
    torso_path(); c.save(); c.clip()
    c.rectangle(0, 700, W, 800); fill(c, rgb('E8582B'))
    # stripes that follow the belly curve
    for i in range(30):
        y = 760 + i * 24
        bulge = 26 * math.exp(-((y - 1180) / 260) ** 2)
        c.move_to(cx - 320, y - bulge * 0.2)
        c.curve_to(cx - 120, y + bulge, cx + 120, y + bulge, cx + 320, y - bulge * 0.2)
        c.set_source_rgba(*rgb('A82A1B')[:3], 1); c.set_line_width(9 if i % 2 == 0 else 4)
        c.stroke()
        if i % 3 == 0:
            c.move_to(cx - 320, y + 9); c.curve_to(cx - 120, y + 9 + bulge, cx + 120, y + 9 + bulge, cx + 320, y + 9)
            c.set_source_rgba(1, 0.86, 0.6, 0.55); c.set_line_width(2); c.stroke()
    # form shading: dark sides, highlight on belly
    c.set_source(lin(cx - 300, 0, cx + 300, 0, [(0, rgb('3A0E06', 0.55)), (0.22, rgb('3A0E06', 0.0)), (0.7, rgb('3A0E06', 0.0)),
                                                (1, rgb('3A0E06', 0.6))])); c.paint()
    c.set_source(rad(cx - 60, 1120, 20, 300, [(0, rgb('FFE2B8', 0.32)), (1, rgb('FFE2B8', 0))])); c.paint()
    c.set_source(lin(0, 1300, 0, 1460, [(0, rgb('3A0E06', 0)), (1, rgb('3A0E06', 0.45))])); c.paint()
    # shirt folds
    c.set_source_rgba(0.25, 0.05, 0.02, 0.35); c.set_line_width(5)
    for (a, b, d_, e) in ((cx - 230, 1000, cx - 170, 1080), (cx + 230, 1010, cx + 180, 1090), (cx - 200, 1360, cx - 120, 1400)):
        c.move_to(a, b); c.curve_to(a + 20, b + 30, d_ - 10, e - 10, d_, e); c.stroke()
    c.restore()
    torso_path(); stroke(c, rgb('4A1208'), 5)
    # arms (in front of the body, holding the tray)
    for sd in (-1, 1):
        path(c, (cx + sd * 230, 900), [(cx + sd * 300, 900, cx + sd * 322, 980, cx + sd * 312, 1060),
                                      (cx + sd * 304, 1100, cx + sd * 270, 1110, cx + sd * 240, 1090),
                                      (cx + sd * 225, 1040, cx + sd * 222, 960, cx + sd * 230, 900)])
        c.set_source(lin(cx + sd * 320, 0, cx + sd * 225, 0, [(0, SKIN_DK), (0.5, SKIN), (1, SKIN_SH)])); c.fill_preserve()
        stroke(c, LINE, 4)
        c.move_to(cx + sd * 255, 1055); c.curve_to(cx + sd * 268, 1062, cx + sd * 282, 1062, cx + sd * 296, 1052); stroke(c, SKIN_DK, 3)
    # sleeves
    for sd in (-1, 1):
        sx = cx + sd * 250
        path(c, (sx - sd * 70, 785), [(sx + sd * 20, 795, sx + sd * 70, 850, sx + sd * 78, 945),
                                     (sx + sd * 40, 968, sx - sd * 20, 970, sx - sd * 55, 950),
                                     (sx - sd * 60, 880, sx - sd * 60, 830, sx - sd * 50, 790)])
        c.save(); c.clip_preserve()
        c.set_source(lin(sx + sd * 82, 0, sx - sd * 60, 0, [(0, rgb('B33A1F')), (1, rgb('E8582B'))])); c.fill_preserve()
        for k in range(8):
            yy = 800 + k * 24
            c.move_to(sx - 80, yy + sd * (yy - 800) * 0.25); c.line_to(sx + 80, yy + sd * (yy - 800) * 0.25 + sd * 12)
            c.set_source_rgba(0.62, 0.15, 0.08, 1); c.set_line_width(8 if k % 2 == 0 else 4); c.stroke()
        c.restore()
        stroke(c, rgb('4A1208'), 5)
    # collar rib
    path(c, (cx - 150, 772), [(cx - 80, 815, cx + 80, 815, cx + 150, 772), (cx + 140, 790), (cx + 80, 836, cx - 80, 836, cx - 140, 790)])
    fill(c, rgb('C2401F'), True); stroke(c, rgb('4A1208'), 4)

    # ---- tray with lunch
    path(c, (cx - 255, 1035), [(cx + 255, 1035), (cx + 300, 1105), (cx - 300, 1105)])
    c.set_source(lin(0, 1035, 0, 1105, [(0, rgb('3D6FBF')), (1, rgb('2A538F'))])); c.fill_preserve(); stroke(c, rgb('14284A'), 4)
    path(c, (cx - 300, 1105), [(cx + 300, 1105), (cx + 300, 1125), (cx - 300, 1125)]); fill(c, rgb('1D3C6A'), True); stroke(c, rgb('14284A'), 4)
    path(c, (cx - 225, 1045), [(cx + 225, 1045), (cx + 262, 1097), (cx - 262, 1097)]); fill(c, rgb('3366B3'))
    # plate + sandwich
    c.save(); c.translate(cx + 40, 1072); c.scale(1, 0.22); c.arc(0, 0, 140, 0, 2 * pi); c.restore()
    fill(c, rgb('F4F4F0'), True); stroke(c, rgb('8D8D8D'), 3)
    for (y, h_, col) in ((1040, 14, rgb('D9A05B')), (1030, 10, rgb('6BAF4B')), (1022, 10, rgb('C0533A')), (1006, 18, rgb('E2AE68'))):
        path(c, (cx - 50, y + h_), [(cx + 130, y + h_), (cx + 120, y), (cx - 40, y)]); fill(c, col, True); stroke(c, rgb('5A3A1A'), 3)
    # milk carton
    mx = cx - 190
    path(c, (mx, 1070), [(mx + 70, 1070), (mx + 70, 990), (mx, 990)]); fill(c, rgb('F7F7F7'), True); stroke(c, rgb('555555'), 3)
    path(c, (mx + 70, 1070), [(mx + 95, 1056), (mx + 95, 980), (mx + 70, 990)]); fill(c, rgb('D9D9D9'), True); stroke(c, rgb('555555'), 3)
    path(c, (mx, 990), [(mx + 35, 955), (mx + 70, 990)]); fill(c, rgb('E8E8E8'), True); stroke(c, rgb('555555'), 3)
    path(c, (mx + 35, 955), [(mx + 60, 945), (mx + 95, 980), (mx + 70, 990)]); fill(c, rgb('CFCFCF'), True); stroke(c, rgb('555555'), 3)
    c.rectangle(mx + 4, 1015, 62, 26); fill(c, rgb('D23A2E'))
    c.select_font_face('Inter Display Black'); c.set_font_size(18); c.set_source_rgba(1, 1, 1, 1)
    c.move_to(mx + 10, 1034); c.show_text('MILK')

    # ---- hands gripping the tray edges
    for sd in (-1, 1):
        hx = cx + sd * 262
        path(c, (hx - 30, 1060), [(hx - 34, 1100, hx - 20, 1130, hx + 6, 1132), (hx + 30, 1130, hx + 38, 1100, hx + 32, 1062),
                                 (hx + 16, 1046, hx - 14, 1046, hx - 30, 1060)])
        c.set_source(lin(0, 1046, 0, 1132, [(0, SKIN_HI), (1, SKIN_SH)])); c.fill_preserve(); stroke(c, LINE, 4)
        # thumb over tray
        path(c, (hx - sd * 10, 1052), [(hx - sd * 40, 1046, hx - sd * 60, 1052, hx - sd * 62, 1064),
                                      (hx - sd * 44, 1074, hx - sd * 20, 1072, hx - sd * 4, 1068)])
        fill(c, SKIN, True); stroke(c, LINE, 3.5)

    # ---- head
    hx, hy = cx, 575
    # ears
    for sd in (-1, 1):
        ex = hx + sd * 160
        path(c, (ex, 545), [(ex + sd * 38, 535, ex + sd * 44, 625, ex + sd * 6, 640)])
        fill(c, SKIN_SH, True); stroke(c, LINE, 4)
        c.move_to(ex + sd * 8, 565); c.curve_to(ex + sd * 26, 570, ex + sd * 26, 610, ex + sd * 6, 618); stroke(c, SKIN_DK, 3)

    def head_path():
        path(c, (hx, 392), [(hx + 110, 392, hx + 165, 460, hx + 168, 560),
                            (hx + 172, 640, hx + 150, 700, hx + 110, 735),
                            (hx + 70, 770, hx - 70, 770, hx - 110, 735),
                            (hx - 150, 700, hx - 172, 640, hx - 168, 560),
                            (hx - 165, 460, hx - 110, 392, hx, 392)])
    c.rectangle(hx - 92, 700, 184, 92); fill(c, SKIN_SH)
    # double chin / neck mass
    path(c, (hx - 120, 720), [(hx - 100, 790, hx + 100, 790, hx + 120, 720), (hx + 90, 770), (hx - 90, 770)])
    fill(c, SKIN_SH, True); stroke(c, LINE, 4)
    head_path()
    c.set_source(rad(hx - 30, 560, 30, 230, [(0, SKIN_HI), (0.55, SKIN), (1, SKIN_SH)])); c.fill_preserve()
    stroke(c, LINE, 5)
    head_path(); c.save(); c.clip()
    # jaw shadow + chin fold
    c.set_source(lin(0, 650, 0, 770, [(0, rgb('2A140A', 0)), (1, rgb('2A140A', 0.35))])); c.paint()
    c.set_source(lin(hx - 170, 0, hx + 170, 0, [(0, rgb('2A140A', 0.0)), (0.75, rgb('2A140A', 0)), (1, rgb('2A140A', 0.35))])); c.paint()
    # cheek highlights
    for sd in (-1, 1):
        c.set_source(rad(hx + sd * 95, 640, 4, 60, [(0, rgb('C98A5E', 0.55)), (1, rgb('C98A5E', 0))]))
        c.arc(hx + sd * 95, 640, 60, 0, 2 * pi); c.fill()
    # hair (short buzz cut)
    path(c, (hx - 165, 520), [(hx - 168, 440, hx - 110, 380, hx, 380), (hx + 110, 380, hx + 168, 440, hx + 165, 520),
                              (hx + 140, 470, hx + 100, 452, hx + 60, 455), (hx + 20, 440, hx - 20, 440, hx - 60, 455),
                              (hx - 100, 452, hx - 140, 470, hx - 165, 520)])
    fill(c, rgb('1A110C'))
    import random
    r = random.Random(3)
    for _ in range(900):
        x = r.uniform(hx - 165, hx + 165); y = r.uniform(380, 520)
        c.rectangle(x, y, 2, 2); c.set_source_rgba(0.35, 0.25, 0.2, 0.35); c.fill()
    c.set_source(rad(hx - 40, 410, 5, 90, [(0, rgb('6A5246', 0.35)), (1, rgb('6A5246', 0))])); c.paint()
    c.restore()
    head_path(); stroke(c, LINE, 5)
    c.move_to(hx - 70, 760); c.curve_to(hx - 30, 778, hx + 30, 778, hx + 70, 760); stroke(c, SKIN_DK, 3)  # double chin crease

    # brows
    for sd in (-1, 1):
        bx = hx + sd * 62
        path(c, (bx - 38 * sd, 528), [(bx - 10 * sd, 512, bx + 20 * sd, 512, bx + 40 * sd, 524), (bx + 38 * sd, 532),
                                      (bx + 15 * sd, 522, bx - 10 * sd, 524, bx - 36 * sd, 536)])
        fill(c, rgb('1A110C'))
    # eyes (looking up, dreamy)
    for sd in (-1, 1):
        ex, ey = hx + sd * 62, 580
        path(c, (ex - 30, ey), [(ex - 15, ey - 18, ex + 15, ey - 18, ex + 30, ey), (ex + 15, ey + 12, ex - 15, ey + 12, ex - 30, ey)])
        fill(c, rgb('F2E9DD'), True)
        c.save(); c.clip()
        c.arc(ex + 4 * -sd * 0 - 3, ey - 5, 13, 0, 2 * pi); fill(c, rgb('3B2114'))
        c.arc(ex - 3, ey - 5, 6.5, 0, 2 * pi); fill(c, rgb('0B0604'))
        c.arc(ex + 3, ey - 10, 3.5, 0, 2 * pi); fill(c, rgb('FFFFFF'))
        c.restore()
        c.move_to(ex - 32, ey + 1); c.curve_to(ex - 15, ey - 20, ex + 15, ey - 20, ex + 32, ey - 1); stroke(c, LINE, 5)
        c.move_to(ex - 20, ey + 10); c.curve_to(ex - 8, ey + 14, ex + 8, ey + 14, ex + 20, ey + 10); stroke(c, rgb('44261A', 0.45), 2)
        
    # nose
    path(c, (hx - 34, 655), [(hx - 46, 640, hx - 30, 620, hx - 16, 628), (hx - 8, 600, hx + 8, 600, hx + 16, 628),
                             (hx + 30, 620, hx + 46, 640, hx + 34, 655), (hx + 16, 668, hx - 16, 668, hx - 34, 655)])
    c.set_source(rad(hx - 4, 630, 3, 45, [(0, SKIN_HI), (1, SKIN)])); c.fill_preserve(); stroke(c, SKIN_DK, 3)
    for sd in (-1, 1):
        c.save(); c.translate(hx + sd * 17, 652); c.scale(1, 0.55); c.arc(0, 0, 8, 0, 2 * pi); c.restore(); fill(c, rgb('2A140A'))
    c.move_to(hx - 4, 585); c.curve_to(hx - 6, 600, hx - 8, 612, hx - 12, 622); stroke(c, rgb('5E3620', 0.6), 3)
    # mouth (small content smile, full lips)
    path(c, (hx - 40, 698), [(hx - 20, 688, hx - 8, 692, hx, 694), (hx + 8, 692, hx + 20, 688, hx + 40, 698),
                             (hx + 20, 702, hx - 20, 702, hx - 40, 698)])
    fill(c, rgb('4E261A'), True); stroke(c, LINE, 2.5)
    path(c, (hx - 38, 699), [(hx - 20, 703, hx + 20, 703, hx + 38, 699), (hx + 24, 722, hx - 24, 722, hx - 38, 699)])
    c.set_source(lin(0, 700, 0, 722, [(0, rgb('6A3324')), (1, rgb('8A4734'))])); c.fill_preserve(); stroke(c, rgb('3A1A10'), 2)
    c.save(); c.translate(hx + 6, 710); c.scale(1, 0.35); c.arc(0, 0, 12, 0, 2 * pi); c.restore(); fill(c, rgb('C08A72', 0.6))
    for sd in (-1, 1):
        c.move_to(hx + sd * 40, 698); c.curve_to(hx + sd * 48, 694, hx + sd * 50, 690, hx + sd * 50, 686); stroke(c, SKIN_DK, 2.5)
    # rim light (hallway lights from behind-left)
    head_path(); c.save(); c.clip()
    c.set_source_rgba(1, 0.92, 0.75, 0.0)
    c.restore()
    s.flush()
    return s


def to_pil(s):
    a = np.frombuffer(bytes(s.get_data()), np.uint8).reshape(H, W, 4)
    return Image.fromarray(a[:, :, [2, 1, 0, 3]].copy(), 'RGBA')


bg = to_pil(background()).filter(ImageFilter.GaussianBlur(5))
ch = to_pil(character())
# soft floor reflection of the character
flp = ch.transpose(Image.FLIP_TOP_BOTTOM)
refl = Image.new('RGBA', (W, H), (0, 0, 0, 0)); refl.paste(flp, (0, 2 * 1852 - (H - 1)))
ra = np.array(refl).astype(float)
yy = np.arange(H)[:, None]
fade = np.clip(1 - (yy - 1852) / 260, 0, 1) * (yy > 1852)
ra[:, :, 3] *= fade * 0.18
refl = Image.fromarray(ra.astype(np.uint8), 'RGBA').filter(ImageFilter.GaussianBlur(4))
out = bg.copy(); out.alpha_composite(refl); out.alpha_composite(ch)
# gentle vignette
v = Image.new('L', (W, H), 0)
vy, vx = np.mgrid[0:H, 0:W]
d = np.sqrt(((vx - W / 2) / (W * 0.75)) ** 2 + ((vy - H * 0.55) / (H * 0.7)) ** 2)
vig = Image.fromarray((np.clip(d - 0.55, 0, 1) * 170).astype(np.uint8), 'L')
black = Image.new('RGBA', (W, H), (20, 12, 8, 255)); black.putalpha(vig)
out.alpha_composite(black)
out.convert('RGB').save('mateo_concept_2d.png')
print('saved')
