import { publicServiceName } from '../model/public-booking';
import type { ServiceOption } from '../model/service-option';
import { ServiceVehicleArt } from './ServiceVehicleArt';

export function ServiceOptionCard({ option, selected, disabled, onSelect }: { option: ServiceOption; selected: boolean; disabled: boolean; onSelect: () => void }) {
  return <label className={`option-card${selected ? ' selected' : ''}`}>
    <input type="radio" name="service-option" value={option.option_id} checked={selected} disabled={disabled} onChange={onSelect} />
    <ServiceVehicleArt kind={option.vehicle_category === 'MOTORBIKE' ? 'bike' : 'car'} />
    <span className="option-info">
      <strong className="option-name">{option.vehicle_category === 'CAR' ? 'Ô tô điện' : option.vehicle_category === 'MOTORBIKE' ? 'Xe máy điện' : publicServiceName(option.service_name)}</strong>
      {option.vehicle_category && <small>{publicServiceName(option.service_name)}</small>}
      {selected && <small className="option-selected" aria-hidden="true">✓ Đang chọn</small>}
      <span className="option-fare"><strong className="option-price">{new Intl.NumberFormat('vi-VN').format(option.fare_vnd)} đ</strong></span>
      <small><b>Xe đến đón</b> {Math.ceil(option.eta_s / 60)} phút</small>
      {option.route && <small><b>Di chuyển</b> {Math.ceil(option.route.duration_s / 60)} phút · {(option.route.distance_m / 1000).toLocaleString('vi-VN')} km</small>}
      {!option.vehicle_ready && <small>Hiện không có xe phù hợp</small>}
      {option.fare_basis !== 'PROJECT_DEMO' && <small>Giá tham khảo, chưa thể đặt xe</small>}
    </span>
  </label>;
}
