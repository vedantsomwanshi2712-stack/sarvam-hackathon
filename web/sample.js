// The example on the home page: plays a short practice and draws both voices.
// The pause in the middle shows as dots, because a pause never ends the turn.
export class Sample {
  /** list: the written conversation. Each line has data-line, and the pause has data-pause. */
  constructor({ canvas, list, button, onChange }) {
    Object.assign(this, { canvas, list, button, onChange, at: 0, playing: false });
    this.audio = new Audio();
    this.audio.preload = 'none';
    this.audio.onended = () => this.stop(true);
    button.onclick = () => (this.playing ? this.stop() : this.play());
    new ResizeObserver(() => this.draw()).observe(canvas);
  }

  async use(code) {
    this.stop();
    this.code = code;
    this.audio.src = `sample/${code}.mp3`;
    const data = await (await fetch(`sample/${code}.json`)).json();
    if (code !== this.code) return; // another language was chosen meanwhile
    this.data = data;
    this.loudest = Math.max(...data.levels);
    this.draw();
  }

  async play() {
    if (!this.data) return;
    this.playing = true;
    this.onChange(true);
    try { await this.audio.play(); } catch { return this.stop(); }
    const follow = () => {
      if (!this.playing) return;
      this.draw();
      requestAnimationFrame(follow);
    };
    follow();
  }

  stop() {
    if (!this.playing) return;
    this.playing = false;
    this.audio.pause();
    this.audio.currentTime = 0;
    this.onChange(false);
    this.draw();
  }

  /** Marks the line that is being said. In the pause, that is the row of dots. */
  mark(time) {
    const { lines } = this.data;
    const now = this.playing ? lines.findIndex((l) => time >= l.from - 0.1 && time <= l.to + 0.3) : -1;
    const pause = this.playing && time > lines[1].to + 0.3 && time < lines[2].from - 0.1;
    for (const e of this.list.children) e.classList.toggle('now', 'pause' in e.dataset ? pause : Number(e.dataset.line) === now);
    this.list.classList.toggle('playing', this.playing);
  }

  draw() {
    const { canvas, data } = this, sharp = Math.min(devicePixelRatio, 2);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!data || !w) return;
    const time = this.playing ? this.audio.currentTime : 0;
    this.mark(time);
    if (canvas.width !== Math.round(w * sharp)) Object.assign(canvas, { width: Math.round(w * sharp), height: Math.round(h * sharp) });
    const g = canvas.getContext('2d'), look = getComputedStyle(canvas);
    g.setTransform(sharp, 0, 0, sharp, 0, 0);
    g.clearRect(0, 0, w, h);
    const gap = 7, count = Math.floor(w / gap), { levels, lines, seconds } = data;
    for (let i = 0; i < count; i++) {
      const from = Math.floor((i / count) * levels.length), to = Math.max(from + 1, Math.floor(((i + 1) / count) * levels.length));
      const moment = ((i + 0.5) / count) * seconds;
      const tall = Math.max(4, Math.min(1, Math.max(...levels.slice(from, to)) / this.loudest) * h);
      const line = lines.findLast((l) => moment >= l.from - 0.3) ?? lines[0];
      g.fillStyle = look.getPropertyValue(line.who === 'kiran' ? '--kiran' : '--person');
      g.globalAlpha = this.playing && moment > time ? 0.4 : 1;
      g.beginPath();
      g.roundRect(i * gap, (h - tall) / 2, 4, tall, 2);
      g.fill();
    }
  }
}
