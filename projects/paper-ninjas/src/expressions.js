// Facial expressions + emotes. Loaded after characters.js (overrides eyes()).
'use strict';
const INK_LINE = 'rgba(28,18,40,0.9)';

// eyes: n normal, a alert, w wide, shock (tiny pupils), s sneaky, smug, mad, sad, c happy-closed, x dizzy,
//       flat, wink, sparkle
function eyes(o, P, x1, x2, y, sc = 1) {
  const lx = (P.lookX || 0) * 5, ly = (P.lookY || 0) * 5, t = P.time || 0;
  let type = P.eyes || 'n';
  if (P.blink && ['n', 'a', 'mad', 'smug', 'sad', 'w'].includes(type)) type = 'c';
  const skin = P.skinC || SKIN;
  o.save(); o.fillStyle = INK; o.strokeStyle = INK; o.lineCap = 'round'; o.lineJoin = 'round';
  const glint = (ex, ey, r = 3.2) => { o.fillStyle = '#fff'; o.beginPath(); o.arc(ex - 2.5, ey - 4.5, r * sc, 0, TAU); o.fill(); o.fillStyle = INK; };
  for (const [i, x] of [[0, x1], [1, x2]]) {
    const ex = x + lx, ey = y + ly; let tp = type;
    if (type === 'wink') tp = i === 1 ? 'c' : 'n';
    if (tp === 'n' || tp === 'a' || tp === 'mad' || tp === 'sad') {
      o.beginPath(); o.ellipse(ex, ey, 8.5 * sc, 12.5 * sc, 0, 0, TAU); o.fill(); glint(ex, ey);
      if (tp === 'mad') { // angry lid cut (inner corner down)
        o.fillStyle = skin; o.beginPath();
        if (i === 0) { o.moveTo(ex - 14, ey - 18); o.lineTo(ex + 14, ey - 18); o.lineTo(ex + 14, ey - 2); o.closePath(); }
        else { o.moveTo(ex - 14, ey - 18); o.lineTo(ex + 14, ey - 18); o.lineTo(ex - 14, ey - 2); o.closePath(); }
        o.fill(); o.fillStyle = INK;
      }
      if (tp === 'sad') { // droopy lids (outer corner down)
        o.fillStyle = skin; o.beginPath();
        if (i === 0) { o.moveTo(ex - 14, ey - 18); o.lineTo(ex + 14, ey - 18); o.lineTo(ex - 14, ey - 3); o.closePath(); }
        else { o.moveTo(ex - 14, ey - 18); o.lineTo(ex + 14, ey - 18); o.lineTo(ex + 14, ey - 3); o.closePath(); }
        o.fill(); o.fillStyle = INK;
      }
    } else if (tp === 'w' || tp === 'shock') {
      const big = tp === 'shock' ? 1.15 : 1;
      o.fillStyle = '#fff'; o.lineWidth = 3;
      o.beginPath(); o.ellipse(x, y, 12.5 * sc * big, 15.5 * sc * big, 0, 0, TAU); o.fill(); o.stroke();
      o.fillStyle = INK; o.beginPath(); o.arc(ex * 0.6 + x * 0.4, ey * 0.6 + y * 0.4, (tp === 'shock' ? 2.6 : 4.5) * sc, 0, TAU); o.fill();
    } else if (tp === 's' || tp === 'smug') {
      o.beginPath(); o.ellipse(ex, ey + 2, 9 * sc, 10 * sc, 0, 0, Math.PI); o.fill();
      o.lineWidth = 4.5; o.beginPath();
      if (tp === 's') { o.moveTo(ex - 11, ey + (i ? -1 : 2)); o.lineTo(ex + 11, ey + (i ? 2 : -1)); }
      else { o.moveTo(ex - 12, ey + 1); o.lineTo(ex + 12, ey + 1); }
      o.stroke();
    } else if (tp === 'c') {
      o.lineWidth = 4.5; o.beginPath(); o.arc(ex, ey + 4, 9 * sc, Math.PI * 1.1, Math.PI * 1.9); o.stroke();
    } else if (tp === 'x') {
      o.lineWidth = 3; o.beginPath();
      for (let a = 0; a < TAU * 2.2; a += 0.3) { const r = a * 1.6; const px = x + Math.cos(a + t * 9) * r, py = y + Math.sin(a + t * 9) * r; a === 0 ? o.moveTo(px, py) : o.lineTo(px, py); }
      o.stroke();
    } else if (tp === 'flat') {
      o.lineWidth = 4.5; o.beginPath(); o.moveTo(ex - 9, ey); o.lineTo(ex + 9, ey); o.stroke();
    } else if (tp === 'sparkle') {
      o.beginPath(); o.ellipse(ex, ey, 9 * sc, 13 * sc, 0, 0, TAU); o.fill();
      o.fillStyle = '#fff';
      star4(o, ex - 1, ey - 3, 6.5 * sc * (0.85 + 0.15 * Math.sin(t * 12 + i))); o.beginPath(); o.arc(ex + 3, ey + 5, 1.8, 0, TAU); o.fill();
      o.fillStyle = INK;
    }
  }
  // brows: P.brow +1 angry, -1 worried; P.browRaise lifts the front brow (skeptical)
  if (P.brow) {
    o.lineWidth = P.browW || 5; o.strokeStyle = P.browC || INK;
    const b = P.brow, r = P.browRaise || 0;
    o.beginPath(); o.moveTo(x1 - 11, y - 20 - 4 * b); o.lineTo(x1 + 10, y - 20 + 4 * b); o.stroke();
    o.beginPath(); o.moveTo(x2 - 10, y - 20 + 4 * b - r); o.lineTo(x2 + 11, y - 20 - 4 * b - r * 1.3); o.stroke();
  }
  o.restore();
}

