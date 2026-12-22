"""QA-only semantic telemetry: bounded, redacted payloads for authorized synthetic sessions.

Content is written only while a per-session grant is valid, to a dedicated Spool channel that is
tailed into its own restricted log bucket. Every failure is swallowed: this module must never change
what the voice pipeline does. Regex redaction is defense in depth, not a guarantee; the grant, the
per-event field allowlist and the isolated QA deployment are the controls.
"""

import dataclasses
import enum
import hmac
import json
import logging
import math
import re
import time
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime
from itertools import count, islice
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

from src.observability.events import Spool

_LOG = logging.getLogger(__name__)

SCHEMA = 2
GRANT_SECONDS = 30 * 60
MAX_RECORD_BYTES = 64 * 1024
CHAR_BUDGET = 8000          # characters of free text per record (UTF-8 worst case 4 bytes each)
CHUNK_CHARS = 2000
MAX_PARTS = 4
MAX_DEPTH = 8
MAX_ITEMS = 20
MAX_KEYS = 64
MAX_NODES = 400
_MAX_KEY = 64

_SECRET_KEY = re.compile(
    r'(?i)(authori[sz]ation|api[_-]?key|secret|passw|token|cookie|credential|bearer|private[_-]?key|jwt|signature)')
_TOKEN_COUNT = re.compile(r'(?i)^(?:input|output|cached_input|prompt|completion|total|cached)_tokens$')
_PRIVATE_FIELDS = frozenset({
    'otp', 'pin', 'phone', 'phone_number', 'email', 'customer_name', 'full_name', 'device_id',
    'ip', 'ip_address', 'ice_candidate', 'lat', 'lng', 'lon', 'latitude', 'longitude', 'coordinates',
    'location', 'system_prompt',
})
_AUDIO_FIELDS = frozenset({'audio', 'audio_bytes', 'raw_audio', 'audio_base64', 'pcm', 'pcm_s16le_base64'})
_PATTERNS = (
    ('digest', re.compile(r'''(?i)\bdigest\s+(?:[\w-]+=(?:\x5c?"[^"\x5c]*\x5c?"|[^,\s"\x5c]*)(?:,\s*)?)+''')),
    ('cookie', re.compile(r'''(?i)\b(?:set-)?cookie\s*[:=]\s*[^\n"\x5c]+''')),
    ('password', re.compile(r'''(?i)\bpass(?:word|wd|phrase)?\b\s*[:=]\s*(?:\x5c?"[^"\x5c]*\x5c?"|\x5c?'[^'\x5c]*\x5c?'|\S+)''')),
    ('credential', re.compile(
        r'''(?i)\b(?:authori[sz]ation|api[_-]?key|secret|passw(?:or)?d|token|cookie|credential|signature)\b'''
        r'''["']?\s*[:=]\s*["']?(?:(?:bearer|basic|digest|token)\s+)?[^\s"',;}\]]{1,}''')),
    ('jwt', re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}')),
    ('bearer', re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{3,}')),
    ('api_key', re.compile(r'\b(?:sk|pk|rk|ghp|gho|xox[bap])[-_][A-Za-z0-9_-]{16,}|\bAIza[A-Za-z0-9_-]{20,}')),
    ('url_credential', re.compile(r'(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@')),
    ('basic', re.compile(r'(?i)\b(?:basic|digest)\s+[A-Za-z0-9+/=._~-]{8,}')),
    ('marker', re.compile(r'\b\d{10}\.[0-9a-f]{64}\b')),
    ('hex', re.compile(r'\b[0-9a-f]{40,}\b')),
    ('coordinates', re.compile(r'[-+]?\d{1,3}\.\d{3,}\s*[,;/]\s*[-+]?\d{1,3}\.\d{3,}')),
    ('otp', re.compile(r'(?i)\b(?:otp|pin)\b[\s:=\"-]*\d{4,8}\b')),
    ('email', re.compile(r'[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,24}')),
    ('phone', re.compile(r'(?<![\w.])(?:\+?84|0)(?:[\s.-]?\d){8,10}(?![\w])')),
    ('digits', re.compile(r'(?<![\w.\-])\d{9,}(?![\w\-])')),
    ('blob', re.compile(r'[A-Za-z0-9+/=_-]{120,}')),
)
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
# One cheap scan decides whether any redaction pattern could match; most strings are plain Vietnamese text.
_QUICK = re.compile(r'@|://|eyJ|(?i:bearer|authori[sz]ation|api[_-]?key|secret|passw|token|cookie|credential|signature)'
                    r'|(?i:basic|digest|otp|pin)|\d{1,3}\.\d{3,}|(?:sk|pk|rk|ghp|gho|xox[bap])[-_]|AIza|(?:\d[\s.-]?){8}|[0-9a-f]{40}|[A-Za-z0-9+/=_-]{120}')

# Events routed from timing.detail(): names fixed here, fields are projected values.
DETAIL_EVENTS = frozenset({
    'voice.stt_detail', 'voice.text_detail', 'voice.rtc_reply_detail', 'graph.state_detail',
    'graph.decision_detail', 'graph.slot_detail', 'graph.fare.vehicles', 'graph.candidate_list.offered',
    'graph.candidate_list.accepted', 'graph.candidate_list.rejected', 'graph.address_lookup',
})
# New events: exact field allowlists. Unknown events and unknown fields are dropped, not logged.
EVENTS: dict[str, frozenset] = {
    'session.link': frozenset({'rtc_session_id', 'transport', 'native', 'booking_qa', 'generation_lease'}),
    'turn.link': frozenset({'rtc_session_id', 'generation', 'speech_audio_epoch', 'linked'}),
    'stt.final': frozenset({'transcript', 'generation', 'source', 'reason'}),
    'turn.lifecycle': frozenset({'stage', 'audio_epoch', 'outcome', 'elapsed_ms'}),
    'voice.interaction': frozenset({'stage', 'source', 'metrics'}),
    'graph.decision': frozenset({'edge', 'intent', 'action', 'routing_reason'}),
    'vietmap.request': frozenset({'operation', 'query', 'focused', 'display_type', 'place_ref'}),
    'vietmap.result': frozenset({'operation', 'cache_hit', 'count', 'error_code', 'shape'}),
    'vietmap.candidate': frozenset({'index', 'name', 'label', 'place_ref', 'outcome', 'reason', 'rank'}),
    'vietmap.selection': frozenset({'operation', 'place_ref', 'label', 'outcome', 'reason'}),
    'graph.node.input': frozenset({'node', 'input'}),
    'graph.node': frozenset({'node', 'outcome', 'elapsed_ms', 'update', 'after', 'diff', 'error_class'}),
    'llm.call': frozenset({
        'attempt_id', 'provider', 'model', 'operation', 'attempt', 'status_code', 'latency_ms', 'input_tokens',
        'output_tokens', 'cached_input_tokens', 'finish_reason', 'error_kind', 'error_class', 'message_count',
        'system_prompt_sha256', 'envelope',
    }),
    'llm.message': frozenset({'attempt_id', 'index', 'role', 'content', 'part', 'parts', 'dedup'}),
    'llm.response': frozenset({'attempt_id', 'raw', 'part', 'parts'}),
    'llm.parse': frozenset({'attempt_id', 'stage', 'ok', 'parsed', 'error_class', 'error_loc'}),
    'tool.call': frozenset({'name', 'arguments', 'result', 'error_class', 'error_code', 'elapsed_ms'}),
    'booking.transition': frozenset({'entity', 'action', 'from_state', 'to_state', 'outcome', 'data', 'error_class'}),
    'playback.ack': frozenset({'path', 'accepted', 'reason', 'last_chunk_index', 'frames', 'interrupted', 'playback_seconds'}),
    'voice.error': frozenset({'where', 'error_class', 'error_code'}),
    'reply.sent': frozenset({'text', 'purpose', 'ack_required', 'booking_playback', 'has_presentation',
                             'rtc_session_id', 'generation'}),
    'client.diag': frozenset({'kind', 'state', 'reason', 'target', 'detail_code', 'elapsed_ms', 'value',
                             'packets', 'bytes', 'audio_level_milli'}),
}


@dataclass
class Grant:
    call_id: UUID
    session_id: UUID | None
    deadline: float
    revoked: bool = False
    generation: int = 0            # the database owner generation this grant was issued for (newer wins)
    active: bool = True            # a pending grant (minted but not yet confirmed against the database) writes nothing

    def valid(self) -> bool:
        return self.active and not self.revoked and time.monotonic() < self.deadline


_GRANT: ContextVar[Grant | None] = ContextVar('gsm_semantic_grant', default=None)
_IDS: ContextVar[tuple] = ContextVar('gsm_semantic_ids', default=(None, None, None))
_ATTEMPT: ContextVar[tuple | None] = ContextVar('gsm_semantic_attempt', default=None)
_ENVELOPE: ContextVar[dict | None] = ContextVar('gsm_semantic_envelope', default=None)


def marker_valid(key: bytes, call_id: UUID, marker: str) -> bool:
    """The existing short-lived HMAC opt-in marker that binds synthetic traffic to one call."""
    if not isinstance(marker, str) or len(marker) != 75:
        return False
    timestamp, _, signature = marker.partition('.')
    if not re.fullmatch(r'[0-9]{10}', timestamp) or not re.fullmatch(r'[0-9a-f]{64}', signature):
        return False
    expected = hmac.digest(key, b'synthetic:' + call_id.bytes + timestamp.encode(), 'sha256').hex()
    return abs(time.time() - int(timestamp)) <= 300 and hmac.compare_digest(signature, expected)


class Channel:
    """One producer's sink, sequence numbers and counters."""

    def __init__(self, sink: Spool, *, producer: str, release: str, environment: str, key: bytes = b'',
                 gcp_project: str = '', context=None):
        self.sink = sink
        self.producer = producer
        self.producer_instance = uuid4().hex[:16]
        self.release = release
        self.environment = environment
        self.key = key
        self.gcp_project = gcp_project
        self.context = context
        self._lock = RLock()          # re-entrant: the enqueue below runs under it and counters take it too
        self._counter = count(1)
        self._grants: OrderedDict[tuple, Grant] = OrderedDict()
        self._ephemeral: dict[UUID, list[Grant]] = {}
        self._tombstones: OrderedDict[tuple, float] = OrderedDict()   # sessions that ended: a late join hook must not re-grant
        self.counters = {'attempted': 0, 'emitted': 0, 'dropped_unknown': 0, 'dropped_error': 0, 'truncated': 0,
                         'redacted': 0}

    def bump(self, name, amount=1):
        with self._lock:
            self.counters[name] += amount

    def next_seq(self, scope: str = '') -> int:
        with self._lock:                      # one monotonic counter per producer: it never restarts mid-process
            return next(self._counter)

    def stats(self) -> dict:
        with self._lock:
            result = dict(self.counters)
        stats = self.sink.stats()
        result.update(spool_dropped=stats['dropped'], queue_depth=stats['queue_depth'],
                      spool_rotated_bytes=stats['rotated_bytes'])
        return result

    # --- grants (API producer only) ---
    def _tombstone_locked(self, call_id: UUID, session_id: UUID):
        self._tombstones[(call_id, session_id)] = time.monotonic() + 3600
        while len(self._tombstones) > 512:
            self._tombstones.popitem(last=False)

    def _revoke_locked(self, call_id: UUID, session_id: UUID | None, tombstone: bool = True,
                       keep: UUID | None = None):
        if session_id is not None and tombstone:
            self._tombstone_locked(call_id, session_id)      # even when no grant exists yet (join/release race)
        for (call, session), grant in list(self._grants.items()):
            if call == call_id and (session_id is None or session == session_id) and session != keep:
                grant.revoked = True            # the flag is on the object: tasks that already hold it stop too
                if tombstone:
                    self._tombstone_locked(call, session)
                del self._grants[(call, session)]
        if session_id is None:
            for grant in self._ephemeral.pop(call_id, []):
                grant.revoked = True

    def mint(self, call_id: UUID, session_id: UUID, marker: str, *, pending: bool = False, generation: int = 0) -> bool:
        return self.mint_grant(call_id, session_id, marker, pending=pending, generation=generation) is not None

    def mint_grant(self, call_id: UUID, session_id: UUID, marker: str, *, pending: bool = False,
                   generation: int = 0) -> Grant | None:
        """Register a grant and return that very object. ``pending`` grants write nothing until it is activated."""
        if not marker_valid(self.key, call_id, marker):
            return None
        with self._lock:
            if self._tombstones.get((call_id, session_id), 0) > time.monotonic():
                return None                     # this session was already released: a delayed join hook is stale
            if any(call == call_id and session != session_id and grant.generation > generation
                   for (call, session), grant in self._grants.items()):
                return None                     # a newer owner already holds the call: this hook is the stale one
            for (call, session), grant in list(self._grants.items()):
                if call == call_id and session != session_id:
                    grant.revoked = True        # one live owner per call
                    del self._grants[(call, session)]
            old = self._grants.get((call_id, session_id))
            if old is not None:
                old.revoked = True
            grant = Grant(call_id, session_id, time.monotonic() + GRANT_SECONDS, generation=generation,
                          active=not pending)
            self._grants[(call_id, session_id)] = grant
            while len(self._grants) > 64:
                _, oldest = self._grants.popitem(last=False)
                oldest.revoked = True
        return grant

    def revoke_older(self, call_id: UUID, generation: int):
        """End the grants of owners older than ``generation`` (never a newer owner's, whatever order hooks run in)."""
        with self._lock:
            for (call, session), grant in list(self._grants.items()):
                if call == call_id and grant.generation < generation:
                    grant.revoked = True
                    del self._grants[(call, session)]
            for grant in self._ephemeral.pop(call_id, []):
                grant.revoked = True

    def activate_grant(self, grant: Grant) -> bool:
        """Activate exactly the object that was minted; a later retry's replacement is a different object."""
        with self._lock:
            if self._grants.get((grant.call_id, grant.session_id)) is not grant or grant.revoked:
                return False
            grant.active = True
            return True

    def revoke_grant(self, grant: Grant):
        """Drop one grant without poisoning its session: a retry once the database recovers must still work."""
        with self._lock:
            grant.revoked = True
            if self._grants.get((grant.call_id, grant.session_id)) is grant:
                del self._grants[(grant.call_id, grant.session_id)]

    def revoke(self, call_id: UUID, session_id: UUID | None = None, *, tombstone: bool = True,
               keep: UUID | None = None):
        """End grants. ``tombstone=False`` is for a new join: it ends the old owner's grants but must not poison the
        session being (re)joined, whose own retry has to be able to mint again."""
        with self._lock:
            self._revoke_locked(call_id, session_id, tombstone, keep)

    def activate(self, call_id: UUID, session_id: UUID) -> bool:
        with self._lock:
            grant = self._grants.get((call_id, session_id))
            if grant is None or grant.revoked:
                return False
            grant.active = True
            return True

    def lookup(self, call_id: UUID, session_id: UUID | None) -> Grant | None:
        with self._lock:
            grant = self._grants.get((call_id, session_id))
        return grant if grant is not None and grant.valid() else None

    def bind(self, call_id: UUID, marker: str, session_id: UUID | None) -> Grant | None:
        """Connection-scoped grant from a valid marker, or a registered per-session grant."""
        if marker and marker_valid(self.key, call_id, marker):
            grant = Grant(call_id, None, time.monotonic() + GRANT_SECONDS)
            with self._lock:
                self._ephemeral.setdefault(call_id, []).append(grant)
                if len(self._ephemeral) > 64:
                    for stale in self._ephemeral.pop(next(iter(self._ephemeral)), []):
                        stale.revoked = True
            return grant
        if session_id is not None:
            return self.lookup(call_id, session_id)
        return None

    def end(self, grant: Grant | None):
        """The scope that created an ephemeral grant has closed: tasks it spawned must stop writing too."""
        if grant is None or grant.session_id is not None:
            return
        with self._lock:
            grant.revoked = True
            bucket = self._ephemeral.get(grant.call_id)
            if bucket and grant in bucket:
                bucket.remove(grant)

    def close(self):
        self.sink.close()


_channel: Channel | None = None


def configure(settings, *, release: str, key: bytes) -> Channel | None:
    """Create the channel only for an isolated QA test deployment; refuse everywhere else."""
    global _channel
    _channel = None
    if not settings.gsm_obs_semantic_debug:
        return None
    if (settings.app_env != 'test' or settings.gsm_obs_environment != 'qa' or not settings.gsm_obs_enabled):
        _LOG.warning('gsm_semantic_debug_refused')
        return None
    try:
        sink = Spool(Path(settings.gsm_obs_spool_directory), channel='semantic', max_bytes=64 * 1024 * 1024,
                     max_pending=512, max_record_bytes=MAX_RECORD_BYTES, ensure_ascii=False, create=True,
                     retention_seconds=3600 * getattr(settings, 'gsm_obs_semantic_retention_hours', 24))
    except OSError:
        _LOG.warning('gsm_semantic_sink_unavailable')
        return None
    _channel = Channel(sink, producer='api', release=release, environment=settings.gsm_obs_environment, key=key,
                       gcp_project=settings.gsm_obs_gcp_project)
    return _channel


def channel() -> Channel | None:
    return _channel


def shutdown():
    global _channel
    current, _channel = _channel, None
    if current is not None:
        current.close()


def set_context_provider(provider):
    if _channel is not None:
        _channel.context = provider


def granted() -> bool:
    try:
        if _channel is None:
            return False
        grant = _GRANT.get()
        return grant is not None and grant.valid()
    except Exception:
        return False


def set_grant(grant: Grant | None):
    return _GRANT.set(grant)


def reset_grant(token):
    _GRANT.reset(token)


def set_ids(call_id, turn_id, response_id):
    return _IDS.set((call_id, turn_id, response_id))


def reset_ids(token):
    _IDS.reset(token)


# --- projection ---------------------------------------------------------------------------------
class _Ctx:
    __slots__ = ('budget', 'nodes', 'truncated', 'redacted')

    def __init__(self, budget=CHAR_BUDGET):
        self.budget = budget
        self.nodes = 0
        self.truncated: list[str] = []
        self.redacted: set[str] = set()

    def cut(self, path):
        if len(self.truncated) < 8 and path not in self.truncated:
            self.truncated.append(path)


_KEY_CACHE: dict[str, bool] = {}


def _secret_key(name: str) -> bool:
    cached = _KEY_CACHE.get(name)
    if cached is None:
        cached = not _TOKEN_COUNT.match(name) and bool(_SECRET_KEY.search(name))
        if len(_KEY_CACHE) < 4096:
            _KEY_CACHE[name] = cached
    return cached


def scrub_text(text: str, ctx: _Ctx | None = None) -> str:
    if not text.isprintable() and _CONTROL.search(text):     # isprintable() is a cheap C-level pre-check
        text = _CONTROL.sub(' ', text)
    if not _QUICK.search(text):
        return text
    for kind, pattern in _PATTERNS:
        text, changed = pattern.subn(f'[REDACTED:{kind}]', text)
        if changed and ctx is not None:
            ctx.redacted.add(kind)
    return text


def _text(value: str, ctx: _Ctx, path: str, limit: int) -> str:
    allowed = min(limit, max(ctx.budget, 0))
    if len(value) > allowed:                  # cut BEFORE scanning: regex cost must not scale with hostile input
        ctx.cut(path)
        value = value[:allowed]
    value = scrub_text(value, ctx)
    if len(value) > allowed:                  # redaction labels can be longer than what they replace
        value = value[:allowed]
    ctx.budget -= len(value)
    return value


def _empty(value) -> bool:
    return value is None or (isinstance(value, (str, list, tuple, dict, set, frozenset)) and not value)


def project(value, ctx: _Ctx, path: str = '', depth: int = 0, limit: int = CHUNK_CHARS, sparse: bool = False):
    """Bounded JSON-safe view. ``sparse`` omits None/empty fields (graph state is mostly empty)."""
    ctx.nodes += 1
    if ctx.nodes > MAX_NODES or ctx.budget <= 0:
        ctx.cut(path or '$')
        return '<budget>'
    if value is None or isinstance(value, (bool, int)) and not isinstance(value, enum.Enum):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return _text(value, ctx, path, limit)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return {'_bytes': len(value)}      # raw audio and binary data are never exported
    if isinstance(value, enum.Enum):
        return project(value.value if isinstance(value.value, (str, int)) else value.name, ctx, path, depth, limit, sparse)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if depth >= MAX_DEPTH:
        ctx.cut(path or '$')
        return '<depth>'
    if isinstance(value, dict):
        result = {}
        scanned = 0
        for key, item in value.items():
            scanned += 1
            if scanned > MAX_KEYS * 4:
                ctx.cut(path or '$')
                break
            if sparse and _empty(item):
                continue
            if len(result) >= MAX_KEYS:
                ctx.cut(path or '$')
                break
            name = key if type(key) is str and len(key) <= _MAX_KEY else str(key)[:_MAX_KEY]
            name = scrub_text(name, ctx)
            lowered = name.casefold()
            if (_secret_key(name) or lowered in _PRIVATE_FIELDS
                    or (lowered in _AUDIO_FIELDS and not isinstance(item, (bytes, bytearray, memoryview)))):
                result[name] = '[REDACTED:key]'
                ctx.redacted.add('key')
                continue
            kind = type(item)
            if item is None or kind is bool or kind is int:      # scalars inline: most nodes are leaves
                ctx.nodes += 1
                result[name] = item
            elif kind is str and ctx.nodes < MAX_NODES and ctx.budget > 0:
                ctx.nodes += 1
                result[name] = _text(item, ctx, f'{path}.{name}', limit)
            else:
                result[name] = project(item, ctx, f'{path}.{name}', depth + 1, limit, sparse)
        return result
    if isinstance(value, (list, tuple, set, frozenset)):
        if isinstance(value, (list, tuple)):
            items = value[:MAX_ITEMS]
            if len(value) > MAX_ITEMS:
                ctx.cut(path or '$')
        else:                                 # never materialize a huge set just to look at 20 members
            items = list(islice(value, MAX_ITEMS + 1))
            if len(items) > MAX_ITEMS:
                ctx.cut(path or '$')
                items = items[:MAX_ITEMS]
        projected = [project(item, ctx, f'{path}[{index}]', depth + 1, limit, sparse)
                     for index, item in enumerate(items)]
        if isinstance(value, (set, frozenset)):
            projected.sort(key=str)           # stable output for unordered containers
        return projected
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return project({field.name: getattr(value, field.name, None) for field in dataclasses.fields(value)
                        if not field.name.startswith('_')}, ctx, path, depth, limit, sparse)
    if hasattr(value, 'content') and hasattr(value, 'type'):   # LangChain-style messages
        return project({'role': value.type, 'content': value.content}, ctx, path, depth, limit, sparse)
    if callable(value):
        return '<callable>'
    return f'<{type(value).__name__}>'


def diff(before: dict, after: dict, ctx: _Ctx) -> dict:
    """Changed top-level keys only, each side already projected and bounded."""
    changed = {}
    for key in list(dict.fromkeys([*before, *after]))[:MAX_KEYS]:
        if before.get(key, '<absent>') != after.get(key, '<absent>'):
            changed[key] = {'before': before.get(key, '<absent>'), 'after': after.get(key, '<absent>')}
    return changed


def hash_text(text: str) -> str:
    return __import__('hashlib').sha256(text.encode('utf-8', errors='replace')).hexdigest()


# --- emission -----------------------------------------------------------------------------------
def _span_context():
    """Imported lazily so a worker without the OpenTelemetry packages still starts (and stays silent)."""
    try:
        from opentelemetry.trace import get_current_span
        return get_current_span().get_span_context()
    except Exception:
        return None


def _envelope(chan: Channel, event: str, ids=None) -> dict:
    call_id, turn_id, response_id = ids if ids is not None else _IDS.get()
    record = {'schema': SCHEMA, 'event': event, 'producer': chan.producer,
              'producer_instance': chan.producer_instance, 'release_sha': chan.release, 'environment': chan.environment, 'traffic': 'synthetic'}
    if call_id is not None:
        record['call_id'] = str(call_id)
    if chan.key:
        for kind, value in (('call', call_id), ('turn', turn_id), ('response', response_id)):
            if isinstance(value, UUID):
                label = 'session_ref' if kind == 'call' else f'{kind}_ref'
                record[label] = hmac.digest(chan.key, kind.encode() + value.bytes, 'sha256').hex()[:32]
    if turn_id is not None:
        record['turn_id'] = str(turn_id)
    if response_id is not None:
        record['response_id'] = str(response_id)
    span = _span_context()
    if span is not None and span.is_valid:
        trace, span_id = f'{span.trace_id:032x}', f'{span.span_id:016x}'
        record.update(trace_id=trace, span_id=span_id, trace_sampled=bool(span.trace_flags.sampled))
        if chan.gcp_project:
            record['logging.googleapis.com/trace'] = f'projects/{chan.gcp_project}/traces/{trace}'
            record['logging.googleapis.com/spanId'] = span_id
            record['logging.googleapis.com/trace_sampled'] = bool(span.trace_flags.sampled)
    if chan.context is not None:
        try:
            record.update(chan.context())
        except Exception:
            pass
    return record


def emit(event: str, **fields) -> bool:
    """Gate, filter, project and enqueue one record. Returns whether it was accepted for writing."""
    return _emit(event, fields, None)


def _emit(event: str, fields: dict, extra) -> bool:
    try:
        chan = _channel
        if chan is None or not granted():
            return False
        allowed = EVENTS.get(event)
        if allowed is None and event not in DETAIL_EVENTS:
            chan.bump('dropped_unknown')
            return False
        return write(chan, event, allowed, fields, extra=extra, require_grant=True)
    except Exception:
        return False


def emit_projected(event: str, ctx: '_Ctx', **fields) -> bool:
    """Emit fields that were already projected under ``ctx`` (no second pass over the same data)."""
    try:
        chan = _channel
        if chan is None or not granted():
            return False
        allowed = EVENTS.get(event)
        if allowed is None:
            chan.bump('dropped_unknown')
            return False
        return write(chan, event, allowed, fields, ctx=ctx, projected=True, require_grant=True)
    except Exception:
        return False


def write(chan: Channel, event: str, allowed, fields: dict, *, ids=None, extra=None, ctx=None, projected=False,
          require_grant=False) -> bool:
    """Project and enqueue under an already-authorized channel; any failure is counted and swallowed."""
    try:
        ctx = ctx or _Ctx()
        payload = {}
        for name, value in fields.items():
            if allowed is not None and name not in allowed:
                continue
            if _secret_key(name):
                continue
            payload[name] = value if projected else project(value, ctx, name)
        record = _envelope(chan, event, ids)
        if extra:
            record.update(extra)
        record['payload'] = payload
        if ctx.truncated:
            record['truncated'] = ctx.truncated
            chan.bump('truncated')
        if ctx.redacted:
            record['redacted'] = sorted(ctx.redacted)
            chan.bump('redacted')
        with chan._lock:                        # revoke() flips the flag under this same lock: no gap before the enqueue
            chan.counters['attempted'] += 1
            if require_grant and not granted():
                return False                    # revoked while this record was being built: do not enqueue it
            record.update(seq=chan.next_seq(), time_ms=time.time_ns() // 1_000_000)
            accepted = chan.sink.write_deferred(record)
            chan.counters['emitted' if accepted else 'dropped_error'] += 1
        return accepted
    except Exception:
        try:
            chan.bump('dropped_error')
        except Exception:
            pass
        return False


def emit_parts(event: str, text_field: str, text, **fields) -> bool:
    """Split long text across records, never silently: each part says i/n and the last flags truncation."""
    try:
        if _channel is None or not granted():
            return False
        limit = CHUNK_CHARS * MAX_PARTS
        projection_cut = []
        if not isinstance(text, str):         # structured input: bound it by projection before it is stringified
            ctx = _Ctx(limit * 2)
            text = json.dumps(project(text, ctx, text_field), ensure_ascii=False, default=str)
            projection_cut = ctx.truncated
        original = len(text)
        text = text[:limit + 1]               # bound the redaction scan, then redact the whole text so that a
        whole = _Ctx()                        # secret straddling two parts cannot escape both matches
        text = scrub_text(text, whole)
        cut = original > limit or len(text) > limit or bool(projection_cut)
        text = text[:limit]
        parts = max(1, -(-len(text) // CHUNK_CHARS))
        sent = False
        for index in range(parts):
            last = index == parts - 1
            flags = {}
            if index == 0 and whole.redacted:
                flags['redacted'] = sorted(whole.redacted)
            if last and cut:
                flags.update(cut=True, original_chars=original)
                if projection_cut:
                    flags['truncated'] = projection_cut
            piece = text[index * CHUNK_CHARS:(index + 1) * CHUNK_CHARS]
            sent = _emit(event, {**fields, text_field: piece, 'part': index + 1, 'parts': parts}, flags or None) or sent
        if cut:
            _channel.bump('truncated')
        return sent
    except Exception:
        return False


# --- LLM attempts ---------------------------------------------------------------------------------
class LlmAttempt:
    """Observe one provider attempt at the transport boundary; never raises into the caller."""

    def __init__(self, provider: str, model: str | None, operation: str | None):
        self.active = _channel is not None and granted()
        self.provider, self.model, self.operation = provider, model, operation
        self.attempt_id = None
        self.started = time.perf_counter()
        self.fields: dict = {}

    @classmethod
    def inactive(cls):
        attempt = cls.__new__(cls)
        attempt.active, attempt.attempt_id, attempt.fields = False, None, {}
        attempt.provider = attempt.model = attempt.operation = None
        attempt.started = 0.0
        return attempt

    def request(self, messages=None, *, state=None, questions=None):
        if not self.active:
            return
        try:
            self.attempt_id = uuid4().hex[:16]
            _ATTEMPT.set((self.attempt_id, self.operation))
            _ENVELOPE.set(None)                # nothing from an earlier attempt may leak into this one
            if messages is not None:
                self.fields['message_count'] = len(messages)
                system = next((m.get('content') for m in messages if isinstance(m, dict) and m.get('role') == 'system'
                               and isinstance(m.get('content'), str)), None)
                if system is not None:
                    self.fields['system_prompt_sha256'] = hash_text(system)
                for index, message in enumerate(messages[:12]):
                    if not isinstance(message, dict):
                        continue
                    role, content = message.get('role'), message.get('content')
                    if role == 'system':
                        emit('llm.message', attempt_id=self.attempt_id, index=index, role='system', dedup=True)
                    else:
                        emit_parts('llm.message', 'content', content, attempt_id=self.attempt_id, index=index,
                                   role=role if role in ('user', 'assistant', 'tool') else 'other')
            else:
                if state is not None:
                    emit_parts('llm.message', 'content', state, attempt_id=self.attempt_id, index=0, role='user')
                if questions is not None:
                    emit_parts('llm.message', 'content', questions, attempt_id=self.attempt_id, index=1, role='user')
        except Exception:
            pass

    def response(self, raw, *, status_code=None, usage=None, finish_reason=None, error_kind=None, envelope=None):
        if not self.active:
            return
        try:
            note = _ENVELOPE.get()
            if note is not None:
                _ENVELOPE.set(None)
                envelope = {k: v for k, v in note.items() if k != 'usage' and v is not None} or envelope
                usage = note.get('usage') or usage
            self.fields.update(status_code=status_code, finish_reason=finish_reason, error_kind=error_kind,
                               envelope=envelope)
            if isinstance(usage, dict):
                for source, target in (('prompt_tokens', 'input_tokens'), ('input_tokens', 'input_tokens'),
                                       ('completion_tokens', 'output_tokens'), ('output_tokens', 'output_tokens'),
                                       ('cached_tokens', 'cached_input_tokens')):
                    value = usage.get(source)
                    if type(value) is int and 0 <= value <= 10_000_000:
                        self.fields[target] = value
            if raw is not None:
                emit_parts('llm.response', 'raw', raw, attempt_id=self.attempt_id)
        except Exception:
            pass

    def finish(self, error: BaseException | None = None):
        if not self.active or self.attempt_id is None:
            return
        try:
            if error is not None:
                self.fields['error_class'] = type(error).__name__
            emit('llm.call', attempt_id=self.attempt_id, provider=self.provider, model=self.model,
                 operation=self.operation, latency_ms=round((time.perf_counter() - self.started) * 1000, 2),
                 **{k: v for k, v in self.fields.items() if v is not None})
            _ENVELOPE.set(None)
        except Exception:
            pass


def note_envelope(data):
    """Keep the provider's own status/usage fields that the Completion adapter drops."""
    try:
        if _channel is None or not granted() or not isinstance(data, dict):
            return
        usage = data.get('usage') if isinstance(data.get('usage'), dict) else {}
        details = usage.get('input_tokens_details')
        incomplete = data.get('incomplete_details')
        _ENVELOPE.set({
            'status': data.get('status') if isinstance(data.get('status'), str) else None,
            'incomplete_reason': incomplete.get('reason') if isinstance(incomplete, dict) else None,
            'usage': {**usage, 'cached_tokens': details.get('cached_tokens') if isinstance(details, dict) else None},
        })
    except Exception:
        pass


def parse_result(stage: str, *, ok: bool, parsed=None, error: BaseException | None = None):
    """Link a parse/validation outcome to the latest provider attempt in this context."""
    try:
        if _channel is None or not granted():
            return
        attempt = _ATTEMPT.get()
        _ATTEMPT.set(None)                     # one parse consumes one attempt; a later parse never inherits its id
        fields = {'attempt_id': attempt[0] if attempt else None, 'stage': stage, 'ok': ok}
        if ok:
            fields['parsed'] = parsed
        elif error is not None:
            fields['error_class'] = type(error).__name__
            # Only schema paths and kinds; the message and offending input may echo user content.
            loc = getattr(error, 'errors', None)
            if callable(loc):
                try:
                    fields['error_loc'] = [{'loc': [str(p) for p in e.get('loc', ())][:8], 'type': e.get('type')}
                                           for e in loc()[:5]]
                except Exception:
                    pass
        emit('llm.parse', **{k: v for k, v in fields.items() if v is not None})
    except Exception:
        pass
