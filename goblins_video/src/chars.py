"""Procedural low-poly cartoon characters with simple rigs (empties as pivots, meshes as leaves).

Characters face -Y. Their own left is +X.
"""
import math
from gfx import *

R = math.radians

SKIN = '#ffc08a'
BLACK = '#141414'
WHITE = '#ffffff'
MOUTH = '#5a1416'


EXPR = {
    #            brow_ang brow_dz eye_sx eye_sz pupil mouth_w mouth_h teeth
    'neutral':   (0,      0.00,   1.00, 1.00, 1.00, 0.45, 0.10, 0),
    'scared':    (24,     0.10,   1.05, 1.12, 0.60, 0.40, 0.34, 0),
    'terrified': (30,     0.12,   1.08, 1.2, 0.5, 0.55, 0.40, 1),
    'grin':      (-24,   -0.04,   1.00, 0.72, 1.00, 0.95, 0.20, 1),
    'evil':      (-30,   -0.06,   1.05, 0.62, 0.90, 0.80, 0.14, 1),
    'angry':     (-26,   -0.05,   1.00, 0.85, 0.95, 0.50, 0.14, 1),
    'shout':     (-22,    0.00,   1.05, 1.00, 0.80, 0.60, 0.42, 1),
    'happy':     (10,     0.06,   1.00, 0.80, 1.00, 0.75, 0.26, 1),
    'cheer':     (14,     0.10,   1.05, 0.70, 1.00, 0.70, 0.44, 1),
    'blank':     (0,      0.02,   1.00, 1.00, 0.42, 0.18, 0.05, 0),
    'deadpan':   (-4,    -0.06,   1.00, 0.52, 0.75, 0.38, 0.05, 0),
    'determined': (-16,  -0.03,   1.00, 0.85, 1.00, 0.42, 0.07, 0),
    'yawn':      (18,     0.08,   1.00, 0.18, 1.00, 0.45, 0.55, 0),
    'sleepy':    (6,      0.00,   1.00, 0.30, 1.00, 0.30, 0.06, 0),
    'shock':     (32,     0.14,   1.12, 1.25, 0.45, 0.35, 0.40, 0),
    'smug':      (-10,   -0.02,   1.00, 0.60, 1.00, 0.55, 0.08, 0),
    'wince':     (20,     0.02,   1.00, 0.12, 1.00, 0.55, 0.12, 1),
}