function star4(o, x, y, r) {
  o.beginPath(); o.moveTo(x, y - r); o.quadraticCurveTo(x, y, x + r, y); o.quadraticCurveTo(x, y, x, y + r); o.quadraticCurveTo(x, y, x - r, y); o.quadraticCurveTo(x, y, x, y - r); o.fill();
}

// mouth pressing through a ninja's cloth mask
function ninjaMouth(o, P) {
  const mo = P.mouth; if (!mo) return;
  const x = 36, y = -186, t = P.time || 0;
  const talk = P.talk && Math.sin(t * 22) > 0;
  o.save(); o.lineCap = 'round'; o.lineJoin = 'round';
  const dark = 'rgba(5,8,25,0.7)', lite = 'rgba(255,255,255,0.18)';
  const path = (dy) => {
    o.beginPath();
    if (mo === 'o' || mo === 'gasp' || talk) { o.ellipse(x, y + dy, mo === 'gasp' ? 10 : 7, mo === 'gasp' ? 12 : 8, 0, 0, TAU); }
    else if (mo === 'smile' || mo === 'grin') { o.moveTo(x - 16, y - 4 + dy); o.quadraticCurveTo(x, y + (mo === 'grin' ? 14 : 9) + dy, x + 16, y - 4 + dy); }
    else if (mo === 'frown') { o.moveTo(x - 13, y + 5 + dy); o.quadraticCurveTo(x, y - 6 + dy, x + 13, y + 5 + dy); }
    else if (mo === 'wobble') { o.moveTo(x - 15, y + dy); for (let k = 1; k <= 6; k++) o.lineTo(x - 15 + k * 5, y + dy + (k % 2 ? -3 : 3)); }
    else if (mo === 'smirk') { o.moveTo(x - 12, y + 2 + dy); o.quadraticCurveTo(x + 4, y + 6 + dy, x + 15, y - 5 + dy); }
    else { o.moveTo(x - 11, y + dy); o.lineTo(x + 11, y + dy); }
  };
  o.lineWidth = 5; o.strokeStyle = lite; path(2.5); o.stroke();
  o.strokeStyle = dark; path(0);
  if (mo === 'o' || mo === 'gasp' || talk) { o.fillStyle = dark; o.fill(); } else o.stroke();
  o.restore();
}

