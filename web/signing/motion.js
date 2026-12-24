// Plays a signed clip on the shared character.
//
//   const clip = await loadClip('hello');
//   const signer = new Signer(character);
//   signer.play(clip);                 // returns a promise that resolves at the end
//   signer.update(secondsSinceLastFrame);   // once per frame, instead of character.update
//
// Clip file: { fps, count, says, source, bones: { name: [[x,y,z,w], ...] }, face: { name: [0..1, ...] } }
import * as THREE from 'three';

const a = new THREE.Quaternion(), b = new THREE.Quaternion();
// Kiran's face moves less than a real one, and in sign language the face is part of the
// grammar (brows ask the question). So make the signer's expression bigger, not different.
const FACE_GAIN = [[/^brow/, 1.9], [/^eyeSquint/, 1.5], [/^(mouth|jaw|nose|cheek)/, 1.3]];
const gain = (name) => FACE_GAIN.find(([kind]) => kind.test(name))?.[1] ?? 1;
const EASE = 0.35; // seconds to move into and out of a clip

export async function loadClip(name, base = new URL('./clips/', import.meta.url)) {
  const got = await fetch(new URL(`${name}.json`, base));
  if (!got.ok) throw new Error(`No signed clip called ${name}`);
  return got.json();
}

export const duration = (clip) => (clip.count - 1) / clip.fps;

/** Put the character in the pose it has at this moment of the clip. */
export function poseAt(character, clip, seconds, blend = 1) {
  const at = Math.min(Math.max(seconds * clip.fps, 0), clip.count - 1);
  const i = Math.floor(at), j = Math.min(i + 1, clip.count - 1), mix = at - i;
  for (const [name, track] of Object.entries(clip.bones)) {
    const bone = character.bones[name];
    if (!bone) continue;
    a.fromArray(track[i]).slerp(b.fromArray(track[j]), mix);
    if (blend < 1) bone.quaternion.slerp(a, blend); else bone.quaternion.copy(a);
  }
  for (const [name, track] of Object.entries(clip.face)) {
    const value = (track[i] + (track[j] - track[i]) * mix) * gain(name);
    character.shape(name, Math.min(value, 1.5) * blend);
  }
}

export class Signer {
  constructor(character) {
    this.character = character;
    this.speed = 1;
    this.paused = false;
    this.clip = null;
  }

  play(clip) {
    this.stop();
    this.clip = clip;
    this.time = -EASE;
    this.character.auto = false;
    return new Promise((done) => { this.done = done; });
  }

  stop() {
    if (!this.clip) return;
    this.clip = null;
    this.character.auto = true; // the character eases back to resting by itself
    this.done();
  }

  update(dt) {
    if (!this.clip) return this.character.update(dt);
    if (this.paused) return;
    this.time += dt * this.speed;
    // Ease in from wherever the character was, then follow the signer exactly.
    const blend = this.time < 0 ? 1 - Math.exp(-dt * 12) : 1;
    poseAt(this.character, this.clip, Math.max(this.time, 0), blend);
    if (this.time > duration(this.clip)) this.stop();
  }
}
