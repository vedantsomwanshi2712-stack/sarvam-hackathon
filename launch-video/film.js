// The launch film: one long office wall, one camera, one voice line.
// Nothing runs on real time. render.js calls seek(frame) and takes a picture.
import * as THREE from 'three';
import { Character } from '../web/character/character.js';
import { HOME, Talking, readVoice } from '../web/character/talking.js';

// ---------------------------------------------------------------- helpers
let seed = 7;
Math.random = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; // same film every time
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, p) => a + (b - a) * p;
const inOut = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
const out = (p) => 1 - (1 - p) ** 4;
const into = (p) => p ** 3;
const go = (t, a, b, ease = inOut) => ease(clamp((t - a) / (b - a)));
const SMILE = (n) => ({ mouthSmileLeft: n, mouthSmileRight: n });

const T = await (await fetch('timeline.json')).json();
const C = T.cues;
const FPS = T.fps, LEAD = T.lead; // the first question is at 0, so the opening words are at minus 4
const when = (name, nth = 0) => T.voices.filter((v) => v[0] === name)[nth][1];

const INK = '#14222c', NAVY = '#1d3b55', NIGHT = '#122a3e', PAPER = '#f7f9f6', MARIGOLD = '#f6c445';
const WALL = '#dbe7df', LOW = '#a9c5b6', LINE = '#5f8674', GREEN = '#3f6b59';
const BACK = -0.75, DADO = 1.2; // the wall, and the height of its painted line
const KX = 10, EX = 50; // where Kiran sits in the interview, and at the end

// ---------------------------------------------------------------- stage
const scene = new THREE.Scene();
scene.background = new THREE.Color(NIGHT);
const camera = new THREE.PerspectiveCamera(26, 16 / 9, 0.05, 60);
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(1920, 1080, false);
renderer.shadowMap.enabled = true;
document.getElementById('view').append(renderer.domElement);
const MAX = renderer.capabilities.getMaxAnisotropy();

const sky = new THREE.HemisphereLight('#fbfaf4', '#8a93a6', 1.7);
const key = new THREE.DirectionalLight('#fff1dc', 2.3);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -3.2, right: 3.2, top: 2.2, bottom: -2.2, near: 0.5, far: 9 });
key.shadow.radius = 6;
key.shadow.normalBias = 0.012;
const rim = new THREE.DirectionalLight('#bcd6ff', 1.3);
scene.add(sky, key, key.target, rim, rim.target);

const texture = (canvas) => {
  const t = new THREE.CanvasTexture(canvas);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = MAX;
  return t;
};
const canvasOf = (w, h, draw) => {
  const c = Object.assign(document.createElement('canvas'), { width: w, height: h });
  draw(c.getContext('2d'), w, h);
  return c;
};

// The night wall is flat colour. The day wall is two coats of paint, rolled on in strips.
const night = new THREE.Mesh(new THREE.PlaneGeometry(120, 12), new THREE.MeshBasicMaterial({ color: NIGHT }));
night.position.set(30, 1, BACK - 0.02);
scene.add(night);
// plaster: very faint, so the wall is not a flat fill
const plaster = texture(canvasOf(512, 512, (g, w, h) => {
  g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 900; i++) {
    const x = Math.random() * w, y = Math.random() * h, r = 8 + Math.random() * 50;
    const s = g.createRadialGradient(x, y, 0, x, y, r), v = Math.random() < 0.5 ? '0,0,0' : '255,255,255';
    s.addColorStop(0, `rgba(${v},.010)`); s.addColorStop(1, `rgba(${v},0)`);
    g.fillStyle = s; g.fillRect(x - r, y - r, r * 2, r * 2);
  }
}));
plaster.wrapS = plaster.wrapT = THREE.RepeatWrapping;
const paint = (color) => new THREE.MeshStandardMaterial({ color, map: plaster, roughness: 0.95 });
const upper = paint('#c3d8d2'), lower = paint('#8cb9a7'); // darker than the app's greens, because light is added
function strip(x0, x1, y0, y1, material) {
  const g = new THREE.PlaneGeometry(x1 - x0, 1);
  g.translate((x0 + x1) / 2, 0.5, 0);
  const uv = g.attributes.uv, p = g.attributes.position;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, p.getX(i) / 1.6, p.getY(i) * Math.abs(y1 - y0) / 1.6);
  if (y1 < y0) { g.translate(0, -1, 0); }
  const m = new THREE.Mesh(g, material);
  m.receiveShadow = true;
  m.position.set(0, y0, BACK);
  m.userData.tall = Math.abs(y1 - y0);
  scene.add(m);
  return m;
}
const rolls = [];
const N = 9, X0 = KX - 1.75, WIDE = 3.5 / N;
for (let i = 0; i < N; i++) {
  const x = X0 + i * WIDE, late = [0.1, 0.32, 0, 0.42, 0.16, 0.5, 0.06, 0.38, 0.24][i];
  rolls.push([strip(x, x + WIDE + 0.001, DADO, 4.5, upper), late], [strip(x, x + WIDE + 0.001, DADO, 0, lower), late + 0.18]);
}
const rest = [strip(X0 + 3.5, 90, DADO, 4.5, upper), strip(X0 + 3.5, 90, DADO, 0, lower), strip(-20, X0, DADO, 4.5, upper), strip(-20, X0, DADO, 0, lower)];
rest.forEach((m) => { m.scale.y = m.userData.tall; });
const dado = new THREE.Mesh(new THREE.PlaneGeometry(1, 0.011), new THREE.MeshStandardMaterial({ color: LINE, roughness: 0.9 }));
dado.position.set(0, DADO, BACK + 0.003);
dado.receiveShadow = true;
scene.add(dado);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(120, 6), new THREE.MeshStandardMaterial({ color: '#c9c3b4', map: plaster, roughness: 0.8 }));
floor.rotation.x = -Math.PI / 2;
floor.position.set(30, 0, BACK + 3);
floor.receiveShadow = true;
scene.add(floor);
const skirting = new THREE.Mesh(new THREE.BoxGeometry(120, 0.1, 0.02), new THREE.MeshStandardMaterial({ color: '#7fa392', roughness: 0.9 }));
skirting.position.set(30, 0.05, BACK + 0.01);
scene.add(skirting);

