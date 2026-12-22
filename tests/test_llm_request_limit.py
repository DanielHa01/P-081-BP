"""LLM request cap: the ledger refuses requests past the per-call or per-day limit, and the
voice graph then stops calling the model and hands the call to an operator."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import UTC, datetime
from threading import Barrier

import pytest

from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
from src.gsm.auth import GsmError
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.support import NLU_CALL_REF, NLU_LIMIT_CODE, record_nlu_request
from tests.test_voice_audit_log import Harness


@pytest.fixture(autouse=True)
def _limits(monkeypatch):
    monkeypatch.setenv("GSM_NLU_REQUESTS_PER_CALL", "2")
    monkeypatch.setenv("GSM_NLU_REQUESTS_PER_DAY", "5")


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_per_call_cap_refuses_the_next_request_without_writing_it(tmp_path):
    ledger = tmp_path / "nlu.jsonl"
    token = NLU_CALL_REF.set("call-a")
    try:
        record_nlu_request(ledger)
        record_nlu_request(ledger)
        with pytest.raises(GsmError) as refused:
            record_nlu_request(ledger)
    finally:
        NLU_CALL_REF.reset(token)
    assert refused.value.data["code"] == NLU_LIMIT_CODE and refused.value.status == 429
    assert [row["call_ref"] for row in _rows(ledger)] == ["call-a", "call-a"]

    # Another call still has its own budget.
    token = NLU_CALL_REF.set("call-b")
    try:
        record_nlu_request(ledger)
    finally:
        NLU_CALL_REF.reset(token)
    assert len(_rows(ledger)) == 3


def test_concurrent_judge_reservations_share_the_call_cap_without_lock_errors(tmp_path, monkeypatch):
    ledger = tmp_path / "nlu.jsonl"
    monkeypatch.setenv("GSM_NLU_REQUESTS_PER_CALL", "1")
    ready = Barrier(2, timeout=2)

    def reserve():
        ready.wait()
        try:
            record_nlu_request(ledger)
        except GsmError as error:
            return error.data["code"]
        return "reserved"

    token = NLU_CALL_REF.set("call-a")
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            tasks = [executor.submit(copy_context().run, reserve) for _ in range(2)]
            assert {task.result() for task in tasks} == {"reserved", NLU_LIMIT_CODE}
    finally:
        NLU_CALL_REF.reset(token)
    assert [row["call_ref"] for row in _rows(ledger)] == ["call-a"]


def test_per_day_cap_counts_every_call_and_ignores_earlier_days(tmp_path):
    ledger = tmp_path / "nlu.jsonl"
    ledger.write_text("".join(json.dumps({"at_utc": "2026-01-01T00:00:00+00:00", "reserved_requests": 1}) + "\n"
                              for _ in range(10)), encoding="utf-8")
    for _ in range(5):  # outside a call: only the daily cap applies
        record_nlu_request(ledger)
    with pytest.raises(GsmError) as refused:
        record_nlu_request(ledger)
    assert refused.value.data["code"] == NLU_LIMIT_CODE
    today = datetime.now(UTC).date().isoformat()
    assert sum(row["at_utc"].startswith(today) for row in _rows(ledger)) == 5


def test_invalid_limit_setting_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("GSM_NLU_REQUESTS_PER_DAY", "0")
    with pytest.raises(ValueError):
        record_nlu_request(tmp_path / "nlu.jsonl")


def test_understanding_does_not_send_a_request_past_the_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("GSM_NLU_REQUESTS_PER_DAY", "1")

    class Client(DeepSeekBookingClient):
        sent = 0

        def __init__(self):
            self.ledger = tmp_path / "nlu.jsonl"

        def complete(self, payload):
            Client.sent += 1
            raise OSError("offline")

    understanding = GsmVoiceUnderstanding(Client())
    with pytest.raises(GsmError):  # first request reaches the provider and fails as unavailable
        understanding("Đặt xe", {})
    with pytest.raises(GsmError) as refused:
        understanding("Đặt xe", {})
    assert refused.value.data["code"] == NLU_LIMIT_CODE
    assert Client.sent == 1


class LedgerHarness(Harness):
    """Interpretation reserves a real ledger request, as the DeepSeek client does."""

    def interpret(self, text, context):
        record_nlu_request(self.log_path.with_name("nlu.jsonl"))
        return super().interpret(text, context)


def test_graph_hands_the_call_to_an_operator_once_the_call_cap_is_reached(tmp_path):
    harness = LedgerHarness(tmp_path)
    for index in range(2):
        _, reply = harness.say(f"ừm {index}", intent="CONTINUE", action="UNCLEAR")
        assert not reply.handoff
    _, reply = harness.say("ừm nữa", intent="CONTINUE", action="UNCLEAR")

    assert reply.handoff
    assert ("request_operator", {"reason_code": "TOOL_FAILURE",
                                 "expected_context_revision": harness.backend.revision}) in harness.backend.commands
    assert len(harness.backend.manual_grants) == 1
    assert harness.backend.bookings == []
    assert harness.lines()[-1]["error_code"] == NLU_LIMIT_CODE
    rows = _rows(tmp_path / "nlu.jsonl")
    assert len(rows) == 2 and len({row["call_ref"] for row in rows}) == 1