class Char:
    def __init__(self, name):
        self.name = name
        self.p = {}
        self.base = {}
        self.extra = {}
        self.head_w = self.head_h = self.head_d = 1.0
        self.er = 0.1
        self.kind = 'human'

    def remember(self):
        for k, o in self.p.items():
            self.base[k] = (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale))

    def reset(self):
        for k, o in self.p.items():
            l, r, s = self.base[k]
            o.location = l; o.rotation_euler = r; o.scale = s
        self.expr('neutral')
        self.park()

    def park(self):
        self.p['root'].location = (0, 0, -600)

    def place(self, x, y, z=0.0, yaw=0.0):
        self.p['root'].location = (x, y, z)
        self.p['root'].rotation_euler = (0, 0, R(yaw))

    def face_towards(self, x, y):
        rx, ry, _ = self.p['root'].location
        self.p['root'].rotation_euler.z = math.atan2(-(x - rx), (y - ry)) + math.pi

    def squash(self, s, base=None):
        """s>1 stretch, s<1 squash (volume-ish preserving)."""
        b = self.base['root'][2][0] if base is None else base
        k = 1 / math.sqrt(max(0.2, s))
        self.p['root'].scale = (b * k, b * k, b * s)

    def set(self, part, rot=None, loc=None, scale=None, add=True):
        o = self.p.get(part)
        if o is None:
            return
        bl, br, bs = self.base[part]
        if part == 'root':  # keep the yaw set by place()
            br = tuple(o.rotation_euler)
        if rot is not None:
            o.rotation_euler = tuple((b + R(r)) if add else R(r) for b, r in zip(br, rot))
        if loc is not None:
            o.location = tuple((b + l) if add else l for b, l in zip(bl, loc))
        if scale is not None:
            o.scale = tuple(b * s for b, s in zip(bs, scale)) if not isinstance(scale, (int, float)) else \
                tuple(b * scale for b in bs)

    # ---- face
    def expr(self, name, blink=0.0, mouth_mul=1.0, wobble_amt=0.0):
        if 'mouth' not in self.p:
            return
        ba, bdz, sx, sz, pup, mw, mh, teeth = EXPR[name]
        er = self.er
        for side, k in ((1, 'L'), (-1, 'R')):
            b = self.p.get('brow' + k)
            if b is not None:
                bl = self.base['brow' + k][0]
                b.location = (bl[0], bl[1], bl[2] + bdz * self.head_h)
                b.rotation_euler = (0, R(side * ba), 0)
            e = self.p.get('eye' + k)
            if e is not None:
                bs = self.base['eye' + k][2]
                e.scale = (bs[0] * sx, bs[1], bs[2] * max(0.06, sz * (1 - blink)))
            pp = self.p.get('pup' + k)
            if pp is not None:
                bs = self.base['pup' + k][2]
                pp.scale = (bs[0] * pup, bs[1], bs[2] * pup)
        m = self.p['mouth']
        hw = self.head_w
        w, h = mw * hw * 0.62, mh * self.head_h * 0.62 * mouth_mul
        m.scale = (w, 0.06 * self.head_d, max(0.02, h))
        t = self.p.get('teeth')
        if t is not None:
            th = min(h * 0.38, 0.09 * self.head_h)
            t.scale = (w * 0.86, 0.065 * self.head_d, th if teeth else 0.0001)
            ml = m.location
            t.location = (ml[0], ml[1] - 0.004, ml[2] + h / 2 - th / 2)

    def look(self, dx=0.0, dz=0.0):
        for k in ('L', 'R'):
            pp = self.p.get('pup' + k)
            if pp is not None:
                bl = self.base['pup' + k][0]
                pp.location = (bl[0] + dx * self.er * 0.45, bl[1], bl[2] + dz * self.er * 0.45)

    # ---- motion
    def run(self, t, freq=2.6, amp=1.0, arms=True, bob=0.12):
        ph = t * freq * 2 * math.pi
        s = math.sin(ph)
        self.set('legL', rot=(48 * amp * s, 0, 0))
        self.set('legR', rot=(-48 * amp * s, 0, 0))
        if arms:
            self.set('armL', rot=(-55 * amp * s, 0, -8))
            self.set('armR', rot=(55 * amp * s, 0, 8))
        hb = self.base['hips'][0]
        self.p['hips'].location = (hb[0], hb[1], hb[2] + abs(math.cos(ph)) * bob * amp)
        self.set('hips', rot=(8 * amp, 0, 4 * s * amp))
        self.set('head', rot=(-4 * amp + 3 * math.sin(ph * 2), 0, 0))

    def walk(self, t, freq=1.6, amp=0.6):
        self.run(t, freq, amp, bob=0.05)

    def idle(self, t, amt=1.0, seed=0):
        br = math.sin(t * 2.4 + seed) * amt
        hb = self.base['hips'][0]
        self.p['hips'].location = (hb[0], hb[1], hb[2] + br * 0.015)
        self.set('head', rot=(2 * br, 0, 3 * math.sin(t * 1.3 + seed) * amt))
        self.set('armL', rot=(0, 0, -6 - 3 * br))
        self.set('armR', rot=(0, 0, 6 + 3 * br))


