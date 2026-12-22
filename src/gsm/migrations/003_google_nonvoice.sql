-- Additive upgrade. Never rewrite immutable 001/002 or legacy replay bodies.
ALTER TABLE service_types
    ADD COLUMN vehicle_category text NOT NULL DEFAULT 'CAR',
    ADD COLUMN travel_mode text NOT NULL DEFAULT 'DRIVE',
    ADD CHECK ((vehicle_category='CAR' AND travel_mode='DRIVE') OR
               (vehicle_category='MOTORBIKE' AND travel_mode='TWO_WHEELER'));

ALTER TABLE quotes
    ADD COLUMN booking_for text NOT NULL DEFAULT 'SELF' CHECK (booking_for IN ('SELF','OTHER')),
    ADD COLUMN availability jsonb;

ALTER TABLE quote_options
    ADD COLUMN vehicle_category text NOT NULL DEFAULT 'CAR' CHECK (vehicle_category IN ('CAR','MOTORBIKE')),
    ADD COLUMN route_metrics jsonb;
-- All pre-003 services used driving. Provider provenance cannot be recovered.
UPDATE quote_options o SET route_metrics=jsonb_build_object(
    'provider','LEGACY_UNKNOWN','travel_mode','DRIVE','distance_m',q.distance_m,'duration_s',q.duration_s),
    fare_breakdown=o.fare_breakdown || jsonb_build_object(
        'service_name',COALESCE(o.fare_breakdown->>'service_name',s.display_name),
        'service_type_code',s.code)
FROM quotes q, service_types s WHERE q.id=o.quote_id AND s.id=o.service_type_id;
ALTER TABLE quote_options ALTER COLUMN route_metrics SET NOT NULL;
ALTER TABLE quote_options ADD CHECK (
    (vehicle_category='CAR' AND route_metrics->>'travel_mode'='DRIVE') OR
    (vehicle_category='MOTORBIKE' AND route_metrics->>'travel_mode'='TWO_WHEELER'));

ALTER TABLE confirmation_requests ADD COLUMN summary_text text, ADD COLUMN summary_version integer;
-- Freeze legacy text without adding SELF or modifying its original hash/receipt.
UPDATE confirmation_requests c SET summary_text =
    (q.pickup->>'display_address') || ' → ' || (q.dropoff->>'display_address') || ' | ' ||
    (o.fare_breakdown->>'service_name') || ' | ' ||
    to_char(c.amount_vnd,'FM999,999,999,999,999,999,999') || ' VND (' || o.fare_basis::text || ')',
    summary_version=1
FROM quotes q, quote_options o WHERE q.id=c.quote_id AND o.id=c.selected_option_id;
ALTER TABLE confirmation_requests ALTER COLUMN summary_text SET NOT NULL;
ALTER TABLE confirmation_requests ALTER COLUMN summary_version SET NOT NULL;

UPDATE call_sessions SET state_snapshot=jsonb_set(state_snapshot,'{booking_for}','"SELF"')
WHERE NOT state_snapshot ? 'booking_for';
