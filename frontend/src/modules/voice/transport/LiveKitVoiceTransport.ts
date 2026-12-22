import type { LocalAudioTrack, RemoteParticipant, RemoteTrack, RemoteTrackPublication, Room } from 'livekit-client';
import { ApiError } from '@/shared/api';
import { liveKitId, liveKitSessionGateway, type LiveKitSession, type LiveKitSessionGateway } from '../api/livekit-session.gateway';
import type { VoiceTransport } from './VoiceTransport';
import { LiveKitPresentationPlayback } from './LiveKitPresentationPlayback';
import { bindQaDiagnostics, qaDiagnostic, qaReason, startQaRtpSampler, type QaDiagnostic } from './qa-diagnostics';
import { nativeCandidatePair, nativeDiagnostics } from './native-diagnostics';

type Snapshot = Record<string, unknown>;
type Owner = Pick<LiveKitSession, 'session_id'>;
export type LiveKitCaptureSettings = Pick<MediaTrackSettings, 'echoCancellation' | 'noiseSuppression' | 'autoGainControl' | 'sampleRate' | 'channelCount'>;
export type VoiceDeviceLocationRequest = { callId: string; revision: number; audioEpoch: number; isCurrent: () => boolean };
type Options = {
  getCall: (callId: string) => Promise<Snapshot>;
  playoutDelaySeconds?: number;
  startWithMedia?: boolean;
  resumeAfterRefresh?: boolean;
  onCallChange?: () => void;
  onDeviceLocationRequest?: (request: VoiceDeviceLocationRequest) => void;
  onMicLevel?: (level: number) => void;
  gateway?: LiveKitSessionGateway;
  createRoom?: () => Room;
  createMicrophone?: () => Promise<LocalAudioTrack>;
  onCaptureSettings?: (settings: LiveKitCaptureSettings | null) => void;
  onPlaybackBlocked?: (blocked: boolean) => void;
  onPlaybackActivity?: (playing: boolean) => void;
  onCleanupFailure?: () => void;
};
type Attempt = {
  callId: string; cancelled: boolean; connected: boolean; room?: Room; session?: LiveKitSession;
  previous?: Owner; requestedSessionId?: string; joinSettled?: boolean;
  microphone?: LocalAudioTrack; microphoneVersion: number; requestingMicrophone: boolean;
  removeMicrophoneListeners?: () => void;
  localVerified?: boolean; localSid?: string; leaseDeadlineMs?: number;
  agentSid?: string; publication?: RemoteTrackPublication;
  output?: { track: RemoteTrack; element: HTMLMediaElement };
  outputMuted?: boolean;
  wantsMicrophone: boolean;
  responseId?: string;
  finishedResponseId?: string;
  interruptedResponse?: string;
  retiredResponses: Set<string>;
  locationResponse?: string;
  locationRequests: Set<string>;
  ending?: boolean;
  recovering?: boolean;
  recoveryTimer?: ReturnType<typeof setTimeout>;
  recoveryMediaClose?: Promise<void>;
  heartbeatRetried?: boolean;
  journalSeq?: number;
  rtpPlaying?: boolean;
  presentationPlaying?: boolean;
  outputSampler?: ReturnType<typeof setInterval>;
  diagnostics?: ReturnType<typeof nativeDiagnostics>;
  timing?: { response: string; start: number; quiet: boolean };
  candidateSeen?: boolean;
  presentation?: LiveKitPresentationPlayback;
  priorMediaClose?: Promise<void>; removeListeners: Array<() => void>;
  heartbeat?: ReturnType<typeof setTimeout>; deadline?: ReturnType<typeof setTimeout>;
};

const disconnectReasons: Record<number, QaDiagnostic['reason']> = {
  1: 'client_initiated', 2: 'duplicate_identity', 3: 'server_shutdown', 4: 'participant_removed', 7: 'join_failure',
};
function disconnectReason(reason?: number): QaDiagnostic['reason'] {
  return (reason !== undefined && disconnectReasons[reason]) || 'unknown';
}

function transient(error: unknown): boolean {
  return (error instanceof ApiError && (error.status === undefined || error.status >= 500)) ||
    (error instanceof DOMException && error.name === 'TimeoutError');
}

/** Local media and customer-authenticated presentation playback. */
export class LiveKitVoiceTransport implements VoiceTransport {
  private readonly gateway: LiveKitSessionGateway;
  private readonly listeners = new Set<(event: unknown) => void>();
  private active: Attempt | null = null;
  private opening = false;
  private lastOwner?: { callId: string; owner: Owner };
  private readonly generations = new Map<string, number>();
  private recentRecoveries: number[] = [];
  private readonly teardowns = new Set<Promise<void>>();
  private sequence = 0;
  private sdk?: typeof import('livekit-client');

  constructor(private readonly options: Options) { this.gateway = options.gateway ?? liveKitSessionGateway; }
  onEvent(listener: (event: unknown) => void): () => void { this.listeners.add(listener); return () => { this.listeners.delete(listener); }; }
  private current(attempt: Attempt): boolean { return this.active === attempt && !attempt.cancelled; }
  private authorized(attempt: Attempt): boolean {
    if (!this.current(attempt) || attempt.ending || attempt.recovering) return false;
    if (attempt.localVerified && (attempt.room!.localParticipant.identity !== attempt.session!.participant_identity ||
        attempt.room!.localParticipant.sid !== attempt.localSid || attempt.room!.localParticipant.kind !== this.sdk!.ParticipantKind.STANDARD)) {
      this.fail(attempt, 'Không còn xác minh được quyền phiên thoại. Đã dừng âm thanh.'); return false;
    }
    if (attempt.leaseDeadlineMs !== undefined && performance.now() >= attempt.leaseDeadlineMs) {
      this.recover(attempt); return false;
    }
    return true;
  }

