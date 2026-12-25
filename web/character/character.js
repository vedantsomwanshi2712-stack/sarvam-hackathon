// The shared character: loads character.glb and gives simple controls.
//
//   const c = await Character.load(scene);
//   c.express({ browInnerUp: 1 });          // any of the 52 ARKit names, 0 to 1
//   c.pose({ leftUpperArm: [0, 0, -70] });  // degrees x, y, z from the T-pose
//   c.update(seconds);                      // call once per frame
//
// talking.js moves the lips, head and hands along with a voice clip.
//
// To play captured motion, set c.auto = false and write to c.bones directly.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const RAD = Math.PI / 180;
const turn = new THREE.Quaternion(), angle = new THREE.Euler();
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
    this.speech = {}; // face shapes added while talking
    this.offsets = {}; // small extra bone movements, in degrees: { layer: { bone: [x, y, z] } }
    this.moving = {};
    this.awake = 1; // how much of the breathing, sway and gaze shows. Set to 0 to have them fade back in
    this.look = [0, 0]; // where the eyes point: right and up, from -1 to 1
    this.gaze = [0, 0];
    this.nextLook = 1;
    this.time = 0;
    this.nextBlink = 2;
    this.blinked = 0;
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

  /** Set one blendshape right now. */
  shape(name, value) {
    for (const m of this.faces) {
      const i = m.morphTargetDictionary[name];
      if (i !== undefined) m.morphTargetInfluences[i] = value;
    }
  }

  /** Close and open the eyes once. */
  blink() { if (this.time > this.blinked + 0.6) this.nextBlink = this.time; }

  /** Look away for a moment, then back. */
  glance() {
    const side = Math.random() < 0.5 ? -1 : 1;
    this.look = [side * (0.18 + Math.random() * 0.14), Math.random() * 0.25 - 0.05];
    this.nextLook = this.time + 0.5 + Math.random() * 0.5;
  }

  update(dt) {
    if (!this.auto) return;
    this.awake = Math.min(1, this.awake + dt);
    this.time += dt;
    const t = this.time;

    // Two steps of easing, one after the other: movement starts softly as well as stopping softly.
    for (const [name, bone] of Object.entries(this.bones)) {
      const state = this.moving[name] ??= { half: bone.quaternion.clone(), full: bone.quaternion.clone(), shown: bone.quaternion.clone() };
      if (!state.shown.equals(bone.quaternion)) { // something else moved it, for example signing: go on from there
        state.half.copy(bone.quaternion);
        state.full.copy(bone.quaternion);
      }
      const ease = 1 - Math.exp(-dt * (/Arm|Hand|Proximal|Intermediate|Distal|Metacarpal/.test(name) ? 7.5 : 9));
      state.half.slerp(this.target[name], ease);
      state.full.slerp(state.half, ease);
      bone.quaternion.copy(state.full);
    }
    if (!this.calm) {
      // breathing, and the slow sway that nobody can stop
      const breath = Math.sin(t * 1.45), wave = (a, b) => Math.sin(t * a) * 0.6 + Math.sin(t * b + 1.7) * 0.4;
      this.offsets.idle = {
        spine: [0, wave(0.31, 0.47) * 0.7, wave(0.23, 0.39) * 0.5],
        upperChest: [-breath * 0.55, 0, 0],
        leftShoulder: [0, 0, breath * 0.6], rightShoulder: [0, 0, -breath * 0.6],
        neck: [breath * 0.3, 0, 0],
        head: [wave(0.61, 1.13) * 0.7, wave(0.43, 0.97) * 1.1, wave(0.37, 0.71) * 0.7],
      };
    } else delete this.offsets.idle;
    for (const layer of Object.values(this.offsets)) {
      for (const [name, [x, y, z]] of Object.entries(layer)) {
        this.bones[name].quaternion.multiply(turn.setFromEuler(angle.set(x * RAD * this.awake, y * RAD * this.awake, z * RAD * this.awake)));
      }
    }
    for (const [name, bone] of Object.entries(this.bones)) this.moving[name].shown.copy(bone.quaternion);

    // eyes make small quick jumps and mostly rest on the person
    if (t > this.nextLook) {
      this.look = [(Math.random() - 0.5) * 0.09, (Math.random() - 0.5) * 0.06];
      this.nextLook = t + 0.9 + Math.random() * 2;
    }
    const jump = 1 - Math.exp(-dt * 30);
    this.gaze = this.gaze.map((v, i) => v + (this.look[i] - v) * jump);
    const [x, y] = this.gaze, more = (v) => Math.max(0, v);
    const eyes = {
      eyeLookOutLeft: more(x), eyeLookInRight: more(x), eyeLookInLeft: more(-x), eyeLookOutRight: more(-x),
      eyeLookUpLeft: more(y), eyeLookUpRight: more(y), eyeLookDownLeft: more(-y), eyeLookDownRight: more(-y),
    };

    // the lids close fast and open more slowly
    const since = t - this.nextBlink;
    let lids = 0;
    if (since > 0) {
      lids = since < 0.07 ? since / 0.07 : Math.max(0, 1 - (since - 0.07) / 0.17);
      if (since > 0.24) {
        this.blinked = t;
        this.nextBlink = t + (Math.random() < 0.12 ? 0.15 : 2 + Math.random() * 3.5);
      }
    }

    const ease = 1 - Math.exp(-dt * 7);
    const lipsBusy = Math.min(1, (this.speech.jawOpen ?? 0) * 4 + (this.speech.mouthPucker ?? 0) * 2);
    for (const name of Object.keys(this.faces[0].morphTargetDictionary)) {
      const v = (this.current[name] ?? 0) + ((this.expression[name] ?? 0) - (this.current[name] ?? 0)) * ease;
      this.current[name] = v;
      const held = name.startsWith('mouthSmile') ? v * (1 - lipsBusy * 0.45) : v; // a full smile would fight the words
      const shown = held + (this.speech[name] ?? 0) + (this.calm ? 0 : (eyes[name] ?? 0) * this.awake);
      this.shape(name, name.startsWith('eyeBlink') ? Math.max(lids, v) : Math.min(1, shown));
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
