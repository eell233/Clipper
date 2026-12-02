"""Single source of truth for timing: scenes, actors (move schedules), overlays, camera,
sound events and caption chunks.  Every action is keyed to real TTS word timings."""
import json, os, re, math
import rig
from rig import STANCE
from tts import SCRIPT, ORDER

HERE = os.path.dirname(os.path.abspath(__file__))
WJ = json.load(open(os.path.join(HERE, "build", "words.json")))
FPS = 60
W_, H_ = 1080, 1920

VO = dict(hook=0.10, muay=0.30, k1=0.30, why=0.30, strength=0.30, weak=0.30, loop=0.25)
TAIL = dict(hook=0.22, muay=0.25, k1=0.25, why=0.25, strength=0.25, weak=0.25, loop=0.55)

SPANS, _t = {}, 0.0
for _s in ORDER:
    _d = VO[_s] + WJ[_s]["dur"] + TAIL[_s]
    SPANS[_s] = [_t, _t + _d]; _t += _d
NFRAMES = int(round(_t * FPS))
TOTAL = NFRAMES / FPS
SPANS[ORDER[-1]][1] = TOTAL

PANELS = {
    "full": dict(clip=(0, 0, 1080, 1920), ground=1240, U=190, cx=540, cy=960),
    "top": dict(clip=(0, 330, 1080, 515), ground=806, U=110, cx=540, cy=587),
    "bottom": dict(clip=(0, 852, 1080, 500), ground=1318, U=110, cx=540, cy=1102),
}
COL = dict(blue=(0.16, 0.55, 1.0), red=(1.0, 0.24, 0.14), gold=(1.0, 0.80, 0.16), white=(1, 1, 1),
           ice=(0.62, 0.90, 1.0), green=(0.35, 0.95, 0.4))


def norm(w):
    return re.sub(r"[^\w\-']", "", w).lower()


def W(scene, token, k=0, end=False):
    """Local (scene) time of the k-th word starting with token."""
    n = 0
    for w in WJ[scene]["words"]:
        if norm(w["w"]).startswith(token.lower()):
            if n == k:
                return VO[scene] + (w["e"] if end else w["s"])
            n += 1
    raise KeyError((scene, token, k))


def lin(t0, dur, p0=0.0, p1=1.0):
    return [(t0, p0), (t0 + dur, p1)]


def interp(sched, t):
    if t <= sched[0][0]: return sched[0][1]
    for (t0, p0), (t1, p1) in zip(sched, sched[1:]):
        if t <= t1:
            return p0 + (p1 - p0) * (t - t0) / max(1e-9, t1 - t0)
    return sched[-1][1]


def inv(sched, p):
    """First time the schedule reaches phase p."""
    for (t0, p0), (t1, p1) in zip(sched, sched[1:]):
        if (p0 - p) * (p1 - p) <= 0 and p1 != p0:
            return t0 + (t1 - t0) * (p - p0) / (p1 - p0)
        if p0 == p: return t0
    return None


def slope(sched, t, eps=0.02):
    return (interp(sched, t + eps) - interp(sched, t - eps)) / (2 * eps)


# impact fx + joint for each move's impacts
MOVE_FX = {
    "mt_kick": [("thud", "shin_b")], "k1_kick": [("thud", "shin_b")],
    "k1_combo": [("punch", "fhand"), ("punch", "bhand"), ("thud", "shin_b")],
    "punches": [("punch", "fhand"), ("punch", "bhand")],
    "clinch_knee": [("thud", "bknee"), ("thud", "bknee")], "elbow": [("thud", "belb")],
    "check": [("none", "shin_f")], "catch_sweep": [("catch", "fhand"), ("swoosh", "btoe")],
    "counter": [("punch", "bhand")], "caught_fall": [("catch", "bank"), ("thud_big", "hip")],
    "kick_checked": [("crack", "shin_b")],
}
WHOOSH = {"mt_kick": [0], "k1_kick": [0], "k1_combo": [2], "clinch_knee": [0, 1], "elbow": [0],
          "caught_fall": [0], "kick_checked": [0]}
KICKS = {"mt_kick", "k1_kick", "k1_combo", "caught_fall", "kick_checked"}


def joint(J, name):
    if name == "shin_b": a, b, u = J["bknee"], J["bank"], 0.6
    elif name == "shin_f": a, b, u = J["fknee"], J["fank"], 0.6
    else: return J[name]
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


