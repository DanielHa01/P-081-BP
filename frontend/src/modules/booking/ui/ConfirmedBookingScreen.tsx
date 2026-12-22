import type { ReactNode, Ref } from 'react';
import { Link } from 'react-router-dom';
import { DesktopIcon } from '@/shared/ui/DesktopIcon';
import { displayAddress } from '@/shared/lib/address-display';
import { useTheme } from '@/shared/theme/ThemeProvider';
import type { RideGateway, RideObject } from '../api/ride.gateway';
import { bookingAssignment, publicBookingCode, publicServiceName } from '../model/public-booking';
import { BookedTripMap } from './BookedTripMap';
import { SuccessScreen } from './SuccessScreen';

export function ConfirmedBookingScreen({ booking, gateway, demo, quote, serviceName, headingRef, copied, onCopy, actions }: {
  booking: RideObject; gateway: RideGateway; demo: boolean; quote?: RideObject | null; serviceName?: string | null;
  headingRef: Ref<HTMLHeadingElement>; copied: boolean; onCopy: () => Promise<boolean>; actions: ReactNode;
}) {
  const dark = useTheme().resolvedTheme === 'dark';
  const route = booking.route as RideObject | undefined;
  const fare = booking.fare_vnd, distance = route?.distance_m;
  const query = new URLSearchParams({ bookingId: String(booking.booking_id) });
  return <SuccessScreen headingRef={headingRef} code={publicBookingCode(booking.booking_code)} copied={copied} onCopy={onCopy}
    pickup={displayAddress(booking.pickup, 'Chưa có thông tin')} dropoff={displayAddress(booking.dropoff, 'Chưa có thông tin')}
    distanceM={typeof distance === 'number' && Number.isFinite(distance) ? distance : null} bookingFor={booking.booking_for}
    serviceName={publicServiceName(booking.service_name) || serviceName || null} vehicleCategory={booking.vehicle_category}
    assignment={bookingAssignment(booking)} fare={typeof fare === 'number' && Number.isFinite(fare) ? fare : null} fareBasis={booking.fare_basis}
    detailLink={<Link className="success-primary-action" to={`/customer/trips?${query}`}>
      <DesktopIcon name="route" size={21} /> Xem chi tiết chuyến <DesktopIcon name="chevron" size={19} /></Link>}
    actions={actions} map={<BookedTripMap showPickupApproach booking={booking} gateway={gateway} quote={quote} demo={demo} dark={dark} />} />;
}
