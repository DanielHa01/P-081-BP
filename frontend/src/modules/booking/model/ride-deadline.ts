import { useEffect, useLayoutEffect, useState } from 'react';
import type { RideObject } from '../api/ride.gateway';

const samples = new WeakMap<RideObject, number>();

export function recordRideDeadline(resource: RideObject, serverTime: number, elapsedMs: number) {
  if (Number.isFinite(serverTime)) {
    const remainingMs = Date.parse(String(resource.expires_at)) - serverTime - elapsedMs;
    if (Number.isFinite(remainingMs)) samples.set(resource, performance.now() + Math.max(0, remainingMs));
  }
  return resource;
}

export function transferRideDeadline(original: RideObject, projected: RideObject) {
  const deadline = samples.get(original);
  if (deadline !== undefined) samples.set(projected, deadline);
  return projected;
}

type Deadline = { resource: RideObject | null; id: unknown; expires: number; observed: number };
type Field = 'quote_id' | 'confirmation_request_id';
export type RideDeadlineMemory = Map<Field, { id: string; expires: number }>;

function reconcileDeadline(resource: RideObject | null, field: string, previous?: Deadline): Deadline {
  const observed = performance.now();
  if (!resource && previous) return { ...previous, resource, observed };
  const absolute = Date.parse(String(resource?.expires_at));
  const id = Number.isFinite(absolute) ? resource?.[field] : undefined;
  const sample = resource && id ? samples.get(resource) ?? observed + Math.max(0, absolute - Date.now()) : observed;
  const expires = resource?.status === 'EXPIRED' ? observed : sample;
  return { resource, id, expires: id && previous?.id === id ? Math.min(previous.expires, expires) : expires, observed };
}

export function useRideDeadline(resource: RideObject | null, field: Field, memory?: RideDeadlineMemory) {
  const [deadline, setDeadline] = useState(() => reconcileDeadline(resource, field));
  if (deadline.resource !== resource) setDeadline(reconcileDeadline(resource, field, deadline));
  const [tick, setTick] = useState(() => performance.now());
  const { id, observed } = deadline;
  const remembered = memory?.get(field);
  const expires = remembered && remembered.id === id ? Math.min(remembered.expires, deadline.expires) : deadline.expires;
  useLayoutEffect(() => {
    if (resource && typeof id === 'string') memory?.set(field, { id, expires });
  }, [expires, field, id, memory, resource]);
  const remaining = resource ? Math.max(0, Math.ceil((expires - Math.max(observed, tick)) / 1000)) : 0;
  useEffect(() => {
    if (!remaining) return;
    const update = () => setTick(performance.now());
    const milliseconds = expires - performance.now();
    const timeout = window.setTimeout(update, Math.max(0, milliseconds - (remaining - 1) * 1000));
    document.addEventListener('visibilitychange', update);
    return () => { window.clearTimeout(timeout); document.removeEventListener('visibilitychange', update); };
  }, [expires, remaining, tick]);
  return { remaining, isOpen: () => !!resource && performance.now() < expires };
}
