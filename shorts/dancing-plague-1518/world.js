// Strasbourg market square, July 1518. Built from primitives + painted canvas textures.
// Timber-framed houses, a stone church, a well, market stalls and a cart around a cobbled plaza.
export function createWorld(ctx) {
  const { THREE, scene, M, P, T, add, tbox, box, toon, texM } = ctx;
  const world = new THREE.Group(); scene.add(world);
  const rng = P.rng(1518);

  // ---------- materials ----------
  const timber = texM(P.beam(31, [56, 38, 27]), 1, 2);
  const timberDark = texM(P.beam(32, [35, 27, 22]), 1, 2);
  const plasterA = texM(P.plaster(33, 44), 1, 1);
  const plasterB = texM(P.plaster(34, 28), 1, 1);
  const cobble = texM(P.stone(35, 32, 8, 50, 96, 46), 5, 5);
  const mud = texM(P.dirt(36), 6, 6);
  const shutter = toon({ color: '#6f4d33' });
  const clothRed = toon({ color: '#a8423a', side: THREE.DoubleSide });
  const clothBlue = toon({ color: '#3d5670', side: THREE.DoubleSide });
  const clothCream = toon({ color: '#d9c9a6', side: THREE.DoubleSide });
  const clothGreen = toon({ color: '#4f6b45', side: THREE.DoubleSide });
  const apple = toon({ color: '#a83a34' });
  const cabbage = toon({ color: '#6f8a45' });
  const darkWater = toon({ color: '#2b2a26' });
  const straw = toon({ color: '#b99a5c' });

  // ---------- ground ----------
  const ground = add(new THREE.PlaneGeometry(90, 90), mud, 0, -0.01, 0, world, { cast: false });
  ground.rotation.x = -Math.PI / 2;
  const plaza = add(new THREE.CircleGeometry(7.4, 48), cobble, 0, 0.004, 0, world, { cast: false });
  plaza.rotation.x = -Math.PI / 2;
  for (const [x, z, r] of [[3.6, 4.2, 1.3], [-4.4, -2.4, 1.1], [4.6, -4.6, 0.9], [-1.2, 5.6, 0.8]]) {
    const p = add(new THREE.CircleGeometry(r, 20), toon({ color: '#6b563f' }), x, 0.006, z, world, { cast: false });
    p.rotation.x = -Math.PI / 2;
  }
  for (let i = 0; i < 7; i++) {
    const s = add(new THREE.CircleGeometry(0.25 + rng() * 0.35, 10), straw, -6 + rng() * 13, 0.008, -2 + rng() * 9, world, { cast: false });
    s.rotation.x = -Math.PI / 2; s.scale.set(1, 0.55, 1);
  }

  // ---------- houses ----------
  const houses = [];
  const awnings = [];
  function gableRoof(parent, w, d, rise, y, zoff = 0, mat = M.roof) {
    const a = Math.atan2(rise, w / 2), len = Math.hypot(w / 2, rise) + 0.55;
    for (const s of [-1, 1]) {
      const p = add(tbox(len, 0.18, d + 1.0, 2), mat, (s * w) / 4, y + rise / 2, zoff, parent);
      p.rotation.z = -s * a;
    }
    const shape = new THREE.Shape(); shape.moveTo(-w / 2, 0); shape.lineTo(w / 2, 0); shape.lineTo(0, rise); shape.closePath();
    const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.16, bevelEnabled: false });
    for (const z of [-d / 2 - 0.02, d / 2 - 0.14]) add(geo, plasterA, 0, y, zoff + z, parent, { cast: false });
  }

  function house(x, z, w, d, h, opts = {}) {
    const g = new THREE.Group(); g.position.set(x, 0, z);
    g.rotation.y = opts.rot ?? Math.atan2(-x, -z);
    world.add(g);
    const plaster = opts.plaster || plasterA;
    const rise = opts.rise ?? Math.min(3.4, w * 0.52);
    const zf = d / 2 + 0.02;
    add(tbox(w, 0.85, d, 2), M.stoneMoss, 0, 0.42, 0, g);
    add(tbox(w - 0.05, h - 0.85, d - 0.05, 2), plaster, 0, 0.85 + (h - 0.85) / 2, 0, g);
    gableRoof(g, w, d, rise, h, 0);

    // timber framing on the square side
    const bays = Math.max(2, Math.round(w / 1.9));
    for (let i = 0; i <= bays; i++) {
      const bx = -w / 2 + (w * i) / bays;
      add(tbox(0.16, h - 0.85, 0.12, 1), timber, bx, 0.85 + (h - 0.85) / 2, zf, g);
    }
    for (const ry of [0.9, h * 0.44, h * 0.7, h - 0.14]) add(tbox(w, 0.16, 0.12, 1), timber, 0, ry, zf, g);
    for (let i = 0; i < bays; i += 2) {
      const bx = -w / 2 + (w * (i + 0.5)) / bays;
      const len = Math.hypot(w / bays, h * 0.26);
      const br = add(tbox(0.13, len, 0.1, 1), timberDark, bx, h * 0.57, zf + 0.01, g);
      br.rotation.z = 0.6;
    }

    // windows, shutters and flower boxes
    const rows = h > 8 ? [2.1, 3.55, 5.0, 6.45] : [2.1, 3.55, 5.0];
    const cols = w > 5.6 ? [-w * 0.24, w * 0.24] : [0];
    let k = 0;
    for (const yy of rows) for (const xx of cols) {
      if (yy > h - 1.1) continue;
      add(box(0.78, 0.98, 0.08), M.window, xx, yy, zf + 0.02, g, { cast: false });
      add(box(0.9, 0.1, 0.16), timberDark, xx, yy - 0.56, zf + 0.06, g, { cast: false });
      for (const s of [-1, 1]) {
        const sh = add(box(0.4, 0.98, 0.05), shutter, xx + s * 0.62, yy, zf + 0.12, g, { cast: false });
        sh.rotation.y = s * (0.45 + rng() * 0.25);
      }
      if (k++ % 2 === 0) add(box(0.82, 0.16, 0.2), M.bush, xx, yy - 0.62, zf + 0.15, g, { cast: false });
    }

    // door + step
    add(box(1.05, 2.1, 0.1), M.door, 0, 1.05, zf + 0.02, g, { cast: false });
    add(tbox(1.6, 0.16, 1.1, 1), M.stone, 0, 0.08, d / 2 + 0.55, g, { cast: false });
    for (const s of [-1, 1]) add(tbox(0.16, 2.3, 0.16, 1), timber, s * 0.64, 1.15, zf + 0.05, g);
    add(tbox(0.8, 1.6, 0.8, 1.2), M.stone, w * 0.26, h + rise * 0.62, d * 0.18, g);

    if (opts.awning) {
      const aw = add(box(2.7, 0.06, 1.35), opts.awning, 0, 2.55, d / 2 + 0.55, g, { cast: false });
      aw.rotation.x = -0.36; aw.userData.ph = rng() * 6;
      awnings.push(aw);
      for (const s of [-1, 1]) add(tbox(0.07, 2.5, 0.07, 1), M.wood, s * 1.25, 1.25, d / 2 + 1.05, g);
    }
    if (opts.sign) {
      add(tbox(0.09, 0.09, 0.9, 1), M.iron, 0, 3.6, d / 2 + 0.45, g);
      add(box(0.9, 0.62, 0.07), M.plank, 0.36, 3.25, d / 2 + 0.75, g, { cast: false });
      for (const s of [-1, 1]) add(tbox(0.03, 0.2, 0.03, 1), M.iron, 0.36 + s * 0.3, 3.46, d / 2 + 0.75, g);
    }
    houses.push(g);
    return g;
  }

  house(-8.6, -12.6, 7, 5, 8.6, { plaster: plasterA, awning: clothRed, sign: true });
  house(8.6, -12.6, 6.4, 5, 9.4, { plaster: plasterB, awning: clothCream });
  house(13.0, -4.6, 6, 5.2, 8.2, { plaster: plasterB, sign: true });
  house(13.2, 2.8, 7.2, 5, 9.8, { plaster: plasterA, awning: clothBlue });
  house(12.8, 9.6, 6.2, 4.8, 7.8, { plaster: plasterA });
  house(-13.0, -5.4, 6.4, 5, 8.4, { plaster: plasterA, awning: clothGreen });
  house(-12.8, 2.2, 7.4, 5.2, 9.2, { plaster: plasterB });
  house(-12.6, 9.4, 6.2, 4.8, 8.0, { plaster: plasterB, sign: true });
  house(-7.4, 13.0, 7.2, 4.8, 8.6, { plaster: plasterA, awning: clothCream });
  house(7.6, 13.2, 6.8, 4.8, 9.0, { plaster: plasterB });

  // ---------- church ----------
  {
    const g = new THREE.Group(); g.position.set(0, 0, -21); world.add(g);
    add(tbox(10.5, 9, 16, 2.4), M.stone, 0, 4.5, -2.5, g);
    gableRoof(g, 10.5, 16, 4.4, 9, -2.5);
    add(tbox(5.2, 19, 5.2, 2), M.stone, 0, 9.5, 7.2, g);
    add(tbox(5.7, 0.5, 5.7, 2), M.stone, 0, 19.2, 7.2, g);
    const spire = add(new THREE.ConeGeometry(4.0, 8.5, 8), M.roof, 0, 23.6, 7.2, g);
    spire.rotation.y = Math.PI / 8;
    add(tbox(0.13, 1.4, 0.13, 1), M.iron, 0, 28.2, 7.2, g);
    add(tbox(0.75, 0.13, 0.13, 1), M.iron, 0, 28.35, 7.2, g);
    // portal, clock, steps
    add(box(2.3, 3.6, 0.2), M.door, 0, 1.8, 9.85, g, { cast: false });
    for (const s of [-1, 1]) add(tbox(0.35, 3.9, 0.35, 1), M.stone, s * 1.32, 1.95, 9.9, g);
    add(tbox(3.1, 0.4, 0.4, 1), M.stone, 0, 4.05, 9.9, g);
    add(new THREE.CircleGeometry(1.05, 32), toon({ color: '#efe6cf' }), 0, 13.6, 9.86, g, { cast: false });
    add(new THREE.TorusGeometry(1.05, 0.1, 8, 32), M.iron, 0, 13.6, 9.89, g, { cast: false });
    const hand = add(box(0.09, 0.68, 0.05), M.iron, 0, 13.86, 9.92, g, { cast: false }); hand.rotation.z = -0.5;
    const hand2 = add(box(0.09, 0.44, 0.05), M.iron, 0.12, 13.5, 9.93, g, { cast: false }); hand2.rotation.z = 1.1;
    for (let i = 0; i < 3; i++) add(tbox(4.4 - i * 0.7, 0.17, 1.1, 1), M.stone, 0, i * 0.17, 10.3 - i * 0.36, g, { cast: false });
  }

  // ---------- well ----------
  const well = new THREE.Group(); well.position.set(-2.7, 0, 0.9); world.add(well);
  add(new THREE.CylinderGeometry(1.22, 1.3, 1.0, 18), M.stoneMoss, 0, 0.5, 0, well);
  add(new THREE.CylinderGeometry(0.98, 0.98, 0.03, 18), darkWater, 0, 0.99, 0, well);
  add(new THREE.TorusGeometry(1.24, 0.1, 8, 24), M.stone, 0, 1.02, 0, well);
  for (const s of [-1, 1]) add(tbox(0.15, 2.4, 0.15, 1), M.wood, s * 1.05, 1.2, 0, well);
  add(tbox(2.3, 0.13, 0.13, 1), M.wood, 0, 2.32, 0, well);
  add(new THREE.CylinderGeometry(0.06, 0.06, 0.5, 6), M.wood, 0, 2.05, 0, well);
  add(tbox(0.04, 1.1, 0.04, 1), toon({ color: '#c9b48a' }), 0, 1.5, 0, well);
  add(new THREE.CylinderGeometry(0.2, 0.16, 0.28, 10), M.wood, 0, 0.93, 0, well);
  const wr = add(new THREE.ConeGeometry(1.55, 0.9, 4), M.roof, 0, 2.95, 0, well); wr.rotation.y = Math.PI / 4; wr.scale.set(1, 1, 0.7);

  // ---------- market stalls ----------
  function stall(x, z, rot, cloth, seed) {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rot; world.add(g);
    for (const sx of [-1.35, 1.35]) for (const sz of [-0.95, 0.95]) add(tbox(0.1, 2.3, 0.1, 1), M.wood, sx, 1.15, sz, g);
    for (const s of [-1, 1]) {
      const p = add(box(1.62, 0.06, 2.1), cloth, s * 0.78, 2.42, 0, g, { cast: false });
      p.rotation.z = s * 0.24;
    }
    add(tbox(2.7, 0.1, 1.55, 1), M.plank, 0, 0.95, 0, g);
    for (const s of [-1, 1]) add(tbox(0.1, 0.95, 1.4, 1), M.wood, s * 1.25, 0.47, 0, g);
    const r = P.rng(seed);
    for (let i = 0; i < 8; i++) add(new THREE.SphereGeometry(0.13, 8, 6), i % 3 ? apple : cabbage, -0.95 + i * 0.27, 1.12, (r() - 0.5) * 0.9, g);
    for (const s of [-1, 1]) {
      const b = add(new THREE.CylinderGeometry(0.3, 0.24, 0.42, 10), M.plank, s * 1.15, 1.2, 0.35, g);
      b.rotation.x = 0.1;
      for (let i = 0; i < 3; i++) add(new THREE.SphereGeometry(0.1, 6, 5), cabbage, s * 1.15 + (r() - 0.5) * 0.2, 1.4, 0.35 + (r() - 0.5) * 0.2, g);
    }
  }
  stall(-7.6, 4.6, 0.5, clothRed, 3);
  stall(-8.2, -3.6, -0.4, clothGreen, 4);
  stall(7.9, 5.4, 2.5, clothBlue, 5);
  stall(6.6, -6.4, 3.4, clothCream, 6);

  // ---------- cart, barrels, crates ----------
  {
    const g = new THREE.Group(); g.position.set(7.0, 0, -3.2); g.rotation.y = 0.35; world.add(g);
    add(tbox(3.1, 0.16, 1.7, 1), M.plank, 0, 1.0, 0, g);
    for (const s of [-1, 1]) add(tbox(3.1, 0.5, 0.1, 1), M.plank, 0, 1.28, s * 0.8, g);
    for (const s of [-1, 1]) {
      const w = add(new THREE.CylinderGeometry(0.72, 0.72, 0.16, 14), M.wood, s * 1.05, 0.72, 0.92, g);
      w.rotation.x = Math.PI / 2;
      for (let i = 0; i < 3; i++) {
        const sp = add(box(0.08, 1.32, 0.05), M.beamDark, s * 1.05, 0.72, 1.01, g);
        sp.rotation.z = (i * Math.PI) / 3;
      }
    }
    for (const s of [-1, 1]) { const sh = add(tbox(2.2, 0.12, 0.12, 1), M.wood, -1.9, 0.95, s * 0.6, g); sh.rotation.z = 0.12; }
    add(tbox(0.9, 0.6, 0.9, 1), M.plank, 0.6, 1.4, 0.2, g);
    add(tbox(0.7, 0.5, 0.7, 1), M.plank, 0.2, 1.95, -0.1, g).rotation.y = 0.3;
  }
  for (const [x, z, h] of [[-6.2, 8.0, 1.0], [-5.3, 7.6, 0.85], [4.6, 7.8, 0.95], [9.0, 0.6, 1.05], [-9.6, 1.2, 0.9]]) {
    add(new THREE.CylinderGeometry(0.42, 0.46, h, 12), M.plank, x, h / 2, z, world);
    add(new THREE.CylinderGeometry(0.42, 0.42, 0.05, 12), M.wood, x, h + 0.02, z, world);
    add(new THREE.TorusGeometry(0.43, 0.035, 6, 14), M.iron, x, h * 0.72, z, world).rotation.x = Math.PI / 2;
    add(new THREE.TorusGeometry(0.43, 0.035, 6, 14), M.iron, x, h * 0.28, z, world).rotation.x = Math.PI / 2;
  }
  for (const [x, z, s] of [[-5.0, 6.6, 0.8], [10.2, -2.0, 0.7], [2.6, 9.6, 0.75]]) {
    add(tbox(s, s, s, 1), M.plank, x, s / 2, z, world).rotation.y = rng() * 0.6;
    add(tbox(s * 0.9, s * 0.9, s * 0.9, 1), M.plank, x + 0.1, s * 1.45, z, world).rotation.y = rng() * 0.6;
  }

  // ---------- banners ----------
  const cloths = [];
  function banner(x, z, rot, col) {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rot; world.add(g);
    add(tbox(0.13, 6.4, 0.13, 1), M.wood, 0, 3.2, 0, g);
    add(tbox(1.9, 0.13, 0.13, 1), M.wood, 0.95, 6.1, 0, g);
    const geo = new THREE.PlaneGeometry(1.3, 2.7, 6, 10);
    const cl = new THREE.Mesh(geo, toon({ color: col, side: THREE.DoubleSide }));
    cl.position.set(0.95, 4.72, 0); cl.castShadow = true;
    cl.userData.base = geo.attributes.position.array.slice();
    g.add(cl); cloths.push(cl);
  }
  banner(-9.3, 7.6, 0.4, '#a8423a');
  banner(9.6, -7.2, -0.6, '#3d5670');

  // ---------- musicians' stage ----------
  {
    const g = new THREE.Group(); g.position.set(0, 0, -7.6); world.add(g);
    add(tbox(6.2, 0.7, 2.6, 1), M.plank, 0, 0.35, 0, g);
    add(tbox(6.4, 0.12, 2.8, 1), M.plank, 0, 0.76, 0, g);
    for (const s of [-1, 1]) add(tbox(0.16, 0.7, 2.4, 1), M.wood, s * 3.0, 0.35, 0, g);
    for (const s of [-1, 1]) add(tbox(0.12, 1.1, 0.12, 1), M.wood, s * 2.9, 1.35, 1.25, g);
    add(tbox(5.9, 0.1, 0.1, 1), M.wood, 0, 1.9, 1.25, g);
    add(new THREE.CylinderGeometry(0.55, 0.5, 0.72, 16), M.plank, -1.4, 1.18, -0.1, g);
    add(new THREE.CylinderGeometry(0.56, 0.56, 0.04, 16), toon({ color: '#e8d8b8' }), -1.4, 1.55, -0.1, g);
  }
  // doctor's table by the well
  {
    const g = new THREE.Group(); g.position.set(3.5, 0, 4.1); g.rotation.y = -0.5; world.add(g);
    add(tbox(1.15, 0.09, 0.8, 1), M.plank, 0, 0.82, 0, g);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) add(tbox(0.07, 0.82, 0.07, 1), M.wood, sx * 0.48, 0.41, sz * 0.32, g);
    add(new THREE.CylinderGeometry(0.1, 0.13, 0.3, 10), toon({ color: '#bfe3d8' }), -0.25, 1.0, 0, g);
    add(tbox(0.34, 0.06, 0.24, 1), toon({ color: '#7a2f2f' }), 0.3, 0.92, 0.05, g).rotation.y = 0.25;
    add(tbox(0.3, 0.05, 0.22, 1), toon({ color: '#d9c9a6' }), 0.32, 0.97, 0.07, g).rotation.y = 0.1;
  }

  // ---------- trees ----------
  function linden(x, z, h) {
    const g = new THREE.Group(); g.position.set(x, 0, z); world.add(g);
    add(new THREE.CylinderGeometry(0.22, 0.36, h, 8), M.trunk, 0, h / 2, 0, g);
    for (let i = 0; i < 3; i++) {
      const c = add(new THREE.SphereGeometry(1, 12, 9), i ? M.pine : M.bush, (i - 1) * 0.7, h + 0.5 + (i % 2) * 0.5, (i % 2 ? 0.4 : -0.35), g);
      c.scale.set(1.5, 1.1, 1.4);
    }
  }
  linden(-8.4, 9.8, 5.6);
  linden(9.2, 10.4, 6.0);

  // ---------- background ----------
  const bg = new THREE.Group(); world.add(bg);
  for (let i = 0; i < 38; i++) {
    const a = rng() * Math.PI * 2, d = 26 + rng() * 34;
    const x = Math.cos(a) * d, z = Math.sin(a) * d;
    if (Math.abs(x) < 16 && Math.abs(z) < 16) continue;
    const hh = 5 + rng() * 6;
    add(tbox(1.4, hh, 1.4, 1), M.trunk, x, hh / 2, z, bg, { cast: false });
    const c = add(new THREE.ConeGeometry(1.1 + rng() * 0.7, 3.2 + rng() * 2, 7), i % 2 ? M.pine : M.cypress, x, hh + 1.2, z, bg, { cast: false });
  }
  for (let i = 0; i < 10; i++) {
    const a = 0.3 + rng() * 2.6, d = 26 + rng() * 16;
    const x = Math.cos(a) * d, z = Math.sin(a) * d;
    if (Math.abs(x) < 15 && Math.abs(z) < 15) continue;
    const w = 4 + rng() * 5, hh = 4 + rng() * 3;
    add(tbox(w, hh, 4, 1.5), plasterB, x, hh / 2, z, bg, { cast: false });
    const r = add(new THREE.ConeGeometry(w * 0.8, 2.4, 4), M.roof, x, hh + 1.1, z, bg, { cast: false });
    r.rotation.y = Math.PI / 4;
  }
  for (let i = 0; i < 14; i++) {
    const a = rng() * Math.PI * 2, d = 520 + rng() * 160, hh = 90 + rng() * 110, rr = 80 + rng() * 60;
    const g = new THREE.Group(); g.position.set(Math.cos(a) * d, -6, Math.sin(a) * d); bg.add(g);
    add(new THREE.ConeGeometry(rr, hh, 7), M.mount, 0, hh / 2, 0, g, { cast: false });
    add(new THREE.ConeGeometry(rr * 0.3, hh * 0.3, 7), M.snow, 0, hh * 0.86, 0, g, { cast: false });
  }
  for (let i = 0; i < 10; i++) {
    const a = rng() * Math.PI * 2, d = 140 + rng() * 90;
    const h = add(new THREE.SphereGeometry(36 + rng() * 30, 18, 10), i % 2 ? M.hillFar : M.hill, Math.cos(a) * d, -10, Math.sin(a) * d, bg, { cast: false });
    h.scale.y = 0.45 + rng() * 0.25;
  }

  // ---------- clouds ----------
  const clouds = [];
  {
    const r = P.rng(90);
    for (let i = 0; i < 9; i++) {
      const c = document.createElement('canvas'); c.width = 600; c.height = 400;
      const pen = new T.Pen(c.getContext('2d')); pen.ol = 0;
      pen.g.translate(300, 200); pen.g.scale(1.4, 1.2); pen.g.translate(-300, -200);
      T.fxCloud(pen, i + 1);
      const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 0.667), new THREE.MeshBasicMaterial({ map: P.tex(c), transparent: true, fog: false, depthWrite: false }));
      const a = r() * Math.PI * 2, d = 600 + r() * 250;
      m.position.set(Math.cos(a) * d, 150 + r() * 150, Math.sin(a) * d);
      m.scale.setScalar(150 + r() * 140);
      m.userData.ndSkip = true; m.renderOrder = -1; scene.add(m); clouds.push(m);
    }
  }

  // ---------- per-frame ----------
  function update(S, f) {
    for (const cl of cloths) {
      const pa = cl.geometry.attributes.position, base = cl.userData.base;
      for (let i = 0; i < pa.count; i++) {
        const x = base[i * 3], y = base[i * 3 + 1];
        pa.setZ(i, Math.sin(f * 0.14 + x * 2.4 + y * 1.3) * 0.07 * (1 - (y + 1.35) / 2.7));
      }
      pa.needsUpdate = true;
    }
    for (const a of awnings) a.rotation.x = -0.36 + Math.sin(f * 0.05 + (a.userData.ph || 0)) * 0.025;
  }

  return { DECK: 0, clouds, waterU: null, update, helmetState: () => {} };
}
