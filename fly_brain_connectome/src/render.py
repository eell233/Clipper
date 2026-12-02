"""Render the fly-brain connectome short (all 3D scenes) and pipe frames to ffmpeg.

usage: render.py --start F0 --end F1 --out seg.mp4        (encode a frame range)
       render.py --stills t1,t2,... --outdir DIR          (debug PNG stills at given times)
"""
import argparse, os, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gfx import Engine, translate, scale, rot_x, rot_y, rot_z, W, H
import geo
from timing import *
import overlay as ov

E = Engine()

# ------------------------------------------------------------------ assets
FLY = {k: E.mesh(*v) for k, v in geo.fly_parts().items()}
_pm, _ = geo.proboscis(0.0)
PROB = E.mesh(*_pm)
NEU = geo.make_neurons()
L_BRAIN = E.lines(NEU["p"], NEU["c"], NEU["a"])
P_SYN = E.points(NEU["sp"], NEU["sc"], NEU["sa"])
CT = geo.make_ct1()
L_CT1 = E.lines(CT["p"], CT["c"], CT["a"])
P_CT1 = E.points(CT["sp"], CT["sc"], CT["sa"])
SHELL = [E.mesh(*m) for m in geo.brain_shell()]
SPARK = E.points(*geo.sparkles(1, 1600, (16, 14, 16)))
SPARK_NEAR = E.points(*geo.sparkles(2, 500, (4, 3, 4)))
SLICES = E.slices(64)
gp, gc, ga, gseg, gsc, gsa, GSITES = geo.globe()
P_GLOBE = E.points(gp, gc, ga)
L_ARCS = E.lines(gseg, gsc, gsa)
P_HUMAN = E.points(*geo.human_brain())
SEED = E.mesh(*geo.poppy_seed())
BOX = E.mesh(*geo.box((0, 0.5, 0), (1, 1, 1)))
WORM = E.mesh(*geo.worm())
SUGAR = E.mesh(*geo.merge(*[geo.box(c, (s, s, s)) for c, s in [((0.0, 0.0, 0.0), 0.16), ((0.2, -0.04, 0.1), 0.12),
                                                               ((-0.18, -0.05, 0.06), 0.13), ((0.08, 0.1, -0.08), 0.1)]]))
BLADE = E.mesh(*geo.box((0, 0, 0), (4.9, 2.3, 0.012)))
N_NEU = NEU["n"]
# ---- blocky / voxel assets
E.sky = 1.0
V_BRAIN = E.voxels(*geo.brain_voxels(NEU))
V_CT1 = E.voxels(*geo.ct1_voxels(CT))
_gv, _av = geo.globe_voxels()
V_GLOBE = E.voxels(*_gv); V_ARCS = E.voxels(*_av)
V_HUMAN = E.voxels(*geo.human_voxels())
V_SEED = E.voxels(*geo.seed_voxels())
V_CONF = E.voxels(*geo.confetti(1, 420, (16, 14, 16)))
V_CONF_NEAR = E.voxels(*geo.confetti(2, 60, (4.5, 3.5, 4.5)))
FLYB = {k: E.mesh(*v) for k, v in geo.fly_blocky_parts().items()}
_pb, _ = geo.proboscis_blocky(0.0)
PROBB = E.mesh(*_pb)
BASE = E.mesh(*geo.box((0, -0.05, 0), (16, 0.1, 16)))
_sb = geo.voxelize_lines(geo.np.array(_cube_edges_np := [((x0, y0, z0), (x1, y1, z1)) for (x0, y0, z0, x1, y1, z1) in [
    (-2.4, -1.1, -0.8, 2.4, -1.1, -0.8), (-2.4, 1.1, -0.8, 2.4, 1.1, -0.8), (-2.4, -1.1, 0.8, 2.4, -1.1, 0.8), (-2.4, 1.1, 0.8, 2.4, 1.1, 0.8),
    (-2.4, -1.1, -0.8, -2.4, 1.1, -0.8), (2.4, -1.1, -0.8, 2.4, 1.1, -0.8), (-2.4, -1.1, 0.8, -2.4, 1.1, 0.8), (2.4, -1.1, 0.8, 2.4, 1.1, 0.8),
    (-2.4, -1.1, -0.8, -2.4, -1.1, 0.8), (2.4, -1.1, -0.8, 2.4, -1.1, 0.8), (-2.4, 1.1, -0.8, -2.4, 1.1, 0.8), (2.4, 1.1, -0.8, 2.4, 1.1, 0.8)]],
    np.float32), np.tile([0.2, 0.85, 1.0], (12, 1)).astype(np.float32),
    np.tile(np.array([[0, 0, -1, 0], [0, 1, -1, 0]], np.float32), (12, 1, 1)), 0.1, emit=0.8)
V_SIMBOX = E.voxels(*_sb)
_z = np.zeros((40, 3), np.float32)
V_PULSE = E.voxels(_z, np.ones((40, 3), np.float32), np.zeros((40, 4), np.float32), np.zeros((40, 4), np.float32))


