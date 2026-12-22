import { expect, test, type Page } from '@playwright/test';
import { join } from 'node:path';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

async function signIn(page: Page) {
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).click();
}

async function openTrip(page: Page, durationMs: number | null, mode: 'lost' | 'offline' | 'expired' = 'lost') {
  const { data, meta } = structuredClone(examples.fixtures.find(row => row.name === '14_booking_confirmed_200')!.value) as {
    data: Record<string, unknown>; meta: Record<string, unknown>;
  };
  const actor = { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách thử nghiệm', role: 'CUSTOMER' };
  const now = Date.now();
  await page.clock.install({ time: now });
  let requests = 0;
  let advanced = 0;
  let offline = false;
  let releaseCancel: () => void = () => {};
  const holdCancel = new Promise<void>(resolve => { releaseCancel = resolve; });
  const longStop = 'Cổng khu sinh hoạt cộng đồng, số 12/3 đường Nguyễn Thị Minh Khai, phường Bến Nghé, Quận 1, Thành phố Hồ Chí Minh';
  data.pickup = { ...(data.pickup as object), display_address: longStop };
  await page.route('http://localhost:8000/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const headers = { 'Access-Control-Allow-Origin': new URL(page.url()).origin,
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    const send = (data: unknown) => route.fulfill({ headers, json: { data, meta } });
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (path === '/ready') return route.fulfill({ headers, json: { status: 'ready' } });
    if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-booking-cancel-token', token_type: 'Bearer', expires_in: 900, user: actor });
    if (path.endsWith('/auth/me')) return send(actor);
    if (path.endsWith('/calls/' + data.call_session_id)) {
      const call = examples.fixtures.find(row => row.name === '03_call_snapshot')!.value.data!;
      return send({ ...call, call_session_id: data.call_session_id, status: 'ENDED', ended_at: new Date(now).toISOString(),
        state_snapshot: { ...call.state_snapshot, current_booking_id: data.booking_id } });
    }
    if (path.endsWith('/cancel')) {
      requests++;
      expect(request.postDataJSON()).toEqual({ confirmed: true });
      if (mode === 'expired') return route.fulfill({ status: 409, headers, json: {
        error: { code: 'BOOKING_CANCELLATION_EXPIRED', message: 'internal expiry' }, meta,
      } });
      Object.assign(data, { status: 'CANCELLED', cancelled_at: new Date(now).toISOString(), cancellation_deadline: null });
      if (mode === 'offline') { offline = true; await holdCancel; }
      return route.abort('failed');
    }
    if (path.endsWith(`/bookings/${data.booking_id}`)) {
      if (offline) return route.abort('failed');
      return send({ ...data, cancellation_deadline: data.status === 'CANCELLED' || durationMs === null ? null : new Date(now + durationMs).toISOString(),
        cancellation_checked_at: new Date(Date.now() + advanced).toISOString() });
    }
    if (path.endsWith('/bookings')) return send({ items: [data], next_cursor: null, has_more: false });
    return route.fulfill({ status: 404, headers });
  });
  await signIn(page);
  await page.getByRole('button', { name: new RegExp(String(data.booking_code).replace(/^GSM-DEMO-/, 'GSM-')) }).click();
  return { callId: String(data.call_session_id), requests: () => requests, releaseCancel, online: () => { offline = false; }, longStop, advance: async (ms: number) => {
    advanced += ms;
    await page.clock.fastForward(ms);
  } };
}

for (const theme of ['Sáng', 'Tối'] as const) {
  test(`keeping the trip from the ${theme} dialog preserves the booking`, async ({ page }) => {
    const { requests } = await openTrip(page, 180_000);
    await page.getByRole('button', { name: theme, exact: true }).click();
    const entry = page.getByRole('button', { name: 'Hủy chuyến', exact: true });
    await entry.press('Enter');
    const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
    const keep = dialog.getByRole('button', { name: 'Giữ chuyến', exact: true });
    const cancel = dialog.getByRole('button', { name: 'Hủy chuyến', exact: true });
    await expect(keep).toBeFocused();
    await expect(cancel).toHaveCSS('background-image', /linear-gradient/);
    if (theme === 'Sáng') await expect(keep).toHaveCSS('background-image', /linear-gradient/);
    else await expect(keep).toHaveCSS('background-color', 'rgb(20, 184, 166)');
    await page.keyboard.press('Tab');
    await expect(cancel).toBeFocused();
    await keep.click();
    await expect(dialog).toHaveCount(0);
    await expect(entry).toBeFocused();
    await expect(page.locator('.detail-status-badge')).toHaveText('Đã xác nhận');
    expect(requests()).toBe(0);
  });
}

