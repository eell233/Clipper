import { W, H, DATA, clamp, lerp, prog, easeIO, easeOut, io, pop, line, word, lineAt, rng, rr, at, groups, captions } from '../../lib/kit.js';
import { LOOKS, globe, drawMap, marker, label, stamp, grain, mid, countries } from '../../lib/atlas.js';
const F = (w, s) => `${w} ${s}px Inter`, L = LOOKS.night, GOLD = '#ffcf3f', CORAL = '#ff7a66', TEAL = '#4fe0c0';
let gs; const R = rng(12), stars = [...Array(130)].map(() => [R() * W, R() * 900, 1 + R() * 2.4, R() * 6]), ice = [...Array(46)].map(() => [R() * W, R() * 1500, 14 + R() * 46, R() * 6, 5 + Math.floor(R() * 3)]);
// overhead shapes, about 75 px per km, Russia on the left (west), Alaska on the right (east)
const BIG = [[-60, -330], [40, -300], [110, -200], [150, -60], [170, 90], [130, 230], [50, 320], [-50, 300], [-120, 200], [-165, 60], [-150, -90], [-120, -230]];
const LIT = [[-10, -140], [50, -110], [80, -30], [75, 60], [30, 130], [-35, 120], [-75, 40], [-70, -60]];
const BX = 245, LX = 850, IY = 800;
function blob(c, p, k) { const n = p.length, m = i => { const a = p[(i + n) % n], b = p[(i + 1) % n]; return [(a[0] + b[0]) / 2 * k, (a[1] + b[1]) / 2 * k]; }; c.beginPath(); c.moveTo(...m(n - 1)); for (let i = 0; i < n; i++) c.quadraticCurveTo(p[i][0] * k, p[i][1] * k, ...m(i)); c.closePath(); }
function isle(c, x, y, p, tint, lit) { c.save(); c.translate(x, y); c.fillStyle = '#00000055'; c.save(); c.translate(12, 22); blob(c, p, 1.06); c.fill(); c.restore(); c.fillStyle = '#cfe0f5'; blob(c, p, 1.07); c.fill(); for (const [k, col] of [[1, '#3c4f86'], [.78, '#4d62a0'], [.55, '#647bbb'], [.3, '#8ea2d8']]) { c.fillStyle = col; blob(c, p, k); c.fill(); } if (lit) { c.globalAlpha = .55 * lit; c.fillStyle = tint; blob(c, p, 1); c.fill(); } c.restore(); }
function sea(c, t, split = 0) {
  const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#0e2350'); g.addColorStop(1, '#0a1836'); c.fillStyle = g; c.fillRect(0, 0, W, H);
  if (split > 0) { const g2 = c.createLinearGradient(0, 0, 560, 0); g2.addColorStop(0, '#f2a65a'); g2.addColorStop(1, '#c9577a'); c.globalAlpha = .62 * split; c.fillStyle = g2; c.fillRect(0, 0, 548, H); c.globalAlpha = 1; }
  for (const [x, y, r, p, n] of ice) { const xx = (x + Math.sin(t * .4 + p) * 12), yy = y + Math.cos(t * .3 + p) * 8 + 120; c.fillStyle = 'rgba(214,232,255,.17)'; c.beginPath(); for (let i = 0; i < n; i++) { const a = i / n * 6.28 + p; c.lineTo(xx + Math.cos(a) * r, yy + Math.sin(a) * r * .7); } c.fill(); }
}
function dateline(c, p, t) { if (p <= 0) return; c.save(); c.shadowColor = GOLD; c.shadowBlur = 34; c.strokeStyle = GOLD; c.lineWidth = 12; c.setLineDash([44, 26]); c.lineDashOffset = -t * 50; c.beginPath(); c.moveTo(548, -20); c.lineTo(548, lerp(-20, 1390, easeIO(p))); c.stroke(); c.restore(); }
function clock(c, x, y, r, hr, col, k) { if (k <= 0) return; at(c, x, y, k, 0, c => { c.fillStyle = '#0b1a3bee'; c.beginPath(); c.arc(0, 0, r + 14, 0, 7); c.fill(); c.strokeStyle = col; c.lineWidth = 12; c.stroke(); c.lineCap = 'round'; for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; c.lineWidth = i % 3 ? 5 : 10; c.strokeStyle = '#fff'; c.beginPath(); c.moveTo(Math.cos(a) * r * .82, Math.sin(a) * r * .82); c.lineTo(Math.cos(a) * r * .95, Math.sin(a) * r * .95); c.stroke(); } const h = hr / 12 * 6.283 - 1.571, m = (hr % 1) * 6.283 - 1.571; c.lineWidth = 15; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(h) * r * .5, Math.sin(h) * r * .5); c.stroke(); c.strokeStyle = col; c.lineWidth = 9; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(m) * r * .75, Math.sin(m) * r * .75); c.stroke(); }); }
function card(c, x, y, a, b, col, k) { if (k <= 0) return; at(c, x, y, k, 0, c => { c.fillStyle = '#0b1a3bee'; rr(c, -205, -88, 410, 176, 30); c.fill(); c.strokeStyle = col; c.lineWidth = 6; c.stroke(); c.textAlign = 'center'; c.fillStyle = col; c.font = F(900, 60); c.fillText(a, 0, -14); c.fillStyle = '#fff'; c.font = F(900, 62); c.fillText(b, 0, 58); }); }

