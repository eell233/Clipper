"""Deterministic frame renderer for BUTTON LOOP (1080x1920, 30 fps, 1800 frames).
Every frame is a pure function of its frame index."""
import json, math, os, random, sys, subprocess
import cairo
from lowpoly import *
from characters import *
from timeline import *

HERE = os.path.dirname(os.path.abspath(__file__))
W_, H_ = 1080, 1920
BASE = (540.0, 1090.0)
GROUND = 1300.0
BTN_X = 640.0
META = json.load(open(os.path.join(HERE, 'audio', 'vo_meta.json')))

ZIP_ORANGE = hexc('ff9a1f')
COMP_CYAN = hexc('35e2ff')
CAP_RED = hexc('ff2e3e')
WHITE = (1, 1, 1)
YELLOW = hexc('ffe14a')

# ------------------------------------------------------------------ voice envelope helpers
def vo_env(key, s):
    m = META[key]
    u = s - m['start']
    if u < 0 or u >= m['dur']:
        return 0.0
    i = int(u * FPS)
    e = m['env']
    i = min(i, len(e) - 1)
    return e[i]


def vo_active(key, s, pad=0.0):
    m = META[key]
    return m['start'] - pad <= s < m['start'] + m['dur'] + pad


def word_time(key, idx):
    return META[key]['start'] + META[key]['words'][idx][1]

# ------------------------------------------------------------------ static environment geometry
R = random.Random(42)

SKY_TOP = (0.07, 0.04, 0.20)
SKY_BOT = (0.36, 0.14, 0.52)
RED_TOP = (0.25, 0.02, 0.06)
RED_BOT = (0.85, 0.20, 0.12)


def build_sky():
    tris = []
    xs = list(range(-500, 1700, 170))
    ys = list(range(-500, 1500, 150))
    pts = {}
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            pts[i, j] = (x + R.uniform(-55, 55), y + R.uniform(-45, 45))
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            a, b, c, d = pts[i, j], pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]
            for tri in ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d)):
                cy = sum(p[1] for p in tri) / 3
                tris.append((tri, clamp((cy + 300) / 1600), R.uniform(-0.035, 0.035)))
    return tris


SKY = build_sky()

STARS = []
for i in range(150):
    STARS.append(dict(x=R.uniform(-250, 1330), y=R.uniform(-150, 1050), r=R.uniform(3, 8),
                      hz=R.randint(20, 150) / 60.0, ph=R.uniform(0, TAU)))


def why_targets():
    # letter strokes in sky-layer coords (screen ~= sky - 130 at base camera)
    strokes = []
    ox, oy, h = 170, 520, 230
    # W
    strokes += [((ox, oy), (ox + 45, oy + h)), ((ox + 45, oy + h), (ox + 90, oy + 80)),
                ((ox + 90, oy + 80), (ox + 135, oy + h)), ((ox + 135, oy + h), (ox + 180, oy))]
    ox2 = ox + 250
    strokes += [((ox2, oy), (ox2, oy + h)), ((ox2 + 140, oy), (ox2 + 140, oy + h)), ((ox2, oy + h / 2), (ox2 + 140, oy + h / 2))]
    ox3 = ox2 + 220
    strokes += [((ox3, oy), (ox3 + 70, oy + h / 2)), ((ox3 + 140, oy), (ox3 + 70, oy + h / 2)),
                ((ox3 + 70, oy + h / 2), (ox3 + 70, oy + h))]
    pts = []
    for (a, b) in strokes:
        L = math.dist(a, b)
        n = max(2, int(L / 34))
        for k in range(n + 1):
            pts.append(lerp(a, b, k / n))
    return pts


WHY_PTS = why_targets()
WHY_IDX = sorted(range(len(STARS)), key=lambda i: STARS[i]['y'])[:len(WHY_PTS)]


def build_mountains():
    out = []
    x = -500
    while x < 1700:
        w = R.uniform(160, 300)
        h = R.uniform(140, 360)
        out.append((x, w, h, R.uniform(-0.25, 0.25)))
        x += w * R.uniform(0.55, 0.8)
    return out


MOUNTAINS = build_mountains()
MID_CRYSTALS = [(-120, 210, 34, hexc('3fe7d2'), 0.08), (-40, 140, 26, hexc('ff6fc8'), -0.1),
                (930, 240, 36, hexc('ff6fc8'), 0.05), (1010, 160, 28, hexc('3fe7d2'), -0.12),
                (1180, 260, 38, hexc('3fe7d2'), 0.0), (260, 120, 24, hexc('ff6fc8'), 0.1)]


def build_ground():
    rows = [GROUND, 1350, 1410, 1490, 1590, 1720, 1890, 2110, 2420]
    xs = list(range(-900, 2000, 130))
    pts = {}
    for j, y in enumerate(rows):
        for i, x in enumerate(xs):
            jx = R.uniform(-40, 40)
            jy = 0 if j == 0 else R.uniform(-12, 12) * (1 + j * 0.5)
            pts[i, j] = (x + jx + (j * 37) % 60, y + jy)
    tris = []
    purple = hexc('6a33a8')
    teal = hexc('17a3a6')
    for j in range(len(rows) - 1):
        for i in range(len(xs) - 1):
            a, b, c, d = pts[i, j], pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]
            pair = ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d))
            for k, tri in enumerate(pair):
                base = teal if (R.random() < 0.38) else purple
                Lt, Mt, Dt = tones(base)
                col = R.choice([Lt, Mt, Mt, Dt]) if j > 0 else R.choice([Lt, Mt])
                col = mix(col, (0.05, 0.02, 0.1), 0.05 * j)
                tris.append(dict(pts=tri, col=col, amp=R.uniform(40, 240), ph=R.uniform(0, TAU),
                                 rot=R.uniform(-0.6, 0.6), row=j))
    return tris


GROUND_TRIS = build_ground()
CRACKS = []
for k in range(9):
    x = R.uniform(-100, 1200)
    pts = [(x, GROUND)]
    y = GROUND
    for m in range(6):
        x += R.uniform(-60, 60)
        y += R.uniform(40, 120)
        pts.append((x, y))
    CRACKS.append(pts)

ROCKS = [(make_rock(1, 46), 40, hexc('6b5c8c'), 0.0), (make_rock(2, 60), 1010, hexc('6b5c8c'), 0.6),
         (make_rock(3, 30), 330, hexc('7a6a9e'), 1.3), (make_rock(4, 36), 930, hexc('5d4f80'), 2.0),
         (make_rock(5, 24), 760, hexc('7a6a9e'), 2.7)]
NEAR_CRYSTALS = [(-40, 230, 30, hexc('3fe7d2'), 0.06), (10, 150, 22, hexc('ff6fc8'), -0.08),
                 (1060, 250, 32, hexc('3fe7d2'), -0.04), (1110, 160, 24, hexc('ff6fc8'), 0.1)]

SCREEN_STARS = [(R.uniform(0, W_), R.uniform(0, H_), R.uniform(2, 6), R.randint(30, 120) / 60, R.uniform(0, TAU))
                for _ in range(160)]

# ------------------------------------------------------------------ camera
def apply_layer(ctx, W, p=1.0):
    cx, cy, z = W['cam']
    sx, sy = W.get('shake', (0, 0))
    ctx.translate(540 + sx, 960 + sy)
    if W.get('roll'):
        ctx.rotate(W['roll'])
    ze = 1 + (z - 1) * p
    ctx.scale(ze, ze)
    ctx.translate(-(BASE[0] + (cx - BASE[0]) * p), -(BASE[1] + (cy - BASE[1]) * p))


def w2s(W, pt, p=1.0):
    cx, cy, z = W['cam']
    sx, sy = W.get('shake', (0, 0))
    ze = 1 + (z - 1) * p
    x = (pt[0] - (BASE[0] + (cx - BASE[0]) * p)) * ze
    y = (pt[1] - (BASE[1] + (cy - BASE[1]) * p)) * ze
    r = W.get('roll', 0.0)
    if r:
        x, y = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)
    return (540 + sx + x, 960 + sy + y)


def keyed(s, keys):
    """keys: list of (time, value, mode). mode: 'cut' (jump at time), or an easing fn name."""
    if s <= keys[0][0]:
        return keys[0][1]
    for i in range(len(keys) - 1):
        t0, v0, _ = keys[i]
        t1, v1, m1 = keys[i + 1]
        if t0 <= s < t1:
            if m1 == 'cut':
                return v0
            u = (s - t0) / (t1 - t0)
            e = {'io': ease_io, 'out': ease_out, 'in': ease_in, 'expo': ease_out_expo, 'back': ease_back,
                 'lin': lambda x: x, 'smooth': smooth}[m1](u)
            return lerp(v0, v1, e)
    return keys[-1][1]


CU = (660.0, 1050.0, 3.6)
M_HOOK = (560.0, 1110.0, 1.32)

