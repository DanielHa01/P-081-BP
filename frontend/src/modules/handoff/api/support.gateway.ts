import { ApiError, apiRequest, readApiData, validateContractData } from '@/shared/api';

export type SupportObject = Record<string, unknown>;
export function voiceInvitation(ticket: SupportObject | null): { invitation_id: string; status: 'PENDING' | 'ACCEPTED' | 'DECLINED' } | null {
  const value = ticket?.status === 'CLAIMED' ? ticket.voice_invitation : null;
  if (!value || typeof value !== 'object' || !('invitation_id' in value) || typeof value.invitation_id !== 'string' || !('status' in value)) return null;
  const { invitation_id, status } = value;
  return status === 'PENDING' || status === 'ACCEPTED' || status === 'DECLINED' ? { invitation_id, status } : null;
}
export type SharedLocation = { share_id: string; lat: number; lng: number; accuracy_m: number; measured_at_ms: number; shared_at: string };

export function sharedLocation(value: unknown): SharedLocation | null {
  if (!value || typeof value !== 'object') return null;
  const item = value as SharedLocation;
  return typeof item.share_id === 'string' && Number.isFinite(item.lat) && Math.abs(item.lat) <= 90 &&
    Number.isFinite(item.lng) && Math.abs(item.lng) <= 180 && Number.isFinite(item.accuracy_m) &&
    Number.isFinite(item.measured_at_ms) && Number.isFinite(Date.parse(item.shared_at)) ? item : null;
}
export interface SupportGateway {
  onCallEnded?(callId: string): void;
  create(callId: string, revision: number, key: string): Promise<SupportObject>;
  withdraw(id: string, revision: number, key: string): Promise<SupportObject>;
  assignments?(status: 'CLAIMED' | 'RESOLVED', cursor?: string): Promise<SupportObject>;
  today?(): Promise<SupportObject>;
  notes?(id: string, cursor?: string): Promise<SupportObject>;
  saveNote?(id: string, note: { note_id: string; body: string }): Promise<SupportObject>;
  list(cursor?: string, query?: string): Promise<SupportObject>;
  get(id: string): Promise<SupportObject>;
  shareLocation?(id: string, location: Omit<SharedLocation, 'shared_at'>, signal?: AbortSignal): Promise<SupportObject>;
  claim(id: string, key: string): Promise<SupportObject>;
  inviteVoice?(id: string, key: string): Promise<SupportObject>;
  answerVoice?(id: string, invitationId: string, status: 'ACCEPTED' | 'DECLINED', key: string): Promise<SupportObject>;
  resolve(id: string, outcome: 'RESUME_AGENT' | 'END_CALL', key: string): Promise<SupportObject>;
}

async function request(path: string, schema: string, body?: SupportObject, key?: string, signal?: AbortSignal): Promise<SupportObject> {
  const result = await apiRequest(`/api/v1${path}`, body === undefined && !key ? {} : {
    method: 'POST', json: body, headers: key ? { 'Idempotency-Key': key } : undefined, signal,
  });
  const data = readApiData(result);
  if (data.kind === 'OPERATION' && !key) throw new ApiError('Trạng thái yêu cầu không hợp lệ.');
  return validateContractData(data.kind === 'OPERATION' ? 'Operation' : schema, data);
}
const pathId = (id: string) => encodeURIComponent(id);
export const realSupportGateway: SupportGateway = {
  create: (callId, revision, key) => request(`/calls/${pathId(callId)}/handoffs`, 'Handoff', { reason_code: 'CUSTOMER_REQUEST', expected_context_revision: revision }, key),
  withdraw: (id, revision, key) => request(`/handoffs/${pathId(id)}/withdraw`, 'Handoff', { expected_context_revision: revision }, key),
  assignments: (status, cursor) => request(`/operator/handoffs/assigned?${new URLSearchParams({ status, ...(cursor ? { cursor } : {}) })}`, 'OperatorAssignments'),
  today: () => request('/operator/handoffs/today', 'OperatorToday'),
  notes: (id, cursor) => request(`/operator/handoffs/${pathId(id)}/notes${cursor ? `?cursor=${pathId(cursor)}` : ''}`, 'OperatorNotes'),
  saveNote: (id, note) => request(`/operator/handoffs/${pathId(id)}/notes`, 'OperatorNote', note),
  list: (cursor, query) => {
    const params = new URLSearchParams();
    if (cursor) params.set('cursor', cursor);
    if (query) params.set('q', query);
    return request(`/operator/handoffs${params.size ? `?${params}` : ''}`, 'HandoffQueue');
  },
  get: (id) => request(`/handoffs/${pathId(id)}`, 'Handoff'),
  shareLocation: (id, location, signal) => request(`/handoffs/${pathId(id)}/location`, 'SharedHandoffLocation', location, undefined, signal),
  claim: (id, key) => request(`/operator/handoffs/${pathId(id)}/claim`, 'Handoff', undefined, key),
  inviteVoice: (id, key) => request(`/operator/handoffs/${pathId(id)}/voice-invitations`, 'HandoffVoiceInvitation', undefined, key),
  answerVoice: (id, invitation_id, status, key) => request(`/handoffs/${pathId(id)}/voice-invitations/answer`, 'HandoffVoiceInvitation', { invitation_id, status }, key),
  resolve: (id, outcome, key) => request(`/operator/handoffs/${pathId(id)}/resolve`, 'Handoff', { outcome, resolution_note: '' }, key),
};
