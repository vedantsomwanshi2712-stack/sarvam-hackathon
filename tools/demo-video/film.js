// Films the real app. Start it first (see the main README), and run voices.py once.
//   node film.js record [take]   talks to the app and Sarvam once, and keeps every reply in build/replies
//   node film.js film [take]       films with those same replies, frame by frame. Costs no credits.
// Then: python edit.py
// TAKES=folder films the takes.js and script.json in another folder instead.
const { chromium } = require('playwright');
const { execFileSync, spawn } = require('child_process');
const fs = require('fs');
const [, , mode = 'record', only, worker] = process.argv;
const WORKERS = Number(process.env.WORKERS || 4), PIECE = 120; // filming is shared out: every worker plays the whole take, and draws one piece in four
const HERE = process.env.TAKES ? require('path').resolve(process.env.TAKES) : __dirname, BUILD = `${HERE}/build`, FPS = 30, W = process.env.TAKES ? 1440 : 1600, H = W / 2; // tools/pause-test films at its own size
const script = JSON.parse(fs.readFileSync(`${HERE}/script.json`));
const sleepless = (p) => new Promise((r) => setTimeout(r, p));
const seconds = (name) => Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', `${BUILD}/voices/${name}.wav`]));

class Take {
  constructor(name) { Object.assign(this, { name, filming: false, frames: 0, events: [], counts: {}, sounds: 0, x: 1000, y: 740 }); }

