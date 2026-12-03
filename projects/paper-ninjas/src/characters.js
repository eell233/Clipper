// Papercraft characters. Local coords: feet at (0,0), up is -y, facing +x (right).
'use strict';
const SKIN = '#f4cfa6';

function eyes(o, P, x1, x2, y, sc = 1) {
  const lx = (P.lookX || 0) * 5, ly = (P.lookY || 0) * 5;
  const type = P.eyes || 'n';
  o.save();
  o.fillStyle = INK; o.strokeStyle = INK; o.lineCap = 'round'; o.lineJoin = 'round';
  for (const [i, x] of [[0, x1], [1, x2]]) {
    const ex = x + lx, ey = y + ly;
    let tp = type;
    if (type === 'wink') tp = i === 1 ? 'c' : 'n';
    if (P.blink) tp = 'c';
    if (tp === 'n' || tp === 'a') {
      o.beginPath(); o.ellipse(ex, ey, 8.5 * sc, 12 * sc, 0, 0, TAU); o.fill();
      o.fillStyle = '#fff'; o.beginPath(); o.arc(ex - 2.5, ey - 4.5, 3.2 * sc, 0, TAU); o.fill(); o.fillStyle = INK;
    } else if (tp === 'w') {
      o.fillStyle = '#fff'; o.lineWidth = 3;
      o.beginPath(); o.ellipse(x, y, 12.5 * sc, 15.5 * sc, 0, 0, TAU); o.fill(); o.stroke();
      o.fillStyle = INK; o.beginPath(); o.arc(ex, ey, 4.5 * sc, 0, TAU); o.fill();
    } else if (tp === 's') {
      o.beginPath(); o.ellipse(ex, ey + 2, 9 * sc, 9 * sc, 0, 0, Math.PI); o.fill();
      o.lineWidth = 4; o.beginPath(); o.moveTo(ex - 11, ey + (i ? -1 : 2)); o.lineTo(ex + 11, ey + (i ? 2 : -1)); o.stroke();
    } else if (tp === 'c') {
      o.lineWidth = 4.5; o.beginPath(); o.arc(ex, ey + 4, 9 * sc, Math.PI * 1.1, Math.PI * 1.9); o.stroke();
    } else if (tp === 'x') {
      o.lineWidth = 3;
      o.beginPath();
      for (let a = 0; a < TAU * 2.2; a += 0.3) { const r = a * 1.6; const px = x + Math.cos(a + (P.time || 0) * 9) * r, py = y + Math.sin(a + (P.time || 0) * 9) * r; a === 0 ? o.moveTo(px, py) : o.lineTo(px, py); }
      o.stroke();
    } else if (tp === 'flat') {
      o.lineWidth = 4.5; o.beginPath(); o.moveTo(ex - 9, ey); o.lineTo(ex + 9, ey); o.stroke();
    }
  }
  // brows
  if (P.brow) {
    o.lineWidth = P.browW || 5; o.strokeStyle = P.browC || INK;
    const b = P.brow; // +1 angry (down toward middle), -1 worried
    o.beginPath(); o.moveTo(x1 - 11, y - 19 - 4 * b); o.lineTo(x1 + 10, y - 19 + 4 * b); o.stroke();
    o.beginPath(); o.moveTo(x2 - 10, y - 19 + 4 * b); o.lineTo(x2 + 11, y - 19 - 4 * b); o.stroke();
  }
  o.restore();
}

function stars(o, cx, cy, t, r = 52) {
  for (let i = 0; i < 3; i++) {
    const a = t * 6 + i * TAU / 3;
    const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r * 0.35;
    o.save(); o.translate(x, y); o.rotate(t * 4 + i);
    o.beginPath();
    for (let k = 0; k < 10; k++) { const rad = k % 2 ? 6 : 15; const aa = k * Math.PI / 5; k ? o.lineTo(Math.cos(aa) * rad, Math.sin(aa) * rad) : o.moveTo(Math.cos(aa) * rad, Math.sin(aa) * rad); }
    o.closePath(); o.lineWidth = 6; o.strokeStyle = PAPER; o.lineJoin = 'round'; o.stroke(); o.fillStyle = '#ffd23f'; o.fill();
    o.restore();
  }
}

