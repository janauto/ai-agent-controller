// AI 手柄 · 第一版（2026-10-29 PACK V0.3 · C 背键版）开场镜头：线稿一笔笔画出 → 上色打光变成工业设计渲染 → 缓慢转动
// 竖版 1080×1920，9 秒。几何取 20261029-pack-v03-printable/print 的打印 STL（整机装配坐标，tools/stl2glb.py 转换并记 SHA-256），未改形。
// 线稿 = 固定镜头下外观件的轮廓线 + 折边线，从同一份网格算出；画面不放参数，只有两个大白话阶段名。
// 后续迭代（MD-R1、E1-A 等）按用户要求不进镜头。
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {LineSegments2} from 'three/addons/lines/LineSegments2.js';
import {LineSegmentsGeometry} from 'three/addons/lines/LineSegmentsGeometry.js';
import {LineMaterial} from 'three/addons/lines/LineMaterial.js';
import {runSim} from 'teardown-kit/runtime.js';
import {clamp01, easeInOutCubic, lerp, prog, rng} from 'teardown-kit/util.js';
import glbB64 from './v03.glb';

const DEFAULTS = {duration: 9, fps: 60, theme: 'light', hud: {enabled: false}, director: {enabled: false}};

// 第一版 STL 坐标 mm：X 横向、Y 长轴向上、+Z 手指侧 → three.js 米制，轴向一致
const P = (x, y, z) => new THREE.Vector3(x / 1000, y / 1000, z / 1000);
const PAPER = new THREE.Color('#f3f0e9');
const INK = '#2a2b2e';

// 配色按用户指定的 ID-06 外观六视图：暖浅灰机身、深炭灰按键；绘图键的金边是外观概念，CAD 键帽是平板，这里不画金边；内部件深色，只在开孔里露出
const MAT = {
  front: {color: '#bdb8af', roughness: 0.7},
  rear: {color: '#b7b2a9', roughness: 0.72},
  capL: {color: '#3b3c3f', roughness: 0.6},
  capR: {color: '#3b3c3f', roughness: 0.6},
  capV: {color: '#3b3c3f', roughness: 0.6},
  capS: {color: '#3b3c3f', roughness: 0.6},
};
const INNER = {color: '#2c2d30', roughness: 0.8};
const SKIN = ['front', 'rear', 'capL', 'capR', 'capV', 'capS'];

const T = {guides: [0.1, 1.0], draw: [0.5, 2.9], form: [2.3, 3.8], shade: [3.9, 5.7], guidesOut: [3.9, 4.5], linesOut: [4.6, 5.9], turn: [5.6, 9.0]};
const TARGET = P(0, 58, 0);
const SKETCH_CAM = {az: -28, el: 16, dist: 0.42};

const decode = (b64) => {
  const s = atob(b64);
  const u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u.buffer;
};
const camPos = ({az, el, dist}, target = TARGET) => {
  const a = THREE.MathUtils.degToRad(az);
  const e = THREE.MathUtils.degToRad(el);
  return new THREE.Vector3(target.x + dist * Math.cos(e) * Math.sin(a), target.y + dist * Math.sin(e), target.z + dist * Math.cos(e) * Math.cos(a));
};

