"""LiveKit runtime routes and separate fixture/diagnostic routes for local QA."""

import asyncio
import os
import time
from collections import deque
from functools import wraps
from hmac import compare_digest
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from psycopg import Error as DatabaseError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool

from src.config import get_settings
from src.gsm import livekit_sessions as sessions
from src.gsm.auth import GsmError, authenticate, now, unauthorized, unavailable
from src.gsm.db import connect
from src.gsm.livekit_media import participant_identity
from src.gsm.quotes import route_opening_kind
from src.gsm.state import row
from src.observability import runtime as observability
from src.observability import semantic
from src.services.voice_booking.timing import binding

router = APIRouter(include_in_schema=False)
qa_router = APIRouter(include_in_schema=False)


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: UUID
    expected_context_revision: int = Field(ge=0, strict=True)
    expected_audio_epoch: int = Field(ge=0, strict=True)
    previous_session_id: UUID | None = None


class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    session_id: UUID


class InterruptRequest(HeartbeatRequest):
    response_id: UUID
    audio_epoch: int = Field(ge=0, strict=True)


class WorkerScope(HeartbeatRequest):
    room_name: str = Field(min_length=1, max_length=128)
    dispatch_id: str = Field(min_length=1, max_length=256)
    participant_identity: str = Field(min_length=1, max_length=128)


class PlaybackAck(HeartbeatRequest):
    response_id: UUID
    playback_id: UUID
    audio_epoch: int = Field(ge=0, strict=True)
    context_revision: int = Field(ge=0, strict=True)
    last_chunk_index: int = Field(ge=0, lt=3000, strict=True)
    confirmation_request_id: UUID | None


class NativeCommit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    type: Literal['turn']
    generation: int = Field(gt=0, strict=True)
    audio_epoch: int = Field(ge=0, strict=True)
    transcript: str = Field(min_length=1, max_length=2000, repr=False)
    speech_started_ns: int | None = Field(default=None, gt=0, strict=True)


class NativePlayout(BaseModel):
    model_config = ConfigDict(extra='forbid')
    type: Literal['playout']
    response_id: UUID
    interrupted: bool = Field(strict=True)
    playback_seconds: float = Field(ge=0, le=60, allow_inf_nan=False)


class NativePlaybackAck(HeartbeatRequest):
    response_id: UUID
    audio_epoch: int = Field(ge=0, strict=True)
    context_revision: int = Field(ge=0, strict=True)


class NativeBookingPlayback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    type: Literal['booking_drain', 'booking_cancel', 'booking_status', 'booking_first_frame']
    response_id: UUID
    frames: int = Field(default=0, ge=0, le=3000, strict=True)


def authorize_worker(request):
    settings = get_settings()
    secret = settings.gsm_livekit_worker_token.get_secret_value().encode()
    supplied = request.headers.get('X-LiveKit-Worker-Token', '').encode()
    peer = request.client.host if request.client else ''
    qa = settings.app_env == 'test' and settings.gsm_livekit_enabled and settings.gsm_livekit_pipeline_qa
    if (not (settings.livekit_production_enabled or qa)
            or peer not in {'127.0.0.1', '::1'} or len(secret) < 32
            or compare_digest(secret, settings.gsm_voice_service_secret.get_secret_value().encode())
            or not compare_digest(secret, supplied)):
        raise unauthorized()


def worker_state(call_id, scope):
    with connect() as db:
        return read_worker_state(db, call_id, scope)


