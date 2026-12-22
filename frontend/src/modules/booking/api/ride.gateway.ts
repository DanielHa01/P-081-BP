import { ApiError, apiRequest, readApiData, validateContractData } from '@/shared/api';
import { recordCancellationClock } from '../model/booking-cancellation-clock';
import { recordRideDeadline, transferRideDeadline } from '../model/ride-deadline';
import type { MapRoute } from '../model/service-option';

export type RideObject = Record<string, unknown>;
export type BookingFilters = { status?: 'PENDING_DISPATCH' | 'CONFIRMED' | 'NO_VEHICLE' | 'FAILED' | 'CANCELLED'; code?: string };
export type DemoIntent = 'BOOK_RIDE' | 'GET_FARE' | 'LOOKUP_BOOKING';
export type DemoFixtureEvent = { callId: string; eventId: string; expectedRevision: number; intent: DemoIntent };
export type AddressSlot = 'PICKUP' | 'DROPOFF';
export type VehicleCategory = 'CAR' | 'MOTORBIKE';
export type AddressSuggestion = { label: string; place_ref: string; resolve_token?: string; revision?: number };
export type DraftChange = { slot: AddressSlot; candidate_id: string } | { slot: AddressSlot; clear: true } | { swap: true };
export type PreviewPoints = { pickup_candidate_id?: string; dropoff_candidate_id?: string };
export type RoutePreview = { call_session_id: string; context_revision: number; vehicle_category: VehicleCategory;
  route: { distance_m: number; duration_s: number }; map_route: MapRoute };
export type PickupApproach = {
  booking_id: string;
  status: 'READY' | 'AT_PICKUP' | 'LOCATION_UNAVAILABLE' | 'BOOKING_INACTIVE' | 'ROUTE_UNAVAILABLE';
  vehicle_location: { lat: number; lng: number } | null;
  map_route: MapRoute | null;
};

/** The same operation boundary is used by the call coordinator in both modes. */
export interface RideGateway {
  previewAddress?(callId: string, slot: AddressSlot, query: string, revision: number, signal: AbortSignal, refreshRevision?: boolean): Promise<AddressSuggestion[]>;
  previewRoute?(callId: string, category: VehicleCategory, revision: number, points: PreviewPoints, signal: AbortSignal): Promise<RoutePreview>;
  updateRouteDraft?(callId: string, change: DraftChange, revision: number, key: string): Promise<RideObject>;
  setScenario?(scenario: string): void;
  applyDemoFixture?(event: DemoFixtureEvent): Promise<RideObject>;
  createCall(key: string): Promise<RideObject>;
  getCall(callId: string): Promise<RideObject>;
  endCall(callId: string, reason: 'CUSTOMER_ENDED' | 'OPERATOR_ENDED' | 'CONNECTION_TIMEOUT', key: string, draftOnly?: boolean): Promise<RideObject>;
  issueStreamTicket(callId: string): Promise<RideObject>;
  listEvents(callId: string, afterSeq: number): Promise<RideObject>;
  searchAddress(callId: string, slot: AddressSlot, query: string, revision: number, key: string, suggestionToken?: string): Promise<RideObject>;
  suggestPickupLocation?(callId: string, location: { lat: number; lng: number }, accuracy: number, observedAt: string, revision: number, key: string): Promise<RideObject>;
  updateBookingContext?(callId: string, bookingFor: 'SELF' | 'OTHER', revision: number, key: string): Promise<RideObject>;
  confirmRoute(callId: string, pickupId: string, dropoffId: string, revision: number, key: string): Promise<RideObject>;
  createQuote(callId: string, revision: number, key: string): Promise<RideObject>;
  getQuote(quoteId: string): Promise<RideObject>;
  createConfirmation(callId: string, quoteId: string, optionId: string, revision: number, key: string): Promise<RideObject>;
  getConfirmation(confirmationId: string): Promise<RideObject>;
  recordPresentation(confirmationId: string, hash: string, revision: number, key: string): Promise<RideObject>;
  createBooking(confirmationId: string, revision: number): Promise<RideObject>;
  confirmOperatorRoute?(handoffId: string, revision: number, key: string): Promise<RideObject>;
  createOperatorBooking?(handoffId: string, confirmationId: string, revision: number, key: string): Promise<RideObject>;
  getBookedRoute?(bookingId: string, signal: AbortSignal): Promise<MapRoute>;
  getPickupApproach?(bookingId: string, signal: AbortSignal): Promise<PickupApproach>;
  getBooking(bookingId: string): Promise<RideObject>;
  cancelBooking(bookingId: string): Promise<RideObject>;
  listBookings(cursor?: string, filters?: BookingFilters): Promise<RideObject>;
  rebook(bookingId: string, callId: string, revision: number, key: string): Promise<RideObject>;
  getOperation(key: string, operation: string): Promise<RideObject>;
}

function pathId(value: string): string {
  if (!value) throw new ApiError('Thiếu định danh yêu cầu.');
  return encodeURIComponent(value);
}