def _grid(n=13, ext=6.0, y=0.0):
    segs = []
    for i in range(n):
        v = -ext + 2 * ext * i / (n - 1)
        segs.append(((v, y, -ext), (v, y, ext))); segs.append(((-ext, y, v), (ext, y, v)))
    segs = np.array(segs, np.float32)
    col = np.tile(geo.CYAN * 0.35, (len(segs), 1)).astype(np.float32)
    att = np.zeros((len(segs), 2, 4), np.float32); att[..., 3] = 0.6; att[:, 1, 1] = 1
    return E.lines(segs, col, att)


GRID = _grid()
GRID_SIM = _grid(17, 4.0, -1.2)


def _cube_edges(lo, hi):
    lo, hi = np.array(lo), np.array(hi)
    c = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)])
    pts = lo + c * (hi - lo)
    e = [(i, j) for i in range(8) for j in range(i + 1, 8) if np.abs(c[i] - c[j]).sum() == 1]
    return np.array([(pts[i], pts[j]) for i, j in e], np.float32)


_be = np.zeros((36, 2, 3), np.float32)
L_BAR = E.lines(_be, np.ones((36, 3), np.float32), np.zeros((36, 2, 4), np.float32))
L_BEAM = E.lines(np.zeros((4, 2, 3), np.float32), np.ones((4, 3), np.float32), np.zeros((4, 2, 4), np.float32))
P_PULSE = E.points(np.zeros((40, 3), np.float32), np.ones((40, 3), np.float32), np.zeros((40, 4), np.float32))
cube = _cube_edges((-2.4, -1.1, -0.8), (2.4, 1.1, 0.8))
catt = np.zeros((12, 2, 4), np.float32); catt[..., 3] = 0.5; catt[:, 1, 1] = 1
L_SIMBOX = E.lines(cube, np.tile(geo.CYAN * 0.5, (12, 1)).astype(np.float32), catt)

BODY = dict(base=(0.78, 0.5, 0.2), spec=0.35, rough=0.5, rim=(0.1, 0.12, 0.18))
DARK = dict(base=(0.32, 0.2, 0.12), spec=0.3, rough=0.5, rim=(0.08, 0.1, 0.15))
EYE = dict(base=(0.95, 0.12, 0.1), spec=0.6, rough=0.25, rim=(0.5, 0.1, 0.05), mode=6)
BRAIN_IN_HEAD = translate(*(geo.HEAD_C + np.array([0, 0.0, -0.03]))) @ scale(0.2)


# ------------------------------------------------------------------ helpers
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def ease_io3(t): t = clamp(t); return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def win(t, a, b): return clamp((t - a) / max(1e-6, b - a))


def orbit(target, r, az, el):
    target = np.asarray(target, float)
    return target + r * np.array([np.cos(el) * np.sin(az), np.sin(el), np.cos(el) * np.cos(az)])


def project(p):
    v = E.vp @ np.array([p[0], p[1], p[2], 1.0])
    if v[3] <= 0: return None
    return ((v[0] / v[3]) * 0.5 + 0.5) * W, (1 - ((v[1] / v[3]) * 0.5 + 0.5)) * H


_WO = [geo.random_in_brain(np.random.default_rng(int(w0 * 1000)), 1)[0] for w0 in WAVES]


def waves_at(t):
    out = [(o[0], o[1], o[2], w0) for o, w0 in zip(_WO, WAVES) if w0 <= t]
    return out[-4:]


def draw_brain(model=None, grow=10.0, stagger=0.0, gain=1.0, syn=1.0, shell=0.35, t=0.0, waves=None,
               pulse=(0, 0, 0, 0), dim=1.0, wscale=1.0, idrange=(-1e9, 1e9), syn_grow=None):
    m = np.eye(4, dtype=np.float32) if model is None else model
    E.draw_voxels(V_BRAIN, model=m, grow=grow, stagger=stagger, gain=min(1.6, 0.4 + 0.5 * gain), pulse=pulse,
                  waves=waves if waves is not None else waves_at(t), dim=dim, idrange=idrange)


def draw_fly(model, xray=0.0, prob=0.0, brain_gain=0.0, t=0.0, eye_xray=None, brain_kw=None, wings=True, legs=True):
    pm, tip = geo.proboscis_blocky(prob)
    E.update_mesh(PROBB, *pm)
    E.draw_mesh(FLYB["thorax"], model=model, **BODY)
    E.draw_mesh(FLYB["abd_light"], model=model, **BODY)
    E.draw_mesh(FLYB["abd_dark"], model=model, **DARK)
    if legs: E.draw_mesh(FLYB["legs"], model=model, **DARK)
    E.draw_mesh(FLYB["antennae"], model=model, **DARK)
    E.draw_mesh(PROBB, model=model, **DARK)
    if brain_gain > 0:
        kw = dict(gain=brain_gain * 1.5, t=t)
        if brain_kw: kw.update({k: v for k, v in brain_kw.items() if k in ("pulse", "waves", "dim")})
        draw_brain(model=model @ BRAIN_IN_HEAD, **kw)
    ex = xray * 0.8 if eye_xray is None else eye_xray
    E.draw_mesh(FLYB["eyes"], model=model, xray=ex, **EYE)
    E.draw_mesh(FLYB["head"], model=model, xray=xray, **BODY)
    if wings:
        E.draw_mesh(FLYB["wings"], model=model, base=(0.75, 0.9, 1.0), emit=(0.05, 0.08, 0.1), alpha=0.45, spec=0.8, rough=0.2)
    return tip


