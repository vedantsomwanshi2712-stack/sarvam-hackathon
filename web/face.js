// Puts Kiran on the interview screen and gives each moment a pose and a look.
import * as THREE from 'three';
import { Character, REST, curl, light } from './character/character.js';
import { HOME, Talking, readVoice } from './character/talking.js';
import { DESK, Room } from './room.js';

let signs; // the signing player, loaded only when a question is signed
// One hand up beside the face, for a hello. The rest of the body goes on with what it was doing.
const HAND_UP = { rightUpperArm: [-90, 0, 62], rightLowerArm: [0, 140, 0], rightHand: [0, 0, 0], ...curl('right', 0.04) };
const smile = (n) => ({ mouthSmileLeft: n, mouthSmileRight: n });
const MOODS = {
  listening: [{ ...HOME, head: [3, 0, 4], neck: [2, 0, 1] }, { ...smile(0.35), browInnerUp: 0.2 }],
  thinking: [{ ...HOME, head: [-2, 9, -3] }, { ...smile(0.1), eyeLookUpLeft: 0.5, eyeLookUpRight: 0.5, eyeLookOutLeft: 0.4, eyeLookInRight: 0.4, browOuterUpLeft: 0.3 }],
  speaking: [HOME, smile(0.25)],
  resting: [HOME, smile(0.3)],
};

// How close the camera sits on each screen: 1 is the whole desk, less is nearer to Kiran.
const SHOTS = { home: [0.97, 1.4], evening: [1.02, 1.31], setup: [1, 1.345], interview: [0.95, 1.34], notes: [1.04, 1.34] };

/** panel: the sheet of paper beside Kiran. The room fills the stage, and Kiran sits in the space the paper leaves free.
    words: the strip under Kiran with the words of a signed question. The picture ends above it, so it never covers a hand.
    tired: called when even the softer picture is too much for this computer. */
