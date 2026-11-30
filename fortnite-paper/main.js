// How Fortnite Was Made — paper pop-up explainer: scene setup + timeline + render(t)
import * as THREE from 'three';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clamp, lerp, seg, ss, eio, eo, back, TAU, mulberry, track } from './lib.js';
import { cv } from './paper.js';
import * as M from './myart.js';
import { makeBook, coverCanvases, texOf, BW, BD, PG } from './book.js';
import { pages, buildSets, updatePops, wallState, RISE, FOLD, WALLPOS } from './scenes.js';
import { cutMesh, blobShadow, particles } from './cutmesh.js';
import { makePost } from './post.js';
import { VO, DUR, TURNS, T } from './story.js';
import * as HUD from './hud.js';

const W = 1920, H = 1080;
const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace;
document.getElementById('stage').appendChild(renderer.domElement);
const ov = document.getElementById('ov'), OX = ov.getContext('2d');
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(30, W / H, .004, 30);
const post = makePost(renderer, scene, cam, W, H);

// ---------- assets ----------
await Promise.all(['500 40px Fredoka', '600 40px Fredoka', '700 40px Fredoka', '40px "Lilita One"', 'italic 40px "Lilita One"', 'italic 40px "IM Fell English"', '40px "IM Fell English"'].map(f => document.fonts.load(f, 'Aa')));
const DURS = await (await fetch('voices/dur.json')).json();
const hdr = await new RGBELoader().loadAsync('assets/lythwood_lounge_2k.hdr'); hdr.mapping = THREE.EquirectangularReflectionMapping;
scene.environment = hdr; scene.background = hdr; scene.backgroundBlurriness = .25;
scene.backgroundRotation.set(0, 2.0, 0); scene.environmentRotation.set(0, 2.0, 0);
const tl = new THREE.TextureLoader();
const wt = n => { const t = tl.load(`assets/walnut_${n}.jpg`); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2.2, 1.4); t.anisotropy = 8; return t; };
const wdiff = wt('diff'); wdiff.colorSpace = THREE.SRGBColorSpace;
const desk = new THREE.Mesh(new THREE.BoxGeometry(2.6, .04, 1.7), new THREE.MeshStandardMaterial({ map: wdiff, normalMap: wt('nor'), roughnessMap: wt('rough'), color: '#c9a88a', envMapIntensity: .8 }));
desk.position.set(0, -.02, .25); desk.receiveShadow = true; scene.add(desk);
const lamp = (await new GLTFLoader().loadAsync('assets/desk_lamp_arm_01/desk_lamp_arm_01.gltf')).scene;
lamp.position.set(-.36, 0, .5); lamp.scale.setScalar(.55); lamp.rotation.y = -.76; lamp.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material.name.includes('light')) { o.material = o.material.clone(); o.material.emissive = new THREE.Color('#ffd9a0'); o.material.emissiveIntensity = 5; } } });
scene.add(lamp);
// a pencil on the desk (procedural)
{ const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(.0038, .0038, .15, 6), new THREE.MeshStandardMaterial({ color: '#e8413a', roughness: .5 }));
  const wood = new THREE.Mesh(new THREE.CylinderGeometry(.0038, .0008, .018, 6), new THREE.MeshStandardMaterial({ color: '#e8c79a', roughness: .8 })); wood.position.y = .084;
  const lead = new THREE.Mesh(new THREE.CylinderGeometry(.0008, .0001, .004, 6), new THREE.MeshStandardMaterial({ color: '#333' })); lead.position.y = .095;
  g.add(body, wood, lead); g.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = true; }); g.rotation.set(0, -.4, Math.PI / 2); g.position.set(.3, .0038, .45); scene.add(g); }

// ---------- book ----------
const cover = coverCanvases(() => {});
const book = makeBook(cover); scene.add(book.root); book.setOpen(Math.PI / 2);
const P = pages(), PT = {}; for (const k in P) PT[k] = texOf(P[k]);
const SPREAD = [0, 1, 2, 3, 4, 5].map(i => ({ sky: PT['sky' + i], ground: PT['ground' + i] }));
const { L: POPS, ex: EX } = buildSets(book);

