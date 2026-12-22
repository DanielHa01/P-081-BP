import json
from pathlib import Path

import pytest

from eval.release.cli import prepare_plan
from eval.release.compare import compare_regions
from eval.release.dataset import load_dataset
from eval.release.qa_suite import dispatch
from eval.release.report import build_report, summarize_diagnostics
from eval.release.scoring import turn_scores


def test_handoff_template_can_prepare_a_pinned_plan(tmp_path):
    dataset = load_dataset(Path("eval/datasets/golden-starter/manifest.json"))
    build = {"git_sha": "a" * 40, "digest": "b" * 64}
    pre = {"runtime": {"backend": build}, "provider_profile": {"stt_provider": "google"},
           "environment": "qa", "qa_conditions": {"device": "test"}, "harness": build,
           "budget_dimensions": ["requests"]}
    reservation = {"attempts": 1, "requests": 3}
    plan = prepare_plan(dataset, pre, {"reservations": {"journey/transcript": reservation},
                        "limits": reservation}, "candidate", "sample", tmp_path)
    assert plan["partitions"]["journey-transcript"][0]["case_id"] == "route-edit"
    assert plan["release"]["git_sha"] == build["git_sha"]


def test_suite_selects_speech_driver_and_preserves_reserved_dimensions():
    def driver(name, request):
        assert name == "stt"
        fields = {"runtime": {"backend": {}}, "provider_profile": {"stt_model": "test"}}
        if request["action"] == "preflight":
            return {**fields, "qa_conditions": {"locale": "vi"}, "budget_dimensions": ["stt_seconds"]}
        assert request["reservation"] == {"attempts": 1, "stt_seconds": 2}
        return {**fields, "usage": request["reservation"]}

    request = {"case": {"reference_text": "xin chào"}, "action": "attempt", "environment": "qa",
               "release": {"builds": {"backend": {}}, "provider_profile": {"stt_model": "test", "llm_model": "demo"}},
               "qa_conditions": {"stt": {"locale": "vi"}}, "reservation": {"attempts": 1, "stt_seconds": 2, "llm": 1}}
    assert dispatch(request, driver)["usage"] == {"attempts": 1, "stt_seconds": 2, "llm": 0}
    request["qa_conditions"]["stt"] = {}
    with pytest.raises(ValueError, match="changed"):
        dispatch(request, driver)


def test_seed_report_links_quality_to_turn_and_charges_retry(tmp_path):
    from eval.release.demo import run_demo

    run_demo(tmp_path, profile="seed")
    baseline = build_report(tmp_path / "baseline")
    diagnostics = baseline["diagnostics"]
    assert diagnostics["paired_intent"]["correct_text_only"] >= 1
    assert any(row["region"] == "central" and row["reference_words"] for row in diagnostics["wer_by_region"])
    metric = baseline["metrics"]["cost_per_successful_request_usd"]
    traces = [json.loads(p.read_text(encoding="utf-8")) for p in (tmp_path / "baseline/traces").glob("*.json")]
    assert metric["numerator"] == pytest.approx(sum(t["observation"]["cost"] for t in traces if "turns" in t["gold"]))
    assert "diagnostics" not in build_report(tmp_path / "baseline", shareable=True)
    assert all(row["delta"] is None for row in compare_regions(baseline, baseline, False))


def test_pairing_stops_when_states_diverge_and_empty_stt_scores_deletions():
    case = {"reference_text": "đặt xe", "expected": {}}
    assert turn_scores(case, "audio", {"turns": [{"transcript": ""}]})[0]["deletions"] == 2
    rows = []
    for mode in ("audio", "transcript"):
        turns = [{"turn_id": str(i), "checks": {"intent": True}, "expected_intent": "BOOK",
                  "state_before": mode if i == 1 else "same"} for i in range(3)]
        rows.append({"case_id": "demo", "mode": mode, "kind": "journey", "attempt_id": mode, "turns": turns})
    assert summarize_diagnostics(rows)["paired_intent"]["scored"] == 1
