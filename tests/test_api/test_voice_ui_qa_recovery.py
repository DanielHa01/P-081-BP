from uuid import uuid4

import pytest

from src.agents.voice_address_recovery import _CHOOSE, _proposal_words, new_proposal
from src.services.voice_booking.gsm_turns import FinalTurn


@pytest.mark.parametrize("words, selects", [
    ("Ok, chọn điểm này đi", True),
    ("Dạ, dùng điểm này nhé", True),
    ("Dạ, có ạ.", True),
    ("Vâng ạ", False),
    ("Đã có", False),
    ("“Có”", False),
    ("Có…", False),
    ("Có?", False),
    ("Đúng điểm này à", False),
    ("Đừng điểm này nhé", False),
    ("Ok, không chọn điểm này nhé", False),
    ("Chọn điểm này nếu xe vào được", False),
    ("Chọn điểm này và đặt luôn", False),
])
def test_address_choice_words_require_a_whole_explicit_choice(words, selects):
    assert (_proposal_words(words) in _CHOOSE) is selects


@pytest.mark.parametrize(("slot", "label"), [("pickup", "đón"), ("dropoff", "đến")])
def test_offer_explains_missing_address_and_asks_before_selecting(slot, label):
    query = "cổng 1 Bệnh viện Bạch Mai"
    turn = FinalTurn(uuid4(), uuid4(), 0, uuid4(), query)
    address = {"display_address": "Bệnh viện Bạch Mai, đường Giải Phóng"}
    proposal, reply = new_proposal(slot, query, address, turn, 4)
    assert reply.text == (
        "Dạ, em chưa tìm thấy cổng 1 Bệnh viện Bạch Mai trên bản đồ. "
        f"Bác có muốn chọn Bệnh viện Bạch Mai, đường Giải Phóng làm điểm {label} thay thế không ạ?"
    )
    assert proposal.current(turn, {"status": "ACTIVE", "audio_epoch": 0, "context_revision": 4})
    assert not proposal.current(turn, {"status": "ACTIVE", "audio_epoch": 0, "context_revision": 5})
    assert not proposal.current(FinalTurn(uuid4(), turn.call_id, 0, uuid4(), "Chọn điểm này"))


def test_missing_address_asks_for_a_landmark_without_inventing_an_alternative():
    query = "cổng 1 Bệnh viện Bạch Mai"
    turn = FinalTurn(uuid4(), uuid4(), 0, uuid4(), query)
    _, reply = new_proposal("dropoff", query, None, turn, 4, lookup_miss=True)
    assert reply.text == (f"Em chưa tìm thấy {query} trên bản đồ. "
                          "Bác cho em xin tên đường hoặc một mốc gần điểm đến được không ạ?")
    assert reply.address_not_found and reply.presentation is None