class Actor:
    def __init__(self, pal, x, face, panel, bob=True, t_in=-1e9, t_out=1e9):
        self.pal, self.x, self.face, self.panel, self.bob = pal, x, face, panel, bob
        self.t_in, self.t_out = t_in, t_out
        P = PANELS[panel]
        self.U, self.ground = P["U"], P["ground"]
        self.track = []

    def play(self, move, sched, blend=0.12, fx=None, rt=None, nobob=False):
        self.track.append(dict(move=move, sched=sched, blend=blend, fx=fx,
                               rt=rt or (sched[-1][0] - sched[0][0]), nobob=nobob))
        self.track.sort(key=lambda e: e["sched"][0][0])
        return self

    def visible(self, t):
        return self.t_in <= t < self.t_out

    def active(self, t):
        idx = None
        for i, e in enumerate(self.track):
            if e["sched"][0][0] <= t: idx = i
        return idx

    def _pose_entry(self, i, t):
        e = self.track[i]
        return e["move"].pose(interp(e["sched"], t))

    def pose(self, t):
        i = self.active(t)
        if i is None:
            pose = dict(STANCE)
        else:
            e = self.track[i]
            pose = self._pose_entry(i, t)
            dt = t - e["sched"][0][0]
            if i > 0 and e["blend"] > 0 and dt < e["blend"]:
                prev = self._pose_entry(i - 1, t)
                pose = rig.lerp_pose(prev, pose, rig.ease(dt / e["blend"]))
        if self.bob:
            w = self.idle_weight(t, i)
            if w > 0:
                pose["dy"] += w * 0.025 * math.sin(2 * math.pi * 1.7 * t + self.x * 0.01)
                pose["tor"] += w * 1.2 * math.sin(2 * math.pi * 1.7 * t + 1.0 + self.x * 0.01)
        return pose

    def idle_weight(self, t, i):
        if i is not None:
            e = self.track[i]
            if e["nobob"]: return 0.0
            end = e["sched"][-1][0]
            if t < end: return 0.0
            since = t - end
        else:
            since = 1.0
        nxt = [e["sched"][0][0] for e in self.track if e["sched"][0][0] > t]
        until = (min(nxt) - t) if nxt else 1.0
        return rig.ease(min(since, until) / 0.3)

    def J(self, t):
        return rig.fk(self.pose(t), self.x, self.ground, self.U, self.face)

    def phase_info(self, t):
        i = self.active(t)
        if i is None: return None
        e = self.track[i]
        return e, interp(e["sched"], t)


class Scene:
    def __init__(self, name, mode="full", tint="neutral", color="white", title=None):
        self.name, self.mode, self.tint, self.color, self.title = name, mode, tint, color, title
        self.t0, self.t1 = SPANS[name]
        self.dur = self.t1 - self.t0
        self.actors, self.ov, self.cams, self.events = [], [], {}, []

    def actor(self, *a, **k):
        A = Actor(*a, **k); self.actors.append(A); return A

    def add(self, kind, t0, t1, **kw):
        self.ov.append(dict(kind=kind, t0=t0, t1=t1, **kw))

    def cam(self, panel, t0, t1, z, cx, cy):
        self.cams.setdefault(panel, []).append((t0, t1, z, cx, cy))

    def ev(self, t, typ, **kw):
        self.events.append(dict(t=t, type=typ, **kw))

    def speed_windows(self, sched, rt, panel="full", label="0.25x"):
        """Label slow/frozen spans of a replay schedule."""
        out = []
        for (t0, p0), (t1, p1) in zip(sched, sched[1:]):
            r = abs(p1 - p0) / max(1e-6, t1 - t0) * rt
            txt = "FREEZE" if r < 0.02 else (label if r < 0.6 else None)
            if txt: self.add("speed", t0, t1, text=txt, panel=panel)


def cam_at(scene, panel, t):
    P = PANELS[panel]
    z, cx, cy = 1.0, P["cx"], P["cy"]
    for (t0, t1, z1, cx1, cy1) in scene.cams.get(panel, []):
        if t < t0: break
        u = rig.ease((t - t0) / max(1e-6, t1 - t0))
        z, cx, cy = z + (z1 - z) * u, cx + (cx1 - cx) * u, cy + (cy1 - cy) * u
    return z, cx, cy


# ============================================================================ scenes
def xs(panel):
    P = PANELS[panel]
    xa = 380 if panel == "full" else 420
    return xa, xa + 1.8 * P["U"]


RELAX = dict(STANCE, fsa=8, fea=4, bsa=-6, bea=-2, tor=178, hd=6, fha=10, bha=-10, bka=-6, bfa=88)


def scene_hook():
    S = Scene("hook", "full", "neutral", title="vs")
    blue = S.actor("blue", 330, 1, "full", bob=False)
    red = S.actor("red", 750, -1, "full", bob=False)
    ti, tr = 0.55, 2.55
    blue.play(rig.k1_kick(0.15), [(0, 0), (ti, 0.40), (tr, 0.40), (tr + 0.85, 1.0)], fx=["clash"], rt=0.75)
    red.play(rig.mt_kick(0.15, through=False), [(0, 0), (ti, 0.45), (tr, 0.45), (tr + 0.95, 1.0)],
             fx=["mute"], rt=1.0)
    S.add("tags", 0, S.dur + 1)
    S.add("flash", ti, ti + 0.25, color=COL["white"], a=0.28)
    S.add("speed", ti, tr, text="FREEZE", panel="full")
    S.add("pop", W("hook", "same") - 0.05, W("hook", "totally") - 0.08, text="SAME KICK...",
          color=COL["white"], y=560, size=96)
    S.add("pop2", W("hook", "totally") - 0.05, S.dur - 0.05, a="TOTALLY DIFFERENT", b="WEAPON",
          y=560, size=80)
    S.cam("full", ti, ti + 1.6, 1.16, 540, 1010)
    S.cam("full", tr, tr + 0.8, 1.0, 540, 960)
    S.ev(ti, "bell")
    return S


