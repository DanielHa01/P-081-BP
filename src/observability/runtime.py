"""One isolated OTel provider and an explicit outbound telemetry vocabulary."""

import hmac
import logging
import os
import re
import time
from asyncio import CancelledError
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from itertools import count, islice
from pathlib import Path
from threading import Event, Lock, Thread
from uuid import UUID

from opentelemetry.context import Context, attach, detach
from opentelemetry.trace import (
    Link,
    NonRecordingSpan,
    Span,
    SpanContext,
    SpanKind,
    Status,
    StatusCode,
    Tracer,
    get_current_span,
    set_span_in_context,
)

from src.observability import native, semantic
from src.observability.events import Spool
from src.observability.exporter import build_exporter, validate_endpoint

_LOG = logging.getLogger(__name__)
_NODES = frozenset({'read_call', 'interpret', 'booking', 'history', 'handoff'})
_INTENTS = frozenset({'CONTINUE', 'BOOK', 'FARE', 'LOOKUP', 'REBOOK', 'HANDOFF', 'OTHER'})
_ACTIONS = frozenset({'CONTINUE', 'CONFIRM', 'REJECT', 'UNCLEAR'})
_PHASES = frozenset({
    'voice.stt', 'voice.graph', 'voice.tts', 'voice.final_journal', 'voice.state.before_graph',
    'voice.state.after_graph', 'voice.wav_to_pcm', 'google.stt.rpc', 'google.tts.rpc',
    'graph.db.confirm', 'graph.db.reconcile', 'graph.db.manual', 'graph.db.quote', 'graph.db.confirmation',
    'graph.db.screen_confirmation', 'graph.db.decline_booking', 'graph.db.presentation',
    'graph.map.search', 'graph.fare.estimate', 'voice.capture.start', 'voice.detector.load',
    'voice.playback.receipt', 'voice.playback.slot_prompt_ack',
    'deepseek.ledger', 'deepseek.request', 'deepseek.parse', 'deepseek.rpc', 'deepseek.response_envelope',
    'jev.ledger', 'jev.request', 'jev.parse', 'jev.rpc',
    'graph.map_judge.request', 'graph.map_judge.parse', 'vietmap.autocomplete', 'vietmap.place',
    'graph.address_resolution.pickup', 'graph.address_resolution.dropoff',
    'graph.address_resolution.parallel', 'graph.address_resolution.sequential', 'graph.address_resolution.results',
    'vietmap.autocomplete.cache.lookup', 'vietmap.place.cache.lookup',
    'vietmap.route', 'vietmap.reverse', 'graph.tools.bind', 'graph.route_slot_check',
    'graph.booking_verification', 'graph.route_verification',
    'graph.db.store_address_candidates', 'graph.db.discard_playback', 'voice.tts.queue',
    'graph.tool.read_call', 'graph.tool.search_address', 'graph.tool.set_booking_for', 'graph.tool.quote_ride',
    'graph.tool.prepare_summary', 'graph.tool.lookup_bookings', 'graph.tool.rebook_ride',
    'graph.tool.request_operator', 'graph.map.route', 'graph.db.tool_command', 'graph.db.tool_read',
})
_MARKERS = frozenset({'voice.first_chunk', 'voice.response.finished', 'voice.stt.no_usable_text',
                      'voice.playback.ack', 'voice.reply.suppressed', 'voice.response.scheduled',
                      'voice.response.failed', 'voice.response.cancelled', 'voice.playback.completed'})
_ROUTING_REASONS = frozenset({
    'explicit_handoff', 'unresolved_booking', 'booking_offer', 'history_intent', 'default_booking',
})
_PROVIDER_REQUESTS = {
    'deepseek': ('deepseek-flash', {'interpret', 'map_judge', 'consent_verifier'}),
    'jev': ('jev-1.14.0', {'map_judge', 'consent_verifier'}),
    'vietmap': (None, {'autocomplete', 'place', 'route', 'reverse'}),
}


