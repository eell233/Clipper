// Timeline, camera and frame composition for "Paper Ninjas vs. Paper Samurai".
'use strict';

const NINJA_INFO = [
  { acc: '#22c5b0', accD: '#138a7c', name: 'NINJA BOSS' },
  { acc: '#9bd43a', accD: '#5f8f1c', name: 'NINJA' },
  { acc: '#ff5fa2', accD: '#b8336d', name: 'NINJA' },
  { acc: '#ffc23a', accD: '#c48a14', name: 'NINJA' },
];
const SAM_INFO = [
  { armor: '#c8323f', armorD: '#8f1f2b', crest: 'moon', name: 'SAMURAI BOSS' },
  { armor: '#e0742c', armorD: '#a24c15', crest: 'spike', name: 'SAMURAI' },
  { armor: '#b04a6a', armorD: '#7a2c48', crest: 'sun', name: 'SAMURAI' },
  { armor: '#d49a2a', armorD: '#94681a', crest: 'horns', name: 'SAMURAI' },
];
const NB = [{ x: 470, y: 1400, s: 1 }, { x: 385, y: 1340, s: .9 }, { x: 300, y: 1400, s: 1 }, { x: 215, y: 1340, s: .9 }];
const SB = [{ x: 610, y: 1400, s: 1 }, { x: 700, y: 1340, s: .9 }, { x: 790, y: 1400, s: 1 }, { x: 880, y: 1340, s: .9 }];
const SNEAK_V = 80, CRANE_X = 590;

const LINES = [
  [7.15, 10.1, 'S0', 'Nice outfit. Get dressed in the dark?'],
  [10.1, 11.78, 'N0', '…That\'s literally the point.'],
  [12.1, 14.45, 'N2', 'Your armor\'s louder than a drawer full of forks.'],
  [14.5, 16.4, 'S2', 'At least people can SEE us.'],
  [17.02, 18.91, 'N3', 'Can they? I\'ve been here the whole time.'],
  [19.3, 22.0, 'S1', 'Your sneaking is so bad, I heard you two scenes ago.'],
  [22.0, 24.2, 'N0', 'Big talk for someone who\'s paper-thin.'],
  [24.2, 25.8, 'S0', 'WE\'RE ALL paper-thin.'],
  [26.0, 28.0, 'N0', 'Then this\'ll be a FOLD-ing match.'],
  [29.2, 30.2, 'S0', 'CHARGE!!', 'shout'],
  [52.35, 54.0, 'N2', '…Was the crane necessary?', 'whisper'],
  [54.0, 55.5, 'N0', 'Style points. ✨'],
];

// comic SFX words: [t, text, x, y, size, color, rot]
const FXT = [
  [3.0, 'BUMP!', 540, 1175, 96, '#ffd23f', -0.12],
  [14.5, 'clink clank', 800, 1070, 46, '#dfe7f0', 0.1],
  [18.45, '!?', 790, 1020, 100, '#ff5d5d', 0.1],
  [25.2, 'fwip', 540, 1020, 56, '#dfe7f0', -0.08],
  [28.05, '*smack*', 395, 1045, 48, '#ffb3c7', -0.1],
  [30.95, 'FWIP!', 420, 1130, 74, '#9be7ff', -0.1],
  [31.4, 'BONK!', 560, 1000, 96, '#ffd23f', 0.12],
  [31.6, '?', 470, 1020, 90, '#ffffff', 0.1],
  [33.0, 'FAKE-OUT!', 300, 1060, 70, '#ff8fc0', -0.08],
  [33.1, 'BONK!', 340, 1320, 86, '#ffd23f', 0.1],
  [33.9, 'CRUMPLE!', 330, 1190, 78, '#ffb35c', -0.1],
  [36.05, 'WHIRRR!', 650, 1030, 84, '#ffd23f', 0.08],
  [39.3, 'FLIP!', 470, 1070, 84, '#9bd43a', -0.1],
  [40.2, 'FLOP!', 640, 1290, 84, '#ffd23f', 0.08],
  [42.1, 'FWAP!', 520, 1090, 70, '#7ff0de', -0.1],
  [42.5, 'FWOOOSH!', 730, 1090, 104, '#bff6ff', -0.06],
  [44.45, 'HI-YAAA!', 880, 1010, 84, '#ffb35c', 0.08],
  [45.45, 'FWIP!', 430, 1130, 74, '#9be7ff', -0.1],
  [45.55, 'BONK!', 520, 1340, 86, '#ffd23f', 0.1],
  [46.0, 'BONK!', 610, 1000, 96, '#ffd23f', -0.1],
  [46.3, 'psst.', 760, 1080, 52, '#dfe7f0', 0.08],
  [47.35, 'FOLD!', 470, 1060, 88, '#ff8f9b', -0.15],
  [48.05, 'FOLD!', 720, 1010, 96, '#ff8f9b', 0.12],
  [48.55, 'FOLD!', 470, 970, 104, '#ff8f9b', -0.08],
  [48.8, 'EXCELLENT!', 600, 1120, 96, '#ffd23f', 0],
  [31.55, 'NICE!', 385, 1000, 80, '#ffd23f', -0.08],
  [33.3, 'GOOD!', 200, 1030, 80, '#9bd43a', 0.08],
  [40.3, 'GREAT!', 385, 1010, 86, '#ff8fc0', -0.06],
  [49.6, 'POP!', 660, 1270, 66, '#ffffff', -0.1],
  [49.67, 'POP!', 760, 1330, 66, '#ffffff', 0.1],
  [49.74, 'POP!', 860, 1270, 66, '#ffffff', -0.05],
  [55.85, 'fwump', 900, 990, 60, '#efe6d2', 0.06],
];
const FX_SND = { 'BUMP!': 'bump', 'clink clank': 'clank', '!?': 'alert2', 'fwip': 'fwip', '*smack*': 'smack', 'FWIP!': 'fwip', 'BONK!': 'bonk', '?': 'boing', 'FAKE-OUT!': 'fwip', 'CRUMPLE!': 'crumple', 'WHIRRR!': 'whirr', 'FLIP!': 'whoosh', 'FLOP!': 'flop', 'FWAP!': 'fan', 'FWOOOSH!': 'gust', 'HI-YAAA!': 'whoosh', 'psst.': 'tap', 'FOLD!': 'fold', 'EXCELLENT!': 'tada', 'NICE!': 'rate', 'GOOD!': 'rate', 'GREAT!': 'rate', 'POP!': 'pop2', 'fwump': 'fwump' };

// smoke poofs: [t, x, y, s]
const POOFS = [
  [16.9, 215, 1340, .9], [17.0, 835, 1340, .9], [19.5, 835, 1340, .9], [19.6, 215, 1340, .9],
  [30.95, 385, 1340, .9], [31.45, 385, 1340, .9],
  [33.2, 300, 1400, 1],
  [38.0, 520, 1340, .9], [38.1, 215, 1340, .9],
  [45.45, 450, 1400, 1], [46.25, 690, 1400, 1],
  [48.72, CRANE_X, 1400, 1.1],
  [55.5, 450, 1400, 1], [55.5, 385, 1340, .9], [55.5, 370, 1400, 1], [55.5, 215, 1340, .9],
];

const SHAKES = [[3.0, 16, .5], [4.15, 6, .3], [29.55, 12, .4], [31.4, 8, .3], [33.1, 8, .3], [40.2, 10, .35], [45.55, 8, .3], [46.0, 9, .3], [48.75, 7, .3], [55.9, 5, .3]];

// ---------------------------------------------------------------------------
const plateau = (t, a, b, r = 0.35) => smooth(seg(t, a - r, a)) * (1 - smooth(seg(t, b, b + r)));
function speaking(id, t) { for (const L of LINES) if (L[2] === id && t >= L[0] && t < L[1]) return true; return false; }
function thinGag(t) { const u = smooth(seg(t, 25.15, 25.35)) * (1 - smooth(seg(t, 25.65, 25.85))); return lerp(1, 0.035, u); }
function flipTo(t, a, b, from, to) { // paper flip between facings
  const u = seg(t, a, b); return lerp(from, to, smooth(u));
}

function sneakPose(P, tau, i) {
  const ph = TAU * tau / 0.8 + i * 1.3, s = Math.sin(ph);
  P.legF = 8 + 62 * Math.max(0, s) - 12 * Math.max(0, -s);
  P.legB = 8 + 62 * Math.max(0, -s) - 12 * Math.max(0, s);
  P.lift = 10 + 12 * Math.abs(Math.sin(ph));
  P.lean = 0.16 + 0.04 * Math.sin(ph * 2);
  P.armF = 118 + 18 * s; P.armB = 150 - 18 * s;
  P.eyes = 's'; P.lookX = Math.sin(ph * 0.5 + i) > 0 ? 1 : -0.6; P.headTilt = -0.06 * s;
  P.sy = 0.94 + 0.03 * Math.abs(s);
}
function stance(P, t, i) {
  P.lean = 0.06; P.armF = 72 + 6 * Math.sin(TAU * t + i); P.armB = 38; P.legF = 22; P.legB = -22;
  P.lift = 3 + 3 * Math.sin(TAU * t + i); P.eyes = 'a'; P.brow = 1; P.lookX = 1;
}
function proud(P, t, i) {
  P.lean = -0.05; P.armF = 22; P.armB = -26; P.legF = 16; P.legB = -16;
  P.lift = 2 + 2.5 * Math.sin(TAU * t * 0.5 + i); P.eyes = 'n'; P.brow = 1; P.lookX = 1;
}
function talkAnim(P, t) {
  P.armF = 100 + 26 * Math.sin(TAU * t * 2.2); P.lift += 4 * Math.abs(Math.sin(TAU * t * 2.2)); P.talk = true;
}
function runPose(P, t) {
  const s = Math.sin(TAU * t * 4);
  P.legF = 40 * s; P.legB = -40 * s; P.lean = 0.22; P.lift = 8 * Math.abs(s); P.armB = 40 - 30 * s;
}
function freezePose(P, t, i) {
  const d = i * 0.08;
  P.armF = 150; P.armB = 165; P.legF = 24; P.legB = -24; P.eyes = 'w'; P.lean = -0.06;
  P.lift = 46 * arc01(seg(t, 3.0 + d, 3.32 + d));
  const u = seg(t, 3.0 + d, 3.4 + d); P.sy = 1 - 0.18 * arc01(u); P.sx = 1 + 0.12 * arc01(u);
  P.x += Math.sin(t * 70 + i) * 1.3;
  P.lookX = 1; P.lookY = t > 4.5 ? lerp(-1, 1, seg(t, 4.6, 7.0)) : 0;
}


