import { useEffect, useMemo, useRef, useState, type RefObject } from 'react';
import type { GeoJSONSource, LngLatLike, Map as VietMap, Marker } from '@vietmap/vietmap-gl-js/dist/vietmap-gl.js';
import { env } from '@/shared/config/env';
import { useMapStage, visibleMapPane } from './map-stage';
import car from './oto.png';
import bike from './bike.png';

export type VietMapGL = typeof import('@vietmap/vietmap-gl-js/dist/vietmap-gl.js');
export type Point = { lat: number; lng: number };
export type MapPin = { position: Point; label: string; kind: 'pickup' | 'dropoff' | 'device' | 'shared' };
export type StopArrivals = Partial<Record<'pickup' | 'dropoff', string>>;

/** Vietnam overview centre used until the customer picks a point. */
export const SERVICE_CENTER: Point = { lat: 16, lng: 106.5 };
const styleUrl = (dark: boolean) => {
  const style = new URL(`https://maps.vietmap.vn/maps/styles/${dark ? 'dm' : 'tm'}/style.json`);
  style.searchParams.set('apikey', env.vietmapTileKey);
  return style.href;
};
const ROUTE = 'gsm08-route';
const ROUTE_CASING = `${ROUTE}-casing`;
const ROUTE_TRAIL = `${ROUTE}-trail`;
const PICKUP_APPROACH = 'gsm08-pickup-approach';
const CASING_OPACITY = 0.62;
const PIN_COLOR = { pickup: '#ffb800', dropoff: '#d84f4f', device: '#2563eb', shared: '#2563eb' } as const;
const PIN_LABEL = { pickup: 'Điểm đón', dropoff: 'Điểm đến', device: 'Vị trí hiện tại', shared: 'Vị trí đã gửi' } as const;
const PIN_BADGE = { pickup: 'Đón', dropoff: 'Đến', device: 'Vị trí hiện tại', shared: 'Vị trí đã gửi' } as const;

let loading: Promise<VietMapGL> | null = null;
const manuallyMoved = new WeakSet<VietMap>();

/** Load the VietMapGL renderer and controls only when a live map is shown. */
export function loadVietMapGL(): Promise<VietMapGL> {
  if (!env.vietmapTileKey) return Promise.reject(new Error('missing token'));
  loading ??= Promise.all([
    import('@vietmap/vietmap-gl-js/dist/vietmap-gl.js'),
    import('@vietmap/vietmap-gl-js/dist/vietmap-gl.css'),
  ])
    .then(([module]) => {
      // The VietMap SDK distributes a CommonJS browser bundle with a bundled worker.
      return "default" in module ? module.default as VietMapGL : module;
    })
    .catch((error: unknown) => { loading = null; throw error; });
  return loading;
}

const lngLat = (point: Point): [number, number] => [point.lng, point.lat];
const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/**
 * One VietMapGL map per mounted container. Reports failure (missing token, WebGL, style or
 * auth error before the first load) through onFail; `retry` changes recreate the map.
 */
