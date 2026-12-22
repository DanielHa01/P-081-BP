import { useEffect, useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '@/modules/auth';

function CancelQueriesOnExit({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  useEffect(() => () => {
    void queryClient.cancelQueries();
    queryClient.clear();
  }, [queryClient]);
  return children;
}

function QueryScope({ children }: { children: ReactNode }) {
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: {
      queries: { staleTime: 15_000, retry: 1, refetchOnWindowFocus: false },
      // Do not replay side effects without a backend idempotency contract.
      mutations: { retry: false },
    },
  }));
  return <QueryClientProvider client={queryClient}>
    <CancelQueriesOnExit>{children}</CancelQueriesOnExit>
  </QueryClientProvider>;
}

export function SessionQueryScope({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  const identity = session
    ? JSON.stringify([session.source, session.user.id, [...session.roles].sort()])
    : 'anonymous';
  // A different identity gets a fresh cache BEFORE its children render. Merely
  // clearing a shared client in a passive effect could briefly expose stale data.
  return <QueryScope key={identity}>{children}</QueryScope>;
}