@dataclass
class Telemetry:
    tracer: Tracer
    write: Callable[[dict], None]
    release: str
    key: bytes
    environment: str = 'test'
    health: '_HealthReporter | None' = None
    project: str = ''

    def reference(self, kind: str, value: UUID) -> str:
        return hmac.digest(self.key, kind.encode() + value.bytes, 'sha256').hex()[:32]


@dataclass
class _Turn:
    session: str
    turn: str
    epoch: int
    root: SpanContext
    started: float
    steps: count = field(default_factory=lambda: count(1))
    outcome: str = 'processing_finished'
    speech_end: int | None = None


@dataclass
class ResponseTrace:
    session: str
    response: str
    turn: _Turn | None
    span: SpanContext | None = None


def new_response_trace(call_id: UUID, response_id: UUID) -> ResponseTrace | None:
    current = _runtime
    if current is None:
        return None
    return ResponseTrace(current.reference('call', call_id), current.reference('response', response_id),
                         _turn.get())


def client_timing_enabled() -> bool:
    return _runtime is not None


def native_enabled() -> bool:
    return (_runtime is not None and os.getenv('GSM_NATIVE_RELEASE_ENVIRONMENT') in {'production', 'staging'}
            and native.correlation_key() is not None)


def native_trace_link(turn) -> str | None:
    """Serialize only an internal native dialogue trace link."""
    if not native_enabled() or turn is None or not turn.root.is_valid:
        return None
    root = turn.root
    return f'00-{root.trace_id:032x}-{root.span_id:016x}-{int(root.trace_flags):02x}'


_COMMAND_OUTCOMES = {
    ('call', 'allow_manual'), ('booking', 'confirm'), ('booking', 'reconcile'), ('route', 'confirm'),
    ('confirmation', 'decline'),
}
_REST_OUTCOMES = {
    'createHandoff', 'claimHandoff', 'withdrawHandoff', 'resolveHandoff', 'inviteHandoffVoice', 'answerHandoffVoice',
    'endCall', 'createBookingButton', 'createBookingVoice', 'createOperatorBooking', 'cancelBooking',
}


def business_command(entity, action, error):
    if (entity, action) in _COMMAND_OUTCOMES:
        fields = {'entity': entity, 'action': action, 'outcome': 'returned' if error is None else 'error'}
        _emit('voice.business_command', fields)
        add_safe_event('voice.business_command', fields)


def business_response(operation, status, envelope, call_id):
    """Record scoped REST outcomes after the application transaction returns."""
    if _runtime is None or operation not in _REST_OUTCOMES:
        return
    try:
        data = envelope.get('data') if isinstance(envelope, dict) else None
        value = data.get('call_session_id', call_id) if isinstance(data, dict) else call_id
        if value:
            _emit('voice.business_response', {'operation': operation, 'status': status,
                                             'session_ref': _runtime.reference('call', UUID(str(value)))})
    except Exception:
        pass


def native_event(stage, call_id, session_id, *, response_id=None, generation=None,
                 audio_epoch=None, revision=None, status=None, elapsed_ms=None, client=None):
    """Project trusted native lifecycle facts or the restricted, owner-validated browser schema."""
    if not native_enabled():
        return
    try:
        current = _runtime
        key = native.correlation_key()
        fields = {'stage': stage, 'session_ref': current.reference('call', call_id),
                  'rtc_ref': native.reference(key, 'rtc', session_id),
                  'release_profile': os.environ.get('GSM_NATIVE_RELEASE_ENVIRONMENT')}
        if response_id is not None:
            fields['response_ref'] = current.reference('response', response_id)
            fields['native_response_ref'] = native.reference(key, 'response', response_id)
        for name, value in (('generation', generation), ('audio_epoch', audio_epoch), ('revision', revision),
                            ('status', status), ('elapsed_ms', elapsed_ms)):
            if type(value) is int and 0 <= value <= 2**31 - 1:
                fields[name] = value
        if client is not None:
            fields.update(client.model_dump(exclude_none=True), clock='browser_monotonic')
        if _turn.get() is None:
            with _span('voice.native.' + stage, root=True, attributes={'gsm.native.stage': stage}):
                _emit('voice.native', fields)
        else:
            _emit('voice.native', fields)
            add_safe_event('voice.native.' + stage, fields)
    except Exception:
        pass


