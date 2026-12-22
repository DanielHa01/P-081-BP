import { useEffect, useState } from 'react';
import { ApiError } from '@/shared/api';
import type { RideGateway, RoutePreview, VehicleCategory } from '../api/ride.gateway';

export function useRoutePreview(gateway: RideGateway, callId: string, revision: number, category: VehicleCategory, enabled: boolean,
  pickupId?: string, dropoffId?: string) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; preview: RoutePreview | null; errorCode?: string }>();
  const key = enabled && callId && gateway.previewRoute ? JSON.stringify([callId, revision, category, pickupId, dropoffId, attempt]) : '';
  useEffect(() => {
    if (!key || !gateway.previewRoute) return;
    const controller = new AbortController();
    let expiry: number | undefined;
    void gateway.previewRoute(callId, category, revision, { pickup_candidate_id: pickupId, dropoff_candidate_id: dropoffId }, controller.signal)
      .then((preview) => {
        if (controller.signal.aborted) return;
        const remaining = Date.parse(preview.map_route.expires_at) - Date.now();
        setResult({ key, preview: remaining > 0 ? preview : null });
        if (remaining > 0) expiry = window.setTimeout(() => setResult({ key, preview: null }), remaining);
      }).catch((error: unknown) => {
        if (!controller.signal.aborted) setResult({ key, preview: null, errorCode: error instanceof ApiError ? error.code : undefined });
      });
    return () => { controller.abort(); window.clearTimeout(expiry); };
  }, [gateway, key, callId, revision, category, pickupId, dropoffId]);
  const current = result?.key === key ? result : undefined;
  return { preview: current?.preview ?? null, loading: !!key && !current, failed: !!key && !!current && !current.preview,
    errorCode: current?.errorCode,
    retry: () => setAttempt((value) => value + 1) };
}
