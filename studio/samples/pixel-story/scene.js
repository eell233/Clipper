// Sample: pixel story art, asked for by the owner on 31 December 2026. Not used by the daily run.
import { DATA, clamp, lerp, prog, easeIO, easeOut, back, io, rng, line, word } from '../../lib/kit.js';
import { PW, PH, INK, ramp, init, show, P, R, tone, area, flat, ball, cap, poly, grad, group, glow, width, text, bay } from './px.js';
const { sin, cos, PI, round, floor, abs, hypot, max, min } = Math;
const SKIN = ramp('8a4836 c77b58 eca878 fbd3a4'), TAN = ramp('6e3a2e a8623f d08e5e edb888'), RICE = ramp('a893a8 dccbc4 fff4dc ffffff'), BLUE = ramp('1f2f55 2f4f86 4a7bb5 86bbe0'), RED = ramp('5a1a2c 9c2a35 d4473f f2845c'),
  STRAW = ramp('7a4a22 b57a33 e3ae4e f9dc83'), GREEN = ramp('1d3b37 2c6146 4f9150 93c05a'), WOOD = ramp('3a2130 6b3b36 a05f42 cf9158'), IRON = ramp('1b1730 322c4c 54507a 8e8cb4'), GOLD = ramp('a34a1e e88a24 ffc73e fff0a0'), ICE = ramp('3a5a9c 6f9fdc b5dcf6 ffffff'),
  SD = ramp('3d2c50 6b4c70 a3748a d8a598 f6d3a8'), SN = ramp('1c1836 2e2750 4a3a68 74506e a8705e'), SY = ramp('57525e 87806f b3a98c d9cfa6 f3ecc8'),
  DAWN = ramp('33235e 6a3278 b0446f ec6d50 ffa653 ffdf86'), DAY = ramp('2769b4 3f92d6 72bfec b4e2f2 e4f4ea');
const WHITE = 0xffffffff, Q = t => floor(t * 12) / 12, col = s => ramp(s)[0], hash = (a, b) => { const s = sin(a * 127.1 + b * 311.7) * 43758.5453; return s - floor(s); };

// ---- space: a camera at distance D; things further away (d) shrink and slide less ----
let C = { x: 0, y: 0, D: 1 };
const FX = 90, FY = 126, pj = (x, y, d = 0) => { const k = 1 / (C.D + d); return [FX + (x - C.x) * k, FY + (y - C.y) * k, k]; };

