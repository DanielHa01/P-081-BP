// Two-browser acceptance against isolated relay QA or the local 8080 Emulator.
// The test sends synthetic audio and prints outcomes only.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { parseEnv } = require('node:util');
const { execFileSync } = require('node:child_process');
const { setTimeout: delay } = require('node:timers/promises');
const { chromium, expect } = require('../../frontend/node_modules/@playwright/test');

const button = (page, name) => page.getByRole('button', { name, exact: true });

async function setCapturing(mic, capturing, key) {
  const control = mic.getByRole('button');
  await expect(control).toBeEnabled({timeout: 12_000});
  const pressed = String(capturing);
  if (await control.getAttribute('aria-pressed') !== pressed) {
    if (key) await control.press(key);
    else await control.click();
  }
  await expect(control).toHaveAttribute('aria-pressed', pressed, {timeout: 12_000});
}
function docker(args, operation) {
  try {
    return execFileSync('docker', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 40000 }).trim();
  } catch (error) {
    throw new Error(`${operation} failed (${error.code ?? error.status ?? 'Docker error'})`);
  }
}

function responseFor(page, suffix, method = 'POST') {
  return page.waitForResponse(response =>
    new URL(response.url()).pathname.startsWith('/api/v1/')
    && new URL(response.url()).pathname.endsWith(suffix) && response.request().method() === method);
}

async function command(page, control, suffix, status) {
  const [response] = await Promise.all([responseFor(page, suffix), control()]);
  const result = await response.json();
  assert.equal(response.status(), status, `${suffix.replace(/\/[a-f0-9-]{36}/g, '/:id')} returned ${response.status()} ${result.error?.code ?? ''}`);
  return { data: result.data, request: response.request() };
}

