import { randomUUID } from 'node:crypto';
import { join } from 'node:path';
import { applyRouteDraft, storeAddressCandidates } from '../route-draft-fixture';
import { pickAddress } from '../address-choice';
import { expect, test, type Locator, type Page, type TestInfo, type WebSocketRoute } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

type Json = Record<string, unknown>;
const fixture = (name: string) => structuredClone(examples.fixtures.find((item) => item.name === name)!.value) as { data: Json; meta: Json };
const socketUrl = 'ws://127.0.0.1:58082/api/v1/voice-stream';
const headers = {
  'Access-Control-Allow-Origin': process.env.GSM_DESKTOP_VOICE_QA_ORIGIN || 'http://127.0.0.1:5188',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
};
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true });

async function expectScanLayout(page: Page) {
  const scan = page.locator('.booking-stage[data-frame="C55a"] .scan-screen-frame');
  await expect.poll(() => scan.evaluate((root) => {
    const rect = (selector: string) => root.querySelector(selector)!.getBoundingClientRect();
    const frame = root.getBoundingClientRect();
    const grid = root.closest('.call-grid')!.getBoundingClientRect();
    const rail = rect('.scan-sidebar');
    const railStyle = getComputedStyle(root.querySelector('.scan-sidebar')!);
    const flow = getComputedStyle(root.querySelector('.scan-flow-layout')!);
    const map = rect('.scan-map-panel');
    const background = rect('.scan-map-bg > *');
    const paint = root.querySelector('.scan-map-bg :is(.planner-live-map, .hanoi-map-roads)')?.getBoundingClientRect();
    const radar = rect('.radar-field');
    const pin = rect('.radar-center-dot');
    const near = (a: number, b: number) => Math.abs(a - b) <= 2;
    return {
      fillsGrid: near(frame.left, grid.left) && near(frame.right, grid.right),
      placement: near(rail.top, map.top + parseFloat(railStyle.marginTop)) &&
        near(rail.right + parseFloat(railStyle.marginRight) + (parseFloat(flow.columnGap) || 0), map.left) &&
        near(rail.bottom + parseFloat(railStyle.marginBottom), map.bottom),
      reachesRight: near(map.right, frame.right),
      mapFilled: near(map.width, background.width) && near(map.height, background.height) && map.height >= 300,
      paintBehindRail: !!paint && near(paint.left, frame.left) && near(paint.right, frame.right),
      radarVisible: radar.width > 0 && radar.left >= map.left - 1 && radar.right <= map.right + 1,
      pinVisible: pin.width > 0 && pin.left > map.left && pin.right < map.right && pin.top > map.top && pin.bottom < map.bottom,
    };
  })).toEqual({ fillsGrid: true, placement: true, reachesRight: true, mapFilled: true, paintBehindRail: true, radarVisible: true, pinVisible: true });
}

async function observeScan(page: Page) {
  await page.evaluate(() => {
    const scanTiming = { scan: 0, result: 0 };
    Object.assign(window, { scanTiming });
    const observer = new MutationObserver(() => {
      const visible = (selector: string) => !!document.querySelector(selector)?.getClientRects().length;
      if (!scanTiming.scan && visible('[data-frame="C55a"] .scan-screen-frame')) scanTiming.scan = performance.now();
      if (scanTiming.scan && visible('[data-frame="C55b"] .booking-code')) {
        scanTiming.result = performance.now();
        observer.disconnect();
      }
    });
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-frame'] });
  });
  return () => page.evaluate(() => (window as unknown as { scanTiming: { scan: number; result: number } }).scanTiming);
}

async function signIn(page: Page, role: 'customer' | 'operator') {
  await page.route('**/ready', route => route.fulfill({ headers, json: {
    status: 'ready', capabilities: { human_audio_available: true, ai_voice_available: true, voice_endpoint_origin: 'ws://127.0.0.1:58082' },
  } }));
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill(role + '@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await button(page, 'Đăng nhập').click();
}

function frame(callId: string, type: string, payload: Json, seq?: number, eventId = randomUUID() as string) {
  return JSON.stringify({ version: '1.0', type, event_id: eventId, call_session_id: callId, occurred_at: new Date().toISOString(), payload, seq });
}

async function captureReview(page: Page, info: TestInfo, id: string) {
  if (process.env.GSM_RECORD_CALL_MOTION === '1' && !['C5', 'C55a', 'C55b', 'C6'].includes(id)) return;
  for (const theme of ['Sáng', 'Tối']) {
    await button(page, theme).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme === 'Sáng' ? 'light' : 'dark');
    await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
    if (process.env.GSM_VERIFY_MAP_CANVAS === '1' && ['C1', 'C2', 'C3', 'O2', 'O2-addresses'].includes(id)) {
      await expect(page.locator('.vietmapgl-canvas:visible')).toBeVisible({ timeout: 15000 });
      await expect(page.locator('.map-loading:visible')).toHaveCount(0, { timeout: 15000 });
      if (id.startsWith('O2')) {
        await expect(page.locator('.operator-map-wrap').getByRole('img', { name: 'Vị trí khách đã chia sẻ' })).toBeVisible({ timeout: 15000 });
      }
    }
    if (['C3', 'C4', 'C5', 'C55a'].includes(id)) {
      const stage = page.locator('[data-frame="' + id + '"]');
      await expect(page.locator('.call-audio-status-slot')).toHaveCount(0);
      await expect(stage.locator('.voice-mic-feedback')).toHaveCount(0);
      const header = await page.locator('.desktop-workspace > .sidebar').boundingBox();
      const bounds = await stage.boundingBox();
      expect(bounds?.y).toBeCloseTo(header!.y + header!.height, 0);
      if (id === 'C3') {
        await expect(button(page, 'Xác nhận hành trình & xem giá')).toBeInViewport();
        expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(901);
      }
      if (id === 'C5') {
        await expect(stage.locator('.consent-review-content')).toHaveCSS('scrollbar-width', 'none');
        await expect(button(page, 'Xác nhận đặt xe')).toBeInViewport();
        await expect(button(page, 'Sửa hành trình')).toBeInViewport();
      }
    }
    await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0); });
    await page.screenshot({ path: info.outputPath(`${id}-${theme}.png`), animations: 'disabled' });
    if (await page.evaluate(() => document.documentElement.scrollHeight > innerHeight)) {
      await page.screenshot({ path: info.outputPath(`${id}-${theme}-full.png`), animations: 'disabled', fullPage: true });
    }
  }
}

