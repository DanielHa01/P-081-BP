import { afterEach, describe, expect, it, vi } from 'vitest';
import { cancellationClock, cancellationTimeLeft, recordCancellationClock } from './booking-cancellation-clock';

afterEach(() => vi.useRealTimers());

describe('booking cancellation clock', () => {
  it('charges time spent on radar against a received snapshot even with a skewed device clock', () => {
    vi.useFakeTimers({ now: new Date('2026-12-04T20:00:00Z') });
    const booking = recordCancellationClock({ status: 'CONFIRMED',
      cancellation_checked_at: '2026-12-04T10:00:00Z', cancellation_deadline: '2026-12-04T10:03:00Z' });
    vi.advanceTimersByTime(5_000);
    const clock = cancellationClock(booking)!;
    expect(cancellationTimeLeft(clock)).toBe(175_000);
    vi.advanceTimersByTime(175_000);
    expect(cancellationTimeLeft(clock)).toBe(0);
  });

  it('does not infer an expiry for a cancelled or incomplete snapshot', () => {
    expect(cancellationClock(recordCancellationClock({ status: 'CONFIRMED' }))).toBeUndefined();
    expect(cancellationClock(recordCancellationClock({ status: 'CANCELLED',
      cancellation_checked_at: '2026-12-04T10:00:00Z', cancellation_deadline: '2026-12-04T10:03:00Z' }))).toBeUndefined();
  });
});
