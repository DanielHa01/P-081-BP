"""Local RTC adapter for the existing configured VoiceHost."""

import asyncio
import json
import time
from base64 import b64decode, b64encode
from copy import copy
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4, uuid5

from starlette.websockets import WebSocketDisconnect

from src.gsm import livekit_sessions as sessions
from src.gsm.auth import now
from src.gsm.tickets import Ticket
from src.gsm.voice import rtc_consent_session
from src.observability import runtime as observability
from src.services.voice_booking.host import GsmVoiceStore, _VoiceCall
from src.services.voice_booking.timing import binding, detail, instant
from src.services.voice_booking.turn_session import FRAME_BYTES


class LiveKitStore(GsmVoiceStore):
    """Fence the existing host journal and snapshot with the current RTC owner."""

    def __init__(self, session_id):
        self.session_id = session_id

    def _call(self, db, ticket, *, lock=False):
        call = super()._call(db, ticket, lock=lock)
        owner = sessions.owner_for(db, call)
        if (not sessions._live(owner) or owner['transport'] != 'LIVEKIT' or owner['owner_id'] != self.session_id
                or owner['actor_id'] != ticket.actor_id or call['audio_epoch'] != ticket.epoch):
            raise sessions.stale()
        return call

    def interrupt(self, ticket, epoch, response_id, reason):
        # The session API owns RTC epoch/release. No WS playback proof exists.
        return None

    def allow_text(self, ticket, revision, *, expected_audio_epoch=None, can_grant=None):
        # The RTC path reports the error without granting WS fallback.
        return False


class Output:
    """Forward only realtime PCM and control. Keep transcripts inside the local inspector."""

    def __init__(self, websocket):
        self.websocket = websocket
        self.playback = None
        self.finished_at = None

    async def send_json(self, event):
        kind = event.get('type')
        if kind == 'server.response.started' and self.playback:
            await self.websocket.send_json({'type': 'rtc.playback.started', **self.playback})
        elif kind == 'server.audio.chunk':
            await self.websocket.send_bytes(b64decode(event['payload']['pcm_s16le_base64'], validate=True))
        elif kind == 'server.response.finished':
            payload = event['payload']
            if self.playback:
                self.finished_at = time.monotonic()
            await self.websocket.send_json({
                'type': kind, 'response_id': payload['response_id'],
                'audio_epoch': payload['audio_epoch'], 'last_chunk_index': payload['last_chunk_index'],
            })
        elif kind in {'server.session.ready', 'server.error'}:
            await self.websocket.send_json({'type': kind})

    async def close(self, *, code):
        await self.websocket.close(code=code)


