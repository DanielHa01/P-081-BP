"""Booking gates with independently controlled interpretation and verification."""

from contextlib import contextmanager, nullcontext
from copy import deepcopy
from unicodedata import normalize
from unittest.mock import Mock, patch
from uuid import uuid4

import psycopg
import pytest

from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph, VoiceScope
from src.gsm.auth import GsmError
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from tests.test_api import test_voice_booking_graph as replay


def screen_offer(verifier, *, played=True, structured_dialogue=False):
    case = replay.VoiceBookingGraphTests()
    case.setUp()
    case.graph = VoiceBookingGraph(
        case.interpret, case.backend, bind_tools=lambda _: case.backend.tool, verify_booking_consent=verifier,
        structured_dialogue=structured_dialogue,
    )
    scope, summary = case.screen_booking()
    if played:
        assert case.graph.screen_booking_playback_finished(scope, uuid4(), summary.presentation)
    return case, summary


@pytest.mark.parametrize(("played", "verdict", "booked"), [
    (False, "AUTHORIZE", False), (True, "DENY", False), (True, "AUTHORIZE", True),
])
def test_structured_dialogue_preserves_booking_receipt_and_verifier(played, verdict, booked):
    verifier = Mock(return_value=verdict)
    case, _ = screen_offer(verifier, played=played, structured_dialogue=True)
    wording = "Tôi đồng ý đặt chuyến vừa nghe"
    keep = {**replay.address_update(), "resolution": None}
    case.send(wording, **{**replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording),
                         "dialogue_control": "CONTINUE", "route_updates": {"pickup": keep, "dropoff": keep}})
    assert bool(case.backend.bookings) is booked
    assert verifier.call_count == int(played)


def test_cancelled_playback_keeps_booking_question_without_carrying_consent_proof():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier, played=True, structured_dialogue=True)
    case.graph.discard_playback(case.call, preserve_context=True)
    wording = "Tôi đồng ý đặt chuyến vừa nghe"
    keep = {**replay.address_update(), "resolution": None}
    with patch.object(case.graph, "_interpret", wraps=case.graph._interpret) as interpreted:
        case.send(wording, **{**replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording),
                             "dialogue_control": "CONTINUE", "route_updates": {"pickup": keep, "dropoff": keep}})
    assert interpreted.call_args.args[1]["waiting_for"] == "BOOKING"
    assert not case.backend.bookings
    verifier.assert_not_called()


@pytest.mark.parametrize(("wording", "receipt", "declined"), [
    # Synthetic browser captures efa0fe03 and faabc155, with their REJECT classification.
    ("không tôi không đồng ý đặt chuyến xe này", "played", True),
    ("không không thôi đừng đặt chuyến này", "played", True),
    ("Không, không, thôi, đừng đặt chuyến này.", "played", True),
    ("Không, tôi không đồng ý đặt chuyến xe này.", "played", True),
    ("Không không thôi đừng đặt chuyến này nếu giá tăng", "played", False),
    ("Nếu giá tăng thì không tôi không đồng ý đặt chuyến xe này", "played", False),
    ("Không tôi không đồng ý đặt chuyến xe này nhưng cứ đặt nếu giảm giá", "played", False),
    ("Không không thôi đừng đặt chuyến này?", "played", False),
    ("không tôi không đồng ý đặt chuyến xe này", "unheard", False),
    ("không không thôi đừng đặt chuyến này", "unheard", False),
    ("không không thôi đừng đặt chuyến này", "revision", False),
    ("không không thôi đừng đặt chuyến này", "epoch", False),
    ("không không thôi đừng đặt chuyến này", "confirmation_id", False),
    ("không không thôi đừng đặt chuyến này", "summary_hash", False),
])
def test_explicit_offer_rejection_requires_matching_receipt_and_never_books(wording, receipt, declined):
    verifier = Mock(return_value="AUTHORIZE")
    case, summary = screen_offer(verifier, played=receipt != "unheard", structured_dialogue=True)
    if receipt == "revision":
        case.backend.revision += 1
    elif receipt == "epoch":
        case.backend.epoch += 1
    elif receipt == "confirmation_id":
        case.backend.confirmation_id = str(uuid4())
    elif receipt == "summary_hash":
        summary.presentation.binding["summary_hash"] = "stale"
    keep = {**replay.address_update(), "resolution": None}
    meaning = {
        **replay.booking_meaning("REJECT", "BOOKING_OFFER", wording),
        "intent": "CONTINUE",
        "action": "REJECT",
        "dialogue_control": "CONTINUE",
        "route_updates": {"pickup": keep, "dropoff": keep},
    }

    with (
        patch.object(case.backend, "decline_booking", wraps=case.backend.decline_booking) as decline,
        patch.object(case.backend, "confirm", wraps=case.backend.confirm) as confirm,
    ):
        turn, reply = case.send(wording, **meaning)

    if declined:
        decline.assert_called_once_with(turn, summary.presentation.revision,
                                        summary.presentation.binding["confirmation_request_id"],
                                        summary.presentation.binding["summary_hash"])
        assert reply.presentation is None
    else:
        decline.assert_not_called()
    assert case.backend.confirmation_active is not declined
    assert not case.backend.bookings
    confirm.assert_not_called()
    verifier.assert_not_called()


