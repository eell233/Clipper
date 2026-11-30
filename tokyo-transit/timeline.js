// Direction of "Two Rings 二つの環": facts, growth phases, camera, printed annotations, counter, subtitles, sound cues.
// Film time = story time (no WARP). Every number shown on screen is in FX; FACTS.md holds the source of each.
import { clamp, lerp, seg, ss, eio, eo, ei, back, hash } from '/core/lib.js';

const DUR = 61;
const W = v => v * 100;
export const VO = { v01: 2.3, v02: 6.6, v03: 16.2, v04: 18.5, v05: 24.2, v06: 30.9, v07: 40.4, v08: 44.4, v09: 54.0 };
const words = await (await fetch('voices/words.json')).json();
const lines = await (await fetch('lines.json')).json();
const norm = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const at = (id, w, k = 0, which = 1) => { let n = 0; for (const x of words[id]) if (norm(x[0]).startsWith(norm(w)) && n++ === k) return VO[id] + Math.max(0, x[which]); throw new Error(`word ${w} not in ${id}`); };
const endOf = id => VO[id] + words[id][words[id].length - 1][2];

// ------------------------------------------------------------------ facts (see FACTS.md)
export const FX = { loopDate: '1925.11.1', firstDate: '1927.12.30', firstKm: 2.2, oedoDate: '2000.12.12', metroKm: 195.0, toeiKm: 109.0, nowKm: 304.0, nowYear: 2026 };

// ------------------------------------------------------------------ growth phases
const tAsakusa = at('v02', 'asakusa', 0, 2), tUeno = at('v02', 'uno');       // the tip leaves Ueno on the word and reaches Asakusa with it
const tSumida = at('v04', 'sumida');
const tClose = at('v06', 'second', 0, 2) + .15;                                // the second ring closes on "second"
const P = (path, a, b, t0, t1, year, extra = {}) => ({ path, a, b, t0, t1, year, ...extra });
const PHASES = [
  P('JY', 'IKB', 'IKB', 2.6, 6.0, 1925, { bLast: true, yearLabel: '1925', lin: true }),
  P('G', 'UEN', 'AKS', tUeno - .1, tAsakusa, 1927, { yearLabel: '1927', lin: true }),
  P('G', 'UEN', 'SBY', 14.3, 16.0, 1939),
  P('M', 'IKB', 'OGK', 16.4, 18.2, 1954, { yearLabel: '1954' }),
  P('A', 'OSG', 'NMK', 18.3, 19.6, 1960, { yearLabel: '1960' }),
  P('H', 'KSJ', 'NMG', 19.0, 20.4, 1961, { yearLabel: '1961' }),
  P('T', 'NKN', 'NFB', 0, 0, 1964, { yearLabel: '1964', keys: [[20.2, 'NKN'], [21.0, 'TDB'], [21.6, 'KYB'], [tSumida + .75, 'MNC'], [tSumida + 1.4, 'NFB']] }),
  P('I', 'NTK', 'MGR', 22.9, 24.0, 1968, { yearLabel: '1968' }),
  P('C', 'KSJ', 'YUH', 23.3, 24.4, 1969, { yearLabel: '1969' }),
  P('Y', 'WKS', 'SKB', 24.3, 25.4, 1974, { yearLabel: '1974' }),
  P('Z', 'SBY', 'OSG', 25.0, 26.1, 1978, { yearLabel: '1978' }),
  P('S', 'SJK', 'MYW', 25.2, 26.1, 1978, { yearLabel: '1978' }),
  P('N', 'AIW', 'MGR', 26.9, 28.1, 1991, { yearLabel: '1991' }),
  P('E2', 'HKG', 'NRM', 27.4, 28.2, 1991, { yearLabel: '1991' }),
  P('E', 'TCM', 'TCM', 31.4, tClose, 2000, { bLast: true, lin: true }),
  P('E2', 'NRM', 'TCM', tClose - 1.1, tClose, 2000, { lin: true }),
  P('F', 'WKS', 'SBY', 40.6, 43.0, 2008, { yearLabel: '2008' }),
];
export const T = { tUeno, tAsakusa, tSumida, tClose };