// ---------- builders (flat cut-paper actors, canvases cached per pose) ----------
const POSECACHE = new Map();
function poseTex(p) {
  const k = JSON.stringify(p, (kk, v) => typeof v === 'number' ? Math.round(v * 8) / 8 : v);
  let t = POSECACHE.get(k); if (t) return t;
  const c = cv(M.BU_W, M.BU_H); M.drawBuilder(c.getContext('2d'), JSON.parse(k)); t = texOf(c); POSECACHE.set(k, t); return t;
}
function makeBuilder(Hm = .036) {
  const w = Hm * M.BU_W / M.BU_H, ay = 905 / M.BU_H;
  const g2 = new THREE.PlaneGeometry(w, Hm); g2.translate(0, Hm / 2 - (1 - ay) * Hm, 0);
  const mat = new THREE.MeshStandardMaterial({ alphaTest: .5, alphaToCoverage: true, roughness: .85, side: THREE.DoubleSide });
  const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, alphaTest: .5, side: THREE.DoubleSide });
  const mesh = new THREE.Mesh(g2, mat); mesh.castShadow = true; mesh.receiveShadow = true; mesh.customDepthMaterial = depth;
  const root = new THREE.Group(), body = new THREE.Group(); body.add(mesh); root.add(body);
  const shadow = blobShadow(Hm * .3, .45);
  return { root, body, shadow, pose(p) { const t = poseTex(p); if (mat.map !== t) { mat.map = t; depth.map = t; mat.needsUpdate = depth.needsUpdate = true; } } };
}
const blinkAt = (t, o = 0) => { const p = (t + o) % 3.3; return p < .12 ? Math.sin(p / .12 * Math.PI) : 0; };
// hammer swing: strike times every `per` seconds from t0
const swing = (t, t0, per) => { const u = ((t - t0) % per + per) % per / per; return u < .55 ? lerp(.5, 2.5, eo(u / .55)) : lerp(2.5, .7, ss((u - .55) / .2)) + (u > .75 ? 0 : 0); };
// cast: [suit, x, z, appear, vanish, kind]
const CAST = [
  [0, .052, .215, RISE[0] + .5, FOLD[0], 'hammer', .7],
  [0, .055, .205, RISE[1] + .5, FOLD[1], 'wave'],
  [1, -.075, .215, RISE[3] + .4, FOLD[3] + .2, 'hammer', .55],
  [0, .07, .222, RISE[3] + .55, FOLD[3] + .2, 'hammer', .6],
  [2, .15, .2, RISE[3] + .7, FOLD[3] + .2, 'cheer'],
  [3, .07, .2, RISE[4] + .4, FOLD[4], 'hammer', .38],
];
const ACTORS = CAST.map(c => { const b = makeBuilder(); book.stage.add(b.root, b.shadow); return { b, c }; });
function actorState(c, t) {
  const [suit, x, z, a, v, kind, per] = c;
  const sc = eo(seg(t, a, a + .3)) * (1 - ss(seg(t, v, v + .3)));
  const p = { suit, armL: .25, armR: .3, blink: blinkAt(t, x * 10), mouth: 'smile', eyes: 'open', hammer: kind === 'hammer' };
  let y = 0;
  if (kind === 'hammer') { p.armR = swing(t, a, per); p.armL = .5; p.mouth = 'open'; }
  if (kind === 'wave') { p.armL = 2.6 + Math.sin(t * 9) * .3; p.mouth = 'open'; p.eyes = 'happy'; }
  if (kind === 'cheer') { p.armL = p.armR = 2.5 + Math.sin(t * 8) * .25; p.mouth = 'open'; y = Math.abs(Math.sin(t * 5)) * .004; }
  // storm spread: eyes go wide when the storm drops
  if (t > 25.6 && t < 30.5 && kind !== 'cheer' && suit !== 3) p.eyes = t > 27.4 && t < 27.8 ? 'wide' : p.eyes;
  return { sc, x, z, y, p, strikes: kind === 'hammer' ? per : 0 };
}