// Window light: a barred window with leaves moving outside, thrown on the wall.
const gobo = document.createElement('canvas');
gobo.width = gobo.height = 256;
const goboMap = texture(gobo);
const LEAVES = Array.from({ length: 46 }, () => [Math.random() * 256, Math.random() * 256, 8 + Math.random() * 13, Math.random() * 6.3, 0.4 + Math.random()]);
function drawWindow(t) {
  const g = gobo.getContext('2d');
  g.filter = 'blur(2.5px)';
  g.fillStyle = '#000'; g.fillRect(0, 0, 256, 256);
  g.fillStyle = '#fff';
  for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) g.fillRect(44 + i * 58, 34 + j * 96, 50, 88);
  g.fillStyle = 'rgba(0,0,0,.62)';
  for (const [x, y, r, a, s] of LEAVES) {
    if (x + y > 270) continue;
    g.save();
    g.translate(x + Math.sin(t * 0.7 * s + a) * 5, y + Math.sin(t * 0.5 * s + a * 2) * 3);
    g.rotate(a + Math.sin(t * 0.9 * s + a) * 0.16);
    g.beginPath(); g.ellipse(0, 0, r, r * 0.36, 0, 0, 7); g.fill();
    g.restore();
  }
  g.filter = 'none';
  goboMap.needsUpdate = true;
}
const sun = new THREE.SpotLight('#ffe3b0', 0, 0, 0.3, 0.1, 0);
sun.map = goboMap;
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
sun.shadow.camera.near = 1; sun.shadow.camera.far = 12;
sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);

// ---------------------------------------------------------------- lettering on the wall
const PX = 1000; // canvas pixels per metre of lettering
const signs = [];
class Sign {
  /** Words painted on the wall. em is the letter size in metres; x is the left edge (or centre), y the baseline. */
  constructor(text, { x, y, em, color = NAVY, weight = 600, font = 'AnekFull', z = BACK + 0.006, lit = true, align = 'left', wide = 100, back, px = PX }) {
    Object.assign(this, { text, x, y, em, color, weight, font, wide, back, px, align });
    this.canvas = document.createElement('canvas');
    const g = this.canvas.getContext('2d');
    this.set(g);
    this.width = g.measureText(text).width / px;
    this.pad = em * 0.12;
    this.w = this.width + this.pad * 2; this.h = em * 1.5;
    this.canvas.width = Math.ceil(this.w * px) + 4; this.canvas.height = Math.ceil(this.h * px) + 4;
    this.draw();
    this.map = texture(this.canvas);
    const material = lit
      ? new THREE.MeshStandardMaterial({ map: this.map, transparent: true, depthWrite: false, roughness: 0.95 })
      : new THREE.MeshBasicMaterial({ map: this.map, transparent: true, depthWrite: false });
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(this.w, this.h), material);
    this.mesh.receiveShadow = lit;
    this.mesh.renderOrder = 2;
    this.left = align === 'center' ? x - this.width / 2 : x;
    this.mesh.position.set(this.left - this.pad + this.w / 2, y + em * 0.3 + this.h / 2 - em * 0.72, z);
    this.mesh.visible = false;
    scene.add(this.mesh);
    signs.push(this);
  }
  set(g) {
    g.font = `${this.weight} ${this.em * this.px}px ${this.font}`;
    g.fontStretch = this.wide > 110 ? 'expanded' : this.wide < 90 ? 'condensed' : 'normal';
  }
  draw() {
    const g = this.canvas.getContext('2d');
    g.clearRect(0, 0, this.canvas.width, this.canvas.height);
    if (this.back) { g.fillStyle = this.back; g.beginPath(); g.roundRect(2, this.h * this.px * 0.17, this.w * this.px, this.h * this.px * 0.68, 0.03 * this.px); g.fill(); }
    this.set(g);
    g.fillStyle = this.color;
    g.fillText(this.text, this.pad * this.px + 2, (this.h - this.em * 0.42) * this.px);
  }
  /** Rolls up into place behind an invisible edge, and rolls away upwards. */
  roll(t, a, b = 1e9, time = 0.7) {
    this.mesh.visible = t > a && t < b + time * 0.7;
    if (this.mesh.visible) this.map.offset.y = t < b ? 1 - go(t, a, a + time, out) : -go(t, b, b + time * 0.7, into);
    return this;
  }
}

// ---------------------------------------------------------------- the real app, on paper
const loader = new THREE.TextureLoader();
const pictures = {};
async function picture(name) {
  const t = await loader.loadAsync(`build/cap/${name}.png`);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = MAX;
  pictures[name] = t;
  return t;
}
const typed = Array.from({ length: 25 }, (_, i) => `h_${String(i).padStart(2, '0')}`);
await Promise.all(['s3_0', 's3_1', 's3_2', 's3_3', 's3_4', 'note', 'note0', 'request', 'w_deaf', 'w_focus', 'w_blind', 'w_physical', ...typed].map(picture));

