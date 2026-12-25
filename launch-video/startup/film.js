// The second launch film: a dark opening told in a voice, then the app, fast and bright.
// Nothing runs on real time. render.js calls seek(frame) and takes a picture.
import * as THREE from 'three';
import { Character } from '../../web/character/character.js';
import { HOME, Talking, readVoice } from '../../web/character/talking.js';

// ---------------------------------------------------------------- helpers
let seed = 11;
Math.random = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; // same film every time
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, p) => a + (b - a) * p;
const L = (p) => p, out = (p) => 1 - (1 - p) ** 4, into = (p) => p ** 3;
const inOut = (p) => (p < 0.5 ? 8 * p ** 4 : 1 - (-2 * p + 2) ** 4 / 2);
const go = (t, a, b, ease = out) => ease(clamp((t - a) / (b - a)));
const T = await (await fetch('timeline.json')).json(), C = T.cues, FPS = T.fps;
const when = (name, nth = 0) => T.voices.filter((v) => v[0] === name)[nth][1];
const INK = '#14222c', NAVY = '#1d3b55', PAPER = '#f7f6f1', SUN = '#f6c445', GREEN = '#3f6b59', WALL = '#cfe0d6', LOW = '#9fc2b1';
const film = document.getElementById('film');
const css = (e, s) => { for (const k in s) e.style[k] = typeof s[k] === 'number' && !/opacity|zIndex|fontWeight|lineHeight/.test(k) ? `${s[k]}px` : s[k]; return e; };
const el = (parent, cls = 'abs', style = {}, text) => { const e = document.createElement('div'); e.className = cls; css(e, style); if (text !== undefined) e.textContent = text; parent.append(e); return e; };
const move = (e, x = 0, y = 0, s = 1, r = 0, o = 1) => { e.style.transform = `translate(${x}px,${y}px) scale(${s}) rotate(${r}deg)`; e.style.opacity = o; };
const type = (text, p) => [...text].slice(0, Math.round([...text].length * clamp(p))).join('');

const pics = {};
async function picture(name, src = `../build/cap/${name}.png`) { const i = new Image(); i.src = src; await i.decode(); pics[name] = i; }
const typed = Array.from({ length: 25 }, (_, i) => `h_${String(i).padStart(2, '0')}`);
await Promise.all(['s3_0', 's3_2', 's3_4', 'note', 'note0', 'request', 'setups', 'w_deaf', 'w_focus', 'w_blind', 'w_physical', ...typed].map((n) => picture(n)));
/** Part of a real app picture. crop is [left, top, right, bottom] from 0 to 1; wide is its width on screen. */
function shot(parent, name, [l, t, r, b], wide, style = {}) {
  const { width, height } = pics[name], k = wide / ((r - l) * width);
  return el(parent, 'shot', { width: wide, height: (b - t) * height * k, backgroundImage: `url(${pics[name].src})`, backgroundSize: `${width * k}px ${height * k}px`, backgroundPosition: `${-l * width * k}px ${-t * height * k}px`, ...style });
}

const scenes = [];
/** A scene lives from a to b. draw gets the time since a. */
function scene(a, b, back, build) { const root = el(film, 'scene', { background: back, visibility: 'hidden' }); scenes.push({ a, b, root, draw: build(root) }); return root; }

// ---------------------------------------------------------------- 3D: one renderer, moved to wherever a scene needs it
const gl = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFSoftShadowMap;
gl.toneMapping = THREE.ACESFilmicToneMapping;
const view = { w: 0, h: 0 };
function shootTo(root, s, cam, w, h, style = {}) {
  if (gl.domElement.parentNode !== root) root.prepend(gl.domElement);
  if (view.w !== w || view.h !== h) { gl.setPixelRatio(1); gl.setSize(w, h); view.w = w; view.h = h; }
  css(gl.domElement, { left: 0, top: 0, zIndex: 0, ...style });
  cam.aspect = w / h; cam.updateProjectionMatrix();
  gl.render(s, cam);
}

// Kiran
const stage = new THREE.Scene(), eye = new THREE.PerspectiveCamera(24, 1, 0.05, 30);
const keyLight = new THREE.DirectionalLight('#fff1dc', 3.1); keyLight.position.set(1.2, 2.9, 2.6); keyLight.target.position.set(0, 1.35, 0); keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048); Object.assign(keyLight.shadow.camera, { left: -1, right: 1, top: 1, bottom: -1, near: 0.5, far: 7 }); keyLight.shadow.radius = 5; keyLight.shadow.normalBias = 0.012;
const rimLight = new THREE.DirectionalLight('#bcd6ff', 1.8); rimLight.position.set(-1.8, 2.2, -0.7); rimLight.target.position.set(0, 1.2, 0);
stage.add(new THREE.HemisphereLight('#fbfaf4', '#8a93a6', 2.4), keyLight, keyLight.target, rimLight, rimLight.target);
const kiran = await Character.load(stage);
kiran.root.traverse((o) => { if (o.isMesh) for (const m of [o.material].flat()) if (/gloss|white|dark/.test(m.name)) m.roughness = 0.95; });
const S = (n) => ({ mouthSmileLeft: n, mouthSmileRight: n });
const MOODS = {
  rest: [HOME, S(0.4)],
  listen: [{ ...HOME, head: [3, 0, 4], neck: [2, 0, 1] }, { ...S(0.35), browInnerUp: 0.2 }],
  lean: [{ ...HOME, head: [4, 5, -5], neck: [4, 0, -1], upperChest: [3, 0, 0] }, { ...S(0.45), browInnerUp: 0.35 }],
  glad: [{ ...HOME, head: [-1, 3, 3] }, { ...S(0.85), cheekSquintLeft: 0.5, cheekSquintRight: 0.5, browOuterUpLeft: 0.35, browOuterUpRight: 0.35 }],
  blunt: [HOME, { ...S(0.05), browOuterUpLeft: 0.15, browOuterUpRight: 0.15 }],
};
const look = (x, y, d, ty = y) => { eye.position.set(x, y, d); eye.lookAt(x, ty, 0); };
// portraits for the quick cuts, taken with the same camera
const FACES = {};
for (const [n, back] of [['rest', LOW], ['listen', '#e9c9a8'], ['lean', '#b9c9dc'], ['glad', SUN]]) {
  kiran.pose(MOODS[n][0], true); kiran.express(MOODS[n][1]); kiran.nextBlink = 1e9;
  for (let i = 0; i < 60; i++) kiran.update(1 / 30);
  look(0, 1.56, 1.75); stage.background = new THREE.Color(back);
  shootTo(film, stage, eye, 700, 700);
  await picture(n, gl.domElement.toDataURL('image/jpeg', 0.95)); FACES[n] = pics[n].src;
}
stage.background = null; kiran.nextBlink = kiran.time + 2;

