import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { useId, useLayoutEffect, useRef, type ReactNode, type Ref } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { PetMascot } from '@/shared/assets/PetMascot';
import { PlannerMap, type PlannerPoint } from './PlannerMap';
import { ServiceVehicleArt } from './ServiceVehicleArt';
import { displayAddressLabel } from '@/shared/lib/address-display';
import { assignmentDetails, type BookingAssignment } from '../model/public-booking';
import './vehicle-scan-screen.css';

const money = (value: number) => `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
export const km = (meters: number) => `${(meters / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km`;

export type FoundVehicle = {
  headingRef: Ref<HTMLHeadingElement>; code: string; serviceName: string | null; assignment: BookingAssignment | null;
  distanceM: number | null; onContinue: () => void; actions?: ReactNode;
};

/**
 * C5.5a · Đang tìm xe and C5.5b · Đã tìm thấy xe — ported from Figma export `VehicleScanScreen`
 * (`ScanSidebar`, `RadarScanMapView`, `ScanMapStatus`). Every fact shown comes from the booking request or
 * the server's booking snapshot; the radar and its vehicles are decoration only.
 */
export function VehicleScanScreen(props: {
  demo: boolean; dark?: boolean; status: 'posting' | 'dispatching' | 'checking' | 'confirmed'; vehicleCategory?: 'CAR' | 'MOTORBIKE'; pickup: PlannerPoint; dropoff: PlannerPoint;
  serviceName: string | null; distanceM: number | null; fare: number | null;
  found?: FoundVehicle; actions?: ReactNode; scanRef?: Ref<HTMLElement>;
}) {
  const { found } = props;
  const pickup = { ...props.pickup, label: displayAddressLabel(props.pickup.label) };
  const dropoffLabel = displayAddressLabel(props.dropoff.label);
  const id = useId();
  const vehicleKind = props.vehicleCategory === 'MOTORBIKE' ? 'bike' : 'car';
  const { badge, progress } = {
    posting: { badge: 'Đang gửi yêu cầu…', progress: 'Đang gửi yêu cầu đặt xe tới hệ thống…' },
    dispatching: { badge: 'Đang tìm xe phù hợp', progress: 'Bé Xanh đang tìm xe cho chuyến đi của bác.' },
    checking: { badge: 'Đang kiểm tra yêu cầu…', progress: 'Bé Xanh đang kiểm tra lại thông tin đặt xe của bác.' },
    confirmed: { badge: 'Đang chuẩn bị thông tin…', progress: 'Bé Xanh đang chuẩn bị thông tin chuyến cho bác.' },
  }[props.status];
  return <section ref={props.scanRef} className="scan-screen-frame" aria-labelledby={found ? `${id}-found` : `${id}-title`} data-found={!!found}>
    <div className="scan-flow-layout" data-map-stage="radar">
      <aside className="scan-sidebar urban-map-surface" inert={!!found}>
        <SidebarControls label="thông tin tìm xe" icon="car" />
        <UrbanMapArtwork />
        <div className="scan-sidebar-content">
        <div role="status">
          <span className="scan-processing-badge"><i aria-hidden="true" /> {badge}</span>
          <h1 id={`${id}-title`}>Hệ thống đang xử lý yêu cầu của bác</h1>
          <p>{progress}</p>
        </div>
        <section className="scan-trip-card" aria-labelledby={`${id}-trip`}>
          <header><DesktopIcon name="route" size={20} /><h2 id={`${id}-trip`}>TÓM TẮT CHUYẾN ĐI</h2></header>
          <div>
            <span aria-hidden="true"><DesktopIcon name="pin" size={18} /></span>
            <p><small>HÀNH TRÌNH</small><strong>{pickup.label || 'Chưa có dữ liệu'} → {dropoffLabel || 'Chưa có dữ liệu'}</strong></p>
            {props.distanceM !== null && <b>{km(props.distanceM)}</b>}
          </div>
          <div>
            <span aria-hidden="true"><ServiceVehicleArt kind={vehicleKind} /></span>
            <p><small>PHƯƠNG TIỆN</small><strong>{props.serviceName || 'Chưa có dữ liệu'}</strong></p>
          </div>
          <div>
            <span aria-hidden="true"><DesktopIcon name="shield" size={18} /></span>
            <p><small>CƯỚC ĐÃ CHỐT</small><strong>{props.fare === null ? 'Chưa có dữ liệu' : money(props.fare)}</strong></p>
          </div>
        </section>
        <p className="scan-security-note"><DesktopIcon name="shield" size={18} />
          <span>Mức cước đã chốt được giữ nguyên. Radar hiển thị tiến trình tìm xe, không theo dõi vị trí xe.</span></p>
        {props.actions && <div className="scan-actions">{props.actions}</div>}
        </div>
      </aside>
      <div className="scan-map-panel" data-map-pane inert={!!found}>
        <div className="scan-map-bg"><PlannerMap demo={props.demo} dark={props.dark} decorative centered pickup={pickup} dropoff={null} /></div>
        <div className="radar-scan-stage" aria-hidden="true" inert>
          <div className="radar-map-shade" />
          <div className="radar-pickup-chip">
            <span><DesktopIcon name="pin" size={20} /></span>
            <p><small>ĐIỂM ĐÓN</small><strong>{pickup.label || 'Chưa có dữ liệu'}</strong></p>
          </div>
          <div className="radar-field">
            <i className="radar-ring ring-1" /><i className="radar-ring ring-2" /><i className="radar-ring ring-3" />
            <span className="radar-sweep" />
            {pickup.location && <span className="radar-center-dot"><DesktopIcon name="pin" size={22} /></span>}
            {props.vehicleCategory && [1, 2, 3, 4].map((n) => <span key={n} className={`radar-vehicle vehicle-${n}`} data-category={props.vehicleCategory}>
              <ServiceVehicleArt kind={vehicleKind} />
            </span>)}
          </div>
        </div>
        <div className="scan-map-status" aria-hidden="true">
          <span aria-hidden="true"><PetMascot mood="listening" size={56} /></span>
          <p><small>BÉ XANH</small><strong>{found ? found.assignment ? 'Đã tìm thấy xe cho bác.' : 'Chuyến đi đã được xác nhận.' : badge}</strong></p>
          <i aria-hidden="true" />
        </div>
      </div>
      {found && <>
        <div className="found-dim-backdrop" />
        <section className="found-vehicle-modal" role="dialog" aria-labelledby={`${id}-found`}>
          <FoundVehicleContent found={found} headingId={`${id}-found`} />
        </section>
      </>}
    </div>
  </section>;
}

export function FoundVehicleOverlay({ found }: { found: FoundVehicle }) {
  const headingId = useId();
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    dialog?.querySelector('h2')?.focus({ preventScroll: true });
    return () => dialog?.close();
  }, []);
  return <div className="scan-screen-frame">
    <dialog ref={ref} className="found-vehicle-modal found-vehicle-overlay" aria-labelledby={headingId}
      onCancel={(event) => { event.preventDefault(); found.onContinue(); }}>
      <FoundVehicleContent found={found} headingId={headingId} />
    </dialog>
  </div>;
}

function FoundVehicleContent({ found, headingId }: { found: FoundVehicle; headingId: string }) {
  return <>
    <div className="found-pet-celebration" aria-hidden="true">
      <span className="found-pet-spark spark-1" /><span className="found-pet-spark spark-2" />
      <PetMascot mood="quoting" size={104} />
    </div>
    <span className="found-vehicle-badge"><DesktopIcon name="check" size={17} />
      {found.assignment ? 'ĐÃ TÌM THẤY XE PHÙ HỢP' : 'ĐÃ XÁC NHẬN CHUYẾN'}</span>
    <h2 id={headingId} ref={found.headingRef} tabIndex={-1}>
      {found.assignment ? `Tìm thấy ${found.serviceName || 'xe'} cho bác!` : 'Chuyến đi của bác đã được xác nhận'}</h2>
    <FoundFacts found={found} />
    <div className="found-receipt" role="status">
      <p>Đã xác nhận chuyến · Mã chuyến của bác</p>
      <strong className="booking-code">{found.code}</strong>
    </div>
    <button type="button" className="found-continue" onClick={found.onContinue}>
      Xem thông tin chuyến <DesktopIcon name="chevron" size={20} /></button>
    {found.actions}
  </>;
}

function FoundFacts({ found }: { found: FoundVehicle }) {
  const facts = assignmentDetails(found.assignment);
  const etaS = found.assignment?.etaS;
  return <div className="found-facts">
    {facts.map(([label, value]) => <p className="gsm:m-0" key={label}>{label} <strong>{value}</strong></p>)}
    {!found.assignment && <p className="gsm:m-0">Đang chờ thông tin xe</p>}
    {(found.distanceM !== null || etaS !== undefined) && <p className="gsm:m-0 gsm:flex gsm:flex-wrap gsm:justify-center gsm:gap-x-4">
      {found.distanceM !== null && <span>Tuyến đường <strong>{km(found.distanceM)}</strong></span>}
      {etaS !== undefined && <span>Dự kiến đến đón sau <strong>{Math.ceil(etaS / 60)} phút</strong></span>}
    </p>}
  </div>;
}
