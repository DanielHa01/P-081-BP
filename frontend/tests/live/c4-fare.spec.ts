import { expect, test, type Locator, type Page } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

type Json = Record<string, unknown>;
const fixture = (name: string) => structuredClone(examples.fixtures.find((entry) => entry.name === name)!.value) as { data: Json; meta: Json };
const c4 = { width: 1440, height: 900 };
const basicName = 'Xe điện 4 chỗ';
const longName = 'Xe điện 7 chỗ cho gia đình và hành lý cỡ lớn';
const user = { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' };
test.use({ viewport: c4, video: { mode: process.env.GSM_C4_RECORD === '1' ? 'on' : 'off', size: c4 } });

async function expectCenteredSelection(radio: Locator) {
  const circle = radio.locator('..').locator('.fare-selection-ring');
  await expect(circle).toHaveCSS('transform', 'none');
  await expect(circle).toHaveCSS('width', '26px');
  await expect(circle).toHaveCSS('height', '26px');
  await expect(circle).toHaveCSS('border-top-width', '2px');
  await expect(circle).toHaveCSS('border-top-color', /rgb\((98, 140, 136|86, 135, 128)\)/);
  const offset = await circle.evaluate(node => {
    const ring = node.getBoundingClientRect();
    const check = node.querySelector('svg')!.getBoundingClientRect();
    return Math.max(Math.abs(ring.x + ring.width / 2 - (check.x + check.width / 2)),
      Math.abs(ring.y + ring.height / 2 - (check.y + check.height / 2)));
  });
  expect(offset).toBeLessThan(0.5);
}

async function openQuote(page: Page, scenario: 'ready' | 'expired' | 'one' | 'unavailable' | 'tie' = 'ready', refreshCategory?: 'CAR' | 'MOTORBIKE') {
  const { data: call, meta } = fixture('03_call_snapshot');
  const { data: quote } = fixture('07_quote_response');
  const state = call.state_snapshot as Json;
  const first = (quote.options as Json[])[0];
  const secondId = '00000000-0000-4000-8000-000000000022';
  const freshId = '00000000-0000-4000-8000-000000000028';
  const basic = { ...first, vehicle_category: 'CAR', service_name: basicName, fare_vnd: 98000, eta_s: 240, vehicle_ready: scenario !== 'unavailable',
    route: { provider: 'VIETMAP', travel_mode: 'DRIVE', distance_m: 5000, duration_s: 720 } };
  const premium = { ...basic, option_id: secondId, rank: 2, service_name: longName,
    fare_vnd: scenario === 'tie' ? 98000 : scenario === 'ready' ? 281696 : 128000, eta_s: 300, vehicle_ready: true };
  const options = scenario === 'one' ? [basic] : scenario === 'unavailable' ? [basic, premium, {
    ...premium, option_id: '00000000-0000-4000-8000-000000000023', rank: 3, service_name: 'Xe điện 7 chỗ cao cấp', fare_vnd: 149000,
  }] : [basic, premium];
  const motorbikeId = '00000000-0000-4000-8000-000000000024';
  if (scenario === 'ready') options.push({ ...basic, option_id: motorbikeId,
    rank: 3, vehicle_category: 'MOTORBIKE', service_name: 'Xe máy điện', route: { ...basic.route, travel_mode: 'TWO_WHEELER' } });
  Object.assign(quote, { call_session_id: call.call_session_id, context_revision: call.context_revision, options,
    expires_at: new Date(Date.now() + (scenario === 'expired' ? -1000 : 300_000)).toISOString() });
  state.current_quote_id = quote.quote_id;
  state.fallback = { manual_input_allowed: true, manual_input_policy: 'NONVOICE_PILOT', retry_count: 0 };
  const quotePosts: Array<{ body: Json; key?: string }> = [];
  const confirmations: Json[] = [];
  let bookings = 0;
  let endedCalls = 0;
  let createdCalls = 0;
  await page.addInitScript(({ userId, callId }) => sessionStorage.setItem(`gsm08:pickup-call:${userId}`, callId),
    { userId: user.user_id, callId: String(call.call_session_id) });
  await page.route('http://localhost:8000/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const headers = { 'Access-Control-Allow-Origin': new URL(page.url()).origin,
      'Access-Control-Expose-Headers': 'X-GSM-Request-Time', 'X-GSM-Request-Time': new Date().toISOString(),
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { data, meta } });
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (path === '/ready') return route.fulfill({ headers, json: { status: 'ready', capabilities: { ai_voice_available: false } } });
    if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-c4-token-for-tests', token_type: 'Bearer', expires_in: 900, user });
    if (path.endsWith('/auth/me')) return send(user);
    if (path.endsWith(`/calls/${call.call_session_id}/end`)) {
      endedCalls += 1;
      if (request.postDataJSON().draft_only) state.current_quote_id = null;
      call.status = 'ENDED';
      return send({ ...call, status: 'ENDED', ended_at: new Date().toISOString() });
    }
    if (path.endsWith('/calls') && request.method() === 'POST') createdCalls += 1;
    if (path.endsWith(`/calls/${call.call_session_id}`)) return send(call);
    if (path.endsWith(`/quotes/${quote.quote_id}`)) return send(quote);
    const fresh: Json = { ...quote, quote_id: freshId, expires_at: new Date(Date.now() + 300_000).toISOString(),
      options: refreshCategory ? options.filter(option => option.vehicle_category === refreshCategory) : options,
    };
    if (refreshCategory) fresh.availability = (['CAR', 'MOTORBIKE'] as const).map(vehicle_category => ({
      vehicle_category, status: vehicle_category === refreshCategory ? 'READY' : 'NO_VEHICLE',
    }));
    if (path.endsWith(`/quotes/${freshId}`)) return send(fresh);
    if (path.endsWith('/quotes') && request.method() === 'POST') {
      quotePosts.push({ body: request.postDataJSON() as Json, key: request.headers()['idempotency-key'] });
      state.current_quote_id = freshId;
      return send(fresh, 201);
    }
    if (path.endsWith('/confirmation-requests')) {
      const body = request.postDataJSON() as Json;
      confirmations.push(body);
      const { data } = fixture('09_confirmation_response');
      return send({ ...data, call_session_id: call.call_session_id, quote_id: body.quote_id,
        context_revision: call.context_revision, selected_option_id: body.selected_option_id, expires_at: fresh.expires_at }, 201);
    }
    if (request.method() === 'POST' && path.endsWith('/bookings')) bookings += 1;
    return route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND', details: {} }, meta } });
  });
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Bác muốn đi bằng xe nào?' })).toBeVisible();
  return { quotePosts, confirmations, secondId, freshId, motorbikeId, revision: call.context_revision,
    callWrites: () => ({ endedCalls, createdCalls }), bookingWrites: () => bookings };
}

