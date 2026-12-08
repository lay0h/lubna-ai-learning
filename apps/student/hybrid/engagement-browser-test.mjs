import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const baseURL = new URL(process.env.LABNA_T14_TEST_URL ?? 'http://127.0.0.1:8014/');
assert.equal(baseURL.hostname, '127.0.0.1');
const api = '/v1/schools/synthetic-preview';
const headers = { Origin: baseURL.origin, 'X-Lubna-Session': 'cookie' };

function credentials(path) {
  return readFile(path, 'utf8').then(raw => JSON.parse(raw.replace(/^\uFEFF/, '')));
}

async function onboard(context) {
  const profile = await context.request.get(api + '/me/student-profile', { headers });
  assert.equal(profile.status(), 200);
  if ((await profile.json()).onboarding_completed_at) return;
  const response = await context.request.put(api + '/me/student-profile/onboarding', {
    headers: { ...headers, 'If-Match': profile.headers().etag },
    data: {
      avatar: { body: '#ffffff', light: '#c7cdd6', eye: '#252039', visor: '#ffffff', accessories: ['flower'], fly: false },
      interests: ['science'], preferred_activity: null,
    },
  });
  assert.equal(response.status(), 200);
}

async function openPage(context) {
  if (process.env.LABNA_T14_TEST_LIGHT_RENDERER === 'true') {
    await context.route('**/assets/assets/entry_mascot.html', route => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><html lang="ar"><title>مجسّم لَبِنة</title></html>',
    }));
  }
  const page = await context.newPage();
  page.setDefaultTimeout(40_000);
  await page.goto('/');
  const ui = page.frameLocator('iframe[title="رحلة لَبِنة"]');
  const button = name => ui.getByRole('button', { name, exact: true });
  const world = index => ui.locator(`.trail li[data-island="${index}"] button`).click();
  const start = ui.locator('[data-unit-start]');
  const back = async () => {
    const refreshed = page.waitForResponse(response => response.url().endsWith('/learning/worlds') && response.ok());
    await button('رجوع للعالم').press('Enter');
    await refreshed;
  };
  await ui.locator('.trail').waitFor();
  return { page, ui, button, world, start, back };
}

const browser = await chromium.launch({
  channel: 'msedge',
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--use-fake-device-for-media-stream'],
});

async function verifySupport() {
  const context = await browser.newContext({ baseURL: baseURL.href, viewport: { width: 820, height: 1180 } });
  const invite = await credentials(process.env.LABNA_T14_ENROLLMENT_FIXTURE);
  const name = 't14-browser-' + randomUUID().slice(0, 8);
  const created = await context.request.post(api + '/auth/student/register', {
    headers,
    data: { username: name, password: `${randomUUID()}!aZ`, classroom_code: invite.code },
  });
  assert.equal(created.status(), 201);
  await onboard(context);
  const worlds = await context.request.get(api + '/learning/worlds', { headers });
  assert.equal(worlds.status(), 200);
  assert.equal((await worlds.json()).engagementResearch, undefined);

  const { page, ui, button, world, start, back } = await openPage(context);
  const requests = [];
  page.on('request', request => requests.push(request));
  const support = button('أبي مساعدة');
  assert.equal(await support.count(), 0);
  assert.equal(await button('السماح بالكاميرا').count(), 0);
  for (const index of [0, 1, 2, 3, 4]) {
    await world(index);
    await start.waitFor();
    assert.equal(await support.count(), 0);
    await start.press('Enter');
    await support.waitFor();
    assert.equal(await button('السماح بالكاميرا').count(), 0);
    console.log(`PASS lesson-start support gate in world ${index + 1}`);
    if (index !== 0) {
      await support.press('Enter');
      await button('نكمل').press('Enter');
      await back();
      continue;
    }

    await button('نجرب مع بعض').press('Enter');
    const card = ui.locator('.da01-practice-grid button').first();
    await card.click();
    assert.equal(await card.getAttribute('aria-pressed'), 'true');
    const dialog = ui.getByRole('dialog');
    const boundary = requests.length;
    await support.press('Enter');
    assert.ok((await dialog.getByRole('heading').textContent()).includes(name));
    assert.equal(await dialog.evaluate(element => element.matches(':modal')), true);
    await dialog.evaluate(element => Promise.all(element.getAnimations().map(animation => animation.finished)));
    const placement = await dialog.boundingBox();
    assert.equal(Math.round(placement.y), 0);
    assert.equal(Math.round(placement.width), 820);
    assert.equal(await card.evaluate(element => {
      const rect = element.getBoundingClientRect();
      return element.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
    }), false);
    const breakButton = button('ناخذ بريك');
    assert.equal(await breakButton.evaluate(element => {
      const rect = element.getBoundingClientRect();
      return element.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
    }), true);
    await breakButton.press('Enter');
    await dialog.getByRole('heading', { name: 'خذ راحتك. أنا هنا إذا ودّك تكمل.' }).waitFor();
    await button('نكمل الدرس').press('Enter');
    assert.equal(await card.getAttribute('aria-pressed'), 'true');
    assert.equal(await support.evaluate(element => document.activeElement === element), true);
    await support.press('Enter');
    await button('نلعب شوي').press('Enter');
    const board = dialog.getByRole('group', { name: 'لوحة إكس أو' });
    await board.getByRole('button').first().press('Enter');
    assert.equal(await board.locator('[data-mark="X"]').count(), 1);
    assert.equal(await board.locator('[data-mark="O"]').count(), 1);
    await button('جولة ثانية').press('Enter');
    assert.equal(await board.locator('[data-mark]').count(), 0);
    await button('إغلاق المساندة').press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    assert.equal(await card.getAttribute('aria-pressed'), 'true');
    assert.equal(requests.slice(boundary).filter(req => new URL(req.url()).pathname.startsWith('/v1/')).length, 0);
    await back();
  }
  assert.equal(requests.some(req => req.url().includes('/t14-runtime/')), false);
  await context.close();
  console.log('PASS signed-in support across all five worlds, Arabic name, modal layering, focus, exact lesson state and no support API calls');
}

