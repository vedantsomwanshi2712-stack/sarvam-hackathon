// Kiran's side of the pause test: the real app, in English, with no special setup.
exports.kiran = async (t) => {
  for (let i = 0; i < 4; i++) await t.click('#next');
  await t.yourTurn();
  await t.type('Data entry');
  await t.click('#done');
  await t.cutTo(() => /Tell me about yourself/.test(document.querySelector('#captions').lastElementChild?.textContent));
  await t.yourTurn();
  await t.click('#mic', { wait: 0.4 });
  t.event('answer');
  await t.say('answer');
  await t.run(0.7);
  await t.say('done');
  await t.until(() => document.querySelector('#answer').value === '' && document.querySelector('#status').textContent.includes('talking'));
  await t.yourTurn();
  await t.run(1);
};
