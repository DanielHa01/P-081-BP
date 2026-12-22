"""Single-use voice stream tickets for a configured in-process transport."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from secrets import token_urlsafe
from threading import Lock
from uuid import UUID

from src.config import get_settings
from src.gsm.auth import GsmError, now, unauthorized, unavailable
from src.gsm.livekit_sessions import pin_ws, require_ws
from src.gsm.state import event_seq, get_call, row
from src.gsm.voice_capabilities import voice_endpoint_origin, voice_runtime_mode


@dataclass(frozen=True)
class Ticket:
    """Authorization recorded at issuance, rechecked on consumption."""

    actor_id: UUID
    call_id: UUID
    role: str
    epoch: int
    expiry: datetime
    invitation_id: UUID | None = None


_tickets: dict[str, Ticket] = {}
_lock = Lock()


def accepted_invitation(db, call, actor):
    """Get the accepted invitation for the active, claimed pair."""
    handoff = row(
        db,
        """SELECT h.voice_invitation, h.assigned_operator_id
           FROM handoff_requests h JOIN users u ON u.id=h.assigned_operator_id
           WHERE h.call_session_id=%s AND h.status='CLAIMED'
             AND u.role='OPERATOR' AND u.status='ACTIVE'""",
        call["id"],
    )
    invitation = handoff["voice_invitation"] if handoff else None
    if (
        call["status"] != "HUMAN_ACTIVE"
        or not invitation
        or invitation.get("status") != "ACCEPTED"
        or (actor["role"] == "OPERATOR" and actor["id"] != handoff["assigned_operator_id"])
        or (actor["role"] == "CUSTOMER" and actor["id"] != call["customer_id"])
    ):
        raise GsmError(409, "CALL_NOT_ACTIVE", "Audio is unavailable for this call.")
    return UUID(invitation["invitation_id"]), handoff["assigned_operator_id"]


def _stream_invitation(db, call, actor):
    if call["status"] == "HUMAN_ACTIVE":
        return accepted_invitation(db, call, actor)[0]
    if call["status"] == "ENDED" or actor["role"] != "CUSTOMER":
        raise GsmError(409, "CALL_NOT_ACTIVE", "Audio is unavailable for this call.")
    return None


def issue_ticket(db, actor, call_id):
    """Issue a bounded, single-use ticket if a transport is configured."""
    call = get_call(db, actor, call_id, lock=True)
    settings = get_settings()
    runtime = voice_runtime_mode(settings)
    if runtime == "OFF" or (runtime == "HUMAN_ONLY" and call["status"] != "HUMAN_ACTIVE"):
        raise unavailable()
    invitation_id = _stream_invitation(db, call, actor)
    require_ws(db, call, human_relay=invitation_id is not None)
    url = settings.gsm_voice_ws_url
    if not voice_endpoint_origin(settings):
        raise unavailable()
    if invitation_id is None:
        pin_ws(db, call, actor)
    issued = now()
    ticket = Ticket(actor["id"], call["id"], actor["role"], call["audio_epoch"], issued + timedelta(seconds=30), invitation_id)
    token = token_urlsafe(32)
    with _lock:
        for key in [key for key, value in _tickets.items() if value.expiry <= issued]:
            del _tickets[key]
        if len(_tickets) >= 4096:
            raise unavailable()
        _tickets[token] = ticket
    return {
        "ticket": token,
        "expires_at": ticket.expiry,
        "websocket_url": url,
        "call_session_id": call["id"],
        "participant_role": actor["role"],
        "resume_after_seq": event_seq(db, call["id"]),
    }


def consume_ticket(db, token: str, call_id: UUID, origin: str) -> Ticket:
    """Consume the first-frame ticket and verify current participant scope."""
    allowed = {value.strip() for value in get_settings().cors_origins.split(",") if value.strip()}
    if origin not in allowed:
        raise unauthorized()
    with _lock:
        ticket = _tickets.pop(token, None)
    if not ticket or ticket.expiry <= now() or ticket.call_id != call_id:
        raise unauthorized()
    actor = row(db, "SELECT * FROM users WHERE id=%s AND status='ACTIVE'", ticket.actor_id)
    if not actor or ticket.role != actor["role"]:
        raise unauthorized()
    call = get_call(db, actor, call_id, lock=True)
    if call["audio_epoch"] != ticket.epoch or _stream_invitation(db, call, actor) != ticket.invitation_id:
        raise unauthorized()
    require_ws(db, call, human_relay=ticket.invitation_id is not None)
    return ticket
