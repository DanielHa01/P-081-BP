import type { CallPhase } from "../model/types";
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { useId, type ReactNode } from 'react';
import './support-mic.css';
import { motion, useReducedMotion } from 'framer-motion';
import { pressMotion } from '@/shared/motion/movie-motion';

type WaveSource = 'idle' | 'customer' | 'operator';

const supportWavePaths = Array.from({ length: 5 }, (_, line) =>
  Array.from({ length: 161 }, (_, step) => {
    const x = step / 160;
    const y = 50 + Math.sin(x * Math.PI * (9 + line * .9) + line * 1.1) * Math.sin(x * Math.PI) ** 2 * (29 - line * 3);
    return `${step === 0 ? 'M' : 'L'}${step * 5} ${y.toFixed(2)}`;
  }).join(' '));

export function VoiceWaves({ source: waveSource, ai = false }: { source: WaveSource; ai?: boolean }) {
  const waveGradientId = useId();
  return <svg className="support-mic-waves" viewBox="0 0 800 100" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id={`${waveGradientId}-customer`} gradientUnits="userSpaceOnUse" x2="800" y2="0">
              <stop offset="0%" stopColor={ai ? 'var(--ai-wave-start)' : 'var(--gsm-spectrum-mint)'} />
              <stop offset="38%" stopColor={ai ? 'var(--ai-wave-middle)' : 'var(--gsm-spectrum-cyan)'} />
              <stop offset="72%" stopColor={ai ? 'var(--ai-wave-end)' : 'var(--gsm-spectrum-blue)'} />
              <stop offset="100%" stopColor={ai ? 'var(--ai-wave-start)' : 'var(--gsm-spectrum-gold)'} />
            </linearGradient>
            <linearGradient id={`${waveGradientId}-operator`} gradientUnits="userSpaceOnUse" x2="800" y2="0">
              <stop offset="0%" stopColor="var(--gsm-brand-teal)" />
              <stop offset="100%" stopColor="var(--gsm-brand-cyan)" />
            </linearGradient>
          </defs>
          <g stroke={waveSource === 'idle' ? 'currentColor' : `url(#${waveGradientId}-${waveSource})`}>
            {supportWavePaths.map((path) => <path key={path} d={path} vectorEffect="non-scaling-stroke" />)}
          </g>
        </svg>;
}

export function VoiceControlDock({ children, caption, manualControl, waveSource }: {
  children: ReactNode; caption: string; manualControl?: ReactNode; waveSource?: WaveSource;
}) {
  return <div className="button-row pet-control-dock">
    <div className="pet-mic-surface">
      {waveSource ? <div className="support-voice support-mic-surface pet-mic-stage" data-wave-source={waveSource}>
        <VoiceWaves source={waveSource} ai />
        {children}
      </div> : children}
      <span className="pet-dock-caption">{caption}</span>
    </div>
    {manualControl}
  </div>;
}

type Props = {
  phase: CallPhase;
  disabled?: boolean;
  demo?: boolean;
  onStart: () => void;
  onStop: () => void;
  onInterrupt: () => void;
  onMicrophone?: (enabled: boolean) => void;
  continuousMic?: boolean;
  endLabel?: string;
  showEnd?: boolean;
  allowInterrupt?: boolean;
  /** C1/C2 desktop dock: the microphone becomes the round Figma button; names stay the same. */
  dock?: boolean;
  dockAction?: ReactNode;
  dockWaveSource?: WaveSource;
  dockState?: { capturing: boolean; enabled: boolean; waitingPermission: boolean };
};

export function CallControls({ phase, disabled, demo = true, onStart, onStop, onInterrupt, onMicrophone, continuousMic = false, endLabel = 'Kết thúc', showEnd = true, allowInterrupt = true, dock = false, dockAction, dockWaveSource, dockState }: Props) {
  const reduced = useReducedMotion();
  const active = !["idle", "ended", "error"].includes(phase);
  const listening = !demo && phase === 'listening';
  const interrupting = phase === 'speaking' && allowInterrupt;
  const canControlMic = interrupting || (!demo && (phase === 'ready' || listening || !active)) || (demo && phase === 'error');
  const stopMicLabel = continuousMic ? 'Tắt mic' : 'Kết thúc lượt nói';
  const micName = interrupting ? (demo ? 'Ngắt phản hồi mẫu' : 'Ngắt phản hồi') : listening ? stopMicLabel
    : phase === 'error' ? (demo ? 'Thử lại phiên mẫu' : 'Thử lại kết nối thoại') : 'Bật microphone';
  const caption = disabled ? 'Micro chưa sẵn sàng' : interrupting ? 'Chạm để ngắt' : demo ? 'Bản demo không dùng micro'
    : listening ? (continuousMic ? 'Chạm để tắt mic' : 'Chạm để gửi lượt nói') : phase === 'connecting' || phase === 'reconnecting' ? 'Đang kết nối…'
      : phase === 'processing' ? 'Đang xử lý…' : phase === 'error' ? 'Chạm để thử lại' : 'Chạm để nói';
  const dockMicOn = dockState ? dockState.capturing || dockState.enabled : listening;
  const dockName = interrupting || phase === 'error' || !dockState ? micName
    : !canControlMic ? caption
    : dockMicOn ? stopMicLabel : 'Bật microphone';
  const dockCaption = dockState?.waitingPermission ? 'Chờ cấp quyền' : dockState && !disabled && !interrupting && !demo && phase === 'listening' && !dockState.capturing
    ? 'Đang mở mic…' : dockState?.capturing && continuousMic && phase === 'listening' ? 'Chạm để tạm dừng' : caption;
  if (dock) return <VoiceControlDock caption={dockCaption} manualControl={dockAction} waveSource={dockWaveSource}>
    {demo && !canControlMic ? <span className="pet-mic-button off" aria-hidden="true"><DesktopIcon name="mic" size={30} /></span>
      : <motion.button type="button" className={`pet-mic-button${(dockState?.capturing ?? listening) ? '' : ' off'}${interrupting ? ' interrupt' : ''}`}
      disabled={disabled || !canControlMic} aria-label={dockName} title={dockName} data-capturing={dockState?.capturing}
      {...(dockState && !reduced && !disabled && canControlMic ? pressMotion : {})}
      onClick={() => { if (interrupting) onInterrupt(); else if (!active) onStart(); else onMicrophone?.(!dockMicOn); }}>
      <DesktopIcon name={interrupting ? 'stop' : 'mic'} size={30} />
    </motion.button>}
  </VoiceControlDock>;
  return (
    <div className="button-row">
      {!active && (!demo || phase === 'error') && <button type="button" className="button button-primary" onClick={onStart} disabled={disabled}>
        {demo ? 'Thử lại phiên mẫu' : phase === 'error' ? 'Thử lại kết nối thoại' : 'Bật microphone'}
      </button>}
      {!demo && phase === 'ready' && <button type="button" className="button button-primary" onClick={() => onMicrophone?.(true)} disabled={disabled}>Bật microphone</button>}
      {listening && <button type="button" className="button button-secondary" onClick={() => onMicrophone?.(false)} disabled={disabled}>{stopMicLabel}</button>}
      {phase === 'speaking' && allowInterrupt && <button type="button" className="button button-secondary" onClick={onInterrupt} disabled={disabled}>
        {demo ? 'Ngắt phản hồi mẫu' : 'Ngắt phản hồi'}
      </button>}
      {active && showEnd && <button type="button" className="button button-secondary" onClick={onStop}>
        {endLabel}
      </button>}
    </div>
  );
}
