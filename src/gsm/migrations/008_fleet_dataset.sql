-- Vehicle attributes for the simulated EV fleet dataset (src/gsm/seed_data/fleet).
-- Nullable so rows seeded before 008 stay valid. Allocation still reads the 005 columns.
ALTER TABLE fleet_vehicles
    ADD COLUMN service_code varchar(40) REFERENCES service_types(code),
    ADD COLUMN model_code text,
    ADD COLUMN vehicle_label text,
    ADD COLUMN plate_display text,
    ADD COLUMN driver_display_name text,
    ADD COLUMN battery_pct smallint CHECK (battery_pct BETWEEN 0 AND 100),
    ADD COLUMN lat double precision CHECK (lat BETWEEN -90 AND 90),
    ADD COLUMN lng double precision CHECK (lng BETWEEN -180 AND 180),
    ADD CONSTRAINT fleet_position_pair CHECK ((lat IS NULL) = (lng IS NULL));

CREATE INDEX fleet_available_service_order ON fleet_vehicles (region_code, service_code, approach_m, vehicle_ref)
    WHERE available;
