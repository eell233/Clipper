"""MUNCHIES LOOP - deterministic frame renderer (pycairo).
Usage: python render.py frame <t_or_frameidx> out.png | python render.py range a b out.mp4
"""
import math, os, sys, subprocess
import cairo
from gfx import *
from chars import *
import timeline as TL

FLOOR = 1180          # standing feet line (world y)
TINT_NIGHT = hx("#141a4a")


# =============================================================== shared helpers

def breath(t, amp=0.012, ph=0.0):
    return 1 + amp * per(t, 4.0, ph)          # 4 s divides 60 s -> loop-safe


def walkcyc(t, rate=2.0, amp=0.45, arm=0.5, bob=12):
    ph = t * rate
    s = math.sin(TAU * ph)
    return dict(legL=amp * s, legR=-amp * s, armL=0.15 + arm * max(0, -s) * .8 - arm * .2 * s,
                armR=0.15 + arm * max(0, s) * .8 + arm * .2 * s, bob=-abs(math.cos(TAU * ph)) * bob)


def mouth_of(spk, t, gain=1.0):
    a = TL.talk_amount(spk, t)
    if a <= 0:
        return 0.0
    return min(1.4, (a ** 0.85) * 1.05 * gain)


def talking(spk, t):
    return TL.is_talking(spk, t)


def pom_of(fn, t):
    """Secondary motion for Kev's pom-pom: lag behind head motion (pure function of t)."""
    a = fn(t)
    b = fn(t - 0.07)
    dx = (a["x"] + a.get("hx", 0)) - (b["x"] + b.get("hx", 0))
    dy = (a["y"] + a["bob"]) - (b["y"] + b["bob"])
    s = a["s"]
    px = clamp(-dx * 1.6 / s, -60, 60) + per(t, 1.0) * 3
    py = clamp(-dy * 1.2 / s, -40, 40)
    return (px, py)


def floor_wood(c, y0=1150, x0=-900, x1=2000, col=hx("#6e4632")):
    rect(c, x0, y0, x1 - x0, 1400, col, outline=False)
    for i in range(int((x1 - x0) / 110) + 1):
        x = x0 + i * 110
        sh = 0.92 + 0.12 * hash01(i, 3)
        poly(c, [(x, y0), (x + 110, y0), (x + 160, y0 + 1400), (x + 50, y0 + 1400)], shade(col, sh), lw=2.5, ok=.7)
    rect(c, x0, y0 - 14, x1 - x0, 22, shade(col, .7), outline=False)


def wall(c, col, x0=-900, x1=2000, y0=-400, y1=1150):
    for i in range(int((x1 - x0) / 180) + 1):
        for j in range(int((y1 - y0) / 220) + 1):
            x, y = x0 + i * 180, y0 + j * 220
            sh = 0.95 + 0.1 * hash01(i, j)
            poly(c, [(x, y), (x + 180, y), (x + 180, y + 220)], shade(col, sh), outline=False)
            poly(c, [(x, y), (x + 180, y + 220), (x, y + 220)], shade(col, sh * .96), outline=False)


def crystal_moon(c, x, y, r, t, glowa=0.35):
    glow(c, x, y, r * 2.2, (0.75, 0.88, 1.0), glowa)
    gem(c, x, y, r, [hx("#e8f6ff"), hx("#b9dcff"), hx("#8fbef5"), hx("#d3ecff"), hx("#a6cdf9")],
        rot=0.2 + 0.05 * per(t, 12.0), n=8)


def twinkle_stars(c, t, n=24, region=(0, 240, 1080, 1000), seed=5):
    x0, y0, x1, y1 = region
    for i in range(n):
        x = x0 + hash01(i, seed) * (x1 - x0)
        y = y0 + hash01(i, seed + 1) * (y1 - y0)
        a = 0.5 + 0.5 * per(t, [2.0, 3.0, 4.0, 5.0, 6.0][i % 5], hash01(i, 9))
        sparkle(c, x, y, 6 + 6 * hash01(i, 4), (1, 1, 0.9), alpha=a)


# =============================================================== LIVING ROOM

WRAPPERS = [("wrapper", 250, 1215, 0.3), ("wrapper2", 700, 1245, -0.4), ("wrapper", 520, 1290, 0.9),
            ("wrapper2", 120, 1300, 0.2), ("chips", 830, 1210, 1.3)]


def room(c, t, light=0.0, fall=(0.0, 0.0), wrappers=1.0, couch_dy=0.0, couch_sq=1.0, lamp=0.0):
    wall(c, hx("#3b3f86"))
    # window with crystal moon
    rect(c, 40, 300, 280, 330, hx("#2a2350"), lw=6)
    c.save()
    c.rectangle(52, 312, 256, 306)
    c.clip()
    rect(c, 52, 312, 256, 306, hx("#141038"), outline=False)
    twinkle_stars(c, t, 8, (60, 320, 300, 600), 11)
    crystal_moon(c, 190, 430, 70, t)
    c.restore()
    rect(c, 172, 300, 16, 330, hx("#2a2350"), outline=False)
    rect(c, 40, 455, 280, 14, hx("#2a2350"), outline=False)
    # picture frames (fall on the growl)
    for k, (fx, fy, fw, fh, col) in enumerate([(470, 360, 150, 120, hx("#ffb84d")), (700, 330, 120, 160, hx("#7cf0c8"))]):
        f = fall[k]
        c.save()
        dy = ein(f) * (FLOOR - fy - fh + 20) if f < 1 else FLOOR - fy - fh + 20
        rot = (0.5 if k == 0 else -0.6) * eout(f * 1.4)
        c.translate(fx + fw / 2, fy + fh / 2 + dy)
        c.rotate(rot)
        rect(c, -fw / 2, -fh / 2, fw, fh, hx("#7a4a22"), lw=4)
        rect(c, -fw / 2 + 12, -fh / 2 + 12, fw - 24, fh - 24, col, lw=2)
        if k == 0:
            poly(c, [(-50, 30), (-10, -20), (20, 10), (50, -30), (50, 40), (-50, 40)], hx("#4caf50"), outline=False)
        else:
            block(c, -22, -30, 44, 44, hx("#ff5a36"), d=8)
        c.restore()
    floor_wood(c)
    # lamp
    lx = 960
    rect(c, lx - 6, 760, 12, 420, hx("#2b2b38"), outline=False)
    poly(c, [(lx - 70, 660), (lx + 70, 660), (lx + 46, 770), (lx - 46, 770)] if False else
         [(lx - 46, 660), (lx + 46, 660), (lx + 72, 770), (lx - 72, 770)], hx("#ffd98a"), lw=4)
    if lamp > 0:
        glow(c, lx, 760, 520, (1.0, 0.85, 0.5), 0.45 * lamp)
    # couch
    c.save()
    c.translate(500, 1130 + couch_dy)
    c.scale(1 / math.sqrt(couch_sq), couch_sq)
    cc = hx("#9b3b78")
    block(c, -360, -390, 720, 250, shade(cc, .9), d=30)         # back
    block(c, -400, -250, 90, 230, cc, d=26)                      # arms
    block(c, 310, -250, 90, 230, cc, d=26)
    block(c, -310, -150, 310, 80, shade(cc, 1.1), d=22)          # cushions
    block(c, 0, -150, 310, 80, shade(cc, 1.06), d=22)
    rect(c, -400, -72, 800, 60, shade(cc, .75), lw=3.5)
    for x in (-370, 350):
        rect(c, x, -12, 26, 24, hx("#3a2418"), outline=False)
    c.restore()
    # wrappers on the floor (the loop's resting state)
    if wrappers > 0:
        for kind, x, y, r in WRAPPERS:
            snack(c, kind, x, y, 0.9, r)


def sit_pose(kind, t, sleep=1.0):
    """Asleep on the couch: the exact pose of frame 0 (and of the last frame)."""
    b = breath(t, 0.014, 0.0 if kind == "kev" else 0.37)
    if kind == "kev":
        return P(x=355, y=1150, s=1.08, sit=True, sq=b, tilt=lerp(0, 0.22, sleep), hx=lerp(0, 6, sleep),
                 eyes="closed" if sleep > 0.5 else "droopy", lid=lerp(0.55, 0.95, sleep),
                 armL=lerp(0.15, 0.05, sleep), armR=lerp(0.15, 0.45, sleep), mouth=0.12 * sleep, mtype="o",
                 legL=0.06, legR=-0.04)
    return P(x=645, y=1150, s=1.08, sit=True, sq=b, tilt=lerp(0, -0.26, sleep), hx=lerp(0, -8, sleep),
             eyes="closed" if sleep > 0.5 else "droopy", lid=lerp(0.55, 0.95, sleep),
             armL=lerp(0.15, 0.5, sleep), armR=lerp(0.15, 0.9, sleep), mouth=0.18 * sleep, mtype="o",
             legL=-0.05, legR=0.08)


def zzz(c, t, amt):
    if amt <= 0:
        return
    for k, (x, y) in enumerate([(400, 620), (640, 600)]):
        for j in range(2):
            ph = ((t / 2.0) + j * .5 + k * .25) % 1          # period 2 s -> loop-safe
            chunky(c, "z", x + 40 * ph + per(t, 2.0, j * .3) * 10, y - 150 * ph, 46 + 30 * ph,
                   (0.8, 0.85, 1), alpha=amt * (1 - ph) * min(1, ph * 4), rot=-0.2)


def dust_motes(c, t, amt=1.0):
    for i in range(14):
        x = 80 + hash01(i, 21) * 900
        y = 300 + ((hash01(i, 22) * 900 + t * 15 * (1 + i % 3)) % 900)   # 15*(1..3)*60 = multiple of 900
        a = 0.25 * amt * (0.6 + 0.4 * per(t, 3.0, hash01(i, 2)))
        rect(c, x, y, 5, 5, (0.9, 0.9, 1), outline=False, alpha=a)


# =============================================================== SCENE: HOOK (0 - 2.4)

