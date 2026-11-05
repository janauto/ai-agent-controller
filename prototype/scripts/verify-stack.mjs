import assert from 'node:assert/strict';
import * as THREE from 'three';
import { OBB } from 'three/addons/math/OBB.js';
import { createReferenceProduct } from '../src/reference-product.js';
import { createInternalStack } from '../src/internal-stack.js';

// This checks the coarse packaging model, not manufactured parts. Distances
// below are sampled from electronic part envelopes to the current outer mesh,
// minus an assumed wall thickness. They are not tolerances or DFM approval.
const ASSUMED_WALL_MM = 1.5;
const REQUIRED_NET_CLEARANCE_MM = 1;
const CONTACT_TOLERANCE_MM = 0.02;
const quantize = n => Math.round(n * 10000);
const pointKey = point => [point.x, point.y, point.z].map(quantize).join(',');

function finiteGeometry(group) {
  let geometryObjects = 0, meshes = 0, vertices = 0;
  group.updateMatrixWorld(true);
  group.traverse(object => {
    assert.ok(object.matrixWorld.elements.every(Number.isFinite), `Non-finite transform: ${object.name}`);
    if (!object.geometry) return;
    geometryObjects += 1;
    if (object.isMesh) meshes += 1;
    for (const [name, attribute] of Object.entries(object.geometry.attributes)) {
      assert.ok([...attribute.array].every(Number.isFinite), `Non-finite ${name}: ${object.name}`);
    }
    const positions = object.geometry.attributes.position;
    assert.ok(positions?.count > 0, `Missing positions: ${object.name}`);
    vertices += positions.count;
    if (object.geometry.index) {
      assert.ok([...object.geometry.index.array].every(index => Number.isInteger(index)
        && index >= 0 && index < positions.count), `Invalid triangle index: ${object.name}`);
    }
  });
  return { geometryObjects, meshes, vertices };
}

function outerEnvelope(product) {
  const source = product.packagingEnvelope;
  assert.ok(source?.isObject3D, 'Packaging checks require the closed, unperforated housing envelope');
  const meshes = [];
  source.traverse(object => { if (object.isMesh) meshes.push(object); });
  assert.ok(meshes.length, 'The closed housing envelope must contain meshes');
  source.updateMatrixWorld(true);
  const facets = new Map();
  for (const mesh of meshes) {
    const geometry = mesh.geometry;
    const positions = geometry.attributes.position;
    const indices = geometry.index?.array;
    const count = indices?.length ?? positions.count;
    for (let i = 0; i < count; i += 3) {
      const points = [0, 1, 2].map(offset => new THREE.Vector3()
        .fromBufferAttribute(positions, indices ? indices[i + offset] : i + offset)
        .applyMatrix4(mesh.matrixWorld));
      const triangle = new THREE.Triangle(...points);
      if (triangle.getArea() < 1e-9) continue;
      const key = points.map(pointKey).sort().join('|');
      if (facets.has(key)) facets.get(key).count += 1;
      else facets.set(key, { triangle, count: 1 });
    }
  }
  // Main-body top and cap-bottom share a closure plane. Cancel coincident
  // triangles instead of incorrectly treating that internal seam as a wall.
  const exterior = [...facets.values()].filter(facet => facet.count % 2 === 1).map(facet => facet.triangle);
  const removedInternalTriangles = [...facets.values()]
    .reduce((sum, facet) => sum + facet.count - (facet.count % 2), 0);
  assert.ok(exterior.length > 100, 'Outer envelope must contain surface triangles');
  const data = exterior.flatMap(triangle => [...triangle.a.toArray(), ...triangle.b.toArray(), ...triangle.c.toArray()]);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(data, 3));
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ side: THREE.DoubleSide }));
  mesh.updateMatrixWorld(true);
  const records = exterior.map(triangle => ({ triangle, box: new THREE.Box3().setFromPoints([triangle.a, triangle.b, triangle.c]) }));
  const ray = new THREE.Raycaster();
  const rayDirection = new THREE.Vector3(1, 0.371, 0.137).normalize();
  const closest = new THREE.Vector3();
  return {
    triangleCount: exterior.length, removedInternalTriangles,
    contains(point) {
      ray.set(point, rayDirection);
      const hits = ray.intersectObject(mesh, false);
      const distances = [];
      for (const hit of hits) {
        if (!distances.length || Math.abs(hit.distance - distances.at(-1)) > 1e-4) distances.push(hit.distance);
      }
      return distances.length % 2 === 1;
    },
    distance(point) {
      let squared = Infinity;
      for (const { triangle, box } of records) {
        const dx = Math.max(box.min.x - point.x, 0, point.x - box.max.x);
        const dy = Math.max(box.min.y - point.y, 0, point.y - box.max.y);
        const dz = Math.max(box.min.z - point.z, 0, point.z - box.max.z);
        if (dx * dx + dy * dy + dz * dz >= squared) continue;
        triangle.closestPointToPoint(point, closest);
        squared = Math.min(squared, closest.distanceToSquared(point));
      }
      return Math.sqrt(squared);
    },
    dispose() { geometry.dispose(); mesh.material.dispose(); },
  };
}