def scene_muay():
    S = Scene("muay", "full", "red", "red", title=[("MUAY THAI", "red"), (" ROUNDHOUSE", "white")])
    xa, xo = xs("full")
    red = S.actor("red", xa, 1, "full"); gray = S.actor("gray", xo, -1, "full")
    k1, k2 = W("muay", "swings"), W("muay", "bat")
    red.play(rig.mt_kick(0.1), lin(k1 - 0.45, 1.0))
    gray.play(rig.hit_react(0.8), lin(k1, 0.6))
    red.play(rig.mt_kick(0.1), lin(k2 - 0.45, 1.0))
    gray.play(rig.hit_react(0.8), lin(k2, 0.6))
    R0 = k2 + 0.62
    tH = W("muay", "turns") - 0.05
    tA = W("muay", "swings", 1) - 0.1
    tP = W("muay", "power") - 0.04
    tD = W("muay", "doesn")
    sched = [(R0, 0.0), (R0 + 0.7, 0.19), (tH, 0.19), (tH + 0.4, 0.30), (tA, 0.30), (tA + 0.5, 0.44),
             (tP, 0.44), (tP + 0.04, 0.45), (tD, 0.45), (tD + 1.8, 0.95), (tD + 2.0, 1.0)]
    red.play(rig.mt_kick(0.1), sched, blend=0.0, rt=1.0)
    gray.play(rig.hit_react(1.0), [(tP + 0.04, 0), (tP + 0.08, 0.05), (tD, 0.05), (tD + 1.8, 1.0)], blend=0.15)
    S.speed_windows(sched[:-1], 1.0)
    S.add("replay", R0, tD + 1.8)
    S.ev(R0, "bassdrop"); S.add("flash", R0, R0 + 0.25, color=COL["red"], a=0.35)
    S.add("meter", 0.2, S.dur + 1, actor=red, power=0.95, speed=0.55, tf=k1, panel="full")
    S.add("pop", W("muay", "like") - 0.05, R0 - 0.1, text="LIKE A BASEBALL BAT", color=COL["gold"], y=515, size=70)
    S.add("bigarc", k2 - 0.25, k2 + 0.45, actor=red)
    S.add("callout", R0 + 0.25, tH + 0.1, actor=red, parts=["fleg_foot"], label="RISE ON THE BALL OF THE FOOT",
          joint="ftoe", arrow="rot")
    S.add("callout", tH, tA + 0.1, actor=red, parts=["hips"], label="HIPS TURN ALL THE WAY OVER", joint="hip", arrow="rot")
    S.add("callout", tA, tP + 0.3, actor=red, parts=["barm"], label="ARM SWINGS DOWN FOR POWER", joint="bhand", arrow="swing")
    S.add("callout", W("muay", "hits") - 0.05, tD, actor=red, parts=["bleg_shin"], label="HITS WITH THE SHIN",
          joint="shin_b", arrow=None, mark="check")
    S.add("mark", W("muay", "not") - 0.03, tD, actor=red, joint="btoe", sym="x", label="NOT THE FOOT")
    S.add("callout", tD + 0.15, S.dur - 0.1, actor=red, parts=["bleg"], label="CUTS RIGHT THROUGH", joint="shin_b",
          arrow="through")
    S.cam("full", R0, R0 + 0.5, 1.28, 450, 1090)
    S.cam("full", tH, tH + 0.4, 1.22, 450, 1010)
    S.cam("full", tA, tA + 0.4, 1.16, 480, 960)
    S.cam("full", W("muay", "hits") - 0.1, W("muay", "hits") + 0.25, 1.42, 600, 1000)
    S.cam("full", tD, tD + 0.8, 1.0, 560, 960)
    return S


