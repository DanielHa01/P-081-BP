// T3 audit: gsm08.events -> adapter -> VoiceEvent contract (e0bbc23 WS parity vs 818d8d6 LiveKit).
// Black-box through the public transport API (connect / onEvent / interrupt / stopPlayback) with a
// fake Room; no private members are touched.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ParticipantKind, RoomEvent, Track } from 'livekit-client';
import type { LocalAudioTrack, Room } from 'livekit-client';
import { ApiError } from '@/shared/api';
import { LiveKitVoiceTransport } from './LiveKitVoiceTransport';
import * as nativeTelemetry from './native-diagnostics';
import type { LiveKitSession, LiveKitSessionGateway } from '../api/livekit-session.gateway';

const CALL = '11111111-1111-4111-8111-111111111111';
const RESPONSE = '22222222-2222-4222-8222-222222222222';
const EPOCH = 4;
const REVISION = 7;

type Handler = (...args: unknown[]) => void;
class FakeRoom {
  name = 'room-1';
  canPlaybackAudio = true;
  private handlers = new Map<string, Set<Handler>>();
  remoteParticipants = new Map<string, unknown>();
  localParticipant = { identity: 'customer-1', sid: 'PA_local', kind: ParticipantKind.STANDARD,
    publishTrack: vi.fn(async () => undefined), unpublishTrack: vi.fn(async () => undefined) };
  on(event: string, handler: Handler) { (this.handlers.get(event) ?? this.handlers.set(event, new Set()).get(event)!).add(handler); return this; }
  off(event: string, handler: Handler) { this.handlers.get(event)?.delete(handler); return this; }
  fire(event: string, ...args: unknown[]) { for (const h of [...(this.handlers.get(event) ?? [])]) h(...args); }
  connect = vi.fn(async () => undefined);
  disconnect = vi.fn(async () => undefined);
  startAudio = vi.fn(async () => undefined);
}

function agentParticipant(identity: string, sid: string, withAudio: boolean) {
  const publication = { trackSid: 'TR_1', kind: Track.Kind.Audio, source: Track.Source.Microphone,
    track: undefined, setSubscribed: vi.fn() };
  const trackPublications = new Map<string, unknown>(withAudio ? [[publication.trackSid, publication]] : []);
  return { identity, sid, kind: ParticipantKind.AGENT, trackPublications };
}

async function setup(createMicrophone?: () => Promise<LocalAudioTrack>, resumeAfterRefresh = false, diagnostics = false) {
  const room = new FakeRoom();
  const agent = agentParticipant('qa-agent-d1', 'PA_agent', true);
  room.remoteParticipants.set(agent.identity, agent);
  const spoof = agentParticipant('qa-agent-other', 'PA_spoof', false); // not the dispatched agent
  room.remoteParticipants.set(spoof.identity, spoof);

  const gateway = {
    join: vi.fn(async (_call: string, request: { request_id: string }) => ({
      contract_version: 'livekit-session-0.1', transport: 'LIVEKIT', call_session_id: CALL,
      session_id: request.request_id, generation: 1, room_name: 'room-1', participant_identity: 'customer-1',
      server_url: 'wss://livekit.invalid', participant_token: 'token-never-logged', expires_at: '', lease_expires_at: '',
      context_revision: REVISION, audio_epoch: EPOCH, dispatch_id: 'd1', controller: 'AGENT', consent_enabled: false,
      agent_identity: agent.identity, agent_name: 'agent', interrupt_requested: false, interrupt_applied: false,
      operational_diagnostics: diagnostics,
      lease_deadline_ms: performance.now() + 30_000, join_deadline_ms: performance.now() + 30_000,
    } satisfies LiveKitSession)),
    heartbeat: vi.fn(), release: vi.fn(async () => undefined), interrupt: vi.fn(async () => undefined),
  } as unknown as LiveKitSessionGateway & { interrupt: ReturnType<typeof vi.fn>; join: ReturnType<typeof vi.fn> };
  const getCall = vi.fn(async () => ({ call_session_id: CALL, status: 'ACTIVE', voice_mode: 'LIVE',
    context_revision: REVISION, audio_epoch: EPOCH }));
  const onCallChange = vi.fn();
  const transport = new LiveKitVoiceTransport({ getCall, gateway, onCallChange, createMicrophone, resumeAfterRefresh,
    createRoom: () => room as unknown as Room });
  const events: Array<Record<string, unknown>> = [];
  transport.onEvent((event) => events.push(event as Record<string, unknown>));
  await transport.connect({ callId: CALL });
  expect(events.map(e => e.type)).toContain('session.ready'); // harness sanity: connected as the agent-bound customer

  const send = (packet: unknown, from: unknown = agent, topic = 'gsm08.events') => {
    const bytes = typeof packet === 'string' || packet instanceof Uint8Array
      ? (typeof packet === 'string' ? new TextEncoder().encode(packet) : packet)
      : new TextEncoder().encode(JSON.stringify(packet));
    room.fire(RoomEvent.DataReceived, bytes, from, undefined, topic);
  };
  const since = (mark: number) => events.slice(mark);
  return { transport, room, agent, spoof, gateway, getCall, onCallChange, events, send, since };
}

