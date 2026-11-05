import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

// Millimetres. +Z is the finger/control face; -Z is the fixed palm-support face.
// A proportion study, not a manufacturing model or an anatomical validation.
const BODY_PROFILE = [
  [0, 10.0, 8.7, 0], [2, 14.0, 12.0, 0], [6, 17.9, 15.2, -.3],
  [14, 19.1, 17.1, -.7], [28, 18.7, 17.5, -.9],
  [45, 18.0, 17.0, -.6], [61, 17.8, 16.9, -.3],
  [76, 18.4, 17.5, 0], [90, 19.4, 18.8, .2],
  [99, 22.4, 20.8, .15], [106, 25.1, 22.2, 0],
];
const CAP_PROFILE = [
  [105.8, 24.9, 22.0, 0], [107.2, 25.6, 22.6, 0],
  [111.4, 26.0, 23.0, 0], [113.8, 25.8, 22.8, 0],
  [115.0, 24.4, 21.6, 0], [115.55, 22.4, 19.8, 0],
  [115.7, .01, .01, 0],
];
const BASES = {
  left: new THREE.Vector3(-9, 116, -8),
  right: new THREE.Vector3(9, 119, 7),
  voice: new THREE.Vector3(0, 94, 25),
  draw: new THREE.Vector3(0, 53, 22),
};
const TOP_TILT = -Math.atan(.2);
const THEMES = {
  light: { shell: '#d6d3ca', cap: '#e4e1d8', pad: '#343a37', key: '#414744', trim: '#686f69', accent: '#dd9b37' },
  graphite: { shell: '#414a48', cap: '#53605c', pad: '#202725', key: '#292f2d', trim: '#788681', accent: '#dfaa53' },
  sage: { shell: '#b7c3b6', cap: '#d0d8cb', pad: '#374b43', key: '#41534a', trim: '#667d70', accent: '#d59a43' },
};
const clamp = (n, lo, hi) => THREE.MathUtils.clamp(Number.isFinite(Number(n)) ? Number(n) : 0, lo, hi);

function profileAt(profile, y) {
  if (y <= profile[0][0]) return profile[0].slice(1);
  if (y >= profile.at(-1)[0]) return profile.at(-1).slice(1);
  let i = 0;
  while (profile[i + 1][0] < y) i++;
  const a = profile[i], b = profile[i + 1];
  const before = profile[Math.max(0, i - 1)];
  const after = profile[Math.min(profile.length - 1, i + 2)];
  const span = b[0] - a[0], t = (y - a[0]) / span;
  const t2 = t * t, t3 = t2 * t;
  return [1, 2, 3].map(k => {
    const m0 = (b[k] - before[k]) / (b[0] - before[0]);
    const m1 = (after[k] - a[k]) / (after[0] - a[0]);
    return (2 * t3 - 3 * t2 + 1) * a[k] + (t3 - 2 * t2 + t) * span * m0
      + (-2 * t3 + 3 * t2) * b[k] + (t3 - t2) * span * m1;
  });
}

function bodyPoint(y, theta, offset = 0) {
  const [rx, rz, cz] = profileAt(BODY_PROFILE, y);
  const s = Math.sin(theta), c = Math.cos(theta);
  const x = (rx + offset) * Math.sign(c) * Math.pow(Math.abs(c), .95);
  let z = cz + (rz + offset) * Math.sign(s) * Math.pow(Math.abs(s), .95);
  // A gentle fixed saddle at the middle/little-finger support levels.
  z -= (.55 * Math.exp(-(((y - 73) / 8) ** 2)) + .3 * Math.exp(-(((y - 32) / 7) ** 2))) * Math.max(s, 0) ** 4;
  const slope = .12 * THREE.MathUtils.smoothstep(y, 90, 106);
  return new THREE.Vector3(x, y + slope * z, z);
}

