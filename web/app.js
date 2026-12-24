import { Ears } from './ears.js';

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

let options, settings, talk; // talk: the interview that is running
let sound, face;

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
  throw new Error(typeof detail === 'string' ? detail : 'Something went wrong. Please try again.');
}
const post = (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) }).then((r) => r.json());

// ------------------------------------------------------------ first screen

function showSettings() {
  $('settings').replaceChildren(...Object.entries(SETTINGS).map(([key, label]) => {
    if (typeof label === 'string') {
      const box = element('input', { type: 'checkbox', checked: settings[key], onchange: () => { settings[key] = box.checked; } });
      return element('label', {}, box, label);
    }
    const list = element('select', { onchange: () => { settings[key] = list.value; applyLook(); } },
      ...Object.entries(label[1]).map(([value, name]) => element('option', { value, textContent: name })));
    list.value = settings[key];
    return element('label', {}, label[0], list);
  }));
}

function applyLook() { document.body.classList.toggle('large', settings.text === 'large'); }

function pick(setup) {
  settings = { ...options.defaults, ...setup.settings };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) settings.calm = true;
  showSettings();
  applyLook();
}

async function begin() {
  options = await (await call('api/options')).json();
  $('language').append(...options.languages.map((l) => element('option', { value: l.code, textContent: l.own === l.name ? l.name : `${l.own} (${l.name})` })));
  $('setups').append(...options.setups.map((s, i) => element('label', { className: 'choice' },
    element('input', { type: 'radio', name: 'setup', value: s.id, checked: i === 0, onchange: () => pick(s) }),
    element('span', {}, element('b', { textContent: s.name }), s.about))));
  $('pace').append(...Object.entries(PACES).map(([value, textContent]) => element('option', { value, textContent })));
  pick(options.setups[0]);
}

function show(id) {
  for (const s of ['setup', 'interview', 'notes']) $(s).hidden = s !== id;
  scrollTo(0, 0);
}

$('setup-form').onsubmit = async (event) => {
  event.preventDefault();
  const button = event.submitter ?? $('setup-form').querySelector('.main');
  $('setup-error').textContent = '';
  button.disabled = true;
  sound ??= new AudioContext(); // must be made during a press, or browsers keep it silent
  sound.resume();
  try {
    const code = $('language').value;
    const { id, lines } = await post('api/interviews', {
      language: code, easy: settings.easy, only_hard: new FormData($('setup-form')).get('practice') === 'hard',
    });
    talk = { id, language: options.languages.find((l) => l.code === code), clips: Promise.resolve(), turn: 0, lines: [] };
    $('captions').replaceChildren();
    for (const part of ['captions', 'answer']) $(part).lang = code;
    $('pace').value = settings.pace;
    toggles();
    show('interview');
    if (!face) {
      face = { mood() {}, talk() {}, nod() {} }; // the interview works even if 3D does not
      import('./face.js').then((m) => m.showFace($('stage'), settings.calm)).then((f) => { face = f; face.mood(talk?.mood ?? 'resting'); })
        .catch((e) => { console.warn('No 3D here:', e); });
    }
    await kiranSays(lines);
  } catch (e) { (talk && !$('interview').hidden ? $('error') : $('setup-error')).textContent = e.message; }
  button.disabled = false;
};

// ------------------------------------------------------------ Kiran talks

function toggles() {
  $('captions').hidden = !settings.captions;
  $('captions-toggle').setAttribute('aria-pressed', settings.captions);
  $('voice-toggle').setAttribute('aria-pressed', settings.voice);
  // when the voice is off, screen readers read the captions instead
  $('captions').setAttribute('aria-live', settings.voice ? 'off' : 'polite');
}

const mood = (name) => { talk.mood = name; face.mood(name); };
const status = (text) => { $('status').textContent = text; };

function beep(high) {
  if (!settings.voice) return;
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

function hush() { try { talk.playing?.stop(); } catch { /* already over */ } }

function play(buffer) {
  return new Promise((over) => {
    const source = sound.createBufferSource(), ear = sound.createAnalyser(), wave = new Float32Array(512);
    source.buffer = buffer;
    source.connect(ear).connect(sound.destination);
    face.talk(() => {
      ear.getFloatTimeDomainData(wave);
      return Math.min(1, Math.sqrt(wave.reduce((a, s) => a + s * s, 0) / wave.length) * 7);
    });
    source.onended = () => { face.talk(null); over(); };
    talk.playing = source;
    source.start();
  });
}

async function kiranSays(lines, repeat = false) {
  const turn = ++talk.turn; // a newer turn stops this one
  talk.sending = false;
  stopListening();
  busy(true);
  if (!repeat) {
    $('captions').querySelectorAll('p').forEach((p) => p.classList.add('past'));
    while ($('captions').children.length > 1) $('captions').firstChild.remove();
    talk.lines = lines;
    $('answer').value = '';
  }
  const { step, steps, finished } = lines.at(-1);
  $('step').textContent = finished ? '' : `Question ${step} of ${steps}`;
  const voices = settings.voice ? lines.map((l) => fetchVoice(l.line).catch(() => null)) : [];
  mood('speaking');
  status('Kiran is talking');
  for (const [i, line] of lines.entries()) {
    const buffer = await voices[i];
    if (turn !== talk?.turn) return;
    if (!repeat) $('captions').append(element('p', { textContent: line.text }));
    if (buffer) await play(buffer);
    else if (settings.voice) { settings.captions = true; toggles(); }
    if (turn !== talk?.turn) return;
  }
  if (finished) return showNotes();
  yourTurn();
}

// ------------------------------------------------------------ the person answers

function busy(on) { for (const id of ['done', 'mic', 'skip']) $(id).disabled = on; }

function yourTurn() {
  busy(false);
  mood('listening');
  $('mic').hidden = settings.answer === 'type';
  $('tip').textContent = settings.answer === 'speak' && settings.phrase
    ? `Pauses are fine. When you finish, press "I'm done" or say "${talk.language.done}".`
    : 'Take all the time you need. Press "I\'m done" when you finish.';
  if (settings.answer === 'type') { status('Your turn. Type your answer.'); $('answer').focus(); }
  else if (settings.autolisten) startListening();
  else { status('Your turn. Press Speak, or type.'); $('mic').focus(); }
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
    } catch (e) { $('error').textContent = `${e.message} Some words may be missing. You can type them.`; }
  });
}

