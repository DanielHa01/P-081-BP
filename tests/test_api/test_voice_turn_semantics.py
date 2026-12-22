"""Offline contract checks for booking consent and vehicle changes."""

from dataclasses import FrozenInstanceError

import pytest

from src.agents import voice_turn_semantics as semantics
from src.agents.voice_turn_semantics import SCHEMA, decode_booking_meaning


def _output(*, consent=None, vehicle=None, context_edit=None, **legacy):
    return {
        "booking_consent": {"act": "NONE", "target": None, "evidence": None, **(consent or {})},
        "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None,
                           "evidence": None, **(vehicle or {})},
        "offer_context_edit": context_edit,
        **legacy,
    }


def test_groq_schema_is_closed_and_requires_both_semantic_objects():
    assert "option_id" not in SCHEMA["properties"]
    assert "vehicle" not in SCHEMA["properties"]
    assert "offer_context_edit" in SCHEMA["required"]
    assert SCHEMA["properties"]["offer_context_edit"]["type"] == ["string", "null"]
    for field in ("booking_consent", "vehicle_update"):
        assert field in SCHEMA["required"]
        schema = SCHEMA["properties"][field]
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == schema["properties"].keys()


def test_g01_affirmation_with_vehicle_reference_decodes_without_a_mutation():
    text = "Ok, đặt cho tôi chuyến này."
    result = decode_booking_meaning(_output(
        consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": text},
        vehicle={"operation": "REFERENCE", "evidence": "chuyến này"},
        intent="BOOK", action="CONFIRM", pickup="Ga Hà Nội", booking_for="OTHER", candidate_number=True,
    ), text)
    assert result is not None
    assert (result.consent.act, result.consent.target, result.consent.evidence) == ("AFFIRM", "BOOKING_OFFER", text)
    assert result.vehicle.operation == "REFERENCE"
    assert result.vehicle.category is result.vehicle.option_id is None
    assert result.context_edit_evidence is None
    with pytest.raises(FrozenInstanceError):
        result.vehicle.category = "CAR"


@pytest.mark.parametrize(("text", "act", "target"), [
    ("Có", "AFFIRM", "BOOKING_OFFER"),
    ("Không cần đổi gì, đặt chuyến này giúp tôi.", "AFFIRM", "BOOKING_OFFER"),
    ("Hai địa điểm đều đúng", "AFFIRM", "ROUTE"),
    ("Giá ổn ạ", "AFFIRM", "FARE"),
    ("Khoan, đừng đặt", "REJECT", "BOOKING_OFFER"),
    ("Nếu dưới 50 nghìn thì đặt", "CONDITIONAL", "BOOKING_OFFER"),
])
def test_booking_act_preserves_classified_scope_and_polarity(text, act, target):
    result = decode_booking_meaning(_output(consent={"act": act, "target": target, "evidence": text}), text)
    assert result is not None
    assert (result.consent.act, result.consent.target) == (act, target)


def test_valid_semantic_edit_is_exposed_even_if_the_same_turn_also_affirms():
    text = "Đồng ý đặt, nhưng chọn ô tô bốn chỗ."
    option_id = "00000000-0000-0000-0000-000000000001"
    result = decode_booking_meaning(_output(
        consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": text},
        vehicle={"operation": "SET", "category": "CAR", "option_id": option_id, "evidence": "chọn ô tô bốn chỗ"},
    ), text)
    assert result is not None
    assert (result.vehicle.operation, result.vehicle.category, result.vehicle.option_id) == ("SET", "CAR", option_id)