@pytest.mark.parametrize("outcome", ["miss", "provider_error", "booking_won", "offer_replaced", "ambiguous"])
def test_explicit_route_edit_withdraws_only_the_bound_offer(outcome):
    verifier = Mock(return_value="AUTHORIZE")
    case, summary = screen_offer(verifier, structured_dialogue=True)
    backend = case.backend
    backend.voice_mode = "LIVE"
    for slot, label in (("pickup", "Bến Thành"), ("dropoff", "Bưu điện Thành phố")):
        candidate = replay.place_record(label)
        backend.candidates[slot] = {"candidates": [candidate]}
        backend.selected_draft[slot] = candidate["address"]
    scope = VoiceScope(case.customer, case.call, backend.epoch)
    old_id = summary.presentation.binding["confirmation_request_id"]
    before = deepcopy(backend.tool("read_call", {}))
    new_id = str(uuid4())
    original_decline = backend.decline_booking

    def lookup(*_):
        assert not backend.confirmation_active
        if outcome == "provider_error":
            raise GsmError(503, "PROVIDER_UNAVAILABLE", "Fixture")
        if outcome == "offer_replaced":
            backend.confirmation_id, backend.confirmation_active = new_id, True
            return [replay.place_record("Ga Hà Nội")["address"]], None
        return [], None

    def decline(turn, revision, confirmation_id, summary_hash):
        if outcome == "booking_won":
            backend.confirmation_active = False
            backend.bookings.append("EXISTING")
            return {"booking_id": "existing", "booking_code": "EXISTING", "status": "CONFIRMED"}
        return original_decline(turn, revision, confirmation_id, summary_hash)

    query = "Ga Hà Nội"
    wording = f"Đổi điểm đón sang {query}." if outcome != "ambiguous" else f"Đổi điểm đón sang {query} nếu giá rẻ hơn."
    edit = {**replay.address_update("SET", query=query, evidence=query), "resolution": "REPLACE"}
    keep = {**replay.address_update(), "resolution": None}
    with (
        patch.object(case.graph, "_address_lookup", side_effect=lookup) as provider,
        patch.object(backend, "decline_booking", side_effect=decline) as withdraw,
        patch.object(backend, "confirm", wraps=backend.confirm) as confirm,
    ):
        _, reply = case.send(wording, intent="CONTINUE", action="CONTINUE", dialogue_control="CONTINUE",
                             route_updates={"pickup": edit, "dropoff": keep}, **replay.booking_meaning())
    if outcome == "ambiguous":
        withdraw.assert_not_called()
        provider.assert_not_called()
        assert backend.confirmation_active
    else:
        assert withdraw.call_count == 1
        assert withdraw.call_args.args[1:] == (before["context_revision"], old_id, summary.presentation.binding["summary_hash"])
        if outcome == "booking_won":
            provider.assert_not_called()
            assert reply.completed_booking_id == "existing"
        else:
            provider.assert_called_once()
        case.graph.close(case.call, reconnect_customer_id=case.customer)
        assert case.graph.screen_booking_reply(scope, backend.revision, old_id) is None
        assert not case.graph.screen_booking_playback_finished(scope, uuid4(), summary.presentation)
        assert backend.confirmation_active is (outcome == "offer_replaced")
        if outcome == "offer_replaced":
            assert case.graph.screen_booking_reply(scope, backend.revision, new_id) is not None
        _, _ = case.send("Có, đặt đi.", action="CONFIRM", dialogue_control="CONTINUE",
                         route_updates={"pickup": keep, "dropoff": keep},
                         **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
    after = backend.tool("read_call", {})
    for key in ("route", "candidate_sets", "current_quote_id"):
        assert after["state_snapshot"][key] == before["state_snapshot"][key]
    assert after["context_revision"] == before["context_revision"]
    confirm.assert_not_called()
    verifier.assert_not_called()
    assert backend.bookings == (["EXISTING"] if outcome == "booking_won" else [])


@pytest.mark.parametrize("wording", [
    "Hai điểm đều đúng.", "Tôi đồng ý với giá đó.", "Xe máy đúng rồi bác ạ.",
    "Đừng đặt chuyến này.", "Chỉ đặt nếu giảm giá.",
])
def test_injected_wrong_affirm_label_does_not_override_verifier(wording):
    verifier = Mock(return_value="DENY")
    case, summary = screen_offer(verifier)
    with patch.object(case.backend, "confirm", wraps=case.backend.confirm) as confirm:
        _, retry = case.send(wording, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
    verifier.assert_called_once()
    text, context = verifier.call_args.args
    assert text == wording
    assert context["booking_for"] == "SELF"
    assert context["presented_question"] == summary.presentation.question
    assert context["presented_offer"] == case.backend.confirmation(None, case.backend.confirmation_id)["spoken_summary"]
    confirm.assert_not_called()
    assert retry.presentation.binding == summary.presentation.binding


@pytest.mark.parametrize("verdict", [None, "UNCERTAIN", True, "unavailable"])
def test_unusable_verifier_cannot_commit_and_preserves_readback(verdict):
    verifier = Mock(return_value=verdict)
    if verdict == "unavailable":
        verifier.side_effect = GsmError(503, "VOICE_BOOKING_VERIFICATION_UNAVAILABLE", "unavailable")
    case, summary = screen_offer(verifier)
    _, retry = case.send("Có", **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
    assert not case.backend.bookings
    assert retry.presentation.binding == summary.presentation.binding


def test_unresolved_offer_asks_then_offers_screen_and_finally_support():
    verifier = Mock(return_value="UNCERTAIN")
    case, summary = screen_offer(verifier)
    for index, wording in enumerate(("Dạ, tôi chưa rõ.", "Chắc để xem thêm.", "Vẫn chưa rõ.")):
        turn, reply = case.send(wording, **replay.booking_meaning("UNCLEAR", "BOOKING_OFFER", wording))
        assert not case.backend.bookings
        if index == 2:
            assert "gặp tổng đài viên" in reply.text
            assert reply.presentation is None
            assert not reply.handoff
            break
        assert reply.presentation.binding == summary.presentation.binding
        assert "màn hình" in reply.text if index == 1 else "màn hình" not in reply.text
        case.play(turn, reply)
    verifier.assert_not_called()
    _, support = case.send("Nối máy với tổng đài viên giúp tôi.", intent="HANDOFF")
    assert support.handoff
    assert not case.backend.bookings


def test_screen_guidance_keeps_natural_voice_confirmation_available():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier)
    for wording in ("Dạ, tôi chưa rõ.", "Tôi chưa quyết được."):
        turn, reply = case.send(wording, **replay.booking_meaning("UNCLEAR", "BOOKING_OFFER", wording))
        case.play(turn, reply)
    assert "màn hình" in reply.text
    wording = "Dạ, đặt chuyến đó giúp tôi."
    case.send(wording, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
    assert len(case.backend.bookings) == 1


def test_explicit_operator_request_takes_precedence_over_booking_edit():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier)
    wording = "Đổi sang ô tô rồi nối máy cho tôi gặp nhân viên."
    _, reply = case.send(wording, intent="HANDOFF", **replay.booking_meaning(
        operation="SET", category="CAR", vehicle_evidence="Đổi sang ô tô",
    ))
    assert reply.handoff
    assert not case.backend.bookings
    assert [args["reason_code"] for name, args in case.backend.commands if name == "request_operator"] == [
        "CUSTOMER_REQUEST",
    ]
    verifier.assert_not_called()


def test_unvalidated_handoff_during_booking_requires_clarification():
    verifier = Mock(return_value="AUTHORIZE")
    case, summary = screen_offer(verifier)
    wording = "Có, đặt chuyến đó giúp tôi."
    _, reply = case.send(wording, intent="HANDOFF", evidence="gặp nhân viên", **replay.booking_meaning(
        "AFFIRM", "BOOKING_OFFER", wording,
    ))
    assert not reply.handoff
    assert not case.backend.bookings
    assert reply.presentation.binding == summary.presentation.binding
    assert "request_operator" not in [name for name, _ in case.backend.commands]
    verifier.assert_not_called()


@pytest.mark.parametrize(("wording", "legacy_fields", "played"), [
    ("Cho tôi gặp tổng đài viên để hỏi về chuyến này.", {"evidence": None}, True),
    ("Nối máy với tổng đài viên giúp tôi.", {"intent": "HANDOFF", "pickup": "Điểm đón không được nói"}, False),
    (normalize("NFD", "Vui lòng cho mình nói chuyện với nhân viên hỗ trợ!"), {"evidence": None}, True),
])
def test_direct_operator_request_survives_rejected_legacy_fields(wording, legacy_fields, played):
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier, played=played)

    turn, reply = case.send(wording, action="UNCLEAR", **legacy_fields, **replay.booking_meaning())
    case.graph.run(turn)

    assert reply.handoff
    assert not case.backend.bookings
    assert [name for name, _ in case.backend.commands if name != "read_call"] == ["request_operator"]
    verifier.assert_not_called()


@pytest.mark.parametrize("wording", [
    "Đừng chuyển tôi sang tổng đài viên, đặt chuyến này giúp tôi.",
    "Nếu không đặt được thì cho tôi gặp tổng đài viên.",
    "Tôi chỉ nhắc lại: ‘Cho tôi gặp tổng đài viên để hỏi về chuyến này.’",
    "Tổng đài viên đã nói gì về chuyến này?",
    "Có.",
])
def test_rejected_legacy_fields_do_not_turn_mention_of_operator_into_request(wording):
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier)

    _, reply = case.send(wording, intent="HANDOFF", action="UNCLEAR", evidence=None, **replay.booking_meaning())

    assert not reply.handoff
    assert not case.backend.bookings
    assert "request_operator" not in [name for name, _ in case.backend.commands]
    verifier.assert_not_called()


