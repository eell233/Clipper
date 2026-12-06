#!/usr/bin/env python3
"""
Discipline loop: a 60-second, seamlessly looping, narrated stick-figure video.

    python3 make_discipline_loop.py                 # renders discipline_loop.mp4 next to this script
    python3 make_discipline_loop.py --silent        # same video with no audio track
    python3 make_discipline_loop.py --preview 0 9 21   # writes PNG stills at those seconds instead
    python3 make_discipline_loop.py --save-frames DIR  # also keeps every frame as a PNG

Needs: python3, pycairo (pip install pycairo), numpy, ffmpeg with libx264.
Narration: edge-tts (pip install edge-tts), only when a line is not cached yet in narration/.

Narration is set in NARRATION (start time, spoken text).  Each line is synthesised once with
edge-tts and cached in narration/ (file name = hash of voice + settings + text), so re-renders
work offline and only new or changed lines are fetched.  Lines must finish before the next one
starts and before T_END, so the loop point is silent and the audio loops as cleanly as the picture.

Every frame is drawn with Cairo and piped to ffmpeg.  To change the words, edit TEXT_CUES.
To change the timing, edit the T_* constants (story beats) and TEXT_CUES (on-screen text).

How the loop works: the world is an endless "terrain" of identical staircases, each one starting
L px to the right of the previous summit.  The last shot puts the camera exactly one staircase
period (D, -P) further along than the first shot, and the figure in exactly the same pose one
period further along, so the final frame is pixel-identical to the first frame.
"""
import argparse
import math
import os
import subprocess
import sys

import cairo
import numpy as np

# ----------------------------------------------------------------------------------------------
# Output settings
# ----------------------------------------------------------------------------------------------
W, H = 1080, 1920
FPS = 30
DURATION = 60.0                      # seconds -> 1800 frames (frame 1799 == frame 0)
STROKE = 6.0                         # line width in screen pixels
FONT_FAMILY = "Inter"                # any bold sans-serif installed on the system
FONT_SIZE = 84
COUNTER_SIZE = 58
TEXT_CENTER_Y = 430                  # vertical centre of the caption block (upper third)
TEXT_MAX_W = 900
FADE = 0.45                          # caption fade in / out, seconds

# ----------------------------------------------------------------------------------------------
# On-screen text: (start, end, text).  Fades happen inside [start, end].  Max 6 words each.
# "\n" forces a line break; long lines also wrap automatically.
# ----------------------------------------------------------------------------------------------
TEXT_CUES = [
    (0.5, 5.6, "Every day,\nit starts here."),
    (6.4, 13.6, "You will fall."),
    (14.4, 19.6, "Get up anyway."),
    (20.3, 25.9, "Discipline is doing it"),
    (26.1, 31.7, "when you don't\nfeel like it."),
    (32.6, 35.8, "Again."),
    (36.4, 39.8, "And again."),
    (40.4, 49.8, "Small steps.\nEvery day."),
    (50.6, 56.8, "Success is just\nnot quitting."),
]
# ----------------------------------------------------------------------------------------------
# Narrator: (start time in seconds, spoken text).  Ellipses ("...") make the voice pause.
# ----------------------------------------------------------------------------------------------
NARRATOR_VOICE = "en-US-ChristopherNeural"   # `edge-tts --list-voices` shows the others
NARRATOR_RATE = "-12%"                       # slower than default
NARRATOR_PITCH = "-8Hz"                      # a little deeper
NARRATION_LUFS = -14.0                       # loudness target used by TikTok / Reels / Shorts
NARRATION = [
    (0.8, "Every day... it starts here."),
    (7.0, "You will fall."),
    (14.8, "Get up anyway."),
    (20.6, "Discipline is doing it..."),
    (26.4, "when you don't feel like it."),
    (32.8, "Again."),
    (36.6, "And again."),
    (40.8, "Small steps. Every day."),
    (51.0, "Success is just... not quitting."),
]

# Day counter in the top-left corner: (time, value) keys; it rolls between them.
COUNTER_ON, COUNTER_OFF = 40.2, 50.4
COUNTER_KEYS = [(40.2, 1), (42.4, 1), (43.9, 100), (45.9, 100), (47.4, 365), (50.4, 365)]

# ----------------------------------------------------------------------------------------------
# Story beats (seconds)
# ----------------------------------------------------------------------------------------------
T_CLIMB1, T_TRIP1, T_LAND1 = 6.0, 10.0, 11.6          # first climb, trip, land on the ground
T_SITUP0, T_SITUP1 = 12.6, 14.0                        # lying -> sitting
T_STAND0, T_CROUCH, T_STAND1 = 17.0, 18.4, 19.8        # slow get-up
T_MONTAGE0, T_MONTAGE1 = 20.0, 32.0                    # five training shots
MONTAGE = ["pushups", "running", "waking", "reading", "lifting"]
XFADE = 0.3                                            # crossfade between shots
T_CLIMB2, T_TRIP2, T_LAND2 = 32.4, 35.0, 35.9          # second climb + fall
T_UP2A, T_UP2B = 36.45, 36.9                           # fast get-up
T_CLIMB3, T_TOP = 37.0, 50.6                           # the long climb to the summit
T_ARMS_UP0, T_ARMS_UP1 = 50.9, 51.6
T_ARMS_DOWN, T_WALK0, T_WALK1 = 56.0, 56.3, 58.85      # walk over to the next staircase
T_END = 59.3                                           # from here on: exactly the first frame
T_CAM_IN0, T_CAM_IN1 = 38.5, 42.0                      # camera starts following + zooms in
T_PAN0 = 56.0                                          # camera pans up to the next staircase
ZOOM_CLIMB = 1.35

