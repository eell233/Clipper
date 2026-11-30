// Six spreads: page art + pop-up pieces + mechanisms
import * as THREE from 'three';
import * as A from './art.js';
import * as M from './myart.js';
import { cv, paperFill, INK, GRAIN, smoothOpen } from './paper.js';
import { mulberry, seg, back, ss, eio, TAU, lerp } from './lib.js';
import { BW, BD, texOf } from './book.js';
import { cutMesh, thread } from './cutmesh.js';
import { TURNS, T } from './story.js';

const PW = 2048, PH = Math.round(2048 * BD / BW);
const gx = xm => (xm / BW + .5) * PW, gz = zm => zm / BD * PH;

export const RISE = [0.6, ...TURNS.map(tr => tr[1] - .9)];
export const FOLD = [...TURNS.map(tr => tr[0]), T.ending];
export const WALLPOS = [[0, .165], [0, .165], [0, .165], [0, .17], [.115, .195], [0, .19]];

// ---------- page art ----------
function page(fn) { const c = cv(PW, PH), x = c.getContext('2d'); fn(x); x.save(); x.globalAlpha = .7; x.fillStyle = x.createPattern(GRAIN, 'repeat'); x.fillRect(0, 0, PW, PH); x.restore(); return c; }
function grad(x, stops) { const g = x.createLinearGradient(0, 0, 0, PH); stops.forEach(([o, c]) => g.addColorStop(o, c)); x.fillStyle = g; x.fillRect(0, 0, PW, PH); }
function stripes(x, n, a, vertical) { for (let i = 0; i < n; i++) { x.fillStyle = i % 2 ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${a * .5})`; if (vertical) x.fillRect(PW * i / n, 0, PW / n, PH); else x.fillRect(0, PH * i / n, PW, PH / n); } }
function hand(x, text, px, py, size, col, rot = 0, font = 'Lilita One') { x.save(); x.translate(px, py); x.rotate(rot); x.font = `${size}px "${font}"`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = col; x.fillText(text, 0, 0); x.restore(); }
function grid(x, step, col, lw) { x.strokeStyle = col; x.lineWidth = lw; for (let i = 0; i < PW; i += step) { x.beginPath(); x.moveTo(i, 0); x.lineTo(i, PH); x.stroke(); } for (let j = 0; j < PH; j += step) { x.beginPath(); x.moveTo(0, j); x.lineTo(PW, j); x.stroke(); } }

export function pages() {
  const P = {};
  // 0 workshop: cork board + craft table (ochre family)
  P.sky0 = page(x => {
    paperFill(x, PW, PH, '#d8a765', 11, .1);
    const R = mulberry(4); for (let i = 0; i < 900; i++) { x.fillStyle = `rgba(${R() < .5 ? '120,70,30' : '255,230,190'},${.12 + R() * .15})`; x.beginPath(); x.arc(R() * PW, R() * PH, 2 + R() * 4, 0, TAU); x.fill(); }
    x.strokeStyle = 'rgba(80,45,20,.5)'; x.lineWidth = 6; x.setLineDash([18, 14]); x.beginPath(); x.moveTo(PW * .05, PH * .2); x.bezierCurveTo(PW * .3, PH * .1, PW * .6, PH * .35, PW * .95, PH * .18); x.stroke(); x.setLineDash([]);
  });
  P.ground0 = page(x => {
    paperFill(x, PW, PH, '#e9c48c', 12, .07); grid(x, 64, 'rgba(150,100,50,.18)', 3);
    x.strokeStyle = 'rgba(70,72,82,.4)'; x.lineWidth = 5; x.strokeRect(gx(-.07), gz(.1), gx(.07) - gx(-.07), gz(.22) - gz(.1));
    hand(x, 'fort goes here →', gx(-.14), gz(.25), 60, 'rgba(70,72,82,.55)', -.05, 'IM Fell English');
  });
  // 1 stage: red velvet + boards (red/gold family)
  P.sky1 = page(x => {
    grad(x, [[0, '#4a0f18'], [.6, '#7a1a26'], [1, '#9a2a30']]); stripes(x, 24, .05, true);
    const g = x.createRadialGradient(PW * .5, PH * .62, 0, PW * .5, PH * .62, PW * .32); g.addColorStop(0, 'rgba(255,230,160,.55)'); g.addColorStop(1, 'rgba(255,230,160,0)'); x.fillStyle = g; x.fillRect(0, 0, PW, PH);
    const R = mulberry(7); for (let i = 0; i < 40; i++) { const px = R() * PW, py = R() * PH * .5; x.fillStyle = 'rgba(255,207,63,.7)'; x.beginPath(); for (let k = 0; k < 10; k++) { const a = -Math.PI / 2 + k / 10 * TAU, r = (k % 2 ? 5 : 13); x.lineTo(px + Math.cos(a) * r, py + Math.sin(a) * r); } x.fill(); }
  });
  P.ground1 = page(x => {
    grad(x, [[0, '#8a5a34'], [1, '#a8703f']]); x.strokeStyle = 'rgba(60,35,15,.5)'; x.lineWidth = 5;
    for (let j = 0; j < PH; j += 70) { x.beginPath(); x.moveTo(0, j); x.lineTo(PW, j); x.stroke(); const R = mulberry(j); for (let k = 0; k < 4; k++) { const px = R() * PW; x.beginPath(); x.moveTo(px, j); x.lineTo(px, j + 70); x.stroke(); } }
    const g = x.createRadialGradient(PW * .5, gz(.16), 0, PW * .5, gz(.16), PW * .22); g.addColorStop(0, 'rgba(255,235,170,.45)'); g.addColorStop(1, 'rgba(255,235,170,0)'); x.fillStyle = g; x.fillRect(0, 0, PW, PH);
  });
  // 2 blueprint (blue family)
  P.sky2 = page(x => {
    grad(x, [[0, '#1f4f8f'], [1, '#2a64a8']]); grid(x, 48, 'rgba(255,255,255,.12)', 2); grid(x, 240, 'rgba(255,255,255,.22)', 3);
    x.strokeStyle = 'rgba(255,255,255,.6)'; x.lineWidth = 5;
    x.strokeRect(PW * .12, PH * .25, PW * .22, PH * .3); x.beginPath(); x.moveTo(PW * .12, PH * .55); x.lineTo(PW * .34, PH * .25); x.stroke();
    x.beginPath(); x.moveTo(PW * .62, PH * .55); x.lineTo(PW * .88, PH * .55); x.lineTo(PW * .88, PH * .28); x.closePath(); x.stroke();
    hand(x, 'v2?', PW * .23, PH * .66, 70, 'rgba(255,255,255,.6)', -.04, 'IM Fell English');
    hand(x, 'ramp!', PW * .76, PH * .66, 70, 'rgba(255,255,255,.6)', .03, 'IM Fell English');
  });
  P.ground2 = page(x => { grad(x, [[0, '#24589a'], [1, '#2e6bb0']]); grid(x, 48, 'rgba(255,255,255,.12)', 2); grid(x, 240, 'rgba(255,255,255,.22)', 3); });
  // 3 storm (violet / green family)
  P.sky3 = page(x => {
    grad(x, [[0, '#2a1d4f'], [.55, '#5a3f8f'], [1, '#9a78c0']]);
    const R = mulberry(17); x.fillStyle = 'rgba(255,255,255,.08)'; for (let i = 0; i < 9; i++) { const cx = R() * PW, cy = PH * (.15 + R() * .5), w = 200 + R() * 300; for (let k = 0; k < 5; k++) { x.beginPath(); x.ellipse(cx + (k - 2) * w * .22, cy - Math.sin(k / 4 * Math.PI) * w * .12, w * .2, w * .13, 0, 0, TAU); x.fill(); } }
    x.fillStyle = '#3d5a3a'; x.beginPath(); x.moveTo(0, PH); for (let i = 0; i <= 12; i++) x.lineTo(PW * i / 12, PH * (.8 + Math.sin(i * 1.7) * .05)); x.lineTo(PW, PH); x.fill();
  });
  P.ground3 = page(x => { grad(x, [[0, '#3f6a44'], [1, '#56844f']]); stripes(x, 8, .05); const R = mulberry(5); for (let i = 0; i < 160; i++) { x.fillStyle = 'rgba(30,50,30,.35)'; x.beginPath(); x.arc(R() * PW, R() * PH, 4 + R() * 6, 0, TAU); x.fill(); } });
  // 4 calendar (cream + red accents)
  P.sky4 = page(x => {
    paperFill(x, PW, PH, '#f5eedc', 41, .05);
    const cols = [['JULY', '#e8a33a'], ['AUGUST', '#e8413a'], ['SEPTEMBER', '#3fa1de']];
    cols.forEach(([m, c], i) => {
      const x0 = PW * (.04 + i * .32), w = PW * .29; x.fillStyle = c; x.fillRect(x0, PH * .1, w, PH * .12);
      hand(x, m, x0 + w / 2, PH * .16, 80, '#fffaf0'); x.strokeStyle = 'rgba(70,72,82,.35)'; x.lineWidth = 3;
      for (let r = 0; r < 5; r++) for (let k = 0; k < 7; k++) x.strokeRect(x0 + k * w / 7, PH * (.24 + r * .12), w / 7, PH * .12);
      x.strokeStyle = 'rgba(200,50,40,.65)'; x.lineWidth = 7;
      for (let r = 0; r < 5; r++) for (let k = 0; k < 7; k++) { if (i === 0 && (r < 3 || (r === 3 && k < 2))) continue; if (i === 2 && (r > 3 || (r === 3 && k > 4))) continue; const cx = x0 + (k + .5) * w / 7, cy = PH * (.3 + r * .12); x.beginPath(); x.moveTo(cx - 30, cy - 30); x.lineTo(cx + 30, cy + 30); x.moveTo(cx + 30, cy - 30); x.lineTo(cx - 30, cy + 30); x.stroke(); }
    });
  });
  P.ground4 = page(x => { paperFill(x, PW, PH, '#efe4c8', 43, .06); grid(x, 64, 'rgba(70,72,82,.12)', 3); });
  // 5 island: sea with a painted island (turquoise family)
  P.sky5 = page(x => { grad(x, [[0, '#4fb3ea'], [.75, '#bfe9fa'], [1, '#e6f8fb']]); const R = mulberry(12); x.fillStyle = 'rgba(255,255,255,.75)'; for (let i = 0; i < 6; i++) { const cx = R() * PW, cy = PH * (.12 + R() * .35), w = 200 + R() * 260; for (let k = 0; k < 5; k++) { x.beginPath(); x.ellipse(cx + (k - 2) * w * .22, cy - Math.sin(k / 4 * Math.PI) * w * .12, w * .2, w * .13, 0, 0, TAU); x.fill(); } } });
  P.ground5 = page(x => {
    grad(x, [[0, '#3aa7d8'], [1, '#2f8fc8']]);
    const R = mulberry(31); x.strokeStyle = 'rgba(255,255,255,.3)'; x.lineWidth = 6; x.lineCap = 'round';
    for (let i = 0; i < 70; i++) { const px = R() * PW, py = R() * PH; x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + 30, py - 16, px + 60, py); x.stroke(); }
    const isl = (s, col, lw) => { x.beginPath(); const n = 40; for (let i = 0; i <= n; i++) { const a = i / n * TAU, r = (1 + .12 * Math.sin(a * 3 + 1) + .07 * Math.sin(a * 5)) * s; x.lineTo(gx(0) + Math.cos(a) * r * 1.45, gz(.16) + Math.sin(a) * r); } x.closePath(); x.fillStyle = col; x.fill(); if (lw) { x.lineWidth = lw; x.strokeStyle = INK; x.stroke(); } };
    isl(420, '#f0d38a', 10); isl(350, '#7cc65c', 8);
    x.strokeStyle = 'rgba(60,110,50,.6)'; x.lineWidth = 6; for (let i = 0; i < 60; i++) { const a = R() * TAU, r = R() * 300; const px = gx(0) + Math.cos(a) * r * 1.3, py = gz(.16) + Math.sin(a) * r * .9; x.beginPath(); x.moveTo(px - 8, py); x.lineTo(px - 2, py - 16); x.moveTo(px + 4, py); x.lineTo(px + 6, py - 20); x.stroke(); }
    pathLine(x, [[gx(-.12), gz(.12)], [gx(-.04), gz(.2)], [gx(.06), gz(.15)], [gx(.13), gz(.21)]]);
  });
  return P;
}
function pathLine(x, pts) { x.lineCap = 'round'; x.lineJoin = 'round'; x.beginPath(); smoothOpen(x, pts); x.lineWidth = 60; x.strokeStyle = '#d6b877'; x.stroke(); x.beginPath(); smoothOpen(x, pts); x.lineWidth = 44; x.strokeStyle = '#ecd49a'; x.stroke(); }

// ---------- pop-up pieces ----------
function popper(list, spread, parent, item, x, y, z, o = {}) {
  const g = new THREE.Group(); g.position.set(x, y, z);
  const m = cutMesh(item, o); if (o.ry) m.rotation.y = o.ry; if (o.mz) m.position.z = o.mz;
  g.add(m); parent.add(g);
  const rec = { g, m, spread, d: o.d ?? (.3 - z) * 1.0, dir: o.dir ?? (z > .15 ? 1 : -1), sway: o.sway || 0, ph: x * 40, t0: o.t0, tf: o.tf, keep: o.keep };
  list.push(rec); return rec;
}
export function riseOf(r, t) {
  const t0 = r.t0 ?? (RISE[r.spread] + r.d), tf = r.tf ?? (FOLD[r.spread] + (.3 - r.g.position.z) * .5);
  return Math.min(back(seg(t, t0, t0 + .5), 1.7), 1 - ss(seg(t, tf, tf + .4)));
}
export function updatePops(L, t) {
  for (const r of L) {
    const k = riseOf(r, t);
    r.g.visible = k > .002; r.k = k; if (!r.g.visible) continue;
    r.g.rotation.x = r.dir * (Math.PI / 2) * (1 - k);
    if (r.sway) r.m.rotation.z = Math.sin(t * 1.6 + r.ph) * r.sway * k;
  }
}

export function buildSets(book) {
  const L = [], S = book.stage, K = book.sky, ex = {};
  // a fort around the hero wall
  const fort = (s, x0, z0, seed) => {
    popper(L, s, S, M.wall(.09, .038, seed), x0, 0, z0 - .05);
    popper(L, s, S, M.wall(.048, .034, seed + 1, { planks: 3 }), x0 - .062, 0, z0 - .025, { ry: .75 });
    popper(L, s, S, M.wall(.048, .034, seed + 2, { planks: 3 }), x0 + .062, 0, z0 - .025, { ry: -.75 });
  };
  // ===== 0: the game jam =====
  fort(0, 0, .165, 3);
  popper(L, 0, S, M.ramp(.045, .032), .085, 0, .19);
  popper(L, 0, S, M.crate(.03, 1), -.15, 0, .07); popper(L, 0, S, M.crate(.024, 2, '#d8aa6a'), -.12, 0, .095);
  popper(L, 0, S, M.toolbox(.04), .16, 0, .1);
  popper(L, 0, S, M.flag('2011', .032), -.1, 0, .215, { sway: .04 });
  ex.notes = [];
  for (const [txt, col, x, y, r, d] of [['GAME\nJAM', '#fff07a', -.165, .1, -.08, 0], ['build\na fort', '#9fe3ff', .165, .11, .05, .9], ['...then\nhold it!', '#ffb3c8', .175, .055, -.04, 1.5]]) {
    const g = new THREE.Group(); g.add(cutMesh(M.note(.06, txt, col, r))); g.position.set(x, y, .004); K.add(g); ex.notes.push({ g, d });
  }
  // title sign on strings
  { const g = new THREE.Group(), it = M.hangSign(.2, 'How Fortnite', 'Was Made'); g.add(cutMesh(it)); const th = thread(.4), th2 = thread(.4); th.position.set(-.076, -.004, -.001); th2.position.set(.076, -.006, -.001); g.add(th, th2); g.position.set(0, .4, .03); K.add(g); ex.title = g; }

  // ===== 1: the stage =====
  popper(L, 1, S, M.curtain(.1, .19), -.17, 0, .02, { d: 0 }); popper(L, 1, S, M.curtain(.1, .19, true), .17, 0, .02, { d: 0 });
  fort(1, 0, .165, 7);
  popper(L, 1, S, M.audience(.46, .034), 0, 0, .29, { d: .5, dir: 1 });
  popper(L, 1, S, M.flag('DEC 2011', .034, '#ffcf3f'), .12, 0, .22, { sway: .04 });
  { // spotlight beam
    const geo = new THREE.CylinderGeometry(.012, .07, .34, 32, 1, true); geo.translate(0, .17, 0);
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: new THREE.Color(1.0, .85, .55), transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }));
    m.position.set(0, 0, .15); m.rotation.x = Math.PI; m.position.y = .34; S.add(m); ex.beam = m;
  }

  // ===== 2: rebuilding =====
  ex.drafts = [0, 1, 2].map(i => popper(L, 2, S, M.sketchWall(.05, .036, i), [-.08, .08, -.03][i], 0, [.12, .12, .085][i], { t0: 16.3 + i * .45, tf: 17.9 + i * .5 }));
  ex.gear = popper(L, 2, S, M.gear(.022), -.12, .024, .1, { t0: T.engine - .2 });
  ex.palette = popper(L, 2, S, M.palette(.05), .12, 0, .1, { t0: T.art - .2 });
  ex.plan = popper(L, 2, S, M.clipboard(.04), .04, 0, .07, { t0: T.plan - .2 });
  ex.balls = [0, 1, 2].map(i => { const g = new THREE.Group(), r = .011 + i * .002; const m = cutMesh(M.paperBall(r, 5 + i)); m.position.y = r; g.add(m); S.add(g); return { g, m, r, x1: [.07, .12, .17][i], t0: 18.4 + i * .7 }; });

  // ===== 3: Save the World, the storm =====
  for (let i = 0; i < 7; i++) popper(L, 3, S, A.pine(.09 + (i % 3) * .015, '#2f5a48', '#22443a', 300 + i), -.2 + i * .066, 0, .012 + (i % 2) * .006, { sway: .02 });
  fort(3, 0, .17, 11);
  popper(L, 3, S, M.wall(.05, .034, 14, { planks: 3 }), -.13, 0, .16, { ry: .2 });
  popper(L, 3, S, M.ramp(.045, .032, 15), .12, 0, .15);
  popper(L, 3, S, M.flag('JUL 2017', .034, '#7a62b8'), -.16, 0, .225, { sway: .05 });
  ex.storm = [];
  for (const [x, w, d] of [[-.04, .22, 0], [.14, .14, .4], [-.17, .12, .7]]) { const g = new THREE.Group(); g.add(cutMesh(M.stormCloud(w, (x * 10) | 0))); const th = thread(.3); th.position.set(0, -.002, -.001); g.add(th); g.position.set(x, .5, .02 + d * .01); K.add(g); ex.storm.push({ g, d, y: .205 - d * .02 }); }

  // ===== 4: two months (pull-tab calendar) =====
  popper(L, 4, S, M.calStand(.1), -.03, 0, .12, { d: 0 });
  ex.cards = [];
  { const cal = new THREE.Group(); cal.position.set(-.03, .0795, .121); S.add(cal); ex.cal = cal;
    for (let i = 0; i < 9; i++) {
      const it = i < 8 ? M.weekCard(.084, i + 1) : M.cut(.084, .084 * .72, (x, W, H) => { x.beginPath(); x.rect(0, 0, W, H); x.fillStyle = '#fffaf0'; x.fill(); x.lineWidth = 9; x.strokeStyle = INK; x.stroke(); x.fillStyle = '#3fa1de'; x.fillRect(4, 4, W - 8, H * .26); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#fffaf0'; x.font = `700 ${Math.round(H * .17)}px Fredoka`; x.fillText('LAUNCH', W / 2, H * .15); x.fillStyle = INK; x.font = `${Math.round(H * .4)}px "Lilita One"`; x.fillText('SEP 26', W / 2, H * .63); }, { ay: 0 });
      const g = new THREE.Group(); const m = cutMesh(it); m.position.y = 0; g.add(m); g.position.z = (8 - i) * .0012; cal.add(g); ex.cards.push(g);
    }
  }
  popper(L, 4, S, M.crate(.03, 6), .17, 0, .1); popper(L, 4, S, M.toolbox(.036), -.16, 0, .2);
  popper(L, 4, S, M.wall(.048, .034, 21, { planks: 3 }), .15, 0, .15, { ry: -.3 });

  // ===== 5: the island =====
  popper(L, 5, S, M.islandBase(.34, .07, 3), 0, 0, .03);
  for (const [x, z, h, s] of [[-.12, .07, .06, 1], [.13, .075, .07, 2], [-.06, .11, .05, 3], [.17, .12, .045, 4]]) popper(L, 5, S, M.palm(h, s), x, 0, z, { sway: .04 });
  for (const [x, z, h, c] of [[.05, .1, .03, '#e8413a'], [-.15, .13, .026, '#3fa1de'], [.09, .13, .024, '#ffcf3f']]) popper(L, 5, S, M.hut(h, c), x, 0, z);
  popper(L, 5, S, M.flag('SEP 2017', .034, '#3fa1de'), -.09, 0, .23, { sway: .05 });
  { const g = new THREE.Group(), it = M.bus(.075); g.add(cutMesh(it)); const th = thread(.6), th2 = thread(.6); th.position.set(-.025, .03, -.001); th2.position.set(.025, .03, -.001); g.add(th, th2); S.add(g); ex.bus = g; }
  ex.chutes = [];
  { const R = mulberry(77); for (let i = 0; i < 14; i++) { const g = new THREE.Group(); g.add(cutMesh(M.parachutist(.03, i))); S.add(g); const a = R() * TAU, r = .02 + R() * .085; ex.chutes.push({ g, x: Math.cos(a) * r * 1.4, z: .16 + Math.sin(a) * r * .85, t0: T.players - .6 + R() * 3.4, x0: (R() - .5) * .2, ph: R() * 9 }); } }
  { // storm ring (canvas redrawn when the circle shrinks)
    const c = cv(1024, Math.round(1024 * BD / BW)), tex = texOf(c);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(BW - .006, BD - .004), new THREE.MeshStandardMaterial({ map: tex, transparent: true, depthWrite: false, roughness: .9 }));
    m.rotation.x = -Math.PI / 2; m.position.set(0, .0012, BD / 2); m.receiveShadow = true; S.add(m);
    let lastR = -1;
    ex.ring = { m, set(r, a) { m.visible = a > .01; m.material.opacity = a; const q = Math.round(r * 400) / 400; if (q === lastR) return; lastR = q; const x = c.getContext('2d'), w = c.width, h = c.height, cx = w / 2, cy = .16 / BD * h, rp = q / BW * w; x.clearRect(0, 0, w, h); x.fillStyle = 'rgba(122,98,184,.62)'; x.fillRect(0, 0, w, h); x.globalCompositeOperation = 'destination-out'; x.beginPath(); x.ellipse(cx, cy, rp, rp, 0, 0, TAU); x.fill(); x.globalCompositeOperation = 'source-over'; x.beginPath(); x.ellipse(cx, cy, rp, rp, 0, 0, TAU); x.lineWidth = 10; x.strokeStyle = '#fffdf7'; x.stroke(); x.lineWidth = 4; x.strokeStyle = INK; x.stroke(); tex.needsUpdate = true; } };
  }

  // ===== the hero wall: rises in every spread, folds at every turn, stays at the end =====
  const wg = new THREE.Group(); wg.add(cutMesh(M.wall(.056, .04, 1, { planks: 4 }))); S.add(wg); ex.wall = wg;
  return { L, ex };
}
export function wallState(t) {
  // [k (0..1 standing), spread]
  let best = 0, sp = 0;
  for (let s = 0; s < RISE.length; s++) {
    const t0 = s === 0 ? T.wallUp : RISE[s] - .1, tf = s < TURNS.length ? TURNS[s][0] + .1 : 1e9;
    const k = Math.min(back(seg(t, t0, t0 + .45), 1.9), 1 - ss(seg(t, tf, tf + .35)));
    if (t >= t0 - .01 && k >= best) { best = k; sp = s; }
  }
  return [best, sp];
}