class _HealthReporter:
    def __init__(self, operational, diagnostic, release, environment):
        self.operational = operational
        self.diagnostic = diagnostic
        self.release = release
        self.environment = environment
        self._lock = Lock()
        self._ingress_dropped = 0
        self._last_dropped = 0
        self._stop = Event()
        self._worker = Thread(target=self._run, name='gsm-observability-health', daemon=True)

    def ingress_drop(self):
        with self._lock:
            self._ingress_dropped += 1

    def emit(self):
        stats = self.operational.stats()
        with self._lock:
            ingress = self._ingress_dropped
            records_dropped = stats['dropped'] - self._last_dropped
            self._last_dropped = stats['dropped']
        self.diagnostic.write({
            'schema': 1, 'event': 'telemetry.health', 'time_ms': time.time_ns() // 1_000_000,
            'release_sha': self.release, 'environment': self.environment,
            'records_dropped': records_dropped, 'records_dropped_total': stats['dropped'],
            'ingress_requests_dropped_total': ingress, 'queue_depth': stats['queue_depth'],
            'spool_rotated_bytes_total': stats['rotated_bytes'],
            **self._semantic(),
        })

    @staticmethod
    def _semantic():
        chan = semantic.channel()
        if chan is None:
            return {}
        try:
            return {f'semantic_{key}': value for key, value in chan.stats().items()}
        except Exception:
            return {}

    def _run(self):
        while not self._stop.is_set():
            self.emit()
            self._stop.wait(60)

    def start(self):
        self._worker.start()

    def close(self):
        self._stop.set()
        self._worker.join(timeout=.2)


_runtime: Telemetry | None = None
_turn: ContextVar[_Turn | None] = ContextVar('gsm_otel_turn', default=None)
_response: ContextVar[str | None] = ContextVar('gsm_otel_response', default=None)
_session: ContextVar[str | None] = ContextVar('gsm_otel_session', default=None)
_synthetic: ContextVar[bool] = ContextVar('gsm_otel_synthetic', default=False)


@contextmanager
def authenticated_call(call_id: UUID, marker: str, session_id: UUID | None = None):
    """A short-lived opt-in marker binds synthetic telemetry to one authenticated call.

    ``session_id`` additionally accepts a QA grant minted for exactly that call and RTC session.
    """
    current = _runtime
    synthetic = False
    if current is not None and len(marker) == 75:
        timestamp, _, signature = marker.partition('.')
        if re.fullmatch(r'[0-9]{10}', timestamp) and re.fullmatch(r'[0-9a-f]{64}', signature):
            expected = hmac.digest(
                current.key, b'synthetic:' + call_id.bytes + timestamp.encode(), 'sha256',
            ).hex()
            synthetic = abs(time.time() - int(timestamp)) <= 300 and hmac.compare_digest(signature, expected)
    grant = None
    chan = semantic.channel()
    if chan is not None:
        try:
            grant = chan.bind(call_id, marker, session_id)
        except Exception:
            grant = None
    token = _synthetic.set(synthetic or grant is not None)
    grant_token = semantic.set_grant(grant)
    try:
        yield
    finally:
        semantic.reset_grant(grant_token)
        _synthetic.reset(token)
        try:
            if chan is not None:
                chan.end(grant)          # tasks spawned inside this scope stop writing when it closes
        except Exception:
            pass


