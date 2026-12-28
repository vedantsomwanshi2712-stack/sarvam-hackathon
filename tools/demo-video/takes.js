const FIRST_SENTENCE = 3.5; // seconds, in Kiran's second line
const SECOND = 'ur-IN'; // the second language in the advert part

// What happens in each part of the film, in this order. The answers are made up.
// The home page and the setup are takes of their own, so they can be filmed again without the interviews.
exports.start = async (t) => {
  t.filming = true; // Kiran waves as the page opens
  await t.run(0.2);
  await t.narrated('n_open', 0.1);
  t.narrate('n_bowl');
  const bowl = await t.page.evaluate(() => { const b = document.querySelector('#pond').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2, b.width / 2, b.height / 2]; });
  const over = (turn, part) => [bowl[0] + Math.cos(turn) * bowl[2] * part, bowl[1] + Math.sin(turn) * bowl[3] * part];
  await t.rest(...over(0, 0.6));
  for (let i = 1; i <= 75; i++) { [t.x, t.y] = over(i / 9, 0.6); await t.point(t.x, t.y); await t.run(1 / 30); }
  await t.page.mouse.click(...over(3.6, 0.2));
  await t.run(1.6);
  // one question, set up for different people. The examples play without sound here.
  let talk = t.narrate('n_try');
  await t.scrollTo('#try', -50, 1.2);
  await t.click('#ways [data-setup=deaf]', { wait: 0 });
  await t.run(Math.max(4.2, talk - 1.6));
  for (const [setup, least] of [['blind', 5.4], ['speech', 7], ['physical', 6.4], ['focus', 5.4]]) {
    talk = t.narrate(`n_${setup}`);
    await t.click(`#ways [data-setup=${setup}]`, { wait: 0 });
    await t.run(Math.max(least, talk + 0.3) - 0.6);
  }
  // down the page, and hello in three languages
  talk = t.narrate('n_page');
  await t.scrollTo('.green', 60, 6);
  await t.run(Math.max(0.2, talk - 6 + 0.2));
  for (const code of ['ta', 'bn', 'hi']) {
    await t.click(`#wall [lang|=${code}]`, { wait: 0 });
    await t.heard();
    await t.run(0.2);
  }
  t.quiet();
  await t.scrollTo('#ending', 0, 2.2);
  await t.run(1.2);
  await t.click('#begin-too');
  t.caption('Candidate, typing', 'Arun');
  await t.type('अरुण', 6, '#name');
  await t.run(0.7);
  await t.click('#next');
  const help = t.narrate('n_help');
  await t.run(1);
  await t.click('input[value=speech]', { at: [0.88, 0.6] });
  await t.run(help - 1.95);
  await t.click('#next');
  t.quiet();
  await t.run(0.7);
  await t.click('#next', { wait: 0 });
};