def sc_hook(c, t):
    set_tint(TINT_NIGHT, 0.42, 0.86)
    launch = t - 0.08
    up = 0.0
    sq = 1.0
    if 0 < launch < 0.55:
        u = launch / 0.55
        up = -170 * math.sin(math.pi * u)
        sq = 1.06 if u < .5 else 1.0
    elif 0.55 <= launch < 0.8:
        u = (launch - .55) / .25
        sq = 1 - 0.14 * math.sin(math.pi * u)
    fall = (seg(t, 0.35, 0.80), seg(t, 0.48, 0.95))
    wake = seg(t, 0.86, 0.98)
    sh = (0, 0)
    if 0.06 < t < 1.1:
        sh = jitter(t, 26 * (1 - seg(t, 0.06, 1.1)) + 4, 1)
    # punch-in on the faces when the eyes snap open
    z = kf(t, [(0, 1.0), (0.86, 1.0), (1.0, 1.32), (1.55, 1.38), (1.75, 1.15)], eout)
    cy = kf(t, [(0, 900), (0.86, 900), (1.0, 800), (1.75, 860)], eout)
    c.save()
    camera(c, 495, cy, z, shake=sh)
    room(c, t, couch_dy=up, couch_sq=sq, fall=fall)
    # characters: asleep -> eyes snap to 3x -> spring off toward the fridge
    leave = seg(t, 1.95, 2.35)
    for kind in ("kev", "dom"):
        p = sit_pose(kind, t, 1.0 - wake)
        p["y"] += up * 1.15
        if wake > 0:
            p.update(eyes="shock", eye_s=1 + 2.0 * eback(seg(t, 0.86, 1.02)), mouth=1.3 * wake, mtype="talk",
                     tilt=p["tilt"] * (1 - wake), armL=lerp(.15, 2.4, eback(seg(t, .9, 1.05))),
                     armR=lerp(.15, 2.4, eback(seg(t, .9, 1.05))), sweat=seg(t, 1.1, 1.3), hx=0)
            p["bob"] = -40 * bump(t, 0.86, 1.2)
        if t > 1.6:
            crouch = bump(t, 1.6, 2.0)
            p["sq"] = 1 - 0.18 * crouch + 0.2 * leave
            p["x"] += 1100 * ein(leave)
            p["y"] -= 120 * bump(t, 1.95, 2.4)
            p["lean"] = 0.35 * leave
            p["eye_s"] = lerp(p["eye_s"], 1.0, seg(t, 1.6, 1.9))
            p["eyes"] = "shock" if t < 1.75 else "droopy"
            p["mouth"] = 0.3
            p["mtype"] = "grin" if t > 1.75 else "talk"
        if kind == "kev":
            p["pom"] = (-80 * ein(leave) + 20 * bump(t, 0.08, 0.6), 60 * bump(t, 0.08, 0.6) - 30 * bump(t, .86, 1.1))
            draw_kev(c, p, t)
        else:
            draw_dom(c, p, t)
    c.restore()
    set_tint()
    zzz(c, t, 1 - seg(t, 0.05, 0.2))
    hspeed_lines(c, t, seg(t, 1.95, 2.1))
    # GRRRMBLE slam
    if 0.1 < t < 2.0:
        u = seg(t, 0.1, 0.24)
        sc = lerp(3.2, 1.0, eback(u))
        jx, jy = jitter(t, 10 * (1 - seg(t, 0.1, 1.2)), 4)
        a = 1 - seg(t, 1.7, 2.0)
        chunky(c, "GRRRMBLE", 470 + jx, 470 + jy, 150, hx("#b6ff3b"), scale=sc, rot=-0.08, alpha=a,
               outline=hx("#3b0a57"))
        chunky(c, "!!", 470 + jx, 600 + jy, 120, hx("#ffe14d"), scale=sc * .9, rot=0.1, alpha=a,
               outline=hx("#3b0a57"))


# =============================================================== SCENE: FRIDGE (2.4 - 9.35)

def kitchen(c, t, door, light):
    wall(c, hx("#3b3f86"))
    # tiles backsplash
    for i in range(12):
        for j in range(3):
            rect(c, -200 + i * 110, 820 + j * 110, 108, 108, shade(hx("#5a64b8"), .95 + .1 * hash01(i, j)), lw=2)
    floor_wood(c, col=hx("#5e6aa8"))
    # counter on the left
    block(c, -320, 900, 420, 280, hx("#c96b3c"), d=24)
    rect(c, -330, 880, 440, 30, hx("#e9e3d6"), lw=3)
    # fridge
    fx, fy, fw, fh = 560, 520, 290, 660
    fc = hx("#e8eef7")
    block(c, fx, fy, fw, fh, fc, d=36)
    # interior (visible when open)
    if door > 0:
        rect(c, fx + 10, fy + 190, fw - 20, fh - 200, hx("#dff6ff"), lw=3)
        glow(c, fx + fw / 2, fy + 420, 360, (0.75, 0.95, 1.0), 0.6 * light)
        for k in range(3):
            rect(c, fx + 18, fy + 300 + k * 130, fw - 36, 10, hx("#a9c4d8"), outline=False)
        # one lonely crumb cube
        block(c, fx + fw / 2 - 10, fy + 410, 20, 20, hx("#d9a066"), d=5, facet=False)
    # freezer door
    block(c, fx + 6, fy + 8, fw - 12, 170, shade(fc, 1.02), d=0, top=False, side=False)
    rect(c, fx + fw - 40, fy + 60, 14, 80, hx("#9aa7b8"), outline=False)
    # main door: hinged on the right edge, swings toward the viewer
    if door < 1:
        dw = (fw - 12) * (1 - door)
        if dw > 4:
            block(c, fx + 6 + (fw - 12) - dw, fy + 186, dw, fh - 194, fc, d=0, top=False, side=False)
            rect(c, fx + 6 + (fw - 12) - dw + 20, fy + 260, 14, 120, hx("#9aa7b8"), outline=False)
    if door > 0:
        ow = 200 * door
        poly(c, [(fx + fw - 6, fy + 186), (fx + fw - 6 + ow, fy + 150), (fx + fw - 6 + ow, fy + fh + 40),
                 (fx + fw - 6, fy + fh - 8)], shade(fc, .92), lw=4)
        for k in range(3):
            rect(c, fx + fw + ow * .15, fy + 300 + k * 120, ow * .7, 10, hx("#c9d6e6"), outline=False)
    # fridge magnets
    for k, col in enumerate([hx("#ff5a36"), hx("#ffe14d"), hx("#4cd964")]):
        block(c, fx + 30 + k * 40, fy + 40 + (k % 2) * 30, 24, 24, col, d=5, facet=False)


def possum_bubble(c, x, y, a, t):
    if a <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(a, a)
    for k, (dx, dy, r) in enumerate([(-150, 200, 12), (-120, 160, 20)]):
        gem(c, dx, dy, r, [(1, 1, 1), hx("#e6e6ff")], n=6)
    gem(c, 0, 0, 170, [(1, 1, 1), hx("#eef0ff"), hx("#e2e6ff")], n=9)
    # possum in a tuxedo
    c.translate(0, 90)
    c.scale(0.55, 0.55)
    block(c, -70, -230, 140, 180, hx("#1b1b26"), d=16)                  # tux
    poly(c, [(-26, -230), (26, -230), (0, -120)], (1, 1, 1), lw=3)
    poly(c, [(-24, -222), (0, -206), (24, -222), (24, -194), (0, -208), (-24, -194)], hx("#e02424"), lw=2)
    block(c, -60, -360, 120, 120, hx("#b9b5c4"), d=14)                  # head
    poly(c, [(60, -320), (120, -300), (60, -270)], hx("#d9d5e2"), lw=3)  # snout
    rect(c, 112, -306, 14, 12, hx("#ff8fb1"), outline=False)
    rect(c, 0, -330, 14, 14, hx("#111111"), outline=False)
    poly(c, [(-50, -360), (-30, -400), (-14, -360)], hx("#ffb3c8"), lw=3)
    poly(c, [(10, -360), (30, -400), (46, -360)], hx("#ffb3c8"), lw=3)
    rect(c, -44, -40, 26, 50, hx("#1b1b26"), outline=False)
    rect(c, 18, -40, 26, 50, hx("#1b1b26"), outline=False)
    c.restore()


def quest_banner(c, t, t0):
    u = seg(t, t0, t0 + 0.2)
    if u <= 0 or t > t0 + 1.3:
        return
    a = 1 - seg(t, t0 + 1.05, t0 + 1.3)
    sc = eback(u)
    c.save()
    c.translate(470, 380)
    c.scale(sc, sc)
    poly(c, [(-380, -70), (380, -70), (410, 0), (380, 70), (-380, 70), (-410, 0)], hx("#ffd23f"), lw=7, alpha=a)
    poly(c, [(-380, -70), (380, -70), (390, -40), (-390, -40)], hx("#fff1a0"), outline=False, alpha=a)
    gem(c, -320, 0, 46, [hx("#ff5a36"), hx("#ff8a5c")], n=8)
    c.restore()
    chunky(c, "!", 470 - 320 * sc, 380 + 30 * sc, 80, (1, 1, 1), scale=sc, alpha=a)
    chunky(c, "NEW QUEST: MUNCHIES", 500, 380 + 20 * sc, 58, hx("#3b0a57"), scale=sc, alpha=a,
           outline=(1, 1, 1), shadow=False)


