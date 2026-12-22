import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RouteMap } from './RouteMap';
import { PlannerMap } from './PlannerMap';
import { BookedTripMap } from './BookedTripMap';
import type { PickupApproach, RoutePreview } from '../api/ride.gateway';
import { RideProvider } from '../api/RideProvider';
import { ServiceOptionCard } from './ServiceOptionCard';
import type { ServiceOption } from '../model/service-option';
import type { Map as VietMap } from '@vietmap/vietmap-gl-js/dist/vietmap-gl.js';
import { frame, playRouteTrail, resizeMapPane, setRouteLine, type VietMapGL } from './vietmap-gl';

const config = vi.hoisted(() => ({ vietmapTileKey: '' }));
vi.mock('@/shared/config/env', () => ({ env: config }));

/** Synthetic VietMapGL GL module: jsdom has no WebGL. Records maps, pins, route data and framing. */
const gl = vi.hoisted(() => {
  const record = { maps: 0, removed: 0, fail: false, pins: [] as { lngLat: [number, number]; label: string | null; offset: number; offsetY: number; removed: boolean }[],
    lines: [] as unknown[], approachLines: [] as unknown[], fits: 0, bounds: [] as [number, number][][], center: null as unknown };
  type Handler = (event: { error: { status?: number } }) => void;
  class FakeMap {
    handlers: Record<string, Handler[]> = {};
    sources: Record<string, { setData(data: unknown): void }> = {};
    removed = false;
    constructor() {
      record.maps += 1;
      const fail = record.fail;
      setTimeout(() => this.emit(fail ? 'error' : 'idle'), 0);
    }
    emit(event: string) { (this.handlers[event] ?? []).splice(0).forEach((handler) => handler({ error: { status: 403 } })); }
    on(event: string, handler: Handler) { (this.handlers[event] ??= []).push(handler); return this; }
    off(event: string, handler: Handler) { this.handlers[event] = this.handlers[event]?.filter((item) => item !== handler) ?? []; }
    once(event: string, handler: Handler) { return this.on(event, handler); }
    queryRenderedFeatures() { return [{ source: 'vietmap-fixture' }]; }
    resize() { return this; }
    project([lng, lat]: [number, number]) { return { x: lng * 10000, y: lat * 10000 }; }
    addControl() { return this; }
    addSource(id: string) { this.sources[id] = { setData: (data) => (id === 'gsm08-pickup-approach' ? record.approachLines : record.lines).push(data) }; return this; }
    addLayer() { return this; }
    setPaintProperty() { return this; }
    getSource(id: string) {
      if (this.removed) throw new Error('Cannot read a source after removing its map');
      return this.sources[id];
    }
    fitBounds(bounds: Bounds) { record.fits += 1; record.bounds.push(bounds.points); return this; }
    easeTo(options: { center?: unknown }) { record.fits += 1; record.center = options.center; return this; }
    remove() { this.removed = true; record.removed += 1; }
  }
  class FakeMarker {
    element: HTMLElement;
    entry = { lngLat: [0, 0] as [number, number], label: null as string | null, offset: 0, offsetY: 0, removed: false };
    constructor(options: { element?: HTMLElement }) { this.element = options.element ?? document.createElement('div'); }
    setLngLat(value: [number, number]) { this.entry.lngLat = value; return this; }
    getLngLat() { return this.entry.lngLat; }
    getOffset() { return { x: 0, y: 0 }; }
    setOffset([x, y]: [number, number]) { this.entry.offset = x; this.entry.offsetY = y; }
    addTo() { this.entry.label = this.element.getAttribute('aria-label'); record.pins.push(this.entry); return this; }
    getElement() {
      const setAttribute = this.element.setAttribute.bind(this.element);
      this.element.setAttribute = (name, value) => { if (name === 'aria-label') this.entry.label = value; setAttribute(name, value); };
      return this.element;
    }
    remove() { this.entry.removed = true; }
  }
  class Bounds {
    points: [number, number][];
    constructor(first: [number, number], last: [number, number]) { this.points = [first, last]; }
    extend(point: [number, number]) { this.points.push(point); return this; }
  }
  class Navigation {}
  return { record, module: { Map: FakeMap, Marker: FakeMarker, LngLatBounds: Bounds, NavigationControl: Navigation } };
});
vi.mock('@vietmap/vietmap-gl-js/dist/vietmap-gl.js', () => gl.module);
vi.mock('@vietmap/vietmap-gl-js/dist/vietmap-gl.css', () => ({}));

