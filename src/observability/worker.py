"""LiveKit worker telemetry on the existing OTel SDK and OTLP relay.

Disabled unless ``GSM_LIVEKIT_OTEL=1``. Nothing at all (metadata included) is recorded for an RTC session
without the API's confirmed per-session grant. Events are metadata (ids, generations, durations, enums,
counts) through a per-event allowlist; transcript text additionally needs ``GSM_LIVEKIT_SEMANTIC_CONTENT=1``
**and** a per-session grant that the API confirms (a process flag alone is never enough). The raw
worker JSONL is untouched and is never read by this module. The worker holds no API signing key, so it
correlates through ids it already has (call, RTC session, speech generation, response, TTS request) and
the API's explicit ``session.link`` / ``turn.link`` records. Every failure is swallowed.
"""

import asyncio
import logging
import math
import os
import re
import time
from pathlib import Path

from src.observability import native, semantic
from src.observability.events import Spool
from src.observability.exporter import build_exporter, validate_endpoint

_LOG = logging.getLogger(__name__)
_REFRESH_SECONDS = 2       # a revoked session keeps text for at most this poll plus the cache below
_CACHE_SECONDS = 4
_ID = frozenset({'generation', 'active_generation', 'audio_epoch', 'context_revision', 'frames', 'chunks',
                 'pcm_bytes', 'request_id', 'response_id', 'turn_id', 'purpose', 'label', 'streaming',
                 'interrupted', 'playback_seconds', 'ack_required', 'booking_finished', 'graph_ms', 'code',
                 'last_pcm_epoch_ms', 'epoch_ms'})
WORKER_EVENTS: dict[str, frozenset] = {
    'config': frozenset({'endpointing', 'interruption', 'input_frame_ms', 'vad_min_silence', 'vad_min_speech',
                         'vad_activation_threshold'}),
    'vad_start': _ID, 'vad_end': _ID, 'interim': _ID | {'text', 'text_len'}, 'final': _ID | {'text', 'text_len'},
    'flush_queued': _ID, 'final_forwarded': _ID, 'stale_final_dropped': _ID, 'commit': _ID, 'decoded': _ID,
    'native_greeting': _ID, 'native_greeting_done': _ID, 'native_graph_submit': _ID,
    'native_graph_result': _ID, 'native_reply_started': _ID, 'native_reply_suppressed': _ID,
    'native_reply_finished': _ID, 'native_booking_sent': _ID,
    'native_dialogue_closed': frozenset({'close_code', 'close_reason', 'code', 'reason', 'closed', 'reader_error'}),
    'tts_request': _ID, 'tts_first_pcm': _ID, 'tts_synthesis_done': _ID, 'tts_error': _ID, 'tts_cancelled': _ID,
    'tts_playout': _ID, 'tts_response': _ID, 'tts_response_done': _ID,
    'resources': frozenset({'peak_rss_bytes', 'cpu_seconds', 'wall_seconds', 'logical_cpus'}),
    'state': frozenset({'source', 'value'}),
    # Aggregated numeric microphone-ingress window (no audio, no text, no identifiers beyond the scope's refs).
    'mic_ingress': frozenset({'frames', 'samples', 'sample_rate', 'rms_micro', 'peak_milli', 'gaps', 'max_gap_ms',
                              'interval_ms', 'mono_ms', 'generation'}),
}
_TEXT_EVENTS = frozenset({'interim', 'final'})
_state: 'WorkerTelemetry | OperationalWorker | None | bool' = False

_DURATION = {'elapsed_ms', 'decode_ms', 'latency_ms', 'duration_ms', 'audio_ms', 'cpu_seconds',
             'wall_seconds', 'playback_seconds', 'interval_ms', 'max_gap_ms'}
_COUNT = {'generation', 'active_generation', 'audio_epoch', 'context_revision', 'frames', 'chunks',
          'samples', 'sample_rate', 'gaps', 'pcm_bytes', 'characters', 'rss_bytes', 'peak_rss_bytes', 'logical_cpus'}
