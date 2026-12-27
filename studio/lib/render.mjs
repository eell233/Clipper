// usage: node render.mjs <video_dir> [--still 1.2,5,9] [--fps 30] [--smooth] [--workers 4]
// Renders scene.js frame by frame in headless Chromium, then muxes build/audio.wav -> build/final.mp4
import { build } from 'esbuild';
import { createRequire } from 'module';
import { spawn, execFileSync } from 'child_process';
import fs from 'fs'; import path from 'path';
const require = createRequire(import.meta.url);
let pw; try { pw = require('playwright'); } catch { pw = require(path.join(execFileSync('npm', ['root', '-g']).toString().trim(), 'playwright')); }
const dir = process.argv[2].replace(/\/$/, ''), arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]; };
const smooth = process.argv.includes('--smooth'), fps = smooth ? 120 : +arg('fps', 30)     /* --smooth: 120 pictures a second blended into 30, real motion blur */, still = arg('still'), B = `${dir}/build`;
const data = JSON.parse(fs.readFileSync(`${B}/timeline.json`));
fs.writeFileSync(`${B}/entry.js`, `import s from '../scene.js';
const cv=document.createElement('canvas');cv.width=1080;cv.height=1920;document.body.append(cv);const ctx=cv.getContext('2d');
window.ready=(async()=>{await Promise.all(['800','900','600'].map(w=>document.fonts.load(w+' 40px Inter')));await s.setup?.({ctx});})();
window.frame=async(t,q)=>{ctx.setTransform(1,0,0,1,0,0);ctx.globalAlpha=1;ctx.clearRect(0,0,1080,1920);s.draw(ctx,t);return cv.toDataURL('image/jpeg',q).slice(23)};`);
await build({ entryPoints: [`${B}/entry.js`], bundle: true, outfile: `${B}/bundle.js`, format: 'iife', loader: { '.json': 'json' }, logLevel: 'error' });
fs.writeFileSync(`${B}/index.html`, `<!doctype html><meta charset=utf8><body style="margin:0"><script>window.DATA=${JSON.stringify(data)}</script><script src=bundle.js></script>`);
const browser = await pw.chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--allow-file-access-from-files'] });
async function open() {
  const p = await browser.newPage(); let err;
  p.on('pageerror', e => { err = e; console.error('PAGE ERROR', e.message); });
  if (still) p.on('console', m => console.log('page:', m.text()));
  await p.goto('file://' + path.resolve(`${B}/index.html`)); await p.evaluate(() => window.ready); if (err) process.exit(1); return p;
}
try {
  if (still) {
    const p = await open();
    for (const t of still.split(',')) { const s = Date.now(); fs.writeFileSync(`${B}/still_${(+t).toFixed(2).padStart(5, '0')}.jpg`, Buffer.from(await p.evaluate(([t]) => window.frame(t, .9), [+t]), 'base64')); console.log(t, Date.now() - s, 'ms'); }
  } else {
    const total = Math.round(data.duration * fps), n = +arg('workers', 4), t0 = Date.now(), per = Math.ceil(total / n); let done = 0;
    await Promise.all([...Array(n)].map(async (_, k) => {
      const p = await open(), ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', fps, '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-threads', '1', `${B}/seg${k}.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
      for (let i = k * per; i < Math.min(total, (k + 1) * per); i++) {
        const b = Buffer.from(await p.evaluate(([t]) => window.frame(t, .95), [i / fps]), 'base64');
        if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r));
        if (++done % 150 === 0) console.log(`${done}/${total} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
      }
      ff.stdin.end(); await new Promise((r, j) => ff.on('close', c => c ? j(Error('ffmpeg ' + c)) : r()));
    }));
    fs.writeFileSync(`${B}/segs.txt`, [...Array(n)].map((_, k) => `file seg${k}.mp4`).join('\n'));
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-i', `${B}/segs.txt`, '-i', `${B}/audio.wav`, ...(smooth ? ['-vf', "tmix=frames=3:weights='1 1 1',fps=30"] : []), '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-maxrate', '12M', '-bufsize', '20M', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', `${B}/final.mp4`]);
    console.log('done', ((Date.now() - t0) / 1000).toFixed(0) + 's', (fs.statSync(`${B}/final.mp4`).size / 1e6).toFixed(1) + 'MB');
  }
} finally { await browser.close(); }