@contextmanager
def _span(name, *, attributes=None, root=False, server=False, links=()):
    current = _runtime
    if current is None:
        yield None
        return
    with current.tracer.start_as_current_span(
        name, context=Context() if root else None, attributes=attributes, links=links,
        kind=SpanKind.SERVER if server else SpanKind.INTERNAL,
        record_exception=False, set_status_on_exception=False,
    ) as item:
        try:
            yield item
        except Exception:
            item.set_status(Status(StatusCode.ERROR))
            raise


def _emit(event, fields):
    """Private entry point; callers pass only fixed, typed projections."""
    current = _runtime
    if current is None:
        return
    context = get_current_span().get_span_context()
    item = {'schema': 1, 'event': event, 'time_ms': time.time_ns() // 1_000_000,
            'release_sha': current.release, 'environment': current.environment,
            'traffic': 'synthetic' if _synthetic.get() else 'normal', **fields}
    if context.is_valid:
        item.update(trace_id=f'{context.trace_id:032x}', span_id=f'{context.span_id:016x}',
                    trace_sampled=context.trace_flags.sampled)
        item.update(native.cloud_trace_fields(current.project, context))
    turn = _turn.get()
    if turn is not None:
        item.update(session_ref=turn.session, turn_ref=turn.turn, audio_epoch=turn.epoch, step_seq=next(turn.steps))
    elif (session := _session.get()) is not None:
        item.update(session_ref=session)
    if (response := _response.get()) is not None:
        item['response_ref'] = response
    try:
        current.write(item)
    except Exception:
        # The delivery sink is outside the application and must never alter it.
        pass


@contextmanager
def voice_turn(call_id: UUID, turn_id: UUID, epoch: int, *, measurements=None, speech_end=None):
    current = _runtime
    if current is None:
        yield
        return
    session = current.reference('call', call_id)
    turn = current.reference('turn', turn_id)
    attrs = {'gsm.session_ref': session, 'gsm.turn_ref': turn, 'gsm.synthetic': _synthetic.get()}
    with _span('voice.turn', root=True, attributes=attrs) as item:
        state = _Turn(session, turn, epoch, item.get_span_context(), time.perf_counter(), speech_end=speech_end)
        token = _turn.set(state)
        ids = semantic.set_ids(call_id, turn_id, None)
        _emit('voice.turn.begin', measurements or {})
        semantic.emit('turn.lifecycle', stage='start', audio_epoch=epoch)
        if measurements:
            item.add_event('voice.turn.ingress', attributes=measurements)
        try:
            yield
        except BaseException as error:
            state.outcome = 'cancelled' if isinstance(error, CancelledError) else 'error'
            raise
        finally:
            end = {'outcome': state.outcome, 'elapsed_ms': _elapsed(state.started)}
            _emit('voice.turn.end', end)
            semantic.emit('turn.lifecycle', stage='end', audio_epoch=epoch, **end)
            semantic.reset_ids(ids)
            _turn.reset(token)


def current_turn():
    return _turn.get()


def speech_end_sample():
    turn = _turn.get()
    return turn.speech_end if turn is not None else None


@contextmanager
def turn_context(turn, *, stage=None):
    if turn is None:
        yield
        return
    turn_token = _turn.set(turn)
    token = attach(set_span_in_context(NonRecordingSpan(turn.root)))
    try:
        if stage is not None:
            with _span(stage):
                yield
        else:
            yield
    finally:
        detach(token)
        _turn.reset(turn_token)


def turn_outcome(outcome):
    if (turn := _turn.get()) is not None and outcome in {
        'stale', 'no_usable_text', 'not_active', 'suppressed', 'reply_started', 'no_reply',
    }:
        turn.outcome = outcome


def ingress_drop():
    current = _runtime
    if current is not None and current.health is not None:
        current.health.ingress_drop()


def _elapsed(start):
    return round((time.perf_counter() - start) * 1000, 2)


@contextmanager
def phase(name):
    if name not in _PHASES or (_turn.get() is None and _response.get() is None):
        yield
        return
    attrs = {'openinference.span.kind': 'CHAIN'} if name == 'voice.graph' else None
    with _span(name, attributes=attrs):
        yield


