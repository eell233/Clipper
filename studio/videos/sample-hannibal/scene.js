import { W, H, DATA, clamp, lerp, prog, easeIO, easeOut, io, pop, line, word, lineAt, rng, rr, at, groups } from '../../lib/kit.js';
import { view, fly, drawMap, route, pin, label } from '../../lib/atlas.js';
import * as S from '../../lib/style.js';
const { person, elephant, peaks, hill, hillY, sky, cloud, snowfall, stamp, sheet, PAL, INK, PAPER, RED, BLUE, GOLD, GREEN, shade } = S;
const MAP = { sea: '#8fc0c4', land: '#ecd9ac', edge: '#b0935f', ink: INK }; let gs; const R = rng(21);
const HANN = { robe: '#7c2d3a', cape: '#cf3f27', hat: 'helmet', hatCol: GOLD, itemCol: '#cf3f27', beard: '#2b1a12', skin: '#b9794c' };
const TROOP = i => ({ robe: ['#b5452f', '#a65b34', '#8d3b3f', '#c26a3a'][i % 4], hat: ['helmet', 'cap', 'hood', 'helmet'][i % 4], hatCol: ['#c79a45', '#6e4a30', '#5c5148', '#a9863f'][i % 4], item: i % 3 === 2 ? 'flag' : 'spear', shield: i % 2 ? '#8a5a34' : '#7c2d3a', skin: ['#b9794c', '#d39a6a', '#8e5a38', '#c98a5c'][i % 4], beard: i % 3 === 1 ? '#3b2417' : null });
// alps as little paper mountains on the map
const ALPS = [[5.9, 44.2], [6.6, 45.1], [7.4, 45.9], [8.5, 46.5], [9.8, 46.5], [11, 46.9], [12.4, 47], [6.9, 44.4]];
function mapPeaks(c, pr, k = 1) { for (const [i, q] of ALPS.entries()) { const [x, y] = pr(q), s = (.75 + (i % 3) * .14) * k; at(c, x, y, s, 0, c => { c.fillStyle = '#0a061433'; c.beginPath(); c.ellipse(4, 2, 58, 11, 0, 0, 7); c.fill(); c.fillStyle = '#7d7593'; c.beginPath(); c.moveTo(-54, 0); c.lineTo(0, -92); c.lineTo(54, 0); c.fill(); c.fillStyle = '#5d567a'; c.beginPath(); c.moveTo(0, -92); c.lineTo(54, 0); c.lineTo(8, 0); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.moveTo(0, -92); c.lineTo(-20, -58); c.lineTo(-7, -66); c.lineTo(2, -52); c.lineTo(11, -66); c.lineTo(20, -58); c.fill(); }); } }
const ROUTE = [[-1, 37.6], [-.4, 39.5], [.8, 41], [2.8, 42.3], [4.6, 43.9], [4.9, 44.9], [6.9, 45.1], [7.7, 45.1]];

