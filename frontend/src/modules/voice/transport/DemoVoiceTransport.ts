import type { VoiceEvent } from "../model/types";
import type { VoiceTransport } from "./VoiceTransport";

type EventPayload = VoiceEvent extends infer Event
  ? Event extends VoiceEvent ? Omit<Event, "version" | "callId" | "eventId" | "seq"> : never
  : never;

/** UI simulation only: no microphone, network, recognition, or audio playback. */
export class DemoVoiceTransport implements VoiceTransport {
  private callId: string | null = null;
  private seq = 0;
  private listeners = new Set<(event: unknown) => void>();
  private timers = new Set<ReturnType<typeof setTimeout>>();
  private playbackTimers = new Set<ReturnType<typeof setTimeout>>();

  constructor(private readonly scenario: 'normal' | 'reconnect' | 'failure' = 'normal') {}

  async connect({ callId }: { callId: string }): Promise<void> {
    this.disconnect();
    this.callId = callId;
    this.seq = 0;
    this.later(100, () => {
      if (this.scenario === 'failure') {
        this.emit({ type: 'session.error', message: 'Lỗi kết nối thoại mô phỏng.' });
        return;
      }
      if (this.scenario === 'reconnect') this.emit({ type: 'session.reconnecting' });
      this.emit({ type: "session.ready" });
      this.later(250, () => {
        this.emit({
          type: "transcript.final", speaker: "customer",
          text: "[Ví dụ] Tôi cần được hỗ trợ.",
        });
        this.emit({ type: "agent.speaking" });
        this.later(650, () => {
          this.emit({
            type: "transcript.final", speaker: "agent",
            text: "[Ví dụ] Bác muốn đặt xe, hỏi giá hay xem chuyến đã đặt ạ?",
          });
          this.emit({ type: "agent.stopped" });
        }, true);
      });
    });
  }

  disconnect(): void {
    this.timers.forEach(clearTimeout);
    this.timers.clear();
    this.playbackTimers.clear();
    this.callId = null;
  }

  onEvent(listener: (event: unknown) => void): () => void {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  }

  stopPlayback(): void {
    this.playbackTimers.forEach((timer) => {
      clearTimeout(timer);
      this.timers.delete(timer);
    });
    this.playbackTimers.clear();
  }

  async interrupt(): Promise<void> {
    this.stopPlayback();
    this.emit({ type: "agent.stopped" });
  }

  private later(ms: number, action: () => void, playback = false): void {
    const timer = setTimeout(() => {
      this.timers.delete(timer);
      this.playbackTimers.delete(timer);
      if (this.callId) action();
    }, ms);
    this.timers.add(timer);
    if (playback) this.playbackTimers.add(timer);
  }

  private emit(payload: EventPayload): void {
    if (!this.callId) return;
    const seq = ++this.seq;
    const event: VoiceEvent = {
      ...payload, version: 1, callId: this.callId,
      eventId: `${this.callId}:${seq}`, seq,
    };
    this.listeners.forEach((listener) => { listener(event); });
  }
}