STORY_CAM = [
    (0.0, CU, 'cut'), (0.55, CU, 'cut'), (0.95, M_HOOK, 'expo'), (2.12, M_HOOK, 'lin'),
    (2.30, (545.0, 1125.0, 1.46), 'back'), (3.0, (545.0, 1125.0, 1.50), 'lin'),
    (3.0001, (440.0, 1090.0, 1.12), 'cut'), (4.4, (370.0, 1095.0, 1.14), 'io'),
    (5.35, (480.0, 1095.0, 1.12), 'io'), (5.6, (540.0, 1115.0, 1.38), 'back'), (6.1, (545.0, 1115.0, 1.40), 'lin'),
    (6.1001, (590.0, 1170.0, 1.65), 'cut'), (7.25, (600.0, 1160.0, 1.78), 'lin'),
    (7.2501, (575.0, 1110.0, 1.28), 'cut'), (8.15, (590.0, 1100.0, 1.28), 'lin'),
    (8.3, (560.0, 1060.0, 1.55), 'back'), (10.25, (545.0, 1050.0, 1.68), 'lin'),
    (10.2501, (527.0, 1040.0, 2.5), 'cut'), (12.8, (527.0, 1040.0, 3.3), 'lin'),
    (12.8001, (585.0, 1140.0, 1.65), 'cut'), (13.3, (615.0, 1150.0, 2.4), 'io'), (14.0, (615.0, 1150.0, 2.5), 'lin'),
    (14.0001, (600.0, 1080.0, 1.22), 'cut'), (15.3, (605.0, 1075.0, 1.26), 'lin'),
    (15.3001, (520.0, 1085.0, 1.95), 'cut'), (18.0, (520.0, 1085.0, 2.08), 'lin'),
    (18.0001, (500.0, 960.0, 1.02), 'cut'), (19.9, (520.0, 990.0, 1.06), 'lin'),
    (20.0, (540.0, 1000.0, 1.0), 'io'), (22.0, (540.0, 980.0, 0.96), 'io'), (23.6, (540.0, 1010.0, 1.0), 'io'),
    (24.0, (520.0, 960.0, 1.08), 'io'), (24.8, (520.0, 1090.0, 1.7), 'expo'), (25.95, (530.0, 1090.0, 1.55), 'io'),
    (25.9501, (690.0, 1110.0, 1.24), 'cut'), (27.2, (650.0, 1060.0, 1.22), 'io'), (29.95, (640.0, 1050.0, 1.26), 'lin'),
    (29.9501, (540.0, 1040.0, 0.96), 'cut'), (32.9, (540.0, 1040.0, 0.98), 'lin'),
    (32.9001, (490.0, 1090.0, 1.85), 'cut'), (34.95, (490.0, 1090.0, 2.0), 'lin'),
    (34.9501, (775.0, 880.0, 2.6), 'cut'), (35.65, (775.0, 880.0, 2.75), 'lin'),
    (35.6501, (540.0, 1040.0, 0.95), 'cut'), (40.2, (540.0, 1060.0, 1.05), 'lin'),
    (40.2001, (515.0, 1090.0, 1.9), 'cut'), (41.2, (515.0, 1090.0, 2.2), 'lin'),
]

# ------------------------------------------------------------------ ZIP poses
def idle(st, tp, breathe=1.0):
    b = per(tp, 0.5)
    st['sy'] *= 1 + 0.018 * b * breathe
    st['sx'] *= 1 - 0.010 * b * breathe
    st['ant'] += 0.07 * per(tp, 1.5)
    ph = tp % 3.0
    st['blink'] = max(st['blink'], clamp(1 - abs(ph - 2.9) / 0.06))
    return st


def rest_arms(st):
    st['armL'] = 0.18
    st['armR'] = 0.18
    st['armL_len'] = st['armR_len'] = 60.0
    st['point'] = 0.0
    return st


HOOK_X = 520.0


def hook_glove(t):
    trx = 2.2 * per(t, 9.0) + 1.2 * per(t, 14.0, 1.0)
    tr_y = 1.8 * per(t, 11.0, 2.0) + 1.0 * per(t, 17.0)
    return (619.6 + trx, 1119.7 + tr_y)


def hook_zip(t):
    st = zip_state(x=HOOK_X, facing=1, eye_sc=1.45, eye_mode='wide', mouth_mode='nervous', sweat=1.0, point=1.0)
    dart = 0.5 + 0.5 * math.tanh(3.5 * per(t, 1 / 1.2))
    st['lookx'] = 0.9
    st['looky'] = lerp(-0.9, 0.8, dart)
    st['armL'] = 0.25 + 0.06 * per(t, 2.0)
    st['ant'] = 0.05 * per(t, 3.0)
    set_reach(st, 'R', hook_glove(t), finger=0.45)
    st['sy'] *= 1 + 0.02 * per(t, 2.0)
    st['sx'] *= 1 - 0.01 * per(t, 2.0)
    return st


def walk_pose(st, ph, amp=0.5):
    st['legL'] = amp * math.sin(ph)
    st['legR'] = -amp * math.sin(ph)
    st['armL'] = 0.15 - 0.45 * math.sin(ph)
    st['armR'] = 0.15 + 0.45 * math.sin(ph)
    st['bodyy'] = -5 * abs(math.sin(ph))
    return st


def trip_state(s):
    u = prog(s, 7.55, 8.15)
    st = zip_state(x=540 + 25 * u, facing=1, pivot=(0.0, 0.0))
    st['rot'] = 0.55 * ease_in(prog(s, 7.62, 8.15)) - 0.06 * math.sin(PI * prog(s, 7.55, 7.68))
    st['armR'] = 1.2 + 1.0 * ease_out(u)
    st['armL'] = 1.0 + 1.0 * ease_out(u)
    st['legR'] = -0.7 * ease_out(u)
    st['legL'] = 0.25 * u
    st['eye_sc'] = 1.0 + 1.0 * ease_out(u)
    st['eye_mode'] = 'wide'
    st['mouth_mode'] = 'open'
    st['mouth'] = 0.5
    st['lookx'] = 0.8
    st['looky'] = 0.5
    st['ant'] = -0.3 * u
    return st


G0 = zip_local_to_world(trip_state(8.15), ANT_TIP)
HANG_G = (500.0, 942.0)


def hang_g(s):
    return lerp(G0, HANG_G, ease_out(prog(s, 8.15, 9.0)))


