// Map toolkit: real borders (Natural Earth, public domain), camera moves and small paper-style parts.
// Use what helps the story. A new video should still look and move differently from the recent ones.
import { geoMercator, geoOrthographic, geoPath, geoGraticule10, geoCentroid, geoInterpolate } from 'd3-geo';
import { feature, mesh } from 'topojson-client';
import coarse from 'world-atlas/countries-110m.json';
import mid from 'world-atlas/countries-50m.json';
import fine from 'world-atlas/countries-10m.json';
import { W, H, clamp, lerp, easeOut, easeIO, rng, rr, at } from './kit.js';
export { geoPath, geoCentroid, geoInterpolate, geoGraticule10, feature, mesh, coarse, mid, fine };

export const LOOKS = {   // colour worlds; make new ones freely
  paper: { sea: '#8fc4c6', land: '#e6d5ae', edge: '#a98f63', ink: '#33261b', card: '#efe3c8', hot: ['#e0472f', '#2f62c4', '#2f7d4f', '#e39a24'], grain: 1 },
  night: { sea: '#0d1b3d', land: '#24366b', edge: '#5e7bc4', ink: '#f3f6ff', card: '#142450', hot: ['#ffcf3f', '#ff6a5c', '#4fe0c0', '#b98bff'], grain: .4 },
  ice: { sea: '#cfe6f2', land: '#ffffff', edge: '#8fb4c9', ink: '#17324a', card: '#ffffff', hot: ['#e4572e', '#1f77b4', '#7a4fd0', '#14a38b'], grain: .6 },
  jungle: { sea: '#2b7a78', land: '#a7c957', edge: '#386641', ink: '#132a13', card: '#f2e8cf', hot: ['#bc4749', '#f4a259', '#3d5a80', '#ffd166'], grain: .9 },
  desert: { sea: '#3aa6b9', land: '#f2c57c', edge: '#b5651d', ink: '#3d1f0d', card: '#fff3dc', hot: ['#c8553d', '#2a6f97', '#6a994e', '#7b2d8b'], grain: 1 },
  blueprint: { sea: '#12406b', land: '#1b5a94', edge: '#bfe3ff', ink: '#ffffff', card: '#0b2c4c', hot: ['#ffd23f', '#ff7a59', '#7dffb3', '#ffffff'], grain: .3 },
};
export const countries = (res = mid) => feature(res, res.objects.countries).features;
export const country = (name, res = mid) => { const f = countries(res).find(f => f.properties.name === name); if (!f) throw Error('No country called ' + name); return f; };

// Flat map view. cam = { lon, lat, zoom } where zoom 1 shows the whole world's width. cy = where the centre sits on screen.
export const view = (cam, cy = 860) => geoMercator().center([cam.lon, cam.lat]).scale(W / 2 / Math.PI * cam.zoom).translate([W / 2, cy]).clipExtent([[-80, -80], [W + 80, H + 80]]);
export const globe = (lon, lat, r = 470, cy = 860, tilt = 0) => geoOrthographic().rotate([-lon, -lat, tilt]).scale(r).translate([W / 2, cy]).clipAngle(90);
// Camera between two views: zooms evenly and pulls back on long trips
export function fly(a, b, p, hop = 0) { const e = easeIO(clamp(p)), z = Math.exp(lerp(Math.log(a.zoom), Math.log(b.zoom), e) - hop * Math.sin(Math.PI * e)), q = a.zoom === b.zoom ? e : (1 / z - 1 / a.zoom) / (1 / b.zoom - 1 / a.zoom), u = hop ? e : clamp(q); return { lon: lerp(a.lon, b.lon, u), lat: lerp(a.lat, b.lat, u), zoom: z }; }

