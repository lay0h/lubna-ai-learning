import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

const site = 'https://labna-camera.example.test';
const prefix = '/v1/schools/synthetic-render/learning/t14-research/';
const distribution = process.env.LABNA_T14_TEST_DISTRIBUTION;
const model = process.env.LABNA_T14_TEST_MODEL;
assert.ok(distribution && model, 'Provide the pinned Tasks Vision package and Face Landmarker file.');
const packageInfo = JSON.parse(await readFile(join(distribution, 'package.json'), 'utf8'));
assert.equal(packageInfo.name, '@mediapipe/tasks-vision');
assert.equal(packageInfo.version, '0.10.21');
assert.equal(createHash('sha256').update(await readFile(model)).digest('hex'),
  '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff');

const source = new URL('../../../ai/engagement/', import.meta.url);
const files = new Map([
  ['camera-host.mjs', [new URL('camera-host.mjs', source), 'text/javascript']],
  ['engagement-policy.mjs', [new URL('engagement-policy.mjs', source), 'text/javascript']],
  ['support-suggestion.mjs', [new URL('support-suggestion.mjs', source), 'text/javascript']],
  ['vision_bundle.mjs', [join(distribution, 'vision_bundle.mjs'), 'text/javascript']],
  ['face_landmarker.task', [model, 'application/octet-stream']],
]);
for (const name of ['vision_wasm_internal', 'vision_wasm_nosimd_internal']) {
  files.set(`wasm/${name}.js`, [join(distribution, 'wasm', name + '.js'), 'text/javascript']);
  files.set(`wasm/${name}.wasm`, [join(distribution, 'wasm', name + '.wasm'), 'application/wasm']);
}

const html = `<!doctype html>
<meta charset="utf-8">
<button id="consent">Enable</button>
<button id="start">Start</button>
<button id="pause">Pause</button>
<button id="resume">Resume</button>
<button id="leave">Leave</button>
<script type="module">
  window.cameraEvents = [];
  window.streams = [];
  const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  window.captureCalls = 0;
  navigator.mediaDevices.getUserMedia = async constraints => {
    window.captureCalls += 1;
    const stream = await capture(constraints);
    streams.push(stream);
    return stream;
  };
  let consent = false;
  let camera;
  document.querySelector('#consent').onclick = () => { consent = true; };
  document.querySelector('#start').onclick = async () => {
    if (!consent) return;
    const { createResearchCamera } = await import('${prefix}camera-host.mjs');
    camera ??= createResearchCamera(event => cameraEvents.push(event));
    await camera.enable();
  };
  document.querySelector('#pause').onclick = () => camera?.pause();
  document.querySelector('#resume').onclick = () => camera?.resume();
  document.querySelector('#leave').onclick = () => camera?.dispose();
</script>`;

const browser = await chromium.launch({
  channel: 'msedge',
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--use-fake-device-for-media-stream'],
});
const activeTrack = () => window.streams.some(stream => stream.getTracks().some(track => track.readyState === 'live'));

async function fixture(policy) {
  const context = await browser.newContext({ baseURL: site, viewport: { width: 390, height: 844 } });
  await context.grantPermissions(['camera'], { origin: site });
  const fetched = [];
  await context.route('**/*', async route => {
    const request = route.request();
    const url = new URL(request.url());
    assert.equal(url.origin, site);
    assert.equal(request.method(), 'GET');
    assert.equal(request.postData(), null);
    if (url.pathname === '/') {
      return route.fulfill({
        contentType: 'text/html',
        headers: { 'Permissions-Policy': `camera=(${policy}), microphone=()` },
        body: html,
      });
    }
    const asset = url.pathname.startsWith(prefix) && files.get(url.pathname.slice(prefix.length));
    if (!asset || policy !== 'self') return route.fulfill({ status: 404 });
    fetched.push(url.pathname);
    const [path, contentType] = asset;
    return route.fulfill({
      contentType,
      headers: { 'Cross-Origin-Resource-Policy': 'same-origin', 'X-Content-Type-Options': 'nosniff' },
      body: await readFile(path),
    });
  });
  const page = await context.newPage();
  page.setDefaultTimeout(45_000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text());
  });
  await page.goto('/');
  assert.equal(await page.evaluate(() => window.isSecureContext), true);
  return { context, page, fetched, errors };
}

try {
  const off = await fixture('');
  assert.equal(await off.page.evaluate(() => document.featurePolicy.allowsFeature('camera')), false);
  assert.equal(await off.page.evaluate(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      stream.getTracks().forEach(track => track.stop());
      return 'unexpected capture';
    } catch (error) {
      return error.name;
    }
  }), 'NotAllowedError');
  assert.equal(off.fetched.length, 0);
  await off.context.close();

  const on = await fixture('self');
  assert.equal(await on.page.evaluate(() => document.featurePolicy.allowsFeature('camera')), true);
  await on.page.locator('#consent').click();
  assert.equal(await on.page.evaluate(activeTrack), false);
  assert.equal(on.fetched.length, 0);
  await on.page.locator('#start').click();
  try {
    await on.page.waitForFunction(() => window.cameraEvents.length > 0, null, { timeout: 15_000 });
  } catch (error) {
    const state = await on.page.evaluate(() => ({
      captureCalls: window.captureCalls,
      streams: window.streams.length,
      hidden: document.hidden,
    }));
    throw new Error(JSON.stringify({ state, fetched: on.fetched, errors: on.errors }), { cause: error });
  }
  const activation = await on.page.evaluate(() => window.cameraEvents[0]);
  assert.equal(activation, 'active', JSON.stringify({ fetched: on.fetched, errors: on.errors }));
  assert.ok(on.fetched.some(path => path.endsWith('/face_landmarker.task')));
  assert.equal(await on.page.evaluate(activeTrack), true);
  await on.page.locator('#pause').click();
  await on.page.waitForFunction(() => window.streams.every(stream =>
    stream.getTracks().every(track => track.readyState === 'ended')));
  await on.page.locator('#resume').click();
  await on.page.waitForFunction(activeTrack);
  const cdp = await on.context.newCDPSession(on.page);
  const { targetInfo } = await cdp.send('Target.getTargetInfo');
  await cdp.send('Browser.setPermission', {
    permission: { name: 'camera' }, setting: 'denied', origin: site,
    browserContextId: targetInfo.browserContextId,
  });
  await on.page.waitForFunction(() => window.cameraEvents.includes('revoked'));
  assert.equal(await on.page.evaluate(activeTrack), false);
  await on.page.locator('#start').click();
  await on.page.waitForFunction(() => window.cameraEvents.includes('permission-denied'));
  assert.equal(await on.page.evaluate(activeTrack), false);
  await on.page.locator('#leave').click();
  await on.context.close();
  console.log('PASS hosted HTTPS camera policy, consent, real MediaPipe startup, pause, resume, denial, revocation, and no uploads.');
} finally {
  await browser.close();
}
