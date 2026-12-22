import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion, useReducedMotion } from 'framer-motion';
import { panelMotion } from '@/shared/motion/movie-motion';
import { useId, useLayoutEffect, useRef, useState, type ReactNode, type Ref } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { km } from './VehicleScanScreen';
import { assignmentDetails, type BookingAssignment } from '../model/public-booking';
import './success-screen.css';

const money = (value: number) => `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
const basisLabel = (basis: unknown) => basis === 'PUBLIC_REFERENCE_ESTIMATE' ? 'Giá tham khảo' : null;

/**
 * C6 · Đặt xe thành công — ported from Figma export `Gsm08SuccessScreen` (cohesive cyan rail + white card).
 * Shows only the persisted booking snapshot: code, route, service, dispatch facts the server granted, fare.
 */
export function SuccessScreen(props: {
  headingRef: Ref<HTMLHeadingElement>; code: string; copied: boolean; onCopy: () => void | boolean | Promise<boolean>;
  pickup: string; dropoff: string; distanceM: number | null; bookingFor: unknown;
  serviceName: string | null; vehicleCategory?: unknown; assignment: BookingAssignment | null;
  fare: number | null; fareBasis: unknown;
  detailLink: ReactNode; actions?: ReactNode; map: ReactNode;
}) {
  const id = useId();
  const basis = basisLabel(props.fareBasis);
  const reduced = useReducedMotion();
  const codeText = useRef<HTMLElement>(null);
  const copyPending = useRef(false);
  const [copyFailed, setCopyFailed] = useState(false);
  useLayoutEffect(() => {
    if (!copyFailed || !codeText.current) return;
    codeText.current.focus();
    const range = document.createRange();
    range.selectNodeContents(codeText.current);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
  }, [copyFailed, props.code]);
  async function copy() {
    if (copyPending.current) return;
    copyPending.current = true;
    try {
      if (await props.onCopy() === false) {
        setCopyFailed(true);
      } else {
        setCopyFailed(false);
      }
    } finally {
      copyPending.current = false;
    }
  }
  return <section className="success-screen-frame" aria-labelledby={`${id}-title`}>
    <div className="final-success-layout" data-map-stage="receipt">
      <aside className="success-control-panel urban-map-surface">
        <SidebarControls label="thông tin xác nhận chuyến" icon="check" />
        <UrbanMapArtwork />
        <motion.header className="success-control-header movie-motion" {...(!reduced ? panelMotion : {})}>
          <span className="success-control-check" aria-hidden="true"><DesktopIcon name="check" size={28} /></span>
          <div role="status">
            <span className="success-control-badge">Đặt xe thành công</span>
            <h1 id={`${id}-title`} ref={props.headingRef} tabIndex={-1}>Chuyến đi của bác đã được xác nhận</h1>
          </div>
        </motion.header>

        <section className={`success-white-card ${props.copied ? 'is-copied' : ''}`} aria-label="Thông tin chuyến">
          <div className="success-code-block">
            <p><small>MÃ CHUYẾN CỦA BÁC</small><strong className="booking-code gsm:wrap-anywhere" ref={codeText} tabIndex={-1}>{props.code}</strong></p>
            <button type="button" className={props.copied ? 'copied' : ''} onClick={() => { void copy(); }}>
              <DesktopIcon name={props.copied ? 'check' : 'copy'} size={18} />{props.copied ? 'Đã sao chép' : 'Sao chép mã'}</button>
          </div>
          {copyFailed && <p className="manual-copy-note" role="status">Không thể sao chép tự động. Mã đã được chọn để bác sao chép thủ công.</p>}
          <span className="sr-only" role="status" aria-live="polite">{props.copied ? `Đã sao chép mã chuyến ${props.code}` : ''}</span>
          <div className="success-white-summary">
            <div>
              <span aria-hidden="true"><DesktopIcon name="route" size={20} /></span>
              <p><small>HÀNH TRÌNH</small><strong>{props.pickup} → {props.dropoff}</strong>
                {props.bookingFor === 'OTHER' && <em>Đặt hộ người khác</em>}</p>
              {props.distanceM !== null && <b>{km(props.distanceM)}</b>}
            </div>
            <div>
              <span aria-hidden="true"><DesktopIcon name={props.vehicleCategory === 'MOTORBIKE' ? 'scooter' : 'car'} size={20} /></span>
              <p><small>PHƯƠNG TIỆN</small><strong>{props.serviceName || 'Chưa có thông tin'}</strong>
                {assignmentDetails(props.assignment).map(([label, value]) => <em key={label}>{label}: {value}</em>)}</p>
            </div>
            <div>
              <span aria-hidden="true"><DesktopIcon name="pin" size={20} /></span>
              <p><small>TRẠNG THÁI ĐÓN</small><strong>{props.assignment ? 'Đã tìm thấy xe' : 'Đang chờ thông tin xe'}</strong></p>
            </div>
            <div>
              <span aria-hidden="true"><DesktopIcon name="shield" size={20} /></span>
              <p><small>TỔNG CƯỚC CHỐT</small><strong>{props.fare === null ? 'Chưa có thông tin' : money(props.fare)}</strong></p>
              {basis && <b>{basis}</b>}
            </div>
          </div>
        </section>

        <div className="success-panel-actions">
          {props.detailLink}
          {props.actions}
        </div>
      </aside>
      <div className="success-map-panel" data-map-pane>{props.map}</div>
    </div>
  </section>;
}
