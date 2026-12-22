"""Project private replay evidence to a shareable, ordered execution trace."""

import re

_STAGES = frozenset({
    "voice.session.ready", "voice.session.closed", "voice.capture.start", "voice.input.started",
    "voice.capture.timeout", "voice.error.input_timeout",
    "voice.turn.submitted", "voice.turn.processing", "voice.endpoint.manual_pcm", "voice.endpoint.silence",
    "voice.stt", "google.stt.rpc", "voice.final_journal", "voice.state.before_graph", "voice.graph",
    "voice.state.after_graph", "eval.groq.http", "groq.request", "groq.parse",
    "eval.fault.false_booking_affirm", "groq.usage.interpretation", "groq.usage.booking_verification",
    "deepseek.request", "deepseek.parse", "deepseek.usage.interpretation", "deepseek.usage.booking_verification",
    "graph.booking_verification", "graph.booking_verification.authorize", "graph.booking_verification.deny",
    "graph.booking_verification.uncertain", "graph.booking_verification.unavailable",
    "graph.booking_verification.stale", "graph.booking_verification.missing",
    "graph.route_slot_check", "graph.tool.search_address", "graph.map.search", "graph.map.route",
    "graph.slot_check.accept.no_explicit_route", "graph.slot_check.accept.roles_match", "graph.slot_check.repair.role_mismatch",
    "graph.slot_check.clarify.tentative_route", "graph.slot_proposal.confirmed_for_lookup",
    "graph.slot_proposal.answer", "graph.slot_proposal.invalidated.scope_changed", "graph.slot_proposal.invalidated.expired",
    "graph.slot_proposal.invalidated.processing_error", "graph.slot_proposal.invalidated.playback_discarded",
    "graph.slot_proposal.invalidated.service_changed", "graph.slot_proposal.invalidated.declined",
    "graph.slot_proposal.invalidated.competing_edit",
    "graph.map.bike_cache_hit", "graph.map.prefetch_bike", "graph.tool.quote_ride", "graph.tool.prepare_summary",
    "graph.consent.ROUTE", "graph.consent.ROUTE_SLOTS", "graph.consent.BOOKING", "graph.db.confirm",
    "graph.decision.local_operator_request", "graph.decision.local_route_edit", "graph.booking_meaning.invalid",
    "graph.booking_retry.invalid_meaning", "graph.booking_retry.unresolved_context_edit",
    "graph.booking_retry.same_context_edit", "graph.booking_retry.unresolved_edit", "graph.booking_retry.replaced_option",
    "graph.booking_retry.same_option_edit", "graph.booking_retry.conflicting_intent", "graph.booking_retry.inconsistent_decision",
    "graph.booking_retry.conflicting_vehicle_edit", "graph.booking_retry.adaptive", "graph.booking_retry.support_offered",
    "graph.booking_retry.unverified_route_pair",
    "graph.reply.confirm_route", "graph.reply.confirm_booking", "graph.reply.vehicle_choices", "graph.reply.rejected",
    "graph.reply.booking_confirmed", "graph.reply.interpretation_unavailable", "graph.reply.operation_pending",
    "voice.response.started", "voice.first_chunk", "voice.tts", "google.tts.rpc", "voice.response.finished",
    "voice.playback.ack", "voice.playback.receipt", "voice.playback.slot_prompt_ack", "voice.playback.before_graph",
    "graph.candidate_list.offered", "graph.candidate_list.accepted", "voice.playback.candidate_list_ack",
    "graph.db.presentation",
})
_DECISION = re.compile(r"graph\.decision\.(ABSENT|CONTINUE|BOOK|FARE|LOOKUP|REBOOK|HANDOFF|OTHER)\."
                       r"(ABSENT|CONTINUE|CONFIRM|REJECT|UNCLEAR)")
_BOOKING = re.compile(r"graph\.booking_meaning\.(NONE|AFFIRM|REJECT|CONDITIONAL|UNCLEAR)\."
                      r"(ABSENT|BOOKING_OFFER|ROUTE|ROUTE_SLOTS|FARE|VEHICLE|UNKNOWN)\.(KEEP|REFERENCE|SET|UNCLEAR)")
_CHECKPOINTS = ("reply", "clarification", "route-readback", "route-slots-readback", "quote", "input-timeout", "booking-readback",
                "booked", "handoff-waiting")
_TURN_STATUSES = ("ready", "passed", "failed", "provider_failed", "missing_evidence", "inconclusive",
                  "budget_exhausted", "blocked", "invalid_audio", "pending_audio")
