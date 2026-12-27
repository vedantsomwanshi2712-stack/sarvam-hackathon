// Goes through a short practice in a real browser and checks every screen with axe-core (WCAG 2.0 to 2.2, A and AA).
// Start the app first, then:  npm install --no-save playwright axe-core && npx playwright install chromium && node tests/check_screens.js
const { chromium } = require('playwright');
const axe = require('axe-core').source;

const SITE = process.argv[2] ?? 'http://localhost:8000';
const ANSWERS = ['I am Asha. I finished my BA and I like helping people.', 'I kept the accounts for a shop.', 'I am good with numbers.', 'I found a mistake in a bill.'];
const RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'];

(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  let problems = 0;
  const check = async (screen) => {
    await page.waitForTimeout(1200); // let the screen settle
    await page.evaluate(axe);
    const { passes, violations, incomplete } = await page.evaluate((values) => axe.run(document, { runOnly: values }), RULES);
    problems += violations.length;
    console.log(`${screen}: ${passes.length} rules passed, ${violations.length} failed, ${incomplete.length} for a person to look at`);
    for (const v of violations) console.log('  ', v.id, v.impact, v.nodes.map((n) => n.target).join(', '));
    for (const v of incomplete) console.log('   look at:', v.id, v.nodes.length, 'places');
  };
  const next = () => page.click('#next');

  await page.goto(SITE);
  await page.waitForTimeout(3000);
  await check('home');
  await page.click('#begin');
  await check('name');
  await next();
  await check('what helps');
  await page.click('#setups label:nth-child(2)'); // deaf or hard of hearing: typed answers, no sound
  await next();
  await check('what to practise');
  await page.check('input[name=practice][value=short]', { force: true });
  await next();
  await page.waitForSelector('#interview:not([hidden])');
  await check('interview');
  for (const [i, answer] of ANSWERS.entries()) {
    // the next turn has started, or the notes are open
    await page.waitForFunction(() => !document.querySelector('#notes').hidden || document.querySelector('#done').ariaDisabled === 'false', null, { timeout: 60000 });
    if (await page.isVisible('#notes')) break;
    if (i === 1) { await page.click('#help-me'); await page.waitForSelector('#hints:not([hidden])'); await check('help me answer'); }
    await page.fill('#answer', answer);
    await page.click('#done');
    await page.waitForTimeout(300);
  }
  await page.waitForSelector('#notes:not([hidden])', { timeout: 60000 });
  await check('notes');
  await browser.close();
  process.exit(problems ? 1 : 0);
})();