@dataclass
class _ProviderRequest:
    span: Span | None = None

    @property
    def recording(self):
        return self.span is not None and self.span.is_recording()

    @contextmanager
    def rpc(self):
        started = time.perf_counter() if self.recording else None
        try:
            yield
        finally:
            if started is not None:
                self.span.set_attribute('gsm.rpc_ms', _elapsed(started))

    def status(self, code):
        if self.recording and type(code) is int and 100 <= code <= 599:
            self.span.set_attribute('http.response.status_code', code)
            if not 200 <= code < 300:
                self.error('http')

    def error(self, kind):
        if self.recording and kind in {'http', 'timeout', 'transport', 'invalid_response', 'provider'}:
            self.span.set_attribute('gsm.error_kind', kind)
            self.span.set_status(Status(StatusCode.ERROR))

    def transport_headers(self, code, elapsed_ms):
        if self.recording and type(code) is int and 100 <= code <= 599:
            self.span.set_attribute('http.response.status_code', code)
            self.span.set_attribute('gsm.transport.headers_ms', elapsed_ms)

    def transport_failure(self, exception, cause, phase):
        if self.recording:
            self.span.set_attribute('gsm.transport.exception', exception)
            if cause is not None:
                self.span.set_attribute('gsm.transport.cause', cause)
            self.span.set_attribute('gsm.transport.phase', phase)

    def usage(self, usage):
        if not self.recording or not isinstance(usage, dict):
            return
        details = usage.get('input_tokens_details')
        for key, value in (
            ('input_tokens', usage.get('input_tokens')),
            ('output_tokens', usage.get('output_tokens')),
            ('cached_input_tokens', details.get('cached_tokens') if isinstance(details, dict) else None),
        ):
            if type(value) is int and 0 <= value <= 2**31 - 1:
                self.span.set_attribute(f'gsm.{key}', value)


@contextmanager
def provider_request(provider, operation, *, model=None):
    """Trace an attempt using fixed attributes, keeping RPC time separate from parsing."""
    allowed_model, operations = _PROVIDER_REQUESTS.get(provider, (None, ()))
    if operation not in operations or (_turn.get() is None and _response.get() is None):
        yield _ProviderRequest()
        return
    attrs = {'gsm.provider': provider, 'gsm.operation': operation}
    if allowed_model is not None and model == allowed_model:
        attrs['gsm.model'] = model
    with _span('voice.provider.request', attributes=attrs) as item:
        yield _ProviderRequest(item)


@contextmanager
def node(name):
    if _turn.get() is None or name not in _NODES:
        yield
        return
    start = time.perf_counter()
    with _span(f'graph.{name}', attributes={'openinference.span.kind': 'CHAIN'}):
        outcome = 'ok'
        try:
            yield
        except BaseException:
            outcome = 'error'
            raise
        finally:
            _emit('graph.node', {'node': name, 'outcome': outcome, 'elapsed_ms': _elapsed(start)})


def _node_view(state):
    return {key: value for key, value in islice(state.items(), 64) if not callable(value)}


def _observed_node(name, fn, state):
    """Run the node once and capture independently projected snapshots and a bounded delta."""
    before = None
    try:
        context = semantic._Ctx()
        before = semantic.project(_node_view(state), context, 'state', limit=500, sparse=True)
        semantic.emit_projected('graph.node.input', context, node=name, input=before)
    except Exception:
        pass
    update, error = None, None
    started = time.perf_counter()
    try:
        update = fn(state)
        return update
    except BaseException as caught:
        error = caught
        raise
    finally:
        elapsed_ms = _elapsed(started)
        try:
            context = semantic._Ctx()
            view = _node_view(state)
            if isinstance(update, dict):
                view.update(islice(update.items(), 64))
            after = semantic.project(view, context, 'state', limit=500, sparse=True)
            changed = semantic.diff(before, after, context) if isinstance(before, dict) and isinstance(after, dict) else None
            projected = semantic.project(update, context, 'update', limit=500, sparse=True)
            semantic.emit_projected('graph.node', context, node=name, outcome='error' if error else 'ok',
                                    elapsed_ms=elapsed_ms, update=projected, after=after, diff=changed,
                                    error_class=type(error).__name__ if error else None)
        except Exception:
            pass


