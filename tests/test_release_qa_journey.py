import asyncio
import base64
import wave
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from eval.release import qa_journey as driver
from eval.release.qa_journey_sample import create

LIMITS = {"attempts": 1, "llm_requests": 3, "map_requests": 3, "stt_seconds": 6, "tts_characters": 200}


def test_turn_branch_keeps_private_labels_out_of_product():
    case = {
        "turns": [
            {
                "id": "start",
                "action": {"kind": "SAY"},
                "expected": {"intent": "SECRET"},
                "next_by_reply": {"ASK_PICKUP_CHOICE": "clarify"},
            },
            {"id": "stop", "action": {"kind": "SAY"}},
            {"id": "clarify", "action": {"kind": "SAY"}},
        ]
    }
    turns = []

    async def perform(key, action, data):
        assert action == {"kind": "SAY"}
        assert data == {"text": "input"}
        return {"turn_id": key, "observed": {"reply_kind": "ASK_PICKUP_CHOICE"}}

    asyncio.run(driver.traverse(case, {k: {"text": "input"} for k in ["start", "clarify"]}, perform, turns))
    assert [row["turn_id"] for row in turns] == ["start", "clarify"]
    case["max_turns"] = 1
    with pytest.raises(ValueError, match="turn limit reached"):
        asyncio.run(driver.traverse(case, {"start": {"text": "input"}}, perform, []))


def test_meter_charges_before_transport_and_keeps_partial_cost():
    meter = driver.Meter(LIMITS)
    for _ in range(3):
        meter.charge("llm_requests")
    with pytest.raises(driver.BudgetExceededError):
        meter.charge("llm_requests")
    meter.charge("stt_seconds", 4)
    cost = driver.cost_breakdown(
        {
            "unit_prices": {"stt_per_second": 0.01, "llm_per_input_token": 0.1, "llm_per_output_token": 0.2},
            "price_revision": "test",
        },
        meter,
        0,
    )
    assert meter.blocked and meter.usage["llm_requests"] == 3
    assert cost["components"] == {"stt": {"basis": "estimated", "amount": 0.04}}


def test_journey_pins_provider_per_task_and_charges_both_transports():
    calls = []

    def deepseek(payload):
        calls.append(("deepseek", payload))
        return SimpleNamespace(status_code=200, json=lambda: {"usage": {"prompt_tokens": 12}})

    def jev(payload):
        calls.append(("jev", payload))
        return SimpleNamespace(status_code=200)

    settings = SimpleNamespace(gsm_nlu_map_judge_provider="JEV", gsm_nlu_consent_provider="DEEPSEEK")
    nlu = SimpleNamespace(model="deepseek-flash", complete=deepseek)
    host = SimpleNamespace(nlu=nlu, jev=SimpleNamespace(model="jev-1.14.0", post=jev))
    assert driver.llm_profile(settings, host) == {
        "llm_provider": "deepseek", "llm_model": "deepseek-flash",
        "map_judge_provider": "jev", "map_judge_model": "jev-1.14.0",
        "consent_verifier_provider": "deepseek", "consent_verifier_model": "deepseek-flash",
    }
    meter = driver.Meter({**LIMITS, "llm_requests": 2})
    driver.meter_llm(host, meter)
    host.nlu.complete({"input": "interpret"})
    host.jev.post({"input": "map"})
    with pytest.raises(driver.BudgetExceededError):
        host.jev.post({"input": "blocked"})
    assert calls == [("deepseek", {"input": "interpret"}), ("jev", {"input": "map"})]
    assert meter.usage["llm_requests"] == 2 and not meter.provider_failed


def test_replay_measures_first_valid_pcm_at_websocket_client(monkeypatch):
    from eval.voice import voice_replay

    peer = voice_replay.VoicePeer(None, "call", [])
    scope = {"response_id": "response", "audio_epoch": 1}
    peer.receive = AsyncMock(side_effect=[
        ("server.transcript.final", {"turn_id": "turn"}),
        ("server.response.started", scope),
        ("server.audio.chunk", {**scope, "chunk_index": 0,
                               "pcm_s16le_base64": base64.b64encode(bytes(voice_replay.FRAME_BYTES)).decode()}),
        ("server.response.finished", {**scope, "last_chunk_index": 0}),
    ])
    ticks = iter([5, 5.35])
    monkeypatch.setattr(voice_replay.time, "perf_counter", lambda: next(ticks))
    peer.send = AsyncMock()
    asyncio.run(peer.input(bytes(voice_replay.FRAME_BYTES), paced=False))
    reply = asyncio.run(peer.reply("turn"))
    assert reply["first_pcm_after_input_start_ms"] == 350
    peer.send.assert_awaited_with("playback.finished", **scope, last_chunk_index=0)