# ============================================================================ humanoid
def humanoid(name, P):
    c = Char(name)
    sc = P.get('scale', 1.0)
    root = empty(name, scale=sc)
    c.p['root'] = root
    leg_h, leg_w, hip_x = P['leg_h'], P['leg_w'], P['hip_x']
    bw, bd, bh = P['body']
    hw, hd, hh = P['head']
    c.head_w, c.head_d, c.head_h = hw, hd, hh
    hips = empty(name + '_hips', loc=(0, 0, leg_h), parent=root)
    c.p['hips'] = hips
    for side, k in ((1, 'L'), (-1, 'R')):
        lp = empty(name + '_leg' + k, loc=(side * hip_x, 0, leg_h), parent=root)
        c.p['leg' + k] = lp
        obj('cube', (leg_w, leg_w, leg_h), (0, 0, -leg_h / 2), m=P['leg_mat'], parent=lp)
        obj('cubeb', (leg_w * 1.25, leg_w * 1.7, leg_h * 0.28), (0, -leg_w * 0.3, -leg_h + leg_h * 0.12),
            m=P['shoe_mat'], parent=lp)
    body_mesh = P.get('body_mesh', 'cubeb')
    obj(body_mesh, (bw, bd, bh), (0, 0, bh / 2), m=P['body_mat'], parent=hips, name=name + '_body')
    al, aw = P['arm_len'], P['arm_w']
    for side, k in ((1, 'L'), (-1, 'R')):
        ap = empty(name + '_arm' + k, loc=(side * (bw / 2 + aw * 0.45), 0, bh * 0.86), parent=hips)
        c.p['arm' + k] = ap
        obj('cube', (aw, aw, al), (0, 0, -al / 2), m=P['arm_mat'], parent=ap)
        hand = empty(name + '_hand' + k, loc=(0, 0, -al), parent=ap)
        c.p['hand' + k] = hand
        obj('cubeb', (aw * 1.35, aw * 1.35, aw * 1.25), (0, 0, -aw * 0.45), m=P['hand_mat'], parent=hand)
    head = empty(name + '_head', loc=(0, 0, bh), parent=hips)
    c.p['head'] = head
    obj(P.get('head_mesh', 'cubeb'), (hw, hd, hh), (0, 0, hh / 2), m=P['skin_mat'], parent=head, name=name + '_headm')
    # face
    er = P.get('eye_r', 0.17 * hw)
    c.er = er
    ex, ez = P.get('eye_x', hw * 0.22), P.get('eye_z', hh * 0.58)
    fy = -hd / 2
    for side, k in ((1, 'L'), (-1, 'R')):
        ep = empty(name + '_eye' + k, loc=(side * ex, fy - 0.005, ez), parent=head)
        c.p['eye' + k] = ep
        obj('cyl6', (2 * er, 2 * er * 1.1, 0.05), (0, 0, 0), rot=(R(90), 0, 0), m=mat(WHITE, 0.4), parent=ep)
        pp = empty(name + '_pup' + k, loc=(0, -0.03, 0), parent=ep)
        c.p['pup' + k] = pp
        obj('hexp', (er * 0.95, er * 1.05, 0.04), (0, 0, 0), rot=(R(90), 0, 0), m=mat(BLACK, 0.3), parent=pp)
        obj('cube', (er * 0.25, 0.02, er * 0.25), (side * -er * 0.12, -0.025, er * 0.18), m=mat(WHITE, 0.3, emit=0.4),
            parent=pp)  # catch-light
        bp = empty(name + '_brow' + k, loc=(side * ex, fy - 0.02, ez + er * 1.45), parent=head)
        c.p['brow' + k] = bp
        obj('cube', (er * 2.3, 0.06, er * 0.48), (0, 0, 0), m=P.get('brow_mat', mat('#3b2412')), parent=bp)
    mp = empty(name + '_mouthp', loc=(0, fy - 0.01, P.get('mouth_z', hh * 0.24)), parent=head)
    c.p['mouthp'] = mp
    c.p['mouth'] = obj('cubeb', (0.3, 0.06, 0.1), (0, 0, 0), m=mat(MOUTH, 0.6), parent=mp, name=name + '_mouth')
    c.p['teeth'] = obj('cube', (0.2, 0.065, 0.03), (0, 0, 0), m=mat(WHITE, 0.4), parent=mp, name=name + '_teeth')
    if P.get('nose'):
        nw = P['nose']
        obj('cubeb', (nw, nw * 0.9, nw * 0.8), (0, fy - nw * 0.4, hh * 0.40), m=P.get('nose_mat', P['skin_mat']),
            parent=head)
    return c, root, hips, head


