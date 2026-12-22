import pytest

from eval.release.quality_details import summarize_quality


def speech(case_id, text, region, noise):
    return {"case_id": case_id, "reference_text": text, "conditions": {"region": region, "noise": noise},
            "speech_segments_ms": [[100, 500]] if text else [], "metrics": ["wer", "turn_detection"],
            "primary_group": "region" if text else "noise_only"}


def trace(case, attempt_id, turns, *, mode="audio", spans=(), cost=None, status="completed"):
    return {"case_id": case["case_id"], "attempt_id": attempt_id, "mode": mode, "execution_status": status,
            "observation": {"turns": turns, "cost_breakdown": cost}, "spans": list(spans)}


def test_corpus_wer_and_detection_denominators():
    short = speech("short", "ừ", "north", "quiet")
    long = speech("long", "a b c d", "north", "ambient")
    noise = speech("noise", "", None, "ambient")
    missing = speech("missing", "dạ", None, "ambient")
    observations = [
        (short, {"transcript": "", "turn_detected": False}),
        (long, {"transcript": "a b c", "turn_detected": True}),
        (noise, {"turn_detected": True}),
        (missing, {"turn_detected": True, "turn_clipped": True}),
    ]
    result = summarize_quality([(case, "audio", [trace(case, case["case_id"], [turn])])
                                for case, turn in observations])
    region = result["corpus_wer"]["region"]
    assert region["north"]["wer"] == pytest.approx(2 / 5)
    assert region["unknown"]["wer"] is None and region["unknown"]["reason"]
    assert result["corpus_wer"]["noise"]["ambient"]["eligible"] == 2
    detection = result["turn_detection"]
    assert detection["missed"]["rate"] == pytest.approx(1 / 3)
    assert detection["clipped"]["rate"] == 1 and detection["clipped"]["scored"] == 1
    assert detection["clipped"]["eligible"] == 2 and detection["clipped"]["reason"]
    assert detection["noise_trigger"]["events"] == 1


def test_address_resolution_requires_actual_decision_evidence():
    labels = [{"id": name, "expected": {"destination_id": "ga"}} for name in ("a", "b", "c", "d", "e")]
    case = {"case_id": "route", "turns": labels}
    actual = []
    for name, first, final, asked, accepted in [
        ("a", "ga", "ga", 0, True), ("b", None, "ga", 1, True),
        ("c", "khac", "khac", 0, True), ("d", "khac", None, 1, False),
    ]:
        actual.append({"turn_id": name, "address_resolution": {
            "destination_id": {"first_id": first, "final_id": final, "clarification_count": asked, "accepted": accepted}}})
    actual.append({"turn_id": "e", "observed": {"destination_id": "ga"}})
    result = summarize_quality([(case, "transcript", [trace(case, "a1", actual, mode="transcript")])])
    addresses = result["address_resolution"]
    assert addresses["eligible"] == 5 and addresses["scored"] == 4
    assert addresses["counts"] == {"first_pass": 1, "recovered": 1, "wrong_accepted": 1, "unresolved": 1}
    assert addresses["samples"][2] == {"case_id": "route", "mode": "transcript", "turn_id": "c",
                                       "attempt_id": "a1", "slot": "destination_id", "outcome": "wrong_accepted"}


def test_latency_and_component_cost_include_retries_and_require_coverage():
    case = {"case_id": "route", "turns": []}

    def attempt(key, duration, basis, status):
        item = {"amount": duration / 1000, "basis": basis}
        span = {"span_id": key, "turn_id": "talk", "stage": "llm.decode", "status": "observed",
                "data": {"start_ms": 5, "end_ms": 5 + duration, "clock": "perf_counter", "component": "llm"}}
        missing = {"span_id": "point-" + key, "turn_id": "talk", "stage": "tts", "status": "observed",
                   "at_ms": 900, "data": {}}
        prices = {"currency": "USD", "price_revision": "v1", "components": {"llm": item}}
        if status == "completed":
            prices["components"]["tts"] = {"amount": 0, "basis": "measured"}
        return trace(case, key, [], spans=[span, missing], cost=prices, status=status)

    result = summarize_quality([(case, "audio", [attempt("a1", 100, "estimated", "error"),
                                                  attempt("a2", 300, "measured", "completed")])])
    latency = result["component_latency"]
    assert latency["llm"]["p50_ms"] == 200 and latency["llm"]["p95_ms"] == 290
    assert latency["tts"]["p95_ms"] is None and latency["tts"]["reason"]
    costs = result["component_cost"]
    assert costs["llm"]["total_usd"] == pytest.approx(0.4)
    assert costs["tts"]["total_usd"] is None and costs["tts"]["scored"] == 1
    assert costs["tts"]["eligible"] == 2 and costs["tts"]["reason"]
    assert costs["llm"]["samples"][0]["price_revision"] == "v1"
