import { expect, test } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };

type Json = Record<string, unknown>;
const fixture = (name: string) => structuredClone(examples.fixtures.find((item) => item.name === name)!.value) as { data: Json; meta: Json };

test('a customer waiting past 100 seconds sees claim after reconnect, handles a withdraw race and resumes AI', async ({ page, context }) => {
  const { data: call, meta } = fixture('03_call_snapshot');
  const { data: ticket } = fixture('17_handoff');
  ticket.call_session_id = call.call_session_id;
  let ticketId = String(ticket.handoff_request_id);
  let created = 0;
  const headers = {
    'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
    'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  };
  let reads = 0;
  let inFlight = 0;
  let maxInFlight = 0;
  let withdrawals = 0;
  let delayRead: Promise<void> | undefined;
  let releaseRead: (() => void) | undefined;
  function claim() {
    ticket.status = 'CLAIMED';
    ticket.operator_id = '00000000-0000-4000-8000-000000000002';
    ticket.claimed_at = new Date().toISOString();
    call.status = 'HUMAN_ACTIVE';
  }
  await page.clock.install();
  await page.route('http://localhost:8000/api/v1/**', async (route) => {
    const request = route.request();
    if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname;
    const send = (data: Json, status = 200) => route.fulfill({ status, headers, json: { data, meta } });
    if (path.endsWith('/auth/login')) return send({
      access_token: 'synthetic-handoff-only', token_type: 'Bearer', expires_in: 900,
      user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách kiểm thử', role: 'CUSTOMER' },
    });
    if (path.endsWith('/handoffs') && request.method() === 'POST') {
      if (created++) ticketId = '00000000-0000-4000-8000-000000000099';
      ticket.handoff_request_id = ticketId;
      ticket.status = 'WAITING'; ticket.operator_id = null; ticket.claimed_at = null; ticket.resolved_at = null;
      call.status = 'WAITING_HUMAN';
      return send(ticket);
    }
    if (path.endsWith('/withdraw')) {
      withdrawals++;
      claim();
      return route.fulfill({ status: 409, headers, json: { error: { code: 'HANDOFF_NOT_WAITING', message: 'Already claimed' }, meta } });
    }
    if (path.endsWith('/voice-invitations/answer')) {
      ticket.voice_invitation = request.postDataJSON();
      return send(ticket.voice_invitation as Json);
    }
    if (path.endsWith('/handoffs/' + ticketId)) {
      reads++;
      inFlight++;
      maxInFlight = Math.max(maxInFlight, inFlight);
      const snapshot = structuredClone(ticket);
      await delayRead;
      inFlight--;
      return send(snapshot);
    }
    if (path.endsWith('/calls') || path.endsWith(String(call.call_session_id))) return send(call);
    return route.fulfill({ status: 404, headers, json: { error: { code: 'NOT_FOUND' }, meta } });
  });
  await page.goto('/dev/login');
  await page.getByLabel('Email').fill('customer@example.test');
  await page.getByLabel('Mật khẩu').fill('synthetic-password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).click();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ', exact: true }).click();
  const withdraw = page.getByRole('button', { name: 'Rút yêu cầu hỗ trợ' });
  await expect(withdraw).toBeVisible();
  const waiting = page.getByRole('region', { name: 'Đang chờ nhân viên hỗ trợ' });
  await expect(waiting.getByText('Chưa có thông tin')).toHaveCount(2);
  await expect(waiting.getByText('Ngữ cảnh đã gửi')).toBeVisible();
  await expect(waiting.getByRole('progressbar')).toHaveCount(0);
  const details = page.locator('.context-details');
  const summary = details.locator('summary');
  await expect(details).toHaveJSProperty('open', true);
  await expect(details.getByText('Điểm đón')).toBeVisible();
  await summary.press('Enter');
  await expect(details).toHaveJSProperty('open', false);
  for (let tick = 1; tick <= 8; tick++) {
    await page.clock.fastForward(31_000);
    await expect.poll(() => reads).toBeGreaterThanOrEqual(tick);
  }
  expect(maxInFlight).toBe(1);
  await expect(details).toHaveJSProperty('open', false);
  await summary.press('Enter');
  await expect(details.getByText('Điểm đón')).toBeVisible();
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { value: true, configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  const beforeHiding = reads;
  await page.clock.fastForward(60_000);
  expect(reads).toBe(beforeHiding);
  await page.evaluate(() => {
    Reflect.deleteProperty(document, 'hidden');
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await expect.poll(() => reads).toBe(beforeHiding + 1);
  await context.setOffline(true);
  await expect(page.getByText(/Bạn đang ngoại tuyến/)).toBeVisible();
  const before = reads;
  await page.clock.fastForward(60_000);
  expect(reads).toBe(before);
  claim();
  await context.setOffline(false);
  await expect(page.getByRole('heading', { name: 'Nhân viên đã tiếp nhận' })).toBeVisible();
  await expect(withdraw).toHaveCount(0);
  const invitation = page.getByRole('region', { name: 'Lời mời trao đổi với nhân viên' });
  await expect(invitation).toHaveCount(0);
  ticket.voice_invitation = { invitation_id: '00000000-0000-4000-8000-000000000042', status: 'PENDING' };
  await page.getByRole('button', { name: 'Cập nhật trạng thái' }).click();
  await expect(invitation.getByRole('button', { name: 'Chấp nhận' })).toBeDisabled();
  await invitation.getByRole('button', { name: 'Từ chối' }).click();
  await expect(invitation).toHaveCount(0);
  const unread = page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ, 1 lời mời' });
  await expect(unread).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Xem lời mời' })).toHaveCount(0);
  expect(ticket.status).toBe('CLAIMED');
  expect(withdrawals).toBe(0);
  const claimed = structuredClone(ticket);
  Object.assign(ticket, { status: 'WAITING', operator_id: null, claimed_at: null });
  const staleRead = reads;
  await page.getByRole('button', { name: 'Cập nhật trạng thái' }).click();
  await expect.poll(() => reads).toBeGreaterThan(staleRead);
  await expect(page.getByRole('button', { name: 'Cập nhật trạng thái' })).toBeEnabled();
  await expect(page.getByRole('heading', { name: 'Nhân viên đã tiếp nhận' })).toBeVisible();
  Object.assign(ticket, claimed);

  ticket.status = 'RESOLVED'; ticket.resolved_at = new Date().toISOString(); call.status = 'ACTIVE';
  await page.getByRole('button', { name: 'Cập nhật trạng thái' }).click();
  await expect(page.getByRole('heading', { name: 'Trợ lý đặt xe' })).toBeVisible();
  await page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ', exact: true }).click();
  await expect(withdraw).toBeVisible();
  // An old read can return WAITING after the withdrawal loses to a claim.
  delayRead = new Promise<void>((resolve) => { releaseRead = resolve; });
  await page.clock.fastForward(31_000);
  await expect.poll(() => inFlight).toBe(1);
  const firstRead = reads;
  const refresh = page.getByRole('button', { name: 'Cập nhật trạng thái' });
  await refresh.click();
  await expect(refresh).toBeDisabled();
  await expect(refresh).toHaveText('Đang cập nhật…');
  expect(reads).toBe(firstRead);
  await withdraw.dblclick({ delay: 30 }).catch(() => {});
  await expect.poll(() => withdrawals).toBe(1);
  delayRead = undefined;
  releaseRead?.();
  await expect(page.getByRole('heading', { name: 'Nhân viên đã tiếp nhận' })).toBeVisible();
  await expect(withdraw).toHaveCount(0);
  expect(maxInFlight).toBe(1);
});

for (const status of [409, 500]) {
  test(`Gọi trợ lý returns home after handoff failure is confirmed (HTTP ${status})`, async ({ page }) => {
    const { data: call, meta } = fixture('03_call_snapshot');
    let supportKey: string | undefined;
    let checks = 0;
    let ends = 0;
    const headers = {
      'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    };
    await page.route('http://localhost:8000/api/v1/**', async (route) => {
      const request = route.request();
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
      const url = new URL(request.url());
      const send = (data: Json, httpStatus = 200) => route.fulfill({ status: httpStatus, headers, json: { data, meta } });
      if (url.pathname.endsWith('/auth/login')) return send({
        access_token: 'synthetic-handoff-only', token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách kiểm thử', role: 'CUSTOMER' },
      });
      if (url.pathname.endsWith('/handoffs') && request.method() === 'POST') {
        supportKey = request.headers()['idempotency-key'];
        return route.fulfill({ status, headers, json: { error: { code: status === 409 ? 'STALE_CONTEXT' : 'INTERNAL_ERROR' }, meta } });
      }
      if (url.pathname.endsWith('/operations/' + supportKey)) {
        expect(url.searchParams.get('operation')).toBe('CREATE_HANDOFF');
        checks++;
        return send({ kind: 'OPERATION', idempotency_key: supportKey, operation: 'CREATE_HANDOFF', status: 'FAILED',
          resource_type: null, resource_id: null, resource_url: null, original_http_status: 500, retry_after_s: 0 });
      }
      if (url.pathname.endsWith('/end')) {
        ends++;
        return send({ ...call, status: 'ENDED' });
      }
      if (url.pathname.endsWith('/calls') || url.pathname.endsWith(String(call.call_session_id))) return send(call);
      return route.fulfill({ status: 404, headers });
    });
    await page.goto('/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    await page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true }).click();
    const support = page.getByRole('button', { name: 'Gặp nhân viên hỗ trợ' });
    await support.click();
    const home = page.getByRole('link', { name: 'Gọi trợ lý', exact: true });
    if (status === 500) {
      await expect(page.getByText(/Chưa xác định được yêu cầu hỗ trợ/)).toBeVisible();
      await home.click();
      const reconcile = page.getByRole('dialog', { name: 'Đang kiểm tra yêu cầu' });
      await expect(reconcile).toBeVisible();
      expect(ends).toBe(0);
      await reconcile.getByRole('button', { name: 'Kiểm tra kết quả' }).click();
      await expect(reconcile).toHaveCount(0);
      await expect(page.getByRole('alert')).toHaveText('Yêu cầu hỗ trợ đã thất bại.');
      expect(checks).toBe(1);
    } else {
      await expect(page.getByText(/Không gửi được yêu cầu hỗ trợ/)).toBeVisible();
      await expect(support).toBeEnabled();
      expect(checks).toBe(0);
    }
    await home.click();
    await expect(page.locator('[data-frame="C1"]')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Bắt đầu cuộc gọi', exact: true })).toBeFocused();
    expect(ends).toBe(1);
  });
}
