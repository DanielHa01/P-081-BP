import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useBoundedPolling } from './useBoundedPolling';

afterEach(() => vi.useRealTimers());

describe('booking polling budget', () => {
  it('stops after the limit and starts a fresh budget for another operation', async () => {
    vi.useFakeTimers();
    const poll = vi.fn(async () => {});
    const { result, rerender, unmount } = renderHook(({ owner }) => useBoundedPolling(owner, false, poll, 2, 100), { initialProps: { owner: 'call-a:booking-a' as string | null } });
    await act(async () => { await vi.advanceTimersByTimeAsync(200); });
    expect(poll).toHaveBeenCalledTimes(2);
    expect(result.current).toBe(true);
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(poll).toHaveBeenCalledTimes(2);
    rerender({ owner: null });
    rerender({ owner: 'call-b:booking-b' });
    expect(result.current).toBe(false);
    await act(async () => { await vi.advanceTimersByTimeAsync(100); });
    expect(poll).toHaveBeenCalledTimes(3);
    unmount();
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(poll).toHaveBeenCalledTimes(3);
  });

  it('marks a response stale after switching owner', async () => {
    vi.useFakeTimers();
    let current: (() => boolean) | undefined;
    const poll = vi.fn(async (check: () => boolean) => { current = check; });
    const { rerender, unmount } = renderHook(({ owner }) => useBoundedPolling(owner, false, poll, 2, 100), { initialProps: { owner: 'one' } });
    await act(async () => { await vi.advanceTimersByTimeAsync(100); });
    expect(current?.()).toBe(true);
    rerender({ owner: 'two' });
    expect(current?.()).toBe(false);
    unmount();
  });
});