def sparkles(gain=0.6, near=True):
    E.draw_voxels(V_CONF, gain=1.0)
    if near: E.draw_voxels(V_CONF_NEAR, gain=1.0)


def baseplate(y=0.0, color=(0.36, 0.7, 0.32)):
    E.draw_mesh(BASE, model=translate(0, y, 0), base=color, mode=7, spec=0.2, rough=0.6, rim=(0.05, 0.08, 0.05))


BG = {
    "hook": ((0.12, 0.42, 0.92), (0.55, 0.8, 1.0)),
    "scale": ((0.14, 0.35, 0.88), (0.55, 0.75, 1.0)),
    "slicing": ((0.1, 0.42, 0.8), (0.5, 0.82, 0.95)),
    "tracing": ((0.18, 0.3, 0.85), (0.6, 0.72, 1.0)),
    "connectome": ((0.2, 0.22, 0.75), (0.7, 0.6, 0.98)),
    "compare": ((0.12, 0.42, 0.92), (0.55, 0.8, 1.0)),
    "simulation": ((0.1, 0.45, 0.85), (0.5, 0.85, 1.0)),
    "outro": ((0.25, 0.18, 0.68), (0.98, 0.6, 0.62)),
}


# ------------------------------------------------------------------ scenes
def s_hook(t, si, lt, sd, st):
    if si == 0:
        k = ease_io3(lt / sd * 0.95 + 0.05)
        tgt = lerp((0, 0.05, -0.2), geo.HEAD_C, k)
        eye = orbit(tgt, lerp(10.5, 3.0, k), lerp(0.55, 0.5, k), lerp(0.5, 0.22, k))
        E.begin(eye, tgt, fov=40, aperture=0.7, time=t, bg=BG["hook"])
        sparkles()
        baseplate(-1.42)
        draw_fly(np.eye(4, dtype=np.float32), t=t)
        return [], 1.0
    k = ease_out(lt / sd)
    tgt = geo.HEAD_C + np.array([0, 0.0, 0.0])
    eye = orbit(tgt, lerp(2.4, 1.25, k), lerp(-0.6, 0.15, k), lerp(0.18, 0.08, k))
    E.begin(eye, tgt, fov=40, aperture=0.9, time=t, bg=BG["hook"])
    sparkles()
    xr = ease(win(lt, 0.1, 0.7))
    draw_fly(np.eye(4, dtype=np.float32), xray=xr, brain_gain=0.15 + 0.65 * xr, t=t, legs=False, brain_kw=dict(syn=0.4 * xr))
    return [], 1.0


def s_scale(t, si, lt, sd, st):
    labels = []
    if si == 0:
        k = lt / sd
        tgt = (0.0, 0.25, 0)
        eye = orbit(tgt, lerp(7.2, 6.0, ease(k)), lerp(-0.25, 0.2, k), 0.12)
        E.begin(eye, tgt, fov=40, aperture=0.5, time=t, bg=BG["scale"])
        sparkles()
        bm = translate(0.0, 1.45, 0.25) @ rot_y(0.5 * t) @ scale(0.27)
        draw_brain(model=bm, gain=1.6, syn=1.8, shell=0.7, t=t, wscale=0.5)
        sm = translate(0.05, 0.05, -0.3) @ rot_y(-0.4 + 0.25 * t) @ rot_z(0.3) @ scale(0.85)
        E.draw_voxels(V_SEED, model=sm)
        a = ease(win(lt, 0.3, 0.7))
        pb, ps = project((0.0, 1.85, 0.25)), project((0.05, -0.75, -0.3))
        labels = [lambda d, l, pb=pb, a=a: ov.label(d, W / 2, max(330, pb[1] - 10), "FLY BRAIN", 58, ov.CYAN, a),
                  lambda d, l, ps=ps, a=a: ov.label(d, W / 2, min(ps[1] + 60, 1010), "POPPY SEED", 58, (230, 230, 240), a)]
        return labels, 1.0
    if si == 1:
        k = lt / sd
        g = lerp(0.12, 1.0, ease(win(t, *GROW_SCALE)))
        eye = orbit((0, 0, 0), lerp(6.4, 5.0, ease(k)), lerp(0.9, 0.3, k), lerp(0.5, 0.3, k))
        E.begin(eye, (0, -0.1, 0), fov=40, aperture=0.8, time=t, bg=BG["scale"])
        sparkles()
        draw_brain(grow=float(g), stagger=0.97, gain=1.3, syn=1.6, shell=0.5, t=t)
        return [], 1.0
    k = lt / sd
    g = lerp(0.12, 1.0, ease(win(t, *GROW_SCALE)))
    tgt = (1.3, 0.0, 0.0)
    eye = orbit(tgt, lerp(3.2, 2.2, ease(k)), lerp(-0.6, 0.2, k), 0.25)
    E.begin(eye, tgt, fov=40, aperture=1.2, time=t, bg=BG["scale"])
    sparkles()
    draw_brain(grow=float(g), stagger=0.97, gain=1.3, syn=1.8, shell=0.5, t=t)
    return [], 1.0


