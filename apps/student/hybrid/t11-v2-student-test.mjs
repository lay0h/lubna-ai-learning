import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = process.env.LABNA_T11_TEST_ORIGIN ?? 'http://127.0.0.1:8776';
if (!process.env.LABNA_T11_FIXTURE) throw new Error('Set LABNA_T11_FIXTURE to the ignored synthetic student fixture.');
const fixture = JSON.parse((await readFile(process.env.LABNA_T11_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
const packPath = new URL('../../../curriculum/drafts/t11-world4/LABNA_T11_World4_Pack/content.v2.json', import.meta.url);
const authored = JSON.parse(await readFile(packPath, 'utf8'));
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const label = { supported: 'أصدّق', incorrect: 'أكذّب المعلومة', unsupported: 'أحتاج دليل أكثر' };

try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const signIn = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers: { Origin: baseURL, 'X-Lubna-Session': 'cookie' },
    data: { username: fixture.username, role: 'student', password: fixture.student_password },
  });
  assert.equal(signIn.status(), 200, 'synthetic student sign-in');
  const sessionHeaders = { Origin: baseURL, 'X-Lubna-Session': 'cookie' };
  const profileResponse = await context.request.get('/v1/schools/synthetic/me/student-profile', { headers: sessionHeaders });
  assert.equal(profileResponse.status(), 200);
  const profile = await profileResponse.json();
  if (!profile.onboarding_completed_at) {
    const saved = await context.request.put('/v1/schools/synthetic/me/student-profile/onboarding', {
      headers: { ...sessionHeaders, 'If-Match': `"profile-${profile.version}"` },
      data: {
        avatar: { body: '#ffffff', light: '#d5b9ff', eye: '#a6e1ce', visor: '#252039', accessories: ['flower'], fly: false },
        interests: ['science', 'nature'], preferred_activity: 'hands_on',
      },
    });
    assert.equal(saved.status(), 200, 'synthetic avatar and onboarding setup');
  }
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  const tap = locator => locator.evaluate(node => node.click());
  const loadedImage = locator => locator.evaluate(async image => { await image.decode(); return image.naturalWidth > 0; });

  async function openMap() {
    await page.goto('/');
    await page.waitForSelector('iframe');
    const app = page.frameLocator('iframe').first();
    await app.locator('.world-button').nth(3).waitFor();
    await tap(app.locator('.world-button').nth(3));
    await app.locator('.map .steps button').nth(3).waitFor();
    assert.equal(await app.locator('.map .steps button').count(), 4);
    return app;
  }

  let app = await openMap();
  const nodes = app.locator('.map .steps button');
  assert((await nodes.nth(0).innerText()).includes('مختبر الحقائق'));
  assert((await nodes.nth(1).innerText()).includes('عيون المحقق'));
  assert((await nodes.nth(2).innerText()).includes('لغز الأرقام'));
  assert.equal(await nodes.nth(3).isDisabled(), true, 'the secret stays server-locked before the three stations');
  await tap(nodes.nth(0));
  let lesson = app.locator('.t11-v2');
  await lesson.waitFor();
  assert.equal(await lesson.getAttribute('dir'), 'rtl');
  assert.equal(await lesson.locator('.companion-message-avatar iframe').count(), 1);
  assert.equal((await lesson.innerText()).includes('https://'), false);
  assert.equal((await lesson.innerText()).includes('supported'), false);
  await tap(lesson.getByRole('button', { name: 'بتحقّق بنفسي', exact: true }));
  assert.equal(await loadedImage(lesson.locator('.t11-evidence-image')), true);
  await tap(lesson.getByRole('button', { name: label.supported, exact: true }));
  assert((await lesson.locator('.companion-message').last().innerText()).includes('خلّك محقّقًا'));

  // Reload while a case is in progress and verify the server restores reveal and retry state.
  await page.reload();
  app = await openMap();
  await tap(app.locator('.map .steps button').nth(0));
  lesson = app.locator('.t11-v2');
  await lesson.waitFor();
  assert.equal(await lesson.getByRole('button', { name: 'بتحقّق بنفسي', exact: true }).count(), 0);
  assert((await lesson.innerText()).includes('خلّك محقّقًا'));
  assert.equal(await lesson.locator('.companion-message-avatar iframe').count(), 2);

  await tap(lesson.getByRole('button', { name: label.incorrect, exact: true }));
  await lesson.getByRole('button', { name: 'التحقيق التالي', exact: true }).waitFor();
  await tap(lesson.getByRole('button', { name: 'التحقيق التالي', exact: true }));
  await tap(lesson.getByRole('button', { name: 'رجوع إلى العالم', exact: true }));

  async function serverCommand(stage, state, command, value) {
    const url = `/v1/schools/synthetic/learning/detective/v2/stations/${stage}`;
    const response = await context.request.post(url, {
      headers: sessionHeaders,
      data: { command, revision: state.revision, event: crypto.randomUUID(), ...(value ? { value } : {}) },
    });
    assert.equal(response.status(), 200, `${stage}/${command}: ${await response.text()}`);
    return response.json();
  }

  async function completeRemainder(stage, command = 'resume') {
    const cases = authored.scenarios.filter(item => item.world === stage);
    assert.equal(cases.length, 6);
    const initial = await context.request.post(`/v1/schools/synthetic/learning/detective/v2/stations/${stage}`, {
      headers: sessionHeaders, data: { command },
    });
    assert.equal(initial.status(), 200, `${stage} resume`);
    let saved = await initial.json();
    while (saved.index < cases.length) {
      const item = cases[saved.index];
      if (!saved.revealed) saved = await serverCommand(stage, saved, 'reveal');
      assert.equal(saved.current.id, item.id);
      saved = await serverCommand(stage, saved, 'answer', item.verdict);
      assert.equal(saved.solved, true);
      saved = await serverCommand(stage, saved, 'next');
    }
    assert.equal(saved.complete, true);
    assert.equal(saved.mastery, null);
    return saved;
  }

  await completeRemainder('science');
  app = await openMap();
  await tap(app.locator('.map .steps button').nth(2));
  lesson = app.locator('.t11-v2');
  await lesson.waitFor();
  await tap(lesson.getByRole('button', { name: 'بتحقّق بنفسي', exact: true }));
  const multiply = lesson.locator('.t11-tokens button');
  assert.equal(await multiply.count(), 10);
  await multiply.first().focus(); await page.keyboard.press('Enter');
  // Re-resolve each button after React rerenders the selected count.
  for (let index = 1; index < 10; index += 1) await tap(multiply.nth(index));
  assert.equal(await multiply.evaluateAll(elements => elements.filter(element => element.getAttribute('aria-pressed') === 'true').length), 10);
  assert.match(await lesson.locator('.t11-tool-count').innerText(), /١٠|10/);
  assert(await lesson.locator('.companion-message-avatar iframe').count());
  await tap(lesson.getByRole('button', { name: label[authored.scenarios.find(item => item.id === 'NU01').verdict], exact: true }));
  await tap(lesson.getByRole('button', { name: 'التحقيق التالي', exact: true }));
  await tap(lesson.getByRole('button', { name: 'رجوع إلى العالم', exact: true }));
  await completeRemainder('visual', 'start');
  await completeRemainder('numbers');

  app = await openMap();
  assert.equal(await app.locator('.map .steps button').nth(3).isDisabled(), false, 'server completion unlocks only the closing message');
  await tap(app.locator('.map .steps button').nth(3));
  let secret = app.locator('.t11-v2');
  await secret.waitFor();
  await tap(secret.getByRole('button', { name: 'افتح الرسالة', exact: true }));
  assert.equal(await secret.locator('.t11-secret-messages .companion-message').count(), 5);
  assert.equal(await secret.locator('.companion-message-avatar iframe').count(), 5);

  for (const width of [390, 820, 1180]) {
    await page.setViewportSize({ width, height: width === 1180 ? 820 : 1180 });
    assert(await secret.evaluate(node => node.scrollWidth <= node.clientWidth + 1), `World 4 overflows at ${width}px`);
  }
  console.log('PASS: authenticated World 4 map, retry/reload resume, all 18 server-graded cases, numeric tool keyboard/touch interaction, server-gated secret, customized companion bubbles, RTL, and phone/iPad widths.');
} finally {
  await browser.close();
}
