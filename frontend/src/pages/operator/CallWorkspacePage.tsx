import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion } from 'framer-motion';
import { useFeedback } from '@/shared/ui/feedback/feedback-context';
import { panelMotion } from '@/shared/motion/movie-motion';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useCallback, useEffect, useEffectEvent, useRef, useState } from 'react';
import { sharedLocation, useSupportGateway, voiceInvitation, type SupportObject } from '@/modules/handoff';
import { useAuth } from '@/modules/auth';
import { addressFailureMessage, assignmentDetails, bookingAssignment, publicBookingCode, publicServiceName, useFreshPosition, AddressField, RouteMap, RouteIllustration, useRideGateway, type RideObject, type ServiceOption, type AddressSlot, type AddressSuggestion, type Candidate } from '@/modules/booking';
import { VoicePanel, WebSocketVoiceTransport } from '@/modules/voice';
import { env } from '@/shared/config';
import { useVoiceCapabilities } from '@/shared/config/useVoiceCapabilities';
import { ApiError } from '@/shared/api';
import { usePendingNavigation } from '@/shared/lib/usePendingNavigation';
import { useTheme } from '@/shared/theme/ThemeProvider';
import { statusLabel } from '@/shared/ui/statusLabel';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { OperatorNotes } from './OperatorNotes';
import './workspace-screen.css';

export function CallWorkspacePage() {
  const { callId } = useParams();
  return <OperatorCall key={callId} handoffId={callId} />;
}

