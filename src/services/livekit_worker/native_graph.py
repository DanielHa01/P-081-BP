"""Native QA commits and playback through an authenticated dialogue socket."""

import asyncio
import json
import logging
import time
from base64 import b64encode
from uuid import uuid4

from aiohttp import WSMsgType

from src.observability import worker as worker_telemetry
from src.services.voice_booking.gsm_turns import ROUTE_OPENINGS

from .application_events import publish
from .authority import InvalidScopeError

logger = logging.getLogger(__name__)
_CLOSE_TYPES = {WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED, WSMsgType.ERROR}


class DialogueClosedError(InvalidScopeError):
    """The dialogue socket closed or broke the strict request/reply protocol."""

    def __init__(self, label):
        super().__init__("native dialogue " + label)
        self.label = label


_PEER_CLOSE_LABELS = {1000: "peer_normal", 1001: "peer_going_away", 1002: "peer_protocol", 1006: "peer_abnormal",
                      1008: "peer_policy", 1009: "peer_too_large", 1011: "peer_server_error"}


class DialogueSocket:
    """Own every read of the dialogue socket so control frames are answered while a reply plays.

    One reader task is the only caller of ``receive``; aiohttp answers server pings there, so a
    long playout no longer starves keepalive. ``send_json`` opens exactly one reply slot and keeps
    it until ``receive_json`` consumes it, so a fast reply is never lost. A second text frame, a
    frame with no open slot, malformed or binary data, a timeout or a close fails the socket
    closed. Only a numeric close code and a fixed diagnostic label are retained, never peer text.
    """

    def __init__(self, socket):
        self._socket = socket
        self._pending = None
        self._failure = None
        self._voided = False
        self._reader = None
        self.closed = asyncio.Event()
        self.close_code = None
        self.close_reason = None

    def start(self):
        self._reader = asyncio.create_task(self._read())

    async def aclose(self):
        """Cancel and await the reader; never leave it running past the socket."""
        reader, self._reader = self._reader, None
        if reader is not None:
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)
        self._fail(DialogueClosedError("local_close"))

    def info(self):
        """Numeric code and fixed label only; never payloads, tokens, transcripts or peer text."""
        return {"code": self.close_code, "reason": self.close_reason}

    def _fail(self, error, *, discard=False):
        if self._failure is None:
            self._failure = error
            self.close_reason = error.label
        pending = self._pending
        if pending is None:
            pass
        elif not pending.done():
            pending.set_exception(self._failure)
            pending.exception()
        elif discard:
            # A protocol violation voids an unconsumed reply instead of delivering it.
            self._voided = True
            voided = asyncio.get_running_loop().create_future()
            voided.set_exception(self._failure)
            voided.exception()
            self._pending = voided
        self.closed.set()

    async def _read(self):
        try:
            while True:
                message = await self._socket.receive()
                if message.type is WSMsgType.TEXT:
                    pending = self._pending
                    if pending is None or pending.done():
                        raise DialogueClosedError("unsolicited_reply")
                    try:
                        payload = json.loads(message.data)
                    except ValueError:
                        raise DialogueClosedError("invalid_reply") from None
                    pending.set_result(payload)
                elif message.type in _CLOSE_TYPES:
                    code = message.data if message.type is WSMsgType.CLOSE else self._socket.close_code
                    code = code if isinstance(code, int) and 1000 <= code <= 4999 else None
                    self.close_code = code
                    raise DialogueClosedError(_PEER_CLOSE_LABELS.get(code, "peer_close") if code is not None else "peer_close")
                else:
                    raise DialogueClosedError("invalid_frame")
        except asyncio.CancelledError:
            raise
        except DialogueClosedError as error:
            self._fail(error, discard=error.label in {"unsolicited_reply", "invalid_reply", "invalid_frame"})
        except Exception:
            self._fail(DialogueClosedError("reader_error"))

    async def send_json(self, data):
        if self._failure is not None:
            raise self._failure
        if self._pending is not None:
            raise DialogueClosedError("request_overlap")
        self._pending = asyncio.get_running_loop().create_future()
        try:
            await self._socket.send_json(data)
        except (ConnectionError, RuntimeError):
            self._fail(DialogueClosedError("send_failed"))
            raise self._failure from None

    async def receive_json(self, timeout):
        pending = self._pending
        if pending is None:
            raise self._failure or DialogueClosedError("reply_without_request")
        try:
            reply = await asyncio.wait_for(pending, timeout)
            if self._voided:
                # A duplicate frame resolved the waiter's future before the swap; never return it.
                raise self._failure
            return reply
        except TimeoutError:
            self._fail(DialogueClosedError("reply_timeout"))
            raise
        finally:
            if self._pending is pending:
                self._pending = None

    async def guard(self, awaitable):
        """Run a long wait, failing immediately if the socket is or becomes closed."""
        if self.closed.is_set():
            if asyncio.iscoroutine(awaitable):
                awaitable.close()
            raise self._failure
        work = asyncio.ensure_future(awaitable)
        closed = asyncio.ensure_future(self.closed.wait())
        try:
            await asyncio.wait({work, closed}, return_when=asyncio.FIRST_COMPLETED)
            if self.closed.is_set():
                raise self._failure
            return work.result()
        finally:
            for task in (work, closed):
                task.cancel()
            await asyncio.gather(work, closed, return_exceptions=True)


