import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { env } from '@/shared/config/env';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { frame, lngLat, observeMapPane, playRouteTrail, resizeMapPane, setPickupApproachLine, setRouteLine, stopPadding, useAssignedVehiclePin, usePins, useVietMapGL, type MapPin, type Point, type StopArrivals } from './vietmap-gl';
import { useMapStage, visibleMapPane } from './map-stage';
import type { RoutePreview } from '../api/ride.gateway';
import type { MapRoute } from '../model/service-option';
import './booked-trip-map.css';

export type PlannerPoint = { label: string; location: Point | null };
type PickupApproachMap = { vehicle: Point; route?: MapRoute };

/**
 * C3 base map. VietMap supplies the live base layer and shows Vietnam as soon as the planner
 * opens, before any address is chosen. The Figma "HanoiMap" artwork stays as the honest
 * fallback for demo mode, a missing token or a failed load.
 */
export function PlannerMap({ demo, pickup, dropoff, deviceLocation, decorative = false, preview, dark = false, topControls = false, arrivals, noticeTarget, centered = false, missingMapNotice, focusStop, reserveTrail, bookedTrip = false, mapRoute, motorbike = false, pickupApproach }: {
  demo: boolean; pickup: PlannerPoint | null; dropoff: PlannerPoint | null; decorative?: boolean; preview?: RoutePreview | null; dark?: boolean;
  deviceLocation?: Point | null; topControls?: boolean; arrivals?: StopArrivals; noticeTarget?: HTMLElement | null; centered?: boolean; missingMapNotice?: string;
  focusStop?: { point: Point }; reserveTrail?: (key: string) => boolean; bookedTrip?: boolean; mapRoute?: MapRoute; motorbike?: boolean; pickupApproach?: PickupApproachMap;
}) {
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  if (!demo && env.vietmapTileKey && !failed) return <LivePlannerMap pickup={pickup} dropoff={dropoff} preview={preview} dark={dark}
    deviceLocation={deviceLocation} mapRoute={mapRoute} bookedTrip={bookedTrip} pickupApproach={pickupApproach}
    bike={motorbike || preview?.vehicle_category === 'MOTORBIKE'}
    topControls={topControls} centered={centered} decorative={decorative} arrivals={arrivals} attempt={attempt} focusStop={focusStop} reserveTrail={reserveTrail} onFail={() => setFailed(true)} />;
  return <PlannerIllustration noticeTarget={noticeTarget} pickup={pickup?.location ? pickup.label : ''} dropoff={dropoff?.location ? dropoff.label : ''}
    notice={decorative ? null : demo ? 'Bản đồ minh họa' : !env.vietmapTileKey ? missingMapNotice ?? 'Bản đồ VietMap chưa được cấu hình. Bạn vẫn có thể nhập địa chỉ hoặc gặp nhân viên.' : 'Chưa tải được bản đồ VietMap'}
    onRetry={!demo && !decorative && !!env.vietmapTileKey ? () => { setFailed(false); setAttempt((value) => value + 1); } : undefined} />;
}

