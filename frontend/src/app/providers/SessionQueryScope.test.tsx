import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, useQueryClient } from '@tanstack/react-query';
import { describe, expect, it } from 'vitest';
import { AuthProvider, useAuth } from '@/modules/auth';
import { SessionQueryScope } from './SessionQueryScope';

function Probe({ expose }: { expose: (client: QueryClient) => void }) {
  const client = useQueryClient();
  const auth = useAuth();
  expose(client);
  return <>
    <output data-testid="scope-identity">{auth.session?.user.id ?? 'anonymous'}</output>
    <button onClick={() => auth.signInDemo('customer')}>Customer</button>
    <button onClick={() => auth.signInDemo('operator')}>Operator</button>
    <button onClick={() => { void auth.signOut(); }}>Logout</button>
  </>;
}

describe('query cache session isolation', () => {
  it('cancels in-flight requests and clears the old cache when switching identity or logging out', async () => {
    let active: QueryClient | undefined;
    render(<AuthProvider demo><SessionQueryScope><Probe expose={(client) => { active = client; }} /></SessionQueryScope></AuthProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'Customer' }));
    const customerClient = active!;
    customerClient.setQueryData(['private-trip'], { id: 'customer-only' });
    let requestSignal: AbortSignal | undefined;
    const inFlight = customerClient.fetchQuery({
      queryKey: ['private-pending'],
      queryFn: ({ signal }) => { requestSignal = signal; return new Promise(() => undefined); },
    }).catch(() => undefined);
    fireEvent.click(screen.getByRole('button', { name: 'Operator' }));
    expect(active).not.toBe(customerClient);
    expect(active?.getQueryData(['private-trip'])).toBeUndefined();
    expect(customerClient.getQueryCache().getAll()).toHaveLength(0);
    expect(requestSignal?.aborted).toBe(true);
    await act(async () => { await inFlight; });

    const operatorClient = active!;
    operatorClient.setQueryData(['assigned-queue'], ['operator-only']);
    fireEvent.click(screen.getByRole('button', { name: 'Logout' }));
    await waitFor(() => expect(screen.getByTestId('scope-identity')).toHaveTextContent('anonymous'));
    expect(active).not.toBe(operatorClient);
    expect(active?.getQueryData(['assigned-queue'])).toBeUndefined();
    expect(operatorClient.getQueryCache().getAll()).toHaveLength(0);
  });
});
