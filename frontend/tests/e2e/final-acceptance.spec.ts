import { expect, test } from '@playwright/test';
import { pickAddress } from '../address-choice';

for (const width of [360, 768, 1024]) {
  test(`call, quote and operator workspace fit ${width}px`, async ({ page }, info) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.setViewportSize({ width, height: 900 });
    const fit = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.goto('/dev/login'); await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
    await fit(); await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
    await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
    await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
    await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
    await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeVisible(); await fit();
    await page.screenshot({ path: info.outputPath(`quote-${width}.png`), fullPage: true });
    await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
    await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
    await page.getByText('Tài khoản', { exact: true }).click();
    await page.getByRole('button', { name: 'Đăng xuất' }).click();
    await page.getByRole('button', { name: /Tôi là tổng đài viên/ }).click();
    await page.getByRole('button', { name: 'Nhận hỗ trợ' }).first().click();
    await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible(); await fit();
    await page.screenshot({ path: info.outputPath(`operator-${width}.png`), fullPage: true });
    expect(errors).toEqual([]);
  });
}

test('desktop at 200% zoom preserves usable quote controls', async ({ page }, info) => {
  // Model 200% browser zoom: the CSS viewport shrinks while the physical 1440×900 viewport stays the same.
  const browser = await page.context().newCDPSession(page);
  await browser.send('Emulation.setDeviceMetricsOverride', { width: 720, height: 450, deviceScaleFactor: 2, mobile: false });
  await page.goto('/dev/login');
  expect(await page.evaluate(() => [innerWidth, innerHeight, devicePixelRatio])).toEqual([720, 450, 2]);
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo'); await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
  await expect(page.getByRole('button', { name: 'Tiếp tục' })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(await page.locator('.call-grid').evaluate((node) => getComputedStyle(node).gridTemplateColumns.split(' ').length)).toBe(1);
  await page.screenshot({ path: info.outputPath('quote-zoom.png'), fullPage: true });
});

test('repeated demo start, theme changes and end produce no page or console errors', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto('/dev/login'); await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  for (let index = 0; index < 3; index++) {
    await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
    await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toHaveCount(1);
    await page.getByRole('button', { name: 'Giao diện' }).click();
    await page.getByRole('button', { name: index % 2 ? /Sáng/ : /Tối/ }).click();
    await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toHaveCount(1);
    await page.getByRole('button', { name: 'Kết thúc', exact: true }).click();
    await page.getByRole('button', { name: 'Bắt đầu cuộc gọi mới' }).click();
    await expect(page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' })).toBeVisible();
  }
  expect(errors).toEqual([]);
});
