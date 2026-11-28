// Render frames of a prepared short with headless Chromium (WebGL via SwiftShader).
//
//   node pipeline/render.mjs <outdir> <frames> [step] [quality]
//     <frames>  "0-591", "0,40,120", or "0-100,200-300"   (inclusive)
//     step      frame step, default 1
//     quality   JPEG quality, default 0.96
//
// Environment:
//   WEB             directory served to the page (default ./web)
//   HEADLESS        1 (default) or 0 for a headed browser (use xvfb-run on Linux CI)
//   CHANNEL         optional Playwright channel, e.g. "chrome" (local) or "chromium"
//   RESUME=1        skip frames already on disk
//   RECYCLE_EVERY   relaunch the browser every N frames (0 = never)
//   TIMEOUT_MS      page ready timeout, default 300000
//   MIN_BYTES       fail if a frame is smaller than this (0 = off)
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const [outdir, spec, stepArg = '1', qualArg = '0.96'] = process.argv.slice(2);
if (!outdir || !spec) {
  console.error('usage: node render.mjs <outdir> <frames> [step] [quality]');
  process.exit(2);
}
const step = Math.max(1, parseInt(stepArg, 10) || 1);
const quality = Math.min(1, Math.max(0.5, parseFloat(qualArg) || 0.96));
const frames = [];
for (const part of spec.split(',')) {
  const t = part.trim();
  if (!t) continue;
  if (t.includes('-')) {
    const [a, b] = t.split('-').map(Number);
    if (!Number.isFinite(a) || !Number.isFinite(b) || b < a) { console.error(`bad range: ${t}`); process.exit(2); }
    for (let f = a; f <= b; f += step) frames.push(f);
  } else {
    const f = Number(t);
    if (!Number.isFinite(f)) { console.error(`bad frame: ${t}`); process.exit(2); }
    frames.push(f);
  }
}
if (!frames.length) { console.error('no frames requested'); process.exit(2); }

const root = path.resolve(process.env.WEB || 'web');
if (!fs.existsSync(path.join(root, 'index.html'))) {
  console.error(`WEB root has no index.html: ${root}`);
  process.exit(2);
}
fs.mkdirSync(outdir, { recursive: true });

const headless = process.env.HEADLESS !== '0';
const timeoutMs = parseInt(process.env.TIMEOUT_MS || '300000', 10);
const recycle = parseInt(process.env.RECYCLE_EVERY || '0', 10) || 0;
const minBytes = parseInt(process.env.MIN_BYTES || '0', 10) || 0;
const resume = process.env.RESUME === '1';
const channel = process.env.CHANNEL || undefined;

// tiny static server: the engine loads ES modules, which need http(s)://
const mime = (p) => p.endsWith('.js') ? 'text/javascript' : p.endsWith('.json') ? 'application/json' : p.endsWith('.html') ? 'text/html' : 'application/octet-stream';
const srv = http.createServer((q, s) => {
  const rel = decodeURIComponent(q.url.split('?')[0]);
  const p = path.join(root, path.normalize(rel).replace(/^(\.\.[/\\])+/, ''));
  if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { s.writeHead(404); return s.end(); }
  s.writeHead(200, { 'Content-Type': mime(p) });
  fs.createReadStream(p).pipe(s);
}).listen(0, '127.0.0.1');
await new Promise((r) => srv.on('listening', r));
const url = `http://127.0.0.1:${srv.address().port}/index.html${process.env.HASH || ''}`;
console.log(`serve ${root} -> ${url}`);

const launchArgs = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
if (process.env.NO_SANDBOX === '1') launchArgs.push('--no-sandbox');

async function openBrowser() {
  const browser = await chromium.launch({ headless, channel, args: launchArgs, timeout: 60000 });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('console', (m) => { if (m.type() === 'error') console.log('PAGE-ERR', m.text()); });
  page.on('pageerror', (e) => console.log('PAGE-EXC', e.message));
  await page.goto(url, { waitUntil: 'load', timeout: 60000 });
  await page.waitForFunction(() => window.ready || window.err, null, { timeout: timeoutMs });
  const err = await page.evaluate(() => window.err || null);
  if (err) throw new Error(`page error: ${err}`);
  return { browser, page };
}

let { browser, page } = await openBrowser();
console.log(`ready: ${await page.evaluate(() => window.TOTAL)} frames declared by story.js`);

const t0 = Date.now();
let done = 0, skipped = 0, drawn = 0;
for (const f of frames) {
  const file = path.join(outdir, `f${String(f).padStart(4, '0')}.jpg`);
  if (resume && fs.existsSync(file)) { skipped++; continue; }
  let data = null;
  for (let attempt = 1; attempt <= 2 && data === null; attempt++) {
    try {
      data = await page.evaluate(([f, q]) => {
        if (!window.renderFrame) throw new Error('renderFrame missing');
        window.renderFrame(f);
        return document.getElementById('c').toDataURL('image/jpeg', q);
      }, [f, quality]);
    } catch (e) {
      console.log(`frame ${f} attempt ${attempt} failed: ${e.message.split('\n')[0]}`);
      if (attempt === 2) throw e;
      await page.reload({ waitUntil: 'load' });
      await page.waitForFunction(() => window.ready || window.err, null, { timeout: timeoutMs });
    }
  }
  const buf = Buffer.from(data.split(',')[1], 'base64');
  if (minBytes && buf.length < minBytes) throw new Error(`frame ${f} suspiciously small (${buf.length} bytes) - blank render?`);
  fs.writeFileSync(file, buf);
  drawn++;
  if (drawn % 10 === 0 || drawn === 1) {
    const el = (Date.now() - t0) / 1000;
    const rate = el / drawn;
    const left = (frames.length - drawn - skipped) * rate;
    console.log(`frame ${f} (${drawn}/${frames.length}) ${rate.toFixed(2)} s/frame, ETA ${(left / 60).toFixed(1)} min, ${(buf.length / 1024).toFixed(0)} KB`);
  }
  if (recycle && drawn % recycle === 0) {
    await browser.close();
    ({ browser, page } = await openBrowser());
  }
}
const elapsed = (Date.now() - t0) / 1000;
console.log(`done frames=${drawn} skipped=${skipped} ${elapsed.toFixed(1)}s ${(elapsed / Math.max(1, drawn)).toFixed(2)} s/frame`);
await browser.close();
srv.close();
