import captureUrl from './pcm-capture.worklet.js?url';
import type { VoiceTransport } from './VoiceTransport';
import type { TranscriptEntry } from '../model/types';
import { parseServerFrame, type VoiceEventData, type WireEvent } from './voice-wire';
import { readVoiceJournal } from './voice-journal';
import { outputPerformanceTime, timingFields } from './client-voice-timing';

type ObjectValue = Record<string, unknown>;
type Role = 'CUSTOMER' | 'OPERATOR';
type Hooks = {
  origin: string;
  role: Role;
  continuousTurns?: boolean;
  issueTicket(callId: string): Promise<ObjectValue>;
  getCall(callId: string): Promise<ObjectValue>;
  listEvents?(callId: string, cursor: number): Promise<ObjectValue>;
  onServerChange?(event: string, payload: ObjectValue): void;
  onTranscript?(entry: TranscriptEntry): void;
  onMicLevel?(level: number): void;
  onRemoteLevel?(level: number): void;
  requireHumanController?: boolean;
  onPlaybackActivity?(playing: boolean): void;
};
type ResponseAudio = {
  id: string; epoch: number; next: number; last?: number; nodes: Set<AudioBufferSourceNode>;
  endsAt: number; interrupted: boolean; drainTimer?: ReturnType<typeof setTimeout>;
  startupLead: number;
  timing?: { firstReceived?: number; firstAt?: number; speechEndAt?: number; started?: boolean; timer?: ReturnType<typeof setTimeout> };
};

const RATE = 16000;
const MAX_BUFFER = 64 * 1024;
const RELAY_FRAME_MS = 20;
const RELAY_BURST_FRAMES = 2;
const RELAY_MAX_CAPTURE_AGE = .08;
const RELAY_MAX_BUFFER = 4 * 1024;
const PLAYBACK_LEAD_SECONDS = .025;
const TTS_STARTUP_LEAD_SECONDS = .65;
const OUTPUT_DRAIN_TIMEOUT_MS = 2000;
const MIC_START_TIMEOUT_MS = 2000;
const LOOPBACK_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);

export function checkedVoiceUrl(value: string, origin: string, hostname = location.hostname): URL {
  const url = new URL(value);
  if (url.origin !== origin || url.username || url.password || url.search || url.hash ||
      url.pathname !== '/api/v1/voice-stream' ||
      (url.protocol !== 'wss:' && !(url.protocol === 'ws:' && LOOPBACK_HOSTS.has(url.hostname) &&
        LOOPBACK_HOSTS.has(hostname)))) throw new Error('Unknown voice origin');
  return url;
}

export class WebSocketVoiceTransport implements VoiceTransport {
  private callId = '';
  private socket?: WebSocket;
  private context?: AudioContext;
  private playbackMeter?: AnalyserNode;
  private meterFrame = 0;
  private microphone?: MediaStream;
  private source?: MediaStreamAudioSourceNode;
  private capture?: AudioWorkletNode;
  private openTimer?: ReturnType<typeof setTimeout>;
  private retryTimer?: ReturnType<typeof setTimeout>;
  private micStartTimer?: ReturnType<typeof setTimeout>;
  private heartbeat?: ReturnType<typeof setInterval>;
  private ready = false;
  private retried = false;
  private closed = false;
  private seq = 0;
  private cursor = 0;
  private epoch = -1;
  private lastPong = 0;
  private pingNonce = '';
  private controller = '';
  private relayGeneration?: string;
  private relayBudget = RELAY_BURST_FRAMES;
  private relayBudgetAt = 0;
  private microphoneRequested = false;
  private microphoneRecovering = false;
  private turn?: { id: string; next: number };
  private retryOffer?: string;
  private confirmation?: { id: string; revision: number; status: 'reading' | 'ready' };
  private inputId?: string;
  private clientTiming = false;
  private timingHint?: { responseId: string; speechEndAt: number };
  private readonly captureAnchors = new Map<string, number>();
  private response?: ResponseAudio;
  private listener?: (event: unknown) => void;
  private readonly seen = new Set<string>();

  constructor(private readonly hooks: Hooks) {}

  onEvent(listener: (event: unknown) => void): () => void {
    this.listener = listener;
    return () => { if (this.listener === listener) this.listener = undefined; };
  }

