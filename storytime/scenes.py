"""All shots of the storytime, in order. Each shot: (start, end, fn(c, t_local, T_global))."""
import math
from engine import (W, H, INK, clamp, lerp, ease_out, ease_in, ease_io, back_out, bounce_out, seg, wob,
                    rrect_pts, smooth, star_pts)
from characters import (draw_me, draw_chad, draw_girl, leaf, feather, flower_pot, phone, fries, pigeon,
                        squirrel, sparkle, heart, half_heart, impact_stars, tumbleweed)
import backgrounds as bg

G = bg.GROUND_Y
ME_HEAD = (26, -452)  # head centre in me's local coords


def put(c, x, y, s=1.0, sq=0.0, flip=False, rot=0.0):
    c.push(x, y, (-1 if flip else 1) * s * (1 + sq * 0.6), s * (1 - sq), rot)


def me(c, x, y, s=1.0, sq=0.0, rot=0.0, **pose):
    put(c, x, y, s, sq, rot=rot)
    draw_me(c, pose)
    c.pop()


def chad(c, x, y, s=1.0, sq=0.0, rot=-0.035, **pose):
    put(c, x, y, s, sq, rot=rot)
    draw_chad(c, pose)
    c.pop()


def girl(c, x, y, s=1.0, sq=0.0, rot=0.0, flip=False, **pose):
    put(c, x, y, s, sq, flip, rot)
    draw_girl(c, pose)
    c.pop()


def idle(t, f=1.1, a=0.025):
    return a * math.sin(t * 2 * math.pi * f)


def punch(t, t0, amt=0.12, dur=0.35):
    """camera zoom punch: quick in, settle."""
    if t < t0:
        return 0.0
    u = (t - t0) / dur
    return amt * math.exp(-u * 3.0) * (1 if u < 3 else 0)


def shake_at(t, t0, amp=18, dur=0.35):
    if t0 <= t < t0 + dur:
        return amp * (1 - (t - t0) / dur)
    return 0.0


def head_world(x, y, s=1.0):
    return x + ME_HEAD[0] * s, y + ME_HEAD[1] * s


# ------------------------------------------------------------------ 1. hook
def s_hook(c, t, T):
    land = 0.70
    z = 2.2 + punch(t, land, 0.18) + t * 0.03
    c.camera(z, 566, 1180, shake_at(t, land, 10, 0.25))
    bg.park(c)
    mx, my = 540, 1700
    hx, hy = head_world(mx, my)
    look = (0.1, -1.0) if 0.78 < t < 1.7 else (0.0, 0.1)
    sq = 0.07 * math.exp(-(t - land) * 8) if t > land else 0
    me(c, mx, my, 1.0, sq + idle(t, 0.8, 0.01), expr="meh", look=look, lid=0.5)
    if t < land:
        u = t / land
        lx = hx + 10 + 70 * math.sin(u * 3 * math.pi) * (1 - u)
        ly = lerp(820, hy - 104, ease_in(u) * 0.6 + u * 0.4)
        leaf(c, lx, ly, 0.6 * math.sin(u * 6), 1.0)
    else:
        leaf(c, hx + 12, hy - 104 * (1 - sq), 0.15, 1.0)


# ------------------------------------------------------------------ 2. montage
def s_phone(c, t, T):
    slip, hit = 0.62, 1.25
    c.camera(1.45 + t * 0.03, 560, 1180, shake_at(t, hit, 14, 0.3))
    bg.street(c, scroll=300)
    mx, my = 520, 1560
    hand_l = (80, -300)
    if t < slip:
        me(c, mx, my, 1.0, idle(t), expr="meh", look=(0.6, 0.8), rh=hand_l)
        phone(c, mx + 80, my - 330, 0.1, 0.9)
    else:
        u = seg(t, slip, hit)
        flail = (120 + 30 * math.sin(t * 30) * (1 - u), -340)
        me(c, mx, my, 1.0, idle(t), expr="meh" if t < hit + 0.1 else "sad", look=(0.6, 1.0), rh=flail)
        if t < hit:
            px = mx + 80 + 170 * u
            py = (my - 330) - 520 * u + 840 * u * u
            phone(c, px, py, 0.1 + u * 9, 0.9)
        else:
            phone(c, mx + 250, my - 14, 1.57, 0.9, cracked=True)
            if t < hit + 0.4:
                impact_stars(c, mx + 250, my - 40, t, 60)


