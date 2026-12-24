// DEPTH: the illusion of 3D for flat paper art. Pieces stay flat; the CAMERA and their DISTANCE make the depth. How and when: .claude/skills/depth-3d/SKILL.md
//  1 layer()      whole drawings at a distance: slide, grow and blur by how far away they are          (every scene)
//  2 tilt/slab()  a flat picture turned in space, and cut-outs with real thickness                    (maps, cards, phones, posters)
//  3 world        true positions x right, y up, z away; one camera; roads, ground, crowds, solid boxes (hero shots)
import { W, H, clamp, lerp, rng } from './kit.js';
import { shade } from './style.js';
export const canvas = (w = W, h = H) => { const o = document.createElement('canvas'); o.width = w; o.height = h; return o; };
export const mix = (p, q, u) => '#' + [1, 3, 5].map(i => Math.round(lerp(parseInt(p.slice(i, i + 2), 16), parseInt(q.slice(i, i + 2), 16), clamp(u))).toString(16).padStart(2, '0')).join('');
let B; // one shared sheet: draw first, then blur once (a filter on every brush stroke is very slow)
export function blur(c, px, f) { if (px < .8) return f(c); B ||= canvas(); const o = B.getContext('2d'); o.setTransform(1, 0, 0, 1, 0, 0); o.globalAlpha = 1; o.clearRect(0, 0, W, H); o.save(); o.setTransform(c.getTransform()); f(o); o.restore(); c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.filter = `blur(${px.toFixed(1)}px)`; c.drawImage(B, 0, 0); c.restore(); }

// ---------- 1. layers ----------
// Draw in normal screen coordinates; z says how far behind (+) or in front (-) of the subject the piece is. Subject = 0, wall 900, sky 4000+, foreground -450.
const R = 1000; let v = { x: 0, y: 0, z: 0, px: 540, py: 800, dof: 1 };
export const view = o => { v = { x: 0, y: 0, z: 0, px: 540, py: 800, dof: 1, ...o }; };            // x,y: camera shift in px; z: push in (+)
export const place = z => { const d = Math.max(80, R + z - v.z), s = (R + z) / d; return { s, dx: -v.x * R / d, dy: -v.y * R / d }; };
export const at3 = (x, y, z = 0) => { const p = place(z); return [v.px + (x - v.px) * p.s + p.dx, v.py + (y - v.py) * p.s + p.dy, p.s]; };
export function layer(c, z, f, { over = 1, soft } = {}) { const p = place(z), s = p.s * over, b = soft ?? (z > 0 ? Math.min(5, z / 520) : Math.min(11, -z / 60)) * v.dof; c.save(); c.translate(v.px + p.dx, v.py + p.dy); c.scale(s, s); c.translate(-v.px, -v.py); blur(c, b, f); c.restore(); }
export const sway = (t, k = 1) => [Math.sin(t * .9) * 7 * k + Math.sin(t * 2.3 + 1) * 2.5 * k, Math.sin(t * 1.3 + 2) * 5 * k];   // a hand-held breath

// ---------- 2. pictures turned in space ----------
// img is a canvas. yaw turns left/right, OR pitch lays it back (one at a time). lift raises it off its own surface. Returns (u, v, lift) in picture px -> [x, y, scale] on screen.
export function tiltMap({ x = 540, y = 800, w, h, yaw = 0, pitch = 0, f = 1500, s = 1 }) { return (u, q, lift = 0) => { const X = (u - w / 2) * s, Y = (q - h / 2) * s; if (pitch) { const d = -Y * Math.sin(pitch) - lift * Math.cos(pitch), k = f / (f + d); return [x + X * k, y + (Y * Math.cos(pitch) - lift * Math.sin(pitch)) * k, k * s]; } const d = X * Math.sin(yaw) - lift * Math.cos(yaw), k = f / (f + d); return [x + (X * Math.cos(yaw) + lift * Math.sin(yaw)) * k, y + Y * k, k * s]; }; }
export function tilt(c, img, o = {}) { const w = o.w || img.width, h = o.h || img.height, P = tiltMap({ ...o, w, h }), L = o.lift || 0, st = o.step || 6; if (!o.pitch && !o.yaw) { const a = P(0, 0, L), b = P(w, h, L); c.drawImage(img, a[0], a[1], b[0] - a[0], b[1] - a[1]); return P; }
  if (o.pitch) for (let q = 0; q < h; q += st) { const n = Math.min(st, h - q), a = P(0, q, L), b = P(w, q + n, L), y1 = b[1] + .8; c.drawImage(img, 0, q, w, n, a[0], a[1], (w * (a[2] + b[2])) / 2, y1 - a[1]); }
  else for (let u = 0; u < w; u += st) { const n = Math.min(st, w - u), a = P(u, 0, L), b = P(u + n, h, L), k = (a[2] + b[2]) / 2, m = P(u + n / 2, 0, L)[1]; c.drawImage(img, u, 0, n, h, a[0], m, b[0] - a[0] + .8, h * k); } return P; }