def sc_fridge(c, t):
    lt = t - 2.4
    set_tint(TINT_NIGHT, 0.28, 0.92)
    door = eback(seg(t, 2.40, 2.62), 1.2)
    sh = jitter(t, 8, 2) if t < 2.6 else (0, 0)
    # camera: wide -> push Kev ("MID" punch) -> Dom close -> Kev SIDE QUEST punch
    if t < 5.05:
        cx = kf(t, [(2.4, 520), (4.9, 470)])
        cy = kf(t, [(2.4, 880), (4.9, 840)])
        z = kf(t, [(2.4, 1.0), (4.9, 1.12)]) + 0.14 * bump(t, 4.05, 4.6)
    elif t < 8.15:
        cx, cy = 430, 800
        z = 1.32 + 0.04 * (t - 5.05) + 0.18 * bump(t, 7.35, 8.1)
        sh = jitter(t, 7 * bump(t, 7.3, 8.0), 3)
    else:
        cx, cy = 360, 830
        z = 1.25 + 0.2 * eback(seg(t, 8.15, 8.3)) - 0.2
        sh = jitter(t, 10 * bump(t, 8.15, 8.7), 5)
    c.save()
    camera(c, cx, cy, z, shake=sh)
    kitchen(c, t, door, door)
    run = seg(t, 8.98, 9.3)

    def kev(tt):
        p = P(x=230, y=FLOOR, s=1.18, sq=breath(tt), lid=0.55)
        p["mouth"] = mouth_of("KEV", tt, 1.2)
        if tt < 2.6:
            p.update(armR=1.2, lean=-0.05)
        elif tt < 5.0:
            p.update(armR=lerp(0.3, 1.9, eback(seg(tt, 2.6, 2.8))), armL=0.2, brow=0.25, tilt=-0.05,
                     mtype="talk" if p["mouth"] > 0.02 else "frown")
        elif tt < 8.15:
            p.update(armL=0.1, armR=0.2, look=(0.6, 0), tilt=0.06, mtype="frown")
        else:
            pop = eback(seg(tt, 8.15, 8.28))
            p.update(armR=lerp(.2, 3.0, pop), armL=lerp(.2, 0.9, pop), legL=0.25 * pop, legR=0.25 * pop,
                     sq=1 + 0.06 * pop, mtype="talk", brow=-0.2, eyes="droopy")
            p["bob"] = -30 * pop
        if tt > 8.98:
            u = seg(tt, 8.98, 9.3)
            p["x"] += 1300 * ein(u)
            p["lean"] = 0.4 * seg(tt, 8.9, 9.0)
            p.update(walkcyc(tt, 6, .9, 1.2, 20))
        return p

    def dom(tt):
        p = P(x=420, y=FLOOR, s=1.18, sq=breath(tt, .012, .3), armR=0.3)
        p["mouth"] = mouth_of("DOM", tt, 1.15)
        if tt < 2.62:  # yanks the door
            p.update(armR=lerp(0.3, 2.0, bump(tt, 2.36, 2.7)), lean=0.12 * bump(tt, 2.36, 2.7))
        elif tt < 5.05:
            p.update(armR=0.3, look=(0.7, 0), tilt=0.05)
            if tt > 2.7:
                p.update(eyes="shock", eye_s=1 + 1.2 * bump(tt, 2.62, 3.4))
        else:
            hunger = seg(tt, 5.05, 5.3)
            p.update(armL=lerp(.2, 0.55, hunger), armR=lerp(.3, 0.55, hunger), sweat=hunger, tilt=-0.08,
                     brow=-0.3 * hunger, mtype="talk")
            if tt > 7.3:  # TUXEDO: eyes bulge
                p.update(eyes="shock", eye_s=1 + 1.6 * eback(seg(tt, 7.3, 7.45)), armL=2.6, armR=2.6)
            if tt > 8.15:
                p.update(eyes="droopy", eye_s=1, armL=0.4, armR=0.4, mtype="grin", mouth=0.2, look=(-0.6, 0))
        if tt > 9.0:
            u = seg(tt, 9.0, 9.33)
            p["x"] += 1300 * ein(u)
            p["lean"] = 0.4
            p.update(walkcyc(tt, 6, .9, 1.2, 20))
        return p

    # dust outlines left behind by the sprint
    for fn, drawer in ((kev, draw_kev), (dom, draw_dom)):
        if t > 9.05:
            a = 1 - seg(t, 9.05, 9.35)
            g = fn(8.97)
            c.save()
            c.push_group()
            pk = dict(g)
            drawer(c, pk, 8.97)
            c.pop_group_to_source()
            c.paint_with_alpha(0.0)
            c.restore()
            # silhouette made of dust puffs
            for k in range(16):
                px = g["x"] + (hash01(k, 1) - .5) * 140
                py = g["y"] - hash01(k, 2) * 500
                puff(c, px + 30 * (1 - a), py - 20 * (1 - a), 26 + 14 * hash01(k, 3), hx("#d8c39a"), alpha=0.75 * a,
                     rot=k)
    pk = kev(t)
    pk["pom"] = pom_of(kev, t)
    draw_dom(c, dom(t), t)
    draw_kev(c, pk, t)
    # moth: out of the fridge, coughs, puts on pixel sunglasses
    if t > 3.2:
        u = seg(t, 3.2, 3.9)
        mx = lerp(705, 560, eout(u)) + 40 * math.sin(t * 3.0)
        my = lerp(880, 610, eout(u)) + 22 * math.sin(t * 5.0)
        if t > 5.0:
            mx, my = 600 + 30 * math.sin(t * 2), 600 + 20 * math.sin(t * 3)
        draw_moth(c, mx, my, 0.9, t, shades=eback(seg(t, 4.5, 4.75)), cough=(t * 2) % 1 if 3.85 < t < 4.4 else 0)
    c.restore()
    set_tint()
    possum_bubble(c, 650, 520, eback(seg(t, 6.45, 6.7)) * (1 - seg(t, 8.1, 8.3)), t)
    quest_banner(c, t, 8.2)
    speed_lines(c, t, 480, 860, seg(t, 8.95, 9.1) * (1 - seg(t, 9.25, 9.35)))
    if 2.42 < t < 3.0:
        chunky(c, "YANK!", 700, 420, 96, hx("#ffe14d"), scale=eback(seg(t, 2.42, 2.55)), rot=0.12,
               alpha=1 - seg(t, 2.8, 3.0))
    if 3.85 < t < 4.5:
        chunky(c, "*cough*", 420, 520, 54, (1, 1, 1), scale=eback(seg(t, 3.85, 3.95)), alpha=1 - seg(t, 4.3, 4.5))


# =============================================================== LIGHT / DARK FOREST

LIGHT_SKY = [hx("#ffc6e6"), hx("#ffe3c4"), hx("#fff3c9"), hx("#c9f3ff"), hx("#bfeccc")]
DARK_SKY = [hx("#0d0a24"), hx("#1d1450"), hx("#2a1d66"), hx("#18245a"), hx("#0e1a33")]


def forest_bg(c, t, D, scroll=0.0, eyes=0.0, jag=None):
    if jag is None:
        jag = D
    sky(c, [mix(a, b, D) for a, b in zip(LIGHT_SKY, DARK_SKY)], dy=0)
    if D > 0.3:
        twinkle_stars(c, t, 20, (0, 240, 1080, 800), 8)
    # far hills
    for k in range(3):
        col = mix([hx("#a6e3b8"), hx("#8fd6a8"), hx("#7cc79a")][k], [hx("#21184a"), hx("#1b1440"), hx("#151036")][k], D)
        off = (scroll * (0.2 + 0.15 * k)) % 400
        pts = [(-400 - off, 1300)]
        for i in range(9):
            pts.append((-400 - off + i * 240, 900 + 60 * k + 80 * hash01(i, k + 30)))
        pts.append((1800, 1300))
        poly(c, pts, col, outline=False)


def tree(c, x, y, s, D, jag, seed=0, t=0.0):
    leaf_l = mix(hx("#7ee08a"), hx("#3b2c7a"), D)
    leaf_d = mix(hx("#3fae63"), hx("#1d1648"), D)
    trunk = mix(hx("#9a6233"), hx("#2b1d3a"), D)
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rect(c, -18, -120, 36, 120, trunk, lw=3)
    sway = per(t, 3.0, hash01(seed, 1)) * 4
    for i, (w, h, yy) in enumerate([(240, 200, -100), (200, 180, -220), (150, 160, -330)]):
        sp = jag * (18 + 10 * i)
        apex = (sway * (i + 1), yy - h)
        Lp, Rp = (-w / 2, yy), (w / 2, yy)
        if jag > 0.05:
            ptsL = [Lp, (-w * .3 - sp, yy - h * .45), (-w * .2, yy - h * .4), apex]
            ptsR = [apex, (w * .2, yy - h * .4), (w * .3 + sp, yy - h * .45), Rp]
            poly(c, ptsL + [(0, yy)], leaf_l, lw=3)
            poly(c, [(0, yy)] + ptsR, leaf_d, lw=3)
        else:
            poly(c, [Lp, apex, (0, yy)], leaf_l, lw=3)
            poly(c, [(0, yy), apex, Rp], leaf_d, lw=3)
    c.restore()


def mushroom(c, x, y, s, D, squash=0.0):
    cap_l = mix(hx("#ff6fa8"), hx("#6b2a8f"), D)
    cap_d = mix(hx("#e0457f"), hx("#41195e"), D)
    stem = mix(hx("#fff1d6"), hx("#5a4c7a"), D)
    c.save()
    c.translate(x, y)
    c.scale(s * (1 + 0.25 * squash), s * (1 - 0.3 * squash))
    block(c, -40, -180, 80, 180, stem, d=12)
    pts = [(-170, -170), (-140, -260), (-70, -320), (0, -335), (70, -320), (140, -260), (170, -170)]
    for i in range(len(pts) - 1):
        poly(c, [pts[i], pts[i + 1], (0, -175)], cap_l if i % 2 == 0 else cap_d, lw=3.5)
    for sx, sy_ in [(-90, -250), (20, -300), (100, -230)]:
        rect(c, sx - 14, sy_ - 12, 28, 24, mix((1, 1, 1), hx("#c9a8ff"), D), outline=False)
    c.restore()


def glow_cubes(c, t, D, n=14, seed=40):
    col = mix(hx("#fff59a"), hx("#7ff3ff"), D)
    for i in range(n):
        x = 40 + hash01(i, seed) * 950
        y0 = 300 + hash01(i, seed + 1) * 900
        P_ = [3.0, 4.0, 5.0, 6.0][i % 4]
        y = y0 + per(t, P_, hash01(i, 5)) * 30
        r = 8 + 10 * hash01(i, 6)
        glow(c, x, y, r * 4, col, 0.35)
        c.save()
        c.translate(x, y)
        c.rotate(TAU * t / P_)
        rect(c, -r, -r, 2 * r, 2 * r, col, outline=False)
        rect(c, -r, -r, r, r, shade(col, 1.2), outline=False)
        c.restore()


def bush_eyes(c, t, amt, D):
    if amt <= 0:
        return
    for i, (x, y) in enumerate([(120, 1080), (840, 1040), (330, 1120), (680, 1100), (930, 1150)]):
        poly(c, [(x - 90, y + 60), (x - 70, y - 20), (x - 10, y - 50), (x + 60, y - 30), (x + 95, y + 60)],
             mix(hx("#4caf50"), hx("#1a1540"), D), lw=3)
        bl = (t / [2.0, 3.0, 2.5, 4.0, 1.5][i] + hash01(i, 7)) % 1
        open_ = 0.0 if bl < 0.06 else 1.0
        for side in (-1, 1):
            hh = 14 * open_ + 2
            glow(c, x + side * 18, y, 26, (1, 0.9, 0.2), 0.4 * amt)
            rect(c, x + side * 18 - 8, y - hh / 2, 16, hh, hx("#ffe14d"), outline=False, alpha=amt)


