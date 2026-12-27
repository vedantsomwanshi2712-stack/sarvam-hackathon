// Films film.html one frame at a time.
//   node render.js still 2 10.7     single pictures at these seconds, in build/still
//   node render.js film             the whole film with its sound, as build/pause-test.mp4
const { chromium } = require('playwright'), { spawn, execFileSync } = require('child_process'), http = require('http'), fs = require('fs'), path = require('path');
const root = path.join(__dirname, '../..'), build = path.join(__dirname, 'build'), T = JSON.parse(fs.readFileSync(path.join(__dirname, 'timeline.json')));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' };
const server = http.createServer((q, r) => { const f = path.join(root, decodeURIComponent(q.url.split('?')[0])); if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': types[path.extname(f)] ?? 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
async function open() {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 1080, height: 1350 } });
  page.on('pageerror', (e) => { console.error(e.message); process.exit(1); });
  await page.goto(`http://127.0.0.1:${server.address().port}/tools/pause-test/film.html`); await page.waitForFunction('window.ready');
  return { browser, shoot: (n) => page.evaluate((k) => window.seek(k), n).then(() => page.screenshot({ type: 'jpeg', quality: 95 })) };
}
(async () => {
  await new Promise((ok) => server.listen(0, ok));
  const [mode, ...rest] = process.argv.slice(2);
  if (mode === 'still') {
    fs.mkdirSync(`${build}/still`, { recursive: true });
    const { shoot } = await open(), from = Date.now();
    for (const s of rest.map(Number)) fs.writeFileSync(`${build}/still/${s.toFixed(2).padStart(5, '0')}.jpg`, await shoot(Math.round(s * T.fps)));
    console.log(((Date.now() - from) / rest.length / 1000).toFixed(2), 's each');
  } else {
    const total = T.length * T.fps, W = 4;
    await Promise.all(Array.from({ length: W }, async (_, w) => {
      const { shoot } = await open(), ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(T.fps), '-i', '-', '-vf', 'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', '-threads', '1', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', `${build}/part${w}.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
      for (let n = Math.round(total * w / W); n < Math.round(total * (w + 1) / W); n++) if (!ff.stdin.write(await shoot(n))) await new Promise((ok) => ff.stdin.once('drain', ok));
      ff.stdin.end(); await new Promise((ok) => ff.on('close', ok));
    }));
    fs.writeFileSync(`${build}/parts.txt`, [0, 1, 2, 3].map((w) => `file 'part${w}.mp4'`).join('\n'));
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', `${build}/parts.txt`, '-i', `${build}/sound.wav`, '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', `${build}/pause-test.mp4`]);
  }
  process.exit(0);
})();
