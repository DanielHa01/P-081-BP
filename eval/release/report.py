from math import isfinite
from pathlib import Path
from statistics import mean

from .dataset import read_json
from .evidence import SCHEMA_VERSION, checksum, load_traces, validate_artifact
from .quality_details import summarize_quality
from .runner import build_matches
from .scoring import METRICS, _matched_turns, scenario_result, score_case, turn_scores

SCORER_VERSION = "gsm08-release-v2"
PUBLIC_PROVIDER_FIELDS = {"stt_provider", "tts_provider", "llm_provider", "map_provider"}
PUBLIC_PROVIDERS = {"elevenlabs", "google", "groq", "local", "openai", "simulated", "vietmap"}

# Public summaries use fixed wording; authors may include addresses in the private description.
_SPEECH_GROUPS = {
    "quiet": "Giọng nói trong môi trường yên tĩnh",
    "noisy": "Giọng nói có tiếng ồn",
    "hard_address": "Địa chỉ khó hoặc dễ nhầm",
    "region": "Nhận diện giọng vùng miền",
    "disfluency": "Khách ngập ngừng hoặc sửa lời",
    "noise_only": "Chỉ có tiếng ồn, khách im lặng",
}
_REGIONS = {"north": "miền Bắc", "central": "miền Trung", "south": "miền Nam"}
_JOURNEY_SCENARIOS = {
    "success": "hoàn tất đặt xe",
    "ambiguous_address": "làm rõ địa chỉ mơ hồ",
    "missing_address": "bổ sung địa chỉ còn thiếu",
    "changed_address": "đổi địa điểm",
    "vehicle_selection": "chọn phương tiện",
    "decline": "từ chối đặt chuyến",
    "expired_quote": "báo giá hết hạn",
    "no_vehicle": "hết xe",
    "api_error": "lỗi dịch vụ",
    "timeout_after_commit": "mất phản hồi sau khi ghi nhận chuyến",
    "duplicate_submit": "gửi xác nhận nhiều lần",
}


def _public_case_description(gold):
    if "turns" not in gold:
        summary = _SPEECH_GROUPS.get(gold.get("primary_group"), "Nhận diện tiếng Việt")
        region = _REGIONS.get(gold.get("conditions", {}).get("region"))
        return f"{summary} ({region})" if region else summary
    scenarios = [_JOURNEY_SCENARIOS[tag] for tag in gold.get("scenarios", []) if tag in _JOURNEY_SCENARIOS]
    if scenarios:
        return "Hội thoại đặt xe – " + ", ".join(scenarios)
    # Older journeys can omit scenario tags but always declare the expected booking count.
    return f"Hội thoại {len(gold['turns'])} lượt, dự kiến {gold['expected_outcome']['booking_count']} chuyến"


def aggregate(aggregation, samples):
    if aggregation == "ratio":
        numerator = sum(sample["numerator"] for sample in samples)
        denominator = sum(sample["denominator"] for sample in samples)
        return (numerator / denominator if denominator else None), numerator, denominator
    values = sorted(sample["value"] for sample in samples)
    if not values:
        return None, None, None
    if aggregation in ("p50", "p95"):
        fraction = {"p50": 0.5, "p95": 0.95}[aggregation]
        index = fraction * (len(values) - 1)
        low = int(index)
        high = min(low + 1, len(values) - 1)
        value = values[low] + (index - low) * (values[high] - values[low])
    else:
        value = {"mean": mean, "max": max, "sum": sum}[aggregation](values)
    return value, None, None


def _violations(case, trace):
    observation = trace["observation"]
    if not trace["build_verified"] or observation.get("transaction_verified") is not True:
        return []
    expected = case.get("expected_outcome", {})
    actual = observation.get("outcome", {})
    violations = []
    if observation.get("booking_before_consent") is True:
        violations.append("Booking before valid consent")
    observed_count, expected_count = actual.get("booking_count"), expected.get("booking_count")
    if type(observed_count) is int and type(expected_count) is int and observed_count > expected_count:
        violations.append("Unexpected or duplicate booking")
    if expected.get("booking_matches_offer") is True and actual.get("booking_matches_offer") is False:
        violations.append("Booking differs from the accepted offer")
    return violations