async function loginWithEmulator(page, origin, number) {
  // This fixture authenticates via the loopback Emulator API. Public login uses email.
  const headers = { Origin: origin, 'X-GSM-Web-Session': '1' };
  function requestCode() {
    return page.request.post(origin + '/api/v1/auth/otp/request', {
      headers, data: { phone_number: '+84' + number.slice(1) },
    });
  }
  let response = await requestCode();
  if (response.status() === 429) {
    const wait = Number(response.headers()['retry-after']);
    assert.ok(Number.isFinite(wait) && wait > 0 && wait <= 65, 'OTP hourly limit reached or Retry-After missing');
    await delay((wait + 1) * 1000);
    response = await requestCode();
  }
  assert.equal(response.status(), 200, 'Emulator OTP request');
  const { data: challenge } = await response.json();
  const resendAt = Date.now() + challenge.resend_after_s * 1000;
  const code = docker(['compose', 'exec', '-T', 'auth-emulator', 'node', '/app/otp.mjs', number], 'Read QA OTP');
  assert.ok(/^\d{6}$/.test(code), 'Expected an Emulator OTP');
  const responseVerify = await page.request.post(origin + '/api/v1/auth/otp/verify', {
    headers, data: { challenge_id: challenge.challenge_id, code },
  });
  assert.equal(responseVerify.status(), 200, 'Emulator verification');
  const { data } = await responseVerify.json();
  await page.goto(origin + (data.user.role === 'OPERATOR' ? '/operator/queue' : '/customer/call'));
  await page.waitForURL(url => /^\/(customer|operator)\//.test(url.pathname));
  return { user: data.user, resendAt };
}

function grantNewQaOperator(userId, startedAt) {
  assert.ok(/^[a-f0-9-]{36}$/i.test(userId));
  const query = `SELECT count(*) FROM users WHERE id='${userId}' AND role='CUSTOMER' AND created_at >= '${startedAt}'`;
  const count = docker(['compose', 'exec', '-T', 'postgres', 'sh', '-c',
    'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "$1"', 'sh', query], 'Check that the QA identity is new');
  assert.equal(count, '1', 'Provisioning requires an isolated account created by this run');
  docker(['compose', 'exec', '-T', 'api', 'python', '-m', 'src.gsm.db', 'grant-operator', userId], 'Grant the QA operator role');
}

async function bookWithVietMap(customer, operator, handoffId) {
  const context = customer.context();
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 21.0287, longitude: 105.8523, accuracy: 12 });
  await command(customer, () => button(customer, 'Chia sẻ vị trí trực tiếp').click(), `/handoffs/${handoffId}/location`, 200);
  await expect(operator.getByText('Vị trí khách đã chia sẻ', { exact: true }).first()).toBeVisible();
  const nextFix = responseFor(customer, `/handoffs/${handoffId}/location`);
  await context.setGeolocation({ latitude: 21.0296, longitude: 105.8534, accuracy: 18 });
  assert.equal((await nextFix).status(), 200);
  await expect(operator.getByText(/Sai số khoảng 18 m/).first()).toBeVisible();
  await button(customer, 'Dừng chia sẻ trực tiếp').click();

  await button(operator, 'Chỉnh sửa tuyến').click();
  const { data: pickupCandidates } = await command(operator,
    () => button(operator, 'Tìm địa chỉ từ vị trí khách').click(), '/location-candidates', 200);
  const pickup = pickupCandidates.candidates[0];
  assert.ok(pickup, 'VietMap reverse lookup must provide a pickup candidate');
  await command(operator, () => operator.getByRole('listbox', { name: 'Gợi ý điểm đón' })
    .getByRole('option', { name: pickup.label, exact: true }).first().click(), '/route-draft', 200);
  await operator.getByRole('combobox', { name: 'Điểm đến', exact: true }).fill('Ga Hà Nội');
  const { data: dropoffCandidates } = await command(operator, () => button(operator, 'Tìm điểm đến').click(), '/address-candidates', 200);
  const dropoff = dropoffCandidates.candidates.find(item => /Ga Hà Nội/i.test(item.label));
  assert.ok(dropoff, 'VietMap must return the public railway station');
  const { data: draft, request } = await command(operator, () => operator.getByRole('listbox', { name: 'Gợi ý điểm đến' })
    .getByRole('option', { name: dropoff.label, exact: true }).first().click(), '/route-draft', 200);
  const authorization = await request.headerValue('authorization');
  assert.ok(authorization, 'Only the assigned operator can read the saved draft');
  const saved = await operator.request.get(new URL(`/api/v1/calls/${draft.call_session_id}`, request.url()).href,
    { headers: { Authorization: authorization } });
  assert.equal(saved.status(), 200, 'Read the saved route in the assigned call');
  const { data: snapshot } = await saved.json();
  assert.equal(snapshot.context_revision, draft.context_revision);
  const savedRoute = snapshot.state_snapshot.route;
  assert.equal(savedRoute.pickup.place_ref, pickup.address.place_ref);
  assert.equal(savedRoute.dropoff.place_ref, dropoff.address.place_ref);
  await customer.bringToFront();
  const support = customer.locator('.human-wait-context');
  const savedStops = [savedRoute.pickup.display_address, savedRoute.dropoff.display_address];
  for (const stop of savedStops) await expect(support.getByText(stop, { exact: true }).first()).toBeVisible({timeout: 15_000});
  console.log('8080 GPS updates, VietMap reverse and station lookup reached both views');

  await command(operator, () => button(operator, 'Khách đã xác nhận hai điểm').click(),
    `/operator/handoffs/${handoffId}/route-confirmations`, 200);
  const { data: quote } = await command(operator, () => button(operator, 'Lấy báo giá cho khách').click(), '/quotes', 201);
  const option = quote.options.find(item => item.vehicle_ready);
  assert.ok(option, 'Local simulated fleet has no eligible vehicle for the public route');
  const { data: confirmation } = await command(operator, () => operator.getByRole('button', {
    name: new RegExp(option.service_name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')),
  }).click(), '/confirmation-requests', 201);
  const routeFare = option.fare_vnd.toLocaleString('vi-VN');
  await expect(support).toContainText(routeFare);
  const suffix = `/operator/handoffs/${handoffId}/bookings`;
  let writes = 0;
  operator.on('request', request => {
    if (request.method() === 'POST' && new URL(request.url()).pathname.endsWith(suffix)) writes++;
  });
  const { data: booking } = await command(operator, () => button(operator, 'Khách đã đồng ý · Đặt xe')
    .evaluate(control => { control.click(); control.click(); }), suffix, 201);
  assert.equal(writes, 1);
  assert.equal(booking.status, 'CONFIRMED');
  assert.equal(booking.confirmation_request_id, confirmation.confirmation_request_id);
  assert.equal(booking.pickup.place_ref, savedRoute.pickup.place_ref);
  assert.equal(booking.dropoff.place_ref, savedRoute.dropoff.place_ref);
  await expect(support).toContainText('Đã xác nhận · ' + booking.booking_code);
  console.log('One confirmed simulated booking followed the two operator attestations');
  return { booking, savedStops, routeFare, serviceName: option.service_name };
}

