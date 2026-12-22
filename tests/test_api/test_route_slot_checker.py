import pytest

from src.agents.route_slot_checker import check_route_slots, explicit_address_restatement


@pytest.mark.parametrize("intent", ["BOOK", "FARE"])
def test_explicit_route_repairs_swapped_slots_with_original_address_text(intent):
    text = "Tôi muốn đi từ Số 31 Từ Hoa, Tây Hồ đến 1 Tràng Tiền, Hoàn Kiếm, Hà Nội."
    check = check_route_slots(text, {"intent": intent, "pickup": "1 Tràng Tiền", "dropoff": "Số 31 Từ Hoa"})
    assert check.outcome == "repair"
    assert (check.pickup, check.dropoff) == ("Số 31 Từ Hoa, Tây Hồ", "1 Tràng Tiền, Hoàn Kiếm, Hà Nội")
    assert check.evidence in text and check.pickup in text and check.dropoff in text


@pytest.mark.parametrize(("text", "pickup", "dropoff"), [
    ("Đón ở Nhà Hát Lớn Hà Nội, trả ở Hồ Hoàn Kiếm nhé!", "Nhà Hát Lớn Hà Nội", "Hồ Hoàn Kiếm"),
    ("Đón tôi tại sân bay Nội Bài rồi trả tôi tại 1 Tràng Tiền", "sân bay Nội Bài", "1 Tràng Tiền"),
    ("Điểm đón là Hồ Gươm, điểm đến là Ga Hà Nội.", "Hồ Gươm", "Ga Hà Nội"),
    ("Đón ở Nhà Hát Lớn Hà Nội đến Hồ Hoàn Kiếm.", "Nhà Hát Lớn Hà Nội", "Hồ Hoàn Kiếm"),
    ("Hỏi giá từ Hồ Gươm tới Ga Hà Nội bao nhiêu tiền?", "Hồ Gươm", "Ga Hà Nội"),
    ("Từ Quán Điểm Đến, Hàng Trống đi tới Ga Hà Nội.", "Quán Điểm Đến, Hàng Trống", "Ga Hà Nội"),
])
def test_grounded_route_can_supply_missing_slots(text, pickup, dropoff):
    check = check_route_slots(text, {"intent": "BOOK"})
    assert check.outcome == "repair"
    assert (check.pickup, check.dropoff) == (pickup, dropoff)
    assert check.evidence in text and pickup in check.evidence and dropoff in check.evidence
    accept = check_route_slots(text, {"intent": "CONTINUE", "pickup": pickup, "dropoff": dropoff})
    assert accept.outcome == "accept"


@pytest.mark.parametrize("text", [
    "Đi đến Hồ Hoàn Kiếm rồi đến Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm đến Nhà Hát Lớn Hà Nội rồi tới Ga Hà Nội.",
    "Từ Hồ Hoàn Kiếm ghé qua Ga Hà Nội, đến Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm qua Ga Hà Nội đến Nhà Hát Lớn Hà Nội.",
    "Đón ở Hồ Hoàn Kiếm, qua Ga Hà Nội rồi đến Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm ghé Ga Hà Nội đến Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm đến Nhà Hát Lớn Hà Nội, qua Ga Hà Nội.",
    "Không đón ở Hồ Hoàn Kiếm, đón ở Ga Hà Nội tới Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm đến Nhà Hát Lớn Hà Nội, à nhầm, đến Ga Hà Nội.",
    "Đổi sang Hồ Hoàn Kiếm, không phải Nhà Hát Lớn Hà Nội.",
    "Từ Hồ Hoàn Kiếm đi đâu nhỉ?",
])
def test_ambiguous_route_does_not_silently_drop_an_instruction(text):
    check = check_route_slots(text, {"intent": "BOOK", "pickup": "Hồ Hoàn Kiếm", "dropoff": "Nhà Hát Lớn Hà Nội"})
    assert check.outcome == "clarify"
    assert check.evidence in text and check.question
    assert check.pickup is None and check.dropoff is None


