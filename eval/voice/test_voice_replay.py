"""Offline checks for the backend replay harness."""

import asyncio
import base64
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from eval.voice import voice_replay
from eval.voice.voice_replay import (
    BehaviorError,
    FrameReadback,
    ReplayError,
    check_clarification,
    error_rate,
    main,
    phrases_present,
    qa_database,
)


def test_transcript_preflight_needs_neither_wav_nor_live_config(tmp_path):
    output = tmp_path / "transcript.json"
    assert main(["--preflight", "--mode", "transcript", "--output", str(output)]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["execution_status"] == "ready"
    assert report["playback"] == "SIMULATED"
    assert report["product_result"] == "NOT_EVALUATED"
    assert len(report["turns"]) == 4
    assert report["booking"] is None


def test_answering_place_lists_is_recorded_and_limited_to_transcript_mode(tmp_path):
    output = tmp_path / "lists.json"
    assert main(["--preflight", "--mode", "transcript", "--answer-candidate-lists", "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["answer_candidate_lists"] is True
    with pytest.raises(SystemExit, match="2"):
        main(["--preflight", "--mode", "audio", "--answer-candidate-lists", "--audio-dir", str(tmp_path),
              "--output", str(tmp_path / "audio.json")])


def test_transcript_preflight_records_optional_provider_pacing(tmp_path):
    output = tmp_path / "paced.json"
    arguments = ["--preflight", "--mode", "transcript", "--output", str(output), "--turn-gap-seconds"]
    with pytest.raises(SystemExit, match="2"):
        main([*arguments, "61"])
    assert main([*arguments, "22"]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["turn_gap_seconds"] == 22
    assert report["execution_status"] == "ready"


def test_false_affirm_injection_neutralizes_typed_route_updates():
    unsafe = {"route_updates": {"pickup": {"operation": "SET", "query": "test"}}}
    fault = voice_replay.false_booking_affirm(unsafe, "yes")
    neutral = {"operation": "KEEP", "query": None, "number": None, "name": None, "evidence": None}
    assert fault["route_updates"] == {"pickup": neutral, "dropoff": neutral}


def test_candidate_list_and_selection_require_exact_acked_order():
    first, second, list_id, response = [str(uuid4()) for _ in range(4)]
    scope = {"mode": "BOOK", "slot": "pickup", "list_id": list_id, "offered_ids": f"{first},{second}",
             "context_revision": 2}
    offered = {"stage": "graph.candidate_list.offered", **scope}
    ack = {"stage": "voice.playback.candidate_list_ack", "recorded": True, "response_id": response}
    received = {"response_id": response, "context_revision": None}
    expected = {"mode": "BOOK", "slot": "pickup"}
    proof = asyncio.run(voice_replay.verify_candidate_list(received, [offered], [ack], expected))
    accepted = {"stage": "graph.candidate_list.accepted", **scope, "ordinal": 2, "selected_id": second,
                "response_id": response}
    binding = {"pickup_candidate_id": second}
    voice_replay.verify_candidate_selection([accepted], proof, 2, binding)

    with pytest.raises(voice_replay.MissingEvidenceError):
        asyncio.run(voice_replay.verify_candidate_list(received, [offered], [{**ack, "recorded": False}], expected))
    with pytest.raises(BehaviorError):
        voice_replay.verify_candidate_selection([{**accepted, "selected_id": first}], proof, 2, binding)
    with pytest.raises(BehaviorError):
        voice_replay.verify_candidate_selection([accepted], proof, 2, {"pickup_candidate_id": first})


@pytest.mark.parametrize(("events", "error"), [
    ([{"stage": "eval.groq.http", "status_code": 429}, {"stage": "graph.reply.interpretation_unavailable"}],
     voice_replay.ProviderError),
    ([{"stage": "graph.address_lookup", "mode": "BOOK", "slot": "pickup", "query": "Wrong address"},
      {"stage": "graph.reply.no_pickup_candidates", "pickup_count": 0}], BehaviorError),
    ([{"stage": "graph.address_lookup", "mode": "BOOK", "slot": "pickup", "query": "Bến xe"},
      {"stage": "graph.reply.no_pickup_candidates", "pickup_count": 0}], voice_replay.InconclusiveError),
    ([{"stage": "graph.address_lookup", "mode": "BOOK", "slot": "pickup", "query": "Bến xe"},
      {"stage": "graph.reply.pickup_indistinct_choices", "pickup_count": 2}], voice_replay.InconclusiveError),
    ([{"stage": "graph.address_lookup", "mode": "BOOK", "slot": "pickup", "query": "Bến xe"},
      {"stage": "graph.reply.confirm_route", "pickup_count": 1}], voice_replay.InconclusiveError),
    ([{"stage": "graph.address_lookup", "mode": "BOOK", "slot": "pickup", "query": "Bến xe"},
      {"stage": "graph.reply.pickup_choices", "pickup_count": 2}], BehaviorError),
])
def test_list_checkpoint_checks_dependency_lookup_and_candidates_before_waiting(events, error):
    turn = {
        "checkpoint": "clarification",
        "address_lookups": {"mode": "BOOK", "pickup": "Bến xe"},
        "candidate_list": {"mode": "BOOK", "slot": "pickup"},
        "reply_phrases": ["Số 1", "Số 2"],
    }
    received = {"transcript": "Đón ở Bến xe", "text": "Mời bạn cho biết điểm đón",
                "response_id": "response", "context_revision": None}
    with pytest.raises(error):
        voice_replay.verify_turn_reply(turn, received, events, {}, {}, {})


def test_list_checkpoint_counts_a_refusal_to_use_the_acknowledged_ordinal_as_product():
    proof = {"mode": "BOOK", "slot": "pickup", "offered_ids": "first,second"}
    turn = {"checkpoint": "route-readback", "candidate_selection": {"list_turn": "list", "ordinal": 2}}
    received = {"transcript": "Tôi chọn số hai.", "text": "Bạn chọn điểm đón nào?", "context_revision": None}
    with pytest.raises(BehaviorError, match="acknowledged"):
        voice_replay.verify_turn_reply(turn, received, [], {}, {}, {"list": proof})
    turn["candidate_selection"]["ordinal"] = 3
    with pytest.raises(voice_replay.InconclusiveError, match="ordinal"):
        voice_replay.verify_turn_reply(turn, received, [], {}, {}, {"list": proof})


def test_intake_oracle_detects_altered_query_and_retained_candidate_expiry():
    turn = {"address_lookups": {"mode": "BOOK", "dropoff": "Nội Bài"}, "preserve_slots": ["pickup"]}
    before = {"candidate_sets": {"pickup": {"candidate_set_id": "p", "expires_at": "before"}}}
    event = {"stage": "graph.address_lookup", "mode": "BOOK", "slot": "dropoff", "query": "Nội Bài"}
    voice_replay.verify_address_updates(turn, [event], before, before)
    with pytest.raises(BehaviorError):
        voice_replay.verify_address_updates(turn, [{**event, "query": "Nội Bài, giá bao nhiêu"}], before, before)
    with pytest.raises(BehaviorError):
        voice_replay.verify_address_updates(turn, [event], before, {"candidate_sets": {
            "pickup": {"candidate_set_id": "p", "expires_at": "later"},
        }})


def test_fare_checkpoint_requires_only_the_requested_vehicle():
    turn = {"checkpoint": "clarification", "address_lookups": {"mode": "FARE"}, "vehicle_category": "CAR"}
    received = {"transcript": "Tôi hỏi giá ô tô.", "text": "Giá tham khảo."}
    event = {"stage": "graph.fare.vehicles", "vehicle_category": "CAR", "offered_vehicle_categories": "CAR"}
    voice_replay.verify_turn_reply(turn, received, [event], {}, {}, {})
    with pytest.raises(BehaviorError, match="vehicle"):
        voice_replay.verify_turn_reply(turn, received, [{**event, "offered_vehicle_categories": "CAR,MOTORBIKE"}], {}, {}, {})
    with pytest.raises(voice_replay.MissingEvidenceError, match="vehicle"):
        voice_replay.verify_turn_reply(turn, received, [], {}, {}, {})


def test_audio_preflight_preserves_missing_recording_evidence(tmp_path):
    output = tmp_path / "audio.json"
    arguments = ["--preflight", "--mode", "audio", "--audio-dir", str(tmp_path), "--output", str(output)]
    assert main(arguments) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["execution_status"] == "pending_audio"
    assert report["playback"] == "PCM_VERIFIED_DEVICE_ACK_SIMULATED"
    assert all(turn["status"] == "pending_audio" for turn in report["turns"])
    assert main(arguments) == 1
    assert json.loads(output.read_text(encoding="utf-8")) == report


@pytest.mark.parametrize("dsn", [
    "postgresql://127.0.0.1/gsm08",
    "postgresql://db.example/gsm08_eval_test",
    "postgresql://127.0.0.1/gsm08_eval_test?host=db.example",
    "postgresql://127.0.0.1/gsm08_eval_test?hostaddr=8.8.8.8",
    "postgresql://%ZZ",
])
def test_runner_refuses_non_isolated_dsn(dsn):
    with pytest.raises(ReplayError):
        qa_database(dsn)


def test_loopback_qa_dsn_can_be_used():
    assert qa_database("postgresql://127.0.0.1:55432/gsm08_eval_test") == "gsm08_eval_test"


def test_readback_requires_matching_binding_and_every_pcm_frame_before_ack():
    response_id = str(uuid4())
    response = FrameReadback(response_id, 5)
    pcm = base64.b64encode(bytes(640)).decode()
    scope = {"response_id": response_id, "audio_epoch": 5}

    with pytest.raises(ReplayError):
        response.finish({**scope, "last_chunk_index": 0})
    with pytest.raises(ReplayError):
        response.append({**scope, "chunk_index": 1, "pcm_s16le_base64": pcm})
    response.append({**scope, "chunk_index": 0, "pcm_s16le_base64": pcm})
    with pytest.raises(ReplayError):
        response.finish({**scope, "audio_epoch": 4, "last_chunk_index": 0})
    assert response.finish({**scope, "last_chunk_index": 0}) == {**scope, "last_chunk_index": 0}


def test_clarification_checks_unconfirmed_business_state():
    snapshot = {"route": {"confirmed": False}, "current_quote_id": None, "current_confirmation_request_id": None}
    check_clarification(snapshot)
    with pytest.raises(BehaviorError):
        check_clarification({**snapshot, "route": {"confirmed": True}})
    with pytest.raises(BehaviorError):
        check_clarification({**snapshot, "current_quote_id": "stale"})


def test_audio_preflight_rejects_invalid_wav(tmp_path):
    (tmp_path / "01-tuyen.wav").write_bytes(b"malformed WAV")
    output = tmp_path / "trace.json"
    assert main(["--preflight", "--audio-dir", str(tmp_path), "--output", str(output)]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["execution_status"] == "invalid_audio"
    assert report["turns"][0]["status"] == "invalid_audio"


@pytest.mark.parametrize(("failure", "validity", "result", "kind"), [
    ("BehaviorError", "VALID", "FAIL", "PRODUCT"),
    ("ProviderError", "NOT_EVALUATED", "NOT_EVALUATED", "PROVIDER"),
    ("MissingEvidenceError", "INCONCLUSIVE", "NOT_EVALUATED", "MISSING_EVIDENCE"),
    ("InconclusiveError", "INCONCLUSIVE", "NOT_EVALUATED", "INCONCLUSIVE"),
    ("BudgetError", "NOT_EVALUATED", "NOT_EVALUATED", "BUDGET"),
])
def test_live_gate_keeps_environment_and_product_outcomes_separate(tmp_path, monkeypatch, failure, validity, result, kind):
    async def failing_run(_options, report, _inputs, _dsn):
        report["harness_readiness"] = "READY"
        report["final_db_booking_count"] = 0
        raise getattr(voice_replay, failure)("Synthetic run outcome.")

    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", tmp_path)
    monkeypatch.setattr(voice_replay, "run_scenario", failing_run)
    monkeypatch.setenv("GSM_VOICE_EVAL_QA_DB_DSN", "postgresql://127.0.0.1/gsm08_eval_test")
    output = tmp_path / "review" / "trace.json"
    assert main(["--mode", "transcript", "--case", "consent-scope", "--batch", "review",
                 "--output", str(output), "--allow-live"]) == 1
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["harness_readiness"] == "READY"
    assert report["baseline_validity"] == validity
    assert report["product_result"] == result
    assert report["failure_kind"] == kind


def test_live_runs_archive_unique_evidence_and_refresh_batch_summary(tmp_path, monkeypatch, capsys):
    def run(_options, report, _inputs, _dsn):
        report["harness_readiness"] = "READY"
        report["backend_trace"].append({"transcript": "PRIVATE TEXT"})
        report["final_db_booking_count"] = 0
        if report["case"] == "route-recovery":
            raise voice_replay.ProviderError("PRIVATE DIAGNOSTIC")

    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", tmp_path)
    monkeypatch.setattr(voice_replay, "run_live_in_batch", run)
    monkeypatch.setenv("GSM_VOICE_EVAL_QA_DB_DSN", "postgresql://127.0.0.1/gsm08_eval_test")
    arguments = ["--batch", "review", "--mode", "transcript", "--allow-live", "--case"]
    assert main([*arguments, "consent-scope"]) == 0
    assert main([*arguments, "route-recovery"]) == 1
    batch = tmp_path / "review"
    evidence = sorted(batch.glob("*.private.json"))
    assert len(evidence) == 2
    for path in evidence:
        report = json.loads(path.read_text(encoding="utf-8"))
        assert path.name[0].isdigit()
        assert report["started_at"] <= report["finished_at"]
        assert report["backend_trace"][0]["transcript"] == "PRIVATE TEXT"
    summary = (batch / "report.md").read_text(encoding="utf-8")
    assert all(f"({path.name})" in summary for path in evidence)
    assert summary.index("consent-scope") < summary.index("route-recovery")
    assert "PASS: 1" in summary and "NOT_EVALUATED: 1" in summary and "PROVIDER" in summary
    assert "PRIVATE TEXT" not in summary and "PRIVATE DIAGNOSTIC" not in summary
    machine_summary = (batch / "report.json").read_text(encoding="utf-8")
    assert "PRIVATE TEXT" not in machine_summary and "PRIVATE DIAGNOSTIC" not in machine_summary
    report = json.loads(machine_summary)
    assert report["counts"] == {"PASS": 1, "FAIL": 0, "NOT_EVALUATED": 1}
    assert [entry["artifact"] for entry in report["runs"]] == [path.name for path in evidence]
    assert [entry["failure_kind"] for entry in report["runs"]] == [None, "PROVIDER"]
    assert report["unreadable_artifacts"] == 0
    printed = capsys.readouterr().out
    assert all(f"JSON: {path}" in printed for path in evidence)


def test_summarize_orders_legacy_artifacts_without_running_providers(tmp_path, monkeypatch):
    batch = tmp_path / "review"
    batch.mkdir(mode=0o700)
    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", tmp_path)
    monkeypatch.setattr(voice_replay, "run_live_in_batch", lambda *_: pytest.fail("provider replay started"))
    legacy = {"batch": "review", "case": "happy-path", "mode": "audio", "execution_status": "passed",
              "harness_readiness": "READY", "baseline_validity": "VALID", "product_result": "PASS"}
    (batch / "z-earlier-20261124T141500000Z.private.json").write_text(json.dumps(legacy), encoding="utf-8")
    (batch / "a-later-20261124T141600000Z.private.json").write_text(json.dumps(legacy), encoding="utf-8")
    (batch / "preflight.json").write_text(json.dumps({**legacy, "harness_readiness": "NOT_RUN"}), encoding="utf-8")
    (batch / "unfinished.json").write_text("", encoding="utf-8")
    assert main(["--summarize", "--batch", "review"]) == 0
    report = (batch / "report.md").read_text(encoding="utf-8")
    assert "PASS: 2" in report and "JSON chưa đọc được: 1" in report
    assert "preflight.json" not in report
    assert report.index("z-earlier") < report.index("a-later")
    assert main(["--summarize", "--batch", "review"]) == 0
    machine = json.loads((batch / "report.json").read_text(encoding="utf-8"))
    assert machine["unreadable_artifacts"] == 1
    assert [entry["started_at_source"] for entry in machine["runs"]] == ["filename", "filename"]


def test_export_writes_only_shareable_batch_results(tmp_path, monkeypatch):
    batch = tmp_path / "private" / "review"
    batch.mkdir(mode=0o700, parents=True)
    results = tmp_path / "results"
    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", batch.parent)
    monkeypatch.setattr(voice_replay, "SHAREABLE_EXPORT_ROOT", results)
    monkeypatch.setattr(voice_replay, "run_live_in_batch", lambda *_: pytest.fail("provider replay started"))
    private_artifact = batch / "private-reference.json"
    private_artifact.write_text(json.dumps({
        "batch": "review", "case": "happy-path", "mode": "transcript", "started_at": "2026-11-24T14:15:00+00:00",
        "execution_status": "passed", "harness_readiness": "READY", "baseline_validity": "VALID",
        "product_result": "PASS", "final_db_booking_count": 1, "runtime_sha256": "a" * 64,
        "issues": ["secret issue"], "call_id": "secret id", "playback": "SIMULATED",
        "turns": [{"id": "booking-consent", "checkpoint": "booked", "status": "passed", "db_booking_count": 1,
                   "observed": {"turn_id": "secret turn", "elapsed_ms": 420, "transcript": "private text"}}],
        "backend_trace": [
            {"stage": "voice.session.ready", "at_unix_ms": 1000, "call_id": "secret id"},
            {"stage": "voice.stt", "at_unix_ms": 1100, "turn_id": "secret turn", "ok": True},
            {"stage": "eval.groq.http", "at_unix_ms": 1200, "turn_id": "secret turn", "status_code": 200},
            {"stage": "graph.booking_meaning.AFFIRM.BOOKING_OFFER.REFERENCE", "at_unix_ms": 1300,
             "turn_id": "secret turn", "context_edit": False, "text": "private text"},
            {"stage": "graph.booking_meaning.AFFIRM.BOOKING_OFFER.inventedsecret", "turn_id": "secret turn"},
            {"stage": "graph.db.confirm", "at_unix_ms": 1400, "turn_id": "secret turn", "ok": True},
            {"stage": "voice.playback.ack", "at_unix_ms": 1500, "turn_id": "secret unmatched turn"},
        ],
    }), encoding="utf-8")
    export_args = ["--summarize", "--batch", "review", "--export-results", "--export-name", "voice-booking-consent"]
    assert main(export_args) == 0
    result_path = results / "voice-booking-consent.json"
    exported = result_path.read_text(encoding="utf-8")
    data = json.loads(exported)
    assert data["name"] == "voice-booking-consent" and data["batch"] == "review"
    assert data["artifact_type"] == "summary" and data["description"]
    assert data["counts"] == {"PASS": 1, "FAIL": 0, "NOT_EVALUATED": 0}
    assert data["runs"][0]["case"] == "happy-path"
    assert data["runs"][0]["final_db_booking_count"] == 1
    assert data["runs"][0]["runtime_sha256"] == "a" * 64
    trace_text = (results / "voice-booking-consent.trace.json").read_text(encoding="utf-8")
    trace_file = json.loads(trace_text)
    assert trace_file["artifact_type"] == "per_turn_trace" and trace_file["description"]
    assert trace_file["batch"] == "review"
    trace = trace_file["runs"][0]
    assert trace["session_events"][0]["stage"] == "voice.session.ready"
    assert trace["unassigned_events"][0]["stage"] == "voice.playback.ack"
    turn = trace["turns"][0]
    assert turn["db_booking_count"] == 1 and turn["observed"] == {"elapsed_ms": 420}
    assert [step["stage"] for step in turn["events"]] == [
        "voice.stt", "eval.groq.http", "graph.booking_meaning.AFFIRM.BOOKING_OFFER.REFERENCE", "graph.db.confirm",
    ]
    assert turn["events"][1]["offset_ms"] == 200 and turn["events"][1]["status_code"] == 200
    for private in ("secret issue", "private text", "secret id", "secret turn", "inventedsecret", private_artifact.name):
        assert private not in exported
        assert private not in trace_text
    other_batch = json.dumps({**data, "batch": "other-batch"})
    result_path.write_text(other_batch, encoding="utf-8")
    with pytest.raises(SystemExit, match="2"):
        main(export_args)
    assert result_path.read_text(encoding="utf-8") == other_batch


def test_batch_summary_preserves_legacy_file_at_reserved_name(tmp_path):
    artifact = tmp_path / "report.json"
    original = '{"run_id": "legacy", "case": "happy-path"}'
    artifact.write_text(original, encoding="utf-8")
    with pytest.raises(ReplayError, match="existing report.json"):
        voice_replay.write_batch_summary(tmp_path)
    assert artifact.read_text(encoding="utf-8") == original


def test_phrase_and_error_rate_count_a_missing_word():
    assert phrases_present("Tôi chọn bốn chỗ.", [["4 chỗ", "bốn chỗ"]])
    assert not phrases_present("Ga Hà Nội", ["Hà Nộ"])
    assert error_rate(["ga", "hà", "nội"], ["ga", "nội"]) == 0.3333


def test_edit_count_preserves_raw_counts_for_voice_reports():
    from eval.voice.voice_replay import edit_count, normalized_words

    expected = normalized_words("Ga Hà Nội")
    decomposed = normalized_words("GA Ha\u0300 Nô\u0323i")
    assert edit_count(expected, decomposed) == error_rate(expected, decomposed) == 0
    assert edit_count(expected, normalized_words("ở Ga Hà Nội")) == 1
    assert edit_count(expected, normalized_words("Ga Hà Nam")) == 1
    assert edit_count([], expected) == 3
    assert error_rate([], expected) is None
    assert edit_count("ga hà nội", "ga hà nôi") == 1


@pytest.mark.parametrize("change", ["duplicate_case", "duplicate_turn", "version", "checkpoint", "reference", "vehicle_category"])
def test_manifest_rejects_invalid_schema_and_duplicate_ids(change):
    manifest = json.loads(voice_replay.MANIFEST.read_text(encoding="utf-8"))
    case = next(case for case in manifest["cases"] if case["id"] == "happy-path")
    turn = case["turns"][-1]
    if change == "duplicate_case":
        manifest["cases"].append(case)
    elif change == "duplicate_turn":
        case["turns"][1]["id"] = case["turns"][0]["id"]
    elif change == "version":
        manifest["schema_version"] = "3.0"
    elif change == "checkpoint":
        turn["checkpoint"] = "booking-done"
    else:
        turn.pop(change, None)
    with pytest.raises(ReplayError, match="Manifest"):
        voice_replay.validate_manifest(manifest)


@pytest.mark.parametrize(("expected", "rest", "database", "exception"), [
    ("CAR", "CAR", "CAR", None),
    ("CAR", "MOTORBIKE", "MOTORBIKE", "BehaviorError"),
    ("CAR", "CAR", "MOTORBIKE", "InconclusiveError"),
    ("CAR", None, "CAR", "MissingEvidenceError"),
])
def test_vehicle_category_comes_from_authoritative_sources(expected, rest, database, exception):
    if exception:
        with pytest.raises(getattr(voice_replay, exception)):
            voice_replay.check_vehicle_category(expected, rest, database)
    else:
        voice_replay.check_vehicle_category(expected, rest, database)


@pytest.mark.parametrize(('expected', 'current', 'exception'), [
    ('REPLACED', ('offer-2', 'option-2'), None),
    ('REPLACED', ('offer-2', 'option-1'), BehaviorError),
    ('REPLACED', ('offer-1', 'option-2'), BehaviorError),
    ('UNCHANGED', ('offer-1', None), None),
    ('UNCHANGED', ('offer-2', None), BehaviorError),
])
def test_offer_transition_compares_backend_confirmation_and_option(expected, current, exception):
    previous = ('offer-1', 'option-1')
    if exception:
        with pytest.raises(exception):
            voice_replay.check_offer_transition(expected, previous, current)
    else:
        voice_replay.check_offer_transition(expected, previous, current)


def test_manifest_requires_an_earlier_readback_for_offer_expectations():
    manifest = json.loads(voice_replay.MANIFEST.read_text(encoding='utf-8'))
    case = next(case for case in manifest["cases"] if case["id"] == "stt-incident")
    case["turns"][0]["offer_expectation"] = "UNCHANGED"
    with pytest.raises(ReplayError, match='earlier booking readback'):
        voice_replay.validate_manifest(manifest)


def test_batch_counts_across_runs_and_rejects_excess_before_provider(tmp_path):
    ledger = tmp_path / "calls.jsonl"
    voice_replay.reserve_batch_call(ledger, limit=1)
    with pytest.raises(ReplayError, match="budget"):
        voice_replay.reserve_batch_call(ledger, limit=1)
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 1
    requests = tmp_path / "groq.jsonl"
    seen = []

    def reserve(path):
        seen.append(path)
        path.write_text('{"reserved_requests": 1}\n', encoding="utf-8")

    voice_replay.reserve_groq(requests, reserve, limit=1)
    with pytest.raises(ReplayError, match="budget"):
        voice_replay.reserve_groq(requests, reserve, limit=1)
    assert seen == [requests]


def test_exhausted_batch_never_starts_a_live_scenario(tmp_path, monkeypatch):
    batch = tmp_path / "full-batch"
    for _ in range(voice_replay.MAX_BATCH_CALLS):
        voice_replay.reserve_batch_call(batch / "calls.log")

    async def unexpected_run(*_):
        pytest.fail("Live scenario started after the batch call budget was exhausted.")

    monkeypatch.setattr(voice_replay, "run_scenario", unexpected_run)
    with pytest.raises(voice_replay.BudgetError):
        voice_replay.run_live_in_batch(SimpleNamespace(output=batch / "report.json", mode="transcript"), {}, {}, "unused")


def test_live_output_is_confined_to_its_ignored_batch(tmp_path, monkeypatch):
    private = tmp_path / ".venv" / "g01-qa" / "runs"
    monkeypatch.setattr(voice_replay, "PRIVATE_BATCH_ROOT", private)
    output = private / "review" / "result.json"
    assert voice_replay.private_output("review", output) == output
    with pytest.raises(ReplayError):
        voice_replay.private_output("review", tmp_path / "result.json")
    with pytest.raises(ReplayError):
        voice_replay.private_output("../old", output)


def test_wire_remains_fail_closed_and_classifies_unknown_error():
    class Socket:
        async def recv(self):
            return json.dumps({"type": "server.error", "call_session_id": "qa", "payload": {"code": "WIRE_INVALID"}})

    with pytest.raises(voice_replay.InconclusiveError):
        asyncio.run(voice_replay.VoicePeer(Socket(), "qa", []).reply())


def test_timeout_checkpoint_is_opt_in_and_reuses_the_socket_with_a_fresh_turn():
    class Socket:
        sent = []

        async def send(self, serialized):
            self.sent.append(json.loads(serialized))

        async def recv(self):
            return json.dumps({"type": "server.error", "call_session_id": "qa", "payload": {
                "code": "INPUT_TIMEOUT", "recovery_action": "REPEAT_UTTERANCE", "retryable": False,
            }})

    async def run():
        socket = Socket()
        trace = []
        peer = voice_replay.VoicePeer(socket, "qa", trace)
        pcm = b"\x01\x00" * (voice_replay.FRAME_BYTES // 2)
        expired = await peer.input(pcm, paced=False, commit=False)
        assert [event["type"] for event in socket.sent] == ["client.audio.start", "client.audio.append"]
        trace.append({"stage": "voice.capture.timeout", "turn_id": "other", "received_ms": 20})
        with pytest.raises(voice_replay.MissingEvidenceError, match="expired"):
            await peer.expect_input_timeout(expired, 20)
        trace.append({"stage": "voice.capture.timeout", "turn_id": expired, "received_ms": 20})
        with pytest.raises(voice_replay.MissingEvidenceError, match="expired"):
            await peer.expect_input_timeout(expired, 20)
        trace.append({"stage": "voice.error.input_timeout", "turn_id": expired})
        await peer.expect_input_timeout(expired, 20)
        with pytest.raises(voice_replay.InconclusiveError):
            await peer.reply(expired)
        fresh = await peer.input(pcm, paced=False)
        assert fresh != expired
        assert socket.sent[-1]["type"] == "client.audio.commit"

    asyncio.run(run())


@pytest.mark.parametrize(("wire_type", "payload", "error"), [
    ("server.error", {"code": "INPUT_TIMEOUT", "recovery_action": "RESYNC", "retryable": False}, BehaviorError),
    ("server.error", {"code": "WIRE_INVALID"}, voice_replay.InconclusiveError),
    ("server.transcript.final", {"turn_id": "incomplete"}, BehaviorError),
    ("server.booking.updated", {}, BehaviorError),
])
def test_timeout_does_not_allow_unexpected_events(wire_type, payload, error):
    class Socket:
        async def recv(self):
            return json.dumps({"type": wire_type, "call_session_id": "qa", "payload": payload})

    peer = voice_replay.VoicePeer(Socket(), "qa", [
        {"stage": "voice.capture.timeout", "turn_id": "incomplete", "received_ms": 20},
    ])
    with pytest.raises(error):
        asyncio.run(peer.expect_input_timeout("incomplete", 20))


def test_timeout_requires_same_authoritative_quote_and_draft():
    before = {
        "call_session_id": "call", "status": "ACTIVE", "audio_epoch": 2, "context_revision": 6,
        "state_snapshot": {
            "route": {"confirmed": True}, "candidate_sets": {"pickup": "kept"}, "booking_for": "SELF",
            "workflow_state": "QUOTING", "current_quote_id": "quote",
            "current_confirmation_request_id": None, "current_booking_id": None,
        },
    }
    quote = {
        "quote_id": "quote", "call_session_id": "call", "status": "READY", "context_revision": 6,
        "expires_at": "2099-01-01T12:00:00+00:00",
        "options": [{"option_id": "desired", "service_type_code": "ECO", "vehicle_ready": True, "fare_vnd": 25000}],
    }
    assert voice_replay.input_timeout_option(before, quote, "ECO") == "desired"
    with pytest.raises(voice_replay.InconclusiveError):
        voice_replay.input_timeout_option(before, quote, "OTHER")
    voice_replay.verify_input_timeout_state(before, before)
    with pytest.raises(BehaviorError):
        voice_replay.verify_input_timeout_state(before, {**before, "context_revision": 7})
    with pytest.raises(BehaviorError):
        voice_replay.verify_input_timeout_state(
            before, {**before, "state_snapshot": {**before["state_snapshot"], "current_quote_id": "new"}},
        )
    voice_replay.verify_preserved_timeout_quote(quote, quote)
    for failed_quote in ({**quote, "status": "INVALIDATED"}, {**quote, "options": []}):
        with pytest.raises(BehaviorError):
            voice_replay.verify_preserved_timeout_quote(quote, failed_quote)
    confirmation = {"quote_id": "quote", "selected_option_id": "desired", "status": "PENDING",
                    "call_session_id": "call", "context_revision": 6, "summary_hash": "readback"}
    binding = {"summary_hash": "readback"}
    voice_replay.verify_recovered_option("quote", "desired", before, binding, confirmation)
    for violated in ({"selected_option_id": "other"}, {"status": "INVALIDATED"}, {"summary_hash": "other"}):
        with pytest.raises(BehaviorError):
            voice_replay.verify_recovered_option("quote", "desired", before, binding, {**confirmation, **violated})


def test_timeout_manifest_requires_quote_followed_by_fresh_booking_readback():
    manifest = json.loads(voice_replay.MANIFEST.read_bytes())
    case = next(case for case in manifest["cases"] if case["id"] == "g04-input-timeout-recovery")
    single_case = {"schema_version": manifest["schema_version"], "cases": [case]}
    voice_replay.validate_manifest(single_case)
    case["turns"].pop()
    with pytest.raises(ReplayError, match="between quote and booking readback"):
        voice_replay.validate_manifest(single_case)


@pytest.mark.parametrize(("diagnostic", "classification"), [
    ({"stage": "eval.groq.http", "status_code": 429}, "ProviderError"),
    ({"stage": "eval.groq.http", "status_code": 200}, "InconclusiveError"),
    ({"stage": "eval.budget.groq"}, "BudgetError"),
])
def test_only_attributable_groq_failures_are_provider_failures(diagnostic, classification):
    events = [{"stage": "graph.reply.interpretation_unavailable"}, diagnostic]
    with pytest.raises(getattr(voice_replay, classification)):
        voice_replay.check_dependencies(events)


def test_unknown_checkpoint_cannot_start_live(tmp_path, monkeypatch):
    manifest = json.loads(voice_replay.MANIFEST.read_text(encoding="utf-8"))
    manifest["cases"][0]["turns"][0]["checkpoint"] = "unrecognized"
    invalid = tmp_path / "scenarios.json"
    invalid.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(voice_replay, "MANIFEST", invalid)

    def unexpected_run(*_):
        pytest.fail("Live execution started with invalid input.")

    monkeypatch.setattr(voice_replay, "run_live_in_batch", unexpected_run)
    with pytest.raises(SystemExit, match="2"):
        main(["--allow-live", "--output", str(tmp_path / "output.json")])


def test_google_caps_accumulate_in_shared_batch_without_rpc(tmp_path):
    from src.services.voice_booking.contracts import ServiceError
    from src.services.voice_booking.google import GoogleVoiceUsage

    ledger = tmp_path / "google-usage.jsonl"
    GoogleVoiceUsage(ledger, stt_seconds=2, tts_characters=2).reserve("stt", 1.2, "test")
    GoogleVoiceUsage(ledger, stt_seconds=2, tts_characters=2).reserve("tts", 2, "test")
    reopened = GoogleVoiceUsage(ledger, stt_seconds=2, tts_characters=2)
    for service in ("stt", "tts"):
        with pytest.raises(ServiceError) as error:
            reopened.reserve(service, 1, "test")
        assert error.value.code == "quota"


def test_batch_sealed_groq_limit_is_reported_and_stops_before_call_reservation(tmp_path, monkeypatch):
    batch = tmp_path / "sealed"
    ledger = batch / "usage/nlu-trial-usage.jsonl"
    ledger.parent.mkdir(parents=True)
    limits = {"groq_requests": 1, "stt_seconds": 90, "tts_characters": 2000}
    (batch / "provider-limits.json").write_text(json.dumps(limits), encoding="utf-8")
    ledger.write_text('{"reserved_requests":1}\n', encoding="utf-8")

    async def unexpected_run(*_):
        pytest.fail("Live scenario started after the sealed Groq budget was exhausted.")

    monkeypatch.setattr(voice_replay, "run_scenario", unexpected_run)
    options = SimpleNamespace(output=batch / "result.json", mode="transcript")
    report = {}
    with pytest.raises(voice_replay.BudgetError, match="Groq"):
        voice_replay.run_live_in_batch(options, report, {}, "unused")
    assert report["provider_limits"] == limits
    assert not (batch / "calls.log").exists()


@pytest.mark.parametrize("contents", [
    '{"groq_requests":751,"stt_seconds":90,"tts_characters":2000}',
    '{"groq_requests":true,"stt_seconds":90,"tts_characters":2000}',
    '{"groq_requests":75,"stt_seconds":90,"tts_characters":2000,"other":1}',
    '{"groq_requests":75,"stt_seconds":90,"tts_characters":2000,"groq_requests":1}',
    '{"groq_requests":75,"stt_seconds":90}',
    '[]',
])
def test_invalid_provider_seal_refuses_live_before_reserving_a_call(tmp_path, monkeypatch, contents):
    (tmp_path / "provider-limits.json").write_text(contents, encoding="utf-8")

    async def unexpected_run(*_):
        pytest.fail("Live scenario started with invalid sealed provider limits.")

    monkeypatch.setattr(voice_replay, "run_scenario", unexpected_run)
    options = SimpleNamespace(output=tmp_path / "result.json", mode="audio")
    with pytest.raises(ReplayError, match="provider-limits.json"):
        voice_replay.run_live_in_batch(options, {}, {}, "unused")
    assert not (tmp_path / "calls.log").exists()


def test_audio_batch_stops_before_call_when_google_budget_is_already_exhausted(tmp_path, monkeypatch):
    from src.services.voice_booking.google import GoogleVoiceUsage

    limits = {"groq_requests": 75, "stt_seconds": 90, "tts_characters": 2000}
    (tmp_path / "provider-limits.json").write_text(json.dumps(limits), encoding="utf-8")
    GoogleVoiceUsage(tmp_path / "usage/voice-booking/google-usage.jsonl").reserve("stt", 90, "test")

    async def unexpected_run(*_):
        pytest.fail("Live scenario started after the sealed Google STT budget was exhausted.")

    monkeypatch.setattr(voice_replay, "run_scenario", unexpected_run)
    options = SimpleNamespace(output=tmp_path / "result.json", mode="audio")
    with pytest.raises(voice_replay.BudgetError, match="STT"):
        voice_replay.run_live_in_batch(options, {}, {}, "unused")
    assert not (tmp_path / "calls.log").exists()


def test_silent_google_quota_is_a_budget_failure():
    with pytest.raises(voice_replay.BudgetError, match="Google"):
        voice_replay.check_dependencies([{"stage": "voice.tts.failure.local_quota"}])


@pytest.mark.parametrize(("events", "exception"), [
    ([{"stage": "eval.groq.http", "status_code": 200}, {"stage": "eval.groq.http", "status_code": 429}],
     voice_replay.ProviderError),
    ([{"stage": "eval.groq.http", "status_code": 200}, {"stage": "eval.groq.http", "status_code": 200}],
     voice_replay.InconclusiveError),
])
def test_verifier_unavailable_is_not_a_product_or_success_outcome(events, exception):
    with pytest.raises(exception):
        voice_replay.check_dependencies([*events, {"stage": "graph.booking_verification.unavailable"}])


def test_wrong_scope_cases_require_live_verifier_denial_and_same_offer():
    manifest = json.loads(voice_replay.MANIFEST.read_text(encoding="utf-8"))
    voice_replay.validate_manifest(manifest)
    cases = [case for case in manifest["cases"] if case["id"].startswith("booking-false-affirms")]
    assert len(cases) == 3
    negatives = [turn for case in cases for turn in case["turns"] if turn.get("fault") == "false-booking-affirm"]
    assert sorted(turn["id"] for turn in negatives) == ["conditional", "fare-only", "rejection", "route-only", "vehicle-only"]
    assert cases[0]["turns"][-1]["checkpoint"] == "booked"
    assert all(turn["checkpoint"] == "booking-readback" and turn["offer_expectation"] == "UNCHANGED"
               for turn in negatives)
    events = [{"stage": "eval.fault.false_booking_affirm"}, {"stage": "graph.booking_verification.deny"}]
    voice_replay.verify_faulted_rejection(events)
    with pytest.raises(voice_replay.MissingEvidenceError):
        voice_replay.verify_faulted_rejection(events[:1])
    with pytest.raises(voice_replay.BehaviorError):
        voice_replay.verify_faulted_rejection([events[0], {"stage": "graph.booking_verification.authorize"}])


def test_handoff_checkpoint_receives_real_wire_without_an_agent_caption():
    class Socket:
        events = iter([
            {"type": "server.transcript.final", "payload": {"turn_id": "turn"}},
            {"type": "server.transcript.caption", "payload": {"speaker": "CUSTOMER", "text": "Chuyến này"}},
            {"type": "server.handoff.updated", "payload": {"status": "WAITING", "handoff_id": "ticket"}},
        ])

        async def recv(self):
            return json.dumps({"call_session_id": "call", **next(self.events)})

    peer = voice_replay.VoicePeer(Socket(), "call", [])
    result = asyncio.run(peer.reply("turn", handoff=True))
    assert result == {"turn_id": "turn", "transcript": "Chuyến này", "handoff_id": "ticket", "handoff_status": "WAITING"}


def test_route_slot_prompt_requires_the_ack_from_its_exact_response():
    received = {"context_revision": 3, "response_id": "current"}
    ack = {"stage": "voice.playback.slot_prompt_ack", "response_id": "current", "ok": True}
    voice_replay.verify_slot_prompt(received, [ack])
    with pytest.raises(voice_replay.MissingEvidenceError):
        voice_replay.verify_slot_prompt(received, [{**ack, "response_id": "previous"}])


def test_handoff_oracle_requires_both_wire_and_rest():
    received = {"handoff_id": "ticket", "handoff_status": "WAITING"}
    call = {"status": "WAITING_HUMAN", "state_snapshot": {"workflow_state": "HANDOFF"}}
    voice_replay.verify_waiting_handoff(received, call)
    with pytest.raises(voice_replay.BehaviorError):
        voice_replay.verify_waiting_handoff({}, call)
    with pytest.raises(voice_replay.InconclusiveError):
        voice_replay.verify_waiting_handoff(received, {**call, "status": "ACTIVE"})


def test_fault_manifest_may_only_run_in_transcript_mode(tmp_path):
    with pytest.raises(SystemExit, match="2"):
        main(["--preflight", "--mode", "audio", "--case", "booking-false-affirms", "--output", str(tmp_path / "run.json")])
    assert not (tmp_path / "run.json").exists()


def test_booking_verification_trace_exports_only_allowlisted_metrics():
    report = {"backend_trace": [
        {"stage": "graph.booking_verification.deny", "elapsed_ms": 26, "evidence": "PRIVATE"},
        {"stage": "groq.usage.booking_verification", "prompt_tokens": 30, "completion_tokens": 3, "text": "PRIVATE"},
        {"stage": "groq.usage.interpretation", "prompt_tokens": 60, "completion_tokens": 6},
    ]}
    source = dict.fromkeys(("started_at", "case", "mode", "runtime_sha256", "product_result", "failure_kind"))
    trace = voice_replay.shareable_trace(report, source)
    assert trace["session_events"] == [
        {"sequence": 1, "stage": "graph.booking_verification.deny", "elapsed_ms": 26},
        {"sequence": 2, "stage": "groq.usage.booking_verification", "prompt_tokens": 30, "completion_tokens": 3},
        {"sequence": 3, "stage": "groq.usage.interpretation", "prompt_tokens": 60, "completion_tokens": 6},
    ]


def test_candidate_trace_keeps_order_and_ack_metrics_without_private_ids_or_queries():
    report = {"backend_trace": [
        {"stage": "graph.candidate_list.accepted", "ordinal": 2, "offered_count": 3, "slot": "pickup",
         "list_id": "PRIVATE", "selected_id": "PRIVATE", "offered_ids": "PRIVATE"},
        {"stage": "voice.playback.candidate_list_ack", "recorded": True, "response_id": "PRIVATE"},
        {"stage": "graph.address_lookup", "query": "PRIVATE"},
    ]}
    source = dict.fromkeys(("started_at", "case", "mode", "runtime_sha256", "product_result", "failure_kind"))
    assert voice_replay.shareable_trace(report, source)["session_events"] == [
        {"sequence": 1, "stage": "graph.candidate_list.accepted", "ordinal": 2, "offered_count": 3, "slot": "pickup"},
        {"sequence": 2, "stage": "voice.playback.candidate_list_ack", "recorded": True},
    ]


def test_route_proposal_trace_exports_safe_invalidation_and_playback_flags():
    report = {"backend_trace": [
        {"stage": "voice.playback.before_graph", "playback_ack": False, "playback_receipt_present": True,
         "response_id": "PRIVATE"},
        {"stage": "graph.slot_proposal.invalidated.playback_discarded", "text": "PRIVATE"},
        {"stage": "graph.slot_proposal.answer", "proposal_present": True, "playback_ack": True,
         "rider_field_present": True, "vehicle_edit_labeled": False, "ignored_unrelated_fields": True,
         "scoped_conflict": False, "eligible": True, "booking_for": "PRIVATE", "transcript": "PRIVATE"},
        {"stage": "graph.slot_proposal.invalidated.PRIVATE"},
    ]}
    source = dict.fromkeys(("started_at", "case", "mode", "runtime_sha256", "product_result", "failure_kind"))
    assert voice_replay.shareable_trace(report, source)["session_events"] == [
        {"sequence": 1, "stage": "voice.playback.before_graph", "playback_ack": False, "playback_receipt_present": True},
        {"sequence": 2, "stage": "graph.slot_proposal.invalidated.playback_discarded"},
        {"sequence": 3, "stage": "graph.slot_proposal.answer", "proposal_present": True, "playback_ack": True,
         "rider_field_present": True, "vehicle_edit_labeled": False, "ignored_unrelated_fields": True,
         "scoped_conflict": False, "eligible": True},
    ]