  private playbackBlocked(attempt: Attempt, blocked: boolean): void {
    if (!this.current(attempt) || attempt.ending) return;
    if (blocked && attempt.session) {
      attempt.diagnostics?.(attempt.session.audio_epoch, { kind: 'playback_blocked' });
    }
    this.options.onPlaybackBlocked?.(blocked);
    this.emit(attempt, 'playback.blocked', { blocked });
  }
  private emit(attempt: Attempt, type: string, payload: Record<string, unknown> = {}): void {
    if (!this.current(attempt)) return;
    const event = { version: 1, callId: attempt.callId, eventId: crypto.randomUUID(), seq: ++this.sequence, type, ...payload };
    for (const listener of this.listeners) listener(event);
  }
  private playback(attempt: Attempt, source: 'rtpPlaying' | 'presentationPlaying', playing: boolean): void {
    const wasPlaying = !!(attempt.rtpPlaying || attempt.presentationPlaying);
    attempt[source] = playing;
    const isPlaying = !!(attempt.rtpPlaying || attempt.presentationPlaying);
    if (isPlaying !== wasPlaying && this.current(attempt)) {
      this.options.onPlaybackActivity?.(isPlaying);
      this.emit(attempt, isPlaying ? 'agent.speaking' : 'agent.stopped');
    }
  }

  private observeFirstPlayout(attempt: Attempt, kind: 'rtp_first_playout' | 'presentation_playout', response?: string): void {
    const timing = attempt.timing;
    if (!timing || !response || response !== timing.response || !attempt.session) return;
    if (kind === 'rtp_first_playout' && (!timing.quiet || attempt.presentation?.responseId === response)) return;
    const elapsed = Math.round(performance.now() - timing.start);
    attempt.timing = undefined;
    if (elapsed >= 0 && elapsed <= 120_000) {
      attempt.diagnostics?.(attempt.session.audio_epoch, { kind, elapsed_ms: elapsed }, response);
    }
  }

  private receiveApplicationEvent(attempt: Attempt, bytes: Uint8Array): void {
    if (bytes.length > 8192 || !attempt.connected || !this.authorized(attempt)) return;
    try {
      const { type, audio_epoch: epoch, text, speaker, message, response_id: response, endsInput, endsReply,
        session_id: sessionId, context_revision: revision } =
        JSON.parse(new TextDecoder().decode(bytes));
      if (epoch !== attempt.session?.audio_epoch) return;
      switch (type) {
        case 'server.response.started':
          this.startResponse(attempt, response);
          break;
        case 'server.response.finished':
          if (liveKitId(response)) {
            attempt.retiredResponses.add(response);
            attempt.finishedResponseId = response;
            if (response === attempt.responseId) {
              attempt.responseId = undefined;
              if (attempt.timing?.response === response) attempt.timing = undefined;
              if (!attempt.rtpPlaying && !attempt.presentationPlaying) this.emit(attempt, 'agent.stopped');
            }
          }
          break;
        case 'server.state.updated':
          // The worker can independently mark a playable response on this existing event.
          // This restores RTP only; finite presentation ACKs still require real output.
          if (attempt.interruptedResponse) this.startResponse(attempt, response);
          this.options.onCallChange?.();
          break;
        case 'ui.request_device_location': {
          const session = attempt.session;
          if (!session || sessionId !== session.session_id || !liveKitId(response) || !Number.isSafeInteger(revision) ||
              revision < session.context_revision || attempt.retiredResponses.has(response) ||
              attempt.locationRequests.has(response)) break;
          attempt.locationRequests.add(response);
          attempt.locationResponse = response;
          this.options.onDeviceLocationRequest?.({
            callId: attempt.callId, revision, audioEpoch: epoch,
            isCurrent: () => this.authorized(attempt) && attempt.connected &&
              attempt.locationResponse === response && attempt.interruptedResponse !== response,
          });
          break;
        }
        case 'agent.processing':
        case 'agent.transcribing':
          attempt.locationResponse = undefined;
          this.emit(attempt, type);
          break;
        case 'transcript.partial':
          if (typeof text === 'string' && text.length <= 2000) this.emit(attempt, type, { text });
          break;
        case 'transcript.final':
          if (typeof text === 'string' && text.length <= 2000 && (speaker === 'agent' || speaker === 'customer')) {
            this.emit(attempt, type, { text, speaker });
          }
          break;
        case 'session.error':
          if (typeof message === 'string' && message.length > 0 && message.length <= 200) void this.finish(attempt, message);
          break;
        case 'voice.notice':
          if (typeof message === 'string' && message.length > 0 && message.length <= 200) {
            this.emit(attempt, type, { message,
              ...(typeof endsInput === 'boolean' ? { endsInput } : {}),
              ...(typeof endsReply === 'boolean' ? { endsReply } : {}) });
          }
          break;
      }
    } catch { /* Ignore malformed data packets. */ }
  }
  private startResponse(attempt: Attempt, response: unknown): void {
    if (!liveKitId(response) || response === attempt.interruptedResponse || attempt.retiredResponses.has(response)) return;
    if (attempt.locationResponse !== response) attempt.locationResponse = undefined;
    if (attempt.responseId && response !== attempt.responseId) attempt.retiredResponses.add(attempt.responseId);
    if (attempt.diagnostics && attempt.responseId !== response) {
      attempt.timing = { response, start: performance.now(), quiet: !attempt.rtpPlaying && !attempt.interruptedResponse };
    }
    attempt.responseId = response;
    attempt.interruptedResponse = undefined;
    if (attempt.output) attempt.output.element.muted = !!attempt.outputMuted;
  }