/** A sheet of paper showing part of a picture. crop is [left, top, right, bottom] from 0 to 1. */
function sheet(name, high, crop = [0, 0, 1, 1], corner = 0.026) {
  const { width, height } = pictures[name].image;
  const [l, t, r, b] = crop, w = high * ((r - l) * width) / ((b - t) * height), h = high;
  const s = new THREE.Shape(), k = corner;
  s.moveTo(-w / 2 + k, -h / 2); s.lineTo(w / 2 - k, -h / 2); s.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + k);
  s.lineTo(w / 2, h / 2 - k); s.quadraticCurveTo(w / 2, h / 2, w / 2 - k, h / 2);
  s.lineTo(-w / 2 + k, h / 2); s.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - k);
  s.lineTo(-w / 2, -h / 2 + k); s.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + k, -h / 2);
  const g = new THREE.ShapeGeometry(s, 10), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, mix(l, r, p.getX(i) / w + 0.5), 1 - mix(b, t, p.getY(i) / h + 0.5));
  const group = new THREE.Group();
  const front = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: pictures[name] }));
  front.position.z = 0.0045;
  const edge = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.004, bevelEnabled: false, curveSegments: 10 }), new THREE.MeshStandardMaterial({ color: '#dfe6e0', roughness: 0.9 }));
  edge.castShadow = true;
  group.add(edge, front);
  group.visible = false;
  Object.assign(group.userData, { front, w, h });
  scene.add(group);
  return group;
}
const show = (s, name) => { s.userData.front.material.map = pictures[name]; };