def s_pigeon(c, t, T):
    grab = 0.6
    c.camera(1.35, 540, 1180, shake_at(t, grab, 6, 0.2))
    bg.park(c)
    bx, by = 520, 1580
    bg.bench(c, bx, by)
    mx, my = 470, 1585
    rh = (90, -250) if t < grab else (100 + 10 * math.sin(t * 20) * seg(t, grab, grab + .3), -240)
    me(c, mx, my, 1.0, idle(t), expr="meh" if t < grab + 0.2 else "sad", look=(0.8, -0.2) if t < grab else (-0.6, -0.8),
       sit=True, rh=rh)
    hand = (mx + 90, my - 250)
    if t < grab:
        fries(c, hand[0], hand[1] - 20, 0.0, 0.9)
        if t > 0.15:
            u = seg(t, 0.15, grab)
            pigeon(c, lerp(1250, hand[0] + 40, ease_out(u)), lerp(700, hand[1] - 60, ease_out(u)), 1.2,
                   flap=abs(math.sin(t * 25)), flip=True)
    else:
        fries(c, hand[0], hand[1] - 20, 0.0, 0.9, n=1)
        u = seg(t, grab, grab + 0.9)
        pigeon(c, lerp(hand[0] + 40, -250, ease_in(u)), lerp(hand[1] - 60, 500, u), 1.2,
               flap=abs(math.sin(t * 25)), flip=True, fries_in_beak=True)
        # a feather drifts down onto my head (running gag)
        hx, hy = head_world(mx, my)
        v = seg(t, grab, grab + 1.0)
        fx = lerp(hand[0], hx, v) + 40 * math.sin(v * 8) * (1 - v)
        fy = lerp(hand[1] - 60, hy - 100, v)
        feather(c, fx, fy, 0.4 * math.sin(v * 7) if v < 1 else 0.2, 0.9)


def s_door(c, t, T):
    c.camera(1.12, 540, 1110, shake_at(t, 3.25, 16, 0.3))
    open_ = 0.0
    if 2.1 <= t < 3.1:
        open_ = ease_out(seg(t, 2.1, 2.35))
    elif t >= 3.1:
        open_ = 1 - ease_in(seg(t, 3.1, 3.22))
    bg.storefront(c, open_)
    # me
    if t < 0.8:
        x = lerp(80, 330, t / 0.8)
        me(c, x, G, 1.0, abs(math.sin(t * 9)) * 0.03, expr="meh", walk=t * 9, look=(1, 0))
    elif t < 2.6:
        wave = 1.25 < t < 1.95
        if wave:
            a = math.sin(t * 22)
            me(c, 330, G, 1.0, idle(t), expr="meh", look=(1, -0.4), lh=(-140, -470 + a * 30),
               rh=(150, -470 - a * 30))
        else:
            me(c, 330, G, 1.0, idle(t), expr="shock" if t > 2.15 else "meh", look=(1, 0.3) if t > 2.1 else (0.9, -0.6))
    elif t < 3.25:
        u = seg(t, 2.6, 3.2)
        me(c, lerp(330, 540, u), G, 1.0, 0, expr="hope", walk=t * 9, look=(0.5, 0))
    else:
        sq = 0.2 * math.exp(-(t - 3.25) * 6)
        me(c, 540, G, 1.0, -sq, expr="dizzy")
        impact_stars(c, 566, G - 600, t, 90)
    # squirrel
    if 1.95 < t < 2.9:
        u = seg(t, 1.95, 2.2)
        sx = lerp(-100, 560, ease_out(u))
        sc = 0.9 if t < 2.4 else 0.9 * (1 - seg(t, 2.4, 2.9) * 0.5)
        squirrel(c, sx, G - 10 - (2.4 < t) * seg(t, 2.4, 2.9) * 40, sc, hop=abs(math.sin(t * 20)) * 20)


