"""The whole story as time functions: character tracks, block edits, particles,
items, camera keys and sound events. Everything is a pure function of t so
frames can be rendered in parallel and in any order."""
import math
from bisect import bisect_right
import numpy as np
from tex import *
from world import *

FPS = 30
NF = 1800
T_END = (NF - 1) / FPS          # last frame time; state(T_END) == state(0)
LIP = 0.1                       # feet sink a little into the top face
GY = 40 + LIP                   # meadow ground
HX, PXX = 13.35, 11.5           # hero/pet home spots (first & last frame)
HOLD_ARM = 134                  # fist raised, ready to punch
BEAT = 0.625                    # 96 bpm
SIXT = BEAT / 4
TAU = 2 * math.pi


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def per(t, k):                  # periodic with exactly k cycles over the loop
    return math.sin(TAU * k * t / T_END)


def breath(t):
    return 0.016 * per(t, 40)


def blinking(t, off=1.5):
    return ((t + off) % 3.1) < 0.1


def P(x, y, face=1, **kw):
    d = dict(x=x, y=y, face=face, sx=1.0, sy=1.0, legN=0.0, legF=0.0, armN=0.0, armF=0.0,
             lean=0.0, sit=0, blink=False, rod=False, hold=None, ghost=False, ext=0.0, shake=0.0)
    d.update(kw)
    return d


def PET(x, y, face=1, **kw):
    d = dict(x=x, y=y, face=face, sx=1.0, sy=1.0, rot=0.0, legph=0.0, blink=False, clip=None,
             ghost=False)
    d.update(kw)
    return d


class Track:
    def __init__(self):
        self.t0s, self.segs = [], []

    def add(self, t0, t1, fn):
        assert not self.t0s or t0 >= self.t0s[-1] - 1e-9, (t0, self.t0s[-1])
        self.t0s.append(t0)
        self.segs.append((t0, t1, fn))

    def __call__(self, t):
        i = max(0, bisect_right(self.t0s, t) - 1)
        t0, t1, fn = self.segs[i]
        return fn(min(max(t, t0), t1))

    def end(self):
        return self.segs[-1][1] if self.segs else 0.0


def hold_pose(t):
    """The fist-raised pose of the first and last frame."""
    return P(HX, GY, 1, sy=1 + breath(t), armN=HOLD_ARM + 2 * per(t, 40), armF=-12, legN=12,
             legF=-10, lean=3)


def pet_idle_fn(x, y, face=1, off=0.0):
    def f(t):
        return PET(x, y, face, sy=1 + 0.035 * per(t, 40), sx=1 - 0.02 * per(t, 40),
                   blink=blinking(t, 0.7 + off))
    return f


def pet_home(t):
    return pet_idle_fn(PXX, GY, 1)(t)


def arm_e(p):
    """Punch extension curve: 1 at a hit (p=0), retract, wind up, snap."""
    if p < 0.12:
        return 1.0
    if p < 0.6:
        return 1 - (p - 0.12) / 0.48
    if p < 0.82:
        return 0.0
    return (p - 0.82) / 0.18


