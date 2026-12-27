// The pause test film, 1080 x 1350. render.js calls seek(frame) and takes a picture. Nothing runs on real time.
const T = await (await fetch('timeline.json')).json(), loud = await (await fetch('build/loud.json')).json(), shots = await (await fetch('build/g/times.json')).json();
const $ = (s) => document.querySelector(s), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, p) => a + (b - a) * p;
const out = (p) => 1 - (1 - p) ** 4, io = (p) => (p < 0.5 ? 8 * p ** 4 : 1 - (-2 * p + 2) ** 4 / 2);
const back = (p) => 1 + 2.2 * (p - 1) ** 3 + 1.2 * (p - 1) ** 2;
const go = (t, a, d, e = out) => e(clamp((t - a) / d));
const SUN = '#f6b73c', RED = '#ff7a5c', GREEN = '#7fd1a8', PAPER = '#f4f7f2', NAVY = '#14283b';
const el = (p, cls, css = '', text) => { const e = document.createElement('div'); e.className = cls; e.style.cssText = css; if (text !== undefined) e.textContent = text; p.append(e); return e; };
const A = T.answer, Q = A + T.quiet, S = A + T.spoke, X = A + T.stopped, B = A + T.back, D = A + T.done, K = A + T.kiran, E = T.end, C = T.cards;

// pictures are loaded when they are needed
const cache = new Map();
async function pic(src) { if (!cache.has(src)) { const i = new Image(); i.src = src; await i.decode(); cache.set(src, i); if (cache.size > 90) cache.delete(cache.keys().next().value); } return src; }

const room = $('#room'), top = $('#top');
function card(y) { const c = el(room, 'a card', `top:${y}px`), p = document.createElement('canvas'); p.width = 1512; p.height = 756; p.className = 'pic'; p.style.cssText = 'width:100%;height:100%'; c.append(p); return { c, g: p.getContext('2d'), ring: el(c, 'ring') }; }
const gem = card(76), kir = card(842);
const label = (y, text) => el(top, 'a who', `left:44px;top:${y}px`, text);
const gn = label(16, 'Gemini Live'), kn = label(782, 'Kiran, on Sarvam AI');
const gs = el(top, 'a state', 'right:36px;top:10px'), ks = el(top, 'a state', 'right:36px;top:776px');
const clock = el(top, 'a', 'left:0;width:1080px;text-align:center'); clock.id = 'clock';
const note = el(top, 'a', 'left:0;width:1080px;top:738px;text-align:center;font-size:30px;font-weight:600;color:#a9bccb');

// big words, one after another
function words(parent, css, text, colors = {}) { const box = el(parent, 'a big', css); return [box, text.split(' ').map((w, i) => { const s = document.createElement('span'); s.className = 'w'; s.textContent = `${w} `; if (colors[i]) s.style.color = colors[i]; box.append(s); return s; })]; }
const rise = (t, list, at, gap = 0.08) => list.forEach((s, i) => { const p = go(t, at + i * gap, 0.55); s.style.opacity = clamp(p * 1.6); s.style.transform = `translateY(${(1 - p) * 70}px) rotate(${(1 - p) * 5}deg)`; });
const [h1, w1] = words(top, 'left:70px;top:150px;width:940px;font-size:128px', 'What if you go quiet for');
const [h2, w2] = words(top, `left:70px;top:410px;width:1000px;white-space:nowrap;font-size:218px;color:${SUN}`, '6 seconds');
const [h3, w3] = words(top, 'left:70px;top:660px;width:940px;font-size:104px', 'in the middle of an interview answer?');
const said = el(top, 'a', 'left:70px;top:1000px;width:940px;font-size:44px;line-height:1.25;font-weight:500;color:#a9bccb');

// the last card
const end = el(top, 'a', `inset:0;background:${SUN};color:${NAVY}`);
const [, e1] = words(end, 'left:70px;top:110px;width:940px;font-size:150px', 'A pause is not the end.');
const [, e2] = words(end, 'left:70px;top:500px;width:940px;font-size:66px;line-height:1.08;font-weight:650;letter-spacing:-.01em', 'With Kiran, your turn ends only when you say so.');
const res = el(end, 'a', `left:70px;top:720px;width:940px;border-radius:30px;background:${NAVY};color:${PAPER};padding:32px 40px 20px`);
const row = (n, v, c) => { const r = el(res, '', 'display:flex;align-items:baseline;justify-content:space-between;font-size:44px;font-weight:600;line-height:1.3'); el(r, '', '', n); el(r, '', `color:${c};font-weight:750;font-size:50px`, v); };
el(res, '', 'font-size:32px;color:#a9bccb;font-weight:550;margin-bottom:10px', 'How long before it spoke in the 6 second pause');
row('Gemini Live, 3 tries', '2.1 s, 1.5 s, 1.9 s', RED); row('Kiran, 3 tries', 'waited every time', GREEN);
const url = el(end, 'a', 'left:70px;top:1010px;font-size:42px;font-weight:700', 'interview-practice-coach-7k6p.onrender.com');
const small = el(end, 'a', 'left:70px;top:1100px;width:940px;font-size:29px;line-height:1.32;font-weight:520', 'Tested on 27 December 2026. Gemini Live 1 in Google AI Studio with its default settings, told to act as an interviewer. The same recording was played to both. The candidate is a computer voice and the answer is made up.');

