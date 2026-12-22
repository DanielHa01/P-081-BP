import { expect, test, type Page } from '@playwright/test';
import { pickAddress } from '../address-choice';
import { contrast } from '../contrast';

async function customer(page: Page, scenario?: string) {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  if (scenario) {
    await page.getByText('Công cụ kiểm thử', { exact: true }).click();
    await page.getByLabel('Kịch bản demo').selectOption(scenario);
  }
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
}
async function quote(page: Page) {
  await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('group', { name: 'Chọn phương án' })).toBeVisible();
}
async function choose(page: Page) {
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
}

for (const theme of ['light', 'dark'] as const) {
  for (const viewport of [{ name: 'mobile', width: 390, height: 844 }, { name: 'desktop', width: 1440, height: 900 }]) {
    test.describe(`P2/P4 ${theme} ${viewport.name}`, () => {
      test.use({ viewport: { width: viewport.width, height: viewport.height } });
      test.beforeEach(async ({ page }) => {
        await page.addInitScript((value) => localStorage.setItem('gsm08.theme', value), theme);
      });

      test('navigation, theme menu and fixture transcript', async ({ page }) => {
        await customer(page);
        const transcript = page.getByRole('region', { name: 'Nội dung hội thoại' });
        const live = transcript.locator('ol');
        await expect(live).toHaveAttribute('aria-live', 'polite');
        await expect(live).toHaveAttribute('aria-relevant', 'additions');
        await expect(live.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toHaveCount(1);
        await expect(live.getByRole('listitem').first().getByText('Khách hàng', { exact: true })).toBeVisible();
        expect(await contrast(live.getByText('[Ví dụ] Tôi cần được hỗ trợ.'))).toBeGreaterThanOrEqual(4.5);
        const control = page.getByRole('button', { name: 'Giao diện' });
        await control.focus(); await page.keyboard.press('Enter');
        await expect(page.getByRole('button', { name: /Theo hệ thống/ })).toBeVisible();
        await page.keyboard.press('Escape'); await expect(control).toBeFocused();
        const history = page.getByRole('link', { name: 'Chuyến của tôi' });
        expect(await contrast(history)).toBeGreaterThanOrEqual(4.5);
        await history.focus(); await expect(history).toBeFocused();
        expect(await contrast(history, 'focus')).toBeGreaterThanOrEqual(3);
        await page.keyboard.press('Enter'); await expect(page).toHaveURL(/\/customer\/trips$/);
        await expect(page.getByRole('link', { name: 'Chuyến của tôi' })).toHaveAttribute('aria-current', 'page');
      });

      test('quote semantics and countdown', async ({ page }) => {
        await customer(page); await quote(page);
        const group = page.getByRole('group', { name: 'Chọn phương án' });
        const option = group.getByRole('radio', { name: /Xe 4 chỗ/ });
        await option.focus(); await page.keyboard.press('Space'); await expect(option).toBeChecked();
        await expect(option).toBeFocused();
        expect(await contrast(option.locator('..'))).toBeGreaterThanOrEqual(4.5);
        expect(await contrast(option.locator('..'), 'focus')).toBeGreaterThanOrEqual(3);
        const timer = page.locator('.quote-meta');
        await expect(timer).toBeVisible();
        expect(await timer.evaluate((node) => node.closest('[aria-live], [role="status"], [role="alert"]'))).toBeNull();
        expect(await contrast(timer.locator('small'))).toBeGreaterThanOrEqual(4.5);
        expect(await contrast(timer.locator('strong'))).toBeGreaterThanOrEqual(4.5);
        await expect(page.getByRole('button', { name: 'Tiếp tục' })).toBeEnabled();
        await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
      });

      test('active countdown does not announce or steal focus', async ({ page }) => {
        await customer(page); await quote(page);
        const option = page.getByRole('radio', { name: /Xe 4 chỗ/ });
        await option.focus();
        const timer = page.locator('.quote-meta');
        expect(await timer.evaluate((node) => node.closest('[aria-live], [role="status"], [role="alert"]'))).toBeNull();
        const firstTime = await timer.textContent();
        await expect.poll(async () => timer.textContent(), { timeout: 4000 }).not.toBe(firstTime);
        await expect(option).toBeFocused();
      });

      test('expiry announces once and disables continuation', async ({ page }) => {
        await customer(page, 'quote_expired'); await quote(page);
        const expired = page.getByRole('status').filter({ hasText: /^Báo giá đã hết hạn$/ });
        await expect(expired).toBeVisible({ timeout: 6000 });
        await expect(expired).toHaveCount(1);
        await expect(page.getByRole('button', { name: 'Tiếp tục' })).toBeDisabled();
        await expect(page.getByRole('button', { name: 'Lấy báo giá mới' })).toBeEnabled();
        expect(await contrast(expired)).toBeGreaterThanOrEqual(4.5);
      });

      test('unknown outcome, recovery, history and detail', async ({ page }) => {
        await customer(page, 'unknown_booking'); await quote(page); await choose(page);
        await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
        const dialog = page.getByRole('dialog', { name: 'Đang kiểm tra chuyến đã được tạo chưa' });
        const description = dialog.getByRole('status');
        await expect(description).toContainText('Chưa xác định được kết quả');
        expect(await contrast(description)).toBeGreaterThanOrEqual(4.5);
        const check = dialog.getByRole('button', { name: 'Kiểm tra kết quả' });
        await check.focus();
        await expect(check).toBeFocused();
        await page.keyboard.press('Tab');
        await expect(dialog.getByRole('button', { name: 'Dừng đặt xe' })).toBeFocused();
        await page.keyboard.press('Tab');
        await expect(dialog.getByRole('button', { name: 'Ở lại trang' })).toBeFocused();
        await page.keyboard.press('Tab');
        await expect(check).toBeFocused();
        expect(await contrast(check)).toBeGreaterThanOrEqual(4.5);
        expect(await contrast(check, 'focus')).toBeGreaterThanOrEqual(3);
        await page.keyboard.press('Enter');
        // C5.5a holds a simulated search before the found receipt.
        await expect(page.locator('.found-receipt .booking-code')).toHaveText(/^GSM-.+$/, { timeout: 15000 });
        await page.getByRole('button', { name: 'Xem thông tin chuyến', exact: true }).click();
        await page.getByRole('link', { name: 'Chuyến của tôi' }).click();
        const detail = page.getByRole('button', { name: 'Xem chi tiết' }).first();
        await detail.focus(); await expect(detail).toBeFocused(); await page.keyboard.press('Enter');
        await expect(page.getByRole('button', { name: 'Đặt lại hành trình' })).toBeVisible();
        const bookingDetail = page.getByRole('article', { name: 'Chi tiết booking' });
        await expect(bookingDetail.getByRole('heading', { name: /^GSM-/ })).toBeFocused();
        await expect(page.locator('.trip-route-detail')).toContainText('Điểm đón');
        expect(await contrast(page.locator('.trip-route-detail p').last())).toBeGreaterThanOrEqual(4.5);
        expect(await contrast(page.getByRole('button', { name: 'Đặt lại hành trình' }))).toBeGreaterThanOrEqual(4.5);
      });

      test('handoff waiting and withdraw announcements', async ({ page }) => {
        await customer(page);
        const support = page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).first();
        await support.focus(); await expect(support).toBeFocused(); await page.keyboard.press('Enter');
        const waiting = page.getByRole('status').filter({ hasText: 'Yêu cầu của bác đã được gửi.' });
        await expect(waiting).toBeVisible(); expect(await contrast(waiting)).toBeGreaterThanOrEqual(4.5);
        const withdraw = page.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' });
        await withdraw.focus(); await expect(withdraw).toBeFocused();
        expect(await contrast(withdraw)).toBeGreaterThanOrEqual(4.5);
        expect(await contrast(withdraw, 'focus')).toBeGreaterThanOrEqual(3);
        await page.keyboard.press('Enter');
        const cancelled = page.getByRole('status').filter({ hasText: 'Đã rút yêu cầu hỗ trợ.' });
        await expect(cancelled).toBeVisible(); expect(await contrast(cancelled)).toBeGreaterThanOrEqual(4.5);
      });
    });
  }
}
