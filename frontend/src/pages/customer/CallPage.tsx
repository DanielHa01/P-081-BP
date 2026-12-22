import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { panelMotion, pressMotion } from '@/shared/motion/movie-motion';
import { TranscriptPanel, VoiceControlDock, VoicePanel, LiveKitVoiceTransport, WebSocketVoiceTransport, type CallPhase, type VoiceDeviceLocationRequest } from '@/modules/voice';
import { BookingPanel, pickupCallForReload, useRideGateway, useRideSession, type CallStartRequest } from '@/modules/booking';
import { env } from '@/shared/config';
import { useCallback, useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from 'react';
import { createPortal } from 'react-dom';
import { CustomerHandoff, useSupportGateway, useSupportSession, voiceInvitation } from '@/modules/handoff';
import { useVoiceCapabilities } from '@/shared/config/useVoiceCapabilities';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '@/shared/api';
import { usePendingNavigation } from '@/shared/lib/usePendingNavigation';
import { usePendingStatus } from '@/shared/lib/PendingProvider';
import { useAuth } from '@/modules/auth';
import { PetMascot } from '@/shared/assets/PetMascot';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { ReconciliationDialog } from '@/shared/ui/ReconciliationDialog';
import { useHandoffPolling } from './useHandoffPolling';
import { SupportJourney } from './SupportJourney';
import './customer-ride.css';
import './voice-call-screen.css';
import './handoff-screen.css';

const desktopVoiceQuery = '(min-width: 961px)';
const compactVoiceQuery = '(min-width: 901px) and (max-width: 960px) and (min-height: 500px) and (orientation: landscape)';
const connectedSupportPhases: CallPhase[] = ['ready', 'listening', 'processing', 'speaking'];
function subscribeOnline(listener: () => void) {
  window.addEventListener('online', listener);
  window.addEventListener('offline', listener);
  return () => { window.removeEventListener('online', listener); window.removeEventListener('offline', listener); };
}
function subscribeDesktopVoice(listener: () => void) {
  const queries = [desktopVoiceQuery, compactVoiceQuery].map(query => window.matchMedia(query));
  for (const query of queries) query.addEventListener('change', listener);
  return () => {
    for (const query of queries) query.removeEventListener('change', listener);
  };
}
function voiceLayout() {
  if (window.matchMedia(desktopVoiceQuery).matches) return 'desktop';
  return window.matchMedia(compactVoiceQuery).matches ? 'compact' : 'stacked';
}

export function CallPage() {
  const support = useSupportGateway();
  const rides = useRideGateway();
  const location = useLocation();
  const navigate = useNavigate();
  const { session } = useAuth();
  const pendingContext = usePendingStatus();
  const actorId = session?.user.id;
  const recovery = pendingContext?.bookingRecovery;
  const rememberedCallId = actorId ? pendingContext?.activeCalls[actorId] : undefined;
  const rememberedHandoffId = actorId ? pendingContext?.activeHandoffs[actorId] : undefined;
  const rememberCall = pendingContext?.rememberCall;
  const rememberHandoff = pendingContext?.rememberHandoff;
  const { activeCallId, setActiveCallId } = useRideSession();
  const rebookCallId = (location.state as { rebookCallId?: string } | null)?.rebookCallId;
  const initialCallId = recovery?.callId ?? rebookCallId ?? activeCallId ?? rememberedCallId ??
    (env.demo ? undefined : pickupCallForReload(actorId));
  const { activeHandoff: handoff, setActiveHandoff: setHandoff, voiceAnswer, setVoiceAnswer } = useSupportSession();
  const [callId, setCallId] = useState<string | null>(initialCallId ?? null);
  const activeCallRef = useRef(callId);
  const startFocus = useRef<HTMLElement | null>(null);
  const startButton = useRef<HTMLButtonElement>(null);
  const focusHome = useRef(false);
  const callMain = useRef<HTMLDivElement>(null);
  const startSupportVoice = useRef<(() => void) | null>(null);
  const [supportVoiceDock, setSupportVoiceDock] = useState<HTMLDivElement | null>(null);
  const [supportMapDock, setSupportMapDock] = useState<HTMLDivElement | null>(null);
  const [localSpeech, setLocalSpeech] = useState(false);
  const [remoteSpeech, setRemoteSpeech] = useState(false);
  const [syncInterrupted, setSyncInterrupted] = useState(false);
  const online = useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);
  const supportMicDock = useRef<HTMLDivElement | null>(null);
  const bindSupportVoiceDock = useCallback((node: HTMLDivElement | null) => {
    supportMicDock.current = node;
    setSupportVoiceDock(node);
  }, []);
  const [supportPhase, setSupportPhase] = useState<CallPhase>('idle');
  const [supportRailStatus, setSupportRailStatus] = useState('');
  const [assistantRailStatus, setAssistantRailStatus] = useState('');
  const [supportClock, setSupportClock] = useState<{ id: string; startedAt: number; endedAt?: number } | null>(null);
  const [invitation, setInvitation] = useState<{ id: string } | null>(() =>
    location.state?.openSupportInvitation && voiceInvitation(handoff)?.status === 'PENDING'
      ? { id: voiceInvitation(handoff)!.invitation_id } : null);
  const answering = useRef(false);
  const answerAttempt = useRef<{ id: string; status: 'ACCEPTED' | 'DECLINED'; key: string } | null>(null);
  const [answerBusy, setAnswerBusy] = useState(false);
  const invitationRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!invitation) return;
    const timer = window.setTimeout(() => {
      if (invitationRef.current?.contains(document.activeElement)) {
        document.getElementById('handoff-header-button')?.focus();
      }
      setInvitation(null);
    }, 4000);
    return () => window.clearTimeout(timer);
  }, [invitation]);
  const [fixtureMessage, setFixtureMessage] = useState<{ id: string; text: string } | null>(null);
  const [manualDock, setManualDock] = useState<HTMLDivElement | null>(null);
  const [voiceActions, setVoiceActions] = useState<HTMLDivElement | null>(null);
  const [headerDock, setHeaderDock] = useState<HTMLElement | null>(null);
  useEffect(() => { setHeaderDock(document.getElementById('customer-call-header-actions')); }, []);
  const reduced = useReducedMotion();
  const railLayout = useSyncExternalStore(subscribeDesktopVoice, voiceLayout, () => 'stacked');
  const [toast, setToast] = useState<{ message: string; tone?: 'warning' } | null>(() =>
    location.state?.justSignedIn ? { message: 'Đăng nhập thành công' } : null);
  useEffect(() => {
    if (location.state?.justSignedIn) {
      const state = { ...location.state };
      delete state.justSignedIn;
      navigate(location.pathname + location.search + location.hash, { replace: true, state });
    }
  }, [location, navigate]);
  const notify = useCallback((message: string, tone?: 'warning') => {
    setToast(previous => previous?.message === message && previous.tone === tone ? previous : { message, tone });
  }, []);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4000);
    return () => window.clearTimeout(timer);
  }, [toast]);
  const [startRequest, setStartRequest] = useState<CallStartRequest>({ id: 0, support: false });
  const [fareVoiceTarget, setFareVoiceTarget] = useState<HTMLDivElement | null>(null);
  const [floatingVoiceTarget, setFloatingVoiceTarget] = useState<HTMLDivElement | null>(null);
  const requestStart = (support: boolean) => setStartRequest((old) => ({ id: old.id + 1, support }));
  useEffect(() => {
    const source = startFocus.current;
    if (!callId || !source) return;
    startFocus.current = null;
    if (document.activeElement === document.body || document.activeElement === source) callMain.current?.querySelector<HTMLElement>('.voice-panel h2')?.focus();
  }, [callId]);
  const [serverCallStatus, setServerCallStatus] = useState('');
  const [customerSpeaking, setCustomerSpeaking] = useState(false);
  const [audible, setAudible] = useState(false);
  const [voiceResolving, setVoiceResolving] = useState(false);
  const [voiceRevision, setVoiceRevision] = useState(0);
  const [voiceLocationRequest, setVoiceLocationRequest] = useState<VoiceDeviceLocationRequest | null>(null);
  const [handoffEvent, setHandoffEvent] = useState<{ callId: string; id?: string } | null>(null);
  const assistantMicLevel = useCallback((level: number) => {
    callMain.current?.style.setProperty('--mic-level', String(level));
    setCustomerSpeaking(speaking => level > (speaking ? .065 : .12));
  }, []);
  const makeLiveTransport = useCallback((human = false) => new WebSocketVoiceTransport({
    origin: env.voiceWsOrigin,
    role: 'CUSTOMER',
    requireHumanController: human,
    continuousTurns: env.voiceTurnTaking,
    issueTicket: rides.issueStreamTicket,
    getCall: rides.getCall,
    listEvents: rides.listEvents,
    onMicLevel: (level) => {
      callMain.current?.parentElement?.style.setProperty('--support-mic-level', String(level));
      supportMicDock.current?.style.setProperty('--support-mic-level', String(level));
      if (human) {
        callMain.current?.style.setProperty('--mic-level', String(level));
        setLocalSpeech((speaking) => level > (speaking ? .065 : .12));
      } else assistantMicLevel(level);
    },
    onRemoteLevel: (level) => {
      if (!human) {
        callMain.current?.style.setProperty('--support-remote-level', String(level));
        callMain.current?.parentElement?.style.setProperty('--support-remote-level', String(level));
        return;
      }
      supportMicDock.current?.style.setProperty('--support-remote-level', String(level));
      setRemoteSpeech((speaking) => level > (speaking ? .06 : .1));
    },
    onPlaybackActivity: setAudible,
    onServerChange: (event, payload) => {
      setVoiceRevision((revision) => revision + 1);
      const id = activeCallRef.current;
      if (!id) return;
      if (event === 'server.handoff.updated' && typeof payload.handoff_id === 'string') {
        setHandoffEvent({ callId: id, id: payload.handoff_id });
      } else if (human) setHandoffEvent({ callId: id });
    },
  }), [assistantMicLevel, rides]);
  const makeSupportTransport = useCallback(() => makeLiveTransport(true), [makeLiveTransport]);
  const handleCall = useCallback((id: string | null, status?: string) => {
    if (!env.demo && pickupCallForReload(actorId) !== (id ?? undefined)) pickupCallForReload(actorId, id);
    if (id !== activeCallId) { setHandoff(null); setFixtureMessage(null); setVoiceResolving(false); }
    if (!id && activeCallRef.current) {
      focusHome.current = true;
      supportEpoch.current += 1;
      setCallClosed(false); setEndStatus(''); setSupportError('');
    }
    if (activeCallRef.current !== id) setVoiceLocationRequest(null);
    activeCallRef.current = id;
    setCallId(id); setActiveCallId(id); setServerCallStatus(status ?? '');
    if (actorId) {
      if (rememberedHandoffId && rememberedCallId !== id) rememberHandoff?.(actorId, null);
      rememberCall?.(actorId, id);
    }
    if (location.state && typeof location.state === 'object' && 'rebookCallId' in location.state) {
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [activeCallId, setActiveCallId, setHandoff, actorId, rememberedCallId, rememberedHandoffId, rememberCall, rememberHandoff, location.pathname, location.state, navigate]);
  const [callClosed, setCallClosed] = useState(false);
  const [panelVersion, setPanelVersion] = useState(0);
  const [endStatus, setEndStatus] = useState('');
  const [canRetryEnd, setCanRetryEnd] = useState(false);
  const endRequest = useRef<{ callId: string; key: string } | null>(null);
  useEffect(() => { if (endStatus && !endRequest.current) notify(endStatus); }, [endStatus, notify]);
  const endFlight = useRef(false);
  const [supportError, setSupportError] = useState('');
  const [pendingRide, setPendingRide] = useState(false);
  const [decisionActive, setDecisionActive] = useState(false);
  useEffect(() => {
    if (callId || decisionActive || pendingRide || !focusHome.current) return;
    focusHome.current = false;
    startButton.current?.focus();
  }, [callId, decisionActive, pendingRide]);
  const [planning, setPlanning] = useState(false);
  const [canRetrySupport, setCanRetrySupport] = useState(false);
  const [refreshingSupport, setRefreshingSupport] = useState(false);
  const pendingSupport = useRef<{ operation: 'CREATE_HANDOFF' | 'WITHDRAW_HANDOFF'; callId: string; revision: number; key: string; handoffId?: string } | null>(null);
  const supportWrite = useRef(false);
  const [withdrawingSupport, setWithdrawingSupport] = useState(false);
  const observedSupport = useRef(new Map<string, string>());
  const supportRead = useRef<Promise<void> | null>(null);
  const supportEpoch = useRef(0);
  useEffect(() => () => { supportEpoch.current += 1; }, []);
  const hasPending = pendingRide || !!pendingSupport.current || !!endRequest.current;
  const blocker = usePendingNavigation(hasPending);
  const navigationBlocked = blocker.state === 'blocked';
  const stay = blocker.state === 'blocked' ? blocker.reset : undefined;
  useEffect(() => { if (!hasPending && navigationBlocked) stay?.(); }, [hasPending, navigationBlocked, stay]);
  const restoringSupport = !handoff && !!rememberedHandoffId && rememberedCallId === callId;
  const suspended = callClosed || restoringSupport || ['WAITING_HUMAN', 'HUMAN_ACTIVE', 'ENDED'].includes(serverCallStatus) ||
    ['WAITING', 'CLAIMED', 'PROCESSING', 'UNKNOWN'].includes(String(handoff?.status));
  const humanVoice = serverCallStatus === 'HUMAN_ACTIVE' || handoff?.status === 'CLAIMED';
  const voice = useVoiceCapabilities();
  const makeAssistantTransport = useCallback(() => (env.stagingLiveKit || voice.liveKit) && !humanVoice
    ? new LiveKitVoiceTransport({
      getCall: rides.getCall, startWithMedia: true, resumeAfterRefresh: true,
      onMicLevel: assistantMicLevel,
      onPlaybackActivity: setAudible,
      onCallChange: () => setVoiceRevision((revision) => revision + 1),
      onDeviceLocationRequest: (request) => {
        if (activeCallRef.current !== request.callId) return;
        setVoiceLocationRequest(request);
        setVoiceRevision((revision) => revision + 1);
      },
      onCleanupFailure: () => notify('Microphone đã tắt. Hệ thống đang dọn phiên thoại cũ.', 'warning'),
    })
    : makeLiveTransport(), [assistantMicLevel, humanVoice, makeLiveTransport, notify, rides, voice.liveKit]);
  const waitingForSupport = handoff?.status === 'WAITING';
  const claimedSupport = handoff?.status === 'CLAIMED';
  const recoveringSupport = !handoff && ['WAITING_HUMAN', 'HUMAN_ACTIVE'].includes(serverCallStatus);
  const checkingSupport = recoveringSupport || handoff?.status === 'PROCESSING' || handoff?.status === 'UNKNOWN';
  const supportActive = waitingForSupport || claimedSupport || checkingSupport;
  const supportHome = supportActive && location.state?.showCallHome === true;
  const showingSupport = supportActive && !supportHome;
  useEffect(() => {
    if (supportHome) setVoiceAnswer(null);
  }, [setVoiceAnswer, supportHome]);
  const invitationId = claimedSupport && !callClosed && serverCallStatus !== 'ENDED' && typeof handoff.handoff_request_id === 'string'
    ? handoff.handoff_request_id : null;
  const offer = invitationId ? voiceInvitation(handoff) : null;
  const answer = offer?.status === 'ACCEPTED' && voiceAnswer?.id === offer.invitation_id ? voiceAnswer : null;
  const updateSupportPhase = useCallback((phase: CallPhase) => {
    setSupportPhase(phase);
    if (invitationId && connectedSupportPhases.includes(phase)) {
      setSupportClock((previous) => previous?.id === invitationId ? previous : { id: invitationId, startedAt: Date.now() });
    }
  }, [invitationId]);
  const ticketClock = supportClock?.id === handoff?.handoff_request_id ? supportClock : null;
  const hasInvitation = offer?.status === 'PENDING';
  const showInvitation = hasInvitation && invitation?.id === offer.invitation_id;
  const voiceConfigured = voice.human;
  const handoffContext = handoff?.context;
  const contextSent = handoffContext !== null && typeof handoffContext === 'object'
    && 'summary_redacted' in handoffContext && typeof handoffContext.summary_redacted === 'string';
  const voiceSuspended = callClosed || serverCallStatus === 'ENDED' || supportHome || (suspended && !humanVoice);
  const conversationState = offer?.status === 'DECLINED' ? 'declined' : !answer ? 'invited'
    : supportPhase === 'reconnecting' ? 'reconnecting'
    : supportPhase === 'connecting' ? 'connecting'
    : connectedSupportPhases.includes(supportPhase) ? 'connected'
    : supportPhase === 'error' ? 'interrupted' : 'idle';
  function openSupport() {
    if (supportHome || location.search !== '?view=support') {
      navigate({ pathname: location.pathname, search: '?view=support' }, { replace: true, state: null });
    }
  }
  const openAcceptedSupport = useEffectEvent(openSupport);
  const offerId = offer?.invitation_id;
  const offerStatus = offer?.status;
  useEffect(() => {
    const attempt = answerAttempt.current;
    if (!attempt || attempt.id !== offerId || offerStatus !== attempt.status) return;
    answerAttempt.current = null;
    if (offerStatus === 'ACCEPTED') openAcceptedSupport();
  }, [offerId, offerStatus]);
  function openInvitation() {
    if (offer?.status !== 'PENDING') return;
    if (!showInvitation) setInvitation({ id: offer.invitation_id });
    requestAnimationFrame(() => invitationRef.current?.querySelector<HTMLButtonElement>('button:not(:disabled)')?.focus());
  }
  async function answerInvitation(accepted: boolean) {
    if (!invitationId || offer?.status !== 'PENDING' || !support.answerVoice || answering.current) return;
    const status = accepted ? 'ACCEPTED' : 'DECLINED';
    const id = offer.invitation_id;
    const existing = answerAttempt.current;
    const attempt = existing?.id === id && existing.status === status ? existing : { id, status, key: crypto.randomUUID() } as const;
    answerAttempt.current = attempt;
    const epoch = supportEpoch.current;
    answering.current = true;
    setAnswerBusy(true);
    try {
      const result = await support.answerVoice(invitationId, id, status, attempt.key);
      if (supportEpoch.current !== epoch || activeCallRef.current !== callId) return;
      if (result.invitation_id !== id || result.status !== status) throw new Error('Invitation requires reconciliation');
      setInvitation(null);
      await supportRead.current;
      await refreshSupport();
    } catch {
      if (supportEpoch.current !== epoch || activeCallRef.current !== callId) return;
      await supportRead.current;
      await refreshSupport();
      notify('Chưa xác nhận được phản hồi. Kiểm tra trạng thái trước khi thử lại.');
    } finally { answering.current = false; setAnswerBusy(false); }
  }
  async function endCall() {
    if (!callId || pendingRide || !!pendingSupport.current || endFlight.current) return;
    endFlight.current = true;
    supportEpoch.current += 1;
    const pending = endRequest.current ?? { callId, key: crypto.randomUUID() };
    endRequest.current = pending; setCallClosed(true);
    try {
      const result = await rides.endCall(pending.callId, 'CUSTOMER_ENDED', pending.key);
      if (result.status === 'ENDED') completeEnd(pending.callId, result.ended_at);
      else setEndStatus('Đang xác minh kết thúc cuộc gọi.');
    } catch { setEndStatus('Chưa xác định được kết quả kết thúc. Hãy kiểm tra trạng thái.'); }
    finally { endFlight.current = false; }
  }
  async function refreshEnd() {
    const pending = endRequest.current;
    if (!pending || endFlight.current) return;
    endFlight.current = true;
    try {
      const result = await rides.getCall(pending.callId);
      if (result.status === 'ENDED') completeEnd(pending.callId, result.ended_at);
      else {
        const operation = await rides.getOperation(pending.key, 'END_CALL');
        if (operation.status === 'FAILED') { endRequest.current = null; setCallClosed(false); setEndStatus('Yêu cầu kết thúc thất bại.'); }
        else setEndStatus('Yêu cầu kết thúc đang xử lý.');
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) { setCanRetryEnd(true); setEndStatus('Chưa tìm thấy yêu cầu kết thúc. Có thể gửi lại cùng mã.'); }
      else setEndStatus('Không thể kiểm tra trạng thái cuộc gọi.');
    } finally { endFlight.current = false; }
  }
  function completeEnd(id: string, ended: unknown) {
    support.onCallEnded?.(id);
    if (actorId) rememberHandoff?.(actorId, null);
    endRequest.current = null;
    setCanRetryEnd(false);
    setEndStatus('Cuộc gọi đã kết thúc.');
    const time = typeof ended === 'string' ? Date.parse(ended) : NaN;
    setSupportClock((previous) => previous ? { ...previous, endedAt: Number.isFinite(time) ? time : Date.now() } : null);
  }
  async function requestSupport(callId: string, revision: number) {
    if (supportWrite.current || endRequest.current || pendingRide || (pendingSupport.current && pendingSupport.current.operation !== 'CREATE_HANDOFF')) return;
    supportWrite.current = true;
    supportEpoch.current += 1;
    const pending = pendingSupport.current ?? { operation: 'CREATE_HANDOFF' as const, callId, revision, key: crypto.randomUUID() };
    pendingSupport.current = pending;
    try {
      const result = await support.create(pending.callId, pending.revision, pending.key);
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== pending.key || result.operation !== 'CREATE_HANDOFF') throw new Error('Operation mismatch');
        setHandoff({ status: 'PROCESSING' });
      } else {
        if (result.status !== 'WAITING' || result.call_session_id !== pending.callId ||
            typeof result.handoff_request_id !== 'string') throw new Error('Invalid handoff');
        setHandoff(result); pendingSupport.current = null;
        if (actorId) rememberHandoff?.(actorId, result.handoff_request_id, pending.callId);
      }
      setCanRetrySupport(false); setSupportError('');
    } catch (error) {
      setCanRetrySupport(false);
      if (error instanceof ApiError && error.status && error.status >= 400 && error.status < 500 &&
          error.status !== 408 && error.code !== 'IDEMPOTENCY_CONFLICT') {
        pendingSupport.current = null;
        setHandoff(null);
        setSupportError('Không gửi được yêu cầu hỗ trợ. Bác có thể tiếp tục với trợ lý hoặc thử lại.');
      } else {
        setHandoff({ status: 'UNKNOWN' });
        setSupportError('Chưa xác định được yêu cầu hỗ trợ. Vui lòng kiểm tra trạng thái.');
      }
    } finally { supportWrite.current = false; }
  }
  async function withdraw() {
    if (supportWrite.current || (pendingSupport.current && pendingSupport.current.operation !== 'WITHDRAW_HANDOFF') ||
        !handoff || (handoff.status !== 'WAITING' && !pendingSupport.current) ||
        typeof handoff.handoff_request_id !== 'string' || !handoff.context || typeof handoff.context !== 'object' || !('context_revision' in handoff.context) || typeof handoff.context.context_revision !== 'number') return;
    supportWrite.current = true;
    setWithdrawingSupport(true);
    supportEpoch.current += 1;
    const pending = pendingSupport.current ?? { operation: 'WITHDRAW_HANDOFF' as const, callId: String(handoff.call_session_id),
      revision: handoff.context.context_revision, key: crypto.randomUUID(), handoffId: handoff.handoff_request_id };
    pendingSupport.current = pending;
    try {
      const result = await support.withdraw(pending.handoffId!, pending.revision, pending.key);
      if (result.kind === 'OPERATION') {
        if (result.idempotency_key !== pending.key || result.operation !== 'WITHDRAW_HANDOFF') throw new Error('Operation mismatch');
        setHandoff({ ...handoff, status: 'PROCESSING' });
      }
      else {
        if (result.status !== 'CANCELLED' || result.call_session_id !== pending.callId) throw new Error('Unexpected withdrawal');
        pendingSupport.current = null;
        setCanRetrySupport(false);
        await applyHandoff(result, () => activeCallRef.current === pending.callId).catch(() => {
          setSupportError('Đã rút yêu cầu. Cập nhật trạng thái để tải lại cuộc gọi.');
        });
        return;
      }
      setSupportError(''); setCanRetrySupport(false);
    } catch (error) {
      if (error instanceof ApiError && ['HANDOFF_NOT_WAITING', 'HANDOFF_ALREADY_CLAIMED', 'STALE_CONTEXT'].includes(error.code ?? '')) {
        pendingSupport.current = null;
        try {
          await supportRead.current;
          const latest = await support.get(handoff.handoff_request_id);
          if (latest.call_session_id === pending.callId && activeCallRef.current === pending.callId) {
            await applyHandoff(latest, () => activeCallRef.current === pending.callId);
          }
        } catch { /* Keep the last known state until the next synchronization. */ }
        setSupportError('Trạng thái hỗ trợ đã thay đổi.');
      } else {
        setHandoff({ ...handoff, status: 'UNKNOWN' });
        setSupportError('Chưa xác định được yêu cầu quay lại AI. Vui lòng kiểm tra trạng thái.');
      }
    } finally { supportWrite.current = false; setWithdrawingSupport(false); }
  }
  async function refreshSupport(isCurrent = () => true, automatic = false, eventId?: string): Promise<void> {
    if (supportRead.current) return supportRead.current;
    if (supportWrite.current || (automatic && !navigator.onLine)) return;
    const epoch = supportEpoch.current;
    const current = () => isCurrent() && supportEpoch.current === epoch && activeCallRef.current === callId && !callClosed;
    const read = readSupport(current, automatic, eventId).finally(() => { supportRead.current = null; });
    supportRead.current = read;
    return read;
  }
  async function readSupport(current: () => boolean, automatic: boolean, eventId?: string) {
    if (pendingSupport.current) {
      if (automatic) return;
      try {
        const operation = await rides.getOperation(pendingSupport.current.key, pendingSupport.current.operation);
        if (!current() || !pendingSupport.current) return;
        const resourceId = typeof operation.resource_id === 'string' ? operation.resource_id : pendingSupport.current.handoffId;
        if (operation.status === 'SUCCEEDED' && resourceId) {
          const latest = await support.get(resourceId);
          if (!current() || latest.call_session_id !== callId) return;
          await applyHandoff(latest, current, true);
          if (!current()) return;
          pendingSupport.current = null;
          if (actorId) rememberHandoff?.(actorId, latest.status === 'WAITING' || latest.status === 'CLAIMED' ? resourceId : null, callId ?? undefined);
          setSupportError('');
        } else if (operation.status === 'FAILED') {
          const latest = pendingSupport.current.handoffId ? await support.get(pendingSupport.current.handoffId) : null;
          if (!current()) return;
          setHandoff(latest);
          pendingSupport.current = null; setCanRetrySupport(false); setSupportError('Yêu cầu hỗ trợ đã thất bại.');
        } else setSupportError('Yêu cầu hỗ trợ đang được xử lý.');
      } catch (error) {
        if (!current()) return;
        if (error instanceof ApiError && error.status === 404) {
          setCanRetrySupport(true); setSupportError('Chưa tìm thấy yêu cầu; có thể gửi lại cùng mã yêu cầu.');
        } else setSupportError('Không thể kiểm tra yêu cầu hỗ trợ.');
      }
      return;
    }
    let id = eventId ?? handoff?.handoff_request_id;
    try {
      // A restored call may outlive the browser's remembered handoff ID.
      if (typeof id !== 'string' && callId && recoveringSupport) {
        let cursor = 0;
        while (current()) {
          const page = await rides.listEvents(callId, cursor);
          if (!current()) return;
          for (const event of Array.isArray(page.events) ? page.events : []) {
            if (event.call_session_id === callId && event.event_type === 'server.handoff.updated' &&
                typeof event.payload?.handoff_id === 'string') id = event.payload.handoff_id;
          }
          if (!page.has_more) break;
          if (typeof page.next_after_seq !== 'number' || page.next_after_seq <= cursor) throw new Error('Invalid event cursor');
          cursor = page.next_after_seq;
        }
      }
      if (!current()) return;
      if (typeof id !== 'string') {
        if (recoveringSupport) setSupportError('Chưa tải được yêu cầu hỗ trợ. Bác có thể cập nhật trạng thái để thử lại.');
        return;
      }
      const latest = await support.get(id);
      if (!current() || pendingSupport.current || (handoff?.handoff_request_id && handoff.handoff_request_id !== id)) return;
      if (latest.call_session_id !== callId || latest.handoff_request_id !== id) {
        if (actorId && eventId && eventId === rememberedHandoffId) rememberHandoff?.(actorId, null);
        return;
      }
      setSyncInterrupted(false);
      await applyHandoff(latest, current, !automatic || !!eventId);
    } catch (error) {
      if (!current()) return;
      if (actorId && eventId && eventId === rememberedHandoffId && error instanceof ApiError && error.status === 404) {
        rememberHandoff?.(actorId, null);
      }
      setSyncInterrupted(true);
      if (!automatic) setSupportError('Không thể cập nhật trạng thái hỗ trợ.');
    }
  }
  async function applyHandoff(latest: NonNullable<typeof handoff>, current: () => boolean, syncCall = false) {
    if (!current()) return;
    const latestId = latest.handoff_request_id;
    if (typeof latestId !== 'string') return;
    const previous = observedSupport.current.get(latestId);
    if (previous && handoff?.handoff_request_id && handoff.handoff_request_id !== latestId) return;
    if ((previous === 'CLAIMED' && latest.status === 'WAITING') ||
        ((previous === 'RESOLVED' || previous === 'CANCELLED') && latest.status !== previous)) return;
    const previousContext = handoff?.context as Record<string, unknown> | undefined;
    const nextContext = latest.context as Record<string, unknown> | undefined;
    if (handoff?.handoff_request_id === latestId && latest.status === handoff?.status &&
        ['context_revision', 'last_event_seq'].some((field) => typeof previousContext?.[field] === 'number' &&
          typeof nextContext?.[field] === 'number' && nextContext[field] < previousContext[field])) return;
    if (latest.status === 'CANCELLED' && previous !== 'CANCELLED') notify('Đã rút yêu cầu hỗ trợ.');
    observedSupport.current.set(latestId, String(latest.status));
    const active = latest.status === 'WAITING' || latest.status === 'CLAIMED';
    if (!active && typeof latest.call_session_id === 'string') {
      setHandoff(latest);
      const end = typeof latest.resolved_at === 'string' ? Date.parse(latest.resolved_at) : NaN;
      setSupportClock((previous) => previous?.id === latestId ? { ...previous, endedAt: Number.isFinite(end) ? end : Date.now() } : previous);
      if (actorId) rememberHandoff?.(actorId, null);
      // A terminal ticket stops its poll. Let the mounted booking panel read the
      // resumed or ended call, including its current route revision, independently.
      setVoiceRevision((value) => value + 1);
    } else {
      setHandoff(latest);
      const nextOffer = voiceInvitation(latest);
      if (nextOffer?.status === 'PENDING' && voiceInvitation(handoff)?.invitation_id !== nextOffer.invitation_id) {
        setInvitation({ id: nextOffer.invitation_id });
      }
      if (actorId && typeof latest.call_session_id === 'string') rememberHandoff?.(actorId, latestId, latest.call_session_id);
      const contextChanged = ['context_revision', 'quote_id', 'confirmation_request_id', 'booking_id']
        .some((field) => previousContext?.[field] !== nextContext?.[field]);
      if (latest.status === 'CLAIMED' && (syncCall || previous !== 'CLAIMED' || contextChanged)) {
        setVoiceRevision((value) => value + 1);
      }
    }
    setSupportError('');
  }
  const synchronizeHandoffEvent = useEffectEvent((event: NonNullable<typeof handoffEvent>) => {
    if (activeCallRef.current === event.callId && (event.id || handoff?.status === 'CLAIMED')) {
      void refreshSupport(() => true, true, event.id);
    }
  });
  useEffect(() => {
    if (!handoffEvent) return;
    let cancelled = false;
    // An event arriving during a read needs a fresh request after that snapshot returns.
    void Promise.resolve(supportRead.current).then(() => {
      if (!cancelled) synchronizeHandoffEvent(handoffEvent);
    });
    return () => { cancelled = true; };
  }, [handoffEvent]);
  const synchronizeSupportCall = useEffectEvent(() => {
    if (claimedSupport) void refreshSupport(() => true, true);
  });
  useEffect(() => { if (voiceRevision) synchronizeSupportCall(); }, [voiceRevision]);
  const restoreHandoff = useEffectEvent((id?: string) => { void refreshSupport(() => true, false, id); });
  const restoreId = restoringSupport ? rememberedHandoffId : undefined;
  useEffect(() => {
    if (!restoreId && !recoveringSupport) return;
    let cancelled = false;
    // React can replay mount effects. Start the restore read after that replay.
    queueMicrotask(() => { if (!cancelled) restoreHandoff(restoreId); });
    return () => { cancelled = true; };
  }, [restoreId, recoveringSupport, callId]);
  const handoffPoll = handoff && ['WAITING', 'CLAIMED'].includes(String(handoff.status)) && typeof handoff.handoff_request_id === 'string'
    ? handoff.handoff_request_id + ':' + handoff.status : restoreId ?? null;
  useHandoffPolling(handoffPoll, callClosed || !!pendingSupport.current, claimedSupport, (isCurrent) => refreshSupport(isCurrent, true, restoreId));
  const startLabel = env.demo ? 'Trải nghiệm cuộc gọi mẫu' : 'Bắt đầu cuộc gọi';
  const showDesktopRail = supportHome ? railLayout === 'desktop'
    : railLayout !== 'stacked' && !planning && !decisionActive && !supportActive && !humanVoice;
  useEffect(() => {
    if (!location.state?.focusSupport || !headerDock) return;
    const control = headerDock.querySelector<HTMLButtonElement>('.call-support-button');
    control?.focus();
  }, [headerDock, location.key, location.state]);
  const stageRoot = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = stageRoot.current;
    const header = root?.closest('.desktop-workspace')?.querySelector(':scope > .sidebar');
    if (!root || !header) return;
    const measure = () => root.style.setProperty('--ride-header-height', header.getBoundingClientRect().height + 'px');
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(header);
    return () => observer.disconnect();
  }, []);
  const supportHeader = supportActive && <button id="handoff-header-button" type="button"
    className="button button-secondary call-support-button handoff-header-button"
    aria-label={hasInvitation && !showInvitation ? 'Gặp nhân viên hỗ trợ, 1 lời mời' : 'Gặp nhân viên hỗ trợ'}
    aria-current={showingSupport ? 'page' : undefined}
    title={checkingSupport ? 'Kiểm tra trạng thái hỗ trợ' : hasInvitation ? 'Xem lời mời từ nhân viên' : showingSupport ? 'Về trang chủ' : 'Mở màn hỗ trợ'}
    onClick={() => {
      if (checkingSupport) {
        if (supportHome) openSupport();
        void refreshSupport();
        document.getElementById('handoff-stage-heading')?.focus();
      } else if (hasInvitation) openInvitation();
      else if (showingSupport) navigate(location.pathname, { replace: true, state: { showCallHome: true } });
      else openSupport();
    }}>
    <DesktopIcon name="headset" size={20} /> Gặp nhân viên
    {hasInvitation && !showInvitation && <span className="handoff-unread" aria-hidden="true">1</span>}
  </button>;
  const endControl = callId && !callClosed && serverCallStatus !== 'ENDED' && <button type="button"
    className="button button-secondary call-end" disabled={pendingRide || !!pendingSupport.current}
    onClick={() => { void endCall(); }}>{claimedSupport && <DesktopIcon name="hangup" size={19} />}{env.demo && !suspended ? 'Kết thúc' : 'Kết thúc cuộc gọi'}</button>;
  return <div ref={stageRoot} className="customer-ride desktop-call" data-qa={env.qaControls || undefined}>
    {createPortal(<div className="call-toast-region" role="status" aria-live="polite" aria-atomic="true"><AnimatePresence>{toast && <motion.p key={toast.message} className="call-toast" initial={reduced ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: reduced ? 0 : -4 }} transition={{ duration: reduced ? 0 : 0.2 }}><span className="feedback-mark"><DesktopIcon name={toast.tone === 'warning' ? 'pin' : 'check'} size={18} /></span><span>{toast.message}</span>{!reduced && <span className="call-toast-progress" aria-hidden="true"><span className="call-toast-progress-fill" /></span>}</motion.p>}</AnimatePresence></div>, document.body)}
    {navigationBlocked && !pendingRide && <ReconciliationDialog title="Đang kiểm tra yêu cầu"
      description={endStatus || supportError || 'Kiểm tra yêu cầu trước khi chuyển trang.'} onDismiss={stay}>
      <button type="button" className="button button-primary" onClick={() => {
        if (endRequest.current) void refreshEnd(); else void refreshSupport();
      }}>Kiểm tra kết quả</button>
      <button type="button" className="button button-secondary" onClick={stay}>Ở lại trang</button>
    </ReconciliationDialog>}
    {showInvitation && <section className="feedback-surface feedback-in handoff-invitation" ref={invitationRef} aria-label="Lời mời trao đổi với nhân viên"
      onKeyDown={(event) => {
        if (event.key !== 'Escape') return;
        setInvitation(null);
        document.getElementById('handoff-header-button')?.focus();
      }}>
      <div className="handoff-invitation-title"><span className="feedback-mark" aria-hidden="true"><DesktopIcon name="headset" size={18} /></span><strong role="status">Nhân viên đang liên hệ</strong></div>
      {!voiceConfigured && <p>Âm thanh với nhân viên chưa sẵn sàng.</p>}
      <div className="handoff-invitation-actions">
        <button type="button" className="button button-primary" disabled={!voiceConfigured || answerBusy} onClick={() => { void answerInvitation(true); }}>Chấp nhận</button>
        <button type="button" className="button button-secondary" disabled={answerBusy} onClick={() => { void answerInvitation(false); }}>Từ chối</button>
      </div>
      <span className="call-toast-progress" aria-hidden="true"><span className="call-toast-progress-fill" /></span>
    </section>}
    <div className={`call-grid${decisionActive && !supportActive ? ' decision-active' : ''}`} data-support-active={supportActive}
      data-support-view={showingSupport} data-map-stage={!showingSupport ? 'call' : undefined}
      data-waiting-support={waitingForSupport && showingSupport} data-frame={showingSupport ? 'H1' : supportHome ? 'C1' : undefined}>
      {decisionActive && !planning && !supportActive && !humanVoice && !env.humanRelayQa && callId &&
        <div className="mini-call-floating" ref={setFloatingVoiceTarget} />}
      {showingSupport && <div className="support-page-art" aria-hidden="true"><UrbanMapArtwork surface="neutral" /></div>}
      <div id="ride-call-tools" className="call-main urban-map-surface" ref={callMain} data-has-call={!!callId}
        data-ai-call={showDesktopRail && !supportActive && !!callId || undefined}
        data-desktop-voice={showDesktopRail || undefined} data-urban-voice={!showingSupport && (!humanVoice || supportHome)}>
        {(showingSupport || showDesktopRail) && <SidebarControls panelId="ride-call-tools"
          label={showingSupport ? 'thông tin hỗ trợ' : 'trợ lý'} icon={showingSupport ? 'headset' : 'mic'}
          identity={showingSupport ? undefined : <PetMascot size={40} />}
          voiceStatus={showingSupport ? waitingForSupport ? 'Đang chờ' : claimedSupport && supportVoiceDock ? supportRailStatus : 'Hỗ trợ trực tiếp'
            : callId && !supportHome ? assistantRailStatus : supportHome ? 'Đang hỗ trợ' : 'Sẵn sàng'} />}
        {!showingSupport && (supportActive || (!planning && !decisionActive)) && <UrbanMapArtwork />}
        {showingSupport && <SupportJourney key={`journey-${handoff?.handoff_request_id ?? restoreId ?? callId}`} ticket={handoff}
          syncMessage={!online || syncInterrupted ? 'Đang kết nối lại cập nhật hành trình' : ''}
          setVoiceDock={setSupportMapDock} end={invitationId && ticketClock ? endControl : null} onUpdate={notify}
          sharingOpen={!callClosed && serverCallStatus !== 'ENDED'} />}
        {claimedSupport && callId && supportVoiceDock && createPortal(<VoicePanel demo={env.demo} callId={callId} human
          compact endExternally inlineControls suspended={voiceSuspended || !answer?.accepted}
          makeLiveTransport={voiceConfigured ? makeSupportTransport : undefined}
          startSupportRef={startSupportVoice} onPhaseChange={updateSupportPhase} supportMapDock={supportMapDock} onCompactStatusChange={setSupportRailStatus}
          supportSpeech={{ local: localSpeech, remote: remoteSpeech }} />, supportVoiceDock, invitationId)}
        {!env.humanRelayQa && !claimedSupport && !supportHome && callId && <VoicePanel demo={env.demo} callId={callId} demoFixture={fixtureMessage}
        openTranscript={env.voiceLiveCaptions}
        compact={decisionActive || waitingForSupport} showMascot={!planning && !waitingForSupport} human={humanVoice} suspended={voiceSuspended}
        makeLiveTransport={voice.ai ? makeAssistantTransport : undefined}
        miniTarget={!supportActive && !humanVoice && !planning ? fareVoiceTarget ?? floatingVoiceTarget : null}
        endExternally inlineControls manualMode={planning} audible={audible} customerSpeaking={customerSpeaking} onReconnect={() => notify('Đã kết nối lại cuộc gọi')}
        onProcessingChange={setVoiceResolving} onCompactStatusChange={setAssistantRailStatus}
        desktopCall={showDesktopRail}
        dockAction={<div className="call-manual-dock" ref={setManualDock} />}
        controlAddon={<div className="call-voice-actions" ref={setVoiceActions} />} />}
        {env.humanRelayQa && !showingSupport && <section className="voice-stage" aria-label="Kiểm thử hỗ trợ thoại">
          <div className="voice-panel-heading"><h2>Hỗ trợ qua tổng đài viên</h2></div>
          <p>Chọn “Gặp nhân viên” để gửi yêu cầu hỗ trợ. Microphone chỉ dùng sau khi chấp nhận lời mời cuộc gọi.</p>
          <div className="call-manual-dock" ref={setManualDock} />
        </section>}
        {!env.humanRelayQa && !showingSupport && (!callId || supportHome) && <section className="voice-stage" aria-label="Trợ lý đặt xe">
        <div className="voice-panel-heading"><span className="badge listening-status" data-live="false"><i aria-hidden="true" />{supportHome ? (waitingForSupport ? "Đang chờ nhân viên" : claimedSupport ? "Nhân viên đã tiếp nhận" : "Đang kiểm tra hỗ trợ") : "Sẵn sàng hỗ trợ"}</span>
          {showDesktopRail && <h2>Trợ lý đặt xe</h2>}</div>
        <div className="desktop-pet-stage"><PetMascot size={showDesktopRail ? 214 : 206} /><motion.span className="pet-speech-bubble movie-motion" aria-hidden="true" {...(!reduced ? panelMotion : {})}>Bác muốn đi đâu ạ?</motion.span></div>
        <VoiceControlDock waveSource={showDesktopRail ? 'idle' : undefined}
          caption={supportHome ? 'Đang được hỗ trợ' : env.demo ? 'Gọi thử' : 'Bắt đầu cuộc gọi'}
          manualControl={<div className="call-manual-dock" ref={setManualDock} />}>
          <motion.button type="button" className="pet-mic-button" ref={startButton} aria-label={startLabel} title={supportHome ? "Phiên đang được tổng đài hỗ trợ" : startLabel} disabled={pendingRide || supportHome}
            {...(showDesktopRail && !reduced && !pendingRide ? pressMotion : {})}
            onClick={(event) => { startFocus.current = event.currentTarget; requestStart(false); }}><DesktopIcon name="mic" size={30} /></motion.button>
        </VoiceControlDock>
        {!supportHome && !env.demo && !voice.ai && <p className="voice-panel-note">Thoại trợ lý chưa sẵn sàng. Bạn có thể nhập tay hoặc gặp nhân viên.</p>}
        <TranscriptPanel entries={[]} />
      </section>}
        {!supportActive && endControl}
        {endStatus && endRequest.current && createPortal(<div className="call-pending-actions"><p role="status">{endStatus}</p><button className="button button-secondary" onClick={() => { void refreshEnd(); }}>Kiểm tra cuộc gọi</button>
          {canRetryEnd && <button className="button button-secondary" onClick={() => { setCanRetryEnd(false); void endCall(); }}>Gửi lại yêu cầu kết thúc</button>}
        </div>, document.body)}
        {(callClosed || serverCallStatus === 'ENDED') && !endRequest.current && !pendingRide && <button className="button button-secondary" onClick={() => {
          handleCall(null); setHandoff(null); setCallClosed(false); setEndStatus(''); setStartRequest({ id: 0, support: false }); setPanelVersion((value) => value + 1);
        }}>Bắt đầu cuộc gọi mới</button>}
      </div>
      <aside className="booking-column" aria-label="Thông tin đặt xe">
        {!handoff && !recoveringSupport && supportError && <p className="notice notice-warning" role="alert">{supportError}</p>}
        {(handoff || recoveringSupport) && handoff?.status !== 'CANCELLED' && <div hidden={supportHome}>{claimedSupport && voice.configured && !voice.human &&
          <button type="button" className="button button-secondary" disabled={voice.refreshing} onClick={voice.retry}>Kiểm tra kết nối thoại</button>}<CustomerHandoff status={claimedSupport && callClosed && !endRequest.current ? 'RESOLVED' : String(handoff?.status ?? 'UNKNOWN')} error={supportError} canRetry={canRetrySupport} withdrawing={withdrawingSupport} refreshing={refreshingSupport} voiceConfigured={voiceConfigured}
          contextSent={contextSent}
          queuePosition={typeof handoff?.queue_position === 'number' ? handoff.queue_position : undefined}
          estimatedWaitSeconds={typeof handoff?.estimated_wait_seconds === 'number' ? handoff.estimated_wait_seconds : undefined}
          conversation={claimedSupport || ticketClock ? {
            state: conversationState,
            startedAt: ticketClock?.startedAt,
            invitationStatus: offer?.status,
            onConnect: () => {
              if (!voiceConfigured || offer?.status !== 'ACCEPTED' || !startSupportVoice.current) return;
              setVoiceAnswer({ id: offer.invitation_id, accepted: true });
              setSupportPhase('connecting');
              startSupportVoice.current();
            },
            endedAt: ticketClock?.endedAt,
            controls: <div className="handoff-conversation" ref={bindSupportVoiceDock} hidden={!answer?.accepted} />,
            end: invitationId && ticketClock ? endControl : null,
            onInvitation: openInvitation,
          } : undefined}
          onWithdraw={() => { void withdraw(); }} onRefresh={() => {
            setRefreshingSupport(true);
            void refreshSupport().finally(() => setRefreshingSupport(false));
          }}
          onRetry={() => { const pending = pendingSupport.current; if (pending?.operation === 'WITHDRAW_HANDOFF') void withdraw(); else if (pending) void requestSupport(pending.callId, pending.revision); }} /></div>}
        <div className="booking-slot" hidden={showingSupport}><BookingPanel key={panelVersion} demo={env.demo} actorId={session?.user.id} recovery={recovery} initialCallId={initialCallId} openPlannerOnStart={!!rebookCallId && initialCallId === rebookCallId}
          suspended={suspended}
          onSupport={requestSupport} onCall={handleCall} onPendingChange={setPendingRide}
          onDecisionChange={setDecisionActive} onPlannerChange={setPlanning} onFixture={setFixtureMessage} startRequest={startRequest} voiceRevision={voiceRevision} voiceLocationRequest={voiceLocationRequest} voiceResolving={voiceResolving}
          fareCallControl={callId && !supportActive && !humanVoice && !env.humanRelayQa ?
            <div className="mini-call-anchor" ref={setFareVoiceTarget} /> : undefined}
          manualDock={manualDock} voiceActions={voiceActions} headerDock={headerDock} supportHeaderControl={supportHeader || undefined}
          showCallHome={supportHome} visible={!showingSupport} supportActive={supportActive} supportReceiptOverlay={handoff?.status === 'RESOLVED'}
          navigationBlocked={navigationBlocked} desktopCall={showDesktopRail}
          returnHomeLocked={!!pendingSupport.current || !!endRequest.current} onStay={stay} onNotify={showingSupport ? undefined : notify} /></div>
      </aside>
    </div>
  </div>;
}
