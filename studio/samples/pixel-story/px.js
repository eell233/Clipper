// A tiny pixel-art painter: 180 x 320 real pixels, shown six times bigger. No smoothing, few colours, dithered light.
export const PW = 180, PH = 320, N = PW * PH;
const hex = h => { const n = parseInt(h, 16); return (255 << 24 | (n & 255) << 16 | (n >> 8 & 255) << 8 | n >> 16) >>> 0; };
export const ramp = s => s.split(' ').map(hex);                       // dark -> light
export const INK = hex('1a1226');
const BAY = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => (v + .5) / 16);
export const bay = (x, y) => BAY[(y & 3) * 4 + (x & 3)];
const main = new Uint32Array(N), pool = []; let buf = main;
let cv, cx, img, out;
export function init() { cv = document.createElement('canvas'); cv.width = PW; cv.height = PH; cx = cv.getContext('2d'); img = cx.createImageData(PW, PH); out = new Uint32Array(img.data.buffer); }
export function show(ctx, sx = 0, sy = 0) { out.set(main); cx.putImageData(img, 0, 0); ctx.imageSmoothingEnabled = false; ctx.drawImage(cv, sx * 6, sy * 6, 1080, 1920); }
export const P = (x, y, c) => { x |= 0; y |= 0; if (x >= 0 && y >= 0 && x < PW && y < PH) buf[y * PW + x] = c; };
const rd = Math.round, cl = (v, a, b) => v < a ? a : v > b ? b : v;
export function R(x, y, w, h, c) { const x0 = cl(rd(x), 0, PW), x1 = cl(rd(x + w), 0, PW), y0 = cl(rd(y), 0, PH), y1 = cl(rd(y + h), 0, PH); for (let j = y0; j < y1; j++) buf.fill(c, j * PW + x0, Math.max(j * PW + x0, j * PW + x1)); }
// pick a colour of a ramp by brightness 0..1, dithered between two neighbours
export const tone = (r, v, x, y) => { const f = cl(v, 0, .999) * (r.length - 1), i = f | 0; return r[f - i > .28 + bay(x, y) * .44 ? i + 1 : i]; };
export function area(x0, y0, x1, y1, f) { x0 = cl(Math.floor(x0), 0, PW); x1 = cl(Math.ceil(x1), 0, PW); y0 = cl(Math.floor(y0), 0, PH); y1 = cl(Math.ceil(y1), 0, PH); for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const c = f(x, y); if (c) buf[y * PW + x] = c; } }
export const flat = (x, y, rx, ry, c) => area(x - rx, y - ry, x + rx + 1, y + ry + 1, (i, j) => ((i + .5 - x) / rx) ** 2 + ((j + .5 - y) / ry) ** 2 <= 1 ? c : 0);
export const ball = (x, y, rx, ry, r, lift = 0) => area(x - rx, y - ry, x + rx + 1, y + ry + 1, (i, j) => { const u = (i + .5 - x) / rx, v = (j + .5 - y) / ry, q = u * u + v * v; return q > 1 ? 0 : tone(r, .62 - u * .28 - v * .38 + lift - (q > .8 ? .1 : 0), i, j); });
export const cap = (x0, y0, x1, y1, r, rp, r2 = r) => { const dx = x1 - x0, dy = y1 - y0, l = dx * dx + dy * dy || 1, m = Math.max(r, r2, .5); area(Math.min(x0, x1) - m, Math.min(y0, y1) - m, Math.max(x0, x1) + m + 1, Math.max(y0, y1) + m + 1, (i, j) => { const px = i + .5 - x0, py = j + .5 - y0, k = cl((px * dx + py * dy) / l, 0, 1), ex = px - dx * k, ey = py - dy * k, w = Math.max(.5, r + (r2 - r) * k); return ex * ex + ey * ey > w * w ? 0 : typeof rp === 'number' ? rp : tone(rp, .58 - ex / w * .26 - ey / w * .34, i, j); }); };
export function poly(p, c) { let a = 1e9, b = -1e9, l = 1e9, r = -1e9; for (const [x, y] of p) { a = Math.min(a, y); b = Math.max(b, y); l = Math.min(l, x); r = Math.max(r, x); } area(l, a, r + 1, b + 1, (x, y) => { let s = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const [xi, yi] = p[i], [xj, yj] = p[j]; if (yi > y + .5 !== yj > y + .5 && x + .5 < (xj - xi) * (y + .5 - yi) / (yj - yi) + xi) s = !s; } return s ? typeof c === 'function' ? c(x, y) : c : 0; }); }
export const grad = (y0, y1, r, a = 0, b = PH) => area(0, a, PW, b, (x, y) => tone(r, (y - y0) / (y1 - y0), x, y));
// draw into a separate sheet, then paste it with a one-pixel outline
export function group(f, ink = INK) {
  const g = pool.pop() || new Uint32Array(N), back = buf; g.fill(0); buf = g; f(); buf = back;
  for (let y = 0, i = 0; y < PH; y++) for (let x = 0; x < PW; x++, i++) if (g[i]) back[i] = g[i]; else if (ink && (x && g[i - 1] || x < PW - 1 && g[i + 1] || y && g[i - PW] || y < PH - 1 && g[i + PW])) back[i] = ink;
  pool.push(g);
}
// light: every pixel near (x, y) steps toward a warm colour, in dithered rings
export const glow = (x, y, r, c, k = .5) => area(x - r, y - r, x + r, y + r, (i, j) => { const d = Math.hypot(i - x, j - y) / r; return d < 1 && (1 - d) * k > bay(i, j) ? c : 0; });

