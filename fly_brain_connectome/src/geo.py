"""Procedural geometry: fly model, brain neurons (branching tendrils + synapses), globe, human brain, etc."""
import numpy as np

CYAN = np.array([0.15, 0.85, 1.0]); MAGENTA = np.array([1.0, 0.2, 0.75])
PURPLE = np.array([0.55, 0.25, 1.0]); GOLD = np.array([1.0, 0.72, 0.2])
PALETTE = [CYAN, MAGENTA, PURPLE, GOLD]


# ---------------------------------------------------------------- meshes
def ellipsoid(center, radii, nu=48, nv=32, rot=None):
    u = np.linspace(0, 2 * np.pi, nu + 1); v = np.linspace(0, np.pi, nv + 1)
    U, V = np.meshgrid(u, v)
    n = np.stack([np.sin(V) * np.cos(U), np.cos(V), np.sin(V) * np.sin(U)], -1).reshape(-1, 3)
    r = np.asarray(radii, float)
    pos = n * r
    nrm = n / r; nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    if rot is not None:
        pos = pos @ rot.T; nrm = nrm @ rot.T
    pos = pos + np.asarray(center)
    uv = np.stack([U.ravel() / (2 * np.pi), V.ravel() / np.pi], -1)
    idx = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i; b = a + nu + 1
            idx += [a, b, a + 1, a + 1, b, b + 1]
    return pos, nrm, uv, np.array(idx)


def tube(points, radii, nseg=12):
    points = np.asarray(points, float); n = len(points)
    radii = np.broadcast_to(np.asarray(radii, float), (n,))
    t = np.gradient(points, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    ref = np.array([0, 1, 0]) if abs(t[0, 1]) < 0.9 else np.array([1, 0, 0])
    pos, nrm, uv = [], [], []
    b = np.cross(t[0], ref); b /= np.linalg.norm(b)
    for i in range(n):
        b = b - t[i] * np.dot(b, t[i]); b /= np.linalg.norm(b) + 1e-9
        c = np.cross(t[i], b)
        for k in range(nseg + 1):
            a = 2 * np.pi * k / nseg
            d = np.cos(a) * b + np.sin(a) * c
            pos.append(points[i] + d * radii[i]); nrm.append(d); uv.append((k / nseg, i / (n - 1)))
    idx = []
    for i in range(n - 1):
        for k in range(nseg):
            a = i * (nseg + 1) + k; bb = a + nseg + 1
            idx += [a, bb, a + 1, a + 1, bb, bb + 1]
    return np.array(pos), np.array(nrm), np.array(uv), np.array(idx)


def box(center, size):
    c = np.asarray(center, float); s = np.asarray(size, float) / 2
    pos, nrm, uv, idx = [], [], [], []
    for ax in range(3):
        for sg in (-1, 1):
            nn = np.zeros(3); nn[ax] = sg
            u_ax, v_ax = [a for a in range(3) if a != ax]
            base = len(pos)
            for (du, dv) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3); p[ax] = sg; p[u_ax] = du; p[v_ax] = dv
                pos.append(c + p * s); nrm.append(nn); uv.append(((du + 1) / 2, (dv + 1) / 2))
            idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return np.array(pos), np.array(nrm), np.array(uv), np.array(idx)


def disc(center, rx, ry, rot, nr=10, na=48):
    pos, uv = [], []
    for i in range(nr + 1):
        for k in range(na + 1):
            r = i / nr; a = 2 * np.pi * k / na
            x, y = r * np.cos(a), r * np.sin(a)
            pos.append((x * rx, y * ry, 0.0)); uv.append((x * 0.5 + 0.5, y))
    pos = np.array(pos) @ rot.T + center
    nrm = np.tile(rot @ np.array([0, 0, 1.0]), (len(pos), 1))
    idx = []
    for i in range(nr):
        for k in range(na):
            a = i * (na + 1) + k; b = a + na + 1
            idx += [a, b, a + 1, a + 1, b, b + 1]
    return pos, nrm, np.array(uv), np.array(idx)


