import { Ears } from './ears.js';
import { VoiceLine } from './voice-line.js';
import { Sample } from './sample.js';
import { Try } from './try.js';
import { makePond } from './pond.js';

const $ = (id) => document.getElementById(id);
const PACES = { slower: 'Very slow', slow: 'Slow', normal: 'Normal', fast: 'Fast' };
const SETTINGS = {
  voice: 'Speak the questions aloud',
  captions: 'Show captions',
  answer: ['How will you answer?', { speak: 'Speak (you can still type)', type: 'Type' }],
  autolisten: 'Start listening by itself when Kiran stops talking',
  phrase: 'Let me end my turn by saying a phrase',
  review: 'Let me check my words before they are sent',
  easy: 'Short, plain questions',
  pace: ['Speaking speed', PACES],
  text: ['Text size', { normal: 'Normal', large: 'Large' }],
  calm: 'Less movement on screen',
};

let options, settings, chosen, talk; // talk: the interview that is running
let sound, face, faceReady;
let language, at = 0; // the language chosen, and which step of the start is showing
let playing; // the clip that Kiran is saying
let also = ''; // a second language to read the questions in
const own = {}; // text size and movement, when the person sets them at the top of the page

// ------------------------------------------------------------ words on screen
// The English text is the key. content/words/<language>.json holds the rest.

let words = {};
const t = (text, fill = {}) => (words[text] ?? text).replace(/\{(\w+)\}/g, (all, name) => fill[name] ?? all);

async function speakLanguage(code) {
  words = code === 'en-IN' ? {} : await (await call(`api/words/${code}`)).json();
  document.documentElement.lang = spoken(code);
  for (const e of document.querySelectorAll('[data-t]')) {
    e.dataset.t ||= e.textContent.trim();
    e.textContent = t(e.dataset.t);
  }
  document.title = `Kiran · ${t('Interview practice coach')}`;
  markWall();
  sample.use(code).catch(() => {});
  trial.use(code);
  showKept();
  showSetups();
  showSettings();
  fillPaces();
  showStep();
}

// Sarvam writes Odia as od-IN, but browsers and screen readers know it as or-IN
const spoken = (code) => code.replace(/^od-/, 'or-');

const element = (tag, props = {}, ...children) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children);
  return e;
};

async function call(path, init) {
  let reply;
  try { reply = await fetch(path, init); } catch { throw new Error('There is no connection. Check your internet and try again.'); }
  if (reply.ok) return reply;
  const { detail } = await reply.json().catch(() => ({}));
  throw Object.assign(new Error(typeof detail === 'string' ? detail : 'Something went wrong. Please try again.'), { gone: reply.status === 404 });
}
const post = (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) }).then((r) => r.json());

// ------------------------------------------------------------ first screen

function showSettings() {
  $('settings').replaceChildren(...Object.entries(SETTINGS).map(([key, label]) => {
    if (typeof label === 'string') {
      const box = element('input', { type: 'checkbox', checked: settings[key], onchange: () => { settings[key] = box.checked; if (key in own) own[key] = box.checked; applyLook(); } });
      return element('label', {}, box, t(label));
    }
    const list = element('select', { onchange: () => { settings[key] = list.value; if (key in own) own[key] = list.value; applyLook(); } },
      ...Object.entries(label[1]).map(([value, name]) => element('option', { value, textContent: t(name) })));
    list.value = settings[key];
    return element('label', {}, t(label[0]), list);
  }));
}

function applyLook() {
  document.body.classList.toggle('large', settings.text === 'large');
  document.body.classList.toggle('calm', settings.calm);
  face?.calm?.(settings.calm);
  $('display-large').checked = settings.text === 'large';
  $('display-calm').checked = settings.calm;
  $('mic-check').hidden = settings.answer === 'type';
  if (settings.answer === 'type' && test) endTest();
}

function pick(setup) {
  chosen = setup;
  settings = { ...options.defaults, ...setup.settings };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) settings.calm = true;
  Object.assign(settings, own);
  showSettings();
  applyLook();
}

$('display-large').onchange = (e) => { own.text = settings.text = e.target.checked ? 'large' : 'normal'; applyLook(); showSettings(); };
$('display-calm').onchange = (e) => { own.calm = settings.calm = e.target.checked; applyLook(); showSettings(); };

function showSetups() {
  $('setups').replaceChildren(...options.setups.map((s) => element('label', { className: 'choice' },
    element('input', { type: 'radio', name: 'setup', value: s.id, checked: s === chosen, onchange: () => pick(s) }),
    element('span', {}, element('b', { textContent: t(s.name) }), element('span', { textContent: t(s.about) })))));
  options.setups.forEach((s, i) => { $('setups').children[i].dataset.setup = s.id; });
}

function fillPaces() {
  $('pace').replaceChildren(...Object.entries(PACES).map(([value, name]) => element('option', { value, textContent: t(name) })));
}

function showLanguages() {
  $('languages').replaceChildren(...options.languages.map((l) => {
    return element('label', { className: 'tongue', title: l.name },
      element('input', { type: 'radio', name: 'language', value: l.code, checked: l === language, onchange: () => choose(l) }),
      element('b', { textContent: l.own, lang: spoken(l.code) }));
  }));
}

function choose(l) {
  language = l;
  $('home-error').textContent = $('hello-words').textContent = $('wall-words').textContent = '';
  hush();
  return speakLanguage(l.code).catch((e) => { $('home-error').textContent = t(e.message); });
}

const steps = document.querySelectorAll('.step');
const personName = () => $('name').value.trim();

function track(id, step, of) {
  $(id).replaceChildren(...Array.from({ length: of }, (_, i) => element('i', { className: i < step ? 'past' : '' })));
}

