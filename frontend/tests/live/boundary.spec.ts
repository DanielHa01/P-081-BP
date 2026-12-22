import { expect, test, type Locator } from '@playwright/test';
import { join } from 'node:path';
import { applyRouteDraft, storeAddressCandidates } from '../route-draft-fixture';
import { pickAddress } from '../address-choice';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

if (process.env.GSM_RECORD_CALL_MOTION === '1') test.use({ video: { mode: 'on', size: { width: 1440, height: 900 } } });

function fixture(name: string): { data: Record<string, unknown>; meta: Record<string, unknown> } {
  const entry = examples.fixtures.find((item) => item.name === name);
  if (!entry) throw new Error(`Missing fixture ${name}`);
  const result = structuredClone(entry.value) as { data: Record<string, unknown>; meta: Record<string, unknown> };
  if (name === '07_quote_response' || name === '09_confirmation_response') result.data.expires_at = new Date(Date.now() + 300_000).toISOString();
  return result;
}

async function textContrast(locator: Locator) {
  return locator.evaluate((node) => {
    const parse = (value: string) => {
      const channels = value.match(/[\d.]+/g)?.map(Number);
      if (!channels || channels.length < 3) throw new Error(`Unsupported color ${value}`);
      return [channels[0], channels[1], channels[2], channels[3] ?? 1];
    };
    const blend = (top: number[], bottom: number[]) =>
      [0, 1, 2].map((i) => top[i] * top[3] + bottom[i] * (1 - top[3])).concat(1);
    let backgrounds = [[255, 255, 255, 1]];
    const layers: { color: number[]; gradients: number[][][] }[] = [];
    for (let element: Element | null = node; element; element = element.parentElement) {
      const style = getComputedStyle(element);
      const color = parse(style.backgroundColor);
      const gradients = style.backgroundImage === 'none' ? [] :
        style.backgroundImage.split(/(?<=\)),\s*(?=(?:linear|radial)-gradient\()/).map((image) => {
          if (!/^(linear|radial)-gradient\(/.test(image)) throw new Error('Contrast on bitmap backgrounds requires separate measurement');
          const stops = [...image.matchAll(/rgba?\([^)]+\)/g)].map(([stop]) => parse(stop));
          if (stops.length < 2) throw new Error('Unsupported gradient color stops');
          return stops;
        });
      layers.push({ color, gradients });
      if (color[3] === 1 || gradients.some((stops) => stops.every((stop) => stop[3] === 1))) break;
    }
    // Sample each gradient segment and composite its worst possible overlaps.
    for (const { color, gradients } of layers.reverse()) {
      backgrounds = backgrounds.map((background) => blend(color, background));
      for (const stops of gradients.reverse()) {
        const samples = stops.slice(1).flatMap((end, i) => Array.from({ length: 11 }, (_, step) => {
          const start = stops[i];
          const t = step / 10;
          const alpha = start[3] * (1 - t) + end[3] * t;
          return [0, 1, 2].map((j) => alpha ? (start[j] * start[3] * (1 - t) + end[j] * end[3] * t) / alpha : 0).concat(alpha);
        }));
        backgrounds = backgrounds.flatMap((background) => samples.map((sample) => blend(sample, background)));
      }
    }
    const text = parse(getComputedStyle(node).color);
    const luminance = (rgb: number[]) => {
      const [r, g, b] = rgb.slice(0, 3).map((v) => { const x = v / 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
      return .2126 * r + .7152 * g + .0722 * b;
    };
    return Math.min(...backgrounds.map((background) => {
      const values = [luminance(background), luminance(blend(text, background))].sort((a, b) => a - b);
      return (values[1] + .05) / (values[0] + .05);
    }));
  });
}

test('live login uses the server role and a failed call never falls back to demo', async ({ page }) => {
  const calls: Array<{ path: string; method: string; authorization?: string }> = [];
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const meta = { api_version: '1.0', trace_id: '00000000-0000-4000-8000-000000000900', server_time: '2026-11-16T10:00:00Z' };
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname;
    calls.push({ path, method: request.method(), authorization: request.headers().authorization });
    if (path === '/api/v1/auth/login') {
      await route.fulfill({ status: 200, headers, json: { data: { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' } }, meta } });
      return;
    }
    await route.fulfill({ status: 503, headers, json: { error: { code: 'TOOL_UNAVAILABLE', message: 'unavailable', retryable: true, recovery_action: 'RETRY', details: {} }, meta } });
  });
  await page.goto('/dev/login');
  await expect(page.getByRole('button', { name: /Tôi là khách hàng/ })).toHaveCount(0);
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi' }).click();
  await expect(page.getByRole('button', { name: 'Kiểm tra yêu cầu' })).toBeVisible();
  await expect(page.getByText(/GSM-DEMO-/)).toHaveCount(0);
  expect(calls.find((call) => call.path === '/api/v1/auth/login')?.method).toBe('POST');
  expect(calls.find((call) => call.path === '/api/v1/calls')?.authorization).toBe('Bearer synthetic-token-for-test-only');
});

for (const theme of ['light', 'dark'] as const) {
for (const viewport of [{ name: 'mobile', width: 390, height: 844 }, { name: 'desktop', width: 1440, height: 900 }]) {
test.describe(`P4 ${theme} ${viewport.name}`, () => {
test.use({ viewport: { width: viewport.width, height: viewport.height } });
test.beforeEach(async ({ page }) => {
  await page.addInitScript((value) => localStorage.setItem('gsm08.theme', value), theme);
});
test('login failure remains accessible and does not create a session', async ({ page }) => {
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  await page.route('http://localhost:8000/**', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    return route.fulfill({ status: 401, headers, json: {
      error: { code: 'UNAUTHORIZED', message: 'Invalid credentials', retryable: false, recovery_action: 'LOGIN', details: [] },
      meta: fixture('03_call_snapshot').meta,
    } });
  });
  await page.goto('/dev/login');
  await expect(page.getByRole('button', { name: /Tôi là khách hàng/ })).toHaveCount(0);
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('invalid-password');
  const submit = page.getByRole('button', { name: 'Đăng nhập', exact: true });
  await submit.focus();
  await expect(submit).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alert')).toBeVisible();
  expect(await textContrast(page.getByRole('alert'))).toBeGreaterThanOrEqual(4.5);
  await expect(page).toHaveURL(/\/dev\/login$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
test('live customer flow sends contract requests to an HTTP harness', async ({ page }) => {
  let resolveDispatch = false;
  const requests: Array<{ path: string; method: string; body: Record<string, unknown> | null; key?: string }> = [];
  const mutations = () => requests.filter(({ method, path }) => method === 'POST' && !/\/(address-suggestions|route-preview)$/.test(path));
  const changeTheme = async (name: RegExp) => {
    const posts = mutations().length;
    await page.getByRole('button', { name }).click();
    await page.waitForTimeout(150);
    expect(mutations()).toHaveLength(posts);
  };
  const contrastInBothThemes = async (locator: Locator) => {
    for (const choice of [/Sáng/, /Tối/]) {
      await changeTheme(choice);
      expect(await textContrast(locator)).toBeGreaterThanOrEqual(4.5);
    }
  };
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const meta = fixture('03_call_snapshot').meta;
  const call = fixture('03_call_snapshot').data;
  const state = call.state_snapshot as Record<string, unknown>;
  const routeState = state.route as Record<string, unknown>;
  const pickupAddress = routeState.pickup;
  const dropoffAddress = routeState.dropoff;
  const callId = String(call.call_session_id);
  const pickupId = '00000000-0000-4000-8000-000000000011';
  const dropoffId = '00000000-0000-4000-8000-000000000012';
  const confirmation = fixture('09_confirmation_response').data;
  const secondOptionId = '00000000-0000-4000-8000-000000000022';
  confirmation.selected_option_id = secondOptionId;
  confirmation.summary_text = String(confirmation.summary_text).replace('Xe 4 chỗ', 'Xe 7 chỗ');
  let presentationAttempts = 0;
  let revision = 0;
  call.context_revision = revision;
  state.fallback = { manual_input_allowed: true, manual_input_policy: 'NONVOICE_PILOT', retry_count: 0 };
  state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
  state.candidate_sets = { pickup: null, dropoff: null };
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname;
    const body = request.postDataJSON() as Record<string, unknown> | null;
    requests.push({ path, method: request.method(), body, key: request.headers()['idempotency-key'] });
    let data: Record<string, unknown>;
    if (path === '/api/v1/auth/login') data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
      user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' } };
    else if (path === '/api/v1/calls' || path === `/api/v1/calls/${callId}`) data = call;
    else if (path.endsWith('/address-candidates')) {
      revision += 1;
      const isPickup = body?.slot === 'PICKUP';
      data = { call_session_id: callId, context_revision: revision, slot: body?.slot,
        candidate_set_id: isPickup ? '00000000-0000-4000-8000-000000000013' : '00000000-0000-4000-8000-000000000014',
        expires_at: '2026-11-16T10:05:00Z', candidates: [{ candidate_id: isPickup ? pickupId : dropoffId,
          address: isPickup ? pickupAddress : dropoffAddress, label: isPickup ? 'Điểm đón test' : 'Điểm đến test' }] };
      storeAddressCandidates(call, data);
    } else if (path.endsWith('/route-draft')) {
      data = applyRouteDraft(call, body); revision = Number(data.context_revision);
    } else if (path.endsWith('/address-suggestions')) data = { suggestions: [] };
    else if (path.endsWith('/route-confirmations')) {
      revision += 1; call.context_revision = revision;
      state.route = { pickup: pickupAddress, dropoff: dropoffAddress, confirmed: true, confirmed_context_revision: revision };
      data = call;
    } else if (path.endsWith('/quotes')) {
      data = { ...fixture('07_quote_response').data, context_revision: revision, expires_at: new Date(Date.now() + 300000).toISOString() };
      const first = (data.options as Array<Record<string, unknown>>)[0];
      data.options = [first, { ...first, option_id: secondOptionId, service_name: 'Xe 7 chỗ — demo', rank: 2 },
        { ...first, option_id: '00000000-0000-4000-8000-000000000023', service_name: 'Xe khác — demo', rank: 3 }];
    }
    else if (path.endsWith('/confirmation-requests')) data = { ...confirmation, context_revision: revision, expires_at: new Date(Date.now() + 300000).toISOString() };
    else if (path.endsWith('/presentations')) {
      presentationAttempts += 1;
      if (presentationAttempts === 1) { await route.fulfill({ status: 422, headers, json: { error: { code: 'VALIDATION_ERROR', message: 'presentation failed', retryable: false, recovery_action: 'RETRY', details: {} }, meta } }); return; }
      data = { event_id: '00000000-0000-4000-8000-000000000031', confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN', summary_hash: confirmation.summary_hash,
        completed: true, recorded_at: '2026-11-16T10:01:00Z' };
    }
    else if (path === '/api/v1/bookings' && request.method() === 'POST') data = fixture('13_booking_pending_202').data;
    else if (path.startsWith('/api/v1/bookings/')) data = fixture(resolveDispatch ? '14_booking_confirmed_200' : '13_booking_pending_202').data;
    else { await route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } }); return; }
    await route.fulfill({ status: path === '/api/v1/bookings' ? 202 : 200, headers, json: { data, meta } });
  });
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi' }).click();
  await expect(page.getByText('Thoại chưa sẵn sàng', { exact: true })).toBeVisible();
  await contrastInBothThemes(page.getByText('Thoại chưa sẵn sàng', { exact: true }));
  const manual = page.getByRole('button', { name: 'Nhập bằng tay', exact: true });
  await expect(manual).toBeVisible();
  if (await manual.getAttribute('aria-expanded') === 'false') await manual.click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await changeTheme(/Tối/);
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveValue('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /^Điểm đón test(?: |$)/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /^Điểm đến test(?: |$)/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeVisible();
  await changeTheme(/Sáng/);
  await expect(page.getByRole('radio', { name: /Xe .*chỗ/ })).toHaveCount(2);
  await page.getByRole('radio', { name: /Xe 7 chỗ/ }).check();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  expect(await textContrast(page.getByRole('alert'))).toBeGreaterThanOrEqual(4.5);
  await expect(page.getByRole('button', { name: 'Thử lại xác nhận thông tin' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeDisabled();
  expect(requests.filter((item) => item.path === '/api/v1/bookings' && item.method === 'POST')).toHaveLength(0);
  await page.getByRole('button', { name: 'Thử lại xác nhận thông tin' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await contrastInBothThemes(page.getByRole('button', { name: 'Xác nhận đặt xe' }));
  await changeTheme(/Tối/);
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await expect(page.getByRole('status').filter({ hasText: 'Đang tìm xe phù hợp' })).toBeVisible();
  await contrastInBothThemes(page.locator('.scan-sidebar p').first());
  await expect(page.getByText('Đặt xe thành công')).toHaveCount(0);
  await expect(page.getByText(/Radar hiển thị tiến trình tìm xe/)).toBeVisible();
  await changeTheme(/Sáng/);
  const refreshDispatch = page.getByRole('button', { name: 'Cập nhật trạng thái' });
  await expect(refreshDispatch).toBeVisible();
  await refreshDispatch.focus();
  await expect(refreshDispatch).toBeFocused();
  resolveDispatch = true;
  await page.keyboard.press('Enter');
  const snapshot = fixture('14_booking_confirmed_200').data;
  await expect(page.locator('.found-receipt .booking-code')).toHaveText(String(snapshot.booking_code).replace(/^GSM-DEMO-/, 'GSM-'), { timeout: 10_000 });
  await page.getByRole('button', { name: 'Xem thông tin chuyến', exact: true }).click();
  await expect(page.locator('.success-code-block .booking-code')).toBeVisible();
  await contrastInBothThemes(page.locator('.success-code-block .booking-code'));
  const result = page.locator('.success-control-panel');
  await expect(result).toContainText(String((snapshot.pickup as Record<string, unknown>).display_address));
  await expect(result).toContainText(String((snapshot.dropoff as Record<string, unknown>).display_address));
  await expect(result).toContainText(String(snapshot.service_name).replace(/ — demo$/i, ''));
  await expect(result).toContainText('Đã tìm thấy xe');
  const booking = requests.find((item) => item.path === '/api/v1/bookings' && item.method === 'POST');
  expect(requests.find((item) => item.path.endsWith('/confirmation-requests'))?.body?.selected_option_id).toBe(secondOptionId);
  expect(booking?.key).toBe(confirmation.confirmation_request_id);
  expect(booking?.body).toEqual({ confirmation_request_id: confirmation.confirmation_request_id, expected_context_revision: 5 });
  expect(requests.filter((item) => item.path === '/api/v1/bookings' && item.method === 'POST')).toHaveLength(1);
});

for (const outcome of ['END_CALL', 'RESUME_AGENT'] as const) {
test(`live operator claims and resolves only after server confirmation · ${outcome}`, async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: outcome === 'END_CALL' ? 'no-preference' : 'reduce' });
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const meta = fixture('03_call_snapshot').meta;
  const call = fixture('03_call_snapshot').data;
  const ticket = fixture('17_handoff').data;
  const ticketId = String(ticket.handoff_request_id);
  const requests: Array<{ path: string; key?: string }> = [];
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname;
    requests.push({ path, key: request.headers()['idempotency-key'] });
    let data: Record<string, unknown>;
    if (path === '/api/v1/auth/login') {
      const operator = String((request.postDataJSON() as Record<string, unknown>).email).startsWith('operator');
      data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: operator ? '00000000-0000-4000-8000-000000000002' : '00000000-0000-4000-8000-000000000001',
          display_name: 'Tài khoản test', role: operator ? 'OPERATOR' : 'CUSTOMER' } };
    } else if (path === '/api/v1/calls' || path === `/api/v1/calls/${String(call.call_session_id)}`) data = call;
    else if (path.endsWith('/handoffs') && request.method() === 'POST') data = ticket;
    else if (path === '/api/v1/operator/handoffs') data = { items: [ticket], next_cursor: null };
    else if (path.endsWith('/claim')) {
      ticket.status = 'CLAIMED'; ticket.operator_id = '00000000-0000-4000-8000-000000000002'; ticket.claimed_at = '2026-11-16T10:02:00Z'; call.status = 'HUMAN_ACTIVE'; data = ticket;
    } else if (path.endsWith('/resolve')) {
      ticket.status = 'RESOLVED'; ticket.resolved_at = '2026-11-16T10:03:00Z'; data = ticket;
    } else if (path === `/api/v1/handoffs/${ticketId}`) data = ticket;
    else if (path.endsWith('/events')) data = { events: [], next_after_seq: 0, has_more: false, resync_required: false };
    else { await route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } }); return; }
    await route.fulfill({ status: 200, headers, json: { data, meta } });
  });
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi' }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Đang chờ nhân viên hỗ trợ' }).getByText(/Microphone chưa hoạt động|Mic đang tạm dừng/)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true })).toHaveCount(0);
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('operator@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).click();
  await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Trạng thái: Đã tiếp nhận' })).toBeVisible();
  expect(await textContrast(page.getByRole('status').filter({ hasText: 'Trạng thái: Đã tiếp nhận' }))).toBeGreaterThanOrEqual(4.5);
  const endCall = page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true });
  await endCall.click();
  const dialog = page.getByRole('dialog', { name: 'Kết thúc cuộc gọi hỗ trợ?' });
  await expect(dialog.getByRole('button', { name: 'Hủy' })).toBeFocused();
  await dialog.evaluate(el => Promise.all(el.getAnimations({ subtree: true }).map(animation => animation.finished)));
  await dialog.screenshot({ path: info.outputPath('end-dialog.png') });
  if (process.env.GSM_RECORD_CALL_MOTION === '1') await page.waitForTimeout(800);
  await page.keyboard.press('Escape');
  await expect(endCall).toBeFocused();
  expect(requests.filter(item => item.path.endsWith('/resolve'))).toHaveLength(0);
  if (outcome === 'END_CALL') {
    await endCall.press('Enter');
    await dialog.getByRole('button', { name: 'Xác nhận kết thúc' }).click();
  } else {
    await page.getByRole('button', { name: 'Trả về AI' }).click();
  }
  const message = outcome === 'END_CALL' ? 'Đã kết thúc cuộc gọi hỗ trợ' : 'Đã chuyển cuộc gọi về trợ lý AI';
  const resolved = page.getByRole('status').getByText(message, { exact: true });
  await expect(resolved).toBeVisible();
  await expect(page).toHaveURL(/\/operator\/queue$/);
  expect(await textContrast(resolved)).toBeGreaterThanOrEqual(4.5);
  await page.locator('.Toastify__toast').filter({ hasText: message }).screenshot({ path: info.outputPath('resolved-toast.png') });
  if (process.env.GSM_RECORD_CALL_MOTION === '1') await expect(resolved).toHaveCount(0, { timeout: 6500 });
  expect(requests.filter(item => item.path.endsWith('/resolve'))).toHaveLength(1);
  expect(requests.find((item) => item.path.endsWith('/claim'))?.key).toBeTruthy();
  expect(requests.find((item) => item.path.endsWith('/resolve'))?.key).toBeTruthy();
});
}
});
}
}

