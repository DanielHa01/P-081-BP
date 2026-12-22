import type { RideObject } from '../api/ride.gateway';

const text = (value: unknown) => typeof value === 'string' ? value.trim() : '';

export function publicBookingCode(value: unknown): string {
  return text(value).replace(/^GSM-DEMO-/i, 'GSM-');
}

export function publicServiceName(value: unknown): string {
  return text(value).replace(/\s*[—–-]\s*(?:demo|mô phỏng)$/i, '');
}

export type BookingAssignment = {
  vehicle: string;
  plate: string;
  fleetNumber: string;
  driver: string;
  driverRef: string;
  etaS?: number;
};

export function bookingAssignment(booking?: RideObject | null): BookingAssignment | null {
  const snapshot = booking?.dispatch_snapshot;
  if (!snapshot || typeof snapshot !== 'object') return null;
  const dispatch = snapshot as RideObject;
  if (!text(dispatch.vehicle_ref)) return null;

  // Older snapshots put the registration label in the composite vehicle label.
  const [label, embeddedPlate] = text(dispatch.vehicle_label).split(' · ', 2);
  const driver = text(dispatch.driver_display_name);
  const registration = text(dispatch.plate_display) || (!dispatch.vehicle_source ? embeddedPlate : '') || '';
  const legacyFleetNumber = /^(?:VN-?|30)SIM-/i.test(registration);
  const fleetNumber = text(dispatch.catalog_vehicle_code) || (legacyFleetNumber ? registration : '');
  const vehicle = /^(?:simulated (?:car|motorbike)|xe mô phỏng(?: \d+)?)$/i.test(label) ? '' : label;
  return {
    vehicle: text(dispatch.model_name) || vehicle || text(dispatch.model_code),
    plate: legacyFleetNumber ? '' : registration,
    fleetNumber: fleetNumber.replace(/^(VN|30)-?SIM-/i, '$1-'),
    driver: /^simulated driver$/i.test(driver) ? '' : driver,
    driverRef: text(dispatch.driver_ref),
    etaS: typeof dispatch.eta_s === 'number' && Number.isFinite(dispatch.eta_s) && dispatch.eta_s >= 0 ? dispatch.eta_s : undefined,
  };
}

export function assignmentDetails(assignment: BookingAssignment | null): [string, string][] {
  if (!assignment) return [];
  const { vehicle, plate, driver, driverRef } = assignment;
  const details: [string, string][] = [
    ['Dòng xe', vehicle],
    ['Biển số', plate],
    ['Mã xe', assignment.fleetNumber],
    driver ? ['Tài xế', driver] : ['Mã tài xế', driverRef],
  ];
  return details.filter(([, value]) => Boolean(value));
}