/** How much of the interview is behind the person, from 0 to 1. The daylight in the room follows it. */
function day(part) {
  document.documentElement.style.setProperty('--day', part);
  face?.day?.(part);
}

function showStep() {
  steps.forEach((s, i) => { s.hidden = i !== at; });
  $('setup-step').textContent = t('Step {step} of {steps}', { step: at + 1, steps: steps.length });
  track('setup-track', at + 1, steps.length);
  $('nice').textContent = personName() ? t('Nice to meet you, {name}.', { name: personName() }) : '';
  $('next').dataset.t = at === steps.length - 1 ? 'Start' : 'Next';
  $('next').textContent = t($('next').dataset.t);
}

// ------------------------------------------------------------ microphone test
// Runs only in the browser: nothing is recorded or sent. It also asks for permission
// before the interview, so that question does not come up in the middle of an answer.

let test; // the test that is running

function endTest(message = '') {
  test?.ears.release();
  clearTimeout(test?.timer);
  test = null;
  $('mic-heard').textContent = t(message);
  $('mic-level').classList.remove('on');
  $('mic-test').setAttribute('aria-pressed', false);
  $('mic-test').textContent = t($('mic-test').dataset.t = 'Test my microphone');
}

$('mic-test').onclick = async () => {
  if (test) return endTest();
  sound ??= new AudioContext();
  sound.resume();
  const mine = test = { ears: new Ears(sound, {
    onClip() {},
    onLevel(n) {
      $('mic-level').firstElementChild.style.transform = `scaleX(${n})`;
      if (test !== mine || mine.heard || !mine.ears.heard) return;
      mine.heard = true;
      clearTimeout(mine.timer);
      $('mic-heard').textContent = t('I can hear your voice. Your microphone works.');
    },
  }) };
  $('mic-test').setAttribute('aria-pressed', true);
  $('mic-test').textContent = t($('mic-test').dataset.t = 'Stop the test');
  $('mic-heard').textContent = t('Say a few words. The bar moves when I hear you.');
  try { await mine.ears.start(); } catch {
    if (test === mine) endTest('The microphone is not available. You can type your answer, or allow the microphone in your browser.');
    return;
  }
  if (test !== mine) return mine.ears.release(); // stopped while the browser was asking
  $('mic-level').classList.add('on');
  $('mic-check').scrollIntoView({ block: 'nearest' });
  if (!mine.heard) mine.timer = setTimeout(() => { $('mic-heard').textContent = t('I cannot hear anything yet. Check that your microphone is on and not muted.'); }, 7000);
};

function goTo(step, moving = true) {
  endTest();
  hush();
  at = step;
  if (document.body.dataset.screen !== 'setup') show('setup');
  if (moving) remember({ screen: 'setup', at });
  $('setup-error').textContent = '';
  showStep();
  scrollTo(0, 0);
  // screen readers read the new question at once; the name box can be typed in straight away
  (steps[at].querySelector('input[type=text]') ?? steps[at].querySelector('h1')).focus();
}
$('back').onclick = () => { if (at) goTo(at - 1); else goHome(); };
$('begin').onclick = $('begin-too').onclick = () => { face?.nod(); goTo(0); };
$('name').oninput = () => face?.name(personName()); // the card on Kiran's desk fills in as the person types

function bringKiran() {
  if (face) return;
  face = { mood() {}, talk() {}, nod() {}, wave() {}, lookAt() {}, evening() {}, rest() {}, shot() {}, name() {}, day() {}, async sign() {}, stopSigning() {} }; // everything works even if 3D does not
  faceReady = import('./face.js').then((m) => m.showFace($('stage'), settings.calm, $('panel'), $('signed-words'), () => document.body.classList.add('solid')))
    .then((f) => {
      face = f;
      face.calm(settings.calm);
      face.mood(talk?.mood ?? 'resting');
      face.shot(document.body.dataset.screen);
      face.name(personName());
      $('stage').classList.add('ready');
      watchRoom();
      if (!talk) face.wave();
    })
    .catch((e) => { console.warn('No 3D here:', e); });
}

async function begin() {
  options = await (await call('api/options')).json();
  $('hard-choice').hidden = !options.hard; // only when there are reviewed questions for it
  $('signed-choice').hidden = !options.signed; // only when a signer has checked the clips
  pick(options.setups[0]);
  // start in the language the browser already uses, when we have it
  language = options.languages.find((l) => l.code.split('-')[0] === navigator.language.split('-')[0]) ?? options.languages[0];
  showLanguages();
  showWall();
  await speakLanguage(language.code);
  // Kiran is there from the first step, unless the person is saving data
  if (!navigator.connection?.saveData) bringKiran();
}

function show(id) {
  for (const s of ['home', 'setup', 'interview', 'notes']) $(s).hidden = s !== id;
  $('panel').hidden = id === 'home';
  document.body.dataset.screen = id;
  face?.shot(id);
  scrollTo(0, 0);
  watchRoom();
}

// ------------------------------------------------------------ moving between pages
// The browser's Back button works like it does on any site. During an interview it leads to the notes, so nothing is lost.

const remember = (place, instead = false) => history[instead ? 'replaceState' : 'pushState'](place, '');

function goHome(moving = true) {
  endTest();
  hush();
  show('home');
  day(0);
  face?.mood('resting');
  showKept();
  if (moving) remember({ screen: 'home' });
  $('hero-title').focus({ preventScroll: true });
}

$('brand').onclick = (e) => {
  if (e.ctrlKey || e.metaKey) return; // a new tab is fine at any time
  e.preventDefault();
  if ($('interview').hidden) goHome(); // not in the middle of an interview: "End interview" is the way out
};