// ---- people: round heads, dot eyes, rosy cheeks, like the paper people of the channel ----
function person(o) {                                                    // x, y = middle of the head on screen, s = size (1: head 52 px wide)
  const { x, y, s, skin = SKIN, cloth = BLUE, look = [0, 0], hat, hair = INK, lean = 0 } = o, big = s > .42, r = 26 * s;
  group(() => { cap(x + lean * s, y + 44 * s, x + lean * s * .4, y + 96 * s, 21 * s, cloth, 25 * s); if (big) { cap(x - 7 * s, y + 25 * s, x + 2 * s, y + 42 * s, 2.4 * s, cloth[3]); cap(x + 9 * s, y + 25 * s, x + 2 * s, y + 42 * s, 2.4 * s, cloth[3]); } if (o.pack) { cap(x - 13 * s, y + 28 * s, x - 14 * s, y + 80 * s, 3.4 * s, RED); cap(x + 13 * s, y + 28 * s, x + 14 * s, y + 80 * s, 3.4 * s, RED); } });
  group(() => {
    ball(x - 25 * s, y + 3 * s, 5 * s, 6 * s, skin); ball(x + 25 * s, y + 3 * s, 5 * s, 6 * s, skin); ball(x, y, r, 25 * s * (o.sq || 1), skin, .12);
    if (!big) { if (r > 3) { const e = max(1, round(5 * s)); R(x - 9 * s + look[0], y - s * 2, max(1, e * .7), e, INK); R(x + 6 * s + look[0], y - s * 2, max(1, e * .7), e, INK); if (r > 5) R(x - 3 * s, y + 10 * s, 6 * s, max(1, 2 * s), RED[1]); } }
    else {
      for (const m of [-1, 1]) flat(x + m * 16 * s, y + 9 * s, 5 * s, 3 * s, skin === TAN ? col('c9684a') : RED[3]);
      for (const m of [-1, 1]) {
        const ex = x + m * 10 * s + look[0] * s, ey = y - 1 * s + look[1] * s;
        if (o.blink) R(ex - 3 * s, ey, 7 * s, max(1, 1.6 * s), INK);
        else if (o.happy) { cap(ex - 3.4 * s, ey + 1.6 * s, ex, ey - 1.8 * s, .9 * s, INK); cap(ex, ey - 1.8 * s, ex + 3.4 * s, ey + 1.6 * s, .9 * s, INK); }
        else if (o.wide) { flat(x + m * 10 * s, y - 1 * s, 7.4 * s, 8.4 * s, INK); flat(x + m * 10 * s, y - 1 * s, 6.2 * s, 7.2 * s, WHITE); flat(ex + look[0] * s * .4, ey, 2.6 * s, 3.2 * s, INK); }
        else { flat(ex, ey, 3 * s, 4.6 * s, INK); R(ex - 1.6 * s, ey - 3 * s, max(1, 1.8 * s), max(1, 1.8 * s), WHITE); }
        const b = o.brow || 0, by = y - (13 + (o.up || 0)) * s; cap(x + m * 5 * s, by + b * 3 * s, x + m * 14 * s, by - b * 2.4 * s, 1.5 * s, hair);
      }
      const mx = x + look[0] * s * .5, my = y + 13 * s, M = o.mouth || 'smile';
      if (M === 'grit') { R(mx - 9 * s, my - 4 * s, 18 * s, 8 * s, INK); R(mx - 8 * s, my - 3 * s, 16 * s, 6 * s, WHITE); R(mx - 8 * s, my, 16 * s, 1, SKIN[0]); for (let i = -1; i < 2; i++) R(mx + i * 4.4 * s, my - 3 * s, 1, 6 * s, SKIN[0]); }
      if (M === 'grin') { area(mx - 10 * s, my - 4 * s, mx + 10 * s, my + 8 * s, (i, j) => { const u = (i + .5 - mx) / (9.6 * s), v = (j - my + 3 * s) / (10 * s); return v >= 0 && u * u + v * v < 1 ? v < .36 ? WHITE : v > .7 ? RED[2] : RED[0] : 0; }); }
      if (M === 'o') { flat(mx, my + 1, 4.6 * s, (o.mo || 6) * s, RED[0]); flat(mx, my + 3 * s, 3 * s, 2 * s, RED[2]); }
      if (M === 'smile') { cap(mx - 7 * s, my, mx, my + 3 * s, 1.1 * s, RED[0]); cap(mx, my + 3 * s, mx + 7 * s, my, 1.1 * s, RED[0]); }
      if (M === 'chew') { const c = sin(o.t * 26) * 2 * s; ball(x - 15 * s, y + 9 * s, 8 * s, 7 * s, skin, .15); ball(x + 15 * s, y + 9 * s, 8 * s, 7 * s, skin, .15); R(mx - 4 * s + c, my, 8 * s, 2 * s, RED[0]); }
      if (M === 'glue') { ball(mx, my, 13 * s, 5.5 * s, RICE, .2); cap(mx - 7 * s, my + 3 * s, mx - 8 * s, my + 11 * s, 1.8 * s, RICE); cap(mx + 5 * s, my + 3 * s, mx + 6 * s, my + 8 * s, 1.8 * s, RICE); cap(mx - 9 * s, my, mx + 9 * s, my + (sin(o.t * 30) > 0 ? 1 : -1) * s, .8 * s, RICE[0]); }
      if (M === 'flat') R(mx - 5 * s, my, 10 * s, max(1, 2 * s), RED[0]);
    }
  });
  group(() => {
    if (hat === 'straw') { poly([[x - 40 * s, y - 13 * s], [x - 5 * s, y - 46 * s], [x + 5 * s, y - 46 * s], [x + 40 * s, y - 13 * s], [x + 20 * s, y - 9 * s], [x - 20 * s, y - 9 * s]], (i, j) => { const v = (j - y + 46 * s) / (36 * s), u = (i - x) / (40 * s * v + 1); return tone(STRAW, .72 - u * .4 - (v > .86 ? .35 : 0) + (floor((u + 2) * 6) % 2 ? .1 : -.06), i, j); }); }
    if (hat === 'wrap') { area(x - 28 * s, y - 32 * s, x + 28 * s, y - 13 * s, (i, j) => { const u = (i + .5 - x) / (27 * s), v = (j + .5 - y + 9 * s) / (22 * s); return u * u + v * v < 1 ? tone(o.hatc || RED, .7 - u * .35 - (v + 1) * .3, i, j) : 0; }); ball(x + 25 * s, y - 14 * s, 5 * s, 5 * s, o.hatc || RED); }
    if (hat === 'cap') { area(x - 28 * s, y - 32 * s, x + 28 * s, y - 12 * s, (i, j) => { const u = (i + .5 - x) / (27 * s), v = (j + .5 - y + 9 * s) / (23 * s); return u * u + v * v < 1 ? tone(GREEN, .85 - u * .35 - (v + 1) * .3, i, j) : 0; }); cap(x - 24 * s, y - 13 * s, x + 24 * s, y - 13 * s, 3.4 * s, GREEN[1]); }
  });
}
const arm = (x0, y0, x1, y1, s, cloth, skin = SKIN, bend = 8) => group(() => { const mx = (x0 + x1) / 2 + bend * s, my = (y0 + y1) / 2 + 7 * s; cap(x0, y0, mx, my, 7 * s, cloth); cap(mx, my, x1, y1, 6.6 * s, cloth); ball(x1, y1, 7 * s, 6.6 * s, skin, .15); });
const goo = (x0, y0, x1, y1, w, thin = .3) => { const n = max(2, abs(y1 - y0) | 0); for (let i = 0; i <= n; i++) { const k = i / n, q = max(.6, w * (thin + (1 - thin) * (2 * k - 1) ** 2)); R(lerp(x0, x1, k) + sin(k * PI) * sin(x0) * 2 - q, lerp(y0, y1, k), q * 2, 1.5, RICE[2]); R(lerp(x0, x1, k) + sin(k * PI) * sin(x0) * 2 + q - 1, lerp(y0, y1, k), 1, 1.5, RICE[1]); } };

// ---- the Great Wall: big stone blocks near the lens, a ribbon over the ridges far away ----
function blocks(x0, x1, y0, y1, S, seam, d = 0, bw = 46, bh = 21) {      // world area filled with stone blocks
  const [a, b, k] = pj(x0, y0, d), [c, e] = pj(x1, y1, d);
  area(max(a, 0), max(b, 0), min(c, PW), min(e, PH), (i, j) => {
    const wx = C.x + (i + .5 - FX) / k, wy = C.y + (j + .5 - FY) / k, r = floor((wy - y0) / bh), ox = wx + (r & 1 ? bw / 2 : 0) + 1000 * bw, q = floor(ox / bw), fx = ox - q * bw, fy = wy - y0 - r * bh, e = 1.05 / k;
    if (fx < max(2, e) || fy < max(2, e)) return tone(seam, .55 + hash(q, r) * .3, i, j);
    const h = hash(q + 7, r + 3); let v = .42 + h * .26; if (k > .5) { if (fx < 4 || fy < 4) v += .22; if (fx > bw - 2.4 || fy > bh - 2.4) v -= .24; if (hash(floor(wx / 3) + 9, floor(wy / 2)) > .93) v -= .2; }
    return tone(S, v - (wy - y0) * .0012, i, j);
  });
}
function hillside(day) {
  const r = day ? LY[4] : LD[4], [, y0, k] = pj(0, 172); if (y0 > PH) return;
  for (let x = 0; x < PW; x++) { const wx = C.x + (x - FX) / k, y = y0 + sin(wx * .011) * 14 * k - 2; for (let j = max(0, round(y)); j < PH; j++) P(x, j, tone(r, .66 - (j - y) * .006 + (hash(x >> 1, j >> 1) - .5) * .22, x, j)); }
  for (let i = 0; i < 46; i++) { const [x, y] = pj(-640 + i * 31 + hash(i, 1) * 24, 176 + hash(i, 2) * 260 * (i % 3) / 2), q = (26 + hash(i, 3) * 26) * k; ball(x, y, q * 1.3, q, r, .12); }
}
function pine(day, t) {                                                // dark tree close to the lens: the strongest depth cue of the wide view
  if (C.D < 2.2) return; const k0 = 1 / (C.D - 1.5), x = FX + (-205 - C.x) * k0 + 0, b = FY + (420 - C.y) * k0, r = day ? ramp('12302f 1b4a3c 2a6a48 4a8c50') : ramp('150f2c 231a42 3a2858 5c3c6c');
  cap(x, b, x, b - 560 * k0, 5 * k0 * 1.6, r[0]); for (let i = 0; i < 8; i++) { const y = b - (150 + i * 56) * k0, w = (128 - i * 13) * k0, sw = sin(t * 1.6 + i * .5) * 2; poly([[x, y - 62 * k0], [x + w + sw, y + 20 * k0], [x + w * .6 + sw, y + 13 * k0], [x + w * .35, y + 24 * k0], [x, y + 12 * k0], [x - w * .35, y + 24 * k0], [x - w + sw, y + 20 * k0]], (i2, j) => tone(r, .3 + (i2 - x) / w * .25 - (j - y) / (90 * k0) * .3, i2, j)); }
}
function nearWall(S, seam, merlons = true) {
  if (merlons) for (const m of [-1, 1]) for (let i = 0; i < 9; i++) { const x = m * (92 + i * 66); blocks(x - 21, x + 21, -44, 0, S, seam, 0, 42, 22); const [a, b, k] = pj(x - 24, -48); R(a, b, 48 * k, max(1, 5 * k), S[4]); R(a, b + 5 * k, 48 * k, max(1, 2 * k), S[0]); }
  const far = C.D > 2.4, sm = far ? [S[3], S[3], S[4], S[4]] : seam; blocks(-620, 720, 0, 172, S, sm); hillside(S === SY); const [, y, k] = pj(0, 0); R(0, y, PW, max(1, 3 * k), S[4]);
}
const RID = [   // distance, base height, bumps, which way the wall runs
  [15, -760, 380, .0021, 1.2], [9.5, -360, 270, .0029, 3.9], [6, -130, 170, .0042, .5], [3.4, 10, 105, .0065, 2.7], [1.5, 95, 60, .010, 5.2]];
