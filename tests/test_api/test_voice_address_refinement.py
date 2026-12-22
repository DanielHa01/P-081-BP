"""Address clarification transitions with scripted Interpret and provider responses."""

from copy import deepcopy

import pytest

from src.agents.voice_booking_graph import VoiceBookingGraph
from tests.test_api import test_voice_booking_graph as replay

ANCHOR = "Bến Phú An"
KEEP = {**replay.address_update(), "resolution": None}


@pytest.fixture
def journey():
    case = replay.VoiceBookingGraphTests()
    case.setUp()
    case.backend.voice_mode = "LIVE"
    pickup = replay.place_record("Ga Hà Nội")
    case.backend.candidates["pickup"] = {"candidates": [pickup]}
    case.backend.selected_draft["pickup"] = pickup["address"]
    original_pickup = deepcopy(case.backend.candidates["pickup"])
    case.expected_pickup = original_pickup
    case.expected_selected_pickup = pickup["address"]
    contexts, queries, results = [], [], {}

    def interpret(text, context):
        contexts.append(deepcopy(context))
        return case.interpret(text, context)

    def lookup(_text, role, query):
        queries.append((role, query))
        return results.get(query, []), None

    case.graph = VoiceBookingGraph(interpret, case.backend, bind_tools=lambda _: case.backend.tool,
                                   address_lookup=lookup, structured_dialogue=True)
    yield case, contexts, queries, results

    assert case.backend.candidates["pickup"] == case.expected_pickup
    assert case.backend.selected_draft["pickup"] == case.expected_selected_pickup
    assert not case.backend.route_confirmed and not case.backend.bookings


def send(case, text, *, operation="KEEP", query=None, resolution=None, action="CONTINUE", role="dropoff"):
    edit = {**replay.address_update(operation, query=query, evidence=text if operation != "KEEP" else None),
            "resolution": resolution}
    return case.send(text, intent="CONTINUE", action=action, dialogue_control="CONTINUE",
                     route_updates={"pickup": KEEP, "dropoff": KEEP, role: edit})


def start_detail(case, *, interrupt):
    _, question = send(case, f"Cho tôi đến {ANCHOR}", operation="SET", query=ANCHOR, resolution="REPLACE")
    assert question.clarification == "dropoff"
    assert question.presentation is None  # A plain clarification has no finite-playback receipt.
    if interrupt:
        case.graph.discard_playback(case.call, preserve_context=True)