def scene_k1():
    S = Scene("k1", "full", "blue", "blue", title=[("K-1", "blue"), (" KICK", "white")])
    xa, xo = xs("full")
    blue = S.actor("blue", xa, 1, "full"); gray = S.actor("gray", xo, -1, "full")
    c1 = W("k1", "speed")
    blue.play(rig.k1_combo(0.1), lin(c1 - 0.56 * 1.5, 1.5))
    gray.play(rig.cover_up(), lin(c1 - 0.80, 0.8)); gray.play(rig.hit_react(0.6), lin(c1, 0.5))
    s2 = W("k1", "punch") - 0.08 * 1.4
    blue.play(rig.k1_combo(0.1), lin(s2, 1.4))
    gray.play(rig.cover_up(), lin(s2 + 0.05, 0.75)); gray.play(rig.hit_react(0.6), lin(s2 + 0.784, 0.5))
    for k, (u, txt) in enumerate([(0.08, "1"), (0.24, "2"), (0.56, "KICK!")]):
        S.add("chip", s2 + u * 1.4, W("k1", "fast") + 0.3, text=txt, idx=k, color=COL["blue"])
    s3 = W("k1", "fast") + 0.05
    blue.play(rig.k1_combo(0.1), lin(s3, 1.0))
    gray.play(rig.cover_up(), lin(s3 + 0.03, 0.5)); gray.play(rig.hit_react(0.6), lin(s3 + 0.56, 0.45))
    S.add("pop", W("k1", "fast") - 0.05, W("k1", "so") - 0.1, text="FAST & SNAPPY", color=COL["blue"], y=515, size=84)
    # slow-mo replay of the combo: opponent busy covering while the kick comes
    R0 = W("k1", "so") - 0.05
    tI = R0 + 2.4
    sched = [(R0, 0.16), (tI, 0.56), (tI + 0.66, 1.0)]
    blue.play(rig.k1_combo(0.1), sched, blend=0.0, rt=1.5)
    gray.play(rig.cover_up(), [(R0, 0.3), (R0 + 0.01, 0.5), (tI, 0.6)], blend=0.0)
    gray.play(rig.hit_react(0.7), lin(tI, 0.55))
    S.speed_windows(sched[:2], 1.5)
    S.add("replay", R0, tI)
    S.ev(R0, "bassdrop"); S.add("flash", R0, R0 + 0.25, color=COL["blue"], a=0.35)
    S.add("callout", R0 + 0.3, tI, actor=gray, parts=["farm", "barm"], label="STILL BUSY COVERING UP", joint="fhand",
          arrow=None)
    S.add("mark", W("k1", "punches") - 0.7, tI + 0.35, actor=gray, joint="chest", sym="target", label="OPEN!")
    # less windup / quicker recovery / back to guard
    L0 = W("k1", "less") - 0.12
    Q = W("k1", "quicker") - 0.08
    sch = [(L0, 0.0), (L0 + 0.2, 0.18), (Q, 0.18), (Q + 0.1, 0.40), (Q + 0.45, 0.62),
           (W("k1", "back"), 0.85), (W("k1", "guard") + 0.25, 1.0)]
    blue.play(rig.k1_kick(0.0), sch, blend=0.1, rt=0.75)
    gray.play(rig.hit_react(0.6), lin(Q + 0.1, 0.5))
    S.add("speed", L0 + 0.2, Q, text="FREEZE", panel="full")
    S.add("callout", L0 + 0.15, Q + 0.1, actor=blue, parts=["bleg"], label="LESS WINDUP", joint="bknee", arrow=None)
    S.add("callout", Q + 0.15, W("k1", "back") - 0.05, actor=blue, parts=["bleg"], label="QUICKER RECOVERY",
          joint="btoe", arrow="return")
    S.add("callout", W("k1", "back") - 0.05, S.dur - 0.05, actor=blue, parts=["farm", "barm"], label="BACK TO GUARD",
          joint="fhand", arrow=None)
    S.add("meter", 0.2, S.dur + 1, actor=blue, power=0.6, speed=0.95, tf=c1, panel="full")
    S.add("pop", W("k1", "built") - 0.05, W("k1", "it") - 0.05, text="BUILT FOR SPEED", color=COL["blue"], y=515, size=84)
    S.cam("full", R0, R0 + 0.5, 1.15, 560, 1000)
    S.cam("full", tI - 0.1, tI + 0.3, 1.0, 540, 960)
    S.cam("full", L0, L0 + 0.3, 1.18, 500, 1040)
    S.cam("full", W("k1", "back"), W("k1", "back") + 0.4, 1.0, 540, 960)
    return S


def split_actors(S, t_in=-1e9):
    xa, xo = xs("top")
    blue = S.actor("blue", xa, 1, "top"); g1 = S.actor("gray", xo, -1, "top")
    red = S.actor("red", xa, 1, "bottom"); g2 = S.actor("gray", xo, -1, "bottom")
    return blue, g1, red, g2


