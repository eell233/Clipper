"""Procedurally painted scene art (gold & black, oil-painting-ish) at 1.2x frame size for Ken Burns."""
import numpy as np, math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont
W, H = 1296, 2304
FONTS = "/tmp/claude-0/s/535414821480/scratchpad/fonts"
CINZEL = f"{FONTS}/Cinzel%5Bwght%5D.ttf"
rng = np.random.default_rng(3)
os.makedirs("build/art", exist_ok=True)

# ---------- helpers ----------
def fbm(h, w, octaves=6, base=4, seed=0, persist=.55):
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp, tot = 1., 0.
    for o in range(octaves):
        s = base*2**o; g = r.random((s*h//w + 2, s + 2)).astype(np.float32)
        im = Image.fromarray((g*255).astype(np.uint8)).resize((w + w//s*2, h + h//s*2), Image.BICUBIC)
        a = np.asarray(im, np.float32)[h//s//2:h//s//2+h, w//s//2:w//s//2+w]/255
        out += a*amp; tot += amp; amp *= persist
    out /= tot; return (out - out.min())/(out.max() - out.min() + 1e-9)
def streaks(seed, thr=.6):
    a = fbm(H, W//16, 5, 6, seed); im = Image.fromarray((a*255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    v = np.asarray(im, np.float32)/255; return np.clip((v - thr)/(1 - thr), 0, 1)
def radial(cx, cy, rad, h=H, w=W):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return np.clip(1 - np.hypot(x-cx, y-cy)/rad, 0, 1)
def lin(y0, y1, h=H, w=W):
    y = np.mgrid[0:h, 0:w][0].astype(np.float32); return np.clip((y-y0)/(y1-y0), 0, 1)
def col(c): return np.array(c, np.float32)/255
def layer(): im = Image.new("L", (W, H), 0); return im, ImageDraw.Draw(im)
def m(im, blur=0):
    if blur: im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im, np.float32)/255
def paint(img, mask, c, a=1.):
    mask = mask[..., None]*a; return img*(1-mask) + col(c)*mask
def glow(img, mask, c, a=1.):   # additive light
    return img + mask[..., None]*col(c)*a
def rays(cx, cy, n=36, width=.05, seed=0):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); ang = np.arctan2(y-cy, x-cx)
    r = np.random.default_rng(seed); ph = r.random(n)*6.28; amp = r.random(n)
    v = np.zeros_like(ang)
    for k in range(n): v += amp[k]*np.maximum(0, np.cos(ang*n/2 + ph[k]))**12
    return np.clip(v, 0, 1)
def grade(img, amount=.8, cold=False):
    """Gold-and-black gradient map blended with the source."""
    lum = np.clip(img @ np.array([.3, .59, .11], np.float32), 0, 1.5)
    stops = [(0, (4, 3, 2)), (.25, (38, 24, 10)), (.5, (120, 80, 30)), (.75, (214, 165, 75)), (1, (255, 236, 190)), (1.5, (255, 250, 235))]
    if cold: stops = [(0, (3, 4, 6)), (.3, (30, 34, 40)), (.6, (110, 115, 120)), (.85, (190, 185, 170)), (1, (240, 235, 220)), (1.5, (255, 255, 250))]
    xs = [s[0] for s in stops]; gm = np.stack([np.interp(lum, xs, [s[1][i]/255 for s in stops]) for i in range(3)], -1)
    return np.clip(img*(1-amount) + gm*amount, 0, 1)
def finish(img, name, amount=.8, cold=False, tex=.06):
    img = img*(1 - tex) + img*fbm(H, W, 7, 6, seed=hash(name) % 999)[..., None]*tex*2  # canvas texture
    img = grade(img, amount, cold)
    Image.fromarray((np.clip(img, 0, 1)*255).astype(np.uint8)).save(f"build/art/{name}.png"); print("art", name)
def sky(top, bot, seed=0, cloud=.35):
    t = lin(0, H)[..., None]; base = col(top)*(1-t) + col(bot)*t
    return base*(1 - cloud + cloud*2*fbm(H, W, 6, 3, seed)[..., None])
def figure(d, x, y, s, hat=True, musket=False, arms_up=False, fill=255):
    """small standing soldier silhouette; (x,y)=feet, s=height"""
    w = s*.28
    d.polygon([(x-w*.5, y-s*.62), (x+w*.5, y-s*.62), (x+w*.42, y-s*.18), (x-w*.42, y-s*.18)], fill=fill)   # coat
    d.rectangle([x-w*.38, y-s*.2, x-w*.06, y], fill=fill); d.rectangle([x+w*.06, y-s*.2, x+w*.38, y], fill=fill)
    d.ellipse([x-w*.24, y-s*.8, x+w*.24, y-s*.6], fill=fill)
    if hat: d.rectangle([x-w*.22, y-s*.95, x+w*.22, y-s*.76], fill=fill)
    if musket: d.line([(x+w*.45, y-s*.25), (x+w*.6, y-s*1.15)], fill=fill, width=max(1, int(s*.025)))
    if arms_up:
        d.line([(x-w*.4, y-s*.58), (x-w*.8, y-s*1.0)], fill=fill, width=max(2, int(s*.06)))
        d.line([(x+w*.4, y-s*.58), (x+w*.75, y-s*1.05)], fill=fill, width=max(2, int(s*.06)))
def bust(d, cx=648, top=1030, sc=1.0):
    """Napoleon-style silhouette: bicorne worn sideways, high collar, epaulettes."""
    P = lambda pts: [(cx + (px-648)*sc, top + (py-1030)*sc) for px, py in pts]
    d.polygon(P([(110, 2400), (170, 1950), (250, 1750), (420, 1625), (560, 1585), (736, 1585), (876, 1625), (1046, 1750), (1126, 1950), (1186, 2400)]), fill=255)
    d.polygon(P([(545, 1600), (751, 1600), (735, 1450), (561, 1450)]), fill=255)
    d.ellipse(P([(530, 1180), (766, 1480)]), fill=255)
    hat = []
    for k in range(41):  # upper dome
        u = k/40; xx = 290 + 716*u; yy = 1235 - 205*math.sin(math.pi*u)**.8; hat.append((xx, yy))
    for k in range(41):  # lower edge
        u = 1 - k/40; xx = 290 + 716*u; yy = 1235 + 30*math.sin(math.pi*u); hat.append((xx, yy))
    d.polygon(P(hat), fill=255)
    for ex in (300, 996):  # epaulettes
        d.ellipse(P([(ex-120, 1660), (ex+120, 1750)]), fill=255)
        for j in range(-110, 111, 18): d.line(P([(ex+j, 1720), (ex+j*1.1, 1820)]), fill=255, width=int(9*sc))
def rimlight(mask_im, blur=6, inner=3):
    a = m(mask_im); b = m(mask_im, blur); return np.clip(a - m(mask_im.filter(ImageFilter.MinFilter(inner*2+1)), 1), 0, 1), np.clip(b - a, 0, 1)
def text(d, xy, s, size, font=CINZEL, fill=255, anchor="mm", weight=900):
    f = ImageFont.truetype(font, size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    d.text(xy, s, font=f, fill=fill, anchor=anchor)

# ---------- 1. HERO: silhouette against a sunburst (also the loop image) ----------
def hero():
    img = sky((10, 6, 3), (25, 14, 6), 1, .5)
    g = radial(648, 1150, 1100); img = glow(img, g**2.2, (255, 190, 90), 1.2)
    img = glow(img, rays(648, 1150, 40, seed=2)*g**1.2, (255, 210, 120), .55)
    smoke = fbm(H, W, 6, 3, 11); img = glow(img, (smoke**3)*lin(2300, 900)[..., None][..., 0], (160, 110, 60), .5)
    sil, d = layer(); bust(d, top=1100, sc=1.05)
    edge, halo = rimlight(sil, 14, 4)
    img = paint(img, m(sil), (6, 4, 2)); img = glow(img, edge, (255, 215, 140), 1.1); img = glow(img, halo, (255, 170, 70), .5)
    finish(img, "hero")

# ---------- 2. CORSICA map ----------
CORSICA = [(9.40,43.01),(9.47,42.95),(9.48,42.80),(9.45,42.70),(9.50,42.60),(9.53,42.50),(9.55,42.30),(9.56,42.10),(9.43,41.95),(9.40,41.75),(9.38,41.60),(9.28,41.47),(9.22,41.37),(9.10,41.39),(8.88,41.50),(8.78,41.58),(8.82,41.70),(8.72,41.72),(8.62,41.90),(8.75,41.95),(8.60,42.05),(8.70,42.15),(8.57,42.23),(8.62,42.33),(8.55,42.38),(8.65,42.47),(8.70,42.57),(8.85,42.62),(9.05,42.67),(9.18,42.73),(9.32,42.72),(9.35,42.85),(9.33,42.97)]
def map_base(seed):
    img = sky((8, 7, 6), (14, 11, 8), seed, .4)
    lm, d = layer()
    for y in range(0, H, 96): d.line([(0, y), (W, y)], fill=60, width=2)
    for x in range(0, W, 96): d.line([(x, 0), (x, H)], fill=60, width=2)
    img = glow(img, m(lm), (150, 110, 50), .25)
    return img
def island(pts, cx, cy, scale, lat0):
    return [(cx + (lo - pts_c[0])*scale*math.cos(math.radians(lat0)), cy - (la - pts_c[1])*scale) for lo, la in pts] if (pts_c := (sum(p[0] for p in pts)/len(pts), sum(p[1] for p in pts)/len(pts))) else []
def compass(d, cx, cy, r):
    for k in range(8):
        a = k*math.pi/4; rr = r if k % 2 == 0 else r*.55
        d.polygon([(cx + rr*math.sin(a), cy - rr*math.cos(a)), (cx + r*.12*math.sin(a+math.pi/2), cy - r*.12*math.cos(a+math.pi/2)),
                   (cx + r*.12*math.sin(a-math.pi/2), cy - r*.12*math.cos(a-math.pi/2))], fill=255)
    d.ellipse([cx-r*.75, cy-r*.75, cx+r*.75, cy+r*.75], outline=255, width=3)
def corsica():
    img = map_base(4)
    pts = island(CORSICA, 648, 1250, 760, 42.2)
    land, d = layer(); d.polygon(pts, fill=255)
    tex = fbm(H, W, 6, 8, 5)
    img = paint(img, m(land), (70, 50, 26), .9); img = glow(img, m(land)*tex, (120, 85, 40), .5)
    coast, d2 = layer(); d2.line(pts + [pts[0]], fill=255, width=7, joint="curve")
    img = glow(img, m(coast, 2), (255, 215, 130), 1.2); img = glow(img, m(coast, 30), (255, 170, 60), .6)
    for k in range(1, 6):  # engraved sea contour lines
        cl, d3 = layer(); big = island(CORSICA, 648, 1250, 760 + k*80, 42.2); d3.line(big + [big[0]], fill=255, width=2, joint="curve")
        img = glow(img, m(cl, 1), (190, 140, 70), .28/k**.4)
    lab, d4 = layer(); text(d4, (648, 420), "CORSICA", 120); text(d4, (648, 530), "MEDITERRANEAN SEA", 40, weight=500)
    d4.ellipse([590-14, 1500-14, 590+14, 1500+14], fill=255); text(d4, (620, 1500), "Ajaccio", 44, anchor="lm", weight=600)
    compass(d4, 1090, 1900, 110)
    img = glow(img, m(lab), (255, 220, 150), .9); img = glow(img, m(lab, 12), (255, 170, 60), .4)
    finish(img, "corsica")

# ---------- 3. lone outsider on a cliff at dusk ----------
def outsider():
    img = sky((12, 8, 5), (90, 55, 22), 6, .45)
    sun = radial(648, 1500, 900); img = glow(img, sun**2.5, (255, 170, 80), 1.0)
    sea, d = layer(); d.rectangle([0, 1500, W, H], fill=255); img = paint(img, m(sea), (20, 14, 9), .9)
    refl = radial(648, 1500, 520)**.8 * m(sea) * streaks(9, .5); img = glow(img, refl, (255, 190, 100), .6)
    cl, d = layer(); d.polygon([(0, 1650), (180, 1580), (380, 1620), (560, 1700), (700, 1760), (760, H), (0, H)], fill=255)
    figure(d, 470, 1622, 330, hat=False)
    d.polygon([(470-62, 1622-330*.79), (470+62, 1622-330*.79), (470+28, 1622-330*.88), (470-28, 1622-330*.88)], fill=255)  # bicorne-ish
    img = paint(img, m(cl), (5, 4, 3)); e, hlo = rimlight(cl, 8, 2); img = glow(img, e, (255, 200, 120), .7)
    finish(img, "outsider")

# ---------- 4. mocked at school: shadow crowd around a lit boy ----------
def school():
    img = sky((6, 5, 4), (12, 9, 6), 7, .3)
    spot = radial(648, 1300, 650); img = glow(img, spot**1.8, (255, 190, 100), .9)
    beam, d = layer(); d.polygon([(560, 0), (736, 0), (980, 1800), (316, 1800)], fill=255); img = glow(img, m(beam, 60)*.35, (255, 200, 120), .6)
    crowd, d = layer()
    for row, (yy, s, n) in enumerate([(1500, 520, 5), (1750, 680, 4), (2050, 900, 3)]):
        for k in range(n):
            x = (k + .5)*W/n + (row % 2)*60 - 30
            if abs(x-648) < 260 and row < 2: x += 300 if x > 648 else -300
            figure(d, x, yy + 300, s, hat=False)
    boy, d2 = layer(); figure(d2, 648, 1560, 430, hat=False)
    img = paint(img, m(crowd, 3), (3, 2, 2)); img = paint(img, m(boy), (25, 16, 8))
    e, h = rimlight(boy, 10, 3); img = glow(img, e, (255, 220, 150), 1.0); img = glow(img, h, (255, 170, 70), .4)
    finish(img, "school")

def study():
    img = sky((5, 4, 3), (10, 8, 6), 8, .3)
    flame = radial(648, 1050, 900); img = glow(img, flame**2.2, (255, 160, 60), 1.1)
    bk, d = layer()
    d.polygon([(150, 1500), (640, 1430), (640, 1900), (150, 1960)], fill=200); d.polygon([(656, 1430), (1146, 1500), (1146, 1960), (656, 1900)], fill=200)
    img = paint(img, m(bk, 1), (200, 160, 100), .8)
    ln, d = layer()
    for k in range(14):
        y = 1520 + k*28; d.line([(200, y+3 - k*1), (600, y - 52)], fill=255, width=3); d.line([(700, y - 52), (1100, y+3)], fill=255, width=3)
    img = paint(img, m(ln, 1), (90, 60, 30), .7)
    c, d = layer(); d.rectangle([610, 1080, 686, 1420], fill=255); img = paint(img, m(c), (210, 180, 130))
    fl, d = layer(); d.ellipse([622, 940, 674, 1075], fill=255)
    img = glow(img, m(fl, 3), (255, 240, 200), 1.5); img = glow(img, m(fl, 40), (255, 170, 60), 1.2)
    finish(img, "study")

# ---------- 5. Toulon: harbor at night with enemy fleet, then the guns ----------
def ship(d, x, y, s):
    d.polygon([(x-s, y), (x+s, y), (x+s*.8, y+s*.25), (x-s*.85, y+s*.25)], fill=255)
    for mx, mh in ((-.5, 1.6), (0, 2.0), (.5, 1.5)):
        d.line([(x+mx*s, y), (x+mx*s, y-mh*s)], fill=255, width=max(2, int(s*.04)))
        for k in range(3):
            yy = y - mh*s*(.25 + k*.26); ww = s*(.32 - k*.06)
            d.polygon([(x+mx*s-ww, yy), (x+mx*s+ww, yy), (x+mx*s+ww*.85, yy+s*.22), (x+mx*s-ww*.85, yy+s*.22)], fill=255)
def harbor():
    img = sky((5, 4, 4), (40, 22, 10), 9, .5)
    for fx, fy, r in ((300, 1350, 420), (900, 1300, 520), (650, 1380, 300)): img = glow(img, radial(fx, fy, r)**2, (255, 120, 40), .9)
    sea, d = layer(); d.rectangle([0, 1420, W, H], fill=255); img = paint(img, m(sea), (12, 8, 6), .92)
    rf = m(sea)*streaks(4, .5)*(1-lin(1420, 2300))*1.3; img = glow(img, rf, (255, 140, 50), .45)
    sh, d = layer()
    for x, s in ((200, 120), (520, 150), (880, 130), (1150, 100), (380, 70), (1020, 75)): ship(d, x, 1420 + (s-60)*.5, s)
    img = paint(img, m(sh), (3, 2, 2))
    smoke = fbm(H, W, 6, 3, 12); img = glow(img, (smoke**2.5)*lin(1600, 600), (140, 80, 40), .55)
    lab, d = layer(); text(d, (648, 2050), "TOULON", 110); img = glow(img, m(lab), (255, 210, 140), .35)
    finish(img, "harbor")
def cannon():
    img = sky((10, 6, 3), (60, 30, 10), 10, .6)
    fl = radial(1080, 900, 700); img = glow(img, fl**1.6, (255, 170, 60), 1.4)
    img = glow(img, rays(1080, 900, 30, seed=5)*fl, (255, 220, 140), .8)
    smoke = fbm(H, W, 6, 3, 14); img = glow(img, (smoke**2)*radial(900, 1000, 1100), (190, 120, 60), .6)
    cn, d = layer()
    ang = math.radians(-28); L0, r0, r1 = 900, 95, 60; bx, by = 330, 1500
    ux, uy = math.cos(ang), math.sin(ang); px, py = -uy, ux
    d.polygon([(bx + px*r0, by + py*r0), (bx + ux*L0 + px*r1, by + uy*L0 + py*r1), (bx + ux*L0 - px*r1, by + uy*L0 - py*r1), (bx - px*r0, by - py*r0)], fill=255)
    d.ellipse([bx-130, by-130, bx+130, by+130], fill=255)
    d.polygon([(100, 1720), (620, 1560), (680, 1650), (160, 1840)], fill=255)     # carriage
    wc = (420, 1800); d.ellipse([wc[0]-230, wc[1]-230, wc[0]+230, wc[1]+230], outline=255, width=34)
    for k in range(12):
        a = k*math.pi/6; d.line([wc, (wc[0]+220*math.cos(a), wc[1]+220*math.sin(a))], fill=255, width=16)
    d.rectangle([0, 2000, W, H], fill=255); d.polygon([(0, 2000), (300, 1930), (700, 1960), (W, 1900), (W, 2000)], fill=255)
    img = paint(img, m(cn), (4, 3, 2)); e, h = rimlight(cn, 10, 3); img = glow(img, e, (255, 200, 110), .9)
    finish(img, "cannon")

# ---------- 6. Italy: the army crossing mountains; then battle lines ----------
def alps():
    img = sky((30, 18, 8), (150, 95, 40), 15, .4)
    img = glow(img, radial(900, 700, 900)**2, (255, 210, 130), .8)
    for i, (base, amp, c, seed) in enumerate([(1250, 380, (60, 40, 22), 1), (1500, 300, (32, 22, 13), 2), (1800, 240, (12, 9, 6), 3)]):
        r = np.random.default_rng(seed); pts = [(0, H)]
        for x in range(0, W + 60, 60): pts.append((x, base - amp*abs(math.sin(x/(260 + 90*i) + seed)) - r.random()*70))
        pts.append((W, H)); mt, d = layer(); d.polygon(pts, fill=255)
        img = paint(img, m(mt, 1), c); 
        if i == 0: img = glow(img, m(mt)*(1 - lin(base-amp, base+200))*.6*fbm(H, W, 5, 10, 6), (255, 230, 180), .5)  # snow caps
    tr, d = layer()
    for k in range(34):   # marching column on a switchback road
        u = k/33; x = 120 + 1050*u; y = 1960 - 260*u + 40*math.sin(u*9)
        figure(d, x, y, 130 - 70*u, musket=True)
    d.line([(1020, 1720), (1020, 1520)], fill=255, width=6); d.polygon([(1020, 1520), (1130, 1545), (1020, 1585)], fill=255)
    img = paint(img, m(tr), (3, 2, 2)); dust = fbm(H, W, 5, 4, 21); img = glow(img, dust**3*lin(2200, 1500), (230, 170, 90), .5)
    finish(img, "alps")
def battle():
    img = sky((25, 12, 5), (110, 60, 22), 16, .6)
    smoke = fbm(H, W, 7, 3, 31); img = glow(img, smoke**1.7, (220, 150, 80), .7)
    lines, d = layer(); flashes, d2 = layer()
    for row, (y, s) in enumerate([(1500, 70), (1700, 110), (1980, 170)]):
        n = int(W/(s*.42)) + 2
        for k in range(n):
            x = k*s*.42 + (row % 2)*s*.2; figure(d, x, y, s, musket=True)
            if (k + row) % 3 == 0: d2.ellipse([x + s*.55 - s*.18, y - s*1.15 - s*.12, x + s*.55 + s*.18, y - s*1.15 + s*.12], fill=255)
    d.rectangle([0, 1990, W, H], fill=255)
    img = paint(img, m(lines), (4, 3, 2)); img = glow(img, m(flashes, 6), (255, 220, 120), 1.4); img = glow(img, m(flashes, 40), (255, 150, 50), 1.0)
    finish(img, "battle")

# ---------- 7. Coronation: gothic arches + crown; N in laurels ----------
def laurel(d, cx, cy, r, leaves=17, sz=55):
    for side in (-1, 1):
        for k in range(leaves):
            a = math.radians(200 - k*8.5)*side if side > 0 else math.radians(-20 + k*8.5)
            a = math.radians(110 + k*(150/leaves)) if side < 0 else math.radians(70 - k*(150/leaves))
            x, y = cx + r*math.cos(a), cy + r*math.sin(a)
            for off in (-1, 1):
                b = a + side*math.pi/2 + off*.6
                lx, ly = x + sz*.7*math.cos(b), y + sz*.7*math.sin(b)
                pts = [(x + (lx-x)*t + off*sz*.22*math.sin(math.pi*t)*math.cos(b+math.pi/2), y + (ly-y)*t + off*sz*.22*math.sin(math.pi*t)*math.sin(b+math.pi/2)) for t in np.linspace(0, 1, 12)]
                pts += [(x + (lx-x)*t - off*sz*.1*math.sin(math.pi*t)*math.cos(b+math.pi/2), y + (ly-y)*t - off*sz*.1*math.sin(math.pi*t)*math.sin(b+math.pi/2)) for t in np.linspace(1, 0, 12)]
                d.polygon(pts, fill=255)
        d.arc([cx-r, cy-r, cx+r, cy+r], 20 if side > 0 else 110, 70 if side > 0 else 160, fill=255, width=8)
    d.arc([cx-r, cy-r, cx+r, cy+r], -70, 70, fill=255, width=10); d.arc([cx-r, cy-r, cx+r, cy+r], 110, 250, fill=255, width=10)
def crown_shape(d, cx, cy, s):
    d.rectangle([cx-s, cy, cx+s, cy+s*.35], fill=255)
    for k in range(-2, 3):
        x = cx + k*s*.45; d.ellipse([x-s*.11, cy-s*.12, x+s*.11, cy+s*.1], fill=255)
    for k in (-1, 1):
        d.arc([cx-s*(1 if k else 0)*.95 - (0 if k < 0 else 0), cy - s*1.0, cx + s*.95, cy + s*1.0], 180, 360, fill=255, width=int(s*.1))
    d.arc([cx-s*.5, cy-s*1.05, cx+s*.5, cy+s*.95], 180, 360, fill=255, width=int(s*.1))
    d.ellipse([cx-s*.2, cy-s*1.35, cx+s*.2, cy-s*.95], fill=255); d.rectangle([cx-s*.05, cy-s*1.65, cx+s*.05, cy-s*1.25], fill=255)
    d.rectangle([cx-s*.17, cy-s*1.55, cx+s*.17, cy-s*1.47], fill=255)
def cathedral():
    img = sky((6, 4, 3), (20, 13, 7), 17, .3)
    img = glow(img, radial(648, 700, 1100)**1.8, (255, 200, 110), 1.0)
    for x0 in (330, 648, 966):
        sh, d = layer(); d.polygon([(x0-60, 0), (x0+60, 0), (x0+260, H), (x0-260, H)], fill=255); img = glow(img, m(sh, 70)*.3, (255, 210, 140), .6)
    ar, d = layer(); d.rectangle([0, 0, W, H], fill=255)
    def parch(cx, wdt, top, bottom):
        r = wdt*.95; pts = [(cx - wdt/2, bottom), (cx - wdt/2, top + r*.75)]
        for t in np.linspace(0, 1, 30):   # left arc toward the apex
            ang = math.pi - t*math.acos((r - wdt)/r) if False else None
        cxl, cxr = cx - wdt/2 + r, cx + wdt/2 - r
        apex_y = top
        base_y = top + math.sqrt(r*r - (wdt/2)**2)
        for t in np.linspace(math.pi, math.pi - math.acos((wdt/2)/r) if False else math.pi - math.asin(math.sqrt(r*r-(wdt/2)**2)/r)*0 , 1): pass
        left = [(cxl + r*math.cos(a_), base_y - r*math.sin(a_)) for a_ in np.linspace(math.pi, math.acos((cx - cxl)/r), 25)]
        right = [(cxr + r*math.cos(a_), base_y - r*math.sin(a_)) for a_ in np.linspace(math.acos((cx - cxr)/r), 0, 25)]
        return [(cx - wdt/2, bottom)] + left + right + [(cx + wdt/2, bottom)]
    for cx, wdt, top in ((648, 560, 250), (150, 260, 650), (1146, 260, 650)):
        d.polygon(parch(cx, wdt, top, H), fill=0)
    for cx in (390, 906): d.rectangle([cx-45, 0, cx+45, H], fill=255)
    img = paint(img, m(ar, 2), (8, 5, 3), .93)
    cr, d = layer(); crown_shape(d, 648, 1250, 300)
    img = glow(img, m(cr, 30), (255, 170, 60), .6); img = paint(img, m(cr), (215, 160, 60)); img = glow(img, m(cr)*lin(1500, 750), (255, 230, 160), .5); img = glow(img, rays(648, 1050, 40, seed=8)*radial(648, 1050, 900), (255, 220, 140), .5)
    finish(img, "cathedral")
def laurel_n():
    img = sky((8, 5, 3), (14, 9, 5), 18, .3)
    img = glow(img, radial(648, 1150, 1100)**2.5, (255, 170, 70), .7); img = glow(img, rays(648, 1150, 48, seed=9)*radial(648, 1150, 1200)**1.5, (255, 200, 110), .35)
    lr, d = layer(); laurel(d, 648, 1150, 380, 14, 80); text(d, (648, 1135), "N", 430)
    img = glow(img, m(lr, 30), (255, 160, 50), .6); img = paint(img, m(lr), (200, 150, 60))
    sh = np.clip(1 - (np.mgrid[0:H, 0:W][0] - 800)/800, 0, 1); img = glow(img, m(lr)*sh, (255, 220, 140), .5)
    e, h = rimlight(lr, 4, 2); img = glow(img, e, (255, 250, 220), .6)
    finish(img, "laurel_n")

# ---------- 8. Austerlitz: the sun breaks through the fog ----------
def austerlitz():
    img = sky((30, 16, 6), (120, 70, 25), 19, .3)
    img = glow(img, radial(648, 1250, 260)**.6, (255, 240, 200), 1.6); img = glow(img, radial(648, 1250, 1100)**2, (255, 170, 70), 1.0)
    img = glow(img, rays(648, 1250, 44, seed=4)*radial(648, 1250, 1300)**1.2, (255, 220, 150), .6)
    fog = fbm(H, W, 6, 2, 41); img = img*(1 - .35*(fog*lin(1100, 1500))[..., None]) + col((230, 170, 100))*(.35*fog*lin(1100, 1500))[..., None]
    gr, d = layer(); d.polygon([(0, 1560), (400, 1500), (900, 1540), (W, 1490), (W, H), (0, H)], fill=255)
    for row, (y, s) in enumerate([(1560, 45), (1700, 80), (1900, 140), (2200, 230)]):
        n = int(W/(s*.36)) + 2
        for k in range(n): figure(d, k*s*.36 + (row % 2)*s*.18, y, s, musket=True)
    for x in (300, 700, 1050):  # eagle standards
        d.line([(x, 1900), (x, 1580)], fill=255, width=8); d.polygon([(x-45, 1580), (x, 1540), (x+45, 1580), (x, 1600)], fill=255)
        d.rectangle([x-50, 1610, x+50, 1700], fill=255)
    img = paint(img, m(gr, 1), (5, 3, 2)); e, h = rimlight(gr, 6, 2); img = glow(img, e, (255, 210, 130), .6)
    finish(img, "austerlitz")

# ---------- 9. Russia: winter retreat ----------
def tree(d, x, y, ang, ln, w, depth, r):
    if depth == 0 or ln < 6: return
    x2, y2 = x + ln*math.cos(ang), y + ln*math.sin(ang); d.line([(x, y), (x2, y2)], fill=255, width=max(1, int(w)))
    for _ in range(2 + (r.random() < .4)): tree(d, x2, y2, ang + r.uniform(-.7, .7), ln*r.uniform(.6, .78), w*.65, depth-1, r)
def russia():
    img = sky((25, 28, 32), (130, 132, 135), 20, .5)
    img = glow(img, radial(648, 1000, 900)**2, (200, 190, 170), .4)
    gr, d = layer(); d.polygon([(0, 1450), (W, 1400), (W, H), (0, H)], fill=255)
    img = paint(img, m(gr, 2), (175, 178, 180), .95); img = img*(1 - .25*fbm(H, W, 5, 6, 3)[..., None]*m(gr)[..., None])
    sl, d = layer(); r = np.random.default_rng(5)
    for x, s in ((120, 1.3), (1150, 1.1), (950, .7), (300, .6)): tree(d, x, 1450 + 300*s, -math.pi/2, 260*s, 22*s, 7, r)
    for k in range(22):
        u = k/21; x = 140 + 1000*u + r.uniform(-30, 30); y = 1480 + 520*(1-u)**1.6
        figure(d, x, y, 40 + 190*(1-u)**1.6, musket=r.random() < .5)
    img = paint(img, m(sl, 1), (12, 13, 15))
    snow = (np.random.default_rng(44).random((H, W)) > .996).astype(np.float32); img = glow(img, m(Image.fromarray((snow*255).astype(np.uint8)), 1.2)*3, (240, 240, 245), .8)
    finish(img, "russia", amount=.75, cold=True)

# ---------- 10. Elba: exile island ----------
ELBA = [(10.10,42.80),(10.20,42.82),(10.30,42.83),(10.42,42.87),(10.44,42.80),(10.42,42.73),(10.33,42.76),(10.26,42.74),(10.15,42.72),(10.10,42.75)]
def elba():
    img = map_base(22)*.8
    pts = island(ELBA, 648, 1150, 2600, 42.8)
    land, d = layer(); d.polygon(pts, fill=255)
    img = paint(img, m(land), (45, 32, 18)); co, d2 = layer(); d2.line(pts + [pts[0]], fill=255, width=6, joint="curve")
    img = glow(img, m(co, 2), (230, 180, 100), .9); img = glow(img, m(co, 25), (200, 120, 40), .5)
    for k in range(1, 7):
        cl, d3 = layer(); big = island(ELBA, 648, 1150, 2600 + k*700, 42.8); d3.line(big + [big[0]], fill=255, width=2, joint="curve")
        img = glow(img, m(cl, 1), (150, 110, 60), .22/k**.3)
    lab, d4 = layer(); text(d4, (648, 600), "ELBA", 150); text(d4, (648, 740), "ISLAND OF EXILE", 44, weight=500); compass(d4, 1080, 1900, 100)
    img = glow(img, m(lab), (230, 190, 120), .8)
    img = img*(.35 + .65*radial(648, 1150, 900)[..., None]**.7)
    finish(img, "elba")

# ---------- 11. Return: facing the soldiers; then the crowd at dawn ----------
def confront():
    img = sky((15, 9, 4), (120, 75, 30), 23, .5)
    img = glow(img, radial(648, 1250, 800)**2, (255, 200, 110), 1.1)
    rd, d = layer(); d.polygon([(560, 1300), (736, 1300), (1296, H), (0, H)], fill=255); d.rectangle([0, 1300, W, H], fill=255)
    img = paint(img, m(rd, 2), (20, 13, 7))
    img = glow(img, (m(rd)*(lin(1300, 2300)))*np.clip(1 - np.abs(np.mgrid[0:H, 0:W][1] - 648)/(200 + (np.mgrid[0:H, 0:W][0] - 1300).clip(0)*.6), 0, 1)*.4, (255, 190, 100), .6)
    sl, d = layer()
    for k in range(9):  # line of soldiers, muskets levelled
        x = 60 + k*80; y = 1480 - k*14; s = 420 - k*28
        figure(d, x, y, s); d.line([(x+s*.12, y-s*.6), (x+s*.95, y-s*.66)], fill=255, width=7)
    fx, fy, s = 930, 1800, 640; w = s*.28
    d.polygon([(fx-w*.5, fy-s*.62), (fx+w*.5, fy-s*.62), (fx+w*.95, fy-s*.12), (fx+w*.4, fy-s*.2), (fx-w*.4, fy-s*.2), (fx-w*.95, fy-s*.12)], fill=255)  # coat flung open
    d.rectangle([fx-w*.36, fy-s*.24, fx-w*.06, fy], fill=255); d.rectangle([fx+w*.06, fy-s*.24, fx+w*.36, fy], fill=255)
    d.ellipse([fx-w*.22, fy-s*.79, fx+w*.22, fy-s*.6], fill=255)
    hat = [(fx - w*.95 + 1.9*w*u, fy - s*.76 - s*.12*math.sin(math.pi*u)**.8) for u in np.linspace(0, 1, 30)] + [(fx + w*.95 - 1.9*w*u, fy - s*.75 + s*.015*math.sin(math.pi*u)) for u in np.linspace(0, 1, 30)]
    d.polygon(hat, fill=255)
    img = paint(img, m(sl), (4, 3, 2)); e, h = rimlight(sl, 8, 3); img = glow(img, e, (255, 210, 130), .9)
    finish(img, "confront")
def triumph():
    img = sky((40, 22, 8), (220, 150, 60), 24, .4)
    img = glow(img, radial(648, 1350, 1200)**1.6, (255, 220, 140), 1.3); img = glow(img, rays(648, 1350, 50, seed=12)*radial(648, 1350, 1400), (255, 235, 180), .8)
    cr, d = layer(); r = np.random.default_rng(9)
    for row, (y, s) in enumerate([(1650, 140), (1850, 210), (2150, 320), (2450, 450)]):
        n = int(W/(s*.34)) + 2
        for k in range(n): figure(d, k*s*.34 + r.uniform(-20, 20) + (row % 2)*s*.17, y + r.uniform(-15, 15), s, arms_up=r.random() < .6, musket=r.random() < .3)
    for x in (250, 640, 1020):
        d.line([(x, 1900), (x, 1250)], fill=255, width=10); d.polygon([(x, 1260), (x+230, 1300), (x+210, 1420), (x, 1400)], fill=255)
    img = paint(img, m(cr), (4, 3, 2)); e, h = rimlight(cr, 8, 3); img = glow(img, e, (255, 230, 160), 1.0)
    finish(img, "triumph")

# ---------- 12. Saint Helena ----------
def helena():
    img = sky((4, 4, 5), (16, 14, 12), 25, .4)
    img = glow(img, radial(900, 700, 110)**.5, (255, 240, 210), 1.3); img = glow(img, radial(900, 700, 700)**2.5, (200, 170, 120), .6)
    sea, d = layer(); d.rectangle([0, 1350, W, H], fill=255); img = paint(img, m(sea), (6, 6, 6))
    yy, xx = np.mgrid[0:H, 0:W]; path = np.clip(1 - np.abs(xx - 900)/(60 + (yy-1350).clip(0)*.35), 0, 1)*(yy > 1350)
    img = glow(img, path*streaks(8, .45), (230, 200, 150), .8)
    rk, d = layer(); d.polygon([(470, 1360), (520, 1300), (600, 1280), (660, 1310), (720, 1360)], fill=255)
    figure(d, 600, 1290, 70, hat=False); d.polygon([(600-15, 1290-70*.79), (600+15, 1290-70*.79), (600+7, 1290-70*.88), (600-7, 1290-70*.88)], fill=255)
    img = paint(img, m(rk), (2, 2, 2)); e, h = rimlight(rk, 3, 1); img = glow(img, e, (230, 200, 160), .7)
    finish(img, "helena")

# ---------- 13. Legacy: the Civil Code ----------
def code():
    img = sky((6, 4, 3), (16, 10, 5), 26, .3)
    img = glow(img, radial(648, 1300, 1000)**2, (255, 190, 90), 1.1); img = glow(img, rays(648, 1450, 40, seed=14)*radial(648, 1450, 1300), (255, 220, 140), .55)
    bk, d = layer()
    d.polygon([(90, 1500), (640, 1380), (640, 2000), (90, 2080)], fill=255); d.polygon([(656, 1380), (1206, 1500), (1206, 2080), (656, 2000)], fill=255)
    img = paint(img, m(bk, 1), (225, 195, 140)); img = glow(img, m(bk, 50), (255, 190, 90), .5)
    tx, d = layer()
    f = lambda s, sz: ImageFont.truetype(CINZEL, sz)
    text(d, (365, 1560), "CODE CIVIL", 64); text(d, (365, 1640), "DES FRANÇAIS", 40, weight=700); text(d, (365, 1720), "1804", 44, weight=700)
    for k in range(12):
        y = 1500 + k*40; d.line([(720, y - 18 + k*1), (1150, y + 30 + k*1)], fill=255, width=4)
    img = paint(img, m(tx, 1), (60, 35, 15), .9)
    finish(img, "code")

if __name__ == "__main__":
    import sys
    fns = [hero, corsica, outsider, school, study, harbor, cannon, alps, battle, cathedral, laurel_n, austerlitz, russia, elba, confront, triumph, helena, code]
    want = sys.argv[1:]
    for f in fns:
        if not want or f.__name__ in want: f()