// ---------------------------------------------------------------- the voice line
const ctx = new OfflineAudioContext(1, 48000, 48000);
const sound = {}, loud = {};
for (const name of new Set(T.voices.map((v) => v[0]))) {
  sound[name] = await ctx.decodeAudioData(await (await fetch(`build/vo/${name}.wav`)).arrayBuffer());
  const x = sound[name].getChannelData(0), step = 480, e = [];
  for (let i = 0; i < x.length; i += step) { let s = 0; for (let k = i; k < Math.min(i + step, x.length); k++) s += x[k] ** 2; e.push(Math.sqrt(s / step)); }
  const top = [...e].sort((a, b) => a - b)[Math.floor(e.length * 0.96)];
  loud[name] = e.map((v, i) => clamp(((e[i - 1] ?? 0) + v * 2 + (e[i + 1] ?? 0)) / 4 / top, 0, 1.15));
}
const said = T.voices.filter((v) => /^c\d/.test(v[0]));
const level = (t) => { for (const [n, a] of said) { const i = (t - a) * 100; if (i >= 0 && i < loud[n].length - 1) return mix(loud[n][Math.floor(i)], loud[n][Math.floor(i) + 1], i % 1); } return 0; };
const wiggle = (t, k = 1) => level(t) * (0.62 * Math.sin(t * 61 * k) + 0.38 * Math.sin(t * 97 * k + 1)) * (0.75 + 0.25 * Math.sin(t * 7));
class Ribbon {
  constructor(points, z) {
    this.n = points;
    this.g = new THREE.BufferGeometry();
    this.p = new Float32Array(points * 6);
    this.g.setAttribute('position', new THREE.BufferAttribute(this.p, 3));
    const index = [];
    for (let i = 0; i < points - 1; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    this.g.setIndex(index);
    this.mesh = new THREE.Mesh(this.g, new THREE.MeshBasicMaterial({ color: MARIGOLD, side: THREE.DoubleSide, transparent: true }));
    this.mesh.frustumCulled = false;
    this.mesh.position.z = z;
    scene.add(this.mesh);
  }
  /** f(i from 0 to 1) gives [x, y]. */
  draw(f, thick) {
    let [ax, ay] = f(0);
    for (let i = 0; i < this.n; i++) {
      const [x, y] = f(i / (this.n - 1)), [bx, by] = f(Math.min(1, (i + 1) / (this.n - 1)));
      let dx = bx - ax, dy = by - ay; const d = Math.hypot(dx, dy) || 1; dx /= d; dy /= d;
      if (d < 1e-7) { dx = 1; dy = 0; }
      this.p.set([x - dy * thick / 2, y + dx * thick / 2, 0, x + dy * thick / 2, y - dx * thick / 2, 0], i * 6);
      ax = x; ay = y;
    }
    this.g.attributes.position.needsUpdate = true;
  }
}
const line = new Ribbon(1500, BACK + 0.012);

// ---------------------------------------------------------------- fonts first, then every sign
const widths = Array.from({ length: 51 }, (_, i) => new FontFace(`W${i}`, `url(build/fonts/w${i}.ttf)`));
await Promise.all(widths.map((f) => f.load().then((x) => document.fonts.add(x))));
const LANGS = [['English', 'en'], ['हिन्दी', 'hi'], ['বাংলা', 'bn'], ['தமிழ்', 'ta'], ['తెలుగు', 'te'], ['मराठी', 'mr'], ['ગુજરાતી', 'gu'], ['ಕನ್ನಡ', 'kn'], ['മലയാളം', 'ml'], ['ਪੰਜਾਬੀ', 'pa'], ['ଓଡ଼ିଆ', 'od']];
await Promise.all([document.fonts.load('600 40px AnekFull'), document.fonts.load('expanded 600 40px AnekFull'), document.fonts.load('500 40px AnekFull'), ...LANGS.map(([w]) => document.fonts.load('500 40px Names', w)), document.fonts.load('500 40px Anek', 'English')]);

// 0. who this is about
const WHO = ['This candidate has a speech disability.', 'Some words take longer to come.'].map((s, i) => new Sign(s, { x: -0.86, y: DADO + 0.17 - i * 0.17, em: 0.1, color: i ? '#a9bccb' : PAPER, weight: i ? 500 : 600, lit: false }));

// 1. the bot
const PEN = 0.9, pen = (t) => (t - when('c1')) * PEN; // the first answer writes itself along the wall
const asked = new Sign('Tell me about something you are proud of.', { x: -0.86, y: DADO + 0.42, em: 0.088, color: '#a9bccb', weight: 500, lit: false });
const words = [];
let last = -1;
function answer(text, start, spans) { // each word lands where the pen is when it is said
  const list = text.split(' ');
  let x = Math.max(pen(start) + 0.02, last + 0.09);
  list.forEach((w, i) => {
    const s = new Sign(w, { x, y: DADO + 0.17, em: 0.15, color: PAPER, lit: false });
    s.at = start + spans[i];
    last = x + s.width;
    x = last + 0.038;
    words.push(s);
  });
}
answer('I started a reading hour at my local library.', when('c1'), [0, 0.12, 0.6, 0.72, 1.12, 1.5, 1.68, 1.9, 2.25]);
answer('On the first day, only two children came.', when('c2'), [0, 0.15, 0.28, 0.62, 1.45, 1.75, 2.05, 2.6]);
const HEAD = pen(C.slam);
const slab = new THREE.Group();
{
  const body = new THREE.Mesh(new THREE.BoxGeometry(3.2, 2.4, 0.09), new THREE.MeshBasicMaterial({ color: PAPER }));
  const side = new THREE.Mesh(new THREE.PlaneGeometry(0.09, 2.4), new THREE.MeshBasicMaterial({ color: '#8fa0a8' }));
  side.rotation.y = -Math.PI / 2; side.position.x = -1.6005;
  slab.add(body, side);
  scene.add(slab);
}
const next1 = new Sign('Thank you.', { x: 0, y: 0, em: 0.24, color: INK, lit: false, weight: 700, z: 0 });
const next2 = new Sign('Next question.', { x: 0, y: 0, em: 0.24, color: INK, lit: false, weight: 700, z: 0 });
for (const [s, y] of [[next1, 0.12], [next2, -0.16]]) { slab.add(s.mesh); s.mesh.position.set(-1.48 + s.w / 2, y, 0.047); }
const more1 = new Sign('There was one more sentence.', { x: HEAD + 0.12, y: DADO + 0.17, em: 0.15, color: PAPER, lit: false });

// 2. what if it waited?
const WX = HEAD + 3.2; // centre of this shot
const whatIf = new Sign('What if it', { x: WX - 0.93, y: DADO + 0.2, em: 0.2, color: PAPER, lit: false, font: 'W25', weight: 400 });
const waited = new Sign('waited?', { x: WX - 0.93 + whatIf.width + 0.04, y: DADO + 0.2, em: 0.2, color: MARIGOLD, lit: false, font: 'W50', weight: 400 });
const stretch = (sign, wdth) => { const f = `W${Math.round(clamp(wdth, 0, 50))}`; if (sign.font !== f) { sign.font = f; sign.draw(); sign.map.needsUpdate = true; } };

// 3. the pause
const COACH = ['Interview coach', 'for people with', 'disabilities.'].map((s, i) => new Sign(s, { x: KX + 0.24, y: DADO + 0.62 - i * 0.24, em: 0.195, color: NAVY }));
const COUNT = [1, 2, 3, 4, 5].map((n) => new Sign(String(n), { x: KX + 0.74, y: DADO + 0.06, em: 1.05, color: '#7da994', align: 'center', weight: 600, px: 800 }));
const quiet = new Sign('seconds of quiet', { x: KX + 0.76, y: DADO - 0.17, em: 0.105, color: NAVY, align: 'center' });
const march1 = new Sign('By March,', { x: KX + 0.24, y: DADO + 0.46, em: 0.23, color: NAVY });
const march2 = new Sign('it was forty.', { x: KX + 0.27, y: DADO + 0.15, em: 0.23, color: INK, back: MARIGOLD });
const TURN = ['Your turn ends', 'when you say so.'].map((s, i) => new Sign(s, { x: KX + 0.24, y: DADO + 0.46 - i * 0.23, em: 0.178, color: NAVY }));
const TURN2 = new Sign('Not when you go quiet.', { x: KX + 0.24, y: DADO - 0.13, em: 0.115, color: '#23483a' });
const HARD = ['The hard', 'moments.'].map((s, i) => new Sign(s, { x: KX - 1.5, y: DADO + 0.46 - i * 0.3, em: 0.26, color: NAVY }));
const NX = KX + 4.2;

// 5. four ways to do the same interview
const SX = 20, STEP = 2.3;
const WAYS = [['Type.', 'Deaf or hard of hearing', 'w_deaf'], ['Slower.', 'ADHD, autism or learning disability', 'w_focus'], ['Bigger.', 'Blind or low vision', 'w_blind'], ['Hands free.', 'Physical disability', 'w_physical']]
  .map(([word, who, pic], i) => {
    const x = SX + i * STEP;
    const s = sheet(pic, 0.9, pic === 'w_blind' ? [0, 0, 1, 0.927] : undefined);
    return { x, pic: s, word: new Sign(word, { x: x - 1.17, y: DADO + 0.16, em: i === 3 ? 0.235 : 0.32, color: NAVY }), who: new Sign(who, { x: x - 1.16, y: DADO - 0.13, em: 0.068, color: '#23483a', weight: 500 }), at: C.setups[i] };
  });

// 6. eleven languages, eleven chairs
const LX = 30.5, GAP = 1.5;
const TINT = [NAVY, PAPER, GREEN];
const tongues = LANGS.map(([name, code], i) => new Sign(name, {
  x: LX + i * GAP, y: i % 2 ? 1.42 : 1.86, em: [0.42, 0.46, 0.44][i % 3], align: 'center', color: TINT[i % 3], weight: 500, font: i ? 'Names' : 'Anek', px: 700,
}));
{
  const steel = new THREE.MeshStandardMaterial({ color: '#51636b', roughness: 0.4, metalness: 0.4 }), wood = new THREE.MeshStandardMaterial({ color: '#a8703f', roughness: 0.6 });
  const seat = new THREE.Shape(); { const w = 0.21, k = 0.05; seat.moveTo(-w + k, -w); seat.lineTo(w - k, -w); seat.quadraticCurveTo(w, -w, w, -w + k); seat.lineTo(w, w - k); seat.quadraticCurveTo(w, w, w - k, w); seat.lineTo(-w + k, w); seat.quadraticCurveTo(-w, w, -w, w - k); seat.lineTo(-w, -w + k); seat.quadraticCurveTo(-w, -w, -w + k, -w); }
  const slab = new THREE.ExtrudeGeometry(seat, { depth: 0.022, bevelSize: 0.004, bevelThickness: 0.004, bevelSegments: 2 });
  const leg = new THREE.CylinderGeometry(0.011, 0.011, 1, 10);
  const pole = (g, a, b) => { const m = new THREE.Mesh(leg, steel), p = new THREE.Vector3(...a), q = new THREE.Vector3(...b); m.position.copy(p).add(q).multiplyScalar(0.5); m.scale.y = p.distanceTo(q); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.sub(p).normalize()); m.castShadow = true; g.add(m); };
  for (let i = 0; i < 11; i++) {
    const g = new THREE.Group();
    const s = new THREE.Mesh(slab, wood); s.rotation.x = -Math.PI / 2; s.position.y = 0.44; s.castShadow = s.receiveShadow = true;
    const b = new THREE.Mesh(slab, wood); b.scale.set(1, 0.55, 1); b.position.set(0, 0.72, -0.21); b.rotation.x = -0.12; b.castShadow = true;
    g.add(s, b);
    for (const k of [-0.18, 0.18]) { pole(g, [k, 0, 0.2], [k, 0.44, 0.17]); pole(g, [k, 0, -0.24], [k, 0.44, -0.18]); pole(g, [k, 0.44, -0.18], [k, 0.82, -0.225]); }
    g.position.set(LX + i * GAP, 0, -0.38);
    g.rotation.y = Math.sin(i * 12.9) * 0.09;
    scene.add(g);
  }
}

