CREATE TABLE fleet_vehicles (
    vehicle_ref text PRIMARY KEY,
    vehicle_category text NOT NULL CHECK (vehicle_category IN ('CAR', 'MOTORBIKE')),
    region_code text NOT NULL,
    approach_m integer NOT NULL CHECK (approach_m >= 0),
    remaining_range_m integer NOT NULL CHECK (remaining_range_m >= 0),
    reserve_m integer NOT NULL CHECK (reserve_m >= 0),
    eta_s integer NOT NULL CHECK (eta_s >= 0),
    available boolean NOT NULL DEFAULT true
);

CREATE INDEX fleet_available_order ON fleet_vehicles (region_code, vehicle_category, approach_m, vehicle_ref)
    WHERE available;

ALTER TABLE bookings
    ALTER COLUMN status DROP DEFAULT,
    ADD COLUMN fleet_vehicle_ref text UNIQUE REFERENCES fleet_vehicles(vehicle_ref),
    ADD CONSTRAINT allocated_booking_confirmed CHECK (
        fleet_vehicle_ref IS NULL OR (
            status = 'CONFIRMED' AND dispatch_snapshot IS NOT NULL AND failure_code IS NULL
            AND (dispatch_snapshot->>'vehicle_ref') IS NOT DISTINCT FROM fleet_vehicle_ref
        )
    );