// ------------------------------------------------------------------ helpers filled at init
let H = null;
const st = id => { const n = H.SNODE[id]; return [n.cx, n.cy]; };
function phaseTip(idx, t) { const o = H.PH[idx]; const s = o.t0 >= t ? o.s0 : o.t1 <= t ? o.s1 : lerp(o.s0, o.s1, clamp(o.f(t))); return H.pointAt(o.path, s); }
function smoothTip(idx, t, span = .5) { let x = 0, y = 0; for (let k = -4; k <= 4; k++) { const q = phaseTip(idx, t + k * span / 4); x += q[0]; y += q[1]; } return [x / 9, y / 9]; }

// ------------------------------------------------------------------ camera (x, y in G; z in px per world unit = px/G ÷ 100)
const lz = (a, b, u) => Math.exp(lerp(Math.log(a), Math.log(b), u));
const C = (x, y, z, tilt = 0, head = 0, ap = 0, far) => ({ x: W(x), y: W(y), z, tilt, head, ap, far });
function mixCam(a, b, u) { return { x: lerp(a.x, b.x, u), y: lerp(a.y, b.y, u), z: lz(a.z, b.z, u), tilt: lerp(a.tilt, b.tilt, u), head: lerp(a.head, b.head, u), ap: lerp(a.ap || 0, b.ap || 0, u), far: b.far ?? a.far, focus: 1 }; }
const KEYS = [
  [0.0, C(6.2, 29.6, .95, 46, -12, 18)],
  [2.1, C(6.8, 29.3, .86, 40, -9, 16)],
  [4.6, C(16, 17, .43, 12, 0, 4)],
  [7.2, C(16.4, 16.6, .45, 8, 0, 3)],
  [tUeno - .5, C(22.2, 11.3, 1.9, 26, -6, 16)],
  [tAsakusa + .2, C(23.0, 11.3, 2.0, 22, -4, 14)],
  [14.2, C(22.9, 11.4, 1.95, 20, -3, 12)],
  [15.8, C(17.5, 16.5, .55, 14, 0, 6)],
  [20.6, C(18.8, 16.0, .46, 7, 0, 3)],
  [tSumida - .2, C(24.3, 17.6, 1.6, 58, -12, 26)],
  [tSumida + .7, C(25.0, 18.2, 1.55, 60, -14, 26)],
  [24.2, C(18.6, 15.8, .385, 4, 0, 2)],
  [26.4, C(18.4, 15.8, .38, 2, 0, 1)],
  [28.2, C(11.5, 12.5, .5, 10, 4, 6)],
  [30.4, C(10.6, 16.0, .78, 20, 6, 12)],
];
function camera(t) {
  if (t >= 30.4 && t < tClose + .4) {                       // ride the second ring: follow the tip, wide enough to read it
    const iE = H.PH.findIndex(o => o.path.key === 'E'), tp = smoothTip(iE, Math.max(t, 31.4), 1.2);
    const ride = { x: tp[0] + 60, y: tp[1] + 40, z: .58, tilt: 20, head: 4, ap: 12, focus: 1 };
    if (t < 31.6) return mixCam(keyCam(30.4), ride, eio(seg(t, 30.4, 31.6)));
    const k = t - tClose; if (k > -.3 && k < .4) ride.z *= 1 + .06 * Math.exp(-Math.abs(k) * 6);
    return ride;
  }
  if (t >= tClose + .4) {
    const rings = C(17.6, 16.6, .44, 0, 0, 0);
    if (t < 40.4) return mixCam(camera(tClose + .399), rings, eio(seg(t, tClose + .4, tClose + 1.8)));
    const f08 = C(13.5, 13.5, .43, 6, 0, 3);
    if (t < 43.4) return mixCam(rings, f08, eio(seg(t, 40.4, 41.6)));
    if (t < 52.6) {
      const sw = sweep(t);
      if (t < 44.8) return mixCam(f08, sweep(44.8), eio(seg(t, 43.4, 44.8)));
      return sw;
    }
    const end = C(18.8, 16.0, .35, 0, 0, 0);
    return mixCam(sweep(52.6), end, eio(seg(t, 52.6, 54.6)));
  }
  return keyCam(t);
}
function keyCam(t) {
  if (t <= KEYS[0][0]) return KEYS[0][1];
  for (let i = 1; i < KEYS.length; i++) if (t <= KEYS[i][0]) { const [ta, a] = KEYS[i - 1], [tb, b] = KEYS[i]; return mixCam(a, b, eio(seg(t, ta, tb))); }
  return KEYS[KEYS.length - 1][1];
}
function sweep(t) {
  const u = seg(t, 44.8, 52.6);
  return { x: W(lerp(14.6, 21.6, u)), y: W(lerp(21.0, 15.2, u)), z: .92, tilt: lerp(57, 62, u), head: lerp(24, -16, ss(u)), ap: 24, far: 9, focus: 1 };
}