  private refreshOwner(callId: string, owner?: Owner | null): Owner | undefined {
    if (!this.options.resumeAfterRefresh || !liveKitId(callId)) return;
    try {
      // The UUID is only a compare-and-swap hint, never a credential or RTC grant.
      const key = `gsm08.livekit.owner.${callId}`;
      if (owner === null) sessionStorage.removeItem(key);
      else if (owner) sessionStorage.setItem(key, owner.session_id);
      const id = sessionStorage.getItem(key);
      return liveKitId(id) ? { session_id: id } : undefined;
    } catch { return undefined; }
  }
  private snapshot(data: Snapshot, callId: string): { revision: number; epoch: number; cursor?: number } {
    if (data.call_session_id !== callId || data.status !== 'ACTIVE' || data.voice_mode !== 'LIVE' ||
        !Number.isSafeInteger(data.context_revision) || (data.context_revision as number) < 0 ||
        !Number.isSafeInteger(data.audio_epoch) || (data.audio_epoch as number) < 0) {
      throw new ApiError('Cuộc gọi không còn do trợ lý điều khiển.', 409, 'VOICE_OWNER_STALE');
    }
    return { revision: data.context_revision as number, epoch: data.audio_epoch as number,
      cursor: Number.isSafeInteger(data.last_event_seq) ? data.last_event_seq as number : undefined };
  }
  async connect({ callId }: { callId: string }): Promise<void> {
    await this.open(callId, undefined, this.refreshOwner(callId));
  }