async def _interruptible_audio(stream, current):
    """Close local synthesis promptly when a finite response loses ownership."""
    while current():
        pending = asyncio.create_task(anext(stream, None))
        try:
            while current() and not pending.done():
                await asyncio.wait({pending}, timeout=.02)
            if not current() or (audio := pending.result()) is None:
                return
        finally:
            if not pending.done():
                pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
        yield audio


class _FinitePlaybackInterruption:
    """Expose finite browser playback to the pinned Agents 1.9 recognition lifecycle."""

    def __init__(self, session):
        self.session = session
        self.activity = session._activity if session.options.interruption["mode"] == "adaptive" else None
        self.started = False
        self.interrupted = False

    def start(self):
        activity = self.activity
        if activity is None or not activity.interruption_enabled:
            return
        self.started = True
        self.session.on("overlapping_speech", self._verdict)
        started_at = time.time()
        self.session._update_agent_state("speaking")
        activity._audio_recognition._on_start_of_agent_speech(started_at)
        activity._disable_vad_interruption_soon()

    def _verdict(self, event):
        if event.is_interruption:
            self.interrupted = True

    def cancelled(self, generation_changed):
        activity = self.activity
        return self.interrupted or (generation_changed and (
            not self.started or not activity.interruption_enabled
            or activity.interruption_by_audio_activity_enabled
        ))

    def awaiting_verdict(self):
        return self.started and self.activity._audio_recognition._transcript_gate_active

    def close(self):
        if self.started:
            self.session.off("overlapping_speech", self._verdict)
            self.activity._on_end_of_agent_speech(ended_at=time.time())
            self.session._update_agent_state("listening")


async def booking_playback(media, socket, reply, generation, turns=None):
    interruption = _FinitePlaybackInterruption(media.session)
    try:
        return await _booking_playback(media, socket, reply, generation, turns, interruption)
    finally:
        interruption.close()


async def _booking_playback(media, socket, reply, generation, turns, interruption):
    """Deliver the exact offer through the existing finite browser playback path."""
    packet = reply['booking_playback']
    response_id, playback_id = packet['response_id'], packet['playback_id']

    async def control(kind, **fields):
        await socket.send_json({'type': kind, 'response_id': response_id, **fields})
        result = await socket.receive_json(timeout=3)
        if result.get('accepted') is not True:
            raise InvalidScopeError('native booking playback control rejected')
        return result['armed']

    def current():
        return (media.allowed() and not socket.closed.is_set()
                and not interruption.cancelled(generation != media.vietnote.speech_generation)
                and (turns is None or turns.empty())
                and media.active_response == response_id
                and (reply['context_revision'], reply['audio_epoch']) == media.authority.fences)

    if not current():
        return False, 0.0
    await media.playback_packet(packet)
    frames = 0
    stream_started = time.perf_counter()
    async with media.aoede.stream() as stream:
        stream.push_text(reply['text'])
        stream.end_input()
        audio_stream = _interruptible_audio(stream, current) if media.aoede.provider == "vieneu" else stream
        async for audio in audio_stream:
            if not current():
                break
            pcm = bytes(audio.frame.data.cast('B'))
            if not 0 < len(pcm) <= 640 or frames >= 3000:
                raise InvalidScopeError('invalid finite booking PCM')
            await media.playback_packet({'type': 'rtc.playback.frame', 'playback_id': playback_id,
                                         'chunk_index': frames, 'pcm': b64encode(pcm.ljust(640, b'\0')).decode('ascii')})
            frames += 1
            if frames == 1:
                interruption.start()
                await control('booking_first_frame')
                media.stt_observe('native_booking_first_frame', response_id=response_id,
                                  first_frame_ms=round((time.perf_counter() - stream_started) * 1000, 1))
    if current() and frames:
        await control('booking_drain', frames=frames)
        if current():
            await media.playback_packet({'type': 'rtc.playback.finished', 'playback_id': playback_id,
                                         'response_id': response_id, 'audio_epoch': reply['audio_epoch'],
                                         'last_chunk_index': frames - 1})
            media.stt_observe('native_booking_sent', response_id=response_id, frames=frames)
            deadline = asyncio.get_running_loop().time() + frames * .02 + 10
            while current() and asyncio.get_running_loop().time() < deadline:
                if (not interruption.awaiting_verdict() and await control('booking_status')
                        and current() and not interruption.awaiting_verdict()):
                    return True, frames * .02
                await asyncio.sleep(.2)
    if media.allowed():
        fields = {'frames': frames} if reply['purpose'] in {'GENERAL_PLACE', 'ROUTE'} else {}
        await control('booking_cancel', **fields)
        await media.playback_packet({'type': 'rtc.playback.cancelled', 'playback_id': playback_id})
    return False, 0.0


