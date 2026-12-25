// Kiran on a canvas, ready to sign. Shared by the word page and the check page.
//
//   const kiran = await stage(document.getElementById('view'));
//   await kiran.sign(clip);        // resolves when the clip has ended
//   kiran.signer.speed = 0.5;
import * as THREE from 'three';
import { Character, light } from '../character/character.js';
import { Signer } from './motion.js';

export async function stage(canvas, model) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  const scene = new THREE.Scene();
  light(scene);
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
  const character = await Character.load(scene, model);
  character.calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const signer = new Signer(character);

  // Signing needs about 1.5 m across and from the hips to above the head, whatever the screen shape.
  const fit = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const half = Math.max(0.55, 0.74 / camera.aspect);
    const middle = Math.max(1.38, 0.86 + half); // Kiran has no legs, so keep the lower edge above the hips
    camera.position.set(0, middle, half / Math.tan((camera.fov / 2) * Math.PI / 180));
    camera.lookAt(0, middle, 0);
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(fit).observe(canvas);
  fit();

  const clock = new THREE.Timer();
  renderer.setAnimationLoop(() => {
    clock.update();
    signer.update(Math.min(clock.getDelta(), 0.1));
    renderer.render(scene, camera);
  });
  return { signer, character, sign: (clip) => signer.play(clip) };
}
