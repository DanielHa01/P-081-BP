import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { defaultPositionPolicy, getPickupPositionPolicy } from './pickup-position';

export function useFreshPosition<T extends { measured_at_ms: number }>(position: T | null): T | null {
  const { data } = useQuery({
    queryKey: ['pickup-position-policy'],
    queryFn: ({ signal }) => getPickupPositionPolicy(signal),
    enabled: !!position,
    staleTime: 60_000,
    retry: false,
  });
  const [checkedAt, setCheckedAt] = useState(0);
  const maxAge = data?.policy.maxAge ?? defaultPositionPolicy.maxAge;
  const expiresAt = position ? position.measured_at_ms + maxAge : 0;
  useEffect(() => {
    if (!expiresAt) return;
    const remaining = expiresAt - Date.now();
    if (remaining <= 0) return;
    const timer = window.setTimeout(() => setCheckedAt(expiresAt), remaining);
    return () => window.clearTimeout(timer);
  }, [expiresAt]);
  return expiresAt > Math.max(checkedAt, Date.now()) ? position : null;
}