addEventListener('popstate', ({ state }) => {
  if (!state && !$('home').hidden) return; // a link inside the home page
  if (!$('interview').hidden) {
    remember({ screen: 'interview' });
    if (!$('interview').classList.contains('writing')) $('end').click();
  } else if (state?.screen === 'setup') goTo(state.at, false);
  else if (state?.screen === 'notes' && $('notes-list').children.length) { show('notes'); $('notes-title').focus(); }
  else goHome(false);
});

/** Kiran says hello in the language chosen. The clip is a file, so it costs nothing and works at once. */
async function sayHello(words) {
  hush();
  sound ??= new AudioContext();
  sound.resume();
  face?.wave();
  words.textContent = t("Hi, I'm Kiran. Let's practise your interview.");
  const { code } = language;
  try {
    const clip = await (await call(`hello/${code}.mp3`)).arrayBuffer().then((b) => sound.decodeAudioData(b));
    if (code === language.code && !$('home').hidden) await play(clip, words);
  } catch { /* the words are on the screen */ }
}
$('hello').onclick = () => sayHello($('hello-words'));

/** The names of the languages, very large. Each one changes the language and says hello in it. */
function showWall() {
  $('wall').replaceChildren(...options.languages.map((l) => {
    const button = element('button', { type: 'button', title: l.name, textContent: l.own, lang: spoken(l.code), onclick: async () => {
      sound ??= new AudioContext(); // must be made during a press
      const before = button.getBoundingClientRect().top;
      $('languages').querySelector(`[value=${l.code}]`).checked = true;
      await choose(l);
      scrollBy({ top: button.getBoundingClientRect().top - before, behavior: 'instant' }); // the page grows or shrinks with the language
      sayHello($('wall-words'));
    } });
    return button;
  }));
}
// long lines, large text or a low window can bring the words down to the desk, where they are hard to read
new ResizeObserver(([{ target }]) => {
  const inside = target.classList.contains('sheet') ? 28 : 0;
  const end = target.getBoundingClientRect().bottom + scrollY - inside;
  if (!$('home').hidden) target.classList.toggle('sheet', end > innerHeight * 0.79);
}).observe(document.querySelector('#hero .words'));

/** On the home page, it is evening in Kiran's room at the end. */
function watchRoom() {
  const home = !$('home').hidden, wide = innerWidth > 800;
  const end = document.querySelector('.story').getBoundingClientRect().bottom;
  const evening = home && wide && end < innerHeight * 0.7;
  if (evening !== document.body.classList.contains('evening')) {
    document.body.classList.toggle('evening', evening);
    face?.evening(evening);
    face?.shot(evening ? 'evening' : document.body.dataset.screen);
  }
  face?.rest(home && !wide && scrollY > innerHeight * 0.5); // on a phone the glass is over Kiran from here on
}
addEventListener('scroll', watchRoom, { passive: true });
addEventListener('resize', watchRoom);
// Kiran looks where the person is: at the pointer, or at what the keyboard has reached
addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && !$('home').hidden) face?.lookAt(e.clientX, e.clientY); }, { passive: true });
$('home').addEventListener('focusin', ({ target }) => {
  const box = target.getBoundingClientRect();
  if (target.matches(':focus-visible') && target.id !== 'hero-title') face?.lookAt(box.left + box.width / 2, box.top + box.height / 2);
});

const markWall = () => [...$('wall').children].forEach((b, i) => b.setAttribute('aria-pressed', options.languages[i] === language));

const sample = new Sample({ canvas: $('sample-line'), list: $('sample-words'), button: $('sample-play'), onChange(on) {
  if (on) quiet();
  $('sample-play').classList.toggle('on', on);
  $('sample-play').textContent = t($('sample-play').dataset.t = on ? 'Stop' : 'Listen to a practice');
} });

makePond($('pond'), (x, y) => face?.lookAt(x, y)); // Kiran looks over at each pebble

const trial = new Try({
  t, hush, beep: tone,
  sound(loud) { if (loud) { sound ??= new AudioContext(); sound.resume(); } return sound; },
  still: () => document.body.classList.contains('calm') || matchMedia('(prefers-reduced-motion: reduce)').matches,
  phrase: () => language.done,
  setups: () => options.setups.slice(1),
  // Kiran in the room behind acts the scene as well
  talk(buffer, seconds) { face?.talk(buffer, seconds); },
  mood(name) { face?.mood(name); },
  nod() { face?.nod(); },
  still3d(id) { face?.calm?.(settings.calm || Boolean(id && options.setups.find((s) => s.id === id).settings.calm)); },
  start(id) { hush(); pick(options.setups.find((s) => s.id === id)); showSetups(); goTo(0); },
});

$('setup').onsubmit = async (event) => {
  event.preventDefault();
  if (at < steps.length - 1) { face?.nod(); return goTo(at + 1); }
  const button = $('next');
  $('setup-error').textContent = '';
  button.disabled = true;
  endTest();
  sound ??= new AudioContext(); // must be made during a press, or browsers keep it silent
  sound.resume();
  try {
    const { code } = language;
    const { id, lines } = await post('api/interviews', {
      language: code, easy: settings.easy, practice: new FormData($('setup')).get('practice'), name: personName(),
    });
    talk = { id, language, clips: Promise.resolve(), turn: 0, lines: [] };
    const signed = new FormData($('setup')).get('practice') === 'signed'; // Kiran first asks about the job in writing, so no line has a clip yet
    $('interview').classList.toggle('signed', signed);
    if (signed) settings.captions = true; // signs always start with the words beside them
    $('captions').replaceChildren();
    for (const part of ['captions', 'answer', 'signed-words']) $(part).lang = spoken(code);
    $('pace').value = settings.pace;
    showSecondLanguages();
    toggles();
    show('interview');
    remember({ screen: 'interview' });
    $('done').focus({ preventScroll: true }); // the Start button is gone, so keep the keyboard somewhere useful
    bringKiran();
    await kiranSays(lines);
  } catch (e) { (talk && !$('interview').hidden ? $('error') : $('setup-error')).textContent = t(e.message); }
  button.disabled = false;
};

