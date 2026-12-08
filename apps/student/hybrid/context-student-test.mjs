import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = 'http://127.0.0.1:8774';
const { username, student_password: password } = JSON.parse(
  (await readFile(process.env.LABNA_LANGUAGE_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''),
);
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const signed = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers: { Origin: baseURL, 'X-Lubna-Session': 'cookie' }, data: { username, role: 'student', password },
  });
  assert.equal(signed.status(), 200);
  const page = await context.newPage();
  page.setDefaultTimeout(120000);
  await page.goto('/');
  const app = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  const click = async locator => { await locator.waitFor(); await locator.evaluate(node => node.click()); };
  await click(app.getByRole('button', { name: /عالم سر الكلام/ }));
  const nodes = app.locator('.map .steps button');
  await nodes.nth(2).waitFor();
  assert.equal(await nodes.count(), 5);
  assert(await nodes.nth(3).isDisabled());
  assert(await nodes.nth(4).isDisabled());
  await click(nodes.nth(2));
  const lesson = app.locator('.language-context');
  const button = name => lesson.getByRole('button', { name, exact: true });
  const heading = name => lesson.getByRole('heading', { name, exact: true });
  const next = () => click(button('التالي'));
  await heading('كلمة ومعنيين').waitFor();
  await lesson.locator('.companion-message iframe').waitFor({ state: 'attached' });
  await lesson.locator('.context-book img').evaluateAll(images => Promise.all(images.map(image => image.decode())));
  for (const width of [390, 820, 1280]) {
    await page.setViewportSize({ width, height: 1180 });
    assert(await lesson.locator('.context-pair').evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  }
  await page.setViewportSize({ width: 820, height: 1180 });
  const inspect = button('وش معنى «نجم» هنا؟');
  await click(inspect.first());
  await lesson.getByText('جرم في السماء', { exact: true }).waitFor({ state: 'attached' });
  await click(inspect.last());
  await lesson.getByText('لاعب مميز', { exact: true }).waitFor({ state: 'attached' });
  await next();
  await heading('لقّط الدليل').waitFor();
  await lesson.locator('.context-select select').selectOption('ll03-eye');
  await button('الرؤية').waitFor();
  await click(button('الجملة 2'));
  await click(button('عطني تلميح'));
  await lesson.getByText(/دور على كلمة/).waitFor();
  await click(button('تدفق الماء'));
  await lesson.getByText(/هذي الكلمات تساعدنا/).waitFor();
  await next();
  await heading('غيّر الكلام').waitFor();
  await click(button('أتوقع يتغيّر'));
  await click(button('بدّل الجملة'));
  await lesson.locator('.context-pair article').last().waitFor();
  await click(button('رجوع إلى العالم'));
  await click(nodes.nth(2));
  await heading('غيّر الكلام').waitFor();
  assert.equal(await lesson.locator('.context-pair article').count(), 2);
  await next();
  await heading('وش تقصد؟').waitFor();
  await click(button('أسأل وش يقصد'));
  await lesson.locator('.context-pair article').last().waitFor();
  await next();
  for (let i = 1; i <= 4; i++) {
    await lesson.getByText(i + ' / 4', { exact: true }).waitFor();
    await click(lesson.getByRole('radio').first());
    await click(button('أرسل إجابتي'));
  }
  await heading('خلصت التجربة!').waitFor();
  await click(button('رجوع إلى العالم'));
  assert.equal(await nodes.nth(3).isDisabled(), false);
  assert.equal(await nodes.nth(4).isDisabled(), true);
  console.log('PASS: LL-03 and LL-04 progression, covers, meanings, clue, hint, context switch/resume, clarification, and four questions');
} finally {
  await browser.close();
}
