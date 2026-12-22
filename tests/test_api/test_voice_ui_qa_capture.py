from scripts.voice_ui_qa import ManualEndpoint
from src.services.voice_booking.turn_session import TurnSession


def test_manual_endpoint_preserves_pcm_across_mid_sentence_silence():
    capture = TurnSession("qa", detector_factory=ManualEndpoint)
    capture.start("turn")
    lead = b"\x00\x01" * 320
    silence = bytes(640)
    tail = b"\x00\x02" * 320
    frames = [lead] * 20 + [silence] * 90 + [tail] * 20
    for index, frame in enumerate(frames):
        assert capture.append("turn", index, frame) == ()
    (result,) = capture.commit("turn", len(frames) - 1)
    assert result.reason == "manual_pcm"
    assert result.pcm == b"".join(frames)
    assert capture.active_turn_id is None


def test_manual_endpoint_rejects_input_beyond_qa_limit():
    capture = TurnSession("qa", detector_factory=ManualEndpoint)
    capture.start("long")
    for index in range(1500):
        assert capture.append("long", index, bytes(640)) == ()
    (result,) = capture.append("long", 1500, bytes(640))
    assert result.kind == "repeat"
    assert result.reason == "max_duration"
    assert capture.active_turn_id is None
