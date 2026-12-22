import json
from pathlib import Path

import pytest


def test_dataset_examples_validate_and_schema_matches_handoff():
    from eval.release.dataset import SCHEMA, validate_record

    brief = Path("eval/datasets/RELEASE_BENCHMARK_TASK.md").read_text(encoding="utf-8")
    examples = [json.loads(block.split("```", 1)[0]) for block in brief.split("```json\n")[1:]]
    assert examples[-1] == SCHEMA
    for kind, example in zip(("manifest", "speech", "journey", "fixture"), examples):
        validate_record(kind, example)
    journey = examples[2]
    labeled = next(turn for turn in journey["turns"] if "expected_tool_calls" in turn)
    labeled["expected_tool_calls"] = []
    validate_record("journey", journey)
    del labeled["expected_tool_calls"]
    with pytest.raises(ValueError, match="journey"):
        validate_record("journey", journey)
    examples[1]["metrics"].append("tool_call_accuracy")
    with pytest.raises(ValueError, match="speech"):
        validate_record("speech", examples[1])


def test_demo_builds_repeatable_reports_and_compares_paired_metrics(tmp_path):
    from eval.release.cli import main

    assert main(["demo", "--output-dir", str(tmp_path)]) == 0
    baseline = tmp_path / "baseline" / "evaluation.json"
    candidate = tmp_path / "candidate" / "evaluation.json"
    first = json.loads(candidate.read_text(encoding="utf-8"))
    output = tmp_path / "rebuilt.json"
    assert main(["report", "--evidence-dir", str(candidate.parent), "--output", str(output)]) == 0
    assert first == json.loads(output.read_text(encoding="utf-8"))
    comparison = tmp_path / "comparison.json"
    report = json.loads(comparison.read_text(encoding="utf-8"))
    assert report["metrics"]["wer"]["delta"] < 0
    assert report["verdict"]["status"] == "INCONCLUSIVE"
    assert first["traces"]
    assert baseline.exists()


def test_seed_comparison_measures_the_full_catalog_and_keeps_attempt_evidence(tmp_path):
    from eval.release.cli import main
    from eval.release.dataset import digest
    from eval.release.scoring import METRICS

    demo = tmp_path / "evidence"
    viewer = tmp_path / "viewer"
    assert main(["demo", "--profile", "seed", "--output-dir", str(demo), "--viewer-assets", str(viewer)]) == 0
    comparison = json.loads((viewer / "comparison.json").read_text(encoding="utf-8"))
    assert comparison["comparable"] is True
    assert comparison["verdict"]["status"] == "INCONCLUSIVE"
    assert set(comparison["metrics"]) == METRICS.keys()
    metrics = comparison["metrics"]
    assert all(metric["baseline"] is not None and metric["candidate"] is not None for metric in metrics.values())
    assert metrics["wer"]["delta"] < 0
    for key in ("response_latency", "stt_latency", "booking_completion_time"):
        for side in ("baseline", "candidate"):
            assert metrics[f"{key}_ms"][f"{side}_samples"] == metrics[f"{key}_p50_ms"][f"{side}_samples"]
    for side in ("baseline", "candidate"):
        release = comparison[side]
        assert release["sample"]["planned"] >= 20
        assert {row["mode"] for row in release["cases"]} == {"audio", "transcript"}
        assert any(row["scenario_result"] == "fail" for row in release["cases"])
        assert any(len(row["attempts"]) > 1 for row in release["cases"])
        assert all(digest(viewer / side / ref["path"]) == ref["sha256"] for ref in release["traces"].values())


def test_runtime_and_capability_must_match_even_if_driver_completes():
    from eval.release.runner import build_matches, capability_gap

    backend = {"git_sha": "a" * 40, "digest": "0" * 64}
    frontend = {"git_sha": "b" * 40, "digest": "1" * 64}
    assert not build_matches({"backend": backend, "frontend": frontend}, {"backend": backend}, True)
    assert build_matches({"backend": backend}, {"backend": backend}, False)
    case = {"turns": [{"action": {"kind": "OPERATOR_CLAIM"}}]}
    caps = {"actions": ["SAY"], "fixtures": True, "faults": [], "measurements": []}
    assert "OPERATOR_CLAIM" in capability_gap(case, {"faults": []}, caps)


