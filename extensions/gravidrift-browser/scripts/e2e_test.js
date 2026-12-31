/**
 * PageSmash: Zero-G Web Arcade — End-to-End Security & Performance Test Suite
 * Runs real headless Google Chrome via CDP, injects the extension content engine
 * onto test-page/index.html, verifies XSS sanitization, exercises all 3 game modes,
 * measures real frame timing (FPS / lag check), and verifies clean restoration.
 */

const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..');
const CHROME_PATH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const CDP_PORT = 9229;
const USER_DATA_DIR = `/tmp/pagesmash-e2e-${Date.now()}`;

async function waitForCDP(port, timeoutMs = 8000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json`);
      const targets = await res.json();
      const page = targets.find((t) => t.type === 'page');
      if (page && page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch (_) {}
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error('Timed out waiting for Chrome DevTools Protocol');
}

function createCDPClient(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let nextId = 1;
    const pending = new Map();
    const events = [];

    ws.addEventListener('open', () => {
      resolve({
        send(method, params = {}) {
          const id = nextId++;
          return new Promise((res, rej) => {
            pending.set(id, { res, rej });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        events,
        close: () => ws.close(),
      });
    });

    ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && pending.has(msg.id)) {
        const { res, rej } = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.error) rej(new Error(msg.error.message));
        else res(msg.result);
      } else if (msg.method) {
        events.push(msg);
      }
    });

    ws.addEventListener('error', reject);
  });
}

async function run() {
  console.log('🚀 Starting PageSmash E2E Security & Performance Test...');

  // 1. Validate Manifest V3 & Least Privilege
  const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, 'manifest.json'), 'utf8'));
  assert.strictEqual(manifest.manifest_version, 3, 'Must be Manifest V3');
  assert.ok(!manifest.host_permissions, 'Must not request broad host_permissions');
  assert.deepStrictEqual(manifest.permissions, ['activeTab', 'storage', 'scripting']);
  console.log('✅ [Security] Manifest V3 least-privilege permissions verified.');

  // 2. Launch Headless Chrome
  const testPageUrl = 'file://' + path.join(ROOT, 'test-page/index.html');
  const chrome = spawn(
    CHROME_PATH,
    [
      '--headless=new',
      '--disable-gpu-sandbox',
      `--remote-debugging-port=${CDP_PORT}`,
      `--user-data-dir=${USER_DATA_DIR}`,
      '--window-size=1280,800',
      testPageUrl,
    ],
    { stdio: 'ignore' }
  );

  let client;
  try {
    const wsUrl = await waitForCDP(CDP_PORT);
    client = await createCDPClient(wsUrl);
    await client.send('Runtime.enable');
    await client.send('Page.enable');

    // Wait for page load
    await new Promise((r) => setTimeout(r, 600));

    // Track runtime exceptions
    const runtimeErrors = [];
    client.events.forEach((e) => {
      if (e.method === 'Runtime.exceptionThrown') runtimeErrors.push(e.params);
    });

    // 3. Inject an adversarial DOM node on the test page to verify XSS sanitization
    await client.send('Runtime.evaluate', {
      expression: `
        (() => {
          window.__xssTriggered = false;
          const trap = document.createElement('div');
          trap.className = 'card';
          trap.setAttribute('onclick', 'window.__xssTriggered = true');
          trap.innerHTML = '<h3>Adversarial Card</h3><a href="javascript:window.__xssTriggered=true">Trap Link</a><iframe src="about:blank"></iframe>';
          document.querySelector('.container').appendChild(trap);
          return true;
        })()
      `,
    });

    // 4. Inject content.css, matter.min.js, and content.js (simulating chrome.scripting)
    const cssCode = fs.readFileSync(path.join(ROOT, 'content/content.css'), 'utf8');
    const matterCode = fs.readFileSync(path.join(ROOT, 'lib/matter.min.js'), 'utf8');
    const contentCode = fs.readFileSync(path.join(ROOT, 'content/content.js'), 'utf8');

    await client.send('Runtime.evaluate', {
      expression: `
        (() => {
          const st = document.createElement('style');
          st.textContent = ${JSON.stringify(cssCode)};
          document.head.appendChild(st);
        })()
      `,
    });
    await client.send('Runtime.evaluate', { expression: matterCode });
    await client.send('Runtime.evaluate', { expression: contentCode });

    // 5. Activate PageSmash & verify initialization
    const initRes = await client.send('Runtime.evaluate', {
      expression: `
        (() => {
          const app = window.__graviDriftApp;
          if (!app) return { ok: false, reason: 'App not instantiated' };
          app.activate();
          const hudTitle = document.querySelector('#gravidrift-hud .ag-hud-title')?.textContent?.trim();
          const bodiesCount = app.physicsBodies.length;
          const clones = Array.from(document.querySelectorAll('#gravidrift-sandbox-root .ag-physics-body'));
          const unsafeAttrs = clones.filter(c => c.hasAttribute('onclick') || c.querySelector('[onclick], script, iframe, a[href^="javascript:"]')).length;
          const hasBlur = clones.some(c => c.style.backdropFilter && c.style.backdropFilter.includes('blur'));

          // Verify 4-position HUD docking cycle
          const docks = [];
          for (let i = 0; i < 4; i++) {
            app.cycleHUDDock();
            docks.push(app.hudDock);
          }
          return { ok: app.isActive, hudTitle, bodiesCount, unsafeAttrs, hasBlur, docks };
        })()
      `,
      returnByValue: true,
    });

    const initVal = initRes.result.value;
    assert.strictEqual(initVal.ok, true, 'PageSmash should activate');
    assert.ok(initVal.hudTitle.includes('PAGESMASH'), `Expected PAGESMASH HUD title, got: ${initVal.hudTitle}`);
    assert.ok(initVal.bodiesCount >= 5, `Expected >= 5 physics bodies, got ${initVal.bodiesCount}`);
    assert.strictEqual(initVal.unsafeAttrs, 0, 'Cloned DOM must strip all script, iframe, on*, and javascript: XSS vectors');
    assert.strictEqual(initVal.hasBlur, false, 'Physics clones must not use expensive per-element backdrop-filter blur');
    assert.deepStrictEqual(initVal.docks, ['top-left', 'bottom-center', 'bottom-left', 'top-right'], 'HUD must cycle all 4 dock positions');
    console.log(`✅ [Security & UX] Cloned ${initVal.bodiesCount} elements safely (0 XSS vectors, 4-position HUD docking verified).`);

    // 6. Exercise Starfighter lasers, sparks, Black Hole, Cosmic Orb, Zero-G & measure FPS
    const perfRes = await client.send('Runtime.evaluate', {
      expression: `
        new Promise((resolve) => {
          const app = window.__graviDriftApp;
          app.setMode('asteroids');
          for (let i = 0; i < 8; i++) app.fireLaser();
          app.spawnBlackHole(640, 400);
          app.spawnSparks(500, 300, ['#38bdf8', '#f43f5e'], 40);

          const frameTimes = [];
          let last = performance.now();
          let count = 0;

          function tick(now) {
            frameTimes.push(now - last);
            last = now;
            count++;
            if (count === 20) app.setMode('katamari');
            if (count === 35) app.setMode('sandbox');
            if (count < 55) {
              requestAnimationFrame(tick);
            } else {
              const avgMs = frameTimes.slice(2).reduce((a, b) => a + b, 0) / Math.max(1, frameTimes.length - 2);
              const maxMs = Math.max(...frameTimes.slice(2));
              const fps = 1000 / avgMs;
              resolve({
                fps: Math.round(fps),
                avgMs: Number(avgMs.toFixed(2)),
                maxMs: Number(maxMs.toFixed(2)),
                particlesCount: app.particles.length,
                xssTriggered: window.__xssTriggered
              });
            }
          }
          requestAnimationFrame(tick);
        })
      `,
      awaitPromise: true,
      returnByValue: true,
    });

    const perf = perfRes.result.value;
    assert.strictEqual(perf.xssTriggered, false, 'XSS trap must never execute');
    assert.ok(perf.avgMs < 50, `Average frame time too high (lag detected): ${perf.avgMs}ms`);
    console.log(`✅ [Performance] E2E 3-mode stress test: ${perf.fps} FPS (avg ${perf.avgMs}ms/frame, max ${perf.maxMs}ms).`);

    // 7. Restore webpage cleanly
    const restoreRes = await client.send('Runtime.evaluate', {
      expression: `
        new Promise((resolve) => {
          const app = window.__graviDriftApp;
          app.restoreWebpage();
          setTimeout(() => {
            resolve({
              isActive: app.isActive,
              sandboxExists: !!document.getElementById('gravidrift-sandbox-root'),
              hudExists: !!document.getElementById('gravidrift-hud')
            });
          }, 800);
        })
      `,
      awaitPromise: true,
      returnByValue: true,
    });

    const restore = restoreRes.result.value;
    assert.strictEqual(restore.isActive, false, 'App should be inactive after restore');
    assert.strictEqual(restore.sandboxExists, false, 'Sandbox overlay should be removed after restore');
    assert.strictEqual(restore.hudExists, false, 'HUD should be removed after restore');

    const exceptions = client.events.filter((e) => e.method === 'Runtime.exceptionThrown');
    assert.strictEqual(exceptions.length, 0, `Unexpected runtime exceptions: ${JSON.stringify(exceptions)}`);
    console.log('✅ [Restoration] Cleanly restored webpage with 0 runtime exceptions.');
    console.log('\n🎉 ALL E2E SECURITY, PERFORMANCE & FUNCTIONAL TESTS PASSED!');
  } finally {
    if (client) client.close();
    chrome.kill('SIGKILL');
    fs.rmSync(USER_DATA_DIR, { recursive: true, force: true });
  }
}

run().catch((err) => {
  console.error('❌ E2E Test Failed:', err);
  process.exit(1);
});
