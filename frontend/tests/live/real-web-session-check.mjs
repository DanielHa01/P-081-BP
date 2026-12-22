// Invoked by pytest with an isolated, local HTTP or HTTPS fixture stack.
import assert from 'node:assert/strict';
import { chromium, request } from 'playwright';
import { checkAccountProfile } from './account-profile-check.mjs';

const origin = process.env.GSM_TEST_WEB_UI;
const api = process.env.GSM_TEST_WEB_API;
const pin = process.env.GSM_TEST_WEB_PIN;
const session = '/api/v1/auth/session';
const profile = '/api/v1/auth/profile';
let stage = 'startup';

const browser = await chromium.launch({ args: pin ? [`--ignore-certificate-errors-spki-list=${pin}`] : [] });
const fixture = await request.newContext({ baseURL: api, ignoreHTTPSErrors: !!pin });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
const page = await context.newPage();
page.setDefaultTimeout(12000);
const authResponses = [];
page.on('response', (response) => {
  const path = new URL(response.url()).pathname;
  if (path.startsWith('/api/v1/auth')) authResponses.push(`${response.request().method()} ${path} ${response.status()}`);
});

async function login(scenario, path) {
  stage = `${scenario} login page`;
  await page.goto(`${origin}/login`);
  await page.getByLabel('Địa chỉ email').waitFor();
  assert.equal(await page.getByRole('radio', { name: 'SMS', exact: true }).count(), 0);
  stage = `${scenario} fills email`;
  const email = page.getByLabel('Địa chỉ email');
  await email.fill(`web-${scenario}@example.test`);
  stage = `${scenario} clicks send`;
  await page.getByRole('button', { name: 'Nhận mã OTP' }).click();
  stage = `${scenario} waits for OTP field`;
  await page.locator('#login-otp').waitFor();
  stage = `${scenario} verifies OTP`;
  const otp = await fixture.get(`/fixture/code/${scenario}`);
  assert.equal(otp.status(), 200);
  await page.locator('#login-otp').fill(await otp.json());
  const verified = page.waitForResponse(r => r.url().endsWith('/api/v1/auth/otp/verify') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Xác minh và đăng nhập' }).click();
  stage = `${scenario} enters workspace`;
  await page.waitForURL(`${origin}${path}`);
  const storedCookie = (await context.cookies()).find((item) => item.name.endsWith('_session'));
  assert(storedCookie, 'browser did not store session');
  assert.equal(storedCookie.httpOnly, true);
  assert.equal(storedCookie.secure, Boolean(pin));
  assert.equal(storedCookie.sameSite, 'Strict');
  assert.equal(storedCookie.path, pin ? '/' : '/api/v1/auth');
  const lifetime = path.startsWith('/operator') ? 43_200 : 604_800;
  const remaining = storedCookie.expires - Date.now() / 1000;
  assert(remaining > lifetime - 30 && remaining <= lifetime + 2, 'unexpected browser cookie lifetime');
  const result = await verified;
  assert.equal(result.status(), 200);
  return (await result.json()).data.user.user_id;
}

async function reloadTo(path, label) {
  stage = label;
  await page.reload();
  await page.waitForURL(`${origin}${path}`);
  if (path === '/login') await page.getByLabel('Địa chỉ email').waitFor();
  else if (path.startsWith('/customer')) await page.getByRole('button', { name: 'Bắt đầu cuộc gọi' }).waitFor();
  else if (path === '/operator/queue') await page.getByRole('heading', { name: /hàng chờ/i }).waitFor();
}

async function update(action, scenario) {
  assert.equal((await fixture.post(`/fixture/${action}/${scenario}`)).status(), 204);
}

async function signOut() {
  const logout = page.waitForResponse(r => r.url().endsWith(session) && r.request().method() === 'DELETE');
  await page.getByText('Tài khoản', { exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất' }).click();
  assert.equal((await logout).status(), 204);
  await page.waitForURL(`${origin}/login`);
  assert(!(await context.cookies()).some(item => item.name.endsWith('_session')));
}

async function checkProfileIdentity(email, expectedId, expectedName) {
  await page.locator('.account-menu summary').click();
  const response = page.waitForResponse(r => r.url().endsWith(profile) && r.request().method() === 'GET');
  await page.getByRole('button', { name: 'Thông tin cá nhân' }).click();
  const result = await response;
  assert.equal(result.status(), 200);
  const { data } = await result.json();
  assert.equal(data.user.user_id, expectedId);
  assert.equal(data.email, email);
  assert.equal(data.user.display_name, expectedName);
  const dialog = page.getByRole('dialog', { name: 'Thông tin cá nhân' });
  await dialog.getByText(email, { exact: true }).waitFor();
  assert.equal(await dialog.getByRole('textbox').count(), 1);
  await dialog.getByRole('button', { name: 'Đóng thông tin cá nhân' }).click();
  return data;
}

try {
  const customerId = await login('customer', '/customer/call');
  await reloadTo('/customer/call', 'customer survives reload');
  stage = 'customer edits profile and opens trip history';
  await checkAccountProfile(page, reloadTo, available => update(available ? 'profile-restored' : 'profile-missing', 'customer'));
  stage = 'logout';
  await signOut();
  await page.goto(`${origin}/customer/call`);
  await reloadTo('/login', 'logout survives reload');

  const otherId = await login('other', '/customer/call');
  assert.notEqual(otherId, customerId);
  const other = await checkProfileIdentity('web-other@example.test', otherId, 'Khách hàng');
  assert.equal(other.user.avatar_url, undefined);
  assert.equal(other.booked_trip_count, 0);
  await signOut();
  await update('clear-cooldown', 'customer');
  assert.equal(await login('customer', '/customer/call'), customerId);
  const returning = await checkProfileIdentity('web-customer@example.test', customerId, 'Minh An');
  assert.match(returning.user.avatar_url, /\/profiles\/avatar\.webp$/);
  await signOut();

  const operatorId = await login('operator', '/operator/queue');
  await reloadTo('/operator/queue', 'operator survives reload');
  assert.equal((await checkProfileIdentity('web-operator@example.test', operatorId, 'Test operator')).booked_trip_count, null);
  stage = 'operator refreshes JWT in an open workspace after sleep';
  const beforeRenewal = (await context.cookies()).find(item => item.name.endsWith('_session')).expires;
  await page.evaluate(() => {
    const realNow = Date.now;
    Date.now = () => realNow() + 16 * 60 * 1000;
  });
  const renew = page.waitForResponse(r => r.url().endsWith(session) && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Tải lại hàng chờ' }).click();
  assert.equal((await renew).status(), 200);
  assert.equal((await context.cookies()).find(item => item.name.endsWith('_session')).expires, beforeRenewal);
  assert.equal(new URL(page.url()).pathname, '/operator/queue');
  await update('demote', 'operator');
  await reloadTo('/forbidden', 'new role loses operator workspace');
  await page.goto(origin);
  await page.waitForURL(`${origin}/customer/call`);

  await login('expiry', '/customer/call');
  await update('expire', 'expiry');
  await reloadTo('/login', 'expired session cannot restore');

  await login('lock', '/customer/call');
  await update('disable', 'lock');
  await reloadTo('/login', 'disabled account cannot restore');
  await update('enable', 'lock');
  await page.goto(`${origin}/customer/call`);
  await reloadTo('/login', 'unlock does not revive session');
  console.log('CUSTOMER/OPERATOR reload, logout, expiry, lock/unlock, role change, SMS gate PASS');
} catch (error) {
  // Only report the scenario and error class. Playwright traces and request bodies can contain credentials.
  console.error(`Browser session check failed at ${stage}: ${error.name}`);
  console.error(authResponses.slice(-8).join('\n'));
  process.exitCode = 1;
} finally {
  await fixture.dispose();
  await browser.close();
}
