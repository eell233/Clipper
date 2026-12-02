"""Scene assembly + one animation function per shot. Everything is driven by word timestamps (timeline.py)."""
import math, random
from gfx import *
from chars import *
import world
from world import W, set_daylight, terrain_h
import timeline as TL

FPS = TL.FPS
DT = 1.0 / FPS
C = {}
GOB = []
KN, HO = [], []
FX = {}
CAM = None
OX = 300.0  # interior set offset


# ============================================================================ build
def attach_prop(c, kind, hand='R'):
    h = c.p['hand' + hand]
    e = empty(f'{c.name}_{kind}', loc=(0, 0, -0.08), parent=h)
    wood, dark = mat('#a8743a'), mat('#2b2b2b', 0.4, 0.4, 0.6)
    if kind == 'pan':
        obj('cube', (0.07, 0.07, 0.45), (0, 0, -0.2), m=mat('#4a2c14'), parent=e)
        obj('cyl10', (0.62, 0.62, 0.08), (0, 0, -0.68), rot=(R(90), 0, 0), m=dark, parent=e)
        obj('cyl10', (0.5, 0.5, 0.09), (0, -0.01, -0.68), rot=(R(90), 0, 0), m=mat('#444444', 0.3, 0.6, 0.7), parent=e)
    elif kind == 'broom':
        obj('cube', (0.06, 0.06, 1.3), (0, 0, -0.35), m=wood, parent=e)
        obj('frus6', (0.42, 0.18, 0.5), (0, 0, -1.15), rot=(R(180), 0, 0), m=mat('#f2c84b'), parent=e)
    elif kind == 'pitchfork':
        obj('cube', (0.06, 0.06, 1.4), (0, 0, -0.4), m=wood, parent=e)
        obj('cube', (0.4, 0.05, 0.05), (0, 0, -1.1), m=mat('#9aa3ab', 0.4, 0.5, 0.8), parent=e)
        for x in (-0.18, 0, 0.18):
            obj('cone4', (0.05, 0.05, 0.4), (x, 0, -1.3), rot=(R(180), 0, 0), m=mat('#9aa3ab', 0.4, 0.5, 0.8),
                parent=e)
    elif kind == 'hammer':
        obj('cube', (0.07, 0.07, 0.7), (0, 0, -0.25), m=wood, parent=e)
        obj('cubeb', (0.4, 0.22, 0.22), (0, 0, -0.62), m=dark, parent=e)
    elif kind == 'teacup':
        e.location = (0, -0.12, -0.12)
        obj('frus8', (0.24, 0.24, 0.2), (0, 0, 0), rot=(R(180), 0, 0), m=mat('#ffffff', 0.3, 0.6), parent=e)
        obj('cyl8', (0.2, 0.2, 0.02), (0, 0, 0.09), m=mat('#b5651d'), parent=e)
        obj('torus', (0.12, 0.3, 0.12), (0.12, 0, 0), rot=(0, 0, R(90)), m=mat('#ffffff', 0.3, 0.6), parent=e)
    elif kind == 'plank':
        e.rotation_euler = (R(180), 0, 0)
        obj('cube', (0.32, 0.14, 1.5), (0, 0, -0.4), m=mat('#b07a3e'), parent=e)
        obj('cone4', (0.32, 0.14, 0.22), (0, 0, 0.46), rot=(0, 0, 0), m=mat('#b07a3e'), parent=e)
    c.p['prop_' + kind] = e
    c.base['prop_' + kind] = (tuple(e.location), tuple(e.rotation_euler), (0.0001, 0.0001, 0.0001))
    e.scale = (0.0001,) * 3
    return e


def show_prop(c, kind, s=1.0):
    c.p['prop_' + kind].scale = (s, s, s)


def build():
    global CAM
    for o in list(bpy.data.objects):  # remove Blender's default cube/light/camera
        bpy.data.objects.remove(o, do_unlink=True)
    world.build_world()
    world.build_lights()
    rnd = random.Random(11)
    C['farmer'] = make_farmer()
    C['grandma'] = make_grandma()
    C['baker'] = make_villager('baker', shirt='#ffffff', pants='#8a8a8a', hat='chef', apron='#ffe0b0')
    C['smith'] = make_villager('smith', shirt='#5b5b5b', pants='#3b2a1a', hat='bald', apron='#3a2414',
                               beard='#5b3418', skin='#e8a774')
    vcols = [('#3fae4a', '#6b4b2a', '#ffc08a'), ('#ff8c1a', '#2f4f8a', '#c98a5a'), ('#00a6a6', '#5b3418', '#ffd1a8'),
             ('#e84393', '#4a4a4a', '#8d5a3a')]
    for i, (s, p, sk) in enumerate(vcols):
        C[f'v{i}'] = make_villager(f'v{i}', shirt=s, pants=p, skin=sk, scale=0.95 + 0.05 * (i % 2))
    # props
    attach_prop(C['grandma'], 'pan'); attach_prop(C['grandma'], 'teacup')
    attach_prop(C['baker'], 'pan'); attach_prop(C['smith'], 'hammer')
    attach_prop(C['farmer'], 'pitchfork')
    for i, k in enumerate(['broom', 'pitchfork', 'pan', 'broom']):
        attach_prop(C[f'v{i}'], k)
    tunics = ['#8a5a2b', '#7a4a22', '#9b6a35', '#6b4220', '#a0703a']
    skins = ['#5cd12a', '#6ad93a', '#4fc21f', '#73db45']
    for i in range(24):
        g = make_goblin(f'gob{i}', tunic=tunics[i % 5], skin=skins[i % 4], scale=rnd.uniform(0.9, 1.08))
        GOB.append(g)
    attach_prop(GOB[0], 'plank')
    C['king'] = make_goblin('king', king=True, tunic='#5b2a86', skin='#58c926', spear=False, scale=1.6)
    for i in range(3):
        KN.append(make_knight(f'kn{i}'))
    for i, (cc, mm) in enumerate([('#9b5a2a', '#3b2412'), ('#f4f1ea', '#c9c4b8'), ('#4a3428', '#1a1a1a')]):
        HO.append(make_horse(f'horse{i}', cc, mm))
    C['giant'] = make_giant()
    # tea table
    tt = empty('tea_table', loc=(-6.2, -1.45, 0))
    W['tea_table'] = tt
    obj('cyl8', (1.1, 1.1, 0.08), (0, 0, 0.78), m=mat('#c98a52'), parent=tt)
    obj('cyl6', (0.14, 0.14, 0.78), (0, 0, 0.39), m=mat('#8a5a2b'), parent=tt)
    obj('cyl8', (0.32, 0.32, 0.03), (-0.12, -0.15, 0.835), m=mat('#ffffff', 0.3, 0.6), parent=tt)  # saucer
    obj('cyl8', (0.24, 0.24, 0.24), (0.3, 0.12, 0.94), m=mat('#ff7eb6'), parent=tt)  # teapot
    obj('ico1', (0.08, 0.08, 0.08), (0.3, 0.12, 1.1), m=mat('#ff7eb6'), parent=tt)
    # FX pools
    FX['star'] = [obj('star5', 0.0001, m=mat_emit('#ffd400', 1.6)) for _ in range(18)]
    FX['spark'] = [obj('star4', 0.0001, m=mat_emit('#fffbe0', 4.0)) for _ in range(28)]
    FX['dust'] = [obj('ico1', 0.0001, m=mat('#f3ead8', 0.95)) for _ in range(44)]
    FX['line'] = [obj('cube', 0.0001, m=mat_emit('#ffffff', 2.0)) for _ in range(20)]
    FX['eye'] = [obj('cube', 0.0001, m=mat_emit('#ffe23a', 6.0)) for _ in range(20)]
    ccols = ['#ff3b30', '#ffd400', '#2f6fd6', '#7bd12a', '#ff6fa8', '#ff9500']
    FX['conf'] = [obj('cube', 0.0001, m=mat(ccols[i % 6], 0.6)) for i in range(48)]
    FX['nstar'] = [obj('star4', 0.0001, m=mat_emit('#fff6c8', 3.0)) for _ in range(30)]
    for k in FX:
        for o in FX[k]:
            o.location = (0, 0, -700)
    # party lights
    W['party_lights'] = []
    for (x, y, z, e, col) in [(0, 0.5, 2.0, 900, (1, 0.55, 0.2)), (-6, 1.5, 4.2, 500, (1, 0.8, 0.4)),
                              (6, 1.5, 4.2, 500, (1, 0.5, 0.7)), (0, 4.5, 4.2, 400, (0.6, 0.8, 1.0))]:
        ld = bpy.data.lights.new('plight', 'POINT'); ld.energy = e; ld.color = col; ld.shadow_soft_size = 0.8
        lo = bpy.data.objects.new('plight', ld); COL.objects.link(lo)
        lo.parent = W['party']; lo.location = (x, y, z)
        W['party_lights'].append(lo)
    # camera
    cd = bpy.data.cameras.new('cam')
    cd.clip_start = 0.05; cd.clip_end = 600
    CAM = bpy.data.objects.new('cam', cd); COL.objects.link(CAM)
    SCN.camera = CAM
    # remember world dynamic bases
    W['picket_base'] = [tuple(p.location) + tuple(p.rotation_euler) for p in W['pickets']]
    W['stall_base'] = [tuple(s.location) for s in W['stalls']]
    W['tree_base'] = [tuple(t.scale) for t in W['drum_trees']]