def read_worker_state(db, call_id, scope, *, opening=False):
    # An MVCC snapshot never waits for the graph's call row lock.
    owner = row(
        db, """SELECT c.id, c.audio_epoch, c.context_revision, o.*,
                      CASE WHEN %s THEN c.state_snapshot END AS opening_state
               FROM call_sessions c
               JOIN call_voice_owners o ON o.call_id=c.id AND o.actor_id=c.customer_id
               JOIN users u ON u.id=o.actor_id
               WHERE c.id=%s AND c.status='ACTIVE' AND o.owner_id=%s AND o.transport='LIVEKIT'
                 AND o.active AND o.lease_expires_at > now()
                 AND u.status='ACTIVE' AND u.role='CUSTOMER'""",
        opening, call_id, scope.session_id,
    )
    if (owner is None or owner['room_name'] != scope.room_name or owner['dispatch_id'] != scope.dispatch_id
            or participant_identity(owner) != scope.participant_identity):
        raise sessions.stale()
    call = {key: owner[key] for key in ('id', 'audio_epoch', 'context_revision')}
    snapshot = sessions.describe(call, owner)
    if opening:
        snapshot['opening'] = route_opening_kind(owner['opening_state'])
    settings = get_settings()
    if settings.gsm_livekit_baseline_mode:
        snapshot['baseline_mode'] = settings.gsm_livekit_baseline_mode
    if settings.livekit_production_enabled:
        snapshot['native_graph'] = True
    elif settings.gsm_livekit_native_graph_qa:
        snapshot['native_graph_qa'] = True
    return snapshot, owner['actor_id']


def envelope(handler):
    @wraps(handler)
    def wrapped(*args, **kwargs):
        meta = {'trace_id': str(uuid4()), 'server_time': now(), 'api_version': '1.0'}
        headers = {'Cache-Control': 'no-store', 'X-Request-ID': meta['trace_id']}
        try:
            data = handler(*args, **kwargs)
            return JSONResponse(jsonable_encoder({'data': data, 'meta': meta}), headers=headers)
        except DatabaseError:
            error = unavailable()
        except GsmError as caught:
            error = caught
        if error.status == 401:
            headers['WWW-Authenticate'] = 'Bearer'
        return JSONResponse(jsonable_encoder({'error': error.data, 'meta': meta}),
                            status_code=error.status, headers=headers)
    return wrapped


def actor_for(db, request):
    return authenticate(db, request.headers.get('authorization', ''))


@router.post('/calls/{call_id}/livekit/join')
@envelope
def join(call_id: UUID, body: JoinRequest, request: Request):
    started = time.monotonic()
    with connect() as db:
        actor = actor_for(db, request)
        sessions.reserve(db, actor, call_id, body)
    if get_settings().app_env != 'production':
        _grant_qa_session(call_id, body, request)
    caption_origin = os.getenv('GSM_VOICE_PILOT_CAPTION_ORIGIN', '')
    captions = (os.getenv('GSM_LIVEKIT_APPLICATION_EVENTS') == '1'
                and caption_origin.startswith('https://') and request.headers.get('origin') == caption_origin)
    sessions.dispatch_once(actor, call_id, body.request_id, captions=captions)
    with connect() as db:
        actor = actor_for(db, request)
        result = sessions.credentials(db, actor, call_id, body.request_id)
    observability.native_event('owner_renewed' if body.previous_session_id else 'owner_joined',
                               call_id, body.request_id, generation=result.get('generation'),
                               audio_epoch=result.get('audio_epoch'), revision=result.get('context_revision'),
                               elapsed_ms=round((time.monotonic() - started) * 1000))
    if observability.native_enabled() and captions:
        result['operational_diagnostics'] = True
    return result


@router.post('/calls/{call_id}/livekit/interrupt')
@envelope
def interrupt(call_id: UUID, body: InterruptRequest, request: Request):
    if not get_settings().livekit_production_enabled or os.getenv('GSM_LIVEKIT_APPLICATION_EVENTS') != '1':
        raise sessions.stale()
    with connect() as db:
        actor = actor_for(db, request)
        if actor['role'] != 'CUSTOMER':
            raise unauthorized()
        call, owner = sessions._current(db, actor, call_id, body.session_id)
        if (owner['dispatch_state'] != 'READY' or owner['interrupt_requested']
                or call['audio_epoch'] != body.audio_epoch):
            observability.native_event('manual_interrupt_rejected', call_id, body.session_id, status=409)
            raise sessions.stale()
    try:
        sessions.media_port().interrupt(owner, body.response_id, body.audio_epoch)
    except Exception:
        observability.native_event('manual_interrupt_failed', call_id, body.session_id, status=503)
        raise unavailable() from None
    observability.native_event('manual_interrupt_sent', call_id, body.session_id, response_id=body.response_id,
                               audio_epoch=body.audio_epoch)
    return {'accepted': True}


