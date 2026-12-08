const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { setTimeout: wait } = require('node:timers/promises');

async function run(fixture) {
  const { origin, school, code, studentPassword, student } = fixture;
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  assert.match(school, /^synthetic-/);
  const profile = await fs.mkdtemp(path.join(os.tmpdir(), 'lubna-t01-e2e-'));
  const browser = spawn(process.env.LUBNA_E2E_BROWSER ||
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
    '--headless=new', '--no-first-run', '--remote-debugging-port=0',
    '--user-data-dir=' + profile, '--window-size=1280,1050',
    '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
    origin + '/docs',
  ], { windowsHide: true, stdio: 'ignore' });
  browser.on('error', () => {});
  let socket;
  let stage = 'browser startup';
  const apiResponses = [];
  const exceptions = [];
  let readDiagnostic;
  try {
    let target;
    for (let attempt = 0; attempt < 60 && !target; attempt++) {
      await wait(250);
      try {
        const port = (await fs.readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0].trim();
        const pages = await fetch('http://127.0.0.1:' + port + '/json/list').then(r => r.json());
        target = pages.find(page => page.type === 'page' && page.url.startsWith(origin));
      } catch {}
    }
    assert.ok(target);
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener('open', resolve, { once: true });
      socket.addEventListener('error', reject, { once: true });
    });
    let id = 0;
    const calls = new Map();
    socket.addEventListener('message', ({ data }) => {
      const answer = JSON.parse(data);
      if (answer.method === 'Network.responseReceived') {
        const url = new URL(answer.params.response.url);
        if (url.origin === origin && url.pathname.startsWith('/v1/schools/')) {
          apiResponses.push({ id: answer.params.requestId, status: answer.params.response.status, endpoint: url.pathname.split('/').slice(4).join('/') });
        }
      }
      if (answer.method === 'Runtime.exceptionThrown') {
        const detail = answer.params.exceptionDetails;
        exceptions.push({
          type: detail.exception?.className || 'unhandled',
          line: detail.lineNumber,
          frames: (detail.stackTrace?.callFrames || []).slice(0, 5).map(frame => frame.functionName),
        });
      }
      if (calls.has(answer.id)) {
        calls.get(answer.id)(answer.result);
        calls.delete(answer.id);
      }
    });
    function call(method, params = {}) {
      return new Promise(resolve => {
        calls.set(++id, resolve);
        socket.send(JSON.stringify({ id, method, params }));
      });
    }
    async function evaluate(expression) {
      const result = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
      return result?.result?.value;
    }
    await call('Network.enable');
    await call('Runtime.enable');
    async function until(check, seconds = 20) {
      const end = Date.now() + seconds * 1000;
      while (Date.now() < end) {
        const result = await check();
        if (result) return result;
        await wait(180);
      }
      throw new Error('condition timed out');
    }
    const walk = `function all(root = document) {
      const elements = [...root.querySelectorAll('*')];
      return elements.flatMap(node => node.shadowRoot ? [node, ...all(node.shadowRoot)] : [node]);
    }`;
    const labels = `function label(node) {
      return (node.getAttribute('aria-label') || node.textContent || '').trim();
    }`;
    async function semantics() {
      await until(async () => {
        return evaluate(`(() => {
          ${walk}
          const nodes = all();
          const toggle = nodes.find(node => node.tagName === 'FLT-SEMANTICS-PLACEHOLDER');
          if (toggle) toggle.click();
          return nodes.some(node => node.tagName === 'FLT-SEMANTICS');
        })()`);
      }, 35);
    }
    const find = (name, exact) => `(() => {
      ${walk}
      ${labels}
      const nodes = all().filter(node => node.tagName === 'FLT-SEMANTICS' ||
        node.matches('input,textarea,[role="button"],[role="checkbox"],[role="radio"]'));
      return nodes.filter(node => ${exact ? 'label(node) ===' : 'label(node).includes('}
        ${JSON.stringify(name)}${exact ? '' : ')'});
    })()`;
    const present = (name, exact = true) =>
      evaluate(`(${find(name, exact)}).length > 0`);
    readDiagnostic = async () => ({
      requiredUser: await present('أدخل اسم المستخدم.', false),
      requiredPassword: await present('أدخل كلمة المرور.', false),
      requiredCode: await present('أدخل رمز الفصل.', false),
      weakPassword: await present('اختر عبارة مرور', false),
      offline: await present('تعذّر الاتصال.', false),
      loading: await present('جارٍ التحقق', false),
      register: await present('حسابك الأول', false),
      welcome: await present('أنا طالب', false),
      signIn: await present('تسجيل الدخول'),
      studentHome: await present('تعديل رفيقي', false),
      semantics: await evaluate("document.querySelectorAll('flt-semantics').length"),
    });
    async function readApi(suffix) {
      return evaluate(`fetch(${JSON.stringify('/v1/schools/' + school + '/' + suffix)}, {
        headers: {'X-Lubna-Session': 'cookie'}
      }).then(async response => ({status:response.status, body:await response.json()}))`);
    }
    async function confirmCookie() {
      const cookies = await call('Network.getCookies', {urls: [origin + '/v1/schools/' + school + '/auth/session']});
      const cookie = cookies.cookies.find(item => item.name === 'lubna_t01');
      assert.ok(cookie?.httpOnly);
      assert.equal(cookie.sameSite, 'Strict');
      assert.equal(await evaluate(`(() => {
        const token = ${JSON.stringify(cookie.value)};
        return document.cookie.includes(token) || JSON.stringify(localStorage).includes(token) ||
          JSON.stringify(sessionStorage).includes(token);
      })()`), false);
    }

    stage = 'browser cookie registration';
    await until(() => evaluate(`location.origin === ${JSON.stringify(origin)} &&
      location.pathname === '/docs' && document.readyState !== 'loading'`));
    const enrollment = {username: student, password: studentPassword, classroom_code: code};
    const registration = await evaluate(`fetch(${JSON.stringify('/v1/schools/' + school + '/auth/student/register')}, {
      method: 'POST',
      headers: {'X-Lubna-Session': 'cookie', 'Content-Type': 'application/json'},
      body: ${JSON.stringify(JSON.stringify(enrollment))}
    }).then(async response => ({
      status: response.status, exposesToken: Object.hasOwn(await response.json(), 'session_token')
    }))`);
    assert.deepEqual(registration, {status:201, exposesToken:false});
    await confirmCookie();
    console.log('Browser registration and HttpOnly session passed.');

    stage = 'Flutter restores the browser session';
    await call('Page.navigate', {url:origin + '/'});
    await semantics();
    await until(() => present('خلّها على ذوقك!', false), 40);
    stage = 'live WebGL avatar';
    await until(() => evaluate(`[...document.querySelectorAll('iframe')]
      .some(frame => frame.contentDocument?.documentElement?.dataset.model === 'ready')`), 35);
    console.log('Flutter restored the browser session and loaded the live WebGL avatar.');
    stage = 'browser cookie revocation';
    assert.equal(await evaluate(`fetch(${JSON.stringify('/v1/schools/' + school + '/auth/session')}, {
      method: 'DELETE', headers: {'X-Lubna-Session': 'cookie'}
    }).then(response => response.status)`), 204);
    assert.equal((await readApi('auth/session')).status, 401);
    console.log('Browser cookie revocation passed.');
  } catch {
    for (const { status, endpoint } of apiResponses.slice(-6)) {
      console.log('API response:', endpoint, status);
    }
    if (readDiagnostic) console.log('Known UI states:', await readDiagnostic());
    if (exceptions.length) console.log('Runtime exception locations:', exceptions.slice(-2));
    throw new Error('Browser verification failed during ' + stage);
  } finally {
    browser.kill();
    socket?.close();
    try {
      const target = await fs.realpath(profile);
      const temp = await fs.realpath(os.tmpdir());
      if (path.dirname(target) === temp && path.basename(target).startsWith('lubna-t01-e2e-')) {
        await fs.rm(target, {recursive: true, force: true, maxRetries: 4, retryDelay: 250});
      }
    } catch {
      console.warn('Could not remove the temporary browser profile.');
    }
  }
}

(async () => {
  let input = '';
  for await (const chunk of process.stdin) input += chunk;
  await run(JSON.parse(input));
})().catch(error => {
  console.error(error.message.startsWith('Browser verification failed') ? error.message : 'Browser fixture could not be loaded.');
  process.exitCode = 1;
});
