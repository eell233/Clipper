"""Every shot of the short. Each shot draws into a Pen through its camera."""
import math

from lowpoly import (BRAYDEN, INK, KIDS, RED, TEACHER, WHITE, YELLOW, Cam, H, W, back_out, bubble, burst_bg,
                     clamp, clock, desk, draw_head, draw_person, ease_in_out, ease_out, lerp, shade, shake,
                     tri_floor)
from timeline import DUR

WALL = (86, 178, 168)
WALL_D = (70, 152, 144)
FLOOR = (214, 160, 102)
FLOOR_D = (194, 140, 86)
BOARD = (38, 86, 62)
WOOD = (150, 92, 50)

TEST_TINT = 0.55  # test-day room is dark and blue


def tint(c, k=TEST_TINT):
    r, g, b = c
    return (int(r * k * 0.8), int(g * k * 0.9), int(min(255, b * k + 40)))


# ------------------------------------------------------------ backgrounds
def room_back(P, t, dark=False, board_text=None, door=True, clockpos=(880, 250)):
    f = tint if dark else (lambda c: c)
    P.rect(-3000, -3000, 4000, 1000, f(WALL))
    # faceted wall panels
    for i in range(-10, 16):
        x = i * 220
        P.poly([(x, 1000), (x + 110, 760), (x + 220, 1000)], f(WALL_D))
    P.rect(-3000, 980, 4000, 1010, f((60, 120, 110)))
    tri_floor(P, -3000, 4000, 1000, 3400, f(FLOOR), f(FLOOR_D), cell=160)
    # windows
    for wx in (-560, 60):
        P.rect(wx - 12, 300 - 12, wx + 352, 700 + 12, f(WHITE))
        P.rect(wx, 300, wx + 340, 700, f((150, 210, 245)))
        P.poly([(wx, 300), (wx + 140, 300), (wx, 520)], f((190, 230, 252)))
        P.poly([(wx + 200, 700), (wx + 340, 480), (wx + 340, 700)], f((120, 190, 235)))
        P.rect(wx + 164, 300, wx + 176, 700, f(WHITE))
    if board_text:
        P.rect(380, 330, 1060, 640, f(WOOD))
        P.rect(400, 350, 1040, 620, f(BOARD))
        P.text(board_text, 720, 485, 62, f((235, 240, 230)))
    if door:
        P.rect(1290, 500, 1530, 1000, f((110, 66, 36)))
        P.rect(1306, 516, 1514, 1000, f(WOOD))
        P.rect(1350, 560, 1470, 700, f((170, 220, 245)))
        P.ngon(1490, 780, 14, 6, f(YELLOW))
    clock(P, clockpos[0], clockpos[1], 70, t * (1 if not dark else 0.3))


def board_wall(P, t, text="GOOD MORNING!", dark=False):
    f = tint if dark else (lambda c: c)
    P.rect(-3000, -3000, 4000, 1150, f((236, 196, 120)))
    for i in range(-10, 16):
        x = i * 200
        P.poly([(x, 1150), (x + 100, 900), (x + 200, 1150)], f((222, 180, 104)))
    tri_floor(P, -3000, 4000, 1150, 3400, f(FLOOR), f(FLOOR_D), cell=160)
    P.rect(40, 320, 1040, 900, f(WOOD))
    P.rect(64, 344, 1016, 876, f(BOARD))
    P.poly([(64, 344), (300, 344), (64, 560)], f(shade(BOARD, 1.15)))
    if text:
        P.text(text, 540, 560, 88, f((240, 244, 236)))
    P.rect(64, 876, 1016, 900, f((120, 72, 40)))


def cafeteria(P, t):
    P.rect(-3000, -3000, 4000, 1060, (255, 220, 120))
    for i in range(-12, 18):
        x = i * 180
        P.poly([(x, 1060), (x + 90, 820), (x + 180, 1060)], (246, 200, 96))
    tri_floor(P, -3000, 4000, 1060, 3400, (120, 196, 230), (98, 176, 214), cell=160)
    # menu board
    P.rect(240, 300, 840, 640, INK)
    P.rect(256, 316, 824, 624, (60, 60, 72))
    P.text("LUNCH", 540, 390, 74, YELLOW)
    P.text("PIZZA  ·  TACOS", 540, 480, 40, WHITE)
    P.text("MYSTERY MEAT", 540, 540, 40, (255, 140, 140))
    # far table area (right side)
    P.rect(1500, 360, 2100, 640, INK)
    P.rect(1516, 376, 2084, 624, (60, 60, 72))
    P.text("EXIT", 1800, 500, 70, (120, 240, 140))


def lunch_table(P, x0, x1, y):
    P.poly([(x0 - 20, y - 40), (x1 + 20, y - 40), (x1, y), (x0, y)], (236, 236, 244))
    P.rect(x0, y, x1, y + 160, (200, 70, 80))
    P.poly([(x1 - 120, y), (x1, y), (x1, y + 160), (x1 - 200, y + 160)], (170, 56, 66))
    P.rect(x0 + 40, y + 160, x0 + 70, y + 330, (90, 90, 100))
    P.rect(x1 - 70, y + 160, x1 - 40, y + 330, (90, 90, 100))


