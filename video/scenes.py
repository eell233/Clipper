"""Scenes, props and the master timeline for
"Why does Kai Cenat hate Diddy Bluds?" (parody, 60 s, seamless loop).

render_frame(ctx, t) draws the frame at time t (seconds, 0 <= t <= 60).
t = 60 renders exactly the same image as t = 0.
"""
import math
from engine import (W, H, clamp, lerp, seg, ease_in, ease_out, ease_in_out,
                    ease_out_back, ease_out_elastic, hash01, wobble, shake, hexc,
                    shade, mix, C, path, poly, outline, line, ngon, rect, lowpoly,
                    quad_limb, tri_background, text, Camera, cam_lerp)
from characters import KAI, SPEED, JYNX, JOE, BLUD, pose, blud_pose

TITLE = "I HATE DIDDY BLUDS!"
CAP_Y = 1690

# ------------------------------------------------------------------ timeline
# Voice clips (file in assets/voice/*.wav, start time, optional max length)
VOICE = [
    ("kai_hate", 0.25, None),
    ("kai_story", 4.30, None),
    ("kai_million", 10.30, None),
    ("kai_behind", 12.75, 1.45),
    ("blud_heyyy", 15.55, None),
    ("kai_scream", 17.45, 1.75),
    ("kai_hideme", 20.45, None),
    ("jynx_drink", 22.50, None),
    ("blud_heyyy", 24.55, 1.45),
    ("jynx_fridge", 26.00, None),
    ("blud_heyyy", 35.50, 1.5),
    ("joe_pattern", 40.40, None),
    ("kai_over", 51.15, None),
    ("blud_heyyy", 54.30, None),
    ("kai_scream", 56.92, 1.45),
]

# Sound effects: (name, time, gain)
SFX = [
    ("slam", 0.75, 0.5), ("whoosh", 3.95, 0.6), ("rewind", 9.15, 0.8),
    ("pop", 10.0, 0.5),
    ("ding", 12.0, 0.35), ("ding", 12.6, 0.35), ("ding", 13.1, 0.35), ("ding", 13.5, 0.35),
    ("sting", 15.35, 0.8), ("shatter", 17.55, 0.9), ("whoosh", 18.35, 0.9),
    ("whoosh", 20.1, 0.7), ("door", 24.0, 0.5), ("sting", 24.35, 0.8),
    ("slam", 27.15, 1.0), ("whoosh", 27.3, 0.6), ("glass", 27.8, 0.9), ("whoosh", 28.25, 0.8),
    ("bark3", 31.6, 0.9), ("kick", 33.0, 0.9), ("boing", 33.5, 0.8), ("boing", 34.0, 0.8),
    ("clang", 34.45, 0.8), ("thud", 34.9, 0.8), ("sting", 35.3, 0.8), ("bark2", 36.75, 0.9),
    ("whoosh", 37.4, 0.6), ("whoosh", 38.3, 0.9),
    ("pop", 40.55, 0.6), ("pop", 41.12, 0.6), ("pop", 41.84, 0.6), ("sting", 43.3, 0.6),
    ("whoosh", 46.3, 0.5), ("whoosh", 47.5, 0.5), ("whoosh", 48.7, 0.5),
    ("door", 50.05, 0.6), ("slam", 50.7, 0.7), ("sting", 54.1, 0.9),
    ("whoosh", 56.88, 0.9), ("slam", 57.55, 0.8), ("bark2", 57.75, 1.0),
    ("scratch", 58.45, 1.0), ("whoosh", 58.75, 0.8), ("pop", 59.2, 0.7),
]

# Captions: (start, end, text, color)
CAPTIONS = [
    (4.3, 5.4, "Chat, chat, chat!", "#ffffff"),
    (5.45, 7.0, "Lemme tell y'all what happened.", "#ffffff"),
    (7.1, 8.9, "Three days ago...", "#ffe14d"),
    (10.3, 12.7, "YO! WE 'BOUT TO HIT A MILLION, CHAT!", "#ffe14d"),
    (12.75, 14.3, "Chat... behind me?", "#ffffff"),
    (15.7, 17.4, "heyyy... what's good", "#9dff6a"),
    (17.5, 19.0, "NAH NAH NAH!", "#ff5a5a"),
    (20.45, 22.45, "BRO, HIDE ME!", "#ffe14d"),
    (22.5, 24.0, "Chill bro, I need a drink.", "#ffffff"),
    (24.6, 25.9, "heyyy...", "#9dff6a"),
    (26.05, 27.6, "WHY ARE YOU IN MY FRIDGE?!", "#ff5a5a"),
    (30.2, 31.5, "IRL stream. Outside. SAFE.", "#ffffff"),
    (31.6, 32.7, "ARF! ARF! ARF!", "#ffe14d"),
    (35.7, 36.7, "heyyy...", "#9dff6a"),
    (36.75, 37.5, "ARF ARF!!", "#ffe14d"),
    (38.4, 39.9, "NOPE.", "#ff5a5a"),
    (40.5, 41.1, "The room!", "#ffffff"),
    (41.1, 41.8, "The fridge!", "#ffffff"),
    (41.8, 42.7, "The bush!", "#ffffff"),
    (42.7, 43.3, "Guys...", "#ffffff"),
    (43.3, 45.1, "A pattern emerges!", "#ffe14d"),
    (45.15, 46.25, "...bro WHAT", "#ffffff"),
    (46.35, 49.95, "HE WAS THERE THE WHOLE TIME", "#ff5a5a"),
    (51.2, 53.4, "It's over... he's GONE!", "#ffffff"),
    (54.5, 56.8, "heyyy... what's good", "#9dff6a"),
    (56.95, 57.7, "AAAAHHH!", "#ff5a5a"),
    (57.75, 58.45, "ARF ARF!!", "#ffe14d"),
]


# ------------------------------------------------------------------- helpers
def talk(t, spans):
    """Mouth-open amount while t is inside any (start, end) speaking span."""
    for a, b in spans:
        if a <= t <= b:
            return 0.35 + 0.65 * abs(math.sin((t - a) * 17))
    return 0.0


def run_cycle(t, speed=14.0, amp=0.9):
    ph = math.sin(t * speed)
    return dict(leg_l=(0.15 + amp * max(ph, 0), amp * max(ph, 0) * 1.2),
                leg_r=(0.15 + amp * max(-ph, 0), amp * max(-ph, 0) * 1.2),
                arm_l=(0.5 + 0.9 * max(-ph, 0), 0.8), arm_r=(0.5 + 0.9 * max(ph, 0), 0.8))


def caption_layer(ctx, t):
    for a, b, s, col in CAPTIONS:
        if a <= t < b:
            k = seg(t, a, a + 0.18)
            sc = ease_out_back(k) if k < 1 else 1.0
            fade = 1 - seg(t, b - 0.1, b)
            text(ctx, s, W / 2, CAP_Y, 84, fill=col, stroke="#000000", sw=13,
                 max_w=980, scale=max(sc, 0.01), alpha=fade)


def parody_tag(ctx):
    ctx.save()
    poly(ctx, rect(24, 34, 404, 50), (0, 0, 0), 0.45)
    text(ctx, "PARODY - not real events", 226, 59, 30, fill="#ffffff", stroke=None,
         alpha=0.85)
    ctx.restore()


def flash(ctx, a, color="#ffffff"):
    if a > 0:
        poly(ctx, rect(0, 0, W, H), C(color), clamp(a))


def vignette(ctx, a, color=(0, 0, 0)):
    if a <= 0:
        return
    for i in range(6):
        k = i / 6
        ctx.set_source_rgba(color[0], color[1], color[2], a * 0.16)
        ctx.set_line_width(140 - i * 20)
        ctx.rectangle(-20 + k * 40, -20 + k * 40, W + 40 - k * 80, H + 40 - k * 80)
        ctx.stroke()


def dust(ctx, x, y, t, t0, seed=0, n=6, size=60):
    k = seg(t, t0, t0 + 0.6)
    if k <= 0 or k >= 1:
        return
    for i in range(n):
        a = math.pi + (hash01(seed, i) - 0.5) * 1.6
        d = ease_out(k) * size * (1.2 + hash01(seed, i, 2))
        r = size * 0.45 * (1 - k) + 8
        lowpoly(ctx, ngon(x + math.cos(a) * d * 1.6, y + math.sin(a) * d * 0.5, r, n=6),
                "#d9d2c5", edge=False, alpha=1 - k)


