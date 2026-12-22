"""Experimental WebRTC speech-onset interruption for a LiveKit AgentSession."""

import logging

logger = logging.getLogger(__name__)

# WaveWord's predict.py main() uses 16 kHz, 30 ms chunks and VAD mode 1.
SAMPLE_RATE = 16_000
FRAME_BYTES = 480 * 2
STARTUP_GRACE_FRAMES = 10
CONFIRM_FRAMES = 3
# Ignore near-silent decoder residue even when WebRTC VAD reports speech.
MIN_RMS_PCM = 64


class WebRtcBargeIn:
    """Reframe a copy of the STT input and interrupt each speech handle once."""

    def __init__(self, session, *, protect_first_speech=False, on_interrupt=None):
        import webrtcvad

        self._session = session
        self._protect_first_speech = protect_first_speech
        self._on_interrupt = on_interrupt
        self._first_speech_id = None
        self._new_vad = webrtcvad.Vad
        self._vad = None
        self._pending = bytearray()
        self._speech_id = None
        self._voiced = 0
        self._grace_frames = 0

    def observe(self, frame):
        speech = self._session.current_speech
        active = (
            speech is not None
            and not speech.done()
            and not speech.interrupted
            and self._session.agent_state == "speaking"
        )
        speech_id = speech.id if active else None
        if self._protect_first_speech and speech_id is not None:
            if self._first_speech_id is None:
                self._first_speech_id = speech_id
            if speech_id == self._first_speech_id:
                return
        if speech_id != self._speech_id:
            self._speech_id = speech_id
            self._pending.clear()
            self._voiced = 0
            # Give browser echo cancellation time to settle at playout start.
            # The full input still goes to VietNote during this guard.
            self._grace_frames = STARTUP_GRACE_FRAMES
            # Frames observed during idle time do not drive the detector.
            self._vad = self._new_vad(1) if active else None
        if self._vad is None or self._voiced >= CONFIRM_FRAMES:
            return
        if frame.sample_rate != SAMPLE_RATE or frame.num_channels != 1:
            self._pending.clear()
            self._voiced = 0
            return
        self._pending.extend(frame.data.cast("B"))
        while len(self._pending) >= FRAME_BYTES:
            pcm = bytes(self._pending[:FRAME_BYTES])
            del self._pending[:FRAME_BYTES]
            if self._grace_frames:
                self._grace_frames -= 1
                continue
            samples = memoryview(pcm).cast("h")
            audible = sum(sample * sample for sample in samples) >= len(samples) * MIN_RMS_PCM ** 2
            self._voiced = self._voiced + 1 if audible and self._vad.is_speech(pcm, SAMPLE_RATE) else 0
            if self._voiced == CONFIRM_FRAMES:
                self._pending.clear()
                self._session.interrupt()
                if self._on_interrupt is not None:
                    self._on_interrupt()
                logger.warning("WebRTC VAD interrupted LiveKit speech")
                return
