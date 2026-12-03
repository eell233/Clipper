"""Timeline, scenes, overlays and effects. render_frame(i) -> RGB bytes for frame i."""
import math

import numpy as np
from PIL import Image, ImageDraw

from gfx import (BLUE, FONT_BLACK, GREEN, INK, POSES, RED, WHITE, YELLOW, Cam, H, IDENT, W, FPS, blend_pose,
                 circle, clamp, cloud_shape, col, draw_fish, draw_mesh, draw_poly_cloud, draw_sandwich,
                 draw_seagull, draw_steve, draw_word, ease_in, ease_in_out, ease_out, ease_out_back,
                 ghost_layer, green_check, hash01, layout_words, lerp, line, make_mesh, mix, mogger_layer,
                 mogger_points, ngon, noise1, pick3, poly, red_x, rot_pts, run_pose, seg, set_grade, shade,
                 star4, steve_joints, text_w, font, HR, ease_out_elastic)

DURATION = 60.0
NFRAMES = int(DURATION * FPS)

# =====================================================================================
#  SOUND EVENT LIST (consumed by audio.py).  (time, name, gain, kwargs)
# =====================================================================================
SFX = []


def sfx(t, name, gain=1.0, **kw):
    SFX.append((t, name, gain, kw))


# =====================================================================================
#  OVERLAYS
# =====================================================================================
OVERLAYS = []
ANCH = {}  # per-frame screen anchors set by scenes (e.g. steve head)


class Caption:
    """Big bold tip caption, words pop in one at a time, panel shatters on exit."""

    def __init__(self, text, t0, t1, y=330, size=78, panel=INK, hi=YELLOW, wd=0.075, maxw=880, sound=True,
                 shatter=True, pitch=1.0, uid=0):
        self.words = text.split(" ")
        self.t0, self.t1, self.y, self.size, self.panel, self.hi = t0, t1, y, size, panel, hi
        self.wd, self.maxw, self.shatter, self.uid = wd, maxw, shatter, uid or int(t0 * 100)
        self.lines, self.sp = layout_words(self.words, size, maxw)
        self.lh = size * 1.18
        self.boxh = self.lh * len(self.lines) + size * 0.55
        self.boxw = max(sum(w for _, w in ln) + self.sp * (len(ln) - 1) for ln in self.lines) + size * 0.9
        if sound:
            sfx(t0, "whoosh_small", 0.35)
            for i, _ in enumerate([w for w in self.words if w != "\n"]):
                sfx(t0 + i * wd, "pop", 0.55, pitch=pitch * (1 + 0.04 * (i % 4)))
            if shatter:
                sfx(t1, "shard", 0.35)

    def active(self, t):
        return self.t0 <= t < self.t1 + (0.4 if self.shatter else 0.15)

    def box(self):
        x0, y0 = W / 2 - self.boxw / 2, self.y
        return x0, y0, x0 + self.boxw, y0 + self.boxh

    def draw(self, img, d, t):
        x0, y0, x1, y1 = self.box()
        sk = self.size * 0.18
        if t >= self.t1:
            if not self.shatter:
                return
            p = (t - self.t1) / 0.4
            nx, ny = 7, 3
            for j in range(ny):
                for i in range(nx):
                    for tri in range(2):
                        k = (j * nx + i) * 2 + tri
                        ax, ay = lerp(x0, x1, i / nx), lerp(y0, y1, j / ny)
                        bx, by = lerp(x0, x1, (i + 1) / nx), lerp(y0, y1, (j + 1) / ny)
                        pts = [(ax, ay), (bx, ay), (ax, by)] if tri == 0 else [(bx, ay), (bx, by), (ax, by)]
                        cx = sum(p_[0] for p_ in pts) / 3
                        cy = sum(p_[1] for p_ in pts) / 3
                        vx = (cx - W / 2) * 1.6 + (hash01(self.uid, k, 1) - 0.5) * 900
                        vy = -300 - hash01(self.uid, k, 2) * 600
                        dx, dy = vx * p * 0.4, vy * p * 0.4 + 2400 * (p * 0.4) ** 2
                        sc = 1 - p
                        ang = (hash01(self.uid, k, 3) - 0.5) * 8 * p
                        pp = [(cx + (px - cx) * sc + dx, cy + (py - cy) * sc + dy) for px, py in pts]
                        pp = rot_pts(pp, cx + dx, cy + dy, ang)
                        d.polygon(pp, fill=self.panel if (k % 3) else shade(self.panel, 1.6) if self.panel != INK else (60, 58, 80))
            return
        # panel pop
        pp = ease_out_back(seg(t, self.t0, self.t0 + 0.18), 2.2)
        cx, cy = W / 2, (y0 + y1) / 2
        hw, hh = self.boxw / 2 * pp, self.boxh / 2 * pp
        shadow = [(cx - hw + 12, cy - hh + 14), (cx + hw + sk + 12, cy - hh + 14), (cx + hw + 12, cy + hh + 14),
                  (cx - hw - sk + 12, cy + hh + 14)]
        d.polygon(shadow, fill=(0, 0, 0))
        d.polygon([(cx - hw, cy - hh), (cx + hw + sk, cy - hh), (cx + hw, cy + hh), (cx - hw - sk, cy + hh)],
                  fill=self.panel)
        # words
        idx = 0
        for li, ln in enumerate(self.lines):
            lw = sum(w for _, w in ln) + self.sp * (len(ln) - 1)
            x = W / 2 - lw / 2
            yy = y0 + self.size * 0.28 + self.lh * li + self.lh / 2
            for (w, ww) in ln:
                tw = self.t0 + 0.06 + idx * self.wd
                idx += 1
                if t < tw:
                    x += ww + self.sp
                    continue
                sc = ease_out_back(seg(t, tw, tw + 0.16), 2.6)
                hl = "*" in w
                word = w.replace("*", "")
                fill = self.hi if hl else WHITE
                draw_word(img, d, word, x + ww / 2, yy, self.size * max(0.05, sc), fill,
                          stroke=max(1, int(self.size * 0.07)), stroke_fill=INK, shadow=int(self.size * 0.07))
                x += ww + self.sp


class Bubble:
    """Speech / thought bubble with pop-in + blip."""

    def __init__(self, text, t0, t1, anchor="steve", dx=150, dy=-130, size=58, thought=False, fixed=None,
                 tail=True):
        self.text, self.t0, self.t1, self.anchor, self.dx, self.dy = text, t0, t1, anchor, dx, dy
        self.size, self.thought, self.fixed, self.tail = size, thought, fixed, tail
        self.words = text.split(" ")
        self.lines, self.sp = layout_words(self.words, size, 760, gap=0.25)
        self.w = max(sum(w for _, w in ln) + self.sp * (len(ln) - 1) for ln in self.lines) + size * 1.1
        self.h = size * 1.2 * len(self.lines) + size * 0.8
        sfx(t0, "blip", 0.7, pitch=1.0 + (hash01(t0) - 0.5) * 0.3)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        if self.fixed:
            ax, ay = self.fixed
        else:
            if self.anchor not in ANCH:
                return
            ax, ay = ANCH[self.anchor]
        p_in = ease_out_back(seg(t, self.t0, self.t0 + 0.2), 2.4)
        p_out = 1 - ease_in(seg(t, self.t1 - 0.12, self.t1))
        sc = p_in * p_out
        if sc <= 0.02:
            return
        cx = clamp(ax + self.dx, 80 + self.w / 2 + 6, 1000 - self.w / 2 - 6)
        cy = max(262 + self.h / 2, ay + self.dy)
        hw, hh = self.w / 2 * sc, self.h / 2 * sc
        # low poly bubble = octagon-ish
        k = 0.28
        pts = [(cx - hw, cy - hh * (1 - k)), (cx - hw * (1 - k * 0.6), cy - hh), (cx + hw * (1 - k * 0.6), cy - hh),
               (cx + hw, cy - hh * (1 - k)), (cx + hw, cy + hh * (1 - k)), (cx + hw * (1 - k * 0.6), cy + hh),
               (cx - hw * (1 - k * 0.6), cy + hh), (cx - hw, cy + hh * (1 - k))]
        if self.tail and not self.fixed:
            tx, ty = ax + (cx - ax) * 0.15, ay - 10
            bx = clamp(ax, cx - hw * 0.6, cx + hw * 0.6)
            tail = [(bx - 22 * sc, cy + hh - 4), (bx + 22 * sc, cy + hh - 4), (lerp(bx, tx, sc), lerp(cy + hh, ty, sc))]
            if cy + hh < ay - 20:
                d.polygon([(x, y) for x, y in tail], fill=INK)
                d.polygon([(x + 0, y) for x, y in tail], fill=WHITE, outline=INK, width=6)
        d.polygon([(x + 8, y + 10) for x, y in pts], fill=(0, 0, 0))
        d.polygon(pts, fill=WHITE, outline=INK, width=6)
        if self.tail and not self.fixed and cy + hh < ay - 20:
            # cover outline seam at tail root
            d.polygon([(bx - 18 * sc, cy + hh - 6), (bx + 18 * sc, cy + hh - 6), (bx, cy + hh + 6)], fill=WHITE)
        lh = self.size * 1.2
        for li, ln in enumerate(self.lines):
            lw = sum(w for _, w in ln) + self.sp * (len(ln) - 1)
            x = cx - lw * sc / 2
            yy = cy + (li - (len(self.lines) - 1) / 2) * lh * sc
            for (w, ww) in ln:
                draw_word(img, d, w.strip("*"), x + ww * sc / 2, yy, self.size * sc,
                          RED if w.startswith("*") else INK)
                x += (ww + self.sp) * sc