// 7. the end
const EL = EX - 1.72;
const END = [new Sign('Take your', { x: EL, y: DADO + 0.5, em: 0.25, color: NAVY, font: 'W25', weight: 400 }), new Sign('time.', { x: EL, y: DADO + 0.2, em: 0.25, color: NAVY, font: 'W50', weight: 400 })];
const SMALL = [
  ['An interview coach for job seekers', 0.075, -0.105, 600], ['with disabilities, in 11 languages.', 0.075, -0.2, 600],
  ['Built with Saaras, Prism, Sarvam 105B and Bulbul', 0.047, -0.31, 500], ['github.com/vedantsomwanshi2712-stack/sarvam-hackathon', 0.047, -0.378, 500],
].map(([s, em, y, weight]) => new Sign(s, { x: EL, y: DADO + y, em, color: '#1b3a2f', weight, px: 1600 }));

const PART = [0, 0, 1, 0.755]; // down to the main buttons
const talkSheet = sheet('s3_0', 0.86, PART), hardSheet = sheet('h_00', 0.86, PART), letter = sheet('request', 0.9, [0.36, 0, 1, 1]);
const note = sheet('note0', 1.2);
const QUOTE = [0.40466, 0.33666, 0.23247, 0.04385]; // where the app marks the person's own words
const mark = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: pictures.note }));
note.add(mark);
// everything else on the page steps back while the person's words are marked
const veil = new THREE.Mesh(new THREE.PlaneGeometry(note.userData.w * 0.97, note.userData.h * 0.97), new THREE.MeshBasicMaterial({ color: PAPER, transparent: true, opacity: 0 }));
veil.position.z = 0.0048;
note.add(veil);
function sweep(p) {
  veil.material.opacity = 0.74 * p;
  const { w, h } = note.userData, [x, y, qw, qh] = QUOTE, wide = Math.max(1e-4, qw * p);
  mark.visible = p > 0;
  mark.scale.set(wide * w, (qh + 0.004) * h, 1);
  mark.position.set((x + wide / 2 - 0.5) * w, (0.5 - y - qh / 2) * h, 0.0052);
  const uv = mark.geometry.attributes.uv, t = 1 - y + 0.002, b = 1 - y - qh - 0.002;
  uv.setXY(0, x, t); uv.setXY(1, x + wide, t); uv.setXY(2, x, b); uv.setXY(3, x + wide, b);
  uv.needsUpdate = true;
}