// ---- emotions: [from, to, who, props]; props.force overrides choreography-specific faces ----
const EMO = [
  [0, 3.0, 'N*', { mouth: 'smirk' }], [55.85, 60, 'N*', { mouth: 'smirk' }],
  [0, 3.0, 'N1', { emotes: ['sweat'] }], [55.85, 60, 'N1', { emotes: ['sweat'] }],
  [0, 3.0, 'S0', { eyes: 'smug', mouth: 'smile', force: 1 }],
  [3.0, 7.2, 'N* S*', { eyes: 'shock', mouth: 'gasp', force: 1 }],
  [3.3, 5.4, 'N0 S0', { emotes: ['gloom'] }],
  [4.6, 7.2, 'N* S*', { emotes: ['sweat'] }],
  [7.2, 10.2, 'S0', { eyes: 'smug', browRaise: 7, mouth: 'smirk', force: 1 }],
  [7.2, 10.2, 'N0', { eyes: 'flat', mouth: 'flat', force: 1 }],
  [7.2, 10.2, 'N2', { eyes: 'mad', mouth: 'frown', brow: 1.3, force: 1 }],
  [7.2, 12.1, 'N1 N3', { mouth: 'flat' }],
  [10.1, 12.1, 'N0', { eyes: 'smug', mouth: 'flat', browRaise: 6, force: 1 }],
  [10.1, 11.0, 'S0', { eyes: 'shock', mouth: 'gasp', force: 1 }],
  [11.0, 12.1, 'S0', { eyes: 'mad', mouth: 'g', emotes: ['vein'], force: 1 }],
  [12.1, 14.6, 'N2', { eyes: 'c', mouth: 'grin', force: 1 }],
  [13.3, 14.6, 'N1 N3', { eyes: 'c', mouth: 'grin', force: 1 }],
  [12.1, 14.6, 'S2', { eyes: 'sad', brow: -1, mouth: 'wobble', emotes: ['blush', 'sweat'], force: 1 }],
  [14.6, 16.6, 'S2', { eyes: 'mad', mouth: 'scream', emotes: ['vein'], shout: 1, force: 1 }],
  [14.6, 16.6, 'N2', { eyes: 'smug', mouth: 'smirk', force: 1 }],
  [14.6, 17.0, 'N0 N1', { mouth: 'flat' }],
  [16.9, 19.6, 'N3', { eyes: 'c', mouth: 'grin', emotes: ['sparkle'], force: 1 }],
  [17.0, 18.4, 'S2', { eyes: 'smug', mouth: 'smirk', force: 1 }],
  [18.4, 19.9, 'S2', { eyes: 'shock', mouth: 'gasp', emotes: ['gloom', 'sweat'], force: 1 }],
  [17.0, 19.9, 'S3', { eyes: 'shock', mouth: 'gasp', emotes: ['sweat'], force: 1 }],
  [17.2, 19.6, 'N0 N1 N2', { eyes: 'c', mouth: 'grin', force: 1 }],
  [19.3, 22.0, 'S1', { eyes: 'c', mouth: 'grin', force: 1 }],
  [19.3, 22.0, 'S0 S3', { eyes: 'c', mouth: 'smile', force: 1 }],
  [19.3, 22.0, 'N2', { eyes: 'mad', mouth: 'frown', emotes: ['steam'], force: 1 }],
  [19.3, 22.0, 'N0', { eyes: 'smug', mouth: 'flat', force: 1 }],
  [19.3, 22.0, 'N1 N3', { eyes: 'mad', mouth: 'frown', force: 1 }],
  [22.0, 24.3, 'N0', { eyes: 'smug', browRaise: 8, mouth: 'smirk', force: 1 }],
  [22.0, 24.3, 'N1 N2 N3', { eyes: 'c', mouth: 'smile', force: 1 }],
  [22.0, 24.3, 'S0', { eyes: 'mad', mouth: 'g', emotes: ['vein'], force: 1 }],
  [22.0, 24.3, 'S1 S2 S3', { eyes: 'shock', mouth: 'o', force: 1 }],
  [24.3, 25.15, 'S0', { eyes: 'mad', mouth: 'scream', emotes: ['vein', 'steam'], shout: 1, force: 1 }],
  [24.3, 25.15, 'N*', { eyes: 'w', mouth: 'o', force: 1 }],
  [25.15, 26.0, 'N* S*', { eyes: 'shock', mouth: 'gasp', emotes: ['sweat'], force: 1 }],
  [26.0, 28.2, 'N0', { eyes: 'wink', mouth: 'grin', emotes: ['sparkle'], force: 1 }],
  [26.0, 28.9, 'S*', { eyes: 'flat', mouth: 'wobble', force: 1 }],
  [26.0, 28.9, 'S3', { emotes: ['gloom'] }],
  [26.0, 27.95, 'N2 N3', { eyes: 'c', mouth: 'smile', force: 1 }],
  [27.95, 28.95, 'N1', { emotes: ['gloom'], mouth: 'flat' }],
  [28.9, 30.0, 'S*', { eyes: 'mad', mouth: 'scream', emotes: ['steam'], force: 1 }],
  [28.9, 30.0, 'N*', { eyes: 'mad', mouth: 'grin', force: 1 }],
  [30.0, 49.0, 'N*', { mouth: 'grin' }],
  [30.0, 30.9, 'S1', { mouth: 'scream', force: 1 }], [30.4, 31.35, 'S3', { mouth: 'scream', force: 1 }],
  [31.5, 32.4, 'N1', { eyes: 'wink', mouth: 'smirk', force: 1 }],
  [31.5, 32.2, 'S1', { emotes: ['sweat'] }],
  [31.4, 36.0, 'S3', { mouth: 'wobble', force: 1 }],
  [32.0, 33.0, 'S2', { eyes: 'mad', mouth: 'scream', emotes: ['steam'], force: 1 }],
  [32.6, 33.4, 'N2', { eyes: 'c', emotes: ['note'], force: 1 }],
  [35.4, 42.6, 'S2', { mouth: 'wobble', emotes: ['tears'], force: 1 }],
  [36.0, 37.8, 'S3', { mouth: 'scream', force: 1 }],
  [36.0, 38.0, 'N3', { eyes: 'c', emotes: ['sparkle'], force: 1 }],
  [37.8, 42.7, 'S3', { mouth: 'wobble', force: 1 }],
  [38.6, 39.3, 'S1', { eyes: 'mad', mouth: 'scream', force: 1 }],
  [39.3, 40.2, 'S1', { mouth: 'gasp', force: 1 }],
  [40.2, 49.6, 'S1', { mouth: 'wobble', force: 1 }],
  [42.0, 44.4, 'N0', { eyes: 'mad', mouth: 'grin', force: 1 }],
  [42.4, 44.4, 'S0', { emotes: ['sweat'] }],
  [42.6, 49.6, 'S2 S3', { mouth: 'wobble', force: 1 }],
  [44.4, 45.5, 'S0', { eyes: 'mad', mouth: 'scream', emotes: ['vein', 'steam'], force: 1 }],
  [46.0, 46.6, 'S0', { mouth: 'wobble', force: 1 }],
  [46.6, 48.0, 'S0', { eyes: 'shock', mouth: 'gasp', emotes: ['gloom', 'sweat'], force: 1 }],
  [46.3, 47.0, 'N0', { eyes: 'wink', mouth: 'smirk', force: 1 }],
  [47.0, 49.0, 'N0', { eyes: 'mad', mouth: 'grin', force: 1 }],
  [47.0, 49.0, 'N1 N2 N3', { eyes: 'w', mouth: 'o', force: 1 }],
  [49.0, 52.4, 'N*', { eyes: 'c', mouth: 'grin', force: 1 }],
  [49.0, 52.4, 'N0', { emotes: ['sparkle'] }], [49.0, 52.4, 'N1', { emotes: ['note'] }],
  [49.6, 51.8, 'S1 S2 S3', { eyes: 'shock', mouth: 'gasp', force: 1 }],
  [52.4, 54.0, 'N2', { eyes: 'sad', brow: -1, mouth: 'wobble', emotes: ['sweat'], force: 1 }],
  [52.4, 54.0, 'N0', { eyes: 'n', mouth: 'smile', force: 1 }],
  [52.4, 54.0, 'N1 N3', { eyes: 'n', mouth: 'flat', force: 1 }],
  [54.0, 55.5, 'N0', { eyes: 'wink', mouth: 'grin', emotes: ['sparkle', 'blush'], force: 1 }],
  [54.0, 55.5, 'N2', { eyes: 'flat', mouth: 'flat', emotes: ['gloom'], force: 1 }],
  [54.0, 55.5, 'N1 N3', { eyes: 'c', mouth: 'smile', force: 1 }],
];
const BLINK_OFF = { N0: .3, N1: 1.1, N2: 2.0, N3: 2.6, S0: .7, S1: 1.6, S2: 2.3, S3: .1 };
function whoMatch(spec, id) { return spec.split(' ').some(w => w === id || (w.endsWith('*') && id[0] === w[0])); }
function applyEmo(P, t) {
  if (!P || (P.kind !== 'ninja' && P.kind !== 'samurai')) return P;
  const special = ['x', 'w', 'c', 'flat'].includes(P.eyes) && !(P.kind === 'ninja' && P.eyes === 'c' && false);
  P.emotes = P.emotes ? [...P.emotes] : [];
  if (P.kind === 'ninja' && !P.mouth) P.mouth = 'flat';
  for (const [a, b, who, pr] of EMO) {
    if (t < a || t >= b || !whoMatch(who, P.id)) continue;
    for (const k in pr) {
      if (k === 'force') continue;
      if (k === 'emotes') { P.emotes.push(...pr.emotes); continue; }
      if (k === 'eyes' && P.eyes === 'x') continue;            // dizzy always wins
      if (!pr.force && (k === 'eyes' || k === 'mouth') && (special || (P.mouth && P.mouth !== 'n' && P.mouth !== 'flat' && k === 'mouth'))) continue;
      P[k] = pr[k];
    }
  }
  if (P.eyes === 'x') P.emotes = P.emotes.filter(e => e !== 'sparkle');
  P.blink = ((t + (BLINK_OFF[P.id] || 0)) % 3.0) < 0.13;
  return P;
}