@router.post('/calls/{call_id}/livekit/heartbeat')
@envelope
def heartbeat(call_id: UUID, body: HeartbeatRequest, request: Request):
    with connect() as db:
        return sessions.heartbeat(db, actor_for(db, request), call_id, body.session_id)


@router.delete('/calls/{call_id}/livekit/sessions/{session_id}')
@envelope
def release(call_id: UUID, session_id: UUID, request: Request):
    with connect() as db:
        sessions.release(db, actor_for(db, request), call_id, session_id)
    observability.native_event('owner_released', call_id, session_id)
    if get_settings().app_env != 'production':
        _revoke_qa_session(call_id, session_id)
    return {'released': True}


def _grant_qa_session(call_id, body, request):
    """Opt one authenticated synthetic session into QA semantic content; absent unless QA debug is on."""
    chan = semantic.channel()
    if chan is None:
        return
    try:
        # Every join ends the call's earlier grants, marker or not: reserve() may have replaced an owner whose
        # lease simply expired and that nobody released.
        if body.previous_session_id is not None:
            chan.revoke(call_id, body.previous_session_id)
        marker = request.headers.get('x-gsm-synthetic-marker', '')

        def owner_generation():
            with connect() as db:
                found = row(db, """SELECT generation FROM call_voice_owners
                                  WHERE call_id=%s AND owner_id=%s AND active AND lease_expires_at > now()""",
                            call_id, body.request_id)
            return None if found is None else found['generation']

        # Act only while this IS the owner, and only against OLDER owners: the database generation orders joins, so a
        # late hook of a superseded join can neither remove a newer owner's grant nor obtain one of its own.
        generation = owner_generation()
        if generation is None:
            return
        chan.revoke_older(call_id, generation)
        if not marker:
            return
        # Mint pending (writes nothing), confirm once more, and only then activate that same object. A database
        # error or a lost ownership leaves it inactive and it is dropped (without poisoning a later retry).
        grant = chan.mint_grant(call_id, body.request_id, marker, pending=True, generation=generation)
        if grant is None:
            return
        try:
            confirmed = owner_generation() == generation
        except Exception:
            confirmed = False
        if not (confirmed and chan.activate_grant(grant)):
            chan.revoke_grant(grant)
    except Exception:
        pass  # Telemetry opt-in must never fail the join.


def _revoke_qa_session(call_id, session_id):
    chan = semantic.channel()
    if chan is not None:
        try:
            chan.revoke(call_id, session_id)
        except Exception:
            pass


class _Window:
    """Fixed-size sliding window used to bound diagnostics ingestion."""

    def __init__(self, limit, seconds):
        self.limit, self.seconds, self.hits = limit, seconds, deque()

    def allow(self):
        moment = time.monotonic()
        while self.hits and moment - self.hits[0] > self.seconds:
            self.hits.popleft()
        if len(self.hits) >= self.limit:
            return False
        self.hits.append(moment)
        return True


_DIAG_TOTAL = _Window(200, 10)
_DIAG_SESSIONS: dict = {}
DIAG_MAX_BYTES = 2048
worker_recheck = 2


class DiagnosticEvent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['audio_context', 'audio_resume', 'playback', 'microphone', 'speaker', 'connection', 'disconnect', 'ui',
                  'rtp_outbound']
    state: Literal['suspended', 'running', 'closed', 'interrupted', 'granted', 'denied', 'connecting', 'connected',
                   'reconnecting', 'disconnected', 'failed', 'checking', 'new', 'clicked', 'not_clicked',
                   'started', 'ended', 'error'] | None = None
    reason: Literal['not_allowed', 'not_running', 'not_found', 'not_readable', 'aborted', 'overconstrained',
                    'media_error', 'client_initiated', 'server_shutdown', 'participant_removed', 'duplicate_identity',
                    'join_failure', 'connection_timeout', 'unknown'] | None = None
    target: Literal['presentation', 'element', 'microphone', 'speaker', 'peer', 'room'] | None = None
    detail_code: Literal['resume_not_called', 'play_rejected', 'start_without_context', 'device_missing',
                         'sink_unsupported', 'ice_failed', 'dtls_failed'] | None = None
    elapsed_ms: int | None = Field(default=None, ge=0, le=3_600_000, strict=True)
    value: int | None = Field(default=None, ge=0, le=100_000, strict=True)
    # Outbound audio RTP counter deltas (kind='rtp_outbound'); elapsed_ms carries the sampling interval.
    packets: int | None = Field(default=None, ge=0, le=1_000_000, strict=True)
    bytes: int | None = Field(default=None, ge=0, le=100_000_000, strict=True)
    audio_level_milli: int | None = Field(default=None, ge=0, le=1000, strict=True)


