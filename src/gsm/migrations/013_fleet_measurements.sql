CREATE TABLE fleet_measurement_feeds (
    region_code text PRIMARY KEY,
    source_id text NOT NULL,
    captured_at timestamptz NOT NULL,
    content_sha256 text NOT NULL,
    active boolean NOT NULL
);

ALTER TABLE fleet_vehicles
    ADD COLUMN observed_at timestamptz,
    ADD COLUMN observed_status text CHECK (observed_status IN ('AVAILABLE','BUSY','CHARGING','OFFLINE')),
    ADD COLUMN allocated_at timestamptz;
