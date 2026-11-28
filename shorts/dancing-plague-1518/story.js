// Shot plan for "The Dancing Plague of 1518" - 20.0 s, 600 frames at 30 fps.
// Phrase times (s): 0.00 "In 1518, a woman began dancing in the streets of Strasbourg." |
// 3.50 "She could not stop." | 5.00 "Within a week, thirty people had joined her." |
// 7.60 "The city hired musicians, believing music would cure them." | 10.50 "It only made them dance harder." |
// 12.40 "Some danced for days without sleep." | 14.60 "Doctors blamed overheated blood." |
// 16.20 "By September, it was over." | 18.00 "Nobody knows why."
export const FPS = 30, TOTAL = 600, G = 0;
export const SHOTS = [
  { id: 'hook', a: 0, b: 104, light: 'day' },
  { id: 'stop', a: 105, b: 149, light: 'day' },
  { id: 'week', a: 150, b: 227, light: 'day' },
  { id: 'music', a: 228, b: 314, light: 'day' },
  { id: 'harder', a: 315, b: 371, light: 'day' },
  { id: 'sleep', a: 372, b: 437, light: 'dusk' },
  { id: 'blood', a: 438, b: 485, light: 'dusk' },
  { id: 'over', a: 486, b: 539, light: 'blue' },
  { id: 'why', a: 540, b: 599, light: 'blue' },
];
export const shotAt = (f) => SHOTS.find((s) => f >= s.a && f <= s.b) || SHOTS[SHOTS.length - 1];

const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const smooth = (t) => { t = clamp(t); return t * t * t * (t * (t * 6 - 15) + 10); };
const lerp = (a, b, t) => a + (b - a) * t;
const lerp3 = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
const ramp = (f, a, b) => clamp((f - a) / (b - a));
const q = (x, n = 2) => Math.round(x * 10 ** n) / 10 ** n;
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

// ---------- lights ----------
export const LIGHTS = {
  day: { az: 128, el: 52, sky: '#c8d6df', ground: '#7d6f58', hemi: 1.15, sun: '#fff2da', sunI: 2.2,
    fog: '#cdd9e0', fogNear: 45, fogFar: 620, skyTop: '#6e94bb', skyHor: '#dbe6ec', sat: 1.06,
    gain: '#fff8ee', vig: 0.2, shadowExt: 26 },
  dusk: { az: 12, el: 9, sky: '#a58f9e', ground: '#6a4c40', hemi: 0.95, sun: '#ffab62', sunI: 2.5,
    fog: '#e3ab88', fogNear: 40, fogFar: 560, skyTop: '#5b5f9a', skyHor: '#ffbe86', sunDisc: '#ffe1ae',
    sunSize: 0.0035, sat: 1.08, gain: '#ffe6d2', vig: 0.26, shadowExt: 24 },
  blue: { az: 205, el: 6, sky: '#7d84a8', ground: '#4a4658', hemi: 0.85, sun: '#9fb0d8', sunI: 0.9,
    fog: '#5e6280', fogNear: 35, fogFar: 420, skyTop: '#2b3358', skyHor: '#787b9c', sat: 0.98,
    gain: '#d5d6f2', vig: 0.32, shadowExt: 22 },
};
export const lightFor = (S, f) => {
  const L = { ...LIGHTS[S.light] };
  if (S.id === 'hook') L.shadowExt = lerp(14, 30, smooth(ramp(f, 0, 90)));
  if (S.id === 'over' || S.id === 'why') L.vig = 0.36;
  return L;
};