class ClientDiagnostics(BaseModel):
    model_config = ConfigDict(extra='forbid')
    session_id: UUID
    response_id: UUID | None = None
    events: list[DiagnosticEvent] = Field(min_length=1, max_length=8)


class NativeClientEvent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['connected', 'connection_lost', 'heartbeat_retry', 'playback_blocked', 'rtp_first_playout',
                  'presentation_playout', 'candidate_pair']
    elapsed_ms: int | None = Field(default=None, ge=0, le=120_000, strict=True)
    candidate_type: Literal['host', 'srflx', 'prflx', 'relay'] | None = None
    protocol: Literal['udp', 'tcp'] | None = None
    relay_protocol: Literal['udp', 'tcp', 'tls'] | None = None

    @model_validator(mode='after')
    def measure_only_the_selected_stage(self):
        timing = self.kind in {'connected', 'rtp_first_playout', 'presentation_playout'}
        pair = self.kind == 'candidate_pair'
        if (timing != (self.elapsed_ms is not None) or pair != (self.candidate_type is not None)
                or (not pair and self.protocol is not None)
                or (self.relay_protocol is not None and self.candidate_type != 'relay')):
            raise ValueError('Invalid native observation fields')
        return self


class NativeClientDiagnostics(BaseModel):
    model_config = ConfigDict(extra='forbid')
    session_id: UUID
    response_id: UUID | None = None
    audio_epoch: int = Field(ge=0, strict=True)
    events: list[NativeClientEvent] = Field(min_length=1, max_length=4)


