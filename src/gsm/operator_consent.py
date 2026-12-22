"""Redacted event and private audit record for consent heard by the operator."""

from psycopg.types.json import Jsonb

from src.gsm.state import append_event, digest, row


def route_snapshot(call):
    """Return the exact route and rider choice used for a verbal attestation."""
    state = call["state_snapshot"]
    route = state["route"]
    return {"booking_for": state["booking_for"], "pickup": route["pickup"], "dropoff": route["dropoff"]}


def current_route_revision(db, call, handoff):
    """Find consent for this exact confirmed route on this assigned handoff."""
    revision = call["context_revision"]
    route = call["state_snapshot"]["route"]
    if not route["confirmed"] or route["confirmed_context_revision"] != revision:
        return None
    attestation = row(
        db,
        """SELECT summary_hash FROM operator_verbal_consents
           WHERE handoff_id=%s AND context_revision=%s AND purpose='ROUTE'""",
        handoff["id"], revision,
    )
    return revision if attestation and attestation["summary_hash"] == digest(route_snapshot(call)) else None


def record(db, call, handoff, *, route=None, confirmation=None):
    """Record an attestation with the active call and assigned handoff locked."""
    purpose = "ROUTE" if confirmation is None else "BOOKING"
    summary_hash = digest(route) if confirmation is None else confirmation["summary_hash"]
    event = append_event(
        db,
        call,
        "internal.operator.verbal_consent",
        {"purpose": purpose, "channel": "OPERATOR_VERBAL", "summary_hash": summary_hash, "decision": "CONFIRM"},
    )
    db.execute(
        """INSERT INTO operator_verbal_consents
           (event_id,handoff_id,operator_id,customer_id,call_session_id,context_revision,
            purpose,summary_hash,route_snapshot,confirmation_request_id,attested_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            event["id"], handoff["id"], handoff["assigned_operator_id"], call["customer_id"],
            call["id"], call["context_revision"], purpose, summary_hash,
            Jsonb(route) if route else None,
            confirmation["id"] if confirmation else None, event["created_at"],
        ),
    )
    return event["id"]