// voices
const audio = new OfflineAudioContext(1, 48000, 48000), sound = {}, loud = {};
for (const name of new Set(T.voices.map((v) => v[0]))) {
  sound[name] = await audio.decodeAudioData(await (await fetch(`../build/vo/${name}.wav`)).arrayBuffer());
  const x = sound[name].getChannelData(0), e = [];
  for (let i = 0; i < x.length; i += 480) { let s = 0; for (let k = i; k < Math.min(i + 480, x.length); k++) s += x[k] ** 2; e.push(Math.sqrt(s / 480)); }
  const top = [...e].sort((a, b) => a - b)[Math.floor(e.length * 0.96)];
  loud[name] = e.map((v, i) => clamp(((e[i - 1] ?? 0) + v * 2 + (e[i + 1] ?? 0)) / 4 / top, 0, 1.15));
}
const level = (t, names) => { for (const [n, a] of T.voices) { if (!names.includes(n)) continue; const i = Math.floor((t - a) * 100); if (i >= 0 && i < loud[n].length) return loud[n][i]; } return 0; };

// the dark room: a chair in a cone of light, and a clock
const room = new THREE.Scene(), dolly = new THREE.PerspectiveCamera(30, 16 / 9, 0.05, 40);
room.background = new THREE.Color('#05070a'); room.fog = new THREE.FogExp2('#05070a', 0.13);
const grime = (() => { const c = Object.assign(document.createElement('canvas'), { width: 1024, height: 1024 }), g = c.getContext('2d'); g.fillStyle = '#777'; g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 2600; i++) { const x = Math.random() * 1024, y = Math.random() * 1024, r = 4 + Math.random() ** 3 * 120, s = g.createRadialGradient(x, y, 0, x, y, r); s.addColorStop(0, `rgba(${Math.random() < 0.5 ? '20,20,20' : '230,230,230'},.05)`); s.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = s; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 3); return t; })();
const ground = new THREE.Mesh(new THREE.PlaneGeometry(24, 24), new THREE.MeshStandardMaterial({ color: '#5d6266', roughnessMap: grime, map: grime, roughness: 0.72, metalness: 0.15 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true;
const lamp = new THREE.SpotLight('#ffd9a0', 130, 12, 0.42, 0.55, 2); lamp.position.set(0.25, 4.3, 0.3); lamp.target.position.set(0, 0, 0); lamp.castShadow = true; lamp.shadow.mapSize.set(2048, 2048); lamp.shadow.radius = 5; lamp.shadow.bias = -0.0004;
const edge = new THREE.DirectionalLight('#6f9bd0', 0.3); edge.position.set(-4, 2, -4);
room.add(ground, lamp, lamp.target, edge, new THREE.AmbientLight('#26303c', 0.7));
const beam = new THREE.Mesh(new THREE.ConeGeometry(1.86, 4.3, 64, 1, true), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
  vertexShader: 'varying float h;varying vec3 n,v;void main(){h=uv.y;vec4 p=modelViewMatrix*vec4(position,1.);n=normalize(normalMatrix*normal);v=normalize(-p.xyz);gl_Position=projectionMatrix*p;}',
  fragmentShader: 'varying float h;varying vec3 n,v;void main(){float f=pow(abs(dot(n,v)),2.2);gl_FragColor=vec4(1.,.84,.6,f*mix(.0,.17,h*h));}' }));
beam.position.set(0.12, 2.15, 0.15); room.add(beam);
{
  const steel = new THREE.MeshStandardMaterial({ color: '#8d969c', roughness: 0.3, metalness: 0.85 }), wood = new THREE.MeshStandardMaterial({ color: '#9a5f33', roughness: 0.5 });
  const g = new THREE.Group(), plank = (w, h) => { const s = new THREE.Shape(), k = 0.05; s.moveTo(-w + k, -h); s.lineTo(w - k, -h); s.quadraticCurveTo(w, -h, w, -h + k); s.lineTo(w, h - k); s.quadraticCurveTo(w, h, w - k, h); s.lineTo(-w + k, h); s.quadraticCurveTo(-w, h, -w, h - k); s.lineTo(-w, -h + k); s.quadraticCurveTo(-w, -h, -w + k, -h); return new THREE.ExtrudeGeometry(s, { depth: 0.018, bevelSize: 0.004, bevelThickness: 0.004, bevelSegments: 3 }); };
  const add = (geo, x, y, z, rx) => { const m = new THREE.Mesh(geo, wood); m.position.set(x, y, z); m.rotation.x = rx; m.castShadow = m.receiveShadow = true; g.add(m); };
  add(plank(0.21, 0.21), 0, 0.44, 0, -Math.PI / 2); add(plank(0.21, 0.11), 0, 0.74, -0.215, -0.12);
  const pole = (a, b) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 1, 14), steel), p = new THREE.Vector3(...a), q = new THREE.Vector3(...b); m.position.copy(p).add(q).multiplyScalar(0.5); m.scale.y = p.distanceTo(q); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.sub(p).normalize()); m.castShadow = true; g.add(m); };
  for (const k of [-0.18, 0.18]) { pole([k, 0, 0.2], [k, 0.44, 0.17]); pole([k, 0, -0.24], [k, 0.44, -0.18]); pole([k, 0.44, -0.18], [k, 0.84, -0.227]); }
  g.rotation.y = -0.45; room.add(g);
}
const clock = new THREE.Scene(), clockEye = new THREE.PerspectiveCamera(30, 16 / 9, 0.05, 20); clock.background = new THREE.Color('#07090c');
const hand2 = new THREE.Group();
{
  const c = Object.assign(document.createElement('canvas'), { width: 2048, height: 2048 }), g = c.getContext('2d'); g.fillStyle = '#e9e4d6'; g.fillRect(0, 0, 2048, 2048); g.translate(1024, 1024); g.fillStyle = '#17191b';
  for (let i = 0; i < 60; i++) { g.save(); g.rotate(i * Math.PI / 30); const big = i % 5 === 0; g.fillRect(big ? -11 : -4, -960, big ? 22 : 8, big ? 120 : 60); g.restore(); }
  await document.fonts.load('600 40px AnekFull'); g.font = '600 190px AnekFull'; g.textAlign = 'center'; g.textBaseline = 'middle'; for (let i = 1; i <= 12; i++) g.fillText(i, Math.sin(i * Math.PI / 6) * 730, -Math.cos(i * Math.PI / 6) * 730 + 18);
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 16;
  const face = new THREE.Mesh(new THREE.CircleGeometry(1, 96), new THREE.MeshStandardMaterial({ map, roughness: 0.7 })); face.receiveShadow = true;
  const ring = new THREE.Mesh(new THREE.TorusGeometry(1.04, 0.06, 32, 128), new THREE.MeshStandardMaterial({ color: '#30363b', roughness: 0.25, metalness: 0.9 })); ring.castShadow = true;
  const bar = (len, w, color, z, turn) => { const h = new THREE.Group(), m = new THREE.Mesh(new THREE.BoxGeometry(w, len, 0.012), new THREE.MeshStandardMaterial({ color, roughness: 0.4 })); m.position.y = len / 2 - 0.16; m.castShadow = true; h.add(m); h.position.z = z; h.rotation.z = turn; return h; };
  hand2.add(bar(1.05, 0.016, '#c9402f', 0.075, 0));
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.03, 32), new THREE.MeshStandardMaterial({ color: '#c9402f', roughness: 0.3 })); cap.rotation.x = Math.PI / 2; cap.position.z = 0.085;
  const light = new THREE.SpotLight('#ffe0b0', 60, 12, 0.5, 0.7, 2); light.position.set(-1.9, 2.1, 2.6); light.castShadow = true; light.shadow.mapSize.set(2048, 2048); light.shadow.radius = 4; light.shadow.bias = -0.0004;
  clock.add(face, ring, bar(0.72, 0.05, '#17191b', 0.03, -2.0), bar(0.98, 0.035, '#17191b', 0.05, -5.2), hand2, cap, light, new THREE.AmbientLight('#35455c', 0.7));
}

