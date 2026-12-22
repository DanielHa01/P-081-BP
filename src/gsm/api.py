"""HTTP adapter for the canonical GSM contract, sharing transaction services with voice."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from hmac import compare_digest
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response

from src.config import get_settings
from src.gsm import (
    bookings,
    calls,
    email_otp,
    idempotency,
    operator_workspace,
    phone_auth,
    profile,
    quotes,
    tickets,
    voice,
    web_session,
)
from src.gsm.auth import GsmError, authenticate, login, missing, now, public_user, unauthorized, unavailable
from src.gsm.contract import CONTRACT, validator
from src.gsm.db import connect
from src.gsm.state import get_call, public_call, require_role, row
from src.gsm.voice_capabilities import voice_capabilities
from src.observability.runtime import business_response, observe_operation

router = APIRouter()
WEB_SESSION_OPERATIONS = {"restoreWebSession": web_session.restore, "revokeWebSession": web_session.logout}
OPERATOR_CONSENT_OPERATIONS = {"confirmOperatorRoute", "createOperatorBooking"}


class CanonicalJSONResponse(JSONResponse):
    """Stable JSON bytes across first response and JSONB-backed replay."""

    def render(self, content):
        return json.dumps(content, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def _validate(value, schema):
    if not validator(schema).is_valid(value):
        raise GsmError(422, "VALIDATION_ERROR", "Request does not match the API contract.", "CLARIFY")


@dataclass
class Command:
    body: dict
    params: dict
    client: str
    prepared: quotes.ProviderWork | None = None
    received_at: datetime = field(default_factory=lambda: now())

    def __getitem__(self, name):
        return self.params[name]


def _call_snapshot(db, actor, request, _):
    return public_call(db, get_call(db, actor, request["call_id"]))


def _booking_button(db, actor, request, receipt):
    return bookings.create_booking(db, actor, request.body, receipt)


def _booking_voice(db, actor, request, receipt):
    return voice.create_booking(db, actor, request.body, receipt)


def _route_voice(db, actor, request, _):
    return voice.confirm_route(db, actor, request.body)


# Each row contains the application command, mutation receipt type and any fixed role.
OPERATIONS = {
    "requestPhoneOtp": (lambda db, a, r, _: phone_auth.request_code(db, r.body, r.client), None, None),
    "verifyPhoneOtp": (lambda db, a, r, _: phone_auth.verify_code(db, r.body), None, None),
    "login": (lambda db, a, r, _: login(db, r.body, r.client), None, None),
    "getMe": (lambda db, a, r, _: public_user(a), None, None),
    "getOwnProfile": (lambda db, a, r, _: profile.read_profile(db, a), None, None),
    "updateOwnProfile": (lambda db, a, r, _: profile.update_profile(db, a, r.body), None, None),
    "createCall": (lambda db, a, r, _: calls.create_call(db, a, r.body), "CREATE_CALL", "CUSTOMER"),
    "getCall": (_call_snapshot, None, None),
    "endCall": (lambda db, a, r, _: calls.end_call(db, a, r["call_id"], draft_only=r.body.get("draft_only", False)), "END_CALL", None),
    "issueStreamTicket": (lambda db, a, r, _: tickets.issue_ticket(db, a, r["call_id"]), None, None),
    "listCallEvents": (
        lambda db, a, r, _: calls.list_events(db, a, r["call_id"], r["after_seq"], r["limit"]),
        None,
        None,
    ),
    "previewAddress": (lambda db, a, r, _: quotes.preview_address(db, a, r["call_id"], r.body), None, None),
    "previewRoute": (lambda db, a, r, _: quotes.preview_route(db, a, r["call_id"], r.body), None, "CUSTOMER"),
    "updateRouteDraft": (
        lambda db, a, r, _: quotes.update_route_draft(db, a, r["call_id"], r.body),
        "UPDATE_ROUTE_DRAFT",
        None,
    ),
    "searchAddress": (
        lambda db, a, r, receipt: quotes.search_address(
            db, a, r["call_id"], r.body, receipt_id=receipt, prepared=r.prepared
        ),
        "SEARCH_ADDRESS",
        None,
    ),
    "suggestPickupLocation": (
        lambda db, a, r, receipt: quotes.suggest_location(db, a, r["call_id"], r.body, receipt_id=receipt, prepared=r.prepared),
        "SUGGEST_PICKUP_LOCATION",
        None,
    ),
    "updateBookingContext": (
        lambda db, a, r, _: quotes.update_context(db, a, r["call_id"], r.body),
        "UPDATE_BOOKING_CONTEXT",
        None,
    ),
    "confirmRouteButton": (
        lambda db, a, r, _: quotes.confirm_route(db, a, r["call_id"], r.body),
        "CONFIRM_ROUTE",
        "CUSTOMER",
    ),
    "confirmRouteVoice": (_route_voice, "CONFIRM_ROUTE", "CUSTOMER"),
    "createQuote": (
        lambda db, a, r, receipt: quotes.create_quote(
            db, a, r["call_id"], r.body, receipt_id=receipt, prepared=r.prepared
        ),
        "CREATE_QUOTE",
        None,
    ),
    "getQuote": (lambda db, a, r, _: quotes.get_quote(db, a, r["quote_id"]), None, None),
    "createConfirmation": (
        lambda db, a, r, _: bookings.create_confirmation(db, a, r["call_id"], r.body),
        "CREATE_CONFIRMATION",
        None,
    ),
    "getConfirmation": (lambda db, a, r, _: bookings.get_confirmation(db, a, r["confirmation_id"]), None, None),
    "recordScreenPresentation": (
        lambda db, a, r, _: bookings.record_screen(db, a, r["confirmation_id"], r.body),
        "RECORD_PRESENTATION",
        "CUSTOMER",
    ),
    "createBookingButton": (_booking_button, "CREATE_BOOKING", "CUSTOMER"),
    "createBookingVoice": (_booking_voice, "CREATE_BOOKING", "CUSTOMER"),
    "confirmOperatorRoute": (None, "CONFIRM_OPERATOR_ROUTE", "OPERATOR"),
    "createOperatorBooking": (None, "CREATE_OPERATOR_BOOKING", "OPERATOR"),
    "listBookings": (
        lambda db, a, r, _: bookings.list_bookings(db, a, r["cursor"], r["limit"], r["status"], r["booking_code"]),
        None,
        "CUSTOMER",
    ),
    "getBooking": (lambda db, a, r, _: bookings.cancellation_status(db, a, r["booking_id"]), None, None),
    "getBookingMapRoute": (lambda db, a, r, _: bookings.booking_map_route(db, a, r["booking_id"]), None, None),
    "getBookingPickupApproach": (lambda db, a, r, _: bookings.booking_pickup_approach(db, a, r["booking_id"]), None, None),
    "cancelBooking": (lambda db, a, r, _: bookings.cancel_booking(db, a, r["booking_id"], r.received_at), None, "CUSTOMER"),
    "rebook": (lambda db, a, r, _: quotes.rebook(db, a, r["booking_id"], r.body), "REBOOK", "CUSTOMER"),
    "getOperation": (
        lambda db, a, r, _: idempotency.get_operation(db, a, r["operation"], r["idempotency_key"]),
        None,
        None,
    ),
    "createHandoff": (
        lambda db, a, r, _: calls.create_handoff(db, a, r["call_id"], r.body),
        "CREATE_HANDOFF",
        "CUSTOMER",
    ),
    "getHandoff": (lambda db, a, r, _: calls.get_handoff(db, a, r["handoff_id"]), None, None),
    "inviteHandoffVoice": (None, "INVITE_HANDOFF_VOICE", "OPERATOR"),
    "answerHandoffVoice": (None, "ANSWER_HANDOFF_VOICE", "CUSTOMER"),
    "shareHandoffLocation": (
        lambda db, a, r, _: calls.share_handoff_location(db, a, r["handoff_id"], r.body), None, "CUSTOMER",
    ),
    "listOperatorAssignments": (
        lambda db, a, r, _: operator_workspace.list_assignments(db, a, r["status"], r["cursor"], r["limit"]),
        None, "OPERATOR",
    ),
    "getOperatorToday": (lambda db, a, r, _: operator_workspace.today(db, a), None, "OPERATOR"),
    "listOperatorNotes": (
        lambda db, a, r, _: operator_workspace.list_notes(db, a, r["handoff_id"], r["cursor"], r["limit"]),
        None, "OPERATOR",
    ),
    "saveOperatorNote": (
        lambda db, a, r, _: operator_workspace.save_note(db, a, r["handoff_id"], r.body),
        None, "OPERATOR",
    ),
    "listHandoffQueue": (lambda db, a, r, _: calls.list_queue(db, a, r["cursor"], r["limit"], r["q"]), None, "OPERATOR"),
    "claimHandoff": (lambda db, a, r, _: calls.claim_handoff(db, a, r["handoff_id"]), "CLAIM_HANDOFF", "OPERATOR"),
    "resolveHandoff": (
        lambda db, a, r, _: calls.resolve_handoff(db, a, r["handoff_id"], r.body),
        "RESOLVE_HANDOFF",
        "OPERATOR",
    ),
    "withdrawHandoff": (
        lambda db, a, r, _: calls.withdraw_handoff(db, a, r["handoff_id"], r.body),
        "WITHDRAW_HANDOFF",
        "CUSTOMER",
    ),
}


def _voice_actor(db, request, call_id):
    secret = get_settings().gsm_voice_service_secret.get_secret_value()
    token = request.headers.get("X-Voice-Service-Token", "")
    peer = request.client.host if request.client else ""
    allowed = {ip.strip() for ip in get_settings().gsm_voice_service_ips.split(",")}
    if peer not in allowed:
        raise unauthorized()
    if len(secret.encode()) < 32 or not compare_digest(secret.encode(), token.encode()):
        raise unauthorized()
    actor = row(
        db,
        """SELECT u.* FROM users u JOIN call_sessions c ON u.id=c.customer_id
                       WHERE c.id=%s AND u.status='ACTIVE' AND u.role='CUSTOMER'""",
        call_id,
    )
    if not actor:
        raise missing()
    return actor


def _canonical_request(command, operation):
    body = command.body.copy()
    scopes = {key: value for key, value in command.params.items() if key != "Idempotency-Key"}
    if operation in {"CREATE_BOOKING", "CONFIRM_ROUTE"}:
        for proof_field in ("audio_epoch", "customer_final_event_id", "presentation_event_id"):
            body.pop(proof_field, None)
        if operation == "CREATE_BOOKING":
            body.pop("call_session_id", None)
        elif "call_session_id" in body:
            scopes["call_id"] = body.pop("call_session_id")
    return {"body": body, "scope": scopes}


def _execute(request, spec, command, meta):
    name = spec["operationId"]
    status = min(int(code) for code in spec["responses"] if code.startswith("2"))
    if name in WEB_SESSION_OPERATIONS:
        policy = web_session.cookie_policy(request)
        if name == "restoreWebSession" and policy[0] not in request.cookies:
            raise unauthorized()
        with connect() as db:
            data = WEB_SESSION_OPERATIONS[name](db, request, policy)
        if status == 204:
            return status, None, data
        return status, {"data": data, "meta": meta}, {}
    handler, operation, role = OPERATIONS[name]
    browser = None
    if name in {"login", "verifyPhoneOtp"} and web_session.HEADER in request.headers:
        browser = web_session.cookie_policy(request)
    if name == "requestPhoneOtp" and command.body.get("channel") == "email":
        data = email_otp.request_code(command.body["email"], command.client)
        return status, {"data": data, "meta": meta}, {}
    if name == "verifyPhoneOtp":
        ticket = UUID(command.body["challenge_id"])
        if ticket.version == 8:
            data = email_otp.verify_code(ticket, command.body["code"], command.client)
            headers = {}
            if browser:
                with connect() as db:
                    data, headers = web_session.create(db, request, browser, data["user"]["user_id"])
            return status, {"data": data, "meta": meta}, headers
    with connect() as db:
        if name in {"login", "requestPhoneOtp", "verifyPhoneOtp"}:
            actor = None
        elif name in {"confirmRouteVoice", "createBookingVoice"}:
            actor = _voice_actor(db, request, command.body["call_session_id"])
            if name == "createBookingVoice" and not row(
                db,
                "SELECT id FROM confirmation_requests WHERE id=%s AND call_session_id=%s",
                command.body["confirmation_request_id"],
                command.body["call_session_id"],
            ):
                raise missing()
        else:
            actor = authenticate(db, request.headers.get("authorization", ""))
        if role:
            require_role(actor, role)
        if not operation:
            data = handler(db, actor, command, None)
            headers = {}
            if browser:
                data, headers = web_session.create(db, request, browser, data["user"]["user_id"])
            return status, {"data": data, "meta": meta}, headers
        if actor["role"] == "OPERATOR" and "call_id" in command.params:
            get_call(db, actor, command["call_id"])
        key = command["Idempotency-Key"]
        if name in {"inviteHandoffVoice", "answerHandoffVoice"}:
            # Lock and authorize before replay so closed tickets cannot expose old consent.
            call, handoff = calls.lock_voice_handoff(db, actor, command["handoff_id"])
            if name == "inviteHandoffVoice":
                replay = idempotency.replay(db, actor, operation, key, _canonical_request(command, operation))
                if replay is not None:
                    return replay
                if not voice_capabilities(request.app, get_settings())["human_audio_available"]:
                    raise GsmError(503, "PROVIDER_UNAVAILABLE", "Human audio is not available.", "RETRY", True)
            return idempotency.execute(
                db, actor, operation, key, _canonical_request(command, operation), status, meta,
                lambda _: calls.update_voice_invitation(
                    db, call, handoff, command.body if name == "answerHandoffVoice" else None
                ),
            )
        if operation in {"CREATE_BOOKING", "CREATE_OPERATOR_BOOKING"} and key != command.body["confirmation_request_id"]:
            raise GsmError(
                422, "BOOKING_KEY_MISMATCH", "Use the confirmation ID as the booking idempotency key.", "CLARIFY"
            )
        if name in OPERATOR_CONSENT_OPERATIONS:
            call, handoff = calls.lock_operator_handoff(db, actor, command["handoff_id"])
            if name == "confirmOperatorRoute":
                def attest(_):
                    return quotes.confirm_assisted_route(db, call, handoff, command.body)
            else:
                def attest(receipt):
                    return bookings.create_assisted_booking(db, actor, call, handoff, command.body, receipt)
            return idempotency.execute(
                db, actor, operation, key, _canonical_request(command, operation), status, meta, attest
            )
        if name in {"searchAddress", "suggestPickupLocation", "createQuote"}:
            operator_pickup = name == "suggestPickupLocation" and actor["role"] == "OPERATOR"
            if operator_pickup:
                call = get_call(db, actor, command["call_id"], lock=True)
                command.params["handoff_id"] = str(calls.assigned_pickup_handoff(db, actor, call)["id"])
            replay = idempotency.replay(db, actor, operation, key, _canonical_request(command, operation))
            if replay is not None:
                return replay
            kind = {"searchAddress": "search", "suggestPickupLocation": "location", "createQuote": "quote"}[name]
            command.prepared = quotes.prepare(db, actor, command["call_id"], command.body, kind)
            actor = authenticate(db, request.headers.get("authorization", ""))
            if operator_pickup:
                call = get_call(db, actor, command["call_id"], lock=True)
                if str(calls.assigned_pickup_handoff(db, actor, call)["id"]) != command["handoff_id"]:
                    raise GsmError(409, "STALE_CONTEXT", "The assigned support call changed.", "RESYNC")
        return idempotency.execute(
            db,
            actor,
            operation,
            key,
            _canonical_request(command, operation),
            status,
            meta,
            lambda receipt: handler(db, actor, command, receipt),
        )


async def _parse(request, spec):
    body = {}
    if "requestBody" in spec:
        try:
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 16_384:
                    raise GsmError(422, "VALIDATION_ERROR", "Request body is too large.", "CLARIFY")
                raw.extend(chunk)
            body = json.loads(raw)
        except (ValueError, UnicodeError):
            raise GsmError(422, "VALIDATION_ERROR", "Expected a JSON request body.", "CLARIFY") from None
        _validate(body, spec["requestBody"]["content"]["application/json"]["schema"])
        for key in body:
            if key.endswith("_id"):
                body[key] = str(UUID(body[key]))
    params = {}
    for param in spec.get("parameters", []):
        source = {"header": request.headers, "path": request.path_params, "query": request.query_params}[param["in"]]
        name, schema = param["name"], param["schema"]
        value = source.get(name, schema.get("default"))
        if value is not None and schema.get("type") == "integer":
            try:
                value = int(value)
            except ValueError:
                pass
        if value is not None or param.get("required"):
            _validate(value, schema)
        if value is not None and (schema.get("format") == "uuid" or (name == "cursor" and spec["operationId"] != "listHandoffQueue")):
            try:
                value = str(UUID(value))
            except ValueError:
                raise GsmError(422, "VALIDATION_ERROR", "Invalid resource identifier.", "CLARIFY") from None
        params[name] = value
    return Command(body, params, request.client.host if request.client else "unknown")


logger = logging.getLogger("uvicorn.error")


def _endpoint(spec):
    async def endpoint(request: Request):
        meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
        common_headers = {"X-Request-ID": str(meta["trace_id"])}
        if spec["operationId"] in {"createQuote", "getQuote", "createConfirmation", "getConfirmation"}:
            # This request's timestamp stays fresh even if the durable response body is replayed.
            common_headers["X-GSM-Request-Time"] = meta["server_time"].isoformat()
            common_headers["Cache-Control"] = "no-store"
        if spec["operationId"] in {
            "login", "requestPhoneOtp", "verifyPhoneOtp", "getMe", "getOwnProfile", "updateOwnProfile",
            "restoreWebSession", "revokeWebSession",
            "listOperatorAssignments", "getOperatorToday", "listOperatorNotes", "saveOperatorNote", "getBooking",
            "getBookingMapRoute", "getBookingPickupApproach", "cancelBooking",
        }:
            common_headers["Cache-Control"] = "no-store"
        command = Command({}, {}, "unknown")
        try:
            command = await _parse(request, spec)
            status, data, headers = await run_in_threadpool(_execute, request, spec, command, meta)
            if 200 <= status < 300:
                business_response(spec["operationId"], status, data, command.params.get("call_id"))
            headers.update(common_headers)
            logger.info("gsm request_id=%s operation=%s status=%s", meta["trace_id"], spec["operationId"], status)
            if status == 204:
                return Response(status_code=status, headers=headers)
            return CanonicalJSONResponse(jsonable_encoder(data), status_code=status, headers=headers)
        except psycopg.Error:
            if "Idempotency-Key" in command.params:
                problem = GsmError(
                    503,
                    "OPERATION_OUTCOME_UNKNOWN",
                    "Check the operation before retrying.",
                    "RECONCILE",
                    True,
                )
            else:
                problem = unavailable()
        except GsmError as error:
            problem = error
        headers = common_headers
        if problem.status == 429 and problem.data["code"] != "SMS_BUDGET_REACHED":
            headers["Retry-After"] = next(
                (detail["reason"] for detail in problem.data["details"] if detail["field"] == "retry_after_s"), "60"
            )
        logger.log(
            logging.WARNING if problem.status >= 500 else logging.INFO,
            "gsm request_id=%s operation=%s status=%s code=%s",
            meta["trace_id"],
            spec["operationId"],
            problem.status,
            problem.data["code"],
        )
        if problem.status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        return CanonicalJSONResponse(
            jsonable_encoder({"error": problem.data, "meta": meta}), status_code=problem.status, headers=headers
        )

    return observe_operation(spec["operationId"], endpoint)


for path, methods in CONTRACT["paths"].items():
    for method, operation in methods.items():
        name = operation["operationId"]
        router.add_api_route(path, _endpoint(operation), methods=[method.upper()], operation_id=name, name=name)