  /** A new generation must compare-and-swap the previous owner on the server. */
  async reconnect(callId = this.lastOwner?.callId): Promise<void> {
    const previous = this.active;
    if (this.opening || !callId || (previous && previous.callId !== callId)) throw new Error('LIVEKIT_RECONNECT_UNAVAILABLE');
    await this.open(callId, previous ?? undefined, this.lastOwner?.callId === callId ? this.lastOwner.owner : undefined);
  }
  private async open(callId: string, previous?: Attempt, owner?: Owner): Promise<void> {
    if (!liveKitId(callId) || this.opening || (this.active && !previous)) throw new Error('LIVEKIT_JOIN_UNAVAILABLE');
    this.opening = true;
    const lastOwner = this.lastOwner;
    this.options.onCaptureSettings?.(null);
    this.options.onPlaybackActivity?.(false);
    const attempt: Attempt = { callId, cancelled: false, connected: false, previous: owner ?? previous?.session,
      microphoneVersion: 0, requestingMicrophone: false, removeListeners: [], retiredResponses: new Set(), locationRequests: new Set(),
      wantsMicrophone: previous?.wantsMicrophone ?? !!this.options.startWithMedia };
    this.active = attempt;
    try {
      while (this.teardowns.size) await Promise.all([...this.teardowns]);
      if (previous) {
        previous.cancelled = true;
        attempt.priorMediaClose = previous.recoveryMediaClose ?? this.closeMedia(previous);
        await attempt.priorMediaClose;
      }
      if (!this.current(attempt)) return;
      if (previous || owner) this.emit(attempt, 'session.reconnecting');
      const currentCall = await this.readRecoverySnapshot(attempt, !!previous?.recovering);
      if (!this.current(attempt)) return;
      if (this.endFromSnapshot(attempt, currentCall)) return;
      const snapshot = this.snapshot(currentCall, callId);
      // Do not abort this mutation on UI cancellation: a late grant must be released.
      attempt.requestedSessionId = crypto.randomUUID();
      // An uncertain request UUID is a cleanup/reconnect handle, never generation 0.
      // Keep the confirmed floor separately, including after a lost HTTP response.
      this.lastOwner = { callId, owner: { session_id: attempt.requestedSessionId } };
      let session: LiveKitSession;
      try {
        session = await this.gateway.join(callId, { request_id: attempt.requestedSessionId,
          expected_context_revision: snapshot.revision, expected_audio_epoch: snapshot.epoch,
          ...(attempt.previous ? { previous_session_id: attempt.previous.session_id } : {}) });
      } finally { attempt.joinSettled = true; }
      attempt.session = session;
      bindQaDiagnostics(callId, session.session_id);
      if (session.generation <= (this.generations.get(callId) ?? 0)) throw new Error('LIVEKIT_GENERATION_REGRESSED');
      this.generations.set(callId, session.generation);
      this.lastOwner = { callId, owner: { session_id: session.session_id } };
      if (!this.current(attempt)) { await this.releaseLease(attempt); return; }
      this.refreshOwner(callId, session);
      const joinedSnapshot = this.snapshot(await this.options.getCall(callId), callId);
      if (!this.current(attempt)) { await this.releaseLease(attempt); return; }
      if (session.context_revision !== joinedSnapshot.revision || session.audio_epoch !== joinedSnapshot.epoch ||
          (attempt.previous && session.session_id === attempt.previous.session_id)) {
        throw new Error('LIVEKIT_SCOPE_MISMATCH');
      }
      attempt.previous = undefined;
      this.setDeadline(attempt, session.lease_deadline_ms);
      this.scheduleHeartbeat(attempt);
      // Keep the SDK out of ordinary WS screens, including Vite development loads.
      const sdk = await import('livekit-client');
      if (!this.authorized(attempt)) return;
      this.sdk = sdk;
      const { Room, RoomEvent } = sdk;
      const room = this.options.createRoom?.() ?? new Room({ webAudioMix: false, reconnectPolicy: { nextRetryDelayInMs: () => null } });
      attempt.room = room;
      if (session.operational_diagnostics === true) attempt.diagnostics = nativeDiagnostics(callId, session.session_id);
      if (session.consent_enabled) {
        const acknowledge = this.gateway.playbackFinished;
        if (!acknowledge) throw new Error('LIVEKIT_PLAYBACK_UNAVAILABLE');
        attempt.presentation = new LiveKitPresentationPlayback(session.audio_epoch,
          () => attempt.connected && !attempt.outputMuted && this.authorized(attempt),
          async (ack) => {
            await acknowledge.call(this.gateway, callId, session.session_id, ack);
            if (this.current(attempt)) this.options.onCallChange?.();
          },
          () => this.fail(attempt, 'Không xác nhận được phát xong lời thoại.'), session.session_id,
          playing => {
            if (playing) this.observeFirstPlayout(attempt, 'presentation_playout', attempt.presentation?.responseId);
            this.playback(attempt, 'presentationPlaying', playing);
          },
          () => this.playbackBlocked(attempt, true));
      }
      const dataReceived = (bytes: Uint8Array, participant?: RemoteParticipant, _kind?: unknown, topic?: string) => {
        if (!attempt.connected || !this.authorized(attempt)) return;
        if (participant?.identity === session.agent_identity &&
            participant.kind === sdk.ParticipantKind.AGENT && participant.sid === attempt.agentSid &&
            room.remoteParticipants.get(participant.identity) === participant) {
          if (topic === 'gsm08.playback') attempt.presentation?.receive(bytes);
          if (topic === 'gsm08.events') this.receiveApplicationEvent(attempt, bytes);
        }
      };
      const disconnected = (reason?: number) => {
        qaDiagnostic({ kind: 'disconnect', state: 'disconnected', target: 'room', reason: disconnectReason(reason) }, undefined, session.session_id);
        if (reason === 2 || reason === 4) void this.finish(attempt, 'Kết nối thoại đã dừng.');
        else this.recover(attempt);
      };
      const reconnecting = () => {
        qaDiagnostic({ kind: 'connection', state: 'reconnecting', target: 'room' }, undefined, session.session_id);
        this.recover(attempt);
      };
      const connectionState = (state: string) => {
        const known = ['connecting', 'connected', 'reconnecting', 'disconnected'];
        if (known.includes(state)) qaDiagnostic({ kind: 'connection', state: state as QaDiagnostic['state'], target: 'room' }, undefined, session.session_id);
      };
      const published = (publication: RemoteTrackPublication, participant: RemoteParticipant) => {
        this.subscribeAgent(attempt, publication, participant);
      };
      const subscribed = (track: RemoteTrack, publication: RemoteTrackPublication, participant: RemoteParticipant) => {
        if (!this.authorized(attempt) || publication !== attempt.publication ||
            publication.track !== track || !this.isAgentAudio(attempt, publication, participant) ||
            track.kind !== sdk.Track.Kind.Audio || track.source !== sdk.Track.Source.Microphone) return;
        this.detachOutput(attempt);
        const element = document.createElement('audio');
        element.dataset.livekitQaAudio = 'true';
        if (this.options.playoutDelaySeconds !== undefined) {
          track.setPlayoutDelay(this.options.playoutDelaySeconds);
          element.dataset.livekitQaPlayoutDelay = String(track.getPlayoutDelay());
        }
        element.hidden = true;
        element.muted = !!attempt.outputMuted || !!attempt.interruptedResponse;
        track.attach(element);
        element.muted = !!attempt.outputMuted || !!attempt.interruptedResponse;
        attempt.output = { track, element };
        document.body.append(element);
        let previousEnergy: number | undefined;
        let previousCursor = 0;
        let quietSamples = 0;
        let sampling = false;
        attempt.outputSampler = setInterval(async () => {
          if (sampling || attempt.output?.element !== element || !this.authorized(attempt)) return;
          sampling = true;
          try {
            const stats = await track.getRTCStatsReport();
            if (attempt.output?.element !== element || !this.authorized(attempt)) return;
            let energy: number | undefined;
            stats?.forEach(report => {
              if (report.type === 'inbound-rtp' && (report.kind ?? report.mediaType) === 'audio' &&
                  typeof report.totalAudioEnergy === 'number' && Number.isFinite(report.totalAudioEnergy)) {
                energy = (energy ?? 0) + report.totalAudioEnergy;
              }
            });
            const advancing = !element.paused && element.readyState >= 2 && element.currentTime > previousCursor;
            const delta = energy === undefined || previousEnergy === undefined ? undefined : energy - previousEnergy;
            const audible = advancing && delta !== undefined && delta > 0.00001;
            quietSamples = !advancing || delta === undefined || audible ? 0 : quietSamples + 1;
            previousEnergy = energy;
            previousCursor = element.currentTime;
            if (attempt.diagnostics && !attempt.candidateSeen) {
              const pair = nativeCandidatePair(stats);
              if (pair) {
                attempt.candidateSeen = true;
                attempt.diagnostics(session.audio_epoch, pair);
              }
            }
            if (attempt.timing && quietSamples >= 3 && !element.muted) attempt.timing.quiet = true;
            if (quietSamples >= 3 && attempt.interruptedResponse &&
                attempt.interruptedResponse === attempt.finishedResponseId) {
              // Once the stopped response has drained locally, a lost start event cannot leave the track muted.
              attempt.interruptedResponse = undefined;
              element.muted = !!attempt.outputMuted;
            }
            if (audible && !element.muted) {
              this.observeFirstPlayout(attempt, 'rtp_first_playout', attempt.responseId);
              this.playback(attempt, 'rtpPlaying', true);
            }
            else if (element.muted || !advancing || delta === undefined || quietSamples >= 3) this.playback(attempt, 'rtpPlaying', false);
          } catch { /* A disconnected or unsupported stats report is not playback evidence. */ }
          finally { sampling = false; }
        }, 120);
        void element.play().then(() => {
          if (attempt.output?.element === element && !attempt.presentation?.blocked) this.playbackBlocked(attempt, false);
        }).catch((error) => {
          qaDiagnostic({ kind: 'speaker', state: 'error', reason: qaReason(error), target: 'element' }, undefined, session.session_id);
          if (attempt.output?.element === element) this.playbackBlocked(attempt, true);
        });
      };
      const unsubscribed = (track: RemoteTrack) => {
        if (attempt.output?.track === track) this.detachOutput(attempt);
      };
      const unpublished = (publication: RemoteTrackPublication) => {
        if (attempt.publication === publication) {
          this.detachOutput(attempt);
          attempt.publication = undefined;
        }
      };
      const agentLeft = (participant: RemoteParticipant) => {
        if (participant.sid === attempt.agentSid) {
          attempt.locationResponse = undefined;
          if (this.current(attempt)) this.options.onCallChange?.();
          attempt.presentation?.stop();
          this.detachOutput(attempt);
          attempt.publication = undefined;
        }
      };
      const playbackStatus = () => {
        qaDiagnostic({ kind: 'speaker', state: room.canPlaybackAudio ? 'running' : 'suspended', target: 'element' }, undefined, session.session_id);
        if (!room.canPlaybackAudio || attempt.presentation?.blocked) this.playbackBlocked(attempt, true);
        else if (attempt.output?.element.paused === false) this.playbackBlocked(attempt, false);
      };
      room.on(RoomEvent.Disconnected, disconnected).on(RoomEvent.Reconnecting, reconnecting)
        .on(RoomEvent.ConnectionStateChanged, connectionState).on(RoomEvent.DataReceived, dataReceived)
        .on(RoomEvent.TrackPublished, published).on(RoomEvent.TrackSubscribed, subscribed)
        .on(RoomEvent.TrackUnsubscribed, unsubscribed).on(RoomEvent.TrackUnpublished, unpublished)
        .on(RoomEvent.ParticipantDisconnected, agentLeft).on(RoomEvent.AudioPlaybackStatusChanged, playbackStatus);
      attempt.removeListeners.push(() => {
        room.off(RoomEvent.Disconnected, disconnected).off(RoomEvent.Reconnecting, reconnecting)
          .off(RoomEvent.ConnectionStateChanged, connectionState).off(RoomEvent.DataReceived, dataReceived)
          .off(RoomEvent.TrackPublished, published).off(RoomEvent.TrackSubscribed, subscribed)
          .off(RoomEvent.TrackUnsubscribed, unsubscribed).off(RoomEvent.TrackUnpublished, unpublished)
          .off(RoomEvent.ParticipantDisconnected, agentLeft).off(RoomEvent.AudioPlaybackStatusChanged, playbackStatus);
      });
      if (performance.now() >= session.join_deadline_ms) throw new Error('LIVEKIT_JOIN_TOKEN_EXPIRED');
      const connectingAt = performance.now();
      await room.connect(session.server_url, session.participant_token, { autoSubscribe: false });
      if (!this.current(attempt)) { await this.closeMedia(attempt); return; }
      if (!this.authorized(attempt)) return;
      if (room.name !== session.room_name || room.localParticipant.identity !== session.participant_identity ||
          room.localParticipant.kind !== sdk.ParticipantKind.STANDARD || !room.localParticipant.sid) throw new Error('LIVEKIT_LOCAL_IDENTITY_MISMATCH');
      attempt.localVerified = true; attempt.localSid = room.localParticipant.sid;
      attempt.diagnostics?.(session.audio_epoch, { kind: 'connected', elapsed_ms: Math.round(performance.now() - connectingAt) });
      const readyCall = await this.options.getCall(callId);
      if (!this.authorized(attempt)) return;
      if (this.endFromSnapshot(attempt, readyCall)) return;
      const readyScope = this.snapshot(readyCall, callId);
      if (readyScope.revision !== session.context_revision || readyScope.epoch !== session.audio_epoch) throw new Error('LIVEKIT_READY_SCOPE_CHANGED');
      attempt.journalSeq = readyScope.cursor;
      attempt.connected = true;
      for (const participant of room.remoteParticipants.values()) {
        for (const publication of participant.trackPublications.values()) this.subscribeAgent(attempt, publication, participant);
      }
      this.emit(attempt, 'session.ready');
      this.emit(attempt, 'mic.state', { enabled: false, capturing: false });
      if (this.options.startWithMedia) void this.resumeAudio();
      if (attempt.wantsMicrophone) this.setMicrophone(true);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && !attempt.session) {
        this.lastOwner = lastOwner;
        if (error.code === 'VOICE_OWNER_STALE' &&
            attempt.previous?.session_id === this.refreshOwner(callId)?.session_id) this.refreshOwner(callId, null);
      }
      if (this.current(attempt)) {
        this.fail(attempt, 'Không mở được phiên thoại. Bác vui lòng kiểm tra kết nối rồi thử lại.');
        await Promise.all([...this.teardowns]);
      }
      else { await this.closeMedia(attempt); await this.releaseLease(attempt); }
    } finally { this.opening = false; }
  }
  private isAgentAudio(attempt: Attempt, publication: RemoteTrackPublication, participant: RemoteParticipant): boolean {
    const sdk = this.sdk!;
    return participant.identity === attempt.session?.agent_identity &&
      participant.kind === sdk.ParticipantKind.AGENT && !!participant.sid &&
      (!attempt.agentSid || attempt.agentSid === participant.sid) &&
      participant.trackPublications.get(publication.trackSid) === publication &&
      publication.kind === sdk.Track.Kind.Audio && publication.source === sdk.Track.Source.Microphone;
  }
  private subscribeAgent(attempt: Attempt, publication: RemoteTrackPublication, participant: RemoteParticipant): void {
    if (!attempt.connected || !this.authorized(attempt) || attempt.publication ||
        !this.isAgentAudio(attempt, publication, participant)) return;
    attempt.agentSid = participant.sid;
    attempt.publication = publication;
    publication.setSubscribed(true);
  }
  private detachOutput(attempt: Attempt): void {
    clearInterval(attempt.outputSampler);
    this.playback(attempt, 'rtpPlaying', false);
    const output = attempt.output;
    if (!output) return;
    attempt.output = undefined;
    output.element.pause();
    output.track.detach(output.element);
    output.element.srcObject = null;
    output.element.remove();
  }
  private setDeadline(attempt: Attempt, deadline: number): void {
    clearTimeout(attempt.deadline);
    const remaining = Math.min(45_000, deadline - performance.now());
    if (!Number.isFinite(remaining) || !(remaining > 0)) throw new Error('LIVEKIT_LEASE_EXPIRED');
    attempt.leaseDeadlineMs = performance.now() + remaining;
    attempt.deadline = setTimeout(() => this.recover(attempt), remaining);
  }
  private scheduleHeartbeat(attempt: Attempt, delay = 10_000): void {
    attempt.heartbeat = setTimeout(() => { void this.heartbeat(attempt); }, delay);
  }
  private async heartbeat(attempt: Attempt): Promise<void> {
    if (!this.authorized(attempt) || !attempt.session) return;
    try {
      const session = attempt.session;
      const lease = await this.gateway.heartbeat(attempt.callId, session.session_id);
      if (!this.authorized(attempt)) return;
      if (lease.session_id !== session.session_id || lease.generation !== session.generation ||
          lease.room_name !== session.room_name || lease.participant_identity !== session.participant_identity ||
          lease.dispatch_id !== session.dispatch_id || lease.agent_identity !== session.agent_identity ||
          lease.consent_enabled !== session.consent_enabled ||
          lease.context_revision < session.context_revision ||
          lease.audio_epoch !== session.audio_epoch || lease.interrupt_requested || lease.interrupt_applied) {
        throw new Error('LIVEKIT_OWNER_CHANGED');
      }
      const snapshot = this.snapshot(await this.options.getCall(attempt.callId), attempt.callId);
      if (!this.authorized(attempt)) return;
      if (snapshot.revision < lease.context_revision || snapshot.epoch !== session.audio_epoch) {
        throw new Error('LIVEKIT_OWNER_CHANGED');
      }
      if (snapshot.revision !== session.context_revision ||
          (snapshot.cursor !== undefined && snapshot.cursor > (attempt.journalSeq ?? -1))) this.options.onCallChange?.();
      attempt.journalSeq = snapshot.cursor ?? attempt.journalSeq;
      session.context_revision = snapshot.revision;
      this.setDeadline(attempt, lease.lease_deadline_ms);
      attempt.heartbeatRetried = false;
      this.scheduleHeartbeat(attempt);
    } catch (error) {
      if (!this.current(attempt) || attempt.recovering || attempt.ending) return;
      if (transient(error) && !attempt.heartbeatRetried && this.authorized(attempt)) {
        attempt.heartbeatRetried = true;
        attempt.diagnostics?.(attempt.session.audio_epoch, { kind: 'heartbeat_retry' });
        this.scheduleHeartbeat(attempt, 1_000);
      } else if (transient(error) || (error instanceof ApiError && error.code === 'VOICE_OWNER_STALE')) {
        this.recover(attempt);
      } else {
        void this.finish(attempt, 'Không còn xác minh được quyền phiên thoại. Đã dừng âm thanh.');
      }
    }
  }
  private async readRecoverySnapshot(attempt: Attempt, waitForNetwork: boolean): Promise<Snapshot> {
    for (const delay of waitForNetwork ? [1_000, 2_000, 4_000, 0] : [0]) {
      try { return await this.options.getCall(attempt.callId); }
      catch (error) {
        if (!delay || !transient(error) || !this.current(attempt)) throw error;
        await new Promise(resolve => setTimeout(resolve, delay));
        if (!this.current(attempt)) throw error;
      }
    }
    throw new Error('LIVEKIT_RECOVERY_UNAVAILABLE');
  }
  private recover(attempt: Attempt): void {
    if (!this.current(attempt) || attempt.ending || attempt.recovering) return;
    const owner = attempt.session;
    if (!owner || this.opening) {
      void this.finish(attempt, 'Kết nối thoại đã dừng. Bác có thể mở lại microphone.');
      return;
    }
    const now = performance.now();
    this.recentRecoveries = this.recentRecoveries.filter(at => now - at < 60_000);
    if (this.recentRecoveries.length >= 3) {
      void this.finish(attempt, 'Kết nối thoại vẫn gián đoạn. Bác có thể mở lại microphone.');
      return;
    }
    this.recentRecoveries.push(now);
    attempt.diagnostics?.(owner.audio_epoch, { kind: 'connection_lost' });
    attempt.recovering = true;
    attempt.recoveryMediaClose = this.closeMedia(attempt);
    this.emit(attempt, 'session.reconnecting');
    attempt.recoveryTimer = setTimeout(() => {
      if (this.current(attempt)) void this.open(attempt.callId, attempt, owner);
    }, 500);
  }
  private async finish(attempt: Attempt, message: string): Promise<void> {
    if (!this.current(attempt) || attempt.ending) return;
    attempt.ending = true;
    this.stopPlayback();
    this.releaseMicrophone(attempt);
    try {
      const snapshot = await this.options.getCall(attempt.callId);
      if (!this.current(attempt)) return;
      if (this.endFromSnapshot(attempt, snapshot)) return;
    } catch { /* A lost media connection alone does not prove the call ended. */ }
    this.fail(attempt, message);
  }
  private endFromSnapshot(attempt: Attempt, snapshot: Snapshot): boolean {
    if (snapshot.call_session_id !== attempt.callId || snapshot.voice_mode !== 'LIVE' ||
        !['ENDED', 'WAITING_HUMAN', 'HUMAN_ACTIVE'].includes(String(snapshot.status))) return false;
    if (snapshot.status === 'ENDED') this.refreshOwner(attempt.callId, null);
    this.options.onCallChange?.();
    this.emit(attempt, 'session.ended');
    if (this.current(attempt)) void this.disconnect();
    return true;
  }
  private fail(attempt: Attempt, message: string): void {
    if (!this.current(attempt)) return;
    this.emit(attempt, 'session.error', { message });
    // A listener may already have called disconnect().
    if (this.current(attempt)) void this.disconnect();
  }

  setMicrophone(enabled: boolean): void {
    const attempt = this.active;
    if (!attempt || !this.current(attempt)) return;
    attempt.wantsMicrophone = enabled;
    if (!attempt.connected || !this.authorized(attempt)) return;
    if (!enabled) {
      attempt.microphoneVersion += 1;
      this.releaseMicrophone(attempt);
      this.options.onCaptureSettings?.(null);
      this.emit(attempt, 'mic.state', { enabled: false, capturing: false });
      return;
    }
    if (attempt.microphone || attempt.requestingMicrophone) return;
    const version = ++attempt.microphoneVersion;
    attempt.requestingMicrophone = true;
    this.emit(attempt, 'mic.state', { enabled: true, capturing: false });
    void this.acquireMicrophone(attempt, version);
  }
  private async acquireMicrophone(attempt: Attempt, version: number): Promise<void> {
    let track: LocalAudioTrack | undefined;
    const diag = attempt.session?.session_id ?? '';          // a callback of an ended session must not report into a later one
    const valid = () => this.authorized(attempt) && version === attempt.microphoneVersion;
    try {
      track = await (this.options.createMicrophone?.() ?? this.sdk!.createLocalAudioTrack({ echoCancellation: true, noiseSuppression: true, autoGainControl: true }));
      if (!valid()) { track.stop(); return; }
      attempt.microphone = track;
      const microphone = track;
      const nativeTrack = microphone.mediaStreamTrack;
      const lost = () => {
        if (!valid() || attempt.microphone !== microphone) return;
        attempt.microphoneVersion += 1;
        this.releaseMicrophone(attempt);
        this.options.onCaptureSettings?.(null);
        qaDiagnostic({ kind: 'microphone', state: 'ended', target: 'microphone' }, undefined, diag);
        this.emit(attempt, 'mic.state', { enabled: false, capturing: false });
        this.emit(attempt, 'voice.notice', { message: 'Microphone hoặc quyền thu âm đã ngắt. Mic đã nhả; kiểm tra thiết bị/quyền rồi bật lại.', endsInput: true });
      };
      microphone.on(this.sdk!.TrackEvent.Ended, lost);
      nativeTrack.addEventListener('ended', lost);
      let permission: PermissionStatus | undefined;
      attempt.removeMicrophoneListeners = () => {
        microphone.off(this.sdk!.TrackEvent.Ended, lost);
        nativeTrack.removeEventListener('ended', lost);
        permission?.removeEventListener('change', permissionChanged);
      };
      const permissionChanged = () => { if (permission?.state === 'denied') lost(); };
      if (navigator.permissions?.query) void navigator.permissions.query({ name: 'microphone' as PermissionName }).then((status) => {
        if (!valid() || attempt.microphone !== microphone) return;
        permission = status; permission.addEventListener('change', permissionChanged); permissionChanged();
      }).catch(() => {}); // Unsupported permission query: native/SDK Ended still applies.
      if (nativeTrack.readyState !== 'live') { lost(); return; }
      await attempt.room!.localParticipant.publishTrack(track, { source: this.sdk!.Track.Source.Microphone });
      if (!valid()) { track.stop(); await attempt.room!.localParticipant.unpublishTrack(track); return; }
      const stopRtpSampler = startQaRtpSampler(microphone.sender, diag);
      const removeListeners = attempt.removeMicrophoneListeners;
      const stopLevelSampler = this.sampleMicrophone(attempt, microphone, valid);
      attempt.removeMicrophoneListeners = () => { stopRtpSampler(); stopLevelSampler?.(); removeListeners?.(); };
      const { echoCancellation, noiseSuppression, autoGainControl, sampleRate, channelCount } = nativeTrack.getSettings();
      this.options.onCaptureSettings?.({ echoCancellation, noiseSuppression, autoGainControl, sampleRate, channelCount });
      this.emit(attempt, 'mic.state', { enabled: true, capturing: true });
    } catch (error) {
      qaDiagnostic({ kind: 'microphone', state: 'denied', reason: qaReason(error), target: 'microphone' }, undefined, diag);
      if (attempt.microphone === track) this.releaseMicrophone(attempt);
      else track?.stop();
      if (valid()) {
        this.emit(attempt, 'mic.state', { enabled: false, capturing: false });
        this.emit(attempt, 'voice.notice', { message: 'Không mở được microphone. Kiểm tra quyền rồi bấm mic để thử lại.', endsInput: true });
      }
    } finally { attempt.requestingMicrophone = false; }
  }
  private sampleMicrophone(attempt: Attempt, track: LocalAudioTrack, valid: () => boolean): (() => void) | undefined {
    const onLevel = this.options.onMicLevel;
    if (!onLevel) return;
    try {
      const { analyser, cleanup } = this.sdk!.createAudioAnalyser(track);
      const samples = new Float32Array(analyser.fftSize);
      const timer = setInterval(() => {
        if (!valid()) return;
        if (analyser.context.state !== 'running') {
          onLevel(Math.min(1, 5 * (attempt.room?.localParticipant.audioLevel ?? 0)));
          return;
        }
        analyser.getFloatTimeDomainData(samples);
        const meanSquare = samples.reduce((sum, value) => sum + value * value, 0) / samples.length;
        onLevel(Math.min(1, 5 * Math.sqrt(meanSquare)));
      }, 80);
      return () => { clearInterval(timer); void cleanup().catch(() => {}); };
    } catch { /* Meter availability must not affect microphone capture. */ }
  }
  private releaseMicrophone(attempt: Attempt): void {
    attempt.removeMicrophoneListeners?.(); attempt.removeMicrophoneListeners = undefined;
    const track = attempt.microphone;
    attempt.microphone = undefined;
    if (!track) return;
    this.options.onMicLevel?.(0);
    track.stop(); // Release hardware immediately, even if unpublish is delayed.
    void attempt.room?.localParticipant.unpublishTrack(track).catch(() => {});
  }
  stopPlayback(): void {
    if (!this.active) return;
    this.active.outputMuted = true;
    this.active.presentation?.stop();
    if (this.active.output) this.active.output.element.muted = true;
    this.playback(this.active, 'rtpPlaying', false);
  }
  async resumeAudio(): Promise<void> {
    const attempt = this.active;
    if (!attempt?.room || !this.authorized(attempt)) return;
    const diag = attempt.session?.session_id ?? '';
    qaDiagnostic({ kind: 'ui', state: 'clicked', target: 'speaker' }, undefined, diag);
    attempt.outputMuted = false;
    const element = attempt.output?.element;
    if (element) element.muted = !!attempt.interruptedResponse;
    try {
      await Promise.all([attempt.room.startAudio(), element?.play(), attempt.presentation?.resume()]);
      this.playbackBlocked(attempt, false);
    } catch (error) {
      qaDiagnostic({ kind: 'audio_resume', state: 'error', reason: qaReason(error), target: 'speaker' }, undefined, diag);
      this.playbackBlocked(attempt, true);
    }
  }
  async interrupt(): Promise<void> {
    const attempt = this.active;
    if (!attempt?.session || !this.authorized(attempt)) return;
    const response = attempt.presentation?.responseId ?? attempt.responseId;
    if (!response || response === attempt.interruptedResponse || !this.gateway.interrupt) return;
    attempt.interruptedResponse = response;
    attempt.retiredResponses.add(response);
    if (attempt.output) attempt.output.element.muted = true;
    if (attempt.presentation?.responseId) attempt.presentation.interrupt();
    this.playback(attempt, 'rtpPlaying', false);
    await this.gateway.interrupt(attempt.callId, attempt.session.session_id, response, attempt.session.audio_epoch);
  }
  private async closeMedia(attempt: Attempt): Promise<void> {
    bindQaDiagnostics(null);          // late callbacks of this session must not be reported under another
    attempt.connected = false;
    attempt.presentation?.close();
    attempt.microphoneVersion += 1;
    clearTimeout(attempt.heartbeat); clearTimeout(attempt.deadline); clearTimeout(attempt.recoveryTimer);
    for (const remove of attempt.removeListeners.splice(0)) { try { remove(); } catch { /* Continue releasing media. */ } }
    this.releaseMicrophone(attempt);
    this.detachOutput(attempt);
    attempt.publication?.setSubscribed(false);
    attempt.publication = undefined;
    try { await Promise.all([attempt.priorMediaClose, attempt.room?.disconnect()]); }
    catch { /* Local resources above are already released. */ }
  }
  private async releaseLease(attempt: Attempt): Promise<void> {
    const sessions = new Set([attempt.session?.session_id ?? (attempt.joinSettled ? attempt.requestedSessionId : undefined),
      attempt.priorMediaClose ? attempt.previous?.session_id : undefined].filter((id): id is string => !!id));
    attempt.session = undefined; attempt.previous = undefined;
    if (attempt.joinSettled) attempt.requestedSessionId = undefined;
    for (const id of sessions) {
      try { await this.gateway.release(attempt.callId, id); }
      catch (error) {
        if (!(error instanceof ApiError && error.status === 409 && error.code === 'VOICE_OWNER_STALE')) this.options.onCleanupFailure?.();
      } // Lease expiry is the server-side safety net, not proof of cleanup.
    }
  }
  async disconnect(): Promise<void> {
    const attempt = this.active;
    if (!attempt) { await Promise.all([...this.teardowns]); return; }
    this.active = null;
    attempt.cancelled = true;
    this.options.onCaptureSettings?.(null);
    this.options.onPlaybackActivity?.(false);
    clearTimeout(attempt.recoveryTimer);
    const teardown = (async () => { await (attempt.recoveryMediaClose ?? this.closeMedia(attempt)); await this.releaseLease(attempt); })();
    this.teardowns.add(teardown);
    try { await teardown; } finally { this.teardowns.delete(teardown); }
  }
}