// ---------------------------------------------------------------- real footage, if it is there: build/clips/<name>/0001.jpg and so on
const clips = {};
try { Object.assign(clips, await (await fetch('build/clips/clips.json')).json()); } catch { /* no footage: every shot has a drawn version */ }
const reel = {};
await Promise.all(Object.entries(clips).map(async ([n, count]) => { reel[n] = await Promise.all(Array.from({ length: count }, async (_, i) => { const im = new Image(); im.src = `build/clips/${n}/${String(i + 1).padStart(4, '0')}.jpg`; await im.decode(); return im; })); }));
/** A frame of footage, filling a canvas. */
function footage(parent, name, w, h, style = {}) {
  if (!reel[name]) return null;
  const c = Object.assign(document.createElement('canvas'), { width: w, height: h }), g = c.getContext('2d'); css(c, style); parent.append(c);
  return (t, zoom = 1) => { const im = reel[name][clamp(Math.floor(t * FPS), 0, reel[name].length - 1)], k = Math.max(w / im.width, h / im.height) * zoom; g.drawImage(im, (w - im.width * k) / 2, (h - im.height * k) / 2, im.width * k, im.height * k); };
}

// ---------------------------------------------------------------- words
/** When each word is said, in seconds into the voice: longer words take longer, and silence takes none of them. */
function said(name, text, from = 0) {
  const all = text.split(' '), total = all.join('').length, heard = loud[name].map((v) => (v > 0.09 ? 1 : 0)), sum = heard.reduce((a, b) => a + b), out = [];
  let i = 0, n = 0, letters = 0;
  for (const w of all) { while (i < heard.length && (!heard[i] || n < (letters / total) * sum)) n += heard[i++]; out.push(i / 100 - from); letters += w.length; }
  return out;
}
/** Words that arrive one by one out of a blur. times: when each is said, from the start of the scene. */
function spoken(parent, text, times, style) {
  const box = el(parent, 'mid glow', { fontSize: 104, fontWeight: 600, top: 478, ...style });
  const ws = text.split(' ').map((w, i, all) => el(box, 'w', {}, w + (i < all.length - 1 ? ' ' : '')));
  return (t) => ws.forEach((w, i) => { const p = go(t, times[i] - 0.06, times[i] + 0.34); w.style.opacity = p; w.style.filter = `blur(${(1 - p) * 16}px)`; w.style.transform = `translateY(${(1 - p) * 22}px)`; });
}
const corners = (parent) => { const c = el(parent, 'abs', { left: 960, top: 540, width: 0, height: 0 }); const b = [0, 1, 2, 3].map((i) => el(c, 'abs', { width: 16, height: 16, borderColor: '#9aa5a4', borderStyle: 'solid', borderWidth: `${i < 2 ? 2 : 0}px ${i % 2 ? 2 : 0}px ${i < 2 ? 0 : 2}px ${i % 2 ? 0 : 2}px` })); return (w, h, o = 1) => { c.style.opacity = o; b.forEach((e, i) => css(e, { left: (i % 2 ? w / 2 - 16 : -w / 2), top: (i < 2 ? -h / 2 : h / 2 - 16) })); }; };