export function useVietMapGL(container: RefObject<HTMLDivElement | null>, onFail: () => void, retry = 0, dark = false, controlPosition: 'top-right' | 'bottom-right' = 'bottom-right', interactive = true, initialCenter = SERVICE_CENTER) {
  useMapStage(container);
  const options = useMemo(() => ({ container, retry, dark, controlPosition, interactive, initialCenter }), [container, retry, dark, controlPosition, interactive, initialCenter]);
  const [state, setState] = useState<{ gl: VietMapGL; map: VietMap; options: typeof options } | null>(null);
  const failRef = useRef(onFail);
  useEffect(() => { failRef.current = onFail; }, [onFail]);
  useEffect(() => {
    const { container, dark, controlPosition, interactive, initialCenter } = options;
    let active = true;
    let map: VietMap | null = null;
    let failed = false;
    const fail = () => {
      if (!active || failed) return;
      failed = true;
      setState(null);
      failRef.current();
    };
    const timeout = window.setTimeout(fail, 15000);
    void loadVietMapGL().then((gl) => {
      if (!active || failed || !container.current) return;
      const instance = new gl.Map({
        container: container.current, style: styleUrl(dark), center: lngLat(initialCenter), zoom: 13,
        attributionControl: { compact: false, customAttribution: '© VIETMAP' }, cooperativeGestures: false, interactive,
      });
      resizeMapPane(instance, container.current);
      instance.on('movestart', event => {
        if (event.originalEvent) manuallyMoved.add(instance);
      });
      map = instance;
      instance.on('error', ({ error }) => {
        // A tile may retry while its style loads. Keep errors out of logs.
        const status = 'status' in error ? error.status : undefined;
        if (status === 401 || status === 403 || status === 423 || status === 429 ||
            error.message.startsWith('Worker failed to load')) fail();
      });
      instance.addControl(new gl.NavigationControl({ showCompass: false }), controlPosition);
      const showMap = () => {
        if (!active || failed) return;
        // A style can fire load even if its tiles have failed. Wait for drawn map data.
        if (!instance.queryRenderedFeatures().some(({ source }) => source)) return;
        instance.off('idle', showMap);
        window.clearTimeout(timeout);
        instance.addSource(ROUTE, { type: 'geojson', lineMetrics: true, data: { type: 'FeatureCollection', features: [] } });
        instance.addLayer({ id: ROUTE_CASING, type: 'line', source: ROUTE, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': dark ? '#a5e8ed' : '#052026', 'line-width': 9, 'line-opacity': CASING_OPACITY } });
        instance.addLayer({ id: ROUTE, type: 'line', source: ROUTE, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#00d2d3', 'line-width': 5 } });
        instance.addLayer({ id: ROUTE_TRAIL, type: 'line', source: ROUTE, layout: { 'line-cap': 'round' },
          paint: { 'line-color': '#d3fffc', 'line-width': 4, 'line-opacity': 0 } });
        setState({ gl, map: instance, options });
      };
      instance.on('idle', showMap);
    }).catch(fail);
    return () => { window.clearTimeout(timeout); active = false; setState(null); map?.remove(); };
  }, [options]);
  // Callers must not update an instance that this render schedules for removal.
  return state?.options === options ? state : null;
}

/** Replace the map pins; each marker carries an accessible name. */
export function usePins(state: { gl: VietMapGL; map: VietMap } | null, pins: MapPin[], arrivals?: StopArrivals) {
  const key = JSON.stringify(pins);
  const elements = useRef<Partial<Record<MapPin['kind'], HTMLElement>>>({});
  const lastArrival = useRef<StopArrivals>({});
  const { pickup, dropoff } = arrivals ?? {};
  useEffect(() => {
    if (!state) return;
    const markers: Marker[] = pins.map((pin) => {
      const marker = new state.gl.Marker({ color: PIN_COLOR[pin.kind] }).setLngLat(lngLat(pin.position)).addTo(state.map);
      const element = marker.getElement();
      elements.current[pin.kind] = element;
      element.setAttribute('aria-label', pin.kind === 'device' || pin.kind === 'shared' ? pin.label : `${PIN_LABEL[pin.kind]}: ${pin.label}`);
      element.setAttribute('role', 'img');
      const label = document.createElement('span');
      label.className = `map-point-label ${pin.kind}`;
      label.textContent = PIN_BADGE[pin.kind];
      const ring = document.createElement('span');
      ring.className = `map-point-arrival-ring ${pin.kind}`;
      ring.setAttribute('aria-hidden', 'true');
      element.append(ring, label);
      return marker;
    });
    const offsets = markers.map((marker) => marker.getOffset());
    const locationIndex = pins.findIndex((pin) => pin.kind === 'shared' || pin.kind === 'device');
    const stops = markers.filter((_, index) => index !== locationIndex);
    let nearby: boolean | undefined;
    let locationSide = 0;
    function separateNearbyStops() {
      if (!state || stops.length !== 2) return;
      const first = state.map.project(stops[0].getLngLat());
      const second = state.map.project(stops[1].getLngLat());
      const overlap = Math.abs(first.x - second.x) < 85 && Math.abs(first.y - second.y) < 46;
      if (overlap === nearby) return;
      nearby = overlap;
      stops.forEach((marker, index) => {
        marker.getElement().toggleAttribute('data-nearby', overlap);
        const offset = offsets[markers.indexOf(marker)];
        marker.setOffset([offset.x + (overlap ? (index === 0 ? -14 : 14) : 0), offset.y]);
      });
    }
    function arrangePins() {
      separateNearbyStops();
      if (!state || locationIndex < 0) return;
      const marker = markers[locationIndex];
      const position = state.map.project(marker.getLngLat());
      const adjacent = stops.map((stop) => state.map.project(stop.getLngLat()))
        .find((stop) => Math.abs(position.x - stop.x) < 46 && Math.abs(position.y - stop.y) < 48);
      const side = !adjacent ? 0 : position.x >= adjacent.x ? 1 : -1;
      if (side === locationSide) return;
      locationSide = side;
      const offset = offsets[locationIndex];
      marker.setOffset([offset.x + side * 32, offset.y]);
    }
    arrangePins();
    if (markers.length > 1) state.map.on('move', arrangePins);
    return () => {
      if (markers.length > 1) state.map.off('move', arrangePins);
      markers.forEach((marker) => marker.remove());
      elements.current = {};
    };
  // `key` captures every value that matters; pins is a fresh array each render.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, key]);
  useEffect(() => {
    for (const kind of ['pickup', 'dropoff'] as const) {
      const cue = kind === 'pickup' ? pickup : dropoff;
      const element = elements.current[kind];
      if (!cue) {
        element?.removeAttribute('data-arriving');
        delete lastArrival.current[kind];
      } else if (element && lastArrival.current[kind] !== cue) {
        element.setAttribute('data-arriving', 'true');
        lastArrival.current[kind] = cue;
      }
    }
  }, [state, key, pickup, dropoff]);
}

export function useAssignedVehiclePin(state: { gl: VietMapGL; map: VietMap } | null, vehicle: Point | null, pickup: Point | null, dropoff: Point | null, motorbike: boolean) {
  const key = JSON.stringify([vehicle, pickup, dropoff, motorbike]);
  useEffect(() => {
    if (!state || !vehicle) return;
    const element = document.createElement('div');
    element.className = 'assigned-vehicle-pin';
    element.dataset.vehicleCategory = motorbike ? 'MOTORBIKE' : 'CAR';
    element.setAttribute('role', 'img');
    const labelText = vehicle.lat === pickup?.lat && vehicle.lng === pickup?.lng ? 'Xe tại điểm đón' : 'Xe đang đến';
    element.setAttribute('aria-label', `${labelText} (${motorbike ? 'xe máy' : 'ô tô'})`);
    const icon = document.createElement('img');
    icon.src = motorbike ? bike : car;
    icon.alt = '';
    icon.draggable = false;
    const label = document.createElement('span');
    label.textContent = labelText;
    element.append(icon, label);
    const marker = new state.gl.Marker({ element }).setLngLat(lngLat(vehicle)).addTo(state.map);
    const { map } = state;
    const arrange = () => {
      const position = map.project(lngLat(vehicle));
      const overlap = [pickup, dropoff].some(point => {
        if (!point) return false;
        const adjacent = map.project(lngLat(point));
        return Math.abs(position.x - adjacent.x) < 84 && Math.abs(position.y - adjacent.y) < 56;
      });
      marker.setOffset([0, overlap ? 31 : 0]);
      element.toggleAttribute('data-nearby', overlap);
    };
    arrange();
    map.on('move', arrange);
    return () => { map.off('move', arrange); marker.remove(); };
  // The key captures the coordinates and icon, so equal projections retain the marker.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state, key]);
}

export function setPickupApproachLine(map: VietMap, coordinates: [number, number][] | null, dark: boolean) {
  let source = map.getSource(PICKUP_APPROACH) as GeoJSONSource | undefined;
  if (!source && coordinates) {
    map.addSource(PICKUP_APPROACH, { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
    map.addLayer({ id: PICKUP_APPROACH, type: 'line', source: PICKUP_APPROACH, layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': dark ? '#ffb84c' : '#a94d00', 'line-width': 5, 'line-dasharray': [1.1, 1.25] } });
    source = map.getSource(PICKUP_APPROACH) as GeoJSONSource;
  }
  source?.setData(coordinates ? { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates } }
    : { type: 'FeatureCollection', features: [] });
}

/** Draw (or clear) the GeoJSON route line. */
export function setRouteLine(map: VietMap, coordinates: [number, number][] | null, fade = false, bike = false) {
  const source = map.getSource(ROUTE) as GeoJSONSource | undefined;
  const animate = !!source && fade && !!coordinates && coordinates.length > 1 && !reducedMotion();
  const setOpacity = (duration: number, opacity: number) => {
    for (const layer of [ROUTE_CASING, ROUTE]) {
      map.setPaintProperty(layer, 'line-opacity-transition', { duration, delay: 0 });
      map.setPaintProperty(layer, 'line-opacity', layer === ROUTE_CASING ? opacity * CASING_OPACITY : opacity);
    }
  };
  if (source) {
    map.setPaintProperty(ROUTE, 'line-color-transition', { duration: 0, delay: 0 });
    map.setPaintProperty(ROUTE, 'line-color', bike ? '#9952ee' : '#00bfc4');
    setOpacity(0, animate ? 0 : 1);
  }
  source?.setData(coordinates && coordinates.length > 1
    ? { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates } }
    : { type: 'FeatureCollection', features: [] });
  if (!animate) return;
  // Let the new geometry enter the source before starting the paint transition.
  const show = () => setOpacity(200, 1);
  map.once('render', show);
  return () => { map.off('render', show); };
}

export function playRouteTrail(map: VietMap) {
  if (reducedMotion() || !map.getLayer(ROUTE_TRAIL)) return;
  let frameId = 0;
  let start: number | undefined;
  let active = true;
  const removed = () => { active = false; cancelAnimationFrame(frameId); };
  map.once('remove', removed);
  const clear = () => {
    if (!active) return;
    active = false;
    cancelAnimationFrame(frameId);
    map.off('remove', removed);
    if (map.getLayer(ROUTE_TRAIL)) map.setPaintProperty(ROUTE_TRAIL, 'line-opacity', 0);
  };
  const advance = (time: number) => {
    start ??= time;
    const progress = (time - start) / 600;
    if (!map.getLayer(ROUTE_TRAIL) || progress >= 1) { clear(); return; }
    const head = .001 + progress * .998;
    const tail = Math.max(0, head - .16);
    map.setPaintProperty(ROUTE_TRAIL, 'line-gradient', ['interpolate', ['linear'], ['line-progress'],
      tail, 'rgba(211,255,252,0)', (head + tail) / 2, '#d3fffc', head, 'rgba(211,255,252,0)']);
    map.setPaintProperty(ROUTE_TRAIL, 'line-opacity', 1);
    frameId = requestAnimationFrame(advance);
  };
  frameId = requestAnimationFrame(advance);
  return clear;
}

/** Reserve room above each pin for its stop label. */
export function stopPadding(node: HTMLElement, sides = 48, approach = false, overlayHeight = 0) {
  const pane = visibleMapPane(node);
  const height = pane.clientHeight;
  const width = pane.clientWidth;
  const horizontal = width ? Math.min(sides, Math.floor(width / 4)) : sides;
  return {
    top: height ? Math.min(92 + overlayHeight, Math.floor(height / 2)) : 92 + overlayHeight,
    bottom: height ? Math.min(approach ? 86 : 48, Math.floor(height / (approach ? 3 : 4))) : approach ? 86 : 48,
    left: horizontal,
    right: horizontal,
  };
}

/** Move the projection's center into the exposed pane without changing the user's geographic camera. */
export function resizeMapPane(map: VietMap, node: HTMLElement) {
  map.resize();
  const container = node.closest<HTMLElement>('[data-map-pane]');
  if (!container || typeof map.getPadding !== 'function') return;
  const active = container.hasAttribute('data-map-bleed');
  const outer = node.getBoundingClientRect();
  const pane = container.getBoundingClientRect();
  const padding = {
    left: active ? Math.max(0, pane.left - outer.left) : 0,
    right: active ? Math.max(0, outer.right - pane.right) : 0,
    top: active ? Math.max(0, pane.top - outer.top) : 0,
    bottom: active ? Math.max(0, outer.bottom - pane.bottom) : 0,
  };
  const current = map.getPadding();
  if (Object.entries(padding).some(([edge, value]) => Math.abs(value - current[edge as keyof typeof padding]) >= 0.5)) map.setPadding(padding);
}

/** A sidebar animation only changes the exposed pane. A viewport resize can require a new automatic fit. */
export function observeMapPane(map: VietMap, node: HTMLElement, resize: () => void, refit: () => void, overlays: (Element | null | undefined)[] = [], fitAfterResize = false) {
  if (typeof ResizeObserver === 'undefined') return;
  const pane = node.closest<HTMLElement>('[data-map-pane]');
  let timer: number | undefined;
  const onWindowResize = () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      if (!manuallyMoved.has(map) && !map.dragPan?.isActive()) refit();
    }, 340);
  };
  const observer = new ResizeObserver(entries => {
    resize();
    if (fitAfterResize && entries.some(({ target }) => target === node || target === pane)) onWindowResize();
  });
  for (const target of new Set([node, pane, ...overlays])) if (target) observer.observe(target);
  if (pane) window.addEventListener('resize', onWindowResize);
  return () => {
    observer.disconnect();
    window.clearTimeout(timer);
    window.removeEventListener('resize', onWindowResize);
  };
}

/** Frame the given [lng, lat] points; a single point centres at street zoom. */
export function frame(gl: VietMapGL, map: VietMap, points: LngLatLike[], padding: number | { top: number; bottom: number; left: number; right: number } = 48) {
  const animate = !reducedMotion();
  const offset: [number, number] = typeof padding === 'number' ? [0, 0] : [(padding.left - padding.right) / 2, (padding.top - padding.bottom) / 2];
  if (points.length === 0) { map.easeTo({ center: lngLat(SERVICE_CENTER), zoom: 13, animate, offset }); return; }
  if (points.length === 1) { map.easeTo({ center: points[0], zoom: 15, animate, offset }); return; }
  const bounds = new gl.LngLatBounds(points[0], points[0]);
  points.forEach((point) => bounds.extend(point));
  map.fitBounds(bounds, { padding, maxZoom: 16, animate });
}

export { lngLat };
