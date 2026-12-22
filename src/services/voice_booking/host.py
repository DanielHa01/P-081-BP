"""In-process WebSocket host for authenticated GSM customer calls."""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
import wave
from collections import deque
from contextlib import aclosing, asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from textwrap import wrap
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from anyio import CancelScope
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from jsonschema import Draft202012Validator
from psycopg import Error as DatabaseError
from starlette.websockets import WebSocketState

from src.gsm.address_labels import clean_address_mentions
from src.gsm.auth import GsmError, unauthorized
from src.gsm.calls import finish_call
from src.gsm.db import connect
from src.gsm.quotes import device_pickup_needs_dropoff
from src.gsm.state import append_event, event_seq, get_call, public_call, row, save_call
from src.gsm.tickets import consume_ticket
from src.gsm.voice import allow_manual_input
from src.observability import outcomes, semantic
from src.observability import runtime as observability
from src.services.voice_booking.audio import RATE, SileroStream
from src.services.voice_booking.contracts import ServiceError
from src.services.voice_booking.gsm_turns import (
    DESTINATION_OPENING_PROMPT,
    OPENING_PROMPT,
    FinalTurn,
    VoiceReply,
    VoiceScope,
)
from src.services.voice_booking.timing import binding, detail, instant, span
from src.services.voice_booking.turn_session import IDLE_SECONDS, TurnInputError, TurnSession
from src.services.voice_booking.voice_pcm import FRAME_BYTES, pcm_to_wav, wav_to_pcm

PATH = '/api/v1/voice-stream'
POLL_SECONDS = .5
MAX_HUMAN_ROOMS = 32  # Each room reserves one PostgreSQL connection.
RELAY_RATE = 60
RELAY_BURST = 20
# The short budget sheds compressed delivery before forwarding. The rolling
# window counts all input, including dropped PCM, and closes an overloaded stream.
RELAY_INGRESS_BURST = 150
RELAY_INGRESS_BURST_REFILL = 150
RELAY_INGRESS_WINDOW = 15.
RELAY_INGRESS_WINDOW_FRAMES = 15 * RELAY_RATE + RELAY_BURST
RELAY_MAX_QUEUE_AGE = .1
FRAME_SECONDS = .02
MAX_STT_TAIL_FRAMES = 150  # Three seconds, held in memory only.
# Precomputed agent PCM can arrive ahead of playout without delaying the first sample.
# 20 frames give the client 400 ms of runway while keeping interruption bounded.
PLAYBACK_LEAD_FRAMES = 20
PUBLIC_EVENTS = (
    'server.transcript.final', 'server.state.updated', 'server.audio.cancelled',
    'server.confirmation.ready', 'server.booking.updated', 'server.handoff.updated',
)
CONTROLLERS = {'ACTIVE': 'AGENT', 'WAITING_HUMAN': 'WAITING_HUMAN', 'HUMAN_ACTIVE': 'HUMAN'}
LOOPBACK_HOSTS = {'localhost', '127.0.0.1', '::1'}
_VOICE_LOG = logging.getLogger('uvicorn.error.gsm_voice')
_HUMAN_POLICY_REASONS = {
    'Wrong call': 'wrong_call',
    'Voice frames must be JSON text': 'wire_text_required',
    'Frame exceeds wire limit': 'wire_frame_limit',
    'Invalid wire event': 'invalid_wire_event',
    'Excess relay frames': 'relay_frame_rate',
    'Invalid relay commit': 'invalid_relay_commit',
    'Conflicting relay frame': 'conflicting_relay_frame',
    'Invalid relay frame': 'invalid_relay_frame',
}


@lru_cache(maxsize=1)
def _input_schemas():
    schema = json.loads((Path(__file__).resolve().parents[3] /
                         'docs/contracts/reference/voice-events.schema.json').read_text(encoding='utf-8'))
    return {name.replace('_', '.'): Draft202012Validator(rule, format_checker=Draft202012Validator.FORMAT_CHECKER)
            for name, rule in schema['$defs'].items() if name.startswith('client_')}


async def _receive(ws):
    try:
        raw = await ws.receive_text()
    except KeyError:
        raise ValueError('Voice frames must be JSON text') from None
    except RuntimeError:
        if getattr(ws, 'application_state', None) != WebSocketState.DISCONNECTED:
            raise
        raise WebSocketDisconnect() from None
    if len(raw.encode('utf-8')) > 4096:
        raise ValueError('Frame exceeds wire limit')
    event = json.loads(raw)
    kind = event.get('type') if isinstance(event, dict) else None
    schema = _input_schemas().get(kind) if isinstance(kind, str) else None
    if schema is None or not schema.is_valid(event):
        raise ValueError('Invalid wire event')
    return event


async def _close_socket(ws, code):
    try:
        await ws.close(code=code)
    except WebSocketDisconnect:
        pass
    except RuntimeError:
        if getattr(ws, 'application_state', None) != WebSocketState.DISCONNECTED:
            raise


