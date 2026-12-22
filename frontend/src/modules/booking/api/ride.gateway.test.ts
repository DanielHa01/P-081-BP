import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAccessToken } from '@/shared/api';
import { realRideGateway } from './ride.gateway';
import examples from '../../../../../docs/contracts/reference/examples.json';

const operationKey = '00000000-0000-4000-8000-000000000030';
const meta = { api_version: '1.0', trace_id: operationKey, server_time: '2026-11-16T00:00:00Z' };
const operation = { kind: 'OPERATION', status: 'PROCESSING', idempotency_key: operationKey, operation: 'CREATE_BOOKING', resource_id: null, resource_type: null, resource_url: null, original_http_status: null, retry_after_s: 1 };
function fixture(name: string) {
  const item = examples.fixtures.find((entry) => entry.name === name);
  if (!item) throw new Error(`Missing fixture ${name}`);
  return item.value;
}

afterEach(() => { setAccessToken(null); vi.unstubAllGlobals(); });

describe('real ride gateway', () => {
  it('reads the authorized approach projection without losing the assigned location when routing fails', async () => {
    const vehicle = { lat: 21.02, lng: 105.83 };
    const data = { booking_id: operationKey, vehicle_location: vehicle, pickup_location: { lat: 21.03, lng: 105.85 },
      location_source: 'CATALOG_SNAPSHOT', status: 'ROUTE_UNAVAILABLE', map_route: null };
    const respond = (body: unknown) => new Response(JSON.stringify({ data: body, meta }));
    const fetchMock = vi.fn().mockResolvedValueOnce(respond(data))
      .mockResolvedValueOnce(respond({ ...data, vehicle_location: { lat: 21.02, lng: 205.83 } }))
      .mockResolvedValueOnce(respond({ ...data, booking_id: '00000000-0000-4000-8000-000000000039' }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('sample-token');
    const { signal } = new AbortController();
    await expect(realRideGateway.getPickupApproach!(operationKey, signal)).resolves
      .toEqual({ booking_id: operationKey, status: 'ROUTE_UNAVAILABLE', vehicle_location: vehicle, map_route: null });
    expect(fetchMock.mock.calls[0][0]).toMatch(new RegExp(`/bookings/${operationKey}/pickup-approach$`));
    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer sample-token');
    await expect(realRideGateway.getPickupApproach!(operationKey, signal)).rejects.toThrow();
    await expect(realRideGateway.getPickupApproach!(operationKey, signal)).rejects.toThrow(/khớp chuyến/);
  });

  it('records operator verbal consent on the assigned handoff with the requested keys', async () => {
    const routeKey = '00000000-0000-4000-8000-000000000031';
    const fetchMock = vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify({
      data: url.endsWith('/route-confirmations')
        ? { ...operation, operation: 'CONFIRM_OPERATOR_ROUTE', idempotency_key: routeKey }
        : { ...operation, operation: 'CREATE_OPERATOR_BOOKING' },
      meta,
    }), { status: 202 })));
    vi.stubGlobal('fetch', fetchMock);
    await expect(realRideGateway.confirmOperatorRoute!('handoff', 4, routeKey)).resolves
      .toMatchObject({ operation: 'CONFIRM_OPERATOR_ROUTE', idempotency_key: routeKey });
    await expect(realRideGateway.createOperatorBooking!('handoff', operationKey, 5, operationKey)).resolves
      .toMatchObject({ operation: 'CREATE_OPERATOR_BOOKING', idempotency_key: operationKey });
    for (const [index, path, key, body] of [
      [0, 'route-confirmations', routeKey, { expected_context_revision: 4, verbal_consent: true }],
      [1, 'bookings', operationKey, { expected_context_revision: 5, verbal_consent: true, confirmation_request_id: operationKey }],
    ] as const) {
      const [url, init] = fetchMock.mock.calls[index];
      expect(url).toContain(`/api/v1/operator/handoffs/handoff/${path}`);
      expect(init.headers.get('Idempotency-Key')).toBe(key);
      expect(JSON.parse(init.body)).toEqual(body);
    }
  });
  it('sends GPS and booking context with bearer, revision and stable idempotency keys', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ data: operation, meta }), { status: 202 })));
    vi.stubGlobal('fetch', fetchMock); setAccessToken('sample-token');
    await realRideGateway.suggestPickupLocation!('call', { lat: 21.03, lng: 105.85 }, 15, '2026-11-17T00:00:00Z', 2, 'location-key');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/calls\/call\/location-candidates$/);
    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer sample-token');
    expect(fetchMock.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('location-key');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ location: { lat: 21.03, lng: 105.85 }, accuracy_m: 15, observed_at: '2026-11-17T00:00:00Z', expected_context_revision: 2 });
    await realRideGateway.updateBookingContext!('call', 'OTHER', 2, 'context-key');
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/calls\/call\/booking-context$/);
    expect(fetchMock.mock.calls[1][1].headers.get('Idempotency-Key')).toBe('context-key');
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ booking_for: 'OTHER', expected_context_revision: 2 });
  });
  it('uses the confirmation ID as the booking idempotency key', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ data: operation, meta }), { status: 202 }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('sample-token');
    const data = await realRideGateway.createBooking(operationKey, 3);
    expect(data.status).toBe('PROCESSING');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/bookings$/);
    const request = fetchMock.mock.calls[0][1];
    expect(request.headers.get('Idempotency-Key')).toBe(operationKey);
    expect(request.headers.get('Authorization')).toBe('Bearer sample-token');
    expect(JSON.parse(request.body)).toEqual({ confirmation_request_id: operationKey, expected_context_revision: 3 });
  });

  it('reads pricing metadata for legacy booking replay without replacing its original status', async () => {
    const current = structuredClone(fixture('13_booking_pending_202')) as { data: Record<string, unknown> };
    const legacy = structuredClone(current);
    delete legacy.data.fare_basis; delete legacy.data.pricing_policy_version;
    const fetchMock = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(legacy), { status: 202 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(current)));
    vi.stubGlobal('fetch', fetchMock);
    const booking = await realRideGateway.createBooking(operationKey, 3);
    expect(booking.fare_basis).toBe('PROJECT_DEMO');
    expect(booking.status).toBe('PENDING_DISPATCH');
    expect(fetchMock.mock.calls[1][0]).toContain('/bookings/');
  });

  it('leaves legacy pricing unknown if resource lookup fails', async () => {
    const legacy = structuredClone(fixture('13_booking_pending_202')) as { data: Record<string, unknown> };
    delete legacy.data.fare_basis; delete legacy.data.pricing_policy_version;
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(legacy), { status: 202 }))
      .mockRejectedValueOnce(new Error('offline')));
    const booking = await realRideGateway.createBooking(operationKey, 3);
    expect(booking.fare_basis).toBeUndefined();
    expect(booking.kind).toBe('BOOKING');
  });

  it('preserves transport errors and never substitutes a demo quote', async () => {
    const fetchMock = vi.fn().mockRejectedValue(new Error('offline'));
    vi.stubGlobal('fetch', fetchMock);
    await expect(realRideGateway.createQuote('call-id', 2, 'request-key')).rejects.toThrow();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('rejects malformed response envelopes', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ unexpected: true }))));
    await expect(realRideGateway.getCall('call-id')).rejects.toThrow('Phản hồi API không hợp lệ');
  });

  it('rejects a valid envelope containing an invalid call payload', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ data: { call_session_id: 'x' }, meta }))));
    await expect(realRideGateway.getCall('call-id')).rejects.toThrow('không đúng hợp đồng API');
  });

  it('rejects a valid operation belonging to a different idempotency key', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ data: operation, meta }))));
    await expect(realRideGateway.getOperation('00000000-0000-4000-8000-000000000031', 'CREATE_BOOKING'))
      .rejects.toThrow('Trạng thái yêu cầu không khớp');
  });

  it('sends rebook and call termination bodies and preserves processing operations', async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify(
      url.endsWith('/stream-tickets') ? fixture('04_stream_ticket') : { data: operation, meta },
    ), { status: 202 })));
    vi.stubGlobal('fetch', fetchMock);
    expect((await realRideGateway.rebook('booking-id', 'call-id', 2, 'rebook-key')).status).toBe('PROCESSING');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/bookings\/booking-id\/rebook$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ call_session_id: 'call-id', expected_context_revision: 2 });
    expect(fetchMock.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('rebook-key');
    await realRideGateway.endCall('call-id', 'CUSTOMER_ENDED', 'end-key');
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ reason: 'CUSTOMER_ENDED' });
    await realRideGateway.issueStreamTicket('call-id');
    expect(fetchMock.mock.calls[2][1].method).toBe('POST');
    expect(fetchMock.mock.calls[2][1].body).toBeUndefined();
  });

  it('uses the contract paths, bodies and keys for route, quote and presentation', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify({
      data: operation, meta,
    }), { status: 202 })));
    vi.stubGlobal('fetch', fetchMock);
    await realRideGateway.searchAddress('call', 'PICKUP', 'abc', 1, 'search-key');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/calls\/call\/address-candidates$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ slot: 'PICKUP', query: 'abc', expected_context_revision: 1 });
    expect(fetchMock.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('search-key');
    await realRideGateway.confirmRoute('call', 'p', 'd', 2, 'route-key');
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/calls\/call\/route-confirmations$/);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ pickup_candidate_id: 'p', dropoff_candidate_id: 'd', expected_context_revision: 2 });
    await realRideGateway.createQuote('call', 3, 'quote-key');
    expect(fetchMock.mock.calls[2][0]).toMatch(/\/calls\/call\/quotes$/);
    expect(fetchMock.mock.calls[2][1].headers.get('Idempotency-Key')).toBe('quote-key');
    await realRideGateway.createConfirmation('call', 'q', 'o', 3, 'confirm-key');
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({ quote_id: 'q', selected_option_id: 'o', expected_context_revision: 3 });
    await realRideGateway.recordPresentation('confirmation', 'hash', 3, 'presentation-key');
    expect(fetchMock.mock.calls[4][0]).toMatch(/\/confirmation-requests\/confirmation\/presentations$/);
    expect(JSON.parse(fetchMock.mock.calls[4][1].body)).toEqual({ summary_hash: 'hash', expected_context_revision: 3 });
    await realRideGateway.getOperation(operationKey, 'CREATE_BOOKING');
    expect(fetchMock.mock.calls[5][0]).toContain(`/operations/${operationKey}?operation=CREATE_BOOKING`);
  });

  it('wires call, read, event and paginated booking endpoints', async () => {
    const responses = [fixture('03_call_snapshot'), fixture('03_call_snapshot'),
      { data: { events: [], next_after_seq: 0, has_more: false, resync_required: false }, meta },
      fixture('07_quote_response'), fixture('09_confirmation_response'),
      { data: { items: [], next_cursor: null, has_more: false }, meta }, fixture('13_booking_pending_202')];
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify(responses.shift()))));
    vi.stubGlobal('fetch', fetchMock);
    await realRideGateway.createCall('call-key');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/calls$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ voice_mode: 'LIVE', locale: 'vi-VN' });
    expect(fetchMock.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('call-key');
    await realRideGateway.getCall('call'); await realRideGateway.listEvents('call', 7);
    await realRideGateway.getQuote('quote'); await realRideGateway.getConfirmation('confirmation');
    await realRideGateway.listBookings('next page'); await realRideGateway.getBooking('booking');
    const paths = fetchMock.mock.calls.slice(1).map((call) => String(call[0]).replace(/^.*\/api\/v1/, ''));
    expect(paths).toEqual(['/calls/call', '/calls/call/events?after_seq=7', '/quotes/quote',
      '/confirmation-requests/confirmation', '/bookings?cursor=next%20page', '/bookings/booking']);
  });
});
