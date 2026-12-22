"""GSM call lifecycle, event projection and operator handoffs."""

from datetime import timedelta
from hashlib import sha256
from unicodedata import normalize
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm import operator_consent
from src.gsm.auth import GsmError, missing, now
from src.gsm.livekit_sessions import revoke
from src.gsm.state import (
    append_event,
    check_revision,
    emit_call_state,
    get_call,
    initial_snapshot,
    public_call,
    require_role,
    row,
    save_call,
)


def create_call(db, actor, body):
    require_role(actor, "CUSTOMER")
    mock = body["voice_mode"] == "MOCK"
    config = get_settings()
    if mock and (not config.gsm_enable_mock or config.app_env == "production"):
        raise GsmError(403, "MOCK_DISABLED", "Mock calls are disabled.")
    call = row(
        db,
        """INSERT INTO call_sessions (id,customer_id,voice_mode,state_snapshot)
               VALUES (%s,%s,%s,%s) RETURNING *""",
        uuid4(),
        actor["id"],
        body["voice_mode"],
        Jsonb(initial_snapshot(mock)),
    )
    return public_call(db, call)


def end_call(db, actor, call_id, *, draft_only=False):
    call = get_call(db, actor, call_id, lock=True)
    if draft_only:
        require_role(actor, "CUSTOMER")
        if call["status"] not in {"ACTIVE", "ENDED"}:
            raise GsmError(409, "CALL_NOT_ACTIVE", "This draft is no longer controlled by the customer.", "RESYNC")
        if row(db, "SELECT id FROM bookings WHERE call_session_id=%s AND status IN ('CONFIRMED','PENDING_DISPATCH')", call_id):
            raise GsmError(409, "BOOKING_ALREADY_CREATED", "Check the current booking before stopping.", "RESYNC")
    finish_call(db, call)
    return public_call(db, call)


def finish_call(db, call):
    if call["status"] == "ENDED":
        return
    revoke(db, call)
    db.execute(
        """UPDATE handoff_requests SET status='CANCELLED',resolved_at=now(),shared_location=NULL,voice_invitation=NULL
           WHERE call_session_id=%s AND status IN ('WAITING','CLAIMED')""",
        (call["id"],),
    )
    call.update(status="ENDED", ended_at=now(), audio_epoch=call["audio_epoch"] + 1)
    call["state_snapshot"]["audio_state"] = "IDLE"
    call["state_snapshot"]["internal"].pop("operator_shared_pickup", None)
    save_call(db, call)
    emit_call_state(db, call)


def list_events(db, actor, call_id, after_seq, limit):
    get_call(db, actor, call_id)
    rows = db.execute(
        """SELECT id AS event_id,call_session_id,seq,event_type,context_revision,
           audio_epoch,created_at AS occurred_at,payload_redacted AS payload
           FROM call_events WHERE call_session_id=%s AND seq>%s
           AND event_type NOT LIKE 'internal.%%' ORDER BY seq LIMIT %s""",
        (call_id, after_seq, limit + 1),
    ).fetchall()
    events = rows[:limit]
    return {
        "events": events,
        "next_after_seq": events[-1]["seq"] if events else after_seq,
        "has_more": len(rows) > limit,
        "resync_required": False,
    }


def _public_handoff(handoff, *, queued=False):
    data = {
        "handoff_request_id": handoff["id"],
        "call_session_id": handoff["call_session_id"],
        "status": handoff["status"],
        "reason_code": handoff["reason_code"],
        "operator_id": handoff["assigned_operator_id"],
        "created_at": handoff["requested_at"],
        "claimed_at": handoff["claimed_at"],
        "resolved_at": handoff["resolved_at"],
        "context": (
            {
                key: (None if key in {"quote_id", "booking_id"} else value)
                for key, value in handoff["context_summary"].items()
                if key not in {"route", "selected_option_id", "confirmation_request_id"}
            }
            if queued
            else handoff["context_summary"]
        ),
    }
    return data


def _handoff_context(db, call, seq):
    state = call["state_snapshot"]
    confirmation = row(
        db, "SELECT selected_option_id FROM confirmation_requests WHERE id=%s", state["current_confirmation_request_id"]
    )
    return {
        "summary_redacted": "Customer requested assistance.",
        "last_event_seq": seq,
        "context_revision": call["context_revision"],
        "quote_id": state["current_quote_id"],
        "booking_id": state["current_booking_id"],
        "missing_slots": [slot.upper() for slot in ("pickup", "dropoff") if not state["route"][slot]],
        "booking_for": state.get("booking_for", "SELF"),
        "intent": state["intent"],
        "route": state["route"],
        "confirmation_request_id": state["current_confirmation_request_id"],
        "selected_option_id": str(confirmation["selected_option_id"]) if confirmation else None,
    }