# ----------------------------------------------------------------------------------------------
# World geometry (world units == screen pixels of the opening shot)
# ----------------------------------------------------------------------------------------------
G = 1690.0           # ground level in the opening shot
B = 300.0            # x of the first riser
TW, RH = 30.0, 40.0  # tread width, riser height
N = 44               # risers per staircase (the 44th leads onto the summit)
P = N * RH           # height of one staircase (vertical period)
T_X = B + (N - 1) * TW   # x where the summit plateau starts
L = 480.0            # walk from summit edge to the next staircase's first riser
D = T_X + L - B      # horizontal period
TOP = G - P
S_CENTER = np.array([W / 2, H / 2])
C0 = S_CENTER.copy()                 # opening camera centre (world)
C_END = C0 + np.array([D, -P])       # closing camera centre: one period on

# Figure proportions
HEAD_R, NECK, TORSO = 18.0, 6.0, 62.0
UA, FA = 32.0, 30.0
TH, SH = 44.0, 44.0
SHOULDER_FRAC = 0.9
HIP_H = 84.0         # hip height when standing


# ----------------------------------------------------------------------------------------------
# Small math helpers
# ----------------------------------------------------------------------------------------------
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def smoother(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def lerp(a, b, u):
    return a + (b - a) * u


def prog(t, t0, t1):
    return clamp((t - t0) / (t1 - t0))


def rad(d):
    return math.radians(d)


def lin_ease(x, e=0.08):
    """0..1 -> 0..1, linear in the middle with smooth (quadratic) ends of length e."""
    x = clamp(x)
    v = 1.0 / (1.0 - e)                      # top speed
    if x < e:
        return 0.5 * v * x * x / e
    if x > 1 - e:
        y = 1 - x
        return 1 - 0.5 * v * y * y / e
    return 0.5 * v * e + v * (x - e)


# ----------------------------------------------------------------------------------------------
# Pose = numpy vector of angles (degrees) + hip position.
# Angles are measured from straight down, positive = towards the facing direction (right).
# lean: torso tilt forward; head: extra head tilt forward (negative = looking up).
# rot: whole-body rotation about the hip, clockwise on screen.
# ----------------------------------------------------------------------------------------------
KEYS = ["x", "y", "rot", "lean", "head", "ua1", "fa1", "ua2", "fa2", "th1", "sh1", "th2", "sh2"]
IDX = {k: i for i, k in enumerate(KEYS)}


def pose(**kw):
    v = np.zeros(len(KEYS))
    for k, val in kw.items():
        v[IDX[k]] = val
    return v


def leg_ik(hip, foot):
    """Thigh/shin angles that put the foot on target with the knee bending forward."""
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    d = clamp(math.hypot(dx, dy), 8.0, TH + SH - 0.3)
    a = math.atan2(dx, dy)
    b = math.acos(clamp((TH * TH + d * d - SH * SH) / (2 * TH * d), -1, 1))
    th = a + b
    kx, ky = TH * math.sin(th), TH * math.cos(th)
    fx, fy = d * math.sin(a), d * math.cos(a)
    sh = math.atan2(fx - kx, fy - ky)
    return math.degrees(th), math.degrees(sh)


def arm_ik(shoulder, hand, bend=1):
    """Upper/fore-arm angles reaching hand; bend=+1 elbow forward/down side, -1 the other."""
    dx, dy = hand[0] - shoulder[0], hand[1] - shoulder[1]
    d = clamp(math.hypot(dx, dy), 6.0, UA + FA - 0.3)
    a = math.atan2(dx, dy)
    b = math.acos(clamp((UA * UA + d * d - FA * FA) / (2 * UA * d), -1, 1))
    ua = a - bend * b
    ex, ey = UA * math.sin(ua), UA * math.cos(ua)
    hx, hy = d * math.sin(a), d * math.cos(a)
    fa = math.atan2(hx - ex, hy - ey)
    return math.degrees(ua), math.degrees(fa)


def spec(hip, fa, fb, lean=0.0, head=0.0, arms=(8, 14, -8, -4)):
    """A grounded pose: hip and both feet positions; legs are solved with IK."""
    return dict(hip=np.array(hip, float), fa=np.array(fa, float), fb=np.array(fb, float),
                lean=float(lean), head=float(head), arms=np.array(arms, float))


def lerp_spec(a, b, u):
    return dict(hip=lerp(a["hip"], b["hip"], u), fa=lerp(a["fa"], b["fa"], u),
                fb=lerp(a["fb"], b["fb"], u), lean=lerp(a["lean"], b["lean"], u),
                head=lerp(a["head"], b["head"], u), arms=lerp(a["arms"], b["arms"], u))


def spec_pose(s):
    th1, sh1 = leg_ik(s["hip"], s["fa"])
    th2, sh2 = leg_ik(s["hip"], s["fb"])
    a = s["arms"]
    return pose(x=s["hip"][0], y=s["hip"][1], lean=s["lean"], head=s["head"],
                ua1=a[0], fa1=a[1], ua2=a[2], fa2=a[3], th1=th1, sh1=sh1, th2=th2, sh2=sh2)


def shift_spec(s, dx, dy):
    s = dict(s)
    off = np.array([dx, dy])
    s["hip"], s["fa"], s["fb"] = s["hip"] + off, s["fa"] + off, s["fb"] + off
    return s


def fk(p):
    """Pose vector -> joint positions (world)."""
    x, y, rot, lean, head = p[0], p[1], rad(p[2]), rad(p[3]), rad(p[4])
    ua1, fa1, ua2, fa2, th1, sh1, th2, sh2 = (rad(v) for v in p[5:])

    def d(a):
        return np.array([math.sin(a), math.cos(a)])

    up = np.array([math.sin(lean), -math.cos(lean)])
    J = {}
    J["hip"] = np.zeros(2)
    J["neck"] = up * TORSO
    J["head"] = J["neck"] + np.array([math.sin(lean + head), -math.cos(lean + head)]) * (NECK + HEAD_R)
    sh = up * TORSO * SHOULDER_FRAC
    J["sho"] = sh
    J["el1"] = sh + UA * d(ua1)
    J["ha1"] = J["el1"] + FA * d(fa1)
    J["el2"] = sh + UA * d(ua2)
    J["ha2"] = J["el2"] + FA * d(fa2)
    J["kn1"] = TH * d(th1)
    J["ft1"] = J["kn1"] + SH * d(sh1)
    J["kn2"] = TH * d(th2)
    J["ft2"] = J["kn2"] + SH * d(sh2)
    c, s = math.cos(rot), math.sin(rot)
    R = np.array([[c, -s], [s, c]])
    base = np.array([x, y])
    return {k: base + R @ v for k, v in J.items()}


# ----------------------------------------------------------------------------------------------
# Drawing primitives
# ----------------------------------------------------------------------------------------------
def setup_ctx(ctx):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_width(STROKE)


def polyline(ctx, pts, close=False):
    ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)
    if close:
        ctx.close_path()
    ctx.set_source_rgb(1, 1, 1)
    ctx.stroke()