# ============================================================================ per-frame helpers
_fxq = []
_fxn = {}


def fx(kind, pos, size, spin=0.0, aspect=(1, 1, 1), face=True, rot=None):
    _fxq.append((kind, Vector(pos), size, spin, aspect, face, rot))


def _flush_fx():
    cm = CAM.rotation_euler.to_matrix()
    base = cm @ Matrix.Rotation(R(-90), 3, 'X')
    used = {k: 0 for k in FX}
    for kind, pos, size, spin, aspect, face, rot in _fxq:
        pool = FX[kind]
        i = used[kind]
        if i >= len(pool):
            continue
        used[kind] += 1
        o = pool[i]
        o.location = pos
        if rot is not None:
            o.rotation_euler = rot
        elif face:
            o.rotation_euler = (base @ Matrix.Rotation(spin, 3, 'Y')).to_euler()
        else:
            o.rotation_euler = (0, 0, spin)
        o.scale = (size * aspect[0], size * aspect[1], size * aspect[2])
    _fxq.clear()


def reset_all():
    for c in list(C.values()) + GOB + KN + HO:
        c.reset()
    for k in FX:
        for o in FX[k]:
            o.location = (0, 0, -700); o.scale = (0.0001,) * 3
    for h in W['gate']:
        h.rotation_euler = (0, 0, 0)
    W['bell'].rotation_euler = (0, 0, 0)
    for s_, p in zip((1, -1), W['ghill_halves']):
        p.rotation_euler = (0, 0, 0); p.location = (s_ * 7.0, 0, 0)
    W['party'].location = (0, -600, 0)
    for p, b in zip(W['pickets'], W['picket_base']):
        p.location = b[:3]; p.rotation_euler = b[3:]
    for s, b in zip(W['stalls'], W['stall_base']):
        s.location = b
    for t, b in zip(W['drum_trees'], W['tree_base']):
        t.scale = b
    W['blanket'].location = (0, -0.35, 0.86)
    set_daylight('day')
    CAM.data.dof.use_dof = False
    CAM.data.lens = 35
    CAM.data.sensor_width = 36


def cam(pos, target, lens=35, roll=0.0, shake=0.0, t=0.0, dof=None, fstop=2.0):
    pos, target = Vector(pos), Vector(target)
    if shake > 0:
        off = Vector((wobble(t, 3.1, 1), wobble(t, 2.9, 2), wobble(t, 3.3, 3))) * shake
        pos += off
        target += off * 0.6
    d = target - pos
    q = d.to_track_quat('-Z', 'Y')
    if roll:
        q = q @ Quaternion((0, 0, 1), R(roll))
    CAM.location = pos
    CAM.rotation_euler = q.to_euler()
    CAM.data.lens = lens
    if dof:
        CAM.data.dof.use_dof = True
        CAM.data.dof.focus_distance = dof if isinstance(dof, (int, float)) else d.length
        CAM.data.dof.aperture_fstop = fstop


def impact_shake(t, times, amp=0.25, decay=7.0):
    s = 0.0
    for ti in times:
        if t >= ti:
            s += amp * math.exp(-(t - ti) * decay)
    return s


def zground(x, y):
    return terrain_h(x, y)


def burst_stars(center, t, t0, n=6, r=1.2, size=0.5, kind='star', seed=0):
    u = t - t0
    if u < 0 or u > 0.55:
        return
    k = ease_out(u / 0.55, 2)
    rnd = random.Random(seed)
    for i in range(n):
        a = i / n * 2 * math.pi + rnd.uniform(-0.3, 0.3)
        rr = r * (0.3 + k)
        p = Vector(center) + Vector((math.cos(a) * rr, rnd.uniform(-0.2, 0.2), math.sin(a) * rr))
        s = size * math.sin(math.pi * min(1, u / 0.55)) * 1.4
        fx(kind, p, s, spin=u * 6 + i)


def dust_ring(center, t, t0, n=8, r=1.0, size=0.6, life=0.6, seed=0, up=0.4):
    u = t - t0
    if u < 0 or u > life:
        return
    k = u / life
    rnd = random.Random(seed)
    for i in range(n):
        a = i / n * 2 * math.pi + rnd.uniform(-0.3, 0.3)
        rr = r * (0.4 + ease_out(k, 2) * 1.2)
        p = Vector(center) + Vector((math.cos(a) * rr, math.sin(a) * rr, up * ease_out(k) + 0.1))
        fx('dust', p, size * (1 - k) * (0.8 + 0.4 * rnd.random()) + 0.001, face=False, spin=a)


def trail_dust(c, t, rate=8, size=0.35, life=0.45, seed=0):
    """Small puffs behind a running character (positions extrapolated from current root/velocity)."""
    r = c.p['root']
    yaw = r.rotation_euler.z
    back = Vector((-math.sin(yaw), math.cos(yaw), 0))  # character back direction (+Y local)
    for k in range(3):
        age = ((t * rate + k / 3 + seed * 0.37) % 1.0) * life
        p = Vector(r.location) + back * (0.3 + age * 1.6) + Vector((0, 0, 0.12 + age * 0.4))
        fx('dust', p, size * (1 - age / life) + 0.001, face=False)


def motion_lines(center, direction, t, n=4, length=1.2, spread=0.6, seed=0, thick=0.035):
    rnd = random.Random(seed)
    d = Vector(direction).normalized()
    q = d.to_track_quat('Z', 'Y')
    for i in range(n):
        off = Vector((rnd.uniform(-spread, spread), rnd.uniform(-spread, spread), rnd.uniform(-spread, spread)))
        ph = (t * 3 + rnd.random()) % 1.0
        p = Vector(center) + off - d * (ph * length)
        fx('line', p, 1.0, aspect=(thick, thick, length * (1 - ph) + 0.01), rot=q.to_euler())


def goblin_charge(g, t, i, x0, y0, speed=4.5, yaw=0.0, face='shout', spear_up=True, freq=3.2):
    """Goblin running along its facing direction (yaw 0 = towards -Y)."""
    a = R(yaw)
    dx, dy = math.sin(a) * speed, -math.cos(a) * speed
    x, y = x0 + dx * t, y0 + dy * t
    g.place(x, y, zground(x, y), yaw)
    g.run(t + i * 0.13, freq=freq, amp=1.1)
    g.expr(face, mouth_mul=0.75 + 0.3 * math.sin(t * 22 + i))
    if spear_up:
        g.set('armR', rot=(-70 + 10 * math.sin(t * 9 + i), 0, 10))
    return x, y


def ride(rider, horse, t, x, y, yaw, i=0, freq=2.4, gallop=True):
    horse.place(x, y, zground(x, y), yaw)
    if gallop:
        horse_gallop(horse, t + i * 0.21, freq)
    seat(rider, horse)


# ============================================================================ shots
HOOK_FARM = (0.0, 1.5)
HOOK_CAM = Vector((0.06, -0.62, 1.43))
HOOK_TGT = Vector((0.0, 1.5, 1.37))
HOOK_LENS = 46
TREM_W = 2 * math.pi * 6.0


def farmer_hook_pose(tt, look=(0, 0)):
    f = C['farmer']
    f.place(HOOK_FARM[0], HOOK_FARM[1], 0, 0)
    f.expr('terrified', mouth_mul=1 + 0.08 * math.sin(tt * 30))
    f.set('head', rot=(0, 1.6 * math.sin(TREM_W * tt), 1.2 * math.sin(TREM_W * tt * 0.5)))
    f.idle(tt, 0.3)
    f.set('armL', rot=(-30, 0, -25)); f.set('armR', rot=(-30, 0, 25))
    f.look(*look)
    f.set('head', rot=(0, 1.6 * math.sin(TREM_W * tt), 1.2 * math.sin(TREM_W * tt * 0.5)))