function OperatorCall({ handoffId: callId }: { handoffId?: string }) {
  const { session } = useAuth();
  const operatorId = session?.user.id;
  const gateway = useSupportGateway();
  const voice = useVoiceCapabilities();
  const rides = useRideGateway();
  const navigate = useNavigate();
  const dark = useTheme().resolvedTheme === 'dark';
  const [ticket, setTicket] = useState<SupportObject | null>(null);
  const [callContext, setCallContext] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState('');
  const [pending, setPending] = useState<{ key: string; outcome: 'RESUME_AGENT' | 'END_CALL' } | null>(null);
  const [canRetry, setCanRetry] = useState(false);
  const [ridePending, setRidePending] = useState<{ key: string; operation: string; addressSlot?: AddressSlot; run: () => Promise<RideObject>; apply: (result: RideObject) => Promise<void> | void } | null>(null);
  const [canRetryRide, setCanRetryRide] = useState(false);
  const [queries, setQueries] = useState<Partial<Record<AddressSlot, string>>>({});
  const [searchResults, setSearchResults] = useState<Partial<Record<AddressSlot, {
    query: string; revision: number; candidates: Candidate[]; expiresAt: number; sharedFixKey?: string;
  }>>>({});
  const supportAudio = useRef<HTMLDivElement>(null);
  const [localSpeech, setLocalSpeech] = useState(false);
  const [voiceRailStatus, setVoiceRailStatus] = useState('');
  const [remoteSpeech, setRemoteSpeech] = useState(false);
  const [quote, setQuote] = useState<RideObject | null>(null);
  const [prepared, setPrepared] = useState<RideObject | null>(null);
  const [booking, setBooking] = useState<RideObject | null>(null);
  const [draftNote, setDraftNote] = useState('');
  const [previewNote, setPreviewNote] = useState('');
  const [editingRoute, setEditingRoute] = useState(false);
  const endDialog = useRef<HTMLDialogElement>(null);
  const [contextVersion, setContextVersion] = useState(0);
  const [ticketRefreshVersion, setTicketRefreshVersion] = useState(0);
  const [rideBusy, setRideBusy] = useState(false);
  const [resolveBusy, setResolveBusy] = useState(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const assigned = useRef<string | null>(null);
  const assignmentGeneration = useRef(0);
  const ticketRead = useRef(0);
  const ticketContextKey = useRef('');
  const contextReadFailed = useRef(false);
  const inviteKey = useRef<string | null>(null);
  const inviting = useRef(false);
  const [inviteBusy, setInviteBusy] = useState(false);
  const offer = voiceInvitation(ticket);
  const latestSnapshot = useRef<RideObject | null>(null);
  const assignedCall = ticket?.status === 'CLAIMED' && typeof ticket.call_session_id === 'string' ? ticket.call_session_id : null;
  const acceptTicket = useCallback((result: SupportObject | null) => {
    if (voiceInvitation(result)?.status === 'PENDING') inviteKey.current = null;
    const next = result?.status === 'CLAIMED' && typeof result.call_session_id === 'string' ? result.call_session_id : null;
    if (assigned.current !== next) {
      assigned.current = next;
      assignmentGeneration.current += 1;
      latestSnapshot.current = null;
      setCallContext(null); setQuote(null); setPrepared(null); setBooking(null);
      setEditingRoute(false); setQueries({}); setSearchResults({}); setDraftNote(''); setPreviewNote('');
      setRidePending(null); setCanRetryRide(false);
      ticketContextKey.current = '';
      contextReadFailed.current = false;
    }
    const context = result?.context as SupportObject | undefined;
    const key = JSON.stringify([context?.context_revision, context?.last_event_seq, context?.quote_id, context?.booking_id, context?.confirmation_request_id]);
    if (next && (key !== ticketContextKey.current || contextReadFailed.current)) {
      ticketContextKey.current = key;
      setContextVersion(version => version + 1);
    }
    setTicket(result);
  }, []);
  const revokeAssignment = useCallback(() => {
    acceptTicket(null);
    setError('Bạn không còn được phân công ca này.');
  }, [acceptTicket]);
  const acceptSnapshot = useCallback((id: string, result: RideObject) => {
    if (assigned.current !== id || result.call_session_id !== id || typeof result.context_revision !== 'number') return false;
    const previous = latestSnapshot.current;
    const revision = previous?.context_revision;
    if (revision === result.context_revision && typeof result.last_event_seq === 'number' &&
        typeof previous?.last_event_seq === 'number' && result.last_event_seq < previous.last_event_seq) return false;
    if (typeof revision === 'number' && result.context_revision < revision) return false;
    if (revision !== result.context_revision) { setQuote(null); setPrepared(null); }
    latestSnapshot.current = result;
    setCallContext(result);
    return true;
  }, []);
  const makeLiveTransport = useCallback(() => {
    return new WebSocketVoiceTransport({
      origin: env.voiceWsOrigin, role: 'OPERATOR', issueTicket: rides.issueStreamTicket, getCall: rides.getCall,
      onServerChange: () => setContextVersion(version => version + 1),
      onMicLevel: level => {
        supportAudio.current?.style.setProperty('--support-mic-level', String(level));
        setLocalSpeech(previous => level > (previous ? .065 : .12));
      },
      onRemoteLevel: level => {
        supportAudio.current?.style.setProperty('--support-remote-level', String(level));
        setRemoteSpeech(previous => level > (previous ? .06 : .1));
      },
    });
  }, [rides]);
  const lock = useRef(false);
  const addressInput = useRef<HTMLInputElement>(null);
  const publishFeedback = useFeedback();
  const resolvedHere = useRef<'RESUME_AGENT' | 'END_CALL' | null>(null);
  const blocker = usePendingNavigation(!!pending || !!ridePending);
  useEffect(() => {
    if (!resolvedHere.current || ticket?.status !== 'RESOLVED' || pending || ridePending) return;
    const outcome = resolvedHere.current;
    resolvedHere.current = null;
    navigate('/operator/queue', { replace: true });
    publishFeedback(outcome === 'END_CALL' ? 'Đã kết thúc cuộc gọi hỗ trợ' : 'Đã chuyển cuộc gọi về trợ lý AI');
  }, [navigate, pending, publishFeedback, ridePending, ticket]);
  useEffect(() => {
    if (!callId) return;
    let active = true;
    let reading = false;
    const read = () => {
      if (!active || reading || !navigator.onLine || document.hidden) return;
      reading = true;
      const generation = assignmentGeneration.current;
      const version = ++ticketRead.current;
      const current = () => active && generation === assignmentGeneration.current && version === ticketRead.current;
      void gateway.get(callId).then((result) => {
        if (!current()) return;
        if (result.handoff_request_id !== callId || result.operator_id !== operatorId || result.status !== 'CLAIMED') {
          revokeAssignment();
          return;
        }
        const opening = assigned.current === null;
        acceptTicket(result);
        setError(previous => opening || previous === 'Không thể tải ngữ cảnh hoặc bạn chưa được phân công.' ? '' : previous);
      })
        .catch((error: unknown) => {
          if (!current()) return;
          if (error instanceof ApiError && [403, 404].includes(error.status ?? 0)) revokeAssignment();
          else setError(previous => previous || 'Không thể tải ngữ cảnh hoặc bạn chưa được phân công.');
        }).finally(() => { reading = false; });
    };
    read();
    const timer = window.setInterval(read, 2500);
    window.addEventListener('online', read);
    document.addEventListener('visibilitychange', read);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener('online', read);
      document.removeEventListener('visibilitychange', read);
    };
  }, [acceptTicket, callId, gateway, operatorId, revokeAssignment, ticketRefreshVersion]);
  const loadContext = useEffectEvent((id: string, isCurrent: () => boolean) => refreshCall(id, isCurrent));
  useEffect(() => {
    if (!assignedCall) return;
    let active = true;
    const read = () => { void loadContext(assignedCall, () => active); };
    const wake = () => { if (navigator.onLine && !document.hidden) read(); };
    read();
    window.addEventListener('online', wake);
    document.addEventListener('visibilitychange', wake);
    return () => {
      active = false;
      window.removeEventListener('online', wake);
      document.removeEventListener('visibilitychange', wake);
    };
  }, [assignedCall, contextVersion]);
  function completeResolution(outcome: 'RESUME_AGENT' | 'END_CALL') {
    resolvedHere.current = outcome;
    acceptTicket({ handoff_request_id: callId, status: 'RESOLVED' });
    setPending(null); setCanRetry(false); setError('');
  }
  async function resolve(outcome: 'RESUME_AGENT' | 'END_CALL', key: string = crypto.randomUUID()) {
    if (!callId || lock.current || (!assigned.current && pending?.key !== key)) return;
    lock.current = true;
    setResolveBusy(true); setCanRetry(false); setPending({ key, outcome });
    try {
      const result = await gateway.resolve(callId, outcome, key);
      if (!mounted.current) return;
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== key || result.operation !== 'RESOLVE_HANDOFF') throw new Error('Operation mismatch');
        setError('Đang xử lý kết thúc hỗ trợ.'); return;
      }
      if (result.handoff_request_id !== callId || result.status !== 'RESOLVED') throw new Error('Resolve not confirmed');
      completeResolution(outcome);
    } catch (failure) {
      if (!mounted.current) return;
      if (failure instanceof ApiError && [403, 404].includes(failure.status ?? 0)) {
        setPending(null); revokeAssignment();
      } else setError('Chưa xác định được kết quả kết thúc hỗ trợ.');
    } finally { lock.current = false; setResolveBusy(false); }
  }
  async function checkResolve() {
    if (!pending || !callId || lock.current) return;
    lock.current = true;
    setResolveBusy(true); setCanRetry(false);
    try {
      const operation = await rides.getOperation(pending.key, 'RESOLVE_HANDOFF');
      if (!mounted.current) return;
      if (operation.operation !== 'RESOLVE_HANDOFF' || operation.idempotency_key !== pending.key) throw new Error('Operation mismatch');
      if (operation.status === 'SUCCEEDED') {
        if (operation.resource_type !== 'HANDOFF' || operation.resource_id !== callId || operation.original_http_status !== 200) throw new Error('Resolve resource mismatch');
        // Resolving releases the assignment, so the operator may no longer be able to read the ticket.
        completeResolution(pending.outcome);
      } else if (operation.status === 'FAILED') {
        setPending(null); setError('Yêu cầu kết thúc hỗ trợ đã thất bại.');
        setContextVersion((version) => version + 1);
      } else setError('Đang xử lý kết thúc hỗ trợ.');
    } catch (failure) {
      if (!mounted.current) return;
      if (failure instanceof ApiError && failure.status === 404) { setCanRetry(true); setError('Không tìm thấy yêu cầu. Có thể gửi lại cùng mã.'); }
      else setError('Không thể kiểm tra yêu cầu kết thúc hỗ trợ.');
    } finally { lock.current = false; setResolveBusy(false); }
  }
  type RideCommand = NonNullable<typeof ridePending>;
  async function runRide(command: RideCommand) {
    const id = assigned.current;
    const generation = assignmentGeneration.current;
    const current = () => mounted.current && assigned.current === id && generation === assignmentGeneration.current;
    if (lock.current || !id) return;
    lock.current = true;
    setRideBusy(true);
    setCanRetryRide(false);
    try {
      const result = await command.run();
      if (!current()) return;
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== command.key || result.operation !== command.operation) throw new Error('Operation mismatch');
        setRidePending(command); setError('Yêu cầu đang xử lý.'); return;
      }
      setRidePending(null); setCanRetryRide(false); setError(''); await command.apply(result);
    } catch (error) {
      if (!current()) return;
      if (error instanceof ApiError && error.status === 403 && command.operation !== 'SUGGEST_PICKUP_LOCATION') revokeAssignment();
      else if (error instanceof ApiError && (error.code?.startsWith('PROVIDER_') || error.code === 'TOOL_UNAVAILABLE')) {
        setQuote(null); setPrepared(null);
        await refreshCall(id);
        if (current()) setError('Dịch vụ địa chỉ hoặc bản đồ chưa sẵn sàng. Hãy thử lại.');
      }
      else if (error instanceof ApiError && error.status && error.status >= 400 && error.status < 500) {
        setRidePending(null);
        await refreshCall(id);
        if (current() && command.operation === 'SUGGEST_PICKUP_LOCATION') {
          setTicketRefreshVersion(version => version + 1);
          setSearchResults(previous => ({ ...previous, PICKUP: undefined }));
          setError(error.code === 'STALE_CONTEXT' ? 'Vị trí khách đã thay đổi. Bấm tìm lại để dùng vị trí mới.'
            : addressFailureMessage(error, 'Vị trí khách chia sẻ') ?? 'Chưa thể tìm địa chỉ từ vị trí đã chia sẻ. Hãy chờ vị trí mới hoặc nhập địa chỉ.');
        } else if (current()) {
          const message = error.code === 'NO_ROUTE' ? 'Không tìm thấy tuyến giữa hai điểm đã chọn.'
            : addressFailureMessage(error, command.addressSlot === 'PICKUP' ? 'Điểm đón'
              : command.addressSlot === 'DROPOFF' ? 'Điểm đến' : 'Địa chỉ đã chọn');
          setError(message ?? 'Yêu cầu bị từ chối. Hãy kiểm tra lại bước hiện tại.');
        }
      }
      else { setRidePending(command); setError('Chưa xác định kết quả yêu cầu.'); }
    } finally { lock.current = false; setRideBusy(false); }
  }
  async function checkRide() {
    const command = ridePending;
    const generation = assignmentGeneration.current;
    if (!command || lock.current || !assigned.current) return;
    const current = () => mounted.current && generation === assignmentGeneration.current;
    lock.current = true;
    setRideBusy(true);
    setCanRetryRide(false);
    let replay = false;
    try {
      const result = await rides.getOperation(command.key, command.operation);
      if (!current()) return;
      if (result.idempotency_key !== command.key || result.operation !== command.operation) throw new Error('Operation mismatch');
      if (result.status === 'SUCCEEDED') replay = true;
      else if (result.status === 'FAILED') {
        setRidePending(null);
        await refreshCall();
        if (current()) setError('Yêu cầu đã thất bại.');
      } else setError('Yêu cầu đang xử lý.');
    } catch (error) {
      if (!current()) return;
      if (error instanceof ApiError && error.status === 404) {
        setCanRetryRide(true); setError('Không tìm thấy yêu cầu. Có thể gửi lại cùng mã.');
      } else setError('Không thể kiểm tra trạng thái yêu cầu.');
    } finally {
      lock.current = false;
      setRideBusy(false);
    }
    if (replay && current()) await runRide(command);
  }
  async function refreshCall(id = assigned.current, isCurrent = () => true) {
    if (!id) return;
    const generation = assignmentGeneration.current;
    const current = () => mounted.current && assigned.current === id && generation === assignmentGeneration.current && isCurrent();
    try {
      const latest = await rides.getCall(id);
      if (!current() || latest.call_session_id !== id) return;
      if (latest.status !== 'HUMAN_ACTIVE') { revokeAssignment(); return; }
      if (!acceptSnapshot(id, latest)) return;
      contextReadFailed.current = false;
      setError('');
      const snapshot = latest.state_snapshot as RideObject | undefined;
      const bookingId = snapshot?.current_booking_id;
      if (typeof bookingId === 'string') {
        const result = await rides.getBooking(bookingId);
        if (!current() || latestSnapshot.current !== latest) return;
        if (result.booking_id === bookingId && result.call_session_id === id) setBooking(result);
      } else setBooking(null);
      const quoteId = snapshot?.current_quote_id;
      const confirmationId = snapshot?.current_confirmation_request_id;
      if (typeof quoteId !== 'string') { setQuote(null); setPrepared(null); return; }
      const quote = await rides.getQuote(quoteId);
      if (!current() || latestSnapshot.current !== latest) return;
      if (quote.status !== 'READY' || quote.call_session_id !== id || quote.context_revision !== latest.context_revision || quote.quote_id !== quoteId) {
        setQuote(null); setPrepared(null); return;
      }
      setQuote(quote);
      if (typeof confirmationId !== 'string') { setPrepared(null); return; }
      const confirmation = await rides.getConfirmation(confirmationId);
      if (current() && latestSnapshot.current === latest) {
        setPrepared(confirmation.status === 'PENDING' && confirmation.confirmation_request_id === confirmationId &&
          confirmation.call_session_id === id && confirmation.quote_id === quoteId && confirmation.context_revision === latest.context_revision ? confirmation : null);
      }
    } catch (error) {
      if (!current()) return;
      if (error instanceof ApiError && [403, 404].includes(error.status ?? 0)) revokeAssignment();
      else {
        contextReadFailed.current = true;
        setError('Chưa tải được đầy đủ thông tin ca. Hệ thống sẽ thử lại.');
      }
    }
  }
  function changeAddress(slot: AddressSlot, value: string) {
    setQueries(previous => ({ ...previous, [slot]: value }));
    setSearchResults(previous => ({ ...previous, [slot]: undefined }));
  }
  async function searchAddress(slot: AddressSlot, choice?: AddressSuggestion) {
    const id = assigned.current;
    const revision = callContext?.context_revision;
    const query = queries[slot]?.trim();
    if (!id || typeof revision !== 'number' || !query || query.length < 2) return;
    const key = crypto.randomUUID();
    let selection: { id: string; revision: number } | undefined;
    await runRide({ key, operation: 'SEARCH_ADDRESS', addressSlot: slot,
      run: () => rides.searchAddress(id, slot, query, revision, key, choice?.resolve_token),
      apply: async result => {
        if (result.call_session_id !== id || result.slot !== slot || typeof result.context_revision !== 'number' ||
            result.context_revision <= revision || !Array.isArray(result.candidates)) throw new Error('Invalid candidates');
        await refreshCall(id);
        if (assigned.current !== id || latestSnapshot.current?.context_revision !== result.context_revision) return;
        const candidates = result.candidates as Candidate[];
        setSearchResults(previous => ({ ...previous, [slot]: {
          query, revision: result.context_revision as number, candidates, expiresAt: Date.parse(String(result.expires_at)),
        } }));
        const matching = choice ? candidates.filter(candidate => candidate.address?.place_ref === choice.place_ref) : [];
        if (matching.length === 1) selection = { id: matching[0].candidate_id, revision: result.context_revision };
        if (!candidates.length) setError('Không tìm thấy địa chỉ phù hợp.');
        else if (choice && !selection) setError('Hãy chọn lại địa chỉ từ kết quả hiện tại.');
      },
    });
    if (selection) await saveDraftAddress(slot, selection.id, selection.revision);
  }
  async function searchPickupFromCustomerLocation() {
    const id = assigned.current;
    const suggest = rides.suggestPickupLocation;
    if (!id || !suggest || !customerFix || typeof revision !== 'number' || rideLocked ||
        state?.booking_for !== 'SELF' || bookingId || booking) return;
    const key = crypto.randomUUID();
    const query = (queries.PICKUP ?? pickupLabel).trim();
    await runRide({ key, operation: 'SUGGEST_PICKUP_LOCATION',
      run: () => suggest(id, { lat: customerFix.lat, lng: customerFix.lng }, customerFix.accuracy_m,
        new Date(customerFix.measured_at_ms).toISOString(), revision, key),
      apply: async result => {
        const resultRevision = result.context_revision;
        if (result.call_session_id !== id || result.slot !== 'PICKUP' || typeof resultRevision !== 'number' ||
            resultRevision !== revision || !Array.isArray(result.candidates)) throw new Error('Invalid pickup candidates');
        await refreshCall(id);
        if (assigned.current !== id || latestSnapshot.current?.context_revision !== resultRevision) return;
        const candidates = result.candidates as Candidate[];
        setSearchResults(previous => ({ ...previous, PICKUP: {
          query, revision: resultRevision, candidates, expiresAt: Date.parse(String(result.expires_at)), sharedFixKey,
        } }));
        addressInput.current?.focus();
        if (!candidates.length) setError('Không tìm thấy địa chỉ gần vị trí khách. Hãy nhập địa chỉ.');
      },
    });
  }
  async function changeBookingFor(bookingFor: 'SELF' | 'OTHER') {
    if (!rides.updateBookingContext || !callContext || typeof callContext.call_session_id !== 'string' || typeof callContext.context_revision !== 'number') return;
    const id = callContext.call_session_id, revision = callContext.context_revision, key = crypto.randomUUID();
    await runRide({ key, operation: 'UPDATE_BOOKING_CONTEXT', run: () => rides.updateBookingContext!(id, bookingFor, revision, key), apply: (result) => {
      if (result.call_session_id !== id || !result.state_snapshot || typeof result.state_snapshot !== 'object' ||
          !('booking_for' in result.state_snapshot) || result.state_snapshot.booking_for !== bookingFor) throw new Error('Invalid context');
      if (acceptSnapshot(id, result)) { setQueries({}); setSearchResults({}); }
    } });
  }
  async function saveDraftAddress(slot: AddressSlot, candidateId: string, revision = callContext?.context_revision) {
    const id = assigned.current;
    const update = rides.updateRouteDraft;
    if (!update || typeof id !== 'string' || typeof revision !== 'number') return;
    const key = crypto.randomUUID();
    await runRide({ key, operation: 'UPDATE_ROUTE_DRAFT', addressSlot: slot, run: () => update(id, { slot, candidate_id: candidateId }, revision, key),
      apply: async (result) => {
        if (result.call_session_id !== id || typeof result.context_revision !== 'number' || result.context_revision <= revision) {
          throw new Error('Invalid address update');
        }
        await refreshCall(id);
        if (assigned.current !== id || latestSnapshot.current?.context_revision !== result.context_revision) return;
        setQueries(previous => ({ ...previous, [slot]: undefined }));
        setSearchResults(previous => ({ ...previous, [slot]: undefined }));
      },
    });
  }
  async function quoteRide() {
    if (!operatorRouteConfirmed) return;
    if (!callContext || typeof callContext.call_session_id !== 'string' || typeof callContext.context_revision !== 'number') return;
    const id = callContext.call_session_id; const revision = callContext.context_revision; const key = crypto.randomUUID();
    await runRide({ key, operation: 'CREATE_QUOTE', run: () => rides.createQuote(id, revision, key), apply: async (result) => {
      if (result.status !== 'READY' || result.call_session_id !== id || result.context_revision !== revision || !Array.isArray(result.options)) throw new Error('Invalid quote');
      const snapshot = latestSnapshot.current;
      if (!snapshot || snapshot.context_revision !== revision || typeof result.quote_id !== 'string') return;
      setQuote(result); setPrepared(null);
      const projection = await rides.getQuote(result.quote_id).catch(() => null);
      if (mounted.current && assigned.current === id && latestSnapshot.current === snapshot &&
          projection?.status === 'READY' && projection.quote_id === result.quote_id &&
          projection.call_session_id === id && projection.context_revision === revision) setQuote(projection);
    } });
  }
  async function prepare(optionId: string) {
    if (!operatorRouteConfirmed) return;
    if (!callContext || !quote || typeof callContext.call_session_id !== 'string' || typeof callContext.context_revision !== 'number' || typeof quote.quote_id !== 'string') return;
    const id = callContext.call_session_id; const revision = callContext.context_revision; const quoteId = quote.quote_id; const key = crypto.randomUUID();
    await runRide({ key, operation: 'CREATE_CONFIRMATION', run: () => rides.createConfirmation(id, quoteId, optionId, revision, key), apply: (result) => {
      if (result.status !== 'PENDING' || result.call_session_id !== id || result.quote_id !== quoteId || result.selected_option_id !== optionId || typeof result.summary_text !== 'string') throw new Error('Invalid confirmation');
      if (latestSnapshot.current?.context_revision === revision) setPrepared(result);
    } });
  }
  const route = callContext?.state_snapshot && typeof callContext.state_snapshot === 'object' && 'route' in callContext.state_snapshot ? callContext.state_snapshot.route : null;
  const routeConfirmed = !!route && typeof route === 'object' && 'confirmed' in route && route.confirmed === true;
  const state = callContext?.state_snapshot && typeof callContext.state_snapshot === 'object' ? callContext.state_snapshot as RideObject : null;
  const addressLabel = (slot: string) => {
    if (!route || typeof route !== 'object') return '';
    const address = (route as RideObject)[slot];
    return address && typeof address === 'object' && 'display_address' in address && typeof address.display_address === 'string' ? address.display_address : '';
  };
  const mapOption = Array.isArray(quote?.options) ? (quote.options as ServiceOption[]).find((item, index) =>
    prepared ? item.option_id === prepared.selected_option_id : index === 0) : undefined;
  const pickupLabel = addressLabel('pickup');
  const dropoffLabel = addressLabel('dropoff');
  const mapRoute = callContext && quote?.call_session_id === assignedCall && quote?.context_revision === callContext.context_revision ? mapOption : undefined;
  const mapStops = route && typeof route === 'object' ? route as RideObject : {};
  const customerFix = useFreshPosition(ticket?.status === 'CLAIMED' ? sharedLocation(ticket.shared_location) : null);
  const sharedFixKey = customerFix ? `${customerFix.share_id}:${customerFix.measured_at_ms}` : '';
  const revision = callContext?.context_revision;
  const operatorRouteConfirmed = routeConfirmed && typeof revision === 'number' &&
    (ticket?.context as SupportObject | undefined)?.operator_route_consent_revision === revision;
  const chosen = operatorRouteConfirmed && prepared ? mapOption : undefined;
  const bookingId = state?.current_booking_id;
  const rideLocked = !!pending || !!ridePending || rideBusy || callContext?.status !== 'HUMAN_ACTIVE';
  const preparedExpiry = Date.parse(String(prepared?.expires_at ?? ''));
  const quoteExpiry = Date.parse(String(quote?.expires_at ?? ''));
  const [clockNow, setClockNow] = useState(Date.now);
  useEffect(() => {
    if (!Number.isFinite(quoteExpiry) && !Number.isFinite(preparedExpiry)) return;
    const timer = window.setInterval(() => setClockNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [preparedExpiry, quoteExpiry]);
  const quoteReady = quoteExpiry > Math.max(clockNow, Date.now());
  const confirmationReady = preparedExpiry > Math.max(clockNow, Date.now());
  const addressEditsPending = Object.values(queries).some(value => value !== undefined);
  const readyToBook = !addressEditsPending && operatorRouteConfirmed && !!prepared && !!chosen && quoteReady && confirmationReady &&
    prepared.call_session_id === assignedCall && prepared.context_revision === revision &&
    prepared.quote_id === quote?.quote_id && prepared.amount_vnd === chosen.fare_vnd && !bookingId && !booking;
  const reconcilingBooking = booking?.status === 'PENDING_DISPATCH' || (typeof bookingId === 'string' && !booking);
  const refreshBookingResult = useEffectEvent(() => { void refreshCall(); });
  useEffect(() => {
    if (!reconcilingBooking) return;
    const timer = window.setInterval(() => {
      if (navigator.onLine && !document.hidden) refreshBookingResult();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [reconcilingBooking]);
  async function confirmSpokenRoute() {
    if (!callId || typeof revision !== 'number' || !rides.confirmOperatorRoute || rideLocked || addressEditsPending || operatorRouteConfirmed || bookingId || booking || !pickupLabel || !dropoffLabel) return;
    const key = crypto.randomUUID();
    await runRide({ key, operation: 'CONFIRM_OPERATOR_ROUTE',
      run: () => rides.confirmOperatorRoute!(callId, revision, key),
      apply: async (result) => {
        const assignedId = assigned.current;
        const generation = assignmentGeneration.current;
        if (!assignedId || result.call_session_id !== assignedId) throw new Error('Route response mismatch');
        acceptSnapshot(assignedId, result);
        setEditingRoute(false);
        const version = ++ticketRead.current;
        const latest = await gateway.get(callId);
        if (version !== ticketRead.current || !mounted.current || generation !== assignmentGeneration.current) return;
        if (latest.handoff_request_id !== callId || latest.call_session_id !== assignedId ||
            latest.operator_id !== operatorId || latest.status !== 'CLAIMED') { revokeAssignment(); return; }
        acceptTicket(latest);
        setContextVersion(version => version + 1);
      } });
  }
  async function bookWithSpokenConsent() {
    const confirmation = prepared?.confirmation_request_id;
    if (!callId || typeof revision !== 'number' || typeof confirmation !== 'string' || !rides.createOperatorBooking ||
        !readyToBook || rideLocked) return;
    await runRide({ key: confirmation, operation: 'CREATE_OPERATOR_BOOKING',
      run: () => rides.createOperatorBooking!(callId, confirmation, revision, confirmation),
      apply: async (result) => {
        if (result.call_session_id !== assigned.current || result.confirmation_request_id !== confirmation) throw new Error('Booking response mismatch');
        setBooking(result);
        await refreshCall();
      } });
  }
  async function inviteCustomer(handoffId: string) {
    if (inviting.current || !gateway.inviteVoice) return;
    inviting.current = true;
    setInviteBusy(true);
    const generation = assignmentGeneration.current;
    const current = () => mounted.current && assignmentGeneration.current === generation;
    const key = inviteKey.current ??= crypto.randomUUID();
    try {
      const receipt = await gateway.inviteVoice(handoffId, key);
      const version = ++ticketRead.current;
      const latest = await gateway.get(handoffId);
      if (!current() || version !== ticketRead.current) return;
      if (latest.handoff_request_id !== handoffId || latest.status !== 'CLAIMED' || latest.operator_id !== operatorId) { revokeAssignment(); return; }
      acceptTicket(latest);
      const persisted = voiceInvitation(latest);
      if (persisted && persisted.invitation_id === receipt.invitation_id) inviteKey.current = null;
      else if (persisted?.status !== 'PENDING') {
        setError('Chưa xác nhận được lời mời. Bấm lại để đối soát cùng yêu cầu.');
      }
    } catch (failure) {
      if (!current()) return;
      if (failure instanceof ApiError && [403, 404].includes(failure.status ?? 0)) revokeAssignment();
      else {
        if (failure instanceof ApiError && failure.code === 'PROVIDER_UNAVAILABLE') voice.retry();
        setContextVersion(version => version + 1);
        setError('Chưa xác nhận được lời mời. Bấm lại để đối soát cùng yêu cầu.');
      }
    } finally { inviting.current = false; if (mounted.current) setInviteBusy(false); }
  }
  const resolutionControls = pending && <div className="operator-resolution-controls">
    <button className="button button-secondary" disabled={resolveBusy} onClick={() => { void checkResolve(); }}>Kiểm tra kết thúc hỗ trợ</button>
    {canRetry && <button className="button button-secondary" disabled={resolveBusy} onClick={() => { void resolve(pending.outcome, pending.key); }}>Gửi lại yêu cầu kết thúc</button>}
  </div>;
  if (callId) return <>
    {blocker.state === 'blocked' && <div className="notice"><p>Hãy kiểm tra yêu cầu trước khi chuyển trang.</p><button className="button button-secondary" onClick={() => blocker.reset()}>Ở lại trang</button></div>}
    {!ticket && <Link className="text-link" to="/operator/queue">← Về hàng chờ</Link>}
    {error && <p role="alert" className="operator-workspace-alert">{error}</p>}
    {!ticket && resolutionControls}
    {ticket ? <section className="operator-workspace operator-call-desktop" data-frame="O2" data-map-stage="operator">
      <div className="operator-voice-card operator-call-column urban-map-surface">
        <SidebarControls label="cuộc gọi hỗ trợ" icon="headset" minWidth={1101}
          voiceStatus={offer?.status === 'ACCEPTED' ? voiceRailStatus : offer?.status === 'PENDING' ? 'Chờ khách' : 'Chưa kết nối'} />
        <UrbanMapArtwork surface="neutral" />
        <div className="operator-sidebar-content">
        <Link className="text-link" to="/operator/queue">← Về hàng chờ</Link>
        <motion.header className="active-session-head movie-motion" {...panelMotion}><div><span className="session-live-dot" data-live={ticket.status === 'CLAIMED'} aria-hidden="true"><i /></span>
          <p><small>PHIÊN ĐANG XỬ LÝ</small><strong>#{String(ticket.handoff_request_id).slice(0, 8)}</strong></p></div>
          <span className="session-status-chip">{statusLabel(ticket.status)}</span></motion.header>
        <section className="operator-human-audio" ref={supportAudio} aria-labelledby="operator-audio-title">
          <h2 id="operator-audio-title">Cuộc gọi hỗ trợ</h2>
          <VoicePanel demo={env.demo} human operatorSupport callId={assignedCall ?? undefined} onCompactStatusChange={setVoiceRailStatus}
            suspended={offer?.status !== 'ACCEPTED' || callContext?.status !== 'HUMAN_ACTIVE' || !!pending}
            supportIdleMessage={!voice.human ? 'Thoại hỗ trợ chưa sẵn sàng.'
              : offer?.status === 'PENDING' ? 'Đang chờ khách trả lời' : offer?.status === 'DECLINED' ? 'Khách đã từ chối lời mời'
              : offer?.status === 'ACCEPTED' ? 'Đang đồng bộ cuộc gọi…' : 'Gửi lời mời để trao đổi với khách.'}
            supportSpeech={{ local: localSpeech, remote: remoteSpeech }}
            makeLiveTransport={voice.human ? makeLiveTransport : undefined}
            controlAddon={<>
              {!voice.human && voice.configured && <button type="button" className="button button-secondary" disabled={voice.refreshing}
                onClick={voice.retry}>Kiểm tra kết nối thoại</button>}
              {voice.human && gateway.inviteVoice && ticket.status === 'CLAIMED' && (!offer || offer.status === 'DECLINED') &&
        <button type="button" className="button button-primary" disabled={inviteBusy || !!pending} onClick={() => { void inviteCustomer(callId); }}>{inviteBusy ? 'Đang gửi lời mời…' : 'Mời khách trao đổi'}</button>}
            </>} />
        </section>
        {ticket.status === 'CLAIMED' && (env.demo ? <form className="operator-notes" onSubmit={(event) => {
          event.preventDefault();
          if (draftNote.trim()) { setPreviewNote(draftNote.trim()); setDraftNote(''); }
        }}>
          <label htmlFor="operator-note">Ghi chú nội bộ</label>
          <textarea id="operator-note" value={draftNote} maxLength={500} rows={2} placeholder="Thêm ghi chú nội bộ…"
            onChange={(event) => setDraftNote(event.target.value)} />
          <button className="button button-secondary" disabled={!draftNote.trim()}>Lưu ghi chú mẫu</button>
          {previewNote && <p role="status">Ghi chú mẫu · {previewNote}</p>}
        </form> : <OperatorNotes key={callId} handoffId={callId} />)}
        </div>
      </div>
      <div className="operator-call-map operator-map-column">
      <div className="operator-map-toolbar operator-map-head"><div><small><DesktopIcon name="route" size={18} /> HÀNH TRÌNH PHÁT HIỆN</small>
        <strong>{pickupLabel && dropoffLabel ? `${pickupLabel} → ${dropoffLabel}` : pickupLabel || dropoffLabel || 'Chưa có điểm đón và điểm đến'}</strong></div>
        {ticket.status === 'CLAIMED' && callContext && <button type="button" className="button button-secondary"
          disabled={rideLocked || !!bookingId} aria-expanded={editingRoute} onClick={() => {
            setEditingRoute(!editingRoute);
            if (editingRoute) { setQueries({}); setSearchResults({}); }
            if (!editingRoute) requestAnimationFrame(() => addressInput.current?.focus());
          }}><DesktopIcon name="route" size={19} />{editingRoute ? addressEditsPending ? 'Hủy sửa địa chỉ' : 'Xong chỉnh sửa' : 'Chỉnh sửa tuyến'}</button>}</div>
      <div className="operator-map-wrap">
      {ticket.status === 'CLAIMED' && (env.demo ? <RouteIllustration stageMap route={routeConfirmed} pickup={pickupLabel} dropoff={dropoffLabel} />
        : <RouteMap dark={dark} controls="top-right" quote={mapStops} option={mapRoute} shared={customerFix} stageMap preserveView fitOnRouteChange />)}
      {ticket.status === 'CLAIMED' && <section className="operator-route-summary movie-disclosure" aria-labelledby="operator-route-title">
        <header><div><span aria-hidden="true"><DesktopIcon name="sparkle" size={20} /></span><p><strong id="operator-route-title">Thông tin hành trình</strong></p></div>
          <span className={operatorRouteConfirmed ? 'route-chip confirmed' : 'route-chip'}><DesktopIcon name={operatorRouteConfirmed ? 'check' : 'clock'} size={17} /> {operatorRouteConfirmed ? 'Khách đã xác nhận' : 'Chưa xác nhận trong ca này'}</span></header>
        <div className="operator-summary-route"><div className="operator-summary-rail" aria-hidden="true"><span /><i /><b /></div>
          <div><section><small>ĐIỂM ĐÓN</small><strong>{pickupLabel || 'Chưa có'}</strong></section><section><small>ĐIỂM ĐẾN</small><strong>{dropoffLabel || 'Chưa có'}</strong></section></div></div>
        {customerFix && <p className="operator-shared-location"><DesktopIcon name="pin" size={16} />
          <span><strong>Vị trí khách đã chia sẻ</strong> · Đo lúc <time dateTime={new Date(customerFix.measured_at_ms).toISOString()}>{new Date(customerFix.measured_at_ms).toLocaleTimeString('vi-VN')}</time>
            {' · '}Sai số khoảng {Math.round(customerFix.accuracy_m)} m</span></p>}
        <dl className="operator-route-facts">
          <div><dt>QUÃNG ĐƯỜNG</dt><dd>{chosen?.route ? `${(chosen.route.distance_m / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km` : 'Chưa chọn xe'}</dd></div>
          <div><dt>PHƯƠNG TIỆN</dt><dd>{publicServiceName(chosen?.service_name) || 'Chưa chọn xe'}</dd></div>
          <div><dt>TỔNG CƯỚC</dt><dd className="fare">{chosen ? `${chosen.fare_vnd.toLocaleString('vi-VN')} đ` : 'Chưa có'}</dd></div>
        </dl>
      </section>}
      </div>
      </div><div className="stack operator-actions operator-action-column">
      <SidebarControls label="công cụ đặt xe" icon="car" minWidth={1101} side="end" />
      <header className="operator-action-head movie-disclosure"><span aria-hidden="true"><DesktopIcon name="headset" size={23} /></span><div><small>THAO TÁC PHIÊN</small><h1>Hỗ trợ khách hàng</h1></div></header>
      <p role="status" className="operator-ticket-status">Trạng thái: {statusLabel(ticket.status)}</p>
      <div className="operator-action-scroll" tabIndex={0} role="region" aria-label="Công cụ đặt xe">
      <h2 className="operator-tools-title">Đặt xe qua hỗ trợ</h2>
      {ticket.status === 'CLAIMED' && callContext && <div className="stack operator-tools">
        <div className="operator-ride-settings">
        {rides.updateBookingContext && <label className="operator-booking-for"><input type="checkbox" checked={state?.booking_for === 'OTHER'} disabled={!!pending || !!ridePending || typeof state?.current_booking_id === 'string'} onChange={(event) => { void changeBookingFor(event.target.checked ? 'OTHER' : 'SELF'); }} /> Đặt hộ người khác</label>}
        </div>
        {editingRoute && <div className="operator-address-form">
          {(['PICKUP', 'DROPOFF'] as const).map(slot => {
            const saved = slot === 'PICKUP' ? pickupLabel : dropoffLabel;
            const draft = queries[slot];
            const result = searchResults[slot];
            const staleSharedFix = !!result?.sharedFixKey && result.sharedFixKey !== sharedFixKey;
            const candidates = result && !staleSharedFix && result.query === (draft ?? saved).trim() && result.revision === revision &&
              result.expiresAt > Date.now() ? result.candidates : [];
            return <div key={slot} className="planner-field">
              <span>{slot === 'PICKUP' ? 'Điểm đón' : 'Điểm đến'}</span>
              <AddressField slot={slot} value={draft ?? saved} chosen={draft === undefined && !!saved && !candidates.length} candidates={candidates}
                locked={rideLocked} editable={!rideLocked} callId={assignedCall ?? ''} revision={Number(revision ?? 0)}
                inputRef={slot === 'PICKUP' ? addressInput : undefined} previewAddress={rides.previewAddress}
                onChange={changeAddress} onSearch={(slot, choice) => { void searchAddress(slot, choice); }}
                onSelect={(slot, id) => { void saveDraftAddress(slot, id); }} />
              {staleSharedFix && <p className="planner-field-status" role="status">Vị trí khách đã thay đổi. Bấm tìm lại để dùng vị trí mới.</p>}
              {slot === 'PICKUP' && customerFix && rides.suggestPickupLocation && state?.booking_for === 'SELF' && <button
                type="button" className="button button-secondary operator-find-shared" disabled={rideLocked || !!bookingId || !!booking}
                onClick={() => { void searchPickupFromCustomerLocation(); }}><DesktopIcon name="pin" size={16} /> Tìm địa chỉ từ vị trí khách</button>}
            </div>;
          })}
        </div>}
        {!operatorRouteConfirmed && !bookingId && !booking && <p className="operator-hint">Đọc lại điểm đón và điểm đến, rồi chờ khách xác nhận qua thoại trong ca này.</p>}
        {!operatorRouteConfirmed && !bookingId && !booking && rides.confirmOperatorRoute && <button className="button button-primary" disabled={rideLocked || addressEditsPending || !pickupLabel || !dropoffLabel}
          onClick={() => { void confirmSpokenRoute(); }}>Khách đã xác nhận hai điểm</button>}
        {operatorRouteConfirmed && !bookingId && !booking && (!quoteReady || !!prepared && !confirmationReady) &&
          <button className="button button-primary" disabled={rideLocked || addressEditsPending} onClick={() => { void quoteRide(); }}>{quote ? 'Lấy báo giá mới' : 'Lấy báo giá cho khách'}</button>}
        {operatorRouteConfirmed && !bookingId && !booking && quoteReady && Array.isArray(quote?.options) && quote.options.map((item: RideObject) => <button className="button button-secondary" key={String(item.option_id)}
          aria-pressed={item.option_id === prepared?.selected_option_id}
          disabled={rideLocked || addressEditsPending || item.vehicle_ready !== true} onClick={() => { void prepare(String(item.option_id)); }}>{publicServiceName(item.service_name)} · {Number(item.fare_vnd).toLocaleString('vi-VN')} đ</button>)}
        {readyToBook && <p className="operator-prepared">{String(prepared.summary_text)}</p>}
      </div>}
      </div>
      {ticket.status === 'CLAIMED' && <div className="operator-session-actions operator-primary-actions">
        {readyToBook && rides.createOperatorBooking && <div className="operator-prepared operator-booking-footer">
          <p className="operator-booking-total" role="status"><span>{publicServiceName(chosen.service_name)}</span><strong>{chosen.fare_vnd.toLocaleString('vi-VN')} đ</strong></p>
          <button className="button button-primary" disabled={rideLocked}
            onClick={() => { void bookWithSpokenConsent(); }}>Khách đã đồng ý · Đặt xe</button>
        </div>}
        {(bookingId || booking) && <p className="operator-prepared" role="status">
          {booking?.status === 'CONFIRMED' ? <>Đã xác nhận chuyến · <strong>{publicBookingCode(booking.booking_code)}</strong></>
            : booking?.status === 'FAILED' ? 'Đặt xe chưa thành công.' : 'Đang kiểm tra kết quả đặt xe…'}
        </p>}
        {booking?.status === 'CONFIRMED' && <dl className="gsm:m-0 gsm:text-sm">
          {assignmentDetails(bookingAssignment(booking)).map(([label, value]) =>
            <div key={label}><dt className="gsm:inline">{label}: </dt><dd className="gsm:m-0 gsm:inline">{value}</dd></div>)}
          {!bookingAssignment(booking) && <div><dt className="gsm:inline">Phân xe: </dt><dd className="gsm:m-0 gsm:inline">Đang chờ thông tin xe</dd></div>}
        </dl>}
        <div className="operator-call-actions">
        {!env.humanRelayQa && <button className="button button-secondary return-ai-button" disabled={!!pending || !!ridePending || rideBusy} onClick={() => { void resolve('RESUME_AGENT'); }}><DesktopIcon name="sparkle" size={21} />Trả về AI</button>}
        <button className="button button-danger end-session-button" disabled={!!pending || !!ridePending || rideBusy} onClick={() => endDialog.current?.showModal()}><DesktopIcon name="hangup" size={20} />{resolveBusy && pending?.outcome === 'END_CALL' ? 'Đang kết thúc…' : 'Kết thúc cuộc gọi'}</button>
        </div>
        <dialog ref={endDialog} className="panel end-call-dialog movie-warning-dialog" aria-labelledby="end-call-title" aria-describedby="end-call-description">
          <div className="end-call-signal" aria-hidden="true">
            <svg viewBox="0 0 320 48" preserveAspectRatio="none"><path pathLength="1" d="M0 24H32l5-4 5 8 6-16 6 23 5-15 5 4h14l5-3 5 6 5-12 5 21 5-16 5 4h104l5-4 5 16 5-21 5 12 5-6 5 3h14l5-4 5 15 6-23 6 16 5-8 5 4H320" /></svg>
            <span><DesktopIcon name="hangup" size={26} /></span>
          </div>
          <h2 id="end-call-title">Kết thúc cuộc gọi hỗ trợ?</h2>
          <p id="end-call-description">Khách sẽ rời phiên hỗ trợ hiện tại.</p>
          <form method="dialog" className="button-row" onSubmit={(event) => {
            if ((event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'end') void resolve('END_CALL');
          }}>
            <button className="button button-secondary" value="cancel" autoFocus>Hủy</button>
            <button className="button button-danger" value="end"><DesktopIcon name="hangup" size={17} />Xác nhận kết thúc</button>
          </form>
        </dialog>
        <p className="operator-action-note"><DesktopIcon name="shield" size={17} /> {env.humanRelayQa ? 'Thao tác kết thúc được gửi lên hệ thống kèm mã yêu cầu.' : 'Thao tác trả về hoặc kết thúc được gửi lên hệ thống kèm mã yêu cầu.'}</p></div>}
      {resolutionControls}
      {ridePending && <><button className="button button-secondary" disabled={rideBusy} onClick={() => { void checkRide(); }}>Kiểm tra yêu cầu hỗ trợ</button>{canRetryRide && <button className="button button-secondary" disabled={rideBusy} onClick={() => { void runRide(ridePending); }}>Gửi lại cùng mã hỗ trợ</button>}</>}
    </div></section> : !error && <p role="status">Đang tải ngữ cảnh…</p>}
  </>;
  return <div className="empty-state"><h1>Chưa có yêu cầu hỗ trợ</h1><Link className="button button-primary" to="/operator/queue">Về hàng chờ</Link></div>;
}