def speed_lines(ctx, t, x0, y0, x1, y1, n=8, color="#ffffff", alpha=0.8, seed=0):
    for i in range(n):
        yy = lerp(y0, y1, hash01(seed, i))
        ph = (t * 3 + hash01(seed, i, 1)) % 1
        xa = lerp(x0, x1, ph)
        line(ctx, (xa, yy), (xa + 160, yy), color, 6, alpha * (1 - ph))


def star(ctx, cx, cy, r, color="#ffffff", alpha=1.0, rot=0.0):
    pts = []
    for i in range(8):
        rr = r if i % 2 == 0 else r * 0.25
        a = rot + i * math.pi / 4
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    poly(ctx, pts, color, alpha)


def red_circle(ctx, cx, cy, r, k):
    """Hand-drawn red circle that draws itself (k 0..1)."""
    if k <= 0:
        return
    ctx.set_source_rgb(*hexc("#ff2a2a"))
    ctx.set_line_width(14)
    steps = int(40 * k) + 1
    for i in range(steps):
        a = -1.2 + i / 40 * math.pi * 2.15
        rr = r * (1 + 0.06 * math.sin(i * 0.7))
        p = (cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.9)
        if i == 0:
            ctx.move_to(*p)
        else:
            ctx.line_to(*p)
    ctx.stroke()


# ===================================================================== PROPS
def gaming_chair(ctx, x, y, s=1.0, rot=0.0, col="#d8262e"):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s, s)
    back = [(-150, -620), (150, -620), (170, -520), (150, -60), (-150, -60), (-170, -520)]
    lowpoly(ctx, back, "#1b1b22", seed=8)
    stripe = [(-60, -610), (60, -610), (50, -70), (-50, -70)]
    lowpoly(ctx, stripe, col, edge=False, seed=9)
    lowpoly(ctx, ngon(0, -540, 54, 30, 8), shade(C(col), 0.8), lw=3)
    ctx.restore()


def kai_room(ctx, t, glint=0.0, door=0.0, mood=0.0, blud_corner=0.0, chair_spin=0.0,
             with_desk=True, kai_draw=None):
    """Kai's streaming room. kai_draw(ctx) draws whoever sits behind the desk."""
    tri_background(ctx, 0, 0, W, 1330, "#4b2a86", "#24174f", cols=7, rows=9, seed=11)
    # left side wall (corner)
    lowpoly(ctx, [(0, 0), (190, 120), (190, 1330), (0, 1440)], "#2a1a55", edge=False, seed=12,
            strength=0.1)
    line(ctx, (190, 120), (190, 1330), "#1a0f38", 6)
    # floor
    tri_background(ctx, 0, 1330, W, H, "#3a2540", "#1f1424", cols=6, rows=5, seed=13)
    line(ctx, (0, 1440), (190, 1330), "#1a0f38", 6)
    line(ctx, (190, 1330), (W, 1330), "#1a0f38", 6)
    # LED strip with glow
    hue = (t * 0.25) % 1.0
    led = mix(hexc("#ff3fd8"), hexc("#3ff2ff"), 0.5 + 0.5 * math.sin(hue * math.pi * 2))
    for w_, a_ in ((40, 0.12), (22, 0.25), (8, 1.0)):
        line(ctx, (190, 128), (W, 128), led, w_, a_)
    # poster
    ctx.save()
    ctx.translate(340, 700)
    ctx.rotate(-0.05)
    lowpoly(ctx, rect(-120, -165, 240, 330), "#1e64d8", seed=14)
    text(ctx, "W", 0, -20, 220, fill="#ffd23f", stroke="#0b1a3a", sw=10)
    text(ctx, "CHAT", 0, 115, 46, fill="#ffffff", stroke="#0b1a3a", sw=5)
    ctx.restore()
    # shelf + figures
    lowpoly(ctx, rect(560, 470, 210, 18), "#6b4a2b", lw=3)
    for i, col in enumerate(("#ff5555", "#55ddff", "#ffd23f")):
        lowpoly(ctx, ngon(600 + i * 66, 440, 20, 30, 6), col, lw=3)
    # air vent (where he hides)
    vx, vy, vw, vh = 800, 560, 190, 116
    lowpoly(ctx, rect(vx, vy, vw, vh), "#9aa0ad", seed=15, lw=5)
    poly(ctx, rect(vx + 12, vy + 12, vw - 24, vh - 24), "#15131c")
    if glint > 0:
        for sgn in (-1, 1):
            cx = vx + vw / 2 + sgn * 34
            poly(ctx, ngon(cx, vy + vh / 2, 28, 16, 8), "#050507", glint)
            star(ctx, cx + 12, vy + vh / 2 - 6, 24 * glint, "#ffffff", glint, rot=t * 2)
    for i in range(5):
        yy = vy + 20 + i * 19
        line(ctx, (vx + 14, yy), (vx + vw - 14, yy), "#c4c9d4", 7)
    # door on the right wall
    dx, dy, dw, dh = 860, 830, 200, 500
    poly(ctx, rect(dx, dy, dw, dh), "#0c0a10")
    if door < 1:
        dwid = dw * (1 - door * 0.82)
        panel = rect(dx + dw - dwid if door > 0 else dx, dy, dwid, dh)
        lowpoly(ctx, panel, "#7a4b2a", seed=16, lw=5)
        poly(ctx, ngon(panel[0][0] + 26, dy + 270, 11, n=8), "#e8c55a")
    outline(ctx, rect(dx, dy, dw, dh), "#2a1a12", 8)
    # Diddy Blud lurking in the back-left corner
    if blud_corner > 0:
        BLUD.draw(ctx, 300, 1360, 0.82, blud_pose(arm_r=(0.25 + 0.3 * math.sin(t * 3), 2.1)), t)
        if blud_corner < 1:
            poly(ctx, rect(190, 600, 240, 800), "#1a0f38", 1 - blud_corner)
    # chair + person + desk
    gaming_chair(ctx, 540 + chair_spin * 0, 1330, 1.0, rot=math.sin(chair_spin * 9) * 0.1 * chair_spin)
    if kai_draw:
        kai_draw(ctx)
    if with_desk:
        desk(ctx, t)
    if mood > 0:
        poly(ctx, rect(0, 0, W, H), (0.03, 0.05, 0.2), mood * 0.35)


def desk(ctx, t):
    top = [(70, 1240), (1010, 1240), (1040, 1280), (40, 1280)]
    lowpoly(ctx, top, "#2b2235", seed=17, lw=5)
    front = rect(60, 1280, 960, 330)
    lowpoly(ctx, front, "#1c1624", seed=18, lw=5)
    for i in range(12):
        hue = (i / 12 + t * 0.4) % 1
        col = mix(hexc("#ff3fd8"), hexc("#3ff2ff"), 0.5 + 0.5 * math.sin(hue * 6.283))
        line(ctx, (70 + i * 79, 1284), (70 + (i + 1) * 79, 1284), col, 8)
    # keyboard + can + mic
    lowpoly(ctx, [(330, 1222), (750, 1222), (770, 1250), (310, 1250)], "#111118", lw=4)
    for i in range(10):
        line(ctx, (345 + i * 40, 1234), (365 + i * 40, 1234), "#3ff2ff", 4, 0.8)
    lowpoly(ctx, rect(860, 1120, 56, 120), "#2fd36b", seed=19, lw=4)
    text(ctx, "Z", 888, 1180, 40, fill="#111", stroke=None)
    line(ctx, (180, 1240), (180, 1060), "#222", 10)
    lowpoly(ctx, ngon(180, 1030, 34, 52, 8), "#333340", lw=4)
    # neon name sign on the desk front: it's Kai Cenat's setup
    for w_, a_ in ((26, 0.15), (12, 0.3)):
        outline(ctx, rect(250, 1380, 580, 140), "#ff3fd8", w_, a_)
    outline(ctx, rect(250, 1380, 580, 140), "#ff9df0", 5)
    text(ctx, "KAI CENAT", 540, 1452, 96, fill="#ffffff", stroke="#ff3fd8", sw=5)