def test_partition_and_retry_share_a_single_budget():
    from eval.release.runner import can_reserve

    ledger = [{"partition": "a", "reserve": {"attempts": 1, "stt_seconds": 4}}]
    limits = {"attempts": 2, "stt_seconds": 5}
    assert can_reserve(ledger, {"attempts": 1, "stt_seconds": 1}, limits)
    assert not can_reserve(ledger, {"attempts": 1, "stt_seconds": 2}, limits)


def test_required_journey_evidence_cannot_mix_attempts_or_pass_without_consent():
    from eval.release.report import evaluate_case

    gold = {"turns": [{"id": "confirm", "expected": {"booking_count": 1}}],
            "expected_outcome": {"booking_count": 1, "booking_code": "PRESENT"}}
    first = {"execution_status": "completed", "observation": {
        "turns": [{"turn_id": "confirm", "observed": {"booking_count": 1}}],
        "outcome": {"booking_count": 1, "booking_code": "PRESENT"}}}
    second = {"execution_status": "error", "observation": {"transaction_verified": True,
               "booking_before_consent": False, "outcome": {"booking_count": 1}}}
    assert evaluate_case(gold, [first, second], {}, "qa") == "inconclusive"
    first["observation"].update(transaction_verified=True, booking_before_consent=False)
    assert evaluate_case(gold, [first, second], {}, "qa") == "pass"
    first["observation"]["outcome"]["booking_code"] = "ABSENT"
    assert evaluate_case(gold, [first, second], {}, "qa") == "fail"


def test_comparison_cannot_turn_fixture_into_release_pass(tmp_path):
    from eval.release.compare import compare_reports
    from eval.release.demo import run_demo

    run_demo(tmp_path)
    before, after, policy = (json.loads((tmp_path / path).read_text(encoding="utf-8")) for path in
                              ("baseline/evaluation.json", "candidate/evaluation.json", "policy.json"))
    after["verdict"] = {"status": "PASS", "reasons": []}
    assert compare_reports(before, after, policy)["verdict"]["status"] == "INCONCLUSIVE"
    missing = after["metrics"]["wer"]
    missing.update(status="not_measured", value=None, sample_count=0, numerator=0, denominator=0,
                   evidence=[], contributions=[], reason="Missing transcript")
    paired = compare_reports(before, after, policy)["metrics"]["wer"]
    assert (paired["baseline"], paired["candidate"], paired["delta"], paired["paired_cases"]) == (0.25, None, None, 0)

    before["metrics"]["wer"]["value"] = 0
    with pytest.raises(ValueError, match="wer aggregate"):
        compare_reports(before, after, policy)
    before["metrics"]["wer"]["contributions"][0]["samples"] = [{"value": 0.25}]
    with pytest.raises(ValueError, match="wer malformed"):
        compare_reports(before, after, policy)


def test_loader_rejects_changed_wav_before_any_execution(tmp_path):
    from eval.release.dataset import load_dataset
    from eval.release.demo import _dataset

    dataset = _dataset(tmp_path)
    assert load_dataset(tmp_path / "manifest.json").sha256 == dataset.sha256
    source = next(iter(dataset.audio_paths.values()))
    wav_bytes = source.read_bytes()
    source.write_bytes(wav_bytes[:-1] + b"\xff")
    with pytest.raises(ValueError, match="WAV SHA-256 mismatch"):
        load_dataset(tmp_path / "manifest.json")