def merge(*parts):
    P, N, U, I = [], [], [], []; off = 0
    for p, n, u, i in parts:
        P.append(p); N.append(n); U.append(u); I.append(i + off); off += len(p)
    return np.vstack(P), np.vstack(N), np.vstack(U), np.concatenate(I)


def rotm(ax, ay, az):
    cx, sx, cy, sy, cz, sz = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay), np.cos(az), np.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


# ---------------------------------------------------------------- fly (faces +z, up +y)
HEAD_C = np.array([0.0, 0.12, 1.18])
HEAD_R = np.array([0.56, 0.46, 0.40])


def fly_parts():
    parts = {}
    parts["head"] = ellipsoid(HEAD_C, HEAD_R)
    parts["eyes"] = merge(ellipsoid(HEAD_C + [0.43, 0.04, 0.02], (0.30, 0.42, 0.33), rot=rotm(0, 0.35, 0)),
                          ellipsoid(HEAD_C + [-0.43, 0.04, 0.02], (0.30, 0.42, 0.33), rot=rotm(0, -0.35, 0)))
    parts["thorax"] = ellipsoid((0, 0.18, 0.25), (0.62, 0.58, 0.78))
    parts["abdomen"] = ellipsoid((0, 0.02, -1.25), (0.58, 0.50, 1.0), rot=rotm(-0.12, 0, 0))
    # legs: 3 pairs, 3 segments each
    legs = []
    for side in (-1, 1):
        for k, z in enumerate((0.65, 0.25, -0.15)):
            hip = np.array([0.32 * side, -0.25, z])
            knee = hip + [0.75 * side, 0.35, 0.25 * (1 - k) - 0.15 * k]
            ankle = knee + [0.35 * side, -0.95, 0.2 * (1 - k) - 0.3 * k]
            foot = ankle + [0.2 * side, -0.25, 0.15 * (1 - k) - 0.2 * k]
            pts = np.vstack([np.linspace(hip, knee, 6), np.linspace(knee, ankle, 7)[1:], np.linspace(ankle, foot, 4)[1:]])
            legs.append(tube(pts, np.linspace(0.07, 0.03, len(pts)), 8))
    parts["legs"] = merge(*legs)
    ant = []
    for side in (-1, 1):
        b0 = HEAD_C + [0.1 * side, 0.18, 0.36]
        pts = np.array([b0, b0 + [0.05 * side, 0.12, 0.08], b0 + [0.1 * side, 0.1, 0.18]])
        ant.append(tube(pts, [0.035, 0.03, 0.022], 8))
    parts["antennae"] = merge(*ant)
    wings = []
    for side in (-1, 1):
        rot = rotm(np.pi / 2 - 0.25, 0, 0) @ rotm(0, 0, 0)
        rot = rotm(0, side * 0.42, 0) @ rotm(-np.pi / 2 + 0.15, 0, 0)
        wings.append(disc(np.array([0.55 * side, 0.62, -0.9]), 0.55, 1.45, rot))
    parts["wings"] = merge(*wings)
    return parts


def proboscis(ext):
    """ext in [0,1]: retracted -> extended down/forward."""
    base = HEAD_C + [0, -0.36, 0.18]
    L = 0.12 + 0.42 * ext
    ang = 0.25 + 0.5 * ext
    tip = base + np.array([0, -np.cos(ang), np.sin(ang)]) * L
    pts = np.linspace(base, tip, 8)
    t = tube(pts, np.linspace(0.07, 0.05, 8), 10)
    lab = ellipsoid(tip + np.array([0, -0.03, 0.02]), (0.09, 0.05, 0.08), 20, 12)
    return merge(t, lab), tip


# ---------------------------------------------------------------- brain
BRAIN_ELL = [  # center, radii
    (np.array([0.0, 0.0, 0.0]), np.array([1.0, 0.72, 0.58])),
    (np.array([1.55, 0.0, 0.0]), np.array([0.62, 0.85, 0.50])),
    (np.array([-1.55, 0.0, 0.0]), np.array([0.62, 0.85, 0.50])),
    (np.array([0.0, -0.62, 0.08]), np.array([0.50, 0.32, 0.38])),
]


