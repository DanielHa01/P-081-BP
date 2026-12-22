-- Forward upgrade for databases that already applied the 019 ownership snapshot.
-- Do not rely on editing an applied migration: GSM records migration stems.
CREATE TABLE IF NOT EXISTS voice_session_ids (
    id uuid PRIMARY KEY,
    call_id uuid NOT NULL REFERENCES call_sessions(id)
);
INSERT INTO voice_session_ids(id,call_id)
SELECT owner_id,call_id FROM call_voice_owners ON CONFLICT(id) DO NOTHING;

ALTER TABLE call_voice_owners
    ADD COLUMN IF NOT EXISTS dispatch_started_at timestamptz,
    ADD COLUMN IF NOT EXISTS interrupt_requested boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS interrupt_applied boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS last_sweep_at timestamptz;
UPDATE call_voice_owners SET dispatch_started_at=now()-interval '11 seconds'
WHERE dispatch_state='SENDING' AND dispatch_started_at IS NULL;

ALTER TABLE voice_room_cleanup
    ADD COLUMN IF NOT EXISTS claim_id uuid,
    ADD COLUMN IF NOT EXISTS claim_until timestamptz,
    ADD COLUMN IF NOT EXISTS uncertain boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS automation_attempts integer NOT NULL DEFAULT 0 CHECK(automation_attempts>=0),
    ADD COLUMN IF NOT EXISTS manual_rechecks integer NOT NULL DEFAULT 0 CHECK(manual_rechecks>=0),
    ADD COLUMN IF NOT EXISTS quarantined_at timestamptz,
    ADD COLUMN IF NOT EXISTS last_checked_at timestamptz,
    ADD COLUMN IF NOT EXISTS last_outcome text CHECK(last_outcome IN ('REMOVED','FAILED','RESCHEDULED'));
UPDATE voice_room_cleanup q SET uncertain=true FROM call_voice_owners v
WHERE q.room_name=v.room_name AND v.dispatch_state IN ('SENDING','UNKNOWN');
UPDATE voice_room_cleanup SET automation_attempts=LEAST(attempts,8)
WHERE automation_attempts=0 AND attempts>0;
UPDATE voice_room_cleanup SET quarantined_at=now()
WHERE automation_attempts>=8 AND quarantined_at IS NULL;
CREATE INDEX IF NOT EXISTS voice_cleanup_eligible ON voice_room_cleanup(not_before,room_name)
WHERE quarantined_at IS NULL;
