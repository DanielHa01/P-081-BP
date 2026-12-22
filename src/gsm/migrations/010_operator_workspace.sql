CREATE TABLE operator_handoff_notes (
    handoff_id uuid NOT NULL REFERENCES handoff_requests(id) ON DELETE RESTRICT,
    note_id uuid NOT NULL,
    author_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    body text NOT NULL CHECK (length(body) BETWEEN 1 AND 500 AND btrim(body) <> ''),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handoff_id, note_id)
);

CREATE INDEX operator_handoff_notes_page ON operator_handoff_notes (handoff_id, created_at DESC, note_id DESC);
CREATE INDEX handoff_operator_claimed_page ON handoff_requests (assigned_operator_id, claimed_at DESC, id DESC)
    WHERE status = 'CLAIMED';
CREATE INDEX handoff_operator_resolved_page ON handoff_requests (assigned_operator_id, resolved_at DESC, id DESC)
    WHERE status = 'RESOLVED';
