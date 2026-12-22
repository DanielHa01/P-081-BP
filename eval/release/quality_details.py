"""Private breakdowns rebuilt solely from frozen labels and eligible trace evidence.

Turn address_resolution[slot] records first_id, final_id, clarification_count
and accepted for that labeled address decision. IDs may be null for unresolved
candidates. turn_detected and turn_clipped are independent boolean observations.
Span data carries start_ms, end_ms and clock_source (driver alias: clock).
A span may identify a component; otherwise its original stage names the series.
Session cost belongs in observation.cost_breakdown with currency, price_revision
and components. Each component has amount and basis (measured or estimated).
"""

from collections import Counter

from .scoring import _duration, _matched_turns, _number, _words, word_errors

COST_COMPONENTS = ("stt", "llm", "tts", "tool", "infrastructure")
ADDRESS_OUTCOMES = ("first_pass", "recovered", "wrong_accepted", "unresolved")


def _group():
    return {"eligible": 0, "scored": 0, "samples": []}


def _coverage(group, missing):
    if group["scored"] == group["eligible"] and group["eligible"]:
        group["reason"] = None
    elif group["eligible"]:
        group["reason"] = missing
    else:
        group["reason"] = "No eligible observations"


def _wer(group, reference, transcript, ref):
    group["eligible"] += 1
    if isinstance(transcript, str):
        s, d, i = word_errors(reference, _words(transcript))
        group["samples"].append({**ref, "reference_words": len(reference),
                                 "substitutions": s, "deletions": d, "insertions": i})
        group["scored"] += 1


def _address(expected_id, evidence):
    if not isinstance(evidence, dict) or not {"first_id", "final_id", "accepted", "clarification_count"} <= evidence.keys():
        return None
    first, final = evidence["first_id"], evidence["final_id"]
    count, accepted = evidence["clarification_count"], evidence["accepted"]
    if (type(count) is not int or count < 0 or type(accepted) is not bool
            or not all(value is None or isinstance(value, str) and value for value in (first, final))
            or (accepted and final is None)):
        return None
    if accepted and final != expected_id:
        return "wrong_accepted"
    if accepted and final == expected_id:
        if count > 0:
            return "recovered"
        if first == expected_id:
            return "first_pass"
        return None
    return "unresolved"


def _detect(group, observed, positive, ref):
    group["eligible"] += 1
    if type(observed) is bool:
        group["scored"] += 1
        group["samples"].append({**ref, "event": observed is positive})


def _latency_samples(traces, series):
    for trace in traces:
        for span in trace.get("spans", []):
            if span.get("status") == "skipped":
                continue
            data = span.get("data", {})
            component = data.get("component") or span["stage"]
            if not isinstance(component, str):
                continue
            row = series.setdefault(component, _group())
            row["eligible"] += 1
            elapsed = _duration(data.get("start_ms"), data.get("end_ms"))
            clock = data.get("clock_source") or data.get("clock")
            if elapsed is None or not isinstance(clock, str) or not clock.strip():
                continue
            row["scored"] += 1
            row["samples"].append({"case_id": trace["case_id"], "mode": trace["mode"],
                                   "attempt_id": trace["attempt_id"], "turn_id": span.get("turn_id"),
                                   "span_id": span["span_id"], "stage": span["stage"],
                                   "clock": clock, "status": span["status"], "ms": elapsed})


def _cost_samples(traces, series):
    for trace in traces:
        costs = trace["observation"].get("cost_breakdown")
        for name, row in series.items():
            row["eligible"] += 1
            if not isinstance(costs, dict) or costs.get("currency") != "USD":
                continue
            revision, components = costs.get("price_revision"), costs.get("components")
            if not isinstance(revision, str) or not revision.strip() or not isinstance(components, dict):
                continue
            item = components.get(name)
            if not isinstance(item, dict) or item.get("basis") not in ("estimated", "measured"):
                continue
            amount = item.get("amount")
            if _number(amount) and amount >= 0:
                row["scored"] += 1
                row["samples"].append({"case_id": trace["case_id"], "mode": trace["mode"],
                                       "attempt_id": trace["attempt_id"], "amount": amount,
                                       "basis": item["basis"], "price_revision": revision})