def stream_ui(ctx, t, viewers, live=True, label="LIVE", name="KAI CENAT"):
    if not live:
        return
    if name:  # channel name, so it's obvious whose stream this is
        poly(ctx, rect(520, 110, 300, 64), "#7b2cff")
        text(ctx, name, 670, 143, 38, fill="#ffffff", stroke=None)
    blink = 0.6 + 0.4 * (math.sin(t * 6) > 0)
    poly(ctx, rect(30, 110, 170, 64), "#e8202a")
    poly(ctx, ngon(62, 142, 12, n=10), "#ffffff", blink)
    text(ctx, label, 128, 143, 38, fill="#ffffff", stroke=None)
    poly(ctx, rect(210, 110, 300, 64), (0, 0, 0), 0.55)
    poly(ctx, ngon(248, 142, 20, 12, 10), "#ffffff")
    poly(ctx, ngon(248, 142, 7, n=8), "#e8202a")
    text(ctx, f"{int(viewers):,}", 380, 143, 38, fill="#ffffff", stroke=None)


# chat messages for the stream scene
_USERS = ["xX_goat_Xx", "w_rizzler", "chatter93", "kaifan4life", "npc_energy", "bigbackbob",
          "lurker_9000", "certified_w", "ratio_king", "sneakyfox"]
_NORMAL = ["W STREAM", "LETS GOOO", "1 MILLION!!", "W", "chat is this real", "GOATED",
           "ayo", "KAI!!!", "we up", "first"]


def _build_chat():
    msgs, tt, i = [], 10.0, 0
    while tt < 20:
        behind = tt > 12.0 and hash01("c", i) < clamp((tt - 11.8) / 1.5)
        msg = "BEHIND YOU" if behind else _NORMAL[int(hash01("m", i) * len(_NORMAL))]
        if behind and hash01("b", i) > 0.6:
            msg = "BRO BEHIND YOU!!!"
        msgs.append((tt, _USERS[int(hash01("u", i) * len(_USERS))], msg, behind))
        tt += 0.42 if tt < 12 else 0.17
        i += 1
    return msgs


CHAT = _build_chat()


def chat_panel(ctx, t, x=680, y=330, w=385, h=560, alpha=1.0):
    poly(ctx, rect(x, y, w, h), (0.05, 0.03, 0.1), 0.72 * alpha)
    text(ctx, "STREAM CHAT", x + 18, y + 34, 30, fill="#b9a6ff", stroke=None, align="left",
         alpha=alpha)
    shown = [m for m in CHAT if m[0] <= t][-9:]
    for i, (tm, user, msg, behind) in enumerate(shown):
        yy = y + 92 + i * 52
        col = "#ff4d4d" if behind else "#ffffff"
        text(ctx, user[:10] + ":", x + 16, yy - 12, 22, fill="#7ee0ff", stroke=None,
             align="left", alpha=alpha)
        text(ctx, msg, x + 16, yy + 13, 30 if behind else 28, fill=col,
             stroke="#000" if behind else None, sw=3, align="left", alpha=alpha)


# ======================================================== S1: OPENING (0-4 s)
def kai_title_pose(t):
    tk = talk(t, [(0.3, 2.45)])
    k = seg(t, 0.55, 0.75) - seg(t, 2.5, 2.8)   # fist goes up on "HATE"
    return pose(eyes="angry", brows=0.7, mouth="open" if tk > 0 else "frown", talk=tk,
                arm_l=(0.1, 0.0), arm_r=(0.1 + 2.5 * ease_out(k), 0.0),
                head_rot=0.05 * k, squash=1 + 0.03 * k)


def draw_title_card(ctx, k, t):
    if k <= 0:
        return
    sc = ease_out_back(k, 2.2) if k < 1 else 1.0
    ctx.save()
    ctx.translate(W / 2, 370)
    ctx.scale(sc, sc)
    plate = [(-480, -150), (480, -168), (500, 150), (-490, 162)]
    lowpoly(ctx, plate, "#ff3b3b", seed=31, lw=8, strength=0.18)
    text(ctx, TITLE, 0, 0, 118, fill="#ffffff", stroke="#16081f", sw=16, max_w=900)
    ctx.restore()


def scene_title(ctx, t, title_k=1.0, zoom=1.0):
    ctx.save()
    Camera(540, 960 + (zoom - 1) * -60, zoom).apply(ctx)
    kai_room(ctx, t, glint=1.0,
             kai_draw=lambda c: KAI.draw(c, 540, 1450, 1.25, kai_title_pose(t), t))
    ctx.restore()
    stream_ui(ctx, t, 912_480)
    draw_title_card(ctx, title_k, t)


# ================================================= S2: KAI TELLS CHAT (4-10 s)
def joe_studio_bg(ctx, t, sign="DETECTIVE MODE"):
    """Joe Bart's room (used for the corkboard scene)."""
    tri_background(ctx, 0, 0, W, 1350, "#1b2440", "#0d1220", cols=6, rows=9, seed=41)
    for i in range(5):
        poly(ctx, ngon(540, 760, 420 - i * 70, 460 - i * 70, 12), "#ffffff", 0.025)
    flick = 1.0 if (int(t * 7) % 23) else 0.4
    text(ctx, sign, 540, 300, 92, fill="#ff9a3c", stroke="#5a1e00", sw=6, alpha=flick)
    for r_, a_ in ((40, 0.08), (20, 0.12)):
        line(ctx, (190, 360), (890, 360), "#ff9a3c", r_, a_ * flick)
    tri_background(ctx, 0, 1350, W, H, "#1a1a24", "#0b0b10", cols=5, rows=4, seed=42)
    for i, x in enumerate((70, 870)):
        for j in range(3):
            lowpoly(ctx, rect(x, 520 + j * 170, 140, 150), "#2b1f3a", seed=43 + i * 3 + j,
                    lw=3)


def scene_story(ctx, t):
    """Kai leans into the camera and starts the story for chat."""
    z = 1.45 + 0.035 * (t - 4.0)
    spans = [(4.3, 5.35), (5.5, 6.9), (7.2, 8.6)]
    g = math.sin(t * 5.5)
    dramatic = t > 7.1

    def dk(c):
        KAI.draw(c, 540, 1450, 1.25,
                 pose(mouth="open", talk=talk(t, spans), eyes="wide" if dramatic else "normal",
                      brow_up=0.9 if dramatic else 0.4, look=(0, 0.1),
                      arm_l=(0.25 + 0.7 * max(g, 0), 0.0), arm_r=(0.25 + 0.7 * max(-g, 0), 0.0),
                      lean=0.03 * g, head_rot=0.04 * g), t)

    ctx.save()
    Camera(540, 820, z).apply(ctx)
    kai_room(ctx, t, glint=1.0, kai_draw=dk, mood=0.8 * seg(t, 7.1, 7.4))
    ctx.restore()
    stream_ui(ctx, t, 912_480 + int((t - 4) * 900))
    k = seg(t, 9.15, 10.0)
    if k > 0:
        vhs_rewind(ctx, t, k)


def vhs_rewind(ctx, t, k):
    poly(ctx, rect(0, 0, W, H), "#0a1a3a", 0.35 + 0.3 * k)
    for i in range(14):
        yy = (hash01("v", i, int(t * 30)) * H)
        hh = 10 + hash01("vh", i, int(t * 30)) * 50
        poly(ctx, rect(0, yy, W, hh), "#ffffff", 0.08 + 0.12 * hash01("va", i, int(t * 30)))
    for yy in range(0, H, 8):
        line(ctx, (0, yy), (W, yy), (0, 0, 0), 2, 0.25)
    # rewind icon
    for j in range(2):
        x0 = 330 + j * 120
        poly(ctx, [(x0 + 110, 780), (x0 + 110, 920), (x0, 850)], "#ffffff")
    text(ctx, "REWIND", 700, 850, 80, fill="#ffffff", stroke=None, align="left")
    text(ctx, "3 DAYS AGO", 540, 1060, 120, fill="#ffffff", stroke="#000", sw=8,
         alpha=seg(t, 9.4, 9.6))