const line = $('#line').getContext('2d');
const SPAN = 3.2; // seconds of sound seen on each side of now
function wave(t) {
  line.clearRect(0, 0, 1080, 1350);
  if (t > E + 0.5) return;
  const p = go(t, C, 0.9, io), y = mix(1215, 660, p), tall = mix(105, 66, p), x0 = 540;
  const alpha = 1 - go(t, E, 0.4);
  const draw = (name, color, dir) => {
    const d = loud[name];
    for (let x = 4; x < 1080; x += 12) {
      const s = t + ((x - x0) / 540) * SPAN; if (s > t) break;
      const v = d[Math.floor(s * 100)] ?? 0; if (v < 0.02) continue;
      const h = 5 + v * tall * 1.5; line.fillStyle = color; line.globalAlpha = alpha * clamp(x / 160 + 0.1);
      line.beginPath(); line.roundRect(x - 3.500, dir < 0 ? y - h : dir > 0 ? y : y - h / 2, 7, dir ? h : h, 3.500); line.fill();
    }
  };
  line.globalAlpha = alpha * 0.85; line.fillStyle = '#5b7387'; line.fillRect(0, y - 1.500, 540, 3); line.globalAlpha = alpha * 0.25; line.fillRect(540, y - 1.500, 540, 3);
  draw('candidate', PAPER, 0); draw('gemini', RED, 0); draw('kiran', GREEN, 0);
  const now = Math.max(loud.candidate[Math.floor(t * 100)] ?? 0, loud.gemini[Math.floor(t * 100)] ?? 0, loud.kiran[Math.floor(t * 100)] ?? 0);
  line.globalAlpha = alpha; line.fillStyle = SUN; line.beginPath(); line.arc(x0, y, 10 + now * 12, 0, 7); line.fill();
}
const paint = (c, img, z, fx, fy, up = 0) => { c.g.fillStyle = '#191919'; c.g.fillRect(0, 0, 1512, 756); const w = img.width / z, h = img.height / z; c.g.imageSmoothingQuality = 'high'; c.g.drawImage(img, clamp(fx * img.width - w / 2, 0, img.width - w), clamp(fy * img.height - h / 2, 0, img.height - h), w, h, 0, -up, 1512, 756); };
const state = (e, text, fg, bg, t, at) => { e.textContent = text; e.style.color = fg; e.style.background = bg; const p = go(t, at, 0.45, back); e.style.transform = `scale(${mix(0.8, 1, p)})`; };

