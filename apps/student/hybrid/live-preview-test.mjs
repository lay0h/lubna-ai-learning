import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const base = new URL(process.env.LABNA_HYBRID_TEST_ORIGIN ?? 'http://127.0.0.1:8765');
if (base.hostname !== '127.0.0.1') throw new Error('Use a disposable loopback FastAPI service.');
const password = process.env.LABNA_HYBRID_TEST_PASSWORD;
if (!password) throw new Error('Set the synthetic student password in the test environment.');
const fixturePath = process.env.LABNA_HYBRID_REGISTRATION_FIXTURE;
const fixture = fixturePath
  ? JSON.parse((await readFile(fixturePath, 'utf8')).replace(/^\uFEFF/, ''))
  : null;
const captures = process.env.LABNA_HYBRID_CAPTURE === '1'
  ? new URL('../../../design/hybrid-unified/', import.meta.url)
  : null;
async function capture(page, scene) {
  if (!captures) return;
  await mkdir(captures, { recursive: true });
  await page.waitForTimeout(900);
  await page.screenshot({ path: fileURLToPath(new URL(`ipad-${scene}.png`, captures)) });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(900);
  await page.screenshot({ path: fileURLToPath(new URL(`phone-${scene}.png`, captures)) });
  await page.setViewportSize({ width: 820, height: 1180 });
}
const release = JSON.parse(await readFile(new URL('../../../curriculum/grade-4/release-1.0.0.json', import.meta.url), 'utf8'));
const path = '/v1/schools/synthetic';
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({
    baseURL: base.origin, viewport: { width: 820, height: 1180 }, reducedMotion: 'reduce', permissions: [],
  });
  let mediaRequests = 0;
  await context.exposeBinding('recordUnexpectedMediaRequest', () => { mediaRequests += 1; });
  await context.addInitScript(() => {
    if (!navigator.mediaDevices) return;
    navigator.mediaDevices.getUserMedia = async () => {
      await window.recordUnexpectedMediaRequest();
      throw new DOMException('No camera or microphone is available in this smoke test.', 'NotAllowedError');
    };
  });
  const headers = { Origin: base.origin, 'X-Lubna-Session': 'cookie' };
  let student = 'student';
  const page = await context.newPage();
  page.on('pageerror', error => console.error(error.message));
  if (fixture) {
    await page.goto('/');
    await page.locator('flutter-view, flt-glass-pane').first().waitFor();
    await page.locator('iframe[title]').first().waitFor();
    await capture(page, 'welcome');
    student = `demo-${randomUUID().slice(0, 8)}`;
    const registration = await context.request.post(path + '/auth/student/register', {
      headers, data: { username: student, password, classroom_code: fixture.code },
    });
    assert.equal(registration.status(), 201);
    const teacher = await browser.newContext({ baseURL: base.origin });
    const signIn = await teacher.request.post(path + '/auth/session', {
      headers, data: { username: 'teacher', role: 'teacher', password: fixture.teacherPassword },
    });
    assert.equal(signIn.status(), 200);
    const classrooms = await teacher.request.get(path + '/me/classrooms', { headers });
    assert.equal(classrooms.status(), 200);
    assert.equal((await classrooms.json()).items.length, 2);
    await teacher.close();
  } else {
    const response = await context.request.post(path + '/auth/session', {
      headers, data: { username: 'student', role: 'student', password },
    });
    assert.equal(response.status(), 200);
    assert(!Object.hasOwn(await response.json(), 'session_token'));
  }
  const profile = await context.request.get(path + '/me/student-profile', { headers });
  assert.equal(profile.status(), 200);
  const avatar = { body: '#b2d8f3', light: '#ffc9a0', eye: '#a6e1ce', visor: '#fff7ee', accessories: ['flower'], fly: false };
  const onboarding = await context.request.put(path + '/me/student-profile/onboarding', {
    headers: { ...headers, 'If-Match': profile.headers().etag },
    data: {
      avatar,
      interests: [], preferred_activity: null,
    },
  });
  assert.equal(onboarding.status(), 200);
  const revoke = await context.request.delete(path + '/auth/session', { headers });
  assert.equal(revoke.status(), 204);
  const signedIn = await context.request.post(path + '/auth/session', {
    headers, data: { username: student, role: 'student', password },
  });
  assert.equal(signedIn.status(), 200);
  const restored = await context.request.get(path + '/me/student-profile', { headers });
  assert.equal(restored.status(), 200);
  assert.deepEqual((await restored.json()).avatar, avatar);
  await page.goto('/');
  const ui = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  await ui.getByRole('button', { name: /عالم الاكتشاف/ }).waitFor({ timeout: 45000 });
  assert.equal(await ui.getByRole('button', { name: 'المسار الأصلي' }).count(), 0);
  const mascot = ui.frameLocator('iframe.companion').locator('canvas');
  await mascot.waitFor();
  assert(await mascot.evaluate(canvas => new Promise(resolve => {
    const check = setInterval(() => {
      if (canvas.ownerDocument.documentElement.dataset.model === 'ready') { clearInterval(check); resolve(true); }
    }, 80);
    setTimeout(() => { clearInterval(check); resolve(false); }, 10000);
  })), 'The customized avatar shader should compile in the unified journey');
  await capture(page, 'worlds');
  await ui.getByRole('button', { name: /عالم الاكتشاف/ }).click({ timeout: 45000 });
  await ui.locator('.steps button').first().waitFor();
  await capture(page, 'discovery');
  await ui.locator('.steps button').first().click();
  await ui.getByRole('button', { name: 'ابدأ التحدي' }).click();
  await ui.locator('.question').first().waitFor();
  await capture(page, 'activity');
  const items = release.lessons['ai-around-me'].items;
  for (const [index, item] of items.entries()) {
    const question = ui.locator('.question').nth(index);
    await question.locator(`[data-id="${item.answer}"]`).click();
    await question.getByText(item.success, { exact: false }).waitFor();
  }
  await ui.getByRole('button', { name: 'أنهيت النشاط' }).click();
  await ui.getByText('أحسنت! أجبت 8 من 8 إجابات صحيحة.').waitFor();
  await page.reload();
  await ui.getByRole('button', { name: /عالم الاكتشاف/ }).click();
  await ui.locator('.steps button').first().click();
  await ui.getByText('✓ إجابة صحيحة محفوظة').first().waitFor();
  assert.equal(await ui.getByText('✓ إجابة صحيحة محفوظة').count(), 8);
  if (fixture) {
    await ui.locator('.crumbs button').click();
    for (const lessonId of ['human-vs-ai', 'responsible-ai']) {
      const lesson = release.lessons[lessonId];
      const node = release.worlds.find(world => world.id === 'discover_ai')
        .lessons.find(entry => entry.id === lessonId);
      await ui.locator('.steps button').filter({ hasText: node.title }).click();
      await ui.getByRole('button', { name: 'ابدأ التحدي' }).click();
      for (const [index, item] of lesson.items.entries()) {
        const question = ui.locator('.question').nth(index);
        await question.locator(`[data-id="${item.answer}"]`).click();
        await question.getByText(item.success, { exact: false }).waitFor();
      }
      await ui.getByRole('button', { name: 'أنهيت النشاط' }).click();
      await ui.getByText(`أحسنت! أجبت ${lesson.items.length} من ${lesson.items.length} إجابات صحيحة.`).waitFor();
      await ui.locator('.crumbs button').click();
      await ui.locator('.steps li[data-state="completed"]').filter({ hasText: node.title }).waitFor();
    }
    for (const lessonId of ['human-vs-ai', 'responsible-ai']) {
      const verify = await context.request.post(path + `/learning/lessons/${lessonId}/start`, { headers });
      assert.equal(verify.status(), 200);
      assert.equal((await verify.json()).completed, true);
    }
    const explorer = await context.request.post(path + '/learning/lessons/explorer-challenge/start', { headers });
    assert.equal(explorer.status(), 403);
    assert.equal((await explorer.json()).code, 'TEACHER_APPROVAL_REQUIRED');
    await ui.getByRole('button', { name: 'رجوع', exact: true }).click();
    await ui.getByRole('button', { name: /عالم المحقق الذكي/ }).click();
    assert.equal(await ui.locator('.steps button').filter({ hasText: 'مختبر الحقائق' }).isDisabled(), true);
    const secretCase = ui.locator('.steps button').filter({ hasText: 'القضية السرية' });
    assert.equal(await secretCase.isDisabled(), true);
    const blocked = await context.request.post(path + '/learning/lessons/secret-case/start', { headers });
    assert.equal(blocked.status(), 403);
    await ui.getByRole('button', { name: 'رجوع', exact: true }).click();
    for (const [world, lesson, count] of [
      [/عالم سر الكلام/, 'll-01', 5],
      [/عالم الأوامر/, 'different-prompts', 5],
    ]) {
      await ui.getByRole('button', { name: world }).click();
      const stations = ui.locator('.steps button:disabled');
      await stations.nth(count - 1).waitFor();
      assert.equal(await stations.count(), count);
      const denied = await context.request.post(path + `/learning/lessons/${lesson}/start`, { headers });
      assert.equal(denied.status(), 403);
      assert.equal((await denied.json()).code, 'TEACHER_APPROVAL_REQUIRED');
      await ui.getByRole('button', { name: 'رجوع', exact: true }).click();
    }
    await ui.getByRole('button', { name: /عالم الرؤية/ }).click();
    await ui.locator('.steps button').first().click();
    await ui.getByRole('button', { name: 'ابدأ التحدي' }).click();
    const practiceBar = ui.getByRole('progressbar', { name: 'تقدّم التدريب' });
    await practiceBar.waitFor();
    assert.equal(await practiceBar.getAttribute('aria-valuenow'), '0');
    const rgbStart = path + '/learning/lessons/how-ai-sees/start';
    const beforeSupport = await context.request.post(rgbStart, { headers });
    assert.equal(beforeSupport.status(), 200);
    const before = await beforeSupport.json();
    const support = ui.locator('.practice-support');
    await support.locator('summary').press('Enter');
    await support.getByRole('button', { name: 'راجع الفكرة' }).press('Enter');
    await support.getByText(release.lessons['how-ai-sees'].objective, { exact: true }).waitFor();
    await support.getByRole('button', { name: 'استراحة قصيرة' }).press('Enter');
    await support.getByText('ودّك ترتاح شوي أو نكمل؟', { exact: true }).waitFor();
    await support.getByRole('button', { name: 'متابعة التدريب' }).press('Enter');
    assert.equal(await support.getByText('ودّك ترتاح شوي أو نكمل؟', { exact: true }).count(), 0);
    const afterSupport = await context.request.post(rgbStart, { headers });
    assert.equal(afterSupport.status(), 200);
    assert.deepEqual(await afterSupport.json(), before, 'Optional support must not change lesson state.');
    await ui.locator('.pixel-explorer summary').click();
    const resolution = ui.getByRole('group', { name: 'جرّب دقّة الصورة' });
    const higher = resolution.getByRole('button', { name: 'زِد البكسلات' });
    assert.equal(await resolution.evaluate(node => getComputedStyle(node).direction), 'rtl');
    await resolution.getByRole('img', { name: 'صورة مصغّرة بدقّة 4 × 4' }).waitFor();
    await higher.focus();
    await higher.press('Enter');
    await resolution.getByRole('img', { name: 'صورة مصغّرة بدقّة 8 × 8' }).waitFor();
    await resolution.getByRole('button', { name: 'قلّل البكسلات' }).press('Space');
    await resolution.getByRole('img', { name: 'صورة مصغّرة بدقّة 4 × 4' }).waitFor();
    await ui.locator('.pixel-explorer summary').click();
    await ui.getByRole('button', { name: 'تحقّق', exact: true }).click();
    await ui.getByText(/قريب! قارن لونك بالهدف/).waitFor();
    await ui.getByRole('button', { name: 'أحتاج تلميحًا' }).click();
    const colour = release.lessons['how-ai-sees'];
    await ui.getByText(colour.items[0].hint).waitFor();
    await capture(page, 'vision-lesson');
    for (const item of colour.items) {
      await ui.locator('.chip').getByText(item.prompt, { exact: true }).click();
      for (const [index, value] of item.target.entries()) {
        await ui.locator('.rgb-controls input[type=number]').nth(index).fill(String(value));
      }
      await ui.getByRole('button', { name: 'تحقّق', exact: true }).click();
      await ui.getByText(item.success, { exact: false }).waitFor();
    }
    await ui.getByText('أحسنت! أكملت تدريب خلط الألوان.').waitFor();
    assert.equal(await practiceBar.getAttribute('aria-valuenow'), '3');
    await page.reload();
    await ui.getByRole('button', { name: /عالم الرؤية/ }).click();
    await ui.locator('.steps button').first().click();
    await ui.getByText('الهدف: أبيض').waitFor();
    assert.equal(await practiceBar.getAttribute('aria-valuenow'), '3');
    await ui.locator('.chip').getByText(colour.items[0].prompt, { exact: true }).click();
    await ui.getByText(colour.items[0].hint).waitFor();
    assert.equal(await ui.locator('.chip[aria-label$="، تم"]').count(), 3);
    const saved = await context.request.post(path + '/learning/lessons/how-ai-sees/start', { headers });
    const state = await saved.json();
    assert.equal(state.activityCompleted, true);
    assert.equal(state.completed, false);
    assert.equal(state.mastery, null);
    const evidence = await context.request.get(path + `/learning/progress/${state.id}/result`, { headers });
    const envelope = await evidence.json();
    assert.equal(envelope.schemaVersion, 1);
    assert.equal(envelope.evidenceKind, 'practice');
    assert.equal(envelope.attempts.length, 4);
    assert.equal(envelope.attempts.filter(attempt => attempt.correct === false).length, 1);
    assert.equal(envelope.hints.length, 1);
    console.log('PASS registration, teacher sign-in, all T02 lessons, locked Detective, Language and Prompt activities, keyboard resolution controls, camera-free practice support, RGB and practice resume');
  }
  assert.equal(mediaRequests, 0, 'The learning journey must not ask for a camera or microphone.');
  console.log('PASS signed-in Flutter → sandboxed T02 → FastAPI → PostgreSQL, including reload');
} finally {
  await browser.close();
}