test('voice, manual entry, booking and human support use the same call', async ({ page }, info) => {
  test.setTimeout(90_000);
  const recordMotion = process.env.GSM_RECORD_CALL_MOTION === '1';
  const liveMap = process.env.GSM_VERIFY_MAP_CANVAS === '1';
  await page.emulateMedia({ reducedMotion: recordMotion ? 'no-preference' : 'reduce' });
  await page.addInitScript(() => {
    const cues: string[] = [];
    Object.assign(window, { fixtureArrivalCues: cues });
    document.addEventListener('animationstart', (event) => {
      if (event.animationName === 'map-point-arrival' || event.animationName === 'trip-point-arrival') cues.push(event.animationName);
    });
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      const tone = audio.createOscillator();
      const gain = audio.createGain();
      const microphone = audio.createMediaStreamDestination();
      gain.gain.value = 0.2;
      tone.connect(gain).connect(microphone);
      tone.start();
      await audio.resume();
      return microphone.stream;
    };
  });
  const arrivalCues = () => page.evaluate(() => (window as unknown as { fixtureArrivalCues: string[] }).fixtureArrivalCues);
  const { data: call, meta } = fixture('03_call_snapshot');
  const quote = fixture('07_quote_response').data;
  const confirmation = fixture('09_confirmation_response').data;
  const booked = fixture('14_booking_confirmed_200').data;
  const { data: ticket } = fixture('17_handoff');
  const callId = String(call.call_session_id);
  const state = call.state_snapshot as Json;
  const initialRoute = state.route as Json;
  const pickup = { ...initialRoute.pickup as Json, display_address: 'Ga Hà Nội', location: { lat: 21.0245, lng: 105.8412 } };
  const dropoff = { ...initialRoute.dropoff as Json, display_address: 'Công viên Thống Nhất', location: { lat: 21.0129, lng: 105.8436 } };
  const editedPickup = { ...pickup, display_address: 'Cửa Nam, Ga Hà Nội', place_ref: 'synthetic-gate-south', location: { lat: 21.0239, lng: 105.8409 } };
  const pickupId = randomUUID();
  const dropoffId = randomUUID();
  const sockets: WebSocketRoute[] = [];
  const messages: Array<{ type: string; payload: Json }> = [];
  let revision = 0;
  let epoch = 0;
  let seq = 0;
  let callPosts = 0;
  let bookingPosts = 0;
  let endPosts = 0;
  let ticketPosts = 0;
  let utterances = 0;
  let finishBooking!: () => void;
  const bookingReply = new Promise<void>((resolve) => { finishBooking = resolve; });
  let releaseMotorbike!: () => void;
  const motorbikeReply = new Promise<void>((resolve) => { releaseMotorbike = resolve; });
  call.context_revision = revision;
  state.fallback = { manual_input_allowed: true, retry_count: 0 };
  state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
  state.candidate_sets = { pickup: null, dropoff: null };
  const expires = new Date(Date.now() + 300_000).toISOString();
  Object.assign(quote, { call_session_id: callId, expires_at: expires });
  const car = { ...(quote.options as Json[])[0], vehicle_category: 'CAR',
    route: { provider: 'GOOGLE', travel_mode: 'DRIVE', distance_m: 5000, duration_s: 780 } };
  quote.options = [car, { ...car, option_id: randomUUID(), rank: 2, fare_vnd: 56000, service_name: 'Xe máy hai bánh — fixture',
    vehicle_category: 'MOTORBIKE', route: { provider: 'GOOGLE', travel_mode: 'TWO_WHEELER', distance_m: 4600, duration_s: 650 } }];
  Object.assign(confirmation, { call_session_id: callId, expires_at: expires });
  Object.assign(booked, { call_session_id: callId, confirmation_request_id: confirmation.confirmation_request_id,
    pickup: { ...editedPickup, display_address: 'Cửa Nam, Ga Hà Nội XWRW+CF7, Thành phố Hà Nội' }, dropoff });
  ticket.call_session_id = callId;
  const count = (type: string) => messages.filter((message) => message.type === type).length;
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const body = request.postDataJSON() as Json | null;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { meta, data } });
    if (path.endsWith('/auth/login')) return send({
      access_token: 'synthetic-journey-token', token_type: 'Bearer', expires_in: 900,
      user: { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' },
    });
    if (path.endsWith('/stream-tickets')) {
      ticketPosts++;
      return send({ ticket: 'synthetic-voice-journey-ticket', expires_at: new Date(Date.now() + 30_000).toISOString(), websocket_url: socketUrl,
        call_session_id: callId, participant_role: 'CUSTOMER', resume_after_seq: seq });
    }
    if (path.endsWith('/calls')) { callPosts++; return send(call); }
    if (path.endsWith('/end')) { endPosts++; call.status = 'ENDED'; call.ended_at = new Date().toISOString(); return send(call); }
    if (path.endsWith(callId)) return send(call);
    if (path.endsWith('/address-candidates')) {
      const isPickup = body?.slot === 'PICKUP';
      const candidateSet = { candidate_set_id: randomUUID(), candidates: [{
        candidate_id: isPickup ? pickupId : dropoffId, address: isPickup ? editedPickup : dropoff,
        label: isPickup ? 'Cửa Nam, Ga Hà Nội' : 'Công viên Thống Nhất',
      }, {
        candidate_id: randomUUID(), address: isPickup ? pickup : dropoff,
        label: isPickup ? 'Ga Hà Nội, sảnh phía tây' : 'Công viên, lối phụ',
      }], expires_at: expires };
      const result = { call_session_id: callId, context_revision: ++revision, slot: body?.slot, ...candidateSet };
      storeAddressCandidates(call, result);
      return send(result);
    }
    if (path.endsWith('/route-draft')) {
      const result = applyRouteDraft(call, body);
      revision = Number(result.context_revision);
      return send(result);
    }
    if (path.endsWith('/address-suggestions')) return send({ suggestions: [] });
    if (path.endsWith('/route-preview')) {
      const route = state.route as Json;
      expect(body?.expected_context_revision).toBe(revision);
      const bike = body?.vehicle_category === 'MOTORBIKE';
      const geometry = [route.pickup, route.dropoff].map((value) => {
        const location = (value as { location: { lat: number; lng: number } }).location;
        return [location.lng, location.lat];
      });
      geometry.splice(1, 0, bike ? [105.84, 21.0195] : [105.8444, 21.0188]);
      if (recordMotion && bike) await motorbikeReply;
      return send({ call_session_id: callId, context_revision: revision, vehicle_category: body?.vehicle_category,
        route: { provider: 'VIETMAP', travel_mode: bike ? 'TWO_WHEELER' : 'DRIVE', distance_m: bike ? 2100 : 1800, duration_s: bike ? 303 : 360 },
        map_route: { provider: 'VIETMAP', profile: bike ? 'vietmap/motorcycle' : 'vietmap/car',
          geometry: { type: 'LineString', coordinates: geometry }, expires_at: expires, warnings: [] } });
    }
    if (path.endsWith('/route-confirmations')) {
      call.context_revision = ++revision;
      expect(body).toMatchObject({ pickup_candidate_id: pickupId, dropoff_candidate_id: dropoffId, expected_context_revision: revision - 1 });
      state.route = { ...state.route as Json, confirmed: true, confirmed_context_revision: revision };
      return send(call);
    }
    if (path.endsWith('/quotes') || path.endsWith(String(quote.quote_id))) return send({ ...quote, context_revision: revision });
    if (path.endsWith('/confirmation-requests')) return send({ ...confirmation, context_revision: revision });
    if (path.endsWith('/presentations')) return send({
      event_id: randomUUID(), confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN',
      completed: true, recorded_at: new Date().toISOString(), summary_hash: confirmation.summary_hash,
    });
    if (path.endsWith('/bookings') && request.method() === 'POST') {
      bookingPosts++;
      expect(request.headers()['idempotency-key']).toBe(confirmation.confirmation_request_id);
      await bookingReply;
      return send(booked, 201);
    }
    if (path.endsWith('/handoffs') && request.method() === 'POST') {
      call.status = 'WAITING_HUMAN';
      return send(ticket, 201);
    }
    if (path.endsWith('/voice-invitations/answer')) {
      ticket.voice_invitation = request.postDataJSON();
      return send(ticket.voice_invitation as Json);
    }
    if (path.endsWith(String(ticket.handoff_request_id))) return send(ticket);
    return route.fulfill({ status: 404, headers });
  });
  await page.routeWebSocket(socketUrl, (socket) => {
    sockets.push(socket);
    socket.onMessage((raw) => {
      const message = JSON.parse(String(raw)) as { type: string; payload: Json };
      messages.push(message);
      if (message.type === 'client.session.start') {
        const controller = call.status === 'HUMAN_ACTIVE' ? 'HUMAN' : 'AGENT';
        socket.send(frame(callId, 'server.session.ready', {
          actor_role: 'CUSTOMER', controller, context_revision: revision, audio_epoch: epoch,
          last_event_seq: seq, replay_status: 'OK', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20,
        }));
        if (controller === 'HUMAN') {
          socket.send(frame(callId, 'server.human.peer', { audio_epoch: epoch, relay_generation: randomUUID() }));
        }
      }
      if (message.type === 'client.ping') socket.send(frame(callId, 'server.pong', { nonce: message.payload.nonce }));
      if (message.type === 'client.audio.commit' && !message.payload.relay_generation) {
        const turn = ++utterances;
        const said = turn === 1 ? 'Đón tôi ở Ga Hà Nội.' : turn === 2 ? 'Đến Công viên Thống Nhất.' : 'Lượt nói kiểm thử.';
        socket.send(frame(callId, 'server.transcript.final', {
          turn_id: message.payload.turn_id, message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: said, confidence: 1,
        }, ++seq));
        if (turn <= 2) {
          const isPickup = turn === 1;
          const slot = isPickup ? 'pickup' : 'dropoff';
          const address = isPickup ? pickup : dropoff;
          storeAddressCandidates(call, { slot: isPickup ? 'PICKUP' : 'DROPOFF', context_revision: ++revision, expires_at: expires,
            candidate_set_id: randomUUID(), candidates: [{ candidate_id: isPickup ? pickupId : dropoffId, address, label: address.display_address }] });
          state.route = { ...state.route as Json, [slot]: address };
          socket.send(frame(callId, 'server.state.updated', { context_revision: revision, audio_epoch: epoch, resource: 'CALL' }, ++seq));
        }
      }
    });
  });
  await signIn(page, 'customer');
  await expect(page.locator('#qa-tools')).toHaveCount(0);
  const pins = page.locator(liveMap ? '.map-point-label' : '.hanoi-station-pin, .thong-nhat-pin');
  await captureReview(page, info, 'C1');
  if (liveMap) {
    await expect(page.locator('.vietmapgl-canvas')).toBeVisible({ timeout: 15000 });
    await expect(page.locator('.map-loading')).toHaveCount(0, { timeout: 15000 });
  }
  await expect(pins).toHaveCount(0);
  await button(page, 'Bắt đầu cuộc gọi').click();
  await button(page, 'Bật microphone').click();
  await expect.poll(() => count('client.audio.append')).toBeGreaterThan(1);
  if (recordMotion) await page.waitForTimeout(800);
  await button(page, 'Kết thúc lượt nói').focus();
  await page.keyboard.press('Space');
  await expect(pins).toHaveCount(1);
  if (recordMotion) await expect.poll(async () => (await arrivalCues()).length).toBe(liveMap ? 2 : 1);
  await expect(button(page, 'Bật microphone')).toBeVisible();
  await button(page, 'Bật microphone').click();
  await expect.poll(() => count('client.audio.start')).toBe(2);
  if (recordMotion) await page.waitForTimeout(600);
  await button(page, 'Kết thúc lượt nói').click();
  await expect(pins).toHaveCount(2);
  await expect(page.locator('.extracted-trip-card')).toContainText('Công viên Thống Nhất');
  if (recordMotion) {
    const expectedCues = liveMap ? 4 : 2;
    await expect.poll(async () => (await arrivalCues()).length).toBe(expectedCues);
    const responseId = randomUUID();
    sockets[0].send(frame(callId, 'server.response.started', { response_id: responseId, kind: 'AGENT_TTS', audio_epoch: epoch }));
    for (let index = 0; index < 45; index++) sockets[0].send(frame(callId, 'server.audio.chunk', {
      response_id: responseId, audio_epoch: epoch, chunk_index: index, pcm_s16le_base64: Buffer.alloc(640).toString('base64'),
    }));
    sockets[0].send(frame(callId, 'server.response.finished', { response_id: responseId, audio_epoch: epoch, last_chunk_index: 44 }));
    await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'true');
    await expect(page.locator('.voice-mascot')).toHaveAttribute('data-speaking', 'false');
    if (liveMap) {
      const pin = page.locator('.map-point-label.pickup');
      const xBefore = (await pin.boundingBox())!.x;
      await page.mouse.move(1050, 355);
      await page.mouse.down();
      await page.mouse.move(1130, 355, { steps: 8 });
      await page.mouse.up();
      await expect.poll(async () => Math.abs((await pin.boundingBox())!.x - xBefore)).toBeGreaterThan(30);
      await page.waitForTimeout(450);
      const moved = (await pin.boundingBox())!.x;
      const read = page.waitForResponse((response) => response.request().method() === 'GET' && response.url().endsWith(callId));
      sockets[0].send(frame(callId, 'server.state.updated', { context_revision: revision, audio_epoch: epoch, resource: 'CALL' }, ++seq));
      await read;
      await page.waitForTimeout(250);
      expect((await pin.boundingBox())!.x).toBeCloseTo(moved, 0);
    }
    expect(await arrivalCues()).toHaveLength(expectedCues);
  } else expect(await arrivalCues()).toEqual([]);
  await captureReview(page, info, 'C2');
  const framesBeforeManual = count('client.audio.append');
  await button(page, 'Bật microphone').click();
  await expect.poll(() => count('client.audio.start')).toBe(3);
  await expect.poll(() => count('client.audio.append')).toBeGreaterThan(framesBeforeManual);
  await button(page, 'Nhập bằng tay').click();
  await expect(page.locator('.call-main')).toBeHidden();
  await expect(page.getByText('Micro tạm dừng khi nhập tay.')).toHaveCount(0);
  await expect.poll(() => count('client.audio.commit')).toBe(3);
  async function interrupt(id: string, expected: number) {
    await expect(page.locator(`[data-frame="${id}"]`)).toBeVisible();
    const responseId = randomUUID();
    sockets[0].send(frame(callId, 'server.response.started', { response_id: responseId, kind: 'AGENT_TTS', audio_epoch: epoch }));
    const interrupt = button(page, 'Ngắt phản hồi');
    await interrupt.focus();
    await page.keyboard.press('Enter');
    await page.keyboard.press('Enter');
    await expect.poll(() => count('client.interrupt')).toBe(expected);
    sockets[0].send(frame(callId, 'server.audio.cancelled', { response_id: responseId, audio_epoch: ++epoch, reason: 'BARGE_IN' }, ++seq));
    await expect(button(page, 'Bật microphone')).toBeVisible();
  }
  await expect(page.getByText('Tuyến xem trước · ô tô')).toBeVisible();
  const routeMap = page.getByRole('region', { name: 'Bản đồ VietMap', exact: true });
  if (liveMap) await expect(routeMap).toHaveAttribute('data-route', 'vietmap/car', { timeout: 15000 });
  try {
    await button(page, 'Xe máy').click();
    if (recordMotion) {
      await expect(page.locator('.planner-map-header').getByText('Đang tìm tuyến xe máy…')).toBeVisible();
      await page.waitForTimeout(380);
    }
  } finally { releaseMotorbike(); }
  await expect(page.locator('.planner-map-header')).toContainText('2,1 km');
  await expect(page.getByText('Tuyến xem trước · xe máy')).toBeVisible();
  if (liveMap) await expect(routeMap).toHaveAttribute('data-route', 'vietmap/motorcycle');
  if (recordMotion) await page.waitForTimeout(950);
  await button(page, 'Ô tô').click();
  await expect(page.getByText('Tuyến xem trước · ô tô')).toBeVisible();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Cửa Nam');
  await button(page, 'Tìm điểm đón').click();
  await pickAddress(page, 'Điểm đón', 'Cửa Nam, Ga Hà Nội');
  await expect(page.getByLabel('Điểm đến', { exact: true })).toHaveValue('Công viên Thống Nhất');
  await expect(page.getByText('Tuyến xem trước · ô tô')).toBeVisible();
  await captureReview(page, info, 'C3');
  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(button(page, 'Xác nhận hành trình & xem giá')).toBeInViewport();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(721);
  await page.setViewportSize({ width: 1440, height: 900 });
  await button(page, 'Quay lại trợ lý giọng nói').click();
  await expect(page.getByText('Đón tôi ở Ga Hà Nội.', { exact: true })).toBeVisible();
  await expect(page.locator('.extracted-trip-card')).toContainText('Cửa Nam, Ga Hà Nội');
  await expect(button(page, 'Bật microphone')).toBeVisible();
  expect(count('client.audio.start')).toBe(3);
  await interrupt('C2', 1);
  await button(page, 'Xác nhận hành trình & xem giá').click();
  await expect(page.locator('.call-main')).toBeHidden();
  await expect(page.locator('.mini-call-floating button')).toHaveCount(0);
  await expect.poll(() => page.locator('.fare-screen-layout').evaluate(el => Math.ceil(el.getBoundingClientRect().bottom) >= window.innerHeight)).toBe(true);
  await expect(page.locator('.fare-panel-status').getByRole('button', { name: 'Cuộc gọi', exact: true })).toBeVisible();
  await button(page, 'Xe máy').click();
  await expect(page.getByRole('radio', { name: /Xe máy hai bánh/ })).toBeVisible();
  await expect(page.locator('.service-tier-row img')).toHaveAttribute('src', /bike/);
  await button(page, 'Ô tô').click();
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
  await captureReview(page, info, 'C4');
  await page.getByRole('button', { name: /^Tiếp tục/ }).click();
  const mic = button(page, 'Bật microphone');
  const dialog = page.getByRole('dialog', { name: 'Bác xác nhận đặt chuyến này?' });
  await expect(dialog.getByRole('button', { name: 'Đổi loại xe' })).toBeEnabled();
  await expect(dialog.getByRole('region', { name: 'Thông tin chuyến cần kiểm tra' })).toBeVisible();
  await captureReview(page, info, 'C5');
  await page.setViewportSize({ width: 1100, height: 760 });
  const confirm = button(page, 'Xác nhận đặt xe');
  await confirm.focus();
  await expect(confirm).toBeFocused();
  await expect(confirm).toBeInViewport();
  await page.setViewportSize({ width: 1440, height: 900 });
  const timing = await observeScan(page);
  await page.keyboard.press('Enter');
  await expect(page.locator('[data-frame="C55a"]')).toBeVisible();
  const end = button(page, 'Kết thúc cuộc gọi');
  await expect(end).toBeHidden();
  await expect(page.locator('.scan-screen-frame')).toContainText('Đang gửi yêu cầu');
  await expect(page.locator('.radar-vehicle[data-category="CAR"] img[src*="oto"]')).toHaveCount(4);
  await expect(confirm).toHaveCount(0);
  expect(count('client.audio.commit')).toBe(3);
  expect(bookingPosts).toBe(1);
  expect(callPosts).toBe(1);
  expect(endPosts).toBe(0);
  expect(ticketPosts).toBe(1);
  expect(sockets).toHaveLength(1);
  const reviewDir = process.env.GSM_SCAN_REVIEW_DIR;
  try {
    await expect(page.locator('.scan-screen-frame')).not.toContainText('XWRW+CF7');
    // Keep the real loading layout mounted until both geometry checks finish.
    for (const [width, height, theme] of [[1366, 768, 'Sáng'], [1440, 900, 'Tối']] as const) {
      await page.setViewportSize({ width, height });
      await button(page, theme).press('Enter');
      await expect(button(page, theme)).toHaveAttribute('aria-pressed', 'true');
      await expectScanLayout(page);
      await expect(page.locator('[data-frame="C55b"] .booking-code')).toHaveCount(0);
      if (reviewDir) await page.screenshot({ path: join(reviewDir, `scan-${width}x${height}-${theme === 'Sáng' ? 'light' : 'dark'}.png`),
        animations: 'disabled' });
    }
  } finally {
    finishBooking();
  }
  const code = String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-');
  await expect(page.locator('[data-frame="C55b"] .booking-code')).toHaveText(code, { timeout: 10000 });
  const measured = await timing();
  expect(measured.scan).toBeGreaterThan(0);
  expect(measured.result - measured.scan).toBeGreaterThanOrEqual(5000);
  await info.attach('scan-timing', { body: JSON.stringify({ minimumMs: 5000, elapsedMs: measured.result - measured.scan }), contentType: 'application/json' });
  await expect(page.locator('.call-toast')).toContainText('Đặt xe thành công');
  await expect(page.getByRole('dialog').getByRole('heading')).toBeFocused();
  await captureReview(page, info, 'C55b');
  await button(page, 'Xem thông tin chuyến').press('Enter');
  await expect(page.locator('[data-frame="C6"] .booking-code')).toHaveText(code);
  await captureReview(page, info, 'C6');
  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(page.getByRole('link', { name: 'Xem chi tiết chuyến' })).toBeInViewport();
  await expect(button(page, 'Đặt chuyến mới')).toBeInViewport();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(721);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => Object.defineProperty(navigator.clipboard, 'writeText', {
    configurable: true, value: () => Promise.reject(new DOMException('Blocked', 'NotAllowedError')),
  }));
  await button(page, 'Sao chép mã').press('Enter');
  await expect(page.getByText(/Mã đã được chọn/)).toBeVisible();
  expect(await page.evaluate(() => window.getSelection()?.toString())).toBe(code);
  await page.evaluate(() => Object.defineProperty(navigator.clipboard, 'writeText', {
    configurable: true, value: () => Promise.resolve(),
  }));
  await button(page, 'Sao chép mã').click();
  await expect(button(page, 'Đã sao chép')).toBeVisible();
  await expect(end).toBeHidden();
  expect(bookingPosts).toBe(1);
  await expect(page.locator('#ride-call-tools')).toBeHidden();
  await button(page, 'Gặp nhân viên hỗ trợ').click();
  await expect(page.locator('[data-frame="H1"]')).toBeVisible();
  await expect(page.getByText('Mic đang tạm dừng', { exact: true })).toBeHidden();
  await expect(mic).toHaveCount(0);
  expect(count('client.session.start')).toBe(1);
  await captureReview(page, info, 'H1-waiting');
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  Object.assign(ticket, { status: 'CLAIMED', operator_id: randomUUID(), claimed_at: new Date().toISOString() });
  call.status = 'HUMAN_ACTIVE';
  await button(page, 'Cập nhật trạng thái').click();
  const invitation = page.getByRole('region', { name: 'Lời mời trao đổi với nhân viên' });
  const supportCard = page.locator('.calm-wait-card');
  await expect(invitation).toHaveCount(0);
  ticket.voice_invitation = { invitation_id: randomUUID(), status: 'PENDING' };
  await button(page, 'Cập nhật trạng thái').click();
  await expect(invitation).toBeVisible();
  await expect(invitation.locator('.call-toast-progress-fill')).toHaveCSS('animation-duration', '4s');
  await expect(invitation.locator('.call-toast-progress-fill')).toHaveCSS('background-image', /linear-gradient/);
  await expect(mic).toHaveCount(0);
  expect(count('client.session.start')).toBe(1);
  await expect(invitation).toHaveCSS('opacity', '1');
  await page.screenshot({ path: info.outputPath('H1-invitation.png') });
  await expect(invitation).toHaveCount(0);
  const unread = button(page, 'Gặp nhân viên hỗ trợ, 1 lời mời');
  await expect(unread).toBeVisible();
  await page.screenshot({ path: info.outputPath('H1-missed.png'), animations: 'disabled' });
  await page.getByRole('link', { name: 'Gọi trợ lý', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Thông tin chuyến đi của bác' })).toBeVisible();
  const homeDock = page.locator('#ride-call-tools .pet-control-dock');
  const homeMic = homeDock.getByRole('button', { name: 'Bắt đầu cuộc gọi' });
  const homeManual = homeDock.getByRole('button', { name: 'Nhập bằng tay' });
  await expect(homeMic).toBeDisabled();
  await expect(homeManual).toBeDisabled();
  for (const theme of ['Sáng', 'Tối']) {
    await button(page, theme).click();
    await expect(homeDock).toHaveCSS('display', 'grid');
    await expect(homeDock.locator('.pet-mic-stage[data-wave-source="idle"] .support-mic-waves')).toBeVisible();
    const mic = await homeMic.boundingBox();
    const manual = await homeManual.boundingBox();
    expect(manual!.y).toBeGreaterThan(mic!.y + mic!.height);
  }
  expect(count('client.session.start')).toBe(1);
  await unread.click();
  await expect(invitation).toBeVisible();
  await invitation.getByRole('button', { name: 'Từ chối' }).click();
  await expect(invitation).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Thông tin chuyến đi của bác' })).toBeVisible();
  expect(count('client.session.start')).toBe(1);
  ticket.voice_invitation = { invitation_id: randomUUID(), status: 'PENDING' };
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(invitation).toBeVisible();
  await invitation.getByRole('button', { name: 'Chấp nhận' }).click();
  await expect(page).toHaveURL(/\/customer\/call\?view=support$/);
  await button(page, 'Kết nối cuộc gọi hỗ trợ').click();
  await expect(page.locator('.handoff-unread')).toHaveCount(0);
  await expect.poll(() => count('client.session.start')).toBe(2);
  await expect(supportCard.getByRole('heading', { name: 'Đã kết nối kênh thoại hỗ trợ' })).toBeVisible();
  await expect(supportCard.getByRole('button', { name: 'Tắt micro' })).toBeVisible();
  await expect(supportCard.getByText(/Bác đang nói|Mic đang bật/)).toBeVisible();
  await expect(page.locator('.mini-call-floating')).toHaveCount(0);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await captureReview(page, info, 'H1-voice');
  await expect(button(page, 'Ngắt phản hồi')).toHaveCount(0);
  await end.click();
  await expect(page.getByText('Cuộc gọi đã kết thúc.', { exact: true })).toBeVisible();
  expect(endPosts).toBe(1);
  expect(callPosts).toBe(1);
  expect(bookingPosts).toBe(1);
  expect(count('client.interrupt')).toBe(1);
});

