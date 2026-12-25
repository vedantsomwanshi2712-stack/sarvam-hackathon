// Makes the character talk like a person. The whole voice clip is there before it plays,
// so this reads it first and plans the movement, instead of reacting late to the volume:
//
//   lips      open and wide for "aa" and "ee", round for "oo", teeth for "s", shut in short gaps
//   head      a small dip on the words that are stressed
//   hands     rest together, and open on some phrases
//   eyes      blink and glance between phrases
//
//   const talk = new Talking(character, readVoice(audioBuffer));
//   talk.at(secondsIntoTheVoice);   // once per frame, before character.update
//   talk.end();
import { REST, curl } from './character.js';

const RATE = 100; // plans per second
const SIZE = 512; // samples in each look at the sound

// ------------------------------------------------------------ reading the voice

function fft(re, im) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const turn = -2 * Math.PI / len;
    for (let k = 0; k < len / 2; k++) {
      const c = Math.cos(turn * k), s = Math.sin(turn * k);
      for (let i = k; i < n; i += len) {
        const j = i + len / 2, r = re[j] * c - im[j] * s, m = re[j] * s + im[j] * c;
        re[j] = re[i] - r; im[j] = im[i] - m; re[i] += r; im[i] += m;
      }
    }
  }
}

const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));
const soft = (x) => { const t = clamp(x); return t * t * (3 - 2 * t); };

/** Average each point with its neighbours. Looks both ways, so nothing arrives late. */
function blur(track, seconds) {
  const reach = Math.ceil(seconds * RATE * 2.5), out = new Float32Array(track.length);
  const weight = Array.from({ length: reach + 1 }, (_, i) => Math.exp(-0.5 * (i / (seconds * RATE)) ** 2));
  for (let i = 0; i < track.length; i++) {
    let sum = 0, all = 0;
    for (let k = -reach; k <= reach; k++) {
      const v = track[i + k];
      if (v !== undefined) { sum += v * weight[Math.abs(k)]; all += weight[Math.abs(k)]; }
    }
    out[i] = sum / all;
  }
  return out;
}

const share = (sorted, part) => sorted[Math.floor((sorted.length - 1) * part)] ?? 0;

