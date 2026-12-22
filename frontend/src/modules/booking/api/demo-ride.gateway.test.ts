import { describe, expect, it } from 'vitest';
import { createDemoRideGateway, createDemoRideStore } from './demo-ride.gateway';

describe('demo ride state', () => {
  it('applies typed demo requests once, ignores replay, and rejects stale context', async () => {
    const gateway = createDemoRideGateway();
    const id = String((await gateway.createCall('call-fixture')).call_session_id);
    const event = { callId: id, eventId: 'example-1', expectedRevision: 0, intent: 'GET_FARE' as const };
    const call = await gateway.applyDemoFixture!(event);
    expect(call.context_revision).toBe(1);
    const state = call.state_snapshot as { intent: string; candidate_sets: { pickup: { candidates: unknown[] }; dropoff: { candidates: unknown[] } }; route: { confirmed: boolean } };
    expect(state.intent).toBe('GET_FARE');
    expect(state.candidate_sets.pickup.candidates).toHaveLength(1);
    expect(state.candidate_sets.dropoff.candidates).toHaveLength(1);
    expect(state.route.confirmed).toBe(false);
    expect((await gateway.applyDemoFixture!(event)).context_revision).toBe(1);
    await expect(gateway.applyDemoFixture!({ ...event, eventId: 'stale' })).rejects.toMatchObject({ code: 'STALE_CONTEXT' });
    expect((await gateway.listBookings()).items).toEqual([]);
    const lookup = await gateway.applyDemoFixture!({ callId: id, eventId: 'lookup', expectedRevision: 1, intent: 'LOOKUP_BOOKING' });
    expect((lookup.state_snapshot as { intent: string }).intent).toBe('LOOKUP_BOOKING');
  });
  it('requires presentation, replays one booking and limits operator reads to the assigned call', async () => {
    const store = createDemoRideStore();
    const gateway = createDemoRideGateway('customer', store);
    const call = await gateway.createCall('call');
    const callId = String(call.call_session_id);
    const pickup = await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, 'pickup');
    const dropoff = await gateway.searchAddress(callId, 'DROPOFF', 'B2', 1, 'dropoff');
    const pickupId = String((pickup.candidates as Array<{ candidate_id: string }>)[0].candidate_id);
    const dropoffId = String((dropoff.candidates as Array<{ candidate_id: string }>)[0].candidate_id);
    await gateway.confirmRoute(callId, pickupId, dropoffId, 2, 'route');
    const quote = await gateway.createQuote(callId, 3, 'quote');
    const optionId = String((quote.options as Array<{ option_id: string }>)[0].option_id);
    const confirmation = await gateway.createConfirmation(callId, String(quote.quote_id), optionId, 3, 'confirmation');
    const confirmationId = String(confirmation.confirmation_request_id);
    await expect(gateway.createBooking(confirmationId, 3)).rejects.toThrow();
    await gateway.recordPresentation(confirmationId, String(confirmation.summary_hash), 3, 'present');
    const booking = await gateway.createBooking(confirmationId, 3);
    expect(await gateway.createBooking(confirmationId, 3)).toEqual(booking);
    expect(booking.booking_code).toMatch(/^GSM-DEMO-/);

    const bookingId = String(booking.booking_id);
    let assignedCall: string | undefined;
    const operator = createDemoRideGateway('operator', store, undefined, id => id === assignedCall);
    await expect(operator.getBooking(bookingId)).rejects.toMatchObject({ status: 403 });
    assignedCall = callId;
    await expect(operator.getBooking(bookingId)).resolves.toMatchObject({
      booking_id: bookingId,
      booking_code: booking.booking_code,
    });
    await expect(operator.listBookings()).rejects.toMatchObject({ status: 403 });
    assignedCall = undefined;
    await expect(operator.getBooking(bookingId)).rejects.toMatchObject({ status: 403 });
  });

  it('invalidates the previous quote after an address change', async () => {
    const gateway = createDemoRideGateway();
    const callId = String((await gateway.createCall('call')).call_session_id);
    const pickup = await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, 'pickup');
    const dropoff = await gateway.searchAddress(callId, 'DROPOFF', 'B2', 1, 'dropoff');
    await gateway.confirmRoute(callId, String((pickup.candidates as Array<{ candidate_id: string }>)[0].candidate_id),
      String((dropoff.candidates as Array<{ candidate_id: string }>)[0].candidate_id), 2, 'route');
    const quote = await gateway.createQuote(callId, 3, 'quote');
    await gateway.searchAddress(callId, 'PICKUP', 'C3', 3, 'change');
    await expect(gateway.createConfirmation(callId, String(quote.quote_id),
      String((quote.options as Array<{ option_id: string }>)[0].option_id), 3, 'confirmation')).rejects.toThrow();
  });

  it('rejects an expired quote before creating a confirmation', async () => {
    const gateway = createDemoRideGateway();
    gateway.setScenario?.('quote_expired');
    const callId = String((await gateway.createCall('call')).call_session_id);
    const pickup = await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, 'pickup');
    const dropoff = await gateway.searchAddress(callId, 'DROPOFF', 'B2', 1, 'dropoff');
    await gateway.confirmRoute(callId, String((pickup.candidates as Array<{ candidate_id: string }>)[0].candidate_id),
      String((dropoff.candidates as Array<{ candidate_id: string }>)[0].candidate_id), 2, 'route');
    const quote = await gateway.createQuote(callId, 3, 'quote');
    await expect(gateway.createConfirmation(callId, String(quote.quote_id),
      String((quote.options as Array<{ option_id: string }>)[0].option_id), 3, 'confirmation'))
      .rejects.toMatchObject({ code: 'QUOTE_EXPIRED' });
    expect((await gateway.listBookings()).items).toEqual([]);
  });

  it('scopes idempotency keys by operation and rejects different bodies for the same operation', async () => {
    const gateway = createDemoRideGateway();
    const callId = String((await gateway.createCall('same-key')).call_session_id);
    const first = await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, 'same-key');
    expect(await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, 'same-key')).toEqual(first);
    await expect(gateway.searchAddress(callId, 'PICKUP', 'A2', 0, 'same-key')).rejects.toMatchObject({ code: 'IDEMPOTENCY_CONFLICT' });
    expect((await gateway.getOperation('same-key', 'SEARCH_ADDRESS')).status).toBe('SUCCEEDED');
    expect((await gateway.getOperation('same-key', 'CREATE_CALL')).status).toBe('SUCCEEDED');
  });
});