def zip_story(s, tp):
    behind = False
    if s < 3.0:
        st = hook_zip(s)
        if s >= 0.55:
            w_look = smooth(prog(s, 1.0, 1.25)) * (1 - smooth(prog(s, 2.1, 2.25)))
            st['lookx'] = lerp(st['lookx'], -0.9, w_look)
            st['looky'] = lerp(st['looky'], -0.5, w_look)
            pop = spring(s - 2.23, 2.5, 5) if s > 2.23 else 0.0
            st['eye_sc'] = 1.45 + 1.55 * pop * (1 - smooth(prog(s, 2.6, 2.95)))
            if s > 2.23:
                st['eye_mode'] = 'wide'
                st['lookx'] = lerp(st['lookx'], -0.2, smooth(prog(s, 2.23, 2.35)))
                st['looky'] = lerp(st['looky'], 0.1, smooth(prog(s, 2.23, 2.35)))
                st['mouth_mode'] = 'open' if s < 2.6 else 'grin'
                st['mouth'] = 0.8
                st['ant'] += 0.5 * wobble(s - 2.23, 3, 3)
            if s >= 2.6:
                w = ease_io(prog(s, 2.6, 2.95))
                rest = rest_arms(dict(st))
                st['armR'] = lerp(st['armR'], rest['armR'], w)
                st['armR_len'] = lerp(st['armR_len'], 60, w)
                st['point'] = 1 - w
        return st, behind
    if s < 4.4:   # walk away whistling
        u = prog(s, 3.0, 4.4)
        st = zip_state(x=lerp(520, 270, smooth(u)), facing=-1, mouth_mode='o', mouth=0.3 + 0.2 * per(s, 4.0),
                       eye_mode='normal', lid=0.45, lookx=0.3, looky=-0.7)
        walk_pose(st, TAU * 2.2 * (s - 3.0))
        st['rot'] = 0.04 * math.sin(TAU * 2.2 * (s - 3.0))
        st['pivot'] = (0.0, 0.0)
        return idle(st, tp), behind
    if s < 5.45:  # moonwalk back
        u = prog(s, 4.4, 5.45)
        ph = TAU * 2.6 * (s - 4.4)
        st = zip_state(x=lerp(270, 465, smooth(u)), facing=-1, mouth_mode='smile', lid=0.5, lookx=-1.0, looky=0.4,
                       eye_mode='normal', pivot=(0.0, 0.0), rot=-0.07)
        st['legL'] = -0.35 * max(0, math.sin(ph))
        st['legR'] = -0.35 * max(0, -math.sin(ph))
        st['bodyy'] = -3 * abs(math.sin(ph))
        st['armL'] = -0.5
        st['armR'] = 0.7 + 0.25 * math.sin(ph)
        return idle(st, tp), behind
    if s < 6.1:   # blocked! startle
        st = zip_state(x=465, facing=1, sweat=0.8, eye_mode='wide', lookx=0.9, looky=-0.1)
        u = s - 5.47
        st['eye_sc'] = 1.6 + 1.4 * max(0, wobble(u + 0.06, 1.2, 3.5)) if u > 0 else 1.0
        st['y'] = GROUND - 45 * math.sin(PI * prog(s, 5.47, 5.78))
        if s > 5.78:
            q = s - 5.78
            st['sy'] = 1 - 0.18 * math.exp(-8 * q) * math.cos(TAU * 3 * q)
            st['sx'] = 1 + 0.12 * math.exp(-8 * q) * math.cos(TAU * 3 * q)
        st['mouth_mode'] = 'open' if s < 5.75 else 'grin'
        st['mouth'] = 0.7
        st['armL'] = st['armR'] = 0.18 + 1.6 * math.sin(PI * prog(s, 5.47, 5.9))
        st['ant'] = 0.5 * wobble(s - 5.47, 3, 3)
        return idle(st, tp), behind
    if s < 7.25:  # shoe-tie gag
        k = smooth(prog(s, 6.1, 6.25))
        st = zip_state(x=545, facing=1, kneel=k, eye_mode='side', lookx=1.0, looky=0.4, sweat=0.6,
                       mouth_mode='o', mouth=0.3)
        st['armL'] = 0.7 + 0.15 * per(s, 5.0)
        st['armL_len'] = 52
        rest = (600.0, 1250.0)
        sneak = ease_io(prog(s, 6.35, 6.95))
        back = ease_out(prog(s, 7.17, 7.32))
        tgt = lerp(lerp(rest, (612.0, 1128.0), sneak), rest, back)
        set_reach(st, 'R', tgt, finger=-0.2)
        st['point'] = sneak * (1 - back)
        if s > 7.15:
            st['eye_mode'] = 'wide'
            st['eye_sc'] = 1.0 + 1.3 * max(0, wobble(s - 7.1, 1.2, 3))
            st['lookx'], st['looky'] = 0.6, -0.7
            st['mouth_mode'] = 'grin'
        return idle(st, tp), behind
    if s < 7.55:  # stand up innocently
        k = 1 - smooth(prog(s, 7.25, 7.45))
        st = zip_state(x=540, facing=1, kneel=k, mouth_mode='smile', lookx=0.5, looky=-0.8, eye_mode='normal')
        return idle(st, tp), behind
    if s < 8.15:  # the "accidental" trip
        return trip_state(s), behind
    # dangling from the antenna
    se = min(s, FREEZE[0]) if s < FREEZE[1] else s
    if se < 12.8:
        G = hang_g(se)
        u = se - 8.15
        rot = 0.55 * math.exp(-1.8 * u) * math.cos(TAU * 1.1 * u) * (1 - smooth(prog(se, 9.6, 10.2)))
        st = zip_state(facing=1, pivot=ANT_TIP, rot=rot, eye_mode='wide', eye_sc=1.7, lookx=0.1, looky=-1.0,
                       sweat=0.7)
        st['x'] = G[0] - ANT_TIP[0]
        st['y'] = G[1] - ANT_TIP[1]
        st['legL'] = 0.25 * per(tp, 1.5)
        st['legR'] = -0.25 * per(tp, 1.5, 0.7)
        st['ant'] = 0.0
        talk = vo_env('z_looking', se)
        if vo_active('z_looking', se, 0.05):
            st['mouth_mode'] = 'talk'
            st['mouth'] = talk
            st['armL'] = 1.4 + 0.3 * talk
            st['armR'] = 1.5 + 0.3 * talk
            st['looky'] = -0.8
            wt = word_time('z_looking', 2)
            st['eye_sc'] = 1.7 + 1.2 * max(0, wobble(se - wt + 0.05, 1.0, 3.5))
        else:
            st['mouth_mode'] = 'open' if se < 8.55 else 'grin'
            st['mouth'] = 0.5
            st['armL'] = st['armR'] = 1.2
        if se > 10.17:   # guilty side-eye at the button (freeze-frame face)
            w = smooth(prog(se, 10.17, 10.25))
            st['eye_mode'] = 'side'
            st['lookx'] = lerp(st['lookx'], 1.0, w)
            st['looky'] = lerp(st['looky'], 0.9, w)
            st['eye_sc'] = 1.4
            st['sweat'] = 1.0
            st['mouth_mode'] = 'grin'
            st['armL'] = st['armR'] = 0.6
        if not (FREEZE[0] <= s < FREEZE[1]):
            st = idle(st, tp, 0.5)
        return st, behind
    if s < 14.0:  # drop, anticipation, PRESS
        y = lerp(HANG_G[1] - ANT_TIP[1], GROUND, ease_in(prog(s, 12.8, 12.97)))
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], y=y, facing=1, eye_mode='side', lookx=1.0, looky=0.9, sweat=1.0,
                       mouth_mode='grin', eye_sc=1.4)
        if s > 12.97:
            q = s - 12.97
            st['sy'] = 1 - 0.2 * math.exp(-9 * q) * math.cos(TAU * 3 * q)
            st['sx'] = 1 + 0.14 * math.exp(-9 * q) * math.cos(TAU * 3 * q)
        rest = (585.0, 1240.0)
        up = ease_out(prog(s, 13.0, 13.24))
        down = ease_in(prog(s, 13.26, 13.32))
        back = ease_io(prog(s, 13.62, 13.95))
        tgt = lerp(rest, (618.0, 1100.0), up)
        tgt = lerp(tgt, (619.6, 1142.7), down)
        tgt = lerp(tgt, rest, back)
        set_reach(st, 'R', tgt, finger=0.45)
        st['point'] = min(up, 1 - back)
        if 13.0 < s < 13.22:
            st['eye_mode'] = 'normal'
            st['lookx'], st['looky'] = -0.3, 0.1   # glance at camera
        if 13.3 < s < 13.65:
            st['squint'] = 1.0
        st['ant'] = 0.3 * wobble(s - 13.32, 3, 4)
        return idle(st, tp), behind
    if s < 18.0:  # ...nothing happens
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], facing=1, eye_mode='normal', eye_sc=1.2, sweat=0.5,
                       mouth_mode='flat')
        if s < 14.6:
            st['lookx'], st['looky'] = 1.0, 0.8
        elif s < 15.3:
            st['lookx'], st['looky'] = 1.0, -0.8
            st['eye_mode'] = 'side'
        else:
            st['lookx'], st['looky'] = -0.25, 0.05
            talk = vo_env('z_seefine', s)
            st['mouth_mode'] = 'talk' if vo_active('z_seefine', s) else 'grin'
            st['mouth'] = talk
            st['squint'] = 1.0 if s < 16.2 else 0.0
            shrug = spring(s - 15.35, 2.0, 4)
            st['armL'] = 0.18 + 0.9 * shrug
            st['armR'] = 0.18 + 0.9 * shrug
            st['sweat'] = 1.0
            st['eye_sc'] = 1.25
        return idle(st, tp), behind
    if s < 20.0:  # moon pops
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], facing=1, eye_mode='wide', lookx=-0.6, looky=-1.0, sweat=0.8)
        u = s - (POP + 0.05)
        st['eye_sc'] = 1.2 + (1.8 * max(0.0, 1 - 0.6 * smooth(prog(s, 19.0, 19.9)) - 0.3 * wobble(u, 2, 3)) if u > 0 else 0)
        st['mouth_mode'] = 'open' if u > 0 and s < 19.5 else 'flat'
        st['mouth'] = 1.0
        st['y'] = GROUND - 50 * math.sin(PI * prog(s, POP + 0.05, POP + 0.4))
        st['armL'] = st['armR'] = 0.18 + 2.2 * math.sin(PI * prog(s, POP + 0.05, POP + 0.6)) ** 0.6
        st['ant'] = 0.6 * wobble(u, 3, 3)
        return idle(st, tp), behind
    if s < 24.0:  # gravity flips
        fp = clamp(spring(s - FLIP, 1.1, 5.5), 0, 1.25) * (1 - ease_in(prog(s, 23.3, 23.65)))
        lift = 230 * smooth(prog(s, FLIP, FLIP + 0.8)) * (1 - ease_in(prog(s, 23.3, 23.65))) + 12 * per(tp, 0.5)
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], y=GROUND - lift, facing=1, flip=fp, eye_mode='wide', eye_sc=2.0,
                       mouth_mode='open', mouth=0.6, sweat=0.9, lookx=0.3, looky=0.3)
        st['armL'] = 1.3 + 0.6 * per(tp, 1.5)
        st['armR'] = 1.3 + 0.6 * per(tp, 1.5, PI)
        st['legL'] = 0.4 * per(tp, 1.5, 1.0)
        st['legR'] = 0.4 * per(tp, 1.5, 1.0 + PI)
        if s > WHY:
            st['looky'] = 1.0   # local "down" = world up while upside down
            st['lookx'] = 0.0
            st['eye_sc'] = 2.6
        if s > 23.65:
            q = s - 23.65
            st['y'] = GROUND
            st['flip'] = 0
            st['sy'] = 1 - 0.25 * math.exp(-8 * q) * math.cos(TAU * 3 * q)
            st['sx'] = 1 + 0.18 * math.exp(-8 * q) * math.cos(TAU * 3 * q)
            st['looky'], st['lookx'] = -1.0, 0.2
            st['eye_sc'] = 1.5
            st['armL'] = st['armR'] = 0.3
            st['legL'] = st['legR'] = 0
        return idle(st, tp, 0.4), behind
    if s < 26.0:  # moon falls -> BONK
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], facing=1, eye_mode='wide', lookx=0.1, looky=-1.0, sweat=1.0)
        st['eye_sc'] = 1.5 + 1.5 * ease_out(prog(s, 24.1, 24.5))
        st['mouth_mode'] = 'open'
        st['mouth'] = 1.0
        if s >= BONK:
            q = s - BONK
            st['sy'] = 1 - 0.42 * math.exp(-5 * q) * math.cos(TAU * 2.2 * q)
            st['sx'] = 1 + 0.30 * math.exp(-5 * q) * math.cos(TAU * 2.2 * q)
            st['eye_mode'] = 'x'
            st['eye_sc'] = 1.4
            st['dizzy'] = clamp(1 - prog(s, 25.6, 25.95)) * 1.0
            st['mouth_mode'] = 'nervous'
            st['ant'] = 0.7 * wobble(q, 2.5, 2.5)
            st['rot'] = 0.12 * math.sin(TAU * 1.3 * q) * math.exp(-1.5 * q)
        return idle(st, tp), behind
    if s < 30.0:
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], facing=1, eye_mode='wide', lookx=1.0, looky=0.2, sweat=1.0)
        u = s - (SPROUT + 0.25)
        st['eye_sc'] = 1.3 + 1.7 * (max(0, 1 - 0.5 * smooth(prog(s, 27.0, 27.4))) if u > 0 else 0)
        st['mouth_mode'] = 'open' if 0 < u < 1.0 else 'nervous'
        st['mouth'] = 1.0
        if s > 27.2:
            st['eye_mode'] = 'side'
            st['lookx'], st['looky'] = 1.0, -0.8
            st['eye_sc'] = 1.4
        st['ant'] = 0.4 * wobble(u, 3, 3)
        return idle(st, tp), behind
    # ---- meltdown
    if s < 30.6:
        st = zip_state(x=HANG_G[0] - ANT_TIP[0], facing=1, eye_mode='wide', eye_sc=3.0, mouth_mode='scream',
                       mouth=1.0, sweat=1.0, lookx=0.2, looky=0.6)
        st['y'] = GROUND - 70 * math.sin(PI * prog(s, 30.02, 30.45))
        st['armL'] = st['armR'] = 2.7
        return idle(st, tp), behind

    def run(s, t0, speed):
        th = TAU * speed * (s - t0) + PI / 2
        st = zip_state(x=560 + 255 * math.cos(th), y=GROUND + 26 * math.sin(th),
                       facing=-1 if math.sin(th) > 0 else 1, sc=1 + 0.05 * math.sin(th), eye_mode='wide',
                       eye_sc=2.8, mouth_mode='scream', mouth=0.85 + 0.15 * per(s, 6.0), sweat=1.0,
                       lookx=0.6, looky=-0.2, pivot=(0.0, 0.0), rot=0.22)
        walk_pose(st, TAU * 4.5 * (s - t0), 0.7)
        st['armL'] = 2.6 + 0.4 * per(s, 6.0)
        st['armR'] = 2.7 + 0.4 * per(s, 6.0, PI)
        return st, math.sin(th) < 0

    if s < 32.9:
        st, behind = run(s, 30.6, 0.9)
        return idle(st, tp, 0.3), behind
    if s < 35.65:
        st = zip_state(x=470 + 3 * per(s, 17.0), facing=1, eye_mode='wide', eye_sc=3.0, sweat=1.0,
                       lookx=-0.3, looky=0.0)
        talk = vo_env('z_unpress', s)
        st['mouth_mode'] = 'talk' if vo_active('z_unpress', s) else 'scream'
        st['mouth'] = max(0.35, talk)
        st['armL'] = 2.75 + 0.15 * per(s, 8.0)
        st['armR'] = 2.75 + 0.15 * per(s, 8.0, 1.0)
        st['armL_len'] = st['armR_len'] = 66
        st['ant'] = 0.25 * per(s, 7.0)
        return idle(st, tp, 0.3), behind
    if s < 40.2:
        st, behind = run(s, 35.65, 1.15)
        return idle(st, tp, 0.3), behind
    st = zip_state(x=500 + 2.5 * per(s, 13.0), facing=1, eye_mode='wide', eye_sc=3.0, mouth_mode='open', mouth=1.0,
                   sweat=1.0, lookx=-0.3, looky=0.0)
    st['armL'] = st['armR'] = 0.9 + 0.2 * per(s, 9.0)
    st['legL'], st['legR'] = -0.15, 0.15
    return idle(st, tp, 0.3), behind