def circle(ctx, c, r, fill_black=True):
    ctx.new_sub_path()
    ctx.arc(c[0], c[1], r, 0, 2 * math.pi)
    if fill_black:
        ctx.set_source_rgb(0, 0, 0)
        ctx.fill_preserve()
    ctx.set_source_rgb(1, 1, 1)
    ctx.stroke()


def draw_figure(ctx, J, xf=lambda q: q, scale=1.0):
    j = {k: xf(v) for k, v in J.items()}
    # far limbs first, then torso, near limbs, head
    polyline(ctx, [j["sho"], j["el2"], j["ha2"]])
    polyline(ctx, [j["hip"], j["kn2"], j["ft2"]])
    polyline(ctx, [j["hip"], j["neck"]])
    polyline(ctx, [j["hip"], j["kn1"], j["ft1"]])
    polyline(ctx, [j["sho"], j["el1"], j["ha1"]])
    circle(ctx, j["head"], HEAD_R * scale)


# ----------------------------------------------------------------------------------------------
# Terrain: flat, staircase up, flat (summit), next staircase, ... repeating every (D, -P)
# ----------------------------------------------------------------------------------------------
def tower_points(k):
    bx, gy = B + k * D, G - k * P
    pts = [(bx - L, gy), (bx, gy)]
    for i in range(N):
        x = bx + i * TW
        y = gy - (i + 1) * RH
        pts.append((x, y))
        pts.append((x + TW if i < N - 1 else bx + (N - 1) * TW, y))
    return pts


def terrain_points(kmin, kmax):
    pts = []
    for k in range(kmin, kmax + 1):
        pts.extend(tower_points(k))
    pts.append((B + (kmax + 1) * D - L, G - (kmax + 1) * P))
    return pts


def surf(x):
    """Smooth slope line through the step noses of staircase 0 (used for tumbling)."""
    return G - clamp((x - B + TW) * RH / TW, 0.0, P)


def step_plant(i):
    return (B + TW * (i + 0.5), G - RH * (i + 1))


# ----------------------------------------------------------------------------------------------
# Walking / climbing gait over a list of foot plants
# ----------------------------------------------------------------------------------------------
def gait(plants, s, swap=0, arm_amp=26.0, head=0.0):
    """At integer s=k the feet stand on plants[k] and plants[k+1]; during (k, k+1) the rear
    foot swings from plants[k] to plants[k+2].  plant j belongs to foot (j + swap) % 2."""
    n = len(plants)
    s = clamp(s, 0.0, n - 2.0)
    k = min(int(math.floor(s)), n - 3)
    u = s - k
    rear, front, tgt = (np.array(plants[i], float) for i in (k, k + 1, k + 2))
    e = smooth(u)
    up = tgt[1] < rear[1] - 1
    yr = smooth(clamp(u * 1.7)) if up else e
    lift = 22.0 if up else 14.0
    swing = np.array([lerp(rear[0], tgt[0], e), lerp(rear[1], tgt[1], yr) - lift * math.sin(math.pi * u)])
    m0, m1 = (rear + front) / 2, (front + tgt) / 2
    hip = lerp(m0, m1, e)
    dy = lerp(abs(front[1] - rear[1]), abs(tgt[1] - front[1]), e)
    steep = clamp(dy / RH)
    hip_h = HIP_H - 0.3 * dy
    hip = hip + np.array([-5.0 * steep, -hip_h - 3.0 * math.sin(math.pi * u)])
    lean = 3.0 + 4.0 * steep
    swing_foot = (k + swap) % 2
    fa, fb = (swing, front) if swing_foot == 0 else (front, swing)
    c = math.cos(math.pi * s) * (1 if swap == 0 else -1)
    base = 10 + 10 * steep
    arms = (base + arm_amp * c, base + arm_amp * c + 22 + 12 * steep,
            base - arm_amp * c, base - arm_amp * c + 22 + 12 * steep)
    return spec_pose(spec(hip, fa, fb, lean=lean, head=head, arms=arms))


# ----------------------------------------------------------------------------------------------
# Key poses
# ----------------------------------------------------------------------------------------------
START = spec((225, G - HIP_H), (213, G), (237, G), lean=0, head=-6, arms=(8, 14, -8, -4))
START_END = shift_spec(START, D, -P)
P_START = spec_pose(START)
P_START_END = spec_pose(START_END)

LIE = pose(x=205, y=G - 18, rot=-90, lean=0, head=0, ua1=12, fa1=18, ua2=-12, fa2=-6,
           th1=-6, sh1=-12, th2=-12, sh2=-8)
