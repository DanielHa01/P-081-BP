import { expect, test, type Locator } from '@playwright/test';

const capture = process.env.GSM_LOGIN_EVIDENCE === '1';
test.use({ viewport: { width: 1440, height: 900 }, ...(capture ? { video: { mode: 'on', size: { width: 1440, height: 900 } } } : {}) });

const id = (suffix: number) => `00000000-0000-4000-8000-${String(suffix).padStart(12, '0')}`;

test.beforeEach(async ({ page }) => {
  await page.route('**/ready', (route) => route.fulfill({
    headers: { 'Access-Control-Allow-Origin': '*' }, json: { capabilities: { phone_auth_mode: 'EMULATOR' } },
  }));
});

test('OTP keeps a leading zero, replaces expired challenges and uses the role from getMe', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.clock.install();
  const clock = Date.now();
  const headers = {
    'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  };
  const meta = { api_version: '1.0', trace_id: id(900), server_time: new Date(clock).toISOString() };
  const token = 'synthetic-otp-session-for-test';
  let challenges = 0;
  const attempts: Array<{ challenge_id: string; code: string }> = [];
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/auth/otp/request') {
      expect(request.postDataJSON()).toEqual({ channel: 'email', email: 'qa@example.test' });
      challenges++;
      const expires = clock + (challenges === 1 ? 55_000 : 600_000);
      return route.fulfill({ headers, json: { meta, data: { challenge_id: id(challenges), expires_at: new Date(expires).toISOString(), resend_after_s: 60 } } });
    }
    if (path === '/api/v1/auth/otp/verify') {
      const body = request.postDataJSON() as { challenge_id: string; code: string };
      attempts.push(body);
      if (body.code !== '000123') return route.fulfill({ status: 401, headers, json: { meta, error: { code: 'UNAUTHORIZED' } } });
      return route.fulfill({ headers, json: { meta, data: { access_token: token, token_type: 'Bearer', expires_in: 900,
        user: { user_id: id(20), display_name: 'Tài khoản fixture', role: 'CUSTOMER' } } } });
    }
    if (path === '/api/v1/auth/me') {
      expect(request.headers().authorization).toBe(`Bearer ${token}`);
      return route.fulfill({ headers, json: { meta, data: { user_id: id(20), display_name: 'Tài khoản fixture', role: 'OPERATOR' } } });
    }
    if (path === '/api/v1/operator/handoffs') return route.fulfill({ headers, json: { meta, data: { items: [], next_cursor: null } } });
    return route.fulfill({ status: 404, headers });
  });
  await page.goto('/login');
  await expect(page.getByRole('radio', { name: 'SMS', exact: true })).toHaveCount(0);
  await page.getByLabel('Địa chỉ email', { exact: true }).fill('qa@example.test');
  await page.getByRole('button', { name: 'Nhận mã OTP' }).click();
  const code = page.getByLabel('Mã xác minh gồm 6 chữ số');
  const verify = page.getByRole('button', { name: 'Xác minh và đăng nhập' });
  await expect(code).toBeFocused();
  await code.fill('000111');
  await verify.click();
  await expect(page.getByText(/Mã không hợp lệ/)).toBeVisible();
  await expect(page.getByRole('button', { name: /Gửi lại sau/ })).toBeDisabled();
  await page.clock.fastForward(56_000);
  await expect(page.getByText(/Mã đã hết hạn/)).toBeVisible();
  await expect(verify).toBeDisabled();
  await page.clock.fastForward(6000);
  await page.getByRole('button', { name: 'Gửi lại mã' }).click();
  await expect(code).toHaveValue('');
  await code.fill('000123');
  await verify.click();
  await expect(page).toHaveURL(/\/operator\/queue$/);
  const success = page.getByText('Đăng nhập thành công', { exact: true });
  await expect(success).toHaveCount(1);
  const operatorToast = page.locator('.login-feedback-host .Toastify__toast');
  await expect(page.getByRole('status').filter({ hasText: 'Đăng nhập thành công' })).toHaveCount(1);
  await expect(operatorToast.getByRole('alert')).toHaveCount(0);
  await expect(operatorToast).toHaveAttribute('data-in', 'true');
  await expect(operatorToast).toHaveCSS('transform', 'none');
  await expect(operatorToast.locator('.Toastify__progress-bar--animated')).toHaveCSS('animation-duration', '4s');
  const operatorHeader = await page.locator('aside.sidebar').boundingBox();
  expect((await operatorToast.boundingBox())?.y).toBeGreaterThanOrEqual((operatorHeader?.y ?? 0) + (operatorHeader?.height ?? 0));
  expect(attempts).toEqual([{ challenge_id: id(1), code: '000111' }, { challenge_id: id(2), code: '000123' }]);
  const storage = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }));
  expect(storage).not.toContain(token);
  expect(storage).not.toContain('qa@example.test');
});