@pytest.mark.parametrize(("text", "raw", "pickup", "dropoff"), [
    (
        "Tôi muốn đặt xe đi tới Nhà Hát Lớn Hà Nội đến Ga Hà Nội.",
        {"intent": "BOOK", "action": "CONTINUE", "pickup": None, "dropoff": "Nhà Hát Lớn Hà Nội đến Ga Hà Nội"},
        "Nhà Hát Lớn Hà Nội", "Ga Hà Nội",
    ),
    (
        "Hỏi giá đi tới Quán Điểm Đến, Hàng Trống đến 1 Tràng Tiền, Hoàn Kiếm.",
        {"intent": "FARE", "pickup": "Quán Điểm Đến, Hàng Trống", "dropoff": "1 Tràng Tiền, Hoàn Kiếm"},
        "Quán Điểm Đến, Hàng Trống", "1 Tràng Tiền, Hoàn Kiếm",
    ),
])
def test_two_grounded_destinations_offer_a_pair_for_lookup_confirmation(text, raw, pickup, dropoff):
    check = check_route_slots(text, {**raw, "evidence": text})
    assert check.outcome == "clarify" and check.reason == "ambiguous_route_proposal"
    assert (check.pickup, check.dropoff) == (pickup, dropoff)
    assert check.question and pickup in check.question and dropoff in check.question
    assert check.evidence in text


@pytest.mark.parametrize("text", [
    "Đi tới Ga Hà Nội rồi đến Hồ Gươm.",
    "Đi tới Ga Hà Nội qua Nhà Hát Lớn đến Hồ Gươm.",
    "Đi tới Ga Hà Nội đến Hồ Gươm qua Nhà Hát Lớn.",
    "Đi tới Ga Hà Nội hoặc Nhà Hát Lớn đến Hồ Gươm.",
    "Đi tới Ga Hà Nội hay đến Hồ Gươm.",
    "Đi tới Ga Hà Nội hay, đến Hồ Gươm.",
    "Đi tới Ga Hà Nội và đến Hồ Gươm.",
    "Đi tới Ga Hà Nội đến Hồ Gươm và Nhà Hát Lớn.",
    "Đi tới Ga Hà Nội đến Hồ Gươm rồi đến Nhà Hát Lớn.",
    "Không đi tới Ga Hà Nội đến Hồ Gươm.",
    "Đi tới Ga Hà Nội đến.",
    "Đi tới Ga Hà Nội đến Ga Hà Nội.",
    "Đi tới A đến Hồ Gươm.",
])
def test_do_not_offer_a_pair_for_more_than_two_places_or_an_unclear_boundary(text):
    check = check_route_slots(text, {"intent": "BOOK", "dropoff": text.removeprefix("Đi tới ").rstrip(".")})
    assert check.outcome == "clarify"
    assert check.pickup is None and check.dropoff is None


def test_two_directions_with_conflicting_model_spans_do_not_offer_a_pair():
    check = check_route_slots("Đi tới Ga Hà Nội đến Hồ Gươm.", {"intent": "BOOK", "dropoff": "Hà Nội"})
    assert check.outcome == "clarify"
    assert check.pickup is None and check.dropoff is None


def test_explicit_single_role_cannot_be_mapped_to_the_opposite_slot():
    text = "Điểm đến là Nhà Hát Lớn Hà Nội."
    check = check_route_slots(text, {"intent": "CONTINUE", "pickup": "Nhà Hát Lớn Hà Nội"})
    assert (check.outcome, check.pickup, check.dropoff) == ("repair", None, "Nhà Hát Lớn Hà Nội")


@pytest.mark.parametrize(("text", "pickup", "dropoff"), [
    ("Ừ nhưng đổi điểm đón sang Tràng Tiền.", "Tràng Tiền", None),
    ("Đổi điểm đến sang Ga Hà Nội.", None, "Ga Hà Nội"),
])
def test_explicit_single_slot_revision_preserves_the_role(text, pickup, dropoff):
    check = check_route_slots(text, {"intent": "CONTINUE"})
    assert (check.outcome, check.pickup, check.dropoff) == ("repair", pickup, dropoff)


