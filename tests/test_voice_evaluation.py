import json

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from eval.voice import voice_replay


def test_runner_exports_auditable_metrics_without_private_content(tmp_path, monkeypatch):
    batch = tmp_path / "test-batch"
    batch.mkdir(mode=0o700)
    output = tmp_path / "evaluation.json"
    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", tmp_path)
    for index, (case, mode, result) in enumerate([
        ("book", "audio", "PASS"), ("hold", "transcript", "NOT_EVALUATED"),
    ]):
        turn = {"id": "request", "checkpoint": "booked" if case == "book" else "reply", "status": "passed",
                "reference": "private reference three four five", "db_booking_count": int(case == "book"),
                "observed": {"turn_id": "private-id", "transcript": "private reference three four", "elapsed_ms": 24,
                             "text": "private agent reply"}}
        audio_turn = {**turn, "id": "confirm", "reference": "yes", "observed": {"transcript": "no"}}
        payload = {"schema_version": "2.1", "run_id": f"private-{index}", "batch": batch.name, "case": case,
                   "mode": mode, "started_at": f"2026-11-25T10:00:0{index}+00:00", "product_result": result,
                   "execution_status": "passed" if case == "book" else "provider_failed", "baseline_validity": "VALID",
                   "failure_kind": None if case == "book" else "PROVIDER", "final_db_booking_count": int(case == "book"),
                   "runtime_sha256": "a" * 64, "manifest_sha256": "b" * 64, "manifest_schema_sha256": "c" * 64,
                   "profile": {"llm": "openai/gpt-oss-20b", "map": "MAPBOX_VALHALLA"},
                   "turns": [turn, audio_turn] if mode == "audio" else [turn], "backend_trace": [
                       {"stage": "voice.turn.submitted", "at_unix_ms": 10, "turn_id": "private-id"},
                       {"stage": "voice.first_chunk", "at_unix_ms": 30, "turn_id": "private-id"},
                       {"stage": "google.stt.rpc", "at_unix_ms": 35, "turn_id": "private-id", "ok": True, "elapsed_ms": 4},
                   ]}
        (batch / f"{index}.private.json").write_text(json.dumps(payload), encoding="utf-8")

    from eval.voice.reporting.export import SCHEMA_PATH, main

    assert main(["--batch", batch.name, "--output", str(output), "--expect", "book:audio",
                 "--expect", "hold:transcript", "--expect", "missing:transcript"]) == 0

    raw = output.read_text(encoding="utf-8")
    report = json.loads(raw)
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    validator.validate(report)
    assert not validator.is_valid({**report, "schema_version": "1.0"})
    assert not validator.is_valid({**report, "extra": True})
    assert report["schema_version"] == "3.0"
    assert all(value not in raw for value in ("private reference", "private agent reply", "private-id", "private-0"))
    by_mode = {cohort["mode"]: cohort for cohort in report["run"]["cohorts"]}
    audio, transcript = by_mode["audio"], by_mode["transcript"]
    assert audio["providers"]["llm"]["model"] == "openai/gpt-oss-20b"
    audio_id, transcript_id = audio["id"], transcript["id"]
    metrics = report["metrics"]
    wer = metrics["wer"]["by_cohort"][audio_id]
    assert (wer["numerator"], wer["denominator"], wer["value"]) == (2, 6, 0.333333)
    assert metrics["wer"]["prd_stage"] == "POC"
    assert metrics["booking_task_success_rate"]["by_cohort"][audio_id]["numerator"] == 1
    assert metrics["submit_to_first_chunk_ms"]["by_cohort"][audio_id]["value"]["p95"] == 20
    assert report["not_measured"]["response_latency_ms"]["prd_stage"] == "MVP"
    assert transcript_id not in metrics["wer"]["by_cohort"]
    coverage = report["sample"]["by_cohort"][transcript_id]
    assert coverage["planned"] == 2 and coverage["scored"] == 0
    assert coverage["missing_cases"] == ["missing"]
    assert coverage["provider_failed_attempts"] == 1
    attempt = report["cases"][0]["attempts"][0]
    assert attempt["turns"][0]["checkpoint"] == "booked"
    assert "events" not in attempt["turns"][0] and "trace" not in attempt
    assert "transcript" not in attempt["turns"][0]
    assert wer["evidence_refs"][0] == {"attempt_id": attempt["id"], "turn_id": "request"}
    assert metrics["stt_call_latency_ms"]["by_cohort"][audio_id]["evidence_refs"] == [
        {"attempt_id": attempt["id"], "turn_id": "request", "sequence": 3},
    ]
    observations = attempt["turns"][0]["observed"]
    assert observations["google_stt_rpc"] == [{"sequence": 3, "elapsed_ms": 4}]
    assert observations["submit_to_first_chunk_ms"] == 20
    assert observations["word_errors"] == 1 and observations["reference_words"] == 5
    attempt["execution"]["started_at"] = "invalid-timestamp"
    assert not validator.is_valid(report)
    report = json.loads(raw)
    report["metrics"]["wer"]["by_cohort"][audio_id]["evidence_refs"].clear()
    assert not validator.is_valid(report)

    private_output = batch / "evaluation.json"
    assert main(["--batch", batch.name, "--output", str(private_output), "--include-transcripts"]) == 0
    private = json.loads(private_output.read_text(encoding="utf-8"))
    validator.validate(private)
    private_attempt = private["cases"][0]["attempts"][0]
    assert private_attempt["trace_file"] == "0.private.json"
    assert private_attempt["turns"][0]["transcript"]["customer_observed"] == "private reference three four"
    assert private_attempt["turns"][0]["transcript"]["agent_reply"] == "private agent reply"
    with pytest.raises(SystemExit):
        main(["--batch", batch.name, "--output", str(tmp_path / "outside.json"), "--include-transcripts"])
    assert not (tmp_path / "outside.json").exists()

    def failed_replay(arguments):
        assert arguments == ["--mode", "transcript", "--allow-live", "--batch", batch.name]
        return 1

    monkeypatch.setattr(voice_replay, "main", failed_replay)
    replay_output = tmp_path / "after-replay.json"
    replay_command = ["--batch", batch.name, "--output", str(replay_output), "--replay", "--mode", "transcript", "--allow-live"]
    assert main(replay_command) == 1
    validator.validate(json.loads(replay_output.read_text(encoding="utf-8")))
    assert {item.name for item in batch.iterdir()} == {"0.private.json", "1.private.json", "evaluation.json"}
    with pytest.raises(SystemExit) as error:
        main(["--batch", batch.name, "--output", str(tmp_path / "legacy.json"),
              "--replay", "--allow-live", "--export-results"])
    assert error.value.code == 2
    assert not (tmp_path / "legacy.json").exists()


