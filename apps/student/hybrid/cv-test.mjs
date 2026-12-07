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
  const actions = [];
  let pollCount = 0;
  let runCount = 0;
  const runIds = ['00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'];
  const selectedByRun = new Map();
  const classes = ['cat', 'dog', 'horse'];
  const assets = classes.map((className, classIndex) => ({
    class_name: className,
    available_count: 56,
    assets: Array.from({ length: 20 }, (_, index) => ({
      asset_id: (classIndex * 100 + index + 1).toString(16).padStart(24, '0'),
      sample_number: index + 1,
    })),
  }));
  const manifest = 'fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e';
  const testSplit = 'ab'.repeat(32);

  await page.exposeFunction('sendToCVHost', async message => {
    actions.push(message.action);
    if (message.action === 'cv-catalog') {
      assert.equal(message.category, 'animals');
      return {
        dataset_id: 'lubna-interest-collections',
        dataset_version: '2.0.0-candidate',
        manifest_sha256: manifest,
        category_id: 'animals',
        images_per_class: 10,
        max_images_per_class: 20,
        classes: assets,
      };
    }
    if (message.action === 'cv-start') {
      runCount += 1;
      const payload = message.payload;
      assert.equal(payload.dataset_id, 'lubna-interest-collections');
      assert.equal(payload.dataset_version, '2.0.0-candidate');
      assert.equal(payload.manifest_sha256, manifest);
      assert.equal(payload.category_id, 'animals');
      assert.equal(payload.selection_mode, runCount === 1 ? 'balanced' : 'class_balance_experiment');
      assert.equal(payload.selected_asset_ids.length, runCount === 1 ? 30 : 29);
      assert.equal(new Set(payload.selected_asset_ids).size, payload.selected_asset_ids.length);
      for (const [index, group] of assets.entries()) {
        const expected = runCount === 1 ? 10 : (index === 1 ? 9 : 10);
        assert.equal(payload.selected_asset_ids.filter(id =>
          group.assets.some(asset => asset.asset_id === id)).length, expected);
      }
      selectedByRun.set(runIds[runCount - 1], payload.selected_asset_ids);
      return {
        run_id: runIds[runCount - 1],
        status: 'queued', stage: 'queued', progress: 0, selected_count: payload.selected_asset_ids.length,
        selection_mode: runCount === 1 ? 'balanced' : 'class_balance_experiment',
      };
    }
    if (message.action === 'cv-poll') {
      pollCount += 1;
      if (pollCount % 2 === 1) {
        return {
          run_id: message.runId,
          status: 'running', stage: 'extracting_training_features', progress: 35,
          selected_count: selectedByRun.get(message.runId).length,
        };
      }
      return {
        run_id: message.runId,
        status: 'completed', stage: 'completed', progress: 100,
        selected_count: selectedByRun.get(message.runId).length, selection_mode: runCount === 1 ? 'balanced' : 'class_balance_experiment', model_id: 't07-animals-test-model',
      };
    }
    if (message.action === 'cv-result') {
      return {
        run_id: message.runId,
        dataset_id: 'lubna-interest-collections',
        dataset_version: '2.0.0-candidate',
        manifest_sha256: manifest,
        category_id: 'animals',
        selection_mode: runCount === 1 ? 'balanced' : 'class_balance_experiment',
        training_class_counts: runCount === 1
          ? { cat: 10, dog: 10, horse: 10 }
          : { cat: 10, dog: 9, horse: 10 },
        selected_asset_ids: selectedByRun.get(message.runId),
        split_hashes: { validation: 'cd'.repeat(32), test: testSplit },
        model_config: { backbone: 'MobileNetV2' },
        preprocessing: { image_size: [224, 224] },
        model_id: 't07-animals-test-model-' + message.runId.slice(-1),
        test_split_sha256: testSplit,
        test_evaluated: true,
        student_mastery_emitted: false,
        metrics: { test: { accuracy: 0.91, macro_f1: 0.9, confusion_matrix: [[45, 5], [4, 46]] } },
        predictions: [
          { asset_id: '000000000000000000000001', actual_label: 'cat', predicted_label: 'dog', confidence: 0.72, correct: false },
        ],
      };
    }
    if (message.action === 'cv-compare') {
      assert.equal(message.payload.v1_run_id, runIds[0]);
      assert.equal(message.payload.v2_run_id, runIds[1]);
      assert.equal(message.payload.change_type, 'class_balance');
      assert.ok(message.payload.rationale.length >= 8);
      return {
        comparable: true,
        comparison_reasons: [],
        metrics: {
          accuracy: { v1: 0.91, v2: 0.93, delta: 0.02, status: 'higher' },
          macro_f1: { v1: 0.9, v2: 0.91, delta: 0.01, status: 'higher' },
        },
        training_data_change: { added_asset_ids: ['new'], removed_asset_ids: ['old'], v1_class_counts: { cat: 10, dog: 10, horse: 10 }, v2_class_counts: { cat: 10, dog: 9, horse: 10 }, change_type: 'class_balance' },
      };
    }
    throw new Error('Unexpected T07/T08 bridge command: ' + message.action);
  });

  await page.setContent('<iframe title="LUBNA student host" style="width:100%;height:1200px"></iframe>');
  await page.evaluate(url => {
    const iframe = document.querySelector('iframe');
    function attach() {
      const bridge = new MessageChannel();
      const channel = 't07-cv-test';
      bridge.port1.onmessage = async ({ data }) => {
        const message = JSON.parse(data);
        const response = { channel, version: 1, id: message.id, type: 'response' };
        try { response.value = await window.sendToCVHost(message); }
        catch { response.error = 'تعذّر تنفيذ طلب T07.'; }
        bridge.port1.postMessage(JSON.stringify(response));
      };
      iframe.contentWindow.postMessage(JSON.stringify({
        channel, version: 1, type: 'init',
        value: {
          worlds: [{ id: 'visual_intelligence', title: 'عالم الرؤية', lessons: [] }],
          initialWorld: 'visual_intelligence',
          config: {}, avatar: '', reduced: true, cvAvailable: true,
        },
      }), '*', [bridge.port2]);
    }
    iframe.addEventListener('load', attach);
    iframe.src = url;
  }, origin.href);

  const shell = page.frameLocator('iframe');
  await shell.getByRole('button', { name: 'فتح مختبر تدريب الصور' }).click();
  await shell.getByText('اختاري عينات التدريب. في الوضع المتوازن اختاري 10 من كل فئة؛ وفي تجربة عدم التوازن اختاري أعدادًا مختلفة. تبقى مجموعتا التحقق والاختبار ثابتتين.').waitFor();
  await shell.locator('.cv-class').first().waitFor();
  for (let index = 0; index < 3; index += 1) {
    const group = shell.locator('.cv-class').nth(index);
    for (let sample = 0; sample < 10; sample += 1) {
      await group.locator('input[type="checkbox"]').nth(sample).check();
    }
  }
  await shell.getByRole('button', { name: 'ابدئي التدريب' }).click();
  // The intermediate stage is intentionally transient; assert it before waiting for completion.
  await shell.getByText('استخراج خصائص صور التدريب').waitFor({ timeout: 10000 });
  try {
    await shell.getByText('نتائج النموذج على صور الاختبار المحجوبة').waitFor({ timeout: 10000 });
  } catch (error) {
    console.error('T07 bridge actions:', JSON.stringify(actions));
    console.error('T07 panel text:', await shell.locator('body').innerText());
    throw error;
  }
  await shell.getByText('t07-animals-test-model', { exact: false }).waitFor();
  await shell.getByText(testSplit, { exact: false }).waitFor();
  await shell.getByRole('heading', { name: 'اختبري فهمك بمهمّة جديدة' }).waitFor();
  await shell.getByRole('button', { name: 'تسميات الصور' }).waitFor();
  const predictionSkill = shell.getByRole('button', { name: 'أخطاء التوقع' });
  await predictionSkill.click();
  assert.equal(await predictionSkill.getAttribute('aria-pressed'), 'true');
  await shell.getByRole('button', { name: 'تجربة تدريب جديدة' }).click();
  await shell.getByLabel('وضع اختيار البيانات').selectOption('class_balance_experiment');
  for (let index = 0; index < 3; index += 1) {
    const group = shell.locator('.cv-class').nth(index);
    const sampleCount = index === 1 ? 9 : 10;
    for (let sample = 0; sample < sampleCount; sample += 1) {
      await group.locator('input[type="checkbox"]').nth(sample).check();
    }
  }
  await shell.getByRole('button', { name: 'ابدئي التدريب' }).click();
  await shell.getByText('نتائج النموذج على صور الاختبار المحجوبة').waitFor({ timeout: 10000 });
  await shell.getByRole('heading', { name: 'قارني نسختين من النموذج' }).waitFor();
  await shell.getByLabel('ما التغيير الذي أجريته على بيانات التدريب؟').fill('استبدلت عينات متشابهة بعينات تدريب مختلفة.');
  await shell.getByRole('button', { name: 'قارن النسختين' }).click();
  await shell.getByText('المقارنة قابلة للمقارنة').waitFor();
  assert.deepEqual(actions, [
    'cv-catalog', 'cv-start', 'cv-poll', 'cv-poll', 'cv-result',
    'cv-start', 'cv-poll', 'cv-poll', 'cv-result', 'cv-compare',
  ]);
  console.log('PASS T07 balanced training, T08 imbalanced retraining, fixed-split comparison, rationale and metric rendering.');
} finally {
  await browser.close();
}