function partBox(part) {
  assert.ok(part.object?.isMesh, `Part ${part.id} must expose its actual mesh`);
  part.object.geometry.computeBoundingBox();
  part.object.updateWorldMatrix(true, false);
  return new OBB().fromBox3(part.object.geometry.boundingBox).applyMatrix4(part.object.matrixWorld);
}

function envelopeSamples(part) {
  const box = part.object.geometry.boundingBox;
  const points = [];
  // 98 boundary samples per box: corners, edges and face interiors. Mid-height
  // samples catch the narrowed neck that corner-only checks can miss.
  for (let x = 0; x <= 4; x += 1) for (let y = 0; y <= 4; y += 1) for (let z = 0; z <= 4; z += 1) {
    if ([x, y, z].every(value => value > 0 && value < 4)) continue;
    points.push(new THREE.Vector3(
      THREE.MathUtils.lerp(box.min.x, box.max.x, x / 4),
      THREE.MathUtils.lerp(box.min.y, box.max.y, y / 4),
      THREE.MathUtils.lerp(box.min.z, box.max.z, z / 4),
    ).applyMatrix4(part.object.matrixWorld));
  }
  return points;
}

function assemblySnapshot(stack) {
  stack.group.updateMatrixWorld(true);
  return stack.parts.map(part => ({ id: part.id, transform: [...part.object.matrixWorld.elements] }));
}

function sameAssembly(actual, expected, message) {
  assert.deepEqual(actual.map(part => part.id), expected.map(part => part.id), message);
  actual.forEach((part, index) => {
    assert.ok(part.transform.every((value, axis) => Math.abs(value - expected[index].transform[axis]) < 1e-6),
      `${message}: ${part.id}`);
  });
}

function solidSurfaceEntersBox(part, target) {
  const candidate = partBox(part), keepout = partBox(target);
  keepout.halfSize.subScalar(CONTACT_TOLERANCE_MM / 2);
  if (!candidate.intersectsOBB(keepout, 1e-8)) return false;
  const toTarget = target.object.matrixWorld.clone().invert().multiply(part.object.matrixWorld);
  const localBox = target.object.geometry.boundingBox.clone().expandByScalar(-CONTACT_TOLERANCE_MM / 2);
  const geometry = part.object.geometry, positions = geometry.attributes.position, indices = geometry.index?.array;
  const count = indices?.length ?? positions.count, triangle = new THREE.Triangle();
  for (let i = 0; i < count; i += 3) {
    [triangle.a, triangle.b, triangle.c].forEach((point, offset) => point
      .fromBufferAttribute(positions, indices ? indices[i + offset] : i + offset).applyMatrix4(toTarget));
    if (localBox.intersectsTriangle(triangle)) return true;
  }
  return false;
}

