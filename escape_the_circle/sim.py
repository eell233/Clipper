"""Ball physics for "Escape the Circle".

Everything is in internal pixel units (270x480 canvas) and per-frame steps at 30 fps.
The simulation is deterministic (fixed seed) and records, for every frame, the ball
positions / colors / alphas plus all split events (used for sparkles and audio).
"""
import numpy as np

FPS = 30
DURATION = 60
N_FRAMES = FPS * DURATION          # 1800
W, H = 270, 480
CX, CY = 135.0, 240.0
R = 110.0                          # ring centre-line radius
RING_HALF = 2.5                    # ring is 5 px thick
BALL = 4                           # balls are 4x4 squares
BALL_R = 2.1                       # collision radius
R_WALL = R - RING_HALF - BALL_R    # max distance of a ball centre from CX,CY
CAP = 520

T_STRAIN = 50.0
T_BOOM = 52.0
F_STRAIN = int(T_STRAIN * FPS)     # 1500
F_BOOM = int(T_BOOM * FPS)         # 1560
F_DROP = 1749                      # single ball reappears (58.3 s)

SEED = 7
V0_SPEED = 2.6
V0_ANGLE = np.deg2rad(78.0)        # mostly downward, slight tilt
V0 = np.array([np.cos(V0_ANGLE), np.sin(V0_ANGLE)]) * V0_SPEED
FIRST_COLOR = 0                    # peach
GRAVITY = 0.035                    # px/frame^2: gives the bounces a little arc
SQUASH_FRAMES = 4                  # squash-and-stretch after a wall hit

PALETTE = np.array([
    (255, 190, 160),   # peach
    (200, 180, 240),   # lavender
    (165, 230, 200),   # mint
    (232, 168, 190),   # dusty pink
    (250, 230, 160),   # butter yellow
], dtype=np.float32)


def target_count(t):
    """Upper envelope for the ball count: slow at first, ~CAP at 0:50."""
    if t <= 0:
        return 1.0
    curve = 1.0 + (CAP - 1.0) * (t / 49.0) ** 1.9 if t < 49.0 else CAP
    early = 2.0 ** (t / 4.0) if t < 14 else 0.0
    return min(CAP, max(curve, early) + 1.0)


def speed_target(t):
    return V0_SPEED + 1.0 * min(t / 50.0, 1.0) ** 1.5