def test_zero_reservation_and_unsupported_fixture_do_not_clone(monkeypatch):
    monkeypatch.setattr(driver, "clone_database", lambda *_: pytest.fail("no DB allocation expected"))
    req = {
        "run_id": "t",
        "attempt_id": "a1",
        "mode": "transcript",
        "browser": False,
        "case": {"turns": [{"action": {"kind": "SAY"}}]},
        "fixture": {"initial_state": {"clock_utc": "sample", "clock_mode": "live_wall_clock"}, "faults": []},
        "reservation": {**LIMITS, "llm_requests": 0},
    }
    response = driver.execute(req, SimpleNamespace(BudgetError=RuntimeError), "unused", {}, {})
    assert response["failure_kind"] == "budget" and response["usage"]["llm_requests"] == 0
    req["fixture"]["initial_state"]["fleet"] = []
    assert driver.execute(req, None, "unused", {}, {})["execution_status"] == "unavailable"


def test_provider_failure_preserves_usage_and_db_evidence(monkeypatch):
    class ProviderError(Exception):
        pass

    replay = SimpleNamespace(BudgetError=driver.BudgetExceededError, ProviderError=ProviderError)
    monkeypatch.setattr(driver, "clone_database", lambda *_: "clone")
    monkeypatch.setattr(driver, "discard_clone", lambda *_: None)
    monkeypatch.setattr(driver, "database_snapshot", lambda *_: "same")

    async def attempt(_req, _dsn, _replay, _dir, _profile, meter, observation, spans):
        meter.charge("llm_requests")
        observation["outcome"] = {"booking_count": 0}
        spans.append({"span_id": "db-final"})
        raise ProviderError()

    monkeypatch.setattr(driver, "attempt", attempt)
    req = {
        "run_id": "t",
        "attempt_id": "a1",
        "mode": "transcript",
        "browser": False,
        "case": {"turns": [{"action": {"kind": "SAY"}}]},
        "fixture": {"initial_state": {"clock_utc": "snapshot", "clock_mode": "live_wall_clock"}, "faults": []},
        "reservation": LIMITS,
    }
    response = driver.execute(req, replay, "qa", {}, {"template_sha256": "same"})
    assert response["execution_status"] == "error" and response["failure_kind"] == "provider"
    assert response["usage"]["llm_requests"] == 1 and response["observation"]["outcome"] == {"booking_count": 0}


def test_lost_acknowledgement_only_after_commit(monkeypatch):
    psycopg = pytest.importorskip("psycopg")
    from src.gsm import voice
    from src.services.voice_booking import gsm_backend

    log = []

    @contextmanager
    def connect():
        yield object()
        log.append("commit")

    monkeypatch.setattr(gsm_backend, "connect", connect)
    monkeypatch.setattr(voice, "create_booking", lambda *_: log.append("create"))
    fired = []
    with driver.lost_commit_reply(True, fired):
        with pytest.raises(psycopg.OperationalError):
            with gsm_backend.connect() as db:
                voice.create_booking(db)
        with gsm_backend.connect():
            log.append("reconcile")
    assert fired == [True] and log == ["create", "commit", "reconcile", "commit"]


def test_state_key_ignores_runtime_ids_but_preserves_wrong_destination():
    state = {
        "workflow_state": "QUOTING",
        "current_quote_id": "some-session-uuid",
        "route": {"dropoff": {"display_name": "A"}},
    }
    assert driver.semantic_state_key(state) == driver.semantic_state_key({**state, "current_quote_id": "new-run-uuid"})
    assert driver.semantic_state_key(state) != driver.semantic_state_key(
        {**state, "route": {"dropoff": {"display_name": "B"}}}
    )


def test_private_sample_validates(tmp_path):
    source = tmp_path / "source.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(3200))
    ds = create(tmp_path / "sample", source, 10, 90)
    assert set(ds.case_modes()) == {
        ("operator-speech", "audio"),
        ("operator-claim", "audio"),
        ("operator-claim", "transcript"),
    }