class ThoughtCloud:
    """Thought-cloud vignette containing a mini scene; red X (bad) slams in, then it pops."""

    def __init__(self, t0, x_t, t1, kind, cx=560, cy=790, w=660, h=400, text=""):
        self.t0, self.xt, self.t1, self.kind = t0, x_t, t1, kind
        self.cx, self.cy, self.w, self.h = cx, cy, w, h
        sfx(t0, "thought", 0.6)
        sfx(x_t, "buzzer", 0.75)
        sfx(x_t, "impact_small", 0.5)
        sfx(t1 - 0.15, "pop", 0.6, pitch=0.7)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.28), 1.8) * (1 - ease_in(seg(t, self.t1 - 0.18, self.t1)))
        if p < 0.02:
            return
        hx, hy = ANCH.get("steve", (self.cx, self.cy + 300))
        # trail puffs
        for i, k in enumerate((0.22, 0.45, 0.68)):
            px, py = lerp(hx + 40, self.cx - self.w * 0.2, k), lerp(hy - 30, self.cy + self.h * 0.45, k)
            r = (14 + i * 9) * p
            poly(d, IDENT, ngon(px + 3, py + 5, r, 7), (0, 0, 0), grade=False)
            poly(d, IDENT, ngon(px, py, r, 7), (245, 248, 255), grade=False)
        w, h = self.w * p, self.h * p
        pts = cloud_shape(self.cx, self.cy, w, h, seed=2, n=16)
        d.polygon([(x + 10, y + 12) for x, y in pts], fill=(0, 0, 0))
        draw_poly_cloud(d, IDENT, self.cx, self.cy, w, h, [(248, 250, 255), (232, 238, 250), (214, 222, 240)], seed=2, grade=False)
        d.polygon(pts, outline=INK, width=5)
        if p > 0.9:
            self.mini(img, d, t)
        if t >= self.xt:
            q = ease_out_back(seg(t, self.xt, self.xt + 0.16), 2.5)
            red_x(d, self.cx, self.cy, 170 * q, ang=(1 - q) * 0.6)

    def mini(self, img, d, t):
        lt = t - self.t0
        cx, cy = self.cx, self.cy
        s = 0.42
        floor = cy + 125
        if self.kind == "fish":
            # wet sand floor + looming wave + mini Steve reaching for fish
            d.polygon([(cx - 260, floor), (cx + 260, floor), (cx + 230, floor + 26), (cx - 230, floor + 26)],
                      fill=(170, 140, 95))
            wave_h = 90 + 120 * seg(lt, 0.2, 1.0)
            wx = cx - 250
            d.polygon([(wx, floor), (wx, floor - wave_h), (wx + 70, floor - wave_h - 30), (wx + 130, floor - wave_h + 10),
                       (wx + 95, floor - wave_h + 35), (wx + 120, floor)], fill=(40, 150, 205))
            d.polygon([(wx + 70, floor - wave_h - 30), (wx + 130, floor - wave_h + 10), (wx + 95, floor - wave_h + 35)],
                      fill=(220, 245, 250))
            draw_fish(d, IDENT, cx + 120, floor - 8, 0.8, t, seed=3)
            draw_steve(img, d, IDENT, cx + 30, floor, s, 1, POSES["crouch"], expr="happy", t=t, grade=False)
        elif self.kind == "outside":
            # doorway exit; mini Steve sprinting through falling debris
            d.polygon([(cx - 260, floor), (cx + 260, floor), (cx + 230, floor + 26), (cx - 230, floor + 26)],
                      fill=(150, 150, 160))
            # building edge + falling bricks/glass
            d.polygon([(cx + 120, floor), (cx + 120, cy - 120), (cx + 250, cy - 100), (cx + 250, floor)],
                      fill=(200, 120, 90))
            for i in range(6):
                fx = cx - 120 + i * 50
                fy = cy - 150 + ((lt * 500 + i * 70) % 260)
                d.polygon(rot_pts([(fx - 14, fy - 9), (fx + 14, fy - 9), (fx + 14, fy + 9), (fx - 14, fy + 9)], fx, fy,
                                  lt * 5 + i), fill=(170, 90, 70) if i % 2 else (170, 220, 240))
            ph = lt * 16
            draw_steve(img, d, IDENT, cx - 30 + lt * 30, floor, s, 1, run_pose(ph, 18), expr="shock", t=t, grade=False)
        elif self.kind == "doorway":
            d.polygon([(cx - 260, floor), (cx + 260, floor), (cx + 230, floor + 26), (cx - 230, floor + 26)],
                      fill=(200, 150, 100))
            # door frame
            fx0, fx1, fy = cx - 75, cx + 75, cy - 140
            d.polygon([(fx0 - 16, floor), (fx0 - 16, fy - 16), (fx1 + 16, fy - 16), (fx1 + 16, floor), (fx1, floor),
                       (fx1, fy), (fx0, fy), (fx0, floor)], fill=(150, 100, 60))
            # flying stuff
            for i in range(4):
                ox = cx - 230 + ((lt * 380 + i * 120) % 460)
                oy = cy - 60 + 50 * math.sin(i * 2 + lt * 3)
                d.polygon(ngon(ox, oy, 15, 3, lt * 6 + i), fill=(120, 120, 140))
            pose = POSES["hips"]
            draw_steve(img, d, IDENT, cx, floor, s, 1, pose, expr="smug", t=t, grade=False)


class XCheck:
    def __init__(self, t0, t1, kind="check", x=540, y=820, r=150):
        self.t0, self.t1, self.kind, self.x, self.y, self.r = t0, t1, kind, x, y, r
        if kind == "check":
            sfx(t0, "ding", 0.8)
            sfx(t0, "sparkle", 0.4)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        q = ease_out_back(seg(t, self.t0, self.t0 + 0.2), 2.4) * (1 - ease_in(seg(t, self.t1 - 0.15, self.t1)))
        if q < 0.02:
            return
        if self.kind == "check":
            green_check(d, self.x, self.y, self.r * q, ang=(1 - q) * -0.5)
            for i in range(6):
                a = i * math.pi / 3 + t * 2
                rr = self.r * (1.3 + 0.3 * seg(t, self.t0, self.t1))
                poly(d, IDENT, star4(self.x + math.cos(a) * rr, self.y + math.sin(a) * rr, 26 * q, t * 3), YELLOW,
                     grade=False)


class RoundCard:
    def __init__(self, t0, t1, n, sub):
        self.t0, self.t1, self.n, self.sub = t0, t1, n, sub
        sfx(t0, "whoosh", 0.6)
        sfx(t0 + 0.08, "round_sting", 1.0)
        sfx(t0 + 0.32, "whoosh_small", 0.5)
        sfx(t0 + 0.75, "impact_small", 0.6)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        lt = t - self.t0
        out = ease_in(seg(t, self.t1 - 0.18, self.t1))
        # speed lines
        for i in range(14):
            yy = 560 + i * 45 + 20 * math.sin(i * 3.1)
            x = ((lt * 2600 + hash01(i, 5) * 1400) % 1600) - 300
            ln = 160 + 200 * hash01(i, 6)
            d.polygon([(x, yy), (x + ln, yy - 4), (x + ln, yy + 4)], fill=(255, 255, 255))
        sc = ease_out_back(seg(lt, 0.05, 0.3), 1.6)
        size = 190 * (2.2 - 1.2 * sc) if sc < 1 else 190
        y = 790 - out * 900
        # gold slab behind
        q = ease_out(seg(lt, 0.0, 0.2))
        d.polygon([(0, y - 150 * q), (W, y - 190 * q), (W, y + 120 * q), (0, y + 160 * q)], fill=(18, 16, 30))
        d.polygon([(0, y + 160 * q - 14), (W, y + 120 * q - 14), (W, y + 120 * q), (0, y + 160 * q)], fill=YELLOW)
        d.polygon([(0, y - 150 * q), (W, y - 190 * q), (W, y - 190 * q + 14), (0, y - 150 * q + 14)], fill=YELLOW)
        if lt > 0.05:
            draw_word(img, d, f"ROUND {self.n}", W / 2, y - 20, size, YELLOW, stroke=12, stroke_fill=INK, shadow=12)
        if lt > 0.32:
            p = ease_out_back(seg(lt, 0.32, 0.55), 1.8)
            sx = W / 2 + (1 - p) * 900
            tw = text_w(self.sub, 96) + 80
            d.polygon([(sx - tw / 2 + 20, y + 95), (sx + tw / 2 + 20, y + 95), (sx + tw / 2 - 20, y + 205),
                       (sx - tw / 2 - 20, y + 205)], fill=RED)
            draw_word(img, d, self.sub, sx, y + 150, 96, WHITE, stroke=6, stroke_fill=INK, shadow=8)
        if lt > 0.75:
            p = ease_out_back(seg(lt, 0.75, 0.9), 3)
            draw_word(img, d, "SURVIVE!", W / 2, y - 250, 92 * p, WHITE, stroke=8, stroke_fill=RED, shadow=8)


class Tracker:
    def __init__(self, t0, t1, fills):
        self.t0, self.t1, self.fills = t0, t1, fills

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.3)) * (1 - ease_in(seg(t, self.t1 - 0.2, self.t1)))
        if p < 0.02:
            return
        n = sum(1 for f in self.fills if t >= f)
        x0, y0 = 80 - (1 - p) * 400, 266
        d.polygon([(x0 + 8, y0 + 10), (x0 + 400 + 8, y0 + 10), (x0 + 380 + 8, y0 + 96), (x0 - 20 + 8, y0 + 96)],
                  fill=(0, 0, 0))
        d.polygon([(x0, y0), (x0 + 400, y0), (x0 + 380, y0 + 86), (x0 - 20, y0 + 86)], fill=INK)
        draw_word(img, d, "SIGNS", x0 + 82, y0 + 43, 40, WHITE)
        draw_word(img, d, f"{max(n, 0)}/3", x0 + 338, y0 + 43, 44, YELLOW)
        for i in range(3):
            cx, cy = x0 + 175 + i * 50, y0 + 43
            filled = t >= self.fills[i]
            sc = 1.0
            if filled:
                sc = 1 + 0.6 * (1 - ease_out(seg(t, self.fills[i], self.fills[i] + 0.3)))
            r = 19 * sc
            dia = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            d.polygon(dia, fill=YELLOW if filled else (70, 68, 90), outline=WHITE if filled else None, width=3)


class NameCard:
    """⚠️ THE MOGGER HAS ENTERED THE CHAT — fighting-game slam."""

    def __init__(self, t0, t1, y=1255):
        self.t0, self.t1, self.y = t0, t1, y
        sfx(t0 - 0.12, "whoosh", 0.7)
        sfx(t0, "slam", 1.0)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.22), 1.4)
        o = ease_in(seg(t, self.t1 - 0.2, self.t1))
        dx = (1 - p) * 1200 - o * 1300
        y = self.y
        jit = (noise1(t * 30, 3) * 6) if t < self.t0 + 0.4 else 0
        band = [(0 + dx, y + 20), (W + dx, y - 10), (W + dx, y + 215), (0 + dx, y + 240)]
        d.polygon([(x + 10, yy + 12) for x, yy in band], fill=(0, 0, 0))
        d.polygon(band, fill=(20, 18, 30))
        # hazard stripes
        for edge in (0, 1):
            y_a = y + (8 if edge == 0 else 210)
            for i in range(-2, 24):
                x = i * 56 + dx + ((t * 120) % 56)
                ya = y_a + (1 - x / W) * 26 - 12 if edge == 0 else y_a + (1 - x / W) * 26 - 8
                d.polygon([(x, ya), (x + 28, ya), (x + 14, ya + 22), (x - 14, ya + 22)], fill=YELLOW)
        draw_word(img, d, "⚠️", 200 + dx + jit, y + 82, 78, YELLOW)
        draw_word(img, d, "THE MOGGER", 590 + dx + jit, y + 84, 92, YELLOW, stroke=6, stroke_fill=INK, shadow=8)
        draw_word(img, d, "HAS ENTERED THE CHAT", 540 + dx, y + 168, 58, WHITE, stroke=5, stroke_fill=INK, shadow=6)


class Loading:
    def __init__(self, t0, t1, y=1230):
        self.t0, self.t1, self.y = t0, t1, y
        n = 6
        for i in range(n):
            sfx(t0 + 0.15 + i * (t1 - t0 - 0.35) / n, "beep", 0.45, pitch=1 + i * 0.06)
        sfx(t1 - 0.15, "respawn", 0.8)

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.2))
        y = self.y
        dots = "." * (1 + int((t - self.t0) * 6) % 3)
        draw_word(img, d, "RESPAWNING" + dots, W / 2 + (len(dots) - 2) * 8, y, 84 * p, WHITE, stroke=7, stroke_fill=INK,
                  shadow=8)
        bw, bh = 640, 56
        x0 = W / 2 - bw / 2
        yy = y + 80
        d.polygon([(x0 + 10, yy + 10), (x0 + bw + 10, yy + 10), (x0 + bw + 10, yy + bh + 10), (x0 + 10, yy + bh + 10)],
                  fill=(0, 0, 0))
        d.rectangle([x0, yy, x0 + bw, yy + bh], fill=INK, outline=WHITE, width=5)
        frac = ease_in_out(seg(t, self.t0 + 0.1, self.t1 - 0.1))
        nseg = 12
        for i in range(int(frac * nseg + 0.999)):
            sx = x0 + 10 + i * (bw - 20) / nseg
            d.polygon([(sx + 4, yy + 10), (sx + (bw - 20) / nseg - 2, yy + 10), (sx + (bw - 20) / nseg - 10, yy + bh - 10),
                       (sx - 4, yy + bh - 10)], fill=GREEN)


