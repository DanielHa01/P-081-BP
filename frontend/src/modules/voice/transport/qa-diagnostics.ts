import { apiRequest } from '@/shared/api';

/**
 * QA-build-only browser diagnostics. Independent of booking ACK and consent: it only observes, sends fixed enums and
 * integers, never awaits in a caller's path, never throws, and disables itself after repeated failures.
 * Production builds omit VITE_QA_DIAGNOSTICS, so no request is ever made.
 */
export type QaDiagnostic = {
  kind: 'audio_context' | 'audio_resume' | 'playback' | 'microphone' | 'speaker' | 'connection' | 'disconnect' | 'ui' |
    'rtp_outbound';
  state?: 'suspended' | 'running' | 'closed' | 'interrupted' | 'granted' | 'denied' | 'connecting' | 'connected' |
    'reconnecting' | 'disconnected' | 'failed' | 'checking' | 'new' | 'clicked' | 'not_clicked' | 'started' | 'ended' | 'error';
  reason?: 'not_allowed' | 'not_running' | 'not_found' | 'not_readable' | 'aborted' | 'overconstrained' | 'media_error' |
    'client_initiated' | 'server_shutdown' | 'participant_removed' | 'duplicate_identity' | 'join_failure' |
    'connection_timeout' | 'unknown';
  target?: 'presentation' | 'element' | 'microphone' | 'speaker' | 'peer' | 'room';
  detail_code?: 'resume_not_called' | 'play_rejected' | 'start_without_context' | 'device_missing' | 'sink_unsupported' |
    'ice_failed' | 'dtls_failed';
  elapsed_ms?: number;
  value?: number;
  /** kind 'rtp_outbound' only: counter deltas over `elapsed_ms`; numbers only, never audio. */
  packets?: number;
  bytes?: number;
  audio_level_milli?: number;
};

const enabled = import.meta.env.VITE_QA_DIAGNOSTICS === '1';
const batchSize = 8;
const maxQueue = 32;
const maxFailures = 5;
let binding: { callId: string; sessionId: string } | null = null;
let queue: Array<{ event: QaDiagnostic; responseId?: string }> = [];
let timer: ReturnType<typeof setTimeout> | undefined;
let failures = 0;

export function bindQaDiagnostics(callId: string | null, sessionId?: string): void {
  if (!enabled) return;
  const next = callId && sessionId ? { callId, sessionId } : null;
  // Events queued for one session must never be sent under another (or after cleanup).
  if (!next || !binding || binding.callId !== next.callId || binding.sessionId !== next.sessionId) queue = [];
  binding = next;
}

/** Map a DOMException/Error name to the closed reason set; never forwards messages. */
export function qaReason(error: unknown): QaDiagnostic['reason'] {
  const name = error instanceof Error ? error.name : '';
  const known: Record<string, QaDiagnostic['reason']> = {
    NotAllowedError: 'not_allowed', SecurityError: 'not_allowed', NotFoundError: 'not_found',
    NotReadableError: 'not_readable', AbortError: 'aborted', OverconstrainedError: 'overconstrained',
  };
  return known[name] ?? 'unknown';
}

/** `sessionId` ties an asynchronous callback to the session that created it: a late one is dropped, never re-attributed. */
export function qaDiagnostic(event: QaDiagnostic, responseId?: string, sessionId?: string): void {
  if (!enabled || !binding || failures >= maxFailures) return;
  if (sessionId !== undefined && sessionId !== binding.sessionId) return;
  try {
    if (queue.length >= maxQueue) queue.shift();
    queue.push({ event: { ...event }, responseId });
    timer ??= setTimeout(flush, 400);
  } catch { /* Diagnostics never affect the voice path. */ }
}

function flush(): void {
  timer = undefined;
  const current = binding;
  if (!current || !queue.length) return;
  // One response id per request, so an event is never attributed to another response.
  const responseId = queue[0].responseId;
  const batch: typeof queue = [];
  while (queue.length && batch.length < batchSize && queue[0].responseId === responseId) batch.push(queue.shift()!);
  const body = { session_id: current.sessionId, ...(responseId ? { response_id: responseId } : {}), events: batch.map((item) => item.event) };
  void apiRequest(`/api/v1/calls/${encodeURIComponent(current.callId)}/livekit/client-diagnostics`, {
    method: 'POST', json: body, timeoutMs: 3000, renewAccessToken: false, keepCredentialOnUnauthorized: true,
  }).then(() => { failures = 0; }, () => { failures += 1; });
  if (queue.length && failures < maxFailures) timer = setTimeout(flush, 400);
}

export function resetQaDiagnosticsForTests(): void {
  binding = null; queue = []; failures = 0; clearTimeout(timer); timer = undefined;
}

const rtpIntervalMs = 1000;
const rtpMaxSamples = 600;

/**
 * Samples outbound audio RTP counter deltas of the published mic. Numbers only; one getStats in flight at a time;
 * nothing is emitted after stop; stops itself after a bounded number of samples; never throws.
 * `audio_level_milli` is the media-source level (what the page captured), distinct from the outbound-rtp counters.
 */
export function startQaRtpSampler(sender: { getStats?: () => Promise<RTCStatsReport> } | undefined, sessionId: string): () => void {
  if (!enabled || !sender?.getStats) return () => {};
  let previous: { packets: number; bytes: number; at: number } | undefined;
  let samples = 0;
  let stopped = false;
  let inFlight = false;
  const clamp = (value: number, max: number) => Math.min(Math.max(Math.trunc(value), 0), max);
  const stop = () => { stopped = true; clearInterval(handle); };
  const tick = () => {
    if (stopped || inFlight) return;
    if (samples >= rtpMaxSamples) { stop(); return; }
    samples += 1;
    inFlight = true;
    void sender.getStats!().then((report) => {
      if (stopped) return;
      let level = Number.NaN;
      report.forEach((stat) => { if (stat.type === 'media-source' && stat.kind === 'audio') level = Number(stat.audioLevel); });
      report.forEach((stat) => {
        if (stat.type !== 'outbound-rtp' || stat.kind !== 'audio') return;
        const packets = Number(stat.packetsSent), bytes = Number(stat.bytesSent), at = performance.now();
        if (!Number.isFinite(packets) || !Number.isFinite(bytes)) return;
        if (previous && packets >= previous.packets && bytes >= previous.bytes) {
          qaDiagnostic({
            kind: 'rtp_outbound', target: 'microphone', elapsed_ms: clamp(at - previous.at, 3_600_000),
            packets: clamp(packets - previous.packets, 1_000_000), bytes: clamp(bytes - previous.bytes, 100_000_000),
            ...(Number.isFinite(level) ? { audio_level_milli: clamp(level * 1000, 1000) } : {}),
          }, undefined, sessionId);
        }
        previous = { packets, bytes, at };
      });
    }).catch(() => { /* diagnostics only */ }).finally(() => { inFlight = false; });
  };
  const handle = setInterval(tick, rtpIntervalMs);
  return stop;
}