const product = createReferenceProduct('lower');
const stack = createInternalStack();
let envelope;
try {
  assert.ok(stack.group?.isObject3D, 'Stack must expose its group');
  assert.ok(Array.isArray(stack.parts) && stack.parts.length > 0, 'Stack parts must expose metadata and actual meshes');
  assert.ok(stack.modules && Object.keys(stack.modules).length >= 3, 'Stack should expose independently visible modules');
  for (const name of ['setExplode', 'setModuleVisible', 'setControlTargets', 'reset', 'dispose']) assert.equal(typeof stack[name], 'function', `Missing stack.${name}`);
  assert.equal(new Set(stack.parts.map(part => part.id)).size, stack.parts.length, 'Part IDs must be unique');

  stack.reset();
  stack.setControlTargets(product.anchors, product.normals);
  const original = assemblySnapshot(stack);
  const initialVisibility = Object.fromEntries(Object.entries(stack.modules).map(([id, module]) => [id, module.visible]));
  const geometry = finiteGeometry(stack.group);
  const electronics = stack.parts.filter(part => part.criticalElectronic || part.object.userData.criticalElectronic);
  assert.ok(electronics.length >= 5, 'Critical electronics must be explicitly identified');
  const measuredSizes = {};
  for (const [id, expected] of Object.entries({
    'main-pcb': [24, 42, 1], 'ble-module': [18, 19.2, 3.2],
    'voice-tactile-switch': [5.2, 5.2, 1.5], 'draw-tactile-switch': [5.2, 5.2, 1.5],
    'voice-switch-pcb': [9, 9, 0.8], 'draw-switch-pcb': [9, 9, 0.8],
  })) {
    const part = stack.parts.find(value => value.id === id);
    assert.ok(part, `Missing selected hardware envelope ${id}`);
    partBox(part);
    const size = part.object.geometry.boundingBox.getSize(new THREE.Vector3()).toArray();
    measuredSizes[id] = size.map(n => Number(n.toFixed(4)));
    assert.ok(size.every((n, axis) => Math.abs(n - expected[axis]) < 0.005), `${id} no longer matches the selected hardware size`);
  }
  assert.ok(!stack.parts.some(part => /trigger-(?:axle|cam|rotor|bearing|return-spring)|trigger-spring-(?:fixed|moving)-leg/.test(part.id)),
    'The retired hinge, cam and torsion-spring parts must be removed');
  envelope = outerEnvelope(product);
  const margins = [];
  const failures = [];
  for (const part of electronics) {
    partBox(part);
    let minimum = Infinity, outside = 0;
    for (const point of envelopeSamples(part)) {
      if (!envelope.contains(point)) outside += 1;
      minimum = Math.min(minimum, envelope.distance(point));
    }
    if (outside) failures.push(`${part.id}: ${outside} envelope samples lie outside the assembled shell`);
    const net = minimum - ASSUMED_WALL_MM;
    margins.push({ id: part.id, outerDistanceMm: Number(minimum.toFixed(3)), sampledNetClearanceMm: Number(net.toFixed(3)) });
    if (net < REQUIRED_NET_CLEARANCE_MM - 0.01) failures.push(
      `${part.id}: sampled net clearance ${net.toFixed(3)} mm < ${REQUIRED_NET_CLEARANCE_MM} mm (assuming ${ASSUMED_WALL_MM} mm wall)`);
  }

  let testedPairs = 0;
  const deliberateContacts = [];
  for (let i = 0; i < electronics.length; i += 1) for (let j = i + 1; j < electronics.length; j += 1) {
    const a = electronics[i], b = electronics[j];
    const allowedA = a.allowedOverlapWith || a.object.userData.allowedOverlapWith || [];
    const allowedB = b.allowedOverlapWith || b.object.userData.allowedOverlapWith || [];
    if (allowedA.includes(b.id) || allowedB.includes(a.id)) { deliberateContacts.push([a.id, b.id]); continue; }
    const aBox = partBox(a), bBox = partBox(b);
    aBox.halfSize.subScalar(CONTACT_TOLERANCE_MM / 2).max(new THREE.Vector3(0, 0, 0));
    bBox.halfSize.subScalar(CONTACT_TOLERANCE_MM / 2).max(new THREE.Vector3(0, 0, 0));
    if (aBox.intersectsOBB(bBox, 1e-8)) failures.push(`Critical electronics intersect: ${a.id} and ${b.id}`);
    testedPairs += 1;
  }

  // A carrier routed back to the frame must not cross the populated S3 module
  // or the cell. Use actual support triangles after an OBB broad phase, so a
  // hollow bracket is not rejected solely for its empty bounding-box interior.
  const protectedBodies = ['ble-module', 'battery-cell'].map(id => stack.parts.find(part => part.id === id));
  assert.ok(protectedBodies.every(Boolean));
  const supports = stack.parts.filter(part => ['frame', 'trigger', 'drawing'].includes(part.moduleId)
    && part.category === 'support' && !part.criticalElectronic);
  let supportKeepoutChecks = 0;
  for (const pressed of [0, 1]) {
    stack.setTriggerPressed(pressed);
    stack.setDrawPressed(pressed);
    for (const part of supports) for (const target of protectedBodies) {
      if (solidSurfaceEntersBox(part, target)) failures.push(`${part.id} enters ${target.id} at direct-press state ${pressed}`);
      supportKeepoutChecks += 1;
    }
  }
  stack.setTriggerPressed(0);
  stack.setDrawPressed(0);
  sameAssembly(assemblySnapshot(stack), original, 'Support keepout checks must leave the assembly neutral');

  let displaced = 0;
  for (const value of [0.5, 1]) {
    stack.setExplode(value);
    finiteGeometry(stack.group);
    const moved = assemblySnapshot(stack);
    displaced = Math.max(displaced, moved.filter((part, index) => part.transform.some((n, k) => Math.abs(n - original[index].transform[k]) > 0.01)).length);
    stack.setExplode(0);
    sameAssembly(assemblySnapshot(stack), original, 'Collapse must restore assembled transforms');
  }
  assert.ok(displaced >= 3, 'Exploded mode should visibly separate several real parts');
  for (const [id, module] of Object.entries(stack.modules)) {
    const before = Object.fromEntries(Object.entries(stack.modules).map(([key, value]) => [key, value.visible]));
    stack.setModuleVisible(id, false);
    assert.equal(module.visible, false, `${id} did not hide`);
    for (const [otherId, other] of Object.entries(stack.modules)) {
      if (otherId !== id) assert.equal(other.visible, before[otherId], `Hiding ${id} changed ${otherId}`);
    }
    stack.setModuleVisible(id, true);
    assert.equal(module.visible, true, `${id} did not restore`);
  }
  // Both rear controls use the same straight, 0.25 mm tactile actuation.
  // This checks transforms and contact directions, not switch force or life.
  const directPress = [];
  for (const [control, method, stem] of [['voice', 'setTriggerPressed', 'voice-plunger'], ['draw', 'setDrawPressed', 'draw-plunger']]) {
    assert.equal(typeof stack[method], 'function');
    const plunger = stack.parts.find(part => part.id === stem);
    assert.ok(plunger, `Missing moving guide stem: ${stem}`);
    stack.group.updateMatrixWorld(true);
    const restPoint = plunger.object.getWorldPosition(new THREE.Vector3());
    const restRotation = plunger.object.getWorldQuaternion(new THREE.Quaternion());
    const fixed = electronics.map(part => ({ id: part.id, transform: [...part.object.matrixWorld.elements] }));
    for (const amount of [0.5, 1]) {
      stack[method](amount);
      finiteGeometry(stack.group);
      const delta = plunger.object.getWorldPosition(new THREE.Vector3()).sub(restPoint);
      assert.ok(delta.distanceTo(product.normals[control].clone().multiplyScalar(-0.25 * amount)) < 0.005,
        `${control} stem must translate directly inward by ${0.25 * amount} mm`);
      assert.ok(plunger.object.getWorldQuaternion(new THREE.Quaternion()).angleTo(restRotation) < 1e-6,
        `${control} stem must not pivot`);
      sameAssembly(electronics.map(part => ({ id: part.id, transform: [...part.object.matrixWorld.elements] })), fixed,
        `${control} press must leave PCB and switch body stationary`);
    }
    directPress.push({ control, stem, travelMm: 0.25 });
    stack[method](0);
    sameAssembly(assemblySnapshot(stack), original, `${control} release must restore the neutral assembly`);
  }
  for (const offset of [-6, 6]) {
    stack.setControlOffsets?.(offset, -offset);
    stack.setTriggerPressed?.(1);
    stack.setDrawPressed?.(1);
    finiteGeometry(stack.group);
    stack.reset();
    sameAssembly(assemblySnapshot(stack), original, 'Reset must clear pressed states and control offsets');
  }
  stack.setExplode(1);
  for (const id of Object.keys(stack.modules)) stack.setModuleVisible(id, false);
  stack.reset();
  sameAssembly(assemblySnapshot(stack), original, 'Reset must restore all assembled transforms');
  for (const [id, module] of Object.entries(stack.modules)) {
    assert.equal(module.visible, initialVisibility[id], `Reset did not restore ${id} visibility`);
  }
  finiteGeometry(stack.group);

  console.log(JSON.stringify({
    status: failures.length ? 'FAIL' : 'PASS', scope: 'Coarse concept packaging only; not manufacturing verification',
    assumedWallMm: ASSUMED_WALL_MM, requiredSampledNetClearanceMm: REQUIRED_NET_CLEARANCE_MM,
    geometry, exteriorTriangles: envelope.triangleCount, removedInternalClosureTriangles: envelope.removedInternalTriangles,
    criticalElectronics: electronics.length, checkedNonintersectionPairs: testedPairs,
    measuredSizes, directPress, supportKeepoutChecks,
    deliberateContacts,
    intentionalPortPenetrations: stack.parts.filter(part => part.intentionalPortPenetration).map(part => part.id),
    explodedParts: displaced, modules: Object.keys(stack.modules), margins, failures,
    limitations: [
      '98 surface samples per electronic envelope; no proof of continuous minimum clearance',
      'Uniform assumed wall, no real inner shell, ribs, fasteners or manufacturing tolerances',
      'Electronic OBBs plus frame/key-support triangles against S3 and cell; other mating interfaces and wire routing unqualified',
      'Connector mating features intentionally crossing the existing port are listed separately',
      'No battery expansion, connector assembly path, thermal, RF or mechanism life validation',
    ],
  }, null, 2));
  assert.equal(failures.length, 0, failures.join('\n'));
} finally {
  envelope?.dispose();
  stack.dispose?.();
  product.dispose();
}
