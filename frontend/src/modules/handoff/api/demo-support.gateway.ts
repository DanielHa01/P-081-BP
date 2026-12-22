import { ApiError } from '@/shared/api';
import type { SupportGateway, SupportObject } from './support.gateway';
import { normalizeQueueQuery, queueReasons } from '../model/queue-reasons';

type Ticket = { handoff_request_id: string; call_session_id: string; status: 'WAITING' | 'CLAIMED' | 'RESOLVED' | 'CANCELLED';
  reason_code: string; operator_id: string | null; context: SupportObject; created_at: string; claimed_at: string | null; resolved_at: string | null };
export function createDemoSupportStore() {
  return { tickets: new Map<string, Ticket>(), receipts: new Map<string, { signature: string; data: SupportObject }>() };
}
export type DemoSupportStore = ReturnType<typeof createDemoSupportStore>;

export function canDemoOperatorAccess(store: DemoSupportStore, callId: string): boolean {
  return [...store.tickets.values()].some((ticket) => ticket.call_session_id === callId && ticket.status === 'CLAIMED' && ticket.operator_id === 'demo-operator');
}

export function confirmDemoOperatorHandoff(store: DemoSupportStore, id: string, confirm: (callId: string) => number): void {
  const ticket = store.tickets.get(id);
  if (ticket?.status !== 'CLAIMED' || ticket.operator_id !== 'demo-operator') throw new ApiError('Không có quyền.', 403);
  const revision = confirm(ticket.call_session_id);
  const previous = ticket.context.operator_route_consent_revision;
  if (typeof previous !== 'number' || revision > previous) ticket.context.operator_route_consent_revision = revision;
}

export function getDemoSupportOperation(store: DemoSupportStore, role: 'customer' | 'operator', key: string, operation: string): SupportObject | null {
  const receipt = store.receipts.get(`${role}:${operation}:${key}`);
  if (!receipt) return null;
  const action = (JSON.parse(receipt.signature) as unknown[])[0];
  const operations: Record<string, { name: string; role: typeof role }> = {
    create: { name: 'CREATE_HANDOFF', role: 'customer' }, withdraw: { name: 'WITHDRAW_HANDOFF', role: 'customer' },
    claim: { name: 'CLAIM_HANDOFF', role: 'operator' }, resolve: { name: 'RESOLVE_HANDOFF', role: 'operator' },
  };
  if (typeof action !== 'string' || operations[action]?.name !== operation || operations[action].role !== role) return null;
  return { kind: 'OPERATION', idempotency_key: key, operation, status: 'SUCCEEDED', resource_type: 'HANDOFF',
    resource_id: receipt.data.handoff_request_id, resource_url: null, original_http_status: 200, retry_after_s: 0 };
}

type CallStatus = 'ACTIVE' | 'WAITING_HUMAN' | 'HUMAN_ACTIVE' | 'ENDED';
type TransitionCall = (id: string, from: CallStatus, to: CallStatus, revision?: number) => void;

