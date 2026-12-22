"""Scoring cases with independent gold labels and runtime observations."""

import pytest

from eval.release import scoring


def attempt(**observation):
    return {"execution_status": "completed", "failure_kind": None, "observation": observation}


def test_micro_wer_uses_total_words_instead_of_mean_turn_rates():
    case = {
        "metrics": ["wer"],
        "turns": [
            {"id": "a", "customer_reference": "Đặt xe"},
            {"id": "b", "customer_reference": "Tôi muốn đi đến sân bay Nội Bài"},
        ],
    }
    observations = [
        {"turn_id": "a", "transcript": "Xe."},
        {"turn_id": "b", "transcript": "Tôi muốn đi đến sân bay Nội Bình."},
    ]
    samples = scoring.score_case(case, "audio", [attempt(turns=observations)])["wer"]
    assert sum(item["numerator"] for item in samples) == 2
    assert sum(item["denominator"] for item in samples) == 10
    assert "wer" not in scoring.score_case(case, "transcript", [attempt(turns=observations)])


def test_no_vehicle_can_pass_scenario_without_counting_as_successful_booking():
    case = {
        "metrics": ["scenario_pass_rate", "booking_task_success_rate", "transaction_error_rate"],
        "expected_outcome": {"booking_count": 0, "reply_kind": "NO_VEHICLE"},
        "turns": [],
    }
    samples = scoring.score_case(case, "audio", [
        attempt(outcome={"booking_count": 0, "reply_kind": "NO_VEHICLE"}),
    ])
    assert samples["scenario_pass_rate"] == [{"numerator": 1, "denominator": 1}]
    assert samples["booking_task_success_rate"] == [{"numerator": 0, "denominator": 1}]
    assert samples["transaction_error_rate"] == [{"numerator": 0, "denominator": 1}]


def test_response_latency_requires_useful_client_playback_marker():
    case = {"reference_text": "Đi ngay", "metrics": ["stt_latency_ms", "response_latency_ms"]}
    turn = {"speech_end_ms": 1000, "transcript_final_ms": 1080, "rpc_latency_ms": 31, "wire_latency_ms": 50}
    samples = scoring.score_case(case, "audio", [attempt(turns=[turn])])
    assert samples["stt_latency_ms"] == [{"value": 80}]
    assert samples["rpc_latency_ms"] == [{"value": 31}]
    assert samples["wire_latency_ms"] == [{"value": 50}]
    assert "response_latency_ms" not in samples

    turn["useful_playback_ms"] = 1300
    assert scoring.score_case(case, "audio", [attempt(turns=[turn])])["response_latency_ms"] == [{"value": 300}]
    assert "response_latency_ms" not in scoring.score_case(case, "transcript", [attempt(turns=[turn])])


@pytest.mark.parametrize(
    ("calls", "complete", "expected_ratio"),
    [
        ([{"operation": "quote", "arguments": {"destination_id": "new", "session_id": "live-id"}}], True, (1, 1)),
        ([{"operation": "quote", "arguments": {"destination_id": "old"}}], True, (0, 1)),
        ([], True, (0, 1)),
        ([{"operation": "extra", "arguments": {}}, {"operation": "quote", "arguments": {"destination_id": "new"}}],
         True, (0, 2)),
        ([], False, None),
    ],
)
def test_ordered_tool_calls_require_expected_canonical_arguments(calls, complete, expected_ratio):
    case = {
        "metrics": ["tool_call_accuracy"],
        "turns": [{"id": "route", "expected_tool_calls": [
            {"operation": "quote", "arguments": {"destination_id": "new"}},
        ]}],
    }
    observation = {
        "turn_id": "route", "tool_calls": calls, "tool_trace_complete": complete,
        "expected_tool_calls": case["turns"][0]["expected_tool_calls"],
    }
    samples = scoring.score_case(case, "transcript", [attempt(turns=[observation])])
    if expected_ratio is None:
        assert "tool_call_accuracy" not in samples
    else:
        numerator, denominator = expected_ratio
        assert samples["tool_call_accuracy"] == [{"numerator": numerator, "denominator": denominator}]


def test_explicit_empty_tool_label_requires_an_observed_empty_trace():
    case = {"metrics": ["tool_call_accuracy"], "turns": [{"id": "reject", "expected_tool_calls": []}]}
    turn = {"turn_id": "reject", "tool_trace_complete": True, "tool_calls": []}
    samples = scoring.score_case(case, "transcript", [attempt(turns=[turn])])
    assert samples["tool_call_accuracy"] == [{"numerator": 1, "denominator": 1}]
    turn["tool_calls"] = [{"operation": "confirm_booking", "arguments": {}}]
    samples = scoring.score_case(case, "transcript", [attempt(turns=[turn])])
    assert samples["tool_call_accuracy"] == [{"numerator": 0, "denominator": 1}]


def test_quality_uses_first_scorable_attempt_and_provider_counts_use_all_attempts():
    case = {"metrics": ["scenario_pass_rate"], "turns": [], "expected_outcome": {"booking_count": 1}}
    attempts = [
        {"execution_status": "error", "failure_kind": "provider", "observation": {}},
        attempt(outcome={"booking_count": 0}),
        attempt(outcome={"booking_count": 1}),
    ]
    scores = scoring.score_case(case, "transcript", attempts)
    assert scores["scenario_pass_rate"] == [{"numerator": 0, "denominator": 1}]
    assert scores["provider_failure_rate"] == [
        {"numerator": 1, "denominator": 1},
        {"numerator": 0, "denominator": 1},
        {"numerator": 0, "denominator": 1},
    ]


def test_slot_totals_require_observations_and_preserve_explicit_null():
    case = {
        "metrics": ["slot_accuracy", "address_accuracy", "intent_accuracy"],
        "reference_text": "Đón tôi ở ga",
        "expected": {"intent": "BOOK", "slots": {"pickup_id": "station", "destination_id": None, "vehicle_seats": 4}},
    }
    first = attempt(turns=[{"observed": {"pickup_id": "library", "destination_id": None}}])
    second = attempt(turns=[{
        "observed": {"pickup_id": "station", "destination_id": None, "vehicle_seats": 4, "intent": "BOOK"}
    }])
    scores = scoring.score_case(case, "audio", [first, second])
    assert "intent_accuracy" not in scores
    assert "slot_accuracy" not in scores
    assert scores["address_accuracy"] == [{"numerator": 1, "denominator": 2}]
    complete_scores = scoring.score_case(case, "audio", [second])
    assert complete_scores["intent_accuracy"] == [{"numerator": 1, "denominator": 1}]
    assert complete_scores["slot_accuracy"] == [{"numerator": 3, "denominator": 3}]


def test_scenario_result_uses_per_turn_state_and_can_prove_a_failure_in_partial_evidence():
    case = {
        "metrics": ["scenario_pass_rate", "transaction_error_rate"],
        "expected_outcome": {"booking_count": 1},
        "turns": [{"id": "pending", "expected": {"booking_count": 0, "confirmation_sent": False}}],
    }
    scores = scoring.score_case(case, "transcript", [attempt(outcome={"booking_count": 1})])
    assert "scenario_pass_rate" not in scores
    assert "transaction_error_rate" not in scores

    scores = scoring.score_case(case, "transcript", [
        attempt(turns=[{"turn_id": "pending", "observed": {"booking_count": 1}}]),
    ])
    assert scores["scenario_pass_rate"] == [{"numerator": 0, "denominator": 1}]
    assert scores["transaction_error_rate"] == [{"numerator": 1, "denominator": 1}]
