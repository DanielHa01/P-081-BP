import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest } from './http';
import { ApiError } from './errors';
import { getBackendHealth } from './health';

afterEach(() => vi.unstubAllGlobals());

describe('HTTP integration boundary', () => {
  it('does not retry a failed mutation or expose raw server details', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('private server data', { status: 500 }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(apiRequest('/bookings', { method: 'POST', json: { draft: true } }))
      .rejects.toThrow('HTTP 500');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  it('rejects a malformed real health response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: true }))));
    await expect(getBackendHealth()).rejects.toBeInstanceOf(ApiError);
  });
  it('exposes contract error codes without exposing the response message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({
      error: { code: 'QUOTE_EXPIRED', message: 'private details', recovery_action: 'REFRESH_QUOTE', retryable: false },
    }), { status: 409 })));
    try {
      await apiRequest('/api/v1/quotes/example');
      throw new Error('Expected a failure');
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect(error).toMatchObject({ status: 409, code: 'QUOTE_EXPIRED', recoveryAction: 'REFRESH_QUOTE', retryable: false });
      expect((error as Error).message).not.toContain('private details');
    }
  });
  it('supports a no-content response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(apiRequest('/sample')).resolves.toBeUndefined();
  });
});
