import { apiRequest } from '@/shared/api';

type PositionFailure = 'DENIED' | 'TIMEOUT' | 'UNAVAILABLE' | 'STALE_POSITION' | 'LOW_ACCURACY';
type PositionResult = { position: GeolocationPosition } | { failure: PositionFailure; retry: boolean };

export type PickupPositionPolicy = { maxAge: number; maxAccuracy: number; futureSkew: number };
export const defaultPositionPolicy: PickupPositionPolicy = { maxAge: 120_000, maxAccuracy: 200, futureSkew: 30_000 };
const POSITION_BUDGET_MS = 12_000;
type Acquisition = { deadline?: number; permission?: PermissionStatus };

// Only the opaque call reference survives a reload in this tab. The API checks its owner.
export function pickupCallForReload(actorId?: string, callId?: string | null) {
  if (!actorId) return undefined;
  const key = `gsm08:pickup-call:${actorId}`;
  try {
    if (callId === null) sessionStorage.removeItem(key);
    else if (callId) sessionStorage.setItem(key, callId);
    return sessionStorage.getItem(key) ?? undefined;
  } catch { return undefined; }
}

export async function getPickupPositionPolicy(signal: AbortSignal) {
  const response = await apiRequest('/ready', { signal, useAccessToken: false, cache: 'no-store', timeoutMs: 3000 }) as {
    capabilities?: { pickup_location_can_start_call?: unknown; pickup_location?: { max_age_s?: unknown; max_accuracy_m?: unknown; future_skew_s?: unknown } };
  } | undefined;
  const { max_age_s, max_accuracy_m, future_skew_s } = response?.capabilities?.pickup_location ?? {};
  const valid = typeof max_age_s === 'number' && Number.isFinite(max_age_s) && max_age_s > 0 &&
      typeof max_accuracy_m === 'number' && Number.isFinite(max_accuracy_m) && max_accuracy_m > 0 &&
      typeof future_skew_s === 'number' && Number.isFinite(future_skew_s) && future_skew_s >= 0;
  return {
    canStartCall: response?.capabilities?.pickup_location_can_start_call === true,
    policy: valid ? { maxAge: max_age_s * 1000, maxAccuracy: max_accuracy_m, futureSkew: future_skew_s * 1000 } : defaultPositionPolicy,
  };
}

export const positionMessage: Record<PositionFailure, string> = {
  DENIED: 'Bạn chưa cho phép vị trí. Hãy nhập điểm đón hoặc mở quyền vị trí trong cài đặt của trang rồi thử lại.',
  TIMEOUT: 'Thiết bị lấy vị trí quá lâu. Hãy thử lại hoặc nhập điểm đón.',
  UNAVAILABLE: 'Thiết bị chưa cung cấp được vị trí. Hãy kiểm tra cài đặt định vị hoặc nhập điểm đón.',
  STALE_POSITION: 'Vị trí thiết bị đã cũ. Hãy thử lại hoặc nhập điểm đón.',
  LOW_ACCURACY: 'Vị trí chưa đủ chính xác. Hãy bật định vị chính xác hoặc nhập điểm đón.',
};

function validatePosition(position: GeolocationPosition, policy: PickupPositionPolicy): PositionResult {
  const { latitude, longitude, accuracy } = position.coords;
  if (!Number.isFinite(accuracy) || accuracy < 0 || accuracy > policy.maxAccuracy) return { failure: 'LOW_ACCURACY', retry: true };
  const age = Date.now() - position.timestamp;
  if (!Number.isFinite(age) || age > policy.maxAge || age < -policy.futureSkew) return { failure: 'STALE_POSITION', retry: true };
  if (!Number.isFinite(latitude) || Math.abs(latitude) > 90 || !Number.isFinite(longitude) || Math.abs(longitude) > 180) {
    return { failure: 'UNAVAILABLE', retry: false };
  }
  return { position };
}

export function reusablePosition(position: GeolocationPosition | null, policy: PickupPositionPolicy): position is GeolocationPosition {
  return !!position && 'position' in validatePosition(position, policy);
}

function getPosition(geolocation: Geolocation, options: Required<PositionOptions>, acquisition: Acquisition,
  signal: AbortSignal, currentPolicy: () => PickupPositionPolicy) {
  return new Promise<PositionResult>((resolve, reject) => {
    signal.throwIfAborted();
    const permission = acquisition.permission;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let settled = false;

    function cleanup() {
      settled = true;
      clearTimeout(timer);
      signal.removeEventListener('abort', abort);
      permission?.removeEventListener('change', permissionChanged);
    }
    function abort() { if (!settled) { cleanup(); reject(signal.reason); } }
    function finish(result: PositionResult) { if (!settled) { cleanup(); resolve(result); } }
    function permissionChanged() {
      if (permission?.state === 'denied') { finish({ failure: 'DENIED', retry: false }); return; }
      if (permission?.state === 'prompt' || timer !== undefined) return;
      acquisition.deadline ??= performance.now() + POSITION_BUDGET_MS;
      const remaining = acquisition.deadline - performance.now();
      if (remaining <= 0) finish({ failure: 'TIMEOUT', retry: false });
      else timer = setTimeout(() => finish({ failure: 'TIMEOUT', retry: false }), remaining);
    }

    // The native timeout excludes permission. Match that when the browser exposes permission state.
    signal.addEventListener('abort', abort, { once: true });
    permission?.addEventListener('change', permissionChanged);
    permissionChanged();
    if (settled) return;
    try {
      geolocation.getCurrentPosition((position) => {
        if (!settled) finish(validatePosition(position, currentPolicy()));
      }, (error) => {
        if (error.code === 3) finish({ failure: 'TIMEOUT', retry: permission?.state !== 'prompt' });
        else finish({ failure: error.code === 1 ? 'DENIED' : 'UNAVAILABLE', retry: false });
      }, { ...options, timeout: acquisition.deadline === undefined ? options.timeout
        : Math.max(0, Math.min(options.timeout, Math.floor(acquisition.deadline - performance.now()))) });
    } catch {
      finish({ failure: 'UNAVAILABLE', retry: false });
    }
  });
}

export async function findPickupPosition(geolocation: Geolocation, signal: AbortSignal,
  currentPolicy: () => PickupPositionPolicy, permission?: PermissionStatus): Promise<PositionResult> {
  const acquisition: Acquisition = { permission };
  const first = await getPosition(geolocation, { enableHighAccuracy: false, maximumAge: currentPolicy().maxAge, timeout: 4_500 },
    acquisition, signal, currentPolicy);
  if ('position' in first || !first.retry) return first;
  return getPosition(geolocation, { enableHighAccuracy: true, maximumAge: 0, timeout: 6_500 }, acquisition, signal, currentPolicy);
}