def assert_detail(context, *, last_detail=None):
    assert context["waiting_for"] == "ADDRESS_DETAIL"
    assert context["clarification"] == "dropoff"
    assert context["address_detail"] == {"role": "dropoff", "query": ANCHOR, "last_detail": last_detail}


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
@pytest.mark.parametrize("detail", ["phố Hàng Bài", "số 12", "quận Hoàn Kiếm", "thành phố Hà Nội"])
def test_address_detail_refines_with_only_the_latest_qualifier(journey, interrupt, detail):
    case, contexts, queries, results = journey
    resolved = replay.place_record(f"{ANCHOR} {detail}")["address"]
    results[f"{ANCHOR} {detail}"] = [resolved]
    start_detail(case, interrupt=interrupt)
    turn, proposal = send(case, f"Ở {detail}", operation="SET", query=detail, resolution="REFINE")
    assert_detail(contexts[-1])
    assert queries == [("dropoff", ANCHOR), ("dropoff", f"{ANCHOR} {detail}")]
    assert proposal.presentation.binding["purpose"] == "ADDRESS_RECOVERY"
    assert case.backend.revision == 0 and case.backend.candidates["dropoff"] is None
    case.play(turn, proposal)
    send(case, "Chọn điểm này", action="ACCEPT_ADDRESS_PROPOSAL")
    assert case.backend.candidates["dropoff"]["candidates"][0]["address"] == resolved
    assert case.backend.revision == 1


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_address_detail_sets_explicitly_named_replacement(journey, interrupt):
    case, contexts, queries, results = journey
    replacement = "Bưu điện Hà Nội"
    resolved = replay.place_record(replacement)["address"]
    results[replacement] = [resolved]
    start_detail(case, interrupt=interrupt)
    send(case, f"Đổi điểm đến sang {replacement}", operation="SET", query=replacement, resolution="REPLACE")
    assert_detail(contexts[-1])
    assert queries == [("dropoff", ANCHOR), ("dropoff", replacement)]
    assert case.backend.candidates["dropoff"]["candidates"][0]["address"] == resolved


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_unclear_address_detail_keeps_anchor_for_the_next_turn(journey, interrupt):
    case, contexts, queries, _ = journey
    start_detail(case, interrupt=interrupt)
    send(case, "Tôi chưa rõ", operation="UNCLEAR", action="UNCLEAR")
    assert_detail(contexts[-1])
    assert queries == [("dropoff", ANCHOR)] and case.backend.revision == 0
    if interrupt:
        case.graph.discard_playback(case.call, preserve_context=True)
    send(case, "Ở phố Hàng Bài", operation="SET", query="phố Hàng Bài", resolution="REFINE")
    assert_detail(contexts[-1])
    assert queries[-1] == ("dropoff", f"{ANCHOR} phố Hàng Bài")
    assert case.graph._calls[case.call].address_proposal.last_detail == "phố Hàng Bài"
    assert case.backend.revision == 0


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_address_detail_searches_for_an_alternative_without_replacing_draft(journey, interrupt):
    case, contexts, queries, results = journey
    alternative = "Bưu điện Hà Nội"
    results[alternative] = [replay.place_record(alternative)["address"]]
    start_detail(case, interrupt=interrupt)
    _, reply = send(case, f"Có thể tìm {alternative} để tôi xem qua không?",
                    operation="SEARCH", query=alternative, resolution="REPLACE")
    assert_detail(contexts[-1])
    assert case.backend.candidates["dropoff"] is None and case.backend.revision == 0
    assert queries == [("dropoff", ANCHOR), ("dropoff", alternative)]
    assert reply.presentation.binding["purpose"] == "ADDRESS_RECOVERY"


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
@pytest.mark.xfail(strict=True, reason="REFINE uses the original query and latest qualifier but drops the previous qualifier")
def test_address_detail_retains_street_when_house_number_is_added(journey, interrupt):
    case, contexts, queries, _ = journey
    street = "phố Hàng Bài"
    number = "số 12"
    start_detail(case, interrupt=interrupt)
    send(case, f"Ở {street}", operation="SET", query=street, resolution="REFINE")
    if interrupt:
        case.graph.discard_playback(case.call, preserve_context=True)
    send(case, f"Ở {number}", operation="SET", query=number, resolution="REFINE")
    assert_detail(contexts[-1], last_detail=street)
    assert case.backend.candidates["dropoff"] is None and case.backend.revision == 0
    assert queries[:2] == [("dropoff", ANCHOR), ("dropoff", f"{ANCHOR} {street}")]
    assert street in queries[-1][1] and number in queries[-1][1]


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_explicitly_rejected_menu_can_search_alternative_as_read_only(journey, interrupt):
    case, contexts, queries, results = journey
    alternative = "Bưu điện Hà Nội"
    results[ANCHOR] = [replay.place_record(label)["address"] for label in (f"{ANCHOR} A", f"{ANCHOR} B")]
    results[alternative] = [replay.place_record(alternative)["address"]]
    turn, menu = send(case, f"Cho tôi đến {ANCHOR}", operation="SET", query=ANCHOR, resolution="REPLACE")
    case.play(turn, menu)
    _, question = case.send("Không địa điểm nào trong danh sách phù hợp.", intent="CONTINUE", action="CONTINUE",
                            dialogue_control="REJECT_PROPOSAL", route_updates={"pickup": KEEP, "dropoff": KEEP})
    assert question.presentation is None
    if interrupt:
        case.graph.discard_playback(case.call, preserve_context=True)
    before = deepcopy(case.backend.candidates["dropoff"])
    revision = case.backend.revision
    _, proposal = send(case, f"Có thể tìm {alternative} để tôi xem qua không?",
                       operation="SEARCH", query=alternative, resolution="REPLACE")
    assert contexts[-1]["waiting_for"] == "ADDRESS_DETAIL"
    assert contexts[-1]["address_detail"] == {"role": "dropoff", "query": ANCHOR,
                                              "last_detail": None, "menu_recovery": True}
    assert queries == [("dropoff", ANCHOR), ("dropoff", alternative)]
    assert proposal.presentation.binding["purpose"] == "ADDRESS_RECOVERY"
    assert case.backend.candidates["dropoff"] == before and case.backend.revision == revision