def _transition(db, call, handoff, status):
    revoke(db, call)
    state = call["state_snapshot"]
    state["internal"].pop("operator_shared_pickup", None)
    if status == "HUMAN_ACTIVE" or (call["status"] == "HUMAN_ACTIVE" and status == "ACTIVE"):
        # Require a fresh screen presentation when self-service resumes, including for legacy claims.
        db.execute(
            "UPDATE confirmation_requests SET presented_event_id=NULL WHERE call_session_id=%s AND status='PENDING'",
            (call["id"],),
        )
    call.update(status=status, audio_epoch=call["audio_epoch"] + 1)
    state["audio_state"] = "IDLE"
    if status in {"WAITING_HUMAN", "HUMAN_ACTIVE"}:
        state["workflow_state"] = "HANDOFF"
    elif status == "ACTIVE":
        state["workflow_state"] = _resumed_workflow(db, state)
    save_call(db, call)
    append_event(db, call, "server.handoff.updated", _public_event(handoff))
    emit_call_state(db, call)


def _public_event(handoff):
    operator_id = handoff["assigned_operator_id"]
    return {
        "handoff_id": str(handoff["id"]),
        "status": handoff["status"],
        "operator_id": str(operator_id) if operator_id else None,
    }


def _resumed_workflow(db, state):
    if state["current_booking_id"]:
        booking = row(db, "SELECT status FROM bookings WHERE id=%s", state["current_booking_id"])
        if booking and booking["status"] in {"PENDING_DISPATCH", "CONFIRMED"}:
            return "BOOKING_PENDING" if booking["status"] == "PENDING_DISPATCH" else "BOOKING_CONFIRMED"
    if state["current_confirmation_request_id"] and row(
        db,
        "SELECT id FROM confirmation_requests WHERE id=%s AND status='PENDING' AND expires_at>now()",
        state["current_confirmation_request_id"],
    ):
        return "AWAITING_CONFIRMATION"
    if state["current_quote_id"] and row(
        db,
        "SELECT id FROM quotes WHERE id=%s AND status='READY' AND expires_at>now()",
        state["current_quote_id"],
    ):
        return "PRESENTING_OPTIONS"
    return "COLLECTING_ROUTE"


def create_handoff(db, actor, call_id, body):
    require_role(actor, "CUSTOMER")
    call = get_call(db, actor, call_id, lock=True)
    check_revision(call, body)
    if call["status"] != "ACTIVE":
        raise GsmError(409, "CALL_NOT_ACTIVE", "Call already has support or has ended.")
    summary = _handoff_context(db, call, public_call(db, call)["last_event_seq"])
    handoff = row(
        db,
        """INSERT INTO handoff_requests (id,call_session_id,reason_code,context_summary)
               VALUES (%s,%s,%s,%s) RETURNING *""",
        uuid4(),
        call_id,
        body["reason_code"],
        Jsonb(summary),
    )
    _transition(db, call, handoff, "WAITING_HUMAN")
    return _public_handoff(handoff)


def get_handoff(db, actor, handoff_id):
    handoff = row(db, "SELECT * FROM handoff_requests WHERE id=%s", handoff_id)
    if not handoff:
        raise missing()
    call = get_call(db, actor, handoff["call_session_id"])
    if actor["role"] == "OPERATOR" and handoff["assigned_operator_id"] != actor["id"]:
        raise missing()
    if handoff["status"] in {"WAITING", "CLAIMED"}:
        handoff["context_summary"] = _handoff_context(db, call, public_call(db, call)["last_event_seq"])
    data = _public_handoff(handoff)
    if handoff["status"] in {"WAITING", "CLAIMED"} and call["status"] in {"WAITING_HUMAN", "HUMAN_ACTIVE"}:
        data["shared_location"] = handoff["shared_location"]
    if handoff["status"] == "CLAIMED" and call["status"] == "HUMAN_ACTIVE":
        data["voice_invitation"] = handoff["voice_invitation"]
        data["context"]["operator_route_consent_revision"] = operator_consent.current_route_revision(db, call, handoff)
    if actor["role"] == "CUSTOMER" and handoff["status"] == "WAITING":
        queue = row(
            db,
            """SELECT count(*) + 1 AS position FROM handoff_requests
               WHERE status='WAITING' AND (requested_at, id) < (%s, %s)""",
            handoff["requested_at"], handoff["id"],
        )
        data["queue_position"] = queue["position"]
        history = row(
            db,
            """SELECT count(*) AS sample_count,
                      percentile_cont(0.5) WITHIN GROUP
                        (ORDER BY extract(epoch FROM claimed_at - requested_at)) AS median_seconds
               FROM handoff_requests
               WHERE reason_code=%s AND requested_at >= now() - interval '30 days'
                     AND claimed_at >= requested_at""",
            handoff["reason_code"],
        )
        if history["sample_count"] >= 5:
            data["estimated_wait_seconds"] = max(0, round(history["median_seconds"]))
    return data


