"""Operator-only assignments, aggregate and internal notes."""

from src.gsm.auth import GsmError, missing
from src.gsm.state import row


def list_assignments(db, actor, status, cursor, limit):
    time_column = "claimed_at" if status == "CLAIMED" else "resolved_at"
    entries = db.execute(
        f"""SELECT id AS handoff_request_id,reason_code,status,requested_at AS created_at,claimed_at,resolved_at
            FROM handoff_requests h
            WHERE assigned_operator_id=%s AND status=%s
            AND (%s::uuid IS NULL OR ({time_column},id) <
              (SELECT {time_column},id FROM handoff_requests WHERE id=%s AND assigned_operator_id=%s AND status=%s))
            ORDER BY {time_column} DESC,id DESC LIMIT %s""",
        (actor["id"], status, cursor, cursor, actor["id"], status, limit + 1),
    ).fetchall()
    return {
        "items": entries[:limit],
        "next_cursor": entries[limit - 1]["handoff_request_id"] if len(entries) > limit else None,
    }


def today(db, actor):
    return row(
        db,
        """WITH day AS (SELECT (now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS local_date)
           SELECT local_date, count(h.id) AS resolved_count
           FROM day LEFT JOIN handoff_requests h
             ON h.assigned_operator_id=%s AND h.status='RESOLVED'
            AND h.resolved_at >= local_date::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'
            AND h.resolved_at < (local_date + 1)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'
           GROUP BY local_date""",
        actor["id"],
    )


def _require_assignment(db, actor, handoff_id):
    ticket = row(
        db,
        """SELECT status FROM handoff_requests
           WHERE id=%s AND assigned_operator_id=%s FOR SHARE""",
        handoff_id,
        actor["id"],
    )
    if not ticket or ticket["status"] not in {"CLAIMED", "RESOLVED"}:
        raise missing()
    return ticket["status"]


def list_notes(db, actor, handoff_id, cursor, limit):
    _require_assignment(db, actor, handoff_id)
    notes = db.execute(
        """SELECT note_id,body,created_at FROM operator_handoff_notes
           WHERE handoff_id=%s AND author_id=%s
             AND (%s::uuid IS NULL OR (created_at,note_id) <
               (SELECT created_at,note_id FROM operator_handoff_notes WHERE handoff_id=%s AND note_id=%s AND author_id=%s))
           ORDER BY created_at DESC,note_id DESC LIMIT %s""",
        (handoff_id, actor["id"], cursor, handoff_id, cursor, actor["id"], limit + 1),
    ).fetchall()
    return {
        "items": notes[:limit],
        "next_cursor": notes[limit - 1]["note_id"] if len(notes) > limit else None,
    }


def save_note(db, actor, handoff_id, body):
    status = _require_assignment(db, actor, handoff_id)
    note_id = body["note_id"]
    message = body["body"].strip()
    if not message or "\0" in message:
        raise GsmError(422, "VALIDATION_ERROR", "Enter a note.", "CLARIFY")
    if status == "CLAIMED":
        db.execute(
            """INSERT INTO operator_handoff_notes (handoff_id,note_id,author_id,body)
               VALUES (%s,%s,%s,%s) ON CONFLICT (handoff_id,note_id) DO NOTHING""",
            (handoff_id, note_id, actor["id"], message),
        )
    saved = row(
        db,
        """SELECT note_id,body,created_at FROM operator_handoff_notes
           WHERE handoff_id=%s AND note_id=%s AND author_id=%s""",
        handoff_id,
        note_id,
        actor["id"],
    )
    if not saved:
        raise GsmError(409, "HANDOFF_NOT_ACTIVE", "The assignment is closed.", "RETRY")
    if saved["body"] != message:
        raise GsmError(409, "NOTE_ID_CONFLICT", "The note ID has already been used.", "CLARIFY")
    return saved
