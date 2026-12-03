"""World layout (one continuous map) and time-ordered block edits."""
import numpy as np
from tex import *

W, H = 120, 64

TREE_X = 14
TREE_LOGS = [(TREE_X, r) for r in (36, 37, 38, 39)]
TREE_LEAVES = ([(x, 32) for x in range(13, 16)] + [(x, 33) for x in range(12, 17)] +
               [(x, 34) for x in range(11, 18)] + [(x, 35) for x in range(11, 18)] +
               [(x, 36) for x in (12, 13, 15, 16)])
SHAFT_X = 63
DOCK = list(range(78, 85))


def ground_top(x):
    if x <= 4:
        return 39
    if 28 <= x <= 44:
        return {28: 39, 29: 38, 30: 37, 42: 37, 43: 38, 44: 39}.get(x, 36)
    if 78 <= x <= 79:
        return 41 if x == 78 else 42
    if x >= 80:
        return 45
    return 40


def base_world():
    rng = np.random.default_rng(3)
    fg = np.zeros((H, W), np.int16)
    bg = np.zeros((H, W), np.int16)
    for x in range(W):
        g = ground_top(x)
        sandy = x >= 52
        for y in range(g, H):
            d = y - g
            if y >= H - 4:
                b = DEEP
            elif sandy:
                b = SAND if d < 2 else (SANDSTONE if d < 3 else STONE)
            else:
                b = GRASS if d == 0 else (DIRT if d < 4 else STONE)
            if b == STONE and y > 52 and rng.random() < 0.5:
                b = DEEP
            if b == STONE and rng.random() < 0.04:
                b = COAL
            fg[y, x] = b
            bg[y, x] = DIRT if b in (GRASS, DIRT) else (SANDSTONE if b in (SAND, SANDSTONE) else STONE)
    # river x 48..51
    for x in range(48, 52):
        for y in range(40, 43):
            fg[y, x] = WATER
        fg[43, x] = SAND
        bg[40:43, x] = 0
    fg[43:45, 47] = SAND
    fg[43:45, 52] = SAND
    # sea from x 80, also x 78/79 shallow
    for x in range(78, W):
        top = ground_top(x)
        for y in range(41, top):
            fg[y, x] = WATER
            bg[y, x] = 0
    # pit on the beach
    for x in (58, 59):
        fg[40:42, x] = 0
    # cave under the beach: rows 43..47 air, floor at 48
    for x in range(60, 75):
        for y in range(43, 48):
            if y == 43 and (x in (60, 74) or x in (66, 70)):
                continue
            fg[y, x] = 0
    fg[45:48, 75] = ORE
    # dock
    for x in DOCK:
        fg[40, x] = PLANKS
    for x in (80, 83):
        fg[41:45, x] = LOG
    # tree
    for (x, y) in TREE_LOGS:
        fg[y, x] = LOG
    for (x, y) in TREE_LEAVES:
        fg[y, x] = LEAVES
    # a background tree at the far left for depth
    for y in (36, 37, 38):
        fg[y, 2] = LOG
    for (x, y) in [(1, 34), (2, 34), (3, 34), (0, 35), (1, 35), (2, 35), (3, 35), (4, 35),
                   (1, 36), (3, 36), (2, 33)]:
        fg[y, x] = LEAVES
    return fg, bg


HOUSE_CELLS = None


def house_plan():
    """Ordered list of (x, y, type) placements for the build time-lapse."""
    order = []
    for x in (33, 34, 35, 37, 38, 39):
        order.append((x, 35, COBBLE))
    for y in (34, 33, 32):
        order.append((33, y, LOG))
        order.append((39, y, LOG))
    for y in (34, 33):
        order.append((34, y, GLASS))
        order.append((38, y, GLASS))
    order += [(35, 34, PLANKS), (37, 34, PLANKS)]
    order += [('gag',), (35, 33, PLANKS), (36, 33, PLANKS), (37, 33, PLANKS)]
    order += [(x, 32, PLANKS) for x in (36, 35, 37, 34, 38)]
    order += [(36, 35, DOOR_B), (36, 34, DOOR_T)]
    for y, xs in ((31, range(32, 41)), (30, range(33, 40)), (29, range(34, 39)), (28, range(35, 38))):
        xs = list(xs)
        c = 36
        xs.sort(key=lambda v: (abs(v - c), v))
        order += [(x, y, ROOF) for x in xs]
    return order