function crinkles(o, x0, y0, w, h, seed) {
  const R = rng(seed);
  o.save(); o.lineWidth = 2.5;
  for (let i = 0; i < 7; i++) {
    o.strokeStyle = i % 2 ? 'rgba(255,255,255,0.35)' : 'rgba(0,0,0,0.25)';
    o.beginPath(); let x = x0 + R() * w, y = y0 + R() * h; o.moveTo(x, y);
    for (let k = 0; k < 3; k++) { x += (R() - .5) * 60; y += (R() - .5) * 60; o.lineTo(x, y); }
    o.stroke();
  }
  o.restore();
}

function crumpleBall(o, m, fill, seed, r) {
  const R = rng(seed); const pts = [];
  for (let i = 0; i < 13; i++) { const a = i / 13 * TAU; const rad = r * (0.78 + R() * 0.3); pts.push([Math.cos(a) * rad, Math.sin(a) * rad]); }
  shp(o, m, fill, c => { pts.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); }, c => {
    const R2 = rng(seed + 7);
    for (let i = 0; i < 9; i++) {
      c.fillStyle = i % 2 ? 'rgba(255,255,255,0.18)' : 'rgba(0,0,0,0.2)';
      c.beginPath(); c.moveTo(0, 0);
      const a = R2() * TAU, b = a + 0.4 + R2() * 0.6;
      c.lineTo(Math.cos(a) * r * 1.2, Math.sin(a) * r * 1.2); c.lineTo(Math.cos(b) * r * 1.2, Math.sin(b) * r * 1.2); c.fill();
    }
  });
}

// --- props ------------------------------------------------------------------
function swordShape(o, m) { // origin at hand, blade toward -y
  shp(o, m, '#dfe7f0', c => { c.moveTo(-7, -14); c.lineTo(-7, -150); c.quadraticCurveTo(-5, -172, 9, -182); c.lineTo(7, -150); c.lineTo(7, -14); c.closePath(); },
    c => { c.fillStyle = '#ffffff'; c.fillRect(1, -180, 6, 170); c.strokeStyle = 'rgba(80,100,130,0.35)'; c.lineWidth = 2; c.beginPath(); c.moveTo(-3, -20); c.lineTo(-3, -150); c.stroke(); });
  shp(o, m, '#e8b339', c => c.ellipse(0, -14, 17, 6, 0, 0, TAU));
  shp(o, m, '#2b2236', c => rr(c, -6, -10, 12, 42, 4), c => { c.fillStyle = '#efe6d2'; for (let y = -6; y < 30; y += 10) { c.beginPath(); c.moveTo(0, y); c.lineTo(5, y + 5); c.lineTo(0, y + 10); c.lineTo(-5, y + 5); c.fill(); } });
}

function fanShape(o, m, open) {
  const span = lerp(0.12, 2.6, open);
  const a0 = Math.PI / 2 - span / 2 - 0.15, a1 = a0 + span, R = 104;
  shp(o, m, '#2fb8a6', c => { c.moveTo(0, 0); c.arc(0, 0, R, a0, a1); c.closePath(); }, c => {
    // waves + ribs
    c.strokeStyle = 'rgba(255,255,255,0.75)'; c.lineWidth = 4;
    for (let r = 40; r < R; r += 22) { c.beginPath(); c.arc(0, 0, r, a0, a1); c.stroke(); }
    c.strokeStyle = 'rgba(20,60,70,0.45)'; c.lineWidth = 2;
    for (let i = 0; i <= 10; i++) { const a = lerp(a0, a1, i / 10); c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(a) * R, Math.sin(a) * R); c.stroke(); }
    c.fillStyle = '#ffd23f'; c.beginPath(); c.arc(Math.cos((a0 + a1) / 2) * 62, Math.sin((a0 + a1) / 2) * 62, 16 * open, 0, TAU); c.fill();
  });
}