// --- ninjas -------------------------------------------------------------------
function ninjaPose(i, t) { return applyEmo(ninjaPose0(i, t), t); }
function ninjaPose0(i, t) {
  const b = NB[i], tau = tauOf(t), I = NINJA_INFO[i];
  const P = { kind: 'ninja', id: 'N' + i, acc: I.acc, accD: I.accD, x: b.x, y: b.y, s: b.s, fx: 1, lift: 0, rot: 0, pivot: 150, sx: 1, sy: 1, alpha: 1, time: t, seed: i * 1.7, eyes: 'n', brow: 0 };
  if (t >= 55.5 && t < 55.85) return null;
  if (tau > -4.15 && tau < 3) { sneakPose(P, tau, i); P.x = b.x + SNEAK_V * (tau - 3); return P; }
  if (t < 7.2) { freezePose(P, t, i); if (i === 0) P.x -= 24 * easeOut(seg(t, 3, 3.18)) - 10 * seg(t, 3.18, 3.6); return P; }
  stance(P, t, i);
  if (speaking(P.id, t)) talkAnim(P, t);
  if (t >= 28.9 && t < 30) { P.lean = 0.12; P.legF = 30; P.legB = -30; P.brow = 1.4; }
  if (i === 0) {
    if (t >= 28.9) P.fan = 0;
    if (t >= 42.0 && t < 45.45) {
      P.x = lerp(470, 450, smooth(seg(t, 42, 42.3)));
      P.fan = smooth(seg(t, 42.05, 42.35));
      if (t >= 42.35 && t < 44.2) { P.armF = 105; P.fanRot = 0.55 * Math.sin(TAU * t * 3.5); P.lean = 0.14; P.eyes = 'c'; }
      if (t >= 44.2) P.fan = 1 - seg(t, 44.2, 44.5);
    }
    if (t >= 45.45 && t < 46.3) return null;
    if (t >= 46.3 && t < 47.0) { P.x = 690; P.fx = -1; P.fan = 0; P.eyes = 'c'; P.armF = 95 + 25 * Math.abs(Math.sin(TAU * t * 3)); }
    if (t >= 47.0 && t < 49.0) {
      const u = seg(t, 47, 49);
      P.x = t < 47.6 ? lerp(690, 600, ease(seg(t, 47, 47.6))) : lerp(600, 450, ease(seg(t, 47.6, 49)));
      P.lift = 230 * Math.sin(Math.PI * u) ** 0.7; P.fx = -1; P.fan = 0;
      P.rot = -TAU * ease(seg(t, 47.0, 47.3)); P.pivot = 150;
      P.armF = 150 + 40 * Math.sin(t * 60); P.armB = 150 + 40 * Math.cos(t * 55); P.legF = 60; P.legB = -10; P.eyes = 'a';
    }
    if (t >= 49.0) {
      P.x = 450; P.fx = flipTo(t, 49.05, 49.3, -1, 1); P.fan = 1; P.armF = 125; P.eyes = 'c'; P.lean = -0.04;
      if (t >= 49.6 && t < 50.4) P.fanRot = 0.6 * Math.sin(TAU * (t - 49.6) * 3);
      if (speaking('N0', t)) { talkAnim(P, t); P.armF = 125; P.eyes = 'wink'; P.blush = true; }
      if (t >= 52.4 && t < 54.0) { P.lookX = -1; P.eyes = 'n'; P.armF = 120; }
    }
  }
  if (i === 1) {
    if (t >= 27.95 && t < 28.95) { P.armF = 167; P.eyes = 'c'; P.headTilt = 0.12; P.lean = 0.1; }
    if (t >= 30.95 && t < 31.5) return null;
    if (t >= 31.5 && t < 32.3) { P.armF = 100; P.armB = 100; P.eyes = 'c'; P.lean = -0.05; }
    if (t >= 39.1 && t < 39.8) { const u = arc01(seg(t, 39.1, 39.8)); P.lean = 0.35 * u; P.legF = 22 + 75 * u; P.legB = -40; P.lift = 0; P.armB = 70; }
  }
  if (i === 2) {
    if (t >= 32.6 && t < 33.0) { P.x = 300 + 34 * Math.sin(TAU * seg(t, 32.6, 33.0)); P.lean = 0.2 * Math.sin(TAU * seg(t, 32.6, 33.0)); P.eyes = 'c'; }
    else if (t >= 33.0) { P.x = lerp(300, 200, easeOut(seg(t, 33.0, 33.2))); }
    if (t >= 51.6) { P.x = lerp(200, 370, seg(t, 51.6, 52.2)); if (t < 52.2) sneakPose(P, t, i); }
    if (t >= 52.4 && t < 54.0) { P.lean = 0.18; P.armF = 160; P.eyes = 'n'; P.lookX = 1; P.lift = 2; P.talk = false; }
    if (t >= 54.0) { P.eyes = 'flat'; P.lean = 0.02; }
  }
  if (i === 3) {
    if (t >= 16.9 && t < 17.0) return null;
    if (t >= 17.0 && t < 19.5) { P.x = 835; P.fx = -1; P.lean = 0.12; P.eyes = speaking('N3', t) ? 'c' : 'n'; P.lift = 4 + 30 * easeOut(seg(t, 17.0, 17.3)); }
    if (t >= 19.5 && t < 19.6) return null;
    if (t >= 35.6 && t < 38.0) {
      const sx = s3x(t);
      P.x = t < 36.0 ? lerp(215, 470, ease(seg(t, 35.6, 36.0))) : 470 + (sx - 540) * 0.25;
      if (t < 36.0) runPose(P, t);
      else { P.armF = 95 + 35 * Math.sin(t * 40); P.armB = 95 + 35 * Math.cos(t * 40); P.eyes = 'c'; P.lean = 0.1; }
    }
    if (t >= 38.0 && t < 38.1) return null;
  }
  P.fx *= thinGag(t);
  return P;
}

function s3x(t) { return lerp(540, 760, ease(seg(t, 36.0, 37.8))); }

// --- samurai ------------------------------------------------------------------
function blowAway(P, t, t0, k) {
  const u = seg(t, t0, t0 + 1.8);
  P.x += 1150 * easeIn(u) + 60 * u; P.lift += 380 * easeOut(clamp(u * 1.5)) + 700 * u * u + 30 * Math.sin(u * 9 + k); P.pivot = 150 * clamp(u * 4); P.sx = lerp(P.sx, 1, clamp(u * 3));
  P.rot += TAU * 1.3 * u; P.fx *= Math.cos(TAU * 2.5 * u + k);
}
function lying(P, sx) { P.rot = Math.PI / 2; P.pivot = 0; P.lift = 40 * P.s; P.sx = sx; P.eyes = 'x'; P.lean = 0; P.legF = 0; P.legB = 0; P.armF = 160; P.armB = 160; }