def crystal_plants(c, t, D, lit_x=-999):
    for i in range(7):
        x = 40 + i * 150 + 30 * hash01(i, 50)
        y = FLOOR + 30
        on = clamp(1 - abs(x - lit_x) / 260) if lit_x > -900 else 0
        col = mix(hx("#9ff0ff"), hx("#6a5acd"), D)
        if on > 0:
            glow(c, x, y - 40, 120, (0.7, 1, 1), 0.6 * on)
        for k in range(3):
            poly(c, [(x - 10 + k * 12, y), (x - 4 + k * 12, y - 50 - 25 * k % 2 - 20 * hash01(i, k)), (x + 4 + k * 12, y)],
                 shade(col, 1.0 + 0.5 * on), lw=2.5)


def ground(c, D):
    gcol = mix(hx("#8fdc7a"), hx("#1f1a45"), D)
    rect(c, -900, FLOOR - 10, 3000, 1500, gcol, outline=False)
    for i in range(30):
        x = -900 + i * 100
        poly(c, [(x, FLOOR - 10), (x + 100, FLOOR - 10), (x + 60, FLOOR + 80)], shade(gcol, 0.93 + 0.1 * hash01(i, 8)),
             outline=False)


def foreground(c, t, D):
    """Geometric rocks, flowers and a lower ridge so the bottom of the frame isn't empty."""
    for i, (x, y, s) in enumerate([(60, 1420, 1.3), (300, 1700, 0.9), (860, 1440, 1.1), (620, 1760, 1.4), (980, 1650, 0.8)]):
        rc = mix(hx("#b8c2d6"), hx("#3a3466"), D)
        pts = [(x - 90 * s, y), (x - 60 * s, y - 70 * s), (x + 10 * s, y - 95 * s), (x + 80 * s, y - 50 * s), (x + 95 * s, y)]
        poly(c, pts, rc, lw=3)
        poly(c, [pts[1], pts[2], (x, y - 20 * s)], shade(rc, 1.15), outline=False)
        poly(c, [pts[2], pts[3], pts[4], (x, y - 20 * s)], shade(rc, 0.82), outline=False)
    for i in range(16):
        x = 30 + hash01(i, 90) * 1000
        y = 1300 + hash01(i, 91) * 560
        col = mix([hx("#ff6fa8"), hx("#ffe14d"), hx("#7fd7ff"), hx("#ffffff")][i % 4], hx("#7ff3ff"), D)
        sw = 4 * per(t, 3.0, hash01(i, 92))
        rect(c, x - 3, y - 40, 6, 40, mix(hx("#3fae63"), hx("#2a2060"), D), outline=False)
        gem(c, x + sw, y - 46, 15, [col, shade(col, 0.8), shade(col, 1.15)], n=5, rot=hash01(i, 93))
    for i in range(22):
        x = hash01(i, 94) * 1080
        y = 1240 + hash01(i, 95) * 680
        gc = mix(hx("#5cc36a"), hx("#2b2463"), D)
        poly(c, [(x - 14, y), (x - 4, y - 34), (x, y), (x + 6, y - 44), (x + 14, y)], gc, outline=False)


def light_world(c, t, D=0.0, scroll=0.0, mush_sq=(0, 0), plants_x=-999, eyes=0.0, cubes=True):
    for i, (x, y, s) in enumerate([(-60, 1000, 1.2), (150, 980, 0.9), (420, 960, 1.1), (700, 990, 0.95), (960, 1000, 1.25)]):
        xx = ((x - scroll * 0.5) % 1400) - 200
        tree(c, xx, y, s, D, D, i, t)
    ground(c, D)
    crystal_plants(c, t, D, plants_x)
    foreground(c, t, D)


# =============================================================== SCENE: LIGHT FOREST (9.35 - 18.2)

def sc_light(c, t):
    set_tint()
    D = 0.0
    forest_bg(c, t, D)
    sh = (0, 0)
    if t < 10.3:          # shot A: run in + bounce off giant mushrooms
        cx = kf(t, [(9.35, 420), (10.3, 560)])
        z = 1.0
        cy = 880
    elif t < 11.5:        # shot B: unicorn slow-mo strut + wink
        cx = kf(t, [(10.3, 600), (11.5, 640)])
        z = kf(t, [(10.3, 1.0), (11.1, 1.0), (11.45, 1.4)], eout)
        cy = kf(t, [(10.3, 880), (11.1, 880), (11.45, 720)], eout)
    elif t < 14.62:       # shot C: two-shot + unicorn posing
        cx, cy = 500, 860
        z = 1.0 + 0.02 * (t - 11.5) + 0.08 * bump(t, 13.1, 13.8)
    elif t < 17.05:       # shot D: Dom points at the horn
        cx, cy = 520, 820
        z = 1.08 + 0.15 * eback(seg(t, 15.7, 15.9)) * (1 - seg(t, 16.8, 17.0))
    else:                 # shot E: offended huff, struts away
        cx, cy = 560, 870
        z = 1.05
        sh = jitter(t, 8 * bump(t, 17.05, 17.6), 6)
    c.save()
    camera(c, cx, cy, z, shake=sh)
    light_world(c, t, D, plants_x=kf(t, [(9.35, -100), (10.3, 900)], lambda u: u) if t < 10.3 else -999)
    # mushrooms
    sqa = bump(t, 9.62, 9.85) if t < 10.3 else 0
    sqb = bump(t, 10.07, 10.3) if t < 10.3 else 0
    if t < 10.3:
        mushroom(c, 330, FLOOR + 10, 1.0, D, sqa)
        mushroom(c, 720, FLOOR + 10, 0.9, D, sqb)
    else:
        mushroom(c, -60, FLOOR + 10, 1.1, D)
        mushroom(c, 1040, FLOOR + 10, 0.8, D)
    # unicorn
    if t >= 10.3:
        if t < 11.2:
            ux = lerp(1180, 720, seg(t, 10.3, 11.2))
            walk = t * 0.6   # slow-mo strut
        elif t < 17.35:
            ux, walk = 720, 0.0
        else:
            ux = 720 + 900 * ein(seg(t, 17.35, 18.2))
            walk = t * 2.2
        wink = 1.0 if 11.25 < t < 11.6 else 0.0
        off = seg(t, 16.4, 16.7)
        flip = 1 if t < 17.35 else -1
        draw_unicorn(c, ux, FLOOR + 5, 0.95, t, walk=walk, head=0.3 * bump(t, 11.1, 11.7) - 0.1 * off,
                     wink=wink, offended=off, flip=-1 if flip == 1 else 1, mane_wind=1.4,
                     cone=eback(seg(t, 15.75, 15.95)) * (1 - seg(t, 16.9, 17.05)),
                     huff=seg(t, 17.05, 17.9) if 17.05 < t < 17.9 else 0, trail=1.0)
        if 11.2 < t < 11.9:
            sparkle(c, ux - 220, FLOOR - 470, 50 * bump(t, 11.2, 11.9), (1, 1, .8))

    def kev(tt):
        p = P(x=200, y=FLOOR, s=1.12, sq=breath(tt))
        if tt < 10.3:
            p["x"] = lerp(-200, 520, seg(tt, 9.35, 10.3))
            p.update(walkcyc(tt, 4.5, .8, 1.0, 16))
            p["bob"] -= 230 * bump(tt, 9.5, 9.95)
            p["sq"] = 1 + 0.15 * bump(tt, 9.5, 9.95) - 0.15 * bump(tt, 9.95, 10.1)
        elif tt < 11.5:
            p.update(x=200, armL=0.2, armR=0.2, look=(0.8, 0), eyes="droopy", mouth=0.4, mtype="o")
        else:
            m = mouth_of("KEV", tt, 1.1)
            p.update(x=200, mouth=m, mtype="talk" if m > 0.02 else "grin", look=(0.8, 0))
            if 11.5 < tt < 14.6:  # framing gesture: "aura farming"
                p.update(armL=2.2 + 0.1 * per(tt, 1.0), armR=2.2 - 0.1 * per(tt, 1.0), brow=-0.15)
            if tt > 17.1:
                p.update(look=(0.8, -0.3), eyes="shock", eye_s=1 + 0.8 * bump(tt, 17.05, 17.8), mouth=0.6, mtype="o")
        return p

    def dom(tt):
        p = P(x=380, y=FLOOR, s=1.12, sq=breath(tt, .012, .3))
        if tt < 10.3:
            p["x"] = lerp(-420, 300, seg(tt, 9.35, 10.3))
            p.update(walkcyc(tt + .2, 4.5, .8, 1.0, 16))
            p["bob"] -= 230 * bump(tt, 9.95, 10.3)
            p["sq"] = 1 + 0.15 * bump(tt, 9.95, 10.25)
        else:
            m = mouth_of("DOM", tt, 1.15)
            p.update(x=380, mouth=m, mtype="talk" if m > 0.02 else "grin", look=(0.8, 0))
            if tt < 11.5:
                p.update(blush=0.6, mouth=0.5, mtype="o")
            if 14.62 < tt < 17.2:
                p.update(armR=2.0 + 0.15 * per(tt, 0.5), armL=0.5, lean=-0.05 + 0.04 * per(tt, 0.5))
            if tt > 17.1:
                p.update(eyes="shock", eye_s=1 + 0.8 * bump(tt, 17.05, 17.8), mouth=0.6, mtype="o")
        return p

    if t < 10.3 or t >= 11.5 or True:
        pk = kev(t)
        pk["pom"] = pom_of(kev, t)
        draw_dom(c, dom(t), t)
        draw_kev(c, pk, t)
    c.restore()
    glow_cubes(c, t, D)
    if 9.62 < t < 10.4:
        chunky(c, "BOING!", 360, 560, 90, hx("#ff6fa8"), scale=eback(seg(t, 9.65, 9.8)), rot=-0.15,
               alpha=1 - seg(t, 10.2, 10.4))
    if 11.2 < t < 11.95:
        chunky(c, "*wink*", 560, 420, 70, (1, 1, 1), scale=eback(seg(t, 11.25, 11.4)), alpha=1 - seg(t, 11.75, 11.95))
    if 15.75 < t < 16.9:
        chunky(c, "🍦?", 0, 0, 1, (1, 1, 1), alpha=0)  # (emoji not in font; scoop drawn on the horn instead)
    if 17.05 < t < 18.0:
        chunky(c, "HMPH!", 520, 430, 100, hx("#ff7ac8"), scale=eback(seg(t, 17.05, 17.2)), rot=0.1,
               alpha=1 - seg(t, 17.8, 18.0))