def test_search_without_any_menu_needs_no_clarification_anchor(journey):
    case, _, queries, results = journey
    alternative = "Bưu điện Hà Nội"
    results[alternative] = [replay.place_record(alternative)["address"]]
    turn, proposal = send(case, f"Có thể tìm điểm đến {alternative} để tôi xem qua không?",
                          operation="SEARCH", query=alternative, resolution="REPLACE")

    assert queries == [("dropoff", alternative)]
    assert proposal.presentation.binding["purpose"] == "ADDRESS_RECOVERY"
    assert case.backend.candidates["dropoff"] is None and case.backend.revision == 0
    turn, replayed = send(case, "Chọn điểm này", action="ACCEPT_ADDRESS_PROPOSAL")
    assert case.backend.candidates["dropoff"] is None and case.backend.revision == 0
    case.play(turn, replayed)
    send(case, "Chọn điểm này", action="ACCEPT_ADDRESS_PROPOSAL")
    assert case.backend.candidates["dropoff"]["candidates"][0]["address"] == results[alternative][0]


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_repeated_misses_allow_explicit_pickup_and_dropoff_replacements(journey, interrupt):
    case, contexts, queries, results = journey
    start_detail(case, interrupt=interrupt)
    for detail in ("Quận Hoàn Kiếm", "phố Hàng Bài"):
        _, missing = send(case, f"Ở {detail}", operation="SET", query=detail, resolution="REFINE")
        assert missing.clarification == "dropoff"
        _, unclear = send(case, "Tôi chưa rõ", operation="UNCLEAR", action="UNCLEAR")
        assert unclear.clarification == "dropoff"
        assert case.backend.revision == 0

    pickup = "Ga Long Biên"
    dropoff = "Bưu điện Hà Nội"
    results[pickup] = [replay.place_record(pickup)["address"]]
    results[dropoff] = [replay.place_record(dropoff)["address"]]
    send(case, f"Đổi điểm đón sang {pickup}", operation="SET", query=pickup, resolution="REPLACE", role="pickup")
    assert_detail(contexts[-1], last_detail="phố Hàng Bài")
    assert case.backend.candidates["dropoff"] is None
    case.expected_pickup = deepcopy(case.backend.candidates["pickup"])
    assert case.expected_pickup["candidates"][0]["address"] == results[pickup][0]
    case.expected_selected_pickup = case.backend.selected_draft["pickup"]

    send(case, f"Đổi điểm đến sang {dropoff}", operation="SET", query=dropoff, resolution="REPLACE")
    assert queries == [("dropoff", ANCHOR), ("dropoff", f"{ANCHOR} Quận Hoàn Kiếm"),
                       ("dropoff", f"{ANCHOR} phố Hàng Bài"), ("pickup", pickup), ("dropoff", dropoff)]
    assert case.backend.candidates["dropoff"]["candidates"][0]["address"] == results[dropoff][0]


@pytest.mark.parametrize("interrupt", [False, True], ids=["completed", "native-discard"])
def test_search_miss_returns_to_clarification_and_accepts_a_complete_destination(journey, interrupt):
    case, contexts, queries, results = journey
    start_detail(case, interrupt=interrupt)

    alternative = "Bến Hoa Tím"
    _, missing = send(case, f"Có thể tìm {alternative} để tôi xem qua không?",
                      operation="SEARCH", query=alternative, resolution="REPLACE")
    assert_detail(contexts[-1])
    assert missing.clarification == "dropoff"
    assert missing.presentation is None
    assert case.backend.candidates["dropoff"] is None and case.backend.revision == 0
    if interrupt:
        case.graph.discard_playback(case.call, preserve_context=True)
    send(case, "Tôi chưa rõ", operation="UNCLEAR", action="UNCLEAR")
    assert contexts[-1]["address_detail"]["query"] == alternative
    assert case.graph._calls[case.call].address_proposal.query == alternative
    assert case.backend.revision == 0

    destination = "Ga Hà Đông"
    results[destination] = [replay.place_record(destination)["address"]]
    send(case, f"Đổi điểm đến sang {destination}", operation="SET", query=destination, resolution="REPLACE")
    assert queries == [("dropoff", ANCHOR), ("dropoff", alternative), ("dropoff", destination)]
    assert case.backend.candidates["dropoff"]["candidates"][0]["address"] == results[destination][0]
