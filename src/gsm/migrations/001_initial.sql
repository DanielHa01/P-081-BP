CREATE TYPE user_role AS ENUM ('CUSTOMER', 'OPERATOR');

CREATE TYPE user_status AS ENUM ('ACTIVE', 'DISABLED');

CREATE TYPE voice_mode AS ENUM ('MOCK', 'LIVE');

CREATE TYPE call_status AS ENUM ('ACTIVE', 'WAITING_HUMAN', 'HUMAN_ACTIVE', 'ENDED');

CREATE TYPE speaker_role AS ENUM ('CUSTOMER', 'AGENT', 'OPERATOR', 'SYSTEM');

CREATE TYPE input_channel AS ENUM ('VOICE', 'TEXT', 'BUTTON', 'SYSTEM');

CREATE TYPE handoff_status AS ENUM ('WAITING', 'CLAIMED', 'RESOLVED', 'CANCELLED');

CREATE TYPE fare_basis AS ENUM ('PROJECT_DEMO', 'PUBLIC_REFERENCE_ESTIMATE');

CREATE TYPE quote_status AS ENUM ('READY', 'CONSUMED', 'EXPIRED', 'INVALIDATED');

CREATE TYPE confirmation_status AS ENUM ('PENDING', 'CONFIRMED', 'REJECTED', 'EXPIRED', 'INVALIDATED');

CREATE TYPE confirmation_channel AS ENUM ('VOICE', 'BUTTON');

CREATE TYPE booking_status AS ENUM ('PENDING_DISPATCH', 'CONFIRMED', 'NO_VEHICLE', 'FAILED');

CREATE TYPE dispatch_mode AS ENUM ('SIMULATED');

CREATE TYPE tool_effect AS ENUM ('READ_ONLY', 'MUTATING');

CREATE TYPE tool_status AS ENUM ('RUNNING', 'SUCCEEDED', 'FAILED', 'UNKNOWN');

CREATE TYPE idempotency_status AS ENUM ('PROCESSING', 'SUCCEEDED', 'FAILED', 'UNKNOWN');