export const tint = (img, col, o = canvas(img.width, img.height)) => { const g = o.getContext('2d'); g.globalCompositeOperation = 'copy'; g.drawImage(img, 0, 0); g.globalCompositeOperation = 'source-in'; g.fillStyle = col; g.fillRect(0, 0, o.width, o.height); return o; };
// a cut-out with thickness. top = picture; side = colour of its edge; tall = height in px; from = where it starts (0 = on the surface)
// The turned picture is drawn once, then stacked whole: hundreds of strips per layer would be far too slow.
const SD = {}; const sheetOf = k => { const o = SD[k] ||= canvas(), g = o.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); return [o, g]; };
export function slab(c, top, side, tall, o = {}) { const from = o.from || 0, n = Math.max(2, Math.min(16, Math.ceil(tall / 3))), w = o.w || top.width, h = o.h || top.height, P = tiltMap({ ...o, w, h }), [flat, g] = sheetOf('flat'), [sd] = sheetOf('side'); tilt(g, top, { ...o, lift: from + tall }); tint(flat, side, sd); const ref = P(w / 2, h / 2, from + tall), put = (img, lift, dx = 0, dy = 0) => { const q = P(w / 2, h / 2, lift), k = q[2] / ref[2]; c.drawImage(img, q[0] - ref[0] * k + dx, q[1] - ref[1] * k + dy, W * k, H * k); };
  if (o.shadow !== 0) { const [sh] = sheetOf('shadow'); tint(flat, '#000', sh); c.save(); c.globalAlpha = o.shadow || .3; c.filter = `blur(${(8 + from * .16).toFixed(1)}px)`; put(sh, 0, 12 + from * .35, 16 + from * .5); c.restore(); } for (let i = 0; i < n; i++) put(sd, from + tall * i / n); c.drawImage(flat, 0, 0); return P; }
// quick thickness for any drawing that faces us: side(c) is stacked along (dx, dy), then top(c)
export const extrude = (c, dx, dy, side, top) => { const n = Math.ceil(Math.hypot(dx, dy) / 3); for (let i = n; i > 0; i--) { c.save(); c.translate(dx * i / n, dy * i / n); side(c); c.restore(); } top(c); };