// ------------------------------------------------------------ Kiran talks

function toggles() {
  $('captions').hidden = !settings.captions;
  $('stage').classList.toggle('no-words', !settings.captions);
  $('also').hidden = !settings.captions || !$('also-text').textContent;
  $('captions-toggle').setAttribute('aria-pressed', settings.captions);
  $('voice-toggle').setAttribute('aria-pressed', settings.voice);
  // when the voice is off, screen readers read the captions instead
  for (const part of ['captions', 'also']) $(part).setAttribute('aria-live', settings.voice ? 'off' : 'polite');
}

function showSecondLanguages() {
  if (also === talk.language.code) also = '';
  $('also-in').replaceChildren(element('option', { value: '', textContent: t('No other language') }),
    ...options.also.filter((l) => l.code !== talk.language.code).map((l) => element('option', { value: l.code, lang: spoken(l.code), textContent: l.name === l.own ? l.own : `${l.own} (${l.name})` })));
  $('also-in').value = also;
}

// The question in a second language, under the caption. The interview never waits for it.
async function showAlso(lines = talk.lines) {
  const asked = talk.asked = lines.findLast((l) => l.asks);
  const code = also;
  $('also-text').textContent = $('also-from').textContent = '';
  toggles();
  if (!asked || !code) return;
  let said;
  try { said = await (await call(`api/interviews/${talk.id}/also/${asked.line}?language=${code}`)).json(); } catch { /* told below */ }
  if (asked !== talk?.asked || code !== also) return; // a newer question or language is showing
  $('also').lang = said ? spoken(code) : '';
  $('also').dir = said && code === 'ur-IN' ? 'rtl' : 'ltr';
  $('also-from').lang = spoken(talk.language.code);
  $('also-text').textContent = said ? said.text : t('This question could not be translated.');
  $('also-from').textContent = said?.translated ? t('Translated by computer, so it may have mistakes') : '';
  toggles();
}

const mood = (name) => { talk.mood = name; face.mood(name); $('turn').dataset.now = name; };
const status = (text) => {
  // a screen reader must not talk over Kiran's voice
  $('status').setAttribute('aria-live', settings.voice && ['Kiran is talking', 'Kiran is signing'].includes(text) ? 'off' : 'polite');
  $('status').textContent = t(text, { done: t("I'm done"), speak: t('Speak') });
};

const beep = (high) => { if (settings.voice) tone(high); };

function tone(high) {
  const o = sound.createOscillator(), g = sound.createGain(), t = sound.currentTime;
  o.frequency.value = high ? 780 : 520;
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(0.12, t + 0.02);
  g.gain.linearRampToValueAtTime(0, t + 0.18);
  o.connect(g).connect(sound.destination);
  o.start(t); o.stop(t + 0.2);
}

const fetchVoice = (line) => call(`api/interviews/${talk.id}/voice/${line}?pace=${settings.pace}`)
  .then((r) => r.arrayBuffer()).then((b) => sound.decodeAudioData(b));

// a long break is fine: tell the server that the person is still here
setInterval(() => { if (talk && !talk.gone) call(`api/interviews/${talk.id}/still-here`).catch(() => {}); }, 4 * 60 * 1000);

function quiet() { face?.stopSigning(); try { playing?.stop(); } catch { /* already over */ } }
function hush() { quiet(); sample.stop(); trial.stop(); }

const voiceLine = new VoiceLine($('voice-line')); // Kiran's voice, then the person's

/** Words Kiran has not said yet are a little lighter, so the eye can follow the voice. */
function followWords(p, part) {
  const text = p?.firstChild;
  if (!text || !globalThis.Highlight) return; // older browsers show the whole line at once
  if (part >= 1) return CSS.highlights.delete('to-come');
  const end = text.data.indexOf(' ', Math.floor(part * text.length));
  const rest = new Range();
  rest.setStart(text, end < 0 ? text.length : end);
  rest.setEnd(text, text.length);
  CSS.highlights.set('to-come', new Highlight(rest));
}

function play(buffer, caption) {
  return new Promise((over) => {
    const source = sound.createBufferSource(), meter = sound.createAnalyser(), wave = new Float32Array(1024);
    meter.fftSize = 1024;
    source.buffer = buffer;
    source.connect(meter).connect(sound.destination);
    const show = setInterval(() => {
      meter.getFloatTimeDomainData(wave);
      voiceLine.add(Math.min(1, Math.sqrt(wave.reduce((a, x) => a + x * x, 0) / wave.length) * 4));
      if (!settings.calm) followWords(caption, Math.max(0, sound.currentTime - start - late) / buffer.duration);
    }, 50);
    source.onended = () => { clearInterval(show); followWords(caption, 1); face.talk(null); over(); };
    playing = source;
    let start = Infinity;
    const late = sound.outputLatency || sound.baseLatency || 0; // wireless earphones play late
    face.talk(buffer, () => sound.currentTime - start - late); // Kiran reads the clip first, so a slow phone is ready in time
    source.start();
    start = sound.currentTime;
  });
}

/** Nobody can read and watch hands at the same moment, so a written line gets its own time before the signing starts. */
async function timeToRead(text, turn) {
  const end = performance.now() + Math.min(9000, 1000 + text.length * 55);
  while (performance.now() < end && turn === talk?.turn && !talk.jumpedIn) await new Promise((go) => setTimeout(go, 100));
}

