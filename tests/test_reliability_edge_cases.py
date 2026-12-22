"""Edge cases from docs/edge-cases.md: each row marked as handled has a test here or names one elsewhere."""

from uuid import uuid4

from src.agents.voice_turn_semantics import INTERPRETATION_UNAVAILABLE
from src.gsm.auth import GsmError
from tests.test_voice_audit_log import Harness


def test_out_of_scope_question_is_redirected_to_supported_services(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Thời tiết hôm nay thế nào", intent="OTHER")
    assert all(service in reply.text for service in ("hỏi giá", "đặt xe", "tra chuyến", "tổng đài viên"))
    assert harness.backend.bookings == []


def test_llm_output_with_unknown_values_is_treated_as_unclear_not_trusted(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Đặt xe bay", intent="FLY", action="BOOK_NOW")
    assert reply.clarification == "pickup"
    assert [name for name, _ in harness.backend.commands] == ["read_call"]
    assert harness.backend.bookings == []


def test_llm_copied_field_not_found_in_transcript_is_rejected(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Đặt xe giúp tôi", intent="BOOK", pickup="Sân bay Nội Bài")
    assert reply.clarification == "pickup"
    assert not any(name == "search_address" for name, _ in harness.backend.commands)


def test_llm_unavailable_tells_the_customer_and_offers_an_operator(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Đặt xe", raise_=GsmError(503, INTERPRETATION_UNAVAILABLE, "LLM unavailable"))
    assert "chưa hiểu" in reply.text and "tổng đài viên" in reply.text
    assert harness.lines()[-1]["outcome"] == "HANDLED_ERROR"


def test_map_provider_timeout_gives_an_understandable_reply_not_silence(tmp_path):
    harness = Harness(tmp_path)
    _, reply = harness.say("Đặt xe", raise_=GsmError(504, "PROVIDER_TIMEOUT", "Map timed out"))
    assert "chưa tìm được địa chỉ" in reply.text.casefold() and "nói lại" in reply.text
    assert harness.backend.bookings == []


def test_repeated_unclear_turns_escape_to_manual_entry_or_operator_once(tmp_path):
    harness = Harness(tmp_path)
    replies = [harness.say(f"ừm {index}", intent="CONTINUE", action="UNCLEAR")[1] for index in range(4)]
    # The first ask and one repeat stay plain; the third identical ask adds the escape hatch.
    assert all("tổng đài viên" not in reply.text for reply in replies[:2])
    assert all("nhập tay hoặc yêu cầu gặp tổng đài viên" in reply.text for reply in replies[2:])
    assert len(harness.backend.manual_grants) == 1


def test_empty_and_oversized_transcripts_never_reach_the_llm(tmp_path):
    harness = Harness(tmp_path)
    for text in ("   ", "a" * 2001):
        _, reply = harness.say(text)
        assert "nói lại ngắn gọn hơn" in reply.text
    assert harness.outputs and all(entry["llm_calls"]["nlu_calls"] == 0 for entry in harness.lines())


def test_session_turn_limit_ends_runaway_calls(tmp_path):
    harness = Harness(tmp_path)
    harness.say("Cho tôi gặp tổng đài viên", intent="HANDOFF")
    call = harness.graph._calls[harness.call]  # noqa: SLF001 - fill the per-call history to the cap directly
    call.closed = False
    call.seen.update(uuid4() for _ in range(4096 - len(call.seen)))
    _, reply = harness.say("Đặt xe", intent="BOOK")
    assert "Phiên thoại đã dài" in reply.text
    assert harness.lines()[-1]["outcome"] == "SESSION_TURN_LIMIT"