async def run_graph(media, turns):
    scope, config = media.scope, media.config
    endpoint = config.backend_url + f"/api/v1/internal/voice/livekit/{scope.call_session_id}/native-dialogue"
    monitor = {"playback_seconds": 0.0}

    def played(event):
        monitor["playback_seconds"] = event.playback_position

    media.session.output.audio.on("playback_finished", played)
    observe = media.stt_observe
    async with media.client.ws_connect(endpoint, headers={"X-LiveKit-Worker-Token": config.worker_token},
                                       max_msg_size=16384) as raw_socket:
        socket = DialogueSocket(raw_socket)
        socket.start()
        telemetry = worker_telemetry.get()
        grants = telemetry and telemetry.qa_grants and asyncio.create_task(telemetry.grant_loop(
            media.client, config.backend_url, config.worker_token, scope.call_session_id, scope.session_id))
        try:
            await _dialogue(media, socket, turns, monitor, observe)
        finally:
            if grants:
                grants.cancel()
                await asyncio.gather(grants, return_exceptions=True)
            await socket.aclose()
            observe("native_dialogue_closed", **socket.info())
            logger.warning("native dialogue socket closed code=%s reason=%s", socket.close_code, socket.close_reason)


async def _await_revision(media, revision):
    while media.allowed() and media.authority.fences[0] < revision:
        await asyncio.sleep(.01)


async def _opening(media, socket):
    request = media.scope.heartbeat_body()
    # A screen selection may commit while the dialogue handshake is in flight.
    async with asyncio.timeout(3):
        while media.allowed():
            await socket.send_json(request)
            reply = await socket.receive_json(timeout=3)
            if (not isinstance(reply, dict) or set(reply) != {"ready", "opening", "context_revision", "audio_epoch"}
                    or reply['ready'] is not True or not isinstance(reply['opening'], str)
                    or reply['opening'] not in ROUTE_OPENINGS or type(reply['context_revision']) is not int
                    or reply['context_revision'] < 0 or type(reply['audio_epoch']) is not int):
                raise InvalidScopeError("invalid native opening")
            revision, epoch = reply['context_revision'], reply['audio_epoch']
            await socket.guard(_await_revision(media, revision))
            if not media.allowed() or media.authority.fences[1] != epoch:
                return None
            if media.authority.fences[0] == revision:
                return ROUTE_OPENINGS[reply['opening']], revision, epoch
            request = {"type": "opening"}
    return None


async def _revision_playout(media, speech, revision, epoch):
    playout = asyncio.ensure_future(speech.wait_for_playout())
    try:
        while not playout.done():
            if media.allowed() and media.authority.fences != (revision, epoch):
                speech.interrupt()
                break
            await asyncio.wait({playout}, timeout=.02)
        await playout
    finally:
        if not playout.done():
            playout.cancel()
            await asyncio.gather(playout, return_exceptions=True)