def shot_face_hook(t, T, S):
    # continues the push-in of the loop shot; frame 0 == the frame after the last frame
    if t < 0.55:
        lk = (0, 0)
    elif t < 0.95:
        lk = (-0.9 * ease_out(seg(t, 0.55, 0.65)), 0)
    elif t < 1.4:
        lk = (0.9 * ease_out(seg(t, 0.95, 1.05)), 0)
    else:
        lk = (0, 0.4 * ease_out(seg(t, 1.4, 1.5)))
    farmer_hook_pose(t, lk)
    push = 0.06 * t
    cam(HOOK_CAM + Vector((0, push, 0)), HOOK_TGT, HOOK_LENS + 1.5 * t, dof=True, fstop=2.2)


def shot_face_loop(t, T, S):
    u = clamp((t + DT) / T)  # reaches 1.0 exactly on the wrap frame (== frame 0)
    tt = t + DT - T          # trembling phase continuous with face_hook's t
    f = C['farmer']
    turn = 1 - ease_out(seg(t, 0.1, 0.42), 3)
    farmer_hook_pose(tt)
    if turn > 0:  # starts glancing over his shoulder towards the forest, snaps to camera
        f.set('head', rot=(0, 0, 70 * turn))
        f.expr('scared')
    k = ease_out(u, 2.2)
    start_pos = Vector((1.1, -4.6, 1.0))
    start_tgt = Vector((0.0, 1.5, 1.2))
    pos = start_pos.lerp(HOOK_CAM, k)
    tgt = start_tgt.lerp(HOOK_TGT, k)
    lens = lerp(26, HOOK_LENS, k)
    cam(pos, tgt, lens, dof=True, fstop=lerp(5, 2.2, k))


def shot_heads_pop(t, T, S):
    rnd = random.Random(5)
    xs = [-1.75, -1.15, -0.55, 0.05, 0.62, 1.2, 1.8]
    order = list(range(7)); rnd.shuffle(order)
    for k, i in enumerate(order):
        g = GOB[i]
        x = xs[i]; y = 26.2 + (0.8 if i % 2 else 0.0) + rnd.uniform(-0.1, 0.1)
        d = 0.03 + k * 0.07
        u = seg(t, d, d + 0.26)
        b = g.base['root'][2][0]
        zf = 2.75 - 0.2 * b + rnd.uniform(-0.1, 0.15)
        z = zf - 2.2 + 2.2 * ease_out_back(u, 2.2)
        g.place(x, y, z, rnd.uniform(-12, 12))
        g.expr('evil' if i % 2 else 'grin')
        g.set('earL', rot=(0, 0, 18 * math.sin(t * 14 + i)))
        g.set('earR', rot=(0, 0, -18 * math.sin(t * 14 + i)))
        if 0 < u < 1:
            g.squash(1 + 0.25 * math.sin(u * math.pi))
        elif u >= 1:
            g.squash(1 - 0.15 * math.exp(-(t - d - 0.26) * 10) * math.cos((t - d - 0.26) * 30))
        g.set('armR', rot=(-120, 0, 10)); g.set('armL', rot=(-20, 0, -30))
        g.look(0, -0.3)
    cz = zground(0, 22.4) + 0.75
    cam((0.15, 22.4 + 0.25 * t, cz), (0.0, 26.6, 2.95), 24, shake=0.02, t=t)


def shot_tower_bell(t, T, S):
    tb = TL.local('tower_bell', 2, 4)
    tl = TL.local('tower_bell', 2, 7)
    f = C['farmer']
    tx, ty = -4.5, 6.0
    climb_end = tb - 0.3
    if t < climb_end:
        p = smooth(seg(t, 0.0, climb_end))
        z = 7.25 * p
        f.place(tx, ty - 1.42 - 0.35, z, 180)
        ph = t * 7 * 2 * math.pi
        f.set('armL', rot=(-150 + 30 * math.sin(ph), 0, -10)); f.set('armR', rot=(-150 - 30 * math.sin(ph), 0, 10))
        f.set('legL', rot=(-40 - 40 * math.sin(ph), 0, 0)); f.set('legR', rot=(-40 + 40 * math.sin(ph), 0, 0))
        f.expr('scared')
        motion_lines((tx, ty - 1.9, z - 0.2), (0, 0, 1), t, n=4, length=1.4, spread=0.4)
        cz = z + 0.9
        cam((tx + 3.0, ty - 5.0, cz + 0.4), (tx, ty - 1.6, cz + 0.2), 26, t=t)
    else:
        u = t - climb_end
        hopk = seg(u, 0, 0.18)
        f.place(tx + 0.75, lerp(ty - 1.77, ty - 0.6, hopk), 7.25 + 0.6 * math.sin(math.pi * hopk), 200)
        sw = 0.0
        for k, tc in enumerate((tb, tl)):
            if t >= tc - 0.12:
                sw = math.sin((t - tc + 0.12) * 2 * math.pi * 1.7) * 34 * math.exp(-(t - tc) * 1.2)
        W['bell'].rotation_euler = (0, R(sw), 0)
        pull = math.sin((t - tb) * 2 * math.pi * 1.7) if t > tb - 0.12 else 0
        f.set('armL', rot=(-160 + 25 * pull, 0, 20)); f.set('armR', rot=(-160 + 25 * pull, 0, -20))
        f.set('hips', rot=(-10 * pull, 0, 0))
        hit = (abs(t - tb) < 0.25) or (abs(t - tl) < 0.25)
        f.expr('wince' if hit else ('shout' if t > tl else 'happy'))
        bell_c = (tx, ty, 8.1)
        for k, tc in enumerate((tb, tl)):
            burst_stars(bell_c, t, tc, n=7, r=1.6, size=0.55, seed=k)
            if 0 < t - tc < 0.5:
                for j in range(6):
                    a = j / 6 * 2 * math.pi
                    motion_lines((tx + math.cos(a) * (1.4 + (t - tc) * 3), ty - 0.3, 8.1 + math.sin(a) * (1.4 + (t - tc) * 3)),
                                 (math.cos(a), 0, math.sin(a)), t, n=1, length=0.6, spread=0.05, seed=j)
        shake = impact_shake(t, (tb, tl), 0.12, 6)
        cam((tx + 2.6, ty - 4.6, 8.9 + 0.2 * u), (tx + 0.2, ty, 8.1), 28, shake=shake, t=t)


def shot_goblin_ear(t, T, S):
    th = TL.local('goblin_ear', 3, 4)
    g = GOB[1]
    gx, gy = 1.0, 33.0
    gz = zground(gx, gy)
    g.place(gx, gy, gz, 0)
    g.idle(t, 0.5)
    # ear twitches at bell echoes
    tw = 0.0
    for te in (0.15, 0.75, 1.35):
        if t > te:
            tw += 35 * math.exp(-(t - te) * 8) * math.sin((t - te) * 45)
    g.set('earL', rot=(0, R(0) + tw, tw * 0.6))
    if t < th:
        g.expr('sleepy', blink=0.6)
        g.set('head', rot=(-8, 0, 6))
    elif t < th + 0.22:
        g.expr('shock')
        g.set('head', rot=(5, 0, 0))
    else:
        g.expr('evil', mouth_mul=1 + 0.2 * ease_out(seg(t, th + 0.2, th + 0.8)))
        g.set('head', rot=(0, 0, 0))
        g.look(0.3, 0)
    s = g.base['root'][2][0]
    head_z = gz + (0.26 + 0.38) * s
    ear = Vector((gx + 0.42 * s, gy, head_z + 0.4 * s))
    face = Vector((gx, gy, head_z + 0.32 * s))
    k = smooth(seg(t, th - 0.55, th + 0.25))
    p0 = ear + Vector((1.05, -0.75, 0.12))
    p1 = face + Vector((0.18, -1.25, 0.02))
    cam(p0.lerp(p1, k), ear.lerp(face, k), lerp(34, 40, k), dof=True, fstop=2.4)


def shot_horde_wide(t, T, S):
    rnd = random.Random(21)
    for i, g in enumerate(GOB):
        x0 = rnd.uniform(-6, 6); y0 = rnd.uniform(21.5, 31)
        x, y = goblin_charge(g, t, i, x0, y0, speed=rnd.uniform(4.2, 5.4), yaw=rnd.uniform(-12, 12))
        if i % 3 == 0:
            trail_dust(g, t, seed=i)
    cam((2.2, 14.0 - 0.8 * t, 3.4), (0.0, 22.0 - 1.5 * t, 1.8), 24, shake=0.03, t=t)