  async open() {
    fs.mkdirSync(`${BUILD}/replies/${this.name}`, { recursive: true });
    this.browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader'] });
    const p = this.page = await this.browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1920 / W, locale: 'en-IN' });
    p.on('pageerror', (e) => console.log(this.name, 'page error:', e.message));
    await p.addInitScript({ path: `${__dirname}/clock.js` });
    await p.route('**/api/**', (r) => this.reply(r));
    if (mode === 'record') await p.route('**/face.js', (r) => r.abort());
    await p.goto(process.env.APP || 'http://127.0.0.1:8000/', { waitUntil: 'load' });
    await this.ready(() => document.querySelector('#languages label'));
    if (mode === 'film') {
      await this.ready(() => document.querySelector('#stage.ready') && window.demo.frames.length);
      this.cdp = await p.context().newCDPSession(p);
    }
    await p.evaluate(() => {
      const e = document.createElement('div');
      e.id = 'demo-pointer';
      e.innerHTML = '<svg width="30" height="36" viewBox="0 0 20 24"><path d="M2 1v18l5-4.500 3.200 7 3-1.400-3.200-6.800H17z" fill="#111" stroke="#fff" stroke-width="1.500"/></svg>';
      e.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;pointer-events:none';
      document.body.append(e);
    });
    await this.point(this.x, this.y);
    await this.run(0.1);
  }

  /** Every reply is real. It is kept on disk with the time Sarvam took, so that filming can use it again. */
  async reply(route) {
    const request = route.request(), path = new URL(request.url()).pathname.replace(/interviews\/[^/]+/, 'interviews/x').replace(/\W+/g, '_');
    const key = `${request.method()}${path}_${this.counts[path] = (this.counts[path] ?? 0) + 1}`;
    const file = `${BUILD}/replies/${this.name}/${key}`;
    if (!fs.existsSync(`${file}.json`)) {
      if (mode === 'film') console.log('not recorded, asking live:', key);
      const from = Date.now(), r = await route.fetch(), body = await r.body();
      if (!r.ok()) console.log('failed:', key, r.status(), String(body).slice(0, 200));
      fs.writeFileSync(`${file}.body`, body);
      fs.writeFileSync(`${file}.json`, JSON.stringify({ status: r.status(), type: r.headers()['content-type'], took: Date.now() - from, asked: /listen/.test(key) ? '(sound)' : request.postData() }));
    }
    const { status, type, took } = JSON.parse(fs.readFileSync(`${file}.json`));
    const body = fs.readFileSync(`${file}.body`);
    if (mode === 'record' && !/voice|words|options|still/.test(key)) console.log(`   ${this.name} [${took} ms] ${key}:`, String(body).slice(0, 2500));
    await route.fulfill({ status, contentType: type, body, headers: { 'x-took': /voice|options/.test(key) ? '0' : String(took) } });
  }

  event(kind, more) { if (this.filming) this.events.push({ at: this.frames / FPS, kind, ...more }); }
  caption(who, text) { this.event('caption', { who, text }); }
  quiet() { this.event('caption', { who: '', text: '' }); }

  async step() {
    const mine = mode === 'film' && this.filming && Math.floor(this.frames / PIECE) % WORKERS === Number(worker) && !this.kept(Math.floor(this.frames / PIECE));
    const log = await this.page.evaluate(([ms, mine]) => window.demo.step(ms, mine), [this.filming ? 1000 / FPS : 100, mine]);
    for (const { kind, mp3, ...x } of log) {
      if (kind === 'kiran') {
        const file = `${this.name}_kiran${++this.sounds}.mp3`;
        fs.writeFileSync(`${BUILD}/${file}`, Buffer.from(mp3, 'base64'));
        this.event('sound', { file, ...x, of: 'kiran' });
        const said = await this.page.evaluate(() => window.demo.said());
        this.last = { file, ...x, of: 'kiran', text: said };
        this.event('kiran', this.last);
      } else this.event(kind, x);
    }
    if (!this.filming) return;
    const at = this.frames++;
    if (!mine) return;
    if (!this.video || at % PIECE === 0) {
      await this.endPiece();
      const out = this.piece(Math.floor(at / PIECE));
      this.video = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', FPS, '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '10', '-pix_fmt', 'yuv420p', '-threads', '1', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    }
    const { data } = await this.cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 95, optimizeForSpeed: true, clip: { x: 0, y: await this.page.evaluate(() => scrollY), width: W, height: H, scale: 1920 / W } });
    if (!this.video.stdin.write(Buffer.from(data, 'base64'))) await new Promise((r) => this.video.stdin.once('drain', r));
  }
  piece(n) { return `${BUILD}/pieces/${this.name}_${String(n).padStart(3, '0')}.mp4`; }
  /** With KEEP=1, pieces from an earlier run are used again. Delete the ones to film anew. */
  kept(n) { return (this.old ??= new Set(process.env.KEEP ? fs.readdirSync(`${BUILD}/pieces`).map((f) => `${BUILD}/pieces/${f}`) : [])).has(this.piece(n)); }
  async endPiece() {
    if (!this.video) return;
    const done = new Promise((r) => this.video.on('close', r));
    this.video.stdin.end();
    await done;
    this.video = null;
  }
  /** Wait for something to load, while the film's clock stands still. */
  async ready(test) {
    for (let i = 0; i < 600; i++) { if (await this.page.evaluate(test)) return; await sleepless(100); }
    throw new Error(`${this.name}: did not load`);
  }
  /** Leave out a part of the interview. Whatever Kiran is saying stops with the picture. */
  cut() { this.event('cut'); this.filming = false; }
  /** Start filming at the moment Kiran says the line that is on screen now. */
  async cutTo(test, who) { await this.until(test); this.filming = true; if (this.last) { this.event('sound', this.last); this.event('kiran', { ...this.last, who }); } }
  /** The film's clock runs faster than the real one while recording. Give work in the background its real time. */
  async asLongAsReal(s = 40) { if (mode === 'record' && !fs.existsSync(`${BUILD}/${this.name}.json`)) await sleepless(s * 1000); }
  async run(s) { for (let i = 0; i < Math.round(s * FPS); i++) await this.step(); }
  async until(test, limit = 3600, arg) {
    for (let i = 0; i < limit; i++) { if (await this.page.evaluate(test, arg)) return; await this.step(); }
    throw new Error(`${this.name}: waited too long for ${test}`);
  }
  /** While recording, keep a picture of the page to check. */
  async look(name, all = true) { if (mode === 'record') await this.page.screenshot({ path: `${BUILD}/look-${name}.png`, fullPage: all, scale: 'css' }); }
  yourTurn() { return this.until(() => !document.querySelector('#notes').hidden || document.querySelector('#done').ariaDisabled !== 'true'); }

  // ---- hands
  async point(x, y) { if (this.filming) await this.page.mouse.move(x, y); await this.page.evaluate(([x, y]) => { document.querySelector('#demo-pointer').style.transform = `translate(${x}px,${y}px)`; }, [x, y]); }
  async click(selector, { wait = 0.35, at = [0.82, 0.85] } = {}) { // near the corner, so the pointer does not hide the words
    if (!this.filming) await this.page.evaluate((s) => { // a part that is left out may scroll as it likes
      const y = document.querySelector(s).getBoundingClientRect().bottom;
      scrollTo({ top: y + scrollY > innerHeight - 20 ? y + scrollY - innerHeight + 20 : 0, behavior: 'instant' });
    }, selector);
    const box = await this.page.evaluate(([s, [fx, fy]]) => { const e = document.querySelector(s); const b = (e.closest('label') ?? e).getBoundingClientRect(); return [b.x + b.width * fx, b.y + b.height * fy]; }, [selector, at]);
    if (this.filming) {
      const from = [this.x, this.y], n = Math.round(0.6 * FPS);
      for (let i = 1; i <= n; i++) { const k = i / n, e = k * k * (3 - 2 * k); await this.point(from[0] + (box[0] - from[0]) * e, from[1] + (box[1] - from[1]) * e); await this.step(); }
    }
    [this.x, this.y] = box;
    await this.point(...box);
    await this.page.mouse.click(...box);
    await this.run(wait);
  }
  /** Pick something in a list. The list itself is drawn by the browser, so it is not in the picture. */
  async choose(selector, value) {
    const box = await this.page.evaluate((s) => { const b = document.querySelector(s).getBoundingClientRect(); return [b.x + b.width * 0.8, b.y + b.height * 0.8]; }, selector);
    await this.rest(...box);
    await this.page.selectOption(selector, value);
    await this.run(0.2);
  }
  /** Kiran has said the first lines of the interview, and the turn is the person's. */
  async begun(lines) { await this.until((n) => document.querySelectorAll('#captions p').length >= n, 3600, lines); await this.yourTurn(); }
  /** Kiran's words are over, and the app is listening. */
  listening() { return this.until(() => document.querySelector('#mic').getAttribute('aria-pressed') === 'true'); }
  /** Wait for Kiran to start and to stop talking. */
  async heard() { await this.until(() => window.demo.playing); await this.until(() => !window.demo.playing); }
  /** Move the pointer out of the way. */
  async rest(x = 1560, y = 760) {
    const from = [this.x, this.y], n = Math.round(0.5 * FPS);
    for (let i = 1; i <= n; i++) { const k = i / n, e = k * k * (3 - 2 * k); await this.point(from[0] + (x - from[0]) * e, from[1] + (y - from[1]) * e); await this.step(); }
    [this.x, this.y] = [x, y];
    await this.page.mouse.move(x, y);
  }
  async type(text, perSecond = 22, box = '#answer') {
    const n = Math.max(1, Math.round((text.length / perSecond) * FPS)), before = await this.page.evaluate((b) => document.querySelector(b).value, box);
    for (let i = 1; i <= n; i++) {
      await this.page.evaluate(([v, box]) => {
        const a = document.querySelector(box);
        if (a.value !== v) { a.value = v; a.dispatchEvent(new Event('input', { bubbles: true })); }
        a.scrollTop = a.scrollHeight;
      }, [before + text.slice(0, Math.round((text.length * i) / n)), box]);
      await this.step();
    }
  }
  async scrollTo(selector, top = 40, s = 0.9) {
    const [from, to] = await this.page.evaluate(([q, top]) => { const e = document.querySelector(q); const y = e.getBoundingClientRect().top + scrollY - top; return [scrollY, Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight))]; }, [selector, top]);
    const n = Math.round(s * FPS);
    for (let i = 1; i <= n; i++) { const k = i / n, e = k * k * (3 - 2 * k); await this.page.evaluate((y) => window.scrollTo({ top: y, behavior: 'instant' }), from + (to - from) * e); await this.step(); }
  }

  // ---- voices
  narrate(name) { this.event('sound', { file: `voices/${name}.wav`, of: 'narrator' }); this.caption('', script[name].say); return seconds(name); }
  async narrated(name, extra = 0.4) { await this.run(this.narrate(name) + extra); }
  async say(name) { // the candidate speaks into the microphone
    const pcm = execFileSync('ffmpeg', ['-v', 'error', '-i', `${BUILD}/voices/${name}.wav`, '-ar', '16000', '-ac', '1', '-f', 's16le', '-'], { maxBuffer: 1e8 });
    const samples = Array.from(new Int16Array(pcm.buffer.slice(pcm.byteOffset, pcm.byteOffset + pcm.length)), (v) => Math.round((v / 32768) * 1e4) / 1e4);
    await this.page.evaluate((s) => window.demo.say(s), samples);
    this.event('sound', { file: `voices/${name}.wav`, of: 'candidate' });
    this.caption('Candidate', script[name].english);
    await this.run(seconds(name));
  }

  async close() {
    await this.endPiece();
    if (!worker || worker === '0') fs.writeFileSync(`${BUILD}/${this.name}.json`, JSON.stringify({ seconds: this.frames / FPS, events: this.events }, null, 1));
    await this.page.unrouteAll({ behavior: 'ignoreErrors' }); // a take may end while a reply is on its way
    console.log(this.name, 'done:', (this.frames / FPS).toFixed(1), 's');
    await this.browser.close();
  }
}

