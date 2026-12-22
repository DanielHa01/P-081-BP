-- Additive pilot candidate; never edit the already accepted 019/020 migrations.
ALTER TABLE call_voice_owners ADD COLUMN IF NOT EXISTS agent_name text;
ALTER TABLE voice_room_cleanup ADD COLUMN IF NOT EXISTS resolved_at timestamptz;
ALTER TABLE voice_session_ids ADD COLUMN IF NOT EXISTS cleanup_disposition text
    CHECK(cleanup_disposition IN ('QUARANTINED','RESOLVED'));

-- Do not reset a used budget or restart quarantined work on upgrade.
UPDATE voice_room_cleanup SET not_before=GREATEST(not_before,
    now()+make_interval(secs=>LEAST(60*power(2,LEAST(automation_attempts,8)-1),900)::integer))
WHERE automation_attempts>0 AND automation_attempts<8 AND quarantined_at IS NULL;

CREATE TABLE IF NOT EXISTS voice_cleanup_counters (
    name text PRIMARY KEY CHECK(name IN (
        'automatic_attempts_reserved','manual_attempts_reserved','cleanup_failed','absence_verified',
        'quarantine_entered','manual_resolved','late_reschedules_after_quarantine',
        'details_compacted_unresolved','details_compacted_resolved','manual_record_restored',
        'shutdown_deferred'
    )),
    value bigint NOT NULL DEFAULT 0 CHECK(value>=0)
);
