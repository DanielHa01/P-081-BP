"""Committed native voice turns through the existing GSM booking graph."""

import asyncio
import time
from contextlib import suppress
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4, uuid5

from src.gsm import livekit_sessions as sessions
from src.gsm.address_labels import clean_address_mentions
from src.gsm.auth import GsmError, now
from src.gsm.tickets import Ticket
from src.gsm.voice import native_booking_playback, native_route_session
from src.observability import runtime as observability
from src.observability import semantic
from src.services.voice_booking.gsm_turns import FinalTurn, Presentation
from src.services.voice_booking.livekit_turn import LiveKitStore
from src.services.voice_booking.timing import binding, detail, span


@dataclass
class Readback:
    response_id: UUID
    turn: FinalTurn
    presentation: Presentation
    issued: float
    drained_at: float | None = None
    first_frame_at: float | None = None
    packet: dict | None = None
    frames: int = 0
    generation: int = 0


class NativeDialogue:
    """Serial graph calls and scoped browser playback acknowledgments."""

    def __init__(self, graph, call_id, scope, owner, read_state, *, booking_qa=False):
        self.graph, self.call_id, self.scope = graph, call_id, scope
        self.owner, self.read_state = owner, read_state
        self.store = LiveKitStore(scope.session_id)
        self.lock = asyncio.Lock()
        self.generation = 0
        self.last_played = False
        self.pending = None
        self.closed = False
        self.booking_offer_returned = False
        self.booking_qa = booking_qa
        self.booking_ack_ns = None
        self.presentation_ack_ns = None
        self.booking_ack_response = None
        self.booking_finished = False
        self.inflight = None
        self.last_response_id = None
        self._trace = None
        self.response_trace = None

    def _semantic(self, event, *, turn_id=None, response_id=None, **fields):
        """Report under this session's grant and the turn's trace; never alters dialogue behavior."""
        try:
            if not semantic.channel():
                return
            with (binding(call_id=self.call_id, turn_id=turn_id, response_id=response_id),
                  observability.authenticated_call(self.call_id, '', self.scope.session_id),
                  observability.turn_context(self._trace)):
                semantic.emit(event, **fields)
        except Exception:
            pass

    def _current(self):
        state, owner = self.read_state(self.call_id, self.scope)
        if (self.closed or owner != self.owner or state['consent_enabled'] != self.booking_qa
                or state['interrupt_requested'] or not (state.get('native_graph') or state.get('native_graph_qa'))):
            raise sessions.stale()
        return state

    def _run(self, message):
        state = self._current()
        epoch = state['audio_epoch']
        if message.audio_epoch != epoch:
            raise sessions.stale()
        turn_id = uuid5(self.scope.session_id, f'gsm08-livekit-turn-{message.generation}')
        turn = FinalTurn(self.owner, self.call_id, epoch, turn_id, message.transcript.strip())
        ticket = Ticket(self.owner, self.call_id, 'CUSTOMER', epoch, now() + timedelta(seconds=45))
        token = native_route_session.set(self.scope.session_id)
        try:
            with (binding(call_id=self.call_id, turn_id=turn_id),
                  observability.authenticated_call(self.call_id, '', self.scope.session_id),
                  observability.voice_turn(self.call_id, turn_id, epoch)):
                self._trace = observability.current_turn()
                with span('voice.final_journal'):
                    if not self.store.final(ticket, epoch, turn_id):
                        raise sessions.stale()
                observability.native_event('turn_committed', self.call_id, self.scope.session_id,
                                           generation=message.generation, audio_epoch=epoch)
                # Recorded only after the journal accepted this final: a rejected/stale one is not evidence.
                semantic.emit('stt.final', transcript=message.transcript, generation=message.generation, source='native',
                              reason='worker_final_committed')
                semantic.emit('turn.link', rtc_session_id=str(self.scope.session_id), generation=message.generation,
                              speech_audio_epoch=message.audio_epoch, linked=True)
                if not self.last_played:
                    with span('graph.db.discard_playback'):
                        self.graph.discard_playback(self.call_id, preserve_context=True)
                start = time.perf_counter()
                with span('voice.graph'):
                    reply = self.graph.run(turn)
                elapsed = (time.perf_counter() - start) * 1000
                current = self._current()
                if current['audio_epoch'] != epoch or (reply and reply.completed_booking_id and not self.booking_qa):
                    raise sessions.stale()
                if reply:
                    detail('voice.rtc_reply_detail', text=reply.text)
                observability.turn_outcome('reply_started' if reply and reply.text else 'no_reply')
        finally:
            native_route_session.reset(token)
        return turn, reply, current, elapsed

    async def turn(self, message):
        async with self.lock:
            if (self.closed or self.booking_finished or (self.booking_offer_returned and not self.booking_qa)
                    or message.generation <= self.generation or not message.transcript.strip()):
                raise sessions.stale()
            # A failed or disconnected request is never retried as another graph call.
            self.generation = message.generation
            self.pending = None
            if self.booking_offer_returned:
                # The loopback worker stamps VAD onset on the same monotonic clock.
                # Leave a margin for VAD detection of speech that started during playback.
                self.last_played = (self.booking_ack_ns is not None and message.speech_started_ns is not None
                                    and self.booking_ack_ns + 200_000_000 < message.speech_started_ns <= time.monotonic_ns())
            elif self.presentation_ack_ns is not None:
                self.last_played = (message.speech_started_ns is not None
                                    and self.presentation_ack_ns < message.speech_started_ns <= time.monotonic_ns())
            self.booking_ack_ns = None
            self.presentation_ack_ns = None
            self.booking_ack_response = None
            self.inflight = asyncio.create_task(asyncio.to_thread(self._run, message))
            try:
                turn, reply, state, elapsed = await asyncio.shield(self.inflight)
            finally:
                if self.inflight.done():
                    self.inflight = None
            self.last_played = False
            response_id = uuid4()
            revision = state['context_revision']
            if reply and not reply.completed_booking_id:
                expected = reply.presentation.revision if reply.presentation else reply.route_prompt_revision
                if expected is not None and expected != revision:
                    reply = None
            presentation = reply.presentation if reply else None
            purpose = presentation.binding['purpose'] if presentation else None
            self.booking_offer_returned = purpose == 'BOOKING'
            self.booking_finished = bool(reply and reply.completed_booking_id)
            packet = None
            if presentation and presentation.revision == revision and (purpose != 'BOOKING' or self.booking_qa):
                self.pending = Readback(response_id, turn, presentation, time.monotonic())
                # Use the finite browser renderer for dialogue presentations too.
                # The RTP track cannot prove which response the browser finished.
                if self.booking_qa:
                    self.pending.generation = message.generation
                    packet = self.pending.packet = {
                        'type': 'rtc.playback.started', 'response_id': str(response_id), 'playback_id': str(uuid4()),
                        'audio_epoch': turn.audio_epoch, 'context_revision': revision,
                        'confirmation_request_id': presentation.binding.get('confirmation_request_id'),
                    }
            self.last_response_id = response_id
            with observability.turn_context(self._trace):
                self.response_trace = observability.new_response_trace(self.call_id, response_id)
            with observability.response_context(self.response_trace, stage='voice.native.reply',
                                                attributes={'gsm.audio_epoch': turn.audio_epoch,
                                                            'gsm.context_revision': revision}):
                observability.native_event('reply_prepared', self.call_id, self.scope.session_id,
                                           response_id=response_id, generation=message.generation,
                                           audio_epoch=turn.audio_epoch, revision=revision)
            self._semantic('reply.sent', turn_id=turn.turn_id, response_id=response_id,
                           rtc_session_id=str(self.scope.session_id), generation=message.generation,
                           text=clean_address_mentions(reply.text) if reply else '', purpose=purpose or 'REPLY',
                           ack_required=self.pending is not None, booking_playback=packet,
                           has_presentation=presentation is not None)
            return {
                'turn_id': str(turn.turn_id), 'response_id': str(response_id),
                'audio_epoch': turn.audio_epoch, 'context_revision': revision,
                'text': clean_address_mentions(reply.text) if reply else '',
                'purpose': purpose, 'ack_required': self.pending is not None,
                'booking_playback': packet, 'booking_finished': self.booking_finished,
                **({'request_device_location': True} if reply and reply.device_location_revision == revision else {}),
                'graph_ms': round(elapsed, 1),
                **({'trace_link': link} if (link := observability.native_trace_link(self._trace)) else {}),
            }

    async def playout(self, message):
        try:
            applied = await self._playout(message)
        except BaseException as error:
            self._semantic('playback.ack', response_id=message.response_id, path='playout', accepted=False,
                           reason=error.data.get('code') if isinstance(error, GsmError) else type(error).__name__)
            raise
        self._semantic('playback.ack', response_id=message.response_id, path='playout', accepted=bool(applied),
                       reason=None if applied else 'ignored_not_pending', interrupted=message.interrupted,
                       playback_seconds=message.playback_seconds)

    async def _playout(self, message):
        """True only when the playout changed the dialogue; a mismatching/unknown one is ignored, as before."""
        async with self.lock:
            item = self.pending
            if item is None or item.response_id != message.response_id:
                return False
            if (message.interrupted and not message.playback_seconds
                    and item.presentation.binding['purpose'] in {'GENERAL_PLACE', 'ROUTE'}):
                # A suppressed reply sent no audio. It cannot be the question the customer answered.
                self.graph.discard_playback(self.call_id)
                self.pending = None
                return True
            if item.packet is not None:
                return False
            if message.interrupted or item.drained_at is not None:
                self.pending = None
                return True
            if time.monotonic() - item.issued < message.playback_seconds:
                raise sessions.stale()
            item.drained_at = time.monotonic()
            return True

    async def booking_drain(self, message):
        try:
            await self._booking_drain(message)
        except BaseException as error:
            self._semantic('playback.ack', response_id=message.response_id, path='booking_drain', accepted=False,
                           reason=error.data.get('code') if isinstance(error, GsmError) else type(error).__name__)
            raise
        self._semantic('playback.ack', response_id=message.response_id, path='booking_drain', accepted=True,
                       frames=message.frames)

    async def _booking_drain(self, message):
        async with self.lock:
            item = self.pending
            if (not self.booking_qa or item is None or item.packet is None
                    or item.response_id != message.response_id or item.drained_at is not None):
                raise sessions.stale()
            item.drained_at = time.monotonic()
            item.frames = message.frames

    async def booking_first_frame(self, message):
        """Record, once, when the worker (never the browser) sent the first frame of this exact readback."""
        async with self.lock:
            item = self.pending
            if (not self.booking_qa or item is None or item.packet is None or item.response_id != message.response_id
                    or item.drained_at is not None or item.first_frame_at is not None
                    or item.generation != self.generation):
                raise sessions.stale()
            item.first_frame_at = time.monotonic()
        self._semantic('playback.ack', response_id=message.response_id, path='booking_first_frame', accepted=True)

    async def cancel_booking_readback(self, response_id, *, frames=None):
        async with self.lock:
            if self.pending and self.pending.packet and self.pending.response_id == response_id:
                if frames == 0 and self.pending.presentation.binding['purpose'] in {'GENERAL_PLACE', 'ROUTE'}:
                    self.graph.discard_playback(self.call_id)
                self.pending = None
                self._semantic('voice.interaction', response_id=response_id, source='api',
                               stage='voice.response.cancelled', metrics={'booking_readback': True})

    async def booking_ack(self, actor_id, body):
        await self._reported_ack('booking_ack', self._booking_ack, actor_id, body)

    async def _reported_ack(self, path, handler, actor_id, body):
        try:
            await handler(actor_id, body)
        except BaseException as error:
            if actor_id == self.owner and body.session_id == self.scope.session_id:
                observability.native_event('playback_ack_rejected', self.call_id, self.scope.session_id,
                                           audio_epoch=body.audio_epoch,
                                           status=error.status if isinstance(error, GsmError) else 503)
            self._semantic('playback.ack', response_id=body.response_id, path=path, accepted=False,
                           reason=error.data.get('code') if isinstance(error, GsmError) else type(error).__name__)
            raise
        self._semantic('playback.ack', response_id=body.response_id, path=path, accepted=True,
                       last_chunk_index=getattr(body, 'last_chunk_index', None))

    async def _booking_ack(self, actor_id, body):
        async with self.lock:
            item = self.pending
            if (not self.booking_qa or actor_id != self.owner or body.session_id != self.scope.session_id
                    or item is None or item.packet is None or item.drained_at is None or item.generation != self.generation
                    or any(str(getattr(body, key)) != str(value) for key, value in item.packet.items() if key != 'type')
                    or body.last_chunk_index != item.frames - 1
                    or not item.frames * .02 <= time.monotonic() - (
                        item.first_frame_at if item.first_frame_at is not None else item.drained_at)
                    or time.monotonic() - item.drained_at > 90):
                raise sessions.stale()
            self.pending = None
            await asyncio.to_thread(self._acknowledge, item)
            if item.presentation.binding['purpose'] == 'BOOKING':
                self.booking_ack_ns = time.monotonic_ns()
            else:
                self.presentation_ack_ns = time.monotonic_ns()
            self.booking_ack_response = item.response_id

    def _acknowledge(self, item):
        state = self._current()
        if (state['audio_epoch'], state['context_revision']) != (item.turn.audio_epoch, item.presentation.revision):
            raise sessions.stale()
        token = native_route_session.set(self.scope.session_id)
        playback = native_booking_playback.set({
            'playback_id': item.packet['playback_id'], 'speech_generation': item.generation, 'frames': item.frames,
        } if item.packet and item.presentation.binding['purpose'] == 'BOOKING' else None)
        try:
            with (binding(call_id=self.call_id, turn_id=item.turn.turn_id, response_id=item.response_id),
                  observability.authenticated_call(self.call_id, '', self.scope.session_id),
                  observability.response_context(self.response_trace, stage='voice.native.playback_ack',
                                                 attributes={'gsm.audio_epoch': item.turn.audio_epoch})):
                if not self.graph.playback_finished(item.turn, item.response_id, item.presentation):
                    raise sessions.stale()
                observability.native_event('playback_ack_accepted', self.call_id, self.scope.session_id,
                                           response_id=item.response_id, audio_epoch=item.turn.audio_epoch,
                                           revision=item.presentation.revision)
        finally:
            native_booking_playback.reset(playback)
            native_route_session.reset(token)

    async def browser_ack(self, actor_id, body):
        await self._reported_ack('browser_ack', self._browser_ack, actor_id, body)

    async def _browser_ack(self, actor_id, body):
        async with self.lock:
            item = self.pending
            if (actor_id != self.owner or self.scope.session_id != body.session_id
                    or item is None or item.packet is not None or item.response_id != body.response_id or item.drained_at is None
                    or item.presentation.binding['purpose'] == 'BOOKING'
                    or (body.audio_epoch, body.context_revision) != (item.turn.audio_epoch, item.presentation.revision)
                    or time.monotonic() - item.drained_at > 30):
                raise sessions.stale()
            self.pending = None
            await asyncio.to_thread(self._acknowledge, item)
            self.last_played = True

    async def close(self):
        async with self.lock:
            self.closed = True
            try:
                chan = semantic.channel()
                if chan is not None:
                    chan.revoke(self.call_id, self.scope.session_id)  # a newer RTC owner may already hold the call
            except Exception:
                pass                                  # cleanup below must run regardless
            if self.inflight is not None:
                with suppress(Exception):
                    await asyncio.shield(self.inflight)
            await asyncio.to_thread(self.graph.close, self.call_id)
