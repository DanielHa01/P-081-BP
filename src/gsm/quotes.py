"""Address candidates, route confirmation and versioned pricing."""

import math
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from src.config import get_settings
from src.gsm import calls, fleet, map_projection, operator_consent, providers, vietmap
from src.gsm.address_labels import distinguish_candidate_labels
from src.gsm.auth import CommittedCommandError, GsmError, _secret, missing, now, unavailable
from src.gsm.coverage import NATIONAL_REGION
from src.gsm.state import (
    check_revision,
    digest,
    emit_call_state,
    get_call,
    manual_input_allowed,
    public_call,
    require_mutable,
    require_role,
    row,
    save_call,
)
from src.gsm.voice_text import vehicle_service_label
from src.services.voice_booking.timing import span


def _no_booking(db, call):
    if row(
        db,
        """SELECT id FROM bookings WHERE call_session_id=%s
                  AND status IN ('PENDING_DISPATCH','CONFIRMED')""",
        call["id"],
    ):
        raise GsmError(409, "BOOKING_ALREADY_CREATED", "An active booking already exists.", "RECONCILE")


def invalidate_quote(db, call):
    db.execute("UPDATE quotes SET status='INVALIDATED' WHERE call_session_id=%s AND status='READY'", (call["id"],))
    db.execute(
        """UPDATE confirmation_requests SET status='INVALIDATED'
                  WHERE call_session_id=%s AND status='PENDING'""",
        (call["id"],),
    )
    call["state_snapshot"].update(current_quote_id=None, current_confirmation_request_id=None)


def _editable(db, actor, call_id, body, *, lock=False, trusted_voice=False, manual=True, read_only=False):
    call = get_call(db, actor, call_id, lock=lock)
    if not (read_only and actor["role"] == "CUSTOMER" and call["status"] == "HUMAN_ACTIVE"):
        require_mutable(call, actor)
    check_revision(call, body)
    _no_booking(db, call)
    if trusted_voice and (actor["role"] != "CUSTOMER" or call["status"] != "ACTIVE"):
        raise GsmError(409, "CALL_NOT_ACTIVE", "AI is paused for this call.")
    if manual and actor["role"] == "CUSTOMER" and not trusted_voice and not manual_input_allowed(call):
        raise GsmError(403, "MANUAL_INPUT_NOT_ALLOWED", "Manual entry is disabled.", "ENABLE_MANUAL_OR_HANDOFF")
    return call


@dataclass
class ProviderWork:
    stamp: tuple
    addresses: list | None = None
    routes: dict | None = None
    policies: list | None = None
    error: GsmError | None = None
    shared_fix: tuple[UUID, str] | None = None


_SUGGESTION_AUDIENCE = "gsm08-address-suggestion"


def _suggestion_scope(call, body):
    return digest([str(call["id"]), *_stamp(call), body["slot"], body["query"]])


def _suggestion_token(call, body, ref):
    return jwt.encode(
        {
            "aud": _SUGGESTION_AUDIENCE,
            "exp": now() + timedelta(minutes=5),
            "scope": _suggestion_scope(call, body),
            "ref": ref,
        },
        _secret(),
        algorithm="HS256",
    )


def _resolve_suggestion(call, body):
    try:
        claims = jwt.decode(
            body["suggestion_token"],
            _secret(),
            algorithms=["HS256"],
            audience=_SUGGESTION_AUDIENCE,
            options={"require": ["exp", "scope", "ref"]},
        )
    except jwt.PyJWTError:
        raise GsmError(409, "CANDIDATE_INVALID", "Search for the address again.", "CLARIFY") from None
    if claims["scope"] != _suggestion_scope(call, body) or not isinstance(claims["ref"], str):
        raise GsmError(409, "CANDIDATE_INVALID", "Search for the address again.", "CLARIFY")
    address = vietmap.resolve(claims["ref"], body["query"])
    providers.require_service_location(address["location"])
    return [address]


def _search_focus(call, body):
    state = call["state_snapshot"]
    chosen = state["route"]["pickup"]
    location = chosen.get("location") if chosen else None
    is_self = state.get("booking_for", "SELF") == "SELF"
    if location and (body["slot"] == "DROPOFF" or (is_self and chosen.get("source") == "DEVICE_LOCATION")):
        if providers.in_bounds(location):
            return location
    if not is_self:
        return None
    candidates = state["candidate_sets"]["pickup"]
    if candidates and datetime.fromisoformat(candidates["expires_at"]) > now():
        for item in candidates["candidates"]:
            address = item["address"]
            if address.get("source") == "DEVICE_LOCATION" and address.get("location") and providers.in_bounds(address["location"]):
                return address["location"]
    return None


def _uses_vietmap(call):
    return call["voice_mode"] != "MOCK" and get_settings().gsm_map_provider == "VIETMAP"


def _stamp(call):
    return call["context_revision"], call["status"], call["audio_epoch"]


def _voice_quote_pointer_error(call, body):
    if call["state_snapshot"]["current_quote_id"] != body["expected_current_quote_id"]:
        return GsmError(409, "QUOTE_SUPERSEDED", "The current quote changed while preparing this voice quote.", "RESYNC")
    return None


