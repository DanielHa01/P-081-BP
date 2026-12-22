export type ServiceOption = { option_id: string; service_type_code?: string; service_name: string; fare_vnd: number; fare_basis: string; eta_s: number; vehicle_ready: boolean; vehicle_category?: 'CAR' | 'MOTORBIKE'; route?: { provider: string; travel_mode: string; distance_m: number; duration_s: number }; map_route?: MapRoute | null };

export function categoryOf(option: ServiceOption): 'CAR' | 'MOTORBIKE' {
  return option.vehicle_category === 'MOTORBIKE' ? 'MOTORBIKE' : 'CAR';
}

export function canBookOption(option: ServiceOption) {
  return option.vehicle_ready && option.fare_basis === 'PROJECT_DEMO' && Number.isSafeInteger(option.fare_vnd) && option.fare_vnd >= 0;
}

export function fareCategories(options: ServiceOption[], unavailable: ('CAR' | 'MOTORBIKE')[]) {
  return (['CAR', 'MOTORBIKE'] as const).filter(category => unavailable.includes(category) || options.some(option => categoryOf(option) === category));
}

export function preferredFareOption(options: ServiceOption[], category: ReturnType<typeof categoryOf>, choice?: { id: string; service?: string }) {
  const eligible = options.filter(option => categoryOf(option) === category && canBookOption(option));
  return eligible.find(option => option.option_id === choice?.id) ??
    (choice?.service ? eligible.find(option => option.service_type_code === choice.service) : undefined) ??
    eligible.reduce<ServiceOption | undefined>((best, option) => !best || option.fare_vnd < best.fare_vnd ? option : best, undefined);
}

/** REST 1.5.0: same shape for every provider; coordinates are [lng, lat]. */
export type MapRoute = {
  provider: 'VIETMAP' | 'MAPBOX' | 'VALHALLA' | 'NOMINATIM_OSRM';
  profile: string;
  geometry: { type: 'LineString'; coordinates: [number, number][] };
  expires_at: string;
  warnings: string[];
};