// ------------------------------------------------------------------ sheet furniture (printed)
const SHEET = [W(-.6), W(-.6), W(38.4), W(32.6)];
const NAVY = '#24346e';
function rt(c, R, id, s, x, y, size, a = 1, screen = false) {
  if (!R || !R.regW) return;
  const w = c.measureText(s).width, al = c.textAlign, x0 = al === 'center' ? x - w / 2 : al === 'right' ? x - w : x, y0 = y - size * .9, y1 = y + size * .25;
  if (screen) R.regS(id, s, x0, y0, x0 + w, y1, a); else R.regW(id, s, x0, y0, x0 + w, y1, a, 12);
}
function furniture(c, t, view, k) {
  const { F, INK, MUTED } = k;
  // south-west cartouche: the film's title is the map's name
  const x = W(1.2), y = W(27.6);
  c.save(); c.textBaseline = 'alphabetic'; c.textAlign = 'left';
  c.fillStyle = INK; c.fillRect(x, y - 110, 140, 14);
  c.font = F(800, 130); c.fillText('二つの環', x, y + 40); rt(c, k, 'cart-zh', '二つの環', x, y + 40, 130);
  c.font = F(700, 64); c.fillText('Two Rings', x + 4, y + 120); rt(c, k, 'cart-en', 'Two Rings', x + 4, y + 120, 64);
  c.font = F(600, 34); c.fillStyle = MUTED; c.fillText('東京の鉄道 1925–2008 · 非公式トリビュート', x + 4, y + 190); rt(c, k, 'cart-n1', '東京の鉄道 1925–2008 · 非公式トリビュート', x + 4, y + 190, 34);
  c.font = F(500, 30); c.fillText("Tokyo's rail, 1925–2008 · unofficial tribute", x + 4, y + 234); rt(c, k, 'cart-n2', "Tokyo's rail, 1925–2008 · unofficial tribute", x + 4, y + 234, 30);
  c.font = F(500, 24); c.fillText('Lines drawn whole at the year their first section opened · selected stations', x + 4, y + 280);
  rt(c, k, 'cart-n3', 'Lines drawn whole at the year their first section opened · selected stations', x + 4, y + 280, 24);
  c.restore();
  endBlock(c, t, k);
}
function endBlock(c, t, K) {
  const a = ss(seg(t, 54.3, 55.2)); if (a <= 0) return;
  const { F, INK, MUTED } = K, x = W(26.6), y = W(2.6);
  c.save(); c.globalAlpha = a; c.textAlign = 'left'; c.textBaseline = 'alphabetic';
  c.fillStyle = 'rgba(242,238,229,.92)'; c.fillRect(x - 60, y - 200, W(11.6), W(8.8));
  c.fillStyle = INK; c.fillRect(x, y - 150, 160, 16);
  c.font = F(800, 150); c.fillText('二つの環', x, y + 30); rt(c, K, 'end-zh', '二つの環', x, y + 30, 150, a);
  c.font = F(700, 80); c.fillText('Two Rings', x + 4, y + 130); rt(c, K, 'end-en', 'Two Rings', x + 4, y + 130, 80, a);
  // the two rings, small, as the mark of the title
  c.lineWidth = 15; c.strokeStyle = '#9ACD32'; c.beginPath(); c.arc(x + 760, y - 30, 70, 0, 7); c.stroke();
  c.strokeStyle = '#B6007A'; c.beginPath(); c.arc(x + 840, y - 30, 70, 0, 7); c.stroke();
  c.font = F(700, 64); c.fillStyle = INK; c.fillText('非公式トリビュート', x + 4, y + 245); rt(c, K, 'end-n1', '非公式トリビュート', x + 4, y + 245, 64, a);
  c.font = F(600, 60); c.fillStyle = MUTED; c.fillText('東京メトロ、都営地下鉄、JR東日本', x + 4, y + 322); c.fillText('とは無関係です', x + 4, y + 392);
  rt(c, K, 'end-n1b', '東京メトロ、都営地下鉄、JR東日本', x + 4, y + 322, 60, a); rt(c, K, 'end-n1c', 'とは無関係です', x + 4, y + 392, 60, a);
  c.font = F(600, 50); c.fillText('Unofficial tribute, not affiliated with', x + 4, y + 472); c.fillText('Tokyo Metro, Toei Subway or JR East', x + 4, y + 532);
  rt(c, K, 'end-n2', 'Unofficial tribute, not affiliated with', x + 4, y + 472, 50, a); rt(c, K, 'end-n2b', 'Tokyo Metro, Toei Subway or JR East', x + 4, y + 532, 50, a);
  c.font = F(700, 50); c.fillStyle = INK; c.fillText(`Tokyo Metro ${FX.metroKm.toFixed(1)} km + Toei ${FX.toeiKm.toFixed(1)} km`, x + 4, y + 615);
  rt(c, K, 'end-n3', `Tokyo Metro ${FX.metroKm.toFixed(1)} km + Toei ${FX.toeiKm.toFixed(1)} km`, x + 4, y + 615, 50, a);
  c.restore();
}
function waterLabels(c, t, view, k) {
  const { F } = k;
  c.save(); c.fillStyle = '#5f88ad'; c.textBaseline = 'middle';
  c.save(); c.translate(W(24.9) + 80, W(9.6)); c.rotate(Math.PI / 2); c.textAlign = 'left';
  c.font = F(700, 26); c.fillText('隅田川', 0, -12); c.font = F(600, 19); c.fillText('Sumida River', 0, 16); c.restore();
  c.textAlign = 'left'; c.font = F(700, 60); c.fillText('東京湾', W(29.6), W(26.6)); c.font = F(600, 40); c.fillText('Tokyo Bay', W(29.6), W(26.6) + 62);
  c.restore();
}

