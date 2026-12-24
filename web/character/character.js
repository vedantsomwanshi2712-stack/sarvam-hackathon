// The shared character: loads character.glb and gives simple controls.
//
//   const c = await Character.load(scene);
//   c.express({ browInnerUp: 1 });          // any of the 52 ARKit names, 0 to 1
//   c.pose({ leftUpperArm: [0, 0, -70] });  // degrees x, y, z from the T-pose
//   c.mouth(0.6);                           // how open the mouth is while talking
//   c.update(seconds);                      // call once per frame
//
// To play captured motion, set c.auto = false and write to c.bones directly.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const RAD = Math.PI / 180;
const FINGERS = ['Index', 'Middle', 'Ring', 'Little'];

// Arms relaxed at its sides, fingers slightly curled.
export const REST = {
  leftUpperArm: [8, 0, -72], rightUpperArm: [8, 0, 72],
  leftLowerArm: [0, -18, 0], rightLowerArm: [0, 18, 0],
  ...curl('left', 0.22), ...curl('right', 0.22),
};

/** Finger bones for a curl from 0 (flat) to 1 (fist). Pass a number or one per finger. */
export function curl(side, amount, thumb) {
  const s = side === 'left' ? -1 : 1;
  const each = Array.isArray(amount) ? amount : [amount, amount, amount, amount];
  const t = thumb ?? Math.min(...each);
  const out = {};
  FINGERS.forEach((f, i) => {
    out[`${side}${f}Proximal`] = [0, 0, s * 82 * each[i]];
    out[`${side}${f}Intermediate`] = [0, 0, s * 98 * each[i]];
    out[`${side}${f}Distal`] = [0, 0, s * 62 * each[i]];
  });
  out[`${side}ThumbMetacarpal`] = [48 * t, -s * 22 * t, s * 6 * t];
  out[`${side}ThumbProximal`] = [0, -s * 42 * t, 0];
  out[`${side}ThumbDistal`] = [0, -s * 52 * t, 0];
  return out;
}

export class Character {
  static async load(scene, url = new URL('./character.glb', import.meta.url).href) {
    const gltf = await new GLTFLoader().loadAsync(url);
    const c = new Character(gltf.scene);
    scene.add(gltf.scene);
    return c;
  }

  constructor(root) {
    this.root = root;
    this.bones = {};
    this.faces = [];
    this.auto = true; // blinking, breathing and small head movement
    this.calm = false; // true keeps the body still, for people who find motion distracting
    this.target = {};
    this.expression = {};
    this.current = {};
    this.open = 0;
    this.time = 0;
    this.nextBlink = 2;
    root.traverse((o) => {
      if (o.isBone || /Tip$/.test(o.name)) this.bones[o.name] = o;
      if (o.isMesh) {
        o.frustumCulled = false;
        o.castShadow = o.receiveShadow = true;
        if (o.morphTargetDictionary) this.faces.push(o);
      }
    });
    this.pose(REST, true);
  }

  /** Set the whole pose. Bones that are not named go back to the T-pose. */
  pose(angles, now = false) {
    for (const [name, bone] of Object.entries(this.bones)) {
      const [x, y, z] = angles[name] ?? [0, 0, 0];
      const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(x * RAD, y * RAD, z * RAD, 'ZYX'));
      this.target[name] = q;
      if (now) bone.quaternion.copy(q);
    }
  }

  express(shapes) { this.expression = shapes; }
  mouth(amount) { this.open = amount; }

  /** Set one blendshape right now. */
  shape(name, value) {
    for (const m of this.faces) {
      const i = m.morphTargetDictionary[name];
      if (i !== undefined) m.morphTargetInfluences[i] = value;
    }
  }

  update(dt) {
    if (!this.auto) return;
    this.time += dt;
    const ease = 1 - Math.exp(-dt * 9);
    for (const [name, bone] of Object.entries(this.bones)) bone.quaternion.slerp(this.target[name], ease);

    const want = { ...this.expression };
    if (this.open > 0) {
      want.jawOpen = Math.max(want.jawOpen ?? 0, this.open * 0.62);
      want.mouthFunnel = Math.max(want.mouthFunnel ?? 0, this.open * 0.22);
    }
    for (const name of Object.keys(this.faces[0].morphTargetDictionary)) {
      const speed = name === 'jawOpen' || name === 'mouthFunnel' ? 1 - Math.exp(-dt * 26) : ease;
      const v = (this.current[name] ?? 0) + ((want[name] ?? 0) - (this.current[name] ?? 0)) * speed;
      this.current[name] = v;
      this.shape(name, v);
    }

    // blink
    const since = this.time - this.nextBlink;
    if (since > 0) {
      const b = Math.sin(Math.min(since / 0.17, 1) * Math.PI);
      for (const s of ['Left', 'Right']) this.shape('eyeBlink' + s, Math.max(b, this.current['eyeBlink' + s] ?? 0));
      if (since > 0.17) this.nextBlink = this.time + 2.4 + Math.random() * 3;
    }

    if (!this.calm) {
      const add = (name, x, y, z) => this.bones[name].quaternion.multiply(
        new THREE.Quaternion().setFromEuler(new THREE.Euler(x * RAD, y * RAD, z * RAD)));
      const t = this.time;
      // small, and eased back by the slerp above each frame
      add('head', Math.sin(t * 0.9) * 0.12, Math.sin(t * 0.53) * 0.2, Math.sin(t * 0.7) * 0.08);
      add('upperChest', Math.sin(t * 1.5) * 0.06, 0, 0);
    }
  }
}

/** Soft, even lighting that keeps hands and face easy to read. */
export function light(scene) {
  scene.add(new THREE.HemisphereLight('#fff6ea', '#8a93a6', 1.7));
  const key = new THREE.DirectionalLight('#fff1dc', 2.3);
  key.position.set(1.1, 2.9, 2.6);
  key.target.position.set(0, 1.35, 0);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -1, right: 1, top: 1, bottom: -1, near: 0.5, far: 7 });
  key.shadow.radius = 5;
  key.shadow.normalBias = 0.012;
  const rim = new THREE.DirectionalLight('#bcd6ff', 1.3);
  rim.position.set(-1.8, 2.2, -1.6);
  scene.add(key, key.target, rim);
}