SIT = spec((208, G - 19), (252, G), (260, G), lean=28, head=38, arms=(42, 96, 30, 86))
CROUCH = spec((238, G - 52), (244, G), (254, G), lean=45, head=25, arms=(28, 52, 20, 44))
STAND2 = spec((246, G - HIP_H), (234, G), (258, G), lean=0, head=-2, arms=(6, 12, -8, -4))
SIT2 = spec((226, G - 19), (268, G), (278, G), lean=8, head=12, arms=(-38, -26, -30, -20))
CROUCH2 = spec((246, G - 54), (250, G), (260, G), lean=40, head=10, arms=(30, 55, 20, 45))
STAND3 = spec((252, G - HIP_H), (240, G), (264, G), lean=4, head=-4, arms=(10, 30, -6, 10))

FLAIL1 = pose(lean=-10, head=-20, ua1=150, fa1=175, ua2=-140, fa2=-165, th1=70, sh1=20, th2=-25, sh2=-5)
FLAIL2 = pose(lean=-20, head=-15, ua1=120, fa1=150, ua2=-100, fa2=-120, th1=60, sh1=30, th2=40, sh2=20)

PLANTS1 = [(213, G), (237, G), (268, G)] + [step_plant(i) for i in range(7)]
S_TRIP1 = 7.35
PLANTS2 = [(213, G), (237, G), (268, G)] + [step_plant(i) for i in range(5)]
S_TRIP2 = 5.4
PLANTS3 = [(240, G), (264, G)] + [step_plant(i) for i in range(N - 1)] + [(T_X + 20, TOP), (T_X + 44, TOP)]


def _walk_plants():
    a, b = PLANTS3[-2][0], PLANTS3[-1][0]
    xf = START_END["hip"][0]
    n = 8                                   # even -> odd plant count -> final feet match START
    xs = list(np.linspace(b, xf - 12, n + 1))[1:]
    return [(a, TOP), (b, TOP)] + [(x, TOP) for x in xs] + [(xf + 12, TOP)]


PLANTS4 = _walk_plants()
SWAP3 = (len(PLANTS3) - 2) % 2          # which foot ends where after the long climb


def s_climb3(t):
    return (len(PLANTS3) - 2) * lin_ease(prog(t, T_CLIMB3, T_TOP), 0.06)


def fall(u, p0, p_end, flail, x_end, y_end, rot_fn):
    """Tumble down the slope from pose p0 to p_end."""
    x0, y0 = p0[0], p0[1]
    ex = smooth(u) * 0.7 + u * 0.3
    x = lerp(x0, x_end, ex)
    h0 = surf(x0) - y0
    h_end = surf(x_end) - y_end
    h = lerp(h0, h_end, u) + 46 * abs(math.sin(2.5 * math.pi * u)) * (1 - u) ** 1.5
    y = surf(x) - h
    if u < 0.45:
        p = lerp(p0, flail, smooth(u / 0.45))
    else:
        p = lerp(flail, p_end, smooth((u - 0.45) / 0.55))
    p = p.copy()
    w = math.sin(math.pi * u)
    p[IDX["ua1"]] += 25 * math.sin(16 * u) * w
    p[IDX["fa1"]] += 35 * math.sin(16 * u + 1) * w
    p[IDX["ua2"]] -= 25 * math.sin(13 * u) * w
    p[IDX["th1"]] += 20 * math.sin(11 * u) * w
    p[IDX["x"]], p[IDX["y"]] = x, y
    p[IDX["rot"]] = rot_fn(u)
    return p


# ----------------------------------------------------------------------------------------------
# The figure in the staircase world, as a function of time
# ----------------------------------------------------------------------------------------------
def blend_in(t, t0, dur, pa, pb):
    return lerp(pa, pb, smooth((t - t0) / dur))


