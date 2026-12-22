import { Link, useLocation, useNavigate } from 'react-router-dom';
import { createPortal } from 'react-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { buttonPressMotion } from '@/shared/motion/movie-motion';
import { useCallback, useEffect, useEffectEvent, useId, useRef, useState, type ReactNode } from 'react';
import { useBookingController, rebookAddress, routeAddress, type CallStartRequest, type VoiceLocationRequest } from '../model/useBookingController';
import { useScanReveal } from '../model/use-scan-reveal';
import { canBookOption, categoryOf, fareCategories, preferredFareOption } from '../model/service-option';
import type { BookingRecovery } from '@/shared/lib/PendingProvider';
import { BookingSnapshot } from './BookingSnapshot';
import { bookingAssignment, publicBookingCode, publicServiceName } from '../model/public-booking';
import { BookingCancellation } from './BookingCancellation';
import { RouteMap } from './RouteMap';
import { RoutePlanner } from './RoutePlanner';
import { FareScreen } from './FareScreen';
import { ConsentScreen } from './ConsentScreen';
import { PlannerMap, type PlannerPoint } from './PlannerMap';
import { FoundVehicleOverlay, VehicleScanScreen, type FoundVehicle } from './VehicleScanScreen';
import { ConfirmedBookingScreen } from './ConfirmedBookingScreen';
import { env } from '@/shared/config/env';
import { QaTools } from '@/shared/ui/QaTools';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { ReconciliationDialog } from '@/shared/ui/ReconciliationDialog';
import { RouteQuoteDialog } from './RouteQuoteDialog';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { useTheme } from '@/shared/theme/ThemeProvider';
import { useRoutePreview } from '../model/useRoutePreview';
import { addressChoiceLabels, displayAddress as addressLabel, displayAddressLabel, displayAddressMentions } from '@/shared/lib/address-display';

import { AddressChoiceLabel } from './AddressChoiceLabel';

function quotePoint(value: unknown, label: string): PlannerPoint {
  const location = value && typeof value === 'object' && 'location' in value ? (value as { location?: { lat?: unknown; lng?: unknown } }).location : undefined;
  return { label: displayAddressLabel(label), location: typeof location?.lat === 'number' && typeof location?.lng === 'number' &&
    Math.abs(location.lat) <= 90 && Math.abs(location.lng) <= 180 ? { lat: location.lat, lng: location.lng } : null };
}

function useStopArrival(callId: string, address: unknown, visible: boolean) {
  const key = address && typeof address === 'object' && 'location' in address ? JSON.stringify(address) : '';
  const previous = useRef({ callId, key });
  const [arriving, setArriving] = useState('');
  useEffect(() => {
    const changed = callId === previous.current.callId && key !== previous.current.key;
    previous.current = { callId, key };
    if (!visible || !key) { setArriving(''); return; }
    if (!changed) return;
    setArriving(key);
    const timer = window.setTimeout(() => setArriving(''), 680);
    return () => window.clearTimeout(timer);
  }, [callId, key, visible]);
  return visible && key && key === arriving ? key : undefined;
}