class Story:
    def __init__(self):
        self.wt = WorldTimeline()
        self.g = self.wt.fg0.copy()
        self.hero, self.pet, self.slime = Track(), Track(), Track()
        self.items, self.parts, self.sparks, self.breaks = [], [], [], []
        self.places, self.falls, self.wobbles, self.ripples = [], [], [], []
        self.flashes, self.rings, self.marks, self.streaks = [], [], [], []
        self.sounds, self.zooms, self.nudges, self.camkeys = [], [], [], []
        self.torch_t = {}
        self.ghost_iv, self.rod_iv = [], []
        self.bobber = None
        self.fish = None
        self.sapgrow = None
        self.rng = np.random.default_rng(5)
        self.TEX, self.LIP, self.CRACK, self.T = build_textures()

    # ------------------------------------------------------------ helpers
    def snd(self, t, name, **kw):
        self.sounds.append((t, name, kw))

    def edit(self, t, x, y, typ):
        self.wt.add(t, x, y, typ)
        self.g[y, x] = typ

    def solid(self, typ):
        return typ in SOLID and typ != LEAVES or typ == LEAVES

    def top_at(self, x, yhint):
        c = int(math.floor(x))
        r0 = int(math.floor(yhint)) - 2
        for r in range(max(r0, 1), H):
            if self.g[r, c] in SOLID and self.g[r - 1, c] not in SOLID:
                return r
        return H - 1

    def floor_below(self, x, y):
        c = int(math.floor(x))
        for r in range(int(math.floor(y)), H):
            if self.g[r, c] in SOLID or self.g[r, c] == WATER:
                return r
        return H - 1

    def material(self, x, y):
        c = int(math.floor(x))
        r = int(round(y - LIP))
        b = self.g[min(max(r, 0), H - 1), c]
        return {GRASS: 'grass', DIRT: 'grass', SAND: 'sand', SANDSTONE: 'sand', PLANKS: 'wood',
                LOG: 'wood', ROOF: 'wood', STONE: 'stone', COBBLE: 'stone', DEEP: 'stone',
                COAL: 'stone', ORE: 'stone'}.get(b, 'grass')

    def profile(self, x0, x1, yhint):
        lo, hi = int(math.floor(min(x0, x1))) - 1, int(math.floor(max(x0, x1))) + 2
        hs = {c: self.top_at(c + 0.5, yhint) for c in range(lo, hi + 1)}

        def y_at(x):
            c = int(math.floor(x))
            f = x - c
            h = hs.get(c, yhint)
            if f > 0.7 and hs.get(c + 1, h) != h:
                u = (f - 0.7) / 0.6
                return lerp(h, hs[c + 1], smooth(u)) - 0.35 * math.sin(math.pi * u) + LIP
            if f < 0.3 and hs.get(c - 1, h) != h:
                u = (f + 0.3) / 0.6
                return lerp(hs[c - 1], h, smooth(u)) - 0.35 * math.sin(math.pi * u) + LIP
            return h + LIP
        return y_at

    def walk(self, track, t0, t1, x0, x1, yhint, run=False, pet=False, steps=True, ghost=False):
        prof = self.profile(x0, x1, yhint)
        face = 1 if x1 > x0 else -1
        stride = 0.9 if not pet else 0.55
        sw = 40 if run else 30

        def f(t):
            u = (t - t0) / max(t1 - t0, 1e-6)
            x = lerp(x0, x1, u)
            ph = abs(x - x0) / stride * TAU
            y = prof(x)
            if pet:
                return PET(x, y - 0.06 * abs(math.sin(ph)), face, legph=ph,
                           sy=1 + 0.06 * math.sin(2 * ph), sx=1 - 0.04 * math.sin(2 * ph), ghost=ghost)
            return P(x, y - 0.035 * abs(math.sin(ph)), face, legN=sw * math.sin(ph),
                     legF=-sw * math.sin(ph), armN=-sw * 0.9 * math.sin(ph),
                     armF=sw * 0.9 * math.sin(ph), lean=8 if run else 3, ghost=ghost)
        track.add(t0, t1, f)
        if steps:
            n = int(abs(x1 - x0) / (stride / 2))
            for k in range(1, n + 1):
                xs = x0 + face * k * stride / 2
                ts = t0 + (t1 - t0) * (k * stride / 2) / abs(x1 - x0)
                self.snd(ts, 'step' if not pet else 'pawstep', mat=self.material(xs, prof(xs)),
                         v=0.9 if run else 0.7)
        return prof

    def jump(self, track, t0, t1, x0, y0, x1, y1, h, pet=False, face=None, sound=True):
        face = face or (1 if x1 >= x0 else -1)

        def f(t):
            u = (t - t0) / (t1 - t0)
            x = lerp(x0, x1, u)
            y = lerp(y0, y1, u) - 4 * h * u * (1 - u)
            sy = 1 + 0.22 * (1 - u) ** 2 + 0.12 * u ** 4
            sx = 1 / math.sqrt(sy)
            if pet:
                return PET(x, y, face, sx=sx, sy=sy, legph=1.2)
            return P(x, y, face, sx=sx, sy=sy, legN=28, legF=-18, armN=150, armF=118, lean=6)
        track.add(t0, t1, f)
        if sound:
            self.snd(t0, 'jump' if not pet else 'pethop', v=0.6)

    def squash(self, track, t0, t1, x, y, face, s0, s1, pet=False, **kw):
        def f(t):
            u = smooth((t - t0) / (t1 - t0))
            sy = lerp(s0, s1, u)
            sx = 1 / math.sqrt(sy)
            if pet:
                return PET(x, y, face, sx=sx, sy=sy, **kw)
            return P(x, y, face, sx=sx, sy=sy, legN=10, legF=-10, armN=20, armF=-20, **kw)
        track.add(t0, t1, f)

    def land(self, track, t0, t1, x, y, face, pet=False, amt=0.3, dust=True, mat='grass'):
        def f(t):
            u = (t - t0) / (t1 - t0)
            sy = 1 - amt * math.exp(-5 * u) * math.cos(u * 7)
            sx = 1 / math.sqrt(sy)
            if pet:
                return PET(x, y, face, sx=sx, sy=sy)
            return P(x, y, face, sx=sx, sy=sy, legN=8, legF=-8, armN=25, armF=-25)
        track.add(t0, t1, f)
        if dust:
            self.puff(t0, x, y - LIP, n=8 if not pet else 4, spread=0.6)
        self.snd(t0, 'land' if not pet else 'pawstep', mat=mat, v=0.9 if not pet else 0.6)

    def idle(self, track, t0, t1, x, y, face, pet=False, **kw):
        if pet:
            track.add(t0, t1, pet_idle_fn(x, y, face))
            return

        def f(t):
            d = P(x, y, face, sy=1 + breath(t), armN=6 + 3 * per(t, 40), armF=-5, blink=blinking(t))
            d.update(kw)
            return d
        track.add(t0, t1, f)

    def shoulder(self, d):
        return d['x'] + d['face'] * 0.03, d['y'] - 17.5 / 16 * d['sy']

    def aim(self, x, y, face, tx, ty):
        sx, sy = x + face * 0.03, y - 17.5 / 16
        return math.degrees(math.atan2((tx - sx) * face, ty - sy))

    def punch(self, t0, t1, x, y, face, hits, period, target, windup=50, rest=10, crouch=1.0, start=None, **kw):
        """Hero punching segment. hits: list of hit times inside [t0, t1]."""
        a0 = target + windup

        def f(t):
            if t < hits[0]:
                p = (t - (hits[0] - period)) / period
                e = arm_e(min(max(p, 0.6), 0.999))
            elif t <= hits[-1]:
                i = max(0, bisect_right(hits, t) - 1)
                e = arm_e((t - hits[i]) / period)
            else:
                e = max(0.0, 1 - (t - hits[-1]) / (0.6 * period))
            arm = target + windup * (1 - e)
            if start is not None and t < hits[0]:
                w = smooth((t - t0) / max(hits[0] - 0.2 * period - t0, 0.01))
                arm = lerp(start, arm, w)
            if t > hits[-1] + 0.6 * period:
                arm = lerp(a0, rest, smooth((t - hits[-1] - 0.6 * period) / 0.25))
            d = P(x, y, face, sy=crouch + breath(t), sx=1 / math.sqrt(crouch), armN=arm,
                  armF=-15, legN=12, legF=-10, lean=3 + 7 * e, ext=2.0 * e)
            d.update(kw)
            return d
        self.hero.add(t0, t1, f)

    def burst(self, t, x, y, typ, n=26, speed=1.0, emissive=False):
        tex = self.T.get(typ)
        rng = self.rng
        for _ in range(n):
            if tex is not None:
                yy, xx = rng.integers(0, 16, 2)
                c = tex[yy, xx, :3]
                if tex[yy, xx, 3] < 0.3:
                    c = tex[8, 8, :3]
            else:
                c = np.array([200, 200, 200])
            px = x + 0.5 + rng.uniform(-0.4, 0.4)
            py = y + 0.5 + rng.uniform(-0.4, 0.4)
            fl = self.floor_below(px, py + 0.01)
            self.parts.append((t, rng.uniform(0.55, 1.1), px, py, rng.uniform(-3.5, 3.5) * speed,
                               rng.uniform(-8, -2) * speed, 32.0, fl, rng.choice([1.5, 2, 2.5]),
                               c[0], c[1], c[2], 1 if emissive else 0))

    def chips(self, t, x, y, typ, n=4, side=-1):
        tex = self.T.get(typ)
        for _ in range(n):
            yy, xx = self.rng.integers(0, 16, 2)
            c = tex[yy, xx, :3] if tex is not None else (200, 200, 200)
            px = x + (0.0 if side < 0 else 1.0)
            py = y + self.rng.uniform(0.2, 0.8)
            fl = self.floor_below(px + side * 0.1, py)
            self.parts.append((t, 0.5, px, py, side * self.rng.uniform(1, 3), self.rng.uniform(-5, -1),
                               32.0, fl, 1.2, c[0], c[1], c[2], 0))

    def puff(self, t, x, y, n=7, spread=0.8, col=(235, 232, 225)):
        for i in range(n):
            ang = self.rng.uniform(math.pi * 0.9, math.pi * 2.1)
            sp = self.rng.uniform(0.8, 2.2) * spread
            self.parts.append((t, self.rng.uniform(0.35, 0.6), x + self.rng.uniform(-0.3, 0.3), y - 0.05,
                               math.cos(ang) * sp * 1.6, -abs(math.sin(ang)) * sp * 0.6, -1.0, 999,
                               self.rng.choice([2, 2.5, 3]), col[0], col[1], col[2], 2))

    def drops(self, t, x, y, n=14, col=(120, 180, 255)):
        for _ in range(n):
            self.parts.append((t, self.rng.uniform(0.5, 0.9), x + self.rng.uniform(-0.3, 0.3), y,
                               self.rng.uniform(-2.5, 2.5), self.rng.uniform(-7, -3), 30.0,
                               y + 0.15, self.rng.choice([1.5, 2]), col[0], col[1], col[2], 3))

    def sparkle(self, t, x, y, n=8, rad=0.8, life=0.7, col=(255, 250, 200), size=5):
        for _ in range(n):
            self.sparks.append((t + self.rng.uniform(0, 0.25), life * self.rng.uniform(0.7, 1.2),
                                x + self.rng.uniform(-rad, rad), y + self.rng.uniform(-rad, rad),
                                size * self.rng.uniform(0.7, 1.2), col))

    def backpack(self, t):
        d = self.hero(t)
        return d['x'] - d['face'] * 0.32, d['y'] - 0.85 * d['sy']

    def item(self, t0, x, y, kind, t_suck, pop=True, vy=-5.5):
        """A dropped item cube: pops out, bobs and spins, then is sucked into the backpack."""
        fl = self.floor_below(x, y + 0.3) - 0.28
        story = self
        vx = self.rng.uniform(-0.6, 0.6)

        def pos(t):
            dt = t - t0
            g = 26.0
            yy = y + vy * dt + 0.5 * g * dt * dt
            if yy > fl and dt > 0.05:
                tl = (-vy + math.sqrt(vy * vy + 2 * g * (fl - y))) / g
                yy = fl - 0.07 - 0.07 * math.sin(TAU * 1.4 * (dt - tl))
                xx = x + vx * tl
            else:
                xx = x + vx * dt
            if t >= t_suck:
                u = min((t - t_suck) / 0.25, 1.0)
                bx, by = story.backpack(t)
                xx, yy = lerp(xx, bx, u * u), lerp(yy, by, u * u)
                return xx, yy, dt * 5.0, 1.0 - 0.6 * u * u
            return xx, yy, dt * 5.0, 1.0
        self.items.append(dict(t0=t0, t1=t_suck + 0.25, kind=kind, pos=pos))
        if pop:
            self.snd(t_suck + 0.25, 'pickup')

    def break_block(self, t0, period, n, x, y, item=True, suck=0.6, mat=None, emissive=False):
        typ = int(self.g[y, x])
        mat = mat or {LOG: 'wood', LEAVES: 'leaf', GLASS: 'glass', SAND: 'sand', SANDSTONE: 'stone',
                      STONE: 'stone', ORE: 'stone', COBBLE: 'stone', PLANKS: 'wood',
                      DIRT: 'grass', GRASS: 'grass'}.get(typ, 'stone')
        hits = [t0 + period * (k + 1) for k in range(n)]
        t1 = hits[-1]
        self.breaks.append(dict(x=x, y=y, typ=typ, t0=t0, t1=t1, hits=hits))
        for h in hits[:-1]:
            self.snd(h, 'hit', mat=mat)
            self.chips(h, x, y, typ, n=3)
        self.edit(t1, x, y, AIR)
        self.burst(t1, x, y, typ, n=30)
        self.snd(t1, 'break', mat=mat)
        if item:
            kind = ('block', typ)
            self.item(t1, x + 0.5, y + 0.5, kind, t1 + suck)
        if typ == ORE:
            self.sparkle(t1, x + 0.5, y + 0.5, n=12, rad=0.7, col=(160, 255, 240))
        return hits, t1

    def place(self, t, x, y, typ, dust=True, nudge=0.6, sound=True, big=False):
        self.edit(t, x, y, typ)
        self.places.append((t, x, y, typ))
        if dust:
            self.puff(t + 0.05, x + 0.5, y + 1.0, n=6 if not big else 10, spread=0.7)
        if sound:
            mat = {LOG: 'wood', PLANKS: 'wood', ROOF: 'wood', DOOR_B: 'wood', DOOR_T: 'wood',
                   GLASS: 'glass', COBBLE: 'stone', LEAVES: 'leaf', TORCH: 'wood',
                   SAPLING: 'leaf'}.get(typ, 'stone')
            self.snd(t, 'place', mat=mat, v=1.0 if big else 0.8)
        if nudge:
            self.nudges.append((t, nudge * (1.6 if big else 1.0)))

    def zoom(self, t, amt=0.08):
        self.zooms.append((t, amt))

    def cam(self, t, fx, fy, s):
        self.camkeys.append((t, fx, fy, s))

    # ------------------------------------------------------------ the story
    def build(self):
        self.scene_hook_gather()
        self.scene_build()
        self.scene_explore()
        self.scene_chase()
        self.scene_chill()
        self.scene_loop()
        self.finalize()
        return self

    def scene_hook_gather(self):
        h, pt = self.hero, self.pet
        hx, gy = HX, GY
        # ---- 0-3 HOOK
        h.add(0.0, 0.3, hold_pose)
        pt.add(0.0, 1.7, pet_home)
        a1 = self.aim(hx, gy, 1, 14.5, 38.75)
        hits, t1 = self.break_block(0.25, 0.2, 7, 14, 38, suck=0.62)
        self.punch(0.3, 2.45, hx, gy, 1, hits, 0.2, a1, windup=HOLD_ARM - a1 + 2 * per(0.3, 40), rest=12)
        self.zoom(t1, 0.12)
        self.nudges.append((t1, 1.6))
        # pet jumps in surprise
        self.squash(pt, 1.7, 1.78, PXX, gy, 1, 1.0, 0.7, pet=True)
        self.jump(pt, 1.78, 2.18, PXX, gy, PXX - 0.15, gy, 0.9, pet=True, face=1, sound=False)
        self.land(pt, 2.18, 2.5, PXX - 0.15, gy, 1, pet=True, dust=False)
        self.marks.append((1.74, PXX + 0.4, gy - 0.9))
        self.snd(1.74, 'yip', p=1.2)
        self.idle(pt, 2.5, 3.4, PXX - 0.15, gy, 1, pet=True)
        # second log (lower)
        a2 = self.aim(hx, gy, 1, 14.5, 39.5)
        hits2, t2 = self.break_block(2.55, 0.18, 4, 14, 39, suck=0.35)
        self.punch(2.45, 3.45, hx, gy, 1, hits2, 0.18, a2, windup=60, rest=150, crouch=0.94, start=12)
        # tree top falls down 2 blocks (cartoon gravity)
        cells = [(x, y, LOG) for (x, y) in TREE_LOGS if y < 38] + [(x, y, LEAVES) for (x, y) in TREE_LEAVES]
        for (x, y, typ) in cells:
            self.edit(3.45, x, y, AIR)
        self.falls.append(dict(t0=3.45, t1=3.83, cells=cells, dy=2))
        for (x, y, typ) in cells:
            self.edit(3.83, x, y + 2, typ)
        self.snd(3.83, 'thud', v=1.0)
        self.snd(3.86, 'leaf', v=0.9)
        self.nudges.append((3.83, 2.4))
        self.zoom(3.83, 0.05)
        for k in range(10):
            lx, ly = TREE_LEAVES[self.rng.integers(len(TREE_LEAVES))]
            self.parts.append((3.84, 0.9, lx + 0.5, ly + 2.5, self.rng.uniform(-1.5, 1.5), -1.5, 4.0,
                               41.0, 2, 79, 168, 58, 0))
        h.add(3.45, 3.95, lambda t: P(hx, gy, 1, sy=1 + breath(t), armN=lerp(150, 120, smooth((t - 3.45) / 0.5)),
                                      armF=-8, lean=-4 if t < 3.83 else 2, legN=6, legF=-6,
                                      shake=0.04 if 3.83 < t < 3.95 else 0))
        self.squash(pt, 3.4, 3.83, PXX - 0.15, gy, 1, 1.0, 0.92, pet=True)
        self.jump(pt, 3.83, 4.13, PXX - 0.15, gy, PXX, gy, 0.5, pet=True, face=1, sound=False)
        self.snd(3.86, 'chirp', p=1.0)
        self.idle(pt, 4.13, 8.65, PXX, gy, 1, pet=True)
        # chop the rest of the trunk, now within reach
        hits3, t3 = self.break_block(3.95, 0.16, 5, 14, 38, suck=0.42)
        self.punch(3.95, 4.85, hx, gy, 1, hits3, 0.16, a1, windup=48, rest=110, start=120)
        hits4, t4 = self.break_block(4.87, 0.15, 4, 14, 39, suck=0.38)
        self.punch(4.85, 5.75, hx, gy, 1, hits4, 0.15, a2, windup=55, rest=20, crouch=0.94, start=110)
        self.zoom(t4, 0.06)
        # leaves decay into particles
        leaves = [(x, y + 2) for (x, y) in TREE_LEAVES]
        order = list(self.rng.permutation(len(leaves)))
        for i, k in enumerate(order):
            lx, ly = leaves[k]
            tt = 5.75 + i * 0.07
            self.edit(tt, lx, ly, AIR)
            for _ in range(5):
                c = self.T[LEAVES][self.rng.integers(16), self.rng.integers(16), :3]
                self.parts.append((tt, self.rng.uniform(0.5, 0.9), lx + self.rng.uniform(0.1, 0.9),
                                   ly + self.rng.uniform(0.1, 0.9), self.rng.uniform(-1.2, 1.2),
                                   self.rng.uniform(-2, 0), 9.0, self.floor_below(lx + 0.5, ly + 1), 2,
                                   c[0], c[1], c[2], 0))
            if i % 2 == 0:
                self.snd(tt, 'leaf', v=0.55)
            if i == 13:
                self.item(tt, lx + 0.5, ly + 0.5, ('sapling',), 7.35)
        h.add(5.75, 7.8, lambda t: P(hx, gy, 1, sy=1 + breath(t), armN=12 + 6 * math.sin(t * 3), armF=-6,
                                     lean=-3, blink=blinking(t)))
        # ---- crafting: logs orbit, flash, become planks
        h.add(7.8, 9.3, lambda t: P(hx, gy - (0.25 * math.sin(math.pi * (t - 8.55) / 0.3) if 8.55 < t < 8.85 else 0),
                                    1, sy=1 + breath(t), armN=lerp(12, 168, smooth((t - 7.8) / 0.2)) if t < 9.0 else lerp(168, 10, smooth((t - 9.0) / 0.25)),
                                    armF=lerp(-6, 160, smooth((t - 7.8) / 0.2)) if t < 9.0 else lerp(160, -6, smooth((t - 9.0) / 0.25)),
                                    lean=-2))
        cx, cy = hx, gy - 2.7
        story = self
        for i in range(4):
            ti = 7.9 + i * 0.1

            def pos(t, i=i, ti=ti):
                if t < ti + 0.15:
                    u = smooth((t - ti) / 0.15)
                    bx, by = story.backpack(t)
                    ang = TAU * i / 4 + t * 5
                    ox, oy = cx + 0.85 * math.cos(ang), cy + 0.5 * math.sin(ang)
                    return lerp(bx, ox, u), lerp(by, oy, u), t * 6, 0.6 + 0.4 * u
                r = 0.85 if t < 8.42 else 0.85 * (1 - smooth((t - 8.42) / 0.2))
                ang = TAU * i / 4 + t * (5 + 6 * (t > 8.3))
                return cx + r * math.cos(ang), cy + 0.6 * r * math.sin(ang), t * 6, 1.0
            self.items.append(dict(t0=ti, t1=8.62, kind=('block', LOG), pos=pos))
            self.snd(ti, 'blip', p=1.0 + 0.12 * i)
        self.flashes.append((8.62, 0.3, 0.35))
        self.rings.append((8.62, cx, cy, 0.45))
        self.sparkle(8.62, cx, cy, n=14, rad=0.9)
        self.snd(8.55, 'craft')
        for i in range(4):
            def pos2(t, i=i):
                ang = TAU * i / 4 + 0.4
                if t < 8.95:
                    u = smooth((t - 8.62) / 0.25)
                    return cx + 1.0 * u * math.cos(ang), cy + 0.7 * u * math.sin(ang), t * 7, 0.6 + 0.4 * u
                u = min((t - (8.95 + i * 0.07)) / 0.22, 1.0) if t > 8.95 + i * 0.07 else 0.0
                bx, by = story.backpack(t)
                ox, oy = cx + math.cos(ang), cy + 0.7 * math.sin(ang)
                return lerp(ox, bx, u * u), lerp(oy, by, u * u), t * 7, 1 - 0.6 * u * u
            te = 8.95 + i * 0.07 + 0.22
            self.items.append(dict(t0=8.62, t1=te, kind=('block', PLANKS), pos=pos2))
            self.snd(te, 'pickup')
        # pet celebrates the crafting
        self.pet_spin(7.8 + 0.85, PXX, gy, 1)
        self.idle(pt, 9.25, 11.35, PXX, gy, 1, pet=True)
        # ---- plant a sapling where the tree stood
        a3 = self.aim(hx, gy, 1, 14.5, 39.7)
        self.squash(h, 9.3, 9.5, hx, gy, 1, 1.0, 0.86)
        h.add(9.5, 9.9, lambda t: P(hx, gy, 1, sy=0.86 + 0.14 * smooth((t - 9.6) / 0.3), sx=1.05,
                                    armN=a3 + 40 * (1 - smooth((t - 9.5) / 0.12)), armF=-10, lean=8,
                                    hold=SAPLING if t < 9.62 else None))
        self.edit(9.62, 14, 39, SAPLING)
        self.places.append((9.62, 14, 39, SAPLING))
        self.puff(9.66, 14.5, 40.0, n=6, col=(150, 110, 70))
        self.snd(9.62, 'place', mat='leaf', v=0.9)
        self.snd(9.7, 'chime_small')
        self.sparkle(9.7, 14.5, 39.4, n=6, rad=0.4, col=(200, 255, 170))
        self.idle(h, 9.9, 10.5, hx, gy, 1)
        self.snd(10.0, 'chirp', p=1.15)
        h.add(10.5, 11.0, lambda t: P(hx, gy, -1, sy=1 + breath(t), armN=40 + 30 * math.sin((t - 10.5) * 25),
                                      armF=-5, blink=blinking(t)))
        self.idle(h, 11.0, 11.35, hx, gy, 1)
        # pet hops happily at the sapling
        # ---- walk toward the hill, then time-lapse zoom
        self.walk(h, 11.35, 12.0, hx, 16.2, 40)
        self.walk(pt, 11.35, 12.0, PXX, 14.0, 40, pet=True)
        self.walk(h, 12.0, 12.95, 16.2, 31.4, 40, run=True, ghost=True, steps=False)
        self.walk(pt, 12.0, 13.05, 14.0, 29.4, 40, pet=True, steps=False, ghost=True)
        self.ghost_iv.append((12.0, 21.7))
        self.snd(12.0, 'whoosh', v=1.0)
        # camera
        self.cam(0.0, 13.9, 38.9, 9.0)
        self.cam(1.5, 13.9, 38.9, 9.0)
        self.cam(2.6, 13.95, 38.85, 8.6)
        self.cam(3.3, 13.95, 38.6, 8.2)
        self.cam(3.7, 14.1, 37.3, 6.6)
        self.cam(5.6, 14.0, 37.5, 6.8)
        self.cam(7.7, 13.9, 37.9, 7.2)
        self.cam(9.2, 13.8, 38.3, 7.6)
        self.cam(11.2, 14.0, 38.5, 7.6)
        self.cam(11.9, 16.2, 38.3, 7.2)
        self.cam(12.45, ('h', 1.2), ('hy', -1.3), 6.7)
        self.cam(12.9, 36.2, 32.6, 6.0)

    def pet_spin(self, t0, x, y, face, dur=0.55, h=0.8):
        def f(t):
            u = (t - t0) / dur
            return PET(x, y - 4 * h * u * (1 - u), face, sx=math.cos(TAU * u) * (1 + 0.1 * math.sin(math.pi * u)),
                       sy=1 + 0.15 * math.sin(math.pi * u))
        self.pet.add(t0, t0 + dur, f)
        self.snd(t0 + 0.05, 'chirp', p=1.3)
        self.snd(t0 + 0.3, 'chirp', p=1.5)
        self.sparkle(t0 + dur * 0.5, x, y - 0.8, n=5, rad=0.5, col=(180, 230, 255), size=4)

    # ------------------------------------------------------------ build
    def scene_build(self):
        h, pt = self.hero, self.pet
        plan = house_plan()
        slots = []
        t = 13.125
        for i, p in enumerate(plan):
            if p[0] == 'gag':
                slots.append(dict(t=t, kind='place', x=35, y=33, typ=GLASS, wrong=True))
                t += SIXT
                slots.append(dict(t=t + SIXT, kind='break', x=35, y=33, typ=GLASS))
                t += 2 * SIXT
                continue
            x, y, typ = p
            slots.append(dict(t=t, kind='place', x=x, y=y, typ=typ))
            t += SIXT
        tt = t + SIXT
        for (x, y) in TORCH_SPOTS:
            slots.append(dict(t=tt, kind='torch', x=x, y=y, typ=TORCH))
            tt += 2 * SIXT
        t_done = tt
        rowhop = {35: 0.25, 34: 0.3, 33: 0.45, 32: 0.75, 31: 1.0, 30: 1.3, 29: 1.6, 28: 1.9, 36: 0.25}
        xs, ts, hh, faces, aims, holds = [], [], [], [], [], []
        for i, s in enumerate(slots):
            bx, by = s['x'], s['y']
            side = -1.3 if i % 2 == 0 else 1.3
            if s['kind'] == 'torch':
                side = 1.4 if bx < 36 else -1.4
            x = min(max(bx + 0.5 + side, 31.4), 41.5)
            face = 1 if bx + 0.5 > x else -1
            xs.append(x)
            ts.append(s['t'])
            hh.append(rowhop.get(by, 0.3))
            faces.append(face)
            holds.append(s['typ'] if s['kind'] != 'break' else None)
        ts = np.array(ts)
        story = self
        y0 = 36 + LIP

        def f(t):
            i = int(np.clip(np.searchsorted(ts, t), 0, len(ts) - 1))
            # window centred on slot i
            if i > 0 and t < ts[i] - (ts[i] - ts[i - 1]) / 2:
                i -= 1
            tp = ts[i]
            dtw = (ts[i + 1] - ts[i]) if i + 1 < len(ts) else SIXT * 2
            dtp = (ts[i] - ts[i - 1]) if i > 0 else SIXT
            if t < tp:
                fr = 0.5 - 0.5 * (tp - t) / (dtp / 2)
                xprev = xs[i - 1] if i > 0 else 31.4
                x = lerp(xprev, xs[i], smooth(0.5 + fr))
            else:
                fr = 0.5 + 0.5 * (t - tp) / (dtw / 2)
                xnext = xs[i + 1] if i + 1 < len(xs) else xs[i]
                x = lerp(xs[i], xnext, smooth(fr - 0.5)) if fr > 0.5 else xs[i]
            fr = min(max(fr, 0.0), 1.0)
            y = y0 - hh[i] * math.sin(math.pi * fr)
            s = slots[i]
            face = faces[i]
            a = story.aim(x, y, face, s['x'] + 0.5, s['y'] + 0.5)
            e = max(0.0, 1 - abs(fr - 0.5) * 3.5)
            sy = 1 - 0.14 * (1 - math.sin(math.pi * fr)) + 0.08 * math.sin(math.pi * fr)
            hold = holds[i] if t < tp else (holds[i + 1] if i + 1 < len(holds) else None)
            return P(x, y, face, sy=sy, sx=1 / math.sqrt(sy), armN=a + 50 * (1 - e), armF=-25,
                     legN=18 * math.sin(math.pi * fr), legF=-14 * math.sin(math.pi * fr), lean=5, ext=2 * e,
                     hold=hold, ghost=True)
        h.add(12.95, t_done + SIXT, f)
        n_place = 0
        for s in slots:
            if s['kind'] == 'place':
                big = (n_place % 4 == 0)
                self.place(s['t'], s['x'], s['y'], s['typ'], big=big, nudge=0.5)
                n_place += 1
            elif s['kind'] == 'break':
                self.edit(s['t'], s['x'], s['y'], AIR)
                self.burst(s['t'], s['x'], s['y'], GLASS, n=34, speed=1.1)
                self.snd(s['t'], 'break', mat='glass')
                self.marks.append((s['t'] + 0.03, 30.0, 37.0))
                self.snd(s['t'] + 0.08, 'yip', p=1.1)
            else:
                self.edit(s['t'], s['x'], s['y'], TORCH)
                self.torch_t[(s['x'], s['y'])] = s['t']
                self.sparkle(s['t'], s['x'] + 0.5, s['y'] + 0.2, n=5, rad=0.3, col=(255, 220, 120), size=4)
                self.snd(s['t'], 'torch_light')
                self.zoom(s['t'], 0.025)
        # pet bounces to the beat while watching
        def pf(t):
            ph = (t - 13.125) / BEAT
            u = ph % 1.0
            hop = 0.32 * math.sin(math.pi * min(u / 0.55, 1.0)) if u < 0.55 else 0.0
            sq = 1 - 0.2 * math.exp(-((u - 0.55) * 14) ** 2) if u >= 0.5 else 1 + 0.12 * math.sin(math.pi * u / 0.55)
            return PET(29.4, 38 + LIP - hop, 1, sy=sq, sx=1 / math.sqrt(sq), blink=blinking(t))
        pt.add(13.05, 23.4375 + 0.05, pf)
        # finish: sparkle burst, chime, pet happy spin, hero celebrates
        tf = 23.4375
        for (x, y) in [(33, 35), (39, 35), (36, 28), (32, 31), (40, 31), (36, 32), (34, 33), (38, 33)]:
            self.sparkle(tf, x + 0.5, y + 0.5, n=4, rad=0.7, col=(255, 245, 190), size=6)
        self.flashes.append((tf, 0.25, 0.2))
        self.snd(tf, 'finish')
        self.zoom(tf, 0.12)
        hx_end = xs[-1]
        h.add(t_done + SIXT, tf, lambda t: P(hx_end, y0, -1, sy=1 + breath(t), armN=10, armF=-5))
        self.squash(h, tf, tf + 0.1, hx_end, y0, -1, 1.0, 0.8)
        self.jump(h, tf + 0.1, tf + 0.55, hx_end, y0, hx_end - 0.2, y0, 1.0, face=-1, sound=False)
        self.land(h, tf + 0.55, tf + 0.8, hx_end - 0.2, y0, -1, mat='grass')
        hx2 = hx_end - 0.2
        self.idle(h, tf + 0.8, 25.7, hx2, y0, -1)
        self.squash(pt, tf + 0.05, tf + 0.15, 29.4, 38 + LIP, 1, 1.0, 0.8, pet=True)
        self.pet_spin(tf + 0.15, 29.4, 38 + LIP, 1, dur=0.6, h=1.0)
        self.idle(pt, tf + 0.75, 24.4, 29.4, 38 + LIP, 1, pet=True)
        self.walk(pt, 24.4, 25.3, 29.4, hx2 - 1.3, 37, pet=True)
        self.idle(pt, 25.3, 26.15, hx2 - 1.3, 36 + LIP, 1, pet=True)
        self.hx_after_build = hx2
        self.cam(13.2, 36.3, 32.5, 6.0)
        self.cam(21.5, 36.4, 32.4, 6.0)
        self.cam(23.5, 36.5, 32.4, 6.1)
        self.cam(25.7, 37.3, 31.4, 5.2)

    # ------------------------------------------------------------ explore
    def scene_explore(self):
        h, pt = self.hero, self.pet
        x0 = self.hx_after_build
        y36 = 36 + LIP
        h.add(25.7, 25.85, lambda t: P(x0, y36, 1, sy=1 + breath(t), armN=10, armF=-5))
        self.walk(h, 25.85, 27.3, x0, 47.3, 36)
        self.squash(h, 27.3, 27.45, 47.3, GY, 1, 1.0, 0.75)
        self.jump(h, 27.45, 28.15, 47.3, GY, 52.7, GY, 2.0)
        self.land(h, 28.15, 28.35, 52.7, GY, 1, mat='sand')
        self.snd(26.0, 'whoosh', v=0.6)
        # look back at the pet in the river
        h.add(28.35, 29.5, lambda t: P(52.7, GY, -1 if t < 29.35 else 1, sy=1 + breath(t),
                                       armN=10 + (50 * math.sin((t - 28.9) * 18) if 28.9 < t < 29.25 else 0),
                                       armF=-5, blink=blinking(t)))
        # pet: falls short into the river
        px0 = x0 - 1.3
        self.walk(pt, 26.15, 27.6, px0, 46.6, 36, pet=True)
        self.squash(pt, 27.6, 27.72, 46.6, GY, 1, 1.0, 0.75, pet=True)
        self.jump(pt, 27.72, 28.22, 46.6, GY, 49.5, 40.55, 1.4, pet=True)
        self.drops(28.22, 49.5, 40.2, n=18)
        self.ripples.append((28.22, 49.5, 40.2))
        self.snd(28.22, 'splash', v=1.0)
        self.snd(28.35, 'bubbles')
        self.snd(28.4, 'yip', p=0.9)
        def swim(t):
            u = (t - 28.22) / (29.05 - 28.22)
            x = lerp(49.5, 51.4, smooth(u))
            return PET(x, 40.55 + 0.05 * math.sin(t * 12), 1, legph=t * 25, clip=40.25, rot=4 * math.sin(t * 10))
        pt.add(28.22, 29.05, swim)
        for k in range(3):
            self.ripples.append((28.5 + k * 0.22, 49.9 + k * 0.5, 40.2))
        self.jump(pt, 29.05, 29.4, 51.4, 40.55, 53.1, GY, 0.9, pet=True)
        self.land(pt, 29.4, 29.5, 53.1, GY, 1, pet=True, dust=False, mat='sand')
        def shake(t):
            return PET(53.1 + 0.05 * math.sin(t * 70), GY, 1, sx=1 + 0.12 * math.sin(t * 60), sy=1 - 0.05 * math.sin(t * 60))
        pt.add(29.5, 29.9, shake)
        self.drops(29.55, 53.1, 39.7, n=14)
        self.snd(29.55, 'shake')
        self.snd(29.85, 'chirp', p=1.2)
        # continue across the beach, jump the pit
        self.walk(h, 29.5, 30.4, 52.7, 57.1, 40)
        self.squash(h, 30.4, 30.52, 57.1, GY, 1, 1.0, 0.78)
        self.jump(h, 30.52, 31.0, 57.1, GY, 60.6, GY, 1.3)
        self.land(h, 31.0, 31.12, 60.6, GY, 1, mat='sand')
        self.walk(h, 31.12, 31.7, 60.6, 63.5, 40)
        self.walk(pt, 29.9, 30.75, 53.1, 56.7, 40, pet=True)
        self.squash(pt, 30.75, 30.85, 56.7, GY, 1, 1.0, 0.75, pet=True)
        self.jump(pt, 30.85, 31.25, 56.7, GY, 60.2, GY, 1.0, pet=True)
        self.land(pt, 31.25, 31.35, 60.2, GY, 1, pet=True, dust=True, mat='sand')
        self.walk(pt, 31.35, 31.75, 60.2, 62.0, 40, pet=True)
        self.idle(pt, 31.75, 33.95, 62.0, GY, 1, pet=True)
        # ---- dig straight down
        sx = SHAFT_X
        hx = sx + 0.5
        y = GY
        for (row, t0, per_, n) in ((40, 31.75, 0.1, 3), (41, 32.22, 0.1, 3), (42, 32.7, 0.12, 4)):
            a = self.aim(hx, row + LIP, 1, hx + 0.25, row + 0.6)
            hits, t1 = self.break_block(t0, per_, n, sx, row, suck=0.25)
            self.punch(t0, t1, hx, row + LIP, 1, hits, per_, max(a, 15), windup=70, rest=30, crouch=0.88)
            if row < 42:
                self.jump(h, t1, t1 + 0.15, hx, row + LIP, hx, row + 1 + LIP, 0.05, sound=False)
                self.land(h, t1 + 0.15, t0 + 0.47 if row == 40 else t1 + 0.18, hx, row + 1 + LIP, 1, amt=0.15, dust=False, mat='sand')
            else:
                tfall = t1
        # big fall into the cave
        def fall(t):
            u = (t - tfall) / 0.54
            yy = 42 + LIP + 6 * u * u
            return P(hx, yy, 1, sy=1.18, sx=0.92, legN=10, legF=-10, armN=165, armF=150)
        h.add(tfall, tfall + 0.54, fall)
        self.snd(tfall + 0.1, 'whoosh', v=0.5)
        tl = tfall + 0.54
        self.land(h, tl, tl + 0.28, hx, 48 + LIP, 1, amt=0.38, mat='stone')
        self.snd(tl, 'thud', v=0.9)
        self.zoom(tl, 0.08)
        self.nudges.append((tl, 2.0))
        self.marks.append((33.3, 62.4, 39.3))
        self.snd(33.32, 'chirp', p=0.95)
        # pet hops down after
        self.jump(pt, 33.95, 34.15, 62.0, GY, 63.5, 39.7, 0.5, pet=True)
        def pfall(t):
            u = (t - 34.15) / 0.48
            return PET(63.5, 39.7 + (48 + LIP - 39.7) * u * u, 1, sy=1.15, sx=0.92)
        pt.add(34.15, 34.63, pfall)
        self.land(pt, 34.63, 34.75, 63.5, 48 + LIP, 1, pet=True, amt=0.35, mat='stone')
        self.snd(34.66, 'yip', p=1.25)
        self.walk(pt, 34.75, 35.0, 63.5, 62.3, 47, pet=True)
        # torches in the dark cave
        cy = 48 + LIP
        a = self.aim(hx, cy, -1, 61.5, 47.5)
        h.add(tl + 0.28, 34.4, lambda t: P(hx, cy, -1, sy=1 + breath(t),
                                           armN=a + 45 * (1 - smooth(1 - abs(t - 34.05) / 0.12)) if abs(t - 34.05) < 0.12 else a + 45,
                                           armF=-10, hold=TORCH if t < 34.05 else None, blink=blinking(t)))
        self.edit(34.05, 61, 47, TORCH)
        self.torch_t[(61, 47)] = 34.05
        self.snd(34.05, 'torch_light')
        self.sparkle(34.05, 61.5, 47.2, n=5, rad=0.3, col=(255, 220, 120), size=4)
        self.walk(h, 34.4, 35.3, hx, 68.4, 47)
        a2 = self.aim(68.4, cy, 1, 70.5, 47.5)
        h.add(35.3, 35.55, lambda t: P(68.4, cy, 1, sy=1 + breath(t),
                                       armN=a2 + 45 * (1 - max(0, 1 - abs(t - 35.42) / 0.1)), armF=-10,
                                       hold=TORCH if t < 35.42 else None))
        self.edit(35.42, 70, 47, TORCH)
        self.torch_t[(70, 47)] = 35.42
        self.snd(35.42, 'torch_light')
        self.sparkle(35.42, 70.5, 47.2, n=5, rad=0.3, col=(255, 220, 120), size=4)
        self.walk(h, 35.55, 36.45, 68.4, 74.25, 47)
        self.idle(pt, 35.0, 35.5, 62.3, cy, 1, pet=True)
        self.walk(pt, 35.5, 36.6, 62.3, 72.4, 47, pet=True)
        self.idle(pt, 36.6, 38.25, 72.4, cy, 1, pet=True)
        # mine the glittering ore vein
        hx = 74.25
        h.add(36.45, 36.5, lambda t: P(hx, cy, 1, sy=1 + breath(t), armN=60))
        last = None
        for i, (row, t0) in enumerate(((47, 36.5), (46, 37.05), (45, 37.6))):
            a = self.aim(hx, cy, 1, 75.4, row + 0.5)
            hits, t1 = self.break_block(t0, 0.12, 4, 75, row, suck=0.4)
            t_end = t0 + 0.55 if i < 2 else 38.25
            self.punch(t0, t_end, hx, cy, 1, hits, 0.12, a, windup=50, rest=a + 50)
            self.snd(t1 + 0.04, 'chime', p=1.0 + 0.25 * i)
            last = t1
        self.zoom(last, 0.1)
        self.snd(last + 0.1, 'finish', v=0.6)
        # camera
        self.cam(25.85, ('h', 1.0), ('hy', -1.6), 6.6)
        self.cam(27.3, ('h', 1.4), ('hy', -1.0), 7.0)
        self.cam(31.4, ('h', 0.4), ('hy', -1.0), 7.0)
        self.cam(31.8, 63.4, 41.6, 7.0)
        self.cam(33.1, 63.4, 42.2, 7.0)
        self.cam(33.9, 63.6, 44.4, 7.0)
        self.cam(34.4, ('h', 0.4), 44.4, 7.0)
        self.cam(35.6, ('h', 0.6), 44.5, 7.0)
        self.cam(36.4, 73.1, 45.4, 7.6)
        self.cam(38.1, 73.1, 45.4, 7.6)

    # ------------------------------------------------------------ chase
    def scene_chase(self):
        h, pt, sl = self.hero, self.pet, self.slime
        cy = 48 + LIP
        sl.add(0.0, 38.25, lambda t: None)
        # wall bursts, slime pops out
        tb = 38.25
        for row in (46, 47):
            self.edit(tb, 76, row, AIR)
            self.burst(tb, 76, row, STONE, n=22, speed=1.2)
        self.snd(tb, 'break', mat='stone')
        self.snd(tb + 0.05, 'boing', p=1.0)
        self.nudges.append((tb, 1.5))

        def slime_hop(t0, t1, x0, x1, hgt, look=-1.0):
            def f(t):
                u = (t - t0) / (t1 - t0)
                y = cy - 4 * hgt * u * (1 - u)
                sy = 1 + 0.25 * math.sin(math.pi * u) if 0.1 < u < 0.9 else 0.7 + 3 * min(u, 1 - u)
                return dict(x=lerp(x0, x1, u), y=y, sx=1 / math.sqrt(sy), sy=sy, look=look, blink=False)
            sl.add(t0, t1, f)
            self.snd(t1, 'slimeland', p=1.0)

        def slime_sit(t0, t1, x, look=-1.0, squish=0.0, blinkt=None):
            def f(t):
                w = 1 + 0.06 * math.sin(t * 14)
                sq = 1 - squish * math.exp(-(t - t0) * 9)
                return dict(x=x, y=cy, sx=w / math.sqrt(sq), sy=sq / w, look=look,
                            blink=blinkt is not None and abs(t - blinkt) < 0.07)
            sl.add(t0, t1, f)

        slime_hop(tb, tb + 0.35, 76.6, 75.7, 0.6)
        slime_sit(tb + 0.35, 39.1, 75.7, look=-1, squish=0.3, blinkt=38.75)
        self.snd(38.62, 'boing', p=1.4, v=0.5)
        # reactions
        self.marks.append((38.3, 72.8, cy - 0.9))
        self.marks.append((38.32, 74.5, cy - 2.1))
        self.snd(38.3, 'yip', p=1.4)
        self.squash(pt, 38.25, 38.3, 72.4, cy, 1, 1.0, 0.75, pet=True)
        self.jump(pt, 38.3, 38.6, 72.4, cy, 72.3, cy, 0.7, pet=True, face=1, sound=False)
        self.land(pt, 38.6, 38.95, 72.3, cy, 1, pet=True, dust=False, mat='stone')
        self.jump(h, 38.25, 38.5, 74.25, cy, 73.6, cy, 0.45, face=1)
        h.add(38.5, 39.05, lambda t: P(73.6 + 0.02 * math.sin(t * 80), cy, 1, sy=0.92, sx=1.04, armN=40, armF=30, lean=-8))
        # run away! (left)
        self.walk(pt, 38.95, 40.45, 72.3, 60.7, 47, pet=True)
        self.walk(h, 39.05, 40.75, 73.6, 61.9, 47, run=True)
        self.snd(39.0, 'whoosh', v=0.5)
        xs = [75.7, 73.2, 70.8, 68.4, 66.0, 63.5]
        for i in range(5):
            slime_hop(39.1 + 0.5 * i, 39.6 + 0.5 * i, xs[i], xs[i + 1], 1.3 if i % 2 == 0 else 1.0)
            self.snd(39.1 + 0.5 * i, 'boing', p=0.9 + 0.05 * i, v=0.55)
        # dead end panic
        def panic(t):
            return P(61.9 + 0.025 * math.sin(t * 90), cy, 1, sy=0.9, sx=1.05, armN=60, armF=50, lean=-10)
        h.add(40.75, 42.0, panic)
        def ppanic(t):
            return PET(60.7 + 0.02 * math.sin(t * 100), cy, 1, sy=0.85, sx=1.08)
        pt.add(40.45, 41.7, ppanic)
        self.snd(40.9, 'yip', p=1.5)
        self.snd(41.25, 'yip', p=1.6)
        slime_sit(41.6, 41.95, 63.5, look=-1, squish=0.35)
        # pet bounces off the slime and up the shaft
        st = cy - 0.81
        self.jump(pt, 41.7, 41.95, 60.7, cy, 63.5, st, 0.8, pet=True)
        def sl_squish(t0, t1, x):
            def f(t):
                u = (t - t0) / (t1 - t0)
                sy = 1 - 0.42 * math.sin(math.pi * min(u * 1.4, 1)) * (1 - u)
                return dict(x=x, y=cy, sx=1 / sy ** 0.6, sy=sy, look=0.0, blink=u < 0.5)
            sl.add(t0, t1, f)
        sl_squish(41.95, 42.25, 63.5)
        self.snd(41.98, 'boing', p=1.25, v=1.0)
        def launch(t0, t1, ystart, yapex, xland, yland, tl, pet):
            def f(t):
                if t < tl:
                    u = (t - t0) / (tl - t0)
                    y = ystart + (yapex - ystart) * (1 - (1 - u) ** 2)
                    x = 63.5 if y > 40.2 else lerp(63.5, xland, smooth((40.2 - y) / (40.2 - yapex)) * 0.5)
                    sy, sx = 1.3 - 0.25 * u, 0.85 + 0.12 * u
                else:
                    u = (t - tl) / (t1 - tl)
                    xa = lerp(63.5, xland, 0.5)
                    x = lerp(xa, xland, u)
                    y = yapex + (yland - yapex) * u * u
                    sy, sx = 1.05, 0.97
                if pet:
                    return PET(x, y, 1 if xland > 63.5 else -1, sx=sx, sy=sy, rot=360 * min((t - t0) / (t1 - t0), 1) if pet else 0)
                return P(x, y, 1, sx=sx, sy=sy, armN=170, armF=160, legN=20, legF=-20)
            return f
        pt.add(41.95, 42.85, launch(41.95, 42.85, st, 37.6, 65.4, GY, 42.5, True))
        self.snd(42.0, 'yip', p=1.7)
        self.land(pt, 42.85, 43.0, 65.4, GY, 1, pet=True, mat='sand')
        # hero follows
        self.jump(h, 42.0, 42.25, 61.9, cy, 63.5, st, 0.7)
        sl_squish(42.25, 42.6, 63.5)
        self.snd(42.27, 'boing', p=1.05, v=1.0)
        h.add(42.25, 43.05, launch(42.25, 43.05, st, 37.8, 62.1, GY, 42.75, False))
        self.zoom(42.27, 0.06)
        self.land(h, 43.05, 43.15, 62.1, GY, 1, mat='sand')
        # one perfectly timed block
        tp = 43.18
        a = self.aim(62.1, GY, 1, 63.5, 40.5)
        h.add(43.15, 43.4, lambda t: P(62.1, GY, 1, sy=0.95, armN=a + 50 * (1 - max(0, 1 - abs(t - tp) / 0.08)),
                                       armF=-20, lean=6, hold=COBBLE if t < tp else None))
        self.place(tp, 63, 40, COBBLE, big=True, nudge=0.8)
        # slime shoots up and bonks
        slime_sit(42.6, 42.95, 63.5, look=0.0, squish=0.2)
        tk = 43.32
        def sl_up(t):
            u = (t - 42.95) / (tk - 42.95)
            y = cy - (cy - 41.85) * (1 - (1 - u) ** 2)
            return dict(x=63.5, y=y, sx=0.85, sy=1.25, look=0.0, blink=False)
        sl.add(42.95, tk, sl_up)
        def sl_down(t):
            u = (t - tk) / 0.5
            y = 41.85 + (cy - 41.85) * u * u
            sq = 0.55 + 0.45 * min(u * 3, 1)
            return dict(x=63.5, y=y, sx=1 / sq ** 0.7, sy=sq, look=0.0, blink=True if u < 0.6 else False)
        sl.add(tk, tk + 0.5, sl_down)
        self.wobbles.append((tk, 63, 40, COBBLE, 1.0))
        self.snd(tk, 'bonk', v=1.0)
        self.snd(tk + 0.02, 'boing', p=0.8, v=0.9)
        self.zoom(tk, 0.14)
        self.nudges.append((tk, 2.6))
        self.puff(tk, 63.5, 41.0, n=6, col=(220, 210, 170))
        self.sparkle(tk, 63.5, 40.9, n=4, rad=0.4, col=(255, 255, 255), size=4)
        slime_sit(tk + 0.5, 44.7, 63.5, look=0.5, squish=0.3, blinkt=44.0)
        # relief
        def relief(t):
            sw = math.sin((t - 43.6) * 22) if 43.6 < t < 44.2 else 0
            return P(62.1, GY, 1, sy=1 + breath(t), armN=40 + 40 * sw, armF=40 - 40 * sw, blink=blinking(t))
        h.add(43.4, 44.85, relief)
        self.snd(43.7, 'dust')
        self.idle(pt, 43.0, 43.5, 65.4, GY, -1, pet=True)
        self.pet_spin(43.5, 65.4, GY, -1, dur=0.6, h=0.7)
        self.idle(pt, 44.1, 44.85, 65.4, GY, -1, pet=True)
        # a muffled second bonk
        def sl_up2(t):
            u = (t - 44.7) / 0.3
            y = cy - (cy - 41.85) * (1 - (1 - u) ** 2)
            return dict(x=63.5, y=y, sx=0.85, sy=1.2, look=0.0, blink=False)
        sl.add(44.7, 45.0, sl_up2)
        sl.add(45.0, 45.5, lambda t: dict(x=63.5, y=41.85 + (cy - 41.85) * ((t - 45.0) / 0.5) ** 2,
                                          sx=1.1, sy=0.8, look=0.0, blink=True))
        sl.add(45.5, 60.0, lambda t: None)
        self.wobbles.append((45.0, 63, 40, COBBLE, 0.6))
        self.snd(45.0, 'bonk', v=0.55)
        self.snd(45.02, 'boing', p=0.75, v=0.5)
        self.nudges.append((45.0, 1.0))
        self.squash(h, 44.85, 45.25, 62.1, GY, 1, 0.82, 1.0)
        self.squash(pt, 44.85, 45.25, 65.4, GY, -1, 0.8, 1.0, pet=True)
        self.marks.append((45.02, 65.6, GY - 0.9))
        self.snd(45.1, 'chirp', p=1.3)
        self.idle(h, 45.25, 45.95, 62.1, GY, 1)
        self.idle(pt, 45.25, 45.95, 65.4, GY, -1, pet=True)
        # camera
        self.cam(38.3, 73.4, 45.0, 7.2)
        self.cam(39.2, ('h', -0.8), 44.3, 6.8)
        self.cam(40.8, ('h', 0.4), 44.3, 6.8)
        self.cam(41.6, 63.2, 43.6, 6.5)
        self.cam(43.2, 63.4, 43.0, 6.5)
        self.cam(45.5, 63.6, 42.6, 6.8)

    # ------------------------------------------------------------ chill
    def scene_chill(self):
        h, pt = self.hero, self.pet
        hx, px = 83.3, 82.0
        self.snd(45.65, 'whoosh', v=1.0)
        self.cam(45.6, 63.8, 42.4, 6.8)
        self.cam(46.25, 84.8, 40.0, 7.0)
        self.idle(h, 45.95, 46.3, hx, GY, 1)
        self.idle(pt, 45.95, 48.15, px, GY, 1, pet=True)
        self.rod_iv.append((46.3, 50.2))
        # cast
        def cast(t):
            if t < 46.47:
                arm = lerp(10, 175, smooth((t - 46.3) / 0.17))
            elif t < 46.62:
                arm = lerp(175, 70, smooth((t - 46.47) / 0.15))
            else:
                arm = 70 + 3 * math.sin(t * 2)
            if t > 48.98:
                arm = lerp(70, 165, smooth((t - 48.98) / 0.12))
            if t > 49.6:
                arm = lerp(165, 30, smooth((t - 49.6) / 0.4))
            lean = 6 if t > 48.98 and t < 49.3 else 0
            return P(hx, GY, 1, sy=1 + breath(t), armN=arm, armF=-8, lean=-lean, rod=True, blink=blinking(t))
        h.add(46.3, 50.2, cast)
        self.snd(46.5, 'whoosh', v=0.45)
        bx, by = 87.6, 41.15
        self.bobber = dict(t_cast=46.6, t_land=47.1, x=bx, y=by, nibbles=[48.2, 48.55], bite=48.98, t_end=49.0)
        self.snd(47.1, 'plop')
        self.ripples.append((47.1, bx, 41.2))
        self.drops(47.1, bx, 41.1, n=6, col=(160, 200, 255))
        for k in range(4):
            self.ripples.append((47.6 + 0.55 * k, bx, 41.2))
        for tn in (48.2, 48.55):
            self.snd(tn, 'blip', p=0.8)
            self.ripples.append((tn, bx, 41.2))
        self.snd(48.98, 'splash', v=0.9)
        self.drops(48.98, bx, 41.0, n=20)
        self.ripples.append((48.98, bx, 41.2))
        self.zoom(48.98, 0.1)
        self.fish = dict(t0=48.98, t1=49.6, x0=bx, y0=41.0, x1=hx - 0.1, y1=GY - 2.4)
        self.snd(49.0, 'whoosh', v=0.5)
        self.snd(49.62, 'pickup')
        self.snd(49.66, 'finish', v=0.7)
        self.sparkle(49.6, hx - 0.2, GY - 1.6, n=8, rad=0.6)
        # pet perks up at nibbles, spins at the catch
        self.squash(pt, 48.15, 48.25, px, GY, 1, 1.0, 0.8, pet=True)
        self.jump(pt, 48.25, 48.5, px, GY, px, GY, 0.35, pet=True, face=1, sound=False)
        self.snd(48.3, 'chirp', p=1.1)
        self.idle(pt, 48.5, 49.55, px, GY, 1, pet=True)
        self.pet_spin(49.55, px, GY, 1, dur=0.6, h=0.9)
        self.idle(pt, 50.15, 50.3, px, GY, 1, pet=True)
        # sit on the dock edge
        self.walk(h, 50.2, 50.5, hx, 84.45, 40)
        def sit(t):
            u = smooth((t - 50.5) / 0.2)
            return P(84.45, GY, 1, sy=1 + breath(t), sit=u, legN=lerp(0, 30, u) + 6 * math.sin(t * 3),
                     legF=lerp(0, 20, u) - 6 * math.sin(t * 3), armN=lerp(10, -25, u), armF=-20,
                     blink=blinking(t))
        h.add(50.5, 52.6, sit)
        self.walk(pt, 50.3, 50.75, px, 83.4, 40, pet=True)
        self.idle(pt, 50.75, 52.6, 83.4, GY, 1, pet=True)
        self.cam(50.4, 84.9, 40.0, 7.0)
        self.cam(52.3, 85.4, 37.9, 5.7)
        # whoosh pan to the house roof
        self.snd(52.35, 'whoosh', v=1.0)
        self.cam(52.95, 35.4, 29.7, 6.6)
        rx, ry = 36.55, 28 + LIP

        def roof(t):
            return P(rx, ry, -1, sy=1 + breath(t), sit=1.0, legN=80 + 4 * math.sin(t * 2), legF=74,
                     armN=-30, armF=-28, blink=blinking(t))
        h.add(52.6, 55.0, roof)
        def proof(t):
            d = pet_idle_fn(35.55, ry, -1)(t)
            d['sy'] *= 0.92
            return d
        pt.add(52.6, 55.15, proof)
        self.streaks.append((53.55, 0.55))
        self.snd(53.6, 'chime_small', v=0.5)
        self.snd(53.9, 'chirp', p=0.9, v=0.5)
        self.cam(54.6, 35.4, 29.9, 6.9)

    # ------------------------------------------------------------ loop back to the start
    def scene_loop(self):
        h, pt = self.hero, self.pet
        rx, ry = 36.55, 28 + LIP
        y36 = 36 + LIP
        self.squash(h, 55.0, 55.15, rx, ry, -1, 1.0, 0.82)
        self.jump(h, 55.15, 55.65, rx, ry, 31.5, y36, 0.7)
        self.land(h, 55.65, 55.75, 31.5, y36, -1, amt=0.25)
        self.walk(h, 55.75, 57.75, 31.5, HX, 36, run=True, ghost=True)
        self.ghost_iv.append((55.7, 57.8))
        self.snd(55.7, 'whoosh', v=0.7)
        self.squash(h, 57.75, 57.9, HX, GY, -1, 0.85, 1.0)

        def turn(t):
            return P(HX, GY, 1, sy=1 + breath(t), armN=8, armF=-5, blink=blinking(t))
        h.add(57.9, 58.6, turn)

        def raise_fist(t):
            u = smooth((t - 58.6) / 0.6)
            d = hold_pose(t)
            d['armN'] = lerp(8, d['armN'], u)
            d['armF'] = lerp(-5, d['armF'], u)
            d['legN'] = lerp(0, d['legN'], u)
            d['legF'] = lerp(0, d['legF'], u)
            d['lean'] = lerp(0, d['lean'], u)
            return d
        h.add(58.6, 59.3, raise_fist)
        h.add(59.3, 61.0, hold_pose)
        # pet
        self.squash(pt, 55.15, 55.25, 35.55, ry, -1, 1.0, 0.8, pet=True)
        self.jump(pt, 55.25, 55.75, 35.55, ry, 30.5, 37 + LIP, 0.6, pet=True)
        self.land(pt, 55.75, 55.85, 30.5, 37 + LIP, -1, pet=True, dust=False)
        self.walk(pt, 55.85, 57.95, 30.5, PXX - 0.4, 37, pet=True, ghost=True)
        def pturn(t):
            u = smooth((t - 57.95) / 0.45)
            return PET(lerp(PXX - 0.4, PXX, u), GY - 0.3 * math.sin(math.pi * u), 1)
        pt.add(57.95, 58.4, pturn)
        def psettle(t):
            u = smooth((t - 58.4) / 0.6)
            d = pet_home(t)
            d['sy'] = lerp(0.85, d['sy'], u)
            return d
        pt.add(58.4, 59.0, psettle)
        pt.add(59.0, 61.0, pet_home)
        self.snd(58.45, 'chirp', p=1.1, v=0.6)
        # the sapling grows back into the very same tree
        self.sapgrow = (56.3, 56.6)
        for i, (x, y) in enumerate(sorted(TREE_LOGS, key=lambda c: -c[1])):
            tt = 56.6 + 0.12 * i
            self.place(tt, x, y, LOG, dust=(i == 0), nudge=0.3, sound=False)
            self.snd(tt, 'pop', p=0.8 + 0.1 * i)
        lv = sorted(TREE_LEAVES, key=lambda c: (-c[1], abs(c[0] - TREE_X)))
        for i, (x, y) in enumerate(lv):
            tt = 57.08 + 0.024 * i
            self.place(tt, x, y, LEAVES, dust=False, nudge=0, sound=False)
            if i % 3 == 0:
                self.snd(tt, 'pop', p=1.2 + 0.04 * i, v=0.5)
        self.sparkle(57.72, 14.5, 34.5, n=12, rad=2.2, col=(220, 255, 190))
        self.snd(57.75, 'chime_small', v=0.7)
        # camera: follow hero back, then push in to the opening frame
        self.cam(55.2, 35.2, 30.4, 6.8)
        self.cam(56.0, ('h', -1.0), ('hy', -2.0), 6.6)
        self.cam(57.6, ('h', 0.3), ('hy', -1.6), 7.0)
        self.cam(59.3, 13.9, 38.9, 9.0)
        self.cam(61.0, 13.9, 38.9, 9.0)
        self.snd(57.9, 'whoosh', v=0.45)

    # ------------------------------------------------------------ finalize
    def finalize(self):
        self.wt.finalize()
        self.parts = np.array(self.parts, np.float64) if self.parts else np.zeros((0, 13))
        self.sounds.sort(key=lambda s: s[0])
        # escalating pickup pops
        last, streak = -9, 0
        out = []
        for (t, name, kw) in self.sounds:
            if name == 'pickup':
                streak = streak + 1 if t - last < 1.6 else 0
                last = t
                kw = dict(kw, n=streak)
            out.append((t, name, kw))
        self.sounds = out
        self.compute_camera()

    def compute_camera(self):
        ts = np.arange(NF) / FPS
        hx = np.array([self.hero(t)['x'] for t in ts])
        hy = np.array([self.hero(t)['y'] for t in ts])
        k = 9
        ker = np.exp(-np.linspace(-2, 2, 2 * k + 1) ** 2)
        ker /= ker.sum()
        pad = lambda a: np.concatenate([np.full(k, a[0]), a, np.full(k, a[-1])])
        hsx = np.convolve(pad(hx), ker, 'valid')
        hsy = np.convolve(pad(hy), ker, 'valid')
        keys = sorted(self.camkeys, key=lambda c: c[0])
        kt = [c[0] for c in keys]

        def ev(v, i, axis):
            if isinstance(v, tuple):
                return (hsx[i] if v[0] == 'h' else hsy[i]) + v[1]
            return v
        cam = np.zeros((NF, 3))
        for i, t in enumerate(ts):
            j = max(0, bisect_right(kt, t) - 1)
            j2 = min(j + 1, len(keys) - 1)
            a, b = keys[j], keys[j2]
            u = 0.0 if j == j2 else smooth((t - a[0]) / (b[0] - a[0]))
            fx = lerp(ev(a[1], i, 0), ev(b[1], i, 0), u)
            fy = lerp(ev(a[2], i, 1), ev(b[2], i, 1), u)
            s = lerp(a[3], b[3], u)
            cam[i] = (fx, fy, s)
        # zoom punches and nudges
        for i, t in enumerate(ts):
            z = 1.0
            for (tz, amt) in self.zooms:
                d = t - tz
                if -0.05 < d < 0.6:
                    env = (d + 0.05) / 0.05 if d < 0 else math.exp(-d * 7)
                    z += amt * env
            cam[i, 2] *= z
            for (tn, amt) in self.nudges:
                d = t - tn
                if 0 <= d < 0.3:
                    cam[i, 1] += amt * 0.06 * math.exp(-d * 18) * math.cos(d * 60)
        # gentle idle sway so the frame is never fully static (zero at the loop point)
        for i, t in enumerate(ts):
            cam[i, 0] += 0.025 * per(t, 6)
            cam[i, 1] += 0.018 * per(t, 4)
        cam[-1] = cam[0]
        self.camera = cam