# =============================================================== SCENE: LIGHT WIZARD (18.2 - 32.9)

def cottage(c, t, door_open, D=0.0):
    wc = mix(hx("#ffd59e"), hx("#4a3a6a"), D)
    block(c, 260, 640, 480, 540, wc, d=40)
    for i in range(6):
        rect(c, 268, 660 + i * 86, 464, 6, shade(wc, .85), outline=False)
    roof = mix(hx("#e2553b"), hx("#3a1f55"), D)
    poly(c, [(220, 660), (500, 380), (780, 660)], roof, lw=4)
    poly(c, [(220, 660), (500, 380), (500, 660)], shade(roof, 1.2), outline=False)
    block(c, 620, 420, 70, 150, shade(roof, .8), d=12)
    for wx in (300, 600):
        rect(c, wx, 760, 100, 100, hx("#7ff3ff"), lw=5)
        rect(c, wx + 46, 760, 8, 100, shade(wc, .6), outline=False)
    # doorway
    rect(c, 430, 900, 140, 280, hx("#2a1840"), lw=5)
    if door_open < 1:
        rect(c, 430, 900, 140, 280, hx("#8a5a2b"), lw=5)
        rect(c, 540, 1030, 14, 14, hx("#ffd23f"), outline=False)


def sc_wizard(c, t):
    set_tint()
    flash_amt = 0.0
    D = 0.0
    if 27.4 < t < 28.6:
        D = 0.75 * (1 - seg(t, 27.9, 28.6))          # sky darkens with the lightning
    forest_bg(c, t, D)
    if 27.4 < t < 27.75:
        # lightning bolt
        bx = 820
        pts = [(bx, 240), (bx - 60, 520), (bx + 10, 520), (bx - 80, 860), (bx + 60, 480), (bx - 10, 480), (bx + 40, 240)]
        poly(c, pts, hx("#fffbd0"), lw=6, ok=.8)
        flash_amt = 0.85 * (1 - seg(t, 27.4, 27.75))
    sh = (0, 0)
    door_open = seg(t, 18.3, 18.35)
    # --- cameras
    if t < 18.95:
        cx, cy = 500, 860
        z = 1.0 + 0.12 * eback(seg(t, 18.3, 18.5))
        sh = jitter(t, 14 * bump(t, 18.3, 18.7), 9)
    elif t < 21.4:
        cx, cy, z = 470, 860, 1.0 + 0.02 * (t - 18.95)
    elif t < 24.34:
        cx, cy = 720, 560
        z = 1.75 + 0.15 * eback(seg(t, 21.45, 21.6)) * (1 - seg(t, 22.2, 22.5))
        sh = jitter(t, 14 * bump(t, 21.45, 22.2) + 4 * seg(t, 23.0, 24.3), 10)
    elif t < 28.2:
        cx = kf(t, [(24.34, 640), (28.2, 690)])
        cy = kf(t, [(24.34, 720), (28.2, 640)])
        z = kf(t, [(24.34, 1.2), (27.4, 1.5)]) + 0.2 * bump(t, 27.4, 28.0)
        sh = jitter(t, 22 * bump(t, 27.4, 28.0), 11)
    elif t < 31.5:
        cx, cy, z = 450, 860, 1.05 + 0.03 * (t - 28.2)
    elif t < 31.78:      # freeze-frame beat (handled by time remap) + tiny push
        cx, cy, z = 420, 820, 1.18
    else:
        cx, cy, z = 420, 800, 1.2
        sh = jitter(t, 16 * bump(t, 31.8, 32.5), 12)
    c.save()
    camera(c, cx, cy, z, shake=sh)
    light_world(c, t, D, cubes=False)
    cottage(c, t, door_open, D)
    # smoke + sparkles from the door burst
    if 18.3 < t < 19.6:
        u = seg(t, 18.3, 19.6)
        for k in range(10):
            a = k / 10 * TAU
            r = 60 + 260 * eout(u)
            puff(c, 500 + r * math.cos(a), 1020 + r * math.sin(a) * .6, 40 + 30 * u, (0.92, 0.92, 1), alpha=1 - u, rot=k)
        for k in range(8):
            a = k / 8 * TAU + .3
            r = 120 + 330 * eout(u)
            sparkle(c, 500 + r * math.cos(a), 960 + r * math.sin(a), 22 * (1 - u), (1, 1, .7))
    # flying door
    if 18.3 < t < 19.0:
        u = seg(t, 18.3, 19.0)
        c.save()
        c.translate(500 - 600 * u, 1040 - 300 * math.sin(math.pi * u))
        c.rotate(u * 9)
        rect(c, -70, -140, 140, 280, hx("#8a5a2b"), lw=5)
        c.restore()

    def wiz(tt):
        p = P(x=520, y=FLOOR, s=1.25, eyes="normal", sq=breath(tt, .01))
        if tt < 18.95:
            pose = eback(seg(tt, 18.32, 18.55))
            p.update(x=500, armL=lerp(0.2, 2.5, pose), armR=lerp(0.2, 2.7, pose), mouth=0.4 * pose, mtype="o",
                     sq=1 + 0.05 * pose, glowgem=pose)
        else:
            p["x"] = 760
            m = mouth_of("WIZ", tt, 1.2)
            p.update(mouth=m, mtype="talk" if m > 0.02 else "talk", armL=0.25, armR=0.35)
            if 21.4 <= tt < 24.34:      # UNC?! outrage
                o = eback(seg(tt, 21.42, 21.55))
                p.update(eyes="shock", eye_s=1 + 1.6 * o, brow=-0.45, browy=-14, steam=seg(tt, 21.5, 21.8),
                         armL=1.6 + .2 * per(tt, 0.25), armR=1.8, sq=1 + 0.04 * per(tt, 0.25),
                         twitch=(1.0 if (int(tt * 15) % 3 == 0 and tt > 23.0) else 0.0), lean=-0.06)
            elif 24.34 <= tt < 28.2:
                calm = seg(tt, 24.34, 24.75)
                p.update(eyes="closed" if tt < 24.7 else "normal", armL=lerp(1.6, 0.3, calm), armR=lerp(1.8, 1.0, calm),
                         lean=-0.08 * seg(tt, 24.8, 26.0), glowgem=seg(tt, 25.5, 27.4), brow=0.2, browy=6)
                if tt > 27.4:
                    p.update(eyes="shock", eye_s=1.8, beard_up=eback(seg(tt, 27.42, 27.55)), armR=2.6,
                             mouth=max(m, .4), steam=0)
            elif tt >= 28.2:
                p.update(beard_up=1 - eout(seg(tt, 29.2, 29.8)), armR=1.0, look=(-0.7, 0), brow=0.15)
                if 30.05 < tt < 31.5:
                    p.update(brow=-0.2, look=(-0.9, 0), eyes="normal")
        return p

    def kev(tt):
        p = P(x=230, y=FLOOR, s=1.12, sq=breath(tt), look=(0.8, 0))
        m = mouth_of("KEV", tt, 1.1)
        p.update(mouth=m, mtype="talk" if m > 0.02 else "grin")
        if tt < 18.95:
            p.update(eyes="shock", eye_s=1 + 1.2 * bump(tt, 18.3, 18.95), mouth=0.6, mtype="o")
        elif tt < 21.4:
            p.update(armR=2.6 + 0.35 * per(tt, 0.5), armL=0.2)   # "Yo UNC" wave
        elif tt < 28.2:
            p.update(sweat=seg(tt, 21.6, 22.0), lean=-0.05, look=(0.8, -0.2))
            if tt > 27.4:
                p.update(eyes="shock", eye_s=2.2, armL=2.4, armR=2.4, mouth=0.9, mtype="o")
        elif tt < 30.05:
            p.update(look=(0.6, 0))
        elif tt < 31.8:            # whisper to Dom
            p.update(x=250, hx=14, tilt=0.18, armR=2.3, look=(0.9, 0), lean=0.08)
        else:                      # I HEARD THAT -> eyes 3x
            p.update(eyes="shock", eye_s=1 + 2.0 * eback(seg(tt, 31.8, 31.95)), sweat=1, mouth=0.9, mtype="o",
                     lean=-0.15, armL=1.2, armR=1.2)
        return p

    def dom(tt):
        p = P(x=400, y=FLOOR, s=1.12, sq=breath(tt, .012, .3), look=(0.8, 0))
        m = mouth_of("DOM", tt, 1.1)
        p.update(mouth=m, mtype="talk" if m > 0.02 else "grin")
        if tt < 18.95:
            p.update(eyes="shock", eye_s=1 + 1.2 * bump(tt, 18.3, 18.95), mouth=0.6, mtype="o")
        if 27.4 < tt < 28.2:
            p.update(eyes="shock", eye_s=2.2, armL=2.4, armR=2.4, mouth=0.9, mtype="o")
        if 28.2 <= tt < 30.05:     # thumbs up + nod
            p.update(armR=2.2, tilt=0.06 * per(tt, 0.5), look=(0.6, 0))
        if 30.05 <= tt < 31.8:
            p.update(look=(-0.8, 0), mtype="grin", mouth=0.2)
        if tt >= 31.8:
            p.update(eyes="shock", eye_s=2.0, mouth=0.8, mtype="o", sweat=1)
        return p

    pk = kev(t)
    pk["pom"] = pom_of(kev, t)
    pw = wiz(t)
    if t >= 31.8:
        # the wizard ZOOMS in, inches from Kev's face
        u = eout(seg(t, 31.78, 31.95))
        pw.update(x=lerp(760, 430, u), y=lerp(FLOOR, FLOOR + 520, u), s=lerp(1.25, 2.6, u), lean=-0.1,
                  eyes="shock", eye_s=1.4, brow=-0.5, mouth=max(pw["mouth"], 0.3), steam=1)
        draw_dom(c, dom(t), t)
        draw_kev(c, pk, t)
        draw_wizard(c, pw, t)
    else:
        lagw = (wiz(t)["x"] - wiz(t - 0.1)["x"], 0)
        if t < 18.95:
            draw_dom(c, dom(t), t)
            draw_kev(c, pk, t)
            draw_wizard(c, pw, t, lagw)
        else:
            draw_wizard(c, pw, t, lagw)
            draw_dom(c, dom(t), t)
            draw_kev(c, pk, t)
    c.restore()
    if 31.8 < t < 32.5:
        speed_lines(c, t, 430, 760, 1 - seg(t, 32.1, 32.5))
    if 18.3 < t < 19.0:
        speed_lines(c, t, 500, 900, 1 - seg(t, 18.5, 19.0), col=(1, 1, .8))
    flash(c, flash_amt)


