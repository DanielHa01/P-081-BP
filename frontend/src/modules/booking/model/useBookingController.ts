import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from 'react';
import { ApiError } from '@/shared/api';
import { useRideDeadlineMemory, useRideGateway } from '../api/RideProvider';
import type { AddressSlot, AddressSuggestion, DemoIntent, DraftChange, RideObject } from '../api/ride.gateway';
import { usePendingStatus, type BookingRecovery } from '@/shared/lib/PendingProvider';
import type { ServiceOption } from './service-option';
import { transferRideDeadline, useRideDeadline } from './ride-deadline';
import { useBoundedPolling } from './useBoundedPolling';
import { addressFailureMessage, classifyBookingError } from './booking-errors';
import { defaultPositionPolicy, findPickupPosition, getPickupPositionPolicy, pickupCallForReload, positionMessage, reusablePosition } from './pickup-position';

export type Candidate = { candidate_id: string; label: string; address?: { place_ref?: string; display_address?: unknown; source?: string; location?: { lat?: unknown; lng?: unknown } } };
type PendingCommand = { operation: string; key: string; run: () => Promise<RideObject>; apply: (result: RideObject) => Promise<void> | void; mayRetry?: () => boolean };
type TaskOptions = { background?: boolean; addressEditing?: boolean; addressSlot?: AddressSlot; routeQuote?: boolean };
export type RouteQuoteIssue = { title: string; description: string; icon: 'car' | 'route' | 'refresh' | 'clock'; retryLabel?: string };
const slotName = (slot: AddressSlot) => slot === 'PICKUP' ? 'pickup' : 'dropoff';
type AddressJob = { callId: string; slot: AddressSlot; version: number } & (
  { kind: 'search'; query: string; choice?: AddressSuggestion; suggestionRevision: number } |
  { kind: 'select'; candidate: Candidate }
);

function gpsPreference(actorId?: string, value?: 'prompted' | 'skipped') {
  if (!actorId) return null;
  const key = `gsm08:pickup-permission:${actorId}`;
  try {
    if (value) sessionStorage.setItem(key, value);
    return sessionStorage.getItem(key);
  } catch { return null; }
}

export function stringField(value: RideObject, field: string): string {
  if (typeof value[field] !== 'string' || !value[field]) throw new Error('Phản hồi thiếu thông tin bắt buộc.');
  return value[field] as string;
}
function numberField(value: RideObject, field: string): number {
  if (typeof value[field] !== 'number' || !Number.isSafeInteger(value[field])) throw new Error('Phản hồi thiếu phiên bản trạng thái.');
  return value[field] as number;
}
function quoteResult(value: RideObject, callId: string, revision: number): RideObject {
  stringField(value, 'quote_id');
  if (!['READY', 'EXPIRED'].includes(String(value.status)) || value.call_session_id !== callId || value.context_revision !== revision ||
      typeof value.expires_at !== 'string' || !Number.isFinite(Date.parse(value.expires_at)) ||
      !Array.isArray(value.options) || value.options.length < 1 || value.options.length > 4 || value.options.some((option: unknown) =>
        !option || typeof option !== 'object' || !('option_id' in option) || typeof option.option_id !== 'string' ||
        !('service_name' in option) || typeof option.service_name !== 'string' || !('fare_vnd' in option) ||
        !Number.isSafeInteger(option.fare_vnd) || (option.fare_vnd as number) < 0 || !('eta_s' in option) ||
        !Number.isSafeInteger(option.eta_s) || (option.eta_s as number) < 0 || !('vehicle_ready' in option) ||
        typeof option.vehicle_ready !== 'boolean' || !('fare_basis' in option) ||
        !['PROJECT_DEMO', 'PUBLIC_REFERENCE_ESTIMATE'].includes(String(option.fare_basis)))) throw new Error('Invalid quote');
  return value;
}
function isCurrentConfirmation(value: RideObject, id: string, callId: string, quoteId: string, revision: number): boolean {
  return value.status === 'PENDING' && value.confirmation_request_id === id && value.idempotency_key === id &&
    value.call_session_id === callId && value.quote_id === quoteId && value.context_revision === revision &&
    typeof value.selected_option_id === 'string' && typeof value.summary_text === 'string' &&
    typeof value.summary_hash === 'string' && /^[a-f0-9]{64}$/.test(value.summary_hash) &&
    typeof value.expires_at === 'string' && Number.isFinite(Date.parse(value.expires_at));
}
function bookingResult(value: RideObject): RideObject {
  if (value.kind !== 'BOOKING') throw new Error('Invalid booking result');
  stringField(value, 'booking_id'); stringField(value, 'booking_code');
  if (!['PENDING_DISPATCH', 'CONFIRMED', 'NO_VEHICLE', 'FAILED', 'CANCELLED'].includes(String(value.status)) ||
      !Number.isSafeInteger(value.fare_vnd) || (value.fare_vnd as number) < 0 || value.dispatch_mode !== 'SIMULATED') throw new Error('Invalid booking status');
  if (value.status === 'CONFIRMED' && (!value.dispatch_snapshot || typeof value.dispatch_snapshot !== 'object' ||
      !('provider' in value.dispatch_snapshot) || value.dispatch_snapshot.provider !== 'SIMULATOR')) {
    throw new Error('Missing dispatch confirmation');
  }
  return value;
}

export function routeAddress(call: RideObject | undefined, slot: 'pickup' | 'dropoff'): unknown {
  const snapshot = call?.state_snapshot;
  if (!snapshot || typeof snapshot !== 'object' || !('route' in snapshot) || !snapshot.route || typeof snapshot.route !== 'object') return null;
  return (snapshot.route as RideObject)[slot];
}
export function rebookAddress(call: RideObject | undefined, slot: 'pickup' | 'dropoff'): string {
  const address = routeAddress(call, slot);
  return address && typeof address === 'object' && 'display_address' in address && typeof address.display_address === 'string' ? address.display_address : '';
}
function selectedCandidate(call: RideObject, slot: 'pickup' | 'dropoff', candidates: Candidate[]) {
  const address = routeAddress(call, slot);
  return address && typeof address === 'object' && 'place_ref' in address
    ? candidates.find((item) => item.address?.place_ref === address.place_ref)?.candidate_id ?? '' : '';
}
function snapshotCandidates(call: RideObject, slot: 'pickup' | 'dropoff'): Candidate[] {
  const state = call.state_snapshot;
  if (!state || typeof state !== 'object' || !('candidate_sets' in state) || !state.candidate_sets || typeof state.candidate_sets !== 'object') return [];
  const set = (state.candidate_sets as RideObject)[slot];
  if (!set || typeof set !== 'object' || !('candidates' in set) || !Array.isArray(set.candidates)) return [];
  return set.candidates.filter((item): item is Candidate => item && typeof item === 'object' && typeof item.candidate_id === 'string' && typeof item.label === 'string');
}

export type CallStartRequest = { id: number; support: boolean };
export type VoiceLocationRequest = { callId: string; revision: number; audioEpoch: number; isCurrent: () => boolean };

