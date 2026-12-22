import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import schema from '../../../../../docs/contracts/reference/voice-events.schema.json';
import type { TranscriptEntry, VoiceEvent } from '../model/types';

type ObjectValue = Record<string, unknown>;
export type WireEvent = { type: string; call_session_id: string; event_id: string; seq?: number; payload: ObjectValue };
export type VoiceEventData = VoiceEvent extends infer Event
  ? Event extends VoiceEvent ? Omit<Event, 'version' | 'callId' | 'eventId' | 'seq'> : never
  : never;

const ajv = new Ajv2020({ strict: false });
addFormats(ajv);
const validate = ajv.compile<WireEvent>(schema);

export function parseServerFrame(data: unknown, callId: string): WireEvent | null {
  if (typeof data !== 'string' || data.length > 16_384) return null;
  try {
    const event: unknown = JSON.parse(data);
    return validate(event) && event.type.startsWith('server.') && event.call_session_id === callId ? event : null;
  } catch { return null; }
}

export function journalTranscript(event: ObjectValue, callId: string): TranscriptEntry | null {
  const frame = parseServerFrame(JSON.stringify({
    version: '1.0', type: event.event_type, event_id: event.event_id, call_session_id: event.call_session_id,
    occurred_at: event.occurred_at, seq: event.seq, payload: event.payload,
  }), callId);
  if (frame?.type !== 'server.transcript.final' || !frame.seq || !String(frame.payload.text_redacted).trim()) return null;
  return {
    id: frame.event_id,
    speaker: frame.payload.speaker === 'OPERATOR' ? 'operator' : 'customer',
    text: String(frame.payload.text_redacted),
    journalSeq: frame.seq,
  };
}
