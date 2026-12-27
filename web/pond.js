// A bowl of water to play with: ripples follow the finger, the pointer or the arrow keys, and a press drops a pebble.
// There is no score, no timer and no sound. Still water is not drawn again until the next touch.

/** dropped: called with the place on the screen where a pebble fell in. */
export function makePond(pond, dropped) {
  const g = pond.getContext('2d');
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const small = document.createElement('canvas'), s = small.getContext('2d');
  let wide = 0; // 0 while the pond is hidden
  let W, H, now, before, bed, wet, picture, floats, running = false;
  const finger = { x: .5, y: .5, shown: false };
  const noise = (x, y) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };

  function setUp() {
    const box = pond.getBoundingClientRect();
    if (!box.width) return;
    // the water is round. On a laptop the page shows it flatter, because it is seen from the side
    pond.width = pond.height = box.width * dpr;
    W = H = 160;
    small.width = W; small.height = H;
    now = new Float32Array(W * H); before = new Float32Array(W * H);
    // the bed: green-blue water, deeper in the middle, with stones on the bottom
    bed = new Float32Array(W * H * 3);
    wet = new Uint8Array(W * H); // 1 inside the bowl, so that waves come back from its side
    const stones = Array.from({ length: 26 }, (_, i) => ({ x: noise(i, 1) * W, y: noise(i, 2) * H, r: 4 + noise(i, 3) * 7, t: noise(i, 4) }));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const edge = 1 - Math.hypot(x / W - .5, y / H - .5) * 2, deep = Math.min(1, Math.max(0, edge * 1.6));
      wet[y * W + x] = edge > .01 ? 1 : 0;
      let c = [92 - 50 * deep, 158 - 42 * deep, 150 - 24 * deep];
      for (const o of stones) {
        const d = Math.hypot((x - o.x) * .8, y - o.y) / o.r;
        if (d < 1) { const lit = (1 - d * d) * .5 + .3 - (x - o.x + y - o.y) / o.r * .18, a = (.5 - deep * .28) * Math.min(1, (1 - d) * o.r * .45); c = c.map((v, k) => v * (1 - a) + a * lit * [205 + o.t * 40, 190 + o.t * 20, 165][k]); }
      }
      bed.set(c, (y * W + x) * 3);
    }
    picture = s.createImageData(W, H);
    floats = [[.28, .3, .125, 'pad'], [.42, .19, .085, 'pad'], [.3, .28, .085, 'lotus'], [.73, .7, .135, 'pad'], [.6, .83, .085, 'pad'], [.72, .71, .09, 'lotus'], [.64, .28, .035, 'petal'], [.4, .66, .032, 'petal'], [.2, .54, .034, 'petal'], [.83, .43, .034, 'petal']]
      .map(([x, y, r, kind], i) => ({ x, y, r, kind, homeX: x, homeY: y, vx: 0, vy: 0, turn: noise(i, 9) * 6, spin: 0 }));
    draw();
  }
  function push(px, py, r, force) {
    const cx = px * W, cy = py * H;
    for (let y = Math.max(1, cy - r | 0); y < Math.min(H - 1, cy + r + 1); y++) for (let x = Math.max(1, cx - r | 0); x < Math.min(W - 1, cx + r + 1); x++) {
      const d = Math.hypot(x - cx, y - cy) / r;
      if (d < 1 && wet[y * W + x]) now[y * W + x] += force * (Math.cos(d * Math.PI) + 1) / 2;
    }
    if (!running) { running = true; requestAnimationFrame(tick); }
  }
  function step() {
    let most = 0;
    for (let y = 1; y < H - 1; y++) for (let x = 1, i = y * W + 1; x < W - 1; x++, i++) {
      if (!wet[i]) continue;
      const v = (now[i - 1] + now[i + 1] + now[i - W] + now[i + W]) / 2 - before[i];
      before[i] = v * .984;
      if (before[i] > most) most = before[i];
    }
    [now, before] = [before, now];
    return most;
  }
  const slope = (x, y) => {
    const i = Math.min(H - 2, Math.max(1, y * H | 0)) * W + Math.min(W - 2, Math.max(1, x * W | 0));
    return [now[i + 1] - now[i - 1], now[i + W] - now[i - W], now[i]];
  };
  function draw() {
    const out = picture.data;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, inside = x > 0 && y > 0 && x < W - 1 && y < H - 1;
      const dx = inside ? now[i + 1] - now[i - 1] : 0, dy = inside ? now[i + W] - now[i - W] : 0;
      const bx = Math.min(W - 1, Math.max(0, x + dx * .9 | 0)), by = Math.min(H - 1, Math.max(0, y + dy * .9 | 0)); // the bed bends under a wave
      const light = Math.max(-42, Math.min(70, -(dx + dy) * 6)), shine = light > 26 ? (light - 26) * 1.6 : 0, k = (by * W + bx) * 3;
      out[i * 4] = bed[k] + light + shine; out[i * 4 + 1] = bed[k + 1] + light + shine; out[i * 4 + 2] = bed[k + 2] + light + shine; out[i * 4 + 3] = 255;
    }
    s.putImageData(picture, 0, 0);
    g.imageSmoothingQuality = 'high';
    g.drawImage(small, 0, 0, pond.width, pond.height);
    const size = pond.width;
    for (const f of floats) {
      const x = f.x * pond.width, y = f.y * pond.height, r = f.r * size * (1 + slope(f.x, f.y)[2] * .006);
      g.save(); g.translate(x, y); g.rotate(f.turn);
      g.shadowColor = 'rgb(10 40 45 / .45)'; g.shadowBlur = r * .22; g.shadowOffsetX = r * .1; g.shadowOffsetY = r * .14;
      if (f.kind === 'pad') {
        g.fillStyle = '#5f9a55'; g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r, .24, Math.PI * 2 - .24); g.closePath(); g.fill();
        g.shadowColor = 'transparent'; g.strokeStyle = 'rgb(222 240 190 / .55)'; g.lineWidth = r * .025;
        for (let a = .6; a < 6; a += .62) { g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(a) * r * .86, Math.sin(a) * r * .86); g.stroke(); }
        g.strokeStyle = '#3f7340'; g.lineWidth = r * .05; g.beginPath(); g.arc(0, 0, r * .97, .27, Math.PI * 2 - .27); g.stroke();
      } else {
        const petal = (long, wide, fill) => { g.fillStyle = fill; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(wide, -long * .3, wide * .8, -long * .8, 0, -long); g.bezierCurveTo(-wide * .8, -long * .8, -wide, -long * .3, 0, 0); g.fill(); };
        if (f.kind === 'petal') petal(r * 1.7, r * .8, '#f6d3dc');
        else {
          for (const [n, long, wide, fill] of [[9, 1.15, .42, '#e58fa9'], [8, .9, .36, '#f2b3c4'], [6, .6, .28, '#fbdde4']]) for (let i = 0; i < n; i++) { g.save(); g.rotate(i / n * Math.PI * 2 + n); petal(r * long, r * wide, fill); g.restore(); g.shadowBlur = r * .06; }
          g.shadowColor = 'transparent'; g.fillStyle = '#efe2a0'; g.beginPath(); g.arc(0, 0, r * .17, 0, 7); g.fill();
        }
      }
      g.restore();
    }
    if (finger.shown) { g.strokeStyle = '#fff'; g.lineWidth = 3 * dpr; g.beginPath(); g.arc(finger.x * pond.width, finger.y * pond.height, 14 * dpr, 0, 7); g.stroke(); }
  }
  let last = 0;
  function tick(time) {
    const steps = time - last > 24 ? 2 : 1; last = time;
    let most = 0;
    for (let i = 0; i < steps; i++) most = step();
    let moving = 0;
    for (const f of floats) {
      const [dx, dy] = slope(f.x, f.y), ease = f.kind === 'petal' ? 1 : .35;
      f.vx = (f.vx - dx * .00016 * ease + (f.homeX - f.x) * .0004) * .965;
      f.vy = (f.vy - dy * .00026 * ease + (f.homeY - f.y) * .0004) * .965;
      f.spin = (f.spin + (dx - dy) * .00035 * ease) * .96;
      f.x = Math.min(.9, Math.max(.1, f.x + f.vx)); f.y = Math.min(.9, Math.max(.1, f.y + f.vy)); f.turn += f.spin;
      moving += Math.abs(f.vx) + Math.abs(f.vy);
    }
    draw();
    // still water costs nothing: the drawing stops until the next touch
    running = wide > 0 && (most > .06 || moving > .0004);
    if (running) requestAnimationFrame(tick);
  }
  const place = (e) => { const b = pond.getBoundingClientRect(); return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height]; };
  let from = null;
  pond.addEventListener('pointermove', (e) => {
    const [x, y] = place(e);
    if (from) { const far = Math.hypot(x - from[0], y - from[1]), n = Math.min(12, Math.ceil(far * 40)); for (let i = 1; i <= n; i++) push(from[0] + (x - from[0]) * i / n, from[1] + (y - from[1]) * i / n, 5, -Math.min(4, .8 + far * 40)); }
    from = [x, y];
  });
  const pebble = (x, y) => {
    push(x, y, 6, -34);
    const box = pond.getBoundingClientRect();
    dropped(box.left + x * box.width, box.top + y * box.height);
  };
  pond.addEventListener('pointerdown', (e) => { finger.shown = false; from = place(e); pebble(...from); });
  for (const end of ['pointerleave', 'pointercancel']) pond.addEventListener(end, () => { from = null; });
  pond.addEventListener('keydown', (e) => {
    const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (way) {
      const x = finger.x + way[0] * .05, y = finger.y + way[1] * .05;
      if (Math.hypot(x - .5, y - .5) < .43) { finger.x = x; finger.y = y; }
      push(finger.x, finger.y, 6, -5);
    }
    else if (e.key === ' ' || e.key === 'Enter') pebble(finger.x, finger.y);
    else return;
    finger.shown = true; e.preventDefault();
  });
  pond.addEventListener('focus', () => { if (pond.matches(':focus-visible')) { finger.shown = true; draw(); } });
  pond.addEventListener('blur', () => { finger.shown = false; if (W) draw(); });
  const watch = new ResizeObserver(() => { const w = pond.clientWidth; if (w !== wide) { wide = w; if (w) setUp(); } });
  watch.observe(pond);
}