function samuraiPose(i, t) { return applyEmo(samuraiPose0(i, t), t); }
function samuraiPose0(i, t) {
  const b = SB[i], I = SAM_INFO[i];
  const P = { kind: 'samurai', id: 'S' + i, armor: I.armor, armorD: I.armorD, crest: I.crest, x: b.x, y: b.y, s: b.s, fx: -1, lift: 0, rot: 0, pivot: 150, sx: 1, sy: 1, alpha: 1, time: t, eyes: 'n', brow: 1 };
  if (t >= 51.8 || t < 0) return null;
  if (t < 3.0) {
    proud(P, t, i);
    if (i === 0) {
      P.x = t < 1.0 ? 730 : 610 + 60 * (3 - t);
      const s = Math.sin(TAU * t * 1.5); P.legF = 24 * s; P.legB = -24 * s; P.armF = 20 - 25 * s; P.armB = -20 + 25 * s; P.lift = 4 * Math.abs(s);
    }
    return P;
  }
  if (t < 7.2) {
    freezePose(P, t, i + 0.5); P.mouth = 'o';
    if (i === 0) P.x += 24 * easeOut(seg(t, 3, 3.18)) - 10 * seg(t, 3.18, 3.6);
    return P;
  }
  proud(P, t, i);
  if (speaking(P.id, t)) talkAnim(P, t);
  if (t >= 28.8) { P.sword = true; P.armF = 60; P.swordA = 70; P.mouth = 'g'; }
  if (i === 0) {
    if (t >= 28.7 && t < 30) { P.armF = 160; P.swordA = 10; P.mouth = 'o'; P.lean = 0.1; }
    if (t >= 30.0 && t < 42.4) {
      P.x = lerp(610, 940, ease(seg(t, 30, 30.8)));
      P.armF = 150 + 20 * Math.sin(TAU * t * 2); P.swordA = 20; P.mouth = 'o'; P.lift = 6 * Math.abs(Math.sin(TAU * t * 2));
    }
    if (t >= 42.4 && t < 44.4) { P.x = lerp(940, 985, seg(t, 42.4, 44.2)); P.lean = 0.24; P.eyes = 'flat'; P.mouth = 'g'; P.armF = 20; P.armB = 60; P.swordA = 120; P.x += Math.sin(t * 50) * 2; }
    if (t >= 44.4 && t < 45.4) { P.x = lerp(985, CRANE_X, ease(seg(t, 44.4, 45.4))); runPose(P, t); P.armF = 172; P.swordA = 0; P.mouth = 'o'; P.brow = 1.5; }
    if (t >= 45.4 && t < 46.0) {
      P.x = CRANE_X; P.armF = lerp(172, 55, easeIn(seg(t, 45.4, 45.55))); P.swordA = 90; P.lean = 0.25 * seg(t, 45.4, 45.55);
      if (t >= 45.6) { P.fx = -Math.cos(TAU * 2 * ease(seg(t, 45.6, 46.0))); P.armF = 100; }
    }
    if (t >= 46.0 && t < 47.3) {
      P.x = CRANE_X; P.sword = false; P.eyes = 'x'; P.dizzy = t < 46.6; P.rot = 0.1 * Math.sin(t * 6); P.pivot = 0;
      P.fx = flipTo(t, 46.6, 46.8, -1, 1); if (t >= 46.8) { P.eyes = 'w'; P.mouth = 'o'; P.dizzy = false; P.armF = 130; P.armB = 140; }
    }
    if (t >= 47.3) {
      P.x = CRANE_X; P.sword = false; P.fx = 1; P.eyes = 'w'; P.mouth = 'o'; P.armF = 140; P.armB = 150;
      const u = easeOut(seg(t, 47.3, 47.65)); P.sy = lerp(1, 0.52, u); P.sx = lerp(1, 1.12, u);
      if (t >= 47.85) { const v = seg(t, 47.85, 48.0); P.sx *= 1 - 0.6 * v; P.sy *= 1 - 0.6 * v; P.alpha = 1 - v; }
      if (t >= 48.0) {
        if (t < 48.72) {
          const F = { kind: 'fold', x: CRANE_X, y: 1400, s: 1, fx: 1, lift: 0, rot: 0, pivot: 80, sx: 1, sy: 1, alpha: 1, time: t };
          F.sx = F.sy = backOut(seg(t, 47.95, 48.1));
          if (t < 48.42) { F.stage = 0; F.u = smooth(seg(t, 48.08, 48.4)); }
          else { F.stage = 1; F.u = 1; F.sx = t > 48.52 ? Math.max(0.02, 1 - seg(t, 48.52, 48.72)) : 1; }
          return F;
        }
        const C = { kind: 'crane', x: CRANE_X, y: 1400, s: 1, fx: 1, lift: 0, rot: 0, pivot: 60, sx: 1, sy: 1, alpha: 1, time: t };
        C.sx = backOut(seg(t, 48.72, 48.95)); C.flap = 0.3;
        if (t >= 49.0) { C.rot = 0.06 * Math.sin(t * 5); C.lift = 0; }
        if (t >= 49.9 && t < 50.4) C.flap = 0.35 + 0.6 * Math.sin(TAU * (t - 49.9) * 4);
        if (t >= 50.4) { C.fx = flipTo(t, 50.5, 50.7, 1, -1); C.flap = 0.35 + 0.65 * Math.sin(TAU * t * 4); C.lift = 30 * seg(t, 50.6, 51.0); }
        if (t >= 51.0) return null; // handed over to the flying crane
        return C;
      }
    }
  }
  if (i === 1) {
    if (t >= 30.0 && t < 30.9) { P.x = lerp(700, 480, ease(seg(t, 30, 30.9))); runPose(P, t); P.armF = 165; P.swordA = 10; P.mouth = 'o'; }
    if (t >= 30.9 && t < 31.5) {
      P.x = 480; P.armF = lerp(165, 60, easeIn(seg(t, 30.9, 31.05))); P.swordA = 90;
      if (t >= 31.1) { P.fx = -Math.cos(TAU * ease(seg(t, 31.1, 31.5))); P.armF = 95; }
    }
    if (t >= 31.5 && t < 38.6) {
      P.x = t < 32.0 ? 480 : lerp(480, 640, ease(seg(t, 32.0, 32.6))); P.armF = 70; P.swordA = 70;
      if (t < 32.0) { P.lookX = Math.sin(t * 12) > 0 ? 1 : -1; P.eyes = 'w'; }
    }
    if (t >= 38.6 && t < 39.3) { P.x = lerp(640, 470, ease(seg(t, 38.6, 39.3))); runPose(P, t); P.armF = 165; P.swordA = 10; P.mouth = 'o'; }
    if (t >= 39.3 && t < 40.2) {
      const u = seg(t, 39.3, 40.2);
      P.x = lerp(470, 520, u); P.lift = 190 * arc01(u); P.rot = (TAU + Math.PI / 2) * ease(u); P.pivot = 150; P.eyes = 'w'; P.mouth = 'o'; P.sword = false; P.armF = 170; P.armB = 170;
    }
    if (t >= 40.2) {
      P.sword = false; lying(P, 0.72);
      P.x = 520 + 80 * easeOut(seg(t, 42.5, 43.3));
      if (t >= 42.5) P.sx = lerp(0.72, 0.5, seg(t, 42.5, 43.3));
      P.sy = 1 - 0.15 * arc01(seg(t, 40.2, 40.45));
      if (t >= 49.6) { P.sx *= 1 + 0.5 * arc01(seg(t, 49.6, 49.8)); blowAway(P, t, 49.8, 1); }
    }
  }
  if (i === 2) {
    if (t >= 14.4 && t < 15.1) { P.x += Math.sin(t * 60) * 3; P.lift += 6 * Math.abs(Math.sin(t * 30)); P.eyes = 'flat'; }
    if (t >= 18.4 && t < 20.2) {
      P.fx = t < 19.9 ? flipTo(t, 18.4, 18.65, -1, 1) : flipTo(t, 19.9, 20.15, 1, -1);
      if (t < 19.9) { P.eyes = 'w'; P.mouth = 'o'; P.lift = 40 * arc01(seg(t, 18.4, 18.8)); P.armF = 150; P.armB = 160; }
    }
    if (t >= 32.0 && t < 33.0) { P.x = lerp(790, 400, ease(seg(t, 32, 33))); runPose(P, t); P.armF = 165; P.swordA = 10; P.mouth = 'o'; }
    if (t >= 33.0 && t < 33.2) { P.x = 400; P.armF = lerp(165, 45, easeIn(seg(t, 33.0, 33.1))); P.swordA = 95; P.lean = 0.3; }
    if (t >= 33.2 && t < 33.85) {
      const u = seg(t, 33.2, 33.85);
      P.x = lerp(400, 300, u); P.lift = 150 * arc01(u); P.rot = -TAU * ease(u); P.eyes = 'w'; P.mouth = 'o'; P.armF = 160; P.armB = 160; P.sword = t < 33.5;
    }
    if (t >= 33.85 && t < 35.7) {
      P.sword = false;
      const c = t < 35.35 ? smooth(seg(t, 33.85, 34.2)) : 1 - smooth(seg(t, 35.35, 35.7));
      P.crumple = c; P.x = lerp(300, 660, ease(seg(t, 34.25, 35.3))); P.rollA = (P.x - 300) / 55;
      P.eyes = 'x';
    }
    if (t >= 35.35) { P.crinkle = true; P.sword = false; if (t >= 35.7) P.x = 660; if (t < 37.2) { P.eyes = 'x'; P.dizzy = true; } }
    if (t >= 42.6) {
      const u = seg(t, 42.6, 43.6);
      if (t < 43.6) { P.x = lerp(660, 700, u); P.lift = 130 * arc01(u); P.rot = (TAU + Math.PI / 2) * ease(u); P.eyes = 'w'; P.mouth = 'o'; P.dizzy = false; }
      else { lying(P, 0.55); P.x = 700; P.sy = 1 - 0.15 * arc01(seg(t, 43.6, 43.85)); if (t >= 49.67) { P.sx *= 1 + 0.5 * arc01(seg(t, 49.67, 49.87)); blowAway(P, t, 49.87, 2); } }
    }
  }
  if (i === 3) {
    if (t >= 17.0 && t < 19.9) { P.x = lerp(880, 935, smooth(seg(t, 17.0, 17.3))); P.eyes = 'w'; P.lean = -0.1; }
    if (t >= 19.9 && t < 20.3) P.x = lerp(935, 880, smooth(seg(t, 19.9, 20.3)));
    if (t >= 30.4 && t < 31.4) { P.x = lerp(880, 540, ease(seg(t, 30.4, 31.3))); runPose(P, t); P.armF = 165; P.swordA = 10; P.mouth = 'o'; }
    if (t >= 31.4 && t < 36.0) {
      P.x = 540; P.sword = false; P.eyes = 'x'; P.dizzy = true; P.rot = 0.12 * Math.sin(t * 5); P.pivot = 0;
      const u = seg(t, 31.4, 31.65); P.sy = 1 - 0.25 * arc01(u); P.sx = 1 + 0.15 * arc01(u);
    }
    if (t >= 36.0 && t < 37.8) {
      const u = seg(t, 36.0, 37.8);
      P.x = s3x(t); P.sword = false; P.rot = -TAU * 3 * ease(u); P.pivot = 150; P.lift = 50 * arc01(u); P.armF = 90; P.armB = 270; P.legF = 30; P.legB = -30; P.eyes = 'x';
    }
    if (t >= 37.8 && t < 42.7) { P.x = 760; P.sword = false; P.eyes = 'x'; P.dizzy = true; P.rot = 0.14 * Math.sin(t * 4.5); P.pivot = 0; }
    if (t >= 42.7) {
      P.sword = false; const u = seg(t, 42.7, 43.7);
      if (t < 43.7) { P.x = lerp(760, 780, u); P.lift = 120 * arc01(u); P.rot = (TAU + Math.PI / 2) * ease(u); P.eyes = 'w'; P.mouth = 'o'; }
      else { lying(P, 0.55); P.x = 780; P.sy = 1 - 0.15 * arc01(seg(t, 43.7, 43.95)); if (t >= 49.74) { P.sx *= 1 + 0.5 * arc01(seg(t, 49.74, 49.94)); blowAway(P, t, 49.94, 3); } }
    }
  }
  P.fx *= thinGag(t);
  return P;
}

