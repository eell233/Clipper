import { geoMercator, geoPath, geoGraticule10 } from 'd3-geo';
import { feature, mesh } from 'topojson-client';
import world from 'world-atlas/countries-10m.json';
import coarse from 'world-atlas/countries-50m.json';
import { W, H, DATA, clamp, lerp, prog, easeIO, easeOut, back, io, pop, line, word, lineAt, rng, rr, at, groups, captions } from '../../lib/kit.js';
const F = (w, s) => `${w} ${s}px Inter`, INK = '#33261b', PAPER = '#efe3c8', ES = '#e0472f', FR = '#2f62c4', SEA = '#8fc4c6';
let gs, big, near, noise, P0 = [-1.7656, 43.3427], R = rng(9);
const NEAR = ['France', 'Spain', 'Andorra', 'Portugal'];
const waves = [...Array(70)].map(() => [R() * 1500 - 210, R() * 1400 + 200, 30 + R() * 60, R() * 6]);
const trees = [], houses = [];
// island outline in local units (long axis = x)
const ISLE = [[-330, 6], [-285, -34], [-190, -62], [-70, -74], [60, -70], [180, -58], [280, -30], [335, 4], [285, 38], [170, 60], [40, 72], [-90, 68], [-210, 52], [-295, 30]];
function blob(c, pts, k = 1) { c.beginPath(); const n = pts.length, m = i => { const a = pts[(i + n) % n], b = pts[(i + 1 + n) % n]; return [(a[0] + b[0]) / 2 * k, (a[1] + b[1]) / 2 * k]; }; c.moveTo(...m(-1)); for (let i = 0; i < n; i++) c.quadraticCurveTo(pts[i][0] * k, pts[i][1] * k, ...m(i)); c.closePath(); }
const bankY = (x, s) => s < 0 ? 560 + Math.sin(x * .004 + 1) * 60 + Math.sin(x * .013) * 16 : 1220 + Math.sin(x * .0045 + 3) * 55 + Math.sin(x * .012 + 1) * 14;

function flag(c, x, y, s, who, t, k = 1) {       // pole foot at x,y ; k = raise 0..1
  at(c, x, y, s, 0, c => {
    c.fillStyle = '#00000030'; c.beginPath(); c.ellipse(34, 4, 58, 10, 0, 0, 7); c.fill();
    c.fillStyle = '#6b4a2f'; rr(c, -8, -400, 16, 404, 8); c.fill(); c.fillStyle = '#ffd257'; c.beginPath(); c.arc(0, -404, 15, 0, 7); c.fill();
    if (k <= 0) return; const fw = 250, fh = 160, y0 = lerp(-190, -388, k), n = 25;
    for (let i = 0; i < n; i++) {
      const u = i / n, x0 = 8 + u * fw, off = Math.sin(u * 6.5 - t * 6) * 15 * u, w = fw / n + 1;
      const cols = who === 'FR' ? [[u < 1 / 3 ? '#2450a8' : u < 2 / 3 ? '#fbf7ee' : '#e23b3b', 0, 1]] : [['#c8202f', 0, .25], ['#ffc42e', .25, .75], ['#c8202f', .75, 1]];
      for (const [col, a, b] of cols) { c.fillStyle = col; c.fillRect(x0, y0 + off + a * fh, w, (b - a) * fh + .5); }
      c.fillStyle = `rgba(0,0,0,${.13 * Math.max(0, Math.cos(u * 6.5 - t * 6))})`; c.fillRect(x0, y0 + off, w, fh);
    }
  });
}
function tree(c, x, y, s) { at(c, x, y, s, 0, c => { c.fillStyle = '#00000026'; c.beginPath(); c.ellipse(12, 4, 30, 9, 0, 0, 7); c.fill(); c.fillStyle = '#6b4a2f'; c.fillRect(-5, -22, 10, 26); c.fillStyle = '#4b7d49'; c.beginPath(); c.arc(0, -46, 32, 0, 7); c.fill(); c.fillStyle = '#6aa05c'; c.beginPath(); c.arc(-8, -54, 20, 0, 7); c.fill(); }); }
function house(c, x, y, s, roof) { at(c, x, y, s, 0, c => { c.fillStyle = '#00000026'; c.beginPath(); c.moveTo(-34, 0); c.lineTo(66, 0); c.lineTo(48, 16); c.lineTo(-34, 14); c.fill(); c.fillStyle = '#fbf3df'; c.fillRect(-34, -48, 68, 50); c.fillStyle = roof; c.beginPath(); c.moveTo(-44, -46); c.lineTo(0, -86); c.lineTo(44, -46); c.fill(); c.fillStyle = '#7b5a3e'; c.fillRect(-9, -24, 18, 26); c.fillStyle = '#8fc4c6'; c.fillRect(-27, -36, 13, 13); c.fillRect(14, -36, 13, 13); }); }
function texture(c) { c.globalCompositeOperation = 'multiply'; c.globalAlpha = .55; c.drawImage(noise, 0, 0); c.globalCompositeOperation = 'source-over'; c.globalAlpha = 1; const g = c.createRadialGradient(W / 2, H / 2, 600, W / 2, H / 2, 1200); g.addColorStop(0, '#33261b00'); g.addColorStop(1, '#33261b66'); c.fillStyle = g; c.fillRect(0, 0, W, H); }