# ================================================ S3: KAI'S STREAM (10-20 s)
def viewers_at(t):
    if t < 14.5:
        return min(999_999, 912_000 + (t - 10) * 19_500 + hash01("vw", int(t * 8)) * 400)
    if t < 18.4:
        return 999_999
    return max(0, 999_999 * (1 - ease_in(seg(t, 18.4, 19.6))))


def scene_stream(ctx, t):
    # ---------- camera
    base = Camera(540, 960, 1.0)
    on_blud = Camera(300, 900, 1.9)
    on_kai = Camera(540, 820, 1.55)
    if t < 15.3:
        cam = base
    elif t < 15.75:
        cam = cam_lerp(base, on_blud, ease_in_out(seg(t, 15.3, 15.75)))
    elif t < 17.35:
        z = Camera(300, 900, 1.9 + (t - 15.75) * 0.08)
        cam = z
    elif t < 18.3:
        cam = on_kai
    else:
        cam = cam_lerp(on_kai, base, ease_out(seg(t, 18.3, 18.8)))
    sh = shake(t, 26 * (seg(t, 17.5, 17.6) - seg(t, 18.2, 18.6)), 3)
    cam.shake = sh

    # ---------- Kai pose
    def draw_kai(c):
        if t < 12.4:  # hype
            hype = math.sin(t * 9)
            p = pose(mouth="open", talk=talk(t, [(10.3, 12.7)]), eyes="normal",
                     arm_l=(2.3 + 0.3 * hype, 0.4), arm_r=(2.3 - 0.3 * hype, 0.4),
                     squash=1 + 0.03 * hype, brow_up=0.6)
            KAI.draw(c, 540, 1450 - abs(hype) * 14, 1.25, p, t)
        elif t < 14.0:  # reading chat, confused
            p = pose(mouth="open", talk=talk(t, [(12.75, 14.0)]), eyes="normal", look=(0.8, 0.3), brows=0.6,
                     arm_l=(0.1, 0.0), arm_r=(0.35, 0.0), head_rot=0.08)
            KAI.draw(c, 540, 1450, 1.25, p, t)
        elif t < 17.45:  # slow turn
            k = ease_in_out(seg(t, 14.0, 15.4))
            p = pose(mouth="flat", eyes="normal" if t < 15.6 else "wide",
                     look=(-k, -0.1 * k), turn=-0.8 * k, head_rot=0.1 * k,
                     arm_l=(0.1, 0.0), arm_r=(0.1, 0.0), lean=-0.05 * k)
            KAI.draw(c, 540, 1450, 1.25, p, t)
        elif t < 18.3:  # shatter
            k = ease_out(seg(t, 17.5, 17.85))
            p = pose(mouth="scream", eyes="wide", shatter=k,
                     arm_l=(2.6, 0.3), arm_r=(2.6, 0.3), squash=1.08)
            KAI.draw(c, 540, 1450, 1.25, p, t)
        else:  # leap + sprint out to the right
            k = seg(t, 18.3, 19.4)
            x = lerp(540, 1500, ease_in(k))
            y = 1450 - math.sin(min(k * 2.2, 1) * math.pi) * 240
            p = pose(mouth="scream", eyes="wide", lean=0.35, **run_cycle(t, 22))
            KAI.draw(c, x, y, 1.25, p, t)

    ctx.save()
    cam.apply(ctx)
    kai_room(ctx, t, glint=0.0, blud_corner=1.0, kai_draw=draw_kai,
             chair_spin=seg(t, 18.4, 20.0))
    if t > 18.3:
        speed_lines(ctx, t, 300, 900, 1000, 1300, n=10, seed=4)
        dust(ctx, 700, 1300, t, 18.45, seed=2, size=90)
    ctx.restore()
    stream_ui(ctx, t, viewers_at(t))
    if viewers_at(t) >= 999_999 and 14.0 < t < 18.4:
        text(ctx, "1 MORE!!", 360, 215, 40, fill="#ffe14d", stroke="#000", sw=5)
    if t < 15.3:
        chat_panel(ctx, t)
    elif t > 18.5:
        text(ctx, "STREAM ENDED", 540, 960, 110, fill="#ffffff", stroke="#000", sw=10,
             alpha=seg(t, 19.2, 19.4), rot=-0.06)


# ============================================== S4: JYNXZI'S ROOM (20-30 s)
def jynx_room(ctx, t, fridge_open=0.0, window_broken=0.0, blud_window=0.0, monitor_jump=0.0):
    tri_background(ctx, 0, 0, W, 1320, "#176457", "#0b2b29", cols=7, rows=9, seed=51)
    tri_background(ctx, 0, 1320, W, H, "#2c3640", "#151a20", cols=6, rows=5, seed=52)
    line(ctx, (0, 1320), (W, 1320), "#08130f", 6)
    for w_, a_ in ((36, 0.12), (8, 1.0)):
        line(ctx, (0, 110), (W, 110), "#5dff8a", w_, a_)
    # window with night sky
    wx, wy, ww, wh = 400, 360, 320, 360
    tri_background(ctx, wx, wy, wx + ww, wy + wh, "#0b1640", "#25306b", cols=3, rows=3,
                   seed=53)
    poly(ctx, ngon(wx + 240, wy + 80, 34, n=10), "#fff6c8")
    for i in range(8):
        star(ctx, wx + 20 + hash01("s", i) * (ww - 40), wy + 20 + hash01("t", i) * 200,
             7, "#ffffff", 0.8)
    if blud_window > 0:
        # Blud's face peeking in from the bottom corner of the window
        ctx.save()
        ctx.rectangle(wx, wy, ww, wh)
        ctx.clip()
        BLUD.draw(ctx, wx + 70, wy + wh + 520 - 140 * blud_window, 0.7, blud_pose(), t)
        ctx.restore()
    if window_broken < 1:
        line(ctx, (wx + ww / 2, wy), (wx + ww / 2, wy + wh), "#d8e4ee", 12)
        line(ctx, (wx, wy + wh / 2), (wx + ww, wy + wh / 2), "#d8e4ee", 12)
        poly(ctx, [(wx + 30, wy + 30), (wx + 90, wy + 30), (wx + 40, wy + 120)], "#ffffff",
             0.2)
    else:
        for i in range(5):
            a = i * 1.3
            poly(ctx, [(wx + 10 + i * 60, wy + 4), (wx + 40 + i * 60, wy + 4),
                       (wx + 25 + i * 60, wy + 50 + 30 * hash01("g", i))], "#d8e4ee", 0.8)
    outline(ctx, rect(wx, wy, ww, wh), "#e8eef4", 16)
    # posters
    ctx.save()
    ctx.translate(180, 520)
    ctx.rotate(0.05)
    lowpoly(ctx, rect(-110, -150, 220, 300), "#2b2b34", seed=54)
    text(ctx, "GG", 0, -20, 130, fill="#5dff8a", stroke="#000", sw=6)
    text(ctx, "NO RE", 0, 100, 40, fill="#ffffff", stroke=None)
    ctx.restore()
    # fridge
    fx, fy, fw, fh = 770, 720, 270, 740
    lowpoly(ctx, rect(fx, fy, fw, fh), "#e9edf2", seed=55, lw=6)
    if fridge_open > 0:
        poly(ctx, rect(fx + 14, fy + 14, fw - 28, fh - 28), "#fff8d6")
        for j in range(3):
            line(ctx, (fx + 14, fy + 220 + j * 180), (fx + fw - 14, fy + 220 + j * 180),
                 "#c8c2a8", 6)
        for j in range(4):
            lowpoly(ctx, rect(fx + 30 + j * 55, fy + 150, 34, 70), ("#ff5a5a", "#5dff8a",
                    "#ffd23f", "#58c6ff")[j], lw=3)
        BLUD.draw(ctx, fx + fw / 2, fy + fh - 22, 0.92,
                  blud_pose(arm_r=(2.5 + 0.35 * math.sin(t * 10), 0.5), squash=0.96), t)
        # open door swings toward camera on the right hinge
        dw = fw * (1 - fridge_open)
        door = [(fx + fw - dw, fy - 30 * fridge_open), (fx + fw + 40 * fridge_open, fy),
                (fx + fw + 40 * fridge_open, fy + fh), (fx + fw - dw, fy + fh + 30 * fridge_open)]
        if dw > 4:
            lowpoly(ctx, door, "#d9dee5", seed=56, lw=6)
        # light spill
        poly(ctx, [(fx, fy + fh), (fx + fw, fy + fh), (fx + fw + 160, H), (fx - 200, H)],
             "#fff8d6", 0.18 * fridge_open)
    else:
        line(ctx, (fx + 30, fy + 260), (fx + 30, fy + 360), "#9aa0ad", 10)
        line(ctx, (fx + 8, fy + 230), (fx + fw - 8, fy + 230), "#c3c9d2", 5)
    # desk + monitor (game on screen)
    j = monitor_jump
    lowpoly(ctx, [(40, 1150), (720, 1150), (740, 1190), (20, 1190)], "#1a1f26", lw=5, seed=57)
    lowpoly(ctx, rect(40, 1190, 680, 360), "#12161b", lw=5, seed=58)
    mx, my = 420, 860 - j * 40
    lowpoly(ctx, [(mx, my), (mx + 280, my - 30), (mx + 280, my + 260), (mx, my + 240)],
            "#0d0f12", lw=6)
    tri_background(ctx, mx + 14, my + 10, mx + 266, my + 230, "#89b6d9", "#5a6a55",
                   cols=4, rows=3, seed=59)
    lowpoly(ctx, rect(mx + 60, my + 90, 80, 120), "#7a6a5a", lw=3)
    line(ctx, (mx + 140, my + 120), (mx + 160, my + 120), "#ff3333", 4)
    line(ctx, (mx + 150, my + 110), (mx + 150, my + 130), "#ff3333", 4)
    text(ctx, "ROUND 3", mx + 140, my + 38, 26, fill="#fff", stroke="#000", sw=3)
    line(ctx, (mx + 140, my + 240), (mx + 140, 1150), "#0d0f12", 16)


