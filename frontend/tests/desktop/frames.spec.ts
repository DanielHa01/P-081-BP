import { expect, test, type Locator, type Page, type TestInfo } from '@playwright/test';
import { pickAddress } from '../address-choice';
import { writeFile } from 'node:fs/promises';

const meta = {
  api_version: '1.0', trace_id: '08e9223f-6e09-43a9-b7fb-85f06cb28a49',
  server_time: '2026-11-19T09:00:00Z',
};

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true });

async function verifyArtwork(artwork: Locator) {
  await expect(artwork).toBeVisible();
  await expect(artwork).toHaveAttribute('aria-hidden', 'true');
  const dark = await artwork.evaluate(() => document.documentElement.dataset.theme === 'dark');
  await expect(artwork.locator('.topographic-contours')).toBeVisible({ visible: dark });
  await expect(artwork.locator('.urban-streets')).toBeVisible({ visible: !dark });
  const geometry = await artwork.evaluate((node) => {
    const host = node.parentElement!;
    const measure = () => [host.clientWidth, host.clientHeight, host.scrollWidth, host.scrollHeight,
      document.documentElement.scrollWidth, document.documentElement.scrollHeight];
    const before = measure();
    const { pointerEvents, position } = getComputedStyle(node);
    const html = node as HTMLElement;
    html.style.display = 'none';
    const without = measure();
    html.style.removeProperty('display');
    return { before, without, pointerEvents, position };
  });
  expect(geometry.before).toEqual(geometry.without);
  expect(geometry.pointerEvents).toBe('none');
  expect(geometry.position).toBe('absolute');
}

async function inViewport(control: Locator) {
  await expect(control).toBeVisible();
  const box = await control.boundingBox();
  expect(box?.y).toBeGreaterThanOrEqual(0);
  expect((box?.y ?? Infinity) + (box?.height ?? Infinity)).toBeLessThanOrEqual(900);
}

async function capture(page: Page, info: TestInfo, frame: string, selectors: string[]) {
  await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0); });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1440);
  const measurements = await page.evaluate((targets) => ({
    route: location.pathname,
    theme: document.documentElement.dataset.theme,
    height: document.documentElement.scrollHeight,
    viewport: [innerWidth, innerHeight],
    dpr: devicePixelRatio,
    zoom: visualViewport?.scale ?? 1,
    fonts: [...new Set([...document.fonts].filter((font) => font.status === 'loaded').map((font) => font.family))],
    elements: Object.fromEntries(targets.flatMap((selector) => {
      const node = document.querySelector(selector);
      if (!node) return [];
      const { x, y, width, height } = node.getBoundingClientRect();
      const style = getComputedStyle(node);
      return [[selector, {
        x, y, width, height, fontSize: style.fontSize, color: style.color,
        backgroundColor: style.backgroundColor, backgroundImage: style.backgroundImage,
        borderColor: style.borderColor, outlineColor: style.outlineColor,
      }]];
    })),
  }), selectors);
  expect(measurements.viewport).toEqual([page.viewportSize()?.width, page.viewportSize()?.height]);
  expect(measurements.dpr).toBe(1);
  expect(measurements.zoom).toBe(1);
  expect(measurements.fonts).toEqual(expect.arrayContaining(['Inter', 'Plus Jakarta Sans']));
  await writeFile(info.outputPath(`${frame}.json`), JSON.stringify(measurements, null, 2));
  await page.screenshot({ path: info.outputPath(`${frame}.png`), animations: 'disabled' });
  if (measurements.height > 900) await page.screenshot({ path: info.outputPath(`${frame}-full.png`), animations: 'disabled', fullPage: true });
}