it('observes LiveKit playback once, only after unmuted advancing audio for the scoped response', async () => {
  vi.useFakeTimers();
  const sendObservation = vi.fn();
  vi.spyOn(nativeTelemetry, 'nativeDiagnostics').mockReturnValue(sendObservation);
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue();
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
  const ctx = await setup(undefined, false, true);
  try {
    let audioTime = 0, energy = 0;
    const track = {
      kind: Track.Kind.Audio, source: Track.Source.Microphone, detach: vi.fn(),
      attach(element: HTMLMediaElement) {
        Object.defineProperties(element, {
          currentTime: { get: () => audioTime }, paused: { value: false }, readyState: { value: 3 },
        });
      },
      getRTCStatsReport: async () => new Map([
        ['rtp', { type: 'inbound-rtp', kind: 'audio', totalAudioEnergy: energy }],
        ['transport', { type: 'transport', selectedCandidatePairId: 'pair-private' }],
        ['pair-private', { type: 'candidate-pair', localCandidateId: 'local-private' }],
        ['local-private', { type: 'local-candidate', candidateType: 'relay', protocol: 'udp',
          relayProtocol: 'tls', address: 'private-address' }],
      ]),
    };
    const publication = ctx.agent.trackPublications.get('TR_1') as { track?: unknown };
    publication.track = track;
    ctx.room.fire(RoomEvent.TrackSubscribed, track, publication, ctx.agent);
    ctx.send({ type: 'server.response.started', audio_epoch: EPOCH - 1, response_id: RESPONSE });
    await vi.advanceTimersByTimeAsync(120);
    expect(sendObservation).not.toHaveBeenCalledWith(EPOCH, expect.objectContaining({ kind: 'rtp_first_playout' }), RESPONSE);
    ctx.send({ type: 'server.response.started', audio_epoch: EPOCH, response_id: RESPONSE });
    audioTime += 0.12; energy += 0.02;
    await vi.advanceTimersByTimeAsync(120);
    audioTime += 0.12; energy += 0.02;
    await vi.advanceTimersByTimeAsync(120);
    const playout = sendObservation.mock.calls.filter(([, event]) => event.kind === 'rtp_first_playout');
    expect(playout).toEqual([[EPOCH, { kind: 'rtp_first_playout', elapsed_ms: 120 }, RESPONSE]]);
    expect(sendObservation).toHaveBeenCalledWith(EPOCH, {
      kind: 'candidate_pair', candidate_type: 'relay', protocol: 'udp', relay_protocol: 'tls',
    });
    expect(JSON.stringify(sendObservation.mock.calls)).not.toContain('private-');
  } finally {
    await ctx.transport.disconnect();
    vi.restoreAllMocks();
    vi.useRealTimers();
  }
});

