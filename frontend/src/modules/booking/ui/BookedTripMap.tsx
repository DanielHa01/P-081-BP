import { useEffect, useState } from 'react';
import { env } from '@/shared/config/env';
import type { PickupApproach, RideGateway, RideObject } from '../api/ride.gateway';
import { useBookedRouteMemory } from '../api/RideProvider';
import type { MapRoute, ServiceOption } from '../model/service-option';
import { bookingAddress } from './BookingSnapshot';
import { PlannerMap, type PlannerPoint } from './PlannerMap';
import type { Point } from './vietmap-gl';

export function bookedStop(value: unknown): PlannerPoint {
  const coords = (value as { location?: { lat?: unknown; lng?: unknown } } | null)?.location;
  return { label: bookingAddress(value), location: typeof coords?.lat === 'number' && typeof coords.lng === 'number' &&
    Math.abs(coords.lat) <= 90 && Math.abs(coords.lng) <= 180 ? { lat: coords.lat, lng: coords.lng } : null };
}

function itinerary(quote: RideObject | null | undefined, quoteId: unknown, callId: unknown, optionId: unknown): MapRoute | undefined {
  if (!quote || typeof quoteId !== 'string' || typeof callId !== 'string' || typeof optionId !== 'string' ||
      quote.quote_id !== quoteId || quote.call_session_id !== callId || !Array.isArray(quote.options)) return;
  const route = (quote.options as ServiceOption[]).find(option => option?.option_id === optionId)?.map_route;
  if (!route || !(Date.parse(route.expires_at) > Date.now()) || route.geometry?.type !== 'LineString') return;
  const points = route.geometry.coordinates;
  if (Array.isArray(points) && points.length >= 2 && points.every(pair =>
    Array.isArray(pair) && pair.length === 2 && Number.isFinite(pair[0]) && Number.isFinite(pair[1]) &&
    Math.abs(pair[0]) <= 180 && Math.abs(pair[1]) <= 90)) return route;
}

