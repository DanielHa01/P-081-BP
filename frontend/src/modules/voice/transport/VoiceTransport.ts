/** Adapter boundary. A production implementation must authenticate its session. */
export interface VoiceTransport {
  connect(options: { callId: string }): Promise<void>;
  /** Idempotent cleanup; must also cancel any pending connect/media acquisition. */
  disconnect(): void | Promise<void>;
  /** Register only. Do not emit synchronously until connect() is called. */
  onEvent(listener: (event: unknown) => void): () => void;
  /** Cancel queued playback immediately; never put raw audio in React state. */
  stopPlayback(): void;
  /** Ask the backend to cancel the current response; await its event/ack. */
  interrupt(): Promise<void>;
  setMicrophone?(enabled: boolean): void;
  resumeAudio?(): Promise<void>;
}