class Label:
    """Floating 'THE MOGGER' label tied to an anchor."""

    def __init__(self, t0, t1, anchor="mogger"):
        self.t0, self.t1, self.anchor = t0, t1, anchor

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        if self.anchor not in ANCH:
            return
        ax, ay = ANCH[self.anchor]
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.25))
        if p < 0.05:
            return
        bob = math.sin(t * 4) * 8
        cx = clamp(ax, 300, 780)
        cy = max(300, ay - 70) + bob
        tw = text_w("THE MOGGER", 46) + 50
        hw, hh = tw / 2 * p, 38 * p
        d.polygon([(cx - hw + 7, cy - hh + 8), (cx + hw + 7, cy - hh + 8), (cx + hw + 7, cy + hh + 8),
                   (cx - hw + 7, cy + hh + 8)], fill=(0, 0, 0))
        d.polygon([(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)], fill=RED,
                  outline=WHITE, width=4)
        d.polygon([(cx - 16 * p, cy + hh), (cx + 16 * p, cy + hh), (cx, cy + hh + 22 * p)], fill=RED)
        draw_word(img, d, "THE MOGGER", cx, cy + 2, 46 * p, WHITE, stroke=3, stroke_fill=INK)


class Timer:
    """Stopwatch counting up to 20+ seconds (sign 1)."""

    def __init__(self, t0, t1, x=820, y=1060):
        self.t0, self.t1, self.x, self.y = t0, t1, x, y

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.25)) * (1 - ease_in(seg(t, self.t1 - 0.15, self.t1)))
        if p < 0.03:
            return
        x, y = self.x, self.y
        secs = int(lerp(0, 20, seg(t, self.t0 + 0.2, self.t0 + 2.0)))
        over = secs >= 20
        r = 92 * p * (1 + (0.06 * math.sin(t * 20) if over else 0))
        poly(d, IDENT, ngon(x + 8, y + 10, r, 10), (0, 0, 0), False)
        poly(d, IDENT, [(x - 18 * p, y - r - 22 * p), (x + 18 * p, y - r - 22 * p), (x + 14 * p, y - r + 4),
                        (x - 14 * p, y - r + 4)], INK, False)
        poly(d, IDENT, ngon(x, y, r, 10), RED if over else WHITE, False)
        poly(d, IDENT, ngon(x, y, r * 0.86, 10), (255, 255, 255) if not over else (255, 235, 235), False)
        a = -math.pi / 2 + seg(t, self.t0 + 0.2, self.t0 + 2.0) * 2 * math.pi * 3
        line(d, IDENT, [(x, y), (x + math.cos(a) * r * 0.7, y + math.sin(a) * r * 0.7)], INK, 7, False)
        txt = "20s+" if over else f"{secs}s"
        draw_word(img, d, txt, x, y + r + 40 * p, 52 * p, YELLOW if over else WHITE, stroke=5, stroke_fill=INK, shadow=5)


class Arrow:
    def __init__(self, t0, t1, x, y, direction=-1, label=""):
        self.t0, self.t1, self.x, self.y, self.dir, self.label = t0, t1, x, y, direction, label

    def active(self, t):
        return self.t0 <= t < self.t1

    def draw(self, img, d, t):
        p = ease_out_back(seg(t, self.t0, self.t0 + 0.2)) * (1 - ease_in(seg(t, self.t1 - 0.12, self.t1)))
        if p < 0.03:
            return
        bob = math.sin(t * 12) * 14
        x, y = self.x, self.y + bob * self.dir
        s = p * self.dir
        pts = [(x - 34 * p, y + 60 * s), (x - 34 * p, y), (x - 80 * p, y), (x, y - 90 * s), (x + 80 * p, y), (x + 34 * p, y),
               (x + 34 * p, y + 60 * s)]
        d.polygon([(a + 7, b + 9) for a, b in pts], fill=(0, 0, 0))
        d.polygon(pts, fill=YELLOW, outline=INK, width=5)


def add(o):
    OVERLAYS.append(o)
    return o


# =====================================================================================
#  TIMELINE
# =====================================================================================
T_HOOK_FLASH = 0.9
# --- hook
sfx(-0.7, "drain", 1.0, dur=1.75)          # wraps around from the end of the video
sfx(T_HOOK_FLASH, "impact", 0.9)
sfx(T_HOOK_FLASH, "whoosh", 0.6)
sfx(1.15, "fish_flop", 0.5)
sfx(1.55, "fish_flop", 0.45)
sfx(2.05, "fish_flop", 0.5)
sfx(2.5, "fish_flop", 0.45)
sfx(1.0, "gulp", 0.6)
add(Caption("THE OCEAN JUST *DISAPPEARED.*", 0.95, 2.85, y=330, size=88))
add(Caption("You have *minutes.*", 1.85, 2.85, y=600, size=80, panel=RED, hi=YELLOW, pitch=1.2))

# --- ROUND 1
add(RoundCard(3.0, 4.3, 1, "TSUNAMI"))
add(Tracker(4.3, 14.8, [4.45, 7.25, 10.05]))
for tt in (4.45, 7.25, 10.05):
    sfx(tt, "ding", 0.6)
add(Caption("*1/3* *STRONG* shaking that's hard to stand in, or shaking that lasts *20+ SECONDS*", 4.45, 7.05,
            y=380, size=66))
add(Timer(4.7, 7.05))
sfx(4.4, "rumble", 0.75, dur=2.5)
sfx(4.5, "rattle", 0.35, dur=2.2)
add(Caption("*2/3* The ocean suddenly *PULLS BACK* or *RISES FAST*", 7.25, 9.85, y=380, size=70))
sfx(7.3, "drain", 0.75, dur=0.9)
add(Arrow(7.45, 8.5, 640, 1060, direction=1))
sfx(8.55, "wave_rise", 0.8)
sfx(8.85, "boing", 0.7)
add(Arrow(8.6, 9.15, 640, 1080, direction=-1))
sfx(9.2, "drain", 0.5, dur=0.6)
add(Caption("*3/3* A loud *ROAR* from the ocean, like a *TRAIN* or *JET*", 10.05, 12.65, y=380, size=70))
sfx(9.9, "roar", 1.0, dur=7.9)
add(Bubble("Is that... a train?", 10.9, 12.4, dx=170, dy=-150, size=54))
add(Caption("See *ANY ONE?* Don't wait for an *official warning.*", 12.75, 14.6, y=380, size=76, panel=RED))
sfx(12.75, "impact_small", 0.5)
sfx(13.3, "sweat", 0.4)
add(ThoughtCloud(14.6, 15.45, 16.0, "fish", cx=600, cy=760))
add(Bubble("Free fish!", 14.85, 15.9, fixed=(600, 640), size=54))
sfx(15.75, "headshake", 0.6)
add(XCheck(16.15, 17.0, "check", x=540, y=760))
add(Caption("Go to *HIGH GROUND* or far *INLAND.* On foot. *NOW.*", 16.3, 17.5, y=380, size=76, panel=(20, 120, 70)))
sfx(17.05, "steps", 0.5, dur=0.5)
sfx(17.42, "whoosh", 0.9)

# --- mountain run
T_RUN0, T_SUMMIT = 17.6, 22.9
sfx(17.6, "steps", 0.55, dur=5.2)
sfx(18.55, "squawk", 0.85)
sfx(18.95, "snatch", 0.7)
sfx(19.1, "slide_down", 0.45)
add(Bubble("...Not worth it.", 19.45, 20.6, dx=-60, dy=-140, size=54))
T_WAVE1, T_WAVE2 = 21.3, 22.6
sfx(20.4, "whoosh", 0.6)
sfx(T_WAVE1 - 0.05, "crash", 1.0)
sfx(T_WAVE2 - 0.05, "crash", 0.6)
add(Caption("Tsunamis come in *WAVES.* Stay up high until *officials* say it's safe.", 21.45, 23.15, y=300,
            size=64))
sfx(22.95, "sting", 0.9)
sfx(23.0, "sparkle", 0.6)
add(Bubble("survival-maxxing 😤", 23.2, 24.45, dx=40, dy=-150, size=58))

# --- MOG 1
M1 = 24.45
sfx(M1, "hum", 0.9, dur=3.2)
add(NameCard(M1 + 0.8, M1 + 2.35))
add(Label(M1 + 0.5, M1 + 3.15))
sfx(M1 + 1.45, "scratch", 0.8)
sfx(M1 + 1.75, "bass_drop", 1.0)
sfx(M1 + 1.75, "sparkle", 0.6)
add(Caption("MOGGED.", M1 + 2.55, M1 + 3.75, y=330, size=150, panel=RED, hi=WHITE, sound=False))
sfx(M1 + 2.55, "crack", 1.0)
sfx(M1 + 2.55, "impact", 0.8)
sfx(M1 + 2.8, "shrink", 0.5)
sfx(M1 + 3.15, "shatter", 0.8)
sfx(M1 + 3.3, "trombone", 0.9)
add(Loading(M1 + 4.1, M1 + 5.35, y=1240))
T_RESPAWN1 = M1 + 5.35   # 29.8

# --- ROUND 2
sfx(T_RESPAWN1, "impact_small", 0.5)
add(RoundCard(30.2, 31.5, 2, "EARTHQUAKE"))
T_JOLT = 32.0
T_QUAKE_END = 44.8
sfx(T_JOLT, "impact", 1.0)
sfx(T_JOLT, "rumble", 0.55, dur=T_QUAKE_END - T_JOLT + 0.3)
sfx(T_JOLT + 0.05, "rattle", 0.3, dur=T_QUAKE_END - T_JOLT)
sfx(T_JOLT + 0.15, "alert", 0.55)
add(Bubble("Uh oh.", 32.4, 33.4, dx=140, dy=-140, size=60))
add(Caption("Earthquakes *can't be predicted.*", 33.2, 34.45, y=330, size=78))
add(Caption("But a sudden *JOLT*, *RATTLING* or a *PHONE ALERT* means shaking is here or coming.", 34.45, 36.3,
            y=330, size=64))
add(ThoughtCloud(36.3, 37.4, 37.85, "outside"))
add(Bubble("Run outside!", 36.5, 37.8, fixed=(560, 660), size=52))
add(Caption("*DON'T* run outside while it's shaking.", 37.8, 38.4, y=330, size=70, panel=RED))
add(ThoughtCloud(38.4, 39.4, 39.85, "doorway"))
add(Bubble("Movies said so", 38.6, 39.8, fixed=(560, 660), size=52))
add(Caption("Doorways *aren't* the safest spot.", 39.8, 40.35, y=330, size=70, panel=RED))
add(XCheck(40.3, 40.9, "check", x=540, y=820, r=130))
T_DROP, T_COVER, T_HOLD = 40.55, 41.45, 42.35
add(Caption("*DROP.*", T_DROP, 43.6, y=300, size=120, panel=(20, 120, 70), uid=901))
add(Caption("*COVER.*", T_COVER, 43.6, y=470, size=120, panel=(20, 120, 70), uid=902))
add(Caption("*HOLD ON.*", T_HOLD, 43.6, y=640, size=120, panel=(20, 120, 70), uid=903))
sfx(T_DROP + 0.2, "thud", 0.8)
sfx(T_COVER, "slide_up", 0.4)
sfx(T_HOLD, "grip", 0.6)
add(Caption("Until the shaking *stops.* Stay away from *windows.*", 43.65, 44.95, y=330, size=70))
sfx(T_QUAKE_END + 0.1, "sparkle", 0.5)
add(Caption("Near the coast? Head to *HIGH GROUND* next.", 45.05, 46.7, y=330, size=74, panel=BLUE))
sfx(46.95, "sting", 0.9)
add(Bubble("survival-maxxing 😤", 47.05, 48.05, dx=120, dy=-150, size=58))