// ---------- cameras ----------
const CAMS = {
  hook: [
    { f: 0, pos: [3.9, 5.6, 8.9], look: [0.2, 1.5, 1.0], fov: 48 },
    { f: 58, pos: [3.0, 3.6, 7.1], look: [0, 1.3, 1.2], fov: 45 },
    { f: 104, pos: [2.7, 3.2, 6.6], look: [0, 1.25, 1.2], fov: 43 },
  ],
  stop: [
    { f: 105, pos: [1.7, 1.55, 5.9], look: [0, 1.2, 1.4], fov: 38 },
    { f: 149, pos: [1.35, 1.5, 5.5], look: [0, 1.2, 1.4], fov: 37 },
  ],
  week: [
    { f: 150, pos: [4.9, 2.7, 7.3], look: [0, 0.95, 0.5], fov: 54 },
    { f: 227, pos: [4.4, 2.5, 6.9], look: [0, 0.95, 0.5], fov: 52 },
  ],
  music: [
    { f: 228, pos: [0.7, 1.9, 4.7], look: [0, 1.5, -7.4], fov: 39 },
    { f: 314, pos: [0.5, 1.85, 4.3], look: [0, 1.5, -7.4], fov: 37.5 },
  ],
  harder: [
    { f: 315, pos: [0.35, 0.78, 3.5], look: [0, 1.0, 0.4], fov: 38 },
    { f: 371, pos: [0.8, 0.72, 3.2], look: [0, 1.0, 0.4], fov: 36 },
  ],
  sleep: [
    { f: 372, pos: [3.7, 1.55, 5.6], look: [-0.2, 0.95, 0.6], fov: 43 },
    { f: 437, pos: [3.2, 1.5, 5.2], look: [-0.2, 0.95, 0.6], fov: 41 },
  ],
  blood: [
    { f: 438, pos: [2.4, 1.5, 6.1], look: [2.4, 1.45, 3.4], fov: 33 },
    { f: 485, pos: [2.35, 1.48, 5.75], look: [2.4, 1.42, 3.4], fov: 31 },
  ],
  over: [
    { f: 486, pos: [5.5, 2.4, 7.8], look: [-1.4, 1.1, 0.8], fov: 44 },
    { f: 539, pos: [5.1, 2.3, 7.4], look: [-1.4, 1.1, 0.8], fov: 42 },
  ],
  why: [
    { f: 540, pos: [9.2, 4.4, 10.2], look: [0, 1.4, -1.2], fov: 50 },
    { f: 599, pos: [10.6, 5.0, 11.6], look: [0, 1.4, -1.2], fov: 52 },
  ],
};
const KICKS = [{ f: 228, a: 0.05 }, { f: 486, a: 0.05 }];
export const camAt = (f) => {
  const S = shotAt(f), K = CAMS[S.id];
  let c;
  if (f <= K[0].f) c = { ...K[0] };
  else if (f >= K[K.length - 1].f) c = { ...K[K.length - 1] };
  else for (let i = 0; i < K.length - 1; i++) if (f >= K[i].f && f <= K[i + 1].f) {
    const t = smooth((f - K[i].f) / (K[i + 1].f - K[i].f)), a = K[i], b = K[i + 1];
    c = { pos: lerp3(a.pos, b.pos, t), look: lerp3(a.look, b.look, t), fov: lerp(a.fov, b.fov, t), roll: lerp(a.roll || 0, b.roll || 0, t) };
  }
  for (const k of KICKS) {
    const d = f - k.f;
    if (d >= 0 && d < 7) { const s = (d % 2 ? -1 : 1) * k.a * (1 - d / 7); c.look = [c.look[0], c.look[1] + s * 3, c.look[2] + s * 2]; c.roll = (c.roll || 0) + s * 16; }
  }
  c.flash = f >= 150 && f < 156 ? 0.55 * (1 - (f - 150) / 6)
    : f >= 486 && f < 490 ? 0.35 * (1 - (f - 486) / 4)
    : f >= 540 && f < 545 ? 0.25 * (1 - (f - 540) / 5) : 0;
  if (S.id === 'why') c.shadowAt = [0, 0, 0];
  return c;
};