def test_followup_after_booking_reconciles_original_receipt():
    row = dict(
        id="booking1",
        booking_code="QA1",
        selected_option_id="eco",
        confirmation_request_id="request1",
        turn_id="original-consent",
        status="CONFIRMED",
        vehicle_category="CAR",
        fare_vnd=30000,
        summary_hash="h",
        booked_seq=6,
    )
    proved = {"booking1": driver.booking_receipt(row)}
    assert driver.receipts_match([row], 1, proved)
    assert not driver.receipts_match([dict(row, booking_code="changed")], 1, proved)
    assert not driver.receipts_match([dict(row, turn_id="later-turn")], 1, proved)
    assert not driver.receipts_match([row, row], 2, proved)


def test_booking_sample_has_four_wavs_and_verified_public_ids(tmp_path):
    from eval.release.qa_journey_sample import create_booking

    recordings = tmp_path / "wav"
    recordings.mkdir()
    for name in ("01-tuyen", "02-xac-nhan-tuyen", "03-chon-xe", "04-dong-y-dat"):
        with wave.open(str(recordings / (name + ".wav")), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(bytes(3200))
    raw = {
        "pickup_id": "vietmap-" + "a" * 64,
        "destination_id": "vietmap-" + "b" * 64,
        "segments_ms": {key: [[0, 80]] for key in ("route", "route-confirmation", "vehicle", "booking-consent")},
    }
    ds = create_booking(tmp_path / "data", recordings, raw)
    assert len(ds.speech) == 4
    from eval.release.scoring import turn_scores

    gold = ds.journeys["booking-happy"]
    assert all(clip["metrics"] == ["wer"] for clip in ds.speech.values())
    observed = {"turns": [{"turn_id": turn["id"], "observed": turn["expected_nlu"]} for turn in gold["turns"]]}
    for mode in gold["modes"]:
        assert [row["checks"]["intent"] for row in turn_scores(gold, mode, observed)] == [True] * 4
    assert ds.journeys["booking-happy"]["expected_outcome"]["pickup_id"] == driver.place_id(
        {"place_ref": "vietmap:sha256:" + "a" * 64}
    )


def test_runner_records_partial_journey_and_stops_retry_on_budget(monkeypatch, tmp_path):
    from eval.release.dataset import read_json
    from eval.release.runner import run_release

    src = tmp_path / "clip.wav"
    with wave.open(str(src), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(3200))
    dataset = create(tmp_path / "data", src, 0, 90)

    class ProviderError(Exception):
        pass

    replay = SimpleNamespace(ProviderError=ProviderError, BudgetError=driver.BudgetExceededError)
    conditions = {"template_sha256": "same"}

    async def fake_attempt(_req, _dsn, _replay, _dir, _profile, meter, obs, spans):
        meter.charge("llm_requests")
        obs["outcome"] = {"booking_count": 0}
        spans.append(
            {
                "span_id": "db",
                "turn_id": None,
                "at_ms": 2,
                "stage": "db.final_count",
                "status": "simulated",
                "data": {"count": 0},
            }
        )
        raise ProviderError()

    monkeypatch.setattr(driver, "attempt", fake_attempt)
    monkeypatch.setattr(driver, "clone_database", lambda *_: "clone")
    monkeypatch.setattr(driver, "discard_clone", lambda *_: None)
    monkeypatch.setattr(driver, "database_snapshot", lambda *_: "same")
    build = {"git_sha": "a" * 40, "digest": "a" * 64}
    release = {"id": "tested", "git_sha": build["git_sha"], "builds": {"backend": build}, "provider_profile": {}}

    class Adapter:
        treatment = "fixture"

        def __call__(self, req):
            if req["action"] == "preflight":
                return {"modes": {"transcript": {"actions": ["SAY", "OPERATOR_CLAIM"], "fixtures": True}}}
            return {
                **driver.execute(req, replay, "qa", {}, conditions),
                "runtime": release["builds"],
                "provider_profile": {},
            }

    row = {"case_id": "operator-claim", "mode": "transcript", "reserve": LIMITS, "max_attempts": 2}
    plan = {
        "environment": "fixture",
        "harness": build,
        "qa_conditions": conditions,
        "partitions": {"p": [row]},
        "release": release,
        "limits": LIMITS,
    }
    out = tmp_path / "run"
    run_release(dataset, {"required_cases": []}, plan, "tested", build["git_sha"], "test", out, Adapter())
    assert len(read_json(out / "ledger.json")) == 1
    trace = read_json(out / "traces/a000001.json")
    assert trace["failure_kind"] == "provider" and trace["observation"]["outcome"]["booking_count"] == 0
    assert "budget exhausted" in read_json(out / "preflight.json")["operator-claim:transcript"]
