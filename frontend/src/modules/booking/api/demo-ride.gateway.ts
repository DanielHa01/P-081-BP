import { publicBookingCode } from '../model/public-booking';
import { ApiError } from '@/shared/api';
import { recordCancellationClock } from '../model/booking-cancellation-clock';
import type { AddressSlot, RideGateway, RideObject } from './ride.gateway';

type Candidate = { id: string; label: string; setId: string; expiresAt: number; slot?: AddressSlot; placeRef?: string; source?: string };
type Call = {
  id: string;
  revision: number;
  createdAt: string;
  status: 'ACTIVE' | 'WAITING_HUMAN' | 'HUMAN_ACTIVE' | 'ENDED';
  audioEpoch: number;
  endedAt: string | null;
  pickup: Candidate | null;
  dropoff: Candidate | null;
  pickupCandidates: Candidate[];
  dropoffCandidates: Candidate[];
  confirmed: boolean;
  bookingFor: 'SELF' | 'OTHER';
  intent: 'UNKNOWN' | 'BOOK_RIDE' | 'GET_FARE' | 'LOOKUP_BOOKING';
};
type Quote = { id: string; callId: string; revision: number; optionId: string; expiresAt: number };
type Confirmation = { id: string; quoteId: string; revision: number; hash: string; presented: boolean; status: 'PENDING' | 'CONFIRMED' };

export function createDemoRideStore(scenario = 'happy') {
  return { calls: new Map<string, Call>(), quotes: new Map<string, Quote>(), confirmations: new Map<string, Confirmation>(),
    bookings: new Map<string, RideObject>(), receipts: new Map<string, { signature: string; result: RideObject }>(),
    scenario, lostBookingResponse: false, lostQuoteResponse: false };
}
export type DemoRideStore = ReturnType<typeof createDemoRideStore>;
export type ConfirmDemoHandoff = (handoffId: string, confirm: (callId: string) => number) => void;

/** Update call ownership synchronously with the demo handoff transition. */
export function transitionDemoCall(store: DemoRideStore, callId: string, from: Call['status'], to: Call['status'], revision?: number): void {
  const call = store.calls.get(callId);
  if (!call) throw new ApiError('Cuộc gọi không tồn tại.', 404, 'NOT_FOUND');
  if (call.status !== from) throw new ApiError('Trạng thái cuộc gọi đã thay đổi.', 409, 'STALE_CONTEXT');
  if (revision !== undefined && call.revision !== revision) throw new ApiError('Phiên bản cuộc gọi đã thay đổi.', 409, 'STALE_CONTEXT');
  call.status = to;
  if (to === 'ACTIVE' || to === 'ENDED') call.audioEpoch += 1;
  if (to === 'ENDED') call.endedAt = new Date().toISOString();
}

