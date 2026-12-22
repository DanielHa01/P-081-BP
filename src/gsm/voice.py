"""Transport-neutral hooks for trusted voice adapters."""

from collections.abc import Callable
from contextvars import ContextVar
from uuid import UUID, uuid4

from src.gsm import bookings, quotes
from src.gsm.auth import GsmError
from src.gsm.bookings import proof_error
from src.gsm.livekit_sessions import (
    native_booking_enabled,
    require_native_graph_owner,
    require_rtc_consent,
    require_ws,
)
from src.gsm.state import append_event, check_revision, digest, emit_call_state, get_call, row, save_call

# Set only inside the authenticated RTC VoiceHost, never from a public request body.
rtc_consent_session: ContextVar[UUID | None] = ContextVar('rtc_consent_session', default=None)
native_route_session: ContextVar[UUID | None] = ContextVar('native_route_session', default=None)
native_booking_playback: ContextVar[dict | None] = ContextVar('native_booking_playback', default=None)


def _proof_owner(db, call, purpose=None):
    native = native_route_session.get()
    if native is not None:
        if purpose != "ROUTE" and (purpose != "BOOKING" or not native_booking_enabled()):
            raise proof_error()
        require_native_graph_owner(db, call, native)
        return {"rtc_session_id": str(native), **({"playback_source": "NATIVE_RTC"} if purpose == "BOOKING" else {})}
    session_id = rtc_consent_session.get()
    if session_id is None:
        require_ws(db, call)
        return {}
    require_rtc_consent(db, call, session_id)
    return {"rtc_session_id": str(session_id)}


def route_binding(pair):
    """Bind the presented, backend-issued route candidates to consent."""
    return {"purpose": "ROUTE", **pair, "summary_hash": digest(pair)}


def confirm_route(db, actor, body):
    """Apply a route decision with the same proof check for HTTP and the voice host."""
    def proof(connection, call):
        pair = {slot: body[slot] for slot in ("pickup_candidate_id", "dropoff_candidate_id")}
        return verify_voice_proof(connection, call, body, route_binding(pair))

    return quotes.confirm_route(db, actor, body["call_session_id"], body, proof=proof)


def confirm_native_route_intent(db, actor, body, turn_id):
    """Commit verified spoken route intent without creating a playback receipt."""
    def proof(connection, call):
        if native_route_session.get() is None:
            raise proof_error()
        _proof_owner(connection, call, "ROUTE")
        _active_epoch(call, body["expected_context_revision"], body["audio_epoch"])
        if call["state_snapshot"]["route"]["confirmed"] or not row(
            connection,
            """SELECT id FROM conversation_messages WHERE call_session_id=%s AND turn_id=%s
               AND audio_epoch=%s AND speaker='CUSTOMER' AND channel='VOICE' AND is_final""",
            call["id"], turn_id, call["audio_epoch"],
        ):
            raise proof_error()

    return quotes.confirm_route(db, actor, body["call_session_id"], body, proof=proof)


def create_booking(db, actor, body, receipt):
    """Apply a booking decision only against the exact summary presented."""
    if native_route_session.get() is not None and not native_booking_enabled():
        raise proof_error()
    def proof(connection, call, confirmation):
        binding = {
            "purpose": "BOOKING",
            "confirmation_request_id": str(confirmation["id"]),
            "summary_hash": confirmation["summary_hash"],
        }
        return verify_voice_proof(connection, call, body, binding)

    return bookings.create_booking(db, actor, body, receipt, voice_proof=proof)


def allow_manual_input(
    db, actor, call_id, expected_revision, *,
    expected_audio_epoch: int | None = None, can_grant: Callable[[], bool] | None = None,
) -> bool:
    """Grant text fallback after the trusted dialogue adapter reaches fallback."""
    call = get_call(db, actor, call_id, lock=True)
    if (session_id := native_route_session.get()) is not None:
        require_native_graph_owner(db, call, session_id)
    else:
        require_ws(db, call)
    check_revision(call, {"expected_context_revision": expected_revision})
    if call["status"] != "ACTIVE" or (expected_audio_epoch is not None and call["audio_epoch"] != expected_audio_epoch):
        raise GsmError(409, "CALL_NOT_ACTIVE", "Voice automation is paused.")
    # The adapter may be interrupted while it waits for the call row lock.
    if can_grant is not None and not can_grant():
        return False
    fallback = call["state_snapshot"]["fallback"]
    fallback.update(manual_input_allowed=True, retry_count=min(10, fallback["retry_count"] + 1))
    save_call(db, call)
    emit_call_state(db, call)
    return True