const crest = (i, x) => { const [, b, a, f, p] = RID[i]; return b - a * (sin(x * f + p) * .7 + sin(x * f * 2.3 + p * 3) * .3); };
function ridges(L, S, t, day) {
  RID.forEach(([d], i) => {
    const k = 1 / (C.D + d), W = x => C.x + (x + .5 - FX) / k;
    for (let x = 0; x < PW; x++) { const wx = W(x), y = FY + (crest(i, wx) - C.y) * k, sl = crest(i, wx + 8) - crest(i, wx - 8); for (let j = max(0, round(y)); j < PH; j++) { const dp = (j - y) / k; P(x, j, tone(L[i], .74 + sl * .012 - dp * .0016 + (hash(x >> 1, j >> 1) - .5) * .2 + (dp < 7 ? .15 : 0), x, j)); } }
    const wh = 52 * k, th = 125 * k;                                            // wall ribbon along the crest, with towers
    if (i && wh >= 1.5) {
      for (let x = 0; x < PW; x++) { const wx = W(x), y = round(FY + (crest(i, wx) - C.y) * k), h = max(2, round(wh)); for (let j = -h; j <= 2; j++) { const v = j === -h ? .95 : j > 0 ? .1 : .62 - (j + h) / h * .3 + (((x + (j & 1 ? 2 : 0)) & 3) === 0 && k > .13 ? -.16 : 0); P(x, y + j, tone(S, v, x, y + j)); } if ((floor(wx / (30 * max(1, .09 / k))) & 1) && h > 2) { P(x, y - h - 1, S[4]); if (h > 7) { P(x, y - h - 2, S[4]); P(x, y - h - 1, S[3]); } } }
      const step = 620 + i * 90 * (4 - i); for (let q = floor(W(-20) / step); q <= W(PW + 20) / step; q++) { const wx = q * step + 200 + i * 60, x = FX + (wx - C.x) * k, y = FY + (crest(i, wx) - C.y) * k, w = max(3, 62 * k); group(() => { R(x - w / 2, y - th, w, th + 4, S[2]); R(x - w / 2, y - th, w * .4, th + 4, S[3]); R(x + w * .28, y - th, w * .22, th + 4, S[1]); R(x - w * .62, y - th, w * 1.24, max(1, 8 * k), S[4]); for (let m = -2; m <= 2; m += 2) R(x + m * w * .27 - 1, y - th - max(1, 9 * k), max(1, w * .2), max(1, 9 * k), S[3]); if (w > 6) { const lit = day ? S[0] : GOLD[2]; R(x - w * .22, y - th * .66, max(1, w * .16), max(1, th * .2), lit); R(x + w * .1, y - th * .66, max(1, w * .16), max(1, th * .2), lit); } }, S[0]); if (!day && w > 6) glow(x, y - th * .56, w * 1.1, GOLD[2], .3); }
    }
    if (i < 4) { const y = FY + (crest(i, C.x) + 220 - C.y) * k, m = L[5]; area(0, y - 6, PW, y + 14, (x, j) => { const u = (j - y - 3 * sin(x * .06 + i * 2 + t * (.5 - i * .06))) / 9; return u > -1 && u < 1.2 && (1 - abs(u)) * .62 > bay(x, j) ? m : 0; }); }        // mist in the valleys
  });
}
const cloud = (x, y, s, r) => { for (const [a, b, q] of [[-17, 2, 8], [-7, -3, 11], [6, -5, 12], [17, 1, 9]]) ball(x + a * s, y + b * s, q * s, q * s * .72, r, .2); };
const LD = ['6a3f86 8a4a8c b2608c d9808a', '4f3878 74458a a4588a d2787c', '3a3068 5c3c7c 8b4c80 c26a72', '2a2856 3f3868 6b4774 a65e6a', '222650 34406a 54587a 8a6c78'].map(ramp); LD.push(col('ffb574'));
const LY = ['7fb0c4 95c2cc aed2d2 c8e2da', '5f9db0 78b0b4 94c4b8 b4d6c0', '3f8488 559a88 74b08a 9cc690', '2f6e62 41865e 5f9e5c 8ebb62', '235748 2f7048 4c8c46 84b04c'].map(ramp); LY.push(col('e9f6ee'));
const birds = (t, x, y, c) => { for (let i = 0; i < 5; i++) { const bx = x + i * 9 + t * 9, by = y + abs(i - 2) * 4 + sin(t * 2 + i) * 2, f = floor(t * 8 + i) % 3 - 1; P(bx, by, c); P(bx + 1, by, c); P(bx - 1, by - f, c); P(bx - 2, by - f * 2, c); P(bx + 2, by - f, c); P(bx + 3, by - f * 2, c); } };
function walker(x, t, sp, cloth, load, dir = 1) {                      // tiny worker on the near wall
  const [px, py, k] = pj(x + t * sp * dir, -62 - abs(sin(t * 9 + x)) * 4), s = k * .82; if (px < -30 || px > 210) return;
  person({ x: px, y: py, s, cloth, hat: load === 'pack' ? 'cap' : 'straw', look: [dir, 0] });
  if (load === 'pole') group(() => { cap(px - 46 * s, py + 26 * s, px + 46 * s, py + 26 * s, max(.7, 2 * s), WOOD[3]); for (const m of [-1, 1]) { R(px + m * 44 * s, py + 26 * s, 1, 16 * s, WOOD[1]); ball(px + m * 44 * s, py + 48 * s, 14 * s, 9 * s, STRAW); ball(px + m * 44 * s, py + 40 * s, 11 * s, 5 * s, RICE, .3); } });
}

