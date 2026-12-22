import { publicServiceName } from '../model/public-booking';
import { SidebarControls } from '@/shared/ui/SidebarControls';
import { UrbanMapArtwork } from '@/shared/ui/UrbanMapArtwork';
import { motion, useReducedMotion } from 'framer-motion';
import { useId, type MouseEvent, type ReactNode, type Ref } from 'react';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { PetMascot } from '@/shared/assets/PetMascot';
import { canBookOption, categoryOf, fareCategories, type ServiceOption } from '../model/service-option';
import { ServiceVehicleArt } from './ServiceVehicleArt';
import './fare-screen.css';
import './fare-utilities.css';

type Category = 'CAR' | 'MOTORBIKE';
const money = (value: number) => `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
const km = (meters: number) => meters < 1000 ? `${meters} m` : `${(meters / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} km`;
const validNumber = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
const minutesFor = (seconds: number) => Math.ceil(seconds / 60);
const buttonInteraction = [
  'gsm:focus-visible:[outline:3px_solid_var(--call-focus)] gsm:focus-visible:outline-offset-[3px]',
  'gsm:enabled:hover:brightness-110 gsm:enabled:active:brightness-95',
  'gsm:motion-safe:transition-[filter,box-shadow] gsm:motion-safe:duration-150 gsm:motion-safe:ease-[var(--motion-ease)]',
].join(' ');
const tabInteraction = 'gsm:enabled:hover:[box-shadow:inset_0_2px_var(--call-accent)]!';
const rowInteraction = [
  'gsm:has-[:enabled]:hover:border-[var(--call-accent)]! gsm:has-[:enabled]:active:border-[var(--call-focus)]!',
  'gsm:has-[:enabled]:hover:[box-shadow:0_4px_14px_color-mix(in_srgb,var(--call-accent)_20%,transparent)]!',
  'gsm:has-[:focus-visible]:[outline:3px_solid_var(--call-focus)] gsm:has-[:focus-visible]:outline-offset-[-5px]',
  'gsm:motion-safe:transition-[border-color,box-shadow] gsm:motion-safe:duration-150 gsm:motion-safe:ease-[var(--motion-ease)]',
  'gsm:motion-safe:[&>.service-vehicle-art]:transition-transform gsm:motion-safe:[&>.service-vehicle-art]:duration-150',
  'gsm:motion-safe:has-[:enabled]:hover:[&>.service-vehicle-art]:-translate-y-0.5',
  'gsm:motion-safe:has-[:enabled]:hover:[&>.service-vehicle-art]:scale-[1.045]',
].join(' ');
const selectionRing = 'fare-selection-ring gsm:box-border gsm:inline-flex gsm:size-[26px] gsm:items-center gsm:justify-center gsm:rounded-full gsm:[border:2px_solid_var(--call-control-line)]';
const selectionMark = 'fare-selection-mark gsm:relative gsm:z-1 gsm:[background-color:var(--call-accent)] gsm:[color:var(--call-form)]';

export type FareAvailability = { category: Category; text: string };

/**
 * C4 · Báo giá & chọn loại xe — ported from Figma export `Gsm08FareScreen`.
 * Every price, ETA and distance comes from the server quote; nothing is computed client-side.
 */
export function FareScreen(props: {
  headingRef: Ref<HTMLHeadingElement>; options: ServiceOption[]; selectedId: string; onSelect: (id: string) => void;
  category: Category | null; onCategory: (value: Category) => void; isDisabled: (option: ServiceOption) => boolean;
  remaining: number; pickup: string; dropoff: string; availability: FareAvailability[];
  canContinue: boolean; onContinue: (event: MouseEvent<HTMLButtonElement>) => void;
  canRefresh: boolean; onRefresh?: () => void; onFareOnly?: () => void; onEditTrip?: () => void; locked: boolean;
  replay?: ReactNode; routeMap?: ReactNode; actions?: ReactNode;
}) {
  const { options, selectedId, remaining } = props;
  const id = useId();
  const reduced = useReducedMotion();
  const categories = fareCategories(options, props.availability.map(item => item.category));
  const active: Category = props.category && categories.includes(props.category) ? props.category : categories[0] ?? 'CAR';
  const visible = options.filter((option) => categoryOf(option) === active);
  const selected = visible.find((option) => option.option_id === selectedId);
  const expired = remaining <= 0;
  const isDisabled = (option: ServiceOption) => expired || props.locked || !canBookOption(option) || props.isDisabled(option);
  const distinctPrices = new Set(visible.filter((option) => !isDisabled(option)).map((option) => option.fare_vnd));
  const cheapest = distinctPrices.size > 1 ? Math.min(...distinctPrices) : null;
  const canContinue = props.canContinue && !!selected && !isDisabled(selected);
  const distance = (selected ?? visible[0])?.route?.distance_m;
  const minutes = String(Math.floor(remaining / 60)).padStart(2, '0'), seconds = String(remaining % 60).padStart(2, '0');
  const notices = props.availability;
  return <section className="fare-screen-frame" aria-labelledby={`${id}-title`}>
    <div className="fare-screen-layout">
      <aside className="fare-voice-panel urban-map-surface" aria-label="Tóm tắt báo giá">
        <SidebarControls label="tóm tắt báo giá" icon="car" />
        <UrbanMapArtwork />
        <div className="fare-sidebar-content">
        <div className="fare-panel-status gsm:motion-safe:transition-[margin-block-end] gsm:motion-safe:ease-out gsm:motion-safe:[transition-duration:var(--mini-slide-time,0ms)] gsm:motion-safe:[transition-delay:var(--mini-row-delay,0ms)]">
          <span role="group" aria-label="GSM-08 đang báo giá" className="gsm:whitespace-nowrap">
            <DesktopIcon name="sparkle" size={19} />
            <span className="fare-status-full" aria-hidden="true">GSM-08 ĐANG BÁO GIÁ</span>
            <span className="fare-status-compact" aria-hidden="true">BÁO GIÁ</span>
          </span>
          {props.replay}
        </div>
        {props.routeMap && <div className="fare-route-map">{props.routeMap}</div>}
        <div className="fare-voice-summary">
          <div className="quote-pet-stage">
            <PetMascot mood="quoting" size={150} />
            <span className="pet-quote-pointer" aria-hidden="true">Xem giá bên phải <DesktopIcon name="chevron" size={16} /></span>
          </div>
          <p className="fare-voice-headline">{selected ? `Cước dự kiến cho ${publicServiceName(selected.service_name)} là ${money(selected.fare_vnd)}.` : 'Chọn một phương án để xem cước dự kiến.'}</p>
          <p>GSM-08 đã tìm được {options.length} lựa chọn{distance ? ` cho hành trình ${km(distance)}` : ''}.</p>
        </div>
        <div className="quote-validity">
          <span aria-hidden="true"><DesktopIcon name="clock" size={21} /></span>
          {remaining > 0 ? <>
            <div className="quote-meta"><small>BÁO GIÁ CÓ HIỆU LỰC TRONG</small><strong aria-label={`Giá còn hiệu lực ${minutes}:${seconds}`}>{minutes}:{seconds}</strong></div>
            <p>Giá được giữ nguyên trong thời gian này</p>
          </> : <div className="quote-expired">
            <p role="status">Báo giá đã hết hạn</p>
            {props.onRefresh && <button type="button" className={`refresh-fare-button ${buttonInteraction}`}
              disabled={!props.canRefresh} onClick={props.onRefresh}>Lấy báo giá mới</button>}
          </div>}
        </div>
        <div className="fare-route-mini">
          <div className="mini-route-rail" aria-hidden="true"><span /><i /><b /></div>
          <div>
            <p><small>ĐIỂM ĐÓN</small><strong>{props.pickup || 'Chưa có dữ liệu'}</strong></p>
            <p><small>ĐIỂM ĐẾN</small><strong>{props.dropoff || 'Chưa có dữ liệu'}</strong></p>
          </div>
          {distance ? <span>{km(distance)}</span> : null}
        </div>

        </div>
      </aside>
      <div className="vehicle-selection-panel gsm:motion-safe:animate-[fare-panel-enter_var(--motion-enter)_var(--motion-ease)]">
        <header className="vehicle-selection-head">
          <div>
            <span className="gsm08-section-kicker"><DesktopIcon name="car" size={19} /> CHỌN PHƯƠNG TIỆN</span>
            <h2 id={`${id}-title`} ref={props.headingRef} tabIndex={-1}>Bác muốn đi bằng xe nào?</h2>
            <p>Giá dưới đây là tổng cước dự kiến cho toàn bộ hành trình.</p>
          </div>
          <span className="fixed-fare-badge">
            <DesktopIcon name="shield" size={20} />
            <span><strong>Giá trọn gói</strong></span>
          </span>
        </header>
        {categories.length > 1 && <div className="service-folder-tabs" role="group" aria-label="Loại phương tiện">
          {categories.map((value) => <button key={value} type="button" className={`${active === value ? 'active' : ''} ${buttonInteraction} ${tabInteraction}`} aria-pressed={active === value}
            disabled={props.locked} onClick={() => props.onCategory(value)}>
            {value === 'CAR' ? <><ServiceVehicleArt kind="car" /> Ô tô</> : <><ServiceVehicleArt kind="bike" /> Xe máy</>}
          </button>)}
        </div>}
        <fieldset className={`service-tier-container${categories.length > 1 ? '' : ' no-tabs'}`}>
          <legend className="fare-visually-hidden">Chọn phương án</legend>
          {notices.map((item) => <p key={item.text} className="service-tier-notice" role="status">{item.text}</p>)}
          {visible.map((option) => {
            const isSelected = option.option_id === selectedId;
            const disabled = isDisabled(option);
            const duration = option.route?.duration_s;
            const meters = option.route?.distance_m;
            const tripDetails = [validNumber(duration) ? `${minutesFor(duration)} phút di chuyển` : null,
              validNumber(meters) ? `${(meters / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 3 })} km` : null].filter(Boolean).join(' · ');
            return <label key={option.option_id} className={`service-tier-row ${rowInteraction}${isSelected ? ' selected' : ''}`}>
              <input type="radio" className="service-tier-radio" name={`${id}-option`} value={option.option_id} checked={isSelected}
                disabled={disabled} onChange={() => props.onSelect(option.option_id)} />
              <ServiceVehicleArt kind={categoryOf(option) === 'MOTORBIKE' ? 'bike' : 'car'} />
              <span className="service-tier-copy">
                <strong>{publicServiceName(option.service_name)}</strong>
                <span className="service-metadata">
                  <span><DesktopIcon name="clock" size={16} /> {validNumber(option.eta_s) ? `Đón trong ~${minutesFor(option.eta_s)} phút` : 'Chưa có thời gian đón'}</span>
                  {tripDetails && <span>{tripDetails}</span>}
                </span>
                <b>{!option.vehicle_ready ? 'Hiện không có xe phù hợp' : option.fare_basis !== 'PROJECT_DEMO' ? 'Giá tham khảo, chưa thể đặt xe' : categoryOf(option) === 'MOTORBIKE' ? 'Xe máy điện' : 'Ô tô điện'}</b>
              </span>
              <span className="service-tier-price gsm:text-right gsm:[font-variant-numeric:tabular-nums]">
                <strong>{validNumber(option.fare_vnd) ? money(option.fare_vnd) : 'Chưa có giá'}</strong>
                {!disabled && cheapest === option.fare_vnd && <small>Giá thấp nhất</small>}
              </span>
              <span className="large-radio" aria-hidden="true">
                <motion.span key={isSelected ? 'selected' : 'unselected'} initial={false}
                  className={isSelected ? `${selectionRing} ${selectionMark}` : selectionRing}
                  layoutId={isSelected && !reduced ? `${id}-fare-selection` : undefined}
                  transition={{ layout: { duration: 0.18, ease: [0.22, 1, 0.36, 1] } }}>
                  {isSelected && <DesktopIcon name="check" size={15} />}
                </motion.span>
                <small className={isSelected ? undefined : 'gsm:invisible'}>Đang chọn</small>
              </span>
            </label>;
          })}
        </fieldset>
        <div className="fare-assurance">
          <span aria-hidden="true"><DesktopIcon name="shield" size={23} /></span>
          <p><strong>Cước hiển thị theo phương án được cấp</strong>Bác sẽ thấy lại tổng cước trước khi đồng ý đặt xe.</p>
        </div>
        <div className="fare-screen-actions">
          {!expired && !visible.some(canBookOption) && <p className="service-tier-notice gsm:col-span-full" role="status">
            Nhóm xe này chưa có phương án có thể đặt. {categories.length > 1 ? 'Bác có thể chọn nhóm xe khác hoặc sửa hành trình.' : 'Bác có thể sửa hành trình và lấy báo giá mới.'}
          </p>}
          <button type="button" className={`continue-fare-button ${buttonInteraction}`} disabled={!canContinue} onClick={props.onContinue}>
            <DesktopIcon name={active === 'CAR' ? 'car' : 'route'} size={23} />
            <span title={publicServiceName(selected?.service_name)}>{selected ? `Tiếp tục với ${publicServiceName(selected.service_name)}` : 'Tiếp tục'}</span>
            <DesktopIcon name="chevron" size={21} />
          </button>
          {props.onFareOnly && <button type="button" className={`fare-only-button ${buttonInteraction}`} disabled={props.locked} onClick={props.onFareOnly}>
            <DesktopIcon name="clock" size={21} /> Chỉ xem giá</button>}
          {(props.onEditTrip || props.actions) && <div className="gsm:col-span-full gsm:flex gsm:flex-wrap gsm:items-center gsm:justify-center gsm:gap-x-4">
            {props.onEditTrip && <button type="button" className="button button-ghost gsm:min-h-11! gsm:px-[9px]! gsm:py-1! gsm:text-xs! gsm:leading-[1.5]! gsm:font-bold!" disabled={props.locked} onClick={props.onEditTrip}>
              Sửa hành trình</button>}
            {props.actions}
          </div>}
        </div>
      </div>
    </div>
  </section>;
}