def slice_xform(i, n, xy, spread, fan, lift, zr=0.6, half=(2.3, 1.05)):
    tt = i / (n - 1); z = (tt * 2 - 1) * zr
    p = np.array([xy[0], xy[1], 0.0])
    ang = fan * (tt - 0.5) * 2.4
    q = p.copy(); q[1] += half[1]
    c, s = np.cos(ang), np.sin(ang)
    q = np.array([q[0], q[1] * c - q[2] * s, q[1] * s + q[2] * c]); q[1] -= half[1]
    q[2] += z * spread; q[0] += fan * (tt - 0.5) * 1.6; q[1] += lift * np.sin(tt * np.pi)
    return q


def s_slicing(t, si, lt, sd, st):
    sc = SC["slicing"]
    if si == 0:
        k = lt / sd
        eye = orbit((0, 0, 0), lerp(7.5, 6.6, k), lerp(1.25, 1.05, k), 0.3)
        E.begin(eye, (0, 0, 0), fov=40, aperture=0.6, time=t, bg=BG["slicing"])
        sparkles()
        bz = lerp(-0.75, 0.75, ease(win(lt, 0.3, sd - 0.15)))
        cnt = int(np.clip((bz + 0.6) / 1.2 * 64, 0, 64))
        fade = 1 - ease(win(lt, 0.3, sd))
        draw_brain(gain=1.2 * fade + 0.15, syn=1.2 * fade, shell=0.4 * fade, t=t)
        if cnt > 0:
            E.draw_slices(SLICES, spread=1.0, fan=0.0, alpha=1.0, scan=t * 0.3, count=cnt)
        if 0.25 < lt < sd - 0.1:
            E.draw_mesh(BLADE, model=translate(0, 0, bz), base=(0, 0, 0), emit=(0.015, 0.06, 0.08), additive=True)
            hx, hy = 2.45, 1.15
            c4 = [(-hx, -hy, bz), (hx, -hy, bz), (hx, hy, bz), (-hx, hy, bz)]
            segs = np.array([(c4[i], c4[(i + 1) % 4]) for i in range(4)], np.float32)
            att = np.zeros((4, 2, 4), np.float32); att[..., 3] = 2.5; att[:, 1, 1] = 1
            E.update_lines(L_BEAM, segs, np.tile([0.3, 1.0, 1.0], (4, 1)).astype(np.float32), att)
            E.draw_lines(L_BEAM, gain=1.2)
        return [], 1.0
    if si == 1:
        k = ease_io3(lt / sd)
        eye = orbit((0, 0.2, 0), lerp(5.4, 7.0, k), lerp(1.05, 1.5, k), lerp(0.28, 0.35, k))
        E.begin(eye, (0, 0.2, 0), fov=40, aperture=0.6, time=t, bg=BG["slicing"])
        sparkles()
        E.draw_slices(SLICES, spread=lerp(1.0, 3.2, k), fan=lerp(0.0, 0.55, k), lift=lerp(0, 0.4, k), scan=t * 0.3)
        return [], 1.0
    # electron-microscope pass: glide along the fanned deck, scanning beam
    k = lt / sd
    tgt = lerp((-0.5, 0.2, -0.8), (0.6, 0.2, 0.9), ease(k))
    eye = tgt + np.array([lerp(3.6, 2.6, k), lerp(1.3, 0.9, k), lerp(1.6, 2.4, k)])
    E.begin(eye, tgt, fov=40, aperture=1.4, time=t, bg=BG["slicing"])
    sparkles()
    sp, fn, lf = 3.2, 0.55, 0.4
    E.draw_slices(SLICES, spread=sp, fan=fn, lift=lf, scan=t * 0.6)
    # beam from the "microscope" above to the slice being imaged
    idx = int(lerp(5, 58, k))
    tops = []
    for j, xy in enumerate([(-1.6, 0.4), (0, 0.2), (1.6, 0.3), (0.0, -0.4)]):
        p = slice_xform(idx, 64, xy, sp, fn, lf); tops.append(p)
    src = slice_xform(idx, 64, (0, 0), sp, fn, lf) + np.array([0, 3.0, 0.3])
    segs = np.array([(src, p) for p in tops], np.float32)
    att = np.zeros((4, 2, 4), np.float32); att[..., 3] = 2.0; att[:, 1, 1] = 1
    E.update_lines(L_BEAM, segs, np.tile([0.4, 1.0, 1.0], (4, 1)).astype(np.float32), att)
    E.draw_lines(L_BEAM, gain=0.9 + 0.3 * np.sin(t * 40))
    return [], 1.0


