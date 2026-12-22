import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { sharedLocation, type SharedLocation, type SupportObject } from '@/modules/handoff';
import { ApiError } from '@/shared/api';

type Measurement = Omit<SharedLocation, 'share_id' | 'shared_at'>;
type LocationUpdate = Omit<SharedLocation, 'shared_at'>;
type PostLocation = (id: string, update: LocationUpdate, signal?: AbortSignal) => Promise<SupportObject>;

const INTERVAL_MS = 5_000;
const SAME_POINT_REFRESH_MS = 45_000;
const DEFAULT_PICKUP_ACCURACY_M = 200;
const options: PositionOptions = { maximumAge: 0, timeout: 10_000 };
const waiting = 'Đang chờ vị trí mới từ thiết bị…';
const offline = 'Mất kết nối. Sẽ tiếp tục chia sẻ vị trí khi có mạng.';
const sharing = 'Đang chia sẻ vị trí với nhân viên phụ trách.';
const lastPoint = 'Nhân viên có thể xem vị trí đã gửi gần nhất cho đến khi ca hỗ trợ kết thúc.';
const unavailable = 'Thiết bị không hỗ trợ định vị. Bác có thể đọc địa chỉ cho nhân viên.';
const denied = 'Chưa được cấp quyền vị trí. Bác có thể đọc địa chỉ cho nhân viên.';

function isFresh(timestamp: number) {
  const now = Date.now();
  return Number.isSafeInteger(timestamp) && timestamp > 0 && timestamp >= now - 120_000 && timestamp <= now + 10_000;
}

export function locationMeasurement(position: GeolocationPosition): Measurement | null {
  if (!position.coords || !Number.isFinite(position.timestamp)) return null;
  const { latitude: lat, longitude: lng, accuracy: accuracy_m } = position.coords;
  const measured_at_ms = Math.round(position.timestamp);
  if (!Number.isFinite(lat) || Math.abs(lat) > 90 || !Number.isFinite(lng) || Math.abs(lng) > 180 ||
      !Number.isFinite(accuracy_m) || accuracy_m < 0 || accuracy_m > 100_000 || !isFresh(measured_at_ms)) return null;
  return { lat, lng, accuracy_m, measured_at_ms };
}

function samePoint(a: Measurement, b: Measurement) {
  return a.lat === b.lat && a.lng === b.lng;
}

function needsUpdate(previous: Measurement, next: Measurement) {
  const elapsed = next.measured_at_ms - previous.measured_at_ms;
  const improvement = previous.accuracy_m - next.accuracy_m;
  return !samePoint(previous, next) || elapsed >= SAME_POINT_REFRESH_MS ||
    (previous.accuracy_m > DEFAULT_PICKUP_ACCURACY_M && next.accuracy_m <= DEFAULT_PICKUP_ACCURACY_M) ||
    improvement >= Math.max(10, previous.accuracy_m * 0.25);
}

function canKeep(previous: Measurement, next: Measurement) {
  return isFresh(previous.measured_at_ms) && samePoint(previous, next) && next.accuracy_m >= previous.accuracy_m &&
    next.measured_at_ms - previous.measured_at_ms < SAME_POINT_REFRESH_MS;
}

