import { liveKitId, type LiveKitPlaybackAck } from '../api/livekit-session.gateway';
import { qaDiagnostic, qaReason } from './qa-diagnostics';

const samplesPerFrame = 320;
const maxFrames = 3000;
type Presentation = Omit<LiveKitPlaybackAck, 'last_chunk_index'>;
type Pending = { binding: Presentation; frames: Int16Array[]; source?: AudioBufferSourceNode; finished?: boolean };

/** Finite, ordered PCM from the authenticated agent. A continuous RTP track has no response boundary. */
export class LiveKitPresentationPlayback {
  private context?: AudioContext;
  private pending?: Pending;
  private completion?: ReturnType<typeof setTimeout>;
  private startCheck?: ReturnType<typeof setTimeout>;
  private readonly retiredPlaybacks = new Set<string>();

  constructor(
    private readonly epoch: number,
    private readonly allowed: () => boolean,
    private readonly acknowledge: (ack: LiveKitPlaybackAck) => Promise<void>,
    private readonly unavailable: () => void,
    private readonly diagSession?: string,
    private readonly onPlayback?: (playing: boolean) => void,
    private readonly onBlocked?: () => void,
  ) {}

  get responseId(): string | undefined { return this.pending?.binding.response_id; }
  get blocked(): boolean { return !!this.pending?.finished && this.context?.state !== 'running'; }

  interrupt(): void {
    this.stop();
  }

  async resume(): Promise<void> {
    if (!this.context) {
      this.context = new AudioContext();
      qaDiagnostic({ kind: 'audio_context', state: this.context.state as 'suspended' | 'running' | 'closed', target: 'presentation' }, undefined, this.diagSession);
      this.context.onstatechange = () => {
        qaDiagnostic({ kind: 'audio_context', state: this.context?.state as 'suspended' | 'running' | 'closed', target: 'presentation' },
          this.pending?.binding.response_id, this.diagSession);
        if (this.context?.state !== 'running' && this.pending?.source) this.fail();
      };
    }
    const context = this.context;
    try {
      await context.resume();
    } catch (error) {
      qaDiagnostic({ kind: 'audio_resume', state: 'error', reason: qaReason(error), target: 'presentation' }, undefined, this.diagSession);
      throw error;
    }
    if (this.context !== context) return;
    qaDiagnostic({ kind: 'audio_resume', state: context.state as 'suspended' | 'running' | 'closed', target: 'presentation' }, undefined, this.diagSession);
    const pending = this.pending;
    if (pending?.finished && !pending.source && this.allowed()) this.playWhenReady(pending);
  }

  receive(bytes: Uint8Array): void {
    try {
      if (!this.allowed() || bytes.length > 2048) throw new Error();
      const packet = JSON.parse(new TextDecoder().decode(bytes));
      if (this.retiredPlaybacks.has(packet.playback_id)) return;
      if (packet.type === 'rtc.playback.cancelled') {
        if (this.pending?.binding.playback_id === packet.playback_id) this.stop();
        return;
      }
      if (packet.type === 'rtc.playback.started') {
        const { response_id, playback_id, audio_epoch, context_revision, confirmation_request_id } = packet;
        if (this.pending || !liveKitId(response_id) || !liveKitId(playback_id) || audio_epoch !== this.epoch ||
            !Number.isSafeInteger(context_revision) || context_revision < 0 ||
            (confirmation_request_id !== null && !liveKitId(confirmation_request_id))) throw new Error();
        this.pending = { binding: { response_id, playback_id, audio_epoch, context_revision, confirmation_request_id }, frames: [] };
        return;
      }
      const pending = this.pending;
      if (!pending || packet.playback_id !== pending.binding.playback_id || pending.finished) throw new Error();
      if (packet.type === 'rtc.playback.frame') {
        if (packet.chunk_index !== pending.frames.length || pending.frames.length >= maxFrames ||
            typeof packet.pcm !== 'string' || packet.pcm.length !== 856) throw new Error();
        const binary = atob(packet.pcm);
        if (binary.length !== samplesPerFrame * 2) throw new Error();
        const frame = new Int16Array(samplesPerFrame);
        for (let i = 0; i < frame.length; i += 1) frame[i] = binary.charCodeAt(i * 2) | (binary.charCodeAt(i * 2 + 1) << 8);
        pending.frames.push(frame);
      } else if (packet.type === 'rtc.playback.finished') {
        if (!pending.frames.length || packet.last_chunk_index !== pending.frames.length - 1 ||
            packet.response_id !== pending.binding.response_id || packet.audio_epoch !== this.epoch) throw new Error();
        pending.finished = true;
        this.playWhenReady(pending);
      } else {
        throw new Error();
      }
    } catch {
      this.fail();
    }
  }