function loft(profile, rings, isBody = false) {
  const sides = 80, positions = [], uvs = [], indices = [];
  const low = profile[0][0], high = profile.at(-1)[0];
  for (let j = 0; j <= rings; j++) {
    const y = THREE.MathUtils.lerp(low, high, j / rings);
    const [rx, rz, cz] = profileAt(profile, y);
    for (let i = 0; i <= sides; i++) {
      const theta = i / sides * Math.PI * 2;
      // The low edge matches the shell; the broad upper face follows 115.7 + .2z.
      const slope = .12 + .08 * THREE.MathUtils.smoothstep(y, 106, 114.5);
      const p = isBody ? bodyPoint(y, theta) : new THREE.Vector3(rx * Math.cos(theta), y + slope * rz * Math.sin(theta), cz + rz * Math.sin(theta));
      positions.push(p.x, p.y, p.z);
      uvs.push(i / sides, j / rings);
      if (j < rings && i < sides) {
        const a = j * (sides + 1) + i, b = a + sides + 1;
        indices.push(a, b, a + 1, a + 1, b, b + 1);
      }
    }
  }
  for (const [row, yy, reverse] of [[0, low, true], [rings, high, false]]) {
    const center = positions.length / 3;
    positions.push(0, yy, profileAt(profile, yy)[2]); uvs.push(.5, .5);
    for (let i = 0; i < sides; i++) {
      const a = row * (sides + 1) + i;
      indices.push(...(reverse ? [center, a, a + 1] : [center, a + 1, a]));
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  // Weld only the duplicated UV seam normals, retaining smooth continuous shading.
  const normals = geometry.attributes.normal;
  for (let j = 0; j <= rings; j++) {
    const a = j * (sides + 1), b = a + sides;
    const n = new THREE.Vector3().fromBufferAttribute(normals, a).add(new THREE.Vector3().fromBufferAttribute(normals, b)).normalize();
    normals.setXYZ(a, n.x, n.y, n.z); normals.setXYZ(b, n.x, n.y, n.z);
  }
  return geometry;
}

function palmPatch() {
  const rows = 62, cols = 36, positions = [], uvs = [], indices = [];
  for (let layer = 0; layer < 2; layer++) {
    for (let j = 0; j <= rows; j++) {
      const t = j / rows, y = THREE.MathUtils.lerp(14, 94, t);
      const halfAngle = .015 + .88 * Math.pow(Math.sin(Math.PI * t), .38);
      for (let i = 0; i <= cols; i++) {
        const theta = -Math.PI / 2 + (i / cols * 2 - 1) * halfAngle;
        const p = bodyPoint(y, theta, layer === 0 ? .75 : -.6);
        positions.push(p.x, p.y, p.z); uvs.push(i / cols, t * 2.7);
      }
    }
  }
  const size = (rows + 1) * (cols + 1);
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < cols; i++) {
      const a = j * (cols + 1) + i, b = a + cols + 1;
      indices.push(a, b, a + 1, a + 1, b, b + 1);
      indices.push(a + size, a + 1 + size, b + size, a + 1 + size, b + 1 + size, b + size);
    }
  }
  // Close the perimeter so the exploded elastomer part has a visible thin edge.
  const perimeter = [];
  for (let i = 0; i <= cols; i++) perimeter.push(i);
  for (let j = 1; j <= rows; j++) perimeter.push(j * (cols + 1) + cols);
  for (let i = cols - 1; i >= 0; i--) perimeter.push(rows * (cols + 1) + i);
  for (let j = rows - 1; j > 0; j--) perimeter.push(j * (cols + 1));
  perimeter.forEach((a, i) => {
    const b = perimeter[(i + 1) % perimeter.length];
    indices.push(a, b, a + size, b, b + size, a + size);
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices); geometry.computeVertexNormals();
  return geometry;
}

function grainTexture() {
  const n = 64, data = new Uint8Array(n * n * 4);
  let seed = 14377;
  for (let i = 0; i < n * n; i++) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const value = 135 + (seed % 88);
    data.set([value, value, value, 255], i * 4);
  }
  const texture = new THREE.DataTexture(data, n, n, THREE.RGBAFormat);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = true;
  texture.needsUpdate = true;
  return texture;
}

