import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = new URL(process.env.LABNA_ASSESSMENT_TEST_URL ?? 'http://127.0.0.1:8016/');
assert.equal(baseURL.hostname, '127.0.0.1');
const fixture = JSON.parse((await readFile(process.env.LABNA_ASSESSMENT_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
assert.equal(fixture.slug, 'synthetic-teacher');
const school = '/v1/schools/synthetic-teacher';
const headers = { Origin: baseURL.origin, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({ channel: 'msedge',
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });

async function safeJson(response, status = 200) {
  assert.equal(response.status(), status);
  return response.json();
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

  const teacherPage = await teacher.newPage();
  teacherPage.setDefaultTimeout(40_000);
  const loaded = teacherPage.waitForResponse(response => response.url().endsWith('/dashboard'));
  await teacherPage.goto('/');
  const dashboard = await safeJson(await loaded);
  const learner = dashboard.students.find(row => row.name === name);
  assert.ok(learner);
  assert.equal(learner.assessment_skills[0].mastery_probability, grade.mastery_probability);
  assert.equal(learner.mastery_recorded, 0);
  const semantics = teacherPage.locator('flt-semantics-placeholder');
  if (await semantics.count()) await semantics.evaluate(element => element.click());
  const studentsTab = teacherPage.getByRole('checkbox', { name: 'الطلاب', exact: true });
  await studentsTab.evaluate(element => element.click());
  await studentsTab.and(teacherPage.locator('[aria-checked="true"]')).waitFor();
  const learnerEntry = teacherPage.getByText(name, { exact: true }).or(teacherPage.getByRole('button', { name: new RegExp(name) })).first();
  await learnerEntry.waitFor();
  const approval = dashboard.controls.pending[0];
  if (approval) {
    await safeJson(await teacher.request.put(classroom + '/bounds', { headers, data: { minimum: 1, maximum: 2 } }));
    await safeJson(await teacher.request.post(classroom + `/approvals/${approval.id}/decision`, {
      headers, data: { decision: 'approved', decision_id: randomUUID(), note: 'Synthetic integration check' },
    }));
  }
  const persisted = await safeJson(await teacher.request.get(classroom + '/dashboard', { headers }));
  assert.equal(persisted.students.find(row => row.name === name).assessment_skills[0].independent_observations, 1);
  assert.ok(persisted.controls.audit.some(row => row.kind === 'approval-approved'));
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