// ================================================================ act one: dark
const N1 = "You're in an interview, and you stop to think.", N3 = 'So we built an interviewer that waits.', N9 = 'You can practise the hard moments too.';
const N2 = said('n2', 'If you have a disability, you might need a little longer.', C.chair - when('n2'));
scene(0, C.clock, '#05070a', (r) => {
  const grade = 'grayscale(.55) sepia(.18) contrast(1.18) brightness(.52)', real = [['notes', 1.0, 1.06], ['phone', 1.95, 1.1], ['desk', 2.75, 1.02]].map(([n, a, z]) => ({ a, z, draw: footage(r, n, 1920, 1080, { filter: grade }), c: r.lastChild }));
  const say = spoken(r, N1, said('n1', N1, -when('n1')), { top: 712, fontSize: 86 });
  return (t) => {
    const now = real.findLast((c) => c.draw && t >= c.a);
    for (const c of real) if (c.draw) c.c.style.visibility = c === now ? 'inherit' : 'hidden';
    if (now) now.draw(t - now.a, now.z + (t - now.a) * 0.05);
    else { const a = 0.9 - t * 0.09; dolly.position.set(Math.sin(a) * 4.6, 1.05 + t * 0.05, Math.cos(a) * 4.6 - t * 0.25); dolly.lookAt(0, 0.78, 0); lamp.intensity = 130 * go(t, 0.1, 0.16, L) * (t > 0.24 && t < 0.3 ? 0.25 : 1); beam.visible = lamp.intensity > 60; shootTo(r, room, dolly, 1920, 1080); }
    say(t);
  };
});
scene(C.clock, C.slam, '#07090c', (r) => (t) => { // the pause, on a clock
  const tick = Math.floor(t * 2) / 2 + go(t % 0.5, 0, 0.09) * 0.5; hand2.rotation.z = -0.9 - tick * Math.PI / 15;
  clockEye.position.set(0.95 - t * 0.12, 0.1, 1.75 - t * 0.12); clockEye.lookAt(0.5, 0.16, 0); clockEye.rotation.z += -0.14;
  shootTo(r, clock, clockEye, 1920, 1080);
});
scene(C.slam, C.chair, PAPER, (r) => { const a = el(r, 'abs', { left: 150, top: 300, fontSize: 230, fontWeight: 700, lineHeight: 1, letterSpacing: '-6px' }, 'Thank you.'), b = el(r, 'abs', { left: 150, top: 530, fontSize: 230, fontWeight: 700, lineHeight: 1, letterSpacing: '-6px' }, 'Next question.'); return (t) => { const k = Math.exp(-t * 14) * 14; move(a, Math.sin(t * 95) * k, 0, 1 + t * 0.012); move(b, Math.sin(t * 95) * k, 0, 1 + t * 0.012, 0, t > 0.5 ? 1 : 0); }; });
scene(C.chair, C.dots, '#05070a', (r) => {
  const say = spoken(r, 'If you have a disability,', N2.slice(0, 5), { top: 250 }), say2 = spoken(r, 'you might need a little longer.', N2.slice(5), { top: 372 });
  return (t) => { lamp.intensity = 150; beam.visible = true; const a = -0.5 + t * 0.07; dolly.position.set(Math.sin(a) * 3.5, 0.75, Math.cos(a) * 3.5); dolly.lookAt(0, 1.0, 0); shootTo(r, room, dolly, 1920, 1080, { filter: 'brightness(.62)' }); say(t); say2(t); };
});
// a voice as points of light: they scatter, then settle into one steady line that opens into the bright half
scene(C.dots, C.drop, '#05070a', (r) => {
  const c = Object.assign(document.createElement('canvas'), { width: 1920, height: 1080 }), g = c.getContext('2d'); r.append(c);
  const P = Array.from({ length: 420 }, (_, i) => ({ x: Math.random() * 1920, y: Math.random() * 1080, i: i / 419, d: Math.random() * 0.5, s: 1.2 + Math.random() * 2.6, a: Math.random() * 6 }));
  const say = spoken(r, N3, said('n3', N3, C.dots - when('n3')), { top: 330 });
  return (t) => {
    g.fillStyle = '#05070a'; g.fillRect(0, 0, 1920, 1080); const open = go(t, 2.52, 2.8, into);
    for (const p of P) { const q = go(t, 0.1 + p.d, 1.5 + p.d, inOut), x = mix(p.x + Math.sin(t + p.a) * 30, 330 + p.i * 1260, q), wave = Math.sin(p.i * 38 + t * 9) * Math.sin(p.i * Math.PI) * 90 * level(C.dots + t, ['n3']) * q, y = mix(p.y + Math.cos(t * 0.8 + p.a) * 30, 690 + wave, q), s = p.s * mix(1, 1.15, q);
      const h = g.createRadialGradient(x, y, 0, x, y, s * 6); h.addColorStop(0, 'rgba(255,214,120,.95)'); h.addColorStop(0.18, 'rgba(246,196,69,.55)'); h.addColorStop(1, 'rgba(246,196,69,0)'); g.fillStyle = h; g.fillRect(x - s * 6, y - s * 6, s * 12, s * 12); }
    if (open > 0) { g.fillStyle = PAPER; const y0 = 690 * (1 - open), y1 = mix(692, 1080, open); g.fillRect(0, y0, 1920, y1 - y0); }
    say(t); r.querySelector('.mid').style.visibility = open > 0.15 ? 'hidden' : 'inherit';
  };
});