// ---------- lens ----------
export const dofAt = (f) => {
  const S = shotAt(f), C = camAt(f);
  switch (S.id) {
    case 'hook': return { focus: dist(C.pos, [0, 1.2, 1.4]), cinf: lerp(7, 0, smooth(ramp(f, 0, 70))) };
    case 'stop': return { focus: dist(C.pos, [0, 1.2, 1.4]), cinf: 10 };
    case 'week': return { focus: dist(C.pos, [0, 1.0, 0.6]), cinf: 4 };
    case 'music': return { focus: dist(C.pos, [0, 1.5, -7.4]), cinf: 8 };
    case 'harder': return { focus: dist(C.pos, [0, 1.0, 0.8]), cinf: 11 };
    case 'sleep': return { focus: dist(C.pos, [-0.2, 0.95, 0.6]), cinf: 6 };
    case 'blood': return { focus: dist(C.pos, [2.4, 1.45, 3.4]), cinf: 12 };
    case 'over': return { focus: dist(C.pos, [-2.7, 1.2, 1.6]), cinf: 5 };
    case 'why': return { focus: dist(C.pos, [0, 1.2, 0]), cinf: 0 };
  }
  return { focus: 10, cinf: 0 };
};

// ---------- world state ----------
export const worldAt = (f) => ({});

// ---------- cast ----------
const blinkAt = (f, seed) => { const per = 38 + (seed * 17) % 31, ph = (f + seed * 13) % per; return ph < 2 ? 0.5 : ph < 4 ? 1 : 0; };
const R = (T, who, o, pos, extra = {}) => ({ key: who + JSON.stringify(o), draw: (p) => T.romanFront(p, who, o), x: pos[0], y: pos[1], z: pos[2], ...extra });

/** compulsive dancing: alternating arms, bob, torso tilt, footwork */
const dancePose = (f, seed, energy = 1) => {
  const ph = f * 0.19 + seed * 1.7;
  const i = Math.floor(ph) % 4;
  const arms = [['up', 'hip'], ['wave', 'belly'], ['hip', 'up'], ['belly', 'wave']][i];
  return {
    L: arms[0], R: arms[1],
    bob: q((0.015 + 0.03 * energy) * Math.abs(Math.sin(ph * 1.7)), 3),
    tilt: q(Math.sin(ph * 0.9) * 4 * energy, 1),
    headTilt: q(Math.sin(ph * 1.3 + 1) * 3, 1),
    step: q((f * 0.09 + seed * 0.13) % 1, 2),
    wv: q(ph, 1),
  };
};

const slumpPose = (f, seed) => ({
  bob: q(0.004 * Math.abs(Math.sin(f * 0.05 + seed)), 3),
  tilt: q(4 + Math.sin(f * 0.04 + seed) * 2, 1),
  step: 0,
});

