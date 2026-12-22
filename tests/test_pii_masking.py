"""Synthetic HTTP payload and evidence checks for GSM Voice privacy."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
from src.agents.pii import PiiMask
from src.agents.voice_address_judge import _judge
from src.agents.voice_turn_semantics import decode_booking_meaning
from src.services.voice_booking.deepseek import DeepSeekBookingClient

PHONE = "0912 345 678"
EMAIL = "fixture+voice@example.invalid"
ADDRESS = "cổng 2, 102/45 đường 3 Tháng 2, Đà Nẵng"


@pytest.fixture(params=("deepseek", "groq"))
def transport(request, monkeypatch, tmp_path):
    """Exercise each real serializer with a stubbed HTTP session."""
    session = Mock()
    ledger = tmp_path / "ledger.json"
    if request.param == "deepseek":
        monkeypatch.setenv("DEEPSEEK_API_KEY", "test")
        client = DeepSeekBookingClient(session=session, ledger=ledger)
    else:
        client = SimpleNamespace(key="test", model="test", ledger=ledger, session=session)

    def respond(content):
        encoded = json.dumps(content)
        if request.param == "deepseek":
            body = {"status": "completed", "output": [{"type": "message", "role": "assistant",
                    "content": [{"type": "output_text", "text": encoded}]}]}
        else:
            body = {"choices": [{"finish_reason": "stop", "message": {"content": encoded}}]}
        session.post.return_value.status_code = 200
        session.post.return_value.json.return_value = body

    def sent():
        session.post.assert_called_once()
        payload = session.post.call_args.kwargs["json"]
        wire = json.dumps(payload, ensure_ascii=False)
        assert [value for value in (PHONE, EMAIL) if value in wire] == []
        messages = payload["input" if request.param == "deepseek" else "messages"]
        return json.loads(messages[1]["content"])

    return client, respond, sent


def _affirm(evidence):
    keep = {"operation": "KEEP", "query": None, "number": None, "name": None, "evidence": None}
    return {
        "booking_code": None, "booking_for": None, "offer_context_edit": None,
        "intent": "CONTINUE", "action": "CONTINUE", "utterance_evidence": evidence,
        "route_updates": {"pickup": keep, "dropoff": keep},
        "booking_consent": {"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": evidence},
        "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None},
    }


def test_nlu_egress_and_exact_evidence(transport):
    client, respond, sent = transport
    transcript = f"Có, đặt đi, liên hệ {PHONE} hoặc {EMAIL}."
    masked = "Có, đặt đi, liên hệ <PHONE_1> hoặc <EMAIL_1>."
    respond(_affirm(masked))
    result = GsmVoiceUnderstanding(client)(transcript, {"recent": [EMAIL, PHONE, ADDRESS]})
    assert sent() == {"conversation": {"recent": ["<EMAIL_1>", "<PHONE_1>", ADDRESS]}, "utterance": masked}
    assert result["evidence"] == result["booking_consent"]["evidence"] == transcript
    assert decode_booking_meaning(result, transcript).consent.act == "AFFIRM"


def test_altered_placeholder_fails_evidence_check(transport):
    client, respond, _ = transport
    transcript = f"Có, đặt đi, gọi {PHONE} nhé"
    respond(_affirm("Có, đặt đi, gọi <PHONE_2> nhé"))
    result = GsmVoiceUnderstanding(client)(transcript, {})
    assert decode_booking_meaning(result, transcript) is None


def test_verification_egress_preserves_negation(transport):
    client, respond, sent = transport
    respond({"decision": "DENY"})
    transcript = f"Chưa đặt, gửi cho {EMAIL}, gọi {PHONE} sau."
    context = {"booking_for": "OTHER", "presented_question": f"Đặt xe cho {EMAIL}?",
               "presented_offer": f"Ô tô 7 chỗ, {ADDRESS}, liên hệ {PHONE}"}
    assert GsmVoiceUnderstanding(client).verify_booking_consent(transcript, context) == "DENY"
    assert sent() == {"utterance": "Chưa đặt, gửi cho <EMAIL_1>, gọi <PHONE_1> sau.",
                      "booking_for": "OTHER", "presented_question": "Đặt xe cho <EMAIL_1>?",
                      "presented_offer": f"Ô tô 7 chỗ, {ADDRESS}, liên hệ <PHONE_1>"}


def test_map_assessment_egress_preserves_candidate_ids_and_address(transport):
    client, respond, sent = transport
    respond({"pickup": {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}})
    data = {"utterance": f"Đón ở {ADDRESS}, gọi {PHONE}.", "service_region": "VN",
            "endpoints": {"pickup": {"query": ADDRESS, "candidates": [
                {"id": "pickup-1", "name": EMAIL, "label": f"{ADDRESS}, {PHONE}"}]},
                "dropoff": {"query": None, "candidates": []}}}
    assert _judge(client, data) == {"pickup": {"action": "PROPOSE", "ids": ["pickup-1"]},
                                    "dropoff": {"action": "KEEP", "ids": []}}
    assert sent() == {"utterance": f"Đón ở {ADDRESS}, gọi <PHONE_1>.", "service_region": "VN",
                      "endpoints": {"pickup": {"query": ADDRESS, "candidates": [
                          {"id": "pickup-1", "name": "<EMAIL_1>", "label": f"{ADDRESS}, <PHONE_1>"}]}}}


# Pattern regression cases adapted from VictorUIT, guardrails-safety at 4e37f2d.
@pytest.mark.parametrize(("text", "kind"), [
    ("Số tôi là 0912345678", "PHONE"),
    ("gọi tôi số 0912345678.", "PHONE"),
    ("gọi 0912 345 678 nhé", "PHONE"),
    ("gọi 0912.345.678 nhé", "PHONE"),
    ("số +84 912 345 678", "PHONE"),
    ("số 84912345678", "PHONE"),
    ("máy bàn 024 3826 4567", "PHONE"),
    ("mail fixture+voice@example.invalid nhé", "EMAIL"),
    ("căn cước 001 203 004 567", "ID"),
    ("cmnd của tôi là 123456789", "ID"),
    ("thẻ 4111 1111 1111 1111", "CARD"),
])
def test_masks_vietnamese_identifiers(text, kind):
    mask = PiiMask()
    masked = mask.text(text)
    assert f"<{kind}_1>" in masked
    assert not any(char.isdigit() for char in masked.replace(f"<{kind}_1>", "")) or kind == "EMAIL"
    assert mask.restore(masked) == text


@pytest.mark.parametrize("text", [
    "Đón ở số 2 Lạc Long Quân đến 102/45 Phố Huế",
    "Giá ba trăm ba mươi lăm nghìn, tức 335.908 đồng",
    "đón lúc 10:30 ngày 27/11/2026",
    "tra chuyến mã GSM-DEMO-8FB2894F57AA490ABABABA4",
    "chọn số hai, ô tô 7 chỗ",
    "123456789 không có ngữ cảnh căn cước",
    "1234 5678 9012 3456 không phải thẻ hợp lệ",
    "số cũ 0123456789",
    "react-toastify@10.0.6 và DSN postgresql://ci@127.0.0.1/db",
    '<path d="M120 58c47 0 73 28 73 62 0 37-31 61-73 61" /> d="M300 -10c-20 80 40 130 120 140"',
    'id 10000000-0000-4000-8000-000000000001, x 0.10829999519046396, y 179.0167236328125',
    "evidence/customer-call-5173-2026-11-22/C1.png và mã GSM-DEMO-20261116-0001",
])
def test_leaves_booking_data_untouched(text):
    mask = PiiMask()
    assert mask.text(text) == text
    assert not mask.counts


def test_same_value_reuses_placeholder_and_nested_data_round_trips():
    mask = PiiMask()
    data = {"utterance": "gọi 0912345678 hoặc 0987654321, nhắc lại 0912345678",
            "conversation": {"history": ["a@b.vn"], "n": 3}}
    masked = mask.apply(data)
    assert masked["utterance"] == "gọi <PHONE_1> hoặc <PHONE_2>, nhắc lại <PHONE_1>"
    assert masked["conversation"] == {"history": ["<EMAIL_1>"], "n": 3}
    assert mask.restore(masked) == data
    assert dict(mask.counts) == {"PHONE": 2, "EMAIL": 1}


def test_unknown_or_altered_placeholder_is_not_restored():
    mask = PiiMask()
    mask.text("0912345678")
    assert mask.restore("<PHONE_9> và PHONE_1") == "<PHONE_9> và PHONE_1"


def test_request_literals_in_later_nested_fields_are_reserved_before_masking():
    mask = PiiMask()
    original = {"utterance": f"Gửi {EMAIL} hoặc gọi {PHONE}.",
                "history": [{"contact": EMAIL, "prior_note": "Giữ nhãn <EMAIL_1> và <PHONE_1>.",
                             "<EMAIL_2>": "Nhãn trong bảng cũ"}]}
    masked = mask.apply(original)
    assert mask.restore(masked) == original
    assert mask.restore("<EMAIL_1>, <EMAIL_2>, <PHONE_1>") == "<EMAIL_1>, <EMAIL_2>, <PHONE_1>"
    assert masked["utterance"] == "Gửi <EMAIL_3> hoặc gọi <PHONE_2>."
    assert masked["history"][0]["contact"] == "<EMAIL_3>"
    assert mask.counts == {"EMAIL": 1, "PHONE": 1}


def test_plain_text_round_trip_preserves_literal_after_contact():
    mask = PiiMask()
    text = f"{EMAIL} có nhãn <EMAIL_1>."
    assert mask.restore(mask.text(text)) == text


def test_reserved_literal_range_can_extend_past_three_digits():
    mask = PiiMask()
    original = {"contact": EMAIL, "prior_notes": [f"<EMAIL_{i}>" for i in range(1, 1001)]}
    masked = mask.apply(original)
    assert masked["contact"] == "<EMAIL_1001>"
    assert mask.restore(masked) == original


def test_nlu_copied_literal_does_not_restore_contact_from_history(transport):
    client, respond, sent = transport
    transcript = "Có, đặt đi, giữ nhãn <EMAIL_1>."
    respond(_affirm(transcript))
    result = GsmVoiceUnderstanding(client)(transcript, {"recent": [EMAIL]})
    assert result["evidence"] == result["booking_consent"]["evidence"] == transcript
    assert sent() == {"conversation": {"recent": ["<EMAIL_2>"]}, "utterance": transcript}
    assert decode_booking_meaning(result, transcript).consent.act == "AFFIRM"