# --- MOG 2
M2 = 48.05
sfx(M2, "hum", 0.9, dur=3.0)
add(NameCard(M2 + 0.3, M2 + 1.6))
add(Label(M2 + 0.15, M2 + 2.3))
sfx(M2 + 0.55, "scratch", 0.7)
add(Bubble("Not again...", M2 + 0.65, M2 + 1.55, dx=120, dy=-150, size=58))
sfx(M2 + 1.25, "bass_drop", 1.0)
sfx(M2 + 1.25, "sparkle", 0.6)
add(Caption("MOGGED.", M2 + 1.95, M2 + 3.05, y=330, size=150, panel=RED, hi=WHITE, sound=False))
sfx(M2 + 1.95, "crack", 1.0)
sfx(M2 + 1.95, "impact", 0.8)
sfx(M2 + 2.05, "shrink", 0.5)
sfx(M2 + 2.4, "shatter", 0.8)
sfx(M2 + 2.5, "trombone", 0.9)

# --- RECAP
T_RECAP = 51.2
sfx(T_RECAP, "whoosh", 0.6)
add(Caption("*TSUNAMI:* high ground, don't wait.", 51.6, 55.75, y=360, size=78, panel=BLUE, uid=951))
add(Caption("*EARTHQUAKE:* Drop, Cover, Hold On.", 53.3, 55.75, y=620, size=78, panel=(20, 120, 70), uid=952))
sfx(51.6, "ding", 0.5)
sfx(53.3, "ding", 0.5)
add(Loading(56.0, 57.2, y=900))
T_RESPAWN2 = 57.2
add(Caption("Now you know the signs... so next time—", 57.6, 59.0, y=330, size=74))

# =====================================================================================
#  EFFECT SCHEDULES
# =====================================================================================
FLASHES = [T_HOOK_FLASH, 3.08, 8.6, 21.3, M1 + 0.8, M1 + 1.75, M1 + 2.55, M1 + 3.15, T_RESPAWN1, 30.28, T_JOLT,
           M2 + 0.3, M2 + 1.25, M2 + 1.95, M2 + 2.4, T_RESPAWN2]
SHAKES = [(4.4, 6.9, 20), (8.6, 8.95, 14), (21.3, 21.9, 26), (22.6, 22.95, 12), (M1 + 0.8, M1 + 1.0, 14),
          (M1 + 1.75, M1 + 2.1, 26), (M1 + 2.55, M1 + 2.85, 24), (M2 + 0.3, M2 + 0.5, 14), (M2 + 1.25, M2 + 1.6, 26),
          (M2 + 1.95, M2 + 2.25, 24), (3.08, 3.3, 14), (30.28, 30.5, 14)]


def quake_amp(t):
    if t < T_JOLT or t > T_QUAKE_END:
        return 0.0
    lt = t - T_JOLT
    a = 44 * math.exp(-lt * 3.0) + 17 + 5 * math.sin(lt * 1.7)
    a *= 1 - ease_in(seg(t, T_QUAKE_END - 0.5, T_QUAKE_END))
    return a


def shake_at(t):
    amp = 0.0
    for a, b, A in SHAKES:
        if a <= t < b:
            amp = max(amp, A * (1 - seg(t, a, b)) ** 1.5 + A * 0.25)
    amp = max(amp, quake_amp(t))
    if amp <= 0:
        return 0.0, 0.0, 0.0, 0.0
    sx = noise1(t * 22, 1) * amp
    sy = noise1(t * 25, 2) * amp
    rot = noise1(t * 14, 3) * amp * 0.04
    return sx, sy, rot, amp


def danger_at(t):
    if t < T_HOOK_FLASH:
        return 0.0
    if t < 3.0:
        return 0.55
    if t < 4.3:
        return 0.3
    if t < 17.6:
        return lerp(0.15, 0.85, seg(t, 4.3, 14.6))
    if t < T_SUMMIT:
        return 0.85 * (1 - 0.3 * seg(t, 21.3, T_SUMMIT))
    if t < T_SUMMIT + 0.4:
        return 0.6 * (1 - seg(t, T_SUMMIT, T_SUMMIT + 0.4))
    if T_JOLT <= t < T_QUAKE_END + 0.3:
        return 0.65 * (1 - seg(t, T_QUAKE_END - 0.2, T_QUAKE_END + 0.3))
    return 0.0


def mog_grade(t):
    for a, b in ((M1, T_RESPAWN1), (M2, T_RECAP)):
        if a <= t < b:
            return ease_out(seg(t, a, a + 0.5)) * (1 - seg(t, b - 0.2, b))
    return 0.0


# =====================================================================================
#  SHARED PIECES
# =====================================================================================
_rng = np.random.default_rng(42)
SHARDS = [(_rng.uniform(-60, 60), _rng.uniform(-380, -10), _rng.uniform(14, 34), _rng.uniform(0, 6.28),
           _rng.uniform(-1, 1), _rng.uniform(-1.2, 0.2), _rng.uniform(-9, 9)) for _ in range(34)]


def draw_shards(d, cam, x, y, s, lt, reverse=False, color=(150, 150, 158)):
    """Polygon shards: explode (lt 0..1.3) or converge if reverse."""
    for i, (ox, oy, sz, a0, vx, vy, spin) in enumerate(SHARDS):
        if reverse:
            p = 1 - lt
        else:
            p = lt
        px = x + ox * s + vx * 520 * p * s
        py = y + oy * s + vy * 600 * p * s + 1400 * p * p * s
        sc = sz * s * (1 - 0.6 * p if not reverse else 1 - 0.5 * p)
        c = color if i % 3 else shade(color, 1.25)
        poly(d, cam, ngon(px, py, sc, 3, a0 + spin * p), c)


def sparkles(d, cam, t, cx, cy, rad, n=8, seed=0, size=26, color=YELLOW, grade=False):
    for i in range(n):
        ph = (t * 1.4 + hash01(i, seed)) % 1
        a = hash01(i, seed, 2) * 6.28 + t * 0.6
        r = rad * (0.5 + 0.6 * hash01(i, seed, 3))
        sz = size * math.sin(ph * math.pi)
        poly(d, cam, star4(cx + math.cos(a) * r, cy + math.sin(a) * r, sz, t * 2 + i), color, grade=grade)


def sweat(d, cam, t, hx, hy, s, seed=0, rate=4.0):
    for i in range(4):
        ph = (t * rate / 2 + i * 0.25 + hash01(seed, i) * 0.2) % 1
        side = 1 if i % 2 else -1
        px = hx + side * (40 + ph * 70) * s
        py = hy - 30 * s - ph * 60 * s + ph * ph * 160 * s
        r = 11 * s * (1 - ph * 0.5)
        poly(d, cam, [(px, py - r * 1.8), (px + r, py), (px, py + r), (px - r, py)], (120, 200, 255))


def lens_flare(d, cam, t, x, y, lt):
    q = ease_out_back(seg(lt, 0, 0.18), 2) * (1 - seg(lt, 0.55, 0.75))
    if q <= 0:
        return
    X, Y = cam.p(x, y)
    d.polygon([(X - 520 * q, Y), (X, Y - 7 * q), (X + 520 * q, Y), (X, Y + 7 * q)], fill=(255, 255, 240))
    for i, (ox, oy, s_) in enumerate(((0, 0, 110), (-90, 60, 50), (120, -70, 60), (60, 120, 36))):
        poly(d, IDENT, star4(X + ox, Y + oy, s_ * q, t * 4 + i, 0.18), (255, 255, 255) if i % 2 == 0 else YELLOW, False)


def crack_effect(d, t, t0, cx=540, cy=470, seed=7):
    lt = t - t0
    if lt < 0 or lt > 1.25:
        return
    grow = ease_out(seg(lt, 0, 0.12))
    for k in range(11):
        a = k * 2 * math.pi / 11 + hash01(seed, k) * 0.5
        L = (300 + 500 * hash01(seed, k, 1)) * grow
        pts = [(cx, cy)]
        x, y = cx, cy
        n = 6
        for j in range(n):
            aa = a + (hash01(seed, k, j, 2) - 0.5) * 0.7
            x += math.cos(aa) * L / n
            y += math.sin(aa) * L / n
            pts.append((x, y))
        d.line(pts, fill=(10, 10, 16), width=9)
        d.line(pts, fill=(255, 255, 255), width=3)
        if k % 2 == 0:
            bx, by = pts[3]
            ba = a + 0.8
            d.line([(bx, by), (bx + math.cos(ba) * L * 0.25, by + math.sin(ba) * L * 0.25)], fill=(255, 255, 255), width=3)
    # ring
    for r in (60, 130):
        pts = [(cx + math.cos(i * 0.6) * r * grow * (1 + 0.15 * hash01(i, r)),
                cy + math.sin(i * 0.6) * r * grow * (1 + 0.15 * hash01(i, r))) for i in range(11)]
        d.line(pts + [pts[0]], fill=(255, 255, 255), width=3)


# =====================================================================================
#  BEACH
# =====================================================================================
HORIZON, SHORE = 880, 1250
SKY_MESH = make_mesh(5, 6, 0.6, 6)
SEA_MESH = make_mesh(9, 6, 0.55, 3)
BED_MESH = make_mesh(8, 4, 0.55, 5)
SAND_MESH = make_mesh(7, 6, 0.6, 4)
SKY_T = [(122, 200, 236), (140, 212, 242), (104, 186, 230)]
SEA_T = [(34, 142, 196), (48, 162, 212), (26, 118, 176)]
BED_T = [(176, 146, 100), (160, 130, 88), (190, 160, 112)]
SAND_T = [(244, 212, 140), (232, 196, 120), (250, 224, 160)]
GRASS_T = [(110, 190, 90), (86, 166, 76), (66, 142, 70)]
FISH_POS = [(250, 1090, (250, 140, 60)), (640, 1010, (90, 170, 230)), (840, 1160, (250, 200, 60)),
            (110, 1215, (240, 110, 120))]
STEVE_BX, STEVE_BY, STEVE_BS = 420, 1482, 1.35


def r_hook(u):
    return clamp((u + 0.7) / 1.6) ** 3.5


def mapped_rect(V, x0, x1, y0, y1):
    out = V.copy()
    out[..., 0] = x0 + V[..., 0] * (x1 - x0)
    out[..., 1] = y0 + V[..., 1] * (y1 - y0)
    return out


def draw_sky(d, cam, bt, x0=-150, x1=1230, y0=-150, y1=HORIZON + 2):
    V, tris, shades = SKY_MESH
    Vw = mapped_rect(V, x0, x1, y0, y1)
    cols = []
    for k, (a, b, c) in enumerate(tris):
        row = (a[0] + b[0] + c[0]) / 3 / 6
        base = pick3(SKY_T, shades[k])
        cols.append(mix(base, (175, 225, 245), row * 0.5))
    draw_mesh(d, cam, Vw, tris, cols)
    # sun
    sx, sy = 800, 470
    pts = ngon(sx, sy, 92, 10, bt * 0.15)
    for i in range(10):
        poly(d, cam, [(sx - 12, sy - 12), pts[i], pts[(i + 1) % 10]], [(255, 224, 100), (255, 206, 70), (255, 236, 140)][i % 3])
    # clouds
    for i, (cx, cy, w, h) in enumerate(((200, 560, 260, 90), (650, 700, 200, 70), (980, 380, 240, 80))):
        x = (cx + bt * (18 + 6 * i)) % 1500 - 200
        draw_poly_cloud(d, cam, x, cy, w, h, [(255, 255, 255), (236, 244, 250), (214, 228, 240)], seed=i)


