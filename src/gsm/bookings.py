"""Quote presentation, customer consent and durable booking receipts."""

from datetime import timedelta
from uuid import uuid4

from psycopg.types.json import Jsonb
from pydantic import ValidationError

from src.gsm import fleet, operator_consent, providers
from src.gsm.address_labels import route_display_labels
from src.gsm.auth import GsmError, missing, now
from src.gsm.state import (
    append_event,
    check_revision,
    digest,
    emit_call_state,
    get_call,
    require_mutable,
    require_role,
    row,
    save_call,
)
from src.gsm.voice_text import booking_summary_for_speech, spoken_vehicle, vehicle_service_label


def _option(db, quote_id, option_id):
    option = row(
        db,
        """SELECT o.*,COALESCE(o.fare_breakdown->>'service_name',s.display_name) AS display_name,
                  s.code AS service_code FROM quote_options o
                        JOIN service_types s ON s.id=o.service_type_id
                        WHERE o.quote_id=%s AND o.id=%s""",
        quote_id,
        option_id,
    )
    if not option:
        raise missing()
    return option


def format_fare_vnd(amount: int) -> str:
    """Format the authoritative whole-dong amount for customer presentation."""
    return f"{amount:,}".replace(",", ".") + " đồng"


def fare_basis_note(basis: str) -> str:
    return "Đây là mức giá tham khảo." if basis == "PUBLIC_REFERENCE_ESTIMATE" else ""


def _summary(quote, option):
    origin, destination = quote["pickup"], quote["dropoff"]
    pickup, dropoff = route_display_labels(
        origin["display_address"], destination["display_address"], (origin.get("location"), destination.get("location")),
    )
    vehicle_text = spoken_vehicle(option["vehicle_category"], option["display_name"])
    rider = "người khác" if quote["booking_for"] == "OTHER" else "bác"
    basis = fare_basis_note(option["fare_basis"])
    return " ".join(part for part in (
        f"Chuyến đi đặt cho {rider}. Đón tại {pickup}, trả tại {dropoff}.",
        f"Phương tiện là {vehicle_text}. Tổng cước là {format_fare_vnd(option['fare_vnd'])}.",
        basis,
    ) if part)


def _confirmation_data(db, confirmation, quote):
    option = _option(db, quote["id"], confirmation["selected_option_id"])
    data = {
        key: confirmation[key]
        for key in (
            "call_session_id",
            "quote_id",
            "selected_option_id",
            "context_revision",
            "status",
            "amount_vnd",
            "summary_hash",
            "expires_at",
        )
    }
    data.update(
        confirmation_request_id=confirmation["id"],
        idempotency_key=confirmation["id"],
        summary_text=confirmation["summary_text"],
        fare_basis=option["fare_basis"],
        pricing_policy_version=option["pricing_policy_version"],
        booking_for=quote["booking_for"], vehicle_category=option["vehicle_category"], route=option["route_metrics"],
    )
    if data["status"] == "PENDING" and data["expires_at"] <= now():
        data["status"] = "EXPIRED"
    return data


def _current_quote(call, quote):
    if quote["expires_at"] <= now():
        raise GsmError(409, "QUOTE_EXPIRED", "Quote expired.", "REQUOTE")
    if quote["status"] != "READY" or str(quote["id"]) != call["state_snapshot"]["current_quote_id"]:
        raise GsmError(409, "QUOTE_INVALIDATED", "Quote is no longer current.", "REQUOTE")


def create_confirmation(db, actor, call_id, body):
    call = get_call(db, actor, call_id, lock=True)
    require_mutable(call, actor)
    check_revision(call, body)
    quote = row(db, "SELECT * FROM quotes WHERE id=%s AND call_session_id=%s FOR UPDATE", body["quote_id"], call_id)
    if not quote:
        raise missing()
    _current_quote(call, quote)
    option = _option(db, quote["id"], body["selected_option_id"])
    summary = _summary(quote, option)
    db.execute(
        """UPDATE confirmation_requests SET status='INVALIDATED'
                  WHERE call_session_id=%s AND status='PENDING'""",
        (call_id,),
    )
    confirmation = row(
        db,
        """INSERT INTO confirmation_requests (id,call_session_id,customer_id,quote_id,selected_option_id,
               context_revision,amount_vnd,summary_hash,expires_at,summary_text,summary_version)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,3) RETURNING *""",
        uuid4(),
        call_id,
        call["customer_id"],
        quote["id"],
        option["id"],
        call["context_revision"],
        option["fare_vnd"],
        digest(summary),
        quote["expires_at"],
        summary,
    )
    call["state_snapshot"].update(
        current_confirmation_request_id=str(confirmation["id"]), workflow_state="AWAITING_CONFIRMATION"
    )
    save_call(db, call)
    return _confirmation_data(db, confirmation, quote)