def _finalize(c):
    c.remember()
    c.expr('neutral')
    c.park()
    return c


# ---------------------------------------------------------------------------- villagers
def make_farmer(name='farmer'):
    skin = mat(SKIN)
    P = dict(leg_h=0.42, leg_w=0.2, hip_x=0.13, body=(0.62, 0.42, 0.55), head=(0.82, 0.72, 0.74),
             body_mat=mat('#2f6fd6'), leg_mat=mat('#2f6fd6'), shoe_mat=mat('#5b3418'), arm_len=0.46, arm_w=0.17,
             arm_mat=mat('#e0372f'), hand_mat=skin, skin_mat=skin, nose=0.17, eye_r=0.15)
    c, root, hips, head = humanoid(name, P)
    # overall straps + pocket, red shirt collar
    obj('cube', (0.64, 0.44, 0.16), (0, 0, 0.5), m=mat('#e0372f'), parent=hips)
    for s in (1, -1):
        obj('cube', (0.08, 0.02, 0.3), (s * 0.17, -0.22, 0.35), m=mat('#1f4fa8'), parent=hips)
        obj('cubeb', (0.07, 0.03, 0.07), (s * 0.17, -0.23, 0.32), m=mat('#ffd400', 0.4), parent=hips)
    obj('cube', (0.24, 0.02, 0.16), (0, -0.22, 0.2), m=mat('#1f4fa8'), parent=hips)
    # straw hat
    hat = empty(name + '_hat', loc=(0, 0, 0.72), parent=head)
    c.p['hat'] = hat
    straw = mat('#f2c84b')
    obj('cyl10', (1.35, 1.25, 0.06), (0, 0, 0.02), m=straw, parent=hat)
    obj('frus8', (0.78, 0.72, 0.34), (0, 0, 0.2), m=straw, parent=hat)
    obj('cyl8', (0.8, 0.74, 0.08), (0, 0, 0.08), m=mat('#c0392b'), parent=hat)
    # hair tufts
    for s in (1, -1):
        obj('cube', (0.12, 0.5, 0.18), (s * 0.42, 0.04, 0.55), m=mat('#7a4a1e'), parent=head)
    return _finalize(c)


def make_grandma(name='grandma'):
    skin = mat('#f5b98a')
    pink = mat('#ff7eb6')
    P = dict(leg_h=0.3, leg_w=0.15, hip_x=0.11, body=(0.66, 0.5, 0.62), body_mesh='frus8', head=(0.78, 0.7, 0.7),
             body_mat=pink, leg_mat=mat('#f5b98a'), shoe_mat=mat('#6b2e7a'), arm_len=0.42, arm_w=0.15,
             arm_mat=pink, hand_mat=skin, skin_mat=skin, nose=0.15, eye_r=0.13, brow_mat=mat('#e8e8e8'))
    c, root, hips, head = humanoid(name, P)
    # dress skirt flare
    obj('frus8', (0.82, 0.66, 0.32), (0, 0, 0.08), rot=(0, 0, 0), m=pink, parent=hips)
    obj('cube', (0.5, 0.02, 0.36), (0, -0.27, 0.25), m=mat('#ffffff'), parent=hips)  # apron
    # headscarf
    scarf = mat('#7b3fbf')
    obj('cubeb', (0.88, 0.8, 0.42), (0, 0.04, 0.62), m=scarf, parent=head)
    obj('cubeb', (0.9, 0.5, 0.5), (0, 0.18, 0.36), m=scarf, parent=head)
    obj('ico1', (0.2, 0.2, 0.2), (0.0, 0.0, 0.08), m=scarf, parent=head, name='knot')
    # grey hair bun peeking
    obj('ico1', (0.26, 0.26, 0.22), (0, 0.38, 0.66), m=mat('#d9d9d9'), parent=head)
    # round gold glasses
    gl = empty(name + '_glasses', loc=(0, -0.37, 0.41), parent=head)
    c.p['glasses'] = gl
    gold = mat('#ffc21a', 0.25, 0.8, 0.6)
    for s in (1, -1):
        obj('torus', (0.34, 0.5, 0.34), (s * 0.17, 0, 0), m=gold, parent=gl)
        obj('cyl10', (0.3, 0.3, 0.02), (s * 0.17, 0.0, 0), rot=(R(90), 0, 0),
            m=mat('#dff4ff', 0.05, 1.0, emit=0.15), parent=gl)
    obj('cube', (0.06, 0.03, 0.03), (0, 0, 0.02), m=gold, parent=gl)
    c.extra['lenses'] = True
    return _finalize(c)