def scene_why():
    S = Scene("why", "split", "split", title=[("WHY? ", "white"), ("THE RULES", "gold")])
    blue, g1, red, g2 = split_actors(S)
    w0 = W("why", "why") - 0.1
    blue.play(rig.k1_kick(0.1), lin(w0, 0.75)); g1.play(rig.hit_react(0.5), lin(w0 + 0.3, 0.5))
    red.play(rig.mt_kick(0.1), lin(w0, 1.0)); g2.play(rig.hit_react(0.8), lin(w0 + 0.45, 0.6))
    S.add("stamp", W("why", "rules") - 0.03, W("why", "in") + 0.25, text="RULES", color=COL["gold"], y=842)
    S.ev(W("why", "rules"), "bell")
    tB = W("why", "in", 1) - 0.1
    S.add("dim", W("why", "in") - 0.1, tB, panel="bottom")
    S.add("dim", tB, S.dur + 1, panel="top")
    # K-1: clinch limited, constant pressure + combinations
    blue.play(rig.clinch_hold(), lin(W("why", "clinching") - 0.15, 1.3))
    S.add("ppop", W("why", "limited") - 0.05, W("why", "fights") + 0.3, text="CLINCH LIMITED", color=COL["blue"],
          panel="top", sym="x")
    tp = W("why", "pressure") - 0.18 * 0.8
    blue.play(rig.punches(), lin(tp, 0.8)); g1.play(rig.cover_up(), lin(tp, 2.2))
    tc = W("why", "combinations") - 0.08 * 1.3
    blue.play(rig.k1_combo(0.1), lin(tc, 1.3)); g1.play(rig.hit_react(0.6), lin(tc + 0.73, 0.5))
    S.add("ppop", W("why", "pressure") - 0.05, W("why", "combinations") - 0.05, text="CONSTANT PRESSURE",
          color=COL["blue"], panel="top")
    S.add("ppop", W("why", "combinations") - 0.05, tB + 0.2, text="COMBINATIONS", color=COL["blue"], panel="top")
    # Muay Thai: clinch, knee, elbow, built for damage
    tk = W("why", "knee") - 0.35 * 1.3
    red.play(rig.clinch_knee(), lin(tk, 1.3))
    g2.play(rig.hit_react(0.5), lin(W("why", "knee"), 0.4))
    te = W("why", "elbow") + 0.1
    red.play(rig.elbow(), lin(te - 0.45 * 0.8, 0.8)); g2.play(rig.hit_react(0.8), lin(te, 0.5))
    for k, (tok, txt) in enumerate([("clinch", "CLINCH"), ("knee", "KNEE"), ("elbow", "ELBOW")]):
        S.add("chip", W("why", tok) - 0.03, W("why", "so") + 0.2, text=txt, idx=k, color=COL["red"], panel="bottom")
    tch, tdm = W("why", "chosen"), W("why", "damage")
    red.play(rig.mt_kick(0.1), [(tch - 0.1, 0), (W("why", "carefully"), 0.22), (tdm - 0.06, 0.45), (tdm + 0.5, 1.0)],
             fx=["thud_big"], rt=1.0)
    g2.play(rig.hit_react(1.0), lin(tdm - 0.06, 0.6))
    S.add("ppop", W("why", "built") - 0.05, S.dur + 0.1, text="BUILT FOR DAMAGE", color=COL["red"], panel="bottom")
    return S


def scene_strength():
    S = Scene("strength", "split", "split", title=[("STRENGTHS", "gold")])
    blue, g1, red, g2 = split_actors(S)
    tK = W("strength", "k-1") - 0.2
    S.add("dim", 0, tK, panel="top"); S.add("dim", tK, S.dur + 1, panel="bottom")
    tp = W("strength", "power")
    red.play(rig.mt_kick(0.1), lin(tp - 0.45, 1.0), fx=["thud_big"]); g2.play(rig.hit_react(1.0), lin(tp, 0.6))
    S.add("meter", 0.0, S.dur + 1, actor=red, power=0.95, speed=0.55, tf=tp, panel="bottom")
    S.add("ppop", W("strength", "massive") - 0.05, W("strength", "hurts"), text="MASSIVE POWER", color=COL["red"],
          panel="bottom")
    ta, tl = W("strength", "arms"), W("strength", "legs")
    red.play(rig.mt_kick(0.75), lin(ta - 0.45 * 0.9, 0.9)); g2.play(rig.hit_react(0.8), lin(ta, 0.5))
    red.play(rig.mt_kick(-0.9), lin(tl - 0.45 * 0.9, 0.9)); g2.play(rig.hit_react(0.6), lin(tl, 0.5))
    tb = W("strength", "block")
    for tok, j, lab in [("arms", "felb", "ARMS"), ("ribs", "chest", "RIBS"), ("legs", "fknee", "LEGS")]:
        S.add("mark", W("strength", tok) - 0.08, tb + 0.4, actor=g2, joint=j, sym="target", label=lab, small=True)
    g2.play(rig.arm_block(), lin(W("strength", "even") - 0.25, 1.1))
    red.play(rig.mt_kick(0.1), lin(tb - 0.45, 1.0), fx=["thud_big"])
    S.add("ppop", W("strength", "even") - 0.05, tK + 0.15, text="EVEN THROUGH A BLOCK", color=COL["red"], panel="bottom")
    # K-1: speed and surprise, hidden in a combination
    tsu = W("strength", "surprise")
    blue.play(rig.k1_combo(0.1), lin(tsu - 0.56 * 1.3, 1.3)); g1.play(rig.cover_up(), lin(tsu - 0.65, 0.65))
    g1.play(rig.hit_react(0.6), lin(tsu, 0.5))
    S.add("meter", 0.0, S.dur + 1, actor=blue, power=0.6, speed=0.95, tf=W("strength", "speed"), panel="top")
    S.add("ppop", W("strength", "speed") - 0.05, W("strength", "it's") - 0.05, text="SPEED + SURPRISE",
          color=COL["blue"], panel="top")
    tcm = W("strength", "combination") + 0.1
    blue.play(rig.k1_combo(0.1), lin(tcm - 0.56 * 1.4, 1.4)); g1.play(rig.cover_up(), lin(tcm - 0.75, 0.75))
    g1.play(rig.hit_react(0.6), lin(tcm, 0.5))
    S.add("mark", W("strength", "hard") - 0.05, tcm, actor=g1, joint="head", sym="?", label=None)
    S.add("ppop", W("strength", "hidden") - 0.05, S.dur + 0.1, text="HIDDEN IN THE COMBO", color=COL["blue"], panel="top")
    return S