# =============================================================== SCENE: DARK FOREST (32.9 - 42.55)

def sc_dark(c, t):
    set_tint()
    D = eio(seg(t, 32.9, 34.2))
    forest_bg(c, t, D)
    sh = (0, 0)
    if t < 38.6:
        cx = kf(t, [(32.9, 480), (37.6, 560)])
        cy = 880
        z = kf(t, [(32.9, 1.0), (37.6, 1.15)])
    elif t < 40.0:
        cx, cy, z = 520, 760, 1.25
        sh = jitter(t, 26 * (1 - seg(t, 38.6, 40.0)), 13)
    else:
        cx, cy, z = 500, 820, 1.18
    if 37.9 < t < 38.6:
        cx, cy = kf(t, [(37.9, 560), (38.1, 300)], eout), kf(t, [(37.9, 880), (38.1, 560)], eout)
        z = kf(t, [(37.9, 1.15), (38.1, 1.6)], eout)
    c.save()
    camera(c, cx, cy, z, shake=sh)
    for i, (x, y, s) in enumerate([(-60, 1000, 1.2), (150, 980, 0.9), (420, 960, 1.1), (700, 990, 0.95), (960, 1000, 1.25)]):
        tree(c, x, y, s, D, D, i, t)
    # owl on a branch (upper left)
    rect(c, 140, 610, 300, 22, mix(hx("#9a6233"), hx("#2b1d3a"), D), lw=3)
    draw_owl(c, 300, 612, 0.9, eback(seg(t, 37.9, 38.05)), t)
    ground(c, D)
    bush_eyes(c, t, seg(t, 33.6, 34.4), D)
    crystal_plants(c, t, D)
    foreground(c, t, D)

    def kev(tt):
        base = kf(tt, [(32.9, 120), (38.5, 460)], lambda u: u)
        p = P(x=base, y=FLOOR, s=1.12, sq=breath(tt))
        cw = walkcyc(tt, 1.2, .2, .1, 6)
        p.update(cw)
        p.update(look=(0.7, -0.1), sweat=seg(tt, 34.0, 34.5), armR=0.9, lean=-0.05,
                 hx=3 * per(tt, 0.1))   # knees knocking shiver
        m = mouth_of("KEV", tt, 1.0)
        p.update(mouth=m, mtype="talk" if m > 0.02 else "frown")
        if 38.6 <= tt < 40.0:     # leap into each other's arms
            j = bump(tt, 38.6, 40.0)
            p.update(x=base + 50 * j, eyes="shock", eye_s=3.0, mouth=1.4, mtype="talk", armL=2.6, armR=1.8,
                     sweat=1, lean=0.15)
            p["bob"] = -150 * j
        elif tt >= 40.0:          # drop + act casual
            p.update(x=base - 40, eyes="narrow", look=(0.9, 0), armL=0.05, armR=0.05, sweat=0.5, lean=0, hx=0,
                     legL=0, legR=0, bob=0)
            p["mtype"] = "frown" if p["mouth"] < 0.02 else "talk"
        return p

    def dom(tt):
        base = kf(tt, [(32.9, 280), (38.5, 610)], lambda u: u)
        p = P(x=base, y=FLOOR, s=1.12, sq=breath(tt, .012, .3))
        p.update(walkcyc(tt + .3, 1.2, .2, .1, 6))
        p.update(armL=2.1, look=(-0.6, 0), sweat=seg(tt, 34.0, 34.5), hx=3 * per(tt, 0.1, .5), lean=-0.08)
        m = mouth_of("DOM", tt, 1.15)
        p.update(mouth=m, mtype="talk" if m > 0.02 else "frown")
        if 38.6 <= tt < 40.0:
            j = bump(tt, 38.6, 40.0)
            p.update(x=base - 70 * j, eyes="shock", eye_s=3.0, mouth=1.5, mtype="talk", armL=2.6, armR=2.4,
                     sweat=1, lean=-0.2, legL=0.4, legR=0.6)
            p["bob"] = -260 * j
        elif tt >= 40.0:
            p.update(x=base + 30, armL=0.6, armR=1.4, look=(-0.9, -0.3), eyes="droopy", sweat=1, lean=0.05, hx=0,
                     legL=0, legR=0, bob=0, tilt=-0.05)
        return p

    pk = kev(t)
    pk["pom"] = pom_of(kev, t)
    draw_kev(c, pk, t)
    draw_dom(c, dom(t), t)
    c.restore()
    if t < 34.2:
        glow_cubes(c, t, D, n=int(14 * (1 - D)) + 1)
    if 37.9 < t < 38.6:
        chunky(c, "HOOT.", 470, 470, 120, hx("#ffe14d"), scale=eback(seg(t, 37.92, 38.05)), rot=-0.06,
               alpha=1 - seg(t, 38.45, 38.6))
    if 38.6 < t < 40.0:
        jx, jy = jitter(t, 8, 21)
        chunky(c, "AAAAHH!!", 470 + jx, 430 + jy, 130, hx("#ff4d6d"), scale=eback(seg(t, 38.6, 38.75)),
               alpha=1 - seg(t, 39.8, 40.0))
    vignette(c, 0.55 * D)


# =============================================================== SCENE: CASTLE REVEAL (42.55 - 45.1)

def castle_build(c, x, y, s, t):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    st = hx("#3a3566")
    for tx, th in [(-260, 360), (190, 420)]:
        block(c, tx, -th, 110, th, shade(st, .9), d=20)
        for k in range(3):
            block(c, tx + k * 40 - 6, -th - 36, 26, 36, shade(st, .9), d=6, facet=False)
        poly(c, [(tx - 16, -th - 36), (tx + 126, -th - 36), (tx + 55, -th - 200)], hx("#5a2a7a"), lw=3.5)
        poly(c, [(tx - 16, -th - 36), (tx + 55, -th - 36), (tx + 55, -th - 200)], hx("#7a3aa0"), outline=False)
    block(c, -170, -300, 360, 300, st, d=28)
    for k in range(7):
        block(c, -170 + k * 54, -336, 34, 36, st, d=6, facet=False)
    rect(c, -40, -150, 80, 150, hx("#120a24"), lw=4)
    poly(c, [(-40, -150), (0, -190), (40, -150)], hx("#120a24"), outline=False)
    for wx, wy in [(-120, -240), (100, -240), (-225, -280), (225, -340), (-225, -180)]:
        f = 0.75 + 0.25 * per(t, 1.0, hash01(wx, wy))
        glow(c, wx, wy, 40, (1, 0.8, 0.3), 0.4 * f)
        rect(c, wx - 12, wy - 18, 24, 36, mix(hx("#ffb347"), hx("#ffe28a"), f), lw=2.5)
    c.restore()


def sc_castle(c, t):
    set_tint()
    sky(c, DARK_SKY)
    twinkle_stars(c, t, 30, (0, 240, 1080, 900), 14)
    z = kf(t, [(42.55, 1.0), (44.2, 1.12)])
    sh = (0, 0)
    if t >= 44.2:
        z = 1.0
    c.save()
    if t < 44.2:
        camera(c, 495, 880, z)
        crystal_moon(c, 520, 560, 210, t, 0.5)
        # blocky clouds
        for k in range(3):
            cxp = 100 + k * 380 + (t - 42.55) * 40
            for j in range(3):
                block(c, cxp + j * 70 - 100, 700 + k * 40 - (j % 2) * 30, 120, 50, hx("#3c3878"), d=10, facet=False)
        # hill
        poly(c, [(-300, 1400), (100, 1000), (380, 900), (700, 930), (1000, 1060), (1400, 1400)], hx("#1c1742"), lw=4)
        poly(c, [(100, 1000), (380, 900), (380, 1400), (-300, 1400)], hx("#251e57"), outline=False)
        castle_build(c, 520, 960, 0.95, t)
        # the two from behind, small in the foreground
        kb = P(x=300, y=1500, s=0.9, back=True, armL=0.1, armR=0.6)
        db = P(x=640, y=1500, s=0.9, back=True, armL=0.6, armR=0.1)
        kb["pom"] = (per(t, 1.0) * 4, 0)
        draw_kev(c, kb, t)
        draw_dom(c, db, t)
    else:
        # close two-shot GULP
        camera(c, 500, 760, 1.25, shake=jitter(t, 6 * bump(t, 44.3, 44.8), 31))
        sky(c, DARK_SKY) if False else None
        g = bump(t, 44.3, 44.75)
        kp = P(x=330, y=FLOOR, s=1.15, eyes="shock", eye_s=1.8, mouth=0.0, mtype="frown", sweat=1, look=(0.2, -0.6))
        dp = P(x=640, y=FLOOR, s=1.15, eyes="shock", eye_s=1.8, mouth=0.0, mtype="frown", sweat=1, look=(-0.2, -0.6))
        for p in (kp, dp):
            p["bob"] = 26 * g
            p["sq"] = 1 - 0.06 * g
        kp["pom"] = (0, -30 * g)
        draw_kev(c, kp, t)
        draw_dom(c, dp, t)
    c.restore()
    if t >= 44.3:
        chunky(c, "GULP.", 480, 430, 130, (1, 1, 1), scale=eback(seg(t, 44.3, 44.45)), rot=0.05,
               alpha=1 - seg(t, 44.95, 45.1))
    vignette(c, 0.5)


# =============================================================== SCENE: CASTLE SNEAK (45.1 - 55.4)

def hall(c, t, golden=0.0):
    wallc = hx("#2c2650")
    rect(c, -900, -400, 3000, 1600, wallc, outline=False)
    for j in range(9):
        for i in range(-6, 18):
            x = i * 140 + (70 if j % 2 else 0)
            y = 160 + j * 110
            rect(c, x, y, 136, 106, shade(wallc, 0.9 + 0.2 * hash01(i, j)), lw=2.5)
    for px in (-80, 520, 1120):
        block(c, px - 50, 160, 100, 1020, hx("#3d3670"), d=20)
        # torch
        f = per(t, 0.5, hash01(px, 1))
        glow(c, px, 520, 180, (1, 0.6, 0.2), 0.35 + 0.08 * f)
        rect(c, px - 8, 520, 16, 50, hx("#5b3a1e"), outline=False)
        poly(c, [(px - 18, 522), (px + 18, 522), (px + 4 * f, 470 - 10 * f)], hx("#ffb020"), outline=False)
        poly(c, [(px - 9, 522), (px + 9, 522), (px - 3 * f, 490 - 6 * f)], hx("#fff1a0"), outline=False)
    floor = hx("#211c3d")
    rect(c, -900, FLOOR - 10, 3000, 1500, floor, outline=False)
    for i in range(-6, 20):
        poly(c, [(i * 140, FLOOR - 10), (i * 140 + 140, FLOOR - 10), (i * 180 - 200, 2400)], shade(floor, 0.9 + .2 * hash01(i, 77)),
             outline=False)
    poly(c, [(300, FLOOR - 10), (700, FLOOR - 10), (900, 2400), (100, 2400)], hx("#8c1f3a"), outline=False)