def shot_plank_pull(t, T, S):
    tY = TL.local('plank_pull', 4, 9)
    g = GOB[0]
    px = -4.62
    pidx = min(range(len(W['pickets'])), key=lambda i: abs(W['pickets'][i].location.x - px))
    pk = W['pickets'][pidx]
    gx, gy = px, 10.6
    RZ = 0.72  # standing on a rock behind the fence
    tug0, pop = tY - 0.75, tY
    if t < pop:
        lean = 0.0
        if t > tug0:
            lean = 18 * smooth(seg(t, tug0, pop - 0.1)) + 4 * math.sin(t * 40) * seg(t, tug0, pop)
        g.place(gx, gy + 0.03 * lean / 18, RZ, 0)
        g.set('hips', rot=(-lean, 0, 0))
        g.set('armL', rot=(-95 + lean * 0.5, 0, 15)); g.set('armR', rot=(-95 + lean * 0.5, 0, -15))
        g.expr('angry' if t > tug0 else 'grin')
        pk.location.z = pk.location.z + 0.08 * seg(t, tug0, pop) * abs(math.sin(t * 40))
        pk.scale = (0.32, 0.14, 1.5 * (1 + 0.08 * seg(t, tug0, pop)))
        p0 = None
    else:
        u = t - pop
        pk.location = (0, 0, -700)  # plank now in the goblin's hands
        show_prop(g, 'plank')
        fall = seg(u, 0, 0.25)
        up = seg(u, 0.55, 0.8)
        g.place(gx, gy + 0.35 * ease_out(fall), RZ, 0)
        g.set('root', rot=(-60 * ease_out(fall) * (1 - up), 0, 0))
        g.set('armR', rot=(-170 + 10 * math.sin(u * 12), 0, -10)); g.set('armL', rot=(-150, 0, 20))
        g.expr('wince' if u < 0.4 else 'grin')
        burst_stars((gx, gy - 0.1, 1.6), t, pop, n=5, r=0.8, size=0.3, seed=3)
        if up > 0:
            g.squash(1 + 0.2 * math.sin(math.pi * up))
    # background goblins also tugging
    for j, (xx, ph) in enumerate(((-6.3, 0.0), (-2.95, 1.7))):
        b = GOB[2 + j]
        b.place(xx, 10.55, 0.55, 0)
        l = 10 + 10 * math.sin(t * 9 + ph)
        b.set('hips', rot=(-l, 0, 0)); b.set('armL', rot=(-90, 0, 15)); b.set('armR', rot=(-90, 0, -15))
        b.expr('angry')
    sh = impact_shake(t, (pop,), 0.05, 8)
    cam((-3.3 + 0.1 * t, 7.6, 1.85), (-4.55, 10.6, 1.55), 30, shake=sh, t=t)


def shot_gate_bonk(t, T, S):
    tg = TL.local('gate_bonk', 5, 4)
    tb = TL.local('gate_bonk', 5, 5)
    slam = seg(t, tg - 0.32, tg)
    ang = 100 * (1 - bounce_out(slam))
    for s, h in zip((1, -1), W['gate']):
        h.rotation_euler = (0, 0, R(s * ang))
    dust_ring((0, 9.6, 0), t, tg, n=8, r=1.6, size=0.5, seed=4)
    g = GOB[4]
    gx = 0.5
    if t < tb:
        y = 10.42 + min(3.4, (tb - t) * 3.4)
        g.place(gx, y, 0, 0)
        g.run(t, 3.4, 1.1)
        g.expr('shout', mouth_mul=0.9 + 0.2 * math.sin(t * 20))
    else:
        u = t - tb
        flat = math.exp(-u * 9)
        g.place(gx, 10.42 + 0.9 * ease_out(seg(u, 0.12, 0.55)), 0.4 * math.sin(math.pi * seg(u, 0.12, 0.55)), 0)
        b = g.base['root'][2][0]
        g.p['root'].scale = (b * (1 + 0.5 * flat), b * (1 - 0.65 * flat), b * (1 + 0.3 * flat))
        fallk = ease_out(seg(u, 0.25, 0.6))
        g.set('root', rot=(-85 * fallk, 0, 0))
        g.expr('wince' if u < 0.35 else 'shock')
        g.set('armL', rot=(-160, 0, -30)); g.set('armR', rot=(-160, 0, 30))
        burst_stars((gx, 10.2, 1.0), t, tb, n=7, r=1.1, size=0.38, seed=7)
        if u > 0.45:  # dizzy stars orbiting
            hz = 0.4 + 0.25
            for k in range(3):
                a = u * 7 + k * 2.09
                fx('star', (gx + 0.45 * math.cos(a), 10.42 + 0.9 + 0.7 + 0.35 * math.sin(a), 0.45), 0.22, spin=a)
    # villagers pushing the doors (seen through the gap before it closes)
    for c, x in ((C['baker'], -1.2), (C['smith'], 1.2)):
        c.place(x * (1 + 0.5 * (1 - slam)), 9.3, 0, 180)
        c.set('armL', rot=(-90, 0, 0)); c.set('armR', rot=(-90, 0, 0)); c.set('hips', rot=(15, 0, 0))
        c.expr('determined')
    sh = impact_shake(t, (tg,), 0.06, 8) + impact_shake(t, (tb,), 0.12, 7)
    cam((2.4, 14.2, 0.85), (0.3, 10.6, 1.15), 26, shake=sh, t=t)


def shot_climb_deadpan(t, T, S):
    to = TL.local('climb_deadpan', 6, 4)
    for h, s in zip(W['gate'], (1, -1)):
        h.rotation_euler = (0, 0, 0)
    rnd = random.Random(31)
    for i in range(18):
        g = GOB[i]
        ti = i * 0.14 - 0.3
        u = t - ti
        x0 = rnd.uniform(-1.9, 1.9) if i % 3 else rnd.uniform(-6, 6)
        x1 = x0 + rnd.uniform(-1.5, 1.5)
        top = 2.55 if abs(x0) < 2.2 else 1.85
        if u < 0:
            continue
        if u < 0.55:  # hop over
            k = u / 0.55
            y = lerp(11.0, 8.6, k)
            z = lerp(0, 0, k) + 4 * (top + 0.9) * k * (1 - k)
            g.place(lerp(x0, x1, k), y, z, 0)
            g.set('root', rot=(-30 * math.sin(k * math.pi), 0, 0))
            g.set('legL', rot=(-60, 0, 0)); g.set('legR', rot=(30, 0, 0))
            g.set('armL', rot=(-160, 0, 0)); g.set('armR', rot=(-120, 0, 0))
            g.expr('cheer')
        else:
            v = u - 0.55
            y = max(5.8, 8.6 - 5.0 * v)
            side = -1 if x1 < 0.6 else 1
            xr = x1 + side * max(0.0, (8.6 - 5.0 * v) - 5.8) * -1.6
            g.place(xr, y, 0, 0 if y > 5.8 else -90 * side)
            g.run(t + i * 0.1, 3.3, 1.0)
            g.expr('shout', mouth_mul=0.8 + 0.3 * math.sin(t * 25 + i))
    f = C['farmer']
    f.place(1.45, 3.4, 0, 0)
    f.expr('deadpan', blink=1.0 if 0.0 < t - (to + 0.75) < 0.12 else 0.0)
    f.idle(t, 0.3)
    f.set('armL', rot=(0, 0, -4)); f.set('armR', rot=(0, 0, 4))
    k = smooth(seg(t, to - 0.35, to + 0.25))
    pos = Vector((1.75, 0.9, 1.35))
    tgt = Vector((0.0, 10.0, 2.6)).lerp(Vector((1.45, 3.4, 1.38)), k)
    cam(pos, tgt, lerp(28, 46, k), dof=(2.5 if k > 0.5 else None), fstop=3.5)


def shot_knights_gallop(t, T, S):
    for i, (dx, dy) in enumerate(((1.15, 0.0), (-0.15, -1.6), (2.45, -1.6))):
        y = -25 + 7.4 * t + dy
        ride(KN[i], HO[i], t, dx, y, 180, i, 2.6)
        k = KN[i]
        k.set('armR', rot=(-165 + 8 * math.sin(t * 10 + i), 0, -10))
        k.set('armL', rot=(-30, 0, 0))
        k.set('cape', rot=(55 + 15 * math.sin(t * 16 + i), 0, 0))
        k.expr('determined')
        if i == 0:
            fx('spark', Vector(k.p['root'].location) + Vector((-0.5, 0.0, 3.0)), 0.5 * abs(math.sin(t * 5)),
               spin=t * 4)
        trail_dust(HO[i], t, rate=9, size=0.45, seed=i)
    cam((2.2, -8.6, 0.32), (1.15, -17.0 + 2.5 * t, 2.2), 24, shake=0.025, t=t * 2)


