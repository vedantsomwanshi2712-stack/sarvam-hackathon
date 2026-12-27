// Draws a voice as a line of bars, newest on the right. Quiet shows as small dots, so a pause
// looks like part of the answer and not like the end of it.
export class VoiceLine {
  constructor(canvas) {
    this.canvas = canvas;
    this.levels = [];
    new ResizeObserver(() => this.draw()).observe(canvas);
  }

  add(level) {
    this.levels.push(level);
    if (this.levels.length > 400) this.levels.shift();
    this.draw();
  }

  clear() { this.levels = []; this.draw(); }

  draw() {
    const { canvas } = this, sharp = Math.min(devicePixelRatio, 2);
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * sharp) || canvas.height !== Math.round(h * sharp)) Object.assign(canvas, { width: Math.round(w * sharp), height: Math.round(h * sharp) });
    const g = canvas.getContext('2d');
    g.setTransform(sharp, 0, 0, sharp, 0, 0);
    g.clearRect(0, 0, w, h);
    g.fillStyle = getComputedStyle(canvas).color;
    const count = Math.floor(w / 6);
    for (let i = 0; i < count; i++) {
      const level = this.levels[this.levels.length - 1 - i] ?? 0;
      const tall = Math.max(3, Math.min(1, level * 1.25) ** 0.7 * h);
      g.beginPath();
      g.roundRect(w - i * 6 - 3, (h - tall) / 2, 3, tall, 1.5);
      g.fill();
    }
  }
}