function LivePlannerMap({ pickup, dropoff, deviceLocation, preview, dark, topControls, arrivals, attempt, onFail, centered, decorative, focusStop, reserveTrail, mapRoute, bookedTrip, bike, pickupApproach }: {
  pickup: PlannerPoint | null; dropoff: PlannerPoint | null; preview?: RoutePreview | null; dark: boolean;
  deviceLocation?: Point | null; topControls: boolean; centered: boolean; decorative: boolean; arrivals?: StopArrivals; attempt: number; onFail: () => void;
  focusStop?: { point: Point }; reserveTrail?: (key: string) => boolean; mapRoute?: MapRoute; bookedTrip: boolean; bike: boolean; pickupApproach?: PickupApproachMap;
}) {
  const element = useRef<HTMLDivElement>(null);
  const map = useVietMapGL(element, onFail, attempt, dark, topControls ? 'top-right' : 'bottom-right', !decorative);
  const a = pickup?.location, b = dropoff?.location;
  const pins: MapPin[] = [
    ...(a ? [{ position: a, label: pickup?.label ?? '', kind: 'pickup' as const }] : []),
    ...(b ? [{ position: b, label: dropoff?.label ?? '', kind: 'dropoff' as const }] : []),
    ...(deviceLocation ? [{ position: deviceLocation, label: 'Vị trí hiện tại', kind: 'device' as const }] : []),
  ];
  usePins(map, pins, arrivals);
  const vehicle = pickupApproach?.vehicle ?? null;
  const approachLine = pickupApproach?.route?.geometry.coordinates;
  const approachKey = approachLine ? JSON.stringify(approachLine) : '';
  useAssignedVehiclePin(map, vehicle, a ?? null, b ?? null, bike);
  useEffect(() => {
    if (map) setPickupApproachLine(map.map, approachLine ?? null, dark);
  // Equal geometry does not need another source update.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, approachKey, dark]);
  const route = mapRoute ?? preview?.map_route;
  const routeKey = route ? JSON.stringify([preview?.call_session_id, route.profile, route.geometry.coordinates]) : '';
  useEffect(() => {
    if (!map) return;
    setRouteLine(map.map, route?.geometry.coordinates ?? null, false, bike);
    if (!routeKey || !reserveTrail?.(routeKey)) return;
    return playRouteTrail(map.map);
  // Refreshing an identical geometry must not interrupt or replay its trail.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, routeKey, bike, reserveTrail, a?.lat, a?.lng, b?.lat, b?.lng]);
  const cameraGeometry = bookedTrip ? '' : routeKey;
  useEffect(() => {
    const node = element.current;
    if (!map || !node) return;
    const parent = node.closest('.route-stage, .planner-map-panel');
    const top = parent?.querySelector('.route-stage-top, .planner-map-header');
    const bottom = parent?.querySelector('.route-stage-bottom, .planner-map-legend');
    const approachOverlay = node.closest('.booked-trip-map')?.querySelector('.booked-map-overlays');
    const resize = () => {
      resizeMapPane(map.map, node);
      const topHeight = top?.getBoundingClientRect().height ?? 0;
      if (topControls) node.style.setProperty('--map-controls-top', `${topHeight + 38}px`);
      return topHeight;
    };
    const fit = () => {
      const topHeight = resize();
      const topPadding = topHeight + 92;
      const bottomPadding = (bottom?.getBoundingClientRect().height ?? 0) + 38;
      const scale = Math.min(1, Math.max(0, visibleMapPane(node).clientHeight - 64) / (topPadding + bottomPadding));
      const stops = (vehicle ? [vehicle, a] : [a ?? deviceLocation, b]).filter((p): p is Point => !!p).map(lngLat);
      const geometry = vehicle ? approachLine : route?.geometry.coordinates;
      if (map.map.dragPan?.isActive()) return;
      frame(map.gl, map.map, [...(geometry ?? []), ...stops],
        centered ? decorative ? 0 : stopPadding(node, vehicle ? 86 : 48, !!vehicle, approachOverlay?.getBoundingClientRect().height) : { top: topPadding * scale, bottom: bottomPadding * scale, left: 46, right: 58 });
    };
    fit();
    return observeMapPane(map.map, node, resize, fit, [top, bottom, approachOverlay], !!vehicle);
  // Equal coordinates should preserve the customer's pan and zoom.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, a?.lat, a?.lng, b?.lat, b?.lng, deviceLocation?.lat, deviceLocation?.lng, vehicle?.lat, vehicle?.lng, cameraGeometry, approachKey, topControls, centered, decorative]);
  useEffect(() => {
    if (map && focusStop) frame(map.gl, map.map, [lngLat(focusStop.point)]);
  }, [map, focusStop]);
  return <div className="planner-map-shell" data-trip-connection={map && mapRoute ? 'route' : undefined}>
    <div className="planner-live-map" ref={element} role="region" aria-label="Bản đồ VietMap" data-route={map && route ? route.profile : undefined}
      data-pickup-approach={map && approachLine ? pickupApproach?.route?.profile : undefined} />
    {!map && (decorative ? <div className="planner-loading-illustration" aria-hidden="true"><PlannerIllustration pickup="" dropoff="" notice={null} loading /></div>
      : <p className="map-loading" role="status">Đang tải bản đồ…</p>)}
  </div>;
}

function PlannerIllustration({ pickup, dropoff, notice, onRetry, noticeTarget, loading = false }: { noticeTarget?: HTMLElement | null; pickup: string; dropoff: string; notice: string | null; onRetry?: () => void; loading?: boolean }) {
  const illustration = useRef<HTMLDivElement>(null);
  useMapStage(illustration, !loading);
  useEffect(() => {
    const node = illustration.current;
    const stage = node?.closest('.route-stage');
    const top = stage?.querySelector('.route-stage-top');
    const bottom = stage?.querySelector('.route-stage-bottom');
    if (!node || !top || !bottom) return;
    const place = () => {
      const origin = node.getBoundingClientRect().top;
      const start = top.getBoundingClientRect().bottom - origin + 12;
      const end = bottom.getBoundingClientRect().top - origin - 14;
      for (const [selector, fraction] of [['.hanoi-station-pin', 0.25], ['.thong-nhat-pin', 0.75]] as const) {
        const pin = node.querySelector<HTMLElement>(selector);
        if (pin) pin.style.top = `${start + (end - start - pin.offsetHeight) * fraction}px`;
      }
    };
    place();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(place);
    for (const element of [node, top, bottom]) observer.observe(element);
    return () => observer.disconnect();
  }, [pickup, dropoff]);
  const status = notice && <div className="planner-map-notice" role="status"><p>{notice}</p>{onRetry && <button type="button" onClick={onRetry}>Thử lại bản đồ</button>}</div>;
  return <div ref={illustration} className={`hanoi-map ${dropoff ? 'has-dropoff' : ''}`} role="group" aria-label="Bản đồ minh họa khu vực trung tâm Hà Nội">
    <svg className="hanoi-map-roads" viewBox="0 0 1000 820" preserveAspectRatio="none" aria-hidden="true">
      <path className="map-water" d="M800-30c-34 164-41 270 8 385s42 230-29 485h243V-30Z" />
      <path className="hanoi-major-road" d="M-50 173c156 29 265 3 373 60s231 75 374 17 226-54 356-16" />
      <path className="hanoi-major-road" d="M133-30c18 151 45 256 103 356s64 205 15 317-54 155-58 211" />
      <path className="hanoi-major-road" d="M507-30c-65 130-65 243-7 335s103 171 80 304-17 175-3 241" />
      <path className="hanoi-road" d="M-20 80c147 31 215 9 322-22s217-10 294 47 152 73 249 46M-20 356c121-35 230-48 333-9s197 21 296-33 185-57 275-16M-20 544c131 18 230-26 318-60s182-22 262 32 171 68 271 40M-20 729c150-67 277-54 386-3s225 47 346-13 208-48 319-5" />
      <path className="hanoi-road" d="M40-20c39 119 35 220-3 310s-19 190 54 268 73 178 40 292M346-20c-31 110-10 218 41 303s47 184-7 287-55 190-7 280M680-20c-39 104-32 201 15 291s60 192 17 307-34 192-4 272M907-20c-37 113-39 211-3 293s42 191 3 282-43 191-12 295" />
      <path className="hanoi-small-road" d="M69 259c89 17 155-7 221-43M277 131c45 73 79 126 146 150M295 393c81 23 136 3 204-35M152 622c71-28 142-41 213-7M491 686c76-30 141-27 208 5M585 190c68 30 125 28 192 4M682 413c78-25 139-14 207 23" />
    </svg>
    <span className="map-label label-hoankiem" aria-hidden="true">HOÀN KIẾM</span>
    <span className="map-label label-dongda" aria-hidden="true">ĐỐNG ĐA</span>
    <span className="map-label label-haibatrung" aria-hidden="true">HAI BÀ TRƯNG</span>
    {pickup && <div className="hanoi-station-pin"><span><DesktopIcon name="pin" size={23} /></span><div><small>ĐIỂM ĐÓN</small><strong>{pickup}</strong></div></div>}
    {dropoff && <div className="thong-nhat-pin"><span><DesktopIcon name="pin" size={23} /></span><div><small>ĐIỂM ĐẾN</small><strong>{dropoff}</strong></div></div>}
    {noticeTarget ? createPortal(status, noticeTarget) : status}
  </div>;
}
