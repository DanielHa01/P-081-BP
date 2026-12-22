import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest, hasAccessToken, setAccessToken } from '@/shared/api';
import { realAuthGateway } from './auth.gateway';

const profile = vi.hoisted(() => ({ webSessions: false }));
vi.mock('@/shared/config', async importOriginal => {
  const config = await importOriginal<typeof import('@/shared/config')>();
  return { ...config, env: { ...config.env, get webSessions() { return profile.webSessions; } } };
});

afterEach(() => { profile.webSessions = false; setAccessToken(null); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

const account = { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Test', role: 'OPERATOR' };
const envelope = (data: unknown) => Response.json({
  data, meta: { api_version: '1.0', trace_id: '00000000-0000-4000-8000-000000000900', server_time: '2026-11-16T00:00:00Z' },
});
const grant = (letter: string, user = account) => envelope({
  access_token: letter.repeat(30), token_type: 'Bearer', expires_in: 900, user,
});

describe('real auth gateway', () => {
  it('renews once past the old 15-minute boundary and sends each business request once', async () => {
    profile.webSessions = true;
    const clock = vi.spyOn(performance, 'now').mockReturnValue(0);
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(grant('a')).mockResolvedValueOnce(envelope(account))
      .mockResolvedValueOnce(grant('b')).mockImplementation(async () => Response.json({}));
    vi.stubGlobal('fetch', fetchMock);
    await realAuthGateway.getSession(new AbortController().signal);
    clock.mockReturnValue(901_000);
    await Promise.all([
      apiRequest('/api/v1/bookings', { method: 'POST', json: { booking: true }, headers: { 'Idempotency-Key': 'original' } }),
      apiRequest('/api/v1/bookings'),
    ]);
    expect(fetchMock.mock.calls.map(([url, req]) => [new URL(url, 'http://localhost').pathname, req.method])).toEqual([
      ['/api/v1/auth/session', 'POST'], ['/api/v1/auth/me', undefined], ['/api/v1/auth/session', 'POST'],
      ['/api/v1/bookings', 'POST'], ['/api/v1/bookings', undefined],
    ]);
    expect(fetchMock.mock.calls[3][1].headers.get('Authorization')).toBe(`Bearer ${'b'.repeat(30)}`);
    expect(fetchMock.mock.calls[3][1].headers.get('Idempotency-Key')).toBe('original');
  });

  it('renews after sleep even when the monotonic clock did not advance', async () => {
    profile.webSessions = true;
    vi.spyOn(performance, 'now').mockReturnValue(0);
    const calendar = vi.spyOn(Date, 'now').mockReturnValue(0);
    const fetchMock = vi.fn().mockResolvedValueOnce(grant('a')).mockResolvedValueOnce(envelope(account))
      .mockResolvedValueOnce(grant('b')).mockResolvedValueOnce(Response.json({}));
    vi.stubGlobal('fetch', fetchMock);
    await realAuthGateway.getSession(new AbortController().signal);
    calendar.mockReturnValue(901_000);
    await apiRequest('/api/v1/operator/handoffs');
    expect(fetchMock.mock.calls[2][0]).toMatch(/\/auth\/session$/);
    expect(fetchMock.mock.calls[3][1].headers.get('Authorization')).toBe(`Bearer ${'b'.repeat(30)}`);
  });

  it.each(['GET', 'POST'])('recovers a rejected token for %s without automatically repeating a write', async (method) => {
    profile.webSessions = true;
    const fetchMock = vi.fn().mockResolvedValueOnce(grant('a')).mockResolvedValueOnce(envelope(account))
      .mockResolvedValueOnce(new Response('{}', { status: 401 })).mockResolvedValueOnce(grant('b'))
      .mockResolvedValueOnce(Response.json({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);
    await realAuthGateway.getSession(new AbortController().signal);
    const request = apiRequest('/api/v1/bookings', { method });
    if (method === 'GET') await expect(request).resolves.toEqual({ ok: true });
    else await expect(request).rejects.toMatchObject({ status: 401 });
    expect(fetchMock).toHaveBeenCalledTimes(method === 'GET' ? 5 : 4);
    expect(fetchMock.mock.calls[3][0]).toMatch(/\/auth\/session$/);
    expect(hasAccessToken()).toBe(true);
  });

  it.each(['expired', 'changed user', 'offline'] as const)('handles %s at renewal before dispatching a write', async (failure) => {
    profile.webSessions = true;
    const clock = vi.spyOn(performance, 'now').mockReturnValue(0);
    const response = failure === 'expired' ? new Response('{}', { status: 401 }) : failure === 'changed user'
      ? grant('b', { ...account, user_id: '00000000-0000-4000-8000-000000000999' }) : new Response('{}', { status: 503 });
    const fetchMock = vi.fn().mockResolvedValueOnce(grant('a')).mockResolvedValueOnce(envelope(account)).mockResolvedValueOnce(response);
    vi.stubGlobal('fetch', fetchMock);
    await realAuthGateway.getSession(new AbortController().signal);
    clock.mockReturnValue(901_000);
    await expect(apiRequest('/api/v1/bookings', { method: 'POST' })).rejects.toThrow();
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(hasAccessToken()).toBe(failure === 'offline');
  });

  it('revokes a web session through its cookie when signing out', async () => {
    profile.webSessions = true;
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
    await realAuthGateway.signOut();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, request] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/v1\/auth\/session$/);
    expect(request.method).toBe('DELETE');
    expect(request.credentials).toBe('include');
    expect(request.headers.get('X-GSM-Web-Session')).toBe('1');
  });

  it('sends credentials to the contract endpoint and maps the server role', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      data: { access_token: 'a'.repeat(30), token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Test', role: 'OPERATOR' } },
      meta: { api_version: '1.0', trace_id: '00000000-0000-4000-8000-000000000900', server_time: '2026-11-16T00:00:00Z' },
    })));
    vi.stubGlobal('fetch', fetchMock);
    const result = await realAuthGateway.login!('test@example.test', 'password', new AbortController().signal);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/auth\/login$/);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ email: 'test@example.test', password: 'password' });
    expect(result.session.roles).toEqual(['operator']);
    setAccessToken(result.token);
    fetchMock.mockResolvedValueOnce(new Response('{}'));
    await apiRequest('/api/v1/status');
    expect(fetchMock.mock.calls[1][1].headers.get('Authorization')).toBe(`Bearer ${result.token}`);
    await realAuthGateway.signOut();
    fetchMock.mockResolvedValueOnce(new Response('{}'));
    await apiRequest('/api/v1/status');
    expect(fetchMock.mock.calls[2][1].headers.has('Authorization')).toBe(false);
  });

  it('rejects an unknown server role and propagates network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({
      data: { access_token: 'a'.repeat(30), token_type: 'Bearer', expires_in: 900,
        user: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Test', role: 'ADMIN' } }, meta: { api_version: '1.0', trace_id: '00000000-0000-4000-8000-000000000900', server_time: '2026-11-16T00:00:00Z' },
    }))).mockRejectedValueOnce(new Error('network')));
    await expect(realAuthGateway.login!('test@example.test', 'password', new AbortController().signal)).rejects.toThrow();
    await expect(realAuthGateway.login!('test@example.test', 'password', new AbortController().signal)).rejects.toThrow();
  });

  it('checks the current session using getMe and clears an expired token', async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({
      data: { user_id: '00000000-0000-4000-8000-000000000001', display_name: 'Test', role: 'CUSTOMER' }, meta: { api_version: '1.0', trace_id: '00000000-0000-4000-8000-000000000900', server_time: '2026-11-16T00:00:00Z' },
    }))).mockResolvedValueOnce(new Response('{}', { status: 401 }));
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken('session-token');
    expect((await realAuthGateway.getSession(new AbortController().signal))?.roles).toEqual(['customer']);
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/auth\/me$/);
    expect(fetchMock.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer session-token');
    expect(await realAuthGateway.getSession(new AbortController().signal)).toBeNull();
    expect(await realAuthGateway.getSession(new AbortController().signal)).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