def inside(p):
    p = np.atleast_2d(p)
    v = np.full(len(p), -1.0)
    for c, r in BRAIN_ELL:
        v = np.maximum(v, 1 - (((p - c) / r) ** 2).sum(1))
    return v


def brain_shell():
    return [ellipsoid(c, r * 1.04, 48, 32) for c, r in BRAIN_ELL]


def random_in_brain(rng, n, margin=0.15):
    out = []
    while len(out) < n:
        p = rng.uniform([-2.2, -1.0, -0.6], [2.2, 0.9, 0.6], (n * 3, 3))
        out += list(p[inside(p) > margin])
    return np.array(out[:n])


def _grow_tree(rng, soma, d0, step, max_steps, branch_p, wander, persist, max_depth, attract=None):
    """Returns list of (p0,p1,pathlen0,pathlen1,depth) and branch points."""
    segs, branch_pts = [], []
    stack = [(np.array(soma, float), np.array(d0, float) / np.linalg.norm(d0), 0.0, 0, max_steps)]
    while stack:
        p, d, L, depth, steps = stack.pop()
        for s in range(steps):
            d = d * persist + rng.normal(0, wander, 3)
            if attract is not None:
                d += (attract - p) * 0.04
            d /= np.linalg.norm(d)
            q = p + d * step * (0.85 + 0.3 * rng.random())
            if inside(q)[0] < 0.02:  # bounce back inside
                c = min(BRAIN_ELL, key=lambda e: np.linalg.norm((p - e[0]) / e[1]))[0]
                d = (c - p); d /= np.linalg.norm(d) + 1e-9
                q = p + d * step
            segs.append((p.copy(), q.copy(), L, L + step, depth))
            L += step; p = q
            if depth < max_depth and rng.random() < branch_p:
                nd = d + rng.normal(0, 0.9, 3); nd /= np.linalg.norm(nd)
                stack.append((p.copy(), nd, L, depth + 1, int((steps - s) * (0.5 + 0.4 * rng.random()))))
                branch_pts.append(p.copy())
    return segs, branch_pts


