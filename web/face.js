// Puts Kiran on the interview screen and gives each moment a pose and a look.
import * as THREE from 'three';
import { Character, REST, curl, light } from './character/character.js';

let signs; // the signing player, loaded only when a question is signed
const smile = (n) => ({ mouthSmileLeft: n, mouthSmileRight: n });
const hands = {
  ...REST,
  leftUpperArm: [22, -12, -66], rightUpperArm: [22, 12, 66],
  leftLowerArm: [0, -78, 0], rightLowerArm: [0, 78, 0],
  ...curl('left', 0.18), ...curl('right', 0.18),
};
const MOODS = {
  listening: [{ ...REST, head: [3, 0, 4], neck: [2, 0, 1] }, { ...smile(0.35), browInnerUp: 0.2 }],
  thinking: [{ ...REST, head: [-2, 9, -3] }, { ...smile(0.1), eyeLookUpLeft: 0.5, eyeLookUpRight: 0.5, eyeLookOutLeft: 0.4, eyeLookInRight: 0.4, browOuterUpLeft: 0.3 }],
  speaking: [hands, { ...smile(0.25), browInnerUp: 0.15, browOuterUpLeft: 0.15, browOuterUpRight: 0.15 }],
  resting: [REST, smile(0.3)],
};

export async function showFace(stage, calm) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#f3e9da');
  light(scene);
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.shadowMap.enabled = true;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  stage.append(renderer.domElement);
  let signer = null;
  const fit = () => {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    camera.aspect = w / h;
    // signing needs room: hands go from the hips to above the head and past the shoulders
    if (signer) {
      const slope = Math.tan(THREE.MathUtils.degToRad(13));
      const away = Math.max(2.35, 0.72 / slope / camera.aspect); // 0.72 m on each side, up to 1.92 m or higher
      const middle = 0.84 + away * slope; // the picture starts just above the end of the body
      camera.position.set(0, middle, away);
      camera.lookAt(0, middle, 0);
    } else {
      camera.position.set(0, 1.5, Math.max(1.75, 1.55 / camera.aspect));
      camera.lookAt(0, 1.47, 0);
    }
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  };
  new ResizeObserver(fit).observe(stage);
  fit();
  const kiran = await Character.load(scene);
  kiran.calm = calm;
  const timer = new THREE.Timer();
  let level = null, nod = 0;
  renderer.setAnimationLoop(() => {
    timer.update();
    const dt = Math.min(timer.getDelta(), 0.1);
    if (level) kiran.mouth(level());
    if (signer) signer.update(dt); else kiran.update(dt);
    if (nod > 0) {
      kiran.bones.head.rotateX(Math.sin((1 - nod) * Math.PI * 4) * 0.022);
      nod = Math.max(0, nod - dt / 0.9);
    }
    renderer.render(scene, camera);
  });
  return {
    mood(name) { const [pose, look] = MOODS[name]; kiran.pose(calm && name === 'speaking' ? REST : pose); kiran.express(look); },
    talk(getLevel) { level = getLevel; if (!getLevel) kiran.mouth(0); },
    nod() { if (!calm) nod = 1; },
    async sign(name) {
      signs ??= await import('./signing/motion.js');
      const clip = await signs.loadClip(name);
      signer ??= new signs.Signer(kiran); // keep the wide view for the rest of the interview
      fit();
      await signer.play(clip);
    },
    stopSigning() { signer?.stop(); },
  };
}