async function request(path: string, schema: string, body?: RideObject, key?: string, post = false, signal?: AbortSignal): Promise<RideObject> {
  let sample: { serverTime: number; elapsedMs: number } | undefined;
  const result = await apiRequest(`/api/v1${path}`, {
    ...(body !== undefined || post ? { method: 'POST', json: body, headers: key ? { 'Idempotency-Key': key } : undefined } : {}),
    signal, ...(schema === 'Quote' || schema === 'Confirmation' ? {
      onTiming: (headers: Headers, elapsedMs: number) => {
        const serverTime = Date.parse(headers.get('X-GSM-Request-Time') ?? '');
        if (Number.isFinite(serverTime)) sample = { serverTime, elapsedMs };
      },
    } : {}),
  });
  const data = readApiData(result);
  if (data.kind === 'OPERATION' && schema !== 'Operation' && !key) throw new ApiError('Trạng thái yêu cầu không hợp lệ.');
  const validated = validateContractData(data.kind === 'OPERATION' ? 'Operation' : schema, data);
  return sample ? recordRideDeadline(validated, sample.serverTime, sample.elapsedMs) : validated;
}

async function hydratePricing(result: RideObject, schema: 'Confirmation' | 'Booking'): Promise<RideObject> {
  if (result.kind === 'OPERATION' || typeof result.fare_basis === 'string') return result;
  const id = schema === 'Booking' ? result.booking_id : result.confirmation_request_id;
  if (typeof id !== 'string') return result;
  try {
    const path = schema === 'Booking' ? '/bookings/' : '/confirmation-requests/';
    const current = await request(path + pathId(id), schema);
    const fields = schema === 'Booking' ? ['booking_id', 'call_session_id', 'confirmation_request_id', 'quote_id', 'selected_option_id', 'fare_vnd']
      : ['confirmation_request_id', 'call_session_id', 'quote_id', 'selected_option_id', 'amount_vnd', 'summary_hash', 'context_revision'];
    if (!fields.every((field) => current[field] === result[field])) return result;
    if (typeof current.fare_basis !== 'string' || typeof current.pricing_policy_version !== 'string') return result;
    return transferRideDeadline(result, { ...result, fare_basis: current.fare_basis, pricing_policy_version: current.pricing_policy_version });
  } catch {
    return result;
  }
}