function samuraiMouth(o, P) {
  const mo = P.mouth || 'n', t = P.time || 0;
  const talk = P.talk && Math.sin(t * 22) > 0;
  o.save(); o.fillStyle = INK; o.strokeStyle = INK; o.lineCap = 'round'; o.lineJoin = 'round'; o.lineWidth = 4;
  const x = 52, y = -170;
  if (mo === 'scream' || (talk && P.shout)) {
    o.beginPath(); o.moveTo(x - 18, y - 8); o.lineTo(x + 16, y - 8); o.quadraticCurveTo(x + 14, y + 18, x - 1, y + 18); o.quadraticCurveTo(x - 16, y + 18, x - 18, y - 8); o.fill();
    o.fillStyle = '#e8606e'; o.beginPath(); o.ellipse(x - 1, y + 11, 9, 5, 0, 0, TAU); o.fill();
    o.fillStyle = '#fff'; o.fillRect(x - 15, y - 8, 28, 5);
  } else if (mo === 'o' || mo === 'gasp' || talk) {
    o.beginPath(); o.ellipse(x, y, mo === 'gasp' ? 11 : 9, mo === 'gasp' ? 13 : 8, 0, 0, TAU); o.fill();
  } else if (mo === 'g') {
    o.fillStyle = '#fff'; o.fillRect(36, -177, 30, 12); o.lineWidth = 3; o.strokeRect(36, -177, 30, 12);
    o.beginPath(); o.moveTo(46, -177); o.lineTo(46, -165); o.moveTo(56, -177); o.lineTo(56, -165); o.stroke();
  } else if (mo === 'smile' || mo === 'grin') {
    o.beginPath(); o.moveTo(x - 15, y - 4); o.quadraticCurveTo(x, y + (mo === 'grin' ? 14 : 9), x + 15, y - 4);
    if (mo === 'grin') { o.closePath(); o.fill(); o.fillStyle = '#fff'; o.fillRect(x - 11, y - 4, 22, 4); } else o.stroke();
  } else if (mo === 'smirk') {
    o.beginPath(); o.moveTo(x - 12, y + 1); o.quadraticCurveTo(x + 4, y + 6, x + 15, y - 6); o.stroke();
  } else if (mo === 'frown') {
    o.beginPath(); o.moveTo(x - 13, y + 5); o.quadraticCurveTo(x, y - 6, x + 13, y + 5); o.stroke();
  } else if (mo === 'wobble') {
    o.beginPath(); o.moveTo(x - 15, y); for (let k = 1; k <= 6; k++) o.lineTo(x - 15 + k * 5, y + (k % 2 ? -3 : 3)); o.stroke();
  } else { o.beginPath(); o.moveTo(x - 10, y); o.lineTo(x + 8, y - 1); o.stroke(); }
  o.restore();
}

