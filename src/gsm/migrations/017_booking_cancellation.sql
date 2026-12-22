ALTER TYPE booking_status ADD VALUE 'CANCELLED';

ALTER TABLE bookings
    ADD COLUMN confirmed_at timestamptz,
    ADD COLUMN cancelled_at timestamptz;