def test_rejected_route_edit_requires_its_own_readback_before_lookup():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier)
    wording = "Tôi muốn sửa tuyến. Hình như phải đi từ Sân bay Quốc tế Nội Bài đến Ga Hà Nội."
    _, proposal = case.send(wording, action="UNCLEAR", evidence=None, **replay.booking_meaning())

    assert proposal.presentation.binding["purpose"] == "ROUTE_SLOTS"
    assert case.backend.confirmation_active and case.backend.quote_active
    assert case.search_queries() == []
    repeated, unread = case.send("Đúng rồi.", action="CONFIRM", intent="CONTINUE")
    assert unread.presentation.binding["purpose"] == "ROUTE_SLOTS"
    assert case.search_queries() == []

    case.play(repeated, unread)
    _, route = case.send("Đúng rồi.", action="CONFIRM", intent="CONTINUE")
    assert route.presentation.binding["purpose"] == "ROUTE"
    assert case.search_queries() == [("PICKUP", "Sân bay Quốc tế Nội Bài"), ("DROPOFF", "Ga Hà Nội")]
    assert not case.backend.confirmation_active and not case.backend.quote_active
    assert not case.backend.bookings
    verifier.assert_not_called()


@pytest.mark.parametrize("wording", [
    "Tôi không muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội.",
    "Hình như phải đi từ Nội Bài đến Ga Hà Nội.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội nhưng tôi không muốn sửa nữa.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội nếu giá dưới 100 nghìn.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội. Cho tôi gặp tổng đài viên.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội rồi đặt luôn.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội hoặc Bến xe Mỹ Đình.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội hay Bến xe Mỹ Đình.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội và lấy xe máy.",
    "Tôi muốn sửa tuyến. Hình như phải đi từ Nội Bài đến Ga Hà Nội cho chị ấy.",
])
def test_rejected_route_edit_with_ambiguous_goal_preserves_offer_without_lookup(wording):
    verifier = Mock(return_value="AUTHORIZE")
    case, summary = screen_offer(verifier)
    _, reply = case.send(wording, action="UNCLEAR", evidence=None, **replay.booking_meaning())

    assert reply.presentation.binding == summary.presentation.binding
    assert case.backend.confirmation_active and case.backend.quote_active
    assert case.search_queries() == []
    assert not case.backend.bookings
    verifier.assert_not_called()