const CAR = [[105.85, 21.03], [105.86, 21.04]] as [number, number][];
const BIKE = [[105.85, 21.03], [105.853, 21.036], [105.86, 21.04]] as [number, number][];
const quote = { pickup: { display_address: 'Ga Hà Nội', location: { lat: 21.03, lng: 105.85 } }, dropoff: { display_address: 'Công viên Thống Nhất', location: { lat: 21.04, lng: 105.86 } } };
function option(coordinates: [number, number][] | null, profile = 'vietmap/motorcycle', expires = Date.now() + 60000): ServiceOption {
  return { option_id: profile, service_name: 'Xe mẫu', fare_vnd: 12300, fare_basis: 'PROJECT_DEMO', eta_s: 240, vehicle_ready: true, vehicle_category: 'MOTORBIKE',
    route: { provider: 'VIETMAP', travel_mode: 'TWO_WHEELER', distance_m: 2700, duration_s: 600 },
    map_route: coordinates && { provider: 'VIETMAP', profile, geometry: { type: 'LineString', coordinates }, expires_at: new Date(expires).toISOString(), warnings: [] } };
}
const lastLine = () => gl.record.lines.at(-1) as { type: string; geometry?: { coordinates: unknown } };
const region = () => screen.getByRole('region', { name: 'Bản đồ hành trình' });

it('uses a valid camera offset when the radar frames zero or one stop', () => {
  const easeTo = vi.fn(({ offset }: { offset?: number[] }) => {
    if (offset?.length !== 2) throw new Error('VietMap requires a two-dimensional offset');
  });
  const map = { easeTo } as unknown as VietMap;
  const sdk = gl.module as unknown as VietMapGL;
  frame(sdk, map, [], 0);
  frame(sdk, map, [[105.85, 21.03]], 0);
  expect(easeTo).toHaveBeenNthCalledWith(1, expect.objectContaining({ offset: [0, 0], zoom: 13 }));
  expect(easeTo).toHaveBeenNthCalledWith(2, expect.objectContaining({ offset: [0, 0], zoom: 15, center: [105.85, 21.03] }));
});

it('centres the existing canvas on the exposed pane as the rail changes width', () => {
  const pane = document.createElement('section');
  pane.setAttribute('data-map-pane', '');
  pane.setAttribute('data-map-bleed', '');
  const canvas = document.createElement('div');
  pane.append(canvas);
  const box = (x: number, y: number, width: number, height: number) => new DOMRect(x, y, width, height);
  canvas.getBoundingClientRect = () => box(0, 89, 1440, 811);
  pane.getBoundingClientRect = () => box(424, 89, 1016, 811);
  const original = { left: 0, right: 0, top: 0, bottom: 0 };
  const resize = vi.fn(), setPadding = vi.fn();
  const map = { resize, setPadding, getPadding: () => original } as unknown as VietMap;
  resizeMapPane(map, canvas);
  expect(setPadding).toHaveBeenLastCalledWith({ ...original, left: 424 });
  pane.getBoundingClientRect = () => box(92, 89, 1348, 811);
  resizeMapPane(map, canvas);
  expect(setPadding).toHaveBeenLastCalledWith({ ...original, left: 92 });
  expect(resize).toHaveBeenCalledTimes(2);
});