test('shows the server cooldown and sends only one request for rapid submits', async ({ page }) => {
  await page.clock.install();
  const headers = {
    'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Content-Type',
  };
  let requests = 0;
  await page.route('**/api/v1/auth/otp/request', (route) => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    requests++;
    return route.fulfill({ status: 429, headers, json: { error: {
      code: 'OTP_RATE_LIMITED', details: [{ field: 'retry_after_s', reason: '95' }],
    } } });
  });
  await page.goto('/login');
  await expect(page.getByRole('radio', { name: 'SMS', exact: true })).toHaveCount(0);
  const address = page.getByLabel('Địa chỉ email', { exact: true });
  await address.fill('qa@example.test');
  await expect(page.getByRole('button', { name: 'Nhận mã OTP' })).toBeEnabled();
  await page.locator('form[data-frame="A1"]').evaluate((form: HTMLFormElement) => {
    for (let attempt = 0; attempt < 4; attempt++) form.requestSubmit();
  });
  await expect(page.getByRole('alert')).toContainText('đang bị giới hạn');
  await expect(page.getByRole('button', { name: 'Gửi lại sau 2 phút' })).toBeDisabled();
  expect(requests).toBe(1);
  await page.clock.fastForward(61_000);
  await expect(page.getByRole('button', { name: /Gửi lại sau .* giây/ })).toBeDisabled();
  await address.fill('second@example.test');
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Nhận mã OTP' })).toBeEnabled();
});

