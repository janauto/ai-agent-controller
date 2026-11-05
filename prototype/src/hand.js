import * as THREE from 'three';

// A posed right-hand illustration, in millimetres. This is deliberately a
// geometric study: it is not a body scan, a biomechanical solver, or fitted IK.
const PALM_PIVOT = new THREE.Vector3(0, 52, -31);
const PALM_OFFSET_WEIGHTS = [1, 1, 0.65, 0.25, 0, 0];
// Move the last two controls together so a key relocation preserves the pad's
// terminal tangent. The palm junction and the first finger segment stay fixed.
const CONTROL_TARGET_WEIGHTS = [0, 0, 0.12, 0.44, 1, 1];
const UP = new THREE.Vector3(0, 1, 0);
const v = (p) => new THREE.Vector3(...p);
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, Number(n)));

const DIGITS = {
  index: {
    radius: 8.0, tipRadius: 7.2, nailWidth: 8.1, nailLength: 11.2,
    closed: [[21, 92, -26], [30, 94, -15], [37, 96, 2], [28, 96, 25], [13, 95, 33], [0, 94, 33]],
    open: [[21, 92, -26], [38, 95, -25], [56, 98, -23], [75, 100, -20], [92, 102, -18], [105, 103, -17]],
  },
  middle: {
    radius: 8.4, tipRadius: 7.5, nailWidth: 8.6, nailLength: 12.0,
    closed: [[24, 74, -26], [34, 76, -14], [39, 78, 4], [29, 77, 26], [13, 75, 31], [0, 74, 29]],
    open: [[24, 74, -26], [42, 75, -25], [62, 76, -23], [83, 76, -21], [101, 75, -20], [114, 74, -20]],
  },
  ring: {
    radius: 7.7, tipRadius: 7.0, nailWidth: 7.8, nailLength: 10.8,
    closed: [[23, 54, -26], [33, 54, -14], [37, 55, 3], [28, 55, 25], [13, 54, 31], [0, 53, 30]],
    open: [[23, 54, -26], [39, 53, -26], [58, 51, -25], [77, 49, -25], [93, 47, -24], [105, 45, -23]],
  },
  pinky: {
    radius: 6.4, tipRadius: 5.7, nailWidth: 6.1, nailLength: 8.8,
    closed: [[20, 35, -27], [29, 34, -12], [34, 35, 6], [24, 33, 24], [11, 32, 29], [0, 32, 28]],
    open: [[20, 35, -27], [33, 32, -28], [48, 28, -29], [62, 24, -30], [75, 21, -30], [85, 19, -29]],
  },
  thumb: {
    radius: 11.0, tipRadius: 8.0, nailWidth: 10.2, nailLength: 12.8,
    closed: [[-16, 69, -32], [-27, 82, -27], [-36, 101, -17], [-30, 117, -8], [-20, 124, -8], [-9, 124, -8]],
    // Alternate concept pose: a continuous arch above the key deck, with the
    // terminal finger pad facing down at the R key (9, 119, 7).
    right: [[-16, 69, -32], [-27, 82, -27], [-35, 104, -17], [-28, 128, -6], [-3, 127, 3], [9, 127, 7]],
    open: [[-16, 69, -32], [-30, 81, -32], [-43, 92, -31], [-54, 101, -28], [-63, 107, -24], [-70, 111, -21]],
  },
};

function localPoint(point) {
  return point.clone().sub(PALM_PIVOT);
}

function replaceGeometry(mesh, geometry) {
  mesh.geometry.dispose();
  mesh.geometry = geometry;
}

function catmull(a, b, c, d, t) {
  return 0.5 * ((2 * b) + (-a + c) * t
    + (2 * a - 5 * b + 4 * c - d) * t * t
    + (-a + 3 * b - 3 * c + d) * t * t * t);
}

