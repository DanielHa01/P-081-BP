import type { RideObject } from '../api/ride.gateway';
import { statusLabel } from '@/shared/ui/statusLabel';
import { displayAddress } from '@/shared/lib/address-display';
import { assignmentDetails, bookingAssignment, publicServiceName } from '../model/public-booking';

export function bookingAddress(value: unknown): string {
  return displayAddress(value, 'Chưa có thông tin');
}

export function FareBasis({ basis }: { basis: unknown }) {
  if (basis === 'PROJECT_DEMO') return null;
  if (basis === 'PUBLIC_REFERENCE_ESTIMATE') return <p>Giá tham khảo</p>;
  return <p>Chưa có thông tin nguồn giá</p>;
}

/** Show only the server's persisted booking snapshot. */
export function BookingSnapshot({ booking, presentation }: { booking: RideObject; presentation?: 'trip' }) {
  if (booking.kind !== 'BOOKING') return null;
  const assignment = bookingAssignment(booking);
  const vehicleDetails = assignmentDetails(assignment);
  const route = booking.route as Record<string, unknown> | undefined;
  if (presentation === 'trip') return <div className="booking-snapshot trip-snapshot">
    <div className="trip-timeline">
      <header><h3>Hành trình</h3>{typeof route?.distance_m === 'number' && <span>{(route.distance_m / 1000).toLocaleString('vi-VN')} km</span>}</header>
      <p>Điểm đón: <strong>{bookingAddress(booking.pickup)}</strong></p>
      <p>Điểm đến: <strong>{bookingAddress(booking.dropoff)}</strong></p>
    </div>
    <dl className="trip-facts">
      <div><dt>Loại xe</dt><dd>{publicServiceName(booking.service_name) || 'Chưa có thông tin'}</dd></div>
      {vehicleDetails.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      <div><dt>Cước đã lưu</dt><dd>{typeof booking.fare_vnd === 'number' ? `${booking.fare_vnd.toLocaleString('vi-VN')} đ` : 'Chưa có thông tin'}</dd></div>
      <div><dt>Người đi</dt><dd>{booking.booking_for === 'OTHER' ? 'Đặt hộ' : booking.booking_for === 'SELF' ? 'Đặt cho mình' : 'Chưa có thông tin'}</dd></div>
    </dl>
    <FareBasis basis={booking.fare_basis} />
  </div>;
  return <div className="booking-snapshot">
    <p>Trạng thái: {booking.status === 'CANCELLED' ? 'Đã hủy' : statusLabel(booking.status)}</p>
    {booking.booking_for === 'OTHER' && <p>Đặt hộ người khác</p>}
    <p>Điểm đón: {bookingAddress(booking.pickup)}</p>
    <p>Điểm đến: {bookingAddress(booking.dropoff)}</p>
    <p>Phương án: {publicServiceName(booking.service_name) || 'Chưa có thông tin'}</p>
    <p>Giá: {typeof booking.fare_vnd === 'number' ? `${booking.fare_vnd.toLocaleString('vi-VN')} đ` : 'Chưa có thông tin'}</p>
    <FareBasis basis={booking.fare_basis} />
    {booking.status === 'CONFIRMED' && <dl className="detail-list dispatch-details">
      {vehicleDetails.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      {!assignment && <><dt>Trạng thái đón</dt><dd>Đang chờ thông tin xe</dd></>}
      {typeof route?.distance_m === 'number' && <><dt>Quãng đường</dt><dd>{(route.distance_m / 1000).toLocaleString('vi-VN')} km</dd></>}
    </dl>}
  </div>;
}