  private playWhenReady(pending: Pending): void {
    if (this.context?.state === 'running') this.play(pending);
    else this.onBlocked?.();
  }

  private play(pending: Pending): void {
    const context = this.context;
    if (!context || context.state !== 'running') {
      qaDiagnostic({ kind: 'playback', state: 'error', reason: 'not_running', target: 'presentation',
        detail_code: context ? 'start_without_context' : 'resume_not_called' }, pending.binding.response_id, this.diagSession);
    }
    if (!context || context.state !== 'running' || !this.allowed()) throw new Error();
    const buffer = context.createBuffer(1, pending.frames.length * samplesPerFrame, 16000);
    const samples = buffer.getChannelData(0);
    pending.frames.forEach((frame, index) => {
      frame.forEach((sample, offset) => { samples[index * samplesPerFrame + offset] = sample / 32768; });
    });
    const ack = { ...pending.binding, last_chunk_index: pending.frames.length - 1 };
    pending.frames = [];
    const source = context.createBufferSource();
    pending.source = source;
    source.buffer = buffer;
    source.connect(context.destination);
    const start = context.currentTime + 0.05;
    const end = start + buffer.duration;
    const verifyStart = () => {
      if (this.pending !== pending || !this.allowed() || context.state !== 'running') return;
      const outputTime = context.getOutputTimestamp().contextTime ?? 0;
      if (outputTime >= end) return;
      if (outputTime >= start) this.onPlayback?.(true);
      else this.startCheck = setTimeout(verifyStart, 25);
    };
    source.onended = () => {
      source.disconnect();
      const deadline = performance.now() + 3000;
      const verifyOutput = () => {
        if (this.pending !== pending) return;
        if (!this.allowed() || context.state !== 'running' || performance.now() >= deadline) { this.fail(); return; }
        if ((context.getOutputTimestamp().contextTime ?? 0) < end) {
          this.completion = setTimeout(verifyOutput, 25);
          return;
        }
        this.retiredPlaybacks.add(pending.binding.playback_id);
        this.pending = undefined;
        clearTimeout(this.startCheck);
        this.onPlayback?.(false);
        void this.acknowledge(ack).catch(() => this.fail());
      };
      verifyOutput();
    };
    qaDiagnostic({ kind: 'playback', state: 'started', target: 'presentation', value: ack.last_chunk_index + 1 },
      pending.binding.response_id, this.diagSession);
    source.start(start);
    this.startCheck = setTimeout(verifyStart, 25);
  }

  stop(): void {
    clearTimeout(this.completion);
    clearTimeout(this.startCheck);
    const source = this.pending?.source;
    if (this.pending) this.retiredPlaybacks.add(this.pending.binding.playback_id);
    this.pending = undefined;
    if (source) {
      source.onended = null;
      source.stop();
      source.disconnect();
      this.onPlayback?.(false);
    }
  }

  close(): void {
    this.stop();
    if (this.context) void this.context.close().catch(() => {});
    this.context = undefined;
  }

  private fail(): void {
    qaDiagnostic({ kind: 'playback', state: 'failed', target: 'presentation' }, this.pending?.binding.response_id, this.diagSession);
    this.stop();
    this.unavailable();
  }
}
