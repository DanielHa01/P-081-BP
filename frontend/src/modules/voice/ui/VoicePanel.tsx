import { useCallback, useEffect, useId, useImperativeHandle, useMemo, useRef, useState, useSyncExternalStore, type ReactNode, type Ref } from "react";
import { createPortal } from 'react-dom';
import { motion, useReducedMotion } from 'framer-motion';
import { panelMotion } from '@/shared/motion/movie-motion';
import { useCallSession } from "../model/useCallSession";
import type { CallPhase } from "../model/types";
import { DemoVoiceTransport } from "../transport/DemoVoiceTransport";
import { UnavailableVoiceTransport } from "../transport/UnavailableVoiceTransport";
import type { VoiceTransport } from '../transport/VoiceTransport';
import type { TranscriptEntry } from '../model/types';
import { CallControls, VoiceWaves } from "./CallControls";
import { TranscriptPanel } from "./TranscriptPanel";
import { PetMascot } from '@/shared/assets/PetMascot';
import { QaTools } from '@/shared/ui/QaTools';
import { mergeTranscript } from '../transport/voice-journal';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { MiniCallControl } from './MiniCallControl';

const labels: Record<CallPhase, string> = {
  idle: "Chưa bắt đầu", connecting: "Đang mở microphone và kết nối", ready: "Microphone đang tắt",
  listening: "Đang nghe", processing: "Đang xử lý",
  speaking: "Đang phát âm thanh", reconnecting: "Đang kết nối lại",
  ended: "Đã kết thúc", error: "Lỗi phiên",
};

function subscribeVisibility(callback: () => void) {
  document.addEventListener('visibilitychange', callback);
  return () => document.removeEventListener('visibilitychange', callback);
}

type Props = {
  demo: boolean;
  callId?: string;
  demoFixture?: { id: string; text: string } | null;
  compact?: boolean;
  openTranscript?: boolean;
  suspended?: boolean;
  onEnd?: () => void;
  makeLiveTransport?: () => VoiceTransport;
  miniTarget?: HTMLElement | null;
  journal?: TranscriptEntry[];
  human?: boolean;
  showMascot?: boolean;
  endExternally?: boolean;
  inlineControls?: boolean;
  controlAddon?: ReactNode;
  dockAction?: ReactNode;
  manualMode?: boolean;
  audible?: boolean;
  customerSpeaking?: boolean;
  onReconnect?: () => void;
  onProcessingChange?: (processing: boolean) => void;
  onMicCaptureChange?: (capturing: boolean) => void;
  statusTarget?: HTMLElement | null;
  desktopCall?: boolean;
  startSupportRef?: Ref<() => void>;
  operatorSupport?: boolean;
  supportIdleMessage?: string;
  supportMapDock?: HTMLElement | null;
  supportSpeech?: { local: boolean; remote: boolean };
  onPhaseChange?: (phase: CallPhase) => void;
  onCompactStatusChange?: (status: string) => void;
};