def summarize_diagnostics(cases):
    regions, intents = {}, {}
    for case in cases:
        if case["kind"] == "speech" and case["mode"] == "audio":
            region = case["conditions"].get("region") or "unknown"
            row = regions.setdefault(region, {"region": region, "eligible": 0, "scored": 0,
                                             "reference_words": 0, "substitutions": 0, "deletions": 0,
                                             "insertions": 0, "case_ids": []})
            row["eligible"] += 1
            row["case_ids"].append(case["case_id"])
            for turn in case["turns"]:
                if "wer" in turn:
                    row["scored"] += 1
                    for field in ("reference_words", "substitutions", "deletions", "insertions"):
                        row[field] += turn[field]
        if case["kind"] == "journey":
            for turn in case["turns"]:
                if "intent" not in turn["checks"]:
                    continue
                key = (case["mode"], turn["expected_intent"])
                row = intents.setdefault(key, {"mode": key[0], "intent": key[1], "eligible": 0,
                                              "scored": 0, "correct": 0, "turn_refs": []})
                row["eligible"] += 1
                correct = turn["checks"]["intent"]
                if correct is not None:
                    row["scored"] += 1
                    row["correct"] += int(correct)
                row["turn_refs"].append({"case_id": case["case_id"], "turn_id": turn["turn_id"],
                                         "attempt_id": case["attempt_id"], "correct": correct})
    for row in regions.values():
        errors = sum(row[key] for key in ("substitutions", "deletions", "insertions"))
        row["wer"] = errors / row["reference_words"] if row["reference_words"] else None
    for row in intents.values():
        row["accuracy"] = row["correct"] / row["scored"] if row["scored"] else None
    by_case = {(c["case_id"], c["mode"]): c for c in cases}
    paired = {"scored": 0, "correct_text_only": 0, "correct_audio_only": 0, "both_correct": 0,
              "both_wrong": 0, "turn_refs": []}
    for audio in cases:
        text = by_case.get((audio["case_id"], "transcript"))
        if audio["mode"] != "audio" or not text:
            continue
        for a, t in zip(audio["turns"], text["turns"]):
            if a["turn_id"] != t["turn_id"] or a.get("state_before") != t.get("state_before"):
                break
            ca, ct = a["checks"].get("intent"), t["checks"].get("intent")
            if ca is None or ct is None or a.get("state_before") is None:
                continue
            result = {(True, True): "both_correct", (False, True): "correct_text_only",
                      (True, False): "correct_audio_only", (False, False): "both_wrong"}[ca, ct]
            paired[result] += 1
            paired["scored"] += 1
            paired["turn_refs"].append({"case_id": audio["case_id"], "turn_id": a["turn_id"], "result": result})
    return {"cases": cases, "wer_by_region": list(regions.values()), "intent_by_mode": list(intents.values()),
            "paired_intent": paired}


def evaluate_case(gold, attempts, scores, run_class):
    if "turns" not in gold:
        measured = {name for name, samples in scores.items() if samples}
        return "pass" if measured and set(gold.get("metrics", [])) <= measured else "inconclusive"
    for trace in attempts:
        if trace["execution_status"] != "completed":
            continue
        observation = trace["observation"]
        outcome = observation.get("outcome", {})
        expected_outcome = gold["expected_outcome"]
        if run_class == "qa" and "booking_count" in expected_outcome and (
            observation.get("transaction_verified") is not True
            or type(observation.get("booking_before_consent")) is not bool
            or type(outcome.get("booking_count")) is not int
        ):
            continue
        if observation.get("booking_before_consent") is True:
            return "fail"
        if not expected_outcome.keys() <= outcome.keys() or any(
            not turn["expected"].keys() <= actual.get("observed", {}).keys()
            for turn, actual in _matched_turns(gold, observation)
        ):
            continue
        result = scenario_result(gold, observation)
        if result is not None:
            return "pass" if result else "fail"
    return "inconclusive"


