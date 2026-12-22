"""Every voice turn leaves one audit line: model version, decision, approver, never the words spoken."""

import json
from unittest.mock import patch
from uuid import uuid4

import pytest

from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph, VoiceScope
from src.gsm.auth import GsmError
from src.services.voice_booking import audit
from tests.test_api.test_voice_booking_graph import Replay


class Harness:
    def __init__(self, tmp_path, *, verdict="AUTHORIZE", path=None):
        self.backend = Replay()
        self.customer, self.call = uuid4(), uuid4()
        self.outputs = {}
        self.log_path = path or tmp_path / "audit.jsonl"
        self.audit = audit.VoiceAuditLog(self.log_path, provider="deepseek", model="deepseek-flash")
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
                                       verify_booking_consent=lambda _text, _context: verdict, audit=self.audit)

    def interpret(self, text, context):
        raw = self.outputs[text]
        if isinstance(raw, Exception):
            raise raw
        act = {"CONFIRM": "AFFIRM"}.get(raw.get("action")) if context["waiting_for"] == "BOOKING" else None
        return {**raw,
                "booking_consent": {"act": act or "NONE", "target": "BOOKING_OFFER" if act else None,
                                    "evidence": text if act else None},
                "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None}}

    def say(self, text, *, turn_id=None, **decision):
        self.outputs[text] = decision.pop("raise_", None) or {"evidence": text, **decision}
        turn = FinalTurn(self.customer, self.call, self.backend.epoch, turn_id or uuid4(), text)
        return turn, self.graph.run(turn)

    def offer_booking(self):
        self.backend.route_confirmed = self.backend.quote_active = self.backend.confirmation_active = True
        scope = VoiceScope(self.customer, self.call, self.backend.epoch)
        offer = self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id)
        assert self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation)

    def lines(self):
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()]


def test_confirmed_booking_records_model_version_approver_and_booking_code(tmp_path):
    harness = Harness(tmp_path)
    harness.offer_booking()
    spoken = "Dạ có ạ, số tôi 0912345678"
    _, reply = harness.say(spoken, action="CONFIRM")

    assert "Mã chuyến đang hiện trên màn hình" in reply.text
    [entry] = harness.lines()
    assert entry["schema"] == "gsm08-voice-audit-v1"
    assert (entry["provider"], entry["model"]) == ("deepseek", "deepseek-flash")
    assert len(entry["prompt_version"]) == 16
    assert entry["llm_calls"] == {"nlu_calls": 1, "verifier_calls": 1, "address_judge_calls": 0}
    assert entry["consent_act"] == "AFFIRM" and entry["verifier"] == "AUTHORIZE"
    assert entry["booking_code"] == "REAL-BACKEND-CODE"
    assert entry["approved_by"] == "CUSTOMER_CONSENT+VERIFIER"
    assert entry["input_sha256"] == audit.sha256(spoken)
    assert entry["reply_sha256"] == audit.sha256(reply.text)


def test_audit_line_never_contains_the_transcript_or_reply_text(tmp_path):
    harness = Harness(tmp_path)
    harness.offer_booking()
    _, reply = harness.say("Dạ có ạ, gọi 0912345678 khi tới", action="CONFIRM")
    raw = harness.log_path.read_text(encoding="utf-8")
    assert "0912345678" not in raw and "Dạ có ạ" not in raw
    assert reply.text not in raw
    assert str(harness.call) not in raw


def test_verifier_denial_is_audited_without_a_booking(tmp_path):
    harness = Harness(tmp_path, verdict="DENY")
    harness.offer_booking()
    harness.say("Có", action="CONFIRM")
    [entry] = harness.lines()
    assert harness.backend.bookings == []
    assert entry["verifier"] == "DENY" and entry["booking_code"] is None and entry["approved_by"] is None


def test_handoff_is_approved_by_the_operator_queue(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Cho tôi gặp tổng đài viên", intent="HANDOFF")
    [entry] = harness.lines()
    assert reply.handoff
    assert entry["decision"]["intent"] == "HANDOFF"
    assert entry["reply_kind"] == "HANDOFF" and entry["approved_by"] == "OPERATOR_QUEUE"


def test_rejected_duplicate_and_failed_turns_are_all_audited(tmp_path):
    harness = Harness(tmp_path)
    harness.say("x" * 2001)
    turn_id = uuid4()
    harness.say("Cho tôi gặp tổng đài viên", turn_id=turn_id, intent="HANDOFF")
    harness.say("Cho tôi gặp tổng đài viên", turn_id=turn_id, intent="HANDOFF")
    harness.say("Đặt xe", raise_=GsmError(503, "PROVIDER_TIMEOUT", "Provider timed out."))

    outcomes = [(entry["outcome"], entry["error_code"]) for entry in harness.lines()]
    assert outcomes == [("REJECTED_INPUT", None), ("OK", None), ("DUPLICATE_IGNORED", None),
                        ("HANDLED_ERROR", "PROVIDER_TIMEOUT")]


def test_unexpected_exception_is_audited_and_still_raised(tmp_path):
    harness = Harness(tmp_path)
    with pytest.raises(RuntimeError):
        harness.say("Đặt xe", raise_=RuntimeError("bug"))
    [entry] = harness.lines()
    assert entry["outcome"] == "UNHANDLED_ERROR" and entry["reply_kind"] == "SILENT"


def test_audit_write_failure_does_not_break_the_call(tmp_path):
    blocked = tmp_path / "is-a-file"
    blocked.write_text("")
    harness = Harness(tmp_path, path=blocked / "audit.jsonl")
    with patch("src.services.voice_booking.audit.instant") as trace:
        _, reply = harness.say("Cho tôi gặp tổng đài viên", intent="HANDOFF")
    assert reply.handoff
    trace.assert_called_once_with("audit.write_failed")


def test_prompt_version_changes_when_any_prompt_changes(tmp_path):
    first, second = tmp_path / "a.md", tmp_path / "b.md"
    first.write_text("rule one\n")
    second.write_text("rule two\n")
    before = audit.prompt_version((first, second))
    second.write_text("rule two, edited\n")
    assert audit.prompt_version((first, second)) != before
    first.write_bytes(b"rule one\r\n")
    second.write_text("rule two\n")
    assert audit.prompt_version((first, second)) == before
