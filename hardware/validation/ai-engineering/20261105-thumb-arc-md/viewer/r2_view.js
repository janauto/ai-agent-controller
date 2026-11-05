import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const D = window.__R2;               // {A:{...}, B:{...}}，由构建脚本注入
const stage = document.getElementById('stage');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.VSMShadowMap;
stage.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#e7e3e0');
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.55;

const camera = new THREE.PerspectiveCamera(24, 1, 1, 2000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
const TARGET = new THREE.Vector3(15, 56, 1);
controls.target.copy(TARGET);

const key = new THREE.DirectionalLight('#fffaf2', 2.2);
key.position.set(-90, 180, 140);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -90, right: 90, top: 160, bottom: -40, near: 10, far: 500 });
key.shadow.radius = 12; key.shadow.blurSamples = 20;
scene.add(key);
const fill = new THREE.DirectionalLight('#f0f2ff', 0.5); fill.position.set(140, 60, -80); scene.add(fill);
scene.add(new THREE.HemisphereLight('#ffffff', '#cfc8c2', 0.35));

const floor = new THREE.Mesh(new THREE.PlaneGeometry(800, 800), new THREE.ShadowMaterial({ opacity: 0.16 }));
floor.rotation.x = -Math.PI / 2; floor.position.y = -7.05; floor.receiveShadow = true; scene.add(floor);

function b64(s, T) { const bin = atob(s); const u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new T(u.buffer); }

const zebraMat = new THREE.ShaderMaterial({
  uniforms: { freq: { value: 5.0 } },
  vertexShader: `varying vec3 vN; varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.0); vW=w.xyz; vN=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*viewMatrix*w; }`,
  fragmentShader: `uniform float freq; varying vec3 vN; varying vec3 vW; void main(){ vec3 V=normalize(vW-cameraPosition); vec3 R=reflect(V,normalize(vN)); float s=step(0.5,fract(R.y*freq*0.5+0.5)); gl_FragColor=vec4(vec3(mix(0.08,0.97,s)),1.0); }`,
});

const groups = {};
const VKEYS = Object.keys(D);
const VLABEL = { P1: '智慧呆毛 P1（按参考图三视角重建）', M1: '智慧呆毛 M1（整机即呆毛）', D1: '智慧呆脑 D1（原生设计）', R4: 'R4 设计元素组合（当前）', R3: 'R3 理念初版', B: 'R2 照图拟合版', A: 'R2-A 头帽独立' };
const VNOTE = { P1: '按参考图「智慧呆毛」三个视角（主视、暗底视、背视）联合重建的三维形体：一个形体配三台相机同时对齐三张图的外轮廓；头部截面向右上倾斜；拇指弧、唇边、背键在三维里拟合到图上。', M1: '一撮呆毛：发根落地，发干握持，发梢向右后上方翘弯；截面沿弯曲脊线排布；拇指弧=与发束平行的高光线；L/R 在上部正面最饱满处。', D1: '原生设计：头部「脑」超椭球前倾右歪 + 直内芯握持身 + 颈部光滑融合；拇指弧=斜平面交线（平面分模），微笑唇边=脸平面交线，中缝=竖直平面。', R4: '身体截面场 + 后扫顶面（柔方肩，非穹顶）+ 承托脚跟 + 唇边眉骨；直内芯；拇指弧自键下沿起笔沿右侧浅弧前探。', R3: '直内芯、柔方肩面、低位前向 L/R、拇指弧自键下沿起笔；肩宽≈42 腰宽≈33。', B: '上一版：照图片轮廓拟合，偏香蕉弯、大头。', A: '' };
const vb = document.getElementById('vbtn');
for (const v of VKEYS) { const b = document.createElement('button'); b.dataset.v = v; b.textContent = VLABEL[v] || v; vb.appendChild(b); }
for (const v of VKEYS) {
  const g = new THREE.Group(); g.visible = false; scene.add(g);
  const meshes = [];
  for (const p of D[v].parts) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(b64(p.pos, Float32Array), 3));
    geo.setIndex(new THREE.BufferAttribute(b64(p.idx, Uint32Array), 1));
    geo.computeVertexNormals();
    const col = /grey|VOICE|DRAW/.test(p.name) ? '#8e8b87' : p.color;
    const mat = new THREE.MeshPhysicalMaterial({ color: col, roughness: 0.62, metalness: 0, sheen: 0.25, sheenRoughness: 0.8,
      polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
    const m = new THREE.Mesh(geo, mat); m.castShadow = true; m.receiveShadow = true; m.userData = { label: p.label, mat };
    g.add(m); meshes.push(m);
  }
  const segs = [];
  for (const pl of D[v].seams) for (let i = 0; i < pl.length - 1; i++) segs.push(...pl[i], ...pl[i + 1]);
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(segs, 3));
  const lines = new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: '#4a4744', transparent: true, opacity: 0.85 }));
  g.add(lines);
  groups[v] = { g, meshes, lines, size: D[v].size };
}

