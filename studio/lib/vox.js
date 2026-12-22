// SECOND STYLE "Explainer Collage" (the owner calls it Vox style): printed cut-outs, torn paper, highlighter and red pen on a pale map or desk.
// Our own drawings only: never use Vox's logo, name, footage, graphics or wording. Cut-outs can be built from people and animals in style.js, so both styles share one cast.
import { W, H, clamp, lerp, prog, easeOut, easeIO, rng, at, captions as cap } from './kit.js';
import { drawMap } from './atlas.js';
export const INK = '#1c1b1a', PAPER = '#f6f3ea', CARD = '#fffdf6', YELLOW = '#ffe14a', RED = '#e0402b', GREY = '#77716a';
export const SERIF = s => `700 ${s}px "Liberation Serif", "DejaVu Serif", serif`, SANS = s => `900 ${s}px Inter`;
export const MAP = { sea: '#d9d6cf', land: PAPER, edge: '#b5b0a5', ink: INK };      // use a soft tint per video: sea '#cfd9dc', '#e2d3c4', '#d3dccb'...
export const CAPTION = { font: '800 70px Inter', size: 70, y: 1475, color: '#ffffff', active: YELLOW, box: '#1c1b1a', radius: 0, boxShadow: '#00000055' };
export const captions = (c, t, gs) => cap(c, t, gs, CAPTION);
export const hold = (t, fps = 12) => Math.floor(t * fps) / fps;      // paper stop-motion: pass hold(t) to walk cycles and wobbles, keep camera moves smooth
export function desk(c, col = PAPER, grid = 60) { c.fillStyle = col; c.fillRect(0, 0, W, H); lines(c, grid); }
export function lines(c, grid = 60) { c.strokeStyle = '#0000000d'; c.lineWidth = 2; c.beginPath(); for (let i = 0; i * grid < H; i++) { c.moveTo(0, i * grid); c.lineTo(W, i * grid); if (i * grid < W) { c.moveTo(i * grid, 0); c.lineTo(i * grid, H); } } c.stroke(); }
export function paperMap(c, pr, zoom, o = {}) { drawMap(c, pr, { ...MAP, ...o.look }, { zoom, borders: false, ...o }); lines(c); }
const mk = (w, h) => { const o = document.createElement('canvas'); o.width = w; o.height = h; return o; }, cache = new Map();
// Printed cut-out, drawn once per key: draw(ctx) fills a w x h canvas (leave 20 px free at the sides). For a walk, use about 8 poses with the pose in the key.
// colour: 0 = grey print, 1 = full colour. tint: one ink colour over grey. dots: print dots on or off
export function clip(key, w, h, draw, { edge = 13, colour = 0, tint, dots = true } = {}) {
  if (cache.has(key)) return cache.get(key);
  const raw = mk(w, h), rg = raw.getContext('2d', { willReadFrequently: true }); draw(rg);
  const im = rg.getImageData(0, 0, w, h); for (let i = 3; i < im.data.length; i += 4) if (im.data[i] < 190) im.data[i] = 0; rg.putImageData(im, 0, 0);      // drop soft shadows, so scissors follow the shape
  const a = mk(w, h), g = a.getContext('2d'); g.filter = `grayscale(${1 - colour}) contrast(1.25)`; g.drawImage(raw, 0, 0); g.filter = 'none';
  if (tint) { g.globalCompositeOperation = 'multiply'; g.fillStyle = tint; g.fillRect(0, 0, w, h); g.globalCompositeOperation = 'destination-in'; g.drawImage(raw, 0, 0); }
  if (dots) { g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(0,0,0,.17)'; g.beginPath(); for (let j = 0; j * 7 < h; j++) for (let i = 0; i * 8 < w; i++) { const x = i * 8 + (j % 2) * 4; g.moveTo(x + 2, j * 7); g.arc(x, j * 7, 2, 0, 7); } g.fill(); }
  const s = mk(w, h), q = s.getContext('2d'); q.drawImage(raw, 0, 0); q.globalCompositeOperation = 'source-in'; q.fillStyle = '#fff'; q.fillRect(0, 0, w, h);
  const o = mk(w, h), p = o.getContext('2d'); for (let i = 0; i < 28; i++) p.drawImage(s, Math.cos(i * .2244) * edge, Math.sin(i * .2244) * edge); p.drawImage(a, 0, 0); cache.set(key, o); return o;
}
// Slap a cut-out on the page, centred on x,y. k 0..1 = arriving
export function paste(c, img, x, y, k = 1, { s = 1, rot = 0, flip = false } = {}) { if (k <= 0) return; const e = easeOut(clamp(k, 0, 1)); c.save(); c.globalAlpha = clamp(k * 5, 0, 1); c.translate(x, y - (1 - e) * 90); c.rotate(rot + (1 - e) * .16); c.scale(s * (1 + (1 - e) * .22) * (flip ? -1 : 1), s * (1 + (1 - e) * .22)); c.shadowColor = '#0007'; c.shadowBlur = 16 + (1 - e) * 40; c.shadowOffsetX = 7 + (1 - e) * 20; c.shadowOffsetY = 12 + (1 - e) * 40; c.drawImage(img, -img.width / 2, -img.height / 2); c.restore(); }
// Torn card. body(c) draws inside it from its top-left corner
export function card(c, x, y, w, h, k, body, { rot = -.018, seed = 3, col = CARD, tape = true } = {}) { if (k <= 0) return; const e = easeOut(clamp(k, 0, 1)), r = rng(seed); c.save(); c.globalAlpha = clamp(k * 5, 0, 1); c.translate(x, y - (1 - e) * 220); c.rotate(rot - (1 - e) * .06); c.save(); c.shadowColor = '#0005'; c.shadowBlur = 24; c.shadowOffsetY = 10; c.fillStyle = col; c.beginPath(); c.moveTo(0, 0); c.lineTo(w, 0); c.lineTo(w, h); for (let q = w; q > 0; q -= 22) c.lineTo(q, h + 2 + r() * 20); c.lineTo(0, h); c.closePath(); c.fill(); c.restore(); c.textAlign = 'left'; body(c); if (tape) { c.fillStyle = '#ffe14ab8'; c.fillRect(w * .42, -26, 170, 50); } c.restore(); }
// Text with a highlighter swipe behind it (k 0..1). Left aligned at the baseline
export function marked(c, txt, x, y, size, k = 0, { col = YELLOW, ink = INK, font = SERIF } = {}) { c.font = font(size); c.textAlign = 'left'; const w = (c.measureText(txt).width + 20) * easeIO(clamp(k, 0, 1)); if (k > 0) { c.save(); c.globalCompositeOperation = 'multiply'; c.fillStyle = col; c.beginPath(); c.moveTo(x - 12, y - size * .8); c.lineTo(x - 8 + w, y - size * .88); c.lineTo(x + w, y + size * .2); c.lineTo(x - 18, y + size * .26); c.fill(); c.restore(); } c.fillStyle = ink; c.fillText(txt, x, y); }
// Red pen: smooth line through points that draws itself. head = arrow tip
export function pen(c, pts, k = 1, { w = 11, col = RED, head = true } = {}) { if (k <= 0) return; const P = i => pts[clamp(i, 0, pts.length - 1)], o = [], n = 24; for (let i = 0; i < pts.length - 1; i++) for (let j = 0; j < n; j++) { const u = j / n, f = d => .5 * (2 * P(i)[d] + (P(i + 1)[d] - P(i - 1)[d]) * u + (2 * P(i - 1)[d] - 5 * P(i)[d] + 4 * P(i + 1)[d] - P(i + 2)[d]) * u * u + (3 * P(i)[d] - P(i - 1)[d] - 3 * P(i + 1)[d] + P(i + 2)[d]) * u ** 3); o.push([f(0), f(1)]); } o.push(pts.at(-1)); const m = Math.max(2, Math.ceil(o.length * easeIO(clamp(k, 0, 1)))); c.save(); c.strokeStyle = col; c.lineWidth = w; c.lineCap = c.lineJoin = 'round'; c.beginPath(); o.slice(0, m).forEach(q => c.lineTo(...q)); c.stroke(); if (head && k > .85) { const [x, y] = o[m - 1], b = o[Math.max(0, m - 7)], a = Math.atan2(y - b[1], x - b[0]), l = 62 * prog(k, .85, 1); c.beginPath(); c.moveTo(x - Math.cos(a - .6) * l, y - Math.sin(a - .6) * l); c.lineTo(x, y); c.lineTo(x - Math.cos(a + .6) * l, y - Math.sin(a + .6) * l); c.stroke(); } c.restore(); return o[m - 1]; }
export const ring = (c, x, y, rx, ry, k, o) => pen(c, [...Array(12)].map((_, i) => { const a = -2 + i * .62; return [x + Math.cos(a) * rx * (1 + i * .008), y + Math.sin(a) * ry * (1 - i * .006)]; }), k, { head: false, ...o });
export const note = (c, txt, x, y, k = 1, { size = 50, rot = -.05, col = RED } = {}) => { if (k > 0) at(c, x, y, lerp(1.4, 1, easeOut(clamp(k, 0, 1))), rot, c => { c.globalAlpha = clamp(k * 4, 0, 1); c.textAlign = 'center'; c.font = SANS(size); c.lineJoin = 'round'; c.lineWidth = 14; c.strokeStyle = PAPER; c.strokeText(txt, 0, 0); c.fillStyle = col; c.fillText(txt, 0, 0); }); };
