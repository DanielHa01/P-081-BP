import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider } from './AuthProvider';
import { useAuth } from './useAuth';
import type { AuthContextValue } from './auth-context';
import type { AuthSession } from './roles';
import type { AuthGateway } from '../api/auth.gateway';
import { apiRequest, hasAccessToken, setAccessToken } from '@/shared/api';

function Probe({ expose }: { expose?: (auth: AuthContextValue) => void }) {
  const auth = useAuth();
  expose?.(auth);
  return <>
    <output data-testid="auth-status">{auth.status}</output>
    <output data-testid="auth-identity">{auth.session?.user.id ?? 'none'}</output>
    <button onClick={() => auth.signInDemo('operator')}>Demo operator</button>
    <button onClick={() => { void auth.signOut(); }}>Sign out</button>
  </>;
}

describe('AuthProvider', () => {
  it('reports live authentication unavailable instead of granting a demo identity', async () => {
    let latest: AuthContextValue | undefined;
    render(<AuthProvider demo={false}><Probe expose={(value) => { latest = value; }} /></AuthProvider>);
    await waitFor(() => expect(screen.getByTestId('auth-status')).toHaveTextContent('unavailable'));
    expect(() => latest?.signInDemo('operator')).toThrow('Demo identities are disabled');
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('none');
  });

  it('keeps demo identities in memory only and loses them after provider remount', () => {
    const local = vi.spyOn(Storage.prototype, 'setItem');
    const view = render(<AuthProvider demo><Probe /></AuthProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'Demo operator' }));
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('demo-operator');
    view.unmount();
    render(<AuthProvider demo><Probe /></AuthProvider>);
    expect(screen.getByTestId('auth-status')).toHaveTextContent('anonymous');
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('none');
    expect(local).not.toHaveBeenCalled();
  });

  it('does not restore a stale session if getSession resolves after logout', async () => {
    let resolveSession: (session: AuthSession | null) => void = () => undefined;
    let requestSignal: AbortSignal | undefined;
    const gateway: AuthGateway = {
      getSession: (signal) => {
        requestSignal = signal;
        return new Promise((resolve) => { resolveSession = resolve; });
      },
      signOut: vi.fn().mockResolvedValue(undefined),
    };
    render(<AuthProvider demo={false} gateway={gateway}><Probe /></AuthProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
    await waitFor(() => expect(screen.getByTestId('auth-status')).toHaveTextContent('anonymous'));
    expect(requestSignal?.aborted).toBe(true);
    await act(async () => resolveSession({ user: { id: 'old', displayName: 'Old' }, roles: ['operator'], source: 'backend' }));
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('none');
  });

  it('clears the authenticated session when the server rejects the active token', async () => {
    const gateway: AuthGateway = {
      getSession: vi.fn().mockResolvedValue({ user: { id: 'customer', displayName: 'Test' }, roles: ['customer'], source: 'backend' }),
      signOut: vi.fn().mockResolvedValue(undefined),
    };
    setAccessToken('expired-token');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })));
    render(<AuthProvider demo={false} gateway={gateway}><Probe /></AuthProvider>);
    await waitFor(() => expect(screen.getByTestId('auth-status')).toHaveTextContent('authenticated'));
    await act(async () => { await expect(apiRequest('/api/v1/bookings')).rejects.toThrow(); });
    expect(screen.getByTestId('auth-status')).toHaveTextContent('anonymous');
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('none');
    setAccessToken(null); vi.unstubAllGlobals();
  });

  it('does not install a login token that arrives after logout', async () => {
    let resolveLogin: (result: { session: AuthSession; token: string }) => void = () => undefined;
    let latest: AuthContextValue | undefined;
    const gateway: AuthGateway = {
      getSession: vi.fn().mockResolvedValue(null), signOut: vi.fn().mockResolvedValue(undefined),
      login: () => new Promise((resolve) => { resolveLogin = resolve; }),
    };
    render(<AuthProvider demo={false} gateway={gateway}><Probe expose={(value) => { latest = value; }} /></AuthProvider>);
    await waitFor(() => expect(screen.getByTestId('auth-status')).toHaveTextContent('anonymous'));
    let login: Promise<AuthSession | null> | undefined;
    act(() => { login = latest?.signIn('test@example.test', 'password'); });
    await act(async () => { await latest?.signOut(); });
    await act(async () => {
      resolveLogin({ session: { user: { id: 'old', displayName: 'Old' }, roles: ['customer'], source: 'backend' }, token: 'late-token' });
      await login;
    });
    expect(screen.getByTestId('auth-identity')).toHaveTextContent('none');
    expect(hasAccessToken()).toBe(false);
  });

  it('finishes a new login when a request made with the previous token fails late', async () => {
    let latest: AuthContextValue | undefined;
    let reply: (response: Response) => void = () => undefined;
    let finishLogin: (result: { session: AuthSession; token: string }) => void = () => undefined;
    const user: AuthSession = { user: { id: 'new', displayName: 'Test' }, roles: ['customer'], source: 'backend' };
    const gateway: AuthGateway = {
      getSession: vi.fn().mockResolvedValue(null), signOut: vi.fn().mockResolvedValue(undefined),
      login: () => new Promise((resolve) => { finishLogin = resolve; }),
    };
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { reply = resolve; })));
    setAccessToken('previous-token');
    try {
      render(<AuthProvider demo={false} gateway={gateway}><Probe expose={(value) => { latest = value; }} /></AuthProvider>);
      await waitFor(() => expect(screen.getByTestId('auth-status')).toHaveTextContent('anonymous'));
      const oldRequest = apiRequest('/api/v1/bookings').catch(() => null);
      let signingIn: Promise<AuthSession | null> | undefined;
      act(() => { signingIn = latest?.signIn('new@example.test', 'password'); });
      await act(async () => {
        reply(new Response('{}', { status: 401 }));
        await oldRequest;
        finishLogin({ session: user, token: 'new-token' });
        await signingIn;
      });
      expect(screen.getByTestId('auth-identity')).toHaveTextContent('new');
    } finally {
      setAccessToken(null);
      vi.unstubAllGlobals();
    }
  });
});
