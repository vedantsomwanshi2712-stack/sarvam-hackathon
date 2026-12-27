// Runs inside the page before the app. It gives the page a clock that moves one film frame at a time, so a slow
// computer still films smoothly. The app itself is not changed: the same code runs and the same replies arrive.
// Each reply is held back for as long as Sarvam really took.
(() => {
  const now0 = Date.now(), realFetch = window.fetch.bind(window), realTimeout = window.setTimeout.bind(window);
  const RealAudio = window.OfflineAudioContext;
  const clock = window.demo = { t: 0, pending: 0, timers: [], frames: [], log: [], mic: [], piece: 0, node: null };
  let ids = 1, seed = 7;
  Math.random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }; // the same small movements every time

  // Frames that nobody will see are not drawn, which saves most of the time.
  clock.draw = false;
  for (const name of ['drawElements', 'drawArrays', 'clear']) {
    const real = WebGL2RenderingContext.prototype[name];
    WebGL2RenderingContext.prototype[name] = function (...args) { if (clock.draw) real.apply(this, args); };
  }

  performance.now = () => clock.t;
  Date.now = () => now0 + clock.t;
  window.requestAnimationFrame = (f) => { clock.frames.push([ids, f]); return ids++; };
  window.cancelAnimationFrame = (id) => { clock.frames = clock.frames.filter((x) => x[0] !== id); };
  const later = (f, ms = 0, every = null, args = []) => { clock.timers.push({ id: ids, at: clock.t + ms, f: () => f(...args), every }); return ids++; };
  window.setTimeout = (f, ms, ...args) => later(f, ms, null, args);
  window.setInterval = (f, ms, ...args) => later(f, ms, ms, args);
  window.clearTimeout = window.clearInterval = (id) => { clock.timers = clock.timers.filter((x) => x.id !== id); };

  const busy = async (work) => { clock.pending++; try { return await work; } finally { clock.pending--; } };
  for (const name of ['arrayBuffer', 'json', 'text']) { // reading a reply takes a moment too, so the clock waits for it
    const real = Response.prototype[name];
    Response.prototype[name] = function () { return busy(real.call(this)); };
  }
  window.fetch = async (...args) => {
    const reply = await busy(realFetch(...args).then(async (r) => ({ body: await r.arrayBuffer(), r })));
    const wait = Number(reply.r.headers.get('x-took') || 0);
    if (wait) await new Promise((go) => later(go, wait));
    return new Response(reply.r.status === 204 ? null : reply.body, { status: reply.r.status, headers: reply.r.headers });
  };

  window.OfflineAudioContext = class extends RealAudio { decodeAudioData(data) { return busy(super.decodeAudioData(data)); } };

  // Sound: played by nobody here, but written down with its time, so the film can be given the same sound.
  const code = (buffer) => { let s = ''; const b = new Uint8Array(buffer); for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s); };
  window.AudioContext = class {
    outputLatency = 0; baseLatency = 0; destination = {}; audioWorklet = { addModule: async () => {} };
    get currentTime() { return clock.t / 1000; }
    async resume() {}
    async decodeAudioData(data) {
      const mp3 = code(data), buffer = await busy(new RealAudio(1, 1, 48000).decodeAudioData(data));
      buffer.mp3 = mp3;
      return buffer;
    }
    createMediaStreamSource() { return { connect() {} }; }
    createAnalyser() { // hands the page the sound that is playing now, so the voice line can be drawn
      return { fftSize: 2048, source: null, connect: (x) => x, getFloatTimeDomainData(wave) {
        wave.fill(0);
        const { buffer, from } = this.source ?? {};
        if (from === undefined) return;
        const sound = buffer.getChannelData(0), end = Math.round(((clock.t - from) / 1000) * buffer.sampleRate);
        for (let i = 0; i < wave.length; i++) wave[i] = sound[end - wave.length + i] ?? 0;
      } };
    }
    createGain() { return { gain: { setValueAtTime() {}, linearRampToValueAtTime() {} }, connect: (x) => x }; }
    createOscillator() { const o = { frequency: {}, connect: (g) => g, stop() {}, start: () => clock.log.push({ kind: 'beep', hz: o.frequency.value }) }; return o; }
    createBufferSource() {
      let timer;
      const s = { connect(x) { x.source = s; return x; }, start() { s.from = clock.t; clock.log.push({ kind: 'kiran', mp3: s.buffer.mp3, seconds: s.buffer.duration }); clock.playing = true;
        timer = later(() => { clock.playing = false; s.onended?.(); }, s.buffer.duration * 1000); },
        stop() { clearTimeout(timer); clock.playing = false; clock.log.push({ kind: 'hush' }); later(() => s.onended?.(), 0); } };
      return s;
    }
  };
  // Microphone: the person's recording arrives in the same 50 ms pieces as from a real one, with faint room noise.
  navigator.mediaDevices.getUserMedia = async () => ({ getTracks: () => [] });
  window.AudioWorkletNode = class { constructor() { this.port = {}; clock.node = this; } disconnect() { clock.node = null; } };
  clock.said = () => { // the words that belong to the voice that has just started
    const find = (...all) => all.map((q) => [...document.querySelectorAll(q)].at(-1)).find((e) => e?.textContent && e.offsetParent)?.textContent;
    const screen = document.body.dataset.screen;
    if (screen === 'home') return find('#wall-words', '#hello-words');
    return screen === 'notes' ? find('#notes-list .english p') : document.querySelector('#hints').hidden ? find('#captions p') : 'help';
  };
  clock.say = (samples16k) => { clock.mic = Array.from(samples16k); };

  // Two small steps for each film frame: at 30 a second, the app would think the computer is slow and soften the picture.
  clock.step = async (ms, draw) => {
    const parts = Math.max(1, Math.round((ms * 60) / 1000)), log = [];
    for (let i = 1; i <= parts; i++) {
      clock.draw = draw && i === parts;
      log.push(...await small(ms / parts));
    }
    return log;
  };
  const small = async (ms) => {
    clock.t += ms;
    for (;;) { // timers, in order
      const due = clock.timers.filter((x) => x.at <= clock.t).sort((a, b) => a.at - b.at)[0];
      if (!due) break;
      if (due.every) due.at += due.every; else clock.timers = clock.timers.filter((x) => x !== due);
      due.f();
    }
    for (; clock.piece + 50 <= clock.t; clock.piece += 50) {
      const said = clock.mic.splice(0, 800), out = new Float32Array(800);
      for (let i = 0; i < 800; i++) out[i] = (said[i] ?? 0) + (Math.random() - 0.5) * 0.002;
      clock.node?.port.onmessage?.({ data: out });
    }
    const frames = clock.frames; clock.frames = [];
    for (const [, f] of frames) f(clock.t);
    for (const a of document.getAnimations()) {
      if (!(a.timeline instanceof DocumentTimeline)) continue; // it follows the scrolling, not the clock
      if (a.playState === 'running') a.pause();
      const end = a.effect.getComputedTiming().endTime, at = (a.currentTime ?? 0) + ms;
      if (at >= end) a.finish(); else a.currentTime = at;
    }
    for (let quiet = 0; quiet < 4; quiet = clock.pending ? 0 : quiet + 1) await new Promise((go) => realTimeout(go, 0));
    return clock.log.splice(0);
  };
})();
