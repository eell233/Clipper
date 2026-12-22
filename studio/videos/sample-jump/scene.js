import { W, H, DATA, clamp, lerp, prog, easeIO, easeOut, back, io, pop, line, word, lineAt, rng, rr, at, groups, captions } from '../../lib/kit.js';
const F = (w, s) => `${w} ${s}px Inter`;
const EARTH = 9.81, V0 = Math.sqrt(2 * EARTH * .5);          // same leg push everywhere
const WORLDS = {
  earth: { n: 'EARTH', g: 9.81, sky: ['#3aa0ff', '#bfe9ff'], gr: '#57c26b', gr2: '#3c9b56', star: 0 },
  moon: { n: 'THE MOON', g: 1.62, sky: ['#0b1030', '#2b3568'], gr: '#c9cbd8', gr2: '#9ea1b5', star: 1 },
  mars: { n: 'MARS', g: 3.71, sky: ['#d9764a', '#ffcf9e'], gr: '#c4512d', gr2: '#96371f', star: 0 },
  jupiter: { n: 'JUPITER', g: 24.79, sky: ['#7a3f2a', '#f0c38c'], gr: '#e2a873', gr2: '#b97345', star: 0 },
};
let gs; const R = rng(4), stars = [...Array(170)].map(() => [R() * W, R() * H, 1 + R() * 2.6, R() * 6]);
const craters = [...Array(16)].map((_, i) => [R() * W, 30 + R() * 420, 30 + R() * 80]);

function sky(c, a, b) { const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, a); g.addColorStop(1, b); c.fillStyle = g; c.fillRect(0, 0, W, H); }
function drawStars(c, t, al = 1) { c.fillStyle = '#fff'; for (const [x, y, r, p] of stars) { c.globalAlpha = al * (.45 + .4 * Math.sin(t * 2 + p)); c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); } c.globalAlpha = 1; }

// Pip: our own little explorer. origin = between the feet, about 200 px tall at s=1
function pip(c, x, y, s, o = {}) {
  const { crouch = 0, air = 0, look = 0, blink = 0, mood = 'happy', tilt = 0, t = 0 } = o;
  c.save(); c.translate(x, y); c.scale(s, s); c.rotate(tilt); c.lineCap = 'round'; c.lineJoin = 'round';
  const by = -112 + crouch * 34, sq = 1 + crouch * .16 - air * .05;
  c.strokeStyle = '#d95f1e'; c.lineWidth = 20;                                      // legs
  for (const k of [-1, 1]) { const kx = k * (30 + crouch * 16 + air * 6), sw = air * Math.sin(t * 5 + k) * 8; c.beginPath(); c.moveTo(k * 24, by + 46); c.quadraticCurveTo(kx, by + 78, k * 27 + sw, -9); c.stroke(); }
  c.fillStyle = '#3b2a5c'; for (const k of [-1, 1]) { const sw = air * Math.sin(t * 5 + k) * 8; rr(c, k * 27 + sw - 21, -19, 45, 20, 10); c.fill(); }
  c.strokeStyle = '#ff8a3a'; c.lineWidth = 18; const arm = lerp(crouch * .7, -1.15, air);                       // arms
  for (const k of [-1, 1]) { c.beginPath(); c.moveTo(k * 56, by); c.quadraticCurveTo(k * 92, by + 6 + arm * 16, k * (94 + air * 8), by + 22 + arm * 62 + Math.sin(t * 6 + k) * 3 * air); c.stroke(); }
  c.save(); c.translate(0, by); c.scale(sq, 2 - sq);                                // body
  const g = c.createRadialGradient(-24, -34, 8, 0, 0, 92); g.addColorStop(0, '#ffc470'); g.addColorStop(.55, '#ff9440'); g.addColorStop(1, '#f0701f');
  c.fillStyle = g; c.beginPath(); c.ellipse(0, 0, 68, 66, 0, 0, 7); c.fill();
  c.fillStyle = '#ffe7c4'; c.beginPath(); c.ellipse(0, 26, 36, 27, 0, 0, 7); c.fill();
  c.strokeStyle = '#3b2a5c'; c.lineWidth = 7; c.beginPath(); c.moveTo(0, -64); c.quadraticCurveTo(4, -86, 14 + Math.sin(t * 7) * 5, -100); c.stroke();
  c.fillStyle = '#ffd84d'; c.beginPath(); c.arc(15 + Math.sin(t * 7) * 5, -106, 12, 0, 7); c.fill();
  for (const k of [-1, 1]) {                                                        // eyes
    c.fillStyle = '#fff'; c.beginPath(); c.ellipse(k * 23, -16, 19, blink ? 2.5 : 22, 0, 0, 7); c.fill();
    if (!blink) { c.fillStyle = '#2b1d47'; c.beginPath(); c.arc(k * 23 + 4 * Math.sin(t * .8), -16 + look * 9, 10.5, 0, 7); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(k * 23 - 3, -21 + look * 9, 4, 0, 7); c.fill(); }
  }
  c.fillStyle = '#ff6b6b'; c.globalAlpha = .45; for (const k of [-1, 1]) { c.beginPath(); c.ellipse(k * 46, 6, 10, 7, 0, 0, 7); c.fill(); } c.globalAlpha = 1;
  c.fillStyle = '#5a1f38'; c.strokeStyle = '#5a1f38'; c.lineWidth = 6; c.beginPath();
  if (mood === 'wow') { c.ellipse(0, 18, 12, 15, 0, 0, 7); c.fill(); } else if (mood === 'flat') { c.moveTo(-14, 20); c.lineTo(14, 20); c.stroke(); } else { c.moveTo(-17, 11); c.quadraticCurveTo(0, 36, 17, 11); c.closePath(); c.fill(); }
  c.restore(); c.restore();
}
const blinkAt = t => (t % 2.7) < .11;

