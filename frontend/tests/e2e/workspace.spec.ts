import { expect, test, type Page } from '@playwright/test';
import { join } from 'node:path';
import { pickAddress } from '../address-choice';

async function toggleRail(page: Page, label: string) {
  const collapse = page.getByRole('button', { name: `Thu gọn ${label}`, exact: true });
  const dimensions = await collapse.evaluate(button => {
    const panel = button.parentElement!.parentElement!.getBoundingClientRect();
    const target = button.getBoundingClientRect();
    const hit = document.elementFromPoint(target.left + 3, target.top + target.height / 2);
    return { size: [target.width, target.height], gap: target.left - panel.right, reachable: !!hit && button.contains(hit) };
  });
  expect(dimensions.size).toEqual([44, 44]);
  expect(dimensions.gap).toBeGreaterThanOrEqual(4);
  expect(dimensions.reachable).toBe(true);
  await collapse.click();
  const expand = page.getByRole('button', { name: `Mở rộng ${label}`, exact: true });
  await expect(expand).toBeFocused();
  await expect(expand).toHaveAttribute('aria-expanded', 'false');
  await expand.press('Space');
  await expect(collapse).toBeFocused();
  await expect(collapse).toHaveAttribute('aria-expanded', 'true');
}

async function assertStageBleed(page: Page, name: string) {
  const stage = page.locator(`[data-map-stage="${name}"]`);
  await expect.poll(() => stage.locator('[data-map-pane] .hanoi-map-roads').evaluate(roads => {
    const outer = roads.closest('[data-map-stage]')!.getBoundingClientRect();
    const { left, right, top, bottom } = roads.getBoundingClientRect();
    return Math.max(...[left - outer.left, outer.right - right, top - outer.top, outer.bottom - bottom].map(Math.abs));
  })).toBeLessThan(1);
}

async function stageScreenshot(page: Page, label: string) {
  const out = process.env.GSM_STAGE_REVIEW_DIR;
  if (!out) return;
  await page.evaluate(() => document.fonts.ready);
  const theme = await page.locator('html').getAttribute('data-theme');
  await page.screenshot({ path: join(out, `${label}-${theme}.png`), animations: 'disabled' });
}