def tray(P, x, y, s=1.0):
    P.poly([(x - 90 * s, y - 20 * s), (x + 90 * s, y - 20 * s), (x + 80 * s, y), (x - 80 * s, y)], (150, 160, 170))
    P.poly([(x - 60 * s, y - 20 * s), (x - 10 * s, y - 20 * s), (x - 35 * s, y - 60 * s)], (250, 190, 70))  # pizza
    P.poly([(x - 50 * s, y - 32 * s), (x - 40 * s, y - 32 * s), (x - 44 * s, y - 42 * s)], RED)
    P.ngon(x + 40 * s, y - 34 * s, 22 * s, 5, (120, 200, 90))  # apple-ish


def seated_row(P, xs, y_desk, s, looks, t, mouth="flat", eyes="half", look=(0, 0), tilt=0.0, desk_w=None,
               arms="desk", brow=0.0, dark=False, extra=None):
    for i, x in enumerate(xs):
        lk = looks[i % len(looks)]
        m = mouth[i] if isinstance(mouth, (list, tuple)) else mouth
        e = eyes[i] if isinstance(eyes, (list, tuple)) else eyes
        lo = look[i] if isinstance(look[0], (list, tuple)) else look
        tl = tilt[i] if isinstance(tilt, (list, tuple)) else tilt
        bob = math.sin(t * 2.0 + i * 1.7) * 3
        draw_person(P, x, y_desk + 190 * s, s, lk, mouth=m, eyes=e, look=lo, arms=arms, seated=True, bob=bob,
                    tilt=tl, brow=brow)
        desk(P, x, y_desk, w=(desk_w or 300 * s), col=(tint(WOOD) if dark else (176, 116, 64)))
        if extra:
            extra(P, i, x)


def ha_burst(P, x, y, lt, n=6, size=70):
    for i in range(n):
        ph = (lt * 1.4 + i / n) % 1.0
        a = -math.pi / 2 + (i - n / 2) * 0.45
        r = 120 + ph * 420
        sc = clamp(ph * 5) * (1 - clamp((ph - 0.75) * 4))
        if sc > 0.02:
            P.text("HA", x + math.cos(a) * r, y + math.sin(a) * r, size, YELLOW, stroke=8, scale=sc)


def sparkles(P, cx, cy, lt, R=380, n=8, col=YELLOW):
    for i in range(n):
        a = i * 2 * math.pi / n + lt * 0.8
        ph = (lt * 1.8 + i * 0.37) % 1
        sc = math.sin(ph * math.pi) * 34
        x, y = cx + math.cos(a) * R, cy + math.sin(a) * R * 1.2
        P.poly([(x, y - sc * 1.8), (x + sc * 0.5, y), (x, y + sc * 1.8), (x - sc * 0.5, y)], col)
        P.poly([(x - sc * 1.8, y), (x, y - sc * 0.5), (x + sc * 1.8, y), (x, y + sc * 0.5)], col)


def sunglasses(P, hx, hy, s, drop):
    """Low-poly shades over a head at (hx, hy) scale s; drop 0..1 (1 = on face)."""
    y = lerp(hy - 900, hy - 18 * s, ease_out(drop))
    P.poly([(hx - 70 * s, y - 16 * s), (hx + 70 * s, y - 16 * s), (hx + 70 * s, y - 6 * s), (hx - 70 * s, y - 6 * s)],
           INK)
    for side in (-1, 1):
        ex = hx + side * 30 * s
        P.poly([(ex - 30 * s, y - 14 * s), (ex + 30 * s, y - 14 * s), (ex + 22 * s, y + 18 * s),
                (ex - 22 * s, y + 18 * s)], INK)
        P.poly([(ex - 22 * s, y - 10 * s), (ex - 6 * s, y - 10 * s), (ex - 18 * s, y + 6 * s)], (90, 90, 120))