// ================================================================ act two: the app
const LANGS = [['English', 'Anek'], ['हिन्दी', 'Names'], ['বাংলা', 'Names'], ['தமிழ்', 'Names'], ['తెలుగు', 'Names'], ['मराठी', 'Names'], ['ગુજરાતી', 'Names'], ['ಕನ್ನಡ', 'Names'], ['മലയാളം', 'Names'], ['ਪੰਜਾਬੀ', 'Names'], ['ଓଡ଼ିଆ', 'Names']];
await Promise.all(LANGS.map(([w, f]) => document.fonts.load(`500 40px ${f}`, w)));
const word = (parent, i, size, style) => el(parent, 'abs', { fontFamily: LANGS[i][1], fontSize: size, fontWeight: 500, display: 'grid', placeItems: 'center', ...style }, LANGS[i][0]);

// 1. pieces of the app fly out from one small square, then step back for the name
scene(C.drop, C.race, PAPER, (r) => {
  const box = corners(r), core = el(r, 'abs', { left: 860, top: 440, width: 200, height: 200, overflow: 'hidden', borderRadius: 6, backgroundSize: 'cover' });
  const order = ['rest', 'listen', 'lean', 'glad'], far = [];
  const piece = (e, x, y, d, late) => { css(e, { left: x, top: y }); far.push({ e, dx: x + (parseFloat(e.style.width) || 300) / 2 - 960, dy: y + (parseFloat(e.style.height) || 200) / 2 - 540, d, late }); return e; };
  piece(shot(r, 'setups', [0.436, 0.3, 0.945, 0.86], 620), -90, 620, 1.1, 0.06);
  piece(word(r, 1, 150, { width: 430, height: 260, background: NAVY, color: PAPER }), 240, 90, 1.2, 0);
  piece(shot(r, 'note', [0.39, 0.29, 0.95, 0.45], 660), 1010, 905, 1.25, 0.1);
  piece(el(r, 'abs', { width: 300, height: 300, background: `url(${FACES.glad}) center/cover` }), 1230, 120, 1.05, 0.04);
  const five = piece(el(r, 'abs', { width: 330, height: 240, background: WALL, color: GREEN, fontSize: 190, fontWeight: 600, display: 'grid', placeItems: 'center' }, '5.0'), 1610, 420, 1.35, 0.14);
  piece(word(r, 3, 110, { width: 360, height: 170, background: SUN }), 560, 820, 1.3, 0.12);
  const hands = el(r, 'abs', { width: 470, height: 300, overflow: 'hidden' }), film1 = footage(hands, 'notes', 470, 300); if (film1) piece(hands, 1130, 575, 1.18, 0.1);
  const phone = el(r, 'abs', { width: 330, height: 220, overflow: 'hidden' }), film2 = footage(phone, 'phone', 330, 220); if (film2) piece(phone, 480, 395, 1.1, 0.07);
  piece(shot(r, 's3_4', [0.045, 0.66, 0.56, 0.76], 470, { borderRadius: 14 }), 720, 90, 1.15, 0.08);
  piece(word(r, 8, 90, { width: 380, height: 180, background: '#dfe6f0', color: NAVY }), -40, 330, 1.4, 0.16);
  const l1 = el(r, 'mid', { top: 430, fontSize: 124, fontWeight: 600, letterSpacing: '-2px' }), l2 = el(r, 'mid', { top: 568, fontSize: 84, fontWeight: 500, color: GREEN });
  const A = 'Interview practice', B = 'for people with disabilities';
  return (t) => {
    film1?.(t + 1.5); film2?.(t);
    const back = go(t, 0.9, 1.25, into), size = mix(0.5, 1.05, go(t, 0, 0.6, inOut)) * (1 - back);
    core.style.backgroundImage = `url(${FACES[order[Math.min(3, Math.floor(t / 0.25)) % 4]]})`; move(core, 0, 0, Math.max(size, 0.001)); box(232 * size, 232 * size, 1 - back);
    for (const p of far) { const q = go(t, 0.22 + p.late, 0.85 + p.late), s = Math.max(0.001, 1.18 * q * (1 - back)), k = mix(-1, (p.d - 1) * t * 0.12, q) * (1 - back) - back; move(p.e, p.dx * k, p.dy * k, s, 0, s < 0.02 ? 0 : 1); }
    five.textContent = clamp(t * 5, 0, 5).toFixed(1);
    const cur = (t * 2) % 1 < 0.6 || t < 3;
    l1.textContent = type(A, (t - 1.25) / 0.6); l2.textContent = type(B, (t - 1.95) / 1.1);
    for (const [l, on] of [[l1, t > 1.25 && t < 1.95], [l2, t >= 1.95 && cur]]) if (on) el(l, 'w', { width: 10, height: '0.72em', background: SUN, marginLeft: 8, verticalAlign: '-0.06em' });
    const gone = go(t, C.race - C.drop - 0.28, C.race - C.drop, into); move(l1, 0, -gone * 60, 1, 0, 1 - gone); move(l2, 0, -gone * 40, 1, 0, 1 - gone);
  };
});

