"""Blocky toy-avatar character rigs (Roblox-inspired R6-style proportions).

Each character is built from glossy plastic "parts": a rounded box head, a box
torso, and four stiff box limbs that rotate at the shoulder/hip (no elbows or
knees, like classic blocky avatars). Faces are simple flat decals. Clothing
is drawn as "shirt/pants textures" on the parts, hair and headsets are block
accessories.

Poses are plain dicts. Elbow/knee values are folded into the limb angle so
older pose definitions still read well.
"""
import math
import cairo
from engine import (poly, outline, line, ngon, shade, C, text, hexc, rect, hash01,
                    path)

INK = (0.07, 0.06, 0.09)

DEFAULT_POSE = dict(
    lean=0.0, head_rot=0.0, turn=0.0, look=(0.0, 0.0),
    arm_l=(0.12, 0.0), arm_r=(0.12, 0.0),
    leg_l=(0.03, 0.0), leg_r=(0.03, 0.0),
    squash=1.0, eyes="normal", mouth="smile", brows=0.0, brow_up=0.0,
    shatter=0.0, facing=1, hold=None, talk=0.0, stink=False,
)

# part sizes (design units, origin at the feet)
LEG_W, LEG_L = 92, 200
TORSO_W, TORSO_H = 196, 200
ARM_W, ARM_L = 90, 196
HEAD_W, HEAD_H = 150, 128
HIP_Y = -LEG_L                     # -200
SHOULDER_Y = HIP_Y - TORSO_H       # -400
HEAD_CY = SHOULDER_Y - 6 - HEAD_H / 2   # -470
DEPTH = 14                          # fake 3D extrusion


def pose(**kw):
    p = dict(DEFAULT_POSE)
    p.update(kw)
    return p