CREATE TABLE users (
    id uuid PRIMARY KEY NOT NULL,
    email varchar(254) NOT NULL UNIQUE,
    password_hash text NOT NULL,
    display_name varchar(120) NOT NULL,
    role user_role NOT NULL,
    status user_status NOT NULL DEFAULT 'ACTIVE',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE service_types (
    id uuid PRIMARY KEY NOT NULL,
    code varchar(40) NOT NULL UNIQUE,
    display_name varchar(120) NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    sort_order smallint NOT NULL DEFAULT 0
);

CREATE TABLE pricing_policies (
    expires_at timestamptz,
    source_url text,
    id uuid PRIMARY KEY NOT NULL,
    service_type_id uuid NOT NULL,
    version varchar(40) NOT NULL,
    region_code varchar(40) NOT NULL,
    basis fare_basis NOT NULL DEFAULT 'PROJECT_DEMO',
    rules jsonb NOT NULL,
    effective_at timestamptz NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_sessions (
    ended_at timestamptz,
    id uuid PRIMARY KEY NOT NULL,
    customer_id uuid NOT NULL,
    status call_status NOT NULL DEFAULT 'ACTIVE',
    voice_mode voice_mode NOT NULL DEFAULT 'MOCK',
    context_revision integer NOT NULL DEFAULT 0,
    audio_epoch integer NOT NULL DEFAULT 0,
    state_snapshot jsonb NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE conversation_messages (
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    speaker speaker_role NOT NULL,
    channel input_channel NOT NULL,
    turn_id uuid NOT NULL,
    audio_epoch integer NOT NULL,
    text_redacted text NOT NULL,
    is_final boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_events (
    message_id uuid,
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    seq bigint NOT NULL,
    client_event_id uuid,
    event_type varchar(80) NOT NULL,
    context_revision integer NOT NULL,
    audio_epoch integer NOT NULL,
    payload_redacted jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE handoff_requests (
    resolved_at timestamptz,
    claimed_at timestamptz,
    assigned_operator_id uuid,
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    reason_code varchar(60) NOT NULL,
    status handoff_status NOT NULL DEFAULT 'WAITING',
    context_summary jsonb NOT NULL,
    requested_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE quotes (
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    status quote_status NOT NULL DEFAULT 'READY',
    basis fare_basis NOT NULL DEFAULT 'PROJECT_DEMO',
    context_revision integer NOT NULL,
    pickup jsonb NOT NULL,
    dropoff jsonb NOT NULL,
    distance_m integer NOT NULL,
    duration_s integer NOT NULL,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE quote_options (
    id uuid PRIMARY KEY NOT NULL,
    quote_id uuid NOT NULL,
    service_type_id uuid NOT NULL,
    pricing_policy_id uuid NOT NULL,
    rank smallint NOT NULL,
    fare_vnd bigint NOT NULL,
    eta_s integer NOT NULL,
    vehicle_ready boolean NOT NULL,
    fare_breakdown jsonb NOT NULL
);

CREATE TABLE confirmation_requests (
    confirmed_at timestamptz,
    confirmed_via confirmation_channel,
    confirmed_event_id uuid,
    presented_event_id uuid,
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    quote_id uuid NOT NULL,
    selected_option_id uuid NOT NULL,
    context_revision integer NOT NULL,
    amount_vnd bigint NOT NULL,
    summary_hash varchar(64) NOT NULL,
    status confirmation_status NOT NULL DEFAULT 'PENDING',
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE idempotency_records (
    http_status smallint,
    id uuid PRIMARY KEY NOT NULL,
    actor_id uuid NOT NULL,
    operation varchar(80) NOT NULL,
    key uuid NOT NULL,
    request_hash varchar(64) NOT NULL,
    status idempotency_status NOT NULL DEFAULT 'PROCESSING',
    response_body jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE TABLE bookings (
    failure_code varchar(60),
    id uuid PRIMARY KEY NOT NULL,
    booking_code varchar(32) NOT NULL UNIQUE,
    call_session_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    quote_id uuid NOT NULL UNIQUE,
    selected_option_id uuid NOT NULL,
    confirmation_request_id uuid NOT NULL UNIQUE,
    idempotency_record_id uuid NOT NULL UNIQUE,
    status booking_status NOT NULL DEFAULT 'PENDING_DISPATCH',
    fare_vnd bigint NOT NULL,
    dispatch_mode dispatch_mode NOT NULL DEFAULT 'SIMULATED',
    dispatch_snapshot jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE agent_tool_calls (
    finished_at timestamptz,
    error_code varchar(60),
    result_redacted jsonb,
    idempotency_record_id uuid,
    id uuid PRIMARY KEY NOT NULL,
    call_session_id uuid NOT NULL,
    logical_operation_id uuid NOT NULL,
    attempt_no smallint NOT NULL DEFAULT 1,
    tool_name varchar(80) NOT NULL,
    effect tool_effect NOT NULL,
    status tool_status NOT NULL DEFAULT 'RUNNING',
    context_revision integer NOT NULL,
    audio_epoch integer NOT NULL,
    request_redacted jsonb NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX ON pricing_policies (service_type_id, region_code, version);

CREATE UNIQUE INDEX ON call_sessions (id, customer_id);

CREATE INDEX ON call_sessions (customer_id, started_at);

CREATE UNIQUE INDEX ON conversation_messages (id, call_session_id);

CREATE INDEX ON conversation_messages (call_session_id, created_at);

CREATE UNIQUE INDEX ON call_events (id, call_session_id);

CREATE UNIQUE INDEX ON call_events (call_session_id, seq);

CREATE UNIQUE INDEX ON call_events (call_session_id, client_event_id);

CREATE INDEX ON handoff_requests (status, requested_at);

CREATE UNIQUE INDEX ON quotes (id, call_session_id, customer_id);

CREATE INDEX ON quotes (call_session_id, created_at);

CREATE UNIQUE INDEX ON quote_options (id, quote_id);

CREATE UNIQUE INDEX ON quote_options (quote_id, rank);

CREATE UNIQUE INDEX ON confirmation_requests (id, quote_id, selected_option_id);

CREATE INDEX ON confirmation_requests (call_session_id, created_at);

CREATE UNIQUE INDEX ON idempotency_records (actor_id, operation, key);

CREATE INDEX ON bookings (customer_id, created_at);

CREATE INDEX ON bookings (status, created_at);

CREATE UNIQUE INDEX ON agent_tool_calls (call_session_id, logical_operation_id, attempt_no);

CREATE INDEX ON agent_tool_calls (call_session_id, started_at);

ALTER TABLE pricing_policies ADD CONSTRAINT policy_service FOREIGN KEY (service_type_id) REFERENCES service_types (id) ON DELETE RESTRICT;

ALTER TABLE call_sessions ADD CONSTRAINT call_customer FOREIGN KEY (customer_id) REFERENCES users (id) ON DELETE RESTRICT;

ALTER TABLE conversation_messages ADD CONSTRAINT message_call FOREIGN KEY (call_session_id) REFERENCES call_sessions (id) ON DELETE RESTRICT;

ALTER TABLE call_events ADD CONSTRAINT event_call FOREIGN KEY (call_session_id) REFERENCES call_sessions (id) ON DELETE RESTRICT;

ALTER TABLE handoff_requests ADD CONSTRAINT handoff_call FOREIGN KEY (call_session_id) REFERENCES call_sessions (id) ON DELETE RESTRICT;

ALTER TABLE handoff_requests ADD CONSTRAINT handoff_operator FOREIGN KEY (assigned_operator_id) REFERENCES users (id) ON DELETE RESTRICT;

ALTER TABLE quote_options ADD CONSTRAINT option_quote FOREIGN KEY (quote_id) REFERENCES quotes (id) ON DELETE RESTRICT;

ALTER TABLE quote_options ADD CONSTRAINT option_service FOREIGN KEY (service_type_id) REFERENCES service_types (id) ON DELETE RESTRICT;

ALTER TABLE quote_options ADD CONSTRAINT option_policy FOREIGN KEY (pricing_policy_id) REFERENCES pricing_policies (id) ON DELETE RESTRICT;

ALTER TABLE idempotency_records ADD CONSTRAINT idempotency_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE RESTRICT;

ALTER TABLE bookings ADD CONSTRAINT booking_idempotency FOREIGN KEY (idempotency_record_id) REFERENCES idempotency_records (id) ON DELETE RESTRICT;

ALTER TABLE agent_tool_calls ADD CONSTRAINT tool_call FOREIGN KEY (call_session_id) REFERENCES call_sessions (id) ON DELETE RESTRICT;

ALTER TABLE agent_tool_calls ADD CONSTRAINT tool_idempotency FOREIGN KEY (idempotency_record_id) REFERENCES idempotency_records (id) ON DELETE RESTRICT;

ALTER TABLE call_sessions ADD CHECK (context_revision >= 0 AND audio_epoch >= 0);

ALTER TABLE conversation_messages ADD CHECK (audio_epoch >= 0);

ALTER TABLE call_events ADD CHECK (seq >= 1 AND context_revision >= 0 AND audio_epoch >= 0);

ALTER TABLE quotes ADD CHECK (context_revision >= 0 AND distance_m >= 0 AND duration_s >= 0);

ALTER TABLE quote_options ADD CHECK (rank BETWEEN 1 AND 3 AND fare_vnd >= 0 AND eta_s >= 0);

ALTER TABLE confirmation_requests ADD CHECK (context_revision >= 0 AND amount_vnd >= 0);

ALTER TABLE bookings ADD CHECK (fare_vnd >= 0);

ALTER TABLE agent_tool_calls ADD CHECK (attempt_no >= 1 AND context_revision >= 0 AND audio_epoch >= 0);

CREATE UNIQUE INDEX active_booking_per_call ON bookings (call_session_id) WHERE status IN ('PENDING_DISPATCH', 'CONFIRMED');

CREATE UNIQUE INDEX active_handoff_per_call ON handoff_requests (call_session_id) WHERE status IN ('WAITING', 'CLAIMED');

ALTER TABLE call_events ADD CONSTRAINT event_message_same_call FOREIGN KEY (message_id, call_session_id) REFERENCES conversation_messages (id, call_session_id) ON DELETE RESTRICT;

ALTER TABLE quotes ADD CONSTRAINT quote_call_owner FOREIGN KEY (call_session_id, customer_id) REFERENCES call_sessions (id, customer_id) ON DELETE RESTRICT;

ALTER TABLE confirmation_requests ADD CONSTRAINT confirmation_quote_owner FOREIGN KEY (quote_id, call_session_id, customer_id) REFERENCES quotes (id, call_session_id, customer_id) ON DELETE RESTRICT;

ALTER TABLE confirmation_requests ADD CONSTRAINT confirmation_option_quote FOREIGN KEY (selected_option_id, quote_id) REFERENCES quote_options (id, quote_id) ON DELETE RESTRICT;

ALTER TABLE confirmation_requests ADD CONSTRAINT confirmation_presentation FOREIGN KEY (presented_event_id, call_session_id) REFERENCES call_events (id, call_session_id) ON DELETE RESTRICT;

ALTER TABLE confirmation_requests ADD CONSTRAINT confirmation_evidence FOREIGN KEY (confirmed_event_id, call_session_id) REFERENCES call_events (id, call_session_id) ON DELETE RESTRICT;

ALTER TABLE bookings ADD CONSTRAINT booking_quote_owner FOREIGN KEY (quote_id, call_session_id, customer_id) REFERENCES quotes (id, call_session_id, customer_id) ON DELETE RESTRICT;

ALTER TABLE bookings ADD CONSTRAINT booking_option_quote FOREIGN KEY (selected_option_id, quote_id) REFERENCES quote_options (id, quote_id) ON DELETE RESTRICT;

ALTER TABLE bookings ADD CONSTRAINT booking_confirmation_selection FOREIGN KEY (confirmation_request_id, quote_id, selected_option_id) REFERENCES confirmation_requests (id, quote_id, selected_option_id) ON DELETE RESTRICT;