TORCH_SPOTS = [(30, 36), (32, 34), (40, 34), (42, 36)]


class WorldTimeline:
    """Base world + sorted edits. Can produce the grid at any time."""

    def __init__(self):
        self.fg0, self.bg = base_world()
        self.edits = []          # (t, x, y, type)

    def add(self, t, x, y, typ):
        self.edits.append((t, x, y, typ))

    def finalize(self):
        self.edits.sort(key=lambda e: e[0])
        self.times = np.array([e[0] for e in self.edits])

    def count_at(self, t):
        return int(np.searchsorted(self.times, t, side='right'))

    def grid_at(self, t):
        g = self.fg0.copy()
        for (te, x, y, typ) in self.edits[:self.count_at(t)]:
            g[y, x] = typ
        return g


class WorldCursor:
    """Incremental grid that moves forward/backward through edits (per worker)."""

    def __init__(self, wt):
        self.wt = wt
        self.g = wt.fg0.copy()
        self.n = 0

    def at(self, t):
        n = self.wt.count_at(t)
        if n < self.n:
            self.g = self.wt.fg0.copy()
            self.n = 0
        for (te, x, y, typ) in self.wt.edits[self.n:n]:
            self.g[y, x] = typ
        self.n = n
        return self.g, n


def opaque_mask(g):
    m = np.zeros(g.shape, np.float32)
    for b in SOLID:
        if b in (GLASS,):
            continue
        m[g == b] = 1.0
    m[g == LEAVES] = 0.3
    m[g == LOG] = 0.3
    m[g == WATER] = 0.35
    return m


def sky_light(g):
    """Simple light propagation: sky-exposed cells get 15, spreads with falloff."""
    op = opaque_mask(g)
    op[:40] = np.minimum(op[:40], 0.3)      # builds/trees above ground never cast deep shadows
    blocked = np.cumsum(op >= 0.99, axis=0) > 0
    L = np.where(~blocked, 15.0, 0.0)
    # partial attenuation by leaves/water going down
    att = np.cumsum(np.where(op < 0.99, op, 0) * 3, axis=0)
    L = np.where(~blocked, np.maximum(15 - att, 6), 0.0)
    cost = 1.0 + op * 3.0
    cost[42:] += 0.9                       # light fades faster in underground air
    for _ in range(20):
        nb = L.copy()
        nb[1:, :] = np.maximum(nb[1:, :], L[:-1, :] - cost[1:, :])
        nb[:-1, :] = np.maximum(nb[:-1, :], L[1:, :] - cost[:-1, :])
        nb[:, 1:] = np.maximum(nb[:, 1:], L[:, :-1] - cost[:, 1:])
        nb[:, :-1] = np.maximum(nb[:, :-1], L[:, 1:] - cost[:, :-1])
        d = 1.414
        nb[1:, 1:] = np.maximum(nb[1:, 1:], L[:-1, :-1] - cost[1:, 1:] * d)
        nb[1:, :-1] = np.maximum(nb[1:, :-1], L[:-1, 1:] - cost[1:, :-1] * d)
        nb[:-1, 1:] = np.maximum(nb[:-1, 1:], L[1:, :-1] - cost[:-1, 1:] * d)
        nb[:-1, :-1] = np.maximum(nb[:-1, :-1], L[1:, 1:] - cost[:-1, :-1] * d)
        L = nb
    return np.clip(L / 15.0, 0, 1)
