from uuid import uuid4

import pytest

from scripts.voice_ui_qa_full_transcript import StagedTranscript
from src.agents.voice_address_judge import checked_lookup
from src.agents.voice_address_recovery import access_point, numbered_access_point
from src.agents.voice_turn_semantics import _decode_address_update
from src.gsm.address_labels import distinct_verified_places
from src.services.voice_booking.timing import binding


@pytest.mark.asyncio
async def test_transcript_requires_matching_call_and_turn_and_is_consumed_once():
    stt = StagedTranscript()
    call, other, turn = uuid4(), uuid4(), uuid4()
    stt.stage(call, turn, "Điểm đón là Ga Hà Nội.")
    with binding(call_id=other, turn_id=turn):
        assert (await stt.transcribe(None)).transcript == ""
    with binding(call_id=call, turn_id=uuid4()):
        assert (await stt.transcribe(None)).transcript == ""
    with binding(call_id=call, turn_id=turn):
        assert (await stt.transcribe(None)).transcript == "Điểm đón là Ga Hà Nội."
        assert (await stt.transcribe(None)).transcript == ""


@pytest.mark.asyncio
async def test_expired_transcript_cannot_be_used(monkeypatch):
    call, turn = uuid4(), uuid4()
    stt = StagedTranscript()
    monkeypatch.setattr("scripts.voice_ui_qa_full_transcript.monotonic", lambda: 10)
    stt.stage(call, turn, "Đồng ý đặt chuyến.")
    monkeypatch.setattr("scripts.voice_ui_qa_full_transcript.monotonic", lambda: 40)
    with binding(call_id=call, turn_id=turn):
        assert (await stt.transcribe(None)).transcript == ""


def test_judged_address_keeps_evidence_grounding():
    transcript = "Đón ở cổng đón trả khách Nhà hát Lớn."
    raw = {"operation": "SET", "evidence": transcript[:-1], "query": "cổng đón trả khách Nhà hát Lớn",
           "number": None, "name": None}
    assert _decode_address_update(raw, transcript, "pickup").operation == "UNCLEAR"
    assert _decode_address_update(raw, transcript, "pickup", judged=True).operation == "SET"
    assert _decode_address_update({**raw, "query": "cổng 1 Nhà hát Lớn"}, transcript, "pickup",
                                  judged=True).operation == "UNCLEAR"


def test_spoken_gate_numbers_are_scoped_to_the_gate():
    assert numbered_access_point("Cổng số hai mươi mốt của Bệnh viện Trung tâm") == ("21", "Bệnh viện Trung tâm")
    assert numbered_access_point("Cổng Hai Bà Trưng") is None
    assert numbered_access_point("Cổng số một trăm Bệnh viện Trung tâm") is None


def test_only_identical_named_points_share_a_spoken_option():
    first = {"display_address": "Cổng Hà", "location": {"lat": 21.0, "lng": 105.0}}
    nearby = {**first, "location": {"lat": 21.00001, "lng": 105.0}}
    other = {**first, "display_address": "Cổng Hạ"}
    unverified = {"display_address": "Cổng Hà"}
    rows = [first, {**first, "place_ref": "another-ref"}, nearby, other, unverified, unverified]
    assert distinct_verified_places(rows) == [first, nearby, other, unverified, unverified]


def test_judge_search_keeps_a_spoken_gate_attached_only_to_its_venue():
    utterance = "Đón ở Ga Sài Gòn, đến cổng phía đông Bảo tàng Chứng tích Chiến tranh."
    def query(place, slot):
        raw = {"operation": "SET", "evidence": place, "query": place, "number": None, "name": None}
        return _decode_address_update(raw, utterance, slot, judged=True)
    assert query("Ga Sài Gòn", "pickup").query == "Ga Sài Gòn"
    assert query("Bảo tàng Chứng tích Chiến tranh", "dropoff").query == "cổng phía đông Bảo tàng Chứng tích Chiến tranh"
    utterance = "Đón ở Ga Sài Gòn, đến cổng số 2 của Ga Sài Gòn."
    assert query("Ga Sài Gòn", "dropoff").operation == "UNCLEAR"


@pytest.mark.parametrize("available", [False, True])
@pytest.mark.parametrize("gate", ["1", "một", "số một"])
def test_numbered_gate_never_silently_uses_generic_entrance(monkeypatch, available, gate):
    query = f"Cổng {gate} Bệnh viện Trung tâm"
    adjacent = {"display_address": "Cổng 11 Bệnh viện Trung tâm, phố A"}
    different_venue = {"display_address": "Cổng 1 Bệnh viện khác, phố A"}
    fallback = {"display_address": "Bệnh viện Trung tâm, phố A"}
    exact = {"display_address": "Bệnh viện Trung tâm Cổng số 1, phố A"}
    judged = [adjacent, different_venue, fallback, *([exact] if available else [])]

    def judge_addresses(_text, _proposed, _judge):
        return {"judge_error": None, "endpoints": {"dropoff": {
            "error": None, "candidates": judged, "judge": {"action": "PROPOSE" if available else "NO_MATCH"},
        }}}, {"dropoff": judged}

    def search(venue, *, require_relevance):
        assert not available
        assert venue == "Bệnh viện Trung tâm" and require_relevance
        return [adjacent, {"display_address": "Nhà thuốc Bệnh viện Trung tâm"}, fallback]

    monkeypatch.setattr("src.agents.voice_address_judge.vietmap.search", search)
    assert checked_lookup(None, query, "dropoff", query, assess=judge_addresses) == (
        ([exact], None) if available else ([], fallback)
    )


