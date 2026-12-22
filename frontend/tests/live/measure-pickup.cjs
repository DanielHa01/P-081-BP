/* Local benchmark driver. Emits counts and durations only. */

const origin = process.env.GSM_GPS_UI;
const profile = process.env.GSM_GPS_PROFILE;
const variant = process.env.GSM_GPS_VARIANT;
let stage = 'browser startup';
const statuses = [];

(async () => {
  const { chromium } = await import('playwright');
  const { default: assert } = await import('node:assert/strict');
  const browser = await chromium.launch();
  try {
    for (let sample = 0; sample < Number(process.env.GSM_GPS_SAMPLES); sample++) {
      const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
      page.setDefaultTimeout(12000);
      page.on('response', (res) => {
        const path = new URL(res.url()).pathname;
        if (path.startsWith('/api/v1/')) statuses.push([res.request().method(), path.split('/').at(-1).length === 36 ? '[id]' : path.split('/').at(-1), res.status()]);
        else if (new URL(res.url()).origin === origin && res.status() >= 400) statuses.push(['ui', path.split('/').at(-1), res.status()]);
      });
      page.on('pageerror', (error) => { statuses.push(['pageerror', error.name, /(?:export named|is not a function|before initialization)/.exec(error.message)?.[0] ?? 'other']); });
      await page.addInitScript(({ profile }) => {
        const status = Object.assign(new EventTarget(), { state: profile === 'prepared' ? 'granted' : 'prompt' });
        const metrics = { native: 0, fetches: [] };
        window.gpsQa = metrics;
        const observer = new MutationObserver(() => {
          if (!document.querySelector('.map-context-bar .map-verified')) return;
          metrics.selected = performance.now();
          observer.disconnect();
        });
        observer.observe(document, { childList: true, subtree: true });
        Object.defineProperty(navigator, 'permissions', { value: { query: async () => status }, configurable: true });
        Object.defineProperty(navigator, 'geolocation', { value: {
          getCurrentPosition(success) {
            metrics.native++;
            metrics.nativeStarted ??= performance.now();
            const finish = () => setTimeout(() => {
              metrics.fix = performance.now();
              success({ coords: { latitude: 21.0286, longitude: 105.8522, accuracy: 20 }, timestamp: Date.now() });
            }, 35);
            if (status.state === 'granted') { finish(); return; }
            setTimeout(() => {
              metrics.permission = performance.now();
              status.state = 'granted'; status.dispatchEvent(new Event('change')); finish();
            }, 90);
          },
        }, configurable: true });
        const fetch = window.fetch.bind(window);
        window.fetch = async (input, init) => {
          const path = new URL(typeof input === 'string' ? input : input.url, location.href).pathname;
          const kind = path === '/api/v1/calls' && init?.method === 'POST' ? 'create'
            : path.endsWith('/location-candidates') ? 'address'
            : path.endsWith('/route-draft') ? 'select'
            : /^\/api\/v1\/calls\/[^/]+$/.test(path) && init?.method !== 'POST' ? 'restore' : null;
          const started = performance.now();
          const response = await fetch(input, init);
          if (kind) metrics.fetches.push({ kind, started, received: performance.now(), status: response.status });
          return response;
        };
      }, { profile });
      stage = 'login';
      await page.goto(`${origin}/dev/login`);
      stage = 'login form';
      await page.getByLabel('Email').fill(process.env.GSM_GPS_ACCOUNT);
      await page.getByLabel('Mật khẩu').fill(process.env.GSM_GPS_PASSWORD);
      stage = 'submit login';
      await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
      await page.waitForURL('**/customer/call');
      stage = 'await GPS control';
      const gps = page.getByRole('button', { name: /Dùng vị trí (hiện tại|của tôi)/ });
      await gps.waitFor();
      await page.evaluate(() => { window.gpsQa.open = performance.now(); });
      if (variant === 'before' && profile === 'prepared') await page.getByText('Đã lấy vị trí. Bạn có thể dùng để tìm điểm đón.').waitFor();
      const resultSelector = variant === 'before' ? '.planner-gps-options button, .map-pickup-options button' : '.map-context-bar .map-verified';
      const suggestion = page.locator(resultSelector).first();
      const measure = async (repeat) => {
        stage = repeat ? 'repeat click' : 'first click';
        await gps.evaluate((button, { repeat, selector }) => {
          const m = window.gpsQa;
          m.click = performance.now(); m.render = undefined; m.fetches = [];
          let wasVisible = Boolean(document.querySelector(selector));
          const observer = new MutationObserver(() => {
            const visible = Boolean(document.querySelector(selector));
            if (!wasVisible && visible) { m.render = performance.now(); observer.disconnect(); }
            wasVisible = visible;
          });
          observer.observe(document.body, { childList: true, subtree: true });
          button.click();
          if (repeat) requestAnimationFrame(() => {
            if (m.render === undefined && document.querySelector(selector) && !document.querySelector('.map-location[aria-busy="true"], .use-location-chip[aria-busy="true"]')) {
              m.render = m.click; observer.disconnect();
            }
          });
        }, { repeat, selector: resultSelector });
        await suggestion.waitFor();
        stage += ' render';
        await page.waitForFunction(() => window.gpsQa.render !== undefined);
        return page.evaluate((repeat) => {
          const m = window.gpsQa;
          const calls = (kind) => m.fetches.filter((r) => r.kind === kind);
          const reverse = calls('address').at(-1);
          const fix = Math.max(m.click, m.fix ?? m.click);
          const permission = Math.max(m.click, m.permission ?? m.click);
          const elapsed = (kind) => calls(kind).reduce((sum, req) => sum + req.received - req.started, 0);
          return { openToClick: repeat ? null : m.click - m.open, openToSuggestion: repeat ? null : m.render - m.open,
            permission: permission - m.click, device: fix - permission, create: elapsed('create'), restore: elapsed('restore'),
            address: elapsed('address'), fixToRequest: reverse ? reverse.started - fix : 0,
            render: reverse ? Math.max(0, m.render - reverse.received) : 0, total: m.render - m.click,
            native: m.native, reverse: calls('address').length, responseOK: reverse ? reverse.status === 200 : true };
        }, repeat);
      };
      let first;
      if (variant === 'before') first = await measure(false);
      else {
        stage = 'automatic pickup selected';
        await suggestion.waitFor();
        await page.waitForFunction(() => window.gpsQa.selected !== undefined);
        first = await page.evaluate(() => {
          const m = window.gpsQa;
          const reverse = m.fetches.find((item) => item.kind === 'address');
          const create = m.fetches.find((item) => item.kind === 'create');
          const save = m.fetches.find((item) => item.kind === 'select');
          const start = m.nativeStarted;
          return { openToClick: null, openToSuggestion: m.selected - Math.min(m.open, start),
            permission: (m.permission ?? start) - start, device: m.fix - (m.permission ?? start),
            create: create.received - create.started, address: reverse.received - reverse.started,
            fixToRequest: reverse.started - m.fix, render: m.selected - reverse.received,
            total: m.selected - start, native: m.native,
            reverse: m.fetches.filter((item) => item.kind === 'address').length,
            responseOK: save.status === 200 && reverse.status === 200 };
        });
        assert.equal(await page.locator('.booking-stage').getAttribute('data-stage'), 'call');
        assert.equal(statuses.filter(([method, path]) => method === 'POST' && ['calls', 'route-draft'].includes(path)).length, 2 * (sample + 1));
      }
      const repeat = await measure(true);
      stage = 'restore after SPA navigation';
      await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).first().click();
      await page.waitForURL('**/customer/trips');
      await page.evaluate(() => { window.gpsQa.fetches = []; });
      const restored = page.waitForResponse((res) => res.request().method() === 'GET' && /\/api\/v1\/calls\/[^/]+$/.test(new URL(res.url()).pathname) && res.ok());
      await page.getByRole('link', { name: 'Gọi trợ lý', exact: true }).first().click();
      await restored;
      const restore = await page.evaluate(async () => {
        for (let i = 0; i < 60; i++) {
          const item = window.gpsQa.fetches.find((req) => req.kind === 'restore');
          if (item) return item.received - item.started;
          await new Promise(requestAnimationFrame);
        }
        return null;
      });
      assert(first.responseOK && repeat.responseOK && Number.isFinite(restore));
      assert.equal(first.reverse, 1);
      assert.equal(repeat.reverse, variant === 'before' ? 1 : 0);
      if (variant === 'after') {
        stage = 'restore pickup after browser reload';
        await page.reload();
        await suggestion.waitFor();
        assert.equal(await page.locator('.booking-stage').getAttribute('data-stage'), 'call');
        assert.equal(await page.evaluate(() => window.gpsQa.native), 0);
        assert.equal(await page.evaluate(() => window.gpsQa.fetches.filter((entry) => entry.kind !== 'restore').length), 0);
      }
      console.log(JSON.stringify({ first, repeat, restore }));
      await page.close();
    }
  } finally { await browser.close(); }
})().catch((error) => { console.error(`GPS browser benchmark failed at ${stage} (${error.name})`, statuses.slice(-12)); process.exitCode = 1; });