def s_tracing(t, si, lt, sd, st):
    g = float(ease(win(t, *GROW_TRACE)))
    if si == 0:
        k = lt / sd
        r = ease_io3(win(lt, 0.0, 1.0))
        eye = orbit((0, 0, 0), lerp(6.5, 5.2, k), lerp(1.4, 0.55, ease(k)), lerp(0.32, 0.22, k))
        E.begin(eye, (0, 0, 0), fov=40, aperture=0.7, time=t, bg=BG["tracing"])
        sparkles()
        sp = lerp(3.2, 1.25, r); fn = lerp(0.55, 0.0, r); lf = lerp(0.4, 0.0, r)
        if lt < 1.0:
            E.draw_slices(SLICES, spread=sp, fan=fn, lift=lf, scan=t * 0.3)
            if lt > 0.5:
                draw_brain(model=scale((1, 1, sp)), grow=g, stagger=0.6, gain=1.5, syn=1.8, shell=0.0, t=t, wscale=1.1)
        else:
            a = lerp(0.03, 0.007, ease(win(lt, 1.0, 2.0)))
            E.draw_slices(SLICES, spread=sp, fan=fn, lift=lf, scan=t * 0.3, alpha=a, additive=True,
                          tint=(0.3, 0.5, 1.0))
            draw_brain(model=scale((1, 1, sp)), grow=g, stagger=0.6, gain=1.5, syn=1.8, shell=0.0, t=t, wscale=1.1)
        return [], 1.0
    if si == 1:
        k = lt / sd
        eye = orbit((0, 0, 0), lerp(12.0, 15.5, ease(k)), lerp(0.4, 1.0, k), lerp(0.35, 0.25, k))
        E.begin(eye, (0, 0, 0), fov=40, aperture=0.4, time=t, bg=BG["tracing"])
        sparkles(near=False)
        gm = rot_y(0.25 * t) @ scale(0.72)
        E.draw_voxels(V_GLOBE, model=gm)
        E.draw_voxels(V_ARCS, model=gm, grow=float(lerp(0.0, 1.05, ease(win(lt, 0.0, sd * 0.85)))), stagger=0.5, pop=40)
        draw_brain(model=scale((1, 1, 1.25)), grow=1.0, gain=1.2, syn=1.4, shell=0.3, t=t)
        return [], 1.0
    k = lt / sd
    eye = orbit((0, 0, 0), lerp(4.6, 3.8, k), lerp(-0.4, 0.3, k), lerp(0.45, 0.3, k))
    E.begin(eye, (0, 0, 0), fov=40, aperture=1.0, time=t, bg=BG["tracing"])
    sparkles()
    pz = np.array([np.sin(t * 3.1) * 1.6, np.sin(t * 2.3) * 0.4, np.cos(t * 2.7) * 0.3])
    draw_brain(grow=1.0, gain=1.3, syn=1.8, shell=0.4, t=t, pulse=(*pz, 1.0))
    return [], 1.0


def s_connectome(t, si, lt, sd, st):
    labels = []
    kc = ease_out(win(t, *COUNTER))
    val = int(round(54_500_000 * kc / 1000) * 1000) if kc < 1 else 54_500_000
    if t >= COUNTER[0]:
        a = clamp((t - COUNTER[0]) / 0.2)
        pop = 1.0 + 0.12 * np.exp(-max(0, t - COUNTER[1]) * 6) * (t >= COUNTER[1])
        labels.append(lambda d, l, v=val, a=a, p=pop: (ov.label(d, W / 2, 400, f"{v:,}", int(128 * p), ov.YELLOW, a, stroke=10),
                                                         ov.label(d, W / 2, 470, "CONNECTIONS", 52, ov.WHITE, a)))
    if si == 0:
        k = lt / sd
        eye = orbit((0, 0, 0), lerp(7.0, 5.6, ease(k)), 0.9 * t * 0.35 + 0.2, lerp(0.55, 0.3, k))
        E.begin(eye, (0, -0.05, 0), fov=40, aperture=0.7, time=t, bg=BG["connectome"])
        sparkles()
        draw_brain(gain=1.3, syn=2.2, shell=0.45, t=t)
        return labels, 1.0
    if si == 1:  # fly-through
        k = lt / sd
        eye = lerp((-3.2, 0.6, 2.5), (2.6, 0.1, 2.3), ease(k))
        tgt = np.array([eye[0] * 0.55, 0.0, 0.0])
        E.begin(eye, tgt, fov=50, aperture=1.3, focus=0.9, time=t, bg=BG["connectome"])
        sparkles(near=False)
        draw_brain(gain=0.9, syn=0.8, shell=0.2, t=t)
        return labels, 1.0
    k = lt / sd
    eye = orbit((0, 0, 0), lerp(3.4, 7.2, ease_out(k)), lerp(2.2, 2.9, k), lerp(0.1, 0.55, k))
    E.begin(eye, (0, -0.1, 0), fov=40, aperture=0.6, time=t, bg=BG["connectome"])
    sparkles()
    draw_brain(gain=1.4, syn=2.4, shell=0.5, t=t)
    return labels, 1.0