def test_booking_that_cannot_open_a_transaction_is_not_pending():
    case, summary = screen_offer(Mock(return_value="AUTHORIZE"))
    turn = FinalTurn(case.customer, case.call, 0, uuid4(), "Có")
    backend = GsmVoiceBackend()
    with (patch("src.services.voice_booking.gsm_backend.connect", side_effect=psycopg.OperationalError),
          patch.object(backend, "reconcile_booking", side_effect=GsmError(
              503, "OPERATION_OUTCOME_UNKNOWN", "Checking booking",
          )) as reconcile):
        with pytest.raises(GsmError) as error:
            backend.confirm(turn, summary.presentation, uuid4())
    assert error.value.data["code"] == "BOOKING_SUBMISSION_UNAVAILABLE"
    reconcile.assert_not_called()


def test_booking_rolled_back_during_sql_is_not_pending():
    case, summary = screen_offer(Mock(return_value="AUTHORIZE"))
    turn = FinalTurn(case.customer, case.call, 0, uuid4(), "Có")
    backend = GsmVoiceBackend()
    with (patch("src.services.voice_booking.gsm_backend.connect", return_value=nullcontext(Mock())),
          patch("src.services.voice_booking.gsm_backend._actor", return_value={"id": case.customer}),
          patch("src.services.voice_booking.gsm_backend.idempotency.replay", return_value=None),
          patch("src.services.voice_booking.gsm_backend.idempotency.execute", side_effect=psycopg.errors.RaiseException),
          patch.object(backend, "reconcile_booking", side_effect=GsmError(
              503, "OPERATION_OUTCOME_UNKNOWN", "Checking booking",
          )) as reconcile):
        with pytest.raises(GsmError) as error:
            backend.confirm(turn, summary.presentation, uuid4())
    assert error.value.data["code"] == "BOOKING_SUBMISSION_UNAVAILABLE"
    reconcile.assert_not_called()