// --- ninja --------------------------------------------------------------------
function drawNinja(o, P) {
  const NAVY = P.navy || '#262f57', NAVY2 = '#1f2748', LEG = '#171d37';
  const t = P.time || 0;
  const leanFrame = () => { o.translate(0, -70); o.rotate(P.lean || 0); o.translate(0, 70); };
  for (const m of ['b', 'f']) {
    o.save(); leanFrame();
    limb(o, m, NAVY2, -6, -142, P.armB ?? 20, 60, 25, 15);
    o.restore();
    limb(o, m, LEG, -13, -68, P.legB ?? -8, 62, 30, 0, true);
    limb(o, m, '#1b2240', 13, -68, P.legF ?? 8, 62, 30, 0, true);
    o.save(); leanFrame();
    // headband tails flutter behind the head
    o.save(); o.translate(-58, -270); o.rotate((P.tailA || 0) + 0.25 * Math.sin(t * 9 + (P.seed || 0)));
    const wv = Math.sin(t * 11 + (P.seed || 0)) * 8;
    shp(o, m, P.acc, c => {
      c.moveTo(0, -6); c.quadraticCurveTo(-30, -14 + wv, -64, -2 - wv); c.lineTo(-58, 12 - wv); c.quadraticCurveTo(-28, 4 + wv, 0, 8);
      c.moveTo(0, 2); c.quadraticCurveTo(-26, 16 - wv, -50, 32 + wv); c.lineTo(-40, 40 + wv); c.quadraticCurveTo(-20, 22 - wv, 2, 12);
    });
    o.restore();
    // body
    shp(o, m, NAVY, c => rr(c, -44, -162, 88, 106, 30), c => {
      c.fillStyle = P.accD; c.fillRect(-60, -96, 120, 17);
      c.fillStyle = P.acc; c.fillRect(-60, -96, 120, 6);
      c.strokeStyle = 'rgba(255,255,255,0.10)'; c.lineWidth = 4;
      c.beginPath(); c.moveTo(-30, -160); c.lineTo(22, -100); c.stroke();
      c.beginPath(); c.moveTo(30, -160); c.lineTo(-10, -118); c.stroke();
    });
    // head
    o.save(); o.translate(0, P.headY || 0); o.translate(0, -228); o.rotate(P.headTilt || 0); o.translate(0, 228);
    shp(o, m, '#222a4e', c => c.arc(0, -228, 74, 0, TAU), c => {
      c.fillStyle = SKIN; c.beginPath(); rr(c, -34, -251, 118, 46, 22); c.fill();
      c.fillStyle = P.acc; c.fillRect(-80, -292, 160, 22);
      c.fillStyle = 'rgba(255,255,255,0.35)'; c.fillRect(-80, -292, 160, 5);
      c.fillStyle = '#d9d2c0'; c.beginPath(); c.arc(30, -281, 9, 0, TAU); c.fill(); // headband plate
      c.strokeStyle = 'rgba(255,255,255,0.09)'; c.lineWidth = 4; c.beginPath(); c.arc(0, -228, 56, Math.PI * 1.15, Math.PI * 1.55); c.stroke();
    });
    if (m === 'f') {
      eyes(o, P, 14, 48, -228);
      if (P.blush) { o.fillStyle = 'rgba(255,120,140,0.5)'; o.beginPath(); o.ellipse(66, -212, 9, 5, 0, 0, TAU); o.fill(); }
    }
    o.restore();
    // front arm (+ fan)
    limb(o, m, NAVY2, 12, -142, P.armF ?? -10, 60, 25, 15, false, null, P.fan != null ? (oo, mm, len) => {
      oo.save(); oo.translate(0, len); oo.rotate(P.fanRot || 0); fanShape(oo, mm, P.fan); oo.restore();
    } : null);
    if (m === 'f' && P.dizzy) stars(o, 0, -310, t);
    o.restore();
  }
}

