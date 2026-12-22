import { expect, test, type Page } from '@playwright/test';
import { applyRouteDraft, storeAddressCandidates } from '../route-draft-fixture';
import { pickAddress } from '../address-choice';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

function fixture(name: string) {
  const item = examples.fixtures.find((entry) => entry.name === name);
  if (!item) throw new Error(name);
  return structuredClone(item.value) as { data: Record<string, unknown>; meta: Record<string, unknown> };
}

type PositionReply = { code: number; delay?: number } | { accuracy: number; age?: number; delay?: number };

async function stubPosition(page: Page, replies: PositionReply[]) {
  await page.evaluate((replies) => {
    const attempts: PositionOptions[] = [];
    Object.assign(window, { testPositionAttempts: attempts, testPositionAt: 0 });
    Object.defineProperty(navigator, 'geolocation', { configurable: true, value: {
      getCurrentPosition(success: PositionCallback, failure: PositionErrorCallback, options: PositionOptions) {
        const reply = replies[attempts.length];
        attempts.push(options);
        if (!reply) return;
        setTimeout(() => {
          if ('code' in reply) failure({ code: reply.code } as GeolocationPositionError);
          else {
            Object.assign(window, { testPositionAt: performance.now() });
            success({ coords: { latitude: 21.03, longitude: 105.85, accuracy: reply.accuracy },
              timestamp: Date.now() - (reply.age ?? 0) } as GeolocationPosition);
          }
        }, reply.delay ?? 0);
      },
    } });
  }, replies);
  return () => page.evaluate(() => (window as unknown as { testPositionAttempts: PositionOptions[] }).testPositionAttempts);
}

