import { parseVoiceEvent, type CallPhase, type TranscriptEntry } from "./types";

export type CallState = {
  callId: string | null;
  phase: CallPhase;
  lastSeq: number;
  seenEventIds: string[];
  transcript: TranscriptEntry[];
  partial: string;
  error: string | null;
  microphoneEnabled?: boolean;
  microphoneCapturing?: boolean;
  microphoneReason?: 'hidden' | 'recovering';
  confirmation?: 'reading' | 'ready';
  awaitingReply?: boolean;
  heardVoice?: boolean;
  playbackBlocked?: boolean;
};

export const initialCallState: CallState = {
  callId: null,
  phase: "idle",
  lastSeq: -1,
  seenEventIds: [],
  transcript: [],
  partial: '',
  error: null,
};

export type CallAction =
  | { type: "start"; callId: string }
  | { type: "stop" }
  | { type: "failure"; message: string }
  | { type: "event"; event: unknown };

export function callReducer(state: CallState, action: CallAction): CallState {
  if (action.type === "start") {
    return { ...initialCallState, callId: action.callId, phase: "connecting" };
  }
  if (action.type === "stop") return { ...state, phase: "ended", microphoneEnabled: undefined, microphoneCapturing: undefined,
    microphoneReason: undefined, awaitingReply: false, heardVoice: false, partial: '', playbackBlocked: false };
  if (action.type === "failure") {
    return { ...state, phase: "error", error: action.message, microphoneEnabled: undefined, microphoneCapturing: undefined,
      microphoneReason: undefined, awaitingReply: false, heardVoice: false, partial: '', playbackBlocked: false };
  }

  const event = parseVoiceEvent(action.event);
  if (
    !event || event.callId !== state.callId || event.seq <= state.lastSeq ||
    state.seenEventIds.includes(event.eventId) ||
    ["idle", "ended", "error"].includes(state.phase)
  ) return state;

  const next = {
    ...state,
    lastSeq: event.seq,
    seenEventIds: [...state.seenEventIds, event.eventId].slice(-128),
  };
  switch (event.type) {
    case "session.ready":
      return { ...next, phase: "listening" };
    case "mic.started":
      return { ...next, phase: "listening", microphoneCapturing: true };
    case "agent.stopped":
      return { ...next, phase: state.microphoneEnabled === undefined || state.microphoneCapturing ? 'listening'
        : 'ready', awaitingReply: false };
    case 'mic.state':
      return { ...next, microphoneEnabled: event.enabled, microphoneCapturing: event.capturing,
        microphoneReason: event.reason, confirmation: event.confirmation,
        phase: state.phase === 'speaking' ? 'speaking' : state.awaitingReply ? 'processing' : event.capturing ? 'listening' : 'ready' };
    case "mic.stopped":
      return { ...next, phase: "ready", partial: '', microphoneCapturing: false };
    case "mic.committed":
      return { ...next, phase: "processing", microphoneCapturing: false };
    case "agent.transcribing":
      return { ...next, heardVoice: true, error: null };
    case "agent.processing":
      return { ...next, phase: "processing", awaitingReply: true, heardVoice: false, error: null };
    case "agent.speaking":
      return { ...next, phase: "speaking", awaitingReply: false, heardVoice: false, error: null };
    case "voice.notice":
      return { ...next, error: event.message, awaitingReply: event.endsReply ? false : state.awaitingReply,
        heardVoice: event.endsInput || event.endsReply ? false : state.heardVoice,
        partial: event.endsInput ? '' : state.partial,
        phase: event.endsReply && state.phase === 'processing' ? (state.microphoneCapturing ? 'listening' : 'ready') : state.phase };
    case "session.reconnecting":
      return { ...next, phase: "reconnecting", partial: '', microphoneEnabled: undefined, microphoneCapturing: undefined,
        microphoneReason: undefined, awaitingReply: false, heardVoice: false };
    case "session.ended":
      return { ...next, phase: "ended", microphoneEnabled: undefined, microphoneCapturing: undefined,
        microphoneReason: undefined, awaitingReply: false, heardVoice: false, partial: '', playbackBlocked: false };
    case "session.error":
      return { ...next, phase: "error", error: event.message, microphoneEnabled: undefined, microphoneCapturing: undefined,
        microphoneReason: undefined, awaitingReply: false, heardVoice: false, partial: '', playbackBlocked: false };
    case "playback.blocked":
      return { ...next, playbackBlocked: event.blocked };
    case "transcript.final":
      return {
        ...next,
        partial: '',
        transcript: [...state.transcript, {
          id: event.eventId, speaker: event.speaker, text: event.text,
          ...(event.journalSeq === undefined ? {} : { journalSeq: event.journalSeq }),
        }].slice(-100),
      };
    case "transcript.partial":
      return { ...next, partial: event.text };
  }
}