test('mini voice uses the quoted call to answer prices and select a vehicle, then preserves the receipt', async ({ page }, info) => {
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    // This fixture exercises playback acknowledgement without depending on an OS audio device clock.
    AudioContext.prototype.getOutputTimestamp = function () {
      return { contextTime: this.currentTime, performanceTime: performance.now() };
    };
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      const tone = audio.createOscillator();
      const gain = audio.createGain();
      const microphone = audio.createMediaStreamDestination();
      gain.gain.value = 0.2;
      tone.connect(gain).connect(microphone);
      tone.start();
      await audio.resume();
      return microphone.stream;
    };
  });
  const { data: call, meta } = fixture('03_call_snapshot');
  const callId = String(call.call_session_id);
  const state = call.state_snapshot as Json;
  const booked = fixture('14_booking_confirmed_200').data;
  const quote = fixture('07_quote_response').data;
  const expiry = new Date(Date.now() + 300000).toISOString();
  const bike = { ...(quote.options as Json[])[0], option_id: randomUUID(), service_name: 'Xe máy điện',
    vehicle_category: 'MOTORBIKE', fare_vnd: 56000,
    route: { provider: 'VIETMAP', travel_mode: 'TWO_WHEELER', distance_m: 4600, duration_s: 650 } };
  Object.assign(quote, { call_session_id: callId, context_revision: call.context_revision,
    expires_at: expiry, options: [...quote.options as Json[], bike] });
  const confirmation = fixture('09_confirmation_response').data;
  Object.assign(confirmation, { call_session_id: callId, quote_id: quote.quote_id, context_revision: call.context_revision,
    expires_at: expiry, selected_option_id: bike.option_id, vehicle_category: 'MOTORBIKE',
    amount_vnd: bike.fare_vnd, summary_text: 'Xe máy điện · 56.000 đ' });
  const actor = { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' };
  const bookingIdentity = {
    booking_id: booked.booking_id, booking_code: booked.booking_code, status: booked.status,
    fare_vnd: booked.fare_vnd, dispatch_mode: booked.dispatch_mode,
  };
  booked.call_session_id = callId;
  booked.pickup = { ...booked.pickup as Json, display_address: '7PG7XWWR+34 Xã Gia Lâm,Thành phố Hà Nội' };
  Object.assign(state, { current_booking_id: null, current_quote_id: null, current_confirmation_request_id: null });
  let writes = 0;
  let voiceTurn = 0;
  let playback = 0;
  let seq = 0;
  const lifecycle: string[] = [];
  let socket: WebSocketRoute;
  await page.route('**/api/v1/**', route => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const send = (data: Json) => route.fulfill({ headers, json: { data, meta } });
    if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-agent-booking-token', token_type: 'Bearer', expires_in: 900, user: actor });
    if (path.endsWith('/auth/me')) return send(actor);
    if (path.endsWith('/stream-tickets')) return send({ ticket: 'synthetic-booking-stream', expires_at: new Date(Date.now() + 30_000).toISOString(),
      websocket_url: socketUrl, call_session_id: path.split('/').at(-2), participant_role: 'CUSTOMER', resume_after_seq: 0 });
    if (path.endsWith('/calls')) {
      lifecycle.push('create');
      return send(call);
    }
    if (path.endsWith(`/${callId}/end`)) {
      lifecycle.push('end');
      return send({ ...call, status: 'ENDED', ended_at: new Date().toISOString() });
    }
    if (path.endsWith('/' + callId)) return send(call);
    if (path.endsWith('/quotes/' + quote.quote_id)) return send(quote);
    if (path.endsWith('/confirmation-requests/' + confirmation.confirmation_request_id)) return send(confirmation);
    if (path.endsWith('/presentations')) return send({
      event_id: randomUUID(), confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN',
      completed: true, recorded_at: new Date().toISOString(), summary_hash: confirmation.summary_hash,
    });
    if (path.endsWith('/events')) return send({ events: [], next_after_seq: 0, has_more: false, resync_required: false });
    if (path.endsWith('/bookings') && request.method() === 'POST') writes++;
    if (path.endsWith('/bookings/' + booked.booking_id)) return send(booked);
    return route.fulfill({ status: 404, headers });
  });
  await page.routeWebSocket(socketUrl, route => {
    socket = route;
    socket.onMessage(raw => {
      const { type, payload, call_session_id: sessionId } = JSON.parse(String(raw)) as { type: string; payload: Json; call_session_id: string };
      if (type === 'client.session.start') {
        lifecycle.push(`connect:${sessionId}`);
        route.send(frame(sessionId, 'server.session.ready', {
        actor_role: 'CUSTOMER', controller: 'AGENT', context_revision: call.context_revision, audio_epoch: 0,
        last_event_seq: 0, replay_status: 'OK', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20,
        }));
      }
      if (type === 'client.ping') route.send(frame(sessionId, 'server.pong', { nonce: payload.nonce }));
      if (type === 'client.audio.commit') {
        expect(sessionId).toBe(callId);
        voiceTurn++;
        const question = voiceTurn === 1 ? 'Xe máy giá bao nhiêu?' : 'Chọn xe máy giúp tôi';
        route.send(frame(callId, 'server.transcript.final', { turn_id: payload.turn_id,
          message_id: randomUUID(), speaker: 'CUSTOMER', text_redacted: question, confidence: 1 }, ++seq));
        const responseId = randomUUID();
        if (voiceTurn === 2) {
          state.current_confirmation_request_id = confirmation.confirmation_request_id;
          route.send(frame(callId, 'server.state.updated', { context_revision: call.context_revision, audio_epoch: 0, resource: 'CALL' }, ++seq));
        }
        route.send(frame(callId, 'server.response.started', { response_id: responseId, audio_epoch: 0, kind: 'AGENT_TTS' }));
        for (let index = 0; index < 16; index++) route.send(frame(callId, 'server.audio.chunk', {
          response_id: responseId, audio_epoch: 0, chunk_index: index, pcm_s16le_base64: Buffer.alloc(640).toString('base64'),
        }));
        route.send(frame(callId, 'server.response.finished', { response_id: responseId, audio_epoch: 0, last_chunk_index: 15 }));
      }
      if (type === 'client.playback.finished') playback++;
    });
  });
  await signIn(page, 'customer');
  await button(page, 'Bắt đầu cuộc gọi').click();
  await button(page, 'Bật microphone').click();
  await expect(page.getByText('Mic đang thu âm')).toBeVisible();
  state.current_quote_id = quote.quote_id;
  socket!.send(frame(callId, 'server.state.updated', { context_revision: call.context_revision, audio_epoch: 0, resource: 'CALL' }, ++seq));
  const mini = page.locator('.fare-panel-status .mini-call');
  const open = button(page, 'Cuộc gọi');
  await expect(open).toBeVisible();
  const before = (await mini.boundingBox())!;
  const fareBefore = (await page.locator('.fare-screen-layout').boundingBox())!;
  const fareMap = page.locator('.fare-route-map');
  const fareTiming = page.locator('.quote-validity');
  const fareRoute = page.locator('.fare-route-mini');
  const collapsedMap = (await fareMap.boundingBox())!;
  const collapsedTiming = await fareTiming.boundingBox();
  const collapsedRoute = await fareRoute.boundingBox();
  const reviewDir = process.env.GSM_SCAN_REVIEW_DIR;
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'mini-c4-collapsed.png') });
  await open.press('Enter');
  await expect(button(page, 'Tạm dừng micro')).toBeVisible();
  await expect(mini.locator('.mini-call-wave')).toHaveAttribute('data-wave-source', 'customer');
  const expanded = (await mini.boundingBox())!;
  expect(expanded.x + expanded.width).toBeCloseTo(before.x + before.width, 0);
  expect(expanded.y - before.y).toBe(60);
  expect(expanded.width).toBeGreaterThan(before.width);
  expect((await fareMap.boundingBox())!.y).toBeGreaterThan(collapsedMap.y);
  expect((await page.locator('.fare-screen-layout').boundingBox())!).toEqual(fareBefore);
  expect(lifecycle).toEqual(['create', `connect:${callId}`]);
  const verifyMiniFrames = async () => {
    const report = await mini.evaluate(async (element) => {
      const toggle = element.querySelector<HTMLButtonElement>('.mini-call-toggle')!;
      const hangup = element.querySelector<HTMLButtonElement>('.mini-call-end')!;
      const mic = element.querySelector<HTMLButtonElement>('.mini-call-mic')!;
      const panel = element.closest('.fare-voice-panel')!;
      const map = panel.querySelector('.fare-route-map')!;
      const row = element.closest('.fare-panel-status')!;
      const badge = row.querySelector(':scope > span')!;
      const openBox = element.getBoundingClientRect();
      const initialBadge = badge.getBoundingClientRect();
      const mapY = map.getBoundingClientRect().y;
      const frames: { width: number; gap: number | null; hit: boolean; rightDelta: number; mapDelta: number; rowGap: number; badgeFixed: boolean; rise: number }[] = [];
      const sample = () => {
        const box = element.getBoundingClientRect();
        const end = hangup.getBoundingClientRect();
        const collapse = toggle.getBoundingClientRect();
        const micBox = mic.getBoundingClientRect();
        const badgeBox = badge.getBoundingClientRect();
        const mapTop = map.getBoundingClientRect().y;
        const hit = (control: HTMLElement, rect: DOMRect) =>
          control.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
        frames.push({ width: box.width, gap: end.width ? collapse.left - end.right : null, rightDelta: Math.abs(box.right - openBox.right),
          mapDelta: mapTop - mapY, rowGap: parseFloat(getComputedStyle(row).marginBlockEnd),
          badgeFixed: badgeBox.y === initialBadge.y && badgeBox.x === initialBadge.x
            && (badgeBox.right <= box.left || badgeBox.bottom <= box.top) && box.bottom <= mapTop + 0.5,
          rise: openBox.y - box.y,
          hit: end.width ? end.width === 44 && end.height === 44 && collapse.width === 72 && collapse.height === 44
            && micBox.width === 44 && micBox.right <= end.left - 10 + 0.01 && hit(mic, micBox) && hit(hangup, end)
            && hit(toggle, collapse) : micBox.width === 0 && hit(toggle, collapse) });
      };
      const framesAfterToggle = async () => {
        toggle.click();
        const start = performance.now();
        while (performance.now() - start < 330) {
          await new Promise(requestAnimationFrame);
          sample();
        }
      };
      sample();
      await framesAfterToggle();
      const collapsed = frames.at(-1)!;
      await framesAfterToggle();
      return { frames, collapsed };
    });
    const { frames, collapsed } = report;
    expect(frames.filter(frame => !frame.hit || frame.rightDelta > 0.5 || !frame.badgeFixed)).toEqual([]);
    expect(collapsed).toMatchObject({ width: 114, rise: 60, rowGap: 0 });
    expect(collapsed.mapDelta).toBeLessThan(0);
    expect(frames.at(-1)?.mapDelta).toBe(0);
    const visible = frames.filter(frame => frame.gap !== null);
    expect(visible.length).toBeGreaterThan(0);
    expect(visible.every(frame => frame.gap === 10 && frame.width >= 198)).toBe(true);
    expect(frames.some(frame => frame.width > 114 && frame.width < 198 && frame.gap === null)).toBe(true);
    expect(frames.some(frame => frame.width === 114 && frame.rise > 0 && frame.rise < 60 && frame.rowGap > 0 && frame.rowGap < 68)).toBe(true);
    expect(frames.filter(frame => frame.width > 114).every(frame => frame.rise === 0)).toBe(true);
  };
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await verifyMiniFrames();
  await mini.evaluate(async element => {
    const toggle = element.querySelector<HTMLButtonElement>('.mini-call-toggle')!;
    for (let i = 0; i < 4; i++) {
      toggle.click();
      await new Promise(requestAnimationFrame);
    }
  });
  await expect.poll(async () => (await mini.boundingBox())?.y).toBe(expanded.y);
  await expect(button(page, 'Tạm dừng micro')).toBeVisible();
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'mini-c4-mic-on.png') });
  await button(page, 'Thu gọn điều khiển cuộc gọi').focus();
  await page.keyboard.press('Tab');
  await expect(button(page, 'Tạm dừng micro')).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(button(page, 'Kết thúc cuộc gọi')).toBeFocused();
  await button(page, 'Tạm dừng micro').click();
  await expect.poll(() => voiceTurn).toBe(1);
  await expect.poll(() => playback).toBeGreaterThanOrEqual(1);
  await expect(page.locator('.fare-screen-frame')).toBeVisible();
  await expect(button(page, 'Bật micro')).toHaveAttribute('aria-pressed', 'false');
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'mini-c4-mic-paused.png') });
  await page.setViewportSize({ width: 1024, height: 768 });
  await button(page, 'Tối').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.locator('html')).not.toHaveClass(/theme-fallback|theme-reveal/);
  await expect(button(page, 'Bật micro')).toBeInViewport();
  await expect(page.getByRole('group', { name: 'GSM-08 đang báo giá' })).toBeVisible();
  await expect(page.locator('.fare-status-full')).toBeVisible();
  const darkMini = (await mini.boundingBox())!;
  expect(darkMini.x + darkMini.width).toBeLessThanOrEqual(1024);
  await verifyMiniFrames();
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'mini-c4-dark-1024.png') });
  await button(page, 'Thu gọn điều khiển cuộc gọi').press('Escape');
  await expect(page.locator('.fare-panel-status')).toHaveCSS('margin-block-end', '0px');
  await expect(open).toBeFocused();
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'mini-c4-dark-1024-collapsed.png') });
  await open.press('Enter');
  await expect(page.locator('.fare-panel-status')).toHaveCSS('margin-block-end', '68px');
  await page.setViewportSize({ width: 1440, height: 900 });
  await button(page, 'Sáng').click();
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await button(page, 'Thu gọn điều khiển cuộc gọi').press('Escape');
  await expect(open).toBeFocused();
  await expect(page.locator('.fare-panel-status')).toHaveCSS('margin-block-end', '0px');
  expect(await fareMap.boundingBox()).toEqual(collapsedMap);
  expect(await fareTiming.boundingBox()).toEqual(collapsedTiming);
  expect(await fareRoute.boundingBox()).toEqual(collapsedRoute);
  await open.click();
  await button(page, 'Bật micro').click();
  await button(page, 'Tạm dừng micro').click();
  await expect.poll(() => voiceTurn).toBe(2);
  await expect(page.getByRole('dialog', { name: 'Bác xác nhận đặt chuyến này?' })).toContainText('Xe máy điện');
  await expect.poll(() => playback).toBeGreaterThanOrEqual(2);
  expect(writes).toBe(0);
  expect(lifecycle).toEqual(['create', `connect:${callId}`]);
  const floating = page.locator('.mini-call-floating .mini-call');
  const assertClearOfVoice = async (action: Locator) => {
    await expect(floating).toBeVisible();
    const capsule = (await floating.boundingBox())!;
    const target = (await action.boundingBox())!;
    expect(capsule.x >= target.x + target.width || capsule.x + capsule.width <= target.x ||
      capsule.y >= target.y + target.height || capsule.y + capsule.height <= target.y).toBe(true);
  };
  await page.setViewportSize({ width: 1024, height: 768 });
  await button(page, 'Xác nhận đặt xe').click({ trial: true });
  await assertClearOfVoice(button(page, 'Xác nhận đặt xe'));
  await page.setViewportSize({ width: 1440, height: 900 });
  const timing = await observeScan(page);
  state.current_booking_id = booked.booking_id;
  call.context_revision = Number(call.context_revision) + 1;
  socket!.send(frame(callId, 'server.booking.updated', bookingIdentity, ++seq));
  await expect(page.locator('.booking-stage[data-stage="searching"]')).toBeVisible();
  await expectScanLayout(page);
  await expect(page.locator('.scan-trip-card')).toContainText('Xã Gia Lâm, Thành phố Hà Nội');
  await expect(page.locator('.radar-pickup-chip')).toContainText('Xã Gia Lâm, Thành phố Hà Nội');
  await expect(page.locator('.scan-screen-frame')).not.toContainText('7PG7XWWR');
  if (reviewDir) await page.screenshot({ path: join(reviewDir, 'scan-AI-1440x900-light.png'), animations: 'disabled' });
  await expect(page.locator('[data-frame="C55b"] .booking-code')).toHaveText(String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-'), { timeout: 10_000 });
  await assertClearOfVoice(button(page, 'Xem thông tin chuyến'));
  const measured = await timing();
  expect(measured.result - measured.scan).toBeGreaterThanOrEqual(5000);
  await info.attach('scan-timing-AI', { body: JSON.stringify({ elapsedMs: measured.result - measured.scan }), contentType: 'application/json' });
  expect(writes).toBe(0);

  // Restoring a call uses the opaque reference retained by the GPS-start flow.
  await page.evaluate(({ key, id }) => sessionStorage.setItem(key, id), { key: `gsm08:pickup-call:${actor.user_id}`, id: callId });
  await page.reload();
  await signIn(page, 'customer');
  await expect(page.locator('[data-frame="C6"] .booking-code')).toBeVisible();
  await expect(page.locator('.scan-screen-frame')).toHaveCount(0);
  await open.press('Enter');
  await expect(page.locator('[data-frame="C6"] .booking-code')).toBeVisible();
  await assertClearOfVoice(page.getByRole('link', { name: 'Xem chi tiết chuyến' }));
  expect(lifecycle).toEqual(['create', `connect:${callId}`]);
  await button(page, 'Bật micro').click();
  await expect(button(page, 'Tạm dừng micro')).toBeVisible();
  await button(page, 'Kết thúc cuộc gọi').click();
  await expect(button(page, 'Bật micro')).toBeVisible();
  await expect(page.locator('[data-frame="C6"] .booking-code')).toBeVisible();
  expect(lifecycle).toEqual(['create', `connect:${callId}`, `connect:${callId}`]);
  expect(writes).toBe(0);
});