def make_neurons(seed=7, n_central=130, n_optic=120, n_proj=36):
    rng = np.random.default_rng(seed)
    P, C, A, SP, SC, SA = [], [], [], [], [], []
    nid = 0

    def add(segs, bps, color, width, delay):
        nonlocal nid
        if not segs: return
        Lmax = max(s[3] for s in segs)
        for (p0, p1, l0, l1, dep) in segs:
            P.append((p0, p1)); C.append(color * (0.8 + 0.4 * rng.random()))
            w = width * (0.55 ** dep)
            A.append(((delay, l0 / Lmax, nid, w), (delay, l1 / Lmax, nid, w)))
        pts = list(bps) + [segs[i][1] for i in rng.choice(len(segs), max(1, len(segs) // 12), replace=False)]
        for q in pts:
            SP.append(q); SC.append(np.array([1.0, 0.95, 0.85]) * 0.6 + color * 0.6)
            frac = 1.0
            SA.append((3.0 + 3 * rng.random(), rng.random(), 1.0, delay * 0.5 + 0.5 * rng.random()))
        nid += 1

    # central-brain local neurons: soma on cortex, project inward
    for i in range(n_central):
        d = rng.normal(size=3); d /= np.linalg.norm(d)
        soma = d * BRAIN_ELL[0][1] * 0.95
        if rng.random() < 0.18: soma = BRAIN_ELL[3][0] + d * BRAIN_ELL[3][1] * 0.9
        col = PALETTE[rng.choice(4, p=[0.35, 0.25, 0.25, 0.15])]
        segs, bps = _grow_tree(rng, soma, -d + rng.normal(0, 0.3, 3), 0.055, rng.integers(18, 40), 0.11, 0.22, 0.93, 4)
        add(segs, bps, col, 1.0, rng.random())
    # optic-lobe columnar neurons
    for i in range(n_optic):
        side = rng.choice([-1, 1])
        c, r = BRAIN_ELL[1 if side > 0 else 2]
        th = rng.uniform(-1.2, 1.2); ph = rng.uniform(-1.0, 1.0)
        start = c + np.array([side * r[0] * 0.92 * np.cos(th) * np.cos(ph), r[1] * 0.92 * np.sin(th), r[2] * 0.8 * np.sin(ph) * np.cos(th)])
        d = np.array([-side, 0.0, 0.0]) + rng.normal(0, 0.15, 3)
        col = CYAN if rng.random() < 0.55 else PURPLE
        segs, bps = _grow_tree(rng, start, d, 0.05, rng.integers(14, 26), 0.06, 0.12, 0.97, 2)
        add(segs, bps, col, 0.8, rng.random())
    # projection neurons connecting optic lobes and central brain
    for i in range(n_proj):
        side = rng.choice([-1, 1])
        start = BRAIN_ELL[1 if side > 0 else 2][0] + rng.normal(0, 0.25, 3)
        target = rng.normal(0, 0.25, 3)
        col = GOLD if rng.random() < 0.5 else MAGENTA
        segs, bps = _grow_tree(rng, start, target - start, 0.07, 30, 0.07, 0.15, 0.9, 3, attract=target)
        add(segs, bps, col, 1.3, rng.random())
    P = np.array(P, np.float32); C = np.array(C, np.float32); A = np.array(A, np.float32)
    SP = np.array(SP, np.float32); SC = np.array(SC, np.float32); SA = np.array(SA, np.float32)
    return dict(p=P, c=C, a=A, sp=SP, sc=SC, sa=SA, n=nid)


def make_ct1(seed=11):
    """Two giant neurons, one spanning each optic lobe (ids 9000/9001), very dense arbors."""
    rng = np.random.default_rng(seed)
    P, C, A, SP, SC, SA = [], [], [], [], [], []
    for k, side in enumerate((1, -1)):
        col = MAGENTA if side > 0 else GOLD
        c, r = BRAIN_ELL[1 if side > 0 else 2]
        soma = np.array([0.45 * side, 0.45, 0.2])
        # main axon into the lobe
        axon = np.linspace(soma, c + [-0.25 * side, 0.0, 0.0], 14)
        allseg = [(axon[i], axon[i + 1], i / 13 * 0.25, (i + 1) / 13 * 0.25, 0) for i in range(13)]
        # dense arbor filling the lobe
        for b in range(26):
            th = -1.3 + 2.6 * b / 25
            d = np.array([side * 0.6, np.sin(th), 0.5 * rng.normal()])
            segs, bps = _grow_tree(rng, axon[-1], d, 0.045, 30, 0.2, 0.3, 0.85, 4)
            for (p0, p1, l0, l1, dep) in segs:
                allseg.append((p0, p1, 0.25 + l0, 0.25 + l1, dep + 1))
            for q in bps:
                SP.append(q); SC.append(col * 0.7 + 0.5); SA.append((4.0, rng.random(), 2.0, 0.0))
        Lmax = max(s[3] for s in allseg)
        for (p0, p1, l0, l1, dep) in allseg:
            P.append((p0, p1)); C.append(col * (0.9 + 0.2 * rng.random()))
            w = 2.6 * (0.7 ** dep)
            A.append(((0.0, l0 / Lmax, 9000 + k, w), (0.0, l1 / Lmax, 9000 + k, w)))
        for i in rng.choice(len(allseg), 1800):
            q = allseg[i][1] + rng.normal(0, 0.01, 3)
            SP.append(q); SC.append(col * 0.6 + 0.6); SA.append((2.5 + 2 * rng.random(), rng.random(), 2.0, 0.0))
    return dict(p=np.array(P, np.float32), c=np.array(C, np.float32), a=np.array(A, np.float32),
                sp=np.array(SP, np.float32), sc=np.array(SC, np.float32), sa=np.array(SA, np.float32))


def sparkles(seed, n, extent, color_mix=True):
    rng = np.random.default_rng(seed)
    p = rng.uniform(-1, 1, (n, 3)) * np.asarray(extent)
    cols = np.array([PALETTE[i] for i in rng.integers(0, 4, n)]) * 0.6 + 0.4
    a = np.stack([rng.uniform(1.5, 5.0, n), rng.random(n), np.zeros(n), np.zeros(n)], 1)
    return p.astype(np.float32), cols.astype(np.float32), a.astype(np.float32)


def globe(seed=3, R=3.4, n=5000):
    rng = np.random.default_rng(seed)
    # fibonacci sphere with procedural "continent" mask
    i = np.arange(n * 3) + 0.5
    phi = np.arccos(1 - 2 * i / (n * 3)); th = np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1)
    m = (np.sin(d[:, 0] * 3.1 + 1) + np.sin(d[:, 1] * 4.3 + d[:, 2] * 2.0) + np.sin(d[:, 2] * 3.7 - 0.5) * 1.2)
    keep = m > 0.6
    p = d[keep] * R
    cols = np.tile(CYAN * 0.5 + 0.2, (len(p), 1))
    a = np.stack([np.full(len(p), 2.2), rng.random(len(p)), np.zeros(len(p)), np.zeros(len(p))], 1)
    # arcs from "volunteer" sites to the brain
    sites = p[rng.choice(len(p), 26, replace=False)]
    segs, sc, sa = [], [], []
    for k, s in enumerate(sites):
        tgt = rng.normal(0, 0.35, 3) * [1.4, 0.5, 0.4]
        mid = (s + tgt) / 2 + s / np.linalg.norm(s) * 1.2
        t = np.linspace(0, 1, 24)[:, None]
        curve = (1 - t) ** 2 * s + 2 * (1 - t) * t * mid + t ** 2 * tgt
        col = PALETTE[k % 4]
        delay = k / 26
        for j in range(23):
            segs.append((curve[j], curve[j + 1])); sc.append(col)
            sa.append(((delay, j / 23, 5000 + k, 1.2), (delay, (j + 1) / 23, 5000 + k, 1.2)))
    return (p.astype(np.float32), cols.astype(np.float32), a.astype(np.float32),
            np.array(segs, np.float32), np.array(sc, np.float32), np.array(sa, np.float32), sites)


def human_brain(seed=5, n=60000, m_cortex=190000):
    """Stylised human brain (side profile reads clearly): two cerebral hemispheres with gyri,
    temporal lobes, cerebellum and brain stem. Front = +z."""
    rng = np.random.default_rng(seed)
    pts, gy = [], []
    m = m_cortex
    d = rng.normal(size=(m, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.where(d[:, 0] >= 0, 1.0, -1.0)
    p = d * np.array([0.62, 0.95, 1.5])
    p[:, 0] += side * 0.06                                # fissure between hemispheres
    p[:, 1] = np.where(p[:, 1] < 0, p[:, 1] * 0.65, p[:, 1])  # flatter underside
    tl = np.exp(-((p[:, 2] - 0.25) ** 2) / 0.35) * (p[:, 1] < 0.1)   # temporal lobe bulge
    p[:, 1] -= 0.35 * tl * (np.abs(p[:, 0]) > 0.3)
    # sulci/gyri: contour bands of a domain-warped field -> meandering folds
    f = (2.6 * p[:, 2] + 1.4 * np.sin(2.9 * p[:, 1] + 1.3 * np.sin(3.3 * p[:, 2])) + 0.9 * np.sin(4.1 * p[:, 0] * side + 2.2 * p[:, 1])
         + 0.6 * np.sin(6.0 * p[:, 2] + 3.0 * p[:, 1]))
    band = np.abs(np.sin(f * 2.2))
    fold = band < 0.32
    keep = fold | (rng.random(len(p)) < 0.12)
    g = np.where(fold, 1.0, -0.6)
    p *= (1 + 0.03 * fold)[:, None]
    p, g = p[keep], g[keep]
    pts.append(p); gy.append(g)
    k = 9000
    d = rng.normal(size=(k, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    c = d * np.array([0.55, 0.32, 0.4]) + np.array([0, -0.72, -1.05])   # cerebellum
    g2 = np.sin(c[:, 1] * 60)
    pts.append(c); gy.append(g2)
    t = rng.random(3000); a = rng.random(3000) * 2 * np.pi
    st = np.stack([0.14 * np.cos(a), -0.6 - 0.75 * t, -0.55 - 0.25 * t + 0.14 * np.sin(a)], 1)  # stem
    pts.append(st); gy.append(np.ones(3000))
    p = np.vstack(pts); g = np.concatenate(gy)
    tz = np.clip((p[:, 2] + 1.5) / 3, 0, 1)
    cols = (MAGENTA[None] * (1 - tz[:, None]) + CYAN[None] * tz[:, None])
    cols *= (0.35 + 0.65 * np.clip(g * 0.5 + 0.5, 0, 1))[:, None]
    a = np.stack([rng.uniform(1.2, 2.4, len(p)), rng.random(len(p)), np.zeros(len(p)), np.zeros(len(p))], 1)
    return p.astype(np.float32), cols.astype(np.float32), a.astype(np.float32)


def poppy_seed():
    # kidney-shaped seed
    pos, nrm, uv, idx = ellipsoid((0, 0, 0), (1.0, 0.82, 0.7), 64, 40)
    x = pos[:, 0]
    pos[:, 1] -= 0.25 * np.exp(-(x ** 2) / 0.12) * (pos[:, 1] > 0)
    return pos, nrm, uv, idx


def worm(n=60):
    t = np.linspace(0, 1, n)
    pts = np.stack([np.sin(t * 7) * 0.12, t * 0.05, (t - 0.5) * 1.0], 1)
    return tube(pts, 0.05 * np.sin(np.pi * np.clip(t * 1.05, 0, 1)) + 0.02, 10)


# ================================================================ blocky / voxel style
def voxelize_lines(p, col, attr, G, emit=0.5, size=0.92, kind=0.0, seed=0):
    """Line segments (N,2,3) -> unique grid voxels carrying growth attrs. Returns instance arrays."""
    rng = np.random.default_rng(seed)
    p = np.asarray(p, np.float64)
    L = np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
    k = np.maximum(2, np.ceil(L / G * 1.5).astype(int) + 1)
    seg = np.repeat(np.arange(len(p)), k)
    u = np.concatenate([np.linspace(0, 1, n) for n in k])
    pts = p[seg, 0] * (1 - u[:, None]) + p[seg, 1] * u[:, None]
    a = attr[seg, 0] * (1 - u[:, None]) + attr[seg, 1] * u[:, None]
    key = np.round(pts / G).astype(np.int64)
    _, idx = np.unique(key, axis=0, return_index=True)
    idx = np.sort(idx)
    pos = (key[idx] * G).astype(np.float32)
    A = np.zeros((len(idx), 4), np.float32)
    A[:, 0] = a[idx, 0]; A[:, 1] = a[idx, 1]; A[:, 2] = attr[seg[idx], 0, 2]; A[:, 3] = G * size
    B = np.zeros((len(idx), 4), np.float32)
    B[:, 0] = kind; B[:, 1] = rng.random(len(idx)); B[:, 2] = emit
    return pos, col[seg[idx]].astype(np.float32), A, B


def voxelize_points(p, col, G, emit=0.0, size=0.92, kind=0.0, ids=None, delay=None, seed=0):
    rng = np.random.default_rng(seed)
    key = np.round(np.asarray(p) / G).astype(np.int64)
    _, idx = np.unique(key, axis=0, return_index=True)
    pos = (key[idx] * G).astype(np.float32)
    n = len(idx)
    A = np.zeros((n, 4), np.float32); A[:, 3] = G * size
    if ids is not None: A[:, 2] = np.asarray(ids)[idx]
    if delay is not None: A[:, 0] = np.asarray(delay)[idx]
    B = np.zeros((n, 4), np.float32); B[:, 0] = kind; B[:, 1] = rng.random(n); B[:, 2] = emit
    return pos, np.asarray(col, np.float32)[idx], A, B


def brain_voxels(N, G=0.07):
    """Neuron tendrils + synapse blocks for the brain (brain coords)."""
    col = np.clip(N["c"], 0, 1)
    vp, vc, va, vb = voxelize_lines(N["p"], col, N["a"], G, emit=0.22)
    sp, sc, sa, sb = voxelize_points(N["sp"], np.ones((len(N["sp"]), 3)) * [1.0, 0.92, 0.35], G * 1.0, emit=0.6,
                                     size=1.25, kind=1.0, delay=N["sa"][:, 3])
    sa[:, 1] = 0.0   # gate synapses by delay only
    return (np.vstack([vp, sp]), np.vstack([vc, sc]), np.vstack([va, sa]), np.vstack([vb, sb]))


def ct1_voxels(C, G=0.06):
    col = C["c"]
    return voxelize_lines(C["p"], col, C["a"], G, emit=0.9)


def confetti(seed, n, extent):
    rng = np.random.default_rng(seed)
    p = (rng.uniform(-1, 1, (n, 3)) * np.asarray(extent)).astype(np.float32)
    pal = np.array([[1.0, 0.25, 0.25], [1.0, 0.8, 0.15], [0.2, 0.75, 1.0], [0.35, 0.9, 0.35], [1.0, 0.45, 0.85], [0.6, 0.4, 1.0]])
    c = pal[rng.integers(0, len(pal), n)].astype(np.float32)
    A = np.zeros((n, 4), np.float32); A[:, 3] = rng.uniform(0.04, 0.11, n) * (np.max(extent) / 16) ** 0.5
    B = np.zeros((n, 4), np.float32); B[:, 1] = rng.random(n); B[:, 2] = 0.25; B[:, 3] = rng.uniform(0.5, 1.5, n)
    return p, c, A, B


def globe_voxels(seed=3, R=3.4):
    gp, gc, ga, gseg, gsc, gsa, sites = globe(seed, R, 9000)
    land = voxelize_points(gp, np.tile([0.3, 0.8, 0.35], (len(gp), 1)), 0.2, emit=0.05, size=0.95)
    # ocean shell: sparse blue voxels on the sphere
    rng = np.random.default_rng(seed + 1)
    d = rng.normal(size=(14000, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    ocean = voxelize_points(d * (R - 0.12), np.tile([0.15, 0.45, 0.95], (len(d), 1)), 0.2, emit=0.05, size=0.95)
    gpos, gcol, ga_, gb_ = land
    arcs = voxelize_lines(gseg, gsc * 0.8 + 0.2, gsa, 0.11, emit=1.0)
    return (gpos, gcol, ga_, gb_), arcs


def human_voxels(G=0.055):
    p, c, a = human_brain()
    bright = c.sum(1) > np.median(c.sum(1))
    col = np.where(bright[:, None], [1.0, 0.62, 0.72], [0.82, 0.38, 0.52]).astype(np.float32)
    return voxelize_points(p, col, G, emit=0.12, size=0.95)


def seed_voxels(G=0.09):
    rng = np.random.default_rng(9)
    g = np.mgrid[-1.1:1.1:G, -0.9:0.9:G, -0.8:0.8:G].reshape(3, -1).T
    v = (g[:, 0] / 1.0) ** 2 + (g[:, 1] / 0.82) ** 2 + (g[:, 2] / 0.7) ** 2
    dent = 0.25 * np.exp(-(g[:, 0] ** 2) / 0.12) * (g[:, 1] > 0)
    inside = (v < 1) & (g[:, 1] < 0.82 * np.sqrt(np.clip(1 - (g[:, 0] / 1.0) ** 2 - (g[:, 2] / 0.7) ** 2, 0, 1)) - dent)
    shell = inside & (v > 0.7)
    p = g[shell]
    shade = 0.75 + 0.35 * rng.random(len(p))
    col = (np.array([0.28, 0.3, 0.42])[None] * shade[:, None]).astype(np.float32)
    return voxelize_points(p, col, G, emit=0.0, size=0.97)


def obox(p0, p1, w, h=None):
    """box mesh spanning p0->p1 with cross-section w x h."""
    h = w if h is None else h
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0; L = np.linalg.norm(d); z = d / L
    x = np.cross([0, 1, 0], z); x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1, 0, 0])
    y = np.cross(z, x)
    R = np.stack([x, y, z], 1)
    pos, nrm, uv, idx = box((0, 0, 0), (w, h, L))
    return pos @ R.T + (p0 + p1) / 2, nrm @ R.T, uv, idx


def fly_blocky_parts():
    P = {}
    P["head"] = box(HEAD_C, (1.02, 0.84, 0.72))
    P["eyes"] = merge(box(HEAD_C + [0.5, 0.06, 0.04], (0.4, 0.72, 0.62)), box(HEAD_C + [-0.5, 0.06, 0.04], (0.4, 0.72, 0.62)))
    P["thorax"] = merge(box((0, 0.2, 0.25), (1.12, 1.0, 1.3)), box((0, 0.74, 0.2), (0.8, 0.12, 0.9)))
    light, dark = [], []
    for i, (z, s) in enumerate([(-0.62, 1.0), (-1.02, 0.98), (-1.42, 0.9), (-1.8, 0.75), (-2.12, 0.5)]):
        (light if i % 2 == 0 else dark).append(box((0, 0.02 - 0.04 * i, z), (1.0 * s, 0.9 * s, 0.4)))
    P["abd_light"] = merge(*light); P["abd_dark"] = merge(*dark)
    legs = []
    for side in (-1, 1):
        for k, z in enumerate((0.65, 0.25, -0.15)):
            hip = np.array([0.45 * side, -0.25, z])
            knee = hip + [0.7 * side, 0.3, 0.25 * (1 - k) - 0.15 * k]
            ankle = knee + [0.3 * side, -0.95, 0.2 * (1 - k) - 0.3 * k]
            foot = ankle + [0.25 * side, -0.12, 0.15 * (1 - k) - 0.2 * k]
            legs += [obox(hip, knee, 0.13), obox(knee, ankle, 0.1), obox(ankle, foot, 0.08)]
    P["legs"] = merge(*legs)
    ant = []
    for side in (-1, 1):
        b0 = HEAD_C + [0.16 * side, 0.3, 0.36]
        ant += [obox(b0, b0 + [0.06 * side, 0.2, 0.1], 0.07), obox(b0 + [0.06 * side, 0.2, 0.1], b0 + [0.12 * side, 0.22, 0.28], 0.05)]
    P["antennae"] = merge(*ant)
    wings = []
    for side in (-1, 1):
        rot = rotm(0, side * 0.42, 0) @ rotm(-np.pi / 2 + 0.15, 0, 0)
        pos, nrm, uv, idx = box((0, 0, 0), (1.0, 2.6, 0.04))
        wings.append((pos @ rot.T + [0.58 * side, 0.82, -0.9], nrm @ rot.T, uv, idx))
    P["wings"] = merge(*wings)
    return P


def proboscis_blocky(ext):
    base = HEAD_C + [0, -0.4, 0.2]
    L = 0.14 + 0.42 * ext
    ang = 0.25 + 0.5 * ext
    tip = base + np.array([0, -np.cos(ang), np.sin(ang)]) * L
    m = merge(obox(base, tip, 0.13), box(tip + [0, -0.03, 0.02], (0.22, 0.09, 0.18)))
    return m, tip
