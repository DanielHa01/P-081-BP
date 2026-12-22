import { describe, expect, it } from "vitest";
import { callReducer, initialCallState } from "./session";
import { parseVoiceEvent } from "./types";

const event = { version: 1, callId: "call-a", eventId: "event-1", seq: 1, type: "session.ready" };

describe("voice session event contract", () => {
  it("rejects malformed and unsupported events", () => {
    expect(parseVoiceEvent({ ...event, version: 2 })).toBeNull();
    expect(parseVoiceEvent({ ...event, seq: 1.2 })).toBeNull();
    expect(parseVoiceEvent({ ...event, type: "transcript.final", text: "x", speaker: "unknown" })).toBeNull();
  });

  it("ignores another call, duplicate event ids and stale sequence numbers", () => {
    const connecting = callReducer(initialCallState, { type: "start", callId: "call-a" });
    const listening = callReducer(connecting, { type: "event", event });
    expect(listening.phase).toBe("listening");
    for (const invalid of [
      { ...event, callId: "call-b", seq: 2 },
      { ...event, seq: 2 },
      { ...event, eventId: "other", seq: 0 },
    ]) {
      expect(callReducer(listening, { type: "event", event: invalid })).toBe(listening);
    }
  });

  it("does not revive a stopped call when late events arrive", () => {
    const state = callReducer(initialCallState, { type: "start", callId: "call-a" });
    const stopped = callReducer(state, { type: "stop" });
    expect(callReducer(stopped, { type: "event", event })).toBe(stopped);
  });

  it("keeps transcript bounded and resets it for a new call", () => {
    let state = callReducer(initialCallState, { type: "start", callId: "call-a" });
    for (let seq = 1; seq <= 105; seq += 1) {
      state = callReducer(state, { type: "event", event: {
        ...event, seq, eventId: `event-${seq}`, type: "transcript.final", speaker: "agent", text: `line ${seq}`,
      } });
    }
    expect(state.transcript).toHaveLength(100);
    expect(state.transcript[0]?.text).toBe("line 6");
    expect(callReducer(state, { type: "start", callId: "call-b" }).transcript).toEqual([]);
  });
});