test('operator drops inaccessible booking data and waits for the next handoff poll', async ({ page }) => {
  const clockStart = new Date();
  await page.clock.install({ time: clockStart });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const { data: ticket, meta } = fixture('17_handoff');
  const { data: call } = fixture('03_call_snapshot');
  const { data: booking } = fixture('14_booking_confirmed_200');
  const operatorId = '00000000-0000-4000-8000-000000000002';
  Object.assign(ticket, { call_session_id: call.call_session_id, status: 'WAITING', operator_id: null, claimed_at: null });
  Object.assign(booking, { call_session_id: call.call_session_id });
  call.status = 'HUMAN_ACTIVE';
  Object.assign(call.state_snapshot as Record<string, unknown>, {
    current_booking_id: booking.booking_id, current_quote_id: null, current_confirmation_request_id: null,
  });
  let bookingStatus = 200;
  const bookingReads: number[] = [];
  let ticketReads = 0;
  await page.route('http://localhost:8000/**', async route => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname;
    let data: Record<string, unknown>;
    if (path === '/api/v1/auth/login') {
      data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: operatorId, display_name: 'Tài khoản test', role: 'OPERATOR' } };
    } else if (path === '/api/v1/operator/handoffs') data = { items: ticket.status === 'WAITING' ? [ticket] : [], next_cursor: null };
    else if (path.endsWith('/claim')) {
      Object.assign(ticket, { status: 'CLAIMED', operator_id: operatorId, claimed_at: new Date().toISOString() });
      data = ticket;
    } else if (path === `/api/v1/handoffs/${String(ticket.handoff_request_id)}`) {
      ticketReads += 1;
      data = ticket;
    } else if (path === `/api/v1/calls/${String(call.call_session_id)}`) data = call;
    else if (path === `/api/v1/bookings/${String(booking.booking_id)}`) {
      const status = bookingStatus;
      bookingReads.push(status);
      if (status !== 200) {
        await route.fulfill({ status, headers, json: { error: { code: status === 403 ? 'FORBIDDEN' : 'NOT_FOUND' }, meta } });
        return;
      }
      data = booking;
    } else {
      await route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
      return;
    }
    await route.fulfill({ headers, json: { data, meta } });
  });

  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('operator@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).click();
  const receipt = page.getByText(String(booking.booking_code).replace(/^GSM-DEMO-/, 'GSM-'), { exact: true });
  const denied = page.getByText('Bạn không còn được phân công ca này.', { exact: true });
  await expect(receipt).toBeVisible();
  await page.clock.pauseAt(new Date(clockStart.getTime() + 60_000));
  await expect(receipt).toBeVisible();

  bookingStatus = 403;
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(denied).toBeVisible();
  await expect(receipt).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi' })).toHaveCount(0);
  const readsWhileDenied = ticketReads;
  // No clock advance means the scheduled poll cannot run while the UI settles.
  await new Promise(resolve => setTimeout(resolve, 400));
  expect(ticketReads).toBe(readsWhileDenied);
  expect(bookingReads.filter(status => status === 403)).toHaveLength(1);

  bookingStatus = 404;
  await page.clock.runFor(2500);
  await expect.poll(() => bookingReads.filter(status => status === 404)).toHaveLength(1);
  await expect(denied).toBeVisible();
  await expect(receipt).toHaveCount(0);

  bookingStatus = 200;
  await page.clock.runFor(2500);
  await expect(receipt).toBeVisible();
  await expect(denied).toHaveCount(0);
  expect(ticketReads - readsWhileDenied).toBe(2);
});