// ---- 1. dawn: the stone that will not let go ----
const HELD = word(0, 6), RICEW = word(0, 10), T2 = line(1).start - .05;
function dawn(t) {
  const q = Q(t), z = io(t, 1.34, 2.24), snap = back(prog(q, HELD - .06, HELD + .1)), up = 1 - snap, hit = q > HELD + .02 ? Math.exp(-(q - HELD) * 9) : 0;
  C = { D: lerp(1, 4.5, z), x: lerp(-3 + t * 5, 34 + t * 8, z), y: lerp(-49, -268, z) + (hit > .1 ? round(sin(t * 90) * hit * 5) : 0) };
  grad(0, 185, DAWN); const sy = lerp(74, 92, z) - t * 3; for (let i = 5; i > 0; i--) glow(118, sy, 24 + i * 13, i > 3 ? DAWN[3] : i > 1 ? DAWN[4] : DAWN[5], .5); flat(118, sy, 21, 21, GOLD[3]); flat(118, sy, 19, 19, col('fff8d8'));
  cloud(24 + t * 2, 42, .9, ramp('8a3a74 d15a68 ff9a62 ffd08a')); cloud(158 - t * 1.4, 28, .6, ramp('8a3a74 d15a68 ff9a62 ffd08a')); ridges(LD, SD, t, false); if (z > .1) birds(t, 30, 62, SD[0]);
  const strain = up * sin(q * 38) * 1.4, lift = lerp(22, 40, easeOut(prog(t, 0, HELD))) * up + strain, [hx, hy, k] = pj(strain, -86 - lift * .32 + (1 - up) * hit * 6), cheer = q > HELD + .3;
  if (z > .02) { walker(-330, t, 24, RED, 'pole'); walker(210, t, 20, GREEN, 'pole', -1); walker(470, t, 24, BLUE, 'pole', -1); walker(-560, t, 26, GREEN, 'pole'); }
  person({ x: hx, y: hy, s: k, cloth: BLUE, hat: 'straw', brow: up > .4 ? -1 : 0, up: up > .4 ? 0 : 5, mouth: up > .4 ? 'grit' : cheer ? 'grin' : 'o', wide: up > .4 ? false : !cheer, happy: cheer, look: up > .4 ? [sin(q * 5) * 1.5, 3] : [0, 0], blink: false, t: q });
  nearWall(SD, RICE);
  const top = -lift, S0 = [-36, 36, top - 25, top];                       // the lifted stone, with sticky rice stretching under it
  if (up > .03) { const [a, b, kk] = pj(-30, top), [, c] = pj(0, 2), n = 6; group(() => { for (let i = 0; i < n; i++) { const x = a + (i + .5) * 60 * kk / n; goo(x + sin(i * 9) * 2, b - 1, x + sin(i * 5 + 1) * 3, c, (3.8 + (i % 3)) * kk, up > .5 ? [.2, .12, .3][i % 3] : .5); } for (let i = 0; i < 7; i++) ball(a + (i + .5) * 60 * kk / n, c, 7 * kk, 3.4 * kk, RICE, .2); }, RICE[0]); }
  const [bx, by, bk] = pj(S0[0], S0[2]); group(() => { R(bx, by, 72 * bk, 25 * bk, SD[3]); R(bx, by, 72 * bk, max(1, 3 * bk), SD[4]); R(bx, by, max(1, 3 * bk), 25 * bk, SD[4]); R(bx, by + 22 * bk, 72 * bk, 3 * bk, SD[1]); R(bx + 69 * bk, by, 3 * bk, 25 * bk, SD[1]); if (bk > .5) for (let i = 0; i < 26; i++) P(bx + 5 + hash(i, 1) * 60 * bk, by + 5 + hash(i, 2) * 15 * bk, SD[i % 2 ? 2 : 4]); });
  if (up < .5) for (let i = 0; i < 9; i++) { const [gx, gy, gk] = pj(-34 + i * 8.5, 0); ball(gx, gy + gk, 6 * gk, (3 + i % 3) * gk, RICE, .2); }
  const ch = cheer ? back(prog(q, HELD + .3, HELD + .55)) : 0;
  for (const m of [-1, 1]) { const [sx, syy] = pj(m * 21 + strain, -52 - lift * .3), [ax, ay] = pj(m * lerp(39, 56, ch) , lerp(top - 11, -74, ch) + ch * sin(q * 20) * 4); arm(sx, syy, ax, ay, k, BLUE, SKIN, m * 9); }
  if (up > .5) for (let i = 0; i < 4; i++) { const p = (q * 1.7 + i / 4) % 1, m = i % 2 ? 1 : -1; const X = hx + m * (34 + p * 16), Y = hy - 8 - p * 14 + p * p * 26; R(X, Y, 2, 3, ICE[3]); P(X, Y - 1, ICE[1]); }
  const a = t - HELD - .03; if (a > 0 && a < .7) for (let i = 0; i < 22; i++) { const v = 70 + hash(i, 5) * 90, an = PI * (1.05 + .9 * hash(i, 6)), [gx, gy] = pj(-34 + 68 * hash(i, 7), -2), X = gx + cos(an) * v * a, Y = gy + sin(an) * v * a + 260 * a * a; ball(X, Y, 1 + hash(i, 8) * 2, 1 + hash(i, 8) * 1.6, RICE, .3); }
  pine(false, t);
}