/** Demo state is shared between authorized demo roles and reset when the app closes. */
export function createDemoRideGateway(role: 'customer' | 'operator' = 'customer', store = createDemoRideStore(),
  lookupOtherOperation?: (key: string, operation: string) => RideObject | null, canReadOperatorCall?: (callId: string) => boolean,
  confirmDemoHandoff?: ConfirmDemoHandoff): RideGateway {
  const { calls, quotes, confirmations, bookings, receipts } = store;
  const id = () => crypto.randomUUID();
  function requireCustomer() { if (role !== 'customer') throw new ApiError('Không có quyền truy cập booking.', 403); }
  function requireCallAccess(callId: string) {
    if (role === 'operator' && !canReadOperatorCall?.(callId)) throw new ApiError('Không có quyền truy cập cuộc gọi.', 403);
  }
  function fail(message: string, code: string): never { throw new ApiError(message, 409, code); }
  function findCall(callId: string): Call {
    const call = calls.get(callId);
    if (!call) return fail('Cuộc gọi không tồn tại.', 'NOT_FOUND');
    return call;
  }
  function current(call: Call, revision: number, allowHumanCustomer = false): void {
    requireCallAccess(call.id);
    if (role === 'customer' && call.status !== 'ACTIVE' && !(allowHumanCustomer && call.status === 'HUMAN_ACTIVE')) fail('Cuộc gọi chưa ở trạng thái cho phép.', 'CALL_NOT_ACTIVE');
    if (role === 'operator' && call.status !== 'HUMAN_ACTIVE') fail('Cuộc gọi chưa được tiếp nhận.', 'CALL_NOT_ACTIVE');
    if (revision !== call.revision) fail('Trạng thái đã thay đổi.', 'STALE_CONTEXT');
  }
  const operationNames: Record<string, string> = { createCall: 'CREATE_CALL', end: 'END_CALL', search: 'SEARCH_ADDRESS',
    gps: 'SUGGEST_PICKUP_LOCATION', route: 'CONFIRM_ROUTE', draft: 'UPDATE_ROUTE_DRAFT', bookingContext: 'UPDATE_BOOKING_CONTEXT', quote: 'CREATE_QUOTE', confirmation: 'CREATE_CONFIRMATION', presentation: 'RECORD_PRESENTATION',
    booking: 'CREATE_BOOKING', rebook: 'REBOOK', operatorRoute: 'CONFIRM_OPERATOR_ROUTE' };
  function receiptKey(key: string, signature: string): string {
    const prefix = signature === 'createCall' ? 'createCall' : (JSON.parse(signature) as string[])[0];
    return `${role}:${operationNames[prefix]}:${key}`;
  }
  function once(key: string, signature: string, action: () => RideObject): RideObject {
    const storageKey = receiptKey(key, signature);
    const receipt = receipts.get(storageKey);
    if (receipt) {
      if (receipt.signature !== signature) return fail('Khóa yêu cầu đã được dùng.', 'IDEMPOTENCY_CONFLICT');
      return structuredClone(receipt.result);
    }
    const result = action();
    receipts.set(storageKey, { signature, result: structuredClone(result) });
    return result;
  }
  function snapshot(call: Call): RideObject {
    const currentQuote = [...quotes.values()].filter((quote) => quote.callId === call.id && quote.revision === call.revision).at(-1);
    const currentConfirmation = currentQuote ? [...confirmations.values()].filter((item) => item.quoteId === currentQuote.id).at(-1) : undefined;
    const currentBooking = [...bookings.values()].filter((item) => item.call_session_id === call.id).at(-1);
    const candidates = (values: Candidate[]) => values.length && values[0].expiresAt > Date.now() ? {
      candidate_set_id: values[0].setId, expires_at: new Date(values[0].expiresAt).toISOString(),
      candidates: values.map((candidate) => ({ candidate_id: candidate.id, label: candidate.label, address: address(candidate) })),
    } : null;
    return { call_session_id: call.id, status: call.status, voice_mode: 'MOCK', context_revision: call.revision,
      audio_epoch: call.audioEpoch, last_event_seq: 0, created_at: call.createdAt, ended_at: call.endedAt,
      state_snapshot: { schema_version: '1.0', intent: call.intent, booking_for: call.bookingFor, workflow_state: call.status === 'WAITING_HUMAN' || call.status === 'HUMAN_ACTIVE' ? 'HANDOFF' : 'COLLECTING_ROUTE', audio_state: 'IDLE',
        fallback: { manual_input_allowed: store.scenario !== 'manual_locked', retry_count: 0 }, candidate_sets: { pickup: candidates(call.pickupCandidates), dropoff: candidates(call.dropoffCandidates) },
        route: { pickup: call.pickup ? address(call.pickup) : null, dropoff: call.dropoff ? address(call.dropoff) : null,
          confirmed: call.confirmed, confirmed_context_revision: call.confirmed ? call.revision : null },
        current_quote_id: currentQuote?.id ?? null, current_confirmation_request_id: currentConfirmation?.id ?? null,
        current_booking_id: currentBooking?.booking_id ?? null } };
  }
  function address(candidate: Pick<Candidate, 'id' | 'label' | 'slot' | 'placeRef' | 'source'>) {
    return { display_address: candidate.label, location: candidate.slot === 'DROPOFF' ? { lat: 21.0158, lng: 105.8472 } : { lat: 21.0245, lng: 105.8412 },
      place_ref: candidate.placeRef ?? candidate.id, provider: 'DEMO_FIXTURE', source: candidate.source };
  }
  function textSuggestions(slot: AddressSlot, query: string) {
    const label = query.trim();
    if (label.length < 2) return [];
    const labels = [`${label} — địa chỉ demo`];
    if (store.scenario === 'address_unclear') labels.push(`${label} — lựa chọn demo 2`);
    return labels.map((name, index) => ({ label: name, place_ref: `${slot}:${index}:${label}` }));
  }
  return {
    setScenario(value) { store.scenario = value; store.lostBookingResponse = false; store.lostQuoteResponse = false; },
    async applyDemoFixture(event) {
      requireCustomer();
      const key = `demo-fixture:${event.callId}:${event.eventId}`;
      const signature = JSON.stringify(event);
      const existing = receipts.get(key);
      if (existing) {
        if (existing.signature !== signature) return fail('Sự kiện mẫu đã thay đổi.', 'IDEMPOTENCY_CONFLICT');
        return snapshot(findCall(event.callId));
      }
      const call = findCall(event.callId); current(call, event.expectedRevision);
      call.intent = event.intent;
      if (event.intent !== 'LOOKUP_BOOKING') {
        const make = (label: string, slot: Candidate['slot']): Candidate[] => {
          const first = { id: id(), label: `${label} — địa chỉ demo`, setId: id(), expiresAt: Date.now() + 300000, slot };
          return store.scenario === 'address_unclear' ? [first, { ...first, id: id(), label: `${label} — lựa chọn demo 2` }] : [first];
        };
        call.pickupCandidates = make('Điểm A', 'PICKUP'); call.dropoffCandidates = make('Điểm B', 'DROPOFF');
        call.pickup = null; call.dropoff = null; call.confirmed = false; call.revision += 1;
      }
      const result = snapshot(call); receipts.set(key, { signature, result: structuredClone(result) });
      return result;
    },
    async createCall(key) {
      requireCustomer();
      return once(key, 'createCall', () => {
        const call: Call = { id: id(), revision: 0, createdAt: new Date().toISOString(), status: 'ACTIVE', audioEpoch: 0, endedAt: null, pickup: null, dropoff: null, pickupCandidates: [], dropoffCandidates: [], confirmed: false, intent: 'UNKNOWN', bookingFor: 'SELF' };
        calls.set(call.id, call);
        return snapshot(call);
      });
    },
    async getCall(callId) {
      requireCallAccess(callId);
      return snapshot(findCall(callId));
    },
    async endCall(callId, reason, key, draftOnly) {
      requireCustomer();
      return once(key, JSON.stringify(['end', callId, reason, !!draftOnly]), () => {
        if (draftOnly && [...bookings.values()].some(booking => booking.call_session_id === callId &&
            ['CONFIRMED', 'PENDING_DISPATCH'].includes(String(booking.status)))) return fail('Đã có chuyến.', 'BOOKING_ALREADY_CREATED');
        const call = findCall(callId); call.status = 'ENDED'; call.endedAt = new Date().toISOString(); return snapshot(call);
      });
    },
    async issueStreamTicket() { throw new ApiError('Demo voice không dùng stream ticket.'); },
    async listEvents(callId, afterSeq) {
      requireCallAccess(callId); findCall(callId);
      return { events: [], next_after_seq: afterSeq, has_more: false, resync_required: false };
    },
    async previewAddress(callId, slot, query, revision, signal) {
      signal.throwIfAborted();
      requireCallAccess(callId); current(findCall(callId), revision);
      return textSuggestions(slot, query);
    },
    async searchAddress(callId, slot, query, revision, key) {
      requireCallAccess(callId);
      return once(key, JSON.stringify(['search', callId, slot, query, revision]), () => {
        const call = findCall(callId); current(call, revision);
        if (query.trim().length < 2) return fail('Nhập ít nhất hai ký tự.', 'INVALID_ADDRESS');
        const setId = id(), expiresAt = Date.now() + 300000;
        const values = textSuggestions(slot, query).map((item) => ({ id: id(), label: item.label, placeRef: item.place_ref, setId, expiresAt, slot }));
        if (slot === 'PICKUP') { call.pickup = null; call.pickupCandidates = values; }
        else { call.dropoff = null; call.dropoffCandidates = values; }
        call.confirmed = false;
        call.revision += 1;
        return { call_session_id: call.id, context_revision: call.revision, slot,
          candidate_set_id: setId, expires_at: new Date(expiresAt).toISOString(),
          candidates: values.map((item) => ({ candidate_id: item.id, label: item.label, address: address(item) })) };
      });
    },
    async updateRouteDraft(callId, change, revision, key) {
      requireCustomer();
      return once(key, JSON.stringify(['draft', callId, change, revision]), () => {
        const call = findCall(callId); current(call, revision, 'candidate_id' in change);
        if ('swap' in change) {
          [call.pickup, call.dropoff] = [call.dropoff, call.pickup];
          [call.pickupCandidates, call.dropoffCandidates] = [call.dropoffCandidates, call.pickupCandidates];
        } else if ('clear' in change) {
          if (change.slot === 'PICKUP') { call.pickup = null; call.pickupCandidates = []; }
          else { call.dropoff = null; call.dropoffCandidates = []; }
        } else {
          const pickup = change.slot === 'PICKUP';
          const candidates = pickup ? call.pickupCandidates : call.dropoffCandidates;
          const candidate = candidates.find((item) => item.id === change.candidate_id && item.expiresAt > Date.now());
          if (!candidate) return fail('Chọn lại địa chỉ.', 'CANDIDATE_INVALID');
          if (pickup) call.pickup = candidate;
          else call.dropoff = candidate;
        }
        call.confirmed = false; call.revision += 1;
        return { call_session_id: callId, context_revision: call.revision };
      });
    },
    async suggestPickupLocation(callId, location, accuracy, observedAt, revision, key) {
      requireCustomer();
      return once(key, JSON.stringify(['gps', callId, location, accuracy, observedAt, revision]), () => {
        const call = findCall(callId); current(call, revision);
        if (call.bookingFor !== 'SELF') return fail('Hãy nhập điểm đón của người đi.', 'DEVICE_LOCATION_NOT_ALLOWED');
        if (accuracy > 100) throw new ApiError('Vị trí chưa đủ chính xác.', 422, 'LOCATION_INVALID', 'CLARIFY', false, 'LOW_ACCURACY');
        if (location.lat < 20.97 || location.lat > 21.09 || location.lng < 105.75 || location.lng > 105.95) {
          throw new ApiError('Vị trí ngoài vùng phục vụ mẫu.', 422, 'LOCATION_INVALID', 'CLARIFY', false, 'OUTSIDE_SERVICE_AREA');
        }
        const candidate: Candidate = { id: id(), label: 'Vị trí gần đây — địa chỉ demo', setId: id(), expiresAt: Date.now() + 300000, slot: 'PICKUP', source: 'DEVICE_LOCATION' };
        call.pickupCandidates = call.pickup ? [candidate, call.pickup] : [candidate];
        call.confirmed = false; call.revision += 1;
        return { call_session_id: callId, context_revision: call.revision, slot: 'PICKUP',
          candidate_set_id: candidate.setId, expires_at: new Date(candidate.expiresAt).toISOString(),
          candidates: [{ candidate_id: candidate.id, label: candidate.label, address: address(candidate) }] };
      });
    },
    async confirmRoute(callId, pickupId, dropoffId, revision, key) {
      requireCustomer();
      return once(key, JSON.stringify(['route', callId, pickupId, dropoffId, revision]), () => {
        const call = findCall(callId); current(call, revision, true);
        const pickup = pickupId ? call.pickupCandidates.find((item) => item.id === pickupId && item.expiresAt > Date.now()) : call.pickup;
        const dropoff = dropoffId ? call.dropoffCandidates.find((item) => item.id === dropoffId && item.expiresAt > Date.now()) : call.dropoff;
        if (!pickup || !dropoff) return fail('Chọn lại hai địa chỉ.', 'STALE_CONTEXT');
        call.pickup = pickup; call.dropoff = dropoff;
        call.confirmed = true; call.revision += 1;
        return snapshot(call);
      });
    },
    confirmOperatorRoute: role === 'operator' && confirmDemoHandoff ? async (handoffId, revision, key) => {
      let result: RideObject = {};
      confirmDemoHandoff(handoffId, callId => {
        result = once(key, JSON.stringify(['operatorRoute', handoffId, revision]), () => {
          const call = findCall(callId);
          current(call, revision);
          if (!call.pickup || !call.dropoff) return fail('Chọn hai địa chỉ trước.', 'ROUTE_NOT_CONFIRMED');
          if (!call.confirmed) { call.confirmed = true; call.revision += 1; }
          return snapshot(call);
        });
        return Number(result.context_revision);
      });
      return result;
    } : undefined,
    async updateBookingContext(callId, bookingFor, revision, key) {
      return once(key, JSON.stringify(['bookingContext', callId, bookingFor, revision]), () => {
        const call = findCall(callId);
        current(call, revision);
        if ([...bookings.values()].some((booking) => booking.call_session_id === callId)) {
          return fail('Đã có booking cho cuộc gọi.', 'BOOKING_ALREADY_CREATED');
        }
        if (call.bookingFor !== bookingFor) {
          call.bookingFor = bookingFor;
          call.pickup = null;
          call.dropoff = null;
          call.pickupCandidates = [];
          call.dropoffCandidates = [];
          call.confirmed = false;
          call.revision += 1;
        }
        return snapshot(call);
      });
    },
    async createQuote(callId, revision, key) {
      requireCallAccess(callId);
      const result = once(key, JSON.stringify(['quote', callId, revision]), () => {
        const call = findCall(callId); current(call, revision);
        if (!call.confirmed) return fail('Cần xác nhận hai địa chỉ.', 'ROUTE_NOT_CONFIRMED');
        if (store.scenario === 'no_vehicle') return fail('Không có xe demo phù hợp.', 'NO_VEHICLE');
        if (store.scenario === 'api_failure') throw new ApiError('Dịch vụ demo không khả dụng.', 503, 'TOOL_UNAVAILABLE');
        const quote: Quote = { id: id(), callId, revision, optionId: id(), expiresAt: Date.now() + (store.scenario === 'quote_expired' ? -1 : 300000) };
        quotes.set(quote.id, quote);
        if (!call.pickup || !call.dropoff) return fail('Cần xác nhận hai địa chỉ.', 'ROUTE_NOT_CONFIRMED');
        return { quote_id: quote.id, call_session_id: callId, context_revision: revision, status: 'READY',
          pickup: address(call.pickup), dropoff: address(call.dropoff), distance_m: 5200, duration_s: 900,
          created_at: new Date().toISOString(), expires_at: new Date(quote.expiresAt).toISOString(), data_origin: 'SIMULATED', booking_for: call.bookingFor,
          options: [{ option_id: quote.optionId, service_name: 'Xe 4 chỗ — demo', fare_vnd: 80000,
            fare_basis: 'PROJECT_DEMO', eta_s: 240, service_type_code: 'DEMO_CAR_4', vehicle_ready: true,
            rank: 1, pricing_policy_version: 'DEMO-HCM-v1', included_fee_labels: [], excluded_or_unknown_fee_labels: [] }] };
      });
      if (store.scenario === 'unknown_quote' && !store.lostQuoteResponse) {
        store.lostQuoteResponse = true;
        throw new ApiError('Mô phỏng mất phản hồi báo giá.');
      }
      return result;
    },
    async getQuote(quoteId) {
      const quote = quotes.get(quoteId);
      if (!quote) return fail('Không tìm thấy báo giá.', 'NOT_FOUND');
      requireCallAccess(quote.callId);
      const receipt = [...receipts.values()].find((entry) => entry.result.quote_id === quoteId && Array.isArray(entry.result.options));
      if (!receipt) return fail('Không tìm thấy báo giá.', 'NOT_FOUND');
      return { ...structuredClone(receipt.result), status: quote.expiresAt <= Date.now() ? 'EXPIRED' : 'READY' };
    },
    async createConfirmation(callId, quoteId, optionId, revision, key) {
      requireCallAccess(callId);
      const signature = JSON.stringify(['confirmation', callId, quoteId, optionId, revision]);
      const previous = receipts.get(receiptKey(key, signature));
      if (previous) {
        if (previous.signature !== signature) return fail('Khóa yêu cầu đã được dùng.', 'IDEMPOTENCY_CONFLICT');
        return structuredClone(previous.result);
      }
      const initialCall = findCall(callId); current(initialCall, revision, true);
      const summary = `${initialCall.pickup?.label} → ${initialCall.dropoff?.label}, xe demo, 80.000 đồng demo.${initialCall.bookingFor === 'OTHER' ? ' Đặt hộ người khác.' : ''} Bạn xác nhận đặt xe?`;
      const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(summary));
      const summaryHash = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
      return once(key, signature, () => {
        const call = findCall(callId); current(call, revision, true);
        const quote = quotes.get(quoteId);
        if (!quote || quote.callId !== callId || quote.optionId !== optionId || quote.revision !== revision || quote.expiresAt <= Date.now()) {
          return fail('Báo giá không còn hiệu lực.', 'QUOTE_EXPIRED');
        }
        const confirmation: Confirmation = { id: id(), quoteId, revision, hash: summaryHash, presented: false, status: 'PENDING' };
        confirmations.set(confirmation.id, confirmation);
        return { confirmation_request_id: confirmation.id, call_session_id: callId, quote_id: quoteId,
          selected_option_id: optionId, context_revision: revision, summary_hash: confirmation.hash, amount_vnd: 80000,
          idempotency_key: confirmation.id, fare_basis: 'PROJECT_DEMO', pricing_policy_version: 'DEMO-HCM-v1',
          summary_text: summary,
          expires_at: new Date(quote.expiresAt).toISOString(), status: 'PENDING' };
      });
    },
    async getConfirmation(confirmationId) {
      const confirmation = confirmations.get(confirmationId);
      if (!confirmation) return fail('Không tìm thấy xác nhận.', 'NOT_FOUND');
      const quote = quotes.get(confirmation.quoteId);
      if (!quote) return fail('Không tìm thấy báo giá.', 'NOT_FOUND');
      requireCallAccess(quote.callId);
      const receipt = [...receipts.values()].find((entry) => entry.result.confirmation_request_id === confirmationId && typeof entry.result.summary_text === 'string');
      if (!receipt) return fail('Không tìm thấy xác nhận.', 'NOT_FOUND');
      return { ...structuredClone(receipt.result), status: confirmation.status };
    },
    async recordPresentation(confirmationId, hash, revision, key) {
      requireCustomer();
      return once(key, JSON.stringify(['presentation', confirmationId, hash, revision]), () => {
        const confirmation = confirmations.get(confirmationId);
        if (!confirmation || confirmation.hash !== hash || confirmation.revision !== revision) return fail('Nội dung xác nhận đã thay đổi.', 'STALE_CONTEXT');
        const quote = quotes.get(confirmation.quoteId);
        if (!quote || quote.expiresAt <= Date.now()) return fail('Báo giá hết hạn.', 'QUOTE_EXPIRED');
        current(findCall(quote.callId), revision, true);
        confirmation.presented = true;
        return { event_id: id(), confirmation_request_id: confirmationId, summary_hash: hash, channel: 'SCREEN',
          completed: true, recorded_at: new Date().toISOString() };
      });
    },
    async createBooking(confirmationId, revision) {
      requireCustomer();
      if (store.scenario === 'booking_processing') await new Promise((resolve) => setTimeout(resolve, 2200));
      const result = once(confirmationId, JSON.stringify(['booking', confirmationId, revision]), () => {
        const confirmation = confirmations.get(confirmationId);
        const quote = confirmation && quotes.get(confirmation.quoteId);
        const call = quote && findCall(quote.callId);
        if (!confirmation?.presented || !quote || !call || !['ACTIVE', 'HUMAN_ACTIVE'].includes(call.status) || quote.expiresAt <= Date.now() || call.revision !== revision || confirmation.revision !== revision) {
          return fail('Xác nhận hoặc báo giá không còn hiệu lực.', 'QUOTE_EXPIRED');
        }
        if ([...bookings.values()].some((existing) => existing.call_session_id === call.id &&
            (existing.status === 'PENDING_DISPATCH' || existing.status === 'CONFIRMED'))) {
          return fail('Đã có booking cho cuộc gọi.', 'BOOKING_ALREADY_CREATED');
        }
        const now = new Date().toISOString();
        if (!call.pickup || !call.dropoff) return fail('Cần xác nhận hai địa chỉ.', 'ROUTE_NOT_CONFIRMED');
        const booking: RideObject = { kind: 'BOOKING', booking_id: id(), booking_code: `GSM-DEMO-${id().slice(0, 8).toUpperCase()}`,
          call_session_id: call.id, quote_id: quote.id, selected_option_id: quote.optionId,
          confirmation_request_id: confirmationId, status: 'PENDING_DISPATCH', fare_vnd: 80000, fare_basis: 'PROJECT_DEMO', pricing_policy_version: 'DEMO-HCM-v1',
          pickup: address(call.pickup), dropoff: address(call.dropoff), service_name: 'Xe 4 chỗ — demo', booking_for: call.bookingFor,
          dispatch_mode: 'SIMULATED', dispatch_snapshot: null, failure_code: null, created_at: now, updated_at: now };
        bookings.set(String(booking.booking_id), booking);
        confirmation.status = 'CONFIRMED';
        return booking;
      });
      if (store.scenario === 'unknown_booking' && !store.lostBookingResponse) {
        store.lostBookingResponse = true;
        throw new ApiError('Mô phỏng mất phản hồi.');
      }
      if (store.scenario === 'booking_processing') return this.getBooking(String(result.booking_id));
      return result;
    },
    async getBooking(bookingId) {
      const booking = bookings.get(bookingId);
      if (!booking) return fail('Không tìm thấy booking.', 'NOT_FOUND');
      requireCallAccess(String(booking.call_session_id));
      if (booking.status === 'PENDING_DISPATCH') {
        booking.status = 'CONFIRMED';
        booking.dispatch_snapshot = { accepted_at: new Date().toISOString(), vehicle_ref: 'demo-vehicle',
          vehicle_label: 'Xe demo', driver_display_name: 'Tài xế demo', eta_s: 240, provider: 'SIMULATOR' };
        booking.updated_at = new Date().toISOString();
        booking.cancellation_deadline = new Date(Date.now() + 180_000).toISOString();
      }
      return recordCancellationClock({ ...structuredClone(booking), cancellation_checked_at: new Date().toISOString() });
    },
    async cancelBooking(bookingId) {
      requireCustomer();
      const booking = bookings.get(bookingId);
      if (!booking) return fail('Không tìm thấy chuyến.', 'NOT_FOUND');
      requireCallAccess(String(booking.call_session_id));
      if (booking.status === 'CANCELLED') return this.getBooking(bookingId);
      if (booking.status !== 'CONFIRMED') return fail('Chuyến không thể hủy.', 'BOOKING_NOT_CANCELLABLE');
      if (Date.now() >= Date.parse(String(booking.cancellation_deadline))) return fail('Đã hết hạn hủy chuyến.', 'BOOKING_CANCELLATION_EXPIRED');
      booking.status = 'CANCELLED';
      booking.cancelled_at = booking.updated_at = new Date().toISOString();
      booking.cancellation_deadline = null;
      return this.getBooking(bookingId);
    },
    async listBookings(_cursor, filters) {
      requireCustomer();
      const items = [...bookings.values()].filter((booking) =>
        (!filters?.status || booking.status === filters.status) &&
        (!filters?.code || publicBookingCode(booking.booking_code).toUpperCase() === publicBookingCode(filters.code).toUpperCase()));
      return { items: structuredClone(items), next_cursor: null, has_more: false };
    },
    async rebook(bookingId, callId, revision, key) {
      requireCustomer();
      return once(key, JSON.stringify(['rebook', bookingId, callId, revision]), () => {
        const booking = bookings.get(bookingId); const call = findCall(callId); current(call, revision);
        if (!booking) return fail('Không tìm thấy booking.', 'NOT_FOUND');
        const pickup = booking.pickup as { display_address?: unknown }; const dropoff = booking.dropoff as { display_address?: unknown };
        if (typeof pickup?.display_address !== 'string' || typeof dropoff?.display_address !== 'string') return fail('Không có địa chỉ.', 'INVALID_ADDRESS');
        call.pickup = { id: id(), label: pickup.display_address, setId: id(), expiresAt: 0 };
        call.dropoff = { id: id(), label: dropoff.display_address, setId: id(), expiresAt: 0 };
        call.pickupCandidates = []; call.dropoffCandidates = [];
        call.confirmed = false; call.revision += 1;
        return snapshot(call);
      });
    },
    async getOperation(key, operation) {
      const receipt = receipts.get(`${role}:${operation}:${key}`);
      if (!receipt) {
        const other = lookupOtherOperation?.(key, operation);
        if (other) return other;
        throw new ApiError('Không tìm thấy yêu cầu.', 404, 'NOT_FOUND');
      }
      const relatedCall = receipt.result.call_session_id;
      if (role === 'operator' && (typeof relatedCall !== 'string' || !canReadOperatorCall?.(relatedCall))) throw new ApiError('Không có quyền.', 403);
      const resourceId = receipt.result.booking_id ?? receipt.result.quote_id ?? receipt.result.call_session_id ?? null;
      const resourceType = receipt.result.booking_id ? 'BOOKING' : receipt.result.quote_id ? 'QUOTE' : receipt.result.call_session_id ? 'CALL' : null;
      return { kind: 'OPERATION', status: 'SUCCEEDED', idempotency_key: key, operation,
        resource_type: resourceType, resource_id: resourceId, resource_url: null,
        original_http_status: null, retry_after_s: 0 };
    },
  };
}