def fig_stairs(t):
    if t < T_CLIMB1:
        p = P_START.copy()
        look = smooth(prog(t, 1.6, 2.6)) - smooth(prog(t, 4.2, 5.2))
        p[IDX["head"]] += -18 * look
        return p
    if t < T_TRIP1:
        s = S_TRIP1 * lin_ease(prog(t, T_CLIMB1, T_TRIP1), 0.12)
        return blend_in(t, T_CLIMB1, 0.35, P_START, gait(PLANTS1, s))
    if t < T_LAND1:
        u = prog(t, T_TRIP1, T_LAND1)
        p_end = LIE.copy()
        return fall(u, gait(PLANTS1, S_TRIP1), p_end, FLAIL1, LIE[0], LIE[1],
                    lambda v: -450 * (smooth(v) * 0.6 + v * 0.4))
    if t < T_SITUP0:
        return LIE.copy()
    if t < T_SITUP1:
        return lerp(LIE, spec_pose(SIT), smoother(prog(t, T_SITUP0, T_SITUP1)))
    if t < T_STAND0:
        p = spec_pose(SIT)
        p[IDX["lean"]] += 2.5 * math.sin((t - T_SITUP1) * 2 * math.pi / 1.6)
        return p
    if t < T_CROUCH:
        return spec_pose(lerp_spec(SIT, CROUCH, smoother(prog(t, T_STAND0, T_CROUCH))))
    if t < T_CLIMB2 - 0.6:        # standing (also during the montage, which hides this scene)
        return spec_pose(lerp_spec(CROUCH, STAND2, smoother(prog(t, T_CROUCH, T_STAND1))))
    if t < T_CLIMB2:
        return P_START.copy()
    if t < T_TRIP2:
        s = S_TRIP2 * lin_ease(prog(t, T_CLIMB2, T_TRIP2), 0.12)
        return blend_in(t, T_CLIMB2, 0.3, P_START, gait(PLANTS2, s))
    if t < T_LAND2:
        u = prog(t, T_TRIP2, T_LAND2)
        p_end = spec_pose(SIT2)
        return fall(u, gait(PLANTS2, S_TRIP2), p_end, FLAIL2, SIT2["hip"][0], SIT2["hip"][1],
                    lambda v: -55 * math.sin(math.pi * v))
    if t < T_LAND2 + 0.1:
        return spec_pose(SIT2)
    if t < T_UP2A:
        return spec_pose(lerp_spec(SIT2, CROUCH2, smooth(prog(t, T_LAND2 + 0.1, T_UP2A))))
    if t < T_CLIMB3:
        return spec_pose(lerp_spec(CROUCH2, STAND3, smooth(prog(t, T_UP2A, T_UP2B))))
    if t < T_TOP:
        p = gait(PLANTS3, s_climb3(t))
        return blend_in(t, T_CLIMB3, 0.3, spec_pose(STAND3), p)
    p_top = gait(PLANTS3, len(PLANTS3) - 2.0)
    victory = p_top.copy()
    victory[[IDX["ua1"], IDX["fa1"], IDX["ua2"], IDX["fa2"]]] = [145, 158, -145, -158]
    victory[IDX["head"]] = -18
    victory[IDX["lean"]] = -3
    if t < T_ARMS_UP0:
        return p_top
    if t < T_ARMS_DOWN:
        p = lerp(p_top, victory, smoother(prog(t, T_ARMS_UP0, T_ARMS_UP1)))
        pump = smooth(prog(t, T_ARMS_UP1, T_ARMS_UP1 + 0.3)) * (1 - smooth(prog(t, T_ARMS_DOWN - 0.4, T_ARMS_DOWN)))
        wob = 7 * math.sin((t - T_ARMS_UP1) * 2 * math.pi / 0.9) * pump
        p[IDX["ua1"]] += wob
        p[IDX["ua2"]] -= wob
        p[IDX["y"]] -= 3 * abs(math.sin((t - T_ARMS_UP1) * math.pi / 0.9)) * pump
        return p
    s4 = (len(PLANTS4) - 2) * lin_ease(prog(t, T_WALK0, T_WALK1), 0.15)
    w = gait(PLANTS4, s4, swap=SWAP3)
    if t < T_WALK0 + 0.3:
        return lerp(victory, w, smoother(prog(t, T_ARMS_DOWN, T_WALK0 + 0.3)))
    if t < T_WALK1:
        return w
    if t < T_END:
        return lerp(w, P_START_END, smoother(prog(t, T_WALK1, T_END)))
    return P_START_END.copy()


def hip_track(t):
    return fig_stairs(t)[:2]


def camera(t):
    """Returns (centre C in world, zoom z).  screen = S_CENTER + z * (world - C)."""
    if t < T_CAM_IN0:
        return C0.copy(), 1.0
    if t >= T_END:
        return C_END.copy(), 1.0
    # follow the hip, averaged over a short window so the camera does not bob
    offs = np.linspace(-0.3, 0.3, 9)
    hip = np.mean([hip_track(clamp(t + o, T_CAM_IN0, T_END)) for o in offs], axis=0)
    zf = ZOOM_CLIMB
    cf = hip - np.array([0.0, 240.0]) / zf
    if t < T_CAM_IN1:
        u = smoother(prog(t, T_CAM_IN0, T_CAM_IN1))
        return lerp(C0, cf, u), lerp(1.0, zf, u)
    if t < T_PAN0:
        return cf, zf
    u = smoother(prog(t, T_PAN0, T_END))
    return lerp(cf, C_END, u), lerp(zf, 1.0, u)


def draw_stairs_scene(ctx, t):
    C, z = camera(t)

    def xf(q):
        return (S_CENTER[0] + z * (q[0] - C[0]), S_CENTER[1] + z * (q[1] - C[1]))

    kc = int(round((G - C[1]) / P))
    pts = [xf(q) for q in terrain_points(kc - 1, kc + 1)]
    polyline(ctx, pts)
    draw_figure(ctx, fk(fig_stairs(t)), xf, z)


# ----------------------------------------------------------------------------------------------
# Montage shots (screen coordinates, ground at GM).  tau = seconds into the shot.
# ----------------------------------------------------------------------------------------------
GM = 1480.0


def ground(ctx, x0=60, x1=W - 60):
    polyline(ctx, [(x0, GM), (x1, GM)])


def unit(a, b):
    v = np.array(b, float) - np.array(a, float)
    return v / np.linalg.norm(v)


def shot_pushups(ctx, tau):
    ground(ctx)
    feet = np.array([400.0, GM - 3])
    ph = 0.5 - 0.5 * math.cos(2 * math.pi * max(tau - 0.2, 0) / 1.05)   # 0 = up, 1 = down
    ang = rad(lerp(24, 9, ph))
    dirv = np.array([math.cos(ang), -math.sin(ang)])
    hip = feet + dirv * (TH + SH)
    neck = hip + dirv * TORSO
    sho = hip + dirv * TORSO * SHOULDER_FRAC
    hand = np.array([400 + (TH + SH + TORSO * SHOULDER_FRAC) * math.cos(rad(24)) + 4, GM - 3])
    # elbow bends back towards the feet (above the arm line)
    perp = np.array([-dirv[1], dirv[0]])
    d = np.linalg.norm(hand - sho)
    d = min(d, UA + FA - 0.3)
    a_ = (UA * UA - FA * FA + d * d) / (2 * d)
    h_ = math.sqrt(max(UA * UA - a_ * a_, 0))
    ax = unit(sho, hand)
    elb = sho + ax * a_ + np.array([-ax[1], ax[0]]) * h_ * 1   # rotate so elbow points backward
    if elb[0] > sho[0] + 2:
        elb = sho + ax * a_ - np.array([-ax[1], ax[0]]) * h_
    head = neck + (dirv * math.cos(rad(18)) + np.array([0, -1]) * math.sin(rad(18))) * (NECK + HEAD_R)
    knee = feet + dirv * SH
    J = dict(hip=hip, neck=neck, head=head, sho=sho, el1=elb, ha1=hand, el2=elb + np.array([-4, 0]),
             ha2=hand + np.array([-4, 0]), kn1=knee, ft1=feet, kn2=knee, ft2=feet + np.array([-3, 0]))
    _ = perp
    draw_figure(ctx, J)


