// Pop-up book stage: sky, moon + clouds, mountains/pagoda, village, bamboo + lanterns, walkway, corner wall.
'use strict';
const LAYER = { x0: -700, y0: -200, w: 2600, h: 2300, S: 1.0 };
const BG = {};

function layerCanvas() {
  const c = makeCanvas(Math.round(LAYER.w * LAYER.S), Math.round(LAYER.h * LAYER.S));
  const x = c.getContext('2d');
  x.setTransform(LAYER.S, 0, 0, LAYER.S, -LAYER.x0 * LAYER.S, -LAYER.y0 * LAYER.S);
  return [c, x];
}

function crease(x, x1, y1, x2, y2, a = 0.08) { // fold line: light + dark pair
  x.save(); x.lineWidth = 2;
  x.strokeStyle = `rgba(255,255,255,${a})`; x.beginPath(); x.moveTo(x1, y1); x.lineTo(x2, y2); x.stroke();
  x.strokeStyle = `rgba(0,0,0,${a * 1.6})`; x.beginPath(); x.moveTo(x1 + 3, y1); x.lineTo(x2 + 3, y2); x.stroke();
  x.restore();
}

function roofPath(c, cx, y, w, h, flare = 26) {
  c.moveTo(cx - w / 2 - flare, y - 10); c.quadraticCurveTo(cx - w / 2 + 10, y - 2, cx - w / 2 + 30, y - h);
  c.lineTo(cx + w / 2 - 30, y - h); c.quadraticCurveTo(cx + w / 2 - 10, y - 2, cx + w / 2 + flare, y - 10);
  c.quadraticCurveTo(cx, y + 6, cx - w / 2 - flare, y - 10); c.closePath();
}

