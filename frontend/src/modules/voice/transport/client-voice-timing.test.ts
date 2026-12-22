import { describe, expect, it } from 'vitest';
import { outputPerformanceTime, timingFields } from './client-voice-timing';
import { parseServerFrame } from './voice-wire';

const context = { contextTime: 2, performanceTime: 10_000 };

describe('browser voice timing', () => {
  it('projects the captured and playback sample times onto one browser clock', () => {
    const speechEnd = outputPerformanceTime(0.75, context);
    const firstPlayback = outputPerformanceTime(2.25, context);
    expect(firstPlayback).toBe(10_250);
    expect(timingFields(9_750, firstPlayback!, 'audio_output_estimate', speechEnd)).toEqual({
      clock: 'audio_output_estimate', since_first_received_ms: 500, since_speech_end_ms: 1500,
    });
  });

  it('keeps receive timing if speech evidence is missing or ordered incorrectly', () => {
    expect(timingFields(10_000, 10_000, 'browser_monotonic', 11_000)).toEqual({
      clock: 'browser_monotonic', since_first_received_ms: 0,
    });
    expect(timingFields(10_000, 131_000, 'audio_output_estimate')).toBeUndefined();
    expect(outputPerformanceTime(2.25, { contextTime: 0, performanceTime: 0 })).toBeUndefined();
  });

  it('accepts only bounded speech-end timing frames with a matching call', () => {
    const call = '00000000-0000-4000-8000-000000000001';
    const event = {
      version: '1.0', type: 'server.telemetry.speech_end',
      event_id: '00000000-0000-4000-8000-000000000002', call_session_id: call, occurred_at: '2026-12-05T00:00:00Z',
      payload: { response_id: '00000000-0000-4000-8000-000000000003', audio_epoch: 1,
        turn_id: '00000000-0000-4000-8000-000000000004', speech_end_sample: 16_000 },
    };
    expect(parseServerFrame(JSON.stringify(event), call)).toMatchObject({ type: event.type });
    expect(parseServerFrame(JSON.stringify({ ...event, payload: { ...event.payload, speech_end_sample: 2_000_000 } }), call)).toBeNull();
    expect(parseServerFrame(JSON.stringify({ ...event, payload: { ...event.payload, transcript: 'not permitted' } }), call)).toBeNull();
  });
});