def share_handoff_location(db, actor, handoff_id, body):
    """Store the latest customer-initiated fix for this active support ticket only."""
    require_role(actor, "CUSTOMER")
    call, handoff = _lock_handoff(db, handoff_id)
    get_call(db, actor, call["id"])
    if handoff["status"] not in {"WAITING", "CLAIMED"} or call["status"] not in {"WAITING_HUMAN", "HUMAN_ACTIVE"}:
        raise GsmError(409, "CALL_NOT_ACTIVE", "Location sharing requires an active support request.")
    current = handoff["shared_location"]
    if current and current["share_id"] == body["share_id"]:
        return current
    timestamp = now()
    measured_ms = body["measured_at_ms"]
    if not (timestamp - timedelta(minutes=2)).timestamp() * 1000 <= measured_ms <= (timestamp + timedelta(seconds=10)).timestamp() * 1000:
        raise GsmError(422, "INVALID_LOCATION", "Location fix is outside the allowed time window.")
    if current and current["measured_at_ms"] >= measured_ms:
        raise GsmError(409, "STALE_CONTEXT", "A newer location has already been shared.")
    location = {**body, "shared_at": timestamp.isoformat()}
    db.execute("UPDATE handoff_requests SET shared_location=%s WHERE id=%s", (Jsonb(location), handoff_id))
    return location


def _lock_handoff(db, handoff_id):
    call = row(
        db,
        """SELECT c.* FROM call_sessions c JOIN handoff_requests h ON h.call_session_id=c.id
                      WHERE h.id=%s FOR UPDATE OF c""",
        handoff_id,
    )
    if not call:
        raise missing()
    return call, row(db, "SELECT * FROM handoff_requests WHERE id=%s FOR UPDATE", handoff_id)


def lock_voice_handoff(db, actor, handoff_id):
    call, handoff = _lock_handoff(db, handoff_id)
    get_call(db, actor, call["id"])
    if actor["role"] == "OPERATOR" and handoff["assigned_operator_id"] != actor["id"]:
        raise missing()
    if handoff["status"] != "CLAIMED" or call["status"] != "HUMAN_ACTIVE":
        raise GsmError(409, "CALL_NOT_ACTIVE", "Voice invitation requires an active claimed handoff.")
    return call, handoff


def lock_operator_handoff(db, actor, handoff_id):
    """Authorize and lock the exact handoff before using or replaying an operator command."""
    require_role(actor, "OPERATOR")
    call, handoff = _lock_handoff(db, handoff_id)
    if handoff["assigned_operator_id"] != actor["id"]:
        raise missing()
    if handoff["status"] != "CLAIMED" or call["status"] != "HUMAN_ACTIVE":
        raise GsmError(409, "CALL_NOT_ACTIVE", "This action requires an active claimed handoff.")
    call["state_snapshot"].setdefault("booking_for", "SELF")
    return call, handoff


def assigned_pickup_handoff(db, actor, call):
    """Read the assigned handoff with the call row already locked."""
    require_role(actor, "OPERATOR")
    if call["status"] != "HUMAN_ACTIVE":
        raise GsmError(409, "CALL_NOT_ACTIVE", "An active claimed handoff is required.")
    handoff = row(
        db,
        """SELECT id,shared_location FROM handoff_requests
           WHERE call_session_id=%s AND status='CLAIMED' AND assigned_operator_id=%s FOR UPDATE""",
        call["id"], actor["id"],
    )
    if not handoff:
        raise missing()
    return handoff


def update_voice_invitation(db, call, handoff, answer=None):
    current = handoff["voice_invitation"]
    if answer is None:
        if current and current["status"] != "DECLINED":
            return current
        invitation = {"invitation_id": str(uuid4()), "status": "PENDING"}
    else:
        if not current or current["invitation_id"] != answer["invitation_id"]:
            raise GsmError(409, "STALE_CONTEXT", "This voice invitation is no longer current.")
        if current["status"] == answer["status"]:
            return current
        if current["status"] != "PENDING":
            raise GsmError(409, "STALE_CONTEXT", "This voice invitation has already been answered.")
        invitation = {**current, "status": answer["status"]}
    db.execute(
        "UPDATE handoff_requests SET voice_invitation=%s WHERE id=%s",
        (Jsonb(invitation), handoff["id"]),
    )
    emit_call_state(db, call)
    return invitation


