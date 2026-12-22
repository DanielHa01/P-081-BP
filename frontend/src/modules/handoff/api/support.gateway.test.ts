import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAccessToken } from '@/shared/api';
import { realSupportGateway } from './support.gateway';
import examples from '../../../../../docs/contracts/reference/examples.json';

const ticket = examples.fixtures.find((entry) => entry.name === '17_handoff')!.value as { data: unknown; meta: unknown };
const queue = { data: { items: [ticket.data], next_cursor: null }, meta: ticket.meta };

afterEach(() => { setAccessToken(null); vi.unstubAllGlobals(); });

describe('real support gateway', () => {
  it('sends withdraw and claim according to contract', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify(ticket))));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('sample-token');
    await realSupportGateway.withdraw('handoff-id', 4, 'withdraw-key');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/handoffs\/handoff-id\/withdraw$/);
    expect(fetchMock.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('withdraw-key');
    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer sample-token');
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ expected_context_revision: 4 });
    await realSupportGateway.claim('handoff-id', 'claim-key');
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/api\/v1\/operator\/handoffs\/handoff-id\/claim$/);
    expect(fetchMock.mock.calls[1][1].method).toBe('POST');
    expect(fetchMock.mock.calls[1][1].body).toBeUndefined();
  });

  it('propagates a claim conflict rather than granting ownership', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: 'HANDOFF_ALREADY_CLAIMED' } }), { status: 409 }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(realSupportGateway.claim('handoff-id', 'claim-key')).rejects.toMatchObject({ status: 409, code: 'HANDOFF_ALREADY_CLAIMED' });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('wires create, queue, context and resolve to the documented paths', async () => {
    const fetchMock = vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes('/operator/handoffs?') || url.endsWith('/operator/handoffs') ? queue : ticket))));
    vi.stubGlobal('fetch', fetchMock);
    await realSupportGateway.create('call', 4, 'create-key');
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/calls\/call\/handoffs$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ reason_code: 'CUSTOMER_REQUEST', expected_context_revision: 4 });
    await realSupportGateway.list(); await realSupportGateway.get('ticket');
    await realSupportGateway.resolve('ticket', 'RESUME_AGENT', 'resolve-key');
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/operator\/handoffs$/);
    expect(fetchMock.mock.calls[2][0]).toMatch(/\/handoffs\/ticket$/);
    expect(fetchMock.mock.calls[3][0]).toMatch(/\/operator\/handoffs\/ticket\/resolve$/);
    expect(JSON.parse(fetchMock.mock.calls[3][1].body)).toEqual({ outcome: 'RESUME_AGENT', resolution_note: '' });
    expect(fetchMock.mock.calls[3][1].headers.get('Idempotency-Key')).toBe('resolve-key');
    await realSupportGateway.list('next page', 'chưa rõ địa chỉ');
    const queueUrl = new URL(String(fetchMock.mock.calls[4][0]));
    expect(queueUrl.pathname).toBe('/api/v1/operator/handoffs');
    expect(queueUrl.searchParams.get('cursor')).toBe('next page');
    expect(queueUrl.searchParams.get('q')).toBe('chưa rõ địa chỉ');
  });
});