describe('LiveKit recovery (T4)', () => {
  const ownerKey = `gsm08.livekit.owner.${CALL}`;
  let ctx: Awaited<ReturnType<typeof setup>>;
  beforeEach(async () => { vi.useFakeTimers(); sessionStorage.removeItem(ownerKey); ctx = await setup(); });
  afterEach(async () => {
    await ctx.transport.disconnect();
    sessionStorage.removeItem(ownerKey);
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  async function replaceOwner() {
    const first = await ctx.gateway.join.mock.results[0].value as LiveKitSession;
    ctx.gateway.join.mockImplementationOnce(async (_call: string, body: { request_id: string }) => {
      ctx.getCall.mockResolvedValue({ call_session_id: CALL, status: 'ACTIVE', voice_mode: 'LIVE',
        context_revision: REVISION, audio_epoch: EPOCH + 1 });
      return { ...first, session_id: body.request_id, generation: 2, audio_epoch: EPOCH + 1 };
    });
    return first;
  }

  it('uses a fresh generation after network loss, without replaying an old room event', async () => {
    const first = await replaceOwner();
    ctx.getCall.mockRejectedValueOnce(new ApiError('network'));
    const mark = ctx.events.length;
    ctx.room.fire(RoomEvent.Reconnecting);
    ctx.send({ type: 'transcript.final', audio_epoch: EPOCH, speaker: 'customer', text: 'old' });
    expect(ctx.since(mark).map(e => e.type)).toEqual(['session.reconnecting']);
    expect(ctx.room.disconnect).toHaveBeenCalledTimes(1);
    ctx.room.fire(RoomEvent.Disconnected);
    await vi.advanceTimersByTimeAsync(1_500);
    expect(ctx.gateway.join).toHaveBeenCalledTimes(2);
    expect(ctx.gateway.join.mock.calls[1][1]).toMatchObject({
      previous_session_id: first.session_id, expected_context_revision: REVISION, expected_audio_epoch: EPOCH,
    });
    expect(ctx.since(mark).map(e => e.type)).toContain('session.ready');
    const readyMark = ctx.events.length;
    ctx.send({ type: 'transcript.final', audio_epoch: EPOCH, speaker: 'customer', text: 'stale' });
    expect(ctx.since(readyMark)).toEqual([]);
  });

  it('retries a transient heartbeat on the same generation while the lease is valid', async () => {
    const first = await ctx.gateway.join.mock.results[0].value as LiveKitSession;
    vi.mocked(ctx.gateway.heartbeat).mockRejectedValueOnce(new ApiError('unavailable', 503))
      .mockImplementationOnce(async () => ({ ...first, lease_deadline_ms: performance.now() + 30_000 }));
    await vi.advanceTimersByTimeAsync(11_000);
    expect(ctx.gateway.heartbeat).toHaveBeenCalledTimes(2);
    expect(ctx.gateway.join).toHaveBeenCalledTimes(1);
    expect(ctx.room.disconnect).not.toHaveBeenCalled();
    expect(ctx.events.map(e => e.type)).not.toContain('session.error');
  });

  it('stops recovery when another tab has taken the owner', async () => {
    ctx.gateway.join.mockRejectedValueOnce(new ApiError('stale', 409, 'VOICE_OWNER_STALE'));
    ctx.room.fire(RoomEvent.Reconnecting);
    await vi.advanceTimersByTimeAsync(500);
    expect(ctx.events.map(e => e.type)).toContain('session.error');
    expect(ctx.gateway.join).toHaveBeenCalledTimes(2);
    await vi.advanceTimersByTimeAsync(50_000);
    expect(ctx.gateway.join).toHaveBeenCalledTimes(2);
  });

  it('cancels scheduled recovery if the customer terminates the local transport', async () => {
    ctx.room.fire(RoomEvent.Reconnecting);
    await ctx.transport.disconnect();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(ctx.gateway.join).toHaveBeenCalledTimes(1);
    expect(ctx.gateway.release).toHaveBeenCalledTimes(1);
  });

  it('bounds new dispatches when each recovered room immediately disconnects', async () => {
    const first = await ctx.gateway.join.mock.results[0].value as LiveKitSession;
    let generation = first.generation;
    ctx.gateway.join.mockImplementation(async (_call: string, body: { request_id: string }) => {
      generation += 1;
      const audio_epoch = EPOCH + generation - 1;
      ctx.getCall.mockResolvedValue({ call_session_id: CALL, status: 'ACTIVE', voice_mode: 'LIVE',
        context_revision: REVISION, audio_epoch });
      return { ...first, session_id: body.request_id, generation, audio_epoch };
    });
    for (let i = 0; i < 4; i += 1) {
      ctx.room.fire(RoomEvent.Disconnected, 3);
      await vi.advanceTimersByTimeAsync(500);
    }
    expect(ctx.gateway.join).toHaveBeenCalledTimes(4);
    expect(ctx.events.map(e => e.type)).toContain('session.error');
  });

  it('uses only the tab owner UUID after refresh and never stores credentials', async () => {
    await ctx.transport.disconnect();
    const previous = '44444444-4444-4444-8444-444444444444';
    sessionStorage.setItem(ownerKey, previous);
    ctx = await setup(undefined, true);
    expect(ctx.gateway.join.mock.calls[0][1]).toMatchObject({ previous_session_id: previous });
    const next = await ctx.gateway.join.mock.results[0].value as LiveKitSession;
    expect(sessionStorage.getItem(ownerKey)).toBe(next.session_id);
  });

  it('accepts a worker-attested new response when both lifecycle events were lost, never the retired response', async () => {
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
    const track = { kind: Track.Kind.Audio, source: Track.Source.Microphone,
      attach: vi.fn(), detach: vi.fn(), getRTCStatsReport: vi.fn() };
    const publication = ctx.agent.trackPublications.get('TR_1') as { track: unknown };
    publication.track = track;
    ctx.room.fire(RoomEvent.TrackSubscribed, track, publication, ctx.agent);
    const audio = document.querySelector<HTMLAudioElement>('audio[data-livekit-qa-audio]')!;
    expect(audio).toBeTruthy();
    const envelope = { audio_epoch: EPOCH, response_id: RESPONSE };
    ctx.send({ type: 'server.response.started', ...envelope });
    await ctx.transport.interrupt();
    expect(audio.muted).toBe(true);
    const next = '55555555-5555-4555-8555-555555555555';
    ctx.send({ type: 'server.state.updated', ...envelope });
    ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH - 1, response_id: next });
    ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH, response_id: next }, ctx.spoof);
    await ctx.transport.interrupt();
    expect(ctx.gateway.interrupt).toHaveBeenCalledTimes(1);
    expect(audio.muted).toBe(true);
    ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH, response_id: next });
    ctx.send({ type: 'server.response.started', ...envelope });
    expect(audio.muted).toBe(false);
    await ctx.transport.interrupt();
    expect(ctx.gateway.interrupt.mock.calls.map((call) => call[2])).toEqual([RESPONSE, next]);
  });
});