// ------------------------------------------------------------------ printed callouts
function callout(c, K, id, x, y, color, date, zh, en, a, s = 1) {
  if (a <= 0) return;
  const { F, INK } = K;
  c.save(); c.globalAlpha = Math.min(1, a * 2); c.textAlign = 'left'; c.textBaseline = 'alphabetic';
  c.font = F(800, 50 * s); const w = Math.max(c.measureText(date).width, (c.font = F(700, 30 * s), c.measureText(zh).width), (c.font = F(600, 22 * s), c.measureText(en).width));
  const bw = w + 26 * s + 44; c.beginPath(); c.rect(x - 30, y - 70 * s, (bw + 40) * eo(a), 160 * s); c.clip();
  c.fillStyle = 'rgba(242,238,229,.94)'; c.shadowColor = 'rgba(0,0,0,.14)'; c.shadowBlur = 14; c.shadowOffsetY = 4;
  c.beginPath(); c.roundRect(x - 22, y - 62 * s, bw + 22, 146 * s, 8); c.fill(); c.shadowColor = 'transparent';
  c.fillStyle = color; c.fillRect(x, y - 46 * s, 10 * s, 116 * s);
  const ra = a >= .99 ? 1 : 0;
  c.fillStyle = INK; c.font = F(800, 50 * s); c.fillText(date, x + 26 * s, y); rt(c, K, id + '-d', date, x + 26 * s, y, 50 * s, ra);
  c.font = F(700, 30 * s); c.fillText(zh, x + 26 * s, y + 38 * s); rt(c, K, id + '-z', zh, x + 26 * s, y + 38 * s, 30 * s, ra);
  c.font = F(600, 22 * s); c.fillStyle = '#3d3a34'; c.fillText(en, x + 26 * s, y + 68 * s); rt(c, K, id + '-e', en, x + 26 * s, y + 68 * s, 22 * s, ra);
  c.restore();
}
function annotations(c, t, view, k) {
  callout(c, k, 'c1925', W(12.4), W(11.6), '#9ACD32', FX.loopDate, '山手線 環状運転開始', 'Yamanote Line: the loop is closed', seg(t, 4.6, 5.0) * (1 - seg(t, 7.2, 7.5)), 2.1);
  callout(c, k, 'c1927', W(20.9), W(12.75), '#FF9500', FX.firstDate, `銀座線 上野–浅草 ${FX.firstKm} km`, `Ginza Line · Ueno–Asakusa · ${FX.firstKm} km`, seg(t, tAsakusa + .05, tAsakusa + .45) * (1 - seg(t, 14.2, 14.5)), .62);
  callout(c, k, 'c2000', W(2.2), W(18.2), '#B6007A', FX.oedoDate, '大江戸線 環状部 全線開業', 'Ōedo Line: the second ring closes', seg(t, tClose + .5, tClose + .9) * (1 - seg(t, 40.2, 40.5)), 1.8);
}
function highlight(c, t, { PATHS, subPath }, top) {
  const g = seg(t, tClose + .6, tClose + 1.6) * (1 - seg(t, 40.0, 40.6)); if (g <= 0 || !top) return;
  c.save(); c.lineCap = 'round'; c.lineJoin = 'round'; c.globalAlpha = g;
  for (const key of ['JY', 'E']) { const p = PATHS[key]; c.strokeStyle = p.color; c.lineWidth = 15; c.beginPath(); subPath(c, p, 0, p.total); c.stroke(); }
  c.restore();
}
const veil = t => seg(t, tClose + .6, tClose + 1.6) * (1 - seg(t, 40.0, 40.6));
const stationDim = (n, t, v) => v <= 0 ? 1 : (n.lines.has('JY') || n.lines.has('E')) ? 1 - .35 * v : 1 - .8 * v;

