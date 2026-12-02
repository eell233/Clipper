"""The low-poly village world, lighting rig and interior set."""
import math, random
from gfx import *
from chars import R

W = {}  # handles to animated world objects

GRASS = '#6cc644'


def terrain_h(x, y):
    """Flat village plateau, rolling hills around it."""
    d = math.hypot(x * 0.9, (y + 2) * 1.0)
    f = smooth((d - 24) / 26)
    h = (math.sin(x * 0.11) * 1.6 + math.sin(y * 0.09 + 1.3) * 1.8 + math.sin((x + y) * 0.05) * 2.4 + 2.5) * f
    # far ring rises a little more
    h += smooth((d - 70) / 60) * 10
    # north ridge where the goblins pop up (y ~ 24)
    h += 2.6 * math.exp(-((y - 25) / 4.0) ** 2) * smooth((40 - abs(x)) / 20)
    # river bed to the south
    h -= 0.9 * math.exp(-((y + 21) / 1.8) ** 2)
    return h


def tree(x, y, kind=0, s=1.0, rnd=None):
    z = terrain_h(x, y)
    trunk = mat('#8a5a2b')
    greens = ['#2e9e3e', '#3cb043', '#228b3b', '#4cc24a', '#1f7a35']
    g = mat(greens[rnd.randrange(len(greens))] if rnd else greens[0])
    root = empty('tree', loc=(x, y, z), rot=(0, 0, rnd.uniform(0, 6.28) if rnd else 0), scale=s)
    obj('cyl6', (0.35, 0.35, 1.2), (0, 0, 0.6), m=trunk, parent=root)
    if kind == 0:  # pine stack
        obj('cone6', (2.2, 2.2, 1.8), (0, 0, 1.7), m=g, parent=root)
        obj('cone6', (1.7, 1.7, 1.6), (0, 0, 2.6), m=g, parent=root)
        obj('cone6', (1.1, 1.1, 1.3), (0, 0, 3.4), m=g, parent=root)
    else:  # round
        obj('ico1', (2.3, 2.3, 2.2), (0, 0, 2.2), m=g, parent=root)
        obj('ico1', (1.3, 1.3, 1.2), (0.6, 0.3, 3.1), m=g, parent=root)
    return root


def cottage(x, y, yaw=0, w=4.0, d=3.4, h=2.4, wall='#fff1d6', roof='#d9a441', door='#8a4b22'):
    z = terrain_h(x, y)
    root = empty('cottage', loc=(x, y, z), rot=(0, 0, R(yaw)))
    obj('cube', (w, d, h), (0, 0, h / 2), m=mat(wall), parent=root)
    # timber frame accents
    beam = mat('#7a4a22')
    for sx in (-1, 1):
        obj('cube', (0.18, 0.18, h), (sx * (w / 2), -d / 2, h / 2), m=beam, parent=root)
        obj('cube', (0.18, 0.18, h), (sx * (w / 2), d / 2, h / 2), m=beam, parent=root)
    obj('cube', (w + 0.1, 0.2, 0.18), (0, -d / 2 - 0.01, h), m=beam, parent=root)
    # thatched roof (prism, ridge along x) with chunky layered look
    rm = mat(roof)
    obj('prism', (w + 0.8, d + 1.0, 1.9), (0, 0, h - 0.05), m=rm, parent=root)
    obj('prism', (w + 0.9, d + 1.15, 0.5), (0, 0, h - 0.15), m=mat('#c48a30'), parent=root)
    obj('cube', (0.6, 0.6, 1.4), (w * 0.28, 0.5, h + 1.2), m=mat('#a9a9a9'), parent=root)  # chimney
    obj('cube', (0.9, 0.12, 1.6), (-w * 0.18, -d / 2 - 0.05, 0.8), m=mat(door), parent=root)
    obj('cubeb', (0.1, 0.08, 0.1), (-w * 0.18 + 0.3, -d / 2 - 0.12, 0.8), m=mat('#ffc21a'), parent=root)
    for wx in (w * 0.22,):
        obj('cube', (0.85, 0.12, 0.75), (wx, -d / 2 - 0.04, 1.35), m=mat('#7fd3ff', 0.2, 0.6), parent=root)
        obj('cube', (1.0, 0.16, 0.12), (wx, -d / 2 - 0.06, 0.95), m=beam, parent=root)
        obj('cube', (0.08, 0.16, 0.75), (wx, -d / 2 - 0.07, 1.35), m=beam, parent=root)
        obj('cube', (0.6, 0.3, 0.22), (wx, -d / 2 - 0.22, 0.82), m=mat('#8a4b22'), parent=root)  # flower box
        for i in range(3):
            obj('ico1', 0.18, (wx - 0.2 + i * 0.2, -d / 2 - 0.25, 0.98),
                m=mat(['#ff4f7b', '#ffd400', '#ff8c1a'][i]), parent=root)
    return root


