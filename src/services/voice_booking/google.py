"""Cấu hình ADC và nhật ký usage riêng cho Google voice; không chứa nội dung nói."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import math
import os
import time
import uuid
import wave
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from src.services.voice_booking.contracts import ServiceError
from src.services.voice_booking.timing import span

ROOT = Path(__file__).resolve().parents[3]
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class GoogleVoiceSettings:
    project: str = ''
    quota_project: str = ''
    stt_location: str = 'asia-southeast1'
    stt_model: str = 'chirp_2'
    tts_voice: str = 'vi-VN-Chirp3-HD-Aoede'
    stt_timeout: float = 30
    tts_timeout: float = 30
    tts_sample_rate: int = 24000
    stt_limit_seconds: int = 600
    tts_limit_characters: int = 10000
    disable_tts_local_cap: bool = False
    disable_stt_local_cap: bool = False
    tts_streaming: bool = False

    def __post_init__(self):
        if not self.stt_location or '/' in self.stt_location or not self.stt_model or not self.tts_voice.startswith('vi-VN-'):
            raise ValueError('Google voice configuration không hợp lệ')
        if '/' in self.project or any(not math.isfinite(n) or n <= 0 for n in (self.stt_timeout, self.tts_timeout, self.stt_limit_seconds, self.tts_limit_characters)):
            raise ValueError('Google project/timeout/cap không hợp lệ')
        if self.tts_sample_rate not in (16000, 24000, 48000):
            raise ValueError('TTS sample rate cần 16000/24000/48000 Hz')
        if self.tts_streaming and self.tts_voice != 'vi-VN-Chirp3-HD-Aoede':
            raise ValueError('Streaming TTS requires vi-VN-Chirp3-HD-Aoede')

    @classmethod
    def from_env(cls, setting):
        defaults = cls()

        def cap_disabled(name):
            value = setting(name) or ''
            if value not in {'', '0', '1'}:
                raise ValueError(f'{name} phải là 0 hoặc 1')
            return value == '1'

        return cls(project=setting('GOOGLE_CLOUD_PROJECT'), quota_project=setting('GOOGLE_CLOUD_QUOTA_PROJECT'),
                   stt_location=setting('GOOGLE_STT_LOCATION') or defaults.stt_location,
                   stt_model=setting('GOOGLE_STT_MODEL') or defaults.stt_model,
                   tts_voice=setting('GOOGLE_TTS_VOICE') or defaults.tts_voice,
                   stt_timeout=float(setting('GOOGLE_STT_TIMEOUT_SECONDS') or defaults.stt_timeout),
                   tts_timeout=float(setting('GOOGLE_TTS_TIMEOUT_SECONDS') or defaults.tts_timeout),
                   tts_sample_rate=int(setting('GOOGLE_TTS_SAMPLE_RATE_HZ') or defaults.tts_sample_rate),
                   stt_limit_seconds=int(setting('GOOGLE_STT_LIMIT_SECONDS') or defaults.stt_limit_seconds),
                   tts_limit_characters=int(setting('GOOGLE_TTS_LIMIT_CHARACTERS') or defaults.tts_limit_characters),
                   disable_tts_local_cap=cap_disabled('GOOGLE_TTS_DISABLE_LOCAL_CAP'),
                   disable_stt_local_cap=cap_disabled('GOOGLE_STT_DISABLE_LOCAL_CAP'),
                   tts_streaming=cap_disabled('GOOGLE_TTS_STREAMING'))


def create_google_client(service, settings):
    """ADC chuẩn: gcloud local, workload identity hoặc attached service account."""
    with span('google.auth_sdk_import'):
        import google.auth
    with span('google.adc'):
        credentials, detected_project = google.auth.default(
            scopes=['https://www.googleapis.com/auth/cloud-platform'], quota_project_id=settings.quota_project or None)
    project = settings.project or detected_project
    if service == 'stt':
        if not project:
            raise ValueError('Cần GOOGLE_CLOUD_PROJECT hoặc project từ ADC')
        with span('google.stt.sdk_import'):
            from google.api_core.client_options import ClientOptions
            from google.cloud import speech_v2

        host = ('speech.googleapis.com' if settings.stt_location == 'global' else settings.stt_location+'-speech.googleapis.com')
        with span('google.stt.grpc_client'):
            client = speech_v2.SpeechClient(
                credentials=credentials, client_options=ClientOptions(api_endpoint=host), transport='grpc',
            )
    else:
        with span('google.tts.sdk_import'):
            from google.cloud import texttospeech
        with span('google.tts.grpc_client'):
            client = texttospeech.TextToSpeechClient(credentials=credentials, transport='grpc')
    return client, project


class GoogleVoiceAdapter:
    """Keep one reusable gRPC client for warmup and real turns."""

    def __init__(self, service, settings, usage, *, client=None):
        self._service = service
        self._client_lock = Lock()
        self._closed = False
        self.settings, self.usage, self.client = settings, usage, client
        self.project = settings.project

    def _get_client(self):
        with span(f'google.{self._service}.client'):
            with self._client_lock:
                if self._closed:
                    raise ServiceError(self._service.upper(), 'connection')
                if self.client is None:
                    self.client, self.project = create_google_client(self._service, self.settings)
                return self.client, self.project

    async def warmup(self):
        """Load credentials and construct the client without invoking inference."""
        try:
            with span(f'google.{self._service}.warmup'):
                await asyncio.to_thread(self._get_client)
        except Exception:
            LOG.warning('google_voice_warmup_failed service=%s', self._service)

    def _discard_client(self, failed_client):
        # A late failure must never discard a replacement created by a later turn.
        with self._client_lock:
            if self.client is not failed_client:
                return
            self.client = None
        failed_client.transport.close()

    def close(self):
        """Close the current transport after the host and warmup finish."""
        with self._client_lock:
            self._closed = True
            client, self.client = self.client, None
        if client is not None:
            client.transport.close()


def google_error(exc):
    from google.api_core import exceptions
    from google.auth.exceptions import DefaultCredentialsError, RefreshError, TransportError

    if isinstance(exc, (DefaultCredentialsError, RefreshError, exceptions.Unauthenticated, exceptions.PermissionDenied)):
        return 'authentication', False
    if isinstance(exc, exceptions.ResourceExhausted):
        return 'quota', False
    if isinstance(exc, exceptions.DeadlineExceeded):
        return 'timeout', True
    if isinstance(exc, (exceptions.ServiceUnavailable, TransportError)):
        return 'connection', True
    return 'provider_error', isinstance(exc, exceptions.GoogleAPICallError)


def google_error_details(exc):
    """Chỉ mã lỗi hữu hạn; không log message, metadata, token hoặc request."""
    reasons = {'SERVICE_DISABLED', 'BILLING_DISABLED', 'ACCESS_TOKEN_EXPIRED',
               'ACCESS_TOKEN_SCOPE_INSUFFICIENT', 'ACCESS_TOKEN_TYPE_UNSUPPORTED',
               'USER_PROJECT_DENIED', 'CREDENTIALS_MISSING', 'CONSUMER_SUSPENDED',
               'RATE_LIMIT_EXCEEDED', 'RESOURCE_QUOTA_EXCEEDED', 'SECURITY_POLICY_VIOLATED'}
    types = {'Unauthenticated', 'PermissionDenied', 'ResourceExhausted', 'DeadlineExceeded',
             'ServiceUnavailable', 'InvalidArgument', 'InternalServerError', 'RefreshError',
             'DefaultCredentialsError', 'TransportError'}
    reason, status = getattr(exc, 'reason', None), getattr(exc, 'code', None)
    return dict(provider_error_type=type(exc).__name__ if type(exc).__name__ in types else 'other',
                provider_reason=reason if isinstance(reason, str) and reason in reasons else None,
                provider_http_status=int(status) if isinstance(status, int) and 100 <= status <= 599 else None)


def wav_duration(data, *, sample_rate=None, max_seconds=60):
    if not isinstance(data, bytes) or len(data) > 6*1024*1024:
        raise ValueError('invalid_wav')
    with wave.open(io.BytesIO(data), 'rb') as source:
        frames, rate = source.getnframes(), source.getframerate()
        if (source.getnchannels(), source.getsampwidth(), source.getcomptype()) != (1, 2, 'NONE'):
            raise ValueError('invalid_wav')
        if rate <= 0 or sample_rate is not None and rate != sample_rate or not 0 < frames <= max_seconds*rate:
            raise ValueError('invalid_wav')
        if len(source.readframes(frames)) != frames*2:
            raise ValueError('truncated_wav')
        return frames/rate


class GoogleVoiceUsage:
    """Reserve trước RPC, không hoàn lại khi lỗi; usage không phải hóa đơn USD."""
    def __init__(self, path=ROOT/'.venv/voice-booking/google-usage.jsonl', *, stt_seconds=600, tts_characters=10000,
                 disable_tts_local_cap=False, disable_stt_local_cap=False):
        self.path = Path(path)
        self.limits = dict(stt=stt_seconds, tts=tts_characters)
        self._disabled_local_caps = dict(stt=disable_stt_local_cap, tts=disable_tts_local_cap)

    @staticmethod
    def _append(path, row):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(dict(at_utc=datetime.now(UTC).isoformat(), **row), ensure_ascii=False)+'\n')
            stream.flush()
            os.fsync(stream.fileno())

    def reserve(self, service, units, model):
        from src.services.voice_booking.support import ledger_lock

        reserved = math.ceil(units)
        with ledger_lock(self.path) as path:
            try:
                rows = [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
                if any(not isinstance(r, dict) or r.get('service') not in self.limits
                       or r.get('status') not in ('reserved', 'success', 'error')
                       or r.get('status') == 'reserved' and (type(r.get('reserved_units')) is not int or r['reserved_units'] <= 0)
                       for r in rows):
                    raise ValueError()
                used = sum(r['reserved_units'] for r in rows if r['service'] == service and r['status'] == 'reserved')
            except (ValueError, KeyError, TypeError):
                raise ServiceError(service.upper(), 'invalid_ledger') from None
            enforce_cap = not self._disabled_local_caps[service]
            if reserved <= 0 or (enforce_cap and used + reserved > self.limits[service]):
                raise ServiceError(service.upper(), 'quota')
            ticket = dict(attempt_id=uuid.uuid4().hex, service=service, provider='google', model=model)
            self._append(path, dict(ticket, status='reserved', reserved_units=reserved,
                                   unit='audio_seconds' if service == 'stt' else 'characters', requested_units=units))
        return ticket

    def finish(self, ticket, started, *, code=None, **usage):
        from src.services.voice_booking.support import ledger_lock

        row = dict(ticket, status='error' if code else 'success', code=code,
                   latency_ms=(time.perf_counter()-started)*1000, **usage)
        try:
            with ledger_lock(self.path) as path:
                self._append(path, row)
        except (OSError, RuntimeError):
            # RPC đã chạy: không biến log failure thành yêu cầu gửi lại có thể tính phí.
            LOG.error('google_voice_usage_write_failed service=%s', ticket['service'])
        LOG.info('google_voice %s', json.dumps(row))