def observe_node(name, fn):
    @wraps(fn)
    def run(state):
        with node(name):
            if semantic.granted():
                return _observed_node(name, fn, state)
            return fn(state)

    return run


def graph_decision(edge, intent, action, reason=None):
    if _turn.get() is None or edge not in {'booking', 'history', 'handoff'}:
        return
    fields = {'edge': edge}
    if isinstance(intent, str) and intent in _INTENTS:
        fields['intent'] = intent
    if isinstance(action, str) and action in _ACTIONS:
        fields['action'] = action
    if reason in _ROUTING_REASONS:
        fields['routing_reason'] = reason
    _emit('graph.decision', fields)
    semantic.emit('graph.decision', **fields)
    get_current_span().add_event('graph.decision', attributes=fields)


def recording_address_diagnostics():
    return _runtime is not None and _turn.get() is not None and get_current_span().is_recording()


def _address_refs(key, kind, values, limit):
    scope = _turn.get().session.encode('ascii')
    return tuple(
        hmac.digest(key, kind + b':' + scope + b':' + value.encode('utf-8', errors='surrogatepass'), 'sha256').hex()[:32]
        if type(value) is str and 0 < len(value) <= 512 else ''
        for value in values[:limit]
    )


def _address_diagnostic(fn):
    @wraps(fn)
    def emit(*args, **kwargs):
        try:
            fn(*args, **kwargs)
        except Exception:
            pass  # Diagnostic events must not alter graph or provider behavior.

    return emit


@_address_diagnostic
def candidate_list_event(stage, role, *, list_id=None, candidates=(), places=(), ordinal=None, reason=None):
    current = _runtime
    if current is None or not recording_address_diagnostics() or role not in ('pickup', 'dropoff'):
        return
    if stage not in ('offered', 'accepted', 'rejected', 'skipped'):
        return
    if stage == 'rejected' and reason not in ('invalid_reference', 'list_unavailable', 'scope_changed'):
        return
    if stage == 'skipped' and reason != 'no_select':
        return
    fields = {'role': role}
    if isinstance(list_id, UUID):
        fields['list_ref'] = current.reference('candidate-list', list_id)
    if candidates:
        fields['candidate_refs'] = _address_refs(current.key, b'candidate', candidates, 3)
    if places:
        fields['place_refs'] = _address_refs(current.key, b'place', places, 3)
    if type(ordinal) is int and 1 <= ordinal <= 3:
        fields['ordinal'] = ordinal
    if stage in ('rejected', 'skipped'):
        fields['reason'] = reason
    get_current_span().add_event(f'graph.candidate_list.{stage}', attributes=fields)


@_address_diagnostic
def candidate_selection_input(role, list_id, update):
    current = _runtime
    if (current is None or not recording_address_diagnostics() or role not in ('pickup', 'dropoff')
            or not isinstance(list_id, UUID)):
        return
    update = update if isinstance(update, dict) else {}
    operation = update.get('operation')
    number, menu_number = update.get('number'), update.get('menu_number')
    fields = {
        'role': role,
        'list_ref': current.reference('candidate-list', list_id),
        'operation': operation if operation in ('SELECT', 'SET', 'KEEP', 'UNCLEAR', 'CHECK') else 'unknown',
        'has_number': type(number) is int,
        'has_name': isinstance(update.get('name'), str) and bool(update['name']),
        'has_menu_number': type(menu_number) is int,
    }
    if fields['has_number'] and fields['has_menu_number']:
        fields['number_matches_menu'] = number == menu_number
    get_current_span().add_event('graph.candidate_list.interpreted', attributes=fields)