@router.post('/calls/{call_id}/livekit/client-diagnostics')
@qa_router.post('/calls/{call_id}/livekit/client-diagnostics')
async def client_diagnostics(call_id: UUID, request: Request):
    """Non-business browser diagnostics: never touches booking, ACK or consent state."""
    native = (observability.native_enabled() and request.headers.get('origin')
              == os.getenv('GSM_VOICE_PILOT_CAPTION_ORIGIN') and bool(request.headers.get('origin')))
    if semantic.channel() is None and not native:
        return JSONResponse(status_code=404, content={'detail': 'Not Found'})
    declared = request.headers.get('content-length', '')
    if declared.isdigit() and int(declared) > DIAG_MAX_BYTES:
        return JSONResponse(status_code=413, content={'detail': 'Diagnostics payload too large'})
    pieces, size = [], 0
    async for chunk in request.stream():          # never buffer more than the cap, whatever the client declares
        size += len(chunk)
        if size > DIAG_MAX_BYTES:
            return JSONResponse(status_code=413, content={'detail': 'Diagnostics payload too large'})
        pieces.append(chunk)
    raw = b''.join(pieces)
    try:
        body = (NativeClientDiagnostics if native else ClientDiagnostics).model_validate_json(raw)
    except ValidationError:
        return JSONResponse(status_code=422, content={'detail': 'Invalid diagnostics'})
    # Throttle before any database work: an unauthenticated flood must not reach the pool.
    peer = request.client.host if request.client else ''
    window = _DIAG_SESSIONS.setdefault((peer, body.session_id), _Window(20, 10))
    if len(_DIAG_SESSIONS) > 256:
        _DIAG_SESSIONS.pop(next(iter(_DIAG_SESSIONS)), None)
    if not _DIAG_TOTAL.allow() or not window.allow():
        return JSONResponse(status_code=429, content={'detail': 'Too many diagnostics'}, headers={'Retry-After': '10'})

    def authorize():
        with connect() as db:
            actor = actor_for(db, request)
            if actor['role'] != 'CUSTOMER':
                raise unauthorized()
            owned = row(db, """SELECT c.audio_epoch FROM call_sessions c JOIN call_voice_owners o ON o.call_id=c.id
                               WHERE c.id=%s AND c.customer_id=%s AND c.status='ACTIVE' AND o.owner_id=%s
                                 AND o.actor_id=c.customer_id AND o.transport='LIVEKIT' AND o.active
                                 AND o.lease_expires_at > now()""",
                        call_id, actor['id'], body.session_id)
            if owned is None or (native and owned['audio_epoch'] != body.audio_epoch):
                raise sessions.stale()
            return actor['id']

    try:
        await run_in_threadpool(authorize)
    except GsmError as error:
        return JSONResponse(status_code=error.status, content={'error': error.data})
    except DatabaseError:
        return JSONResponse(status_code=503, content={'detail': 'Diagnostics unavailable'})
    dialogue = getattr(request.app.state, 'rtc_native_calls', {}).get(call_id)
    if native:
        trace = getattr(dialogue, 'response_trace', None)
        known = (body.response_id is not None and dialogue is not None
                 and dialogue.scope.session_id == body.session_id and dialogue.last_response_id == body.response_id
                 and trace is not None and trace.turn is not None and trace.turn.epoch == body.audio_epoch)
        for event in body.events:
            playback = event.kind in {'rtp_first_playout', 'presentation_playout'}
            if playback and not known:
                continue
            with observability.response_context(
                trace if playback else None, stage='voice.native.client_playout' if playback else None,
                attributes={'gsm.client.elapsed_ms': event.elapsed_ms, 'gsm.client.clock': 'browser_monotonic'}
                if playback else None,
            ):
                observability.native_event('client_observation', call_id, body.session_id,
                                           response_id=body.response_id if playback else None,
                                           audio_epoch=body.audio_epoch, client=event)
        return Response(status_code=204, headers={'Cache-Control': 'no-store'})
    known = dialogue is not None and body.response_id is not None and body.response_id in (
        dialogue.last_response_id, getattr(dialogue.pending, 'response_id', None))
    try:
        with (binding(call_id=call_id, response_id=body.response_id if known else None),
              observability.authenticated_call(call_id, '', body.session_id),
              observability.turn_context(getattr(dialogue, '_trace', None) if known else None)):   # never borrow a turn's trace
            for event in body.events:
                semantic.emit('client.diag', **event.model_dump(exclude_none=True))
    except Exception:
        pass
    return Response(status_code=204)


@qa_router.get('/internal/voice/livekit/{call_id}/semantic-grant')
async def semantic_grant(call_id: UUID, session_id: UUID, request: Request):
    """Lets the worker ask whether this exact session may ship content; metadata never needs it."""
    try:
        authorize_worker(request)
    except GsmError as error:
        return JSONResponse(status_code=error.status, content={'error': error.data})
    chan = semantic.channel()
    if chan is None:                              # QA debug off: the endpoint does not exist for the worker either
        return JSONResponse(status_code=404, content={'detail': 'Not Found'})
    granted = chan.lookup(call_id, session_id) is not None

    def live_owner():
        with connect() as db:
            return row(db, """SELECT 1 AS ok FROM call_voice_owners
                              WHERE call_id=%s AND owner_id=%s AND active AND lease_expires_at > now()""",
                       call_id, session_id) is not None

    if granted:
        try:                                      # fail closed: no live lease, or the database is unavailable, means no text
            granted = await run_in_threadpool(live_owner)
        except Exception:
            granted = False
    return JSONResponse({'content': granted, 'recheck_seconds': worker_recheck}, headers={'Cache-Control': 'no-store'})