def make_villager(name, shirt='#3fae4a', pants='#6b4b2a', skin=SKIN, hat=None, apron=None, beard=None,
                  scale=1.0):
    sk = mat(skin)
    P = dict(leg_h=0.4, leg_w=0.19, hip_x=0.13, body=(0.64, 0.44, 0.56), head=(0.78, 0.7, 0.7),
             body_mat=mat(shirt), leg_mat=mat(pants), shoe_mat=mat('#4a2c14'), arm_len=0.45, arm_w=0.17,
             arm_mat=mat(shirt), hand_mat=sk, skin_mat=sk, nose=0.16, eye_r=0.14, scale=scale)
    c, root, hips, head = humanoid(name, P)
    if apron:
        obj('cube', (0.52, 0.02, 0.6), (0, -0.23, 0.22), m=mat(apron), parent=hips)
    if hat == 'chef':
        obj('cyl8', (0.62, 0.6, 0.35), (0, 0, 0.86), m=mat('#ffffff'), parent=head)
        obj('ico1', (0.8, 0.75, 0.42), (0, 0, 1.08), m=mat('#ffffff'), parent=head)
    elif hat == 'bald':
        pass
    else:
        obj('cubeb', (0.84, 0.76, 0.22), (0, 0.04, 0.72), m=mat('#4a2a12'), parent=head)
    if beard:
        obj('cubeb', (0.7, 0.2, 0.32), (0, -0.33, 0.12), m=mat(beard), parent=head)
        obj('cube', (0.36, 0.06, 0.08), (0, -0.4, 0.3), m=mat(beard), parent=head)  # moustache
    return _finalize(c)