def test_database_failure_during_commit_reconciles_original_key():
    @contextmanager
    def transaction():
        yield Mock()
        raise psycopg.OperationalError

    case, summary = screen_offer(Mock(return_value="AUTHORIZE"))
    turn = FinalTurn(case.customer, case.call, 0, uuid4(), "Có")
    backend = GsmVoiceBackend()
    prior = {"booking_code": "ORIGINAL"}
    with (patch("src.services.voice_booking.gsm_backend.connect", return_value=transaction()),
          patch("src.services.voice_booking.gsm_backend._actor", return_value={"id": case.customer}),
          patch("src.services.voice_booking.gsm_backend.idempotency.replay", return_value=None),
          patch("src.services.voice_booking.gsm_backend.idempotency.execute", return_value=(201, {"data": prior}, {})),
          patch.object(backend, "reconcile_booking", return_value=prior) as reconcile):
        assert backend.confirm(turn, summary.presentation, uuid4()) == prior
    reconcile.assert_called_once_with(turn, summary.presentation.binding["confirmation_request_id"])


def test_conflicting_affirm_and_vehicle_set_cannot_replace_the_acked_offer():
    verifier = Mock(return_value="AUTHORIZE")
    case, summary = screen_offer(verifier)
    wording = "Đúng, chiếc ô tô bốn chỗ như bạn vừa nói."
    _, reply = case.send(wording, **replay.booking_meaning(
        "AFFIRM", "BOOKING_OFFER", wording, operation="SET", category="CAR", vehicle_evidence="ô tô bốn chỗ",
    ))
    assert reply.presentation.binding == summary.presentation.binding
    assert not case.backend.bookings
    assert "prepare_summary" not in [name for name, _ in case.backend.commands]
    verifier.assert_not_called()