def _pricing_policies(db):
    return db.execute(
        """SELECT DISTINCT ON (s.sort_order,s.id) p.*,s.sort_order,s.display_name,s.code,
           s.vehicle_category,s.travel_mode FROM pricing_policies p
           JOIN service_types s ON s.id=p.service_type_id WHERE s.enabled AND p.is_active
           AND p.region_code=%s AND p.basis='PROJECT_DEMO' AND p.effective_at<=now()
           AND (p.expires_at IS NULL OR p.expires_at>now())
           ORDER BY s.sort_order,s.id,p.effective_at DESC,p.id""",
        (get_settings().gsm_service_region,),
    ).fetchall()


def _fare_amount(policy, result):
    try:
        return providers.FareRules.model_validate(policy["rules"]).fare(result.metrics.distance_m)
    except (ValidationError, ValueError):
        raise unavailable() from None


def estimate_fares(db, call, pickup, dropoff, vehicle):
    """Calculate indicative fares without creating a booking quote or checking fleet capacity."""
    policies = [p for p in _pricing_policies(db) if vehicle is None or p["vehicle_category"] == vehicle]
    if not policies:
        raise unavailable()
    db.commit()
    routes = _quote_routes({"pickup": pickup, "dropoff": dropoff}, call["voice_mode"], policies, True)
    options = [
        {"service_name": policy["display_name"], "vehicle_category": policy["vehicle_category"],
         "fare_basis": policy["basis"], "fare_vnd": _fare_amount(policy, routes[policy["travel_mode"]])}
        for policy in policies if not isinstance(routes[policy["travel_mode"]], GsmError)
    ]
    if not options:
        raise next(iter(routes.values()))
    return options[:3]


def _quote_routes(route, voice_mode, policies, trusted_voice):
    modes = list(dict.fromkeys(policy["travel_mode"] for policy in policies))

    def fetch(mode):
        try:
            timing = span("graph.map.route", two_wheeler=mode == "TWO_WHEELER") if trusted_voice else nullcontext()
            with timing:
                return providers.route(route["pickup"], route["dropoff"], voice_mode, mode)
        except GsmError as error:
            return error

    if voice_mode == "MOCK" or len(modes) < 2:
        return {mode: fetch(mode) for mode in modes}
    # Only provider I/O crosses threads. Preserve the turn trace and the policy order.
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = {mode: pool.submit(copy_context().run, fetch, mode) for mode in modes}
        return {mode: future.result() for mode, future in pending.items()}


def _device_pickup_allowed(call, actor):
    require_role(actor, "CUSTOMER")
    if call["status"] != "ACTIVE" or call["state_snapshot"].get("booking_for", "SELF") != "SELF":
        raise GsmError(409, "DEVICE_LOCATION_NOT_ALLOWED", "Use text search for this booking.", "CLARIFY")


def _location(call, body):
    if call["state_snapshot"].get("booking_for", "SELF") != "SELF":
        raise GsmError(409, "DEVICE_LOCATION_NOT_ALLOWED", "Use text search for this booking.", "CLARIFY")
    cfg = get_settings()
    try:
        point = providers.Location.model_validate(body["location"]).model_dump()
        accuracy = body["accuracy_m"]
        age = (now() - datetime.fromisoformat(body["observed_at"].replace("Z", "+00:00"))).total_seconds()
    except (ValueError, TypeError, ValidationError):
        raise GsmError(422, "LOCATION_INVALID", "Invalid device position.", "CLARIFY") from None
    if not math.isfinite(accuracy) or not 0 <= accuracy <= cfg.gsm_location_max_accuracy_m:
        reason = "LOW_ACCURACY"
    elif not -cfg.gsm_location_future_skew_s <= age <= cfg.gsm_location_max_age_s:
        reason = "STALE_POSITION"
    else:
        if cfg.gsm_service_region != NATIONAL_REGION and not providers.in_bounds(point):
            reason = "OUTSIDE_SERVICE_AREA"
        else:
            providers.require_service_location(point)
            return point
    error = GsmError(422, "LOCATION_INVALID", "Find the pickup by text search.", "CLARIFY")
    error.data["details"] = [{"field": "location", "reason": reason}]
    raise error


def _shared_pickup(db, actor, call, body):
    handoff = calls.assigned_pickup_handoff(db, actor, call)
    fix = handoff["shared_location"]
    if not fix:
        raise GsmError(409, "STALE_CONTEXT", "The customer has not shared a current position.", "RESYNC")
    current = _shared_pickup_body(fix)
    try:
        requested_at = datetime.fromisoformat(body["observed_at"].upper().replace("Z", "+00:00"))
    except ValueError:
        raise GsmError(422, "LOCATION_INVALID", "Invalid device position.", "CLARIFY") from None
    if (body["location"] != current["location"] or body["accuracy_m"] != current["accuracy_m"]
            or requested_at != datetime.fromisoformat(current["observed_at"])):
        raise GsmError(409, "STALE_CONTEXT", "The customer's latest shared position changed.", "RESYNC")
    return _location(call, current), (handoff["id"], fix["share_id"])