async function kiranSays(lines, repeat = false) {
  const turn = ++talk.turn; // a newer turn stops this one
  talk.sending = false;
  stopListening();
  busy(true);
  $('mic').ariaDisabled = false; // the person may jump in at any time
  $('mic').hidden = settings.answer === 'type';
  talk.speaking = true;
  talk.jumpedIn = false;
  if (!repeat) {
    $('captions').querySelectorAll('p').forEach((p) => p.classList.add('past'));
    while ($('captions').children.length > 1) $('captions').firstChild.remove();
    talk.lines = lines;
    showAlso();
    $('answer').value = '';
    $('hints').hidden = true;
  }
  if (lines.some((l) => l.care)) { $('care').hidden = false; $('care').scrollIntoView({ block: 'nearest' }); }
  const { step, steps, finished } = lines.at(-1);
  $('step').textContent = finished ? '' : talk.again ? t('Practising this question again') : !step ? '' : t('Question {step} of {steps}', { step, steps });
  track('track', finished ? steps : step, steps);
  day(finished ? 1 : step / (steps + 1));
  voiceLine.clear();
  // ask for the microphone while Kiran talks, so that the browser's question does not use up the start of an answer
  if (settings.autolisten && settings.answer === 'speak' && !finished && !talk.noMic) openEars().open().catch(() => {});
  const voices = settings.voice ? lines.map((l) => fetchVoice(l.line).catch(() => null)) : [];
  mood('speaking');
  status('Kiran is talking');
  for (const [i, said] of lines.entries()) {
    const buffer = await voices[i];
    if (turn !== talk?.turn) return;
    if (!repeat) $('captions').append(element('p', { textContent: said.text }));
    // under the hands, and it stays while the person answers, so nobody has to look away to read
    $('signed-words').textContent = i === lines.length - 1 && !finished ? said.text : '';
    let signing;
    if (talk.jumpedIn) continue; // show the rest, but do not say it
    if (!said.clip) status('Kiran is talking');
    else {
      await faceReady;
      if (turn !== talk?.turn) return;
      status('Kiran is signing');
      if ($('stage').getBoundingClientRect().top < 0) scrollTo({ top: 0 }); // on a small phone Kiran has scrolled away by now
      signing = face.sign(said.clip).catch((e) => console.warn('Could not sign:', e)); // the caption is there too
    }
    if (buffer) await play(buffer, repeat ? null : $('captions').lastElementChild);
    else if (!settings.voice && lines[i + 1]?.clip) await timeToRead(said.text, turn);
    await signing;
    if (!buffer && settings.voice) { settings.captions = true; toggles(); }
    if (turn !== talk?.turn) return;
  }
  talk.speaking = false;
  if (!repeat && lines.some((l) => l.care)) { // no microphone and no hurry: just the numbers
    talk.jumpedIn = false;
    yourTurn(true);
    return $('care-title').focus();
  }
  if (finished) { $('resume').hidden = true; return showNotes(); }
  yourTurn();
}

// ------------------------------------------------------------ the person answers

// Not "disabled": that would throw the keyboard and screen reader back to the top of the page.
function busy(on) { for (const id of ['done', 'mic', 'skip', 'help-me']) $(id).ariaDisabled = on; }
$('interview').addEventListener('click', (e) => { if (e.target.closest('[aria-disabled=true]')) e.stopImmediatePropagation(); }, true);

function yourTurn(quiet = false) {
  busy(false);
  mood('listening');
  $('mic').hidden = settings.answer === 'type';
  $('tip').textContent = settings.answer === 'speak' && settings.phrase
    ? t('Pauses are fine. When you finish, press "{done}" or say "{phrase}".', { done: t("I'm done"), phrase: talk.language.done })
    : t('Take all the time you need. Press "{done}" when you finish.', { done: t("I'm done") });
  if (quiet) return status('');
  if (settings.answer === 'type' || talk.noMic) { status('Your turn. Type your answer.'); $('answer').focus(); }
  else if (settings.autolisten || talk.jumpedIn) startListening();
  else { status('Your turn. Press "{speak}", or type.'); $('mic').focus(); }
  // on a phone, moving to the button must not push the question off the screen
  if (innerHeight >= 600) $('captions').lastElementChild?.scrollIntoView({ block: 'nearest' });
}

function addWords(text) {
  if (!text) return;
  const box = $('answer');
  box.value = `${box.value.trimEnd()} ${text}`.trim();
  box.scrollTop = box.scrollHeight;
}

function onClip(blob) {
  const { turn, id } = talk;
  // clips are sent one after another, so the words stay in order
  talk.clips = talk.clips.then(async () => {
    if (turn !== talk?.turn) return;
    try {
      const { text, done } = await (await call(`api/interviews/${id}/listen`, { method: 'POST', body: blob })).json();
      if (turn !== talk?.turn) return;
      addWords(text);
      if (done && settings.phrase) finishTurn(); // the set phrase
      else if (done) addWords(talk.language.done);
      else if (text) face.nod();
    } catch (e) { $('error').textContent = `${t(e.message)} ${t('Some words may be missing. You can type them.')}`; }
  });
}

function openEars() {
  return talk.ears ??= new Ears(sound, { onClip, onLevel: (n) => { voiceLine.add(n); $('meter').firstElementChild.style.transform = `scaleX(${n})`; } });
}

async function startListening() {
  $('error').textContent = '';
  hush();
  const ears = openEars();
  if (!ears.node) status('Your browser is asking to use the microphone. Allow it, or type your answer.');
  try { await ears.start(); } catch {
    if (talk?.ears !== ears) return;
    talk.ears = null;
    talk.noMic = true; // say it once, and do not try again by itself
    $('error').textContent = t('The microphone is not available. You can type your answer, or allow the microphone in your browser.');
    status('Your turn. Type your answer.');
    return $('answer').focus();
  }
  if (talk?.ears !== ears) return ears.release(); // the interview ended while the browser asked for the microphone
  if (!ears.on) return; // the person typed an answer instead
  beep(true);
  $('mic').textContent = t('Pause listening');
  $('mic').setAttribute('aria-pressed', true);
  $('meter').classList.add('on');
  voiceLine.clear();
  $('turn').dataset.now = 'hearing';
  status('Listening. Pauses are fine.');
}

