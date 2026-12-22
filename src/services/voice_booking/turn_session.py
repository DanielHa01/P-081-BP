"""Bounded capture and frame ordering for one voice call."""

from __future__ import annotations

import hashlib
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from src.services.voice_booking.audio import SileroStream, VadDecision

FRAME_SAMPLES = 320
FRAME_BYTES = 2 * FRAME_SAMPLES
IDLE_SECONDS = 2.0
# Bound duplicate-frame validation independently of utterance duration.
FRAME_HISTORY = 1024
TURN_HISTORY = 256
MANUAL_FRAMES = 150
CONFIRMATION_MANUAL_FRAMES = 400  # Eight seconds for a quiet answer and time to press Send.
MANUAL_MIN_BYTES = 10 * FRAME_BYTES


class TurnInputError(ValueError):
    """The peer sent an invalid turn or frame sequence."""


@dataclass(frozen=True)
class TurnDecision:
    kind: Literal['onset', 'overlong', 'utterance', 'repeat']
    turn_id: str
    reason: str
    decision_sample: int
    speech_start: int | None = None
    speech_end: int | None = None
    pcm: bytes | None = None


@dataclass
class _Capture:
    turn_id: str
    detector: SileroStream
    deadline: float
    next_index: int = 0
    prefix_samples: int = 0
    first_sample: int = 0
    pcm: bytearray = field(default_factory=bytearray)
    digests: deque[bytes] = field(default_factory=lambda: deque(maxlen=FRAME_HISTORY))
    manual_frames: deque[bytes] = field(default_factory=lambda: deque(maxlen=MANUAL_FRAMES))


class TurnSession:
    """Own the input of one call. Callers serialize methods on the socket loop."""

    def __init__(self, session_id, *, detector_factory=None, clock=time.monotonic):
        self.session_id = session_id
        self._detector_factory = detector_factory or (lambda: SileroStream(online=True))
        self._clock = clock
        self._active: _Capture | None = None
        self._retired = deque(maxlen=TURN_HISTORY)
        self._closed = False

    @property
    def active_turn_id(self):
        return self._active.turn_id if self._active else None

    @property
    def active_sample_count(self):
        return self._active.prefix_samples + self._active.next_index * FRAME_SAMPLES if self._active else 0

    @property
    def buffered_bytes(self):
        return len(self._active.pcm) if self._active else 0

    @property
    def remaining_idle_seconds(self):
        return max(0, self._active.deadline - self._clock()) if self._active else None

    def start(self, turn_id, prefix=()):
        self.expire()
        if self._closed:
            raise TurnInputError('Phiên thu đã đóng')
        if turn_id == self.active_turn_id or turn_id in self._retired:
            return ()
        self.discard()
        detector = self._detector_factory()
        capture = self._active = _Capture(turn_id, detector, self._clock() + IDLE_SECONDS)
        decisions = []
        for pcm in prefix:
            capture.prefix_samples += FRAME_SAMPLES
            decisions.extend(self._feed_pcm(capture, pcm))
            if self._active is None:
                break
        return tuple(decisions)

    def begin_manual_confirmation(self):
        if self._active:
            # Only PCM captured after the verified readback belongs in this manual window.
            self._active.manual_frames = deque(maxlen=CONFIRMATION_MANUAL_FRAMES)

    def append(self, turn_id, chunk_index, pcm):
        capture = self._capture(turn_id)
        if capture is None:
            return ()
        if not isinstance(pcm, bytes) or len(pcm) != FRAME_BYTES:
            self._reject('Khung PCM không đủ 640 byte')
        if type(chunk_index) is not int or not 0 <= chunk_index <= capture.next_index:
            self._reject('Sai thứ tự khung PCM')

        digest = hashlib.sha256(pcm).digest()
        if chunk_index < capture.next_index:
            offset = chunk_index - (capture.next_index - len(capture.digests))
            if offset < 0 or digest != capture.digests[offset]:
                self._reject('Khung PCM trùng chỉ số không hợp lệ')
            return ()

        capture.next_index += 1
        capture.deadline = self._clock() + IDLE_SECONDS
        capture.digests.append(digest)
        return self._feed_pcm(capture, pcm)

    def _feed_pcm(self, capture, pcm):
        capture.manual_frames.append(pcm)
        capture.pcm.extend(pcm)
        samples = np.frombuffer(pcm, dtype='<i2').astype(np.float32) / 32768
        decisions = self._decisions(capture, capture.detector.feed(samples))
        if self._active is capture:
            keep = capture.detector.retained_start
            del capture.pcm[:2 * (keep - capture.first_sample)]
            capture.first_sample = keep
        return decisions

    def commit(self, turn_id, last_chunk_index, *, after_sample: int | None = None):
        capture = self._capture(turn_id)
        if capture is None:
            return ()
        if type(last_chunk_index) is not int or not 0 <= last_chunk_index == capture.next_index - 1:
            self._reject('Commit không khớp khung PCM cuối')
        events = capture.detector.flush()
        if not any(event.kind in ('utterance', 'repeat') for event in events):
            end = self.active_sample_count
            pcm = b''.join(capture.manual_frames)
            start = end - len(pcm) // 2
            if after_sample is not None and after_sample > start:
                pcm = pcm[2 * (after_sample - start):]
            if len(pcm) >= MANUAL_MIN_BYTES and any(pcm):
                self.discard()
                return (TurnDecision('utterance', turn_id, 'manual_pcm', end, pcm=pcm),)
        decisions = self._decisions(capture, events)
        if self._active is capture:
            decisions += (TurnDecision('repeat', turn_id, 'no_speech', self.active_sample_count),)
            self.discard()
        return decisions

    def expire(self):
        if self.remaining_idle_seconds == 0:
            self.discard()
        return ()

    def close(self):
        self._closed = True
        self.discard()
        self._retired.clear()

    def _capture(self, turn_id):
        self.expire()
        if self._active is not None and turn_id == self._active.turn_id:
            return self._active
        if self._closed or turn_id in self._retired:
            # Frames already queued by the peer can arrive after automatic endpoint.
            return None
        raise TurnInputError('Lượt thu không hợp lệ')

    def _decisions(self, capture, events: tuple[VadDecision, ...]):
        decisions = []
        for event in events:
            pcm = None
            if event.kind == 'utterance':
                assert event.start is not None and event.end is not None
                start = 2 * (event.start - capture.first_sample)
                end = 2 * (event.end - capture.first_sample)
                pcm = bytes(capture.pcm[start:end])
            decisions.append(TurnDecision(
                event.kind, capture.turn_id, event.reason, event.decision_sample,
                event.speech_start, event.speech_end, pcm,
            ))
            if event.kind in ('repeat', 'utterance'):
                self.discard()
                break
        return tuple(decisions)

    def discard(self):
        """Retire incomplete capture without closing the call or flushing PCM."""
        if self._active is not None:
            self._retired.append(self._active.turn_id)
            self._active = None

    def _reject(self, message):
        self.discard()
        raise TurnInputError(message)