async function contrast(locator: Locator) {
  return locator.evaluate((node) => {
    const parse = (value: string) => { const n = value.match(/[\d.]+/g)?.map(Number); if (!n || n.length < 3) throw new Error('Unsupported color'); return [n[0], n[1], n[2], n[3] ?? 1]; };
    const blend = (a: number[], b: number[]) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
    const layers: Element[] = [];
    for (let current: Element | null = node; current; current = current.parentElement) {
      layers.push(current); const style = getComputedStyle(current);
      if (style.backgroundImage !== 'none') throw new Error('Gradient is not measured');
      if (parse(style.backgroundColor)[3] === 1) break;
    }
    let background = [255, 255, 255, 1];
    for (const layer of layers.reverse()) background = blend(parse(getComputedStyle(layer).backgroundColor), background);
    const foreground = blend(parse(getComputedStyle(node).color), background);
    const luminance = (color: number[]) => {
      const [r, g, b] = color.slice(0, 3).map((n) => { const x = n / 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const values = [luminance(background), luminance(foreground)].sort((a, b) => a - b);
    return (values[1] + 0.05) / (values[0] + 0.05);
  });
}

test('GPS selects pickup without changing stage, and vehicle switching reuses the quote', async ({ page, context }, testInfo) => {
  test.setTimeout(75_000);
  const review = process.env.GSM_UI_REVIEW;
  if (review) test.setTimeout(review === 'interactive' ? 0 : 60000);
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 21.03, longitude: 105.85, accuracy: 20 });
  const call = fixture('03_call_snapshot').data;
  const state = call.state_snapshot as Record<string, unknown>;
  const oldRoute = state.route as Record<string, unknown>;
  const destination = oldRoute.dropoff as Record<string, unknown>;
  const address = { ...(oldRoute.pickup as Record<string, unknown>), location: { lat: 21.03, lng: 105.85 }, source: 'DEVICE_LOCATION' };
  const meta = fixture('03_call_snapshot').meta;
  const callId = String(call.call_session_id);
  call.context_revision = 0;
  state.booking_for = 'SELF'; state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
  state.candidate_sets = { pickup: null, dropoff: null };
  state.fallback = { manual_input_allowed: true, manual_input_policy: 'NONVOICE_PILOT', retry_count: 0 };
  const commands: { path: string; body: Record<string, unknown>; key: string | undefined }[] = [];
  const locationRequests = () => commands.filter((entry) => entry.path.endsWith('/location-candidates'));
  let locationError: 'OUTSIDE_SERVICE_AREA' | 'PROVIDER_UNAVAILABLE' | 'WRONG_COORDINATES' | null = null;
  const gpsLabel = 'Quảng trường Đông Kinh Nghĩa Thục';
  const gpsCandidateId = '00000000-0000-4000-8000-000000000011';
  Object.assign(address, { display_address: gpsLabel });
  let creates = 0;
  const selections = () => commands.filter((entry) => entry.path.endsWith('/route-draft') && entry.body.candidate_id);
  let confirmation: Record<string, unknown> | null = null;
  let confirmationCount = 0;
  let bookingCount = 0;
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174', 'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request(), path = new URL(request.url()).pathname;
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (path === '/api/v1/bookings' && request.method() === 'POST') bookingCount += 1;
    let data: Record<string, unknown>;
    if (path === '/ready') return route.fulfill({ headers, json: { capabilities: { pickup_location_can_start_call: true, pickup_location: {
      max_age_s: 120, max_accuracy_m: 200, future_skew_s: 30,
    } } } });
    if (path.endsWith('/auth/login')) data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900, user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' } };
    else if (path === '/api/v1/calls' || path === '/api/v1/calls/' + callId) {
      if (request.method() === 'POST') creates++;
      data = call;
    }
    else if (path.endsWith('/location-candidates')) {
      commands.push({ path, body: request.postDataJSON(), key: request.headers()['idempotency-key'] });
      if (locationError === 'PROVIDER_UNAVAILABLE') return route.fulfill({ status: 503, headers, json: {
        error: { code: locationError, message: 'provider was unavailable', recovery_action: 'RETRY_SAME_REQUEST', retryable: true, details: [] }, meta,
      } });
      if (locationError === 'OUTSIDE_SERVICE_AREA') return route.fulfill({ status: 422, headers, json: {
        error: { code: 'LOCATION_INVALID', message: 'invalid location', recovery_action: 'CLARIFY', retryable: false, details: [{ field: 'location', reason: locationError }] }, meta,
      } });
      const expectedRevision = Number(request.postDataJSON().expected_context_revision);
      expect(expectedRevision).toBe(call.context_revision);
      data = { call_session_id: callId, context_revision: expectedRevision + 1, slot: 'PICKUP', candidate_set_id: '00000000-0000-4000-8000-000000000013', expires_at: new Date(Date.now() + 300000).toISOString(), candidates: [
        { candidate_id: '00000000-0000-4000-8000-000000000014', address: { ...address, place_ref: 'fixture:gps-nearby', location: { lat: 21.032, lng: 105.85 } }, label: 'Địa danh ở gần' },
        ...(locationError === 'WRONG_COORDINATES' ? [] : [
          { candidate_id: gpsCandidateId, address, label: gpsLabel },
          { candidate_id: '00000000-0000-4000-8000-000000000015', address: { ...address, place_ref: 'fixture:gps-lake', display_address: 'Hồ Hoàn Kiếm' }, label: 'Hồ Hoàn Kiếm' },
        ]),
      ] };
      storeAddressCandidates(call, data);
    } else if (path.endsWith('/booking-context')) {
      commands.push({ path, body: request.postDataJSON(), key: request.headers()['idempotency-key'] });
      const body = request.postDataJSON();
      call.context_revision = Number(body.expected_context_revision) + 1; state.booking_for = body.booking_for;
      state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
      state.candidate_sets = { pickup: null, dropoff: null }; data = call;
    } else if (path.endsWith('/confirmation-requests')) {
      const body = request.postDataJSON(); confirmationCount += 1;
      commands.push({ path, body, key: request.headers()['idempotency-key'] });
      confirmation = fixture('09_confirmation_response').data;
      confirmation.call_session_id = callId; confirmation.context_revision = call.context_revision;
      confirmation.quote_id = body.quote_id; confirmation.selected_option_id = body.selected_option_id;
      confirmation.summary_text = body.selected_option_id === '00000000-0000-4000-8000-000000000022'
        ? 'Đón test → Đến test | Xe máy điện | 15.000 đ' : 'Đón test → Đến test | Ô tô điện | 80.000 đ';
      confirmation.amount_vnd = body.selected_option_id === '00000000-0000-4000-8000-000000000022' ? 15000 : 80000;
      confirmation.confirmation_request_id = `00000000-0000-4000-8000-${String(100 + confirmationCount).padStart(12, '0')}`;
      confirmation.idempotency_key = confirmation.confirmation_request_id;
      confirmation.expires_at = new Date(Date.now() + 300000).toISOString(); data = confirmation;
    } else if (path.endsWith('/presentations') && confirmation) {
      commands.push({ path, body: request.postDataJSON(), key: request.headers()['idempotency-key'] });
      data = { event_id: '00000000-0000-4000-8000-000000000031', confirmation_request_id: confirmation.confirmation_request_id,
        channel: 'SCREEN', summary_hash: confirmation.summary_hash, completed: true, recorded_at: new Date().toISOString() };
    } else if (path.endsWith('/address-candidates')) {
      const body = request.postDataJSON(); const pickup = body.slot === 'PICKUP';
      call.context_revision = Number(body.expected_context_revision) + 1;
      data = { call_session_id: callId, context_revision: call.context_revision, slot: body.slot,
        candidate_set_id: '00000000-0000-4000-8000-000000000013', expires_at: new Date(Date.now() + 300000).toISOString(),
        candidates: [{ candidate_id: pickup ? '00000000-0000-4000-8000-000000000011' : '00000000-0000-4000-8000-000000000012', address: pickup ? { ...address, source: 'TEXT_SEARCH', display_address: 'Đón test' } : destination, label: pickup ? 'Đón test' : 'Đến test' }] };
      storeAddressCandidates(call, data);
    } else if (path.endsWith('/route-draft')) {
      commands.push({ path, body: request.postDataJSON(), key: request.headers()['idempotency-key'] });
      data = applyRouteDraft(call, request.postDataJSON());
    } else if (path.endsWith('/address-suggestions')) data = { suggestions: request.postDataJSON().query === 'Điểm A' ? [{
      label: 'Đón test', place_ref: address.place_ref, resolve_token: 'fixture-resolve-token',
    }] : [] };
    else if (path.endsWith('/route-confirmations')) {
      call.context_revision = Number(call.context_revision) + 1;
      state.route = { pickup: address, dropoff: destination, confirmed: true, confirmed_context_revision: call.context_revision }; data = call;
    } else if (path.endsWith('/quotes') || path.includes('/api/v1/quotes/')) {
      commands.push({ path, body: request.method() === 'POST' ? request.postDataJSON() : {}, key: request.headers()['idempotency-key'] });
      data = fixture('07_quote_response').data;
      data.call_session_id = callId; data.context_revision = call.context_revision; data.pickup = address; data.dropoff = destination;
      data.expires_at = new Date(Date.now() + 300000).toISOString(); data.booking_for = 'SELF';
      data.availability = [{ vehicle_category: 'CAR', status: 'READY' }, { vehicle_category: 'MOTORBIKE', status: 'READY' }];
      const first = (data.options as Record<string, unknown>[])[0];
      const car: Record<string, unknown> = { ...first, vehicle_category: 'CAR', route: { provider: 'VIETMAP', travel_mode: 'DRIVE', distance_m: 9000, duration_s: 1200 }, map_route: null };
      const bike: Record<string, unknown> = { ...first, option_id: '00000000-0000-4000-8000-000000000022', service_name: 'Xe máy', rank: 2, fare_vnd: 15000,
        vehicle_category: 'MOTORBIKE', route: { provider: 'VIETMAP', travel_mode: 'TWO_WHEELER', distance_m: 5000, duration_s: 600 }, map_route: null };
      if (request.method() === 'GET') {
        car.map_route = { provider: 'VIETMAP', profile: 'vietmap/car', geometry: { type: 'LineString', coordinates: [[105.85, 21.03], [105.86, 21.04]] }, expires_at: String(data.expires_at), warnings: [] };
        bike.map_route = { provider: 'VIETMAP', profile: 'vietmap/motorcycle', geometry: { type: 'LineString', coordinates: [[105.85, 21.03], [105.853, 21.036], [105.86, 21.04]] }, expires_at: String(data.expires_at), warnings: ['Tuyến hai bánh đang thử nghiệm'] };
      }
      data.options = [car, bike];
    } else return route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
    return route.fulfill({ status: 200, headers, json: { data, meta } });
  });
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  const captureCall = async (name: string) => {
    if (!review || review === 'interactive') return;
    for (const width of [390, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      for (const theme of ['Sáng', 'Tối']) {
        await page.getByRole('button', { name: new RegExp(theme) }).click();
        await page.waitForTimeout(600);
        await page.screenshot({ path: testInfo.outputPath(`${name}-${width}-${theme}.png`), fullPage: true });
      }
    }
  };
  await captureCall('call');
  if (review === 'interactive') { await page.pause(); return; }
  const stage = page.getByRole('region', { name: 'Thông tin đặt xe' });
  const pickupField = page.getByRole('combobox', { name: 'Điểm đón', exact: true });
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(stage).toHaveAttribute('data-stage', 'call');
  await expect(page.locator('.extracted-route').getByText(gpsLabel)).toBeVisible();
  await expect(page.locator('.map-context-bar').getByText(gpsLabel)).toBeVisible();
  await expect(page.getByRole('button', { name: gpsLabel })).toHaveCount(0);
  await expect(page.getByText('Thoại chưa sẵn sàng', { exact: true })).toBeVisible();
  expect(creates).toBe(1);
  expect(locationRequests()[0].body).toMatchObject({ location: { lat: 21.03, lng: 105.85 }, accuracy_m: 20, expected_context_revision: 0 });
  expect(locationRequests()[0].key).toBeTruthy();
  expect(selections()[0].body).toMatchObject({ slot: 'PICKUP', candidate_id: gpsCandidateId, expected_context_revision: 1 });
  expect(selections()[0].key).toBeTruthy();
  expect(commands.filter((entry) => entry.path.endsWith('/quotes'))).toHaveLength(0);
  await page.screenshot({ path: testInfo.outputPath('gps-voice-pickup.png'), fullPage: true, style: '.skip-link:not(:focus) { visibility: hidden; }' });
  await captureCall('pilot');
  await page.getByRole('button', { name: 'Nhập bằng tay', exact: true }).click();
  await expect(stage).toHaveAttribute('data-stage', 'planner');
  await expect(pickupField).toHaveValue(gpsLabel);
  await page.getByRole('button', { name: 'Dùng vị trí hiện tại' }).click();
  expect(locationRequests()).toHaveLength(1);
  expect(selections()).toHaveLength(1);
  await page.getByRole('button', { name: 'Đặt hộ', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Đặt hộ', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Dùng vị trí hiện tại' })).toHaveCount(0);
  await expect(pickupField).toHaveValue('');
  const other = commands.find((entry) => entry.path.endsWith('/booking-context'));
  expect(other?.body).toEqual({ booking_for: 'OTHER', expected_context_revision: 2 });
  expect(other?.key).toBeTruthy();
  await page.getByRole('button', { name: 'Đặt cho mình', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Đặt hộ', exact: true })).toHaveAttribute('aria-pressed', 'false');
  const gps = page.getByRole('button', { name: 'Dùng vị trí hiện tại' });
  for (const { replies, message } of [
    { replies: [{ code: 1 }], message: /chưa cho phép vị trí/ },
    { replies: [{ code: 2 }], message: /chưa cung cấp được vị trí/ },
    { replies: [{ code: 3 }, { code: 3 }], message: /lấy vị trí quá lâu/i },
    { replies: [{ accuracy: 20, age: 180_000 }, { accuracy: 20, age: 180_000 }], message: /Vị trí thiết bị đã cũ/ },
    { replies: [{ accuracy: 500 }, { accuracy: 500 }], message: /chưa đủ chính xác/ },
  ]) {
    const attempts = await stubPosition(page, replies);
    await gps.click();
    await expect(page.getByText(message)).toBeVisible();
    expect(await attempts()).toHaveLength(replies.length);
    expect(locationRequests()).toHaveLength(1);
  }
  const afterTimeout = await stubPosition(page, [{ code: 3, delay: 200 }, { accuracy: 25, delay: 200 }]);
  await gps.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await expect(pickupField).toHaveValue(gpsLabel);
  await expect(stage).toHaveAttribute('data-stage', 'planner');
  await expect(page).toHaveURL(/\/customer\/call$/);
  expect(await afterTimeout()).toMatchObject([{ enableHighAccuracy: false, maximumAge: 120_000 }, { enableHighAccuracy: true, maximumAge: 0 }]);
  expect(locationRequests()).toHaveLength(2);
  expect(locationRequests()[1].body.accuracy_m).toBe(25);
  const useCache = await stubPosition(page, []);
  await gps.click();
  await expect(pickupField).toHaveValue(gpsLabel);
  expect(await useCache()).toHaveLength(0);
  expect(locationRequests()).toHaveLength(2);
  expect(selections()).toHaveLength(2);
  await expect(page.getByRole('button', { name: gpsLabel })).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath('gps-planner-pickup.png'), fullPage: true, style: '.skip-link:not(:focus) { visibility: hidden; }' });

  await pickupField.fill('Bản nháp');
  for (const { error, message, nativeCalls } of [
    { error: 'WRONG_COORDINATES' as const, message: /Chưa xác định được địa chỉ của ghim nháp/, nativeCalls: 1 },
    { error: 'PROVIDER_UNAVAILABLE' as const, message: /Dịch vụ tra địa chỉ đang gián đoạn/, nativeCalls: 0 },
    { error: 'OUTSIDE_SERVICE_AREA' as const, message: /nằm ngoài vùng phục vụ/, nativeCalls: 0 },
  ]) {
    locationError = error;
    const attempts = await stubPosition(page, [{ accuracy: 20 }]);
    await gps.click();
    await expect(page.locator('.directions-sidebar').getByText(message)).toBeVisible();
    await expect(pickupField).toHaveValue('Bản nháp');
    expect(await attempts()).toHaveLength(nativeCalls);
    expect(selections()).toHaveLength(2);
  }
  locationError = null;
  expect(locationRequests()).toHaveLength(5);
  const lateWhileEditing = await stubPosition(page, [{ accuracy: 20, delay: 500 }]);
  await gps.click();
  await pickupField.fill('Điểm A');
  await expect(page.getByRole('option', { name: 'Đón test' })).toBeVisible();
  await page.waitForTimeout(550);
  expect(await lateWhileEditing()).toHaveLength(1);
  expect(locationRequests()).toHaveLength(5);
  await page.getByRole('option', { name: 'Đón test' }).click();
  await expect(pickupField).toHaveValue('Đón test');
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /^Đến test(?: |$)/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  const car = page.getByRole('radio', { name: /Ô tô điện/ });
  const bike = page.getByRole('radio', { name: /Xe máy điện/ });
  const carTab = page.getByRole('button', { name: 'Ô tô', exact: true });
  const bikeTab = page.getByRole('button', { name: 'Xe máy', exact: true });
  await expect(car).toBeVisible(); await expect(bike).toHaveCount(0);
  for (let index = 0; index < 10; index++) { await bikeTab.click(); await bike.check(); await carTab.click(); await car.check(); }
  await bikeTab.click(); await bike.check();
  const selected = page.locator('.service-tier-row.selected');
  await expect(selected).toContainText('15.000 đ');
  await expect(selected).toContainText('Đón trong');
  await expect(selected).toContainText('10 phút di chuyển · 5 km');
  await expect(page.getByText('Tuyến hai bánh đang thử nghiệm')).toBeVisible();
  // No browser token in this suite: the map reports itself unavailable, but each vehicle
  // still selects its own engine route (VietMap motorcycle and car profiles).
  const mapEvidence = page.getByText('Bản đồ chưa sẵn sàng.');
  await expect(mapEvidence).toBeVisible();
  const routeMap = page.getByRole('region', { name: 'Bản đồ hành trình' });
  await expect(routeMap).toHaveAttribute('data-route', 'vietmap/motorcycle');
  await carTab.click(); await car.check();
  await expect(routeMap).toHaveAttribute('data-route', 'vietmap/car');
  await bikeTab.click(); await bike.check();
  await expect(routeMap).toHaveAttribute('data-route', 'vietmap/motorcycle');
  expect(commands.filter((entry) => entry.path.endsWith('/quotes'))).toHaveLength(1);
  expect(commands.filter((entry) => entry.path.includes('/api/v1/quotes/'))).toHaveLength(1);
  for (const width of [360, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const theme of ['Sáng', 'Tối']) {
      await page.getByRole('button', { name: new RegExp(theme) }).click();
      await page.waitForTimeout(600);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      expect(await contrast(page.getByText('Xe máy điện', { exact: true }))).toBeGreaterThanOrEqual(4.5);
      expect(await contrast(mapEvidence)).toBeGreaterThanOrEqual(4.5);
      await bike.focus(); await expect(bike).toBeFocused();
      expect(await bike.locator('..').evaluate((element) => parseFloat(getComputedStyle(element).outlineWidth))).toBeGreaterThanOrEqual(3);
      await page.screenshot({ path: testInfo.outputPath(`map-${width}-${theme}.png`), fullPage: true, style: '.skip-link:not(:focus) { visibility: hidden; }' });
    }
  }
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.screenshot({ path: testInfo.outputPath('consent.png'), fullPage: true });
  await page.getByRole('button', { name: 'Đổi loại xe' }).click();
  await carTab.click(); await car.check();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  const confirmations = commands.filter((entry) => entry.path.endsWith('/confirmation-requests'));
  const receipts = commands.filter((entry) => entry.path.endsWith('/presentations'));
  expect(confirmations).toHaveLength(2); expect(receipts).toHaveLength(2);
  expect(confirmations[0].body.selected_option_id).not.toBe(confirmations[1].body.selected_option_id);
  expect(receipts[0].path).not.toBe(receipts[1].path);
  expect(bookingCount).toBe(0);
  await page.getByRole('button', { name: 'Sửa hành trình' }).click();
  await stubPosition(page, [{ accuracy: 20, delay: 1000 }]);
  await page.getByRole('button', { name: 'Dùng vị trí hiện tại' }).click();
  await page.getByRole('link', { name: 'Chuyến của tôi' }).first().click();
  await page.waitForTimeout(1200);
  expect(locationRequests()).toHaveLength(5);
});

