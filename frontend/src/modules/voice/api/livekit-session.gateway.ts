import { ApiError, apiRequest, readApiData } from '@/shared/api';

export type LiveKitJoinRequest = {
  request_id: string;
  expected_context_revision: number;
  expected_audio_epoch: number;
  previous_session_id?: string;
};
export type LiveKitSession = {
  contract_version: 'livekit-session-0.1'; transport: 'LIVEKIT';
  call_session_id: string; session_id: string; generation: number;
  room_name: string; participant_identity: string; server_url: string; participant_token: string;
  expires_at: string; lease_expires_at: string; context_revision: number; audio_epoch: number;
  dispatch_id: string; controller: 'AGENT'; consent_enabled: boolean;
  agent_identity: string; agent_name: string;
  interrupt_requested: boolean; interrupt_applied: boolean;
  operational_diagnostics?: boolean;
  /** Client-only monotonic deadlines; never accepted from the wire. */
  lease_deadline_ms: number; join_deadline_ms: number;
};
export type LiveKitLease = Omit<LiveKitSession, 'server_url' | 'participant_token' | 'expires_at' | 'join_deadline_ms'>;
export type LiveKitPlaybackAck = {
  response_id: string; playback_id: string; audio_epoch: number; context_revision: number;
  confirmation_request_id: string | null; last_chunk_index: number;
};
export interface LiveKitSessionGateway {
  join(callId: string, request: LiveKitJoinRequest): Promise<LiveKitSession>;
  heartbeat(callId: string, sessionId: string): Promise<LiveKitLease>;
  release(callId: string, sessionId: string): Promise<void>;
  playbackFinished?(callId: string, sessionId: string, ack: LiveKitPlaybackAck): Promise<void>;
  interrupt?(callId: string, sessionId: string, responseId: string, epoch: number): Promise<void>;
}

const uuid = /^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i;
export function liveKitId(value: unknown): value is string { return typeof value === 'string' && uuid.test(value); }
function invalid(): never { throw new ApiError('Phản hồi phiên QA LiveKit không hợp lệ.'); }
function pathId(value: string): string { return liveKitId(value) ? value : invalid(); }
function counter(value: unknown): boolean { return Number.isSafeInteger(value) && (value as number) >= 0; }
type ResponseClock = { serverTime: string; requestStartedAt: number };
function deadline(value: unknown, clock: ResponseClock, maximumTtl: number): number {
  const expiry = typeof value === 'string' ? Date.parse(value) : NaN;
  const serverTime = Date.parse(clock.serverTime);
  // Starting at request send deliberately charges the entire HTTP RTT/processing
  // time against the TTL. Do not extend authority by browser wall-clock skew.
  const ttl = Math.min(maximumTtl, expiry - serverTime);
  const result = clock.requestStartedAt + ttl;
  if (!Number.isFinite(ttl) || !(ttl > 0) || !Number.isFinite(result) || result <= performance.now()) invalid();
  return result;
}
function responseData(value: unknown, requestStartedAt: number): { data: Record<string, unknown>; clock: ResponseClock } {
  const data = readApiData(value);
  const envelope = value as { meta: { server_time: string } };
  return { data, clock: { serverTime: envelope.meta.server_time, requestStartedAt } };
}

/** Grants stay in the adapter's memory; never persist or print the response. */
export function parseLiveKitSession(data: Record<string, unknown>, callId: string, clock: ResponseClock): LiveKitSession {
  const lease = parseLiveKitLease(data, callId, clock);
  if (typeof data.participant_token !== 'string' || !data.participant_token || typeof data.server_url !== 'string') invalid();
  let url: URL;
  try { url = new URL(data.server_url as string); } catch { return invalid(); }
  if (url.username || url.password || url.search || url.hash || url.pathname !== '/' ||
      (url.protocol !== 'wss:' && !(url.protocol === 'ws:' && ['127.0.0.1', 'localhost', '[::1]', 'livekit'].includes(url.hostname)))) invalid();
  return { ...data, ...lease, join_deadline_ms: deadline(data.expires_at, clock, 60_000) } as LiveKitSession;
}
function parseLiveKitLease(data: Record<string, unknown>, callId: string, clock: ResponseClock): LiveKitLease {
  if (data.contract_version !== 'livekit-session-0.1' || data.transport !== 'LIVEKIT' || typeof data.consent_enabled !== 'boolean' ||
      data.controller !== 'AGENT' || data.call_session_id !== callId || !liveKitId(callId) || !liveKitId(data.session_id) ||
      !counter(data.generation) || (data.generation as number) < 1 || !counter(data.context_revision) || !counter(data.audio_epoch) ||
      typeof data.interrupt_requested !== 'boolean' || typeof data.interrupt_applied !== 'boolean' ||
      (data.interrupt_applied && !data.interrupt_requested) ||
      !['room_name', 'participant_identity', 'dispatch_id', 'agent_name', 'agent_identity'].every((key) => typeof data[key] === 'string' && (data[key] as string).trim().length > 0) ||
      data.agent_identity !== `qa-agent-${data.dispatch_id}`) invalid();
  return { ...data, lease_deadline_ms: deadline(data.lease_expires_at, clock, 45_000) } as LiveKitLease;
}

/** Same apiRequest/auth/envelope as the existing REST gateways; no retries. */
export const liveKitSessionGateway: LiveKitSessionGateway = {
  async interrupt(callId, sessionId, responseId, epoch) {
    if (!counter(epoch)) invalid();
    const data = readApiData(await apiRequest(`/api/v1/calls/${pathId(callId)}/livekit/interrupt`, {
      method: 'POST', json: { session_id: pathId(sessionId), response_id: pathId(responseId), audio_epoch: epoch },
    }));
    if (data.accepted !== true) invalid();
  },
  async playbackFinished(callId, sessionId, ack) {
    const response = await apiRequest(`/api/v1/calls/${pathId(callId)}/livekit/playback-finished`, {
      method: 'POST', json: { ...ack, session_id: pathId(sessionId) },
    });
    if ((response as { data?: { accepted?: boolean } }).data?.accepted !== true) invalid();
  },
  async join(callId, request) {
    if (!liveKitId(request.request_id) || !counter(request.expected_context_revision) || !counter(request.expected_audio_epoch) ||
        (request.previous_session_id !== undefined && !liveKitId(request.previous_session_id))) invalid();
    const started = performance.now();
    const response = responseData(await apiRequest(`/api/v1/calls/${pathId(callId)}/livekit/join`, { method: 'POST', json: request, timeoutMs: 30_000 }), started);
    const session = parseLiveKitSession(response.data, callId, response.clock);
    if (session.session_id !== request.request_id) invalid();
    return session;
  },
  async heartbeat(callId, sessionId) {
    const started = performance.now();
    const response = responseData(await apiRequest(`/api/v1/calls/${pathId(callId)}/livekit/heartbeat`, { method: 'POST', json: { session_id: pathId(sessionId) } }), started);
    const lease = parseLiveKitLease(response.data, callId, response.clock);
    if (lease.session_id !== sessionId) invalid();
    return lease;
  },
  async release(callId, sessionId) {
    const data = readApiData(await apiRequest(`/api/v1/calls/${pathId(callId)}/livekit/sessions/${pathId(sessionId)}`, { method: 'DELETE' }));
    if (data.released !== true) invalid();
  },
};
