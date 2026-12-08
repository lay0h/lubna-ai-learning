import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = process.env.LABNA_LL05_TEST_ORIGIN ?? 'http://127.0.0.1:8775';
if (!process.env.LABNA_LANGUAGE_FIXTURE) throw new Error('Set LABNA_LANGUAGE_FIXTURE to the ignored synthetic fixture.');
const fixture = JSON.parse((await readFile(process.env.LABNA_LANGUAGE_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const signIn = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers: { Origin: baseURL, 'X-Lubna-Session': 'cookie' },
    data: { username: fixture.username, role: 'student', password: fixture.student_password },
  });
  assert.equal(signIn.status(), 200);
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  const tap = locator => locator.evaluate(node => node.click());

  async function openLanguageMap() {
    await page.goto('/');
    await page.waitForSelector('iframe');
    const app = page.frameLocator('iframe').first();
    await tap(app.locator('.world-button').nth(2));
    await app.locator('.map .steps button').nth(4).waitFor();
    return app;
  }

  let app = await openLanguageMap();
  const nodes = app.locator('.map .steps button');
  assert.equal(await nodes.count(), 5);
  const titles = await nodes.allTextContents();
  assert(titles[0].includes('كيف أقرأ كلامك؟'));
  assert(titles[1].includes('كيف تعلمت الكلام؟'));
  assert(titles[2].includes('كيف أعرف وش تقصد؟'));
  assert(titles[3].includes('كيف أرد عليك؟'));
  assert(titles[4].includes('الحين عرفت سري!'));
  assert.equal(await nodes.nth(4).isDisabled(), false, 'LL-05 should be available after LL-04 completion.');

  const mapPicker = app.locator('.language-journey-entry');
  if (await mapPicker.count() && await mapPicker.locator('.language-entry-questions button').count()) {
    await tap(mapPicker.locator('.language-entry-questions button').first());
  }
  await tap(nodes.nth(4));
  let final = app.locator('.language-final');
  await final.waitFor();
  const introAvatar = final.locator('[data-scene="final-intro"] .companion-message-avatar iframe');
  if (await introAvatar.count()) await introAvatar.waitFor({ state: 'attached' });

  const pendingStarter = final.locator('.final-panel .language-entry-questions button');
  if (await pendingStarter.count()) await tap(pendingStarter.first());
  const begin = final.getByRole('button', { name: 'ابدأ التحديات', exact: true });
  if (await begin.count()) await tap(begin);

  const activeQuestion = final.locator('.final-question');
  await activeQuestion.waitFor();
  assert.equal(await final.locator('.final-question .companion-message-avatar iframe').count(), 1);
  assert.equal(await final.locator('.final-feedback, .final-correctness, [data-answer-key]').count(), 0);
  const firstQuestionText = (await activeQuestion.innerText()).trim();
  await tap(final.locator('.final-option').first());
  assert.equal(await final.getByRole('radio').first().isChecked(), true);
  await tap(final.getByRole('button', { name: 'أؤكد إجابتي', exact: true }));
  await activeQuestion.waitFor();
  assert.equal(await final.locator('.final-feedback, .final-correctness, [data-answer-key]').count(), 0);

  // An interrupted run resumes at the next server-assigned question.
  await page.reload();
  app = await openLanguageMap();
  await tap(app.locator('.map .steps button').nth(4));
  final = app.locator('.language-final');
  await final.locator('.final-question').waitFor();
  assert.notEqual((await final.locator('.final-question').innerText()).trim(), firstQuestionText);
  assert.equal(await final.locator('.final-question .companion-message-avatar iframe').count(), 1);

  for (const width of [390, 820, 1280]) {
    await page.setViewportSize({ width, height: 1180 });
    assert(await final.evaluate(node => node.scrollWidth <= node.clientWidth + 1), `LL-05 overflows at ${width}px.`);
  }
  await page.setViewportSize({ width: 820, height: 1180 });

  for (let number = 2; number <= 4; number++) {
    await final.locator('.final-question').waitFor();
    assert.equal(await final.locator('.final-question .companion-message-avatar iframe').count(), 1);
    await tap(final.locator('.final-option').first());
    assert.equal(await final.getByRole('radio').first().isChecked(), true);
    await tap(final.getByRole('button', { name: 'أؤكد إجابتي', exact: true }));
  }
  await final.locator('.final-complete').waitFor();
  assert(await final.locator('.final-complete .companion-message-avatar iframe').count());
  assert.equal(await final.locator('.final-authored-answer p').count(), 1);
  assert((await final.locator('.final-authored-answer p').innerText()).trim().length > 10);
  assert((await final.locator('.final-celebration').innerText()).includes('مستكشف اللغة'));
  assert((await final.locator('.final-celebration').innerText()).includes('مو نتيجة إتقان'));

  const saved = await context.request.post('/v1/schools/synthetic/learning/language/v1/ll-transfer', {
    headers: { Origin: baseURL }, data: { command: 'resume' },
  });
  assert.equal(saved.status(), 200);
  const state = await saved.json();
  assert.equal(state.complete, true);
  assert.equal(state.mastery, null);
  assert.equal(state.index, 2);

  await tap(final.getByRole('button', { name: 'إلى عالم المحقق الذكي', exact: true }));
  await app.locator('.map .steps').waitFor();
  assert.equal(await app.locator('.map .steps button').count(), 5);
  console.log('PASS: signed-in LL-05 flow, all five titles, server-held starter, four independent questions, reload/resume, customized companion, responsive widths, completion without mastery, and AI Detective map transition.');
} finally {
  await browser.close();
}