// ---------------------------------------------------------------- Kiran
const kiran = await Character.load(scene);
kiran.root.traverse((o) => { if (o.isMesh) for (const m of [o.material].flat()) if (/gloss|white|dark/.test(m.name)) m.roughness = 0.95; }); // the window light made one eye glare
const LISTEN = [{ ...HOME, head: [3, 0, 4], neck: [2, 0, 1] }, { ...SMILE(0.35), browInnerUp: 0.2 }];
const MOODS = {
  asleep: [{ ...HOME, head: [13, 0, 0], neck: [6, 0, 0] }, { eyeBlinkLeft: 1, eyeBlinkRight: 1 }],
  rest: [HOME, SMILE(0.4)],
  listen: LISTEN,
  lean: [{ ...HOME, head: [4, 5, -5], neck: [4, 0, -1], upperChest: [3, 0, 0] }, { ...SMILE(0.45), browInnerUp: 0.35 }],
  glad: [{ ...HOME, head: [-1, 3, 3] }, { ...SMILE(0.85), cheekSquintLeft: 0.5, cheekSquintRight: 0.5, browOuterUpLeft: 0.35, browOuterUpRight: 0.35 }],
  blunt: [{ ...HOME, head: [0, 0, 0] }, { ...SMILE(0.05), browOuterUpLeft: 0.15, browOuterUpRight: 0.15 }],
  warm: [{ ...HOME, head: [1, 2, 3] }, SMILE(0.6)],
};
const PLAN = [[-LEAD, 'asleep'], [C.paint + 0.35, 'rest'], [23.4, 'listen'], [31.6, 'lean'], [C.forty, 'glad'], [40.2, 'rest'], [C.hard, 'rest'], [C.ask - 0.4, 'blunt'], [57.2, 'listen'], [72, 'warm']];
const NODS = [26.4, 28.0, 33.3, 38.2, 39.9, 59.9];
const talks = T.voices.filter((v) => v[0][0] === 'k' && !v[0].startsWith('k7')).map(([n, a]) => ({ a, b: a + sound[n].duration, voice: readVoice(sound[n]) }));
let mood, talk, talking;
function act(t, dt) {
  const [, m] = PLAN.findLast(([a]) => t >= a);
  const cue = talks.find((x) => t >= x.a - 0.25 && t < x.b);
  if (cue !== talking) {
    talk?.end(); talking = cue;
    talk = cue ? new Talking(kiran, cue.voice) : null;
    mood = null;
  }
  if (m !== mood) { mood = m; if (!talk) kiran.pose(MOODS[m][0]); kiran.express(MOODS[m][1]); }
  talk?.at(t - cue.a);
  const nod = NODS.find((a) => t >= a && t < a + 1.1);
  if (nod) { const n = 1 - (t - nod) / 1.1, d = Math.sin((1 - n) * Math.PI * 2) ** 2 * (0.5 + n); kiran.offsets.nod = { head: [d * 3.4, 0, 0], neck: [d * 1.5, 0, 0] }; } else delete kiran.offsets.nod;
  if (mood === 'asleep') { kiran.nextBlink = t + 3; kiran.nextLook = t + 3; }
  kiran.update(dt);
}

// ---------------------------------------------------------------- camera: [time, x, y, distance from Kiran's line, look x, look y]
function smoothKeys(keys, t) {
  const i = keys.findLastIndex((k) => t >= k[0]);
  if (i < 0) return keys[0].slice(1);
  if (i >= keys.length - 1) return keys.at(-1).slice(1);
  const a = keys[i], b = keys[i + 1], p = (b[7] ?? inOut)(clamp((t - a[0]) / (b[0] - a[0])));
  return a.slice(1, 6).map((v, k) => mix(v, b[k + 1], p));
}
const L = (p) => p;
const ROOM = [
  [17.75, WX, 1.34, 1.88, WX, 1.3], [19.5, KX + 0.4, 1.53, 2.5, KX + 0.4, 1.49], [23.0, KX + 0.42, 1.53, 2.36, KX + 0.42, 1.5, 0, L],
  [24.2, KX + 0.5, 1.53, 2.58, KX + 0.5, 1.51], [29.6, KX + 0.5, 1.53, 2.48, KX + 0.5, 1.51, 0, L],
  [31.0, KX + 0.3, 1.5, 2.35, KX + 0.3, 1.47], [35.9, KX + 0.27, 1.51, 1.95, KX + 0.27, 1.5, 0, L],
  [37.3, KX + 0.42, 1.5, 2.45, KX + 0.42, 1.46], [43.9, KX + 0.42, 1.5, 2.3, KX + 0.42, 1.46, 0, L],
  [45.0, NX - 0.5, 1.6, 2.95, NX - 0.02, 1.42], [46.7, NX - 0.3, 1.55, 2.75, NX, 1.42, 0, L],
  [48.1, NX + 0.12, 1.5, 1.5, NX + 0.16, 1.55], [50.0, NX + 0.2, 1.5, 1.38, NX + 0.18, 1.56, 0, L],
  [51.2, KX - 0.4, 1.5, 2.55, KX - 0.4, 1.46], [53.3, KX - 0.4, 1.5, 2.45, KX - 0.4, 1.46, 0, L],
  [54.2, KX - 0.02, 1.54, 1.75, KX - 0.02, 1.52], [57.0, KX, 1.54, 1.55, KX, 1.53, 0, L],
  [57.9, KX - 0.5, 1.53, 2.58, KX - 0.5, 1.51], [60.3, KX - 0.5, 1.53, 2.5, KX - 0.5, 1.51, 0, L],
  [61.4, KX - 0.5, 1.51, 2.4, KX - 0.5, 1.49], [63.6, KX - 0.52, 1.51, 2.3, KX - 0.52, 1.49, 0, L],
];
const marksEnd = when('l_od') + 0.22;
function shoot(t) {
  let v;
  if (t < 17.75) {
    // follow the pen, a little behind it; hold when the slab lands
    const follow = pen(Math.min(t, C.slam)) - 0.42;
    const start = go(t, 2.7, 4.2);
    let x = mix(0.06, Math.max(0.06, follow), start);
    const drop = go(t, 12.1, 13.4);
    x = mix(x, HEAD + 0.92, go(t, C.slam, C.slam + 0.4, out)); // the slab shoves the camera along
    x = mix(x, HEAD + 0.12 + more1.width / 2 + 0.02, drop);
    x = mix(x, WX, go(t, 14.55, 15.7));
    const d = mix(mix(2.05, 1.85, go(t, 0, 3, L)), 2.0, drop);
    const push = go(t, C.stretch[0], 17.75, L) * 0.12;
    v = [x, 1.34, d - push, x, 1.3];
    if (t > C.slam) { const k = Math.exp(-(t - C.slam) * 9) * 0.03; v[0] += Math.sin(t * 90) * k; v[1] += Math.cos(t * 77) * k; }
  } else if (t < 63.9) v = smoothKeys(ROOM, t);
  else if (t < C.wall) {
    let x = SX - 1.1;
    WAYS.forEach((w, i) => { x = mix(x, w.x, go(t, w.at - (i ? 0.36 : 0.3), w.at + (i ? 0.34 : 0.55))); });
    v = [x, 1.46, 2.52, x, 1.42];
  } else {
    // an even walk along the wall, in step with the voices
    const from = WAYS[3].x;
    let x;
    if (t < 73.3) x = mix(from, LX + 0.2, go(t, C.wall, 73.3, (p) => p * p * (2.2 - 1.2 * p)));
    else { const marks = T.voices.filter((w) => w[0].startsWith('l_')).map((w) => w[1] + 0.22), i = marks.findLastIndex((m) => t >= m); const a = marks[Math.max(0, i)], b = marks[i + 1] ?? a + 0.62; x = LX + (i + clamp((t - a) / (b - a), 0, 1)) * GAP + 0.2 * Math.exp(-(t - 73.3) * 4); }
    const wide = go(t, C.wall, 73.4);
    // and past the last name, all the way to Kiran
    const last = marksEnd, home = go(t, last, last + 2.6, (p) => 1 - (1 - p) ** 2), near = go(t, last, last + 2.4);
    if (t > last) x = mix(LX + 10 * GAP, EX - 0.58, home);
    v = [x, mix(mix(1.47, 1.34, wide), 1.51, near), mix(mix(2.52, 4.1, wide), 2.58 - 0.1 * go(t, last, T.length - LEAD, L), near), x, mix(mix(1.42, 1.3, wide), 1.47, near)];
  }
  const s = t < 17.75 ? 0.4 : 1; // a hand on the tripod
  const sx = Math.sin(t * 0.7) * 0.006 * s, sy = Math.sin(t * 0.53 + 2) * 0.004 * s;
  camera.position.set(v[0] + sx, v[1] + sy, v[2]);
  camera.lookAt(v[3], v[4], 0);
}

