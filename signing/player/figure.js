// A plain test figure. It is only for checking movement: the real character replaces it.
// Joints use VRM names and a T-pose facing +Z, so motion files work on either one.
import * as THREE from 'three';

const SKIN = 0xe8a87c, SHIRT = 0x24476b, DARK = 0x1d1d28;
const mat = (c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.75 });

function limb(joint, to, r0, r1, colour) {
  const v = new THREE.Vector3(...to), len = v.length();
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, len, 14), mat(colour));
  m.position.copy(v).multiplyScalar(0.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.normalize());
  joint.add(m);
  for (const [r, at] of [[r0, 0], [r1, 1]]) {
    const s = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), mat(colour));
    s.position.set(...to).multiplyScalar(at);
    joint.add(s);
  }
}

export function buildFigure() {
  const root = new THREE.Group(), bones = {};
  const add = (name, parent, x, y, z) => {
    const b = new THREE.Object3D();
    b.name = name; b.position.set(x, y, z);
    (parent ? bones[parent] : root).add(b);
    return (bones[name] = b);
  };
  add('hips', null, 0, 0.95, 0);
  add('spine', 'hips', 0, 0.12, 0);
  add('chest', 'spine', 0, 0.16, 0);
  add('neck', 'chest', 0, 0.24, 0);
  add('head', 'neck', 0, 0.09, 0);
  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.13, 0.3, 8, 20), mat(SHIRT));
  torso.scale.z = 0.65; torso.position.y = 0.02; bones.chest.add(torso);
  limb(bones.neck, [0, 0.08, 0], 0.045, 0.042, SKIN);

  const skull = new THREE.Mesh(new THREE.SphereGeometry(0.115, 28, 20), mat(SKIN));
  skull.scale.set(0.9, 1.12, 0.92); skull.position.y = 0.1; bones.head.add(skull);
  const face = {};
  for (const [side, s] of [['Left', 1], ['Right', -1]]) {
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.014, 14, 10), mat(DARK));
    eye.position.set(s * 0.038, 0.115, 0.1); bones.head.add(eye); face['eye' + side] = eye;
    const brow = new THREE.Mesh(new THREE.BoxGeometry(0.044, 0.009, 0.012), mat(DARK));
    brow.position.set(s * 0.04, 0.15, 0.103); bones.head.add(brow); face['brow' + side] = brow;
  }
  const mouth = new THREE.Mesh(new THREE.SphereGeometry(0.02, 16, 10), mat(0x8c2f39));
  mouth.position.set(0, 0.043, 0.093); bones.head.add(mouth); face.mouth = mouth;

  for (const [side, s] of [['left', 1], ['right', -1]]) {
    add(side + 'Shoulder', 'chest', s * 0.03, 0.17, 0);
    add(side + 'UpperArm', side + 'Shoulder', s * 0.145, 0, 0);
    add(side + 'LowerArm', side + 'UpperArm', s * 0.27, 0, 0);
    add(side + 'Hand', side + 'LowerArm', s * 0.24, 0, 0);
    limb(bones[side + 'UpperArm'], [s * 0.27, 0, 0], 0.05, 0.04, SHIRT);
    limb(bones[side + 'LowerArm'], [s * 0.24, 0, 0], 0.036, 0.026, SKIN);
    const palm = new THREE.Mesh(new THREE.BoxGeometry(0.085, 0.024, 0.08), mat(SKIN));
    palm.position.set(s * 0.05, 0, 0); bones[side + 'Hand'].add(palm);
    const fingers = { Index: [0.030, 0.043, 0.026, 0.022], Middle: [0.010, 0.047, 0.030, 0.023],
      Ring: [-0.011, 0.043, 0.028, 0.022], Little: [-0.031, 0.034, 0.021, 0.019] };
    for (const [f, [z, a, b, c]] of Object.entries(fingers)) {
      const lens = [a, b, c], names = ['Proximal', 'Intermediate', 'Distal'].map((j) => side + f + j);
      names.forEach((n, i) => {
        add(n, i ? names[i - 1] : side + 'Hand', i ? s * lens[i - 1] : s * 0.094, 0, i ? 0 : z);
        limb(bones[n], [s * lens[i], 0, 0], 0.0095 - i * 0.001, 0.0085 - i * 0.001, SKIN);
      });
    }
    const t = Math.SQRT1_2, lens = [0.044, 0.034, 0.028];
    const names = ['Metacarpal', 'Proximal', 'Distal'].map((j) => side + 'Thumb' + j);
    names.forEach((n, i) => {
      const p = i ? lens[i - 1] : 0;
      add(n, i ? names[i - 1] : side + 'Hand', i ? s * t * p : s * 0.022, i ? 0 : -0.004, i ? t * p : 0.03);
      limb(bones[n], [s * t * lens[i], 0, t * lens[i]], 0.012 - i * 0.001, 0.011 - i * 0.001, SKIN);
    });
  }
  // Uses the same 52 face names as the tracker (the common ARKit set).
  const setFace = (v) => {
    const g = (k) => v[k] || 0;
    for (const [side, s] of [['Left', 1], ['Right', -1]]) {
      const up = 0.7 * g('browInnerUp') + 0.5 * g('browOuterUp' + side), down = g('browDown' + side);
      face['brow' + side].position.y = 0.15 + 0.022 * up - 0.014 * down;
      face['brow' + side].rotation.z = s * (0.35 * down - 0.3 * g('browInnerUp'));
      face['eye' + side].scale.y = Math.max(0.12, 1 - g('eyeBlink' + side));
    }
    const smile = (g('mouthSmileLeft') + g('mouthSmileRight')) / 2;
    face.mouth.scale.set(1.1 + 0.7 * smile - 0.7 * g('mouthPucker'), 0.22 + 1.5 * g('jawOpen'), 0.4);
  };
  setFace({});
  return { root, bones, setFace };
}
