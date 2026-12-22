import sys
from array import array
from types import SimpleNamespace
from unittest.mock import Mock

from src.services.livekit_worker.webrtc_barge_in import WebRtcBargeIn


def test_webrtc_barge_in_ignores_near_silence_and_interrupts_voiced_input(monkeypatch):
    vad = Mock()
    vad.is_speech.return_value = True
    monkeypatch.setitem(sys.modules, "webrtcvad", SimpleNamespace(Vad=lambda _: vad))
    speech = SimpleNamespace(id="reply", done=lambda: False, interrupted=False)
    session = SimpleNamespace(current_speech=speech, agent_state="speaking", interrupt=Mock())
    detector = WebRtcBargeIn(session)

    def frame(level):
        return SimpleNamespace(sample_rate=16000, num_channels=1,
                               data=memoryview(array("h", [level] * 480)))

    for _ in range(20):
        detector.observe(frame(2))
    session.interrupt.assert_not_called()

    for _ in range(2):
        detector.observe(frame(800))
    session.interrupt.assert_not_called()
    detector.observe(frame(800))
    detector.observe(frame(800))
    session.interrupt.assert_called_once()


def test_first_speech_can_be_interrupted_after_echo_grace(monkeypatch):
    vad = Mock()
    vad.is_speech.return_value = True
    monkeypatch.setitem(sys.modules, "webrtcvad", SimpleNamespace(Vad=lambda _: vad))
    speech = SimpleNamespace(id="greeting", done=lambda: False, interrupted=False)
    session = SimpleNamespace(current_speech=speech, agent_state="speaking", interrupt=Mock())
    detector = WebRtcBargeIn(session, protect_first_speech=False)
    audio = SimpleNamespace(sample_rate=16000, num_channels=1,
                            data=memoryview(array("h", [800] * 480)))

    for _ in range(10):
        detector.observe(audio)
    vad.is_speech.assert_not_called()
    for _ in range(2):
        detector.observe(audio)
    session.interrupt.assert_not_called()
    detector.observe(audio)
    session.interrupt.assert_called_once()