def shot_running(ctx, tau):
    # ground dashes scrolling left
    speed = 520.0
    off = (tau * speed) % 120
    for i in range(-1, 11):
        x = 60 + i * 120 - off
        a, b = max(x, 60), min(x + 70, W - 60)
        if b > a:
            polyline(ctx, [(a, GM), (b, GM)])
    # speed lines behind the runner
    for i, (yy, ln) in enumerate([(GM - 150, 90), (GM - 110, 60), (GM - 190, 50)]):
        o = ((tau * 700 + i * 160) % 420)
        x = 430 - o
        if x > 80:
            polyline(ctx, [(x, yy), (x + ln, yy)])
    ph = 2 * math.pi * tau / 0.52
    def leg(phi):
        th = 18 + 42 * math.sin(phi)
        flex = 20 + 70 * (0.5 - 0.5 * math.cos(phi - 0.9))
        return th, th - flex
    th1, sh1 = leg(ph)
    th2, sh2 = leg(ph + math.pi)
    ua1 = -42 * math.sin(ph)
    ua2 = 42 * math.sin(ph)
    p = pose(x=540, y=0, lean=14, head=-4, ua1=ua1, fa1=ua1 + 85, ua2=ua2, fa2=ua2 + 85,
             th1=th1, sh1=sh1, th2=th2, sh2=sh2)
    J = fk(p)
    lowest = max(J["ft1"][1], J["ft2"][1])
    bob = 6 * abs(math.sin(ph))
    dy = GM - 3 - lowest - bob
    J = {k: v + np.array([0, dy]) for k, v in J.items()}
    draw_figure(ctx, J)


def shot_waking(ctx, tau):
    ground(ctx)
    # "sun" still a dark circle on the horizon, a few stars
    cx, cy, r = 860.0, GM, 64.0
    ctx.new_sub_path()
    ctx.arc(cx, cy, r, math.pi, 2 * math.pi)
    ctx.set_source_rgb(1, 1, 1)
    ctx.stroke()
    for (sx, sy) in [(760, 1060), (900, 1000), (980, 1150), (640, 1120), (180, 1040), (300, 990)]:
        ctx.new_sub_path()
        ctx.arc(sx, sy, 3.5, 0, 2 * math.pi)
        ctx.fill()
    # bed
    bed_y = 1432.0
    polyline(ctx, [(360, 1340), (360, GM)])              # headboard
    polyline(ctx, [(360, bed_y), (690, bed_y), (690, GM)])
    polyline(ctx, [(372, bed_y - 14), (420, bed_y - 14)])  # pillow
    lie = pose(x=520, y=bed_y - 20, rot=-90, ua1=10, fa1=16, ua2=-10, fa2=-4, th1=-3, sh1=-3, th2=-6, sh2=-6)
    sit_bed = pose(x=520, y=bed_y - 19, lean=10, head=5, ua1=20, fa1=40, ua2=10, fa2=30,
                   th1=88, sh1=95, th2=86, sh2=93)
    edge = spec((680, bed_y - 18), (726, GM), (738, GM), lean=14, head=0, arms=(20, 40, 5, 25))
    stand = spec((728, GM - HIP_H), (716, GM), (740, GM), lean=0, head=-8, arms=(8, 14, -8, -4))
    stretch = spec((728, GM - HIP_H - 4), (716, GM), (740, GM), lean=-4, head=-14, arms=(170, 178, -170, -178))
    if tau < 0.45:
        p = lie
    elif tau < 1.05:
        p = lerp(lie, sit_bed, smoother(prog(tau, 0.45, 1.05)))
    elif tau < 1.45:
        p = lerp(sit_bed, spec_pose(edge), smoother(prog(tau, 1.05, 1.45)))
    elif tau < 1.85:
        p = spec_pose(lerp_spec(edge, stand, smoother(prog(tau, 1.45, 1.85))))
    else:
        p = spec_pose(lerp_spec(stand, stretch, smoother(prog(tau, 1.85, 2.3))))
    draw_figure(ctx, fk(p))


def shot_reading(ctx, tau):
    ground(ctx)
    # a simple stool
    polyline(ctx, [(440, 1400), (560, 1400)])
    polyline(ctx, [(455, 1400), (445, GM)])
    polyline(ctx, [(545, 1400), (555, GM)])
    hip = np.array([505.0, 1400 - 4 - 3])
    breathe = 1.5 * math.sin(tau * 2 * math.pi / 1.4)
    s = spec(hip, (590, GM), (600, GM), lean=12 + breathe, head=34, arms=(0, 0, 0, 0))
    p = spec_pose(s)
    J0 = fk(p)
    sho = J0["sho"] - hip
    spine = J0["sho"] + np.array([50, 44])
    pa = arm_ik(sho, spine + np.array([-10, -26]) - hip, bend=1)
    pb = arm_ik(sho, spine + np.array([10, -26]) - hip, bend=1)
    p[[IDX["ua1"], IDX["fa1"], IDX["ua2"], IDX["fa2"]]] = [pa[0], pa[1], pb[0], pb[1]]
    J = fk(p)
    draw_figure(ctx, J)
    # open book (seen edge-on): spine with two pages, plus one page turning
    left = spine + np.array([-22, -30])
    right = spine + np.array([22, -30])
    polyline(ctx, [left, spine, right])
    turn = smoother(prog(tau, 1.0, 1.6))
    if 0 < turn < 1:
        a = rad(lerp(36, 144, turn))
        tip = spine + np.array([math.cos(a), -math.sin(a)]) * 37
        polyline(ctx, [spine, tip])


