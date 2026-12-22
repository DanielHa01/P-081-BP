export type CallPhase =
  | "idle"
  | "connecting"
  | "ready"
  | "listening"
  | "processing"
  | "speaking"
  | "reconnecting"
  | "ended"
  | "error";

export type TranscriptEntry = {
  id: string;
  speaker: "customer" | "agent" | "operator";
  text: string;
  journalSeq?: number;
};

type EventEnvelope = {
  version: 1;
  callId: string;
  eventId: string;
  /** Monotonically increasing within one call, including reconnects. */
  seq: number;
};

export type VoiceEvent = EventEnvelope &
  (
    | { type: "session.ready" | "session.reconnecting" | "session.ended" | "mic.started" | "mic.committed" | "mic.stopped" }
    | { type: "agent.transcribing" | "agent.processing" | "agent.speaking" | "agent.stopped" }
    | { type: "mic.state"; enabled: boolean; capturing: boolean; reason?: "hidden" | "recovering"; confirmation?: 'reading' | 'ready' }
    | { type: "session.error"; message: string }
    | { type: "playback.blocked"; blocked: boolean }
    | { type: "voice.notice"; message: string; endsInput?: boolean; endsReply?: boolean }
    | { type: "transcript.partial"; text: string }
    | {
        type: "transcript.final";
        speaker: TranscriptEntry["speaker"];
        text: string;
        journalSeq?: number;
      }
  );

export function parseVoiceEvent(value: unknown): VoiceEvent | null {
  if (typeof value !== "object" || value === null) return null;
  const item = value as Record<string, unknown>;
  if (
    item.version !== 1 ||
    typeof item.callId !== "string" || !item.callId ||
    typeof item.eventId !== "string" || !item.eventId ||
    !Number.isSafeInteger(item.seq) || (item.seq as number) < 0
  ) return null;

  switch (item.type) {
    case "session.ready":
    case "session.reconnecting":
    case "session.ended":
    case "mic.started":
    case "mic.committed":
    case "mic.stopped":
    case "agent.transcribing":
    case "agent.processing":
    case "agent.speaking":
    case "agent.stopped":
      return item as VoiceEvent;
    case "mic.state":
      return typeof item.enabled === 'boolean' && typeof item.capturing === 'boolean' && (!item.capturing || item.enabled) &&
        (item.confirmation === undefined || item.confirmation === 'reading' || item.confirmation === 'ready') &&
        (item.reason === undefined || (item.enabled && !item.capturing &&
          (item.reason === 'hidden' || item.reason === 'recovering')))
        ? item as VoiceEvent : null;
    case "session.error":
    case "voice.notice":
      return typeof item.message === "string" && item.message.length <= 1000 &&
        (item.type !== 'voice.notice' || ((item.endsReply === undefined || typeof item.endsReply === 'boolean') &&
          (item.endsInput === undefined || typeof item.endsInput === 'boolean')))
        ? item as VoiceEvent : null;
    case "playback.blocked":
      return typeof item.blocked === 'boolean' ? item as VoiceEvent : null;
    case "transcript.partial":
      return typeof item.text === "string" && item.text.length <= 4000 ? item as VoiceEvent : null;
    case "transcript.final":
      return (
        ["customer", "agent", "operator"].includes(item.speaker as string) &&
        typeof item.text === "string" && item.text.trim().length > 0 &&
        item.text.length <= 10000 &&
        (item.journalSeq === undefined || (Number.isSafeInteger(item.journalSeq) && (item.journalSeq as number) > 0))
      ) ? item as VoiceEvent : null;
    default:
      return null;
  }
}
