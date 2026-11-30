// "One Long Video" — a viral-clipper explainer in Whiteboard Explainer style. One continuous board, no hands.
// The long video is a waveform ribbon across the top of the board; distance on the board = time in the video.
import * as W from './engine/wb.js';
import { clamp, lerp, mulberry } from '/core/lib.js';

const { INK } = W;
export const BPM = 120, BEAT = 60 / BPM;
export const VO = { v01: .6, v02: 5.5, v03: 10.6, v04: 15.5, v05: 20.6, v06: 28.0, v07: 32.5, v08: 37.1, v09: 41.5, v10: 48.6, v11: 55.6 };
export const END = 61;

export async function build() {
  await W.loadFont('tech', 'fonts/EMSTech.json');
  const words = await (await fetch('voices/words.json')).json();
  const lines = await (await fetch('lines.json')).json();
  const norm = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
  const at = (id, w, k = 0, which = 1) => {
    let n = 0; for (const x of words[id]) if (norm(x[0]).startsWith(norm(w)) && n++ === k) return VO[id] + Math.max(0, x[which]);
    throw new Error(`word ${w} not in ${id}`);
  };
  const atS = (id, w, k = 0) => at(id, w, k, 1), atE = (id, w, k = 0) => at(id, w, k, 2);
  const endOf = id => VO[id] + words[id][words[id].length - 1][2];

  const tl = new W.Timeline();
  const K = new W.Pen('black', INK.black, { park: [2200, 1320] });
  const O = new W.Pen('orange', INK.orange, { park: [2350, 1150] });
  const B = new W.Pen('blue', INK.blue, { park: [2100, 1420] });
  const PENS = [K, O, B];
  const T = W.text;
  const D = (pen, shapes, a, b, o = {}) => tl.draw(pen, shapes, a, { by: b, ...o });

  // ───────── layout (world units, board 8000 × 4500)
  const RY = 1000, RX0 = 900, RX1 = 7600;                 // the ribbon: the two-hour podcast
  const MX = [1600, 3250, 5000, 6000, 7100];              // the five moments worth clipping
  const SCORE = ['76', '88', '69', '81', '72'];
  const PX = [1700, 2850, 4000, 5150, 6300], PY = 3450, PW = 298, PHh = 530;   // the output phones
  const PC = i => [PX[i], PY + PHh / 2];

  // ghost marks of old lessons
  const ghosts = [], gR = mulberry(99);
  for (let i = 0; i < 44; i++) {
    const x = gR() * 7600 + 200, y = gR() * 4100 + 200, k = gR();
    const o = { w: 12, alpha: .05 + gR() * .05, color: gR() < .2 ? '#8aa0c8' : '#9aa0a8' };
    if (k < .3) ghosts.push(...T(['v2', 'todo', 'MON', 'q.4', 'x 3', 'ep 11', 'due fri', '→ ok', 'ship?'][i % 9], x, y, { h: 50 + gR() * 40, ...o }));
    else if (k < .55) ghosts.push(W.circle(x, y, 40 + gR() * 110, o));
    else if (k < .8) ghosts.push(...W.arrow(x, y, x + (gR() - .5) * 500, y + (gR() - .5) * 300, o));
    else ghosts.push(W.line(x, y, x + 200 + gR() * 500, y + (gR() - .5) * 80, o));
  }

  // ═════════ A · HOOK: one tiny phone, then the whole ribbon (0–5.5)
  const ph0 = [W.roundRect(340, 858, 170, 300, 26, { w: 7 }), W.line(400, 878, 450, 878, { w: 5 })];
  D(K, ph0, .35, 1.15);
  D(O, [W.line(402, 962, 402, 1058, { w: 7, bow: 0 }), W.line(402, 1058, 472, 1010, { w: 7, bow: 0 }), W.line(472, 1010, 402, 962, { w: 7, bow: 0 })], 1.2, 1.6);   // a play triangle: a short
  const rR = mulberry(31), ribbon = [];
  const amp = x => 26 + 50 * rR() + MX.reduce((a, m) => a + 120 * Math.exp(-(((x - m) / 120) ** 2)), 0);
  let seg = [];
  for (let x = RX0, i = 0; x <= RX1; x += 15, i++) {
    seg.push([x, RY + (i % 2 ? -1 : 1) * amp(x) * (.45 + .55 * rR())]);
    if (seg.length >= 44) { ribbon.push(W.poly(seg, { w: 6, jitter: .4 })); seg = [seg[seg.length - 1]]; }
  }
  if (seg.length > 1) ribbon.push(W.poly(seg, { w: 6, jitter: .4 }));
  const ribEnd = D(K, ribbon, 1.6, 4.55, { minGap: .005, maxGap: .01 });
  D(O, T('40 s', 425, 1260, { h: 64, align: 'center', w: 8 }), atS('v01', '40') - .05, atE('v01', '40') + .1);
  D(B, T('0:00', RX0 - 20, 760, { h: 90, w: 10 }), 2.0, 2.5);
  D(B, T('2:00:00', RX1 - 300, 1330, { h: 90, w: 10 }), 4.0, 4.7);

  // ═════════ B · THE PROBLEM AND THE PROMISE (5.5–10.6)
  const CK = [1250, 1760];
  const clock = [W.circle(CK[0], CK[1], 165, { w: 9 })];
  for (let k = 0; k < 12; k++) { const a = k * Math.PI / 6; clock.push(W.line(CK[0] + Math.cos(a) * 128, CK[1] + Math.sin(a) * 128, CK[0] + Math.cos(a) * 148, CK[1] + Math.sin(a) * 148, { w: 6, bow: 0 })); }
  clock.push(W.line(CK[0], CK[1], CK[0], CK[1] - 105, { w: 8 }), W.line(CK[0], CK[1], CK[0] + 78, CK[1] + 40, { w: 8 }));
  D(K, clock, VO.v02 + .2, atS('v02', 'hand') + .2);
  D(K, T('an afternoon', CK[0], CK[1] + 290, { h: 64, align: 'center', w: 8 }), atS('v02', 'afternoon') - .25, atE('v02', 'afternoon') + .15);
  D(B, W.curve([[CK[0] - 170, CK[1] + 330], [CK[0], CK[1] + 300], [CK[0] + 180, CK[1] + 230]], { w: 8 }), atE('v02', 'afternoon') + .2, atE('v02', 'afternoon') + .45);   // struck through
  D(K, T('viral-clipper', 1720, 1790, { h: 150, w: 15 }), atS('v02', 'viral') - .35, atE('v02', 'clipper') + .1, { minGap: .02, maxGap: .05 });
  D(O, W.curve([[1700, 1850], [2200, 1838], [2850, 1856]], { w: 14, over: 22 }), atE('v02', 'clipper') + .12, atE('v02', 'clipper') + .45);
  D(K, T('1 command', 1735, 2000, { h: 80, w: 9 }), atS('v02', 'one') - .05, atE('v02', 'command') + .1);

  // ═════════ C · LISTEN: words + timestamps under the ribbon (10.6–15.5)
  const WDS = [['so', '12:03.8'], ['nobody', '12:04.1'], ['tells', '12:04.5'], ['you', '12:04.7'], ['this', '12:04.9'], ['about', '12:05.2'], ['money.', '12:05.6']];
  const wx = k => 1000 + k * 250;
  const tTr0 = atS('v03', 'every') - .1, tTr1 = atE('v03', 'timestamp') + .2;
  WDS.forEach(([w, ts], k) => {
    const a = lerp(tTr0, tTr1 - .5, k / WDS.length), b = a + (tTr1 - .5 - tTr0) / WDS.length - .05;
    D(K, T(w, wx(k), 1250, { h: 48, w: 6 }), a, b);
    D(B, [W.line(wx(k) + 10, 1150, wx(k) + 10, 1190, { w: 5, bow: 0 }), ...T(ts, wx(k), 1320, { h: 28, w: 4 })], a + .15, b + .25);
  });
  D(B, T('word timestamps', 1000, 1420, { h: 44, w: 6 }), tTr1 - .22, tTr1 + .45);

  // ═════════ D · READ THE ROOM: signals (15.5–20.6)
  const tL = atS('v04', 'loud'), tLa = atS('v04', 'laugh'), tSc = atS('v04', 'scene'), tF = atS('v04', 'fast');
  D(B, [...W.arrow(2700, 900, 2700, 640, { w: 8, head: 26 }), ...W.arrow(2810, 880, 2810, 700, { w: 7, head: 22 })], tL - .15, tL + .35);
  D(B, T('loud', 2660, 580, { h: 56, w: 7 }), tL + .38, tL + .85);
  D(B, T('ha ha', 3600, 720, { h: 66, w: 8 }), tLa - .12, tLa + .22);
  D(B, T('laugh', 3620, 580, { h: 56, w: 7 }), tLa + .24, tLa + .52);
  D(B, [...W.dashed([[3950, 720], [3950, 1280]], { w: 6, dash: 34, gap: 22, smooth: 0 }), ...W.dashed([[4170, 720], [4170, 1280]], { w: 6, dash: 34, gap: 22, smooth: 0 })], tLa + .55, tLa + .86);
  D(B, T('cut', 4010, 640, { h: 56, w: 7 }), tLa + .88, tLa + 1.08);
  const gauge = [W.arc(4400, 760, 95, Math.PI * 1.05, Math.PI * 1.95, { w: 7 }), W.line(4400, 760, 4460, 690, { w: 7 })];
  D(B, gauge, Math.max(tF - .1, tLa + 1.11), tF + .25);
  D(B, T('pace', 4330, 860, { h: 56, w: 7 }), tF + .27, tF + .62);

  // ═════════ E · CLAUDE SCORES THE MOMENTS (20.6–28)
  const tCh = atS('v05', 'chunks');
  const brk = []; for (let k = 0; k < 4; k++) { const x0 = RX0 + k * (RX1 - RX0) / 4 + 30, x1 = RX0 + (k + 1) * (RX1 - RX0) / 4 - 30; brk.push(W.poly([[x0, 1520], [x0, 1560], [x1, 1560], [x1, 1520]], { w: 9 })); }
  D(B, brk, tCh - .2, tCh + .55);
  const tSc0 = atS('v05', 'scores'), tSc1 = atS('v05', 'is') - .05;
  MX.forEach((m, i) => {
    const a = lerp(tSc0, tSc1, i / 5), b = a + (tSc1 - tSc0) / 5 - .06;
    D(O, W.circle(m, RY, 210, { w: 12, lap: .3 }), a, a + .17);
    D(O, T(SCORE[i], m, RY - 270, { h: 130, align: 'center', w: 14 }), a + .19, b);
    tl.cue(a + .17, 'ping', { k: i });
  });
  const QS = ['Claude asks:', 'hook?', 'payoff?', 'stands alone?'], qw = QS.map(q => T(q, 0, 0, { h: 120 }).width), qg = 90;
  let qx = 4250 - (qw.reduce((a, b) => a + b, 0) + qg * 3) / 2; const QX = qw.map(w => { const x = qx; qx += w + qg; return x; });
  D(K, T(QS[0], QX[0], 2020, { h: 120, w: 13 }), atS('v05', 'is') - .6, atS('v05', 'is') + .05);
  D(K, T(QS[1], QX[1], 2020, { h: 120, w: 13 }), atS('v05', 'hook') - .15, atE('v05', 'hook') + .15);
  D(K, T(QS[2], QX[2], 2020, { h: 120, w: 13 }), atS('v05', 'payoff') - .1, atE('v05', 'payoff') + .15);
  D(K, T(QS[3], QX[3], 2020, { h: 120, w: 13 }), atS('v05', 'stand') - .1, atE('v05', 'own') + .2);

  // ═════════ F · CUT ON SENTENCE EDGES (28–31.4)
  const sA = '...it.', sB = 'Nobody tells you this about money.', sC = 'So...';
  const hS = 50, gapS = 90;
  const wA = T(sA, 0, 0, { h: hS }).width, wB = T(sB, 0, 0, { h: hS }).width, wC = T(sC, 0, 0, { h: hS }).width;
  const x0S = MX[3] - (wA + wB + wC + 2 * gapS) / 2, xB = x0S + wA + gapS, xC = xB + wB + gapS, yS = 1700;
  const tSn = atS('v06', 'sentence'), tNv = atS('v06', 'never');
  D(K, [...T(sA, x0S, yS, { h: hS, w: 6 }), ...T(sB, xB, yS, { h: hS, w: 6 }), ...T(sC, xC, yS, { h: hS, w: 6 })], VO.v06 + .05, tSn - .1, { minGap: .01, maxGap: .03 });
  const cutL = xB - gapS / 2, cutR = xC - gapS / 2;
  D(O, [W.line(cutL, 800, cutL, 1760, { w: 10, bow: .004 }), W.line(cutR, 800, cutR, 1760, { w: 10, bow: .004 })], tSn, atE('v06', 'edges') + .1);
  D(O, [...W.arrow(cutL - 110, 1840, cutL - 10, 1840, { w: 8, head: 24 }), ...W.arrow(cutR + 110, 1840, cutR + 10, 1840, { w: 8, head: 24 })], atE('v06', 'edges') + .12, atE('v06', 'edges') + .5);
  const mon = xB + T('Nobody tells you this about mo', 0, 0, { h: hS }).width;
  D(B, [W.line(mon - 50, yS + 20, mon + 50, yS - 70, { w: 7 }), W.line(mon - 50, yS - 70, mon + 50, yS + 20, { w: 7 })], tNv, tNv + .35);
  D(B, T('never mid-word', mon - 210, yS + 110, { h: 46, w: 6 }), tNv + .38, atE('v06', 'word') + .3);

  // ═════════ G · REFRAME: 16:9 → 9:16, the crop follows the speaker (32–36.6)
  const FR = { x: 1150, y: 2350, w: 1334, h: 750 };
  const face = (cx, cy, s = 1, o = {}) => [W.circle(cx, cy, 105 * s, { w: 8, ...o }), W.arc(cx, cy + 260 * s, 190 * s, Math.PI * 1.1, Math.PI * 1.9, { w: 8, ...o }),
    W.line(cx - 35 * s, cy - 18 * s, cx - 33 * s, cy + 2 * s, { w: 7, ...o }), W.line(cx + 35 * s, cy - 18 * s, cx + 33 * s, cy + 2 * s, { w: 7, ...o })];
  const F1 = [1500, 2730], F2 = [2140, 2730];
  D(K, [...W.rect(FR.x, FR.y, FR.w, FR.h, { w: 9 })], 31.95, 32.6);
  D(K, [...face(...F1), W.line(F1[0] - 30, F1[1] + 45, F1[0] + 30, F1[1] + 45, { w: 7 }), ...face(...F2), W.line(F2[0] - 30, F2[1] + 45, F2[0] + 30, F2[1] + 45, { w: 7 })], 32.65, atS('v07', 'vertical') - .1);
  D(K, T('16:9', FR.x, FR.y - 40, { h: 56, w: 7 }), atS('v07', 'vertical') - .1, atS('v07', 'vertical') + .25);
  const cw = FR.h * 9 / 16, box = cx => [[cx - cw / 2, FR.y + 6], [cx + cw / 2, FR.y + 6], [cx + cw / 2, FR.y + FR.h - 6], [cx - cw / 2, FR.y + FR.h - 6], [cx - cw / 2, FR.y + 6]];
  D(O, W.dashed(box(F1[0]), { w: 11, dash: 46, gap: 26, smooth: 0 }), atS('v07', 'vertical'), atE('v07', 'vertical') + .25);
  D(O, T('9:16', F1[0] - cw / 2, FR.y + FR.h + 80, { h: 56, w: 7 }), atE('v07', 'vertical') + .27, atE('v07', 'vertical') + .6);
  const tTk = atS('v07', 'talking');
  D(B, [W.arc(F2[0] + 150, F2[1] + 40, 40, -.7, .7, { w: 7 }), W.arc(F2[0] + 150, F2[1] + 40, 70, -.7, .7, { w: 7 }), W.arc(F2[0] + 150, F2[1] + 40, 100, -.7, .7, { w: 7 })], atS('v07', 'follows') - .45, atS('v07', 'follows') - .05);
  const ePath = box(F1[0]).map(([x, y]) => [x, y]);
  tl.erase(ePath, atS('v07', 'follows'), .7, { width: 60, strength: .9 });
  D(B, W.arrow(F1[0] + 40, FR.y - 30, F2[0] - 40, FR.y - 30, { w: 8, head: 26, curve: [(F1[0] + F2[0]) / 2, FR.y - 120] }), atS('v07', 'follows') + .1, atS('v07', 'whoever'));
  D(O, W.dashed(box(F2[0]), { w: 11, dash: 46, gap: 26, smooth: 0 }), atS('v07', 'whoever') + .05, tTk + .2);
  D(B, T('smooth', (F1[0] + F2[0]) / 2 - 95, FR.y - 150, { h: 48, w: 6 }), tTk + .25, tTk + .7);

  // ═════════ H · SUBTITLES (36.6–41)
  const P2 = { x: 3330, y: 2370, w: 420, h: 746 };
  D(K, [W.roundRect(P2.x, P2.y, P2.w, P2.h, 50, { w: 9 }), W.line(P2.x + 170, P2.y + 30, P2.x + 250, P2.y + 30, { w: 6 })], VO.v08 - .3, VO.v08 + .4);
  
  const CAPS = [['NOBODY', 'TELLS'], ['YOU', 'THIS'], ['ABOUT', 'MONEY']];
  const capRow = (pair, x, y, h, hot, wpx) => {
    const a = T(pair[0] + ' ', 0, 0, { h }).width, b = T(pair[1], 0, 0, { h }).width, x0 = x - (a + b) / 2;
    return [T(pair[0], x0, y, { h, w: wpx, color: hot === 0 ? INK.orange : undefined }), T(pair[1], x0 + a, y, { h, w: wpx, color: hot === 1 ? INK.orange : undefined })];
  };
  const tPop = atS('v08', 'pop'), tFw = atS('v08', 'few'), tLit = atS('v08', 'lit');
  const [c0a, c0b] = capRow(CAPS[0], P2.x + P2.w / 2, P2.y + 600, 32, 1, 5);
  D(K, c0a, tPop - .05, tPop + .25); D(O, c0b, tPop + .27, tPop + .55);
  D(K, face(P2.x + P2.w / 2, P2.y + 300, .9), tPop + .3, tFw - .08);
  CAPS.forEach((pair, k) => {
    const y = 2560 + k * 200, [ca, cb] = capRow(pair, 4360, y, 64, k === 1 ? 0 : 1, 9);
    const a = tFw + k * .55, hotFirst = k === 1;
    if (hotFirst) { D(O, ca, a, a + .25); D(K, cb, a + .27, a + .5); } else { D(K, ca, a, a + .25); D(O, cb, a + .27, a + .5); }
    D(B, T(['0.0 s', '0.4 s', '0.8 s'][k], 3830, y, { h: 34, w: 5 }), a + .1, a + .45);
  });
  D(B, W.arrow(P2.x + P2.w + 30, P2.y + 580, 3800, 2590, { w: 7, head: 22, curve: [3790, 2660] }), tLit - .35, tLit - .05);
  D(O, W.curve([[4060, 3110], [4260, 3100], [4460, 3114]], { w: 10 }), tLit, atE('v08', 'up') + .2);

  // ═════════ I · SOUND (41–44.5)
  const vw = []; const vR = mulberry(5);
  for (let x = 5000, i = 0; x <= 6900; x += 14, i++) vw.push([x, 2800 + (i % 2 ? -1 : 1) * (18 + 46 * vR()) * (x > 6600 ? 1.4 : 1)]);
  D(K, W.poly(vw, { w: 5, jitter: .3 }), VO.v09 - .5, VO.v09 + .4);
  D(K, T('voice', 4790, 2815, { h: 46, w: 6 }), VO.v09 + .42, VO.v09 + .7);
  const tWh = atS('v09', 'whoosh'), tHit = atS('v09', 'hit'), tPu = atS('v09', 'punch'), tTu = atS('v09', 'tucked');
  D(B, [W.arc(5120, 2650, 60, Math.PI * .9, Math.PI * 1.6, { w: 7 }), W.arc(5120, 2650, 95, Math.PI * .9, Math.PI * 1.6, { w: 7 }), W.arc(5120, 2650, 130, Math.PI * .9, Math.PI * 1.6, { w: 7 })], tWh - .1, tWh + .3);
  D(B, T('whoosh · hook', 5000, 2460, { h: 46, w: 6 }), tWh + .32, atS('v09', 'hit') - .05);
  const burst = []; for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4; burst.push(W.line(6750 + Math.cos(a) * 40, 2640 + Math.sin(a) * 40, 6750 + Math.cos(a) * 95, 2640 + Math.sin(a) * 95, { w: 9, bow: 0 })); }
  D(O, burst, tHit - .05, tHit + .3);
  D(O, T('hit · punchline', 6480, 2480, { h: 46, w: 6 }), tPu - .05, atE('v09', 'line') + .25);
  D(B, W.curve([[5000, 3010], [5300, 3010], [5450, 3080], [6550, 3085], [6700, 3010], [6950, 3010]], { w: 8 }), tTu - .1, tTu + .45);
  D(B, T('music, ducked', 5550, 3180, { h: 46, w: 6 }), tTu + .48, endOf('v09') + .2);

  // ═════════ J · THE TURN: five magnets, five phones (44.5–48.6)
  const phones = []; PX.forEach(x => phones.push(W.roundRect(x - PW / 2, PY, PW, PHh, 38, { w: 10 })));
  D(K, phones, 44.95, 46.2, { minGap: .04, maxGap: .08 });
  const MAG = MX.map((m, i) => ({ x: m, y: RY, drop: 45.3 + i * .25, lift: 46.75 + i * .1, land: 47.6 + i * .18 }));
  MAG.forEach(g => { tl.cue(g.drop, 'magnet', { big: 0 }); tl.cue(g.lift, 'magnetOff'); tl.cue(g.land, 'magnet', { big: 1 }); });
  function magnetAt(i, t) {
    const g = MAG[i]; if (t < g.drop - .3) return null;
    if (t < g.drop) { const u = (t - (g.drop - .3)) / .3; return { x: g.x, y: g.y, lift: 1 - u * u, a: u }; }
    if (t < g.lift) return { x: g.x, y: g.y, lift: 0, a: 1 };
    const [tx, ty] = PC(i);
    if (t < g.land) { const u = (t - g.lift) / (g.land - g.lift), e = u * u * (3 - 2 * u); return { x: lerp(g.x, tx, e), y: lerp(g.y, ty, e), lift: Math.sin(Math.PI * u) * .7 + (u < .15 ? u / .15 * .2 : 0), a: 1 }; }
    return { x: tx, y: ty, lift: 0, a: 1 };
  }
  // ═════════ K · OUT COME SHORTS (48.6–53.3)
  const tCap = atS('v10', 'captions'), tHash = atS('v10', 'hashtags');
  PX.forEach((x, i) => {
    const a = VO.v10 + .3 + i * .3;
    D(B, W.line(x - 90, PY + PHh - 110, x + 30, PY + PHh - 110, { w: 9, color: INK.black }), a, a + .14);
    D(O, W.line(x + 45, PY + PHh - 110, x + 95, PY + PHh - 110, { w: 9 }), a + .16, a + .26);
  });
  D(K, T('1080×1920 · −14 LUFS', 4000, 4140, { h: 84, align: 'center', w: 9 }), atS('v10', 'ready') - .1, tCap - .15);
  D(B, T('captions + #hashtags, per platform', 4000, 4290, { h: 74, align: 'center', w: 8 }), tCap - .05, endOf('v10') + .1);

  // ═════════ L · ONE LONG VIDEO IN, FIVE SHORTS OUT (55.6–61)
  const tIn = atE('v11', 'in'), tFive = atS('v11', 'five');
  D(B, W.arrow(7720, 1280, 7120, 3550, { w: 11, head: 40, curve: [7700, 2600] }), atS('v11', 'one') - .1, tIn + .1);
  D(O, W.circle(4000, 3700, 3000, { w: 15, ry: 480, lap: 2 * Math.PI + .3, a0: -2.6 }), tFive - .05, endOf('v11') + .55);
  tl.cue(endOf('v11') + .55, 'ping', { k: 9 });
  D(K, T('/viral-clipper:clip <url>', 4000, 4440, { h: 92, align: 'center', w: 10 }), endOf('v11') + .65, endOf('v11') + 1.9, { minGap: .02, maxGap: .05 });
  const capAt = endOf('v11') + 2.3; tl.cue(capAt, 'capOn');
  tl.end();

  // ───────── camera: a route across one board
  const cam = new W.Camera([
    [0, 425, 1005, 2.6, 0, 'l'],
    [1.5, 425, 1005, 2.5, 0, 'l'],
    [4.8, 4250, 1060, .236, 0, 'io'],                  // pull back: a short is a sliver of the whole
    [5.7, 4250, 1060, .236, 0, 'l'],
    [7.0, 2000, 1760, .62, 0, 'io'],                    // the clock and the name
    [10.5, 2040, 1765, .64, 0, 'l'],
    [11.5, 1300, 1150, 1.0, 0, 'io'],                   // ride the ribbon
    [15.0, 2350, 1150, 1.0, 0, 'l'],
    [16.2, 2900, 1000, .86, 0, 'io'],
    [20.0, 4050, 1000, .86, 0, 'l'],
    [21.8, 4250, 1300, .262, 0, 'io'],                  // the whole ribbon for the scoring
    [27.5, 4250, 1300, .266, 0, 'l'],
    [28.6, 5950, 1320, .92, 0, 'io'],                   // push into one moment
    [31.5, 5950, 1320, .96, 0, 'l'],
    [32.7, 1830, 2760, .8, 0, 'io'],                    // whip down to the reframe
    [36.8, 1870, 2760, .8, 0, 'l'],
    [37.6, 3950, 2760, .8, 0, 'io'],
    [41.2, 3990, 2760, .8, 0, 'l'],
    [41.9, 5900, 2760, .8, 0, 'io'],
    [44.8, 5940, 2760, .8, 0, 'l'],
    [45.8, 4000, 2250, .236, 0, 'io'],                  // the turn: the whole board
    [48.2, 4000, 2250, .236, 0, 'l'],
    [49.3, 4000, 3820, .38, 0, 'io'],
    [53.3, 4000, 3830, .384, 0, 'l'],
    [54.7, 4000, 2250, .236, 0, 'io'],                  // the pipeline as one picture
    [56.3, 4000, 2250, .236, 0, 'l'],
    [57.4, 4000, 3620, .3, 0, 'io'],                   // back to the five shorts
    [END, 4000, 3630, .305, 0, 'l'],
  ]);
  [[31.5, 1.2, .9], [44.8, 1.0, .5], [48.2, 1.1, .35], [53.3, 1.4, .35], [56.3, 1.1, .35]].forEach(([t, d, v]) => tl.cue(t, 'whip', { dur: d, v }));
  tl.ev.sort((a, b) => a.t - b.t);

  // magnets: glossy orange discs with a white play mark — the clips themselves
  function drawClipMagnet(ctx, x, y, c, o) {
    const [sx, sy] = W.toScreen(c, x, y), s = c.z * 1.0, lift = o.lift, up = lift * 45 * s, r = 78 * s;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = o.a;
    ctx.save(); ctx.filter = `blur(${(8 + lift * 16) * s}px)`; ctx.fillStyle = `rgba(60,30,20,${.36 - lift * .15})`;
    ctx.beginPath(); ctx.arc(sx + (10 + up * .8) * s, sy + (14 + up) * s, r, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    ctx.save(); ctx.translate(sx, sy - up); const k = 1 + lift * .08; ctx.scale(k, k);
    const g = ctx.createRadialGradient(-r * .35, -r * .4, r * .1, 0, 0, r * 1.05); g.addColorStop(0, '#f6a98c'); g.addColorStop(.5, INK.orange); g.addColorStop(1, '#a4492f');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff8f2'; ctx.beginPath(); ctx.moveTo(-r * .25, -r * .38); ctx.lineTo(r * .42, 0); ctx.lineTo(-r * .25, r * .38); ctx.closePath(); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.5)'; ctx.beginPath(); ctx.ellipse(-r * .42, -r * .55, r * .22, r * .1, -.6, 0, Math.PI * 2); ctx.fill();
    ctx.restore(); ctx.globalAlpha = 1;
  }

  const board = new W.Board(tl, { ghosts });
  board.objs.push({ draw: (ctx, t, c) => { for (let i = 0; i < 5; i++) { const m = magnetAt(i, t); if (m) drawClipMagnet(ctx, m.x, m.y, c, m); } } });
  board.objs.push({ draw: (ctx, t, c) => { for (const e of tl.erasers) W.drawEraser(ctx, e, t, c); } });
  if (!new URLSearchParams(location.search).has('nopens')) board.objs.push({ draw: (ctx, t, c) => { for (const p of PENS) W.drawMarker(ctx, p, t > capAt - .1 && p === K ? null : W.penPose(p, t, cam), c, t); } });

  // ───────── subtitles
  const subs = [];
  for (const L of lines) {
    const shown = L.sub || L.text;
    const ws = words[L.id].map(w => [w[0], Math.max(0, w[1]), w[2]]), t0 = VO[L.id];
    const cum = [0]; ws.forEach(w => cum.push(cum[cum.length - 1] + w[0].length + 1)); const tot = cum[cum.length - 1];
    const timeAt = f => { const c = f * tot; let i = 0; while (i < ws.length - 1 && cum[i + 1] <= c) i++; const u = clamp((c - cum[i]) / (cum[i + 1] - cum[i])); return lerp(ws[i][1], ws[i][2], u); };
    const parts = shown.match(/[^,.?:]+[,.?:…]*\s*/g).reduce((acc, p) => {
      const last = acc[acc.length - 1];
      if (last != null && ((last + p).trim().length <= 44 || ((last.trim().length < 20 || p.trim().length < 14) && (last + p).trim().length <= 60))) acc[acc.length - 1] += p; else acc.push(p); return acc; }, []);
    let c0 = 0;
    for (const p of parts) {
      const f0 = c0 / shown.length, f1 = (c0 + p.trimEnd().length) / shown.length; c0 += p.length;
      subs.push({ t0: t0 + (f0 === 0 ? ws[0][1] : timeAt(f0)) - .05, t1: t0 + (f1 >= .999 ? ws[ws.length - 1][2] : timeAt(f1)) + .35, text: p.trim() });
    }
  }
  for (let i = 0; i < subs.length; i++) {
    const s = subs[i], need = Math.max(1.8, s.t1 - s.t0 + .25);
    s.t1 = Math.max(s.t1, s.t0 + need); if (i < subs.length - 1) s.t1 = Math.min(s.t1, subs[i + 1].t0 - .04);
  }
  window.__subs = subs;
  board.overlays.push({
    draw: (ctx, t) => {
      const s = subs.find(s => t >= s.t0 && t < s.t1); if (!s) return;
      const a = Math.min(1, (t - s.t0) / .12, (s.t1 - t) / .12);
      ctx.font = '44px AD';
      let rows = [s.text];
      if (ctx.measureText(s.text).width > 1250) {
        const ws = s.text.split(' '); let best = 1, bd = 1e9;
        for (let i = 1; i < ws.length; i++) { const d = Math.abs(ctx.measureText(ws.slice(0, i).join(' ')).width - ctx.measureText(ws.slice(i).join(' ')).width); if (d < bd) { bd = d; best = i; } }
        rows = [ws.slice(0, best).join(' '), ws.slice(best).join(' ')];
      }
      const w = Math.max(...rows.map(r => ctx.measureText(r).width)) + 64, h = 70 + (rows.length - 1) * 52, y0 = 1038 - h;
      ctx.globalAlpha = a * .9; ctx.fillStyle = '#fdfcf8'; ctx.shadowColor = 'rgba(30,30,40,.18)'; ctx.shadowBlur = 18; ctx.shadowOffsetY = 4;
      ctx.beginPath(); ctx.roundRect(960 - w / 2, y0, w, h, 14); ctx.fill();
      ctx.shadowColor = 'transparent'; ctx.globalAlpha = a;
      ctx.fillStyle = INK.orange; ctx.fillRect(960 - w / 2 + 22, y0 + h - 12, 36, 4);
      ctx.fillStyle = '#23262c'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      rows.forEach((r, i) => ctx.fillText(r, 960, y0 + 37 + i * 52));
    }
  });
  if (new URLSearchParams(location.search).has('nosubs')) board.overlays.length = 0;

  // ───────── frame render with camera motion blur on fast moves
  const off = new OffscreenCanvas(1920, 1080), oc = off.getContext('2d'), FPS = 30;
  function render(ctx, t) {
    const dt = 1 / FPS, a = cam.at(t), b = cam.at(Math.max(0, t - dt));
    const sp = Math.hypot((a.x - b.x) * a.z, (a.y - b.y) * a.z) + Math.abs(Math.log(a.z / b.z)) * 900;
    const N = sp > 14 ? Math.min(12, Math.ceil(sp * .5 / 4)) : 1;
    if (N === 1) { board.render(ctx, t, cam); return; }
    const ov = board.overlays; board.overlays = [];
    for (let i = 0; i < N; i++) { board.render(oc, t - dt * .5 * i / (N - 1), cam); ctx.globalAlpha = 1 / (i + 1); ctx.drawImage(off, 0, 0); }
    ctx.globalAlpha = 1; board.overlays = ov;
    for (const o of ov) { ctx.save(); o.draw(ctx, t); ctx.restore(); }
  }

  const ev = [...tl.ev, ...Object.entries(VO).map(([id, t]) => ({ t, type: 'vo', id }))].sort((a, b) => a.t - b.t);
  for (const e of ev) if (e.x != null) { const c = cam.at(e.t), [px, py] = W.toScreen(c, e.x, e.y); e.pan = +clamp((px - 960) / 1400, -.7, .7).toFixed(2); e.z = +c.z.toFixed(2); e.on = px > -100 && px < 2020 && py > -100 && py < 1180 ? 1 : 0; }
  // texts the viewer must read (board labels at the camera's zoom), for readcheck
  window.TEXTS = () => [];
  return { dur: END, render, ev, subs, cues: { BEAT, magnets: MAG, capAt, silence: [45.05, 48.45] } };
}