@router.post('/internal/voice/livekit/{call_id}/heartbeat')
async def worker_heartbeat(call_id: UUID, body: WorkerScope, request: Request):
    meta = {'trace_id': str(uuid4()), 'server_time': now(), 'api_version': '1.0'}
    headers = {'Cache-Control': 'no-store', 'X-Request-ID': meta['trace_id']}
    try:
        authorize_worker(request)
        state, _ = await request.app.state.rtc_authority.read(call_id, body)
        return JSONResponse(jsonable_encoder({'data': state, 'meta': meta}), headers=headers)
    except (DatabaseError, TimeoutError):
        error = unavailable()
    except GsmError as caught:
        error = caught
    if error.status == 401:
        headers['WWW-Authenticate'] = 'Bearer'
    return JSONResponse(jsonable_encoder({'error': error.data, 'meta': meta}),
                        status_code=error.status, headers=headers)


@router.post('/calls/{call_id}/livekit/playback-finished')
async def playback_finished(call_id: UUID, body: PlaybackAck, request: Request):
    def customer_id():
        with connect() as db:
            actor = actor_for(db, request)
            if actor['role'] != 'CUSTOMER':
                raise unauthorized()
            return actor['id']

    if not sessions.consent_enabled():
        return JSONResponse(status_code=404, content={'detail': 'Not Found'})
    try:
        actor = await run_in_threadpool(customer_id)
        if sessions.native_booking_enabled():
            dialogue = request.app.state.rtc_native_calls.get(call_id)
            if dialogue is None:
                raise sessions.stale()
            await dialogue.booking_ack(actor, body)
        else:
            call = request.app.state.rtc_pipeline_calls.get(call_id)
            if call is None or call.session_id != body.session_id:
                raise sessions.stale()
            await call.browser_ack(actor, body.model_dump(mode='json', exclude={'session_id'}))
    except GsmError as error:
        return JSONResponse(status_code=error.status, content={'error': error.data}, headers={'Cache-Control': 'no-store'})
    except (DatabaseError, TimeoutError):
        return JSONResponse(status_code=503, content={'detail': 'Playback acknowledgment unavailable'})
    return JSONResponse({'data': {'accepted': True}}, headers={'Cache-Control': 'no-store'})


@router.post('/calls/{call_id}/livekit/native-playback-finished')
async def native_playback_finished(call_id: UUID, body: NativePlaybackAck, request: Request):
    if not sessions.native_graph_enabled():
        return JSONResponse(status_code=404, content={'detail': 'Not Found'})

    def customer_id():
        with connect() as db:
            actor = actor_for(db, request)
            if actor['role'] != 'CUSTOMER':
                raise unauthorized()
            return actor['id']

    try:
        actor_id = await run_in_threadpool(customer_id)
        dialogue = request.app.state.rtc_native_calls.get(call_id)
        if dialogue is None:
            raise sessions.stale()
        await dialogue.browser_ack(actor_id, body)
    except GsmError as error:
        return JSONResponse(status_code=error.status, content={'error': error.data}, headers={'Cache-Control': 'no-store'})
    except DatabaseError:
        return JSONResponse(status_code=503, content={'detail': 'Playback acknowledgment unavailable'})
    return JSONResponse({'data': {'accepted': True}}, headers={'Cache-Control': 'no-store'})