// 2. the same answer, two listeners, one timer each
scene(C.race, C.ways[0], PAPER, (r) => {
  const cam = el(r, 'full', { overflow: 'visible' }), W = 850, H = 800, sides = [];
  const line2 = 'On the first day, only two children came.', at = said('p1', line2);
  ['A bot that stops at silence', 'Kiran'].forEach((name, i) => {
    const c = el(cam, 'card', { left: i ? 990 : 80, top: 150, width: W, height: H, background: i ? '#fff' : '#eceeed' });
    const top = el(c, 'abs', { left: 0, top: 0, width: W, height: 400, overflow: 'hidden', background: i ? `linear-gradient(${WALL} 72%,#5f8674 72%,#5f8674 72.6%,${LOW} 72.6%)` : '#d5dad9' });
    el(cam, 'tag', { left: i ? 992 : 82, top: 92, fontSize: 34, fontWeight: 600, color: INK }, name);
    const line = Object.assign(document.createElement('canvas'), { width: W, height: 90 }); css(line, { left: 0, top: 410 }); c.append(line);
    const words = el(c, 'abs', { left: 46, top: 510, width: W - 92, fontSize: 40 });
    const extra = el(c, 'abs', { left: 46, top: 566, fontSize: 52, fontWeight: 600 }), clockBox = el(c, 'abs', { left: 46, bottom: 26, fontSize: 118, fontWeight: 600, lineHeight: 1, fontVariantNumeric: 'tabular-nums' }), state = el(c, 'abs', { right: 46, bottom: 44, fontSize: 32, color: '#5b6a72' });
    sides.push({ c, top, line: line.getContext('2d'), words, extra, clockBox, state });
  });
  const orb = el(sides[0].top, 'abs', { left: 325, top: 100, width: 200, height: 200, borderRadius: '50%', background: 'radial-gradient(circle at 35% 30%,#fff,#aab4b6 70%)' });
  const next = el(sides[0].c, 'abs', { left: 0, top: 0, width: W, height: 400, background: INK, color: '#fff', fontSize: 92, fontWeight: 700, display: 'grid', placeItems: 'center' }, 'Next question.');
  const kbox = sides[1].top;
  return (t) => {
    const now = t + C.race, q = now - C.quiet, p = go(now, C.push, C.push + 0.8, inOut), wide = go(now, C.forty - 0.25, C.forty + 0.45, inOut);
    const near = p * (1 - wide * 0.55), inn = go(t, 0, 0.7);
    cam.style.transformOrigin = '1415px 620px'; cam.style.transform = `translate(${-455 * near}px,${mix(90 * (1 - inn), 0, near)}px) scale(${1 + near * 0.26})`;
    look(0, 1.53, mix(2.35, 1.95, go(now, C.quiet, C.forty, L)), 1.5); shootTo(kbox, stage, eye, 850, 400);
    sides.forEach((s, i) => {
      move(s.c, 0, (1 - go(t, i * 0.1, 0.8 + i * 0.1)) * 500);
      const stopped = !i && now >= C.cut, g = s.line; g.clearRect(0, 0, W, 90); g.strokeStyle = i ? SUN : '#8c999b'; g.lineWidth = 6; g.lineCap = 'round'; g.beginPath();
      for (let x = 46; x <= W - 46; x += 3) { const u = Math.min(now, stopped ? C.cut : 1e9) - (W - 46 - x) / 260, y = 45 + level(u, ['p1', 'p2']) * Math.sin(u * 47) * (0.7 + 0.3 * Math.sin(u * 83)) * 36; x === 46 ? g.moveTo(x, y) : g.lineTo(x, y); } g.stroke();
      s.words.textContent = line2.split(' ').filter((_, k) => now > when('p1') + at[k] - 0.05).join(' ');
      const sec = clamp(Math.min(q, stopped ? C.cut - C.quiet : 5), 0, 5), done = i && now > C.forty;
      s.clockBox.textContent = `${sec.toFixed(1)} s`; s.clockBox.style.color = i ? GREEN : stopped ? '#a33a2a' : '#5b6a72';
      s.state.textContent = q < 0 ? 'Listening' : stopped ? 'Cut off' : done ? 'Heard' : i ? 'Still listening' : 'Listening';
      if (i) { s.extra.innerHTML = ''; if (now > when('p2')) { const m = el(s.extra, 'w', { padding: '4px 14px 0', marginLeft: -14, background: SUN, borderRadius: 8 }, now > when('p2') + 0.75 ? 'By March, it was forty.' : 'By March,'); move(m, 0, 0, 1); } }
    });
    move(orb, 0, 0, 1 + level(now, ['p1']) * 0.12);
    next.style.visibility = now >= C.cut ? 'inherit' : 'hidden'; if (now >= C.cut) move(next, Math.sin(now * 95) * Math.exp(-(now - C.cut) * 14) * 10, 0);
    sides[0].c.style.filter = `brightness(${1 - 0.1 * p})`;
  };
});

// 3. one sentence, four people
const WAYS = [['I am', 'Deaf', 'so I', 'type my answers', 'w_deaf', '#dfe6f0'], ['I have', 'low vision', 'so the words', 'get bigger', 'w_blind', '#f8e6b4'], ['I have', 'ADHD', 'so Kiran', 'goes slower', 'w_focus', WALL], ['I have', 'a physical disability', 'so it is', 'hands free', 'w_physical', '#ead7c6']];
WAYS.forEach(([a, b, c, d, pic, tint], i) => scene(C.ways[i], C.ways[i + 1] ?? C.hard, PAPER, (r) => {
  const block = el(r, 'abs', { left: 1130, top: 0, width: 790, height: 1080, background: tint }), s = shot(r, pic, pic === 'w_blind' ? [0, 0, 1, 0.93] : [0, 0, 1, 1], 720, { left: 1090, top: 130 });
  const rows = [[a, b], [c, d]].map(([x, y], k) => { const e = el(r, 'abs', { left: 110, top: 300 + k * 235, whiteSpace: 'nowrap' }); el(e, 'abs', { top: 0, fontSize: 52, color: '#5b6a72' }, x); const v = el(e, 'abs', { top: 54, fontSize: b.length > 12 && !k ? 104 : 132, fontWeight: 600, lineHeight: 1.05, letterSpacing: '-2px' }), u = el(e, 'abs', { top: 206, height: 6, background: k ? SUN : NAVY, width: 0 }); return { v, u, y }; });
  return (t) => {
    move(block, 0, (1 - go(t, 0, 0.42)) * (i % 2 ? -1080 : 1080)); const p = go(t, 0.05, 0.6); move(s, (1 - p) * 420, 0, 1 + t * 0.015, (1 - p) * 5);
    rows.forEach((o, k) => { const q = clamp((t - 0.05 - k * 0.42) / 0.38); o.v.textContent = type(o.y, q); o.u.style.width = `${o.v.offsetWidth * go(t, 0.1 + k * 0.42, 0.6 + k * 0.42)}px`; });
  };
}));

