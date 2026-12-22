"""Fixed projections for independently retained operational events."""

import math
from uuid import UUID

from src.observability import runtime

_LIFECYCLE = frozenset({
    "voice.session.ready", "voice.session.closed", "voice.capture.timeout",
    "voice.capture.recovered", "voice.endpoint.manual_pcm", "voice.endpoint.silence",
    "voice.error.input_timeout", "voice.cancel.interrupt", "voice.cancel.reconnected",
    "voice.error.voice_turn_failed", "voice.playback.ack", "voice.endpoint.max_duration",
    "voice.cancel.context_changed", "voice.stt.failure.local_quota",
    "voice.turn.failed", "voice.transport.failed", "voice.reply.suppressed", "voice.input.started",
    "voice.turn.submitted", "voice.endpoint.stop", "voice.endpoint.no_speech",
})
_RECOVERY = frozenset({
    "graph.manual_fallback", "graph.manual_fallback.unavailable", "graph.reply.llm_request_limit_fallback",
    "graph.reply.interpretation_unavailable", "graph.decision.local_address_retry",
    "graph.booking_retry.conflicting_intent", "graph.booking_retry.inconsistent_decision",
    "graph.booking_retry.unverified_route_pair", "graph.booking_retry.unresolved_context_edit",
    "graph.booking_retry.same_context_edit", "graph.booking_retry.invalid_meaning",
    "graph.booking_retry.conflicting_vehicle_edit", "graph.booking_retry.unresolved_edit",
    "graph.booking_retry.same_option_edit", "graph.booking_retry.replaced_option",
    "graph.booking_retry.adaptive", "graph.booking_retry.support_offered", "graph.reply.handoff",
})
_PROVIDER = frozenset({
    "deepseek.http_status", "deepseek.timeout", "deepseek.transport_error",
    "jev.http_status", "jev.timeout", "jev.transport_error",
    "vietmap.http_status", "vietmap.timeout", "vietmap.transport_error",
    "graph.map_judge.http_error", "graph.map_judge.incomplete", "graph.map_judge.invalid_assessment",
    "graph.map_judge.retry", "graph.map_judge.place_failed", "graph.map_judge.lookup_failed",
    "graph.address_resolution.pickup.error", "graph.address_resolution.dropoff.error",
    "graph.address_resolution.pickup.unresolved", "graph.address_resolution.dropoff.unresolved",
    "graph.address_resolution.partial",
})
_MAP_CACHE = frozenset(
    f"vietmap.{endpoint}.cache.{outcome}"
    for endpoint in ("autocomplete", "place")
    for outcome in ("hit", "miss", "invalid", "read_error", "write_error")
)
_TTS_FAILURES = frozenset({
    "authentication", "connection", "invalid_audio", "invalid_text", "local_quota",
    "provider_error", "provider_quota", "timeout", "unknown",
})
_VERIFIER = frozenset({
    "graph.booking_verification.missing", "graph.booking_verification.unavailable",
    "graph.booking_verification.deny", "graph.booking_verification.uncertain",
    "graph.booking_verification.authorize", "graph.booking_verification.stale",
    "graph.route_verification.missing", "graph.route_verification.unavailable", "graph.route_verification.deny",
    "graph.route_verification.uncertain", "graph.route_verification.authorize", "graph.route_verification.invalid",
})
_TIMING_VALUES = frozenset({
    "received_ms", "pcm_ms", "attempt", "playback_ack", "requested", "authorized",
    "verified", "accepted", "verifier_allowed", "explicit", "confirmed",
    "wait_ms", "audio_epoch", "revision", "wire_finished", "playback_receipt_present",
    "queued", "client_requested", "retry", "retried", "capture_ms", "endpoint_queue_ms",
    "queue_ms", "detector_ms", "frame_count", "deadline_ms",
})
_CONSENT_VETOES = frozenset({
    "ambiguous_punctuation", "question", "non_substantive", "unclear_route", "one_location_only", "edit",
})


def _reference(kind, value):
    active = runtime._runtime
    if active is None or not isinstance(value, (UUID, str)):
        return None
    try:
        return active.reference(kind, value if isinstance(value, UUID) else UUID(value))
    except ValueError:
        return None


def _safe_numbers(fields, limit):
    return {
        key: value for key, value in fields.items()
        if type(value) in (int, float) and 0 <= value <= limit and math.isfinite(value)
    }


def human_peer(stage, call_id, count):
    if session := _reference("call", call_id):
        runtime._emit("voice.human_peer", {"stage": stage, "session_ref": session, "participants": count})


def graph_state(stage, snapshot):
    """Project only the presence of slots and the authoritative state flags."""
    if runtime._runtime is None or not isinstance(snapshot, dict):
        return
    state = snapshot.get("state_snapshot")
    if not isinstance(state, dict):
        return
    route = state.get("route")
    if not isinstance(route, dict):
        return
    fields = {
        "stage": stage,
        "route_confirmed": route.get("confirmed") is True,
        "pickup_present": bool(route.get("pickup")),
        "dropoff_present": bool(route.get("dropoff")),
        "quote_present": bool(state.get("current_quote_id")),
    }
    fields.update(_safe_numbers({"context_revision": snapshot.get("context_revision")}, 2**31 - 1))
    runtime._emit("graph.state", fields)


def timing_event(stage, *, call_id=None, turn_id=None, response_id=None, **values):
    if runtime._runtime is None:
        return
    fields = {}
    veto_parts = stage.rsplit("_veto.", 1)
    if len(veto_parts) == 2 and veto_parts[0] in {"graph.consent.route", "graph.consent.booking"} and veto_parts[1] in _CONSENT_VETOES:
        event = "safety.decision"
        fields.update(outcome="vetoed", reason=veto_parts[1])
        stage = f"{veto_parts[0]}_veto"
    elif stage in _LIFECYCLE:
        event = "voice.lifecycle"
    elif stage in _PROVIDER:
        event = "provider.outcome"
        status = values.get("status_code")
        if type(status) is int and 100 <= status <= 599:
            fields["status_code"] = status
    elif stage in _MAP_CACHE:
        event = "provider.outcome"
        fields.update(_safe_numbers({"lookup_ms": values.get("lookup_ms")}, 300_000))
        if stage.endswith(".hit"):
            fields["api_calls_avoided"] = 1
        if values.get("fallback") is True:
            fields["fallback"] = True
    elif stage.startswith("voice.tts.failure.") and stage.rsplit(".", 1)[-1] in _TTS_FAILURES:
        event = "provider.outcome"
        fields["outcome"] = "failed"
    elif stage in _VERIFIER:
        event = "safety.decision"
    elif stage in _RECOVERY:
        event = "agent.recovery"
    elif stage in {"graph.consent.ROUTE", "graph.consent.BOOKING",
                   "graph.consent.booking.allowed", "graph.consent.booking.denied"}:
        event = "safety.decision"
        if stage.endswith(("allowed", "denied")):
            fields["outcome"] = stage.rsplit(".", 1)[1]
    else:
        return
    for key, value in values.items():
        if key in _TIMING_VALUES and (type(value) is bool or (type(value) in (int, float) and 0 <= value <= 300_000)):
            fields[key] = value
    for key, kind, value in (("session_ref", "call", call_id), ("turn_ref", "turn", turn_id),
                             ("response_ref", "response", response_id)):
        if reference := _reference(kind, value):
            fields[key] = reference
    projection = {"stage": stage, **fields}
    runtime._emit(event, projection)
    if event in {"provider.outcome", "safety.decision", "agent.recovery"}:
        runtime.add_safe_event(event, projection)