export const actorsAt = (f, T) => {
  const S = shotAt(f), out = [];
  const tint = S.light === 'dusk' ? '#ffe0c4' : S.light === 'blue' ? '#c9ccf0' : '#ffffff';
  switch (S.id) {
    case 'hook': {
      out.push(R(T, 'dancerA', { ...dancePose(f, 5, 0.55), expr: f < 45 ? 'nervous' : 'dazed', seed: 5, blink: blinkAt(f, 5) }, [0, G, 1.4], { tint }));
      out.push(R(T, 'civA', { seed: 11, expr: 'nervous', L: 'temple', R: 'hip', facing: 1, blink: blinkAt(f, 11), headTilt: q(2 * Math.sin(f * 0.05), 1) }, [-3.6, G, 3.3], { tint }));
      out.push(R(T, 'workA', { seed: 12, expr: 'shock', L: 'cheek', R: 'hang', facing: -1, blink: blinkAt(f, 12) }, [3.9, G, 3.0], { tint }));
      break;
    }
    case 'stop': {
      out.push(R(T, 'dancerA', { ...dancePose(f, 5, 0.6), expr: 'dazed', seed: 5, blink: 0 }, [0, G, 1.4], { tint }));
      out.push(R(T, 'workA', { seed: 12, expr: 'nervous', L: 'cheek', R: 'hang', facing: 1, blink: blinkAt(f, 12) }, [-2.8, G, 3.2], { tint, alpha: 0.92 }));
      break;
    }
    case 'week': {
      const ring = [['dancerA', 5, 0], ['dancerC', 7, 0.8], ['dancerB', 9, 1.6], ['dancerD', 11, 2.4],
        ['civB', 13, 3.2], ['workA', 15, 4.0], ['dancerB', 17, 4.8], ['musicianB', 19, 5.6]];
      ring.forEach(([who, seed, a]) => {
        const ang = a + f * 0.0025;
        const x = Math.cos(ang) * 2.35, z = 0.6 + Math.sin(ang) * 2.35;
        out.push(R(T, who, { ...dancePose(f, seed, 0.85), expr: 'laugh', seed, blink: blinkAt(f, seed) }, [x, G, z], { tint, order: z > 0.6 ? 3 : 2 }));
      });
      out.push(R(T, 'civC', { seed: 21, expr: 'shock', L: 'cheek', R: 'cheek', facing: 1 }, [-4.8, G, 4.4], { tint }));
      out.push(R(T, 'workB', { seed: 22, expr: 'nervous', L: 'thumb', R: 'hip', facing: -1 }, [5.1, G, 4.0], { tint }));
      break;
    }
    case 'music': {
      out.push(R(T, 'musicianA', { seed: 31, expr: 'laugh', L: 'up', R: 'belly', bob: q(0.02 * Math.abs(Math.sin(f * 0.4)), 3), tilt: -2, blink: blinkAt(f, 31) }, [-1.55, 0.78, -7.5], { tint }));
      out.push(R(T, 'musicianB', { seed: 32, expr: 'grin', L: 'wave', R: 'hip', wv: q(f * 0.3, 1), blink: blinkAt(f, 32) }, [0, 0.78, -7.5], { tint }));
      out.push(R(T, 'musicianA', { seed: 33, expr: 'smile', L: 'hip', R: 'up', bob: q(0.015 * Math.abs(Math.sin(f * 0.5 + 1)), 3) }, [1.55, 0.78, -7.5], { tint }));
      out.push(R(T, 'council', { seed: 34, expr: 'stern', L: 'hip', R: 'point', blink: blinkAt(f, 34) }, [-3.9, G, -6.2], { tint }));
      out.push(R(T, 'council', { seed: 35, expr: 'nervous', L: 'temple', R: 'hip', blink: blinkAt(f, 35) }, [3.9, G, -6.2], { tint }));
      out.push(R(T, 'dancerB', { ...dancePose(f, 9, 0.95), expr: 'laugh', seed: 9 }, [-3.5, G, 0.8], { tint }));
      out.push(R(T, 'dancerD', { ...dancePose(f, 11, 0.95), expr: 'laugh', seed: 11 }, [3.4, G, 1.1], { tint }));
      break;
    }
    case 'harder': {
      out.push(R(T, 'dancerA', { ...dancePose(f, 5, 1.35), expr: 'laugh', seed: 5 }, [0, G, 1.2], { tint }));
      out.push(R(T, 'dancerC', { ...dancePose(f, 7, 1.35), expr: 'grin', seed: 7 }, [-1.3, G, 0.2], { tint }));
      out.push(R(T, 'dancerB', { ...dancePose(f, 9, 1.35), expr: 'laugh', seed: 9 }, [1.35, G, 0.35], { tint }));
      break;
    }
    case 'sleep': {
      out.push(R(T, 'dancerA', { ...slumpPose(f, 1), expr: 'dazed', L: 'hang', R: 'hang', seed: 5, blink: 0 }, [0, G, 1.0], { tint }));
      out.push(R(T, 'dancerB', { ...slumpPose(f, 2), expr: 'pained', L: 'hang', R: 'hang', seed: 9 }, [-1.55, G, 0.2], { tint }));
      out.push(R(T, 'civB', { ...slumpPose(f, 3), expr: 'dazed', L: 'hang', R: 'hang', seed: 13 }, [1.65, G, 0.4], { tint }));
      out.push(R(T, 'dancerD', { ...slumpPose(f, 4), expr: 'pained', L: 'hip', R: 'hang', seed: 11 }, [-0.6, G, -0.9], { tint }));
      out.push(R(T, 'workB', { ...slumpPose(f, 5), expr: 'dazed', L: 'hang', R: 'hang', seed: 15 }, [0.95, G, -1.1], { tint }));
      break;
    }
    case 'blood': {
      out.push(R(T, 'doctor', { seed: 41, expr: 'stern', L: 'point', R: 'hip', blink: blinkAt(f, 41), headTilt: -2 }, [2.4, G, 3.4], { tint }));
      out.push(R(T, 'dancerA', { ...dancePose(f, 5, 0.3), expr: 'pained', seed: 5, blink: 0 }, [0.6, G, 2.2], { tint, alpha: 0.95 }));
      break;
    }
    case 'over': {
      out.push(R(T, 'dancerA', { seed: 5, expr: 'pained', L: 'hang', R: 'hang', headTilt: 8, bob: 0, blink: 0 }, [-2.7, G, 1.7], { tint }));
      out.push(R(T, 'civA', { seed: 11, expr: 'nervous', L: 'hang', R: 'hang', facing: -1, blink: blinkAt(f, 11) }, [4.9, G, 5.4], { tint, alpha: 0.88 }));
      break;
    }
    case 'why': {
      out.push(R(T, 'dancerA', { seed: 5, expr: 'pained', L: 'hang', R: 'hang', headTilt: 10, bob: 0, blink: 0 }, [-2.7, G, 1.7], { tint }));
      out.push(R(T, 'civC', { seed: 21, expr: 'nervous', L: 'hang', R: 'hang', facing: -1, blink: blinkAt(f, 21) }, [5.4, G, 4.4], { tint, alpha: 0.75 }));
      break;
    }
  }
  return out;
};