_PLAYBACK = ("SIMULATED", "PCM_VERIFIED_DEVICE_ACK_SIMULATED")
_SCENARIO_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def _metrics(data, names):
    return {name: value for name in names if type(value := data.get(name)) in (int, float) and 0 <= value <= 10**8}


def _event(event, sequence, start_ms):
    stage = event.get("stage")
    if not isinstance(stage, str) or (stage not in _STAGES and not (_DECISION.fullmatch(stage) or _BOOKING.fullmatch(stage))):
        return None
    exported = {"sequence": sequence, "stage": stage}
    if type(timestamp := event.get("at_unix_ms")) is int and start_ms is not None:
        exported["offset_ms"] = timestamp - start_ms
    exported.update(_metrics(event, ("elapsed_ms", "pcm_ms", "wait_ms", "frame_count", "last_chunk_index", "queue_ms")))
    if stage == "voice.capture.timeout":
        exported.update(_metrics(event, ("received_ms",)))
    if stage in {"groq.usage.interpretation", "groq.usage.booking_verification",
                 "deepseek.usage.interpretation", "deepseek.usage.booking_verification"}:
        exported.update(_metrics(event, ("prompt_tokens", "completion_tokens")))
    if stage in {"graph.candidate_list.offered", "graph.candidate_list.accepted", "voice.playback.candidate_list_ack"}:
        exported.update(_metrics(event, ("offered_count", "ordinal")))
        if event.get("slot") in ("pickup", "dropoff"):
            exported["slot"] = event["slot"]
        if type(event.get("recorded")) is bool:
            exported["recorded"] = event["recorded"]
    for field in ("ok", "eligible", "requested", "playback_ack", "supported_vehicle", "changed_vehicle",
                  "editing_vehicle", "context_edit", "accepted", "has_pickup", "has_dropoff", "two_wheeler",
                  "playback_receipt_present", "proposal_present", "rider_field_present", "vehicle_edit_labeled",
                  "ignored_unrelated_fields", "scoped_conflict"):
        if type(value := event.get(field)) is bool:
            exported[field] = value
    if stage == "eval.groq.http" and type(code := event.get("status_code")) is int and 100 <= code <= 599:
        exported["status_code"] = code
    return exported


def _turn(turn):
    observed = turn.get("observed") or {}
    evidence = _metrics(observed, ("elapsed_ms", "pcm_frames", "context_revision", "audio_epoch", "wer", "cer"))
    purpose = (observed.get("presentation") or {}).get("purpose")
    if purpose in ("ROUTE", "ROUTE_SLOTS", "BOOKING"):
        evidence["readback_purpose"] = purpose
    if (vehicle := observed.get("vehicle_category")) in ("CAR", "MOTORBIKE"):
        evidence["vehicle_category"] = vehicle
    for field, value in (("handoff_status", "WAITING"), ("call_status", "WAITING_HUMAN"),
                         ("original_quote_status", "INVALIDATED"), ("original_confirmation_status", "INVALIDATED")):
        if observed.get(field) == value:
            evidence[field] = value
    checkpoint, status = turn.get("checkpoint"), turn.get("status")
    row = {"id": turn["id"], "checkpoint": checkpoint if checkpoint in _CHECKPOINTS else None,
           "status": status if status in _TURN_STATUSES else None, "observed": evidence, "events": []}
    row.update(_metrics(turn, ("db_booking_count",)))
    return row


def shareable_trace(report, result):
    """Join by the original turn ID locally, then output only scenario labels and safe observations."""
    trace = {key: result[key] for key in ("started_at", "case", "mode", "runtime_sha256", "product_result", "failure_kind")}
    playback = report.get("playback")
    trace.update(playback=playback if playback in _PLAYBACK else None, session_events=[], turns=[], unassigned_events=[])
    by_id = {}
    for turn in report.get("turns", ()):
        if not isinstance(turn_id := turn.get("id"), str) or not _SCENARIO_ID.fullmatch(turn_id):
            continue
        row = _turn(turn)
        trace["turns"].append(row)
        if isinstance(observed_id := (turn.get("observed") or {}).get("turn_id"), str):
            by_id[observed_id] = row["events"]
    events = report.get("backend_trace", ())
    start_ms = next((stamp for event in events if type(stamp := event.get("at_unix_ms")) is int), None)
    for sequence, event in enumerate(events, start=1):
        if step := _event(event, sequence, start_ms):
            private_id = event.get("turn_id")
            if isinstance(private_id, str):
                by_id.get(private_id, trace["unassigned_events"]).append(step)
            else:
                trace["session_events"].append(step)
    if booking := report.get("booking"):
        trace["booking_proof"] = _metrics(booking, ("presentation_seq", "final_seq", "booked_seq"))
    return trace