function buildBackground() {
  const R = rng(42);
  // sky (screen-space)
  {
    const c = makeCanvas(W, H), x = c.getContext('2d');
    const g = x.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#120f33'); g.addColorStop(0.35, '#2b2463'); g.addColorStop(0.62, '#5a3f84'); g.addColorStop(0.75, '#8a5a8e'); g.addColorStop(1, '#3a2a55');
    x.fillStyle = g; x.fillRect(0, 0, W, H);
    for (let i = 1; i < 4; i++) crease(x, i * W / 4 + (R() - .5) * 60, 0, i * W / 4 + (R() - .5) * 60, H, 0.035);
    BG.sky = c;
    BG.stars = []; for (let i = 0; i < 70; i++) BG.stars.push({ x: R() * W, y: R() * 1000, r: 3 + R() * 6, ph: R() * TAU, f: [1, 2, 0.5, 1.5][i % 4] });
  }
  // mountains + pagoda (p=0.15)
  {
    const [c, x] = layerCanvas();
    cut(x, k => { k.moveTo(-700, 1180); k.lineTo(-300, 900); k.lineTo(-80, 1010); k.lineTo(240, 820); k.lineTo(560, 1040); k.lineTo(900, 870); k.lineTo(1300, 1060); k.lineTo(1900, 880); k.lineTo(1900, 2100); k.lineTo(-700, 2100); k.closePath(); }, '#3a3070', { b: 8, detail: k => {
      k.fillStyle = '#f0ecf7'; k.beginPath(); k.moveTo(240, 820); k.lineTo(300, 862); k.lineTo(270, 870); k.lineTo(240, 856); k.lineTo(205, 872); k.lineTo(185, 858); k.closePath(); k.fill();
      k.beginPath(); k.moveTo(900, 870); k.lineTo(955, 908); k.lineTo(925, 915); k.lineTo(895, 902); k.lineTo(860, 912); k.lineTo(845, 898); k.closePath(); k.fill();
    } });
    // pagoda silhouette
    const px = 70;
    for (let i = 0; i < 5; i++) {
      const y = 1090 - i * 62, w = 190 - i * 26;
      cut(x, k => k.rect(px - w / 2 + 22, y - 2, w - 44, 52), '#2d2660', { b: 6, sx: 4, sy: 5 });
      cut(x, k => roofPath(k, px, y + 4, w, 26), '#221d4d', { b: 6, sx: 4, sy: 5 });
      x.fillStyle = '#ffcf6b'; x.fillRect(px - 8, y + 18, 16, 14);
    }
    cut(x, k => k.rect(px - 4, 740, 8, 90), '#221d4d', { b: 5 });
    cut(x, k => { k.moveTo(-700, 1220); k.quadraticCurveTo(-200, 1100, 300, 1190); k.quadraticCurveTo(800, 1110, 1300, 1180); k.quadraticCurveTo(1600, 1130, 1900, 1170); k.lineTo(1900, 2100); k.lineTo(-700, 2100); k.closePath(); }, '#2a2358', { b: 8 });
    crease(x, 540, -200, 540, 2100, 0.05);
    BG.mtn = c;
  }
  // village (p=0.4)
  {
    const [c, x] = layerCanvas();
    const houses = [[-520, 200, 170], [-280, 230, 210], [-40, 190, 160], [200, 240, 230], [460, 200, 180], [700, 250, 220], [960, 210, 170], [1210, 240, 210], [1460, 200, 180], [1700, 230, 200]];
    houses.forEach(([cx, w, h], i) => {
      const base = 1290, top = base - h;
      cut(x, k => k.rect(cx - w / 2, top, w, h), i % 2 ? '#e9dcc0' : '#ddd0b2', { b: 8, detail: k => {
        k.fillStyle = '#5b3b2e'; k.fillRect(cx - w / 2, top, 10, h); k.fillRect(cx + w / 2 - 10, top, 10, h); k.fillRect(cx - w / 2, top + h * 0.45, w, 8);
        // glowing shoji window
        const ww = w * 0.42, wx = cx - ww / 2 + (i % 3 - 1) * 30, wy = top + 22;
        k.fillStyle = (i % 4 === 2) ? '#7a6a8a' : '#ffd77a'; k.fillRect(wx, wy, ww, h * 0.32);
        k.strokeStyle = '#5b3b2e'; k.lineWidth = 3;
        for (let gx = wx; gx <= wx + ww + 1; gx += ww / 4) { k.beginPath(); k.moveTo(gx, wy); k.lineTo(gx, wy + h * 0.32); k.stroke(); }
        for (let gy = wy; gy <= wy + h * 0.32 + 1; gy += h * 0.32 / 3) { k.beginPath(); k.moveTo(wx, gy); k.lineTo(wx + ww, gy); k.stroke(); }
        k.fillStyle = '#4a3226'; k.fillRect(cx + w * 0.12, top + h * 0.55, w * 0.22, h * 0.45);
      } });
      cut(x, k => roofPath(k, cx, top + 6, w + 30, 54, 30), '#3c3f6e', { b: 8, detail: k => {
        k.strokeStyle = 'rgba(255,255,255,0.12)'; k.lineWidth = 3;
        for (let tx = cx - w / 2 - 20; tx < cx + w / 2 + 30; tx += 16) { k.beginPath(); k.moveTo(tx, top - 50); k.lineTo(tx, top + 10); k.stroke(); }
        k.fillStyle = '#2b2d55'; k.fillRect(cx - w / 2 - 40, top - 52, w + 80, 8);
      } });
    });
    // torii gate
    const tx = 1080;
    cut(x, k => { k.rect(tx - 90, 1000, 20, 290); k.rect(tx + 70, 1000, 20, 290); }, '#d8402f', { b: 8 });
    cut(x, k => { k.moveTo(tx - 140, 985); k.quadraticCurveTo(tx, 1000, tx + 140, 985); k.lineTo(tx + 128, 1004); k.quadraticCurveTo(tx, 1016, tx - 128, 1004); k.closePath(); k.rect(tx - 110, 1032, 220, 16); }, '#d8402f', { b: 8, detail: k => { k.fillStyle = '#2a2236'; k.fillRect(tx - 150, 980, 300, 8); } });
    crease(x, 300, 700, 300, 1300, 0.06); crease(x, 840, 700, 840, 1300, 0.06);
    BG.vil = c;
  }
  // bamboo grove (p=0.7)
  {
    const [c, x] = layerCanvas();
    const xs = [-560, -470, -150, -90, 60, 330, 610, 900, 960, 1240, 1520, 1600, 1800];
    xs.forEach((bx, i) => {
      const w = 26 + (i % 3) * 6, top = 380 + (i % 4) * 60, col = i % 2 ? '#3f8a6e' : '#357a61';
      cut(x, k => rr(k, bx - w / 2, top, w, 1360 - top, 8), col, { b: 8, detail: k => {
        k.fillStyle = 'rgba(255,255,255,0.18)'; k.fillRect(bx - w / 2 + 4, top, 5, 1360);
        k.fillStyle = '#245544'; for (let y = top + 90; y < 1360; y += 120) k.fillRect(bx - w / 2, y, w, 7);
      } });
      for (let j = 0; j < 4; j++) {
        const ly = top + 120 + j * 170 + (i % 2) * 40, dir = (j + i) % 2 ? 1 : -1;
        cut(x, k => { k.moveTo(bx, ly); k.quadraticCurveTo(bx + dir * 50, ly - 30, bx + dir * 110, ly - 6); k.quadraticCurveTo(bx + dir * 50, ly + 6, bx, ly); }, '#4fa07e', { b: 6, sx: 5, sy: 6 });
      }
    });
    BG.bam = c;
  }
  // walkway (p=1) with a low fence behind it
  {
    const [c, x] = layerCanvas();
    for (let px = -700; px < 1900; px += 140) cut(x, k => rr(k, px, 1225, 22, 150, 4), '#6e4430', { b: 7 });
    cut(x, k => { k.rect(-700, 1250, 2600, 16); k.rect(-700, 1300, 2600, 12); }, '#7d4e36', { b: 7 });
    cut(x, k => k.rect(-700, 1372, 2600, 760), '#9a6440', { b: 10, sy: -8, detail: k => {
      for (let y = 1372, i = 0; y < 2140; y += 64, i++) {
        k.fillStyle = i % 2 ? 'rgba(0,0,0,0.06)' : 'rgba(255,255,255,0.04)'; k.fillRect(-700, y, 2600, 64);
        k.fillStyle = '#6d4129'; k.fillRect(-700, y, 2600, 5);
        for (let px = -700 + (i % 2) * 170; px < 1900; px += 340) k.fillRect(px, y, 5, 64);
      }
      k.fillStyle = 'rgba(0,0,0,0.18)'; k.fillRect(-700, 1372, 2600, 14);
    } });
    crease(x, -700, 1372, 1900, 1372, 0.12);
    BG.walk = c;
  }
  // corner wall (pop-up flap) world coords x 640.., base y 1400
  {
    const c = makeCanvas(760, 760), x = c.getContext('2d');
    x.translate(20, 20); // local: x 0..700 ~ world 640..1340, y 0..680 ~ world 720..1400
    cut(x, k => k.rect(0, 70, 700, 650), '#efe6d2', { b: 12, detail: k => {
      k.fillStyle = '#5b3b2e'; k.fillRect(0, 70, 22, 610); k.fillRect(0, 300, 700, 14); k.fillRect(0, 620, 700, 110); k.fillRect(300, 70, 14, 610);
      k.fillStyle = '#ffd77a'; k.fillRect(70, 360, 180, 200);
      k.strokeStyle = '#5b3b2e'; k.lineWidth = 5;
      for (let gx = 70; gx <= 250; gx += 45) { k.beginPath(); k.moveTo(gx, 360); k.lineTo(gx, 560); k.stroke(); }
      for (let gy = 360; gy <= 560; gy += 50) { k.beginPath(); k.moveTo(70, gy); k.lineTo(250, gy); k.stroke(); }
      k.fillStyle = '#e2d6bd'; k.beginPath(); k.arc(150, 190, 62, 0, TAU); k.fill();
      k.strokeStyle = '#5b3b2e'; k.lineWidth = 8; k.beginPath(); k.arc(150, 190, 62, 0, TAU); k.stroke();
      k.lineWidth = 4; k.beginPath(); k.moveTo(150, 128); k.lineTo(150, 252); k.moveTo(88, 190); k.lineTo(212, 190); k.stroke();
      k.strokeStyle = 'rgba(0,0,0,0.12)'; k.lineWidth = 3; k.beginPath(); k.moveTo(0, 340); k.lineTo(700, 340); k.stroke();
    } });
    cut(x, k => { k.moveTo(-26, 86); k.quadraticCurveTo(10, 70, 24, 6); k.lineTo(720, 6); k.lineTo(720, 86); k.closePath(); }, '#3c3f6e', { b: 12, detail: k => {
      k.strokeStyle = 'rgba(255,255,255,0.13)'; k.lineWidth = 3; for (let tx = 0; tx < 720; tx += 18) { k.beginPath(); k.moveTo(tx, 0); k.lineTo(tx, 90); k.stroke(); }
      k.fillStyle = '#2b2d55'; k.fillRect(-30, 0, 760, 10);
    } });
    BG.wall = c;
  }
  // paper grain + vignette (screen-space)
  {
    const c = makeCanvas(W / 2, H / 2), x = c.getContext('2d');
    const id = x.createImageData(c.width, c.height); const R2 = rng(7);
    for (let i = 0; i < id.data.length; i += 4) { const v = 128 + (R2() - .5) * 90; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255; }
    x.putImageData(id, 0, 0);
    // fibres
    x.globalAlpha = 0.25;
    for (let i = 0; i < 700; i++) { x.strokeStyle = R2() > .5 ? '#fff' : '#000'; x.lineWidth = 0.6; x.beginPath(); const a = R2() * W / 2, b = R2() * H / 2; x.moveTo(a, b); x.lineTo(a + (R2() - .5) * 18, b + (R2() - .5) * 18); x.stroke(); }
    BG.grain = c;
    const v = makeCanvas(W, H), y = v.getContext('2d');
    const g = y.createRadialGradient(W / 2, H * 0.48, H * 0.3, W / 2, H * 0.5, H * 0.75);
    g.addColorStop(0, 'rgba(10,5,30,0)'); g.addColorStop(1, 'rgba(10,5,30,0.45)');
    y.fillStyle = g; y.fillRect(0, 0, W, H);
    BG.vig = v;
  }
}
