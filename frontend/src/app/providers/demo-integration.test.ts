import { describe, expect, it } from 'vitest';
import { createDemoRideGateway, createDemoRideStore, transitionDemoCall } from '@/modules/booking';
import { canDemoOperatorAccess, confirmDemoOperatorHandoff, createDemoSupportGateway, createDemoSupportStore, getDemoSupportOperation } from '@/modules/handoff';
import { expectSchema } from '@/shared/testing/openapi';

describe('demo call and handoff integration', () => {
  it('allows assigned operator preparation while consent and booking stay with customer', async () => {
    const store = createDemoRideStore(); const supportStore = createDemoSupportStore();
    const transition = (...args: Parameters<typeof transitionDemoCall> extends [unknown, ...infer Rest] ? Rest : never) => transitionDemoCall(store, ...args);
    const customer = createDemoRideGateway('customer', store);
    const operator = createDemoRideGateway('operator', store, undefined, (id) => canDemoOperatorAccess(supportStore, id),
      (id, confirm) => confirmDemoOperatorHandoff(supportStore, id, confirm));
    const customerSupport = createDemoSupportGateway('customer', transition, supportStore);
    const operatorSupport = createDemoSupportGateway('operator', transition, supportStore);
    const key = () => crypto.randomUUID();
    const id = String((await customer.createCall(key())).call_session_id);
    const ticket = await customerSupport.create(id, 0, key());
    await operatorSupport.claim(String(ticket.handoff_request_id), key());
    const pickup = await operator.searchAddress(id, 'PICKUP', 'A1', 0, key());
    const dropoff = await operator.searchAddress(id, 'DROPOFF', 'B2', 1, key());
    await customer.confirmRoute(id, String((pickup.candidates as Array<{ candidate_id: string }>)[0].candidate_id), String((dropoff.candidates as Array<{ candidate_id: string }>)[0].candidate_id), 2, key());
    const ticketId = String(ticket.handoff_request_id);
    expect((await operatorSupport.get(ticketId)).context).not.toHaveProperty('operator_route_consent_revision');
    await expect(operator.confirmOperatorRoute!(ticketId, 2, key())).rejects.toMatchObject({ code: 'STALE_CONTEXT' });
    const routeKey = key();
    const route = await operator.confirmOperatorRoute!(ticketId, 3, routeKey);
    await expect(operator.confirmOperatorRoute!(ticketId, 3, routeKey)).resolves.toEqual(route);
    const reopenedSupport = createDemoSupportGateway('operator', transition, supportStore);
    expect((await reopenedSupport.get(ticketId)).context).toHaveProperty('operator_route_consent_revision', 3);
    expect((await customerSupport.get(ticketId)).context).not.toHaveProperty('operator_route_consent_revision');
    const quote = await operator.createQuote(id, 3, key());
    const confirmation = await operator.createConfirmation(id, String(quote.quote_id), String((quote.options as Array<{ option_id: string }>)[0].option_id), 3, key());
    expectSchema('Confirmation', confirmation);
    const confirmationId = String(confirmation.confirmation_request_id);
    await expect(operator.recordPresentation(confirmationId, String(confirmation.summary_hash), 3, key())).rejects.toMatchObject({ status: 403 });
    await expect(operator.createBooking(confirmationId, 3)).rejects.toMatchObject({ status: 403 });
    expectSchema('PresentationReceipt', await customer.recordPresentation(confirmationId, String(confirmation.summary_hash), 3, key()));
    expectSchema('Booking', await customer.createBooking(confirmationId, 3));
  });
  it('suspends customer mutations while waiting and resumes with a new audio epoch', async () => {
    const store = createDemoRideStore();
    const rides = createDemoRideGateway('customer', store);
    const transition = (...args: Parameters<typeof transitionDemoCall> extends [unknown, ...infer Rest] ? Rest : never) => transitionDemoCall(store, ...args);
    const supportStore = createDemoSupportStore();
    const customer = createDemoSupportGateway('customer', transition, supportStore);
    const operator = createDemoSupportGateway('operator', transition, supportStore);
    const callId = String((await rides.createCall('call')).call_session_id);
    const ticket = await customer.create(callId, 0, 'support');
    expectSchema('Handoff', ticket);
    expectSchema('HandoffQueue', await operator.list());
    expect((await rides.getCall(callId)).status).toBe('WAITING_HUMAN');
    await expect(rides.searchAddress(callId, 'PICKUP', 'A1', 0, 'search')).rejects.toMatchObject({ code: 'CALL_NOT_ACTIVE' });
    expectSchema('Handoff', await customer.withdraw(String(ticket.handoff_request_id), 0, 'withdraw'));
    const resumed = await rides.getCall(callId);
    expect(resumed.status).toBe('ACTIVE'); expect(resumed.audio_epoch).toBe(1);
    await expect(operator.claim(String(ticket.handoff_request_id), 'claim')).rejects.toThrow();
  });

  it('does not grant an operator access to customer booking history', async () => {
    const store = createDemoRideStore();
    const customer = createDemoRideGateway('customer', store);
    const operator = createDemoRideGateway('operator', store);
    const call = await customer.createCall('role-test-call');
    await expect(operator.listBookings()).rejects.toMatchObject({ status: 403 });
    await expect(operator.getCall(String(call.call_session_id))).rejects.toMatchObject({ status: 403 });
    expect((await customer.getCall(String(call.call_session_id))).status).toBe('ACTIVE');
  });

  it('reconciles handoff operations only for their owner role', async () => {
    const ridesStore = createDemoRideStore(); const supportStore = createDemoSupportStore();
    const transition = (...args: Parameters<typeof transitionDemoCall> extends [unknown, ...infer Rest] ? Rest : never) => transitionDemoCall(ridesStore, ...args);
    const customer = createDemoSupportGateway('customer', transition, supportStore);
    const rides = createDemoRideGateway('customer', ridesStore, (key, operation) => getDemoSupportOperation(supportStore, 'customer', key, operation));
    const operatorRides = createDemoRideGateway('operator', ridesStore, (key, operation) => getDemoSupportOperation(supportStore, 'operator', key, operation));
    const callId = String((await rides.createCall(crypto.randomUUID())).call_session_id);
    const key = crypto.randomUUID(); const ticket = await customer.create(callId, 0, key);
    const operation = await rides.getOperation(key, 'CREATE_HANDOFF');
    expectSchema('Operation', operation);
    expect(operation.resource_id).toBe(ticket.handoff_request_id);
    await expect(operatorRides.getOperation(key, 'CREATE_HANDOFF')).rejects.toMatchObject({ status: 404 });
  });

  it('gives the operator call context only while assigned', async () => {
    const store = createDemoRideStore(); const supportStore = createDemoSupportStore();
    const transition = (...args: Parameters<typeof transitionDemoCall> extends [unknown, ...infer Rest] ? Rest : never) => transitionDemoCall(store, ...args);
    const customer = createDemoSupportGateway('customer', transition, supportStore);
    const operator = createDemoSupportGateway('operator', transition, supportStore);
    const customerRides = createDemoRideGateway('customer', store);
    const operatorRides = createDemoRideGateway('operator', store, undefined, (id) => canDemoOperatorAccess(supportStore, id));
    const callId = String((await customerRides.createCall(crypto.randomUUID())).call_session_id);
    const ticket = await customer.create(callId, 0, crypto.randomUUID());
    await expect(operatorRides.getCall(callId)).rejects.toMatchObject({ status: 403 });
    await operator.claim(String(ticket.handoff_request_id), crypto.randomUUID());
    expect((await operatorRides.getCall(callId)).status).toBe('HUMAN_ACTIVE');
    await operator.resolve(String(ticket.handoff_request_id), 'RESUME_AGENT', crypto.randomUUID());
    await expect(operatorRides.getCall(callId)).rejects.toMatchObject({ status: 403 });
  });
});