def claim_handoff(db, actor, handoff_id):
    require_role(actor, "OPERATOR")
    call, handoff = _lock_handoff(db, handoff_id)
    if handoff["status"] != "WAITING":
        raise GsmError(
            409,
            "HANDOFF_ALREADY_CLAIMED" if handoff["status"] == "CLAIMED" else "HANDOFF_NOT_WAITING",
            "Handoff is no longer waiting.",
        )
    handoff = row(
        db,
        """UPDATE handoff_requests SET status='CLAIMED',assigned_operator_id=%s,
                          claimed_at=now() WHERE id=%s RETURNING *""",
        actor["id"],
        handoff_id,
    )
    _transition(db, call, handoff, "HUMAN_ACTIVE")
    return _public_handoff(handoff)


def withdraw_handoff(db, actor, handoff_id, body):
    require_role(actor, "CUSTOMER")
    call, handoff = _lock_handoff(db, handoff_id)
    if call["customer_id"] != actor["id"]:
        raise missing()
    check_revision(call, body)
    if handoff["status"] != "WAITING":
        raise GsmError(409, "HANDOFF_NOT_WAITING", "Handoff is no longer waiting.")
    handoff = row(
        db,
        """UPDATE handoff_requests SET status='CANCELLED',resolved_at=now(),shared_location=NULL,voice_invitation=NULL
                          WHERE id=%s RETURNING *""",
        handoff_id,
    )
    _transition(db, call, handoff, "ACTIVE")
    return _public_handoff(handoff)


def resolve_handoff(db, actor, handoff_id, body):
    require_role(actor, "OPERATOR")
    call, handoff = _lock_handoff(db, handoff_id)
    if handoff["assigned_operator_id"] != actor["id"] or handoff["status"] != "CLAIMED":
        raise missing()
    handoff = row(
        db,
        """UPDATE handoff_requests SET status='RESOLVED',resolved_at=now(),shared_location=NULL,voice_invitation=NULL
                          WHERE id=%s RETURNING *""",
        handoff_id,
    )
    if body["outcome"] == "END_CALL":
        finish_call(db, call)
        append_event(db, call, "server.handoff.updated", _public_event(handoff))
    else:
        _transition(db, call, handoff, "ACTIVE")
    return _public_handoff(handoff)


def _queue_query(value):
    text = " ".join((value or "").strip().lstrip("#").casefold().split()).replace("đ", "d")
    return "".join(char for char in normalize("NFD", text) if not "\u0300" <= char <= "\u036f")


def list_queue(db, actor, cursor, limit, query=None):
    require_role(actor, "OPERATOR")
    query = _queue_query(query)
    signature = sha256(query.encode()).hexdigest()
    anchor = None
    if cursor:
        try:
            scope, identifier = cursor.split(".", 1) if "." in cursor else ("", cursor)
            if scope != (signature if query else ""):
                raise ValueError
            anchor = UUID(identifier)
        except ValueError:
            raise GsmError(422, "VALIDATION_ERROR", "Cursor does not match the queue search.") from None
    labels = {
        "CUSTOMER_REQUEST": "Khách yêu cầu gặp nhân viên",
        "ASR_UNCLEAR": "Chưa nghe rõ khách nói",
        "ADDRESS_UNRESOLVED": "Chưa rõ địa chỉ",
        "TOOL_FAILURE": "Hệ thống gặp lỗi",
        "COMPLEX_REQUEST": "Yêu cầu phức tạp",
    }
    reasons = [code for code, label in labels.items() if query in code.lower() or query in _queue_query(label)]
    entries = db.execute(
        """SELECT * FROM handoff_requests WHERE status='WAITING'
           AND (%s = '' OR strpos(id::text, %s) > 0 OR reason_code = ANY(%s))
           AND (%s::uuid IS NULL OR (requested_at,id) >
                (SELECT requested_at,id FROM handoff_requests WHERE id=%s))
           ORDER BY requested_at,id LIMIT %s""",
        (query, query, reasons, anchor, anchor, limit + 1),
    ).fetchall()
    next_id = str(entries[limit - 1]["id"]) if len(entries) > limit else None
    return {
        "items": [_public_handoff(entry, queued=True) for entry in entries[:limit]],
        "next_cursor": f"{signature}.{next_id}" if next_id and query else next_id,
    }