export function BookedTripMap({ booking, gateway, quote, demo, dark, focusStop, showPickupApproach = false }: {
  booking: RideObject; gateway: Pick<RideGateway, 'getBookedRoute' | 'getPickupApproach'>;
  quote?: RideObject | null; demo: boolean; dark: boolean; focusStop?: { point: Point }; showPickupApproach?: boolean;
}) {
  const { booking_id: bookingId, quote_id: quoteId, call_session_id: callId, selected_option_id: optionId } = booking;
  const pickup = bookedStop(booking.pickup), dropoff = bookedStop(booking.dropoff);
  const routeKey = JSON.stringify([bookingId, quoteId, callId, optionId]);
  const memory = useBookedRouteMemory();
  const [projection, setProjection] = useState<{ key: string; route: MapRoute }>();
  const [failedKey, setFailedKey] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const [now, setNow] = useState(Date.now);
  const canShowRoute = !demo && !!env.vietmapTileKey && !!pickup.location && !!dropoff.location;
  const retained = canShowRoute ? itinerary(quote, quoteId, callId, optionId) ?? memory?.read(routeKey) : undefined;
  const current = retained ?? (canShowRoute && projection?.key === routeKey ? projection.route : undefined);
  const expiresAt = current ? Date.parse(current.expires_at) : 0;
  const route = expiresAt > now ? current : undefined;
  const needsRoute = canShowRoute && !route;
  const canShowApproach = showPickupApproach && booking.status === 'CONFIRMED' && typeof bookingId === 'string' &&
    !demo && !!env.vietmapTileKey && !!pickup.location && !!gateway.getPickupApproach;
  const [approach, setApproach] = useState<{ key: string; result?: PickupApproach; failed?: boolean; loading?: boolean }>();
  const [approachAttempt, setApproachAttempt] = useState(0);
  const approachState = canShowApproach && approach?.key === routeKey ? approach : undefined;
  const approachResult = approachState?.result;
  const approachVehicle = approachResult?.vehicle_location ?? null;
  const approachExpiry = Date.parse(approachResult?.map_route?.expires_at ?? '');
  const approachRoute = approachExpiry > now && approachResult?.status === 'READY' ? approachResult.map_route ?? undefined : undefined;
  const approachRetry = !approachState?.loading && (approachState?.failed || approachResult?.status === 'ROUTE_UNAVAILABLE' ||
    (approachResult?.status === 'READY' && !approachRoute));
  useEffect(() => {
    if (!canShowApproach || typeof bookingId !== 'string' || !gateway.getPickupApproach) return;
    const controller = new AbortController();
    void gateway.getPickupApproach(bookingId, controller.signal).then(result => {
      if (!controller.signal.aborted && result.booking_id === bookingId) setApproach({ key: routeKey, result });
    }).catch(() => {
      if (!controller.signal.aborted) setApproach(previous => ({ key: routeKey, failed: true,
        result: previous?.key === routeKey ? previous.result : undefined }));
    });
    return () => controller.abort();
  }, [canShowApproach, bookingId, gateway, routeKey, approachAttempt]);
  useEffect(() => {
    if (!approachRoute) return;
    const timeout = window.setTimeout(() => setNow(Date.now()), Math.min(2147483647, approachExpiry - Date.now() + 1));
    return () => window.clearTimeout(timeout);
  }, [approachExpiry, approachRoute, now]);
  useEffect(() => {
    if (!needsRoute || typeof bookingId !== 'string' || !gateway.getBookedRoute) return;
    const controller = new AbortController();
    setFailedKey(undefined);
    void gateway.getBookedRoute(bookingId, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      if (!(Date.parse(result.expires_at) > Date.now())) throw new Error('Expired route');
      setProjection({ key: routeKey, route: result });
    }).catch(() => {
      if (!controller.signal.aborted) setFailedKey(routeKey);
    });
    return () => controller.abort();
  }, [needsRoute, gateway, bookingId, routeKey, attempt]);
  useEffect(() => {
    if (!route) return;
    if (typeof bookingId === 'string') memory?.remember(routeKey, route);
    const timeout = window.setTimeout(() => setNow(Date.now()), Math.min(2147483647, expiresAt - Date.now() + 1));
    return () => window.clearTimeout(timeout);
  }, [bookingId, expiresAt, memory, route, routeKey, now]);

  if (!pickup.location && !dropoff.location) return <p className="trip-map-empty">Chưa có bản đồ cho chuyến này.</p>;
  return <div className="booked-trip-map"><PlannerMap demo={demo} dark={dark} pickup={pickup} dropoff={dropoff} bookedTrip mapRoute={route}
    motorbike={booking.vehicle_category === 'MOTORBIKE' || !!route?.profile.includes('motorcycle')}
    focusStop={focusStop} centered missingMapNotice="Bản đồ VietMap chưa sẵn sàng"
    pickupApproach={approachVehicle ? { vehicle: approachVehicle, route: approachRoute } : undefined} />
    <div className="booked-map-overlays" data-pickup-approach-status={canShowApproach ? approachResult?.status : undefined}>
      {canShowApproach && (route || approachRoute) && <ul className="booked-map-legend" aria-label="Chú giải tuyến đường">
        {route && <li><span className="booked-map-journey" data-motorbike={booking.vehicle_category === 'MOTORBIKE' || route.profile.includes('motorcycle')} /> Hành trình</li>}
        {approachRoute && <li><span className="booked-map-approach" /> Đường xe đến đón</li>}
      </ul>}
      {needsRoute && <div className="booked-route-status" role="status">{failedKey === routeKey
        ? <>Chưa tải được lộ trình chuyến đi. <button type="button" className="button button-secondary" onClick={() => setAttempt(value => value + 1)}>Thử lại</button></>
        : 'Đang tải lộ trình chuyến đi…'}</div>}
      {canShowApproach && (!approachRoute || approachRetry) && <div className="booked-route-status" role="status">
        {approachRetry ? <>Chưa tải được đường xe đến đón. <button type="button" className="button button-secondary" aria-label="Thử lại đường xe đến đón"
          onClick={() => { setApproach(previous => ({ key: routeKey, result: previous?.result, loading: true })); setApproachAttempt(value => value + 1); }}>Thử lại</button></>
          : approachResult?.status === 'AT_PICKUP' ? 'Xe ở ngay điểm đón.'
          : approachResult?.status === 'LOCATION_UNAVAILABLE' ? 'Chưa có thông tin vị trí xe.'
          : approachResult?.status === 'BOOKING_INACTIVE' ? 'Vị trí xe không còn hiển thị cho chuyến này.'
          : 'Đang tải đường xe đến đón…'}
      </div>}
    </div>
  </div>;
}
