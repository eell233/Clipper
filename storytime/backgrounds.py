"""Flat backgrounds for each location (drawn in world space so camera moves affect them)."""
import math
import numpy as np
from engine import (W, H, INK, rrect_pts, ellipse_pts, smooth, vgradient, radial_bg, star_pts, heart_pts,
                    clamp)

SKY_TOP, SKY_BOT = (120, 196, 255), (206, 236, 255)
GROUND_Y = 1500


def sky(c):
    c.img.paste(vgradient(SKY_TOP, SKY_BOT))


def street(c, scroll=0.0, ground=GROUND_Y, buildings=True, clouds=True):
    sky(c)
    if clouds:
        for i, (x, y, s) in enumerate(((180, 420, 1.0), (760, 300, 1.3), (1200, 520, 0.9))):
            xx = (x - scroll * 0.1) % 1500 - 200
            for dx, dy, r in ((-60, 10, 50), (0, -10, 70), (70, 10, 52)):
                c.ellipse(xx + dx * s, y + dy * s, r * s, r * 0.8 * s, (255, 255, 255), 0, boil=0.8)
    if buildings:
        cols = [(250, 214, 170), (196, 222, 214), (238, 186, 170), (210, 200, 240), (246, 230, 160)]
        bw = 300
        off = -(scroll * 0.5) % bw
        for i in range(-1, 6):
            idx = int(math.floor((scroll * 0.5) / bw)) + i
            x0 = i * bw - off - 40
            hgt = 700 + (idx * 137 % 5) * 70
            col = cols[idx % len(cols)]
            c.poly(rrect_pts(x0, ground - hgt, x0 + bw - 20, ground + 10, 6), col, 6, boil=1.2)
            for wy in range(int(ground - hgt + 60), int(ground - 160), 150):
                for wx in (x0 + 40, x0 + 150):
                    c.poly(rrect_pts(wx, wy, wx + 80, wy + 90, 6), (170, 220, 250), 5, boil=1.0)
    # sidewalk
    c.poly([(-400, ground), (W + 400, ground), (W + 400, H + 400), (-400, H + 400)], (196, 196, 204), 6, boil=0.8)
    c.line([(-400, ground + 120), (W + 400, ground + 120)], (160, 160, 170), 6, boil=0.8)
    off = -(scroll) % 260
    for i in range(-1, 7):
        x = i * 260 + off
        c.line([(x, ground + 4), (x - 40, ground + 118)], (170, 170, 180), 5, boil=0.8)


def park(c, ground=GROUND_Y):
    sky(c)
    for x, y, r in ((150, 1250, 220), (560, 1180, 260), (980, 1260, 230)):
        c.ellipse(x, y, r, r * 0.8, (120, 196, 110), 6, boil=1.2)
    c.poly([(-400, ground - 120), (W + 400, ground - 160), (W + 400, H + 400), (-400, H + 400)], (150, 214, 120), 6)
    c.poly([(-400, ground + 40), (W + 400, ground + 10), (W + 400, H + 400), (-400, H + 400)], (222, 204, 160), 6)


def bench(c, x, y, s=1.0):
    c.push(x, y, s, s)
    c.poly(rrect_pts(-170, -150, 170, -120, 8), (170, 110, 70), 6)
    c.poly(rrect_pts(-170, -230, 170, -200, 8), (170, 110, 70), 6)
    c.poly(rrect_pts(-150, -120, -130, 0, 4), (90, 90, 100), 5)
    c.poly(rrect_pts(130, -120, 150, 0, 4), (90, 90, 100), 5)
    c.pop()


def storefront(c, door_open=0.0, ground=GROUND_Y):
    sky(c)
    c.poly(rrect_pts(-200, 200, W + 200, ground + 10, 0), (232, 220, 200), 6)
    c.poly(rrect_pts(-200, 300, W + 200, 420, 0), (90, 140, 200), 6)
    c.text(W / 2, 360, "MEGA MART", 80, fill=(255, 255, 255), sw=8)
    # door frame
    x0, x1, y0 = 240, 840, 620
    c.poly(rrect_pts(x0 - 30, y0 - 30, x1 + 30, ground + 10, 6), (120, 124, 136), 6)
    c.poly(rrect_pts(x0, y0, x1, ground, 0), (60, 70, 90), 4)
    half = (x1 - x0) / 2
    o = door_open * half * 0.95
    for sgn, xa in ((-1, x0), (1, x0 + half)):
        dx = sgn * o
        c.poly(rrect_pts(xa + dx + 6, y0 + 6, xa + dx + half - 6, ground - 4, 4), (176, 222, 246), 6)
        c.line([(xa + dx + 40, y0 + 80), (xa + dx + 90, y0 + 30)], (235, 250, 255), 8)
        c.line([(xa + dx + 40, y0 + 160), (xa + dx + 150, y0 + 50)], (235, 250, 255), 6)
    # sensor
    c.poly(rrect_pts(W / 2 - 40, y0 - 70, W / 2 + 40, y0 - 40, 8), (60, 60, 70), 4)
    c.dot(W / 2, y0 - 55, 8, (255, 60, 60) if door_open < 0.1 else (60, 255, 120))
    c.poly([(-400, ground), (W + 400, ground), (W + 400, H + 400), (-400, H + 400)], (196, 196, 204), 6)


