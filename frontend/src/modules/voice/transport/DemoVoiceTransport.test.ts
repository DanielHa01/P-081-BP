import { afterEach, describe, expect, it, vi } from "vitest";
import type { VoiceEvent } from "../model/types";
import { DemoVoiceTransport } from "./DemoVoiceTransport";

afterEach(() => { vi.useRealTimers(); });

describe("demo voice resource lifecycle", () => {
  it("cancels scheduled events on disconnect", async () => {
    vi.useFakeTimers();
    const adapter = new DemoVoiceTransport();
    const listener = vi.fn();
    adapter.onEvent(listener);
    await adapter.connect({ callId: "call-a" });
    adapter.disconnect();
    vi.runAllTimers();
    expect(listener).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("interrupt cancels the old response and confirms listening with an event", async () => {
    vi.useFakeTimers();
    const adapter = new DemoVoiceTransport();
    const events: VoiceEvent[] = [];
    adapter.onEvent((event) => { events.push(event as VoiceEvent); });
    await adapter.connect({ callId: "call-a" });
    vi.advanceTimersByTime(350);
    expect(events.at(-1)?.type).toBe("agent.speaking");
    adapter.stopPlayback();
    await adapter.interrupt();
    vi.runAllTimers();
    expect(events.at(-1)?.type).toBe("agent.stopped");
    expect(events.some((event) => event.type === "transcript.final" && event.speaker === "agent")).toBe(false);
    adapter.disconnect();
  });

  it("unsubscribe prevents a discarded screen from receiving events", async () => {
    vi.useFakeTimers();
    const adapter = new DemoVoiceTransport();
    const listener = vi.fn();
    const unsubscribe = adapter.onEvent(listener);
    await adapter.connect({ callId: "call-a" });
    unsubscribe();
    vi.runAllTimers();
    expect(listener).not.toHaveBeenCalled();
    adapter.disconnect();
  });

  it('emits reconnect and failure scenarios without leaving timers behind', async () => {
    vi.useFakeTimers();
    const reconnect = new DemoVoiceTransport('reconnect');
    const events: VoiceEvent[] = [];
    reconnect.onEvent((event) => events.push(event as VoiceEvent));
    await reconnect.connect({ callId: 'call-a' });
    vi.advanceTimersByTime(100);
    expect(events.map((event) => event.type)).toEqual(['session.reconnecting', 'session.ready']);
    reconnect.disconnect();
    const failure = new DemoVoiceTransport('failure');
    const failures: VoiceEvent[] = [];
    failure.onEvent((event) => failures.push(event as VoiceEvent));
    await failure.connect({ callId: 'call-b' });
    vi.runAllTimers();
    expect(failures[0]?.type).toBe('session.error');
    failure.disconnect();
    expect(vi.getTimerCount()).toBe(0);
  });
});
