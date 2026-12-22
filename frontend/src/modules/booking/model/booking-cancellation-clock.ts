import type { RideObject } from '../api/ride.gateway';

type CancellationClock = { remainingMs: number; wall: number; monotonic: number };
const clocks = new WeakMap<RideObject, CancellationClock>();

export function recordCancellationClock(booking: RideObject): RideObject {
  const remainingMs = Date.parse(String(booking.cancellation_deadline)) - Date.parse(String(booking.cancellation_checked_at));
  if (booking.status === 'CONFIRMED' && Number.isFinite(remainingMs)) {
    clocks.set(booking, { remainingMs, wall: Date.now(), monotonic: performance.now() });
  }
  return booking;
}

export function cancellationClock(booking: RideObject) { return clocks.get(booking); }

export function cancellationTimeLeft(clock: CancellationClock) {
  return Math.max(0, clock.remainingMs - Math.max(0, Date.now() - clock.wall, performance.now() - clock.monotonic));
}