export function readVoice(buffer) {
  const step = Math.max(1, Math.round(buffer.sampleRate / 16000)), rate = buffer.sampleRate / step;
  const raw = buffer.getChannelData(0), sound = new Float32Array(Math.floor(raw.length / step));
  for (let i = 0; i < sound.length; i++) {
    let sum = 0;
    for (let k = 0; k < step; k++) sum += raw[i * step + k];
    sound[i] = sum / step;
  }
  const count = Math.ceil(sound.length / rate * RATE) + 1;
  const make = () => new Float32Array(count);
  const loud = make(), low = make(), front = make(), hiss = make();
  const re = new Float32Array(SIZE), im = new Float32Array(SIZE);
  const bin = (hz) => Math.round(hz * SIZE / rate);
  const energy = (from, to) => { let e = 0; for (let b = bin(from); b < bin(to); b++) e += re[b] ** 2 + im[b] ** 2; return e; };
  const middle = (from, to) => { // where most of the sound sits between two pitches
    let e = 1e-9, sum = 0;
    for (let b = bin(from); b < bin(to); b++) { const p = re[b] ** 2 + im[b] ** 2; e += p; sum += p * b; }
    return sum / e * rate / SIZE;
  };
  for (let f = 0; f < count; f++) {
    const start = Math.round(f / RATE * rate) - SIZE / 2;
    let sum = 0;
    for (let i = 0; i < SIZE; i++) {
      const v = sound[start + i] ?? 0;
      sum += v * v;
      re[i] = v * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / SIZE));
      im[i] = 0;
    }
    loud[f] = Math.sqrt(sum / SIZE);
    fft(re, im);
    low[f] = middle(220, 1050); // higher when the jaw is open
    front[f] = middle(850, 2900); // higher for "ee", lower for "oo"
    hiss[f] = energy(3500, 7500) / (energy(150, 7500) + 1e-9);
  }

  const top = share([...loud].sort((a, b) => a - b), 0.95) || 1;
  for (let f = 0; f < count; f++) loud[f] = clamp(loud[f] / top);
  const voiced = (track) => [...track].filter((_, f) => loud[f] > 0.25 && hiss[f] < 0.3).sort((a, b) => a - b);
  const between = (track) => { // this voice's own lowest to highest, as 0 to 1
    const s = voiced(track), lo = share(s, 0.1), hi = Math.max(share(s, 0.9), lo + 1);
    return track.map((v) => clamp((v - lo) / (hi - lo)));
  };
  const lowly = between(low), fronty = between(front);

  const jaw = make(), wide = make(), round = make(), teeth = make(), shut = make();
  const talking = blur(loud, 0.09);
  for (let f = 0; f < count; f++) {
    const s = clamp((hiss[f] - 0.25) / 0.35) * clamp(loud[f] * 6);
    const v = clamp((loud[f] - 0.05) * 1.6) * (1 - s);
    jaw[f] = v * (0.3 + 0.7 * lowly[f]);
    wide[f] = v * soft((fronty[f] - 0.45) * 1.8);
    round[f] = v * soft((0.5 - fronty[f]) * 2) * (1 - 0.55 * lowly[f]);
    teeth[f] = s;
    shut[f] = clamp(1 - loud[f] * 9) * clamp(talking[f] * 5); // a short gap inside a word: p, b, m
  }

  // phrases are the stretches between pauses
  const phrases = [];
  for (let f = 0; f < count; f++) {
    if (loud[f] < 0.08) continue;
    const last = phrases.at(-1);
    if (last && f / RATE - last.end < 0.22) last.end = f / RATE; else phrases.push({ start: f / RATE, end: f / RATE });
  }
  const real = phrases.filter((p) => p.end - p.start > 0.15);

  // stressed words are the loudest moments, at least a third of a second apart
  const swell = blur(loud.map((v, f) => v * (0.6 + 0.4 * lowly[f])), 0.07), around = blur(swell, 0.45);
  const beats = [];
  for (let f = 1; f < count - 1; f++) {
    if (swell[f] < swell[f - 1] || swell[f] <= swell[f + 1]) continue;
    const size = clamp((swell[f] - around[f]) * 4.5);
    if (size < 0.25) continue;
    const last = beats.at(-1);
    if (last && f / RATE - last.time < 0.34) { if (size > last.size) Object.assign(last, { time: f / RATE, size }); } else beats.push({ time: f / RATE, size });
  }
  return {
    seconds: buffer.duration, phrases: real, beats,
    lips: { jaw: blur(jaw, 0.028), wide: blur(wide, 0.045), round: blur(round, 0.045), teeth: blur(teeth, 0.025), shut: blur(shut, 0.016) },
  };
}

// ------------------------------------------------------------ moving

const arms = (left, right) => ({
  leftUpperArm: left[0], leftLowerArm: left[1], leftHand: left[2],
  rightUpperArm: mirror(right[0]), rightLowerArm: mirror(right[1]), rightHand: mirror(right[2]),
});
const mirror = ([x, y, z]) => [x, -y, -z];
const TOGETHER = [[25, -5, -74], [0, -103, 0], [0, 0, 0]];
const HOLDING = [[17, -7, -74], [-26, -104, 0], [0, 0, 0]]; // as if holding the idea between the hands
const OPEN = [[8, -8, -73], [-46, -99, 0], [0, 0, 3]];
const LOOSE = [0.2, 0.28, 0.36, 0.44], EASY = [0.1, 0.18, 0.27, 0.35];
const pose = (left, right) => {
  const fingers = (arm) => (arm === OPEN ? EASY : LOOSE), thumb = (arm) => (arm === OPEN ? 0.55 : 0.8);
  return { ...REST, ...arms(left, right), ...curl('left', fingers(left), thumb(left)), ...curl('right', fingers(right), thumb(right)) };
};
export const HOME = pose(TOGETHER, TOGETHER);
const GESTURES = [pose(HOLDING, HOLDING), pose(HOLDING, OPEN), pose(OPEN, OPEN), pose(HOLDING, HOLDING), pose(OPEN, HOLDING), pose(TOGETHER, HOLDING)];

/** A dip that starts just before the beat, lands on it and comes back more slowly. */
const dip = (t) => (t < -0.16 || t > 0.42 ? 0 : t < 0 ? soft(1 + t / 0.16) : 1 - soft(t / 0.42));