def _shared_pickup_body(fix):
    observed = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=fix["measured_at_ms"])
    return {
        "location": {"lat": fix["lat"], "lng": fix["lng"]},
        "accuracy_m": fix["accuracy_m"],
        "observed_at": observed.isoformat(),
    }


def prepare(db, actor: dict, call_id, body: dict, kind: str, *, trusted_voice: bool = False) -> ProviderWork:
    """Read an authorized revision, end read transaction, then perform bounded I/O.

    Invoke before the idempotency transaction. Every write rechecks the stamp
    under the call lock; handoff/end/edit during I/O makes this result stale.
    """
    operator_pickup = kind == "location" and actor["role"] == "OPERATOR"
    call = _editable(
        db, actor, call_id, body, lock=operator_pickup, trusted_voice=trusted_voice,
        manual=kind != "quote" and (kind != "location" or operator_pickup), read_only=kind == "preview"
    )
    work = ProviderWork(_stamp(call))
    if operator_pickup:
        point, work.shared_fix = _shared_pickup(db, actor, call, body)
    elif kind == "location":
        _device_pickup_allowed(call, actor)
        point = _location(call, body)
    if kind == "quote":
        if trusted_voice and (error := _voice_quote_pointer_error(call, body)):
            # The idempotency transaction may still replay a concurrent call with the same key.
            work.error = error
            return work
        route = call["state_snapshot"]["route"]
        if not route["confirmed"] or route["confirmed_context_revision"] != call["context_revision"]:
            raise GsmError(409, "ROUTE_NOT_CONFIRMED", "Confirm both addresses first.", "CLARIFY")
        for slot in ("pickup", "dropoff"):
            providers.require_service_location((route.get(slot) or {}).get("location"))
        work.policies = _pricing_policies(db)
        if not work.policies:
            raise unavailable()
    # Explicit MOCK services perform no external I/O. Keep their caller's
    # transaction atomic (notably the opt-in synthetic seed_history command).
    if call["voice_mode"] != "MOCK" or kind == "location":
        db.commit()
    if kind == "quote":
        work.routes = _quote_routes(route, call["voice_mode"], work.policies, trusted_voice)
    else:
        try:
            if kind == "location":
                # Device location always uses the live provider, even for test/demo calls.
                work.addresses = providers.reverse(point)
                if operator_pickup:
                    work.addresses = [{**address, "location": point, "source": "DEVICE_LOCATION"} for address in work.addresses]
            elif kind == "preview" and _uses_vietmap(call):
                work.addresses = [
                    {
                        "label": item["label"],
                        "place_ref": item["place_ref"],
                        "resolve_token": _suggestion_token(call, body, item["ref"]),
                    }
                    for item in vietmap.suggest(body["query"], focus=_search_focus(call, body))
                ]
            elif kind == "search" and body.get("suggestion_token") and _uses_vietmap(call):
                work.addresses = _resolve_suggestion(call, body)
            elif trusted_voice:
                with span("graph.map.search"):
                    work.addresses = providers.geocode(
                        body["query"], call["voice_mode"], require_relevance=True, focus=_search_focus(call, body),
                        trusted_voice=True,
                    )
            else:
                work.addresses = providers.geocode(body["query"], call["voice_mode"], focus=_search_focus(call, body))
        except GsmError as error:
            work.error = error
    return work


def _recheck(db, actor, call_id, body, work, *, trusted_voice=False, manual=True, read_only=False):
    call = _editable(db, actor, call_id, body, lock=True, trusted_voice=trusted_voice, manual=manual, read_only=read_only)
    if _stamp(call) != work.stamp:
        raise GsmError(409, "STALE_CONTEXT", "Call changed while resolving the provider request.")
    return call


def preview_address(db, actor, call_id, body):
    """Suggest addresses without changing the current candidate sets or revision."""
    work = prepare(db, actor, call_id, body, "preview")
    call = _recheck(db, actor, call_id, body, work, read_only=True)
    if work.error:
        raise work.error
    if _uses_vietmap(call):
        return {"suggestions": distinguish_candidate_labels(work.addresses)}
    suggestions = [{"label": a["display_address"], "place_ref": a["place_ref"]} for a in work.addresses]
    return {"suggestions": distinguish_candidate_labels(suggestions)}


def _current_candidate(state, slot, candidate_id):
    return _candidate_from_set(state["candidate_sets"][slot], candidate_id)


def _candidate_from_set(choices, candidate_id):
    if choices and datetime.fromisoformat(choices["expires_at"]) > now():
        return next((item for item in choices["candidates"] if item["candidate_id"] == candidate_id), None)
    return None


def selected_route_candidate(state, slot):
    """Resolve a saved route draft to its unique, unexpired candidate."""
    draft = state['route'].get(slot)
    choices = state['candidate_sets'].get(slot)
    expires = choices.get('expires_at') if choices else None
    if not isinstance(draft, dict) or not expires or datetime.fromisoformat(expires) <= now():
        return None
    if slot == 'pickup' and draft.get('source') == 'DEVICE_LOCATION' and state.get('booking_for', 'SELF') != 'SELF':
        return None
    matches = [item for item in choices['candidates'] if item.get('address') == draft]
    return matches[0] if len(matches) == 1 else None