def record_audio_presentation(db, actor, call_id, revision, epoch, response_id, binding):
    """Record completed playback after the transport verifies its final frame."""
    call = get_call(db, actor, call_id, lock=True)
    owner = _proof_owner(db, call, binding.get("purpose"))
    _active_epoch(call, revision, epoch)
    playback = native_booking_playback.get() if owner.get('playback_source') == 'NATIVE_RTC' else None
    if owner.get('playback_source') == 'NATIVE_RTC' and not playback:
        raise proof_error()
    event = append_event(
        db,
        call,
        "internal.presentation.completed",
        {
            **binding,
            **owner,
            **(playback or {}),
            "channel": "AUDIO",
            "completed": True,
            "response_id": str(UUID(str(response_id))),
        },
    )
    return event["id"]


def record_final_confirmation(db, actor, call_id, revision, epoch, turn_id, decision, presentation_event_id, *, purpose=None):
    """Store a trusted final customer decision without persisting speech content."""
    call = get_call(db, actor, call_id, lock=True)
    owner = _proof_owner(db, call, purpose)
    _active_epoch(call, revision, epoch)
    if decision not in {"CONFIRM", "REJECT", "UNCLEAR"}:
        raise proof_error()
    message_id = uuid4()
    db.execute(
        """INSERT INTO conversation_messages (id,call_session_id,speaker,channel,turn_id,audio_epoch,text_redacted)
           VALUES (%s,%s,'CUSTOMER','VOICE',%s,%s,'[redacted]')""",
        (message_id, call_id, turn_id, epoch),
    )
    event = append_event(
        db,
        call,
        "internal.customer.final",
        {
            "decision": decision,
            "presentation_event_id": str(presentation_event_id),
            **owner,
        },
        message_id,
    )
    return event["id"]


def _active_epoch(call, revision, epoch):
    if call["status"] != "ACTIVE" or revision != call["context_revision"] or epoch != call["audio_epoch"]:
        raise proof_error()


def verify_voice_proof(db, call, body, binding):
    """Bind a trusted affirmative final to its preceding completed playback."""
    owner = _proof_owner(db, call, binding.get("purpose"))
    if str(call["id"]) != body["call_session_id"]:
        raise proof_error()
    _active_epoch(call, body["expected_context_revision"], body["audio_epoch"])
    query = """SELECT * FROM call_events WHERE id=%s AND call_session_id=%s
               AND context_revision=%s AND audio_epoch=%s AND event_type=%s"""
    scope = (call["id"], call["context_revision"], call["audio_epoch"])
    presented = row(db, query, body["presentation_event_id"], *scope, "internal.presentation.completed")
    final = row(db, query, body["customer_final_event_id"], *scope, "internal.customer.final")
    if not presented or not final or final["seq"] <= presented["seq"]:
        raise proof_error()
    payload = presented["payload_redacted"]
    if (
        payload.get("channel") != "AUDIO"
        or payload.get("completed") is not True
        or not payload.get("response_id")
        or any(payload.get(key) != value for key, value in binding.items())
        or payload.get("rtc_session_id") != owner.get("rtc_session_id")
        or payload.get("playback_source") != owner.get("playback_source")
        or (owner.get('playback_source') == 'NATIVE_RTC' and (
            not payload.get('playback_id') or type(payload.get('speech_generation')) is not int
            or payload['speech_generation'] <= 0 or not payload.get('frames')
        ))
    ):
        raise proof_error()
    if final["payload_redacted"] != {"decision": "CONFIRM", "presentation_event_id": str(presented["id"]), **owner}:
        raise proof_error()
    message = row(
        db,
        """SELECT id FROM conversation_messages WHERE id=%s AND call_session_id=%s
                         AND audio_epoch=%s AND speaker='CUSTOMER' AND channel='VOICE' AND is_final""",
        final["message_id"],
        call["id"],
        call["audio_epoch"],
    )
    if not message:
        raise proof_error()
    return presented["id"], final["id"]