function ground(c, y, w, t) {
  c.fillStyle = w.gr2; c.beginPath(); c.moveTo(0, y - 26); for (let x = 0; x <= W; x += 30) c.lineTo(x, y - 40 + Math.sin(x * .006 + 2) * 26); c.lineTo(W, H); c.lineTo(0, H); c.fill();
  c.fillStyle = w.gr; c.beginPath(); c.moveTo(0, y + 10); for (let x = 0; x <= W; x += 30) c.lineTo(x, y + 8 + Math.sin(x * .004) * 9); c.lineTo(W, H); c.lineTo(0, H); c.fill();
  c.fillStyle = w.gr2;
  if (w.n === 'EARTH') { for (let i = 0; i < 46; i++) { const x = (i * 97) % W, yy = y + 40 + (i * 53) % 420; c.globalAlpha = .6; c.beginPath(); c.moveTo(x - 9, yy); c.lineTo(x - 4, yy - 24); c.lineTo(x, yy); c.lineTo(x + 6, yy - 28); c.lineTo(x + 11, yy); c.fill(); } }
  else for (const [x, yy, r] of craters) { c.globalAlpha = .5; c.beginPath(); c.ellipse(x, y + 40 + yy, r, r * .26, 0, 0, 7); c.fill(); c.globalAlpha = .25; c.fillStyle = '#fff'; c.beginPath(); c.ellipse(x, y + 46 + yy, r * .9, r * .2, 0, 0, Math.PI); c.fill(); c.fillStyle = w.gr2; }
  c.globalAlpha = 1;
}
function backdrop(c, k, t) {
  if (k === 'earth') { c.fillStyle = '#fff'; for (let i = 0; i < 4; i++) { const x = ((i * 330 + t * 22) % (W + 360)) - 180, y = 300 + (i * 173) % 420; c.globalAlpha = .85; for (const [dx, dy, r] of [[0, 0, 56], [62, 12, 44], [-62, 14, 42], [20, -30, 44]]) { c.beginPath(); c.arc(x + dx, y + dy, r, 0, 7); c.fill(); } } c.globalAlpha = 1; at(c, 150, 1130, 1, 0, c => { c.fillStyle = '#8b5a3b'; c.fillRect(-12, 0, 24, 200); c.fillStyle = '#2f8f4e'; for (const [x, y, r] of [[0, -20, 86], [-54, 30, 56], [54, 30, 58]]) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); } }); }
  if (k === 'moon') planet(c, 830, 400, 120, ['#8fd3ff', '#2a74d9'], '#58c274');
  if (k === 'mars') { c.fillStyle = '#b65a38'; c.globalAlpha = .55; c.beginPath(); c.moveTo(0, 1240); c.lineTo(170, 990); c.lineTo(330, 1010); c.lineTo(470, 1240); c.moveTo(590, 1260); c.lineTo(780, 890); c.lineTo(900, 900); c.lineTo(1080, 1210); c.lineTo(1080, 1260); c.fill(); c.globalAlpha = 1; c.fillStyle = '#fff3dc'; c.beginPath(); c.arc(250, 480, 46, 0, 7); c.fill(); }
  if (k === 'jupiter') { const cs = ['#c98655', '#f4d8ac', '#a85a36', '#eebf88', '#c4703f']; for (let i = 0; i < 9; i++) { c.fillStyle = cs[i % 5]; c.globalAlpha = .5; c.beginPath(); const y = 220 + i * 128; c.moveTo(0, y); for (let x = 0; x <= W; x += 27) c.lineTo(x, y + Math.sin(x * .011 + t * (1 + i * .13) + i) * 17); c.lineTo(W, y + 86); for (let x = W; x >= 0; x -= 27) c.lineTo(x, y + 86 + Math.sin(x * .009 - t + i) * 15); c.fill(); } c.globalAlpha = .8; c.fillStyle = '#b5452c'; c.beginPath(); c.ellipse(790, 560, 150, 82, 0, 0, 7); c.fill(); c.fillStyle = '#d8694a'; c.beginPath(); c.ellipse(790, 560, 98, 48, 0, 0, 7); c.fill(); c.globalAlpha = 1; }
}
function planet(c, x, y, r, col, land) {
  c.save(); const g = c.createRadialGradient(x - r * .4, y - r * .4, r * .1, x, y, r); g.addColorStop(0, col[0]); g.addColorStop(1, col[1]); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.clip();
  if (land) { c.fillStyle = land; c.beginPath(); c.ellipse(x - r * .35, y - r * .1, r * .36, r * .5, .4, 0, 7); c.ellipse(x + r * .5, y + r * .35, r * .32, r * .26, 0, 0, 7); c.fill(); }
  else { c.fillStyle = '#8f3219'; c.globalAlpha = .45; for (const [a, b, e] of [[-.3, -.2, .3], [.35, .2, .22], [-.05, .5, .26], [.2, -.5, .14]]) { c.beginPath(); c.ellipse(x + a * r, y + b * r, e * r, e * r * .55, .3, 0, 7); c.fill(); } c.globalAlpha = .9; c.fillStyle = '#fff0e0'; c.beginPath(); c.ellipse(x, y - r, r * .42, r * .13, 0, 0, 7); c.fill(); }
  c.globalAlpha = .28; c.fillStyle = '#000024'; c.beginPath(); c.arc(x + r * .45, y + r * .4, r * 1.25, 0, 7); c.arc(x - r * .28, y - r * .28, r * 1.12, 0, 7, true); c.fill('evenodd'); c.restore();
}
function tag(c, x, y, a, b, k, col) { at(c, x, y, k, 0, c => { c.font = F(900, 74); const w = Math.max(c.measureText(b).width, 200) + 84; c.fillStyle = 'rgba(20,14,45,.82)'; rr(c, -w / 2, -92, w, 184, 38); c.fill(); c.textAlign = 'center'; c.fillStyle = '#ffffffcc'; c.font = F(800, 38); c.fillText(a, 0, -32); c.fillStyle = col || '#ffd84d'; c.font = F(900, 78); c.fillText(b, 0, 52); }); }