def route_opening_kind(state):
    """Project authoritative route state to a fixed opening without passing addresses to the worker."""
    pickup = selected_route_candidate(state, 'pickup')
    dropoff = selected_route_candidate(state, 'dropoff')
    if state['route'].get('confirmed') or (pickup and dropoff):
        return 'BOTH'
    if pickup:
        return 'DEVICE_PICKUP' if pickup['address'].get('source') == 'DEVICE_LOCATION' else 'PICKUP'
    return 'DROPOFF' if dropoff else 'EMPTY'


def device_pickup_needs_dropoff(state):
    """Whether the saved GPS pickup is still usable for a destination-only prompt."""
    return route_opening_kind(state) == 'DEVICE_PICKUP'


def _shared_pickup_selection(db, actor, call, candidate_id):
    pending = call["state_snapshot"]["internal"].get("operator_shared_pickup")
    if not pending:
        return None, None
    receipt = row(
        db,
        """SELECT response_body->'data' AS result FROM idempotency_records
           WHERE id=%s AND actor_id=%s AND operation='SUGGEST_PICKUP_LOCATION' AND status='SUCCEEDED'""",
        pending["receipt_id"], actor["id"],
    )
    choices = receipt["result"] if receipt else None
    if not choices or choices["context_revision"] != call["context_revision"]:
        return None, None
    candidate = _candidate_from_set(choices, candidate_id)
    if candidate:
        fix = calls.assigned_pickup_handoff(db, actor, call)["shared_location"]
        if not fix or fix["share_id"] != pending["share_id"]:
            raise GsmError(409, "STALE_CONTEXT", "The customer's latest shared position changed.", "RESYNC")
        _location(call, _shared_pickup_body(fix))
    return candidate, choices


def update_route_draft(db, actor, call_id, body):
    """Apply the selected address or reverse the draft without confirming the route."""
    if body.get("swap") or body.get("clear"):
        require_role(actor, "CUSTOMER")
    call = _editable(db, actor, call_id, body, lock=True, manual=bool(body.get("swap") or body.get("clear")))
    state = call["state_snapshot"]
    route, sets = state["route"], state["candidate_sets"]
    device_pickup = False
    if body.get("swap"):
        for address in (route["pickup"], route["dropoff"]):
            if address:
                providers.require_service_location(address["location"])
        route["pickup"], route["dropoff"] = route["dropoff"], route["pickup"]
        sets["pickup"], sets["dropoff"] = sets["dropoff"], sets["pickup"]
    elif body.get("clear"):
        slot = body["slot"].lower()
        if route[slot] is None and sets[slot] is None:
            return {"call_session_id": call["id"], "context_revision": call["context_revision"]}
        route[slot] = None
        sets[slot] = None
    else:
        slot = body["slot"].lower()
        candidate = _current_candidate(state, slot, body["candidate_id"])
        if not candidate and actor["role"] == "OPERATOR" and slot == "pickup":
            candidate, choices = _shared_pickup_selection(db, actor, call, body["candidate_id"])
            if candidate:
                sets[slot] = {key: choices[key] for key in ("candidate_set_id", "expires_at", "candidates")}
                state["internal"].pop("operator_shared_pickup", None)
        if not candidate:
            raise GsmError(409, "CANDIDATE_INVALID", "Select a current address candidate.", "CLARIFY")
        device_pickup = candidate["address"].get("source") == "DEVICE_LOCATION"
        if device_pickup and actor["role"] == "CUSTOMER":
            _device_pickup_allowed(call, actor)
        providers.require_service_location(candidate["address"]["location"])
        route[slot] = candidate["address"]
        if actor["role"] == "OPERATOR":
            sets[slot]["candidates"] = [candidate]
        elif device_pickup and slot == "pickup":
            # A repeated GPS lookup can return the same address under two IDs.
            # Keep the chosen ID distinguishable from stale duplicate pins.
            sets[slot]["candidates"] = [item for item in sets[slot]["candidates"]
                                        if item is candidate or item["address"] != candidate["address"]]
    invalidate_quote(db, call)
    route.update(confirmed=False, confirmed_context_revision=None)
    state["workflow_state"] = "CONFIRMING_ROUTE" if route["pickup"] and route["dropoff"] else "COLLECTING_ROUTE"
    state["internal"]["last_route_presentation_event_id"] = None
    call["context_revision"] += 1
    save_call(db, call)
    if device_pickup or actor["role"] == "OPERATOR":
        emit_call_state(db, call)
    return {"call_session_id": call["id"], "context_revision": call["context_revision"]}