def shot_lifting(ctx, tau):
    ground(ctx)
    # deadlift, bar seen end-on: hinge down to the plate on the floor, stand tall, lower.
    r = (max(tau - 0.1, 0) % 1.15) / 1.15
    if r < 0.4:
        up = smoother(r / 0.4)
    elif r < 0.6:
        up = 1.0
    else:
        up = 1 - smoother((r - 0.6) / 0.4)
    plate_r = 30.0
    hip = np.array([lerp(470, 528, up), lerp(GM - 74, GM - HIP_H, up)])
    s = spec(hip, (516, GM), (540, GM), lean=lerp(64, -2, up), head=lerp(-40, -6, up), arms=(0, 0, 0, 0))
    p = spec_pose(s)
    sho = fk(p)["sho"] - hip
    hand_down = np.array([548.0, GM - plate_r])
    hand_up = hip + sho + np.array([10, UA + FA - 3])
    hand = lerp(hand_down, hand_up, up) - hip
    ua, fa = arm_ik(sho, hand, bend=-1)
    p[[IDX["ua1"], IDX["fa1"], IDX["ua2"], IDX["fa2"]]] = [ua, fa, ua - 2, fa - 2]
    J = fk(p)
    draw_figure(ctx, J)
    hw = J["ha1"]
    circle(ctx, hw, plate_r, fill_black=False)
    circle(ctx, hw, 6, fill_black=False)


SHOTS = {"pushups": shot_pushups, "running": shot_running, "waking": shot_waking,
         "reading": shot_reading, "lifting": shot_lifting}


# ----------------------------------------------------------------------------------------------
# Scene schedule with crossfades (no fades to black anywhere)
# ----------------------------------------------------------------------------------------------
def scene_layers(t):
    """List of (draw_fn, alpha).  Crossfades are centred on the cut times."""
    cuts = [T_MONTAGE0 + i * (T_MONTAGE1 - T_MONTAGE0) / len(MONTAGE) for i in range(len(MONTAGE) + 1)]
    seq = [("stairs", -1e9, cuts[0])]
    for i, name in enumerate(MONTAGE):
        seq.append((name, cuts[i], cuts[i + 1]))
    seq.append(("stairs", cuts[-1], 1e9))

    def fn(name, start):
        if name == "stairs":
            return lambda ctx: draw_stairs_scene(ctx, t)
        return lambda ctx: SHOTS[name](ctx, t - start)

    h = XFADE / 2
    for i, (name, a, b) in enumerate(seq):
        if a + h <= t < b - h:
            return [(fn(name, a), 1.0)]
    for i in range(len(seq) - 1):
        cut = seq[i][2]
        if cut - h <= t < cut + h:
            u = smooth((t - (cut - h)) / XFADE)
            return [(fn(seq[i][0], seq[i][1]), 1 - u), (fn(seq[i + 1][0], seq[i + 1][1]), u)]
    return [(fn("stairs", 0), 1.0)]


# ----------------------------------------------------------------------------------------------
# Text
# ----------------------------------------------------------------------------------------------
def cue_alpha(t, a, b):
    return smooth((t - a) / FADE) * smooth((b - t) / FADE)


def wrap(ctx, text, max_w):
    lines = []
    for para in text.split("\n"):
        lines.extend(_wrap_line(ctx, para, max_w))
    return lines


