import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion, useReducedMotion } from 'framer-motion';
import { panelMotion, buttonPressMotion } from '@/shared/motion/movie-motion';
import { useId, type MouseEvent, type ReactNode, type Ref } from 'react';
import { PetMascot } from '@/shared/assets/PetMascot';
import type { AddressSlot, AddressSuggestion, RideGateway, RoutePreview, VehicleCategory } from '../api/ride.gateway';
import { ServiceVehicleArt } from './ServiceVehicleArt';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import type { Candidate } from '../model/useBookingController';
import { PlannerMap, type PlannerPoint } from './PlannerMap';
import { AddressField } from './AddressField';

type Category = VehicleCategory | null;
/**
 * C3 · Lập hành trình — ported from Figma export `Gsm08RoutePlannerScreen`.
 * Presentation follows the export; every value and action comes from the booking controller.
 */
export function RoutePlanner(props: {
  demo: boolean; headingRef: Ref<HTMLHeadingElement>; locked: boolean; allowAddressEdit?: boolean;
  bookingFor: 'SELF' | 'OTHER'; onBookingFor?: (value: 'SELF' | 'OTHER') => void;
  onUseLocation?: () => void; locating?: boolean; waitingLocationPermission?: boolean; findingLocation?: boolean; locationMessage?: string; locationDraft?: boolean;
  category: Category; onCategory: (value: Category) => void; onReturnToVoice?: () => void;
  pickup: string; dropoff: string; onChange: (slot: AddressSlot, value: string) => void;
  addressIssue?: { slot: AddressSlot; message: string } | null; resolvingAddress?: AddressSlot;
  onSearch: (slot: AddressSlot, choice?: AddressSuggestion, suggestionRevision?: number) => void; onSwap: () => void;
  pickupCandidates: Candidate[]; dropoffCandidates: Candidate[]; pickupId: string; dropoffId: string; onSelect: (slot: AddressSlot, id: string) => void;
  pickupSaved?: boolean; dropoffSaved?: boolean;
  callId?: string; revision?: number; previewAddress?: RideGateway['previewAddress']; dark?: boolean;
  pickupPoint?: PlannerPoint | null; dropoffPoint?: PlannerPoint | null;
  arrivals?: { pickup?: string; dropoff?: string }; preview?: RoutePreview | null; reserveTrail?: (key: string) => boolean; routeStatus?: { label: string; retry?: () => void };
  onConfirm: (event: MouseEvent<HTMLButtonElement>) => void; confirmLabel: string;
  message?: string; actions?: ReactNode;
}) {
  const { demo, locked, bookingFor, pickupCandidates, dropoffCandidates, pickupId, dropoffId, category } = props;
  const id = useId();
  const pickupChosen = props.pickupSaved || !!pickupId;
  const dropoffChosen = props.dropoffSaved || !!dropoffId;
  const canConfirm = !locked && !props.locationDraft && pickupChosen && dropoffChosen;
  const reduced = useReducedMotion();
  const locationStatus = props.findingLocation ? 'Đang tìm địa chỉ quanh vị trí…'
    : props.waitingLocationPermission ? 'Chờ bạn cho phép vị trí trong trình duyệt…'
    : props.locating ? 'Đang lấy tọa độ thiết bị…' : props.locationMessage;
  const fieldIssue = (slot: AddressSlot) => props.addressIssue?.slot === slot &&
    <p id={`${id}-${slot}-issue`} className="planner-field-status" role="alert">{props.addressIssue.message}</p>;
  const resolving = (slot: AddressSlot) => props.resolvingAddress === slot &&
    <p className="planner-field-status" role="status">Đang xác minh địa chỉ…</p>;
  const pickupPoint = props.pickupPoint ?? null;
  const dropoffPoint = props.dropoffPoint ?? null;
  const routeTitle = pickupPoint && dropoffPoint ? pickupPoint.label + ' → ' + dropoffPoint.label
    : pickupPoint?.label ?? dropoffPoint?.label ?? 'Chưa chọn điểm đón và điểm đến';
  const input = (slot: AddressSlot) => <AddressField slot={slot} value={slot === 'PICKUP' ? props.pickup : props.dropoff}
    chosen={slot === 'PICKUP' ? pickupChosen : dropoffChosen} candidates={slot === 'PICKUP' ? pickupCandidates : dropoffCandidates}
    locked={locked && !props.allowAddressEdit} editable={!locked || !!props.allowAddressEdit} callId={props.callId ?? ''} revision={props.revision ?? 0} streetSearch
    invalid={props.addressIssue?.slot === slot} descriptionId={[
      slot === 'PICKUP' && locationStatus ? `${id}-location` : '',
      props.addressIssue?.slot === slot ? `${id}-${slot}-issue` : '',
    ].filter(Boolean).join(' ') || undefined}
    previewAddress={props.previewAddress} onChange={props.onChange} onSearch={props.onSearch} onSelect={props.onSelect} />;
  return <section className="route-planner-frame" aria-labelledby={`${id}-title`}>
    <div className="route-planner-layout" data-map-stage="planner">
      <aside className="directions-sidebar urban-map-surface">
        <SidebarControls label="lập hành trình" icon="route" />
        <UrbanMapArtwork surface="neutral" />
        <div className="directions-scroll">
          <motion.header className="directions-head movie-motion" {...panelMotion}>
            <span className="gsm08-section-kicker"><DesktopIcon name="keyboard" size={19} /> NHẬP ĐỊA CHỈ THỦ CÔNG</span>
            <div className="planner-title-row">
              <h1 id={`${id}-title`} ref={props.headingRef} tabIndex={-1}>Lập hành trình</h1>
              {props.onReturnToVoice && <button type="button" className="planner-voice-return"
                aria-label="Quay lại trợ lý giọng nói" title="Quay lại trợ lý giọng nói"
                onClick={props.onReturnToVoice}><PetMascot size={38} /></button>}
            </div>
            <p>Nhập điểm đón và điểm đến để xem tuyến đường phù hợp.</p>
          </motion.header>
          <div className="planner-mode-row">
            <div className="planner-rider-toggle" role="group" aria-label="Người đi">
              {([['SELF', 'Đặt cho mình'], ['OTHER', 'Đặt hộ']] as const).map(([value, label]) =>
                <button key={value} type="button" className={bookingFor === value ? 'active' : ''} aria-pressed={bookingFor === value}
                  disabled={locked || !props.onBookingFor} onClick={() => props.onBookingFor?.(value)}>{label}</button>)}
            </div>
            <div className="planner-transport-toggle" role="group" aria-label="Loại xe ưu tiên khi xem báo giá">
              <button type="button" className={category !== 'MOTORBIKE' ? 'active' : ''} aria-pressed={category !== 'MOTORBIKE'} aria-label="Ô tô"
                disabled={locked} onClick={() => props.onCategory('CAR')}><ServiceVehicleArt kind="car" /></button>
              <button type="button" className={category === 'MOTORBIKE' ? 'active' : ''} aria-pressed={category === 'MOTORBIKE'} aria-label="Xe máy"
                disabled={locked} onClick={() => props.onCategory('MOTORBIKE')}><ServiceVehicleArt kind="bike" /></button>
            </div>
          </div>
          <section className="connected-address-box" aria-label="Điểm đón và điểm đến">
            <div className="connected-address-track" aria-hidden="true"><span /><i /><i /><i /><b><DesktopIcon name="pin" size={14} /></b></div>
            <div className="planner-inputs">
              <div className="planner-field" data-arriving={!!props.arrivals?.pickup || undefined}>
                <span aria-hidden="true">ĐIỂM ĐÓN</span>
                {input('PICKUP')}
                {resolving('PICKUP')}
                {fieldIssue('PICKUP')}
                {props.onUseLocation && <button type="button" className="use-location-chip" disabled={locked || props.findingLocation}
                  aria-busy={props.locating || props.findingLocation}
                  onPointerDown={(event) => { if (event.button === 0) event.preventDefault(); }}
                  onClick={(event) => {
                    // Close the address popup after activation, so it cannot move the button mid-click.
                    event.currentTarget.focus({ preventScroll: true });
                    props.onUseLocation?.();
                  }}>
                  <DesktopIcon name="route" size={16} /> Dùng vị trí hiện tại</button>}
                {locationStatus && <p id={`${id}-location`} className="planner-field-status" role="status">{locationStatus}</p>}
              </div>
              <div className="planner-field" data-arriving={!!props.arrivals?.dropoff || undefined}>
                <span aria-hidden="true">ĐIỂM ĐẾN</span>
                {input('DROPOFF')}
                {resolving('DROPOFF')}
                {fieldIssue('DROPOFF')}
              </div>
            </div>
            <button type="button" className="swap-route-button" aria-label="Đổi điểm đón và điểm đến"
              disabled={locked || !(props.pickup || props.dropoff || pickupPoint || dropoffPoint)} onClick={props.onSwap}>⇅</button>
          </section>
          {props.message && <p className="planner-message" role="alert">{props.message}</p>}
          {props.actions && <div className="planner-secondary">{props.actions}</div>}
        </div>
        <div className="planner-sticky-action">
          <motion.button type="button" disabled={!canConfirm} onClick={props.onConfirm}
            {...(canConfirm && !reduced && window.matchMedia?.('(min-width: 961px)').matches ? buttonPressMotion : {})}>
            <DesktopIcon name="route" size={22} />{props.confirmLabel}<DesktopIcon name="chevron" size={20} />
          </motion.button>
        </div>
      </aside>
      <div className="planner-map-panel" data-map-pane>
        <div className="planner-map-header">
          <div><small role={props.routeStatus || props.preview ? 'status' : undefined}>{props.routeStatus?.label ?? (props.preview ? 'Tuyến xem trước · ' + (props.preview.vehicle_category === 'CAR' ? 'ô tô' : 'xe máy') : 'Tuyến đường đang chọn')}</small>
            <strong title={routeTitle}>{routeTitle}</strong></div>
          {props.preview && <span><b>{props.preview.route.distance_m < 1000 ? props.preview.route.distance_m + ' m' : (props.preview.route.distance_m / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 }) + ' km'}</b>
            {Math.ceil(props.preview.route.duration_s / 60)} phút</span>}
          {props.routeStatus?.retry && <button type="button" className="button button-secondary" onClick={props.routeStatus.retry}>Thử lại</button>}
        </div>
        <PlannerMap arrivals={props.arrivals} demo={demo} pickup={pickupPoint} dropoff={dropoffPoint} preview={props.preview} reserveTrail={props.reserveTrail} dark={props.dark} />
        <div className="planner-map-legend" aria-hidden="true">
          <span><i className="pickup" /> Điểm đón</span>
          <span><i className="dropoff" /> Điểm đến</span>
        </div>
      </div>
    </div>
  </section>;
}