def preview_route(db, actor, call_id, body):
    """Return ephemeral road geometry for the current authorized draft."""
    call = _editable(db, actor, call_id, body, manual=False, read_only=True)
    state = call["state_snapshot"]
    points = []
    for slot in ("pickup", "dropoff"):
        if candidate_id := body.get(f"{slot}_candidate_id"):
            candidate = _current_candidate(state, slot, candidate_id)
            points.append(candidate["address"] if candidate else None)
        else:
            points.append(state["route"][slot])
    if not all(points):
        raise GsmError(422, "CANDIDATE_INVALID", "Select both addresses before previewing.", "CLARIFY")
    stamp = _stamp(call)
    db.commit()
    vehicle = body["vehicle_category"]
    result = providers.route(*points, call["voice_mode"], "DRIVE" if vehicle == "CAR" else "TWO_WHEELER")
    _recheck(db, actor, call_id, body, ProviderWork(stamp), manual=False, read_only=True)
    if not result.geometry or not result.profile:
        raise GsmError(503, "PROVIDER_UNAVAILABLE", "Route geometry is unavailable.")
    return {
        "call_session_id": call["id"],
        "context_revision": call["context_revision"],
        "vehicle_category": vehicle,
        "route": result.metrics.model_dump(),
        "map_route": {
            "provider": result.metrics.provider,
            "profile": result.profile,
            "geometry": result.geometry,
            "expires_at": (now() + timedelta(minutes=5)).isoformat(),
            "warnings": result.warnings,
        },
    }


def search_address(db, actor, call_id, body, *, trusted_voice=False, receipt_id=None, prepared=None):
    work = prepared or prepare(db, actor, call_id, body, "search", trusted_voice=trusted_voice)
    call = _recheck(db, actor, call_id, body, work, trusted_voice=trusted_voice)
    return _store_candidates(db, call, body, work, receipt_id, notify=actor["role"] == "OPERATOR")


def store_verified_voice_addresses(db, actor, call_id, revision, updates, receipt_id, *,
                                   booking_for=None, selections=None):
    """Save verified VietMap candidates and selections without confirming the route."""
    call = _editable(db, actor, call_id, {"expected_context_revision": revision}, lock=True, trusted_voice=True)
    if call["voice_mode"] != "LIVE" or not _uses_vietmap(call):
        raise GsmError(409, "STALE_CONTEXT", "The map configuration changed.", "RESYNC")
    if booking_for is not None:
        _update_booking_for(db, call, booking_for)
    for slot, addresses in updates.items():
        _store_candidates(db, call, {"slot": slot.upper()}, ProviderWork(_stamp(call), addresses=addresses), None)
    if selections:
        state = call["state_snapshot"]
        route = state["route"]
        for slot, candidate_id in selections.items():
            candidate = _current_candidate(state, slot, candidate_id)
            if not candidate:
                raise GsmError(409, "CANDIDATE_INVALID", "Select a current address candidate.", "CLARIFY")
            route[slot] = candidate["address"]
        invalidate_quote(db, call)
        route.update(confirmed=False, confirmed_context_revision=None)
        state["workflow_state"] = "CONFIRMING_ROUTE" if route["pickup"] and route["dropoff"] else "COLLECTING_ROUTE"
        state["internal"]["last_route_presentation_event_id"] = None
        call["context_revision"] += 1
        save_call(db, call)
    emit_call_state(db, call)
    _trace(db, call, receipt_id, "address.search", {"slots": sorted(updates), "selected_slots": sorted(selections or {})},
           {"counts": {slot: len(addresses) for slot, addresses in updates.items()}})
    return {"context_revision": call["context_revision"]}


def suggest_location(db, actor: dict, call_id, body: dict, *, receipt_id, prepared: ProviderWork | None = None) -> dict:
    """Store an authorized pickup suggestion without confirming the route."""
    work = prepared or prepare(db, actor, call_id, body, "location")
    call = _recheck(db, actor, call_id, body, work, manual=actor["role"] == "OPERATOR")
    if actor["role"] == "OPERATOR":
        _, shared_fix = _shared_pickup(db, actor, call, body)
        if work.shared_fix != shared_fix:
            raise GsmError(409, "STALE_CONTEXT", "The customer's latest shared position changed.", "RESYNC")
        if work.error:
            raise work.error
        candidate_set = _candidate_set(distinguish_candidate_labels(_candidates(work.addresses)))
        call["state_snapshot"]["internal"]["operator_shared_pickup"] = {
            "receipt_id": str(receipt_id), "share_id": shared_fix[1],
        }
        save_call(db, call)
        return {"call_session_id": call["id"], "context_revision": call["context_revision"], "slot": "PICKUP", **candidate_set}
    _device_pickup_allowed(call, actor)
    _location(call, body)
    if work.error:
        raise work.error
    return _store_candidates(db, call, {**body, "slot": "PICKUP"}, work, None, keep_selected=True)


def update_context(db, actor: dict, call_id, body: dict, *, trusted_voice: bool = False) -> dict:
    """Change SELF/OTHER atomically, resetting the draft only on a real change."""
    call = _editable(db, actor, call_id, body, lock=True, trusted_voice=trusted_voice)
    revision = call["context_revision"]
    _update_booking_for(db, call, body["booking_for"])
    if actor["role"] == "OPERATOR" and call["context_revision"] != revision:
        emit_call_state(db, call)
    return public_call(db, call)


def _update_booking_for(db, call, booking_for):
    state = call["state_snapshot"]
    if state.get("booking_for", "SELF") != booking_for:
        state["booking_for"] = booking_for
        _clear_route_draft(db, call)


