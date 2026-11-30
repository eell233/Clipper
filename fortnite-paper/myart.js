// Original paper art for this film: builder, wall, fort parts, stage, storm, calendar, bus, island, parachutists
import { mulberry, TAU, clamp } from './lib.js';
import { cv, finishCut, sh, blob, smoothOpen, crescent, paperFill, INK, rr } from './paper.js';
import { cut, PPM } from './art.js';

const LW = 9, LW2 = 5;

// ============ The builder (flat cut-paper actor) ============
export const BU_W = 640, BU_H = 940;
export const SUITS = [
  { hat: '#ffc83a', hatS: '#e09a1c', suit: '#3f8fd8', suitS: '#2a6aa8', skin: '#f6cfa3', skinS: '#e0a978' },
  { hat: '#ff7a4a', hatS: '#d8532a', suit: '#5bb45a', suitS: '#3f8a40', skin: '#c98f62', skinS: '#a86f45' },
  { hat: '#ffffff', hatS: '#d9d2c4', suit: '#b56fd8', suitS: '#8a4cb0', skin: '#8a5a3c', skinS: '#6a4128' },
  { hat: '#5ad0e8', hatS: '#36a6c0', suit: '#e8564a', suitS: '#b83a30', skin: '#ffe0c0', skinS: '#efb893' },
];
function eye(x, ex, ey, p) {
  const { eyes = 'open', blink = 0 } = p;
  x.lineCap = 'round'; x.strokeStyle = INK;
  if (eyes === 'happy') { x.beginPath(); x.moveTo(ex - 24, ey + 6); x.quadraticCurveTo(ex, ey - 32, ex + 24, ey + 6); x.lineWidth = 11; x.stroke(); return; }
  if (blink > .85) { x.beginPath(); x.moveTo(ex - 22, ey); x.quadraticCurveTo(ex, ey + 12, ex + 22, ey); x.lineWidth = 10; x.stroke(); return; }
  const big = eyes === 'wide' ? 1.2 : 1;
  x.beginPath(); x.ellipse(ex, ey, 22 * big, 40 * big * (1 - blink * .9), 0, 0, TAU); x.fillStyle = INK; x.fill();
  x.beginPath(); x.ellipse(ex - 7, ey - 14 * big, 8, 12, -.2, 0, TAU); x.fillStyle = '#fff'; x.fill();
}
function arm(x, sx, sy, ang, C, hammer) {
  x.save(); x.translate(sx, sy); x.rotate(ang);
  rr(x, -20, -10, 40, 130, 20); sh(x, C.suit, LW2 + 1);
  if (hammer) {
    x.save(); x.translate(0, 140); x.rotate(-1.35);
    rr(x, -10, -150, 20, 170, 6); sh(x, '#b0773e', LW2);
    rr(x, -48, -178, 96, 44, 8); sh(x, '#9aa3ad', LW2);
    x.restore();
  }
  x.beginPath(); x.arc(0, 136, 28, 0, TAU); sh(x, C.skin, LW2 + 1);
  x.restore();
}
export function drawBuilder(x, p = {}) {
  const C = SUITS[p.suit || 0], { walk = 0, stride = 0, armL = .2, armR = .2, mouth = 'smile', hammer = true } = p;
  x.clearRect(0, 0, BU_W, BU_H);
  const W = cv(BU_W, BU_H), a = W.getContext('2d');
  const s = Math.sin(walk) * stride;
  // legs + boots
  for (const [hx, ang, lift] of [[275, s * .5, Math.max(0, -Math.sin(walk)) * stride * 14], [365, -s * .5, Math.max(0, Math.sin(walk)) * stride * 14]]) {
    a.save(); a.translate(hx, 760); a.rotate(ang);
    rr(a, -26, -10, 52, 110 - lift, 18); sh(a, C.suitS, LW2 + 1);
    blob(a, 14, 110 - lift, 50, 28, .03, 3); sh(a, '#6b4428', LW2 + 2);
    a.restore();
  }
  // body: overalls
  const body = () => { a.beginPath(); a.moveTo(232, 560); a.bezierCurveTo(212, 640, 214, 720, 226, 790); a.quadraticCurveTo(320, 812, 414, 790); a.bezierCurveTo(426, 720, 428, 640, 408, 560); a.closePath(); };
  crescent(a, body, C.suitS, 22, 0, C.suit); body(); sh(a, null, LW);
  rr(a, 268, 600, 104, 70, 10); sh(a, C.suitS, LW2);           // bib pocket
  a.beginPath(); a.arc(268, 590, 9, 0, TAU); a.arc(372, 590, 9, 0, TAU); a.fillStyle = '#ffd23f'; a.fill();
  // tool belt
  rr(a, 220, 715, 200, 26, 6); sh(a, '#8a5530', LW2);
  // arms (right arm holds the hammer)
  arm(a, 240, 590, armL, C, false);
  arm(a, 400, 590, -armR, C, hammer);
  // head
  const head = () => { a.beginPath(); a.ellipse(320, 400, 168, 158, 0, 0, TAU); };
  crescent(a, head, C.skinS, 26, 20, C.skin); head(); sh(a, null, LW + 1);
  a.beginPath(); a.ellipse(225, 460, 32, 20, 0, 0, TAU); a.ellipse(415, 460, 32, 20, 0, 0, TAU); a.fillStyle = 'rgba(255,110,110,.4)'; a.fill();
  eye(a, 268, 410, p); eye(a, 372, 410, p);
  a.lineCap = 'round'; a.strokeStyle = INK;
  if (mouth === 'open') { a.beginPath(); a.moveTo(290, 468); a.quadraticCurveTo(320, 528, 350, 468); a.closePath(); sh(a, '#8a2a2a', 7); }
  else if (mouth === 'o') { a.beginPath(); a.ellipse(320, 482, 16, 20, 0, 0, TAU); sh(a, '#8a2a2a', 7); }
  else if (mouth === 'worried') { a.beginPath(); a.moveTo(292, 488); a.quadraticCurveTo(320, 470, 348, 488); a.lineWidth = 9; a.stroke(); }
  else { a.beginPath(); a.moveTo(290, 470); a.quadraticCurveTo(320, 500, 350, 470); a.lineWidth = 9; a.stroke(); }
  // hard hat
  const hat = () => { a.beginPath(); a.moveTo(150, 330); a.bezierCurveTo(150, 170, 490, 170, 490, 330); a.closePath(); };
  crescent(a, hat, C.hatS, 24, 12, C.hat); hat(); sh(a, null, LW);
  rr(a, 128, 318, 384, 34, 16); sh(a, C.hatS, LW);
  rr(a, 304, 200, 32, 120, 12); sh(a, C.hatS, LW2);
  x.drawImage(finishCut(W, 16), 0, 0);
}