function march(c, t, cam, y0, amp, f, ph, n, sc, gap, elEvery, off = 0) {      // a column following the ground
  for (let i = n - 1; i >= 0; i--) { const x = ((t * cam + off - i * gap) % (n * gap) + n * gap) % (n * gap) - 260, y = hillY(x, y0, amp, f, ph) + 8, tilt = (hillY(x + 12, y0, amp, f, ph) - hillY(x - 12, y0, amp, f, ph)) / 24; c.save(); c.translate(x, y); c.rotate(tilt * .5); if (elEvery && i % elEvery === 0) elephant(c, 0, 0, sc * .82, { walk: t * 4.4 + i, tower: i % (elEvery * 2) === 0, rider: { ...TROOP(i), item: null, shield: null } }); else person(c, 0, 0, sc, { ...TROOP(i), walk: t * 8 + i * 1.7 }); c.restore(); }
}
export default {
  setup({ ctx }) { gs = groups(ctx, S.CAPTION.font, 860, 4); },
  draw(c, t) {
    const B = i => line(i).start - .1, k = lineAt(t + .04), a = t - B(k);
    if (k === 0) {
      const p = PAL.dawn, z = 1 + .1 * easeIO(prog(t, 0, 3.4)); sky(c, p, [770, 560, 92]); cloud(c, 230 + t * 14, 330, 1.1, .55, '#ffd9c4'); cloud(c, 900 + t * 9, 250, .8, .45, '#ffd9c4');
      c.save(); c.translate(W / 2, 1150); c.scale(z, z); c.translate(-W / 2, -1150);
      peaks(c, 5, 980, 430, 300, p[2], { x: t * 8, snow: .42 }); peaks(c, 8, 1120, 430, 360, p[3], { x: t * 20, snow: .34 }); hill(c, 1120, 26, .006, 1 + t * .05, p[4]);
      march(c, t, 34, 1120, 26, .006, 1 + t * .05, 16, .4, 82, 5, 300);
      hill(c, 1330, 34, .0042, .6 + t * .02, '#e8eef8', { edge: .6, grad: .05 }); const gy = x => hillY(x, 1330, 34, .0042, .6 + t * .02) + 12, x = lerp(330, 560, easeOut(prog(t, 0, 3.6)));
      person(c, x - 330, gy(x - 330), 1.12, { ...TROOP(1), walk: t * 7.5 }); elephant(c, x, gy(x), 1.42, { walk: t * 4, trunk: easeIO(prog(t, .5, 1.3)), rider: { ...HANN, arm: easeIO(prog(t, .8, 1.5)), item: 'sword' } });
      hill(c, 1560, 40, .005, 2.4 + t * .08, '#c9d5ea', { edge: .5, grad: .06 }); c.restore(); snowfall(c, t, .35, 160);
    } else if (k === 1) {
      const pr = view(fly({ lon: 5, lat: 42, zoom: 8 }, { lon: 4.5, lat: 41.6, zoom: 9.6 }, prog(a, 0, 4.9))); drawMap(c, pr, MAP, { zoom: 9, borders: false }); mapPeaks(c, pr);
      const rome = pr([12.5, 41.9]), sp = pr([-4, 40]), q = pop(t, word(1, 3)), w = io(t, word(1, 6), word(1, 10));
      if (w > 0) { const e = route(c, pr, [[11.6, 41.6], [8, 40.6], [3, 40.4], [1.1, 40.1]], w, BLUE, 13, [30, 20]); if (e) at(c, e[0], e[1], .95, 0, c => { c.fillStyle = '#8a5a34'; c.beginPath(); c.moveTo(-62, 0); c.lineTo(62, 0); c.quadraticCurveTo(44, 38, 0, 38); c.quadraticCurveTo(-48, 38, -62, 0); c.fill(); c.fillStyle = PAPER; c.beginPath(); c.moveTo(-34, -86); c.quadraticCurveTo(-58, -44, -34, -10); c.lineTo(38, -10); c.quadraticCurveTo(18, -44, 38, -86); c.fill(); c.fillStyle = BLUE; c.beginPath(); c.arc(2, -48, 16, 0, 7); c.fill(); }); }
      if (q > 0) { pin(c, rome[0], rome[1], q * 1.1, BLUE); label(c, 'ROME', rome[0], rome[1] + 58, 54, INK, PAPER); } c.globalAlpha = prog(t, word(1, 10) - .1, word(1, 10) + .2); label(c, 'SPAIN', sp[0] - 10, sp[1] + 30, 58, INK, PAPER); c.globalAlpha = 1; stamp(c, '218 BC', W / 2, 330, prog(t, word(1, 1), word(1, 1) + .16), INK, -.05, 116);
    } else if (k === 2) {
      const p = PAL.night, z = 1 + .13 * easeOut(prog(a, 0, 2.6)); sky(c, p, [800, 430, 84, '#f3ecd2']); const r = rng(4); c.fillStyle = '#fff'; for (let i = 0; i < 90; i++) { c.globalAlpha = .4 + .4 * Math.sin(t * 2 + i); c.beginPath(); c.arc(r() * W, r() * 850, 1 + r() * 2.5, 0, 7); c.fill(); } c.globalAlpha = 1;
      c.save(); c.translate(W / 2, 900); c.scale(z, z); c.translate(-W / 2, -900); peaks(c, 14, 1110, 480, 330, p[2], { snow: .4, snowCol: '#cdd8f3' }); hill(c, 1180, 30, .006, 2, p[4]);
      const r2 = rng(9); for (let i = 0; i < 12; i++) { const x = 60 + i * 88, y = hillY(x, 1180, 30, .006, 2) + 26 + r2() * 40; at(c, x, y, .8, 0, c => { c.fillStyle = '#ffb02e44'; c.beginPath(); c.arc(0, -16, 44 + Math.sin(t * 9 + i) * 5, 0, 7); c.fill(); c.fillStyle = '#c9683a'; c.beginPath(); c.moveTo(-36, 0); c.lineTo(0, -46); c.lineTo(36, 0); c.fill(); c.fillStyle = '#ffd98a'; c.beginPath(); c.moveTo(-9, 0); c.lineTo(0, -24); c.lineTo(9, 0); c.fill(); }); }
      hill(c, 1390, 24, .005, .4, '#121a36'); person(c, 520, 1430, 3.5, { ...HANN, still: true, item: 'spear', face: prog(t, word(2, 2), word(2, 2) + .1) > .5 ? 'smile' : 'calm', blink: (t % 2.3) < .1 }); c.restore();
      const g = c.createRadialGradient(200, 1300, 30, 200, 1300, 800); g.addColorStop(0, `rgba(255,150,50,${.34 + .05 * Math.sin(t * 11)})`); g.addColorStop(1, 'rgba(255,150,50,0)'); c.fillStyle = g; c.fillRect(0, 0, W, H);
    } else if (k === 3) {
      const p = PAL.dusk, up = io(t, word(3, 9) - .1, word(3, 12) + .5); sky(c, p, [300, 640, 110, '#ffd08a']); c.save(); c.translate(0, up * 330);
      peaks(c, 31, 1000, 560, 380, p[2], { x: a * 14, snow: .46, snowCol: '#ffdccb' }); peaks(c, 27, 1080, 330, 300, p[3], { x: a * 26, snow: .25, snowCol: '#f6c5bd' }); hill(c, 1010, 20, .006, 1, p[4]); march(c, t, 30, 1010, 20, .006, 1, 22, .3, 58, 0, 0);
      hill(c, 1130, 24, .005, 3, shade(p[4], .1)); march(c, t, 48, 1130, 24, .005, 3, 18, .5, 88, 0, 40); hill(c, 1290, 24, .0046, 5, shade(p[3], .06));
      const e = prog(t, word(3, 5) - .25, word(3, 5) + .5), gy = x => hillY(x, 1290, 24, .0046, 5) + 12; if (e <= 0) march(c, t, 70, 1290, 24, .0046, 5, 12, .84, 142, 0, 90); else { c.globalAlpha = 1 - e; march(c, t, 70, 1290, 24, .0046, 5, 12, .84, 142, 0, 90); c.globalAlpha = 1; for (let i = 3; i >= 0; i--) { const x = lerp(-420, 860, easeOut(e)) - i * 430 + (t - word(3, 5)) * 60; elephant(c, x, gy(x), .98, { walk: t * 4.2 + i * 1.3, tower: i % 2 === 1, trunk: i === 0 ? io(t, word(3, 7), word(3, 8) + .2) : 0, cloth: [RED, '#7a4a9c', '#c98a1d', GREEN][i], rider: { ...TROOP(i), item: i % 2 ? null : 'flag', shield: null } }); } }
      hill(c, 1500, 30, .005, 1.4, p[5]); c.restore();
      if (e > 0 && up < .3) stamp(c, 'ALMOST 40', W / 2, 330, prog(t, word(3, 5), word(3, 5) + .16), RED, -.05, 110);
    } else if (k === 4) {
      const p = PAL.storm, sh = Math.sin(t * 31) * 3; sky(c, p); c.save(); c.translate(sh, 0); peaks(c, 41, 1080, 560, 340, p[2], { snow: .5, x: a * 30 }); hill(c, 1240, 40, .006, 2, '#c3cfe0', { edge: .5 }); const gy = x => hillY(x, 1240, 40, .006, 2) + 14; c.save(); c.translate(560 + a * 40, gy(560)); c.rotate(.05); elephant(c, 0, 0, 1.35, { walk: t * 2.6, rider: { ...TROOP(2), item: null, shield: null, face: 'sad' } }); c.restore(); person(c, 190 + a * 34, gy(190), 1.15, { ...TROOP(2), walk: t * 5, face: 'sad', cape: '#5c5148' }); person(c, 40 + a * 34, gy(40), 1.1, { ...TROOP(1), walk: t * 5 + 1, face: 'sad', cape: '#6e4a30' });
      hill(c, 1420, 50, .005, .5, '#eef3fb', { edge: .7, grad: .04 }); c.restore(); snowfall(c, t, 1, 900); snowfall(c, t + 5, 1, 1300); c.fillStyle = 'rgba(235,242,252,.18)'; c.fillRect(0, 0, W, H);
    } else if (k === 5) {
      const p = PAL.day; sky(c, ['#4b7fb0', '#dcecf2']); cloud(c, 820, 1000 - a * 20, 1.5, .8); cloud(c, 940, 1330 - a * 30, 1.9, .9); peaks(c, 52, 1500, 700, 420, '#9fb6cf', { snow: .4, x: a * 10 }); cloud(c, 700, 1560 - a * 30, 2, .95);
      sheet(c, c => { c.moveTo(-60, -60); c.lineTo(180, -60); c.lineTo(240, 420); c.lineTo(330, 760); c.lineTo(700, 806); c.lineTo(690, 850); c.lineTo(610, 1010); c.lineTo(640, 1240); c.lineTo(540, 1500); c.lineTo(600, H + 60); c.lineTo(-60, H + 60); c.closePath(); }, '#8d7f8c', { y0: 0, y1: 1700 });
      c.fillStyle = '#0a061422'; for (const q of [[[330, 760], [420, 1000], [330, 1250], [470, 1500], [200, 1600], [120, 1000]], [[240, 420], [330, 760], [160, 700], [60, 300]]]) { c.beginPath(); q.forEach(v => c.lineTo(...v)); c.fill(); } c.fillStyle = '#eef3fb'; c.beginPath(); c.moveTo(326, 752); c.lineTo(702, 800); c.lineTo(696, 822); c.lineTo(334, 784); c.fill();
      c.save(); c.rotate(.0); for (let i = 0; i < 3; i++) person(c, 372 + i * 62 + a * 16, 780 + i * 8, .5, { ...TROOP(i), walk: t * 5 + i, face: 'wow' }); elephant(c, 604 + a * 10, 806, .5, { walk: t * 2, trunk: .6, rider: null }); c.restore();
      for (let i = 0; i < 7; i++) { const f = (a * 1.5 + i * .19) % 1.4, y = 820 + f * f * 900; c.save(); c.translate(690 + f * (70 + i * 14), y); c.rotate(f * 7 + i); c.fillStyle = '#6d6070'; c.beginPath(); for (let j = 0; j < 6; j++) c.lineTo(Math.cos(j) * (14 + i * 3), Math.sin(j) * (12 + i * 3)); c.fill(); c.restore(); }
    } else if (k === 6) {
      const p = PAL.dusk, sh = Math.sin(t * 40) * 6 * (1 - prog(a, .1, .5)); sky(c, ['#5a1f2e', '#f08a4b'], [540, 620, 170, '#ffd9a0']); c.save(); c.translate(sh, 0); peaks(c, 61, 1150, 420, 300, '#7d3a4c', { x: a * 10 });
      sheet(c, c => { c.moveTo(-60, H + 60); c.lineTo(-60, 760); c.lineTo(200, 820); c.lineTo(330, 900); c.lineTo(390, 1300); c.lineTo(470, H + 60); c.closePath(); }, '#4a2236'); sheet(c, c => { c.moveTo(W + 60, H + 60); c.lineTo(W + 60, 700); c.lineTo(860, 790); c.lineTo(730, 880); c.lineTo(690, 1300); c.lineTo(620, H + 60); c.closePath(); }, '#4a2236');
      const foe = { robe: '#4f6b3c', hat: 'hood', hatCol: '#37402b', skin: '#d9a273', face: 'angry', beard: '#7a4a24', still: true, arm: 1 }; for (const [x, y, f, i] of [[70, 800, 0, 0], [240, 850, 0, 1], [1010, 745, 1, 2], [830, 815, 1, 3]]) person(c, x, y - Math.abs(Math.sin(t * 7 + i)) * 14, 1.05, { ...foe, flip: !!f, item: i % 2 ? 'torch' : 'spear' });
      for (let i = 0; i < 6; i++) { const f = clamp(a * 1.1 - i * .12, 0, 2), s = i % 2 ? 1 : -1; if (f > 0) { c.save(); c.translate(540 + s * (260 - f * 190), 840 + f * f * 560); c.rotate(f * 6 * s); c.fillStyle = '#8d6a72'; c.strokeStyle = '#c99aa0'; c.lineWidth = 5; c.beginPath(); for (let j = 0; j < 7; j++) c.lineTo(Math.cos(j * .9) * (40 + i * 5), Math.sin(j * .9) * (36 + i * 4)); c.closePath(); c.fill(); c.stroke(); c.restore(); } }
      for (let i = 0; i < 3; i++) person(c, 470 + i * 72, 1420, .62, { ...TROOP(i), item: null, face: 'wow', arm: 1, walk: t * 14 + i }); c.restore();
    } else if (k === 7) {
      c.fillStyle = '#e8d6ae'; c.fillRect(0, 0, W, H); peaks(c, 71, 420, 260, 260, '#cdb88c', { snow: .3 }); c.fillStyle = '#e8d6ae'; c.globalAlpha = .75; c.fillRect(0, 380, W, H); c.globalAlpha = 1; const r = rng(17), order = [...Array(40)].map((_, i) => [r(), i]).sort((u, v) => u[0] - v[0]).map(v => v[1]), gone = new Set(order.slice(0, 17));      // 17 of 40 = 43%
      for (let i = 0; i < 40; i++) { const x = 130 + i % 8 * 118, y = 640 + Math.floor(i / 8) * 172, d = order.indexOf(i), f = gone.has(i) ? prog(t, word(7, 6) + d * .055, word(7, 6) + d * .055 + .35) : 0; c.save(); c.globalAlpha = 1 - f * .86; if (f > 0) { c.translate(x, y); c.rotate(f * 1.35 * (i % 2 ? 1 : -1)); c.translate(-x, -y); } person(c, x, y, .62, { ...TROOP(i), still: true, face: f > 0 ? 'sad' : 'calm' }); c.restore(); }
      stamp(c, 'NEARLY HALF', W / 2, 320, prog(t, word(7, 7), word(7, 7) + .16), RED, -.05, 104);
    } else if (k === 8) {
      const p = PAL.spring, z = lerp(1.12, 1, easeOut(prog(a, 0, 1.9))); sky(c, p, [760, 520, 130, '#fff6cf']); cloud(c, 250 + a * 20, 360, 1.1, .9); cloud(c, 900 + a * 12, 280, .8, .8); c.save(); c.translate(540, 1000); c.scale(z, z); c.translate(-540, -1000);
      peaks(c, 82, 900, 200, 280, '#a5c3c9', { snow: .3 }); hill(c, 900, 30, .006, 1, p[2]); hill(c, 990, 36, .005, 3, p[3]); const r = rng(6); for (let i = 0; i < 16; i++) { const x = r() * W, y = 970 + r() * 190, s = .5 + r() * .5; at(c, x, y, s, 0, c => { c.fillStyle = '#2f5d3b'; c.beginPath(); c.ellipse(0, -60, 19, 66, 0, 0, 7); c.fill(); c.fillStyle = '#ffffff1c'; c.beginPath(); c.ellipse(-6, -66, 8, 48, 0, 0, 7); c.fill(); }); } at(c, 860, 1030, 1, 0, c => { for (const [x, w, h] of [[-70, 60, 70], [0, 80, 100], [84, 56, 64]]) { c.fillStyle = '#fbf0da'; c.fillRect(x - w / 2, -h, w, h); c.fillStyle = '#d0653c'; c.beginPath(); c.moveTo(x - w / 2 - 10, -h); c.lineTo(x, -h - 36); c.lineTo(x + w / 2 + 10, -h); c.fill(); } });
      hill(c, 1310, 30, .0045, 5.6, p[5]); const gy = x => hillY(x, 1310, 30, .0045, 5.6) + 14; elephant(c, 330, gy(330), 1.3, { walk: Math.sin(t) * .4, trunk: io(t, word(8, 3), word(8, 4) + .1) }); person(c, 730, gy(730), 1.95, { ...HANN, still: true, item: 'flag', itemCol: RED, arm: io(t, word(8, 3), word(8, 4)), face: 'smile' }); c.restore();
      stamp(c, 'ITALY', 300, 330, prog(t, word(8, 4), word(8, 4) + .16), GREEN, -.06, 130);
    } else {
      const pr = view(fly({ lon: 12, lat: 42.5, zoom: 13 }, { lon: 12.4, lat: 42.1, zoom: 15.5 }, prog(a, 0, 4))); drawMap(c, pr, MAP, { zoom: 14, borders: false }); mapPeaks(c, pr, 1.25); const rome = pr([12.5, 41.9]); pin(c, rome[0], rome[1], 1.1, BLUE); label(c, 'ROME', rome[0] - 110, rome[1] + 10, 50, INK, PAPER);
      const loop = [[7.7, 45.1], [9.7, 45], [11.3, 43.8], [12.1, 43.2], [13.9, 42.5], [15.2, 41.5], [16.1, 41.3], [14.6, 41.1], [16.6, 40.6], [17, 39.4]], p = io(t, B(9) + .2, line(9).end + .2), e = route(c, pr, loop, p, RED, 13, [30, 20]); if (e) elephant(c, e[0], e[1] + 20, .36, { walk: t * 7, rider: { ...HANN, still: true } });
      const y = Math.round(lerp(1, 15, io(t, word(9, 2), word(9, 9)))); stamp(c, y + (y === 1 ? ' YEAR' : ' YEARS'), W / 2, 330, prog(t, word(9, 2), word(9, 2) + .16), RED, -.05, 116);
    }
    if (k > 0 && a < .14 && ![5, 6].includes(k)) { c.globalAlpha = 1 - a / .14; c.fillStyle = PAPER; c.fillRect(0, 0, W, H); c.globalAlpha = 1; }
    S.finish(c); S.captions(c, t, gs);
  },
};
