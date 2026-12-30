// Shared helpers for scene files. A scene exports: default { setup?(api), draw(ctx, t, api) }
export const W = 1080, H = 1920;
export const DATA = window.DATA;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, p) => a + (b - a) * p;
export const prog = (t, a, b) => clamp((t - a) / (b - a));
export const easeIO = p => p < .5 ? 4 * p * p * p : 1 - (-2 * p + 2) ** 3 / 2;
export const easeOut = p => 1 - (1 - p) ** 3;
export const back = p => p <= 0 ? 0 : p >= 1 ? 1 : 1 + 2.7 * (p - 1) ** 3 + 1.7 * (p - 1) ** 2;
export const io = (t, a, b) => easeIO(prog(t, a, b));
export const pop = (t, a, d = .35) => back(prog(t, a, a + d));
export const line = i => DATA.lines[i];
export const word = (i, j) => DATA.lines[i].words[j].s;
export const lineAt = t => { let k = 0; DATA.lines.forEach((l, i) => { if (t >= l.start - .06) k = i; }); return k; };
export function rng(s) { return () => { s |= 0; s = s + 0x6D2B79F5 | 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; }; }
export function rr(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }
export function at(c, x, y, s, r, f) { c.save(); c.translate(x, y); c.rotate(r || 0); c.scale(s, s); f(c); c.restore(); }

// Splits every line into short caption groups; breaks on punctuation or max width. Never wider than CAPTION_W, so the app buttons on the right stay clear (viral-2d skill).
export const CAPTION_W = 690;
export function groups(ctx, font, maxW, maxWords = 4) {
  maxW = Math.min(maxW, CAPTION_W); ctx.font = font; const out = [];
  for (const l of DATA.lines) {
    let g = [];
    const flush = () => { if (g.length) out.push({ words: g, s: g[0].s }); g = []; };
    for (const w of l.words) {
      if (g.length && (g.length >= maxWords || ctx.measureText([...g, w].map(x => x.w).join(' ')).width > maxW)) flush();
      g.push(w); if (/[.,?!:;]$/.test(w.w)) flush();
    }
    flush();
  }
  // a lone short word reads as a flash: join it to its neighbour when it fits
  for (let i = out.length - 1; i > 0; i--) {
    const a = out[i - 1], b = out[i];
    if ((a.words.length === 1 || b.words.length === 1) && b.s - a.words.at(-1).e < .12 && a.words.length + b.words.length <= maxWords + 1 &&
      ctx.measureText([...a.words, ...b.words].map(x => x.w).join(' ')).width <= maxW) { a.words.push(...b.words); out.splice(i, 1); }
  }
  out.forEach((g, i) => { g.e = i + 1 < out.length ? Math.min(out[i + 1].s, g.words.at(-1).e + .5) : DATA.duration; });
  if (out.length) out[0].s = 0;      // the first words are there in the very first frame
  return out;
}
export function captions(ctx, t, gs, o) {
  const g = gs.find(g => t >= g.s - .03 && t < g.e - .03); if (!g) return;
  ctx.save(); ctx.font = o.font; ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
  const sp = ctx.measureText(' ').width * (o.stroke ? 1.45 : 1), ws = g.words.map(w => ctx.measureText(w.w).width);
  const tw = ws.reduce((a, b) => a + b, 0) + sp * (ws.length - 1), k = .92 + .08 * easeOut(prog(t, g.s - .03, g.s + .1));
  ctx.translate(W / 2, o.y); ctx.scale(k, k);
  if (o.box) { ctx.save(); if (o.boxShadow) { ctx.shadowColor = o.boxShadow; ctx.shadowBlur = 18; ctx.shadowOffsetY = 8; } ctx.fillStyle = o.box; rr(ctx, -tw / 2 - 34, -o.size * .92, tw + 68, o.size * 1.32, o.radius ?? 26); ctx.fill(); ctx.restore(); }
  let x = -tw / 2;
  g.words.forEach((w, i) => {
    const on = t >= w.s - .03;
    if (o.stroke) { ctx.lineJoin = 'round'; ctx.lineWidth = o.strokeW || 16; ctx.strokeStyle = o.stroke; ctx.strokeText(w.w, x, 0); }
    x += ws[i] + sp;
  });
  x = -tw / 2;
  g.words.forEach((w, i) => {
    const now = t >= w.s - .03 && (i + 1 === g.words.length || t < g.words[i + 1].s - .03);
    ctx.fillStyle = now ? o.active : o.color; ctx.fillText(w.w, x, 0); x += ws[i] + sp;
  });
  ctx.restore();
}