class LiveKitCall(_VoiceCall):
    """Reuse VoiceHost capture and response state with a transport-only drain barrier."""

    def __init__(self, host, ticket, sink, session_id, consent_enabled):
        super().__init__(host, ticket, sink)
        self.session_id = session_id
        self.ordinal = 0
        self.chunk_index = 0
        self.dropped_frames = 0
        self.consent_enabled = consent_enabled
        self.browser_ack_busy = False
        self.drained_response = None

    def submit(self, turn_id, pcm, text, heard):
        if not self.awaiting_final and self.processing is None and self.response is None and pcm is not None:
            super().submit(turn_id, pcm, None, self.consent_enabled and heard)

    def _start_response(self, reply, turn=None, *, screen_booking_scope=None, opening=False):
        if turn is None or (reply.completed_booking_id is not None and not self.consent_enabled):
            return
        detail('voice.rtc_reply_detail', text=reply.text)
        super()._start_response(reply if self.consent_enabled else replace(reply, presentation=None), turn)
        self.ws.finished_at = None
        self.drained_response = None
        if self.response and self.consent_enabled and (reply.presentation or reply.completed_booking_id):
            presentation = reply.presentation
            self.bind_browser_playback(presentation.binding.get('confirmation_request_id') if presentation else None)
        else:
            self.ws.playback = None

    def bind_browser_playback(self, confirmation_id):
        self.ws.playback = dict(
            response_id=str(self.response.id), audio_epoch=self.response.epoch, context_revision=self.revision,
            confirmation_request_id=confirmation_id, playback_id=str(uuid4()),
        )

    async def feed(self, pcm):
        if len(pcm) != FRAME_BYTES:
            raise ValueError('Invalid LiveKit PCM frame')
        if self.browser_ack_busy or self.awaiting_final or self.processing is not None or self.response is not None:
            self.dropped_frames += 1
            return
        turn_id = self.capture.active_turn_id
        if turn_id is None:
            await self.sync()
            if self.closed or self.status != 'ACTIVE':
                raise sessions.stale()
            self.ordinal += 1
            turn_id = str(uuid5(self.session_id, f'gsm08-livekit-turn-{self.ordinal}'))
            self.chunk_index = 0
            self.recovered_turn_id = self.customer_speech_turn = self.overlapping_turn = None
            with binding(turn_id=turn_id):
                instant('voice.rtc.first_pcm', ordinal=self.ordinal, audio_epoch=self.epoch, revision=self.revision)
            await self.audio('client.audio.start', {'turn_id': turn_id})
        await self.audio('client.audio.append', {
            'turn_id': turn_id, 'chunk_index': self.chunk_index,
            'pcm_s16le_base64': b64encode(pcm).decode('ascii'),
        })
        self.chunk_index += 1

    async def drain(self, message):
        if (not isinstance(message, dict)
                or set(message) != {'type', 'response_id', 'audio_epoch', 'last_chunk_index'}
                or message['type'] != 'rtc.audio.drained'
                or type(message['audio_epoch']) is not int or type(message['last_chunk_index']) is not int):
            raise ValueError('Invalid LiveKit drain control')
        async with self.send_lock:
            response = self.response
            if (self.closed or self.status != 'ACTIVE' or response is None or response.last_index is None
                    or message['response_id'] != str(response.id)
                    or message['audio_epoch'] != response.epoch or response.epoch != self.epoch
                    or message['last_chunk_index'] != response.last_index):
                raise sessions.stale()
            if self.ws.playback:
                self.drained_response = response.id
            else:
                self.response = None
                self.capture.discard()
                self.recognition_tail = self.capture_observation = self.receipt = None
            with binding(turn_id=response.turn_id, response_id=response.id):
                instant('voice.rtc.output_drained', ordinal=self.ordinal, audio_epoch=self.epoch,
                        revision=self.revision, frames=response.last_index + 1, dropped_frames=self.dropped_frames)
            self.dropped_frames = 0

    async def browser_ack(self, actor_id, message):
        response, playback = self.response, self.ws.playback
        if (
            not self.consent_enabled or self.browser_ack_busy or actor_id != self.ticket.actor_id
            or self.closed or response is None or not playback or self.drained_response != response.id
            or message != {**playback, 'last_chunk_index': response.last_index}
            or self.ws.finished_at is None
            or not (response.last_index + 1) * .02 <= time.monotonic() - self.ws.finished_at <= 90
        ):
            raise sessions.stale()
        self.browser_ack_busy = True
        try:
            await self.sync()
            if response is not self.response or self.closed or self.status != 'ACTIVE':
                raise sessions.stale()
            self.capture.discard()
            self.recognition_tail = self.capture_observation = self.receipt = None
            with (binding(call_id=self.ticket.call_id, turn_id=response.turn_id, response_id=response.id),
                  observability.authenticated_call(self.ticket.call_id, '', getattr(self, 'session_id', None))):
                await self._apply_browser_ack(response, message)
                instant('voice.rtc.browser_playback_accepted', ordinal=self.ordinal, **{
                    key: playback[key] for key in ('audio_epoch', 'context_revision', 'confirmation_request_id')
                })
        finally:
            self.browser_ack_busy = False

    async def _apply_browser_ack(self, response, message):
        scope = rtc_consent_session.set(self.session_id)
        try:
            await self.acknowledge(message)
            if self.response is response or (response.reply.presentation and self.receipt is None):
                raise sessions.stale()
        finally:
            rtc_consent_session.reset(scope)

    async def finish_booking(self, response):
        # The committed booking was announced before this browser acknowledgment.
        # Closing the call can revoke the RTC owner, so do not sync through that owner afterward.
        await asyncio.to_thread(self.host.backend.finish_booked_call, self.ticket, response.epoch,
                                response.reply.completed_booking_id)
        self.status = 'ENDED'


async def run_turn(host, websocket, call_id, session_id, actor_id, epoch, consent_enabled=False, *, call_type=LiveKitCall):
    """Run serial VAD turns within one room generation."""
    active = websocket.app.state.rtc_pipeline_calls
    if call_id in active:
        raise sessions.stale()
    adapted = copy(host)
    adapted.backend = LiveKitStore(session_id)
    ticket = Ticket(actor_id, call_id, 'CUSTOMER', epoch, now() + timedelta(seconds=45))
    call = call_type(adapted, ticket, Output(websocket), session_id, consent_enabled)
    active[call_id] = call
    scope = rtc_consent_session.set(session_id if consent_enabled else None)
    try:
        with binding(call_id=call_id), observability.authenticated_call(call_id, '', session_id):
            await call.sync(ready=True)
            while not call.closed:
                if call.ws.finished_at is not None and call.response and time.monotonic() - call.ws.finished_at > 90:
                    raise TimeoutError('RTC browser playback not acknowledged')
                message = await websocket.receive()
                if message['type'] == 'websocket.disconnect':
                    raise WebSocketDisconnect(message['code'])
                if (pcm := message.get('bytes')) is not None:
                    await call.feed(pcm)
                elif (control := message.get('text')) is not None:
                    await call.drain(json.loads(control))
    finally:
        # The graph is call-scoped. A new session cannot start while old cleanup is active.
        cleanup = asyncio.create_task(call.close())
        cleanup.add_done_callback(lambda _: active.pop(call_id))
        rtc_consent_session.reset(scope)
        await asyncio.shield(cleanup)
