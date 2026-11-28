// Assemble a render-ready web directory for one short.
//
//   node pipeline/prepare.mjs --short shorts/<slug> --work work/<slug>
//
// Copies the shared engine plus the short's story.js into <work>/web, copies the
// short's voice/script/audio config next to it, and writes <work>/story_info.json
// (TOTAL, FPS, shots with middle frames) for the planner.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '..');
const engine = path.join(repo, 'engine');

const argv = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = argv.indexOf(`--${name}`);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : fallback;
};
const shortDir = path.resolve(repo, arg('short', ''));
const work = path.resolve(repo, arg('work', shortDir ? path.join('work', path.basename(shortDir)) : ''));
if (!arg('short')) {
  console.error('usage: node pipeline/prepare.mjs --short shorts/<slug> [--work work/<slug>]');
  process.exit(2);
}
if (!fs.existsSync(path.join(shortDir, 'story.js'))) {
  console.error(`no story.js in ${shortDir}`);
  process.exit(2);
}
if (!fs.existsSync(path.join(shortDir, 'world.js'))) {
  console.error(`no world.js in ${shortDir} (each short brings its own set built with createWorld)`);
  process.exit(2);
}

const web = path.join(work, 'web');
fs.rmSync(web, { recursive: true, force: true });
fs.mkdirSync(path.join(web, 'lib'), { recursive: true });

const engineFiles = ['index.html', 'main.js', 'motion.js', 'paint.js', 'roman.js', 'toonbase.js', 'toon.js'];
for (const f of engineFiles) {
  const src = path.join(engine, f);
  if (!fs.existsSync(src)) { console.error(`engine file missing: ${f} (run the build step that creates toon.js)`); process.exit(2); }
  fs.copyFileSync(src, path.join(web, f));
}
fs.copyFileSync(path.join(engine, 'lib', 'three.module.js'), path.join(web, 'lib', 'three.module.js'));
fs.copyFileSync(path.join(shortDir, 'story.js'), path.join(web, 'story.js'));
fs.copyFileSync(path.join(shortDir, 'world.js'), path.join(web, 'world.js'));

for (const f of ['voice.mp3', 'script.txt', 'audio.json', 'voice_plan.json', 'short.json']) {
  const src = path.join(shortDir, f);
  if (fs.existsSync(src)) fs.copyFileSync(src, path.join(work, f));
}

const story = await import(pathToFileURL(path.join(web, 'story.js')).href);
const info = {
  short: path.basename(shortDir),
  total: story.TOTAL,
  fps: story.FPS || 30,
  shots: story.SHOTS.map((s) => ({ id: s.id, a: s.a, b: s.b, mid: Math.round((s.a + s.b) / 2), light: s.light })),
  web,
};
fs.writeFileSync(path.join(work, 'story_info.json'), JSON.stringify(info, null, 1));
console.log(JSON.stringify(info));