# ------------------------------------------------------------ plastic parts
def rrect_path(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def plastic_fill(ctx, x, y, w, h, col):
    """Glossy gradient (light top-left -> darker bottom-right) for the current path."""
    g = cairo.LinearGradient(x, y, x + w * 0.6, y + h)
    g.add_color_stop_rgb(0, *shade(col, 1.16))
    g.add_color_stop_rgb(0.45, *col)
    g.add_color_stop_rgb(1, *shade(col, 0.8))
    ctx.set_source(g)


def part(ctx, x, y, w, h, col, r=8, depth=DEPTH, edge=True):
    """A blocky plastic part: extruded side + top faces, rounded glossy front."""
    col = C(col)
    d = depth
    if d:
        side = [(x + w - r * 0.3, y + r * 0.3), (x + w + d, y - d + r * 0.3),
                (x + w + d, y + h - d), (x + w - r * 0.3, y + h)]
        poly(ctx, side, shade(col, 0.62))
        top = [(x + r * 0.3, y), (x + d + r * 0.3, y - d), (x + w + d, y - d), (x + w, y)]
        poly(ctx, top, shade(col, 1.25))
    ctx.new_path()
    rrect_path(ctx, x, y, w, h, r)
    plastic_fill(ctx, x, y, w, h, col)
    ctx.fill_preserve()
    if edge:
        ctx.set_source_rgb(*shade(col, 0.32))
        ctx.set_line_width(4.5)
        ctx.stroke()
    else:
        ctx.new_path()
    # specular glint
    ctx.set_source_rgba(1, 1, 1, 0.22)
    ctx.set_line_width(5)
    ctx.move_to(x + r + 4, y + 9)
    ctx.line_to(x + w * 0.45, y + 9)
    ctx.stroke()


def band(ctx, x, y, w, h, col, r=0):
    """Flat texture band painted on a part (sleeves, shoes, shorts...)."""
    ctx.new_path()
    if r:
        rrect_path(ctx, x, y, w, h, r)
    else:
        path(ctx, rect(x, y, w, h))
    plastic_fill(ctx, x, y, w, h, C(col))
    ctx.fill()


class Character:
    def __init__(self, name, skin, top, pants, shoes, hair, extra=None):
        self.name = name
        self.skin = hexc(skin)
        self.top = hexc(top)
        self.pants = hexc(pants)
        self.shoes = hexc(shoes)
        self.hair = hexc(hair)
        self.extra = extra or {}
        self.seed = sum(map(ord, name))

    # ------------------------------------------------------------ main entry
    def draw(self, ctx, x, y, s=1.0, p=None, t=0.0):
        p = p or pose()
        ctx.save()
        ctx.translate(x, y)
        sq = p["squash"]
        ctx.scale(s * p["facing"] / math.sqrt(sq), s * sq)
        if p["stink"]:
            self._stink(ctx, t, back=True)
        self._legs(ctx, p)
        ctx.save()
        ctx.translate(0, HIP_Y)
        ctx.rotate(p["lean"])
        ctx.translate(0, -HIP_Y)
        self._back_layer(ctx, p)
        self._torso(ctx, p)
        self._arms(ctx, p, t)
        self._head(ctx, p, t)
        ctx.restore()
        if p["stink"]:
            self._stink(ctx, t, back=False)
        ctx.restore()

    # ------------------------------------------------------------------ legs
    def _legs(self, ctx, p):
        e = self.extra
        for sgn, key in ((1, "leg_r"), (-1, "leg_l")):
            a, k = p[key]
            ang = a - 0.3 * k
            ctx.save()
            ctx.translate(sgn * LEG_W / 2, HIP_Y)
            ctx.rotate(-sgn * ang)
            x0 = -LEG_W / 2
            part(ctx, x0, 0, LEG_W, LEG_L, self.pants, r=6, depth=0)
            if e.get("shin"):
                band(ctx, x0 + 2, LEG_L * 0.45, LEG_W - 4, LEG_L * 0.55 - 2, e["shin"])
            if e.get("socks"):
                band(ctx, x0 + 2, LEG_L * 0.62, LEG_W - 4, LEG_L * 0.22, e["socks"])
            band(ctx, x0 + 2, LEG_L * 0.84, LEG_W - 4, LEG_L * 0.16 - 2, self.shoes, r=5)
            outline(ctx, rect(x0, 0, LEG_W, LEG_L), shade(self.pants, 0.3), 4.5)
            ctx.restore()

    # ---------------------------------------------------------- back layer
    def _back_layer(self, ctx, p):
        e = self.extra
        if e.get("hood"):
            part(ctx, -86, SHOULDER_Y - 34, 172, 60, shade(self.top, 0.82), r=20, depth=0)
        if e.get("coat"):
            part(ctx, -TORSO_W / 2 - 8, HIP_Y - 10, TORSO_W + 16, 130, shade(self.top, 0.86),
                 r=6, depth=0)

    # ----------------------------------------------------------------- torso
    def _torso(self, ctx, p):
        e = self.extra
        x0, y0 = -TORSO_W / 2, SHOULDER_Y
        part(ctx, x0, y0, TORSO_W, TORSO_H, self.top, r=8)
        if e.get("hood"):
            line(ctx, (-22, y0 + 8), (-26, y0 + 92), "#f4f4f4", 7)
            line(ctx, (22, y0 + 8), (26, y0 + 92), "#f4f4f4", 7)
            pk = [(-62, y0 + 128), (62, y0 + 128), (72, y0 + 182), (-72, y0 + 182)]
            poly(ctx, pk, shade(self.top, 0.82))
            outline(ctx, pk, shade(self.top, 0.45), 3.5)
        if e.get("jersey"):
            poly(ctx, [(-34, y0), (0, y0 + 46), (34, y0), (20, y0), (0, y0 + 26), (-20, y0)],
                 e["jersey"])
            for sgn in (-1, 1):
                line(ctx, (sgn * (TORSO_W / 2 - 10), y0 + 10), (sgn * (TORSO_W / 2 - 10),
                     y0 + TORSO_H - 8), e["jersey"], 8)
            text(ctx, e.get("number", "7"), 0, y0 + 112, 88, fill="#ffd23f", stroke="#1a1a1a", sw=6)
        if e.get("coat"):
            for sgn in (-1, 1):
                lapel = [(sgn * 10, y0), (sgn * 70, y0), (sgn * 38, y0 + 120), (sgn * 6, y0 + 150)]
                poly(ctx, lapel, shade(self.top, 1.18))
                outline(ctx, lapel, shade(self.top, 0.45), 3)
            poly(ctx, rect(x0, y0 + 160, TORSO_W, 22), shade(self.top, 0.6))
            poly(ctx, rect(-15, y0 + 157, 30, 28), "#d6b648")
            for yy in (y0 + 80, y0 + 125):
                poly(ctx, ngon(-44, yy, 7, n=8), "#3a2a14")
        if e.get("sweater"):
            for sgn in (-1, 1):
                poly(ctx, [(sgn * 6, y0), (sgn * 44, y0), (sgn * 28, y0 + 38)], "#f2f2f2")
            poly(ctx, rect(-60, y0 + 70, 120, 10), shade(self.top, 1.2))

    # ------------------------------------------------------------------ arms
    def _arms(self, ctx, p, t):
        e = self.extra
        for sgn, key in ((-1, "arm_l"), (1, "arm_r")):
            a, el = p[key]
            ang = a + 0.45 * el
            sx, sy = sgn * (TORSO_W / 2 + ARM_W / 2 - 2), SHOULDER_Y + 6
            ctx.save()
            ctx.translate(sx, sy)
            ctx.rotate(-sgn * ang)
            x0 = -ARM_W / 2
            part(ctx, x0, -6, ARM_W, ARM_L, self.top, r=8, depth=0)
            if e.get("short_sleeves"):
                band(ctx, x0 + 2, ARM_L * 0.38, ARM_W - 4, ARM_L * 0.62 - 8, self.skin, r=6)
            else:
                band(ctx, x0 + 2, ARM_L * 0.8, ARM_W - 4, ARM_L * 0.2 - 8, self.skin, r=6)
            outline(ctx, rect(x0, -6, ARM_W, ARM_L), shade(self.top, 0.3), 4.5)
            ctx.restore()
            if sgn == 1 and p["hold"]:
                hx = sx + sgn * math.sin(ang) * (ARM_L - 26)
                hy = sy + math.cos(ang) * (ARM_L - 26)
                self._held(ctx, (hx, hy), ang, p["hold"], t)

    def _held(self, ctx, hand, ang, item, t):
        hx, hy = hand
        if item == "controller":
            pts = [(hx - 54, hy - 20), (hx + 54, hy - 20), (hx + 66, hy + 20), (hx + 44, hy + 32),
                   (hx + 22, hy + 16), (hx - 22, hy + 16), (hx - 44, hy + 32), (hx - 66, hy + 20)]
            poly(ctx, pts, "#2d2d38")
            outline(ctx, pts, INK, 4)
            for i, col in enumerate(("#ff4d4d", "#4dd2ff", "#ffd84d", "#6dff7a")):
                poly(ctx, ngon(hx + 30 + (i % 2) * 14 - 7, hy - 4 + (i // 2) * 12 - 6, 5, n=8), col)
        elif item == "selfie":
            tip = (hx - 70, hy - 250)
            line(ctx, (hx, hy), tip, "#222222", 10)
            part(ctx, tip[0] - 36, tip[1] - 64, 72, 128, "#1d1d24", r=10, depth=8)
            poly(ctx, rect(tip[0] - 28, tip[1] - 54, 56, 106), "#58c6ff")
            poly(ctx, ngon(tip[0] + 16, tip[1] - 44, 6, n=8), "#ff3b3b")
        elif item == "pointer":
            line(ctx, (hx, hy), (hx + 220, hy - 160), "#8a5a2b", 11)
            poly(ctx, ngon(hx + 220, hy - 160, 10, n=8), "#d63c3c")

    # ------------------------------------------------------------------ head
    def _head(self, ctx, p, t):
        e = self.extra
        ctx.save()
        ctx.translate(0, SHOULDER_Y)
        ctx.rotate(p["head_rot"])
        ctx.translate(0, -SHOULDER_Y)
        turn = p["turn"]
        hx = turn * 8
        x0, y0 = hx - HEAD_W / 2, HEAD_CY - HEAD_H / 2
        if p["shatter"] > 0:
            self._head_shatter(ctx, x0, y0, p["shatter"])
            ctx.restore()
            return
        poly(ctx, rect(-26, SHOULDER_Y - 10, 52, 14), shade(self.skin, 0.75))  # neck
        if e.get("headset"):  # band behind the head
            col = C(e["headset"])
            ctx.new_path()
            ctx.set_source_rgb(*shade(col, 0.55))
            ctx.set_line_width(18)
            ctx.arc(hx, HEAD_CY + 4, HEAD_W / 2 + 10, math.pi * 1.04, math.pi * 1.96)
            ctx.stroke()
        part(ctx, x0, y0, HEAD_W, HEAD_H, self.skin, r=34, depth=12)
        fx = hx + turn * 34
        if e.get("beard"):
            bd = [(x0 + 4, HEAD_CY - 6), (x0 + 22, HEAD_CY - 6), (fx - 26, HEAD_CY + 30),
                  (fx + 26, HEAD_CY + 30), (x0 + HEAD_W - 22, HEAD_CY - 6),
                  (x0 + HEAD_W - 4, HEAD_CY - 6), (x0 + HEAD_W - 10, y0 + HEAD_H - 14),
                  (x0 + HEAD_W - 36, y0 + HEAD_H), (x0 + 36, y0 + HEAD_H), (x0 + 10, y0 + HEAD_H - 14)]
            poly(ctx, bd, self.hair)
        self._face(ctx, p, fx)
        self._hair(ctx, x0, y0, hx)
        if e.get("headset"):
            col = C(e["headset"])
            for sgn in (-1, 1):
                cx = hx + sgn * (HEAD_W / 2 + 6)
                part(ctx, cx - 22, HEAD_CY - 30, 44, 64, col, r=14, depth=0)
                if e.get("headset_ring"):
                    poly(ctx, rect(cx - 10, HEAD_CY - 18, 20, 40), e["headset_ring"])
            if e.get("mic"):
                line(ctx, (hx - HEAD_W / 2 - 4, HEAD_CY + 20), (fx - 50, HEAD_CY + 40), "#1d1d1d", 8)
                poly(ctx, ngon(fx - 50, HEAD_CY + 40, 11, n=8), "#333")
        if e.get("glasses"):
            for sgn in (-1, 1):
                outline(ctx, rect(fx + sgn * 32 - 25, HEAD_CY - 34, 50, 36), "#151515", 7)
            line(ctx, (fx - 7, HEAD_CY - 18), (fx + 7, HEAD_CY - 18), "#151515", 6)
        ctx.restore()

    def _head_shatter(self, ctx, x0, y0, k):
        """Head pops apart into flying blocks."""
        n = 3
        cw, ch = HEAD_W / n, HEAD_H / n
        d = k * 300
        for i in range(n):
            for j in range(n):
                cx = x0 + (i + 0.5) * cw
                cy = y0 + (j + 0.5) * ch
                dx, dy = cx - (x0 + HEAD_W / 2), cy - (y0 + HEAD_H / 2) - 20
                L = math.hypot(dx, dy) or 1
                ox = dx / L * d * (0.7 + hash01(self.seed, i, j))
                oy = dy / L * d - k * 60
                ctx.save()
                ctx.translate(cx + ox, cy + oy)
                ctx.rotate((hash01(i, j, 3) - 0.5) * k * 6)
                col = self.hair if j == 0 else self.skin
                part(ctx, -cw / 2, -ch / 2, cw, ch, col, r=6, depth=6)
                ctx.restore()

    def _hair(self, ctx, x0, y0, hx):
        kind = self.extra.get("hair_style", "short")
        col = self.hair
        if kind == "short":
            part(ctx, x0 - 4, y0 - 14, HEAD_W + 8, 44, col, r=16, depth=10)
            poly(ctx, rect(x0 - 4, y0 + 16, 16, 34), col)
            poly(ctx, rect(x0 + HEAD_W - 12, y0 + 16, 16, 34), col)
        elif kind == "shaggy":
            part(ctx, x0 - 14, y0 - 26, HEAD_W + 28, 56, col, r=18, depth=10)
            bangs = [(x0 - 14, y0 + 20)]
            for i in range(7):
                bx = x0 - 6 + i * (HEAD_W + 12) / 6
                bangs.append((bx, y0 + 52 + (i % 2) * 12))
                bangs.append((bx + (HEAD_W + 12) / 12, y0 + 24))
            bangs += [(x0 + HEAD_W + 14, y0 + 20), (x0 + HEAD_W + 14, y0 + 90),
                      (x0 + HEAD_W - 2, y0 + 90), (x0 + HEAD_W - 2, y0 + 30),
                      (x0 + 2, y0 + 30), (x0 + 2, y0 + 90), (x0 - 14, y0 + 90)]
            poly(ctx, bangs, col)
            outline(ctx, bangs, shade(col, 0.4), 3.5)
        elif kind == "slick":
            part(ctx, x0 - 4, y0 - 16, HEAD_W + 8, 40, col, r=14, depth=10)
            part(ctx, x0 + 10, y0 - 40, HEAD_W * 0.62, 34, col, r=16, depth=8)
            line(ctx, (x0 + 24, y0 - 28), (x0 + 70, y0 - 32), shade(col, 2.6), 6, 0.8)

    # ------------------------------------------------------------------ face
    def _face(self, ctx, p, fx):
        eyes, mouth = p["eyes"], p["mouth"]
        lx, ly = p["look"]
        ey = HEAD_CY - 14
        if eyes == "shades":
            g = [(fx - 66, ey - 18), (fx + 66, ey - 18), (fx + 62, ey + 12), (fx + 10, ey + 12),
                 (fx, ey + 4), (fx - 10, ey + 12), (fx - 62, ey + 12)]
            poly(ctx, g, "#0b0b10")
            line(ctx, (fx - 50, ey - 8), (fx - 30, ey - 8), "#ffffff", 5, 0.85)
            line(ctx, (fx + 22, ey - 8), (fx + 42, ey - 8), "#ffffff", 5, 0.85)
        else:
            for sgn in (-1, 1):
                cx = fx + sgn * 30
                if eyes == "closed":
                    ctx.new_path()
                    ctx.set_source_rgb(*INK)
                    ctx.set_line_width(7)
                    ctx.arc(cx, ey + 6, 12, math.pi * 1.1, math.pi * 1.9)
                    ctx.stroke()
                    continue
                if eyes == "wide":
                    poly(ctx, ngon(cx, ey, 21, 23, 16), "#ffffff")
                    outline(ctx, ngon(cx, ey, 21, 23, 16), INK, 4)
                    poly(ctx, ngon(cx + lx * 9, ey + ly * 9, 6.5, n=12), INK)
                else:
                    ox, oy = lx * 6, ly * 5
                    poly(ctx, ngon(cx + ox, ey + oy, 9.5, 17, 14), INK)
                    poly(ctx, ngon(cx + ox - 2.5, ey + oy - 7, 3, n=8), "#ffffff")
                    if eyes == "side":
                        poly(ctx, rect(cx - 16, ey - 22, 32, 20), self.skin)
                        line(ctx, (cx - 14, ey - 2), (cx + 14, ey - 2), INK, 6)
            show = (eyes == "angry" or abs(p["brows"]) > 0.05 or p["brow_up"] > 0.05
                    or eyes == "side")
            if show:
                b = p["brows"] + (1.0 if eyes == "angry" else 0)
                by = ey - 30 - p["brow_up"] * 14
                for sgn in (-1, 1):
                    cx = fx + sgn * 30
                    tilt = b * 8 * sgn
                    if eyes == "side" and sgn == 1:
                        tilt -= 7
                    line(ctx, (cx - 15, by + tilt), (cx + 15, by - tilt), INK, 7)
        my = HEAD_CY + 26
        if self.extra.get("mustache") and mouth not in ("scream", "bark"):
            poly(ctx, rect(fx - 20, my - 14, 40, 6), shade(self.hair, 1.4))
        ctx.new_path()
        ctx.set_source_rgb(*INK)
        if mouth == "smile":
            ctx.set_line_width(7)
            ctx.arc(fx, my - 16, 24, math.pi * 0.2, math.pi * 0.8)
            ctx.stroke()
        elif mouth == "smirk":
            line(ctx, (fx - 18, my + 2), (fx + 22, my - 8), INK, 7)
        elif mouth == "flat":
            line(ctx, (fx - 16, my), (fx + 16, my), INK, 7)
        elif mouth == "frown":
            ctx.set_line_width(7)
            ctx.arc(fx, my + 18, 20, math.pi * 1.25, math.pi * 1.75)
            ctx.stroke()
        elif mouth == "open":
            o = 4 + 13 * p["talk"]
            poly(ctx, ngon(fx, my, 15, o, 14), "#2a0d10")
        elif mouth in ("scream", "bark"):
            rx, ry = (28, 26) if mouth == "scream" else (36, 20)
            poly(ctx, ngon(fx, my + 4, rx, ry, 16), "#2a0d10")
            poly(ctx, ngon(fx, my + 4 + ry * 0.5, rx * 0.55, ry * 0.35, 12), "#e05a6a")
            poly(ctx, rect(fx - rx * 0.7, my + 4 - ry * 0.85, rx * 1.4, ry * 0.32), "#ffffff")
        elif mouth == "grin":
            g = rect(fx - 48, my - 14, 96, 26)
            poly(ctx, g, "#fbfbf0")
            for i in range(-3, 4):
                line(ctx, (fx + i * 13, my - 14), (fx + i * 13, my + 12), "#a9a48c", 3)
            line(ctx, (fx - 46, my - 1), (fx + 46, my - 1), "#a9a48c", 3)
            outline(ctx, g, INK, 5)

    # ----------------------------------------------------------------- stink
    def _stink(self, ctx, t, back):
        col = hexc("#7bdc4a")
        for i in range(3 if back else 2):
            sx = (-150 + i * 150) if back else (-200 + i * 400)
            ph = (t * 0.9 + i * 0.37) % 1.0
            alpha = math.sin(ph * math.pi) * 0.85
            ctx.new_path()
            ctx.set_source_rgba(col[0], col[1], col[2], alpha)
            ctx.set_line_width(10)
            base_y = -220 - ph * 360
            ctx.move_to(sx + math.sin(base_y * 0.03 + t * 4) * 18, base_y)
            for k in range(1, 9):
                yy = base_y - k * 22
                ctx.line_to(sx + math.sin(yy * 0.03 + t * 4 + i) * 18, yy)
            ctx.stroke()


# ------------------------------------------------------------------ the cast
KAI = Character("kai", skin="#7b4b2f", top="#e2332b", pants="#5d6170", shoes="#f1f1f1",
                hair="#16110e",
                extra=dict(hood=True, headset="#26262e", headset_ring="#e2332b", mic=True,
                           mustache=True, hair_style="short"))

SPEED = Character("speed", skin="#5b3621", top="#d4202c", pants="#14532d", shoes="#ffd23f",
                  hair="#121010",
                  extra=dict(jersey="#1f7a3a", number="7", short_sleeves=True,
                             shin="#5b3621", socks="#ffffff", hair_style="short"))

JYNX = Character("jynxzi", skin="#f0c6a2", top="#2a2a34", pants="#17171c", shoes="#e94f4f",
                 hair="#6e4a2a",
                 extra=dict(hood=True, headset="#f2f2f2", hair_style="shaggy"))

JOE = Character("joe", skin="#8a5a3b", top="#35577a", pants="#2c2c2c", shoes="#4a3220",
                hair="#191919",
                extra=dict(glasses=True, beard=True, sweater=True, hair_style="short"))

BLUD = Character("blud", skin="#d8ae88", top="#b38b52", pants="#2a2a2a", shoes="#3a2a1a",
                 hair="#0f0f0f",
                 extra=dict(coat=True, hair_style="slick"))


def blud_pose(**kw):
    base = dict(eyes="shades", mouth="grin", stink=True)
    base.update(kw)
    return pose(**base)