export function createDemoSupportGateway(role: 'customer' | 'operator', transitionCall?: TransitionCall, store = createDemoSupportStore()): SupportGateway {
  const { tickets, receipts } = store;
  function fail(code: string): never { throw new ApiError('Yêu cầu hỗ trợ không hợp lệ.', 409, code); }
  function requireRole(expected: typeof role) { if (role !== expected) throw new ApiError('Không có quyền.', 403); }
  function getTicket(id: string) { const ticket = tickets.get(id); if (!ticket) throw new ApiError('Không tìm thấy.', 404); return ticket; }
  function once(key: string, signature: string, action: () => SupportObject): SupportObject {
    const actionName = (JSON.parse(signature) as string[])[0];
    const operations: Record<string, string> = { create: 'CREATE_HANDOFF', withdraw: 'WITHDRAW_HANDOFF', claim: 'CLAIM_HANDOFF', resolve: 'RESOLVE_HANDOFF' };
    const storageKey = `${role}:${operations[actionName]}:${key}`;
    const receipt = receipts.get(storageKey);
    if (receipt) {
      if (receipt.signature !== signature) return fail('IDEMPOTENCY_CONFLICT');
      return structuredClone(receipt.data);
    }
    const data = action(); receipts.set(storageKey, { signature, data: structuredClone(data) }); return structuredClone(data);
  }
  return {
    onCallEnded(callId) {
      for (const ticket of tickets.values()) {
        if (ticket.call_session_id === callId && (ticket.status === 'WAITING' || ticket.status === 'CLAIMED')) {
          ticket.status = 'CANCELLED'; ticket.resolved_at = new Date().toISOString();
        }
      }
    },
    async create(callId, revision, key) {
      requireRole('customer');
      return once(key, JSON.stringify(['create', callId, revision]), () => {
        if ([...tickets.values()].some((ticket) => ticket.call_session_id === callId && ['WAITING', 'CLAIMED'].includes(ticket.status))) return fail('HANDOFF_ALREADY_EXISTS');
        transitionCall?.(callId, 'ACTIVE', 'WAITING_HUMAN', revision);
        const ticket: Ticket = { handoff_request_id: crypto.randomUUID(), call_session_id: callId, status: 'WAITING',
          reason_code: 'CUSTOMER_REQUEST', operator_id: null, context: { summary_redacted: 'Khách demo cần hỗ trợ.',
            context_revision: revision, last_event_seq: 0, quote_id: null, booking_id: null, missing_slots: [] },
          created_at: new Date().toISOString(), claimed_at: null, resolved_at: null };
        tickets.set(ticket.handoff_request_id, ticket); return { ...ticket };
      });
    },
    async withdraw(id, revision, key) {
      requireRole('customer');
      return once(key, JSON.stringify(['withdraw', id, revision]), () => {
        const ticket = getTicket(id);
        if (ticket.status !== 'WAITING') return fail('HANDOFF_NOT_WAITING');
        if (ticket.context.context_revision !== revision) return fail('STALE_CONTEXT');
        transitionCall?.(ticket.call_session_id, 'WAITING_HUMAN', 'ACTIVE', revision);
        ticket.status = 'CANCELLED'; ticket.resolved_at = new Date().toISOString(); return { ...ticket };
      });
    },
    async list(cursor, query = '') {
      requireRole('operator');
      const search = normalizeQueueQuery(query);
      const prefix = `${encodeURIComponent(search)}:`;
      const stamp = (ticket: Ticket) => `${ticket.created_at}/${ticket.handoff_request_id}`;
      const anchor = cursor?.slice(prefix.length);
      const ordered = [...tickets.values()].sort((a, b) => stamp(a).localeCompare(stamp(b)));
      if (cursor && (!cursor.startsWith(prefix) || !ordered.some(ticket => stamp(ticket) === anchor))) throw new ApiError('Cursor không hợp lệ.', 422);
      const items = ordered.filter(ticket => ticket.status === 'WAITING' && (!anchor || stamp(ticket).localeCompare(anchor) > 0) &&
        [ticket.handoff_request_id, ticket.reason_code, queueReasons[ticket.reason_code]?.[0] ?? ''].some(value => normalizeQueueQuery(value).includes(search)));
      return { items: structuredClone(items.slice(0, 100)), next_cursor: items.length > 100 ? prefix + stamp(items[99]) : null };
    },
    async get(id) {
      const ticket = getTicket(id);
      if (role === 'operator' && (!['CLAIMED', 'RESOLVED'].includes(ticket.status) || ticket.operator_id !== 'demo-operator')) throw new ApiError('Không có quyền.', 403);
      const result = structuredClone(ticket);
      if (role !== 'operator' || result.status !== 'CLAIMED') delete result.context.operator_route_consent_revision;
      return result;
    },
    async claim(id, key) {
      requireRole('operator');
      return once(key, JSON.stringify(['claim', id]), () => {
        const ticket = getTicket(id); if (ticket.status !== 'WAITING') return fail('HANDOFF_ALREADY_CLAIMED');
        transitionCall?.(ticket.call_session_id, 'WAITING_HUMAN', 'HUMAN_ACTIVE');
        ticket.status = 'CLAIMED'; ticket.operator_id = 'demo-operator'; ticket.claimed_at = new Date().toISOString(); return { ...ticket };
      });
    },
    async resolve(id, outcome, key) {
      requireRole('operator');
      return once(key, JSON.stringify(['resolve', id, outcome]), () => {
        const ticket = getTicket(id);
        if (ticket.status !== 'CLAIMED' || ticket.operator_id !== 'demo-operator') return fail('HANDOFF_NOT_CLAIMED');
        transitionCall?.(ticket.call_session_id, 'HUMAN_ACTIVE', outcome === 'END_CALL' ? 'ENDED' : 'ACTIVE');
        delete ticket.context.operator_route_consent_revision;
        ticket.status = 'RESOLVED'; ticket.resolved_at = new Date().toISOString(); return { ...ticket };
      });
    },
  };
}