// ------------------------------------------------------------------ trains: every line runs in the present tense
function trains(c, t, { PATHS, train }) {
  const run = seg(t, 43.6, 44.4); if (run <= 0) return;
  for (const path of Object.values(PATHS)) {
    const n = Math.max(1, Math.floor(path.total / 400)), gap = path.total / n, v = 200;
    for (let k = 0; k < n; k++) for (const dir of [1, -1]) {
      let s = (k * gap + hash(path.total + k) * gap + dir * (t - 40) * v) % path.total; if (s < 0) s += path.total;
      if (s < 30 || s > path.total - 30) continue;
      train(c, path, s, path.color, run, 1);
    }
  }
}

// ------------------------------------------------------------------ the counter (screen, top-left)
function digitsAt(v, n) { const out = []; for (let i = n - 1; i >= 0; i--) { const p = Math.pow(10, i); out.push(Math.floor(v / p) % 10); } return out; }
function drum(c, x, y, w, h, pos, F, dim, blur = 0) {
  c.save(); c.beginPath(); c.roundRect(x, y, w, h, 5); c.clip();
  const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, '#9c968a'); g.addColorStop(.18, '#efe9dc'); g.addColorStop(.5, '#faf6ee'); g.addColorStop(.82, '#efe9dc'); g.addColorStop(1, '#9c968a');
  c.fillStyle = g; c.fillRect(x, y, w, h);
  const d = Math.floor(pos) % 10, f = pos - Math.floor(pos);
  c.font = F(800, h * .7); c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = dim ? 'rgba(27,28,30,.28)' : '#1b1c1e';
  const n = blur > 0 ? 7 : 1;
  for (let k = 0; k < n; k++) { const off = n > 1 ? (k / (n - 1) - .5) * blur * h * .9 : 0; c.globalAlpha = n > 1 ? .26 : 1;
    for (const dd of [-1, 0, 1, 2]) c.fillText(String((d + dd + 10) % 10), x + w / 2, y + h / 2 + (dd - f) * h + 2 + off); }
  c.globalAlpha = 1;
  const sh = c.createLinearGradient(0, y, 0, y + h); sh.addColorStop(0, 'rgba(0,0,0,.35)'); sh.addColorStop(.25, 'rgba(0,0,0,0)'); sh.addColorStop(.75, 'rgba(0,0,0,0)'); sh.addColorStop(1, 'rgba(0,0,0,.35)'); c.fillStyle = sh; c.fillRect(x, y, w, h);
  c.restore();
}
// landings: [t, value]; the value holds until the next landing; in between (from 0.9 s after a landing that changes) the drums spin
const tKm = at('v08', '304', 0, 2) + .1;
const ROWS = [
  { zh: '年', en: 'Year', n: 4, dec: 0, land: [[2.6, 1925], [tAsakusa, 1927], [15.9, 1939], [25.8, 1978, 17.8], [28.2, 1991], [31.7, 2000], [40.9, 2008, 40.4], [45.4, FX.nowYear, 44.6]] },
  { zh: '地下鉄の路線', en: 'Subway lines', n: 2, dec: 0, land: [[2.6, 0], [tAsakusa, 1], [25.8, 10, 17.8], [28.2, 12], [40.9, 13, 40.4]] },
  { zh: '地下鉄の営業キロ', en: 'Subway route km', n: 4, dec: 1, unit: ['km', 'km'], land: [[2.6, 0], [tAsakusa, FX.firstKm], [tKm, FX.nowKm, 15.9]] },
];
function rowState(R, t) {
  const L = R.land; let i = -1; for (let k = 0; k < L.length; k++) if (t >= L[k][0]) i = k;
  const cur = i < 0 ? L[0][1] : L[i][1], nxt = L[i + 1];
  const scale = Math.pow(10, R.dec), target = nxt ? nxt[1] : cur;
  const spinStart = i < 0 ? 0 : Math.max(L[i][0] + 1.9, nxt ? (nxt[2] ?? nxt[0] - 2.4) : 0);   // hold every landed value ≥ 1.9 s
  if (!nxt || nxt[1] === cur || t < spinStart) return { cells: digitsAt(Math.round(cur * scale), R.n).map(p => ({ pos: p, blur: 0 })), held: i >= 0, val: cur };
  const rem = nxt[0] - t, wake = seg(t, spinStart, spinStart + .5), tg = digitsAt(Math.round(target * scale), R.n);
  return { cells: tg.map((p, j) => { const rate = [3, 8, 15, 24][j + (4 - R.n)] * wake; const g = rem < 1.0 ? Math.pow(rem / 1.0, 2) * 1.0 : rem;
    return { pos: ((p - rate * g) % 10 + 10) % 10, blur: clamp(rate * (rem < 1.0 ? 2 * rem : 1) / 6) }; }), held: false, val: null };
}
function odometer(c, t, F, R) {
  const vis = seg(t, 2.2, 2.6) * (1 - seg(t, 53.2, 53.8)); if (vis <= 0) return;
  const x = 46 - 30 * (1 - eo(vis)), y = 40, w = 680, rh = 86, h = 26 + ROWS.length * rh;
  c.save(); c.globalAlpha = vis;
  c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = 18; c.shadowOffsetY = 6;
  c.beginPath(); c.roundRect(x, y, w, h, 14); const pg = c.createLinearGradient(0, y, 0, y + h); pg.addColorStop(0, '#2a2d31'); pg.addColorStop(1, '#17191c'); c.fillStyle = pg; c.fill();
  c.shadowColor = 'transparent'; c.lineWidth = 1.5; c.strokeStyle = 'rgba(255,255,255,.12)'; c.stroke();
  for (const [sx, sy] of [[x + 12, y + 12], [x + w - 12, y + 12], [x + 12, y + h - 12], [x + w - 12, y + h - 12]]) { c.beginPath(); c.arc(sx, sy, 3.2, 0, 7); c.fillStyle = '#8b8577'; c.fill(); }
  ROWS.forEach((Rw, i) => {
    const ry = y + 18 + i * rh, S = rowState(Rw, t);
    c.fillStyle = '#efe8d8'; c.textAlign = 'left'; c.textBaseline = 'alphabetic'; c.font = F(700, 24); c.fillText(Rw.zh, x + 26, ry + 34); rt(c, R, 'odo-' + i, Rw.zh, x + 26, ry + 34, 24, vis, true);
    c.font = F(500, 17); c.fillStyle = '#aaa395'; c.fillText(Rw.en, x + 26, ry + 60); rt(c, R, 'odo-' + i + '-en', Rw.en, x + 26, ry + 60, 17, vis, true);
    const cells = [...S.cells]; if (Rw.dec) cells.splice(cells.length - Rw.dec, 0, '.');
    const cw = cells.reduce((a, q) => a + (q === '.' ? 12 : 42), 0), ux = Rw.unit ? 64 : 0;
    let cx = x + w - 26 - cw - ux;
    if (S.held && R && R.regS) R.regS('odo-' + i + '-v', Rw.dec ? S.val.toFixed(Rw.dec) : String(S.val), cx, ry + 6, cx + cw, ry + 66, vis);
    const lead = S.held ? String(Math.round(S.val * Math.pow(10, Rw.dec))).length : 99;   // leading zeros print faint
    cells.filter(q => q !== '.').forEach((q, j, arr) => { q.dim = arr.length - j > Math.max(lead, Rw.dec + 1); });
    for (const q of cells) { if (q === '.') { c.fillStyle = '#efe8d8'; c.beginPath(); c.arc(cx + 6, ry + 58, 3.5, 0, 7); c.fill(); cx += 12; continue; } drum(c, cx, ry + 6, 38, 60, q.pos, F, q.dim, q.blur); cx += 42; }
    if (Rw.unit) { c.fillStyle = '#efe8d8'; c.font = F(700, 22); c.textAlign = 'left'; c.fillText(Rw.unit[0], cx + 12, ry + 44); }
  });
  c.restore();
}