const takes = require(`${HERE}/takes.js`);
async function play(names) {
  for (const name of names) {
    const t = new Take(name);
    await t.open();
    try { await takes[name](t); } finally { await t.close(); }
  }
}
function share() { // one process for each worker, then the pieces are joined
  fs.mkdirSync(`${BUILD}/pieces`, { recursive: true });
  if (!process.env.KEEP) fs.readdirSync(`${BUILD}/pieces`).filter((f) => names.includes(f.split('_')[0])).forEach((f) => fs.rmSync(`${BUILD}/pieces/${f}`));
  return Promise.all(Array.from({ length: WORKERS }, (_, i) => new Promise((done, fail) => {
    spawn(process.execPath, [__filename, 'film', only || 'all', i], { stdio: 'inherit' }).on('close', (code) => (code ? fail(new Error(`worker ${i} stopped`)) : done()));
  }))).then(() => {
    for (const name of names) {
      const pieces = fs.readdirSync(`${BUILD}/pieces`).filter((f) => f.startsWith(`${name}_`)).sort();
      fs.writeFileSync(`${BUILD}/${name}.txt`, pieces.map((f) => `file 'pieces/${f}'`).join('\n'));
      execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', `${BUILD}/${name}.txt`, '-c', 'copy', `${BUILD}/${name}.mp4`]);
    }
  });
}
const names = only && only !== 'all' ? [only] : Object.keys(takes);
(mode === 'film' && worker === undefined ? share() : play(names)).catch((e) => { console.error(e); process.exit(1); });