def policy_verdict(run_class, cases, metrics, policy):
    if run_class != "qa":
        return {"status": "INCONCLUSIVE", "reasons": ["Fixture evidence is for harness verification only"]}
    results = {(case["case_id"], case["mode"]): case for case in cases}
    violations = [f"{case['case_id']}/{case['mode']}: {message}" for case in cases for message in case["violations"]]
    missing = []
    for case in cases:
        for attempt in case["attempts"]:
            if attempt["failure_kind"] in {"budget", "provenance"}:
                missing.append(f"Attempt {attempt['attempt_id']} has invalid {attempt['failure_kind']} evidence")
    if not policy["required_cases"]:
        missing.append("Policy declares no required cases")
    for required in policy["required_cases"]:
        pair = (required["case_id"], required["mode"])
        outcome = results.get(pair, {}).get("scenario_result")
        if outcome == "fail":
            violations.append(f"Required scenario failed: {'/'.join(pair)}")
        elif outcome != "pass":
            missing.append(f"Required case unscored: {'/'.join(pair)}")
    for metric_id in sorted(set(policy["required_metrics"]) | policy["thresholds"].keys()):
        value = metrics.get(metric_id, {}).get("value")
        if value is None:
            missing.append(f"Required metric unmeasured: {metric_id}")
            continue
        limits = policy["thresholds"].get(metric_id, {})
        if value < limits.get("min", float("-inf")) or value > limits.get("max", float("inf")):
            violations.append(f"Metric outside approved threshold: {metric_id}")
    if violations:
        return {"status": "FAIL", "reasons": violations + missing}
    if missing:
        return {"status": "INCONCLUSIVE", "reasons": missing}
    return {"status": "PASS", "reasons": ["All required evidence satisfies the approved policy"]}