class GsmVoiceStore:
    """Use the same ticket process and call-row lock as REST and booking tools."""

    def authenticate(self, call_id, ticket, origin):
        with connect() as db:
            return consume_ticket(db, ticket, call_id, origin)

    @staticmethod
    def _actor(db, ticket):
        actor = row(db, "SELECT * FROM users WHERE id=%s AND role=%s AND status='ACTIVE'", ticket.actor_id, ticket.role)
        if actor is None:
            raise unauthorized()
        return actor

    def _call(self, db, ticket, *, lock=False):
        return get_call(db, self._actor(db, ticket), ticket.call_id, lock=lock)

    def finish_booked_call(self, ticket, epoch, booking_id):
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            if (ticket.role == 'CUSTOMER' and call['status'] == 'ACTIVE' and call['audio_epoch'] == epoch
                    and call['state_snapshot']['current_booking_id'] == booking_id):
                finish_call(db, call)

    def allow_text(self, ticket, revision, *, expected_audio_epoch=None, can_grant=None):
        with connect() as db:
            actor = self._actor(db, ticket)
            return allow_manual_input(
                db, actor, ticket.call_id, revision,
                expected_audio_epoch=expected_audio_epoch, can_grant=can_grant,
            )

    def state(self, ticket, after):
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            snapshot = public_call(db, call)
            events = [] if after is None else db.execute(
                """SELECT * FROM call_events WHERE call_session_id=%s AND seq>%s AND event_type=ANY(%s)
                   ORDER BY seq LIMIT 201""",
                (ticket.call_id, after, list(PUBLIC_EVENTS)),
            ).fetchall()
        if len(events) > 200:
            raise GsmError(409, 'RESYNC_REQUIRED', 'Call journal needs resync.')
        return snapshot, [dict(version='1.0', type=e['event_type'], event_id=str(e['id']),
                               call_session_id=str(ticket.call_id), seq=e['seq'],
                               occurred_at=e['created_at'].isoformat(), payload=e['payload_redacted'])
                          for e in events]

    @staticmethod
    def open_human_connection():
        """Keep a short-transaction database session for a live relay room."""
        db = connect()
        try:
            db.execute("SET statement_timeout = 1000")
            db.commit()
        except DatabaseError:
            db.close()
            raise
        return db

    @staticmethod
    def human_state(db, ticket, peer_ticket=None, *, ready=False):
        """Authorize both endpoints against a single read of the active claim."""
        call = row(
            db,
            """SELECT c.customer_id, h.assigned_operator_id, c.context_revision
               FROM call_sessions c
               JOIN handoff_requests h ON h.call_session_id=c.id
               JOIN users customer ON customer.id=c.customer_id
               JOIN users op ON op.id=h.assigned_operator_id
               WHERE c.id=%s AND c.status='HUMAN_ACTIVE' AND c.audio_epoch=%s
                 AND h.status='CLAIMED' AND h.voice_invitation->>'status'='ACCEPTED'
                 AND h.voice_invitation->>'invitation_id'=%s
                 AND customer.role='CUSTOMER' AND customer.status='ACTIVE'
                 AND op.role='OPERATOR' AND op.status='ACTIVE'
                 AND NOT EXISTS (SELECT 1 FROM call_voice_owners o
                                 WHERE o.call_id=c.id AND o.transport='LIVEKIT' AND o.active)
               FOR SHARE OF c, h, customer, op""",
            ticket.call_id, ticket.epoch, str(ticket.invitation_id),
        )
        if not call:
            raise unauthorized()
        actors = {'OPERATOR': call['assigned_operator_id'], 'CUSTOMER': call['customer_id']}
        if ticket.actor_id != actors.get(ticket.role):
            raise unauthorized()
        if peer_ticket is not None and (
                peer_ticket.call_id != ticket.call_id or peer_ticket.role == ticket.role
                or peer_ticket.epoch != ticket.epoch or peer_ticket.invitation_id != ticket.invitation_id
                or peer_ticket.actor_id != actors.get(peer_ticket.role)):
            raise unauthorized()
        if ready:
            return call['context_revision'], event_seq(db, ticket.call_id)

    def claim_opening(self, ticket, epoch):
        """Reserve the first greeting, including a call prefilled from GPS."""
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            if call['status'] != 'ACTIVE' or call['audio_epoch'] != epoch:
                return None
            state = call['state_snapshot']
            route = state['route']
            pickup_set = state['candidate_sets'].get('pickup')
            gps_bootstrap = ((route.get('pickup') or {}).get('source') == 'DEVICE_LOCATION' or (
                pickup_set is not None and all(item['address'].get('source') == 'DEVICE_LOCATION'
                                               for item in pickup_set['candidates'])
            )) and not route.get('dropoff') and not route.get('confirmed')
            if call['context_revision'] == 0 and event_seq(db, call['id']) == 0:
                opening = 'EMPTY'
            elif gps_bootstrap and not row(
                db, "SELECT 1 FROM call_events WHERE call_session_id=%s AND event_type<>'server.state.updated' LIMIT 1",
                call['id'],
            ):
                opening = 'DEVICE_PICKUP' if device_pickup_needs_dropoff(state) else 'EMPTY'
            else:
                return None
            append_event(db, call, 'internal.voice.opening', {})
            return opening, call['context_revision']

    def claim_booking_readback(self, ticket, epoch, presentation, *, can_claim=None):
        """Dedupe proactive readback against the locked, current confirmation."""
        confirmation_id = presentation.binding['confirmation_request_id']
        summary_hash = presentation.binding['summary_hash']
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            snapshot = call['state_snapshot']
            if (call['status'] != 'ACTIVE' or call['audio_epoch'] != epoch
                    or call['context_revision'] != presentation.revision
                    or snapshot['current_confirmation_request_id'] != confirmation_id
                    or snapshot['current_booking_id'] is not None):
                return 'stale'
            if not row(db, """SELECT c.id FROM confirmation_requests c JOIN quotes q ON q.id=c.quote_id
                              WHERE c.id=%s AND c.call_session_id=%s AND c.status='PENDING'
                                AND c.context_revision=%s AND c.summary_hash=%s AND c.expires_at>now()
                                AND q.id=%s AND q.status='READY' AND q.expires_at>now()""",
                       confirmation_id, ticket.call_id, presentation.revision, summary_hash,
                       snapshot['current_quote_id']):
                return 'stale'
            if row(db, """SELECT id FROM call_events WHERE call_session_id=%s
                          AND event_type='internal.voice.booking_readback' AND context_revision=%s
                          AND payload_redacted->>'confirmation_request_id'=%s
                          AND payload_redacted->>'summary_hash'=%s""",
                   ticket.call_id, presentation.revision, confirmation_id, summary_hash):
                return 'already_claimed'
            if can_claim is not None and not can_claim():
                return 'stale'
            append_event(db, call, 'internal.voice.booking_readback', {
                'confirmation_request_id': confirmation_id, 'summary_hash': summary_hash,
            })
            return 'claimed'

    def final(self, ticket, epoch, tid):
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            if call['status'] != 'ACTIVE' or call['audio_epoch'] != epoch:
                return False
            if row(db, """SELECT id FROM call_events WHERE call_session_id=%s AND event_type='server.transcript.final'
                         AND payload_redacted->>'turn_id'=%s""", ticket.call_id, str(tid)):
                return False
            # The raw transcript stays in memory for the graph. The journal stores only a placeholder.
            message_id = uuid4()
            db.execute(
                """INSERT INTO conversation_messages (id, call_session_id, speaker, channel, turn_id, audio_epoch,
                       text_redacted) VALUES (%s, %s, 'CUSTOMER', 'VOICE', %s, %s, '[redacted]')""",
                (message_id, ticket.call_id, tid, epoch),
            )
            append_event(db, call, 'server.transcript.final', dict(
                turn_id=str(tid), message_id=str(message_id), speaker='CUSTOMER',
                text_redacted='[redacted]', confidence=None), message_id)
            return True

    def interrupt(self, ticket, epoch, response_id, reason):
        with connect() as db:
            call = self._call(db, ticket, lock=True)
            if call['status'] != 'ACTIVE' or call['audio_epoch'] != epoch:
                return None
            call['audio_epoch'] += 1
            save_call(db, call)
            if response_id is not None:
                append_event(db, call, 'server.audio.cancelled', dict(
                    response_id=str(response_id), audio_epoch=call['audio_epoch'], reason=reason))
            append_event(db, call, 'server.state.updated', dict(
                context_revision=call['context_revision'], audio_epoch=call['audio_epoch'], resource='CALL'))
            return call['audio_epoch']


@dataclass
class _RecognitionTail:
    """PCM received after an automatic endpoint while STT processes that turn."""

    turn_id: str
    next_index: int
    frames: list[bytes] = field(default_factory=list)
    last_received: float = field(default_factory=time.monotonic)
    offered: bool = False

    def append(self, payload):
        now = time.monotonic()
        if (payload['chunk_index'] != self.next_index or now - self.last_received >= IDLE_SECONDS
                or len(self.frames) >= MAX_STT_TAIL_FRAMES):
            return False
        try:
            pcm = base64.b64decode(payload['pcm_s16le_base64'], validate=True)
        except ValueError:
            return False
        if len(pcm) != FRAME_BYTES:
            return False
        self.frames.append(pcm)
        self.next_index += 1
        self.last_received = now
        return True


@dataclass
class _CaptureObservation:
    turn_id: str
    started: float
    first_pcm: float | None = None
    last_pcm: float | None = None
    detector_ms: float = 0
    frames: int = 0
    prefixed: bool = False
    endpoint: float | None = None
    sample_wait_ms: float | None = None
    speech_end_sample: int | None = None

    def export(self, submitted: float) -> dict:
        fields = {'capture_ms': round((self.endpoint - self.started) * 1000, 2),
                  'endpoint_queue_ms': round((submitted - self.endpoint) * 1000, 2),
                  'detector_ms': round(self.detector_ms, 2), 'capture_frames': self.frames}
        if self.first_pcm is not None and self.last_pcm is not None:
            fields['ingress_pcm_ms'] = round((self.last_pcm - self.first_pcm) * 1000, 2)
        if self.sample_wait_ms is not None:
            fields['endpoint_estimated_ms'] = self.sample_wait_ms
        return fields


@dataclass
class _Response:
    id: UUID
    epoch: int
    reply: VoiceReply
    turn: FinalTurn | None = None
    last_index: int | None = None
    started: bool = False
    first_pcm_capture: tuple[str | None, int] | None = None
    screen_booking_scope: VoiceScope | None = None
    trace: observability.ResponseTrace | None = None
    speech_end_sample: int | None = None
    timing_stages: set[str] = field(default_factory=set)
    opening: bool = False

    @property
    def first_pcm_sent(self):
        return self.first_pcm_capture is not None

    @property
    def turn_id(self):
        return self.turn.turn_id if self.turn else None