async function verifyResearchCamera() {
  const research = await credentials(process.env.LABNA_T14_RESEARCH_FIXTURE);
  const phone = await browser.newContext({ baseURL: baseURL.href, viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  await phone.grantPermissions(['camera']);
  const signIn = await phone.request.post(api + '/auth/session', {
    headers, data: { role: 'student', username: research.username, password: research.password },
  });
  assert.equal(signIn.status(), 200);
  await onboard(phone);
  assert.equal((await (await phone.request.get(api + '/learning/worlds', { headers })).json()).engagementResearch, true);
  let resumeCheckpoint = false;
  await phone.route('**/learning/lessons/how-ai-sees/start', async route => {
    const response = await route.fetch();
    if (!response.ok()) {
      await route.fulfill({ response });
      return;
    }
    // Exercise both entry paths while preserving the research account's saved checkpoint.
    const progress = await response.json();
    const scene = progress.vision.screens[resumeCheckpoint ? 1 : 0].id;
    await route.fulfill({ response, json: { ...progress, scene, tried: [] } });
  });
  await phone.addInitScript(() => {
    if (window.top !== window) return;
    const getUserMedia = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    window.t14TestStreams = [];
    navigator.mediaDevices.getUserMedia = async constraints => {
      const stream = await getUserMedia(constraints);
      window.t14TestStreams.push(stream);
      return stream;
    };
    let factory;
    Object.defineProperty(window, 'labnaCreateResearchCamera', {
      configurable: true,
      get: () => factory,
      set: create => {
        factory = notify => {
          window.t14TestTrigger = () => notify('trigger');
          return create(notify);
        };
      },
    });
  });
  const live = await openPage(phone);
  const writes = [];
  const researchFiles = [];
  live.page.on('request', req => {
    if (req.url().includes('/t14-runtime/')) researchFiles.push(req);
    if (!['GET', 'HEAD', 'OPTIONS'].includes(req.method())) writes.push(req);
  });
  const optIn = live.button('السماح بالكاميرا');
  const optOut = live.button('إيقاف الكاميرا');
  const cameraButtonGroup = live.ui.locator('.bar-actions');
  await cameraButtonGroup.getByRole('button', { name: 'خزانتي', exact: true }).waitFor();
  await cameraButtonGroup.getByRole('button', { name: 'إنجازاتي', exact: true }).waitFor();
  await optIn.waitFor();
  assert.equal(await cameraButtonGroup.getByRole('button').evaluateAll(buttons => buttons.every(button => {
    const { left, right } = button.getBoundingClientRect();
    return left >= 0 && right <= window.innerWidth;
  })), true);
  assert.equal(await optOut.count(), 0);
  await optIn.press('Enter');
  await optOut.waitFor();
  await live.ui.getByText('تشتغل الكاميرا بعد ما تبدأ الدرس.', { exact: true }).waitFor();
  assert.equal(await live.page.evaluate(() => window.t14TestStreams.length), 0);
  assert.equal(researchFiles.length, 0);
  await optOut.press('Enter');
  await optIn.press('Enter');
  await live.world(1);
  await live.start.waitFor();
  await optOut.waitFor();
  assert.equal(await live.page.evaluate(() => window.t14TestStreams.length), 0);
  assert.equal(researchFiles.length, 0);
  await live.start.press('Enter');
  const streaming = live.ui.getByText('الكاميرا شغّالة للبحث المحلي.');
  await streaming.waitFor({ timeout: 60_000 });
  console.log('PASS consented browser capture and MediaPipe model startup');
  const activeTrack = () => window.t14TestStreams.some(stream => stream.getTracks().some(track => track.readyState === 'live'));
  assert.equal(await live.page.evaluate(activeTrack), true);
  assert.ok(researchFiles.some(req => req.url().endsWith('/face_landmarker.task')));
  await live.page.evaluate(() => window.t14TestTrigger());
  const modal = live.ui.getByRole('dialog');
  await modal.waitFor();
  assert.equal(await modal.evaluate(element => getComputedStyle(element).animationName), 'none');
  await live.page.waitForFunction(test => !window.t14TestStreams.some(stream => stream.getTracks().some(track => track.readyState === test)), 'live');
  await live.button('نلعب شوي').press('Enter');
  assert.equal(await live.page.evaluate(activeTrack), false);
  await live.button('نكمل الدرس').press('Enter');
  await live.page.waitForFunction(activeTrack);
  await live.page.evaluate(() => window.t14TestTrigger());
  await modal.waitFor({ state: 'hidden' });
  const cdp = await phone.newCDPSession(live.page);
  const { targetInfo } = await cdp.send('Target.getTargetInfo');
  const setPermission = setting => cdp.send('Browser.setPermission', {
    permission: { name: 'camera' }, setting, origin: baseURL.origin,
    browserContextId: targetInfo.browserContextId,
  });
  await setPermission('denied');
  await live.ui.getByText('توقفت الكاميرا.', { exact: true }).waitFor();
  assert.equal(await live.page.evaluate(activeTrack), false);
  await optIn.press('Enter');
  await live.ui.getByText('اسمح بالكاميرا من أذونات الموقع بجانب عنوان الصفحة، ثم جرّب مرة ثانية.', { exact: true }).waitFor();
  assert.equal(await live.page.evaluate(activeTrack), false);
  await setPermission('granted');
  await optIn.press('Enter');
  await streaming.waitFor();
  await live.back();
  await live.ui.locator('.trail').waitFor();
  assert.equal(await live.page.evaluate(activeTrack), false);
  resumeCheckpoint = true;
  await live.world(1);
  const startResumedCamera = live.button('شغّل الكاميرا لهالدرس');
  await startResumedCamera.waitFor();
  assert.equal(await live.start.count(), 0);
  assert.equal(await live.page.evaluate(activeTrack), false);
  await startResumedCamera.press('Enter');
  await streaming.waitFor();
  assert.equal(await live.page.evaluate(activeTrack), true);
  await optOut.press('Enter');
  await optIn.waitFor();
  await live.page.waitForFunction(() => window.t14TestStreams.every(stream => stream.getTracks().every(track => track.readyState === 'ended')));
  assert.ok(researchFiles.every(req => new URL(req.url()).origin === baseURL.origin && req.method() === 'GET' && !req.postData()));
  assert.ok(writes.length > 0);
  for (const request of writes) {
    const { origin, pathname } = new URL(request.url());
    assert.equal(origin, baseURL.origin);
    assert.ok(
      (request.method() === 'POST' && pathname === api + '/learning/lessons/how-ai-sees/start' && !request.postData()) ||
      (request.method() === 'PATCH' && pathname.startsWith(api + '/learning/progress/') && pathname.endsWith('/checkpoint') &&
        Object.keys(request.postDataJSON()).every(key => ['revision', 'scene'].includes(key))),
      'Camera testing issued a write outside the ordinary lesson start and checkpoint contract.',
    );
  }
  await phone.close();
  console.log('PASS camera access on fresh and resumed lessons, explicit Start, permission guidance, revocation, track cleanup and local MediaPipe');
}

try {
  if (!process.argv.includes('--camera-only')) await verifySupport();
  await verifyResearchCamera();
} finally {
  await browser.close();
}