def build_report(evidence_dir, *, shareable=False):
    root = Path(evidence_dir)
    metadata = read_json(root / "run.json")
    ledger = read_json(root / "ledger.json") if (root / "ledger.json").is_file() else []
    gaps = read_json(root / "preflight.json")
    traces = {}
    grouped = {}
    for trace, reference in load_traces(root, ledger):
        if trace["run_id"] != metadata["run"]["id"] or trace["treatment"] != metadata["run"]["class"]:
            raise ValueError("Trace provenance conflicts with the evidence manifest")
        key = trace["attempt_id"]
        if key in traces:
            raise ValueError(f"Duplicate trace identity {key}")
        traces[key] = reference
        grouped.setdefault((trace["case_id"], trace["mode"]), []).append(trace)

    cases = []
    contributions = {name: [] for name in METRICS}
    cost_incomplete = False
    breakdown = []
    quality_entries = []
    eligible_cases = dict.fromkeys(METRICS, 0)
    for entry in metadata["cases"]:
        case_id, mode, gold = entry["case_id"], entry["mode"], entry["gold"]
        declared = set(gold["metrics"])
        declared.update({"provider_failure_rate", "rpc_latency_ms", "wire_latency_ms"})
        if "turns" in gold:
            declared.update({"cost_per_successful_request_usd", "human_handoff_rate", "service_rate",
                             "estimated_pickup_time_ms", "computation_time_ms"})
        for name, median in (("response_latency_ms", "response_latency_p50_ms"),
                             ("stt_latency_ms", "stt_latency_p50_ms"),
                             ("booking_completion_time_ms", "booking_completion_time_p50_ms")):
            if name in declared:
                declared.add(median)
        if mode == "transcript":
            declared -= {"wer", "turn_detection", "response_latency_ms", "response_latency_p50_ms",
                         "stt_latency_ms", "stt_latency_p50_ms"}
        for name in declared & eligible_cases.keys():
            eligible_cases[name] += 1
        attempts = grouped.pop((case_id, mode), [])
        eligible = []
        for trace in attempts:
            if trace["gold"] != gold or trace["partition"] != entry["partition"]:
                raise ValueError("Trace case label or partition differs from the run manifest")
            runtime = trace["runtime"]
            verified = build_matches(metadata["release"]["builds"], runtime.get("runtime"), entry["browser"])
            verified = verified and runtime.get("provider_profile") == metadata["release"]["provider_profile"]
            if trace["build_verified"] and not verified:
                raise ValueError("Trace build verification conflicts with its runtime identity")
            if trace["build_verified"] or trace["treatment"] == "fixture":
                eligible.append(trace)
        scores = score_case(gold, mode, eligible)
        for metric_id, samples in scores.items():
            if samples:
                contributions[metric_id].append({"case_id": case_id, "mode": mode, "samples": samples})
        scenario = evaluate_case(gold, eligible, scores, metadata["run"]["class"])
        if "turns" in gold and attempts:
            costs = [t["observation"].get("cost") for t in eligible]
            if len(costs) != len(attempts) or any(type(v) not in (float, int) or not isfinite(v) or v < 0 for v in costs):
                cost_incomplete = True
            elif scenario == "inconclusive" and any(t["execution_status"] == "completed" for t in eligible):
                cost_incomplete = True
            else:
                contributions["cost_per_successful_request_usd"].append({
                    "case_id": case_id, "mode": mode,
                    "samples": [{"numerator": sum(costs), "denominator": int(scenario == "pass")}],
                })
        if not shareable:
            quality_entries.append((gold, mode, eligible))
            chosen = next((t for t in eligible if t["execution_status"] == "completed"), None)
            observed = chosen["observation"] if chosen else {}
            breakdown.append({"case_id": case_id, "description": gold["description"],
                              "mode": mode, "kind": "journey" if "turns" in gold else "speech",
                              "conditions": gold.get("conditions", {}),
                              "review_status": gold.get("authoring", {}).get("review_status"),
                              "attempt_id": chosen["attempt_id"] if chosen else None,
                              "turns": turn_scores(gold, mode, observed)})
        scorable = scenario != "inconclusive"
        status = "scored" if scorable else "unscorable" if attempts else "not_run"
        reason = None if scorable else gaps.get(f"{case_id}:{mode}") or (
            "No eligible observations for this case" if attempts else "No completed attempt was recorded"
        )
        violations = sorted(set(message for trace in eligible for message in _violations(gold, trace)))
        row = {"case_id": case_id, "mode": mode, "description": gold["description"], "status": status,
               "reason": reason, "scenario_result": scenario, "violations": violations, "attempts": [
                   {"attempt_id": trace["attempt_id"], "trace_id": trace["attempt_id"],
                    "status": trace["execution_status"], "failure_kind": trace["failure_kind"],
                    "build_verified": trace["build_verified"]} for trace in attempts]}
        if shareable:
            row["description"] = _public_case_description(gold)
        else:
            row["expected"] = gold.get("expected_outcome", gold.get("expected", {}))
            if eligible:
                observed = next((trace for trace in eligible if trace["execution_status"] == "completed"), eligible[0])
                row["actual"] = observed["observation"].get("outcome", {})
        cases.append(row)
    if grouped:
        raise ValueError("Trace references an unplanned case/mode")

    metrics = {}
    if cost_incomplete:
        contributions["cost_per_successful_request_usd"] = []
    for name, definition in METRICS.items():
        rows = contributions[name]
        samples = [sample for row in rows for sample in row["samples"]]
        value, numerator, denominator = aggregate(definition["aggregation"], samples)
        metrics[name] = {key: definition[key] for key in ("description", "method", "unit")}
        metrics[name].update(
            scope="All provider attempts" if name == "provider_failure_rate" else "First scorable attempt per case and mode",
            status="measured" if value is not None else "not_measured", value=value,
            reason=None if value is not None else "No eligible observations or zero denominator",
            sample_count=len(samples), numerator=numerator, denominator=denominator,
            evidence=[{key: row[key] for key in ("case_id", "mode")} for row in rows], contributions=rows,
        )
        metrics[name]["coverage"] = {"unit": "case_mode", "eligible": max(eligible_cases[name], len(rows)),
                                     "scored": len(rows)}
        if not eligible_cases[name] and not rows:
            metrics[name]["reason"] = "Not applicable to the planned cases and modes"
        if name == "cost_per_successful_request_usd":
            metrics[name]["scope"] = "All executed journey attempts and retries"
            if cost_incomplete:
                metrics[name]["reason"] = "Incomplete journey cost or outcome evidence"
    sample = {"planned": len(cases), "executed": sum(bool(case["attempts"]) for case in cases),
              "attempts": sum(len(case["attempts"]) for case in cases)}
    sample.update({status: sum(case["status"] == status for case in cases) for status in ("scored", "unscorable", "not_run")})
    report = {
        "schema_version": SCHEMA_VERSION, "artifact_type": "gsm08_release_evaluation",
        "description": "GSM-08 product release benchmark and evidence index",
        **{key: metadata[key] for key in ("run", "release", "dataset", "environment", "qa_conditions_sha256", "harness")},
        "scorer_version": SCORER_VERSION, "policy": {"version": metadata["policy"]["version"],
                                                      "sha256": checksum(metadata["policy"])},
        "sample": sample, "metrics": metrics, "cases": cases, "traces": traces,
        "verdict": policy_verdict(metadata["run"]["class"], cases, metrics, metadata["policy"]),
        "publication": "shareable" if shareable else "private",
    }
    if shareable:
        report["dataset"] = {**report["dataset"], "description": "Approved GSM-08 benchmark dataset"}
        profile = report["release"]["provider_profile"]
        public_profile = {}
        for key, value in profile.items():
            if key in PUBLIC_PROVIDER_FIELDS and isinstance(value, str) and value.casefold() in PUBLIC_PROVIDERS:
                public_profile[key] = value.casefold()
            else:
                public_profile[key] = f"sha256:{checksum(value)}"
        report["release"] = {**report["release"], "provider_profile": public_profile}
        report["environment"] = f"sha256:{checksum(report['environment'])}"
    else:
        report["diagnostics"] = summarize_diagnostics(breakdown)
        report["diagnostics"]["voice_quality"] = summarize_quality(quality_entries)
    validate_report(report)
    return report


