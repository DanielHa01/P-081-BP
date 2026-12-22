"""Deterministically score release observations against dataset labels."""

import re
import unicodedata
from math import isfinite

from .journey_path import matched_branch


def _metric(description, unit, method, aggregation="ratio"):
    return {"description": description, "unit": unit, "method": method, "aggregation": aggregation}


METRICS = {
    "wer": _metric("Word error rate", "ratio", "NFC casefolded word edit distance / reference words"),
    "intent_accuracy": _metric("Intent accuracy", "ratio", "Exact canonical intent / labeled intents"),
    "slot_accuracy": _metric("Slot accuracy", "ratio", "Correct extracted fields / labeled fields"),
    "address_accuracy": _metric("Address accuracy", "ratio", "Correct pickup and destination IDs / labeled addresses"),
    "turn_detection": _metric("Turn detection accuracy", "ratio", "Correct turn presence / labeled speech or noise clips"),
    "stt_latency_ms": _metric("Speech recognition latency", "ms", "Final transcript time minus observed speech end", "p95"),
    "stt_latency_p50_ms": _metric("Median speech recognition latency", "ms", "Final transcript time minus observed speech end", "p50"),
    "scenario_pass_rate": _metric("Scenario pass rate", "ratio", "Journeys matching all labeled turn and final states / scorable journeys"),
    "booking_task_success_rate": _metric("Booking task success rate", "ratio", "Correct completed bookings / scoped scorable journeys"),
    "final_slot_accuracy": _metric("Final slot accuracy", "ratio", "Correct labeled final route, option, vehicle and fare fields / labeled final fields"),
    "tool_call_accuracy": _metric("Tool call accuracy", "ratio", "Position-aligned operation and labeled argument matches / expected or observed call positions, whichever is greater"),
    "response_latency_ms": _metric("Response latency", "ms", "Useful client playback time minus observed speech end", "p95"),
    "response_latency_p50_ms": _metric("Median response latency", "ms", "Useful client playback time minus observed speech end", "p50"),
    "booking_completion_time_ms": _metric("Booking completion time", "ms", "Observed business result time minus request start", "p95"),
    "booking_completion_time_p50_ms": _metric("Median booking completion time", "ms", "Observed business result time minus request start", "p50"),
    "transaction_error_rate": _metric("Transaction error rate", "ratio", "Journeys with mismatched booking or confirmation assertions / scoped scorable journeys"),
    "automation_rate": _metric("Automation rate", "ratio", "Correct journeys completed without a human handoff / scoped scorable journeys"),
    "human_handoff_rate": _metric("Human handoff rate", "ratio", "Requests requiring a handoff / requests with observed handoff decision"),
    "handoff_success_rate": _metric("Handoff success rate", "ratio", "Handoffs with observed operator claim / observed handoff requests"),
    "cost_per_successful_request_usd": _metric("Cost per successful request", "USD", "Observed USD across all journey attempts including retries / correctly completed requests"),
    "reliability": _metric("Reliability", "ratio", "Stable executions / executions with an observed reliability result"),
    "constraint_violations": _metric("Dispatch constraint violations", "count", "Observed vehicle, battery or route constraint violations", "sum"),
    "service_rate": _metric("Service rate", "ratio", "Requests with an eligible offer / requests with observed eligibility result"),
    "estimated_pickup_time_ms": _metric("Estimated pickup time", "ms", "Observed estimated pickup time in milliseconds", "mean"),
    "computation_time_ms": _metric("Dispatch computation time", "ms", "Observed dispatch computation time in milliseconds", "p95"),
    "provider_failure_rate": _metric("Provider failure rate", "ratio", "Attempts with observed provider faults (including recovered faults) / attempts with provider exposure"),
    "rpc_latency_ms": _metric("RPC latency", "ms", "Observed RPC duration", "p95"),
    "wire_latency_ms": _metric("Wire latency", "ms", "Observed wire duration", "p95"),
}