BAR_X = [-1.8, 0.0, 1.8]
BAR_V = [300, 25000, 140000]
BAR_H = [max(0.06, v / 140000 * 6.0) for v in BAR_V]
BAR_C = [geo.CYAN, geo.PURPLE, geo.GOLD]
BAR_N = ["WORM", "EARLIER PARTIAL FLY MAP", "FLYWIRE"]
BAR_L = ["~300", "~25,000", "~140,000"]


def s_compare(t, si, lt, sd, st):
    hs = [BAR_H[i] * ease_out(win(t, BARS[i] - 0.05, BARS[i] + (0.5 if i < 2 else 1.1))) for i in range(3)]
    k = lt / sd
    if si == 0:
        tgt = (-1.8, 0.25, 0); eye = orbit(tgt, lerp(3.4, 2.6, k), lerp(0.5, 0.2, k), lerp(0.25, 0.18, k))
    elif si == 1:
        tgt = lerp((-1.5, 0.4, 0), (-0.4, 0.8, 0), ease(k)); eye = orbit(tgt, lerp(4.4, 5.2, k), lerp(0.35, -0.1, k), 0.2)
    elif si == 2:
        tgt = (lerp(0.6, 1.0, ease(k)), 0.8 + hs[2] * 0.5, 0); eye = orbit(tgt, lerp(8.5, 10.5, k), lerp(-0.25, -0.45, k), lerp(0.02, 0.1, k))
    else:
        tgt = (0.2, 2.9, 0); eye = orbit(tgt, lerp(13.5, 12.0, ease(k)), lerp(-0.85, -0.45, k), lerp(0.16, 0.24, k))
    E.begin(eye, tgt, fov=42, aperture=0.5, time=t, bg=BG["compare"])
    sparkles()
    baseplate(0.0)
    segs, cols, atts = [], [], []
    for i in range(3):
        if hs[i] <= 0.001: continue
        x, h, c = BAR_X[i], hs[i], BAR_C[i]
        E.draw_mesh(BOX, model=translate(x, 0, 0) @ scale((1.1, h, 1.1)), base=tuple(np.clip(c * 0.9, 0, 1)),
                    emit=tuple(c * 0.05), rim=(0.05, 0.05, 0.08), spec=0.4, rough=0.35, mode=7)
        e = _cube_edges((x - 0.56, 0, -0.56), (x + 0.56, h, 0.56))
        segs.append(e); cols.append(np.tile(c * 1.6, (12, 1)))
        a = np.zeros((12, 2, 4)); a[..., 3] = 1.2; a[:, 1, 1] = 1; atts.append(a)
    if segs:
        E.update_lines(L_BAR, np.vstack(segs).astype(np.float32), np.vstack(cols).astype(np.float32), np.vstack(atts).astype(np.float32))
        pass
    # icons on top of bars
    if hs[0] > 0:
        E.draw_mesh(WORM, model=translate(BAR_X[0], hs[0] + 0.25, 0) @ rot_y(t * 1.5) @ rot_x(0.3 * np.sin(t * 4)),
                    base=(1.0, 0.55, 0.65), emit=(0.1, 0.03, 0.05), rim=(0.1, 0.05, 0.05))
    if hs[1] > 0:
        draw_brain(model=translate(BAR_X[1], hs[1] + 0.45, 0) @ rot_y(t * 0.6) @ scale(0.32), gain=1.4, syn=1.5,
                   shell=0.0, t=t, idrange=(0, N_NEU * 0.18), wscale=0.6)
    if hs[2] > 0:
        draw_brain(model=translate(BAR_X[2], hs[2] + 0.55, 0) @ rot_y(t * 0.6) @ scale(0.42), gain=1.6, syn=2.0,
                   shell=0.5, t=t, wscale=0.7)
    labels = []
    boxes = []
    for i in range(3):
        if hs[i] <= 0.001: continue
        p = project((BAR_X[i], hs[i] + (0.6 if i else 0.55) + (0.5 if i == 2 else 0.25), 0))
        if p is None or not (-100 < p[0] < W + 100): continue
        a = ease(win(t, BARS[i], BARS[i] + 0.3))
        x = clamp(p[0], 300, W - 300); y = clamp(p[1] - 30, 400, 980)
        for (bx, by) in boxes:   # keep labels from overlapping
            if abs(bx - x) < 420 and abs(by - y) < 175: y = by - 180
        y = max(400, y); boxes.append((x, y))
        c = tuple(int(v * 255) for v in np.clip(BAR_C[i] * 0.6 + 0.4, 0, 1))
        sz = 50 if i < 2 else 58
        labels.append(lambda d, l, x=x, y=y, a=a, i=i, c=c, sz=sz: (
            ov.label(d, x, y - 78, BAR_N[i], sz if len(BAR_N[i]) < 12 else 40, ov.WHITE, a, stroke=6),
            ov.label(d, x, y, BAR_L[i], 84, c, a, stroke=8)))
    return labels, 1.0