def scene_jynx(ctx, t):
    # Jynxzi's position / pose over time
    def jynx_state():
        if t < 23.0:
            mash = math.sin(t * 30) * 0.12
            return 250, 1450, pose(hold="controller", arm_l=(0.3 + mash, 0.0), arm_r=(0.3 - mash, 0.0),
                                   eyes="normal", look=(0.9, 0.2), mouth="open" if t > 22.5 else "flat",
                                   talk=talk(t, [(22.5, 24.0)]), brows=0.4), "seat"
        if t < 24.0:
            k = seg(t, 23.0, 24.0)
            return lerp(250, 680, ease_in_out(k)), 1640, pose(**run_cycle(t, 9, 0.5),
                                                              mouth="smile", look=(1, 0)), "walk"
        if t < 26.0:
            return 680, 1640, pose(eyes="wide", mouth="flat", arm_l=(0.3, 0.2),
                                   arm_r=(1.4, 0.2), look=(1, -0.1), squash=1.03), "stand"
        if t < 27.1:
            k = seg(t, 26.6, 27.1)
            return lerp(680, 420, ease_in(k)), 1640, pose(eyes="angry", mouth="scream", brows=1.2,
                                                          arm_l=(2.5, 0.3), arm_r=(2.5, 0.3),
                                                          lean=-0.1 * k), "stand"
        if t < 28.2:
            slam = seg(t, 27.1, 27.2)
            return 420, 1640, pose(eyes="angry", mouth="scream", brows=1.3,
                                   arm_l=(lerp(2.6, 0.9, slam), 0.4), arm_r=(lerp(2.6, 0.9, slam), 0.4),
                                   squash=1 - 0.08 * slam), "stand"
        k = seg(t, 28.2, 29.6)
        return lerp(420, -400, ease_in(k)), 1640, pose(eyes="wide", mouth="scream", lean=-0.3,
                                                      facing=-1, **run_cycle(t, 22)), "run"

    def kai_state():
        if t < 20.8:
            k = seg(t, 20.1, 20.8)
            return lerp(-250, 450, ease_out(k)), 1650, pose(eyes="wide", mouth="scream",
                                                            lean=0.3, **run_cycle(t, 22))
        if t < 28.2:
            tremble = math.sin(t * 50) * 4
            return 450 + tremble, 1650, pose(eyes="wide", mouth="open" if t < 22.3 else "frown",
                                             talk=talk(t, [(20.45, 22.4)]),
                                             arm_l=(0.2, 0.0), arm_r=(0.2, 0.0), look=(0.7, 0) if t > 24 else (-0.5, 0),
                                             brows=-0.6, squash=0.97)
        k = seg(t, 28.25, 29.5)
        return lerp(450, -400, ease_in(k)), 1650, pose(eyes="wide", mouth="scream", lean=-0.3,
                                                      facing=-1, **run_cycle(t, 22))

    zoom_k = seg(t, 24.3, 24.8) - seg(t, 25.9, 26.3)
    cam = cam_lerp(Camera(540, 960, 1.0), Camera(860, 1050, 1.55), ease_in_out(zoom_k))
    cam.shake = shake(t, 30 * (seg(t, 27.12, 27.18) - seg(t, 27.3, 27.8)), 7)
    ctx.save()
    cam.apply(ctx)
    jynx_room(ctx, t, fridge_open=ease_out_back(seg(t, 24.0, 24.35)) if t >= 24.0 else 0.0,
              window_broken=1.0 if t > 27.82 else 0.0,
              blud_window=seg(t, 20.0, 20.6) - seg(t, 22.6, 23.0),
              monitor_jump=math.sin(seg(t, 27.12, 27.5) * math.pi))
    jx, jy, jp, mode = jynx_state()
    if mode == "seat":
        gaming_chair(ctx, jx, 1330, 0.85, col="#2fd36b")
    kx, ky, kp = kai_state()
    KAI.draw(ctx, kx, ky, 0.92, kp, t)
    JYNX.draw(ctx, jx, jy if mode != "seat" else 1450, 0.95 if mode != "seat" else 1.0, jp, t)
    # flying controller -> through the window
    if 27.2 < t < 28.1:
        k = seg(t, 27.2, 27.85)
        cx = lerp(380, 560, k)
        cy = lerp(1150, 520, k) - math.sin(k * math.pi) * 260
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(t * 25)
        JYNX._held(ctx, (0, 0), 0, "controller", t)
        ctx.restore()
    if t > 27.8:  # glass shards
        k = seg(t, 27.8, 28.6)
        for i in range(10):
            a = hash01("sh", i) * math.pi * 2
            d = ease_out(k) * (120 + 200 * hash01("sd", i))
            sx, sy = 560 + math.cos(a) * d, 540 + math.sin(a) * d + k * k * 200
            poly(ctx, ngon(sx, sy, 14, 8, 3, rot=a + t * 8), "#d8f0ff", 1 - k)
    if 20.1 < t < 20.9:
        speed_lines(ctx, t, -200, 1000, 500, 1500, n=8, seed=9)
    dust(ctx, 480, 1640, t, 20.65, seed=3, size=70)
    dust(ctx, 400, 1650, t, 28.3, seed=5, size=90)
    ctx.restore()
    if 26.0 < t < 27.0:
        vignette(ctx, 0.9, (0.8, 0.0, 0.0))


# ===================================================== S5: THE PARK (30-40 s)
BALL_PTS = [(33.0, (230, 1700)), (33.5, (330, 760)), (34.0, (560, 1130)),
            (34.45, (770, 1050)), (34.9, (950, 1150)), (35.6, (1250, 1300))]


def ball_pos(t):
    for (t0, p0), (t1, p1) in zip(BALL_PTS, BALL_PTS[1:]):
        if t0 <= t < t1:
            k = (t - t0) / (t1 - t0)
            hgt = 260 if t0 > 33.1 else 120
            return (lerp(p0[0], p1[0], k), lerp(p0[1], p1[1], k) - math.sin(k * math.pi) * hgt)
    return None


