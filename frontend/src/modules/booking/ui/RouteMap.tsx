import { useEffect, useRef, useState } from 'react';
import { env } from '@/shared/config/env';
import type { ServiceOption } from '../model/service-option';
import type { RideObject } from '../api/ride.gateway';
import { displayAddress as label } from '@/shared/lib/address-display';
import { frame, lngLat, observeMapPane, resizeMapPane, setRouteLine, stopPadding, useVietMapGL, usePins, type MapPin, type Point } from './vietmap-gl';
import { visibleMapPane } from './map-stage';

function point(value: unknown): Point | null {
  if (!value || typeof value !== 'object' || !('location' in value) || !value.location || typeof value.location !== 'object') return null;
  const location = value.location;
  if (!('lat' in location) || !('lng' in location) || typeof location.lat !== 'number' || typeof location.lng !== 'number' || !Number.isFinite(location.lat) || !Number.isFinite(location.lng)) return null;
  return { lat: location.lat, lng: location.lng };
}

/** Valid [lng, lat] pairs of a REST 1.5.0 GeoJSON LineString, or null. */
function lineCoordinates(option?: ServiceOption): [number, number][] | null {
  const coordinates = option?.map_route?.geometry?.coordinates;
  if (!Array.isArray(coordinates) || coordinates.length < 2) return null;
  const valid = coordinates.every((pair) => Array.isArray(pair) && pair.length === 2 && pair.every(Number.isFinite)
    && Math.abs(pair[0]) <= 180 && Math.abs(pair[1]) <= 90);
  return valid ? coordinates : null;
}

/**
 * Route map after quoting (C4/C5, operator O2): VietMap base map, pickup/dropoff pins and
 * the selected option's route. The route expires with the quote projection; price and
 * the chosen trip stay valid without it.
 */
export function RouteMap({ quote, option, dark = false, controls = 'bottom-right', shared, preserveView = false, fitOnRouteChange = false, focusStop, stageMap }: {
  controls?: 'top-right' | 'bottom-right'; quote: RideObject; option?: ServiceOption; dark?: boolean; shared?: Point | null; preserveView?: boolean;
  fitOnRouteChange?: boolean; focusStop?: { point: Point }; stageMap?: boolean;
}) {
  const element = useRef<HTMLDivElement>(null);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState('');
  const [clock, setClock] = useState(() => Date.now());
  const lastFramedMap = useRef<{ map: unknown; request: number; stops: string; framedPoint: boolean } | null>(null);
  const [frameRequest, setFrameRequest] = useState(0);
  const pickup = point(quote.pickup), dropoff = point(quote.dropoff);
  // Load initial tiles near the trip before waiting for a drawable base map.
  const initialCenter = useRef(pickup ?? dropoff ?? undefined);
  const expiresAt = option?.map_route ? Date.parse(option.map_route.expires_at) : NaN;
  const line = expiresAt > clock && expiresAt > Date.now() ? lineCoordinates(option) : null;
  useEffect(() => {
    if (!Number.isFinite(expiresAt) || expiresAt <= Date.now()) return;
    const timer = window.setTimeout(() => setClock(Date.now()), Math.min(expiresAt - Date.now() + 1, 2147483647));
    return () => window.clearTimeout(timer);
  }, [expiresAt, clock]);
  const map = useVietMapGL(element, () => setError('Bản đồ chưa sẵn sàng.'), attempt, dark, controls, true, initialCenter.current);
  const pins: MapPin[] = [
    ...(pickup ? [{ position: pickup, label: label(quote.pickup, 'Điểm đón'), kind: 'pickup' as const }] : []),
    ...(dropoff ? [{ position: dropoff, label: label(quote.dropoff, 'Điểm đến'), kind: 'dropoff' as const }] : []),
    ...(shared ? [{ position: shared, label: 'Vị trí khách đã chia sẻ', kind: 'shared' as const }] : []),
  ];
  usePins(map, pins);
  const lineKey = line ? JSON.stringify(line) : '';
  const stopKey = JSON.stringify([pickup, dropoff]);
  useEffect(() => {
    const node = element.current;
    if (!map || !node) return;
    const stops = [pickup, dropoff, shared].filter((p): p is Point => !!p).map(lngLat);
    const shouldFrame = lastFramedMap.current?.map !== map || lastFramedMap.current.request !== frameRequest ||
      (fitOnRouteChange && (lastFramedMap.current.stops !== stopKey || (!lastFramedMap.current.framedPoint && stops.length > 0)));
    const fit = () => {
      resizeMapPane(map.map, node);
      // Leave room for the wider shared-location label and its collision offset near an edge.
      const padding = shared ? Math.min(94, Math.max(48, (visibleMapPane(node).clientWidth - 120) / 2)) : 48;
      frame(map.gl, map.map, line ? [...line, ...stops] : stops, stopPadding(node, padding));
    };
    setRouteLine(map.map, line, false, option?.vehicle_category === 'MOTORBIKE');
    if (!preserveView || shouldFrame) fit();
    if (preserveView && shouldFrame) {
      lastFramedMap.current = { map, request: frameRequest, stops: stopKey,
        framedPoint: stops.length > 0 || (lastFramedMap.current?.map === map && lastFramedMap.current.framedPoint) };
    }
    return observeMapPane(map.map, node, () => resizeMapPane(map.map, node), fit);
  // lineKey and primitive coordinates stand in for the arrays rebuilt on each render.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, lineKey, option?.vehicle_category, stopKey, shared?.lat, shared?.lng, preserveView, frameRequest, fitOnRouteChange]);
  useEffect(() => {
    if (map && focusStop) frame(map.gl, map.map, [lngLat(focusStop.point)]);
  }, [map, focusStop]);
  // data-route names the drawn vehicle profile (e.g. vietmap/motorcycle) for tests and support.
  return <section aria-label="Bản đồ hành trình" data-map-pane={stageMap || undefined} data-map-unavailable={error ? 'true' : undefined} data-rendered-route={map && line && !error ? option?.map_route?.profile : undefined} data-route={line ? option?.map_route?.profile : undefined}>
    {error && <div role="status"><p>{error}</p>{env.vietmapTileKey && <button className="button button-secondary" onClick={() => { setError(''); setAttempt((value) => value + 1); }}>Thử lại bản đồ</button>}</div>}
    <div ref={element} className="route-map" role="region" aria-label="Bản đồ VietMap" hidden={!!error} />
    {preserveView && map && <button className="button button-secondary" type="button" onClick={() => setFrameRequest((value) => value + 1)}>Về hành trình</button>}
    {option && !line && <p role="status">Tuyến bản đồ chưa sẵn sàng; giá và hành trình đã chọn vẫn được giữ.</p>}
    {option?.map_route?.warnings.map((warning) => <p key={warning}>{warning}</p>)}
  </section>;
}
