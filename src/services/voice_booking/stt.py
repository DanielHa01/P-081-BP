"""Google STT V2 và chuẩn hóa audio/VAD cho booking."""
from __future__ import annotations

import asyncio
import io
import time
import wave

import numpy as np

from src.services.voice_booking.audio import SYNC_STT_SECONDS
from src.services.voice_booking.contracts import AudioInput, ServiceError, SttError, SttResult
from src.services.voice_booking.google import GoogleVoiceAdapter, google_error, google_error_details, wav_duration
from src.services.voice_booking.timing import span


class GoogleCloudSttAdapter(GoogleVoiceAdapter):
    """Speech-to-Text V2 synchronous, ADC; giữ nguyên AudioInput/SttResult."""
    provider = 'google'

    def __init__(self, settings, usage, *, client=None):
        super().__init__('stt', settings, usage, client=client)

    async def transcribe(self, audio: AudioInput) -> SttResult:
        return await asyncio.to_thread(self._transcribe, audio)

    def _transcribe(self, audio):
        started = time.perf_counter()
        try:
            duration = wav_duration(audio.wav, sample_rate=16000, max_seconds=SYNC_STT_SECONDS)
        except (wave.Error, EOFError, ValueError, AttributeError, TypeError):
            raise SttError('invalid_audio') from None
        try:
            client, project = self._get_client()
            with span('google.stt.request_sdk_import'):
                from google.cloud import speech_v2
                from google.protobuf.field_mask_pb2 import FieldMask
            request = speech_v2.RecognizeRequest(
                recognizer=f'projects/{project}/locations/{self.settings.stt_location}/recognizers/_',
                config=speech_v2.RecognitionConfig(auto_decoding_config=speech_v2.AutoDetectDecodingConfig(),
                    language_codes=['vi-VN'], model=self.settings.stt_model,
                    features=speech_v2.RecognitionFeatures(enable_automatic_punctuation=True)),
                config_mask=FieldMask(paths=['*']), content=audio.wav)
            with span('google.stt.reserve'):
                ticket = self.usage.reserve('stt', duration, self.settings.stt_model)
        except Exception as exc:
            if isinstance(exc, SttError):
                raise
            code, unknown = (exc.code, exc.outcome_unknown) if hasattr(exc, 'service') else google_error(exc)
            if isinstance(exc, ServiceError) and code == 'quota':
                code = 'local_quota'
            raise SttError(code, outcome_unknown=unknown) from None
        try:
            with span('google.stt.rpc'):
                response = client.recognize(request=request, retry=None, timeout=self.settings.stt_timeout)
            transcript = ' '.join(r.alternatives[0].transcript.strip() for r in response.results if r.alternatives).strip()
            billed = response.metadata.total_billed_duration
            self.usage.finish(ticket, started, billed_audio_seconds=billed.total_seconds() if billed else None)
            return SttResult(transcript, 'vi-VN', duration, (time.perf_counter()-started)*1000, 'google', self.settings.stt_model)
        except Exception as exc:
            code, unknown = google_error(exc)
            self.usage.finish(ticket, started, code=code, outcome_unknown=unknown, **google_error_details(exc))
            if code in {'authentication', 'connection', 'timeout'}:
                try:
                    self._discard_client(client)
                except Exception:
                    pass
            raise SttError(code, outcome_unknown=unknown) from None


def normalize_audio(payload: bytes, *, use_vad=False):
    """Decode/VAD ở boundary dùng chung, không gọi provider hay lưu audio lâu dài."""
    import tempfile
    from pathlib import Path

    from faster_whisper.audio import decode_audio

    with tempfile.TemporaryDirectory(prefix='booking-audio-') as folder:
        path = Path(folder)/'input.audio'
        path.write_bytes(payload)
        samples = decode_audio(str(path), sampling_rate=16000)
    if not 0 < len(samples) <= 480000 or not np.isfinite(samples).all():
        raise SttError('invalid_audio')
    diagnostic = dict(input_duration_s=len(samples)/16000, vad_enabled=use_vad, vad_compute_ms=0)
    if use_vad:
        from src.services.voice_booking.audio import SileroStream
        detector = SileroStream()
        detector.feed(samples)
        segments = detector.flush()
        diagnostic['vad_compute_ms'] = detector.compute_ms
        # Union padded spans để không lặp audio ở ranh giới.
        merged = []
        for item in segments:
            start, end = max(0, item['start']), min(len(samples), item['end'])
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(end, merged[-1][1])
            else:
                merged.append([start, end])
        if not merged:
            raise SttError('invalid_audio')
        samples = np.concatenate([samples[a:b] for a, b in merged])
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes((np.clip(samples, -1, 32767/32768)*32768).astype('<i2').tobytes())
    diagnostic['stt_audio_duration_s'] = len(samples)/16000
    return AudioInput(buffer.getvalue()), diagnostic