PULSE_PATH_B = np.array([(0.0, -0.95, 0.35), (0.0, -0.62, 0.15), (0.0, -0.2, 0.0), (0.2, 0.35, 0.0), (0.75, 0.2, 0.0),
                         (0.4, -0.2, 0.15), (0.15, -0.65, 0.2), (0.05, -1.0, 0.35)])


def _path(pts, s):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
    s = clamp(s); j = min(len(seg) - 1, np.searchsorted(cum, s, side="right") - 1)
    u = (s - cum[j]) / max(1e-6, cum[j + 1] - cum[j])
    return pts[j] * (1 - u) + pts[j + 1] * u


def s_simulation(t, si, lt, sd, st):
    k = lt / sd
    if si == 0:
        eye = orbit((0, 0, 0), lerp(7.0, 6.0, k), lerp(-0.8, -0.2, k), lerp(0.42, 0.3, k))
        E.begin(eye, (0, -0.2, 0), fov=40, aperture=0.6, time=t, bg=BG["simulation"])
        sparkles()
        baseplate(-1.25, (0.45, 0.47, 0.55))
        E.draw_voxels(V_SIMBOX, gain=0.8 + 0.4 * np.sin(t * 6))
        draw_brain(gain=1.3, syn=2.4, shell=0.4, t=t)
        return [], 1.0
    prob = ease_out(win(t, *PROBOSCIS))
    s = win(t, *PULSE)
    on = 1.0 if PULSE[0] <= t <= PULSE[1] + 0.3 else 0.0
    pb = _path(PULSE_PATH_B, s)
    if si == 1:
        tgt = geo.HEAD_C + np.array([0, -0.3, 0.1])
        eye = orbit(tgt, lerp(3.1, 2.6, k), lerp(0.55, 0.35, k), lerp(0.12, 0.05, k))
    else:
        tgt = geo.HEAD_C + np.array([0, -0.55, 0.35])
        eye = orbit(tgt, lerp(3.0, 2.7, k), lerp(1.25, 1.1, k), lerp(0.02, 0.06, k))
    E.begin(eye, tgt, fov=40, aperture=1.0, time=t, bg=BG["simulation"])
    sparkles()
    fm = np.eye(4, dtype=np.float32)
    # sugar crystals in front of the mouth
    E.draw_mesh(SUGAR, model=translate(*(geo.HEAD_C + np.array([0, -1.0, 0.75]))) @ rot_y(0.4),
                base=(0.95, 0.95, 1.0), emit=(0.05, 0.05, 0.06), rim=(0.1, 0.1, 0.15), spec=0.8, rough=0.15, mode=5)
    tip = draw_fly(fm, xray=0.85, prob=prob, brain_gain=0.55, t=t,
                   brain_kw=dict(pulse=(*pb, on), waves=[], syn=0.3), wings=True, legs=False, eye_xray=0.9)
    # pulse sprite + trail (world coords)
    pw = []
    for j in range(40):
        q = _path(PULSE_PATH_B, s - j * 0.006)
        pw.append((BRAIN_IN_HEAD @ np.array([*q, 1.0]))[:3])
    pw = np.array(pw, np.float32)
    cols = np.tile(np.array([1.0, 0.9, 0.5], np.float32), (40, 1))
    A = np.zeros((40, 4), np.float32); A[:, 3] = np.linspace(0.07, 0.02, 40)
    B = np.zeros((40, 4), np.float32); B[:, 2] = 2.5
    if on > 0:
        E.update_voxels(V_PULSE, pw, cols, A, B)
        E.draw_voxels(V_PULSE)
    flash = 0.0
    if t > PROBOSCIS[0]:
        flash = 0.0
    return [], 1.0


