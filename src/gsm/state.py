"""Shared transaction and call state primitives."""

from hashlib import sha256
from json import dumps
from uuid import uuid4

from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm.address_labels import distinguish_candidate_labels
from src.gsm.auth import GsmError, forbidden, missing
from src.gsm.contract import snapshot_validator


def canonical(value):
    return dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def row(db, query, *params):
    return db.execute(query, params).fetchone()


def require_role(actor, role):
    if actor["role"] != role:
        raise forbidden()


def get_call(db, actor, call_id, lock=False):
    """Enforce customer ownership or an active operator claim."""
    query = "SELECT * FROM call_sessions WHERE id=%s"
    call = row(db, query + (" FOR UPDATE" if lock else ""), call_id)
    if not call:
        raise missing()
    if actor["role"] == "CUSTOMER" and call["customer_id"] == actor["id"]:
        call["state_snapshot"].setdefault("booking_for", "SELF")
        return call
    if actor["role"] == "OPERATOR" and row(
        db,
        """SELECT id FROM handoff_requests WHERE call_session_id=%s
               AND status='CLAIMED' AND assigned_operator_id=%s""",
        call_id,
        actor["id"],
    ):
        call["state_snapshot"].setdefault("booking_for", "SELF")
        return call
    raise missing()


def check_revision(call, body):
    if call["context_revision"] != body["expected_context_revision"]:
        raise GsmError(409, "STALE_CONTEXT", "Call context changed.")


def require_mutable(call, actor):
    """Allow booking writes for the actor who controls the current call."""
    allowed = "ACTIVE" if actor["role"] == "CUSTOMER" else "HUMAN_ACTIVE"
    if call["status"] != allowed:
        raise GsmError(409, "CALL_NOT_ACTIVE", "Call cannot be modified in this state.")


def event_seq(db, call_id):
    return row(db, "SELECT COALESCE(max(seq),0) AS seq FROM call_events WHERE call_session_id=%s", call_id)["seq"]


def append_event(db, call, event_type, payload, message_id=None):
    """Append only with the call row locked in the current transaction."""
    return row(
        db,
        """INSERT INTO call_events (id,call_session_id,seq,event_type,context_revision,
                audio_epoch,payload_redacted,message_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        uuid4(),
        call["id"],
        event_seq(db, call["id"]) + 1,
        event_type,
        call["context_revision"],
        call["audio_epoch"],
        Jsonb(payload),
        message_id,
    )


def manual_input_policy(call):
    """Return the current policy without persisting a pilot fallback grant."""
    return "DEMO" if call["voice_mode"] == "MOCK" else get_settings().gsm_manual_input_policy


def manual_input_allowed(call):
    return call["status"] in {"ACTIVE", "HUMAN_ACTIVE"} and (
        manual_input_policy(call) == "NONVOICE_PILOT" or call["state_snapshot"]["fallback"]["manual_input_allowed"]
    )


def public_call(db, call):
    snapshot = {key: value for key, value in call["state_snapshot"].items() if key != "internal"}
    snapshot["candidate_sets"] = {
        slot: {**entry, "candidates": distinguish_candidate_labels(entry["candidates"])} if entry else None
        for slot, entry in snapshot["candidate_sets"].items()
    }
    snapshot["fallback"] = {
        **snapshot["fallback"],
        "manual_input_allowed": call["status"] == "ACTIVE" and manual_input_allowed(call),
        "manual_input_policy": manual_input_policy(call),
    }
    return {
        "call_session_id": call["id"],
        "status": call["status"],
        "voice_mode": call["voice_mode"],
        "context_revision": call["context_revision"],
        "audio_epoch": call["audio_epoch"],
        "state_snapshot": snapshot,
        "last_event_seq": event_seq(db, call["id"]),
        "created_at": call["started_at"],
        "ended_at": call["ended_at"],
    }


def save_call(db, call):
    snapshot_validator().validate(call["state_snapshot"])
    db.execute(
        """UPDATE call_sessions SET status=%s,context_revision=%s,audio_epoch=%s,
           state_snapshot=%s,ended_at=%s,updated_at=now() WHERE id=%s""",
        (
            call["status"],
            call["context_revision"],
            call["audio_epoch"],
            Jsonb(call["state_snapshot"]),
            call["ended_at"],
            call["id"],
        ),
    )


def initial_snapshot(mock):
    return {
        "schema_version": "1.0",
        "booking_for": "SELF",
        "intent": "UNKNOWN",
        "workflow_state": "IDLE",
        "audio_state": "IDLE",
        "route": {"pickup": None, "dropoff": None, "confirmed": False, "confirmed_context_revision": None},
        "candidate_sets": {"pickup": None, "dropoff": None},
        "fallback": {"manual_input_allowed": mock, "retry_count": 0},
        "current_quote_id": None,
        "current_confirmation_request_id": None,
        "current_booking_id": None,
        "internal": {"last_route_presentation_event_id": None},
    }


def emit_call_state(db, call):
    """Publish a redacted event that prompts REST snapshot refresh."""
    append_event(
        db,
        call,
        "server.state.updated",
        {
            "context_revision": call["context_revision"],
            "audio_epoch": call["audio_epoch"],
            "resource": "CALL",
        },
    )