// --- camera -------------------------------------------------------------------
const CAMK = [
  [3.0, 540, 992, 1.2], [3.22, 540, 1150, 1.6], [3.9, 540, 1150, 1.6], [5.0, 548, 985, 1.24],
  [29.3, 548, 985, 1.24], [30.0, 560, 965, 1.18], [46.8, 560, 965, 1.18], [47.3, 590, 1150, 1.45],
  [49.2, 590, 1150, 1.45], [50.0, 580, 975, 1.22], [55.6, 560, 975, 1.22],
];
function loopCam(t) { const tau = tauOf(t); return { c: 380 + 53.333 * tau, cy: 992, z: 1.2 }; }
function storyCam(t) {
  let k = CAMK.length - 1;
  for (let j = 0; j < CAMK.length - 1; j++) if (t < CAMK[j + 1][0]) { k = j; break; }
  if (t >= CAMK[CAMK.length - 1][0]) { const L = CAMK[CAMK.length - 1]; return { c: L[1], cy: L[2], z: L[3] }; }
  const A = CAMK[k], B = CAMK[k + 1], u = (k === 0 ? easeOut : ease)(seg(t, A[0], B[0]));
  const cam = { c: lerp(A[1], B[1], u), cy: lerp(A[2], B[2], u), z: lerp(A[3], B[3], u) };
  if (t > 7 && t < 29.5) { // drift toward whoever is talking
    for (const L of LINES) { const w = plateau(t, L[0], L[1], 0.4); if (w > 0) { const x = (L[2][0] === 'N' ? NB : SB)[+L[2][1]].x; cam.c += (x - 548) * 0.12 * w; cam.z += 0.03 * w; } }
  }
  return cam;
}
function getCam(t) {
  if (t < 3) return loopCam(t);
  const s = storyCam(t);
  if (t >= 55.6) { const w = smooth(seg(t, 55.6, 57.4)), l = loopCam(t); return { c: lerp(s.c, l.c, w), cy: lerp(s.cy, l.cy, w), z: lerp(s.z, l.z, w) }; }
  return s;
}
let cam = { c: 540, cy: 960, z: 1, sx: 0, sy: 0 };
function w2s(x, y) { return [(x - cam.c) * cam.z + 540 + cam.sx, (y - cam.cy) * cam.z + 960 + cam.sy]; }
function layerXf(ctx, p, S = 1, x0 = 0, y0 = 0) {
  const zl = 1 + (cam.z - 1) * p;
  const e = (x0 - 540 - (cam.c - 540) * p) * zl + 540 + cam.sx * p;
  const f = (y0 - 960 - (cam.cy - 960) * p) * zl + 960 + cam.sy * p;
  ctx.setTransform(zl / S, 0, 0, zl / S, e, f);
}

// --- rendering helpers -----------------------------------------------------------
let CH, CHX;
function renderCutout(ctx, drawFn, X, Y, k, P) {
  const lift = P.lift || 0, ox = CH.width / 2, oy = CH.height * 0.64;
  const bx0 = Math.max(0, ox - 460 * k), bx1 = Math.min(CH.width, ox + 460 * k);
  const by0 = Math.max(0, oy - (560 + Math.max(0, lift)) * k), by1 = Math.min(CH.height, oy + 300 * k);
  CHX.setTransform(1, 0, 0, 1, 0, 0); CHX.clearRect(bx0, by0, bx1 - bx0, by1 - by0);
  CHX.setTransform(k, 0, 0, k, ox, oy);
  CHX.translate(0, -lift);
  if (P.rot) { CHX.translate(0, -P.pivot); CHX.rotate(P.rot); CHX.translate(0, P.pivot); }
  let fx = (P.fx ?? 1) * (P.sx ?? 1); if (Math.abs(fx) < 0.025) fx = fx < 0 ? -0.025 : 0.025;
  CHX.scale(fx, P.sy ?? 1);
  drawFn(CHX, P);
  ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = P.alpha ?? 1;
  ctx.shadowColor = 'rgba(12,6,30,0.38)'; ctx.shadowOffsetX = 9 * k; ctx.shadowOffsetY = 11 * k; ctx.shadowBlur = 6 * k;
  ctx.drawImage(CH, bx0, by0, bx1 - bx0, by1 - by0, X - ox + bx0, Y - oy + by0, bx1 - bx0, by1 - by0);
  ctx.restore();
}
function drawEntity(ctx, P) {
  const [X, Y] = w2s(P.x, P.y); const k = cam.z * P.s;
  if (P.kind === 'ninja') renderCutout(ctx, drawNinja, X, Y, k, P);
  else if (P.kind === 'samurai') {
    if (P.crumple > 0) {
      const c = P.crumple;
      renderCutout(ctx, (o, Q) => {
        if (c < 1) { o.save(); o.translate(0, -150); o.scale(1 - 0.75 * c, 1 - 0.75 * c); o.translate(0, 150); drawSamurai(o, Q); o.restore(); }
        o.save(); o.translate(0, -62); o.rotate(Q.rollA || 0); o.globalAlpha = smooth(clamp(c * 1.6)); for (const m of ['b', 'f']) crumpleBall(o, m, Q.armor, 11, 62 * (0.6 + 0.4 * c)); o.restore();
      }, X, Y, k, P);
    } else renderCutout(ctx, drawSamurai, X, Y, k, P);
  }
  else if (P.kind === 'fold') renderCutout(ctx, drawFoldPaper, X, Y, k, P);
  else if (P.kind === 'crane') renderCutout(ctx, drawCrane, X, Y, k, P);
}