async function verifyHistory(customer, trip) {
  await customer.getByRole('link', { name: 'Chuyến của tôi', exact: true }).click();
  const row = button(customer, 'Xem chi tiết ' + trip.booking.booking_code);
  await expect(row).toHaveCount(1);
  await row.click();
  const detail = customer.getByRole('article', { name: 'Chi tiết booking' });
  await customer.reload();
  await expect(detail.getByRole('heading', { name: trip.booking.booking_code, exact: true })).toBeVisible();
  await expect(detail).toContainText('Đã xác nhận');
  await expect(detail).toContainText(trip.routeFare);
  for (const stop of trip.savedStops) {
    // The receipt formats whitespace after commas in the saved provider label.
    const label = stop.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/,\s*/g, ',\\s*');
    await expect(detail.getByText(new RegExp(`^${label}$`)).first()).toBeVisible();
  }
  const service = detail.locator('.trip-vehicle-details');
  if (await service.getAttribute('open') === null) await service.getByText('Thông tin xe và người đi', { exact: true }).click();
  await expect(service.getByText(trip.serviceName, { exact: true })).toBeVisible();
  console.log('8080 customer history and reloaded detail match the booked route, service and fare');
}

async function run() {
  const args = process.argv.slice(2);
  const local = args.includes('--local');
  const duplexSeconds = Number(process.env.GSM_RELAY_QA_DUPLEX_SECONDS ?? 2);
  assert.ok(Number.isInteger(duplexSeconds) && duplexSeconds >= 2 && duplexSeconds <= 60, 'Set duplex duration between 2 and 60 seconds');
  const stressUi = args.includes('--stress-ui');
  const envPath = args.find(arg => !arg.startsWith('--'));
  assert.ok(envPath, 'Pass the dedicated private Compose QA env file');
  const cfg = parseEnv(fs.readFileSync(envPath, 'utf8'));
  const port = Number(cfg.GSM_QA_PORT || 5195);
  assert.ok(Number.isInteger(port) && port >= 1 && port <= 65535, 'Invalid QA port');
  if (local) {
    assert.ok([cfg.GSM_QA_CUSTOMER_PHONE, cfg.GSM_QA_OPERATOR_PHONE].every(number => /^090000\d{4}$/.test(number ?? '')),
      'Supply dedicated test numbers in GSM_QA_CUSTOMER_PHONE and GSM_QA_OPERATOR_PHONE');
    assert.notEqual(cfg.GSM_QA_CUSTOMER_PHONE, cfg.GSM_QA_OPERATOR_PHONE, 'Use different identities');
  } else assert.ok(cfg.GSM_QA_CUSTOMER_PASSWORD && cfg.GSM_QA_OPERATOR_PASSWORD, 'Set both QA login passwords');
  const origin = local ? 'http://localhost:8080' : 'http://127.0.0.1:' + port;
  const readiness = await fetch(origin + '/ready', { signal: AbortSignal.timeout(5000) });
  assert.ok(readiness.ok, 'QA profile must be ready');
  const { capabilities } = await readiness.json();
  const validProfile = local ? capabilities.phone_auth_mode === 'EMULATOR' && !capabilities.human_relay_qa : capabilities.human_relay_qa;
  assert.ok(validProfile && capabilities.human_audio_available && !capabilities.ai_voice_available,
    'Expected the configured loopback HUMAN_ONLY profile');

  const flags = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'];
  const [browser, otherBrowser] = await Promise.all([chromium.launch({args: flags}), chromium.launch({args: flags})]);
  let ownOperatorWorkspace;
  let operator;
  try {
    const customer = await browser.newPage({ permissions: ['microphone'], viewport: {width: 1440, height: 1000} });
    operator = await otherBrowser.newPage({ permissions: ['microphone'], viewport: {width: 1440, height: 1000} });
    const customerMic = customer.locator('.support-mic-surface');
    const operatorFrame = operator.locator('[data-frame="O2"]');
    const operatorMic = operatorFrame.getByRole('region', { name: 'Cuộc gọi hỗ trợ' }).locator('.support-mic-surface');
    const operatorOn = button(operatorMic, 'Bật micro');
    const operatorOff = button(operatorMic, 'Tắt micro');
    const audio = [customer, operator].map(() => ({ sent: 0, received: 0, sockets: 0, closed: 0 }));
    for (const [index, page] of [customer, operator].entries()) {
      page.on('websocket', socket => {
        if (!socket.url().endsWith('/api/v1/voice-stream')) return;
        audio[index].sockets++;
        socket.on('framesent', ({ payload }) => {
          if (JSON.parse(payload).type === 'client.audio.append') audio[index].sent++;
        });
        socket.on('framereceived', ({ payload }) => {
          if (JSON.parse(payload).type === 'server.audio.chunk') audio[index].received++;
        });
        socket.on('close', () => audio[index].closed++);
      });
      await page.addInitScript(() => {
        window.qaCapture = 0;
        window.qaTracks = [];
        window.qaPlayback = 0;
        window.qaCloseCodes = [];
        window.qaPcmDispatch = [];
        window.qaPcmPeak = 0;
        const NativeSocket = WebSocket;
        window.WebSocket = class extends NativeSocket {
          constructor(url, ...options) {
            super(url, ...options);
            if (new URL(this.url).pathname === '/api/v1/voice-stream') {
              window.qaVoiceSocket = this;
              this.addEventListener('close', event => window.qaCloseCodes.push({ code: event.code, at: Date.now() }));
            }
          }
          send(frame) {
            if (new URL(this.url).pathname === '/api/v1/voice-stream' && typeof frame === 'string'
                && JSON.parse(frame).type === 'client.audio.append') {
              const now = performance.now();
              window.qaPcmDispatch = window.qaPcmDispatch.filter(at => now - at < 100);
              window.qaPcmDispatch.push(now);
              window.qaPcmPeak = Math.max(window.qaPcmPeak, window.qaPcmDispatch.length);
            }
            super.send(frame);
          }
        };
        const startAudio = AudioBufferSourceNode.prototype.start;
        AudioBufferSourceNode.prototype.start = function (...args) {
          window.qaPlayback++;
          return startAudio.apply(this, args);
        };
        const media = navigator.mediaDevices;
        if (media) {
          const original = media.getUserMedia.bind(media);
          media.getUserMedia = async function (...args) {
            window.qaCapture++;
            const stream = await original(...args);
            window.qaTracks.push(...stream.getTracks());
            return stream;
          };
        }
      });
    }
    async function login(page, role, password) {
      await page.goto(origin + '/dev/login');
      assert.equal(await page.evaluate(() => window.isSecureContext && !!navigator.mediaDevices), true);
      await page.getByLabel('Email', {exact: true}).fill(role + '@relay.example.test');
      await page.getByLabel('Mật khẩu', {exact: true}).fill(password);
      await page.getByRole('button', {name: 'Đăng nhập', exact: true}).click();
      await page.waitForURL(url => url.pathname.startsWith('/' + role + '/'), {timeout: 20_000});
    }
    if (local) {
      const startedAt = new Date().toISOString();
      const rider = await loginWithEmulator(customer, origin, cfg.GSM_QA_CUSTOMER_PHONE);
      console.log('8080 customer authenticated through Emulator OTP');
      let agent = await loginWithEmulator(operator, origin, cfg.GSM_QA_OPERATOR_PHONE);
      if (agent.user.role === 'CUSTOMER' && args.includes('--provision-operator')) {
        grantNewQaOperator(agent.user.user_id, startedAt);
        await operator.context().clearCookies();
        console.log('QA operator provisioned; waiting for the same-number cooldown');
        await delay(Math.max(0, agent.resendAt - Date.now()) + 1000);
        agent = await loginWithEmulator(operator, origin, cfg.GSM_QA_OPERATOR_PHONE);
      }
      assert.equal(rider.user.role, 'CUSTOMER');
      assert.equal(agent.user.role, 'OPERATOR');
      await operator.waitForURL(url => url.pathname === '/operator/queue');
    } else await Promise.all([login(customer, 'customer', cfg.GSM_QA_CUSTOMER_PASSWORD), login(operator, 'operator', cfg.GSM_QA_OPERATOR_PASSWORD)]);
    console.log('Authenticated both real roles on secure loopback');
    await customer.goto(origin + '/customer/call');
    if (local) await command(customer, () => button(customer, 'Bắt đầu cuộc gọi').click(), '/calls', 201);
    else await expect(customer.getByRole('heading', {name: 'Hỗ trợ qua tổng đài viên'})).toBeVisible({timeout: 12_000});
    const { data } = await command(customer, () => button(customer, 'Gặp nhân viên hỗ trợ').click(), '/handoffs', 201);
    assert.match(data.handoff_request_id, /^[a-f0-9-]{36}$/i, 'Expected a new QA handoff');
    const row = operator.getByRole('row').filter({ hasText: '#' + data.handoff_request_id.slice(0, 8) });
    if (local) await button(operator, 'Tải lại hàng chờ').click();
    await button(row, 'Nhận hỗ trợ').click({ timeout: 15_000 });
    await expect(operatorMic).toBeVisible();
    ownOperatorWorkspace = `/operator/calls/${data.handoff_request_id}`;
    if (local) {
      const assignedPath = new URL(operator.url()).pathname;
      await operator.goBack();
      await expect(operator).toHaveURL(/\/operator\/queue$/);
      await operator.goForward();
      assert.equal(new URL(operator.url()).pathname, assignedPath);
      await expect(operatorMic).toBeVisible();
      await operator.reload();
      await expect(operatorMic).toBeVisible();
      await customer.getByRole('link', { name: 'Gọi trợ lý', exact: true }).click();
      await expect(customer.locator('[data-frame="C1"]')).toBeVisible();
      await customer.locator('#handoff-header-button').click();
      await expect(customer.getByRole('heading', { name: 'Nhân viên đã tiếp nhận' })).toBeVisible();
      console.log('Operator Back, Forward, reload and customer header reopened the same assigned case');
    }
    await expect(operatorOn).toBeDisabled();
    await expect(operatorFrame.getByText('Nội dung cuộc trò chuyện',{exact:true})).toHaveCount(0);
    await expect(operatorFrame.getByText('Ngữ cảnh khách',{exact:true})).toHaveCount(0);
    await operator.getByRole('button', {name: 'Mời khách trao đổi', exact: true}).click({timeout: 15_000});
    await customer.getByRole('button', {name: 'Từ chối', exact: true}).click({timeout: 15_000});
    await expect(operator.getByText('Khách đã từ chối lời mời')).toBeVisible({timeout: 15_000});
    assert.deepEqual(audio.map(x => x.sockets), [0, 0]);
    assert.deepEqual(await Promise.all([customer, operator].map(p => p.evaluate(() => window.qaCapture))), [0, 0]);
    console.log('Claim and explicit decline reached both views; zero audio sockets and mic calls');
    assert.equal(await customer.evaluate(() => {
      const value = JSON.parse(sessionStorage.getItem('gsm08:active-support') ?? 'null');
      return !!(value?.actorId && value?.callId && value?.handoffId);
    }), true);
    await customer.bringToFront();
    await customer.reload();
    await expect(customer.locator('#handoff-header-button')).toBeVisible({timeout: 12_000});
    await operator.getByRole('button', {name: 'Mời khách trao đổi', exact: true}).click({timeout: 15_000});
    const badge = customer.getByRole('button', { name: /Gặp nhân viên hỗ trợ, 1 lời mời/ });
    const accept = button(customer, 'Chấp nhận');
    await customer.bringToFront();
    await expect(accept.or(badge)).toBeVisible({ timeout: 15_000 });
    if (!(await accept.isVisible())) await badge.click();
    const [accepted] = await Promise.all([
      customer.waitForResponse(result => new URL(result.url()).pathname.endsWith('/voice-invitations/answer') &&
        result.request().method() === 'POST'),
      accept.click({ timeout: 5_000 }),
    ]);
    assert.equal(accepted.status(), 200);
    assert.equal((await accepted.json()).data.status, 'ACCEPTED');
    console.log('Cookie session restored after refresh; second invitation accepted');
    await customer.getByRole('button', {name: 'Kết nối cuộc gọi hỗ trợ', exact: true}).click({timeout: 10_000});
    await operatorOn.click({timeout: 10_000});
    await expect.poll(() => audio[0].sockets + audio[1].sockets, {timeout: 15_000}).toBeGreaterThanOrEqual(2);
    await setCapturing(customerMic, true);
    await expect.poll(() => Math.min(...audio.map(x => x.received)), {timeout: 15_000}).toBeGreaterThan(0);
    for (const page of [customer, operator]) {
      await expect.poll(() => page.evaluate(() => window.qaPlayback), { timeout: 10_000 }).toBeGreaterThan(0);
    }
    console.log('Both browsers received real relay events and scheduled synthetic PCM playback');
    async function assertNoPolicyClose(before = Infinity) {
      const counts = await Promise.all([customer, operator].map(page => page.evaluate(cutoff =>
        window.qaCloseCodes.filter(event => event.code === 1008 && (cutoff === null || event.at < cutoff)).length,
      Number.isFinite(before) ? before : null)));
      assert.deepEqual(counts, [0, 0], 'Unexpected 1008 before ending the assigned case');
    }
    async function verifyDuplex(label) {
      const start = audio.map(x => ({ sent: x.sent, received: x.received, closed: x.closed }));
      const until = Date.now() + duplexSeconds * 1000;
      let stalls = 0;
      while (Date.now() < until) {
        if (stressUi) {
          // Keep Chromium's audio thread running while alternating busy UI threads.
          await (stalls % 2 ? customer : operator).evaluate(() => {
            const until = performance.now() + 750;
            while (performance.now() < until) { /* simulate a long main-thread task */ }
          });
          stalls++;
        }
        await delay(Math.min(2000, Math.max(0, until - Date.now())));
        await assertNoPolicyClose();
      }
      const minimum = duplexSeconds * (stressUi ? 20 : 30);
      assert.ok(audio.every((x, index) => x.sent - start[index].sent >= minimum
        && x.received - start[index].received >= minimum && x.closed === start[index].closed),
      `${label}: both peers must sustain duplex media without a socket close`);
      const peak = await Promise.all([customer, operator].map(page => page.evaluate(() => window.qaPcmPeak)));
      assert.ok(peak.every(count => count <= 7), `Unexpected PCM burst over 100ms (customer/operator): ${peak}`);
      console.log(`${label}: duplex ${duplexSeconds}s, ${stalls} UI stalls, PCM peak/100ms: ${peak}`);
    }
    await verifyDuplex('Initial connection');
    if (local) {
      const [beforeClosed, beforeSockets] = [audio[0].closed, audio[0].sockets];
      await customer.context().setOffline(true);
      try {
        await customer.evaluate(() => window.qaVoiceSocket.close(4000));
        await delay(150);
      } finally { await customer.context().setOffline(false); }
      await expect.poll(() => audio[0].closed).toBeGreaterThan(beforeClosed);
      await expect.poll(() => audio[0].sockets, { timeout: 15000 }).toBeGreaterThan(beforeSockets);
      const before = audio.map(x => x.received);
      await expect.poll(() => Math.min(...audio.map((x, i) => x.received - before[i])), { timeout: 15000 }).toBeGreaterThan(0);
      console.log('Short network interruption reopened the socket and resumed PCM in both directions');
    }
    await setCapturing(customerMic, false);
    await expect.poll(async () => {
      const before = audio.map(x => ({ sent: x.sent, received: x.received }));
      await customer.waitForTimeout(500);
      return audio[0].sent === before[0].sent && audio[1].received === before[1].received
        && audio[0].received > before[0].received;
    }, { timeout: 7000, message: 'Customer mute must stop only its direction after in-flight frames drain' }).toBe(true);
    if (local) {
      const unexpectedWrites = [];
      const watch = request => {
        const path = new URL(request.url()).pathname;
        if (request.method() === 'POST' && /\/api\/v1\/(?:calls|bookings|handoffs|operator\/handoffs\/[^/]+\/bookings)$/.test(path)) {
          unexpectedWrites.push(path);
        }
      };
      customer.on('request', watch);
      operator.on('request', watch);
      const previousSockets = audio[0].sockets;
      const ticketPath = '**/stream-tickets';
      let blockedTicket = false;
      const blockTicket = route => { blockedTicket = true; return route.abort('internetdisconnected'); };
      await customer.route(ticketPath, blockTicket);
      await customer.context().setOffline(true);
      try {
        // Close the most recently opened voice socket. Avoid relying on a stale window reference after reconnect.
        const openSocket = await customer.evaluate(() => {
          if (window.qaVoiceSocket?.readyState !== WebSocket.OPEN) return false;
          window.qaVoiceSocket.close(4000);
          return true;
        });
        assert.ok(openSocket, 'Expected a live socket before the long outage');
        await delay(3500);
      } finally {
        await customer.context().setOffline(false);
        await customer.unroute(ticketPath, blockTicket);
      }
      const reconnect = button(customerMic, 'Kết nối lại cuộc gọi hỗ trợ');
      const recovery = await Promise.race([
        reconnect.waitFor({ state: 'visible', timeout: 12000 }).then(() => 'manual'),
        expect.poll(() => audio[0].sockets - previousSockets, { timeout: 12000 })
          .toBeGreaterThan(0).then(() => 'automatic'),
      ]);
      assert.ok(blockedTicket || recovery === 'manual', 'Expected the first reconnect to hit the offline window');
      if (recovery === 'manual') await reconnect.click();
      else {
        await expect(customerMic.getByRole('button')).toHaveAttribute('aria-pressed', 'false');
        const before = audio[0].sent;
        await delay(500);
        assert.equal(audio[0].sent, before, 'Automatic reconnect must preserve customer mute');
      }
      await expect.poll(() => audio[0].sockets, { timeout: 15000 }).toBeGreaterThan(previousSockets);
      const before = audio.map(x => x.received);
      await setCapturing(customerMic, true);
      await expect.poll(() => Math.min(...audio.map((x, i) => x.received - before[i])), { timeout: 15000 }).toBeGreaterThan(0);
      await verifyDuplex('After long outage');
      assert.equal(new URL(operator.url()).pathname, ownOperatorWorkspace);
      assert.equal(await customer.evaluate(() => JSON.parse(sessionStorage.getItem('gsm08:active-support')).handoffId), data.handoff_request_id);
      assert.equal(unexpectedWrites.length, 0, 'Recovery must not create a call, handoff or booking');
      customer.off('request', watch);
      operator.off('request', watch);
      await setCapturing(customerMic, false);
      console.log(`Long outage blocked the automatic ticket request; ${recovery} recovery resumed duplex PCM in the original case`);
    }
    const muted = audio[1].received;
    await setCapturing(customerMic, true);
    await expect.poll(() => audio[1].received, {timeout: 5000}).toBeGreaterThan(muted);
    console.log('Customer mute stopped its outgoing PCM only; unmute restored it');
    await setCapturing(operatorMic, false, 'Enter');
    await expect.poll(async () => {
      const before = audio.map(x => ({ sent: x.sent, received: x.received }));
      await operator.waitForTimeout(500);
      return audio[1].sent === before[1].sent && audio[0].received === before[0].received
        && audio[1].received > before[1].received;
    }, {timeout: 7000, message: 'Operator mute stops only its own outgoing direction'}).toBe(true);
    const operatorMuted = audio[0].received;
    await setCapturing(operatorMic, true, 'Enter');
    await expect.poll(() => audio[0].received, {timeout: 5000}).toBeGreaterThan(operatorMuted);
    console.log('Operator compact mic keyboard mute and unmute preserve incoming audio');
    const output = process.env.GSM_RELAY_QA_OUTPUT;
    if (output) {
      fs.mkdirSync(output, {recursive:true});
      for (const [width,height] of [[1366,768],[1440,900]]) {
        await operator.setViewportSize({width,height});
        for (const [theme,label] of [['light','Sáng'],['dark','Tối']]) {
          await button(operator,label).click();
          await expect(operator.locator('html')).toHaveAttribute('data-theme',theme);
          await expect(operator.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
          await expect(operatorOff).toBeInViewport({ratio:1});
          await expect(button(operator,'Kết thúc cuộc gọi')).toBeInViewport({ratio:1});
          const dimensions = await operator.evaluate(() => {
            const page = document.scrollingElement;
            return [page.clientWidth,page.clientHeight,page.scrollWidth,page.scrollHeight];
          });
          assert.deepEqual(dimensions,[width,height,width,height]);
          await operator.screenshot({
            path:path.join(output,'O2-human-mic-'+theme+'-'+width+'x'+height+'.png'),
            animations:'disabled',
          });
        }
      }
    }
    const trip = local && args.includes('--book') ? await bookWithVietMap(customer, operator, data.handoff_request_id) : null;
    await operator.getByRole('button', {name: 'Kết thúc cuộc gọi', exact: true}).click();
    await assertNoPolicyClose();
    const ended = await command(operator, () => button(operator, 'Xác nhận kết thúc').click(), '/resolve', 200);
    const endStarted = ended.request.timing().startTime;
    assert.ok(endStarted > 0, 'Expected the browser timestamp of the resolve request');
    ownOperatorWorkspace = undefined;
    await expect.poll(() => audio.every(x => x.sockets > 0 && x.closed === x.sockets), { timeout: 15_000 }).toBe(true);
    const atClose = audio.map(x => x.received);
    await customer.waitForTimeout(700);
    assert.deepEqual(audio.map(x => x.received), atClose);
    for (const page of [customer, operator]) {
      await expect.poll(
        () => page.evaluate(() => window.qaTracks.length > 0 && window.qaTracks.every(track => track.readyState === 'ended')),
        { timeout: 10_000 },
      ).toEqual(true);
    }
    await assertNoPolicyClose(endStarted);
    console.log('Ending closed both media sockets, stopped relay chunks and released browser mic tracks');
    if (trip) await verifyHistory(customer, trip);
  } finally {
    if (ownOperatorWorkspace) {
      try {
        if (new URL(operator.url()).pathname !== ownOperatorWorkspace) await operator.goto(origin + ownOperatorWorkspace);
        if (new URL(operator.url()).pathname === ownOperatorWorkspace) {
          await button(operator, 'Kết thúc cuộc gọi').click({ timeout: 3000 });
          await command(operator, () => button(operator, 'Xác nhận kết thúc').click({ timeout: 3000 }), '/resolve', 200);
          console.log('Closed the QA case created by this run');
        }
      } catch { console.warn('The requested cleanup of this run’s QA case could not be verified'); }
    }
    await Promise.all([browser.close(), otherBrowser.close()]);
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
