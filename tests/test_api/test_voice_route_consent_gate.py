"""Structured voice route consent verifies agreement and preserves scope fences."""
from unittest.mock import Mock

import pytest

from src.agents.voice_booking_graph import VoiceBookingGraph, _Pending
from src.gsm.auth import GsmError
from src.gsm.voice import native_route_session
from tests.test_api import test_voice_booking_graph as replay


@pytest.fixture
def route():
    case = replay.VoiceBookingGraphTests()
    case.setUp()
    case.backend.voice_mode = "LIVE"
    verifier = Mock(return_value="AUTHORIZE")
    booking_verifier = Mock()
    case.graph = VoiceBookingGraph(
        case.interpret, case.backend, bind_tools=lambda _: case.backend.tool,
        verify_booking_consent=booking_verifier, verify_route_consent=verifier,
        structured_dialogue=True,
    )
    for slot, label in (("pickup", "Hồ Hoàn Kiếm"), ("dropoff", "Ga Long Biên")):
        item = replay.place_record(label)
        case.backend.candidates[slot] = {"candidates": [item]}
        case.backend.selected_draft[slot] = item["address"]
    turn = replay.FinalTurn(case.customer, case.call, case.backend.epoch, replay.uuid4(), "")
    call = case.graph._call_for(turn)
    snapshot = case.backend.tool("read_call", {})
    call.refresh(snapshot)
    reply = case.graph._route_question(snapshot, call)
    call.pending = _Pending((turn.audio_epoch, turn.turn_id), reply.presentation)
    yield case, verifier, turn, reply
    booking_verifier.assert_not_called()
    assert not case.backend.bookings


def confirmation_turn(case, text):
    keep = {**replay.address_update(), "resolution": None}
    return case.send(text, intent="CONTINUE", action="CONFIRM", dialogue_control="CONTINUE",
                     route_updates={"pickup": keep, "dropoff": keep},
                     **replay.booking_meaning("AFFIRM", "ROUTE", text))


def confirm(case, text="Vâng, cả hai địa chỉ đều đúng."):
    return confirmation_turn(case, text)[1]


@pytest.mark.parametrize("verdict", ["AUTHORIZE", "DENY", "UNCERTAIN", "unavailable"])
def test_route_verdict_controls_commit_and_draft(route, verdict):
    case, verifier, turn, presentation = route
    if verdict == "unavailable":
        verifier.side_effect = GsmError(503, "VOICE_ROUTE_VERIFICATION_UNAVAILABLE", "fixture")
    else:
        verifier.return_value = verdict
    case.play(turn, presentation)
    draft = case.backend.selected_draft.copy()

    reply = confirm(case)
    verifier.assert_called_once()
    assert verifier.call_args.args[1]["presented_route"] == presentation.text
    assert case.backend.route_confirmed == (verdict == "AUTHORIZE")
    assert case.backend.revision == (1 if verdict == "AUTHORIZE" else 0)
    assert case.backend.selected_draft == draft
    if verdict != "AUTHORIZE":
        assert reply.presentation is None
        assert "sửa điểm đón hay điểm đến" in reply.text


@pytest.mark.parametrize("boundary", ["unplayed", "stale_revision", "stale_epoch", "unclear"])
def test_route_verifier_is_skipped_without_current_ack_and_confirmation_request(route, boundary):
    case, verifier, turn, presentation = route
    if boundary != "unplayed":
        case.play(turn, presentation)
    if boundary == "stale_revision":
        case.backend.revision += 1
    elif boundary == "stale_epoch":
        case.backend.epoch += 1
    if boundary == "unclear":
        _, reply = case.send("Chọn mục 2 đi", intent="CONTINUE", action="UNCLEAR", dialogue_control="CONTINUE")
        assert reply.presentation is None
        assert "sửa điểm đón hay điểm đến" in reply.text
    else:
        confirm(case)
    verifier.assert_not_called()
    assert not case.backend.route_confirmed


def test_interrupted_route_requests_fresh_playback_before_accepting_same_affirmation(route):
    case, verifier, turn, presentation = route
    case.graph.discard_playback(case.call, preserve_context=True)

    replay_turn, reply = confirmation_turn(case, "đúng rồi")

    assert reply.presentation.binding == presentation.presentation.binding
    verifier.assert_not_called()
    assert not case.backend.route_confirmed

    case.play(replay_turn, reply)
    confirm(case, "đúng rồi")
    verifier.assert_called_once()
    assert case.backend.route_confirmed


@pytest.mark.parametrize("verdict", ["AUTHORIZE", "DENY", "UNCERTAIN"])
def test_native_interrupted_route_accepts_only_verified_agreement(route, verdict):
    case, verifier, _, _ = route
    verifier.return_value = verdict
    if verdict == "AUTHORIZE":
        case.backend.confirm = Mock()
    case.graph.discard_playback(case.call, preserve_context=True)
    token = native_route_session.set(replay.uuid4())
    try:
        confirm(case, "đúng rồi đúng rồi")
    finally:
        native_route_session.reset(token)

    verifier.assert_called_once()
    if verdict == "AUTHORIZE":
        case.backend.confirm.assert_called_once()
        assert case.backend.confirm.call_args.args[2] is None
    else:
        assert not case.backend.route_confirmed


@pytest.mark.parametrize("changed", ["revision", "epoch", "receipt"])
def test_route_checks_scope_again_after_verifier_returns(route, changed):
    case, verifier, turn, presentation = route
    case.play(turn, presentation)

    def authorize(*_):
        if changed == "receipt":
            case.graph._calls[case.call].pending.receipt = replay.uuid4()
        else:
            setattr(case.backend, changed, getattr(case.backend, changed) + 1)
        return "AUTHORIZE"

    verifier.side_effect = authorize
    confirm(case)
    verifier.assert_called_once()
    assert not case.backend.route_confirmed


@pytest.mark.parametrize("changed", ["revision", "epoch"])
def test_native_interrupted_route_cannot_commit_if_scope_changes(route, changed):
    case, verifier, _, _ = route
    case.backend.confirm = Mock()
    case.graph.discard_playback(case.call, preserve_context=True)

    def authorize(*_):
        setattr(case.backend, changed, getattr(case.backend, changed) + 1)
        return "AUTHORIZE"

    verifier.side_effect = authorize
    token = native_route_session.set(replay.uuid4())
    try:
        confirm(case, "đúng rồi đúng rồi")
    finally:
        native_route_session.reset(token)

    verifier.assert_called_once()
    case.backend.confirm.assert_not_called()