for (const { role, width } of [
  { role: 'khách hàng', width: 640 },
  { role: 'tổng đài viên', width: 390 },
]) {
  test(`account actions stay on screen without shifting the header for ${role}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto('/dev/login');
    await page.getByRole('button', { name: new RegExp(`Tôi là ${role}`) }).click();
    const account = page.locator('.account-menu summary');
    const header = page.locator('aside.sidebar');
    await expect(account).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    await account.scrollIntoViewIfNeeded();
    const headerLayout = () => header.evaluate((element) => {
      const rect = element.getBoundingClientRect();
      return { x: rect.left + window.scrollX, y: rect.top + window.scrollY, width: rect.width, height: rect.height };
    });
    const closedBounds = await headerLayout();
    await account.click();
    const signOut = page.getByRole('button', { name: 'Đăng xuất' });
    const profile = page.getByRole('button', { name: 'Thông tin cá nhân' });
    await expect(page.locator('.account-menu-panel button')).toHaveText(['Thông tin cá nhân', 'Đăng xuất']);
    await expect(signOut).toBeInViewport({ ratio: 1 });
    await expect(profile).toBeInViewport({ ratio: 1 });
    expect(await headerLayout()).toEqual(closedBounds);
    await signOut.click({ trial: true });
    await signOut.focus();
    await page.keyboard.press('Escape');
    await expect(account).toBeFocused();
    await expect(profile).toBeHidden();
    await account.press('Enter');
    await profile.click();
    const dialog = page.getByRole('dialog', { name: 'Thông tin cá nhân' });
    await expect(dialog.getByLabel('Tên hiển thị')).toBeVisible();
    await dialog.getByLabel('Tên hiển thị').fill('Minh An');
    await dialog.getByRole('button', { name: 'Lưu thay đổi' }).click();
    await expect(dialog).toBeHidden();
    await expect(account).toBeFocused();
    await account.click();
    await profile.click();
    await expect(dialog.getByLabel('Tên hiển thị')).toHaveValue('Minh An');
    if (role === 'khách hàng') {
      await dialog.getByRole('link', { name: '0 chuyến đã đặt' }).click();
      await expect(page).toHaveURL(/\/customer\/trips$/);
    } else {
      await expect(dialog.getByRole('link', { name: /chuyến đã đặt/ })).toHaveCount(0);
      await page.keyboard.press('Escape');
      await expect(account).toBeFocused();
    }
  });
}

test('customer can explore a clearly labelled simulation, not operator data', async ({ page }) => {
  await page.goto('/dev/login');
  await expect(page.getByText('GIAO DIỆN MẪU', { exact: false }).first()).toBeVisible();
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Kết thúc', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Kết thúc', exact: true })).toHaveCount(0);
  // Keep the same in-memory session while requesting an unauthorized route.
  await page.evaluate(() => { window.history.pushState({}, '', '/operator/queue'); window.dispatchEvent(new PopStateEvent('popstate')); });
  await expect(page).toHaveURL(/\/forbidden$/);
});

test('operator sees an empty queue and loses the demo identity on reload', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là tổng đài viên', exact: false }).click();
  await expect(page).toHaveURL(/\/operator\/queue$/);
  await expect(page.getByText('Chưa có yêu cầu chờ.')).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/\/login$/);
});

test('mobile customer navigation does not overflow the viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page).toHaveURL(/\/customer\/trips$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test('customer demo requests a quote and confirms one simulated booking', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  if (process.env.GSM_STAGE_REVIEW_DARK === '1') {
    await page.getByRole('button', { name: 'Giao diện', exact: false }).click();
    await page.getByRole('button', { name: 'Tối', exact: true }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  }
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Địa chỉ A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', 'Địa chỉ A — địa chỉ demo');
  await page.getByLabel('Điểm đến', { exact: true }).fill('Địa chỉ B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', 'Địa chỉ B — địa chỉ demo');
  await assertStageBleed(page, 'planner');
  await stageScreenshot(page, 'C3');
  await toggleRail(page, 'lập hành trình');
  await expect(page.getByTitle('Điểm đến đã chọn')).toBeVisible();
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByText('GSM-DEMO-', { exact: false })).toHaveCount(0);
  await page.setViewportSize({ width: 1024, height: 768 });
  const vehicleRow = page.locator('.service-tier-row').filter({ has: page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u }) });
  await expect(vehicleRow).toBeInViewport({ ratio: 1 });
  await page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u }).check();
  await stageScreenshot(page, 'C4-1024');
  await page.getByRole('button', { name: 'Tiếp tục' }).click({ trial: true });
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.locator('.vehicle-selection-panel').evaluate(element => { element.scrollTop = 0; });
  await stageScreenshot(page, 'C4');
  await toggleRail(page, 'tóm tắt báo giá');
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toBeChecked();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await stageScreenshot(page, 'C5');
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
  await expect(page.locator('.scan-processing-badge').filter({ hasText: 'Đang tìm xe phù hợp' })).toBeVisible();
  await assertStageBleed(page, 'radar');
  await toggleRail(page, 'thông tin tìm xe');
  await stageScreenshot(page, 'radar');
  const refresh = page.getByRole('button', { name: 'Cập nhật trạng thái' });
  if (await refresh.isVisible()) await refresh.click();
  const receiptCode = page.locator('.found-receipt .booking-code');
  await expect(receiptCode).toHaveText(/^GSM-.+$/, { timeout: 10_000 });
  const code = await receiptCode.innerText();
  await page.getByRole('button', { name: 'Xem thông tin chuyến', exact: true }).click();
  await assertStageBleed(page, 'receipt');
  await stageScreenshot(page, 'C6');
  await expect(page.locator('.success-map-panel .hanoi-station-pin')).toBeVisible();
  await toggleRail(page, 'thông tin xác nhận chuyến');
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  const trip = page.getByRole('button', { name: `Xem chi tiết ${code}`, exact: true });
  const card = page.getByRole('article').filter({ has: trip });
  await expect(card.getByText(code, { exact: true })).toBeVisible();
  await expect(card.getByText('Trạng thái: Đã xác nhận', { exact: true })).toBeVisible();
  await trip.click();
  const detail = page.getByRole('article', { name: 'Chi tiết booking' });
  await expect(detail.getByRole('heading', { name: code, exact: true })).toBeVisible();
  await expect(detail).toContainText('Địa chỉ A');
  const disclosure = detail.locator('summary').filter({ hasText: 'Thông tin xe và người đi' });
  const disclosurePill = disclosure.locator('.disclosure-label');
  const hitArea = await disclosure.boundingBox();
  await disclosure.hover({ position: { x: hitArea!.width - 20, y: hitArea!.height / 2 } });
  await expect(disclosure).toHaveCSS('background-image', 'none');
  await expect(disclosurePill).toHaveCSS('background-image', /linear-gradient/);
  await expect(disclosurePill).toHaveCSS('animation-name', 'none');
  await disclosure.press('Enter');
  await expect(disclosure.locator('..')).toHaveAttribute('open', '');
  await disclosure.press('Enter');
  await stageScreenshot(page, 'C9');
  await page.setViewportSize({ width: 1024, height: 768 });
  await expect(page.getByRole('button', { name: 'Thu gọn danh sách chuyến' })).toBeHidden();
  await expect.poll(async () => (await detail.boundingBox())!.width).toBeGreaterThan(900);
  await stageScreenshot(page, 'C9-1024');
  await page.setViewportSize({ width: 1366, height: 768 });
  await expect(detail.locator('.thong-nhat-pin')).toBeVisible();
  await expect(detail.locator('[data-trip-connection=reference]')).toHaveCount(0);
  await toggleRail(page, 'danh sách chuyến');
  await page.getByRole('button', { name: 'Đặt lại hành trình' }).click();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(page.getByRole('heading', { name: 'Lập hành trình' })).toBeVisible();
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveValue(/Địa chỉ A/);
  await expect(page.getByLabel('Điểm đến', { exact: true })).toHaveValue(/Địa chỉ B/);
  await expect(page.getByTitle('Điểm đón đã chọn')).toBeVisible();
  await expect(page.getByTitle('Điểm đến đã chọn')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toBeVisible();
});

test('customer can withdraw a waiting support request', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Kết thúc cuộc gọi', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' }).click();
  await expect(page.getByText('Đã rút yêu cầu hỗ trợ.')).toBeVisible();
  await expect(page.locator('.handoff-stage')).toHaveCount(0);
  await expect(page.locator('.map-context-bar')).toBeInViewport({ ratio: 1 });
  await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await expect(page.getByRole('button', { name: 'Tìm điểm đến' })).toBeVisible();
});

test('operator claims a waiting demo request and returns it to AI', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await page.getByRole('button', { name: 'Tôi là tổng đài viên', exact: false }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).first().click();
  await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible();
  await page.getByRole('button', { name: 'Trả về AI' }).click();
  await expect(page.getByText('Đã chuyển cuộc gọi về trợ lý AI')).toBeVisible();
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toHaveCount(0);
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.')).toBeVisible();
});

test('demo operator can prepare an assisted ride without creating a booking', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Địa chỉ A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', 'Địa chỉ A — địa chỉ demo');
  await page.getByLabel('Điểm đến', { exact: true }).fill('Địa chỉ B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', 'Địa chỉ B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  await page.getByRole('button', { name: 'Tôi là tổng đài viên', exact: false }).click();
  await page.getByRole('button', { name: 'Nhận hỗ trợ' }).first().click();
  await expect(page.getByRole('button', { name: /^Xe 4 chỗ ·/u })).toHaveCount(0);
  await page.getByRole('button', { name: 'Khách đã xác nhận hai điểm' }).click();
  await page.getByRole('button', { name: /^Xe 4 chỗ ·/u }).click();
  await expect(page.getByRole('button', { name: /^Xe 4 chỗ ·/u })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Khách đã đồng ý · Đặt xe' })).toHaveCount(0);
  await expect(page.getByText(/Đã đặt xe/)).toHaveCount(0);
});

test('unknown booking is reconciled using the original confirmation', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('unknown_booking');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u }).check();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.getByRole('button', { name: 'Xác nhận đặt xe' }).click();
  const modal = page.getByRole('dialog', { name: 'Đang kiểm tra chuyến đã được tạo chưa' });
  await expect(modal).toBeVisible();
  const map = page.locator('.radar-field');
  const mapPosition = () => map.evaluate((node) => {
    const { x, y, width, height } = node.getBoundingClientRect();
    return { x: x + scrollX, y: y + scrollY, width, height };
  });
  const bounds = await mapPosition();
  await modal.getByRole('button', { name: 'Ở lại trang' }).click();
  await page.getByRole('link', { name: 'Green SM Trợ lý đặt xe', exact: true }).click();
  await expect(modal).toBeVisible();
  await expect(page.locator('[data-frame="C1"]')).toHaveCount(0);
  await modal.getByRole('button', { name: 'Ở lại trang' }).click();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).click();
  await expect(modal).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(1);
  expect(await mapPosition()).toEqual(bounds);
  await modal.getByRole('button', { name: 'Kiểm tra kết quả' }).click();
  await expect(modal).toHaveCount(0);
  const receiptCode = page.locator('.found-receipt .booking-code');
  await expect(receiptCode).toHaveText(/^GSM-.+$/, { timeout: 10_000 });
  const code = await receiptCode.innerText();
  await page.getByRole('button', { name: 'Xem thông tin chuyến', exact: true }).click();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page.getByRole('button', { name: /^Xem chi tiết GSM-/ })).toHaveCount(1);
  await expect(page.getByRole('button', { name: `Xem chi tiết ${code}`, exact: true })).toBeVisible();
});

test('no vehicle allows editing or retrying without creating a booking', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('no_vehicle');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  const unavailable = page.getByRole('dialog', { name: 'Không tìm được xe' });
  await expect(unavailable).toBeVisible();
  await unavailable.getByRole('button', { name: 'Tìm xe lại' }).click();
  await expect(unavailable).toBeVisible();
  await unavailable.getByRole('button', { name: 'Sửa hành trình' }).click();
  await expect(page.getByRole('combobox', { name: 'Điểm đón' })).toHaveValue(/Điểm A/);
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page.getByText('Chưa có chuyến nào.', { exact: true })).toBeVisible();
});

test('expired quote cannot proceed to consent or booking', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('quote_expired');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('status').filter({ hasText: /^Báo giá đã hết hạn$/ })).toBeVisible();
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toBeDisabled();
  await expect(page.getByRole('button', { name: /Tiếp tục/ })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
});

test('lost quote response reconciles and reuses the same request', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('unknown_quote');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('button', { name: 'Kiểm tra yêu cầu', exact: true })).toBeVisible();
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveAttribute('readonly');
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page.getByRole('dialog', { name: 'Đang kiểm tra yêu cầu' })).toBeVisible();
  await page.getByRole('button', { name: 'Ở lại trang' }).click();
  await page.getByRole('button', { name: 'Kiểm tra yêu cầu', exact: true }).click();
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toBeVisible();
});

test('changing an address removes the old confirmation', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u }).check();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeVisible();
  await page.getByRole('button', { name: 'Sửa hành trình' }).click();
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm C');
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toHaveCount(0);
});

test('demo offers a choice when an address is unclear', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('address_unclear');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await expect(page.getByRole('option', { name: /Điểm A/ })).toHaveCount(2);
  await pickAddress(page, 'Điểm đón', /lựa chọn demo 2/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', 'Điểm B — địa chỉ demo');
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await expect(page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u })).toBeVisible();
});

test('manual address entry stays hidden until fallback permits it', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('manual_locked');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await expect(page.getByText('Nhập địa chỉ sẽ mở khi hệ thống cho phép nhập tay.')).toBeVisible();
  await expect(page.getByLabel('Điểm đón', { exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' })).toBeEnabled();
  await page.getByRole('button', { name: 'Mô phỏng cho phép nhập tay' }).click();
  await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await expect(page.getByLabel('Điểm đón', { exact: true })).toBeVisible();
});

test('browser Back to an active call restores its quote and requires presentation again', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  await page.getByRole('radio', { name: /^Xe 4 chỗ(?: |$)/u }).check();
  await page.getByRole('button', { name: 'Tiếp tục' }).click();
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page).toHaveURL(/\/customer\/trips$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toBeEnabled();
  await expect(page.locator('.found-receipt')).toHaveCount(0);
});

test('waiting handoff remains available after changing pages', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  const waiting = page.getByRole('region', { name: 'Đang chờ nhân viên hỗ trợ' });
  const home = page.getByRole('link', { name: 'Gọi trợ lý', exact: true });
  await expect(waiting).toBeVisible();
  await home.click();
  await expect(waiting).toBeHidden();
  await expect(page.getByRole('heading', { name: 'Thông tin chuyến đi của bác' })).toBeVisible();
  await page.getByRole('link', { name: 'Chuyến của tôi', exact: false }).click();
  await expect(page).toHaveURL(/\/customer\/trips$/);
  await home.click();
  await expect(page.locator('.route-stage')).toBeVisible();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }).click();
  await expect(waiting).toBeVisible();
  await waiting.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' }).click();
  await expect(page.getByText('Đã rút yêu cầu hỗ trợ.')).toBeVisible();
});

test('a known quote outage offers a new quote attempt and preserves both stops', async ({ page }) => {
  await page.goto('/dev/login');
  await page.getByRole('button', { name: 'Tôi là khách hàng', exact: false }).click();
  await page.getByText('Công cụ kiểm thử', { exact: true }).click();
  await page.getByLabel('Kịch bản demo').selectOption('api_failure');
  await page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }).click();
  if (await page.getByRole('button', { name: 'Nhập bằng tay' }).getAttribute('aria-expanded') === 'false') await page.getByRole('button', { name: 'Nhập bằng tay' }).click();
  await page.getByLabel('Điểm đón', { exact: true }).fill('Điểm A');
  await page.getByRole('button', { name: 'Tìm điểm đón' }).click();
  await pickAddress(page, 'Điểm đón', /Điểm A/);
  await page.getByLabel('Điểm đến', { exact: true }).fill('Điểm B');
  await page.getByRole('button', { name: 'Tìm điểm đến' }).click();
  await pickAddress(page, 'Điểm đến', /Điểm B/);
  await page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }).click();
  const unavailable = page.getByRole('dialog', { name: 'Chưa lấy được giá' });
  await expect(unavailable).toBeVisible();
  await expect(page.getByRole('button', { name: 'Kiểm tra yêu cầu', exact: true })).toHaveCount(0);
  await unavailable.getByRole('button', { name: 'Thử lấy giá lại' }).click();
  await expect(unavailable).toBeVisible();
  await unavailable.getByRole('button', { name: 'Sửa hành trình' }).click();
  await expect(page.getByRole('combobox', { name: 'Điểm đón' })).toHaveValue(/Điểm A/);
  await expect(page.getByRole('combobox', { name: 'Điểm đến' })).toHaveValue(/Điểm B/);
  await expect(page.getByRole('button', { name: 'Xác nhận đặt xe' })).toHaveCount(0);
});
