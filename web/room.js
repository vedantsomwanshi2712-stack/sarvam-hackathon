// The room Kiran sits in: a desk, a glass of chai, and a folded card with the person's name on it.
// The daylight moves as the interview goes on. The wall itself is drawn by style.css.
import * as THREE from 'three';

export const DESK = 0.985; // height of the desk top, in metres
const FONT = ['Anek', ...['Devanagari', 'Bangla', 'Gujarati', 'Kannada', 'Malayalam', 'Odia', 'Gurmukhi', 'Tamil', 'Telugu'].map((s) => `Anek ${s}`)].map((f) => `"${f}"`).join(', ');

function picture(width, height, draw) {
  const canvas = Object.assign(document.createElement('canvas'), { width, height });
  draw(canvas.getContext('2d'), width, height);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

/** Teak: long, slightly wavy grain. The numbers are fixed, so the desk is the same on every visit. */
function wood() {
  let seed = 7;
  const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  return picture(2048, 512, (g, w, h) => {
    g.fillStyle = '#a9713f';
    g.fillRect(0, 0, w, h);
    for (let i = 0; i < 420; i++) {
      const y = chance() * h, wave = chance() * 7, turn = chance() * 6;
      g.strokeStyle = chance() < 0.6 ? `rgba(84, 46, 20, ${0.05 + chance() * 0.13})` : `rgba(226, 172, 112, ${0.05 + chance() * 0.11})`;
      g.lineWidth = 0.6 + chance() * 2.6;
      g.beginPath();
      for (let x = 0; x <= w; x += 64) g.lineTo(x, y + Math.sin(x / 330 + turn) * wave);
      g.stroke();
    }
  });
}

function glassOfChai() {
  const glass = new THREE.Group();
  const side = [[0.024, 0], [0.026, 0.004], [0.029, 0.045], [0.034, 0.088]].map(([x, y]) => new THREE.Vector2(x, y));
  const chai = [[0, 0.007], [0.0235, 0.007], [0.0265, 0.045], [0.0295, 0.07], [0, 0.07]].map(([x, y]) => new THREE.Vector2(x, y));
  const tea = new THREE.Mesh(new THREE.LatheGeometry(chai, 40), new THREE.MeshStandardMaterial({ color: '#b5682c', roughness: 0.45 }));
  const cup = new THREE.Mesh(new THREE.LatheGeometry(side, 12), new THREE.MeshStandardMaterial({
    color: '#eef6f4', transparent: true, opacity: 0.22, roughness: 0.08, metalness: 0.1, side: THREE.DoubleSide, flatShading: true, depthWrite: false,
  }));
  tea.castShadow = true;
  glass.add(tea, cup);
  return glass;
}

export class Room {
  constructor(scene) {
    this.group = new THREE.Group();
    const grain = wood();
    const top = new THREE.Mesh(new THREE.BoxGeometry(7, 0.036, 0.62), new THREE.MeshStandardMaterial({ map: grain, roughness: 0.62 }));
    grain.wrapS = THREE.RepeatWrapping;
    grain.repeat.set(3, 1);
    top.position.set(0, DESK - 0.018, 0.46);
    top.receiveShadow = true;
    const front = new THREE.Mesh(new THREE.BoxGeometry(7, 0.8, 0.02), new THREE.MeshStandardMaterial({ color: '#7d5130', roughness: 0.8 }));
    front.position.set(0, DESK - 0.436, 0.7);
    const chai = glassOfChai();
    this.chai = chai;

    this.card = new THREE.Group();
    const paper = new THREE.MeshStandardMaterial({ color: '#e9e6dc', roughness: 0.9, side: THREE.DoubleSide });
    this.face = new THREE.MeshStandardMaterial({ color: '#fff', roughness: 0.9 });
    const flap = new THREE.PlaneGeometry(0.19, 0.076);
    const near = new THREE.Mesh(flap, this.face), far = new THREE.Mesh(flap, paper);
    const lean = 0.42;
    near.rotation.x = -lean; far.rotation.x = lean;
    near.position.set(0, 0.035, 0.0155); far.position.set(0, 0.035, -0.0155);
    near.castShadow = far.castShadow = true;
    this.card.add(near, far);
    this.spread(false);
    this.card.rotation.y = 0.16;
    this.card.visible = false;
    this.group.add(top, front, chai, this.card);
    scene.add(this.group);

    this.sun = scene.children.find((c) => c.isDirectionalLight && c.castShadow);
    this.sky = scene.children.find((c) => c.isHemisphereLight);
    this.morning = { color: this.sun.color.clone(), place: this.sun.position.clone(), sky: this.sky.intensity };
  }

  /** On a phone the picture is low and wide, so the things on the desk stand beside Kiran instead of in front. */
  spread(wide) {
    this.card.position.set(wide ? -0.47 : -0.115, DESK, wide ? 0.27 : 0.6);
    this.chai.position.set(wide ? 0.45 : 0.255, DESK, wide ? 0.27 : 0.47);
  }

  /** Writes the name on the card. No name, no card. */
  async name(text) {
    this.wanted = text;
    await document.fonts.load(`600 100px ${FONT}`, text || 'a').catch(() => {});
    if (this.wanted !== text) return; // the person typed on
    this.card.visible = Boolean(text);
    if (!text) return;
    this.face.map?.dispose();
    this.face.map = picture(920, 368, (g, w, h) => {
      g.fillStyle = '#efeeea';
      g.fillRect(0, 0, w, h);
      g.fillStyle = '#1d3b55';
      g.fillRect(60, h - 62, w - 120, 6);
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      let size = 190;
      do { g.font = `600 ${size}px ${FONT}`; size -= 6; } while (g.measureText(text).width > w - 120 && size > 40);
      g.fillText(text, w / 2, h / 2 - 14);
    });
    this.face.needsUpdate = true;
  }

  /** 0 is the morning light at the start, 1 is the evening light when the notes are ready. */
  day(part) {
    this.sun.color.copy(this.morning.color).lerp(new THREE.Color('#ffbf7d'), part * 0.8);
    this.sun.position.set(this.morning.place.x + part * 0.9, this.morning.place.y - part * 0.7, this.morning.place.z);
  }

  /** The end of the home page: the sky is dark, and a warm light stays on Kiran and the desk. */
  evening(part) {
    this.day(part);
    this.sky.intensity = this.morning.sky * (1 - part * 0.5);
  }
}