function stopListening() {
  if (!talk.ears?.on) return;
  talk.ears.stop();
  $('mic').textContent = t('Speak');
  $('mic').setAttribute('aria-pressed', false);
  $('meter').classList.remove('on');
  $('turn').dataset.now = 'listening';
}

async function finishTurn() {
  if (talk.sending) return;
  talk.sending = true;
  $('error').textContent = '';
  const spoke = talk.ears?.on;
  stopListening();
  if (spoke) beep(false);
  const { turn } = talk;
  status('Finishing your words');
  let seen;
  do { seen = talk.clips; await seen; } while (seen !== talk?.clips && talk);
  if (!talk || turn !== talk.turn) return;
  talk.sending = false;
  const text = $('answer').value.trim();
  if (!text) {
    if (spoke) await startListening(); // still their turn, so what they say next must not be lost
    if (turn === talk?.turn) status('I have no words yet. Speak or type your answer, or skip this question.');
    return;
  }
  if (settings.review && spoke) {
    status('Is this what you said? Fix anything, then press "{done}" to send it.');
    return $('answer').focus();
  }
  send(text);
}

/** For someone who is stuck: the question in simpler words, and first words to begin an answer with. */
async function helpMe() {
  const { turn } = talk, listening = talk.ears?.on;
  stopListening();
  hush();
  $('error').textContent = '';
  try {
    const { simple, ways, private: own, line } = await post(`api/interviews/${talk.id}/help`);
    if (turn !== talk?.turn) return;
    $('simpler').textContent = simple;
    $('simpler').hidden = !simple;
    $('private').hidden = !own;
    $('ways-to-start').replaceChildren(...ways.map(({ about, start }) => {
      const use = element('button', { type: 'button', textContent: start, onclick: () => {
        addWords(start.replace(/\s*…$/, ''));
        if (settings.answer === 'type' || talk.noMic) $('answer').focus();
        else if (!talk.ears?.on) startListening().then(() => $('mic').focus());
      } });
      use.setAttribute('aria-label', t('Put this in your answer: {words}', { words: start.replace(/\s*…$/, '') }));
      return element('li', {}, ...(about ? [element('p', { textContent: about })] : []), use);
    }));
    $('hints').hidden = false;
    $('hints-title').focus({ preventScroll: true });
    $('hints').scrollIntoView({ block: 'nearest' });
    if (settings.voice) {
      const buffer = await fetchVoice(line).catch(() => null);
      if (turn !== talk?.turn || $('hints').hidden || talk.ears?.on) return;
      if (buffer) {
        mood('speaking');
        status('Kiran is talking');
        await play(buffer);
        if (turn !== talk?.turn) return;
        if (!talk.ears?.on) mood('listening');
      }
    }
    if (talk.ears?.on) return; // they have started to answer already
    if (listening && !$('hints').hidden) startListening();
    else status(settings.answer === 'type' || talk.noMic ? 'Your turn. Type your answer.' : 'Your turn. Press "{speak}", or type.');
  } catch (e) { $('error').textContent = t(e.message); }
}

async function send(text) {
  const { turn } = talk;
  busy(true);
  mood('thinking');
  status('Kiran is thinking about what you said');
  try {
    const { lines } = await post(`api/interviews/${talk.id}/answer`, { text });
    if (turn === talk?.turn) await kiranSays(lines);
    else if (talk) talk.late = lines; // the person ended first, and may still come back
  } catch (e) {
    $('error').textContent = t(e.message);
    talk.gone = e.gone; // the answer stays on screen to copy, and "End interview" goes back to the start
    busy(false); // the answer is still in the box
    mood('listening');
    status('Your answer was not sent. Press "{done}" to try again.');
  }
}

$('care-close').onclick = () => { $('care').hidden = true; if (!$('interview').hidden) $('answer').focus(); };
$('done').onclick = finishTurn;
$('mic').onclick = () => {
  if (talk.speaking) { talk.jumpedIn = true; hush(); return; }
  if (talk.ears?.on) { stopListening(); status('Paused. Press "{speak}" to go on, or "{done}".'); } else startListening();
};
// typing and speaking at once would mix the words up, and the keys would be heard as sounds
$('answer').oninput = () => {
  if (!talk.ears?.on) return;
  stopListening();
  status('Paused. Press "{speak}" to go on, or "{done}".');
};
$('answer').onkeydown = (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && $('done').ariaDisabled !== 'true') finishTurn(); };
$('again').onclick = () => { hush(); kiranSays(talk.lines.slice(-1), true); };
$('skip').onclick = () => { stopListening(); hush(); send('I want to skip this question. Next question, please.'); };
$('help-me').onclick = helpMe;
$('hints-close').onclick = () => { $('hints').hidden = true; hush(); $('help-me').focus(); };
$('pace').onchange = () => { settings.pace = $('pace').value; };
$('also-in').onchange = () => { also = $('also-in').value; showAlso(); };
$('captions-toggle').onclick = () => { settings.captions = !settings.captions; toggles(); };
$('voice-toggle').onclick = () => { settings.voice = !settings.voice; if (!settings.voice) hush(); toggles(); };
$('end').onclick = () => { hush(); if (talk.gone) startOver(t('This interview has ended. Please start again.')); else { $('resume').hidden = Boolean(talk.again); showNotes(); } };

// ------------------------------------------------------------ notes