exports.hindi = async (t) => {
  await t.click('#languages input[value="hi-IN"]');
  await t.click('#begin');
  await t.type('अरुण', 6, '#name');
  await t.click('#next');
  await t.click('input[value=speech]');
  await t.click('#next');
  await t.click('#next', { wait: 0 });
  t.filming = true;
  // the greeting and the first sentence of the next line, then straight to the answer
  await t.until(() => document.querySelectorAll('#captions p').length === 2);
  await t.run(FIRST_SENTENCE);
  t.cut();
  await t.yourTurn();
  t.filming = true;
  t.caption('Candidate, typing', 'Data entry work in a hospital.');
  await t.type('अस्पताल में डेटा एंट्री का काम।', 14);
  await t.run(0.4);
  await t.click('#done');
  // a spoken answer with a long pause. Kiran listens without a button.
  await t.yourTurn();
  await t.listening();
  await t.rest(1000, 740);
  await t.say('c_story1');
  t.event('pause', { seconds: 6 });
  await t.run(6);
  await t.say('c_story2');
  await t.run(0.9);
  await t.say('c_phrase');
  await t.until(() => document.querySelector('#mic').getAttribute('aria-pressed') !== 'true');
  await t.run(0.6);
  await t.narrated('n_waited', 0.2);
  await t.click('#done');
  await t.yourTurn();
  // Kiran's follow-up, and the answer to it
  await t.listening();
  await t.run(0.3);
  await t.say('c_detail');
  await t.run(0.9);
  await t.click('#done');
  await t.until(() => document.querySelector('#answer').value.trim() && document.querySelector('#mic').getAttribute('aria-pressed') !== 'true');
  await t.run(1.2);
  await t.click('#done', { wait: 0.8 });
  t.cut();
  // a few questions later: the one written for this job
  await t.yourTurn();
  for (let i = 0; i < 3; i++) {
    await t.click('#skip');
    if (i < 2) await t.yourTurn();
    else await t.cutTo(() => /5/.test(document.querySelector('#step').textContent) && window.demo.playing, 'Kiran, question 5');
  }
  await t.yourTurn();
  await t.run(0.2);
  await t.narrated('n_job', 0.2);
  // stuck: simpler words, and a way to start
  await t.narrated('n_stuck', -0.6);
  await t.click('#help-me', { wait: 0 });
  await t.until(() => !document.querySelector('#hints').hidden);
  await t.look('help', false);
  await t.heard();
  await t.run(0.3);
  await t.click('#ways-to-start button', { at: [0.9, 0.7], wait: 0.3 });
  await t.scrollTo('#hints', 20, 0.6);
  t.caption('Candidate, typing', 'My first step would be … to check the original record.');
  await t.type(' असली रिकॉर्ड देखना।', 14);
  await t.run(0.4);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.yourTurn();
  // the notes: first the whole interview, then one answer
  await t.click('#end');
  await t.until(() => !document.querySelector('#notes').hidden);
  await t.look('notes');
  t.filming = true;
  t.narrate('n_notes');
  await t.rest();
  await t.scrollTo('.note.overall', 24, 1.2);
  await t.run(3.4);
  t.event('overall');
  await t.run(6);
  await t.scrollTo('.note.next', 24, 1.2);
  t.event('note');
  await t.run(5.5);
  t.narrate('n_again');
  await t.run(3.6);
  await t.click('.note.next button', { wait: 0.1 });
  await t.yourTurn();
  t.caption('Candidate, typing', 'First I would check the original record, tell my senior, and correct it. Then I would check ten records again every week, so that it does not happen again.');
  await t.type('पहले मैं असली रिकॉर्ड देखूँगा, और सीनियर को बताकर उसे ठीक करूँगा। फिर हर हफ़्ते दस रिकॉर्ड दोबारा जाँचूँगा, ताकि यह गलती फिर न हो।', 40);
  await t.run(0.6);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.until(() => !document.querySelector('#notes').hidden);
  await t.look('again');
  t.filming = true;
  await t.rest();
  await t.scrollTo('#notes-list article:last-of-type .again', 300, 0.8);
  t.event('again');
  await t.run(6);
  t.narrate('n_english');
  await t.scrollTo('#notes-list article:last-of-type .say', 420, 0.8);
  await t.run(4);
  await t.click('#notes-list article:last-of-type .say', { wait: 0 });
  await t.heard();
  await t.look('english');
  t.narrate('n_keep');
  await t.scrollTo('#keep', 500, 1);
  await t.click('#keep', { wait: 2.6 });
};

const ADVERT = `Data entry operator for a small clinic.
You will type patient forms into Excel, check each entry for mistakes, and keep the records in order.
You need basic Excel and careful work. Full time, Monday to Saturday, 10 am to 6 pm.`;

exports.advert = async (t) => {
  await t.click('#begin');
  await t.type('Asha', 6, '#name');
  await t.click('#next');
  await t.click('#next');
  await t.click('#next', { wait: 0 });
  await t.begun(2);
  t.filming = true;
  await t.run(0.3);
  const talk = t.narrate('n_advert');
  await t.run(1);
  await t.type(ADVERT, 1e5);
  await t.look('advert', false);
  await t.run(talk - 0.4);
  await t.click('#done');
  await t.yourTurn();
  await t.run(0.2);
  const also = t.narrate('n_also');
  await t.run(0.8);
  await t.choose('#also-in', SECOND);
  await t.until(() => document.querySelector('#also-text').textContent);
  await t.look('also', false);
  await t.run(Math.max(2.5, also - 1.5));
  t.cut();
  await t.click('#skip');
  await t.yourTurn();
  await t.click('#skip');
  await t.yourTurn();
  await t.asLongAsReal(); // Kiran writes the question from the job description in the background
  await t.click('#skip');
  await t.page.evaluate(() => scrollTo(0, 0));
  await t.cutTo(() => /4/.test(document.querySelector('#step').textContent) && window.demo.playing, 'Kiran, question 4');
  await t.listening();
  await t.look('skill', false);
  await t.run(1.4);
  await t.say('e_skill');
  await t.run(0.8);
  await t.say('e_phrase');
  await t.run(1.2);
};

