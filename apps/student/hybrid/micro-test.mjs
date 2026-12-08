import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const origin = new URL(process.env.LUBNA_T15_TEST_ORIGIN ?? 'http://127.0.0.1:4391/');
assert.equal(origin.hostname, '127.0.0.1');
const browser = await chromium.launch({
  ...(process.env.CHROMIUM_PATH
    ? { executablePath: process.env.CHROMIUM_PATH }
    : process.env.CHROMIUM_CHANNEL
      ? { channel: process.env.CHROMIUM_CHANNEL }
      : {}),
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
});
try {
  const page = await browser.newPage({ reducedMotion: 'reduce' });
  const requests = [];
  let failed = false, round = 0, submitted = false, hinted = false;
  function mission() {
    return {
      id: 'assignment-' + round,
      challenge: {
        story: 'ساعد لُبنى تكتشف الدليل!',
        instructions: round ? 'هذه مجموعة صور مختلفة.' : 'أي مجموعة أمثلتها متوازنة؟',
        difficulty: round ? 2 : 1,
        mode: round ? 'followup' : 'guided',
        parts: [{
          id: 'decision', type: 'single', label: 'اختر مجموعة',
          options: [{ id: 'o0', label: 'صور متوازنة' }, { id: 'o1', label: 'صور غير متوازنة' }],
        }],
        hint_available: !round, illustrative: true,
      },
      source: 'authored', fallback: true,
      instruction: { message_ar: 'شوف الدليل قبل الاختيار.' },
      hint: hinted ? 'عد الصور في كل فئة.' : null,
      last_attempt: submitted ? { score: 1, maximum: 1, correct: true, feedback: 'العدد متساوٍ.' } : null,
    };
  }
  await page.exposeFunction('sendToTestHost', async message => {
    requests.push(message.action);
    if (message.action === 'micro-next') {
      assert.equal(message.skill, 't13-class-balance');
      if (!failed) {
        failed = true;
        await new Promise(resolve => setTimeout(resolve, 250));
        throw Error('تعذّر الاتصال. حاول مرة أخرى.');
      }
      if (message.after) { round += 1; submitted = false; hinted = false; }
      return mission();
    }
    if (message.action === 'micro-hint') { hinted = true; return { hint: 'عد الصور في كل فئة.' }; }
    if (message.action === 'micro-attempt') {
      assert.deepEqual(message.answers, { decision: 'o0' });
      submitted = true;
      return mission().last_attempt;
    }
    throw Error('Unexpected bridge command');
  });
  await page.setContent('<iframe title="T03 shell" style="width:100%;height:900px"></iframe>');
  await page.evaluate(url => {
    const iframe = document.querySelector('iframe');
    function attach() {
      const bridge = new MessageChannel();
      const channel = 'test-bridge';
      bridge.port1.onmessage = async ({ data }) => {
        const message = JSON.parse(data);
        const response = { channel, version: 1, id: message.id, type: 'response' };
        try { response.value = await window.sendToTestHost(message); }
        catch { response.error = 'تعذّر الاتصال. حاول مرة أخرى.'; }
        bridge.port1.postMessage(JSON.stringify(response));
      };
      iframe.contentWindow.postMessage(JSON.stringify({
        channel, version: 1, type: 'init',
        value: { worlds: [{ id: 'visual_intelligence', title: 'عالم الرؤية', lessons: [] }],
          microAvailable: true, config: {}, avatar: '', reduced: true },
      }), '*', [bridge.port2]);
    }
    iframe.addEventListener('load', attach);
    iframe.src = url;
  }, origin.href);
  const shell = page.frameLocator('iframe');
  const openChallenges = async () => {
    await shell.getByRole('button', { name: 'تحديات إضافية' }).click();
    await shell.getByLabel('اختر فكرة').selectOption('t13-class-balance');
  };
  await openChallenges();
  let region = shell.getByRole('region', { name: 'مهمّة مع لُبنى' });
  assert.equal(await region.getAttribute('dir'), 'rtl');
  await region.getByRole('button', { name: 'تدرّب أولًا' }).click();
  await region.getByRole('status').getByText('لُبنى تجهّز مهمّتك…').waitFor();
  await region.getByRole('alert').getByText('تعذّر الاتصال. حاول مرة أخرى.').waitFor();
  await region.getByRole('button', { name: 'تدرّب أولًا' }).click();
  await region.getByText('ساعد لُبنى تكتشف الدليل!').waitFor();
  await region.getByText('هذه مهمّة من بنك لَبِنة.').waitFor();
  await region.getByRole('button', { name: 'أحتاج تلميحًا' }).click();
  await region.getByRole('status').getByText('عد الصور في كل فئة.').waitFor();
  await region.getByRole('radio', { name: 'صور متوازنة', exact: true }).press('Space');
  await region.getByRole('button', { name: 'تحقّق من اختياري' }).press('Enter');
  await region.getByText('العدد متساوٍ.').waitFor();
  // Remounting the shell restores the persisted host response.
  await page.locator('iframe').evaluate((iframe, url) => { iframe.src = url + '?resume=1'; }, origin.href);
  await openChallenges();
  region = shell.getByRole('region', { name: 'مهمّة مع لُبنى' });
  await region.getByRole('button', { name: 'افتح المهمة' }).click();
  await region.getByText('العدد متساوٍ.').waitFor();
  await region.getByRole('button', { name: 'مهمّة جديدة' }).click();
  await region.getByText('هذه مجموعة صور مختلفة.').waitFor();
  assert.equal(await region.getByRole('button', { name: 'أحتاج تلميحًا' }).count(), 0);
  assert.deepEqual(requests, ['micro-next', 'micro-next', 'micro-hint', 'micro-attempt', 'micro-next', 'micro-next']);
  console.log('PASS RTL, character dialogue, failed request/retry, fallback, keyboard grading, hints, resume and fresh mission.');
} finally {
  await browser.close();
}