function river(c, t, tint, lift = 0) {                // illustrated close-up; tint = [colour, amount]
  c.fillStyle = SEA; c.fillRect(0, 0, W, H);
  c.strokeStyle = '#ffffff90'; c.lineWidth = 6; c.lineCap = 'round';
  for (const [x, y, l, p] of waves) { if (y < 520 || y > 1290) continue; const xx = ((x + t * 26 + 400) % 1500) - 210; c.beginPath(); c.moveTo(xx, y); c.quadraticCurveTo(xx + l / 2, y - 11 + Math.sin(t * 2 + p) * 4, xx + l, y); c.stroke(); }
  for (const s of [-1, 1]) for (const [o, col] of [[26, '#6fa9ae'], [0, '#e9d6a4'], [-22 * 1, s < 0 ? '#b8cfa0' : '#dcc58a']]) { c.fillStyle = col; c.beginPath(); c.moveTo(-10, s < 0 ? -10 : H + 10); for (let x = -10; x <= W + 20; x += 24) c.lineTo(x, bankY(x, s) - s * o); c.lineTo(W + 10, s < 0 ? -10 : H + 10); c.fill(); }
  for (const [x, y, s] of trees) tree(c, x, y, s); for (const [x, y, s, r] of houses) house(c, x, y, s, r);
  c.save(); c.translate(W / 2, 905 - lift); c.fillStyle = '#4d8b91'; c.save(); c.translate(0, 26); blob(c, ISLE, 1.13); c.fill(); c.restore(); c.fillStyle = '#e9d6a4'; blob(c, ISLE, 1.08); c.fill();
  c.fillStyle = '#9fbd77'; blob(c, ISLE); c.fill(); if (tint) { c.globalAlpha = tint[1]; c.fillStyle = tint[0]; blob(c, ISLE); c.fill(); c.globalAlpha = 1; } c.restore();
  for (const [x, y, s] of [[-250, -4, .8], [-205, 22, .9], [-150, -26, .85], [205, -18, .9], [255, 8, .8], [150, 28, .9]]) tree(c, W / 2 + x, 905 - lift + y, s);
}
const cbank = (c, a = 1) => { c.globalAlpha = a; c.textAlign = 'center'; c.font = F(900, 70); c.letterSpacing = '18px'; c.fillStyle = FR; c.fillText('FRANCE', 300, 520); c.fillStyle = ES; c.fillText('SPAIN', W / 2, 1660); c.letterSpacing = '0px'; c.globalAlpha = 1; };
function stamp(c, x, y, k, txt, col, r = -.09) { if (k <= 0) return; at(c, x, y, lerp(2.2, 1, easeOut(clamp(k))), r, c => { c.globalAlpha = clamp(k * 2); c.font = F(900, 92); c.textAlign = 'center'; const w = c.measureText(txt).width + 70; c.fillStyle = PAPER; rr(c, -w / 2, -82, w, 140, 20); c.fill(); c.strokeStyle = c.fillStyle = col; c.lineWidth = 11; rr(c, -w / 2 + 12, -70, w - 24, 116, 12); c.stroke(); c.fillText(txt, 0, 22); c.globalAlpha = 1; }); }

