ALTER TYPE confirmation_channel ADD VALUE IF NOT EXISTS 'OPERATOR_VERBAL';

CREATE TABLE operator_verbal_consents (
    event_id uuid PRIMARY KEY REFERENCES call_events(id) ON DELETE RESTRICT,
    handoff_id uuid NOT NULL REFERENCES handoff_requests(id) ON DELETE RESTRICT,
    operator_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    customer_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    call_session_id uuid NOT NULL REFERENCES call_sessions(id) ON DELETE RESTRICT,
    context_revision integer NOT NULL,
    purpose text NOT NULL,
    summary_hash varchar(64) NOT NULL,
    route_snapshot jsonb,
    confirmation_request_id uuid UNIQUE REFERENCES confirmation_requests(id) ON DELETE RESTRICT,
    attested_at timestamptz NOT NULL,
    CHECK (
        (purpose = 'ROUTE' AND route_snapshot IS NOT NULL AND confirmation_request_id IS NULL) OR
        (purpose = 'BOOKING' AND route_snapshot IS NULL AND confirmation_request_id IS NOT NULL)
    )
);