def test_partitioned_qa_path_verifies_driver_usage_and_exports_shareable_report(tmp_path):
    from eval.release.demo import _dataset
    from eval.release.evidence import read_json
    from eval.release.report import build_report
    from eval.release.runner import ProcessDriver, run_release

    dataset = _dataset(tmp_path / "dataset")
    driver_file = tmp_path / "driver.py"
    driver_file.write_text('''
import json, sys

request = json.load(sys.stdin)
runtime = {"backend": {"git_sha": "a" * 40, "digest": "a" * 64}}
profile = {"stt_provider": "Google", "private_model": "internal-model-name"}
if request["action"] == "preflight":
    response = {"environment": request["environment"], "qa_conditions": request["qa_conditions"],
                "qa_isolated": True, "quota_enforced": True, "budget_dimensions": ["stt_requests"],
                "modes": {"audio": {"measurements": ["speech", "turn_detection"]}}}
else:
    response = {"usage": {"attempts": 1, "stt_requests": 1}, "observation": {"turns": [{
        "turn_id": "speech", "transcript": request["case"]["reference_text"], "turn_detected": False,
        "speech_end_ms": 700, "transcript_final_ms": 900}]}, "spans": [{"span_id": "stt", "turn_id": "speech",
        "stage": "stt", "status": "observed", "at_ms": 900, "data": {}}]}
json.dump({**response, "runtime": runtime, "provider_profile": profile}, sys.stdout)
''', encoding="utf-8")
    driver = ProcessDriver(driver_file, 10)
    plan_root = tmp_path / "run"
    policy = {"version": "test", "description": "Synthetic QA protocol test",
              "required_cases": [{"case_id": "sample-speech", "mode": "audio"}], "required_metrics": ["wer"],
              "thresholds": {}, "allowed_provider_changes": []}
    plan = {"environment": "test-qa", "qa_conditions": {"fixtures": "test"}, "batch": "test-batch",
            "evidence_dir": str(plan_root), "harness": driver.identity(), "limits": {"attempts": 1, "stt_requests": 1},
            "release": {"id": "test-release", "git_sha": "a" * 40, "builds": {
                "backend": {"git_sha": "a" * 40, "digest": "a" * 64}},
                "provider_profile": {"stt_provider": "Google", "private_model": "internal-model-name"}},
            "partitions": {"a": [{"case_id": "sample-speech", "mode": "audio", "reserve": {"attempts": 1, "stt_requests": 1}}],
                           "b": [{"case_id": "sample-noise", "mode": "audio", "reserve": {"attempts": 1, "stt_requests": 1}}]}}
    for partition in ("a", "b"):
        run_release(dataset, policy, plan, "test-release", "a" * 40, "test-batch", plan_root, driver, partition)
    assert len(read_json(plan_root / "ledger.json")) == 1
    shareable = build_report(plan_root, shareable=True)
    assert shareable["verdict"]["status"] == "PASS"
    assert shareable["sample"]["not_run"] == 1
    assert "internal-model-name" not in json.dumps(shareable)
    assert shareable["release"]["provider_profile"]["stt_provider"] == "google"
    public_notes = {row["case_id"]: row["description"] for row in shareable["cases"]}
    assert public_notes["sample-noise"] == "Chỉ có tiếng ồn, khách im lặng"
    assert public_notes["sample-speech"] == "Giọng nói trong môi trường yên tĩnh"
    assert "Recorded transcript and latency fixture" not in json.dumps(shareable)
    private = build_report(plan_root)
    assert next(row for row in private["diagnostics"]["cases"] if row["case_id"] == "sample-speech")[
        "description"
    ] == "Recorded transcript and latency fixture"
    with pytest.raises(ValueError, match="pinned"):
        run_release(dataset, policy, plan, "test-release", "a" * 40, "test-batch", tmp_path / "other", driver)


def test_budget_overrun_retains_observed_transaction_and_trace():
    from eval.release.runner import _attempt

    component = {"git_sha": "a" * 40, "digest": "a" * 64}
    spans = [{"span_id": "s1"}]
    observation = {"transaction_verified": True, "outcome": {"booking_count": 2}}

    def driver(_):
        return {"runtime": {"backend": component}, "provider_profile": {}, "usage": {"attempts": 2},
                "spans": spans, "observation": observation}

    attempt = _attempt(driver, {}, {"browser": False, "reserve": {"attempts": 1}},
                       {"builds": {"backend": component}, "provider_profile": {}}, "qa")
    _, recorded_spans, recorded_observation, _, verified, status, failure, _ = attempt
    assert (recorded_spans, recorded_observation, verified, status, failure) == (spans, observation, True, "error", "budget")


def test_direct_stt_rejects_insufficient_quota_before_provider_call(tmp_path):
    from eval.release.demo import _dataset
    from eval.release.qa_stt import run_stt_attempt

    dataset = _dataset(tmp_path / "dataset")
    speech = dataset.speech["sample-speech"]
    request = {"case": speech, "mode": "audio", "fixture": {}, "browser": False,
               "audio": {speech["audio_ref"]: str(dataset.audio_paths[speech["audio_ref"]])},
               "reservation": {"attempts": 1, "stt_requests": 1, "stt_seconds": 0}}

    def unexpected_provider_call(*_):
        pytest.fail("A provider must never run without an approved reservation")

    response = run_stt_attempt(request, unexpected_provider_call)
    assert response["failure_kind"] == "budget"
    assert response["usage"] == {"attempts": 1, "stt_requests": 0, "stt_seconds": 0}