def test_unknown_booking_outcome_reconciles_original_key_before_new_actions():
    case, _ = screen_offer(Mock(return_value="AUTHORIZE"))
    original_key = case.backend.confirmation_id
    unknown = GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Checking booking")
    with patch.object(case.backend, "confirm", side_effect=unknown) as confirm:
        wording = "Có, đặt chuyến đó giúp tôi."
        _, reply = case.send(wording, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
        assert "kiểm tra kết quả" in reply.text
        with patch.object(case.backend, "reconcile_booking", create=True, side_effect=[unknown, {"booking_code": "ORIGINAL"}]) as reconcile:
            edit = "Cho tôi xuống ở Tràng Tiền."
            _, reply = case.send(edit, dropoff="Tràng Tiền", **replay.booking_meaning(context_edit=edit))
            assert "kiểm tra kết quả" in reply.text
            turn, reply = case.send("Tình hình thế nào rồi?")
            assert "Mã chuyến đang hiện trên màn hình" in reply.text
            assert all(args[1] == original_key for args, _ in reconcile.call_args_list)
            assert reconcile.call_args.args[0] == turn
        confirm.assert_called_once()
    assert "search_address" not in [name for name, _ in case.backend.commands]


@pytest.mark.parametrize("new_epoch", [0, 1])
def test_reconnected_voice_reconciles_before_rearming_an_offer(new_epoch):
    verifier = Mock(return_value="AUTHORIZE")
    case, readback = screen_offer(verifier)
    key = case.backend.confirmation_id
    old_scope = replay.VoiceScope(case.customer, case.call, case.backend.epoch)
    unknown = GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Checking booking")
    with (patch.object(case.backend, "confirm", side_effect=unknown) as confirm,
          patch.object(case.backend, "reconcile_booking", create=True,
                       side_effect=[unknown, {"booking_code": "ORIGINAL"}]) as reconcile):
        consent = "Có, đặt chuyến đó giúp tôi."
        _, first = case.send(consent, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", consent))
        assert "kiểm tra kết quả" in first.text
        case.graph.close(case.call, reconnect_customer_id=case.customer)
        case.backend.epoch = new_epoch
        scope = replay.VoiceScope(case.customer, case.call, case.backend.epoch)

        assert not case.graph.screen_booking_playback_finished(old_scope, uuid4(), readback.presentation)
        assert case.graph.screen_booking_reply(scope, case.backend.revision, key) is None
        _, pending = case.send("Tình hình thế nào rồi?")
        assert pending.presentation is None and "kiểm tra kết quả" in pending.text
        _, resolved = case.send("Có kết quả chưa?")
        assert resolved.presentation is None and "Mã chuyến đang hiện trên màn hình" in resolved.text
        assert [call.args[1] for call in reconcile.call_args_list] == [key, key]
        confirm.assert_called_once()
    verifier.assert_called_once()


def test_structured_restart_reconciles_unknown_booking_before_changing_draft():
    case, _ = screen_offer(Mock(return_value="AUTHORIZE"), structured_dialogue=True)
    key = case.backend.confirmation_id
    consent = "Tôi đồng ý đặt chuyến vừa nghe"
    keep = {**replay.address_update(), "resolution": None}
    updates = {"pickup": keep, "dropoff": keep}
    unknown = GsmError(503, "OPERATION_OUTCOME_UNKNOWN", "Checking booking")
    with patch.object(case.backend, "confirm", side_effect=unknown):
        _, pending = case.send(consent, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", consent),
                               dialogue_control="CONTINUE", route_updates=updates)
    assert "kiểm tra kết quả" in pending.text
    case.graph.close(case.call, reconnect_customer_id=case.customer)
    with (patch.object(case.backend, "reset_draft", wraps=case.backend.reset_draft) as reset,
          patch.object(case.backend, "reconcile_booking", create=True, return_value={"booking_code": "ORIGINAL"}) as reconcile):
        turn, reply = case.send("Bỏ chuyến vừa rồi và bắt đầu chuyến khác", intent="BOOK", action="CONTINUE",
                                dialogue_control="RESTART", route_updates=updates)
    reset.assert_not_called()
    reconcile.assert_called_once_with(turn, key)
    assert "Mã chuyến đang hiện trên màn hình" in reply.text


def test_exact_playback_and_scoped_affirm_are_required_to_call_verifier():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier, played=False)
    case.send("Có", **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
    case, _ = screen_offer(verifier)
    case.send("Hai điểm đúng", **replay.booking_meaning("AFFIRM", "ROUTE", "Hai điểm đúng"))
    assert not case.backend.bookings
    verifier.assert_not_called()


def test_natural_consent_adds_one_verification_and_one_commit_on_duplicate_final():
    verifier = Mock(return_value="AUTHORIZE")
    case, _ = screen_offer(verifier)
    wording = "Không cần đổi gì, đặt chuyến này giúp tôi."
    turn, _ = case.send(wording, **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
    assert len(case.backend.bookings) == 1
    assert case.graph.run(turn) is None
    verifier.assert_called_once()
    assert verifier.call_args.args[0] == wording


@pytest.mark.parametrize("changed_field", ["revision", "epoch", "confirmation_id"])
def test_state_changed_during_verification_cannot_use_old_proof(changed_field):
    verifier = Mock()
    case, _ = screen_offer(verifier)

    def verify(_transcript, _booking_for):
        replacement = str(uuid4()) if changed_field == "confirmation_id" else 1
        setattr(case.backend, changed_field, replacement)
        return "AUTHORIZE"

    verifier.side_effect = verify
    with patch.object(case.backend, "confirm", wraps=case.backend.confirm) as confirm:
        _, reply = case.send("Có", **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
    confirm.assert_not_called()
    assert reply.presentation is None


@pytest.mark.parametrize("slot", ["pickup", "dropoff"])
@pytest.mark.parametrize("outcome", ["verified", "miss", "provider_error", "judge_error", "question"])
def test_single_endpoint_edit_keeps_verified_sibling_and_withdraws_offer(slot, outcome):
    case, offer = screen_offer(Mock(return_value="AUTHORIZE"), structured_dialogue=True)
    backend = case.backend
    backend.voice_mode = "LIVE"
    for role, name in (("pickup", "Hồ Gươm"), ("dropoff", "Nhà Hát Lớn")):
        candidate = {**replay.place_record(name), "label": name}
        backend.candidates[role] = {"candidates": [candidate]}
        backend.selected_draft[role] = candidate["address"]
    other = "dropoff" if slot == "pickup" else "pickup"
    before = deepcopy(backend.tool("read_call", {}))
    old_offer = offer.presentation.binding["confirmation_request_id"]
    new_place = replay.place_record("Ga Hà Nội")["address"]
    query = new_place["display_address"]
    terms = {"pickup": "điểm đón", "dropoff": "điểm đến"}
    edit = f"Đổi {terms[slot]} sang {query}"
    retained = f"{terms[other]} giữ nguyên"
    text = f"{edit}, {retained}" + ("?" if outcome == "question" else "")

    def lookup(_text, role, value):
        assert (role, value) == (slot, query)
        assert not backend.confirmation_active
        if outcome == "provider_error":
            raise GsmError(503, "PROVIDER_UNAVAILABLE", "Fixture")
        if outcome == "judge_error":
            raise GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture")
        return ([new_place] if outcome == "verified" else []), None

    updates = {
        slot: {**replay.address_update("SET", query=query, evidence=edit), "resolution": "REPLACE"},
        other: {**replay.address_update("KEEP", evidence=retained), "resolution": None},
    }
    with patch.object(case.graph, "_address_lookup", side_effect=lookup) as resolve:
        _, reply = case.send(text, intent="CONTINUE", action="CONTINUE", dialogue_control="CONTINUE",
                             route_updates=updates, **replay.booking_meaning(context_edit=edit))
    if outcome == "question":
        resolve.assert_not_called()
        assert backend.tool("read_call", {}) == before
        assert backend.bookings == []
        return
    resolve.assert_called_once()
    stored = backend.tool("read_call", {})["state_snapshot"]
    old = before["state_snapshot"]
    assert stored["route"][other] == old["route"][other]
    assert stored["candidate_sets"][other] == old["candidate_sets"][other]
    assert other not in case.graph._calls[case.call].unresolved
    assert stored["current_confirmation_request_id"] is None
    if outcome == "verified":
        assert backend.revision == before["context_revision"] + 1
        assert stored["current_quote_id"] is None
        assert reply.presentation.binding["purpose"] == "ROUTE"
        assert old["route"][other]["display_address"] in reply.text
    else:
        assert backend.revision == before["context_revision"]
        assert stored["route"] == old["route"] and stored["candidate_sets"] == old["candidate_sets"]
        assert stored["current_quote_id"] == old["current_quote_id"]
        assert reply.clarification in {None, slot}
        assert terms[other] not in reply.text
    case.graph.close(case.call, reconnect_customer_id=case.customer)
    scope = VoiceScope(case.customer, case.call, backend.epoch)
    assert case.graph.screen_booking_reply(scope, backend.revision, old_offer) is None
    assert not case.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation)
    assert backend.bookings == []


def test_unclear_vehicle_keeps_the_offer_question_and_requires_new_playback():
    verifier = Mock(return_value="AUTHORIZE")
    case, offer = screen_offer(verifier, structured_dialogue=True)
    keep = {**replay.address_update(), "resolution": None}
    roles = {"pickup": keep, "dropoff": keep}
    text = "Em chưa rõ"
    _, question = case.send(
        text, intent="CONTINUE", action="UNCLEAR", dialogue_control="CONTINUE", route_updates=roles,
        **replay.booking_meaning(operation="UNCLEAR", vehicle_evidence=text),
    )
    assert question.presentation is not None
    assert question.presentation.binding == offer.presentation.binding
    assert case.backend.route_confirmed and case.backend.quote_active and case.backend.confirmation_active

    consent = "Tôi đồng ý đặt chuyến vừa nghe"
    case.send(consent, intent="CONTINUE", action="CONFIRM", dialogue_control="CONTINUE", route_updates=roles,
              **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", consent))
    assert not case.backend.bookings
    verifier.assert_not_called()


def test_structured_vehicle_selection_requires_playback_of_replacement_offer():
    verifier = Mock(return_value="AUTHORIZE")
    case, old = screen_offer(verifier, structured_dialogue=True)
    # Bind the known option as when the voice graph originally prepared the offer.
    case.graph._calls[case.call].prepared_option = (
        old.presentation.binding["confirmation_request_id"], case.backend.option_id,
    )
    option = str(uuid4())
    case.backend.extra_options = [{
        "option_id": option, "service_name": "Ô tô 4 chỗ Eco", "vehicle_category": "CAR",
        "fare_vnd": 48000, "eta_s": 180, "fare_basis": "PROJECT_DEMO",
    }]
    keep = {**replay.address_update(), "resolution": None}
    roles = {"pickup": keep, "dropoff": keep}
    wording = "eco đi"
    _, replaced = case.send(
        wording, intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE", route_updates=roles,
        **replay.booking_meaning(operation="SET", category="CAR", option_id=option, vehicle_evidence=wording),
    )
    assert replaced.presentation.binding["purpose"] == "BOOKING"
    assert replaced.presentation.binding["confirmation_request_id"] != old.presentation.binding["confirmation_request_id"]
    assert case.backend.selected_option_id == option
    assert not case.backend.bookings
    verifier.assert_not_called()

    consent = "Tôi đồng ý đặt chuyến vừa nghe"
    approval = dict(intent="CONTINUE", action="CONFIRM", dialogue_control="CONTINUE", route_updates=roles,
                    **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", consent))
    turn, repeat = case.send(consent, **approval)
    assert not case.backend.bookings
    verifier.assert_not_called()
    case.play(turn, repeat)
    case.send(consent, **approval)
    assert len(case.backend.bookings) == 1
    verifier.assert_called_once()


def test_structured_interpret_outage_does_not_carry_booking_receipt_forward():
    verifier = Mock(return_value="AUTHORIZE")
    case, offer = screen_offer(verifier, structured_dialogue=True)
    text = "Tôi đồng ý đặt chuyến vừa nghe"
    keep = {**replay.address_update(), "resolution": None}
    request = dict(intent="CONTINUE", action="CONFIRM", dialogue_control="CONTINUE",
                   route_updates={"pickup": keep, "dropoff": keep},
                   **replay.booking_meaning("AFFIRM", "BOOKING_OFFER", text))
    with case.unreliable_understanding("unavailable"):
        _, failed = case.send(text, **request)
    assert failed.presentation is None
    assert case.graph._calls[case.call].pending is None
    assert not case.backend.bookings
    verifier.assert_not_called()

    turn, readback = case.send(text, **request)
    assert readback.presentation.binding == offer.presentation.binding
    assert not case.backend.bookings
    verifier.assert_not_called()
    case.play(turn, readback)
    case.send(text, **request)
    assert len(case.backend.bookings) == 1
    verifier.assert_called_once()