def decline_confirmation(db, actor, call, revision: int, confirmation_id: str, summary_hash: str) -> dict | None:
    """Withdraw the exact pending offer while the trusted voice adapter holds the call lock."""
    require_role(actor, "CUSTOMER")
    require_mutable(call, actor)
    check_revision(call, {"expected_context_revision": revision})
    state = call["state_snapshot"]
    if booking_id := state["current_booking_id"]:
        return get_booking(db, actor, booking_id)
    if confirmation_id != state["current_confirmation_request_id"] or not row(
        db,
        """UPDATE confirmation_requests SET status='INVALIDATED'
           WHERE id=%s AND call_session_id=%s AND quote_id=%s AND context_revision=%s
                  AND status='PENDING' AND summary_hash=%s RETURNING id""",
        confirmation_id, call["id"], state["current_quote_id"], revision, summary_hash,
    ):
        raise GsmError(409, "STALE_CONTEXT", "The proposal changed before it was declined.", "RESYNC")
    state.update(current_confirmation_request_id=None, workflow_state="PRESENTING_OPTIONS")
    save_call(db, call)
    emit_call_state(db, call)
    return None


def _read_confirmation(db, actor, confirmation_id, lock=False, call_scope=None):
    identity = row(db, "SELECT call_session_id,quote_id FROM confirmation_requests WHERE id=%s", confirmation_id)
    if not identity or (call_scope is not None and identity["call_session_id"] != call_scope):
        raise missing()
    call = get_call(db, actor, identity["call_session_id"], lock=lock)
    suffix = " FOR UPDATE" if lock else ""
    quote = row(db, "SELECT * FROM quotes WHERE id=%s" + suffix, identity["quote_id"])
    confirmation = row(db, "SELECT * FROM confirmation_requests WHERE id=%s" + suffix, confirmation_id)
    return call, quote, confirmation


def get_confirmation(db, actor, confirmation_id):
    _, quote, confirmation = _read_confirmation(db, actor, confirmation_id)
    return _confirmation_data(db, confirmation, quote)


def get_voice_confirmation(db, actor, confirmation_id):
    """Return private speech and its exact existing confirmation binding."""
    _, quote, confirmation = _read_confirmation(db, actor, confirmation_id)
    option = _option(db, quote["id"], confirmation["selected_option_id"])
    status = confirmation["status"]
    if status == "PENDING" and confirmation["expires_at"] <= now():
        status = "EXPIRED"
    return {
        "confirmation_request_id": confirmation["id"],
        "quote_id": confirmation["quote_id"],
        "context_revision": confirmation["context_revision"],
        "status": status,
        "summary_hash": confirmation["summary_hash"],
        "spoken_summary": booking_summary_for_speech(quote, option, confirmation["amount_vnd"]),
    }


def _pending(call, quote, confirmation, body):
    check_revision(call, body)
    _current_quote(call, quote)
    current_confirmation = call["state_snapshot"]["current_confirmation_request_id"]
    if confirmation["status"] == "INVALIDATED" and current_confirmation is None:
        raise GsmError(409, "STALE_CONTEXT", "The current quote no longer has this offer.", "RESYNC")
    if (
        confirmation["status"] != "PENDING"
        or confirmation["expires_at"] <= now()
        or str(confirmation["id"]) != current_confirmation
    ):
        raise GsmError(409, "CONFIRMATION_INVALIDATED", "Confirmation is no longer valid.", "REQUOTE")