// 固定镜头下的线稿：折边（两面夹角 > CREASE）+ 轮廓（一面朝向镜头、一面背向）→ 串成笔画
function sketchStrokes(geos, eye) {
  const CREASE = Math.cos(THREE.MathUtils.degToRad(38));
  const strokes = [];
  for (const g of geos) {
    const pos = g.attributes.position.array;
    const idx = g.index.array;
    const nf = idx.length / 3;
    const fn = new Float32Array(nf * 3);
    const facing = new Int8Array(nf);
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
    for (let f = 0; f < nf; f++) {
      a.fromArray(pos, idx[3 * f] * 3);
      b.fromArray(pos, idx[3 * f + 1] * 3);
      c.fromArray(pos, idx[3 * f + 2] * 3);
      n.subVectors(c, b).cross(a.clone().sub(b)).normalize();
      fn.set([n.x, n.y, n.z], 3 * f);
      const ctr = a.add(b).add(c).multiplyScalar(1 / 3);
      facing[f] = n.dot(ctr.sub(eye)) < 0 ? 1 : 0;
    }
    const nv = pos.length / 3;
    const edges = new Map();
    for (let f = 0; f < nf; f++) {
      for (let k = 0; k < 3; k++) {
        const i = idx[3 * f + k];
        const j = idx[3 * f + ((k + 1) % 3)];
        const key = i < j ? i * nv + j : j * nv + i;
        const e = edges.get(key);
        if (e) e.push(f);
        else edges.set(key, [f]);
      }
    }
    const adj = new Map();
    const link = (i, j) => {
      (adj.get(i) || adj.set(i, []).get(i)).push(j);
      (adj.get(j) || adj.set(j, []).get(j)).push(i);
    };
    for (const [key, fs] of edges) {
      const i = Math.floor(key / nv);
      const j = key - i * nv;
      if (fs.length !== 2) {
        link(i, j);
        continue;
      }
      const [f1, f2] = fs;
      const dot = fn[3 * f1] * fn[3 * f2] + fn[3 * f1 + 1] * fn[3 * f2 + 1] + fn[3 * f1 + 2] * fn[3 * f2 + 2];
      const sil = facing[f1] !== facing[f2];
      const crease = dot < CREASE && (facing[f1] || facing[f2]);
      if (sil || crease) link(i, j);
    }
    // 串笔画：只在度数为 2 的顶点上连续，交叉点处断开
    const used = new Set();
    const ek = (i, j) => (i < j ? i * nv + j : j * nv + i);
    for (const start of adj.keys()) {
      for (const first of adj.get(start)) {
        if (used.has(ek(start, first))) continue;
        const chain = [start, first];
        used.add(ek(start, first));
        let prev = start, cur = first;
        while (adj.get(cur).length === 2) {
          const next = adj.get(cur)[0] === prev ? adj.get(cur)[1] : adj.get(cur)[0];
          if (used.has(ek(cur, next))) break;
          used.add(ek(cur, next));
          chain.push(next);
          prev = cur;
          cur = next;
        }
        const pts = chain.map((v) => new THREE.Vector3().fromArray(pos, v * 3));
        // 网格轮廓会沿三角形边锯齿，平滑几轮（端点不动）
        for (let it = 0; it < 4; it++) {
          for (let q = 1; q < pts.length - 1; q++) pts[q].lerp(pts[q - 1].clone().add(pts[q + 1]).multiplyScalar(0.5), 0.5);
        }
        let len = 0;
        for (let q = 1; q < pts.length; q++) len += pts[q].distanceTo(pts[q - 1]);
        if (len > 0.004) strokes.push({pts, len});
      }
    }
  }
  strokes.sort((x, y) => y.len - x.len);
  return strokes;
}

// 形体线：水平截面与网格求交，按绕竖轴的角度排序，像一圈圈画上去
function formLines(geos, levels, centre) {
  const segs = [];
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  for (const h of levels) {
    const level = [];
    for (const g of geos) {
      const pos = g.attributes.position.array;
      const idx = g.index.array;
      for (let f = 0; f < idx.length; f += 3) {
        a.fromArray(pos, idx[f] * 3);
        b.fromArray(pos, idx[f + 1] * 3);
        c.fromArray(pos, idx[f + 2] * 3);
        const hit = [];
        for (const [p, q] of [[a, b], [b, c], [c, a]]) {
          if ((p.y - h) * (q.y - h) < 0) hit.push(p.clone().lerp(q, (h - p.y) / (q.y - p.y)));
        }
        if (hit.length === 2) {
          const m = hit[0].clone().add(hit[1]).multiplyScalar(0.5);
          level.push({p: hit[0], q: hit[1], ang: Math.atan2(m.z - centre.z, m.x - centre.x)});
        }
      }
    }
    level.sort((x, y) => x.ang - y.ang);
    for (const s of level) segs.push(s.p.x, s.p.y, s.p.z, s.q.x, s.q.y, s.q.z);
  }
  return segs;
}

// 手绘抖动：沿笔画平滑的小偏移，垂直于视线
function toSegments(strokes, right, up, amp, seed) {
  const r = rng(seed);
  const out = [];
  for (const s of strokes) {
    const ph = [r() * 6.28, r() * 6.28, r() * 6.28, r() * 6.28];
    const f = 40 + r() * 50;
    let d = 0;
    let last = null;
    for (let q = 0; q < s.pts.length; q++) {
      if (q) d += s.pts[q].distanceTo(s.pts[q - 1]);
      const p = s.pts[q].clone()
        .addScaledVector(right, amp * (Math.sin(d * f + ph[0]) + 0.5 * Math.sin(d * f * 2.3 + ph[1])))
        .addScaledVector(up, amp * (Math.sin(d * f * 1.3 + ph[2]) + 0.5 * Math.sin(d * f * 2.9 + ph[3])));
      if (last) out.push(last.x, last.y, last.z, p.x, p.y, p.z);
      last = p;
    }
  }
  return out;
}