// ---------------------------------------------------------------- captions
const CAPS = [
  [when('k1'), "Hi, I'm Kiran, an interview coach for people with disabilities.", '', 23.4],
  [when('c4'), 'That is my answer.', 'you', 40.35],
  [when('k4'), 'I write you notes on what you said.', 'dark'], [when('k4') + 2.6, 'Never on how you said it.', 'dark', 49.8],
  [when('k5'), 'And we practise the hard moments.', '', 53.6],
  [when('k6'), 'We did not arrange an interpreter today. Shall we just begin?', '', 57.6],
  [when('k7a'), 'Type instead of talking.', 'dark'], [when('k7b'), 'Go slower.', 'dark'], [when('k7c'), 'Go bigger.', 'dark'], [when('k7d'), 'Go hands free.', 'dark', 71.9],
  [when('k8'), 'So, whenever you are ready.', '', 83.3],
];
let capped = -1;
function caption(t) {
  const i = CAPS.findLastIndex((c) => t >= c[0]), over = i < 0 || t > (CAPS[i][3] ?? CAPS[i + 1]?.[0] ?? 1e9), now = over ? -1 : i;
  if (now === capped) return;
  capped = now;
  const box = document.getElementById('cap');
  box.replaceChildren();
  if (now >= 0) box.append(Object.assign(document.createElement('span'), { textContent: CAPS[now][1], className: CAPS[now][2] ?? '' }));
}

// ---------------------------------------------------------------- every frame
/** Slides a sheet in from one side with a slight turn, and out again. */
function place(s, t, { x, y, z, turn = 0, from = [1.6, 0, 0.4], a, b, to = from, time = 0.95 }) {
  s.visible = t > a && t < b + 0.7;
  if (!s.visible) return;
  const p = go(t, a, a + time, out), q = go(t, b, b + 0.7, into);
  s.position.set(x + from[0] * (1 - p) + to[0] * q, y + from[1] * (1 - p) + to[1] * q + Math.sin(t * 0.9) * 0.003, z + from[2] * (1 - p) + to[2] * q);
  s.rotation.set(0, turn + (1 - p) * Math.sign(from[0] || 1) * -0.7 + q * 0.5 * -Math.sign(to[0] || 1), (1 - p) * -0.05);
}