for (const stopOutcome of ['retry', 'confirmed', 'failed', 'missing', 'race', 'missing-resource', 'lost-stop'] as const) {
test(stopOutcome === 'retry' ? 'slow retry of a booking keeps the same scan and idempotency key'
  : `stop during scan reconciles the original booking as ${stopOutcome}`, async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const { data: call, meta } = fixture('03_call_snapshot');
  const callId = String(call.call_session_id);
  const state = call.state_snapshot as Json;
  const booked = fixture('14_booking_confirmed_200').data;
  const quote = fixture('07_quote_response').data;
  const confirmation = fixture('09_confirmation_response').data;
  const actor = { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' };
  const expiry = new Date(Date.now() + 300_000).toISOString();
  Object.assign(quote, { call_session_id: callId, expires_at: expiry, context_revision: call.context_revision });
  Object.assign(confirmation, { call_session_id: callId, expires_at: expiry, context_revision: call.context_revision, quote_id: quote.quote_id });
  Object.assign(booked, { call_session_id: callId, confirmation_request_id: confirmation.confirmation_request_id });
  Object.assign(state, { current_booking_id: null, current_quote_id: quote.quote_id, current_confirmation_request_id: confirmation.confirmation_request_id });
  const keys: string[] = [];
  const stopKeys: string[] = [];
  const missingOperation = ['missing', 'race', 'missing-resource', 'lost-stop'].includes(stopOutcome);
  let outcomeReady = false;
  let ends = 0;
  let cancels = 0;
  let finishBooking!: () => void;
  const holdBooking = new Promise<void>(resolve => { finishBooking = resolve; });
  await page.addInitScript(({ key, callId }) => sessionStorage.setItem(key, callId), { key: `gsm08:pickup-call:${actor.user_id}`, callId });
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { data, meta } });
    if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-slow-booking-token', token_type: 'Bearer', expires_in: 900, user: actor });
    if (path.endsWith('/auth/me')) return send(actor);
    if (path.endsWith(`/${callId}/end`)) {
      expect(request.postDataJSON().draft_only).toBe(true);
      ends++;
      stopKeys.push(request.headers()['idempotency-key']);
      if (stopOutcome === 'lost-stop' && ends === 1) return route.abort('connectionreset');
      if (stopOutcome === 'race') {
        outcomeReady = true;
        state.current_booking_id = booked.booking_id;
        return route.fulfill({ status: 409, headers, json: { error: { code: 'BOOKING_ALREADY_CREATED', message: 'Booking exists.' }, meta } });
      }
      return send({ ...call, status: 'ENDED', ended_at: new Date().toISOString() });
    }
    if (path.endsWith('/' + callId)) return send(call);
    if (path.endsWith('/quotes/' + quote.quote_id)) return send(quote);
    if (path.endsWith('/confirmation-requests/' + confirmation.confirmation_request_id)) return send(confirmation);
    if (path.endsWith('/presentations')) return send({
      event_id: randomUUID(), confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN',
      completed: true, recorded_at: new Date().toISOString(), summary_hash: confirmation.summary_hash,
    });
    if (path.endsWith('/bookings') && request.method() === 'POST') {
      keys.push(request.headers()['idempotency-key']);
      if (missingOperation) return route.abort('connectionreset');
      if (stopOutcome !== 'retry') return send({ ...booked, status: 'PENDING_DISPATCH', dispatch_snapshot: null }, 201);
      if (keys.length === 1) return route.abort('connectionreset');
      await holdBooking;
      return send(booked, 201);
    }
    if (path.includes('/operations/') && stopOutcome === 'missing-resource') {
      outcomeReady = true;
      state.current_booking_id = booked.booking_id;
      return send({ ...fixture('16_reconcile_unknown').data, idempotency_key: confirmation.confirmation_request_id,
        status: 'SUCCEEDED', resource_id: null, resource_type: null, resource_url: null, original_http_status: 201, retry_after_s: 0 });
    }
    if (path.endsWith('/cancel')) cancels++;
    if (path.endsWith('/bookings/' + booked.booking_id) && stopOutcome !== 'retry') {
      if (!outcomeReady) return send({ ...booked, status: 'PENDING_DISPATCH', dispatch_snapshot: null });
      if (stopOutcome === 'failed') return send({ ...booked, status: 'FAILED', dispatch_snapshot: null });
      return send({ ...booked, cancellation_checked_at: new Date().toISOString(), cancellation_deadline: expiry });
    }
    return route.fulfill({ status: 404, headers });
  });
  await signIn(page, 'customer');
  const confirm = button(page, 'Xác nhận đặt xe');
  await expect(confirm).toBeEnabled();
  const timing = await observeScan(page);
  await confirm.evaluate((element: HTMLButtonElement) => { element.click(); element.click(); });
  if (missingOperation) {
    const recovery = page.getByRole('dialog', { name: 'Đang kiểm tra chuyến đã được tạo chưa' });
    await recovery.getByRole('button', { name: 'Dừng đặt xe' }).click();
    if (stopOutcome === 'lost-stop') {
      const stopRecovery = page.getByRole('dialog', { name: 'Đang kiểm tra yêu cầu' });
      await stopRecovery.getByRole('button', { name: 'Kiểm tra kết quả' }).click();
      await stopRecovery.getByRole('button', { name: 'Gửi lại cùng yêu cầu' }).click();
    }
    if (stopOutcome === 'race' || stopOutcome === 'missing-resource') {
      const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
      await expect(dialog).toBeVisible({ timeout: 12_000 });
      await dialog.getByRole('button', { name: 'Giữ chuyến' }).click();
      await expect(page.locator('[data-frame="C6"] .booking-code')).toBeVisible();
    } else await expect(button(page, 'Bắt đầu cuộc gọi')).toBeVisible();
    expect(keys).toEqual([confirmation.confirmation_request_id]);
    expect(cancels).toBe(0);
    expect(ends).toBe(stopOutcome === 'missing-resource' ? 0 : stopOutcome === 'lost-stop' ? 2 : 1);
    if (stopOutcome === 'lost-stop') expect(new Set(stopKeys).size).toBe(1);
    return;
  }
  if (stopOutcome !== 'retry') {
    await expect(page.locator('.booking-stage[data-frame="C55a"]')).toBeVisible();
    await button(page, 'Dừng đặt xe').click();
    await expect(page.getByText('Đang kiểm tra xem chuyến đã được tạo chưa.')).toBeVisible();
    outcomeReady = true;
    if (stopOutcome === 'confirmed') {
      const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
      await expect(dialog).toBeVisible({ timeout: 12_000 });
      await expect(dialog.getByRole('button', { name: 'Giữ chuyến' })).toBeFocused();
      await dialog.getByRole('button', { name: 'Giữ chuyến' }).click();
      await expect(page.locator('[data-frame="C6"] .booking-code')).toBeVisible();
    } else await expect(button(page, 'Bắt đầu cuộc gọi')).toBeVisible({ timeout: 12_000 });
    expect(ends).toBe(stopOutcome === 'failed' ? 1 : 0);
    expect(cancels).toBe(0);
    expect(keys).toEqual([confirmation.confirmation_request_id]);
    return;
  }
  const recovery = page.getByRole('dialog', { name: 'Đang kiểm tra chuyến đã được tạo chưa' });
  await expect(recovery).toBeVisible({ timeout: 2000 });
  expect(keys).toEqual([confirmation.confirmation_request_id]);
  await recovery.getByRole('button', { name: 'Kiểm tra kết quả' }).click();
  await recovery.getByRole('button', { name: 'Gửi lại cùng yêu cầu' }).click();
  await expect.poll(() => keys.length).toBe(2);
  await expect(page.locator('.booking-stage[data-frame="C55a"]')).toBeVisible();
  await expectScanLayout(page);
  await page.waitForFunction(() => {
    const { scan } = (window as unknown as { scanTiming: { scan: number } }).scanTiming;
    return scan && performance.now() - scan >= 5300;
  });
  await expect(page.locator('[data-frame="C55b"]')).toHaveCount(0);
  const released = await page.evaluate(() => performance.now());
  finishBooking();
  await expect(page.locator('[data-frame="C55b"] .booking-code')).toHaveText(String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-'));
  const measured = await timing();
  expect(measured.result - measured.scan).toBeGreaterThanOrEqual(5300);
  expect(measured.result - released).toBeLessThan(2000);
  expect(keys).toEqual([confirmation.confirmation_request_id, confirmation.confirmation_request_id]);
  await info.attach('scan-timing-slow', { body: JSON.stringify({ elapsedMs: measured.result - measured.scan,
    afterResponseReleaseMs: measured.result - released }), contentType: 'application/json' });
});
}