// --- samurai -----------------------------------------------------------------
function drawSamurai(o, P) {
  const A = P.armor, AD = P.armorD, GOLD = '#e8b339', HAK = '#3d3554';
  const t = P.time || 0;
  const leanFrame = () => { o.translate(0, -72); o.rotate(P.lean || 0); o.translate(0, 72); };
  const lace = (c, x, y, w, h, step = 13) => { c.strokeStyle = GOLD; c.lineWidth = 3.5; for (let yy = y + step; yy < y + h; yy += step) { c.beginPath(); c.moveTo(x, yy); c.lineTo(x + w, yy); c.stroke(); } };
  const sode = (oo, mm, len) => { shp(oo, mm, AD, c => rr(c, -24, -16, 48, 50, 8), c => lace(c, -24, -16, 48, 50, 12)); };
  for (const m of ['b', 'f']) {
    o.save(); leanFrame();
    limb(o, m, AD, -8, -146, P.armB ?? -15, 58, 28, 15, false, SKIN, sode);
    o.restore();
    limb(o, m, HAK, -15, -72, P.legB ?? -6, 64, 40, 0, true, null);
    limb(o, m, '#463d60', 15, -72, P.legF ?? 6, 64, 40, 0, true, null);
    o.save(); leanFrame();
    // skirt plates
    shp(o, m, A, c => { rr(c, -56, -100, 36, 48, 6); rr(c, -18, -100, 36, 52, 6); rr(c, 20, -100, 36, 48, 6); }, c => lace(c, -60, -100, 120, 52, 12));
    // body
    shp(o, m, A, c => rr(c, -50, -168, 100, 82, 22), c => {
      lace(c, -50, -150, 100, 70, 14);
      c.fillStyle = AD; c.fillRect(-50, -168, 100, 20);
      c.fillStyle = 'rgba(255,255,255,0.12)'; c.fillRect(-50, -168, 100, 6);
    });
    if (m === 'f' && P.crinkle) crinkles(o, -50, -170, 100, 120, 3);
    // head
    o.save(); o.translate(0, P.headY || 0); o.translate(0, -222); o.rotate(P.headTilt || 0); o.translate(0, 222);
    shp(o, m, AD, c => { c.moveTo(-50, -252); c.lineTo(-98, -184); c.lineTo(-30, -172); c.lineTo(-4, -222); c.closePath(); }, c => lace(c, -100, -250, 100, 80, 13));
    shp(o, m, SKIN, c => c.arc(4, -218, 62, 0, TAU));
    // helmet dome
    shp(o, m, P.helm || '#2a2440', c => { c.arc(0, -236, 68, Math.PI, TAU); c.lineTo(88, -226); c.lineTo(84, -218); c.lineTo(-70, -222); c.closePath(); }, c => {
      c.fillStyle = GOLD; c.fillRect(-80, -232, 180, 7);
      c.strokeStyle = 'rgba(255,255,255,0.13)'; c.lineWidth = 4;
      for (let a = -0.8; a <= 0.8; a += 0.4) { c.beginPath(); c.moveTo(0, -236); c.lineTo(Math.sin(a) * 72, -236 - Math.cos(a) * 72); c.stroke(); }
    });
    // crest
    o.save(); o.translate(18, -296);
    if (P.crest === 'moon') shp(o, m, GOLD, c => { c.arc(0, -30, 66, 0.15, Math.PI - 0.15); c.arc(0, -46, 50, Math.PI - 0.1, 0.1, true); c.closePath(); });
    else if (P.crest === 'spike') shp(o, m, GOLD, c => { c.moveTo(-10, 12); c.lineTo(4, -70); c.lineTo(14, 12); c.closePath(); });
    else if (P.crest === 'sun') { shp(o, m, GOLD, c => c.arc(0, -6, 22, 0, TAU)); if (m === 'f') { o.fillStyle = '#d23a4a'; o.beginPath(); o.arc(0, -6, 11, 0, TAU); o.fill(); } }
    else shp(o, m, GOLD, c => { c.moveTo(-20, 10); c.quadraticCurveTo(-40, -20, -30, -46); c.quadraticCurveTo(-18, -18, -6, 8); c.moveTo(10, 10); c.quadraticCurveTo(34, -18, 40, -46); c.quadraticCurveTo(46, -14, 24, 10); });
    o.restore();
    if (m === 'f') {
      P.brow = P.brow ?? 1; P.browW = 8;
      eyes(o, P, 18, 50, -214, 0.95);
      // nose + mustache + mouth
      o.fillStyle = '#e3b48a'; o.beginPath(); o.ellipse(62, -198, 8, 6, 0, 0, TAU); o.fill();
      o.fillStyle = INK;
      const mw = Math.sin(t * 7) * (P.talk ? 3 : 0);
      o.beginPath();
      o.moveTo(56, -190); o.quadraticCurveTo(34, -196 + mw, 20, -180); o.quadraticCurveTo(36, -186, 56, -184);
      o.moveTo(62, -190); o.quadraticCurveTo(80, -196 - mw, 90, -182); o.quadraticCurveTo(78, -186, 62, -184);
      o.fill();
      const mo = P.mouth || 'n';
      if (mo === 'o' || (P.talk && Math.sin(t * 22) > 0)) { o.beginPath(); o.ellipse(52, -170, 9, 8, 0, 0, TAU); o.fill(); }
      else if (mo === 'g') { o.fillStyle = '#fff'; o.fillRect(36, -177, 30, 12); o.strokeStyle = INK; o.lineWidth = 3; o.strokeRect(36, -177, 30, 12); o.beginPath(); o.moveTo(46, -177); o.lineTo(46, -165); o.moveTo(56, -177); o.lineTo(56, -165); o.stroke(); }
      else { o.strokeStyle = INK; o.lineWidth = 4; o.lineCap = 'round'; o.beginPath(); o.moveTo(42, -170); o.lineTo(60, -171); o.stroke(); }
    }
    o.restore();
    // sword + front arm
    if (P.sword) {
      o.save(); o.translate(14, -146); o.rotate(-(P.armF ?? 0) * DEG); o.translate(0, 58); o.rotate(Math.PI - (P.swordA ?? 90) * DEG);
      swordShape(o, m); o.restore();
    }
    limb(o, m, AD, 14, -146, P.armF ?? 15, 58, 28, 15, false, SKIN, sode);
    if (m === 'f' && P.dizzy) stars(o, 10, -330, t);
    o.restore();
  }
}