function frame(t) {
  // act one: night
  WHO[0].roll(t, -LEAD + 0.25, -0.2); WHO[1].roll(t, -LEAD + 1.5, -0.1);
  asked.roll(t, 0.12, 3.0, 0.8);
  for (const w of words) w.roll(t, w.at - 0.06, 14.6, 0.32);
  const land = go(t, C.slam - 0.14, C.slam, (p) => p * p), leave = go(t, C.slab_out, C.slab_out + 0.5, into);
  slab.visible = t > C.slam - 0.14 && leave < 1;
  slab.position.set(HEAD + 1.62 + (1 - land) * 2.6 + leave * 3.4, 1.32, BACK + 0.14);
  next1.mesh.visible = next2.mesh.visible = true;
  more1.roll(t, C.one_more, 14.6);
  whatIf.roll(t, C.what_if, 17.25, 0.6); waited.roll(t, C.what_if + 0.35, 17.3, 0.6);
  if (t > 14 && t < 19) stretch(waited, mix(0, 50, go(t, ...C.stretch)));

  // the wall is painted, and the light comes on
  const day = t > 17.75;
  for (const [m, late] of rolls) { const p = go(t, C.paint + late, C.paint + late + 0.85); m.visible = p > 0; m.scale.y = m.userData.tall * Math.max(1e-4, p * (m.userData.tall > 2 ? 0.42 + 0.58 * p : 1)); }
  rest.forEach((m) => { m.visible = t > 21; });
  floor.visible = skirting.visible = t > 21;
  const on = day ? go(t, C.paint - 0.1, C.paint + 1.2) : 0;
  sky.intensity = mix(0.16, 1.6, on); key.intensity = mix(0.0, 2.0, on); rim.intensity = mix(0.9, 1.3, on);
  dado.visible = t > 21;
  dado.scale.x = 120; dado.position.x = 30;

  // the voice line
  line.mesh.visible = t > when('c1') && t < 45;
  if (t < 21.5) {
    const end = t < C.slam ? pen(t) : t < 14.7 ? HEAD : mix(HEAD, KX + 2, go(t, 14.7, 16.0));
    const start = Math.max(0, end - 7.5);
    line.draw((p) => { const x = mix(start, end, p), s = x / PEN + when('c1'); return [x, DADO + (x < HEAD ? wiggle(s) * 0.085 : 0)]; }, 0.0125);
    line.mesh.material.opacity = 1;
  } else {
    // second time: the line runs past a fixed pen, so the pause can be seen passing by
    const speed = 0.42, end = KX + 1.75;
    line.draw((p) => { const x = mix(KX - 1.7, end, p); return [x, DADO + wiggle(t - (end - x - 0.55) / speed, 0.5) * 0.075 * go(t, 23.4, 23.6)]; }, 0.0125);
    line.mesh.material.opacity = 1 - go(t, 43.2, 44.4);
  }

  // act two: the interview
  COACH.forEach((s, i) => s.roll(t, when('k1') + [1.5, 2.3, 2.8][i], 23.0));
  place(talkSheet, t, { x: KX + 0.9, y: 1.53, z: 0.02, turn: -0.1, a: C.sheet_in, b: C.pause[0] + 0.35 });
  show(talkSheet, t < when('c1', 1) + 2.9 ? 's3_0' : t < when('c2', 1) + 1.2 ? 's3_1' : t < when('c2', 1) + 3.05 ? 's3_2' : 's3_3');
  COUNT.forEach((s, i) => s.roll(t, C.count[i] - 0.12, C.count[i + 1] ? C.count[i + 1] - 0.2 : 35.95, 0.45));
  quiet.roll(t, C.count[0] + 0.1, 35.9);
  march1.roll(t, when('c3') + 0.02, 40.3); march2.roll(t, when('c3') + 1.0, 40.35);
  TURN[0].roll(t, C.turn + 0.05, 44.5); TURN[1].roll(t, C.turn + 0.75, 44.5); TURN2.roll(t, C.turn + 2.2, 44.5);

  place(note, t, { x: NX, y: 1.45, z: 0, turn: 0.12, a: 43.9, b: 50.3, from: [0, -0.4, 0.2], to: [0, 0, 0] });
  if (t > 50.9) note.visible = false;
  sweep(go(t, C.highlight + 0.5, C.highlight + 1.4));

  // act three: the hard moments
  HARD.forEach((s, i) => s.roll(t, C.hard + 0.25 + i * 0.16, 53.8));
  place(hardSheet, t, { x: KX - 0.9, y: 1.53, z: 0.02, turn: 0.1, from: [-1.6, 0, 0.4], a: 57.0, b: 60.5, to: [0, 1.5, 0] });
  show(hardSheet, typed[Math.round(go(t, ...C.type, L) * 24)]);
  place(letter, t, { x: KX - 0.95, y: 1.5, z: 0.06, turn: 0.07, from: [0, -1.5, 0.3], to: [0, 0, 0], a: C.request, b: 66 });

  WAYS.forEach((w) => {
    w.word.roll(t, w.at - (w.at < 65 ? 0.35 : 0.05), 1e9, 0.55); w.who.roll(t, w.at + 0.12, 1e9, 0.55);
    w.pic.visible = t > 63 && t < 74.5;
    const near = go(t, w.at - 0.35, w.at + 0.55, out);
    w.pic.position.set(w.x + 0.52, 1.42, 0.02); w.pic.rotation.y = mix(-0.75, -0.09, near);
  });
  tongues.forEach((s, i) => s.roll(t, T.voices.filter((v) => v[0].startsWith('l_'))[i][1] - 0.38, 1e9, 0.5));

  const end = t > 78.5;
  kiran.root.position.set(end ? EX : KX, -1.05 * (1 - go(t, 17.7, 18.5, out)), 0);
  kiran.root.rotation.y = 0;
  kiran.root.visible = day && (t < 45 || t > 50) && (t < 64 || end);
  stretch(END[1], mix(0, 50, go(t, 82.6, 84.2)));
  END.forEach((s, i) => s.roll(t, 80.8 + i * 0.16));
  SMALL.forEach((s, i) => s.roll(t, 83.3 + i * 0.12, 1e9, 0.8));

  // sheets are read before Kiran, but Kiran looks at the person
  shoot(t);
  const cx = camera.position.x;
  kiran.root.rotation.y = 0.75 * Math.atan2(clamp(cx - kiran.root.position.x, -1, 1), camera.position.z);
  key.position.set(cx + 1.1, 2.9, 2.6); key.target.position.set(cx, 1.35, 0);
  rim.position.set(cx - 1.8, 2.2, -1.6 + 0.9); rim.target.position.set(cx, 1.2, 0);
  const wx = t < 45 ? KX - 0.1 : t < 51 ? NX : t < 63.9 ? KX + 0.1 : cx;
  sun.position.set(wx - 3.4, 3.2, 3.4); sun.target.position.set(wx + 0.05, 1.62, BACK);
  sun.intensity = 1.9 * on;
  drawWindow(t);
  caption(t);
  document.body.style.background = NIGHT;
}

let at = -1;
/** Go to a frame. Kiran's movement builds up over time, so frames on the way are played but not drawn. */
window.seek = (n) => {
  if (n <= at) throw new Error('Only forwards: reload to go back.');
  while (at < n) { at += 1; act(at / FPS - LEAD, 1 / FPS); }
  frame(n / FPS - LEAD);
  renderer.render(scene, camera);
};
window.ready = true;