// one world, real gravity, real time. take = moment the feet leave the ground
function world(c, t, key, take, tagText, t0) {
  const w = WORLDS[key], gy = 1240, px = 212; sky(c, ...w.sky); if (w.star) drawStars(c, t); backdrop(c, key, t); ground(c, gy, w, t);
  const flight = 2 * V0 / w.g, a = t - take, up = a > 0 && a < flight, h = up ? V0 * a - w.g * a * a / 2 : 0;
  const crouch = a < 0 ? prog(t, take - .28, take - .06) : a > flight ? 1 - prog(a, flight, flight + .28) : 0, max = V0 * V0 / 2 / w.g;
  const hh = h * px, peak = a > flight / 2 ? max : h;
  const rx = 190; c.strokeStyle = c.fillStyle = key === 'earth' || key === 'mars' || key === 'jupiter' ? '#2b1d47' : '#fff';   // ruler, metres
  c.lineWidth = 7; c.beginPath(); c.moveTo(rx, gy); c.lineTo(rx, gy - 3.3 * px); c.stroke(); c.font = F(800, 36); c.textAlign = 'right';
  for (let m = 0; m <= 3; m++) { c.beginPath(); c.moveTo(rx - 24, gy - m * px); c.lineTo(rx + 24, gy - m * px); c.stroke(); c.fillText(m + ' m', rx - 40, gy - m * px + 13); }
  if (peak > .02) { c.strokeStyle = '#ffd84d'; c.lineWidth = 9; c.setLineDash([22, 16]); c.beginPath(); c.moveTo(rx, gy - peak * px); c.lineTo(W - 60, gy - peak * px); c.stroke(); c.setLineDash([]); }
  c.fillStyle = '#00000038'; c.beginPath(); c.ellipse(600, gy + 24, 88 - Math.min(50, hh * .06), 17, 0, 0, 7); c.fill();
  pip(c, 600, gy + 18 - hh, 1.3, { crouch, air: up ? clamp(a * 7) : 0, look: up ? .5 : -.1, blink: blinkAt(t), t, mood: up ? 'wow' : key === 'jupiter' && a > flight ? 'flat' : 'happy' });
  tag(c, 660, 230, w.n, tagText, pop(t, t0));
}
function deimos(c, x, y, r) {
  c.save(); c.translate(x, y); c.beginPath(); for (let i = 0; i <= 60; i++) { const a = i / 60 * Math.PI * 2, k = r * (1 + .05 * Math.sin(a * 3 + 1) + .035 * Math.sin(a * 5) + .03 * Math.cos(a * 2)); c.lineTo(Math.cos(a) * k * 1.08, Math.sin(a) * k * .97); }
  const g = c.createRadialGradient(-r * .35, -r * .6, r * .1, 0, 0, r * 1.15); g.addColorStop(0, '#e8d6c0'); g.addColorStop(.6, '#b49a86'); g.addColorStop(1, '#6d5a5c'); c.fillStyle = g; c.fill(); c.clip();
  for (const [a, b, e] of [[-.45, -.35, .16], [.3, -.5, .11], [.5, .05, .2], [-.1, .2, .24], [-.6, .3, .13], [.1, -.15, .08], [.22, .6, .17], [-.25, -.7, .07], [.62, -.38, .07]]) { c.fillStyle = '#7d6966'; c.globalAlpha = .6; c.beginPath(); c.ellipse(a * r, b * r, e * r, e * r * .72, 0, 0, 7); c.fill(); c.globalAlpha = .35; c.fillStyle = '#fff1dc'; c.beginPath(); c.ellipse(a * r, (b + e * .16) * r, e * r * .92, e * r * .62, 0, .2, 2.9); c.fill(); } c.restore();
}
// Height over time for the Deimos jump, integrated with gravity that weakens with height (R=6.2 km)
const GM = 98525, RD = 6200, DJ = (() => { const o = []; let h = .01, v = V0, s = 0; while (h > 0) { o.push(h); v -= GM / (RD + h) ** 2 * 2; h += v * 2; s += 2; } return o; })();
const dj = p => DJ[Math.min(DJ.length - 1, Math.floor(p * (DJ.length - 1)))], DMIN = DJ.length * 2 / 60;
function readout(c, p, k) { at(c, W / 2, 262, k, 0, c => { c.fillStyle = 'rgba(12,8,34,.84)'; rr(c, -420, -105, 840, 210, 44); c.fill(); c.textAlign = 'center'; c.font = F(800, 36); c.fillStyle = '#ffffffb8'; c.fillText('HEIGHT', -205, -40); c.fillText('TIME', 205, -40); c.font = F(900, 80); c.fillStyle = '#ffd84d'; const h = dj(p); c.fillText(h < 1000 ? Math.round(h) + ' m' : (h / 1000).toFixed(1) + ' km', -205, 54); c.fillStyle = '#7fe7ff'; c.fillText(Math.round(p * DMIN) + ' min', 205, 54); }); }