export class Talking {
  constructor(character, voice, calm = false) {
    this.character = character;
    this.voice = voice;
    this.calm = calm;
    this.phrase = -1;
    // a different way of holding the head for each phrase; the last one tilts, as people do when they ask
    let side = Math.random() < 0.5 ? 1 : -1;
    this.plan = voice.phrases.map((p, i) => {
      side = -side;
      const last = i === voice.phrases.length - 1;
      return {
        ...p,
        head: last ? [1.5, side * 1.5, side * 4.5] : [Math.random() * 2 - 1, side * (2 + Math.random() * 3.5), side * (0.5 + Math.random() * 2)],
        brow: last ? 0.4 : 0.12 + Math.random() * 0.2,
      };
    });
    // the hands change on stressed words, not too often, and come back together after each phrase
    this.cues = [];
    let gesture = Math.floor(Math.random() * GESTURES.length), free = 0;
    for (const p of voice.phrases) {
      for (const b of voice.beats) {
        if (b.time < p.start || b.time > p.end - 0.4 || b.time < free || b.size < 0.45) continue;
        this.cues.push({ time: b.time - 0.3, hands: GESTURES[gesture++ % GESTURES.length] });
        free = b.time + 1.1 + Math.random() * 0.7;
      }
      this.cues.push({ time: p.end + 0.1, hands: HOME });
    }
    this.hands = HOME;
  }

  lip(name, seconds) {
    const track = this.voice.lips[name], at = clamp(seconds * RATE, 0, track.length - 1), i = Math.floor(at);
    return track[i] + ((track[i + 1] ?? track[i]) - track[i]) * (at - i);
  }

  at(seconds) {
    const c = this.character;
    // lips get ready a little before the sound
    const [jaw, wide, round, teeth, shut] = ['jaw', 'wide', 'round', 'teeth', 'shut'].map((n) => this.lip(n, seconds + 0.035));
    const open = Math.max(jaw * 0.52, teeth * 0.09) * (1 - shut * 0.8);
    c.speech = {
      jawOpen: open,
      mouthPucker: round * 0.5, mouthFunnel: round * 0.32,
      mouthStretchLeft: wide * 0.32 + teeth * 0.2, mouthStretchRight: wide * 0.32 + teeth * 0.2,
      mouthSmileLeft: wide * 0.14, mouthSmileRight: wide * 0.14,
      mouthUpperUpLeft: teeth * 0.28 + jaw * 0.12, mouthUpperUpRight: teeth * 0.28 + jaw * 0.12,
      mouthLowerDownLeft: teeth * 0.3 + jaw * 0.2, mouthLowerDownRight: teeth * 0.3 + jaw * 0.2,
      mouthPressLeft: shut * 0.4, mouthPressRight: shut * 0.4, mouthRollLower: shut * 0.2,
    };

    const now = this.plan.findLastIndex((p) => seconds > p.start - 0.3);
    if (now !== this.phrase) {
      this.phrase = now;
      if (now > 0 && Math.random() < 0.7) c.blink();
      if (now >= 0 && !this.calm) {
        if (now > 0 && now < this.plan.length - 1) c.glance();
      }
    }
    const p = this.plan[now];
    if (!this.calm) {
      this.hands = this.cues.findLast((cue) => seconds > cue.time)?.hands ?? HOME;
      const wanted = `${this.phrase} ${GESTURES.indexOf(this.hands)}`;
      if (wanted !== this.posed) { c.pose({ ...this.hands, head: p?.head ?? [0, 0, 0] }); this.posed = wanted; }
    }

    let beat = 0;
    for (const b of this.voice.beats) beat = Math.max(beat, b.size * dip(seconds - b.time));
    const brow = (p?.brow ?? 0) + beat * 0.14;
    Object.assign(c.speech, { browInnerUp: brow * 0.7, browOuterUpLeft: brow, browOuterUpRight: brow });
    if (this.calm) return;
    const arm = this.hands === HOME ? 0.3 : 1;
    c.offsets.talk = {
      head: [beat * 3.4, 0, 0], neck: [beat * 1.6, 0, 0], upperChest: [beat * 0.7, 0, 0],
      leftLowerArm: [0, beat * 5 * arm, 0], rightLowerArm: [0, -beat * 5 * arm, 0],
      leftHand: [0, 0, -beat * 5 * arm], rightHand: [0, 0, beat * 5 * arm],
    };
  }

  end() {
    this.character.speech = {};
    delete this.character.offsets.talk;
  }
}
