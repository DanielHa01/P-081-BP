import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { hasAccessToken, setAccessToken, subscribeUnauthorized } from '@/shared/api';

// Real shared API client (not mocked): the diagnostics must not be able to sign the user out.
describe('QA diagnostics against the real API client', () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllEnvs(); vi.unstubAllGlobals(); setAccessToken(null); });

  async function load() {
    vi.resetModules();
    vi.stubEnv('VITE_QA_DIAGNOSTICS', '1');
    return import('./qa-diagnostics');
  }

  it('keeps the credential and never fires the unauthorized handler on a 401', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 401 }));
    vi.stubGlobal('fetch', fetchMock);
    const renew = vi.fn().mockResolvedValue({ token: 'new', expiresIn: 600 });
    setAccessToken('live-token', { expiresIn: 600, renew });
    const unauthorized = vi.fn();
    const stop = subscribeUnauthorized(unauthorized);
    const qa = await load();
    qa.bindQaDiagnostics('call-1', 'session-1');
    qa.qaDiagnostic({ kind: 'audio_context', state: 'suspended' });
    await vi.advanceTimersByTimeAsync(500);
    stop();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(hasAccessToken()).toBe(true);
    expect(unauthorized).not.toHaveBeenCalled();
    expect(renew).not.toHaveBeenCalled();
  });

  it('does not report events of one session under another, nor after cleanup', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('live-token');
    const qa = await load();
    qa.bindQaDiagnostics('call-1', 'old');
    qa.qaDiagnostic({ kind: 'ui', state: 'clicked' });
    qa.bindQaDiagnostics('call-1', 'new');             // a reconnect: the old session's queue is dropped
    qa.qaDiagnostic({ kind: 'speaker', state: 'error' });
    await vi.advanceTimersByTimeAsync(500);
    const bodies = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body as string));
    expect(bodies).toHaveLength(1);
    expect(bodies[0]).toMatchObject({ session_id: 'new', events: [{ kind: 'speaker', state: 'error' }] });
    qa.qaDiagnostic({ kind: 'ui', state: 'clicked' });
    qa.bindQaDiagnostics(null);
    await vi.advanceTimersByTimeAsync(2000);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('sends one response id per request', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('live-token');
    const qa = await load();
    qa.bindQaDiagnostics('call-1', 'session-1');
    qa.qaDiagnostic({ kind: 'playback', state: 'started' }, 'resp-a');
    qa.qaDiagnostic({ kind: 'playback', state: 'failed' }, 'resp-b');
    await vi.advanceTimersByTimeAsync(2000);
    const bodies = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body as string));
    expect(bodies.map((b) => [b.response_id, b.events.length])).toEqual([['resp-a', 1], ['resp-b', 1]]);
  });

  it('drops a late callback that belongs to a session which is no longer bound', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('live-token');
    const qa = await load();
    qa.bindQaDiagnostics('call-1', 'new');
    qa.qaDiagnostic({ kind: 'speaker', state: 'error' }, undefined, 'old');   // e.g. element.play().catch of the old attempt
    qa.qaDiagnostic({ kind: 'speaker', state: 'error' }, undefined, 'new');
    await vi.advanceTimersByTimeAsync(1000);
    const bodies = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body as string));
    expect(bodies).toHaveLength(1);
    expect(bodies[0].events).toHaveLength(1);
  });
});