export function useLiveSupportLocation(id: string | null, post: PostLocation | undefined, onSent: (location: SharedLocation) => void) {
  const scope = useMemo(() => ({ id, post }), [id, post]);
  const session = useRef<{ release: () => void; refresh: () => void } | null>(null);
  const [status, setStatus] = useState<{ scope: typeof scope; running: boolean; message: string }>();
  const current = status?.scope === scope ? status : undefined;
  useLayoutEffect(() => () => session.current?.release(), [scope]);

  function stop() {
    if (!session.current) return;
    session.current.release();
    setStatus({ scope, running: false, message: `Đã dừng chia sẻ trực tiếp. ${lastPoint}` });
  }

  function start(previousMeasurement = 0) {
    if (!id || !post || session.current) return;
    const geolocation = navigator.geolocation;
    if (!geolocation?.watchPosition) {
      setStatus({ scope, running: false, message: unavailable });
      return;
    }
    const owner = id;
    const send = post;
    const controller = new AbortController();
    let watchId: number | undefined;
    let timer: number | undefined;
    let sending = false;
    let locating = false;
    let newest = previousMeasurement;
    let nextSendAt = 0;
    let failures = 0;
    let lastSent: SharedLocation | null = null;
    const queue: { next: { update: LocationUpdate; forced: boolean } | null } = { next: null };
    const active = () => !controller.signal.aborted;
    const report = (message: string) => setStatus((old) =>
      old?.scope === scope && old.running && old.message === message ? old : { scope, running: true, message });

    function release() {
      session.current = null;
      controller.abort();
      if (watchId !== undefined) geolocation.clearWatch(watchId);
      window.clearTimeout(timer);
      window.removeEventListener('online', onConnectivity);
      window.removeEventListener('offline', onConnectivity);
      window.removeEventListener('pagehide', stop);
      queue.next = null;
    }

    function stopWithError(message: string) {
      release();
      setStatus({ scope, running: false, message });
    }

    function schedule() {
      window.clearTimeout(timer);
      if (!active() || sending || !queue.next || !navigator.onLine) return;
      const delay = nextSendAt - performance.now();
      if (delay > 0) timer = window.setTimeout(schedule, delay);
      else void flush();
    }

    function takeNext() {
      const candidate = queue.next;
      queue.next = null;
      return candidate;
    }

    async function flush() {
      const candidate = takeNext();
      if (!candidate) return;
      const { update, forced } = candidate;
      if (!isFresh(update.measured_at_ms)) {
        report(waiting);
        return;
      }
      if (!forced && !failures && lastSent && !needsUpdate(lastSent, update)) {
        report(sharing);
        return;
      }
      sending = true;
      nextSendAt = performance.now() + INTERVAL_MS;
      try {
        const receipt = sharedLocation(await send(owner, update, controller.signal));
        if (!active()) return;
        if (!receipt || receipt.share_id !== update.share_id) throw new Error('Location receipt mismatch');
        failures = 0;
        lastSent = receipt;
        onSent(receipt);
        report(navigator.onLine ? sharing : offline);
      } catch (error) {
        if (!active()) return;
        const apiError = error instanceof ApiError ? error : undefined;
        const status = apiError?.status;
        if (apiError?.code === 'STALE_CONTEXT' || apiError?.code === 'INVALID_LOCATION') {
          failures = 0;
          lastSent = null;
          report(waiting);
        } else if (!status || status === 408 || status === 429 || status >= 500) {
          // Retrying the same fix reuses its receipt ID. A newer point can take its place.
          const queued = queue.next;
          if (isFresh(update.measured_at_ms) && (!queued || (!queued.forced && canKeep(update, queued.update)))) {
            queue.next = candidate;
          }
          failures = Math.min(failures + 1, 4);
          const backoff = Math.min(30_000, INTERVAL_MS * 2 ** (failures - 1));
          const retryAfter = Math.min((apiError?.retryAfterSeconds ?? 0) * 1000, 60_000);
          nextSendAt = performance.now() + Math.max(backoff, retryAfter);
          report(navigator.onLine ? (queue.next ? 'Chưa gửi được vị trí. Đang thử lại…' : waiting) : offline);
        } else {
          stopWithError(`Đã dừng chia sẻ trực tiếp vì không gửi được vị trí. ${lastPoint}`);
        }
      } finally {
        sending = false;
        schedule();
      }
    }

    function onConnectivity() {
      if (!active()) return;
      report(navigator.onLine ? (lastSent ? sharing : waiting) : offline);
      schedule();
    }

    function accept(position: GeolocationPosition, forced = false) {
      if (!active()) return;
      const measurement = locationMeasurement(position);
      if (!measurement) {
        if (forced) report(waiting);
        return;
      }
      const queued = queue.next;
      if (measurement.measured_at_ms <= newest) {
        if (forced) {
          if (queued) queued.forced = true;
          report(navigator.onLine ? (lastSent ? sharing : waiting) : offline);
          schedule();
        }
        return;
      }
      newest = measurement.measured_at_ms;
      if (!forced && queued && canKeep(queued.update, measurement)) return;
      queue.next = { update: { ...measurement, share_id: crypto.randomUUID() }, forced: forced || !!queued?.forced };
      if (forced) report(navigator.onLine ? 'Đang gửi vị trí mới…' : offline);
      schedule();
    }

    function onPositionError(error: GeolocationPositionError) {
      if (!active()) return;
      if (error.code === 1) stopWithError(`${denied} ${lastPoint}`);
      else report(navigator.onLine ? waiting : offline);
    }

    function refresh() {
      if (locating || !active()) return;
      if (!geolocation.getCurrentPosition) {
        report(unavailable);
        return;
      }
      locating = true;
      report(navigator.onLine ? 'Đang lấy vị trí…' : offline);
      try {
        geolocation.getCurrentPosition((position) => {
          locating = false;
          accept(position, true);
        }, (error) => {
          locating = false;
          onPositionError(error);
        }, options);
      } catch {
        locating = false;
        report(waiting);
      }
    }

    session.current = { release, refresh };
    window.addEventListener('online', onConnectivity);
    window.addEventListener('offline', onConnectivity);
    window.addEventListener('pagehide', stop);
    report(navigator.onLine ? waiting : offline);
    try {
      watchId = geolocation.watchPosition(accept, onPositionError, options);
      if (!active()) geolocation.clearWatch(watchId);
    } catch {
      stopWithError(unavailable);
    }
  }

  return { running: current?.running ?? false, message: current?.message ?? '', start, stop, refresh: () => session.current?.refresh() };
}