// steam that rolls up and hides the change of place
function steam(p, r) {
  if (p <= 0 || p >= 1) return; const top = lerp(PH + 30, -60, clamp(p / .48)), bot = lerp(PH + 60, -40, clamp((p - .5) / .48)), drift = p * 60;
  area(0, top, PW, bot, (x, y) => tone(r, .62, x, y));
  for (let i = 0; i < 150; i++) { const x = (i * 47) % 210 - 15, y = (i * 83.7) % 400 - 30 - drift, q = 13 + hash(i, 3) * 13; if (y > top - 4 && y < bot + 4) ball(x + sin(i + p * 6) * 4, y, q * 1.15, q, r, .1 + hash(i, 4) * .16); }
}

// ---- 2. the pot at night ----
const SOUP = word(1, 5), LIME = word(1, 9), MORT = word(1, 12), T3 = line(2).start - .02;
function pot(t) {
  const a = t - T2, q = Q(t), dive = prog(t, T3 - .42, T3) ** 2.4;
  const bite = io(q, SOUP - .25, SOUP + .02) * (1 - io(q, SOUP + .5, SOUP + .7)), pour = back(prog(q, LIME - .2, LIME)) * (1 - io(q, LIME + .62, LIME + .85)), stuck = q > MORT - .05;
  C = { D: lerp(lerp(1.16, .96, easeOut(prog(a, 0, 1.2))), .1, dive), x: lerp(lerp(0, 9, io(t, T2 + .3, MORT)), 0, dive), y: lerp(lerp(-46, -20, easeOut(prog(a, 0, 1))), 21, dive) };
  R(0, 0, PW, PH, SN[0]); blocks(-900, 900, -640, 330, SN, SN, 1.1, 74, 34);
  const fl = .5 + .12 * sin(q * 31) + .08 * sin(q * 47); { const [x, y, k] = pj(0, 60); for (let i = 4; i > 0; i--) glow(x, y, (40 + i * 27) * k, i > 2 ? SN[3] : SN[4], fl); }
  for (const m of [-1, 1]) { const [x, y, k] = pj(m * 122 + 6, -196 + 5 * sin(t * 2 + m), .55); R(x, 0, 1, y, WOOD[1]); glow(x, y, 52 * k, RED[2], .5); glow(x, y, 34 * k, GOLD[1], .5); group(() => { ball(x, y, 19 * k, 22 * k, ramp('9c2a35 d4473f ff8a3e ffe375'), .1); R(x - 8 * k, y - 25 * k, 16 * k, 5 * k, WOOD[2]); R(x - 8 * k, y + 20 * k, 16 * k, 5 * k, WOOD[2]); R(x - 1, y + 25 * k, 2, 14 * k, RED[2]); }); }
  { const [, y] = pj(0, 104); area(0, y, PW, PH, (i, j) => tone(ramp('241a3a 3b2742 65394a a05a48'), .75 - abs(i - FX) / 190 - (j - y) / 210 + (hash(i >> 2, j >> 1) - .5) * .2, i, j)); }
  const cookLook = stuck ? [4, 0] : pour > .3 ? [3, 3] : [2, 4], [cx, cy, k] = pj(-42, -57 + sin(q * 7) * 1.5), [gx, gy] = pj(44, -54 - (stuck ? 3 * abs(sin(q * 16)) : 0) - pour * 5);
  person({ x: cx, y: cy, s: k * .86, skin: TAN, cloth: RED, hat: 'wrap', hatc: ramp('27466e 3f79a8 7cb6d2 c4e6ea'), look: cookLook, mouth: stuck ? 'flat' : 'smile', brow: stuck ? -1 : .2, up: stuck ? 0 : 3, blink: q % 2.3 < .1, t: q });
  person({ x: gx, y: gy, s: k * .86, cloth: GREEN, hat: 'straw', look: stuck ? [-3, 1] : bite > .5 ? [-4, 4] : [-3, 3], wide: stuck, brow: stuck ? .9 : 0, up: stuck ? 6 : 2, mouth: stuck ? 'glue' : q > SOUP + .04 && q < LIME - .1 ? 'chew' : bite > .2 ? 'o' : 'smile', happy: q > SOUP + .1 && q < LIME - .25, t: q });
  // pot: back rim, soup, then the front
  const [px, py, pk] = pj(0, 21), thick = io(t, LIME, MORT), SO = thick > .5 ? RICE : ramp('b98a6a e6c79a fdeec6 ffffff');
  group(() => ball(px, py, 73 * pk, 19 * pk, IRON, .1)); area(px - 66 * pk, py - 15 * pk, px + 66 * pk, py + 15 * pk, (i, j) => { const u = (i + .5 - px) / (65 * pk), v = (j + .5 - py) / (14 * pk), r2 = u * u + v * v; if (r2 > 1) return 0; const an = Math.atan2(v, u) + sin(r2 * 5 - t * 2) * .6 - t * 3, w = sin(an * 2 + r2 * 9); return tone(SO, .66 + w * (dive > .5 ? .06 : .17) - (v < -.55 ? .2 : 0), i, j); });
  for (let i = 0; i < 9; i++) { const p = (q * 1.5 + hash(i, 1)) % 1, x = px + (hash(i, 2 + floor(q * 1.5 + hash(i, 1))) - .5) * 98 * pk, y = py + (hash(i, 9) - .5) * 14 * pk; if (p < .75) ball(x, y, (2 + p * 5) * pk, (1.6 + p * 4) * pk, RICE, .2); else for (const m of [-1, 0, 1]) P(x + m * 5, y - 5 - (m ? 0 : 2), WHITE); }
  { const an = q * 5.2, [sx, sy] = pj(-14 + cos(an) * 20, 21 + sin(an) * 6), [tx, ty] = pj(-27 + cos(an) * 6, -25 + sin(an) * 2), [ax, ay] = pj(-46, -22); if (dive < .3) { group(() => cap(tx, ty, sx, sy, 3.4 * pk, WOOD)); ball(sx, sy, 8 * pk, 3 * pk, RICE, .2); arm(ax - 16 * pk, ay + 4, lerp(tx, sx, .32), lerp(ty, sy, .32), k * .86, RED, TAN, -7); arm(ax + 14 * pk, ay + 6, lerp(tx, sx, .55), lerp(ty, sy, .55), k * .86, RED, TAN, 4); } }
  if (dive < .5) {
    const [sx, sy] = pj(62, -22), h = [lerp(61, 60, pour), lerp(-4, -17, pour)], [bx, by] = pj(...h);                   // sack of lime
    if (pour > .5) { const [ex, ey] = pj(24, 20); for (let i = 0; i < 60; i++) { const p = (t * 3 + hash(i, 1)) % 1; R(lerp(bx - 16 * pk, ex, p) + (hash(i, 2) - .5) * (6 + p * 12), lerp(by + 4, ey, p * p), 2, 2, i % 4 ? WHITE : ICE[2]); } }
    group(() => { const an = lerp(-.2, -1.9, pour), ux = cos(an + PI / 2), uy = sin(an + PI / 2); cap(bx - ux * 0, by, bx + ux * 1 + cos(an - PI / 2) * -20 * pk, by + sin(an - PI / 2) * -20 * pk, 13 * pk, ramp('80604c b48f66 dcbf8c f4e2b4'), 17 * pk); ball(bx, by, 9 * pk, 6 * pk, RICE, .4); });
    arm(sx, sy, bx + 6 * pk, by + 9 * pk, k * .86, GREEN, SKIN, 10);
    const [lx, ly] = pj(28, -20), mh = stuck ? [26 - 5 * abs(sin(q * 16)), -36] : [lerp(20, 27, bite), lerp(-4, -24, bite)], [mx, my] = pj(...mh);         // the other hand sneaks a bite
    if (stuck) { goo(gx - 3, gy + 12 * k, mx, my, 3 * k, .3); }
    group(() => { cap(mx, my, mx + 12 * pk, my - 8 * pk, .8, WOOD[3]); cap(mx + 1, my + 3, mx + 13 * pk, my - 5 * pk, .8, WOOD[2]); }, 0); if (bite > .05 && q < SOUP + .1) ball(mx + 9 * pk, my - 5 * pk, 5 * pk, 4 * pk, RICE, .3);
    arm(lx, ly + 4, mx, my, k * .8, GREEN, SKIN, -8);
  }
  { const [, by] = pj(0, 21); area(px - 74 * pk, by, px + 74 * pk, by + 84 * pk, (i, j) => { const u = (i + .5 - px) / (72 * pk), v = (j + .5 - by) / (76 * pk), front = v * 76 > 19 * Math.sqrt(max(0, 1 - u * u)) - 1, body = u * u * .92 + (v > .35 ? ((v - .35) / .62) ** 2 : 0) < 1; return front && body ? tone(IRON, .5 - u * .3 - v * .35 + (v < .3 ? .16 : 0) + (v > .7 ? .1 : 0), i, j) : 0; }); area(px - 74 * pk, by - 2, px + 75 * pk, by + 26 * pk, (i, j) => { const u = (i + .5 - px) / (73 * pk), e = 19 * pk * Math.sqrt(max(0, 1 - u * u)), y = j - by; return abs(u) < 1 && y > e - 5 * pk && y < e + 1 ? y < e - 2.5 * pk ? IRON[3] : IRON[2] : 0; }); }
  for (let i = 0; i < 15; i++) { const [fx, fy, fk] = pj(-56 + i * 8, 104), h = (24 + 18 * hash(i, floor(q * 12))) * fk; for (const [w, r, c] of [[8, 1, 'e8582c'], [6, .72, 'ffa32e'], [3.4, .45, 'ffe98a']]) poly([[fx - w * fk, fy], [fx - w * .5 * fk, fy - h * r * .5], [fx + sin(i + q * 20) * 3, fy - h * r], [fx + w * .6 * fk, fy - h * r * .45], [fx + w * fk, fy]], col(c)); }
  for (let i = 0; i < 7; i++) { const [fx, fy, fk] = pj(-66 + i * 22, 107 + (i % 2) * 4); group(() => ball(fx, fy, 14 * fk, 9 * fk, SN, .28)); }
  for (let i = 0; i < 16; i++) { const p = (t * .55 + hash(i, 3)) % 1, x = px + (hash(i, 4) - .5) * 110 + sin(t * 4 + i) * 5; P(x, py + 80 - p * 170, p < .5 ? GOLD[2] : RED[3]); }
  for (let i = 0; i < 5; i++) { const p = (t * .5 + i / 5) % 1, x = px + sin(i * 9 + p * 5) * 14 + (i - 2) * 9, y = py - 12 - p * 105; area(x - 9, y - 7, x + 9, y + 7, (u, v) => (1 - hypot((u - x) / 9, (v - y) / 7)) * (1 - p) * .8 > bay(u, v) ? RICE[2] : 0); }
  const pf = t - LIME - .05; if (pf > 0 && pf < .8) for (let i = 0; i < 13; i++) { const p = clamp(pf * 1.5 - hash(i, 2) * .3), [X, Y] = pj(24 + (hash(i, 1) - .5) * 66 * (.4 + p), 14 - p * 26 * hash(i, 3)), r = (4 + 7 * hash(i, 4)) * sin(p * PI); if (r > 1) ball(X, Y, r, r * .8, ICE, .42); }
  if (dive > .55) area(0, 0, PW, PH, (x, y) => (dive - .55) / .35 > bay(x, y) ? tone(RICE, .72 + .1 * sin(x * .07 + y * .05), x, y) : 0);
}