@_address_diagnostic
def map_judge_verdict(role, action, candidates, kept, verified=()):
    current = _runtime
    if current is None or not recording_address_diagnostics() or role not in ('pickup', 'dropoff'):
        return
    if action not in ('PROPOSE', 'ASK', 'NO_MATCH', 'KEEP', 'INVALID'):
        return
    get_current_span().add_event('graph.map_judge.verdict', attributes={
        'role': role, 'action': action,
        'candidate_place_refs': _address_refs(current.key, b'place', candidates, 10),
        'kept_place_refs': _address_refs(current.key, b'place', kept, 3),
        'verified_place_refs': _address_refs(current.key, b'place', verified, 3),
    })


@contextmanager
def playback(response_id: UUID, evidence: ResponseTrace | None = None):
    current, turn = _runtime, _turn.get()
    if current is None or (turn is None and evidence is None):
        yield
        return
    reference = current.reference('response', response_id)
    token = _response.set(reference)
    session_token = _session.set(evidence.session) if evidence is not None else None
    try:
        attributes = {'gsm.response_ref': reference, 'gsm.synthetic': _synthetic.get()}
        if evidence is not None:
            attributes['gsm.session_ref'] = evidence.session
        links = (Link(turn.root),) if turn is not None else ()
        with _span('voice.playback', attributes=attributes, links=links) as item:
            if evidence is not None:
                evidence.span = item.get_span_context()
            yield
    finally:
        _response.reset(token)
        if session_token is not None:
            _session.reset(session_token)


@contextmanager
def response_context(evidence: ResponseTrace | None, *, stage=None, attributes=None):
    """Associate an already validated WebSocket response event with its trace."""
    if evidence is None:
        yield
        return
    turn_token = _turn.set(evidence.turn)
    response_token = _response.set(evidence.response)
    session_token = _session.set(evidence.session)
    parent = evidence.span or (evidence.turn.root if evidence.turn else None)
    token = (
        attach(set_span_in_context(NonRecordingSpan(parent)))
        if parent is not None and get_current_span().get_span_context() != parent else None
    )
    try:
        if stage is not None and parent is not None:
            with _span(stage, attributes=attributes):
                yield
        else:
            yield
    finally:
        if token is not None:
            detach(token)
        _session.reset(session_token)
        _response.reset(response_token)
        _turn.reset(turn_token)


def marker(stage):
    turn = _turn.get()
    if stage not in _MARKERS or (turn is None and _response.get() is None):
        return
    if turn is None and stage == 'voice.playback.completed':
        return
    fields = {'elapsed_ms': _elapsed(turn.started)} if stage in {
        'voice.first_chunk', 'voice.response.finished', 'voice.playback.completed',
    } and turn is not None else {}
    _emit(stage, fields)
    get_current_span().add_event(stage, attributes=fields)


def client_playback(evidence: ResponseTrace, payload):
    """Publish wire-validated browser deltas, never raw IDs or clock origins."""
    fields = {'session_ref': evidence.session, 'stage': payload['stage'], 'clock': payload['clock']}
    for key in ('since_first_received_ms', 'since_speech_end_ms'):
        value = payload.get(key)
        if type(value) is int and 0 <= value <= 120_000:
            fields[key] = value
    span_name = {
        'first_received': 'client.audio.first_received',
        'playback_started': 'client.playback.started',
        'playback_completed': 'client.playback.completed',
    }.get(payload['stage'])
    if span_name is not None:
        with response_context(evidence, stage=span_name, attributes=fields):
            _emit('voice.client.playback', fields)
            semantic.emit('voice.interaction', source='browser', stage=fields['stage'],
                          metrics={**{k: v for k, v in fields.items() if k != 'session_ref'},
                                   'audio_epoch': payload.get('audio_epoch')})


def add_safe_event(event, fields):
    if _turn.get() is not None or _response.get() is not None:
        get_current_span().add_event(event, attributes=fields)