def record_screen(db, actor, confirmation_id, body):
    require_role(actor, "CUSTOMER")
    call, quote, confirmation = _read_confirmation(db, actor, confirmation_id, lock=True)
    require_mutable(call, actor)
    _pending(call, quote, confirmation, body)
    if body["summary_hash"] != confirmation["summary_hash"]:
        raise GsmError(409, "SUMMARY_MISMATCH", "The presented summary has changed.", "REQUOTE")
    event = append_event(
        db,
        call,
        "internal.presentation.completed",
        {
            "purpose": "BOOKING",
            "confirmation_request_id": str(confirmation["id"]),
            "summary_hash": confirmation["summary_hash"],
            "channel": "SCREEN",
            "completed": True,
            "response_id": None,
        },
    )
    db.execute("UPDATE confirmation_requests SET presented_event_id=%s WHERE id=%s", (event["id"], confirmation["id"]))
    return {
        "confirmation_request_id": confirmation["id"],
        "event_id": event["id"],
        "channel": "SCREEN",
        "summary_hash": confirmation["summary_hash"],
        "completed": True,
        "recorded_at": event["created_at"],
    }


def proof_error():
    return GsmError(409, "CONSENT_PROOF_REQUIRED", "A current presentation and consent are required.", "CLARIFY")


def _screen_proof(db, call, confirmation):
    evidence = row(db, "SELECT * FROM call_events WHERE id=%s", confirmation["presented_event_id"])
    if (
        not evidence
        or evidence["context_revision"] != call["context_revision"]
        or evidence["event_type"] != "internal.presentation.completed"
        or evidence["payload_redacted"].get("channel") != "SCREEN"
        or evidence["payload_redacted"].get("confirmation_request_id") != str(confirmation["id"])
        or evidence["payload_redacted"].get("summary_hash") != confirmation["summary_hash"]
    ):
        raise proof_error()
    return evidence["id"], None


def create_booking(db, actor, body, receipt_id, *, voice_proof=None):
    require_role(actor, "CUSTOMER")
    call, quote, confirmation = _read_confirmation(db, actor, body["confirmation_request_id"], lock=True)
    require_mutable(call, actor)
    return _commit_booking(db, actor, call, quote, confirmation, body, receipt_id, voice_proof=voice_proof)


def create_assisted_booking(db, actor, call, handoff, body, receipt_id):
    """Book the customer's exact pending offer with the assigned operator's attestation."""
    call, quote, confirmation = _read_confirmation(
        db, actor, body["confirmation_request_id"], lock=True, call_scope=call["id"]
    )
    check_revision(call, body)
    if not call["state_snapshot"]["route"]["confirmed"] or any(
        context["context_revision"] != call["context_revision"] for context in (quote, confirmation)
    ):
        raise GsmError(409, "STALE_CONTEXT", "Call context changed.", "RESYNC")
    if operator_consent.current_route_revision(db, call, handoff) is None:
        raise GsmError(409, "CONSENT_PROOF_REQUIRED", "Hear the customer's agreement to the current route first.", "CLARIFY")
    return _commit_booking(db, actor, call, quote, confirmation, body, receipt_id, handoff=handoff)