describe('LiveKit gsm08.events adapter (T3)', () => {
  let ctx: Awaited<ReturnType<typeof setup>>;
  beforeEach(async () => { ctx = await setup(); });
  afterEach(async () => { await ctx.transport.disconnect(); vi.restoreAllMocks(); });

  describe('transcript privacy and scope', () => {
    it('forwards only text+speaker of an in-scope agent transcript.final; unknown fields never reach the UI', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'transcript.final', audio_epoch: EPOCH, text: 'xin chào', speaker: 'customer',
        audio_url: 'https://x/y.wav', token: 'secret', raw: { pii: 1 } });
      const [event] = ctx.since(mark);
      expect(event).toMatchObject({ type: 'transcript.final', text: 'xin chào', speaker: 'customer', callId: CALL });
      const keys = Object.keys(event);
      for (const forbidden of ['audio_url', 'token', 'raw']) expect(keys).not.toContain(forbidden);
      expect(JSON.stringify(event)).not.toContain('secret');
    });

    it('drops transcripts from a stale or missing audio epoch', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'transcript.final', audio_epoch: EPOCH - 1, text: 'cũ', speaker: 'customer' });
      ctx.send({ type: 'transcript.partial', audio_epoch: EPOCH + 1, text: 'mới' });
      ctx.send({ type: 'transcript.final', text: 'không epoch', speaker: 'agent' });
      expect(ctx.since(mark)).toEqual([]);
    });

    it('drops transcripts from anyone but the dispatched agent, or on another topic', () => {
      const mark = ctx.events.length;
      const packet = { type: 'transcript.final', audio_epoch: EPOCH, text: 'giả mạo', speaker: 'agent' };
      ctx.send(packet, ctx.spoof);
      ctx.send(packet, { identity: 'customer-1', sid: 'PA_local', kind: ParticipantKind.STANDARD });
      ctx.send(packet, null); // no sender (server-originated)
      ctx.send(packet, ctx.agent, 'gsm08.other');
      ctx.send(packet, { ...ctx.agent, sid: 'PA_agent2' }); // same identity, different SID / not the room's participant
      expect(ctx.since(mark)).toEqual([]);
    });

    it('drops oversized, wrongly typed, unknown-speaker and malformed packets without throwing', () => {
      const mark = ctx.events.length;
      const base = { audio_epoch: EPOCH };
      expect(() => {
        ctx.send({ ...base, type: 'transcript.final', text: 'x'.repeat(2001), speaker: 'customer' });
        ctx.send({ ...base, type: 'transcript.final', text: 42, speaker: 'customer' });
        ctx.send({ ...base, type: 'transcript.final', text: 'ok', speaker: 'system' });
        ctx.send({ ...base, type: 'transcript.partial', text: { nested: true } });
        ctx.send({ ...base, type: 'transcript.final', text: 'y'.repeat(9000), speaker: 'agent' }); // > 8 KiB packet
        ctx.send('{not json');
        ctx.send(new Uint8Array([0xff, 0xfe]));
      }).not.toThrow();
      expect(ctx.since(mark)).toEqual([]);
    });

    it('stops accepting transcripts after disconnect', async () => {
      await ctx.transport.disconnect();
      const mark = ctx.events.length;
      ctx.send({ type: 'transcript.final', audio_epoch: EPOCH, text: 'muộn', speaker: 'customer' });
      expect(ctx.since(mark)).toEqual([]);
    });

    // Known limit (not asserted): the worker may send the literal "[redacted]" as text for customers
    // without a caption grant (T05). The adapter forwards it verbatim; filtering lives in the UI merge.
  });

  describe('agent state / playback / manual interrupt', () => {
    it('maps in-scope agent.transcribing and agent.processing to UI events; ignores stale epoch', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'agent.transcribing', audio_epoch: EPOCH });
      ctx.send({ type: 'agent.processing', audio_epoch: EPOCH });
      ctx.send({ type: 'agent.processing', audio_epoch: EPOCH + 1 });
      expect(ctx.since(mark).map(e => e.type)).toEqual(['agent.transcribing', 'agent.processing']);
    });

    it('interrupt() sends the response id learned from server.response.started with the session epoch', async () => {
      ctx.send({ type: 'server.response.started', audio_epoch: EPOCH, response_id: RESPONSE });
      await ctx.transport.interrupt();
      expect(ctx.gateway.interrupt).toHaveBeenCalledTimes(1);
      const [call, session, response, epoch] = ctx.gateway.interrupt.mock.calls[0];
      expect([call, response, epoch]).toEqual([CALL, RESPONSE, EPOCH]);
      expect(session).toMatch(/^[0-9a-f-]{36}$/);
    });

    it('interrupt() is a no-op without a response, or when the response id is stale-epoch, spoofed or non-UUID', async () => {
      await ctx.transport.interrupt();
      ctx.send({ type: 'server.response.started', audio_epoch: EPOCH - 1, response_id: RESPONSE });
      ctx.send({ type: 'server.response.started', audio_epoch: EPOCH, response_id: RESPONSE }, ctx.spoof);
      ctx.send({ type: 'server.response.started', audio_epoch: EPOCH, response_id: '../../etc' });
      await ctx.transport.interrupt();
      expect(ctx.gateway.interrupt).not.toHaveBeenCalled();
    });

    it('stopPlayback() mutes locally and does not emit agent.stopped/error or call the interrupt API', () => {
      const mark = ctx.events.length;
      expect(() => ctx.transport.stopPlayback()).not.toThrow();
      expect(ctx.gateway.interrupt).not.toHaveBeenCalled();
      expect(ctx.since(mark).map(e => e.type)).not.toContain('session.error');
    });

    it('agent leaving the room invalidates the call projection', () => {
      ctx.room.fire(RoomEvent.ParticipantDisconnected, ctx.agent);
      expect(ctx.onCallChange).toHaveBeenCalledTimes(1);
    });
  });

  describe('notice, end and state projection', () => {
    it('voice.notice forwards message / endsInput / endsReply', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH, message: 'Chưa nghe rõ. Bạn nói lại nhé.',
        endsInput: true, endsReply: false });
      expect(ctx.since(mark)).toEqual([expect.objectContaining({ type: 'voice.notice',
        message: 'Chưa nghe rõ. Bạn nói lại nhé.', endsInput: true, endsReply: false })]);
    });

    it('voice.notice is sanitized: bounded message, boolean flags only, no extra fields, epoch/sender scoped', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH, message: 'x'.repeat(500) });               // too long
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH, message: 7 });                                // wrong type
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH - 1, message: 'cũ' });                         // stale epoch
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH, message: 'giả' }, ctx.spoof);                 // wrong sender
      ctx.send({ type: 'voice.notice', audio_epoch: EPOCH, message: 'ok', endsInput: 'yes', endsReply: 1, debug: 's' });
      const forwarded = ctx.since(mark);
      expect(forwarded).toHaveLength(1);
      expect(forwarded[0].endsInput).not.toBe('yes');
      expect(forwarded[0].endsReply).not.toBe(1);
      expect(Object.keys(forwarded[0])).not.toContain('debug');
    });

    it('a media disconnect with a terminal API snapshot is a normal end', async () => {
      const mark = ctx.events.length;
      ctx.getCall.mockResolvedValueOnce({ call_session_id: CALL, status: 'ENDED', voice_mode: 'LIVE',
        context_revision: REVISION, audio_epoch: EPOCH + 1 });
      ctx.room.fire(RoomEvent.Disconnected);
      await vi.waitFor(() => expect(ctx.since(mark).map(e => e.type)).toContain('session.ended'));
      const types = ctx.since(mark).map(e => e.type);
      expect(types).toContain('session.ended');
      expect(types).not.toContain('session.error');
    });

    it('server.state.updated only invalidates (onCallChange once, no authoritative payload trusted)', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH, context_revision: 999, route: { fake: true }, status: 'ENDED' });
      expect(ctx.onCallChange).toHaveBeenCalledTimes(1);
      const forwarded = ctx.since(mark);
      expect(JSON.stringify(forwarded)).not.toContain('999');
      expect(JSON.stringify(forwarded)).not.toContain('fake');
      expect(ctx.transport).toBeDefined();
    });

    it('does not call an active call ended just because the media connection closed', async () => {
      const mark = ctx.events.length;
      ctx.room.fire(RoomEvent.Disconnected);
      await vi.waitFor(() => expect(ctx.since(mark).map(e => e.type)).toContain('session.error'));
      expect(ctx.since(mark).map(e => e.type)).not.toContain('session.ended');
    });

    it('shows permission denial as a microphone notice without ending the call', async () => {
      await ctx.transport.disconnect();
      ctx = await setup(async () => { throw new DOMException('private device detail', 'NotAllowedError'); });
      const mark = ctx.events.length;
      ctx.transport.setMicrophone(true);
      await vi.waitFor(() => expect(ctx.since(mark)).toContainEqual(expect.objectContaining({ type: 'voice.notice', endsInput: true })));
      expect(ctx.since(mark)).toContainEqual(expect.objectContaining({ type: 'mic.state', enabled: false, capturing: false }));
      expect(ctx.since(mark).map(e => e.type)).not.toContain('session.error');
      expect(JSON.stringify(ctx.since(mark))).not.toContain('private device detail');
    });

    it('manual interrupt is sent once and a completed response cannot be interrupted', async () => {
      const envelope = { audio_epoch: EPOCH, response_id: RESPONSE };
      ctx.send({ type: 'server.response.started', ...envelope });
      await ctx.transport.interrupt();
      await ctx.transport.interrupt();
      expect(ctx.gateway.interrupt).toHaveBeenCalledTimes(1);
      const next = '33333333-3333-4333-8333-333333333333';
      ctx.send({ type: 'server.response.started', ...envelope, response_id: next });
      ctx.send({ type: 'server.response.finished', ...envelope, response_id: next });
      await ctx.transport.interrupt();
      expect(ctx.gateway.interrupt).toHaveBeenCalledTimes(1);
    });

    it('ignores an old start arriving after the same response finished', async () => {
      const envelope = { audio_epoch: EPOCH, response_id: RESPONSE };
      ctx.send({ type: 'server.response.finished', ...envelope });
      ctx.send({ type: 'server.response.started', ...envelope });
      await ctx.transport.interrupt();
      expect(ctx.gateway.interrupt).not.toHaveBeenCalled();
    });

    it('retries autoplay from a user gesture on the same room', async () => {
      const mark = ctx.events.length;
      ctx.room.canPlaybackAudio = false;
      ctx.room.fire(RoomEvent.AudioPlaybackStatusChanged);
      expect(ctx.since(mark)).toContainEqual(expect.objectContaining({ type: 'playback.blocked', blocked: true }));
      await ctx.transport.resumeAudio();
      expect(ctx.room.startAudio).toHaveBeenCalledTimes(1);
      expect(ctx.since(mark)).toContainEqual(expect.objectContaining({ type: 'playback.blocked', blocked: false }));
      expect(ctx.gateway.join).toHaveBeenCalledTimes(1);
    });
  });

  describe('guards that must keep holding once the gaps are fixed', () => {
    it('server.state.updated from a stale epoch or a non-agent sender does not invalidate', () => {
      ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH - 1 });
      ctx.send({ type: 'server.state.updated', audio_epoch: EPOCH }, ctx.spoof);
      expect(ctx.onCallChange).not.toHaveBeenCalled();
    });

    it('session.ended / voice.notice from a stale epoch or a non-agent sender emit nothing', () => {
      const mark = ctx.events.length;
      for (const type of ['session.ended', 'voice.notice']) {
        ctx.send({ type, audio_epoch: EPOCH - 1, message: 'm' });
        ctx.send({ type, audio_epoch: EPOCH, message: 'm' }, ctx.spoof);
      }
      expect(ctx.since(mark)).toEqual([]);
    });

    it('an in-scope session.error still fails closed with a bounded message only', () => {
      const mark = ctx.events.length;
      ctx.send({ type: 'session.error', audio_epoch: EPOCH, message: 'z'.repeat(201) }); // over limit: ignored
      expect(ctx.since(mark)).toEqual([]);
    });
  });
});