def test_implicit_revision_asks_which_slot_to_change():
    check = check_route_slots("Ừ nhưng đổi qua Tràng Tiền.", {"pickup": "Tràng Tiền"})
    assert check.outcome == "clarify" and check.question and "điểm đón hay điểm đến" in check.question
    assert check.pickup is None and check.dropoff is None


def test_explicit_address_change_wins_over_an_earlier_choice_number():
    text = "Số hai, nhưng đổi điểm đón sang Ga Cát Linh."
    check = check_route_slots(text, {"candidate_number": 2, "pickup": "Ga Cát Linh"})
    assert check.outcome == "repair" and check.pickup == "Ga Cát Linh"


def test_waypoint_clarification_mentions_the_stop_and_offers_an_operator():
    check = check_route_slots("Từ Hồ Gươm qua Ga Hà Nội đến Nhà Hát Lớn.", {"intent": "FARE"})
    assert check.outcome == "clarify" and check.reason == "waypoint"
    assert check.question and "điểm trung gian" in check.question and "tổng đài viên" in check.question


def test_only_tentative_explicit_roles_produce_a_confirmable_proposal():
    text = "Hình như từ Ga Hà Nội đến Hồ Gươm."
    check = check_route_slots(text, {"intent": "BOOK", "pickup": "Ga Hà Nội", "dropoff": "Hồ Gươm"})
    assert check.outcome == "clarify" and check.reason == "tentative_route"
    assert (check.pickup, check.dropoff) == ("Ga Hà Nội", "Hồ Gươm")
    assert check.question and check.evidence in text


def test_explicit_roles_split_a_single_grouped_nlu_slot():
    text = "Đón ở Nhà Hát Lớn Hà Nội trả ở Ga Hà Nội"
    check = check_route_slots(text, {"intent": "BOOK", "pickup": "Nhà Hát Lớn Hà Nội trả ở Ga Hà Nội"})
    assert (check.outcome, check.pickup, check.dropoff) == ("repair", "Nhà Hát Lớn Hà Nội", "Ga Hà Nội")


@pytest.mark.parametrize(("text", "decision"), [
    ("Điểm Đến Travel", {"dropoff": "Điểm Đến Travel"}),
    ("Đi tới Nhà hàng Đến Hẹn Lại Lên.", {"dropoff": "Nhà hàng Đến Hẹn Lại Lên"}),
    ("Hồ Gươm đến Ga Hà Nội", {"pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"}),
    ("Hỏi giá Hồ Gươm đến Ga Hà Nội", {"intent": "FARE", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"}),
    ("Điểm dừng xe buýt 32", {"pickup": "Điểm dừng xe buýt 32"}),
    ("Từ quán “Qua Phố” đến Ga Hà Nội", {"pickup": "quán “Qua Phố”", "dropoff": "Ga Hà Nội"}),
    ("Nhà Hát Lớn Hà Nội", {"pickup": "Nhà Hát Lớn Hà Nội"}),
    ("ừ, đúng rồi", {"action": "CONFIRM"}),
    ("không đồng ý", {"action": "REJECT"}),
    ("chọn số hai", {"candidate_number": 2}),
    ("Đổi qua xe máy", {"vehicle": "MOTORBIKE"}),
    ("Xem chuyến từ Hồ Gươm đến Ga Hà Nội", {"intent": "LOOKUP"}),
])
def test_clean_existing_turns_and_place_names_remain_accepted(text, decision):
    assert check_route_slots(text, decision).outcome == "accept"


def test_explicit_address_restatement_rejects_either_or_destination():
    assert explicit_address_restatement("Điểm đến là VinUni hay Chợ Đồng Xuân") == {}