export async function showFace(stage, calm, panel, words, tired = () => {}) {
  const scene = new THREE.Scene();
  light(scene);
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 20);
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); // see-through: the page draws the wall behind Kiran
  renderer.shadowMap.enabled = true;
  stage.append(renderer.domElement);
  const room = new Room(scene);
  let signer = null, sharp = Math.min(devicePixelRatio, 2);
  let shot = document.body.dataset.screen, aim, eye;
  const edge = new THREE.Vector3();
  const height = () => stage.clientHeight - words.offsetHeight;
  const fit = () => {
    const w = stage.clientWidth, h = height();
    if (!w || h <= 0) return;
    const free = panel.getBoundingClientRect().left - stage.getBoundingClientRect().left;
    let left = 0, wide = w; // the part of the picture that is free for Kiran
    if ((shot === 'home' || shot === 'evening') && w > 800) { left = w * 0.5; wide = w - left; } else if (free > 240) wide = Math.min(free, w);
    camera.aspect = wide / h;
    // signing needs space: hands go from the hips to above the head and past the shoulders
    if (signer) {
      const slope = Math.tan(THREE.MathUtils.degToRad(13));
      const away = Math.max(0.5, 0.6 / camera.aspect) / slope; // 0.6 m on each side, up to 1.86 m or higher
      const middle = 0.86 + away * slope; // the picture starts just above the end of the body
      aim = { away, high: middle, look: middle };
    } else {
      const [near, look] = SHOTS[shot];
      const strip = camera.aspect > 1.35; // a phone: a low, wide picture, so mostly the face
      room.spread(strip);
      aim = strip ? { away: 2.2, high: 1.54, look: 1.35 } : { away: Math.max(2.5, 1.78 / camera.aspect) * near, high: 1.56, look };
    }
    Object.assign(aim, { left, wide });
    stage.style.setProperty('--free', `${wide}px`); // the words of a signed question stay beside the panel, not behind it
    if (!eye || calm || signer) eye = { ...aim, away: aim.away * (eye || calm ? 1 : 1.22) }; // the first time, the camera comes in from further back
    renderer.setPixelRatio(sharp);
    renderer.setSize(w, h);
    look();
  };
  const look = () => {
    const w = stage.clientWidth, h = height();
    camera.aspect = eye.wide / h;
    camera.setViewOffset(eye.wide, h, -eye.left, 0, w, h);
    camera.position.set(0, eye.high, eye.away);
    camera.lookAt(0, eye.look, 0);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    // where the front of the desk is on the screen, for the bowl that stands on it (see #play in style.css)
    stage.parentElement.style.setProperty('--desk-front', `${Math.round((1 - edge.set(0, DESK, 0.74).project(camera).y) / 2 * h)}px`);
  };
  const watch = new ResizeObserver(fit);
  watch.observe(stage);
  watch.observe(panel);
  watch.observe(words);
  fit();
  const kiran = await Character.load(scene);
  kiran.calm = calm;
  kiran.pose(HAND_UP);
  const handUp = Object.fromEntries(Object.keys(HAND_UP).map((name) => [name, kiran.target[name]]));
  kiran.pose(HOME);
  let waving = 0, looking = 0; // seconds left
  const wanted = [0, 0], turned = [0, 0], face = new THREE.Vector3();
  let slow = 0, dusk = 0, night = 0;
  let covered = false, still = 0; // how long Kiran has been covered and not waving, in seconds
  const timer = new THREE.Timer();
  let current = 'resting', voice = null, now = null, nod = 0;
  const frame = () => {
    timer.update();
    const dt = Math.min(timer.getDelta(), 0.1);
    // a computer that cannot keep up gets a softer picture instead of a jerky one
    slow = dt > 0.03 ? slow + 1 : Math.max(0, slow - 2);
    if (slow > 90) { slow = 0; if (sharp > 1) { sharp = 1; fit(); } else { tired(); slow = -Infinity; } }
    if (Math.abs(aim.away - eye.away) + Math.abs(aim.look - eye.look) > 0.0005 || Math.abs(aim.left - eye.left) + Math.abs(aim.wide - eye.wide) > 0.5) {
      const part = 1 - Math.exp(-dt * 2.6);
      for (const k in aim) eye[k] += (aim[k] - eye[k]) * part;
      look();
    }
    voice?.at(now());
    if (nod > 0) {
      nod = Math.max(0, nod - dt / 1.1);
      const down = Math.sin((1 - nod) * Math.PI * 2) ** 2 * (0.5 + nod); // two dips, the second one smaller
      kiran.offsets.nod = { head: [down * 3.2, 0, 0], neck: [down * 1.4, 0, 0] };
    }
    if (waving > 0) {
      waving -= dt;
      Object.assign(kiran.target, handUp);
      const swing = Math.sin((2.2 - waving) * 9) * Math.min(1, Math.max(0, waving - 0.3) * 2, (2.2 - waving) * 2);
      kiran.offsets.wave = { rightLowerArm: [0, swing * 9, 0], rightHand: [0, 0, swing * 9] };
      if (waving <= 0) { delete kiran.offsets.wave; if (voice) voice.posed = null; else kiran.pose(MOODS[current][0]); }
    }
    if (looking > 0 || Math.abs(turned[0]) + Math.abs(turned[1]) > 0.01) {
      looking -= dt;
      const ease = 1 - Math.exp(-dt * 5);
      for (const i of [0, 1]) turned[i] += ((looking > 0 ? wanted[i] : 0) - turned[i]) * ease;
      kiran.offsets.follow = { head: [-turned[1] * 9, turned[0] * 15, 0], neck: [-turned[1] * 3, turned[0] * 6, 0] };
      if (looking > 0) { kiran.look = [wanted[0] * 0.45, wanted[1] * 0.35]; kiran.nextLook = kiran.time + 0.2; }
    } else delete kiran.offsets.follow;
    if (dusk !== night) {
      night = calm || Math.abs(dusk - night) < 0.002 ? dusk : night + (dusk - night) * (1 - Math.exp(-dt * 2.4));
      room.evening(night);
    }
    if (signer) signer.update(dt); else kiran.update(dt);
    renderer.render(scene, camera);
    still = covered && waving <= 0 ? still + dt : 0;
    if (still > 1) renderer.setAnimationLoop(null); // the hand is down again, so Kiran can stop here
  };
  renderer.setAnimationLoop(frame);
  return {
    /** Which screen is showing: the camera moves to suit it. */
    shot(name) { shot = name; fit(); },
    name(text) { return room.name(text); },
    day(part) { room.day(part); },
    mood(name) {
      current = name;
      const [pose, look] = MOODS[name];
      kiran.pose(calm ? { ...REST, head: pose.head ?? [0, 0, 0] } : pose);
      kiran.express(look);
    },
    /** Less movement, or normal movement again. */
    calm(on) {
      calm = kiran.calm = on;
      if (voice) voice.calm = on;
      if (on) { kiran.offsets = {}; waving = looking = 0; }
      this.mood(current);
    },
    /** Move along with a voice clip. seconds() says how much of it has been heard. No clip means the end. */
    talk(buffer, seconds) {
      voice?.end();
      voice = buffer ? new Talking(kiran, readVoice(buffer), calm) : null;
      now = seconds;
    },
    nod() { if (!calm) nod = 1; },
    wave() { if (!calm && !signer) waving = 2.2; },
    /** Look at a place on the screen for a moment: where the pointer is, or what the keyboard has reached. */
    lookAt(x, y) {
      if (calm || signer) return;
      const box = stage.getBoundingClientRect();
      face.set(0, 1.62, 0).project(camera);
      wanted[0] = THREE.MathUtils.clamp((x - box.left - (face.x + 1) / 2 * box.width) / 700, -1, 1);
      wanted[1] = THREE.MathUtils.clamp((box.top + (1 - face.y) / 2 * box.height - y) / 600, -1, 1);
      looking = 2.5;
    },
    evening(on) { dusk = on ? 1 : 0; },
    /** Stop drawing while the page covers the room, to save the battery and keep the page smooth. */
    rest(on) {
      if (on === covered) return;
      covered = on;
      if (!on) renderer.setAnimationLoop(frame);
    },
    async sign(name) {
      signs ??= await import('./signing/motion.js');
      const clip = await signs.loadClip(name);
      signer ??= new signs.Signer(kiran); // keep the wide view for the rest of the interview
      room.group.visible = false; // the hands need the space where the desk is
      fit();
      await signer.play(clip);
    },
    stopSigning() { signer?.stop(); },
  };
}
