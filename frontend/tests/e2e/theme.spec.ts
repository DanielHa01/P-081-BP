import { expect, test } from '@playwright/test';
import { pickAddress } from '../address-choice';
import { contrast } from '../contrast';

test('system, manual persistence, invalid storage and initial paint', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.route(/\/src\/main\.tsx/, (route) => route.abort());
  await page.goto('/dev/login');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.locator('#root')).toBeEmpty();
  await page.unroute(/\/src\/main\.tsx/);
  await page.reload();
  await page.getByRole('button', { name: 'Giao diện' }).click();
  await page.getByRole('button', { name: /Sáng/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.route(/\/src\/main\.tsx/, (route) => route.abort());
  await page.reload();
  await expect(page.locator('#root')).toBeEmpty();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.unroute(/\/src\/main\.tsx/);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.evaluate(() => localStorage.setItem('gsm08.theme', 'invalid'));
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('blocked storage falls back safely and menu supports escape and focus', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.addInitScript(() => { Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } }); });
  await page.goto('/dev/login');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  const control = page.getByRole('button', { name: 'Giao diện' });
  await control.focus(); await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: /Theo hệ thống/ })).toBeVisible();
  await page.keyboard.press('Escape'); await expect(control).toBeFocused();
  await control.click(); await page.getByRole('button', { name: /Sáng/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('rendered foregrounds and focus have usable contrast in both themes', async ({ page }) => {
  await page.goto('/dev/login');
  for (const mode of [/Sáng/, /Tối/]) {
    await page.getByRole('button', { name: 'Giao diện' }).click(); await page.getByRole('button', { name: mode }).click();
    expect(await contrast(page.locator('.login-card h1'))).toBeGreaterThanOrEqual(4.5);
    expect(await contrast(page.locator('.role-card small').first())).toBeGreaterThanOrEqual(4.5);
    const customer = page.getByRole('button', { name: /Tôi là khách hàng/ });
    await customer.focus();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Shift+Tab');
    await expect(customer).toBeFocused();
    expect(await contrast(customer, 'focus')).toBeGreaterThanOrEqual(3);
  }
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('no_vehicle');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  for (const mode of [/Sáng/, /Tối/]) {
    await page.getByRole('button', { name: 'Giao diện' }).click(); await page.getByRole('button', { name: mode }).click();
    const disabled = page.getByRole('button', { name: 'Tìm điểm đón' });
    await expect(disabled).toBeDisabled();
    expect(await contrast(disabled)).toBeGreaterThanOrEqual(4.5);
  }
  await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  for (const mode of [/Sáng/, /Tối/]) {
    await page.getByRole('button', { name: 'Giao diện' }).click(); await page.getByRole('button', { name: mode }).click();
    await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
    const unavailable = page.getByRole('dialog', { name: 'Không tìm được xe' });
    await expect(unavailable).toBeVisible();
    expect(await contrast(unavailable.getByRole('status'))).toBeGreaterThanOrEqual(4.5);
    await page.keyboard.press('Escape');
    await expect(unavailable).toHaveCount(0);
  }
});

test('changing theme preserves active call, selections, consent and handoff', async ({ page }) => {
  test.setTimeout(45_000);
  await page.goto('/dev/login');
  await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toHaveCount(1);
  const toggle = async (theme: 'light' | 'dark') => {
    await page.getByRole('button', { name: 'Giao diện' }).click();
    await page.getByRole('group', { name: 'Chọn giao diện' })
      .getByRole('button', { name: theme === 'light' ? /Sáng/ : /Tối/ }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    await expect(page.locator('html')).not.toHaveClass(/theme-reveal|theme-fallback/);
  };
  await toggle('dark');
  await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toHaveCount(1);
  await page.getByRole('button', { name: 'Đặt xe mẫu' }).click();
  await pickAddress(page, 'Điểm đón', 'Điểm A — địa chỉ demo');
  await toggle('light');
  await expect(page.locator('.extracted-trip-card')).toContainText('Điểm A — địa chỉ demo');
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check(); await toggle('dark');
  await expect(page.getByRole('radio', { name: /Xe 4 chỗ/ })).toBeChecked();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await toggle('light'); await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
  await expect(page.locator('.scan-processing-badge').filter({ hasText: 'Đang tìm xe phù hợp' })).toBeVisible(); await toggle('dark');
  const receipt = page.locator('.found-receipt .booking-code');
  await expect(receipt).toHaveText(/^GSM-/, { timeout: 15000 });
  const bookingCode = (await receipt.innerText()).trim();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible(); await toggle('light');
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await page.getByRole('button', { name: /Tôi là tổng đài viên/ }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).first().click();
  await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible();
  const assignedBooking = page.locator('.operator-prepared');
  await expect(assignedBooking).toContainText(bookingCode);
  await toggle('dark');
  await expect(assignedBooking).toContainText(bookingCode);
  await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible();
});
