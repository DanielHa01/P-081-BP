import { randomUUID } from 'node:crypto';
import { expect, test } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

type Json = Record<string, unknown>;

for (const theme of ['light', 'dark'] as const) {
  test(`history shows several trips and a readable legacy detail at 200% in ${theme}`, async ({ page }, info) => {
    await page.emulateMedia({ colorScheme: theme });
    const booking = structuredClone(examples.fixtures.find((example) => example.name === '14_booking_confirmed_200')!.value) as { data: Json; meta: Json };
    const legacy = { ...booking.data, dispatch_snapshot: { ...booking.data.dispatch_snapshot as Json, vehicle_label: 'VinFast Evo Grand · 29S1M-8018', plate_display: null, driver_display_name: 'Nguyễn Văn Minh' }, booking_id: randomUUID(), booking_code: 'GSM-DEMO-LEGACY',
      pickup: { ...booking.data.pickup as Json, display_address: 'Sảnh phía đường Lê Duẩn, cạnh cửa phụ Ga Hà Nội, đối diện điểm dừng xe buýt, phường Cửa Nam' },
      dropoff: { ...booking.data.dropoff as Json, display_address: 'Lối vào Công viên Thống Nhất trên đường Trần Nhân Tông, cạnh bãi gửi xe, phường Bạch Mai' } };
    const legacyCode = 'GSM-LEGACY';
    const items = [legacy, { ...booking.data, booking_for: 'SELF' }, { ...booking.data, booking_id: randomUUID(), booking_code: 'GSM-DEMO-OTHER', booking_for: 'OTHER' }];
    const headers = {
      'Access-Control-Allow-Origin': 'http://127.0.0.1:5194',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    };
    const user = { user_id: randomUUID(), display_name: 'Khách kiểm thử', role: 'CUSTOMER' };
    await page.route('**/api/v1/**', async (route) => {
      const request = route.request();
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const url = new URL(request.url());
      const path = url.pathname;
      const send = (data: Json) => route.fulfill({ headers, json: { data, meta: booking.meta } });
      if (path.endsWith('/auth/login')) return send({
        access_token: 'synthetic-history-token', token_type: 'Bearer', expires_in: 900,
        user,
      });
      if (path.endsWith('/auth/me')) return send(user);
      if (path.endsWith('/bookings')) {
        const code = url.searchParams.get('booking_code')?.replace(/^GSM-DEMO-/, 'GSM-');
        return send({ items: code ? items.filter(item => String(item.booking_code).replace(/^GSM-DEMO-/, 'GSM-') === code) : items, next_cursor: null, has_more: false });
      }
      if (path.endsWith(legacy.booking_id)) return send(legacy);
      return route.fulfill({ status: 404, headers });
    });
    await page.goto('http://127.0.0.1:5194/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).click();
    await expect(page.locator('.desktop-trip-card')).toHaveCount(2);
    await page.getByRole('button', { name: 'Trang 2' }).click();
    await expect(page.locator('.desktop-trip-card')).toHaveCount(1);
    const search = page.getByRole('searchbox', { name: 'Tìm mã chuyến' });
    await search.fill('  gsm–demo–legacy  ');
    await search.press('Enter');
    await expect(page.locator('.desktop-trip-card')).toHaveCount(1);
    await expect(page.locator('.desktop-trip-card')).toContainText(legacyCode);
    await page.getByRole('button', { name: `Xem chi tiết ${legacyCode}` }).click();
    await expect(page.locator('.trip-route-detail')).toContainText(legacy.pickup.display_address);
    const card = page.locator('.trip-detail-document');
    await expect(card).toHaveCSS('border-radius', '24px');
    await expect(card.locator('.desktop-detail-head').getByText('Đã xác nhận', { exact: true })).toHaveCount(1);
    await expect(card.locator('.large-route-heading')).not.toContainText('Đã xác nhận');
    await expect(card.getByRole('button', { name: 'Về danh sách' })).toBeHidden();
    await page.setViewportSize({ width: 900, height: 900 });
    await expect(card.getByRole('button', { name: 'Về danh sách' })).toBeVisible();
    await page.setViewportSize({ width: 1440, height: 900 });
    await expect(page.locator('.trip-vehicle-details')).toContainText('Chưa có thông tin');
    await expect(page.getByRole('link', { name: 'Gặp nhân viên', exact: true })).toBeVisible();
    await expect(page.locator('html')).toHaveCSS('scrollbar-width', 'none');
    await expect(page.locator('.trip-plate')).toBeHidden();
    await page.getByText('Thông tin xe và người đi', { exact: true }).click();
    await expect(page.locator('.trip-plate')).toBeVisible();
    await expect(page.locator('.trip-plate')).toHaveText('29S1M-8018');
    await page.getByText('Thông tin xe và người đi', { exact: true }).click();
    await expect(page.locator('.trip-route-mini-map')).toBeVisible();
    await expect(page.locator('.detail-distance-box')).toHaveCount(0);
    const receiptButton = page.getByRole('button', { name: 'Xem biên lai' });
    await receiptButton.click();
    const receipt = page.getByRole('dialog', { name: 'Biên lai chuyến đi' });
    await expect(receipt).toContainText(legacyCode);
    await expect(receipt).toContainText('Nguyễn Văn Minh');
    await expect(receipt).toContainText('80.000 đ');
    await page.keyboard.press('Escape');
    await expect(receipt).toBeHidden();
    await expect(receiptButton).toBeFocused();
    await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0); });
    await page.screenshot({ path: info.outputPath(`C8-C9-${theme}.png`), animations: 'disabled' });
    if (await page.evaluate(() => document.documentElement.scrollHeight > innerHeight)) {
      await page.screenshot({ path: info.outputPath(`C8-C9-${theme}-full.png`), fullPage: true, animations: 'disabled' });
    }
    for (const [width, height] of [[1366, 768], [390, 844]]) {
      await page.setViewportSize({ width, height });
      await expect(page.locator('.trip-route-mini-map')).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      if (width < 981) await expect(page.locator('.trip-master-column')).toBeHidden();
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({ path: info.outputPath(`C9-${width}-${theme}.png`), fullPage: true });
    }
    await page.getByRole('button', { name: 'Về danh sách' }).click();
    await expect(page.locator('.trip-master-column')).toBeVisible();
    await expect(page.locator('.trip-detail-column')).toBeHidden();
    await page.getByRole('button', { name: `Xem chi tiết ${legacyCode}` }).click();
    await page.setViewportSize({ width: 1440, height: 900 });
    const support = page.getByRole('link', { name: 'Hỗ trợ chuyến đi' });
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await support.hover();
    await expect(support).toHaveCSS('animation-name', 'support-gradient-sweep');
    await expect(support).toHaveCSS('background-image', /linear-gradient/);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await expect(support).toHaveCSS('animation-name', 'none');
    await page.evaluate(() => { document.body.style.zoom = '2'; });
    const copy = page.getByRole('button', { name: 'Sao chép mã' });
    const rebook = page.getByRole('button', { name: 'Đặt lại hành trình' });
    await page.locator('.trip-vehicle-details summary').focus();
    await page.keyboard.press('Tab');
    await expect(page.getByRole('link', { name: 'Hỗ trợ chuyến đi' })).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(receiptButton).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(rebook).toBeFocused();
    await copy.focus();
    await expect(copy).toBeFocused();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1440);
    await page.getByRole('link', { name: 'Hỗ trợ chuyến đi' }).click();
    await expect(page).toHaveURL(/\/customer\/call$/);
    await expect(page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' })).toBeFocused();
  });
}