# ---------------------------------------------------------------------------- goblins
def make_goblin(name, king=False, tunic='#8a5a2b', skin='#5cd12a', spear=True, scale=1.0):
    sk = mat(skin)
    P = dict(leg_h=0.26, leg_w=0.14, hip_x=0.1, body=(0.46, 0.34, 0.38), head=(0.78, 0.6, 0.6),
             body_mat=mat(tunic), leg_mat=sk, shoe_mat=mat('#3a7d16'), arm_len=0.36, arm_w=0.12,
             arm_mat=sk, hand_mat=sk, skin_mat=sk, eye_r=0.14, eye_x=0.19, eye_z=0.36, mouth_z=0.13,
             brow_mat=mat('#2c5e10'), nose=0.13, nose_mat=mat('#47b81c'), scale=scale)
    c, root, hips, head = humanoid(name, P)
    c.kind = 'goblin'
    # pointy ears
    for side, k in ((1, 'L'), (-1, 'R')):
        ep = empty(name + '_ear' + k, loc=(side * 0.37, 0.02, 0.38), rot=(0, R(side * 70), 0), parent=head)
        c.p['ear' + k] = ep
        obj('cone4', (0.22, 0.12, 0.55), (0, 0, 0.25), m=sk, parent=ep)
        obj('cone4', (0.12, 0.06, 0.32), (0, -0.03, 0.18), m=mat('#ff9f9f'), parent=ep)
    # tunic belt
    obj('cube', (0.48, 0.36, 0.06), (0, 0, 0.1), m=mat('#4a2c14'), parent=hips)
    if spear:
        sp = empty(name + '_spear', loc=(0, 0, -0.04), rot=(R(-80), 0, 0), parent=c.p['handR'])
        c.p['spear'] = sp
        obj('cube', (0.05, 0.05, 1.3), (0, 0, 0.25), m=mat('#a8743a'), parent=sp)  # fence plank shaft
        obj('cone4', (0.14, 0.06, 0.24), (0, 0, 0.98), m=mat('#c9c9c9', 0.4, 0.5), parent=sp)
    if king:
        cr = empty(name + '_crown', loc=(0.06, 0, 0.6), rot=(0, R(-16), R(8)), parent=head)
        c.p['crown'] = cr
        gold = mat('#ffc21a', 0.3, 0.8, 0.7)
        obj('cyl8', (0.56, 0.5, 0.18), (0, 0, 0.09), m=gold, parent=cr)
        for i in range(5):
            a = i / 5 * 2 * math.pi
            obj('cone4', (0.12, 0.12, 0.26 + 0.06 * (i % 2)), (0.25 * math.cos(a), 0.22 * math.sin(a), 0.3),
                rot=(0, R(8 * (i - 2)), 0), m=gold, parent=cr)
        obj('ico1', (0.09, 0.09, 0.09), (0, -0.25, 0.1), m=mat('#e8243a', 0.2, 0.8), parent=cr)
        cape = empty(name + '_cape', loc=(0, 0.18, 0.36), parent=hips)
        c.p['cape'] = cape
        obj('cube', (0.56, 0.04, 0.62), (0, 0.02, -0.25), m=mat('#7b1fa2'), parent=cape)
        obj('cube', (0.6, 0.1, 0.08), (0, 0, 0.0), m=mat('#ffffff'), parent=cape)
    return _finalize(c)


# ---------------------------------------------------------------------------- knights
def make_knight(name):
    steel = mat('#c7d0da', 0.35, 0.6, 0.85)
    dark = mat('#8e9aa6', 0.4, 0.5, 0.8)
    skin = mat(SKIN)
    P = dict(leg_h=0.42, leg_w=0.2, hip_x=0.14, body=(0.7, 0.48, 0.6), head=(0.78, 0.72, 0.72),
             body_mat=steel, leg_mat=dark, shoe_mat=dark, arm_len=0.46, arm_w=0.19, arm_mat=steel,
             hand_mat=dark, skin_mat=skin, nose=0.16, eye_r=0.14)
    c, root, hips, head = humanoid(name, P)
    c.kind = 'knight'
    # round helmet: dome + band, visor pivot
    obj('dome2', (0.98, 0.92, 0.78), (0, 0.02, 0.5), m=steel, parent=head)
    obj('cyl10', (0.98, 0.92, 0.18), (0, 0.02, 0.5), m=dark, parent=head)
    obj('cube', (0.08, 0.5, 0.3), (0, 0.15, 1.0), m=mat('#e0372f'), parent=head)  # plume
    vp = empty(name + '_visor', loc=(0, -0.0, 0.62), parent=head)
    c.p['visor'] = vp
    obj('cubeb', (0.86, 0.12, 0.34), (0, -0.43, -0.12), m=steel, parent=vp)
    obj('cube', (0.6, 0.02, 0.05), (0, -0.5, -0.1), m=mat(BLACK), parent=vp)
    # chest emblem
    obj('cube', (0.22, 0.02, 0.22), (0, -0.25, 0.32), rot=(0, R(45), 0), m=mat('#e0372f'), parent=hips)
    cape = empty(name + '_cape', loc=(0, 0.25, 0.58), parent=hips)
    c.p['cape'] = cape
    obj('cube', (0.7, 0.05, 0.95), (0, 0.02, -0.45), m=mat('#d42a2a'), parent=cape)
    sw = empty(name + '_sword', loc=(0, 0, -0.06), rot=(R(-90), 0, 0), parent=c.p['handR'])
    c.p['sword'] = sw
    obj('cube', (0.1, 0.04, 0.95), (0, 0, 0.6), m=mat('#eef3f7', 0.15, 0.9, 0.9), parent=sw)
    obj('cube', (0.36, 0.08, 0.07), (0, 0, 0.1), m=mat('#ffc21a', 0.3, 0.7, 0.6), parent=sw)
    obj('cube', (0.07, 0.07, 0.2), (0, 0, 0.0), m=mat('#5b3418'), parent=sw)
    return _finalize(c)