def scene_weak():
    S = Scene("weak", "full", "red", title=[("WEAKNESSES", "gold")])
    xa, xo = xs("full")
    tB = W("weak", "faster") - 0.32
    red = S.actor("red", xa, 1, "full", t_out=tB); ga = S.actor("gray", xo, -1, "full", t_out=tB)
    blue = S.actor("blue", xa, 1, "full", t_in=tB); gb = S.actor("gray", xo, -1, "full", t_in=tB)
    S.add("pop", W("weak", "every") - 0.05, W("weak", "the") - 0.05, text="EVERY WEAPON HAS A COST",
          color=COL["gold"], y=515, size=66)
    S.ev(W("weak", "cost"), "bell")
    tb = W("weak", "big")
    red.play(rig.mt_kick(0.1), [(tb - 0.1, 0.0), (tb + 0.3, 0.30)], rt=1.0)
    S.add("callout", W("weak", "commits") - 0.1, W("weak", "if") - 0.02, actor=red,
          parts=["body", "bleg", "fleg", "barm", "farm", "head", "hips"], label="COMMITS THE WHOLE BODY", joint="chest",
          arrow=None)
    tr, tc, ts = W("weak", "read"), W("weak", "caught"), W("weak", "swept")
    red.play(rig.caught_fall(), [(tr, 0.18), (tc, 0.30), (ts - 0.15, 0.62), (ts + 0.18, 0.82), (ts + 0.5, 1.0)],
             blend=0.15, rt=1.5, nobob=True)
    ga.play(rig.catch_sweep(), [(tc - 0.18, 0.0), (tc, 0.15), (ts - 0.15, 0.55), (ts, 0.70), (ts + 0.6, 1.0)], rt=1.2)
    S.add("mark", tr - 0.08, tc + 0.1, actor=ga, joint="head", sym="eye", label="READ IT")
    S.add("pop", tc - 0.03, W("weak", "countered") - 0.03, text="CAUGHT!", color=COL["red"], y=515, size=96)
    tco = W("weak", "countered")
    S.add("pop", tco - 0.03, ts - 0.05, text="COUNTERED!", color=COL["red"], y=515, size=96)
    S.ev(tco + 0.05, "punch", actor=red, joint="head")
    S.add("pop", ts - 0.03, tB - 0.05, text="SWEPT!", color=COL["red"], y=515, size=110)
    S.add("meter", 0.2, tB, actor=red, power=0.95, speed=0.55, tf=0.25, panel="full")
    # --- K-1 side
    S.add("flash", tB, tB + 0.22, color=COL["blue"], a=0.45); S.ev(tB - 0.08, "swoosh")
    S.add("meter", tB, S.dur + 1, actor=blue, power=0.6, speed=0.95, tf=tB + 0.1, panel="full")
    tpw = W("weak", "power")
    blue.play(rig.k1_kick(0.1), lin(tpw - 0.30, 0.75)); gb.play(rig.hit_react(0.35), lin(tpw, 0.45))
    S.add("pop", W("weak", "carries") - 0.05, W("weak", "and") - 0.05, text="LESS POWER PER STRIKE",
          color=COL["blue"], y=515, size=68)
    C = W("weak", "check") + 0.05
    blue.play(rig.kick_checked(), [(C - 0.3, 0.0), (C, 0.40), (C + 0.22, 0.55)], rt=0.75)
    gb.play(rig.shin_check(), [(C - 0.32, 0.0), (C, 0.30), (C + 0.22, 0.45)], rt=0.9)
    S.add("callout", W("weak", "shin") - 0.12, C, actor=gb, parts=["fleg_shin"], label="SHIN CHECK", joint="shin_f",
          arrow=None)
    S.add("stamp", C, C + 0.32, text="CHECKED!", color=COL["ice"], y=620)
    R = C + 0.32
    tI = R + 0.54
    sb = [(R, 0.22), (tI, 0.40), (tI + 0.4, 0.52)]
    blue.play(rig.kick_checked(), sb, blend=0.0, rt=0.75, fx=["crack"])
    gb.play(rig.shin_check(), [(R, 0.12), (tI, 0.30), (tI + 0.4, 0.40)], blend=0.0, rt=0.9)
    S.speed_windows(sb, 0.75)
    # porcelain cracks on the checked shins (gone while the replay rewinds, crack again on replay impact)
    S.add("crack", C, S.dur + 1, actor=blue, part="bleg", wins=[(C, R), (tI, S.dur + 1)], seed=11, amount=1.0)
    S.add("crack", C, S.dur + 1, actor=gb, part="fleg", wins=[(C, R), (tI, S.dur + 1)], seed=5, amount=0.55)
    S.add("replay", R, S.dur)
    S.ev(R, "bassdrop"); S.add("flash", R, R + 0.2, color=COL["ice"], a=0.35)
    S.add("pop", W("weak", "stop") - 0.05, S.dur - 0.02, text="STOPPED COLD", color=COL["ice"], y=515, size=92)
    S.add("frost", tI, S.dur)
    S.cam("full", tb, tb + 0.4, 1.1, 560, 1000)
    S.cam("full", tB - 0.15, tB + 0.1, 1.0, 540, 960)
    S.cam("full", C - 0.25, C, 1.3, 600, 1030)
    return S