runSim(DEFAULTS, async ({canvas}) => {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const backdrop = new THREE.Mesh(new THREE.SphereGeometry(3, 32, 16), new THREE.MeshBasicMaterial({color: PAPER, side: THREE.BackSide, depthWrite: false}));
  backdrop.position.copy(TARGET);
  backdrop.renderOrder = -1;
  scene.add(backdrop);
  {
    const env = new THREE.Scene();
    env.background = new THREE.Color('#d9dadd');
    const box = (w, h, p, k) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({color: new THREE.Color(1, 1, 1).multiplyScalar(k), side: THREE.DoubleSide}));
      m.position.copy(p);
      m.lookAt(0, 0, 0);
      env.add(m);
    };
    box(12, 12, new THREE.Vector3(0, 14, 2), 2.2);
    box(3, 14, new THREE.Vector3(-12, 4, 6), 2.6);
    box(3, 14, new THREE.Vector3(12, 4, -4), 1.6);
    box(18, 2, new THREE.Vector3(0, 2, 14), 1.2);
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(env, 0.02).texture;
    pm.dispose();
  }
  const sun = new THREE.DirectionalLight('#ffffff', 0);
  sun.position.set(-0.22, 0.55, 0.32);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {left: -0.15, right: 0.15, top: 0.15, bottom: -0.15, near: 0.05, far: 2});
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.bias = -0.0003;
  sun.target.position.copy(TARGET);
  const hemi = new THREE.HemisphereLight('#ffffff', '#cfd0d3', 0);
  scene.add(sun, sun.target, hemi);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShadowMaterial({color: '#5d636c', opacity: 0, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8}));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const gltf = await new Promise((ok, bad) => new GLTFLoader().parse(decode(glbB64), '', ok, bad));
  const meshes = [];
  const skinGeos = [];
  const shellGeos = [];
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    if (SKIN.includes(o.name)) skinGeos.push(o.geometry);
    if (o.name === 'front' || o.name === 'rear') shellGeos.push(o.geometry);
    const spec = MAT[o.name] || INNER;
    const mat = new THREE.MeshStandardMaterial({metalness: 0, ...spec, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 2});
    const smooth = o.geometry.clone();
    smooth.computeVertexNormals();
    const m = new THREE.Mesh(smooth, mat);
    m.castShadow = true;
    m.receiveShadow = false;
    m.userData.target = new THREE.Color(spec.color);
    meshes.push(m);
    scene.add(m);
  });

  const camera = new THREE.PerspectiveCamera(26, 9 / 16, 0.01, 10);
  const eye = camPos(SKETCH_CAM);
  camera.position.copy(eye);
  camera.lookAt(TARGET);
  camera.updateMatrixWorld();
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);

  const strokes = sketchStrokes(skinGeos, eye);
  const mkLines = (segs, width, opacity, depthTest) => {
    const g = new LineSegmentsGeometry();
    g.setPositions(segs);
    const m = new LineMaterial({color: INK, linewidth: width, transparent: true, opacity, depthTest, depthWrite: false});
    const l = new LineSegments2(g, m);
    l.renderOrder = 2;
    scene.add(l);
    const cum = new Float32Array(segs.length / 6);
    let acc = 0;
    for (let i = 0; i < cum.length; i++) {
      acc += Math.hypot(segs[6 * i + 3] - segs[6 * i], segs[6 * i + 4] - segs[6 * i + 1], segs[6 * i + 5] - segs[6 * i + 2]);
      cum[i] = acc;
    }
    return {l, g, m, cum, total: acc, base: opacity};
  };
  const main = mkLines(toSegments(strokes, right, up, 0.00012, 7), 3.2, 0.92, true);
  const ghost = mkLines(toSegments(strokes, right, up, 0.0003, 19), 1.5, 0.34, true);
  const form = mkLines(formLines(shellGeos, [12, 26, 40, 54, 68, 82, 94].map((y) => y / 1000), TARGET), 1.5, 0.3, true);

  // 构图辅助线：包围盒的 12 条边，两端略出头，像起稿时的透视框
  const bb = new THREE.Box3();
  for (const m of meshes) bb.expandByObject(m);
  const guideSegs = [];
  {
    const c = [];
    for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) c.push(new THREE.Vector3(x, y, z));
    const pairs = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]];
    const axis = [[new THREE.Vector3((bb.min.x + bb.max.x) / 2, bb.min.y, (bb.min.z + bb.max.z) / 2), new THREE.Vector3((bb.min.x + bb.max.x) / 2, bb.max.y, (bb.min.z + bb.max.z) / 2)]];
    for (const [i, j] of pairs) axis.push([c[i], c[j]]);
    for (const [p, q] of axis) {
      const d = q.clone().sub(p).multiplyScalar(0.06);
      const a = p.clone().sub(d);
      const b = q.clone().add(d);
      guideSegs.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  const guides = mkLines(guideSegs, 1.3, 0.28, false);

  const ui = document.createElement('div');
  ui.style.cssText = 'position:fixed;inset:0;pointer-events:none;font-family:"PingFang SC","Hiragino Sans GB",sans-serif;';
  ui.innerHTML = `<div id="s1" style="position:absolute;left:0;right:0;bottom:170px;text-align:center;font-size:52px;font-weight:600;color:#2a2b2e">线稿</div>
    <div id="s2" style="position:absolute;left:0;right:0;bottom:170px;text-align:center;font-size:52px;font-weight:600;color:#2a2b2e">工业设计</div>
    <div id="foot" style="position:absolute;left:0;right:0;bottom:96px;text-align:center;font-size:30px;color:#8a8d92;letter-spacing:2px">第一版 · CAD 渲染，非实拍</div>`;
  document.body.appendChild(ui);
  const s1 = ui.querySelector('#s1');
  const s2 = ui.querySelector('#s2');
  const foot = ui.querySelector('#foot');

  const size = {w: 1080, h: 1920};
  const resize = () => {
    size.w = innerWidth;
    size.h = innerHeight;
    renderer.setPixelRatio(devicePixelRatio || 1);
    renderer.setSize(size.w, size.h, false);
    camera.aspect = size.w / size.h;
    camera.updateProjectionMatrix();
    for (const L of [main, ghost, guides, form]) L.m.resolution.set(size.w, size.h);
  };
  resize();

  const reveal = (L, p, fade) => {
    const goal = clamp01(p) * L.total;
    let lo = 0, hi = L.cum.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (L.cum[mid] <= goal) lo = mid + 1;
      else hi = mid;
    }
    L.g.instanceCount = p >= 1 ? L.cum.length : lo;
    L.m.opacity = L.base * fade;
    L.l.visible = fade > 0.001 && L.g.instanceCount > 0;
  };
  const col = new THREE.Color();

  return {
    resize,
    render(t) {
      const pg = prog(t, T.guides[0], T.guides[1], (x) => x);
      const pd = prog(t, T.draw[0], T.draw[1], (x) => clamp01(x));
      const k = prog(t, T.shade[0], T.shade[1], easeInOutCubic);
      reveal(guides, pg, 1 - prog(t, T.guidesOut[0], T.guidesOut[1], easeInOutCubic));
      const lf = 1 - prog(t, T.linesOut[0], T.linesOut[1], easeInOutCubic);
      reveal(main, pd, lf);
      reveal(ghost, pd, lf);
      reveal(form, prog(t, T.form[0], T.form[1], (x) => clamp01(x)), lf);

      for (const m of meshes) {
        m.material.color.copy(col.copy(PAPER).lerp(m.userData.target, k));
        m.material.emissive.copy(PAPER).multiplyScalar(1 - k);
        m.material.envMapIntensity = 1;
      }
      scene.environmentIntensity = 0.55 * k;
      sun.intensity = 2.1 * k;
      hemi.intensity = 0.45 * k;
      floor.material.opacity = 0.24 * k;

      const turn = prog(t, T.turn[0], T.turn[1], easeInOutCubic);
      const cam = {az: SKETCH_CAM.az + 20 * turn, el: SKETCH_CAM.el + 3 * turn, dist: SKETCH_CAM.dist};
      camera.position.copy(camPos(cam));
      camera.lookAt(TARGET);
      camera.updateMatrixWorld();
      renderer.render(scene, camera);

      const a1 = clamp01((t - 0.4) / 0.4) * (1 - prog(t, 3.8, 4.2, easeInOutCubic));
      const a2 = prog(t, 4.3, 4.8, easeInOutCubic);
      s1.style.opacity = a1;
      s2.style.opacity = a2;
      foot.style.opacity = a2;
      return {};
    },
  };
});
