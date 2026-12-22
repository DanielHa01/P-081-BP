import { publicServiceName } from '../model/public-booking';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion } from 'framer-motion';
import { panelMotion, buttonPressMotion } from '@/shared/motion/movie-motion';
import { useId, type ReactNode, type Ref } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import type { ServiceOption } from '../model/service-option';
import { PlannerMap, type PlannerPoint } from './PlannerMap';
import './consent-screen.css';

const money = (value: number) => `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
const km = (meters: number) => `${(meters / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km`;

/**
 * C5 · Xác nhận đặt xe — ported from Figma export `Gsm08ConsentScreen` + `ConsentSummaryRows`.
 * The server summary is rendered verbatim; booking stays disabled until its screen presentation is recorded.
 */
export function ConsentScreen(props: {
  demo: boolean; dark?: boolean; headingRef: Ref<HTMLHeadingElement>; bookingFor: 'SELF' | 'OTHER';
  pickup: PlannerPoint; dropoff: PlannerPoint; option?: ServiceOption;
  vehicleCategory?: ServiceOption['vehicle_category']; distanceM?: number | null;
  summaryText: string; amount: number | null; fareBasis: unknown; remaining: number;
  canBook: boolean; onBook: () => void; canRefresh: boolean; onRefresh: () => void;
  onChangeOption: () => void; changeLocked: boolean; presented: boolean; canRetryPresentation: boolean; onRetryPresentation: () => void;
  actions?: ReactNode;
}) {
  const { option, remaining } = props;
  const category = props.vehicleCategory ?? option?.vehicle_category;
  const vehicleName = publicServiceName(option?.service_name) || (category === 'MOTORBIKE' ? 'Xe máy điện' : 'Ô tô điện');
  const distance = props.distanceM ?? option?.route?.distance_m;
  const id = useId();
  const minutes = String(Math.floor(remaining / 60)).padStart(2, '0'), seconds = String(remaining % 60).padStart(2, '0');
  return <section className="consent-screen-frame" aria-labelledby={`${id}-title`}>
    <div className="consent-map-stage">
      <div className="consent-map-bg" aria-hidden="true" inert>
        <PlannerMap demo={props.demo} dark={props.dark} decorative pickup={props.pickup} dropoff={props.dropoff} />
      </div>
      <div className="map-dim consent-artwork" aria-hidden="true">
        <UrbanMapArtwork />
      </div>
      <div className="consent-modal" role="dialog" aria-labelledby={`${id}-title`}>
        <div className="consent-review-content" tabIndex={0} role="region" aria-label="Thông tin chuyến cần kiểm tra">
        <motion.header className="movie-motion" {...panelMotion}>
          <span className="consent-header-icon" aria-hidden="true"><DesktopIcon name="shield" size={28} /></span>
          <div>
            <span>KIỂM TRA LẦN CUỐI</span>
            <h1 id={`${id}-title`} ref={props.headingRef} tabIndex={-1}>Bác xác nhận đặt chuyến này?</h1>
            <p>Vui lòng đọc kỹ thông tin trước khi đồng ý.</p>
          </div>
        </motion.header>
        <div className="consent-summary-rows">
          <div>
            <span className="summary-row-icon pickup" aria-hidden="true"><DesktopIcon name="pin" size={21} /></span>
            <p><small>ĐIỂM ĐÓN</small><strong>{props.pickup.label || 'Chưa có dữ liệu'}</strong></p>
            {props.pickup.label && <span className="row-verified"><DesktopIcon name="check" size={17} /> Đã xác nhận</span>}
          </div>
          <div>
            <span className="summary-row-icon dropoff" aria-hidden="true"><DesktopIcon name="pin" size={21} /></span>
            <p><small>ĐIỂM ĐẾN</small><strong>{props.dropoff.label || 'Chưa có dữ liệu'}</strong></p>
            {distance != null && <span className="row-distance">{km(distance)}</span>}
          </div>
          <div>
            <span className="summary-row-icon" aria-hidden="true"><DesktopIcon name="shield" size={21} /></span>
            <p><small>NGƯỜI ĐI</small><strong>{props.bookingFor === 'OTHER' ? 'Đặt hộ người khác' : 'Đặt cho mình'}</strong></p>
          </div>
          {(option || category) && <div>
            <span className="summary-row-icon" aria-hidden="true"><DesktopIcon name={category === 'MOTORBIKE' ? 'scooter' : 'car'} size={21} /></span>
            <p><small>LOẠI XE</small><strong>{vehicleName}</strong></p>
            {option && <span className="row-distance">Đón trong ~{Math.ceil(option.eta_s / 60)} phút</span>}
          </div>}
        </div>
        <section className="consent-server-summary movie-disclosure" aria-labelledby={`${id}-summary`}>
          <h2 id={`${id}-summary`}>Nội dung bác đồng ý</h2>
          <p className="consent-summary-text">{props.summaryText}</p>
        </section>
        </div>
        <div className="consent-footer">
          <div className="consent-final-fare">
            <div>
              <small>TỔNG CƯỚC CHỐT</small>
              <strong>{props.amount === null ? 'Chưa có dữ liệu' : money(props.amount)}</strong>
              {props.fareBasis === 'PUBLIC_REFERENCE_ESTIMATE' && <span>Giá tham khảo</span>}
            </div>
            {remaining > 0 && <span className="consent-hold"><DesktopIcon name="clock" size={22} /> Giữ giá {minutes}:{seconds}</span>}
          </div>
          {!remaining && <p className="consent-expired" role="status">Báo giá đã hết hạn. Vui lòng lấy giá mới.</p>}
          {!props.presented && <div className="consent-presentation">
            <p>Nút đặt xe mở sau khi hệ thống ghi nhận bác đã xem nội dung này.</p>
            <button type="button" disabled={!props.canRetryPresentation} onClick={props.onRetryPresentation}>Thử lại xác nhận thông tin</button>
          </div>}
          <div className="consent-cta-row">
            {remaining > 0
              ? <motion.button type="button" className="confirm-booking-button movie-motion" {...(props.canBook ? buttonPressMotion : {})} disabled={!props.canBook} onClick={props.onBook}>
                <DesktopIcon name="shield" size={24} /> Xác nhận đặt xe</motion.button>
              : <button type="button" className="confirm-booking-button" disabled={!props.canRefresh} onClick={props.onRefresh}>
                <DesktopIcon name="clock" size={24} /> Lấy báo giá mới</button>}
            <motion.button type="button" className="change-vehicle-button movie-motion" {...(!props.changeLocked ? buttonPressMotion : {})} disabled={props.changeLocked} onClick={props.onChangeOption}>
              <DesktopIcon name="car" size={22} /> Đổi loại xe</motion.button>
          </div>
          <p className="consent-help">Khi bấm xác nhận, bác đồng ý tạo chuyến theo thông tin và mức giá trên.</p>
          {props.actions && <div className="consent-secondary-row">{props.actions}</div>}
        </div>
      </div>
    </div>
  </section>;
}