def _commit_booking(db, actor, call, quote, confirmation, body, receipt_id, *, voice_proof=None, handoff=None):
    if row(
        db,
        """SELECT id FROM bookings WHERE call_session_id=%s
                  AND status IN ('PENDING_DISPATCH','CONFIRMED')""",
        call["id"],
    ):
        raise GsmError(409, "BOOKING_ALREADY_CREATED", "An active booking already exists.", "RECONCILE")
    _pending(call, quote, confirmation, body)
    for address in (quote["pickup"], quote["dropoff"]):
        providers.require_service_location(address["location"])
    presentation = final = None
    if handoff is None:
        presentation, final = (
            voice_proof(db, call, confirmation) if voice_proof else _screen_proof(db, call, confirmation)
        )
    option = _option(db, quote["id"], confirmation["selected_option_id"])
    vehicle = fleet.allocate(db, option["route_metrics"]["distance_m"], option["service_code"], quote["pickup"])
    # A fleet lock can wait for another booking. Recheck expiry before committing.
    _pending(call, quote, confirmation, body)
    if vehicle is None:
        raise GsmError(409, "NO_VEHICLE", "No available vehicle can serve the selected option.", "REQUOTE")
    dispatch = fleet.dispatch_snapshot(vehicle, now())
    if handoff is not None:
        channel = "OPERATOR_VERBAL"
        consent_id = operator_consent.record(db, call, handoff, confirmation=confirmation)
    else:
        channel = "VOICE" if voice_proof else "BUTTON"
        consent_id = append_event(
            db,
            call,
            "internal.customer.confirmed",
            {
                "purpose": "BOOKING",
                "confirmation_request_id": str(confirmation["id"]),
                "summary_hash": confirmation["summary_hash"],
                "channel": channel,
                "decision": "CONFIRM",
                "presentation_event_id": str(presentation),
                "customer_final_event_id": str(final) if final else None,
            },
        )["id"]
    db.execute(
        """UPDATE confirmation_requests SET status='CONFIRMED',confirmed_at=now(),confirmed_via=%s,
           presented_event_id=%s,confirmed_event_id=%s WHERE id=%s""",
        (channel, presentation, consent_id, confirmation["id"]),
    )
    db.execute("UPDATE quotes SET status='CONSUMED' WHERE id=%s", (quote["id"],))
    booking_id = uuid4()
    db.execute(
        """INSERT INTO bookings (id,booking_code,call_session_id,customer_id,quote_id,selected_option_id,
           confirmation_request_id,idempotency_record_id,fare_vnd,status,fleet_vehicle_ref,dispatch_snapshot,
           fleet_catalog_location,confirmed_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'CONFIRMED',%s,%s,%s,clock_timestamp())""",
        (
            booking_id,
            "GSM-" + booking_id.hex[:23].upper(),
            call["id"],
            call["customer_id"],
            quote["id"],
            confirmation["selected_option_id"],
            confirmation["id"],
            receipt_id,
            confirmation["amount_vnd"],
            vehicle["vehicle_ref"],
            Jsonb(dispatch),
            Jsonb(fleet.catalog_location(vehicle)),
        ),
    )
    call["state_snapshot"].update(current_booking_id=str(booking_id), workflow_state="BOOKING_CONFIRMED")
    save_call(db, call)
    booking = get_booking(db, actor, booking_id)
    booking_event(db, call, booking)
    return booking


def booking_event(db, call, booking):
    payload = {key: booking[key] for key in ("booking_code", "fare_vnd", "status", "dispatch_mode")}
    payload["booking_id"] = str(booking["booking_id"])
    append_event(db, call, "server.booking.updated", payload)


_BOOKINGS = """
    SELECT 'BOOKING' AS kind,b.id AS booking_id,b.booking_code,b.call_session_id,b.quote_id,
    b.selected_option_id,b.confirmation_request_id,b.status,b.fare_vnd,q.pickup,q.dropoff,
    o.fare_basis,o.pricing_policy_version,q.booking_for,o.vehicle_category,o.route_metrics AS route,
    COALESCE(o.fare_breakdown->>'service_name',s.display_name) AS service_name,b.dispatch_mode,b.dispatch_snapshot,
    b.failure_code,b.created_at,b.updated_at,b.cancelled_at,
    CASE WHEN v.vehicle_ref IS NOT NULL THEN jsonb_build_object(
        'vehicle_category',v.vehicle_category,'vehicle_label',v.vehicle_label,'model_code',v.model_code,
        'plate_display',v.plate_display,'driver_display_name',v.driver_display_name,'measured',false
    ) END AS dispatch_fleet,
    CASE WHEN b.status='CONFIRMED' THEN COALESCE(b.confirmed_at,c.confirmed_at,b.created_at)
         + interval '180 seconds' END AS cancellation_deadline
    FROM bookings b JOIN quotes q ON b.quote_id=q.id JOIN quote_options o ON o.id=b.selected_option_id AND o.quote_id=b.quote_id
    JOIN service_types s ON s.id=o.service_type_id
    JOIN confirmation_requests c ON c.id=b.confirmation_request_id
    LEFT JOIN fleet_vehicles v ON v.vehicle_ref=COALESCE(b.fleet_vehicle_ref,
           CASE WHEN b.status='CANCELLED' THEN b.dispatch_snapshot->>'vehicle_ref' END)
           AND b.dispatch_snapshot->>'vehicle_ref'=v.vehicle_ref AND v.observed_at IS NULL
           AND v.vehicle_category=o.vehicle_category AND v.service_code=s.code
"""