def shot_knight_hero(t, T, S):
    tsw = TL.local('knight_hero', 8, 3)
    k, h = KN[0], HO[0]
    ride(k, h, t, 1.0, -4.2, -40, gallop=False)
    h.set('head', rot=(-6 * math.sin(t * 3), 0, 0)); h.set('tail', rot=(20 * math.sin(t * 5), 0, 0))
    raise_k = ease_out_back(seg(t, tsw - 0.45, tsw - 0.05), 2.2)
    dip = 25 * math.sin(math.pi * seg(t, tsw - 0.7, tsw - 0.45))
    k.set('armR', rot=(-40 + dip - 135 * raise_k, 0, -8))
    k.set('armL', rot=(-20, 0, -15))
    k.set('cape', rot=(35 + 10 * math.sin(t * 7), 0, 0))
    k.set('head', rot=(8, 0, 0))
    if t > tsw - 0.05:
        bpy.context.view_layer.update()
        tip = k.p['sword'].matrix_world @ Vector((0, 0, 1.05))
        u = t - (tsw - 0.05)
        fx('spark', tip, 1.1 * math.sin(math.pi * clamp(u / 0.5)) + 0.001, spin=u * 3)
    # sneaky goblin behind the horse
    g = GOB[5]
    g.place(0.3, -3.0 + 0.2 * t, 0, -40)
    g.expr('grin')
    g.set('legL', rot=(20 * math.sin(t * 8), 0, 0)); g.set('legR', rot=(-20 * math.sin(t * 8), 0, 0))
    g.set('armL', rot=(-60, 0, -20)); g.set('armR', rot=(-60, 0, 20))
    g.set('hips', rot=(25, 0, 0))
    g.look(-0.6, 0)
    cam((2.9 - 0.1 * t, -6.6 + 0.12 * t, 1.25), (1.0, -4.2, 2.55), 28, t=t)


def shot_horses_stolen(t, T, S):
    for i, x in enumerate((-0.7, 0.95, 2.6)):
        k = KN[i]
        k.place(x, -6.5, 0, 0)
        k.set('visor', rot=(-110, 0, 0))
        blink = 1.0 if 0.0 < t - (0.75 + 0.1 * i) < 0.1 else 0.0
        k.expr('blank', blink=blink)
        k.set('armR', rot=(5, 0, 5)); k.set('armL', rot=(0, 0, -5))
        k.p['sword'].rotation_euler = (R(-160 * (1 - ease_in(seg(t, 1.1 + 0.15 * i, 1.35 + 0.15 * i)))), 0, 0) \
            if i == 1 else k.p['sword'].rotation_euler
        k.idle(t, 0.2, i)
        k.set('cape', rot=(5 * math.sin(t * 2 + i), 0, 0))
        h = HO[i]
        y = -4.4 + 6.5 * t
        ride(GOB[6 + i], h, t, x + 0.4 * math.sin(t * 2 + i), y, 180, i, 2.7)
        gb = GOB[6 + i]
        gb.set('armL', rot=(-170 + 20 * math.sin(t * 12 + i), 0, -20)); gb.set('armR', rot=(-150, 0, 20))
        gb.set('head', rot=(0, 0, 150 if i != 1 else -150))
        gb.expr('cheer')
        trail_dust(h, t, rate=9, size=0.4, seed=i)
    cam((0.95, -12.6 + 0.25 * t, 1.5), (0.95, -5.8, 1.4), 30, t=t)


def tv_room(t, viewer=True):
    b = C['baker']
    b.place(OX - 1.05, -1.35, 0.3, 180)
    b.set('legL', rot=(-90, 0, 0)); b.set('legR', rot=(-90, 0, 0))
    b.set('armL', rot=(-40, 0, -10)); b.set('armR', rot=(-40, 0, 10))
    b.idle(t, 0.4)


def shot_tv_wide(t, T, S):
    tH = TL.local('tv_wide', 9, 5)
    tv_room(t)
    b = C['baker']
    if t > tH:
        jerk = ease_out_back(seg(t, tH, tH + 0.25))
        b.set('head', rot=(-12 * jerk, 0, 8 * jerk))
        b.set('hips', rot=(-8 * jerk, 0, 0))
    cam((OX + 0.35 + 0.04 * t, -3.7 + 0.25 * t, 1.95), (OX - 0.75, 1.51, 1.6), 28, t=t)


def shot_tv_close(t, T, S):
    tv_room(t)
    cam((OX - 0.5 - 0.03 * t, -1.45 + 0.15 * t, 1.78), (OX - 0.6, 1.51, 1.74), 32, t=t)


def shot_tvfeed(t, T, S):
    """News footage shown on the TV (rendered separately, composited onto the key screen)."""
    tE = TL.wt(9, 6) - TL.SHOT_BY_NAME['tv_wide']['t0']
    xm = 22 + 5.0 * t
    for i, (dx, y) in enumerate(((0.0, -1.0), (-2.4, 0.6), (-4.6, -0.4))):
        x = xm + dx
        ride(GOB[6 + i], HO[i], t, x, y, 90, i, 2.6)
        gb = GOB[6 + i]
        gb.expr('cheer')
        gb.set('armL', rot=(-170 + 20 * math.sin(t * 12 + i), 0, -20))
        if i == 0 and t > tE:
            gb.set('head', rot=(0, 0, -70))
            gb.set('armR', rot=(-160, 0, 40 + 30 * math.sin(t * 14)))
        trail_dust(HO[i], t, rate=9, size=0.45, seed=i)
    cam((xm - 1.0, -9.5, 2.4), (xm - 1.2, 0, 1.4), 34, shake=0.06, t=t * 1.5)


def shot_farmer_bigger(t, T, S):
    tB = TL.local('farmer_bigger', 10, 4)
    f = C['farmer']
    f.place(0, -3, 0, 0)
    f.expr('determined' if t < tB else 'shout')
    f.set('armL', rot=(0, 0, 40)); f.set('armR', rot=(0, 0, -40))  # fists on hips
    f.set('handL', rot=(0, 0, 0))
    if t > tB:
        k = ease_out_back(seg(t, tB, tB + 0.2))
        f.set('hips', rot=(12 * k, 0, 0)); f.set('head', rot=(-6 * k, 0, 0))
        f.set('armR', rot=(-150 * k, 0, -40 + 30 * k))
    f.idle(t, 0.4) if t < tB else None
    z = ease_out(seg(t, tB, tB + 0.12), 2)
    sh = impact_shake(t, (tB,), 0.05, 6)
    cam((0.45, -5.4 + 0.08 * t, 0.85), (0.0, -3.0, 1.35), lerp(32, 58, z), shake=sh, t=t, dof=True, fstop=4)


def shot_stomp(t, T, S):
    ts = [TL.local('stomp', 10, 6 + k) for k in range(3)]
    f = C['farmer']
    f.place(0, -3, 0, 0)
    f.expr('shout')
    lift = 0.0
    hits = []
    for k, tk in enumerate(ts):
        a = seg(t, tk - 0.2, tk - 0.04)
        if tk - 0.2 < t < tk:
            lift = math.sin(a * math.pi / 2)
        hits.append(tk)
    side = 'legR'
    f.set(side, rot=(-85 * lift, 0, 0))
    f.set('armL', rot=(-150, 0, -30)); f.set('armR', rot=(-150, 0, 30))
    f.set('hips', loc=(0, 0, 0.12 * lift))
    for k, tk in enumerate(ts):
        if 0 <= t - tk < 0.18:
            f.squash(1 - 0.22 * math.sin(math.pi * (t - tk) / 0.18))
        dust_ring((0, -3, 0), t, tk, n=10, r=1.2, size=0.55, seed=k)
    for i, s in enumerate(W['stalls']):  # world jumps on each stomp
        j = sum(0.25 * math.exp(-(t - tk) * 12) * abs(math.sin((t - tk) * 30)) for tk in ts if t > tk)
        b = W['stall_base'][i]
        s.location = (b[0], b[1], b[2] + j)
    sh = impact_shake(t, ts, 0.14, 7)
    cam((1.6, -8.8 + 0.2 * t, 0.5), (0.0, -3.0, 1.1), 24, shake=sh, t=t)


def ghill_open(amount, t):
    for s, p in zip((1, -1), W['ghill_halves']):
        jitter = 1.5 * math.sin(t * 40 + s) * (1 if 0 < amount < 1 else 0)
        p.location = (s * (7.0 + 6.0 * amount), 0, 0)
        p.rotation_euler = (0, R(s * (12 * amount + jitter)), 0)