// --- origami crane (former samurai boss) ----------------------------------
function drawCrane(o, P) {
  const C = '#d23a4a', C2 = '#a82536', C3 = '#ec6170';
  const f = P.flap ?? 0.3; // wing lift (-0.3 down .. 1 up)
  for (const m of ['b', 'f']) {
    shp(o, m, C2, c => { c.moveTo(-28, -60); c.lineTo(22, -60); c.lineTo(-18 - 20 * f, -60 - 110 * f); c.closePath(); });
    shp(o, m, C, c => { c.moveTo(-70, -64); c.lineTo(0, -88); c.lineTo(62, -64); c.lineTo(0, -30); c.closePath(); }, c => {
      c.fillStyle = C2; c.beginPath(); c.moveTo(-70, -64); c.lineTo(62, -64); c.lineTo(0, -30); c.fill();
      c.strokeStyle = 'rgba(255,255,255,0.3)'; c.lineWidth = 2; c.beginPath(); c.moveTo(0, -88); c.lineTo(0, -30); c.stroke();
    });
    shp(o, m, C, c => { c.moveTo(-40, -66); c.lineTo(-104, -150); c.lineTo(-92, -152); c.lineTo(-22, -60); c.closePath(); });
    shp(o, m, C3, c => { c.moveTo(26, -64); c.lineTo(84, -156); c.lineTo(94, -152); c.lineTo(46, -60); c.closePath(); });
    shp(o, m, C3, c => { c.moveTo(84, -156); c.lineTo(118, -140); c.lineTo(94, -146); c.closePath(); });
    shp(o, m, C, c => { c.moveTo(-26, -62); c.lineTo(26, -62); c.lineTo(-8 - 26 * f, -62 - 120 * f); c.closePath(); }, c => {
      c.strokeStyle = 'rgba(255,255,255,0.28)'; c.lineWidth = 2; c.beginPath(); c.moveTo(0, -62); c.lineTo(-8 - 26 * f, -62 - 120 * f); c.stroke();
    });
    if (m === 'f') {
      // tiny helmet crest + mustache: it's still the boss
      o.fillStyle = '#e8b339'; o.beginPath(); o.moveTo(86, -158); o.lineTo(80, -178); o.lineTo(94, -160); o.fill();
      o.fillStyle = INK; o.beginPath(); o.arc(92, -150, 2.6, 0, TAU); o.fill();
      o.beginPath(); o.moveTo(100, -144); o.quadraticCurveTo(94, -138, 88, -142); o.quadraticCurveTo(95, -140, 100, -142); o.fill();
    }
  }
}