it('refreshes the selected road for an expired receipt and retries a failed lookup', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const booking = { ...quote, booking_id: 'b1', call_session_id: 'call1', quote_id: 'quote1', selected_option_id: 'bike' };
  const expired = { ...booking, options: [{ ...option(BIKE, 'vietmap/motorcycle', Date.now() - 5000), option_id: 'bike' }] };
  const gateway = { getBookedRoute: vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue(option(BIKE).map_route) };
  render(<BookedTripMap booking={booking} gateway={gateway} quote={expired} dark={false} demo={false} />);
  const retry = await screen.findByRole('button', { name: 'Thử lại' });
  expect(lastLine()?.geometry).toBeUndefined();
  fireEvent.click(retry);
  await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
  expect(gateway.getBookedRoute).toHaveBeenLastCalledWith('b1', expect.any(AbortSignal));
});

it('does not draw a reference line for a booking that has only one coordinate', () => {
  const gateway = { getBookedRoute: vi.fn() };
  render(<BookedTripMap booking={{ pickup: quote.pickup, dropoff: { display_address: 'Công viên' } }} gateway={gateway} dark demo />);
  expect(screen.getByText('Ga Hà Nội')).toBeInTheDocument();
  expect(screen.queryByText('Đường nối tham khảo giữa hai điểm')).toBeNull();
  expect(gateway.getBookedRoute).not.toHaveBeenCalled();
});

it('keeps the assigned vehicle and itinerary on a failed approach, then draws the retry as a separate line', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const farDropoff: [number, number] = [105.99, 21.1];
  const booking = { ...quote, dropoff: { ...quote.dropoff, location: { lng: farDropoff[0], lat: farDropoff[1] } },
    booking_id: 'b1', call_session_id: 'call1', quote_id: 'quote1',
    selected_option_id: 'bike', status: 'CONFIRMED', vehicle_category: 'MOTORBIKE' };
  const vehicle = { lng: 105.83, lat: 21.02 };
  const approachCoordinates: [number, number][] = [[vehicle.lng, vehicle.lat], [105.837, 21.022], BIKE[0]];
  const result: PickupApproach = { booking_id: 'b1', status: 'ROUTE_UNAVAILABLE', vehicle_location: vehicle, map_route: null };
  const getPickupApproach = vi.fn<() => Promise<PickupApproach>>().mockResolvedValueOnce(result)
    .mockResolvedValueOnce({ ...result, status: 'READY', map_route: option(approachCoordinates).map_route! });
  const gateway = { getPickupApproach };
  const itinerary: [number, number][] = [BIKE[0], farDropoff];
  const savedQuote = { ...booking, options: [{ ...option(itinerary), option_id: 'bike' }] };
  const { rerender } = render(<BookedTripMap booking={booking} gateway={gateway} quote={savedQuote} dark demo={false} showPickupApproach />);
  const retry = await screen.findByRole('button', { name: 'Thử lại đường xe đến đón' });
  await waitFor(() => expect(gl.record.pins.find(pin => pin.label === 'Xe đang đến (xe máy)')?.lngLat).toEqual([vehicle.lng, vehicle.lat]));
  expect(lastLine()?.geometry?.coordinates).toEqual(itinerary);
  expect(gl.record.bounds.at(-1)).toContainEqual(BIKE[0]);
  expect(gl.record.bounds.at(-1)).not.toContainEqual(farDropoff);
  expect(gl.record.approachLines).toEqual([]);
  fireEvent.click(retry);
  await waitFor(() => expect(gl.record.approachLines.at(-1)).toMatchObject({ geometry: { coordinates: approachCoordinates } }));
  expect(gl.record.bounds.at(-1)).toEqual(expect.arrayContaining(approachCoordinates));
  expect(gl.record.bounds.at(-1)).not.toContainEqual(farDropoff);
  const fitCount = gl.record.fits;
  const updatedItinerary: [number, number][] = [BIKE[0], BIKE[1], farDropoff];
  rerender(<BookedTripMap booking={booking} gateway={gateway} quote={{ ...savedQuote, options: [{ ...option(updatedItinerary), option_id: 'bike' }] }}
    dark demo={false} showPickupApproach />);
  expect(lastLine()?.geometry?.coordinates).toEqual(updatedItinerary);
  expect(gl.record.fits).toBe(fitCount);
  expect(screen.getByRole('list', { name: 'Chú giải tuyến đường' })).toHaveTextContent('Đường xe đến đón');
  rerender(<BookedTripMap booking={{ ...booking, status: 'CANCELLED' }} gateway={gateway} quote={savedQuote} dark demo={false} showPickupApproach />);
  expect(gl.record.pins.filter(pin => !pin.removed && pin.label === 'Xe đang đến (xe máy)')).toHaveLength(0);
  expect(gl.record.approachLines.at(-1)).toMatchObject({ type: 'FeatureCollection', features: [] });
  expect(getPickupApproach).toHaveBeenCalledTimes(2);
});