_ADDRESS_FIELDS = {"pickup_id", "destination_id"}
_FINAL_SLOT_FIELDS = _ADDRESS_FIELDS | {"vehicle_category", "vehicle_seats", "selected_option_id", "fare_vnd"}
_TRANSACTION_FIELDS = {
    "booking_count", "booking_code", "booking_matches_offer", "confirmation_sent",
    "responses_share_booking_code", "reconciliation_performed", "dispatch_assignment_count",
}
_SUPPLEMENTAL_METRICS = {
    "human_handoff_rate", "cost_per_successful_request_usd", "service_rate",
    "estimated_pickup_time_ms", "computation_time_ms", "rpc_latency_ms", "wire_latency_ms",
    "stt_latency_p50_ms", "response_latency_p50_ms", "booking_completion_time_p50_ms",
}


def _ratio(numerator, denominator=1):
    return {"numerator": int(numerator), "denominator": denominator}


def _number(value):
    return type(value) is int or (type(value) is float and isfinite(value))


def _duration(start, end):
    if _number(start) and _number(end) and 0 <= start <= end:
        elapsed = end - start
        if _number(elapsed):
            return elapsed
    return None


def _project(values, fields):
    return {key: value for key, value in values.items() if key in fields}


def _same(expected, observed):
    # Python treats False as equal to 0 and True as equal to 1.
    if type(expected) is bool or type(observed) is bool:
        return expected is observed
    return expected == observed


def _check_fields(expected, observed):
    if any(key in observed and not _same(value, observed[key]) for key, value in expected.items()):
        return False
    if expected.keys() <= observed.keys():
        return True
    return None


def _field_accuracy(expected, observed):
    if expected and expected.keys() <= observed.keys():
        return _ratio(sum(_same(value, observed[key]) for key, value in expected.items()), len(expected))
    return None


def _words(text):
    # Keep the voice exporter's tokenization without loading its replay runtime.
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())


def word_errors(reference, actual):
    """Minimum edits with deterministic tie breaking (substitute, delete, insert)."""
    previous = [(0, 0, i) for i in range(len(actual) + 1)]
    for index, expected in enumerate(reference, 1):
        row = [(0, index, 0)]
        for position, observed in enumerate(actual, 1):
            s, d, i = previous[position - 1]
            diagonal = (s + (expected != observed), d, i)
            s, d, i = previous[position]
            delete = (s, d + 1, i)
            s, d, i = row[-1]
            row.append(min((diagonal, delete, (s, d, i + 1)), key=sum))
        previous = row
    return previous[-1]


def _matched_turns(case, observation):
    observed = observation.get("turns", [])
    if "reference_text" in case:
        return [(case, observed[0] if observed else {})]
    by_id = {turn["turn_id"]: turn for turn in observed if "turn_id" in turn}
    turns = case.get("turns", [])
    if any("next_by_reply" in turn for turn in turns):
        return matched_branch(case, observed)[0]
    return [(turn, by_id.get(turn["id"], {})) for turn in turns]


def turn_scores(case, mode, observation):
    rows = []
    for label, turn in _matched_turns(case, observation):
        row = {"turn_id": label.get("id", "speech")}
        reference = label.get("customer_reference", label.get("reference_text", ""))
        words = _words(reference)
        if mode == "audio" and words and isinstance(turn.get("transcript"), str):
            s, d, i = word_errors(words, _words(turn["transcript"]))
            row.update(reference_words=len(words), substitutions=s, deletions=d, insertions=i,
                       wer=(s + d + i) / len(words))
        expected = {**label.get("expected", {}), **label.get("expected_nlu", {})}
        actual = turn.get("observed", {})
        if isinstance(turn.get("state_before_key"), str):
            row["state_before"] = turn["state_before_key"]
        if "intent" in expected:
            row.update(expected_intent=expected["intent"], observed_intent=actual.get("intent"))
        row["checks"] = {key: _same(value, actual[key]) if key in actual else None
                         for key, value in expected.items()}
        if type(turn.get("turn_detected")) is bool:
            speech = bool(label.get("speech_segments_ms", words))
            if not speech and turn["turn_detected"]:
                row["detection"] = "noise_trigger"
            elif speech and not turn["turn_detected"]:
                row["detection"] = "missed"
            elif turn.get("turn_clipped") is True:
                row["detection"] = "clipped"
            else:
                row["detection"] = "detected" if speech else "quiet"
        row["latency_ms"] = {name: value for name, value in {
            "stt": _duration(turn.get("speech_end_ms"), turn.get("transcript_final_ms")),
            "response": _duration(turn.get("speech_end_ms"), turn.get("useful_playback_ms")),
            "rpc": turn.get("rpc_latency_ms"),
        }.items() if _number(value) and value >= 0}
        rows.append(row)
    return rows