test('lost cancellation response is verified in the same trip and history', async ({ page }) => {
  const { requests, callId } = await openTrip(page, 180_000);
  const entry = page.getByRole('button', { name: 'Hủy chuyến', exact: true });
  await expect(entry).toContainText(/^Hủy chuyến · \d\d:\d\d$/);
  await entry.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
  await expect(dialog.getByRole('button', { name: 'Giữ chuyến' })).toBeFocused();
  await expect(dialog).toContainText('Điểm đón');
  await expect(dialog).toContainText('Điểm đến');
  if (process.env.GSM_CANCEL_REVIEW_DIR) await page.screenshot({ path: join(process.env.GSM_CANCEL_REVIEW_DIR, 'huy-chuyen-sang.png'), animations: 'disabled' });
  await dialog.getByRole('button', { name: 'Hủy chuyến', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator('.detail-status-badge')).toHaveText('Đã hủy');
  await expect(page.locator('.trip-card-list .trip-status, .trip-master-column .trip-status').first()).toContainText('Đã hủy');
  await page.evaluate(({ actorId, callId }) => sessionStorage.setItem('gsm08:pickup-call:' + actorId, callId),
    { actorId: '00000000-0000-4000-8000-000000000001', callId });
  const restore = page.waitForResponse(response => response.url().includes('/bookings/') && response.request().method() === 'GET');
  await page.getByRole('link', { name: 'Gọi trợ lý', exact: true }).click();
  await restore;
  await expect(page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).first()).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Chuyến đã hủy' })).toHaveCount(0);
  expect(requests()).toBe(1);
});

test('deadline expires in the dark dialog on a narrow screen', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const { requests, advance, longStop } = await openTrip(page, 60_000);
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  const entry = page.getByRole('button', { name: 'Hủy chuyến', exact: true });
  await entry.click();
  const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
  await expect(dialog).toBeInViewport({ ratio: 1 });
  await expect(dialog.getByText(longStop, { exact: true })).toBeVisible();
  await expect(dialog.getByText(/Còn \d\d:\d\d để hủy chuyến/)).toBeVisible();
  await page.mouse.move(1, 1);
  await expect(dialog.getByRole('button', { name: 'Giữ chuyến' })).toBeInViewport({ ratio: 1 });
  if (process.env.GSM_CANCEL_REVIEW_DIR) await page.screenshot({ path: join(process.env.GSM_CANCEL_REVIEW_DIR, 'huy-chuyen-toi.png'), animations: 'disabled' });
  await advance(61_000);
  await expect(dialog.getByText('Đã hết thời gian hủy chuyến.')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Hủy chuyến', exact: true })).toBeDisabled();
  await dialog.getByRole('button', { name: 'Đóng' }).click();
  await expect(entry).toHaveCount(0);
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toBeFocused();
  expect(requests()).toBe(0);
});

test('reloading uses the original booking deadline', async ({ page }) => {
  const { advance } = await openTrip(page, 180_000);
  await advance(120_000);
  await page.reload();
  await signIn(page);
  await expect(page.getByRole('button', { name: 'Hủy chuyến', exact: true })).toContainText(/^Hủy chuyến · (00:[0-5]\d|01:00)$/);
  await advance(61_000);
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toBeVisible();
  await page.reload();
  await signIn(page);
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toBeVisible();
});

test('blocks repeat submits and shows unknown rather than expired when the connection drops', async ({ page }) => {
  const { requests, releaseCancel, online, advance } = await openTrip(page, 60_000, 'offline');
  await page.getByRole('button', { name: 'Hủy chuyến', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
  const submit = dialog.getByRole('button', { name: 'Hủy chuyến', exact: true });
  await submit.evaluate((button: HTMLButtonElement) => { button.click(); button.click(); });
  await expect(submit).toBeDisabled();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeVisible();
  releaseCancel();
  await expect(dialog.getByText(/Chưa xác định được kết quả hủy/)).toBeVisible();
  await advance(61_000);
  await expect(dialog.getByText(/Đã hết thời gian hủy/)).toHaveCount(0);
  online();
  await dialog.getByRole('button', { name: 'Kiểm tra trạng thái' }).click();
  await expect(page.locator('.detail-status-badge')).toHaveText('Đã hủy');
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toHaveCount(0);
  expect(requests()).toBe(1);
});

test('server expiry is shown even when the local countdown still has time', async ({ page }) => {
  await openTrip(page, 60_000, 'expired');
  await page.getByRole('button', { name: 'Hủy chuyến', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Hủy chuyến này?' });
  await dialog.getByRole('button', { name: 'Hủy chuyến', exact: true }).click();
  await expect(dialog.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toBeVisible();
  await expect(dialog.getByText('internal expiry')).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toBeFocused();
});

test('missing server timing is never presented as expiry', async ({ page }) => {
  await openTrip(page, null);
  await expect(page.locator('.detail-status-badge')).toHaveText('Đã xác nhận');
  await expect(page.getByRole('button', { name: 'Hủy chuyến', exact: true })).toHaveCount(0);
  await expect(page.getByText('Đã hết thời gian hủy chuyến.', { exact: true })).toHaveCount(0);
});
