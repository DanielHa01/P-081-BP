import { expect, test } from '@playwright/test';
import { pickAddress } from '../address-choice';

test.beforeEach(async ({ page }) => { await page.addInitScript(() => localStorage.setItem('gsm08.theme', 'dark')); });

for (const [label, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]] as const) {
  test(`P2 dark ${label} customer and operator visual flow`, async ({ page }, info) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width, height });
    const capture = async (name: string) => {
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `overflow: ${name} ${label}`).toBe(true);
      await page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true });
    };
    await page.goto('/dev/login'); await capture('login');
    await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
    await expect(page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' })).toBeVisible(); await capture('idle');
    await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
    await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toBeVisible(); await capture('active');
    await page.getByRole('button', { name: 'Nhập bằng tay' }).click(); await capture('fallback');
    await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
    await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
    await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click(); await capture('quote');
    await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
    await page.getByRole('button', { name: 'Tiếp tục' }).click();
    await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled(); await capture('consent');
    await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
    await expect(page.locator('.scan-processing-badge').filter({ hasText: 'Đang tìm xe phù hợp' })).toBeVisible(); await capture('pending');
    const receiptCode = page.locator('.found-receipt .booking-code, .success-code-block .booking-code');
    await expect(receiptCode).toHaveText(/^GSM-/, { timeout: 15000 }); await capture('success');
    const bookingCode = await receiptCode.innerText();
    await page.getByRole('link', { name: 'Chuyến của tôi' }).click();
    const trip = page.getByRole('button', { name: `Xem chi tiết ${bookingCode}`, exact: true });
    await expect(trip).toBeVisible(); await capture('history');
    await trip.click(); await capture('history-detail');
    await page.getByRole('link', { name: 'Gọi trợ lý' }).click();
    await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
    await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible(); await capture('handoff');
    await page.getByText('Tài khoản', { exact: true }).click();
    await page.getByRole('button', { name: 'Đăng xuất' }).click();
    await page.getByRole('button', { name: /Tôi là tổng đài viên/ }).click();
    await expect(page.getByRole('button', { name: 'Nhận hỗ trợ' }).first()).toBeVisible(); await capture('queue');
    await page.getByRole('button', { name: 'Nhận hỗ trợ' }).first().click();
    await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible(); await capture('workspace');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}

test('keyboard can reveal skip link and enter the demo', async ({ page }) => {
  await page.goto('/dev/login');
  for (let attempt = 0; attempt < 6 && !(await page.getByRole('button', { name: /Tôi là khách hàng/ }).evaluate((node) => node === document.activeElement)); attempt++) await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: /Tôi là khách hàng/ })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/customer\/call$/);
  for (let attempt = 0; attempt < 16 && !(await page.getByRole('link', { name: 'Đến nội dung chính' }).evaluate((node) => node === document.activeElement)); attempt++) await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Đến nội dung chính' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#main-content')).toBeVisible();
});

test('call action is visible at 360px and no horizontal overflow occurs', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  const button = page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' });
  const box = await button.boundingBox();
  expect(box && box.y + box.height).toBeLessThanOrEqual(800);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await button.click(); await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check(); await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

for (const [label, width, height] of [['desktop', 1440, 900], ['mobile', 390, 844]] as const) {
  test(`P2 dark ${label} definite error and unknown response`, async ({ page }, info) => {
    await page.setViewportSize({ width, height });
    await page.goto('/dev/login'); await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
    await page.getByText('Công cụ kiểm thử', { exact: true }).click();
    await page.getByLabel('Kịch bản demo').selectOption('no_vehicle');
    await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
    await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
    await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo'); await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
    const unavailable = page.getByRole('dialog', { name: 'Không tìm được xe' });
    await expect(unavailable).toBeVisible();
    await page.screenshot({ path: info.outputPath('no-vehicle.png'), fullPage: true });
    await unavailable.getByRole('button', { name: 'Sửa hành trình' }).click();
    await page.goto('/dev/login'); await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
    await page.getByText('Công cụ kiểm thử', { exact: true }).click();
    await page.getByLabel('Kịch bản demo').selectOption('unknown_booking');
    await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
    await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
    await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo'); await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
    await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check(); await page.getByRole('button', { name: 'Tiếp tục' }).click();
    await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
    await expect(page.getByText(/Chưa xác định được kết quả/)).toBeVisible();
    await page.screenshot({ path: info.outputPath('unknown.png'), fullPage: true });
  });
}