// ============ The wall: the film's hero piece ============
export function wall(wm, hm, seed = 1, o = {}) {
  return cut(wm, hm, (x, W, H) => {
    const R = mulberry(seed), n = o.planks ?? 4, ph = H / n;
    for (let i = 0; i < n; i++) {
      const y = i * ph, col = ['#d9a066', '#cf9558', '#e2ab72', '#c88d50'][(i + seed) % 4];
      const p = () => { x.beginPath(); x.moveTo(R() * 6, y + 3); x.lineTo(W - R() * 6, y + R() * 5); x.lineTo(W - R() * 4, y + ph - 2); x.lineTo(R() * 4, y + ph - R() * 3); x.closePath(); };
      crescent(x, p, '#b07540', 0, -14, col); p(); sh(x, null, LW2 + 2);
      x.strokeStyle = 'rgba(120,70,30,.45)'; x.lineWidth = 4; x.lineCap = 'round';
      for (let k = 0; k < 3; k++) { const yy = y + ph * (.3 + R() * .4), x0 = W * R() * .5; x.beginPath(); x.moveTo(x0, yy); x.quadraticCurveTo(x0 + W * .15, yy - 6, x0 + W * (.2 + R() * .25), yy); x.stroke(); }
      if (R() < .6) { const kx = W * (.15 + R() * .7), ky = y + ph * .5; x.beginPath(); x.ellipse(kx, ky, 14, 9, 0, 0, TAU); x.lineWidth = 4; x.strokeStyle = '#8a5a2a'; x.stroke(); }
    }
    // cross brace
    x.save(); x.beginPath(); x.moveTo(W * .08, H * .9); x.lineTo(W * .92, H * .1); x.lineWidth = 46; x.strokeStyle = INK; x.lineCap = 'round'; x.stroke(); x.lineWidth = 34; x.strokeStyle = '#b8793e'; x.stroke(); x.restore();
    for (const [u, v] of [[.06, .1], [.94, .1], [.06, .9], [.94, .9], [.5, .5]]) { x.beginPath(); x.arc(W * u, H * v, 9, 0, TAU); x.fillStyle = '#6a6f78'; x.fill(); }
  }, o);
}
// a sketchy graphite version (a rejected draft)
export function sketchWall(wm, hm, seed = 1) {
  return cut(wm, hm, (x, W, H) => {
    const R = mulberry(seed); x.fillStyle = '#f6f1e3'; x.fillRect(0, 0, W, H);
    x.strokeStyle = 'rgba(70,72,82,.75)'; x.lineCap = 'round';
    for (let k = 0; k < 2; k++) { x.lineWidth = 6 - k * 2; x.strokeRect(R() * 8, R() * 8, W - R() * 12, H - R() * 12); }
    for (let i = 1; i < 4; i++) { x.beginPath(); x.moveTo(R() * 10, H * i / 4 + R() * 6); x.lineTo(W - R() * 10, H * i / 4 + R() * 6); x.lineWidth = 4; x.stroke(); }
    x.beginPath(); x.moveTo(W * .1, H * .9); x.lineTo(W * .9, H * .12); x.lineWidth = 5; x.stroke();
    x.font = 'italic 70px "IM Fell English"'; x.fillStyle = 'rgba(200,60,50,.8)'; x.textAlign = 'center'; x.fillText(o2(seed), W * .5, H * .58);
  }, { border: 12 });
}
const o2 = s => ['v1?', 'v2', 'v3!'][s % 3];
// ramp (triangle wedge, side view)
export function ramp(wm, hm, seed = 2) {
  return cut(wm, hm, (x, W, H) => {
    const p = () => { x.beginPath(); x.moveTo(0, H); x.lineTo(W, H); x.lineTo(W, 0); x.closePath(); };
    crescent(x, p, '#b07540', 0, -20, '#d9a066'); p(); sh(x, null, LW);
    x.strokeStyle = 'rgba(120,70,30,.6)'; x.lineWidth = 5;
    for (let i = 1; i < 6; i++) { const u = i / 6; x.beginPath(); x.moveTo(W * u, H); x.lineTo(W * u, H * (1 - u)); x.stroke(); }
  });
}
// crate
export function crate(wm, seed = 3, col = '#c99a5e') {
  return cut(wm, wm * .8, (x, W, H) => {
    const p = () => { x.beginPath(); x.rect(0, 0, W, H); };
    crescent(x, p, '#a87a40', 22, 0, col); p(); sh(x, null, LW);
    x.strokeStyle = INK; x.lineWidth = LW2; x.strokeRect(14, 14, W - 28, H - 28);
    x.beginPath(); x.moveTo(18, 18); x.lineTo(W - 18, H - 18); x.moveTo(W - 18, 18); x.lineTo(18, H - 18); x.lineWidth = 8; x.stroke();
  });
}
// toolbox
export function toolbox(wm) {
  return cut(wm, wm * .6, (x, W, H) => {
    x.beginPath(); x.moveTo(W * .3, H * .32); x.lineTo(W * .32, H * .05); x.lineTo(W * .68, H * .05); x.lineTo(W * .7, H * .32); x.lineWidth = 16; x.strokeStyle = INK; x.stroke(); x.lineWidth = 8; x.strokeStyle = '#9aa3ad'; x.stroke();
    const p = () => { x.beginPath(); rr(x, 0, H * .3, W, H * .7, 14); };
    crescent(x, p, '#b8322a', 22, 0, '#e8463a'); rr(x, 0, H * .3, W, H * .7, 14); sh(x, null, LW);
    rr(x, W * .42, H * .5, W * .16, H * .12, 6); sh(x, '#d9d2c4', LW2);
  });
}
// pinned note (game-jam board)
export function note(wm, text, col = '#fff07a', rot = 0) {
  return cut(wm, wm * .8, (x, W, H) => {
    x.save(); x.translate(W / 2, H / 2); x.rotate(rot); x.translate(-W / 2, -H / 2);
    x.beginPath(); x.rect(W * .06, H * .08, W * .88, H * .84); sh(x, col, LW2);
    x.font = '600 ' + Math.round(H * .22) + 'px Fredoka'; x.fillStyle = INK; x.textAlign = 'center'; x.textBaseline = 'middle';
    const lines = text.split('\n'); lines.forEach((l, i) => x.fillText(l, W / 2, H * (.5 + (i - (lines.length - 1) / 2) * .26)));
    x.beginPath(); x.arc(W / 2, H * .14, H * .06, 0, TAU); sh(x, '#e8413a', 4);
    x.restore();
  }, { border: 10, ay: .5 });
}
// year flag on a cocktail stick
export function flag(text, hm = .03, col = '#e8413a') {
  return cut(hm * .9, hm, (x, W, H) => {
    rr(x, 8, 0, 14, H, 6); sh(x, '#d9b27a', 4);
    const p = () => { x.beginPath(); x.moveTo(22, H * .04); x.lineTo(W, H * .1); x.lineTo(W * .92, H * .26); x.lineTo(W, H * .42); x.lineTo(22, H * .44); x.closePath(); };
    p(); sh(x, col, LW2);
    x.font = '700 ' + Math.round(H * .25) + 'px Fredoka'; x.fillStyle = '#fffaf0'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 22 + (W * .9 - 22) / 2, H * .24);
  }, { border: 10 });
}
// hanging title sign (on two strings)
export function hangSign(wm, l1, l2) {
  return cut(wm, wm * .46, (x, W, H) => {
    const b = () => { x.beginPath(); x.moveTo(W * .02, H * .06); x.lineTo(W * .98, H * .02); x.lineTo(W * .99, H * .96); x.lineTo(W * .01, H * .98); x.closePath(); };
    crescent(x, b, '#b98150', 0, 26, '#e3b07a'); b(); sh(x, null, LW + 2);
    x.beginPath(); x.arc(W * .12, H * .12, 12, 0, TAU); x.arc(W * .88, H * .1, 12, 0, TAU); x.fillStyle = INK; x.fill();
    x.textAlign = 'center'; x.textBaseline = 'middle'; x.lineJoin = 'round';
    const txt = (s, y, px) => { x.font = px + 'px "Lilita One"'; x.lineWidth = 22; x.strokeStyle = INK; x.strokeText(s, W / 2, y); x.fillStyle = '#ffcf3f'; x.fillText(s, W / 2, y); };
    txt(l1, H * .36, Math.round(H * .3)); txt(l2, H * .72, Math.round(H * .3));
  }, { ay: 0 });
}
// stage curtain (one side)
export function curtain(wm, hm, flip) {
  return cut(wm, hm, (x, W, H) => {
    if (flip) { x.translate(W, 0); x.scale(-1, 1); }
    const p = () => { x.beginPath(); x.moveTo(0, 0); x.lineTo(W, 0); x.bezierCurveTo(W * .7, H * .4, W * .3, H * .5, W * .45, H); x.lineTo(0, H); x.closePath(); };
    crescent(x, p, '#8f1f22', 40, 0, '#d8343a'); p(); sh(x, null, LW);
    x.strokeStyle = '#a8262b'; x.lineWidth = 10; x.lineCap = 'round';
    for (let i = 1; i < 5; i++) { const u = i / 5; x.beginPath(); x.moveTo(W * u * .95, 10); x.quadraticCurveTo(W * u * .7, H * .5, W * u * .5, H - 10); x.stroke(); }
    rr(x, W * .2, H * .55, W * .5, 40, 16); sh(x, '#ffcf3f', LW2);
  });
}
// a row of audience heads (dark silhouettes)
export function audience(wm, hm, seed = 9) {
  return cut(wm, hm, (x, W, H) => {
    const R = mulberry(seed), n = Math.round(W / 150);
    const p = () => { x.beginPath(); x.moveTo(0, H); for (let i = 0; i < n; i++) { const cx = (i + .5) / n * W + (R() - .5) * 30, r = 55 + R() * 20, top = H * (.2 + R() * .2); x.lineTo(cx - r * 1.4, H * .75); x.quadraticCurveTo(cx - r * 1.3, top + r * 1.6, cx - r * .7, top + r * 1.5); x.arc(cx, top + r, r, Math.PI * .8, Math.PI * .2); x.quadraticCurveTo(cx + r * 1.3, top + r * 1.6, cx + r * 1.4, H * .75); } x.lineTo(W, H); x.closePath(); };
    p(); sh(x, '#3b2a3a', LW);
  }, { border: 8 });
}
// gear (new engine)
export function gear(rm, col = '#8fa3b8') {
  return cut(rm * 2, rm * 2, (x, W, H) => {
    const cx = W / 2, cy = H / 2, r = W / 2 * .9, n = 10;
    const p = () => { x.beginPath(); for (let i = 0; i < n * 4; i++) { const a = i / (n * 4) * TAU, rad = (i % 4 < 2) ? r : r * .78; x.lineTo(cx + Math.cos(a) * rad, cy + Math.sin(a) * rad); } x.closePath(); };
    crescent(x, p, '#647a90', 20, 20, col); p(); sh(x, null, LW);
    x.beginPath(); x.arc(cx, cy, r * .3, 0, TAU); sh(x, '#e9e2d2', LW);
  }, { ay: .5 });
}
// paint palette (new art)
export function palette(wm) {
  return cut(wm, wm * .75, (x, W, H) => {
    const p = () => blob(x, W / 2, H / 2, W * .48, H * .46, .05, 4);
    crescent(x, p, '#c99a5e', 20, 18, '#e6c08a'); p(); sh(x, null, LW);
    x.beginPath(); x.ellipse(W * .68, H * .62, W * .08, H * .1, 0, 0, TAU); sh(x, '#f3ead6', LW2);
    [['#e8413a', .25, .3], ['#ffd23f', .45, .22], ['#3fa1de', .66, .3], ['#5bb45a', .3, .6], ['#b56fd8', .5, .7]].forEach(([c, u, v]) => { blob(x, W * u, H * v, W * .07, W * .06, .1, (u * 99) | 0); sh(x, c, LW2); });
  });
}
// clipboard plan (new plan)
export function clipboard(wm) {
  return cut(wm, wm * 1.3, (x, W, H) => {
    rr(x, 0, 0, W, H, 18); sh(x, '#b9874f', LW);
    x.beginPath(); x.rect(W * .1, H * .1, W * .8, H * .84); sh(x, '#fffaf0', LW2);
    rr(x, W * .3, -6, W * .4, H * .1, 10); sh(x, '#9aa3ad', LW2);
    x.strokeStyle = INK; x.lineWidth = 6; x.lineCap = 'round';
    for (let i = 0; i < 5; i++) { const y = H * (.25 + i * .14); x.beginPath(); x.rect(W * .18, y - 14, 26, 26); x.stroke(); x.beginPath(); x.moveTo(W * .38, y); x.lineTo(W * (.72 + (i % 2) * .1), y); x.stroke(); }
    x.strokeStyle = '#3fa1de'; x.lineWidth = 9; for (let i = 0; i < 3; i++) { const y = H * (.25 + i * .14); x.beginPath(); x.moveTo(W * .19, y - 2); x.lineTo(W * .22, y + 8); x.lineTo(W * .28, y - 14); x.stroke(); }
  });
}
// crumpled paper ball (a rejected draft)
export function paperBall(rm, seed = 5) {
  return cut(rm * 2, rm * 2, (x, W, H) => {
    const p = () => blob(x, W / 2, H / 2, W * .46, H * .44, .14, seed);
    crescent(x, p, '#d9d2c2', 26, 22, '#fbf8ef'); p(); sh(x, null, LW);
    const R = mulberry(seed); x.strokeStyle = 'rgba(90,80,70,.55)'; x.lineWidth = 5; x.lineCap = 'round';
    for (let i = 0; i < 9; i++) { const a = R() * TAU, r0 = W * .1 * R(), r1 = W * (.25 + R() * .18); x.beginPath(); x.moveTo(W / 2 + Math.cos(a) * r0, H / 2 + Math.sin(a) * r0); x.lineTo(W / 2 + Math.cos(a + .4) * r1 * .6, H / 2 + Math.sin(a + .4) * r1 * .6); x.lineTo(W / 2 + Math.cos(a) * r1, H / 2 + Math.sin(a) * r1); x.stroke(); }
  }, { ay: .5 });
}
// storm cloud (with a paper lightning bolt)
export function stormCloud(wm, seed = 1) {
  return cut(wm, wm * .62, (x, W, H) => {
    const p = () => { x.beginPath(); x.moveTo(W * .06, H * .62); x.arc(W * .18, H * .5, H * .22, Math.PI * .7, Math.PI * 1.6); x.arc(W * .4, H * .32, H * .3, Math.PI * 1.1, Math.PI * 1.9); x.arc(W * .66, H * .36, H * .27, Math.PI * 1.2, Math.PI * .05); x.arc(W * .84, H * .52, H * .18, Math.PI * 1.5, Math.PI * .5); x.lineTo(W * .1, H * .7); x.closePath(); };
    crescent(x, p, '#4a3a78', 0, -26, '#7a62b8'); p(); sh(x, null, LW);
    const b = () => { x.beginPath(); x.moveTo(W * .46, H * .62); x.lineTo(W * .38, H * .82); x.lineTo(W * .46, H * .8); x.lineTo(W * .4, H * .99); x.lineTo(W * .56, H * .74); x.lineTo(W * .48, H * .76); x.lineTo(W * .54, H * .62); x.closePath(); };
    b(); sh(x, '#ffe35a', LW2 + 2);
  }, { ay: 0 });
}
// flip calendar card
export function weekCard(wm, n, col = '#fffaf0') {
  return cut(wm, wm * .72, (x, W, H) => {
    x.beginPath(); x.rect(0, 0, W, H); sh(x, col, LW);
    x.fillStyle = '#e8413a'; x.fillRect(4, 4, W - 8, H * .26); x.beginPath(); x.rect(0, 0, W, H); sh(x, null, LW);
    for (const u of [.25, .75]) { x.beginPath(); x.arc(W * u, H * .06, 12, 0, TAU); x.fillStyle = INK; x.fill(); }
    x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#fffaf0'; x.font = '700 ' + Math.round(H * .17) + 'px Fredoka'; x.fillText('WEEK', W / 2, H * .15);
    x.fillStyle = INK; x.font = Math.round(H * .58) + 'px "Lilita One"'; x.fillText(String(n), W / 2, H * .63);
  }, { ay: 0 });
}
// a calendar stand (the base the cards hang from)
export function calStand(wm) {
  return cut(wm, wm * .8, (x, W, H) => {
    const p = () => { x.beginPath(); x.moveTo(W * .08, H); x.lineTo(W * .2, 0); x.lineTo(W * .8, 0); x.lineTo(W * .92, H); x.closePath(); };
    crescent(x, p, '#8a5a34', 22, 0, '#b07a48'); p(); sh(x, null, LW);
    rr(x, W * .15, 0, W * .7, 26, 10); sh(x, '#9aa3ad', LW2);
  });
}
// the bus (side view), hangs from strings
export function bus(wm) {
  return cut(wm, wm * .5, (x, W, H) => {
    const p = () => { x.beginPath(); rr(x, 0, H * .08, W, H * .7, 40); };
    crescent(x, p, '#d88a1c', 0, -26, '#ffb52e'); rr(x, 0, H * .08, W, H * .7, 40); sh(x, null, LW);
    x.fillStyle = '#e8413a'; x.fillRect(10, H * .52, W - 20, H * .08); rr(x, 0, H * .08, W, H * .7, 40); sh(x, null, LW);
    for (let i = 0; i < 5; i++) { rr(x, W * (.06 + i * .15), H * .18, W * .12, H * .24, 10); sh(x, '#bfe6f5', LW2); }
    rr(x, W * .83, H * .18, W * .12, H * .5, 10); sh(x, '#bfe6f5', LW2);
    for (const u of [.2, .78]) { x.beginPath(); x.arc(W * u, H * .8, H * .14, 0, TAU); sh(x, '#3a2a24', LW2); x.beginPath(); x.arc(W * u, H * .8, H * .06, 0, TAU); sh(x, '#c9c2b0', 4); }
    x.beginPath(); x.arc(W * .985, H * .62, 12, 0, TAU); x.fillStyle = '#fff3a0'; x.fill();
  });
}
// a parachutist (tiny builder under a paper canopy)
export function parachutist(hm, suit = 0) {
  const C = SUITS[suit % SUITS.length];
  return cut(hm * .8, hm, (x, W, H) => {
    // canopy
    const c = () => { x.beginPath(); x.moveTo(W * .04, H * .34); x.bezierCurveTo(W * .04, -H * .06, W * .96, -H * .06, W * .96, H * .34); x.quadraticCurveTo(W * .5, H * .26, W * .04, H * .34); x.closePath(); };
    crescent(x, c, C.suitS, 0, 16, ['#ff7aa8', '#5ad0e8', '#ffd23f', '#7ee07a'][suit % 4]); c(); sh(x, null, LW);
    x.strokeStyle = INK; x.lineWidth = 4; for (const u of [.08, .5, .92]) { x.beginPath(); x.moveTo(W * u, H * .33); x.lineTo(W * .5, H * .62); x.stroke(); }
    // little body
    rr(x, W * .38, H * .64, W * .24, H * .26, 14); sh(x, C.suit, LW2);
    x.beginPath(); x.arc(W * .5, H * .6, W * .13, 0, TAU); sh(x, C.skin, LW2);
    x.beginPath(); x.arc(W * .5, H * .56, W * .13, Math.PI, 0); sh(x, C.hat, LW2);
  }, { border: 10 });
}
// tree for the island
export function palm(hm, seed = 1) {
  return cut(hm * .8, hm, (x, W, H) => {
    x.beginPath(); x.moveTo(W * .5, H); x.quadraticCurveTo(W * .44, H * .55, W * .52, H * .2); x.lineWidth = 34; x.strokeStyle = INK; x.stroke(); x.lineWidth = 22; x.strokeStyle = '#a0703c'; x.stroke();
    for (let i = 0; i < 6; i++) { const a = -Math.PI * (.02 + i * .19); x.beginPath(); x.moveTo(W * .52, H * .2); x.quadraticCurveTo(W * .52 + Math.cos(a) * W * .25, H * .2 + Math.sin(a) * W * .2 - 24, W * .52 + Math.cos(a) * W * .46, H * .2 + Math.sin(a) * W * .12 + 50); x.lineWidth = 36; x.strokeStyle = INK; x.stroke(); x.lineWidth = 24; x.strokeStyle = i % 2 ? '#4fae45' : '#62c24c'; x.stroke(); }
  });
}
// island base: sandy shore with a grassy top (a long low card)
export function islandBase(wm, hm, seed = 3) {
  return cut(wm, hm, (x, W, H) => {
    const R = mulberry(seed);
    const sand = () => { x.beginPath(); x.moveTo(0, H); x.bezierCurveTo(W * .05, H * .5, W * .2, H * .35, W * .5, H * .32); x.bezierCurveTo(W * .8, H * .35, W * .95, H * .5, W, H); x.closePath(); };
    crescent(x, sand, '#d8b56a', 0, -20, '#f0d38a'); sand(); sh(x, null, LW);
    const grass = () => { x.beginPath(); x.moveTo(W * .1, H * .82); x.bezierCurveTo(W * .15, H * .1, W * .4, H * .02, W * .55, H * .05); x.bezierCurveTo(W * .75, H * .02, W * .88, H * .2, W * .9, H * .82); x.closePath(); };
    crescent(x, grass, '#5aa848', 30, 20, '#7cc65c'); grass(); sh(x, null, LW);
    x.strokeStyle = '#5aa848'; x.lineWidth = 6; x.lineCap = 'round';
    for (let i = 0; i < 16; i++) { const px = W * (.18 + R() * .64), py = H * (.3 + R() * .4); x.beginPath(); x.moveTo(px - 10, py); x.lineTo(px - 4, py - 18); x.moveTo(px + 4, py); x.lineTo(px + 6, py - 22); x.stroke(); }
  });
}
// a little paper house for the island town
export function hut(hm, roof = '#e8413a') {
  return cut(hm, hm, (x, W, H) => {
    const b = () => { x.beginPath(); x.rect(W * .14, H * .45, W * .72, H * .55); };
    crescent(x, b, '#d9cdb4', 20, 0, '#f6efdf'); b(); sh(x, null, LW);
    const r = () => { x.beginPath(); x.moveTo(W * .02, H * .5); x.lineTo(W * .5, H * .05); x.lineTo(W * .98, H * .5); x.closePath(); };
    crescent(x, r, '#a8262b', 20, 0, roof); r(); sh(x, null, LW);
    rr(x, W * .42, H * .68, W * .16, H * .32, 8); sh(x, '#8a5530', LW2);
  });
}
// big action word art lives in hud.js
export { cut, PPM };