/** Calls the published contract directly. Errors are never replaced with demo responses. */
export const realRideGateway: RideGateway = {
  createCall: (key) => request('/calls', 'CallSession', { voice_mode: 'LIVE', locale: 'vi-VN' }, key),
  getCall: (callId) => request(`/calls/${pathId(callId)}`, 'CallSession'),
  endCall: (callId, reason, key, draftOnly) => request(`/calls/${pathId(callId)}/end`, 'CallSession',
    draftOnly ? { reason, draft_only: true } : { reason }, key),
  issueStreamTicket: (callId) => request(`/calls/${pathId(callId)}/stream-tickets`, 'StreamTicket', undefined, undefined, true),
  listEvents: (callId, afterSeq) => request(`/calls/${pathId(callId)}/events?after_seq=${afterSeq}`, 'EventPage'),
  async previewAddress(callId, slot, query, revision, signal, refreshRevision) {
    const base = `/calls/${pathId(callId)}`;
    const lookup = async (expected: number) => {
      const data = await request(`${base}/address-suggestions`, 'AddressPreview',
        { slot, query, expected_context_revision: expected }, undefined, false, signal);
      const suggestions = data.suggestions as AddressSuggestion[];
      return refreshRevision ? suggestions.map(item => ({ ...item, revision: expected })) : suggestions;
    };
    try { return await lookup(revision); }
    catch (error) {
      if (!refreshRevision || !(error instanceof ApiError) || error.code !== 'STALE_CONTEXT' || signal.aborted) throw error;
      const latest = await request(base, 'CallSession', undefined, undefined, false, signal);
      if (latest.call_session_id !== callId || typeof latest.context_revision !== 'number' || latest.context_revision <= revision) throw error;
      return lookup(latest.context_revision);
    }
  },
  async previewRoute(callId, category, revision, points, signal) {
    const data = await request(`/calls/${pathId(callId)}/route-preview`, 'RoutePreview',
      { ...points, vehicle_category: category, expected_context_revision: revision }, undefined, false, signal);
    if (data.call_session_id !== callId || data.context_revision !== revision || data.vehicle_category !== category) {
      throw new ApiError('Bản xem trước không khớp hành trình hiện tại.');
    }
    return data as RoutePreview;
  },
  updateRouteDraft: (callId, change, revision, key) => request(`/calls/${pathId(callId)}/route-draft`, 'RouteDraftChange',
    { ...change, expected_context_revision: revision }, key),
  searchAddress: (callId, slot, query, revision, key, suggestionToken) => request(
    `/calls/${pathId(callId)}/address-candidates`, 'CandidateSearchResult',
    { slot, query, expected_context_revision: revision, ...(suggestionToken ? { suggestion_token: suggestionToken } : {}) }, key,
  ),
  suggestPickupLocation: (callId, location, accuracy, observedAt, revision, key) => request(`/calls/${pathId(callId)}/location-candidates`, 'CandidateSearchResult', { location, accuracy_m: accuracy, observed_at: observedAt, expected_context_revision: revision }, key),
  updateBookingContext: (callId, bookingFor, revision, key) => request(`/calls/${pathId(callId)}/booking-context`, 'CallSession', { booking_for: bookingFor, expected_context_revision: revision }, key),
  confirmRoute: (callId, pickupId, dropoffId, revision, key) => request(`/calls/${pathId(callId)}/route-confirmations`, 'CallSession', {
    ...(pickupId ? { pickup_candidate_id: pickupId } : {}),
    ...(dropoffId ? { dropoff_candidate_id: dropoffId } : {}),
    expected_context_revision: revision,
  }, key),
  createQuote: (callId, revision, key) => request(`/calls/${pathId(callId)}/quotes`, 'Quote', { expected_context_revision: revision }, key),
  getQuote: (quoteId) => request(`/quotes/${pathId(quoteId)}`, 'Quote'),
  createConfirmation: async (callId, quoteId, optionId, revision, key) => hydratePricing(await request(`/calls/${pathId(callId)}/confirmation-requests`, 'Confirmation', { quote_id: quoteId, selected_option_id: optionId, expected_context_revision: revision }, key), 'Confirmation'),
  getConfirmation: (confirmationId) => request(`/confirmation-requests/${pathId(confirmationId)}`, 'Confirmation'),
  recordPresentation: (confirmationId, hash, revision, key) => request(`/confirmation-requests/${pathId(confirmationId)}/presentations`, 'PresentationReceipt', { summary_hash: hash, expected_context_revision: revision }, key),
  createBooking: async (confirmationId, revision) => hydratePricing(await request('/bookings', 'Booking', { confirmation_request_id: confirmationId, expected_context_revision: revision }, confirmationId), 'Booking'),
  confirmOperatorRoute: (handoffId, revision, key) => request(
    `/operator/handoffs/${pathId(handoffId)}/route-confirmations`, 'CallSession',
    { expected_context_revision: revision, verbal_consent: true }, key),
  createOperatorBooking: (handoffId, confirmationId, revision, key) => request(
    `/operator/handoffs/${pathId(handoffId)}/bookings`, 'Booking',
    { expected_context_revision: revision, confirmation_request_id: confirmationId, verbal_consent: true }, key),
  async getBookedRoute(bookingId, signal) {
    const data = readApiData(await apiRequest(`/api/v1/bookings/${pathId(bookingId)}/map-route`, { signal }));
    return validateContractData('MapRoute', data.map_route as RideObject) as unknown as MapRoute;
  },
  async getPickupApproach(bookingId, signal) {
    const response = await apiRequest(`/api/v1/bookings/${pathId(bookingId)}/pickup-approach`, { signal });
    const data = readApiData(response);
    validateContractData('BookingPickupApproachResponse', response as RideObject);
    const { status, vehicle_location: vehicle, map_route: mapRoute } = data as unknown as PickupApproach;
    if (data.booking_id !== bookingId) throw new ApiError('Kết quả đường đến điểm đón không khớp chuyến.');
    const validVehicle = vehicle && Number.isFinite(vehicle.lat) && Number.isFinite(vehicle.lng) &&
      Math.abs(vehicle.lat) <= 90 && Math.abs(vehicle.lng) <= 180;
    const hasLocation = status === 'READY' || status === 'AT_PICKUP' || status === 'ROUTE_UNAVAILABLE';
    if (hasLocation && !validVehicle) throw new ApiError('Vị trí xe không hợp lệ.');
    return { booking_id: bookingId, status, vehicle_location: hasLocation ? vehicle : null, map_route: status === 'READY' ? mapRoute : null };
  },
  getBooking: async (bookingId) => recordCancellationClock(await request(`/bookings/${pathId(bookingId)}`, 'Booking')),
  cancelBooking: (bookingId) => request(`/bookings/${pathId(bookingId)}/cancel`, 'Booking', { confirmed: true }),
  listBookings: (cursor, filters) => {
    const query = new URLSearchParams();
    if (cursor) query.set('cursor', cursor);
    if (filters?.status) query.set('status', filters.status);
    if (filters?.code) query.set('booking_code', filters.code);
    return request(`/bookings${query.size ? `?${query.toString().replaceAll('+', '%20')}` : ''}`, 'BookingList');
  },
  rebook: (bookingId, callId, revision, key) => request(`/bookings/${pathId(bookingId)}/rebook`, 'CallSession', { call_session_id: callId, expected_context_revision: revision }, key),
  getOperation: async (key, operation) => {
    const result = await request(`/operations/${pathId(key)}?operation=${encodeURIComponent(operation)}`, 'Operation');
    if (result.kind !== 'OPERATION' || result.idempotency_key !== key || result.operation !== operation) throw new ApiError('Trạng thái yêu cầu không khớp.');
    return result;
  },
};
