import { apiRequest } from '@/shared/api';

type NativeEvent = {
  kind: 'connected' | 'connection_lost' | 'heartbeat_retry' | 'playback_blocked' |
    'rtp_first_playout' | 'presentation_playout' | 'candidate_pair';
  elapsed_ms?: number;
  candidate_type?: 'host' | 'srflx' | 'prflx' | 'relay';
  protocol?: 'udp' | 'tcp';
  relay_protocol?: 'udp' | 'tcp' | 'tls';
};

/** Send only bounded, same-origin telemetry for this server-enabled owner. */
export function nativeDiagnostics(callId: string, sessionId: string) {
  let count = 0;
  return (audioEpoch: number, event: NativeEvent, responseId?: string): void => {
    if (count >= 20) return;
    count += 1;
    void apiRequest(`/api/v1/calls/${encodeURIComponent(callId)}/livekit/client-diagnostics`, {
      method: 'POST', timeoutMs: 2500, renewAccessToken: false, keepCredentialOnUnauthorized: true,
      json: { session_id: sessionId, audio_epoch: audioEpoch, response_id: responseId, events: [event] },
    }).catch(() => { /* Observations cannot affect playback, ownership, or the UI. */ });
  };
}

/** Inspect only the selected candidate class. Never copy addresses, ports, or stats IDs. */
export function nativeCandidatePair(report: RTCStatsReport | undefined): NativeEvent | undefined {
  let selected: string | undefined;
  report?.forEach(stat => {
    if (stat.type === 'transport' && typeof stat.selectedCandidatePairId === 'string') {
      selected = stat.selectedCandidatePairId;
    }
  });
  const pair = selected ? report?.get(selected) : undefined;
  const local = pair?.type === 'candidate-pair' ? report?.get(pair.localCandidateId) : undefined;
  if (local?.type !== 'local-candidate') return;
  const { candidateType, protocol, relayProtocol } = local;
  if (candidateType !== 'host' && candidateType !== 'srflx' && candidateType !== 'prflx' &&
      candidateType !== 'relay') return;
  return {
    kind: 'candidate_pair', candidate_type: candidateType,
    ...(protocol === 'udp' || protocol === 'tcp' ? { protocol } : {}),
    ...(candidateType === 'relay' && (relayProtocol === 'udp' || relayProtocol === 'tcp' || relayProtocol === 'tls')
      ? { relay_protocol: relayProtocol } : {}),
  };
}
