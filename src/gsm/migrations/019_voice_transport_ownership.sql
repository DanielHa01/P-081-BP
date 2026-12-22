-- Optional RTC experiment: call-row lock serializes all changes to these records.
CREATE TABLE voice_session_ids (
    id uuid PRIMARY KEY,
    call_id uuid NOT NULL REFERENCES call_sessions(id)
);
CREATE TABLE call_voice_owners (
    call_id uuid PRIMARY KEY REFERENCES call_sessions(id),
    actor_id uuid NOT NULL REFERENCES users(id),
    transport text NOT NULL CHECK (transport IN ('WS','LIVEKIT')),
    owner_id uuid NOT NULL UNIQUE,
    generation bigint NOT NULL CHECK (generation > 0),
    active boolean NOT NULL DEFAULT true,
    lease_expires_at timestamptz NOT NULL,
    worker_expires_at timestamptz NOT NULL,
    room_name text,
    dispatch_state text NOT NULL DEFAULT 'PENDING'
        CHECK (dispatch_state IN ('PENDING','SENDING','READY','UNKNOWN','CLOSED')),
    dispatch_id text,
    dispatch_started_at timestamptz,
    interrupt_requested boolean NOT NULL DEFAULT false,
    interrupt_applied boolean NOT NULL DEFAULT false,
    CHECK ((transport='LIVEKIT') = (room_name IS NOT NULL))
);
CREATE TABLE voice_room_cleanup (
    room_name text PRIMARY KEY,
    not_before timestamptz NOT NULL DEFAULT now(),
    attempts integer NOT NULL DEFAULT 0,
    claim_id uuid,
    claim_until timestamptz,
    uncertain boolean NOT NULL DEFAULT false
);
