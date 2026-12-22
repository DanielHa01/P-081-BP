import { act, renderHook } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import type { RideObject } from '../api/ride.gateway';
import { recordRideDeadline, transferRideDeadline, useRideDeadline, type RideDeadlineMemory } from './ride-deadline';

const serverStart = Date.parse('2026-12-05T00:00:00Z');
afterEach(() => vi.useRealTimers());

it('subtracts 38 seconds of request time and keeps the same quote deadline across clock changes, replay and remount', () => {
  vi.useFakeTimers({ now: serverStart, toFake: ['Date', 'performance', 'setTimeout', 'clearTimeout'] });
  const quote = { quote_id: 'old', expires_at: new Date(serverStart + 300_000).toISOString() };
  vi.advanceTimersByTime(38_000);
  const first = recordRideDeadline(quote, serverStart, 38_000);
  const memory: RideDeadlineMemory = new Map();
  const { result, rerender, unmount } = renderHook(({ resource }: { resource: RideObject | null }) => useRideDeadline(resource, 'quote_id', memory),
    { initialProps: { resource: first as RideObject | null } });
  expect(result.current.remaining).toBe(262);
  vi.setSystemTime(serverStart - 3_600_000);
  act(() => vi.advanceTimersByTime(1_000));
  act(() => vi.advanceTimersByTime(1_000));
  expect(result.current.remaining).toBe(260);
  const delayedReplay = recordRideDeadline({ ...quote }, serverStart + 39_000, 20);
  rerender({ resource: transferRideDeadline(delayedReplay, { ...quote, options: [] }) });
  expect(result.current.remaining).toBe(260);
  rerender({ resource: null });
  unmount();
  vi.setSystemTime(serverStart + 3_600_000);
  const next = renderHook(({ resource }) => useRideDeadline(resource, 'quote_id', memory), { initialProps: { resource: delayedReplay } });
  expect(next.result.current.remaining).toBe(260);
  act(() => {
    vi.advanceTimersByTime(260_000);
    document.dispatchEvent(new Event('visibilitychange'));
  });
  expect(next.result.current.remaining).toBe(0);
  expect(next.result.current.isOpen()).toBe(false);
  next.rerender({ resource: recordRideDeadline({ quote_id: 'new', expires_at: new Date(serverStart + 600_000).toISOString() }, serverStart + 300_000, 0) });
  expect(next.result.current.remaining).toBe(300);
});

it('does not retain a synthetic zero deadline from a recovery record missing the server expiry', () => {
  vi.useFakeTimers({ now: serverStart, toFake: ['Date', 'performance', 'setTimeout', 'clearTimeout'] });
  const { result, rerender } = renderHook(({ resource }: { resource: RideObject }) => useRideDeadline(resource, 'confirmation_request_id'),
    { initialProps: { resource: { confirmation_request_id: 'recover-me' } as RideObject } });
  expect(result.current.isOpen()).toBe(false);
  const live = recordRideDeadline({ confirmation_request_id: 'recover-me', expires_at: new Date(serverStart + 30_000).toISOString() }, serverStart, 0);
  rerender({ resource: live });
  expect(result.current.remaining).toBe(30);
  rerender({ resource: { ...live, status: 'EXPIRED' } });
  expect(result.current.isOpen()).toBe(false);
});