def scene_loop():
    S = Scene("loop", "full", "neutral", title="vs")
    blue = S.actor("blue", 330, 1, "full", bob=False)
    red = S.actor("red", 750, -1, "full", bob=False)
    reset = rig.Move("reset", [(1.0, dict(STANCE), "io")], start=RELAX)
    blue.play(reset, lin(0.0, 0.9)); red.play(reset, lin(0.08, 0.9))
    S.add("tags", 0, S.dur + 1)
    ta = W("loop", "ask")
    S.add("pop", ta - 0.05, W("loop", "yourself", end=True) + 0.15, text="ASK YOURSELF...", color=COL["gold"],
          y=560, size=96)
    S.cam("full", 0.0, 0.0, 1.10, 540, 980)
    S.cam("full", 0.05, 1.0, 1.0, 540, 960)
    return S


SCENES = [scene_hook(), scene_muay(), scene_k1(), scene_why(), scene_strength(), scene_weak(), scene_loop()]
SC = {s.name: s for s in SCENES}


# ============================================================================ events
def actor_events(S):
    out = []
    P = PANELS
    for A in S.actors:
        pan = max(-0.5, min(0.5, (A.x - 540) / 600))
        for e in A.track:
            mv = e["move"]; name = mv.name
            imps = mv.impact or []
            fxs = MOVE_FX.get(name, [])
            for k, ip in enumerate(imps):
                te = inv(e["sched"], ip)
                if te is None: continue
                if not (A.t_in <= te < A.t_out): continue
                # is this impact actually reached while this entry is active?
                nxt = [o["sched"][0][0] for o in A.track if o["sched"][0][0] > e["sched"][0][0]]
                if nxt and te >= min(nxt): continue
                typ, jn = fxs[k] if k < len(fxs) else ("thud", "shin_b")
                if e["fx"] and k < len(e["fx"]) and len(imps) == 1: typ = e["fx"][k]
                elif e["fx"] and typ == "thud" and len(imps) > 1 and k == len(imps) - 1: typ = e["fx"][-1]
                if typ in ("mute", "none"): continue
                sl = abs(slope(e["sched"], te)) * e["rt"]
                slow = sl < 0.55
                J = A.J(te)
                pos = joint(J, jn)
                if typ == "clash":
                    other = [o for o in S.actors if o is not A][0]
                    p2 = joint(other.J(te), "shin_b"); pos = ((pos[0] + p2[0]) / 2, (pos[1] + p2[1]) / 2)
                out.append(dict(t=S.t0 + te, type=typ, slow=slow, pan=pan, pos=pos, panel=A.panel, scene=S.name,
                                pal=A.pal, until=S.t0 + min(A.t_out, S.dur)))
            for k in WHOOSH.get(name, []):
                if k >= len(imps): continue
                ip = imps[k]
                te = inv(e["sched"], ip)
                if te is None or not (A.t_in <= te < A.t_out): continue
                nxt = [o["sched"][0][0] for o in A.track if o["sched"][0][0] > e["sched"][0][0]]
                if nxt and te >= min(nxt): continue
                pre = max(e["sched"][0][1], ip - 0.22)
                ts = inv(e["sched"], pre) if pre > e["sched"][0][1] else e["sched"][0][0]
                ts = ts if ts is not None else te - 0.2
                sl = abs(slope(e["sched"], te - 0.01)) * e["rt"]
                out.append(dict(t=S.t0 + ts, type="whoosh", dur=max(0.12, te - ts), slow=sl < 0.55, pan=pan,
                                scene=S.name))
    for ev in S.events:
        d = dict(ev); d["t"] = S.t0 + ev["t"]; d["scene"] = S.name
        if "actor" in d:
            A = d.pop("actor"); d["pos"] = joint(A.J(ev["t"]), d.pop("joint")); d["panel"] = A.panel
            d["pan"] = (A.x - 540) / 600; d["slow"] = False
        out.append(d)
    return out