// fills = { 'Country name': colour }; feats defaults to a detail level that suits the zoom
const cache = new Map(); const get = r => cache.get(r) || cache.set(r, countries(r)).get(r);
export function drawMap(c, pr, L, { fills = {}, zoom = 4, border = 1, grid = true, shadow = true, feats, sphere = false, borders = true } = {}) {
  const set = feats || get(zoom < 3 ? coarse : zoom < 22 ? mid : fine), path = geoPath(pr, c);
  if (sphere) { c.fillStyle = L.sea; c.beginPath(); path({ type: 'Sphere' }); c.fill(); } else { c.fillStyle = L.sea; c.fillRect(0, 0, W, H); }
  if (grid) { c.strokeStyle = L.edge + '44'; c.lineWidth = 2; c.beginPath(); path(geoGraticule10()); c.stroke(); }
  c.save(); if (shadow) { c.shadowColor = '#00000066'; c.shadowBlur = 22; c.shadowOffsetY = 10; } c.fillStyle = L.land; c.beginPath(); for (const f of set) path(f); c.fill(); c.restore();
  if (!borders) { c.lineJoin = 'round'; c.strokeStyle = L.land; c.lineWidth = 3; c.beginPath(); for (const f of set) path(f); c.stroke(); return; }      // for history: no modern borders
  c.lineJoin = 'round'; for (const f of set) { const col = fills[f.properties.name]; c.beginPath(); path(f); if (col) { c.fillStyle = col; c.fill(); } c.strokeStyle = col ? '#ffffffcc' : L.edge; c.lineWidth = (col ? 4 : 2) * border; c.stroke(); }
}
// Route between lon/lat points, drawn up to p (0..1); returns the tip in screen space
export function route(c, pr, pts, p, color, w = 10, dash) {
  const full = []; for (let i = 1; i < pts.length; i++) { const f = geoInterpolate(pts[i - 1], pts[i]); for (let k = 0; k < 40; k++) full.push(f(k / 40)); } full.push(pts.at(-1));
  const n = clamp(p) * (full.length - 1); c.save(); c.strokeStyle = color; c.lineWidth = w; c.lineCap = c.lineJoin = 'round'; if (dash) c.setLineDash(dash); c.beginPath(); let tip, pen = false;
  for (let i = 0; i <= Math.floor(n); i++) { const q = pr(full[i]); if (!q) { pen = false; continue; } pen ? c.lineTo(...q) : c.moveTo(...q); pen = true; tip = q; } c.stroke(); c.restore(); return tip;
}
export function marker(c, x, y, t, color, r = 40) { c.strokeStyle = c.fillStyle = color; c.lineWidth = r * .27; c.beginPath(); c.arc(x, y, r * (1 + .12 * Math.sin(t * 9)), 0, 7); c.stroke(); c.beginPath(); c.arc(x, y, r * .3, 0, 7); c.fill(); }
export function pin(c, x, y, s, color) { at(c, x, y, s, 0, c => { c.fillStyle = '#00000040'; c.beginPath(); c.ellipse(0, 2, 26, 8, 0, 0, 7); c.fill(); c.fillStyle = color; c.beginPath(); c.moveTo(0, 0); c.bezierCurveTo(-14, -34, -46, -52, -46, -88); c.arc(0, -88, 46, Math.PI, 0); c.bezierCurveTo(46, -52, 14, -34, 0, 0); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(0, -88, 18, 0, 7); c.fill(); }); }
export function label(c, txt, x, y, size, color, halo, spacing = 4) { c.save(); c.font = `900 ${size}px Inter`; c.letterSpacing = spacing + 'px'; c.textAlign = 'center'; c.lineJoin = 'round'; if (halo) { c.strokeStyle = halo; c.lineWidth = size * .24; c.strokeText(txt, x, y); } c.fillStyle = color; c.fillText(txt, x, y); c.restore(); }
// Rubber stamp; shrinks its text to stay inside the picture. k = 0..1 slam-in
export function stamp(c, txt, x, y, k, color, card, rot = -.05, size = 92) { if (k <= 0) return; at(c, x, y, lerp(2.2, 1, easeOut(clamp(k))), rot, c => { c.globalAlpha = clamp(k * 2); c.textAlign = 'center'; c.font = `900 ${size}px Inter`; const f = Math.min(1, 880 / c.measureText(txt).width); c.scale(f, f); const w = c.measureText(txt).width + 70; c.fillStyle = card; rr(c, -w / 2, -size * .9, w, size * 1.52, 20); c.fill(); c.strokeStyle = c.fillStyle = color; c.lineWidth = 11; rr(c, -w / 2 + 12, -size * .76, w - 24, size * 1.26, 12); c.stroke(); c.fillText(txt, 0, size * .24); }); c.globalAlpha = 1; }
let grainC; export function grain(c, a = 1, vignette = '#1a120a') { if (!grainC) { grainC = document.createElement('canvas'); grainC.width = W; grainC.height = H; const n = grainC.getContext('2d'), d = n.createImageData(W, H), r = rng(3); for (let i = 0; i < d.data.length; i += 4) { const v = 226 + r() * 29; d.data[i] = v; d.data[i + 1] = v - 2; d.data[i + 2] = v - 6; d.data[i + 3] = 255; } n.putImageData(d, 0, 0); } c.save(); c.globalCompositeOperation = 'multiply'; c.globalAlpha = .55 * a; c.drawImage(grainC, 0, 0); c.restore(); const g = c.createRadialGradient(W / 2, H / 2, 620, W / 2, H / 2, 1220); g.addColorStop(0, vignette + '00'); g.addColorStop(1, vignette + '66'); c.fillStyle = g; c.fillRect(0, 0, W, H); }
