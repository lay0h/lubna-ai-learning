import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = 'http://127.0.0.1:8770';
const { username, student_password: password } = JSON.parse(
  (await readFile(process.env.LABNA_DISCOVERY_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''),
);
const original = '/v1/schools/synthetic/learning/discovery/v1';
const headers = { Origin: baseURL, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({ baseURL, reducedMotion: 'reduce', viewport: { width: 820, height: 1180 } });
  const signed = await context.request.post('/v1/schools/synthetic/auth/session', {
    headers, data: { username, role: 'student', password },
  });
  assert.equal(signed.status(), 200);
  const denied = await context.request.post(original + '/human-vs-ai', { headers, data: { command: 'start' } });
  assert.equal(denied.status(), 403);
  const page = await context.newPage();
  await page.goto('/');
  const ui = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  await ui.getByRole('button', { name: /عالم الاكتشاف/ }).click({ timeout: 60000 });
  const nodes = ui.locator('.steps button');
  const player = ui.locator('.discovery-player');
  for (const [i, stage] of ['ai-around-me', 'human-vs-ai', 'responsible-ai', 'explorer-challenge'].entries()) {
    await nodes.nth(i).click();
    await player.waitFor();
    assert.equal(await player.getByText('معاينة المطوّر المحلية').count(), 0);
    if (i === 0) {
      await player.getByRole('button', { name: 'يلا نكتشف!' }).click();
      await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
      await nodes.nth(i).click();
      await player.getByRole('heading', { name: 'اكتشف', exact: true }).waitFor();
      await player.getByRole('button', { name: 'نجرب مع بعض' }).click();
      const confirm = player.getByRole('button', { name: 'تأكد من اختياراتك' });
      await confirm.click();
      await player.getByRole('button', { name: 'أجرب مرة ثانية' }).click();
      await confirm.click();
      await player.getByRole('button', { name: 'روح للتحدي' }).click();
    } else if (i === 1 || i === 2) {
      if (i === 1) {
        const visual = player.locator('.da02-visual');
        assert.equal(await visual.locator('.da02-comparison-card').count(), 3);
        assert.equal(await visual.locator('.da02-comparison-card img').count(), 3);
        assert.equal(await player.locator('.companion-message-avatar iframe.companion').count(), 1);
        await player.getByRole('button', { name: 'شوف كيف يتغيّر الاقتراح' }).click();
        await visual.getByRole('button', { name: 'الفضاء', exact: true }).click();
        await visual.getByText(/لأنك اخترت الفضاء/).waitFor();
        await visual.getByRole('button', { name: 'جرّب اهتمام ثاني' }).click();
        await visual.getByRole('button', { name: 'الرياضة', exact: true }).click();
        await visual.getByText(/لأنك اخترت الرياضة/).waitFor();
        await visual.getByText('وش خلّى الاقتراح يتغيّر؟').waitFor();
        await visual.getByRole('button', { name: 'لأني اخترت اهتمام ثاني' }).click();
        await visual.getByText(/تغيّر الاقتراح لأن الاهتمام اللي اخترته تغيّر/).waitFor();
      } else {
        await player.getByRole('button', { name: 'يلا نكتشف!' }).click();
      }
      await player.getByRole('button', { name: 'نجرب مع بعض' }).click();
      const cards = player.locator('.da01-practice-grid article');
      await cards.first().waitFor();
      for (const card of await cards.all()) await card.getByRole('button').first().click();
      await player.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      if (i === 2) {
        await player.getByRole('button', { name: 'اشرح لي أكثر' }).click();
        await player.locator('.da01-feedback details').waitFor();
      }
      await player.getByRole('button', { name: 'روح للتحدي' }).click();
    }
    if (i < 3) {
      for (let n = 1; n <= 4; n++) {
        await player.getByText(new RegExp('السؤال ' + n + ' من')).waitFor();
        await player.locator('.discovery-options button').first().click();
      }
      await player.getByRole('heading', { name: 'خلصت النشاط!' }).waitFor();
    } else {
      await player.getByRole('button', { name: 'يلا نبدأ' }).click();
      for (let n = 1; n <= 6; n++) {
        await player.getByText('الموقف ' + n + ' من ٦', { exact: true }).waitFor();
        await player.getByRole('radio').first().check();
        await player.getByRole('button', { name: 'تأكيد الاختيار' }).click();
        await player.getByRole('heading', { name: 'ليه اخترت كذا؟' }).waitFor();
        await player.getByRole('radio').first().check();
        await player.getByRole('button', { name: n === 6 ? 'إنهاء التحدي' : 'التالي', exact: true }).click();
      }
      await player.getByRole('heading', { name: 'أحسنت! خلصت مهمة المستكشف.' }).waitFor();
    }
    const response = await context.request.get(original + '/' + stage + '/evidence', { headers });
    assert.equal(response.status(), 200);
    const evidence = await response.json();
    assert(evidence.completed && evidence.mastery === null);
    const independent = evidence.events.filter(item => item.activityType === 'independent-assessment');
    assert.equal(independent.length, i === 3 ? 12 : 4);
    assert(independent.every(item => item.independent && !('correct' in item) && !('answer' in item)));
    if (i === 0) assert.equal(evidence.events.filter(item => item.assistance.includes('prior_practice_feedback')).length, 6);
    if (i === 2) assert(evidence.events.some(item => item.assistance.includes('authored_explanation')));
    console.log('PASS student UI and persisted evidence:', stage);
    await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
  }
} finally {
  await browser.close();
}
