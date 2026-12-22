"""RTC media adapter for the bounded local VoiceHost turn."""

import asyncio
import contextlib
import json
import logging
from base64 import b64encode

import aiohttp
from livekit import agents, rtc

from .lifecycle import stage


class Media:
    def __init__(self, ctx, scope, config, stop, backend, client):
        self.ctx, self.scope, self.config, self.stop = ctx, scope, config, stop
        self.backend, self.client = backend, client
        self.pipe = None
        self.authority = None
        self.participant = None
        self.participant_sid = None
        self.source = None
        self.publication = None
        self.publish_task = None
        self.output_stopped = False
        self.consumers = {}
        self.frames_received = 0
        self.frames_sent = 0
        self.handlers = []

    def allowed(self, participant=None):
        room = self.ctx.room
        current = room.remote_participants.get(self.scope.participant_identity)
        return (self.authority is not None and self.authority.allowed(asyncio.get_running_loop().time())
                and room.name == self.scope.room_name and current is self.participant
                and current.sid == self.participant_sid
                and current.kind == rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD
                and len(room.remote_participants) == 1
                and (participant is None or participant is current))

    def on(self, event, callback):
        self.ctx.room.on(event, callback)
        self.handlers.append((event, callback))

    async def connect(self):
        def connected(participant):
            if (participant.identity != self.scope.participant_identity
                    or (self.participant is not None and participant is not self.participant)):
                self.stop()

        def disconnected(participant):
            if participant.identity == self.scope.participant_identity:
                self.stop()

        self.on("participant_disconnected", disconnected)
        self.on("participant_connected", connected)
        self.on("disconnected", lambda *_: self.stop())
        with stage("room_connect"):
            await self.ctx.connect(auto_subscribe=agents.AutoSubscribe.SUBSCRIBE_NONE)
        local = self.ctx.room.local_participant
        if (self.ctx.room.name != self.scope.room_name or local.identity != self.scope.agent_identity
                or local.kind != rtc.ParticipantKind.PARTICIPANT_KIND_AGENT):
            raise ValueError("job room mismatch")
        with stage("wait_for_participant"):
            self.participant = await self.ctx.wait_for_participant(identity=self.scope.participant_identity)
        self.participant_sid = self.participant.sid
        if (self.participant.kind != rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD
                or len(self.ctx.room.remote_participants) != 1):
            raise ValueError("unexpected participant")
        logging.getLogger(__name__).warning("QA scope verified: agent_kind=%d customer_kind=%d exact_agent_identity=True exact_customer_identity=True",
                                            local.kind, self.participant.kind)
        return self.participant.identity

    def subscribe(self, publication, participant):
        if (self.allowed(participant) and publication.source == rtc.TrackSource.SOURCE_MICROPHONE
                and publication.kind == rtc.TrackKind.KIND_AUDIO):
            publication.set_subscribed(True)

    def subscribed(self, track, publication, participant):
        if (not self.allowed(participant) or publication.source != rtc.TrackSource.SOURCE_MICROPHONE
                or track.kind != rtc.TrackKind.KIND_AUDIO):
            publication.set_subscribed(False)
            return
        if self.consumers and publication.sid not in self.consumers:
            publication.set_subscribed(False)
            self.stop()
            return
        if publication.sid not in self.consumers:
            self.consumers[publication.sid] = asyncio.create_task(self.consume(track, participant))

    async def consume(self, track, participant):
        stream = rtc.AudioStream(track, sample_rate=16000, num_channels=1, frame_size_ms=20)
        pending = bytearray()
        try:
            async for event in stream:
                if not self.allowed(participant) or self.pipe is None:
                    self.stop()
                    return
                pending.extend(event.frame.data.cast("B"))
                while len(pending) >= 640:
                    await self.pipe.send_bytes(bytes(pending[:640]))
                    del pending[:640]
                    self.frames_received += 1
        except Exception:
            self.stop()
        finally:
            await stream.aclose()

    async def start(self, authority):
        self.authority = authority
        address = self.backend.url.removesuffix("/heartbeat").replace("http://", "ws://", 1) + "/pcm"
        async with self.client.ws_connect(address, headers={"X-LiveKit-Worker-Token": self.config.worker_token},
                                          max_msg_size=4096) as pipe:
            await pipe.send_json(self.scope.heartbeat_body())
            ready = await pipe.receive_json(timeout=5)
            if ready.get("type") != "server.session.ready" or not self.allowed():
                raise ValueError("VoiceHost rejected RTC admission")
            self.pipe = pipe
            self.source = rtc.AudioSource(16000, 1, queue_size_ms=100)
            track = rtc.LocalAudioTrack.create_audio_track("gsm08-agent-voice", self.source)
            self.publish_task = asyncio.create_task(self._publish(track))
            await asyncio.shield(self.publish_task)
            self.on("track_published", self.subscribe)
            self.on("track_subscribed", self.subscribed)
            for publication in self.participant.track_publications.values():
                self.subscribe(publication, self.participant)
            response_frames = 0
            playback = None
            async for message in pipe:
                if not self.allowed():
                    return
                if message.type == aiohttp.WSMsgType.BINARY:
                    if len(message.data) != 640:
                        raise ValueError("Invalid VoiceHost PCM frame")
                    if playback:
                        if response_frames >= 3000:
                            raise ValueError("RTC playback exceeds frame limit")
                        await self.playback_packet({
                            "type": "rtc.playback.frame", "playback_id": playback["playback_id"],
                            "chunk_index": response_frames, "pcm": b64encode(message.data).decode("ascii"),
                        })
                    else:
                        await self.source.capture_frame(rtc.AudioFrame(message.data, 16000, 1, 320))
                    self.frames_sent += 1
                    response_frames += 1
                elif message.type == aiohttp.WSMsgType.TEXT:
                    event = message.json()
                    kind = event.get("type")
                    if kind == "rtc.playback.started":
                        if not self.scope.consent_enabled or playback is not None or response_frames:
                            raise ValueError("Unexpected RTC playback")
                        playback = event
                        await self.playback_packet(event)
                    elif kind == "server.response.finished":
                        if event["last_chunk_index"] != response_frames - 1 or not response_frames:
                            raise ValueError("VoiceHost PCM count does not match the response")
                        if playback:
                            if any(event[key] != playback[key] for key in ("response_id", "audio_epoch")):
                                raise ValueError("RTC playback scope mismatch")
                        else:
                            await self.source.wait_for_playout()
                        if not self.allowed():
                            return
                        await pipe.send_json({**event, "type": "rtc.audio.drained"})
                        if playback:
                            await self.playback_packet({
                                **event, "type": "rtc.playback.finished", "playback_id": playback["playback_id"],
                            })
                            playback = None
                        logging.getLogger(__name__).warning("VoiceHost audio drained: %d RTC frames", response_frames)
                        response_frames = 0
                    elif kind == "server.error":
                        raise RuntimeError("VoiceHost failed to complete the voice turn")

    async def playback_packet(self, event):
        await self.ctx.room.local_participant.publish_data(
            json.dumps(event, separators=(",", ":")).encode(), reliable=True,
            destination_identities=[self.scope.participant_identity], topic="gsm08.playback",
        )

    async def _publish(self, track):
        publication = await self.ctx.room.local_participant.publish_track(
            track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
        self.publication = publication
        # Publication can finish after its output task was canceled. It owns no audio.
        if self.output_stopped or not self.allowed() or self.authority.interrupted:
            await self.ctx.room.local_participant.unpublish_track(publication.sid)
            self.publication = None

    async def stop_output(self):
        self.output_stopped = True
        if self.source:
            self.source.clear_queue()
        try:
            if self.publish_task:
                # Do not lose a successful late publication by cancelling its await.
                await asyncio.wait_for(asyncio.shield(self.publish_task), .3)
                self.publish_task = None
            if self.publication:
                await self.ctx.room.local_participant.unpublish_track(self.publication.sid)
                self.publication = None
        finally:
            if self.source:
                await self.source.aclose()
                self.source = None

    async def close(self):
        for event, handler in self.handlers:
            self.ctx.room.off(event, handler)
        self.handlers.clear()
        for participant in self.ctx.room.remote_participants.values():
            for publication in participant.track_publications.values():
                publication.set_subscribed(False)
        for task in self.consumers.values():
            task.cancel()
        await asyncio.gather(*self.consumers.values(), return_exceptions=True)
        self.consumers.clear()
        try:
            with contextlib.suppress(Exception):
                await self.stop_output()
        finally:
            await self.ctx.room.disconnect()
            if self.publish_task:
                self.publish_task.cancel()
                await asyncio.gather(self.publish_task, return_exceptions=True)