// 4. the hard moment
scene(C.hard, C.ask, GREEN, (r) => {
  const real = footage(r, 'keys', 1920, 1080, { filter: 'brightness(.5) saturate(.8) contrast(1.1)' });
  const say = spoken(r, N9, said('n9', N9, C.hard - when('n9')), { fontSize: 96, top: 170 });
  return (t) => { if (real) real(t, 1.05 + t * 0.03); else { lamp.intensity = 170; beam.visible = true; const a = 0.75 + t * 0.09; dolly.position.set(Math.sin(a) * (3.9 - t * 0.25), 1.5, Math.cos(a) * (3.9 - t * 0.25)); dolly.lookAt(0, 0.62, 0); shootTo(r, room, dolly, 1920, 1080); } say(t); };
});
scene(C.ask, C.proof, PAPER, (r) => {
  const left = el(r, 'abs', { left: 0, top: 0, width: 860, height: 1080, overflow: 'hidden', background: `linear-gradient(${WALL} 64%,#5f8674 64%,#5f8674 64.6%,${LOW} 64.6%)` });
  const q = el(r, 'abs', { left: 940, top: 120, width: 900, fontSize: 82, fontWeight: 600, lineHeight: 1.06, letterSpacing: '-1px' }), hint = el(r, 'abs', { left: 940, top: 446, width: 880, height: 470, borderRadius: 22, overflow: 'hidden' });
  const s = shot(hint, 'h_00', [0.02, 0.285, 0.98, 0.76], 880, { left: 0, top: 0 }), letter = shot(r, 'request', [0.385, 0.04, 0.985, 1], 900, { left: 930, top: 40 });
  const Q = 'We did not arrange an interpreter today. Shall we just begin?';
  return (t) => {
    const now = t + C.ask; look(0, 1.55, mix(1.75, 1.5, go(t, 0, 5, L)), 1.52); shootTo(left, stage, eye, 860, 1080);
    move(left, -(1 - go(t, 0, 0.5)) * 860); q.textContent = type(Q, (now - when('n10') - 0.05) / 2.7);
    const h = go(now, C.type[0] - 0.7, C.type[0] - 0.1); move(hint, 0, (1 - h) * 160, 1, 0, h); s.style.backgroundImage = `url(${pics[typed[Math.round(go(now, ...C.type, L) * 24)]].src})`;
    const p = go(now, C.letter, C.letter + 0.55); move(letter, 0, (1 - p) * 1100, 1, (1 - p) * 4); q.style.opacity = hint.style.opacity * 0 + 1 - go(now, C.letter, C.letter + 0.3); if (p > 0) hint.style.opacity = 1 - go(now, C.letter, C.letter + 0.3);
  };
});

// 5. the note beside the words it came from
scene(C.proof, C.proof + 1.1, INK, (r) => { const real = footage(r, 'notes', 1920, 1080, { filter: 'brightness(.72) contrast(1.05)' }), w = el(r, 'mid', { top: 450, fontSize: 150, fontWeight: 600, color: '#fff' }); return (t) => { real?.(t + 2, 1.12 + t * 0.05); w.textContent = type('Then, your notes.', (t - 0.05) / 0.55); }; });
scene(C.proof + 1.1, C.grid, PAPER, (r) => {
  el(r, 'tag', { left: 120, top: 200, fontSize: 32 }, 'What you said'); el(r, 'tag', { left: 1010, top: 200, fontSize: 32 }, 'What the notes say');
  const l = el(r, 'abs', { left: 120, top: 270, width: 740, fontSize: 60, lineHeight: 1.28, fontWeight: 500 }), a = el(l, 'w', { whiteSpace: 'normal', display: 'inline' }, 'I started a reading hour at my local library. On the first day, only two children came. '), m = el(l, 'mark', { display: 'inline', fontWeight: 600 }, 'By March, it was forty.');
  const n = shot(r, 'note0', [0.385, 0.05, 0.985, 0.78], 800, { left: 1000, top: 270 }), k = 800 / (0.6 * 2360), hl = el(n, 'abs', { left: (0.40466 - 0.385) * 2360 * k - 6, top: (0.33666 - 0.05) * 1543 * k - 3, height: 0.04385 * 1543 * k + 6, background: SUN, mixBlendMode: 'multiply', borderRadius: 4 });
  const foot = el(r, 'abs', { left: 120, top: 800, fontSize: 60, fontWeight: 600, color: GREEN, whiteSpace: 'nowrap' });
  return (t) => {
    const now = t + C.proof + 1.1, p = go(now, C.mark, C.mark + 0.7, inOut); move(l, 0, (1 - go(t, 0, 0.6)) * 80, 1, 0, go(t, 0, 0.4)); move(n, 0, (1 - go(t, 0.12, 0.8)) * 700, 1);
    const near = go(now, C.mark - 0.2, C.grid + 0.6, (x) => 1 - (1 - x) ** 2); r.style.transformOrigin = '50% 46%'; r.style.transform = `scale(${1 + near * 0.065})`; // keeps moving in while the words are marked
    m.style.backgroundSize = `${p * 100}% 88%`; hl.style.width = `${0.2325 * 2360 * k * p + 10 * p}px`; a.style.opacity = 1 - 0.55 * p;
    foot.textContent = now < when('n11') + 0.1 ? '' : now < when('n11') + 1.55 ? 'Notes on what you said.' : 'Never on how you said it.'; move(foot, 0, 0);
  };
});

