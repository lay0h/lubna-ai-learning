import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = 'http://127.0.0.1:8773';
const { username, student_password: password } = JSON.parse(
  (await readFile(process.env.LABNA_LANGUAGE_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''),
);
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const session = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers: { Origin: baseURL, 'X-Lubna-Session': 'cookie' }, data: { username, role: 'student', password },
  });
  assert.equal(session.status(), 200);
  const page = await context.newPage();
  page.setDefaultTimeout(120000);
  await page.goto('/');
  const app = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  const click = async locator => { await locator.waitFor(); await locator.evaluate(node => node.click()); };
  await click(app.getByRole('button', { name: /عالم سر الكلام/ }));
  const nodes = app.locator('.steps button');
  await nodes.nth(1).waitFor();
  assert.equal(await nodes.count(), 5);
  assert(await nodes.nth(2).isDisabled());
  await click(nodes.nth(1));
  const lesson = app.locator('.language-library');
  const button = name => lesson.getByRole('button', { name, exact: true });
  const heading = name => lesson.getByRole('heading', { name, exact: true });
  const next = () => click(button('التالي'));
  await lesson.locator('.companion-message').waitFor();
  if (await heading('كلمات تجي مع بعض').count()) {
    await click(button('السابق'));
    await heading('الكلمات المتكررة').waitFor();
  }
  if (await heading('الكلمات المتكررة').count()) await click(button('السابق'));
  await heading('مكتبة لَبِنة').waitFor();
  await lesson.locator('.companion-message iframe').waitFor({ state: 'attached' });
  const coverImages = lesson.locator('.library-shelf img');
  assert.equal(await coverImages.count(), 10);
  await coverImages.evaluateAll(images => Promise.all(images.map(image => image.decode())));
  for (const width of [390, 820, 1280]) {
    await page.setViewportSize({ width, height: 1180 });
    assert(await lesson.locator('.library-shelf').evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  }
  await page.setViewportSize({ width: 820, height: 1180 });
  await click(lesson.locator('.library-shelf button').last());
  await lesson.locator('.library-reader').waitFor();
  await click(button('رحلة بين النجوم'));
  await lesson.locator('.library-reader h3').filter({ hasText: 'رحلة بين النجوم' }).waitFor();
  assert.equal(await lesson.locator('.library-reader li').count(), 20);
  await next();
  await heading('الكلمات المتكررة').waitFor();
  await click(lesson.locator('.language-tiles button').first());
  await lesson.locator('.library-sentences li').first().waitFor({ state: 'attached' });
  await next();
  await heading('كلمات تجي مع بعض').waitFor();
  await click(lesson.locator('.language-tiles button').first());
  await click(lesson.getByRole('button', { name: /·/ }).first());
  await lesson.locator('.library-sentences li').first().waitFor({ state: 'attached' });
  await next();
  await heading('غيّر الكتاب').waitFor();
  await click(button('أتوقع تتغيّر'));
  await click(button('جرّب مثال «نجم»'));
  await lesson.locator('.library-comparison article').last().waitFor();
  assert.equal(await lesson.locator('.library-comparison article').count(), 2);
  await click(button('رجوع إلى العالم'));
  await click(nodes.nth(1));
  await heading('غيّر الكتاب').waitFor();
  assert.equal(await lesson.locator('.library-comparison article').count(), 2);
  await next();
  for (let index = 1; index <= 4; index++) {
    await lesson.getByText(index + ' / 4', { exact: true }).waitFor();
    await click(lesson.getByRole('radio').first());
    await click(button('أرسل إجابتي'));
  }
  await heading('خلصت التجربة!').waitFor();
  console.log('PASS: ten covers, two books, real frequency and relationship evidence, comparison resume, and four independent questions');
} finally {
  await browser.close();
}
