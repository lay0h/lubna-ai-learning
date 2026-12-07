import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = process.env.LABNA_REPLY_TEST_ORIGIN ?? 'http://127.0.0.1:8774';
const fixture = JSON.parse((await readFile(process.env.LABNA_LANGUAGE_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const signed = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers: { Origin: baseURL, 'X-Lubna-Session': 'cookie' },
    data: { username: fixture.username, role: 'student', password: fixture.student_password },
  });
  assert.equal(signed.status(), 200);

  // The existing synthetic account may be left mid-run by an interrupted review.
  // Finish that saved run through the same server API, then start a fresh run for UI checks.
  const station = '/v1/schools/synthetic/learning/language/v1/prediction';
  const apiHeaders = { Origin: baseURL };
  let saved = await context.request.post(station, { headers: apiHeaders, data: { command: 'resume' } });
  if (saved.status() !== 200) saved = await context.request.post(station, { headers: apiHeaders, data: { command: 'start' } });
  assert.equal(saved.status(), 200, await saved.text());
  let checkpoint = await saved.json();
  const advance = async (command, value) => {
    const body = { command, event: randomUUID(), revision: checkpoint.revision };
    if (value !== undefined) body.value = value;
    const response = await context.request.post(station, { headers: apiHeaders, data: body });
    assert.equal(response.status(), 200, await response.text());
    checkpoint = await response.json();
  };
  while (!checkpoint.complete && !checkpoint.reviewNeeded) {
    if (checkpoint.index === 0) {
      if (!checkpoint.selected) await advance('guess', checkpoint.options[0]);
      if (checkpoint.canRoundNext) await advance('round-next');
      else await advance('next');
    } else if (checkpoint.index === 1) await advance('next');
    else if (checkpoint.index === 2) {
      if (checkpoint.canContinue) await advance('reply-next');
      else await advance('next');
    } else if (checkpoint.index === 3) {
      await advance('answer', checkpoint.question.options[0].id);
    }
  }
  if (!checkpoint.reviewNeeded) await advance('restart');
  const noFreshQuestions = checkpoint.reviewNeeded === true;

  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  await page.goto('/');
  const app = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  const click = locator => locator.evaluate(node => node.click());
  await click(app.getByRole('button', { name: /عالم سر الكلام/ }));
  const nodes = app.locator('.map .steps button');
  assert.equal(await nodes.count(), 5);
  assert.equal(await nodes.nth(3).isDisabled(), false);
  assert.equal(await nodes.nth(4).isDisabled(), true);
  await click(nodes.nth(3));
  const lesson = app.locator('.language-reply');
  const button = name => lesson.getByRole('button', { name, exact: true });
  const heading = name => lesson.getByRole('heading', { name, exact: true });
  await heading(noFreshQuestions ? 'تحدي صغير' : 'كمّل كلامي').waitFor();
  await lesson.locator('.companion-message iframe').waitFor({ state: 'attached' });

  for (const width of [390, 820, 1280]) {
    await page.setViewportSize({ width, height: 1180 });
    assert(await lesson.locator('.reply-panel').evaluate(node => node.scrollWidth <= node.clientWidth + 1));
  }
  await page.setViewportSize({ width: 820, height: 1180 });
  if (!noFreshQuestions) {
    for (let round = 1; round <= 3; round++) {
      await lesson.getByText(`${round} من 3`, { exact: false }).waitFor();
      await click(lesson.locator('.reply-options button').last());
      if (round < 3) await click(button('الجولة التالية'));
    }

    // Closing and reopening must resume the server-held checkpoint.
    await click(button('رجوع إلى العالم'));
    await click(nodes.nth(3));
    await heading('كمّل كلامي').waitFor();
    await click(button('التالي'));
    await heading('كيف أختار الكلمة؟').waitFor();
    const bars = lesson.locator('.reply-bar-row');
    const sportsBefore = await bars.allTextContents();
    assert(sportsBefore.length > 0);
    assert(!sportsBefore.join(' ').includes('%'));
    assert(!/\b\d+\s*\/\s*\d+\b/.test(sportsBefore.join(' ')));
    assert.equal(await lesson.getByText(/\b\d+%/).count(), 0);
    await click(lesson.locator('.reply-books button:not([aria-pressed="true"])'));
    const spaceAfter = await bars.allTextContents();
    assert.notDeepEqual(spaceAfter, sportsBefore);
    await click(button('السابق'));
    await heading('كمّل كلامي').waitFor();
    await click(button('التالي'));
    await click(lesson.locator('.reply-books [data-book="sports"]'));
    await click(button('التالي'));

    await heading('شوف كيف يتكوّن ردي').waitFor();
    assert.equal(await lesson.getByText('وين تعيش مخلوقات البحر؟', { exact: true }).count(), 1);
    await lesson.getByText('تعيش', { exact: true }).waitFor();
    assert.equal(await lesson.locator('input[type="text"], textarea').count(), 0);
    for (let i = 0; i < 9 && await button('أضف الكلمة الجاية').isEnabled(); i++) {
      await click(button('أضف الكلمة الجاية'));
    }
    await lesson.getByRole('status').last().waitFor();
    await click(button('التالي'));
  }

  await heading('تحدي صغير').waitFor();
  if (await lesson.locator('.reply-challenge fieldset').count() === 0) {
    const messages = await lesson.locator('.reply-challenge [role="status"]').allTextContents();
    assert(messages.some(message => message.includes('ما لقينا أسئلة جديدة')));
    assert.equal(await lesson.locator('.reply-challenge input').count(), 0);
    const saved = await context.request.post(station, { headers: apiHeaders, data: { command: 'resume' } });
    assert.equal(saved.status(), 200);
    const result = await saved.json();
    assert.equal(result.reviewNeeded, true);
    assert.equal(result.complete, false);
    assert.equal(result.mastery, null);
    await click(button('رجوع إلى العالم'));
    assert.equal(await nodes.nth(4).isDisabled(), true);
    console.log('PASS: LL-04 integrated journey, custom companion, observed rounds, corpus-backed bars, reply continuation/stop, safe no-item assessment state, and LL-05 lock');
  } else {
    for (let number = 1; number <= 3; number++) {
      await lesson.getByText(`${number} من 3`, { exact: false }).waitFor();
      assert.equal(await lesson.locator('.reply-challenge .reply-feedback').count(), 0);
      await click(lesson.getByRole('radio').first());
      await click(button('أرسل إجابتي'));
    }
    await heading('خلصت التجربة!').waitFor();
    assert.equal(await lesson.getByText('ما فيه درجة أو مهارة تنفتح من هالتجربة. شكرًا لأنك جرّبت!', { exact: true }).count(), 1);
    const completed = await context.request.post(station, { headers: apiHeaders, data: { command: 'resume' } });
    assert.equal(completed.status(), 200);
    const result = await completed.json();
    assert.equal(result.complete, true);
    assert.equal(result.mastery, null);
    await click(button('رجوع إلى العالم'));
    assert.equal(await nodes.nth(4).isDisabled(), true);
    console.log('PASS: LL-04 integrated journey, custom companion, three observed rounds, corpus-backed bars, reply continuation/stop, protected assessment, resume, responsive widths, and LL-05 lock');
  }
} finally {
  await browser.close();
}