def _assertions(case, observation, turns):
    assertions = [(expected_turn.get("expected", {}), observed_turn.get("observed", {}))
                  for expected_turn, observed_turn in turns]
    if any("next_by_reply" in turn for turn in case.get("turns", [])):
        _, complete = matched_branch(case, observation.get("turns", []))
        assertions.append(({"complete_path": True}, {} if complete is None else {"complete_path": complete}))
    return [*assertions, (case["expected_outcome"], observation.get("outcome", {}))]


def _assertions_result(assertions):
    checks = [_check_fields(expected, observed) for expected, observed in assertions if expected]
    if False in checks:
        return False
    if checks and None not in checks:
        return True
    return None


def scenario_result(case, observation):
    """Return True for a proved pass, False for a proved mismatch, and None for missing evidence."""
    if "expected_outcome" not in case:
        return None
    return _assertions_result(_assertions(case, observation, _matched_turns(case, observation)))


def _tool_samples(turns):
    samples = []
    for expected_turn, observed_turn in turns:
        if "expected_tool_calls" not in expected_turn:
            continue
        expected_calls = expected_turn["expected_tool_calls"]
        calls = observed_turn.get("tool_calls")
        if observed_turn.get("tool_trace_complete") is not True or not isinstance(calls, list):
            return []
        if not expected_calls and not calls:
            samples.append(_ratio(True))
            continue
        matches = sum(
            expected["operation"] == observed.get("operation")
            and _check_fields(expected["arguments"], observed.get("arguments", {})) is True
            for expected, observed in zip(expected_calls, calls)
        )
        samples.append(_ratio(matches, max(len(expected_calls), len(calls))))
    return samples


def _speech_samples(case, turns, add_ratio, add_value):
    standalone = "reference_text" in case
    for label, turn in turns:
        reference = label.get("reference_text" if standalone else "customer_reference")
        if reference is None:
            continue
        text = turn.get("transcript")
        words = _words(reference)
        if words and isinstance(text, str):
            add_ratio("wer", _ratio(sum(word_errors(words, _words(text))), len(words)))
        detected = turn.get("turn_detected")
        if type(detected) is bool:
            has_speech = bool(label.get("speech_segments_ms", words))
            add_ratio("turn_detection", _ratio(detected == has_speech))
        if not words:
            continue
        speech_end = turn.get("speech_end_ms")
        stt = _duration(speech_end, turn.get("transcript_final_ms"))
        response = _duration(speech_end, turn.get("useful_playback_ms"))
        for metric, value in (
            ("stt_latency_ms", stt), ("stt_latency_p50_ms", stt),
            ("response_latency_ms", response), ("response_latency_p50_ms", response),
        ):
            add_value(metric, value)


def _understanding_samples(turns, add_ratio):
    for label, turn in turns:
        expected = {**label.get("expected", {}), **label.get("expected_nlu", {})}
        observed = turn.get("observed", {})
        if "intent" in expected and "intent" in observed:
            add_ratio("intent_accuracy", _ratio(_same(expected["intent"], observed["intent"])))
        expected_slots = expected.get("slots", _project(expected, _FINAL_SLOT_FIELDS))
        observed_slots = observed.get("slots", observed)
        add_ratio("slot_accuracy", _field_accuracy(expected_slots, observed_slots))
        add_ratio("address_accuracy", _field_accuracy(_project(expected_slots, _ADDRESS_FIELDS), observed_slots))