# ---------------------------------------------------------------------------- horse
def make_horse(name, coat='#9b5a2a', mane='#3b2412'):
    c = Char(name)
    c.kind = 'horse'
    root = empty(name)
    c.p['root'] = root
    cm, mm = mat(coat), mat(mane)
    body = empty(name + '_hips', loc=(0, 0, 0.95), parent=root)
    c.p['hips'] = body
    obj('cubeb', (0.7, 1.5, 0.62), (0, 0, 0), m=cm, parent=body)
    obj('cube', (0.72, 0.6, 0.1), (0, 0.05, 0.33), m=mat('#d42a2a'), parent=body)  # saddle blanket
    obj('cubeb', (0.5, 0.45, 0.14), (0, 0.05, 0.4), m=mat('#5b3418'), parent=body)  # saddle
    neck = empty(name + '_head', loc=(0, -0.62, 0.2), rot=(R(-30), 0, 0), parent=body)
    c.p['head'] = neck
    obj('cubeb', (0.4, 0.42, 0.85), (0, 0, 0.38), m=cm, parent=neck)
    obj('cube', (0.12, 0.3, 0.8), (0, 0.18, 0.42), m=mm, parent=neck)
    hd = empty(name + '_skull', loc=(0, -0.08, 0.8), rot=(R(40), 0, 0), parent=neck)
    c.p['skull'] = hd
    obj('cubeb', (0.48, 0.8, 0.44), (0, -0.25, 0.05), m=cm, parent=hd)
    obj('cubeb', (0.42, 0.3, 0.32), (0, -0.62, -0.02), m=mat('#e6c3a0'), parent=hd)
    for s in (1, -1):
        obj('cone4', (0.12, 0.1, 0.24), (s * 0.15, 0.05, 0.32), m=cm, parent=hd)
        e = empty(name + ('_eyeL' if s > 0 else '_eyeR'), loc=(s * 0.245, -0.32, 0.12), rot=(0, 0, R(s * 90)),
                  parent=hd)
        c.p['eye' + ('L' if s > 0 else 'R')] = e
        obj('cyl6', (0.2, 0.22, 0.04), (0, 0, 0), rot=(R(90), 0, 0), m=mat(WHITE, 0.4), parent=e)
        pe = empty(name + '_pup', loc=(0, -0.025, 0), parent=e)
        c.p['pup' + ('L' if s > 0 else 'R')] = pe
        obj('hexp', (0.09, 0.1, 0.03), (0, 0, 0), rot=(R(90), 0, 0), m=mat(BLACK), parent=pe)
    for i, (x, y) in enumerate([(0.22, -0.55), (-0.22, -0.55), (0.22, 0.55), (-0.22, 0.55)]):
        lp = empty(name + f'_leg{i}', loc=(x, y, 0.75), parent=root)
        c.p[f'leg{i}'] = lp
        obj('cube', (0.18, 0.18, 0.72), (0, 0, -0.36), m=cm, parent=lp)
        obj('cube', (0.21, 0.22, 0.12), (0, 0, -0.7), m=mat('#2a1a0e'), parent=lp)
    tl = empty(name + '_tail', loc=(0, 0.75, 0.2), rot=(R(-35), 0, 0), parent=body)
    c.p['tail'] = tl
    obj('cube', (0.14, 0.14, 0.6), (0, 0, -0.28), m=mm, parent=tl)
    c.er = 0.1
    c.remember()
    c.park()
    return c