def park_bg(ctx, t, bush_tip=0.0, blud_bush=0.0, blud_tree=0.0, sway=True):
    tri_background(ctx, 0, 0, W, 1260, "#5fb8ff", "#d4f0ff", cols=6, rows=8, seed=61)
    poly(ctx, ngon(860, 260, 90, n=12, rot=t * 0.2), "#fff1a8")
    poly(ctx, ngon(860, 260, 130, n=12), "#fff1a8", 0.25)
    for i, (cx, cy) in enumerate(((180, 230), (520, 360))):
        dx = (t * 12 + i * 300) % 1400 - 200
        for j in range(4):
            poly(ctx, ngon(dx + j * 50, cy + (j % 2) * -20, 50, 36, 7), "#ffffff", 0.95)
    lowpoly(ctx, [(0, 1100), (220, 880), (460, 1020), (700, 840), (1080, 1000), (1080, 1260),
                  (0, 1260)], "#3d9a4a", seed=62, strength=0.15)
    tri_background(ctx, 0, 1240, W, H, "#5cc25a", "#3f9a45", cols=6, rows=6, seed=63, studs=True)
    lowpoly(ctx, [(380, 1240), (700, 1240), (900, H), (180, H)], "#d8c79a", edge=False,
            seed=64, strength=0.12)
    # big tree on the left (Blud hides behind it in the replay)
    if blud_tree > 0:
        BLUD.draw(ctx, 170 - 70 * blud_tree, 1250, 0.6, blud_pose(lean=-0.25), t)
    lowpoly(ctx, rect(110, 900, 70, 360), "#6b4a2b", seed=65)
    for k_, (cx, cy, r) in enumerate(((145, 800, 170), (60, 900, 120), (240, 900, 120))):
        lowpoly(ctx, ngon(cx, cy, r, n=7, rot=0.3 + k_), "#2f8f3d", seed=66 + k_, strength=0.3)
    # lamppost
    line(ctx, (330, 1250), (330, 790), "#2b2b34", 16)
    lowpoly(ctx, [(290, 790), (370, 790), (355, 740), (305, 740)], "#2b2b34", lw=4)
    poly(ctx, ngon(330, 770, 18, n=8), "#fff1a8")
    # bench
    lowpoly(ctx, rect(450, 1140, 220, 26), "#a0632e", lw=4)
    lowpoly(ctx, rect(450, 1190, 220, 22), "#a0632e", lw=4)
    for xx in (470, 650):
        line(ctx, (xx, 1140), (xx, 1250), "#2b2b34", 10)
    # trash can
    lowpoly(ctx, [(720, 1080), (820, 1080), (810, 1250), (730, 1250)], "#5a6d7a", lw=5)
    lowpoly(ctx, [(710, 1060), (830, 1060), (830, 1080), (710, 1080)], "#7d93a2", lw=4)
    # Diddy Blud crouched behind the bush
    if blud_bush > 0:
        BLUD.draw(ctx, 950, 1290, 0.62,
                  blud_pose(leg_l=(1.3, 1.3), leg_r=(1.3, 1.3), arm_r=(2.3 + 0.3 * math.sin(t * 9), 0.6)),
                  t)
    # bush (tips over to the right)
    ctx.save()
    ctx.translate(1060, 1260)
    ctx.rotate(ease_out_elastic(bush_tip) * 1.55 if bush_tip > 0 else 0)
    ctx.translate(-1060, -1260)
    sw = math.sin(t * 2) * 4 if sway else 0
    for k_, (cx, cy, r) in enumerate(((900 + sw, 1180, 100), (1000 + sw, 1170, 110),
                                      (950 + sw, 1100, 100))):
        lowpoly(ctx, ngon(cx, cy, r, r * 0.85, 7, rot=k_), "#3aa84a", seed=70 + k_, strength=0.3)
    ctx.restore()


def scene_park(ctx, t):
    zoom_k = seg(t, 35.2, 35.6) - seg(t, 36.6, 36.9)
    cam = cam_lerp(Camera(540, 960, 1.0), Camera(950, 1120, 1.7), ease_in_out(zoom_k))
    cam.shake = shake(t, 10 * (seg(t, 35.0, 35.1) - seg(t, 35.3, 35.5)), 9)
    ctx.save()
    cam.apply(ctx)
    park_bg(ctx, t, bush_tip=seg(t, 34.92, 35.5) if t > 34.92 else 0.0,
            blud_bush=1.0 if t > 34.9 else 0.0,
            blud_tree=seg(t, 30.0, 30.4) - seg(t, 32.6, 33.0))
    # selfie stick: they're on an IRL stream
    flee = t > 38.3
    if not flee:
        # Speed
        if t < 31.6:
            sp = pose(mouth="smile", eyes="normal", arm_l=(0.6, 0.5), arm_r=(0.6, 0.5),
                      squash=1 + 0.04 * math.sin(t * 10))
            sy = 1720 - abs(math.sin(t * 6)) * 30
            srot = 0
        elif t < 32.7:
            sp = pose(mouth="bark", eyes="wide", arm_l=(2.4, 0.4), arm_r=(2.4, 0.4))
            sy = 1720 - abs(math.sin(t * 14)) * 50
            srot = 0
        elif t < 33.2:  # kick
            k = seg(t, 32.7, 33.0)
            sp = pose(mouth="smile", eyes="angry", brows=0.8, leg_r=(0.2 + 1.3 * ease_in(k), 0.3),
                      arm_l=(1.2, 0.4), arm_r=(0.4, 0.3), lean=-0.15 * k)
            sy, srot = 1720, 0
        elif t < 36.7:
            sp = pose(mouth="open", talk=0.6, eyes="wide", look=(1, -0.3),
                      arm_l=(0.35, 0.0), arm_r=(0.35, 0.0))
            sy, srot = 1720, 0
        elif t < 37.4:
            sp = pose(mouth="bark", eyes="angry", brows=1.0, arm_l=(1.6, 0.6), arm_r=(1.6, 0.6),
                      lean=0.15)
            sy, srot = 1720 - abs(math.sin(t * 16)) * 40, 0
        else:  # panic backflip
            k = seg(t, 37.4, 38.2)
            sp = pose(mouth="scream", eyes="wide", arm_l=(2.6, 0.2), arm_r=(2.6, 0.2),
                      leg_l=(0.5, 1.5), leg_r=(0.5, 1.5))
            sy = 1720 - math.sin(k * math.pi) * 420
            srot = -k * math.pi * 2
        ctx.save()
        ctx.translate(180, sy - 270)
        ctx.rotate(srot)
        SPEED.draw(ctx, 0, 270, 0.85, sp, t)
        ctx.restore()
        # Kai holding the selfie stick
        scared = t > 35.0
        kp = pose(hold="selfie", arm_r=(2.2, -0.3), arm_l=(0.4, 0.6) if not scared else (2.5, 0.3),
                  mouth="open" if not scared else "scream", eyes="normal" if not scared else "wide",
                  talk=talk(t, [(30.2, 31.5)]), look=(0.8, 0) if scared else (0, 0))
        KAI.draw(ctx, 420, 1730 + (math.sin(t * 40) * 4 if scared else 0), 0.85, kp, t)
        # Jynxzi
        jp = pose(eyes="wide" if scared else "normal", mouth="scream" if scared else "smile",
                  arm_l=(0.5, 0.6), arm_r=(0.5, 0.6) if not scared else (2.4, 0.4), look=(1, 0))
        JYNX.draw(ctx, 650, 1730, 0.85, jp, t)
        # Joe Bart is on the IRL stream too
        jb = pose(eyes="wide" if scared else "normal", mouth="scream" if scared else "smile",
                  arm_l=(0.3, 0.0) if not scared else (2.5, 0.0), arm_r=(0.3, 0.0) if not scared else (2.3, 0.0),
                  look=(1, -0.2) if scared else (-0.6, 0), squash=1 + 0.03 * math.sin(t * 7))
        JOE.draw(ctx, 880 + (math.sin(t * 37) * 4 if scared else 0), 1730, 0.85, jb, t)
    else:
        dust_cloud(ctx, t)
    bp = ball_pos(t)
    if bp:
        lowpoly(ctx, ngon(bp[0], bp[1], 34, n=8, rot=t * 12), "#ffffff", lw=5)
        poly(ctx, ngon(bp[0], bp[1], 12, n=5, rot=t * 12), "#151515")
        for (tb, pt) in BALL_PTS[1:5]:
            if tb <= t < tb + 0.2:
                text(ctx, "BOING!" if tb < 34.4 else ("CLANG!" if tb < 34.8 else "THUD!"),
                     pt[0], pt[1] - 90, 60, fill="#ffe14d", stroke="#000", sw=7, rot=-0.15)
    ctx.restore()
    stream_ui(ctx, t, 48_211 + int(t * 37) % 900, label="IRL")


