import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useCallSession } from './useCallSession';
import type { VoiceTransport } from '../transport/VoiceTransport';

function controlledTransport() {
  let listener: (event: unknown) => void = () => {};
  let callId = '';
  let complete: () => void = () => {};
  const transport: VoiceTransport = {
    connect: vi.fn((options) => { callId = options.callId; return new Promise<void>((resolve) => { complete = resolve; }); }),
    disconnect: vi.fn(), stopPlayback: vi.fn(), interrupt: vi.fn(async () => {}),
    onEvent: vi.fn((callback) => { listener = callback; return vi.fn(); }),
  };
  return {
    transport, complete: () => complete(),
    // Deliberately allow late callback even after unsubscribe, emulating an in-flight event.
    emit: () => listener({ version: 1, callId, eventId: `${callId}:1`, seq: 1, type: 'session.ready' }),
  };
}

describe('voice owner lifecycle', () => {
  it('late events and connect completion cannot replace a newer session', async () => {
    const old = controlledTransport();
    const current = controlledTransport();
    const factory = vi.fn().mockReturnValueOnce(old.transport).mockReturnValueOnce(current.transport);
    const { result } = renderHook(() => useCallSession(factory));
    let first!: Promise<void>;
    let second!: Promise<void>;
    act(() => { first = result.current.start(); });
    act(() => { second = result.current.start(); });
    const currentId = result.current.state.callId;
    act(() => { old.emit(); });
    expect(result.current.state.phase).toBe('connecting');
    act(() => { current.emit(); });
    await act(async () => { old.complete(); current.complete(); await Promise.all([first, second]); });
    expect(result.current.state.callId).toBe(currentId);
    expect(result.current.state.phase).toBe('listening');
    expect(old.transport.disconnect).toHaveBeenCalled();
  });

  it('unmount stops playback and disconnects even while connecting', async () => {
    const adapter = controlledTransport();
    const { result, unmount } = renderHook(() => useCallSession(() => adapter.transport));
    let pending!: Promise<void>;
    act(() => { pending = result.current.start(); });
    unmount();
    adapter.complete();
    await pending;
    expect(adapter.transport.stopPlayback).toHaveBeenCalled();
    expect(adapter.transport.disconnect).toHaveBeenCalled();
  });
});