  async connect({ callId }: { callId: string }): Promise<void> {
    this.callId = callId;
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) {
      this.fail('Trình duyệt chưa hỗ trợ microphone trong kết nối này.');
      return;
    }
    let resumed: Promise<boolean> | undefined;
    try {
      this.context = new AudioContext({ sampleRate: RATE });
      resumed = this.context.resume().then(() => true, () => false);
      this.microphone = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true }, video: false });
      if (this.closed) { this.microphone.getTracks().forEach((track) => track.stop()); return; }
      this.microphone.getAudioTracks().forEach((track) => {
        track.enabled = false;
        track.onended = () => this.fail('Microphone đã ngắt. Hãy kiểm tra thiết bị rồi thử lại.');
      });
      if (!await resumed || this.context.state !== 'running' || this.context.sampleRate !== RATE) {
        this.fail('Không thể mở âm thanh. Hãy kiểm tra quyền phát âm thanh rồi thử lại.');
        return;
      }
      if (this.closed) return;
      await this.context.audioWorklet.addModule(captureUrl);
      if (this.closed) return;
      this.source = this.context.createMediaStreamSource(this.microphone);
      document.addEventListener('visibilitychange', this.onVisibility);
      await this.open();
    } catch (error) {
      if (this.closed) return;
      this.fail(error instanceof DOMException && ['NotAllowedError', 'NotFoundError', 'NotReadableError'].includes(error.name)
        ? 'Không mở được microphone. Kiểm tra quyền và thiết bị hoặc dùng nhập tay.'
        : 'Máy chủ thoại chưa sẵn sàng. Bạn có thể thử lại hoặc tiếp tục bằng thao tác có sẵn.');
    }
  }

  disconnect(): void {
    this.closed = true;
    clearTimeout(this.retryTimer);
    this.releaseSocket();
    this.microphone?.getTracks().forEach((track) => { track.onended = null; track.stop(); });
    this.microphone = undefined;
    this.source?.disconnect();
    this.source = undefined;
    if (this.context && this.context.state !== 'closed') void this.context.close().catch(() => {});
    this.context = undefined;
    document.removeEventListener('visibilitychange', this.onVisibility);
  }

  setMicrophone(enabled: boolean): void {
    if (this.continuous || this.controller === 'HUMAN') this.microphoneRequested = enabled;
    if (!this.ready) return;
    if (this.continuous) {
      if (!enabled) { this.microphoneRecovering = false; this.endTurn(false); this.showMicrophone(); return; }
      if (this.turn?.next === 0) this.endTurn(false);
      this.startRequestedMicrophone();
      return;
    } else if (!enabled) { this.endTurn(true); return; }
    this.startTurn();
  }

  private get continuous(): boolean {
    return this.hooks.continuousTurns === true && this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT';
  }

  private showMicrophone(): void {
    const capturing = !!this.turn?.next;
    const reason = !this.microphoneRequested || capturing ? undefined : document.hidden ? 'hidden'
      : this.microphoneRecovering ? 'recovering' : undefined;
    this.emit({ type: 'mic.state', enabled: this.microphoneRequested, capturing, reason, confirmation: this.confirmation?.status });
  }

  private startRequestedMicrophone(continuationOf?: string): void {
    const context = this.context;
    if (context && this.ready && !document.hidden && this.microphoneRequested && context.state !== 'running') {
      this.microphoneRecovering = true;
      this.showMicrophone();
      void context.resume().then(() => {
        if (this.context === context && this.ready && this.continuous) this.startTurn();
      }).catch(() => { /* The visible mic control can retry under a user gesture. */ });
      return;
    }
    this.startTurn(continuationOf);
    if (!this.turn) this.showMicrophone();
  }

  private startTurn(continuationOf?: string): void {
    if (this.turn || !this.context || this.context.state !== 'running' || !this.source || document.hidden) return;
    if ((this.hooks.role === 'OPERATOR' && this.controller !== 'HUMAN') || this.controller === 'WAITING_HUMAN') return;
    if (this.continuous && !this.microphoneRequested) return;
    if (this.controller === 'HUMAN' && (!this.relayGeneration || !this.microphoneRequested)) return;
    const relay = this.relayGeneration ? { relay_generation: this.relayGeneration } : {};
    const liveRelay = this.controller === 'HUMAN';
    const turn = { id: crypto.randomUUID(), next: 0 };
    this.turn = turn;
    const capture = new AudioWorkletNode(this.context, 'gsm08-pcm-capture', {
      channelCount: 1, channelCountMode: 'explicit', processorOptions: { liveRelay, timing: !liveRelay },
    });
    this.capture = capture;
    capture.port.onmessage = ({ data }: MessageEvent<unknown>) => {
      if (this.turn !== turn || this.capture !== capture) return;
      let pcm = data;
      if (liveRelay) {
        capture.port.postMessage(null);
        const packet = data as { pcm?: unknown; capturedAt?: unknown } | undefined;
        if (!packet || typeof packet.capturedAt !== 'number' || !this.context ||
          this.context.currentTime - packet.capturedAt > RELAY_MAX_CAPTURE_AGE || document.hidden ||
          !this.microphoneRequested || this.relayGeneration !== relay.relay_generation ||
          !this.socket || this.socket.bufferedAmount >= RELAY_MAX_BUFFER || !this.takeRelayFrame()) return;
        pcm = packet.pcm;
      } else if (data && typeof data === 'object' && 'pcm' in data && 'capturedAt' in data) {
        pcm = data.pcm;
        if (!turn.next && typeof data.capturedAt === 'number' && Number.isFinite(data.capturedAt)) {
          this.captureAnchors.set(turn.id, data.capturedAt);
          if (this.captureAnchors.size > 16) this.captureAnchors.delete(this.captureAnchors.keys().next().value!);
        }
      }
      if (!(pcm instanceof ArrayBuffer) || pcm.byteLength !== 640) return;
      if (turn.next === 0 && !this.send('client.audio.start', {
        turn_id: turn.id, ...relay, ...(continuationOf ? { continuation_of: continuationOf } : {}),
      })) return;
      if (this.hooks.onMicLevel && turn.next % 4 === 0) {
        const samples = new DataView(pcm);
        let energy = 0;
        for (let offset = 0; offset < samples.byteLength; offset += 2) {
          const sample = samples.getInt16(offset, true) / 32768;
          energy += sample * sample;
        }
        this.hooks.onMicLevel(Math.min(1, 5 * Math.sqrt(energy / (samples.byteLength / 2))));
      }
      const encoded = btoa(String.fromCharCode(...new Uint8Array(pcm)));
      if (!this.send('client.audio.append', { turn_id: turn.id, chunk_index: turn.next, pcm_s16le_base64: encoded, ...relay })) return;
      if (++turn.next === 1) {
        clearTimeout(this.micStartTimer);
        this.microphoneRecovering = false;
        if (this.continuous) this.showMicrophone();
        else this.emit({ type: 'mic.started' });
      }
    };
    capture.onprocessorerror = () => this.fail('Microphone không thể gửi âm thanh. Vui lòng thử lại.');
    this.source.connect(capture);
    // The processor emits PCM on its port and silence on its output.
    capture.connect(this.context.destination);
    this.microphone?.getAudioTracks().forEach((track) => { track.enabled = true; });
    if (this.continuous) {
      this.showMicrophone();
      this.micStartTimer = setTimeout(() => {
        if (this.turn !== turn || turn.next) return;
        this.endTurn(false);
        this.microphoneRecovering = true;
        this.showMicrophone();
        this.emit({ type: 'voice.notice', message: 'Mic chưa gửi âm thanh. Bấm bật lại microphone.' });
      }, MIC_START_TIMEOUT_MS);
    }
  }

  private takeRelayFrame(): boolean {
    const now = performance.now();
    this.relayBudget = Math.min(RELAY_BURST_FRAMES, this.relayBudget + (now - this.relayBudgetAt) / RELAY_FRAME_MS);
    this.relayBudgetAt = now;
    if (this.relayBudget < 1) return false;
    this.relayBudget--;
    return true;
  }

  stopPlayback(): void {
    this.clearConfirmation();
    const response = this.response;
    if (!response || response.interrupted) return;
    response.interrupted = true;
    clearTimeout(response.timing?.timer);
    clearTimeout(response.drainTimer);
    response.drainTimer = undefined;
    response.nodes.forEach((node) => { node.onended = null; node.stop(); node.disconnect(); });
    response.nodes.clear();
    this.hooks.onPlaybackActivity?.(false);
    this.stopPlaybackMeter();
  }

  private stopPlaybackMeter(): void {
    window.cancelAnimationFrame(this.meterFrame);
    this.meterFrame = 0;
    this.playbackMeter?.disconnect();
    this.playbackMeter = undefined;
    this.hooks.onRemoteLevel?.(0);
  }

  private playbackOutput(context: AudioContext): AudioNode {
    if (!this.hooks.onRemoteLevel) return context.destination;
    if (this.playbackMeter) return this.playbackMeter;
    const meter = context.createAnalyser();
    meter.fftSize = 512;
    meter.connect(context.destination);
    this.playbackMeter = meter;
    const samples = new Float32Array(meter.fftSize);
    let level = 0;
    const read = () => {
      meter.getFloatTimeDomainData(samples);
      const energy = samples.reduce((sum, value) => sum + value * value, 0);
      level = level * .72 + Math.min(1, 5 * Math.sqrt(energy / samples.length)) * .28;
      this.hooks.onRemoteLevel?.(level);
      this.meterFrame = window.requestAnimationFrame(read);
    };
    this.meterFrame = window.requestAnimationFrame(read);
    return meter;
  }

  private clearConfirmation(): void {
    if (!this.confirmation) return;
    this.confirmation = undefined;
    if (this.continuous) this.showMicrophone();
  }

  async interrupt(): Promise<void> {
    const response = this.response;
    if (!response || response.interrupted) return;
    this.stopPlayback();
    this.send('client.interrupt', { response_id: response.id, audio_epoch: response.epoch });
  }

  private readonly onVisibility = () => {
    if (this.continuous) {
      if (document.hidden) { this.endTurn(false); this.showMicrophone(); }
      else if (this.ready && this.microphoneRequested) this.startRequestedMicrophone();
    } else if (this.controller === 'HUMAN') {
      if (document.hidden) this.endTurn(true);
      else if (this.ready && this.microphoneRequested) this.startTurn();
    } else if (document.hidden && this.turn) { this.endTurn(false); this.emit({ type: 'mic.stopped' }); }
  };

  private async open(): Promise<void> {
    const ticket = await this.hooks.issueTicket(this.callId);
    if (this.closed) return;
    const url = checkedVoiceUrl(String(ticket.websocket_url), this.hooks.origin);
    const validity = Date.parse(String(ticket.expires_at)) - Date.now();
    if (ticket.call_session_id !== this.callId || ticket.participant_role !== this.hooks.role ||
      typeof ticket.ticket !== 'string' || ticket.ticket.length < 24 || ticket.ticket.length > 512 ||
      !Number.isFinite(validity) || validity <= 0 || validity > 35_000) throw new Error('Invalid stream ticket');
    if (!this.retried) this.cursor = Number(ticket.resume_after_seq);
    const socket = new WebSocket(url);
    this.socket = socket;
    let pendingFrames = Promise.resolve();
    let frameCount = 0;
    const attachTimeout = () => { if (this.socket === socket) this.lost(); };
    this.openTimer = setTimeout(attachTimeout, Math.min(5000, validity));
    socket.onopen = () => {
      if (this.socket !== socket) return;
      this.send('client.session.start', { ticket: ticket.ticket, resume_after_seq: this.cursor });
    };
    socket.onmessage = ({ data }) => {
      if (this.socket !== socket) return;
      const receivedAt = performance.now();
      const event = parseServerFrame(data, this.callId);
      if (!event || this.seen.has(event.event_id)) return;
      this.seen.add(event.event_id);
      if (this.seen.size > 512) this.seen.delete(this.seen.values().next().value!);
      if (++frameCount > 256) { this.fail('Máy chủ đang gửi quá nhiều dữ liệu thoại. Vui lòng thử lại.'); return; }
      pendingFrames = pendingFrames.then(async () => {
        if (this.socket === socket) await this.receive(event, socket, receivedAt);
      }).catch(() => {
        if (this.socket === socket) this.fail('Không thể đồng bộ phiên thoại.');
      }).finally(() => { frameCount--; });
    };
    socket.onclose = () => { if (this.socket === socket) this.lost(); };
  }

  private async receive(event: WireEvent, socket: WebSocket, receivedAt: number): Promise<void> {
    const payload = event.payload;
    if (event.type === 'server.session.ready' && !this.ready) {
      const expectsHuman = this.hooks.role === 'OPERATOR' || this.hooks.requireHumanController === true;
      if (payload.actor_role !== this.hooks.role || (payload.controller === 'HUMAN') !== expectsHuman) {
        this.fail('Quyền phiên thoại không hợp lệ.'); return;
      }
      this.epoch = Number(payload.audio_epoch);
      this.controller = String(payload.controller);
      if (this.retried || payload.replay_status === 'RESYNC_REQUIRED') {
        const call = await this.hooks.getCall(this.callId);
        if (this.socket !== socket) return;
        if (call.call_session_id !== this.callId || call.status === 'ENDED') throw new Error('Call ended');
        await this.replay(socket);
        if (this.socket !== socket) return;
        this.hooks.onServerChange?.('server.state.updated', {});
      }
      // During a normal start the ticket cursor is the lower bound. A server
      // may send catch-up durable events after ready, through last_event_seq.
      if (payload.replay_status === 'RESYNC_REQUIRED') this.cursor = Math.max(this.cursor, Number(payload.last_event_seq));
      clearTimeout(this.openTimer);
      this.ready = true;
      this.lastPong = Date.now();
      this.heartbeat = setInterval(() => {
        if (Date.now() - this.lastPong >= 45_000) { this.lost(); return; }
        this.pingNonce = crypto.randomUUID();
        this.send('client.ping', { nonce: this.pingNonce });
      }, 15_000);
      this.emit({ type: 'mic.stopped' });
      if (!this.retried) this.setMicrophone(true);
      else if (this.continuous) this.startRequestedMicrophone();
      return;
    }
    if (event.type === 'server.error') {
      if (payload.code === 'TTS_FAILED' && payload.recovery_action === 'RETURN_TO_CALL') {
        if (!this.ready || this.hooks.role !== 'CUSTOMER' || this.controller !== 'AGENT') return;
        this.stopPlayback();
        this.response = undefined;
        this.emit({ type: this.continuous ? 'agent.stopped' : this.turn ? 'mic.started' : 'mic.stopped' });
        this.emit({ type: 'voice.notice', message: 'Không phát được lời đáp. Bạn có thể nói tiếp.' });
      } else if (payload.recovery_action === 'REPEAT_UTTERANCE' && this.ready) {
        const lostProof = this.confirmation?.status === 'ready' &&
          (payload.code === 'REPEAT_UTTERANCE' || payload.code === 'VOICE_TURN_FAILED');
        if (lostProof || payload.code === 'VOICE_TURN_FAILED') {
          this.clearConfirmation();
        }
        const continuationOf = payload.code === 'REPEAT_UTTERANCE' ? this.retryOffer : undefined;
        this.endTurn(false);
        if (this.continuous) {
          this.microphoneRecovering = payload.code === 'INPUT_TIMEOUT' && this.microphoneRequested;
          this.startRequestedMicrophone(continuationOf);
        } else this.emit({ type: 'mic.stopped' });
        if (payload.code === 'WAIT_FOR_AGENT') {
          this.emit({ type: 'voice.notice', message: 'Đợi trợ lý nói xong rồi hãy nói lại.', endsInput: true });
        } else if (payload.code === 'INPUT_TIMEOUT') {
          if (this.microphoneRequested) this.emit({ type: 'voice.notice', message: 'Mic vừa bị gián đoạn. Bạn nói lại nhé.' });
        } else {
          const message = lostProof ? 'Lượt xác nhận chưa thành công. Bác có thể yêu cầu đọc lại thông tin.' : String(payload.message);
          this.emit({ type: 'voice.notice', message, endsReply: true });
        }
      } else this.fail('Phiên thoại gặp lỗi. Hãy thử lại hoặc chuyển sang nhập tay nếu phiên cho phép.');
      return;
    }
    if (!this.ready || (event.seq !== undefined && event.seq <= this.cursor)) return;
    if (event.seq !== undefined) this.cursor = event.seq;
    if (typeof payload.audio_epoch === 'number' && payload.audio_epoch < this.epoch) return;
    switch (event.type) {
      case 'server.telemetry.ready':
        this.clientTiming = this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT';
        break;
      case 'server.telemetry.speech_end': {
        if (!this.clientTiming || payload.audio_epoch !== this.epoch) break;
        const anchor = this.captureAnchors.get(String(payload.turn_id));
        if (anchor !== undefined) {
          this.timingHint = { responseId: String(payload.response_id), speechEndAt: anchor + Number(payload.speech_end_sample) / RATE };
        }
        break;
      }
      case 'server.pong': if (payload.nonce === this.pingNonce) this.lastPong = Date.now(); break;
      case 'server.input.confirmation': {
        if (!this.continuous || payload.audio_epoch !== this.epoch) break;
        const id = String(payload.response_id);
        if (payload.status === 'READING' && this.response?.id === id && !this.response.interrupted) {
          this.confirmation = { id, revision: Number(payload.context_revision), status: 'reading' };
        } else if (this.confirmation?.id === id && this.confirmation.revision === payload.context_revision && !this.response) {
          if (payload.status === 'READY') this.confirmation.status = 'ready';
          else if (payload.status === 'UNAVAILABLE') {
            this.clearConfirmation();
            this.emit({ type: 'voice.notice', message: 'Thông tin xác nhận đã thay đổi. Bác có thể yêu cầu đọc lại.' });
          }
        }
        this.showMicrophone();
        break;
      }
      case 'server.input.retry':
        if (this.continuous && this.microphoneRequested && !document.hidden && this.turn && this.turn.id === payload.turn_id) {
          this.retryOffer = this.turn.id;
        }
        break;
      case 'server.input.started':
        this.inputId = String(payload.turn_id);
        if (this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT' && payload.speaker === 'CUSTOMER' &&
            payload.turn_id === this.turn?.id) {
          this.emit({ type: 'agent.transcribing' });
        }
        break;
      case 'server.transcript.partial':
        if (this.hooks.role === 'OPERATOR' && !this.hooks.listEvents) break;
        if (payload.turn_id === this.inputId || payload.turn_id === this.turn?.id) this.emit({ type: 'transcript.partial', text: String(payload.text) }, event.event_id);
        break;
      case 'server.transcript.caption':
        if (this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT' && payload.audio_epoch === this.epoch) {
          this.emitTranscript({ id: event.event_id, text: String(payload.text),
            speaker: payload.speaker === 'AGENT' ? 'agent' : 'customer' });
        }
        break;
      case 'server.transcript.final':
        if (this.hooks.role === 'OPERATOR' && !this.hooks.listEvents) break;
        if (this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT' && payload.speaker === 'CUSTOMER' &&
            (payload.turn_id === this.turn?.id || payload.turn_id === this.inputId)) {
          this.clearConfirmation();
          this.emit({ type: 'agent.processing' });
        }
        if (payload.turn_id === this.turn?.id) {
          this.endTurn(false);
          if (this.continuous) this.startTurn();
        }
        if (payload.turn_id === this.inputId) this.inputId = undefined;
        this.emitTranscript({ id: event.event_id, text: String(payload.text_redacted),
          speaker: payload.speaker === 'OPERATOR' ? 'operator' : 'customer', journalSeq: event.seq });
        if (!this.response && !this.turn) {
          if (this.continuous) this.showMicrophone();
          else this.emit({ type: 'mic.stopped' });
        }
        break;
      case 'server.human.peer':
        if (this.controller !== 'HUMAN' || payload.audio_epoch !== this.epoch) break;
        this.endTurn(false);
        this.stopPlayback();
        this.response = undefined;
        this.relayGeneration = typeof payload.relay_generation === 'string' ? payload.relay_generation : undefined;
        this.emit({ type: 'mic.stopped' });
        this.startTurn();
        break;
      case 'server.response.started':
        if (payload.kind === 'HUMAN_AUDIO' && !this.relayGeneration) break;
        if (payload.audio_epoch !== this.epoch || (payload.kind === 'HUMAN_AUDIO') !== (this.controller === 'HUMAN') || this.controller === 'WAITING_HUMAN') break;
        this.stopPlayback();
        this.response = {
          id: String(payload.response_id), epoch: this.epoch, next: 0, nodes: new Set(), endsAt: 0, interrupted: false,
          startupLead: payload.kind === 'AGENT_TTS' ? TTS_STARTUP_LEAD_SECONDS : PLAYBACK_LEAD_SECONDS,
          timing: payload.kind === 'AGENT_TTS' && this.clientTiming ? {
            speechEndAt: this.timingHint?.responseId === payload.response_id ? this.timingHint?.speechEndAt : undefined,
          } : undefined,
        };
        this.timingHint = undefined;
        this.emit({ type: 'agent.speaking' });
        break;
      case 'server.audio.chunk': this.play(payload, receivedAt); break;
      case 'server.response.finished':
        if (this.response?.id === payload.response_id && this.response?.epoch === payload.audio_epoch) {
          const response = this.response;
          if (response) { response.last = Number(payload.last_chunk_index); this.ackPlayback(response); }
        }
        break;
      case 'server.audio.cancelled': {
        const epoch = Number(payload.audio_epoch);
        if (epoch !== this.epoch || this.confirmation?.id === payload.response_id) this.clearConfirmation();
        if (this.response && (this.response.id === payload.response_id || this.response.epoch < epoch)) {
          this.stopPlayback(); this.response = undefined;
          if (this.continuous) this.emit({ type: 'agent.stopped' });
        }
        this.epoch = epoch;
        if (!this.continuous) this.emit({ type: this.turn ? 'mic.started' : 'mic.stopped' });
        break;
      }
      case 'server.state.updated':
        if (this.confirmation && payload.context_revision !== this.confirmation.revision) this.clearConfirmation();
        if (payload.audio_epoch !== this.epoch) {
          const hadResponse = !!this.response;
          this.stopPlayback(); this.response = undefined; this.epoch = Number(payload.audio_epoch);
          if (this.continuous) {
            if (hadResponse) this.emit({ type: 'agent.stopped' });
          } else { this.endTurn(false); this.emit({ type: 'mic.stopped' }); }
        }
        this.hooks.onServerChange?.(event.type, payload);
        break;
      case 'server.handoff.updated':
        this.stopPlayback();
        this.response = undefined;
        if (this.continuous) {
          this.setMicrophone(false);
          this.controller = 'WAITING_HUMAN';
          this.emit({ type: 'agent.stopped' });
        } else this.endTurn(false);
        this.hooks.onServerChange?.(event.type, payload);
        break;
      case 'server.confirmation.ready':
      case 'server.booking.updated':
        this.hooks.onServerChange?.(event.type, payload);
        break;
    }
  }

  private async replay(socket: WebSocket): Promise<void> {
    if (!this.hooks.listEvents) return;
    await readVoiceJournal(this.callId, this.cursor, this.hooks.listEvents, () => this.socket === socket, (entries, cursor) => {
      for (const entry of entries) {
        if (!this.seen.has(entry.id)) this.emitTranscript(entry);
      }
      this.cursor = cursor;
    });
  }

  private emitTranscript({ id, ...entry }: TranscriptEntry): void {
    this.emit({ type: 'transcript.final', ...entry }, id);
    if (entry.journalSeq !== undefined && entry.text.trim()) this.hooks.onTranscript?.({ id, ...entry });
  }

  private play(payload: ObjectValue, receivedAt: number): void {
    const response = this.response;
    const context = this.context;
    if (!response || !context || response.interrupted || payload.response_id !== response.id || payload.audio_epoch !== response.epoch ||
      Number(payload.chunk_index) < response.next) return;
    if (context.state !== 'running' || payload.chunk_index !== response.next || response.nodes.size >= 250) {
      this.playbackError('Phát âm thanh bị gián đoạn. Hãy thử lại phiên thoại.');
      return;
    }
    const pcm = Uint8Array.from(atob(String(payload.pcm_s16le_base64)), (char) => char.charCodeAt(0));
    if (pcm.byteLength !== 640) { this.playbackError('Khung âm thanh không hợp lệ.'); return; }
    const samples = new DataView(pcm.buffer);
    const buffer = context.createBuffer(1, 320, RATE);
    const output = buffer.getChannelData(0);
    for (let index = 0; index < 320; index++) output[index] = samples.getInt16(index * 2, true) / 32768;
    const node = context.createBufferSource();
    node.buffer = buffer;
    node.connect(this.playbackOutput(context));
    const now = context.currentTime;
    // The first TTS burst leaves room for subsequent packets without delaying human relay.
    const at = response.next === 0 || response.endsAt < now ? now + response.startupLead : response.endsAt;
    response.endsAt = at + buffer.duration;
    if (!response.nodes.size) this.hooks.onPlaybackActivity?.(true);
    response.nodes.add(node);
    response.next++;
    node.onended = () => {
      node.disconnect();
      response.nodes.delete(node);
      if (!response.nodes.size && this.response === response) {
        this.hooks.onPlaybackActivity?.(false);
        this.stopPlaybackMeter();
      }
      this.ackPlayback(response);
    };
    node.start(at);
    if (response.next === 1 && response.timing) {
      response.timing.firstReceived = receivedAt;
      response.timing.firstAt = at;
      this.sendPlaybackTiming(response, 'first_received', receivedAt, 'browser_monotonic');
      this.observePlaybackStart(response, context);
    }
  }

  private observePlaybackStart(response: ResponseAudio, context: AudioContext): void {
    const timing = response.timing;
    if (!timing || timing.started || timing.firstAt === undefined || timing.firstReceived === undefined) return;
    if (this.response !== response || response.interrupted) return;
    const timestamp = context.getOutputTimestamp?.();
    const estimate = outputPerformanceTime(timing.firstAt, timestamp);
    if (estimate !== undefined && (timestamp?.contextTime ?? 0) >= timing.firstAt) {
      timing.started = true;
      this.sendPlaybackTiming(response, 'playback_started', estimate, 'audio_output_estimate');
      return;
    }
    // This poll does not drive playback. Skip timing when the context never exposes a usable output clock.
    if (performance.now() - timing.firstReceived < 4000) {
      timing.timer = setTimeout(() => this.observePlaybackStart(response, context), 20);
    }
  }

  private sendPlaybackTiming(
    response: ResponseAudio,
    stage: 'first_received' | 'playback_started' | 'playback_completed',
    stamp: number,
    clock: 'browser_monotonic' | 'audio_output_estimate' | 'audio_schedule_estimate',
  ): void {
    const audio = response.timing;
    const socket = this.socket;
    if (audio?.firstReceived === undefined || !socket || socket.readyState !== WebSocket.OPEN ||
      socket.bufferedAmount >= RELAY_MAX_BUFFER || document.hidden) return;
    const speechEnd = audio.speechEndAt !== undefined && this.context ?
      outputPerformanceTime(audio.speechEndAt, this.context.getOutputTimestamp?.()) : undefined;
    const fields = timingFields(audio.firstReceived, stamp, clock, speechEnd);
    if (!fields) return;
    // Telemetry uses a separate best-effort write. Congestion must never stop the call.
    try {
      socket.send(JSON.stringify({
        version: '1.0', type: 'client.telemetry.playback', event_id: crypto.randomUUID(),
        call_session_id: this.callId, payload: { response_id: response.id, audio_epoch: response.epoch, stage, ...fields },
      }));
    } catch { /* This optional measurement may be dropped during socket closure. */ }
  }

  private playbackError(message: string): void {
    if (this.hooks.role === 'CUSTOMER' && this.controller === 'AGENT') {
      void this.interrupt();
      this.emit({ type: 'voice.notice', message, endsReply: true });
    } else this.fail(message);
  }

  private ackPlayback(response: ResponseAudio): void {
    const context = this.context;
    const last = response.last;
    if (this.response !== response || response.interrupted || !context || last === undefined ||
      response.nodes.size || response.next !== last + 1 || response.drainTimer !== undefined) return;

    // Source nodes can end before their last samples reach the output device.
    const latencies = [context.baseLatency, context.outputLatency].filter((value) => Number.isFinite(value) && value >= 0);
    const waitMs = Math.ceil(1000 * latencies.reduce((sum, value) => sum + value, 0));
    const deadline = performance.now() + OUTPUT_DRAIN_TIMEOUT_MS;
    const checkDrain = () => {
      response.drainTimer = undefined;
      if (this.response !== response || response.interrupted || response.last !== last ||
        response.nodes.size || response.next !== last + 1) return;
      if (performance.now() >= deadline || context.state !== 'running') {
        void this.interrupt();
        return;
      }
      const timestamp = context.getOutputTimestamp?.();
      const time = timestamp?.contextTime;
      const hasTimestamp = time !== undefined && Number.isFinite(time) &&
        timestamp?.performanceTime !== undefined && Number.isFinite(timestamp.performanceTime) && timestamp.performanceTime > 0;
      const drained = hasTimestamp ? time >= response.endsAt : latencies.length > 0;
      if (!drained) { response.drainTimer = setTimeout(checkDrain, 20); return; }
      this.observePlaybackStart(response, context);
      clearTimeout(response.timing?.timer);
      this.response = undefined;
      if (this.controller !== 'HUMAN' && !this.send('client.playback.finished', {
        response_id: response.id, audio_epoch: response.epoch, last_chunk_index: last,
      })) return;
      const completion = outputPerformanceTime(response.endsAt, timestamp);
      this.sendPlaybackTiming(response, 'playback_completed', completion ?? performance.now(),
        completion !== undefined ? 'audio_output_estimate' : 'audio_schedule_estimate');
      this.emit({ type: this.continuous ? 'agent.stopped' : this.turn ? 'mic.started' : 'mic.stopped' });
    };
    response.drainTimer = setTimeout(checkDrain, Math.max(20, Math.min(waitMs, OUTPUT_DRAIN_TIMEOUT_MS)));
  }

  private endTurn(commit: boolean): void {
    clearTimeout(this.micStartTimer);
    this.retryOffer = undefined;
    const turn = this.turn;
    this.turn = undefined;
    if (turn) this.hooks.onMicLevel?.(0);
    if (!this.continuous || !this.ready || !this.microphoneRequested || document.hidden) {
      this.microphone?.getAudioTracks().forEach((track) => { track.enabled = false; });
    }
    if (this.capture) {
      this.capture.port.onmessage = null;
      this.capture.onprocessorerror = null;
      this.source?.disconnect(this.capture);
      this.capture.disconnect();
      this.capture.port.close();
      this.capture = undefined;
    }
    if (!commit || !turn) return;
    if (turn.next) {
      const relay = this.relayGeneration ? { relay_generation: this.relayGeneration } : {};
      if (!this.send('client.audio.commit', { turn_id: turn.id, last_chunk_index: turn.next - 1, ...relay })) return;
      this.emit({ type: this.controller === 'HUMAN' ? 'mic.stopped' : 'mic.committed' });
    } else this.emit({ type: 'mic.stopped' });
  }

  private send(type: string, payload: ObjectValue): boolean {
    const socket = this.socket;
    if (!socket || socket.readyState !== WebSocket.OPEN) return false;
    const frame = JSON.stringify({ version: '1.0', type, event_id: crypto.randomUUID(), call_session_id: this.callId, payload });
    if (socket.bufferedAmount + new TextEncoder().encode(frame).byteLength > MAX_BUFFER) { this.lost(); return false; }
    socket.send(frame);
    return true;
  }

  private releaseSocket(preserveMicrophone = false): void {
    this.ready = false;
    this.relayGeneration = undefined;
    this.clientTiming = false;
    this.timingHint = undefined;
    this.captureAnchors.clear();
    this.stopPlayback();
    this.response = undefined;
    if (!preserveMicrophone) this.microphoneRequested = false;
    this.microphoneRecovering = false;
    this.endTurn(false);
    this.inputId = undefined;
    clearTimeout(this.openTimer);
    clearInterval(this.heartbeat);
    const socket = this.socket;
    this.socket = undefined;
    if (!socket) return;
    socket.onopen = socket.onmessage = socket.onclose = null;
    socket.close();
  }

  private lost(): void {
    this.releaseSocket((this.continuous || this.controller === 'HUMAN') && !this.retried);
    if (this.closed) return;
    if (this.retried) { this.fail('Đã mất kết nối thoại. Vui lòng thử lại.'); return; }
    this.retried = true;
    this.emit({ type: 'session.reconnecting' });
    this.retryTimer = setTimeout(() => { void this.open().catch(() => this.fail('Máy chủ thoại chưa sẵn sàng.')); }, 500);
  }

  private fail(message: string): void {
    if (this.closed) return;
    this.emit({ type: 'session.error', message });
    this.disconnect();
  }

  private emit(data: VoiceEventData, eventId = crypto.randomUUID() as string): void {
    this.listener?.({ ...data, version: 1, callId: this.callId, eventId, seq: ++this.seq });
  }
}