def dust_cloud(ctx, t, x0=540, y0=1560):
    k = seg(t, 38.3, 39.8)
    cx = lerp(x0, -700, ease_in(k))
    for i in range(14):
        a = i / 14 * math.pi * 2 + t * 6
        r = 170 + 40 * math.sin(t * 20 + i)
        px, py = cx + math.cos(a) * r * 1.3, y0 + math.sin(a) * r * 0.8
        lowpoly(ctx, ngon(px, py, 110 + 20 * hash01("dc", i), n=7, rot=t * 3 + i), "#e8e0d0",
                edge=True, lw=4, seed=i, strength=0.25)
    # limbs and heads poking out
    for i, ch in enumerate((KAI, SPEED, JYNX, JOE)):
        ang = t * 8 + i * 1.57
        hx = cx + math.cos(ang) * 230
        hy = y0 + math.sin(ang) * 120
        ctx.save()
        ctx.translate(hx, hy)
        ctx.scale(0.5, 0.5)
        ctx.translate(0, 480)
        ch._head(ctx, pose(eyes="wide", mouth="scream"), t)
        ctx.restore()
    for i in range(5):
        ang = t * 11 + i * 1.3
        p0 = (cx + math.cos(ang) * 150, y0 + math.sin(ang) * 100)
        p1 = (cx + math.cos(ang) * 290, y0 + math.sin(ang) * 190)
        line(ctx, p0, p1, "#e2332b" if i % 2 else "#d4202c", 26)
        poly(ctx, ngon(p1[0], p1[1], 18, n=6), "#7b4b2f")
    text(ctx, "WHOOSH", cx + 260, y0 - 300, 70, fill="#ffffff", stroke="#000", sw=7, rot=-0.1)


# ======================================= S6: CORKBOARD + MONTAGE (40-50 s)
POLAROIDS = [(40.55, (610, 560), "room", -0.08), (41.12, (880, 700), "fridge", 0.07),
             (41.84, (640, 1010), "bush", 0.05)]