def s_outro(t, si, lt, sd, st):
    k = lt / sd
    g = float(ease(win(t, *CT1_GROW)))
    if si == 0:  # CT1 inside the head, spanning both eyes
        tgt = (0, 0.1, 0)
        eye = orbit(tgt, lerp(13.0, 11.0, ease(k)), lerp(-0.3, 0.2, k), lerp(0.3, 0.18, k))
        E.begin(eye, tgt, fov=40, aperture=0.5, time=t, bg=BG["outro"])
        sparkles()
        hm = scale(1 / 0.2) @ translate(*(-(geo.HEAD_C + np.array([0, 0.0, -0.03]))))
        draw_brain(gain=0.3, syn=0.15, shell=0.2, t=t, dim=0.22)
        E.draw_voxels(V_CT1, grow=g, stagger=0.0, gain=1.0, pop=40)
        E.draw_mesh(FLYB["eyes"], model=hm, xray=1.0, **dict(EYE, base=(0.95, 0.15, 0.12)))
        E.draw_mesh(FLYB["head"], model=hm, xray=1.0, **BODY)
        return [], 1.0
    if si == 1:  # orbit the two giant neurons
        tgt = (0, 0, 0)
        eye = orbit(tgt, lerp(9.0, 7.5, k), lerp(-0.6, 0.6, k), lerp(0.35, 0.2, k))
        E.begin(eye, tgt, fov=40, aperture=0.7, time=t, bg=BG["outro"])
        sparkles()
        draw_brain(gain=0.3, syn=0.15, shell=0.3, t=t, dim=0.2)
        E.draw_voxels(V_CT1, gain=0.9 + 0.8 * np.exp(-max(0, t - wt("outro", "140,000")) * 2))
        return [], 1.0
    # bigger brains: pull back, human-scale brain appears
    hb_a = ease(win(t, SHOTS["outro"][2] + 0.3, SHOTS["outro"][2] + 1.6))
    if si == 2:
        kk = ease_io3(k)
        tgt = lerp((0, 0, 0), (0, 1.0, -1.6), kk)
        eye = orbit(tgt, lerp(4.0, 12.0, kk), lerp(0.7, 1.0, k), lerp(0.2, 0.22, k))
    elif si == 3:
        tgt = (0, 1.0, -1.6); eye = orbit(tgt, lerp(12.0, 10.5, k), lerp(1.0, 1.35, k), 0.22)
    else:
        kk = lt / sd
        c = np.array([0, 1.2, -1.9])
        tgt = c + np.array([0, -1.8, 0]); eye = orbit(c, lerp(11.5, 10.5, kk), 1.35 + 0.12 * lt, lerp(0.22, 0.3, kk))
        eye = eye + (tgt - c)
    E.begin(eye, tgt, fov=40, aperture=0.4, time=t, bg=BG["outro"])
    sparkles(near=False)
    fb = scale(lerp(1.0, 0.45, ease(win(t, SHOTS["outro"][2], SHOTS["outro"][3]))))
    fb = translate(0, lerp(0.0, -0.2, ease(win(t, SHOTS["outro"][2], SHOTS["outro"][3]))), 3.4 * ease(win(t, SHOTS["outro"][2], SHOTS["outro"][3]))) @ fb
    draw_brain(model=fb @ rot_y(0.4 * t), gain=1.3, syn=1.6, shell=0.4, t=t)
    E.draw_voxels(V_CT1, model=fb @ rot_y(0.4 * t), gain=0.6)
    if hb_a > 0:
        E.draw_voxels(V_HUMAN, model=translate(0, 1.4, -2.0) @ rot_y(-0.35 + 0.12 * np.sin(t * 0.6)) @ scale(1.45 * (0.3 + 0.7 * ease(hb_a))))
    return [], 1.0


SCENES = dict(hook=s_hook, scale=s_scale, slicing=s_slicing, tracing=s_tracing, connectome=s_connectome,
              compare=s_compare, simulation=s_simulation, outro=s_outro)


def render(t):
    key, si, lt, sd, st = shot(t)
    labels, _ = SCENES[key](t, si, lt, sd, st)
    # flash on every cut, end fade-in at start
    flash = 0.0
    for c in CUTS:
        if 0 <= t - c < 0.25 and c > 0.1:
            flash = max(flash, 0.35 * np.exp(-(t - c) / 0.06))
    fade = clamp(t / 0.12, 0.35, 1.0)
    img = E.finish(bloom=0.5, exposure=0.9, fade=fade, flash=flash * 0.6, seed=t * 7.3, thresh=1.4, ca=0.0015, sat=1.25)
    return ov.compose(img, t, labels)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0); ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--out"); ap.add_argument("--stills"); ap.add_argument("--outdir", default="build/stills")
    a = ap.parse_args()
    if a.stills:
        from PIL import Image
        os.makedirs(a.outdir, exist_ok=True)
        for s in a.stills.split(","):
            t0 = time.time(); img = render(float(s))
            Image.fromarray(img).save(os.path.join(a.outdir, f"t{float(s):06.2f}.png"))
            print(s, round(time.time() - t0, 2), flush=True)
        return
    nfr = int(round(DUR * FPS))
    end = nfr if a.end is None else min(a.end, nfr)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-profile:v", "high", "-level", "4.2",
           "-pix_fmt", "yuv420p", "-g", "60", "-bf", "2", "-x264-params", "aq-mode=3:deblock=-1,-1",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(a.start, end):
        p.stdin.write(render(f / FPS).tobytes())
        if (f - a.start) % 60 == 0:
            el = time.time() - t0; done = f - a.start + 1
            print(f"frame {f}/{end} {el / done:.2f}s/f", flush=True)
    p.stdin.close(); p.wait()
    print("done", a.out, round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