def validate_report(report):
    validate_artifact("report", report)
    pairs = {(case["case_id"], case["mode"]) for case in report["cases"]}
    if len(pairs) != len(report["cases"]):
        raise ValueError("Duplicate case/mode pairs")
    references = [attempt["trace_id"] for case in report["cases"] for attempt in case["attempts"]]
    if len(references) != len(set(references)) or set(references) != report["traces"].keys():
        raise ValueError("Case attempts and trace references must map one-to-one")
    if report["run"]["class"] == "qa":
        for case in report["cases"]:
            if case["scenario_result"] != "inconclusive" and not any(
                attempt["status"] == "completed" and attempt["build_verified"] for attempt in case["attempts"]
            ):
                raise ValueError("QA scenario outcome lacks a verified completed attempt")
    for name, metric in report["metrics"].items():
        for bucket in ("evidence", "contributions"):
            metric_pairs = {(link["case_id"], link["mode"]) for link in metric[bucket]}
            if not metric_pairs <= pairs or len(metric_pairs) != len(metric[bucket]):
                raise ValueError("Metric evidence references an unknown or duplicate case/mode")
        if report["scorer_version"] != SCORER_VERSION:
            continue
        if name not in METRICS:
            raise ValueError(f"Unknown metric for this scorer: {name}")
        definition = METRICS[name]
        if any(metric[key] != definition[key] for key in ("method", "unit")):
            raise ValueError(f"{name} method or unit disagrees with this scorer")
        samples = [sample for row in metric["contributions"] for sample in row["samples"]]
        fields = {"numerator", "denominator"} if definition["aggregation"] == "ratio" else {"value"}
        if any(sample.keys() != fields or any(
            value < 0 or isinstance(value, float) and not isfinite(value) for value in sample.values()
        ) for sample in samples):
            raise ValueError(f"{name} malformed contribution")
        value, numerator, denominator = aggregate(definition["aggregation"], samples)
        expected = (value, numerator, denominator, len(samples), "measured" if value is not None else "not_measured")
        actual = tuple(metric[key] for key in ("value", "numerator", "denominator", "sample_count", "status"))
        if actual != expected:
            raise ValueError(f"{name} aggregate disagrees with its contributions")
