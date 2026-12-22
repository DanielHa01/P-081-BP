import { useId, useRef } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { PetMascot } from '@/shared/assets/PetMascot';
import { VoiceWaves } from './CallControls';
import './mini-call.css';

type Props = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  capturing: boolean;
  speaking: boolean;
  customerSpeaking: boolean;
  unavailable: boolean;
  notice?: string;
  canUseMic: boolean;
  canHangUp: boolean;
  status: string;
  onMic: () => void;
  onHangUp: () => void;
};

const focus = 'gsm:focus-visible:[outline:2px_solid_var(--call-focus)] gsm:focus-visible:outline-offset-2';

export function MiniCallControl(props: Props) {
  const id = useId();
  const toggle = useRef<HTMLButtonElement>(null);
  const source = props.capturing && props.customerSpeaking ? 'customer' : props.speaking ? 'operator' : 'idle';
  const micLabel = props.capturing ? 'Tạm dừng micro' : 'Bật micro';

  return <div className="mini-call gsm:absolute gsm:end-0 gsm:inset-y-0 gsm:flex gsm:items-center gsm:rounded-full gsm:px-2 gsm:motion-safe:transition-[width,translate] gsm:motion-safe:ease-out gsm:motion-safe:[transition-duration:var(--mini-duration)] gsm:motion-safe:[transition-delay:var(--mini-delay)]"
    data-open={props.open} onKeyDown={event => {
      if (event.key !== 'Escape' || !props.open) return;
      event.stopPropagation();
      props.onOpenChange(false);
      toggle.current?.focus();
    }}>
    <div id={id} className="mini-call-row gsm:grid gsm:w-full gsm:min-w-0 gsm:items-center gsm:gap-[10px] gsm:grid-cols-[var(--mini-columns)]">
      <button ref={toggle} type="button" className={`mini-call-toggle gsm:flex gsm:h-11 gsm:items-center gsm:justify-center gsm:gap-1.5 gsm:px-2 gsm:rounded-full ${focus}`}
        aria-expanded={props.open} aria-controls={id} aria-label={props.open ? 'Thu gọn điều khiển cuộc gọi' : 'Cuộc gọi'}
        onClick={() => props.onOpenChange(!props.open)}>
        <span aria-hidden="true" className="gsm:shrink-0"><PetMascot size={32} speaking={props.speaking} /></span>
        <span aria-hidden="true" className="mini-call-chevron gsm:shrink-0"><DesktopIcon name="chevron" size={16} /></span>
        <span className="mini-call-label gsm:whitespace-nowrap">Cuộc gọi</span>
      </button>
      {!props.unavailable && <div className="mini-call-detail mini-call-wave support-voice gsm:relative gsm:min-w-0 gsm:h-11 gsm:place-items-center"
        data-wave-source={source}>
        <div className="gsm:pointer-events-none gsm:absolute gsm:inset-0 gsm:overflow-hidden"><VoiceWaves source={source} ai /></div>
        <button type="button" className={`mini-call-mic mini-call-icon gsm:relative gsm:grid gsm:size-11 gsm:place-items-center gsm:rounded-full ${focus}`} disabled={!props.canUseMic}
          aria-label={micLabel} title={props.notice || (props.canUseMic ? micLabel : props.status)} aria-pressed={props.capturing}
          aria-describedby={id + '-status'} onClick={props.onMic}>
          <DesktopIcon name={props.capturing ? 'mic' : 'micOff'} size={24} />
        </button>
      </div>}
      <button type="button" className={`mini-call-detail mini-call-end mini-call-icon gsm:size-11 gsm:place-items-center gsm:rounded-full ${focus}`} disabled={!props.canHangUp}
        aria-label="Kết thúc cuộc gọi" title="Kết thúc cuộc gọi" onClick={() => { props.onHangUp(); toggle.current?.focus(); }}>
        <DesktopIcon name="hangup" size={22} />
      </button>
      <span id={id + '-status'} role="status" className={props.unavailable ? 'mini-call-detail mini-call-status gsm:min-w-0' : 'gsm:sr-only'}>
        {props.status}
      </span>
    </div>
  </div>;
}
