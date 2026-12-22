"""Bind authenticated voice turns to the GSM transaction and evidence services."""

from functools import wraps
from uuid import UUID, uuid4, uuid5

import psycopg
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from src.gsm import bookings, idempotency, providers, quotes, voice
from src.gsm.address_labels import distinguish_candidate_labels
from src.gsm.auth import GsmError, missing, now, unauthorized
from src.gsm.db import connect
from src.gsm.livekit_sessions import native_booking_enabled, require_native_graph_owner
from src.gsm.state import check_revision, get_call, row
from src.observability import runtime, semantic
from src.services.voice_booking.gsm_turns import FinalTurn, Presentation, VoiceScope
from src.services.voice_booking.timing import span


def _report_transition(entity, action, to_state, inputs, args, kwargs, result, error):
    """Never raises: a telemetry failure must not change a booking operation's result or exception."""
    try:
        label = entity(args, kwargs) if callable(entity) else entity
        runtime.business_command(label, action, error)
        if not semantic.granted():
            return
        extra = inputs(args, kwargs) if inputs else None
        state = to_state(args, kwargs) if callable(to_state) else to_state
        semantic.emit("booking.transition", entity=label, action=action,
                      to_state=None if error else state, outcome="error" if error else "ok",
                      data={"inputs": extra, "result": result} if extra else result,
                      error_class=type(error).__name__ if error else None)
    except Exception:
        pass


def _observed(entity, action, to_state=None, inputs=None):
    """Report a committed (or failed) booking-state operation to QA telemetry; the call is unchanged."""
    def decorate(fn):
        @wraps(fn)
        def run(*args, **kwargs):
            result = error = None
            try:
                result = fn(*args, **kwargs)
                return result
            except BaseException as caught:
                error = caught
                raise
            finally:
                _report_transition(entity, action, to_state, inputs, args, kwargs, result, error)
        run.observed_spec = (entity, action, to_state, inputs)      # lets QA fixtures mirror the production reporting
        return run
    return decorate


def _actor(db, scope: VoiceScope):
    actor = row(db, "SELECT * FROM users WHERE id=%s AND status='ACTIVE' AND role='CUSTOMER'", scope.customer_id)
    if not actor:
        raise unauthorized()
    return actor


def _active(db, scope: VoiceScope, *, lock=False):
    actor = _actor(db, scope)
    call = get_call(db, actor, scope.call_id, lock=lock)
    if (native := voice.native_route_session.get()) is not None:
        require_native_graph_owner(db, call, native)
    if call["status"] != "ACTIVE" or call["audio_epoch"] != scope.audio_epoch:
        raise GsmError(409, "CALL_NOT_ACTIVE", "This voice turn no longer owns the conversation.")
    return actor, call


def _consent_binding(presentation: Presentation) -> dict:
    if presentation.binding.get("purpose") not in {"ROUTE", "BOOKING"}:
        raise bookings.proof_error()
    return presentation.binding


def _pending_booking_confirmation(db, actor, call, revision: int, confirmation_id: str) -> dict:
    snapshot = call["state_snapshot"]
    if revision != call["context_revision"] or str(confirmation_id) != snapshot["current_confirmation_request_id"]:
        raise bookings.proof_error()
    confirmation = bookings.get_voice_confirmation(db, actor, confirmation_id)
    if (confirmation["status"] != "PENDING" or confirmation["context_revision"] != revision
            or str(confirmation["quote_id"]) != snapshot["current_quote_id"]):
        raise bookings.proof_error()
    quote = row(db, "SELECT status, expires_at FROM quotes WHERE id=%s AND call_session_id=%s",
                confirmation["quote_id"], call["id"])
    if not quote or quote["status"] != "READY" or quote["expires_at"] <= now():
        raise bookings.proof_error()
    return confirmation