# ------------------------------------------------------------------ COMPUTER poses
HOOK_COMP = (318.0, 905.0)


def hook_comp(t):
    return dict(x=HOOK_COMP[0] + 6 * per(t, 0.25), y=HOOK_COMP[1] + 10 * per(t, 0.5), rot=0.04 * per(t, 0.25, 1.0),
                lookx=0.9, looky=0.55, lid=0.45, eye_sc=1.0, talk=0.0, sc=1.0, sx=1.0, sy=1.0, grab=None)


def comp_story(s, tp):
    se = min(s, FREEZE[0]) if FREEZE[0] <= s < FREEZE[1] else s
    c = hook_comp(tp)
    bob = 10 * per(tp, 0.5)
    if se < 3.0:
        c['talk'] = vo_env('c_dont', se)
        if se > 2.2:
            c['lid'] = 0.3
        return c
    def at(x, y):
        c['x'], c['y'] = x, y + bob
    if se < 5.3:
        p = lerp(HOOK_COMP, (395.0, 860.0), ease_io(prog(se, 3.0, 3.8)))
        at(*p)
        c['lookx'], c['looky'] = -0.6, 0.6
        return c
    if se < 6.0:
        u = ease_out(prog(se, 5.3, 5.45))
        p = lerp((395.0, 860.0), (612.0, 1062.0), u)
        at(*p)
        if se < 5.45:
            c['sx'], c['sy'] = 1.25, 0.82
        else:
            q = se - 5.45
            c['sx'] = 1 - 0.15 * math.exp(-7 * q) * math.cos(TAU * 3 * q)
            c['sy'] = 1 + 0.15 * math.exp(-7 * q) * math.cos(TAU * 3 * q)
        c['lookx'], c['looky'] = -1.0, 0.2
        c['lid'] = 0.5
        c['talk'] = vo_env('c_sign', se)
        return c
    if se < 7.6:
        p = lerp((592.0, 1080.0), (720.0, 935.0), ease_io(prog(se, 6.0, 6.5)))
        p = lerp(p, (652.0, 1078.0), ease_out(prog(se, 7.02, 7.15)))
        at(*p)
        c['lookx'], c['looky'] = -0.8, 0.8
        c['lid'] = 0.6 if se > 7.15 else 0.5
        c['talk'] = vo_env('c_sign', se)
        return c
    if se < 8.15:
        tgt = (G0[0], G0[1] - 95)
        p = lerp((652.0, 1078.0), tgt, ease_io(prog(se, 7.6, 8.1)))
        at(*p)
        c['lookx'], c['looky'] = -0.5, 0.9
        c['talk'] = vo_env('c_sign', se)
        return c
    if se < 12.8:
        G = hang_g(se)
        c['x'], c['y'] = G[0], G[1] - 95
        c['grab'] = G
        c['lookx'], c['looky'] = 0.0, 1.0
        c['lid'] = 0.55
        return c
    if se < 18.0:
        p = lerp((HANG_G[0], HANG_G[1] - 95), (720.0, 935.0), ease_out(prog(se, 12.8, 13.4)))
        at(*p)
        c['lookx'], c['looky'] = -0.8, 0.8
        c['lid'] = 0.55
        if 13.3 < se < 14.6:
            c['lookx'], c['looky'] = -0.7, 1.0
        if 14.6 <= se < 15.3:
            c['lookx'], c['looky'] = -1.0, 0.6
            c['lid'] = 0.65
        if se >= 15.3:
            c['lid'] = 0.72
        return c
    if se < 20.0:
        at(720.0, 935.0)
        c['lookx'], c['looky'] = -0.8, -1.0
        c['lid'] = 0.2 if se > POP else 0.6
        c['eye_sc'] = 1.25 if se > POP else 1.0
        return c
    if se < 30.0:
        p = lerp((720.0, 935.0), (745.0, 865.0), ease_io(prog(se, 20.0, 20.6)))
        at(*p)
        r = PI * clamp(spring(se - FLIP, 1.0, 5.0), 0, 1.2)
        if se > 29.55:
            r = PI + PI * ease_back(prog(se, 29.55, 29.95))
        c['rot'] = r
        c['lookx'], c['looky'] = 0.8, -0.6   # (flipped) looking at Zip
        c['lid'] = 0.5
        c['talk'] = vo_env('c_this', se)
        if se < 27.0:
            c['lookx'], c['looky'] = 0.3, 0.9
        return c
    p = (770.0 + 2.5 * per(se, 15.0), 870.0)
    at(*p)
    c['lid'] = 0.55
    c['lookx'], c['looky'] = -0.6, 0.6
    if 34.9 < se < 35.65:
        c['lookx'], c['looky'] = -0.15, 0.1
        c['talk'] = vo_env('c_youdont', se)
        c['lid'] = 0.5
    if se > 40.2:
        c['lid'] = 0.0
        c['eye_sc'] = 1.35
    return c


# ------------------------------------------------------------------ world state for the story
def shake_at(s):
    sx = sy = 0.0
    for t0, dur, amp in ((POP, 0.35, 14), (FLIP, 0.4, 10), (23.65, 0.3, 12), (BONK, 0.6, 30), (SPROUT, 0.3, 10),
                         (CRACK, 0.9, 22), (SHATTER - 0.02, 0.1, 0)):
        u = s - t0
        if 0 <= u < dur:
            a = amp * (1 - u / dur) ** 2
            sx += a * math.sin(TAU * 31 * u + t0)
            sy += a * math.cos(TAU * 23 * u + 2 * t0)
    if 30.0 <= s < 41.2:
        a = 3 + 7 * prog(s, 30.5, 41.0)
        sx += a * per(s, 19.0)
        sy += a * per(s, 23.0, 1.0)
    return (sx, sy)


