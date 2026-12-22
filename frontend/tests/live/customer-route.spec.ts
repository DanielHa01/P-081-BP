import { expect, test } from '@playwright/test';
import examples from '../../../docs/contracts/reference/examples.json' with { type: 'json' };
import { applyRouteDraft, storeAddressCandidates } from '../route-draft-fixture';

type Json = Record<string, unknown>;
const fixture = (name: string) => structuredClone(examples.fixtures.find((entry) => entry.name === name)!.value) as { data: Json; meta: Json };

for (const slot of ['PICKUP', 'DROPOFF'] as const) {
  test(`C3 ${slot} explains foreign addresses and retries a confirmed route without reconfirming`, async ({ page }) => {
    const { data: call, meta } = fixture('03_call_snapshot');
    const callId = String(call.call_session_id);
    const state = call.state_snapshot as Json;
    const name = slot === 'PICKUP' ? 'Điểm đón' : 'Điểm đến';
    const changed = slot === 'PICKUP' ? 'pickup' : 'dropoff';
    const fixed = slot === 'PICKUP' ? 'dropoff' : 'pickup';
    const route = state.route as Record<'pickup' | 'dropoff', Json>;
    const target = { ...route[changed], place_ref: 'vietmap:qa-local', display_address: 'Địa danh công cộng trong vùng' };
    const replacement = { ...target, place_ref: 'vietmap:qa-replacement', display_address: 'Địa danh công cộng khác' };
    const fixedPoint = { ...route[fixed], ...(fixed === 'pickup' ? { source: 'DEVICE_LOCATION' } : {}) };
    const newCandidateId = crypto.randomUUID();
    const replacedCandidateId = crypto.randomUUID();
    const expiresAt = new Date(Date.now() + 300_000).toISOString();
    const candidates = (items: Json[]) => ({ candidate_set_id: crypto.randomUUID(), expires_at: expiresAt, candidates: items });
    state.route = { [changed]: null, [fixed]: fixedPoint, confirmed: false, confirmed_context_revision: null };
    state.candidate_sets = { [changed]: null, [fixed]: null };
    state.fallback = { manual_input_allowed: true, manual_input_policy: 'NONVOICE_PILOT', retry_count: 0 };
    const user = { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Khách test', role: 'CUSTOMER' };
    const headers = { 'Access-Control-Allow-Origin': 'http://127.0.0.1:5174',
      'Access-Control-Allow-Headers': 'Authorization, Content-Type, Idempotency-Key',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    const searches: Json[] = [], drafts: Json[] = [], confirmations: Json[] = [], quoteRequests: Json[] = [];
    const previews: Json[] = [];
    let releaseResolution!: () => void;
    const resolution = new Promise<void>(resolve => { releaseResolution = resolve; });
    let releaseStaleError!: () => void;
    const staleError = new Promise<void>(resolve => { releaseStaleError = resolve; });
    let previewFails = true;
    let bookings = 0;
    await page.addInitScript(({ userId, id }) => sessionStorage.setItem('gsm08:pickup-call:' + userId, id),
      { userId: user.user_id, id: callId });
    await page.route('http://localhost:8000/**', async (requestRoute) => {
      const request = requestRoute.request();
      if (request.method() === 'OPTIONS') return requestRoute.fulfill({ status: 204, headers });
      const path = new URL(request.url()).pathname;
      const body = request.postDataJSON() as Json;
      const send = (data: Json) => requestRoute.fulfill({ headers, json: { data, meta } });
      const fail = (status: number, code: string) => requestRoute.fulfill({ status, headers,
        json: { error: { code, message: 'Synthetic C3 response', retryable: status === 503,
          recovery_action: status === 503 ? 'RETRY' : 'CLARIFY', details: [] }, meta } });
      if (path.endsWith('/auth/login')) return send({ access_token: 'synthetic-c3-token-for-testing', token_type: 'Bearer', expires_in: 900, user });
      if (path.endsWith('/auth/me')) return send(user);
      if (path.endsWith('/' + callId)) return send(call);
      if (path.endsWith('/address-suggestions')) {
        if (body.query === 'Địa danh mới') return send({ suggestions: [
          { label: replacement.display_address, place_ref: replacement.place_ref, resolve_token: 'qa-replacement' },
        ] });
        return send({ suggestions: [
          { label: 'Địa danh ngoài vùng', place_ref: 'vietmap:qa-out', resolve_token: 'qa-outside' },
          { label: target.display_address, place_ref: target.place_ref, resolve_token: 'qa-local' },
        ] });
      }
      if (path.endsWith('/address-candidates')) {
        searches.push(body);
        if (body.expected_context_revision !== call.context_revision) return fail(409, 'STALE_CONTEXT');
        if (body.suggestion_token === 'qa-outside' || body.query === 'địa chỉ nước ngoài') return fail(422, 'OUTSIDE_VIETNAM');
        if (body.query === 'vùng dịch vụ cũ') return fail(422, 'OUTSIDE_SERVICE_AREA');
        if (body.query === 'thiếu tọa độ') return fail(422, 'LOCATION_UNVERIFIED');
        if (body.query === 'gợi ý hết hạn') return fail(409, 'CANDIDATE_INVALID');
        if (body.query === 'provider lỗi') return fail(503, 'PROVIDER_TIMEOUT');
        if (body.query === 'kết quả cũ đến muộn') {
          await staleError;
          return fail(422, 'OUTSIDE_VIETNAM');
        }
        const replacing = body.suggestion_token === 'qa-replacement';
        if (!replacing) await resolution;
        const address = replacing ? replacement : target;
        const result = { call_session_id: callId, context_revision: Number(call.context_revision) + 1,
          slot, ...candidates([{ candidate_id: replacing ? newCandidateId : replacedCandidateId, address, label: address.display_address }]) };
        storeAddressCandidates(call, result);
        return send(result);
      }
      if (path.endsWith('/route-draft')) {
        drafts.push(body);
        return send(applyRouteDraft(call, body));
      }
      if (path.endsWith('/route-preview')) {
        const bike = body.vehicle_category === 'MOTORBIKE';
        previews.push(body);
        if (bike && previewFails) return fail(503, 'PROVIDER_TIMEOUT');
        return send({ call_session_id: callId, context_revision: body.expected_context_revision, vehicle_category: body.vehicle_category,
          route: { provider: 'VIETMAP', travel_mode: bike ? 'TWO_WHEELER' : 'DRIVE', distance_m: bike ? 1300 : 1400, duration_s: 300 },
          map_route: { provider: 'VIETMAP', profile: bike ? 'vietmap/motorcycle' : 'vietmap/car', expires_at: expiresAt,
            geometry: { type: 'LineString', coordinates: [[105.95, 21], [105.96, 21]] }, warnings: [] } });
      }
      if (path.endsWith('/route-confirmations')) {
        confirmations.push(body);
        if (confirmations.length > 1) return fail(409, 'CANDIDATE_INVALID');
        call.context_revision = Number(call.context_revision) + 1;
        Object.assign(state.route as Json, { confirmed: true, confirmed_context_revision: call.context_revision });
        return send(call);
      }
      if (path.endsWith('/quotes')) {
        quoteRequests.push(body);
        if (quoteRequests.length === 1) return fail(503, 'PROVIDER_TIMEOUT');
        return send({ ...fixture('07_quote_response').data, context_revision: call.context_revision, expires_at: expiresAt });
      }
      if (path.endsWith('/bookings') && request.method() === 'POST') bookings += 1;
      return fail(404, 'NOT_FOUND');
    });
    await page.goto('/dev/login');
    await page.getByLabel('Email').fill('customer@example.test');
    await page.getByLabel('Mật khẩu').fill('synthetic-password');
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
    const manual = page.getByRole('button', { name: 'Nhập bằng tay', exact: true });
    await manual.click();
    const field = page.getByRole('combobox', { name, exact: true });
    const opposite = page.getByRole('combobox', { name: slot === 'PICKUP' ? 'Điểm đến' : 'Điểm đón', exact: true });
    await expect(opposite).toHaveValue(String(fixedPoint.display_address));
    await expect(page.getByTitle((fixed === 'pickup' ? 'Điểm đón' : 'Điểm đến') + ' đã chọn')).toBeVisible();
    if (slot === 'PICKUP') {
      await field.fill('phố cổ');
      const outside = page.getByRole('option', { name: 'Địa danh ngoài vùng', exact: true });
      await outside.evaluate((element: HTMLElement) => { element.click(); element.click(); });
    } else {
      await field.fill('địa chỉ nước ngoài');
      await field.press('Enter');
    }
    await expect(page.getByRole('alert')).toContainText(name + ' nằm ngoài Việt Nam.');
    await expect(page.locator('.call-toast').getByText(name + ' nằm ngoài Việt Nam. Vui lòng chọn địa chỉ khác.', { exact: true })).toHaveCount(1);
    expect(searches).toHaveLength(1);
    expect(drafts).toHaveLength(0);

    for (const [query, message] of [
      ['vùng dịch vụ cũ', name + ' nằm ngoài vùng phục vụ hiện tại. Vui lòng chọn địa chỉ khác.'],
      ['thiếu tọa độ', 'Chưa xác minh được vị trí. Hãy chọn một địa chỉ cụ thể hơn.'],
      ['gợi ý hết hạn', 'Gợi ý địa chỉ đã hết hạn hoặc thay đổi. Hãy tìm lại rồi chọn kết quả.'],
      ['provider lỗi', 'Dịch vụ tra địa chỉ đang gián đoạn. Hãy thử lại.'],
    ]) {
      await field.fill(query);
      await field.press('Enter');
      await expect(page.getByRole('alert')).toHaveText(message);
      await expect(page.locator('.call-toast').getByText(message, { exact: true })).toHaveCount(1);
      await expect(opposite).toHaveValue(String(fixedPoint.display_address));
    }
    await field.fill('kết quả cũ đến muộn');
    await field.press('Enter');
    await expect.poll(() => searches.at(-1)?.query).toBe('kết quả cũ đến muộn');
    await field.fill('phố cổ');
    releaseStaleError();
    await expect(page.getByText('Đang xác minh địa chỉ…', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(page.locator('.call-toast').getByText(name + ' nằm ngoài Việt Nam. Vui lòng chọn địa chỉ khác.', { exact: true })).toHaveCount(0);
    searches.splice(1);
    const local = page.getByRole('option', { name: String(target.display_address), exact: true });
    await expect(local).toBeVisible();
    if (slot === 'PICKUP') {
      await local.evaluate((element: HTMLElement) => { element.click(); element.click(); });
    } else {
      await field.press('ArrowDown');
      await field.press('ArrowDown');
      await field.press('Enter');
    }
    await expect.poll(() => searches.length).toBe(2);
    await expect(page.getByText('Đang xác minh địa chỉ…', { exact: true })).toBeVisible();
    await expect(local).toBeVisible();
    await field.fill('Địa danh mới');
    releaseResolution();
    const next = page.getByRole('option', { name: replacement.display_address, exact: true });
    await expect(next).toBeVisible();
    expect(drafts.filter(draft => draft.candidate_id)).toHaveLength(0);
    await next.click();
    await expect(field).toHaveValue(replacement.display_address);
    await expect(opposite).toHaveValue(String(fixedPoint.display_address));
    expect(searches.map((body) => [body.slot, body.query, body.suggestion_token])).toEqual([
      slot === 'PICKUP' ? [slot, 'phố cổ', 'qa-outside'] : [slot, 'địa chỉ nước ngoài', undefined],
      [slot, 'phố cổ', 'qa-local'], [slot, 'Địa danh mới', 'qa-replacement'],
    ]);
    expect(drafts.filter(draft => draft.candidate_id)).toEqual([{ slot, candidate_id: newCandidateId, expected_context_revision: Number(searches[2].expected_context_revision) + 1 }]);

    await expect(page.getByText('Tuyến xem trước · ô tô')).toBeVisible();
    await page.getByRole('button', { name: 'Xe máy', exact: true }).click();
    await expect(page.getByText('Dịch vụ định tuyến phản hồi quá lâu', { exact: true })).toBeVisible();
    previewFails = false;
    await page.getByRole('button', { name: 'Thử lại', exact: true }).click();
    await expect(page.getByText('Tuyến xem trước · xe máy')).toBeVisible();
    expect(previews.map(body => body.vehicle_category)).toEqual(expect.arrayContaining(['CAR', 'MOTORBIKE']));
    expect(previews.every(body => !(`${fixed}_candidate_id` in body))).toBe(true);
    expect(confirmations).toHaveLength(0);
    expect(quoteRequests).toHaveLength(0);

    const confirm = page.getByRole('button', { name: 'Xác nhận hành trình & xem giá', exact: true });
    await confirm.click();
    const issue = page.getByRole('dialog', { name: 'Chưa lấy được giá', exact: true });
    await expect(issue).toBeVisible();
    await expect(issue).toContainText('Dịch vụ tính giá đang gián đoạn');
    await expect(page.locator('[data-frame="C4"]')).toHaveCount(0);
    await expect(field).toHaveValue(replacement.display_address);
    await expect(opposite).toHaveValue(String(fixedPoint.display_address));
    const edit = issue.getByRole('button', { name: 'Sửa hành trình', exact: true });
    const retry = issue.getByRole('button', { name: 'Thử lấy giá lại', exact: true });
    await expect(edit).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(retry).toBeFocused();
    await retry.press('Enter');
    await expect(page.locator('[data-frame="C4"]')).toBeVisible();
    expect(confirmations).toHaveLength(1);
    expect(confirmations[0]).not.toHaveProperty(`${fixed}_candidate_id`);
    expect(quoteRequests).toEqual([{ expected_context_revision: call.context_revision }, { expected_context_revision: call.context_revision }]);
    expect(bookings).toBe(0);
  });
}