// ------------------------------------------------------------------ narration subtitles (screen, bottom centre)
const SUBS = [];
for (const L of lines) {
  const shown = L.sub || L.text, ws = words[L.id].map(w => [w[0], Math.max(0, w[1]), w[2]]), t0 = VO[L.id];
  const cum = [0]; ws.forEach(w => cum.push(cum[cum.length - 1] + w[0].length + 1)); const tot = cum[cum.length - 1];
  const timeAt = f => { const c = f * tot; let i = 0; while (i < ws.length - 1 && cum[i + 1] <= c) i++; const u = clamp((c - cum[i]) / (cum[i + 1] - cum[i])); return lerp(ws[i][1], ws[i][2], u); };
  const parts = shown.match(/[^,.:]+[,.:…]*\s*/g).reduce((acc, p) => { const last = acc[acc.length - 1];
    if (last != null && ((last + p).trim().length <= 46 || ((last.trim().length < 20 || p.trim().length < 16) && (last + p).trim().length <= 62))) acc[acc.length - 1] += p; else acc.push(p); return acc; }, []);
  let c0 = 0;
  for (const p of parts) { const f0 = c0 / shown.length, f1 = (c0 + p.trimEnd().length) / shown.length; c0 += p.length;
    SUBS.push({ t0: t0 + (f0 === 0 ? ws[0][1] : timeAt(f0)) - .05, t1: t0 + (f1 >= .999 ? ws[ws.length - 1][2] : timeAt(f1)) + .35, text: p.trim() }); }
}
for (let i = 0; i < SUBS.length; i++) { const s = SUBS[i]; s.t1 = Math.max(s.t1, s.t0 + Math.max(1.8, s.text.length / 15 + .6)); if (i < SUBS.length - 1) s.t1 = Math.min(s.t1, SUBS[i + 1].t0 - .04); }
window.SUBS = SUBS;
function subtitles(c, t, F) {
  if (new URLSearchParams(location.search).has('nosubs')) return;
  const s = SUBS.find(s => t >= s.t0 && t < s.t1); if (!s) return;
  const a = Math.min(1, (t - s.t0) / .12, (s.t1 - t) / .12);
  c.save(); c.font = F(600, 38); const w = c.measureText(s.text).width + 56, h = 64, y0 = 1080 - 44 - h;
  c.globalAlpha = a * .93; c.fillStyle = '#f4f0e7'; c.shadowColor = 'rgba(0,0,0,.28)'; c.shadowBlur = 16; c.shadowOffsetY = 4;
  c.beginPath(); c.roundRect(960 - w / 2, y0, w, h, 8); c.fill(); c.shadowColor = 'transparent'; c.globalAlpha = a;
  c.fillStyle = '#1b1c1e'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(s.text, 960, y0 + h / 2 + 1);
  c.restore();
}
function overlay(c, t, O) { odometer(c, t, O.F, O); subtitles(c, t, O.F); }