def test_evidence_accepts_case_and_canonical_accents_without_stripping_diacritics():
    raw = _output(consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": "  có\n "})
    assert decode_booking_meaning(raw, "  Co\u0301  ") is not None
    assert decode_booking_meaning(raw, "  Co  ") is None


def test_booking_affirmation_cannot_cherry_pick_evidence_from_a_conditional_turn():
    raw = _output(consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": "đặt"})
    assert decode_booking_meaning(raw, "Nếu dưới 50 nghìn thì đặt.") is None


def test_only_booking_affirmation_requires_whole_turn_evidence():
    raw = _output(consent={"act": "AFFIRM", "target": "ROUTE", "evidence": "hai điểm đều đúng"})
    assert decode_booking_meaning(raw, "Dạ, hai điểm đều đúng.") is not None
    raw = _output(consent={"act": "CONDITIONAL", "target": "BOOKING_OFFER", "evidence": "nếu dưới 50 nghìn thì đặt"})
    assert decode_booking_meaning(raw, "Dạ, nếu dưới 50 nghìn thì đặt.") is not None


@pytest.mark.parametrize(("text", "edit_evidence"), [
    ("Đồng ý, mà cho tôi xuống ở VinUni.", "cho tôi xuống ở VinUni"),
    ("Đồng ý, nhưng đổi người đi thành tôi.", "đổi người đi thành tôi"),
    ("Không cần đổi điểm đón, đặt chuyến này giúp tôi.", None),
])
def test_context_edit_evidence_is_explicit_and_grounded_in_the_turn(text, edit_evidence):
    raw = _output(
        consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": text},
        context_edit=edit_evidence,
    )
    result = decode_booking_meaning(raw, text)
    assert result is not None
    assert result.context_edit_evidence == edit_evidence


def test_injected_output_without_context_edit_field_defaults_to_no_edit():
    raw = _output()
    del raw["offer_context_edit"]
    result = decode_booking_meaning(raw, "Có")
    assert result is not None
    assert result.context_edit_evidence is None


def test_unclear_is_separate_from_invalid_and_keep():
    unclear = _output(consent={"act": "UNCLEAR", "target": "UNKNOWN"}, vehicle={"operation": "UNCLEAR"})
    result = decode_booking_meaning(unclear, "Ờ…")
    assert result is not None
    assert result.consent.act == "UNCLEAR"
    assert result.vehicle.operation == "UNCLEAR"
    assert decode_booking_meaning({}, "Ờ…") is None


@pytest.mark.parametrize("raw", [
    None,
    _output(consent={"act": "AFFIRM", "target": None, "evidence": "đặt"}),
    _output(consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": "tôi đồng ý"}),
    _output(consent={"act": "REJECT", "target": "BOOKING_OFFER"}),
    _output(consent={"act": "CONDITIONAL", "target": "BOOKING_OFFER", "evidence": True}),
    _output(consent={"act": [], "target": "BOOKING_OFFER", "evidence": "đặt"}),
    _output(consent={"act": "NONE", "target": "BOOKING_OFFER"}),
    _output(consent={"target": "BOOK", "basis": "injected"}),
    _output(vehicle={"operation": "KEEP", "category": "CAR"}),
    _output(vehicle={"operation": "REFERENCE", "category": "CAR"}),
    _output(vehicle={"operation": "SET", "category": "CAR", "evidence": " "}),
    _output(vehicle={"operation": "SET", "evidence": "đặt"}),
    _output(vehicle={"operation": "SET", "option_id": "x" * 36, "evidence": "đặt"}),
    _output(vehicle={"operation": "UNCLEAR", "category": "CAR"}),
    {**_output(), "vehicle_update": {"operation": "KEEP"}},
    _output(context_edit=" "),
    _output(context_edit=True),
    _output(context_edit="đổi điểm đón sang Nhà Hát Lớn"),
])
def test_invalid_or_ungrounded_arms_cannot_supply_a_booking_meaning(raw):
    assert decode_booking_meaning(raw, "đặt chuyến này") is None


def _address(operation="KEEP", **payload):
    return {"operation": operation, "query": None, "number": None, "name": None, "evidence": None, **payload}


def test_provider_route_schema_requires_two_closed_address_objects():
    schema = SCHEMA["properties"]["route_updates"]
    assert "route_updates" in SCHEMA["required"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"pickup", "dropoff"}
    for address in schema["properties"].values():
        assert address["additionalProperties"] is False
        assert set(address["required"]) == {"operation", "query", "number", "name", "evidence", "menu_number"}


@pytest.mark.parametrize(("text", "pickup", "dropoff"), [
    (
        "Đến Nhà Hát Lớn, đón tôi ở Ga Hà Nội.",
        _address("SET", query="Ga Hà Nội", evidence="đón tôi ở Ga Hà Nội"),
        _address("SET", query="Nhà Hát Lớn", evidence="Đến Nhà Hát Lớn"),
    ),
    (
        "Đặt xe ô tô từ Ga Hà Nội đến Nhà Hát Lớn, giá khoảng bao nhiêu?",
        _address("SET", query="Ga Hà Nội", evidence="từ Ga Hà Nội"),
        _address("SET", query="Nhà Hát Lớn", evidence="đến Nhà Hát Lớn"),
    ),
    (
        "Đến Bảo tàng Hà Nội, à nhầm, đến Nhà Hát Lớn.",
        _address(),
        _address("SET", query="Nhà Hát Lớn", evidence="Đến Bảo tàng Hà Nội, à nhầm, đến Nhà Hát Lớn"),
    ),
    (
        "Đón ở Ga Hà Nội, trả ở Nội Bài hay Nhà Hát Lớn, tôi chưa chắc.",
        _address("SET", query="Ga Hà Nội", evidence="Đón ở Ga Hà Nội"),
        _address("UNCLEAR", evidence="Nội Bài hay Nhà Hát Lớn"),
    ),
    (
        "Chọn số hai, Ga Cát Linh, rồi trả ở Nhà Hát Lớn.",
        _address("SELECT", number=2, name="Ga Cát Linh", evidence="Chọn số hai, Ga Cát Linh"),
        _address("SET", query="Nhà Hát Lớn", evidence="trả ở Nhà Hát Lớn"),
    ),
    (
        "Đón tôi ở số 2 Lạc Long Quân.",
        _address("SET", query="số 2 Lạc Long Quân", evidence="Đón tôi ở số 2 Lạc Long Quân"),
        _address(),
    ),
])
def test_raw_role_updates_preserve_grounded_payloads(text, pickup, dropoff):
    raw = {"route_updates": {"pickup": pickup, "dropoff": dropoff}, "pickup": "wrong legacy value"}
    assert semantics.decode_route_updates(raw, text) == semantics.RouteUpdates(
        semantics.AddressUpdate(**pickup), semantics.AddressUpdate(**dropoff)
    )


@pytest.mark.parametrize(("overrides", "expected"), [
    ({}, "KEEP"),
    ({"evidence": None}, "KEEP"),
    ({"evidence": "invented"}, "UNCLEAR"),
    ({"query": "Ga Hà Nội"}, "UNCLEAR"),
    ({"name": "Ga Hà Nội"}, "UNCLEAR"),
    ({"number": 2}, "UNCLEAR"),
    ({"menu_number": 2}, "UNCLEAR"),
    ({"resolution": "REPLACE"}, "UNCLEAR"),
    ({"operation": "UNCLEAR"}, "UNCLEAR"),
    ({"operation": "CLEAR"}, "UNCLEAR"),
])
def test_structured_keep_canonicalizes_only_grounded_non_mutating_payload(overrides, expected):
    text = "đón ở Ga Hà Nội, điểm đến giữ nguyên"
    pickup = {**_address("SET", query="Ga Hà Nội", evidence="đón ở Ga Hà Nội"), "resolution": "REPLACE"}
    dropoff = {**_address("KEEP", evidence="điểm đến giữ nguyên"), "resolution": None, **overrides}
    decoded = semantics.decode_route_updates({"route_updates": {"pickup": pickup, "dropoff": dropoff}},
                                             text, judged=True, structured=True)
    assert decoded.pickup == semantics.AddressUpdate(**pickup)
    evidence = dropoff["evidence"] if dropoff["operation"] == "UNCLEAR" else None
    assert decoded.dropoff == semantics.AddressUpdate(expected, None, None, None, evidence)


@pytest.mark.parametrize("pickup", [
    _address("SET", query="Ga Hà Nội", evidence="Đến Nhà Hát Lớn"),
    _address("SET", query="Ga Hà Nội", evidence="đón ở nhà tôi"),
    _address("SET", query="à", evidence="Ga Hà Nội"),
    _address("SET", query="x" * 501, evidence="x" * 501),
    _address("SET", query=" Ga Hà Nội", evidence="Ga Hà Nội"),
    _address("SET", query="Ga Hà Nội", number=2, evidence="Ga Hà Nội"),
    _address("KEEP", evidence="Ga Hà Nội"),
    _address("UNCLEAR", name="Ga Hà Nội", evidence="Ga Hà Nội"),
    _address("SELECT", number=True, evidence="số hai"),
    _address("SELECT", number=2.0, evidence="số hai"),
    _address("SELECT", number=0, evidence="số hai"),
    _address("SELECT", name="Ga Cát Linh", evidence="số hai"),
    _address("SELECT", number=2, evidence=None),
    _address("SELECT", number=2, query="Ga Hà Nội", evidence="số hai"),
    _address("SELECT", number=2, evidence="số hai", candidate_id="unknown"),
    _address([], evidence="số hai"),
    {"operation": "KEEP"},
    [],
])
def test_malformed_role_becomes_unclear_without_erasing_its_sibling(pickup):
    dropoff = _address("SET", query="Nhà Hát Lớn", evidence="Đến Nhà Hát Lớn")
    text = "Ga Hà Nội, số hai. Đến Nhà Hát Lớn. " + "x" * 501
    assert semantics.decode_route_updates({"route_updates": {"pickup": pickup, "dropoff": dropoff}}, text) == (
        semantics.RouteUpdates(semantics.AddressUpdate("UNCLEAR", None, None, None, None),
                               semantics.AddressUpdate(**dropoff))
    )


@pytest.mark.parametrize("raw", [
    None,
    {},
    {"route_updates": None},
    {"route_updates": {"pickup": _address()}},
    {"route_updates": {"pickup": _address(), "dropoff": _address(), "waypoint": _address()}},
])
def test_missing_or_invalid_route_container_has_no_meaning(raw):
    assert semantics.decode_route_updates(raw, "Ga Hà Nội") is None


@pytest.mark.parametrize(("text", "slot", "query", "evidence", "expected"), [
    ("Đến Hồ Gươm, đón ở Ga Hà Nội.", "pickup", "Hồ Gươm", "Đến Hồ Gươm", "UNCLEAR"),
    ("Đến Hồ Gươm, đón ở Ga Hà Nội.", "dropoff", "Ga Hà Nội", "Ga Hà Nội", "UNCLEAR"),
    ("Không đổi điểm đón sang Hồ Gươm.", "pickup", "Hồ Gươm", "đổi điểm đón sang Hồ Gươm", "UNCLEAR"),
    ("Đón tôi ở Ga Long Biên, à nhầm, ở Ga Hà Nội nhé.", "pickup", "Ga Long Biên", "Đón tôi ở Ga Long Biên",
     "UNCLEAR"),
    ("Đón tôi ở Ga Long Biên, à nhầm, ở Ga Hà Nội nhé.", "pickup", "Ga Hà Nội",
     "Đón tôi ở Ga Long Biên, à nhầm, ở Ga Hà Nội", "SET"),
    ("Từ Ga Hà Nội ghé Hồ Gươm rồi tới Nội Bài.", "dropoff", "Hồ Gươm", "ghé Hồ Gươm", "UNCLEAR"),
    ("Đến Nội Bài, giá khoảng bao nhiêu?", "dropoff", "Nội Bài, giá khoảng",
     "Đến Nội Bài, giá khoảng", "UNCLEAR"),
    ("Đón ở Ga Hà Nội, đến Nội Bài hay Hồ Gươm.", "dropoff", "Nội Bài", "đến Nội Bài", "UNCLEAR"),
    ("Đón ở Ga Hà Nội hoặc Ga Long Biên, đến Hồ Gươm.", "dropoff", "Hồ Gươm", "đến Hồ Gươm", "SET"),
    ("Đón ở Ga Hà Nội, đừng đến Hồ Gươm.", "dropoff", "Hồ Gươm", "đến Hồ Gươm", "UNCLEAR"),
    ("Đón ở Ga Hà Nội không đến Hồ Gươm.", "dropoff", "Hồ Gươm", "đến Hồ Gươm", "UNCLEAR"),
    ("Đến Hồ Gươm bằng ô tô.", "dropoff", "Hồ Gươm bằng ô tô", "Đến Hồ Gươm bằng ô tô", "UNCLEAR"),
    ("Đến Hồ Gươm hết bao nhiêu?", "dropoff", "Hồ Gươm hết bao nhiêu", "Đến Hồ Gươm hết bao nhiêu", "UNCLEAR"),
    ("Đón ở Ga Hà Nội qua Nhà Hát Lớn đến Hồ Gươm.", "dropoff", "Hồ Gươm", "đến Hồ Gươm", "UNCLEAR"),
    ("Đón ở số 21 Lạc Long Quân.", "pickup", "số 2", "Đón ở số 21 Lạc Long Quân", "UNCLEAR"),
    ("Đến Nội Bài chứ không phải Hồ Gươm.", "dropoff", "Nội Bài", "Đến Nội Bài", "SET"),
    ("Đến Nội Bài chứ không phải Hồ Gươm.", "dropoff", "Hồ Gươm", "Hồ Gươm", "UNCLEAR"),
    ("Ga Hà Nội tới Nội Bài.", "dropoff", "Ga Hà Nội", "Ga Hà Nội", "UNCLEAR"),
    ("Ga Hà Nội tới Nội Bài.", "pickup", "Ga Hà Nội", "Ga Hà Nội", "SET"),
    ("Ga Hà Nội nhé.", "pickup", "Ga Hà Nội", "Ga Hà Nội", "SET"),
])
def test_route_set_requires_matching_role_polarity_and_clean_query(text, slot, query, evidence, expected):
    roles = {role: _address() for role in ("pickup", "dropoff")}
    roles[slot] = _address("SET", query=query, evidence=evidence)
    result = semantics.decode_route_updates({"route_updates": roles}, text)
    assert getattr(result, slot).operation == expected


@pytest.mark.parametrize(("number", "menu_number", "name", "evidence", "text", "structured", "valid"), [
    (2, 2, None, "Số hai.", "Số hai.", True, True),
    (2, None, None, "Số hai.", "Số hai.", True, True),
    (None, 2, "Nguyễn Trãi", "Nguyễn Trãi", "Cái ở đường Nguyễn Trãi ấy.", True, True),
    (2, 2, None, "Số hai.", "Số hai.", False, False),
    (2, 3, None, "Số hai.", "Số hai.", True, False),
    (None, 2, None, "Số hai.", "Số hai.", True, False),
    (2, True, None, "Số hai.", "Số hai.", True, False),
    (2, 2.0, None, "Số hai.", "Số hai.", True, False),
    (2, "2", None, "Số hai.", "Số hai.", True, False),
    (0, 0, None, "Số hai.", "Số hai.", True, False),
    (-2, -2, None, "Số hai.", "Số hai.", True, False),
    (2.0, 2, None, "Số hai.", "Số hai.", True, False),
    (2, 2, None, None, "Số hai.", True, False),
    (2, 2, None, "số ba", "Số hai.", True, False),
])
def test_ordinal_and_named_menu_selection_contract(number, menu_number, name, evidence, text, structured, valid):
    fields = {"resolution": None} if structured else {}
    dropoff = _address("SELECT", number=number, menu_number=menu_number, name=name, evidence=evidence, **fields)
    result = semantics.decode_route_updates(
        {"route_updates": {"pickup": _address(**fields), "dropoff": dropoff}},
        text, judged=True, structured=structured,
    )
    assert result.pickup.operation == "KEEP"
    expected = (semantics.AddressUpdate(**dropoff) if valid
                else semantics.AddressUpdate("UNCLEAR", None, None, None, None))
    assert result.dropoff == expected


@pytest.mark.parametrize(("structured", "resolution", "query", "evidence", "expected"), [
    (True, "REPLACE", "Shared venue", "Is there Shared venue?", "SEARCH"),
    (True, "REFINE", "District 5", "Is there one in District 5?", "SEARCH"),
    (True, "REFINE", "Shared venue, District 5", "Is there one in District 5?", "UNCLEAR"),
    (True, "REPLACE", "Shared venue, District 5", "Is there one in District 5?", "UNCLEAR"),
    (True, "REFINE", "Shared venue, District 6", "Is there one in District 5?", "UNCLEAR"),
    (False, None, "Shared venue", "Is there Shared venue?", "UNCLEAR"),
])
def test_structured_search_grounds_new_requests_and_refinement_details(structured, resolution, query, evidence, expected):
    fields = {"resolution": resolution} if structured else {}
    keep = _address(**({"resolution": None} if structured else {}))
    raw = {"route_updates": {"pickup": keep, "dropoff": _address("SEARCH", query=query, evidence=evidence, **fields)}}
    assert semantics.decode_route_updates(raw, evidence, judged=True, structured=structured).dropoff.operation == expected