def draw_beach(img, d, cam, bt, r, t, wave_band=0.0):
    draw_sky(d, cam, bt)
    # distant hill (high ground!) on the right
    poly(d, cam, [(640, HORIZON + 4), (860, 690), (1000, 760), (1230, 640), (1230, HORIZON + 4)], GRASS_T[1])
    poly(d, cam, [(860, 690), (930, HORIZON + 4), (640, HORIZON + 4)], GRASS_T[0])
    poly(d, cam, [(1000, 760), (1230, 640), (1100, HORIZON + 4)], GRASS_T[2])
    # seabed (exposed when receded)
    V, tris, shades = BED_MESH
    draw_mesh(d, cam, mapped_rect(V, -150, 1230, HORIZON, SHORE + 30), tris, [pick3(BED_T, s) for s in shades])
    for i, (rx, ry, rr) in enumerate(((150, 990, 34), (720, 1100, 26), (930, 1000, 40), (380, 1150, 22))):
        poly(d, cam, ngon(rx, ry, rr, 6, i, rr * 0.6), (120, 112, 104))
    # sand
    V, tris, shades = SAND_MESH
    draw_mesh(d, cam, mapped_rect(V, -150, 1230, SHORE + 20, 2080), tris, [pick3(SAND_T, s) for s in shades])
    for i, (sx, sy) in enumerate(((160, 1640), (760, 1420), (920, 1700), (300, 1360))):
        poly(d, cam, ngon(sx, sy, 16, 5, i, 10), (250, 236, 220))
    # fish (behind water when covered)
    edge0 = SHORE - r * (SHORE - HORIZON - 60)
    for i, (fx, fy, fc) in enumerate(FISH_POS):
        if fy < edge0 - 25 or r < 0.45:
            continue
        draw_fish(d, cam, fx, fy, 1.15, t, seed=i, color=fc)
    # ocean
    V, tris, shades = SEA_MESH
    Vw = V.copy()
    xs = -150 + V[..., 0] * 1380
    edge = edge0 + 10 * np.sin(xs * 0.012 + bt * 2.2) + 6 * np.sin(xs * 0.03 - bt * 3.1)
    yy = HORIZON + V[..., 1] * (edge - HORIZON)
    wob = np.sin(bt * 2.4 + V[..., 0] * 9 + V[..., 1] * 5) * 7 * V[..., 1] * (1 - V[..., 1]) * 4
    Vw[..., 0] = xs
    Vw[..., 1] = yy + wob
    cols = []
    for k, (a, b, c) in enumerate(tris):
        sh = (shades[k] + 0.18 * math.sin(bt * 2.5 + k * 1.3)) % 1
        cols.append(pick3(SEA_T, sh))
    draw_mesh(d, cam, Vw, tris, cols)
    # foam line along the edge
    ex = np.linspace(-150, 1230, 24)
    ey = edge0 + 10 * np.sin(ex * 0.012 + bt * 2.2) + 6 * np.sin(ex * 0.03 - bt * 3.1)
    top = list(zip(ex, ey - 6))
    bot = list(zip(ex[::-1], ey[::-1] + 12 + 4 * np.sin(ex[::-1] * 0.05 + bt * 5)))
    poly(d, cam, top + bot, (226, 246, 250))
    # incoming wave wall on the horizon (sign 3 roar)
    if wave_band > 0:
        hh = wave_band
        xs2 = np.linspace(-150, 1230, 18)
        top = [(x, HORIZON - hh - 14 * math.sin(x * 0.02 + bt * 4)) for x in xs2]
        poly(d, cam, top + [(1230, HORIZON + 8), (-150, HORIZON + 8)], (30, 110, 170))
        for i in range(len(xs2) - 1):
            poly(d, cam, [top[i], top[i + 1], ((top[i][0] + top[i + 1][0]) / 2, top[i][1] + hh * 0.45)], (220, 244, 250))


def steve_anchor(J, s):
    hx, hy = J["head"]
    return hx, hy - HR * s


def beach_scene(img, d, t, bt, r, cam, steve_state, wave_band=0.0):
    draw_beach(img, d, cam, bt, r, t, wave_band)
    st = steve_state
    if st.get("hide"):
        return None
    J = draw_steve(img, d, cam, st["x"], st["y"], st.get("s", STEVE_BS), st.get("f", 1), st["pose"], st["expr"],
                   t=st.get("bt", t), look=st.get("look", (0, 0)), sandwich=st.get("sandwich", True),
                   blink=st.get("blink", True))
    hx, hy = J["head"]
    ANCH["steve"] = cam.p(hx, hy - HR * st.get("s", STEVE_BS))
    if st.get("sweat"):
        sweat(d, cam, t, hx, hy, st.get("s", STEVE_BS), rate=st.get("sweat_rate", 4))
    return J


def hook_steve(bt, t, lt_shock):
    """Steve's state during hook / loop end. bt is beach time relative to loop start."""
    shocked = lt_shock >= 0
    pose = POSES["hold"]
    expr = "neutral"
    look = (0.4, -0.6)
    y = STEVE_BY
    if shocked:
        jump = math.sin(math.pi * seg(lt_shock, 0, 0.35)) * 50
        y -= jump
        expr = "shock"
        pose = blend_pose(POSES["hold"], POSES["wobble"], ease_out(seg(lt_shock, 0, 0.25)) * 0.5)
        look = (0.3, -1.0)
    return dict(x=STEVE_BX, y=y, pose=pose, expr=expr, look=look, sandwich=True, sweat=shocked and lt_shock > 0.4,
                bt=bt, blink=abs(bt) > 0.35)


# =====================================================================================
#  MOUNTAIN
# =====================================================================================
SEA_Y = 1700
LEFT_RIDGE = [(-250, 1700), (0, 1480), (250, 1300), (450, 1050), (700, 820)]
RIGHT_RIDGE = [(700, 820), (950, 1000), (1200, 1250), (1450, 1500), (1700, 1700)]
MTN_MESH = make_mesh(8, 9, 0.5, 9)
ROCK_T = [(150, 150, 160), (128, 128, 140), (170, 168, 176)]
SNOW_T = [(250, 250, 252), (228, 234, 244), (214, 222, 236)]


def ridge_x(ridge, y):
    for (x0, y0), (x1, y1) in zip(ridge, ridge[1:]):
        lo, hi = min(y0, y1), max(y0, y1)
        if lo <= y <= hi:
            return x0 + (x1 - x0) * ((y - y0) / (y1 - y0) if y1 != y0 else 0)
    return ridge[0][0] if y > ridge[0][1] else ridge[-1][0]