def test_historical_report_keeps_versions_and_attempts_separate():
    from eval.voice.reporting.export import build_report

    rows = [{"case": "book", "mode": "transcript", "runtime_sha256": version * 64,
             "manifest_sha256": "c" * 64, "started_at": f"2026-11-25T10:00:0{index}+00:00",
             "product_result": result, "failure_kind": failure, "baseline_validity": "VALID"}
            for index, (version, result, failure) in enumerate([
                ("a", "PASS", None), ("a", "NOT_EVALUATED", "PROVIDER"), ("b", "FAIL", "PRODUCT"),
            ])]
    traces = [{**row, "turns": [], "session_events": [], "unassigned_events": []} for row in rows]
    report = build_report("historical", rows, traces)

    assert len(report["cases"]) == 1
    assert len({attempt["id"] for attempt in report["cases"][0]["attempts"]}) == 3
    first, second = [cohort["id"] for cohort in report["run"]["cohorts"]]
    assert report["sample"]["by_cohort"][first]["attempts"] == 2 and report["sample"]["planned"] is None
    assert first not in report["metrics"]["scenario_pass_rate"]["by_cohort"]
    assert report["metrics"]["scenario_pass_rate"]["by_cohort"][second]["value"] == 0
    assert "no_scored_booking_cases" in report["not_measured"]["booking_task_success_rate"]["reasons"]


def test_declared_suite_ignores_unplanned_attempts_and_flags_a_changed_audio_fixture():
    from eval.voice.reporting.export import build_report

    rows = []
    traces = []
    for index, (case, audio_hash) in enumerate([
        ("planned", "a" * 64), ("planned", "b" * 64), ("extra", "c" * 64),
    ]):
        extra = case == "extra"
        row = {"case": case, "mode": "audio", "runtime_sha256": "d" * 64,
               "started_at": f"2026-11-25T10:00:0{index}+00:00", "baseline_validity": "VALID",
               "product_result": "NOT_EVALUATED" if extra else "PASS", "failure_kind": "PROVIDER" if extra else None}
        rows.append(row)
        traces.append({**row, "turns": [{"id": "fixture", "checkpoint": "reply", "audio_sha256": audio_hash}]})

    report = build_report("test-batch", rows, traces, expected=[("planned", "audio")])

    assert report["sample"]["planned_cases"] == ["planned:audio"]
    assert [(case["case_id"], case["in_plan"], len(case["attempts"])) for case in report["cases"]] == [
        ("planned", True, 2), ("extra", False, 1),
    ]
    cohort = report["run"]["cohorts"][0]["id"]
    assert report["sample"]["by_cohort"][cohort]["attempts"] == 2
    assert report["metrics"]["provider_failure_rate"]["by_cohort"][cohort]["value"] == 0
    assert report["sample"]["by_cohort"][cohort]["input_conflicts"] == ["planned"]
    assert "scenario_pass_rate" not in report["metrics"]