function indexedSurface(rows, columns, pointAt) {
  const positions = [];
  const indices = [];
  for (let row = 0; row <= rows; row += 1) {
    for (let column = 0; column <= columns; column += 1) {
      const point = pointAt(row / rows, column / columns);
      positions.push(point.x, point.y, point.z);
    }
  }
  for (let row = 0; row < rows; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const a = row * (columns + 1) + column;
      const b = a + columns + 1;
      indices.push(a, b, a + 1, a + 1, b, b + 1);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

function palmGeometry() {
  // One continuous loft joins the palm to the wrist and short forearm, without
  // stacking translucent spheres along their junction.
  // Sections: y, centre x, centre z, x radius, z radius.
  const sections = [
    [-52, -2, -39, 0, 0], [-50, -2, -39, 13.7, 9.5],
    [-36, -1, -37, 14.8, 9.7], [-15, 0, -34, 16.5, 9.3],
    [3, 0, -33, 18, 9.3], [18, -1, -33.5, 21, 10.0],
    [35, -1, -34, 25, 10.9], [55, 0, -34, 27, 10.8],
    [72, 2, -34, 26.4, 10.7], [86, 7, -33, 22.3, 10.0],
    [94, 15, -30, 12.0, 8.3], [98, 19, -28, 0, 0],
  ];
  return indexedSurface(100, 48, (u, w) => {
    const f = u * (sections.length - 1);
    const i = Math.min(Math.floor(f), sections.length - 2);
    const t = f - i;
    const values = [0, 1, 2, 3, 4].map((n) => catmull(
      sections[Math.max(0, i - 1)][n], sections[i][n],
      sections[i + 1][n], sections[Math.min(sections.length - 1, i + 2)][n], t,
    ));
    const angle = w * Math.PI * 2;
    const [y, x, z, rawRx, rawRz] = values;
    const rx = Math.max(0, rawRx);
    const rz = Math.max(0, rawRz);
    // A gently flatter palm-facing surface, with a fuller dorsal silhouette.
    const sine = Math.sin(angle);
    const zShape = sine > 0 ? sine * 0.93 : sine;
    return localPoint(new THREE.Vector3(x + rx * Math.cos(angle), y, z + rz * zShape));
  });
}

function getDorsalFrame(curve, t, grip, isThumb = false, contactNormal = null) {
  const position = curve.getPoint(t);
  // At the endpoint, the exact terminal control direction avoids tiny normal
  // drift from Curve.getTangent's finite-difference sample of the prior segment.
  const tangent = t === 1
    ? curve.points.at(-1).clone().sub(curve.points.at(-2)).normalize()
    : curve.getTangent(t).normalize();
  let normal;
  if (isThumb) {
    normal = new THREE.Vector3(0, Math.sin(grip * Math.PI / 2), -Math.cos(grip * Math.PI / 2));
  } else {
    const closedAngle = Math.atan2(position.x * 0.72, position.z + 2);
    const angle = Math.PI + (closedAngle - Math.PI) * grip;
    normal = new THREE.Vector3(Math.sin(angle), 0, Math.cos(angle));
  }
  if (contactNormal) {
    // Only the distal half blends toward the key surface. At full closure the
    // terminal tangent is rotated into that surface plane by contactPose().
    const blend = THREE.MathUtils.smoothstep(t, 0.48, 1) * grip;
    normal.lerp(contactNormal, blend);
  }
  normal.addScaledVector(tangent, -normal.dot(tangent));
  if (normal.lengthSq() < 0.01) {
    normal.copy(UP).addScaledVector(tangent, -UP.dot(tangent));
  }
  normal.normalize();
  const across = new THREE.Vector3().crossVectors(tangent, normal).normalize();
  return { position, tangent, normal, across };
}

function fingerRadius(t, digit) {
  const taper = digit.radius + (digit.tipRadius - digit.radius) * t;
  // Broad and subtle knuckles instead of separate spherical finger segments.
  const knuckles = 1 + 0.075 * Math.exp(-(((t - 0.39) / 0.07) ** 2))
    + 0.045 * Math.exp(-(((t - 0.72) / 0.065) ** 2));
  return taper * knuckles;
}

function readTarget(point) {
  const values = Array.isArray(point) ? point : [point?.x, point?.y, point?.z];
  return values.length >= 3 && values.slice(0, 3).every(Number.isFinite)
    ? new THREE.Vector3(...values.slice(0, 3)) : null;
}

function contactOffset(digit, closedPoints, target, isThumb = false) {
  const offset = new THREE.Vector3();
  // The dorsal frame depends slightly on the terminal position. Iterating the
  // pad residual, rather than moving a fingertip centre to the key, places the
  // actual illustrated skin contact on the target while retaining its tangent.
  for (let iteration = 0; iteration < 12; iteration += 1) {
    const points = closedPoints.map((point, i) => v(point)
      .addScaledVector(offset, CONTROL_TARGET_WEIGHTS[i]));
    const curve = new THREE.CatmullRomCurve3(points, false, 'centripetal');
    const frame = getDorsalFrame(curve, 1, 1, isThumb);
    const pad = frame.position.clone().addScaledVector(frame.normal, -digit.tipRadius);
    const residual = target.clone().sub(pad);
    offset.add(residual);
    if (residual.lengthSq() < 1e-12) break;
  }
  return offset;
}

function contactPose(digit, closedPoints, target, normal, isThumb = false) {
  if (!normal) {
    const offset = contactOffset(digit, closedPoints, target, isThumb);
    return closedPoints.map((point, i) => v(point)
      .addScaledVector(offset, CONTROL_TARGET_WEIGHTS[i]));
  }
  const basePoints = closedPoints.map(v);
  const baseCurve = new THREE.CatmullRomCurve3(basePoints, false, 'centripetal');
  const baseFrame = getDorsalFrame(baseCurve, 1, 1, isThumb);
  const rotation = new THREE.Quaternion().setFromUnitVectors(baseFrame.normal, normal);
  const tipCentre = target.clone().addScaledVector(normal, digit.tipRadius);
  return basePoints.map((point, i) => {
    const aligned = point.clone().sub(baseFrame.position)
      .applyQuaternion(rotation).add(tipCentre);
    return point.lerp(aligned, CONTROL_TARGET_WEIGHTS[i]);
  });
}

function fingerGeometry(curve, digit, grip, isThumb, contactNormal = null) {
  return indexedSurface(72, 24, (u, w) => {
    // The additional end zones produce rounded caps while preserving t=1 as
    // the defined fingertip centre used by contact anchors.
    const t = clamp((u - 0.045) / 0.91, 0, 1);
    const frame = getDorsalFrame(curve, t, grip, isThumb, contactNormal);
    let radius = fingerRadius(t, digit);
    if (u < 0.045) {
      const angle = (u / 0.045) * Math.PI / 2;
      frame.position.addScaledVector(frame.tangent, -digit.radius * Math.cos(angle) * 0.5);
      radius *= Math.sin(angle);
    } else if (u > 0.955) {
      const angle = ((u - 0.955) / 0.045) * Math.PI / 2;
      frame.position.addScaledVector(frame.tangent, digit.tipRadius * Math.sin(angle) * 0.88);
      radius *= Math.cos(angle);
    }
    const angle = w * Math.PI * 2;
    const point = frame.position
      .addScaledVector(frame.across, Math.cos(angle) * radius * 0.9)
      .addScaledVector(frame.normal, Math.sin(angle) * radius);
    return localPoint(point);
  });
}

function ellipseMesh(material, width, length, depth) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 12), material);
  mesh.scale.set(width / 2, length / 2, depth);
  mesh.renderOrder = 4;
  return mesh;
}