function shoreline(c, t) {                                  // hook: standing on Little Diomede, looking west
  const g = c.createLinearGradient(0, 0, 0, 1150); g.addColorStop(0, '#101a45'); g.addColorStop(.55, '#6b3f7c'); g.addColorStop(.85, '#f0805f'); g.addColorStop(1, '#ffcf6b'); c.fillStyle = g; c.fillRect(0, 0, W, 1160);
  c.fillStyle = '#fff'; for (const [x, y, r, p] of stars) { c.globalAlpha = (1 - y / 900) * (.5 + .4 * Math.sin(t * 2 + p)); c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); } c.globalAlpha = 1;
  const z = 1 + .13 * easeIO(prog(t, 0, line(0).end + .2)); c.save(); c.translate(W / 2, 1060); c.scale(z, z); c.translate(-W / 2, -1060);
  const s = c.createRadialGradient(470, 1040, 20, 470, 1040, 420); s.addColorStop(0, '#fff3c4'); s.addColorStop(.25, '#ffd57acc'); s.addColorStop(1, '#ffd57a00'); c.fillStyle = s; c.fillRect(0, 500, W, 660);
  c.fillStyle = '#4b2f63'; c.beginPath(); c.moveTo(90, 1130); c.bezierCurveTo(150, 960, 210, 850, 330, 830); c.bezierCurveTo(480, 800, 620, 800, 740, 850); c.bezierCurveTo(860, 900, 900, 1010, 960, 1130); c.fill(); c.fillStyle = '#d98b93'; c.beginPath(); c.moveTo(250, 868); c.bezierCurveTo(390, 806, 650, 796, 760, 862); c.lineTo(700, 900); c.lineTo(630, 868); c.lineTo(540, 905); c.lineTo(450, 862); c.lineTo(370, 902); c.closePath(); c.fill();
  const w = c.createLinearGradient(0, 1120, 0, 1500); w.addColorStop(0, '#d9705f'); w.addColorStop(1, '#1a2350'); c.fillStyle = w; c.fillRect(-100, 1125, W + 200, 900); c.strokeStyle = '#ffdca0'; c.lineCap = 'round'; for (let i = 0; i < 26; i++) { const y = 1140 + i * 13, l = 40 + (i * 37) % 90; c.globalAlpha = .75 - i * .026; c.lineWidth = 5; const x = 470 + Math.sin(i * 2.4 + t * 1.6) * (30 + i * 9); c.beginPath(); c.moveTo(x - l, y); c.lineTo(x + l, y); c.stroke(); } c.globalAlpha = 1; c.restore();
  c.fillStyle = '#0b1230'; c.beginPath(); c.moveTo(0, 1690); c.bezierCurveTo(250, 1640, 420, 1400, 700, 1330); c.bezierCurveTo(850, 1290, 980, 1300, 1080, 1270); c.lineTo(W, H); c.lineTo(0, H); c.fill();
  at(c, 850, 1310, 1.5, 0, c => { c.fillStyle = '#0b1230'; rr(c, -34, -120, 68, 130, 30); c.fill(); c.beginPath(); c.arc(0, -148, 34, 0, 7); c.fill(); c.strokeStyle = '#0b1230'; c.lineWidth = 20; c.lineCap = 'round'; c.beginPath(); c.moveTo(-20, -96); c.lineTo(-78, -140 + Math.sin(t * 3) * 3); c.stroke(); c.fillStyle = CORAL; c.beginPath(); c.arc(0, -178, 13, 0, 7); c.fill(); c.fillRect(-33, -166, 66, 11); });
  stamp(c, 'TOMORROW', 520, 560, prog(t, word(0, 7), word(0, 7) + .16), '#c2443a', '#fff3dc', -.05, 118);
}
export default {
  setup({ ctx }) { gs = groups(ctx, F(900, 76), 880, 4); },
  draw(c, t) {
    const S = i => line(i).start - .08, k = lineAt(t), cut = word(1, 5) - .1;
    if (k === 0) shoreline(c, t);
    else if (k === 1 && t < cut) {
      const p = io(t, S(1), S(1) + 1.7), r = Math.exp(lerp(Math.log(430), Math.log(2300), p)); c.fillStyle = '#060d22'; c.fillRect(0, 0, W, H); c.fillStyle = '#fff'; for (const [x, y, q, a] of stars) { c.globalAlpha = .6; c.beginPath(); c.arc(x, y * 2, q, 0, 7); c.fill(); } c.globalAlpha = 1;
      const pr = globe(lerp(-95, -168.95, easeOut(p)), lerp(38, 65.78, easeOut(p)), r, IY); drawMap(c, pr, L, { sphere: true, feats: countries(mid), shadow: false, fills: { 'United States of America': '#3f7fd6', Russia: '#c2506a' } });
      marker(c, W / 2, IY, t, GOLD, 40); if (p > .7) { c.globalAlpha = prog(p, .7, 1); const a = pr([-153, 66]), b = pr([177.5, 67.2]); label(c, 'ALASKA', a[0], a[1], 60, '#fff', '#0b1a3b'); label(c, 'RUSSIA', b[0] + 20, b[1], 60, '#fff', '#0b1a3b'); c.globalAlpha = 1; }
    } else {
      const split = k >= 4 && k <= 5 ? io(t, S(4), S(4) + .9) : k === 6 ? 1 - io(t, S(6), S(6) + .5) : k === 8 ? io(t, S(8), S(8) + .6) : 0, z = lerp(1.25, 1, io(t, cut, cut + .8));
      c.save(); c.translate(W / 2, IY); c.scale(z, z); c.translate(-W / 2, -IY); sea(c, t, split);
      isle(c, BX, IY, BIG, CORAL, k === 1 ? prog(t, word(1, 8), word(1, 8) + .3) : k <= 5 ? 1 : .5); isle(c, LX, IY, LIT, '#4f9bff', 1); c.restore();
      dateline(c, k < 3 ? 0 : k === 3 ? prog(t, word(3, 2), word(3, 7)) : 1, t);
      if (k <= 4) { const a = k === 1 ? pop(t, cut + .1) : 1, b = k === 1 ? pop(t, word(1, 8)) : 1, fade = k === 4 ? 1 - prog(t, S(4), S(4) + .3) : 1; c.globalAlpha = fade; if (a > 0) at(c, 832, 1030, a, 0, c => { label(c, 'LITTLE', 0, 0, 56, '#fff', '#0b1a3b'); label(c, 'DIOMEDE', 0, 56, 56, '#fff', '#0b1a3b'); label(c, 'USA', 0, 122, 56, '#8fc0ff', '#0b1a3b'); }); if (b > 0) at(c, 250, 1200, b, 0, c => { label(c, 'BIG DIOMEDE', 0, 0, 56, '#fff', '#0b1a3b', 1); label(c, 'RUSSIA', 0, 66, 56, '#ff9b8a', '#0b1a3b'); }); c.globalAlpha = 1; }
      if (k === 2 || k === 3) { const q = k === 2 ? easeOut(prog(t, word(2, 2), word(2, 5))) : 1 - prog(t, S(3), S(3) + .3); if (q > 0) { const y = 690, a = 418, b = 768, m = (a + b) / 2; c.globalAlpha = q; c.strokeStyle = '#fff'; c.lineWidth = 9; c.beginPath(); c.moveTo(lerp(m, a, q), y); c.lineTo(lerp(m, b, q), y); for (const x of [lerp(m, a, q), lerp(m, b, q)]) { c.moveTo(x, y - 26); c.lineTo(x, y + 26); } c.stroke(); label(c, 'ABOUT', m, y - 120, 44, '#fff', '#0b1a3b'); label(c, '2.5 MILES', m, y - 52, 62, GOLD, '#0b1a3b', 1); c.globalAlpha = 1; } }
      if (k === 3) stamp(c, 'DATE LINE', W / 2, 300, prog(t, word(3, 4), word(3, 4) + .16), '#b07800', '#fff6da', -.04, 96);
      if (k === 4) { const r = pop(t, word(4, 5) - .1), l = pop(t, word(4, 11) - .15), hl = lerp(0, 9, io(t, word(4, 11) - .15, word(4, 12) + .4)); clock(c, 815, 370, 135, 12, '#6fb0ff', r); card(c, 815, 615, 'MONDAY', '12:00 PM', '#8fc0ff', pop(t, word(4, 7) - .1)); clock(c, 262, 370, 135, hl, GOLD, l); card(c, 262, 615, 'TUESDAY', '9:00 AM', GOLD, pop(t, word(4, 14) - .1)); }
      if (k === 5) { stamp(c, 'YESTERDAY', 815, 480, prog(t, word(5, 4), word(5, 4) + .16), '#2458b8', '#eef4ff', .05, 74); stamp(c, 'TOMORROW', 262, 480, prog(t, word(5, 7), word(5, 7) + .16), '#c2443a', '#fff3dc', -.05, 74); }
      if (k >= 6) {
        const p = k === 6 ? .72 * io(t, word(6, 4), line(6).end) : k === 7 ? .72 + .2 * prog(t, S(7), S(8)) : .92 + .08 * easeOut(prog(t, S(8), word(8, 5))), x = lerp(768, 412, p), y = IY + Math.sin(p * 9) * 26;
        c.strokeStyle = '#ffffffb0'; c.lineWidth = 7; c.setLineDash([4, 20]); c.lineCap = 'round'; c.beginPath(); for (let i = 0; i <= 40; i++) { const q = p * i / 40; c.lineTo(lerp(768, 412, q), IY + Math.sin(q * 9) * 26); } c.stroke(); c.setLineDash([]);
        at(c, x, y, 1.5, 0, c => { const a = t * 7; c.strokeStyle = '#ffffffaa'; c.lineWidth = 5; for (const s of [0, 1]) { const q = (t * 1.2 + s * .5) % 1; c.globalAlpha = 1 - q; c.beginPath(); c.arc(10, 0, 20 + q * 34, 0, 7); c.stroke(); } c.globalAlpha = 1; c.strokeStyle = '#f0c49a'; c.lineWidth = 11; c.lineCap = 'round'; c.beginPath(); c.moveTo(8, -10); c.lineTo(-18 * Math.cos(a), -28); c.moveTo(8, 10); c.lineTo(18 * Math.cos(a), 28); c.stroke(); c.fillStyle = '#26305e'; c.beginPath(); c.ellipse(20, 0, 26, 13, 0, 0, 7); c.fill(); c.fillStyle = CORAL; c.beginPath(); c.arc(-10, 0, 15, 0, 7); c.fill(); });
        if (k === 6) { stamp(c, '1987', W / 2, 300, prog(t, word(6, 1), word(6, 1) + .16), '#24366b', '#eef4ff', -.04, 110); const q = pop(t, word(6, 11)); if (q > 0) card(c, W / 2, 500, 'WATER', '38-44°F', TEAL, q); }
        if (k === 7) card(c, W / 2, 330, 'SWIM TIME', '2 h 06 min', TEAL, pop(t, word(7, 3)));
        if (k === 8) { const f = prog(t, word(8, 5), word(8, 5) + .45); at(c, W / 2, 400, 1, 0, c => { const page = (d, col) => { c.fillStyle = '#fffaf0'; rr(c, -170, -190, 340, 370, 30); c.fill(); c.fillStyle = col; rr(c, -170, -190, 340, 104, [30, 30, 0, 0]); c.fill(); c.textAlign = 'center'; c.fillStyle = '#fff'; c.font = F(900, 64); c.fillText('AUG', 0, -115); c.fillStyle = '#1a2350'; c.font = F(900, 210); c.fillText(d, 0, 122); }; page(f > 0 ? '8' : '7', f > 0 ? '#c2443a' : '#2458b8'); if (f > 0 && f < 1) { c.save(); c.translate(0, -190); c.scale(1, Math.max(.001, 1 - easeIO(f))); c.translate(0, 190); page('7', '#2458b8'); c.restore(); } }); }
      }
    }
    grain(c, L.grain, '#02061a');
    captions(c, t, gs, { font: F(900, 76), size: 76, y: 1500, color: '#fff', active: GOLD, stroke: '#070d24', strokeW: 20 });
  },
};
