import { expect, test, type Locator, type Page } from '@playwright/test';

async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeVisible();
  for (let i = 0; i < 80; i++) {
    if (await target.evaluate((element) => element === document.activeElement)) return;
    await page.keyboard.press('Tab');
  }
  throw new Error('Could not reach the requested control by keyboard');
}
async function activate(page: Page, target: Locator, key: 'Enter' | 'Space' = 'Enter') {
  await tabTo(page, target); await page.keyboard.press(key);
}

test('keyboard completes customer selection and consent', async ({ page }) => {
  test.setTimeout(60000);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/dev/login');
  await activate(page, page.getByRole('button', { name: /Tôi là khách hàng/ }));
  await activate(page, page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }));
  await expect(page.getByRole('heading', { name: 'Trợ lý đặt xe' })).toBeFocused();
  await activate(page, page.getByRole('button', { name: 'Đặt xe mẫu' }));
  const pickup = page.getByRole('radio', { name: 'Điểm A — địa chỉ demo' });
  await activate(page, pickup, 'Space'); await expect(page.locator('.extracted-trip-card')).toContainText('Điểm A — địa chỉ demo');
  const dropoff = page.getByRole('radio', { name: 'Điểm B — địa chỉ demo' });
  await activate(page, dropoff, 'Space'); await expect(page.locator('.extracted-trip-card')).toContainText('Điểm B — địa chỉ demo');
  await activate(page, page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }));
  await expect(page.getByRole('heading', { name: 'Bác muốn đi bằng xe nào?' })).toBeFocused();
  const service = page.getByRole('radio', { name: /Xe 4 chỗ/ });
  await activate(page, service, 'Space'); await expect(service).toBeChecked();
  await activate(page, page.getByRole('button', { name: 'Tiếp tục' }));
  await expect(page.getByRole('heading', { name: 'Bác xác nhận đặt chuyến này?' })).toBeFocused();
  await page.waitForTimeout(1200);
  await expect(page.getByRole('heading', { name: 'Bác xác nhận đặt chuyến này?' })).toBeFocused();
  const confirm = page.getByRole('button', { name: 'Xác nhận đặt xe' });
  await expect(confirm).toBeEnabled(); await activate(page, confirm);
  await expect(page.locator('.found-receipt .booking-code')).toHaveText(/^GSM-/, { timeout: 15000 });
});

test('keyboard opens the route editor and returns an operator handoff to AI', async ({ page }) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.goto('/dev/login');
  await activate(page, page.getByRole('button', { name: /Tôi là khách hàng/ }));
  await activate(page, page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }));
  await activate(page, page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' }));
  await expect(page.getByText('Yêu cầu của bác đã được gửi.')).toBeVisible();
  await page.getByRole('button', { name: 'Thu gọn thông tin hỗ trợ' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Mở rộng thông tin hỗ trợ' })).toBeFocused();
  await page.getByRole('button', { name: 'Mở rộng thông tin hỗ trợ' }).press('Enter');
  const account = page.getByText('Tài khoản', { exact: true });
  await activate(page, account);
  await page.keyboard.press('Enter'); await expect(account).toBeFocused();
  await page.keyboard.press('Enter');
  await activate(page, page.getByRole('button', { name: 'Đăng xuất' }));
  await activate(page, page.getByRole('button', { name: /Tôi là tổng đài viên/ }));
  await page.getByRole('button', { name: 'Thu gọn điều hướng tổng đài' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Mở rộng điều hướng tổng đài' })).toBeFocused();
  await page.getByRole('button', { name: 'Mở rộng điều hướng tổng đài' }).press('Enter');
  await activate(page, page.getByRole('button', { name: 'Nhận hỗ trợ' }).first());
  await expect(page.getByText('Trạng thái: Đã tiếp nhận')).toBeVisible();
  const operatorStage = page.locator('[data-map-stage=operator]');
  const backing = operatorStage.locator('.route-art-canvas');
  await expect.poll(async () => {
    const stage = (await operatorStage.boundingBox())!;
    const map = (await backing.boundingBox())!;
    return [Math.round(map.x - stage.x), Math.round(stage.x + stage.width - map.x - map.width)];
  }).toEqual([0, 0]);
  for (const label of ['Thu gọn cuộc gọi hỗ trợ', 'Thu gọn công cụ đặt xe']) {
    const control = page.getByRole('button', { name: label });
    const edge = await control.evaluate(button => {
      const panel = button.parentElement!.parentElement!.getBoundingClientRect();
      const rect = button.getBoundingClientRect();
      const hit = document.elementFromPoint(rect.right - 3, rect.y + rect.height / 2);
      return { gap: Math.max(rect.left - panel.right, panel.left - rect.right), reachable: !!hit && button.contains(hit) };
    });
    expect(edge.gap).toBeGreaterThanOrEqual(4);
    expect(edge.reachable).toBe(true);
  }
  await page.getByRole('button', { name: 'Thu gọn cuộc gọi hỗ trợ' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Mở rộng cuộc gọi hỗ trợ' })).toBeFocused();
  await expect(page.getByRole('button', { name: 'Trả về AI' })).toBeVisible();
  await page.getByRole('button', { name: 'Mở rộng cuộc gọi hỗ trợ' }).press('Enter');
  await page.getByRole('button', { name: 'Thu gọn công cụ đặt xe' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Mở rộng công cụ đặt xe' })).toBeFocused();
  await expect(page.getByRole('button', { name: 'Trả về AI' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Mở rộng công cụ đặt xe' }).press('Enter');
  await expect(page.getByText('Ngữ cảnh khách', { exact: true })).toHaveCount(0);
  await activate(page, page.getByRole('button', { name: 'Chỉnh sửa tuyến', exact: true }));
  const pickup = page.getByRole('combobox', { name: 'Điểm đón', exact: true });
  await expect(pickup).toBeFocused();
  await expect(page.getByRole('combobox', { name: 'Điểm đến', exact: true })).toBeVisible();
  await activate(page, page.getByRole('button', { name: 'Xong chỉnh sửa', exact: true }));
  await expect(pickup).toHaveCount(0);
  await activate(page, page.getByRole('button', { name: 'Trả về AI' }));
  await expect(page.getByText('Đã chuyển cuộc gọi về trợ lý AI')).toBeVisible();
});

test('keyboard can recover after a definite no-vehicle error', async ({ page }) => {
  await page.goto('/dev/login');
  await activate(page, page.getByRole('button', { name: /Tôi là khách hàng/ }));
  await activate(page, page.getByText('Công cụ kiểm thử', { exact: true }));
  const scenario = page.getByLabel('Kịch bản demo');
  await tabTo(page, scenario); await page.keyboard.press('ArrowDown');
  await expect(scenario).toHaveValue('no_vehicle');
  await activate(page, page.getByRole('button', { name: 'Trải nghiệm cuộc gọi mẫu' }));
  await activate(page, page.getByRole('button', { name: 'Đặt xe mẫu' }));
  await activate(page, page.getByRole('radio', { name: 'Điểm A — địa chỉ demo' }), 'Space');
  await activate(page, page.getByRole('radio', { name: 'Điểm B — địa chỉ demo' }), 'Space');
  await activate(page, page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' }));
  const unavailable = page.getByRole('dialog', { name: 'Không tìm được xe' });
  const edit = unavailable.getByRole('button', { name: 'Sửa hành trình' });
  await expect(edit).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(unavailable).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Xác nhận hành trình & xem giá' })).toBeFocused();
});