test('email is the default, restores only challenge metadata, and enters the customer workspace', async ({ page }) => {
  const headers = {
    'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  };
  const clock = new Date().toISOString();
  const challengeId = id(30).replace('-4000-', '-8000-');
  const meta = { api_version: '1.0', trace_id: id(901), server_time: clock };
  const user = { user_id: id(31), display_name: 'Khách fixture', role: 'CUSTOMER' };
  let sends = 0;
  await page.route('**/ready', (route) => route.fulfill({ headers, json: { capabilities: { phone_auth_mode: 'DISABLED' } } }));
  await page.route('**/api/v1/**', (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/auth/otp/request') {
      expect(request.postDataJSON()).toEqual({ channel: 'email', email: 'rider@example.test' });
      if (++sends === 1) return route.fulfill({ status: 503, headers, json: { meta, error: { code: 'EMAIL_OTP_UNAVAILABLE' } } });
      return route.fulfill({ headers, json: { meta, data: {
        challenge_id: challengeId, expires_at: new Date(Date.now() + 180_000).toISOString(), resend_after_s: 60,
      } } });
    }
    if (path === '/api/v1/auth/otp/verify') {
      expect(request.postDataJSON()).toEqual({ challenge_id: challengeId, code: '000123' });
      return route.fulfill({ headers, json: { meta, data: {
        access_token: 'synthetic-email-session-for-test', token_type: 'Bearer', expires_in: 900, user,
      } } });
    }
    if (path === '/api/v1/auth/me') return route.fulfill({ headers, json: { meta, data: user } });
    return route.fulfill({ status: 404, headers });
  });

  await page.goto('/login');
  await expect(page.getByRole('radio', { name: 'Email' })).toBeChecked();
  await expect(page.getByText('SMS chưa mở')).toHaveCount(0);
  await expect(page.getByRole('radio', { name: 'SMS', exact: true })).toHaveCount(0);
  await page.getByLabel('Địa chỉ email').fill('rider@example.test');
  await page.getByRole('button', { name: 'Nhận mã OTP' }).click();
  await expect(page.getByRole('alert')).toContainText('Dịch vụ mã qua email đang gián đoạn');
  await page.getByRole('button', { name: 'Nhận mã OTP' }).click();
  const code = page.getByLabel('Mã xác minh gồm 6 chữ số');
  await expect(code).toBeFocused();
  await code.fill('111111');
  const saved = await page.evaluate(() => JSON.parse(sessionStorage.getItem('gsm08.login.otp') ?? '{}'));
  expect(saved).toEqual({ id: challengeId, expiresAt: expect.any(Number), resendAt: expect.any(Number), channel: 'email' });
  await page.reload();
  await expect(code).toHaveValue('');
  await expect(page.getByText('Đã gửi mã')).toBeVisible();
  await code.focus();
  await page.keyboard.insertText('000 123');
  await expect(code).toHaveValue('000123');
  await page.getByRole('button', { name: 'Xác minh và đăng nhập' }).click();
  await expect(page).toHaveURL(/\/customer\//);
  expect(await page.evaluate(() => sessionStorage.getItem('gsm08.login.otp'))).toBeNull();
});

test('desktop email focus, send feedback, paste and one success after the session is established', async ({ page }, testInfo) => {
  const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
  const meta = { api_version: '1.0', trace_id: id(902), server_time: new Date().toISOString() };
  const user = { user_id: id(42), display_name: 'Khách QA', role: 'CUSTOMER' };
  const token = 'synthetic-review-session';
  let sends = 0, verifications = 0;
  let finishSend: () => void = () => {};
  const sendGate = new Promise<void>((resolve) => { finishSend = resolve; });
  let finishProfile: () => void = () => {};
  const profileGate = new Promise<void>((resolve) => { finishProfile = resolve; });

  await page.addInitScript(() => {
    const query = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = (permission) => permission.name === 'geolocation'
      ? Promise.resolve(Object.assign(new EventTarget(), { state: 'denied', name: 'geolocation', onchange: null }) as PermissionStatus)
      : query(permission);
  });

  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    if (path === '/api/v1/auth/otp/request') {
      expect(request.postDataJSON()).toEqual({ channel: 'email', email: 'qa@example.test' });
      sends++;
      await sendGate;
      return route.fulfill({ headers, json: { meta, data: {
        challenge_id: id(41), expires_at: new Date(Date.now() + 180_000).toISOString(), resend_after_s: 60,
      } } });
    }
    if (path === '/api/v1/auth/otp/verify') {
      expect(request.postDataJSON()).toEqual({ challenge_id: id(41), code: '000123' });
      verifications++;
      return route.fulfill({ headers, json: { meta, data: {
        access_token: token, token_type: 'Bearer', expires_in: 900, user,
      } } });
    }
    if (path === '/api/v1/auth/me') {
      expect(request.headers().authorization).toBe(`Bearer ${token}`);
      await profileGate;
      return route.fulfill({ headers, json: { meta, data: user } });
    }
    return route.fulfill({ status: 404, headers });
  });

  await page.goto('/login');
  const email = page.getByLabel('Địa chỉ email');
  const send = page.getByRole('button', { name: 'Nhận mã OTP' });
  const form = page.locator('.phone-auth-form');
  const card = page.getByRole('region', { name: 'Đăng nhập' });
  const light = page.getByRole('button', { name: 'Sáng', exact: true });
  const dark = page.getByRole('button', { name: 'Tối', exact: true });
  const screenshot = async (filename: string) => {
    if (!capture) return;
    await page.evaluate(() => document.fonts.ready);
    await expect(card).toHaveCSS('transform', 'none');
    await expect(page.locator('.auth-intro')).toHaveCSS('transform', 'none');
    await expect(page.locator('.auth-step-heading:not([data-exiting])')).toHaveCSS('transform', 'none');
    await page.screenshot({ path: testInfo.outputPath(filename),
      style: '.skip-link:not(:focus), .login-feedback-host { visibility: hidden; }' });
  };

  await expect(email).toBeVisible();
  await expect(send).toBeDisabled();
  await screenshot('a1-light.png');
  await dark.click();
  await expect(dark).toHaveAttribute('aria-pressed', 'true');
  await screenshot('a1-dark.png');
  await light.click();
  await email.fill('qa@');
  await email.press('Tab');
  await expect(email).toHaveAttribute('aria-invalid', 'true');
  await expect(email).toHaveAccessibleDescription('Kiểm tra lại địa chỉ email.');
  await expect(page.getByRole('alert')).toHaveCount(1);
  await email.focus();
  if (capture) await page.waitForTimeout(350);
  await email.fill('qa@example.test');
  await expect(email).not.toHaveAttribute('aria-invalid', 'true');
  const start = await card.boundingBox();
  const sendControl = await send.boundingBox();
  await email.press('Enter');

  const code = page.getByLabel('Mã xác minh gồm 6 chữ số');
  const sent = page.getByText('Đã gửi mã OTP.', { exact: true });
  await expect(page.getByRole('button', { name: 'Đang gửi mã…' })).toBeDisabled();
  await expect(sent).toHaveCount(0);
  if (capture) await page.waitForTimeout(450);
  finishSend();
  await expect(form).toHaveAttribute('data-frame', 'A2');
  await expect(code).toBeFocused();
  await expect(sent).toHaveCount(1);
  await expect(sent).toBeVisible();
  const next = await card.boundingBox();
  const verifyControl = await page.getByRole('button', { name: 'Xác minh và đăng nhập' }).boundingBox();
  expect(next?.y).toBe(start?.y);
  expect(Math.abs((next?.height ?? 0) - (start?.height ?? 0))).toBeLessThanOrEqual(1);
  expect(verifyControl?.y).toBe(sendControl?.y);
  const toast = page.locator('.login-feedback-host .Toastify__toast');
  const toastHost = page.locator('.login-feedback-host');
  const loginHeader = await page.locator('.product-topbar').boundingBox();
  expect((await toastHost.boundingBox())?.y).toBe((loginHeader?.y ?? 0) + (loginHeader?.height ?? 0));
  await expect(toastHost).toHaveCSS('overflow', 'clip');
  await expect(toast).toHaveCSS('font-size', '18px');
  await expect(toast.locator('.Toastify__progress-bar--animated')).toHaveCSS('background-image', /linear-gradient/);
  await expect(toast).toHaveCSS('animation-name', 'none');
  const sentBounds = await toast.boundingBox();
  async function recordToast(name: string, header: Locator, loginCard?: Locator) {
    if (!capture) return;
    await testInfo.attach(`${name}-geometry`, {
      body: JSON.stringify({ header: await header.boundingBox(), toast: await toast.boundingBox(), card: await loginCard?.boundingBox() }, null, 2),
      contentType: 'application/json',
    });
    await page.screenshot({ path: testInfo.outputPath(`${name}.png`) });
  }
  expect(Math.abs((sentBounds?.x ?? 0) + (sentBounds?.width ?? 0) / 2 - 720)).toBeLessThanOrEqual(1);
  expect((sentBounds?.y ?? 0) + (sentBounds?.height ?? 0)).toBeLessThan(next?.y ?? 0);
  await recordToast('toast-sent-light', page.locator('.product-topbar'), card);
  if (capture) await page.waitForTimeout(400);
  await screenshot('a2-light.png');
  await dark.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(card).toHaveCSS('transform', 'none');
  const darkSentBounds = await toast.boundingBox();
  expect(darkSentBounds).not.toBeNull();
  expect(darkSentBounds!.y + darkSentBounds!.height).toBeLessThan((await card.boundingBox())!.y);
  await recordToast('toast-sent-dark', page.locator('.product-topbar'), card);
  await code.focus();
  await screenshot('a2-dark.png');
  await light.click();

  await code.focus();
  await code.pressSequentially('000124');
  await code.press('ArrowLeft');
  await code.press('Backspace');
  await expect(code).toHaveValue('00014');
  await code.evaluate((input) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData('text/plain', '000 123');
    input.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }));
  });
  await expect(code).toHaveValue('000123');
  await form.evaluate((element: HTMLFormElement) => { element.requestSubmit(); element.requestSubmit(); });
  await expect(page.getByRole('button', { name: 'Đang xác minh…' })).toBeDisabled();
  const success = page.getByText('Đăng nhập thành công', { exact: true });
  await expect(success).toHaveCount(0);
  if (capture) await page.waitForTimeout(450);
  finishProfile();
  await expect(page).toHaveURL(/\/customer\/call$/);
  await expect(success).toHaveCount(1);
  await expect(success).toBeVisible();
  await expect(toast).toHaveCount(1);
  await expect(page.getByRole('status').filter({ hasText: 'Đăng nhập thành công' })).toHaveCount(1);
  await expect(toast.getByRole('alert')).toHaveCount(0);
  const workspaceHeader = page.locator('aside.sidebar');
  const workspaceHeaderBounds = await workspaceHeader.boundingBox();
  expect((await toastHost.boundingBox())?.y).toBe((workspaceHeaderBounds?.y ?? 0) + (workspaceHeaderBounds?.height ?? 0));
  if (capture) {
    await recordToast('toast-success-light', workspaceHeader);
  }
  await dark.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await recordToast('toast-success-dark', workspaceHeader);
  await expect(toast).toHaveCount(0, { timeout: 6500 });
  expect(await workspaceHeader.boundingBox()).toEqual(workspaceHeaderBounds);
  await expect(sent).toHaveCount(0);
  expect(sends).toBe(1);
  expect(verifications).toBe(1);
  await page.setViewportSize({ width: 1024, height: 900 });
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByText('Đăng xuất thành công', { exact: true })).toBeVisible();
  await expect(card).toHaveCSS('transform', 'none');
  const narrowToast = await toast.boundingBox();
  const narrowCard = await card.boundingBox();
  const narrowHeader = await page.locator('.product-topbar').boundingBox();
  expect(narrowToast!.x).toBeGreaterThanOrEqual(16);
  expect(narrowToast!.x + narrowToast!.width).toBeLessThanOrEqual(1008);
  expect(narrowToast!.y).toBeGreaterThan(narrowHeader!.y + narrowHeader!.height);
  expect(narrowToast!.y + narrowToast!.height).toBeLessThan(narrowCard!.y);
  await recordToast('toast-logout-dark-1024', page.locator('.product-topbar'), card);
  if (capture) await page.waitForTimeout(300);
});