for (const outcome of ['quote conflict', 'NO_VEHICLE', 'FAILED'] as const) {
  test(`desktop no-vehicle recovery · ${outcome}`, async ({ page }, info) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    const { data: call, meta } = fixture('03_call_snapshot');
    const callId = String(call.call_session_id);
    const state = call.state_snapshot as Record<string, unknown>;
    const { pickup, dropoff } = state.route as Record<string, unknown>;
    call.context_revision = 0;
    state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
    state.candidate_sets = { pickup: null, dropoff: null };
    state.fallback = { manual_input_allowed: true, manual_input_policy: 'NONVOICE_PILOT', retry_count: 0 };
    const expiresAt = new Date(Date.now() + 300_000).toISOString();
    const confirmation = { ...fixture('09_confirmation_response').data, expires_at: expiresAt };
    const snapshot: Record<string, unknown> = { ...fixture('15_booking_no_vehicle').data, status: outcome };
    let resolveDispatch = false;
    let bookingPosts = 0;
    let endPosts = 0;
    let quoteConflicts = 0;
    let routeConfirmations = 0;
    await page.route('http://localhost:8000/**', async (route) => {
      const request = route.request();
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const path = new URL(request.url()).pathname;
      const body = request.postDataJSON() as Record<string, unknown> | null;
      let data: Record<string, unknown>;
      let status = 200;
      if (path === '/api/v1/auth/login') data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' } };
      else if (path === '/api/v1/calls' || path === `/api/v1/calls/${callId}`) data = call;
      else if (path === `/api/v1/calls/${callId}/end`) {
        endPosts += 1;
        expect(request.headers()['idempotency-key']).toBeTruthy();
        data = { ...call, status: 'ENDED' };
      } else if (path.endsWith('/address-candidates')) {
        const isPickup = body?.slot === 'PICKUP';
        data = { call_session_id: callId, context_revision: Number(call.context_revision) + 1, slot: body?.slot,
          candidate_set_id: '00000000-0000-4000-8000-000000000013', expires_at: expiresAt,
          candidates: [{ candidate_id: `00000000-0000-4000-8000-00000000001${isPickup ? '1' : '2'}`,
            address: isPickup ? pickup : dropoff, label: isPickup ? 'Điểm đón test' : 'Điểm đến test' }] };
        storeAddressCandidates(call, data);
      } else if (path.endsWith('/route-draft')) data = applyRouteDraft(call, body);
      else if (path.endsWith('/address-suggestions')) data = { suggestions: [] };
      else if (path.endsWith('/route-confirmations')) {
        routeConfirmations += 1;
        call.context_revision = Number(call.context_revision) + 1;
        state.route = { pickup, dropoff, confirmed: true, confirmed_context_revision: call.context_revision };
        data = call;
      } else if (path.endsWith('/quotes') || path.startsWith('/api/v1/quotes/')) {
        if (outcome === 'quote conflict' && path.endsWith('/quotes') && ++quoteConflicts <= 2) {
          return route.fulfill({ status: 409, headers, json: fixture('error_NO_VEHICLE') });
        }
        data = { ...fixture('07_quote_response').data, context_revision: call.context_revision, expires_at: expiresAt };
      } else if (path.endsWith('/confirmation-requests')) data = { ...confirmation, context_revision: call.context_revision };
      else if (path.endsWith('/presentations')) data = { event_id: '00000000-0000-4000-8000-000000000031',
        confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN', summary_hash: confirmation.summary_hash,
        completed: true, recorded_at: new Date().toISOString() };
      else if (path === '/api/v1/bookings' && request.method() === 'POST') {
        bookingPosts += 1;
        data = fixture('13_booking_pending_202').data;
        status = 202;
      } else if (path === `/api/v1/bookings/${snapshot.booking_id}`) data = resolveDispatch ? snapshot : fixture('13_booking_pending_202').data;
      else return route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
      return route.fulfill({ status, headers, json: { data, meta } });
    });
    await page.goto('/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await page.getByRole('button', { name: 'Nhập bằng tay', exact: true }).click();
    for (const [label, search] of [['Điểm đón', 'Điểm A'], ['Điểm đến', 'Điểm B']] as const) {
      await page.getByLabel(label, { exact: true }).fill(search);
      await page.getByRole('button', { name: `Tìm ${label.toLowerCase()}` }).click();
      await pickAddress(page, label, new RegExp(`^${label} test(?: |$)`));
    }
    const addressToast = page.getByText('Đã cập nhật điểm đến', { exact: true });
    await expect(addressToast).toBeVisible();
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).press('Enter');
    if (outcome === 'quote conflict') {
      const dialog = page.getByRole('dialog', { name: 'Không tìm được xe', exact: true });
      await expect(dialog).toBeVisible();
      await expect(dialog).toContainText('Hiện chưa có xe phù hợp với hành trình này.');
      const edit = dialog.getByRole('button', { name: 'Sửa hành trình', exact: true });
      await expect(edit).toBeFocused();
      await expect(dialog).toHaveCSS('padding-top', '24px');
      await expect(dialog).toHaveCSS('border-top-left-radius', '16px');
      await expect(edit).toHaveCSS('min-height', '44px');
      await expect(dialog.getByRole('button', { name: 'Tìm xe lại' })).toHaveCSS('font-weight', '700');
      expect(await textContrast(dialog.getByRole('status'))).toBeGreaterThanOrEqual(4.5);
      const popupReview = process.env.GSM_POPUP_REVIEW_DIR;
      if (popupReview) {
        await expect(addressToast).toBeHidden({ timeout: 7000 });
        await page.screenshot({ path: join(popupReview, 'popup-after-light.png'), animations: 'disabled' });
      }
      await page.keyboard.press('Escape');
      await expect(dialog).toHaveCount(0);
      const confirm = page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' });
      await expect(confirm).toBeFocused();
      await expect(page.locator('[data-frame="C3"]')).toBeVisible();
      await page.getByRole('button', { name: 'Tối', exact: true }).click();
      await confirm.press('Enter');
      await expect(dialog).toBeVisible();
      await expect(edit).toHaveCSS('min-height', '44px');
      expect(await textContrast(dialog.getByRole('status'))).toBeGreaterThanOrEqual(4.5);
      if (popupReview) await page.screenshot({ path: join(popupReview, 'popup-after-dark.png'), animations: 'disabled' });
      await dialog.getByRole('button', { name: 'Tìm xe lại', exact: true }).press('Enter');
      await expect(dialog).toHaveCount(0);
      await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeVisible();
      expect(routeConfirmations).toBe(1);
      expect(quoteConflicts).toBe(3);
      expect(bookingPosts).toBe(0);
      expect(endPosts).toBe(0);
      return;
    }
    await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
    await page.getByRole('button', { name: /^Tiếp tục/ }).click();
    const book = page.getByRole('button', { name: 'Xác nhận đặt xe' });
    await expect(book).toBeEnabled();
    await book.press('Enter');
    const refresh = page.getByRole('button', { name: 'Cập nhật trạng thái' });
    await expect(refresh).toBeVisible();
    resolveDispatch = true;
    await refresh.press('Enter');
    const result = page.getByRole('status').filter({ has: page.getByRole('heading', { name: 'Chưa tìm được xe' }) });
    await expect(result).toBeVisible();
    const heading = result.getByRole('heading');
    await expect(heading).toBeFocused();
    await expect(result).toContainText('Vui lòng quay lại để bắt đầu yêu cầu mới.');
    await expect(result).toContainText(outcome === 'FAILED' ? 'Trạng thái: Không thành công' : 'Trạng thái: Không có xe');
    await expect(result).toContainText(String((snapshot.pickup as Record<string, unknown>).display_address));
    await expect(result).toContainText(String((snapshot.dropoff as Record<string, unknown>).display_address));
    await expect(result).toContainText('Giá: 80.000 đ');
    const restart = page.getByRole('button', { name: 'Bắt đầu yêu cầu mới' });
    const artwork = page.locator('.booking-stage > .urban-map-art');
    await expect(addressToast).toBeHidden({ timeout: 7000 });
    for (const [theme, label] of [['light', 'Sáng'], ['dark', 'Tối']] as const) {
      await page.getByRole('button', { name: label, exact: true }).click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      await expect(restart).toBeInViewport();
      expect(await textContrast(heading)).toBeGreaterThanOrEqual(4.5);
      await expect(artwork).toBeVisible();
      await expect(artwork).toHaveAttribute('aria-hidden', 'true');
      await expect(artwork).toHaveCSS('pointer-events', 'none');
      await expect(page.locator('.urban-map-art:visible')).toHaveCount(1);
      await page.screenshot({ path: info.outputPath(`${theme}.png`), animations: 'disabled' });
    }
    await heading.focus();
    await page.keyboard.press('Tab');
    await expect(restart).toBeFocused();
    await page.keyboard.press('Enter');
    const start = page.getByRole('button', { name: 'Bắt đầu cuộc gọi' });
    await expect(start).toBeFocused();
    await expect(result).toHaveCount(0);
    await expect(page).toHaveURL(/\/customer\/call$/);
    expect(endPosts).toBe(1);
    expect(bookingPosts).toBe(1);
  });
}

