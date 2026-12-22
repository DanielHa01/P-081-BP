import json

import pytest

from eval.address_ab.compare import CASES, examples, jev_payload, jev_verdict, paired


def test_address_pack_exercises_all_decisions_and_candidate_ranks():
    cases = list(examples(CASES))
    assert {expected["action"] for _, _, expected in cases} == {"PROPOSE", "ASK", "KEEP", "NO_MATCH"}
    assert {int(expected["ids"][0].split("-")[1]) for _, _, expected in cases
            if expected["action"] == "PROPOSE"} == {1, 2, 3}
    for case, _, expected in cases:
        assert sorted(set(case["matches"])) == case["matches"]
        assert all(1 <= i <= len(case["candidates"]) for i in case["matches"])
        assert (expected["action"] == "PROPOSE") == (len(expected["ids"]) == 1)


def test_jev_maps_only_answers_for_the_active_endpoint():
    _, state, expected = next(examples(CASES))
    payload = jev_payload(state)
    assert set(payload["state"]["endpoints"]) == {"pickup"}
    assert "matches" not in payload["state"] and "expected" not in payload["state"]
    answers = {k: {"type": "choice", "choice": "ASSESS" if k == "pickup" else "MATCH"}
               for k in payload["questions"]}
    result = jev_verdict(state, payload, {"answers": answers})
    assert result == {"pickup": expected, "dropoff": {"action": "KEEP", "ids": []}}
    del answers["pickup-1"]
    with pytest.raises(ValueError):
        jev_verdict(state, payload, {"answers": answers})


@pytest.mark.parametrize("changes", [
    {"matches": [True]}, {"matches": [2, 1]}, {"matches": [1, 1]},
    {"action": "ASK", "matches": [1]}, {"candidates": ["ab"]}, {"description": ""},
])
def test_invalid_frozen_case_stops_before_scoring(tmp_path, changes):
    case = json.loads(CASES.read_text(encoding="utf-8").splitlines()[0])
    path = tmp_path / "invalid.jsonl"
    path.write_text(json.dumps({**case, **changes}), encoding="utf-8")
    with pytest.raises(ValueError):
        list(examples(path))


def test_unavailable_provider_is_not_counted_as_model_disagreement():
    rows = [{"case_id": "a", "provider": "jev", "correct": False, "error": "Timeout"},
            {"case_id": "a", "provider": "deepseek", "actual": {"action": "ASK"}, "correct": True},
            {"case_id": "b", "provider": "deepseek", "actual": {"action": "ASK"}, "correct": False},
            {"case_id": "b", "provider": "jev", "actual": {"action": "KEEP"}, "correct": True}]
    result = paired(rows)
    assert result["completed_by_both"] == result["incomplete_pairs"] == result["only_jev_correct"] == 1
    assert result["disagree"] == ["b"]


def test_invalid_model_output_counts_against_provider_in_pair():
    rows = [{"case_id": "a", "provider": "jev", "correct": False, "failure_kind": "invalid_output"},
            {"case_id": "a", "provider": "deepseek", "actual": {"action": "ASK"}, "correct": True}]
    result = paired(rows)
    assert result["responses_from_both"] == result["only_deepseek_correct"] == 1
    assert result["incomplete_pairs"] == result["completed_by_both"] == 0
