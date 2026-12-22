ALTER TABLE bookings
    ADD COLUMN fleet_catalog_location jsonb,
    ADD CONSTRAINT booking_catalog_location_shape
        CHECK (jsonb_typeof(fleet_catalog_location) IN ('object', 'null'));

COMMENT ON COLUMN bookings.fleet_catalog_location IS
    'Approved static fleet coordinate frozen at allocation. SQL NULL denotes a legacy booking; JSON null denies fallback.';
