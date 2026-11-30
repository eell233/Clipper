// 2D overlay: narration subtitles and the one action word
import { VO, VO_SPLIT, T } from './story.js';
import { seg, back, ss, clamp } from './lib.js';

// subtitle cues: [{t0, t1, text, first, last}]
export function voCues(dur) {
  const out = [];
  for (const [id, t0, text] of VO) {
    const end = t0 + dur[id], sp = VO_SPLIT[id];
    if (!sp) { out.push({ t0, t1: end, text, first: true, last: true }); continue; }
    const [cutAt, a, b] = sp[0];
    out.push({ t0, t1: t0 + cutAt, text: a, first: true, last: false }, { t0: t0 + cutAt, t1: end, text: b, first: false, last: true });
  }
  return out;
}

export function drawSubs(x, t, dur) {
  for (const { t0, t1, text, first, last } of voCues(dur)) {
    const a = Math.min(first ? seg(t, t0 - .15, t0 + .15) : +(t >= t0), last ? 1 - seg(t, t1 + .3, t1 + .6) : +(t < t1));
    if (a <= 0) continue;
    x.save(); x.globalAlpha = a; x.textAlign = 'center'; x.textBaseline = 'alphabetic'; x.lineJoin = 'round';
    x.font = '500 42px Fredoka'; x.shadowColor = 'rgba(0,0,0,.35)'; x.shadowBlur = 16;
    x.lineWidth = 9; x.strokeStyle = 'rgba(40,26,18,.85)'; x.strokeText(text, 960, 1010);
    x.shadowBlur = 0; x.fillStyle = '#fffaf0'; x.fillText(text, 960, 1010);
    x.restore();
  }
}

// "2 MONTHS!" rating-style action word near the calendar
export function drawAction(x, t, p) {
  const t0 = T.months, t1 = t0 + 2.6;
  if (t < t0 || t > t1 + .3 || !p) return;
  const k = back(seg(t, t0, t0 + .3), 2.4) * (1 - ss(seg(t, t1, t1 + .3)));
  x.save(); x.translate(p[0], p[1]); x.rotate(-.08); x.scale(k, k);
  // rays
  x.save(); x.rotate(t * .6); for (let i = 0; i < 14; i++) { x.rotate(Math.PI * 2 / 14); x.beginPath(); x.moveTo(0, 0); x.lineTo(260, -26); x.lineTo(260, 26); x.closePath(); x.fillStyle = i % 2 ? 'rgba(255,214,90,.35)' : 'rgba(255,255,255,.25)'; x.fill(); } x.restore();
  x.font = 'italic 124px "Lilita One"'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.lineJoin = 'round';
  const g = x.createLinearGradient(0, -60, 0, 60); g.addColorStop(0, '#fff35a'); g.addColorStop(1, '#ff8a2e');
  x.lineWidth = 34; x.strokeStyle = '#3a2a24'; x.strokeText('2 MONTHS!', 0, 0);
  x.lineWidth = 18; x.strokeStyle = '#fffaf0'; x.strokeText('2 MONTHS!', 0, 0);
  x.fillStyle = g; x.fillText('2 MONTHS!', 0, 0);
  x.restore();
}
export function actionBox(t, p) { if (!p || t < T.months || t > T.months + 2.6) return null; return { id: 'months', text: '2 MONTHS!', x0: p[0] - 340, y0: p[1] - 80, x1: p[0] + 340, y1: p[1] + 80 }; }