// ------------------------------------------------------------------ sound cues (story time)
const CUES = [
  { t: 2.6, type: 'chime' }, { t: tUeno - .1, type: 'chime' }, { t: tAsakusa + .05, type: 'callout' },
  { t: tSumida - .2, type: 'dive' }, { t: tSumida + .7, type: 'surface' },
  { t: 28.6, type: 'hush' }, { t: tClose, type: 'close' }, { t: tClose + .6, type: 'veil' }, { t: 40.4, type: 'release' },
  { t: 43.6, type: 'trains' }, { t: tKm, type: 'kmland' }, { t: 52.6, type: 'rise' }, { t: 54.4, type: 'end' }, { t: 57.0, type: 'chime' },
  ...Object.entries(VO).map(([id, t]) => ({ t, type: 'vo', id })),
  ...ROWS[0].land.map(([t, v]) => ({ t, type: 'yearland', v })),
];

const HUBS = ['IKB', 'SJK', 'SBY', 'TKY', 'UEN', 'SNG', 'OTM', 'GNZ'];
export const DATA = {
  DUR, SHEET, PHASES, camera, furniture, waterLabels, annotations, overlay, trains, highlight, veil, stationDim,
  drops: { AKM: true, TCM: true },
  labelOnly: t => t < 7.6 ? ['IKB', 'SJK', 'SBY', 'SNG', 'TKY', 'UEN'] : t < 14.3 ? ['UEN', 'AKS'] : t < 20.6 ? HUBS : t < 23.0 ? ['KYB', 'MNC', 'NHB'] : t < tClose - 6 ? HUBS : t < tClose + .4 ? ['TCM', 'HSJ', 'IDB', 'UOK', 'RYG', 'MNC', 'TSM', 'RPG', 'AOY'] : t < 40.4 ? [...HUBS, 'TCM'] : t < 44.8 ? [...HUBS, 'WKS'] : t < 52.6 ? ['SJK', 'SBY', 'TKY', 'GNZ', 'OTM', 'AKM', 'KSM', 'RPG', 'AOY', 'OMS', 'NGT', 'YTY', 'SJS'] : HUBS,
  roundelPos: { JY: [9.6, 17.6], G: [26.0, 9.0], M: [3.4, 14.4], H: [25.6, 4.2], T: [5.0, 12.0], C: [7.4, 21.0], Y: [2.6, 3.4], Z: [28.4, 10.2], N: [12.8, 2.2], F: [9.4, 23.0], A: [12.0, 29.0], I: [6.8, 2.0], S: [34.6, 15.6], E: [1.4, 6.4] },
  noRoundel: ['E2'],
  roundelAlpha: (t, id) => clamp(1 - seg(t, 26.6, 27.2) * (t < 29 ? 1 : 0) - (t >= 29 && !['N', 'E', 'F'].includes(id) ? 1 : 0) - seg(t, 44.4, 45.0)),
  hubLabelScale: z => clamp(Math.pow(.85 / z, .6), 1, 1.9),
  cues: CUES,
  LABEL_PREF: { AKS: 'n', UEN: 'w', TCM: 'w', SNG: 's', IKB: 'nw', SBY: 'w', SJK: 'w', TKY: 'e' },
  init(h) { H = h; },
};