function comic(ctx, text, x, y, size, rot, sc, fill, font = 'Bangers') {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(sc, sc);
  ctx.font = `${size}px ${font}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  ctx.shadowColor = 'rgba(12,6,30,0.4)'; ctx.shadowOffsetX = 6; ctx.shadowOffsetY = 8; ctx.shadowBlur = 4;
  ctx.strokeStyle = PAPER; ctx.lineWidth = size * 0.36; ctx.strokeText(text, 0, 0);
  ctx.shadowColor = 'transparent';
  ctx.strokeStyle = INK; ctx.lineWidth = size * 0.16; ctx.strokeText(text, 0, 0);
  ctx.fillStyle = fill; ctx.fillText(text, 0, 0);
  ctx.restore();
}

const RATE = new Set(['NICE!', 'GOOD!', 'GREAT!', 'EXCELLENT!']);
function ratingBurst(ctx, X, Y, size, sc, age, col) { // spinning paper star burst behind action ratings
  ctx.save(); ctx.translate(X, Y); ctx.rotate(age * 2); ctx.scale(sc, sc);
  const R1 = size * 1.5, R2 = size * 0.95;
  cut(ctx, c => { for (let k = 0; k < 20; k++) { const a = k * Math.PI / 10, r = k % 2 ? R2 : R1; k ? c.lineTo(Math.cos(a) * r, Math.sin(a) * r) : c.moveTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); }, '#fff4c2', { b: 8, detail: c => { c.fillStyle = col; c.globalAlpha = 0.35; c.beginPath(); c.arc(0, 0, R2 * 0.8, 0, TAU); c.fill(); } });
  for (let k = 0; k < 4; k++) { const a = k * TAU / 4 + age * 3, r = R1 * 1.15; ctx.fillStyle = PAPER; star4(ctx, Math.cos(a) * r, Math.sin(a) * r, 18); ctx.fillStyle = '#ffd23f'; star4(ctx, Math.cos(a) * r, Math.sin(a) * r, 13); }
  ctx.restore();
}

function drawPoof(ctx, X, Y, k, u) {
  const R = rng(Math.round(X * 7 + Y));
  const g = easeOut(clamp(u * 1.6)), fade = 1 - smooth(seg(u, 0.55, 1));
  if (fade <= 0) return;
  for (let i = 0; i < 9; i++) {
    const a = i / 9 * TAU + R(), d = (30 + R() * 60) * g * k, r = (34 + R() * 30) * k * (0.4 + 0.6 * g) * fade;
    const x = X + Math.cos(a) * d, y = Y - 150 * k + Math.sin(a) * d * 0.9 - 30 * u * k;
    cut(ctx, c => c.arc(x, y, r, 0, TAU), i % 3 ? '#e6e2f0' : '#cfc8e2', { b: 8 * k, k, sx: 5, sy: 6 });
  }
}

function wrapText(ctx, text, maxW) {
  const words = text.split(' '), lines = []; let cur = '';
  for (const w of words) { const tst = cur ? cur + ' ' + w : w; if (ctx.measureText(tst).width > maxW && cur) { lines.push(cur); cur = w; } else cur = tst; }
  lines.push(cur); return lines;
}

const TYPE_CPS = 38;
function drawBubble(ctx, L, t, anchor) {
  const [a, b, who, text, style] = L;
  const sIn = backOut(seg(t, a, a + 0.22)), sOut = 1 - easeIn(seg(t, b - 0.12, b));
  const sc = sIn * sOut; if (sc <= 0.01) return;
  const fs = style === 'whisper' ? 48 : style === 'shout' ? 84 : 54;
  ctx.save();
  ctx.font = style === 'shout' ? `${fs}px Bangers` : `800 ${fs}px "Baloo 2"`;
  const lines = wrapText(ctx, text, 640), lh = fs * 1.12;
  const tw = Math.max(...lines.map(l => ctx.measureText(l).width));
  const bw = tw + 64, bh = lines.length * lh + 40;
  const m = 46;
  let [ax, ay] = anchor;
  const bx = clamp(ax, m + bw / 2, W - m - bw / 2), by = Math.max(170 + bh, ay - 70);
  ctx.translate(ax, ay); ctx.scale(sc, sc); ctx.translate(-ax, -ay);
  const path = c => {
    if (style === 'shout') {
      const n = 22; for (let i = 0; i < n; i++) { const ang = i / n * TAU, r = i % 2 ? 1.0 : 1.22; const px = bx + Math.cos(ang) * (bw / 2 + 20) * r, py = by - bh / 2 + Math.sin(ang) * (bh / 2 + 20) * r; i ? c.lineTo(px, py) : c.moveTo(px, py); }
      c.closePath();
    } else rr(c, bx - bw / 2, by - bh, bw, bh, 34);
    const tx = clamp(ax, bx - bw / 2 + 50, bx + bw / 2 - 50);
    c.moveTo(tx - 24, by - 4); c.lineTo(ax + (ax - tx) * 0.1, ay - 6); c.lineTo(tx + 22, by - 4); c.closePath();
  };
  ctx.shadowColor = 'rgba(12,6,30,0.4)'; ctx.shadowOffsetX = 8; ctx.shadowOffsetY = 10; ctx.shadowBlur = 6;
  ctx.beginPath(); path(ctx); ctx.fillStyle = style === 'shout' ? '#ffe066' : PAPER; ctx.fill();
  ctx.shadowColor = 'transparent';
  ctx.lineWidth = 6; ctx.strokeStyle = INK; ctx.lineJoin = 'round';
  if (style === 'whisper') ctx.setLineDash([16, 12]);
  ctx.stroke(); ctx.setLineDash([]);
  // cover the seam between tail and bubble
  ctx.fillStyle = style === 'shout' ? '#ffe066' : PAPER;
  if (style !== 'shout') { const tx = clamp(ax, bx - bw / 2 + 50, bx + bw / 2 - 50); ctx.fillRect(tx - 20, by - 14, 40, 12); }
  ctx.fillStyle = INK; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  let shown = Math.max(0, Math.floor((t - a - 0.12) * TYPE_CPS));
  ctx.textAlign = 'left';
  lines.forEach((l, i) => {
    const full = ctx.measureText(l).width, part = l.slice(0, Math.max(0, shown));
    shown -= l.length + 1;
    if (part) ctx.fillText(part, bx - full / 2, by - bh + 20 + lh * (i + 0.5) + fs * 0.06);
  });
  ctx.textAlign = 'center';
  // speaker name tab
  const info = who[0] === 'N' ? NINJA_INFO[+who[1]] : SAM_INFO[+who[1]];
  const tag = info.name, col = who[0] === 'N' ? info.accD : info.armorD;
  ctx.font = '32px Bangers'; const tgw = ctx.measureText(tag).width + 30;
  const gx = bx - bw / 2 + 18, gy = by - bh - 22;
  ctx.save(); ctx.translate(gx, gy); ctx.rotate(-0.05);
  ctx.beginPath(); rr(ctx, 0, -6, tgw, 42, 10); ctx.fillStyle = col; ctx.fill(); ctx.lineWidth = 5; ctx.strokeStyle = PAPER; ctx.stroke();
  ctx.fillStyle = '#fff'; ctx.textAlign = 'left'; ctx.fillText(tag, 15, 16);
  ctx.restore();
  ctx.restore();
}

function drawTitle(ctx, t) {
  let f;
  if (t < 10) f = 1 - smooth(seg(t, 2.3, 2.7));
  else f = backOut(seg(t, 58.6, 59.0));
  if (f <= 0.01) return;
  ctx.save();
  const banner = (cy, w, h, rot, drawText) => {
    ctx.save(); ctx.translate(540, cy); ctx.rotate(rot); ctx.scale(1, f);
    cut(ctx, c => rr(c, -w / 2, -h / 2, w, h, 18), '#f7efdc', { b: 12, sx: 9, sy: 12, blur: 6, detail: c => {
      c.strokeStyle = 'rgba(0,0,0,0.07)'; c.lineWidth = 3; c.beginPath(); c.moveTo(-w * 0.18, -h / 2); c.lineTo(-w * 0.18, h / 2); c.moveTo(w * 0.22, -h / 2); c.lineTo(w * 0.22, h / 2); c.stroke();
      c.fillStyle = 'rgba(160,60,60,0.10)'; c.fillRect(-w / 2, h / 2 - 12, w, 12);
    } });
    drawText(); ctx.restore();
  };
  banner(250, 960, 150, -0.025, () => {
    ctx.font = '112px Bangers'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    const parts = [['Ninjas ', '#1f3a7a'], ['vs. ', INK], ['Samurai…', '#c8323f']];
    const tw = parts.reduce((s, p) => s + ctx.measureText(p[0]).width, 0); let x = -tw / 2;
    for (const [s, c] of parts) { ctx.lineWidth = 10; ctx.strokeStyle = '#fff'; ctx.strokeText(s, x, 6); ctx.fillStyle = c; ctx.fillText(s, x, 6); x += ctx.measureText(s).width; }
  });
  banner(372, 760, 96, 0.02, () => {
    ctx.font = '800 56px "Baloo 2", "Noto Color Emoji"'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = INK; ctx.fillText('but they\'re made of paper 📜', 0, 6);
  });
  ctx.restore();
}

function drawFightStamp(ctx, t) {
  if (t < 29.5 || t > 30.75) return;
  const sIn = lerp(2.4, 1, easeOut(seg(t, 29.5, 29.62)));
  const f = 1 - smooth(seg(t, 30.45, 30.75));
  ctx.save(); ctx.translate(540, 760); ctx.rotate(-0.08); ctx.scale(sIn, sIn * f);
  cut(ctx, c => rr(c, -330, -120, 660, 240, 26), '#c8323f', { b: 16, sx: 12, sy: 16, blur: 8, detail: c => { c.strokeStyle = '#ffd23f'; c.lineWidth = 8; c.strokeRect(-305, -95, 610, 190); } });
  ctx.font = '210px Bangers'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
  ctx.lineWidth = 18; ctx.strokeStyle = INK; ctx.strokeText('FIGHT!', 0, 12); ctx.fillStyle = '#ffd23f'; ctx.fillText('FIGHT!', 0, 12);
  ctx.restore();
}

function lanternLayer(ctx, t) {
  layerXf(ctx, 0.7);
  const ropeY = x => 690 + 46 * (1 - Math.pow(((((x + 700) % 300) + 300) % 300) / 150 - 1, 2));
  ctx.lineWidth = 4; ctx.strokeStyle = '#1d1a33'; ctx.beginPath();
  for (let x = -700; x <= 1900; x += 10) x === -700 ? ctx.moveTo(x, ropeY(x)) : ctx.lineTo(x, ropeY(x)); ctx.stroke();
  for (let k = 0, x = -550; x < 1900; x += 300, k++) {
    const y = ropeY(x), a = 0.13 * Math.sin(TAU * t / 2 + k * 0.9), col = k % 2 ? '#f08a2c' : '#e2463b';
    ctx.save(); ctx.translate(x, y); ctx.rotate(a);
    const glow = ctx.createRadialGradient(0, 62, 10, 0, 62, 140);
    glow.addColorStop(0, `rgba(255,190,90,${0.38 + 0.05 * Math.sin(TAU * t * 3 + k)})`); glow.addColorStop(1, 'rgba(255,170,80,0)');
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(0, 62, 140, 0, TAU); ctx.fill();
    ctx.strokeStyle = '#1d1a33'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 22); ctx.stroke();
    cut(ctx, c => { c.ellipse(0, 62, 36, 44, 0, 0, TAU); }, col, { b: 8, sx: 5, sy: 6, detail: c => {
      c.fillStyle = 'rgba(255,230,150,0.35)'; c.beginPath(); c.ellipse(-6, 56, 18, 30, 0, 0, TAU); c.fill();
      c.strokeStyle = 'rgba(80,20,10,0.35)'; c.lineWidth = 2.5; for (let yy = 30; yy < 100; yy += 11) { c.beginPath(); c.moveTo(-40, yy); c.lineTo(40, yy); c.stroke(); }
    } });
    ctx.fillStyle = '#1d1a33'; ctx.fillRect(-16, 18, 32, 8); ctx.fillRect(-16, 100, 32, 8);
    ctx.restore();
  }
}

function drawStage(ctx, t) { // theatre frame: scalloped valance, side drapes, footlights
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const sway = 4 * Math.sin(TAU * t / 4);
  for (const side of [0, 1]) {
    const x0 = side ? W - 58 + sway : -sway;
    cut(ctx, c => { c.moveTo(side ? W : 0, 0); c.lineTo(x0 + (side ? 0 : 58), 0); c.quadraticCurveTo(x0 + (side ? -14 : 72), H * 0.5, x0 + (side ? 6 : 52), H); c.lineTo(side ? W : 0, H); c.closePath(); }, '#b8202f', { b: 10, sx: side ? -8 : 8, detail: c => {
      for (let k = 0; k < 3; k++) { c.fillStyle = k % 2 ? 'rgba(0,0,0,0.18)' : 'rgba(255,255,255,0.12)'; c.fillRect(side ? W - 50 + k * 16 : 4 + k * 16, 0, 8, H); }
    } });
  }
  cut(ctx, c => { c.moveTo(0, 0); c.lineTo(W, 0); c.lineTo(W, 70); for (let k = 8; k >= 0; k--) { const x = k * W / 8; c.quadraticCurveTo(x + W / 16, 118 + sway * 0.5, x, 70); } c.closePath(); }, '#c82535', { b: 10, detail: c => {
    c.fillStyle = '#e8b339'; c.fillRect(0, 0, W, 14); c.fillStyle = 'rgba(0,0,0,0.15)';
    for (let k = 0; k < 8; k++) c.fillRect(k * W / 8 + W / 16 - 4, 14, 8, 100);
  } });
  ctx.fillStyle = '#e8b339'; for (let k = 0; k <= 8; k++) { ctx.beginPath(); ctx.arc(k * W / 8, 76, 9, 0, TAU); ctx.fill(); }
  // footlights
  cut(ctx, c => rr(c, -20, H - 70, W + 40, 120, 10), '#3a2418', { b: 8, sy: -6 });
  for (let k = 0; k < 9; k++) {
    const x = 60 + k * (W - 120) / 8, y = H - 50, fl = 0.85 + 0.15 * Math.sin(TAU * t * 2 + k);
    const g = ctx.createRadialGradient(x, y, 4, x, y, 90); g.addColorStop(0, `rgba(255,220,140,${0.55 * fl})`); g.addColorStop(1, 'rgba(255,200,120,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 90, 0, TAU); ctx.fill();
    cut(ctx, c => c.ellipse(x, y, 20, 13, 0, 0, TAU), '#ffe9a8', { b: 6, sx: 3, sy: 4 });
  }
}

function moonLayer(ctx, t) {
  layerXf(ctx, 0.05);
  const g = ctx.createRadialGradient(720, 560, 150, 720, 560, 330);
  g.addColorStop(0, 'rgba(255,240,200,0.35)'); g.addColorStop(1, 'rgba(255,240,200,0)');
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(720, 560, 330, 0, TAU); ctx.fill();
  cut(ctx, c => c.arc(720, 560, 160, 0, TAU), '#fff1c4', { b: 12, detail: c => {
    c.fillStyle = 'rgba(220,190,120,0.35)';
    [[670, 510, 34], [780, 600, 24], [700, 640, 16], [790, 500, 12]].forEach(([x, y, r]) => { c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); });
    c.strokeStyle = 'rgba(0,0,0,0.06)'; c.lineWidth = 3; c.beginPath(); c.moveTo(560, 600); c.lineTo(880, 520); c.stroke();
  } });
  // sleepy paper-moon face (wakes up in shock at the bump)
  ctx.save(); ctx.strokeStyle = '#7a5a30'; ctx.fillStyle = '#7a5a30'; ctx.lineWidth = 6; ctx.lineCap = 'round';
  const awake = t >= 3.05 && t < 7.0;
  for (const ex of [680, 760]) {
    ctx.beginPath();
    if (awake) { ctx.fillStyle = '#fff'; ctx.ellipse(ex, 540, 15, 19, 0, 0, TAU); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#3a2a18'; ctx.beginPath(); ctx.arc(ex, 545, 5, 0, TAU); ctx.fill(); }
    else { ctx.arc(ex, 536, 15, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke(); }
  }
  ctx.fillStyle = 'rgba(255,140,140,0.45)'; for (const ex of [650, 790]) { ctx.beginPath(); ctx.ellipse(ex, 580, 16, 9, 0, 0, TAU); ctx.fill(); }
  ctx.beginPath();
  if (awake) { ctx.fillStyle = '#7a5a30'; ctx.ellipse(720, 605, 11, 14, 0, 0, TAU); ctx.fill(); }
  else { ctx.arc(720, 585, 22, 0.2 * Math.PI, 0.8 * Math.PI); ctx.stroke(); }
  ctx.restore();
  const clouds = [[0, 470, 1], [600, 760, 0.8], [1100, 330, 0.9], [1500, 900, 0.7]];
  for (const [x0, y, s] of clouds) {
    const x = ((x0 + 30 * t) % 1800 + 1800) % 1800 - 420;
    cut(ctx, c => { c.arc(x, y, 50 * s, Math.PI * 0.9, Math.PI * 1.9); c.arc(x + 70 * s, y - 20 * s, 60 * s, Math.PI * 1.1, Math.PI * 1.95); c.arc(x + 150 * s, y, 46 * s, Math.PI * 1.2, Math.PI * 0.1); c.lineTo(x - 50 * s, y + 6 * s); c.closePath(); }, '#7d6db3', { b: 8, sx: 5, sy: 6, detail: c => { c.fillStyle = 'rgba(255,255,255,0.12)'; c.fillRect(x - 60 * s, y - 90 * s, 280 * s, 40 * s); } });
  }
}

function foreground(ctx, t) {
  layerXf(ctx, 1.3);
  for (const x of [-300, 40, 330, 760, 1120, 1450]) {
    cut(ctx, c => { for (let j = 0; j < 5; j++) { const bx = x + j * 22, h = 110 + (j % 3) * 40, sw = 10 * Math.sin(TAU * t / 3 + j + x); c.moveTo(bx - 14, 1980); c.quadraticCurveTo(bx - 4 + sw, 1980 - h * 0.6, bx + 6 + sw * 2, 1980 - h); c.quadraticCurveTo(bx + 4 + sw, 1980 - h * 0.5, bx + 14, 1980); } }, '#244a3d', { b: 8 });
  }
}

// flying crane: screen-space path; t' runs continuously over the loop cut
function bgCranePos(tp) { const u = (tp - 54) / 12; return [140 + 1100 * u, 600 - 120 * u + 16 * Math.sin(TAU * (tp - 54) / 4)]; }
function flyingCrane(t) {
  const tp = t >= 30 ? t : t + 60;
  if (tp < 51.0 || tp > 67.5) return null;
  const C = { kind: 'crane', fx: -1, sx: 1, sy: 1, lift: 0, rot: 0, pivot: 60, alpha: 1, time: t };
  if (tp < 54) {
    const u = ease(seg(tp, 51, 54));
    const S = w2s(CRANE_X, 1370), E = bgCranePos(54), Cc = [S[0] - 300, S[1] - 650];
    const x = (1 - u) ** 2 * S[0] + 2 * (1 - u) * u * Cc[0] + u * u * E[0];
    const y = (1 - u) ** 2 * S[1] + 2 * (1 - u) * u * Cc[1] + u * u * E[1];
    C.X = x; C.Y = y; C.k = lerp(cam.z, 0.24, easeOut(seg(tp, 51, 54)));
    C.flap = 0.35 + 0.65 * Math.sin(TAU * tp * 4);
    C.fx = flipTo(tp, 53.5, 53.85, -1, 1);
    C.near = tp < 53.1;
  } else {
    const [x, y] = bgCranePos(tp); C.X = x; C.Y = y; C.k = 0.24; C.fx = 1; C.flap = 0.35 + 0.65 * Math.sin(TAU * tp * 3); C.near = false;
  }
  return C;
}

function leafPos(t) {
  if (t < 4.4 || t > 30.3) return null;
  if (t < 7.0) { const u = seg(t, 4.4, 7.0); return [540 + 46 * Math.sin(u * 9), lerp(760, 1395, u), 0.9 * Math.sin(u * 9 + 1)]; }
  if (t < 29.55) return [540 + 46 * Math.sin(9), 1395, 1.4];
  const u = seg(t, 29.55, 30.3); return [540 + 46 * Math.sin(9) - 700 * u, 1395 - 400 * u, 1.4 + 9 * u];
}

// ---------------------------------------------------------------------------
let CTX;
function init(canvas) {
  CTX = canvas.getContext('2d');
  CH = makeCanvas(1400, 1400); CHX = CH.getContext('2d');
  buildBackground();
}

function draw(t) {
  t = ((t % D) + D) % D;
  const ctx = CTX;
  const cm = getCam(t); cam = { ...cm, sx: 0, sy: 0 };
  for (const [ts, amp, dur] of SHAKES) if (t >= ts && t < ts + dur) { const d = 1 - (t - ts) / dur; cam.sx += amp * d * Math.sin(t * 83); cam.sy += amp * d * Math.cos(t * 71); }
  if (t > 42.5 && t < 44.0) { cam.sx += 3 * Math.sin(t * 90); cam.sy += 3 * Math.cos(t * 77); }

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(BG.sky, 0, 0);
  for (const s of BG.stars) {
    const a = 0.45 + 0.45 * Math.sin(TAU * s.f * t + s.ph);
    ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = '#fff6d8'; ctx.translate(s.x, s.y);
    ctx.beginPath(); ctx.moveTo(0, -s.r); ctx.lineTo(s.r * .3, 0); ctx.lineTo(0, s.r); ctx.lineTo(-s.r * .3, 0); ctx.closePath(); ctx.moveTo(-s.r, 0); ctx.lineTo(0, s.r * .3); ctx.lineTo(s.r, 0); ctx.lineTo(0, -s.r * .3); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  moonLayer(ctx, t);
  const fc = flyingCrane(t);
  if (fc && !fc.near) renderCutout(ctx, drawCrane, fc.X, fc.Y, fc.k, fc);
  layerXf(ctx, 0.15, LAYER.S, LAYER.x0, LAYER.y0); ctx.drawImage(BG.mtn, 0, 0);
  layerXf(ctx, 0.4, LAYER.S, LAYER.x0, LAYER.y0); ctx.drawImage(BG.vil, 0, 0);
  layerXf(ctx, 0.7, LAYER.S, LAYER.x0, LAYER.y0); ctx.drawImage(BG.bam, 0, 0);
  lanternLayer(ctx, t);
  layerXf(ctx, 1.0, LAYER.S, LAYER.x0, LAYER.y0); ctx.drawImage(BG.walk, 0, 0);

  // entities
  const ents = [];
  for (let i = 0; i < 4; i++) { const p = ninjaPose(i, t); if (p) ents.push(p); }
  for (let i = 0; i < 4; i++) { const p = samuraiPose(i, t); if (p) ents.push(p); }
  // N2 fake-out afterimages
  if (t >= 32.6 && t < 33.2) {
    for (const dt of [0.05, 0.1]) { const g = ninjaPose(2, t - dt); if (g) { g.alpha = 0.35; ents.push({ ...g, y: g.y - 0.1 }); } }
    if (t >= 33.0) { const g = ninjaPose(2, 32.999); g.x = 300; g.alpha = 0.55; g.y -= 0.1; ents.push(g); }
  }
  ents.sort((a, b) => a.y - b.y || (a.kind === 'samurai') - (b.kind === 'samurai'));
  // soft blob shadows on the walkway
  for (const P of ents) {
    if (P.alpha < 0.5) continue;
    const lying = P.pivot === 0 && Math.abs((P.rot || 0) - Math.PI / 2) < 0.3;
    const [X, Y] = w2s(P.x + (lying ? 150 * P.s : 0), P.y + 2); const k = cam.z * P.s;
    const f = 1 / (1 + Math.max(0, P.lift || 0) / 160);
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(30,12,30,${0.28 * f * (P.alpha ?? 1)})`;
    ctx.beginPath(); ctx.ellipse(X, Y, (lying ? 170 : P.kind === 'crane' ? 70 : 62) * k * f, 15 * k * f, 0, 0, TAU); ctx.fill(); ctx.restore();
  }
  for (const P of ents) drawEntity(ctx, P);

  // leaf
  const lf = leafPos(t);
  if (lf) {
    const [X, Y] = w2s(lf[0], lf[1]), k = cam.z;
    ctx.save(); ctx.setTransform(k, 0, 0, k, X, Y); ctx.rotate(lf[2]);
    cut(ctx, c => { c.moveTo(-26, 0); c.quadraticCurveTo(0, -22, 26, 0); c.quadraticCurveTo(0, 22, -26, 0); }, '#f08a2c', { b: 6, k, sx: 4, sy: 5, detail: c => { c.strokeStyle = '#b35a14'; c.lineWidth = 2; c.beginPath(); c.moveTo(-26, 0); c.lineTo(26, 0); c.stroke(); } });
    ctx.restore();
  }

  // corner wall (pop-up flap)
  const wf = t < 30 ? 1 - smooth(seg(t, 4.0, 4.45)) : (t >= 55.8 ? backOut(seg(t, 55.8, 56.3)) : 0);
  if (wf > 0.01) {
    layerXf(ctx, 1.0); ctx.translate(0, 1400); ctx.scale(1, wf); ctx.translate(0, -1400);
    ctx.drawImage(BG.wall, 620, 700);
    if (wf < 1) { ctx.fillStyle = `rgba(20,10,40,${0.45 * (1 - Math.min(1, wf))})`; ctx.fillRect(640, 720, 700, 680); }
  }

  // wind streaks
  for (const [a, b] of [[42.35, 44.2], [49.7, 50.9]]) {
    if (t < a || t > b) continue;
    layerXf(ctx, 1.0); const R = rng(5);
    ctx.strokeStyle = 'rgba(235,245,255,0.75)'; ctx.lineCap = 'round';
    for (let i = 0; i < 16; i++) {
      const y = 980 + R() * 420, sp = 900 + R() * 600, ph = R();
      const x = 300 + ((t - a) * sp + ph * 900) % 1000;
      ctx.lineWidth = 5 + R() * 5; ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x + 80, y - 18, x + 180 + R() * 80, y + 4); ctx.stroke();
    }
  }
  // speed lines on punch-ins
  const sl = Math.max(plateau(t, 3.05, 3.7, 0.12), plateau(t, 47.2, 48.9, 0.2));
  if (sl > 0) {
    ctx.setTransform(1, 0, 0, 1, 0, 0); const R = rng(9);
    ctx.fillStyle = `rgba(255,255,255,${0.32 * sl})`;
    for (let i = 0; i < 46; i++) { const a = R() * TAU + Math.floor(t * 15) * 0.07, r0 = 520 + R() * 160; ctx.beginPath(); ctx.moveTo(540 + Math.cos(a) * r0, 1000 + Math.sin(a) * r0); ctx.lineTo(540 + Math.cos(a + 0.02) * 1500, 1000 + Math.sin(a + 0.02) * 1500); ctx.lineTo(540 + Math.cos(a - 0.02) * 1500, 1000 + Math.sin(a - 0.02) * 1500); ctx.closePath(); ctx.fill(); }
  }
  // flying sword (after the self-bonk)
  if (t >= 46.0 && t < 46.9) {
    const u = seg(t, 46.0, 46.9); const [X, Y] = w2s(CRANE_X + 500 * u, 1150 - 900 * u + 500 * u * u); const k = cam.z;
    ctx.save(); ctx.setTransform(k, 0, 0, k, X, Y); ctx.rotate(u * 14);
    ctx.shadowColor = 'rgba(12,6,30,0.35)'; ctx.shadowOffsetX = 7; ctx.shadowOffsetY = 9;
    swordShape(ctx, 'b'); ctx.shadowColor = 'transparent'; swordShape(ctx, 'f'); ctx.restore();
  }
  // poofs
  for (const [tp, x, y, s] of POOFS) if (t >= tp && t < tp + 0.6) { const [X, Y] = w2s(x, y); drawPoof(ctx, X, Y, cam.z * s, (t - tp) / 0.6); }
  // "!" marks at the bump
  if (t >= 3.0 && t < 4.4) {
    const heads = NB.map((b, i) => [b.x, b.y - 380 * b.s, i * 0.03]).concat(SB.map((b, i) => [b.x, i === 0 ? b.y - 400 : 690, 0.05 + i * 0.03]));
    for (const [x, y, d] of heads) {
      const sc = backOut(seg(t, 3.0 + d, 3.2 + d)) * (1 - easeIn(seg(t, 4.1, 4.4)));
      const [X, Y] = w2s(x, y); comic(ctx, '!', X, Y - 30 * arc01(seg(t, 3.0 + d, 3.35 + d)), 120 * cam.z * 0.8, 0.08 * Math.sin(i_hash(x)), sc, '#ff5d5d');
    }
  }
  // comic words
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  for (const [tp, text, x, y, size, col, rot] of FXT) {
    if (t < tp || t > tp + 1.0) continue;
    const sc = backOut(seg(t, tp, tp + 0.18)) * (1 - easeIn(seg(t, tp + 0.8, tp + 1.0)));
    const [X, Y] = w2s(x, y);
    if (RATE.has(text)) ratingBurst(ctx, X, Y - 20 * seg(t, tp, tp + 1), size * Math.min(1.25, cam.z), sc, t - tp, col); comic(ctx, text, X, Y - 20 * seg(t, tp, tp + 1), size * Math.min(1.25, cam.z), rot, sc, col);
  }
  foreground(ctx, t);
  if (fc && fc.near) renderCutout(ctx, drawCrane, fc.X, fc.Y, fc.k, fc);

  drawStage(ctx, t);
  // speech bubbles
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  for (const L of LINES) {
    if (t < L[0] || t > L[1]) continue;
    const who = L[2]; const P = who[0] === 'N' ? ninjaPose(+who[1], t) : samuraiPose(+who[1], t);
    if (!P) continue;
    drawBubble(ctx, L, t, w2s(P.x + 20 * (P.fx > 0 ? 1 : -1), P.y - (P.lift || 0) - 345 * P.s));
  }
  drawFightStamp(ctx, t);
  drawTitle(ctx, t);

  // paper grain + vignette
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save(); ctx.globalCompositeOperation = 'overlay'; ctx.globalAlpha = 0.22; ctx.drawImage(BG.grain, 0, 0, W, H); ctx.restore();
  ctx.drawImage(BG.vig, 0, 0);
}
function i_hash(x) { return (x * 12.9898) % 6.28; }