def summarize_quality(entries):
    """Use the first completed attempt for quality and every eligible attempt for spans and cost."""
    # Import here because report builds these breakdowns and owns percentile interpolation.
    from .report import aggregate

    wer = {"region": {}, "noise": {}}
    addresses = _group()
    detection = {name: _group() for name in ("missed", "clipped", "noise_trigger")}
    latency = {name: _group() for name in ("stt", "llm", "tts", "tool")}
    costs = {name: _group() for name in COST_COMPONENTS}
    for case, mode, traces in entries:
        _latency_samples(traces, latency)
        if "turns" in case:
            _cost_samples(traces, costs)
        chosen = next((t for t in traces if t["execution_status"] == "completed"), {})
        observation = chosen.get("observation", {})
        for label, actual in _matched_turns(case, observation):
            ref = {"case_id": case["case_id"], "mode": mode, "attempt_id": chosen.get("attempt_id"),
                   "turn_id": label.get("id", "speech")}
            expected = {**label.get("expected", {}), **label.get("expected_nlu", {})}
            for slot in ("pickup_id", "destination_id"):
                expected_id = expected.get("slots", expected).get(slot)
                if not isinstance(expected_id, str):
                    continue
                addresses["eligible"] += 1
                evidence = actual.get("address_resolution", {})
                result = _address(expected_id, evidence.get(slot)) if isinstance(evidence, dict) else None
                if result:
                    addresses["scored"] += 1
                    addresses["samples"].append({**ref, "slot": slot, "outcome": result})
            if mode != "audio" or "reference_text" not in case:
                continue
            words = _words(label["reference_text"])
            if words and "wer" in case.get("metrics", []):
                for dimension, groups in wer.items():
                    value = case.get("conditions", {}).get(dimension) or "unknown"
                    _wer(groups.setdefault(value, _group()), words, actual.get("transcript"), ref)
            if "turn_detection" in case.get("metrics", []):
                if label.get("speech_segments_ms"):
                    _detect(detection["missed"], actual.get("turn_detected"), False, ref)
                    # A missed turn has no detected segment to inspect for clipping.
                    if actual.get("turn_detected") is True:
                        _detect(detection["clipped"], actual.get("turn_clipped"), True, ref)
                elif case.get("primary_group") == "noise_only":
                    _detect(detection["noise_trigger"], actual.get("turn_detected"), True, ref)

    for groups in wer.values():
        for group in groups.values():
            samples = group["samples"]
            for key in ("reference_words", "substitutions", "deletions", "insertions"):
                group[key] = sum(s[key] for s in samples)
            errors = sum(group[k] for k in ("substitutions", "deletions", "insertions"))
            group["wer"] = errors / group["reference_words"] if samples else None
            _coverage(group, "Missing final transcript")
    counts = Counter(row["outcome"] for row in addresses["samples"])
    addresses["counts"] = {name: counts[name] for name in ADDRESS_OUTCOMES}
    _coverage(addresses, "Missing or inconsistent address_resolution evidence for labeled slot")
    for name, group in detection.items():
        group["events"] = sum(row["event"] for row in group["samples"])
        group["rate"] = group["events"] / group["scored"] if group["scored"] else None
        _coverage(group, "Missing turn_clipped flag" if name == "clipped" else "Missing turn_detected flag")
    for row in latency.values():
        values = [{"value": s["ms"]} for s in row["samples"]]
        row.update(p50_ms=aggregate("p50", values)[0], p95_ms=aggregate("p95", values)[0])
        _coverage(row, "Span lacks ordered start_ms/end_ms on a named clock")
    for row in costs.values():
        row["total_usd"] = (sum(s["amount"] for s in row["samples"])
                            if row["eligible"] and row["eligible"] == row["scored"] else None)
        _coverage(row, "Missing USD component amount, basis or price revision for a journey attempt")
    return {"corpus_wer": wer, "address_resolution": addresses, "turn_detection": detection,
            "component_latency": latency, "component_cost": costs}
