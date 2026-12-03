"""All pixel-art textures and sprites, drawn from scratch with numpy.

Every texture is float32 RGBA: rgb in 0..255, alpha in 0..1.
Block textures are 16x16; "lip" textures are 16x3 (the thin top face drawn
above an exposed block to give a slight top-down angle).
"""
import numpy as np

# ---------------------------------------------------------------- block ids
AIR, GRASS, DIRT, STONE, LOG, LEAVES, PLANKS, SAND, WATER, GLASS, COBBLE, ORE, \
    TORCH, ROOF, DOOR_B, DOOR_T, SAPLING, SANDSTONE, DEEP, COAL, WATER_TOP = range(21)
N_TYPES = 21
SOLID = {GRASS, DIRT, STONE, LOG, PLANKS, SAND, GLASS, COBBLE, ORE, ROOF, DOOR_B,
         DOOR_T, SANDSTONE, DEEP, COAL, LEAVES}
SPRITE_BLOCKS = {TORCH, SAPLING}          # drawn as sprites, not tiles
WATER_FRAMES = 8


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def pick(rng, shape, cols, p):
    pal = np.stack([hexc(c) for c in cols])
    idx = rng.choice(len(cols), size=shape, p=np.array(p) / np.sum(p))
    return pal[idx]


def rgba(rgb, a=1.0):
    out = np.zeros(rgb.shape[:2] + (4,), np.float32)
    out[..., :3] = rgb
    out[..., 3] = a
    return out


# ---------------------------------------------------------------- blocks
def t_dirt(rng):
    img = pick(rng, (16, 16), ['#8b5a2b', '#7a4e25', '#96643a', '#6b4220', '#a87444'],
               [.36, .28, .2, .1, .06])
    return rgba(img)


def t_grass(rng):
    img = t_dirt(rng)
    g = pick(rng, (16, 16), ['#5cb83a', '#4ea832', '#6cc848', '#3f8f2a'], [.35, .3, .2, .15])
    for x in range(16):
        d = 2 + rng.integers(1, 4)
        img[:d, x, :3] = g[:d, x]
        img[d, x, :3] = hexc('#3a7a26') if rng.random() < 0.6 else img[d, x, :3]
        if rng.random() < 0.25:
            img[d + 1, x, :3] = g[d + 1, x]
    return img


def t_stone(rng, dark=False):
    cols = ['#8a8a8a', '#7f7f80', '#959596', '#a3a3a4', '#6c6c6e']
    if dark:
        cols = ['#5a5d68', '#525560', '#62656f', '#6c6f7a', '#44464f']
    img = pick(rng, (16, 16), cols, [.35, .3, .18, .07, .1])
    for _ in range(3):  # short crack-like streaks
        x, y = rng.integers(0, 16, 2)
        for _ in range(rng.integers(2, 5)):
            img[y % 16, x % 16] = hexc('#5e5e60') if not dark else hexc('#3a3c44')
            x += rng.integers(-1, 2)
            y += 1
    return rgba(img)