function roundedShape(w, h, radius) {
  const x = -w / 2, y = -h / 2, r = Math.min(radius, w / 2, h / 2);
  const s = new THREE.Shape();
  s.moveTo(x + r, y); s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

function roundedPlateGeometry(w, h, d, radius) {
  const bevel = Math.min(.65, d * .18);
  const depth = d - 2 * bevel;
  const geometry = new THREE.ExtrudeGeometry(roundedShape(w - 2 * bevel, h - 2 * bevel, radius - bevel), {
    depth, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel,
    bevelSegments: 4, curveSegments: 12, steps: 1,
  });
  geometry.translate(0, 0, -depth / 2);
  return geometry;
}

function frontShoulder(centerY, width, height, targetZ) {
  const rows = 22, sides = 64, positions = [], uvs = [], indices = [];
  for (let j = 0; j <= rows; j++) {
    const r = j / rows;
    for (let i = 0; i <= sides; i++) {
      const theta = i / sides * Math.PI * 2;
      const x = width / 2 * r * Math.cos(theta);
      const y = centerY + height / 2 * r * Math.sin(theta);
      let parameterY = y, p;
      for (let k = 0; k < 3; k++) {
        const rx = profileAt(BODY_PROFILE, parameterY)[0];
        const c = Math.sign(x) * Math.pow(Math.min(.999, Math.abs(x) / rx), 1 / .95);
        p = bodyPoint(parameterY, Math.acos(c));
        parameterY += y - p.y;
      }
      const amount = 1 - THREE.MathUtils.smoothstep(r, .77, 1);
      positions.push(x, y, THREE.MathUtils.lerp(p.z + .035, targetZ, amount));
      uvs.push(.5 + Math.cos(theta) * r / 2, .5 + Math.sin(theta) * r / 2);
      if (j < rows && i < sides) {
        const a = j * (sides + 1) + i, b = a + sides + 1;
        indices.push(a, b, a + 1, a + 1, b, b + 1);
      }
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices); geometry.computeVertexNormals();
  return geometry;
}

function labelMesh(label) {
  if (typeof document === 'undefined') return null;
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  ctx.font = '500 82px Arial, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = '#e5e9e5'; ctx.fillText(label, 64, 67);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(6.8, 6.8), new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false, toneMapped: false }));
  mesh.rotation.x = -Math.PI / 2;
  mesh.rotation.z = Math.PI; // Readable from the operator at -Z.
  mesh.position.y = 1.66;
  return mesh;
}

/**
 * Creates a standalone product group in mm. Anchors are mutable product-local
 * Vector3s, updated in place when controls move, press or explode.
 */
export function createProduct() {
  const group = new THREE.Group(); group.name = 'AI-key-ID01-product';
  group.userData.units = 'mm';
  group.userData.coordinateConvention = '+Z finger-control face / -Z fixed palm support';
  const top = new THREE.Group(); top.name = 'top-cap-assembly'; group.add(top);
  const pad = new THREE.Group(); pad.name = 'fixed-palm-pad'; group.add(pad);
  const drawFrame = new THREE.Group(); drawFrame.name = 'draw-fixed-guard'; group.add(drawFrame);
  const texture = grainTexture();
  const material = (color, extra = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: .64, metalness: 0, clearcoat: .12, clearcoatRoughness: .58, ...extra });
  const mats = {
    shell: material(THEMES.light.shell), cap: material(THEMES.light.cap),
    pad: material(THEMES.light.pad, { roughness: .95, clearcoat: 0, bumpMap: texture, bumpScale: .10, side: THREE.DoubleSide }),
    trim: material(THEMES.light.trim, { roughness: .54, metalness: .18 }),
    accent: material(THEMES.light.accent, { roughness: .47, metalness: .3 }),
    dark: material('#171e1c', { roughness: .82 }),
    ink: new THREE.MeshBasicMaterial({ color: '#d8e0da', toneMapped: false }),
    led: new THREE.MeshStandardMaterial({ color: '#84e2d4', emissive: '#3ebba9', emissiveIntensity: .8, roughness: .3 }),
  };
  const controls = {}, anchors = {
    left: BASES.left.clone(), right: BASES.right.clone(), voice: BASES.voice.clone(), draw: BASES.draw.clone(),
    palm: new THREE.Vector3(0, 63, -18),
  };
  const pressed = { left: 0, right: 0, voice: 0, draw: 0 };
  const keyMats = {};
  const state = { drawOffset: 0, explode: 0, xray: false, theme: 'light' };

  function mesh(geometry, mat, parent = group, name = '') {
    const m = new THREE.Mesh(geometry, mat); m.name = name;
    m.castShadow = true; m.receiveShadow = true; parent.add(m); return m;
  }
  function box(w, h, d, r, mat, parent, position, name) {
    const m = mesh(new RoundedBoxGeometry(w, h, d, 5, r), mat, parent, name);
    m.position.set(...position); return m;
  }
  function tube(points, radius, mat, parent, closed = false) {
    const curve = new THREE.CatmullRomCurve3(points, closed, 'centripetal');
    return mesh(new THREE.TubeGeometry(curve, Math.max(16, points.length * 3), radius, 6, closed), mat, parent);
  }
  function tag(m, id) {
    m.traverse(child => { child.userData.controlId = id; });
    m.userData.pressTravel = id === 'voice' ? 1.7 : id === 'draw' ? .75 : .8;
    controls[id] = m;
  }

  mesh(loft(BODY_PROFILE, 132, true), mats.shell, group, 'sculpted-main-shell');
  mesh(loft(CAP_PROFILE, 50), mats.cap, top, 'sloped-top-cap');
  mesh(palmPatch(), mats.pad, pad, 'fixed-elastomer-palm-support');

  // A quiet parting line; this is not an extra input surface.
  const seamPoints = Array.from({ length: 81 }, (_, i) => bodyPoint(105.9, i / 80 * Math.PI * 2, .08));
  tube(seamPoints.slice(0, -1), .15, mats.trim, top, true).name = 'top-parting-line';

  for (const [id, width, depth, seatHeight] of [['left', 24, 19, 2.8], ['right', 20, 17, 5.0]]) {
    const b = BASES[id];
    const seatGeometry = roundedPlateGeometry(width + 1.2, depth + 1.2, seatHeight, 7.3);
    seatGeometry.rotateX(-Math.PI / 2);
    const seat = mesh(seatGeometry, mats.cap, top, `${id}-fixed-key-seat`);
    seat.position.set(b.x, b.y - 2.1 - seatHeight / 2, b.z);
    seat.rotation.x = TOP_TILT;
    const bezelGeometry = roundedPlateGeometry(width + .7, depth + .7, .42, 7.3);
    bezelGeometry.rotateX(-Math.PI / 2);
    const bezel = mesh(bezelGeometry, mats.dark, top, `${id}-key-gap`);
    bezel.position.set(b.x, b.y - 1.62, b.z);
    bezel.rotation.x = TOP_TILT;
    keyMats[id] = material(THEMES.light.key, { roughness: .62 });
    const keyGeometry = roundedPlateGeometry(width, depth, 3.2, 7);
    keyGeometry.rotateX(-Math.PI / 2);
    const key = mesh(keyGeometry, keyMats[id], top, `${id}-thumb-key`);
    key.position.copy(b);
    key.rotation.x = TOP_TILT;
    const label = labelMesh(id === 'left' ? 'L' : 'R');
    if (label) key.add(label);
    if (id === 'left') {
      const dot = mesh(new THREE.SphereGeometry(.57, 12, 8), mats.ink, key, 'left-tactile-dot');
      dot.scale.y = .34; dot.position.set(5.8, 1.62, 3.7);
    }
    tag(key, id);
  }

  // Both controls below are on +Z, never on the -Z palm-bearing surface.
  mesh(frontShoulder(94, 29, 23, 23.7), mats.cap, group, 'voice-fixed-shoulders');
  const voiceGap = mesh(roundedPlateGeometry(23.1, 17.2, 1.8, 6.5), mats.dark, group, 'voice-trigger-clearance');
  voiceGap.position.set(0, 94, 24);
    keyMats.voice = material(THEMES.light.key, { roughness: .58 });
  const voice = mesh(roundedPlateGeometry(22, 16, 2.8, 6), keyMats.voice, group, 'index-voice-trigger');
  voice.position.copy(BASES.voice);
  const mic = box(1.55, 3.8, .18, .7, mats.ink, voice, [0, .7, 1.45], 'microphone-symbol-capsule');
  mic.castShadow = false;
  const arc = [];
  for (let i = 0; i <= 18; i++) {
    const a = Math.PI + i / 18 * Math.PI;
    arc.push(new THREE.Vector3(2.05 * Math.cos(a), .1 + 2.05 * Math.sin(a), 1.50));
  }
  tube(arc, .17, mats.ink, voice);
  box(.28, 1.3, .18, .1, mats.ink, voice, [0, -2.45, 1.50]);
  box(2.7, .28, .18, .1, mats.ink, voice, [0, -3.02, 1.50]);
  tag(voice, 'voice');

  mesh(frontShoulder(53, 29, 20, 20.45), mats.shell, drawFrame, 'ring-finger-fixed-guard');
  const drawTrim = mesh(roundedPlateGeometry(24.2, 14.2, 2, 6.3), mats.accent, drawFrame, 'draw-amber-perimeter');
  drawTrim.position.set(0, 53, 21.3);
  keyMats.draw = material(THEMES.light.key, { roughness: .75 });
  const draw = mesh(roundedPlateGeometry(22, 12, 2.8, 5.5), keyMats.draw, group, 'ring-finger-draw-paddle');
  draw.position.copy(BASES.draw);
  const circle = [];
  for (let i = 0; i < 28; i++) {
    const a = i / 28 * Math.PI * 2;
    circle.push(new THREE.Vector3(2.55 * Math.cos(a), 2.2 * Math.sin(a), 1.44));
  }
  tube(circle, .13, mats.ink, draw, true);
  tag(draw, 'draw');

  box(12.8, 1.15, .7, .42, mats.led, top, [0, 110.5, 22.8], 'short-status-light');
  for (let i = -2; i <= 2; i++) {
    const hole = mesh(new THREE.SphereGeometry(.35, 10, 8), mats.dark, top, 'microphone-perforation');
    hole.scale.z = .3; hole.position.set(i * 1.5, 106.2, 22.35 - Math.abs(i) * .035);
  }
  // Bottom-face USB-C is an indicative aperture, not a boolean machining feature.
  const portShape = roundedShape(9.3, 4.2, 1.7);
  const portHole = roundedShape(7.6, 2.65, 1.15);
  portShape.holes.push(new THREE.Path(portHole.getPoints(24)));
  const portRim = mesh(new THREE.ShapeGeometry(portShape), mats.trim, group, 'USB-C-rim');
  portRim.rotation.x = Math.PI / 2; portRim.position.y = -.025;
  const aperture = mesh(new THREE.ShapeGeometry(roundedShape(7.7, 2.8, 1.2)), mats.dark, group, 'USB-C-aperture');
  aperture.rotation.x = Math.PI / 2; aperture.position.y = -.02;
  box(5.4, .13, .5, .18, mats.trim, group, [0, -.035, .15], 'USB-C-center-tongue');

  function updatePositions() {
    top.position.y = state.explode * 25;
    pad.position.set(0, 0, -state.explode * 18);
    drawFrame.position.y = state.drawOffset;
    for (const id of Object.keys(controls)) {
      const control = controls[id], base = BASES[id];
      control.position.copy(base);
      if (id === 'draw') control.position.y += state.drawOffset;
      if (id === 'left' || id === 'right') {
        control.position.addScaledVector(new THREE.Vector3(0, -1, .2).normalize(), .8 * pressed[id]);
      } else control.position.z -= control.userData.pressTravel * pressed[id];
      anchors[id].copy(control.position);
      if (id === 'left' || id === 'right') anchors[id].y += top.position.y;
    }
    anchors.palm.set(0, 63, -18 - state.explode * 18);
    group.updateMatrixWorld(true);
  }

  function updateFeedback() {
    for (const id of Object.keys(keyMats)) {
      keyMats[id].emissive.set(id === 'draw' ? '#cb801c' : '#4fac9c');
      keyMats[id].emissiveIntensity = pressed[id] * .24;
    }
    const drawing = pressed.draw > .01;
    mats.led.color.set(drawing ? '#efba64' : '#84e2d4');
    mats.led.emissive.set(drawing ? '#da943a' : '#3ebba9');
    mats.led.emissiveIntensity = .6 + Math.max(pressed.voice, pressed.draw) * .55;
  }

  function setPressed(id, amount = 0) {
    if (!(id in pressed)) return;
    pressed[id] = clamp(amount, 0, 1);
    updatePositions(); updateFeedback();
  }

  function setDrawOffset(mm = 0) {
    state.drawOffset = clamp(mm, -10, 10);
    updatePositions();
  }

  function setTheme(name = 'light') {
    const aliases = { dark: 'graphite', charcoal: 'graphite', white: 'light', chalk: 'light', porcelain: 'light', warm: 'light', stone: 'light', green: 'sage' };
    state.theme = THEMES[name] ? name : aliases[name] || 'light';
    const theme = THEMES[state.theme];
    for (const key of ['shell', 'cap', 'pad', 'trim', 'accent']) mats[key].color.set(theme[key]);
    for (const mat of Object.values(keyMats)) mat.color.set(theme.key);
    updateFeedback();
  }

  function setXray(on = false) {
    state.xray = !!on;
    for (const mat of [mats.shell, mats.cap]) {
      mat.transparent = state.xray;
      mat.opacity = state.xray ? .22 : 1;
      mat.depthWrite = !state.xray;
      mat.needsUpdate = true;
    }
    // Controls and the fixed palm pad deliberately remain readable and opaque.
  }

  function setExplode(t = 0) {
    state.explode = clamp(t, 0, 1);
    updatePositions();
  }

  updatePositions(); updateFeedback();
  return { group, controls, anchors, setPressed, setDrawOffset, setTheme, setXray, setExplode };
}