// 6. everything at once
scene(C.grid, C.end, INK, (r) => {
  const cell = (x, y, w, h, style = {}) => el(r, 'abs', { left: x, top: y, width: w, height: h, overflow: 'hidden', ...style });
  const g = [
    cell(0, 0, 640, 540, { background: NAVY, color: PAPER, fontSize: 170, display: 'grid', placeItems: 'center', fontWeight: 500 }), cell(640, 0, 640, 360, { background: `url(${FACES.glad}) center 30%/cover` }), cell(1280, 0, 640, 540, { background: PAPER }),
    cell(0, 540, 480, 540, { background: '#dfe6f0' }), cell(480, 540, 480, 540, { background: SUN, fontSize: 230, fontWeight: 600, display: 'grid', placeItems: 'center', fontVariantNumeric: 'tabular-nums' }), cell(640, 360, 640, 180, { background: WALL }), cell(960, 540, 640, 540, { background: LOW }), cell(1600, 540, 320, 540, { background: `url(${FACES.lean}) center/cover` }),
  ];
  const a = shot(g[2], 'note', [0.39, 0.05, 0.98, 0.75], 600, { left: 20, top: 20 }), b = shot(g[3], 's3_4', [0.03, 0.03, 0.97, 0.76], 640, { left: 40, top: 60 }), c = shot(g[5], 's3_4', [0.045, 0.66, 0.56, 0.76], 560, { left: 40, top: 36, borderRadius: 14 }), d = shot(g[6], 'setups', [0.436, 0.3, 0.945, 0.86], 760, { left: 50, top: 60 });
  const real = footage(g[7], 'phone', 320, 540), real2 = footage(g[5], 'keys', 640, 180, { zIndex: 0 }); if (real2) c.style.display = 'none';
  return (t) => { const i = Math.min(10, Math.floor(t / 0.22)); g[0].textContent = LANGS[i][0]; g[0].style.fontFamily = LANGS[i][1]; g[4].textContent = clamp(t * 2.1, 0, 5).toFixed(1); if (real) real(t); real2?.(t);
    g.forEach((e, k) => { const p = go(t, k * 0.035, 0.45 + k * 0.035); e.style.clipPath = `inset(${k % 2 ? (1 - p) * 100 : 0}% 0 ${k % 2 ? 0 : (1 - p) * 100}% 0)`; }); move(a, 0, -t * 26); move(b, -t * 20, 0); move(d, -t * 22, -t * 12); move(c, 0, 0, 1 + Math.exp(-Math.abs(t - 1.2) * 12) * -0.06); };
});

// 7. the last frame is the first thing Kiran asks
scene(C.end, T.length + 1, PAPER, (r) => {
  const q = el(r, 'mid', { top: 250, fontSize: 92, fontWeight: 600, letterSpacing: '-1px' }), f = el(r, 'abs', { left: 460, top: 420, width: 1000, height: 128, borderRadius: 16, background: '#fff', border: `4px solid ${INK}`, boxShadow: `0 0 0 6px ${SUN}`, fontSize: 56, padding: '28px 34px 0', textAlign: 'left' });
  const a = el(r, 'mid', { top: 690, fontSize: 60, fontWeight: 600 }, 'Interview practice for people with disabilities'), b = el(r, 'mid', { top: 780, fontSize: 38, color: GREEN }, 'In 11 languages. Built with Saaras, Prism, Sarvam 105B and Bulbul.'), c = el(r, 'mid', { top: 880, fontSize: 34, color: '#5b6a72' }, 'github.com/vedantsomwanshi2712-stack/sarvam-hackathon');
  return (t) => { const now = t + C.end; q.textContent = type('What job would you like to practise for?', (now - when('n12') + 0.1) / 1.6); const p = go(t, 0.1, 0.7); move(f, 0, (1 - p) * 60, 1, 0, p); f.textContent = type('A job in a library', (now - C.typed[0]) / (C.typed[1] - C.typed[0])); if (now < C.typed[1] || (t * 1.6) % 1 < 0.55) el(f, 'w', { width: 4, height: 58, background: INK, marginLeft: 5, verticalAlign: '-10px' });
    [a, b, c].forEach((e, i) => { const k = go(t, 2.0 + i * 0.12, 2.6 + i * 0.12); move(e, 0, (1 - k) * 30, 1, 0, k); }); };
});

// ---------------------------------------------------------------- Kiran's moods, talking, and the film grain
const PLAN = [[0, 'listen'], [C.quiet + 1.2, 'lean'], [C.forty + 1.2, 'glad'], [C.hard, 'blunt'], [C.type[0] - 0.4, 'listen']];
const talks = T.voices.filter(([n]) => n === 'n10').map(([n, a]) => ({ a, b: a + sound[n].duration, voice: readVoice(sound[n]) }));
let mood, talk, talking;
function act(t, dt) {
  const m = PLAN.findLast(([a]) => t >= a)[1], cue = talks.find((x) => t >= x.a - 0.25 && t < x.b);
  if (cue !== talking) { talk?.end(); talking = cue; talk = cue ? new Talking(kiran, cue.voice) : null; mood = null; }
  if (m !== mood) { mood = m; if (!talk) kiran.pose(MOODS[m][0]); kiran.express(MOODS[m][1]); }
  talk?.at(t - cue.a); kiran.update(dt);
}
const gg = document.getElementById('grain').getContext('2d'), tiles = Array.from({ length: 6 }, () => { const d = new ImageData(960, 540); for (let i = 0; i < d.data.length; i += 4) { const v = Math.random() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 15; } return d; });
let at = -1;
window.seek = (n) => {
  if (n <= at) throw new Error('Only forwards: reload to go back.');
  while (at < n) { at += 1; act(at / FPS, 1 / FPS); }
  const t = n / FPS + 1e-6;
  for (const s of scenes) { const on = t >= s.a && t < s.b; s.root.style.visibility = on ? 'visible' : 'hidden'; if (on) s.draw(t - s.a); }
  const dark = t < C.slam || (t >= C.chair && t < C.drop); gg.canvas.style.visibility = dark ? 'visible' : 'hidden'; if (dark) gg.putImageData(tiles[n % 6], 0, 0);
};
window.ready = true;
