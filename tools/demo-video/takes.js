// What happens in each part of the film. The answers are made up.
const FIRST_SENTENCE = 3.5; // seconds, in Kiran's second line

exports.hindi = async (t) => {
  t.filming = true;
  await t.run(0.4);
  await t.narrated('n_open', 0.3);
  const talk = t.narrate('n_language');
  await t.run(1.2);
  await t.click('input[value="hi-IN"]', { at: [0.88, 0.6] });
  await t.run(Math.max(0, talk - 1.2 - 0.95 + 0.3));
  await t.click('#next');
  t.quiet();
  await t.click('#next'); // no name
  const help = t.narrate('n_help');
  await t.run(1);
  await t.click('input[value=speech]', { at: [0.88, 0.6] });
  await t.run(help - 1.95);
  await t.click('#next');
  t.quiet();
  await t.run(0.4);
  await t.click('#next');
  // the greeting and the first sentence of the next line, then straight to the answer
  await t.until(() => document.querySelectorAll('#captions p').length === 2);
  await t.run(FIRST_SENTENCE);
  t.cut();
  await t.yourTurn();
  t.filming = true;
  // the job, typed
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
  await t.until(() => document.querySelector('#status').textContent.includes('क्या आपने') || !document.querySelector('#mic').getAttribute('aria-pressed').includes('true'));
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
  await t.until(() => document.querySelector('#answer').value.trim() && !document.querySelector('#meter').classList.contains('on'));
  await t.run(1.2);
  await t.click('#done', { wait: 0.8 });
  t.cut();
  // a few questions later: the one written for this job
  await t.yourTurn();
  for (let i = 0; i < 3; i++) {
    await t.click('#skip');
    if (i < 2) await t.yourTurn();
    else await t.cutTo(() => /5/.test(document.querySelector('#step').textContent) && document.querySelectorAll('#captions p').length === 3, 'Kiran, question 5');
  }
  await t.yourTurn();
  await t.run(0.2);
  await t.narrated('n_job', 0.2);
  // the notes
  await t.click('#end', { wait: 0.2 });
  await t.until(() => !document.querySelector('#notes').hidden);
  t.narrate('n_notes');
  await t.rest();
  await t.run(0.5);
  await t.scrollTo('#notes-list article', 24, 1.4);
  await t.run(3.4);
  t.event('note');
  await t.run(5);
  await t.scrollTo('#notes-list article > .said > .buttons', 560);
  t.narrate('n_again');
  await t.run(3.6);
  await t.click('#notes-list article > .said > .buttons button:last-child', { wait: 0.1 });
  await t.yourTurn();
  t.caption('Candidate, typing', 'I have a B.Com. I kept the accounts of a medical store for two years, and put 3,000 old bills into Excel. I am good at spotting mistakes.');
  await t.type('मैंने बी.कॉम किया है। दो साल एक मेडिकल स्टोर का हिसाब रखा, और 3,000 पुराने बिल एक्सेल में डाले। मैं गलतियाँ जल्दी पकड़ लेता हूँ।', 40);
  await t.run(0.6);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.until(() => !document.querySelector('#notes').hidden);
  t.filming = true;
  t.event('again');
  await t.rest();
  await t.scrollTo('#notes-list .again', 200, 0.8);
  await t.run(6);
};

exports.deaf = async (t) => {
  await t.click('#next');
  await t.click('#next');
  t.filming = true;
  await t.run(0.3);
  t.narrate('n_deaf');
  await t.run(0.8);
  await t.click('input[value=deaf]', { at: [0.88, 0.6] });
  await t.run(0.8);
  await t.click('#next');
  await t.click('input[value=hard]', { at: [0.88, 0.6] });
  await t.run(0.4);
  await t.click('#next');
  await t.yourTurn();
  t.narrate('n_support');
  await t.run(4.4);
  t.quiet();
  await t.type('I am deaf. I read captions, and I work best when instructions are written down.', 26);
  await t.run(0.4);
  await t.click('#done', { wait: 0.6 });
  t.cut();
  await t.yourTurn();
  while (!(await t.page.evaluate(() => document.querySelector('#captions').textContent.includes('What support or help')))) {
    await t.click('#skip');
    await t.yourTurn();
  }
  t.filming = true;
  await t.run(1.6);
  await t.type('Please message me instead of calling, and give me instructions in writing. For big meetings, I need a sign language interpreter.', 30);
  await t.run(0.4);
  await t.click('#done', { wait: 0 });
  await t.until(() => !document.querySelector('#notes').hidden);
  await t.run(0.6);
  await t.rest();
  const talk = t.narrate('n_message');
  await t.scrollTo('.request', 24, 1.6);
  await t.run(talk + 1.2);
  t.quiet();
  await t.run(1.5);
};
