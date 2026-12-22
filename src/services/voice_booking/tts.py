"""Google Cloud TTS qua ADC, WAV tương thích AudioReply/browser."""
from __future__ import annotations

import asyncio
import time
import wave
from contextlib import aclosing
from time import monotonic

from src.services.voice_booking.contracts import AudioReply, ServiceError
from src.services.voice_booking.google import GoogleVoiceAdapter, google_error, google_error_details, wav_duration
from src.services.voice_booking.gsm_turns import ROUTE_OPENINGS
from src.services.voice_booking.timing import span
from src.services.voice_booking.voice_pcm import MAX_TTS_SECONDS, RATE


def _valid_text(text):
    return isinstance(text, str) and bool(text.strip()) and len(text) <= 1500 and len(text.encode('utf-8')) <= 5000


def _cancel_open_stream(task):
    if not task.cancelled() and task.exception() is None:
        task.result().cancel()

_TTS_LANGUAGE = 'vi-VN'
_TTS_ENCODING = 'LINEAR16'
_STATIC_AUDIO_TTL_SECONDS = 24 * 60 * 60
_STATIC_AUDIO_MAX_ENTRIES = 2
_STATIC_AUDIO_MAX_BYTES = 512 * 1024


class OpeningPCMCache:
    """Cache complete, fixed opening PCM for one process-local voice configuration."""

    def __init__(self):
        self._audio: dict[str, tuple[bytes, ...]] = {}

    async def stream(self, text, source):
        if cached := self._audio.get(text):
            for chunk in cached:
                yield chunk
            return
        chunks = [] if text in ROUTE_OPENINGS.values() else None
        size = 0
        async with aclosing(source(text)) as audio:
            async for chunk in audio:
                if chunks is not None:
                    size += len(chunk)
                    if size <= _STATIC_AUDIO_MAX_BYTES:
                        chunks.append(chunk)
                    else:
                        chunks = None
                yield chunk
        if chunks:
            self._audio[text] = tuple(chunks)