// ---------- 2D effects ----------
const FX = (key, draw, pos, s, extra = {}) => ({ key, draw, x: pos[0], y: pos[1], z: pos[2], s, blob: false, shadow: false, order: 5, ...extra });
export const fxAt = (f, T) => {
  const S = shotAt(f), out = [];
  if (S.id === 'music' || S.id === 'harder') {
    for (let i = 0; i < 6; i++) {
      const t = ((f * 0.006 + i / 6) % 1);
      const x = -3.6 + i * 1.45 + Math.sin(t * 6 + i) * 0.25;
      out.push(FX('note' + i, (p) => T.fxNote(p, i % 3, '#3a2a44'), [x, 2.3 + t * 1.7, -6.5 + (i % 2) * 0.7], 0.34, { tint: '#3a2a44' }));
    }
  }
  if (S.id === 'music' && f < 248) {
    const k = q((f - 228) / 20, 2);
    out.push(FX('burst' + k, (p) => T.fxBurst(p, k, '#ffe6a8', 8, 30, 140), [-1.4, 1.7, -7.2], 0.8));
  }
  if (S.id === 'harder') {
    for (let i = 0; i < 3; i++) {
      const k = q(((f - 315) / 22 + i / 3) % 1, 2);
      out.push(FX('dust' + i, (p) => T.fxDust(p, k, '#cbb08a'), [-1.2 + i * 1.25, 0.12, 0.7 + i * 0.25], 0.42));
    }
  }
  if (S.id === 'sleep') {
    const t = q(((f - 372) / 54) % 1, 2);
    out.push(FX('z' + t, (p) => T.fxZ(p, t), [0.05, 2.55, 1.0], 0.5));
  }
  if (S.id === 'blood') {
    const k = q((f - 438) / 46, 2);
    out.push(FX('heat' + k, (p) => T.fxBurst(p, k, '#ff9d6a', 9, 20, 120), [0.6, 2.25, 2.2], 0.7));
  }
  if (S.id === 'over' || S.id === 'why') {
    const n = S.id === 'over' ? 7 : 5;
    for (let i = 0; i < n; i++) {
      const t = ((f * 0.006 + i / n) % 1), cols = ['#c9903e', '#a8563a', '#d8b45a'];
      out.push(FX('leaf' + i, (p) => T.fxLeaf(p, cols[i % 3]), [-6 + t * 12 + Math.sin(i * 2.1) * 0.8, 3.4 - t * 3.2, 1.5 + (i % 4) * 1.1], 0.1, { roll: q(t * 9 + i, 1), alpha: 0.85 }));
    }
  }
  return out;
};
