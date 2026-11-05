import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

/**
 * Release resources owned by a product hierarchy. Shared resources are disposed
 * once per call. Environment maps are treated as borrowed and are never freed.
 * Pass other borrowed textures in { preserveTextures: [texture, ...] }.
 * This leaves the hierarchy intact; its owner decides when to detach it.
 */
export function disposeProductGroup(group, { preserveTextures = [] } = {}) {
  const geometries = new Set(), materials = new Set(), textures = new Set();
  const retained = new Set(preserveTextures.filter(Boolean));
  group?.traverse?.(object => {
    if (object.geometry?.dispose) geometries.add(object.geometry);
    const attached = Array.isArray(object.material) ? object.material : [object.material];
    attached.filter(Boolean).forEach(material => materials.add(material));
  });
  // A material can share a texture with another material or reference it through
  // a shader uniform. Inspect both without following arbitrary object graphs.
  const collect = (value, seen = new Set()) => {
    if (!value || typeof value !== 'object' || seen.has(value)) return;
    seen.add(value);
    if (value.isTexture) { textures.add(value); return; }
    if (Array.isArray(value)) value.forEach(item => collect(item, seen));
    else if (Object.getPrototypeOf(value) === Object.prototype) {
      Object.values(value).forEach(item => collect(item, seen));
    }
  };
  materials.forEach(material => {
    if (material.envMap) retained.add(material.envMap);
    for (const [key, value] of Object.entries(material)) {
      if (key !== 'envMap' && value?.isTexture) textures.add(value);
    }
    if (material.uniforms) collect(material.uniforms);
  });
  const safelyDispose = resource => { try { resource.dispose(); } catch { /* Keep releasing siblings. */ } };
  geometries.forEach(safelyDispose);
  materials.forEach(safelyDispose);
  textures.forEach(texture => { if (!retained.has(texture)) safelyDispose(texture); });
  return {
    geometries: geometries.size,
    materials: materials.size,
    textures: [...textures].filter(texture => !retained.has(texture)).length,
  };
}

function frameProduct(group, camera, aspect) {
  group.updateMatrixWorld(true);
  const bounds = new THREE.Box3().setFromObject(group);
  if (bounds.isEmpty()) throw new Error('Variant contains no visible geometry.');
  const center = bounds.getCenter(new THREE.Vector3());
  // Show the +Z finger face, +X flank, and the diagonal thumb deck together.
  camera.position.copy(center).add(new THREE.Vector3(-155, 110, 230));
  camera.up.set(0, 1, 0);
  camera.lookAt(center);
  camera.updateMatrixWorld(true);
  let halfWidth = 0, halfHeight = 0;
  for (const x of [bounds.min.x, bounds.max.x]) {
    for (const y of [bounds.min.y, bounds.max.y]) {
      for (const z of [bounds.min.z, bounds.max.z]) {
        const p = new THREE.Vector3(x, y, z).applyMatrix4(camera.matrixWorldInverse);
        halfWidth = Math.max(halfWidth, Math.abs(p.x));
        halfHeight = Math.max(halfHeight, Math.abs(p.y));
      }
    }
  }
  const height = Math.max(halfHeight, halfWidth / aspect, 1) * 1.10;
  camera.left = -height * aspect;
  camera.right = height * aspect;
  camera.top = height;
  camera.bottom = -height;
  camera.updateProjectionMatrix();
}

/**
 * Render the actual product meshes into matching img[data-variant-preview] nodes.
 * variants: [{ id: string, create: () => { group: THREE.Object3D, ... } }].
 * environment: optional borrowed image-backed THREE.Texture. GPU render-target
 * textures cannot cross renderer contexts, so a local studio PMREM is used when
 * given the main scene's PMREM, or when no environment is supplied.
 * Synchronous; returns true only when every requested existing image rendered.
 * Every created product and the temporary WebGL context are released immediately.
 * Missing WebGL or a failed variant hides its image, preserving the card's text.
 */
export function createVariantPreviews(variants, environment = null) {
  if (typeof document === 'undefined' || !Array.isArray(variants)) return false;
  const images = [...document.querySelectorAll('img[data-variant-preview]')];
  const jobs = variants.map(variant => ({
    variant,
    images: images.filter(img => variant && img.dataset.variantPreview === String(variant.id)),
  })).filter(job => job.images.length);
  if (!jobs.length) return false;
  const hide = list => list.forEach(img => { img.hidden = true; img.removeAttribute('src'); });
  let renderer, scene, environmentTarget;
  let successful = true;
  try {
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
    renderer.setPixelRatio(2);
    renderer.setSize(300, 240, false);
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.94;
    scene = new THREE.Scene();
    if (environment?.isTexture && !environment.isRenderTargetTexture) {
      scene.environment = environment;
    } else {
      const studio = new RoomEnvironment();
      const pmrem = new THREE.PMREMGenerator(renderer);
      try {
        environmentTarget = pmrem.fromScene(studio, 0.04);
        scene.environment = environmentTarget.texture;
      } finally {
        studio.dispose();
        pmrem.dispose();
      }
    }
    scene.environmentIntensity = 0.65;
    scene.add(new THREE.HemisphereLight(0xf8f5eb, 0x6b7770, 1.35));
    const key = new THREE.DirectionalLight(0xfff1df, 2.7);
    key.position.set(90, 200, 180);
    scene.add(key);
    const fill = new THREE.DirectionalLight(0xe5edf2, 1.25);
    fill.position.set(-140, 75, 55);
    scene.add(fill);
    const rim = new THREE.DirectionalLight(0xffffff, 1.6);
    rim.position.set(80, 130, -150);
    scene.add(rim);
    const camera = new THREE.OrthographicCamera(-80, 80, 64, -64, 0.1, 1200);
    for (const { variant, images: targets } of jobs) {
      let product;
      try {
        product = variant.create();
        if (!product?.group?.isObject3D) throw new Error('Variant factory must return a product group.');
        scene.add(product.group);
        frameProduct(product.group, camera, 300 / 240);
        renderer.render(scene, camera);
        const dataUrl = renderer.domElement.toDataURL('image/png');
        targets.forEach(img => {
          img.src = dataUrl;
          img.width = 300;
          img.height = 240;
          img.hidden = false;
        });
      } catch {
        successful = false;
        hide(targets);
      } finally {
        if (product?.group) {
          scene.remove(product.group);
          disposeProductGroup(product.group, { preserveTextures: [environment] });
        }
      }
    }
  } catch {
    successful = false;
    jobs.forEach(job => hide(job.images));
  } finally {
    // The optional environment belongs to the main renderer. Clearing this
    // reference does not release it or any render target that owns it.
    if (scene) { scene.environment = null; scene.clear(); }
    try { environmentTarget?.dispose(); } catch { /* Rendering may have lost its context. */ }
    try { renderer?.renderLists.dispose(); } catch { /* Continue releasing the context. */ }
    try { renderer?.dispose(); } catch { /* A missing WebGL context is non-fatal. */ }
    try { renderer?.forceContextLoss(); } catch { /* The browser may already have released it. */ }
  }
  return successful;
}