export function VoicePanel({ demo, callId, demoFixture, compact = false, openTranscript = false, suspended = false, onEnd, makeLiveTransport, miniTarget, journal = [], human = false, showMascot = !compact, endExternally = false, inlineControls = false, controlAddon, dockAction, manualMode, audible, customerSpeaking, onReconnect, onProcessingChange, onMicCaptureChange, statusTarget, desktopCall = false, startSupportRef, operatorSupport = false, supportIdleMessage, supportMapDock, supportSpeech, onPhaseChange, onCompactStatusChange }: Props) {
  const [miniOpen, setMiniOpen] = useState(false);
  const waveGradientId = useId();
  const [scenario, setScenario] = useState<'normal' | 'reconnect' | 'failure'>('normal');
  const visible = useSyncExternalStore(subscribeVisibility, () => !document.hidden, () => false);
  const seenTranscript = useMemo(() => ({ callId, seen: new Set<string>() }), [callId]).seen;
  const createTransport = useCallback(
    () => demo && !human ? new DemoVoiceTransport(scenario) : makeLiveTransport?.() ?? new UnavailableVoiceTransport(), [demo, scenario, human, makeLiveTransport],
  );
  const { state, start, stop, interrupt, setMicrophone, resumeAudio } = useCallSession(createTransport);
  useImperativeHandle(startSupportRef, () => () => { if (callId && makeLiveTransport) void start(callId); }, [callId, makeLiveTransport, start]);
  useEffect(() => { onPhaseChange?.(state.phase); }, [onPhaseChange, state.phase]);
  const reduced = useReducedMotion();
  const rail = desktopCall && inlineControls && !compact && !human && !manualMode;
  const [micPermission, setMicPermission] = useState<PermissionState | null>(null);
  useEffect(() => {
    if (!rail || !makeLiveTransport || !navigator.permissions) return;
    let active = true;
    let permission: PermissionStatus | undefined;
    const update = () => setMicPermission(permission?.state ?? null);
    void navigator.permissions.query({ name: 'microphone' }).then((result) => {
      if (!active) return;
      permission = result;
      permission.addEventListener('change', update);
      update();
    }).catch(() => { /* The transport still reports microphone errors. */ });
    return () => { active = false; permission?.removeEventListener('change', update); };
  }, [rail, makeLiveTransport]);
  const processing = !suspended && state.callId === callId && (state.phase === 'processing' || !!state.partial);
  useEffect(() => { onProcessingChange?.(processing); }, [onProcessingChange, processing]);
  const capturing = !!makeLiveTransport && !suspended && !manualMode && state.callId === callId && state.microphoneCapturing === true;
  useEffect(() => { onMicCaptureChange?.(capturing); }, [onMicCaptureChange, capturing]);
  useEffect(() => {
    if (manualMode) setMicrophone(false);
  }, [manualMode, state.phase, setMicrophone]);
  const previousPhase = useRef(state.phase);
  useEffect(() => {
    if (previousPhase.current === 'reconnecting' && ['ready', 'listening'].includes(state.phase)) onReconnect?.();
    previousPhase.current = state.phase;
  }, [onReconnect, state.phase]);
  useEffect(() => {
    if (!callId || suspended) return;
    if (demo && !human) void start(callId);
    return () => { stop(); };
  }, [callId, demo, human, start, stop, suspended]);
  const demoVoice = demo && !human;
  const status = suspended ? 'Đang tạm dừng' : !demoVoice && !makeLiveTransport ? 'Thoại chưa sẵn sàng'
    : demoVoice && state.phase === 'connecting' ? 'Đang mở cuộc gọi mẫu'
    : demoVoice && state.phase === 'listening' ? 'Đang chờ'
    : demoVoice && state.phase === 'speaking' ? 'Đang phản hồi mẫu' : labels[state.phase];
  const continuousMic = state.microphoneEnabled !== undefined;
  const railSpeaking = rail && !suspended && audible === true;
  const railWaveSource = capturing && customerSpeaking ? 'customer' : railSpeaking ? 'operator' : 'idle';
  const waitingPermission = rail && state.phase === 'connecting' && micPermission === 'prompt';
  const controls = <CallControls phase={state.phase} demo={demoVoice} dock={inlineControls && !human && !compact} dockAction={dockAction}
    dockWaveSource={rail ? railWaveSource : undefined}
    dockState={rail ? { capturing, enabled: state.microphoneEnabled === true, waitingPermission } : undefined}
    showEnd={!endExternally}
    allowInterrupt={!human}
    endLabel={human && !onEnd ? 'Ngắt âm thanh' : undefined}
    disabled={(!demoVoice && !makeLiveTransport) || suspended || !callId}
    onStart={() => { void start(callId); }} onStop={() => { stop(); onEnd?.(); }}
    onInterrupt={() => { void interrupt(); }} continuousMic={continuousMic} onMicrophone={setMicrophone} />;
  const live = !suspended && ['connecting', 'listening', 'processing', 'speaking', 'reconnecting'].includes(state.phase);
  const speaking = demoVoice ? state.phase === 'speaking' : audible ?? state.phase === 'speaking';
  const microphoneStatus = rail && state.phase === 'ended' && state.callId === callId ? 'Phiên thoại đã kết thúc'
    : suspended || manualMode ? 'Mic đang tạm dừng' : state.phase === 'reconnecting' ? 'Đang kết nối lại mic'
    : waitingPermission ? 'Đang chờ quyền microphone'
    : rail && state.phase === 'error' ? (micPermission === 'denied' ? 'Microphone chưa được cấp quyền' : 'Thoại đang gián đoạn')
    : state.phase === 'connecting' ? 'Đang kết nối mic'
    : capturing ? 'Mic đang thu âm'
    : state.microphoneReason === 'hidden' ? 'Mic tạm dừng khi tab ẩn'
    : state.microphoneReason === 'recovering' ? 'Mic gián đoạn · Đang khôi phục'
    : state.microphoneEnabled ? 'Đang bật mic' : 'Mic đang tắt';
  const responseStatus = suspended || startSupportRef || operatorSupport ? '' : state.awaitingReply ? 'Đã nhận lời nói · Đang xử lý'
    : state.confirmation === 'reading' && state.microphoneEnabled ? 'Chờ trợ lý đọc xong để xác nhận'
    : state.confirmation === 'ready' && capturing ? 'Mời bác trả lời xác nhận'
    : speaking ? 'Trợ lý đang trả lời' : state.phase === 'speaking' ? 'Đang chuẩn bị câu trả lời' : '';
  const canRetryMicrophone = !capturing && !suspended && !manualMode && visible && state.callId === callId &&
    ['ready', 'listening', 'processing', 'speaking'].includes(state.phase);
  const hasLiveFeedback = !demoVoice && !!makeLiveTransport && !!callId;
  const pendingConnection = state.phase === 'connecting' || state.phase === 'reconnecting';
  const compactStatus = suspended ? 'Tạm dừng'
    : !hasLiveFeedback ? demoVoice ? 'Gọi mẫu' : 'Thoại chưa sẵn sàng'
    : state.phase === 'reconnecting' ? 'Đang nối lại'
    : waitingPermission ? 'Chờ quyền mic'
    : pendingConnection ? 'Đang kết nối'
    : state.phase === 'error' ? 'Thoại gián đoạn'
    : state.phase === 'ended' ? 'Thoại đã ngắt'
    : capturing ? 'Mic đang thu' : 'Mic đang tắt';
  useEffect(() => { onCompactStatusChange?.(compactStatus); }, [onCompactStatusChange, compactStatus]);
  const miniStatus = suspended ? 'Phiên thoại đã kết thúc' : demoVoice ? 'Thoại mô phỏng'
    : !makeLiveTransport ? 'Thoại Bé Xanh chưa sẵn sàng' : pendingConnection ? status : state.error || microphoneStatus;
  const mini = miniTarget && createPortal(<MiniCallControl open={miniOpen} onOpenChange={setMiniOpen}
    capturing={capturing} speaking={speaking} customerSpeaking={!!customerSpeaking} status={miniStatus}
    unavailable={!hasLiveFeedback || suspended}
    notice={state.error ?? undefined}
    canUseMic={hasLiveFeedback && !suspended && !pendingConnection}
    canHangUp={!suspended && (live || capturing || state.phase === 'ready')}
    onMic={() => {
      if (capturing) setMicrophone(false);
      else if (live || state.phase === 'ready') setMicrophone(true);
      else if (callId) void start(callId);
    }}
    onHangUp={stop} />, miniTarget);
  const micBadge = <span className={rail ? 'badge listening-status voice-mic-feedback' : 'voice-mic-feedback'} role="status"
    data-live={rail ? capturing : undefined} data-capturing={capturing}
    data-attention={rail && (pendingConnection || state.phase === 'error') || undefined}>
    {rail ? <><i aria-hidden="true" /><motion.span key={microphoneStatus} {...(!reduced ? panelMotion : {})}>{microphoneStatus}</motion.span></> : microphoneStatus}
  </span>;
  const retryAction = canRetryMicrophone && (!rail || state.microphoneReason === 'recovering');
  const canResumeAudio = state.playbackBlocked && live && !suspended;
  const showRailDetails = responseStatus || retryAction || canResumeAudio || state.error;
  const voiceActions = <>
    {responseStatus && <span className="voice-reply-feedback" role="status">{responseStatus}</span>}
    {retryAction && <button className="voice-mic-retry" type="button" onClick={() => setMicrophone(true)}>Bật lại microphone</button>}
    {canResumeAudio && <button className="voice-mic-retry" type="button" onClick={resumeAudio}>Bật âm thanh</button>}
    {state.error && <p role="alert" className="error-message">{state.error}</p>}
  </>;
  const liveFeedback = hasLiveFeedback && <div className="voice-live-feedback">{micBadge}{voiceActions}</div>;
  if (startSupportRef || operatorSupport) {
    const retry = state.phase === 'error' || state.phase === 'idle' || state.phase === 'ended';
    const available = !suspended && hasLiveFeedback && !pendingConnection;
    const microphoneAction = capturing ? 'Tắt micro' : operatorSupport && state.phase === 'idle' ? 'Bật micro' : retry ? 'Kết nối lại cuộc gọi hỗ trợ' : 'Bật micro';
    const local = capturing && !pendingConnection && !suspended && !!supportSpeech?.local;
    const remote = !pendingConnection && !suspended && !!supportSpeech?.remote;
    const waveSource = remote ? (operatorSupport ? 'customer' : 'operator') : local ? (operatorSupport ? 'operator' : 'customer') : 'idle';
    const hint = operatorSupport && (suspended || !hasLiveFeedback) ? supportIdleMessage : state.phase === 'reconnecting' ? 'Đang kết nối lại cuộc gọi…' : pendingConnection ? 'Đang mở kết nối thoại…'
      : state.error || (operatorSupport ? (state.phase === 'idle' ? 'Bấm micro để tham gia cuộc gọi.' : retry ? 'Bấm micro để kết nối lại' : remote ? 'Khách đang nói' : local ? 'Bạn đang nói' : capturing ? 'Mic đang bật' : 'Mic đang tắt — Bấm để bật lại') : retry ? 'Bấm micro để kết nối lại' : local && remote ? 'Đang trao đổi'
        : remote ? capturing ? 'Nhân viên đang nói' : 'Nhân viên đang nói · Mic của bác đang tắt'
        : local ? 'Bác đang nói' : capturing ? 'Mic đang bật — Bác có thể nói trực tiếp' : 'Mic đang tắt — Bấm để bật lại');
    const toggle = () => { if (retry) void start(callId); else setMicrophone(!capturing); };
    return <div className="support-voice" data-compact={operatorSupport || undefined} data-capturing={capturing} data-wave-source={waveSource}>
      <div className="support-mic-surface">
        <VoiceWaves source={waveSource} />
        <button type="button" className="support-mic-button" aria-label={microphoneAction} aria-describedby={waveGradientId + "-hint"}
          aria-pressed={retry ? undefined : capturing} disabled={!available} onClick={toggle}>
          <DesktopIcon name={capturing ? 'mic' : 'micOff'} size={48} /></button>
      </div>
      <p className="support-mic-hint" id={waveGradientId + "-hint"} role="status">{hint}</p>
      {controlAddon}
      {supportMapDock && !suspended && createPortal(<button type="button" className="button button-secondary" disabled={!available}
        aria-pressed={retry ? undefined : capturing} onClick={toggle}><DesktopIcon name={capturing ? 'mic' : 'micOff'} size={17} /> {microphoneAction}</button>, supportMapDock)}
    </div>;
  }
  const entries = mergeTranscript(journal, state.callId === callId ? state.transcript : []);
  if (demoVoice && demoFixture) entries.push({ id: demoFixture.id, speaker: 'customer', text: `[Mẫu] ${demoFixture.text}` });
  const transcript = <TranscriptPanel seen={seenTranscript} entries={entries} followLatest={rail} badge={demoVoice ? 'Mô phỏng' : live ? 'Trực tiếp' : undefined} />;
  return <>
    {mini}
    <section className="panel voice-panel" aria-label="Phiên thoại">
      <div className="section-heading voice-panel-heading"><h2 tabIndex={-1}>{human ? 'Cuộc gọi hỗ trợ' : 'Trợ lý đặt xe'}</h2>
        {liveFeedback ? (rail ? micBadge : statusTarget ? createPortal(liveFeedback, statusTarget) : liveFeedback)
          : <span className="badge listening-status" data-live={rail ? false : live} role="status"><i aria-hidden="true" />{status}</span>}
      </div>
      {showMascot && !human && <div className="voice-mascot desktop-pet-stage" data-active={visible && !suspended && speaking} data-speaking={speaking}>
        <PetMascot speaking={railSpeaking} mood={speaking && !rail ? 'quoting' : 'listening'} size={compact ? 144 : 214} />
        <span className="voice-bubble pet-speech-bubble">{speaking ? 'Trợ lý đang phản hồi' : 'Bác muốn đi đâu ạ?'}</span></div>}
      {human && !startSupportRef && <div className="operator-wave" aria-hidden="true">{[10, 20, 32, 15, 22, 42, 34, 12, 30, 18, 26, 13, 8].map((height, index) => <span key={index} style={{ height }} />)}</div>}
      {!liveFeedback && state.error && <p role="alert" className="error-message">{state.error}</p>}
      {inlineControls && <div className="voice-inline-controls">{controls}</div>}
      {rail && hasLiveFeedback && showRailDetails && <div className="voice-rail-details">{voiceActions}</div>}
      {(demoVoice || !makeLiveTransport || !inlineControls) && <p className="muted voice-panel-note">
        {demoVoice
          ? "Mô phỏng giao diện: không thu microphone, không gọi AI và không tạo chuyến."
          : makeLiveTransport ? 'Bật microphone để bắt đầu lượt nói.' : callId ? 'Phiên yêu cầu đã tạo. Kết nối thoại chưa sẵn sàng; microphone chưa được kết nối.' : 'Kết nối thoại chưa sẵn sàng; microphone chưa được kết nối.'}
      </p>}
      {demoVoice && <QaTools><details><summary>Công cụ kiểm thử thoại</summary><label>Kịch bản thoại demo <select value={scenario} disabled={!['idle', 'ended', 'error'].includes(state.phase)} onChange={(event) => setScenario(event.target.value as typeof scenario)}>
        <option value="normal">Hội thoại mẫu</option><option value="reconnect">Kết nối lại mẫu</option><option value="failure">Lỗi kết nối mẫu</option>
      </select></label></details></QaTools>}
      {rail ?
        <div className="ai-call-content" role="region" aria-label="Hội thoại và chọn địa chỉ" tabIndex={0}>
          {transcript}{controlAddon}
        </div>
      : <>
        {compact ? <details className="voice-dock-details" open={openTranscript || undefined}><summary><span className="disclosure-label">{inlineControls ? 'Xem hội thoại' : 'Xem hội thoại và điều khiển'}</span></summary>{!inlineControls && controls}{transcript}</details> : <>{!inlineControls && controls}{transcript}</>}
        {controlAddon}
      </>}
    </section>
  </>;
}