def observe_operation(operation, handler):
    @wraps(handler)
    async def run(request):
        if _runtime is None or operation in {'getCall', 'listCallEvents', 'recordVoiceTelemetry'}:
            return await handler(request)
        start = time.perf_counter()
        with _span('gsm.api.operation', root=True, server=True, attributes={'gsm.operation': operation}) as item:
            status = 500
            try:
                result = await handler(request)
                status = result.status_code
                return result
            finally:
                item.set_attribute('http.response.status_code', status)
                if status >= 500:
                    item.set_status(Status(StatusCode.ERROR))
                _emit('api.outcome', {'operation': operation, 'status': status, 'elapsed_ms': _elapsed(start)})

    return run


@contextmanager
def lifespan(settings):
    """Configure the tested OTLP transport without a global provider or network startup probe."""
    global _runtime
    if not settings.gsm_obs_enabled:
        yield
        return
    writer = diagnostic = provider = reporter = None
    try:
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import (
            Decision,
            ParentBased,
            SamplingResult,
            TraceIdRatioBased,
        )

        validate_endpoint(settings.gsm_obs_otlp_endpoint, production=settings.app_env == 'production')
        release = os.getenv('GSM_RELEASE_SHA', '').strip().lower()
        secret = settings.gsm_jwt_secret.get_secret_value().encode()
        if not secret or not re.fullmatch(r'[0-9a-f]{40}', release):
            raise ValueError('Observability release identity or key unavailable')
        rate = 1.0 if settings.gsm_obs_qa_full_sample and settings.gsm_obs_environment == 'qa' else settings.gsm_obs_sampling_rate
        key = hmac.digest(secret, b'gsm08:observability-reference:v1', 'sha256')
        exporter = build_exporter(settings.gsm_obs_otlp_endpoint)
        class _SyntheticSampling(TraceIdRatioBased):
            def should_sample(self, parent_context, trace_id, name, kind=None, attributes=None,
                              links=None, trace_state=None):
                if attributes and attributes.get('gsm.synthetic') is True:
                    return SamplingResult(Decision.RECORD_AND_SAMPLE, attributes, trace_state)
                return super().should_sample(parent_context, trace_id, name, kind, attributes, links, trace_state)

        provider = TracerProvider(sampler=ParentBased(_SyntheticSampling(rate)), shutdown_on_exit=False,
                                  resource=Resource({'service.name': 'gsm08-api', 'service.version': release}))
        provider.add_span_processor(BatchSpanProcessor(exporter, max_queue_size=256, max_export_batch_size=64))
        writer = Spool(Path(settings.gsm_obs_spool_directory))
        diagnostic = Spool(Path(settings.gsm_obs_spool_directory), channel='diagnostic',
                           max_bytes=8 * 1024 * 1024, max_pending=8)
        health = _HealthReporter(writer, diagnostic, release, settings.gsm_obs_environment)
        health.start()
        reporter = health
        _runtime = Telemetry(provider.get_tracer('gsm08'), writer.write, release, key, settings.gsm_obs_environment,
                             health=reporter, project=getattr(settings, 'gsm_obs_gcp_project', ''))
        try:
            semantic.configure(settings, release=release, key=key)
            semantic.set_context_provider(lambda: {'audio_epoch': turn.epoch} if (turn := _turn.get()) else {})
        except Exception:
            _LOG.warning('gsm_semantic_startup_unavailable')  # background telemetry continues without it
    except Exception:
        _LOG.warning('gsm_observability_startup_unavailable')
    try:
        yield
    finally:
        _runtime = None
        try:
            semantic.shutdown()
        except Exception:
            _LOG.warning('gsm_semantic_shutdown_failed')
        if reporter is not None:
            reporter.close()
        if diagnostic is not None:
            diagnostic.close()
        if writer is not None:
            writer.close()
        if provider is not None:
            worker = Thread(target=provider.shutdown, name='gsm-observability-shutdown', daemon=True)
            worker.start()
            worker.join(timeout=.5)
