// "Try it yourself" on the home page: one question, set up in five ways. Every scene uses the
// same words, sounds and order as the real interview, so it only promises what the app does.
import { VoiceLine } from './voice-line.js';

const LISTENING = 'Listening. Pauses are fine.';
const TALKING = 'Kiran is talking';
export const QUESTION = 'What are your strengths?', PLAIN = 'What are you good at?', ANSWER = 'I am careful with numbers.';

const SCENES = {
  deaf: {
    changes: ['Every question is written on the screen.', 'You type your answers.', 'You never need the sound.'],
    async run(s) {
      s.ask(QUESTION);
      s.now('listening', 'Your turn. Type your answer.');
      await s.wait(1);
      await s.type(ANSWER);
      await s.wait(0.7);
      s.press('done');
    },
  },
  blind: {
    changes: ['Every question is spoken.', 'One sound tells you that Kiran is listening, and another that your answer has ended.', 'The words on the screen are larger.'],
    async run(s) {
      await s.kiran(QUESTION, 'ask');
      s.beep(true);
      await s.wait(0.6);
      await s.person(ANSWER, 'answer');
      await s.wait(0.7);
      s.press('done');
      s.beep(false);
    },
  },
  speech: {
    changes: ['There is no time limit, and a pause never ends your turn.', 'You see your words first, and can correct them before they are sent.', 'You can type at any time.'],
    async run(s) {
      await s.kiran(QUESTION, 'ask');
      s.press('speak');
      s.now('hearing', LISTENING);
      await s.wait(3);
      await s.person(ANSWER, 'answer');
      await s.wait(1);
      s.now('checking', 'Is this what you said? Fix anything, then press "{done}" to send it.');
    },
  },
  physical: {
    changes: ['Kiran starts listening without a button.', 'To finish, you say "{phrase}".', 'You can answer without using your hands.'],
    async run(s) {
      await s.kiran(QUESTION, 'ask');
      s.beep(true);
      await s.wait(0.6);
      await s.person(ANSWER, 'answer');
      await s.wait(1);
      await s.person(null, 'end');
      s.said();
    },
  },
  focus: {
    changes: ['The question is shorter and plainer.', 'Kiran speaks more slowly.', 'Less moves on the screen.'],
    async run(s) {
      await s.kiran(PLAIN, 'plain');
      s.press('speak');
      s.now('hearing', LISTENING);
      await s.wait(0.8);
      await s.person(ANSWER, 'answer');
      await s.wait(0.7);
      s.press('done');
    },
  },
};
const OVER = new Error('another scene was started');

export class Try {
  /** app: { t, sound(), beep(high), hush(), still(), phrase(), setups(), start(setup), and Kiran: talk(clip, seconds), mood(name), nod(), still3d(setup) } */
  constructor(app) {
    const $ = (id) => document.getElementById(id);
    Object.assign(this, { app, box: $('try-scene'), pickers: $('ways'), question: $('try-question'), status: $('try-status'), answer: $('try-answer'),
      extra: $('try-said'), changes: $('try-changes'), button: $('try-play'), meter: $('try-meter').firstElementChild, line: new VoiceLine($('try-line')) });
    this.run = 0; // a newer run stops the one before
    this.setup = 'deaf';
    this.heard = false; // after someone has asked for sound once, the next examples have it too
    this.button.onclick = () => {
      const stop = this.playing;
      if (this.setup !== 'deaf') this.heard = !stop;
      if (stop) this.stop(); else this.show(this.setup !== 'deaf');
    };
    $('try-start').onclick = () => app.start(this.setup);
  }