@router.websocket('/internal/voice/livekit/{call_id}/native-dialogue')
async def worker_native_dialogue(websocket: WebSocket, call_id: UUID):
    from src.services.voice_booking.contracts import ServiceError
    from src.services.voice_booking.native_dialogue import NativeDialogue

    try:
        authorize_worker(websocket)
    except GsmError:
        await websocket.close(code=1008)
        return
    host = getattr(websocket.app.state, 'voice_host', None)
    if not sessions.native_graph_enabled() or host is None:
        await websocket.close(code=1008)
        return
    calls = websocket.app.state.rtc_native_calls
    active = None
    await websocket.accept()
    try:
        async with asyncio.timeout(3):
            scope = WorkerScope.model_validate_json(await websocket.receive_text())
            snapshot, owner = await websocket.app.state.rtc_authority.read(call_id, scope, opening=True)
        booking_qa = sessions.native_booking_enabled()
        if call_id in calls or snapshot['consent_enabled'] != booking_qa or snapshot['interrupt_requested']:
            raise sessions.stale()
        active = calls[call_id] = NativeDialogue(host.graph, call_id, scope, owner, worker_state, booking_qa=booking_qa)
        observability.native_event('dialogue_opened', call_id, scope.session_id, generation=snapshot.get('generation'),
                                   audio_epoch=snapshot.get('audio_epoch'), revision=snapshot.get('context_revision'))
        active._semantic('session.link', rtc_session_id=str(scope.session_id), transport='LIVEKIT', native=True,
                         booking_qa=booking_qa, generation_lease=snapshot.get('generation'))
        async def send_opening(state):
            await websocket.send_json({'ready': True, **{key: state[key] for key in (
                'opening', 'context_revision', 'audio_epoch',
            )}})

        await send_opening(snapshot)
        while True:
            message = await websocket.receive_json()
            if message == {'type': 'opening'} and active.generation == 0:
                async with asyncio.timeout(3):
                    latest, latest_owner = await websocket.app.state.rtc_authority.read(call_id, scope, opening=True)
                if latest_owner != owner or latest['consent_enabled'] != booking_qa or latest['interrupt_requested']:
                    raise sessions.stale()
                await send_opening(latest)
            elif isinstance(message, dict) and message.get('type') == 'playout':
                await active.playout(NativePlayout.model_validate(message))
                await websocket.send_json({'accepted': True})
            elif isinstance(message, dict) and message.get('type') in {
                    'booking_drain', 'booking_cancel', 'booking_status', 'booking_first_frame'}:
                if not booking_qa:
                    raise sessions.stale()
                control = NativeBookingPlayback.model_validate(message)
                if control.type == 'booking_drain':
                    if not control.frames:
                        raise sessions.stale()
                    await active.booking_drain(control)
                elif control.type == 'booking_first_frame':
                    if control.frames or 'frames' in message:
                        raise sessions.stale()
                    await active.booking_first_frame(control)
                elif control.type == 'booking_cancel':
                    await active.cancel_booking_readback(control.response_id, frames=message.get('frames'))
                await websocket.send_json({'accepted': True, 'armed': active.booking_ack_response == control.response_id})
            else:
                await websocket.send_json(await active.turn(NativeCommit.model_validate(message)))
    except WebSocketDisconnect:
        pass
    except (GsmError, ValidationError, ValueError, TimeoutError):
        await websocket.close(code=1008)
    except (DatabaseError, OSError, ServiceError):
        await websocket.close(code=1011)
    finally:
        if active is not None:
            cleanup = asyncio.create_task(active.close())
            cleanup.add_done_callback(lambda _: calls.pop(call_id, None))
            await asyncio.shield(cleanup)


@qa_router.websocket('/internal/voice/livekit/{call_id}/pcm')
async def worker_pcm(websocket: WebSocket, call_id: UUID):
    from src.services.voice_booking.livekit_turn import run_turn

    try:
        authorize_worker(websocket)
    except GsmError:
        await websocket.close(code=1008)
        return
    settings = get_settings()
    baseline = settings.gsm_livekit_baseline_mode
    if baseline and (baseline != 'legacy' or not sessions.consent_qa_enabled()):
        await websocket.close(code=1008)
        return
    host = getattr(websocket.app.state, 'voice_host', None)
    if not baseline and (host is None or host.human_only):
        await websocket.close(code=1013)
        return
    await websocket.accept()
    try:
        async with asyncio.timeout(3):
            scope = WorkerScope.model_validate_json(await websocket.receive_text())
            state, actor_id = await asyncio.to_thread(worker_state, call_id, scope)
        args = (websocket, call_id, scope.session_id, actor_id, state['audio_epoch'], state['consent_enabled'])
        if baseline:
            from src.services.voice_booking.livekit_baseline import FixtureCall, fixture_host

            host = await asyncio.to_thread(fixture_host, settings.gsm_livekit_baseline_wav)
            await run_turn(host, *args, call_type=FixtureCall)
        else:
            await run_turn(host, *args)
    except WebSocketDisconnect:
        pass
    except (GsmError, ValidationError, ValueError, TimeoutError):
        await websocket.close(code=1008)
    except (DatabaseError, OSError):
        await websocket.close(code=1011)