class _VoiceCall:
    def __init__(self, host, ticket, ws):
        self.host, self.ticket, self.ws = host, ticket, ws
        self.live_captions = False
        options = {'detector_factory': host.detector_factory} if host.detector_factory else {}
        self.capture = TurnSession(str(ticket.call_id), **options)
        self.closed = False
        self.retired = False
        self.epoch = self.revision = self.cursor = 0
        self.status = 'ACTIVE'
        self.manual_input_allowed = False
        self.send_lock = asyncio.Lock()
        self.state_lock = asyncio.Lock()
        self.synthesis_lock = asyncio.Lock()
        self.tasks = set()
        self.response = self.processing = self.receipt = None
        self.pending = None
        self.capture_observation: _CaptureObservation | None = None
        self.last_acknowledged: _Response | None = None
        self.processing_trace = None
        self.awaiting_final = False
        self.recognition_tail: _RecognitionTail | None = None
        self.recovered_turn_id: str | None = None
        self.overlapping_turn = None
        self.customer_speech_turn = None
        self.confirmation_id = None
        self.seen_booking_readback = None

    def start(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def send(self, suffix, *, response=None, **payload):
        event = dict(version='1.0', type='server.' + suffix, event_id=str(uuid4()),
                     call_session_id=str(self.ticket.call_id), occurred_at=datetime.now(UTC).isoformat(),
                     payload=payload)
        async with self.send_lock:
            if self.closed or self.retired or (response is not None and response is not self.response):
                return False
            async with asyncio.timeout(1):
                await self.ws.send_json(event)
        return True

    async def send_telemetry(self, suffix, **payload):
        try:
            async with asyncio.timeout(.05):
                await self.send(suffix, **payload)
        except (ConnectionError, TimeoutError, WebSocketDisconnect, RuntimeError):
            # The existing protocol path owns connection error recovery.
            return

    async def error(self, code, message, action='REPEAT_UTTERANCE'):
        if code == 'REPEAT_UTTERANCE' and self.receipt is not None and not self.receipt[2]:
            code = 'REPEAT_CONFIRMATION'
        instant(f'voice.error.{code.lower()}')
        await self.send('error', code=code, message=message, recovery_action=action, retryable=False,
                        trace_id=str(uuid4()))

    async def sync(self, *, ready=False, telemetry_stage=None):
        async with self.state_lock:
            snapshot, events = await asyncio.to_thread(self.host.backend.state, self.ticket,
                                                       None if ready else self.cursor)
            epoch = snapshot['audio_epoch']
            confirmation_id = snapshot.get('state_snapshot', {}).get('current_confirmation_request_id')
            presentation = self.response.reply.presentation if self.response else None
            stale_booking = (presentation and presentation.binding['purpose'] == 'BOOKING'
                             and presentation.binding['confirmation_request_id'] != confirmation_id)
            if (self.response is not None and epoch == self.epoch and snapshot['status'] == 'ACTIVE'
                    and (self.revision != snapshot['context_revision'] or stale_booking)):
                response, self.response = self.response, None
                with (binding(turn_id=response.turn_id, response_id=response.id),
                      observability.response_context(response.trace, stage='voice.cancel')):
                    instant('voice.cancel.context_changed')
                    instant('voice.response.cancelled')
                await asyncio.to_thread(self.host.backend.interrupt, self.ticket, epoch,
                                        response.id if response.started else None, 'CONTEXT_CHANGED')
                snapshot, events = await asyncio.to_thread(self.host.backend.state, self.ticket, self.cursor)
                epoch = snapshot['audio_epoch']
                confirmation_id = snapshot.get('state_snapshot', {}).get('current_confirmation_request_id')
            changed = (self.revision, self.epoch, self.status, self.confirmation_id) != (
                snapshot['context_revision'], epoch, snapshot['status'], confirmation_id
            )
            if changed or (self.recognition_tail and time.monotonic() - self.recognition_tail.last_received >= IDLE_SECONDS):
                self.recognition_tail = None
            if self.revision != snapshot['context_revision'] or self.confirmation_id != confirmation_id:
                self.receipt = None
            self.revision, self.status = snapshot['context_revision'], snapshot['status']
            self.confirmation_id = confirmation_id
            self.manual_input_allowed = snapshot.get('state_snapshot', {}).get('fallback', {}).get(
                'manual_input_allowed', False)
            if self.epoch != epoch or self.status != 'ACTIVE':
                self.response = self.receipt = None
            if self.status != 'ACTIVE':
                self.capture.discard()
            self.epoch = epoch
            if telemetry_stage:
                outcomes.graph_state(telemetry_stage, snapshot)
            if ready:
                if self.status not in ('ACTIVE', 'WAITING_HUMAN'):
                    raise GsmError(409, 'CALL_NOT_ACTIVE', 'Call ended.')
                self.cursor = snapshot['last_event_seq']
                if await self.send('session.ready', actor_role='CUSTOMER', controller=CONTROLLERS[self.status],
                                   context_revision=self.revision, audio_epoch=self.epoch, last_event_seq=self.cursor,
                                   replay_status='RESYNC_REQUIRED', codec='pcm_s16le', sample_rate_hz=16000,
                                   channels=1, frame_ms=20):
                    instant('voice.session.ready', audio_epoch=self.epoch, revision=self.revision)
                    if observability.client_timing_enabled() and self.status == 'ACTIVE':
                        await self.send_telemetry('telemetry.ready')
            else:
                async with self.send_lock:
                    for event in events:
                        async with asyncio.timeout(1):
                            await self.ws.send_json(jsonable_encoder(event))
                self.cursor = snapshot['last_event_seq']

    async def run(self):
        await self.sync(ready=True)
        if self.host.opening_prompt and self.status == 'ACTIVE':
            epoch = self.epoch
            claim = await asyncio.to_thread(self.host.backend.claim_opening, self.ticket, epoch)
            if claim:
                opening, revision = claim
                if revision != self.revision:
                    await self.sync()
                if self.epoch == epoch and self.revision == revision and self.status == 'ACTIVE':
                    text = DESTINATION_OPENING_PROMPT if opening == 'DEVICE_PICKUP' else self.host.opening_prompt
                    self._start_response(VoiceReply(text), opening=True)
        await self._observe_screen_booking()
        receive = None
        next_sync = time.monotonic() + POLL_SECONDS
        try:
            while not self.closed:
                if self.status in ('ENDED', 'HUMAN_ACTIVE') or self.retired:
                    await _close_socket(self.ws, 1000)
                    return
                if receive is None:
                    receive = asyncio.create_task(_receive(self.ws))
                timeout = max(0, next_sync - time.monotonic())
                idle = self.capture.remaining_idle_seconds
                if idle is not None:
                    timeout = min(timeout, idle)
                await asyncio.wait({receive}, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
                if self.capture.remaining_idle_seconds == 0:
                    with binding(turn_id=UUID(self.capture.active_turn_id)):
                        instant('voice.capture.timeout', received_ms=self.capture.active_sample_count * 1000 / RATE)
                        self.capture.expire()
                        await self.error('INPUT_TIMEOUT', 'Micro đã ngừng gửi âm thanh.')
                if receive.done():
                    message, receive = receive, None
                    try:
                        event = message.result()
                        if UUID(event['call_session_id']) != self.ticket.call_id:
                            raise ValueError('Wrong call')
                        await self.handle(event['type'], event['payload'])
                    except TurnInputError:
                        await self.error('INPUT_INVALID', 'Khung âm thanh không hợp lệ. Bác nói lại giúp em nhé.')
                    except ValueError:
                        await self.error('WIRE_INVALID', 'Sự kiện thoại không hợp lệ.', 'RESYNC')
                if time.monotonic() >= next_sync:
                    await self.sync()
                    await self._observe_screen_booking()
                    next_sync = time.monotonic() + POLL_SECONDS
        finally:
            if receive:
                receive.cancel()
                await asyncio.gather(receive, return_exceptions=True)

    async def cancel(self, reason='BARGE_IN', *, client_requested=False):
        self.recognition_tail = None
        response = self.response
        pending_epoch = self.processing
        if response is None and pending_epoch != self.epoch:
            return
        if response is None:
            with observability.turn_context(self.processing_trace, stage='voice.cancel'):
                instant('voice.cancel.interrupt', wire_finished=False, client_requested=client_requested)
                instant('voice.response.cancelled')
        else:
            with (binding(turn_id=response.turn_id, response_id=response.id),
                  observability.response_context(response.trace, stage='voice.cancel')):
                instant('voice.cancel.interrupt', wire_finished=response.last_index is not None,
                        client_requested=client_requested)
                instant('voice.response.cancelled')
        self.response = self.receipt = None
        try:
            await asyncio.to_thread(self.host.backend.interrupt, self.ticket, self.epoch,
                                    response.id if response and response.started else None, reason)
            await self.sync()
        except (GsmError, DatabaseError):
            self.closed = True
            await self.ws.close(code=1011)

    async def handle(self, kind, payload):
        if kind == 'client.ping':
            await self.send('pong', nonce=payload['nonce'])
            return
        if self.retired or self.status != 'ACTIVE' or payload.get('relay_generation') is not None:
            return
        if kind == 'client.telemetry.playback':
            self.observe_client_playback(payload)
            return
        if self.response and self.response.reply.completed_booking_id and kind not in {
                'client.playback.finished', 'client.interrupt'}:
            return
        tail = self.recognition_tail
        if tail and payload.get('turn_id') == tail.turn_id:
            if kind == 'client.audio.append':
                if not tail.append(payload):
                    self.recognition_tail = None
                return
            if kind == 'client.audio.commit':
                self.recognition_tail = None
        if kind == 'client.interrupt':
            if (self.response and UUID(payload['response_id']) == self.response.id
                    and payload['audio_epoch'] == self.epoch):
                if self.response.reply.completed_booking_id:
                    await self.finish_booking(self.response)
                else:
                    await self.cancel(client_requested=True)
        elif kind == 'client.playback.finished':
            await self.acknowledge(payload)
        elif not self.awaiting_final:
            if kind.startswith('client.audio.'):
                await self.audio(kind, payload)
            elif kind == 'client.text.submit':
                if not self.manual_input_allowed or payload['expected_context_revision'] != self.revision:
                    await self.error('TEXT_UNAVAILABLE', 'Phiên hiện chưa cho phép nhập tay.', 'RESYNC')
                    return
                self.capture.discard()
                await self.cancel()
                self.receipt = None
                self.submit(uuid4(), None, payload['text'], False)

    def observe_client_playback(self, payload):
        stage = payload['stage']
        eligible = ((self.last_acknowledged,) if stage == 'playback_completed'
                    else (self.response, self.last_acknowledged))
        for response in eligible:
            if (response is not None and response.trace is not None and response.first_pcm_sent
                    and str(response.id) == payload['response_id']
                    and response.epoch == self.epoch == payload['audio_epoch']):
                if stage not in response.timing_stages:
                    response.timing_stages.add(stage)
                    with binding(turn_id=response.turn_id, response_id=response.id):
                        observability.client_playback(response.trace, payload)
                return

    async def audio(self, kind, payload):
        tid = payload['turn_id']
        if kind.endswith('.start'):
            started = time.perf_counter()
            tail, self.recognition_tail = self.recognition_tail, None
            prefix = ()
            if (tail and tail.offered and payload.get('continuation_of') == tail.turn_id and tid != tail.turn_id
                    and self.receipt is None and self.response is None
                    and time.monotonic() - tail.last_received < IDLE_SECONDS):
                prefix = tail.frames
                self.recovered_turn_id = tid
                with binding(turn_id=UUID(tid)):
                    instant('voice.capture.recovered', pcm_ms=len(prefix) * FRAME_SECONDS * 1000)
            with binding(turn_id=UUID(tid)):
                with span('voice.capture.start'):
                    if not await self.host.prepare_capture():
                        self.closed = True
                        await self.ws.close(code=1011)
                        return
                    previous = self.capture.active_turn_id
                    decisions = self.capture.start(tid, prefix)
                    if (observability.client_timing_enabled() and self.capture.active_turn_id == tid
                            and tid != previous):
                        self.capture_observation = _CaptureObservation(
                            tid, started, detector_ms=round((time.perf_counter() - started) * 1000, 2),
                            prefixed=bool(prefix),
                        )
                    if self.receipt and not self.receipt[2] and self.capture.active_turn_id == tid and tid != previous:
                        self.capture.begin_manual_confirmation()
        elif kind.endswith('.append'):
            started = time.perf_counter()
            try:
                pcm = base64.b64decode(payload['pcm_s16le_base64'], validate=True)
            except ValueError:
                self.capture.discard()
                raise TurnInputError('Invalid base64') from None
            detector_started = time.perf_counter()
            decisions = self.capture.append(tid, payload['chunk_index'], pcm)
            capture = self.capture_observation
            if capture is not None and capture.turn_id == tid:
                capture.last_pcm = started
                if capture.first_pcm is None:
                    capture.first_pcm = started
                capture.frames += 1
                capture.detector_ms += (time.perf_counter() - detector_started) * 1000
        else:
            started = time.perf_counter()
            after_sample = self.receipt[1] if self.receipt and self.receipt[0] == tid else None
            decisions = self.capture.commit(tid, payload['last_chunk_index'], after_sample=after_sample)
            capture = self.capture_observation
            if capture is not None and capture.turn_id == tid:
                capture.detector_ms += (time.perf_counter() - started) * 1000
        for decision in decisions:
            if decision.kind == 'overlong':
                self.receipt = self.recognition_tail = None
                continue
            agent_busy = self.response is not None or self.processing == self.epoch
            response = self.response
            presentation = response.reply.presentation if response else None
            booking_readback = presentation is not None and presentation.binding['purpose'] == 'BOOKING'
            # Let the final summary finish despite mic activity. Explicit client.interrupt still works.
            auto_barge_in = self.host.auto_barge_in and not booking_readback
            first_sample = decision.speech_start
            if decision.reason == 'manual_pcm' and decision.pcm is not None:
                first_sample = decision.decision_sample - len(decision.pcm) // 2
            before_audio = response is not None and not response.first_pcm_sent
            if response is not None and response.first_pcm_capture is not None:
                capture_id, sample_count = response.first_pcm_capture
                before_audio = capture_id == tid and first_sample is not None and first_sample < sample_count
            if decision.kind != 'onset':
                capture = self.capture_observation
                if capture is not None and capture.turn_id == tid and decision.kind == 'utterance':
                    capture.endpoint = time.perf_counter()
                    if decision.reason != 'manual_pcm' and decision.speech_end:
                        capture.sample_wait_ms = round((decision.decision_sample - decision.speech_end) * 1000 / RATE, 2)
                        if not capture.prefixed:
                            capture.speech_end_sample = decision.speech_end
                if self.customer_speech_turn == tid:
                    self.customer_speech_turn = None
                with binding(turn_id=UUID(tid), response_id=self.response.id if self.response else None):
                    instant(
                        f'voice.endpoint.{decision.reason}',
                        wait_ms=(0 if decision.reason == 'manual_pcm' else
                                 round((decision.decision_sample - (decision.speech_end or 0)) * 1000 / RATE, 2)),
                        pcm_ms=round(len(decision.pcm or b'') * 500 / RATE, 2),
                        overlap=agent_busy or self.overlapping_turn == tid,
                    )
            if self.overlapping_turn == tid or before_audio or (not auto_barge_in and agent_busy):
                if decision.kind == 'onset':
                    self.overlapping_turn = tid
                else:
                    self.overlapping_turn = None
                    await self.error('WAIT_FOR_AGENT', 'Đợi trợ lý nói xong rồi hãy nói lại.')
                continue
            if decision.kind == 'onset':
                self.customer_speech_turn = tid
                with binding(turn_id=UUID(tid)):
                    instant('voice.input.started')
                await self.send('input.started', turn_id=tid, speaker='CUSTOMER')
                if auto_barge_in:
                    await self.cancel()
            elif decision.kind == 'utterance':
                proof = self.receipt
                heard = bool(proof and tid != self.recovered_turn_id
                             and (proof[0] != tid or (first_sample is not None and first_sample >= proof[1])))
                if self.response is not None or self.processing == self.epoch:
                    await self.cancel()
                    heard = False
                if not heard:
                    self.receipt = None
                if (decision.reason == 'silence' and kind == 'client.audio.append' and not agent_busy
                        and proof is None and self.confirmation_id is None):
                    self.recognition_tail = _RecognitionTail(tid, payload['chunk_index'] + 1)
                self.submit(UUID(tid), decision.pcm, None, heard)
            elif decision.kind == 'repeat':
                with binding(turn_id=UUID(tid)):
                    message = ('Câu vừa rồi quá dài. Bác nói lại ngắn gọn nhé.'
                               if decision.reason == 'max_duration' else 'Chưa nhận được câu đầy đủ. Bác nói lại giúp em nhé.')
                    await self.error('REPEAT_UTTERANCE', message)

    def submit(self, turn_id, pcm, text, heard):
        if self.closed:
            return
        self.awaiting_final = True
        with binding(turn_id=turn_id):
            instant('voice.turn.submitted', audio=pcm is not None, queued=self.processing is not None)
        request = (turn_id, self.epoch, pcm, text, heard)
        if observability.client_timing_enabled():
            capture = self.capture_observation
            if capture is None or capture.turn_id != str(turn_id) or capture.endpoint is None:
                capture = None
            request += ((time.perf_counter(), capture),)
        if self.processing is not None:
            self.pending = request
        else:
            self.processing = self.epoch
            self.start(self.process(request))

    def _ready_for_screen_booking(self):
        speaking = self.customer_speech_turn is not None and self.customer_speech_turn == self.capture.active_turn_id
        return (not self.closed and self.status == 'ACTIVE' and self.response is None
                and self.processing is None and not self.awaiting_final and not speaking)

    async def _observe_screen_booking(self):
        if not self.confirmation_id or not self._ready_for_screen_booking():
            return
        revision, confirmation_id, epoch = self.revision, self.confirmation_id, self.epoch
        key = (revision, confirmation_id)
        if key == self.seen_booking_readback:
            return
        scope = VoiceScope(self.ticket.actor_id, self.ticket.call_id, epoch)

        def still_current():
            return self._ready_for_screen_booking() and (self.revision, self.confirmation_id, self.epoch) == (
                revision, confirmation_id, epoch,
            )

        try:
            reply = await asyncio.to_thread(self.host.graph.screen_booking_reply, scope, revision, confirmation_id)
        except (GsmError, DatabaseError):
            return
        if reply is None:
            if still_current():
                self.seen_booking_readback = key
            return
        presentation = reply.presentation
        if presentation is None:
            return
        scheduled = False
        try:
            if (not still_current() or presentation.revision != revision
                    or presentation.binding.get('purpose') != 'BOOKING'
                    or presentation.binding.get('confirmation_request_id') != confirmation_id):
                return
            claim = await asyncio.to_thread(self.host.backend.claim_booking_readback, self.ticket, epoch,
                                            presentation, can_claim=still_current)
            if not still_current():
                return
            if claim == 'claimed':
                self._start_response(reply, screen_booking_scope=scope)
                scheduled = True
            elif claim == 'already_claimed':
                self.seen_booking_readback = key
        except (GsmError, DatabaseError):
            pass
        finally:
            if not scheduled:
                await asyncio.to_thread(self.host.graph.discard_screen_booking_offer, scope, presentation)

    def _start_response(self, reply, turn=None, *, screen_booking_scope=None, opening=False):
        self.recognition_tail = None
        if (presentation := reply.presentation) and presentation.binding['purpose'] == 'BOOKING':
            self.seen_booking_readback = (presentation.revision, presentation.binding['confirmation_request_id'])
        response = _Response(uuid4(), self.epoch, reply, turn, screen_booking_scope=screen_booking_scope, opening=opening)
        response.trace = observability.new_response_trace(self.ticket.call_id, response.id)
        response.speech_end_sample = observability.speech_end_sample()
        self.response = response
        with observability.response_context(response.trace):
            instant('voice.response.scheduled')
        self.start(self.play(response))

    async def process(self, request):
        while request is not None and not self.closed:
            tid, epoch, pcm, text, heard = request[:5]
            measurements, end_sample = {}, None
            if len(request) > 5:
                submitted, capture = request[5]
                started = time.perf_counter()
                measurements['queue_ms'] = round((started - submitted) * 1000, 2)
                if capture is not None:
                    measurements.update(capture.export(submitted))
                    end_sample = capture.speech_end_sample
            trace_turn = None
            self.processing = epoch
            try:
                if epoch != self.epoch:
                    continue
                with (binding(turn_id=tid), observability.voice_turn(
                    self.ticket.call_id, tid, epoch, measurements=measurements, speech_end=end_sample,
                )):
                    trace_turn = self.processing_trace = observability.current_turn()
                    instant('voice.turn.processing')
                    if pcm is not None:
                        with span('voice.stt'):
                            result = await self.host.stt.transcribe(pcm_to_wav(pcm))
                        text = result.transcript.strip()
                    if self.closed or epoch != self.epoch:
                        observability.turn_outcome('stale')
                        continue
                    if pcm is not None:
                        semantic.emit('stt.final', transcript=text, source='websocket',
                                      reason='utterance_transcribed')
                    detail('voice.stt_detail' if pcm is not None else 'voice.text_detail', transcript=text)
                    self.awaiting_final = False
                    if not text or not text.strip() or len(text) > 2000:
                        observability.turn_outcome('no_usable_text')
                        instant('voice.stt.no_usable_text')
                        tail = self.recognition_tail
                        if not text and tail and tail.turn_id == str(tid) and tail.frames:
                            tail.offered = True
                            await self.send('input.retry', turn_id=str(tid))
                        else:
                            self.recognition_tail = None
                        await self.error('REPEAT_UTTERANCE', 'Chưa nghe rõ. Bác nói lại giúp em nhé.')
                        continue
                    self.recognition_tail = None
                    with span('voice.final_journal'):
                        created = await asyncio.to_thread(self.host.backend.final, self.ticket, epoch, tid)
                    with span('voice.state.before_graph'):
                        await self.sync(telemetry_stage='before_graph')
                    if not created or self.closed or epoch != self.epoch or self.status != 'ACTIVE':
                        observability.turn_outcome('not_active')
                        continue
                    if self.live_captions and pcm is not None:
                        await self.send('transcript.caption', speaker='CUSTOMER', text=text, audio_epoch=epoch)
                    playback_receipt_present = self.receipt is not None
                    heard = heard and playback_receipt_present
                    instant('voice.playback.before_graph', playback_ack=heard,
                            playback_receipt_present=playback_receipt_present)
                    self.receipt = None
                    if not heard:
                        with span('graph.db.discard_playback'):
                            await asyncio.to_thread(self.host.graph.discard_playback, self.ticket.call_id)
                    turn = FinalTurn(self.ticket.actor_id, self.ticket.call_id, epoch, tid, text)
                    with span('voice.graph'):
                        reply = await asyncio.to_thread(self.host.graph.run, turn)
                    with span('voice.state.after_graph'):
                        await self.sync(telemetry_stage='after_graph')
                    current = (
                        reply and reply.text and epoch == self.epoch and self.status == 'ACTIVE' and not self.closed
                        and (reply.presentation is None or reply.presentation.revision == self.revision)
                    )
                    if current:
                        self._start_response(reply, turn)
                        observability.turn_outcome('reply_started')
                    elif reply and reply.text:
                        observability.turn_outcome('suppressed')
                        instant('voice.reply.suppressed')
                    else:
                        observability.turn_outcome('no_reply')
            except ServiceError as error:
                self.recognition_tail = None
                self.receipt = None
                if not self.closed and epoch == self.epoch and self.status == 'ACTIVE':
                    with observability.turn_context(trace_turn):
                        await asyncio.to_thread(self.host.backend.allow_text, self.ticket, self.revision)
                        await self.sync()
                    with binding(turn_id=tid), observability.turn_context(trace_turn, stage='voice.turn.recovery'):
                        instant('voice.turn.failed')
                        semantic.emit('voice.error', where='turn', error_class=type(error).__name__,
                                      error_code=f'{error.service}.{error.code}')
                        if error.service == 'STT' and error.code == 'local_quota':
                            instant('voice.stt.failure.local_quota')
                            await self.error('VOICE_TURN_FAILED', 'Đã hết hạn mức nhận dạng của bản local. Bác có thể nhập tay.')
                        else:
                            await self.error('VOICE_TURN_FAILED', 'Chưa xử lý được câu nói. Bác có thể nói lại hoặc nhập tay.')
            except (DatabaseError, GsmError) as error:
                self.receipt = None
                if semantic.granted():
                    with binding(turn_id=tid), observability.turn_context(trace_turn):
                        semantic.emit('voice.error', where='turn', error_class=type(error).__name__,
                                      error_code=error.data.get('code') if isinstance(error, GsmError) else None)
                with binding(turn_id=tid):
                    await self.error('VOICE_TURN_FAILED', 'Chưa xử lý được câu nói. Bác có thể nói lại.')
            except (ConnectionError, TimeoutError, WebSocketDisconnect):
                with binding(turn_id=tid), observability.turn_context(trace_turn, stage='voice.transport.failure'):
                    instant('voice.transport.failed')
                self.closed = True
                await self.ws.close(code=1011)
            finally:
                self.processing = self.processing_trace = None
                request, self.pending = self.pending, None
                if request is None:
                    self.awaiting_final = False

    async def acknowledge(self, payload):
        async with self.send_lock:
            response = self.response
            if (self.closed or self.status != 'ACTIVE' or response is None or response.id != UUID(payload['response_id'])
                    or response.epoch != self.epoch or self.epoch != payload['audio_epoch']
                    or response.last_index != payload['last_chunk_index']):
                return
            presentation = response.reply.presentation
            stale = presentation and (presentation.revision != self.revision or (
                presentation.binding['purpose'] == 'BOOKING'
                and presentation.binding['confirmation_request_id'] != self.confirmation_id
            ))
            if not stale:
                self.response = None
        if stale:
            await self.confirmation_status(response, 'UNAVAILABLE')
            return
        if response.trace is not None:
            self.last_acknowledged = response
            with observability.response_context(response.trace, stage='voice.playback.accepted_ack'):
                instant('voice.playback.completed')
        if response.reply.completed_booking_id:
            await self.finish_booking(response)
            return
        with (binding(turn_id=response.turn_id, response_id=response.id),
              observability.response_context(response.trace)):
            instant('voice.playback.ack', last_chunk_index=response.last_index)
            scope = response.screen_booking_scope or response.turn
            if scope is not None and presentation:
                record = (self.host.graph.screen_booking_playback_finished if response.screen_booking_scope is not None
                          else self.host.graph.playback_finished)
                candidate_list = presentation.candidate_list is not None
                stage = ('voice.playback.slot_prompt_ack' if presentation.binding['purpose'] == 'ROUTE_SLOTS'
                         else 'voice.playback.receipt')
                if candidate_list:
                    recorded = await asyncio.to_thread(record, scope, response.id, presentation)
                else:
                    with span(stage):
                        recorded = await asyncio.to_thread(record, scope, response.id, presentation)
                current = (recorded and not self.closed and self.status == 'ACTIVE' and self.epoch == response.epoch
                           and self.revision == presentation.revision)
                if current:
                    self.receipt = (self.capture.active_turn_id, self.capture.active_sample_count, candidate_list)
                if candidate_list:
                    instant('voice.playback.candidate_list_ack', recorded=bool(current), audio_epoch=response.epoch,
                            context_revision=presentation.revision)
                elif current:
                    self.capture.begin_manual_confirmation()
                    await self.confirmation_status(response, 'READY')
                else:
                    await self.confirmation_status(response, 'UNAVAILABLE')

    async def finish_booking(self, response):
        await asyncio.to_thread(self.host.backend.finish_booked_call, self.ticket, response.epoch,
                                response.reply.completed_booking_id)
        await self.sync()

    async def confirmation_status(self, response, status):
        presentation = response.reply.presentation
        if presentation and presentation.candidate_list is None:
            await self.send('input.confirmation', response_id=str(response.id), audio_epoch=response.epoch,
                            context_revision=presentation.revision, status=status)

    async def play(self, response):
        with binding(turn_id=response.turn_id, response_id=response.id), observability.playback(response.id, response.trace):
            await self._play(response)

    async def _tts_frames(self, response, phrases, buffered_pcm):
        if buffered_pcm is not None:
            for offset in range(0, len(buffered_pcm), FRAME_BYTES):
                yield buffered_pcm[offset:offset + FRAME_BYTES]
            return
        remainder = b''
        async with self.synthesis_lock:
            for phrase in phrases:
                if response is not self.response or self.closed:
                    return
                with span('voice.tts'):
                    async with aclosing(self.host.tts.stream_pcm(phrase)) as stream:
                        async for chunk in stream:
                            pcm = remainder + chunk
                            aligned = len(pcm) // FRAME_BYTES * FRAME_BYTES
                            for offset in range(0, aligned, FRAME_BYTES):
                                yield pcm[offset:offset + FRAME_BYTES]
                            remainder = pcm[aligned:]
        if remainder:
            yield remainder

    async def _play(self, response):
        try:
            with span('voice.tts.queue'):
                await self.synthesis_lock.acquire()
            try:
                if response is not self.response or self.closed:
                    return
                presentation = response.reply.presentation
                if (response.turn is not None and presentation and presentation.binding['purpose'] == 'BOOKING'):
                    try:
                        claim = await asyncio.to_thread(self.host.backend.claim_booking_readback, self.ticket,
                                                        response.epoch, presentation)
                    except (GsmError, DatabaseError):
                        claim = 'stale'
                    if claim == 'stale' or response is not self.response or self.closed:
                        if response is self.response:
                            self.response = None
                        return
                response.started = True
                if response.turn_id is not None and response.speech_end_sample is not None:
                    await self.send_telemetry('telemetry.speech_end', response=response, response_id=str(response.id),
                                    audio_epoch=response.epoch, turn_id=str(response.turn_id),
                                    speech_end_sample=response.speech_end_sample)
                await self.send('response.started', response=response, response_id=str(response.id),
                                audio_epoch=response.epoch, kind='AGENT_TTS')
                instant('voice.response.started')
                if response is not self.response or self.closed:
                    return
                spoken_text = clean_address_mentions(response.reply.text)
                if semantic.granted():
                    try:
                        reply_presentation = response.reply.presentation
                        with binding(turn_id=response.turn_id, response_id=response.id), \
                                observability.response_context(response.trace):
                            semantic.emit('reply.sent', text=spoken_text, has_presentation=reply_presentation is not None,
                                          purpose=reply_presentation.binding.get('purpose') if reply_presentation
                                          else ('GREETING' if response.opening else 'REPLY'))
                    except Exception:
                        pass  # QA telemetry must never alter the spoken response
                phrases = wrap(spoken_text, width=360, break_long_words=False, break_on_hyphens=False)
                buffered_pcm = None
                cached_opening = response.opening and self.host.opening_tts is not None
                if cached_opening or getattr(self.host.tts, 'streaming_enabled', False) is not True:
                    synthesize = self.host.opening_tts if cached_opening else self.host.tts.synthesize
                    chunks = []
                    for phrase in phrases:
                        if self.closed or response is not self.response:
                            return
                        with span('voice.tts'):
                            audio = await synthesize(phrase)
                        try:
                            with span('voice.wav_to_pcm'):
                                chunks.append(wav_to_pcm(audio.data))
                        except (wave.Error, ValueError, EOFError):
                            raise ServiceError('TTS', 'invalid_audio') from None
                    buffered_pcm = b''.join(chunks)
            finally:
                self.synthesis_lock.release()
            if response is not self.response or self.closed:
                return
            payload = dict(response_id=str(response.id), audio_epoch=response.epoch)
            index = -1
            async with aclosing(self._tts_frames(response, phrases, buffered_pcm)) as frames:
                async for pcm in frames:
                    if response is not self.response or self.closed:
                        return
                    index += 1
                    if index == 0:
                        await self.confirmation_status(response, 'READING')
                        if self.live_captions:
                            await self.send('transcript.caption', response=response, speaker='AGENT',
                                            text=spoken_text, audio_epoch=response.epoch)
                        frame_deadline = time.perf_counter()
                    if index >= PLAYBACK_LEAD_FRAMES:
                        now = time.perf_counter()
                        # Keep a steady wire cadence even when the scheduler oversleeps a frame.
                        frame_deadline = max(frame_deadline + FRAME_SECONDS, now - PLAYBACK_LEAD_FRAMES * FRAME_SECONDS)
                        await asyncio.sleep(max(0., frame_deadline - now))
                    frame = base64.b64encode(pcm.ljust(FRAME_BYTES, b'\x00')).decode()
                    if not await self.send('audio.chunk', response=response, **payload, chunk_index=index,
                                           pcm_s16le_base64=frame):
                        return
                    if index == 0:
                        response.first_pcm_capture = (self.capture.active_turn_id, self.capture.active_sample_count)
                        instant('voice.first_chunk')
            if response is not self.response or self.closed:
                return
            if index == -1:
                raise ServiceError('TTS', 'invalid_audio')
            if await self.send('response.finished', response=response, **payload, last_chunk_index=index):
                response.last_index = index
                instant('voice.response.finished', frame_count=index + 1)
        except ServiceError as error:
            await self._report_tts_failure(response, error.code)
        except (ConnectionError, TimeoutError, WebSocketDisconnect):
            instant('voice.transport.failed')
            instant('voice.response.failed')
            self.closed = True
            await self.ws.close(code=1011)

    async def _report_tts_failure(self, response, code='unknown'):
        if response is not self.response:
            return
        revision = self.revision
        safe_codes = {'authentication', 'connection', 'invalid_audio', 'invalid_text', 'local_quota',
                      'provider_error', 'provider_quota', 'timeout'}
        instant(f"voice.tts.failure.{code if code in safe_codes else 'unknown'}")
        instant('voice.response.failed')
        try:
            if response.reply.completed_booking_id:
                await self.finish_booking(response)
                return
            # An interrupt can replace the response while the send lock is held.
            reported = await self.send('error', response=response, code='TTS_FAILED', message='Không phát được lời đáp.',
                                       recovery_action='RETURN_TO_CALL', retryable=False, trace_id=str(uuid4()))
            if reported and not self.manual_input_allowed:
                await self._grant_tts_fallback(response, revision)
        except (ConnectionError, TimeoutError, WebSocketDisconnect):
            self.closed = True
            await self.ws.close(code=1011)
        finally:
            if response is self.response:
                self.response = None

    async def _grant_tts_fallback(self, response, revision):
        def can_grant():
            return (not self.closed and self.response is response and self.status == 'ACTIVE'
                    and self.epoch == response.epoch and self.revision == revision)

        if not can_grant():
            return
        try:
            granted = await asyncio.to_thread(
                self.host.backend.allow_text, self.ticket, revision,
                expected_audio_epoch=response.epoch, can_grant=can_grant,
            )
            if granted and can_grant():
                await self.sync()
        except (GsmError, DatabaseError):
            pass  # The call may have changed ownership or revision while TTS was running.

    async def close(self):
        self.closed = True
        self.recognition_tail = None
        self.capture.close()
        if self.response or self.processing is not None:
            # The row lock orders disconnect against a booking already in its transaction.
            try:
                if self.response is not None:
                    with (binding(turn_id=self.response.turn_id, response_id=self.response.id),
                          observability.response_context(self.response.trace, stage='voice.cancel')):
                        instant('voice.cancel.reconnected')
                        instant('voice.response.cancelled')
                else:
                    with observability.turn_context(self.processing_trace, stage='voice.cancel'):
                        instant('voice.cancel.reconnected')
                        instant('voice.response.cancelled')
                response_id = self.response.id if self.response and self.response.started else None
                await asyncio.to_thread(self.host.backend.interrupt, self.ticket, self.epoch,
                                        response_id, 'RECONNECTED')
            except (GsmError, DatabaseError):
                pass  # Backend authority and idempotency still govern any transaction that began.
        self.response = self.receipt = None
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await asyncio.to_thread(
            self.host.graph.close, self.ticket.call_id,
            reconnect_customer_id=self.ticket.actor_id if self.status != 'ENDED' else None,
        )


@dataclass
class _RelayTurn:
    id: str
    next_input: int = 0
    last_pcm: bytes | None = None
    response_id: str | None = None
    next_output: int = 0
    interrupted: bool = False

    def binding(self, epoch):
        return dict(response_id=self.response_id, audio_epoch=epoch)


class _HumanSocket:
    """A consent-bound socket with no agent capture, providers or journaled PCM."""

    def __init__(self, room, ticket, ws, retire_agent):
        self.room, self.ticket, self.ws = room, ticket, ws
        self.retire_agent = retire_agent
        self.turn: _RelayTurn | None = None
        now = time.monotonic()
        self.ingress_credit = float(RELAY_INGRESS_BURST)
        self.ingress_at = now
        self.ingress_frames: deque[float] = deque()
        self.forward_credit = float(RELAY_BURST)
        self.forward_at = now
        self.logged_drop = False

    async def receive(self):
        event = await _receive(self.ws)
        now = time.monotonic()
        within_budget = event['type'] != 'client.audio.append' or self.admit_frame(now)
        return event, now, within_budget

    def admit_frame(self, received_at: float) -> bool:
        self.ingress_credit = min(
            RELAY_INGRESS_BURST,
            self.ingress_credit + (received_at - self.ingress_at) * RELAY_INGRESS_BURST_REFILL,
        )
        self.ingress_at = received_at
        frames = self.ingress_frames
        cutoff = received_at - RELAY_INGRESS_WINDOW
        while frames and frames[0] <= cutoff:
            frames.popleft()
        if len(frames) >= RELAY_INGRESS_WINDOW_FRAMES:
            _VOICE_LOG.info('Human relay ingress limit role=%s window_frames=%d burst_credit=%d',
                            self.ticket.role, len(frames), self.ingress_credit)
            raise ValueError('Excess relay frames')
        frames.append(received_at)
        if self.ingress_credit < 1:
            return False
        self.ingress_credit -= 1
        return True

    def should_forward_frame(self, received_at: float) -> bool:
        now = time.monotonic()
        self.forward_credit = min(RELAY_BURST, self.forward_credit + (now - self.forward_at) * RELAY_RATE)
        self.forward_at = now
        if self.forward_credit >= 1 and now - received_at <= RELAY_MAX_QUEUE_AGE:
            self.forward_credit -= 1
            return True
        if not self.logged_drop:
            _VOICE_LOG.info('Human relay dropped PCM role=%s queue_ms=%d', self.ticket.role, (now - received_at) * 1000)
            self.logged_drop = True
        return False

    async def send(self, suffix, **payload):
        event = dict(version='1.0', type='server.' + suffix, event_id=str(uuid4()),
                     call_session_id=str(self.ticket.call_id), occurred_at=datetime.now(UTC).isoformat(),
                     payload=payload)
        try:
            async with asyncio.timeout(.25):
                await self.ws.send_json(event)
        except RuntimeError:
            if getattr(self.ws, 'application_state', None) != WebSocketState.DISCONNECTED:
                raise
            raise WebSocketDisconnect() from None

    async def run(self):
        await self.room.join(self)
        receive = asyncio.create_task(self.receive())
        next_check = time.monotonic() + POLL_SECONDS
        try:
            while True:
                await asyncio.wait({receive}, timeout=max(0., next_check - time.monotonic()))
                if receive.done():
                    event, received_at, within_budget = receive.result()
                    if UUID(event['call_session_id']) != self.ticket.call_id:
                        raise ValueError('Wrong call')
                    # Read at most one event ahead of the handler. Stamp it
                    # before this event's room lock, SQL and peer send.
                    receive = asyncio.create_task(self.receive())
                    await self.room.handle(self, event['type'], event['payload'], received_at, within_budget=within_budget)
                if time.monotonic() >= next_check:
                    async with self.room.lock:
                        async with self.room.authorized(self):
                            pass
                    next_check = time.monotonic() + POLL_SECONDS
        finally:
            receive.cancel()
            await asyncio.gather(receive, return_exceptions=True)


class _HumanRoom:
    """Serialize membership, generation changes and peer-only forwarding."""

    def __init__(self, backend):
        self.backend = backend
        self.lock = asyncio.Lock()
        self.participants: dict[str, _HumanSocket] = {}
        self.generation: str | None = None
        self.connections = 0
        self.db = None

    def peer(self, participant):
        role = 'OPERATOR' if participant.ticket.role == 'CUSTOMER' else 'CUSTOMER'
        return self.participants.get(role)

    @asynccontextmanager
    async def authorized(self, participant, peer=None, *, ready=False):
        # Keep the database row locks until the bounded send has completed.
        # A resolve ordered after this transaction cannot leak subsequent PCM.
        if self.db is None:
            self.db = await asyncio.to_thread(self.backend.open_human_connection)
        try:
            state = await asyncio.to_thread(self.backend.human_state, self.db, participant.ticket,
                                            peer.ticket if peer else None, ready=ready)
            yield state
        except BaseException:
            await asyncio.to_thread(self.db.rollback)
            raise
        else:
            await asyncio.to_thread(self.db.commit)

    async def close(self):
        if self.db is not None:
            await asyncio.to_thread(self.db.close)

    async def join(self, participant):
        async with self.lock:
            ticket = participant.ticket
            if ticket.role in self.participants:
                raise unauthorized()
            peer = self.peer(participant)
            async with self.authorized(participant, peer, ready=True) as (revision, cursor):
                participant.retire_agent(ticket.call_id)
                await participant.send('session.ready', actor_role=ticket.role, controller='HUMAN',
                                       context_revision=revision, audio_epoch=ticket.epoch, last_event_seq=cursor,
                                       replay_status='RESYNC_REQUIRED', codec='pcm_s16le', sample_rate_hz=16000,
                                       channels=1, frame_ms=20)
                self.participants[ticket.role] = participant
                if peer:
                    self.generation = str(uuid4())
                    for endpoint in (peer, participant):
                        endpoint.turn = None
                        await endpoint.send('human.peer', audio_epoch=ticket.epoch, relay_generation=self.generation)
            outcomes.human_peer('paired' if peer else 'joined', ticket.call_id, len(self.participants))

    async def leave(self, participant):
        async with self.lock:
            await self._remove(participant)

    async def _remove(self, participant):
        role = participant.ticket.role
        if self.participants.get(role) is not participant:
            return
        del self.participants[role]
        participant.turn = None
        self.generation = None
        peer = self.peer(participant)
        outcomes.human_peer('left', participant.ticket.call_id, len(self.participants))
        if peer:
            peer.turn = None
            try:
                await peer.send('human.peer', audio_epoch=peer.ticket.epoch, relay_generation=None)
            except (WebSocketDisconnect, ConnectionError, TimeoutError):
                await _close_socket(peer.ws, 1011)

    @asynccontextmanager
    async def forward(self, participant, peer):
        try:
            async with self.authorized(participant, peer):
                yield
        except (WebSocketDisconnect, ConnectionError, TimeoutError):
            # A slow or vanished receiver must not disconnect the other endpoint.
            await self._remove(peer)
            await _close_socket(peer.ws, 1011)

    async def handle(self, participant, kind, payload, received_at, *, within_budget=True):
        async with self.lock:
            if self.participants.get(participant.ticket.role) is not participant:
                return
            if kind == 'client.ping':
                await participant.send('pong', nonce=payload['nonce'])
                return
            peer = self.peer(participant)
            if not peer or self.generation is None:
                return
            if kind == 'client.interrupt':
                turn = peer.turn
                if (turn and turn.response_id == payload['response_id']
                        and participant.ticket.epoch == payload['audio_epoch']):
                    async with self.authorized(participant, peer):
                        turn.interrupted = True
                return
            if not kind.startswith('client.audio.') or payload.get('relay_generation') != self.generation:
                return
            turn = participant.turn
            turn_id = payload['turn_id']
            if kind == 'client.audio.start':
                if turn is None:
                    async with self.authorized(participant, peer):
                        participant.turn = _RelayTurn(turn_id)
                return
            if turn is None or turn.id != turn_id:
                return
            if kind == 'client.audio.commit':
                if turn.next_input == 0 or payload['last_chunk_index'] != turn.next_input - 1:
                    raise ValueError('Invalid relay commit')
                async with self.forward(participant, peer):
                    participant.turn = None
                    if turn.response_id and not turn.interrupted:
                        await peer.send('response.finished', **turn.binding(peer.ticket.epoch),
                                        last_chunk_index=turn.next_output - 1)
                return
            index = payload['chunk_index']
            pcm = payload['pcm_s16le_base64']
            decoded = base64.b64decode(pcm, validate=True)
            if index < turn.next_input:
                if index == turn.next_input - 1 and decoded != turn.last_pcm:
                    raise ValueError('Conflicting relay frame')
                return
            if index != turn.next_input or len(decoded) != FRAME_BYTES:
                raise ValueError('Invalid relay frame')
            turn.last_pcm = decoded
            turn.next_input += 1
            if not within_budget or turn.interrupted or not participant.should_forward_frame(received_at):
                return
            async with self.forward(participant, peer):
                if time.monotonic() - received_at > RELAY_MAX_QUEUE_AGE:
                    return
                if turn.response_id is None:
                    turn.response_id = str(uuid4())
                    await peer.send('response.started', **turn.binding(peer.ticket.epoch), kind='HUMAN_AUDIO')
                await peer.send('audio.chunk', **turn.binding(peer.ticket.epoch),
                                chunk_index=turn.next_output, pcm_s16le_base64=pcm)
                turn.next_output += 1


class VoiceHost:
    """Serve one agent customer or one consent-bound pair per call."""

    def __init__(self, backend, graph, stt, tts, *, origins, auto_barge_in=False, detector_factory=None,
                 opening_prompt=None, opening_tts=None, live_captions=False, pilot_caption_origin='', human_only=False):
        self.backend, self.graph, self.stt, self.tts = backend, graph, stt, tts
        self.origins, self.auto_barge_in, self.detector_factory = origins, auto_barge_in, detector_factory
        self.opening_prompt = opening_prompt
        self.opening_tts = opening_tts
        self.live_captions = live_captions
        self.pilot_caption_origin = pilot_caption_origin
        self.human_only = human_only
        self.calls = {}
        self.human_rooms: dict[UUID, _HumanRoom] = {}
        self.nlu = None
        self.jev = None
        self._detector_load: asyncio.Task[bool] | None = None

    async def prepare_capture(self) -> bool:
        """Share one background Silero model load across socket captures."""
        if self.detector_factory is not None:
            return True
        task = self._detector_load
        if task is None or task.cancelled() or (task.done() and not task.result()):
            task = self._detector_load = asyncio.create_task(self._load_detector())
        return await asyncio.shield(task)

    @staticmethod
    async def _load_detector() -> bool:
        try:
            with span('voice.detector.load'):
                await asyncio.to_thread(SileroStream, online=True)
        except Exception:
            instant('voice.detector.unavailable')
            return False
        return True

    def close(self):
        """Release provider clients at FastAPI shutdown."""
        for resource in (self.stt, self.tts, self.nlu, self.jev):
            if resource is not None:
                resource.close()

    def _retire_agent(self, call_id):
        agent = self.calls.get(call_id)
        if agent is not None:
            agent.retired = True
            agent.response = agent.receipt = None
            agent.capture.discard()
            for task in agent.tasks:
                task.cancel()

    async def handle(self, ws: WebSocket):
        origin = ws.headers.get('origin')
        if origin not in self.origins:
            await _close_socket(ws, 1008)
            return
        await ws.accept()
        call = human = None
        try:
            async with asyncio.timeout(5):
                event = await _receive(ws)
                if event['type'] != 'client.session.start':
                    raise ValueError('Missing start')
                call_id = UUID(event['call_session_id'])
                ticket = await asyncio.to_thread(self.backend.authenticate, call_id, event['payload']['ticket'], origin)
            if getattr(ticket, 'invitation_id', None) is not None:
                room = self.human_rooms.get(call_id)
                if room is None:
                    if len(self.human_rooms) >= MAX_HUMAN_ROOMS or len(self.calls) + len(self.human_rooms) >= 128:
                        raise unauthorized()
                    room = self.human_rooms[call_id] = _HumanRoom(self.backend)
                human = _HumanSocket(room, ticket, ws, self._retire_agent)
                room.connections += 1
                await human.run()
                return
            if (self.human_only or ticket.role != 'CUSTOMER' or call_id in self.calls or call_id in self.human_rooms
                    or len(self.calls) + len(self.human_rooms) >= 128):
                await _close_socket(ws, 1008)
                return
            call = _VoiceCall(self, ticket, ws)
            call.live_captions = (
                self.live_captions and ws.client is not None and ws.client.host in LOOPBACK_HOSTS
                and ws.url.hostname in LOOPBACK_HOSTS and urlsplit(origin).hostname in LOOPBACK_HOSTS
            ) or (
                ws.url.scheme == 'wss' and origin == self.pilot_caption_origin == f'https://{ws.url.netloc}'
            )
            self.calls[call_id] = call
            with binding(call_id=call_id), observability.authenticated_call(
                call_id, ws.headers.get('x-gsm-synthetic-marker', ''),
            ):
                semantic.emit('voice.interaction', stage='voice.session.audio_config', source='websocket',
                              metrics={'codec': 'pcm_s16le', 'sample_rate_hz': RATE,
                                       'frame_bytes': FRAME_BYTES, 'channels': 1})
                await call.run()
        except WebSocketDisconnect:
            pass
        except (GsmError, ValueError, TimeoutError) as error:
            if human is not None:
                reason = (
                    'participant_authorization' if isinstance(error, GsmError)
                    else 'timeout' if isinstance(error, TimeoutError)
                    else _HUMAN_POLICY_REASONS.get(str(error), 'invalid_wire_input')
                )
                _VOICE_LOG.info('Human relay policy close reason=%s role=%s', reason, human.ticket.role)
            await _close_socket(ws, 1008)
        except (ConnectionError, DatabaseError):
            await _close_socket(ws, 1011)
        finally:
            if human is not None:
                with CancelScope(shield=True):
                    try:
                        await human.room.leave(human)
                    finally:
                        human.room.connections -= 1
                        if human.room.connections == 0:
                            self.human_rooms.pop(call_id, None)
                            await human.room.close()
            if call is not None:
                try:
                    with binding(call_id=call_id):
                        await call.close()
                        instant('voice.session.closed')
                finally:
                    self.calls.pop(call_id, None)


def configured_host(settings, *, nlu_client=None):
    """Build the opted-in, single-process voice runtime without invoking providers."""
    from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
    from src.agents.voice_address_judge import checked_lookup
    from src.agents.voice_booking_graph import VoiceBookingGraph
    from src.services.voice_booking.audit import VoiceAuditLog
    from src.services.voice_booking.deepseek import DeepSeekBookingClient
    from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage
    from src.services.voice_booking.gsm_backend import GsmVoiceBackend
    from src.services.voice_booking.jev import JevClient
    from src.services.voice_booking.stt import GoogleCloudSttAdapter
    from src.services.voice_booking.support import ROOT, setting
    from src.services.voice_booking.tts import GoogleCloudTtsAdapter

    usage_dir = Path(setting('GSM_VOICE_USAGE_DIR') or ROOT / '.venv')
    config = GoogleVoiceSettings.from_env(setting)
    usage = GoogleVoiceUsage(usage_dir / 'voice-booking/google-usage.jsonl',
                             stt_seconds=config.stt_limit_seconds, tts_characters=config.tts_limit_characters,
                             disable_tts_local_cap=config.disable_tts_local_cap,
                             disable_stt_local_cap=config.disable_stt_local_cap)
    nlu = nlu_client if nlu_client is not None else DeepSeekBookingClient(ledger=usage_dir / 'deepseek-nlu-usage.jsonl')
    use_jev_map = settings.gsm_map_provider == 'VIETMAP' and settings.gsm_nlu_map_judge_provider == 'JEV'
    use_jev_consent = settings.gsm_nlu_consent_provider == 'JEV'
    jev = JevClient(ledger=nlu.ledger) if use_jev_map or use_jev_consent else None
    understanding = GsmVoiceUnderstanding(nlu, jev_consent=jev if use_jev_consent else None)
    address_lookup = None
    parallel_address_lookup = None
    if settings.gsm_map_provider == "VIETMAP":
        judge_client = jev if use_jev_map else nlu

        def address_lookup(transcript, role, query):
            return checked_lookup(judge_client, transcript, role, query)
        if use_jev_map:
            parallel_address_lookup = address_lookup
        elif nlu_client is None:
            def parallel_address_lookup(transcript, role, query):
                with nlu.parallel_address_requests():
                    return address_lookup(transcript, role, query)
    audit = VoiceAuditLog(Path(setting('GSM_VOICE_AUDIT_LOG') or usage_dir / 'voice-booking/audit.jsonl'),
                          provider=understanding._provider, model=getattr(nlu, 'model', 'unknown'))
    tts = GoogleCloudTtsAdapter(config, usage, static_texts=(OPENING_PROMPT, DESTINATION_OPENING_PROMPT))
    host = VoiceHost(
        GsmVoiceStore(), VoiceBookingGraph(understanding, GsmVoiceBackend(),
                                          verify_booking_consent=understanding.verify_booking_consent,
                                          verify_route_consent=understanding.verify_route_consent,
                                          address_lookup=address_lookup, parallel_address_lookup=parallel_address_lookup,
                                          structured_dialogue=setting("GSM_STRUCTURED_DIALOGUE") == "1",
                                          audit=audit),
        GoogleCloudSttAdapter(config, usage), tts,
        origins={origin.strip() for origin in settings.cors_origins.split(',') if origin.strip()},
        auto_barge_in=setting('GSM_VOICE_AUTO_BARGE_IN') == '1',
        opening_prompt=OPENING_PROMPT,
        opening_tts=tts.synthesize_static,
        live_captions=settings.app_env == 'development' and setting('GSM_VOICE_LIVE_CAPTIONS') == '1',
        pilot_caption_origin=setting('GSM_VOICE_PILOT_CAPTION_ORIGIN') if settings.app_env == 'production' else '',
    )
    host.nlu = nlu
    host.jev = jev
    return host