def _public_booking(booking):
    booking["service_name"] = vehicle_service_label(booking["vehicle_category"], booking["service_name"])
    snapshot = booking["dispatch_snapshot"]
    vehicle = booking.pop("dispatch_fleet")
    if snapshot and not snapshot.get("vehicle_source"):
        if snapshot.get("driver_display_name") == "Simulated driver":
            snapshot["driver_display_name"] = None
        if snapshot.get("vehicle_label") in {"Simulated CAR", "Simulated MOTORBIKE"}:
            snapshot["vehicle_label"] = None
        if vehicle:
            for key, value in fleet.public_vehicle_details(vehicle).items():
                if snapshot.get(key) is None:
                    snapshot[key] = value
        if not snapshot.get("vehicle_label"):
            snapshot["vehicle_label"] = "Xe máy" if booking["vehicle_category"] == "MOTORBIKE" else "Ô tô"
    return booking


def get_booking(db, actor, booking_id):
    booking = row(db, _BOOKINGS + " WHERE b.id=%s", booking_id)
    if not booking:
        raise missing()
    get_call(db, actor, booking["call_session_id"])
    return _public_booking(booking)


def booking_map_route(db, actor, booking_id):
    """Compute ephemeral road geometry from an authorized durable booking."""
    booking = get_booking(db, actor, booking_id)
    call = get_call(db, actor, booking["call_session_id"])
    db.commit()
    mode = {"CAR": "DRIVE", "MOTORBIKE": "TWO_WHEELER"}.get(booking.get("vehicle_category"))
    if mode is None:
        raise GsmError(503, "PROVIDER_UNAVAILABLE", "Booking vehicle category is unavailable.")
    result = providers.route(booking["pickup"], booking["dropoff"], call["voice_mode"], mode)
    # Support assignment may have changed during provider network I/O.
    get_call(db, actor, booking["call_session_id"])
    if not result.geometry or not result.profile:
        raise GsmError(503, "PROVIDER_UNAVAILABLE", "Route geometry is unavailable.")
    return {"map_route": _map_route(result)}


def _map_route(result):
    return {
        "provider": result.metrics.provider,
        "profile": result.profile,
        "geometry": result.geometry,
        "expires_at": (now() + timedelta(minutes=5)).isoformat(),
        "warnings": result.warnings,
    }


def _approach_booking(db, actor, booking_id):
    booking = row(
        db,
        """SELECT b.id AS booking_id,b.call_session_id,b.status,b.fleet_vehicle_ref,
                  q.pickup,b.fleet_catalog_location,b.fleet_catalog_location IS NOT NULL AS frozen,
                  o.vehicle_category,v.lat,v.lng,v.observed_at IS NOT NULL AS measured
           FROM bookings b JOIN quotes q ON q.id=b.quote_id
           JOIN quote_options o ON o.id=b.selected_option_id AND o.quote_id=b.quote_id
           LEFT JOIN fleet_vehicles v ON v.vehicle_ref=b.fleet_vehicle_ref
               AND v.vehicle_category=o.vehicle_category AND v.observed_at IS NULL
               AND b.dispatch_snapshot->>'vehicle_ref'=v.vehicle_ref
           WHERE b.id=%s""",
        booking_id,
    )
    if not booking:
        raise missing()
    call = get_call(db, actor, booking["call_session_id"])
    return booking, call["voice_mode"]


def _map_location(value):
    try:
        return providers.Location.model_validate(value).model_dump()
    except ValidationError:
        return None


def _approach_view(booking):
    pickup = booking["pickup"]
    pickup_location = _map_location(pickup.get("location")) if isinstance(pickup, dict) else None
    vehicle = None
    source = None
    status = "BOOKING_INACTIVE"
    if booking["status"] == "CONFIRMED":
        status = "LOCATION_UNAVAILABLE"
        if booking["fleet_vehicle_ref"]:
            if booking["frozen"]:
                vehicle = _map_location(booking["fleet_catalog_location"])
                source = "CATALOG_SNAPSHOT"
            else:
                vehicle = fleet.catalog_location({**booking, "vehicle_ref": booking["fleet_vehicle_ref"]})
                source = "LEGACY_CATALOG"
        if vehicle and pickup_location:
            status = "AT_PICKUP" if vehicle == pickup_location else "ROUTE_UNAVAILABLE"
    return {
        "booking_id": booking["booking_id"], "status": status, "vehicle_location": vehicle,
        "pickup_location": pickup_location, "location_source": source if vehicle else None, "map_route": None,
    }