export default {
  setup({ ctx }) { gs = groups(ctx, F(900, 80), 900, 4); },
  draw(c, t) {
    const S = i => line(i).start - .08, k = lineAt(t);
    if (k === 0) {                                  // hook: already leaving the ground
      sky(c, '#0a0b2a', '#3a2358'); drawStars(c, t); planet(c, 800, 500, 210, ['#f79a63', '#b3401f']);
      const a = easeOut(prog(t, .1, 2.6)), z = lerp(1, .5, a); deimos(c, W / 2, 1290 + 800 * z, 800 * z * 1.03);
      const y = lerp(1272, 740, a); c.strokeStyle = '#ffffff66'; c.lineWidth = 6; c.setLineDash([6, 24]); c.beginPath(); c.moveTo(430, 1270); c.lineTo(430, y + 20); c.stroke(); c.setLineDash([]);
      pip(c, 430, y, lerp(1.75, 1.15, a), { air: prog(t, .1, .35), crouch: 1 - prog(t, .02, .16), mood: 'wow', look: .8, t, tilt: Math.sin(t * 1.4) * .14 });
      at(c, 300, 300, pop(t, .05, .3), -.05, c => { c.fillStyle = '#ffd84d'; rr(c, -210, -80, 420, 160, 40); c.fill(); c.fillStyle = '#2b1d47'; c.font = F(900, 92); c.textAlign = 'center'; c.fillText(Math.round(60 * easeIO(prog(t, .3, 2.3))) + ' MIN', 0, 32); });
    } else if (k === 1) world(c, t, 'earth', word(1, 4), '0.5 m', S(1));
    else if (k === 2) world(c, t, 'moon', word(2, 3), '3 m', word(2, 8));
    else if (k === 3) world(c, t, 'mars', S(3) + .45, '1.3 m', word(3, 3));
    else if (k === 4) world(c, t, 'jupiter', word(4, 8), '0.2 m', word(4, 9));
    else if (k <= 7) {
      const p6 = prog(t, word(6, 5), line(7).end - .1), p = p6, z = io(t, S(5), S(5) + 1.5), up = io(t, S(6), S(6) + .8);
      sky(c, '#0a0b2a', '#3a2358'); drawStars(c, t);
      planet(c, lerp(700, 850, z), lerp(900, 560, z), lerp(640, 180, z), ['#f79a63', '#b3401f']);
      const cr = lerp(60, 330, z) + lerp(0, 90, up), cy = 1180 + lerp(0, 230, up) - 140 * (1 - z), px = cr / RD; deimos(c, W / 2, cy, cr);
      if (k === 5) { const q = pop(t, word(5, 8)); if (q > 0) { c.globalAlpha = clamp(q); c.strokeStyle = '#7fe7ff'; c.lineWidth = 9; const y = cy - cr - 225; c.beginPath(); c.moveTo(W / 2 - cr * 1.1 * q, y); c.lineTo(W / 2 + cr * 1.1 * q, y); for (const s of [-1, 1]) { c.moveTo(W / 2 + s * cr * 1.1 * q, y - 28); c.lineTo(W / 2 + s * cr * 1.1 * q, y + 28); } c.stroke(); c.fillStyle = '#7fe7ff'; c.font = F(900, 74); c.textAlign = 'center'; c.fillText('12 km', W / 2, y - 40); c.globalAlpha = 1; } tag(c, W / 2, 250, 'MOON OF MARS', 'DEIMOS', pop(t, word(5, 2))); }
      const h = p > 0 ? dj(p) : 0, top = cy - cr * .985, y = top - h * px * 1.55, sc = lerp(0, .82, easeOut(prog(t, S(5) + 1.2, S(5) + 1.7)));
      if (p > 0) { c.strokeStyle = '#ffffff70'; c.lineWidth = 6; c.setLineDash([6, 22]); c.beginPath(); c.moveTo(W / 2, top); c.lineTo(W / 2, y); c.stroke(); c.setLineDash([]); readout(c, p, pop(t, word(6, 5) - .1)); }
      if (sc > 0) pip(c, W / 2, y + 6, sc, { air: p > 0 && p < 1 ? 1 : 0, crouch: k === 6 && p <= 0 ? prog(t, word(6, 5) - .3, word(6, 5)) : 0, mood: p > .02 && p < .6 ? 'wow' : 'happy', look: p > .5 ? .8 : -.2, t, tilt: p > 0 && p < 1 ? Math.sin(p * 9) * .2 : 0, blink: blinkAt(t) });
    } else {                                        // finale: all five side by side, same push
      c.fillStyle = '#fff'; c.fillRect(0, 0, W, H);
      const cols = [['EARTH', 'earth', .5], ['MOON', 'moon', 3.03], ['MARS', 'mars', 1.32], ['JUPITER', 'jupiter', .2], ['DEIMOS', null, 2700]], cw = W / 5, gy = 1200, a = t - S(8);
      cols.forEach(([n, key, m], i) => {
        const x = i * cw, e = easeOut(prog(a, i * .05, .3 + i * .05)); c.save(); c.beginPath(); c.rect(x, 0, cw + 1, H); c.clip(); c.translate(0, (1 - e) * (i % 2 ? -H : H));
        const w = key ? WORLDS[key] : { sky: ['#0a0b2a', '#3a2358'], gr: '#c9b29c', gr2: '#8d7770' }; sky(c, ...w.sky); if (!key || w.star) drawStars(c, t);
        c.fillStyle = w.gr2; c.fillRect(x, gy, cw, H); c.fillStyle = w.gr; c.fillRect(x, gy + 16, cw, H);
        const tj = a - .55, g = key ? w.g : .0026, fl = 2 * V0 / g, tm = key ? (tj > 0 ? tj % Math.max(fl + .35, .9) : 0) : tj, h = tj > 0 ? (key ? (tm < fl ? V0 * tm - g * tm * tm / 2 : 0) : V0 * tj * 1.35) : 0;
        pip(c, x + cw / 2, gy + 14 - h * 215, .8, { air: h > .01 ? 1 : 0, mood: key ? 'happy' : 'wow', t: t + i, look: h > 0 ? .3 : 0, blink: blinkAt(t + i * .6) });
        c.fillStyle = 'rgba(20,14,45,.8)'; rr(c, x + 10, 205, cw - 20, 124, 24); c.fill(); c.textAlign = 'center'; c.fillStyle = '#fff'; c.font = F(800, 33); c.fillText(n, x + cw / 2, 253); c.fillStyle = '#ffd84d'; c.font = F(900, 42); c.fillText(m > 100 ? '2+ km' : m === 3.03 ? '3 m' : m === 1.32 ? '1.3 m' : m + ' m', x + cw / 2, 305); c.restore();
        if (i) { c.fillStyle = '#fff'; c.fillRect(x - 3, 0, 6, H); }
      });
    }
    // quick white wipe on scene changes
    for (const i of [1, 2, 3, 4, 5]) { const d = t - S(i); if (d > -.02 && d < .16) { c.globalAlpha = 1 - clamp(d / .16); c.fillStyle = '#fff'; c.fillRect(0, 0, W, H); c.globalAlpha = 1; } }
    captions(c, t, gs, { font: F(900, 80), size: 80, y: 1480, color: '#fff', active: '#ffd84d', stroke: '#1d1238', strokeW: 20 });
  },
};