def s_universe(c, t, T):
    z = lerp(1.9, 0.9, ease_io(seg(t, 0.0, 1.0)))
    hit = 1.5
    c.camera(z, 540, lerp(1100, 1000, seg(t, 0, 1)), shake_at(t, hit, 18, 0.3))
    bg.street(c, scroll=900)
    me(c, 520, G, 0.85, idle(t, 0.6, 0.01), expr="meh", look=(0, 0), lid=0.55)
    px = 690
    if 0.85 < t < hit:
        u = seg(t, 0.85, hit)
        flower_pot(c, px, lerp(150, G - 30, u * u), u * 1.5, 0.9)
    elif t >= hit:
        flower_pot(c, px, G, 0, 1.0, broken=True)
        if t < hit + 0.5:
            impact_stars(c, px, G - 40, t, 80)


# ------------------------------------------------------------------ 3. café with Chad
def walk_pair(c, t, scroll, fistbump=None):
    ph = t * 8
    hop1 = abs(math.sin(ph)) * 0.03
    hop2 = abs(math.sin(ph * 0.8)) * 0.02
    lh = None
    rh = None
    if fistbump is not None:
        u = fistbump
        lh = (lerp(-104, -158, u), lerp(-182, -300, u))      # my left hand (towards Chad)
        rh = (lerp(200, 255, u), lerp(-420, -300, u))       # Chad's right hand (towards me)
    chad(c, 300, G, 0.92, hop2, walk=ph * 0.8, rh=rh, look=(0.6, 0), sparkle=0.0)
    me(c, 690, G, 0.92, hop1, expr="happy" if fistbump else "meh", walk=ph, lh=lh, look=(-0.6, -0.5) if fistbump else (0.6, 0))


def s_walk(c, t, T):
    c.camera(0.95, 540, 950)
    scroll = 1200 + t * 300
    bg.street(c, scroll=scroll)
    walk_pair(c, t, scroll)
    # height labels
    if t > 0.7:
        a = back_out(seg(t, 0.7, 0.95))
        c.push(130, 760, a, a)
        c.poly(rrect_pts(-80, -36, 80, 36, 14), (255, 240, 120), 5)
        c.text(0, 0, "6'4\"", 44, fill=INK, sw=0)
        c.pop()
    if t > 1.0:
        a = back_out(seg(t, 1.0, 1.25))
        c.push(930, 980, a, a)
        c.poly(rrect_pts(-120, -50, 120, 50, 14), (255, 240, 120), 5)
        c.text(0, -14, "5'6\"", 40, fill=INK, sw=0)
        c.text(0, 22, "(with hair)", 26, fill=INK, sw=0)
        c.pop()
    # leaf lands on me; another leaf swerves around Chad
    hx, hy = 690 + ME_HEAD[0] * 0.92, G + ME_HEAD[1] * 0.92
    u = seg(t, 1.0, 1.8)
    if t < 1.8:
        leaf(c, lerp(900, hx, u) + 30 * math.sin(u * 9), lerp(500, hy - 96, u), math.sin(u * 7) * 0.6, 0.8,
             col=(120, 190, 80))
    else:
        leaf(c, hx + 10, hy - 96, 0.2, 0.8, col=(120, 190, 80))
    v = seg(t, 0.2, 2.6)
    lx = lerp(150, 120, v) + (-160 * math.sin(v * math.pi) if 0.25 < v < 0.75 else 0) * 1.0
    leaf(c, 300 + (lx - 300) * 1.4, lerp(450, 1450, v), math.sin(v * 9) * 0.8, 0.8, col=(230, 160, 60))