def cafe_ext(c, ground=GROUND_Y, mat=True, mat_flap=0.0):
    sky(c)
    c.poly(rrect_pts(-200, 300, W + 200, ground + 10, 0), (196, 104, 84), 6)
    for y in range(340, ground, 60):
        sh = 0 if (y // 60) % 2 else 50
        for x in range(-200 + sh, W + 200, 110):
            c.line([(x, y), (x + 100, y)], (170, 84, 66), 3, boil=0.6, cap=False)
    # awning
    for i in range(9):
        x = 140 + i * 90
        col = (255, 255, 255) if i % 2 else (40, 160, 130)
        c.poly([(x, 560), (x + 90, 560), (x + 100, 680), (x - 10, 680)], col, 5)
    c.poly(rrect_pts(150, 470, 930, 560, 10), (40, 160, 130), 6)
    c.text(540, 515, "BEAN THERE", 70, fill=(255, 255, 255), sw=7)
    # door + window
    c.poly(rrect_pts(400, 740, 700, ground, 8), (90, 60, 50), 6)
    c.poly(rrect_pts(440, 780, 660, 1160, 8), (190, 226, 246), 5)
    c.dot(670, 1150, 12, (240, 200, 80))
    c.poly(rrect_pts(-100, 760, 330, 1200, 10), (190, 226, 246), 6)
    c.poly(rrect_pts(770, 760, 1180, 1200, 10), (190, 226, 246), 6)
    c.poly([(-400, ground), (W + 400, ground), (W + 400, H + 400), (-400, H + 400)], (196, 196, 204), 6)
    if mat:
        doormat(c, 550, ground + 40, mat_flap)


def doormat(c, x, y, flap=0.0):
    c.push(x, y)
    lift = flap * 60
    c.poly([(-170, -10), (170, -10), (190, 30 - lift), (-190, 30)], (150, 110, 70), 6)
    c.text(0, 8 - lift * 0.4, "WELCOME", 38, fill=(255, 240, 210), sw=4)
    c.pop()


def cafe_int(c, ground=GROUND_Y, counter=True):
    c.img.paste(vgradient((250, 226, 196), (240, 206, 170), key="cafe"))
    # wall stripes
    for x in range(-200, W + 300, 160):
        c.poly(rrect_pts(x, 0, x + 70, ground, 0), (246, 216, 182), 0, boil=0)
    # menu board
    c.poly(rrect_pts(140, 560, 560, 880, 12), (50, 60, 56), 8)
    for i, s in enumerate(("LATTE  5", "MOCHA  6", "SAD TEA  3")):
        c.text(350, 630 + i * 80, s, 44, fill=(240, 240, 220), sw=0)
    # pendant lamps
    for x in (720, 940):
        c.line([(x, 0), (x, 520)], INK, 5)
        c.poly([(x - 60, 600), (x - 30, 520), (x + 30, 520), (x + 60, 600)], (40, 150, 130), 6)
        c.ellipse(x, 606, 22, 10, (255, 236, 150), 4)
    # plant
    c.poly([(880, 1080), (980, 1080), (960, 1200), (900, 1200)], (204, 102, 64), 6)
    for a in (-0.6, -0.2, 0.2, 0.6):
        c.ellipse(930 + a * 80, 1020 - abs(a) * 30, 30, 70, (90, 170, 90), 5)
    c.poly([(-400, ground - 260), (W + 400, ground - 260), (W + 400, H + 400), (-400, H + 400)],
           (180, 130, 90), 6)
    for x in range(-200, W + 300, 140):
        c.line([(x, ground - 260), (x - 80, H + 200)], (160, 112, 76), 4, boil=0.6, cap=False)
    if counter:
        pass


def counter(c, x0=-200, x1=420, top=1250):
    c.poly(rrect_pts(x0, top, x1, top + 500, 10), (120, 80, 60), 7)
    c.poly(rrect_pts(x0 - 20, top - 30, x1 + 20, top + 10, 8), (230, 220, 210), 7)
    # cup
    c.poly([(x1 - 120, top - 30), (x1 - 60, top - 30), (x1 - 66, top - 100), (x1 - 114, top - 100)], (255, 255, 255), 5)


def dreamy(c, t):
    c.img.paste(radial_bg((255, 214, 236), (236, 140, 200), "dreamy"))
    for i in range(14):
        x = (i * 211 + t * 30 * (1 + i % 3)) % (W + 200) - 100
        y = (i * 337) % 1500 + 180 - (t * 40 * (1 + i % 2)) % 300
        r = 30 + (i * 13) % 40
        c.ellipse(x, y, r, r, (255, 236, 248), 0, boil=0.5)


def speed_lines(c, t, col_bg=(255, 90, 80), col_line=(255, 210, 190), cx=W / 2, cy=900):
    c.img.paste(radial_bg((255, 200, 120), col_bg, "speed" + str(col_bg)))
    rng = np.random.default_rng(int(t * 10))
    for i in range(40):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(380, 600)
        r1 = r0 + rng.uniform(300, 900)
        wdt = rng.uniform(8, 22)
        p0 = (cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        p1 = (cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        c.line([p0, p1], col_line, wdt, boil=0)


def flat_color(c, col):
    c.d.rectangle([0, 0, c.img.size[0], c.img.size[1]], fill=col)