/** The support the person asked for, as a message for a real employer. They can change it before copying. */
function employerMessage({ message, own }) {
  const card = element('div', { className: 'said' }), head = element('div');
  head.append(element('h2', { id: 'request-title', textContent: t('A message you can send') }));
  const box = element('textarea', { value: message, rows: message.split('\n').length + 2, lang: 'en' });
  box.setAttribute('aria-labelledby', 'request-title');
  const copied = element('span', { role: 'status' });
  card.append(
    element('p', { textContent: `${t('Kiran wrote this from the support you asked for. You can send it to an employer before an interview.')} ${t('Check it first, and fill in your name and theirs.')}` }),
    box,
  );
  if (!CSS.supports('field-sizing', 'content')) { // older browsers: grow the box by hand, so nothing is cut off
    const grow = () => { box.style.height = 'auto'; box.style.height = `${box.scrollHeight + 2}px`; };
    box.oninput = grow;
    requestAnimationFrame(grow);
  }
  if (own) card.append(element('h3', { textContent: t('What it says') }), ...own.split('\n').map((line) => element('p', { textContent: line })));
  card.append(element('div', { className: 'buttons' }, element('button', {
    type: 'button', textContent: t('Copy the message'),
    onclick: async () => {
      try { await navigator.clipboard.writeText(box.value); } catch { box.select(); document.execCommand('copy'); }
      copied.textContent = t('Copied');
    },
  }), copied));
  return element('section', { className: 'note request' }, head, card);
}

/** The whole interview in a few lines, above everything else. */
function overallFeedback({ summary, went_well: good, work_on: next, line }, live) {
  const head = element('div'), card = element('div', { className: 'said' });
  head.append(element('h2', { textContent: t('Your whole interview') }));
  const list = (title, points) => (points.length ? [element('div', {}, element('h3', { textContent: t(title) }), element('ul', {}, ...points.map((x) => element('li', { textContent: x }))))] : []);
  card.append(element('p', { className: 'summary', textContent: summary }), element('div', { className: 'pair' }, ...list('What went well', good), ...list('What to work on', next)));
  if (live) card.append(element('div', { className: 'buttons' }, element('button', { type: 'button', textContent: t('Read this aloud'), onclick: async () => { hush(); play(await fetchVoice(line)); } })));
  return element('section', { className: 'note overall' }, head, card);
}

/** One clear thing to do next, above all the notes. */
function practiseNext({ id, question, note, again }, live) {
  const head = element('div'), card = element('div', { className: 'said' });
  head.append(element('h2', { textContent: t('Practise this next') }));
  card.append(element('p', { className: 'question', textContent: question }));
  if (!again) card.append(element('h3', { textContent: t('One thing to add') }), element('p', { textContent: note.add_next }));
  if (live) card.append(element('div', { className: 'buttons' }, element('button', { type: 'button', textContent: t('Practise it now'), onclick: () => tryAgain(id) })));
  return element('section', { className: 'note next' }, head, card);
}

/** The example answer in English too, or their own answer when nothing was missing, for people who practise in their own language and have an interview in English. */
function inEnglish(item, live) {
  const words = element('div', { className: 'english', role: 'status' });
  const write = () => words.replaceChildren(element('h3', { textContent: t('In English') }), element('p', { textContent: item.english.text, lang: 'en' }));
  if (item.english) write();
  if (!live) return [words];
  const failed = element('p', { className: 'error', role: 'alert' });
  const button = element('button', { type: 'button', className: 'say', textContent: t('Say it in English'), onclick: async () => {
    if (button.ariaDisabled === 'true') return;
    hush();
    failed.textContent = '';
    button.ariaDisabled = true;
    try {
      item.english ??= await post(`api/interviews/${talk.id}/english`, { question: item.id });
      write();
      play(await fetchVoice(item.english.line));
    } catch (e) { failed.textContent = t(e.message); }
    button.ariaDisabled = false;
  } });
  return [element('div', { className: 'buttons' }, button), words, failed];
}

/** Puts the notes on the page. live: the interview is still there, so questions can be tried again and read aloud. */
function layOut({ notes, overall, request, next }, code, live = true) {
  let latest; // the note for the question that was just practised again
  $('notes-list').lang = spoken(code);
  const part = (title, text) => (text ? [element('h3', { textContent: t(title) }), element('p', { textContent: text })] : []);
  $('notes-list').replaceChildren(...notes.filter((n) => n.answer).map((item) => {
    const { id: topic, question, kind, answer, note, line, again } = item;
    const card = element('div', { className: 'said' }), asked = element('div');
    if (kind === 'hard') asked.append(element('p', { className: 'tag', textContent: t('Hard moment') }));
    asked.append(element('h2', { textContent: question }));
    if (note) {
      if (note.quote) card.append(element('h3', { textContent: t('Your words that worked') }), element('blockquote', {}, element('span', { textContent: `“${note.quote}”` })));
      card.append(...part('What came through', note.came_through));
      card.append(...part('One thing to add', note.add_next), ...part('You could say', note.try_saying));
      if (/\[.+\]/.test(note.try_saying)) card.append(element('p', { className: 'hint', textContent: t('Fill the gap in brackets with your own details.') }));
    } else card.append(element('p', { textContent: t('There is no note for this answer.') }));
    if (code !== 'en-IN') card.append(...inEnglish(item, live));
    if (again) {
      const heading = element('h3', { textContent: t('What is new this time') });
      const box = element('div', { className: 'again' });
      if (again.change) box.append(heading, element('p', { textContent: again.change }));
      box.append(element('h3', { textContent: t('Your new answer') }), element('p', { textContent: again.answer }));
      card.append(box);
    }
    if (live && topic === talk.again) latest = card;
    card.append(element('details', {}, element('summary', { textContent: t('Your full answer') }), element('p', { textContent: answer })));
    const buttons = element('div', { className: 'buttons' });
    if (live && line !== undefined) {
      buttons.append(element('button', { type: 'button', textContent: t('Read this note aloud'), onclick: async () => { hush(); play(await fetchVoice(line)); } }));
    }
    if (live) buttons.append(element('button', { type: 'button', textContent: t('Try this question again'), onclick: () => tryAgain(topic) }));
    if (live) card.append(buttons);
    return element('article', { className: 'note' }, asked, card);
  }));
  if (!$('notes-list').children.length) $('notes-list').append(element('p', { textContent: t('You did not answer any questions this time, so there are no notes.') }));
  const first = notes.find((n) => n.id === next);
  if (first) $('notes-list').prepend(practiseNext(first, live));
  if (overall) $('notes-list').prepend(overallFeedback(overall, live));
  if (request) $('notes-list').append(employerMessage(request));
  $('notes-list').classList.toggle('old', !live);
  return latest;
}