for (const theme of ['light', 'dark'] as const) {
  test.describe(theme, () => {
    test.use({ colorScheme: theme, permissions: ['clipboard-read', 'clipboard-write'] });

    for (const [name, origin] of [['dev', 'http://127.0.0.1:5194'], ['production', 'http://127.0.0.1:4194']] as const) {
      test(`${name} OTP is the only product form through A1 and A2`, async ({ page }, info) => {
        const now = Date.now();
        const headers = {
          'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Credentials': 'true',
          'Access-Control-Allow-Headers': 'Authorization, Content-Type, X-GSM-Web-Session',
          'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        };
        await page.route('**/ready', (route) => route.fulfill({ headers, json: { capabilities: { phone_auth_mode: 'EMULATOR' } } }));
        await page.route('**/api/v1/auth/session', (route) => route.fulfill({
          status: route.request().method() === 'OPTIONS' ? 204 : 401, headers,
        }));
        await page.route('**/api/v1/auth/otp/request', async (route) => {
          if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
          expect(route.request().postDataJSON()).toMatchObject({ channel: 'email', email: 'qa@example.test' });
          await route.fulfill({ headers, json: { meta, data: {
            challenge_id: '830221c2-4862-4f1a-99e2-040f2f5abed0',
            expires_at: new Date(now + 300_000).toISOString(), resend_after_s: 60,
          } } });
        });
        await page.goto(origin + '/login');
        const verifyDom = async (frame: string) => {
          await expect(page.locator(`form[data-frame="${frame}"]`)).toHaveCount(1);
          await expect(page.locator('form')).toHaveCount(1);
          await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
          await expect(page.locator('input[type=password], #login-email, #login-password, .role-card, #qa-tools')).toHaveCount(0);
          await expect(page.locator('input[type=email], input[type=tel]')).toHaveCount(frame === 'A1' ? 1 : 0);
          await page.evaluate(() => window.scrollTo(0, 0));
        };
        await verifyDom('A1');
        await expect(button(page, 'Nhận mã OTP')).toBeDisabled();
        const authSelectors = ['.product-topbar', '.login-card', '.auth-intro', '.phone-auth-form h1', '.auth-intro h2', '.auth-pet-badge', '.phone-auth-form > .button-primary'];
        await verifyArtwork(page.locator('.auth-intro > .urban-map-art'));
        async function authThemeCycle(frame: string) {
          if (name !== 'dev' || theme !== 'light') return;
          for (const [label, mode] of [['Tối', 'dark'], ['Sáng', 'light']] as const) {
            await button(page, label).click();
            await expect(page.locator('html')).toHaveAttribute('data-theme', mode);
            await verifyDom(frame);
            await capture(page, info, `${frame}-${mode}-toggle`, authSelectors);
          }
        }
        if (name === 'dev') await capture(page, info, 'A1-empty', authSelectors);
        await authThemeCycle('A1');
        await expect(page.getByRole('radio', { name: 'Email', exact: true })).toBeChecked();
        await expect(page.getByRole('radio', { name: 'SMS', exact: true })).toHaveCount(0);
        await page.getByLabel('Địa chỉ email', { exact: true }).fill('qa@example.test');
        await inViewport(button(page, 'Nhận mã OTP'));
        if (name === 'dev') await capture(page, info, 'A1-A2', authSelectors);
        await button(page, 'Nhận mã OTP').click();
        await verifyDom('A2');
        await verifyArtwork(page.locator('.auth-intro > .urban-map-art'));
        const otp = page.getByLabel('Mã xác minh gồm 6 chữ số');
        await otp.focus();
        await page.evaluate(() => navigator.clipboard.writeText('000123'));
        await otp.press('Control+V');
        await expect(otp).toHaveValue('000123');
        await otp.fill('261108');
        await inViewport(button(page, 'Xác minh và đăng nhập'));
        if (name === 'dev') await capture(page, info, 'A2', authSelectors);
        await authThemeCycle('A2');
        await page.getByRole('button', { name: /^Đổi email$/i }).click();
        await verifyDom('A1');
        await expect(page.getByLabel('Địa chỉ email', { exact: true })).toHaveValue('qa@example.test');
        if (name === 'production') {
          await page.goto(origin + '/dev/login');
          await expect(page.locator('input[type=email], input[type=password], .role-card')).toHaveCount(0);
        } else {
          await page.goto(origin + '/dev/login');
          await verifyArtwork(page.locator('.auth-intro > .urban-map-art'));
          await capture(page, info, 'QA-login', ['.auth-intro']);
          for (const [route, code] of [['/forbidden', '403'], ['/unknown-desktop-route', '404']]) {
            await page.goto(origin + route);
            await verifyArtwork(page.locator('.system-page > .urban-map-art'));
            await capture(page, info, code, ['.system-page']);
          }
        }
      });
    }

    test('product routes render the journey frames and a distinct confirmed receipt', async ({ page }, info) => {
      test.setTimeout(90_000);
      await page.goto('http://127.0.0.1:5195/dev/login');
      await page.getByRole('button', { name: /Tôi là khách hàng/ }).click();
      await expect(page).toHaveURL(/\/customer\/call$/);
      async function scene(id: string, control?: Locator, selectors: string[] = []) {
        async function verifySceneArtwork() {
          if (id === 'H1') {
            await verifyArtwork(page.locator('.support-page-art > .urban-map-art'));
          } else {
            await verifyArtwork(page.locator('.urban-map-art:visible'));
          }
        }
        await expect(page.locator(`[data-frame="${id}"]`)).toBeVisible();
        await expect(page.locator('#qa-tools, .demo-fixture, input[type=email], input[type=password]')).toHaveCount(0);
        await page.evaluate(() => window.scrollTo(0, 0));
        if (control) await inViewport(control);
        await verifySceneArtwork();
        await capture(page, info, id, ['.sidebar', ...selectors]);
        if (theme === 'light') {
          for (const [label, mode] of [['Tối', 'dark'], ['Sáng', 'light']] as const) {
            await button(page, label).click();
            await expect(page.locator('html')).toHaveAttribute('data-theme', mode);
            await expect(page.locator(`[data-frame="${id}"]`)).toBeVisible();
            await verifySceneArtwork();
            if (control) await inViewport(control);
            const suffix = mode === 'dark' ? 'switch-dark' : 'switch-back';
            await capture(page, info, `${id}-${suffix}`, ['.sidebar', ...selectors]);
          }
        }
      }
      await scene('C1', button(page, 'Trải nghiệm cuộc gọi mẫu'), ['.call-main', '.desktop-pet-stage', '.map-context-bar', '.extracted-trip-card']);
      await button(page, 'Trải nghiệm cuộc gọi mẫu').click();
      const manual = button(page, 'Nhập bằng tay');
      await expect(manual).toBeVisible();
      await expect(page.locator('.call-end')).toHaveCount(1);
      await expect(page.getByText('[Ví dụ] Tôi cần được hỗ trợ.', { exact: true })).toBeVisible();
      await expect(page.getByText('[Ví dụ] Bác muốn đặt xe, hỏi giá hay xem chuyến đã đặt ạ?', { exact: true })).toBeVisible();
      await scene('C2', manual, ['.call-main', '.voice-mascot', '.pet-control-dock', '.transcript-panel', '.map-context-bar', '.extracted-trip-card']);
      await manual.click();
      const other = button(page, 'Đặt hộ');
      await other.click();
      await expect(other).toHaveAttribute('aria-pressed', 'true');
      await button(page, 'Đặt cho mình').click();
      await expect(other).toHaveAttribute('aria-pressed', 'false');
      await page.getByLabel('Điểm đón', { exact: true }).fill('Ga Hà Nội');
      await button(page, 'Tìm điểm đón').click();
      await pickAddress(page, 'Điểm đón', /Ga Hà Nội/);
      await page.getByLabel('Điểm đến', { exact: true }).fill('Công viên Thống Nhất');
      await button(page, 'Tìm điểm đến').click();
      await pickAddress(page, 'Điểm đến', /Công viên Thống Nhất/);
      const quote = button(page, 'Xác nhận hành trình & xem giá');
      await scene('C3', quote, ['.directions-sidebar', '.planner-map-panel', '.planner-map-header', '.hanoi-station-pin', '.thong-nhat-pin']);
      await quote.click();
      await page.getByRole('radio', { name: /Xe 4 chỗ/ }).check();
      await scene('C4', page.getByRole('button', { name: /^Tiếp tục/ }), ['.fare-voice-panel', '.vehicle-selection-panel', '.service-tier-row', '.service-tier-price']);
      await page.getByRole('button', { name: /^Tiếp tục/ }).click();
      const consent = button(page, 'Xác nhận đặt xe');
      await expect(consent).toBeEnabled();
      await scene('C5', consent, ['.consent-modal', '.consent-summary-rows', '.consent-final-fare', '.consent-actions']);
      // The illustrated map fixture can exercise the same CSS boundary as a live canvas.
      const mapBackdrop = page.locator('.consent-map-bg');
      await mapBackdrop.evaluate((node) => node.classList.add('planner-live-map'));
      await expect(page.locator('.consent-artwork .urban-map-art')).toBeHidden();
      await expect(page.locator('.sidebar > .urban-map-art, .sidebar .urban-streets')).toHaveCount(0);
      await mapBackdrop.evaluate((node) => node.classList.remove('planner-live-map'));
      await consent.click();
      await scene('C55a', undefined, ['.scan-sidebar', '.scan-trip-card', '.radar-field', '.scan-map-status']);
      const result = button(page, 'Xem thông tin chuyến');
      await expect(result).toBeVisible({ timeout: 10000 });
      const code = await page.locator('.found-vehicle-modal .booking-code').innerText();
      await scene('C55b', result, ['.radar-field', '.found-vehicle-modal', '.found-receipt']);
      await inViewport(button(page, 'Đặt chuyến mới'));
      await result.click();
      await expect(page.locator('.success-code-block .booking-code')).toHaveText(code);
      const detail = page.getByRole('link', { name: 'Xem chi tiết chuyến', exact: true });
      await scene('C6', detail, ['.success-control-panel', '.success-white-card', '.success-map-panel', '.success-panel-actions']);
      const newTrip = button(page, 'Đặt chuyến mới');
      const startCall = button(page, 'Trải nghiệm cuộc gọi mẫu');
      await inViewport(newTrip);
      if (theme === 'light') {
        await newTrip.click();
        await expect(page.locator('[data-frame="C1"]')).toBeVisible();
        await expect(startCall).toBeFocused();
        await page.getByRole('link', { name: 'Chuyến của tôi', exact: true }).click();
        const trip = page.getByRole('button', { name: `Xem chi tiết ${code}` });
        await scene('C8', undefined, ['.trip-master-column', '.desktop-trip-card', '.trip-detail-column']);
        await trip.click();
      } else {
        await detail.click();
      }
      await expect(page.getByRole('heading', { name: code, exact: true })).toBeVisible();
      await scene('C9', button(page, 'Đặt lại hành trình'), ['.trip-master-column', '.desktop-trip-card', '.trip-route-detail', '.trip-vehicle-details', '.trip-summary-code']);
      const homeBrand = page.getByRole('complementary', { name: 'Điều hướng chính' }).locator('a.brand');
      await homeBrand.click();
      await expect(page).toHaveURL(/\/customer\/call$/);
      await expect(page.locator('[data-frame="C1"]')).toBeVisible();
      await expect(page.locator('[data-frame="C6"]')).toHaveCount(0);
      await startCall.click();
      await expect(page.locator('[data-frame="C2"]')).toBeVisible();
      await homeBrand.click();
      await expect(page.locator('[data-frame="C1"]')).toBeVisible();
      await expect(startCall).toBeFocused();
      await button(page, 'Gặp nhân viên hỗ trợ').click();
      const withdrawSupport = button(page, 'Rút yêu cầu hỗ trợ');
      const refreshSupport = button(page, 'Cập nhật trạng thái');
      await scene('H1', withdrawSupport, ['.waiting-intro', '.context-transfer-card', '.wait-privacy-note', '.calm-wait-card', '.handoff-card-heading', '.handoff-queue-info']);
      for (const viewport of [{ width: 1366, height: 768 }, { width: 390, height: 844 }]) {
        await page.setViewportSize(viewport);
        await expect(refreshSupport).toBeInViewport({ ratio: 1 });
        await expect(withdrawSupport).toBeInViewport({ ratio: 1 });
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width);
        if (viewport.width === 390) {
          const bounds = await page.locator('.context-transfer-card').boundingBox();
          const actions = await refreshSupport.boundingBox();
          expect(bounds?.y).toBeGreaterThan((actions?.y ?? 0) + (actions?.height ?? 0));
        } else {
          await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(viewport.height);
        }
      }
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.getByText('Tài khoản', { exact: true }).click();
      await button(page, 'Đăng xuất').click();
      await page.getByRole('button', { name: /Tôi là tổng đài viên/ }).click();
      const claim = button(page, 'Nhận hỗ trợ');
      await scene('O1', claim, ['.queue-navigation', '.operator-privacy-card', '.queue-stats', '.queue-toolbar', '.queue-table', '.accept-support-button']);
      await page.setViewportSize({ width: 1366, height: 768 });
      await expect(claim).toBeInViewport({ ratio: 1 });
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(768);
      await capture(page, info, 'O1-1366', ['.queue-toolbar', '.queue-table']);
      await claim.press('Enter');
      const finish = button(page, 'Kết thúc cuộc gọi');
      await scene('O2', finish, ['.active-session-head', '.operator-voice-card', '.operator-map-head', '.operator-route-summary', '.operator-tools-title', '.operator-session-actions']);
      await expect(finish).toBeInViewport({ ratio: 1 });
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(768);
      await page.setViewportSize({ width: 1440, height: 900 });
      await capture(page, info, 'O2-1440', ['.operator-map-head', '.operator-tools-title', '.operator-session-actions']);
      await button(page, 'Chỉnh sửa tuyến').click();
      await expect(page.getByRole('combobox', { name: 'Điểm đón', exact: true })).toBeFocused();
      await button(page, 'Xong chỉnh sửa').click();
      await finish.click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await expect(button(page, 'Hủy')).toBeFocused();
      await capture(page, info, 'O2-confirm', ['.end-call-dialog', '.end-call-dialog button:focus']);
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toHaveCount(0);
      await expect(finish).toBeFocused();
      await page.setViewportSize({ width: 1200, height: 900 });
      await verifyArtwork(page.locator('.operator-call-column > .urban-map-art'));
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1200);
      await expect(page.getByRole('complementary', { name: 'Điều hướng chính' })).toBeVisible();
      await finish.click();
      await expect(button(page, 'Hủy')).toBeFocused();
      await inViewport(button(page, 'Xác nhận kết thúc'));
      await page.screenshot({ path: info.outputPath('O2-confirm-1200.png'), animations: 'disabled' });
    });
  });
}
