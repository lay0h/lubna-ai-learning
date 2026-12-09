import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = new URL(process.env.LABNA_ASSESSMENT_TEST_URL ?? 'http://127.0.0.1:8020/');
assert.equal(baseURL.hostname, '127.0.0.1');
const fixture = JSON.parse((await readFile(process.env.LABNA_ASSESSMENT_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
assert.ok(['synthetic-teacher', 'synthetic-team-testing'].includes(fixture.slug));
const releaseSmoke = process.env.LABNA_DEMO_RELEASE_SMOKE === 'true';
if (releaseSmoke) assert.ok(baseURL.port === '8032' && fixture.slug === 'synthetic-team-testing');
const school = `/v1/schools/${fixture.slug}`;
const headers = { Origin: baseURL.origin, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({ channel: 'msedge',
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader',
    ...(releaseSmoke ? ['--use-fake-device-for-media-stream'] : [])] });

async function safeJson(response, status = 200) {
  assert.equal(response.status(), status);
  return response.json();
}

async function finishDiscovery(context, stage) {
  const endpoint = school + '/learning/discovery/v1/' + stage;
  const command = async data => safeJson(await context.request.post(endpoint, { headers, data }));
  let state = await command({ command: 'start' });
  for (let index = 0; index < 24 && !state.complete; index++) {
    const step = state.step;
    const data = { event: randomUUID(), revision: state.revision, command: 'next' };
    if (step.cards && !step.practiceResult) {
      data.command = 'answer';
      data.value = step.cards.map(card => card.options?.[0]?.id).filter(Boolean).join(',');
    } else if (step.options && !step.interest) {
      data.command = 'answer';
      data.value = step.options[0].id;
    }
    state = await command(data);
  }
  assert.equal(state.complete, true);
}

async function verifyReviewedTutorAndResearchCamera() {
  const adult = await browser.newContext({ baseURL: baseURL.href, permissions: ['camera'],
    viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  try {
    await safeJson(await adult.request.post(school + '/auth/session', { headers, data: {
      role: 'student', username: fixture.adult_research_username, password: fixture.adult_research_password,
    } }));
    const profile = await adult.request.get(school + '/me/student-profile', { headers });
    if (!(await safeJson(profile)).onboarding_completed_at) {
      await safeJson(await adult.request.put(school + '/me/student-profile/onboarding', {
        headers: { ...headers, 'If-Match': profile.headers().etag },
        data: { avatar: { body: '#ffffff', light: '#c7cdd6', eye: '#252039', visor: '#ffffff', accessories: [], fly: false },
          interests: ['science'], preferred_activity: null },
      }));
    }
    await adult.addInitScript(() => {
      if (window !== window.top) return;
      window.demoCameraStreams = [];
      const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      navigator.mediaDevices.getUserMedia = async options => {
        const stream = await capture(options);
        window.demoCameraStreams.push(stream);
        return stream;
      };
    });
    const page = await adult.newPage();
    page.setDefaultTimeout(60_000);
    const cameraRequests = [];
    page.on('request', request => {
      if (request.url().includes('/t14-runtime/')) cameraRequests.push(request);
    });
    await page.goto('/');
    const ui = page.frameLocator('iframe[title="رحلة لَبِنة"]');
    const button = name => ui.getByRole('button', { name, exact: true });
    const launcher = button('اسأل لَبِنة');
    const tutor = ui.getByRole('dialog', { name: 'اسأل لَبِنة' });
    async function ask(question) {
      await tutor.getByLabel('سؤالك').fill(question);
      const posted = page.waitForResponse(response => response.url().endsWith('/tutor/v1/question'));
      await tutor.getByRole('button', { name: 'إرسال' }).click();
      const response = await posted;
      return { reply: await safeJson(response), sent: response.request().postDataJSON() };
    }
    await launcher.press('Enter');
    const first = (await ask('وش البكسل؟')).reply;
    assert.equal(first.mode, 'rag');
    assert.equal(first.sources.length, 5);
    await tutor.getByText(first.answer, { exact: true }).waitFor();
    await tutor.getByText('المصادر (5)').click();
    await tutor.getByText(first.sources[0].title, { exact: false }).first().waitFor();
    const second = await ask('كيف تكوّن البكسلات الصورة؟');
    assert.equal(second.reply.mode, 'rag');
    assert.equal(second.sent.turn_id, first.turn_id);
    assert.notEqual(second.reply.turn_id, first.turn_id);
    await tutor.getByText(second.reply.answer, { exact: true }).waitFor();
    const failure = (await ask('اشرح لي ألوان البكسل')).reply;
    assert.equal(failure.action, 'unavailable');
    assert.equal(failure.sources.length, 0);
    await tutor.getByRole('button', { name: 'إغلاق' }).press('Enter');
    console.log('PASS reviewed RAG browser responses, five sources, scoped follow-up and fail-closed mocked outage');

    const camera = button('السماح بالكاميرا');
    await camera.press('Enter');
    assert.equal(await page.evaluate(() => window.demoCameraStreams.length), 0);
    await ui.locator('li[data-island="0"] button').press('Enter');
    const start = ui.locator('[data-unit-start]');
    await start.waitFor();
    assert.equal(await page.evaluate(() => window.demoCameraStreams.length), 0);
    await start.press('Enter');
    await page.waitForFunction(() => window.demoCameraStreams.some(stream =>
      stream.getVideoTracks().some(track => track.readyState === 'live')));
    await ui.getByText('الكاميرا شغّالة للبحث المحلي.').waitFor();
    assert.ok(cameraRequests.some(request => request.url().endsWith('/face_landmarker.task')));
    assert.ok(cameraRequests.every(request => new URL(request.url()).origin === baseURL.origin && request.method() === 'GET'));
    await button('إيقاف الكاميرا').press('Enter');
    await page.waitForFunction(() => window.demoCameraStreams.every(stream =>
      stream.getTracks().every(track => track.readyState === 'ended')));
    const blocked = await safeJson(await adult.request.post(school + '/learning/tutor/v1/question', {
      headers, data: { question: 'وش البكسل؟', world: 'discover_ai' },
    }));
    assert.equal(blocked.mode, 'independent_assessment');
    assert.equal(blocked.sources.length, 0);
    console.log('PASS authorized camera opt-in and stop with pinned MediaPipe, plus active-unit tutor restriction');
  } finally {
    await adult.close();
  }
}

try {
  if (releaseSmoke && !process.argv.includes('--student-teacher-only')) await verifyReviewedTutorAndResearchCamera();
  const pupil = await browser.newContext({ baseURL: baseURL.href, viewport: { width: 820, height: 1180 }, reducedMotion: 'reduce' });
  const teacher = await browser.newContext({ baseURL: baseURL.href, viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
  const name = 'review-' + randomUUID().slice(0, 8);
  const registration = await safeJson(await pupil.request.post(school + '/auth/student/register', {
    headers, data: { username: name, password: randomUUID() + '!aZ', classroom_code: fixture.classroom_code },
  }), 201);
  const signed = await safeJson(await teacher.request.post(school + '/auth/session', {
    headers, data: { role: 'teacher', username: 'teacher', password: fixture.teacher_password },
  }));
  if (signed.classroom.id !== registration.classroom.id) {
    await safeJson(await teacher.request.post(school + '/auth/session/classroom', {
      headers, data: { classroom_id: registration.classroom.id },
    }));
  }
  const classroom = school + '/teacher/classrooms/' + registration.classroom.id;
  await safeJson(await teacher.request.put(classroom + '/bounds', { headers, data: { minimum: 1, maximum: 1 } }));
  const profile = await pupil.request.get(school + '/me/student-profile', { headers });
  assert.equal(profile.status(), 200);
  await safeJson(await pupil.request.put(school + '/me/student-profile/onboarding', {
    headers: { ...headers, 'If-Match': profile.headers().etag },
    data: { avatar: { body: '#ffffff', light: '#c7cdd6', eye: '#252039', visor: '#ffffff', accessories: ['flower'], fly: false },
      interests: ['sports'], preferred_activity: 'challenges' },
  }));
  if (process.env.LABNA_ASSESSMENT_LIGHT_RENDERER === 'true') {
    await pupil.route('**/assets/assets/entry_mascot.html', route => route.fulfill({
      contentType: 'text/html', body: '<!doctype html><html lang="ar"><title>مجسّم لَبِنة</title></html>',
    }));
  }

  const studentPage = await pupil.newPage();
  studentPage.setDefaultTimeout(40_000);
  await studentPage.goto('/');
  const ui = studentPage.frameLocator('iframe[title="رحلة لَبِنة"]');
  const button = name => ui.getByRole('button', { name, exact: true });
  const trail = ui.getByRole('list', { name: 'عوالم لَبِنة' });
  await trail.waitFor();
  assert.equal(await trail.getByRole('listitem').count(), 5);
  await button('خزانتي').waitFor();
  await button('إنجازاتي').waitFor();
  assert.equal(await button('السماح بالكاميرا').count(), 0);

  if (releaseSmoke) {
    await button('اسأل لَبِنة').press('Enter');
    const restricted = ui.getByRole('dialog', { name: 'اسأل لَبِنة' });
    await restricted.getByText(/المصرّح لها بالمراجعة/).waitFor();
    assert.equal(await restricted.getByLabel('سؤالك').count(), 0);
    await restricted.getByRole('button', { name: 'إغلاق' }).press('Enter');
    await safeJson(await pupil.request.post(school + '/learning/tutor/v1/question', {
      headers, data: { question: 'وش البكسل؟' },
    }), 403);
  } else if (fixture.slug === 'synthetic-team-testing') {
    await button('اسأل لَبِنة').press('Enter');
    const tutor = ui.getByRole('dialog', { name: 'اسأل لَبِنة' });
    await tutor.getByLabel('سؤالك').fill('وش البكسل؟');
    const response = studentPage.waitForResponse(reply => reply.url().endsWith('/tutor/v1/question'));
    await tutor.getByRole('button', { name: 'إرسال' }).press('Enter');
    const answer = await safeJson(await response);
    assert.equal(answer.source.id, 'vi01-k-02');
    await tutor.getByText(answer.answer, { exact: true }).waitFor();
    await tutor.getByRole('button', { name: 'إغلاق' }).press('Enter');
    console.log('PASS grounded Arabic tutor inside the signed-in journey');
  }

  await trail.locator('li[data-island="0"] button').press('Enter');
  const discovery = ui.locator('.discovery-player');
  await discovery.locator('[data-unit-start]').press('Enter');
  await button('نجرب مع بعض').press('Enter');
  const practice = discovery.locator('.da01-practice-grid button');
  await practice.first().waitFor();
  assert.equal(await practice.count(), 6);
  await practice.first().press('Enter');
  await button('تأكد من اختياراتك').press('Enter');
  await discovery.locator('.da01-feedback').getByRole('button', { name: 'كمّل!', exact: true }).press('Enter');
  for (let answer = 0; answer < 4; answer++) {
    const assessment = discovery.locator('[data-section="visual-assessment"]');
    await assessment.getByRole('radio').first().check();
    const scored = studentPage.waitForResponse(response =>
      response.request().method() === 'POST' && response.url().endsWith('/learning/discovery/v1/ai-around-me'));
    await assessment.getByRole('button').press('Enter');
    assert.equal((await safeJson(await scored)).complete, answer === 3);
  }
  const evidence = await safeJson(await pupil.request.get(school + '/learning/discovery/v1/ai-around-me/evidence', { headers }));
  assert.equal(evidence.completed, true);
  assert.equal(evidence.mastery, null);
  assert.equal(evidence.events.filter(event => event.activityType === 'independent-assessment').length, 4);
  await ui.locator('.journey-continue button').press('Enter');
  await ui.locator('.journey-finish').waitFor();
  if (releaseSmoke) {
    await button('اسأل لَبِنة').press('Enter');
    const tutor = ui.getByRole('dialog', { name: 'اسأل لَبِنة' });
    await tutor.getByText(/المصرّح لها بالمراجعة/).waitFor();
    await tutor.getByRole('button', { name: 'إغلاق' }).press('Escape');
    await tutor.waitFor({ state: 'hidden' });
    await ui.locator('.journey-finish').waitFor();
    const recommendation = await safeJson(await pupil.request.get(
      school + '/learning/adaptive/lessons/ai-around-me', { headers }));
    assert.equal(recommendation.recommendation.skill_id, 'DA-01');
    await button('جرّب مهمّة قصيرة').press('Enter');
    await ui.locator('.micro-journey').getByText(recommendation.recommendation.message_ar, { exact: true }).waitFor();
    assert.equal(await ui.locator('.micro-skill-picker select').count(), 0);
    const opening = studentPage.waitForResponse(response => response.url().endsWith('/micro/skills/DA-01/next'));
    await button('افتح المهمة').press('Enter');
    const response = await opening;
    assert.equal(response.request().postDataJSON().lesson_id, 'ai-around-me');
    const recommended = await safeJson(response);
    assert.equal(recommended.challenge.difficulty, 1);
    await button('رجوع لختام الدرس').press('Enter');
    await ui.locator('.journey-finish').waitFor();
    console.log('PASS optional in-journey recommendation and contextual mission from persisted regular lesson evidence');
  }
  await button('رجوع للعالم').press('Enter');
  await trail.waitFor();
  await button('إنجازاتي').press('Enter');
  await ui.locator('.achievements .achievement-stats').getByText(/^1\/\d+$/).waitFor();
  await button('رجوع للخريطة').press('Enter');
  await trail.waitFor();
  console.log('PASS regular Discovery lesson with camera off, saved independent evidence and achievements');

  await button('تحديات إضافية').press('Enter');
  const picker = ui.locator('.micro-journey > .micro-skill-picker select');
  await picker.waitFor();
  assert.ok(await picker.locator('optgroup').count() >= 1);
  if (releaseSmoke) assert.equal(await picker.locator('optgroup').count(), 1);
  const offer = studentPage.waitForResponse(response => response.url().endsWith('/micro/skills/DA-01/next'));
  await button('افتح المهمة').press('Enter');
  const mission = await safeJson(await offer);
  assert.equal(mission.challenge.difficulty, 1);
  if (!releaseSmoke) assert.equal(mission.challenge.mode, 'independent');
  assert.equal('scoring' in mission, false);
  const form = ui.locator('.micro-response');
  await form.waitFor();
  if (mission.challenge.mode === 'independent') assert.equal(await button('أحتاج تلميحًا').count(), 0);
  for (const [i, part] of mission.challenge.parts.entries()) {
    const field = form.locator('fieldset').nth(i);
    if (part.type === 'number') await field.getByRole('textbox').fill('1');
    else if (part.type === 'single') await field.getByRole('radio').first().check();
    else {
      await field.getByRole('checkbox').nth(0).check();
      await field.getByRole('checkbox').nth(1).check();
    }
  }
  const result = studentPage.waitForResponse(response => response.url().endsWith(`/micro/assignments/${mission.id}/attempts`));
  const submit = button('تحقّق من اختياري');
  await submit.and(ui.locator(':enabled')).waitFor();
  await submit.press('Enter');
  const grade = await safeJson(await result);
  assert.ok(grade.independent_observations >= 1);
  assert.equal(grade.recommendation.curriculum_unlock_granted, false);
  await button('مهمّة جديدة').waitFor();
  await studentPage.reload();
  await button('تحديات إضافية').press('Enter');
  const restored = studentPage.waitForResponse(response => response.url().endsWith('/micro/skills/DA-01/next'));
  await button('افتح المهمة').press('Enter');
  assert.equal((await safeJson(await restored)).id, mission.id);
  await button('مهمّة جديدة').waitFor();
  await button('رجوع للخريطة').press('Enter');
  await trail.waitFor();
  console.log('PASS signed-in student map, five-world challenge catalog, server grading and resume');

  for (const stage of ['human-vs-ai', 'responsible-ai', 'explorer-challenge']) {
    await finishDiscovery(pupil, stage);
  }
  await studentPage.reload();
  const vision = trail.locator('li[data-island="1"] button');
  await vision.getByText(/بانتظار موافقة المعلم/).waitFor();
  assert.equal(await vision.isDisabled(), true);
  await button('إنجازاتي').press('Enter');
  const earned = ui.locator('.collectible-grid [data-earned="true"]');
  await earned.first().waitFor();
  assert.equal(await earned.count(), 1);
  await button('رجوع للخريطة').press('Enter');

  const teacherPage = await teacher.newPage();
  teacherPage.setDefaultTimeout(40_000);
  const loaded = teacherPage.waitForResponse(response => response.url().endsWith('/dashboard'));
  await teacherPage.goto('/');
  const dashboard = await safeJson(await loaded);
  const learner = dashboard.students.find(row => row.name === name);
  assert.ok(learner);
  assert.ok(learner.lessons.some(lesson => lesson.id === 'ai-around-me' && lesson.completed));
  assert.equal(learner.assessment_skills[0].mastery_probability, grade.mastery_probability);
  assert.equal(learner.mastery_recorded, 0);
  const semantics = teacherPage.locator('flt-semantics-placeholder');
  if (await semantics.count()) await semantics.evaluate(element => element.click());
  const studentsTab = teacherPage.getByRole('checkbox', { name: 'الطلاب', exact: true });
  await studentsTab.evaluate(element => element.click());
  await studentsTab.and(teacherPage.locator('[aria-checked="true"]')).waitFor();
  const learnerEntry = teacherPage.getByText(name, { exact: true }).or(teacherPage.getByRole('button', { name: new RegExp(name) })).first();
  await learnerEntry.waitFor();
  const legacyApproval = dashboard.controls.pending.find(request => request.scope !== 'world');
  if (legacyApproval) {
    await safeJson(await teacher.request.put(classroom + '/bounds', { headers, data: { minimum: 1, maximum: 2 } }));
    await safeJson(await teacher.request.post(classroom + `/approvals/${legacyApproval.id}/decision`, {
      headers, data: { decision: 'approved', decision_id: randomUUID(), note: 'Synthetic integration check' },
    }));
    await teacherPage.reload();
    if (await semantics.count()) await semantics.evaluate(element => element.click());
  }
  const transition = dashboard.controls.pending.find(request => request.scope === 'world' && request.student_name === name);
  assert.equal(transition?.to_world, 'visual_intelligence');
  assert.equal(transition.completed_stations, 4);
  assert.equal(transition.assessment_skills[0].mastery_probability, grade.mastery_probability);
  const approvalsTab = teacherPage.getByRole('checkbox', { name: 'طلبات الانتقال', exact: true });
  await approvalsTab.evaluate(element => element.click());
  await approvalsTab.and(teacherPage.locator('[aria-checked="true"]')).waitFor();
  const approvalPanel = teacherPage.locator('[aria-label^="طلبات تنتظر قرارك"]');
  await approvalPanel.and(teacherPage.locator('[aria-label*="أكمل 4 من 4 محطات"]')).waitFor();
  const decision = teacherPage.waitForResponse(response => response.url().endsWith(`/approvals/${transition.id}/decision`));
  await approvalPanel.getByRole('button', { name: 'موافقة', exact: true }).last().evaluate(element => element.click());
  await teacherPage.getByRole('button', { name: 'حفظ القرار', exact: true }).evaluate(element => element.click());
  assert.equal((await safeJson(await decision)).status, 'approved');
  await vision.and(ui.locator(':enabled')).waitFor({ timeout: 25_000 });
  await vision.press('Enter');
  await ui.locator('[data-unit-start]').waitFor();
  console.log('PASS collectible, pending world status, teacher approval in Flutter, and live unlock without a student reload');

  const persisted = await safeJson(await teacher.request.get(classroom + '/dashboard', { headers }));
  assert.equal(persisted.students.find(row => row.name === name).assessment_skills[0].independent_observations, grade.independent_observations);
  assert.ok(persisted.controls.audit.some(row =>
    row.kind === 'approval-approved' && row.details.approval_id === transition.id));
  const secondClass = fixture.classroom_ids.find(id => id !== registration.classroom.id);
  await safeJson(await teacher.request.post(school + '/auth/session/classroom', {
    headers, data: { classroom_id: secondClass },
  }));
  const switched = teacherPage.waitForResponse(response => response.url().includes(`/${secondClass}/dashboard`));
  await teacherPage.reload();
  assert.equal((await safeJson(await switched)).students.some(row => row.name === name), false);
  console.log('PASS existing teacher dashboard received the same estimate, with separate lesson mastery and preserved approval controls');
} finally {
  await browser.close();
}