it('requests the approach only in C6 and separates overlapping icons without drawing a fake line', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const booking = { ...quote, booking_id: 'b1', status: 'CONFIRMED', vehicle_category: 'CAR' };
  const getPickupApproach = vi.fn(async (): Promise<PickupApproach> => ({ booking_id: 'b1', status: 'AT_PICKUP',
    vehicle_location: quote.pickup.location, map_route: null }));
  const gateway = { getPickupApproach };
  const { rerender } = render(<BookedTripMap booking={booking} gateway={gateway} dark={false} demo={false} />);
  expect(getPickupApproach).not.toHaveBeenCalled();
  rerender(<BookedTripMap booking={booking} gateway={gateway} dark={false} demo={false} showPickupApproach />);
  await screen.findByText('Xe ở ngay điểm đón.');
  await waitFor(() => expect(gl.record.pins.find(pin => pin.label === 'Xe tại điểm đón (ô tô)'))
    .toMatchObject({ lngLat: CAR[0], offsetY: 31 }));
  expect(gl.record.pins.some(pin => pin.label?.startsWith('Điểm đón'))).toBe(true);
  expect(gl.record.approachLines).toEqual([]);
});

it('changes the theme of a booked trip map without touching the removed map', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const booking = { ...quote, booking_id: 'b1', status: 'CONFIRMED', vehicle_category: 'CAR' };
  const gateway = { getBookedRoute: vi.fn(async () => option(CAR, 'vietmap/car').map_route!) };
  const { rerender } = render(<BookedTripMap booking={booking} gateway={gateway} dark={false} demo={false} />);
  await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(CAR));
  const removedBeforeToggle = gl.record.removed;
  const linesBeforeToggle = gl.record.lines.length;

  rerender(<BookedTripMap booking={booking} gateway={gateway} dark demo={false} />);

  await waitFor(() => expect(gl.record.lines).toHaveLength(linesBeforeToggle + 1));
  expect(lastLine()?.geometry?.coordinates).toEqual(CAR);
  expect(gl.record.removed).toBe(removedBeforeToggle + 1);
  expect(gateway.getBookedRoute).toHaveBeenCalledTimes(1);
});

it('keeps a current booking projection across screens in the same signed-in workspace only', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const booking = { ...quote, booking_id: 'b1', call_session_id: 'call1', quote_id: 'quote1', selected_option_id: 'bike' };
  const retained = { ...booking, options: [{ ...option(BIKE), option_id: 'bike' }] };
  const gateway = { getBookedRoute: vi.fn(async () => option(CAR).map_route!) };
  const renderTrip = (actor: string, frame: string) => <RideProvider role="customer" demo={false} key={actor}>
    <BookedTripMap key={frame} booking={booking} gateway={gateway} quote={frame === 'receipt' ? retained : undefined} dark={false} demo={false} />
  </RideProvider>;
  const view = render(renderTrip('customer-A', 'receipt'));
  await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
  view.rerender(renderTrip('customer-A', 'detail'));
  await waitFor(() => expect(document.querySelector('[data-trip-connection=route]')).toBeInTheDocument());
  expect(gateway.getBookedRoute).not.toHaveBeenCalled();
  view.rerender(renderTrip('customer-B', 'detail'));
  await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(CAR));
  expect(gateway.getBookedRoute).toHaveBeenCalledExactlyOnceWith('b1', expect.any(AbortSignal));
});