test.describe('C4 desktop', () => {
  test('stopping a quoted draft returns home without making a booking', async ({ page }) => {
    const { callWrites } = await openQuote(page);
    const end = page.waitForRequest(request => request.url().endsWith('/end') && request.method() === 'POST');
    await page.getByRole('button', { name: 'Dừng đặt xe', exact: true }).click();
    expect((await end).postDataJSON()).toEqual({ reason: 'CUSTOMER_ENDED', draft_only: true });
    await expect(page.getByRole('button', { name: 'Bắt đầu cuộc gọi' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Bác muốn đi bằng xe nào?' })).toHaveCount(0);
    expect(callWrites()).toEqual({ endedCalls: 1, createdCalls: 0 });
  });
  test('header controls share hover and the call shortcut stays on the quote when voice is unavailable', async ({ page }) => {
    const { callWrites } = await openQuote(page);
    const header = page.getByRole('complementary', { name: 'Điều hướng chính' });
    const account = header.locator('summary');
    const support = header.getByRole('button', { name: /Gặp nhân viên/ });
    await expect(account.locator('svg')).toHaveCount(1);
    await expect(account).toHaveCSS('list-style-type', 'none');
    for (const theme of ['Sáng', 'Tối']) {
      await header.getByRole('button', { name: theme, exact: true }).click();
      await support.hover();
      const gradient = await support.evaluate(node => getComputedStyle(node).backgroundImage);
      expect(gradient).toContain('linear-gradient');
      for (const control of [account, header.getByRole('link', { name: 'Chuyến của tôi' }), header.getByRole('button', { name: theme, exact: true })]) {
        await control.hover();
        await expect(control).toHaveCSS('background-image', gradient);
        await expect(control).toHaveCSS('animation-name', 'support-gradient-sweep');
      }
    }
    await account.press('Enter');
    await expect(header.getByRole('button', { name: 'Đăng xuất' })).toBeVisible();
    await account.press('Enter');
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await account.hover();
    await expect(account).toHaveCSS('animation-name', 'none');
    await expect(account).toHaveCSS('transform', 'none');
    const shortcut = page.getByRole('button', { name: 'Cuộc gọi', exact: true });
    await shortcut.press('Enter');
    await expect(page.getByText('Thoại Bé Xanh chưa sẵn sàng', { exact: true })).toBeVisible();
    await expect(page.locator('.fare-screen-frame')).toBeVisible();
    await page.getByRole('button', { name: 'Thu gọn điều khiển cuộc gọi' }).press('Escape');
    await expect(shortcut).toBeFocused();
    expect(callWrites()).toEqual({ endedCalls: 0, createdCalls: 0 });
  });

  test('mouse, keyboard, stable prices and CTA in both themes', async ({ page }, info) => {
    const { confirmations, secondId, bookingWrites } = await openQuote(page);
    const basic = page.getByRole('radio', { name: new RegExp(basicName) });
    const premium = page.getByRole('radio', { name: new RegExp(longName) });
    const continueButton = page.getByRole('button', { name: /^Tiếp tục/ });
    const prices = page.locator('.service-tier-price strong');
    await page.evaluate(() => document.fonts.ready);
    await expect(page.getByText('Giá thấp nhất').locator('..')).toContainText('98.000 đ');
    await expect(prices.first()).toHaveCSS('font-variant-numeric', 'tabular-nums');
    expect(await prices.first().evaluate(node => getComputedStyle(node).fontSize)).toBe(await prices.last().evaluate(node => getComputedStyle(node).fontSize));
    await expect(basic).toBeChecked();
    await expectCenteredSelection(basic);
    await expect(continueButton).toHaveCSS('background-image', /linear-gradient/);
    await page.mouse.move(5, 5);
    await expect(continueButton).toHaveCSS('scale', 'none');
    const originalPrices = await prices.evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().toJSON()));
    const originalButton = await continueButton.boundingBox();
    const premiumRow = premium.locator('..');
    const tab = page.getByRole('button', { name: 'Xe máy', exact: true });
    const art = premiumRow.locator('.service-vehicle-art');
    await premiumRow.hover();
    await expect(premiumRow).toHaveCSS('box-shadow', /4px 14px/);
    await expect(art).toHaveCSS('scale', '1.045');
    await expect(premium).not.toBeChecked();
    await tab.hover();
    await expect(tab).toHaveCSS('box-shadow', /inset/);
    await expect(tab).toHaveAttribute('aria-pressed', 'false');
    await continueButton.hover();
    await expect(continueButton).toHaveCSS('filter', 'brightness(1.1)');
    if (process.env.GSM_C4_RECORD === '1') {
      await page.screenshot({ path: info.outputPath('C4-light.png') });
      await page.waitForTimeout(550);
    }
    await premium.click();
    await expect(continueButton).toHaveText(`Tiếp tục với ${longName}`);
    await tab.click();
    await expect(page.getByRole('radio', { name: /Xe máy điện/ })).toBeChecked();
    await page.getByRole('button', { name: 'Ô tô', exact: true }).click();
    await expect(premium).toBeChecked();
    if (process.env.GSM_C4_RECORD === '1') await page.waitForTimeout(550);
    expect(await prices.evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().toJSON()))).toEqual(originalPrices);
    await expect.poll(() => continueButton.boundingBox()).toEqual(originalButton);
    await basic.click();
    if (process.env.GSM_C4_RECORD === '1') await page.waitForTimeout(550);
    await page.keyboard.press('ArrowDown');
    await expect(premium).toBeChecked();
    await expect(premium).toBeFocused();
    await expect(premium.locator('..')).toHaveCSS('outline-style', 'solid');
    if (process.env.GSM_C4_RECORD === '1') await page.waitForTimeout(550);
    await page.keyboard.press('ArrowUp');
    await page.keyboard.press('ArrowDown');
    await expect(premium).toBeChecked();
    await expect(page.locator('.selected .fare-selection-mark')).toHaveCount(1);
    await expect(premium.locator('..')).toContainText('281.696 đ');
    await expectCenteredSelection(premium);
    await expect(continueButton).toHaveText(`Tiếp tục với ${longName}`);
    await page.getByRole('button', { name: 'Tối' }).click();
    await expect(continueButton).toHaveCSS('background-image', 'none');
    await expect(continueButton).toHaveCSS('background-color', 'rgb(20, 184, 166)');
    await expect(page.locator('html')).not.toHaveClass(/theme-(reveal|fallback)/);
    await expectCenteredSelection(premium);
    await premiumRow.hover();
    await expect(premiumRow).toHaveCSS('box-shadow', /4px 14px/);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await expect(art).toHaveCSS('scale', 'none');
    await expect(premiumRow).toHaveCSS('box-shadow', /4px 14px/);
    if (process.env.GSM_C4_RECORD === '1') {
      await expect(page.locator('html')).not.toHaveClass(/theme-(reveal|fallback)/);
      await page.screenshot({ path: info.outputPath('C4-dark.png') });
      await page.waitForTimeout(550);
    }
    await continueButton.click();
    await expect.poll(() => confirmations.map(item => item.selected_option_id)).toEqual([secondId]);
    await page.getByRole('button', { name: 'Đổi loại xe' }).click();
    await expect(premium).toBeChecked();
    expect(bookingWrites()).toBe(0);
  });
});