def _clear_route_draft(db, call):
    state = call["state_snapshot"]
    invalidate_quote(db, call)
    call["context_revision"] += 1
    state.update(
        workflow_state="COLLECTING_ROUTE",
        route={"pickup": None, "dropoff": None, "confirmed": False, "confirmed_context_revision": None},
        candidate_sets={"pickup": None, "dropoff": None},
    )
    state["internal"]["last_route_presentation_event_id"] = None
    save_call(db, call)


def reset_voice_draft(db, actor, call_id, revision: int, epoch: int) -> dict:
    """Clear a draft and invalidate its offers under the active voice call's row lock."""
    call = _editable(db, actor, call_id, {"expected_context_revision": revision},
                     lock=True, trusted_voice=True, manual=False)
    if call["audio_epoch"] != epoch:
        raise GsmError(409, "CALL_NOT_ACTIVE", "This voice turn no longer owns the conversation.")
    if call["state_snapshot"]["current_booking_id"]:
        raise GsmError(409, "BOOKING_ALREADY_CREATED", "A booking already belongs to this call.", "RECONCILE")
    _clear_route_draft(db, call)
    emit_call_state(db, call)
    return {"context_revision": call["context_revision"]}


def _store_candidates(db, call, body, work, receipt_id, *, keep_selected=False, notify=False):
    if work.error and work.error.data["code"] in {"OUTSIDE_VIETNAM", "LOCATION_UNVERIFIED", "ADDRESS_NUMBER_UNVERIFIED"}:
        raise work.error
    state = call["state_snapshot"]
    slot = body["slot"].lower()
    had_route = state["candidate_sets"][slot] is not None or state["route"][slot] is not None
    invalidate_quote(db, call)
    call["context_revision"] += 1
    selected = state["route"][slot] if keep_selected else None
    previous = state["candidate_sets"][slot]
    state["route"].update({slot: selected, "confirmed": False, "confirmed_context_revision": None})
    state["candidate_sets"][slot] = None
    state["workflow_state"] = "COLLECTING_ROUTE"
    if work.error:
        error = work.error
        if not had_route or receipt_id is None:
            raise error
        save_call(db, call)
        if notify:
            emit_call_state(db, call)
        _trace(db, call, receipt_id, "address.search", {"slot": body["slot"]}, None, error.data["code"])
        raise CommittedCommandError(
            error.status,
            error.data["code"],
            "Address could not be resolved. Refresh the call before retrying.",
            "CONTACT_SUPPORT" if error.data["code"] == "PROVIDER_NOT_CONFIGURED" else "REFRESH_SESSION",
        ) from None
    candidates = _candidates(work.addresses)
    retained = (
        next((item for item in previous["candidates"] if item["address"] == selected), None)
        if selected and previous
        else None
    )
    if retained:
        candidates = distinguish_candidate_labels([*candidates[:4], retained])
    else:
        candidates = distinguish_candidate_labels(candidates)
    candidate_set = _candidate_set(candidates)
    state["candidate_sets"][slot] = candidate_set
    returned = candidates[:-1] if retained else candidates
    state["workflow_state"] = "CONFIRMING_ROUTE" if returned else "COLLECTING_ROUTE"
    save_call(db, call)
    if notify:
        emit_call_state(db, call)
    _trace(db, call, receipt_id, "address.search", {"slot": body["slot"]}, {"count": len(returned)})
    return {
        "call_session_id": call["id"],
        "context_revision": call["context_revision"],
        "slot": body["slot"],
        **candidate_set,
        "candidates": returned,
    }


def _candidates(addresses):
    return [
        {"candidate_id": str(uuid4()), "address": address, "label": address["display_address"]}
        for address in addresses
    ]


def _candidate_set(candidates):
    return {
        "candidate_set_id": str(uuid4()),
        "expires_at": (now() + timedelta(minutes=5)).isoformat(),
        "candidates": candidates,
    }


def confirm_route(db, actor, call_id, body, *, proof=None):
    require_role(actor, "CUSTOMER")
    call = get_call(db, actor, call_id, lock=True)
    require_mutable(call, actor)
    check_revision(call, body)
    _no_booking(db, call)
    state = call["state_snapshot"]
    addresses, chosen = {}, {}
    for slot in ("pickup", "dropoff"):
        candidate_id = body.get(f"{slot}_candidate_id")
        if candidate_id is None and proof is None and state["route"][slot]:
            addresses[slot] = state["route"][slot]
            continue
        candidate = _current_candidate(state, slot, candidate_id)
        if not candidate:
            raise GsmError(409, "CANDIDATE_INVALID", "Select a current candidate for each address.", "CLARIFY")
        addresses[slot] = candidate["address"]
        chosen[slot] = candidate
    if proof:
        proof(db, call)
    # Keep the selected candidate in each slot so one end can be edited later.
    for slot, candidate in chosen.items():
        state["candidate_sets"][slot]["candidates"] = [candidate]
    _commit_route(db, call, addresses)
    return public_call(db, call)