async function startListening() {
  $('error').textContent = '';
  hush();
  talk.ears ??= new Ears(sound, { onClip, onLevel: (n) => { $('meter').firstElementChild.style.transform = `scaleX(${n})`; } });
  try { await talk.ears.start(); } catch {
    talk.ears = null;
    $('error').textContent = 'The microphone is not available. You can type your answer, or allow the microphone in your browser.';
    status('Your turn. Type your answer.');
    return $('answer').focus();
  }
  beep(true);
  $('mic').textContent = 'Pause listening';
  $('mic').setAttribute('aria-pressed', true);
  $('meter').classList.add('on');
  status('Listening. Pauses are fine.');
}

function stopListening() {
  if (!talk.ears?.on) return;
  talk.ears.stop();
  $('mic').textContent = 'Speak';
  $('mic').setAttribute('aria-pressed', false);
  $('meter').classList.remove('on');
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
  if (!text) { status('I have no words yet. Speak or type your answer, or skip this question.'); return; }
  if (settings.review && spoke) {
    status('Is this what you said? Fix anything, then press "I\'m done" to send it.');
    return $('answer').focus();
  }
  send(text);
}

async function send(text) {
  const { turn } = talk;
  busy(true);
  mood('thinking');
  status('Kiran is thinking about what you said');
  try {
    const { lines } = await post(`api/interviews/${talk.id}/answer`, { text });
    if (turn === talk?.turn) await kiranSays(lines);
  } catch (e) {
    $('error').textContent = e.message;
    busy(false); // the answer is still in the box
    mood('listening');
    status('Your answer was not sent. Press "I\'m done" to try again.');
  }
}

$('done').onclick = finishTurn;
$('mic').onclick = () => {
  if (talk.ears?.on) { stopListening(); status('Paused. Press Speak to go on, or "I\'m done".'); } else startListening();
};
$('answer').onkeydown = (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !$('done').disabled) finishTurn(); };
$('again').onclick = () => { hush(); kiranSays(talk.lines.slice(-1), true); };
$('skip').onclick = () => { stopListening(); hush(); send('I want to skip this question. Next question, please.'); };
$('pace').onchange = () => { settings.pace = $('pace').value; };
$('captions-toggle').onclick = () => { settings.captions = !settings.captions; toggles(); };
$('voice-toggle').onclick = () => { settings.voice = !settings.voice; if (!settings.voice) hush(); toggles(); };
$('end').onclick = () => { hush(); showNotes(); };

// ------------------------------------------------------------ notes

async function showNotes() {
  const { id } = talk;
  talk.turn += 1;
  stopListening();
  talk.ears?.release();
  busy(true);
  mood('thinking');
  status('Writing your notes');
  try {
    const { notes } = await post(`api/interviews/${id}/notes`);
    $('notes-list').lang = talk.language.code;
    const part = (title, text) => (text ? [element('h3', { textContent: title, lang: 'en' }), element('p', { textContent: text })] : []);
    $('notes-list').replaceChildren(...notes.filter((n) => n.answer).map(({ question, kind, answer, note, line }) => {
      const card = element('article', { className: 'note' });
      if (kind === 'hard') card.append(element('p', { className: 'tag', textContent: 'Hard moment', lang: 'en' }));
      card.append(element('h2', { textContent: question }));
      if (note) {
        card.append(...part('What came through', note.came_through));
        if (note.quote) card.append(element('h3', { textContent: 'Your words that worked', lang: 'en' }), element('blockquote', { textContent: `“${note.quote}”` }));
        card.append(...part('One thing to add', note.add_next), ...part('You could say', note.try_saying));
      } else card.append(element('p', { textContent: 'There is no note for this answer.', lang: 'en' }));
      card.append(element('details', {}, element('summary', { textContent: 'Your full answer', lang: 'en' }), element('p', { textContent: answer })));
      if (line !== undefined) {
        card.append(element('button', { type: 'button', textContent: 'Read this note aloud', lang: 'en', onclick: async () => { hush(); play(await fetchVoice(line)); } }));
      }
      return card;
    }));
    if (!$('notes-list').children.length) $('notes-list').append(element('p', { textContent: 'You did not answer any questions this time, so there are no notes.', lang: 'en' }));
    show('notes');
    $('notes-title').focus();
  } catch (e) {
    $('error').textContent = e.message;
    status('Your notes are not ready. Press "End interview" to try again.');
  }
}

$('restart').onclick = () => { hush(); call(`api/interviews/${talk.id}`, { method: 'DELETE' }).catch(() => {}); talk = null; show('setup'); $('setup-title').focus(); };
$('print').onclick = () => print();

begin().catch((e) => { $('setup-error').textContent = e.message; });
