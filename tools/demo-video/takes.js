const FIRST_SENTENCE = 3.5; // seconds, in Kiran's second line

// What happens in each part of the film, in this order. The answers are made up.
// The home page and the setup are takes of their own, so they can be filmed again without the interviews.
exports.start = async (t) => {
  await t.run(1);
  t.filming = true;
  await t.run(0.4);
  await t.narrated('n_open', 0.1);
  // one question, set up for different people. The examples play without sound here.
  const changes = t.narrate('n_try');
  await t.scrollTo('#try', -84, 1.2);
  await t.click('#ways [data-setup=deaf]', { wait: 0 });
  await t.run(5.2);
  await t.click('#ways [data-setup=physical]', { wait: 0 });
  await t.run(Math.max(6, changes - 7.6));
  await t.scrollTo('body', 0, 1);
  const talk = t.narrate('n_language');
  await t.run(1);
  await t.click('#languages input[value="hi-IN"]', { at: [0.8, 0.8] });
  await t.run(Math.max(0, talk - 1.95 + 0.1));
  await t.click('#hello', { wait: 0 });
  await t.until(() => window.demo.playing);
  await t.until(() => !window.demo.playing);
  await t.run(0.3);
  await t.click('#begin');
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
  await t.run(0.5);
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
  await t.yourTurn();
  // a spoken answer with a long pause
  await t.click('#mic');
  await t.run(0.3);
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
  await t.click('#mic');
  await t.run(0.2);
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
  t.caption('Candidate, typing', 'First I would check the original record. Then I would tell my senior, and correct it.');
  await t.type('पहले मैं असली रिकॉर्ड देखूँगा। फिर अपने सीनियर को बताकर उसे ठीक करूँगा।', 24);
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
};

exports.ways = async (t) => {
  await t.scrollTo('#try', -84);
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
  await t.scrollTo('#try', 0);
  await t.click('#ways [data-setup=deaf]');
  await t.click('#try-start');
  await t.click('#next');
  await t.click('#next');
  await t.click('input[value=hard]');
  await t.click('#next', { wait: 0 });
  await t.yourTurn();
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
  while (!(await t.page.evaluate(() => document.querySelector('#captions').textContent.includes('hat support or help')))) {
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