def booking_pickup_approach(db, actor, booking_id):
    """Route the frozen project catalog position to this booking's pickup without changing the booking."""
    booking, voice_mode = _approach_booking(db, actor, booking_id)
    view = _approach_view(booking)
    travel_mode = {"CAR": "DRIVE", "MOTORBIKE": "TWO_WHEELER"}.get(booking["vehicle_category"])
    if view["status"] != "ROUTE_UNAVAILABLE" or travel_mode is None:
        return view
    db.commit()
    try:
        route = providers.route({"location": view["vehicle_location"]}, {"location": view["pickup_location"]},
                                voice_mode, travel_mode)
    except GsmError:
        route = None
    latest, current_mode = _approach_booking(db, actor, booking_id)
    fresh = _approach_view(latest)
    if (fresh == view and latest["fleet_vehicle_ref"] == booking["fleet_vehicle_ref"]
            and latest["vehicle_category"] == booking["vehicle_category"] and current_mode == voice_mode
            and route and route.geometry and route.profile
            and route.metrics.provider == "VIETMAP" and route.metrics.travel_mode == travel_mode):
        fresh.update(status="READY", map_route=_map_route(route))
    return fresh


def cancellation_status(db, actor, booking_id):
    """Read the owner's booking and the server clock for a fresh countdown."""
    booking = get_booking(db, actor, booking_id)
    if booking["cancellation_deadline"] is not None:
        booking["cancellation_checked_at"] = now()
    return booking


def cancel_booking(db, actor, booking_id, received_at):
    """Cancel an explicitly confirmed customer request once, under the call lock."""
    require_role(actor, "CUSTOMER")
    ref = row(db, "SELECT call_session_id FROM bookings WHERE id=%s AND customer_id=%s", booking_id, actor["id"])
    if not ref:
        raise missing()
    call = get_call(db, actor, ref["call_session_id"], lock=True)
    current = row(db, "SELECT status,fleet_vehicle_ref FROM bookings WHERE id=%s FOR UPDATE", booking_id)
    booking = get_booking(db, actor, booking_id)
    if current["status"] == "CANCELLED":
        return booking
    deadline = booking["cancellation_deadline"]
    if current["status"] != "CONFIRMED" or deadline is None:
        raise GsmError(409, "BOOKING_NOT_CANCELLABLE", "This booking cannot be cancelled.", "RESYNC")
    if received_at >= deadline or received_at < deadline - timedelta(seconds=180):
        raise GsmError(409, "BOOKING_CANCELLATION_EXPIRED", "The cancellation window is closed.", "RESYNC")
    db.execute(
        """UPDATE bookings SET status='CANCELLED',cancelled_at=%s,updated_at=clock_timestamp(),
           fleet_vehicle_ref=NULL WHERE id=%s""",
        (received_at, booking_id),
    )
    if booking["dispatch_mode"] == "SIMULATED" and current["fleet_vehicle_ref"]:
        fleet.release_simulated(db, current["fleet_vehicle_ref"])
    result = get_booking(db, actor, booking_id)
    booking_event(db, call, result)
    return result


def list_bookings(db, actor, cursor, limit, status, booking_code=None):
    require_role(actor, "CUSTOMER")
    code = booking_code.upper() if booking_code is not None else None
    alternate = None
    if code and code.startswith("GSM-DEMO-"):
        alternate = "GSM-" + code.removeprefix("GSM-DEMO-")
    elif code and code.startswith("GSM-"):
        alternate = "GSM-DEMO-" + code.removeprefix("GSM-")
    entries = db.execute(
        _BOOKINGS
        + """ WHERE b.customer_id=%s AND (%s::booking_status IS NULL OR b.status=%s)
        AND (%s::text IS NULL OR b.booking_code=COALESCE((
                 SELECT exact.booking_code FROM bookings exact WHERE exact.customer_id=b.customer_id AND exact.booking_code=%s
             ),%s))
        AND (%s::uuid IS NULL OR (b.created_at,b.id) <
                 (SELECT created_at,id FROM bookings WHERE id=%s AND customer_id=%s))
        ORDER BY b.created_at DESC,b.id DESC LIMIT %s""",
        (actor["id"], status, status, code, code, alternate, cursor, cursor, actor["id"], limit + 1),
    ).fetchall()
    page = [_public_booking(booking) for booking in entries[:limit]]
    return {
        "items": page,
        "has_more": len(entries) > limit,
        "next_cursor": str(entries[limit - 1]["booking_id"]) if len(entries) > limit else None,
    }