function orientOnSurface(mesh, point, tangent, normal) {
  const across = new THREE.Vector3().crossVectors(tangent, normal).normalize();
  const along = new THREE.Vector3().crossVectors(normal, across).normalize();
  const matrix = new THREE.Matrix4().makeBasis(across, along, normal);
  mesh.quaternion.setFromRotationMatrix(matrix);
  mesh.position.copy(localPoint(point));
}

/**
 * createHand() → { group, anchors, setPose, setOpacity, setScale,
 *                  setContact, setControlTargets, setDrawOffset,
 *                  setPalmOffset, dispose }
 *
 * anchors are persistent THREE.Vector3 values: finger-pad contact points in the
 * product's millimetre coordinate system, including the palm-pivot scale.
 * setControlTargets({left, right, voice, draw}, optionalNormals) takes Vector3 or [x,y,z] key
 * surface positions in the unscaled product millimetre coordinate system.
 * It only adjusts distal finger paths; at full closure and scale 1, pad anchors
 * coincide with those targets. Partial/open poses remain illustrations, not IK.
 * optionalNormals uses the same keys and value formats, with each key's outward
 * surface normal pointing toward the finger. Supplied normals rotate only the
 * distal path/pad; omit a key to retain its normal, or pass null to clear it.
 * Supplying draw makes it the absolute ring target and resets any draw offset.
 * setDrawOffset(mm) subsequently adds +y to that target; do not use it again
 * when passing a product draw anchor that already includes the same offset.
 * setPalmOffset(mm), clamped to -16..6, moves the palm, wrist and thenar along
 * z, blending the finger roots into that position while keeping pad endpoints
 * fixed. This is an illustrative pose adjustment, not fitted joint IK.
 * setContact accepts left/right (animated L/R thumb poses), the original
 * thumb/index/middle/ring/pinky names, and L/R/trigger/draw aliases.
 * Releasing the R key returns the thumb to L. This is a visual reach concept,
 * not an anatomically constrained reach calculation or collision solver.
 */