def story_world(s):
    frozen = FREEZE[0] <= s < FREEZE[1]
    so = FREEZE[0] if frozen else s
    tp = so
    W = dict(cam=keyed(s, STORY_CAM), shake=shake_at(so), tp=tp, s=so, roll=0.0)
    W['zip'], W['zip_behind'] = zip_story(s, tp)
    W['comp'] = comp_story(s, tp)
    # button
    press = ease_in(prog(so, 13.26, 13.32)) * (1 - ease_out(prog(so, 13.62, 13.8)))
    W['press'] = press
    W['glow'] = 1.0 + 0.8 * smooth(prog(so, 18.0, 19.0))
    W['sign_rot'] = (0.02 * per(tp, 0.5) + 0.12 * wobble(so - BOOP, 2.2, 2.5) + 0.16 * wobble(so - BONK, 2.6, 2.5)
                     + 0.2 * wobble(so - CRACK, 2.0, 1.5) + 0.06 * wobble(so - 5.47, 2.5, 3)
                     + (0.04 * per(so, 3.0) * prog(so, 30, 31) if so >= 30 else 0))
    W['b2'] = ease_back(prog(so, SPROUT, SPROUT + 0.5), 2.4) if so >= SPROUT else 0.0
    W['moon1'] = so
    W['moon2'] = so
    W['why'] = so
    fp = 0.0
    if FLIP <= so < 24.0:
        fp = clamp(spring(so - FLIP - 0.05, 1.0, 5.0), 0, 1.2) * (1 - ease_in(prog(so, 23.3, 23.65)))
    W['flip'] = fp
    W['flift'] = (smooth(prog(so, FLIP, FLIP + 0.9)) * (1 - ease_in(prog(so, 23.3, 23.65)))) if FLIP <= so < 24 else 0.0
    W['red'] = smooth(prog(so, CRACK, CRACK + 0.8))
    W['crack'] = prog(so, CRACK, CRACK + 0.3)
    W['gfloat'] = smooth(prog(so, 30.3, 32.0))
    W['countdown'] = so
    W['freeze'] = frozen
    W['freeze_u'] = s - FREEZE[0] if frozen else 0
    return W


# ------------------------------------------------------------------ drawing the world
def draw_sky(ctx, W):
    red = W.get('red', 0.0)
    space = W.get('space', 0.0)
    top = mix(SKY_TOP, RED_TOP, red)
    bot = mix(SKY_BOT, RED_BOT, red)
    ctx.set_source_rgb(*mix(top, bot, 0.5))
    ctx.paint()
    ctx.save()
    apply_layer(ctx, W, 0.12)
    for tri, y01, jit in SKY:
        c = mix(top, bot, y01)
        c = tuple(clamp(v + jit) for v in c)
        poly_fill(ctx, tri, c)
        ctx.set_source_rgb(*c)
        ctx.set_line_width(1.0)
        path(ctx, tri)
        ctx.stroke()
    ctx.restore()


def star_pts(x, y, r):
    pts = []
    for k in range(8):
        rr = r if k % 2 == 0 else r * 0.38
        a = k * PI / 4
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return pts


def draw_stars(ctx, W, t):
    s = W['why'] if W.get('why') is not None else -1
    ctx.save()
    apply_layer(ctx, W, 0.15)
    why_on = {}
    if s >= WHY:
        for k, i in enumerate(WHY_IDX):
            u = s - (WHY + 0.012 * k)
            why_on[i] = (ease_back(prog(u, 0, 0.7), 1.4), WHY_TGT_SKY[k])
    for i, st in enumerate(STARS):
        tw = 0.6 + 0.4 * per(t, st['hz'], st['ph'])
        x, y, r = st['x'], st['y'], st['r'] * tw
        col = (1.0, 0.97, 0.8)
        if i in why_on:
            w, tgt = why_on[i]
            x, y = lerp((x, y), tgt, w)
            r = lerp(r, 9.5 * (0.85 + 0.15 * tw), clamp(w))
            col = mix(col, (1.0, 0.95, 0.45), clamp(w))
        if r > 4.5:
            poly_fill(ctx, ngon(x, y, r * 1.8, r * 1.8, 6), col, 0.12)
        poly_fill(ctx, star_pts(x, y, r), col)
    ctx.restore()


WHY_TGT_SKY = WHY_PTS


def moon_poly(cx, cy, r, seed):
    rr = random.Random(seed)
    return [(cx + r * rr.uniform(0.92, 1.05) * math.cos(TAU * i / 9 + 0.2),
             cy + r * rr.uniform(0.92, 1.05) * math.sin(TAU * i / 9 + 0.2)) for i in range(9)]


MOON1 = (215.0, 590.0, 72.0, hexc('c7b3ff'))
MOON2 = (835.0, 430.0, 46.0, hexc('8ff0d8'))


def moon1_pos(t):
    return (MOON1[0] + 14 * per(t, 1 / 60), MOON1[1] + 7 * per(t, 1 / 30))


def moon2_pos(t):
    return (MOON2[0] - 10 * per(t, 1 / 60, 1.0), MOON2[1] + 6 * per(t, 1 / 20))