// flat folded square / triangle stage of the fold finisher
function drawFoldPaper(o, P) {
  const C = '#d23a4a', C2 = '#f08a95';
  const s = 150, stage = P.stage, u = P.u;
  for (const m of ['b', 'f']) {
    if (stage === 0) { // square with the boss's face on it
      shp(o, m, C, c => rr(c, -s / 2, -s - 10, s, s, 4), c => { c.strokeStyle = 'rgba(255,255,255,0.3)'; c.lineWidth = 3; c.beginPath(); c.moveTo(-s / 2, -10); c.lineTo(s / 2, -s - 10); c.stroke(); });
      // diagonal flap folding over (top-left half rotates across the diagonal)
      if (u > 0) {
        const k = Math.cos(u * Math.PI);
        o.save(); o.translate(0, -s / 2 - 10); o.rotate(-Math.PI / 4); o.scale(1, k); o.rotate(Math.PI / 4);
        shp(o, m, k > 0 ? C : C2, c => { c.moveTo(-s / 2, -s / 2); c.lineTo(s / 2, -s / 2); c.lineTo(-s / 2, s / 2); c.closePath(); });
        o.restore();
      }
    } else { // triangle, squashing for the final paper-flip reveal
      shp(o, m, C2, c => { c.moveTo(-s / 2, -10); c.lineTo(s / 2, -s - 10); c.lineTo(s / 2, -10); c.closePath(); });
    }
    if (m === 'f') { // face
      const fx = stage === 0 ? 0 : 30, fy = stage === 0 ? -s / 2 - 10 : -50;
      o.fillStyle = INK;
      o.beginPath(); o.ellipse(fx - 18, fy - 8, 6, 9, 0, 0, TAU); o.ellipse(fx + 18, fy - 8, 6, 9, 0, 0, TAU); o.fill();
      o.beginPath(); o.moveTo(fx, fy + 10); o.quadraticCurveTo(fx - 18, fy + 4, fx - 30, fy + 18); o.quadraticCurveTo(fx - 16, fy + 12, fx, fy + 16);
      o.moveTo(fx, fy + 10); o.quadraticCurveTo(fx + 18, fy + 4, fx + 30, fy + 18); o.quadraticCurveTo(fx + 16, fy + 12, fx, fy + 16); o.fill();
    }
  }
}