def build_world():
    rnd = random.Random(7)
    # ---------------------------------------------------------------- ground
    g = ground_mesh('ground', 420, 110, terrain_h, seed=3)
    obj(g, 1, m=mat(GRASS, 0.95), name='ground')
    # dirt road through gate & village square
    path = mat('#d8b27a', 0.95)
    obj('cube', (3.2, 34, 0.1), (0, 2, 0.02), m=path)
    obj('cyl10', (13, 11, 0.1), (0, -3, 0.03), m=path)
    # river (south) + bridge
    water = mat('#3fa9f5', 0.15, 0.6)
    obj('cube', (420, 3.6, 0.2), (0, -21, -0.55), m=water, name='river')
    for i in range(30):
        obj('cube', (rnd.uniform(1, 3), 0.25, 0.05), (rnd.uniform(-40, 40), -21 + rnd.uniform(-1.2, 1.2), -0.43),
            m=mat('#9ad8ff', 0.2, 0.5))
    obj('cube', (3, 5.5, 0.3), (0, -21, 0.25), m=mat('#a8743a'))
    # mountain + hills
    mt = mat('#8fa3b8', 0.95)
    obj('cone7' if 'cone7' in MESH else 'cone8', (90, 80, 70), (25, 175, 0), m=mt)
    obj('cone8', (30, 27, 16), (25, 175, 54), m=mat('#ffffff'))
    obj('cone6', (70, 60, 45), (-70, 160, 0), m=mat('#9db3c7', 0.95))
    obj('cone6', (24, 22, 12), (-70, 160, 33.5), m=mat('#ffffff'))
    for i in range(14):
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(70, 120)
        x, y = math.cos(a) * d, abs(math.sin(a)) * d + 20
        obj('dome2', (rnd.uniform(25, 45), rnd.uniform(25, 45), rnd.uniform(8, 16)), (x, y, terrain_h(x, y) - 1),
            rot=(0, 0, rnd.uniform(0, 6)), m=mat(rnd.choice(['#57b33c', '#4aa336', '#6cc644', '#7ccf4f']), 0.95))
    # ---------------------------------------------------------------- forest (north, beyond the ridge)
    for i in range(170):
        x = rnd.uniform(-70, 70)
        y = rnd.uniform(30, 62)
        if abs(x) < 3.5 and y < 44:
            continue
        tree(x, y, rnd.randrange(2), rnd.uniform(1.0, 1.7), rnd)
    for i in range(50):  # scattered trees around
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(24, 60)
        x, y = math.cos(a) * d, math.sin(a) * d - 2
        if y > 18 or abs(y + 21) < 3:
            continue
        tree(x, y, rnd.randrange(2), rnd.uniform(0.9, 1.4), rnd)
    # forest edge foreground (drum shot)
    W['drum_trees'] = []
    for i, x in enumerate((-15, -11, -7, 7, 11, 15)):
        t = tree(x + rnd.uniform(-0.6, 0.6), 30.5 + rnd.uniform(-1, 1), i % 2, 1.5, rnd)
        W['drum_trees'].append(t)
    for i in range(9):  # dense dark undergrowth where the goblin eyes glow
        obj('ico1', (3.2, 2.0, 2.6), (-8 + i * 2.0, 31.8 + (i % 2) * 0.5, 0.9), m=mat('#14401c', 0.95))
    # ---------------------------------------------------------------- fence + gate (north side y=10)
    wood = mat('#b07a3e')
    wood2 = mat('#9a6631')
    FY = 10.0
    W['pickets'] = []
    for x in [i * 0.42 for i in range(-38, 39)]:
        if abs(x) < 2.3:
            continue
        p = obj('cube', (0.32, 0.14, 1.5), (x, FY, 0.75), m=wood if int(x * 7) % 2 else wood2)
        W['pickets'].append(p)
        obj('cone4', (0.32, 0.14, 0.22), (x, FY, 1.6), m=wood, parent=None)
    for zz in (0.45, 1.15):
        obj('cube', (31, 0.12, 0.14), (0, FY + 0.1, zz), m=wood2)
    # side & back fence: posts + rails
    for (x0, y0, x1, y1) in [(-16, 10, -16, -15), (16, 10, 16, -15), (-16, -15, -2.5, -15), (2.5, -15, 16, -15)]:
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / 2))
        for i in range(n + 1):
            x, y = lerp(x0, x1, i / n), lerp(y0, y1, i / n)
            obj('cube', (0.25, 0.25, 1.3), (x, y, 0.65), m=wood2)
        ang = math.atan2(y1 - y0, x1 - x0)
        for zz in (0.5, 1.05):
            obj('cube', (L, 0.12, 0.14), ((x0 + x1) / 2, (y0 + y1) / 2, zz), rot=(0, 0, ang), m=wood)
    # rocks the goblins stand on behind the fence (plank-pull shot)
    for (x, sz) in ((-4.62, 0.95), (-6.3, 0.8), (-2.95, 0.8)):
        obj('ico1', (sz, sz * 0.8, sz * 0.8), (x, 10.75, sz * 0.32), rot=(0, 0, x), m=mat('#9a9a9a', 0.95))
    # gate posts & arch
    for s in (-1, 1):
        obj('cube', (0.45, 0.45, 3.2), (s * 2.35, FY, 1.6), m=mat('#7a4a22'))
    obj('cube', (5.4, 0.5, 0.45), (0, FY, 3.2), m=mat('#7a4a22'))
    obj('prism', (5.8, 0.9, 0.6), (0, FY, 3.4), m=mat('#d9a441'))
    W['gate'] = []
    for s in (-1, 1):  # hinged doors
        hinge = empty('gate_hinge', loc=(s * 2.1, FY, 0))
        for i in range(5):
            obj('cube', (0.4, 0.16, 2.4), (-s * (0.22 + i * 0.41), 0, 1.25), m=wood if i % 2 else wood2, parent=hinge)
        obj('cube', (2.1, 0.2, 0.22), (-s * 1.05, -0.02, 0.6), m=wood2, parent=hinge)
        obj('cube', (2.1, 0.2, 0.22), (-s * 1.05, -0.02, 1.9), m=wood2, parent=hinge)
        obj('cube', (2.5, 0.2, 0.2), (-s * 1.05, -0.03, 1.25), rot=(0, R(s * 30), 0), m=wood2, parent=hinge)
        W['gate'].append(hinge)
    # ---------------------------------------------------------------- cottages
    W['cottages'] = [
        cottage(-8, 3, 15, wall='#fff1d6'),
        cottage(8.5, 3.5, -20, wall='#ffd9c2'),
        cottage(-10, -7, 70, wall='#e8f4ff', roof='#c9893a'),
        cottage(10, -8, -75, wall='#fff6b3'),
        cottage(-3, -12, 180, w=4.6, wall='#ffe0f0'),
        cottage(5, -12.5, 175, wall='#fff1d6', roof='#c9893a'),
    ]
    # ---------------------------------------------------------------- bell tower
    bt = empty('belltower', loc=(-4.5, 6.0, 0))
    W['tower'] = bt
    stone = mat('#b8b2a7', 0.9)
    obj('cube', (2.6, 2.6, 7.0), (0, 0, 3.5), m=stone, parent=bt)
    for i in range(7):  # stone block accents
        obj('cube', (2.65, 2.65, 0.12), (0, 0, 1 + i), m=mat('#a39d92'), parent=bt)
    obj('cube', (2.9, 2.9, 0.3), (0, 0, 7.1), m=mat('#7a4a22'), parent=bt)
    for sx in (-1, 1):
        for sy in (-1, 1):
            obj('cube', (0.3, 0.3, 2.2), (sx * 1.25, sy * 1.25, 8.3), m=mat('#7a4a22'), parent=bt)
    obj('pyr4', (3.6, 3.6, 2.2), (0, 0, 9.4), m=mat('#e0372f'), parent=bt)
    obj('cube', (3.0, 0.25, 0.25), (0, 0, 9.25), m=mat('#7a4a22'), parent=bt)
    bell = empty('bell', loc=(0, 0, 9.2), parent=bt)
    W['bell'] = bell
    gold = mat('#ffc21a', 0.3, 0.8, 0.8)
    obj('frus8', (1.3, 1.3, 1.2), (0, 0, -0.75), rot=(R(180), 0, 0), m=gold, parent=bell)
    obj('cyl8', (1.45, 1.45, 0.18), (0, 0, -1.35), m=gold, parent=bell)
    obj('ico1', (0.3, 0.3, 0.3), (0, 0, -1.45), m=mat('#8a6d1a'), parent=bell)
    obj('cube', (0.06, 0.06, 0.7), (0, 0, -1.8), m=mat('#e6d3a3'), parent=bell)  # rope
    # ladder on the south face
    lad = empty('ladder', loc=(0, -1.42, 0), parent=bt)
    for s in (-1, 1):
        obj('cube', (0.12, 0.12, 7.2), (s * 0.45, 0, 3.6), m=wood2, parent=lad)
    for i in range(18):
        obj('cube', (0.9, 0.1, 0.1), (0, 0, 0.3 + i * 0.4), m=wood, parent=lad)
    # ---------------------------------------------------------------- market stalls
    W['stalls'] = []
    for (x, y, yaw, cc) in [(3.5, -1.5, -10, '#e0372f'), (-3.6, -3.0, 12, '#2f6fd6'), (4.5, -6.0, -30, '#7b3fbf')]:
        st = empty('stall', loc=(x, y, 0), rot=(0, 0, R(yaw)))
        W['stalls'].append(st)
        obj('cube', (2.6, 1.2, 0.9), (0, 0, 0.45), m=mat('#b07a3e'), parent=st)
        for sx in (-1, 1):
            obj('cube', (0.14, 0.14, 2.4), (sx * 1.2, 0.5, 1.2), m=mat('#7a4a22'), parent=st)
            obj('cube', (0.14, 0.14, 2.0), (sx * 1.2, -0.55, 1.0), m=mat('#7a4a22'), parent=st)
        for i in range(6):
            obj('cube', (0.46, 1.6, 0.1), (-1.15 + i * 0.46, 0, 2.15), rot=(R(-14), 0, 0),
                m=mat(cc if i % 2 == 0 else '#ffffff'), parent=st)
        fruit = ['#ff3b30', '#ff9500', '#ffd400', '#7bd12a', '#ff3b30']
        for i in range(14):
            obj('ico1', 0.26, (-1.1 + (i % 7) * 0.36, -0.3 + (i // 7) * 0.35, 1.02),
                m=mat(fruit[(i * 3) % 5], 0.5), parent=st)
        obj('cube', (0.7, 0.6, 0.5), (1.6, -0.3, 0.25), m=mat('#a8743a'), parent=st)
    # well (tucked to the side of the square)
    WX, WY = -6.8, -9.6
    obj('cyl10', (1.6, 1.6, 0.9), (WX, WY, 0.45), m=stone)
    obj('cyl10', (1.3, 1.3, 0.95), (WX, WY, 0.47), m=mat('#2d5d8a'))
    obj('pyr4', (2.0, 2.0, 0.8), (WX, WY, 2.1), m=mat('#e0372f'))
    for s in (-1, 1):
        obj('cube', (0.12, 0.12, 1.4), (WX + s * 0.75, WY, 1.4), m=mat('#7a4a22'))
    # haystacks / crates / bushes for dressing
    for (x, y) in [(-12, 6), (12.5, 6.5), (-13, -2), (13.5, -2.5)]:
        obj('frus8', (1.8, 1.8, 1.4), (x, y, 0.7), m=mat('#f2c84b'))
    for i in range(40):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(17, 23)
        x, y = math.cos(a) * d, math.sin(a) * d - 2
        if abs(x) < 4 and y > 0:
            continue
        obj('ico1', rnd.uniform(0.8, 1.5), (x, y, terrain_h(x, y) + 0.2), m=mat('#3f9e32'))
    # rocks + flowers
    for i in range(60):
        x, y = rnd.uniform(-30, 30), rnd.uniform(-18, 28)
        if -16 < x < 16 and -15 < y < 10:
            if rnd.random() < 0.6:
                continue
        obj('ico1', rnd.uniform(0.12, 0.2), (x, y, terrain_h(x, y) + 0.05),
            m=mat(rnd.choice(['#ffffff', '#ffd400', '#ff6fa8', '#b388ff'])))
    # ---------------------------------------------------------------- giant's hill (north-west)
    gh = empty('giant_hill', loc=(-24, 22, terrain_h(-24, 22) - 0.6))
    W['ghill'] = gh
    W['ghill_halves'] = []
    for s in (1, -1):
        piv = empty('ghill_half', loc=(s * 7.0, 0, 0), parent=gh)  # hinge on the outer base edge
        obj('halfhill', (14, 13, 15), (-s * 7.0, 0, 0), rot=(0, 0, 0 if s > 0 else R(180)),
            m=mat('#5bb83a', 0.95), parent=piv)
        obj('ico1', (2.2, 2.2, 1.8), (-s * 3.5, -1, 4.2), m=mat('#7a7a7a'), parent=piv)
        obj('cyl10', (13.6, 11.8, 0.25), (-s * 7.1, 0, 0), rot=(0, R(90), 0), m=mat('#4a3020', 0.95), parent=piv)  # dirt face
        W['ghill_halves'].append(piv)
    obj('cyl10', (12, 11, 0.6), (0, 0, 0.2), m=mat('#4a3020', 0.95), parent=gh)  # dirt pit
    # rocks around hill
    for i in range(6):
        obj('ico1', rnd.uniform(1, 2), (-24 + rnd.uniform(-8, 8), 22 + rnd.uniform(-8, 8), 0.5), m=mat('#8d8d8d'))
    # ---------------------------------------------------------------- night party props (hidden by default)
    party = empty('party', loc=(0, -600, 0))
    W['party'] = party
    lantern_cols = ['#ffcc33', '#ff6f3c', '#ff4f7b', '#7cf0ff', '#b7ff5a']
    W['lanterns'] = []
    for row in range(3):
        y0 = -2 + row * 3.2
        for i in range(12):
            x = -9 + i * 1.6
            sag = -0.6 * math.sin(math.pi * i / 11)
            lo = obj('ico1', (0.42, 0.42, 0.55), (x, y0, 4.4 + sag), m=mat_emit(lantern_cols[(i + row) % 5], 5.0),
                     parent=party)
            W['lanterns'].append(lo)
        obj('cube', (19, 0.03, 0.03), (0.2, y0, 4.6), m=mat('#333333'), parent=party)
    fire = empty('fire', loc=(0, 0.5, 0), parent=party)
    W['fire'] = fire
    for i in range(6):
        a = i / 6 * 6.28
        obj('cube', (1.6, 0.25, 0.25), (math.cos(a) * 0.4, math.sin(a) * 0.4, 0.15), rot=(0, 0, a),
            m=mat('#6b3e1e'), parent=fire)
    W['flames'] = []
    for i, (c, s) in enumerate([('#ff4500', 1.4), ('#ff8c00', 1.0), ('#ffd400', 0.6)]):
        fl = obj('cone6', (s, s, s * 1.8), (0, 0, s * 0.9 + 0.2), m=mat_emit(c, 6.0), parent=fire)
        W['flames'].append(fl)
    # ---------------------------------------------------------------- interior set (TV room + bedroom)
    build_interior()
    bake_static()


def bake_static():
    """Merge every non-animated world mesh into one object (huge per-frame render saving)."""
    keep_pick = sorted(range(len(W['pickets'])), key=lambda i: abs(W['pickets'][i].location.x + 4.62))[:1]
    dyn_roots = set(W['gate']) | {W['bell'], W['ghill'], W['party'], W['blanket']} | set(W['stalls']) | \
        set(W['drum_trees']) | {W['pickets'][i] for i in keep_pick}
    W['pickets'] = [W['pickets'][i] for i in keep_pick]

    def dynamic(o):
        while o is not None:
            if o in dyn_roots:
                return True
            o = o.parent
        return False

    static = [o for o in bpy.data.objects if o.type == 'MESH' and not dynamic(o) and o.name != 'tv_screen']
    merge_objects(static, 'static_world')
    for o in [o for o in bpy.data.objects if o.type == 'EMPTY' and not o.children and not dynamic(o)]:
        bpy.data.objects.remove(o, do_unlink=True)


def build_interior():
    ox = 300.0
    root = empty('interior', loc=(ox, 0, 0))
    W['interior'] = root
    obj('cube', (12, 12, 0.2), (0, 0, -0.1), m=mat('#b5824a'), parent=root)
    for i in range(12):
        obj('cube', (12, 0.04, 0.02), (0, -6 + i, 0.005), m=mat('#9a6a38'), parent=root)
    wallc = mat('#f6e3c0')
    obj('cube', (12, 0.3, 5), (0, 3.2, 2.5), m=wallc, parent=root)  # back wall
    obj('cube', (0.3, 12, 5), (-4.2, 0, 2.5), m=mat('#f0d9b0'), parent=root)
    obj('cube', (0.3, 12, 5), (4.2, 0, 2.5), m=mat('#f0d9b0'), parent=root)
    obj('cube', (12, 12, 0.3), (0, 0, 5.0), m=mat('#e8cfa6'), parent=root)
    for x in (-3, 0, 3):
        obj('cube', (0.3, 12, 0.35), (x, 0, 4.75), m=mat('#7a4a22'), parent=root)
    # window on back wall (bright sky)
    obj('cube', (2.0, 0.1, 1.5), (2.4, 3.03, 2.6), m=mat_emit('#bfe9ff', 1.4), parent=root)
    obj('cube', (2.2, 0.15, 0.12), (2.4, 3.0, 2.6), m=mat('#7a4a22'), parent=root)
    obj('cube', (0.12, 0.15, 1.6), (2.4, 3.0, 2.6), m=mat('#7a4a22'), parent=root)
    obj('cube', (2.3, 0.2, 1.7), (2.4, 3.06, 2.6), m=mat('#7a4a22'), parent=root)
    # picture frame
    obj('cube', (1.0, 0.08, 0.8), (-2.2, 3.03, 3.0), m=mat('#7a4a22'), parent=root)
    obj('cube', (0.8, 0.1, 0.6), (-2.2, 3.0, 3.0), m=mat('#6cc644'), parent=root)
    # TV on a table
    tv = empty('tv', loc=(-0.6, 2.0, 0), parent=root)
    W['tv'] = tv
    obj('cube', (2.4, 1.1, 0.12), (0, 0, 0.9), m=mat('#8a4b22'), parent=tv)
    for sx in (-1, 1):
        for sy in (-1, 1):
            obj('cube', (0.12, 0.12, 0.9), (sx * 1.05, sy * 0.4, 0.45), m=mat('#6b3a18'), parent=tv)
    obj('cubeb', (2.0, 1.0, 1.5), (0, 0.05, 1.71), m=mat('#5b3418'), parent=tv)
    obj('cube', (1.56, 0.05, 1.12), (0, -0.46, 1.75), m=mat('#1a1a1a'), parent=tv)
    W['tv_screen'] = obj('cube', (1.44, 0.05, 1.0), (0, -0.49, 1.75), m=mat_emit('', 1.0, name='KEY', rgb=(0, 1, 0)),
                         parent=tv, name='tv_screen')
    for s in (-1, 1):
        obj('cube', (0.04, 0.04, 0.9), (s * 0.25, 0.1, 2.75), rot=(0, R(s * 30), 0), m=mat('#333333'), parent=tv)
        obj('cyl8', (0.12, 0.12, 0.1), (0.75, -0.5, 1.4 - s * 0.18), rot=(R(90), 0, 0), m=mat('#d0d0d0'), parent=tv)
    # couch (viewer sits on it, back to camera)
    couch = empty('couch', loc=(-0.6, -1.4, 0), parent=root)
    obj('cubeb', (3.0, 1.1, 0.5), (0, 0, 0.45), m=mat('#d84e4e'), parent=couch)
    obj('cubeb', (3.0, 0.35, 1.0), (0, 0.55, 0.9), m=mat('#c23c3c'), parent=couch)
    for s in (-1, 1):
        obj('cubeb', (0.35, 1.1, 0.8), (s * 1.5, 0, 0.6), m=mat('#c23c3c'), parent=couch)
    # bed (wake-up shot) on the right side
    bed = empty('bed', loc=(2.6, 0.4, 0), parent=root)
    W['bed'] = bed
    obj('cube', (1.6, 2.8, 0.5), (0, 0, 0.35), m=mat('#8a4b22'), parent=bed)
    obj('cube', (1.5, 2.6, 0.25), (0, 0, 0.7), m=mat('#ffffff'), parent=bed)
    obj('cube', (0.15, 0.2, 1.4), (-0.75, 1.35, 0.7), m=mat('#7a4a22'), parent=bed)
    obj('cube', (0.15, 0.2, 1.4), (0.75, 1.35, 0.7), m=mat('#7a4a22'), parent=bed)
    obj('cube', (1.6, 0.15, 0.9), (0, 1.38, 1.0), m=mat('#8a4b22'), parent=bed)
    obj('cubeb', (1.0, 0.6, 0.25), (0, 0.95, 0.9), m=mat('#ffffff'), parent=bed)
    blanket = empty('blanket', loc=(0, -0.35, 0.86), parent=bed)
    W['blanket'] = blanket
    obj('cubeb', (1.62, 2.0, 0.22), (0, 0, 0), m=mat('#4f8de0'), parent=blanket)
    for i in range(4):
        obj('cube', (1.64, 0.2, 0.23), (0, -0.8 + i * 0.5, 0), m=mat('#ffd400'), parent=blanket)
    # lamp
    obj('cyl8', (0.3, 0.3, 0.8), (3.6, 2.5, 0.4), m=mat('#7a4a22'), parent=root)
    obj('frus8', (0.7, 0.7, 0.5), (3.6, 2.5, 1.0), m=mat_emit('#ffe2a0', 2.0), parent=root)
    # interior lights
    for (x, y, z, e, c) in [(0, -1.5, 4.0, 900, (1, 0.9, 0.75)), (2.4, 2.0, 2.6, 250, (0.8, 0.9, 1.0))]:
        ld = bpy.data.lights.new('ilight', 'POINT')
        ld.energy = e; ld.color = c; ld.shadow_soft_size = 1.2
        lo = bpy.data.objects.new('ilight', ld); COL.objects.link(lo)
        lo.location = (ox + x, y, z)
    return root


# ============================================================================ lighting
def build_lights():
    sun_d = bpy.data.lights.new('sun', 'SUN')
    sun_d.energy = 3.4
    sun_d.angle = R(9)
    sun_d.color = (1.0, 0.96, 0.88)
    sun = bpy.data.objects.new('sun', sun_d); COL.objects.link(sun)
    sun.rotation_euler = (R(48), R(12), R(-35))
    W['sun'] = sun
    # world: camera sees sky gradient, lighting gets softer bluish ambient
    w = bpy.data.worlds.new('world')
    SCN.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    lp = nt.nodes.new('ShaderNodeLightPath')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[1].position = 0.55
    nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    sky = nt.nodes.new('ShaderNodeBackground')
    nt.links.new(ramp.outputs[0], sky.inputs['Color'])
    amb = nt.nodes.new('ShaderNodeBackground')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(amb.outputs[0], mix.inputs[1])
    nt.links.new(sky.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    W['sky_ramp'] = ramp
    W['sky_bg'] = sky
    W['amb_bg'] = amb
    set_daylight('day')


def set_daylight(mode):
    if W.get('daylight') == mode:  # touching the world/sun forces Eevee to re-bake lighting: only on change
        return
    W['daylight'] = mode
    ramp, sky, amb, sun = W['sky_ramp'], W['sky_bg'], W['amb_bg'], W['sun']
    e0, e1 = ramp.color_ramp.elements[0], ramp.color_ramp.elements[1]
    if mode == 'day':
        e0.color = (*srgb('#d6f1ff'), 1); e1.color = (*srgb('#5fb7ff'), 1)
        sky.inputs['Strength'].default_value = 1.0
        amb.inputs['Color'].default_value = (*srgb('#b8dcff'), 1)
        amb.inputs['Strength'].default_value = 0.55
        sun.data.energy = 3.4; sun.data.color = (1.0, 0.96, 0.88)
        sun.rotation_euler = (R(48), R(12), R(-35))
    elif mode == 'morning':
        e0.color = (*srgb('#ffe2b8'), 1); e1.color = (*srgb('#8cc8ff'), 1)
        sky.inputs['Strength'].default_value = 1.0
        amb.inputs['Color'].default_value = (*srgb('#ffd9b0'), 1)
        amb.inputs['Strength'].default_value = 0.5
        sun.data.energy = 3.0; sun.data.color = (1.0, 0.85, 0.65)
        sun.rotation_euler = (R(65), R(10), R(-60))
    elif mode == 'dusk':  # slightly ominous (goblin king)
        e0.color = (*srgb('#ffb38a'), 1); e1.color = (*srgb('#6a7fd6'), 1)
        sky.inputs['Strength'].default_value = 1.0
        amb.inputs['Color'].default_value = (*srgb('#c7a8ff'), 1)
        amb.inputs['Strength'].default_value = 0.45
        sun.data.energy = 3.0; sun.data.color = (1.0, 0.78, 0.6)
        sun.rotation_euler = (R(62), R(10), R(-30))
    elif mode == 'night':
        e0.color = (*srgb('#2a3a7a'), 1); e1.color = (*srgb('#0b1238'), 1)
        sky.inputs['Strength'].default_value = 1.0
        amb.inputs['Color'].default_value = (*srgb('#3a4a9a'), 1)
        amb.inputs['Strength'].default_value = 0.6
        sun.data.energy = 1.0; sun.data.color = (0.6, 0.7, 1.0)
        sun.rotation_euler = (R(40), R(10), R(150))