test('a booking interrupted by authentication expiry can be reconciled after login', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const meta = fixture('03_call_snapshot').meta;
  const call = fixture('03_call_snapshot').data;
  const state = call.state_snapshot as Record<string, unknown>;
  const originalRoute = state.route as Record<string, unknown>;
  const pickup = originalRoute.pickup; const dropoff = originalRoute.dropoff;
  const callId = String(call.call_session_id);
  const confirmation = fixture('09_confirmation_response').data;
  const booking = fixture('14_booking_confirmed_200').data;
  const pickupId = '00000000-0000-4000-8000-000000000011'; const dropoffId = '00000000-0000-4000-8000-000000000012';
  const ownerId = '00000000-0000-4000-8000-000000000001';
  let revision = 0; let bookingPosts = 0;
  let operationReads = 0; let otherAccountReads = 0;
  let verifiedUser: Record<string, unknown>;
  call.context_revision = 0; state.fallback = { manual_input_allowed: true, retry_count: 0 };
  state.route = { pickup: null, dropoff: null, confirmed: false, confirmed_context_revision: null };
  state.candidate_sets = { pickup: null, dropoff: null };
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname; const body = request.postDataJSON() as Record<string, unknown> | null;
    let data: Record<string, unknown>;
    if (path === '/api/v1/auth/otp/request') data = {
      challenge_id: body?.email === 'other@example.test' ? pickupId : dropoffId,
      expires_at: new Date(Date.now() + 300_000).toISOString(), resend_after_s: 60,
    };
    else if (path === '/api/v1/auth/otp/verify') {
      verifiedUser = { user_id: body?.challenge_id === pickupId ? '00000000-0000-4000-8000-000000000003' : ownerId,
        display_name: 'Khách test', role: 'CUSTOMER' };
      data = { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900, user: verifiedUser };
    } else if (path === '/api/v1/auth/me') data = verifiedUser;
    else if (path === '/api/v1/calls' || path === `/api/v1/calls/${callId}`) data = call;
    else if (path.endsWith('/address-candidates')) {
      revision += 1; const isPickup = body?.slot === 'PICKUP';
      data = { call_session_id: callId, context_revision: revision, slot: body?.slot,
        candidate_set_id: '00000000-0000-4000-8000-000000000013', expires_at: '2026-11-16T10:05:00Z',
        candidates: [{ candidate_id: isPickup ? pickupId : dropoffId, address: isPickup ? pickup : dropoff, label: isPickup ? 'Điểm đón test' : 'Điểm đến test' }] };
      storeAddressCandidates(call, data);
    } else if (path.endsWith('/route-draft')) {
      data = applyRouteDraft(call, body); revision = Number(data.context_revision);
    } else if (path.endsWith('/address-suggestions')) data = { suggestions: [] };
    else if (path.endsWith('/route-confirmations')) {
      revision += 1; call.context_revision = revision;
      state.route = { pickup, dropoff, confirmed: true, confirmed_context_revision: revision }; data = call;
    } else if (path.endsWith('/quotes')) data = { ...fixture('07_quote_response').data, context_revision: revision, expires_at: new Date(Date.now() + 300000).toISOString() };
    else if (path.endsWith('/confirmation-requests')) data = { ...confirmation, context_revision: revision, expires_at: new Date(Date.now() + 300000).toISOString() };
    else if (path.endsWith('/presentations')) data = { event_id: '00000000-0000-4000-8000-000000000031',
      confirmation_request_id: confirmation.confirmation_request_id, channel: 'SCREEN', summary_hash: confirmation.summary_hash,
      completed: true, recorded_at: '2026-11-16T10:01:00Z' };
    else if (path === '/api/v1/bookings' && request.method() === 'POST') {
      bookingPosts += 1;
      await route.fulfill({ status: 401, headers, json: { error: { code: 'UNAUTHENTICATED' }, meta } }); return;
    } else if (path.startsWith('/api/v1/operations/')) {
      if (verifiedUser?.user_id !== ownerId) {
        otherAccountReads += 1;
        return route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
      }
      operationReads += 1;
      data = { kind: 'OPERATION', idempotency_key: confirmation.confirmation_request_id,
        operation: 'CREATE_BOOKING', status: 'SUCCEEDED', resource_type: 'BOOKING', resource_id: booking.booking_id,
        resource_url: null, original_http_status: 202, retry_after_s: 0 };
    }
    else if (path.startsWith('/api/v1/bookings/')) data = booking;
    else { await route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } }); return; }
    await route.fulfill({ status: 200, headers, json: { data, meta } });
  });
  async function login(email = 'owner@example.test') {
    await expect(page.getByRole('radio', { name: 'SMS', exact: true })).toHaveCount(0);
    await page.getByLabel('Địa chỉ email', { exact: true }).fill(email);
    await page.getByRole('button', { name: 'Nhận mã OTP' }).click();
    const code = page.getByLabel('Mã xác minh gồm 6 chữ số');
    await expect(code).toBeFocused();
    await code.fill('000123');
    await page.getByRole('button', { name: 'Xác minh và đăng nhập' }).click();
  }
  await page.route('**/ready', (route) => route.fulfill({
    headers: { 'Access-Control-Allow-Origin': '*' }, json: { capabilities: { phone_auth_mode: 'EMULATOR' } },
  }));
  await page.goto('/login');
  await login();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click(); await pickAddress(page, 'Điểm đón', /^Điểm đón test(?: |$)/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click(); await pickAddress(page, 'Điểm đến', /^Điểm đến test(?: |$)/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check(); await page.getByRole('button', { name: 'Tiếp tục' }).click(); await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
  await expect(page).toHaveURL(/\/login$/);
  await login('other@example.test');
  await expect(page.getByRole('button', { name: 'Kiểm tra kết quả' })).toHaveCount(0);
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await login();
  await expect(page.locator('.found-receipt .booking-code')).toHaveText(String(booking.booking_code).replace(/^GSM-DEMO-/, 'GSM-'), { timeout: 10000 });
  expect(operationReads).toBe(1);
  expect(otherAccountReads).toBe(0);
  expect(bookingPosts).toBe(1);
});

