// Plays a motion file on anything that has VRM-named joints and a setFace function.
import * as THREE from 'three';

const a = new THREE.Quaternion(), b = new THREE.Quaternion();

export function applyMotion(motion, figure, seconds) {
  const at = Math.min(Math.max(seconds * motion.fps, 0), motion.count - 1);
  const i = Math.floor(at), j = Math.min(i + 1, motion.count - 1), mix = at - i;
  for (const [name, track] of Object.entries(motion.bones)) {
    if (figure.bones[name]) figure.bones[name].quaternion.copy(a.fromArray(track[i]).slerp(b.fromArray(track[j]), mix));
  }
  const face = {};
  for (const [name, track] of Object.entries(motion.face)) face[name] = track[i] + (track[j] - track[i]) * mix;
  figure.setFace(face);
}

export const duration = (motion) => (motion.count - 1) / motion.fps;
