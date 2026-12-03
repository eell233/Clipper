// Shared helpers: math, easing, paper-cutout drawing primitives.
'use strict';
const W = 1080, H = 1920, D = 60, FPS = 30;
const TAU = Math.PI * 2, DEG = Math.PI / 180;
const PAPER = '#fbf6ea', INK = '#1e1a2e';
const BORDER = 14;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const seg = (t, a, b) => clamp((t - a) / (b - a));
const ease = u => (u < .5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2);
const easeOut = u => 1 - Math.pow(1 - u, 3);
const easeIn = u => u * u * u;
const smooth = u => u * u * (3 - 2 * u);
const backOut = u => { const c1 = 2.0, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); };
const arc01 = u => Math.sin(Math.PI * clamp(u)); // 0 -> 1 -> 0
const between = (t, a, b) => t >= a && t < b;
// "story time" that runs continuously across the loop cut: t in [30,60) -> t-60
const tauOf = t => (t < 30 ? t : t - 60);

function rng(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function rr(c, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  c.moveTo(x + r, y);
  c.arcTo(x + w, y, x + w, y + h, r);
  c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r);
  c.arcTo(x, y, x + w, y, r);
  c.closePath();
}

// Paper shape in two passes: 'b' = white border silhouette, 'f' = colour + clipped detail
function shp(o, m, fill, path, detail, bw) {
  o.beginPath(); path(o);
  if (m === 'b') {
    o.lineJoin = 'round'; o.lineCap = 'round';
    o.lineWidth = bw || BORDER; o.strokeStyle = PAPER; o.stroke();
    o.fillStyle = PAPER; o.fill();
  } else {
    o.fillStyle = fill; o.fill();
    if (detail) { o.save(); o.clip(); detail(o); o.restore(); }
    o.lineJoin = 'round'; o.lineWidth = 3.4; o.strokeStyle = 'rgba(28,18,40,0.9)'; o.stroke(); // ink outline
  }
}

// a limb rotating around (x,y); ang in degrees: 0 = hanging down, 90 = pointing forward, 180 = up
function limb(o, m, fill, x, y, ang, len, wid, hand, foot, handFill, extra) {
  o.save(); o.translate(x, y); o.rotate(-ang * DEG);
  shp(o, m, fill, c => {
    rr(c, -wid / 2, -wid / 2, wid, len + wid / 2, wid / 2);
    if (foot) { c.moveTo(wid * 0.35 + wid * 0.8, len); c.ellipse(wid * 0.35, len, wid * 0.8, wid * 0.45, 0, 0, TAU); }
  }, c => { // fold crease down the limb
    c.strokeStyle = 'rgba(255,255,255,0.08)'; c.lineWidth = 3;
    c.beginPath(); c.moveTo(0, 0); c.lineTo(0, len); c.stroke();
  });
  if (extra) extra(o, m, len);
  if (hand) shp(o, m, handFill || fill, c => c.arc(0, len, hand, 0, TAU));
  o.restore();
}

// generic cutout drawn directly on a context (border + soft offset shadow + fill)
function cut(ctx, path, fill, opt = {}) {
  const k = opt.k || 1;
  ctx.save();
  ctx.shadowColor = opt.shadow || 'rgba(12,6,30,0.35)';
  ctx.shadowOffsetX = (opt.sx ?? 7) * k; ctx.shadowOffsetY = (opt.sy ?? 9) * k; ctx.shadowBlur = (opt.blur ?? 5) * k;
  ctx.beginPath(); path(ctx);
  ctx.lineJoin = 'round'; ctx.lineWidth = opt.b ?? 10; ctx.strokeStyle = opt.border || PAPER;
  if ((opt.b ?? 10) > 0) ctx.stroke();
  ctx.fillStyle = opt.border || PAPER; ctx.fill();
  ctx.restore();
  ctx.beginPath(); path(ctx); ctx.fillStyle = fill; ctx.fill();
  if (opt.detail) { ctx.save(); ctx.clip(); opt.detail(ctx); ctx.restore(); }
}

function makeCanvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
