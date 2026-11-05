import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { disposeProductGroup } from './variant-preview.js';

const WIDTH = 1800, HEIGHT = 1200;
const VIEWS = [
  { label: '正视图', english: 'FRONT', direction: [0, 0, 1], up: [0, 1, 0] },
  { label: '后视图', english: 'REAR', direction: [0, 0, -1], up: [0, 1, 0] },
  { label: '左视图', english: 'LEFT', direction: [-1, 0, 0], up: [0, 1, 0] },
  { label: '右视图', english: 'RIGHT', direction: [1, 0, 0], up: [0, 1, 0] },
  // Match the live viewer's reference-image orientation: R appears at the
  // upper left of the top view and the nearer L at the lower right.
  { label: '俯视图', english: 'TOP', direction: [0, 1, 0], up: [1, 0, 0] },
  { label: '仰视图', english: 'BOTTOM', direction: [0, -1, 0], up: [-1, 0, 0] },
];
const FONT = '"PingFang SC", "Microsoft YaHei", Arial, sans-serif';
const TILE = { width: 564, height: 510, gap: 18, left: 36, top: 100 };
const RENDER = { width: 536, height: 434, left: 14, top: 61 };

function labelBoard(context) {
  context.clearRect(0, 0, WIDTH, HEIGHT);
  context.fillStyle = '#f2f3f0';
  context.fillRect(0, 0, WIDTH, HEIGHT);
  context.fillStyle = '#202b2a';
  context.font = `600 31px ${FONT}`;
  context.fillText('AI CODING CONTROLLER', 36, 47);
  context.font = `500 21px ${FONT}`;
  context.fillStyle = '#65726b';
  context.fillText('背键版 C · 同一模型六视图', 37, 78);
  context.textAlign = 'right';
  context.font = `400 19px ${FONT}`;
  context.fillText('正交投影 · 相同比例', WIDTH - 36, 53);
  context.textAlign = 'left';
  VIEWS.forEach((view, index) => {
    const x = TILE.left + (index % 3) * (TILE.width + TILE.gap);
    const y = TILE.top + Math.floor(index / 3) * (TILE.height + TILE.gap);
    context.fillStyle = '#fbfcfa';
    context.fillRect(x, y, TILE.width, TILE.height);
    context.strokeStyle = '#d9dfd8';
    context.lineWidth = 1;
    context.strokeRect(x + 0.5, y + 0.5, TILE.width - 1, TILE.height - 1);
    context.fillStyle = '#263431';
    context.font = `500 23px ${FONT}`;
    context.fillText(view.label, x + 22, y + 37);
    context.fillStyle = '#7b8780';
    context.font = `400 16px ${FONT}`;
    context.fillText(view.english, x + 105, y + 36);
    context.textAlign = 'right';
    context.font = `400 15px ${FONT}`;
    context.fillText(String(index + 1).padStart(2, '0'), x + TILE.width - 22, y + 36);
    context.textAlign = 'left';
  });
  context.fillStyle = '#65726b';
  context.font = `400 19px ${FONT}`;
  context.fillText('同一三维模型 · 背键版 C · 概念', 36, HEIGHT - 25);
}

function createLocalEnvironment(renderer, environment) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  let studio;
  try {
    // Image-backed source textures can be uploaded in this renderer. A main
    // renderer's PMREM/render-target texture cannot be shared across contexts.
    if (environment?.isTexture && !environment.isRenderTargetTexture) {
      if (environment.isCubeTexture) return pmrem.fromCubemap(environment);
      if ([THREE.EquirectangularReflectionMapping, THREE.EquirectangularRefractionMapping]
        .includes(environment.mapping)) return pmrem.fromEquirectangular(environment);
    }
    studio = new RoomEnvironment();
    return pmrem.fromScene(studio, 0.04);
  } finally {
    studio?.dispose();
    pmrem.dispose();
  }
}

function boundsCorners(bounds) {
  const points = [];
  for (const x of [bounds.min.x, bounds.max.x]) {
    for (const y of [bounds.min.y, bounds.max.y]) {
      for (const z of [bounds.min.z, bounds.max.z]) points.push(new THREE.Vector3(x, y, z));
    }
  }
  return points;
}

