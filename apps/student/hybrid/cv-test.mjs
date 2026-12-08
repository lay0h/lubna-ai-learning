import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const origin = new URL(process.env.LUBNA_T15_TEST_ORIGIN ?? 'http://127.0.0.1:4391/');
assert.equal(origin.hostname, '127.0.0.1');
const browser = await chromium.launch({
  ...(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH }
    : process.env.CHROMIUM_CHANNEL ? { channel: process.env.CHROMIUM_CHANNEL } : {}),
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
});
const manifest = 'fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e';
const ids = ['00000000-0000-4000-8000-000000000007', '00000000-0000-4000-8000-000000000008'];
const comparisonId = '00000000-0000-4000-8000-000000000009';
const classes = ['cat', 'dog', 'horse'].map((name, classIndex) => ({
  class_name: name,
  assets: Array.from({ length: 12 }, (_, i) => ({
    asset_id: (classIndex * 100 + i + 1).toString(16).padStart(24, '0'),
    sample_number: i + 1,
  })),
}));
const runs = new Map();
let station = 'training';

function progress(scene) {
  return {
    release: '1.0.0', scene, tried: [], correct: [], itemState: {}, evidenceKind: 'activity',
    activityCompleted: false, completed: false, mastery: null,
    lesson: {
      activity: station, adapter: 'vision-stations', lab: station, title: 'مختبر الصور',
      cta: 'خلنا نبدأ', scenes: [
        { id: 'intro', dialogue: 'شوف كيف يتعلّم من الصور.' },
        { id: 'experiment', dialogue: 'جرّب الصور.' },
        { id: 'challenge' },
      ],
      items: [{ id: 'ready', prompt: 'وش اكتشفت؟', options: [{ id: 'one', text: 'اختبرناه بصور جديدة' }] }],
    },
  };
}

try {
  const page = await browser.newPage({ viewport: { width: 820, height: 1180 }, reducedMotion: 'reduce' });
  const image = await page.evaluate(() => document.createElement('canvas').toDataURL('image/jpeg').split(',')[1]);
  await page.exposeFunction('sendToCVHost', message => {
    if (message.action === 'start') {
      assert.equal(message.lesson, station);
      return progress('intro');
    }
    if (message.action === 'checkpoint') {
      if (message.scene === 'experiment') return progress('experiment');
      assert.equal(message.scene, 'challenge');
      if (station === 'training') assert.equal(message.runId, ids[0]);
      else assert.equal(message.comparisonId, comparisonId);
      return progress('challenge');
    }
    assert.equal(message.action, 'cv');
    switch (message.op) {
      case 'image':
      case 'error-image': return { media_type: 'image/jpeg', base64: image };
      case 'status': return { available: true, thumbnails: {} };
      case 'history': return { runs: [...runs.values()].map(entry => entry.run) };
      case 'catalog':
        assert.equal(message.category, 'animals');
        return { category_id: 'animals', manifest_sha256: manifest, images_per_class: 10, classes };
      case 'train': {
        const { category, assets, mode, operationId } = message;
        const balanced = station === 'training';
        assert.equal(category, 'animals');
        assert.equal(message.manifest, manifest);
        assert.match(operationId, /^[0-9a-f-]{36}$/);
        assert.equal(mode, balanced ? 'balanced' : 'class_balance_experiment');
        const counts = Object.fromEntries(classes.map(group => [group.class_name,
          group.assets.filter(asset => assets.includes(asset.asset_id)).length]));
        assert.deepEqual(counts, { cat: 10, dog: balanced ? 10 : 9, horse: 10 });
        assert.equal(new Set(assets).size, balanced ? 30 : 29);
        const run = { run_id: ids[runs.size], category_id: category, selection_mode: mode,
          status: 'queued', stage: 'queued', progress: 0 };
        runs.set(run.run_id, { run, counts, assets });
        return run;
      }
      case 'poll': {
        const entry = runs.get(message.runId);
        entry.run = { ...entry.run, ...(entry.run.status === 'queued'
          ? { status: 'running', stage: 'extracting_training_features', progress: 35 }
          : { status: 'completed', stage: 'completed', progress: 100 }) };
        return entry.run;
      }
      case 'result': {
        const entry = runs.get(message.runId);
        assert.equal(entry.run.status, 'completed');
        return { run_id: message.runId, selected_asset_ids: entry.assets, training_class_counts: entry.counts,
          metrics: { test: { accuracy: 0.91, macro_f1: 0.9, classification_report: {} } }, predictions: [] };
      }
      case 'compare':
        assert.equal(message.runId, ids[0]);
        assert.equal(message.alternative, ids[1]);
        return { comparison_id: comparisonId, metrics: { accuracy: { delta: 0.02, status: 'higher' } } };
      default: throw new Error('Unexpected CV bridge command: ' + message.op);
    }
  });

  const frame = page.frameLocator('iframe');
  async function openStation() {
    await page.setContent('<iframe title="LABNA" style="width:100%;height:1000px"></iframe>');
    await page.evaluate(({ url, lesson }) => {
      const iframe = document.querySelector('iframe');
      iframe.addEventListener('load', () => {
        const bridge = new MessageChannel();
        const channel = 'cv-test';
        bridge.port1.onmessage = async ({ data }) => {
          const message = JSON.parse(data);
          const response = { channel, version: 1, id: message.id, type: 'response' };
          try { response.value = await window.sendToCVHost(message); }
          catch (error) { response.error = error.message; }
          bridge.port1.postMessage(JSON.stringify(response));
        };
        iframe.contentWindow.postMessage(JSON.stringify({
          channel, version: 1, type: 'init', value: {
            worlds: [{ id: 'visual_intelligence', title: 'عالم الرؤية', access: 'open',
              lessons: [{ id: lesson, playable: true, state: 'available' }] }],
            config: {}, avatar: '', reduced: true,
          },
        }), '*', [bridge.port2]);
      });
      iframe.src = url;
    }, { url: origin.href, lesson: station });
    await frame.getByRole('button', { name: /عالم الرؤية/ }).click();
    await frame.getByRole('button', { name: 'خلنا نبدأ' }).press('Enter');
    await frame.getByRole('button', { name: 'الحيوانات' }).click();
  }

  await openStation();
  const groups = frame.locator('.cv-class');
  await groups.nth(2).waitFor();
  for (const group of await groups.all()) {
    for (const tile of (await group.locator('.cv-tile').all()).slice(0, 10)) await tile.click();
  }
  await frame.getByRole('button', { name: 'ابدأ التدريب' }).press('Enter');
  await frame.getByText('يقرأ صور التدريب', { exact: true }).waitFor();
  await frame.getByRole('heading', { name: 'نتيجة اختبار النموذج' }).waitFor();
  await frame.getByRole('button', { name: 'روح للتحدّي' }).press('Enter');
  await frame.getByText('وش اكتشفت؟', { exact: true }).first().waitFor();

  station = 'comparison';
  await openStation();
  await frame.getByRole('spinbutton', { name: 'كلب' }).fill('9');
  await frame.getByRole('button', { name: 'درّب بالأعداد الجديدة' }).press('Enter');
  await frame.getByText('النسخة الثانية تعرّفت على صور أكثر في هذي التجربة.').waitFor();
  await frame.getByRole('button', { name: 'روح للتحدّي' }).press('Enter');
  await frame.getByText('وش اكتشفت؟', { exact: true }).first().waitFor();
  assert.equal(runs.size, 2);
  console.log('PASS unified T07/T08 bridge, balanced training, comparison and server proof for both station checkpoints.');
} finally {
  await browser.close();
}