// ---- 3. inside the mortar ----
const STAR = word(2, 2), LOCK = word(3, 2), TIGHT = word(3, 5), T4 = line(4).start - .12, INN = ramp('1c1440 2f2262 4c3286 7a4aa0'), GX = 3, GY = 4;
const track = (() => { const p = []; for (let r = 0; r <= GY; r++) for (let i = 0; i <= 12; i++) { const k = i / 12; p.push([(r & 1 ? 1 - k : k) * 138 - 69, (r - GY / 2) * 37]); } return p; })();
function inside(t) {
  const q = Q(t), a = t - T3, inn = back(prog(q, STAR - .16, STAR + .12)), lock = q - LOCK, sq = back(prog(q, TIGHT - .06, TIGHT + .12)), thud = q > TIGHT ? Math.exp(-(q - TIGHT) * 8) : 0;
  const cy = 118 + (thud > .1 ? round(sin(t * 95) * thud * 5) : 0), zoom = 1 + .05 * a;
  grad(-60, 330, INN); for (let i = 0; i < 26; i++) { const z = .3 + hash(i, 1), x = (hash(i, 2) * 220 + a * 26 * z) % 220 - 20, y = (hash(i, 3) * 340 + 400 - a * 20 * z) % 340 - 10; ball(x, y, 9 * z, 9 * z, INN, .1); }
  glow(90, cy, 125, INN[3], .5); if (sq > .5) glow(90, cy, 118, GOLD[1], .42);
  const cell = i => { const gx = i % GX - 1, gy = floor(i / GX) - 1.5, m = easeIO(clamp((lock - i * .035) / .34)), s = lerp(1.1, .97, sq); return [90 + lerp((gx * 53 + sin(t * 1.7 + i * 2) * 8) * zoom, gx * 46 * s, m), cy + lerp((gy * 43 + 15 + cos(t * 1.4 + i * 3) * 6) * zoom, gy * 37 * s, m), (1 - m) * sin(t * 2.2 + i * 1.7) * .4, m]; };
  const beads = 58, bead = i => { const u = clamp((lock * 2.5 - .1) - i * .004), k = easeIO(u), f = (track.length - 1) * (1 - i / (beads - 1)), j = min(track.length - 2, floor(f)), e = f - j, s = lerp(1.1, .97, sq), hx = track[j][0] + (track[j + 1][0] - track[j][0]) * e, hy = track[j][1] + (track[j + 1][1] - track[j][1]) * e, wx = lerp(-60, 118, inn) - i * 7.4 + 0, wy = 118 + sin(i * .34 - t * 7) * lerp(4, 17, min(1, i / 9)); return [lerp(wx, 90 + hx * s, k), lerp(wy, cy + hy * s, k)]; };
  const cube = i => { const [x, y, r, m] = cell(i), h = 14.5, c = cos(r), s = sin(r), T = (u, v) => [x + u * c - v * s, y + u * s + v * c]; group(() => { poly([T(-h, -h), T(h, -h), T(h, h), T(-h, h)], (px, py) => tone(ICE, .62 - (px - x) * .014 - (py - y) * .018, px, py)); poly([T(-h, -h), T(h, -h), T(h - 4, -h + 4), T(-h + 4, -h + 4)], WHITE); poly([T(-h, h), T(h, h), T(h - 4, h - 4), T(-h + 4, h - 4)], ICE[1]); }, ICE[0]); const [e0, f0] = T(-5, 0), [e1, f1] = T(5, 0), [mx, my] = T(0, 6); if (sq > .5) { for (const [e, f] of [[e0, f0], [e1, f1]]) { P(e - 1, f, INK); P(e, f - 1, INK); P(e + 1, f, INK); } R(mx - 2, my - 1, 5, 1, INK); R(mx - 1, my, 3, 1, RED[2]); } else { R(e0 - 1, f0 - 2, 2, 3, INK); R(e1 - 1, f1 - 2, 2, 3, INK); flat(mx, my + .5, 1.8, 2, INK); } };
  if (inn > 0) group(() => { for (let i = beads - 1; i > 0; i--) { const [x, y] = bead(i); ball(x, y, 4.8, 4.8, GOLD, .1); } }, GOLD[0]);
  for (let i = 0; i < GX * GY; i++) cube(i);
  if (inn > 0) {                                                      // the starch hero: a string of sugar beads with a face
    const w = clamp(lock * 3), [hx, hy] = bead(0), X = lerp(hx, 90, w * .0), r = lerp(23, 15, easeIO(w)), S = r / 23; group(() => { ball(X, hy, r, r, GOLD, .12); });
    for (const m of [-1, 1]) { flat(X + m * 8 * S, hy - 2, 3 * S, 4.6 * S, INK); R(X + m * 8 * S - 1, hy - 5 * S, 2, 2, WHITE); flat(X + m * 14 * S, hy + 6 * S, 4 * S, 2.4 * S, GOLD[1]); if (w < 1) cap(X + m * 4 * S, hy - 13 * S, X + m * 12 * S, hy - 11 * S, 1, GOLD[0]); }
    area(X - 8 * S, hy + 4 * S, X + 8 * S, hy + 13 * S, (i, j) => { const u = (i + .5 - X) / (7 * S), v = (j - hy - 4 * S) / (8 * S); return u * u + v * v < 1 && v >= 0 ? v < .4 ? WHITE : RED[1] : 0; });
  }
  const lb = back(prog(q, STAR, STAR + .2)) * (1 - io(q, LOCK + .1, LOCK + .3)); if (lb > .02) { const y = round(lerp(-30, 32, lb)), w = width('STARCH') * 2; group(() => { R(90 - w / 2 - 7, y, w + 14, 25, RED[2]); R(90 - w / 2 - 7, y, w + 14, 2, RED[3]); R(90 - w / 2 - 7, y + 23, w + 14, 2, RED[1]); }); text('STARCH', 91 - w / 2, y + 6, RED[0], 2); text('STARCH', 90 - w / 2, y + 5, GOLD[3], 2); }
  const qm = back(prog(q, line(2).words[1].s, line(2).words[1].s + .2)) * (1 - prog(q, STAR - .12, STAR + .02)); if (qm > .02) { const k = 9, h = round(qm * 1) ? k : 5; group(() => text('?', 90 - 3 * h, cy - 4 * h, GOLD[2], h)); }
  if (thud > .12) for (let i = 0; i < 26; i++) { const an = i * .72, d = 84 + (q - TIGHT) * 190 * (.6 + hash(i, 4)), X = 90 + cos(an) * d, Y = cy + sin(an) * d * 1.1; R(X, Y, 2, 2, GOLD[3]); P(X + 3, Y, GOLD[2]); P(X - 2, Y, GOLD[2]); }
  if (a < .3) area(0, 0, PW, PH, (x, y) => hypot(x - 90, y - 126) / 210 > a / .3 - bay(x, y) * .15 ? tone(RICE, .72 + .1 * sin(x * .07 + y * .05), x, y) : 0);
  const cl = prog(t, T4 - .3, T4) ** 1.6; if (cl > 0) { const gap = lerp(170, 9, cl); for (const m of [-1, 1]) { const e = 126 + m * gap; area(0, m < 0 ? 0 : e, PW, m < 0 ? e : PH, (x, y) => { const v = abs(y - e); return tone(SY, .56 + (m > 0 && v < 9 ? .3 : 0) - (m < 0 && v < 9 ? .3 : 0) + (hash(x >> 2, y >> 1) - .5) * .22, x, y); }); } }       // two stones close on it: we were inside a seam
}