def speed_lines(P, cx, cy, t, col=WHITE, n=22):
    for i in range(n):
        a = i * 2 * math.pi / n + 0.13 * i
        r0 = 620 + 140 * math.sin(t * 9 + i * 2.1)
        P.poly([(cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                (cx + math.cos(a + 0.03) * 2400, cy + math.sin(a + 0.03) * 2400),
                (cx + math.cos(a - 0.03) * 2400, cy + math.sin(a - 0.03) * 2400)], col)


# ------------------------------------------------------------ the loop face shot
Z0 = 1.0


def face_zoom(u):
    """Zoom of the opening/closing face shot as a function of loop time u (u<0 = end of video)."""
    if u < 0:
        k = clamp(-u / (DUR - 58.25))
        return Z0 * (1 - 0.22 * k * k)
    punch = back_out(clamp(u / 0.22))
    return Z0 + 0.32 * punch + 0.025 * u


def face_shot(P, u):
    P.cam = Cam(540, 960, face_zoom(u))
    sx, sy = shake(u, 26 * clamp(1 - abs(u - 0.32) / 0.3)) if u > 0 else (0, 0)
    P.cam.ox, P.cam.oy = sx, sy
    burst_bg(P, 540, 900, 0.12 * u, [(235, 40, 50), (255, 150, 0)], n=16)
    P.ngon(540, 900, 520, 7, (255, 214, 0), rot=0.2 + 0.05 * u)
    P.ngon(540, 900, 470, 7, (255, 238, 120), rot=0.25 + 0.05 * u)
    # shoulders of the hoodie
    P.poly([(130, 1640), (300, 1330), (780, 1330), (950, 1640), (950, 2400), (130, 2400)], BRAYDEN.shirt)
    P.poly([(540, 1330), (780, 1330), (950, 1640), (950, 2400), (600, 2400)], shade(BRAYDEN.shirt, 0.78))
    P.seg((480, 1340), (470, 1520), 18, WHITE)
    P.seg((600, 1340), (610, 1520), 18, WHITE)
    P.rect(470, 1200, 610, 1350, BRAYDEN.skin[1])
    bob = math.sin(u * 2 * math.pi / 1.5) * 8
    draw_head(P, 540, 900 + bob, 5.0, BRAYDEN, mouth="grin", eyes="normal", look=(0.15, 0),
              tilt=0.05 * math.sin(u * 2 * math.pi / 3), brow=0.6 + 0.4 * math.sin(u * 2 * math.pi / 0.75))


# ------------------------------------------------------------ shots
def s_face_hook(P, t, lt, d, tl):
    face_shot(P, t)


def s_face_loop(P, t, lt, d, tl):
    face_shot(P, t - DUR)


def s_brainrot(P, t, lt, d, tl):
    z = lerp(1.45, 1.1, ease_out(lt / d))
    P.cam = Cam(lerp(560, 520, lt / d), 1000, z)
    room_back(P, t)
    seated_row(P, [-160, 1240], 1300, 0.7, [KIDS[0], KIDS[1]], t, eyes="half", look=(0.6, 0))
    draw_person(P, 540, 1700, 1.25, BRAYDEN, mouth="talk" if int(lt * 8) % 2 else "grin", arms="wave",
                bob=lt * 20, brow=0.7)
    words = ["GYATT", "FANUM TAX", "MEWING", "SKIBIDI", "OHIO"]
    k = int(lt / 0.42) % len(words)
    pl = (lt % 0.42) / 0.42
    bubble(P, 520 + (k % 2) * 60 - 30, 520, words[k] + "!", size=78, tail=(0.1, 1), scale=back_out(pl * 3), wobble=t)


def s_walk_in(P, t, lt, d, tl):
    k = clamp(lt / d)
    bx = lerp(1420, 520, ease_in_out(k * 1.05))
    P.cam = Cam(lerp(1000, 640, ease_in_out(k)), 1080, lerp(0.92, 1.05, k))
    room_back(P, t)
    walking = k < 0.95
    draw_person(P, bx, 1180, 0.8, BRAYDEN, mouth="grin", walk=lt * 9 if walking else None,
                bob=abs(math.sin(lt * 9)) * 10 if walking else 0, brow=0.5)
    look_x = clamp((bx - 540) / 500, -1, 1)
    xs = [-80, 300, 680, 1060, 1440]
    seated_row(P, xs, 1290, 0.66, KIDS, t, eyes="half", look=[(clamp((bx - x) / 300, -1, 1), -0.5) for x in xs],
               mouth="flat")
    xs2 = [110, 500, 890, 1280]
    seated_row(P, xs2, 1640, 0.92, KIDS[3:] + KIDS[:3], t, eyes="half",
               look=[(clamp((bx - x) / 300, -1, 1), -0.8) for x in xs2], mouth="flat", desk_w=330)
    if k > 0.55:
        for i, x in enumerate(xs2):
            bubble(P, x + 60, 1180 - 40 * (i % 2), "...", size=50, tail=(-0.2, 1),
                   scale=back_out(clamp((k - 0.55 - i * 0.05) * 6)))


def s_teacher(P, t, lt, d, tl):
    z = lerp(1.0, 1.18, ease_in_out(lt / d))
    P.cam = Cam(560, lerp(1060, 1000, lt / d), z)
    board_wall(P, t, "GOOD MORNING!")
    draw_person(P, 700, 1600, 1.15, TEACHER, mouth="talk" if int(lt * 7) % 2 else "grin", arms="wave", bob=lt * 22,
                brow=0.4, look=(-0.4, 0))
    bubble(P, 360, 1000, "Good morning,", size=60, tail=(0.5, 1), scale=back_out(clamp(lt * 4)))
    bubble(P, 360, 1140, "class!", size=60, tail=(0.5, 1), scale=back_out(clamp(lt * 4 - 0.5)))


def s_skibidi(P, t, lt, d, tl):
    z = lerp(1.5, 1.25, ease_out(lt / 0.3)) + 0.04 * lt
    P.cam = Cam(540, 1000, z)
    P.cam.ox, P.cam.oy = shake(t, 24 * clamp(1 - lt / 0.8))
    burst_bg(P, 540, 900, t * 0.3, [(160, 60, 220), (110, 40, 180)], n=14)
    speed_lines(P, 540, 900, t, col=(200, 140, 255))
    draw_person(P, 540, 1900, 1.55, BRAYDEN, mouth="laugh", eyes="wide", arms="up", bob=abs(math.sin(lt * 14)) * 18,
                brow=1.0, tilt=0.06 * math.sin(lt * 10))
    k = lt - (tl.word_t("s2c", "skibidi") - (t - lt))
    bubble(P, 540, 420, "SKIBIDI!!", size=120, tail=(0, 1), scale=back_out(clamp(k * 5)), col=YELLOW, wobble=t * 3)


def cricket(P, x, y, ph):
    hop = abs(math.sin(ph)) * 40
    y -= hop
    g, gd = (110, 200, 60), (70, 150, 40)
    P.poly([(x - 40, y), (x + 30, y - 18), (x + 44, y), (x + 20, y + 10)], g)
    P.poly([(x + 30, y - 18), (x + 56, y - 12), (x + 44, y)], gd)
    P.seg((x - 10, y), (x - 40, y - 34), 6, gd)
    P.seg((x - 40, y - 34), (x - 52, y + 10), 6, gd)
    P.seg((x + 50, y - 14), (x + 90, y - 50), 3, INK)
    P.ngon(x + 50, y - 10, 4, 4, INK)


def s_crickets(P, t, lt, d, tl):
    P.cam = Cam(lerp(380, 700, ease_in_out(lt / d)), 1180, 1.25)
    room_back(P, t)
    xs = [120, 540, 960]
    seated_row(P, xs, 1420, 1.0, [KIDS[2], KIDS[1], KIDS[0]], t, eyes="half", mouth="flat", look=(0, 0),
               desk_w=360)
    cricket(P, 600 + lt * 80, 1390, lt * 7)
    if int(lt * 5) % 2 == 0:
        P.text("chirp", 700 + lt * 80, 1290, 40, (230, 255, 200), stroke=6)


def s_laugh(P, t, lt, d, tl):
    z = lerp(1.15, 1.4, ease_in_out(lt / d))
    P.cam = Cam(540, 1050, z)
    P.cam.ox, P.cam.oy = shake(t, 7)
    burst_bg(P, 540, 1000, -t * 0.25, [(255, 150, 0), (255, 190, 40)], n=14)
    draw_person(P, 540, 1900, 1.4, BRAYDEN, mouth="laugh", eyes="closed", arms="belly",
                bob=abs(math.sin(lt * 16)) * 20, tilt=-0.18 + 0.05 * math.sin(lt * 16), brow=0.8, blush=True)
    ha_burst(P, 540, 980, lt, n=7, size=84)


def s_laugh_wide(P, t, lt, d, tl):
    P.cam = Cam(600, 1060, lerp(1.05, 0.95, ease_out(lt / d)))
    room_back(P, t * 6, clockpos=(880, 250))  # the clock races
    P.text("+10 SEC", 880, 380, 46, YELLOW, stroke=7)
    draw_person(P, 560, 1220, 0.85, BRAYDEN, mouth="laugh", eyes="closed", arms="belly",
                bob=abs(math.sin(lt * 16)) * 14, tilt=-0.15, blush=True)
    ha_burst(P, 560, 760, lt, n=5, size=50)
    xs = [-80, 300, 820, 1200]
    seated_row(P, xs, 1330, 0.66, KIDS, t, eyes="half", look=(0, -0.3))
    xs2 = [110, 500, 890, 1280]
    seated_row(P, xs2, 1660, 0.92, KIDS[3:] + KIDS[:3], t, eyes="half", look=(0, -0.6), desk_w=330)


def project_set(P, t, kid_eyes="normal", bray_mouth="grin", bray_arms="desk", poster_text="", hl=0.0):
    board_wall(P, t, "GROUP PROJECT")
    # easel poster
    P.seg((980, 1500), (900, 820), 16, WOOD)
    P.seg((1180, 1500), (1260, 820), 16, WOOD)
    P.rect(840, 760, 1320, 1240, WHITE)
    P.rect(840, 760, 1320, 790, (230, 230, 236))
    P.text("IDEAS:", 1000, 860, 52, (40, 90, 220), anchor="lm") if False else P.text("IDEAS:", 950, 860, 52,
                                                                                      (40, 90, 220))
    P.text("1. " + (poster_text or "______"), 1080, 980, 44, INK)
    # people at table
    looks = [KIDS[0], BRAYDEN, KIDS[2]]
    xs = [140, 470, 760]
    for i, (x, lk) in enumerate(zip(xs, looks)):
        if lk is BRAYDEN:
            draw_person(P, x, 1760, 0.95, lk, mouth=bray_mouth, arms=bray_arms, seated=True,
                        bob=math.sin(t * 3) * 4, brow=0.6)
        else:
            draw_person(P, x, 1760, 0.95, lk, mouth="flat", eyes=kid_eyes, arms="desk", seated=True,
                        look=(0.5 if i == 0 else -0.5, 0), bob=math.sin(t * 2 + i) * 3, brow=hl)
    P.poly([(-200, 1560), (1100, 1560), (1060, 1620), (-200, 1620)], (236, 180, 110))
    P.rect(-200, 1620, 1060, 1900, (176, 116, 64))
    # papers, laptop
    P.poly([(240, 1570), (380, 1566), (390, 1600), (230, 1604)], WHITE)
    P.poly([(560, 1500), (720, 1500), (740, 1590), (540, 1590)], (70, 74, 90))
    P.poly([(570, 1510), (710, 1510), (726, 1580), (556, 1580)], (120, 200, 255))


def s_project_wide(P, t, lt, d, tl):
    k = ease_in_out(lt / d)
    P.cam = Cam(lerp(560, 600, k), lerp(820, 1240, k), lerp(1.12, 1.0, k))
    project_set(P, t)


def s_project_poster(P, t, lt, d, tl):
    k = ease_in_out(lt / d)
    P.cam = Cam(lerp(820, 1000, k), lerp(1200, 1000, k), lerp(1.3, 1.7, k))
    project_set(P, t, kid_eyes="wide", hl=1.0)
    # blinking cursor-like marker
    if int(lt * 3) % 2 == 0:
        P.rect(1180, 950, 1196, 1010, (40, 90, 220))


def s_sigma(P, t, lt, d, tl):
    z = lerp(1.6, 1.22, ease_out(lt / 0.35)) + 0.03 * lt
    P.cam = Cam(540, 1000, z)
    P.cam.ox, P.cam.oy = shake(t, 18 * clamp(1 - lt / 0.6))
    burst_bg(P, 540, 880, t * 0.2, [(40, 40, 52), (70, 70, 86)], n=16)
    speed_lines(P, 540, 880, t, col=(110, 110, 130))
    draw_person(P, 540, 1900, 1.5, BRAYDEN, mouth="smirk", eyes="half", arms="point", brow=-0.6, lean=0.0)
    hx, hy = 540, 1900 - 470 * 1.5
    sunglasses(P, hx, hy, 1.5, clamp((lt - 0.35) / 0.35))
    k = lt - (tl.word_t("s3d", "sigma") - (t - lt))
    bubble(P, 540, 400, "SIGMA GRINDSET", size=86, tail=(0, 1), scale=back_out(clamp(k * 4)), wobble=t)


def s_sigma_react(P, t, lt, d, tl):
    k = ease_in_out(lt / d)
    P.cam = Cam(lerp(560, 330, k), lerp(1150, 1070, k), lerp(1.1, 1.65, k))
    board_wall(P, t, "GROUP PROJECT")
    draw_person(P, 300, 1720, 1.15, KIDS[2], mouth="flat", eyes="half", arms="desk", seated=True, look=(0.6, 0),
                brow=-0.4)
    draw_person(P, 820, 1720, 1.15, KIDS[0], mouth="frown", eyes="half", arms="desk", seated=True,
                look=(-0.6, 0))
    P.poly([(-300, 1520), (1400, 1520), (1360, 1580), (-300, 1580)], (236, 180, 110))
    P.rect(-300, 1580, 1360, 1900, (176, 116, 64))
    if lt > 0.5:
        bubble(P, 330, 800, "...", size=70, tail=(0, 1), scale=back_out(clamp((lt - 0.5) * 5)))


def s_hoodie(P, t, lt, d, tl):
    z = lerp(1.5, 1.2, ease_out(lt / 0.3)) + 0.03 * lt
    P.cam = Cam(540, 1080, z)
    P.cam.ox, P.cam.oy = shake(t, 14 * clamp(1 - lt / 0.5))
    burst_bg(P, 540, 1000, -t * 0.3, [(255, 112, 20), (255, 160, 60)], n=16)
    lk = BRAYDEN
    lk_text = type(lk)(lk.skin, lk.hair, lk.hair_style, lk.shirt, hood=True, shirt_text="SIGMA")
    draw_person(P, 540, 1950, 1.6, lk_text, mouth="grin", eyes="half", arms="flex", brow=-0.4,
                bob=math.sin(lt * 10) * 6)
    sparkles(P, 540, 1150, lt, R=440)
    P.text("100% COTTON", 540, 1840, 50, WHITE, stroke=8, scale=back_out(clamp((lt - 0.3) * 4)))


def lunch_set(P, t, n_joke, slide, lt, shake_amp=0.0):
    cafeteria(P, t)
    lunch_table(P, -400, 1500, 1480)
    # kids slide away from Brayden along the bench
    kid_x = [lerp(170, -260, slide), lerp(910, 1380, slide)]
    for i, (x, lk) in enumerate(zip(kid_x, [KIDS[1], KIDS[4]])):
        draw_person(P, x, 1660, 0.9, lk, mouth="frown" if n_joke > 1 else "flat", eyes="half", arms="desk",
                    seated=True, look=(0.7 if i == 0 else -0.7, 0), tilt=(-0.12 if i == 0 else 0.12) * slide)
    talk = int(lt * 9) % 2
    draw_person(P, 540, 1660, 0.95, BRAYDEN, mouth="laugh" if talk else "grin", eyes="wide" if n_joke > 2 else "normal",
                arms="up" if n_joke >= 2 else "wave", seated=True, bob=abs(math.sin(lt * 12)) * 8, brow=1.0)
    lunch_table_top = 1480
    P.poly([(-420, lunch_table_top - 40), (1520, lunch_table_top - 40), (1500, lunch_table_top),
            (-400, lunch_table_top)], (236, 236, 244))
    P.rect(-400, lunch_table_top, 1500, lunch_table_top + 160, (200, 70, 80))
    for x in (kid_x[0], 540, kid_x[1]):
        tray(P, x, lunch_table_top - 18, 0.9)


def joke_badge(P, x, y, n, sc):
    P.ngon(x, y, 70 * sc, 6, RED, rot=0.2)
    P.text(f"x{n}", x, y, 64, WHITE, scale=sc)


def s_lunch1(P, t, lt, d, tl):
    P.cam = Cam(lerp(500, 560, lt / d), 1180, lerp(1.0, 1.12, ease_in_out(lt / d)))
    n = 1 if lt < d * 0.55 else 2
    lunch_set(P, t, n, 0.0 if n == 1 else 0.12 * ease_out((lt - d * 0.55) * 3), lt)
    bubble(P, 520, 760, "OHIO!" if n == 1 else "OHIO!!", size=90 + 10 * n, tail=(0.05, 1),
           scale=back_out(clamp(((lt if n == 1 else lt - d * 0.55)) * 5)), wobble=t)
    joke_badge(P, 870, 560, n, back_out(clamp((lt if n == 1 else lt - d * 0.55) * 4)))


def s_lunch2(P, t, lt, d, tl):
    P.cam = Cam(540, 1150, lerp(1.15, 1.25, lt / d))
    P.cam.ox, P.cam.oy = shake(t, 9)
    lunch_set(P, t, 3, lerp(0.15, 0.45, ease_out(lt / d)), lt)
    bubble(P, 540, 720, "OHIO!!!", size=120, tail=(0, 1), scale=back_out(clamp(lt * 5)), col=YELLOW, wobble=t * 2)
    joke_badge(P, 880, 520, 3, back_out(clamp(lt * 4)))


def s_lunch3(P, t, lt, d, tl):
    P.cam = Cam(540, 1120, lerp(1.3, 1.45, lt / d))
    P.cam.ox, P.cam.oy = shake(t, 20)
    lunch_set(P, t, 4, lerp(0.45, 0.75, ease_out(lt / d)), lt)
    bubble(P, 540, 700, "OHIOOO!!!!", size=140, tail=(0, 1), scale=back_out(clamp(lt * 5)), col=RED, txt=WHITE,
           wobble=t * 3)
    joke_badge(P, 900, 480, 4, back_out(clamp(lt * 4)))


def s_lunch_wide(P, t, lt, d, tl):
    k = ease_in_out(clamp((lt - 0.4) / (d - 0.8)))
    P.cam = Cam(lerp(540, 1900, k), 1180, 1.0)
    cafeteria(P, t)
    lunch_table(P, -400, 1500, 1480)
    draw_person(P, 540, 1660, 0.95, BRAYDEN, mouth="grin", seated=True, arms="wave", bob=lt * 10, brow=1.0)
    P.poly([(-420, 1440), (1520, 1440), (1500, 1480), (-400, 1480)], (236, 236, 244))
    P.rect(-400, 1480, 1500, 1640, (200, 70, 80))
    tray(P, 540, 1462, 0.9)
    bubble(P, 540, 980, "...ohio?", size=60, tail=(0, 1), scale=back_out(clamp(lt * 4)))
    # the other table, far away
    lunch_table(P, 1640, 2500, 1480)
    for i, (x, lk) in enumerate(zip([1760, 1990, 2240, 2420], [KIDS[1], KIDS[4], KIDS[0], KIDS[6]])):
        draw_person(P, x, 1660, 0.9, lk, mouth="grin", eyes="normal", seated=True, arms="desk",
                    look=(0.3 if i < 2 else -0.3, 0), bob=math.sin(t * 3 + i) * 4)
    P.poly([(1620, 1440), (2520, 1440), (2500, 1480), (1640, 1480)], (236, 236, 244))
    P.rect(1640, 1480, 2500, 1640, (60, 150, 210))
    for x in (1760, 1990, 2240, 2420):
        tray(P, x, 1462, 0.9)


def writing_extra(t):
    def f(P, i, x):
        ph = t * 6 + i
        px = x + 30 + math.sin(ph) * 20
        P.poly([(x - 40, -22 + 1300), (x + 60, -24 + 1300), (x + 64, -6 + 1300), (x - 44, -4 + 1300)], WHITE)
    return f


def s_test_wide(P, t, lt, d, tl):
    P.cam = Cam(560, lerp(1050, 1120, lt / d), lerp(0.98, 1.12, ease_in_out(lt / d)))
    board_wall(P, t, "TEST: NO TALKING", dark=True)
    xs = [-60, 330, 740, 1130]
    seated_row(P, xs, 1320, 0.66, KIDS, t, eyes="down", mouth="flat", dark=True)
    xs2 = [140, 540, 940]
    seated_row(P, xs2, 1640, 0.92, KIDS[2:], t, eyes="down", mouth="flat", desk_w=340, dark=True)
    for x in xs2:
        P.poly([(x - 70, 1622), (x + 70, 1620), (x + 76, 1636), (x - 76, 1638)], (220, 224, 240))


def s_test_rows(P, t, lt, d, tl):
    P.cam = Cam(540, 1200, lerp(1.25, 1.33, lt / d))
    board_wall(P, t, "", dark=True)
    xs = [130, 540, 950]
    seated_row(P, xs, 1440, 1.0, [KIDS[4], KIDS[3], KIDS[6]], t, eyes="down", mouth=["flat", "frown", "flat"],
               desk_w=370, dark=True, brow=-0.3)
    for i, x in enumerate(xs):
        P.poly([(x - 80, 1422), (x + 80, 1420), (x + 86, 1436), (x - 86, 1438)], (220, 224, 240))
        # sweat drop
        y = 1000 + ((lt * 0.8 + i * 0.33) % 1) * 90
        P.poly([(x + 70, y - 22), (x + 82, y), (x + 70, y + 10), (x + 58, y)], (150, 220, 255))


def s_pencil(P, t, lt, d, tl):
    k = clamp(lt / d)
    P.cam = Cam(540, lerp(900, 1100, ease_in_out(k)), lerp(1.2, 1.35, k))
    P.rect(-2000, -2000, 3000, 1300, tint((60, 70, 100), 1.0))
    tri_floor(P, -2000, 3000, 1300, 3400, tint(FLOOR), tint(FLOOR_D), cell=200)
    # desk edge at the top
    P.rect(-200, 300, 1300, 420, tint((176, 116, 64)))
    # falling pencil, slow motion, bounces on the floor
    fall = clamp(lt / 0.75)
    y = lerp(420, 1360, fall * fall)
    ang = 0.4 + fall * 5.2
    if fall >= 1:
        b = lt - 0.75
        y = 1360 - abs(math.sin(b * 9)) * 90 * math.exp(-b * 4)
        ang = 5.6 + b * 2 * math.exp(-b * 3)
    cx = 540 + fall * 60
    cs, sn = math.cos(ang), math.sin(ang)

    def R(px, py):
        px, py = px * 1.7, py * 1.7
        return (cx + px * cs - py * sn, y + px * sn + py * cs)

    P.poly([R(-160, -16), R(120, -16), R(120, 16), R(-160, 16)], YELLOW)
    P.poly([R(-160, -16), R(120, -16), R(120, 0), R(-160, 0)], (255, 236, 90))
    P.poly([R(120, -16), R(180, 0), R(120, 16)], (240, 200, 150))
    P.poly([R(160, -5), R(180, 0), R(160, 5)], INK)
    P.poly([R(-200, -16), R(-160, -16), R(-160, 16), R(-200, 16)], (240, 120, 150))
    if fall >= 1:
        b = lt - 0.75
        if b < 0.6:
            P.text("tik.", 760, 1250, 70, WHITE, stroke=8, scale=back_out(clamp(b * 6)))


def s_rizz(P, t, lt, d, tl):
    k = ease_out(lt / 0.5)
    P.cam = Cam(lerp(540, 560, k), lerp(1150, 980, k), lerp(0.95, 1.6, k) + 0.03 * lt)
    P.cam.ox, P.cam.oy = shake(t, 6 * clamp(1 - lt))
    board_wall(P, t, "", dark=True)
    draw_person(P, 560, 1480, 0.9, BRAYDEN, mouth="smirk", eyes="half", seated=True, arms="desk", brow=-0.5,
                tilt=-0.12, lean=-0.4)
    desk(P, 560, 1310, w=300, col=tint((176, 116, 64)))
    seated_row(P, [120, 1000], 1520, 0.9, [KIDS[0], KIDS[5]], t, eyes="wide", mouth="open", dark=True,
               look=[(1, -0.3), (-1, -0.3)])
    k = lt - (tl.word_t("s5d", "rizz") - (t - lt))
    if k > 0:
        bubble(P, 600, 720, "rizz.", size=72, tail=(-0.1, 1), scale=back_out(clamp(k * 5)))


def s_teacher_down(P, t, lt, d, tl):
    P.cam = Cam(540, 1150, lerp(1.4, 1.15, ease_out(lt / d)))
    board_wall(P, t, "TEST: NO TALKING", dark=True)
    # teacher slumped: head lying sideways on her desk
    draw_person(P, 540, 1660, 1.05, TEACHER, mouth="frown", eyes="closed", seated=True, arms="desk",
                tilt=1.25 * ease_out(clamp(lt * 2)), bob=-60 * ease_out(clamp(lt * 2)))
    P.poly([(80, 1440), (1000, 1440), (980, 1490), (100, 1490)], tint((190, 130, 76), 1.0))
    P.rect(100, 1490, 980, 1900, tint((150, 96, 52), 1.0))
    for i in range(5):
        P.poly([(700 + i * 2, 1436 - i * 14), (880 + i * 2, 1436 - i * 14), (884, 1424 - i * 14),
                (704, 1424 - i * 14)], (230, 232, 240))
    P.text("*sigh*", 300, 1000, 64, WHITE, stroke=8, scale=back_out(clamp((lt - 0.6) * 4)))


def s_bell(P, t, lt, d, tl):
    P.cam = Cam(540, 900, lerp(1.25, 1.45, lt / d))
    P.cam.ox, P.cam.oy = shake(t, 22 * clamp(1.2 - lt / d))
    P.rect(-2000, -2000, 3000, 3000, (86, 178, 168))
    for i in range(-6, 10):
        P.poly([(i * 220, 1800), (i * 220 + 110, 1400), (i * 220 + 220, 1800)], (70, 152, 144))
    wob = math.sin(lt * 45) * 0.18
    bx, by = 540, 860
    cs, sn = math.cos(wob), math.sin(wob)

    def R(px, py):
        return (bx + px * cs - py * sn, by + px * sn + py * cs)

    P.rect(500, 560, 580, 660, (90, 90, 100))
    P.poly([R(-220, 60), R(-180, -120), R(-90, -200), R(90, -200), R(180, -120), R(220, 60)], RED)
    P.poly([R(0, -200), R(90, -200), R(180, -120), R(220, 60), R(40, 60)], (200, 30, 40))
    P.poly([R(-250, 60), R(250, 60), R(250, 90), R(-250, 90)], (180, 24, 36))
    P.ngon(*R(math.sin(lt * 45) * 60, 120), 36, 6, (240, 200, 60))
    for i in range(6):
        a = -0.9 + i * 0.36
        r0 = 320 + (lt * 600 + i * 50) % 120
        P.seg((bx + math.cos(a + math.pi) * r0, by - 80 + math.sin(a + math.pi) * r0 * 0.7),
              (bx + math.cos(a + math.pi) * (r0 + 90), by - 80 + math.sin(a + math.pi) * (r0 + 90) * 0.7), 16, INK)
        P.seg((bx - math.cos(a + math.pi) * r0, by - 80 + math.sin(a + math.pi) * r0 * 0.7),
              (bx - math.cos(a + math.pi) * (r0 + 90), by - 80 + math.sin(a + math.pi) * (r0 + 90) * 0.7), 16, INK)
    P.text("RIIIING!", 540, 1300, 130, YELLOW, stroke=14, scale=back_out(clamp(lt * 5)))


def s_groan(P, t, lt, d, tl):
    P.cam = Cam(540, 1150, lerp(1.0, 1.25, ease_in_out(lt / d)))
    room_back(P, t)
    xs = [110, 540, 970]
    k = ease_out(clamp(lt * 3))
    seated_row(P, xs, 1420, 1.0, [KIDS[1], KIDS[3], KIDS[5]], t, eyes="closed", mouth="open", desk_w=360,
               tilt=[-0.35 * k, 0.3 * k, -0.25 * k], arms="up")
    P.text("UGHHHH", 540, 760, 140, WHITE, stroke=14, scale=back_out(clamp(lt * 4)))


def s_tomorrow(P, t, lt, d, tl):
    k = ease_in_out(lt / d)
    P.cam = Cam(540, lerp(1250, 900, k), 1.0)
    sky = (int(lerp(40, 120, k)), int(lerp(40, 190, k)), int(lerp(110, 245, k)))
    P.rect(-2000, -2000, 3000, 3000, sky)
    sy = lerp(1500, 820, k)
    P.ngon(540, sy, 190, 8, (255, 200, 60), rot=lt * 0.5)
    P.ngon(540, sy, 150, 8, (255, 236, 120), rot=lt * 0.5 + 0.2)
    # mountains
    P.poly([(-400, 1500), (100, 1000), (500, 1500)], (70, 100, 150))
    P.poly([(300, 1500), (800, 960), (1400, 1500)], (60, 86, 136))
    P.poly([(100, 1000), (300, 1500), (500, 1500)], (54, 80, 128))
    # school building
    P.rect(-200, 1380, 1300, 1700, (210, 90, 70))
    P.poly([(240, 1380), (540, 1180), (840, 1380)], (180, 70, 56))
    P.rect(470, 1240, 610, 1330, WHITE)
    P.text("SCHOOL", 540, 1290, 30, INK)
    for i in range(6):
        P.rect(-120 + i * 230, 1440, -30 + i * 230, 1540, (150, 210, 245))
    P.rect(480, 1560, 600, 1700, (110, 66, 36))
    tri_floor(P, -2000, 3000, 1700, 3400, (110, 180, 90), (90, 160, 74), cell=200)
    P.text("THE NEXT DAY", 540, 560, 90, WHITE, stroke=12, scale=back_out(clamp(lt * 3)))


def s_walk_back(P, t, lt, d, tl):
    k = clamp(lt / max(d, 0.1))
    bx = lerp(1420, 700, ease_in_out(clamp(k * 1.3)))
    hy = 1180 - 470 * 0.8
    z = lerp(0.95, 2.4, ease_in_out(k) ** 1.4)
    P.cam = Cam(lerp(1000, bx, ease_in_out(clamp(k * 1.5))), lerp(1080, hy + 80, ease_in_out(k)), z)
    room_back(P, t)
    walking = k < 0.77
    draw_person(P, bx, 1180, 0.8, BRAYDEN, mouth="grin", walk=lt * 9 if walking else None,
                bob=abs(math.sin(lt * 9)) * 10 if walking else 0, brow=0.7, arms="wave" if not walking else "down")
    xs = [-80, 300, 680, 1060, 1440]
    seated_row(P, xs, 1290, 0.66, KIDS, t, eyes="half", mouth="frown", look=[(clamp((bx - x) / 300, -1, 1), -0.5)
                                                                           for x in xs])
    xs2 = [110, 500, 890, 1280]
    seated_row(P, xs2, 1640, 0.92, KIDS[3:] + KIDS[:3], t, eyes="half", mouth="frown",
               look=[(clamp((bx - x) / 300, -1, 1), -0.8) for x in xs2], desk_w=330)


SHOTS = {name[2:]: fn for name, fn in globals().items() if name.startswith("s_") and callable(fn)}