export function useBookingController({ demo, actorId, recovery, initialCallId, openPlannerOnStart = false, suspended = false, onSupport, onCall, onPendingChange, onDecisionChange, onFixture, onAddressWarning, startRequest, voiceLocationRequest }: { demo: boolean; actorId?: string; recovery?: BookingRecovery; initialCallId?: string; openPlannerOnStart?: boolean; suspended?: boolean; onSupport?: (callId: string, revision: number) => Promise<void>; onCall?: (callId: string | null, status?: string) => void; onPendingChange?: (pending: boolean) => void; onDecisionChange?: (active: boolean) => void; onFixture?: (event: { id: string; text: string }) => void; onAddressWarning?: (message: string) => void; startRequest?: CallStartRequest; voiceLocationRequest?: VoiceLocationRequest | null }) {
  const gateway = useRideGateway();
  const deadlineMemory = useRideDeadlineMemory();
  const pendingContext = usePendingStatus();
  const [call, setCall] = useState<RideObject | null>(null);
  const [pickup, setPickup] = useState('');
  const [dropoff, setDropoff] = useState('');
  const [pickupCandidates, setPickupCandidates] = useState<Candidate[]>([]);
  const [dropoffCandidates, setDropoffCandidates] = useState<Candidate[]>([]);
  const [pickupId, setPickupId] = useState('');
  const [dropoffId, setDropoffId] = useState('');
  const [quote, setQuote] = useState<RideObject | null>(null);
  const [selectedOption, setSelectedOption] = useState('');
  const [confirmation, setConfirmation] = useState<RideObject | null>(() => recovery ? { confirmation_request_id: recovery.confirmationId, context_revision: recovery.revision } : null);
  const quoteDeadline = useRideDeadline(quote, 'quote_id', deadlineMemory);
  const consentDeadline = useRideDeadline(confirmation, 'confirmation_request_id', deadlineMemory);
  const [presented, setPresented] = useState(!!recovery);
  const [booking, setBooking] = useState<RideObject | null>(null);
  const [unknown, setUnknown] = useState(!!recovery);
  const [pendingCommand, setPendingCommand] = useState<PendingCommand | null>(null);
  const [canRetryCommand, setCanRetryCommand] = useState(false);
  const [canReplay, setCanReplay] = useState(false);
  const [busy, setBusy] = useState(false);
  const [addressEditing, setAddressEditing] = useState(false);
  const [resolvingAddress, setResolvingAddress] = useState<AddressSlot>();
  const [postingBooking, setPostingBooking] = useState(false);
  const [newBookingId, setNewBookingId] = useState<string | null>(null);
  const [observedBookingId, setObservedBookingId] = useState<string | null>(null);
  const [restoreVersion, setRestoreVersion] = useState(0);
  const [manualOpen, setManualOpen] = useState(openPlannerOnStart);
  const [copied, setCopied] = useState(false);
  const [demoIntent, setDemoIntent] = useState<DemoIntent | null>(null);
  const presentationAttempt = useRef('');
  const handledStart = useRef(0);
  const lock = useRef(false);
  const consentReadVersion = useRef(0);
  const loadedCallId = useRef<string | null>(null);
  const stopDuringReconciliation = useRef<string | null>(null);
  const recoveryRef = useRef(recovery);
  const onCallRef = useRef(onCall);
  const loadVersion = useRef(0);
  const locationEpoch = useRef(0);
  const preparedPosition = useRef<GeolocationPosition | null>(null);
  const positionRequested = useRef<string | null>(null);
  const lastLocationSelection = useRef<{ callId: string; address: string; position: GeolocationPosition } | null>(null);
  const autoLocationAttempted = useRef(false);
  const lastLocationLookup = useRef<string | null>(null);
  const locationFlight = useRef<AbortController | null>(null);
  const handledVoiceLocation = useRef<VoiceLocationRequest | null>(null);
  const positionPolicy = useRef(defaultPositionPolicy);
  const permissionStatus = useRef<PermissionStatus | undefined>(undefined);
  const [canStartLocationCall, setCanStartLocationCall] = useState(false);
  const [locationPermission, setLocationPermission] = useState<PermissionState | null>(null);
  const [locationOfferSkipped, setLocationOfferSkipped] = useState(() => gpsPreference(actorId) === 'skipped');
  useLayoutEffect(() => () => {
    locationEpoch.current += 1; consentReadVersion.current += 1;
    locationFlight.current?.abort(); locationFlight.current = null;
    preparedPosition.current = null;
  }, []);
  useEffect(() => {
    if (!actorId || !gateway.suggestPickupLocation || !window.isSecureContext || !navigator.geolocation || !navigator.permissions) return;
    let active = true;
    let status: PermissionStatus | undefined;
    const update = () => { if (status) setLocationPermission(status.state); };
    void navigator.permissions.query({ name: 'geolocation' }).then((result) => {
      if (!active) return;
      permissionStatus.current = status = result;
      status.addEventListener('change', update);
      update();
    }).catch(() => { /* The explicit button still uses native geolocation. */ });
    return () => {
      active = false;
      status?.removeEventListener('change', update);
      permissionStatus.current = undefined;
    };
  }, [actorId, gateway]);
  useEffect(() => {
    if (!actorId || demo || !gateway.suggestPickupLocation || !window.isSecureContext || !navigator.geolocation) return;
    const controller = new AbortController();
    void getPickupPositionPolicy(controller.signal).then(({ policy, canStartCall }) => {
      if (controller.signal.aborted) return;
      positionPolicy.current = policy;
      setCanStartLocationCall(canStartCall);
    }).catch(() => { /* The backend still enforces the location policy. */ });
    return () => controller.abort();
  }, [actorId, demo, gateway]);
  const edited = useRef({ pickup: false, dropoff: false });
  const addressGeneration = useRef({ pickup: 0, dropoff: 0 });
  const [addressJobs, setAddressJobs] = useState<AddressJob[]>([]);
  const [clearJobs, setClearJobs] = useState<Partial<Record<AddressSlot, string>>>({});
  const activeAddress = useRef<AddressJob | null>(null);
  const addressPending = addressJobs.length > 0 || !!clearJobs.PICKUP || !!clearJobs.DROPOFF;
  const [locating, setLocating] = useState(false);
  const [openingLocationCall, setOpeningLocationCall] = useState(false);
  const [findingLocation, setFindingLocation] = useState(false);
  const [locationMessage, setLocationMessage] = useState('');
  const [locationDraft, setLocationDraft] = useState<{ lat: number; lng: number } | null>(null);
  const forgetBooking = pendingContext?.forgetBooking;
  useEffect(() => { recoveryRef.current = recovery; }, [recovery]);
  useEffect(() => { onCallRef.current = onCall; }, [onCall]);
  const [message, setMessage] = useState('');
  const [routeQuoteIssue, setRouteQuoteIssue] = useState<RouteQuoteIssue | null>(null);
  const [addressIssue, setAddressIssue] = useState<{ slot: AddressSlot; message: string } | null>(null);
  const [failureKind, setFailureKind] = useState<'NO_VEHICLE' | null>(null);
  useEffect(() => { onPendingChange?.(unknown || !!pendingCommand); }, [unknown, pendingCommand, onPendingChange]);
  useEffect(() => { onDecisionChange?.(!!quote || !!confirmation || !!booking || unknown || failureKind === 'NO_VEHICLE'); }, [quote, confirmation, booking, unknown, failureKind, onDecisionChange]);
  useEffect(() => {
    if (suspended && !unknown && !booking && (quote || confirmation)) {
      consentReadVersion.current += 1;
      setQuote(null); setConfirmation(null); setPresented(false);
    }
  }, [suspended, unknown, booking, quote, confirmation]);
  const resetCancelledTrip = useEffectEvent(resetTrip);
  useEffect(() => {
    if (!initialCallId || loadedCallId.current === initialCallId) return;
    let active = true;
    const version = ++loadVersion.current;
    consentReadVersion.current += 1;
    lock.current = true; setBusy(true);
    async function restore() {
      try {
        const result = await gateway.getCall(initialCallId!);
        if (stringField(result, 'call_session_id') !== initialCallId) throw new Error('Call mismatch');
        numberField(result, 'context_revision');
        if (!active) return;
        const snapshot = result.state_snapshot;
        if (result.status === 'ENDED' && !recoveryRef.current && snapshot && typeof snapshot === 'object' &&
            'current_booking_id' in snapshot && !snapshot.current_booking_id) {
          pickupCallForReload(actorId, null);
          onCallRef.current?.(null);
          return;
        }
        loadedCallId.current = initialCallId!; setCall(result); onCallRef.current?.(initialCallId!, typeof result.status === 'string' ? result.status : undefined);
        setPickup(rebookAddress(result, 'pickup')); setDropoff(rebookAddress(result, 'dropoff'));
        if (!snapshot || typeof snapshot !== 'object' || Array.isArray(snapshot)) return;
        const state = snapshot as RideObject;
        const sets = state.candidate_sets;
        if (sets && typeof sets === 'object' && !Array.isArray(sets)) {
          for (const slot of ['pickup', 'dropoff'] as const) {
            const set = (sets as RideObject)[slot];
            if (!set || typeof set !== 'object' || !('candidates' in set) || !Array.isArray(set.candidates)) continue;
            const values = set.candidates.filter((item): item is Candidate => item && typeof item === 'object' && typeof item.candidate_id === 'string' && typeof item.label === 'string');
            if (slot === 'pickup') { setPickupCandidates(values); setPickupId(selectedCandidate(result, slot, values)); }
            else { setDropoffCandidates(values); setDropoffId(selectedCandidate(result, slot, values)); }
          }
        }
        if (typeof state.current_booking_id === 'string') {
          const restoredBooking = bookingResult(await gateway.getBooking(state.current_booking_id));
          if (active && restoredBooking.call_session_id === initialCallId) {
            const pending = recoveryRef.current;
            if (restoredBooking.status === 'CANCELLED' && !['WAITING_HUMAN', 'HUMAN_ACTIVE'].includes(String(result.status)) &&
                (!pending || pending.confirmationId === restoredBooking.confirmation_request_id)) {
              resetCancelledTrip();
              return;
            }
            setBooking(restoredBooking);
            if (recoveryRef.current && restoredBooking.confirmation_request_id === recoveryRef.current.confirmationId) {
              setUnknown(false); forgetBooking?.(recoveryRef.current.actorId);
            }
          }
          return;
        }
        if (result.status === 'HUMAN_ACTIVE') return;
        const quoteId = state.current_quote_id;
        if (typeof quoteId !== 'string') return;
        const restoredRevision = numberField(result, 'context_revision');
        const confirmationId = state.current_confirmation_request_id;
        if (typeof confirmationId === 'string') {
          const restored = await gateway.getConfirmation(confirmationId).catch(() => null);
          if (!active) return;
          if (restored && isCurrentConfirmation(restored, confirmationId, initialCallId!, quoteId, restoredRevision)) {
            setConfirmation(restored); setPresented(false);
            setSelectedOption(String(restored.selected_option_id));
          }
        }
        const restoredQuote = await gateway.getQuote(quoteId);
        if (active && ['READY', 'EXPIRED'].includes(String(restoredQuote.status)) && restoredQuote.quote_id === quoteId) {
          setQuote(quoteResult(restoredQuote, initialCallId!, restoredRevision));
        }
      } catch (error) {
        if (!active) return;
        if (!recoveryRef.current && error instanceof ApiError && error.status === 404 && loadedCallId.current !== initialCallId) {
          onCallRef.current?.(null);
        } else setMessage('Không thể tải đầy đủ trạng thái cuộc gọi. Vui lòng kiểm tra lại.');
      }
      finally { if (active && loadVersion.current === version) { lock.current = false; setBusy(false); } }
    }
    void restore();
    return () => { active = false; };
  }, [actorId, gateway, initialCallId, forgetBooking, restoreVersion]);
  const callId = call ? stringField(call, 'call_session_id') : recovery?.callId ?? '';
  const revision = call ? numberField(call, 'context_revision') : recovery?.revision ?? 0;
  const snapshot = call?.state_snapshot;
  const bookingFor: 'SELF' | 'OTHER' = snapshot && typeof snapshot === 'object' && 'booking_for' in snapshot && snapshot.booking_for === 'OTHER' ? 'OTHER' : 'SELF';
  const fallback = snapshot && typeof snapshot === 'object' && 'fallback' in snapshot ? snapshot.fallback : null;
  const manualAllowed = !!fallback && typeof fallback === 'object' && 'manual_input_allowed' in fallback && fallback.manual_input_allowed === true;
  const locationPolicy = fallback && typeof fallback === 'object' && 'manual_input_policy' in fallback ? fallback.manual_input_policy : null;
  const automaticLocationSave = callId
    ? locationPolicy === 'NONVOICE_PILOT' || (locationPolicy === 'VOICE_FIRST' && canStartLocationCall)
    : canStartLocationCall;
  const options = Array.isArray(quote?.options) ? quote.options.filter((value): value is ServiceOption =>
    !!value && typeof value === 'object' && typeof value.option_id === 'string' && typeof value.service_name === 'string' &&
    typeof value.fare_vnd === 'number' && typeof value.eta_s === 'number' && typeof value.vehicle_ready === 'boolean') : [];
  const pickupContext = JSON.stringify(routeAddress(call ?? undefined, 'pickup'));
  const callStatus = call?.status;
  const voicePickupCandidates = locationPolicy === 'VOICE_FIRST' && pickupCandidates.length > 0;
  const locationOwner = useRef({ actorId, initialCallId, callId, suspended, callStatus, bookingFor, pickupContext, revision, manualAllowed, automaticLocationSave, voicePickupCandidates });
  useLayoutEffect(() => {
    const previous = locationOwner.current;
    const ownPickup = lastLocationSelection.current?.callId === callId && lastLocationSelection.current.address === pickupContext;
    if (previous.actorId !== actorId || (initialCallId && initialCallId !== previous.initialCallId && initialCallId !== callId) ||
        (previous.callId && (previous.callId !== callId || previous.callStatus !== callStatus)) ||
        previous.suspended !== suspended || previous.bookingFor !== bookingFor || (previous.pickupContext !== pickupContext && !ownPickup)) clearLocation();
    locationOwner.current = { actorId, initialCallId, callId, suspended, callStatus, bookingFor, pickupContext, revision, manualAllowed, automaticLocationSave, voicePickupCandidates };
  }, [actorId, initialCallId, callId, suspended, callStatus, bookingFor, pickupContext, revision, manualAllowed, automaticLocationSave, voicePickupCandidates]);

  async function perform(action: () => Promise<void>, allowSuspended = false, isCurrent: () => boolean = () => true, task: TaskOptions = {}) {
    if (lock.current || (suspended && !allowSuspended) || pendingCommand) return;
    consentReadVersion.current += 1;
    lock.current = true; setBusy(true); setAddressEditing(!!task.addressEditing);
    const addressSlot = task.addressSlot;
    setResolvingAddress(addressSlot);
    const inputVersion = addressSlot && addressGeneration.current[slotName(addressSlot)];
    if (!task.background) { setMessage(''); setFailureKind(null); setRouteQuoteIssue(null); }
    if (addressSlot) setAddressIssue((issue) => issue?.slot === addressSlot ? null : issue);
    try { await action(); } catch (error) {
      if (!isCurrent() || task.background) return;
      const kind = classifyBookingError(error);
      if (task.routeQuote && error instanceof ApiError) {
        const code = error.code;
        if (kind === 'NO_VEHICLE') {
          setRouteQuoteIssue({ title: 'Không tìm được xe', description: 'Hiện chưa có xe phù hợp với hành trình này.', icon: 'car', retryLabel: 'Tìm xe lại' });
          return;
        }
        if (kind === 'QUOTE_EXPIRED') {
          setRouteQuoteIssue({ title: 'Báo giá đã hết hạn', icon: 'clock',
            description: 'Bác cần lấy báo giá mới để tiếp tục.', retryLabel: 'Lấy báo giá mới' });
          return;
        }
        if (code === 'LOCATION_UNVERIFIED') {
          setRouteQuoteIssue({ title: 'Chưa xác minh được vị trí', icon: 'route',
            description: 'Hãy chọn địa chỉ cụ thể hơn cho điểm đón hoặc điểm đến.' });
          return;
        }
        if (code === 'OUTSIDE_VIETNAM' || code === 'OUTSIDE_SERVICE_AREA') {
          const area = code === 'OUTSIDE_VIETNAM' ? 'Việt Nam' : 'vùng phục vụ';
          setRouteQuoteIssue({ title: `Địa chỉ nằm ngoài ${area}`, icon: 'route',
            description: `Điểm đón hoặc điểm đến nằm ngoài ${area}. Hãy chọn địa chỉ khác.` });
          return;
        }
        if (code === 'NO_ROUTE') {
          setRouteQuoteIssue({ title: 'Chưa tìm được tuyến', icon: 'route',
            description: 'Bác hãy chọn điểm đón hoặc điểm đến khác để xem giá.' });
          return;
        }
        if (code?.startsWith('PROVIDER_') || code === 'TOOL_UNAVAILABLE') {
          setRouteQuoteIssue({ title: 'Chưa lấy được giá', icon: 'refresh',
            description: 'Dịch vụ tính giá đang gián đoạn. Hai địa chỉ đã chọn được giữ lại.', retryLabel: 'Thử lấy giá lại' });
          return;
        }
      }
      const issue = (message: string) => {
        if (!addressSlot) setMessage(message);
        else if (inputVersion === addressGeneration.current[slotName(addressSlot)]) setAddressIssue({ slot: addressSlot, message });
      };
      if (addressSlot) {
        const addressMessage = addressFailureMessage(error, addressSlot === 'PICKUP' ? 'Điểm đón' : 'Điểm đến') ??
          'Chưa thể lưu địa chỉ. Hãy tìm và chọn lại.';
        if (inputVersion === addressGeneration.current[slotName(addressSlot)]) {
          issue(addressMessage);
          onAddressWarning?.(addressMessage);
        }
        if (error instanceof ApiError && (error.recoveryAction === 'REFRESH_SESSION' || error.code === 'STALE_CONTEXT')) {
          await refreshCall().catch(() => {});
        }
      }
      else if (error instanceof ApiError && error.code === 'LOCATION_INVALID') issue('Vị trí chưa dùng được. Hãy tìm điểm đón bằng địa chỉ.');
      else if (error instanceof ApiError && error.code === 'OUTSIDE_VIETNAM') issue('Điểm đón hoặc điểm đến nằm ngoài Việt Nam.');
      else if (error instanceof ApiError && error.code === 'LOCATION_UNVERIFIED') issue('Chưa xác minh được vị trí. Hãy chọn một địa chỉ cụ thể hơn.');
      else if (error instanceof ApiError && error.code === 'OUTSIDE_SERVICE_AREA') {
        issue('Điểm đón hoặc điểm đến nằm ngoài vùng phục vụ.');
      }
      else if (error instanceof ApiError && error.code === 'NO_ROUTE') issue('Không tìm thấy tuyến giữa hai điểm đã chọn. Hãy thử một điểm đón hoặc điểm đến khác.');
      else if (error instanceof ApiError && (error.code?.startsWith('PROVIDER_') || error.code === 'TOOL_UNAVAILABLE')) {
        issue('Dịch vụ định tuyến chưa sẵn sàng để tính giá. Hãy thử lại hoặc gặp nhân viên.');
      }
      else if (error instanceof ApiError && error.code === 'CANDIDATE_INVALID') issue('Địa chỉ đã hết hạn. Hãy tìm lại địa chỉ rồi chọn kết quả.');
      else if (kind === 'NO_VEHICLE') { setFailureKind('NO_VEHICLE'); setMessage('Không có xe phù hợp. Vui lòng bắt đầu yêu cầu mới.'); }
      else if (kind === 'QUOTE_EXPIRED') { invalidate(); setMessage('Báo giá hết hạn. Vui lòng lấy giá mới.'); }
      else if (kind === 'REJECTED') {
        issue('Yêu cầu bị từ chối. Kiểm tra thông tin và thử lại.');
      } else {
        issue('Không thể kiểm tra yêu cầu. Vui lòng thử lại.');
      }
    }
    finally { lock.current = false; setBusy(false); setAddressEditing(false); setResolvingAddress(undefined); }
  }
  function clearQuote() { setQuote(null); setSelectedOption(''); setConfirmation(null); setPresented(false); }
  function invalidate() { consentReadVersion.current += 1; clearQuote(); }
  function clearLocation() {
    locationEpoch.current += 1;
    locationFlight.current?.abort();
    lastLocationLookup.current = null;
    preparedPosition.current = null;
    positionRequested.current = null;
    lastLocationSelection.current = null;
    setLocating(false); setFindingLocation(false); setOpeningLocationCall(false);
    setLocationDraft(null); setLocationMessage('');
  }
  function dismissLocationOffer() {
    if (locationFlight.current) clearLocation();
    autoLocationAttempted.current = true;
    gpsPreference(actorId, 'skipped');
    setLocationOfferSkipped(true);
  }
  function performAddress(action: () => Promise<void>, addressSlot?: AddressSlot) {
    return perform(action, false, undefined, { addressEditing: true, addressSlot });
  }
  async function syncCall() {
    if (!confirmation || !presented) {
      return perform(async () => { await refreshCall(); }, true, undefined, { background: true, addressEditing: true });
    }
    if (lock.current || pendingCommand) return;
    // A poll cannot disable a CTA whose SCREEN proof already exists. Mutations and newer reads supersede it.
    const version = ++consentReadVersion.current;
    await refreshCall(() => consentReadVersion.current === version).catch(() => {});
  }
  function changeAddress(slot: AddressSlot, value: string) {
    const name = slotName(slot);
    addressGeneration.current[name] += 1;
    setAddressJobs(jobs => jobs.filter(job => job.slot !== slot));
    if (callId && gateway.updateRouteDraft && (routeAddress(call ?? undefined, name) || activeAddress.current?.slot === slot)) {
      setClearJobs(jobs => ({ ...jobs, [slot]: callId }));
    }
    setAddressIssue((issue) => issue?.slot === slot ? null : issue);
    if (slot === 'PICKUP') {
      edited.current.pickup = true; setPickup(value); setPickupId(''); setPickupCandidates([]);
      clearLocation();
    } else {
      edited.current.dropoff = true; setDropoff(value); setDropoffId(''); setDropoffCandidates([]);
    }
    invalidate();
  }
  function applyDraft(result: RideObject) {
    const pickups = snapshotCandidates(result, 'pickup');
    const dropoffs = snapshotCandidates(result, 'dropoff');
    if (!edited.current.pickup) {
      setPickup(rebookAddress(result, 'pickup')); setPickupCandidates(pickups);
      setPickupId((id) => selectedCandidate(result, 'pickup', pickups) || (pickups.some((candidate) => candidate.candidate_id === id) ? id : ''));
    }
    if (!edited.current.dropoff) {
      setDropoff(rebookAddress(result, 'dropoff')); setDropoffCandidates(dropoffs);
      setDropoffId((id) => selectedCandidate(result, 'dropoff', dropoffs) || (dropoffs.some((candidate) => candidate.candidate_id === id) ? id : ''));
    }
    setCall(result);
  }
  async function runCommand(command: PendingCommand) {
    try {
      const result = await command.run();
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== command.key || result.operation !== command.operation) throw new Error('Operation mismatch');
        setPendingCommand(command); setMessage('Yêu cầu đang xử lý. Hãy kiểm tra trạng thái.'); return;
      }
      setPendingCommand(null); setCanRetryCommand(false); setMessage('');
      await command.apply(result);
    } catch (error) {
      const addressOrFare = ['SEARCH_ADDRESS', 'CONFIRM_ROUTE', 'CREATE_QUOTE'].includes(command.operation);
      if (error instanceof ApiError && ((error.status && error.status >= 400 && error.status < 500) ||
          error.code?.startsWith('PROVIDER_') || (addressOrFare && error.code === 'TOOL_UNAVAILABLE'))) throw error;
      setPendingCommand(command); setMessage('Chưa xác định được kết quả yêu cầu. Hãy kiểm tra trạng thái.');
    }
  }
  async function checkCommand() {
    if (!pendingCommand || lock.current) return;
    lock.current = true; setBusy(true);
    try {
      const result = await gateway.getOperation(pendingCommand.key, pendingCommand.operation);
      if (result.status === 'SUCCEEDED') {
        await runCommand(pendingCommand);
      } else if (result.status === 'FAILED') {
        setPendingCommand(null); setMessage('Yêu cầu đã thất bại. Vui lòng bắt đầu lại.');
      } else setMessage('Yêu cầu vẫn đang xử lý.');
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        if (pendingCommand.mayRetry?.() === false) {
          setPendingCommand(null); setCanRetryCommand(false); setMessage('Điểm đón đã thay đổi.');
        } else {
          setCanRetryCommand(true); setMessage('Chưa tìm thấy yêu cầu. Có thể gửi lại cùng mã.');
        }
      } else setMessage('Không thể kiểm tra trạng thái yêu cầu.');
    } finally { lock.current = false; setBusy(false); }
  }
  async function retryCommand() {
    if (!pendingCommand || lock.current) return;
    if (pendingCommand.mayRetry?.() === false) { setPendingCommand(null); setCanRetryCommand(false); return; }
    lock.current = true; setBusy(true);
    try { await runCommand(pendingCommand); }
    catch { setMessage('Yêu cầu bị từ chối. Hãy kiểm tra lại.'); setPendingCommand(null); }
    finally { lock.current = false; setBusy(false); }
  }
  async function start(forSupport = false, afterCreate?: (result: RideObject) => void | Promise<void>, isCurrent?: () => boolean) {
    if (forSupport) clearLocation();
    const key = crypto.randomUUID();
    await runCommand({ operation: 'CREATE_CALL', key, mayRetry: isCurrent, run: () => gateway.createCall(key), apply: async (result) => {
      if (isCurrent?.() === false) return;
      stringField(result, 'call_session_id'); numberField(result, 'context_revision');
      loadedCallId.current = stringField(result, 'call_session_id');
      if (isCurrent) pickupCallForReload(actorId, loadedCallId.current);
      const id = loadedCallId.current;
      const status = typeof result.status === 'string' ? result.status : undefined;
      const state = result.state_snapshot as { fallback?: { manual_input_policy?: string } } | undefined;
      const deferOpening = !!isCurrent && state?.fallback?.manual_input_policy === 'VOICE_FIRST';
      setCall(result); setBooking(null); setNewBookingId(null); setObservedBookingId(null); setUnknown(false); invalidate();
      if (!deferOpening) onCall?.(id, status);
      if (forSupport && onSupport) await onSupport(loadedCallId.current, numberField(result, 'context_revision'));
      try {
        if (afterCreate) await afterCreate(result);
      } finally {
        if (deferOpening && isCurrent?.() && loadedCallId.current === id) onCall?.(id, status);
      }
    } });
  }
  async function openManual() {
    if (call) { if (manualAllowed) setManualOpen(true); return; }
    await start(false, async (result) => {
      const state = result.state_snapshot as { fallback?: { manual_input_allowed?: boolean } } | undefined;
      if (state?.fallback?.manual_input_allowed) setManualOpen(true);
    });
  }
  async function meetAgent() {
    if (call) { clearLocation(); await onSupport?.(callId, revision); }
    else await start(true);
  }
  async function refreshCall(isCurrent: () => boolean = () => true, expectedConfirmation?: unknown) {
    const result = await gateway.getCall(callId);
    if (!isCurrent()) return;
    if (stringField(result, 'call_session_id') !== callId) throw new Error('Call mismatch');
    const nextRevision = numberField(result, 'context_revision');
    if (nextRevision < revision) return;
    if (nextRevision !== revision) clearQuote();
    if (rebookAddress(result, 'pickup') !== rebookAddress(call ?? undefined, 'pickup')) clearLocation();
    applyDraft(result);
    onCall?.(callId, typeof result.status === 'string' ? result.status : undefined);
    const state = result.state_snapshot;
    if (state && typeof state === 'object' && 'current_booking_id' in state && typeof state.current_booking_id === 'string') {
      if (booking?.booking_id !== state.current_booking_id || booking.status === 'CONFIRMED') {
        const latest = bookingResult(await gateway.getBooking(state.current_booking_id));
        if (isCurrent() && latest.call_session_id === callId && latest.booking_id === state.current_booking_id) {
          if (expectedConfirmation && latest.confirmation_request_id !== expectedConfirmation) return;
          setBooking(latest);
          if (booking?.booking_id !== latest.booking_id && (latest.status === 'CONFIRMED' || latest.status === 'PENDING_DISPATCH')) {
            setObservedBookingId(state.current_booking_id);
          }
          return latest;
        }
      }
      return;
    }
    if (result.status === 'HUMAN_ACTIVE' || edited.current.pickup || edited.current.dropoff || !state || typeof state !== 'object' || !('current_quote_id' in state)) return;
    const quoteId = state.current_quote_id;
    const confirmationId = 'current_confirmation_request_id' in state ? state.current_confirmation_request_id : null;
    if (confirmation && (confirmation.confirmation_request_id !== confirmationId || confirmation.context_revision !== nextRevision ||
        confirmation.quote_id !== quoteId)) {
      setConfirmation(null); setPresented(false);
    }
    if (typeof quoteId !== 'string') return;
    if (quote && quote.quote_id !== quoteId) setQuote(null);
    if (typeof confirmationId === 'string') {
      const prepared = await gateway.getConfirmation(confirmationId).catch(() => null);
      if (!isCurrent() || edited.current.pickup || edited.current.dropoff) return;
      if (prepared && isCurrentConfirmation(prepared, confirmationId, callId, quoteId, nextRevision)) {
        if (confirmation?.confirmation_request_id !== confirmationId || confirmation.summary_hash !== prepared.summary_hash) {
          presentationAttempt.current = '';
          setConfirmation(prepared); setPresented(false);
          setSelectedOption(String(prepared.selected_option_id));
        }
      } else if (prepared) {
        setConfirmation(null); setPresented(false);
      }
    }
    const latest = await gateway.getQuote(quoteId);
    if (!isCurrent() || edited.current.pickup || edited.current.dropoff) return;
    if (['READY', 'EXPIRED'].includes(String(latest.status)) && latest.quote_id === quoteId) setQuote(quoteResult(latest, callId, nextRevision));
  }
  async function updateRouteDraft(change: DraftChange, expectedRevision = revision) {
    if (!gateway.updateRouteDraft) return;
    const generation = { ...addressGeneration.current };
    if ('swap' in change || change.slot === 'PICKUP') clearLocation();
    const key = crypto.randomUUID();
    await runCommand({ operation: 'UPDATE_ROUTE_DRAFT', key,
      run: () => gateway.updateRouteDraft!(callId, change, expectedRevision, key),
      apply: async (result) => {
        if (result.call_session_id !== callId) throw new Error('Draft call mismatch');
        const latest = await gateway.getCall(callId);
        if (latest.call_session_id !== callId || numberField(latest, 'context_revision') < numberField(result, 'context_revision')) throw new Error('Draft revision mismatch');
        if ('swap' in change && generation.pickup === addressGeneration.current.pickup && generation.dropoff === addressGeneration.current.dropoff) {
          edited.current = { pickup: edited.current.dropoff, dropoff: edited.current.pickup };
          setPickup(dropoff); setDropoff(pickup); setPickupId(''); setDropoffId('');
          setPickupCandidates(dropoffCandidates); setDropoffCandidates(pickupCandidates);
        } else if ('candidate_id' in change) {
          const name = slotName(change.slot);
          if (addressGeneration.current[name] === generation[name]) edited.current[name] = false;
        }
        applyDraft(latest); invalidate();
      } });
  }
  async function selectAddress(slot: AddressSlot, candidate: Candidate) {
    if (gateway.updateRouteDraft) {
      await updateRouteDraft({ slot, candidate_id: candidate.candidate_id });
    } else {
      if (slot === 'PICKUP') { setPickup(candidate.label); setPickupId(candidate.candidate_id); }
      else { setDropoff(candidate.label); setDropoffId(candidate.candidate_id); }
      invalidate();
    }
  }
  async function search(slot: AddressSlot, query: string, generation: number, suggestionRevision: number, choice?: AddressSuggestion) {
    const name = slotName(slot);
    if (slot === 'PICKUP') clearLocation();
    if (choice?.resolve_token && suggestionRevision !== revision && gateway.previewAddress) {
      const updated = (await gateway.previewAddress(callId, slot, query, revision, AbortSignal.timeout(10_000)))
        .find(item => item.place_ref === choice?.place_ref);
      if (!updated?.resolve_token) throw new ApiError('', 409, 'CANDIDATE_INVALID');
      choice = updated;
    }
    if (addressGeneration.current[name] !== generation) return;
    const key = crypto.randomUUID();
    await runCommand({ operation: 'SEARCH_ADDRESS', key, run: () => gateway.searchAddress(callId, slot, query, revision, key, choice?.resolve_token), apply: async (result) => {
    if (result.call_session_id !== callId || result.slot !== slot || numberField(result, 'context_revision') <= revision) throw new Error('Address search does not match the draft');
    if (!Array.isArray(result.candidates)) throw new Error('Invalid candidates');
    const candidates = result.candidates.filter((item): item is Candidate => item && typeof item === 'object' && typeof item.candidate_id === 'string' && typeof item.label === 'string');
    if (candidates.length !== result.candidates.length) throw new Error('Invalid candidate');
    const nextRevision = numberField(result, 'context_revision');
    setCall((previous) => {
      if (!previous) return previous;
      const snapshot = previous.state_snapshot as RideObject;
      return { ...previous, context_revision: nextRevision, state_snapshot: {
        ...snapshot, route: { ...(snapshot.route as RideObject), [name]: null, confirmed: false, confirmed_context_revision: null },
      } };
    });
    invalidate();
    if (addressGeneration.current[name] !== generation) return;
    if (slot === 'PICKUP') { setPickupCandidates(candidates); setPickupId(''); }
    else { setDropoffCandidates(candidates); setDropoffId(''); }
    if (!candidates.length) {
      throw new ApiError('', 422, 'LOCATION_UNVERIFIED');
    }
    const match = choice && candidates.find((item) => item.address?.place_ref === choice.place_ref);
    if (match) await updateRouteDraft({ slot, candidate_id: match.candidate_id }, nextRevision);
    else if (choice) {
      const message = 'Gợi ý đã thay đổi. Hãy chọn trong danh sách mới.';
      setAddressIssue({ slot, message }); onAddressWarning?.(message);
    }
    } });
  }
  function queueAddress(slot: AddressSlot, input: { query: string; choice?: AddressSuggestion; suggestionRevision: number } | { candidate: Candidate }) {
    if (!callId || suspended || booking || unknown || pendingCommand) return;
    const active = activeAddress.current;
    const name = slotName(slot);
    if (active?.callId === callId && active.slot === slot && active.version === addressGeneration.current[name] &&
        ('candidate' in input ? active.kind === 'select' && active.candidate.candidate_id === input.candidate.candidate_id
          : active.kind === 'search' && active.query === input.query && active.choice?.place_ref === input.choice?.place_ref)) return;
    const version = ++addressGeneration.current[name];
    edited.current[name] = true;
    if (slot === 'PICKUP') setPickupId('');
    else setDropoffId('');
    const base = { callId, slot, version };
    const job: AddressJob = 'candidate' in input ? { ...base, ...input, kind: 'select' } : { ...base, ...input, kind: 'search' };
    setAddressJobs(jobs => [...jobs.filter(item => item.slot !== slot), job]);
  }
  const drainAddress = useEffectEvent(async () => {
    if (lock.current || pendingCommand || suspended) return;
    const clear = (['PICKUP', 'DROPOFF'] as const).find(slot => clearJobs[slot]);
    if (clear) {
      setClearJobs(jobs => ({ ...jobs, [clear]: undefined }));
      if (clearJobs[clear] === callId) await performAddress(async () => {
        try { await updateRouteDraft({ slot: clear, clear: true }); }
        catch (error) {
          if (!(error instanceof ApiError) || error.code !== 'STALE_CONTEXT') throw error;
          const latest = await gateway.getCall(callId);
          if (latest.call_session_id !== callId) throw error;
          applyDraft(latest);
          await updateRouteDraft({ slot: clear, clear: true }, numberField(latest, 'context_revision'));
        }
      }, clear);
      return;
    }
    const [job] = addressJobs;
    if (!job) return;
    setAddressJobs(jobs => jobs.filter(item => item !== job));
    if (job.callId !== callId || job.version !== addressGeneration.current[slotName(job.slot)]) return;
    activeAddress.current = job;
    try {
      await performAddress(() => job.kind === 'select' ? selectAddress(job.slot, job.candidate)
        : search(job.slot, job.query, job.version, job.suggestionRevision, job.choice), job.slot);
    } finally { activeAddress.current = null; }
  });
  useEffect(() => {
    if (!busy && (addressJobs.length || clearJobs.PICKUP || clearJobs.DROPOFF)) void drainAddress();
  }, [addressJobs, clearJobs, busy, pendingCommand, suspended]);
  async function changeBookingFor(value: 'SELF' | 'OTHER') {
    if (!gateway.updateBookingContext || value === bookingFor) return;
    clearLocation();
    const key = crypto.randomUUID();
    await runCommand({ operation: 'UPDATE_BOOKING_CONTEXT', key,
      run: () => gateway.updateBookingContext!(callId, value, revision, key), apply: (result) => {
        if (result.call_session_id !== callId || !result.state_snapshot || typeof result.state_snapshot !== 'object' ||
            !('booking_for' in result.state_snapshot) || result.state_snapshot.booking_for !== value) throw new Error('Invalid context');
        setCall(result); setPickup(''); setDropoff(''); setPickupId(''); setDropoffId('');
        edited.current = { pickup: false, dropoff: false }; setLocationDraft(null); setLocationMessage('');
        setAddressIssue(null);
        setPickupCandidates([]); setDropoffCandidates([]); invalidate();
      } });
  }
  async function requestLocation(automatic = false, voiceRequest?: VoiceLocationRequest) {
    if (bookingFor !== 'SELF' || suspended || (call && call.status !== 'ACTIVE') ||
        lock.current || pendingCommand || unknown || (quote && !voiceRequest) || booking || (initialCallId && !callId)) return;
    if (!gateway.suggestPickupLocation || !gateway.updateRouteDraft || !window.isSecureContext || !navigator.geolocation) {
      if (!automatic) setLocationMessage('Trình duyệt chưa thể lấy vị trí. Bạn vẫn có thể nhập địa chỉ.');
      return;
    }
    const permission = permissionStatus.current?.state ?? locationPermission;
    if (permission === 'denied') {
      if (!automatic) setLocationMessage(positionMessage.DENIED);
      return;
    }
    if (locationFlight.current) {
      if (!voiceRequest) {
        if (!automatic && !locationFlight.current.signal.aborted) positionRequested.current = callId;
        return;
      }
      locationFlight.current.abort();
    }
    const saved = lastLocationSelection.current;
    if (!voiceRequest && saved?.callId === callId && saved.address === pickupContext &&
        reusablePosition(saved.position, positionPolicy.current)) return;

    const cached = preparedPosition.current;
    const positionIsFresh = reusablePosition(cached, positionPolicy.current);
    const canSave = automaticLocationSave && (!callId || callStatus === 'ACTIVE');
    if (automatic) {
      const preference = gpsPreference(actorId);
      if (preference === 'skipped' && !(positionIsFresh && positionRequested.current === callId)) return;
      if (positionIsFresh) {
        if (!canSave || lastLocationLookup.current === (callId || 'before-call')) return;
      } else {
        if (autoLocationAttempted.current || (permission !== 'granted' && (permission !== 'prompt' || preference))) return;
        if (permission === 'prompt') gpsPreference(actorId, 'prompted');
      }
    } else if (!voiceRequest) {
      positionRequested.current = callId;
      if (permission === 'prompt' && gpsPreference(actorId) !== 'skipped') gpsPreference(actorId, 'prompted');
    }
    if (!voiceRequest) autoLocationAttempted.current = true;

    const epoch = ++locationEpoch.current;
    const pathname = window.location.pathname;
    const ownsFlight = () => epoch === locationEpoch.current && pathname === window.location.pathname;
    const addressVersions = { ...addressGeneration.current };
    let locationRevision = voiceRequest?.revision ?? revision;
    let voiceScopeLost = false;
    const isCurrent = () => ownsFlight() && (!voiceRequest || (!voiceScopeLost && voiceRequest.isCurrent() &&
      locationOwner.current.callId === voiceRequest.callId && locationOwner.current.revision <= locationRevision &&
      addressGeneration.current.pickup === addressVersions.pickup && addressGeneration.current.dropoff === addressVersions.dropoff));
    function matchesVoiceScope(current: RideObject | null, expectedRevision: number) {
      return !!voiceRequest && !!current && isCurrent() && current.call_session_id === voiceRequest.callId &&
        current.status === 'ACTIVE' && current.voice_mode === 'LIVE' && current.audio_epoch === voiceRequest.audioEpoch &&
        current.context_revision === expectedRevision && (current.state_snapshot as RideObject)?.booking_for === 'SELF';
    }
    async function voiceScopeMatches(expectedRevision: number) {
      if (!voiceRequest) return true;
      if (!isCurrent()) return false;
      const current = await gateway.getCall(voiceRequest.callId).catch(() => null);
      if (!current && isCurrent()) setLocationMessage('Chưa kiểm tra được cuộc gọi. Bạn có thể nói điểm đón.');
      voiceScopeLost = !matchesVoiceScope(current, expectedRevision);
      return !voiceScopeLost;
    }
    const controller = new AbortController();
    locationFlight.current = controller;
    setLocationMessage('');
    try {
      if (voiceRequest) {
        if (!await voiceScopeMatches(voiceRequest.revision)) return;
        autoLocationAttempted.current = true;
        positionRequested.current = callId;
        if (permission === 'prompt' && gpsPreference(actorId) !== 'skipped') gpsPreference(actorId, 'prompted');
      }
      if (!positionIsFresh) { setLocating(true); setLocationDraft(null); }
      const reading = positionIsFresh ? { position: cached }
        : await findPickupPosition(navigator.geolocation, controller.signal, () => positionPolicy.current, permissionStatus.current);
      if (!isCurrent()) return;
      setLocating(false);
      if ('failure' in reading) {
        preparedPosition.current = null;
        setLocationMessage(reading.failure === 'DENIED' && permissionStatus.current?.state === 'prompt'
          ? 'Bấm Dùng vị trí hiện tại để trình duyệt hỏi quyền vị trí.' : positionMessage[reading.failure]);
        return;
      }
      const { position } = reading;
      const { latitude: lat, longitude: lng, accuracy } = position.coords;
      const location = { lat, lng };
      preparedPosition.current = position;
      const savedAddress = routeAddress(call ?? undefined, 'pickup') as Candidate['address'] | null;
      if (!voiceRequest && !edited.current.pickup && savedAddress?.source === 'DEVICE_LOCATION' &&
          savedAddress.location?.lat === lat && savedAddress.location?.lng === lng) {
        lastLocationSelection.current = { callId, address: pickupContext, position };
        return;
      }
      setLocationDraft(location);

      const owner = locationOwner.current;
      if (voiceRequest && lock.current) {
        // Let the current projection finish, then reuse this fix for the same voice request.
        handledVoiceLocation.current = null;
        return;
      }
      if (automatic && owner.voicePickupCandidates && positionRequested.current !== owner.callId) return;
      if (lock.current || owner.callId !== (loadedCallId.current ?? '') ||
          (automatic && !owner.automaticLocationSave && positionRequested.current !== owner.callId) ||
          (owner.callId ? owner.callStatus !== 'ACTIVE' || !(voiceRequest || owner.manualAllowed || owner.automaticLocationSave) : !canStartLocationCall)) {
        setLocationMessage('Đã lấy vị trí thiết bị. Bạn vẫn có thể nói điểm đón.');
        return;
      }

      async function lookup(id: string, expectedRevision: number, allowed: boolean) {
        if (!isCurrent() || !allowed || (voiceRequest && !await voiceScopeMatches(expectedRevision))) return;
        lastLocationLookup.current = id;
        setOpeningLocationCall(false);
        setFindingLocation(true);
        const key = crypto.randomUUID();
        await runCommand({ operation: 'SUGGEST_PICKUP_LOCATION', key, mayRetry: isCurrent,
          run: () => gateway.suggestPickupLocation!(id, location, accuracy, new Date(position.timestamp).toISOString(), expectedRevision, key),
          apply: async (result) => {
            const nextRevision = numberField(result, 'context_revision');
            if (result.call_session_id !== id || result.slot !== 'PICKUP' || nextRevision <= expectedRevision || !Array.isArray(result.candidates)) {
              throw new Error('Invalid location result');
            }
            if (voiceRequest) {
              if (!isCurrent()) return;
              locationRevision = nextRevision;
            }
            setCall((previous) => {
              if (previous?.call_session_id !== id || numberField(previous, 'context_revision') >= nextRevision) return previous;
              const snapshot = previous.state_snapshot as RideObject;
              return { ...previous, context_revision: nextRevision, state_snapshot: {
                ...snapshot, route: { ...(snapshot.route as RideObject), confirmed: false, confirmed_context_revision: null },
              } };
            });
            if (!isCurrent() || (locationOwner.current.callId === id && locationOwner.current.revision > nextRevision)) return;
            const expires = typeof result.expires_at === 'string' ? Date.parse(result.expires_at) : NaN;
            const candidate = (result.candidates as Candidate[]).find((item) => item?.address?.source === 'DEVICE_LOCATION' &&
              typeof item.candidate_id === 'string' && item.candidate_id && typeof item.label === 'string' && item.label.trim() &&
              typeof item.address.display_address === 'string' && item.address.display_address.trim() &&
              item.address.location?.lat === lat && item.address.location?.lng === lng);
            if (!candidate || !(expires > Date.now()) || !reusablePosition(position, positionPolicy.current)) {
              setLocationMessage('Chưa xác định được địa chỉ của ghim nháp. Hãy thử lại hoặc nhập điểm đón.');
              return;
            }
            if (voiceRequest && !await voiceScopeMatches(nextRevision)) return;
            const selectionKey = crypto.randomUUID();
            const maySelect = () => isCurrent() && expires > Date.now();
            await runCommand({ operation: 'UPDATE_ROUTE_DRAFT', key: selectionKey, mayRetry: maySelect,
              run: () => gateway.updateRouteDraft!(id, { slot: 'PICKUP', candidate_id: candidate.candidate_id }, nextRevision, selectionKey),
              apply: async (draft) => {
                const draftRevision = numberField(draft, 'context_revision');
                if (draft.call_session_id !== id || draftRevision <= nextRevision) throw new Error('Draft call mismatch');
                if (voiceRequest) locationRevision = draftRevision;
                const latest = await gateway.getCall(id);
                if (latest.call_session_id !== id || numberField(latest, 'context_revision') < draftRevision) throw new Error('Draft revision mismatch');
                if (loadedCallId.current !== id || locationOwner.current.revision > numberField(latest, 'context_revision')) return;
                if (voiceRequest && !matchesVoiceScope(latest, draftRevision)) { voiceScopeLost = true; return; }
                if (isCurrent()) {
                  const address = routeAddress(latest, 'pickup') as Candidate['address'] | null;
                  if (address?.source === 'DEVICE_LOCATION' && address.location?.lat === lat && address.location?.lng === lng) {
                    lastLocationSelection.current = { callId: id, address: JSON.stringify(address), position };
                    edited.current.pickup = false;
                    setLocationDraft(null);
                    setLocationMessage('');
                  }
                  applyDraft(latest);
                } else {
                  // Preserve the newer input even if the earlier selection had already committed.
                  setCall(latest);
                }
                invalidate();
              } });
          } });
      }

      await performAddress(async () => {
        try {
          if (owner.callId) await lookup(owner.callId, voiceRequest?.revision ?? owner.revision, owner.callStatus === 'ACTIVE');
          else {
            lastLocationLookup.current = 'before-call';
            setOpeningLocationCall(true);
            await start(false, async (result) => {
              await lookup(stringField(result, 'call_session_id'), numberField(result, 'context_revision'), result.status === 'ACTIVE');
            }, isCurrent);
          }
        } catch (error) {
          if (!isCurrent()) return;
          const reason = error instanceof ApiError ? error.locationReason : undefined;
          if (reason) preparedPosition.current = null;
          const addressMessage = addressFailureMessage(error, 'Điểm đón');
          if (addressMessage) {
            setLocationMessage(addressMessage);
            onAddressWarning?.(addressMessage);
          } else setLocationMessage(reason === 'LOW_ACCURACY' || reason === 'STALE_POSITION' ? positionMessage[reason]
              : 'Chưa lưu được vị trí làm điểm đón. Hãy thử lại hoặc nhập điểm đón.');
          if (owner.callId && error instanceof ApiError && error.code === 'STALE_CONTEXT') {
            await refreshCall(isCurrent).catch(() => {});
          }
        } finally {
          if (isCurrent()) { setOpeningLocationCall(false); setFindingLocation(false); }
        }
      });
    } catch {
      if (isCurrent()) setLocationMessage(positionMessage.UNAVAILABLE);
    } finally {
      if (locationFlight.current === controller) locationFlight.current = null;
      if (ownsFlight()) {
        setLocating(false); setFindingLocation(false); setOpeningLocationCall(false);
        if (voiceRequest && !isCurrent()) setLocationDraft(null);
      }
    }
  }
  const locateFromVoice = useEffectEvent((request: VoiceLocationRequest) => { void requestLocation(false, request); });
  useEffect(() => {
    if (!voiceLocationRequest || handledVoiceLocation.current === voiceLocationRequest || !voiceLocationRequest.isCurrent() ||
        !actorId || demo || suspended || busy || pendingCommand || unknown || booking || addressPending || locating ||
        bookingFor !== 'SELF' || callStatus !== 'ACTIVE' || call?.voice_mode !== 'LIVE' ||
        callId !== voiceLocationRequest.callId || revision !== voiceLocationRequest.revision ||
        call.audio_epoch !== voiceLocationRequest.audioEpoch) return;
    handledVoiceLocation.current = voiceLocationRequest;
    locateFromVoice(voiceLocationRequest);
  }, [actorId, addressPending, booking, bookingFor, busy, call, callId, callStatus, demo, locating, pendingCommand, revision,
    suspended, unknown, voiceLocationRequest]);
  const prepareLocation = useEffectEvent(() => { void requestLocation(true); });
  useEffect(() => {
    if (!actorId || demo || !window.matchMedia('(min-width: 901px)').matches ||
        pickup || pickupId || edited.current.pickup || voicePickupCandidates) return;
    prepareLocation();
  }, [actorId, demo, callId, manualAllowed, canStartLocationCall, automaticLocationSave, busy, unknown, pendingCommand,
    suspended, quote, booking, pickup, pickupId, locationPermission, locationDraft, voicePickupCandidates]);
  async function applyQuote(result: RideObject, expectedRevision: number) {
    const original = quoteResult(result, callId, expectedRevision);
    setQuote(original); setConfirmation(null); setPresented(false);
    try {
      const projection = quoteResult(await gateway.getQuote(stringField(original, 'quote_id')), callId, expectedRevision);
      if (projection.quote_id !== original.quote_id || !Array.isArray(projection.options) || !Array.isArray(original.options) ||
          projection.options.length !== original.options.length) return;
      const projectedOptions = projection.options as RideObject[];
      if (!original.options.every((item: RideObject, i: number) => projectedOptions[i]?.option_id === item.option_id &&
          projectedOptions[i]?.fare_vnd === item.fare_vnd && projectedOptions[i]?.vehicle_category === item.vehicle_category &&
          JSON.stringify(projectedOptions[i]?.route) === JSON.stringify(item.route))) return;
      setQuote((current) => current && current.quote_id === original.quote_id && current.context_revision === expectedRevision ? projection : current);
    } catch { /* Map projection is optional; preserve the original quote. */ }
  }
  async function applyFixture(intent: DemoIntent) {
    if (!demo || !gateway.applyDemoFixture || !callId) return;
    const eventId = crypto.randomUUID();
    const result = await gateway.applyDemoFixture({ callId, eventId, expectedRevision: revision, intent });
    if (result.call_session_id !== callId || typeof result.context_revision !== 'number') throw new Error('Invalid demo fixture');
    onFixture?.({ id: eventId, text: intent === 'LOOKUP_BOOKING' ? 'Tôi muốn xem chuyến đã đặt.' : intent === 'GET_FARE' ? 'Cho tôi hỏi giá từ điểm A đến điểm B.' : 'Tôi muốn đặt xe từ điểm A đến điểm B.' });
    clearLocation(); edited.current = { pickup: false, dropoff: false };
    setCall(result); setDemoIntent(intent); setPickupCandidates(snapshotCandidates(result, 'pickup')); setDropoffCandidates(snapshotCandidates(result, 'dropoff'));
    setPickupId(''); setDropoffId(''); setPickup('Điểm A'); setDropoff('Điểm B'); invalidate();
  }
  async function quoteRoute() {
    const loadQuote = async (confirmedRevision: number) => {
      const key = crypto.randomUUID();
      await runCommand({ operation: 'CREATE_QUOTE', key, run: () => gateway.createQuote(callId, confirmedRevision, key),
        apply: (result) => applyQuote(result, confirmedRevision) });
    };
    const route = (call?.state_snapshot as { route?: RideObject } | undefined)?.route;
    const sets = (call?.state_snapshot as { candidate_sets?: Record<string, { expires_at?: string }> } | undefined)?.candidate_sets;
    const confirmationId = (slot: 'pickup' | 'dropoff', id: string) => {
      const expiresAt = sets?.[slot]?.expires_at;
      return route?.[slot] && !edited.current[slot] && expiresAt && Date.parse(expiresAt) <= Date.now() ? '' : id;
    };
    if ((!pickupId && (!route?.pickup || edited.current.pickup)) ||
        (!dropoffId && (!route?.dropoff || edited.current.dropoff))) return;
    // A provider failure does not undo the server's route confirmation. Reuse it only while both selections still match.
    if (call && route?.confirmed === true && route.confirmed_context_revision === revision &&
        !edited.current.pickup && !edited.current.dropoff &&
        selectedCandidate(call, 'pickup', pickupCandidates) === pickupId &&
        selectedCandidate(call, 'dropoff', dropoffCandidates) === dropoffId) {
      return loadQuote(revision);
    }
    const routeKey = crypto.randomUUID();
    const pickupConfirmationId = confirmationId('pickup', pickupId);
    const dropoffConfirmationId = confirmationId('dropoff', dropoffId);
    await runCommand({ operation: 'CONFIRM_ROUTE', key: routeKey, run: () => gateway.confirmRoute(callId,
      pickupConfirmationId, dropoffConfirmationId, revision, routeKey),
      apply: async (confirmed) => {
        const nextRevision = numberField(confirmed, 'context_revision');
        const state = confirmed.state_snapshot;
        if (confirmed.call_session_id !== callId || !state || typeof state !== 'object' || !('route' in state) ||
            !state.route || typeof state.route !== 'object' || !('confirmed' in state.route) || state.route.confirmed !== true) {
          throw new Error('Route was not confirmed');
        }
        setCall(confirmed);
        edited.current = { pickup: false, dropoff: false };
        await loadQuote(nextRevision);
      } });
  }
  function requestRouteQuote() {
    if (!addressPending) return perform(quoteRoute, false, undefined, { routeQuote: true });
  }
  async function choose(optionId: string) {
    if (!quote || !quoteDeadline.isOpen()) return;
    const key = crypto.randomUUID();
    await runCommand({ operation: 'CREATE_CONFIRMATION', key, run: () => gateway.createConfirmation(callId, stringField(quote, 'quote_id'), optionId, revision, key), apply: (result) => {
    const confirmationId = stringField(result, 'confirmation_request_id');
    if (!isCurrentConfirmation(result, confirmationId, callId, stringField(quote, 'quote_id'), revision) || result.selected_option_id !== optionId) {
      throw new Error('Invalid confirmation');
    }
    setSelectedOption(optionId); setConfirmation(result); setPresented(false);
    } });
  }
  function changeOption() {
    consentReadVersion.current += 1;
    setConfirmation(null); setPresented(false); presentationAttempt.current = '';
  }
  async function refreshQuote() {
    const key = crypto.randomUUID();
    await runCommand({ operation: 'CREATE_QUOTE', key, run: () => gateway.createQuote(callId, revision, key), apply: async (result) => {
      await applyQuote(result, revision);
    } });
  }
  async function present() {
    if (!confirmation || !consentDeadline.isOpen()) return;
    const key = crypto.randomUUID();
    await runCommand({ operation: 'RECORD_PRESENTATION', key, run: () => gateway.recordPresentation(stringField(confirmation, 'confirmation_request_id'), stringField(confirmation, 'summary_hash'), revision, key), apply: (result) => {
    if (result.completed !== true || result.confirmation_request_id !== confirmation.confirmation_request_id ||
        result.summary_hash !== confirmation.summary_hash || result.channel !== 'SCREEN') throw new Error('Presentation not confirmed');
    setPresented(true);
    } });
  }
  async function book() {
    if (!confirmation || !presented || !consentDeadline.isOpen()) return;
    const confirmationId = stringField(confirmation, 'confirmation_request_id');
    const bookingRevision = recovery?.revision ?? numberField(confirmation, 'context_revision');
    if (actorId) pendingContext?.rememberBooking({ actorId, callId, confirmationId, revision: bookingRevision });
    setUnknown(true);
    setPostingBooking(true);
    try {
      const result = await gateway.createBooking(confirmationId, bookingRevision);
      if (result.kind !== 'BOOKING' && result.kind !== 'OPERATION') throw new Error('Invalid booking result');
      if (result.kind === 'OPERATION' && (result.idempotency_key !== confirmation.confirmation_request_id || result.operation !== 'CREATE_BOOKING')) throw new Error('Booking operation does not match confirmation');
      if (result.kind === 'BOOKING' && (result.call_session_id !== callId || result.confirmation_request_id !== confirmation.confirmation_request_id)) throw new Error('Booking does not match confirmation');
      setBooking(result.kind === 'BOOKING' ? bookingResult(result) : result); setUnknown(result.kind === 'OPERATION');
      if (result.kind === 'BOOKING' && ['CONFIRMED', 'PENDING_DISPATCH'].includes(String(result.status))) {
        setNewBookingId(stringField(result, 'booking_id'));
      }
      if (result.kind === 'BOOKING' && actorId) pendingContext?.forgetBooking(actorId);
    } catch (error) {
      if (error instanceof ApiError && ['QUOTE_EXPIRED', 'STALE_CONTEXT', 'NO_VEHICLE', 'OUTSIDE_SERVICE_AREA',
        'OUTSIDE_VIETNAM', 'LOCATION_UNVERIFIED'].includes(error.code ?? '')) {
        setUnknown(false); if (actorId) pendingContext?.forgetBooking(actorId); invalidate();
        setMessage('Yêu cầu không thành công. Vui lòng xác nhận lại hành trình và lấy báo giá mới.');
      } else {
        setUnknown(true); setMessage('Chưa xác định được kết quả. Kiểm tra yêu cầu trước khi thử lại.');
      }
    } finally { setPostingBooking(false); }
  }
  async function reconcile(isCurrent: () => boolean = () => true) {
    if (!confirmation) return;
    let result: RideObject;
    try {
      result = await gateway.getOperation(stringField(confirmation, 'confirmation_request_id'), 'CREATE_BOOKING');
    } catch (error) {
      if (!isCurrent()) return;
      if (error instanceof ApiError && error.status === 404) {
        if (stopDuringReconciliation.current === callId) {
          setCanReplay(false);
          await stopDraft();
          return;
        }
        setCanReplay(true); setMessage('Chưa tìm thấy yêu cầu. Có thể gửi lại với cùng mã xác nhận.');
        return;
      }
      throw error;
    }
    if (!isCurrent()) return;
    if (result.status === 'SUCCEEDED' && typeof result.resource_id === 'string') {
      const current = await gateway.getBooking(result.resource_id);
      if (!isCurrent()) return;
      if (current.call_session_id !== callId || current.confirmation_request_id !== confirmation.confirmation_request_id) throw new Error('Booking does not match confirmation');
      const receipt = bookingResult(current);
      setBooking(receipt); setUnknown(false); setMessage('');
      if (receipt.status === 'CONFIRMED' || receipt.status === 'PENDING_DISPATCH') {
        setNewBookingId(stringField(receipt, 'booking_id'));
      }
      if (actorId) pendingContext?.forgetBooking(actorId);
    } else if (result.status === 'SUCCEEDED') {
      if (stopDuringReconciliation.current === callId) {
        const receipt = await refreshCall(isCurrent, confirmation.confirmation_request_id);
        if (isCurrent() && receipt) {
          setUnknown(false); setMessage('');
          if (actorId) pendingContext?.forgetBooking(actorId);
        } else if (isCurrent()) setMessage('Chưa tìm thấy thông tin chuyến đã xử lý. Hãy kiểm tra kết quả lại.');
        return;
      }
      setCanReplay(true); setMessage('Yêu cầu đã xử lý; gửi lại cùng mã để nhận kết quả.');
    } else if (result.status === 'FAILED') {
      setUnknown(false); setBooking(null); if (actorId) pendingContext?.forgetBooking(actorId); invalidate(); setMessage('Yêu cầu đặt xe đã thất bại. Vui lòng bắt đầu lại.');
    } else { setBooking(result); setUnknown(true); }
  }
  function resetTrip() {
    loadedCallId.current = null; setCall(null); onCall?.(null); setPickup(''); setDropoff(''); setPickupId(''); setDropoffId('');
    edited.current = { pickup: false, dropoff: false }; clearLocation(); setAddressIssue(null); setManualOpen(false);
    setPickupCandidates([]); setDropoffCandidates([]); setBooking(null); setNewBookingId(null); setObservedBookingId(null); setCopied(false);
    setDemoIntent(null); setMessage(''); invalidate();
    setUnknown(false); setCanReplay(false); stopDuringReconciliation.current = null;
    if (actorId) pendingContext?.forgetBooking(actorId);
    pickupCallForReload(actorId, null);
  }
  async function startNew(draftOnly = false) {
    clearLocation();
    const key = crypto.randomUUID();
    await runCommand({ operation: 'END_CALL', key, run: async () => {
      try { return await gateway.endCall(callId, 'CUSTOMER_ENDED', key, draftOnly); }
      catch (error) {
        if (!draftOnly || !(error instanceof ApiError) || error.code !== 'BOOKING_ALREADY_CREATED') throw error;
        const receipt = await refreshCall();
        if (!receipt) throw new Error('Booking outcome still unknown');
        return receipt;
      }
    }, apply: (result) => {
      if (draftOnly && result.kind === 'BOOKING' && result.call_session_id === callId) {
        setUnknown(false); setCanReplay(false);
        if (actorId) pendingContext?.forgetBooking(actorId);
        return;
      }
      if (result.call_session_id !== callId || result.status !== 'ENDED') throw new Error('Call end not confirmed');
      resetTrip();
    } });
  }
  const stopDraft = () => startNew(true);
  async function copyCode(value: string) {
    try {
      if (!navigator.clipboard) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(value);
      setCopied(true);
      return true;
    } catch {
      setCopied(false);
      return false;
    }
  }
  async function enableDemoManual() {
    gateway.setScenario?.('happy');
    const latest = await gateway.getCall(callId); numberField(latest, 'context_revision'); setCall(latest);
  }
  async function refreshBooking(isCurrent: () => boolean = () => true) {
    if (!booking) return;
    const bookingId = stringField(booking, 'booking_id');
    const result = bookingResult(await gateway.getBooking(bookingId));
    if (result.booking_id !== bookingId || result.call_session_id !== callId) throw new Error('Booking does not match call');
    if (isCurrent()) setBooking(result);
  }
  useEffect(() => {
    if (!startRequest || startRequest.id === 0 || handledStart.current === startRequest.id || call || initialCallId || busy || pendingCommand) return;
    handledStart.current = startRequest.id;
    void perform(() => start(startRequest.support));
    // Each request is a user gesture, handled once even in StrictMode.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [startRequest, call, initialCallId, busy, pendingCommand]);
  useEffect(() => {
    if (!confirmation || presented || busy || pendingCommand || unknown || booking || suspended || callStatus === 'HUMAN_ACTIVE') return;
    const id = String(confirmation.confirmation_request_id);
    if (presentationAttempt.current === id) return;
    let timer: number;
    function whenUnlocked() {
      if (lock.current) { timer = window.setTimeout(whenUnlocked, 100); return; }
      presentationAttempt.current = id; void perform(present);
    }
    timer = window.setTimeout(whenUnlocked, 100);
    return () => window.clearTimeout(timer);
    // Record only after the summary has been rendered; retry remains available on failure.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [confirmation, presented, busy, pendingCommand, unknown, booking, suspended, callStatus]);
  const pollingOwner = unknown && confirmation?.confirmation_request_id ? `${actorId}:${callId}:operation:${String(confirmation.confirmation_request_id)}` :
    booking?.kind === 'BOOKING' && booking.status === 'PENDING_DISPATCH' ? `${actorId}:${callId}:booking:${String(booking.booking_id)}` : null;
  const pollingExhausted = useBoundedPolling(pollingOwner, busy || !!pendingCommand, (isCurrent) => {
    if (unknown) return perform(() => reconcile(isCurrent), true, isCurrent);
    if (booking) return perform(() => refreshBooking(isCurrent), true, isCurrent);
    return Promise.resolve();
  });
  const resyncDeadline = useEffectEvent(async () => {
    if (booking || suspended || unknown || pendingCommand) return;
    try {
      if (confirmation && typeof confirmation.confirmation_request_id === 'string') {
        const id = confirmation.confirmation_request_id;
        const latest = await gateway.getConfirmation(id);
        if (isCurrentConfirmation(latest, id, callId, String(confirmation.quote_id), revision) || latest.status === 'EXPIRED') {
          setConfirmation(current => current === confirmation && latest.confirmation_request_id === id
            ? transferRideDeadline(latest, { ...current, expires_at: latest.expires_at, status: latest.status }) : current);
        }
      } else if (quote && typeof quote.quote_id === 'string') {
        const latest = quoteResult(await gateway.getQuote(quote.quote_id), callId, revision);
        setQuote(current => current === quote && latest.quote_id === quote.quote_id
          ? transferRideDeadline(latest, { ...current, expires_at: latest.expires_at, status: latest.status }) : current);
      }
    } catch { /* Keep the last accepted deadline while offline. */ }
  });
  useEffect(() => {
    let wasHidden = document.hidden;
    const visibility = () => {
      if (!document.hidden && wasHidden) void resyncDeadline();
      wasHidden = document.hidden;
    };
    document.addEventListener('visibilitychange', visibility);
    return () => document.removeEventListener('visibilitychange', visibility);
  }, []);
  return { gateway, call, pickup, dropoff, pickupEdited: edited.current.pickup, dropoffEdited: edited.current.dropoff,
    pickupCandidates, dropoffCandidates, pickupId, dropoffId, quote, selectedOption, confirmation, presented, booking,
    unknown, pendingCommand, canRetryCommand, canReplay, setCanReplay, busy, postingBooking, newBookingId, observedBookingId, setRestoreVersion, manualOpen, setManualOpen,
    copied, demoIntent, message, addressIssue, failureKind, callId, revision, manualAllowed, bookingFor, requestLocation, clearLocation, dismissLocationOffer, locating, openingLocationCall, findingLocation, locationPermission,
    locationMessage: locationMessage || (locationPermission === 'denied' ? positionMessage.DENIED : ''),
    locationDraft: callId && !automaticLocationSave && pickupCandidates.length ? null : locationDraft,
    locationOfferSkipped,
    changeBookingFor, changeAddress, selectAddress, updateRouteDraft, openManual, meetAgent, changeOption, options,
    remaining: quoteDeadline.remaining, consentRemaining: consentDeadline.remaining, pollingExhausted, perform, performAddress, syncCall, addressEditing, resolvingAddress,
    invalidate, checkCommand, retryCommand, startNew, refreshCall, queueAddress, addressPending, applyFixture, requestRouteQuote,
    routeQuoteIssue, dismissRouteQuoteIssue: () => setRouteQuoteIssue(null), choose, refreshQuote, present, book, reconcile,
    copyCode, enableDemoManual, refreshBooking, stopDraft, setBooking,
    requestStopReconciliation: () => { stopDuringReconciliation.current = callId; } };
}
