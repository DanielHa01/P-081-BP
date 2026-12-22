import { expect, test } from '@playwright/test';
import { pickAddress } from '../address-choice';

test('voice-first demo reaches booking only after selecting and consenting', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  const start = page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' });
  const box = await start.boundingBox();
  expect(box && box.y + box.height).toBeLessThanOrEqual(844);
  await start.click();
  await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toBeVisible();
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.screenshot({ path: testInfo.outputPath('fallback.png'), fullPage: true });
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.screenshot({ path: testInfo.outputPath('quote.png'), fullPage: true });
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.screenshot({ path: testInfo.outputPath('consent.png'), fullPage: true });
  await expect(page.locator('.found-receipt')).toHaveCount(0);
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
  await expect(page.locator('.scan-processing-badge').filter({ hasText: 'Đang tìm xe phù hợp' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('pending.png'), fullPage: true });
  await expect(page.locator('.found-receipt .booking-code')).toHaveText(/^GSM-/, { timeout: 12000 });
  await page.screenshot({ path: testInfo.outputPath('success.png'), fullPage: true });
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveCount(0);
});

test('support can be requested without entering a route', async ({ page }, testInfo) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('handoff.png'), fullPage: true });
  await page.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' }).click();
  await expect(page.getByText('Đã rút yêu cầu hỗ trợ.')).toBeVisible();
});

test('a sample fare request updates candidates and never books without consent', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Hỏi giá mẫu' }).click();
  await expect(page.getByText('[Mẫu] Cho tôi hỏi giá từ điểm A đến điểm B.')).toBeVisible();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeVisible();
  await page.getByRole('button', { name: 'Chỉ xem giá' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
  await page.getByRole('link', { name: 'Chuyến của tôi' }).click();
  await expect(page.getByText('Chưa có chuyến nào.', { exact: true })).toBeVisible();
});

test('sample lookup opens only the signed-in customer history', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Tra cứu mẫu' }).click();
  await expect(page.getByText('[Mẫu] Tôi muốn xem chuyến đã đặt.')).toBeVisible();
  await page.getByRole('link', { name: 'Xem chuyến của tôi' }).click();
  await expect(page.getByText('Chưa có chuyến nào.', { exact: true })).toBeVisible();
});