const state = { v: VKEYS[0], zebra: false, seams: true };
const VIEWS = {   // 方向向量（相机相对目标），与 V18 渲染图的视角近似对应
  hero: [0.453, 0.423, 0.785], back: [0.53, 0.18, -0.85], left: [-0.87, 0.22, 0.5], front: [0, 0.12, 1], right: [1, 0.12, 0], top: [0.2, 1, 0.35],
};
function setView(name) {
  const d = new THREE.Vector3(...VIEWS[name]).normalize();
  camera.position.copy(TARGET).addScaledVector(d, 430); controls.target.copy(TARGET); controls.update();
}
function apply() {
  for (const v of VKEYS) groups[v].g.visible = v === state.v;
  { const bb = new THREE.Box3().setFromObject(groups[state.v].g); floor.position.y = bb.min.y - 0.05; }
  document.getElementById('vnote').textContent = VNOTE[state.v] || '';
  const G = groups[state.v];
  for (const m of G.meshes) m.material = state.zebra ? zebraMat : m.userData.mat;
  G.lines.visible = state.seams;
  document.getElementById('size').textContent = `外形 ${G.size[0]} × ${G.size[1]} × ${G.size[2]} mm`;
  document.querySelectorAll('[data-v]').forEach(b => b.classList.toggle('on', b.dataset.v === state.v));
  document.getElementById('zebra').classList.toggle('on', state.zebra);
  document.getElementById('seams').classList.toggle('on', state.seams);
}
document.querySelectorAll('[data-v]').forEach(b => b.onclick = () => { state.v = b.dataset.v; apply(); });
document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => setView(b.dataset.view));
document.getElementById('zebra').onclick = () => { state.zebra = !state.zebra; apply(); };
document.getElementById('seams').onclick = () => { state.seams = !state.seams; apply(); };

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize); resize();
setView('hero'); apply();
(function loop() { controls.update(); renderer.render(scene, camera); requestAnimationFrame(loop); })();
function setCam(yaw, pitch, roll, D, fovDeg, tgt) {   // 与 fit3.project 同一约定：相机在目标沿 (sin yaw·cos pitch, sin pitch, cos yaw·cos pitch) 方向 D 处
  const T = new THREE.Vector3(...(tgt || [14, 57, 0])); const y = yaw * Math.PI / 180, p = pitch * Math.PI / 180;
  camera.position.set(T.x + D * Math.sin(y) * Math.cos(p), T.y + D * Math.sin(p), T.z + D * Math.cos(y) * Math.cos(p));
  camera.fov = fovDeg; camera.updateProjectionMatrix(); controls.target.copy(T); camera.up.set(0, 1, 0); controls.update();
  const f = new THREE.Vector3().subVectors(T, camera.position).normalize(); camera.up.set(0, 1, 0).applyAxisAngle(f, -roll * Math.PI / 180); camera.lookAt(T);
}
window.__review = { zebraMat, setView, setCam, camera, renderer, scene, set: (o) => { Object.assign(state, o); apply(); }, ready: true };
document.getElementById('loading').remove();