def horse_gallop(h, t, freq=2.4, amp=1.0):
    ph = t * freq * 2 * math.pi
    for i, off in enumerate((0, 0.5, 0.25, 0.75)):
        h.set(f'leg{i}', rot=(45 * amp * math.sin(ph + off * 2 * math.pi), 0, 0))
    hb = h.base['hips'][0]
    h.p['hips'].location = (hb[0], hb[1], hb[2] + 0.12 * amp * abs(math.sin(ph)))
    h.set('hips', rot=(6 * amp * math.sin(ph), 0, 0))
    h.set('head', rot=(-10 * amp * math.sin(ph + 1), 0, 0))
    h.set('tail', rot=(25 * amp * math.sin(ph * 1.3), 0, 0))
    return 0.12 * amp * abs(math.sin(ph))


def horse_saddle(h):
    """World position of saddle seat, given horse root transform."""
    r = h.p['root']
    yaw = r.rotation_euler.z
    hip = h.p['hips'].location
    off = Vector((0, 0.05, hip.z + 0.45)) * r.scale.x
    off.rotate(Euler((0, 0, yaw)))
    return Vector(r.location) + off, math.degrees(yaw)


def seat(rider, horse, lean=0.0):
    pos, yaw = horse_saddle(horse)
    rs = rider.base['root'][2][0]
    rider.place(pos.x, pos.y, pos.z - rider.base['hips'][0][2] * rs, yaw)
    rider.set('legL', rot=(-70, 0, 25)); rider.set('legR', rot=(-70, 0, -25))
    rider.set('hips', rot=(lean, 0, 0))


# ---------------------------------------------------------------------------- giant
def make_giant(name='giant'):
    skin = mat('#d9a066')
    P = dict(leg_h=0.5, leg_w=0.32, hip_x=0.22, body=(1.1, 0.75, 0.95), head=(0.9, 0.8, 0.85),
             body_mat=skin, leg_mat=skin, shoe_mat=mat('#8a5a2b'), arm_len=0.85, arm_w=0.3,
             arm_mat=skin, hand_mat=skin, skin_mat=skin, eye_r=0.1, eye_x=0.2, eye_z=0.5, nose=0.26,
             nose_mat=mat('#c98a52'), mouth_z=0.2, brow_mat=mat('#8a5a2b'), scale=6.0)
    c, root, hips, head = humanoid(name, P)
    c.kind = 'giant'
    obj('cube', (1.16, 0.8, 0.36), (0, 0, 0.1), m=mat('#7a5230'), parent=hips)  # shorts
    obj('cyl8', (1.24, 0.86, 0.09), (0, 0, 0.3), rot=(0, 0, 0), m=mat('#d8b878'), parent=hips)  # rope belt
    obj('ico1', (0.12, 0.12, 0.12), (0.1, -0.44, 0.28), m=mat('#d8b878'), parent=hips)  # knot
    obj('cube', (0.05, 0.03, 0.22), (0.16, -0.44, 0.16), m=mat('#d8b878'), parent=hips)
    for s in (1, -1):  # ears
        obj('cubeb', (0.14, 0.16, 0.26), (s * 0.48, 0.0, 0.45), m=skin, parent=head)
    obj('cube', (0.5, 0.05, 0.14), (0, 0.0, 0.0), m=mat('#c98a52'), parent=head)  # chin shadow-ish
    return _finalize(c)
