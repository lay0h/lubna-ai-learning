import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = new URL(process.env.LABNA_ASSESSMENT_TEST_URL ?? 'http://127.0.0.1:8020/');
assert.equal(baseURL.hostname, '127.0.0.1');
const fixture = JSON.parse((await readFile(process.env.LABNA_ASSESSMENT_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
assert.ok(['synthetic-teacher', 'synthetic-team-testing'].includes(fixture.slug));
const school = `/v1/schools/${fixture.slug}`;
const headers = { Origin: baseURL.origin, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({ channel: 'msedge',
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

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

try {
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

  if (fixture.slug === 'synthetic-team-testing') {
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
  assert.equal(await picker.locator('optgroup').count(), 5);
  const offer = studentPage.waitForResponse(response => response.url().endsWith('/micro/skills/DA-01/next'));
  await button('افتح المهمة').press('Enter');
  const mission = await safeJson(await offer);
  assert.equal(mission.challenge.difficulty, 1);
  assert.equal(mission.challenge.mode, 'independent');
  assert.equal('scoring' in mission, false);
  const form = ui.locator('.micro-response');
  await form.waitFor();
  assert.equal(await button('أحتاج تلميحًا').count(), 0);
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
  assert.equal(grade.independent_observations, 1);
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
  assert.equal(persisted.students.find(row => row.name === name).assessment_skills[0].independent_observations, 1);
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
