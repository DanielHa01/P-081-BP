import type { VoiceTransport } from "./VoiceTransport";

export class UnavailableVoiceTransport implements VoiceTransport {
  async connect(): Promise<void> {
    throw new Error("Chưa tích hợp transport thoại. Cần backend xác thực và WebRTC/WebSocket adapter.");
  }
  disconnect(): void { /* No resources before a real adapter is configured. */ }
  onEvent(): () => void { return () => {}; }
  stopPlayback(): void { /* No audio playback in this adapter. */ }
  async interrupt(): Promise<void> {
    throw new Error("Chưa có phiên thoại thật để ngắt lời.");
  }
}