for (const theme of ['light', 'dark'] as const) {
for (const viewport of [{ name: 'mobile', width: 390, height: 844 }, { name: 'desktop', width: 1440, height: 900 }]) {
test(`claim conflict ${theme} ${viewport.name} never opens an unassigned workspace`, async ({ page }) => {
  await page.setViewportSize({ width: viewport.width, height: viewport.height });
  await page.addInitScript((value) => localStorage.setItem('gsm08.theme', value), theme);
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const { data: ticket, meta } = fixture('17_handoff');
  let claimedByOther = false; let resolveRequests = 0;
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/auth/login') {
      await route.fulfill({ status: 200, headers, json: { data: { access_token: 'synthetic-token-for-test-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000002', display_name: 'Operator test', role: 'OPERATOR' } }, meta } });
    } else if (path === '/api/v1/operator/handoffs') {
      await route.fulfill({ status: 200, headers, json: { data: { items: claimedByOther ? [] : [ticket], next_cursor: null }, meta } });
    } else if (path.endsWith('/claim')) {
      claimedByOther = true;
      await route.fulfill({ status: 409, headers, json: { error: { code: 'HANDOFF_ALREADY_CLAIMED' }, meta } });
    } else {
      if (path.endsWith('/resolve')) resolveRequests += 1;
      await route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
    }
  });
  await page.goto('/dev/login');
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('operator@example.test'); await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).click();
  await expect(page.getByRole('alert')).toContainText('được người khác nhận');
  expect(await textContrast(page.getByRole('alert'))).toBeGreaterThanOrEqual(4.5);
  await expect(page).toHaveURL(/\/operator\/queue$/);
  await expect(page.getByRole('button', { name: 'Trả về AI' })).toHaveCount(0);
  expect(resolveRequests).toBe(0);
});
}
}