_FLAGS = {'streaming', 'interrupted', 'ack_required', 'booking_finished', 'cleanup_failed', 'has_final'}
_STAGES = {
    'room_connected', 'microphone_subscribed', 'roomio_ready', 'authority_lost', 'job_closed', 'session_failed',
    'vad_start', 'vad_end', 'commit', 'final_forwarded', 'stale_final_dropped', 'decoded',
    'flush_queued', 'empty_utterance', 'unexpected_commit', 'mic_ingress',
    'native_greeting', 'native_greeting_done', 'native_graph_submit', 'native_graph_result',
    'native_reply_started', 'native_reply_suppressed', 'native_reply_finished', 'native_dialogue_closed',
    'native_booking_sent', 'interrupt_auto', 'interrupt_manual', 'stale_control_dropped',
    'tts_request', 'tts_first_pcm', 'tts_synthesis_done', 'tts_error', 'tts_cancelled', 'resources',
}
_TTS_CODES = {'authentication', 'connection', 'invalid_audio', 'invalid_text', 'local_quota',
              'provider_error', 'provider_quota', 'timeout', 'unknown'}
_TIMED_SPANS = {
    'room_connected': ('worker.room.connect', 'elapsed_ms'),
    'decoded': ('worker.stt.decode', 'decode_ms'),
    'native_graph_result': ('worker.graph.roundtrip', 'elapsed_ms'),
    'tts_synthesis_done': ('worker.tts.synthesis', 'elapsed_ms'),
    'tts_error': ('worker.tts.synthesis', 'elapsed_ms'),
    'native_reply_finished': ('worker.playout_and_report', 'elapsed_ms'),
}