def polaroid(ctx, cx, cy, kind, rot, scale=1.0, highlight=0.0, t=0.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    ctx.scale(max(scale, 0.01), max(scale, 0.01))
    lowpoly(ctx, rect(-120, -130, 240, 270), "#f6f3ea", seed=81, lw=5, strength=0.08)
    ctx.save()
    ctx.rectangle(-100, -112, 200, 190)
    ctx.clip()
    if kind == "room":
        poly(ctx, rect(-100, -112, 200, 190), "#3a2370")
        lowpoly(ctx, rect(20, -90, 60, 40), "#9aa0ad", lw=3)
        poly(ctx, ngon(40, -70, 8, n=6), "#000")
        poly(ctx, ngon(60, -70, 8, n=6), "#000")
        poly(ctx, rect(-100, 30, 200, 50), "#1c1624")
    elif kind == "fridge":
        poly(ctx, rect(-100, -112, 200, 190), "#176457")
        lowpoly(ctx, rect(-50, -100, 100, 175), "#e9edf2", lw=3)
        poly(ctx, rect(-40, -90, 80, 155), "#fff8d6")
        BLUD.draw(ctx, 0, 70, 0.27, blud_pose(stink=False), t)
    elif kind == "bush":
        poly(ctx, rect(-100, -112, 200, 190), "#7fc8ff")
        poly(ctx, rect(-100, 20, 200, 60), "#4caf50")
        BLUD.draw(ctx, -10, 80, 0.25, blud_pose(stink=False), t)
        lowpoly(ctx, ngon(40, 30, 60, 48, 7), "#3aa84a", lw=3)
    elif kind == "blud":
        poly(ctx, rect(-100, -112, 200, 190), "#2a2a2a")
        BLUD.draw(ctx, 0, 190, 0.42, blud_pose(stink=False), t)
    ctx.restore()
    poly(ctx, ngon(0, -122, 14, n=8), "#d63c3c")
    ctx.restore()
    if highlight > 0:
        red_circle(ctx, cx, cy - 20, 170 * scale, highlight)


def corkboard(ctx, t):
    lowpoly(ctx, rect(440, 380, 610, 900), "#6b4a2b", seed=82, lw=8)
    tri_background(ctx, 465, 405, 1025, 1255, "#c99a62", "#a87a46", cols=5, rows=7, seed=83,
                   var=0.1)
    centre = (820, 940)
    pk = seg(t, 43.3, 43.9)
    # red strings
    if pk > 0:
        for (_, p, _, _) in POLAROIDS:
            e = (lerp(centre[0], p[0], pk), lerp(centre[1], p[1], pk))
            line(ctx, centre, e, "#e01f1f", 6)
        line(ctx, POLAROIDS[0][1], POLAROIDS[1][1], "#e01f1f", 5, pk)
        line(ctx, POLAROIDS[1][1], POLAROIDS[2][1], "#e01f1f", 5, pk)
    for (tp, p, kind, rot) in POLAROIDS:
        if t >= tp:
            k = seg(t, tp, tp + 0.25)
            sc = 0.72 * (ease_out_back(k) if k < 1 else 1)
            hl = seg(t, tp + 0.1, tp + 0.5) * (1 - seg(t, 43.2, 43.4))
            polaroid(ctx, p[0], p[1], kind, rot, sc, hl, t)
    if t >= 43.3:
        k = seg(t, 43.3, 43.6)
        polaroid(ctx, centre[0], centre[1], "blud", -0.03,
                 0.8 * (ease_out_back(k) if k < 1 else 1), seg(t, 43.7, 44.2), t)
        text(ctx, "?!", 930, 1110, 120, fill="#ff2a2a", stroke="#000", sw=8,
             scale=ease_out_back(seg(t, 43.7, 44.0)) if t > 43.7 else 0.01)


def scene_corkboard(ctx, t):
    ctx.save()
    Camera(540, 960, 1.0 + 0.02 * (t - 40)).apply(ctx)
    joe_studio_bg(ctx, t)
    corkboard(ctx, t)
    spans = [(40.5, 42.6), (42.75, 44.6)]
    tp = 0
    for idx, pol in enumerate(POLAROIDS):
        if t > pol[0] - 0.3:
            tp = idx
    point_angles = [(1.75, 0.15), (1.55, 0.4), (1.35, 0.0)]
    pa = point_angles[tp] if t < 43.2 else (2.6, 0.0)
    excited = t > 43.2
    JOE.draw(ctx, 200, 1660, 0.95,
             pose(hold="pointer", arm_r=pa, arm_l=(0.2, 0.0) if not excited else (2.6, 0.0),
                  mouth="open", talk=talk(t, spans), eyes="wide" if excited else "normal",
                  look=(1, -0.3), brows=0.5, turn=0.4, squash=1 + 0.04 * math.sin(t * 12) * excited), t)
    # Kai watches the theory unfold
    shook = t > 43.3
    KAI.draw(ctx, 520, 1830, 0.8,
             pose(eyes="wide" if shook else "normal", look=(0.6, -0.8) if not shook else (0, 0),
                  mouth="open" if shook else "flat", talk=talk(t, [(45.15, 46.2)]) or (0.8 if shook else 0),
                  arm_l=(0.15, 0.0) if not shook else (2.7, 0.0), arm_r=(0.15, 0.0) if not shook else (2.7, 0.0),
                  brows=-0.6 if shook else 0.3), t)
    ctx.restore()
    # name tag so viewers know who Joe Bart is
    nk = seg(t, 40.0, 40.3) - seg(t, 42.4, 42.6)
    if nk > 0:
        poly(ctx, rect(40, 1000, 330, 70), "#2f7fd0", nk)
        text(ctx, "JOE BART", 205, 1036, 52, fill="#ffffff", stroke="#0b2a4a", sw=5, alpha=nk)
    vignette(ctx, 0.6)


def scene_montage(ctx, t):
    if t < 47.5:  # the vent
        k = seg(t, 46.3, 47.5)
        ctx.save()
        Camera(lerp(600, 890, ease_out(k)), lerp(900, 640, ease_out(k)),
               lerp(1.0, 2.3, ease_out(k))).apply(ctx)
        kai_room(ctx, t, glint=1.0, kai_draw=lambda c: KAI.draw(c, 540, 1450, 1.25,
                                                               kai_title_pose(0.0), 0))
        red_circle(ctx, 895, 618, 140, seg(t, 46.8, 47.2))
        ctx.restore()
    elif t < 48.7:  # the window
        k = seg(t, 47.5, 48.7)
        ctx.save()
        Camera(lerp(540, 530, k), lerp(900, 640, ease_out(k)), lerp(1.0, 2.2, ease_out(k))).apply(ctx)
        jynx_room(ctx, t, blud_window=1.0)
        red_circle(ctx, 480, 650, 130, seg(t, 48.0, 48.4))
        ctx.restore()
    else:  # behind the tree
        k = seg(t, 48.7, 49.95)
        ctx.save()
        Camera(lerp(540, 160, ease_out(k)), lerp(960, 1000, ease_out(k)),
               lerp(1.0, 2.2, ease_out(k))).apply(ctx)
        park_bg(ctx, t, blud_tree=1.0)
        red_circle(ctx, 90, 920, 130, seg(t, 49.2, 49.6))
        ctx.restore()
    # replay styling
    poly(ctx, rect(0, 0, W, H), (0.6, 0.1, 0.1), 0.12)
    vignette(ctx, 0.8, (0.2, 0, 0))
    poly(ctx, rect(760, 110, 280, 64), "#111")
    poly(ctx, ngon(790, 142, 12, n=10), "#ff2a2a", 0.6 + 0.4 * (math.sin(t * 8) > 0))
    text(ctx, "REPLAY", 900, 143, 38, fill="#ffffff", stroke=None)


# ================================= S7: "IT'S OVER" + LOOP BACK (50-60 s)
def kai_s7_pose(t):
    if t < 50.9:
        return None
    if t < 52.8:
        b = math.sin(t * 7)
        return pose(eyes="closed", mouth="smile" if t > 51.2 else "open", talk=0.7,
                    arm_l=(0.15, 0.0), arm_r=(0.15, 0.0), squash=1 + 0.04 * b, head_rot=-0.1,
                    lean=-0.06)
    if t < 56.9:
        return pose(eyes="closed", mouth="smile", arm_l=(2.95, 0.0), arm_r=(2.95, 0.0),
                    head_rot=-0.15, lean=-0.08)
    return pose(eyes="wide", mouth="scream", arm_l=(2.7, 0.2), arm_r=(2.7, 0.2), squash=1.1,
                brows=-1)


def scene_over(ctx, t):
    # camera: settle -> slow pan up to the vent -> whip back -> wide for Speed
    base = Camera(540, 960, 1.0)
    vent = Camera(895, 640, 2.3)
    if t < 52.8:
        cam = base
    elif t < 54.3:
        cam = cam_lerp(base, vent, ease_in_out(seg(t, 52.8, 54.3)))
    elif t < 56.88:
        cam = Camera(895, 640, 2.3 + (t - 54.3) * 0.12)
    elif t < 57.5:
        cam = cam_lerp(Camera(895, 640, 2.6), Camera(560, 900, 1.5), ease_out(seg(t, 56.88, 57.05)))
    else:
        cam = cam_lerp(Camera(560, 900, 1.5), Camera(600, 1000, 1.05), ease_out(seg(t, 57.5, 57.8)))
    freeze_t = min(t, 58.45)
    tt = freeze_t
    cam.shake = shake(tt, 22 * (seg(tt, 56.95, 57.05) - seg(tt, 57.4, 57.6))
                      + 14 * seg(tt, 57.75, 57.8), 11)

    def draw_kai(c):
        if tt < 50.9:  # running in from the door
            k = seg(tt, 50.1, 50.9)
            x = lerp(1000, 540, ease_out(k))
            KAI.draw(c, x, 1450, 1.25, pose(eyes="wide", mouth="scream", lean=-0.25, facing=-1,
                                             **run_cycle(tt, 22)), tt)
        else:
            k = seg(tt, 50.9, 51.1)
            KAI.draw(c, 540, 1450 + (1 - k) * -40, 1.25, kai_s7_pose(tt), tt)

    door = 0.0
    if 50.0 <= tt < 50.7:
        door = 1.0
    elif tt >= 57.55:
        door = 1.0
    ctx.save()
    cam.apply(ctx)
    kai_room(ctx, tt, glint=ease_out_back(seg(tt, 54.1, 54.35)) if tt > 54.1 else 0.0,
             door=door, mood=1.0 - seg(tt, 56.9, 57.0) * 0.6, kai_draw=draw_kai)
    if tt >= 57.55:  # Speed bursts in and barks at the camera
        k = seg(tt, 57.55, 57.8)
        sx = lerp(1150, 820, ease_out(k))
        bark = abs(math.sin(tt * 18))
        SPEED.draw(ctx, sx, 1900, 1.55,
                   pose(mouth="bark", eyes="wide", arm_l=(2.2, 0.5), arm_r=(1.6, 0.9),
                        lean=-0.12, squash=1 + 0.05 * bark, look=(-0.3, 0.3)), tt)
        if tt > 57.75:
            text(ctx, "ARF!", 620 + bark * 10, 1000, 110, fill="#ffe14d", stroke="#000", sw=9,
                 rot=-0.2)
    ctx.restore()
    if t >= 58.45:  # freeze frame
        poly(ctx, rect(0, 0, W, H), (0.5, 0.5, 0.5), 0.18)
        text(ctx, "*record scratch*", 540, 300, 64, fill="#ffffff", stroke="#000", sw=7,
             alpha=seg(t, 58.45, 58.5))


def scene_end(ctx, t):
    """58.75-60: whip zoom out of the freeze, back into the frame-1 composition."""
    if t < 59.0:
        k = ease_in(seg(t, 58.75, 59.0))
        ctx.save()
        ctx.translate(W / 2, 900)
        ctx.scale(1 + 1.8 * k, 1 + 1.8 * k)
        ctx.translate(-W / 2, -900)
        scene_over(ctx, 58.45)
        ctx.restore()
        flash(ctx, k)
        return
    zoom = lerp(1.35, 1.0, ease_out(seg(t, 59.0, 59.9)))
    title_k = seg(t, 59.15, 59.85)
    scene_title(ctx, 0.0, title_k=title_k, zoom=zoom)
    flash(ctx, 1 - seg(t, 59.0, 59.25))


# ================================================================= dispatch
SCENES = [
    (0.0, 4.0, "title"), (4.0, 10.0, "joe"), (10.0, 20.0, "stream"),
    (20.0, 30.0, "jynx"), (30.0, 40.0, "park"), (40.0, 46.3, "cork"),
    (46.3, 50.0, "montage"), (50.0, 58.75, "over"), (58.75, 60.01, "end"),
]


def scene_at(t):
    for a, b, name in SCENES:
        if a <= t < b:
            return name
    return "end"


def render_frame(ctx, t):
    name = scene_at(t)
    if name == "title":
        # hold the static end-state for the first 0.4 s so t=0 == t=60
        scene_title(ctx, t)
        if t > 3.85:
            flash(ctx, seg(t, 3.85, 4.0) * 0.7)
    elif name == "joe":
        scene_story(ctx, t)
        flash(ctx, 0.7 * (1 - seg(t, 4.0, 4.15)))
    elif name == "stream":
        scene_stream(ctx, t)
        flash(ctx, 1 - seg(t, 10.0, 10.2))
    elif name == "jynx":
        scene_jynx(ctx, t)
    elif name == "park":
        scene_park(ctx, t)
    elif name == "cork":
        scene_corkboard(ctx, t)
    elif name == "montage":
        scene_montage(ctx, t)
        flash(ctx, 0.5 * (1 - seg(t, 46.3, 46.45)))
    elif name == "over":
        scene_over(ctx, t)
    else:
        scene_end(ctx, min(t, 60.0))
    caption_layer(ctx, t)
    parody_tag(ctx)