// ---- 4. today: lunch ----
const LUN = word(4, 3), HOLD = word(4, 6), WALL = word(4, 9);
function today(t) {
  const q = Q(t), a = t - T4, o = easeIO(prog(a, 0, .85)), z = io(t, HOLD + .02, WALL + .55), tap = q > LUN + .5 && q < WALL + .3;
  C = { D: lerp(lerp(.16, .92, o), 4.5, z), x: lerp(lerp(4, 2, o), 34 + (t - T4) * 9, z), y: lerp(lerp(21, -47, o), -268, z) };
  grad(-30, 190, DAY); { const s = lerp(60, 52, z); glow(150, s - 14, 34, DAY[4], .6); flat(150, s - 14, 11, 11, col('fff6c8')); }
  cloud(40 + t * 1.5, 46, 1, ramp('9cc6e0 cfe6f0 ffffff ffffff')); cloud(128 + t * 1.2, 78, .6, ramp('9cc6e0 cfe6f0 ffffff ffffff')); ridges(LY, SY, t, true); if (z > .1) birds(t - 9, 40, 70, SY[0]);
  if (z > .02) { walker(-340, t - 11, 22, STRAW, 'pack'); walker(230, t - 11, 18, BLUE, 'pack', -1); walker(330, t - 11, 18, RED, 'pack', -1); walker(-540, t - 11, 22, GREEN, 'pack'); }
  const real = q > LUN + .04, chew = q < LUN, jolt = real ? Math.exp(-(q - LUN) * 9) * sin(q * 60) * 3 : 0, [hx, hy, k] = pj(0, -84 - (real ? 6 * Math.exp(-(q - LUN) * 7) : 0) + jolt * .4 + sin(q * 3) * .8);
  const bw = q > HOLD - .1 ? -22 + 9 * max(0, sin((q - HOLD + .1) * 15)) * (q < WALL + .3 ? 1 : 0) : -34;
  person({ x: hx, y: hy, s: k, skin: TAN, cloth: STRAW, hat: 'cap', pack: true, look: chew ? [1, 3] : q < LUN + .3 ? [0, 5] : q < HOLD + .1 ? [0, 0] : [-2, 4], wide: real && q < HOLD + .1, happy: q > HOLD + .1, mouth: chew ? 'chew' : q < HOLD + .1 ? 'o' : 'grin', mo: 7, up: real ? 7 : 2, brow: real && q < HOLD ? .8 : 0, t: q });
  nearWall(SY, RICE);
  for (let i = 0; i < 7; i++) { const [mx, my, mk] = pj(-150 + i * 47 + hash(i, 1) * 20, 1 + (i % 3) * 21); for (let j = 0; j < 6; j++) ball(mx + (hash(i, j) - .5) * 24 * mk, my + (hash(j, i) - .3) * 5 * mk, 4 * mk, 2.6 * mk, GREEN, .1); }        // moss
  const [bx, by] = pj(-23, bw); group(() => { area(bx - 17 * k, by, bx + 17 * k, by + 17 * k, (i, j) => { const u = (i + .5 - bx) / (17 * k), v = (j - by) / (17 * k); return u * u + v * v < 1 ? tone(v > .2 && v < .36 ? RED : ICE, .8 - u * .3 - v * .4, i, j) : 0; }); for (let i = 0; i < 6; i++) ball(bx + (i - 2.5) * 5 * k, by - (i % 2 ? 4 : 1.5) * k, 5 * k, 4.4 * k, RICE, .3); });
  const e = chew ? .5 + .5 * sin(q * 13) : 0, [cx, cy] = pj(lerp(20, 13, e), lerp(-44, -60, e)); if (k > .4) { group(() => { cap(cx, cy, cx - 15 * k, cy - 7 * k, .9, RED[1]); cap(cx, cy + 3 * k, cx - 15 * k, cy - 3 * k, .9, RED[0]); }, 0); if (chew || q < HOLD) ball(cx - 14 * k, cy - 6 * k, 4 * k, 3.4 * k, RICE, .3); }
  { const [s0, s1] = pj(-22, -50), [r0, r1] = pj(22, -50); arm(s0, s1, bx - 14 * k, by + 9 * k, k, STRAW, TAN, -8); arm(r0, r1, cx + 3 * k, cy + 3 * k, k, STRAW, TAN, 11); }
  if (q > HOLD - .1 && q < WALL + .3 && sin((q - HOLD + .1) * 15) > .7) { const [x, y, kk] = pj(-23, 0); for (const m of [-1, 0, 1]) cap(x + m * 20 * kk, y - 6 * kk - (m ? 0 : 0), x + m * 27 * kk, y - 11 * kk, .8, WHITE); }
  pine(true, t);
}