class OperationalWorker:
    """Metadata from already-authorized worker jobs, with no QA content path."""

    qa_grants = False

    def __init__(self, sink, tracer, provider, key, release, profile, project):
        self.channel, self.tracer, self.provider = sink, tracer, provider
        self.key, self.release, self.profile, self.project = key, release, profile, project

    def granted(self, session_id) -> bool:
        return native.reference(self.key, 'rtc', session_id) is not None

    def emit(self, scope, event, fields):
        ref = native.reference(self.key, 'rtc', scope.session_id)
        if event not in _STAGES or ref is None:
            return
        item = {'schema': 1, 'event': 'worker.' + event, 'rtc_ref': ref, 'release_sha': self.release,
                'environment': 'pilot', 'release_profile': self.profile, 'time_ms': time.time_ns() // 1_000_000}
        for key in _COUNT:
            value = fields.get(key)
            if type(value) is int and 0 <= value <= 2**40:
                item[key] = value
        for key in _DURATION:
            value = fields.get(key)
            if type(value) in {int, float} and 0 <= value <= 3_600_000 and math.isfinite(value):
                item[key] = value
        for key in _FLAGS:
            if type(value := fields.get(key)) is bool:
                item[key] = value
        for key in ('response', 'request', 'turn'):
            if value := native.reference(self.key, key, fields.get(key + '_id')):
                item['native_' + key + '_ref'] = value
        if event == 'tts_error':
            code = fields.get('code')
            item['code'] = code if isinstance(code, str) and code in _TTS_CODES else 'unknown'
        attributes = {f'gsm.{k}': v for k, v in item.items() if k.endswith('_ref')
                      or k in _COUNT | _DURATION | _FLAGS | {'code'}}
        from opentelemetry.context import Context
        from opentelemetry.trace import Link, Status, StatusCode, get_current_span
        from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

        parent = fields.get('trace_link')
        context = Context()
        links = ()
        if isinstance(parent, str) and len(parent) == 55:
            linked = get_current_span(TraceContextTextMapPropagator().extract({'traceparent': parent},
                                                                             context=Context())).get_span_context()
            if linked.is_valid:
                if event == 'native_graph_result':
                    links = (Link(linked),)  # round trip began before the API graph root
                else:
                    context = TraceContextTextMapPropagator().extract({'traceparent': parent}, context=context)
        name, duration_key = _TIMED_SPANS.get(event, ('worker.' + event, ''))
        end = time.time_ns()
        start = end - round(item.get(duration_key, 0) * 1_000_000)
        span = self.tracer.start_span(name, context=context, attributes=attributes, links=links, start_time=start)
        try:
            if event in {'tts_error', 'session_failed', 'authority_lost'}:
                span.set_status(Status(StatusCode.ERROR))
            item.update(native.cloud_trace_fields(self.project, span.get_span_context()))
            self.channel.write(item)
        finally:
            span.end(end_time=end)


class WorkerTelemetry:
    qa_grants = True

    def __init__(self, channel: semantic.Channel, tracer, provider):
        self.channel = channel
        self.tracer = tracer
        self.provider = provider
        self.grant_until: dict[str, float] = {}        # per RTC session: one worker process may serve several

    def granted(self, session_id) -> bool:
        """A record of any kind (metadata included) needs this exact session's live, confirmed grant."""
        return time.monotonic() < self.grant_until.get(str(session_id), 0.0)

    def content_allowed(self, session_id) -> bool:
        return os.environ.get('GSM_LIVEKIT_SEMANTIC_CONTENT') == '1' and self.granted(session_id)

    def emit(self, scope, event: str, fields: dict):
        if not self.granted(getattr(scope, 'session_id', '')):
            return                                  # no grant (yet, any more, or never): zero records, not even metadata
        allowed = WORKER_EVENTS.get(event)
        if allowed is None:
            self.channel.bump('dropped_unknown')
            return
        fields = dict(fields)
        text = fields.get('text')
        if event in _TEXT_EVENTS and isinstance(text, str):
            fields['text_len'] = len(text)        # length only: an unkeyed hash of short text is guessable
            if not self.content_allowed(getattr(scope, 'session_id', '')):
                fields.pop('text', None)
        else:
            fields.pop('text', None)
        ids = (getattr(scope, 'call_session_id', None), None, None)
        extra = {'rtc_session_id': str(getattr(scope, 'session_id', '')) or None}
        attrs = {'gsm.worker.event': event}
        for key in ('generation', 'audio_epoch'):
            if isinstance(fields.get(key), int) and not isinstance(fields.get(key), bool):
                attrs[f'gsm.{key}'] = fields[key]
        with self.tracer.start_as_current_span(f'worker.{event}', attributes=attrs):
            semantic.write(self.channel, event, allowed, fields, ids=ids, extra=extra)

    async def grant_loop(self, client, backend_url, token, call_id, session_id):
        """Poll the API for this exact session's content grant; failure simply withholds content."""
        url = f'{backend_url}/api/v1/internal/voice/livekit/{call_id}/semantic-grant'
        key = str(session_id)
        try:
            while True:
                try:
                    asked = time.monotonic()      # the API decided no earlier than this: the permission dates from here
                    async with client.get(url, params={'session_id': key},
                                          headers={'X-LiveKit-Worker-Token': token}, timeout=3) as response:
                        body = await response.json() if response.status == 200 else {}
                    self.grant_until[key] = (asked + _CACHE_SECONDS) if body.get('content') is True else 0.0
                except asyncio.CancelledError:
                    raise
                except Exception:
                    self.grant_until[key] = 0.0
                await asyncio.sleep(_REFRESH_SECONDS)
        finally:
            self.grant_until.pop(key, None)             # the session is over (or the loop was cancelled)


def retention_seconds() -> int:
    """GSM_OBS_SEMANTIC_RETENTION_HOURS: 1-168, default 24; anything else disables worker telemetry."""
    raw = os.environ.get('GSM_OBS_SEMANTIC_RETENTION_HOURS', '24').strip()
    if not re.fullmatch(r'[0-9]{1,3}', raw) or not 1 <= int(raw) <= 168:
        raise ValueError('invalid semantic retention')
    return int(raw) * 3600


def _build():
    profile = os.environ.get('GSM_NATIVE_RELEASE_ENVIRONMENT')
    operational = profile in {'production', 'staging'}
    if os.environ.get('GSM_LIVEKIT_OTEL') != '1' or (
        not operational and os.environ.get('GSM_LIVEKIT_WORKER_QA') != 'isolated-voice'
    ):
        return None
    try:
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import ALWAYS_ON, ParentBased, TraceIdRatioBased

        release = os.environ.get('GSM_RELEASE_SHA', '').strip().lower()
        endpoint = os.environ['GSM_OBS_OTLP_ENDPOINT']
        directory = Path(os.environ['GSM_OBS_SPOOL_DIRECTORY'])
        if not re.fullmatch(r'[0-9a-f]{40}', release):
            raise ValueError('release identity unavailable')
        validate_endpoint(endpoint, production=operational)
        project = os.environ.get('GSM_OBS_GCP_PROJECT', '')
        key = native.correlation_key() if operational else None
        rate = float(os.environ.get('GSM_OBS_SAMPLING_RATE', '0.1'))
        if operational and (key is None or not 0 <= rate <= .25):
            raise ValueError('invalid worker operational observability configuration')
        provider = TracerProvider(sampler=ParentBased(TraceIdRatioBased(rate)) if operational else ALWAYS_ON,
                                  shutdown_on_exit=False,
                                  resource=Resource({'service.name': 'gsm08-livekit-worker', 'service.version': release}))
        provider.add_span_processor(BatchSpanProcessor(build_exporter(endpoint), max_queue_size=256,
                                                       max_export_batch_size=64))
        if operational:
            sink = Spool(directory, channel='worker-operational', max_pending=256)
            return OperationalWorker(sink, provider.get_tracer('gsm08-worker'), provider, key, release,
                                     profile, project)
        sink = Spool(directory, channel='worker-semantic', max_bytes=64 * 1024 * 1024, max_pending=512,
                     max_record_bytes=semantic.MAX_RECORD_BYTES, ensure_ascii=False, create=True,
                     retention_seconds=retention_seconds())
        channel = semantic.Channel(sink, producer='worker', release=release, environment='qa',
                                   gcp_project=os.environ.get('GSM_OBS_GCP_PROJECT', ''))
        return WorkerTelemetry(channel, provider.get_tracer('gsm08-worker'), provider)
    except Exception:
        _LOG.warning('gsm_worker_telemetry_unavailable')
        return None


def get() -> WorkerTelemetry | OperationalWorker | None:
    global _state
    if _state is False:
        _state = _build()
    return _state or None


def observe(scope, event: str, fields: dict):
    """Called from the worker's existing trace point; metadata only, never raises."""
    try:
        telemetry = get()
        if telemetry is not None:
            telemetry.emit(scope, event, fields)
    except Exception:
        pass


async def flush_operational():
    """Give short-lived job processes a bounded chance to deliver their final records."""
    current = _state
    if not isinstance(current, OperationalWorker):
        return
    try:
        stats = current.channel.stats()
        current.channel.write({'schema': 1, 'event': 'worker.telemetry.health', 'time_ms': time.time_ns() // 1_000_000,
                               'release_sha': current.release, 'environment': 'pilot',
                               'release_profile': current.profile, **stats})
        await asyncio.wait_for(asyncio.to_thread(current.channel.flush, .25), .35)
        await asyncio.wait_for(asyncio.to_thread(current.provider.force_flush, timeout_millis=500), .6)
    except Exception:
        pass


def reset_for_tests():
    global _state
    current, _state = _state, False
    if current:
        current.channel.close()
        try:
            current.provider.shutdown()
        except Exception:
            pass