async function showNotes() {
  const { id } = talk;
  talk.turn += 1;
  stopListening();
  talk.ears?.release();
  talk.ears = null;
  busy(true);
  mood('thinking');
  status('Writing your notes');
  $('interview').classList.add('writing');
  try {
    talk.notes = await post(`api/interviews/${id}/notes`);
    const latest = layOut(talk.notes, talk.language.code);
    keepBox();
    day(1);
    mood('resting');
    show('notes');
    remember({ screen: 'notes' }, true);
    const changed = latest?.querySelector('.again h3');
    if (changed) { changed.tabIndex = -1; changed.focus(); latest.scrollIntoView({ block: 'start' }); } else $('notes-title').focus();
  } catch (e) {
    if (e.gone) return startOver(t(e.message));
    $('error').textContent = t(e.message);
    status('Your notes are not ready. Please try again.');
  } finally { $('interview').classList.remove('writing'); }
}

async function tryAgain(topic) {
  hush();
  sound.resume();
  try {
    const { lines } = await post(`api/interviews/${talk.id}/again`, { question: topic });
    talk.again = topic;
    $('captions').replaceChildren();
    $('error').textContent = '';
    show('interview');
    remember({ screen: 'interview' });
    await kiranSays(lines);
  } catch (e) { $('notes-error').textContent = t(e.message); }
}

// ------------------------------------------------------------ notes that the person chose to keep
// Only after pressing the button, and only in this browser. Nothing is kept by itself, because on a
// shared computer the notes could tell someone about a disability.

const KEPT = 'kiran-notes';
const readKept = () => { try { return JSON.parse(localStorage.getItem(KEPT)) ?? []; } catch { return []; } };
const saveKept = (all) => localStorage.setItem(KEPT, JSON.stringify(all.slice(0, 20)));
const dayOf = (time) => new Intl.DateTimeFormat(document.documentElement.lang, { day: 'numeric', month: 'long', year: 'numeric' }).format(time);

function keepBox(live = true) {
  $('keep-box').hidden = !live || !talk.notes.notes.some((n) => n.answer);
  $('keep').hidden = false;
  $('kept-now').textContent = '';
  $('notes-lead').textContent = t($('notes-lead').dataset.t);
}

$('keep').onclick = () => {
  const mine = { id: talk.id, time: Date.now(), code: talk.language.code, notes: talk.notes };
  try { saveKept([mine, ...readKept().filter((k) => k.id !== talk.id)]); } catch { $('kept-now').textContent = t('This browser does not allow it. You can print or save the notes instead.'); return; }
  $('kept-now').textContent = t('Kept on this device.');
  $('kept-now').tabIndex = -1;
  $('kept-now').focus();
  $('keep').hidden = true;
};

function showKept() {
  const all = readKept();
  $('kept').hidden = !all.length;
  $('kept-list').replaceChildren(...all.map((k) => {
    const next = k.notes.notes.find((n) => n.id === k.notes.next);
    const words = element('div', {}, element('b', { textContent: dayOf(k.time) }));
    if (next) words.append(element('p', { className: 'hint', textContent: t('Practise this next') }), element('p', { textContent: next.question, lang: spoken(k.code) }));
    return element('li', {}, words, element('div', { className: 'buttons' },
      element('button', { type: 'button', textContent: t('Read the notes'), onclick: () => {
        layOut(k.notes, k.code, false);
        $('keep-box').hidden = $('resume').hidden = true;
        $('notes-lead').textContent = dayOf(k.time);
        day(1);
        show('notes');
        remember({ screen: 'notes' });
        $('notes-title').focus();
      } }),
      element('button', { type: 'button', className: 'quiet', textContent: t('Delete'), onclick: () => {
        saveKept(readKept().filter((x) => x.id !== k.id));
        showKept();
        $($('kept').hidden ? 'hero-title' : 'kept-title').focus();
      } })));
  }));
}

function startOver(why = '') {
  hush();
  if (talk) stopListening();
  talk?.ears?.release();
  talk = null;
  day(0);
  face?.mood('resting');
  goTo(steps.length - 1); // the language, name and setup are kept
  $('setup-error').textContent = why;
}
// "End interview" is easy to press by accident, so there is a way back to the same question
$('resume').onclick = () => {
  const { late, lines } = talk;
  talk.late = null;
  hush();
  $('error').textContent = '';
  show('interview');
  remember({ screen: 'interview' });
  $('done').focus({ preventScroll: true });
  if (late) kiranSays(late); else kiranSays(lines.slice(-1), true);
};
// closing or refreshing the page would lose the answers, so the browser asks first
addEventListener('beforeunload', (e) => { if (talk && !talk.gone && !$('interview').hidden) e.preventDefault(); });
$('restart').onclick = () => { if (talk) call(`api/interviews/${talk.id}`, { method: 'DELETE' }).catch(() => {}); startOver(); };
$('print').onclick = () => print();

remember({ screen: 'home' }, true);
begin().catch((e) => { $('home-error').textContent = t(e.message); });
