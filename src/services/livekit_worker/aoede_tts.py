"""Expose the existing Google voice adapter as a native LiveKit TTS."""
from __future__ import annotations

import asyncio
import time
import wave
from contextlib import aclosing
from dataclasses import replace
from functools import partial
from importlib import import_module
from uuid import uuid4

from livekit.agents import APIError, tts
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS

from src.services.voice_booking.contracts import ServiceError
from src.services.voice_booking.voice_pcm import RATE, wav_to_pcm


class AoedeTTS(tts.TTS):
    def __init__(self, provider, observe, *, response_context=None, opening_audio=None):
        super().__init__(capabilities=tts.TTSCapabilities(streaming=provider.streaming_enabled),
                         sample_rate=RATE, num_channels=1)
        self.voice = provider
        self.observe = observe
        self.response_context = response_context
        self.opening_audio = opening_audio

    @property
    def model(self):
        return "vi-VN-Chirp3-HD-Aoede"

    @property
    def provider(self):
        return "google"

    def synthesize(self, text, *, conn_options=DEFAULT_API_CONNECT_OPTIONS):
        return _AoedeUnary(tts=self, input_text=text, conn_options=replace(conn_options, max_retry=0))

    def stream(self, *, conn_options=DEFAULT_API_CONNECT_OPTIONS):
        return _AoedeStream(tts=self, conn_options=replace(conn_options, max_retry=0))

    async def prepare(self):
        await asyncio.to_thread(import_module, "av")
        await self.voice.warmup()

    async def aclose(self):
        await asyncio.to_thread(self.voice.close)


class _AoedeUnary(tts.ChunkedStream):
    async def _run(self, output_emitter):
        await _emit(self._tts, self._input_text, output_emitter, streaming=False)


class _AoedeStream(tts.SynthesizeStream):
    async def _run(self, output_emitter):
        pieces = []
        async for event in self._input_ch:
            if isinstance(event, self._FlushSentinel):
                if pieces:
                    break
            else:
                pieces.append(event)
        text = "".join(pieces)
        if text.strip():
            self._mark_started()
            await _emit(self._tts, text, output_emitter, streaming=True)
        else:
            output_emitter.initialize(request_id=uuid4().hex, sample_rate=RATE, num_channels=1,
                                      mime_type="audio/pcm", frame_size_ms=20, stream=True)


async def _emit(adapter, text, output, *, streaming):
    context = adapter.response_context() if adapter.response_context else {}
    observe = partial(adapter.observe, **context)
    started = time.perf_counter()
    request_id = uuid4().hex
    output.initialize(request_id=request_id, sample_rate=RATE, num_channels=1,
                      mime_type="audio/pcm", frame_size_ms=20, stream=streaming)
    if streaming:
        output.start_segment(segment_id=request_id)
    observe("tts_request", request_id=request_id, streaming=streaming, characters=len(text))
    chunks = total = 0
    last_pcm = None
    try:
        if streaming:
            source = adapter.voice.stream_pcm
            audio = adapter.opening_audio.stream(text, source) if adapter.opening_audio else source(text)
            async with aclosing(audio) as stream:
                async for pcm in stream:
                    last_pcm = time.time_ns() // 1_000_000
                    if chunks == 0:
                        observe("tts_first_pcm", request_id=request_id, elapsed_ms=(time.perf_counter() - started) * 1000)
                    chunks += 1
                    total += len(pcm)
                    output.push(pcm)
        else:
            synthesize = getattr(adapter.voice, 'synthesize_static', adapter.voice.synthesize)
            reply = await synthesize(text)
            pcm = await asyncio.to_thread(wav_to_pcm, reply.data)
            last_pcm = time.time_ns() // 1_000_000
            observe("tts_first_pcm", request_id=request_id, elapsed_ms=(time.perf_counter() - started) * 1000)
            chunks, total = 1, len(pcm)
            output.push(pcm)
        if streaming:
            output.end_segment()
        observe("tts_synthesis_done", request_id=request_id, chunks=chunks, pcm_bytes=total,
                elapsed_ms=(time.perf_counter() - started) * 1000, last_pcm_epoch_ms=last_pcm)
    except asyncio.CancelledError:
        observe("tts_cancelled", request_id=request_id, chunks=chunks)
        raise
    except (ServiceError, wave.Error, ValueError, EOFError) as error:
        code = error.code if isinstance(error, ServiceError) else "invalid_audio"
        observe("tts_error", request_id=request_id, code=code, chunks=chunks,
                elapsed_ms=(time.perf_counter() - started) * 1000)
        raise APIError(f"Aoede TTS: {code}", retryable=False) from None
