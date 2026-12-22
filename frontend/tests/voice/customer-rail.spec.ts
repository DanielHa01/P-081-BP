import { randomUUID } from 'node:crypto';
import { join } from 'node:path';
import { expect, test, type WebSocketRoute } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };
import { applyRouteDraft } from '../route-draft-fixture';

type Json = Record<string, unknown>;
type FixtureWindow = Window & { decideMicrophone: (allowed: boolean) => void; micRequests: number; fixtureGain: AudioParam };
const socketUrl = 'ws://127.0.0.1:58082/api/v1/voice-stream';
const capture = process.env.GSM_RECORD_CALL_MOTION === '1';

test.use({ baseURL: 'http://127.0.0.1:5189' });

test('customer C1/C2 uses one call and updates the desktop rail from actual voice state', async ({ page }, info) => {
  test.setTimeout(210_000);
  const reviewDir = process.env.GSM_CALL_REVIEW_DIR;
  await page.addInitScript(() => {
    const fixture = window as unknown as FixtureWindow;
    fixture.micRequests = 0;
    const permission = Object.assign(new EventTarget(), { state: 'prompt', onchange: null });
    const query = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = (name) => {
      if (name.name === 'microphone') return Promise.resolve(permission as PermissionStatus);
      if (name.name === 'geolocation') return Promise.reject(new Error('Geolocation is isolated in this voice fixture'));
      return query(name);
    };
    navigator.mediaDevices.getUserMedia = async () => {
      fixture.micRequests++;
      const permitted = await new Promise<boolean>((resolve) => { fixture.decideMicrophone = resolve; });
      permission.state = permitted ? 'granted' : 'denied';
      permission.dispatchEvent(new Event('change'));
      if (!permitted) throw new DOMException('Fixture denied the microphone', 'NotAllowedError');
      const context = new AudioContext({ sampleRate: 16000 });
      const tone = context.createOscillator();
      const gain = context.createGain();
      const output = context.createMediaStreamDestination();
      gain.gain.value = .03;
      tone.connect(gain).connect(output);
      tone.start();
      await context.resume();
      fixture.fixtureGain = gain.gain;
      return output.stream;
    };
  });

  const { data: call, meta } = structuredClone(examples.fixtures.find(({ name }) => name === '03_call_snapshot')!.value) as { data: Json; meta: Json };
  const callId = String(call.call_session_id);
  const snapshot = call.state_snapshot as Json;
  const stops = snapshot.route as Json;
  const pickup = { ...stops.pickup as Json, display_address: 'Ga Hà Nội', location: { lat: 21.0245, lng: 105.8412 } };
  const dropoff = { ...stops.dropoff as Json, display_address: 'Công viên Thống Nhất', location: { lat: 21.0129, lng: 105.8436 } };
  snapshot.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
  snapshot.candidate_sets = { pickup: null, dropoff: null };
  snapshot.fallback = { manual_input_allowed: true, retry_count: 0 };
  call.context_revision = 0;
  const user = { user_id: randomUUID(), display_name: 'Khách QA', role: 'CUSTOMER' };
  const challengeId = randomUUID();
  const login = { access_token: 'synthetic-customer-rail-token', token_type: 'Bearer', expires_in: 900, user };
  let creates = 0, tickets = 0, seq = 0, quotes = 0, ends = 0;
  let selectedDropoff: unknown;
  let confirmedDropoff: unknown;
  await page.route('**/ready', (route) => route.fulfill({ headers: { 'Access-Control-Allow-Origin': '*' }, json: { status: 'ready', capabilities: { ai_voice_available: true, human_audio_available: true, voice_endpoint_origin: 'ws://127.0.0.1:58082' } } }));
  await page.route('**/api/v1/**', (route) => {
    const request = route.request();
    const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5189',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { data, meta } });
    if (path.endsWith('/auth/otp/request')) return send({ challenge_id: challengeId, expires_at: new Date(Date.now() + 180_000).toISOString(), resend_after_s: 60 });
    if (path.endsWith('/auth/otp/verify')) return send(login);
    if (path.endsWith('/auth/me')) return send(user);
    if (path.endsWith('/calls') && request.method() === 'POST') { creates++; return send(call, 201); }
    if (path.endsWith('/stream-tickets')) {
      tickets++;
      return send({ ticket: 'synthetic-customer-rail-ticket', expires_at: new Date(Date.now() + 30_000).toISOString(),
        websocket_url: socketUrl, call_session_id: callId, participant_role: 'CUSTOMER', resume_after_seq: 0 });
    }
    if (path.endsWith('/events')) return send({ events: [], next_after_seq: 0, has_more: false, resync_required: false });
    if (path.endsWith('/route-draft')) {
      const command = request.postDataJSON() as Json;
      selectedDropoff = command.candidate_id;
      return send(applyRouteDraft(call, command));
    }
    if (path.endsWith('/route-confirmations')) {
      const command = request.postDataJSON() as Json;
      confirmedDropoff = command.dropoff_candidate_id;
      call.context_revision = Number(call.context_revision) + 1;
      snapshot.route = { ...snapshot.route as Json, confirmed: true, confirmed_context_revision: call.context_revision };
      return send(call);
    }
    if (path.endsWith('/end')) {
      ends++;
      call.status = 'ENDED';
      call.ended_at = new Date().toISOString();
      return send(call);
    }
    if (path.endsWith(callId)) return send(call);
    if (path.endsWith('/quotes')) {
      quotes++;
      return route.fulfill({ status: 409, headers, json: examples.fixtures.find(({ name }) => name === 'error_STALE_CONTEXT')!.value });
    }
    return route.fulfill({ status: 404, headers });
  });

  const messages: Array<{ type: string; payload: Json; call_session_id: string }> = [];
  const sockets: WebSocketRoute[] = [];
  const push = (type: string, payload: Json, cursor?: number) => sockets[0].send(JSON.stringify({ version: '1.0', type,
    event_id: randomUUID(), call_session_id: callId, payload, occurred_at: new Date().toISOString(), seq: cursor }));
  await page.routeWebSocket(socketUrl, (socket) => {
    sockets.push(socket);
    socket.onMessage((value) => {
      const message = JSON.parse(String(value)) as (typeof messages)[number];
      messages.push(message);
      if (message.type === 'client.ping') push('server.pong', { nonce: message.payload.nonce });
    });
  });
  const button = (name: string) => page.getByRole('button', { name, exact: true });
  const rail = page.locator('.call-main[data-desktop-voice]');
  const micStatus = rail.locator('.voice-mic-feedback');
  const map = page.locator('.route-stage > .hanoi-map');
  const shot = async (frame: string) => {
    if (!capture && !(reviewDir && ['customer-speaking', 'agent-speaking', 'sidebar-expanded', 'sidebar-compact'].includes(frame))) return;
    for (const [theme, suffix] of [['Sáng', 'light'], ['Tối', 'dark']]) {
      await button(theme).click();
      await expect(button(theme)).toHaveAttribute('aria-pressed', 'true');
      await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0); });
      await page.screenshot({ path: reviewDir ? join(reviewDir, `${frame}-${suffix}.png`) : info.outputPath(`${frame}-${suffix}.png`), animations: 'disabled',
        style: '.skip-link:not(:focus), .login-feedback-host, .call-toast-region { visibility: hidden; }' });
    }
    await button('Sáng').click();
  };
  const checkSpace = async (frame: string, record = false) => {
    for (const [width, height] of [[1366, 768], [1440, 900], [1920, 1080], [2560, 1440], [780, 600]]) {
      for (const scale of [1, 1.25, 1.5]) {
        const viewport = { width: Math.round(width / scale), height: Math.round(height / scale) };
        await page.setViewportSize(viewport);
        const desktop = width >= 1366;
        await expect(rail).toHaveCount(desktop ? 1 : 0);
        await page.evaluate(() => window.scrollTo(0, 0));
        if (desktop) {
          await expect(button('Kết thúc cuộc gọi'), `${frame} ${viewport.width}×${viewport.height}`).toBeInViewport({ ratio: 1 });
          await expect(button('Nhập bằng tay')).toBeInViewport({ ratio: 1 });
          await expect.poll(() => page.locator('.call-grid').evaluate(grid => {
            const rail = grid.querySelector('.call-main')!.getBoundingClientRect();
            const map = grid.querySelector('.route-stage')!.getBoundingClientRect();
            return Math.abs(map.left - rail.right);
          })).toBeLessThan(1);
        }
        const layout = await page.locator('.call-grid').evaluate(grid => {
          const get = (selector: string) => grid.querySelector(selector)?.getBoundingClientRect();
          const rail = get('.call-main')!, map = get('.route-stage')!, area = get('.ai-call-content');
          const panel = get('.transcript-panel')!, end = get('.call-end')!;
          const empty = get('.transcript-panel > .muted');
          const railTrack = Number.parseFloat(getComputedStyle(grid).gridTemplateColumns);
          return { horizontalOverflow: document.documentElement.scrollWidth - innerWidth, railWidth: rail.width, railTrack,
            mapX: map.x, railX: rail.x, transcript: get('.transcript-list')?.height, area: area?.height,
            unused: area ? area.bottom - panel.bottom : 0, footerVisible: end.bottom <= innerHeight + 1,
            emptyFits: !empty || empty.bottom <= panel.bottom };
        });
        expect(layout.horizontalOverflow).toBeLessThanOrEqual(0);
        if (desktop) {
          expect(layout.railTrack / viewport.width).toBeCloseTo(Math.max(320 / viewport.width, .26), 2);
          expect(layout.unused).toBeLessThan(2);
          expect(layout.emptyFits, `${frame} ${viewport.width}×${viewport.height}`).toBe(true);
          if (frame.startsWith('long')) expect(layout.transcript, `${frame} ${viewport.width}×${viewport.height}`).toBeGreaterThan(65);
        } else expect(layout.mapX).toBeCloseTo(layout.railX, 0);
        if (reviewDir && record) console.log(`${frame} ${width}x${height} ${scale} ${JSON.stringify(layout)}`);
        if (desktop && frame.startsWith('long') && scale === 1.5 && viewport.width <= 960) {
          await expect(rail.getByText(/Lượt 22\./)).toBeInViewport();
          await expect.poll(() => page.locator('.route-stage').evaluate(stage => {
            const top = stage.querySelector('.route-stage-top')!.getBoundingClientRect().bottom;
            const bottom = stage.querySelector('.route-stage-bottom')!.getBoundingClientRect().top;
            return [...stage.querySelectorAll('.hanoi-station-pin, .thong-nhat-pin')].every(pin => {
              const rect = pin.getBoundingClientRect();
              return rect.top >= top && rect.bottom + 7 <= bottom;
            });
          })).toBe(true);
          if (reviewDir) await page.screenshot({ path: join(reviewDir, `${viewport.width}x${viewport.height}-${frame}.png`), animations: 'disabled' });
        }
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  };
  const decide = (allowed: boolean) => page.evaluate((value) => (window as unknown as FixtureWindow).decideMicrophone(value), allowed);

  await page.goto('/login');
  await page.getByLabel('Địa chỉ email').fill('qa-voice@example.test');
  await button('Nhận mã OTP').click();
  await page.getByLabel('Mã xác minh gồm 6 chữ số').fill('000123');
  await button('Xác minh và đăng nhập').click();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(page.locator('[data-frame=C1]')).toBeVisible();
  await expect(rail.getByText('Sẵn sàng hỗ trợ')).toBeVisible();
  expect(creates).toBe(0);
  await map.evaluate((node) => (node as HTMLElement).dataset.fixtureInstance = 'original-map');
  const mapBounds = await map.boundingBox();
  await shot('c1');
  await button('Bắt đầu cuộc gọi').press('Enter');
  await expect(page.locator('[data-frame=C2]')).toBeVisible();
  await expect(micStatus).toHaveText('Mic đang tắt');
  await checkSpace('empty');
  await button('Tối').click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  await checkSpace('empty-dark');
  await button('Sáng').click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  await button('Bật microphone').click();
  await expect(micStatus).toHaveText('Đang chờ quyền microphone');
  if (capture) await page.waitForTimeout(350);
  await decide(false);
  await expect(micStatus).toHaveText('Microphone chưa được cấp quyền');
  await expect(rail.getByRole('alert')).toContainText('Không mở được microphone');
  expect(tickets).toBe(0);
  if (capture) await page.waitForTimeout(500);
  await button('Thử lại kết nối thoại').click();
  await decide(true);
  await expect.poll(() => messages.some(({ type }) => type === 'client.session.start')).toBe(true);
  await expect(micStatus).toHaveText('Đang kết nối mic');
  if (capture) await page.waitForTimeout(300);
  push('server.session.ready', { actor_role: 'CUSTOMER', controller: 'AGENT', context_revision: 0, audio_epoch: 0,
    last_event_seq: 0, replay_status: 'OK', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20 });
  await expect(micStatus).toHaveText('Mic đang thu âm');
  const dockMic = rail.locator('button.pet-mic-button');
  await dockMic.evaluate((node) => (node as HTMLElement).dataset.fixtureInstance = 'original-mic');
  await expect(dockMic).toHaveAttribute('data-capturing', 'true');
  await expect(page.locator('.call-audio-status-slot')).toBeHidden();
  const meter = () => rail.evaluate((node) => Number((node as HTMLElement).style.getPropertyValue('--mic-level')));
  await expect.poll(meter).toBeGreaterThan(0);
  const quiet = await meter();
  await page.evaluate(() => { (window as unknown as FixtureWindow).fixtureGain.value = .22; });
  await expect.poll(meter).toBeGreaterThan(quiet * 3);
  await expect(rail.locator('.pet-mic-stage')).toHaveAttribute('data-wave-source', 'customer');
  await shot('customer-speaking');
  await button('Tắt mic').focus();
  await page.setViewportSize({ width: 911, height: 512 });
  await expect(button('Kết thúc cuộc gọi')).toBeInViewport({ ratio: 1 });
  await expect(button('Tắt mic')).toBeFocused();
  await expect(dockMic).toHaveAttribute('data-capturing', 'true');
  await page.setViewportSize({ width: 1440, height: 900 });
  await button('Tắt mic').press('Enter');
  await expect(micStatus).toHaveText('Mic đang tắt');
  await expect(dockMic).toHaveAttribute('data-capturing', 'false');
  await expect.poll(meter).toBe(0);
  if (capture) await page.waitForTimeout(350);
  await button('Bật microphone').press('Enter');
  await expect(micStatus).toHaveText('Mic đang thu âm');
  await expect(dockMic).toHaveAttribute('data-fixture-instance', 'original-mic');

  const turn = messages.filter(({ type }) => type === 'client.audio.start').at(-1);
  push('server.transcript.final', { turn_id: turn?.payload.turn_id, message_id: randomUUID(), speaker: 'CUSTOMER',
    text_redacted: 'Đón tôi ở Ga Hà Nội, đến Công viên Thống Nhất.', confidence: .99 }, ++seq);
  for (const [slot, stop, pin] of [['pickup', pickup, '.hanoi-station-pin'], ['dropoff', dropoff, '.thong-nhat-pin']] as const) {
    snapshot.route = { ...snapshot.route as Json, [slot]: stop };
    call.context_revision = Number(call.context_revision) + 1;
    push('server.state.updated', { context_revision: call.context_revision, audio_epoch: 0, resource: 'CALL' }, ++seq);
    await expect(map.locator(pin)).toContainText(stop.display_address);
    await expect(page.locator('.extracted-trip-card')).toContainText(stop.display_address);
  }
  await expect(rail.getByText('Đón tôi ở Ga Hà Nội, đến Công viên Thống Nhất.', { exact: true })).toBeVisible();
  await shot('sidebar-expanded');
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  const collapse = button('Thu gọn trợ lý');
  await expect(collapse).toHaveAttribute('aria-controls', 'ride-call-tools');
  const stage = page.locator('.call-grid');
  const backing = map.locator('.hanoi-map-roads');
  await expect.poll(async () => Math.abs((await backing.boundingBox())!.x - (await stage.boundingBox())!.x)).toBeLessThan(1);
  const openBounds = (await backing.boundingBox())!;
  const hitbox = (await collapse.boundingBox())!;
  expect(hitbox.width).toBe(44);
  expect(hitbox.x).toBeGreaterThanOrEqual((await rail.boundingBox())!.x + (await rail.boundingBox())!.width + 4);
  expect(await collapse.evaluate(node => {
    const {x, y, width, height} = node.getBoundingClientRect();
    return node.contains(document.elementFromPoint(x + width / 2, y + height / 2));
  })).toBe(true);
  await collapse.press('Enter');
  const expand = button('Mở rộng trợ lý');
  await expect(expand).toBeFocused();
  await expect(expand).toHaveAttribute('aria-expanded', 'false');
  await expect(rail.locator('.floating-sidebar-state')).toHaveText('Mic đang thu');
  await expect(button('Nhập bằng tay')).toHaveCount(0);
  await expect(rail.locator('.voice-panel')).toHaveAttribute('inert', '');
  await expect.poll(async () => Math.round((await rail.boundingBox())!.width)).toBe(70);
  await expect.poll(async () => (await map.boundingBox())!.width).toBeGreaterThan(mapBounds!.width + 200);
  await expect.poll(() => backing.boundingBox()).toEqual(openBounds);
  await expect(dockMic).toHaveAttribute('data-capturing', 'true');
  await shot('sidebar-compact');
  await expand.press('Enter');
  await expect(collapse).toBeFocused();
  await expect.poll(() => map.boundingBox()).toEqual(mapBounds);
  await expect(rail.getByText('Đón tôi ở Ga Hà Nội, đến Công viên Thống Nhất.', { exact: true })).toBeVisible();
  await expect(dockMic).toHaveAttribute('data-fixture-instance', 'original-mic');
  await expect(dockMic).toHaveAttribute('data-capturing', 'true');
  await checkSpace('short');
  await button('Tối').click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  await checkSpace('short-dark');
  await button('Sáng').click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  for (const viewport of [{width: 1440, height: 900}, {width: 1200, height: 760}]) {
    await page.setViewportSize(viewport);
    await expect(button('Nhập bằng tay')).toBeInViewport({ ratio: 1 });
    await expect(button('Kết thúc cuộc gọi')).toBeInViewport({ ratio: 1 });
    await expect.poll(() => page.locator('.route-stage').evaluate(stage => {
      const top = stage.querySelector('.route-stage-top')!.getBoundingClientRect().bottom;
      const bottom = stage.querySelector('.route-stage-bottom')!.getBoundingClientRect().top;
      const notice = stage.querySelector('.call-map-status-slot .planner-map-notice')?.getBoundingClientRect();
      if (!notice || notice.height === 0 || notice.bottom > top) return false;
      return [...stage.querySelectorAll('.hanoi-station-pin, .thong-nhat-pin')].every(pin => {
        const rect = pin.getBoundingClientRect();
        return rect.top >= Math.max(top, notice.bottom) && rect.bottom + 7 <= bottom;
      });
    })).toBe(true);
  }
  await page.setViewportSize({width: 1440, height: 900});
  await shot('c2');

  const responseId = randomUUID();
  push('server.response.started', { response_id: responseId, audio_epoch: 0, kind: 'AGENT_TTS' });
  await expect(rail.getByText('Đang chuẩn bị câu trả lời')).toBeVisible();
  const pcm = Buffer.alloc(640);
  for (let i = 0; i < 320; i++) pcm.writeInt16LE(Math.round(6500 * Math.sin(i * Math.PI / 20)), i * 2);
  for (let index = 0; index < 210; index++) {
    push('server.audio.chunk', { response_id: responseId, audio_epoch: 0, chunk_index: index, pcm_s16le_base64: pcm.toString('base64') });
  }
  await expect(rail.getByText('Trợ lý đang trả lời', { exact: true })).toBeVisible();
  await expect(button('Tắt mic')).toHaveCount(0);
  await expect(rail.locator('.pet-mic-stage')).toHaveAttribute('data-wave-source', 'operator');
  await expect(rail.locator('.pet-voice-mouth')).toBeVisible();
  await expect.poll(() => rail.evaluate(node => Number((node as HTMLElement).style.getPropertyValue('--support-remote-level')))).toBeGreaterThan(.1);
  await shot('agent-speaking');
  await expect(button('Kết thúc cuộc gọi')).toBeInViewport({ ratio: 1 });
  await button('Ngắt phản hồi').press('Enter');
  await expect.poll(() => messages.filter(({ type }) => type === 'client.interrupt').length).toBe(1);
  push('server.audio.cancelled', { response_id: responseId, audio_epoch: 1, reason: 'BARGE_IN' }, ++seq);
  await expect(rail.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'false');
  await expect(rail.locator('.pet-voice-mouth')).toHaveCount(0);
  await expect(map).toHaveAttribute('data-fixture-instance', 'original-map');
  expect(await map.boundingBox()).toEqual(mapBounds);
  expect(creates).toBe(1);
  expect(tickets).toBe(1);
  expect(sockets).toHaveLength(1);
  expect(messages.filter(({ type }) => type === 'client.session.start').map(({ call_session_id }) => call_session_id)).toEqual([callId]);
  expect(await page.evaluate(() => (window as unknown as FixtureWindow).micRequests)).toBe(2);
  expect(quotes).toBe(0);

  const legacyPickup = { ...pickup, display_address: '7PG7XWWR+23 Xã Gia Lâm,Thành phố Hà Nội' };
  const candidates = Array.from({ length: 5 }, (_, index) => {
    const name = index < 2
      ? `Nhà văn hóa — XWRW+${index === 0 ? 'CF7' : 'CH7'}, Xã Gia Lâm`
      : `Cổng ${index + 1}, số 12/3 Đường 3/2, Xã Gia Lâm, Thành phố Hà Nội`;
    return { candidate_id: randomUUID(), label: name, address: { ...dropoff, display_address: name,
      place_ref: `rail-review-${index}`, location: { lat: 21.0129 + index / 1000, lng: 105.8436 } } };
  });
  const candidateSet = (items: Json[]) => ({
    candidate_set_id: randomUUID(), expires_at: new Date(Date.now() + 300_000).toISOString(), candidates: items,
  });
  for (let index = 1; index <= 22; index++) {
    push('server.transcript.final', { turn_id: randomUUID(), message_id: randomUUID(), speaker: 'CUSTOMER',
      text_redacted: `Lượt ${index}. Tôi muốn tới số 12/3 Đường 3/2 ở Xã Gia Lâm, xin giúp tôi kiểm tra lại địa chỉ.`, confidence: .99 }, ++seq);
    if (index === 12) push('server.transcript.caption', { speaker: 'AGENT', audio_epoch: 1,
      text: 'Đón tại 7PG7XWWR+23MJ, Xã Gia Lâm,Thành phố Hà Nội.' });
  }
  const scroll = rail.getByRole('region', { name: 'Hội thoại và chọn địa chỉ' });
  const transcript = scroll.getByRole('list', { name: 'Các lượt nói' });
  await expect(transcript.getByText(/Lượt 22\./)).toHaveCount(1);
  await checkSpace('long', true);
  await button('Tối').click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  await checkSpace('long-dark', true);
  await page.setViewportSize({ width: 2560, height: 1440 });
  await expect(rail.getByText(/Lượt 22\./)).toBeInViewport();
  if (reviewDir) await page.screenshot({ path: join(reviewDir, '2560x1440-dark-full-transcript.png'), animations: 'disabled' });
  snapshot.route = { pickup: legacyPickup, dropoff: null, confirmed: false, confirmed_context_revision: null };
  snapshot.candidate_sets = {
    pickup: candidateSet([{ candidate_id: randomUUID(), label: legacyPickup.display_address, address: legacyPickup }]),
    dropoff: candidateSet(candidates),
  };
  call.context_revision = Number(call.context_revision) + 1;
  push('server.state.updated', { context_revision: call.context_revision, audio_epoch: 1, resource: 'CALL' }, ++seq);
  const footer = button('Kết thúc cuộc gọi');
  const dropoffOptions = scroll.getByRole('group', { name: 'Điểm đến', exact: true });
  const last = dropoffOptions.getByRole('radio', { name: /Cổng 5/ });
  await expect(scroll.getByRole('radio')).toHaveCount(5);
  await expect(scroll.getByRole('radio', { name: /Nhà văn hóa, Xã Gia Lâm — Ghim 1/ })).toHaveCount(1);
  await expect(scroll.getByRole('radio', { name: /Nhà văn hóa, Xã Gia Lâm — Ghim 2/ })).toHaveCount(1);
  await expect(transcript.getByText('Đón tại Xã Gia Lâm, Thành phố Hà Nội.')).toHaveCount(1);
  await expect(page.locator('.extracted-trip-card')).toContainText('Xã Gia Lâm, Thành phố Hà Nội');
  await expect(page.locator('.extracted-trip-card')).not.toContainText('7PG7XWWR');
  await expect.poll(() => transcript.evaluate(el => el.scrollHeight - el.scrollTop - el.clientHeight)).toBeLessThan(2);
  for (const [width, height] of [[911, 512], [960, 600], [1366, 768], [1440, 900], [1920, 1080], [2560, 1440]]) {
    await page.setViewportSize({ width, height });
    for (const [theme, suffix] of [['Sáng', 'light'], ['Tối', 'dark']]) {
      await button(theme).click();
      await expect(button(theme)).toHaveAttribute('aria-pressed', 'true');
      await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
      await expect(scroll).toHaveCSS('scrollbar-width', 'none');
      await scroll.evaluate(el => { el.scrollTop = 0; });
      await expect(footer).toBeInViewport({ ratio: 1 });
      await expect(button('Nhập bằng tay')).toBeInViewport({ ratio: 1 });
      await expect(page.locator('.desktop-workspace > .sidebar')).toBeInViewport({ ratio: 1 });
      await expect(button('Chọn điểm đến')).toHaveCount(0);
      await expect(button('Chọn điểm đón')).toHaveCount(0);
      const layout = await rail.evaluate(el => {
        const bounds = (selector: string) => el.querySelector(selector)!.getBoundingClientRect();
        const area = bounds('.ai-call-content');
        const mic = bounds('.pet-mic-button');
        const wave = bounds('.support-mic-waves');
        const end = bounds('.call-end');
        const transcriptBottom = bounds('.transcript-list').bottom;
        const clarificationTop = bounds('.call-voice-actions').top;
        const map = document.querySelector('.route-stage')!.getBoundingClientRect();
        const containsFooter = document.elementFromPoint(end.x + end.width / 2, end.y + end.height / 2)?.closest('.call-end');
        return {
          x: Math.abs(mic.x + mic.width / 2 - wave.x - wave.width / 2),
          y: Math.abs(mic.y + mic.height / 2 - wave.y - wave.height / 2),
          footer: !!containsFooter && area.bottom <= end.top && end.bottom <= map.bottom,
          transcriptFits: transcriptBottom <= clarificationTop && transcriptBottom <= bounds('.transcript-panel').bottom &&
            transcriptBottom <= area.bottom,
          bodyHeight: document.documentElement.scrollHeight,
          contentHeight: area.height,
          railWidth: el.getBoundingClientRect().width,
          transcriptHeight: bounds('.transcript-list').height,
        };
      });
      if (reviewDir) console.log(`${width}x${height} ${suffix} ${JSON.stringify(layout)}`);
      expect(layout).toMatchObject({ footer: true, bodyHeight: height, transcriptFits: true });
      expect(layout.x).toBeLessThanOrEqual(1);
      expect(layout.y).toBeLessThanOrEqual(1);
      expect(layout.transcriptHeight).toBeGreaterThan(width <= 960 ? 65 : 82);
      await transcript.focus();
      await transcript.press('Home');
      await expect(transcript.getByText('Đón tôi ở Ga Hà Nội, đến Công viên Thống Nhất.')).toBeInViewport();
      await transcript.press('End');
      await expect(transcript.getByText(/Lượt 22\./)).toBeInViewport();
      if (reviewDir) await page.screenshot({ path: join(reviewDir, `${width}x${height}-${suffix}-transcript.png`), animations: 'disabled' });
      const firstDropoff = dropoffOptions.getByRole('radio').first();
      await transcript.press('Tab');
      await expect(firstDropoff).toBeFocused();
      await expect(firstDropoff).toBeInViewport();
      await last.scrollIntoViewIfNeeded();
      await expect(last).toBeInViewport();
      await expect(footer).toBeInViewport({ ratio: 1 });
      if (reviewDir) await page.screenshot({ path: join(reviewDir, `${width}x${height}-${suffix}-clarification.png`), animations: 'disabled' });
    }
  }
  await last.focus();
  await last.press('Space');
  await expect.poll(() => selectedDropoff).toBe(candidates.at(-1)?.candidate_id);
  const confirmRoute = button('Xác nhận hành trình & xem giá');
  await expect(confirmRoute).toBeEnabled();
  await confirmRoute.click();
  await expect.poll(() => confirmedDropoff).toBe(candidates.at(-1)?.candidate_id);
  await expect.poll(() => quotes).toBe(1);
  await footer.click();
  await expect.poll(() => ends).toBe(1);
});