it('centers the selected stop without remounting the trip map', async () => {
  config.vietmapTileKey = 'synthetic-fixture';
  const start = gl.record.maps;
  const { rerender } = render(<RouteMap quote={quote} />);
  await waitFor(() => expect(gl.record.pins.filter(pin => !pin.removed)).toHaveLength(2));
  rerender(<RouteMap quote={quote} focusStop={{ point: quote.dropoff.location }} />);
  expect(gl.record.center).toEqual(CAR[1]);
  rerender(<RouteMap quote={quote} focusStop={{ point: quote.pickup.location }} />);
  expect(gl.record.center).toEqual(CAR[0]);
  expect(gl.record.maps).toBe(start + 1);
});

it('clears an interrupted trail and avoids touching a removed map', () => {
  let removed: (() => void) | undefined;
  const setPaintProperty = vi.fn();
  const map = {
    getLayer: vi.fn(() => ({})),
    setPaintProperty,
    once: vi.fn((_event: string, listener: () => void) => { removed = listener; }),
    off: vi.fn(),
  } as unknown as VietMap;
  playRouteTrail(map)?.();
  expect(setPaintProperty).toHaveBeenCalledWith('gsm08-route-trail', 'line-opacity', 0);
  setPaintProperty.mockClear();
  const stop = playRouteTrail(map);
  removed?.();
  stop?.();
  expect(setPaintProperty).not.toHaveBeenCalled();
});

afterEach(() => {
  config.vietmapTileKey = '';
  Object.assign(gl.record, { maps: 0, removed: 0, fail: false, pins: [], lines: [], approachLines: [], fits: 0, bounds: [] });
});

describe('ServiceOptionCard', () => {
  it('shows selected category metrics from its own route', () => {
    render(<ServiceOptionCard option={option(null)} selected disabled={false} onSelect={() => {}} />);
    expect(screen.getByText('Xe máy điện')).toBeInTheDocument();
    expect(screen.getByText(/10 phút · 2,7 km/)).toBeInTheDocument();
    expect(screen.getByRole('radio')).toBeChecked();
  });
});