test('history keeps detail, focus and ownership aligned when requests finish out of order', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
  const meta = fixture('14_booking_confirmed_200').meta;
  const first = fixture('14_booking_confirmed_200').data;
  const secondId = '00000000-0000-4000-8000-000000000099';
  const longAddress = 'Số 12, Ngõ 30, Đường thử nghiệm, Phường mẫu, Hà Nội';
  const second = { ...first, booking_id: secondId, booking_code: 'GSM-DEMO-QA-SECOND',
    pickup: { ...first.pickup as Record<string, unknown>, display_address: longAddress } };
  const foreignId = '00000000-0000-4000-8000-000000000098';
  const user = { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách QA', role: 'CUSTOMER' };
  let releaseFirst!: () => void;
  const delayed = new Promise<void>(resolve => { releaseFirst = resolve; });
  let reads = 0;
  let mutations = 0;
  let createCalls = 0;
  let rebooks = 0;
  let releaseCreate!: () => void;
  const creating = new Promise<void>(resolve => { releaseCreate = resolve; });
  const call = fixture('03_call_snapshot').data;
  await page.route('http://localhost:8000/**', async route => {
    const req = route.request();
    const { pathname: path } = new URL(req.url());
    if (req.method() === 'OPTIONS') { await route.fulfill({ status: 204, headers }); return; }
    if (path === '/api/v1/auth/login') {
      await route.fulfill({ headers, json: { data: { access_token: 'synthetic-test-token', token_type: 'Bearer', expires_in: 900, user }, meta } });
      return;
    }
    if (path === '/api/v1/auth/me') {
      await route.fulfill({ headers, json: { data: user, meta } });
      return;
    }
    if (req.method() !== 'GET') mutations++;
    if (path === '/api/v1/calls' && req.method() === 'POST') {
      createCalls++;
      await creating;
      await route.fulfill({ status: 201, headers, json: { data: call, meta } });
    } else if (path.endsWith('/rebook')) {
      rebooks++;
      await route.fulfill({ headers, json: { data: call, meta } });
    } else if (path === '/api/v1/calls/' + call.call_session_id) {
      await route.fulfill({ headers, json: { data: call, meta } });
    } else if (path === '/api/v1/bookings' && req.method() === 'GET') {
      await route.fulfill({ headers, json: { data: { items: [first, second], next_cursor: null, has_more: false }, meta } });
    } else if (path === '/api/v1/bookings/' + first.booking_id) {
      if (new URL(page.url()).searchParams.get('bookingId') === first.booking_id && ++reads === 1) await delayed;
      await route.fulfill({ headers, json: { data: first, meta } });
    } else if (path === '/api/v1/bookings/' + secondId) {
      await route.fulfill({ headers, json: { data: second, meta } });
    } else {
      await route.fulfill({ status: 403, headers, json: {
        error: { code: 'FORBIDDEN', message: 'Forbidden', retryable: false, recovery_action: 'RETURN_TO_CALL', details: {} }, meta,
      } });
    }
  });
  async function signIn() {
    await page.goto('/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await expect(page).toHaveURL(/customer[/]call$/);
  }
  await signIn();
  await page.getByRole('link', { name: 'Chuyến của tôi' }).click();
  const firstTrip = page.getByRole('button', { name: 'Xem chi tiết ' + String(first.booking_code).replace(/^GSM-DEMO-/, 'GSM-') });
  const secondTrip = page.getByRole('button', { name: 'Xem chi tiết ' + String(second.booking_code).replace(/^GSM-DEMO-/, 'GSM-') });
  await expect(page.getByRole('heading', { name: String(first.booking_code).replace(/^GSM-DEMO-/, 'GSM-') })).toBeVisible();
  await firstTrip.press('Enter');
  await expect.poll(() => reads).toBe(1);
  await secondTrip.press('Enter');
  const late = page.waitForResponse(r => new URL(r.url()).pathname === '/api/v1/bookings/' + first.booking_id);
  releaseFirst();
  await late;
  await expect(page.getByRole('heading', { name: String(second.booking_code).replace(/^GSM-DEMO-/, 'GSM-') })).toBeFocused();
  await expect(secondTrip).toHaveAttribute('aria-pressed', 'true');
  const longText = page.locator('.trip-timeline-stops').getByText(longAddress, { exact: true });
  await expect(longText).toBeVisible();
  expect(await longText.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  await expect(page.getByRole('button', { name: 'Đặt lại hành trình' })).toBeInViewport();
  await page.goBack();
  await expect(page.getByRole('heading', { name: String(first.booking_code).replace(/^GSM-DEMO-/, 'GSM-') })).toBeFocused();
  await page.goBack();
  await expect(firstTrip).toBeFocused();
  await page.reload();
  await expect(page).toHaveURL(/[/]login$/);
  await page.goto('/customer/trips?bookingId=' + foreignId);
  await expect(page).toHaveURL(/[/]login$/);
  await signIn();
  await page.evaluate((id) => {
    // Use in-app history so the authenticated test session remains in memory.
    window.history.pushState(null, '', '/customer/trips?bookingId=' + id);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, foreignId);
  await expect(page.getByRole('alert')).toContainText('không có quyền xem');
  await expect(page.getByRole('button', { name: 'Đặt lại hành trình' })).toHaveCount(0);
  expect(mutations).toBe(0);

  await page.getByRole('link', { name: 'Chuyến của tôi' }).click();
  await firstTrip.press('Enter');
  await expect(page).toHaveURL(url => url.searchParams.get('bookingId') === first.booking_id);
  await expect(page.getByRole('heading', { name: String(first.booking_code).replace(/^GSM-DEMO-/, 'GSM-') })).toBeFocused();
  const rebook = page.locator('[data-frame="C9"]').getByRole('button', { name: 'Đặt lại hành trình' });
  await expect(rebook).toBeEnabled();
  await rebook.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await expect.poll(() => createCalls).toBe(1);
  await expect(firstTrip).toBeDisabled();
  await expect(rebook).toBeDisabled();
  await page.evaluate(() => window.history.back());
  await expect(page.getByRole('button', { name: 'Ở lại trang' })).toBeVisible();
  await expect(page).toHaveURL(/bookingId=/);
  await page.getByRole('button', { name: 'Ở lại trang' }).click();
  releaseCreate();
  await expect(page).toHaveURL(/customer[/]call$/);
  expect(createCalls).toBe(1);
  expect(rebooks).toBe(1);
});