async def _dialogue(media, socket, turns, monitor, observe):
    opening = await _opening(media, socket)
    if opening is None:
        return
    greeting, revision, epoch = opening
    greeting_response = media.active_response = str(uuid4())
    observe("native_greeting", response_id=greeting_response, audio_epoch=epoch)
    media.application_event("server.response.started", epoch, response_id=media.active_response)
    media.application_event("transcript.final", epoch, text=greeting, speaker="agent")
    media.active_speech = media.session.say(greeting, allow_interruptions=True, add_to_chat_ctx=False)
    await socket.guard(_revision_playout(media, media.active_speech, revision, epoch))
    observe("native_greeting_done", response_id=greeting_response, audio_epoch=epoch,
            interrupted=media.active_speech.interrupted)
    media.active_response = media.active_speech = None
    media.application_event("server.response.finished", epoch, response_id=greeting_response)
    while media.allowed():
        generation, text = await socket.guard(turns.get())
        if not media.allowed():
            return
        epoch = media.authority.fences[1]
        media.application_event("agent.processing", epoch)
        observe("native_graph_submit", generation=generation, audio_epoch=epoch)
        start = media.speech_start
        graph_started = time.perf_counter()
        await socket.send_json({"type": "turn", "generation": generation, "audio_epoch": epoch,
                                "transcript": text, "speech_started_ns": start[1] if start and start[0] == generation else None})
        reply = await socket.receive_json(timeout=60)
        observe("native_graph_result", generation=generation,
                elapsed_ms=(time.perf_counter() - graph_started) * 1000, **reply)
        revision = reply["context_revision"]
        # Wait for an authenticated heartbeat to observe the graph's revision.
        await socket.guard(_await_revision(media, revision))
        if not media.allowed() or media.authority.fences[1] != epoch:
            return
        # The backend accepted and journaled the final before returning this reply.
        media.application_event("transcript.final", epoch, text=text)
        response_id = reply["response_id"]
        facts = dict(generation=generation, response_id=response_id, audio_epoch=epoch, context_revision=revision,
                     trace_link=reply.get("trace_link"))
        media.response_observation = facts
        playback_started = time.perf_counter()
        playable = (media.authority.fences[0] == revision and generation == media.vietnote.speech_generation
                    and bool(reply["text"]))
        # The state notification independently identifies the next permitted response.
        # It carries no playback receipt and is also sent when a reply is suppressed.
        media.application_event("server.state.updated", epoch, response_id=response_id if playable else None)
        if not playable:
            interrupted, seconds = True, 0.0
            observe("native_reply_suppressed", **facts)
            if not reply["text"] and generation == media.vietnote.speech_generation:
                media.application_event("voice.notice", epoch)
        elif reply['booking_playback']:
            media.active_response = response_id
            media.application_event("server.response.started", epoch, response_id=response_id)
            media.application_event("transcript.final", epoch, text=reply["text"], speaker="agent")
            observe("native_reply_started", **facts)
            armed, seconds = await socket.guard(booking_playback(media, socket, reply, generation, turns))
            interrupted = not armed
        else:
            media.active_response = response_id
            media.application_event("server.response.started", epoch, response_id=response_id)
            media.application_event("transcript.final", epoch, text=reply["text"], speaker="agent")
            monitor["playback_seconds"] = 0.0
            observe("native_reply_started", **facts)
            speech = media.session.say(reply["text"], allow_interruptions=True, add_to_chat_ctx=False)
            media.active_speech = speech
            if reply.get("request_device_location") is True and media.application_events_enabled:
                await publish(media, "ui.request_device_location", epoch, response_id=response_id, context_revision=revision)
            playout = (speech.wait_for_playout() if reply['booking_finished'] else
                       _revision_playout(media, speech, revision, epoch))
            await socket.guard(playout)
            interrupted = speech.interrupted
            seconds = monitor["playback_seconds"]
        media.active_response = media.active_speech = None
        media.response_observation = {}
        if not media.allowed():
            return
        await socket.send_json({"type": "playout", "response_id": response_id,
                                "interrupted": interrupted, "playback_seconds": seconds})
        if await socket.receive_json(timeout=3) != {"accepted": True}:
            raise InvalidScopeError("native playout not accepted")
        media.application_event("server.response.finished", epoch, response_id=response_id)
        observe("native_reply_finished", interrupted=interrupted, playback_seconds=seconds,
                elapsed_ms=(time.perf_counter() - playback_started) * 1000, **facts)
        if reply['booking_finished'] or (reply["purpose"] == "BOOKING" and not media.scope.consent_enabled and not interrupted):
            # The browser observes the terminal audio and then releases the owner.
            media.vietnote.seal()
            await socket.guard(asyncio.Future())
