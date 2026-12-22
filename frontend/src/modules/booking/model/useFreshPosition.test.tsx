import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { expect, it, vi } from 'vitest';
import { defaultPositionPolicy } from './pickup-position';
import { useFreshPosition } from './useFreshPosition';

vi.mock('./pickup-position', async importOriginal => ({
  ...await importOriginal<typeof import('./pickup-position')>(),
  getPickupPositionPolicy: vi.fn(async () => ({ canStartCall: false, policy: defaultPositionPolicy })),
}));

it('removes an expired shared position without waiting for another ticket response', () => {
  vi.useFakeTimers();
  const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
  try {
    const fix = { measured_at_ms: Date.now() - defaultPositionPolicy.maxAge + 1_000 };
    const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
    const { result, rerender, unmount } = renderHook(({ position }) => useFreshPosition(position), {
      initialProps: { position: fix }, wrapper,
    });
    expect(result.current).toBe(fix);
    act(() => vi.advanceTimersByTime(1_000));
    expect(result.current).toBeNull();
    const fresh = { measured_at_ms: Date.now() };
    rerender({ position: fresh });
    expect(result.current).toBe(fresh);
    unmount();
  } finally {
    client.clear();
    vi.useRealTimers();
  }
});