def shot_hill_opens(t, T, S):
    o = ease_in(seg(t, 0.2, T), 1.6) * 0.75
    ghill_open(o, t)
    gx, gy = -24, 22
    for k in range(10):
        ph = (t * 1.5 + k * 0.1) % 1.0
        if t > 0.2:
            fx('dust', (gx + random.Random(k).uniform(-1.5, 1.5), gy + random.Random(k + 9).uniform(-6, 6),
                        0.5 + ph * 4), (1 - ph) * 1.2 + 0.01, face=False)
    for i, (x, y) in enumerate(((-14.6, 9.6), (-13.4, 10.3))):
        g = GOB[10 + i]
        g.place(x, y, zground(x, y), 0)
        g.face_towards(gx, gy)
        g.expr('shock' if t > 0.4 else 'grin')
        g.set('armL', rot=(-150, 0, -20)); g.set('armR', rot=(-150, 0, 20))
        g.squash(1 + 0.05 * math.sin(t * 50))
    C['giant'].place(gx, gy, zground(gx, gy) - 14 + 3 * o, 200)
    sh = 0.05 + 0.12 * o
    cam((-12.0, 6.5, 2.8), (-24.0, 22.0, 4.5 + 2 * o), 26, shake=sh, t=t * 2)


def shot_giant_rises(t, T, S):
    gx, gy = -24, 22
    ghill_open(0.75 + 0.25 * ease_out(seg(t, 0, 0.4)), t + 5)
    g = C['giant']
    rise = ease_out(seg(t, 0.0, T * 0.85), 2.2)
    gz = zground(gx, gy) - 11 + 11 * rise
    g.place(gx, gy, gz, 0)
    g.face_towards(-19.5, 11.5)
    stretch = smooth(seg(t, 0.3, 1.0))
    g.set('armL', rot=(-175 * stretch, 0, -20 * stretch)); g.set('armR', rot=(-175 * stretch, 0, 20 * stretch))
    g.expr('yawn' if t < T - 0.3 else 'sleepy', mouth_mul=0.6 + 0.6 * stretch)
    g.set('head', rot=(-12 * stretch, 0, 6 * math.sin(t * 2)))
    for k in range(12):
        ph = (t * 1.2 + k / 12) % 1.0
        a = k / 12 * 6.28
        fx('dust', (gx + math.cos(a) * (5 + ph * 3), gy + math.sin(a) * (5 + ph * 3), 0.5 + ph * 2.5),
           (1 - ph) * 1.6 + 0.01, face=False)
    sh = 0.14 * (1 - 0.5 * rise)
    cam((-15.5, 6.5, 1.6), (-24.0, 22.0, 6 + 4 * rise), 24, shake=sh, t=t * 2)


def shot_kick(t, T, S):
    tk = TL.local('kick', 12, 1)
    tg = TL.local('kick', 12, 4)
    g = C['giant']
    gx, gy = -10.0, 23.0
    g.place(gx, gy, zground(gx, gy), 0)
    g.face_towards(-2, 17)
    g.expr('angry' if t < tk else 'smug')
    back = smooth(seg(t, tk - 0.5, tk - 0.08))
    fwd = ease_out(seg(t, tk - 0.08, tk + 0.08), 2)
    ret = smooth(seg(t, tk + 0.4, tk + 0.9))
    leg = 40 * back * (1 - fwd) - 95 * fwd * (1 - ret)
    g.set('legR', rot=(leg, 0, 0))
    g.set('hips', rot=(-10 * fwd * (1 - ret), 0, 0))
    g.set('armL', rot=(-40 * fwd, 0, -30)); g.set('armR', rot=(30 * fwd, 0, 30))
    if abs(t - tk) < 0.25:
        bpy.context.view_layer.update()
    rnd = random.Random(41)
    launch_dir = Vector((0.35, 1.0, 0)).normalized()
    for i in range(12):
        gb = GOB[i]
        x0, y0 = -5.5 + rnd.uniform(-2.2, 2.2), 19.0 + rnd.uniform(-2.0, 1.5)
        if t < tk:
            gb.place(x0, y0, zground(x0, y0), 0)
            gb.face_towards(gx, gy)
            gb.run(t + i * 0.1, 3.0, 0.5)
            gb.expr('shout', mouth_mul=0.8 + 0.3 * math.sin(t * 20 + i))
            gb.set('armR', rot=(-120, 0, 10))
        else:
            u = t - tk - rnd.uniform(0, 0.08)
            if u < 0:
                u = 0
            if t >= tg + 0.05:
                continue
            v = Vector((rnd.uniform(-3, 5), rnd.uniform(16, 24), rnd.uniform(18, 25)))
            p = Vector((x0, y0, zground(x0, y0))) + v * u + Vector((0, 0, -3.5 * u * u))
            gb.place(p.x, p.y, p.z, rnd.uniform(0, 360))
            gb.set('root', rot=(u * rnd.uniform(500, 900), u * rnd.uniform(-400, 400), 0))
            gb.expr('shock')
            gb.set('armL', rot=(-170, 0, -40)); gb.set('armR', rot=(-170, 0, 40))
            gb.set('legL', rot=(-40, 0, -20)); gb.set('legR', rot=(40, 0, 20))
        # twinkle out
        if t >= tg - 0.02:
            u = t - tk - 0.04
            v = Vector((rnd.uniform(-3, 5), rnd.uniform(16, 24), rnd.uniform(18, 25)))
            up = tg - tk
            p = Vector((x0, y0, zground(x0, y0))) + v * up + Vector((0, 0, -3.5 * up * up))
            w = t - tg + 0.02 - i * 0.025
            if 0 < w < 0.45:
                fx('spark', p, 3.2 * math.sin(math.pi * w / 0.45), spin=w * 8 + i)
    if tk <= t < tk + 0.35:
        motion_lines(Vector((gx + 3, gy - 3, 2.5)), (0.6, 1, 0.6), t, n=6, length=3.0, spread=1.6, thick=0.12)
    tilt = smooth(seg(t, tk, tk + 0.9))
    sh = impact_shake(t, (tk,), 0.25, 6)
    cam((11.0 - 1 * tilt, 4.5, 3.5 + 1.5 * tilt), Vector((-6.0, 20.0, 6.0)).lerp(Vector((-4.0, 26.0, 11.0)), tilt),
        20, shake=sh, t=t)


def whip_window():
    tthe = TL.local('king_low', 13, 2)
    return tthe - 0.42, tthe - 0.12


def shot_king_low(t, T, S):
    tthe = TL.local('king_low', 13, 2)
    w0, w1 = whip_window()
    wk = smooth(seg(t, w0, w1))
    k = C['king']
    if wk < 0.5:
        g = C['giant']
        gx, gy = -10.0, 23.0
        g.place(gx, gy, zground(gx, gy), 0)
        g.face_towards(-4, 7)
        g.expr('happy')
        g.set('armL', rot=(-60 + 20 * math.sin(t * 12), 0, 40)); g.set('armR', rot=(-60 - 20 * math.sin(t * 12), 0, -40))
    else:
        set_daylight('dusk')
    kx, ky = 0.0, 31.0
    walk_t = max(0.0, t - tthe + 0.15)
    ky = ky - 0.9 * walk_t
    k.place(kx, ky, zground(kx, ky), 0)
    step = math.sin(walk_t * 2 * math.pi * 1.4)
    k.set('legL', rot=(30 * step, 0, 0)); k.set('legR', rot=(-30 * step, 0, 0))
    k.set('hips', loc=(0, 0, 0.04 * abs(step)), rot=(-6, 0, 5 * step))
    k.set('armL', rot=(0, 0, 45)); k.set('armR', rot=(0, 0, -45))
    k.set('cape', rot=(20 + 8 * math.sin(t * 6), 0, 0))
    k.expr('evil')
    k.look(0, -0.3)
    for i in range(6):
        gb = GOB[12 + i]
        x = (-4.5, -2.8, -1.4, 1.4, 2.8, 4.5)[i]
        y = 33.5 + abs(x) * 0.3
        gb.place(x, y, zground(x, y), 0)
        gb.expr('cheer')
        gb.set('armL', rot=(-170 + 15 * math.sin(t * 10 + i), 0, -20)); gb.set('armR', rot=(-170, 0, 20))
        gb.squash(1 + 0.08 * math.sin(t * 14 + i))
    p_g = (Vector((-3.5, 8.5, 6.5)), Vector((-10.0, 23.0, 11.0)), 30)
    p_k = (Vector((0.35, 27.4 + 0.15 * t, zground(0.35, 27.4) + 0.3)), Vector((0.0, 30.0, zground(0, 30) + 1.9)), 24)
    pos = p_g[0].lerp(p_k[0], wk); tgt = p_g[1].lerp(p_k[1], wk)
    steps = [tthe + 0.15 + n / 1.4 / 2 for n in range(6)]
    sh = impact_shake(t, [s for s in steps if s > tthe], 0.03, 9)
    cam(pos, tgt, lerp(p_g[2], p_k[2], wk), shake=sh, t=t)