def throne(c, x, y):
    gold = hx("#d9a62b")
    block(c, x - 160, y - 520, 320, 520, hx("#5a2a7a"), d=26)
    for k in range(4):
        poly(c, [(x - 160 + k * 80, y - 520), (x - 120 + k * 80, y - 600), (x - 80 + k * 80, y - 520)], gold, lw=3)
    block(c, x - 200, y - 240, 400, 100, hx("#6e3794"), d=20)
    block(c, x - 220, y - 300, 60, 300, gold, d=12)
    block(c, x + 160, y - 300, 60, 300, gold, d=12)


def snack_mountain(c, x, y, t, glow_a=1.0):
    glow(c, x, y - 250, 520, (1, 0.85, 0.35), 0.55 * glow_a)
    kinds = ["chips", "donut", "pizza", "cookie", "candy"]
    k = 0
    for row in range(5):
        n = 6 - row
        for i in range(n):
            sx = x + (i - (n - 1) / 2) * 92
            sy = y - 40 - row * 78
            snack(c, kinds[(k * 3 + row) % 5], sx, sy, 1.15, (hash01(k, 3) - .5) * 0.8)
            k += 1
    sparkle(c, x + 60 * per(t, 1.0), y - 440, 30, (1, 1, .8))


def tiptoe(tt, base, ph=0.0):
    s = math.sin(TAU * (tt * 1.6 + ph))
    return dict(liftL=max(0, s) * .9, liftR=max(0, -s) * .9, legL=0.12 * s, legR=-0.12 * s,
                armL=2.1 + 0.2 * s, armR=2.1 - 0.2 * s, bob=-28 * abs(s), lean=0.05 * s)


def sc_sneak(c, t):
    set_tint()
    sh = (0, 0)
    # shots: 45.1 tiptoe | 45.6-49.75 throne pass (snore) | 49.75-52.95 pantry | 52.95-53.6 CRINKLE freeze
    #        53.6-54.95 wizard rolls over | 54.95-55.4 relief
    if t < 45.6:
        cx, cy, z = kf(t, [(45.1, 380), (45.6, 470)]), 860, 1.05
    elif t < 49.75:
        cx, cy = kf(t, [(45.6, 520), (49.7, 600)]), 820
        z = 1.0 + 0.1 * bump(t, 47.0, 48.6)
    elif t < 52.95:
        cx, cy = 500, 840
        z = kf(t, [(49.75, 1.0), (50.6, 1.08), (52.9, 1.2)])
    elif t < 53.6:
        cx, cy, z = 480, 820, 1.25
        sh = jitter(t, 34 * (1 - seg(t, 52.95, 53.6)) + 6, 41)
    elif t < 54.95:
        cx, cy, z = 760, 780, 1.45
    else:
        cx, cy, z = 480, 840, 1.15
    c.save()
    camera(c, cx, cy, z, shake=sh)
    pantry = t >= 49.75
    hall(c, t)
    if not pantry:
        throne(c, 800, FLOOR)
    else:
        # pantry door + golden light + snack mountain
        open_ = eout(seg(t, 49.8, 50.6))
        rect(c, 360, 560, 300, 620, hx("#1a1230"), lw=5)
        if open_ > 0:
            for k in range(7):
                a = -0.9 + k * 0.3
                poly(c, [(510, 700), (510 + 1400 * math.sin(a - .06), 700 + 1400 * math.cos(a - .06)),
                         (510 + 1400 * math.sin(a + .06), 700 + 1400 * math.cos(a + .06))], hx("#ffe28a"), outline=False,
                     alpha=0.35 * open_)
            c.save()
            c.rectangle(360, 560, 300, 620)
            c.clip()
            rect(c, 360, 560, 300, 620, hx("#ffd36b"), outline=False)
            snack_mountain(c, 510, 1180, t, open_)
            c.restore()
        # door swings toward the viewer (hinge on the left)
        dw = 300 * (1 - open_)
        poly(c, [(360, 560), (360 + dw, 560 + 30 * open_), (360 + dw, 1180 - 30 * open_), (360, 1180)], hx("#7a4a22"), lw=5)
        rect(c, 360 + dw * 0.8, 860, 14, 14, hx("#ffd23f"), outline=False)
    # dark wizard on the throne (rolls over at 54.3)
    if not pantry or t >= 53.6:
        roll = eio(seg(t, 54.35, 54.8))
        snore_ph = seg(t, 47.05, 49.9)
        inhale = bump(t, 47.05, 48.2)
        dwx, dwy = (800, FLOOR - 140) if not pantry else (800, FLOOR - 140)
        if pantry:
            throne(c, 800, FLOOR)
        m = mouth_of("DWIZ", t, 1.0)
        dp = P(x=dwx, y=dwy, s=1.0, lean=-0.35 + 0.6 * roll, eyes="closed", mouth=max(m, 0.25 + 0.5 * inhale),
               mtype="o" if m < 0.05 else "talk", tilt=0.3 - 0.5 * roll + 0.05 * per(t, 2.0), armL=0.6, armR=0.3,
               sq=breath(t, 0.03))
        draw_dark_wizard(c, dp, t)
        # snore bubble
        bub = 0.6 + 0.4 * per(t, 2.0)
        gem(c, dwx - 60 + 40 * roll, dwy - 400, 26 * bub, [hx("#bfe6ff"), hx("#e6f6ff")], n=8)

    def kev(tt):
        p = P(x=200, y=FLOOR, s=1.1, sq=breath(tt))
        if tt < 45.6:
            p.update(tiptoe(tt, 0))
            p["x"] = lerp(60, 330, seg(tt, 45.1, 45.6))
        elif tt < 49.75:
            p.update(tiptoe(tt, 0))
            p["x"] = lerp(120, 420, seg(tt, 45.6, 49.7))
            if 45.6 < tt < 47.0:   # freeze + look at the sleep-talker
                p.update(liftL=0.9, liftR=0, look=(0.9, 0), eyes="shock", eye_s=1.3, bob=-26)
        elif tt < 52.95:
            p.update(x=260, armL=1.6, armR=1.6 + .1 * per(tt, .5), look=(0.5, -0.3), star_eyes=1.0, mouth=0.6,
                     mtype="o", lean=-0.05)
            if tt > 52.0:   # grab the chip bag
                p.update(armR=2.6, armL=2.2, mtype="grin", mouth=0.2)
        elif tt < 54.95:   # FROZEN stiff pose
            p.update(x=260, liftL=0.9, legL=0.7, armL=2.9, armR=1.6, eyes="shock", eye_s=3.0, mouth=0.9, mtype="o",
                     sweat=1, lean=-0.1)
        else:
            r = seg(tt, 54.95, 55.25)
            p.update(x=260, sq=1 - 0.1 * r, armL=0.1, armR=2.5, eyes="closed", mouth=0.4, mtype="o", sweat=1 - r,
                     tilt=0.1)
        return p

    def dom(tt):
        p = P(x=420, y=FLOOR, s=1.1, sq=breath(tt, .012, .3))
        if tt < 49.75:
            p.update(tiptoe(tt, 0, .5))
            p["x"] = (lerp(-120, 150, seg(tt, 45.1, 45.6)) if tt < 45.6 else lerp(-60, 250, seg(tt, 45.6, 49.7)))
            if 47.3 < tt < 49.7:   # pointing at the CHUD, smirking
                p.update(armR=1.7, armL=0.9, look=(0.9, 0), mtype="grin", mouth=0.2)
            if 45.6 < tt < 47.0:
                p.update(liftR=0.9, liftL=0, look=(0.9, 0), eyes="shock", eye_s=1.3, bob=-26)
        elif tt < 52.95:
            p.update(x=640, armL=1.8, armR=1.8, look=(-0.5, -0.3), star_eyes=1.0, mouth=0.4, mtype="o", sq=0.96,
                     lean=0.04)
        elif tt < 54.95:
            p.update(x=640, sq=0.85, armL=2.7, armR=2.7, eyes="shock", eye_s=3.0, mouth=0.0, mtype="frown",
                     legL=0.4, legR=0.4, sweat=1, hx=-10)
        else:
            r = seg(tt, 54.95, 55.25)
            p.update(x=640, sq=1 - 0.12 * r, armL=0.2, armR=0.2, eyes="closed", mouth=0.5, mtype="o", tilt=-0.1)
        m = mouth_of("DOM", tt, 0.9)
        if m > 0.02:
            p.update(mouth=m, mtype="talk")
        return p

    if not (53.6 <= t < 54.95):
        pk = kev(t)
        pp = pom_of(kev, t)
        # each snore exhale blows the pom-pom back
        blow = bump(t, 48.2, 49.9) if t < 49.75 else 0
        pk["pom"] = (pp[0] - 70 * blow + 10 * blow * per(t, 0.2), pp[1] - 20 * blow)
        draw_dom(c, dom(t), t)
        draw_kev(c, pk, t)
        if 52.0 < t < 54.95:
            snack(c, "chips", pk["x"] + 130, FLOOR - 560, 1.2, 0.2)
        if 48.2 < t < 49.75:   # snore wind lines
            for k in range(6):
                yy = 640 + k * 50
                ph = (t * 3 + k * .17) % 1
                rect(c, 700 - 600 * ph, yy, 120, 6, (0.85, 0.9, 1), outline=False, alpha=1 - ph)
    c.restore()
    if 45.6 < t < 49.75 and t > 47.05:
        chunky(c, "SNOOORRRK", 520, 420, 92, hx("#c79bff"), scale=eback(seg(t, 47.05, 47.2)) * (1 + 0.08 * bump(t, 48.2, 49.6)),
               rot=-0.05, alpha=1 - seg(t, 49.4, 49.75))
    if 49.8 < t < 51.6:
        chunky(c, "AHHHH~", 480, 400, 110, hx("#ffe28a"), scale=eback(seg(t, 50.15, 50.3)), alpha=1 - seg(t, 51.3, 51.6))
    if 52.95 < t < 53.7:
        u = seg(t, 52.95, 53.05)
        for k in range(3):   # echoes
            jx, jy = jitter(t, 16, 50 + k)
            chunky(c, "CRINKLE!!", 470 + jx, 470 + jy + k * 150, 128 - k * 24, hx("#ff3d3d") if k == 0 else hx("#ffd23f"),
                   scale=eback(u) * (1 + 0.12 * k), rot=0.06 * (k - 1), alpha=(1 - k * 0.3) * (1 - seg(t, 53.45, 53.7)))
    if 54.35 < t < 54.95:
        chunky(c, "*snort*", 600, 430, 80, hx("#c79bff"), scale=eback(seg(t, 54.35, 54.5)), alpha=1 - seg(t, 54.8, 54.95))
    if t > 54.95:
        chunky(c, "phew...", 470, 430, 90, (1, 1, 1), scale=eback(seg(t, 54.95, 55.1)))
    vignette(c, 0.6)


