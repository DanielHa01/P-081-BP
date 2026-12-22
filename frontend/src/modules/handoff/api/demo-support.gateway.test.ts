import { describe, expect, it } from 'vitest';
import { createDemoSupportGateway, createDemoSupportStore } from './demo-support.gateway';

describe('demo handoff', () => {
  it('allows customer withdrawal only while waiting', async () => {
    const store = createDemoSupportStore();
    const customer = createDemoSupportGateway('customer', undefined, store);
    const operator = createDemoSupportGateway('operator', undefined, store);
    const waiting = await customer.create(crypto.randomUUID(), 3, crypto.randomUUID());
    const id = String(waiting.handoff_request_id);
    await expect(operator.get(id)).rejects.toMatchObject({ status: 403 });
    expect((await customer.withdraw(id, 3, crypto.randomUUID())).status).toBe('CANCELLED');
    await expect(operator.claim(id, crypto.randomUUID())).rejects.toMatchObject({ code: 'HANDOFF_ALREADY_CLAIMED' });
  });
  it('allows one claim and only the assigned operator to resolve', async () => {
    const store = createDemoSupportStore();
    const customer = createDemoSupportGateway('customer', undefined, store);
    const operator = createDemoSupportGateway('operator', undefined, store);
    const ticket = await customer.create(crypto.randomUUID(), 0, crypto.randomUUID());
    const id = String(ticket.handoff_request_id);
    expect((await operator.claim(id, crypto.randomUUID())).status).toBe('CLAIMED');
    await expect(customer.withdraw(id, 0, crypto.randomUUID())).rejects.toMatchObject({ code: 'HANDOFF_NOT_WAITING' });
    await expect(operator.claim(id, crypto.randomUUID())).rejects.toMatchObject({ code: 'HANDOFF_ALREADY_CLAIMED' });
    await expect(customer.resolve(id, 'END_CALL', crypto.randomUUID())).rejects.toMatchObject({ status: 403 });
    expect((await operator.resolve(id, 'RESUME_AGENT', crypto.randomUUID())).status).toBe('RESOLVED');
  });
});