def s_slowmo(c, t, T):
    z = 1.06 + t * 0.03
    c.camera(z, 540, 1010)
    bg.cafe_ext(c, mat=True)
    ph = t * 2.2
    chad(c, 540 + t * 18, G, 0.8, abs(math.sin(ph)) * 0.01, walk=ph, wind=1.0, sparkle=back_out(seg(t, 1.25, 1.5)),
         look=(-0.3, 0))
    # wind streaks + petals that never touch him
    for i in range(8):
        x = (i * 263 - t * 900) % 1500 - 200
        y = 700 + (i * 157) % 800
        c.line([(x, y), (x + 160, y - 6)], (255, 255, 255), 6, boil=0.5)
    for i in range(5):
        x = (i * 311 - t * 600) % 1400 - 150
        y = 760 + (i * 223) % 650
        if abs(x - 560) < 230:
            y += (230 - abs(x - 560)) * (-1 if y < 1100 else 1) * 0.0
        leaf(c, x, y, t * 3 + i, 0.6, col=(255, 150, 190))
    for i in range(4):
        a = t * 1.5 + i * 1.6
        sparkle(c, 560 + math.cos(a) * 260, 1050 + math.sin(a * 1.3) * 300, 0.6 + 0.3 * math.sin(t * 6 + i))


def s_trip(c, t, T):
    trip, land = 0.6, 0.82
    c.camera(1.08, 540, 1150, shake_at(t, land, 22, 0.35))
    flap = 0.0
    if trip <= t < trip + 0.5:
        flap = math.sin(seg(t, trip, trip + 0.5) * math.pi)
    bg.cafe_ext(c, mat=True, mat_flap=flap)
    if t < trip:
        x = lerp(60, 250, t / trip)
        me(c, x, G + 30, 1.0, abs(math.sin(t * 9)) * 0.03, expr="meh", walk=t * 9, look=(1, 0))
    else:
        u = seg(t, trip, land)
        rot = 1.5 * ease_in(u)
        x = 250 + 50 * u
        sq = 0.15 * math.exp(-(t - land) * 6) if t > land else 0
        me(c, x, G + 30, 1.0, sq, rot=rot, expr="shock" if t < land else "dizzy", walk=None, legs=True,
           lh=(-60, -420), rh=(160, -400))
        if t > land:
            impact_stars(c, x + 480, G - 30, t, 80)


def s_girl_walk(c, t, T):
    c.camera(1.12, 560, 1090)
    bg.cafe_int(c)
    chad(c, 210, G, 0.85, idle(t, 0.9, 0.01), sparkle=0.6 + 0.4 * math.sin(t * 6), look=(1, 0))
    me(c, 420, G, 1.0, idle(t), expr="meh", look=(1, 0))
    u = seg(t, 0.0, 1.4)
    x = lerp(1250, 790, ease_out(u))
    girl(c, x, G, 1.0, abs(math.sin(t * 8)) * 0.03 * (1 - u), walk=t * 8 if u < 1 else None, look=(-1, 0),
         flip=False)


def s_girl_look(c, t, T):
    c.camera(2.4 + t * 0.12, 540, 1150)
    bg.cafe_int(c)
    girl(c, 540, 1700, 1.0, 0, look=(0, 0.1), blink=0.45 < t < 0.55)


def s_me_shock(c, t, T):
    z = 2.0 + punch(t, 0.0, 0.25, 0.3)
    c.camera(z, 566, 1200, shake_at(t, 0, 8, 0.2))
    bg.cafe_int(c)
    me(c, 540, 1700, 1.0, 0, expr="shock", look=(0, 0), mouth_open=1)
    a = back_out(seg(t, 0.05, 0.25))
    c.push(720, 1080, a, a, 0.15)
    c.poly([(-14, -70), (14, -70), (8, 10), (-8, 10)], (255, 60, 60), 5)
    c.ellipse(0, 36, 12, 12, (255, 60, 60), 5)
    c.pop()


def s_hearts(c, t, T):
    c.camera(1.25 + t * 0.06, 560, 1150)
    bg.dreamy(c, t)
    me(c, 540, 1600, 1.15, idle(t, 0.5, 0.015), expr="hope", blush=1.0, look=(0.2, -0.2))
    for i in range(9):
        a = i * 0.7
        x = 540 + math.cos(a * 2.3) * 330
        y = 1350 - ((t * 120 + i * 140) % 900)
        heart(c, x, y, 0.8 + 0.25 * math.sin(t * 4 + i), rot=0.2 * math.sin(t * 2 + i))
    for i in range(6):
        sparkle(c, 540 + math.cos(i * 1.1 + t) * 380, 900 + math.sin(i * 1.7 + t) * 320, 0.5 + 0.4 * abs(math.sin(t * 5 + i)))