class GsmVoiceBackend:
    """Trusted in-process port; never expose these methods to browser or Groq."""

    def reset_draft(self, turn: FinalTurn, revision: int) -> int:
        """Restart the draft once for the authenticated final turn."""
        key = uuid5(turn.turn_id, f"{turn.call_id}/reset-draft")
        payload = {"call_session_id": str(turn.call_id), "audio_epoch": turn.audio_epoch,
                   "context_revision": revision}
        meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
        with span("graph.db.reset_draft"), connect() as db:
            actor = _actor(db, turn)
            status, envelope, _ = idempotency.execute(
                db, actor, "RESET_VOICE_DRAFT", key, payload, 200, meta,
                lambda _receipt: quotes.reset_voice_draft(db, actor, turn.call_id, revision, turn.audio_epoch),
            )
            if status != 200:
                raise GsmError(409, "STALE_CONTEXT", "Refresh the call before restarting the draft.", "RESYNC")
            return envelope["data"]["context_revision"]

    def store_address_candidates(self, turn: FinalTurn, revision: int, updates: dict[str, list[dict]], *,
                                 booking_for: str | None = None, selections: dict[str, str] | None = None,
                                 confirmation_id: str | None = None, require_no_confirmation: bool = False) -> int:
        """Commit all verified endpoints or none, using a final-turn idempotency key."""
        selections = selections or {}
        try:
            if (booking_for not in (None, "SELF", "OTHER") or not (updates or selections)
                    or (updates.keys() | selections.keys()) - {"pickup", "dropoff"}
                    or updates.keys() & selections.keys()
                    or any(not isinstance(candidate_id, str) for candidate_id in selections.values())
                    or any(not 1 <= len(addresses) <= 3 for addresses in updates.values())):
                raise ValueError("Invalid voice address shortlist")
            checked = {slot: [providers.Address.model_validate(address).model_dump() for address in addresses]
                       for slot, addresses in updates.items()}
            if any(address["provider"] != "VIETMAP" or address["source"] != "TEXT_SEARCH"
                   or not providers.in_bounds(address["location"])
                   for addresses in checked.values() for address in addresses):
                raise ValueError("Invalid voice address source")
        except (ValidationError, ValueError) as error:
            raise GsmError(409, "CANDIDATE_INVALID", "The voice address could not be verified.", "CLARIFY") from error
        key = uuid5(turn.turn_id, f"{turn.call_id}/verified-addresses")
        payload = {"call_session_id": str(turn.call_id), "audio_epoch": turn.audio_epoch,
                   "context_revision": revision, "addresses": checked}
        if confirmation_id is not None:
            payload["confirmation_request_id"] = confirmation_id
        if require_no_confirmation:
            payload["require_no_confirmation"] = True
        if booking_for is not None:
            payload["booking_for"] = booking_for
        if selections:
            payload["selected_candidate_ids"] = selections
        meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
        with span("graph.db.store_address_candidates"), connect() as db:
            actor = _actor(db, turn)

            def apply(receipt):
                _, call = _active(db, turn, lock=True)
                if require_no_confirmation and call["state_snapshot"]["current_confirmation_request_id"] is not None:
                    raise GsmError(409, "STALE_CONTEXT", "A new offer appeared while editing the route.", "RESYNC")
                if confirmation_id is not None:
                    _pending_booking_confirmation(db, actor, call, revision, confirmation_id)
                return quotes.store_verified_voice_addresses(db, actor, turn.call_id, revision, checked, receipt,
                                                            booking_for=booking_for, selections=selections)

            status, envelope, _ = idempotency.execute(db, actor, "STORE_VERIFIED_VOICE_ADDRESSES", key,
                                                       payload, 200, meta, apply)
            if status != 200:
                raise GsmError(409, "STALE_CONTEXT", "Refresh the call before retrying the address edit.", "RESYNC")
            return envelope["data"]["context_revision"]

    def select_address_candidates(self, turn: FinalTurn, revision: int, choices: dict[str, str]) -> int:
        """Commit spoken list choices to the route draft, exactly as a tap on the screen does."""
        if not choices or choices.keys() - {"pickup", "dropoff"}:
            raise GsmError(409, "CANDIDATE_INVALID", "Select a current address candidate.", "CLARIFY")
        key = uuid5(turn.turn_id, f"{turn.call_id}/selected-addresses")
        payload = {"call_session_id": str(turn.call_id), "audio_epoch": turn.audio_epoch,
                   "context_revision": revision, "choices": dict(sorted(choices.items()))}
        meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
        with connect() as db:
            actor = _actor(db, turn)

            def apply(_receipt):
                _active(db, turn, lock=True)
                current = revision
                for slot, candidate_id in sorted(choices.items()):
                    current = quotes.update_route_draft(db, actor, turn.call_id, {
                        "slot": slot.upper(), "candidate_id": str(candidate_id), "expected_context_revision": current,
                    })["context_revision"]
                return {"context_revision": current}

            status, envelope, _ = idempotency.execute(db, actor, "SELECT_VOICE_ADDRESSES", key,
                                                       payload, 200, meta, apply)
            if status != 200:
                raise GsmError(409, "STALE_CONTEXT", "Refresh the call before retrying the address choice.", "RESYNC")
            return envelope["data"]["context_revision"]

    def fare_candidates(self, turn: FinalTurn, revision: int, query: str) -> list[dict]:
        """Resolve a price inquiry address without editing the booking draft."""
        expected = {"expected_context_revision": revision}
        with connect() as db:
            _, call = _active(db, turn)
            check_revision(call, expected)
            db.commit()
            with span("graph.map.search"):
                addresses = providers.geocode(query, call["voice_mode"], require_relevance=True, trusted_voice=True)
            _, current = _active(db, turn)
            check_revision(current, expected)
        return distinguish_candidate_labels([
            {"candidate_id": str(uuid4()), "label": address["display_address"], "address": address}
            for address in addresses
        ])

    def fare_estimate(self, turn: FinalTurn, revision: int, pickup: dict, dropoff: dict,
                      vehicle: str | None) -> list[dict]:
        """Return prices for an inquiry under the current call and audio revision."""
        expected = {"expected_context_revision": revision}
        with connect() as db:
            _, call = _active(db, turn)
            check_revision(call, expected)
            with span("graph.fare.estimate"):
                result = quotes.estimate_fares(db, call, pickup, dropoff, vehicle)
            _, current = _active(db, turn)
            check_revision(current, expected)
        return result

    @_observed("quote", "read", inputs=lambda a, k: {"quote_id": str(a[2])})
    def quote(self, turn: FinalTurn, quote_id: str) -> dict:
        """Read the current quote under the turn's authenticated customer."""
        with span("graph.db.quote"), connect() as db:
            actor, call = _active(db, turn)
            if str(quote_id) != call["state_snapshot"]["current_quote_id"]:
                raise missing()
            return jsonable_encoder(quotes.get_quote(db, actor, quote_id))

    @_observed("confirmation", "read", inputs=lambda a, k: {"confirmation_id": str(a[2])})
    def confirmation(self, turn: FinalTurn, confirmation_id: str) -> dict:
        """Read structured speech with the confirmation's original binding."""
        with span("graph.db.confirmation"), connect() as db:
            actor, call = _active(db, turn)
            if str(confirmation_id) != call["state_snapshot"]["current_confirmation_request_id"]:
                raise missing()
            return jsonable_encoder(bookings.get_voice_confirmation(db, actor, confirmation_id))

    def screen_booking_confirmation(self, scope: VoiceScope, revision: int, confirmation_id: str) -> dict:
        """Read speech for a prepared confirmation under its current call generation."""
        with span("graph.db.screen_confirmation"), connect() as db:
            actor, call = _active(db, scope, lock=True)
            return jsonable_encoder(_pending_booking_confirmation(db, actor, call, revision, confirmation_id))

    @_observed("confirmation", "decline", "DECLINED", inputs=lambda a, k: {"revision": a[2], "confirmation_id": str(a[3])})
    def decline_booking(self, turn: FinalTurn, revision: int, confirmation_id: str, summary_hash: str) -> dict | None:
        """Withdraw a pending offer on both channels, or report the booking that already won."""
        with span("graph.db.decline_booking"), connect() as db:
            actor, call = _active(db, turn, lock=True)
            return jsonable_encoder(bookings.decline_confirmation(db, actor, call, revision, confirmation_id, summary_hash))

    @_observed("presentation", "present", "PRESENTED", inputs=lambda a, k: {"response_id": str(a[2]), "purpose": a[3].binding.get("purpose"), "revision": a[3].revision})
    def present(self, scope: VoiceScope, response_id: UUID, presentation: Presentation) -> UUID:
        """Create a scoped AUDIO presentation after the verified browser drain."""
        binding = _consent_binding(presentation)
        with span("graph.db.presentation"), connect() as db:
            if binding["purpose"] == "BOOKING":
                actor, call = _active(db, scope, lock=True)
                confirmation = _pending_booking_confirmation(
                    db, actor, call, presentation.revision, binding["confirmation_request_id"],
                )
                if binding["summary_hash"] != confirmation["summary_hash"]:
                    raise bookings.proof_error()
            else:
                actor = _actor(db, scope)
            return voice.record_audio_presentation(
                db, actor, scope.call_id, presentation.revision, scope.audio_epoch, response_id, binding,
            )

    @_observed("call", "allow_manual", "MANUAL_ALLOWED", inputs=lambda a, k: {"revision": a[2]})
    def allow_manual(self, turn: FinalTurn, revision: int) -> None:
        """Grant manual fallback while the active graph turn still has authority."""
        with span("graph.db.manual"), connect() as db:
            actor = _actor(db, turn)
            voice.allow_manual_input(db, actor, turn.call_id, revision, expected_audio_epoch=turn.audio_epoch)

    @_observed(lambda a, k: "booking" if a[2].binding.get("purpose") == "BOOKING" else "route", "confirm",
               lambda a, k: "CONFIRMED" if a[2].binding.get("purpose") == "BOOKING" else "ROUTE_CONFIRMED", inputs=lambda a, k: {"purpose": a[2].binding.get("purpose"), "revision": a[2].revision, "receipt": str(a[3])})
    def confirm(self, turn: FinalTurn, presentation: Presentation, receipt: UUID | None) -> dict:
        """Apply a verified decision with the proof appropriate to its scope."""
        binding = _consent_binding(presentation)
        is_booking = binding["purpose"] == "BOOKING"
        if receipt is None and (is_booking or voice.native_route_session.get() is None):
            raise bookings.proof_error()
        if is_booking and voice.native_route_session.get() is not None and not native_booking_enabled():
            raise bookings.proof_error()
        operation = "CREATE_BOOKING" if is_booking else "CONFIRM_ROUTE"
        key = binding["confirmation_request_id"] if is_booking else str(uuid5(turn.turn_id, str(turn.call_id)))
        contents = {"expected_context_revision": presentation.revision}
        scope = {}
        if is_booking:
            contents["confirmation_request_id"] = key
        else:
            scope["call_id"] = str(turn.call_id)
            pair = {slot: binding[slot] for slot in ("pickup_candidate_id", "dropoff_candidate_id")}
            if receipt is None and binding != voice.route_binding(pair):
                raise bookings.proof_error()
            contents.update(pair)
        payload = {"body": contents, "scope": scope}
        ready_to_commit = False
        try:
            with span("graph.db.confirm"), connect() as db:
                actor = _actor(db, turn)
                replay = idempotency.replay(db, actor, operation, key, payload)
                if replay is not None:
                    status, envelope, _ = replay
                else:
                    def apply(command_receipt):
                        body = {**contents, "call_session_id": str(turn.call_id), "audio_epoch": turn.audio_epoch}
                        if receipt is None:
                            return voice.confirm_native_route_intent(db, actor, body, turn.turn_id)
                        final = voice.record_final_confirmation(
                            db, actor, turn.call_id, presentation.revision, turn.audio_epoch, turn.turn_id, "CONFIRM",
                            receipt, purpose=binding["purpose"],
                        )
                        body.update(presentation_event_id=str(receipt), customer_final_event_id=str(final))
                        if is_booking:
                            return voice.create_booking(db, actor, body, command_receipt)
                        return voice.confirm_route(db, actor, body)

                    meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
                    status, envelope, _ = idempotency.execute(
                        db, actor, operation, key, payload, 201 if is_booking else 200, meta, apply,
                    )
                # All writes are in this transaction. The connection context commits on exit.
                ready_to_commit = True
        except psycopg.Error:
            if is_booking:
                if ready_to_commit:
                    return self.reconcile_booking(turn, key)
                raise GsmError(503, "BOOKING_SUBMISSION_UNAVAILABLE", "Voice confirmation could not be submitted.",
                               "RETRY_SAME_REQUEST") from None
            raise GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Check call state before continuing.") from None
        if status == 202 and is_booking:
            return self.reconcile_booking(turn, key)
        if "error" in envelope:
            error = envelope["error"]
            raise GsmError(status, error["code"], error["message"], error["recovery_action"])
        return envelope["data"]

    @staticmethod
    @_observed("booking", "reconcile", "RECONCILED")
    def reconcile_booking(turn: FinalTurn, key: str) -> dict:
        """Read the original booking operation without invoking the mutation again."""
        try:
            with span("graph.db.reconcile"), connect() as db:
                actor = _actor(db, turn)
                result = idempotency.get_operation(db, actor, "CREATE_BOOKING", key)
                if result["status"] == "SUCCEEDED":
                    booking = bookings.get_booking(db, actor, result["resource_id"])
                    if booking["call_session_id"] == turn.call_id:
                        return jsonable_encoder(booking)
                if result["status"] == "FAILED":
                    raise GsmError(409, "BOOKING_OPERATION_FAILED", "The original booking operation failed.")
        except GsmError as error:
            if error.status != 404:
                raise
        except psycopg.Error:
            pass
        raise GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Check the operation before retrying.", "RECONCILE")