def draw_moon(ctx, cx, cy, r, col, seed, sc=1.0, rot=0.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    ctx.scale(sc, sc)
    pts = moon_poly(0, 0, r, seed)
    facet_poly(ctx, pts, col, lw=3, center=(-r * 0.2, -r * 0.2), split=0.1)
    # craters
    for (dx, dy, cr) in ((0.3, 0.1, 0.22), (-0.25, 0.35, 0.14), (0.05, -0.4, 0.12)):
        poly_fill(ctx, ngon(dx * r, dy * r, cr * r, cr * r, 6), mix(col, SHADOW, 0.3), 0.9)
    ctx.restore()


def draw_moons(ctx, W, t):
    s = W.get('moon1', -1)
    ctx.save()
    apply_layer(ctx, W, 0.25)
    mx, my = moon1_pos(t)
    if s < POP:
        inflate = 1 + 0.28 * ease_in(prog(s, POP - 0.35, POP)) + 0.04 * math.sin(TAU * 9 * max(0, s - (POP - 0.35)))
        draw_moon(ctx, mx, my, MOON1[2], MOON1[3], 1, inflate)
    else:
        u = s - POP
        if u < 1.2:
            # balloon pop burst + shards + limp scrap
            a = clamp(1 - u / 0.4)
            for k in range(10):
                ang = TAU * k / 10 + 0.2
                r0, r1 = 60 + 260 * ease_out(u / 0.4), 95 + 330 * ease_out(u / 0.4)
                poly_stroke(ctx, [(mx + r0 * math.cos(ang), my + r0 * math.sin(ang)),
                                  (mx + r1 * math.cos(ang), my + r1 * math.sin(ang))], (1, 1, 0.9), 7 * a + 0.1, a,
                            closed=False)
            for k in range(12):
                ang = TAU * k / 12 + 0.5
                d = 40 + 320 * ease_out(u / 0.8)
                px, py = mx + d * math.cos(ang), my + d * math.sin(ang) + 300 * u * u
                ctx.save()
                ctx.translate(px, py)
                ctx.rotate(u * 8 + k)
                facet_poly(ctx, [(-12, -8), (14, -4), (0, 12)], MOON1[3], lw=2, alpha=clamp(1 - u / 1.2))
                ctx.restore()
            if u < 0.1:
                poly_fill(ctx, ngon(mx, my, 110, 110, 10), (1, 1, 1), 1 - u / 0.1)
    s2 = W.get('moon2', -1)
    m2x, m2y = moon2_pos(t)
    if s2 < MOONFALL:
        draw_moon(ctx, m2x, m2y, MOON2[2], MOON2[3], 2, 1 + 0.08 * max(0, wobble(s2 - (MOONFALL - 0.4), 5, 2)))
    ctx.restore()


def moon2_world(W, t, zst):
    """falling / bouncing moon drawn in screen space (returns centre, radius, rot) or None"""
    s = W.get('moon2', -1)
    if s < MOONFALL or s > 25.9:
        return None
    head = w2s(W, zip_local_to_world(zst, (0, -292)))
    z = W['cam'][2]
    if s < BONK:
        u = ease_in(prog(s, MOONFALL, BONK))
        start = w2s(W, moon2_pos(t), 0.25)
        zs = 1 + (z - 1) * 0.25
        end = (head[0], head[1] - 44 * z)
        return lerp(start, end, u), lerp(MOON2[2] * zs, 48 * z, u), u * 3
    q = s - BONK
    hx, hy = w2s(W, zip_local_to_world(zip_state(x=zst['x'], y=GROUND), (0, -292)))
    x = hx + 420 * q * z
    y = hy - 44 * z - (700 * q - 1300 * q * q) * z
    return (x, y), 48 * z, 3 + q * 9


def draw_mid(ctx, W, t):
    red = W.get('red', 0.0)
    ctx.save()
    apply_layer(ctx, W, 0.55)
    base = mix(hexc('3a1f63'), hexc('5a1424'), red)
    for (x, w, h, lean) in MOUNTAINS:
        peak = (x + w / 2 + lean * w, GROUND - h)
        L, M, D = tones(base)
        poly_fill(ctx, [(x, GROUND + 40), peak, (x + w / 2 + lean * w * 0.4, GROUND + 40)], M)
        poly_fill(ctx, [(x + w / 2 + lean * w * 0.4, GROUND + 40), peak, (x + w, GROUND + 40)], D)
        poly_fill(ctx, [peak, (peak[0] - w * 0.12, peak[1] + h * 0.25), (peak[0] + w * 0.03, peak[1] + h * 0.2)], L)
    ctx.restore()
    ctx.save()
    apply_layer(ctx, W, 0.75)
    for (x, h, w, col, lean) in MID_CRYSTALS:
        draw_crystal(ctx, x, GROUND + 10, h, w, mix(col, (0.9, 0.2, 0.2), red * 0.5), lean)
    ctx.restore()


def draw_ground(ctx, W, t):
    g = W.get('gfloat', 0.0)
    red = W.get('red', 0.0)
    if g > 0:
        ctx.set_source_rgb(*mix((0.05, 0.02, 0.08), (0.3, 0.03, 0.05), red))
        # the void under the ground
        pts = [(-900, GROUND - 10), (2000, GROUND - 10), (2000, 2600), (-900, 2600)]
        path(ctx, pts)
        ctx.fill()
    else:
        poly_fill(ctx, [(-900, GROUND), (2000, GROUND), (2000, 2600), (-900, 2600)], tones(hexc('6a33a8'))[1])
    for tri in GROUND_TRIS:
        pts = tri['pts']
        col = mix(tri['col'], (0.7, 0.15, 0.15), red * 0.25)
        if g > 0:
            cx = sum(p[0] for p in pts) / 3
            cy = sum(p[1] for p in pts) / 3
            dy = -g * tri['amp'] * (0.7 + 0.3 * math.sin(TAU * 0.5 * t + tri['ph']))
            rot = g * tri['rot'] * (1 + 0.3 * math.sin(TAU * 0.5 * t + tri['ph']))
            sc = 1 - 0.12 * g
            cr, sr = math.cos(rot), math.sin(rot)
            pts = [(cx + ((x - cx) * cr - (y - cy) * sr) * sc, cy + dy + ((x - cx) * sr + (y - cy) * cr) * sc)
                   for x, y in pts]
            poly_fill(ctx, pts, col)
            poly_stroke(ctx, pts, mix(col, INK, 0.6), 2.5)
        else:
            poly_fill(ctx, pts, col)
            ctx.set_source_rgb(*col)
            ctx.set_line_width(1.0)
            path(ctx, pts)
            ctx.stroke()
    c = W.get('crack', 0.0)
    if c > 0 and g < 0.6:
        for pts in CRACKS:
            n = max(2, int(len(pts) * c + 0.999))
            poly_stroke(ctx, pts[:n], (0.08, 0.02, 0.06), 7, 1 - g, closed=False)
            poly_stroke(ctx, pts[:n], (1.0, 0.45, 0.2), 2.5, (1 - g) * 0.9, closed=False)


def draw_props_back(ctx, W, t):
    fp = W.get('flip', 0.0)
    fl = W.get('flift', 0.0)
    for (x, h, w, col, lean) in NEAR_CRYSTALS:
        draw_crystal(ctx, x, GROUND + 6, h, w, col, lean)
    tp = W['tp']
    lift = fl * (210 + 10 * per(tp, 0.5, 0.5))
    draw_rocket(ctx, 150, GROUND, tp, rot=PI * fp, lift=lift)
    for (pts, x, col, ph) in ROCKS:
        lf = fl * (120 + 60 * math.sin(ph) + 12 * per(tp, 0.5, ph))
        draw_rock(ctx, pts, x, GROUND + 4, col, rot=PI * fp * (1 if ph % 2 < 1 else -1), lift=lf)


def dust_puff(ctx, x, y, u, scale=1.0):
    if not (0 <= u < 0.6):
        return
    a = 1 - u / 0.6
    for k in range(7):
        ang = PI + PI * k / 6
        d = (20 + 90 * ease_out(u / 0.6)) * scale
        px, py = x + d * math.cos(ang) * 1.4, y + d * math.sin(ang) * 0.5 - 10
        r = (14 + 10 * u) * scale
        facet_poly(ctx, ngon(px, py, r, r * 0.8, 5, k), (0.85, 0.78, 0.95), lw=2, alpha=a * 0.9)


def speed_lines_radial(ctx, amt, t, cx=540, cy=960, col=(1, 1, 1)):
    if amt <= 0.01:
        return
    rr = random.Random(int(t * 30))
    for k in range(34):
        ang = rr.uniform(0, TAU)
        r0 = rr.uniform(520, 760)
        w = rr.uniform(4, 14) * amt
        a1, a2 = ang - w / r0, ang + w / r0
        pts = [(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
               (cx + 1500 * math.cos(a1), cy + 1500 * math.sin(a1)),
               (cx + 1500 * math.cos(a2), cy + 1500 * math.sin(a2))]
        poly_fill(ctx, pts, col, 0.75 * amt)


def speed_lines_dir(ctx, x, y, dx, dy, amt, n=7, span=140, length=170, seed=0):
    if amt <= 0.01:
        return
    l = math.hypot(dx, dy) or 1
    ux, uy = dx / l, dy / l
    px, py = -uy, ux
    rr = random.Random(seed)
    for k in range(n):
        off = (k / (n - 1) - 0.5) * span
        sx = x + px * off - ux * rr.uniform(40, 80)
        sy = y + py * off - uy * rr.uniform(40, 80)
        L = length * rr.uniform(0.6, 1.0)
        pts = [(sx, sy), (sx - ux * L + px * 3, sy - uy * L + py * 3), (sx - ux * L - px * 3, sy - uy * L - py * 3)]
        poly_fill(ctx, pts, (1, 1, 1), 0.8 * amt)


def faceted_text(ctx, s, x, y, size, base, pop=1.0):
    if pop <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(pop, pop)
    set_font(ctx, size)
    ext = ctx.text_extents(s)
    w = ext.x_advance
    ox, oy = -w / 2, size * 0.36
    L, M, D = tones(base)
    ctx.move_to(ox + 8, oy + 10)
    ctx.text_path(s)
    ctx.set_source_rgba(0, 0, 0, 0.45)
    ctx.fill()
    ctx.move_to(ox, oy)
    ctx.text_path(s)
    ctx.set_source_rgb(*INK)
    ctx.set_line_width(size * 0.14)
    ctx.set_line_join(cairo.LINE_JOIN_MITER)
    ctx.stroke_preserve()
    ctx.set_source_rgb(*M)
    ctx.fill_preserve()
    ctx.clip()
    hh = size * 0.8
    poly_fill(ctx, [(ox - 10, oy - hh), (ox + w + 10, oy - hh), (ox - 10, oy - hh * 0.35)], L)
    poly_fill(ctx, [(ox + w + 10, oy - hh * 0.6), (ox + w + 10, oy + 10), (ox + w * 0.25, oy + 10)], D)
    for k in range(int(w / (size * 0.6)) + 1):
        xx = ox + k * size * 0.6
        poly_fill(ctx, [(xx, oy - hh), (xx + size * 0.18, oy - hh), (xx - size * 0.2, oy + 10)], L, 0.35)
    ctx.reset_clip()
    ctx.restore()


def draw_countdown(ctx, W):
    s = W.get('countdown', -1)
    if s < 31.5 or s >= SHATTER:
        return
    hdr = ease_back(prog(s, 31.5, 31.8), 2.0)
    faceted_text(ctx, "UNIVERSE RESET IN", 470, 330, 66, hexc('ffd23f'), hdr)
    cur = None
    for t0, txt in COUNT:
        if s >= t0:
            cur = (t0, txt)
    if cur:
        u = s - cur[0]
        pop = 1.6 - 0.6 * ease_back(prog(u, 0, 0.25), 2.5) if u < 0.25 else 1.0
        sh = 6 * per(s, 21.0) * prog(s, 38.5, 41)
        faceted_text(ctx, cur[1], 470 + sh, 520, 230 if cur[1] != '10' else 210,
                     hexc('ff3b3b') if cur[1] in '321' else hexc('ff8a2a'), pop)


def onomatopoeia(ctx, W, t):
    s = W.get('s', -1)
    items = [(BOOP, 0.9, "boop.", (BTN_X + 75, 1130.0), 40, WHITE, 1.0),
             (POP, 0.8, "POP!", 'moon1', 120, YELLOW, 1.0),
             (BONK, 0.9, "BONK!", 'head', 120, YELLOW, 1.0),
             (SPROUT + 0.1, 0.9, "?!", (830.0, 1080.0), 110, YELLOW, 1.0),
             (CRACK, 0.9, "CRACK!", (540.0, 1340.0), 130, hexc('ff7a2a'), 1.0)]
    for t0, dur, txt, pos, size, col, _ in items:
        u = s - t0
        if not (0 <= u < dur):
            continue
        if pos is None:
            sp = (300.0, 560.0)
        elif pos == 'moon1':
            sp = w2s(W, moon1_pos(t), 0.25)
            sp = (sp[0] + 120, sp[1] + 40)
        elif pos == 'head':
            sp = w2s(W, zip_local_to_world(W['zip'], (0, -300)))
            sp = (sp[0] + 150, sp[1] - 90)
        else:
            sp = w2s(W, pos)
        hw = text_w(ctx, txt, size) / 2 + size * 0.15
        sp = (clamp(sp[0], 60 + hw, 900 - hw), clamp(sp[1], 300, 1480))
        sc = ease_back(prog(u, 0, 0.18), 2.6)
        a = 1 - prog(u, dur - 0.15, dur)
        if sc < 0.01 or a <= 0:
            continue
        ctx.save()
        ctx.translate(*sp)
        ctx.rotate(-0.12)
        ctx.scale(sc, sc)
        outlined_text(ctx, txt, 0, 0, size, col, alpha=a)
        ctx.restore()


def draw_world(ctx, W, t):
    tp = W['tp']
    draw_sky(ctx, W)
    draw_stars(ctx, W, tp)
    draw_moons(ctx, W, tp)
    draw_mid(ctx, W, tp)
    ctx.save()
    apply_layer(ctx, W, 1.0)
    draw_ground(ctx, W, tp)
    draw_props_back(ctx, W, t)
    # sign + post (behind the button)
    draw_sign(ctx, BTN_X + 10, 958, W.get('sign_rot', 0.0), tp, post_to=GROUND - 40)
    zst = W['zip']
    if W.get('zip_behind'):
        draw_zip(ctx, zst, tp)
    draw_button(ctx, BTN_X, GROUND, W.get('press', 0.0), tp, glow=W.get('glow', 1.0))
    b2 = W.get('b2', 0.0)
    if b2 > 0.001:
        draw_sign(ctx, 838, GROUND - 205 * b2, 0.05 * per(tp, 0.5, 1) + 0.15 * wobble(W['s'] - SPROUT - 0.3, 3, 3), tp,
                  text=("ALSO", "DO NOT"), sc=0.55 * b2, post_to=GROUND - 20)
        draw_button(ctx, 830, GROUND, 0.0, tp, sc=0.8, sy=b2, glow=1.0)
    # dust puffs
    s = W.get('s', -1)
    for t0, x in ((5.78, 465.0), (12.97, 560.0), (23.65, 560.0), (POP + 0.4, 560.0), (30.45, 560.0)):
        dust_puff(ctx, x, GROUND, s - t0)
    if 30.6 <= s < 32.9 or 35.65 <= s < 40.2:
        t0 = 30.6 if s < 32.9 else 35.65
        sp = 0.9 if s < 32.9 else 1.15
        for k in range(3):
            te = math.floor((s - t0) / 0.18 - k) * 0.18 + t0
            if te < t0:
                continue
            th = TAU * sp * (te - t0) + PI / 2
            dust_puff(ctx, 560 + 255 * math.cos(th), GROUND + 26 * math.sin(th), s - te, 0.6)
    if not W.get('zip_behind'):
        draw_zip(ctx, zst, tp)
    if 30.6 <= s < 32.9 or 35.65 <= s < 40.2:
        f = zst['facing']
        speed_lines_dir(ctx, zst['x'], zst['y'] - 120, f, 0.0, 0.8, n=5, span=150, length=150, seed=int(s * 10))
    c = W.get('comp')
    if c:
        if 5.3 <= s < 5.5:
            speed_lines_dir(ctx, c['x'], c['y'], 1, 0.9, 1.0, seed=3)
        if 7.0 <= s < 7.17:
            speed_lines_dir(ctx, c['x'], c['y'], -0.5, 1, 1.0, seed=4)
        draw_comp(ctx, c, tp)
    if 7.6 <= s < 8.2:
        speed_lines_dir(ctx, zst['x'] + 40, zst['y'] - 150, 1, 0.3, 0.9, seed=5)
    ctx.restore()
    m2 = moon2_world(W, tp, zst)
    if m2:
        (mx, my), r, rot = m2
        if W['s'] < BONK:
            speed_lines_dir(ctx, mx, my, 0.1, 1, 1.0, n=6, span=r * 2.2, length=220, seed=7)
        draw_moon(ctx, mx, my, MOON2[2], MOON2[3], 2, r / MOON2[2], rot)
    draw_countdown(ctx, W)
    onomatopoeia(ctx, W, tp)
    if 0.55 <= s < 1.05:
        speed_lines_radial(ctx, math.sin(PI * prog(s, 0.55, 1.05)), s)
    if 24.75 <= s < 25.0:
        speed_lines_radial(ctx, 1 - prog(s, 24.75, 25.0), s, col=YELLOW)


def freeze_fx(ctx, W):
    u = W['freeze_u']
    # desaturate + warm tint + vignette bars + flash
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_HSL_SATURATION)
    ctx.set_source_rgba(0.5, 0.5, 0.5, 0.55)
    ctx.paint()
    ctx.restore()
    ctx.set_source_rgba(1.0, 0.85, 0.5, 0.12)
    ctx.paint()
    for y0, y1 in ((0, 140), (1780, 1920)):
        poly_fill(ctx, rect_pts(0, y0, W_, y1), (0, 0, 0), 0.6)
    if u < 0.12:
        ctx.set_source_rgba(1, 1, 1, 1 - u / 0.12)
        ctx.paint()


def draw_story(ctx, s):
    W = story_world(s)
    draw_world(ctx, W, s)
    if W['freeze']:
        freeze_fx(ctx, W)
    if POP <= s < POP + 0.08:
        ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - (s - POP) / 0.08))
        ctx.paint()
    return W


