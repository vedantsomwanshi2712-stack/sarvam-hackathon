// Films film.html one frame at a time.
//   node render.js still 2 10.7 33     single pictures at these seconds, in build/still
//   node render.js film [workers]      the whole film, as build/picture.mp4
//   FILM=startup node render.js ...    the same for the second film, in startup/ (pictures go to startup/build)
//   node render.js patch 17 20         films only these seconds again and puts them into build/picture.mp4
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const http = require('http'), fs = require('fs'), path = require('path');
const here = path.join(__dirname, process.env.FILM ?? ''), root = path.join(__dirname, '..'), build = path.join(here, 'build');
const T = JSON.parse(fs.readFileSync(path.join(here, 'timeline.json')));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.wav': 'audio/wav', '.jpg': 'image/jpeg' };
const server = http.createServer((q, r) => {
  const f = path.join(root, decodeURIComponent(q.url.split('?')[0]));
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': types[path.extname(f)] ?? 'application/octet-stream' });
  fs.createReadStream(f).pipe(r);
});
async function open(browser) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on('pageerror', (e) => { console.error(e.message); process.exit(1); });
  page.on('console', (m) => { if (m.type() === 'error' && !/favicon/.test(m.text())) console.error(m.text()); });
  await page.goto(`http://127.0.0.1:${server.address().port}/${path.relative(root, here)}/film.html`);
  await page.waitForFunction('window.ready', null, { timeout: 90000 });
  return page;
}
const shoot = (page, n) => page.evaluate((k) => window.seek(k), n).then(() => page.screenshot({ type: 'jpeg', quality: 96 }));
(async () => {
  await new Promise((ok) => server.listen(0, ok));
  const [mode, ...rest] = process.argv.slice(2);
  if (mode === 'still') {
    fs.mkdirSync(path.join(build, 'still'), { recursive: true });
    const browser = await chromium.launch(), page = await open(browser);
    const started = Date.now();
    for (const s of rest.map(Number).sort((a, b) => a - b)) fs.writeFileSync(path.join(build, 'still', `${s.toFixed(2).padStart(5, '0')}.jpg`), await shoot(page, Math.round(s * T.fps)));
    console.log(`${rest.length} stills, ${((Date.now() - started) / rest.length / 1000).toFixed(2)} s each`);
    await browser.close();
  } else {
    const patch = mode === 'patch' && rest.map((s) => Math.round(s * T.fps));
    const total = Math.round(T.length * T.fps), workers = patch ? 1 : Number(rest[0] ?? 4), parts = [];
    let done = 0;
    await Promise.all(Array.from({ length: workers }, async (_, w) => {
      const from = patch ? patch[0] : Math.round(total * w / workers), to = patch ? patch[1] : Math.round(total * (w + 1) / workers), file = path.join(build, patch ? 'patch.mp4' : `part${w}.mp4`);
      parts[w] = `file '${file}'`;
      const browser = await chromium.launch(), page = await open(browser);
      const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(T.fps), '-i', '-', '-vf', 'scale=in_range=pc:out_range=tv:out_color_matrix=bt709,noise=alls=2:allf=t,format=yuv420p', '-c:v', 'libx264', '-crf', '15', '-preset', 'fast', '-threads', '1', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', file], { stdio: ['pipe', 'inherit', 'inherit'] });
      for (let n = from; n < to; n++) {
        if (!ff.stdin.write(await shoot(page, n))) await new Promise((ok) => ff.stdin.once('drain', ok));
        if (++done % 200 === 0) console.log(`${done} of ${total}`);
      }
      ff.stdin.end();
      await new Promise((ok) => ff.on('close', ok));
      await browser.close();
    }));
    if (patch) {
      const old = path.join(build, 'before.mp4'), [a, b] = patch;
      fs.renameSync(path.join(build, 'picture.mp4'), old);
      execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', old, '-i', path.join(build, 'patch.mp4'), '-filter_complex',
        `[0]split[x][y];[x]trim=end_frame=${a},setpts=PTS-STARTPTS[p];[y]trim=start_frame=${b},setpts=PTS-STARTPTS[q];[1]setpts=PTS-STARTPTS[m];[p][m][q]concat=n=3`,
        '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', path.join(build, 'picture.mp4')]);
      process.exit(0);
    }
    fs.writeFileSync(path.join(build, 'parts.txt'), parts.join('\n'));
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(build, 'parts.txt'), '-c', 'copy', path.join(build, 'picture.mp4')]);
  }
  server.close();
  process.exit(0);
})();