def s_hairfix(c, t, T):
    fix_t, flop_t = 0.4, 1.35
    z = 1.85 + punch(t, flop_t, 0.12)
    c.camera(z, 566, 1200)
    bg.dreamy(c, t + 2)
    if t < fix_t:
        hair, rh = 0.0, (lerp(112, 100, t / fix_t), lerp(-180, -560, ease_out(t / fix_t)))
    elif t < flop_t:
        hair = ease_out(seg(t, fix_t, fix_t + 0.15))
        rh = (lerp(100, 150, seg(t, fix_t, fix_t + .2)), lerp(-560, -200, ease_io(seg(t, fix_t + .2, .9))))
    else:
        hair = 1 - bounce_out(seg(t, flop_t, flop_t + 0.45))
        rh = None
    expr = "smug" if fix_t < t < flop_t + 0.15 else ("blank" if t >= flop_t + 0.15 else "hope")
    me(c, 540, 1700, 1.0, idle(t, 0.5, 0.01), expr=expr, hair=hair, rh=rh, blush=0.6, look=(0, 0))
    if fix_t < t < flop_t:
        sparkle(c, 640, 1150, 0.7 * back_out(seg(t, fix_t, fix_t + 0.2)))


# ------------------------------------------------------------------ 4. the twist
def s_twist(c, t, T):
    zt = 1.55  # "friend's number" -> zoom to me
    u = ease_out(seg(t, zt, zt + 0.25))
    c.camera(lerp(0.98, 1.6, u), lerp(540, 590, u), lerp(1020, 1120, u))
    bg.cafe_int(c)
    chad(c, 880, G, 0.82, idle(t, 0.9, 0.01), sparkle=0.5 + 0.5 * abs(math.sin(t * 5)), look=(-1, 0))
    me(c, 560, G, 1.0, idle(t), expr="hope" if t < zt else "shock", blush=1.0 if t < zt else 0.0,
       look=(-1, 0) if t < zt else (1, 0))
    point = ease_out(seg(t, 0.9, 1.15))
    girl(c, 230, G, 1.0, idle(t, 1, 0.01), look=(1, 0), rh=(lerp(92, 210, point), lerp(-270, -430, point)))


def s_shatter(c, t, T):
    crack = 0.15
    falls = (0.65, 1.05, 1.45)
    sq = 0
    for f in falls:
        if t >= f:
            sq = max(sq, 0.16 * math.exp(-(t - f) * 9))
    c.camera(1.5, 560, 1150, sum(shake_at(t, f, 10, 0.2) for f in falls))
    bg.flat_color(c, (176, 182, 200))
    mx, my = 540, 1620
    me(c, mx, my, 1.1, sq, expr="sad", look=(0, -1), lid=0.3)
    hx, hy = head_world(mx, my, 1.1)
    top = hy - 120 * (1 - sq)
    pieces = []
    for i, f in enumerate(falls):
        x0 = mx - 180 + i * 180
        y0 = 830 + (i % 2) * 60
        cr = clamp((t - crack) / 0.3)
        if t < f - 0.3:
            if cr <= 0:
                heart(c, x0, y0 + 8 * math.sin(t * 4 + i), 1.2)
            else:
                heart(c, x0, y0, 1.2, crack=cr * 0.6, col=(200, 70, 100))
        else:
            v = seg(t, f - 0.3, f)
            for side in (-1, 1):
                px = lerp(x0 + side * 14, hx + side * 30 - 20 + i * 20, v)
                py = lerp(y0, top - 20 - i * 18, v * v)
                rot = side * v * 0.8 + (i - 1) * 0.3
                half_heart(c, px, py, 1.2, side, rot, col=(200, 70, 100))
    for f in falls:
        if f <= t < f + 0.35:
            impact_stars(c, hx, top - 30, t, 100)


