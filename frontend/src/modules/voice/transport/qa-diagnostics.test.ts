import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();
vi.mock('@/shared/api', () => ({ apiRequest }));

async function load(enabled: boolean) {
  vi.resetModules();
  vi.stubEnv('VITE_QA_DIAGNOSTICS', enabled ? '1' : '');
  return import('./qa-diagnostics');
}

describe('QA browser diagnostics', () => {
  beforeEach(() => { vi.useFakeTimers(); apiRequest.mockReset(); apiRequest.mockResolvedValue(undefined); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllEnvs(); });

  it('makes no request at all in a production build', async () => {
    const qa = await load(false);
    qa.bindQaDiagnostics('c1', 's1');
    qa.qaDiagnostic({ kind: 'audio_context', state: 'suspended' });
    await vi.advanceTimersByTimeAsync(2000);
    expect(apiRequest).not.toHaveBeenCalled();
  });

  it('sends only closed enums, batched, bound to the session and without renewal side effects', async () => {
    const qa = await load(true);
    qa.bindQaDiagnostics('call-1', 'session-1');
    qa.qaDiagnostic({ kind: 'audio_context', state: 'suspended', target: 'presentation' });
    qa.qaDiagnostic({ kind: 'playback', state: 'error', reason: 'not_running', detail_code: 'resume_not_called' }, 'resp-1');
    await vi.advanceTimersByTimeAsync(1000);
    expect(apiRequest).toHaveBeenCalledTimes(2);          // one response id per request
    const [[path, options], [, second]] = apiRequest.mock.calls;
    expect(path).toBe('/api/v1/calls/call-1/livekit/client-diagnostics');
    expect(options).toMatchObject({ method: 'POST', renewAccessToken: false, keepCredentialOnUnauthorized: true });
    expect(options.json).toEqual({ session_id: 'session-1',
      events: [{ kind: 'audio_context', state: 'suspended', target: 'presentation' }] });
    expect(second.json).toEqual({ session_id: 'session-1', response_id: 'resp-1',
      events: [{ kind: 'playback', state: 'error', reason: 'not_running', detail_code: 'resume_not_called' }] });
    expect(JSON.stringify(options.json).length).toBeLessThan(2048);
  });

  it('does nothing before a session is bound and after it is cleared', async () => {
    const qa = await load(true);
    qa.qaDiagnostic({ kind: 'ui', state: 'clicked' });
    qa.bindQaDiagnostics('c', 's');
    qa.bindQaDiagnostics(null);
    qa.qaDiagnostic({ kind: 'ui', state: 'clicked' });
    await vi.advanceTimersByTimeAsync(1000);
    expect(apiRequest).not.toHaveBeenCalled();
  });

  it('never throws, and disables itself after repeated failures', async () => {
    const qa = await load(true);
    apiRequest.mockRejectedValue(new Error('429'));
    qa.bindQaDiagnostics('c', 's');
    for (let i = 0; i < 8; i += 1) {
      expect(() => qa.qaDiagnostic({ kind: 'speaker', state: 'error' })).not.toThrow();
      await vi.advanceTimersByTimeAsync(500);
    }
    expect(apiRequest.mock.calls.length).toBe(5);
  });

  it('bounds its queue and maps error names to a closed reason set', async () => {
    const qa = await load(true);
    qa.bindQaDiagnostics('c', 's');
    for (let i = 0; i < 100; i += 1) qa.qaDiagnostic({ kind: 'ui', state: 'clicked' });
    await vi.advanceTimersByTimeAsync(5000);
    const sent = apiRequest.mock.calls.reduce((n, call) => n + call[1].json.events.length, 0);
    expect(sent).toBeLessThanOrEqual(32);
    expect(qa.qaReason(Object.assign(new Error('secret message'), { name: 'NotAllowedError' }))).toBe('not_allowed');
    expect(qa.qaReason(new Error('x'))).toBe('unknown');
    expect(qa.qaReason('NotAllowedError')).toBe('unknown');
  });

  it('samples outbound RTP counter deltas as numbers only, one request in flight, silent after stop', async () => {
    const qa = await load(true);
    qa.bindQaDiagnostics('call-1', 'session-1');
    const report = (packets: number, bytes: number) => new Map<string, unknown>([
      ['a', { type: 'outbound-rtp', kind: 'audio', packetsSent: packets, bytesSent: bytes, ssrc: 99, id: 'x' }],
      ['b', { type: 'media-source', kind: 'audio', audioLevel: 0.25, trackIdentifier: 'secret' }],
    ]) as unknown as RTCStatsReport;
    const getStats = vi.fn().mockResolvedValueOnce(report(10, 800)).mockResolvedValueOnce(report(60, 4800)).mockResolvedValue(report(110, 8800));
    const stop = qa.startQaRtpSampler({ getStats }, 'session-1');
    await vi.advanceTimersByTimeAsync(2100);
    stop();
    await vi.advanceTimersByTimeAsync(3000);
    expect(getStats).toHaveBeenCalledTimes(2);
    const events = apiRequest.mock.calls.flatMap(([, options]) => options.json.events);
    expect(events).toEqual([{ kind: 'rtp_outbound', target: 'microphone', elapsed_ms: expect.any(Number), packets: 50, bytes: 4000, audio_level_milli: 250 }]);
    expect(JSON.stringify(events)).not.toMatch(/ssrc|secret|trackIdentifier/);
  });
});