def test_numbered_gate_does_not_promote_ambiguous_single_survivor(monkeypatch):
    query = "Cổng 1 Bệnh viện Trung tâm"
    exact = {"display_address": "Bệnh viện Trung tâm Cổng số 1, phố A"}

    def assess(_text, _proposed, _judge):
        return {"judge_error": None, "endpoints": {"dropoff": {
            "error": None, "candidates": [1, 2], "judge": {"action": "ASK"},
        }}}, {"dropoff": [exact]}

    def unexpected_search(*_args, **_kwargs):
        pytest.fail("An ambiguous gate should ask for clarification")

    monkeypatch.setattr("src.agents.voice_address_judge.vietmap.search", unexpected_search)
    assert checked_lookup(None, query, "dropoff", query, assess=assess) == ([], None)


def test_directional_entrance_requires_place_evidence_even_if_judge_proposes():
    query = "Cổng phía đông của Bảo tàng Chứng tích Chiến tranh"
    assert access_point("Cổng Đông Bà") is None
    for label, accepted in [("Bảo tàng Chứng tích Chiến tranh", False),
                            ("Cổng phía tây Bảo tàng Chứng tích Chiến tranh", False),
                            ("Cổng Đông Bảo tàng Chứng tích Chiến tranh", True)]:
        point = {"display_address": label}

        def assess(*_):
            return {"judge_error": None, "endpoints": {"dropoff": {
                "error": None, "candidates": [point], "judge": {"action": "PROPOSE"},
            }}}, {"dropoff": [point]}

        expected = ([point], None) if accepted else ([], point if label == "Bảo tàng Chứng tích Chiến tranh" else None)
        assert checked_lookup(None, query, "dropoff", query, assess=assess) == expected


def test_numbered_gate_with_empty_autocomplete_can_offer_verified_venue(monkeypatch):
    query = "Cổng 1 Bệnh viện Trung tâm"
    fallback = {"display_address": "Bệnh viện Trung tâm, phố A"}
    monkeypatch.setattr("src.agents.voice_address_judge._autocomplete", lambda _role, _query: ([], {}))

    def search(venue, *, require_relevance):
        assert venue == "Bệnh viện Trung tâm" and require_relevance
        return [fallback]

    monkeypatch.setattr("src.agents.voice_address_judge.vietmap.search", search)
    assert checked_lookup(None, query, "dropoff", query) == ([], fallback)


@pytest.mark.parametrize("locality", ["", ", Thành phố Hà Nội"])
def test_gate_alternative_requires_the_facility_itself_and_stated_locality(monkeypatch, locality):
    query = "Cổng số 37 Bệnh viện Trung tâm" + locality
    monkeypatch.setattr("src.agents.voice_address_judge._autocomplete", lambda *_: ([], {}))
    branch = {"display_address": "Bệnh viện Trung tâm chi nhánh 2, Hà Nội"}
    nearby = {"display_address": "Bệnh viện Trung tâm Nhà thuốc, Hà Nội"}
    elsewhere = {"display_address": "Bệnh viện Trung tâm, Đà Nẵng"}
    hanoi = {"display_address": "Bệnh viện Trung tâm, Hà Nội"}
    results = [branch, nearby, elsewhere, hanoi]
    monkeypatch.setattr("src.agents.voice_address_judge.vietmap.search", lambda *_, **__: results)
    assert checked_lookup(None, query, "dropoff", query) == ([], hanoi if locality else elsewhere)
    results[:] = [branch, nearby]
    assert checked_lookup(None, query, "dropoff", query) == ([], None)


def test_bach_mai_street_embedded_in_place_name_and_locality_attached_to_one_endpoint(monkeypatch):
    gate = "Cổng 1 Bệnh viện Bạch Mai"
    hospital = {"display_address": "Bệnh Viện Bạch Mai Đường Giải Phóng, Phường Kim Liên, Thành phố Hà Nội"}
    wrong_city = {"display_address": "Bệnh viện Bạch Mai, Thành phố Đà Nẵng"}
    branch = {"display_address": "Bệnh Viện Bạch Mai Cơ Sở Ninh Bình Đường Quốc Lộ 21B, Tỉnh Ninh Bình"}
    shop = {"display_address": "Bệnh Viện Bạch Mai Nhà thuốc Đường Giải Phóng, Hà Nội"}
    monkeypatch.setattr("src.agents.voice_address_judge._autocomplete", lambda *_: ([], {}))
    candidates = [branch, shop, wrong_city, hospital]
    monkeypatch.setattr("src.agents.voice_address_judge.vietmap.search", lambda *_, **__: candidates)
    text = "Đón tôi tại Ga Đà Nẵng, đến cổng 1 Bệnh viện Bạch Mai, Hà Nội."
    assert checked_lookup(None, text, "dropoff", gate) == ([], hospital)
    candidates[:] = [branch, shop, hospital]
    assert checked_lookup(None, "Đón ở Ga Đà Nẵng, đến " + gate, "dropoff", gate) == ([], hospital)

@pytest.mark.parametrize("has_verified_pin", [False, True])
def test_unverified_house_number_is_a_clarification_not_a_provider_failure(has_verified_pin):
    query = "02 Lê Văn Thiêm, Hà Nội"
    choices = [{"display_address": "2 Lê Văn Thiêm, Hà Nội"}] if has_verified_pin else []

    def assess(*_args):
        return {"judge_error": None, "endpoints": {"dropoff": {
            "error": None, "candidates": [1, 2], "judge": {"action": "PROPOSE"},
            "rejected": [{"reason": "ADDRESS_NUMBER_UNVERIFIED"}],
        }}}, {"dropoff": choices}

    assert checked_lookup(None, query, "dropoff", query, assess=assess) == (choices, None)