export function createHand() {
  const group = new THREE.Group();
  group.name = 'Right hand — illustrative ergonomic study';
  const root = new THREE.Group();
  root.position.copy(PALM_PIVOT);
  group.add(root);

  const skin = new THREE.MeshStandardMaterial({
    color: 0xe2aa8d, roughness: 0.78, metalness: 0,
    transparent: true, opacity: 0.42, depthWrite: false,
  });
  const nailMaterial = new THREE.MeshStandardMaterial({
    color: 0xf5d7c8, roughness: 0.39, metalness: 0,
    transparent: true, opacity: 0.72, depthWrite: false,
  });
  const creaseMaterial = new THREE.LineBasicMaterial({
    color: 0x9d6b58, transparent: true, opacity: 0.2, depthWrite: false,
  });
  const palm = new THREE.Mesh(palmGeometry(), skin);
  palm.name = 'Continuous palm, wrist and short forearm';
  palm.renderOrder = 2;
  root.add(palm);

  // Thumb-base muscle volume connects the thumb to the palm's broad surface.
  const thenar = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 24), skin);
  thenar.name = 'Thenar transition';
  thenar.scale.set(12.4, 24.0, 10.1);
  thenar.position.copy(localPoint(v([-18.2, 69, -33.5])));
  const thenarBaseZ = thenar.position.z;
  thenar.rotation.z = -0.2;
  thenar.renderOrder = 2;
  root.add(thenar);

  const anchors = Object.fromEntries(Object.keys(DIGITS).map((id) => [id, new THREE.Vector3()]));
  const rawAnchors = Object.fromEntries(Object.keys(DIGITS).map((id) => [id, new THREE.Vector3()]));
  const fingers = {};
  let grip = 1;
  let opacity = 0.42;
  let handScale = 1;
  let drawOffset = 0;
  let palmOffset = 0;
  let thumbReach = 0;
  let thumbTarget = 0;
  let thumbFrame = 0;
  let thumbPreference = 'left';
  const thumbContacts = { left: 0, right: 0, thumb: 0 };
  const controlTargets = {
    left: v([-9, 116, -8]), right: v([9, 119, 7]),
    voice: v([0, 94, 25]), draw: v([0, 53, 22]),
  };
  const controlNormals = { left: null, right: null, voice: null, draw: null };
  const targetPoses = {
    left: contactPose(DIGITS.thumb, DIGITS.thumb.closed, controlTargets.left, null, true),
    right: contactPose(DIGITS.thumb, DIGITS.thumb.right, controlTargets.right, null, true),
    voice: contactPose(DIGITS.index, DIGITS.index.closed, controlTargets.voice, null),
    draw: contactPose(DIGITS.ring, DIGITS.ring.closed, controlTargets.draw, null),
  };
  let disposed = false;

  Object.entries(DIGITS).forEach(([id, digit]) => {
    const mesh = new THREE.Mesh(new THREE.BufferGeometry(), skin);
    mesh.name = `${id} — connected tapered finger`;
    mesh.renderOrder = 3;
    root.add(mesh);
    const nail = ellipseMesh(nailMaterial, digit.nailWidth, digit.nailLength, 0.65);
    nail.name = `${id} nail`;
    root.add(nail);
    const contactMaterial = new THREE.MeshStandardMaterial({
      color: 0xffb45b, emissive: 0xd96b10, emissiveIntensity: 0.18,
      roughness: 0.8, transparent: true, opacity: 0, depthWrite: false,
    });
    const contact = ellipseMesh(contactMaterial, digit.tipRadius * 1.25, digit.tipRadius * 1.45, 0.32);
    contact.name = `${id} finger-pad contact`;
    contact.renderOrder = 6;
    contact.visible = false;
    root.add(contact);
    const creases = [0.40, 0.70].map((t) => {
      const line = new THREE.Line(new THREE.BufferGeometry(), creaseMaterial);
      line.renderOrder = 5;
      root.add(line);
      return { line, t };
    });
    fingers[id] = { mesh, nail, contact, contactMaterial, creases, amount: 0 };
  });

  function updateAnchors() {
    Object.keys(anchors).forEach((id) => {
      anchors[id].copy(rawAnchors[id]).sub(PALM_PIVOT).multiplyScalar(handScale).add(PALM_PIVOT);
    });
  }

  function updatePose(onlyId = null) {
    if (disposed) return;
    Object.entries(DIGITS).forEach(([id, digit]) => {
      if (onlyId && id !== onlyId) return;
      const finger = fingers[id];
      const isThumb = id === 'thumb';
      let contactNormal = id === 'index' ? controlNormals.voice
        : id === 'ring' ? controlNormals.draw : null;
      if (isThumb && (controlNormals.left || controlNormals.right)) {
        const endpointNormal = (key) => controlNormals[key] || getDorsalFrame(
          new THREE.CatmullRomCurve3(targetPoses[key], false, 'centripetal'), 1, 1, true,
        ).normal;
        contactNormal = endpointNormal('left').clone().lerp(endpointNormal('right'), thumbReach).normalize();
      }
      const points = digit.open.map((point, i) => {
        const closedPoint = v(digit.closed[i]);
        if (isThumb) {
          closedPoint.copy(targetPoses.left[i]).lerp(targetPoses.right[i], thumbReach);
          // Lift the pad over the gap instead of dragging through the deck.
          closedPoint.y += Math.sin(thumbReach * Math.PI) * 4.5 * [0, 0, 0.1, 0.5, 1, 1][i];
        } else if (id === 'index' || id === 'ring') {
          closedPoint.copy(targetPoses[id === 'index' ? 'voice' : 'draw'][i]);
        }
        const result = v(point).lerp(closedPoint, grip);
        // Moving the two root controls together keeps the palm junction and
        // root tangent continuous in both the open and closed concept poses.
        // The last two controls stay fixed, preserving the pad contact frame.
        result.z += palmOffset * PALM_OFFSET_WEIGHTS[i];
        if (id === 'ring') {
          const distalWeight = CONTROL_TARGET_WEIGHTS[i];
          result.y += drawOffset * distalWeight * grip;
        }
        return result;
      });
      const curve = new THREE.CatmullRomCurve3(points, false, 'centripetal');
      replaceGeometry(finger.mesh, fingerGeometry(curve, digit, grip, isThumb, contactNormal));

      const nailFrame = getDorsalFrame(curve, 0.91, grip, isThumb, contactNormal);
      const nailPosition = nailFrame.position.clone().addScaledVector(
        nailFrame.normal, fingerRadius(0.91, digit) * 0.96,
      );
      orientOnSurface(finger.nail, nailPosition, nailFrame.tangent, nailFrame.normal);

      const tipFrame = getDorsalFrame(curve, 1, grip, isThumb, contactNormal);
      const contactPosition = tipFrame.position.clone().addScaledVector(tipFrame.normal, -digit.tipRadius);
      rawAnchors[id].copy(contactPosition);
      orientOnSurface(finger.contact, contactPosition, tipFrame.tangent, tipFrame.normal.clone().negate());

      finger.creases.forEach(({ line, t }) => {
        const frame = getDorsalFrame(curve, t, grip, isThumb, contactNormal);
        const radius = fingerRadius(t, digit) + 0.13;
        const pointsOnSkin = [];
        for (let i = 0; i <= 12; i += 1) {
          const angle = -0.72 + i / 12 * 1.44;
          pointsOnSkin.push(localPoint(frame.position.clone()
            .addScaledVector(frame.normal, Math.cos(angle) * radius)
            .addScaledVector(frame.across, Math.sin(angle) * radius * 0.9)));
        }
        replaceGeometry(line, new THREE.BufferGeometry().setFromPoints(pointsOnSkin));
      });
    });
    updateAnchors();
  }

  function moveThumb(target) {
    if (Math.abs(target - thumbTarget) < 0.0001) return;
    thumbTarget = target;
    if (thumbFrame && globalThis.cancelAnimationFrame) globalThis.cancelAnimationFrame(thumbFrame);
    thumbFrame = 0;
    const reducedMotion = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!globalThis.requestAnimationFrame || reducedMotion) {
      thumbReach = target;
      updatePose('thumb');
      return;
    }
    const from = thumbReach;
    const start = performance.now();
    function step(now) {
      if (disposed) return;
      const t = clamp((now - start) / 160, 0, 1);
      const eased = t * t * (3 - 2 * t);
      thumbReach = from + (target - from) * eased;
      updatePose('thumb');
      thumbFrame = t < 1 ? globalThis.requestAnimationFrame(step) : 0;
    }
    thumbFrame = globalThis.requestAnimationFrame(step);
  }

  function setPose(value) {
    const next = clamp(value, 0, 1);
    if (!Number.isFinite(next)) return;
    if (Math.abs(next - grip) < 0.0001) return;
    grip = next;
    updatePose();
  }

  function setOpacity(value) {
    if (disposed) return;
    const next = clamp(value, 0, 1);
    if (!Number.isFinite(next)) return;
    opacity = next;
    root.visible = opacity > 0;
    skin.opacity = opacity;
    nailMaterial.opacity = Math.min(1, opacity * 1.55 + (opacity > 0 ? 0.06 : 0));
    creaseMaterial.opacity = opacity * 0.46;
    Object.values(fingers).forEach((finger) => {
      finger.contactMaterial.opacity = finger.amount * Math.min(1, opacity * 1.7 + 0.15);
    });
  }

  function setScale(value) {
    if (disposed) return;
    const next = clamp(value, 0.9, 1.1);
    if (!Number.isFinite(next)) return;
    handScale = next;
    root.scale.setScalar(handScale);
    updateAnchors();
  }

  function setContact(id, value = 1) {
    if (disposed) return;
    const aliases = { L: 'left', R: 'right', l: 'left', r: 'right', trigger: 'index', voice: 'index', draw: 'ring' };
    const key = aliases[id] || id;
    const isThumbAction = key === 'left' || key === 'right' || key === 'thumb';
    const finger = fingers[isThumbAction ? 'thumb' : key];
    if (!finger) return;
    let next = clamp(value, 0, 1);
    if (!Number.isFinite(next)) return;
    if (isThumbAction) {
      thumbContacts[key] = next;
      if (key !== 'thumb') {
        if (next > 0) thumbPreference = key;
        else if (thumbPreference === key) thumbPreference = key === 'left' ? 'right' : 'left';
      }
      moveThumb(thumbPreference === 'right' ? thumbContacts.right : 0);
      next = Math.max(thumbContacts.left, thumbContacts.right, thumbContacts.thumb);
    }
    finger.amount = next;
    finger.contact.visible = next > 0.001;
    finger.contactMaterial.opacity = next * Math.min(1, opacity * 1.7 + 0.15);
    finger.contactMaterial.emissiveIntensity = 0.1 + next * 0.3;
  }

  function setDrawOffset(value) {
    if (disposed) return;
    const next = clamp(value, -18, 18);
    if (!Number.isFinite(next) || Math.abs(next - drawOffset) < 0.001) return;
    drawOffset = next;
    updatePose();
  }

  function setControlTargets(values = {}, normals = {}) {
    if (disposed || !values || typeof values !== 'object') return;
    let changed = false;
    for (const id of Object.keys(controlTargets)) {
      const target = readTarget(values[id]);
      let targetChanged = false;
      if (normals && Object.hasOwn(normals, id)) {
        const candidate = normals[id] === null ? null : readTarget(normals[id]);
        const valid = normals[id] === null || (candidate && candidate.lengthSq() > 1e-12);
        if (valid) {
          candidate?.normalize();
          const previous = controlNormals[id];
          if (Boolean(previous) !== Boolean(candidate)
            || (candidate && previous.distanceToSquared(candidate) > 1e-12)) {
            controlNormals[id] = candidate;
            targetChanged = true;
          }
        }
      }
      // An absolute draw anchor supersedes legacy relative adjustment, even
      // when its coordinate is unchanged (e.g. switching layout after a drag).
      if (target && id === 'draw' && drawOffset !== 0) {
        drawOffset = 0;
        changed = true;
      }
      if (target && target.distanceToSquared(controlTargets[id]) >= 1e-12) {
        controlTargets[id].copy(target);
        targetChanged = true;
      }
      if (!targetChanged) continue;
      const digit = id === 'left' || id === 'right' ? DIGITS.thumb
        : DIGITS[id === 'voice' ? 'index' : 'ring'];
      const points = id === 'right' ? digit.right : digit.closed;
      targetPoses[id] = contactPose(digit, points, controlTargets[id], controlNormals[id],
        id === 'left' || id === 'right');
      changed = true;
    }
    if (changed) updatePose();
  }

  function setPalmOffset(value) {
    if (disposed) return;
    const next = clamp(value, -16, 6);
    if (!Number.isFinite(next) || Math.abs(next - palmOffset) < 0.001) return;
    palmOffset = next;
    palm.position.z = palmOffset;
    thenar.position.z = thenarBaseZ + palmOffset;
    updatePose();
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    if (thumbFrame && globalThis.cancelAnimationFrame) globalThis.cancelAnimationFrame(thumbFrame);
    const geometries = new Set();
    const materials = new Set();
    root.traverse((object) => {
      if (object.geometry) geometries.add(object.geometry);
      if (object.material) materials.add(object.material);
    });
    geometries.forEach((geometry) => geometry.dispose());
    materials.forEach((material) => material.dispose());
    group.remove(root);
  }

  updatePose();
  setOpacity(opacity);
  return { group, anchors, setPose, setOpacity, setScale, setContact, setControlTargets,
    setDrawOffset, setPalmOffset, dispose };
}

export default createHand;
