import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const base = new URL(process.env.LABNA_DISCOVERY_TEST_ORIGIN ?? 'http://127.0.0.1:8770');
assert.equal(base.hostname, '127.0.0.1');
const { student_password: password, username = 'student' } = JSON.parse(
  (await readFile(process.env.LABNA_DISCOVERY_FIXTURE, 'utf8')).replace(/^\uFEFF/, ''),
);
const captures = process.env.LABNA_DISCOVERY_CAPTURES;
const prefix = '/v1/schools/synthetic';
const headers = { Origin: base.origin, 'X-Lubna-Session': 'cookie' };
const browser = await chromium.launch({ channel: 'msedge', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const context = await browser.newContext({ baseURL: base.origin, viewport: { width: 820, height: 1180 }, reducedMotion: 'reduce' });
  const signed = await context.request.post(prefix + '/auth/session', {
    headers, data: { username, role: 'student', password },
  });
  assert.equal(signed.status(), 200);
  const profile = await context.request.get(prefix + '/me/student-profile', { headers });
  const avatar = { body: '#b2d8f3', light: '#ffc9a0', eye: '#a6e1ce', visor: '#fff7ee', accessories: ['flower'], fly: false };
  const savedProfile = await profile.json();
  if (!savedProfile.onboarding_completed_at) {
    const onboarding = await context.request.put(prefix + '/me/student-profile/onboarding', {
      headers: { ...headers, 'If-Match': profile.headers().etag }, data: { avatar, interests: [], preferred_activity: null },
    });
    assert.equal(onboarding.status(), 200);
  }
  const page = await context.newPage();
  page.on('pageerror', error => console.error(error.message));
  page.on('requestfailed', request => {
    if (new URL(request.url()).origin === base.origin) console.error('Local request failed:', request.failure()?.errorText);
  });
  await page.goto('/');
  const ui = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  await ui.getByRole('button', { name: /عالم الاكتشاف/ }).click({ timeout: 60000 });
  const buttons = ui.locator('.discovery-launch button');
  await buttons.first().waitFor();
  assert.equal(await buttons.count(), 4);
  await ui.frameLocator('iframe.companion').locator('canvas').waitFor();
  if (captures) await mkdir(captures, { recursive: true });
  for (let i = 0; i < 4; i++) {
    if (process.env.LABNA_DA02_ONLY === '1' && i !== 1) continue;
    if (process.env.LABNA_DA03_ONLY === '1' && i !== 2) continue;
    if (process.env.LABNA_DA04_ONLY === '1' && i !== 3) continue;
    await buttons.nth(i).click();
    const player = ui.locator('.discovery-player');
    await player.waitFor();
    assert.equal(await player.getAttribute('dir'), 'rtl');
    assert.equal(await player.evaluate(async node => {
      await node.ownerDocument.fonts.ready;
      return node.ownerDocument.fonts.check('16px NotoSansArabic');
    }), true, 'The local Arabic font should load inside the restricted embedded document.');
    if (i === 1) {
      const visual = player.locator('.da02-visual');
      await player.locator('summary').click();
      await player.getByLabel('الفضاء', { exact: true }).check();
      await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
      await visual.getByRole('button', { name: 'شوف كيف يتغيّر الاقتراح' }).waitFor();
      await player.locator('summary').click();
      const capture = async name => {
        if (captures) await page.screenshot({ path: join(captures, 'ipad-da02-' + name + '.png') });
      };
      assert.equal(await visual.locator('article img').count(), 3);
      await visual.locator('article img').first().evaluate(img => img.decode());
      await capture('comparisons');
      assert.equal(await player.locator('.companion-message').count(), 1);
      assert.equal(await player.locator('.companion-message-avatar iframe.companion').count(), 1);
      await visual.getByRole('button', { name: 'شوف كيف يتغيّر الاقتراح' }).click();
      await visual.getByRole('button', { name: 'الفضاء', exact: true }).click();
      await visual.getByText(/لأنك اخترت الفضاء/).waitFor();
      await visual.getByText(/مغامرة على القمر/).waitFor();
      await visual.getByRole('button', { name: 'جرّب اهتمام ثاني' }).click();
      await visual.getByRole('button', { name: 'الرياضة', exact: true }).click();
      await visual.getByText(/لأنك اخترت الرياضة/).waitFor();
      await visual.getByText(/لعبة بالكرة/).waitFor();
      await visual.getByText('وش خلّى الاقتراح يتغيّر؟').waitFor();
      await visual.getByRole('button', { name: 'لأني اخترت اهتمام ثاني' }).click();
      await visual.getByText(/تغيّر الاقتراح لأن الاهتمام اللي اخترته تغيّر/).waitFor();
      await capture('interests');
      await visual.getByRole('button', { name: 'نجرب مع بعض' }).click();
      const practice = visual.locator('article');
      await practice.first().waitFor();
      assert.equal(await practice.count(), 3);
      await capture('practice');
      for (const card of await practice.all()) await card.getByRole('button', { name: 'إنسان', exact: true }).click();
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.getByRole('button', { name: 'أجرب مرة ثانية' }).click();
      await practice.nth(1).getByRole('button', { name: 'ذكاء اصطناعي', exact: true }).click();
      await practice.nth(2).getByRole('button', { name: 'الاثنين', exact: true }).click();
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.locator('.da01-feedback').waitFor();
      await visual.getByRole('button', { name: 'روح للتحدي' }).click();
      await visual.locator('img').waitFor();
      await capture('challenge');
      for (let question = 1; question <= 4; question++) {
        await visual.getByText(new RegExp('السؤال ' + question + ' من')).waitFor();
        assert.equal(await visual.locator('img').count(), question <= 2 ? 1 : 0);
        assert.equal(await visual.locator('.da01-feedback').count(), 0);
        await visual.locator('.discovery-options button').first().click();
      }
      await player.getByRole('heading', { name: 'خلصت المعاينة!' }).waitFor();
      await player.locator('summary').click();
      await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
      await player.locator('.companion-message').waitFor();
      await visual.locator('.da02-visual .primary').waitFor();
      if (process.env.LABNA_DA02_ONLY === '1') break;
      await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
      continue;
    }
    if (i === 0) {
      await player.locator('summary').click();
      await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
      const visual = player.locator('.da01-visual');
      await visual.getByRole('button', { name: 'يلا نكتشف!' }).waitFor();
      await player.locator('summary').click();
      const capture = async name => {
        assert(await player.evaluate(node => node.getBoundingClientRect().right <= node.ownerDocument.documentElement.clientWidth + 1));
        if (captures) await page.screenshot({ path: join(captures, 'ipad-da01-' + name + '.png') });
      };
      await capture('intro');
      await visual.getByRole('button', { name: 'يلا نكتشف!' }).click();
      await visual.locator('.da01-pair').first().waitFor();
      assert.equal(await visual.locator('.da01-pair img').count(), 6);
      assert(await visual.locator('.da01-pair img').first().evaluate(img => img.complete && img.naturalWidth > 0));
      await capture('discover');
      await visual.getByRole('button', { name: 'نجرب مع بعض' }).click();
      const cards = visual.locator('.da01-practice-grid button');
      await cards.first().waitFor();
      assert.equal(await cards.count(), 6);
      await capture('practice');
      await page.setViewportSize({ width: 390, height: 844 });
      assert(await visual.locator('.da01-practice-grid').evaluate(grid => getComputedStyle(grid).gridTemplateColumns.split(' ').length === 2));
      await page.setViewportSize({ width: 820, height: 1180 });
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.getByRole('button', { name: 'أجرب مرة ثانية' }).click();
      await visual.getByRole('button', { name: /يترجم جملًا/ }).click();
      await visual.getByRole('button', { name: /يتعرف على النباتات/ }).click();
      await visual.getByRole('button', { name: /يصنع رسمة/ }).click();
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.getByText('أحسنت! اختياراتك كلها صحيحة.').waitFor();
      await visual.getByRole('button', { name: 'روح للتحدي' }).click();
      await visual.locator('img').waitFor();
      await capture('assessment');
      for (let question = 1; question <= 4; question++) {
        await visual.getByText(new RegExp('السؤال ' + question + ' من')).waitFor();
        assert.equal(await visual.locator('img').count(), question <= 2 ? 1 : 0);
        assert.equal(await visual.locator('.da01-feedback').count(), 0);
        await visual.locator('.discovery-options button').first().click();
      }
      await player.getByRole('heading', { name: 'خلصت المعاينة!' }).waitFor();
      await player.locator('summary').click();
      await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
      await visual.getByRole('button', { name: 'يلا نكتشف!' }).waitFor();
      if (process.env.LABNA_DA01_ONLY === '1') break;
      await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
      continue;
    }
    if (i === 2) {
      const visual = player.locator('.da03-visual');
      const reset = async () => {
        await player.locator('summary').click();
        await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
        await visual.getByRole('button', { name: 'يلا نكتشف!' }).waitFor();
        await player.locator('summary').click();
      };
      await reset();
      const capture = async name => {
        if (captures) await page.screenshot({ path: join(captures, 'ipad-da03-' + name + '.png') });
      };
      await capture('intro');
      await visual.getByRole('button', { name: 'يلا نكتشف!' }).click();
      await visual.locator('.da03-pair').first().waitFor();
      assert.equal(await visual.locator('.da03-pair').count(), 3);
      assert.equal(await visual.locator('.da03-pair img').count(), 6);
      await visual.locator('.da03-pair img').last().evaluate(image => image.decode());
      await capture('discover');
      await visual.getByRole('button', { name: 'نجرب مع بعض' }).click();
      const group = visual.locator('article');
      await group.first().waitFor();
      assert.equal(await group.count(), 3);
      for (const [width, height] of [[390, 844], [1440, 960], [820, 1180]]) {
        await page.setViewportSize({ width, height });
        assert(await player.evaluate(node => node.getBoundingClientRect().right <= node.ownerDocument.documentElement.clientWidth + 1));
      }
      await capture('practice');
      await group.nth(0).getByRole('button', { name: 'أعطيه كلمة مروري.' }).click();
      await group.nth(1).getByRole('button', { name: 'أطلب تلميح وأحاول.' }).click();
      await group.nth(2).getByRole('button', { name: 'أستخدم صوتًا خياليًا لقصة.' }).click();
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.getByText('كلمة مرورك خاصة، حتى لو كانت الهدية حلوة!').first().waitFor();
      await visual.getByText('اشرح لي أكثر').click();
      await visual.getByText('التلميح يساعدك تكتشف الحل بنفسك!').waitFor();
      await visual.getByRole('button', { name: 'أجرب مرة ثانية' }).click();
      await group.nth(0).getByRole('button', { name: 'ما أعطيه وأكلم شخص كبير أثق فيه.' }).click();
      await visual.getByRole('button', { name: 'تأكد من اختياراتك' }).click();
      await visual.getByText('أحسنت!', { exact: true }).waitFor();
      await visual.getByText('إذا احتجت مساعدة، وقف وكلم شخص كبير تثق فيه.').waitFor();
      await visual.getByRole('button', { name: 'روح للتحدي' }).click();
      await visual.locator('img').waitFor();
      await capture('challenge');
      await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
      await buttons.nth(i).click();
      for (let question = 1; question <= 4; question++) {
        await visual.getByText(new RegExp('السؤال ' + question + ' من')).waitFor();
        assert.equal(await visual.locator('img').count(), question <= 2 ? 1 : 0);
        assert.equal(await visual.locator('.da01-feedback').count(), 0);
        await visual.locator('.discovery-options button').first().click();
      }
      await player.getByRole('heading', { name: 'خلصت المعاينة!' }).waitFor();
      await reset();
      if (process.env.LABNA_DA03_ONLY === '1') break;
      await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
      continue;
    }
    const explorer = player.locator('.da04-visual');
    const capture = async name => {
      if (captures) await page.screenshot({ path: join(captures, 'ipad-da04-' + name + '.png') });
    };
    const start = explorer.getByRole('button', { name: 'يلا نبدأ' });
    if (!await start.count()) {
      await player.locator('summary').click();
      await player.getByRole('button', { name: 'أعد المرحلة بهذه الاهتمامات' }).click();
      await start.waitFor();
      await player.locator('summary').click();
    }
    await start.waitFor();
    await capture('intro');
    await start.click();
    await explorer.getByText('الموقف 1 من ٦').waitFor();
    for (const [width, height] of [[390, 844], [1440, 960], [820, 1180]]) {
      await page.setViewportSize({ width, height });
      assert(await player.evaluate(node => node.getBoundingClientRect().right <= node.ownerDocument.documentElement.clientWidth + 1));
    }
    const formats = new Set();
    for (let scenario = 1; scenario <= 6; scenario++) {
      const position = explorer.getByText('الموقف ' + scenario + ' من ٦', { exact: true });
      await position.waitFor();
      const confirm = explorer.getByRole('button', { name: 'تأكيد الاختيار' });
      assert.equal(await confirm.isDisabled(), true);
      assert.equal(await explorer.getByRole('heading', { name: 'ليه اخترت كذا؟' }).count(), 0);
      const format = await explorer.locator('img').count() ? 'illustrated' : 'text';
      if (!formats.has(format)) {
        if (format === 'illustrated') await explorer.locator('img').evaluate(img => img.decode());
        await capture(format);
        formats.add(format);
      }
      const radios = explorer.getByRole('radio');
      assert.equal(await radios.count(), 3);
      await radios.first().check();
      await confirm.click();
      const reason = explorer.getByRole('heading', { name: 'ليه اخترت كذا؟' });
      await reason.waitFor();
      await position.waitFor();
      if (scenario === 1) {
        await capture('reason');
        await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
        await buttons.nth(i).click();
        await reason.waitFor();
        await position.waitFor();
      }
      await radios.first().check();
      await explorer.getByRole('button', { name: scenario === 6 ? 'إنهاء التحدي' : 'التالي', exact: true }).click();
    }
    await player.getByRole('heading', { name: 'أحسنت! خلصت مهمة المستكشف.' }).waitFor();
    await capture('complete');
    console.log('DA-04 formats shown:', [...formats].join(', '));
    await player.getByRole('button', { name: 'رجوع إلى العالم' }).click();
  }
  console.log(process.env.LABNA_DA04_ONLY === '1'
    ? 'PASS signed-in DA-04: six scenarios, confirm action, in-place reason, resume and completion.'
    : process.env.LABNA_DA03_ONLY === '1'
    ? 'PASS signed-in DA-03: four sections, practice retry and explanation, challenge resume and reset.'
    : process.env.LABNA_DA02_ONLY === '1'
    ? 'PASS signed-in DA-02: three comparisons, personalized interests, three practice categories and four assessment questions.'
    : process.env.LABNA_DA01_ONLY === '1'
    ? 'PASS signed-in DA-01: four sections, fourteen images, practice retry, and four assessment questions.'
    : 'PASS signed-in Discovery browser preview: four stages, responsive layouts, branches, DA-04 reason and resume.');
} finally {
  await browser.close();
}