class GoogleCloudTtsAdapter(GoogleVoiceAdapter):
    provider = 'google'

    def __init__(self, settings, usage, *, client=None, static_texts=()):
        super().__init__('tts', settings, usage, client=client)
        self.streaming_enabled = settings.tts_streaming
        self._static_texts = frozenset(static_texts)
        self._static_cache: dict[tuple[str, str, str, str, int], tuple[float, AudioReply]] = {}

    async def synthesize_static(self, text: str) -> AudioReply:
        if text not in self._static_texts:
            return await self.synthesize(text)

        # The Google voice ID identifies both the model family and the voice.
        key = (text, self.settings.tts_voice, _TTS_LANGUAGE, _TTS_ENCODING, self.settings.tts_sample_rate)
        try:
            cached = self._static_cache.get(key)
            if cached is not None and monotonic() < cached[0]:
                return cached[1]
        except Exception:
            # A cache failure must not affect the normal TTS path.
            pass

        audio = await self.synthesize(text)
        if len(audio.data) <= _STATIC_AUDIO_MAX_BYTES:
            try:
                if key not in self._static_cache and len(self._static_cache) >= _STATIC_AUDIO_MAX_ENTRIES:
                    self._static_cache.pop(next(iter(self._static_cache)))
                self._static_cache[key] = (monotonic() + _STATIC_AUDIO_TTL_SECONDS, audio)
            except Exception:
                pass
        return audio

    async def synthesize(self, text: str) -> AudioReply:
        return await asyncio.to_thread(self._synthesize, text)

    async def stream_pcm(self, text: str):
        """Yield 16 kHz mono PCM incrementally for the existing WebSocket player."""
        if not _valid_text(text):
            raise ServiceError('TTS', 'invalid_text')
        import av
        from google.cloud import texttospeech as tts

        rate = self.settings.tts_sample_rate
        voice = self.settings.tts_voice
        requests = iter((tts.StreamingSynthesizeRequest(streaming_config=tts.StreamingSynthesizeConfig(
            voice=tts.VoiceSelectionParams(language_code='vi-VN', name=voice),
            streaming_audio_config=tts.StreamingAudioConfig(audio_encoding=tts.AudioEncoding.PCM,
                                                            sample_rate_hertz=rate))),
            tts.StreamingSynthesizeRequest(input=tts.StreamingSynthesisInput(text=text))))
        started = time.perf_counter()
        first = ticket = call = None
        total = 0
        complete = False
        error_code = 'interrupted'
        details = {}
        try:
            client, _ = await asyncio.to_thread(self._get_client)
            ticket = await asyncio.to_thread(self.usage.reserve, 'tts', len(text), voice)
            opening = asyncio.create_task(asyncio.to_thread(
                client.streaming_synthesize, requests=requests, retry=None, timeout=self.settings.tts_timeout))
            try:
                call = await asyncio.shield(opening)
            except asyncio.CancelledError:
                opening.add_done_callback(_cancel_open_stream)
                raise
            resampler = av.AudioResampler(format='s16', layout='mono', rate=RATE) if rate != RATE else None
            pending = b''
            while (part := await asyncio.to_thread(next, call, None)) is not None:
                data = part.audio_content
                if not data:
                    continue
                if first is None:
                    first = time.perf_counter()
                    if data.startswith(b'RIFF'):
                        raise ServiceError('TTS', 'invalid_audio')
                total += len(data)
                if total > rate * 2 * MAX_TTS_SECONDS:
                    raise ServiceError('TTS', 'invalid_audio')
                pending += data
                aligned = len(pending) & ~1
                if not aligned:
                    continue
                pcm, pending = pending[:aligned], pending[aligned:]
                if resampler is None:
                    yield pcm
                    continue
                frame = av.AudioFrame(format='s16', layout='mono', samples=len(pcm) // 2)
                frame.sample_rate = rate
                frame.planes[0].update(pcm)
                for output in resampler.resample(frame):
                    yield bytes(output.planes[0])[:output.samples * 2]
            if not total or pending:
                raise ServiceError('TTS', 'invalid_audio')
            if resampler is not None:
                for output in resampler.resample(None):
                    yield bytes(output.planes[0])[:output.samples * 2]
            complete, error_code = True, None
        except ServiceError as exc:
            error_code = 'local_quota' if exc.code == 'quota' else exc.code
            raise ServiceError('TTS', error_code, outcome_unknown=exc.outcome_unknown) from None
        except av.FFmpegError:
            error_code = 'invalid_audio'
            raise ServiceError('TTS', error_code) from None
        except Exception as exc:
            code, unknown = google_error(exc)
            error_code = 'provider_quota' if code == 'quota' else code
            details = dict(outcome_unknown=unknown, **google_error_details(exc))
            raise ServiceError('TTS', error_code, outcome_unknown=unknown) from None
        finally:
            if call is not None and not complete:
                call.cancel()
            if ticket is not None:
                await asyncio.to_thread(self.usage.finish, ticket, started, code=error_code, mode='streaming',
                                        first_audio_ms=(first - started) * 1000 if first is not None else None,
                                        output_bytes=total, generated_audio_seconds=total / (rate * 2), **details)

    def _synthesize(self, text):
        if not _valid_text(text):
            raise ServiceError('TTS', 'invalid_text')
        started = time.perf_counter()
        try:
            client, _ = self._get_client()
            with span('google.tts.request_sdk_import'):
                from google.cloud import texttospeech
            request = texttospeech.SynthesizeSpeechRequest(
                input=texttospeech.SynthesisInput(text=text),
                voice=texttospeech.VoiceSelectionParams(language_code=_TTS_LANGUAGE, name=self.settings.tts_voice),
                audio_config=texttospeech.AudioConfig(audio_encoding=texttospeech.AudioEncoding[_TTS_ENCODING],
                                                     sample_rate_hertz=self.settings.tts_sample_rate))
            with span('google.tts.reserve'):
                ticket = self.usage.reserve('tts', len(text), self.settings.tts_voice)
        except ServiceError as exc:
            if exc.code == 'quota':
                raise ServiceError('TTS', 'local_quota') from None
            raise
        except Exception as exc:
            code, unknown = google_error(exc)
            raise ServiceError('TTS', code, outcome_unknown=unknown) from None
        try:
            with span('google.tts.rpc'):
                response = client.synthesize_speech(request=request, retry=None, timeout=self.settings.tts_timeout)
        except Exception as exc:
            code, unknown = google_error(exc)
            if code == 'quota':
                code = 'provider_quota'
            with span('google.tts.ledger_finish'):
                self.usage.finish(ticket, started, code=code, outcome_unknown=unknown, **google_error_details(exc))
            if code in {'authentication', 'connection', 'timeout'}:
                try:
                    self._discard_client(client)  # Chỉ bỏ client lỗi; không gửi lại request hiện tại.
                except Exception:
                    pass
            raise ServiceError('TTS', code, outcome_unknown=unknown) from None

        try:
            with span('google.tts.wav_validate'):
                data = response.audio_content
                duration = wav_duration(data)
        except (AttributeError, wave.Error, ValueError, EOFError):
            with span('google.tts.ledger_finish'):
                self.usage.finish(ticket, started, code='invalid_audio', outcome_unknown=False)
            raise ServiceError('TTS', 'invalid_audio') from None

        with span('google.tts.ledger_finish'):
            self.usage.finish(ticket, started, generated_audio_seconds=duration, output_bytes=len(data))
        return AudioReply(data)