function ring(c, x, y, r, p) {                        // year wheel, starts in February
  const M = 'FMAMJJASONDJ'; c.save(); c.translate(x, y); c.fillStyle = '#33261b33'; c.beginPath(); c.arc(8, 14, r + 34, 0, 7); c.fill(); c.fillStyle = PAPER; c.beginPath(); c.arc(0, 0, r + 34, 0, 7); c.fill();
  for (let i = 0; i < 12; i++) { const a = -Math.PI / 2 + i * Math.PI / 6, f = clamp(p * 12 - i); c.fillStyle = '#d9c9a4'; c.beginPath(); c.arc(0, 0, r + 16, a + .025, a + Math.PI / 6 - .025); c.arc(0, 0, r - 62, a + Math.PI / 6 - .03, a + .03, true); c.fill(); if (f > 0) { c.fillStyle = i < 6 ? ES : FR; c.beginPath(); c.arc(0, 0, r + 16, a + .025, a + .025 + (Math.PI / 6 - .05) * f); c.arc(0, 0, r - 62, a + .03 + (Math.PI / 6 - .06) * f, a + .03, true); c.fill(); }
    c.fillStyle = f > .5 ? '#fff' : '#33261baa'; c.font = F(900, 36); c.textAlign = 'center'; const m = a + Math.PI / 12; c.fillText(M[i], Math.cos(m) * (r - 23), Math.sin(m) * (r - 23) + 13); }
  c.restore();
}
function person(c, x, y, s, col, hat, flip) { at(c, x, y, s, 0, c => { c.scale(flip ? -1 : 1, 1); c.fillStyle = '#00000030'; c.beginPath(); c.ellipse(0, 4, 62, 13, 0, 0, 7); c.fill(); c.fillStyle = '#3a2a20'; c.fillRect(-28, -62, 20, 64); c.fillRect(8, -62, 20, 64); c.fillStyle = col; c.beginPath(); c.moveTo(-36, -190); c.lineTo(36, -190); c.lineTo(62, -48); c.lineTo(-62, -48); c.fill(); c.fillStyle = '#f7f0e0'; c.beginPath(); c.ellipse(0, -190, 44, 17, 0, 0, 7); c.fill(); c.fillStyle = '#f0c49a'; c.beginPath(); c.arc(0, -232, 36, 0, 7); c.fill(); c.fillStyle = '#5b3a22'; c.beginPath(); c.arc(-8, -240, 37, 2.2, 5.6); c.fill(); c.fillStyle = hat; c.beginPath(); c.ellipse(0, -262, 60, 12, 0, 0, 7); c.fill(); rr(c, -32, -304, 64, 44, 10); c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 9; c.lineCap = 'round'; c.beginPath(); c.moveTo(-26, -290); c.quadraticCurveTo(-72, -330, -78, -270); c.stroke(); c.strokeStyle = col; c.lineWidth = 24; c.beginPath(); c.moveTo(28, -160); c.lineTo(92, -128); c.stroke(); c.fillStyle = '#f0c49a'; c.beginPath(); c.arc(100, -124, 14, 0, 7); c.fill(); }); }

function atlas(c, t, p) {                              // zoom from Europe to the border
  const sc = Math.exp(lerp(Math.log(1500), Math.log(90000), p)), det = sc > 9000, set = det ? near : big;
  const pr = geoMercator().center([lerp(1.5, P0[0], easeOut(clamp(p * 1.7))), lerp(45.6, P0[1], easeOut(clamp(p * 1.7)))]).scale(sc).translate([W / 2, 905]).clipExtent([[-60, -60], [W + 60, H + 60]]), path = geoPath(pr, c);
  c.fillStyle = SEA; c.fillRect(0, 0, W, H); if (!det) { c.strokeStyle = '#ffffff50'; c.lineWidth = 2; c.beginPath(); path(geoGraticule10()); c.stroke(); }
  c.save(); c.shadowColor = '#1d3f4488'; c.shadowBlur = 26; c.shadowOffsetY = 12; c.fillStyle = '#e6d5ae'; c.beginPath(); for (const f of set) path(f); c.fill(); c.restore();
  for (const f of set) { const n = f.properties.name, col = n === 'France' ? FR : n === 'Spain' ? ES : null; c.beginPath(); path(f); if (col) { c.globalAlpha = .82; c.fillStyle = col; c.fill(); c.globalAlpha = 1; } c.strokeStyle = col ? '#fff6e0' : '#a98f63'; c.lineWidth = col ? 5 : 2.5; c.lineJoin = 'round'; c.stroke(); }
  const la = 1 - prog(p, .18, .4); if (la > 0) { c.globalAlpha = la; c.textAlign = 'center'; c.fillStyle = '#fff'; c.font = F(900, 58); c.letterSpacing = '6px'; const a = pr([2.4, 46.6]), b = pr([-3.7, 40]); c.fillText('FRANCE', ...a); c.fillText('SPAIN', ...b); c.letterSpacing = '0px'; c.globalAlpha = 1; }
  const q = pr(P0), k = 1 + .12 * Math.sin(t * 9); c.strokeStyle = '#ffd257'; c.lineWidth = 12; c.beginPath(); c.arc(...q, 44 * k, 0, 7); c.stroke(); c.fillStyle = '#ffd257'; c.beginPath(); c.arc(...q, 13, 0, 7); c.fill();
}