describe('VietMap route map', () => {
  it('draws the planner route with reduced motion and after the theme reloads the map', async () => {
    config.vietmapTileKey = 'synthetic-fixture';
    const car = option(CAR, 'vietmap/car');
    const preview = {
      call_session_id: 'call-test', context_revision: 4, vehicle_category: 'CAR',
      route: car.route, map_route: car.map_route,
    } as RoutePreview;
    const points = {
      pickup: { label: quote.pickup.display_address, location: quote.pickup.location },
      dropoff: { label: quote.dropoff.display_address, location: quote.dropoff.location },
    };
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: true }));
    try {
      const view = render(<PlannerMap demo={false} {...points} preview={preview} />);
      await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(CAR));
      const maps = gl.record.maps;
      gl.record.lines = [];
      view.rerender(<PlannerMap demo={false} {...points} preview={preview} dark />);
      await waitFor(() => expect(gl.record.maps).toBe(maps + 1));
      await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(CAR));
    } finally { vi.unstubAllGlobals(); }
  });

  it('fades only the new line for 200 ms and draws it immediately with reduced motion', () => {
    let rendered: (() => void) | undefined;
    const paint = vi.fn();
    const setData = vi.fn();
    const map = { getSource: () => ({ setData }), setPaintProperty: paint,
      once: (_event: string, run: () => void) => { rendered = run; }, off: vi.fn() } as unknown as VietMap;
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: false }));
    try {
      const clean = setRouteLine(map, CAR, true);
      expect(paint).toHaveBeenCalledWith('gsm08-route', 'line-color', '#00bfc4');
      expect(paint).toHaveBeenCalledWith('gsm08-route', 'line-opacity', 0);
      expect(setData).toHaveBeenCalledWith(expect.objectContaining({ geometry: { type: 'LineString', coordinates: CAR } }));
      rendered?.();
      expect(paint).toHaveBeenCalledWith('gsm08-route', 'line-opacity-transition', { duration: 200, delay: 0 });
      expect(paint).toHaveBeenLastCalledWith('gsm08-route', 'line-opacity', 1);
      clean?.();
      paint.mockClear();
      vi.mocked(window.matchMedia).mockReturnValue({ matches: true } as MediaQueryList);
      expect(setRouteLine(map, BIKE, true, true)).toBeUndefined();
      expect(paint).toHaveBeenCalledWith('gsm08-route', 'line-color-transition', { duration: 0, delay: 0 });
      expect(paint).toHaveBeenCalledWith('gsm08-route', 'line-color', '#9952ee');
      expect(paint).toHaveBeenLastCalledWith('gsm08-route', 'line-opacity', 1);
      expect(setData).toHaveBeenLastCalledWith(expect.objectContaining({ geometry: { type: 'LineString', coordinates: BIKE } }));
    } finally { vi.unstubAllGlobals(); }
  });

  it('without a token says the map is unavailable and draws nothing', async () => {
    render(<RouteMap quote={quote} option={option(null)} />);
    expect(await screen.findByText('Bản đồ chưa sẵn sàng.')).toBeInTheDocument();
    expect(screen.getByText(/Tuyến bản đồ chưa sẵn sàng/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Thử lại bản đồ' })).toBeNull();
    expect(gl.record.maps).toBe(0);
  });

  it('frames the first shared fix on an empty map and preserves the camera on later fixes', async () => {
    config.vietmapTileKey = 'pk.test';
    const view = render(<RouteMap quote={{}} preserveView fitOnRouteChange />);
    await waitFor(() => expect(gl.record.fits).toBe(1));
    view.rerender(<RouteMap quote={{}} shared={{ lat: 10.77, lng: 106.69 }} preserveView fitOnRouteChange />);
    expect(gl.record.fits).toBe(2);
    view.rerender(<RouteMap quote={{}} shared={{ lat: 10.78, lng: 106.70 }} preserveView fitOnRouteChange />);
    expect(gl.record.pins.find(pin => !pin.removed)?.lngLat).toEqual([106.70, 10.78]);
    expect(gl.record.fits).toBe(2);
    fireEvent.click(screen.getByRole('button', { name: 'Về hành trình' }));
    expect(gl.record.fits).toBe(3);
    expect(gl.record.maps).toBe(1);
    view.unmount();
  });

  it('moves the shared customer pin without moving the camera, and fits changed route stops', async () => {
    config.vietmapTileKey = 'pk.test';
    const view = render(<RouteMap quote={quote} preserveView fitOnRouteChange />);
    await waitFor(() => expect(gl.record.fits).toBe(1));
    view.rerender(<RouteMap quote={quote} shared={{ lat: 21.035, lng: 105.855 }} preserveView fitOnRouteChange />);
    const sharedPin = () => gl.record.pins.find(pin => !pin.removed && pin.label === 'Vị trí khách đã chia sẻ');
    await waitFor(() => expect(sharedPin()?.lngLat).toEqual([105.855, 21.035]));
    view.rerender(<RouteMap quote={quote} shared={{ lat: 21.036, lng: 105.854 }} preserveView fitOnRouteChange />);
    expect(sharedPin()?.lngLat).toEqual([105.854, 21.036]);
    expect(gl.record.maps).toBe(1);
    expect(gl.record.fits).toBe(1);
    const updated = { ...quote, pickup: { ...quote.pickup, location: { lat: 21.032, lng: 105.857 } } };
    view.rerender(<RouteMap quote={updated} shared={{ lat: 21.036, lng: 105.854 }} preserveView fitOnRouteChange />);
    expect(gl.record.fits).toBe(2);
    expect(gl.record.maps).toBe(1);
    view.unmount();
  });

  it('draws named pins and the GeoJSON route of the selected option, then cleans up', async () => {
    config.vietmapTileKey = 'pk.test';
    const view = render(<RouteMap quote={quote} option={option(BIKE)} />);
    await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
    expect(gl.record.pins.map((pin) => [pin.label, pin.lngLat])).toEqual([
      ['Điểm đón: Ga Hà Nội', [105.85, 21.03]],
      ['Điểm đến: Công viên Thống Nhất', [105.86, 21.04]],
    ]);
    expect(region()).toHaveAttribute('data-route', 'vietmap/motorcycle');
    expect(gl.record.fits).toBeGreaterThan(0);
    view.unmount();
    expect(gl.record.removed).toBe(1);
    expect(gl.record.pins.every((pin) => pin.removed)).toBe(true);
  });

  it('separates the two roles even when pickup and destination have the same coordinates', async () => {
    config.vietmapTileKey = 'pk.test';
    render(<RouteMap quote={{ ...quote, dropoff: { ...quote.dropoff, location: quote.pickup.location } }} option={option(null)} />);
    await waitFor(() => expect(gl.record.pins.map((pin) => [pin.label, pin.offset])).toEqual([
      ['Điểm đón: Ga Hà Nội', -14], ['Điểm đến: Công viên Thống Nhất', 14],
    ]));
  });

  it('keeps one map while switching vehicles and clears missing or invalid geometry', async () => {
    config.vietmapTileKey = 'pk.test';
    const view = render(<RouteMap quote={quote} option={option(BIKE)} />);
    await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
    view.rerender(<RouteMap quote={quote} option={option(CAR, 'vietmap/car')} />);
    await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(CAR));
    expect(region()).toHaveAttribute('data-route', 'vietmap/car');
    view.rerender(<RouteMap quote={quote} option={option(null)} />);
    await waitFor(() => expect(lastLine()?.type).toBe('FeatureCollection'));
    expect(screen.getByText(/Tuyến bản đồ chưa sẵn sàng/)).toBeInTheDocument();
    view.rerender(<RouteMap quote={quote} option={option([[200, 21.03], [105.86, 21.04]])} />);
    expect(region()).not.toHaveAttribute('data-route');
    expect(gl.record.maps).toBe(1);
  });

  it('removes a displayed route as soon as its geometry expires', async () => {
    config.vietmapTileKey = 'pk.test';
    render(<RouteMap quote={quote} option={option(BIKE, 'vietmap/motorcycle', Date.now() + 150)} />);
    await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
    await waitFor(() => expect(lastLine()?.type).toBe('FeatureCollection'), { timeout: 2000 });
    expect(region()).not.toHaveAttribute('data-route');
  });

  it('reports a failed load and retries with a fresh map', async () => {
    config.vietmapTileKey = 'pk.test';
    gl.record.fail = true;
    render(<RouteMap quote={quote} option={option(BIKE)} />);
    const retry = await screen.findByRole('button', { name: 'Thử lại bản đồ' });
    expect(screen.getByText('Bản đồ chưa sẵn sàng.')).toBeInTheDocument();
    gl.record.fail = false;
    await act(async () => { fireEvent.click(retry); });
    await waitFor(() => expect(lastLine()?.geometry?.coordinates).toEqual(BIKE));
    expect(gl.record.maps).toBe(2);
    expect(screen.queryByText('Bản đồ chưa sẵn sàng.')).toBeNull();
  });
});