def confirm_assisted_route(db, call, handoff, body):
    """Confirm the server-selected draft after the assigned operator hears consent."""
    check_revision(call, body)
    _no_booking(db, call)
    route = call["state_snapshot"]["route"]
    addresses = {slot: route[slot] for slot in ("pickup", "dropoff")}
    if not all(addresses.values()):
        raise GsmError(409, "CANDIDATE_INVALID", "Select a current candidate for each address.", "CLARIFY")
    if not route["confirmed"] or route["confirmed_context_revision"] != call["context_revision"]:
        _commit_route(db, call, addresses)
    if operator_consent.current_route_revision(db, call, handoff) is None:
        operator_consent.record(db, call, handoff, route=operator_consent.route_snapshot(call))
        emit_call_state(db, call)
    return public_call(db, call)


def _commit_route(db, call, addresses):
    for address in addresses.values():
        providers.require_service_location(address["location"])
    state = call["state_snapshot"]
    invalidate_quote(db, call)
    call["context_revision"] += 1
    state["route"] = {**addresses, "confirmed": True, "confirmed_context_revision": call["context_revision"]}
    state["workflow_state"] = "QUOTING"
    save_call(db, call)


def _quote_data(db, quote, *, with_map=False):
    options = db.execute(
        """SELECT o.id AS option_id,s.code AS service_type_code,s.display_name AS service_name,
           o.fare_vnd,o.eta_s,o.vehicle_ready,o.rank,o.pricing_policy_version,o.fare_basis,
           o.fare_breakdown,o.vehicle_category,o.route_metrics AS route
           FROM quote_options o JOIN service_types s ON o.service_type_id=s.id
           WHERE o.quote_id=%s ORDER BY o.rank""",
        (quote["id"],),
    ).fetchall()
    for option in options:
        option.update(option.pop("fare_breakdown"))
        option["service_name"] = vehicle_service_label(option["vehicle_category"], option["service_name"])
        option["map_route"] = (
            map_projection.get(option["option_id"]) if with_map and quote["status"] == "READY" else None
        )
    data = {
        "quote_id": quote["id"],
        "call_session_id": quote["call_session_id"],
        "context_revision": quote["context_revision"],
        "status": "EXPIRED" if quote["status"] == "READY" and quote["expires_at"] <= now() else quote["status"],
        "pickup": quote["pickup"],
        "dropoff": quote["dropoff"],
        "distance_m": quote["distance_m"],
        "duration_s": quote["duration_s"],
        "options": options,
        "data_origin": "SIMULATED",
        "booking_for": quote["booking_for"],
        "created_at": quote["created_at"],
        "expires_at": quote["expires_at"],
    }
    if quote["availability"] is not None:
        data["availability"] = quote["availability"]
    return data


MAX_OPTIONS = 4  # OpenAPI QuoteResult.options maxItems


def _ready_options(db, work, pickup=None):
    availability, ready, errors = [], [], []
    has_route = False
    for category, mode in [("CAR", "DRIVE"), ("MOTORBIKE", "TWO_WHEELER")]:
        result = work.routes.get(mode)
        policies = [p for p in work.policies if p["vehicle_category"] == category]
        if not policies:
            # prepare does not request routing for a category that is not offered.
            status = "NO_VEHICLE"
        elif result is None:
            status = "PROVIDER_UNAVAILABLE"
        elif isinstance(result, GsmError):
            status = (
                "NO_ROUTE" if result.data["code"] in {"NO_ROUTE", "OUTSIDE_SERVICE_AREA"} else "PROVIDER_UNAVAILABLE"
            )
            errors.append(result)
        else:
            has_route = True
            # Each seat class (service) needs its own vehicle; the category is READY if any class is.
            status = "NO_VEHICLE"
            for policy in policies:
                vehicle = fleet.candidate(db, result.metrics.distance_m, policy["code"], pickup)
                if vehicle:
                    status = "READY"
                    ready.append((policy, result, vehicle))
        availability.append({"vehicle_category": category, "status": status})
    if not ready:
        # Outage must never be reported as lack of vehicles.
        if any(a["status"] == "PROVIDER_UNAVAILABLE" for a in availability):
            raise next((e for e in errors if e.status == 503), unavailable())
        if not has_route and any(a["status"] == "NO_ROUTE" for a in availability):
            raise GsmError(422, "NO_ROUTE", "No route for the selected journey.", "CLARIFY")
        raise GsmError(409, "NO_VEHICLE", "No available vehicle can serve the route.", "RETURN_TO_CALL")
    # At least one option for every READY category, at most MAX_OPTIONS in total.
    selected, seen = [], set()
    ready.sort(key=lambda item: (item[0]["sort_order"], str(item[0]["service_type_id"])))
    for item in ready:
        category = item[0]["vehicle_category"]
        if category not in seen:
            selected.append(item)
            seen.add(category)
    selected.extend(item for item in ready if item not in selected)
    selected = selected[:MAX_OPTIONS]
    selected.sort(key=lambda item: (item[0]["sort_order"], str(item[0]["service_type_id"])))
    return selected, availability