# =============================================================== SCENE: GETAWAY (55.4 - 57.3)

def sc_getaway(c, t):
    set_tint()
    D = 0.7
    scroll = (t - 55.4) * 2600
    forest_bg(c, t, D, scroll=scroll)
    sh = jitter(t, 6, 61)
    c.save()
    camera(c, 495, 880, 1.05, shake=sh)
    for i in range(7):
        x = ((i * 260 - scroll) % 1820) - 400
        tree(c, x, 1010, 1.0 + 0.3 * hash01(i, 3), D, 0.6, i, t)
    ground(c, D)
    piles = ["chips", "donut", "pizza", "cookie", "candy"]
    for who, x0, ph in (("kev", 300, 0), ("dom", 560, .3)):
        p = P(x=x0, y=FLOOR, s=1.08, lean=0.18)
        p.update(walkcyc(t + ph, 3.6, 1.0, 0.0, 26))
        p.update(armL=2.6, armR=2.6, mouth=0.3, mtype="grin", look=(0.9, 0))
        if who == "kev":
            p["pom"] = (-50 + 8 * per(t, 0.25), 0)
            draw_kev(c, p, t)
        else:
            draw_dom(c, p, t)
        # overloaded snack stack
        for k in range(5):
            snack(c, piles[(k + (who == "dom")) % 5], p["x"] + 20 * per(t, .5, k * .2), FLOOR - 620 + p["bob"] - k * 70,
                  1.0, 0.2 * per(t, .5, k * .3))
        # snacks bouncing off heads
        for k, tb in enumerate([55.9, 56.4] if who == "kev" else [56.1, 56.6]):
            if tb < t < tb + 0.7:
                u = seg(t, tb, tb + 0.7)
                snack(c, piles[k + 2], p["x"] - 300 * u, FLOOR - 960 - 260 * math.sin(math.pi * u) + 400 * u * u,
                      1.0, u * 8)
    c.restore()
    hspeed_lines(c, t, 1.0)


# =============================================================== SCENE: COUCH ENDING (57.3 - 60.0)

def sc_couch(c, t):
    # light: lamp on -> dims back to the night of frame 0
    light = 1 - eio(seg(t, 58.9, 59.8))
    set_tint(TINT_NIGHT, 0.42 * (1 - light) + 0.12 * light, lerp(0.86, 1.0, light))
    sleep = eio(seg(t, 58.6, 59.8))          # 1 == exact pose of frame 0
    z = kf(t, [(57.3, 1.12), (57.6, 1.08), (59.8, 1.0)])
    cy = kf(t, [(57.3, 860), (59.8, 900)])
    sh = jitter(t, 10 * bump(t, 57.3, 57.6), 71)
    if t >= 59.8:
        z, cy, sh = 1.0, 900, (0, 0)
    c.save()
    camera(c, 495, cy, z, shake=sh)
    # wrappers flutter down onto their resting spots (those of frame 0)
    room(c, t, light, wrappers=0.0, lamp=light * 0.9)
    flop = seg(t, 57.3, 57.55)
    for kind in ("kev", "dom"):
        p = sit_pose(kind, t, sleep)
        if flop < 1:
            p["bob"] = -260 * (1 - eout(flop))
            p["sq"] *= 1 - 0.12 * bump(t, 57.45, 57.65)
        spk = "KEV" if kind == "kev" else "DOM"
        m = mouth_of(spk, t, 0.9)
        if sleep < 0.5:
            # stuffing their faces: hands to mouths in turn
            eat = max(0, per(t, 0.5, 0 if kind == "kev" else .5))
            p.update(armR=lerp(0.2, 2.9, eat) * (1 - sleep * 2), mouth=max(m, 0.35 * eat), mtype="talk",
                     lid=lerp(0.55, 0.8, seg(t, 57.6, 58.6)))
        else:
            if m > 0.02:
                p.update(mouth=m, mtype="talk")
        if kind == "kev":
            p["pom"] = (0, 40 * bump(t, 57.3, 57.7))
            draw_kev(c, p, t)
            if sleep < 0.5:
                snack(c, "chips", p["x"] + 70, 790 - 40 * max(0, per(t, 0.5)), 0.8, 0.3)
        else:
            draw_dom(c, p, t)
            if sleep < 0.5:
                snack(c, "donut", p["x"] - 70, 800 - 40 * max(0, per(t, 0.5, .5)), 0.8, -0.2)
    # wrappers flutter to the floor
    for i, (kind, x, y, r) in enumerate(WRAPPERS):
        t0 = 58.0 + i * 0.22
        u = seg(t, t0, t0 + 1.0)
        if u <= 0:
            continue
        sx = 355 if i % 2 == 0 else 645
        fx = lerp(sx, x, u) + 40 * math.sin(u * 9 + i) * (1 - u)
        fy = lerp(820, y, ein(u) * 0.3 + u * 0.7)
        snack(c, kind, fx, fy, 0.9, lerp(r + 2.5, r, eout(u)) + 0.4 * math.sin(u * 12) * (1 - u))
    # crumbs
    if t < 58.9:
        for k in range(10):
            ph = ((t * 1.3 + k * .1) % 1)
            rect(c, 340 + (k % 2) * 300 + 30 * hash01(k, 2), 760 + 400 * ph, 7, 7, hx("#d9a066"), outline=False,
                 alpha=1 - ph)
    c.restore()
    set_tint()
    zzz(c, t, seg(t, 59.5, 59.9))


# =============================================================== captions

def captions(c, t):
    cur = None
    for v in TL.VOICES:
        if v["start"] - 0.02 <= t < v["end"] + 0.35:
            cur = v  # latest one wins
    if cur is None:
        return
    # don't linger once the next line starts
    words = TL.word_timings(cur)
    col = TL.SPEAKER_COLOR[cur["speaker"]]
    shout = cur["name"] in TL.SHOUTED
    base = 72
    layout = []
    maxw = 820
    x = 0
    row = 0
    rows = [[]]
    for wd, st in words:
        core = "".join(ch for ch in wd if ch.isalnum()).upper()
        big = core in TL.KEYWORDS
        size = base * (1.32 if big else 1.0)
        w = text_w(c, wd, size)
        if x + w > maxw and rows[-1]:
            rows.append([])
            x = 0
        rows[-1].append((wd, st, size, w, big))
        x += w + 22
    nrows = len(rows)
    y0 = 1405 - (nrows - 1) * 46
    # speaker tag
    tag = {"KEV": "KEV", "DOM": "DOM", "WIZ": "WIZARD", "DWIZ": "DARK WIZARD"}[cur["speaker"]]
    ta = seg(t, cur["start"] - 0.02, cur["start"] + 0.1)
    fade = 1 - seg(t, cur["end"] + 0.2, cur["end"] + 0.35)
    for v in TL.VOICES:  # hide as soon as another line begins
        if v is not cur and cur["start"] < v["start"] <= t:
            fade = 0
    fade = min(fade, 1 - seg(t, 59.7, 59.85))
    if fade <= 0:
        return
    chunky(c, tag, 470, y0 - 100, 40, col, scale=eback(ta), alpha=fade, ow=6)
    for r, items in enumerate(rows):
        tw = sum(i[3] for i in items) + 22 * (len(items) - 1)
        x = 470 - tw / 2
        y = y0 + r * 92
        for wd, st, size, w, big in items:
            u = seg(t, st - 0.03, st + 0.12)
            if u > 0:
                sc = eback(u, 2.4)
                jx, jy = (0, 0)
                if shout or big:
                    jx, jy = jitter(t, 4 if shout else 2, int(st * 100))
                cc = col if not big else mix(col, (1, 1, 0.55), 0.35)
                chunky(c, wd, x + w / 2 + jx, y + jy, size, cc, scale=sc, alpha=fade,
                       rot=(-0.04 if big else 0) * (1 if hash01(st) > .5 else -1))
            x += w + 22


# =============================================================== frame

SCENE_FN = {"hook": sc_hook, "fridge": sc_fridge, "light": sc_light, "wizard": sc_wizard, "dark": sc_dark,
            "castle": sc_castle, "sneak": sc_sneak, "getaway": sc_getaway, "couch": sc_couch}


def anim_time(t):
    for a, b in TL.FREEZE:
        if a <= t < b:
            return a
    return t


def render(t):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    c.set_antialias(cairo.ANTIALIAS_BEST)
    ta = anim_time(t)
    for name, a, b in TL.SCENES:
        if a <= ta < b or (name == "couch" and ta >= b):
            SCENE_FN[name](c, ta)
            break
    # freeze-frame treatment: desaturate-ish wash + frame lines
    for a, b in TL.FREEZE:
        if a <= t < b:
            c.set_source_rgba(0.1, 0.05, 0.2, 0.25)
            c.paint()
            chunky(c, "...", 470, 520, 120, (1, 1, 1), scale=eback(seg(t, a, a + 0.08)))
    set_tint()
    captions(c, t)
    return surf


def frame_bytes(t):
    s = render(t)
    s.flush()
    return bytes(s.get_data())


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "frame":
        f = float(sys.argv[2])
        t = f / TL.FPS if f.is_integer() and f > 60 else f
        render(t).write_to_png(sys.argv[3])
    elif mode == "range":
        a, b, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                               "-r", str(TL.FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                               "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "60", out], stdin=subprocess.PIPE)
        for i in range(a, b):
            ff.stdin.write(frame_bytes(i / TL.FPS))
        ff.stdin.close()
        ff.wait()
