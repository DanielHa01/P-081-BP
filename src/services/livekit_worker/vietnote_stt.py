"""LiveKit streaming adapter ported from WS1 VietNoteSTT/VietNoteStream."""

import asyncio
import time
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np
from livekit.agents import stt
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from livekit.agents.voice.audio_recognition import AudioRecognition

from .vietnote_decoder import PAD_SAMPLES, RATE, PadFinalizeDecoder

PREROLL_SAMPLES = RATE // 4
_DECODER_START_PADDING = np.zeros(RATE // 4, dtype=np.float32)
_sdk_final = ContextVar("gsm08_sdk_final", default=None)


class VietNoteSTT(stt.STT):
    def __init__(self, recognizer, observe, *, turn_decoder=None):
        super().__init__(capabilities=stt.STTCapabilities(
            streaming=True, interim_results=turn_decoder is None, offline_recognize=False, manual_flush=True,
        ))
        self.recognizer = recognizer
        self.turn_decoder = turn_decoder
        self.observe = observe
        self.speech_generation = 0
        self.finalized_generation = 0
        self._pending_commits = deque()
        self._sdk_provenance = getattr(AudioRecognition, "_gsm_final_provenance", False)
        self.sealed = False

    def mark_speech(self):
        self.speech_generation += 1
        while (self._sdk_provenance and self._pending_commits
               and self._pending_commits[0][0] < self.speech_generation):
            self._pending_commits.popleft()

    @contextmanager
    def bind_sdk_final(self, request_id):
        """Capture the SDK's processed final before it schedules the completed-turn task."""
        token = _sdk_final.set((self, request_id))
        try:
            yield
        finally:
            _sdk_final.reset(token)

    def take_commit(self, text):
        if self.sealed or not self._pending_commits:
            return None
        generation, expected = self._pending_commits[0]
        if expected != text:
            return None
        if self._sdk_provenance and (generation != self.speech_generation
                                     or _sdk_final.get() != (self, str(generation))):
            return None
        return self._pending_commits.popleft()[0]

    def seal(self):
        """Discard any pending reply when the worker loses the room authority."""
        self.sealed = True
        self._pending_commits.clear()

    async def _recognize_impl(self, buffer, *, language, conn_options):
        raise NotImplementedError("VietNote QA accepts streaming input")

    def stream(self, *, language=None, conn_options=DEFAULT_API_CONNECT_OPTIONS):
        return VietNoteStream(stt=self, conn_options=conn_options, sample_rate=RATE)


class VietNoteStream(stt.RecognizeStream):
    def __init__(self, *, stt, **kwargs):
        self._flush_generations = deque()
        self._frame_generations = deque()
        self._last_flush_generation = stt.finalized_generation
        super().__init__(stt=stt, **kwargs)

    def push_frame(self, frame):
        # RoomIO already supplies 16 kHz mono, so SDK push_frame enqueues
        # exactly one frame. Record ownership before asynchronous decoding.
        if frame.sample_rate != RATE or frame.num_channels != 1:
            raise ValueError("LiveKit STT requires 16 kHz mono PCM")
        super().push_frame(frame)
        generation = self._stt.speech_generation
        self._frame_generations.append(generation if generation > self._last_flush_generation else None)

    def flush(self):
        super().flush()
        # Queue the generation with the SDK's sentinel on the same event-loop turn.
        generation = self._stt.speech_generation
        self._last_flush_generation = generation
        self._flush_generations.append(generation)
        self._stt.observe("flush_queued", generation=generation)

    async def __anext__(self):
        # Validate at the handoff to AgentSession, after the decoder and SDK stream queues.
        while True:
            event = await super().__anext__()
            if self._stt.sealed:
                continue
            if event.type not in (stt.SpeechEventType.INTERIM_TRANSCRIPT, stt.SpeechEventType.FINAL_TRANSCRIPT):
                return event
            generation = int(event.request_id)
            active = self._stt.speech_generation
            if generation != active:
                if event.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
                    self._stt.observe("stale_final_dropped", generation=generation, active_generation=active)
                continue
            if event.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
                self._stt._pending_commits.append((generation, event.alternatives[0].text))
                self._stt.observe("final_forwarded", generation=generation)
            return event

    async def _run(self):
        turn_decoder = self._stt.turn_decoder
        decoder = await asyncio.to_thread(turn_decoder or PadFinalizeDecoder, self._stt.recognizer)
        prior = ""
        preroll = deque()
        preroll_samples = 0
        async for item in self._input_ch:
            if isinstance(item, self._FlushSentinel):
                generation = self._flush_generations.popleft()
                preroll.clear()
                preroll_samples = 0
                speech = (not self._stt.sealed and generation > self._stt.finalized_generation
                          and decoder.accepted > 0)
                if speech:
                    self._stt.finalized_generation = generation
                self._stt.observe("flush", generation=generation,
                                  pad_samples=PAD_SAMPLES if speech and turn_decoder is None else 0)
                accepted_samples = decoder.accepted
                started = time.perf_counter()
                result = await asyncio.to_thread(decoder.finish, speech=speech)
                self._stt.observe("decoded", generation=generation, has_final=bool(result),
                                  decode_ms=(time.perf_counter() - started) * 1000,
                                  samples=accepted_samples, sample_rate=RATE)
                if speech and not result and not self._stt.sealed and generation == self._stt.speech_generation:
                    self._stt.observe("empty_utterance", generation=generation)
                prior = ""
                event_type = stt.SpeechEventType.FINAL_TRANSCRIPT
            else:
                generation = self._frame_generations.popleft()
                if self._stt.sealed:
                    continue
                pcm = np.frombuffer(item.data, dtype="<i2").astype(np.float32) / 32768
                if turn_decoder is not None:
                    decoder.push(pcm, speech=generation is not None)
                    continue
                if generation is None:
                    preroll.append(pcm)
                    preroll_samples += pcm.size
                    while preroll_samples > PREROLL_SAMPLES:
                        oldest = preroll.popleft()
                        discard = min(oldest.size, preroll_samples - PREROLL_SAMPLES)
                        preroll_samples -= discard
                        if discard < oldest.size:
                            preroll.appendleft(oldest[discard:].copy())
                    continue
                if not decoder.accepted:
                    # Give short words stable left context without feeding older microphone audio.
                    pcm = np.concatenate((_DECODER_START_PADDING, *preroll, pcm))
                    preroll.clear()
                    preroll_samples = 0
                result = await asyncio.to_thread(decoder.push, pcm)
                if (not result or result == prior or self._flush_generations
                        or generation != self._stt.speech_generation
                        or generation <= self._stt.finalized_generation):
                    continue
                prior = result
                event_type = stt.SpeechEventType.INTERIM_TRANSCRIPT
            if result and not self._stt.sealed:
                self._event_ch.send_nowait(stt.SpeechEvent(
                    type=event_type, request_id=str(generation), alternatives=[stt.SpeechData(language="vi", text=result)],
                ))
