// Draws the caption bar and the last card, with the app's own font. Called by edit.py.
const { chromium } = require('playwright');
const fs = require('fs');
const BUILD = `${__dirname}/build`, all = JSON.parse(fs.readFileSync(`${BUILD}/captions.json`));
const font = `data:font/woff2;base64,${fs.readFileSync(`${__dirname}/../../web/fonts/anek-latin.woff2`).toString('base64')}`;
const display = `data:font/woff2;base64,${fs.readFileSync(`${__dirname}/../../web/fonts/display-latin.woff2`).toString('base64')}`;
const page = (body) => `<style>@font-face{font-family:Anek;src:url(${font});font-weight:100 800;font-stretch:75% 125%}@font-face{font-family:Display;src:url(${display})}*{box-sizing:border-box;margin:0}
body{font-family:Anek;color:#f8f3e7;background:#14222c}
#bar{width:1920px;height:120px;padding:0 60px;display:flex;align-items:center;gap:36px;background:#14222c}
#who{flex:none;max-width:420px;font-size:27px;line-height:1.15;font-weight:600;color:#f6c445}#text{font-size:35px;line-height:1.22;font-weight:450;text-wrap:balance}
#track{flex:1;height:14px;border-radius:7px;background:#33434f}#track i{display:block;height:100%;border-radius:7px;background:#f6c445}#count{font-size:40px;font-weight:600;width:110px;text-align:right}
#end{width:1920px;height:1080px;padding:120px 170px;display:flex;flex-direction:column;background:#f8f3e7;color:#17232b}
h1{font-family:Display;font-size:220px;line-height:.95;letter-spacing:-.01em}#end p{font-size:40px;line-height:1.4}</style>${body}`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1920, height: 120 } });
  fs.rmSync(`${BUILD}/bar`, { recursive: true, force: true });
  fs.mkdirSync(`${BUILD}/bar`);
  await p.setContent(page('<div id="bar"></div>'));
  await p.evaluate(() => document.fonts.load('600 30px Anek'));
  for (const [i, [who, text, at, length]] of all.entries()) {
    const tall = await p.evaluate(([who, text, at, length]) => {
      const e = (id, t) => Object.assign(document.createElement('div'), { id, textContent: t });
      const bar = document.querySelector('#bar');
      bar.replaceChildren(...(who ? [e('who', who)] : []));
      if (length) {
        const track = e('track', ''), fill = document.createElement('i');
        fill.style.width = `${(at / length) * 100}%`;
        track.append(fill);
        bar.append(track, e('count', `${Math.floor(at) + 1} s`));
      } else bar.append(e('text', text));
      return (document.querySelector('#text')?.offsetHeight ?? 0);
    }, [who, text, at, length]);
    if (tall > 100) console.log('too long for the bar:', text);
    await p.screenshot({ path: `${BUILD}/bar/${String(i).padStart(3, '0')}.png` });
  }
  await p.setViewportSize({ width: 1920, height: 1080 });
  await p.setContent(page(`<div id="end"><h1>Kiran</h1><p style="margin-top:26px;font-size:46px">Interview practice for people with disabilities in India, in 11 languages.</p>
<p style="margin-top:90px;font-weight:650;font-size:50px">interview-practice-coach-7k6p.onrender.com</p><p>github.com/vedantsomwanshi2712-stack/sarvam-hackathon</p>
<p style="margin-top:auto">Built with Sarvam: Saaras listens, Prism checks, Sarvam 105B replies, Bulbul speaks, Sarvam Translate shows a second language.</p>
<p style="font-size:30px;color:#4a5459;margin-top:14px">The answers in this video are made up, and every voice is a Bulbul computer voice.<br>Signs copied from EnAble India and ISLRTC (Government of India) videos.</p></div>`));
  await p.evaluate(() => document.fonts.load('600 30px Anek'));
  await p.screenshot({ path: `${BUILD}/end.png` });
  await p.setContent(page(`<div id="end"><h1 style="font-size:130px">Interview practice<br>leaves people out.</h1>
<p style="margin-top:auto;font-size:56px">Pause to find a word, and many voice tools cut in.</p><p style="font-size:56px;margin-top:22px">If you are deaf, a voice-only tool does not work at all.</p></div>`));
  await p.evaluate(() => document.fonts.load('600 30px Anek'));
  await p.screenshot({ path: `${BUILD}/problem.png` });
  await b.close();
})();