# ------------------------------------------------------------------ SHATTER (41.2 - 44.6) & REWIND
_cache = {}


def pre_shatter_surface():
    if 'pre' not in _cache:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
        c = cairo.Context(surf)
        draw_story(c, SHATTER - 1e-4)
        _cache['pre'] = surf
    return _cache['pre']


def build_shards():
    rr = random.Random(9)
    cols, rows = 9, 16
    pts = {}
    for j in range(rows + 1):
        for i in range(cols + 1):
            x = i * W_ / cols
            y = j * H_ / rows
            if 0 < i < cols:
                x += rr.uniform(-40, 40)
            if 0 < j < rows:
                y += rr.uniform(-40, 40)
            pts[i, j] = (x, y)
    impact = (540.0, 1180.0)
    shards = []
    for j in range(rows):
        for i in range(cols):
            a, b, c, d = pts[i, j], pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]
            for tri in ((a, b, c), (a, c, d)) if rr.random() < 0.5 else ((a, b, d), (b, c, d)):
                cx = sum(p[0] for p in tri) / 3
                cy = sum(p[1] for p in tri) / 3
                dx, dy = cx - impact[0], cy - impact[1]
                L = math.hypot(dx, dy) or 1
                slow = rr.random() < 0.18
                v = rr.uniform(90, 220) if slow else rr.uniform(700, 2300) * (0.6 + L / 1400)
                shards.append(dict(tri=tri, c=(cx, cy), d=(dx / L, dy / L), v=v, w=rr.uniform(-5, 5) * (0.3 if slow else 1),
                                   z=rr.uniform(-0.5, 0.9), delay=L / 5000.0))
    return shards


SHARDS = build_shards()


def draw_space(ctx, t, red=0.0):
    ctx.set_source_rgb(*mix((0.04, 0.03, 0.11), (0.12, 0.02, 0.05), red))
    ctx.paint()
    for (x, y, r, hz, ph) in SCREEN_STARS:
        tw = 0.6 + 0.4 * per(t, hz, ph)
        poly_fill(ctx, star_pts(x, y, r * tw), (1, 0.97, 0.85), 0.9)


def draw_shatter(ctx, u, t):
    draw_space(ctx, t, red=clamp(1 - u / 1.5))
    pre = pre_shatter_surface()
    for sh in SHARDS:
        uu = max(0.0, u - sh['delay'])
        dist = sh['v'] * (1 - math.exp(-1.1 * uu)) / 1.1
        ox, oy = sh['d'][0] * dist, sh['d'][1] * dist
        rot = sh['w'] * uu
        sc = max(0.05, 1 + sh['z'] * uu * 0.6)
        cx, cy = sh['c']
        ctx.save()
        ctx.translate(cx + ox, cy + oy)
        ctx.rotate(rot)
        ctx.scale(sc, sc)
        ctx.translate(-cx, -cy)
        path(ctx, sh['tri'])
        ctx.save()
        ctx.clip_preserve()
        ctx.set_source_surface(pre, 0, 0)
        ctx.paint()
        ctx.restore()
        if u > 0:
            ctx.set_source_rgba(1, 1, 1, 0.55 * clamp(u * 8))
            ctx.set_line_width(2.5 / sc)
            ctx.stroke()
        else:
            ctx.new_path()
        ctx.restore()
    # core burst
    if 0 <= u < 0.5:
        a = 1 - u / 0.5
        r = 80 + 900 * ease_out(u / 0.5)
        poly_fill(ctx, ngon(540, 1180, r, r, 14, u), (1.0, 0.75, 0.3), 0.35 * a)
        poly_stroke(ctx, ngon(540, 1180, r, r, 14, u), (1, 1, 0.9), 18 * a + 0.1, a)
    if u < 0.14:
        ctx.set_source_rgba(1, 1, 1, 1 - u / 0.14)
        ctx.paint()


def rewind_map(t):
    p = (t - REWIND[0]) / (REWIND[1] - REWIND[0])
    if p < 0.36:
        return SHATTER + 3.2 * (1 - ease_io(p / 0.36))
    q = (p - 0.36) / 0.64
    return SHATTER - (SHATTER - 12.97) * ease_io(q)


SCAN = None


def vhs(ctx, src, t, amt, label=True):
    global SCAN
    if SCAN is None:
        SCAN = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
        c = cairo.Context(SCAN)
        c.set_source_rgba(0, 0, 0, 0.16)
        for y in range(0, H_, 4):
            c.rectangle(0, y, W_, 2)
        c.fill()
    band = 24
    for y in range(0, H_, band):
        off = amt * (7 * math.sin(TAU * 7.0 * t + y * 0.031) + 4 * math.sin(TAU * 13.0 * t + y * 0.11))
        ny = (t * 1100) % (H_ + 300) - 150
        if abs(y - ny) < 90:
            off += amt * 45 * math.sin(y * 0.7 + t * 50)
        ctx.save()
        ctx.rectangle(0, y, W_, band)
        ctx.clip()
        ctx.set_source_surface(src, off, 0)
        ctx.paint()
        ctx.restore()
    # chroma fringe
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source_surface(src, 6 * amt, 0)
    ctx.paint_with_alpha(0.10 * amt)
    ctx.restore()
    ctx.set_source_rgba(0.35, 0.15, 0.55, 0.16 * amt)
    ctx.paint()
    ctx.set_source_surface(SCAN, 0, 0)
    ctx.paint_with_alpha(amt)
    rr = random.Random(int(t * 30))
    for k in range(int(10 * amt)):
        y = rr.uniform(0, H_)
        poly_fill(ctx, rect_pts(rr.uniform(0, 800), y, rr.uniform(300, 1080), y + rr.uniform(1, 3)), (1, 1, 1),
                  0.35 * amt)
    if label:
        blink = per(t, 2.0) > -0.3
        if blink:
            yb = 1440
            poly_fill(ctx, [(130, yb - 30), (130, yb + 30), (90, yb)], WHITE)
            poly_fill(ctx, [(170, yb - 30), (170, yb + 30), (130, yb)], WHITE)
            outlined_text(ctx, "REWIND", 190, yb, 62, WHITE, center=False, shadow=False, ow=6)