// ---------- lights ----------
const sun = new THREE.DirectionalLight('#fff3e0', 2.4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.00008; sun.shadow.normalBias = .0003; sun.shadow.radius = 4;
Object.assign(sun.shadow.camera, { left: -.3, right: .3, top: .3, bottom: -.3, near: .1, far: 3 }); sun.position.set(-.35, .55, .75); sun.target.position.set(0, .03, .15); scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight('#cfe6ff', '#caa27a', .5); scene.add(hemi);
const lampLight = new THREE.PointLight('#ffcf94', .3, .9, 2); lampLight.position.set(-.29, .36, .44); scene.add(lampLight);

// ---------- particles: lightning flash puffs, landing puffs ----------
function spriteTex(fn, n = 64) { const c = cv(n, n), x = c.getContext('2d'); fn(x, n); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; }
const puffTex = spriteTex((x, n) => { for (let i = 0; i < 6; i++) { const a = i / 6 * TAU, g = x.createRadialGradient(n / 2 + Math.cos(a) * n * .15, n / 2 + Math.sin(a) * n * .15, 0, n / 2 + Math.cos(a) * n * .15, n / 2 + Math.sin(a) * n * .15, n * .3); g.addColorStop(0, 'rgba(255,255,255,.9)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, n, n); } }, 128);
const camQ = new THREE.Quaternion();
const PUFFS = [[T.wallUp + .3, 0, .165, 1]];
for (let s = 1; s < 6; s++) PUFFS.push([RISE[s] + .25, WALLPOS[s][0], WALLPOS[s][1], .8]);
const puffs = particles(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: puffTex, transparent: true, depthWrite: false, color: '#fffaf0' }), PUFFS.length * 7, (i, t) => {
  const P0 = PUFFS[(i / 7) | 0], j = i % 7, k = (t - P0[0]) / .55; if (k < 0 || k > 1) return null;
  const a = j / 7 * TAU, r = .02 * P0[3] * eo(k), e = new THREE.Euler().setFromQuaternion(camQ);
  return { x: P0[1] + Math.cos(a) * r, y: .003 + Math.abs(Math.sin(a)) * r * .4, z: P0[2] - .004 + Math.sin(a) * r * .3, s: .006 * P0[3] * (.6 + k) * (1 - k * k), rx: e.x, ry: e.y, rz: e.z };
});
book.stage.add(puffs);

// ---------- camera ----------
// [t, px,py,pz, tx,ty,tz, fov, aperture]; each inner list is one shot (a new list = a hard cut)
const SH = [
  [ // 1 the wall snaps up at the lens → pull back to the workshop → page turn → low push-in on the stage
    [0.0, .012, .040, .245, 0, .040, .165, 30, 2.4], [1.4, .018, .048, .29, 0, .043, .16, 30, 2.4],
    [5.4, .13, .16, .62, 0, .062, .13, 30, 2.6], [6.9, .09, .21, .68, 0, .07, .12, 30, 2.2],
    [8.3, .0, .088, .6, 0, .062, .13, 30, 2.4], [13.8, .0, .078, .42, 0, .052, .15, 30, 2.4],
    [14.6, .0, .2, .62, 0, .05, .13, 30, 2.2], [15.9, -.03, .3, .5, -.01, .015, .13, 30, 2.0],
    [21.6, .04, .27, .47, .02, .015, .13, 30, 2.0], [22.95, .04, .27, .47, .02, .015, .13, 30, 2.0],
  ],
  [ // 2 eye-level lateral track along the storm fort
    [23.0, -.14, .05, .42, -.07, .075, .15, 30, 2.8], [29.95, .1, .055, .42, .08, .075, .15, 30, 2.8],
  ],
  [ // 3 locked wide: the hesitation, the page turn
    [30.0, 0, .15, .66, 0, .06, .12, 30, 3], [34.05, 0, .15, .66, 0, .06, .12, 30, 3],
  ],
  [ // 4 locked on the pull-tab calendar, then a push-in, then up to top-down for the island
    [34.1, -.03, .085, .37, -.03, .07, .13, 30, 2.6], [39.9, -.03, .082, .35, -.03, .07, .13, 30, 2.6],
    [40.5, -.03, .078, .30, -.03, .068, .13, 30, 2.6], [41.9, -.03, .078, .30, -.03, .068, .13, 30, 2.6],
    [43.4, 0, .56, .31, 0, 0, .15, 30, 1.8], [44.6, 0, .54, .32, 0, 0, .15, 30, 1.8],
    [47.6, .0, .22, .5, 0, .03, .15, 30, 2.0], [49.6, .02, .055, .44, 0, .05, .15, 30, 2.6],
    [53.55, .26, .48, 1.02, 0, .04, .12, 32, 3.6],
  ],
  [ // 5 the end: eye level, everything folds, push in on the one wall left
    [53.6, 0, .05, .48, 0, .045, .17, 30, 2.6], [56.0, 0, .046, .38, 0, .042, .19, 30, 2.5], [61.0, 0, .042, .30, 0, .04, .19, 30, 2.4],
  ],
];
const SHOTS = SH.map(keys => ({ t0: keys[0][0], f: track(keys.map(k => [k[0], k.slice(1)])) }));
function camAt(t) { let s = SHOTS[0]; for (const S of SHOTS) if (t >= S.t0) s = S; const v = s.f(t); return { pos: new THREE.Vector3(v[0], v[1], v[2]), tgt: new THREE.Vector3(v[3], v[4], v[5]), fov: v[6], aper: v[7] }; }

// ---------- lights per spread ----------
function spreadAt(t) { let s = 0; for (let i = 0; i < TURNS.length; i++) if (t >= TURNS[i][0] + .45) s = i + 1; return s; }
const LIGHT = [ // sun intensity, colour, hemi, env
  [2.4, '#fff1dc', .5, .45], [1.6, '#ffe2b0', .3, .3], [2.2, '#eef4ff', .55, .45], [1.3, '#c9b8ff', .35, .3], [2.3, '#fff6e6', .55, .45], [2.8, '#fff8ec', .6, .5]];
const FLASH = [25.0, 27.5, 29.2];
function lightsAt(t) {
  const s = spreadAt(t), n = Math.min(5, s + 1), a = LIGHT[s];
  let I = a[0], col = new THREE.Color(a[1]), hm = a[2], env = a[3];
  for (const f of FLASH) { const k = seg(t, f, f + .08) * (1 - seg(t, f + .1, f + .45)); I += k * 4; }
  if (t > T.silence[0] && t < 34.1) { I *= .8; }
  return { I, col, hm, env };
}

// ---------- sound events (for mix.py) ----------
const EV = [];
EV.push({ t: T.wallUp, type: 'snap', big: 1 });
for (let s = 1; s < 6; s++) EV.push({ t: RISE[s] + .05, type: 'snap', big: .7 });
for (const r of POPS) { const t0 = (r.t0 ?? (RISE[r.spread] + r.d)); EV.push({ t: t0 + .12, type: 'pop' }); const tf = r.tf ?? (FOLD[r.spread] + (.3 - r.g.position.z) * .5); if (r.spread === 5 || r.tf) EV.push({ t: tf + .3, type: 'fold' }); }
for (const [a, b] of TURNS) EV.push({ t: a + .3, type: 'page', d: b - a });
for (const A of ACTORS) { const [suit, x, z, a, v, kind, per] = A.c; EV.push({ t: a, type: 'pop', small: 1 }); if (kind === 'hammer') for (let t = a + per * .55; t < v; t += per) EV.push({ t, type: 'tap', pan: x * 4 }); }
EV.push({ t: T.title[0] + .35, type: 'tink' }, { t: T.title[0] + .55, type: 'tink' }, { t: T.title[1], type: 'string' });
EV.push({ t: 9.0, type: 'click' }, { t: T.engine, type: 'whir', d: 3 });
for (const b of EX.balls) EV.push({ t: b.t0, type: 'roll', d: .9 });
EV.push({ t: 23.4, type: 'rumble', d: 2.2 }); for (const f of FLASH) EV.push({ t: f, type: 'thunder' });
T.flips.forEach(f => EV.push({ t: f, type: 'flap' })); EV.push({ t: 34.6, type: 'slide' }); EV.push({ t: T.months, type: 'rating' });
EV.push({ t: T.bus - .2, type: 'creak', d: 4 });
for (const c of EX.chutes) EV.push({ t: c.t0 + 2.2, type: 'drop', pan: c.x * 4 });
EV.push({ t: 54.0, type: 'whoosh' });
EV.sort((a, b) => a.t - b.t);
window.EV = EV; window.DUR = DUR;

// ---------- render ----------
const tmpV = new THREE.Vector3();
function toScreen(v) { const p = v.clone().project(cam); return [(p.x * .5 + .5) * W, (-p.y * .5 + .5) * H]; }
let monthsAnchor = null;

window.render = function (t) {
  // page / spread
  const s = spreadAt(t);
  let turning = -1; for (let i = 0; i < TURNS.length; i++) if (t >= TURNS[i][0] + .45 && t < TURNS[i][1] - .1) turning = i;
  book.groundMat.map = SPREAD[s].ground; book.backMat.map = SPREAD[turning >= 0 ? turning : s].sky; book.groundMat.needsUpdate = book.backMat.needsUpdate = true;
  if (turning >= 0) {
    const a = TURNS[turning][0] + .45, b = TURNS[turning][1] - .1;
    book.leafFront.material.map = book.leafFront.material.emissiveMap = SPREAD[turning].ground;
    book.leafBack.material.map = book.leafBack.material.emissiveMap = SPREAD[turning + 1].sky;
    book.leafFront.material.needsUpdate = book.leafBack.material.needsUpdate = true;
    book.setLeaf(eio(seg(t, a, b)));
  } else book.setLeaf(0);
  updatePops(POPS, t);
  // hero wall
  const [wk, ws] = wallState(t); EX.wall.visible = wk > .002; EX.wall.rotation.x = (Math.PI / 2) * (1 - wk); EX.wall.position.set(WALLPOS[ws][0], 0, WALLPOS[ws][1]);
  // workshop notes + title sign
  EX.notes.forEach((n, i) => { const t0 = RISE[0] + .4 + n.d, k = back(seg(t, t0, t0 + .35), 2) * (1 - ss(seg(t, FOLD[0] - .3, FOLD[0]))); n.g.visible = k > .01; n.g.scale.setScalar(Math.max(k, .001)); n.g.rotation.z = Math.sin(t * 1.3 + i) * .02; });
  { const [a, b] = T.title, u = Math.max(0, t - a), k = t < b ? (t > a ? 1 - Math.exp(-5 * u) * Math.cos(9 * u) : 0) : 1 - ei2(seg(t, b, b + .7));
    EX.title.visible = t > a && t < b + .8; EX.title.position.y = lerp(.42, .142, k); EX.title.rotation.z = t > a ? Math.sin((t - a) * 3.1) * .05 * Math.exp(-(t - a) * .7) : 0; }
  // stage spotlight
  EX.beam.visible = s === 1 || (turning === 0); EX.beam.material.opacity = .16 * seg(t, 9.0, 9.08) * (1 - seg(t, FOLD[1] - .2, FOLD[1] + .2));
  // rebuilding: gear spins, balls roll in
  EX.gear.m.rotation.z = -t * 1.6;
  for (const b of EX.balls) { const k = eo(seg(t, b.t0, b.t0 + .9)) * (1 - ss(seg(t, FOLD[2] + .2, FOLD[2] + .5))); b.g.visible = t > b.t0 && t < FOLD[2] + .5; const x = lerp(.3, b.x1, k); b.g.position.set(x, 0, .235); b.m.rotation.z = (.3 - x) / b.r; b.g.scale.setScalar(Math.max(.001, 1 - ss(seg(t, FOLD[2] + .2, FOLD[2] + .5)))); }
  // storm clouds drop on strings
  for (const c of EX.storm) { const t0 = 23.3 + c.d, k = t > t0 ? 1 - Math.exp(-4 * (t - t0)) * Math.cos(7 * (t - t0)) : 0, up = ss(seg(t, FOLD[3], FOLD[3] + .6)); c.g.visible = t > t0 && t < FOLD[3] + .7; c.g.position.y = lerp(.5, c.y, k) + up * .3 + Math.sin(t * .9 + c.d * 5) * .003; c.g.rotation.z = Math.sin(t * 1.1 + c.d) * .03; }
  // calendar flips (each card swings up over the top)
  const calVis = t > RISE[4] + .1 && t < FOLD[4] + .3;
  EX.cal.visible = calVis; EX.cal.scale.setScalar(Math.max(.001, back(seg(t, RISE[4] + .1, RISE[4] + .6), 1.6) * (1 - ss(seg(t, FOLD[4], FOLD[4] + .3)))));
  EX.cards.forEach((g, i) => { const f = i < 8 ? T.flips[i] : 1e9; g.rotation.x = -Math.PI * .97 * eio(seg(t, f - .12, f + .16)); g.position.z = (8 - i) * .0012 - (t > f ? (i + 1) * .0004 + .012 : 0); });
  // island: bus on strings, parachutists, storm ring
  { const k = seg(t, T.bus, T.bus + 5.2); EX.bus.visible = t > T.bus && t < T.bus + 5.3; EX.bus.position.set(lerp(-.34, .34, k), .1 + Math.sin(t * 2.2) * .004, .15); EX.bus.rotation.z = Math.sin(t * 1.7) * .05; }
  for (const c of EX.chutes) { const k = seg(t, c.t0, c.t0 + 2.2), fold = ss(seg(t, T.ending + .3, T.ending + .7)); c.g.visible = t > c.t0 && fold < 1; c.g.position.set(lerp(c.x0, c.x, eo(k)) + Math.sin(t * 2 + c.ph) * .004 * (1 - k), lerp(.2, 0, k), c.z); c.g.rotation.z = Math.sin(t * 2.4 + c.ph) * .15 * (1 - k); c.g.scale.setScalar(Math.max(.001, 1 - fold)); }
  { const a = seg(t, 46.0, 46.8) * (1 - ss(seg(t, T.ending, T.ending + .6))); EX.ring.set(lerp(.24, .1, ss(seg(t, 46.5, 52.5))), a * (s === 5 ? 1 : 0)); }
  // builders
  for (const A of ACTORS) {
    const st = actorState(A.c, t), vis = st.sc > .01; A.b.root.visible = A.b.shadow.visible = vis; if (!vis) continue;
    A.b.pose(st.p); A.b.root.position.set(st.x, st.y, st.z); A.b.body.scale.set(st.sc, st.sc, st.sc);
    A.b.shadow.position.set(st.x, .0004, st.z); A.b.shadow.scale.setScalar(st.sc);
  }
  // lights
  const Lt = lightsAt(t); sun.intensity = Lt.I; sun.color.copy(Lt.col); hemi.intensity = Lt.hm; scene.environmentIntensity = Lt.env; scene.backgroundIntensity = .55 + Lt.env * .4;
  // camera
  const C = camAt(t); cam.position.copy(C.pos); cam.fov = C.fov; cam.lookAt(C.tgt); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); camQ.copy(cam.quaternion);
  post.dof.focus = C.pos.distanceTo(C.tgt); post.dof.aper = C.aper; post.dof.maxCoc = 14;
  post.vig.uniforms.fade.value = 1; post.vig.uniforms.warm.value = .12; post.bloom.strength = .2;
  puffs.userData.update(t);
  scene.updateMatrixWorld(true);
  post.composer.render();
  // overlay
  OX.clearRect(0, 0, W, H);
  monthsAnchor = (t > T.months - .1 && t < T.months + 3) ? toScreen(tmpV.set(-.03, .1 + PG, .13)) : null;
  if (monthsAnchor) monthsAnchor = [monthsAnchor[0] + 120, Math.max(200, monthsAnchor[1] - 260)];
  HUD.drawAction(OX, t, monthsAnchor);
  HUD.drawSubs(OX, t, DURS);
  if (t < .5 || t > DUR - 1.2) { OX.fillStyle = `rgba(0,0,0,${1 - seg(t, 0, .5) * (1 - seg(t, DUR - 1.2, DUR))})`; OX.fillRect(0, 0, W, H); }
};
function ei2(x) { return x * x * x; }

// texts on screen for the reading-time check (subtitles are checked from the .srt)
window.TEXTS = t => {
  const out = [];
  if (t > T.title[0] + .6 && t < T.title[1]) out.push({ id: 'title', text: 'How Fortnite Was Made', x0: 560, y0: 200, x1: 1360, y1: 560 });
  if (t > T.months + .3 && t < T.months + 2.6 && monthsAnchor) out.push(HUD.actionBox(t, monthsAnchor));
  return out;
};
window.DBG = { book, cam, EX };
window.render(0);
window.READY = true;