exports.ways = async (t) => {
  await t.scrollTo('#try', -50);
  await t.look('ways', false);
  t.filming = true;
  await t.run(0.2);
  t.narrate('n_deaf');
  await t.run(1);
  await t.click('#ways [data-setup=deaf]', { wait: 1.6 });
  await t.click('#try-start');
  await t.run(0.6);
  await t.click('#next');
  await t.run(0.8);
  await t.look('deaf-setup', false);
  await t.click('#next');
  await t.click('input[value=hard]', { at: [0.88, 0.6] });
  await t.run(0.4);
  await t.click('#next', { wait: 0 });
};

exports.deaf = async (t) => {
  await t.scrollTo('#try', -50);
  await t.click('#ways [data-setup=deaf]');
  await t.click('#try-start');
  await t.click('#next');
  await t.click('#next');
  await t.click('input[value=hard]');
  await t.click('#next', { wait: 0 });
  await t.begun(3);
  await t.look('deaf-room', false);
  t.filming = true;
  await t.run(0.4);
  t.narrate('n_support');
  await t.run(4.4);
  t.quiet();
  await t.type('I am deaf. I read captions, and I work best when instructions are written down.', 26);
  await t.run(0.4);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.yourTurn();
  while (!(await t.page.evaluate(() => document.querySelector('#captions').textContent.includes('anything you need from us')))) {
    await t.click('#skip');
    await t.yourTurn();
  }
  t.filming = true;
  await t.run(1.6);
  await t.type('Please message me instead of calling, and give me instructions in writing. For big meetings, I need a sign language interpreter.', 30);
  await t.run(0.4);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.until(() => !document.querySelector('#notes').hidden || document.querySelector('#done').ariaDisabled !== 'true');
  if (await t.page.evaluate(() => document.querySelector('#notes').hidden)) await t.click('#end');
  await t.until(() => !document.querySelector('#notes').hidden);
  await t.look('deaf-notes');
  t.filming = true;
  await t.rest();
  const talk = t.narrate('n_message');
  await t.scrollTo('.request', 24, 1.6);
  await t.run(talk + 1.2);
  t.quiet();
  await t.run(1.5);
};

exports.signed = async (t) => {
  await t.scrollTo('#try', -50);
  await t.click('#ways [data-setup=deaf]');
  await t.click('#try-start');
  await t.click('#next');
  await t.click('#next');
  t.filming = true;
  await t.run(0.3);
  t.narrate('n_sign');
  await t.run(0.9);
  await t.click('input[value=signed]', { at: [0.88, 0.6] });
  await t.run(0.6);
  await t.click('#next', { wait: 0 });
  await t.yourTurn(); // Kiran first asks about the job, in writing
  await t.run(0.8);
  const jobAsked = await t.page.evaluate(() => document.querySelector('#signed-words').textContent);
  await t.type('Data entry work', 14);
  await t.run(0.4);
  await t.click('#done', { wait: 0 });
  const signs = (before) => t.until((b) => ![b, ''].includes(document.querySelector('#signed-words').textContent), 3600, before);
  const words = () => t.page.evaluate(() => document.querySelector('#signed-words').textContent);
  await signs(jobAsked);
  const first = await words();
  t.quiet(); // the app writes the words under Kiran itself
  await t.yourTurn();
  await t.run(1.2);
  t.cut();
  await t.click('#skip');
  await t.yourTurn();
  const second = await words();
  await t.click('#skip');
  await signs(second); // the third question, from the moment Kiran signs it
  t.filming = true;
  await t.yourTurn();
  await t.run(1.6);
};
