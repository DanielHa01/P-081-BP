import { afterEach, describe, expect, it, vi } from 'vitest';
import { LiveKitPresentationPlayback } from './LiveKitPresentationPlayback';

const binding = {
  playback_id: '11111111-1111-4111-8111-111111111111',
  response_id: '22222222-2222-4222-8222-222222222222',
  audio_epoch: 4, context_revision: 7, confirmation_request_id: null,
};

function setup() {
  let outputTime = 0;
  const source = { buffer: null, onended: null as (() => void) | null,
    connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn() };
  class SuspendedAudioContext {
    state = 'suspended';
    currentTime = 1;
    destination = {};
    async resume() { this.state = 'running'; }
    async close() { this.state = 'closed'; }
    createBuffer(_channels: number, length: number, rate: number) {
      return { duration: length / rate, getChannelData: () => new Float32Array(length) };
    }
    createBufferSource() { return source; }
    getOutputTimestamp() { return { contextTime: outputTime }; }
  }
  vi.stubGlobal('AudioContext', SuspendedAudioContext);
  const ack = vi.fn(async () => {});
  const failed = vi.fn();
  const blocked = vi.fn();
  const playback = new LiveKitPresentationPlayback(binding.audio_epoch, () => true, ack, failed, undefined, undefined, blocked);
  const send = (packet: object) => playback.receive(new TextEncoder().encode(JSON.stringify(packet)));
  send({ type: 'rtc.playback.started', ...binding });
  send({ type: 'rtc.playback.frame', playback_id: binding.playback_id, chunk_index: 0, pcm: btoa('\0'.repeat(640)) });
  send({ type: 'rtc.playback.finished', ...binding, last_chunk_index: 0 });
  return { playback, blocked, source, ack, failed, send, output: (time: number) => { outputTime = time; } };
}

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

describe('Native LiveKit finite playback and autoplay', () => {
  it('waits for a user gesture and only acknowledges after output drains', async () => {
    vi.useFakeTimers();
    const { playback, blocked, source, ack, failed, output } = setup();
    expect(blocked).toHaveBeenCalledOnce();
    expect(source.start).not.toHaveBeenCalled();
    expect(ack).not.toHaveBeenCalled();

    await playback.resume();
    expect(source.start).toHaveBeenCalledOnce();
    source.onended?.();
    expect(ack).not.toHaveBeenCalled();
    output(1.1);
    await vi.advanceTimersByTimeAsync(25);
    expect(ack).toHaveBeenCalledExactlyOnceWith({ ...binding, last_chunk_index: 0 });
    expect(failed).not.toHaveBeenCalled();
    playback.close();
  });

  it('never plays or acknowledges a blocked offer that was interrupted', async () => {
    const { playback, source, ack, failed } = setup();
    playback.interrupt();
    await playback.resume();
    expect(source.start).not.toHaveBeenCalled();
    expect(ack).not.toHaveBeenCalled();
    expect(failed).not.toHaveBeenCalled();
    playback.close();
  });

  it('ignores delayed envelopes from multiple retired presentations', async () => {
    const { playback, source, ack, failed, send } = setup();
    playback.interrupt();
    const next = { ...binding, playback_id: '33333333-3333-4333-8333-333333333333',
      response_id: '44444444-4444-4444-8444-444444444444' };
    send({ type: 'rtc.playback.started', ...next });
    playback.interrupt();
    for (const prior of [binding, next]) {
      send({ type: 'rtc.playback.started', ...prior });
      send({ type: 'rtc.playback.frame', playback_id: prior.playback_id, chunk_index: 0, pcm: btoa('\0'.repeat(640)) });
      send({ type: 'rtc.playback.finished', ...prior, last_chunk_index: 0 });
    }
    await playback.resume();
    expect(source.start).not.toHaveBeenCalled();
    expect(ack).not.toHaveBeenCalled();
    expect(failed).not.toHaveBeenCalled();
    playback.close();
  });
});