// ---- captions: a game text box, three words at most, never wider than 690 px on the real screen ----
let CAPS;
function captions() {
  const o = []; for (const l of DATA.lines) { let g = []; const f = () => { if (g.length) o.push({ w: g, s: g[0].s }); g = []; }; for (const w of l.words) { if (g.length && (g.length >= 3 || width([...g, w].map(x => x.w).join(' ')) > 100)) f(); g.push(w); if (/[.,?]$/.test(w.w)) f(); } f(); }
  o.forEach((g, i) => { g.e = i + 1 < o.length ? min(o[i + 1].s, g.w.at(-1).e + .5) : DATA.duration; }); o[0].s = 0; return o;
}
function talk(t) {
  const g = CAPS.find(g => t >= g.s - .03 && t < g.e - .03); if (!g) return; const s = g.w.map(w => w.w).join(' '), w = width(s), x0 = round(90 - w / 2), y = 232;
  R(x0 - 8, y - 5, w + 16, 19, INK); R(x0 - 9, y - 4, w + 18, 17, INK); R(x0 - 7, y - 4, w + 14, 17, WHITE); R(x0 - 8, y - 3, w + 16, 15, WHITE);
  area(x0 - 7, y - 3, x0 + w + 7, y + 12, (i, j) => tone(ramp('17204c 24377c 3558a8'), .75 - (j - y + 3) / 19, i, j));
  let x = x0; g.w.forEach((v, i) => { const on = t >= v.s - .03 && (i + 1 === g.w.length || t < g.w[i + 1].s - .03); text(v.w, x + 1, y + 1, INK); text(v.w, x, y, on ? GOLD[2] : WHITE); x += width(v.w) + 5; });
}
export default {
  setup() { init(); CAPS = captions(); },
  draw(ctx, t) { if (t < T2) dawn(t); else if (t < T3) pot(t); else if (t < T4) inside(t); else today(t); steam((t - T2 + .3) / .72, ramp('7a5a86 b48a9c ecd0bc fff4dc')); talk(t); show(ctx); },
};