// ---------- 3. a world with one camera ----------
export const F = 1120; let C = { x: 0, y: 0, z: -1500, ox: 540, oy: 800 };
export const setCam = (x, y, z, [tx, ty, tz], sx = 540, sy = 800) => { const td = tz - z; return C = { x, y, z, ox: sx - F * (tx - x) / td, oy: sy + F * (ty - y) / td }; };   // keeps the target at (sx, sy) while the camera moves
export const cam = () => C;
export const pj = p => { const d = Math.max(30, p[2] - C.z); return [C.ox + F * (p[0] - C.x) / d, C.oy - F * (p[1] - C.y) / d, F / d]; };
export const poly = (c, pts, fill, stroke = fill, lw = 1.5) => { c.beginPath(); pts.forEach(p => { const q = pj(p); c.lineTo(q[0], q[1]); }); c.closePath(); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw; c.stroke(); } };
export const LIGHT = (() => { const q = [.55, .75, -.42], n = Math.hypot(...q); return q.map(a => a / n); })();
export const norm = (a, b, d) => { const p = [0, 1, 2].map(i => b[i] - a[i]), q = [0, 1, 2].map(i => d[i] - a[i]), n = [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]], m = Math.hypot(...n) || 1; return n.map(x => x / m); };
export const lit = (n, two) => { const d = n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2]; return two ? Math.abs(d) : d; };
export class Stage { constructor() { this.q = []; } add(z, f) { this.q.push([z, f]); } draw(c) { this.q.sort((a, b) => b[0] - a[0]).forEach(q => q[1](c)); } }   // far things first
export const near = d => d < 470 ? (470 - d) / 42 : 0;                                                      // blur for things right by the lens
// a flat drawing standing at a world point: f(c) draws around its feet at scale 1
export const stand = (st, p, f, { s = 1, soft = true } = {}) => st.add(p[2], c => { const d = p[2] - C.z; if (d < 120) return; const q = pj(p); if (q[0] < -900 || q[0] > W + 900) return; blur(c, soft ? near(d) : 0, c => { c.save(); c.translate(q[0], q[1]); c.scale(q[2] * s, q[2] * s); f(c); c.restore(); }); });
// ground made of many paper edges, near to far. hAt(x, z) = height; col(z) = colour
export function ground(st, hAt, col, { far = 1900, sheet, near: nr = 90 } = {}) { for (let z = far; z > C.z + nr; z -= z > C.z + 1900 ? 130 : 62) { const zz = z; st.add(zz, c => { const d = zz - C.z, xa = C.x + (-80 - C.ox) * d / F, xb = C.x + (W + 80 - C.ox) * d / F; sheet(c, c => { c.moveTo(-80, H + 80); for (let i = 0; i <= 46; i++) { const x = lerp(xa, xb, i / 46), q = pj([x, hAt(x, zz), zz]); c.lineTo(q[0], q[1]); } c.lineTo(W + 80, H + 80); c.closePath(); }, col(zz), { y0: 700, y1: 1700, sh: 3, edge: .03, grad: .1 }); }); } }
export const rope = (c, pts, wd, col = '#e3bd7c', dark = '#5b3a20') => { const q = pts.map(pj); for (const [cl, k] of [[dark, 1.6], [col, 1]]) for (let i = 1; i < q.length; i++) { c.strokeStyle = cl; c.lineCap = 'round'; c.lineWidth = Math.min(22, wd * (q[i - 1][2] + q[i][2]) / 2) * k; c.beginPath(); c.moveTo(q[i - 1][0], q[i - 1][1]); c.lineTo(q[i][0], q[i][1]); c.stroke(); } };
// solid box, (x, y, z) = middle of its bottom front edge
export function box(c, x, y, z, w, h, d, col, topCol = shade(col, .16)) { const a = x - w / 2, b = x + w / 2, z1 = z + d; if (C.x < a) poly(c, [[a, y, z], [a, y, z1], [a, y + h, z1], [a, y + h, z]], shade(col, -.32)); if (C.x > b) poly(c, [[b, y, z], [b, y, z1], [b, y + h, z1], [b, y + h, z]], shade(col, -.2)); if (C.y > y + h) poly(c, [[a, y + h, z], [b, y + h, z], [b, y + h, z1], [a, y + h, z1]], topCol); poly(c, [[a, y, z], [b, y, z], [b, y + h, z], [a, y + h, z]], col); }
// floating specks at every distance: the cheapest strong depth cue
export function motes(st, t, n, { x = [-1300, 1300], y = [0, 1000], z = [-1200, 900], col = '#ffe2ae', wind = 50, size = 1, seed = 5 } = {}) { const r = rng(seed); for (let i = 0; i < n; i++) { const X = lerp(...x, r()), Y = lerp(...y, r()), Z = lerp(...z, r()), ph = r() * 6.3, q = r(); if (Z - C.z < 140) continue; st.add(Z, c => { const p = pj([X + Math.sin(t + ph) * 40 + t * wind, Y + Math.sin(t * 1.3 + ph) * 30, Z]), b = clamp((700 - Z + C.z) / 500); c.globalAlpha = lerp(.75, .28, b); c.fillStyle = col; c.beginPath(); c.arc(p[0], p[1], (3 + q * 5) * p[2] * size * (1 + b * 1.4), 0, 7); c.fill(); c.globalAlpha = 1; }); } }
export const vignette = (c, col = '#1a0814', a = 'a0') => { const g = c.createRadialGradient(540, 820, 620, 540, 900, 1350); g.addColorStop(0, col + '00'); g.addColorStop(1, col + a); c.fillStyle = g; c.fillRect(0, 0, W, H); };