def s_cool(c, t, T):
    c.camera(1.7, 566, 1200)
    bg.flat_color(c, (176, 182, 200))
    tw = 1.0 if (int(t * 12) % 3 == 0 and t > 0.4) else 0.0
    me(c, 540, 1700, 1.0, idle(t, 0.5, 0.01), expr="blank", twitch=tw, rh=(150, -340 - 6 * math.sin(t * 3)))
    # thumbs up
    c.push(540 + 150, 1700 - 340 - 6 * math.sin(t * 3))
    c.limb([(0, -10), (0, -42)], (242, 208, 182), 10, 5)
    c.pop()


def s_shoot(c, t, T):
    z = 1.35 + punch(t, 0.15, 0.2) + t * 0.08
    c.camera(z, 560, 1170)
    bg.speed_lines(c, t, cy=1050)
    a = ease_out(seg(t, 0.1, 0.3))
    me(c, 540, 1620, 1.05, idle(t, 2, 0.02), expr="smug", lh=(lerp(-104, 150, a), lerp(-182, -330, a)),
       rh=(lerp(112, 210, a), lerp(-180, -340, a)), look=(0, 0))
    if t > 0.3:
        for i, (dx, dy) in enumerate(((240, -320), (300, -350))):
            sparkle(c, 540 + dx * 1.05, 1620 + dy * 1.05, 0.5 + 0.3 * abs(math.sin(t * 9 + i)), (255, 240, 120))


def s_joke1(c, t, T):
    c.camera(1.2, 560, 1100)
    bg.cafe_int(c)
    me(c, 350, G, 1.0, idle(t), rot=-0.1, expr="smug", lh=(-80, -230), rh=(150, -440 + 10 * math.sin(t * 4)),
       look=(1, 0))
    girl(c, 780, G, 1.0, 0, expr="flat", look=(-1, 0))


def s_joke2(c, t, T):
    c.camera(2.0 + t * 0.05, 580, 1210)
    bg.dreamy(c, t)
    me(c, 540, 1700, 1.0, idle(t, 0.5, 0.01), expr="wink", rh=(115, -480), look=(0, 0), blush=0.4)
    sparkle(c, 470, 1150, 0.6 + 0.2 * math.sin(t * 8))


def s_joke3(c, t, T):
    z = 3.1 + punch(t, 0.15, 0.3, 0.4)
    c.camera(z, 590, 1290, shake_at(t, 0.85, 6, 0.2))
    bg.dreamy(c, t + 3)
    me(c, 540, 1700, 1.0, 0, expr="happy", rh=(lerp(112, 120, seg(t, 0, .2)), lerp(-180, -420, ease_out(seg(t, 0, .2)))),
       look=(0, 0))


def s_silence(c, t, T):
    c.camera(1.12, 560, 1090)
    bg.cafe_int(c)
    me(c, 330, G, 1.0, 0, expr="smug", look=(1, 0), rh=(150, -440))
    girl(c, 790, G, 1.0, 0, expr="flat", look=(-1, 0), blink=1.4 < t < 1.5)
    # pigeon on the floor looks at me, then leaves
    fly = 1.65
    if t < fly:
        pigeon(c, 570, G - 10, 0.8, flip=t > 0.9)
    else:
        u = seg(t, fly, fly + 1.0)
        pigeon(c, lerp(570, 1250, u), lerp(G - 10, 500, u), 0.8, flap=abs(math.sin(t * 25)))
    # tumbleweed rolls through
    u = seg(t, 0.1, 2.9)
    tumbleweed(c, lerp(-150, 1250, u), G + 20 - abs(math.sin(u * 14)) * 50, u * 14, 0.9)
    for i in range(2):
        if int(t * 4 + i) % 2 == 0:
            c.text(160 + i * 760, 1660 - i * 40, "chirp", 34, fill=(255, 255, 255), sw=5)


# ------------------------------------------------------------------ 5. ending
def s_number(c, t, T):
    c.camera(1.18, 640, 1110)
    bg.cafe_int(c)
    chad(c, 960, G, 0.85, idle(t, 0.9, 0.01), sparkle=0.4, look=(-1, 0))
    girl(c, 420, G, 1.1, idle(t, 1, 0.01), expr="awkward", phone=True,
         rh=(lerp(92, 190, ease_out(seg(t, 0.1, 0.4))), lerp(-270, -400, ease_out(seg(t, 0.1, 0.4)))), look=(1, 0))


