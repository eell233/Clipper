import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { W, H, DATA, clamp, lerp, prog, easeIO, easeOut, back, io, pop, line, word, lineAt, rr, at, groups, captions } from '../../lib/kit.js';
const F = (w, s) => `${w} ${s}px Inter`;
let gs, R, scene, cam, plug, key, keyMatR, keyMatW, keyW, housing, door, shear, body, stacks = [], cx = 0;
// Units: plug radius 1, axis = x. Shear line is the plug surface y = +1 above each pin hole.
const N = 5, X0 = -1.9, DX = .95, REST = -.62;                 // REST: where a key pin's tip sits with no key
const CUTS = [.52, .16, .68, .3, .44];                          // how far the right key lifts each pin
const WRONG = [.86, .16, .3, .62, .12];
const KP = CUTS.map(c => 1 - (REST + c));                       // key-pin length: exactly reaches the shear line when lifted by its cut
const mat = (color, m = .9, r = .3, o = {}) => new THREE.MeshStandardMaterial({ color, metalness: m, roughness: r, ...o });

function add(p, geo, m, x = 0, y = 0, z = 0) { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; p.add(o); return o; }
// box with a rounded cylinder channel cut away: extruded half-housing seen from the front (cut face at z=0)
function keyShape(cuts) {
  const s = new THREE.Shape(), top = i => REST + cuts[i]; const x = i => X0 + i * DX;
  s.moveTo(-3.15, -.78); s.lineTo(-2.75, -.42);                 // tip ramp (left = deep end)
  for (let i = 0; i < N; i++) { const v = top(i); s.lineTo(x(i) - .17, v); s.lineTo(x(i) + .17, v); if (i < N - 1) { const m = Math.min(.36, Math.max(v, top(i + 1)) + .16); s.lineTo(x(i) + DX / 2, m); } }
  s.lineTo(2.35, .2); s.lineTo(3.3, .2); s.lineTo(3.3, -.95); s.lineTo(-3.0, -.95); s.closePath(); return s;
}
// blade surface height at local x, used so pins ride the real profile while the key slides
function profile(cuts, x) {
  const p = [[-3.15, -.78], [-2.75, -.42]]; for (let i = 0; i < N; i++) { const v = REST + cuts[i], xi = X0 + i * DX; p.push([xi - .17, v], [xi + .17, v]); if (i < N - 1) p.push([xi + DX / 2, Math.min(.36, Math.max(v, REST + cuts[i + 1]) + .16)]); } p.push([2.35, .2], [3.3, .2]);
  if (x < p[0][0]) return REST; for (let i = 1; i < p.length; i++) if (x <= p[i][0]) return Math.max(REST, lerp(p[i - 1][1], p[i][1], (x - p[i - 1][0]) / (p[i][0] - p[i - 1][0]))); return .2;
}
function makeKey(cuts, col) {
  const g = new THREE.Group(), m = mat(col, .95, .24), e = { depth: .2, bevelEnabled: true, bevelSize: .015, bevelThickness: .02, bevelSegments: 2 };
  add(g, new THREE.ExtrudeGeometry(keyShape(cuts), e), m, 0, 0, -.1);
  const b = new THREE.Shape(); b.absellipse(0, 0, 1.25, 1.2, 0, Math.PI * 2); const h = new THREE.Path(); h.absellipse(.55, 0, .32, .32, 0, Math.PI * 2, true); b.holes.push(h);
  add(g, new THREE.ExtrudeGeometry(b, { depth: .24, bevelEnabled: true, bevelSize: .06, bevelThickness: .05, bevelSegments: 4, curveSegments: 48 }), m, 4.35, -.38, -.12); return g;
}
function halfPlug(m) {                                          // plug with its front half removed so the cut face shows
  const g = new THREE.CylinderGeometry(1, 1, 5.5, 72, 1, false, Math.PI / 2, Math.PI); const o = new THREE.Mesh(g, m); o.rotation.z = Math.PI / 2; return o;
}
export default {
  setup({ ctx }) {
    gs = groups(ctx, F(900, 78), 880, 4);
    R = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); R.setSize(W, H); R.toneMapping = THREE.ACESFilmicToneMapping; R.toneMappingExposure = .95; R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFShadowMap;
    scene = new THREE.Scene(); const pm = new THREE.PMREMGenerator(R); scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .42;
    cam = new THREE.PerspectiveCamera(32, W / H, .1, 200);
    const L = new THREE.DirectionalLight('#fff1d6', 2.6); L.position.set(-5, 9, 10); L.castShadow = true; L.shadow.mapSize.set(2048, 2048); Object.assign(L.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8 }); L.shadow.bias = -.0006; L.shadow.normalBias = .03; scene.add(L);
    const L2 = new THREE.PointLight('#ff9a52', 60); L2.position.set(7, -3, 5); scene.add(L2); const L3 = new THREE.PointLight('#43d6ff', 60); L3.position.set(-7, 4, 4); scene.add(L3);
    // housing: back wall plus top block pieces between pin shafts, all cut at z = 0
    const steel = mat('#5d6e80', .8, .42), dark = mat('#28343d', .6, .6), brass = mat('#e0a63a', .95, .26), brassD = mat('#7c571b', .8, .5);
    housing = new THREE.Group(); scene.add(housing);
    add(housing, new THREE.BoxGeometry(6, 5.6, .5), dark, 0, 1.15, -1.45);
    const w = .46; let e = -3; const xs = [...Array(N)].map((_, i) => X0 + i * DX);
    for (const x of [...xs, null]) { const r = x === null ? 3 : x - w / 2; add(housing, new THREE.BoxGeometry(r - e, 2.55, 1.2), steel, (r + e) / 2, 2.325, -.6); if (x !== null) { add(housing, new THREE.BoxGeometry(w, 2.55, .5), dark, x, 2.325, -.95); e = x + w / 2; } }
    add(housing, new THREE.BoxGeometry(6, .4, 1.2), steel, 0, 3.8, -.6); add(housing, new THREE.BoxGeometry(6, .6, 1.2), steel, 0, -1.35, -.6);
    // plug (rotates as one with the key and key pins)
    plug = new THREE.Group(); scene.add(plug); body = new THREE.Group(); plug.add(body);
    let a = -2.95; for (const x of [...xs, null]) { const r = x === null ? 2.95 : x - w / 2; add(body, new THREE.BoxGeometry(r - a, .62, .12), brass, (r + a) / 2, .67, -.07); if (x !== null) a = x + w / 2; }
    add(body, new THREE.BoxGeometry(5.9, .06, .12), brass, 0, -.97, -.07); 
    const half = new THREE.CylinderGeometry(.985, .985, 5.9, 72, 1, true, Math.PI, Math.PI), hm = new THREE.Mesh(half, new THREE.MeshStandardMaterial({ color: '#e0a63a', metalness: .95, roughness: .28, side: THREE.DoubleSide })); hm.rotation.z = Math.PI / 2; body.add(hm); hm.receiveShadow = true;
    add(body, new THREE.BoxGeometry(5.9, 1.34, .05), brassD, 0, -.3, -.3);
    const face = new THREE.Mesh(new THREE.CylinderGeometry(1.12, 1.12, .18, 64), brass);
    // stacks
    const kpM = mat('#ff6a0a', .25, .35), dpM = mat('#0aa5e8', .25, .35), spM = mat('#e9eef2', .95, .22);
    for (let i = 0; i < N; i++) {
      const kp = new THREE.Group(), L = KP[i], r = .19; add(kp, new THREE.CylinderGeometry(r, r, L - .16, 32), kpM, 0, .16 + (L - .16) / 2, 0); add(kp, new THREE.CylinderGeometry(r, .07, .16, 32), kpM, 0, .08, 0); kp.position.set(xs[i], REST, .02); plug.add(kp);
      const dp = add(scene, new THREE.CylinderGeometry(r, r, .78, 32), dpM, xs[i], 0, .02);
      const pts = []; for (let k = 0; k <= 160; k++) { const u = k / 160; pts.push(new THREE.Vector3(Math.cos(u * Math.PI * 14) * .15, u, Math.sin(u * Math.PI * 14) * .15)); }
      const sp = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 240, .028, 8), spM); sp.position.set(xs[i], 0, .02); sp.castShadow = true; scene.add(sp); stacks.push({ kp, dp, sp, x: xs[i] });
    }
    key = makeKey(CUTS, '#f3c14b'); plug.add(key); keyW = makeKey(WRONG, '#b9c3cc'); plug.add(keyW);
    shear = new THREE.Mesh(new THREE.BoxGeometry(6.3, .035, .03), new THREE.MeshBasicMaterial({ color: '#7dff9b', transparent: true })); shear.position.set(0, 1.0, .3); scene.add(shear);
    // front door for the opening shot: lock face with keyway, seen before we cut inside
    door = new THREE.Group(); scene.add(door); add(door, new THREE.BoxGeometry(40, 60, .6), mat('#1f7a6d', .05, .55), 0, 0, -.6);
    for (const [y, h] of [[13, 15], [-13, 15]]) { add(door, new THREE.BoxGeometry(12, h, .25), mat('#186357', .05, .55), 0, y, -.3); add(door, new THREE.BoxGeometry(10.6, h - 1.4, .3), mat('#23897b', .05, .5), 0, y, -.22); }
    add(door, new THREE.CylinderGeometry(1.5, 1.6, .5, 48), mat('#d9a441', .95, .25), 0, -7.2, 0).rotation.x = Math.PI / 2; const lev = add(door, new THREE.CapsuleGeometry(.5, 5.2, 8, 24), mat('#d9a441', .95, .22), -2.6, -7.2, 1.2); lev.rotation.z = Math.PI / 2; add(door, new THREE.CylinderGeometry(.5, .5, 1.3, 24), mat('#d9a441', .95, .25), 0, -7.2, .6).rotation.x = Math.PI / 2;
    const rot = (o) => { o.rotation.x = Math.PI / 2; return o; }; rot(add(door, new THREE.CylinderGeometry(2.3, 2.45, .5, 72), mat('#d9a441', .95, .25), 0, 0, 0)); rot(add(door, new THREE.CylinderGeometry(1.25, 1.25, .3, 64), mat('#f1c766', .95, .2), 0, 0, .25)); add(door, new THREE.BoxGeometry(.24, 1.45, .06), new THREE.MeshBasicMaterial({ color: '#0a0a0c' }), 0, 0, .42); add(door, new THREE.BoxGeometry(.13, .5, .07), mat('#f1c766', .9, .3), .08, .2, .42);
  },
  draw(c, t) {
    const S = i => line(i).start - .08, k = lineAt(t);
    const cut = S(1), inDoor = t < cut; door.visible = inDoor; housing.visible = plug.visible = !inDoor; for (const s of stacks) { s.dp.visible = s.sp.visible = !inDoor; }
    // key positions: 0 = fully in, + = pulled out to the right
    const wi = io(t, S(3) + .15, word(3, 3) + .1), wo = io(t, line(4).end - .02, S(5) + .25), ri = io(t, S(5) + .1, word(5, 7));
    const xw = lerp(9, 0, wi) + 9 * wo, xr = lerp(9, 0, ri); keyW.position.x = xw; key.position.x = xr; keyW.visible = xw < 8.9 && k >= 3 && k <= 5; key.visible = xr < 8.9 && k >= 5;
    const fin = k === 8; for (const o of [housing, ...stacks.flatMap(s => [s.dp, s.sp, s.kp]), body]) if (fin) o.visible = false; else if (!inDoor) o.visible = true;
    const turn = fin ? 0 : io(t, word(7, 8), word(7, 8) + .75), jig = k === 4 ? Math.sin((t - S(4)) * 34) * .035 * (1 - prog(t, S(4) + .5, S(4) + .9)) : 0; plug.rotation.x = turn * Math.PI / 2 * .98 + jig + (fin ? Math.sin((t - S(8)) * 1.3) * .2 + .42 : 0);
    stacks.forEach((s, i) => {
      let tip = REST; if (keyW.visible) tip = Math.max(tip, profile(WRONG, s.x - xw)); if (key.visible) tip = Math.max(tip, profile(CUTS, s.x - xr));
      s.kp.position.y = tip; const db = turn > 0 ? 1 : tip + KP[i]; s.dp.position.y = db + .39; const st = db + .78; s.sp.position.y = st; s.sp.scale.y = 3.6 - st;
      const show = k === 1 ? pop(t, word(1, 2) + i * .12, .4) : 1; s.kp.scale.setScalar(Math.max(.001, show)); s.dp.scale.setScalar(Math.max(.001, show));
      const off = Math.abs(db - 1) > .03, bad = (k === 2 && t > word(2, 1)) || (k === 3 && wi >= 1) || k === 4;
      const f = bad && off ? .35 + .35 * Math.sin(t * 12) : 0; for (const m of [s.dp]) { m.material = m.userData.m || (m.userData.m = m.material.clone()); m.material.color.set('#0aa5e8').lerp(new THREE.Color('#ff1414'), f > 0 ? .55 + f * .6 : 0); }
    });
    shear.visible = !inDoor && t > word(6, 1) && k <= 7 || (k === 2 && t > word(2, 2)); shear.material.color.set(k === 2 ? '#ff5a4d' : '#7dff9b'); shear.material.opacity = k === 2 ? prog(t, word(2, 2), word(2, 2) + .3) : prog(t, word(6, 1), word(6, 1) + .25) * (1 - turn); shear.scale.x = k === 2 ? 1 : easeOut(prog(t, word(6, 1), word(6, 3) + .3));
    // camera
    let p, q; const T = (a, b, u) => a.map((v, i) => lerp(v, b[i], u));
    if (inDoor) { const u = easeIO(prog(t, 0, cut + .1)); p = T([8, 2, 27], [0, 0, 4.2], u); q = T([-.4, -2.6, 0], [0, .05, 0], u); }
    else {
      const base = [[1.4, 1.9, 21], [0, .5, 0]], close = [[-1.2, 1.7, 19.6], [0, .5, 0]], wide = [[2.4, 2, 25.5], [1.15, .3, 0]], side = [[7.5, 4.2, 22], [.9, .4, 0]];
      const seq = [[S(1), base], [S(1) + .01, base], [S(2) + .1, close], [S(3) + .1, wide], [S(4), close], [S(5) + .1, wide], [S(6) + .1, close], [S(7) + .2, wide], [word(7, 5), side], [S(8) + .1, [[3.2, 1.2, 25.5], [1.22, -.6, 0]]]];
      p = base[0]; q = base[1]; for (const [ts, v] of seq) { const u = io(t, ts, ts + .85); p = T(p, v[0], u); q = T(q, v[1], u); } const z = 1.35 - .35 * easeOut(prog(t, S(1), S(1) + 1.1)); p = [p[0] + Math.sin(t * .6) * .35, p[1], p[2] * z];
    }
    cam.position.set(...p); cam.lookAt(...q); cam.updateMatrixWorld(); R.render(scene, cam); { const g = c.createRadialGradient(W / 2, 800, 80, W / 2, 900, 1250); g.addColorStop(0, '#1f6f78'); g.addColorStop(.55, '#103f4a'); g.addColorStop(1, '#061a22'); c.fillStyle = g; c.fillRect(0, 0, W, H); c.strokeStyle = 'rgba(160,235,240,.10)'; c.lineWidth = 2; c.beginPath(); const o = (t * 14) % 90; for (let x = -90 + o; x < W; x += 90) { c.moveTo(x, 0); c.lineTo(x, H); } for (let y = -90 + o; y < H; y += 90) { c.moveTo(0, y); c.lineTo(W, y); } c.stroke(); } c.drawImage(R.domElement, 0, 0, W, H);
    const v = (x, y, z = .2) => { const u = new THREE.Vector3(x, y, z).project(cam); return [(u.x + 1) / 2 * W, (1 - u.y) / 2 * H]; };
    const chip = (txt, x, y, col, kk, s = 62) => { if (kk <= 0) return; at(c, x, y, kk, 0, c => { c.font = F(900, s); const w = c.measureText(txt).width + 64; c.fillStyle = 'rgba(6,20,26,.86)'; rr(c, -w / 2, -s * .86, w, s * 1.5, 26); c.fill(); c.fillStyle = col; c.textAlign = 'center'; c.fillText(txt, 0, s * .22); }); };
    if (k === 1) { const f = pop(t, word(1, 8)); const [ax, ay] = v(X0 - .1, 1.6), [bx, by] = v(X0 - .1, 0); chip('SPRING', W / 2, 330, '#e9eef2', pop(t, word(1, 11)), 62); chip('TOP PIN', 290, 1330, '#5fd6fa', f, 58); chip('BOTTOM PIN', 740, 1330, '#ffa14f', f, 58); }
    if (k === 2) chip('STUCK', W / 2, 330, '#ff7a6b', pop(t, word(2, 7)));
    if (k === 3) { stacks.forEach((s, i) => { const d = WRONG[i] - CUTS[i]; if (Math.abs(d) < .03) return; const hi = d > 0, kk = pop(t, word(3, hi ? 6 : 10) + i * .04); const [x, y] = v(s.x, 4.35); chip(hi ? '↑' : '↓', x, y, hi ? '#ff7a6b' : '#ffd257', kk, 46); }); }
    if (k === 4) chip('LOCKED', W / 2, 330, '#ff7a6b', pop(t, word(4, 1)), 84);
    if (k === 6) chip('SHEAR LINE', W / 2, 330, '#7dff9b', pop(t, word(6, 7)), 76);
    if (k === 7) chip('OPEN', W / 2, 330, '#7dff9b', pop(t, word(7, 8) + .15), 90);
    if (fin) CUTS.forEach((cut, i) => { const u = pop(t, word(8, 2) + i * .13), [x, y] = v(X0 + i * DX, REST + cut + 1.15, 0), kk = pop(t, word(8, 9) + i * .1, .25), hot = t > word(8, 9) + i * .1; if (u > 0) { const [, y2] = v(X0 + i * DX, REST + cut + .1, 0); c.strokeStyle = hot ? '#ffd257' : '#9fe9f0'; c.lineWidth = 6; c.beginPath(); c.moveTo(x, 700); c.lineTo(x, lerp(700, y2, clamp(u))); c.stroke(); at(c, x, 640, u * (hot ? .85 + .15 * kk : 1), 0, c => { c.fillStyle = hot ? '#ffd257' : 'rgba(6,20,26,.9)'; rr(c, -52, -70, 104, 140, 22); c.fill(); c.fillStyle = hot ? '#1a1405' : '#9fe9f0'; c.textAlign = 'center'; c.font = F(900, 88); c.fillText(1 + Math.round((.7 - cut) * 10), 0, 31); }); } });
    const d = t - cut; if (d > -.12 && d < .2) { c.globalAlpha = d < 0 ? 1 + d / .12 : 1 - d / .2; c.fillStyle = '#0a0a0c'; c.fillRect(0, 0, W, H); c.globalAlpha = 1; }
    captions(c, t, gs, { font: F(900, 78), size: 78, y: 1500, color: '#fff', active: '#ffc93c', stroke: '#06141a', strokeW: 20 });
  },
};