function orientCamera(camera, view, center) {
  camera.position.copy(center).addScaledVector(new THREE.Vector3(...view.direction), 500);
  camera.up.set(...view.up);
  camera.lookAt(center);
  camera.updateMatrixWorld(true);
}

/**
 * Create a PNG-ready six-view board from one fresh, fixed-baseline product.
 * createProduct must return its own disposable product, typically:
 *   () => createReferenceProduct('lower')
 * The optional environment is read only; local PMREM resources are always owned
 * by a separate renderer. The live viewer/camera/model are never modified.
 *
 * Draws immediately into #six-view-canvas (1800×1200).
 * refresh() -> boolean; download() -> Promise<Blob|null>; dispose() -> void.
 * All six views use the same millimetres-per-pixel scale and the same mesh.
 * The caller owns the #download-six-views button and can bind it to download().
 */
export function createSixViewBoard({ createProduct, environment = null } = {}) {
  const canvas = typeof document === 'undefined' ? null : document.querySelector('#six-view-canvas');
  const objectUrls = new Set();
  let disposed = false, rendered = false;

  function refresh() {
    if (disposed || !canvas || typeof createProduct !== 'function') return false;
    const context = canvas.getContext('2d');
    if (!context) return false;
    canvas.width = WIDTH;
    canvas.height = HEIGHT;
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', '背键版 C 的同模型六视图：正视、后视、左视、右视、俯视和仰视。');
    canvas.dataset.renderState = 'rendering';
    delete canvas.dataset.renderError;
    rendered = false;
    labelBoard(context);

    let renderer, scene, product, environmentTarget, backdrop;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
      renderer.setPixelRatio(1);
      renderer.setSize(RENDER.width, RENDER.height, false);
      renderer.setClearColor(0x000000, 0);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 0.96;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      scene = new THREE.Scene();
      environmentTarget = createLocalEnvironment(renderer, environment);
      scene.environment = environmentTarget.texture;
      scene.environmentIntensity = 0.64;
      scene.add(new THREE.HemisphereLight(0xf9f8f2, 0x7c857c, 1.45));

      const key = new THREE.DirectionalLight(0xfff8eb, 2.55);
      key.castShadow = true;
      key.shadow.mapSize.set(2048, 2048);
      key.shadow.camera.left = key.shadow.camera.bottom = -140;
      key.shadow.camera.right = key.shadow.camera.top = 140;
      key.shadow.camera.near = 0.1;
      key.shadow.camera.far = 900;
      key.shadow.bias = -0.0001;
      key.shadow.normalBias = 0.15;
      key.shadow.radius = 4;
      scene.add(key, key.target);
      const fill = new THREE.DirectionalLight(0xf0f6ff, 1.0);
      scene.add(fill, fill.target);

      product = createProduct();
      if (!product?.group?.isObject3D) throw new Error('Product factory did not return a Three.js group.');
      product.setTheme?.('light');
      product.setVoiceOffset?.(0);
      product.setDrawOffset?.(0);
      product.setExplode?.(0);
      product.setXray?.(false);
      for (const id of ['left', 'right', 'voice', 'draw']) product.setPressed?.(id, 0);
      scene.add(product.group);
      product.group.updateMatrixWorld(true);
      const bounds = new THREE.Box3().setFromObject(product.group);
      if (bounds.isEmpty()) throw new Error('Product contains no visible geometry.');
      const center = bounds.getCenter(new THREE.Vector3());
      const corners = boundsCorners(bounds);
      const camera = new THREE.OrthographicCamera(-80, 80, 70, -70, 0.1, 1200);

      // Fit all projections together, never scale individual views differently.
      let maxWidth = 0, maxHeight = 0;
      for (const view of VIEWS) {
        orientCamera(camera, view, center);
        for (const corner of corners) {
          const point = corner.clone().applyMatrix4(camera.matrixWorldInverse);
          maxWidth = Math.max(maxWidth, Math.abs(point.x) * 2);
          maxHeight = Math.max(maxHeight, Math.abs(point.y) * 2);
        }
      }
      const pixelsPerMm = Math.min((RENDER.width - 55) / maxWidth, (RENDER.height - 40) / maxHeight);
      if (!Number.isFinite(pixelsPerMm) || pixelsPerMm <= 0) throw new Error('Product bounds are invalid.');
      camera.left = -RENDER.width / pixelsPerMm / 2;
      camera.right = -camera.left;
      camera.top = RENDER.height / pixelsPerMm / 2;
      camera.bottom = -camera.top;
      camera.updateProjectionMatrix();

      // A neutral studio backdrop receives the mesh's actual shadow. Its plane
      // follows each camera so strict orthographic views retain a soft outline.
      backdrop = new THREE.Mesh(new THREE.PlaneGeometry(500, 500), new THREE.ShadowMaterial({ opacity: 0.12 }));
      backdrop.receiveShadow = true;
      // Keep the technical projections clean; a camera-facing cast shadow
      // creates a displaced silhouette that can be mistaken for model geometry.
      backdrop.visible = false;
      scene.add(backdrop);
      for (const [index, view] of VIEWS.entries()) {
        orientCamera(camera, view, center);
        const direction = new THREE.Vector3(...view.direction);
        const up = new THREE.Vector3(...view.up);
        const right = new THREE.Vector3().crossVectors(up, direction).normalize();
        let depth = 0;
        for (const corner of corners) depth = Math.max(depth, Math.abs(corner.clone().sub(center).dot(direction)));
        backdrop.position.copy(center).addScaledVector(direction, -depth - 3);
        backdrop.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), direction);
        key.position.copy(center).addScaledVector(direction, 350).addScaledVector(right, -55).addScaledVector(up, 75);
        key.target.position.copy(center);
        fill.position.copy(center).addScaledVector(direction, 180).addScaledVector(right, 150).addScaledVector(up, 20);
        fill.target.position.copy(center);
        renderer.render(scene, camera);
        const x = TILE.left + (index % 3) * (TILE.width + TILE.gap) + RENDER.left;
        const y = TILE.top + Math.floor(index / 3) * (TILE.height + TILE.gap) + RENDER.top;
        context.drawImage(renderer.domElement, x, y, RENDER.width, RENDER.height);
      }
      canvas.dataset.renderState = 'ready';
      rendered = true;
      return true;
    } catch (error) {
      canvas.dataset.renderState = 'error';
      canvas.dataset.renderError = String(error?.message || error);
      labelBoard(context);
      context.fillStyle = '#58655f';
      context.font = `400 23px ${FONT}`;
      context.textAlign = 'center';
      context.fillText('暂无法生成六视图，请启用 WebGL 后刷新。', WIDTH / 2, HEIGHT / 2);
      context.textAlign = 'left';
      return false;
    } finally {
      if (product?.group) {
        scene?.remove(product.group);
        try {
          if (typeof product.dispose === 'function') product.dispose();
          else disposeProductGroup(product.group, { preserveTextures: [environment] });
        } catch { /* Continue releasing the independent rendering context. */ }
      }
      backdrop?.geometry.dispose();
      backdrop?.material.dispose();
      if (scene) {
        scene.traverse(object => { object.shadow?.map?.dispose(); object.shadow?.mapPass?.dispose(); });
        scene.environment = null;
        scene.clear();
      }
      try { environmentTarget?.dispose(); } catch { /* A lost context must not prevent cleanup. */ }
      try { renderer?.renderLists.dispose(); } catch { /* Continue releasing resources. */ }
      try { renderer?.dispose(); } catch { /* Continue releasing the context. */ }
      try { renderer?.forceContextLoss(); } catch { /* It may already be released. */ }
    }
  }

  async function download() {
    if (disposed || !canvas) return null;
    if (!rendered && !refresh()) return null;
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!blob || disposed) return null;
    const url = URL.createObjectURL(blob);
    objectUrls.add(url);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'AI键盘-背键版C-同模型六视图.png';
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => { URL.revokeObjectURL(url); objectUrls.delete(url); }, 1500);
    return blob;
  }

  function dispose() {
    disposed = true;
    rendered = false;
    for (const url of objectUrls) URL.revokeObjectURL(url);
    objectUrls.clear();
  }

  refresh();
  return { refresh, download, dispose };
}

export default createSixViewBoard;