const G = {
  a: '......|......|.####.|....##|.#####|##..##|##..##|.#####', b: '##....|##....|#####.|##..##|##..##|##..##|##..##|#####.', c: '.....|.....|.####|##...|##...|##...|##...|.####', d: '....##|....##|.#####|##..##|##..##|##..##|##..##|.#####',
  e: '......|......|.####.|##..##|######|##....|##....|.####.', f: '.###|##..|####|##..|##..|##..|##..|##..', g: '......|......|.#####|##..##|##..##|##..##|.#####|....##|....##|.####.', h: '##....|##....|#####.|##..##|##..##|##..##|##..##|##..##',
  i: '##|..|##|##|##|##|##|##', k: '##....|##....|##..##|##.##.|####..|####..|##.##.|##..##', l: '##|##|##|##|##|##|##|##', m: '........|........|#######.|##.##.##|##.##.##|##.##.##|##.##.##|##.##.##', n: '......|......|#####.|##..##|##..##|##..##|##..##|##..##',
  o: '......|......|.####.|##..##|##..##|##..##|##..##|.####.', p: '......|......|#####.|##..##|##..##|##..##|##..##|#####.|##....|##....', r: '.....|.....|##.##|####.|##...|##...|##...|##...', s: '.....|.....|.####|##...|####.|.####|...##|####.', t: '.##.|.##.|####|.##.|.##.|.##.|.##.|..##',
  u: '......|......|##..##|##..##|##..##|##..##|##..##|.#####', w: '........|........|##.##.##|##.##.##|##.##.##|##.##.##|########|.##..##.', y: '......|......|##..##|##..##|##..##|##..##|.#####|....##|....##|.####.',
  P: '#####.|##..##|##..##|##..##|#####.|##....|##....|##....', G: '.#####|##....|##....|##.###|##..##|##..##|##..##|.#####', W: '##.##.##|##.##.##|##.##.##|##.##.##|##.##.##|##.##.##|########|.##..##.', M: '##....##|###..###|########|##.##.##|##....##|##....##|##....##|##....##',
  T: '######|..##..|..##..|..##..|..##..|..##..|..##..|..##..', S: '.#####|##....|##....|.####.|....##|....##|....##|#####.', I: '####|.##.|.##.|.##.|.##.|.##.|.##.|####', A: '.####.|##..##|##..##|######|##..##|##..##|##..##|##..##', R: '#####.|##..##|##..##|#####.|####..|##.##.|##..##|##..##', C: '.#####|##....|##....|##....|##....|##....|##....|.#####', H: '##..##|##..##|##..##|######|##..##|##..##|##..##|##..##',
  '.': '..|..|..|..|..|..|##|##', ',': '..|..|..|..|..|..|##|##|.#', '?': '.####.|##..##|....##|...##.|..##..|..##..|......|..##..',
}; for (const k in G) G[k] = G[k].split('|');
export const width = s => [...s].reduce((a, c) => a + (c === ' ' ? 4 : G[c][0].length + 1), -1);
export function text(s, x, y, c, k = 1) { for (const ch of s) { if (ch === ' ') { x += 4 * k; continue; } G[ch].forEach((row, j) => [...row].forEach((b, i) => b === '#' && R(x + i * k, y + j * k, k, k, c))); x += (G[ch][0].length + 1) * k; } }