def draw_rewind(ctx, t):
    s = rewind_map(t)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
    c = cairo.Context(surf)
    if s >= SHATTER:
        draw_shatter(c, s - SHATTER, t)
    else:
        draw_story(c, s)
    vhs(ctx, surf, t, 1.0)


# ------------------------------------------------------------------ ENDING (49.4 - 60)
def end_zip(t):
    E = zip_state(x=HOOK_X, facing=1, eye_mode='wide', eye_sc=1.6, lookx=-0.25, looky=0.05, mouth_mode='flat',
                  sweat=1.0)
    E['x'] += 1.2 * per(t, 9.0)
    if t >= 50.6 and vo_active('z_itsfine', t, 0.1):
        E['mouth_mode'] = 'talk'
        E['mouth'] = 0.75 * vo_env('z_itsfine', t)
        E['eye_mode'] = 'normal'
        E['eye_sc'] = 1.5
    if 52.75 <= t < 53.15:
        E['eye_mode'] = 'side'
        E['lookx'], E['looky'] = 1.0, 0.8
    if 53.15 <= t < 55.9:
        E['lookx'], E['looky'] = -1.0, -0.6
        E['eye_mode'] = 'normal'
        E['eye_sc'] = 1.3
        if t > 54.2:
            E['mouth_mode'] = 'grin'
    if t >= 55.9:
        E['lookx'], E['looky'] = -0.25, 0.05
        E['mouth_mode'] = 'nervous'
    E = idle(E, t)
    H = hook_zip(t)
    w = ease_io(prog(t, 56.0, 59.2))
    st = blend_state(E, H, w)
    # eyes slide to the button a little before the arm arrives
    we = smooth(prog(t, 56.0, 57.4))
    if w < 1:
        st['lookx'] = lerp(E['lookx'], H['lookx'], max(we, w))
        st['looky'] = lerp(E['looky'], H['looky'], max(we, w))
    return st


def end_comp(t):
    H = hook_comp(t)
    if t < 52.55:
        c = dict(H)
        c['x'], c['y'] = -150.0, 760.0
        return c
    u = prog(t, 52.55, 53.1)
    c = dict(H)
    c['x'] = lerp(-150.0, H['x'], ease_back(u, 1.4))
    c['y'] = lerp(760.0, H['y'], ease_out(u))
    c['talk'] = vo_env('c_sighdont', t)
    sigh = smooth(prog(t, 53.1, 53.35)) * (1 - smooth(prog(t, 53.9, 54.2)))
    c['lid'] = lerp(0.45, 0.9, sigh)
    c['sy'] = 1 - 0.06 * sigh
    return c


END_CAM = [(49.4, (540.0, 1105.0, 1.35), 'cut'), (52.6, (525.0, 1085.0, 2.15), 'io'),
           (52.6001, (455.0, 1050.0, 1.42), 'cut'), (55.95, (465.0, 1060.0, 1.55), 'io'),
           (59.3, CU, 'io')]


def end_world(t):
    W = dict(cam=keyed(t, END_CAM), shake=(0.0, 0.0), tp=t, s=-1.0, roll=0.0)
    W['zip'], W['zip_behind'] = end_zip(t), False
    W['comp'] = end_comp(t)
    W['press'] = 0.0
    W['glow'] = 1.0
    W['sign_rot'] = 0.02 * per(t, 0.5)
    W['b2'] = 0.0
    W['moon1'] = W['moon2'] = W['why'] = -1.0
    W['flip'] = W['flift'] = W['red'] = W['crack'] = W['gfloat'] = 0.0
    W['countdown'] = -1
    return W


# ------------------------------------------------------------------ CAPTIONS
def layout(words, size, maxw=800, cx=470.0, cy=1390.0, key_scale=1.3):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4, 4)
    c = cairo.Context(surf)
    items = []
    for w in words:
        k = w['text'].upper().strip('.,!?') in {x.strip('.,!?') for x in KEY_WORDS} or w.get('key')
        sz = size * (key_scale if k else 1.0)
        items.append(dict(w, size=sz, width=text_w(c, w['text'], sz), key=k))
    space = size * 0.28
    lines, cur, cw = [], [], 0
    for it in items:
        add = it['width'] + (space if cur else 0)
        if cur and cw + add > maxw:
            lines.append((cur, cw))
            cur, cw = [], 0
            add = it['width']
        cur.append(it)
        cw += add
    if cur:
        lines.append((cur, cw))
    lh = size * 1.22
    y0 = cy - (len(lines) - 1) * lh / 2
    for li, (ln, lw_) in enumerate(lines):
        x = cx - lw_ / 2
        for it in ln:
            it['x'] = x + it['width'] / 2
            it['y'] = y0 + li * lh
            x += it['width'] + space
    return items


def build_captions():
    caps = []
    # hook (spans the loop point)
    hook = [dict(text='He', t=58.30), dict(text='had', t=58.46), dict(text='ONE', t=58.64, col=CAP_RED, key=True,
                                                                         shake=True),
            dict(text='rule.', t=58.86)]
    caps.append(dict(kind='hook', words=layout(hook, 90, maxw=900, cx=478.0, cy=318.0, key_scale=1.3), col=WHITE, start=58.30, end=2.85))
    frz = [dict(text='he', t=10.40), dict(text='was', t=10.52), dict(text='NOT', t=10.70, col=CAP_RED, key=True,
                                                                      shake=True),
           dict(text='just', t=10.95), dict(text='looking', t=11.08), dict(text='at', t=11.22), dict(text='it.', t=11.32)]
    caps.append(dict(kind='nar', words=layout(frz, 84, cy=330.0, key_scale=1.35), col=WHITE, start=10.40, end=12.75))
    caps.append(dict(kind='nar', words=layout([dict(text='*crickets*', t=14.35)], 58, cy=340.0), col=(0.8, 1, 0.75),
                     start=14.35, end=15.25))
    for k, m in META.items():
        col = ZIP_ORANGE if m['speaker'] == 'zip' else COMP_CYAN
        ws = []
        for (txt, a, b) in m['words']:
            ws.append(dict(text=txt, t=m['start'] + min(a, m['dur'] - 0.05), shake=k in SHOUT_CLIPS and txt.isupper()))
        caps.append(dict(kind='vo', words=layout(ws, 74, cy=1395.0), col=col, start=m['start'],
                         end=m['start'] + m['dur'] + 0.35))
    return caps


CAPS = build_captions()


def caption_visible(c, t):
    if c['kind'] == 'hook':
        return t >= c['start'] or t < c['end']
    return c['start'] <= t < c['end']


def draw_captions(ctx, t):
    for c in CAPS:
        if not caption_visible(c, t):
            continue
        if c['kind'] == 'hook':
            tt_ = t if t >= c['start'] else t + T
            end = c['end'] + T
        else:
            tt_ = t
            end = c['end']
        out = prog(tt_, end - 0.12, end)
        for w in c['words']:
            u = tt_ - w['t']
            if u < 0:
                continue
            sc = ease_back(prog(u, 0, 0.2), 2.2) * (1 - ease_in(out))
            if sc <= 0.01:
                continue
            x, y = w['x'], w['y']
            if w.get('shake'):
                x += 4 * per(t, 15.0) + 2 * per(t, 23.0, 1.0)
                y += 4 * per(t, 13.0, 0.5)
                ang = 0.05 * per(t, 11.0)
            else:
                ang = 0.0
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(ang)
            ctx.scale(sc, sc)
            outlined_text(ctx, w['text'], 0, 0, w['size'], w.get('col', c['col']), ow=w['size'] * 0.2)
            ctx.restore()


# ------------------------------------------------------------------ frame entry point
def render_frame(i):
    t = i / FPS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    if t < SHATTER:
        draw_story(ctx, t)
    elif t < REWIND[0]:
        draw_shatter(ctx, t - SHATTER, t)
    elif t < REWIND[1]:
        draw_rewind(ctx, t)
    else:
        W = end_world(t)
        if t < REWIND[1] + 0.3:
            src = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_)
            c2 = cairo.Context(src)
            draw_world(c2, W, t)
            vhs(ctx, src, t, 1 - prog(t, REWIND[1], REWIND[1] + 0.3), label=False)
        else:
            draw_world(ctx, W, t)
    draw_captions(ctx, t)
    surf.flush()
    return surf


def frame_bytes(i):
    return bytes(render_frame(i).get_data())


if __name__ == '__main__':
    out = sys.argv[1]
    for a in sys.argv[2:]:
        i = int(a)
        render_frame(i).write_to_png(os.path.join(out, f'f{i:04d}.png'))
        print('wrote', i)
