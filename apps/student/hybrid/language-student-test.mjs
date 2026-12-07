import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = 'http://127.0.0.1:8772';
const fixture = JSON.parse((await readFile(process.env.LABNA_LANGUAGE_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
const headers = { Origin: baseURL, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({
  channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const session = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers, data: { username: fixture.username, role: 'student', password: fixture.student_password },
  });
  assert.equal(session.status(), 200);
  const page = await context.newPage();
  page.setDefaultTimeout(60000);
  await page.goto('/');
  const app = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  const press = async element => {
    await element.waitFor();
    await element.evaluate(node => node.click());
  };
  await press(app.getByRole('button', { name: /عالم سر الكلام/ }));
  const nodes = app.locator('.map .steps button');
  await nodes.first().waitFor();
  assert.equal(await nodes.count(), 5);
  assert.deepEqual(await app.locator('.map .steps strong').allTextContents(),
    ['كيف أقرأ كلامك؟', 'كيف تعلمت الكلام؟', 'كيف أعرف وش تقصد؟', 'كيف أرد عليك؟', 'الحين عرفت سري!']);
  for (let i = 1; i < 5; i++) assert(await nodes.nth(i).isDisabled());
  await press(nodes.first());
  const lesson = app.locator('.language-lesson');
  const button = name => lesson.getByRole('button', { name, exact: true });
  const heading = name => lesson.getByRole('heading', { name, exact: true });
  const next = () => press(button('التالي'));
  await lesson.locator('.companion-message').waitFor();
  if (await button('ابدأ جولة جديدة').count()) await press(button('ابدأ جولة جديدة'));
  if (await heading('حتى الكلمات لها أجزاء!').count()) {
    await press(button('السابق'));
    await heading('اكتشف أجزاء الجملة').waitFor();
  }
  if (await heading('اكتشف أجزاء الجملة').count()) await press(button('السابق'));
  await heading('خلنا نتكلم!').waitFor();
  await lesson.locator('.companion-message iframe').waitFor({ state: 'attached' });
  const sentence = lesson.locator('.language-tiles button').first();
  const text = await sentence.innerText();
  await press(sentence);
  await lesson.locator('[aria-pressed=true]').waitFor();
  await next();
  await heading('اكتشف أجزاء الجملة').waitFor();
  await press(button('قسّم الجملة'));
  await lesson.locator('ol.language-tiles li').first().waitFor();
  assert.equal(await lesson.locator('ol.language-tiles li').count(), text.trim().split(/\s+/).length);
  await next();
  await heading('حتى الكلمات لها أجزاء!').waitFor();
  assert.doesNotMatch(await lesson.locator('.companion-message p').textContent(), /نموذج اللغة/);
  await press(button('اعرض الأجزاء'));
  await lesson.locator('details').waitFor();
  assert.match(await lesson.locator('details bdi[dir=ltr]').textContent(), /\d/);
  await press(button('رجوع إلى العالم'));
  await press(nodes.first());
  await heading('حتى الكلمات لها أجزاء!').waitFor();
  await lesson.locator('details').waitFor();
  await next();
  await heading('رتّب الكلمات').waitFor();
  const tiles = lesson.locator('div.language-tiles button');
  for (const arrangement of [[0, 1, 2], [2, 1, 0]]) {
    for (const index of arrangement) await press(tiles.nth(index));
    await press(button('تحقّق من الترتيب'));
    await lesson.locator('ol.language-tiles li').first().waitFor({ state: 'detached' });
  }
  await next();
  await heading('افتح المهارة').waitFor();
  for (let index = 1; index <= 3; index++) {
    await lesson.getByText(index + ' / 3', { exact: true }).waitFor();
    await press(lesson.getByRole('radio').first());
    await press(button('أرسل إجابتي'));
  }
  await heading('خلصت التجربة!').waitFor();
  for (const size of [{ width: 390, height: 844 }, { width: 1280, height: 800 }]) {
    await page.setViewportSize(size);
    assert(await lesson.evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  }
  console.log('PASS: signed-in LL-01 stages, actual tokens, resume, both orders, three questions and responsive bounds');
} finally {
  await browser.close();
}