// sound cue list for the audio builder
function sfxEvents() {
  const ev = [];
  for (const L of LINES) {
    ev.push([L[0], L[4] === 'shout' ? 'shout' : 'blip']);
    const kind = L[2][0] === 'N' ? 'tickN' : (L[2] === 'S0' ? 'tickB' : 'tickS');
    for (let k = 0; k < L[3].length; k += 2) { const tt = L[0] + 0.12 + k / TYPE_CPS; if (tt < L[1] - 0.1 && L[3][k] !== ' ') ev.push([tt, kind]); }
  }
  for (const f of FXT) ev.push([f[0], FX_SND[f[1]] || 'pop2']);
  for (const p of POOFS) ev.push([p[0], 'poof']);
  ev.push([3.02, 'alert'], [4.05, 'paper'], [4.4, 'leaf'], [28.8, 'shing'], [29.5, 'taiko'], [51.0, 'flap'], [51.5, 'flap'], [52.0, 'flap'], [55.8, 'paper'], [29.55, 'leaf']);
  for (let k = -10; k <= 7; k++) { const tau = 0.4 * k; if (tau > -4.1 && tau < 3) ev.push([tau < 0 ? tau + 60 : tau, 'tip']); }
  return ev.sort((a, b) => a[0] - b[0]);
}

window.SCENE = { init, draw, sfxEvents, D, FPS };
