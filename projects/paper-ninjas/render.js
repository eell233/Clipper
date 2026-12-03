// Usage: node render.js frames <outdir> t1 t2 ...   -> PNG stills
//        node render.js video <out.mp4> [workers]     -> full-length silent video
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const URL = 'file://' + path.resolve(__dirname, 'index.html');
const FPS = 30, D = 60, N = FPS * D;

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on('console', m => { if (m.type() === 'error') console.error('PAGE:', m.text()); });
  page.on('pageerror', e => console.error('PAGEERR:', e.message));
  await page.goto(URL); await page.evaluate(() => window.READY);
  return page;
}
const grab = (page, t) => page.evaluate(t => { SCENE.draw(t); return document.getElementById('c').toDataURL('image/jpeg', 0.94); }, t);

async function frames(out, ts) {
  const browser = await chromium.launch(); const page = await openPage(browser);
  fs.mkdirSync(out, { recursive: true });
  for (const t of ts) {
    const png = await page.evaluate(t => { SCENE.draw(t); return document.getElementById('c').toDataURL('image/png'); }, t);
    fs.writeFileSync(path.join(out, `f_${String(t).replace('.', '_')}.png`), Buffer.from(png.split(',')[1], 'base64'));
  }
  await browser.close();
}

async function video(out, workers) {
  const browser = await chromium.launch();
  const tmp = path.join(path.dirname(out), 'segs'); fs.mkdirSync(tmp, { recursive: true });
  const per = Math.ceil(N / workers); const t0 = Date.now(); let done = 0;
  await Promise.all([...Array(workers)].map(async (_, w) => {
    const page = await openPage(browser);
    const a = w * per, b = Math.min(N, a + per);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(FPS), path.join(tmp, `seg${w}.mp4`)], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = a; f < b; f++) {
      const url = await grab(page, f / FPS);
      const buf = Buffer.from(url.split(',')[1], 'base64');
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (++done % 60 === 0) console.log(`${done}/${N} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
  }));
  await browser.close();
  fs.writeFileSync(path.join(tmp, 'list.txt'), [...Array(workers)].map((_, w) => `file 'seg${w}.mp4'`).join('\n'));
  await new Promise(r => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(tmp, 'list.txt'), '-c', 'copy', out], { stdio: 'inherit' }).on('close', r));
  console.log('video done', out);
}

async function sfx(out) {
  const browser = await chromium.launch(); const page = await openPage(browser);
  fs.writeFileSync(out, JSON.stringify(await page.evaluate(() => SCENE.sfxEvents())));
  await browser.close();
}

const [mode, out, ...rest] = process.argv.slice(2);
if (mode === 'frames') frames(out, rest.map(Number));
else if (mode === 'video') video(out, Number(rest[0] || 4));
else if (mode === 'sfx') sfx(out);