def create_quote(db, actor, call_id, body, *, receipt_id=None, prepared=None, trusted_voice=False):
    work = prepared or prepare(db, actor, call_id, body, "quote", trusted_voice=trusted_voice)
    call = _recheck(db, actor, call_id, body, work, trusted_voice=trusted_voice, manual=False)
    if work.error:
        raise work.error
    if trusted_voice and (error := _voice_quote_pointer_error(call, body)):
        raise error
    state = call["state_snapshot"]
    route = state["route"]
    selected, availability = _ready_options(db, work, route.get("pickup"))
    amounts = [_fare_amount(policy, result) for policy, result, _feasibility in selected]
    invalidate_quote(db, call)
    metrics = selected[0][1].metrics
    quote = row(
        db,
        """INSERT INTO quotes (id,call_session_id,customer_id,context_revision,pickup,dropoff,
               distance_m,duration_s,expires_at,booking_for,availability)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        uuid4(),
        call_id,
        call["customer_id"],
        call["context_revision"],
        Jsonb(route["pickup"]),
        Jsonb(route["dropoff"]),
        metrics.distance_m,
        metrics.duration_s,
        now() + timedelta(minutes=5),
        state.get("booking_for", "SELF"),
        Jsonb(availability),
    )
    for rank, ((policy, result, feasibility), amount) in enumerate(zip(selected, amounts), 1):
        option_id = uuid4()
        db.execute(
            """INSERT INTO quote_options (id,quote_id,service_type_id,pricing_policy_id,rank,
               fare_vnd,eta_s,vehicle_ready,fare_basis,pricing_policy_version,fare_breakdown,
               vehicle_category,route_metrics) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                option_id,
                quote["id"],
                policy["service_type_id"],
                policy["id"],
                rank,
                amount,
                feasibility["eta_s"],
                True,
                policy["basis"],
                policy["version"],
                Jsonb(
                    {
                        "service_name": policy["display_name"],
                        "service_type_code": policy["code"],
                        "included_fee_labels": ["Base fare", "Road distance"],
                        "excluded_or_unknown_fee_labels": ["Tolls"],
                    }
                ),
                policy["vehicle_category"],
                Jsonb(result.metrics.model_dump()),
            ),
        )
        map_projection.put(option_id, result, quote["expires_at"])
    state.update(current_quote_id=str(quote["id"]), workflow_state="PRESENTING_OPTIONS")
    save_call(db, call)
    if trusted_voice:
        emit_call_state(db, call)
    _trace(
        db,
        call,
        receipt_id,
        "quote.calculate",
        {"provider_mode": call["voice_mode"]},
        {
            "categories": [p[0]["vehicle_category"] for p in selected],
            "policy_versions": [p[0]["version"] for p in selected],
        },
    )
    # The durable creation response/replay has map_route=null. Authorized GET
    # supplies an optional transient projection without another provider request.
    return _quote_data(db, quote)


def _trace(db, call, receipt_id, tool, request, result, error_code=None):
    if receipt_id is None:
        return
    db.execute(
        """INSERT INTO agent_tool_calls (id,call_session_id,logical_operation_id,idempotency_record_id,
           tool_name,effect,status,context_revision,audio_epoch,request_redacted,result_redacted,error_code,finished_at)
           VALUES (%s,%s,%s,%s,%s,'MUTATING',%s,%s,%s,%s,%s,%s,now())""",
        (
            uuid4(),
            call["id"],
            receipt_id,
            receipt_id,
            tool,
            "FAILED" if error_code else "SUCCEEDED",
            call["context_revision"],
            call["audio_epoch"],
            Jsonb(request),
            Jsonb(result) if result else None,
            error_code,
        ),
    )


def get_quote(db, actor, quote_id):
    quote = row(db, "SELECT * FROM quotes WHERE id=%s", quote_id)
    if not quote:
        raise missing()
    get_call(db, actor, quote["call_session_id"])
    return _quote_data(db, quote, with_map=True)


def rebook(db, actor, booking_id, body):
    require_role(actor, "CUSTOMER")
    booking = row(
        db,
        """SELECT q.pickup,q.dropoff,q.booking_for FROM bookings b JOIN quotes q ON q.id=b.quote_id
                         WHERE b.id=%s AND b.customer_id=%s""",
        booking_id,
        actor["id"],
    )
    if not booking:
        raise missing()
    call = get_call(db, actor, body["call_session_id"], lock=True)
    require_mutable(call, actor)
    check_revision(call, body)
    _no_booking(db, call)
    booking_for = booking.pop("booking_for")
    if call["voice_mode"] == "LIVE" and any(address["provider"] == "GSM08_MOCK" for address in booking.values()):
        raise GsmError(409, "REBOOK_REQUIRES_REAL_ADDRESS", "Resolve both addresses from a live provider.", "CLARIFY")
    for address in booking.values():
        providers.require_service_location(address["location"])
    invalidate_quote(db, call)
    call["context_revision"] += 1
    state = call["state_snapshot"]
    state.update(
        intent="BOOK_RIDE",
        booking_for=booking_for,
        workflow_state="CONFIRMING_ROUTE",
        route={**booking, "confirmed": False, "confirmed_context_revision": None},
    )
    for slot, address in booking.items():
        address["source"] = "REBOOK"
        state["candidate_sets"][slot] = jsonable_encoder(
            {
                "candidate_set_id": uuid4(),
                "expires_at": now() + timedelta(minutes=5),
                "candidates": [{"candidate_id": uuid4(), "address": address, "label": address["display_address"]}],
            }
        )
    save_call(db, call)
    return public_call(db, call)
