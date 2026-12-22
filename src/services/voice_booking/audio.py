"""Audio endpoint/VAD helpers; không nhận diện intent hoặc chạy local STT."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

import numpy as np

RATE = 16000
FRAME = 512
SYNC_STT_SECONDS = 60
LIVE_ENDPOINT_SILENCE_MS = 1280


@dataclass(frozen=True)
class VadConfig:
    threshold: float = .5
    negative_threshold: float = .35
    min_speech_ms: int = 96
    silence_ms: int = 704
    padding_ms: int = 224
    max_speech_s: int = 15


@dataclass(frozen=True)
class VadDecision:
    kind: Literal['onset', 'overlong', 'utterance', 'repeat']
    reason: str
    decision_sample: int
    speech_start: int
    speech_end: int
    start: int | None = None
    end: int | None = None


class EndpointDetector:
    """Causal endpoint decisions, with explicit Stop flush and source timestamps."""

    def __init__(self, config=None, *, online=False):
        # Leave room for padding, frame alignment and the trailing silence decision.
        self.config = config or (VadConfig(silence_ms=LIVE_ENDPOINT_SILENCE_MS, max_speech_s=SYNC_STT_SECONDS - 1)
                                 if online else VadConfig())
        self.online = online
        self.position = 0
        self.start = None
        self.last_speech_end = 0
        self.segments = []
        self.confirmed = False
        self.overlong_start = None
        self.padding = self.config.padding_ms * RATE // 1000
        self.silence = self.config.silence_ms * RATE // 1000
        self.min_speech = self.config.min_speech_ms * RATE // 1000

    @property
    def retained_start(self):
        """Earliest sample still needed for a future utterance."""
        start = self.position if self.start is None else self.start
        return max(0, start - self.padding)

    def _finish(self, reason):
        cfg = self.config
        if self.start is not None and self.last_speech_end - self.start >= cfg.min_speech_ms * RATE / 1000:
            self.segments.append(dict(
                start=max(0, self.start - int(cfg.padding_ms * RATE / 1000)),
                end=min(self.position, self.last_speech_end + int(cfg.padding_ms * RATE / 1000)),
                speech_start=self.start, speech_end=self.last_speech_end,
                decision_sample=self.position,
                endpoint_wait_ms=(self.position-self.last_speech_end)/RATE*1000,
                reason=reason, forced_split=reason == "max_duration"))
        self.start = None

    def step(self, probability, samples=FRAME):
        if not 0 <= float(probability) <= 1 or not 0 < samples <= FRAME:
            raise ValueError("Xác suất VAD hoặc số mẫu không hợp lệ")
        begin = self.position
        self.position += samples
        if self.online:
            return self._step_online(probability, begin)
        if self.start is None and probability >= self.config.threshold:
            self.start = begin
        if self.start is not None:
            if probability >= self.config.negative_threshold:
                self.last_speech_end = self.position
            if self.position-self.start >= self.config.max_speech_s*RATE:
                self._finish("max_duration")
            elif self.position-self.last_speech_end >= self.config.silence_ms*RATE/1000:
                self._finish("silence")

    def _step_online(self, probability, begin):
        if self.overlong_start is not None:
            if probability >= self.config.negative_threshold:
                self.last_speech_end = self.position
            if self.position - self.last_speech_end >= self.silence:
                return self._finish_online('max_duration')
            return ()
        if self.start is None:
            if probability < self.config.threshold:
                return ()
            self.start = begin

        if probability >= self.config.negative_threshold:
            self.last_speech_end = self.position
        elif not self.confirmed:
            self.start = None
            return ()

        events = []
        if not self.confirmed and self.position - self.start >= self.min_speech:
            self.confirmed = True
            events.append(VadDecision('onset', 'speech', self.position, self.start, self.last_speech_end))

        limit = self.start + self.config.max_speech_s * RATE
        endpoint = self.last_speech_end + self.silence
        if self.confirmed and self.position >= endpoint:
            events.extend(self._finish_online('silence'))
        elif self.last_speech_end >= limit:
            # Keep this turn open until a pause. A forced split could turn a partial
            # sentence, including the end of a refusal, into a second customer turn.
            self.overlong_start = self.start
            events.append(VadDecision('overlong', 'max_duration', self.position, self.start, self.last_speech_end))
            self.start = None
        return tuple(events)

    def _finish_online(self, reason):
        events = ()
        if self.overlong_start is not None:
            events = (VadDecision('repeat', 'max_duration', self.position, self.overlong_start, self.last_speech_end),)
        elif self.start is not None and self.confirmed:
            events = (VadDecision(
                'utterance', reason, self.position, self.start, self.last_speech_end,
                self.retained_start, min(self.position, self.last_speech_end + self.padding),
            ),)
        self.start = None
        self.confirmed = False
        self.overlong_start = None
        return events

    def flush(self):
        if self.online:
            return self._finish_online('stop')
        self._finish("stop")
        return list(self.segments)


class SileroStream:
    def __init__(self, config=None, *, online=False, score=None):
        self.detector = EndpointDetector(config, online=online)
        if score is None:
            from faster_whisper.vad import get_vad_model

            self.session = get_vad_model().session
            self.h = np.zeros((1, 1, 128), dtype="float32")
            self.c = np.zeros_like(self.h)
            self.context = np.zeros(64, dtype="float32")
        self.score = score
        self.pending = np.zeros(0, dtype="float32")
        self.compute_ms = 0.0
        self.probabilities = []

    @property
    def retained_start(self):
        return self.detector.retained_start

    def _score(self, frame):
        data = np.concatenate((self.context, frame)).reshape(1, -1)
        output, self.h, self.c = self.session.run(None, {"input": data, "h": self.h, "c": self.c})
        self.context = frame[-64:].copy()
        return float(output.reshape(-1)[0])

    def _frame(self, audio):
        started = time.perf_counter()
        probability = (self.score or self._score)(np.pad(audio, (0, FRAME - len(audio))))
        self.compute_ms += (time.perf_counter() - started) * 1000
        if not self.detector.online:
            self.probabilities.append(probability)
        return self.detector.step(probability, len(audio))

    def feed(self, audio):
        audio = np.concatenate((self.pending, np.asarray(audio, dtype="float32")))
        complete = len(audio) - len(audio) % FRAME
        events = []
        for offset in range(0, complete, FRAME):
            decisions = self._frame(audio[offset:offset + FRAME])
            if decisions:
                events.extend(decisions)
        self.pending = audio[complete:].copy()
        if self.detector.online:
            return tuple(events)

    def flush(self):
        events = ()
        if len(self.pending):
            events = self._frame(self.pending)
            self.pending = self.pending[:0]
        final = self.detector.flush()
        return events + final if self.detector.online else final
