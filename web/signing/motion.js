// Plays a signed clip on the shared character.
//
//   const clip = await loadClip('hello');
//   const signer = new Signer(character);
//   signer.play(clip);                 // returns a promise that resolves at the end
//   signer.update(secondsSinceLastFrame);   // once per frame, instead of character.update
//
// Clip file: { fps, count, says, source, bones: { name: [[x,y,z,w], ...] }, face: { name: [0..1, ...] } }

import { Euler, Quaternion } from 'three';

// Kiran's face moves less than a real one, and in sign language the face is part of the
// grammar (brows ask the question). So make the signer's expression bigger, not different.
const FACE_GAIN = [[/^brow/, 2.2], [/^eyeSquint/, 1.5], [/^jaw/, 1.8], [/^(mouth|nose|cheek)/, 1.3]];
const gain = (name) => FACE_GAIN.find(([kind]) => kind.test(name))?.[1] ?? 1;
const RAD = Math.PI / 180, turn = new Quaternion(), angle = new Euler();
const EASE_IN = 0.5, EASE_OUT = 0.7; // seconds to move into and out of a clip
const LAP = 0.35; // seconds of the clip that already play during those moves, so the hands never stop dead in between

export async function loadClip(name, base = new URL('./clips/', import.meta.url)) {
  const got = await fetch(new URL(`${name}.json`, base));
  if (!got.ok) throw new Error(`No signed clip called ${name}`);
  return got.json();
}

export const duration = (clip) => (clip.count - 1) / clip.fps;

// The clip holds 20 or 25 poses a second and screens draw 60. Going straight from pose to pose
// changes speed with a small jolt at each one, so follow a smooth curve through them instead.
const curve = [0, 0, 0, 0];
function weights(t) {
  curve[0] = ((2 - t) * t - 1) * t / 2;
  curve[1] = ((3 * t - 5) * t * t + 2) / 2;
  curve[2] = ((4 - 3 * t) * t + 1) * t / 2;
  curve[3] = (t - 1) * t * t / 2;
}

/** Put the character in the pose it has at this moment of the clip. */
export function poseAt(character, clip, seconds) {
  const last = clip.count - 1;
  const at = Math.min(Math.max(seconds * clip.fps, 0), last);
  const i = Math.min(Math.floor(at), Math.max(last - 1, 0));
  const near = [Math.max(i - 1, 0), i, Math.min(i + 1, last), Math.min(i + 2, last)];
  weights(at - i);
  for (const [name, track] of Object.entries(clip.bones)) {
    const bone = character.bones[name];
    if (!bone) continue;
    const q = [0, 0, 0, 0]; // neighbouring rotations in a clip never have opposite signs, so they can be mixed
    near.forEach((k, n) => { for (let c = 0; c < 4; c++) q[c] += track[k][c] * curve[n]; });
    bone.quaternion.fromArray(q).normalize();
  }
  for (const [name, track] of Object.entries(clip.face)) {
    const value = near.reduce((sum, k, n) => sum + track[k] * curve[n], 0);
    setFace(character, name, Math.min(Math.max(value, 0) * gain(name), name.startsWith('brow') ? 1.7 : 1.3));
  }
}

// Remember the value too, so the character's own face carries on from here when the clip ends.
function setFace(character, name, value) {
  character.current[name] = value;
  character.shape(name, value);
}

const soft = (x) => { const t = Math.min(Math.max(x, 0), 1); return t * t * t * (t * (6 * t - 15) + 10); };

export class Signer {
  constructor(character) {
    this.character = character;
    this.speed = 0.6; // slower than the signers, so each hand shape can be read; 1 is their own speed
    this.paused = false;
    this.clip = null;
    this.alive = 0;
  }

  play(clip) {
    this.stop();
    this.clip = clip;
    this.time = -EASE_IN;
    this.character.auto = false;
    this.from = this.snapshot();
    return new Promise((done) => { this.done = done; });
  }

  stop() {
    if (!this.clip) return;
    this.clip = null;
    this.character.auto = true; // the character eases back to resting by itself
    this.character.awake = 0; // its breathing and sway fade back in, instead of starting with a jolt
    this.done();
  }

  snapshot() {
    const bones = Object.entries(this.character.bones).map(([name, bone]) => [name, bone.quaternion.clone()]);
    return { bones: Object.fromEntries(bones), face: { ...this.character.current } };
  }

  /** Mix what the character is doing now with another pose. 0 keeps now, 1 is all the other pose. */
  mix(bones, face, amount) {
    for (const [name, q] of Object.entries(bones)) this.character.bones[name].quaternion.slerp(q, amount);
    for (const name of new Set([...Object.keys(face), ...Object.keys(this.character.current)])) {
      const now = this.character.current[name] ?? 0;
      setFace(this.character, name, now + ((face[name] ?? 0) - now) * amount);
    }
  }

  /** Nobody stands perfectly still while signing: the chest breathes and the weight shifts a little. */
  breathe(dt) {
    if (this.character.calm) return;
    const t = (this.alive += dt), breath = Math.sin(t * 1.6);
    const sway = (a, b) => Math.sin(t * a) * 0.6 + Math.sin(t * b + 1.7) * 0.4;
    const add = (name, x, y, z) => this.character.bones[name].quaternion.multiply(turn.setFromEuler(angle.set(x * RAD, y * RAD, z * RAD)));
    this.character.bones.upperChest.quaternion.identity(); // clips don't move this one
    add('upperChest', -breath * 0.6, 0, 0);
    add('leftShoulder', 0, 0, breath * 0.7);
    add('rightShoulder', 0, 0, -breath * 0.7);
    add('spine', sway(0.53, 0.83) * 0.5, sway(0.37, 0.61) * 1.1, sway(0.43, 0.71) * 0.8);
    add('head', sway(0.67, 1.13) * 0.8 + breath * 0.3, sway(0.47, 0.97) * 0.9, 0);
  }

  update(dt) {
    if (!this.clip) return this.character.update(dt);
    if (this.paused) return;
    this.time += dt * this.speed;
    const end = duration(this.clip);
    poseAt(this.character, this.clip, this.time);
    this.breathe(dt);
    if (this.time < LAP) this.mix(this.from.bones, this.from.face, 1 - soft((this.time + EASE_IN) / (EASE_IN + LAP)));
    if (this.time > end - LAP) {
      this.mix(this.character.target, this.character.expression, soft((this.time - end + LAP) / (EASE_OUT + LAP)));
      if (this.time >= end + EASE_OUT) this.stop();
    }
  }
}