EVENTS = []
for _S in SCENES:
    EVENTS += actor_events(_S)
for _S in SCENES[1:]:
    EVENTS.append(dict(t=_S.t0 - 0.12, type="swoosh", scene=_S.name))
EVENTS.sort(key=lambda e: e["t"])

# ============================================================================ captions
SENT_COL = {"hook": [None, "blue", "red"], "muay": ["red"] * 4, "k1": ["blue"] * 3,
            "why": ["blue", "red", "blue", "red"], "strength": ["red", "red", "blue", "blue"],
            "weak": ["red", "red", "red", "blue"], "loop": [None]}

WORDS = []
for _s in ORDER:
    ws = WJ[_s]["words"]; i = 0
    for si, sent in enumerate(SCRIPT[_s]):
        n = len(sent.split())
        for j in range(n):
            w = ws[i + j]
            c = SENT_COL[_s][si]
            if c is None:
                if _s == "hook": c = "blue" if j < 2 else "red"
                else: c = "blue" if j < 7 else "red"
            WORDS.append(dict(w=w["w"], s=SPANS[_s][0] + VO[_s] + w["s"], e=SPANS[_s][0] + VO[_s] + w["e"],
                              col=c, sent=(_s, si), scene=_s))
        i += n


def _chunks():
    out = []
    by_sent = {}
    for w in WORDS: by_sent.setdefault(w["sent"], []).append(w)
    for key in sorted(by_sent, key=lambda k: by_sent[k][0]["s"]):
        ws = by_sent[key]
        cur, groups = [], []
        for k, w in enumerate(ws):
            cur.append(w)
            chars = sum(len(x["w"]) for x in cur)
            punct = re.search(r"[,.?:!]$|\.\.\.$", w["w"]) is not None
            nxt_gap = ws[k + 1]["s"] - w["e"] if k + 1 < len(ws) else 0
            if len(cur) >= 4 or (len(cur) >= 2 and punct) or (len(cur) >= 3 and chars >= 15) or nxt_gap > 0.35:
                groups.append(cur); cur = []
        if cur: groups.append(cur)
        # avoid 1-word chunks when the sentence has more words
        fixed = []
        for g in groups:
            if len(g) == 1 and fixed and len(fixed[-1]) < 4 and len(ws) > 1:
                fixed[-1] = fixed[-1] + g
            elif len(g) == 1 and fixed and len(fixed[-1]) == 4:
                last = fixed[-1]; fixed[-1] = last[:3]; fixed.append([last[3]] + g)
            else:
                fixed.append(g)
        if len(fixed) > 1 and len(fixed[0]) == 1:
            fixed[1] = fixed[0] + fixed[1]; fixed = fixed[1:]
        out += fixed
    chunks = []
    for k, g in enumerate(out):
        t_show = g[0]["s"] - 0.04
        chunks.append(dict(words=g, t_show=t_show))
    for k, c in enumerate(chunks):
        nxt = chunks[k + 1]["t_show"] if k + 1 < len(chunks) else 1e9
        c["t_hide"] = min(nxt, c["words"][-1]["e"] + 0.45)
    return chunks


CHUNKS = _chunks()
CAPTIONS = False   # bottom-of-screen subtitles removed; pops now mark on-screen text appearing
for _S in SCENES:
    for _o in _S.ov:
        if _o["kind"] in ("pop", "pop2", "ppop", "chip", "callout", "mark") and _o["t0"] >= 0:
            EVENTS.append(dict(t=_S.t0 + _o["t0"], type="pop"))
EVENTS.sort(key=lambda e: e["t"])


def validate():
    bad = []
    for S in SCENES:
        for A in S.actors:
            for e in A.track:
                ts = [t for t, _ in e["sched"]]
                if any(b < a for a, b in zip(ts, ts[1:])): bad.append((S.name, e["move"].name, e["sched"]))
                if ts[0] < -0.01 or ts[-1] > S.dur + 0.6: bad.append((S.name, e["move"].name, "out of scene", ts))
    return bad


def scene_at(t):
    for S in SCENES:
        if S.t0 <= t < S.t1: return S
    return SCENES[-1]


if __name__ == "__main__":
    print("TOTAL", TOTAL, "frames", NFRAMES)
    for S in SCENES: print(f"{S.name:9s} {S.t0:6.2f} - {S.t1:6.2f}")
    from collections import Counter
    print(Counter(e["type"] for e in EVENTS))
    print("schedule problems:", validate())
    print(len(CHUNKS), "chunks; sizes", Counter(len(c["words"]) for c in CHUNKS))
    print([" ".join(w["w"] for w in c["words"]) for c in CHUNKS][:40])