def rot(v, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([v[..., 0] * c - v[..., 1] * s, v[..., 0] * s + v[..., 1] * c], -1)


def collide(pos, vel):
    n = len(pos)
    if n < 2:
        return
    d = pos[:, None, :] - pos[None, :, :]
    d2 = (d ** 2).sum(-1)
    lim = (2 * BALL_R) ** 2
    ii, jj = np.nonzero(np.triu(d2 < lim, 1))
    if len(ii) == 0:
        return
    dist = np.sqrt(d2[ii, jj]) + 1e-6
    nrm = d[ii, jj] / dist[:, None]
    # positional correction (half each)
    corr = nrm * ((2 * BALL_R - dist) * 0.5)[:, None]
    np.add.at(pos, ii, corr)
    np.add.at(pos, jj, -corr)
    # equal-mass elastic impulse along the normal, only if approaching
    rv = vel[ii] - vel[jj]
    vn = (rv * nrm).sum(-1)
    m = vn < 0
    imp = nrm[m] * vn[m][:, None]
    np.add.at(vel, ii[m], -imp)
    np.add.at(vel, jj[m], imp)


def simulate():
    rng = np.random.default_rng(SEED)
    pos = np.array([[CX, CY]], dtype=np.float64)
    vel = V0[None, :].astype(np.float64).copy()
    col = np.array([FIRST_COLOR], dtype=np.int32)
    cool = np.zeros(1, dtype=np.int32)      # frames until a ball may split again
    hitf = np.full(1, -99, dtype=np.int32)  # frame of the last wall hit (squash)
    hitx = np.zeros(1, dtype=bool)          # wall normal mostly horizontal?

    frames = []            # per frame: (pos float32, col int, alpha float32)
    splits = []            # (frame, x, y)
    centre = np.array([CX, CY])
    alpha = None

    for f in range(N_FRAMES):
        t = f / FPS
        if f >= F_DROP:
            frames.append((np.zeros((0, 2), np.float32), np.zeros(0, np.int32), np.zeros(0, np.float32),
                           np.zeros(0, np.float32), np.zeros(0, bool)))
            continue
        sq = np.clip(1 - (f - hitf) / SQUASH_FRAMES, 0, 1).astype(np.float32)
        a_now = np.ones(len(pos), np.float32) if alpha is None else alpha.astype(np.float32)
        frames.append((pos.astype(np.float32), col.copy(), a_now, sq, hitx.copy()))

        # ---- advance to the next frame ----
        if f + 1 < F_BOOM:
            strain = np.clip((t - T_STRAIN) / (T_BOOM - T_STRAIN), 0, 1)
            if strain > 0:
                vel += rng.normal(0, 0.25 * strain, vel.shape)
            vel[:, 1] += GRAVITY
            for _ in range(4):                       # 4 substeps (fast balls, no tunnelling)
                pos += vel * 0.25
                rel = pos - centre
                dist = np.sqrt((rel ** 2).sum(-1))
                hit = np.nonzero(dist > R_WALL)[0]
                new_p, new_v, new_c = [], [], []
                for i in hit:
                    nrm = rel[i] / dist[i]
                    vn = vel[i] @ nrm
                    if vn > 0:
                        vel[i] -= 2 * vn * nrm
                    pos[i] = centre + nrm * (R_WALL - 0.01)
                    hitf[i] = f + 1
                    hitx[i] = abs(nrm[0]) > abs(nrm[1])
                    if cool[i] <= 0 and len(pos) + len(new_p) < target_count(t) and t < T_STRAIN:
                        cool[i] = 20
                        a = np.deg2rad(rng.uniform(9, 24))
                        v = vel[i].copy()
                        va, vb = rot(v, a), rot(v, -a)
                        # keep both heading inward
                        for vv in (va, vb):
                            dn = vv @ nrm
                            if dn > -0.1:
                                vv -= (dn + 0.1) * nrm
                        vel[i] = va
                        new_p.append(pos[i] - nrm * 0.3)
                        new_v.append(vb)
                        new_c.append(rng.integers(0, len(PALETTE)))
                        splits.append((f + 1, float(pos[i, 0]), float(pos[i, 1])))
                if new_p:
                    pos = np.vstack([pos, new_p])
                    vel = np.vstack([vel, new_v])
                    col = np.concatenate([col, np.array(new_c, np.int32)])
                    cool = np.concatenate([cool, np.full(len(new_p), 20, np.int32)])
                    hitf = np.concatenate([hitf, np.full(len(new_p), f + 1, np.int32)])
                    hitx = np.concatenate([hitx, [abs(p[0] - CX) > abs(p[1] - CY) for p in new_p]])
                collide(pos, vel)
            cool -= 1
            # keep the overall energy on a gentle curve (collisions conserve it anyway)
            sp = np.sqrt((vel ** 2).sum(-1)).mean()
            vel *= (speed_target(t) / max(sp, 1e-6)) ** 0.1
        elif f + 1 == F_BOOM:
            # EXPLOSION: no more wall, everything flies outward
            rel = pos - centre
            dist = np.sqrt((rel ** 2).sum(-1)) + 1e-6
            radial = rel / dist[:, None]
            kick = rng.uniform(3.0, 6.5, len(pos)) * (0.6 + 0.4 * dist / R_WALL)
            vel = vel * 0.5 + radial * kick[:, None] + rng.normal(0, 0.6, vel.shape)
            pos += vel
            alpha = np.ones(len(pos))
        else:
            vel *= 0.985
            vel[:, 1] += 0.01
            pos += vel
            # fade out between 53.5 s and 56 s (per-ball jitter)
            if alpha is not None:
                fade_t = (t - 53.5) / 2.5
                alpha = np.clip(1 - fade_t - (col % 3) * 0.05, 0, 1)
    return frames, splits


if __name__ == "__main__":
    import time
    t0 = time.time()
    fr, sp = simulate()
    print(f"sim {time.time() - t0:.1f}s, splits {len(sp)}")
    for s in [0, 3, 5, 10, 15, 20, 25, 30, 35, 40, 45, 48, 50, 52, 53, 55, 57]:
        print(s, len(fr[s * FPS][0]), f"target {target_count(s):.0f}")
    print("first splits at", [round(x[0] / FPS, 2) for x in sp[:8]])
