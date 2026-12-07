import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdir, readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';
import { loadCompanionDocument } from './companion-document.mjs';

const folder = new URL('../../../design/hybrid-prototype/', import.meta.url);
const assets = new URL('../assets/', import.meta.url);
const document = await readFile(new URL('worlds/hybrid_experience.html', assets), 'utf8');
const avatar = await loadCompanionDocument();
const { worlds } = JSON.parse(await readFile(new URL('learning_preview.json', assets), 'utf8'));
const release = JSON.parse(await readFile(new URL('../../../curriculum/grade-4/release-1.0.0.json', import.meta.url), 'utf8'));
const lesson = release.lessons['ai-around-me'];
worlds[0].lessons[0].state = 'available';
worlds[0].lessons[0].playable = true;
const { dialogue, prompt } = lesson.scenes[0];

async function verifyCompanion(view) {
  const companion = view.frameLocator('.companion').locator('html[data-model="ready"]');
  await companion.waitFor();
  const appearance = await companion.evaluate(() => ({
    tints: [paint[3], paint[7], paint[11], paint[15]],
    accessories: selectedAccessories,
  }));
  assert.deepEqual(appearance, { tints: [1, 1, 1, 1], accessories: ['flower'] });
}

const server = createServer((req, res) => {
  if (req.url !== '/') { res.writeHead(404).end(); return; }
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.end('<meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}iframe{border:0;width:100vw;height:100vh;display:block}</style><iframe sandbox="allow-scripts" title="LABNA"></iframe>');
});
server.listen(0, '127.0.0.1');
await once(server, 'listening');
let browser;
try {
  browser = await chromium.launch({
    channel: 'msedge',
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  await mkdir(folder, { recursive: true });
  const sizes = [
    ['phone-small', 320, 640], ['phone', 390, 844], ['ipad-portrait', 820, 1180],
    ['ipad-landscape', 1180, 820], ['desktop', 1440, 900],
  ];
  for (const [name, width, height] of sizes) {
    const page = await browser.newPage({ viewport: { width, height }, reducedMotion: 'reduce' });
    const failures = [];
    page.on('pageerror', error => failures.push(error.message));
    page.on('console', message => {
      if (message.type() === 'error' && message.text().includes('Content Security Policy')) failures.push(message.text());
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.evaluate(({ documentText, avatar, worlds, width, lesson, dialogue, prompt }) => {
      const frame = document.querySelector('iframe');
      const channel = 'test-fixture-channel';
      const bridge = new MessageChannel();
      const send = data => bridge.port1.postMessage(JSON.stringify(data));
      window.received = [];
      const tried = new Set(), correct = new Set();
      let scene = 'intro';
      const progress = () => ({
        release: '1.0.0', scene, lesson: {
          adapter: lesson.adapter, activity: lesson.activity, title: lesson.title,
          objective: lesson.objective, options: lesson.options, instructions: lesson.instructions,
          note: lesson.note, scenes: [{ id: 'intro', dialogue, prompt }, { id: 'practice', activity: lesson.activity }],
          items: lesson.items.map(({ id, prompt }) => ({ id, prompt, hintCount: 1 })),
        },
        evidenceKind: 'activity', activityCompleted: tried.size === lesson.items.length,
        itemState: Object.fromEntries([...tried].map(id => [id, { attempts: 1, hints: [] }])),
        tried: [...tried], correct: [...correct], mastery: correct.size >= lesson.threshold,
      });
      frame.onload = () => frame.contentWindow.postMessage(JSON.stringify({ type: 'init', version: 1, channel, value: {
        worlds, avatar, config: { body: '#f3b7c8', light: '#ffc9a0', eye: '#a6e1ce', visor: '#53bdb0', accessories: ['flower'] },
        reduced: true,
      } }), '*', [bridge.port2]);
      bridge.port1.onmessage = event => {
        const data = JSON.parse(event.data);
        if (data.channel !== channel) return;
        window.received.push(data);
        let value;
        if (data.action === 'start') value = progress();
        if (data.action === 'checkpoint') { scene = data.scene; value = progress(); }
        if (data.action === 'worlds') value = worlds;
        if (data.action === 'answer') {
          const item = lesson.items.find(entry => entry.id === data.item);
          const correctAnswer = item.answer === data.choice;
          tried.add(item.id);
          if (correctAnswer) correct.add(item.id);
          value = { answer: data.choice, correct: correctAnswer, feedback: correctAnswer ? item.success : item.hint, progress: progress() };
        }
        send({ type: 'response', version: 1, channel, id: data.id, value });
      };
      frame.srcdoc = documentText;
    }, { documentText: document, avatar, worlds, width, lesson, dialogue, prompt });
    const ui = page.frameLocator('iframe').first();
    await ui.getByRole('heading', { name: 'رحلة لَبِنة' }).waitFor();
    if (name === 'phone') await verifyCompanion(ui);
    assert.equal(await ui.locator('html').getAttribute('dir'), 'rtl');
    const bounds = await ui.locator('.trail li').evaluateAll(views => views.map(node => {
      const { left, right, top, bottom } = node.getBoundingClientRect();
      return { left, right, top, bottom };
    }));
    assert.equal(bounds.length, 5);
    assert(bounds.every(element => element.left >= -1 && element.right <= width + 1), name + ' horizontal overflow');
    assert(bounds[4].top < bounds[0].top, 'Learning trail must ascend');
    await page.screenshot({ path: fileURLToPath(new URL(`${name}-worlds.png`, folder)) });
    const world = ui.getByRole('button', { name: /عالم الاكتشاف/ });
    await world.focus();
    await page.keyboard.press('Enter');
    await ui.getByRole('heading', { name: 'عالم الاكتشاف' }).waitFor();
    assert.equal(await ui.locator('.steps button:disabled').count(), 3);
    assert.equal(await ui.locator('.discovery-launch').count(), 0, 'The normal journey has no developer bypass.');
    assert.equal(await ui.locator('.station-prop').count(), worlds[0].lessons.length);
    await page.screenshot({ path: fileURLToPath(new URL(`${name}-roadmap.png`, folder)) });
    if (name === 'phone' || name === 'ipad-portrait') {
      await ui.locator('.steps button').first().click();
      await ui.getByText(dialogue).waitFor();
      if (name === 'phone') await verifyCompanion(ui);
      await ui.getByRole('button', { name: 'ابدأ التحدي' }).click();
      const questions = ui.locator('.question');
      await questions.first().waitFor();
      assert.equal(await questions.count(), 8);
      const first = lesson.items[0];
      await questions.first().locator(`[data-id="${first.answer === 'ai' ? 'not-ai' : 'ai'}"]`).click();
      await questions.first().getByText(first.hint, { exact: false }).waitFor();
      for (const [i, item] of lesson.items.entries()) {
        await questions.nth(i).locator(`[data-id="${item.answer}"]`).click();
        await questions.nth(i).getByText(item.success, { exact: false }).waitFor();
      }
      await ui.getByRole('button', { name: 'أنهيت النشاط' }).click();
      await ui.getByText('أحسنت! أجبت 8 من 8 إجابات صحيحة.').waitFor();
      assert.equal(await page.evaluate(() => window.received.filter(m => m.action === 'answer').length), 9);
      await ui.locator('.crumbs button').click();
      await ui.locator('.steps button').first().click();
      await ui.getByText('✓ إجابة صحيحة محفوظة').first().waitFor();
      await page.screenshot({ path: fileURLToPath(new URL(`${name}-activity.png`, folder)) });
    }
    if (name === 'desktop') {
      for (const entry of worlds.slice(1)) {
        await ui.getByRole('button', { name: 'رجوع', exact: true }).click();
        await ui.locator('.world-button').filter({ hasText: entry.title }).click();
        await ui.getByRole('heading', { name: entry.title, exact: true }).waitFor();
        const stations = ui.locator('.station-prop');
        assert.equal(await stations.count(), entry.lessons.length);
        assert(new Set(await stations.evaluateAll(icons => icons.map(icon => icon.dataset.shape))).size > 1);
        await page.screenshot({ path: fileURLToPath(new URL(`desktop-${entry.id}.png`, folder)) });
      }
    }
    assert.deepEqual(failures, [], name);
    await page.close();
    console.log(`PASS ${name} · ${width}×${height}`);
  }
} finally {
  await browser?.close();
  server.close();
}