for (const scenario of ['granted', 'prompt', 'denied', 'manual', 'gesture', 'policy', 'voice-fallback', 'voice-auto', 'late-reverse', 'late-edit'] as const) test(`desktop GPS after login: ${scenario}`, async ({ page }, testInfo) => {
  const voiceFirst = scenario === 'policy' || scenario === 'voice-fallback' || scenario === 'voice-auto';
  await page.addInitScript((scenario) => {
    const status = Object.assign(new EventTarget(), { state: ['granted', 'policy', 'voice-fallback', 'voice-auto'].includes(scenario) ? 'granted' : 'prompt' });
    Object.defineProperty(navigator, 'permissions', { configurable: true, value: { query: async () => status } });
    const probes: PositionOptions[] = [];
    Object.assign(window, { testPositionAttempts: probes, denyTestPosition: () => {
      status.state = 'denied'; status.dispatchEvent(new Event('change'));
    }, testMicrophoneStarts: 0 });
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { configurable: true, value: () => {
      const target = window as unknown as { testMicrophoneStarts: number };
      target.testMicrophoneStarts++;
      return Promise.reject(new Error('Unexpected microphone capture'));
    } });
    Object.defineProperty(navigator, 'geolocation', { configurable: true, value: {
      getCurrentPosition(success: PositionCallback, failure: PositionErrorCallback, options: PositionOptions) {
        probes.push(options);
        if (scenario === 'gesture' && document.activeElement?.classList.contains('map-location') !== true) {
          queueMicrotask(() => failure({ code: 1 } as GeolocationPositionError));
          return;
        }
        Object.assign(window, { releaseTestPosition: () => {
          status.state = 'granted'; status.dispatchEvent(new Event('change'));
          success({ coords: { latitude: 21.03, longitude: 105.85, accuracy: 20 }, timestamp: Date.now() } as GeolocationPosition);
        } });
      },
    } });
  }, scenario);

  const { data: call, meta } = fixture('03_call_snapshot');
  const state = call.state_snapshot as Record<string, unknown>;
  const originalRoute = state.route as Record<string, unknown>;
  const label = 'Quảng trường Đông Kinh Nghĩa Thục';
  const address = { ...(originalRoute.pickup as Record<string, unknown>), location: { lat: 21.03, lng: 105.85 }, source: 'DEVICE_LOCATION', display_address: label };
  call.context_revision = 0;
  state.booking_for = 'SELF'; state.route = { pickup: null, dropoff: scenario === 'voice-auto' ? null : originalRoute.dropoff, confirmed: false, confirmed_context_revision: null };
  state.candidate_sets = { pickup: null, dropoff: null };
  state.fallback = { manual_input_allowed: scenario !== 'policy' && scenario !== 'voice-auto', manual_input_policy: voiceFirst ? 'VOICE_FIRST' : 'NONVOICE_PILOT', retry_count: 0 };
  const callId = String(call.call_session_id);
  const headers = { 'Access-Control-Allow-Origin': testInfo.project.use.baseURL!, 'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  let reverses = 0, creates = 0, saves = 0, unexpected = 0;
  let releaseReverse: () => void = () => {};
  const reverseGate = new Promise<void>((resolve) => { releaseReverse = resolve; });
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request(), path = new URL(request.url()).pathname;
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (path === '/ready') return route.fulfill({ headers, json: { capabilities: { pickup_location_can_start_call: !voiceFirst || scenario === 'voice-auto' } } });
    if (path.endsWith('/auth/login')) return route.fulfill({ headers, json: { meta, data: {
      access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
      user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' },
    } } });
    if (path === '/api/v1/calls' || path === `/api/v1/calls/${callId}`) {
      if (request.method() === 'POST') creates++;
      return route.fulfill({ status: request.method() === 'POST' ? 201 : 200, headers, json: { meta, data: call } });
    }
    if (path.endsWith('/location-candidates')) {
      reverses++;
      const revision = Number(request.postDataJSON().expected_context_revision);
      expect(revision).toBe(call.context_revision);
      const data = { call_session_id: callId, context_revision: revision + 1, slot: 'PICKUP', candidate_set_id: '00000000-0000-4000-8000-000000000013', expires_at: new Date(Date.now() + 300000).toISOString(), candidates: [{ candidate_id: '00000000-0000-4000-8000-000000000011', address, label }] };
      storeAddressCandidates(call, data);
      if (scenario === 'late-reverse' || scenario === 'late-edit' || scenario === 'voice-auto') await reverseGate;
      return route.fulfill({ headers, json: { data, meta } });
    }
    if (path.endsWith('/route-draft')) {
      saves++;
      return route.fulfill({ headers, json: { meta, data: applyRouteDraft(call, request.postDataJSON()) } });
    }
    if (request.method() === 'POST') unexpected++;
    return route.fulfill({ status: 404, headers });
  });
  const login = async () => {
    await page.goto('/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await expect(page).toHaveURL(/\/customer\/call$/);
  };
  await login();
  const stage = page.getByRole('region', { name: 'Thông tin đặt xe' });
  const gps = page.getByRole('button', { name: /Dùng vị trí (hiện tại|của tôi)/ });
  const probes = () => page.evaluate(() => (window as unknown as { testPositionAttempts: PositionOptions[] }).testPositionAttempts.length);
  const releasePosition = () => page.evaluate(() => (window as unknown as { releaseTestPosition: () => void }).releaseTestPosition());
  await expect(stage).toHaveAttribute('data-stage', 'call');
  await expect(gps).toHaveCount(1);
  if (scenario === 'gesture') {
    await expect(page.getByText('Bấm Dùng vị trí hiện tại để trình duyệt hỏi quyền vị trí.')).toBeVisible();
    expect(await probes()).toBe(1);
    await page.reload();
    await login();
    expect(await probes()).toBe(0);
    await expect(gps).toHaveCount(1);
    await gps.click();
    await expect(page.getByText('Chờ bạn cho phép vị trí trong trình duyệt…')).toBeVisible();
  } else if (scenario === 'granted' || voiceFirst) {
    await expect(page.getByText('Đang lấy tọa độ thiết bị…')).toBeVisible();
  } else {
    await expect(page.getByText('Chờ bạn cho phép vị trí trong trình duyệt…')).toBeVisible();
  }
  expect(await probes()).toBe(1);
  expect(creates).toBe(0);
  if (scenario === 'voice-auto') {
    await releasePosition();
    await expect(page.getByText('Đang tìm địa chỉ quanh vị trí…')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true })).toHaveCount(0);
    await expect(page.locator('.extracted-route').getByText('Chưa chọn điểm đón')).toBeVisible();
    releaseReverse();
    await expect(page.locator('.extracted-route').getByText(label)).toBeVisible();
    await expect(page.locator('.extracted-route').getByText('Chưa chọn điểm đến')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true })).toBeVisible();
    await expect(stage).toHaveAttribute('data-stage', 'call');
    expect({ creates, reverses, saves }).toEqual({ creates: 1, reverses: 1, saves: 1 });
    expect(await page.evaluate(() => (window as unknown as { testMicrophoneStarts: number }).testMicrophoneStarts)).toBe(0);
    return;
  }
  if (scenario === 'voice-fallback') {
    await releasePosition();
    await expect(page.getByText(/Đã lấy vị trí thiết bị/)).toBeVisible();
    await page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).click();
    await expect.poll(() => creates).toBe(1);
    await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true })).toBeVisible();
    expect(reverses + saves).toBe(0);
    await gps.click();
    await expect.poll(() => saves).toBe(1);
    expect(reverses).toBe(1);
    expect(await probes()).toBe(1);
    return;
  }
  if (scenario === 'manual') {
    await page.getByRole('button', { name: 'Nhập bằng tay', exact: true }).click();
    await expect(stage).toHaveAttribute('data-stage', 'planner');
    await releasePosition();
    await expect(page.getByRole('combobox', { name: 'Điểm đón', exact: true })).toHaveValue('');
    expect(reverses).toBe(0);
    await login();
    await expect(stage).toHaveAttribute('data-stage', 'call');
    expect(await probes()).toBe(0);
    return;
  }
  if (scenario === 'denied') {
    await page.evaluate(() => (window as unknown as { denyTestPosition: () => void }).denyTestPosition());
    await expect(page.getByText(/cài đặt của trang/)).toBeVisible();
    await gps.click();
    expect(await probes()).toBe(1);
    expect(creates + reverses + saves).toBe(0);
    await expect(stage).toHaveAttribute('data-stage', 'call');
    return;
  }
  await gps.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await releasePosition();
  if (scenario === 'policy') {
    await expect(page.locator('.extracted-route').getByText('Chưa chọn điểm đón')).toBeVisible();
    await expect(page.getByText(/Đã lấy vị trí thiết bị/)).toBeVisible();
    await expect(page.locator('.map-verified')).toHaveCount(0);
    expect(creates + reverses + saves).toBe(0);
    return;
  }
  if (scenario === 'late-edit') {
    await expect(page.getByText('Đang tìm địa chỉ quanh vị trí…')).toBeVisible();
    await page.getByRole('button', { name: 'Nhập bằng tay', exact: true }).click();
    await expect(stage).toHaveAttribute('data-stage', 'planner');
    const pickup = page.getByRole('combobox', { name: 'Điểm đón', exact: true });
    await pickup.fill('Tự nhập điểm đón');
    const late = page.waitForResponse((response) => response.url().endsWith('/location-candidates') && response.ok());
    releaseReverse();
    await late;
    await expect(page.getByRole('button', { name: 'Tìm điểm đón' })).toBeEnabled();
    await expect(pickup).toHaveValue('Tự nhập điểm đón');
    await expect(page).toHaveURL(/\/customer\/call$/);
    expect(saves).toBe(0);
    return;
  }
  if (scenario === 'late-reverse') {
    await expect(page.locator('.extracted-route').getByText('Chưa chọn điểm đón')).toBeVisible();
    await expect(page.getByText('Đang tìm địa chỉ quanh vị trí…')).toBeVisible();
    await expect(page.locator('.map-verified')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath('gps-draft-before-reverse.png'), fullPage: true, style: '.skip-link:not(:focus) { visibility: hidden; }' });
    await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).first().click();
    await expect(page).toHaveURL(/\/customer\/trips$/);
    await expect(stage).toHaveCount(0);
    const late = page.waitForResponse((response) => response.url().endsWith('/location-candidates') && response.ok());
    releaseReverse();
    await late;
    expect(saves).toBe(0);
    return;
  }
  await expect(page.locator('.extracted-route').getByText(label)).toBeVisible();
  await expect(stage).toHaveAttribute('data-stage', 'call');
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(page.locator('.planner-gps-options, .map-pickup-options, input[name=pickup]')).toHaveCount(0);
  await gps.click();
  expect(await probes()).toBe(1);
  expect({ creates, reverses, saves, unexpected }).toEqual({ creates: 1, reverses: 1, saves: 1, unexpected: 0 });
  expect(await page.evaluate(() => (window as unknown as { testMicrophoneStarts: number }).testMicrophoneStarts)).toBe(0);
  expect((state.route as Record<string, unknown>).dropoff).toEqual(originalRoute.dropoff);

  await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).first().click();
  await expect(page).toHaveURL(/\/customer\/trips$/);
  await page.goBack();
  await expect(page.locator('.extracted-route').getByText(label)).toBeVisible();
  await expect(stage).toHaveAttribute('data-stage', 'call');
  expect({ creates, reverses, saves }).toEqual({ creates: 1, reverses: 1, saves: 1 });
  expect(await probes()).toBe(1);
});