// emotes drawn around the head (head centre hx,hy radius r). P.emotes = ['sweat','vein','blush','gloom','steam','note','sparkle','tears']
function emotes(o, P, hx, hy, r, cheeks) {
  const E = P.emotes; if (!E || !E.length) return;
  const t = P.time || 0;
  const bord = (fn, fill, lw = 6) => { o.beginPath(); fn(); o.lineJoin = 'round'; o.lineWidth = lw; o.strokeStyle = PAPER; o.stroke(); o.fillStyle = fill; o.fill(); };
  o.save();
  for (const e of E) {
    if (e === 'sweat') {
      const dy = (t * 40) % 30;
      bord(() => { const x = hx - r * 0.85, y = hy - r * 0.55 + dy * 0.4; o.moveTo(x, y - 20); o.quadraticCurveTo(x + 13, y, x + 9, y + 9); o.arc(x, y + 6, 9.5, 0.3, Math.PI - 0.3); o.quadraticCurveTo(x - 13, y, x, y - 20); }, '#8fd3ff');
    } else if (e === 'vein') {
      const p = 1 + 0.12 * Math.sin(t * 14); const x = hx + r * 0.62, y = hy - r * 0.78;
      o.save(); o.translate(x, y); o.scale(p, p);
      o.lineCap = 'round'; o.lineWidth = 12; o.strokeStyle = PAPER;
      const cross = () => { for (const a of [0.8, 2.37, 3.94, 5.5]) { o.moveTo(Math.cos(a) * 5, Math.sin(a) * 5); o.quadraticCurveTo(Math.cos(a) * 16 + Math.cos(a + 1.57) * 7, Math.sin(a) * 16 + Math.sin(a + 1.57) * 7, Math.cos(a + 0.75) * 16, Math.sin(a + 0.75) * 16); } };
      o.beginPath(); cross(); o.stroke(); o.lineWidth = 5; o.strokeStyle = '#e8263b'; o.beginPath(); cross(); o.stroke();
      o.restore();
    } else if (e === 'blush') {
      o.fillStyle = 'rgba(255,110,140,0.55)';
      for (const [cx, cy] of cheeks) { o.beginPath(); o.ellipse(cx, cy, 11, 6, 0, 0, TAU); o.fill(); }
      o.strokeStyle = 'rgba(230,60,100,0.6)'; o.lineWidth = 2;
      for (const [cx, cy] of cheeks) for (let k = -1; k <= 1; k++) { o.beginPath(); o.moveTo(cx + k * 6 - 2, cy + 3); o.lineTo(cx + k * 6 + 2, cy - 3); o.stroke(); }
    } else if (e === 'gloom') {
      o.save(); o.beginPath(); o.arc(hx, hy, r - 2, 0, TAU); o.clip();
      o.strokeStyle = 'rgba(70,40,140,0.55)'; o.lineWidth = 4;
      for (let k = 0; k < 6; k++) { const x = hx - r * 0.5 + k * r * 0.22; o.beginPath(); o.moveTo(x, hy - r); o.lineTo(x, hy - r * 0.3 - (k % 2) * 10); o.stroke(); }
      o.restore();
    } else if (e === 'steam') {
      for (let k = 0; k < 2; k++) {
        const u = ((t * 1.6 + k * 0.5) % 1), x = hx + (k ? 1 : -1) * r * 0.75, y = hy - r * 0.9 - u * 50, rad = 10 + u * 12;
        o.globalAlpha = 1 - u; bord(() => o.arc(x + Math.sin(u * 6) * 6, y, rad, 0, TAU), '#e9e6f2', 5); o.globalAlpha = 1;
      }
    } else if (e === 'note') {
      const u = (t * 0.8) % 1, x = hx + r * 0.95 + u * 20, y = hy - r * 0.6 - u * 40;
      o.globalAlpha = Math.min(1, (1 - u) * 2);
      bord(() => { o.ellipse(x, y, 8, 6, -0.4, 0, TAU); o.rect(x + 5, y - 28, 4, 28); o.rect(x + 5, y - 28, 12, 6); }, '#ffd23f', 5);
      o.globalAlpha = 1;
    } else if (e === 'sparkle') {
      for (let k = 0; k < 3; k++) {
        const a = k * 2.1 + 0.6, s = 9 + 5 * Math.sin(t * 10 + k * 2);
        o.fillStyle = PAPER; star4(o, hx + Math.cos(a) * r * 1.25, hy + Math.sin(a) * r * 1.1, s + 4);
        o.fillStyle = '#ffd23f'; star4(o, hx + Math.cos(a) * r * 1.25, hy + Math.sin(a) * r * 1.1, s);
      }
    } else if (e === 'tears') {
      o.fillStyle = 'rgba(120,200,255,0.85)';
      for (const [cx, cy] of cheeks) { const d = (t * 60) % 22; o.beginPath(); o.ellipse(cx - 4, cy + d - 4, 4, 7, 0, 0, TAU); o.fill(); }
    }
  }
  o.restore();
}