def shot_king_attitude(t, T, S):
    set_daylight('dusk')
    tH = TL.local('king_attitude', 13, 9)
    k = C['king']
    kx, ky = 0.0, 29.3
    k.place(kx, ky, zground(kx, ky), 0)
    s = k.base['root'][2][0]
    head_top = zground(kx, ky) + (0.26 + 0.38 + 0.6) * s
    k.p['crown'].rotation_euler = (0, R(-16 + 6 * math.sin(t * 9)), R(8))
    for i in range(6):
        gb = GOB[12 + i]
        x = (-4.5, -2.8, -1.4, 1.4, 2.8, 4.5)[i]
        y = 32.5 + abs(x) * 0.3
        gb.place(x, y, zground(x, y), 0)
        gb.expr('cheer')
        gb.set('armL', rot=(-170 + 15 * math.sin(t * 10 + i), 0, -20)); gb.set('armR', rot=(-170, 0, 20))
    if t < tH:
        k.expr('smug')
        k.look(0, 0.7)
        cam((0.3, ky - 2.1, head_top + 0.05), (0.05, ky, head_top - 0.15), 40, t=t, dof=True, fstop=3.5)
    else:
        u = t - tH
        puff = ease_out_back(seg(u, 0, 0.25), 2.5)
        k.squash(1 + 0.18 * puff, base=s * (1 + 0.12 * puff))
        k.set('hips', scale=(1 + 0.25 * puff, 1 + 0.2 * puff, 1))
        k.set('armL', rot=(0, 0, 50)); k.set('armR', rot=(0, 0, -50))
        k.set('head', rot=(-14 * puff, 0, 0))
        k.expr('evil', mouth_mul=1.2)
        burst_stars((kx, ky - 0.4, head_top + 0.3), t, tH, n=8, r=1.4, size=0.35, seed=12)
        sh = impact_shake(t, (tH,), 0.12, 6)
        cam((0.55, ky - 2.6 - 0.2 * u, zground(0.55, ky - 2.6) + 0.35), (0.0, ky, zground(kx, ky) + 1.5), 24, shake=sh, t=t)


def shot_grandma(t, T, S):
    tG = TL.local('grandma', 14, 2)
    tT = TL.local('grandma', 14, 6)
    gm = C['grandma']
    gx, gy = -6.2, -0.75
    gm.place(gx, gy, 0, 0)
    show_prop(gm, 'teacup')
    down = smooth(seg(t, tT - 0.5, tT))
    gm.set('armR', rot=(lerp(-125, -62, down), 0, lerp(-35, 0, down)))
    gm.set('armL', rot=(0, 0, -6))
    gm.set('head', rot=(lerp(8, -4, down), 0, 0))
    gm.expr('determined' if t < tT else 'angry')
    gm.look(0, -0.1 * down)
    # glint
    if t > tG - 0.05:
        u = t - tG + 0.05
        bpy.context.view_layer.update()
        lens_p = gm.p['glasses'].matrix_world @ Vector((-0.17, -0.06, 0.06))
        fx('spark', lens_p, 0.42 * math.sin(math.pi * clamp(u / 0.5)) + 0.001, spin=u * 5)
    if abs(t - tT) < 0.3 and t > tT:
        burst_stars((gx - 0.12, gy - 0.9, 0.95), t, tT, n=4, r=0.25, size=0.08, kind='spark', seed=2)
    k = smooth(seg(t, tG + 0.3, tT - 0.15))
    p0, t0 = Vector((gx - 0.05, gy - 1.55, 1.36)), Vector((gx, gy, 1.3))
    p1, t1 = Vector((gx + 0.55, gy - 2.85, 1.25)), Vector((gx, gy - 0.4, 1.0))
    cam(p0.lerp(p1, k) + Vector((0, 0.04 * t, 0)), t0.lerp(t1, k), lerp(44, 32, k), dof=True, fstop=lerp(2.0, 4.0, k))


ARMY = [('grandma', 0.0, 0.0, 'pan'), ('farmer', -1.5, -1.2, 'pitchfork'), ('baker', 1.5, -1.0, 'pan'),
        ('smith', -2.8, -2.4, 'hammer'), ('v0', 2.7, -2.2, 'broom'), ('v1', -0.6, -2.6, 'pitchfork'),
        ('v2', 0.9, -3.3, 'pan'), ('v3', -2.0, -3.8, 'broom')]


def army(t, y0, speed, yaw=180, faces='angry'):
    for i, (nm, dx, dy, prop) in enumerate(ARMY):
        c = C[nm]
        y = y0 + speed * t - dy if yaw == 180 else y0 - speed * t + dy
        c.place(dx, y, 0, yaw)
        c.run(t + i * 0.17, 2.8, 1.0)
        c.set('armR', rot=(-165 + 15 * math.sin(t * 12 + i), 0, 10))
        show_prop(c, prop)
        c.expr(faces if nm != 'grandma' else 'angry', mouth_mul=1.0 + 0.3 * math.sin(t * 15 + i))
        if i % 2 == 0:
            trail_dust(c, t, seed=i)


def shot_charge_track(t, T, S):
    for h, s in zip(W['gate'], (1, -1)):
        h.rotation_euler = (0, 0, R(s * 100))
    gy = -5.0 + 5.2 * t
    army(t, -5.0, 5.2, faces='shout')
    for i, x in enumerate((-3.6, 3.6)):
        k = KN[i]
        k.place(x, gy - 1.5 - 5.2 * 0 + (0.0), 0, 180)
        k.run(t + i * 0.3, 2.6, 1.0)
        k.set('armR', rot=(-165, 0, 10))
        k.set('cape', rot=(50 + 10 * math.sin(t * 14 + i), 0, 0))
    cam((0.4, gy - 5.6, 1.7), (0.0, gy + 7.0, 1.3), 24, shake=0.04, t=t * 2)


def shot_epic_wide(t, T, S):
    for h, s in zip(W['gate'], (1, -1)):
        h.rotation_euler = (0, 0, R(s * 100))
    army(t, 6.5, 5.0, faces='shout')
    for i, x in enumerate((-1.3, 1.3, 0.0)):
        k = KN[i]
        y = 1.6 - 0.9 * (i == 2) + 5.0 * t
        k.place(x, y, 0, 180)
        k.run(t + i * 0.3, 2.6, 1.0)
        k.set('armR', rot=(-165, 0, 10)); k.set('cape', rot=(50 + 10 * math.sin(t * 14 + i), 0, 0))
        k.expr('shout')
    g = C['giant']
    gy = -2.0 + 3.5 * t
    g.place(-11.5, gy, 0, 180)
    g.walk(t, 1.3, 0.7)
    g.set('armR', rot=(-160, 0, 20))
    g.expr('angry')
    rnd = random.Random(51)
    for i in range(10):
        gb = GOB[i]
        x0, y0 = rnd.uniform(-4.5, 4.5), rnd.uniform(11.5, 14.5)
        goblin_charge(gb, t, i, x0, y0, speed=6.0, yaw=180 + rnd.uniform(-20, 20), face='shock', spear_up=False)
        gb.set('armL', rot=(-170, 0, -30)); gb.set('armR', rot=(-170, 0, 30))
        gb.set('head', rot=(0, 0, 160))
    steps = [n / 1.3 / 2 for n in range(6)]
    sh = 0.03 + impact_shake(t, steps, 0.08, 9)
    cam((2.5, 22.5 - 0.5 * t, 6.8), (0.0, 10.0, 2.0), 22, shake=sh, t=t)


def shot_goblins_flee(t, T, S):
    rnd = random.Random(61)
    for i in range(16):
        gb = GOB[i]
        x0, y0 = rnd.uniform(-5, 5), rnd.uniform(21.5, 27)
        goblin_charge(gb, t, i, x0, y0, speed=rnd.uniform(6, 7.5), yaw=180 + rnd.uniform(-15, 15), face='shock',
                      spear_up=False, freq=3.8)
        gb.set('armL', rot=(-170 + 30 * math.sin(t * 20 + i), 0, -30)); gb.set('armR', rot=(-170, 0, 30))
        if i % 4 == 0:
            trail_dust(gb, t, seed=i)
    k = C['king']
    x, y = goblin_charge(k, t, 0, 0.6, 22.5, speed=6.2, yaw=180, face='shock', spear_up=False, freq=3.6)
    k.set('armL', rot=(-170, 0, -30)); k.set('armR', rot=(-170, 0, 30))
    pop = seg(t, 0.35, 1.2)
    k.p['crown'].location = (0.06, -0.3 * pop, 0.6 + 2.2 * pop - 2.6 * pop * pop)
    k.p['crown'].rotation_euler = (R(500 * pop), R(-16), R(8))
    k.set('head', rot=(0, 0, 25))
    cam((1.6, 18.0 + 1.2 * t, 4.6), (0.0, 29.0 + 3 * t, 1.6), 26, shake=0.02, t=t)