def s_chad_line(c, t, T):
    z = 1.04 + t * 0.03
    c.camera(z, 540, 1000)
    bg.cafe_int(c)
    girl(c, 1010, G, 0.95, 0, expr="awkward", look=(-1, 0))
    mx = 360
    cx = 610
    sx = 0.9
    shoulder = (mx + 92, G - 316)
    lh = ((shoulder[0] - cx) / sx, (shoulder[1] - G) / sx)
    chad(c, cx, G, sx, idle(t, 0.9, 0.01), lh=lh, sparkle=back_out(seg(t, 0.15, 0.4)), look=(1, 0))
    me(c, mx, G, 1.0, idle(t), expr="hope", look=(1, -1), blush=0.7, tear=seg(t, 2.4, 3.4),
       lid=0.0)


def s_subface(c, t, T):
    c.camera(2.0 + t * 0.05, 566, 1200)
    c.img.paste(bg.radial_bg((255, 240, 170), (255, 190, 90), "warm"))
    me(c, 540, 1700, 1.0, idle(t, 1.5, 0.02), expr="happy", look=(0, 0), tear=(t * 0.8) % 1, blush=0.3)
    for i in range(5):
        sparkle(c, 566 + math.cos(i * 1.3 + t * 2) * 280, 1200 + math.sin(i * 1.9 + t * 2) * 260,
                0.4 + 0.3 * abs(math.sin(t * 6 + i)))


def s_bestfriend(c, t, T):
    c.camera(0.95, 540, 950)
    scroll = 3000 + t * 300
    bg.street(c, scroll=scroll)
    fb = ease_out(seg(t, 0.4, 0.7)) * (1 - ease_io(seg(t, 1.3, 1.6)))
    walk_pair(c, t, scroll, fistbump=fb)
    if 0.7 < t < 1.3:
        sparkle(c, 545, G - 300, 1.0 * back_out(seg(t, 0.7, 0.85)), (255, 240, 120))
    if t > 1.0:
        a = back_out(seg(t, 1.0, 1.2))
        c.push(870, 830, a, a, 0.2)
        c.poly(star_pts(0, 0, 120, 80, 12), (255, 80, 80), 6)
        c.text(0, 0, "10/10", 54, fill=(255, 255, 255), sw=6)
        c.pop()


def s_pot(c, t, T):
    hit = 2.65
    c.camera(0.98 + seg(t, hit, hit + 0.2) * 0.25, 540 + seg(t, hit, hit + .2) * 120, 960 + seg(t, hit, hit + .2) * 120,
             shake_at(t, hit, 26, 0.4))
    walking = t < hit
    tt = t if walking else hit
    scroll = 3700 + tt * 300
    bg.street(c, scroll=scroll)
    ph = tt * 8
    chad(c, 300, G, 0.92, abs(math.sin(ph * .8)) * 0.02 if walking else idle(t, .9, .01),
         walk=ph * 0.8 if walking else None, sparkle=0.6 if not walking else 0.0, look=(0.6, 0))
    mx = 690
    sq = 0.3 * math.exp(-(t - hit) * 5) if not walking else abs(math.sin(ph)) * 0.03
    me(c, mx, G, 0.92, sq, expr="meh" if walking else "dizzy", walk=ph if walking else None)
    hx, hy = head_world(mx, G, 0.92)
    if t < hit:
        u = seg(t, 1.5, hit)
        if t > 1.5:
            flower_pot(c, hx, lerp(-100, hy - 140, u * u), u * 2.0, 0.85)
    else:
        top = hy - 120 * (1 - sq) * 0.92
        flower_pot(c, hx + 6, top - 4, math.pi + 0.2, 0.85, flower=False)  # pot stuck on his head like a hat
        c.push(hx + 150, G - 10, 0.85, 0.85, 1.3)
        c.line([(0, 0), (0, -60)], (60, 140, 60), 7)
        for a in range(6):
            c.ellipse(math.cos(a) * 18, -74 + math.sin(a) * 18, 14, 14, (255, 120, 170), 4)
        c.pop()
        impact_stars(c, hx, top - 60, t, 110)
