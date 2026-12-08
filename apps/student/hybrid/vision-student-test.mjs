import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = 'http://127.0.0.1:8771';
const fixture = JSON.parse((await readFile(process.env.LABNA_VISION_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''));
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
  page.on('console', event => { if (event.text().startsWith('VI-01')) console.log(event.text()); });
  page.on('pageerror', issue => console.log(issue.name, issue.message));
  await page.goto('/');
  const app = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  await app.getByRole('button', { name: /عالم الرؤية/ }).click({ timeout: 60000 });
  const nodes = app.locator('.map .steps button');
  assert.equal(await nodes.count(), 5);
  for (let i = 1; i < 5; i++) assert(await nodes.nth(i).isDisabled());
  await nodes.first().click();
  const lab = app.locator('.vision-lesson');
  const next = () => lab.getByRole('button', { name: 'التالي', exact: true }).click();
  await lab.getByRole('heading', { name: 'بعيون الذكاء الاصطناعي' }).waitFor();
  assert.equal(await lab.locator('.companion-message iframe').count(), 1);
  await lab.getByRole('radio').first().check();
  await lab.getByRole('button', { name: 'أرسل رأيي' }).click();
  await next();
  await lab.getByRole('heading', { name: 'اكتشف البكسل' }).waitFor();
  await lab.getByRole('button', { name: /8/ }).click();
  await lab.locator('canvas').press('ArrowRight');
  await next();
  await lab.getByRole('heading', { name: 'مختبر الألوان' }).waitFor();
  for (const [i, rgb] of [[255,255,0], [0,255,255], [255,255,255]].entries()) {
    const target = lab.locator('.chip').nth(i);
    await target.click();
    for (const [c, value] of rgb.entries()) await lab.locator('input[type=number]').nth(c).fill(String(value));
    await lab.getByRole('button', { name: 'تحقّق', exact: true }).click();
    await target.getByText('✓', { exact: true }).waitFor();
  }
  await next();
  await lab.getByRole('heading', { name: 'تحدّي الدقّة' }).waitFor();
  await lab.getByRole('button', { name: 'زِد البكسلات' }).click();
  await lab.getByText(/8 × 8 = 64/).waitFor();
  await lab.getByRole('radio').first().check();
  await lab.getByRole('button', { name: 'تحقّق من تخميني' }).click();
  await lab.getByRole('button', { name: 'رجوع إلى العالم' }).click();
  await nodes.first().click();
  await lab.getByText(/8 × 8 = 64/).waitFor();
  await next();
  await lab.getByRole('heading', { name: 'افتح المهارة' }).waitFor();
  await lab.locator('article.question').first().waitFor();
  for (const card of await lab.locator('article.question').all()) {
    await card.getByRole('radio').first().check();
    await card.getByRole('button', { name: 'تحقّق', exact: true }).click();
    await card.locator('.feedback').filter({ hasText: /./ }).waitFor();
  }
  const done = lab.getByRole('button', { name: 'أنهيت الدرس' });
  await done.click();
  assert.equal(await nodes.count(), 5);
  for (let i = 1; i < 5; i++) assert(await nodes.nth(i).isDisabled());
  console.log('PASS: signed-in five-station map, five VI-01 scenes, experimental controls, resume, and pending stations');
} finally {
  await browser.close();
}