def slope_y(x):
    ridge = LEFT_RIDGE if x <= 700 else RIGHT_RIDGE
    for (x0, y0), (x1, y1) in zip(ridge, ridge[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return SEA_Y


def build_mountain():
    V, tris, shades = MTN_MESH
    ny, nx = V.shape[0] - 1, V.shape[1] - 1
    Vw = np.zeros_like(V)
    for j in range(ny + 1):
        for i in range(nx + 1):
            v = V[j, i, 1]
            y = lerp(820, SEA_Y + 1500, v)
            yy = min(y, SEA_Y)
            xl = ridge_x(LEFT_RIDGE, yy) - (y - yy) * 0.6
            xr = ridge_x(RIGHT_RIDGE, yy) + (y - yy) * 0.6
            u = V[j, i, 0]
            Vw[j, i] = (lerp(xl, xr, u), y)
    cols = []
    for k, (a, b, c) in enumerate(tris):
        cy = (Vw[a][1] + Vw[b][1] + Vw[c][1]) / 3
        cx = (Vw[a][0] + Vw[b][0] + Vw[c][0]) / 3
        light = 0.15 if cx < 700 + (cy - 820) * 0.0 else -0.15
        if cy < 930:
            base = pick3(SNOW_T, shades[k])
        elif cy < 1180:
            base = pick3(ROCK_T, shades[k])
        else:
            base = pick3(GRASS_T, shades[k])
        cols.append(shade(base, 1 + light * (0.5 + shades[k] * 0.5)))
    return Vw, tris, cols


MTN = build_mountain()


def run_path(p):
    """p in [0,1] -> (x, y, slope_angle_deg)."""
    pts = [(-760, SEA_Y)] + LEFT_RIDGE[:-1] + [(668, 856)]
    seglen = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(seglen)
    dist = p * total
    for (a, b), L in zip(zip(pts, pts[1:]), seglen):
        if dist <= L:
            k = dist / L
            ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, ang
        dist -= L
    return pts[-1][0], pts[-1][1], 0


def steve_run_pos(t):
    p = seg(t, T_RUN0, T_SUMMIT)
    p = p * 0.92 + 0.08 * ease_out(p) if p < 1 else 1
    return run_path(p)


def wave_front(t):
    """x of tsunami wave front and its height, plus flood level."""
    p1 = seg(t, 20.4, T_WAVE1)
    x = lerp(-2300, -260, ease_in(p1) * 0.7 + p1 * 0.3)
    return x, p1


def draw_mountain_scene(img, d, cam, t, mogger=None):
    # sky in world space (big)
    draw_sky(d, cam, t, x0=-2600, x1=2600, y0=-1400, y1=SEA_Y + 1600)
    # far sea + beach
    V, tris, shades = SEA_MESH
    # ocean at left
    flood = 0.0
    if t >= T_WAVE1:
        flood = 210 * ease_out(seg(t, T_WAVE1, T_WAVE1 + 0.5)) * (1 - 0.45 * seg(t, T_WAVE1 + 0.6, T_WAVE2)) + \
            90 * math.sin(math.pi * seg(t, T_WAVE2, T_WAVE2 + 0.8))
    sea_top = SEA_Y - 30
    Vw = mapped_rect(V, -2700, -880, sea_top, SEA_Y + 1600)
    draw_mesh(d, cam, Vw, tris, [pick3(SEA_T, (s + 0.15 * math.sin(t * 2 + k)) % 1) for k, s in enumerate(shades)])
    Vs, ts, ss = SAND_MESH
    draw_mesh(d, cam, mapped_rect(Vs, -900, -100, SEA_Y, SEA_Y + 1600), ts, [pick3(SAND_T, q) for q in ss])
    # mogger behind the mountain
    if mogger:
        mogger()
    # mountain
    Vw, tris, cols = MTN
    draw_mesh(d, cam, Vw, tris, cols)
    # tsunami wave
    wx, p1 = wave_front(t)
    if 20.4 <= t < T_WAVE1 + 0.05:
        hh = 330 + 60 * p1
        base = SEA_Y + 40
        crest = [(wx - 1200, base), (wx - 1200, base - hh * 0.75), (wx - 500, base - hh * 0.95), (wx - 140, base - hh),
                 (wx + 40, base - hh * 0.85), (wx + 110, base - hh * 0.6), (wx + 40, base - hh * 0.55),
                 (wx + 60, base)]
        poly(d, cam, crest, SEA_T[2])
        poly(d, cam, [(wx - 1200, base - hh * 0.75), (wx - 500, base - hh * 0.95), (wx - 600, base - hh * 0.4)], SEA_T[0])
        poly(d, cam, [(wx - 500, base - hh * 0.95), (wx - 140, base - hh), (wx - 300, base - hh * 0.5)], SEA_T[1])
        poly(d, cam, [(wx - 140, base - hh), (wx + 40, base - hh * 0.85), (wx + 110, base - hh * 0.6),
                      (wx - 60, base - hh * 0.8)], (225, 246, 250))
    if flood > 0:
        fl = SEA_Y - flood
        xs = np.linspace(-2700, 300, 20)
        top = [(x, fl + 14 * math.sin(x * 0.01 + t * 5)) for x in xs]
        # water climbs a bit up the slope: clip at slope by drawing then redrawing nothing (simple)
        xe = ridge_x(LEFT_RIDGE, fl)
        top = [(x, y_) for x, y_ in top if x < xe] + [(xe, fl)]
        hug = [p for p in LEFT_RIDGE if p[1] > fl][::-1]
        poly(d, cam, top + hug[::-1][::-1] + [(-250, SEA_Y + 1500), (-2700, SEA_Y + 1500)], SEA_T[0])
        for i in range(len(top) - 1):
            if i % 2 == 0:
                poly(d, cam, [top[i], top[i + 1], ((top[i][0] + top[i + 1][0]) / 2, top[i][1] + 40)], (220, 244, 250))
        # redraw upper mountain over water so water hugs slope
        for k, (a, b, c) in enumerate(tris):
            ys = (Vw[a][1], Vw[b][1], Vw[c][1])
            if max(ys) < fl - 10:
                continue
        # foreground slope polygon above water line
        sx = ridge_x(LEFT_RIDGE, fl)
        poly(d, cam, [(sx, fl), (700, 820), (1700, SEA_Y), (1700, SEA_Y + 900), (sx + 400, SEA_Y + 900)], (0, 0, 0)) \
            if False else None
    # spray
    for tc, n, amp in ((T_WAVE1, 40, 1.0), (T_WAVE2, 22, 0.6)):
        lt = t - tc
        if 0 <= lt < 1.4:
            for i in range(n):
                a = math.radians(-100 + 70 * hash01(i, 11) - 20)
                sp = (700 + 900 * hash01(i, 12)) * amp
                px = -230 + math.cos(a) * sp * lt * 0.8
                py = SEA_Y - 80 + math.sin(a) * sp * lt + 1300 * lt * lt
                sz = (18 + 26 * hash01(i, 13)) * (1 - lt / 1.4)
                poly(d, cam, ngon(px, py, sz, 3, i + lt * 5), (230, 248, 252) if i % 3 else SEA_T[1])


# =====================================================================================
#  ROOM
# =====================================================================================
FLOOR_Y = 1300
FEET_Y = 1462
WALL_MESH = make_mesh(5, 6, 0.5, 21)
FLOOR_MESH = make_mesh(6, 4, 0.5, 22)
WALL_T = [(236, 228, 212), (224, 216, 198), (244, 238, 226)]
FLOOR_T = [(198, 146, 98), (182, 132, 86), (212, 164, 112)]
WOOD_T = [(140, 92, 56), (120, 78, 46), (160, 108, 66)]
TABLE = dict(x0=360, x1=760, top=1118, th=38)
DOOR = dict(x0=770, x1=950, top=560)


def room_jit(t, seed, amp_scale=1.0):
    a = quake_amp(t) * amp_scale
    return noise1(t * 30, seed) * a * 0.35, noise1(t * 33, seed + 1) * a * 0.25


def draw_room(img, d, cam, t, mog_light=0.0):
    V, tris, shades = WALL_MESH
    draw_mesh(d, cam, mapped_rect(V, -150, 1230, -150, FLOOR_Y + 2), tris, [pick3(WALL_T, s) for s in shades])
    V, tris, shades = FLOOR_MESH
    draw_mesh(d, cam, mapped_rect(V, -150, 1230, FLOOR_Y, 2080), tris, [pick3(FLOOR_T, s) for s in shades])
    poly(d, cam, [(-150, FLOOR_Y - 18), (1230, FLOOR_Y - 18), (1230, FLOOR_Y + 4), (-150, FLOOR_Y + 4)], WOOD_T[1])
    # window (left wall) with outside view
    jx, jy = room_jit(t, 31)
    wx0, wy0, wx1, wy1 = 90 + jx, 480 + jy, 330 + jx, 870 + jy
    poly(d, cam, [(wx0 - 22, wy0 - 22), (wx1 + 22, wy0 - 22), (wx1 + 22, wy1 + 22), (wx0 - 22, wy1 + 22)], (250, 250, 250))
    poly(d, cam, [(wx0, wy0), (wx1, wy0), (wx1, wy1), (wx0, wy1)], SKY_T[1])
    poly(d, cam, [(wx0, wy1 - 90), (wx0 + 120, wy1 - 170), (wx1, wy1 - 100), (wx1, wy1), (wx0, wy1)], GRASS_T[1])
    poly(d, cam, [(wx0, wy0), (wx0 + 120, wy0), (wx0, wy0 + 140)], (180, 228, 248))
    poly(d, cam, [(wx0 + 140, wy0 + 180), (wx1, wy0 + 60), (wx1, wy0 + 140)], (190, 232, 250))
    line(d, cam, [((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], (250, 250, 250), 14, round_caps=False)
    line(d, cam, [(wx0, (wy0 + wy1) / 2), (wx1, (wy0 + wy1) / 2)], (250, 250, 250), 14, round_caps=False)
    # shelf with rattling books under window
    sy = 1010
    poly(d, cam, [(80, sy), (330, sy), (330, sy + 18), (80, sy + 18)], WOOD_T[0])
    for i in range(6):
        bjx, bjy = room_jit(t, 40 + i, 1.3)
        bx = 96 + i * 38
        h = 70 + 18 * hash01(i, 3)
        ang = bjx * 0.01
        poly(d, cam, rot_pts([(bx, sy), (bx + 30, sy), (bx + 30, sy - h), (bx, sy - h)], bx + 15, sy, ang),
             [(220, 80, 80), (60, 140, 210), (250, 200, 70), (80, 180, 110)][i % 4])
    # picture frame (tilts)
    ang = math.radians(quake_amp(t) * 0.5 * math.sin(t * 9))
    pcx, pcy = 470, 780
    pf = rot_pts([(pcx - 80, pcy - 60), (pcx + 80, pcy - 60), (pcx + 80, pcy + 60), (pcx - 80, pcy + 60)], pcx, pcy - 70, ang)
    poly(d, cam, pf, WOOD_T[2])
    pi_ = rot_pts([(pcx - 64, pcy - 46), (pcx + 64, pcy - 46), (pcx + 64, pcy + 46), (pcx - 64, pcy + 46)], pcx, pcy - 70, ang)
    poly(d, cam, pi_, SKY_T[0])
    poly(d, cam, rot_pts([(pcx - 64, pcy + 46), (pcx - 10, pcy - 10), (pcx + 30, pcy + 20), (pcx + 64, pcy + 46)],
                         pcx, pcy - 70, ang), GRASS_T[0])
    # doorway (right)
    dx0, dx1, dt_ = DOOR["x0"], DOOR["x1"], DOOR["top"]
    hall = (44, 40, 58) if mog_light <= 0 else mix((44, 40, 58), (120, 200, 230), mog_light * 0.6)
    poly(d, cam, [(dx0, dt_), (dx1, dt_), (dx1, FEET_Y), (dx0, FEET_Y)], hall)
    poly(d, cam, [(dx0, FEET_Y), (dx1, FEET_Y), (dx1 + 60, FEET_Y + 60), (dx0 - 30, FEET_Y + 60)], mix(hall, (0, 0, 0), 0.2))
    # rug
    poly(d, cam, [(300, 1420), (820, 1420), (880, 1520), (240, 1520)], (190, 70, 80))
    poly(d, cam, [(300, 1420), (560, 1420), (520, 1520), (240, 1520)], (205, 84, 92))
    # lamp hanging
    la = math.radians(quake_amp(t) * 0.9 * math.sin(t * 6.5) + 2 * math.sin(t * 1.3))
    lx, ly = 600 + math.sin(la) * 360, 330 * math.cos(la)
    line(d, cam, [(600, -50), (lx, ly)], INK, 5)
    poly(d, cam, rot_pts([(lx - 70, ly + 70), (lx - 30, ly), (lx + 30, ly), (lx + 70, ly + 70)], lx, ly, -la),
         (250, 200, 70))
    poly(d, cam, rot_pts([(lx - 70, ly + 70), (lx - 30, ly), (lx, ly), (lx - 10, ly + 70)], lx, ly, -la), (255, 220, 110))


def draw_door_frame(d, cam, t):
    dx0, dx1, dt_ = DOOR["x0"], DOOR["x1"], DOOR["top"]
    poly(d, cam, [(dx0 - 26, dt_ - 26), (dx1 + 26, dt_ - 26), (dx1 + 26, FEET_Y), (dx1, FEET_Y), (dx1, dt_), (dx0, dt_),
                  (dx0, FEET_Y), (dx0 - 26, FEET_Y)], WOOD_T[2])
    poly(d, cam, [(dx0 - 26, dt_ - 26), (dx0, dt_), (dx0, FEET_Y), (dx0 - 26, FEET_Y)], WOOD_T[0])


def draw_table(d, cam, t):
    jx, jy = room_jit(t, 51, 0.6)
    x0, x1, top, th = TABLE["x0"] + jx, TABLE["x1"] + jx, TABLE["top"] + jy, TABLE["th"]
    for lx in (x0 + 26, x1 - 60):
        poly(d, cam, [(lx, top + th), (lx + 34, top + th), (lx + 30, FEET_Y), (lx + 4, FEET_Y)], WOOD_T[1])
    poly(d, cam, [(x0 - 10, top), (x1 + 10, top), (x1, top + th), (x0, top + th)], WOOD_T[0])
    poly(d, cam, [(x0 - 10, top), (x1 + 10, top), (x1 - 40, top + 14), (x0 + 20, top + 14)], WOOD_T[2])
    # mug + phone on top
    mj = room_jit(t, 61, 1.6)
    mx = x0 + 70 + mj[0]
    poly(d, cam, [(mx, top - 4 + mj[1]), (mx + 44, top - 4 + mj[1]), (mx + 40, top - 58 + mj[1]), (mx + 4, top - 58 + mj[1])],
         (90, 170, 230))
    pj = room_jit(t, 71, 2.0)
    px, py = x1 - 110 + pj[0], top - 8
    alert = T_JOLT + 0.1 <= t < T_JOLT + 2.3
    on = alert and (int((t - T_JOLT) * 6) % 2 == 0)
    poly(d, cam, [(px, py), (px + 90, py), (px + 84, py - 22), (px + 6, py - 22)], INK)
    poly(d, cam, [(px + 10, py - 4), (px + 80, py - 4), (px + 76, py - 18), (px + 14, py - 18)], RED if on else (60, 70, 90))
    if alert:
        X, Y = cam.p(px + 45, py - 60)
        q = ease_out_back(seg(t, T_JOLT + 0.1, T_JOLT + 0.3))
        for k in range(3):
            rr = (40 + k * 26) * q + ((t * 120) % 26)
            d.arc([X - rr, Y - rr, X + rr, Y + rr], 200, 340, fill=col(RED), width=6)
    return x0, x1, top


# =====================================================================================
#  HEAVEN (recap)
# =====================================================================================
HEAVEN_MESH = make_mesh(5, 8, 0.6, 33)
HEAVEN_T = [(170, 150, 230), (150, 170, 240), (190, 170, 240)]


def draw_heaven(img, d, t):
    V, tris, shades = HEAVEN_MESH
    cols = []
    for k, (a, b, c) in enumerate(tris):
        row = (a[0] + b[0] + c[0]) / 3 / 8
        cols.append(mix(pick3(HEAVEN_T, (shades[k] + 0.1 * math.sin(t + k)) % 1), (255, 220, 240), row * 0.55))
    draw_mesh(d, IDENT, mapped_rect(V, -100, 1180, -100, 2020), tris, cols, grade=False)
    for i in range(5):
        x = (i * 300 + t * 40 * (1 + i % 2)) % 1500 - 200
        y = 1500 + (i % 3) * 140
        draw_poly_cloud(d, IDENT, x, y, 420, 150, [(255, 255, 255), (240, 236, 252), (222, 216, 246)], seed=i)
    for i in range(14):
        x, y = 80 + hash01(i, 1) * 920, 260 + hash01(i, 2) * 1200
        tw = abs(math.sin(t * 2 + i))
        poly(d, IDENT, star4(x, y, 14 * tw + 4, 0), (255, 250, 220), grade=False)


# =====================================================================================
#  POST FX
# =====================================================================================
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = np.clip((((_xx - W / 2) / (W * 0.62)) ** 2 + ((_yy - H / 2) / (H * 0.58)) ** 2) - 0.35, 0, 1) ** 1.2
VIG = (VIG / VIG.max())[..., None].astype(np.float32)
del _yy, _xx


def apply_vignette(arr, amount):
    red = np.array([200, 20, 30], np.float32)
    a = VIG * amount
    return arr * (1 - a) + red * a


def hblur(arr, k):
    k = int(k)
    if k < 2:
        return arr
    c = np.cumsum(arr, axis=1, dtype=np.float32)
    c = np.pad(c, ((0, 0), (k, 0), (0, 0)), mode="edge")
    c[:, :k] = 0
    out = (c[:, k:] - c[:, :-k]) / k
    return out


# =====================================================================================
#  FRAME RENDER
# =====================================================================================
def mog_rise(lt):
    return ease_out(seg(lt, 0.0, 1.5))


def render_frame(fi):
    t = fi / FPS
    ANCH.clear()
    sx, sy, srot, samp = shake_at(t)
    danger = danger_at(t)
    mg = mog_grade(t)
    set_grade(desat=mg * 0.75, dark=mg * 0.45, danger=danger * 0.55)
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    whip = 0.0
    mog_draw = None
    crack_t = None
    flare = None

    # ---------------------------------------------------------- scenes
    if t < 4.3 or t >= T_RESPAWN2:
        # HOOK / ROUND CARD / LOOP END on the beach
        bt = t if t < 30 else t - DURATION
        if t < 3.0 or t >= T_RESPAWN2:
            r = r_hook(bt)
        else:
            r = 1.0
        cam = Cam(ox=sx, oy=sy, rot=srot)
        if 3.0 <= t < 4.3:
            set_grade(dark=0.35, danger=danger * 0.55)
        lt_shock = (t - T_HOOK_FLASH) if t < 30 else -1
        st = hook_steve(bt, t, lt_shock)
        if t >= T_RESPAWN2 and t < T_RESPAWN2 + 0.35:
            st["hide"] = True
        J = beach_scene(img, d, t, bt, r, cam, st)
        if t >= T_RESPAWN2 and t < T_RESPAWN2 + 0.45:
            lt = (t - T_RESPAWN2) / 0.35
            if lt < 1:
                X = cam.p(STEVE_BX, 0)[0]
                bw = 90 * (1 - lt) + 20
                d.polygon([(X - bw, 0), (X + bw, 0), (X + bw * 0.6, cam.p(0, STEVE_BY)[1]), (X - bw * 0.6, cam.p(0, STEVE_BY)[1])],
                          fill=(255, 250, 210))
                draw_shards(d, cam, STEVE_BX, STEVE_BY, STEVE_BS, min(1, lt), reverse=True, color=(255, 220, 90))
    elif t < 17.6:
        # ROUND 1 SIGNS on the beach
        bt = t
        r = 0.0
        if t >= 7.3:
            r = 0.9 * ease_in_out(seg(t, 7.3, 8.0))
        if t >= 8.55:
            r = lerp(0.9, -0.14, ease_in(seg(t, 8.55, 8.95)))
        if t >= 9.2:
            r = lerp(-0.14, 0.75, ease_in_out(seg(t, 9.2, 9.8)))
        wave_band = 6 + 70 * seg(t, 9.9, 17.6) if t >= 9.9 else 0
        zoom = 1 + 0.06 * seg(t, 4.3, 17.6)
        whipx = 0
        if t >= 17.42:
            whipx = -ease_in(seg(t, 17.42, 17.6)) * 1100
            whip = seg(t, 17.42, 17.6)
        cam = Cam(cx=540, cy=1100, z=zoom, ox=sx + whipx, oy=sy + (1100 - 960) * zoom, rot=srot)
        # steve state
        x, y = STEVE_BX, STEVE_BY
        f = 1
        pose, expr, look, sw = POSES["hold"], "worried", (0.3, -0.6), False
        if t < 6.9:
            wob = math.sin(t * 13)
            pose = dict(POSES["wobble"])
            pose["torso"] = wob * 12
            pose["tilt"] = -wob * 10
            expr = "shock" if t < 5.2 else "worried"
            sw = True
        elif t < 7.3:
            expr = "worried"
        elif t < 8.55:
            expr, look = "shock", (0.2, -1)
        elif t < 9.2:
            jump = math.sin(math.pi * seg(t, 8.8, 9.15)) * 120
            y -= jump
            pose = POSES["arms_up"] if 8.8 < t < 9.15 else POSES["hold"]
            expr = "shock"
        elif t < 12.7:
            expr, look = "worried", (0.6, -0.8)
            if 10.6 < t < 12.5:
                pose = dict(POSES["hold"])
                pose["ra"] = (-150, -100)  # hand to ear
        elif t < 14.6:
            expr, sw = "shock", True
        elif t < 15.75:
            expr, look = "happy", (0.4, -1.0)
        elif t < 16.15:
            expr = "focus"
            pose = dict(POSES["hold"])
            pose["tilt"] = math.sin((t - 15.75) * 40) * 18
        elif t < 17.05:
            expr = "focus"
        else:
            expr = "focus"
            ph = (t - 17.05) * 16
            pose = run_pose(ph, 16)
            x = STEVE_BX + ease_in(seg(t, 17.05, 17.6)) * 500
        st = dict(x=x, y=y, f=f, pose=pose, expr=expr, look=look, sandwich=True, sweat=sw, bt=bt)
        beach_scene(img, d, t, bt, r, cam, st, wave_band)
        # sound rings for the roar
        if 9.9 <= t < 12.7:
            X, Y = cam.p(540, HORIZON - 20)
            for k in range(3):
                ph = ((t - 9.9) * 0.8 + k / 3) % 1
                rr = 80 + ph * 520
                wv = max(2, int(10 * (1 - ph)))
                d.arc([X - rr, Y - rr * 0.55, X + rr, Y + rr * 0.55], 200, 340, fill=WHITE, width=wv)
        if t >= 17.05:
            # sand kicked up
            for i in range(14):
                ts = 17.05 + i * 0.04
                lt = t - ts
                if 0 <= lt < 0.45:
                    fx = STEVE_BX + ease_in(seg(ts, 17.05, 17.6)) * 500
                    px = fx - 40 - lt * 400 * (0.6 + hash01(i))
                    py = STEVE_BY - lt * 500 + lt * lt * 1500
                    poly(d, cam, ngon(px, py, 9 * (1 - lt / 0.45) + 2, 3, i), SAND_T[1])
    elif t < T_RESPAWN1:
        # MOUNTAIN: run, wave, summit, MOG 1
        sxp, syp, ang = steve_run_pos(t)
        whipx = 0
        if t < 17.78:
            whipx = (1 - ease_out(seg(t, 17.6, 17.78))) * 1100
            whip = 1 - seg(t, 17.6, 17.78)
        # camera
        follow = (sxp + 160, syp - 330, 1.0)
        wide = (230, 1280, 0.7)
        push = (640, 700, 1.0)
        mogc = (700, 600, 0.7)
        if t < 20.4:
            c = follow
        elif t < 21.0:
            k = ease_in_out(seg(t, 20.4, 21.0))
            c = tuple(lerp(a, b, k) for a, b in zip(follow, wide))
        elif t < 23.0:
            c = wide
        elif t < M1:
            k = ease_in_out(seg(t, 23.0, M1))
            c = tuple(lerp(a, b, k) for a, b in zip(wide, push))
        else:
            k = ease_in_out(seg(t, M1, M1 + 1.2))
            c = tuple(lerp(a, b, k) for a, b in zip(push, mogc))
        # Mogger
        mx = 905
        mfeet = lerp(1900, 1080, mog_rise(t - M1 - 0.05)) if t >= M1 else 3000
        jaw = mogger_points(mx, mfeet, 1.0)["jaw"]
        zp = 0.0
        if t >= M1 + 1.75:
            zp = ease_out(seg(t, M1 + 1.75, M1 + 1.9)) * (1 - ease_in_out(seg(t, M1 + 2.35, M1 + 2.55)))
            c = (lerp(c[0], jaw[0], zp), lerp(c[1], jaw[1], zp), lerp(c[2], 2.3, zp))
        cam = Cam(cx=c[0], cy=c[1], z=c[2], ox=sx + whipx, oy=sy, rot=srot)
        if t >= M1:
            def mogger_fn():
                mogger_layer(img, cam, mx, mfeet, 1.0, t, walk=(t - M1) * 2.2, glow=1.0)
                ANCH["mogger"] = cam.p(mx, mfeet - 1010)
            mog_draw = mogger_fn
        draw_mountain_scene(img, d, cam, t, mogger=mog_draw)
        # seagull
        T_SN = 18.95
        if 18.4 <= t < 20.8:
            if t < T_SN:
                k = seg(t, 18.4, T_SN)
                gx = lerp(sxp + 700, sxp + 40, k)
                gy = lerp(syp - 700, syp - 250, ease_out(k))
                carrying = False
                gf = -1
            else:
                k = seg(t, T_SN, 20.8)
                gx = lerp(sxp + 40, sxp - 900, k)
                gy = lerp(syp - 250, syp - 1100, ease_in(k))
                carrying = True
                gf = -1
            draw_seagull(d, cam, gx, gy, 1.15, t, f=gf, carrying=carrying)
            if abs(t - T_SN) < 0.25:
                for i in range(6):
                    poly(d, cam, ngon(gx + (hash01(i) - .5) * 160, gy + (hash01(i, 2) - .5) * 120, 14, 3, t * 9 + i),
                         (255, 255, 255))
        # steve
        steve_s = 1.0
        f = 1
        sandwich = t < 18.95
        gray = 0.0
        if t < T_SUMMIT:
            ph = (t - T_RUN0) * 15
            lean = 14 + max(0, ang) * 0.4
            pose = run_pose(ph, lean)
            expr = "focus"
            if 19.0 <= t < 20.7:
                expr = "despair" if t < 19.4 else "worried"
            x, y = sxp, syp
        else:
            x, y = 668, 856
            lt = t - T_SUMMIT
            f = -1
            if t < 23.15:
                pose = blend_pose(run_pose(0, 10), POSES["arms_up"], ease_out(seg(lt, 0, 0.25)))
                expr = "relief"
            elif t < M1 + 1.45:
                k = math.sin(t * 6) * 0.5 + 0.5
                pose = blend_pose(POSES["arms_up"], POSES["flex"], k)
                expr = "smug"
            else:
                f = 1
                pose = POSES["stand"]
                expr = "shock"
                if t >= M1 + 2.75:
                    lt2 = t - (M1 + 2.75)
                    k = ease_in_out(seg(lt2, 0, 0.35))
                    steve_s = 1 - 0.45 * k
                    gray = k
                    expr = "despair"
                    pose = POSES["shrug"] if lt2 > 0.1 else pose
        if t < M1 + 3.15:
            J = draw_steve(img, d, cam, x, y, steve_s, f, pose, expr, gray=gray, t=t, sandwich=sandwich,
                           look=(0.2, -0.5) if f == 1 and t > M1 else (0, 0))
            hx, hy = J["head"]
            ANCH["steve"] = cam.p(hx, hy - HR * steve_s)
            if 19.0 <= t < 20.7 or (M1 + 1.45 <= t < M1 + 2.75):
                sweat(d, cam, t, hx, hy, steve_s)
            if t < T_SUMMIT and t > 20.95:
                pass
            # dust when running
            if t < T_SUMMIT:
                for i in range(10):
                    ts = t - i * 0.05
                    lt = i * 0.05
                    px0, py0, _ = steve_run_pos(ts)
                    px = px0 - 40 - lt * 300 * (0.5 + hash01(i, int(ts * 20)))
                    py = py0 - lt * 380 + lt * lt * 1300
                    poly(d, cam, ngon(px, py, 10 * (1 - lt / 0.5) + 2, 3, i), SAND_T[1] if px0 < -250 else (200, 190, 170))
            if T_SUMMIT <= t < M1:
                sparkles(d, cam, t, hx, hy + 80, 220, n=10, seed=3, size=34)
        else:
            lt = t - (M1 + 3.15)
            draw_shards(d, cam, 668, 856, 0.55, min(1.2, lt * 1.1))
            gy = 856 - lt * 180
            ghost_layer(img, cam, 668, gy, 0.75, t, f=1)
        if t >= M1 + 1.75:
            flare = (cam, jaw[0] + 40, jaw[1] + 10, t - (M1 + 1.75))
            lens_flare(d, cam, t, jaw[0] + 50, jaw[1] + 15, t - (M1 + 1.75))
            lens_flare(d, cam, t + 0.3, jaw[0] - 110, jaw[1] + 5, t - (M1 + 1.85))
        if t >= M1 + 2.55:
            crack_t = M1 + 2.55
    elif t < T_RECAP:
        # ROOM: respawn, round 2, quake, mog 2
        z = 1 + 0.04 * seg(t, T_RESPAWN1, M2)
        cx, cy = 540, 1000
        zp = 0.0
        mx, mfeet, ms = 860, FEET_Y + 2, 0.68
        jaw = mogger_points(mx, mfeet, ms)["jaw"]
        if t >= M2 + 1.25:
            zp = ease_out(seg(t, M2 + 1.25, M2 + 1.4)) * (1 - ease_in_out(seg(t, M2 + 1.8, M2 + 1.95)))
        cam = Cam(cx=lerp(cx, jaw[0], zp), cy=lerp(cy, jaw[1], zp), z=lerp(z, 2.4, zp), ox=sx, oy=sy, rot=srot)
        if 30.2 <= t < 31.5:
            set_grade(dark=0.35)
        mog_on = t >= M2
        mog_light = ease_out(seg(t, M2, M2 + 0.4)) if mog_on else 0
        draw_room(img, d, cam, t, mog_light)
        if mog_on:
            mogger_layer(img, cam, mx, mfeet, ms, t, walk=0.0, flex=0.35 + 0.25 * math.sin(t * 3), glow=mog_light)
            ANCH["mogger"] = cam.p(mx, mfeet - 1010 * ms)
        draw_door_frame(d, cam, t)
        tx0, tx1, ttop = draw_table(d, cam, t)
        # dust from ceiling during quake
        if quake_amp(t) > 0:
            for i in range(18):
                ph = (t * 0.9 + hash01(i, 77)) % 1
                px = 60 + hash01(i, 78) * 960 + math.sin(t * 3 + i) * 20
                py = ph * 1400
                poly(d, cam, ngon(px, py, 5 + 4 * hash01(i, 79), 3, t * 4 + i), (200, 190, 175))
            for k, tj in enumerate((T_JOLT, T_JOLT + 3.1, T_JOLT + 6.3, T_JOLT + 9.0)):
                lt = t - tj
                if 0 <= lt < 0.9:
                    for i in range(7):
                        px = [180, 560, 900, 330][k] + (i - 3) * 30 * (1 + lt * 3)
                        py = FEET_Y - 10 - lt * 80 * hash01(i, k)
                        r_ = 30 * (0.4 + lt) * (1 - lt / 0.9)
                        poly(d, cam, ngon(px, py, r_, 6, i), (225, 215, 200))
        # steve state
        x, y, f, s = 250, FEET_Y, 1, 1.0
        pose, expr, look = POSES["stand"], "neutral", (0, 0)
        hide = False
        gray = 0.0
        sw = False
        if t < T_RESPAWN1 + 0.35:
            hide = True
        elif t < T_JOLT:
            pose = dict(POSES["stand"])
            pose["la"] = (22 + 8 * math.sin(t * 2), 12)
            expr = "happy" if t < 31.5 else "neutral"
        elif t < T_DROP:
            wob = math.sin(t * 12)
            pose = dict(POSES["wobble"])
            pose["torso"] = wob * 10
            expr = "shock" if t < 33.0 else "worried"
            look = (0.0, -0.8) if 36.3 <= t < 40.3 else (0, 0)
            sw = True
            if 36.3 <= t < 40.3:
                pose = blend_pose(POSES["stand"], POSES["wobble"], 0.4)
                expr = "happy" if (36.5 <= t < 37.4 or 38.6 <= t < 39.4) else "worried"
                if 37.6 <= t < 37.9 or 39.6 <= t < 39.9:
                    pose = dict(pose)
                    pose["tilt"] = math.sin(t * 40) * 16
            if t >= 40.3:
                expr = "focus"
        elif t < T_COVER:
            k = ease_out(seg(t, T_DROP, T_DROP + 0.25))
            pose = blend_pose(POSES["stand"], POSES["crawl"], k)
            x = 300
            expr = "focus"
        elif t < T_HOLD:
            k = ease_in_out(seg(t, T_COVER, T_COVER + 0.7))
            x = lerp(300, 450, k)
            ph = (t - T_COVER) * 14
            pose = dict(POSES["crawl"])
            pose["la"] = (22 + 22 * math.sin(ph), 4 + 10 * math.sin(ph))
            pose["ra"] = (30 - 22 * math.sin(ph), 10)
            expr = "focus"
        elif t < 46.6:
            x = 450
            jx, jy = room_jit(t, 51, 0.6)
            pose = blend_pose(POSES["crawl"], POSES["hold_on"], ease_out(seg(t, T_HOLD, T_HOLD + 0.2)))
            x += jx
            expr = "focus" if t < T_QUAKE_END else "relief"
        elif t < 47.05:
            k = ease_in_out(seg(t, 46.6, 47.05))
            x = lerp(450, 250, k)
            pose = blend_pose(POSES["crawl"], POSES["stand"], k)
            expr = "relief"
            f = -1
        elif t < M2 + 0.55:
            f = -1
            k = math.sin(t * 6) * 0.5 + 0.5
            pose = blend_pose(POSES["arms_up"], POSES["flex"], k)
            expr = "smug"
        else:
            f = 1
            expr = "shock"
            look = (0.6, -0.6)
            sw = True
            if t >= M2 + 2.05:
                lt2 = t - (M2 + 2.05)
                k = ease_in_out(seg(lt2, 0, 0.35))
                s = 1 - 0.45 * k
                gray = k
                expr = "despair"
                pose = POSES["shrug"]
                sw = False
        if t >= M2 + 2.4:
            hide = True
            lt = t - (M2 + 2.4)
            draw_shards(d, cam, 250, FEET_Y, 0.55, min(1.2, lt * 1.1))
            ghost_layer(img, cam, 250, FEET_Y - lt * 200, 0.8, t)
        if not hide:
            J = draw_steve(img, d, cam, x, y, s, f, pose, expr, gray=gray, t=t, look=look)
            hx, hy = J["head"]
            ANCH["steve"] = cam.p(hx, hy - HR * s)
            if sw:
                sweat(d, cam, t, hx, hy, s)
            if T_QUAKE_END <= t < M2:
                sparkles(d, cam, t, hx, hy, 200, n=8, seed=9, size=30)
            # redraw table top in front of Steve when he's under it
            if T_COVER + 0.3 <= t < 46.7:
                jx, jy = room_jit(t, 51, 0.6)
                x0, x1, top, th = TABLE["x0"] + jx, TABLE["x1"] + jx, TABLE["top"] + jy, TABLE["th"]
                poly(d, cam, [(x1 - 60, top + th), (x1 - 26, top + th), (x1 - 30, FEET_Y), (x1 - 56, FEET_Y)], WOOD_T[2])
        elif T_RESPAWN1 <= t < T_RESPAWN1 + 0.45:
            lt = (t - T_RESPAWN1) / 0.35
            if lt < 1:
                X = cam.p(250, 0)[0]
                bw = 90 * (1 - lt) + 20
                d.polygon([(X - bw, 0), (X + bw, 0), (X + bw * 0.6, cam.p(0, FEET_Y)[1]), (X - bw * 0.6, cam.p(0, FEET_Y)[1])],
                          fill=(255, 250, 210))
                draw_shards(d, cam, 250, FEET_Y, 1.0, lt, reverse=True, color=(255, 220, 90))
        if t >= M2 + 1.25:
            lens_flare(d, cam, t, jaw[0] + 30, jaw[1] + 10, t - (M2 + 1.25))
            lens_flare(d, cam, t + 0.3, jaw[0] - 80, jaw[1] + 5, t - (M2 + 1.35))
        if t >= M2 + 1.95:
            crack_t = M2 + 1.95
    else:
        # RECAP in polygon heaven
        set_grade()
        draw_heaven(img, d, t)
        lt = t - T_RECAP
        gx = lerp(170, 900, seg(t, T_RECAP, 56.0))
        gy = 1400 + 40 * math.sin(lt * 2.2)
        ghost_layer(img, IDENT, gx, gy, 0.85, t, alpha=0.85)
        sparkles(d, IDENT, t, gx, gy - 200, 180, n=6, seed=4, size=22, color=(255, 255, 255))

    # ---------------------------------------------------------- post FX on the scene layer
    arr = None
    blur_k = 0
    if samp > 6 and quake_amp(t) > 0:
        blur_k = min(18, samp * 0.5)
    if whip > 0:
        blur_k = max(blur_k, 140 * math.sin(math.pi * clamp(whip)) + 20)
    if blur_k > 1 or danger > 0.02:
        arr = np.asarray(img, dtype=np.float32)
        if blur_k > 1:
            if whip > 0:
                arr = hblur(arr, blur_k)
            else:
                # 3-tap motion blur along shake direction
                dx2, dy2 = shake_at(t - 1 / 60)[:2]
                ddx, ddy = int(sx - dx2), int(sy - dy2)
                a2 = np.roll(arr, (ddy, ddx), axis=(0, 1))
                a3 = np.roll(arr, (ddy // 2, ddx // 2), axis=(0, 1))
                arr = (arr * 0.45 + a2 * 0.3 + a3 * 0.25)
        if danger > 0.02:
            pulse = 0.55 + 0.45 * math.sin(t * 7)
            arr = apply_vignette(arr, danger * 0.75 * pulse)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img)
    if 3.0 <= t < 4.3 or 30.2 <= t < 31.5:
        pass
    if crack_t is not None:
        crack_effect(d, t, crack_t, cx=540, cy=410)

    # ---------------------------------------------------------- overlays
    for o in OVERLAYS:
        if o.active(t):
            o.draw(img, d, t)

    # ---------------------------------------------------------- impact flashes (2-3 frames)
    for ft in FLASHES:
        k = (t - ft) * FPS
        if 0 <= k < 3:
            a = [0.75, 0.45, 0.18][int(k)]
            white = Image.new("RGB", (W, H), (255, 255, 255))
            img = Image.blend(img, white, a)
            break
    return img.tobytes()


