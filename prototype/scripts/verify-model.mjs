import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import * as THREE from 'three';
import { createReferenceProduct } from '../src/reference-product.js';
import { createHand } from '../src/hand.js';

// Measured before replacing the protruding trigger. These surface samples
// protect the accepted housing shape while allowing local button apertures.
const ORIGINAL_SHELL_SAMPLES = [
  [0, 40, 14.065209], [0, 82.5, 8.874354], [0, 88, 11.685362],
  [0, 90, 13.002535], [0, 95.5, 18.770738], [0, 97.5, 21.510209],
  [-11, 90, 10.902557], [11, 90, 10.913916],
  [-11, 95.5, 16.081994], [11, 95.5, 16.644121],
];
const OLD_CONTACT_Z = { voice: 23.3, draw: 15.864730 };
const ids = ['reference', 'compact', 'lower'];
const products = ids.map(createReferenceProduct);
const hand = createHand();
const temporaryMaterials = [];

function meshSnapshot(mesh) {
  return {
    name: mesh.name,
    position: [...mesh.geometry.attributes.position.array],
    normal: [...mesh.geometry.attributes.normal.array],
    indices: mesh.geometry.index ? [...mesh.geometry.index.array] : null,
    transform: [...mesh.matrixWorld.elements],
  };
}

function envelopeSnapshot(product) {
  const envelope = product.packagingEnvelope;
  assert.ok(envelope?.isObject3D, 'Expose a closed envelope independently of the perforated visible shell');
  assert.equal(envelope.parent, null, 'The packaging envelope must not cover the visible apertures');
  envelope.updateMatrixWorld(true);
  const result = [];
  envelope.traverse(object => { if (object.isMesh) result.push(meshSnapshot(object)); });
  assert.ok(result.length >= 2, 'Closed shell and cap are both required for the fit envelope');
  return result;
}

function fixedFurniture(product) {
  product.group.updateMatrixWorld(true);
  const result = [];
  product.group.traverse(object => {
    if (object.isMesh && object.userData.fixedEnvelope && object.name !== 'reference-main-shell') result.push(meshSnapshot(object));
  });
  assert.ok(result.length >= 2, 'Deck and palm surfaces remain identifiable');
  return result;
}

function finiteGeometry(group) {
  group.updateMatrixWorld(true);
  group.traverse(object => {
    assert.ok(object.matrixWorld.elements.every(Number.isFinite), `Invalid transform: ${object.name}`);
    if (object.geometry) for (const attribute of Object.values(object.geometry.attributes)) {
      assert.ok([...attribute.array].every(Number.isFinite), `Invalid geometry: ${object.name}`);
    }
  });
}

function rayMesh(original) {
  original.updateWorldMatrix(true, false);
  const material = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  temporaryMaterials.push(material);
  const mesh = new THREE.Mesh(original.geometry, material);
  mesh.matrix.copy(original.matrixWorld);
  mesh.matrixAutoUpdate = false;
  mesh.updateMatrixWorld(true);
  return mesh;
}

const ray = new THREE.Raycaster();
function frontHit(mesh, x, y) {
  ray.set(new THREE.Vector3(x, y, 100), new THREE.Vector3(0, 0, -1));
  return ray.intersectObject(mesh, false)[0];
}

function checkHand(product, thumbControl = 'left') {
  hand.setControlTargets(product.anchors, product.normals);
  hand.setPose(1);
  hand.setContact('right', thumbControl === 'right' ? 1 : 0);
  for (const [digit, control] of [['thumb', thumbControl], ['index', 'voice'], ['ring', 'draw']]) {
    assert.ok(hand.anchors[digit].distanceTo(product.anchors[control]) < 0.1, `Finger pad misses ${control}`);
  }
}