test('support invitation and conversation stay in the support card', async ({ page }, info) => {
  test.setTimeout(120_000);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    // Feed repeatable PCM into the real microphone worklet without playing it through the speakers.
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      const oscillator = audio.createOscillator();
      const gain = audio.createGain();
      const microphone = audio.createMediaStreamDestination();
      oscillator.frequency.value = 220;
      gain.gain.value = 0.2;
      window.addEventListener('fixture-mic-silence', () => { gain.gain.value = 0; });
      window.addEventListener('fixture-mic-speech', () => { gain.gain.value = 0.2; });
      oscillator.connect(gain).connect(microphone);
      oscillator.start();
      await audio.resume();
      return microphone.stream;
    };
  });
  const { data: call, meta } = fixture('03_call_snapshot');
  const ticket = fixture('17_handoff').data;
  const booked = fixture('14_booking_confirmed_200').data;
  const callId = String(call.call_session_id);
  Object.assign(booked, { call_session_id: callId, service_name: 'Ô tô 4 chỗ Eco' });
  ticket.call_session_id = callId;
  const state = call.state_snapshot as Json;
  const routeDraft: Json = { ...(state.route as Json), dropoff: null, confirmed: false, confirmed_context_revision: null };
  Object.assign(state, { workflow_state: 'COLLECTING_ROUTE', route: routeDraft, current_booking_id: null,
    current_quote_id: null, current_confirmation_request_id: null, candidate_sets: { pickup: null, dropoff: null } });
  Object.assign(ticket.context as Json, { route: routeDraft, quote_id: null, booking_for: 'SELF', missing_slots: ['DROPOFF'] });
  let startCount = 0;
  let commitCount = 0;
  let bookingPosts = 0;
  let bookingReads = 0;
  let resultReady = false;
  let failShare = false;
  let locationPosts = 0;
  let readFailure = false;
  let lateContext: Json | undefined;
  let holdSupportRead: (() => Promise<void>) | undefined;
  let humanSocket: WebSocketRoute | undefined;
  let confirmReady: (() => void) | undefined;
  const relayGeneration = randomUUID();
  await page.route('http://127.0.0.1:58082/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { data, meta } });
    if (path.endsWith('/auth/login')) return send({
      access_token: 'synthetic-handoff-only', token_type: 'Bearer', expires_in: 900,
      user: { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' },
    });
    if (path.endsWith('/handoffs') && request.method() === 'POST') {
      call.status = 'WAITING_HUMAN';
      return send(ticket, 201);
    }
    if (path.endsWith('/stream-tickets')) return send({
      ticket: 'synthetic-handoff-stream-ticket', expires_at: new Date(Date.now() + 30_000).toISOString(), websocket_url: socketUrl,
      call_session_id: callId, participant_role: 'CUSTOMER', resume_after_seq: 0,
    }, 201);
    if (path.endsWith(`/${ticket.handoff_request_id}/location`)) {
      locationPosts++;
      if (failShare) return route.fulfill({ status: 503, headers });
      const fix = { ...request.postDataJSON(), shared_at: new Date().toISOString() };
      ticket.shared_location = fix;
      return send(fix);
    }
    if (path.endsWith('/voice-invitations/answer')) {
      ticket.voice_invitation = request.postDataJSON();
      return send(ticket.voice_invitation as Json);
    }
    if (path.endsWith(String(ticket.handoff_request_id))) {
      if (readFailure) return route.fulfill({ status: 503, headers });
      const snapshot = structuredClone(lateContext ? { ...ticket, context: lateContext } : ticket);
      const hold = holdSupportRead;
      holdSupportRead = undefined;
      await hold?.();
      return send(snapshot);
    }
    if (path.endsWith('/bookings') && request.method() === 'POST') {
      bookingPosts++;
      return route.fulfill({ status: 500, headers });
    }
    if (path.endsWith('/bookings')) return send({ items: [booked], has_more: false, next_cursor: null });
    if (path.endsWith(`/bookings/${booked.booking_id}`)) {
      bookingReads++;
      return send({ ...booked, status: resultReady ? 'CONFIRMED' : 'PENDING_DISPATCH' });
    }
    if (path.endsWith('/calls') || path.endsWith(callId)) return send(call);
    return route.fulfill({ status: 404, headers });
  });
  await page.routeWebSocket(socketUrl, (socket) => socket.onMessage((raw) => {
    const message = JSON.parse(String(raw));
    if (message.type === 'client.ping') socket.send(frame(callId, 'server.pong', { nonce: message.payload.nonce }));
    if (message.type.startsWith('client.audio.')) expect(message.payload.relay_generation).toBe(relayGeneration);
    if (message.type === 'client.audio.commit') commitCount++;
    if (message.type !== 'client.session.start') return;
    startCount++;
    humanSocket = socket;
    confirmReady = () => {
      socket.send(frame(callId, 'server.session.ready', {
        actor_role: 'CUSTOMER', controller: 'HUMAN', context_revision: call.context_revision,
        audio_epoch: 1, last_event_seq: 0, replay_status: 'OK', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20,
      }));
      socket.send(frame(callId, 'server.human.peer', { audio_epoch: 1, relay_generation: relayGeneration }));
    };
  }));
  await signIn(page, 'customer');
  const header = button(page, 'Gặp nhân viên hỗ trợ');
  await header.click();
  const card = page.locator('.calm-wait-card');
  await expect(card.getByRole('heading', { name: 'Đang chờ nhân viên hỗ trợ' })).toBeVisible();
  const context = page.locator('.human-wait-context');
  const sidebar = page.locator('#ride-call-tools');
  for (const label of ['Trợ lý đặt xe', 'Mic đang tạm dừng', 'Xem hội thoại']) {
    await expect(sidebar.getByText(label, { exact: true })).toBeHidden();
  }
  for (const label of ['Điểm đón', 'Điểm đến']) {
    await expect(context.locator('dt').filter({ hasText: label })).toHaveCSS('font-weight', '700');
  }
  await expect(context.locator('.support-missing-slots')).toHaveText('Cần bổ sung điểm đến');
  await expect(button(page, 'Kết thúc cuộc gọi')).toHaveCount(0);
  const shell = page.locator('.call-grid[data-support-view="true"]');
  const art = shell.locator('.support-page-art');
  const layout = () => shell.evaluate((element) => {
    const left = element.querySelector('.call-main')!;
    const right = element.querySelector('.booking-column')!;
    return {
      columns: getComputedStyle(element).gridTemplateColumns, gap: getComputedStyle(element).columnGap,
      left: left.getBoundingClientRect().x, right: right.getBoundingClientRect().x,
    };
  });
  await expect(art).toHaveAttribute('aria-hidden', 'true');
  await expect(art).toHaveCSS('pointer-events', 'none');
  await expect(context).toHaveCSS('border-radius', '24px');
  for (const column of [sidebar, shell.locator('.booking-column')]) {
    await expect(column).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
    await expect(column).toHaveCSS('background-image', 'none');
  }
  await captureReview(page, info, 'support-sidebar-waiting');
  const gradientOf = (element: Element) => getComputedStyle(element).backgroundImage;
  const darkGradient = await context.evaluate(gradientOf);
  expect(darkGradient).toMatch(/^linear-gradient\(/);
  const waitingLayout = await layout();
  expect(waitingLayout.gap).toBe('26px');
  expect(waitingLayout.columns).toMatch(/^328px /);
  await expect(art.locator('.topographic-contours')).toBeVisible();
  await page.setViewportSize({ width: 1366, height: 768 });
  await expect(button(page, 'Rút yêu cầu hỗ trợ')).toBeInViewport();
  await captureReview(page, info, 'waiting-1366');
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(card.getByRole('heading', { name: 'Đang chờ nhân viên hỗ trợ' })).toBeInViewport();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await captureReview(page, info, 'waiting-390');
  const longPickup = 'Cổng chính khu phức hợp phía Bắc, đường Nguyễn Văn Linh, phường Tân Thuận, Thành phố Hồ Chí Minh';
  const originalPickup = routeDraft.pickup;
  Object.assign(routeDraft, { pickup: { ...(originalPickup as Json), display_address: longPickup } });
  const enlargedText = await page.addStyleTag({ content: 'html { font-size: 125%; }' });
  await button(page, 'Cập nhật trạng thái').click();
  const address = context.getByText(longPickup, { exact: true });
  await expect(address).toBeVisible();
  await address.scrollIntoViewIfNeeded();
  await expect(address).toBeInViewport();
  expect(await address.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  const backdropHeightDelta = await art.evaluate((element) =>
    element.getBoundingClientRect().height - element.parentElement!.getBoundingClientRect().height);
  expect(backdropHeightDelta).toBeCloseTo(0);
  await enlargedText.evaluate((element) => element.remove());
  Object.assign(routeDraft, { pickup: originalPickup });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.setViewportSize({ width: 1440, height: 900 });
  await button(page, 'Sáng').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  const lightGradient = await context.evaluate(gradientOf);
  expect(lightGradient).toMatch(/^linear-gradient\(/);
  expect(lightGradient).not.toBe(darkGradient);
  await expect(art.locator('.urban-streets')).toBeVisible();
  await header.click();
  await expect(page.getByRole('heading', { name: 'Thông tin chuyến đi của bác' })).toBeVisible();
  await header.click();
  await expect(card.getByRole('heading', { name: 'Đang chờ nhân viên hỗ trợ' })).toBeVisible();
  const waitingBackground = await art.elementHandle();
  Object.assign(ticket, { status: 'CLAIMED', operator_id: randomUUID(), claimed_at: new Date().toISOString() });
  call.status = 'HUMAN_ACTIVE';
  await button(page, 'Cập nhật trạng thái').click();
  const accept = button(page, 'Chấp nhận');
  await expect(accept).toHaveCount(0);
  ticket.voice_invitation = { invitation_id: randomUUID(), status: 'PENDING' };
  await button(page, 'Cập nhật trạng thái').click();
  await expect(accept).toBeEnabled();
  await expect(button(page, 'Kết thúc cuộc gọi')).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Lời mời trao đổi với nhân viên' })).toHaveCSS('opacity', '1');
  await page.screenshot({ path: info.outputPath('invitation.png') });
  expect(startCount).toBe(0);
  await accept.click();
  await expect(page).toHaveURL(/\/customer\/call\?view=support$/);
  expect(startCount).toBe(0);
  await button(page, 'Kết nối cuộc gọi hỗ trợ').click();
  await expect(card.getByRole('heading', { name: 'Đang kết nối với nhân viên' })).toBeVisible();
  await expect(card).toHaveAttribute('data-conversation-state', 'connecting');
  await expect(card.locator('.support-call-duration')).toHaveCount(0);
  await expect(button(page, 'Kết thúc cuộc gọi')).toHaveCount(0);
  await captureReview(page, info, 'connecting');
  await expect.poll(() => startCount).toBe(1);
  confirmReady?.();
  await expect(card.getByRole('heading', { name: 'Đã kết nối kênh thoại hỗ trợ' })).toBeVisible();
  await expect(card.getByText('Bác đang nói')).toBeVisible();
  const wave = card.locator('.support-mic-waves');
  const waveStroke = wave.locator('g');
  await expect(waveStroke).toHaveAttribute('stroke', /-customer\)$/);
  await expect(wave.locator('stop').nth(3)).toHaveCSS('stop-color', 'rgb(251, 191, 36)');
  const clock = card.locator('.support-call-duration');
  await expect(clock).toHaveText(/^\d\d:\d\d$/);
  await expect(page.getByRole('heading', { name: 'Thông tin hỗ trợ' })).toBeVisible();
  await expect(context.locator('details')).toHaveJSProperty('open', true);
  await expect(context.locator('.support-missing-slots')).toHaveText('Cần bổ sung điểm đến');
  await expect(button(page, 'Nhập bằng tay')).toHaveCount(0);
  await expect(button(page, 'Kết thúc cuộc gọi')).toBeVisible();
  await context.locator('summary').click();
  await expect(context.locator('details')).toHaveJSProperty('open', false);
  await context.locator('summary').click();
  expect(await art.evaluate((element, previous) => element === previous, waitingBackground)).toBe(true);
  await waitingBackground?.dispose();
  await expect.poll(() => card.locator('.support-mic-waves').evaluate((waves) =>
    Math.abs(new DOMMatrix(getComputedStyle(waves).transform).d)), { timeout: 8000 }).toBeGreaterThan(0.35);
  await captureReview(page, info, 'conversation');
  expect(await context.evaluate(gradientOf)).toBe(darkGradient);
  expect(await layout()).toEqual(waitingLayout);
  await expect(card.locator('.support-mic-waves path')).toHaveCount(5);
  for (const label of ['Kết thúc lượt nói', 'Xem hội thoại', 'Cập nhật trạng thái']) {
    await expect(card.getByText(label, { exact: true })).toHaveCount(0);
  }
  const mute = button(page, 'Tắt micro');
  const size = await mute.boundingBox();
  const micCard = await card.locator('.support-mic-surface').boundingBox();
  expect(micCard!.height).toBeGreaterThanOrEqual(180);
  expect(micCard!.height).toBeLessThanOrEqual(220);
  await page.evaluate(() => window.dispatchEvent(new Event('fixture-mic-silence')));
  await expect(card.getByText('Mic đang bật — Bác có thể nói trực tiếp')).toBeVisible();
  await expect(waveStroke).toHaveAttribute('stroke', 'currentColor');
  await page.evaluate(() => window.dispatchEvent(new Event('fixture-mic-speech')));
  await expect(card.getByText('Bác đang nói')).toBeVisible();
  await mute.press('Enter');
  const unmute = button(page, 'Bật micro');
  await expect(unmute).toBeEnabled();
  expect(await unmute.boundingBox()).toEqual(size);
  await expect(card.getByText('Mic đang tắt — Bấm để bật lại')).toBeVisible();
  await expect.poll(() => commitCount).toBe(1);
  const responseId = randomUUID();
  humanSocket?.send(frame(callId, 'server.response.started', { response_id: responseId, audio_epoch: 1, kind: 'HUMAN_AUDIO' }));
  const pcm = Buffer.alloc(640);
  for (let i = 0; i < 320; i++) pcm.writeInt16LE(Math.round(Math.sin(i * Math.PI / 16) * 8000), i * 2);
  for (let i = 0; i < 65; i++) humanSocket?.send(frame(callId, 'server.audio.chunk', {
    response_id: responseId, audio_epoch: 1, chunk_index: i, pcm_s16le_base64: pcm.toString('base64'),
  }));
  humanSocket?.send(frame(callId, 'server.response.finished', { response_id: responseId, audio_epoch: 1, last_chunk_index: 64 }));
  await expect(card.getByText('Nhân viên đang nói · Mic của bác đang tắt')).toBeVisible();
  await expect(waveStroke).toHaveAttribute('stroke', /-operator\)$/);
  await expect(wave.locator('stop').nth(4)).toHaveCSS('stop-color', 'rgb(20, 184, 166)');
  await expect(wave.locator('stop').nth(5)).toHaveCSS('stop-color', 'rgb(6, 182, 212)');
  await expect(unmute).toHaveAttribute('aria-pressed', 'false');
  await expect(card.getByText('Mic đang tắt — Bấm để bật lại')).toBeVisible();
  await captureReview(page, info, 'conversation-muted');
  await unmute.press('Enter');
  await expect(mute).toBeEnabled();
  const share = button(page, 'Gửi vị trí hiện tại');
  for (const [code, notice] of [[1, 'Chưa được cấp quyền vị trí. Bác có thể đọc địa chỉ cho nhân viên.'], [3, 'Không lấy được vị trí — Thử lại']] as const) {
    await page.evaluate((value) => Object.defineProperty(navigator.geolocation, 'getCurrentPosition', {
      configurable: true, value: (_success: unknown, failure: (error: unknown) => void) => failure({ code: value }),
    }), code);
    await share.click();
    await expect(context.getByText(notice)).toBeVisible();
  }
  expect(locationPosts).toBe(0);
  await page.evaluate(() => Object.defineProperty(navigator.geolocation, 'getCurrentPosition', {
    configurable: true, value: (success: (position: unknown) => void) =>
      success({ coords: { latitude: 21.03, longitude: 105.85, accuracy: 24 }, timestamp: Date.now() }),
  }));
  failShare = true;
  await share.click();
  await expect(context.getByText('Chưa gửi được vị trí — Thử lại')).toBeVisible();
  failShare = false;
  await share.click();
  await expect(context.getByText('Đã gửi vị trí')).toBeVisible();
  expect(locationPosts).toBe(2);
  const durationBeforeMap = await clock.textContent();
  await button(page, 'Xem vị trí và hành trình').click();
  const journeyMap = page.getByRole('dialog', { name: 'Vị trí và hành trình' });
  await expect(journeyMap.getByText('Vị trí khách đã chia sẻ')).toBeVisible();
  await expect(journeyMap.getByRole('button', { name: 'Tắt micro' })).toBeEnabled();
  const contextData = ticket.context as Json;
  lateContext = structuredClone(contextData);
  readFailure = true;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(context.getByText('Đang kết nối lại cập nhật hành trình')).toBeAttached();
  readFailure = false;
  const stale = lateContext;
  lateContext = undefined;
  let seq = 0;
  function updateRoute(next: Json, missingSlots: string[]) {
    const revision = Number(contextData.context_revision) + 1;
    Object.assign(contextData, { context_revision: revision, route: next, missing_slots: missingSlots });
    humanSocket!.send(frame(callId, 'server.state.updated', { context_revision: revision, audio_epoch: 1, resource: 'CALL' }, ++seq));
  }
  updateRoute({ ...routeDraft, pickup: null }, ['PICKUP', 'DROPOFF']);
  await expect(context.getByText('Cần bổ sung điểm đón')).toBeAttached();
  await expect(context.getByText('Cần bổ sung điểm đến')).toBeAttached();
  let readStarted!: () => void;
  let releaseRead!: () => void;
  const started = new Promise<void>(resolve => { readStarted = resolve; });
  const release = new Promise<void>(resolve => { releaseRead = resolve; });
  holdSupportRead = () => { readStarted(); return release; };
  updateRoute({ ...routeDraft, pickup: null }, ['PICKUP', 'DROPOFF']);
  await started;
  const pickup = { ...(originalPickup as Json), display_address: 'Ga Hà Nội, cổng phía Tây' };
  updateRoute({ ...routeDraft, pickup }, ['PICKUP', 'DROPOFF']);
  releaseRead();
  const timeline = context.locator('.support-route-points');
  await expect(timeline.getByText(pickup.display_address, { exact: true })).toBeAttached();
  await expect(journeyMap.getByText(pickup.display_address, { exact: true })).toBeVisible();
  await expect(context.getByText('Cần bổ sung điểm đón')).toHaveCount(0);
  await expect(context.getByText('Cần bổ sung điểm đến')).toBeAttached();
  const dropoff = { ...(originalPickup as Json), display_address: 'Cổng chính Hồ Hoàn Kiếm' };
  updateRoute({ ...routeDraft, pickup, dropoff }, []);
  await expect(timeline.getByText(dropoff.display_address, { exact: true })).toBeAttached();
  await expect(journeyMap.getByText(dropoff.display_address, { exact: true })).toBeVisible();
  await expect(context.locator('.support-missing-slots')).toHaveCount(0);
  await journeyMap.getByRole('button', { name: 'Đóng bản đồ' }).click();
  lateContext = stale;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(timeline.getByText(dropoff.display_address, { exact: true })).toBeVisible();
  lateContext = undefined;
  expect((await clock.textContent())! >= durationBeforeMap!).toBe(true);
  expect(startCount).toBe(1);
  await page.setViewportSize({ width: 1366, height: 768 });
  await expect(button(page, 'Kết thúc cuộc gọi')).toBeInViewport();
  await captureReview(page, info, 'conversation-1366');
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(card.getByRole('heading', { name: 'Đã kết nối kênh thoại hỗ trợ' })).toBeInViewport();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await captureReview(page, info, 'conversation-390');

  await page.setViewportSize({ width: 1440, height: 900 });
  state.current_booking_id = booked.booking_id;
  const handoffContext = ticket.context as Json;
  Object.assign(handoffContext, { booking_id: booked.booking_id, last_event_seq: Number(handoffContext.last_event_seq ?? 0) + 1 });
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect.poll(() => bookingReads, { timeout: 7000 }).toBeGreaterThan(0);
  const receipt = page.getByRole('status').filter({ hasText: String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-') });
  await expect(receipt).toContainText('Đang tìm xe');
  const detail = page.getByRole('link', { name: 'Xem chuyến đã đặt' });
  await expect(detail).toHaveCount(0);
  resultReady = true;
  await expect(receipt).toContainText('Đã xác nhận', { timeout: 10000 });
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(button(page, 'Xác nhận đặt xe')).toHaveCount(0);
  await expect(button(page, 'Xem thông tin chuyến')).toHaveCount(0);
  await expect(card.locator('.support-mic-surface')).toBeVisible();
  await expect(detail).toBeVisible();
  await captureReview(page, info, 'assisted-inline-receipt');
  expect(startCount).toBe(1);
  await detail.click();
  await expect(page).toHaveURL(new RegExp(`/customer/trips\\?bookingId=${booked.booking_id}$`));
  await expect(page.getByRole('heading', { name: String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-'), exact: true })).toBeVisible();
  await expect(page.getByText(`${Number(booked.fare_vnd).toLocaleString('vi-VN')} đ`, { exact: true }).first()).toBeVisible();
  await captureReview(page, info, 'assisted-trip-detail');
  const tripSidebar = page.locator('.trip-master-column');
  expect(await tripSidebar.evaluate(gradientOf)).toBe(darkGradient);
  await button(page, 'Sáng').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  expect(await tripSidebar.evaluate(gradientOf)).toBe(lightGradient);
  expect(bookingPosts).toBe(0);
});

test('operator lists follow deep links and preserve pages and notes while refreshing', async ({ page }, info) => {
  const meta = fixture('03_call_snapshot').meta;
  const user = { user_id: randomUUID(), display_name: 'Tổng đài viên kiểm thử', role: 'OPERATOR' };
  const now = new Date().toISOString();
  const challengeId = randomUUID();
  const assignment = (status: 'CLAIMED' | 'RESOLVED') => ({
    handoff_request_id: randomUUID(), reason_code: 'USER_REQUESTED', status, created_at: now,
    claimed_at: now, resolved_at: status === 'RESOLVED' ? now : null,
  });
  const currentCall = assignment('CLAIMED');
  const newer = assignment('RESOLVED');
  const older = assignment('RESOLVED');
  let phase: 'initial' | 'empty' | 'populated' | 'refresh-error' | 'removed' = 'initial';
  let release: () => void = () => {};
  let gate = new Promise<void>(resolve => { release = resolve; });
  const reads: string[] = [];
  let claims = 0;
  await page.route('**/ready', route => route.fulfill({ headers, json: {
    status: 'ready', capabilities: { phone_auth_mode: 'EMULATOR' },
  } }));
  await page.route('**/api/v1/**', async route => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const url = new URL(request.url());
    const path = url.pathname;
    const send = (data: Json) => route.fulfill({ headers, json: { meta, data } });
    const fail = () => route.fulfill({ status: 503, headers, json: {
      meta, error: { code: 'SERVICE_UNAVAILABLE', message: 'Unavailable', retryable: true, recovery_action: 'RETRY', details: {} },
    } });
    if (path.endsWith('/auth/otp/request')) return send({ challenge_id: challengeId,
      expires_at: new Date(Date.now() + 180_000).toISOString(), resend_after_s: 60 });
    if (path.endsWith('/auth/otp/verify')) return send({ token_type: 'Bearer', expires_in: 900,
      access_token: 'synthetic-operator-token', user });
    if (path.endsWith('/auth/me')) return send(user);
    if (path.endsWith('/claim')) claims++;
    if (path.endsWith('/assigned')) {
      const status = url.searchParams.get('status');
      const cursor = url.searchParams.get('cursor');
      reads.push(`${status}:${cursor ?? ''}`);
      if (phase === 'initial' || phase === 'refresh-error') { await gate; return fail(); }
      if (phase === 'empty') return send({ items: [], next_cursor: null });
      if (status === 'CLAIMED') return send({ items: [currentCall], next_cursor: null });
      if (phase === 'removed') return send({ items: [newer], next_cursor: null });
      return cursor
        ? send({ items: [older], next_cursor: null })
        : send({ items: [newer], next_cursor: newer.handoff_request_id });
    }
    if (path.endsWith('/notes') || path.endsWith('/operator/handoffs')) return send({ items: [], next_cursor: null });
    return route.fulfill({ status: 404, headers });
  });

  const nav = page.getByRole('navigation', { name: 'Không gian tổng đài viên' });
  const header = page.locator('.desktop-workspace > .sidebar .nav-list [aria-current="page"]');
  const assigned = 'Cuộc gọi đang hỗ trợ';
  const history = 'Lịch sử hỗ trợ';
  const assignedEmpty = page.getByRole('heading', { name: 'Bạn chưa có cuộc gọi nào đang phụ trách' });
  const historyEmpty = page.getByRole('heading', { name: 'Chưa có lịch sử hỗ trợ' });
  const activeList = page.getByRole('region', { name: assigned, exact: true });
  const openDirectly = async (view: 'assigned' | 'history') => {
    await page.goto('/operator/queue?view=' + view);
    await page.getByLabel('Địa chỉ email').fill('operator@example.test');
    await button(page, 'Nhận mã OTP').click();
    await page.getByLabel('Mã xác minh gồm 6 chữ số').fill('000123');
    await button(page, 'Xác minh và đăng nhập').click();
  };
  await openDirectly('assigned');
  await expect(page).toHaveURL(/\?view=assigned$/);
  await expect(header).toHaveText(assigned);
  await expect(nav.getByRole('link', { name: assigned })).toHaveAttribute('aria-current', 'page');
  await expect(activeList.getByRole('status')).toHaveText('Đang tải danh sách…');
  await expect(assignedEmpty).toHaveCount(0);
  release();
  await expect(activeList.getByRole('alert')).toContainText('Chưa tải được danh sách cuộc gọi');
  await expect(assignedEmpty).toHaveCount(0);
  phase = 'empty';
  await button(page, 'Thử lại').click();
  await expect(assignedEmpty).toBeVisible();
  const capture = async (screen: string) => {
    for (const [theme, suffix] of [['Sáng', 'light'], ['Tối', 'dark']]) {
      await button(page, theme).click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', suffix);
      await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
      await page.evaluate(async () => { await document.fonts.ready; });
      const card = page.locator('.operator-assignments');
      const action = card.getByRole('button', { name: /^Làm mới/ });
      const cardBounds = (await card.boundingBox())!;
      const actionBounds = (await action.boundingBox())!;
      expect(actionBounds.x).toBeGreaterThan(cardBounds.x + cardBounds.width / 2);
      expect(actionBounds.width).toBeLessThan(150);
      await page.screenshot({ path: info.outputPath(`${screen}-${suffix}.png`), animations: 'disabled',
        style: '.login-feedback-host { visibility: hidden; }' });
    }
  };
  await capture('assigned');
  await page.getByRole('link', { name: 'Xem hàng chờ hỗ trợ' }).click();
  await expect(header).toHaveText('Hàng chờ hỗ trợ');
  const search = page.getByRole('searchbox', { name: 'Tìm trong hàng chờ' });
  await search.fill('địa chỉ');
  const historyLink = nav.getByRole('link', { name: history });
  await historyLink.focus();
  await historyLink.press('Enter');
  await expect(nav.getByRole('link', { name: history })).toHaveAttribute('aria-current', 'page');
  await expect(header).toHaveText(history);
  await expect(historyEmpty).toBeVisible();
  await capture('history');
  await page.setViewportSize({ width: 390, height: 780 });
  await expect(historyEmpty).toBeVisible();
  const assertReflow = async () => {
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  };
  await assertReflow();
  await page.goBack();
  await expect(search).toHaveValue('địa chỉ');
  await page.goBack();
  await expect(assignedEmpty).toBeVisible();
  await assertReflow();

  phase = 'populated';
  await button(page, 'Làm mới cuộc gọi đang hỗ trợ').click();
  await expect(activeList.getByRole('link', { name: 'Mở ca' })).toHaveAttribute('href', '/operator/calls/' + currentCall.handoff_request_id);
  await historyLink.click();
  const refresh = button(page, 'Làm mới lịch sử hỗ trợ');
  await button(page, 'Tải thêm ca').click();
  const secondRow = page.getByRole('listitem').filter({ hasText: '#' + older.handoff_request_id.slice(0, 8) });
  await expect(secondRow).toBeVisible();
  const notes = secondRow.getByRole('button', { name: 'Xem ghi chú' });
  await notes.click();
  await expect(notes).toHaveAttribute('aria-expanded', 'true');
  await assertReflow();
  phase = 'refresh-error';
  gate = new Promise<void>(resolve => { release = resolve; });
  const beforeRefresh = reads.length;
  await refresh.click();
  await expect(refresh).toHaveAttribute('aria-disabled', 'true');
  await refresh.press('Enter');
  await expect(notes).toHaveAttribute('aria-expanded', 'true');
  release();
  await expect(page.getByRole('alert')).toContainText('Chưa tải được lịch sử hỗ trợ');
  expect(reads.slice(beforeRefresh)).toEqual(['RESOLVED:']);
  await expect(refresh).toBeEnabled();
  await expect(notes).toHaveAttribute('aria-expanded', 'true');

  phase = 'populated';
  const beforeRetry = reads.length;
  await button(page, 'Thử lại').click();
  await expect(refresh).toBeEnabled();
  await expect(notes).toHaveAttribute('aria-expanded', 'true');
  expect(reads.slice(beforeRetry)).toEqual(['RESOLVED:', 'RESOLVED:' + newer.handoff_request_id]);
  phase = 'removed';
  await refresh.click();
  await expect(secondRow).toHaveCount(0);
  await openDirectly('history');
  await expect(page).toHaveURL(/\?view=history$/);
  await expect(header).toHaveText(history);
  await expect(nav.getByRole('link', { name: history })).toHaveAttribute('aria-current', 'page');
  expect(claims).toBe(0);
});

test('operator edits both addresses and runs a support call without reading transcripts', async ({ page }, info) => {
  test.setTimeout(60_000);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => {
      const audio = new AudioContext();
      const tone = audio.createOscillator();
      const microphone = audio.createMediaStreamDestination();
      tone.connect(microphone);
      tone.start();
      await audio.resume();
      return microphone.stream;
    };
  });
  const { data: call, meta } = fixture('03_call_snapshot');
  const ticket = fixture('17_handoff').data;
  const quote = fixture('07_quote_response').data;
  const confirmation = fixture('09_confirmation_response').data;
  const booked = fixture('14_booking_confirmed_200').data;
  const id = String(call.call_session_id);
  const ticketId = String(ticket.handoff_request_id);
  const operatorId = randomUUID();
  const state = call.state_snapshot as Json;
  const { pickup, dropoff } = state.route as Json;
  const expires = new Date(Date.now() + 300_000).toISOString();
  ticket.call_session_id = id;
  call.context_revision = 4;
  state.booking_for = 'SELF';
  state.route = { pickup, dropoff, confirmed: true, confirmed_context_revision: 4 };
  state.current_quote_id = quote.quote_id;
  state.current_confirmation_request_id = confirmation.confirmation_request_id;
  state.candidate_sets = { pickup: null, dropoff: null };
  Object.assign(quote, { expires_at: expires, call_session_id: id, context_revision: 4 });
  Object.assign(confirmation, { expires_at: expires, call_session_id: id, quote_id: quote.quote_id, context_revision: 4 });
  const originalOptions = quote.options as Json[];
  const selectedOption = originalOptions.find(option => option.option_id === confirmation.selected_option_id)!;
  const liveMap = process.env.GSM_VERIFY_MAP_CANVAS === '1';
  if (liveMap) {
    const coordinates = [pickup, dropoff].map(point => {
      const location = (point as Json).location as Json;
      return [location.lng, location.lat];
    });
    selectedOption.map_route = { provider: 'VIETMAP', profile: 'vietmap/car',
      geometry: { type: 'LineString', coordinates }, expires_at: expires, warnings: [] };
  }
  const alternatives = originalOptions.filter(option => option !== selectedOption).slice(0, 3);
  while (alternatives.length < 3) {
    alternatives.push({ ...selectedOption, option_id: randomUUID(), service_name: `Xe kiểm thử ${alternatives.length + 1}` });
  }
  quote.options = [...alternatives, selectedOption];
  const entries = ['Tôi muốn đón ở Ga Hà Nội.', 'Tôi đã nhận thông tin điểm đón.', 'Xin kiểm tra lối vào ở đường Lê Duẩn.', 'Tôi sẽ gửi lại hai vị trí để bạn xác nhận.'].map((text, index) => ({
    context_revision: 4, audio_epoch: 0,
    event_id: randomUUID(), call_session_id: id, seq: index + 1, event_type: 'server.transcript.final', occurred_at: new Date().toISOString(),
    payload: { turn_id: randomUUID(), message_id: randomUUID(), speaker: index % 2 ? 'OPERATOR' : 'CUSTOMER', text_redacted: text, confidence: 1 },
  }));
  const cursors: number[] = [];
  const searches: Array<{ slot: unknown; revision: unknown }> = [];
  let socket: WebSocketRoute | undefined;
  let releaseSearch!: () => void;
  const firstSearch = new Promise<void>((resolve) => { releaseSearch = resolve; });
  let releasePreview!: () => void;
  let previewStarted!: () => void;
  const oldPreview = new Promise<void>(resolve => { releasePreview = resolve; });
  const previewRequested = new Promise<void>(resolve => { previewStarted = resolve; });
  let assigned = false;
  let lost = false;
  let bookingWrites = 0;
  let sharedLocationSearches = 0;
  let gpsReceipt: { key: string; result: Json } | undefined;
  let gpsCandidateSet: Json | undefined;
  let operatorVoiceStarts = 0;
  let operationReads = 0;
  let commandKey: string | undefined;
  let committed: Json | undefined;
  let gateOperation = false;
  let releaseOperation!: () => void;
  const operationGate = new Promise<void>(resolve => { releaseOperation = resolve; });
  let nextQueuePage = false;
  let releaseQueueSearch!: () => void;
  let queueSearchStarted!: () => void;
  const queueSearchGate = new Promise<void>(resolve => { releaseQueueSearch = resolve; });
  const queueSearchRead = new Promise<void>(resolve => { queueSearchStarted = resolve; });
  const queueContext = { ...ticket.context as Json, quote_id: null, booking_id: null };
  for (const field of ['route', 'selected_option_id', 'confirmation_request_id', 'operator_route_consent_revision']) {
    delete (queueContext as Json)[field];
  }
  const alternates = Array.from({ length: 5 }, (_, index) => ({
    ...structuredClone(ticket), handoff_request_id: randomUUID(),
    call_session_id: randomUUID(), created_at: new Date(Date.now() + 1000 * (index + 1)).toISOString(), context: queueContext,
  }));
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const url = new URL(request.url());
    const path = url.pathname;
    const body = request.postDataJSON() as Json | null;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { meta, data } });
    const error = (status: number, code: string) => route.fulfill({ status, headers, json: { meta, error: { code, message: code, retryable: false, recovery_action: 'RETRY', details: {} } } });
    if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-operator-token', token_type: 'Bearer', expires_in: 900,
      user: { user_id: operatorId, display_name: 'Tổng đài viên kiểm thử', role: 'OPERATOR' } });
    if (path.endsWith('/operator/handoffs')) {
      const query = url.searchParams.get('q')?.replace(/^#/, '');
      if (query === 'late queue response') {
        queueSearchStarted();
        await queueSearchGate;
        return send({ items: [alternates[4]], next_cursor: null });
      }
      if (query) return send({ items: alternates.filter(item => item.handoff_request_id.includes(query)), next_cursor: null });
      nextQueuePage = url.searchParams.has('cursor');
      return send(nextQueuePage ? { items: alternates.slice(3), next_cursor: null }
        : { items: [{ ...ticket, context: queueContext }, ...alternates.slice(0, 3)], next_cursor: alternates[2].handoff_request_id });
    }
    if (path.endsWith('/operator/handoffs/assigned')) return send({ items: [], next_cursor: null });
    if (path.endsWith('/claim')) {
      assigned = true;
      call.status = 'HUMAN_ACTIVE';
      Object.assign(ticket, { status: 'CLAIMED', operator_id: operatorId, claimed_at: new Date().toISOString(), voice_invitation: null });
      return send(ticket);
    }
    if (!assigned || lost) return error(403, 'FORBIDDEN');
    if (path.endsWith('/voice-invitations')) {
      ticket.voice_invitation = { invitation_id: randomUUID(), status: 'PENDING' };
      return send(ticket.voice_invitation as Json);
    }
    if (path.endsWith('/notes')) return send({ items: [], next_cursor: null });
    if (path.endsWith(`/operator/handoffs/${ticketId}/route-confirmations`)) {
      expect(body).toEqual({ expected_context_revision: 4, verbal_consent: true });
      ticket.context = { ...ticket.context as Json, operator_route_consent_revision: 4 };
      return send(call);
    }
    if (path.endsWith(`/operator/handoffs/${ticketId}/bookings`)) {
      bookingWrites++;
      expect(request.headers()['idempotency-key']).toBe(confirmation.confirmation_request_id);
      expect(body).toEqual({ expected_context_revision: 4, confirmation_request_id: confirmation.confirmation_request_id, verbal_consent: true });
      state.current_booking_id = booked.booking_id;
      return send(booked);
    }
    if (path.endsWith(`/bookings/${booked.booking_id}`)) return send(booked);
    if (path.endsWith(ticketId)) return send(ticket);
    if (path.endsWith(id)) return send(call);
    if (path.endsWith(String(quote.quote_id))) return send(quote);
    if (path.endsWith(String(confirmation.confirmation_request_id))) return send(confirmation);
    if (path.endsWith('/stream-tickets')) return send({
      ticket: 'synthetic-operator-journal-ticket', expires_at: new Date(Date.now() + 30_000).toISOString(), websocket_url: socketUrl,
      call_session_id: id, participant_role: 'OPERATOR', resume_after_seq: 0,
    });
    if (path.endsWith('/events')) {
      cursors.push(Number(url.searchParams.get('after_seq')));
      return send({ events: [], next_after_seq: 0, has_more: false, resync_required: false });
    }
    if (path.endsWith('/address-suggestions')) {
      if (body?.query === 'Gợi ý đến chậm') {
        previewStarted();
        await oldPreview;
        return send({ suggestions: [{ place_ref: 'late-preview', label: 'Địa chỉ cũ không được hiện' }] });
      }
      const spot = body?.slot === 'PICKUP' ? pickup : dropoff;
      return send({ suggestions: [{
        place_ref: (spot as Json).place_ref,
        label: body?.slot === 'PICKUP' ? 'Ga Hà Nội, sảnh chính' : 'Công viên, cổng chính',
        resolve_token: 'fixture-resolve-' + body?.slot,
      }] });
    }
    if (path.endsWith('/route-draft')) {
      if (gpsCandidateSet && (gpsCandidateSet.candidates as Json[]).some(candidate => candidate.candidate_id === body?.candidate_id)) {
        (state.candidate_sets as Json).pickup = {
          candidate_set_id: gpsCandidateSet.candidate_set_id,
          expires_at: gpsCandidateSet.expires_at,
          candidates: gpsCandidateSet.candidates,
        };
        gpsCandidateSet = undefined;
      }
      return send(applyRouteDraft(call, body));
    }
    if (path.endsWith('/location-candidates')) {
      const key = request.headers()['idempotency-key'];
      if (gpsReceipt?.key === key) return send(gpsReceipt!.result);
      const fix = ticket.shared_location as Json;
      expect(body).toEqual({ location: { lat: fix.lat, lng: fix.lng }, accuracy_m: fix.accuracy_m,
        observed_at: new Date(Number(fix.measured_at_ms)).toISOString(), expected_context_revision: call.context_revision });
      if (++sharedLocationSearches === 1) return error(422, 'LOCATION_INVALID');
      const result = { call_session_id: id, context_revision: call.context_revision, slot: 'PICKUP',
        candidate_set_id: randomUUID(), expires_at: expires,
        candidates: [{ candidate_id: randomUUID(), label: 'Ga Hà Nội, cổng GPS', address: {
          ...pickup as Json, display_address: 'Ga Hà Nội, cổng GPS', place_ref: 'fixture-pickup-gps',
        } }] };
      gpsCandidateSet = result;
      if (sharedLocationSearches === 2) {
        gpsReceipt = { key, result };
        return route.abort('connectionreset');
      }
      return send(result);
    }
    if (path.includes('/operations/')) {
      if (gpsReceipt && path.endsWith(gpsReceipt.key)) return send({ kind: 'OPERATION', operation: 'SUGGEST_PICKUP_LOCATION',
        idempotency_key: gpsReceipt.key, status: 'SUCCEEDED', original_http_status: 200,
        resource_type: 'CALL', resource_id: id, resource_url: null, retry_after_s: 0 });
      operationReads++;
      if (gateOperation) await operationGate;
      if (operationReads === 1) return error(404, 'NOT_FOUND');
      return send({ kind: 'OPERATION', operation: 'SEARCH_ADDRESS', idempotency_key: commandKey,
        status: operationReads === 2 ? 'PROCESSING' : operationReads === 4 ? 'FAILED' : 'SUCCEEDED', original_http_status: operationReads === 2 ? null : 200,
        resource_type: null, resource_id: null, resource_url: null, retry_after_s: operationReads === 2 ? 1 : 0 });
    }
    if (path.endsWith('/address-candidates')) {
      const key = request.headers()['idempotency-key'];
      if (committed && key === commandKey) return send(committed);
      searches.push({ slot: body?.slot, revision: body?.expected_context_revision });
      if (searches.length <= 2) expect(body?.suggestion_token).toBe('fixture-resolve-' + body?.slot);
      const slot = body?.slot === 'PICKUP' ? 'pickup' : 'dropoff';
      const revision = Number(call.context_revision) + 1;
      call.context_revision = revision;
      state.current_quote_id = null;
      state.current_confirmation_request_id = null;
      state.route = { ...(state.route as Json), [slot]: null, confirmed: false, confirmed_context_revision: null };
      if (searches.length === 3) {
        (state.candidate_sets as Json)[slot] = null;
        return error(503, 'PROVIDER_UNAVAILABLE');
      }
      const labels = slot === 'pickup' ? ['Ga Hà Nội, sảnh chính', 'Ga Hà Nội, lối Trần Quý Cáp', 'Ga Hà Nội, lối Trần Quý Cáp'] : ['Công viên, cổng chính', 'Công viên, cổng phía nam'];
      const data = { candidate_set_id: randomUUID(), expires_at: expires,
        candidates: labels.map((label, index) => ({ candidate_id: randomUUID(), label, address: index === 0
          ? (slot === 'pickup' ? pickup : dropoff)
          : { ...(slot === 'pickup' ? pickup as Json : dropoff as Json), display_address: `${label} · Cổng ${index}`, place_ref: `fixture-${slot}-${index}` } })) };
      (state.candidate_sets as Json)[slot] = data;
      if ([4, 5, 6].includes(searches.length)) {
        commandKey = key;
        committed = { call_session_id: id, context_revision: revision, slot: body?.slot, ...data };
        return route.abort('connectionreset');
      }
      if (searches.length === 1) await firstSearch;
      return send({ call_session_id: id, context_revision: revision, slot: body?.slot, ...data });
    }
    return error(404, 'NOT_FOUND');
  });
  await page.routeWebSocket(socketUrl, (open) => {
    socket = open;
    open.onMessage((raw) => {
      if (JSON.parse(String(raw)).type !== 'client.session.start') return;
      operatorVoiceStarts++;
      open.send(frame(id, 'server.session.ready', {
        actor_role: 'OPERATOR', controller: 'HUMAN', context_revision: 4, audio_epoch: 0, last_event_seq: 0,
        replay_status: 'RESYNC_REQUIRED', codec: 'pcm_s16le', sample_rate_hz: 16000, channels: 1, frame_ms: 20,
      }));
      open.send(frame(id, 'server.human.peer', { audio_epoch: 0, relay_generation: randomUUID() }));
    });
  });
  const [firstQueue] = await Promise.all([
    page.waitForResponse(response => response.request().method() === 'GET' && new URL(response.url()).pathname === '/api/v1/operator/handoffs',
      { timeout: 15_000 }),
    signIn(page, 'operator'),
  ]);
  expect(firstQueue.ok()).toBe(true);
  await expect(button(page, 'Nhận hỗ trợ')).toHaveCount(4);
  await expect(page.locator('.queue-table')).not.toContainText('Ga Hà Nội');
  await captureReview(page, info, 'O1');
  await page.setViewportSize({ width: 1366, height: 768 });
  await captureReview(page, info, 'O1-1366');
  await page.setViewportSize({ width: 1440, height: 900 });
  await button(page, 'Tải thêm').click();
  await expect(button(page, 'Nhận hỗ trợ')).toHaveCount(6);
  expect(nextQueuePage).toBe(true);
  const searchBox = page.getByRole('searchbox', { name: 'Tìm trong hàng chờ' });
  await searchBox.fill('#' + alternates[4].handoff_request_id.slice(0, 8));
  await expect(button(page, 'Nhận hỗ trợ')).toHaveCount(1);
  await expect(page.getByRole('row').filter({ hasText: '#' + alternates[4].handoff_request_id.slice(0, 8) })).toBeVisible();
  await searchBox.clear();
  await expect(button(page, 'Nhận hỗ trợ')).toHaveCount(4);
  await searchBox.fill('late queue response');
  await queueSearchRead;
  await searchBox.clear();
  await expect(button(page, 'Nhận hỗ trợ')).toHaveCount(4);
  const delayedQueue = page.waitForResponse(response => response.url().includes('q=late+queue+response'));
  releaseQueueSearch();
  await (await delayedQueue).finished();
  await expect(page.getByRole('row').filter({ hasText: '#' + alternates[4].handoff_request_id.slice(0, 8) })).toHaveCount(0);
  const row = page.getByRole('row').filter({ hasText: '#' + ticketId.slice(0, 8) });
  await row.getByRole('button', { name: 'Nhận hỗ trợ' }).click();
  const approveBooking = button(page, 'Khách đã đồng ý · Đặt xe');
  // A route and quote inherited from the customer's flow cannot attest to this handoff.
  const confirmRoute = button(page, 'Khách đã xác nhận hai điểm');
  await expect(confirmRoute).toBeEnabled();
  await expect(page.locator('.operator-tools button[aria-pressed]')).toHaveCount(0);
  await expect(approveBooking).toHaveCount(0);
  await confirmRoute.click();
  await expect(confirmRoute).toHaveCount(0);
  await expect(page.locator('.operator-tools button[aria-pressed]')).toHaveCount(4);
  await expect(page.locator('.operator-booking-total')).toContainText(String(selectedOption.service_name));
  await expect(page.locator('.operator-booking-total')).toContainText(Number(confirmation.amount_vnd).toLocaleString('vi-VN'));
  for (const [width, height] of [[1366, 768], [1440, 900]]) {
    await page.setViewportSize({ width, height });
    for (const theme of ['Sáng', 'Tối']) {
      await button(page, theme).click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme === 'Sáng' ? 'light' : 'dark');
      await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
      if (liveMap) {
        await expect(page.locator('.operator-map-wrap .vietmapgl-canvas')).toBeVisible({ timeout: 15_000 });
        await expect(page.locator('.operator-map-wrap [data-rendered-route]')).toHaveAttribute('data-rendered-route', 'vietmap/car');
      }
      await expect(approveBooking).toBeInViewport({ ratio: 1 });
      await expect(button(page, 'Kết thúc cuộc gọi')).toBeInViewport({ ratio: 1 });
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBe(height);
      await expect(page.locator('.operator-context')).toHaveCount(0);
      await page.screenshot({ path: info.outputPath(`O2-booking-${width}-${theme}.png`) });
    }
  }
  const sharedFix = page.getByText('Vị trí khách đã chia sẻ', { exact: true });
  await expect(sharedFix).toHaveCount(0);
  ticket.shared_location = { share_id: randomUUID(), lat: 10.779, lng: 106.694, accuracy_m: 12,
    measured_at_ms: Date.now(), shared_at: new Date().toISOString() };
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(sharedFix).toBeVisible();
  await expect(page.getByText(/Sai số khoảng 12 m/)).toBeVisible();
  if (liveMap) await expect(page.getByRole('img', { name: 'Vị trí khách đã chia sẻ' })).toBeAttached();
  ticket.shared_location = { ...ticket.shared_location as Json, lat: 10.7788, accuracy_m: 14, measured_at_ms: Date.now() };
  await expect(page.getByText(/Sai số khoảng 14 m/)).toBeVisible({ timeout: 5_000 });
  await expect(button(page, 'Bật micro')).toBeDisabled();
  await button(page, 'Mời khách trao đổi').click();
  await expect(page.getByText('Đang chờ khách trả lời')).toBeVisible();
  ticket.voice_invitation = { ...ticket.voice_invitation as Json, status: 'ACCEPTED' };
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(button(page, 'Bật micro')).toBeEnabled();
  expect(operatorVoiceStarts).toBe(0);
  await button(page, 'Bật micro').click();
  await expect(button(page, 'Tắt micro')).toBeVisible();
  socket?.send(frame(id, entries[1].event_type, entries[1].payload, entries[1].seq, entries[1].event_id));
  await expect(page.getByText(entries[1].payload.text_redacted, { exact: true })).toHaveCount(0);
  await expect(page.getByText('Nội dung cuộc trò chuyện')).toHaveCount(0);
  expect(cursors).toEqual([]);
  expect(operatorVoiceStarts).toBe(1);
  const mapFallback = page.getByText('Bản đồ chưa sẵn sàng.', { exact: true });
  if (!liveMap) {
    await expect(mapFallback).toBeVisible();
    const routeToolbar = await page.locator('.operator-map-toolbar').boundingBox();
    const mapMessage = await mapFallback.boundingBox();
    expect(mapMessage!.y).toBeGreaterThan(routeToolbar!.y + routeToolbar!.height);
  }
  await captureReview(page, info, 'O2');

  await page.setViewportSize({ width: 1366, height: 768 });
  const lastOption = page.locator('.operator-tools button[aria-pressed=true]');
  await lastOption.focus();
  await page.keyboard.press('Tab');
  await expect(approveBooking).toBeFocused();
  expect(bookingWrites).toBe(0);
  await page.keyboard.press('Enter');
  const bookingCode = page.locator('.operator-primary-actions').getByText(String(booked.booking_code).replace(/^GSM-DEMO-/, 'GSM-'));
  await expect(bookingCode).toBeInViewport({ ratio: 1 });
  expect(bookingWrites).toBe(1);
  await page.screenshot({ path: info.outputPath('O2-booked-1366.png') });
  // Restore the original fixture before exercising the independent route-edit scenarios.
  state.current_booking_id = null;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(approveBooking).toBeInViewport({ ratio: 1 });
  await page.setViewportSize({ width: 1440, height: 900 });

  await button(page, 'Chỉnh sửa tuyến').click();
  const address = page.getByRole('combobox', { name: 'Điểm đón', exact: true });
  await button(page, 'Xóa điểm đón').click();
  await expect(approveBooking).toHaveCount(0);
  await button(page, 'Hủy sửa địa chỉ').click();
  await expect(approveBooking).toBeInViewport({ ratio: 1 });
  expect(searches).toHaveLength(0);
  await button(page, 'Chỉnh sửa tuyến').click();
  const destination = page.getByRole('combobox', { name: 'Điểm đến', exact: true });
  const find = button(page, 'Tìm điểm đón');
  await address.fill('Gợi ý đến chậm');
  await previewRequested;
  await address.fill('Ga Hà Nội');
  await expect(approveBooking).toHaveCount(0);
  await expect(page.getByRole('option', { name: 'Ga Hà Nội, sảnh chính' })).toBeVisible();
  releasePreview();
  await expect(page.getByRole('option', { name: 'Địa chỉ cũ không được hiện' })).toHaveCount(0);
  await address.press('Escape');
  await expect(address).toHaveAttribute('aria-expanded', 'false');
  await address.press('ArrowDown');
  await address.press('Enter');
  await expect.poll(() => searches.length).toBe(1);
  await expect(destination).toHaveAttribute('readonly', '');
  releaseSearch();
  await expect(address).toHaveValue(String((pickup as Json).display_address));
  const longAddress = 'Công viên Thống Nhất, cổng đường Đại Cồ Việt, phường Bạch Mai, quận Hai Bà Trưng, Hà Nội';
  await destination.fill(longAddress);
  await expect(destination).toHaveValue(longAddress);
  await expect(button(page, 'Trả về AI')).toBeInViewport();
  await page.getByRole('option', { name: 'Công viên, cổng chính' }).click();
  await expect(destination).toHaveValue(String((dropoff as Json).display_address));
  expect(searches).toEqual([{ slot: 'PICKUP', revision: 4 }, { slot: 'DROPOFF', revision: 6 }]);
  const findShared = button(page, 'Tìm địa chỉ từ vị trí khách');
  await findShared.click();
  await expect(page.getByRole('alert').filter({ hasText: 'Chưa thể tìm địa chỉ từ vị trí đã chia sẻ' })).toBeVisible();
  await findShared.click();
  await button(page, 'Kiểm tra yêu cầu hỗ trợ').click();
  await expect(page.getByRole('option', { name: 'Ga Hà Nội, cổng GPS' })).toBeVisible();
  await expect(address).toHaveValue(String((pickup as Json).display_address));
  ticket.shared_location = { ...ticket.shared_location as Json, share_id: randomUUID(), measured_at_ms: Date.now(), accuracy_m: 15 };
  await expect(page.getByText(/Sai số khoảng 15 m/)).toBeVisible();
  await expect(page.getByRole('option', { name: 'Ga Hà Nội, cổng GPS' })).toHaveCount(0);
  await expect(page.getByText('Vị trí khách đã thay đổi. Bấm tìm lại để dùng vị trí mới.')).toBeVisible();
  await findShared.click();
  await expect(page.getByRole('option', { name: 'Ga Hà Nội, cổng GPS' })).toBeVisible();
  await expect(page.locator('.operator-summary-route')).not.toContainText('Ga Hà Nội, cổng GPS');
  await address.press('ArrowDown');
  await address.press('Enter');
  await expect(page.locator('.operator-summary-route')).toContainText('Ga Hà Nội, cổng GPS');
  await captureReview(page, info, 'O2-addresses');
  await address.fill('Ga Hà Nội cổng khác');
  await find.click();
  await expect(page.getByText(/Dịch vụ địa chỉ hoặc bản đồ chưa sẵn sàng/)).toBeVisible();
  await expect(page.getByText('Ga Hà Nội, sảnh chính', { exact: true })).toHaveCount(0);
  await address.fill('Cổng thử đối soát');
  await find.click();
  const checkRide = button(page, 'Kiểm tra yêu cầu hỗ trợ');
  const resend = button(page, 'Gửi lại cùng mã hỗ trợ');
  await checkRide.click();
  await expect(resend).toBeVisible();
  await checkRide.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await expect(page.locator('.operator-workspace-alert')).toContainText('Yêu cầu đang xử lý.');
  await expect(resend).toHaveCount(0);
  expect(operationReads).toBe(2);
  await checkRide.click();
  await expect(checkRide).toHaveCount(0);
  expect(searches).toHaveLength(4);
  await address.fill('Cổng thử thất bại');
  await find.click();
  await checkRide.click();
  await expect(page.locator('.operator-workspace-alert')).toContainText('Yêu cầu đã thất bại.');
  await expect(resend).toHaveCount(0);
  await address.fill('Cổng thử mất quyền');
  await find.click();
  gateOperation = true;
  await checkRide.click();
  await expect.poll(() => operationReads).toBe(5);
  lost = true;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.locator('[data-frame="O2"]')).toHaveCount(0);
  releaseOperation();
  await expect(resend).toHaveCount(0);
  expect(searches).toHaveLength(6);
  await expect(page.getByText('Bạn không còn được phân công ca này.')).toBeVisible();
  await expect(page.getByText(entries[0].payload.text_redacted, { exact: true })).toHaveCount(0);
  await expect(sharedFix).toHaveCount(0);
  await expect(find).toHaveCount(0);
});