for (const scenario of ['one', 'unavailable', 'tie'] as const) {
  test(`C4 lowest price · ${scenario}`, async ({ page }) => {
    await openQuote(page, scenario);
    const badge = page.getByText('Giá thấp nhất');
    if (scenario === 'unavailable') {
      const unavailable = page.getByRole('radio', { name: new RegExp(basicName) });
      await expect(unavailable).toBeDisabled();
      await unavailable.locator('..').hover();
      await expect(unavailable.locator('..').locator('.service-vehicle-art')).toHaveCSS('scale', 'none');
      await expect(badge.locator('..')).toContainText('128.000 đ');
      await expect(page.getByRole('radio', { name: new RegExp(longName) })).toBeChecked();
    } else {
      await expect(badge).toHaveCount(0);
      await expect(page.getByRole('radio', { name: new RegExp(basicName) })).toBeChecked();
    }
  });
}

for (const category of ['CAR', 'MOTORBIKE'] as const) {
  test(`C4 refresh follows the only offered category ${category}`, async ({ page }) => {
    await page.clock.install();
    const { confirmations, bookingWrites, motorbikeId, freshId } = await openQuote(page, 'ready', category);
    await page.getByRole('button', { name: category === 'CAR' ? 'Xe máy' : 'Ô tô', exact: true }).click();
    await page.clock.fastForward(300_100);
    await page.getByRole('button', { name: 'Lấy báo giá mới' }).click();
    const name = category === 'CAR' ? basicName : 'Xe máy điện';
    const radio = page.getByRole('radio', { name: new RegExp(name) });
    await expect(radio).toBeChecked();
    const optionId = await radio.inputValue();
    if (category === 'MOTORBIKE') expect(optionId).toBe(motorbikeId);
    const unavailable = page.getByRole('button', { name: category === 'CAR' ? 'Xe máy' : 'Ô tô', exact: true });
    await unavailable.click();
    await expect(page.getByText('Nhóm xe này chưa có phương án có thể đặt.', { exact: false })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Tiếp tục', exact: true })).toBeDisabled();
    await page.getByRole('button', { name: category === 'CAR' ? 'Ô tô' : 'Xe máy', exact: true }).click();
    await page.getByRole('button', { name: `Tiếp tục với ${name}` }).click();
    await expect.poll(() => confirmations.map(item => [item.quote_id, item.selected_option_id])).toEqual([[freshId, optionId]]);
    expect(bookingWrites()).toBe(0);
  });
}

test('C4 mobile and reduced motion · expired quote is replaced before continuing', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const { quotePosts, confirmations, revision, secondId, freshId } = await openQuote(page, 'expired');
  const button = page.getByRole('button', { name: /^Tiếp tục/ });
  await expect(button).toBeDisabled();
  await expect(page.getByRole('radio', { name: new RegExp(basicName) })).toBeDisabled();
  const expired = page.getByText('Báo giá đã hết hạn', { exact: true });
  await expect(expired).toBeVisible();
  await expired.locator('..').getByRole('button', { name: 'Lấy báo giá mới' }).click();
  await expect(expired).toHaveCount(0);
  expect(quotePosts).toHaveLength(1);
  expect(quotePosts[0].key).toBeTruthy();
  expect(quotePosts[0].body.expected_context_revision).toBe(revision);
  expect(confirmations).toHaveLength(0);
  const premium = page.getByRole('radio', { name: new RegExp(longName) });
  await premium.click();
  await expect(premium).toBeChecked();
  await expect(premium.locator('..').getByText('Đang chọn')).toBeVisible();
  await expectCenteredSelection(premium);
  await expect(button).toHaveText(`Tiếp tục với ${longName}`);
  expect(await premium.locator('..').evaluate(row => row.scrollWidth <= row.clientWidth)).toBe(true);
  const overflow = await page.evaluate(() => Array.from(document.querySelectorAll('body *'))
    .filter(node => node.getBoundingClientRect().right > innerWidth + 1)
    .slice(0, 12).map(node => `${node.tagName}.${node.getAttribute('class') ?? ''}`));
  expect(await page.evaluate(() => document.documentElement.scrollWidth), overflow.join(', ')).toBeLessThanOrEqual(390);
  await button.click();
  await expect.poll(() => confirmations.map(item => [item.quote_id, item.selected_option_id])).toEqual([[freshId, secondId]]);
});