export default {
  setup({ ctx }) {
    gs = groups(ctx, F(800, 74), 860, 4);
    big = feature(coarse, coarse.objects.countries).features.filter(f => f.properties.name !== 'Antarctica');
    near = feature(world, world.objects.countries).features.filter(f => NEAR.includes(f.properties.name));
    // the island lies on the border river, so pin the marker to the nearest point of the mapped border
    let best = 9; const bm = mesh(world, world.objects.countries, (a, b) => a !== b && [a, b].every(g => g.properties.name === 'France' || g.properties.name === 'Spain')), T = P0;
    for (const ln of bm.coordinates) for (let i = 1; i < ln.length; i++) for (let u = 0; u <= 1; u += .05) { const x = lerp(ln[i - 1][0], ln[i][0], u), y = lerp(ln[i - 1][1], ln[i][1], u), d = Math.hypot((x - T[0]) * .73, y - T[1]); if (d < best) { best = d; P0 = [x, y]; } }
    console.log('marker moved', (best * 111).toFixed(1), 'km');
    noise = document.createElement('canvas'); noise.width = W; noise.height = H; const n = noise.getContext('2d'), d = n.createImageData(W, H), r = rng(3);
    for (let i = 0; i < d.data.length; i += 4) { const v = 228 + r() * 27; d.data[i] = v; d.data[i + 1] = v - 3; d.data[i + 2] = v - 9; d.data[i + 3] = 255; } n.putImageData(d, 0, 0);
    for (let i = 0; i < 26; i++) { const x = R() * W, top = i % 2; trees.push([x, top ? 70 + R() * 400 : 1350 + R() * 520, .8 + R() * .5]); } trees.sort((a, b) => a[1] - b[1]);
    for (const [x, y, s, c] of [[190, 330, 1.2, '#c96a3c'], [310, 280, 1, '#b8553a'], [890, 300, 1.15, '#c96a3c'], [250, 1810, 1.2, '#b8553a'], [820, 1760, 1.3, '#c96a3c'], [930, 1820, 1.1, '#b8553a']]) houses.push([x, y, s, c]);
  },
  draw(c, t) {
    const S = i => line(i).start - .08, k = lineAt(t), cx = W / 2, cy = 905;
    if (k === 0) {
      const z = 1.2 - .1 * easeOut(prog(t, 0, 3)), i = Math.floor(t / .52), who = i % 2 ? 'FR' : 'ES', q = prog(t % .52, 0, .16);
      c.save(); c.translate(cx, cy); c.scale(z, z); c.translate(-cx, -cy); river(c, t, [who === 'FR' ? FR : ES, .62]); flag(c, cx - 20, cy + 6, 1.15, who, t, .72 + .28 * back(q)); c.restore();
      stamp(c, cx, 330, prog(t, word(0, 5), word(0, 5) + .16), 'EVERY 6 MONTHS', INK, -.05);
    } else if (k === 1) {
      const p = io(t, S(1) + .35, word(1, 11)), f = prog(t, word(1, 11), word(1, 11) + .45); atlas(c, t, p);
      if (f > 0) { c.save(); c.globalAlpha = f; const z = lerp(.5, 1, easeOut(f)); const o = document.createElement('canvas'); o.width = W; o.height = H; const x = o.getContext('2d'); x.translate(cx, cy); x.scale(lerp(1.5, 1, f), lerp(1.5, 1, f)); x.translate(-cx, -cy); river(x, t); cbank(x); c.drawImage(o, 0, 0); c.restore(); }
      stamp(c, cx, 290, prog(t, word(1, 2), word(1, 2) + .2) * (1 - prog(t, word(1, 9), word(1, 9) + .2)), 'PHEASANT ISLAND', INK, -.03);
    } else if (k <= 3) {
      const es = k === 2, up = es ? io(t, word(2, 5), word(2, 7) + .2) : 1 - io(t, S(3), S(3) + .4), fr = es ? 0 : io(t, word(3, 3), word(3, 4) + .25);
      river(c, t, es ? [ES, .62 * up] : fr > 0 ? [FR, .62 * fr] : [ES, .62 * up]); cbank(c);
      flag(c, cx - 30, cy + 6, 1.05, fr > 0 ? 'FR' : 'ES', t, fr > 0 ? fr : up);
      ring(c, 830, 350, 165, es ? .5 * easeIO(prog(t, S(2) + .2, word(2, 3) + .3)) : .5 + .5 * easeIO(prog(t, word(3, 3), line(3).end - .1)));
      stamp(c, 330, 310, es ? prog(t, word(2, 7), word(2, 7) + .16) : prog(t, word(3, 4), word(3, 4) + .16), es ? 'SPAIN' : 'FRANCE', es ? ES : FR);
    } else if (k <= 5) {
      const a = io(t, S(4), S(4) + 1.6), h = k === 5 ? io(t, S(5) + .2, word(5, 8)) : 0; river(c, t, null);
      c.fillStyle = '#c79a5b'; c.globalAlpha = .34; c.globalCompositeOperation = 'multiply'; c.fillRect(0, 0, W, H); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
      const d = lerp(560, lerp(178, 118, h), a), bob = Math.abs(Math.sin(t * 9)) * 9 * (1 - prog(t, S(4) + 1.4, S(4) + 1.6)); 
      flag(c, cx - d - 130, cy + 8, .82, 'ES', t); flag(c, cx + d + 60, cy + 8, .82, 'FR', t);
      person(c, cx - d, cy + 26 - bob, 1.12, '#b3372a', '#33261b', false); person(c, cx + d, cy + 26 - bob, 1.12, '#2c4f9e', '#33261b', true);
      if (k === 4) stamp(c, cx, 330, prog(t, word(4, 2), word(4, 2) + .18), '1659', INK, -.04); else { stamp(c, cx, 330, prog(t, word(5, 7), word(5, 7) + .18), 'SHARED', '#2f7d4f', -.04); }
    } else if (k === 6) {
      river(c, t, null); cbank(c); const q = io(t, word(6, 5), word(6, 11)), shut = prog(t, word(6, 18), word(6, 18) + .18);
      if (q > 0) { c.save(); c.translate(cx, cy); c.globalAlpha = .93 * (1 - .75 * shut); c.scale(lerp(1.4, .98, q), lerp(1.1, .66, q)); c.fillStyle = '#4c9a50'; rr(c, -255, -92, 510, 184, 8); c.fill(); for (let i = 0; i < 6; i++) if (i % 2) { c.fillStyle = '#5bab5c'; c.fillRect(-255 + i * 85, -92, 85, 184); } c.strokeStyle = '#fff'; c.lineWidth = 6; rr(c, -242, -80, 484, 160, 2); c.stroke(); c.beginPath(); c.moveTo(0, -80); c.lineTo(0, 80); c.stroke(); c.beginPath(); c.arc(0, 0, 34, 0, 7); c.stroke(); for (const s of [-1, 1]) c.strokeRect(s < 0 ? -242 : 172, -48, 70, 96); c.restore(); }
      const e = prog(t, word(6, 0), word(6, 0) + .16) * (1 - prog(t, word(6, 4), word(6, 4) + .15)); stamp(c, cx, 330, e, 'POPULATION: 0', INK, -.04);
      stamp(c, cx, 330, q > .3 ? prog(q, .3, .6) * (1 - prog(t, word(6, 13), word(6, 13) + .15)) : 0, '1 SOCCER FIELD', '#2f7d4f', -.03); stamp(c, cx, cy, shut, 'NO VISITORS', ES, -.08);
    } else {
      const s7 = S(7), a = t - s7, per = .62, last = k === 8, i = last ? (t > word(8, 5) ? 0 : 1) : Math.floor(a / per), who = i % 2 ? 'FR' : 'ES', q = last ? prog(t, t > word(8, 5) ? word(8, 5) : S(8), (t > word(8, 5) ? word(8, 5) : S(8)) + .2) : prog(a % per, 0, .18);
      const z = lerp(1, 1.2, io(t, s7, DATA.duration - .3)); c.save(); c.translate(cx, cy); c.scale(z, z); c.translate(-cx, -cy); river(c, t, [who === 'FR' ? FR : ES, .62]); flag(c, cx - 20, cy + 6, 1.15, who, t, .72 + .28 * back(q)); c.restore();
      if (!last) { at(c, cx, 330, 1, 0, c => { c.fillStyle = PAPER; rr(c, -330, -110, 660, 200, 26); c.fill(); c.textAlign = 'center'; c.fillStyle = '#33261b99'; c.font = F(800, 38); c.fillText('SHOTS FIRED', 170, -46); c.fillText('HANDOVERS', -160, -46); c.fillStyle = INK; c.font = F(900, 96); c.fillText('0', 170, 56); c.fillText(String(i + 1), -160, 56); }); }
      else ring(c, 250, 380, 165, t > word(8, 5) ? .5 * easeOut(prog(t, word(8, 5), word(8, 5) + .5)) : 1);
    }
    texture(c);
    captions(c, t, gs, { font: F(800, 74), size: 74, y: 1475, color: INK, active: '#d2361f', box: '#f8efd9f2', radius: 22 });
  },
};