def t_log(rng):
    img = np.zeros((16, 16, 3), np.float32)
    base = [hexc('#6e4a24'), hexc('#5a3d1e'), hexc('#7d5630')]
    for x in range(16):
        c = base[(x * 7 // 5) % 3]
        img[:, x] = c
    for _ in range(14):
        x = rng.integers(0, 16)
        y = rng.integers(0, 16)
        L = rng.integers(2, 6)
        img[y:y + L, x] = hexc('#46301a')
    for _ in range(6):
        x, y = rng.integers(0, 16, 2)
        img[y, x] = hexc('#8f6a3e')
    return rgba(img)


def t_logtop(rng, n=16):
    img = np.zeros((n, n, 3), np.float32)
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            d = max(abs(x - c), abs(y - c))
            if d > c - 1:
                img[y, x] = hexc('#4e341a')
            else:
                ring = int(d * 16 / n)
                img[y, x] = hexc('#b38a52') if ring % 3 else hexc('#94703e')
    img += rng.normal(0, 4, img.shape)
    return rgba(np.clip(img, 0, 255))


def t_leaves(rng):
    img = pick(rng, (16, 16), ['#3f8f2f', '#4fa83a', '#2f6f22', '#5fbf48'], [.35, .3, .2, .15])
    out = rgba(img)
    gaps = rng.random((16, 16)) < 0.08
    out[gaps, 3] = 0.0
    return out


def t_planks(rng, cols=('#b8894f', '#a87a44', '#c4965a'), seam='#7a5530'):
    img = pick(rng, (16, 16), list(cols), [.45, .35, .2])
    for b in range(4):
        y1 = b * 4 + 3
        img[y1, :] = hexc(seam)
        sx = (b * 7 + 3) % 16
        img[b * 4:b * 4 + 3, sx] = hexc(seam)
        # grain streaks
        for _ in range(3):
            gx = rng.integers(0, 14)
            gy = b * 4 + rng.integers(0, 3)
            img[gy, gx:gx + rng.integers(2, 5)] = hexc(cols[1]) * 0.9
    return rgba(img)


def t_sand(rng):
    img = pick(rng, (16, 16), ['#e8d8a0', '#dccb8e', '#f0e2b0', '#cdb978'], [.4, .3, .2, .1])
    return rgba(img)


def t_sandstone(rng):
    img = pick(rng, (16, 16), ['#d8c488', '#ccb67a', '#e2d098'], [.45, .35, .2])
    img[0:2] = img[0:2] * 1.06
    img[7] = hexc('#b8a266')
    img[15] = hexc('#a8925a')
    return rgba(np.clip(img, 0, 255))


def t_water(rng, f, top=False):
    img = pick(rng, (16, 16), ['#3a78d8', '#336fcc', '#4282e0'], [.5, .3, .2])
    out = rgba(img, 0.80)
    for y in range(16):
        for x in range(16):
            if ((x + f * 2 + (y // 4) * 5) % 16) < 3 and (y % 4) == 1:
                out[y, x, :3] = hexc('#79aef8')
                out[y, x, 3] = 0.85
    if top:
        out[0:2, :, 3] = 0.0
        for x in range(16):
            yy = 2 + (1 if ((x + f) % 8) < 4 else 0)
            out[2:yy, x, 3] = 0
            out[yy, x, :3] = hexc('#a8d0ff')
            out[yy, x, 3] = 0.95
    return out


def t_glass(rng):
    out = np.zeros((16, 16, 4), np.float32)
    out[..., :3] = hexc('#c8e8ff')
    out[..., 3] = 0.16
    fr = hexc('#e6f6ff')
    for i in range(16):
        for (y, x) in ((0, i), (15, i), (i, 0), (i, 15)):
            out[y, x, :3] = fr
            out[y, x, 3] = 0.95
    for i in range(4):
        out[3 + i, 9 - i, :3] = 255
        out[3 + i, 9 - i, 3] = 0.75
        out[8 + i, 12 - i, :3] = 255
        out[8 + i, 12 - i, 3] = 0.6
    return out


def t_cobble(rng):
    pts = rng.random((10, 2)) * 16
    shades = rng.choice([118, 128, 138, 150], 10)
    img = np.zeros((16, 16, 3), np.float32)
    for y in range(16):
        for x in range(16):
            ds = []
            for (px, py) in pts:
                dx = min(abs(x - px), 16 - abs(x - px))
                dy = min(abs(y - py), 16 - abs(y - py))
                ds.append(dx * dx + dy * dy)
            o = np.argsort(ds)
            d1, d2 = np.sqrt(ds[o[0]]), np.sqrt(ds[o[1]])
            if d2 - d1 < 1.1:
                img[y, x] = hexc('#4f4f52')
            else:
                v = shades[o[0]] + (12 if d1 < 1.6 else 0)
                img[y, x] = (v, v, v + 2)
    img += rng.normal(0, 4, img.shape)
    return rgba(np.clip(img, 0, 255))


def t_ore(rng, kind='glimmer'):
    out = t_stone(rng)
    if kind == 'glimmer':
        cols = [hexc('#3ff0dc'), hexc('#22b6c8'), hexc('#c8fff6')]
    else:
        cols = [hexc('#2a2a2c'), hexc('#1c1c1e'), hexc('#3e3e42')]
    for (cx, cy) in ((3, 3), (11, 5), (6, 10), (12, 12)):
        for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)):
            if rng.random() < 0.8:
                out[(cy + dy) % 16, (cx + dx) % 16, :3] = cols[rng.integers(0, 2)]
        out[cy % 16, cx % 16, :3] = cols[2]
    return out


def t_roof(rng):
    img = pick(rng, (16, 16), ['#9a4030', '#8a3628', '#a84c38'], [.45, .35, .2])
    for r in range(4):
        img[r * 4 + 3, :] = hexc('#5e2218')
        off = 0 if r % 2 == 0 else 4
        for x in range(off, 16, 8):
            img[r * 4:r * 4 + 3, x] = hexc('#6e281c')
        img[r * 4, :] = img[r * 4, :] * 1.12
    return rgba(np.clip(img, 0, 255))


def t_door(rng, top):
    img = np.zeros((16, 16, 3), np.float32)
    for x in range(16):
        img[:, x] = hexc('#9a6a3a') if (x // 5) % 2 == 0 else hexc('#8a5c30')
    img += rng.normal(0, 5, img.shape)
    img[:, 0] = img[:, 15] = hexc('#5e3d1e')
    if top:
        img[0, :] = hexc('#5e3d1e')
        img[4:9, 3:7] = hexc('#bfe4ff')
        img[4:9, 9:13] = hexc('#bfe4ff')
        img[4, 3:7] = img[4, 9:13] = hexc('#ffffff')
    else:
        img[15, :] = hexc('#5e3d1e')
        img[4:6, 11:13] = hexc('#f0c040')
    return rgba(np.clip(img, 0, 255))


def lip_from(tex, rng, kind=None):
    """16x3 top face, a brightened squashed version of the block top."""
    if kind == 'grass':
        img = pick(rng, (3, 16), ['#6cc848', '#5cb83a', '#7ed457', '#4ea832'], [.35, .3, .2, .15])
        out = rgba(img)
        return out
    if kind == 'log':
        lt = t_logtop(rng)
        out = lt[[2, 7, 13]].copy()
        return out
    out = tex[[1, 6, 11]].copy()
    out[..., :3] = np.clip(out[..., :3] * 1.18 + 6, 0, 255)
    return out


def crack_stages(rng):
    """10 crack overlays (alpha masks), more lines each stage."""
    segs = []
    for _ in range(5):
        x, y = 7.5 + rng.normal(0, 1), 7.5 + rng.normal(0, 1)
        ang = rng.random() * 6.283
        path = []
        for _ in range(9):
            path.append((int(round(x)), int(round(y))))
            ang += rng.normal(0, 0.6)
            x += np.cos(ang) * 1.2
            y += np.sin(ang) * 1.2
        segs.append(path)
    pts = []
    for i in range(9):
        for s in segs:
            pts.append(s[i])
    stages = []
    n = len(pts)
    for k in range(10):
        m = np.zeros((16, 16, 4), np.float32)
        for (x, y) in pts[:int(n * (k + 1) / 10)]:
            if 0 <= x < 16 and 0 <= y < 16:
                m[y, x, :3] = 20
                m[y, x, 3] = 0.85
        stages.append(m)
    return stages


def build_textures(seed=11):
    rng = np.random.default_rng(seed)
    T = {}
    T[GRASS] = t_grass(rng)
    T[DIRT] = t_dirt(rng)
    T[STONE] = t_stone(rng)
    T[LOG] = t_log(rng)
    T[LEAVES] = t_leaves(rng)
    T[PLANKS] = t_planks(rng)
    T[SAND] = t_sand(rng)
    T[GLASS] = t_glass(rng)
    T[COBBLE] = t_cobble(rng)
    T[ORE] = t_ore(rng)
    T[COAL] = t_ore(rng, 'coal')
    T[ROOF] = t_roof(rng)
    T[DOOR_B] = t_door(rng, False)
    T[DOOR_T] = t_door(rng, True)
    T[SANDSTONE] = t_sandstone(rng)
    T[DEEP] = t_stone(rng, dark=True)
    # texture array: index = block id, water frames appended at the end
    TEX = np.zeros((N_TYPES + 2 * WATER_FRAMES, 16, 16, 4), np.float32)
    for k, v in T.items():
        TEX[k] = v
    for f in range(WATER_FRAMES):
        TEX[N_TYPES + f] = t_water(rng, f, top=False)
        TEX[N_TYPES + WATER_FRAMES + f] = t_water(rng, f, top=True)
    LIP = np.zeros((N_TYPES, 3, 16, 4), np.float32)
    for k in T:
        kind = 'grass' if k == GRASS else ('log' if k == LOG else None)
        if k in (GLASS, DOOR_B, DOOR_T):
            continue
        LIP[k] = lip_from(T[k], rng, kind)
    LIP[LEAVES][..., 3] = np.where(rng.random((3, 16)) < 0.15, 0, 1)
    cracks = np.stack(crack_stages(rng))
    return TEX, LIP, cracks, T


def mini_item(tex16, top16=None):
    """8x8 item cube icon from a block texture, with pseudo-3D shading."""
    im = tex16[::2, ::2].copy()
    if top16 is not None:
        im[:2] = top16[::2, ::2][:2]
    im[:2, :, :3] = np.clip(im[:2, :, :3] * 1.25, 0, 255)
    im[:, -2:, :3] *= 0.72
    im[-1, :, :3] *= 0.6
    im[..., 3] = np.where(im[..., 3] > 0.05, 1.0, 1.0)
    return im


# ---------------------------------------------------------------- character sprites
def from_map(rows, pal):
    h, w = len(rows), max(len(r) for r in rows)
    out = np.zeros((h, w, 4), np.float32)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in pal:
                out[y, x, :3] = hexc(pal[ch])
                out[y, x, 3] = 1.0
    return out


HERO_PAL = {'h': '#3b2a20', 'H': '#5e4434', 's': '#f1c28e', 'S': '#d9a271', 'e': '#1e2033',
            'w': '#ffffff', 'm': '#a85e44', 'b': '#f2a090', 'o': '#f08a24', 'O': '#c8691a',
            'y': '#ffab52', 'd': '#fff2dc', 'p': '#b05a14', 'n': '#2a3358', 'j': '#3a4a7a',
            'J': '#2e3c66', 'W': '#ececec', 'g': '#555560', 'k': '#3f7a4a', 'K': '#2c5a35',
            'l': '#5a9a62', 'G': '#e0c050', 't': '#6b4a2e'}

HERO_HEAD = ["hhhhhhhhhh",
             "hhhHHHHhhh",
             "hhhhhhhhhh",
             "ohhhhhshsh",
             "oohhssssss",
             "oohSsswess",
             "oohSsswess",
             "oohssssbss",
             "Oohsssmmss",
             "OOosssssss"]
HERO_HEAD_BLINK = HERO_HEAD[:5] + ["oohSssssss", "oohSssees s".replace(' ', '')] + HERO_HEAD[7:]
HERO_BODY = ["OOoooo",
             "Ooooyd",
             "Ooooyd",
             "Oooooy",
             "Oooooy",
             "Oooooy",
             "Oopppy",
             "Oopooy",
             "Oopppy",
             "OOOOOO",
             "nnnnnn"]
HERO_ARM = ["oyo", "oyo", "oyo", "oyo", "oyo", "oyo", "OOO", "sss", "sss", "sSs"]
HERO_LEG = ["jJj", "jJj", "jJj", "jJj", "jJj", "jJj", "WWW", "ggg"]
HERO_PACK = [".KKKt",
             "Kkkkt",
             "Klllt",
             "KkGkt",
             "Kkkkt",
             "Kkkkt",
             "Klllt",
             "Kkkkt",
             ".KKK."]

PET_PAL = {'b': '#74c4ee', 'B': '#4a94c8', 'w': '#ffffff', 'W': '#e4f4ff', 'e': '#1a1a2a',
           'n': '#2a2a3a', 'p': '#f4a0b8', 'L': '#3a6fa0'}
PET_BODY = ["ww.......BB.BB..",
            "wbb......BpbBpb.",
            ".bbb....bbbbbbb.",
            "..bb....bbbbweb.",
            "..bbbbbbbbbbbbbn",
            "..bbbbbbbbbbWWW.",
            "..BbbbbbbbbbWWW.",
            "..BBbbbbbbbbbb..",
            "...WWWWWWWW....."]
PET_BODY_BLINK = PET_BODY[:3] + ["..bb....bbbbbBb."] + PET_BODY[4:]

FISH = ["..ffff...o",
        ".fffffFFoo",
        "fefWfffFo.",
        ".fffffFFoo",
        "..FFFF...o"]
FISH_PAL = {'f': '#8ab8dc', 'F': '#5a84b8', 'o': '#f0a040', 'e': '#1a1a2a', 'W': '#ffffff'}

BOBBER = [".r.", "rrr", "www", ".w."]
BOB_PAL = {'r': '#e83a3a', 'w': '#ffffff'}

SAPLING_MAP = ["...gg...",
           "..gGGg..",
           ".gGggGg.",
           "..g.Gg..",
           "gGg.t...",
           ".gGgt...",
           "....t...",
           "...tt...",
           "...t...."]
SAP_PAL = {'g': '#4fa83a', 'G': '#6cc848', 't': '#6e4a24'}

TORCH_STICK = ["kk", "kk", "tt", "tT", "tt", "tT", "tt", "tt", "tT"]
TORCH_PAL = {'k': '#2a2420', 't': '#8a5a2e', 'T': '#6a421e'}


def flame(phase):
    """4x5 flame pixels, emissive."""
    rows = [["....", ".yy.", "yYYy", "oYYo", ".oo."],
            [".y..", ".yy.", "yYYo", "oYYo", ".oo."],
            ["..y.", ".yy.", "oYYy", "oYYo", ".oo."]][phase % 3]
    return from_map(rows, {'y': '#ffd23a', 'Y': '#fff6b0', 'o': '#ff8a1a'})


def build_sprites():
    S = {}
    S['head'] = from_map(HERO_HEAD, HERO_PAL)
    S['head_blink'] = from_map(HERO_HEAD_BLINK, HERO_PAL)
    S['body'] = from_map(HERO_BODY, HERO_PAL)
    S['arm'] = from_map(HERO_ARM, HERO_PAL)
    S['leg'] = from_map(HERO_LEG, HERO_PAL)
    S['pack'] = from_map(HERO_PACK, HERO_PAL)
    for k in ('arm', 'leg'):
        d = S[k].copy()
        d[..., :3] *= 0.72
        S[k + '_far'] = d
    S['pet'] = from_map(PET_BODY, PET_PAL)
    S['pet_blink'] = from_map(PET_BODY_BLINK, PET_PAL)
    S['pet_leg'] = from_map(["L", "L"], PET_PAL)
    S['fish'] = from_map(FISH, FISH_PAL)
    S['bobber'] = from_map(BOBBER, BOB_PAL)
    S['sapling'] = from_map(SAPLING_MAP, SAP_PAL)
    S['torch'] = from_map(TORCH_STICK, TORCH_PAL)
    S['flames'] = [flame(i) for i in range(3)]
    sq = np.zeros((1, 1, 4), np.float32)
    sq[...] = (255, 255, 255, 1)
    S['px'] = sq
    return S


def slime_sprite(look=0.0, blink=False):
    """14x13 translucent green cube with googly eyes. look in [-1,1] shifts pupils."""
    w, h = 14, 13
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = hexc('#5ad15a')
    out[..., 3] = 0.82
    out[0, :, :3] = hexc('#8ff08a')
    out[:, 0, :3] = out[:, -1, :3] = out[-1, :, :3] = hexc('#2f8f34')
    out[0, 0, 3] = out[0, -1, 3] = out[-1, 0, 3] = out[-1, -1, 3] = 0
    out[4:10, 3:11, :3] = hexc('#3fb046')     # inner core
    out[4:10, 3:11, 3] = 0.9
    out[1:3, 2:4, :3] = 255                    # shine
    for ex in (2, 8):                           # googly eyes 4x4
        out[2:6, ex:ex + 4, :3] = 255
        out[2:6, ex:ex + 4, 3] = 1
        out[2, ex, 3] = out[2, ex + 3, 3] = out[5, ex, 3] = out[5, ex + 3, 3] = 0.82
        if not blink:
            px = ex + 1 + int(round(look * 1.0))
            py = 3 + (1 if look < -0.5 else 0)
            out[py:py + 2, px:px + 2, :3] = hexc('#141414')
        else:
            out[2:6, ex:ex + 4, :3] = hexc('#3fb046')
            out[4, ex:ex + 4, :3] = hexc('#1d5a20')
    out[8, 5:9, :3] = hexc('#1d5a20')
    out[9, 4, :3] = out[9, 9, :3] = hexc('#1d5a20')
    out[8:10, 4:10, 3] = np.maximum(out[8:10, 4:10, 3], 0.95)
    return out


def cloud_sprite(rng, w, h):
    m = np.zeros((h, w), bool)
    for _ in range(5):
        cw = rng.integers(w // 3, w // 1.4)
        ch = rng.integers(max(1, h // 3), h)
        cx = rng.integers(0, w - cw + 1)
        m[h - ch:, cx:cx + cw] = True
    out = np.zeros((h, w, 4), np.float32)
    out[m, :3] = 255
    out[m, 3] = 0.92
    # bottom shade
    for x in range(w):
        ys = np.where(m[:, x])[0]
        if len(ys):
            out[ys.max(), x, :3] = (222, 232, 245)
    return out