def _journey_samples(case, observation, turns, add_ratio, add_value):
    expected = case["expected_outcome"]
    outcome = observation.get("outcome", {})
    assertions = _assertions(case, observation, turns)
    passed = _assertions_result(assertions)
    if passed is not None:
        add_ratio("scenario_pass_rate", _ratio(passed))
    if "booking_count" in outcome:
        if expected["booking_count"] == 0 or not _same(expected["booking_count"], outcome["booking_count"]):
            add_ratio("booking_task_success_rate", _ratio(False))
        elif passed is not None:
            add_ratio("booking_task_success_rate", _ratio(passed))
    add_ratio("final_slot_accuracy", _field_accuracy(_project(expected, _FINAL_SLOT_FIELDS), outcome))

    transaction = _assertions_result([(_project(fields, _TRANSACTION_FIELDS), state) for fields, state in assertions])
    if transaction is not None:
        add_ratio("transaction_error_rate", _ratio(not transaction))

    completion = _duration(observation.get("request_start_ms"), observation.get("result_ms"))
    add_value("booking_completion_time_ms", completion)
    add_value("booking_completion_time_p50_ms", completion)

    requested = observation.get("handoff_requested")
    claimed = observation.get("operator_claimed")
    if type(requested) is bool:
        add_ratio("human_handoff_rate", _ratio(requested))
    if requested is True and type(claimed) is bool:
        add_ratio("handoff_success_rate", _ratio(claimed))
    if passed is False or requested is True or claimed is True:
        add_ratio("automation_rate", _ratio(False))
    elif passed is True and requested is False and claimed is False:
        add_ratio("automation_rate", _ratio(True))
    reliable = observation.get("reliable")
    if type(reliable) is bool:
        add_ratio("reliability", _ratio(reliable))
    has_eligible_offer = observation.get("has_eligible_offer")
    if type(has_eligible_offer) is bool:
        add_ratio("service_rate", _ratio(has_eligible_offer))
    for metric in ("constraint_violations", "estimated_pickup_time_ms", "computation_time_ms"):
        add_value(metric, observation.get(metric))


def _attempt_samples(case, mode, observation):
    enabled = set(case["metrics"]) | _SUPPLEMENTAL_METRICS
    samples = {}

    def add_ratio(metric, sample):
        if metric in enabled and sample is not None:
            samples.setdefault(metric, []).append(sample)

    def add_value(metric, value):
        if metric in enabled and _number(value) and value >= 0:
            samples.setdefault(metric, []).append({"value": value})

    turns = _matched_turns(case, observation)
    if mode == "audio":
        _speech_samples(case, turns, add_ratio, add_value)
    _understanding_samples(turns, add_ratio)
    for _, turn in turns:
        for metric in ("rpc_latency_ms", "wire_latency_ms"):
            add_value(metric, turn.get(metric))
    if "tool_call_accuracy" in enabled:
        for sample in _tool_samples(turns):
            add_ratio("tool_call_accuracy", sample)
    if "expected_outcome" in case:
        _journey_samples(case, observation, turns, add_ratio, add_value)
    return samples


def score_case(case, mode, attempts):
    """Use the first scorable case attempt and all observed provider attempts."""
    samples = {}
    chose_quality = False
    for attempt in attempts:
        observation = attempt.get("observation") or {}
        failure = attempt.get("failure_kind")
        completed = attempt["execution_status"] == "completed"
        if failure == "provider" or observation.get("provider_observed") is True or (
            completed and observation.get("provider_observed") is not False
        ):
            samples.setdefault("provider_failure_rate", []).append(_ratio(failure == "provider" or observation.get("provider_error_observed") is True))
        if failure == "provider" and observation.get("reliable") is False and "reliability" in case["metrics"]:
            samples.setdefault("reliability", []).append(_ratio(False))
        if completed and not chose_quality:
            values = _attempt_samples(case, mode, observation)
            if attempt.get("treatment") == "qa" and "expected_outcome" in case:
                if observation.get("transaction_verified") is not True or type(observation.get("booking_before_consent")) is not bool:
                    for metric in ("transaction_error_rate", "booking_task_success_rate", "scenario_pass_rate", "automation_rate"):
                        values.pop(metric, None)
                elif observation["booking_before_consent"]:
                    for metric in ("booking_task_success_rate", "scenario_pass_rate", "automation_rate"):
                        if metric in values:
                            values[metric] = [_ratio(False)]
                    if "transaction_error_rate" in values:
                        values["transaction_error_rate"] = [_ratio(True)]
                elif "booking_task_success_rate" in values and case["expected_outcome"]["booking_count"] > 0:
                    outcome = observation.get("outcome", {})
                    if outcome.get("booking_code") not in {"PRESENT", "ABSENT"}:
                        values.pop("booking_task_success_rate")
                    elif outcome["booking_code"] == "ABSENT":
                        values["booking_task_success_rate"] = [_ratio(False)]
            if values:
                for metric, rows in values.items():
                    samples.setdefault(metric, []).extend(rows)
                chose_quality = True
    return samples