window.seek = async (n) => {
  const t = n / T.fps;
  // backdrop: two slow pools of light
  const heat = go(t, S, 0.4) * (1 - go(t, X, 0.8));
  $('#bg').style.background = `radial-gradient(900px 700px at ${50 + 8 * Math.sin(t / 3)}% 16%, rgba(${mix(44, 150, heat)},${mix(82, 62, heat)},${mix(112, 52, heat)},.85), transparent 70%), radial-gradient(900px 700px at ${50 - 8 * Math.sin(t / 3)}% 86%, rgba(52,106,92,.75), transparent 70%), #0d1c2a`;
  // opening
  rise(t, w1, 0.05); rise(t, w2, 0.55, 0.14); rise(t, w3, 1.25, 0.07);
  const off = go(t, C - 0.35, 0.5, (p) => p ** 3);
  h1.style.transform = `translateY(${-off * 700}px)`; h2.style.transform = `translateY(${-off * 800}px)`; h3.style.transform = `translateY(${off * 800}px)`;
  for (const h of [h1, h2, h3]) h.style.visibility = off >= 1 ? 'hidden' : 'visible';
  said.textContent = '"I studied commerce, and for two years I kept the accounts of a medical store."'; said.style.opacity = go(t, A + 0.1, 0.5) * (1 - off);
  // cards fly in, then the camera leans towards whoever matters
  const cards = t > C - 0.1 && t < E + 0.7;
  room.style.visibility = cards ? 'visible' : 'hidden';
  const lean = go(t, S - 0.05, 0.7, io) * (1 - go(t, X + 0.2, 0.8, io)), calm = go(t, X + 0.2, 0.9, io), kir2 = go(t, K - 0.6, 0.8, io);
  const a = go(t, C, 0.95), b = go(t, C + 0.14, 0.95), drift = Math.sin(t * 0.7) * 0.7;
  gem.c.style.transform = `translate3d(0,${(1 - a) * -760}px,${(1 - a) * -500 + lean * 34}px) rotateX(${(1 - a) * 50 - 1.2 + drift * 0.6}deg) rotateY(${drift + (1 - a) * -18}deg)`;
  kir.c.style.transform = `translate3d(0,${(1 - b) * 760}px,${(1 - b) * -500 - lean * 10 + kir2 * 24}px) rotateX(${(1 - b) * -50 + 1.2 - drift * 0.6}deg) rotateY(${-drift + (1 - b) * 18}deg)`;
  if (cards) {
    const r = t - A, g = shots.filter((s) => s[0] <= r).at(-1) ?? shots[0], src = await pic(`build/g/${g[1]}.png`);
    const near = go(t, S, 0.8, io) * (1 - go(t, B + 0.2, 0.9, io));
    paint(gem, cache.get(src), mix(1, 1.62, near), mix(0.5, 0.3, near), mix(0.5, 0.86, near), near * 60);
    const k = String(clamp(Math.floor((2.6333 + r) * 30) + 1, 1, T.kiran_frames)).padStart(4, '0'), src2 = await pic(`build/k/${k}.jpg`);
    const z = go(t, Q, 1.6, io) * 0.24;
    paint(kir, cache.get(src2), 1 + z, 0.44, 0.33);
  }
  gem.ring.style.border = `${heat * 8}px solid ${RED}`; gem.c.style.filter = `brightness(${mix(1, 0.45, go(t, D + 0.3, 0.8))})`;
  kir.ring.style.border = `${(go(t, Q + 6 - 0.05, 0.4) * (1 - go(t, B + 2, 1)) + kir2) * 8}px solid ${GREEN}`;
  for (const [e, at] of [[gn, C + 0.75], [kn, C + 0.85], [gs, C + 0.75], [ks, C + 0.85]]) { e.style.opacity = go(t, at, 0.4); }
  if (t < S) state(gs, 'listening', PAPER, '#2b4a63', t, C + 0.75); else if (t < B) state(gs, `spoke after ${(T.spoke - T.quiet).toFixed(1)} s`, NAVY, RED, t, S); else state(gs, `spoke after ${(T.spoke - T.quiet).toFixed(1)} s`, RED, '#3a2a30', t, 0);
  if (t < Q + 0.4) state(ks, 'listening', PAPER, '#2b4a63', t, C + 0.85); else if (t < Q + 6) state(ks, 'still listening', NAVY, GREEN, t, Q + 0.4); else if (t < K) state(ks, 'waited all 6 s', NAVY, GREEN, t, Q + 6); else state(ks, 'now it asks', NAVY, GREEN, t, K);
  // the timer sits on the quiet line
  const on = go(t, Q, 0.35, back) * (1 - go(t, B + 0.5, 0.4)), v = clamp(t - Q, 0, 6);
  clock.textContent = `${v.toFixed(1)} s`; clock.style.opacity = clamp(on); clock.style.fontSize = '96px'; clock.style.top = '598px'; clock.style.left = '290px';
  clock.style.color = v >= 6 ? GREEN : SUN; clock.style.transform = `scale(${on * (1 + 0.05 * Math.exp(-((v % 1) * 9)) * (v > 1 ? 1 : 0))})`;
  const q = [[C + 0.7, '"Last year, I was the one who…"'], [Q, 'silence'], [S, 'Gemini: "That sounds like some great experience…"'], [S + 2.3, 'Gemini: "Please, go ahead and finish your thought."'], [X + 0.1, 'silence'], [B, '"…put all their old bills on the computer. Three thousand of them."'], [D, '"That is my answer."'], [D + 1.2, 'Kiran is thinking'], [K, 'Kiran: "What part of that work did you enjoy the most?"']].filter((x) => x[0] <= t).at(-1);
  note.textContent = q?.[1] ?? ''; note.style.opacity = q ? go(t, q[0], 0.25) * (1 - go(t, E - 0.2, 0.3)) : 0;
  for (const e of [gn, kn, gs, ks]) e.style.visibility = t > E + 0.3 ? 'hidden' : 'visible';
  // the last card opens from the line
  const f = go(t, E - 0.3, 0.7, io); end.style.visibility = f > 0 ? 'visible' : 'hidden'; end.style.clipPath = `inset(${(1 - f) * 660}px 0 ${(1 - f) * 690}px 0)`;
  rise(t, e1, E + 0.1); rise(t, e2, E + 0.6, 0.05);
  const c = go(t, E + 1.1, 0.7); res.style.opacity = c; res.style.transform = `translateY(${(1 - c) * 80}px)`; url.style.opacity = go(t, E + 1.5, 0.5); small.style.opacity = go(t, E + 1.7, 0.5);
  wave(t);
  await document.fonts.ready;
};
T.kiran_frames = 843;
await document.fonts.load('700 40px Anek');
window.ready = true;