def _wrap_line(ctx, text, max_w):
    lines, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if ctx.text_extents(trial).x_advance <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_caption(ctx, text, alpha):
    ctx.select_font_face(FONT_FAMILY, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(FONT_SIZE)
    lines = wrap(ctx, text, TEXT_MAX_W)
    lh = FONT_SIZE * 1.18
    fe = ctx.font_extents()
    y0 = TEXT_CENTER_Y - lh * len(lines) / 2 + (lh + fe[0] - fe[1]) / 2
    ctx.set_source_rgba(1, 1, 1, alpha)
    for i, ln in enumerate(lines):
        ext = ctx.text_extents(ln)
        ctx.move_to(W / 2 - ext.x_advance / 2, y0 + i * lh)
        ctx.show_text(ln)


def counter_value(t):
    for (t0, v0), (t1, v1) in zip(COUNTER_KEYS, COUNTER_KEYS[1:]):
        if t0 <= t <= t1:
            return int(round(lerp(v0, v1, smooth((t - t0) / (t1 - t0)))))
    return COUNTER_KEYS[-1][1]


def draw_counter(ctx, t):
    a = cue_alpha(t, COUNTER_ON, COUNTER_OFF)
    if a <= 0:
        return
    ctx.select_font_face(FONT_FAMILY, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(COUNTER_SIZE)
    ctx.set_source_rgba(1, 1, 1, a)
    ctx.move_to(70, 150)
    ctx.show_text(f"Day {counter_value(t)}")


# ----------------------------------------------------------------------------------------------
# Frame rendering
# ----------------------------------------------------------------------------------------------
def render_frame(t):
    surf_ = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf_)
    ctx.set_source_rgb(0, 0, 0)
    ctx.paint()
    layers = scene_layers(t)
    for fn, alpha in layers:
        if alpha <= 0:
            continue
        if alpha >= 1 and len(layers) == 1:
            setup_ctx(ctx)
            fn(ctx)
        else:
            ctx.push_group()
            ctx.set_source_rgb(0, 0, 0)
            ctx.paint()
            setup_ctx(ctx)
            fn(ctx)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(alpha)
    for a, b, text in TEXT_CUES:
        al = cue_alpha(t, a, b)
        if al > 0:
            draw_caption(ctx, text, al)
    draw_counter(ctx, t)
    surf_.flush()
    return surf_


# ----------------------------------------------------------------------------------------------
# Narration audio
# ----------------------------------------------------------------------------------------------
def _media_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def narration_clips(cache_dir):
    """Synthesise (or reuse cached) clips.  Returns [(start, path, duration)]."""
    import hashlib
    os.makedirs(cache_dir, exist_ok=True)
    todo, clips = [], []
    for start, text in NARRATION:
        key = hashlib.sha1(f"{NARRATOR_VOICE}|{NARRATOR_RATE}|{NARRATOR_PITCH}|{text}".encode()).hexdigest()[:12]
        path = os.path.join(cache_dir, f"{key}.mp3")
        if not os.path.exists(path):
            todo.append((text, path))
        clips.append((start, path))
    if todo:
        import asyncio
        import ssl
        import edge_tts
        import edge_tts.communicate as etc
        extra_ca = os.environ.get("SSL_CERT_FILE")   # e.g. a TLS-inspecting proxy's CA bundle
        if extra_ca and isinstance(getattr(etc, "SSL_CTX", None), ssl.SSLContext):
            etc.SSL_CTX.load_verify_locations(extra_ca)

        async def synth():
            for text, path in todo:
                print(f"narration: {text!r}", file=sys.stderr)
                await edge_tts.Communicate(text, NARRATOR_VOICE, rate=NARRATOR_RATE,
                                           pitch=NARRATOR_PITCH).save(path + ".part")
                os.replace(path + ".part", path)
        asyncio.run(synth())
    out = [(st, p, _media_duration(p)) for st, p in clips]
    for i, (st, p, d) in enumerate(out):
        nxt = out[i + 1][0] if i + 1 < len(out) else T_END
        if st + d > nxt:
            text = NARRATION[i][1]
            sys.exit(f"narration line {text!r} runs {st + d:.2f}s, past {nxt:.2f}s: move it or shorten it")
    return out


def build_audio(clips, path):
    """Place clips on a DURATION-long silent track, loudness-normalised, as 48 kHz WAV."""
    inputs, chains = [], []
    for i, (st, p, _) in enumerate(clips):
        inputs += ["-i", p]
        ms = int(round(st * 1000))
        chains.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}:all=1[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(clips)))
    base = ";".join(chains) + f";{mix}amix=inputs={len(clips)}:normalize=0,apad,atrim=0:{DURATION}"
    # pass 1: measure loudness; pass 2: one fixed gain + a peak limiter (no pumping in silences)
    meas = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *inputs, "-filter_complex",
                           base + ",ebur128", "-f", "null", "-"], capture_output=True, text=True,
                          check=True).stderr
    import re
    def loudness(text):
        return float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", text)[-1])

    gain = NARRATION_LUFS - loudness(meas)
    for _ in range(3):        # the limiter shaves a little off, so measure the result and correct
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex",
                        base + f",volume={gain:.2f}dB,alimiter=limit=0.84:level=false:attack=2:release=60"
                        f",aresample=48000,atrim=0:{DURATION}",
                        "-ac", "2", "-ar", "48000", path], check=True)
        got = loudness(subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128",
                                       "-f", "null", "-"], capture_output=True, text=True).stderr)
        if abs(got - NARRATION_LUFS) < 0.3:
            break
        gain += NARRATION_LUFS - got


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default=os.path.join(here, "discipline_loop.mp4"))
    ap.add_argument("--preview", type=float, nargs="*", help="write PNG stills at these seconds and exit")
    ap.add_argument("--preview-dir", default=os.path.join(here, "preview"))
    ap.add_argument("--save-frames", help="also write every frame as PNG into this folder")
    ap.add_argument("--qp", type=int, default=16, help="x264 constant quantiser (lower = better)")
    ap.add_argument("--silent", action="store_true", help="no narration, no audio track")
    ap.add_argument("--narration-dir", default=os.path.join(here, "narration"))
    args = ap.parse_args()

    for a, b, text in TEXT_CUES:
        assert len(text.split()) <= 6, f"more than 6 words: {text!r}"

    if args.preview is not None:
        os.makedirs(args.preview_dir, exist_ok=True)
        for t in args.preview:
            path = os.path.join(args.preview_dir, f"t{t:05.2f}.png")
            render_frame(t).write_to_png(path)
            print(path)
        return

    clips = None if args.silent else narration_clips(args.narration_dir)
    final_output = args.output
    if clips:
        args.output = os.path.splitext(final_output)[0] + ".video_only.mp4"

    n = int(round(DURATION * FPS))
    if args.save_frames:
        os.makedirs(args.save_frames, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "slow", "-qp", str(args.qp),
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", str(FPS * 2),
           # first and last frame are both keyframes so they decode identically
           "-force_key_frames", f"expr:eq(n,0)+eq(n,{n - 1})",
           "-movflags", "+faststart", args.output]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        s = render_frame(i / FPS)
        if args.save_frames:
            s.write_to_png(os.path.join(args.save_frames, f"frame_{i:05d}.png"))
        proc.stdin.write(bytes(s.get_data()))
        if i % 150 == 0:
            print(f"frame {i}/{n}", file=sys.stderr)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    if clips:
        wav = os.path.splitext(final_output)[0] + ".narration.wav"
        build_audio(clips, wav)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.output, "-i", wav,
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-t", str(DURATION), "-movflags", "+faststart", final_output], check=True)
        os.remove(args.output)
        os.remove(wav)
    print(final_output)


if __name__ == "__main__":
    main()