def shot_saved_cheer(t, T, S):
    for i, (nm, dx, dy, prop) in enumerate(ARMY):
        c = C[nm]
        x, y = dx * 1.1, -3.0 + dy * 0.6
        hop_ = hop(t + i * 0.13, 0.42, 0.35)
        c.place(x, y, hop_, 0)
        c.set('armL', rot=(-165 + 15 * math.sin(t * 14 + i), 0, -25)); c.set('armR', rot=(-170, 0, 25))
        c.set('legL', rot=(-20 * (hop_ > 0.05), 0, 0))
        show_prop(c, prop)
        c.expr('cheer')
    for i, x in enumerate((-4.6, 4.6)):
        k = KN[i]
        k.place(x, -1.6, hop(t + i * 0.2, 0.5, 0.3), 0)
        k.set('visor', rot=(-110, 0, 0)); k.expr('cheer')
        k.set('armR', rot=(-170, 0, 10)); k.set('armL', rot=(-170, 0, -10))
    g = C['giant']
    g.place(-3.5, 9.5, 0, -10)
    g.expr('happy')
    g.set('armR', rot=(-150 + 15 * math.sin(t * 6), 0, 20))
    g.set('head', rot=(0, 0, 6 * math.sin(t * 4)))
    rnd = random.Random(71)
    for i in range(48):
        x, y = rnd.uniform(-6, 6), rnd.uniform(-6, 2)
        z = 6.5 - ((t * rnd.uniform(1.8, 3.0) + rnd.random() * 3) % 6.5)
        fx('conf', (x + 0.3 * math.sin(t * 4 + i), y, z), 0.13, face=False, rot=(t * 7 + i, t * 5, i))
    cam((0.6, -9.6 + 0.3 * t, 1.6), (0.0, -2.6, 2.2), 24, t=t)


def shot_party_night(t, T, S):
    set_daylight('night')
    W['party'].location = (0, -3.5, 0)
    for i, fl in enumerate(W['flames']):
        s = [1.4, 1.0, 0.6][i] * (1 + 0.12 * math.sin(t * 17 + i * 2))
        fl.scale = (s, s, s * 1.8 * (1 + 0.1 * math.sin(t * 23 + i)))
    for i, lo in enumerate(W['lanterns']):
        lo.rotation_euler = (0, R(10 * math.sin(t * 3 + i)), 0)
    names = [a[0] for a in ARMY]
    n = len(names)
    for i, nm in enumerate(names):
        c = C[nm]
        a = i / n * 2 * math.pi + t * 0.9
        x, y = math.cos(a) * 3.4, -3.0 + math.sin(a) * 3.4
        c.place(x, y, hop(t + i * 0.1, 0.38, 0.22), 0)
        c.face_towards(0, -3)
        c.p['root'].rotation_euler.z += math.pi / 2
        c.set('armL', rot=(-160 + 40 * math.sin(t * 9 + i), 0, -30)); c.set('armR', rot=(-160 - 40 * math.sin(t * 9 + i), 0, 30))
        c.set('hips', rot=(0, 15 * math.sin(t * 6 + i), 0))
        c.expr('cheer')
    for i, x in enumerate((-6.5, 6.5)):
        k = KN[i]
        k.place(x, -0.5, hop(t + i * 0.3, 0.4, 0.25), 0)
        k.set('visor', rot=(-110, 0, 0)); k.expr('happy')
        k.set('armL', rot=(-170, 0, -20 + 20 * math.sin(t * 8))); k.set('armR', rot=(-170, 0, 20 - 20 * math.sin(t * 8)))
    g = C['giant']
    g.place(-2, 9, 0, -10)
    g.expr('happy')
    g.set('hips', rot=(0, 10 * math.sin(t * 4), 0))
    g.set('armL', rot=(-150, 0, -20 + 25 * math.sin(t * 4))); g.set('armR', rot=(-150, 0, 20 + 25 * math.sin(t * 4)))
    rnd = random.Random(81)
    for i in range(30):
        fx('nstar', (rnd.uniform(-60, 60), rnd.uniform(60, 90), rnd.uniform(15, 50)),
           (0.6 + 0.3 * math.sin(t * 5 + i)) * rnd.uniform(0.8, 1.6), spin=0.3)
    a = R(-18 + 18 * t / T)
    ctr = Vector((0, -3.0, 1.6))
    pos = ctr + Vector((math.sin(a) * 7.5, -math.cos(a) * 7.5, 4.6))
    cam(pos, ctr + Vector((0, 1.0, 0.6)), 22, t=t)


def shot_wake_up(t, T, S):
    set_daylight('morning')
    f = C['farmer']
    bx, by = OX + 2.6, 0.4
    f.place(bx, by + 0.45, 0.825 - 0.42, 0)
    f.set('legL', rot=(-90, 0, 0)); f.set('legR', rot=(-90, 0, 0))
    sit = ease_out_back(seg(t, 0.15, 0.55), 1.6)
    f.set('hips', rot=(-88 * (1 - sit), 0, 0))
    st = smooth(seg(t, 0.45, 0.9)) * (1 - smooth(seg(t, 1.05, 1.3)))
    f.set('armL', rot=(-170 * st, 0, -25 * st)); f.set('armR', rot=(-170 * st, 0, 25 * st))
    if t < 1.15:
        f.expr('yawn' if t > 0.4 else 'sleepy', mouth_mul=0.5 + st)
    else:
        f.expr('scared')
        f.set('head', rot=(0, 0, 50 * ease_out(seg(t, 1.15, 1.3))))
        f.look(0.9, 0)
    W['blanket'].location = (0, -0.35 + 0.05 * sit, 0.86)
    cam((bx + 0.6, by - 2.6 + 0.1 * t, 1.6), (bx, by + 0.6, 1.15), 28, t=t)


drum_beats = TL.drum_beats


def shot_drums_forest(t, T, S):
    set_daylight('morning')
    beats = [b - S['t0'] for b in drum_beats(S['t0'], S['t0'] + S['dur'] + 2)]
    pulse = sum(math.exp(-(t - b) * 14) for b in beats if t >= b)
    for i, tr in enumerate(W['drum_trees']):
        b = W['tree_base'][i]
        k = 1 + 0.06 * pulse * (1 if i % 2 else 0.7)
        tr.scale = (b[0] * k, b[1] * k, b[2] * (1 + 0.1 * pulse))
    for j in range(8):
        on = seg(t, 0.15 + j * 0.16, 0.25 + j * 0.16)
        x = -9 + j * 2.6 + (0.6 if j % 2 else 0)
        z = 0.9 + 0.5 * ((j * 7) % 3) / 2
        x = x * 0.55
        y = 31.0
        z = z + 0.4
        blink = 0.2 if (t * 3 + j * 0.37) % 1.0 < 0.06 else 1.0
        for s in (-0.26, 0.26):
            fx('eye', (x + s, y, z), 1.0, face=False, aspect=(0.3 * on, 0.05, 0.16 * on * blink), rot=(0, R(-12 * s / 0.26), 0))
    sh = impact_shake(t, beats, 0.04, 10)
    cam((0.4, 24.0 + 0.6 * t, zground(0.4, 24) + 1.2), (0.0, 31.0, 1.4), 32, shake=sh, t=t)


SHOT_FUNCS = {n[len('shot_'):]: f for n, f in globals().items() if n.startswith('shot_')}


def setup_frame(f, mode='main'):
    reset_all()
    if mode == 'feed':
        s = TL.SHOT_BY_NAME['tv_wide']
        t = (f - s['f0']) / FPS
        shot_tvfeed(t, 0, s)
    else:
        s = TL.shot_at(f)
        t = (f - s['f0']) / FPS
        SHOT_FUNCS[s['name']](t, s['dur'], s)
    _flush_fx()
    sync_visibility()
    return s


def _descendants(o):
    out = [o]
    for ch in o.children:
        out += _descendants(ch)
    return out


def sync_visibility():
    """Parked characters are excluded from rendering (toggled only when their state changes)."""
    for c in list(C.values()) + GOB + KN + HO:
        if not hasattr(c, '_objs'):
            c._objs = _descendants(c.p['root'])
            c._vis = True
        vis = c.p['root'].location.z > -500
        if vis != c._vis:
            for o in c._objs:
                o.hide_render = not vis
            c._vis = vis