try {
  const envelopeBaseline = envelopeSnapshot(products[0]);
  const furnitureBaseline = fixedFurniture(products[0]);
  for (const product of products) {
    assert.deepEqual(envelopeSnapshot(product), envelopeBaseline, 'Layouts must preserve the closed external housing');
    assert.deepEqual(fixedFurniture(product), furnitureBaseline, 'Layouts must preserve the deck, strap and palm surfaces');
    for (const key of ['left', 'right']) {
      assert.deepEqual([...product.controls[key].geometry.attributes.position.array],
        [...products[0].controls[key].geometry.attributes.position.array], 'Thumb keycaps remain unchanged');
    }
    const neutral = Object.fromEntries(['voice', 'draw'].map(key => [key, product.anchors[key].clone()]));
    checkHand(product);
    checkHand(product, 'right');
    for (const control of ['voice', 'draw']) {
      const rest = product.anchors[control].clone();
      const normal = product.normals[control].clone();
      const rotation = product.controls[control].getWorldQuaternion(new THREE.Quaternion());
      for (const amount of [0.5, 1]) {
        product.setPressed(control, amount);
        assert.ok(product.anchors[control].distanceTo(rest.clone().addScaledVector(normal, -0.25 * amount)) < 0.005,
          `${control} must translate 0.25 mm along the inward surface normal`);
        assert.ok(product.normals[control].distanceTo(normal) < 1e-6, `${control} normal must not rotate during a direct press`);
        assert.ok(product.controls[control].getWorldQuaternion(new THREE.Quaternion()).angleTo(rotation) < 1e-6,
          `${control} cap must not pivot`);
        checkHand(product);
      }
      product.setPressed(control, 0);
      assert.ok(product.anchors[control].distanceTo(rest) < 1e-6, `${control} release must restore its contact`);
    }
    product.setVoiceOffset(5);
    assert.ok(Math.abs(product.anchors.voice.y - neutral.voice.y - 5) < 0.03);
    assert.ok(product.anchors.draw.distanceTo(neutral.draw) < 0.01, 'Voice adjustment must not move the draw key');
    const adjustedVoice = product.anchors.voice.clone();
    product.setDrawOffset(-5);
    assert.ok(Math.abs(product.anchors.draw.y - neutral.draw.y + 5) < 0.15);
    assert.ok(product.anchors.voice.distanceTo(adjustedVoice) < 0.01, 'Draw adjustment must not move voice key');
    assert.deepEqual(envelopeSnapshot(product), envelopeBaseline, 'Key adjustments must preserve the housing envelope');
    assert.deepEqual(fixedFurniture(product), furnitureBaseline, 'Key adjustments must preserve the fixed surfaces');
    checkHand(product);
    finiteGeometry(product.group);
    finiteGeometry(hand.group);
    product.setVoiceOffset(0);
    product.setDrawOffset(0);
  }

  const adopted = products[2];
  const closedShell = rayMesh(adopted.packagingEnvelope.getObjectByName('reference-main-shell'));
  const visibleShell = rayMesh(adopted.group.getObjectByName('reference-main-shell'));
  for (const [x, y, z] of ORIGINAL_SHELL_SAMPLES) {
    const hit = frontHit(closedShell, x, y);
    assert.ok(hit && Math.abs(hit.point.z - z) < 0.04, `Accepted shell silhouette changed at X${x}, Y${y}`);
  }
  const recesses = [];
  for (const [id, y, protrusion, offsets] of [
    ['voice', 90, 1.2, [[0, 0], [-7, 0], [7, 0], [0, -5], [0, 5]]],
    ['draw', 40, 0.6, [[0, 0], [-2, 0], [2, 0], [0, -7], [0, 7]]],
  ]) {
    const cap = rayMesh(adopted.controls[id]);
    assert.ok(Math.abs(adopted.anchors[id].y - y) < 0.03, `${id} must retain its selected finger height`);
    const shellCenter = frontHit(closedShell, 0, y);
    const opening = frontHit(visibleShell, 0, y);
    assert.ok(!opening || opening.point.z < shellCenter.point.z - 5, `${id} needs an actual local shell opening`);
    for (const [x, offset] of offsets) {
      const surface = frontHit(closedShell, x, y + offset);
      const top = frontHit(cap, x, y + offset);
      assert.ok(surface && top, `${id} surface samples must hit its conforming cap`);
      assert.ok(Math.abs(top.point.z - surface.point.z - protrusion) < 0.08,
        `${id} cap must follow the housing surface at X${x}, Y${y + offset}`);
    }
    const inset = OLD_CONTACT_Z[id] - adopted.anchors[id].z;
    assert.ok(inset > (id === 'voice' ? 8.8 : 1.1), `${id} did not move inward enough from the old contact`);
    recesses.push({ id, contact: adopted.anchors[id].toArray(), protrusionZMm: protrusion, insetFromPreviousContactMm: Number(inset.toFixed(3)) });
  }
  assert.ok(!adopted.group.getObjectByName('voice-moving-hinge-ear'), 'Retired moving hinge ears must be removed');
  assert.ok(products[1].anchors.left.distanceTo(products[1].anchors.right)
    < products[0].anchors.left.distanceTo(products[0].anchors.right), 'Compact thumb spacing should remain available');

  const html = readFileSync(new URL('../AI键盘-握持交互原型.html', import.meta.url), 'utf8');
  const scripts = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  new vm.Script(scripts[0][1]);
  assert.ok(html.includes('data:image/png;base64,'));
  assert.ok(html.includes('id="six-view-canvas"'));
  assert.ok(!/<script[^>]+src=|<link[^>]+href=/i.test(html));
  assert.ok(!html.includes('__REFERENCE_IMAGE__'));
  const defaultProduct = createReferenceProduct();
  assert.equal(defaultProduct.metadata.id, 'lower');
  defaultProduct.dispose();
  console.log(JSON.stringify({ status: 'PASS', housing: 'Original closed envelope retained; local openings only',
    actuation: 'Two 0.25 mm direct tactile presses with matching finger-pad contacts', recesses,
    html: 'Self-contained script parsed successfully', scope: 'Concept geometry and interaction validation, not manufacturing approval' }, null, 2));
} finally {
  temporaryMaterials.forEach(material => material.dispose());
  hand.dispose();
  products.forEach(product => product.dispose());
}