const count = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : null;
export function BookingPanel({ demo, actorId, recovery, initialCallId, openPlannerOnStart, suspended = false, onSupport, onCall, onPendingChange, onDecisionChange, onFixture, startRequest, voiceRevision = 0, voiceLocationRequest, voiceResolving = false, fareCallControl, onPlannerChange, manualDock, voiceActions, headerDock, supportHeaderControl, showCallHome = false, visible = true, supportActive = false, supportReceiptOverlay = false, navigationBlocked, returnHomeLocked = false, onStay, onNotify, desktopCall = false }: {
  demo: boolean; actorId?: string; recovery?: BookingRecovery; initialCallId?: string; openPlannerOnStart?: boolean; suspended?: boolean;
  onSupport?: (callId: string, revision: number) => Promise<void>; onCall?: (callId: string | null, status?: string) => void;
  onPendingChange?: (pending: boolean) => void; onDecisionChange?: (active: boolean) => void;
  onFixture?: (event: { id: string; text: string }) => void; startRequest?: CallStartRequest; voiceRevision?: number;
  voiceLocationRequest?: VoiceLocationRequest | null;
  voiceResolving?: boolean;
  fareCallControl?: ReactNode;
  onPlannerChange?: (planning: boolean) => void;
  showCallHome?: boolean;
  visible?: boolean;
  manualDock?: HTMLElement | null;
  voiceActions?: HTMLElement | null;
  headerDock?: HTMLElement | null;
  supportHeaderControl?: ReactNode;
  supportActive?: boolean;
  supportReceiptOverlay?: boolean;
  navigationBlocked?: boolean;
  returnHomeLocked?: boolean;
  desktopCall?: boolean;
  onStay?: () => void;
  onNotify?: (message: string, tone?: 'warning') => void;
}) {
  const { gateway, call, pickup, dropoff, pickupEdited, dropoffEdited, pickupCandidates, dropoffCandidates, pickupId, dropoffId,
    quote, selectedOption, confirmation, presented, booking, unknown, pendingCommand, canRetryCommand, canReplay, setCanReplay,
    busy, postingBooking, newBookingId, observedBookingId, setRestoreVersion, manualOpen, setManualOpen, copied, demoIntent, message, addressIssue, failureKind,
    callId, revision, manualAllowed, bookingFor, requestLocation, clearLocation, dismissLocationOffer, locating, openingLocationCall, findingLocation, locationPermission, locationMessage, locationDraft, locationOfferSkipped,
    changeBookingFor, changeAddress, selectAddress, updateRouteDraft, openManual, meetAgent, changeOption, options, remaining, consentRemaining, pollingExhausted,
    perform, performAddress, syncCall, addressEditing, resolvingAddress, invalidate, checkCommand, retryCommand, startNew, queueAddress, addressPending, applyFixture,
    stopDraft, setBooking, requestStopReconciliation,
    requestRouteQuote, routeQuoteIssue, dismissRouteQuoteIssue, choose, refreshQuote, present, book, reconcile, copyCode, enableDemoManual, refreshBooking } = useBookingController({
    demo, actorId, recovery, initialCallId, openPlannerOnStart, suspended, onSupport, onCall, onPendingChange, onDecisionChange, onFixture, startRequest, voiceLocationRequest,
    onAddressWarning: (message) => onNotify?.(message, 'warning'),
  });
  const location = useLocation();
  const navigate = useNavigate();
  const observedLiveCall = useRef<string | null>(null);
  useEffect(() => {
    if (demo || call?.voice_mode !== 'LIVE' || !callId) return;
    if (supportActive || call.status === 'WAITING_HUMAN' || call.status === 'HUMAN_ACTIVE') {
      observedLiveCall.current = null;
      return;
    }
    const state = call.state_snapshot as { workflow_state?: string; current_booking_id?: string } | undefined;
    if (call.status === 'ACTIVE' && !state?.current_booking_id) observedLiveCall.current = callId;
    if (call.status !== 'ENDED' || observedLiveCall.current !== callId || newBookingId || returnHomeLocked ||
        pendingCommand || unknown || state?.workflow_state !== 'BOOKING_CONFIRMED' ||
        typeof state.current_booking_id !== 'string') return;
    observedLiveCall.current = null;
    onCall?.(null);
    navigate(`/customer/trips?${new URLSearchParams({ bookingId: state.current_booking_id })}`, { replace: true });
  }, [call, callId, demo, navigate, newBookingId, onCall, pendingCommand, returnHomeLocked, supportActive, unknown]);
  const handledHomeRequest = useRef<string | null>(null);
  const dark = useTheme().resolvedTheme === 'dark';
  const reduced = useReducedMotion();
  const savedPickup = rebookAddress(call ?? undefined, 'pickup');
  const savedDropoff = rebookAddress(call ?? undefined, 'dropoff');
  const activeRoute = (call?.state_snapshot as { route?: unknown } | undefined)?.route;
  const confirmedForQuote = !!activeRoute && typeof activeRoute === 'object' && 'confirmed' in activeRoute && activeRoute.confirmed === true;
  const planning = manualOpen && manualAllowed && !quote && !booking && !suspended;
  const selectedPickup = pickupCandidates.find((item) => item.candidate_id === pickupId);
  const selectedDropoff = dropoffCandidates.find((item) => item.candidate_id === dropoffId);
  const pickupCandidate = selectedPickup ?? (!pickupEdited && pickupCandidates.length === 1 && pickupCandidates[0].address?.source !== 'DEVICE_LOCATION' ? pickupCandidates[0] : undefined);
  const dropoffCandidate = selectedDropoff ?? (!dropoffEdited && dropoffCandidates.length === 1 ? dropoffCandidates[0] : undefined);
  const pickupPoint = selectedPickup ? quotePoint(selectedPickup.address, selectedPickup.label)
    : savedPickup && !pickupEdited ? quotePoint(routeAddress(call ?? undefined, 'pickup'), savedPickup)
      : pickupCandidate ? quotePoint(pickupCandidate.address, pickupCandidate.label) : null;
  const deviceLocation = pickupPoint ? null : locationDraft;
  const manualPickupCandidates = pickupCandidates.filter((item) => item.address?.source !== 'DEVICE_LOCATION');
  const dropoffPoint = savedDropoff && !dropoffEdited ? quotePoint(routeAddress(call ?? undefined, 'dropoff'), savedDropoff)
    : dropoffCandidate ? quotePoint(dropoffCandidate.address, dropoffCandidate.label) : null;
  const pointA = pickupPoint?.label || displayAddressLabel(pickup);
  const pointB = dropoffPoint?.label || displayAddressLabel(dropoff);
  const pickupConfirmed = !!savedPickup && !pickupEdited;
  const dropoffConfirmed = !!savedDropoff && !dropoffEdited;
  const pickupSummary = pickupPoint?.label || (manualPickupCandidates.length > 1 ? 'Cần làm rõ điểm đón' : voiceResolving || pickupEdited ? 'Đang xác định…' : 'Chưa chọn điểm đón');
  const dropoffSummary = dropoffPoint?.label || (dropoffCandidates.length > 1 ? 'Cần làm rõ điểm đến' : voiceResolving || dropoffEdited ? 'Đang xác định…' : 'Chưa chọn điểm đến');
  const lastDraft = useRef({ callId, pickup: savedPickup, dropoff: savedDropoff });
  useEffect(() => {
    const previous = lastDraft.current;
    lastDraft.current = { callId, pickup: savedPickup, dropoff: savedDropoff };
    if (!callId || previous.callId !== callId) return;
    const pickupChanged = savedPickup && previous.pickup !== savedPickup;
    const dropoffChanged = savedDropoff && previous.dropoff !== savedDropoff;
    if (pickupChanged || dropoffChanged) onNotify?.(pickupChanged && dropoffChanged ? 'Đã cập nhật hành trình' : pickupChanged ? 'Đã cập nhật điểm đón' : 'Đã cập nhật điểm đến');
  }, [callId, onNotify, savedPickup, savedDropoff]);
  useEffect(() => { onPlannerChange?.(planning); }, [onPlannerChange, planning]);
  const [acknowledged, setAcknowledged] = useState<string | null>(null);
  const [stopRequestedFor, setStopRequestedFor] = useState<string | null>(null);
  const stopAttempt = useRef<string | null>(null);
  const [scanElement, setScanElement] = useState<HTMLElement | null>(null);
  const resultBookingId = newBookingId ?? observedBookingId;
  const confirmedNew = !postingBooking && !!resultBookingId && booking?.booking_id === resultBookingId && booking.status === 'CONFIRMED' && acknowledged !== resultBookingId;
  const revealedBookingId = useScanReveal(visible && !showCallHome ? scanElement : null, callId,
    confirmedNew && !supportReceiptOverlay ? resultBookingId : null);
  const found = confirmedNew && (supportReceiptOverlay || revealedBookingId === resultBookingId);
  const searching = confirmedNew && !found;
  const stage = showCallHome ? 'call' : postingBooking || (unknown && confirmation) ? 'posting' : unknown ? 'call' : searching ? 'searching' : found ? 'found' : booking ? 'result' : confirmation ? 'consent' : quote ? 'fare' : planning ? 'planner' : 'call';
  const showArrivals = (stage === 'call' || stage === 'planner') && !!callId && !suspended;
  const pickupArrival = useStopArrival(callId, routeAddress(call ?? undefined, 'pickup'), showArrivals && !locationDraft && !pickupEdited);
  const dropoffArrival = useStopArrival(callId, routeAddress(call ?? undefined, 'dropoff'), showArrivals && !dropoffEdited);
  const receiptHeading = useRef<HTMLHeadingElement>(null);
  const resultHeading = useRef<HTMLHeadingElement>(null);
  const plannerHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if (found && !supportReceiptOverlay) receiptHeading.current?.focus({ preventScroll: true }); }, [found, supportReceiptOverlay]);
  useEffect(() => {
    if (acknowledged && booking?.booking_id === acknowledged && stage === 'result') resultHeading.current?.focus({ preventScroll: !supportReceiptOverlay });
  }, [acknowledged, booking?.booking_id, stage, supportReceiptOverlay]);
  useEffect(() => {
    if (planning && document.activeElement === document.body) plannerHeading.current?.focus({ preventScroll: true });
  }, [planning]);
  const [category, setCategory] = useState<'CAR' | 'MOTORBIKE' | null>(null);
  const [fareTab, setFareTab] = useState<{ quoteId: unknown; category: 'CAR' | 'MOTORBIKE' }>();
  const [fareChoices, setFareChoices] = useState<{ callId: string; choices: Partial<Record<'CAR' | 'MOTORBIKE', { id: string; service?: string }>> }>({ callId: '', choices: {} });
  const preparedOption = options.find(item => item.option_id === selectedOption);
  const availability = booking || !Array.isArray(quote?.availability) ? [] : quote.availability
    .filter((item) => item && typeof item === 'object' && item.status !== 'READY')
    .map((item) => ({ category: item.vehicle_category === 'MOTORBIKE' ? 'MOTORBIKE' as const : 'CAR' as const,
      text: `${item.vehicle_category === 'CAR' ? 'Ô tô điện' : 'Xe máy điện'}: ${item.status === 'NO_VEHICLE' ? 'chưa có xe phù hợp' : item.status === 'NO_ROUTE' ? 'chưa tìm được tuyến' : 'tạm thời chưa sẵn sàng'}.` }));
  const categories = fareCategories(options, availability.map(item => item.category));
  const bookableCategories = categories.filter(group => options.some(item => categoryOf(item) === group && canBookOption(item)));
  const preferredCategory = category ?? (preparedOption ? categoryOf(preparedOption) : null);
  const tabForThisQuote = fareTab && fareTab.quoteId === quote?.quote_id && categories.includes(fareTab.category) ? fareTab.category : null;
  const fareCategory = tabForThisQuote ?? (preferredCategory && bookableCategories.includes(preferredCategory) ? preferredCategory :
    bookableCategories[0] ?? (preferredCategory && categories.includes(preferredCategory) ? preferredCategory : categories[0] ?? null));
  const manualChoice = fareCategory && fareChoices.callId === callId ? fareChoices.choices[fareCategory] : undefined;
  const preparedChoice = preparedOption && categoryOf(preparedOption) === fareCategory
    ? { id: preparedOption.option_id, service: preparedOption.service_type_code } : undefined;
  const option = fareCategory && remaining > 0 ? preferredFareOption(options, fareCategory, manualChoice ?? preparedChoice) : undefined;
  function selectFare(id: string) {
    const chosen = options.find(item => item.option_id === id && canBookOption(item));
    if (!chosen) return;
    setFareChoices(current => ({ callId, choices: {
      ...(current.callId === callId ? current.choices : {}),
      [categoryOf(chosen)]: { id, service: chosen.service_type_code },
    } }));
  }
  const consentQuote = confirmation && quote?.quote_id === confirmation.quote_id &&
    quote?.call_session_id === confirmation.call_session_id && quote?.context_revision === confirmation.context_revision ? quote : null;
  const consentOption = consentQuote ? options.find((item) => item.option_id === confirmation?.selected_option_id) : undefined;
  function keepConsentChoice() {
    if (!consentQuote || !consentOption || !canBookOption(consentOption)) return;
    const next = categoryOf(consentOption);
    setFareTab({ quoteId: consentQuote.quote_id, category: next });
    setCategory(next);
    selectFare(consentOption.option_id);
  }
  const consentBookingFor = confirmation?.booking_for ?? consentQuote?.booking_for ?? bookingFor;
  const confirmationCategory = confirmation?.vehicle_category;
  const consentCategory = confirmationCategory === 'CAR' || confirmationCategory === 'MOTORBIKE'
    ? confirmationCategory : consentOption?.vehicle_category;
  const consentRoute = confirmation?.route as { distance_m?: unknown } | undefined;
  const consentDistance = count(consentRoute?.distance_m) ?? consentOption?.route?.distance_m ?? null;
  const consentCall = confirmation && call?.call_session_id === confirmation.call_session_id &&
    call?.context_revision === confirmation.context_revision ? call : undefined;
  const consentPickup = consentQuote?.pickup ?? routeAddress(consentCall ?? undefined, 'pickup');
  const consentDropoff = consentQuote?.dropoff ?? routeAddress(consentCall ?? undefined, 'dropoff');
  useEffect(() => {
    if (found && !supportReceiptOverlay) onNotify?.('Đặt xe thành công. Mã chuyến đã sẵn sàng.');
  }, [found, onNotify, supportReceiptOverlay]);
  const bookingRecord = booking?.kind === 'BOOKING' ? booking : null;
  const dispatching = bookingRecord?.status === 'PENDING_DISPATCH';
  const failedBooking = booking?.status === 'FAILED' || booking?.status === 'NO_VEHICLE';
  const legacyResult = failureKind !== 'NO_VEHICLE' && !!booking && !unknown && !found && !dispatching && bookingRecord?.status !== 'CONFIRMED';
  const legacyFailure = legacyResult && failedBooking;
  const canReturnHome = !busy && !unknown && !pendingCommand && !returnHomeLocked && !dispatching;
  const stopping = !!callId && stopRequestedFor === callId;
  function requestStop() {
    stopAttempt.current = null;
    setStopRequestedFor(callId);
    requestStopReconciliation();
    if (!postingBooking && unknown) void perform(reconcile, true);
    else if (dispatching) void perform(refreshBooking, true);
  }
  const completeStop = useEffectEvent(() => {
    if ((failedBooking || !booking) && stopAttempt.current !== callId) {
      stopAttempt.current = callId;
      void perform(async () => {
        try { await stopDraft(); }
        catch (error) { setStopRequestedFor(null); throw error; }
      });
    } else if (found) setAcknowledged(resultBookingId);
  });
  useEffect(() => {
    if (stopping && !busy && !pendingCommand && !unknown && !postingBooking && !dispatching) completeStop();
  }, [stopping, busy, pendingCommand, unknown, postingBooking, dispatching, booking, found]);
  const stopAction = <button type="button" className="button button-secondary gsm:min-h-11!" disabled={busy || !!pendingCommand || suspended || stopping}
    onClick={requestStop}>Dừng đặt xe</button>;
  const newTripAction = <button type="button" className="button button-secondary" disabled={!canReturnHome || !callId}
    onClick={() => { void perform(startNew, true); }}><DesktopIcon name="arrow" size={20} /> Đặt chuyến mới</button>;
  const returnHomeRequest = location.state?.returnToCallHome === true ? location.key : null;
  const returnToCallHome = useEffectEvent(() => {
    navigate(location.pathname, { replace: true, state: null });
    if (callId) void perform(startNew, true);
  });
  useEffect(() => {
    if (!returnHomeRequest || handledHomeRequest.current === returnHomeRequest || !canReturnHome || (!callId && initialCallId)) return;
    handledHomeRequest.current = returnHomeRequest;
    returnToCallHome();
  }, [returnHomeRequest, canReturnHome, callId, initialCallId]);
  const assignment = bookingAssignment(bookingRecord);
  const bookingCode = publicBookingCode(bookingRecord?.booking_code);
  const bookedPickup = quotePoint(bookingRecord?.pickup ?? consentPickup, addressLabel(bookingRecord?.pickup ?? consentPickup, pointA));
  const bookedDropoff = quotePoint(bookingRecord?.dropoff ?? consentDropoff, addressLabel(bookingRecord?.dropoff ?? consentDropoff, pointB));
  const bookedService = publicServiceName(bookingRecord?.service_name ?? consentOption?.service_name) || null;
  const bookedDistance = count((bookingRecord?.route as Record<string, unknown> | undefined)?.distance_m) ?? consentDistance;
  const foundVehicle: FoundVehicle | undefined = found && bookingRecord ? {
    headingRef: receiptHeading, code: bookingCode, serviceName: bookedService,
    assignment, distanceM: bookedDistance,
    onContinue: () => setAcknowledged(resultBookingId), actions: newTripAction,
  } : undefined;
  const bookedFare = count(bookingRecord?.fare_vnd) ?? count(confirmation?.amount_vnd);
  const plannerLocked = addressPending || busy || unknown || !!pendingCommand || suspended || !!booking;
  const drafting = !pendingCommand && (addressPending || addressEditing || locating);
  const allowAddressEdit = drafting && !unknown && !suspended && !booking;
  const candidateLocked = busy || unknown || !!pendingCommand || suspended || !!booking;
  const lastRouteTrail = useRef('');
  const reserveTrail = useCallback((key: string) => {
    if (key === lastRouteTrail.current) return false;
    lastRouteTrail.current = key;
    return true;
  }, []);
  const previewCategory = category ?? 'CAR';
  const { preview, loading: loadingRoute, failed: routeFailed, errorCode: routeError, retry: retryRoute } = useRoutePreview(gateway, callId, revision, previewCategory,
    ((planning && (pickupConfirmed || !!pickupId) && (dropoffConfirmed || !!dropoffId)) || (stage === 'call' && !!env.vietmapTileKey && pickupConfirmed && dropoffConfirmed)) &&
      !demo && !addressPending && !locationDraft && !unknown && !pendingCommand && !!pickupPoint?.location && !!dropoffPoint?.location,
    pickupConfirmed ? undefined : pickupCandidate?.candidate_id, dropoffConfirmed ? undefined : dropoffCandidate?.candidate_id);
  const [mapNoticeTarget, setMapNoticeTarget] = useState<HTMLDivElement | null>(null);
  const categoryName = previewCategory === 'CAR' ? 'ô tô' : 'xe máy';
  const routeFailure = routeError === 'NO_ROUTE' ? 'Không tìm thấy tuyến cho ' + categoryName
    : routeError === 'PROVIDER_TIMEOUT' ? 'Dịch vụ định tuyến phản hồi quá lâu'
      : routeError === 'ROUTING_ENGINE_UNREACHABLE' ? 'Chưa kết nối được dịch vụ định tuyến ' + categoryName
        : routeError === 'OUTSIDE_SERVICE_AREA' ? 'Điểm đón hoặc điểm đến ngoài vùng phục vụ'
          : routeError === 'OUTSIDE_VIETNAM' ? 'Điểm đón hoặc điểm đến nằm ngoài Việt Nam'
            : routeError === 'LOCATION_UNVERIFIED' ? 'Chưa xác minh được một trong hai vị trí' : 'Chưa tải được tuyến';
  const routeStatus = loadingRoute ? { label: 'Đang tìm tuyến ' + categoryName + '…' }
    : routeFailed ? { label: routeFailure, retry: retryRoute } : undefined;
  const notifyRouteFailure = useEffectEvent(() => onNotify?.(routeFailure + (routeError === 'NO_ROUTE'
    ? '. Hãy chọn điểm đón hoặc điểm đến khác.' : '. Kiểm tra hai điểm hoặc bấm Thử lại.'), 'warning'));
  useEffect(() => {
    if (planning && visible && routeFailed) notifyRouteFailure();
  }, [planning, visible, routeFailed, routeFailure, revision, previewCategory]);
  const synchronized = useRef(voiceRevision);
  const synchronizeVoice = useEffectEvent(() => { void syncCall(); });
  useEffect(() => {
    if (!callId || busy || unknown || pendingCommand || voiceRevision === synchronized.current) return;
    synchronized.current = voiceRevision;
    synchronizeVoice();
  }, [busy, callId, pendingCommand, unknown, voiceRevision]);
  const synchronizeFallback = useEffectEvent(() => {
    if (!busy && !unknown && !pendingCommand && !document.hidden && navigator.onLine) synchronizeVoice();
  });
  useEffect(() => {
    if (!callId || booking || suspended) return;
    const refresh = () => synchronizeFallback();
    document.addEventListener('visibilitychange', refresh);
    window.addEventListener('online', refresh);
    return () => { document.removeEventListener('visibilitychange', refresh); window.removeEventListener('online', refresh); };
  }, [callId, booking, suspended]);
  useEffect(() => {
    const awaitingVoiceEnd = !demo && call?.voice_mode === 'LIVE' && call.status === 'ACTIVE' &&
      booking?.status === 'CONFIRMED' && !newBookingId;
    if (!callId || suspended || (!awaitingVoiceEnd && (booking || manualAllowed))) return;
    const timer = window.setInterval(synchronizeFallback, 5000);
    return () => window.clearInterval(timer);
  }, [callId, booking, suspended, manualAllowed, demo, call?.voice_mode, call?.status, newBookingId]);
  const focusRequest = useRef<{ step: 'quote' | 'confirmation'; source: HTMLElement } | null>(null);
  const routeQuoteTrigger = useRef<HTMLButtonElement>(null);
  const routeQuoteFocus = useCallback(() => routeQuoteTrigger.current, []);
  function openRouteQuote(source: HTMLButtonElement) {
    routeQuoteTrigger.current = source;
    focusRequest.current = { step: 'quote', source };
    void requestRouteQuote();
  }
  function closeRouteQuoteIssue() {
    dismissRouteQuoteIssue();
    requestAnimationFrame(() => routeQuoteTrigger.current?.focus({ preventScroll: true }));
  }
  const quoteHeading = useRef<HTMLHeadingElement>(null);
  const confirmationHeading = useRef<HTMLHeadingElement>(null);
  const failureHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if ((failureKind === 'NO_VEHICLE' || legacyFailure) && window.matchMedia('(min-width: 961px)').matches &&
        document.activeElement === document.body) failureHeading.current?.focus({ preventScroll: true });
  }, [failureKind, legacyFailure]);
  useEffect(() => {
    const request = focusRequest.current;
    if (!request) return;
    const target = request.step === 'quote' ? quoteHeading.current : confirmationHeading.current;
    if (target && (document.activeElement === document.body || document.activeElement === request.source)) {
      focusRequest.current = null;
      target.focus();
    } else if (target || (!busy && !pendingCommand)) focusRequest.current = null;
  }, [quote, confirmation, busy, pendingCommand]);
  const frame = stage === 'result' && dispatching ? 'C55a' : { call: callId ? 'C2' : 'C1', planner: 'C3', fare: 'C4', consent: 'C5', posting: 'C55a', searching: 'C55a', found: 'C55b', result: 'C6' }[stage];
  const canSwitchWhileLocating = findingLocation && !!call && manualAllowed;
  const manualDisabled = suspended || (busy && !canSwitchWhileLocating) || !!pendingCommand || unknown || (!!call && !manualAllowed);
  const manualToggle = (showCallHome || (!suspended && !quote && !booking)) &&
    <motion.button type="button" className="pet-manual-pill button" aria-expanded={manualOpen}
      title={suspended ? "Nhập tay sẽ mở lại khi phiên trở về trợ lý." : undefined}
      disabled={manualDisabled} {...(desktopCall && stage === 'call' && !reduced && !manualDisabled ? buttonPressMotion : {})}
      onClick={() => {
        dismissLocationOffer();
        if (canSwitchWhileLocating) void openManual();
        else void perform(openManual);
      }}><DesktopIcon name="keyboard" size={21} />Nhập bằng tay</motion.button>;
  const supportButton = onSupport && <button type="button" className="button button-secondary call-support-button"
    aria-label="Gặp nhân viên hỗ trợ" disabled={busy || suspended || !!pendingCommand || unknown}
    onClick={() => { void perform(meetAgent); }}><DesktopIcon name="headset" size={20} />Gặp nhân viên</button>;
  const demoFixtures = demo && call && gateway.applyDemoFixture && !suspended && !booking && !quote && <QaTools><div className="demo-fixture"><p>Thử một yêu cầu hội thoại mẫu:</p><div className="fixture-actions"><button className="button button-secondary" disabled={busy || !!pendingCommand} onClick={() => { void perform(() => applyFixture('BOOK_RIDE')); }}>Đặt xe mẫu</button><button className="button button-secondary" disabled={busy || !!pendingCommand} onClick={() => { void perform(() => applyFixture('GET_FARE')); }}>Hỏi giá mẫu</button><button className="button button-secondary" disabled={busy || !!pendingCommand} onClick={() => { void perform(() => applyFixture('LOOKUP_BOOKING')); }}>Tra cứu mẫu</button></div></div></QaTools>;
  const chooseCandidate = (slot: 'PICKUP' | 'DROPOFF', id: string) => {
    const candidates = slot === 'PICKUP' ? manualPickupCandidates : dropoffCandidates;
    const candidate = candidates.find((item) => item.candidate_id === id);
    if (candidate && planning) queueAddress(slot, { candidate });
    else if (candidate) void performAddress(() => selectAddress(slot, candidate));
  };
  const pickupChoices = addressChoiceLabels(manualPickupCandidates);
  const dropoffChoices = addressChoiceLabels(dropoffCandidates);
  const routeEntry = <div className="route-entry stack">
    {stage === 'call' && !manualDock && manualToggle}
    {demoFixtures}
    {demoIntent === 'LOOKUP_BOOKING' && <Link className="text-link" to="/customer/trips">Xem chuyến của tôi</Link>}
    {call && !manualAllowed && !suspended && <p role="status">Nhập địa chỉ sẽ mở khi hệ thống cho phép nhập tay.</p>}
    {demo && !manualAllowed && gateway.setScenario && <QaTools><button className="button button-secondary" disabled={busy || suspended} onClick={() => {
      void perform(enableDemoManual);
    }}>Mô phỏng cho phép nhập tay</button></QaTools>}
    {!suspended && !quote && !booking && demoIntent !== 'LOOKUP_BOOKING' &&
      (manualPickupCandidates.length > 0 || dropoffCandidates.length > 0) && <>
      {manualPickupCandidates.length > 0 && !pickupConfirmed && <fieldset><legend>Điểm đón</legend>
        {manualPickupCandidates.map((item, index) => <label key={item.candidate_id}><input type="radio" name="pickup" value={item.candidate_id} disabled={candidateLocked}
          checked={pickupId === item.candidate_id} onChange={() => chooseCandidate('PICKUP', item.candidate_id)} /><AddressChoiceLabel label={pickupChoices[index]} alternatives={pickupChoices} /></label>)}</fieldset>}
      {dropoffCandidates.length > 0 && !dropoffConfirmed && <fieldset><legend>Điểm đến</legend>
        {dropoffCandidates.map((item, index) => <label key={item.candidate_id}><input type="radio" name="dropoff" value={item.candidate_id} disabled={candidateLocked}
          checked={dropoffId === item.candidate_id} onChange={() => chooseCandidate('DROPOFF', item.candidate_id)} /><AddressChoiceLabel label={dropoffChoices[index]} alternatives={dropoffChoices} /></label>)}</fieldset>}
      <button className="button button-primary" disabled={busy || !!pendingCommand || !!locationDraft || !pickupId || !dropoffId || unknown}
        onClick={(event) => openRouteQuote(event.currentTarget)}>
        Xác nhận hành trình &amp; xem giá</button>
    </>}
  </div>;
  const gps = bookingFor === 'SELF' && !suspended && gateway.suggestPickupLocation && !unknown;
  const gpsInviteId = useId();
  const gpsInvite = gps && !!actorId && !demo && !pickupConfirmed && !locationDraft && !locationOfferSkipped &&
    !locating && !locationMessage && (locationPermission === 'prompt' || locationPermission === null);
  const waitingLocationPermission = locating && locationPermission === 'prompt';
  const gpsStatus = findingLocation ? 'Đang tìm địa chỉ quanh vị trí…' : openingLocationCall ? 'Đã lấy vị trí. Đang mở phiên đặt xe…'
    : waitingLocationPermission ? 'Chờ bạn cho phép vị trí trong trình duyệt…' : locating ? 'Đang lấy tọa độ thiết bị…' : locationMessage;
  const [dismissedRecovery, setDismissedRecovery] = useState<unknown>(null);
  const recoveryTrigger = useRef<HTMLButtonElement>(null);
  const recoveryFocus = useCallback(() => recoveryTrigger.current, []);
  const recoveryToken = confirmation?.confirmation_request_id ?? callId;
  const recoveryOpen = (unknown && !postingBooking && dismissedRecovery !== recoveryToken) || (navigationBlocked && (unknown || !!pendingCommand));
  const stay = () => {
    if (unknown) {
      setDismissedRecovery(recoveryToken);
      requestAnimationFrame(() => recoveryTrigger.current?.focus({ preventScroll: true }));
    }
    onStay?.();
  };
  return <section className={legacyFailure ? 'booking-stage urban-map-surface' : 'booking-stage'} data-stage={stage} data-frame={frame} aria-label="Thông tin đặt xe">
    {legacyFailure && <UrbanMapArtwork surface="neutral" />}
    {demo && gateway.setScenario && !call && <QaTools><details><summary>Công cụ kiểm thử</summary><label>Kịch bản demo <select defaultValue="happy" onChange={(event) => gateway.setScenario?.(event.target.value)}>
      <option value="happy">Thành công</option><option value="no_vehicle">Không có xe</option>
      <option value="address_unclear">Địa chỉ chưa rõ</option>
      <option value="manual_locked">Chưa cho nhập tay</option>
      <option value="quote_expired">Báo giá hết hạn</option><option value="unknown_booking">Mất phản hồi booking</option>
      <option value="unknown_quote">Mất phản hồi báo giá</option>
      <option value="booking_processing">Phản hồi xác nhận chậm</option>
      <option value="api_failure">Dịch vụ lỗi</option>
    </select></label></details></QaTools>}
    {headerDock ? createPortal(supportHeaderControl ?? supportButton, headerDock) : supportHeaderControl ?? supportButton}
    {stage === 'call' && manualDock && createPortal(manualToggle, manualDock)}
    {recoveryOpen && <ReconciliationDialog title={unknown && !pendingCommand ? 'Đang kiểm tra chuyến đã được tạo chưa' : 'Đang kiểm tra yêu cầu'}
      description={message || (unknown ? 'Bạn có thể kiểm tra kết quả trong khi hệ thống đối soát chuyến.' : 'Kiểm tra yêu cầu để tiếp tục.')}
      onDismiss={stay} returnFocus={recoveryFocus}>
      <button type="button" className="button button-primary" disabled={busy}
        onClick={() => { if (pendingCommand) void checkCommand(); else if (unknown) void perform(reconcile, true); }}>Kiểm tra kết quả</button>
      {unknown && !pendingCommand && !stopping && stopAction}
      {unknown && !pendingCommand && canReplay && !stopping && <button type="button" className="button button-secondary" disabled={busy || suspended}
        onClick={() => { void perform(async () => { setCanReplay(false); await book(); }); }}>Gửi lại cùng yêu cầu</button>}
      {pendingCommand && canRetryCommand && <button type="button" className="button button-secondary" disabled={busy}
        onClick={() => { void retryCommand(); }}>Gửi lại cùng yêu cầu</button>}
      <button type="button" className="button button-secondary" onClick={stay}>Ở lại trang</button>
    </ReconciliationDialog>}
    {routeQuoteIssue && visible && !showCallHome && !suspended && !recoveryOpen &&
      <RouteQuoteDialog issue={routeQuoteIssue} onEdit={closeRouteQuoteIssue} returnFocus={routeQuoteFocus}
        onRetry={() => {
          const source = routeQuoteTrigger.current;
          if (source) openRouteQuote(source);
        }} />}
    {unknown && !postingBooking && !recoveryOpen && <div className="call-pending-actions">
      <button ref={recoveryTrigger} type="button" className="button button-secondary" onClick={() => setDismissedRecovery(null)}>Kiểm tra kết quả</button>
    </div>}
    {pendingCommand && !recoveryOpen && <div className="call-pending-actions">
      <p role="status">{message || 'Yêu cầu đang chờ đối soát.'}</p>
      <button type="button" className="button button-secondary" disabled={busy} onClick={() => { void checkCommand(); }}>Kiểm tra yêu cầu</button>
      {canRetryCommand && <button type="button" className="button button-secondary" disabled={busy}
        onClick={() => { void retryCommand(); }}>Gửi lại cùng mã yêu cầu</button>}
      {demo && gateway.setScenario && <QaTools><button className="button button-secondary" disabled={busy}
        onClick={() => gateway.setScenario?.('happy')}>Mô phỏng dịch vụ phục hồi</button></QaTools>}
    </div>}
    {stage === 'call' && <div className="route-stage" data-map-pane>
      <PlannerMap demo={demo} pickup={pickupPoint} dropoff={dropoffPoint} deviceLocation={deviceLocation} dark={dark} topControls
        noticeTarget={mapNoticeTarget} preview={preview} reserveTrail={reserveTrail} arrivals={{ pickup: pickupArrival, dropoff: dropoffArrival }} />
      <div className="route-stage-top map-context-bar"><span className="map-context-icon" aria-hidden="true"><DesktopIcon name="pin" /></span>
        <div><small>{deviceLocation ? 'VỊ TRÍ THIẾT BỊ' : 'KHU VỰC ĐÓN KHÁCH'}</small>
          <strong title={pickupPoint?.label}>{deviceLocation ? 'Vị trí hiện tại' : callId ? pickupSummary : 'Chưa chọn điểm đón'}</strong></div>
        {pickupConfirmed && <span className="map-verified"><DesktopIcon name="check" size={17} /> Đã chọn</span>}
        {gpsInvite && <p className="map-location-message desktop-gps-invite" id={gpsInviteId}>Dùng vị trí hiện tại làm điểm đón?</p>}
        {gps && <button className="button button-secondary map-location" type="button" disabled={findingLocation || busy || !!pendingCommand}
          aria-busy={locating || openingLocationCall || findingLocation} aria-describedby={gpsInvite ? gpsInviteId : undefined}
          onClick={() => { void requestLocation(); }}><DesktopIcon name="route" size={16} />
          {gpsInvite ? <><span className="desktop-gps-invite">Dùng vị trí của tôi</span><span className="gps-default-label">Dùng vị trí hiện tại</span></> : 'Dùng vị trí hiện tại'}</button>}
        {gpsInvite && <button className="button button-ghost desktop-gps-invite" type="button" disabled={busy || !!pendingCommand}
          onClick={() => { dismissLocationOffer(); void perform(openManual); }}>Nhập tay</button>}
        {gpsStatus && <p className="map-location-message" role="status">{gpsStatus}</p>}
        <div className="call-map-status-slot" ref={setMapNoticeTarget} />
      </div>
      <section className="route-stage-bottom extracted-trip-card movie-disclosure" aria-labelledby="extracted-trip-title">
        <header><div><span className="extracted-icon" aria-hidden="true"><DesktopIcon name="sparkle" /></span>
          <div><h2 id="extracted-trip-title">Thông tin chuyến đi của bác</h2></div></div>
          {pickupConfirmed && dropoffConfirmed && <span className="verified-check"><DesktopIcon name="check" size={17} /> Đủ hai điểm</span>}</header>
        {confirmedForQuote && voiceResolving && <p className="notice" role="status">Đã xác nhận hai điểm. Đang tính giá…</p>}
        <div className="extracted-route"><div className="extracted-rail" aria-hidden="true"><span /><i /><b /></div>
          <div><section className={pickupPoint?.location ? undefined : 'waiting-destination'} data-arriving={!!pickupArrival || undefined}><small>ĐIỂM ĐÓN</small>
            <strong title={pickupPoint?.label}>{pickupSummary}</strong></section>
            <section className={dropoffPoint?.location ? undefined : 'waiting-destination'} data-arriving={!!dropoffArrival || undefined}><small>ĐIỂM ĐẾN</small>
              <strong title={dropoffPoint?.label}>{dropoffSummary}</strong></section></div></div>
      </section>
    </div>}
    {!call && stage === 'call' && !manualDock && routeEntry}
    {!call && initialCallId && !busy && <button className="button button-secondary" onClick={() => setRestoreVersion((value) => value + 1)}>Tải lại cuộc gọi</button>}
    {!showCallHome && call && failureKind === 'NO_VEHICLE' ? <div className="booking-result urban-map-surface" role="alert">
      <UrbanMapArtwork surface="neutral" />
      <h2 ref={failureHeading} tabIndex={-1}>Chưa tìm được xe</h2>
      <p>{message}</p>
      <button className="button button-primary" disabled={busy} onClick={() => { void perform(startNew); }}>Bắt đầu yêu cầu mới</button>
    </div> : !showCallHome && call && <>
      {stage === 'planner' && <RoutePlanner demo={demo} dark={dark} headingRef={plannerHeading} locked={plannerLocked} allowAddressEdit={allowAddressEdit}
        bookingFor={bookingFor} onBookingFor={gateway.updateBookingContext ? (value) => { void perform(() => changeBookingFor(value)); } : undefined}
        onUseLocation={gps ? () => { void requestLocation(); } : undefined}
        locating={locating} waitingLocationPermission={waitingLocationPermission} findingLocation={findingLocation}
        locationMessage={locationMessage} locationDraft={!!locationDraft}
        category={category} onCategory={setCategory} callId={callId} revision={revision} previewAddress={gateway.previewAddress}
        pickupPoint={pickupPoint} dropoffPoint={dropoffPoint} arrivals={{ pickup: pickupArrival, dropoff: dropoffArrival }} preview={preview} reserveTrail={reserveTrail} routeStatus={routeStatus}
        pickup={pickup} dropoff={dropoff} onChange={changeAddress} addressIssue={addressIssue} resolvingAddress={resolvingAddress}
        onSearch={(slot, choice, suggestionRevision) => queueAddress(slot, {
          query: (slot === 'PICKUP' ? pickup : dropoff).trim(), choice, suggestionRevision: choice?.revision ?? suggestionRevision ?? revision,
        })}
        onSwap={() => { void performAddress(() => updateRouteDraft({ swap: true })); }}
        pickupCandidates={manualPickupCandidates} dropoffCandidates={dropoffCandidates} pickupId={pickupId} dropoffId={dropoffId}
        pickupSaved={pickupConfirmed && !locationDraft} dropoffSaved={dropoffConfirmed}
        onSelect={chooseCandidate} onReturnToVoice={() => {
          clearLocation();
          setManualOpen(false);
          requestAnimationFrame(() => manualDock?.querySelector<HTMLElement>('.pet-manual-pill')?.focus({ preventScroll: true }));
        }}
        confirmLabel="Xác nhận hành trình & xem giá"
        onConfirm={(event) => openRouteQuote(event.currentTarget)}
        message={failureKind !== 'NO_VEHICLE' && !pendingCommand ? message : ''}
        actions={<>{stopAction}{demoFixtures}</>} />}
      {stage === 'call' && (voiceActions && !suspended ? createPortal(routeEntry, voiceActions) : routeEntry)}
      {quote && stage === 'fare' && <FareScreen headingRef={quoteHeading} options={confirmation || booking ? [] : options}
        selectedId={option?.option_id ?? ''} onSelect={selectFare}
        category={fareCategory} onCategory={(next) => { setFareTab({ quoteId: quote.quote_id, category: next }); setCategory(next); }}
        isDisabled={(item) => busy || suspended || !!pendingCommand || unknown || !canBookOption(item) || remaining === 0}
        remaining={remaining} pickup={pointA} dropoff={pointB}
        availability={availability}
        locked={busy || !!pendingCommand || unknown}
        canContinue={!!option && !busy && !suspended && !unknown && !pendingCommand}
        onContinue={(event) => {
          if (!option) return;
          focusRequest.current = { step: 'confirmation', source: event.currentTarget };
          void perform(() => choose(option.option_id));
        }}
        canRefresh={!busy && !pendingCommand && !unknown && !suspended} onRefresh={() => { void perform(refreshQuote); }}
        onFareOnly={!confirmation && !booking ? () => { invalidate(); setManualOpen(false); } : undefined}
        onEditTrip={!booking ? () => { invalidate(); setManualOpen(true); } : undefined}
        actions={stopAction}
        replay={fareCallControl}
        routeMap={demo ? undefined : <RouteMap dark={dark} quote={quote} option={option ?? options.find(item => categoryOf(item) === fareCategory) ?? options[0]} />} />}
      {confirmation && stage === 'consent' && <ConsentScreen demo={demo} dark={dark} headingRef={confirmationHeading}
        bookingFor={consentBookingFor === 'OTHER' ? 'OTHER' : 'SELF'}
        pickup={quotePoint(consentPickup, addressLabel(consentPickup, ''))} dropoff={quotePoint(consentDropoff, addressLabel(consentDropoff, ''))}
        option={consentOption} vehicleCategory={consentCategory} distanceM={consentDistance}
        summaryText={displayAddressMentions(String(confirmation.summary_text))} amount={typeof confirmation.amount_vnd === 'number' ? confirmation.amount_vnd : null}
        fareBasis={confirmation.fare_basis ?? consentOption?.fare_basis} remaining={consentRemaining} presented={presented}
        canBook={presented && !busy && !suspended && !pendingCommand} onBook={() => { void perform(book); }}
        canRefresh={!busy && !pendingCommand} onRefresh={() => { keepConsentChoice(); void perform(refreshQuote); }}
        changeLocked={!consentQuote || busy || !!pendingCommand} onChangeOption={() => { keepConsentChoice(); changeOption(); }}
        canRetryPresentation={!busy && !suspended && !pendingCommand} onRetryPresentation={() => { void perform(present); }}
        actions={<>
          {stopAction}
          {!suspended && <button type="button" className="button button-ghost" disabled={busy || unknown || !!pendingCommand}
            onClick={() => { invalidate(); setManualOpen(true); }}>Sửa hành trình</button>}
        </>} />}

      {supportReceiptOverlay && foundVehicle && <FoundVehicleOverlay found={foundVehicle} />}
      {(stage === 'posting' || stage === 'searching' || (stage === 'found' && !supportReceiptOverlay) || (stage === 'result' && dispatching)) && <VehicleScanScreen demo={demo} dark={dark}
        scanRef={setScanElement}
        status={postingBooking ? 'posting' : unknown ? 'checking' : bookingRecord?.status === 'CONFIRMED' && !found ? 'confirmed' : 'dispatching'}
        vehicleCategory={bookingRecord?.vehicle_category === 'CAR' || bookingRecord?.vehicle_category === 'MOTORBIKE' ? bookingRecord.vehicle_category : consentCategory} pickup={bookedPickup} dropoff={bookedDropoff}
        serviceName={bookedService} distanceM={bookedDistance} fare={bookedFare}
        found={foundVehicle}
        actions={!found ? <>
          {(dispatching || postingBooking || unknown) && !suspended && (stopping
            ? <p role="status">Đang kiểm tra xem chuyến đã được tạo chưa.</p>
            : <button type="button" className="button button-secondary" onClick={requestStop}>Dừng đặt xe</button>)}
          {pollingExhausted && <p role="status">Chưa xác định được kết quả sau khi theo dõi. Bạn có thể kiểm tra lại bằng nút bên dưới.</p>}
          {dispatching && <button className="button button-secondary" disabled={busy} onClick={() => { void perform(refreshBooking, true); }}>Cập nhật trạng thái</button>}
        </> : undefined} />}
      {stage === 'result' && bookingRecord?.status === 'CONFIRMED' && <ConfirmedBookingScreen headingRef={resultHeading}
        key={String(bookingRecord.booking_id)} booking={bookingRecord} gateway={gateway} demo={demo} quote={quote} serviceName={bookedService}
        copied={copied} onCopy={() => copyCode(bookingCode)}
        actions={<>{newTripAction}<BookingCancellation key={String(bookingRecord.booking_id)} gateway={gateway} booking={bookingRecord} refreshOnMount initiallyOpen={stopping}
          onCancelled={(item) => {
            setStopRequestedFor(null); setBooking(item);
            navigate(`/customer/trips?${new URLSearchParams({ bookingId: String(item.booking_id) })}`, { replace: true });
          }} /></>} />}
      {bookingRecord?.status === 'CANCELLED' && !unknown && <section className="booking-result urban-map-surface" aria-label="Chuyến đã hủy">
        <UrbanMapArtwork surface="neutral" />
        <h2>Chuyến đã hủy</h2>
        <Link className="button button-secondary" to={`/customer/trips?${new URLSearchParams({ bookingId: String(bookingRecord.booking_id) })}`}>Xem chi tiết chuyến</Link>
        {newTripAction}
      </section>}
      {booking && legacyResult && bookingRecord?.status !== 'CANCELLED' && <div className="booking-complete">
        <div className="booking-result" role="status">
          {failedBooking ? <>
            <h2 ref={failureHeading} tabIndex={-1}>Chưa tìm được xe</h2>
            <p>Vui lòng quay lại để bắt đầu yêu cầu mới.</p>
          </> : <><h2>Đang tìm xe phù hợp</h2><p>Chúng tôi đang kiểm tra kết quả yêu cầu của bạn.</p></>}
          <BookingSnapshot booking={booking} />
        </div>
      </div>}
      {pollingExhausted && !dispatching && !unknown && <p role="status">Chưa xác định được kết quả sau khi theo dõi. Bạn có thể kiểm tra lại bằng nút bên dưới.</p>}
      {!unknown && !pendingCommand && !suspended && (message || failedBooking) && <button className="button button-secondary" disabled={busy} onClick={() => { void perform(startNew); }}>Bắt đầu yêu cầu mới</button>}
    </>}
    {message && !unknown && !pendingCommand && failureKind !== 'NO_VEHICLE' && stage !== 'planner' && <p className="call-error-banner" role="alert">{message}</p>}
  </section>;
}