  /** Called again whenever the language changes. */
  use(code) {
    this.code = code;
    this.clips = {};
    this.pickers.replaceChildren(...this.app.setups().map((s) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = this.app.t(s.name);
      button.dataset.setup = s.id;
      button.onclick = () => { this.app.hush(); this.setup = s.id; this.show(this.heard && s.id !== 'deaf'); this.box.scrollIntoView({ block: 'nearest' }); };
      return button;
    }));
    this.show(false, true);
  }

  stop() { if (this.running) this.show(false, true); }

  /** loud: with sound, after a press. end: go straight to how the scene ends, with nothing moving. */
  async show(loud, end = this.app.still()) {
    if (loud) this.app.hush();
    const run = ++this.run, { t } = this.app, { changes, run: play } = SCENES[this.setup];
    this.source?.stop();
    this.source = null;
    this.playing = loud;
    if (this.running) this.app.talk(null);
    this.running = !(end && !loud);
    if (this.running) this.app.still3d(this.setup);
    else if (this.acted) this.rest();
    this.acted = this.running;
    this.end = end && !loud;
    this.loud = loud;
    this.scene = run;
    for (const b of this.pickers.children) b.setAttribute('aria-pressed', b.dataset.setup === this.setup);
    this.box.dataset.setup = this.setup;
    const list = changes.map((c) => t(c, { phrase: this.app.phrase() }));
    if (this.changes.innerText.trim() !== list.join('\n')) this.changes.replaceChildren(...list.map((c) => Object.assign(document.createElement('li'), { textContent: c })));
    this.label();
    this.answer.textContent = this.extra.textContent = '';
    delete this.box.dataset.pressed;
    this.level(0, true);
    try { await play(this.steps(run)); } catch (e) { if (e !== OVER) console.warn('Could not play the example:', e); }
    if (run !== this.run) return;
    this.playing = false;
    this.label();
    if (!this.running) return;
    await new Promise((r) => setTimeout(r, 1500));
    if (run !== this.run) return;
    this.running = this.acted = false;
    this.rest();
  }

  /** Kiran goes back to waiting. */
  rest() {
    this.app.still3d();
    this.app.mood('resting');
  }

  label() {
    const text = this.playing ? 'Stop' : this.setup === 'deaf' ? 'Watch it again' : 'Play it with sound';
    this.button.classList.toggle('on', this.playing);
    this.button.textContent = this.app.t(this.button.dataset.t = text);
  }

  level(n, clear) {
    if (clear) this.line.clear(); else this.line.add(n);
    this.meter.style.transform = `scaleX(${n})`;
  }

  /** What a scene can do. Each step stops the scene when a newer one has started. */
  steps(run) {
    const { t } = this.app;
    const check = () => { if (run !== this.run) throw OVER; };
    const wait = async (seconds) => {
      for (const until = performance.now() + seconds * 1000; !this.end && performance.now() < until;) {
        await new Promise((r) => setTimeout(r, 50));
        check();
        if (this.box.dataset.now === 'hearing') this.level(0); // quiet is drawn as dots
      }
    };
    const s = {
      wait,
      ask: (text) => { this.question.textContent = t(text); },
      now: (now, status) => {
        this.box.dataset.now = now;
        this.status.textContent = t(status, { done: t("I'm done"), speak: t('Speak') });
        this.level(0, true);
        if (this.running) this.app.mood({ hearing: 'listening', checking: 'resting' }[now] ?? now);
      },
      press: (which) => {
        this.box.dataset.pressed = which;
        if (which === 'done') s.now('thinking', 'Kiran is thinking about what you said');
      },
      beep: (high) => {
        if (high) s.now('hearing', LISTENING);
        if (this.loud) this.app.beep(high);
      },
      type: async (text) => {
        const letters = [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(t(text))].map((x) => x.segment);
        for (const letter of letters) { await wait(0.06); this.answer.textContent += letter; }
      },
      kiran: async (text, clip) => {
        s.now('speaking', TALKING);
        s.ask(text);
        await s.clip(clip);
      },
      person: async (text, clip) => {
        await s.clip(clip);
        if (text) this.answer.textContent = t(text);
        if (text && this.running) this.app.nod();
      },
      said: () => {
        this.extra.textContent = `"${this.app.phrase()}"`;
        s.now('thinking', 'Kiran is thinking about what you said');
      },
      clip: async (name) => {
        if (this.end) return;
        const sound = this.app.sound(this.loud), buffer = await this.fetch(name);
        check();
        if (!buffer) return wait(2);
        const wave = buffer.getChannelData(0), step = Math.round(buffer.sampleRate / 20);
        if (this.loud) {
          this.source = sound.createBufferSource();
          this.source.buffer = buffer;
          this.source.connect(sound.destination);
          this.source.start();
        }
        const from = performance.now(), byKiran = name === 'ask' || name === 'plain';
        if (byKiran) this.app.talk(buffer, () => (performance.now() - from) / 1000);
        for (;;) {
          const at = (performance.now() - from) / 1000;
          if (at >= buffer.duration) break;
          const part = wave.subarray(Math.floor(at * buffer.sampleRate), Math.floor(at * buffer.sampleRate) + step);
          this.level(Math.min(1, Math.sqrt(part.reduce((a, x) => a + x * x, 0) / (part.length || 1)) * 4));
          await new Promise((r) => setTimeout(r, 50));
          check();
        }
        if (byKiran) this.app.talk(null);
      },
    };
    return s;
  }

  fetch(name) {
    return this.clips[name] ??= fetch(`try/${this.code}-${name}.mp3`)
      .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(r.status))))
      .then((b) => new OfflineAudioContext(1, 1, 24000).decodeAudioData(b)).catch(() => null);
  }
}
