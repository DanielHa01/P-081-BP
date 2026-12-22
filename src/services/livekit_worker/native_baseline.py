"""Native RoomIO voice runtime and isolated QA playback fixtures."""

import asyncio
import json
import logging
import os
import time
from pathlib import Path

from livekit import agents, rtc
from livekit.agents import room_io

from src.observability import worker as worker_telemetry
from src.services.voice_booking.gsm_turns import ROUTE_OPENINGS

from .application_events import publish
from .baseline_audio import FRAME_BYTES, RATE, baseline_pcm
from .lifecycle import stage
from .media import Media

logger = logging.getLogger(__name__)

_AOEDE_QA_GREETING = (
    "Chào bác. Đây là phiên thử âm thanh. "
    "Bác có thể nói khi tôi đang đọc lời chào. "
    "Tôi sẽ dừng lại để nghe bác. "
    "Sau câu trả lời đầu tiên, bác có thể nói thêm một câu trong cùng phiên này. "
    "Tôi sẽ xác nhận đã nghe từng lượt."
)
_AOEDE_QA_REPLIES = (
    "Tôi đã nghe lượt thứ nhất. Bác nói tiếp nhé.",
    "Tôi đã nghe lượt thứ hai. Cảm ơn bác.",
)


class RecordedTurnAgent(agents.Agent):
    """Queue each completed VietNote turn once for its runtime consumer."""

    def __init__(self, turns, engine, *, graph_mode=False):
        super().__init__(instructions="Isolated local voice QA.")
        self.turns = turns
        self.engine = engine
        self.committed = 0
        self.graph_mode = graph_mode
        self.webrtc_barge_in = None

    def stt_node(self, audio, model_settings):
        detector = self.webrtc_barge_in
        if detector is None:
            return super().stt_node(audio, model_settings)

        async def observe_audio():
            async for frame in audio:
                detector.observe(frame)
                yield frame

        return super().stt_node(observe_audio(), model_settings)

    async def on_user_turn_completed(self, turn_ctx, new_message):
        if self.engine.sealed:
            raise agents.StopResponse()
        text = (new_message.text_content or "").strip()
        generation = self.engine.take_commit(text)
        if (generation is not None and generation > self.committed
                and (not self.graph_mode or generation == self.engine.speech_generation)):
            self.committed = generation
            self.engine.observe("commit", generation=generation)
            if self.graph_mode:
                await self.turns.put((generation, text))
            elif not self.turns.full():
                self.turns.put_nowait(generation)
        else:
            self.engine.observe("unexpected_commit", generation=generation)
        raise agents.StopResponse()


class NativeBaseline(Media):
    def __init__(self, *args):
        super().__init__(*args)
        self.session = None
        self.vietnote = None
        self.aoede = None
        self.speech_start = None
        self.application_events_enabled = (
            self.config.production and os.environ.get("GSM_LIVEKIT_APPLICATION_EVENTS") == "1"
        )
        self.application_tasks = set()
        self.active_response = None
        self.active_speech = None
        self.response_observation = {}

    def application_event(self, event_type, epoch, **payload):
        if not self.application_events_enabled or len(self.application_tasks) >= 4:
            return
        task = asyncio.create_task(publish(self, event_type, epoch, **payload))
        self.application_tasks.add(task)
        task.add_done_callback(self.application_tasks.discard)

    def on_application_control(self, packet):
        if (packet.topic != "gsm08.control" or packet.participant is not None
                or len(packet.data) > 512 or not self.allowed() or self.active_response is None):
            return
        try:
            command = json.loads(packet.data)
        except (UnicodeError, ValueError):
            return
        if command != {"type": "client.interrupt", "session_id": self.scope.session_id,
                       "response_id": self.active_response, "audio_epoch": self.authority.fences[1]}:
            self.stt_observe("stale_control_dropped")
            return
        with stage("manual_interrupt"):
            self.stt_observe("interrupt_manual", response_id=self.active_response)
            self.active_response = None
            if self.active_speech is not None and not self.active_speech.done():
                self.active_speech.interrupt()

    async def start(self, authority):
        self.authority = authority
        if (self.scope.consent_enabled and not self.config.native_graph) or not self.allowed():
            raise ValueError("Native baseline scope rejected")
        vietnote = self.config.vietnote
        barge = self.config.barge
        pcm = b""
        if not self.config.aoede:
            pcm = await asyncio.to_thread(baseline_pcm, self.config.baseline_wav, barge=barge)
        mic_published = asyncio.Event()

        def on_publication(publication, participant):
            if (self.allowed(participant) and publication.source == rtc.TrackSource.SOURCE_MICROPHONE
                    and publication.kind == rtc.TrackKind.KIND_AUDIO):
                publication.set_subscribed(True)
                mic_published.set()

        def on_subscription(track, publication, participant):
            if (self.allowed(participant) and publication.source == rtc.TrackSource.SOURCE_MICROPHONE
                    and track.kind == rtc.TrackKind.KIND_AUDIO):
                with stage("customer_mic_subscribed"):
                    self.stt_observe("microphone_subscribed")

        self.on("track_published", on_publication)
        self.on("track_subscribed", on_subscription)
        if self.application_events_enabled:
            self.on("data_received", self.on_application_control)
        for publication in self.participant.track_publications.values():
            on_publication(publication, self.participant)

        options = {"turn_handling": {"turn_detection": "manual", "preemptive_generation": {"enabled": False}}}
        if barge:
            options["vad"] = self.ctx.proc.userdata["barge_vad"]
            options["turn_handling"].update(
                turn_detection="vad",
                interruption={"mode": "vad",
                              "min_duration": .55,
                              "min_words": 3,
                              "false_interruption_timeout": .6,
                              "resume_false_interruption": vietnote or self.config.baseline_mode == "barge-resume"},
            )
            options["aec_warmup_duration"] = 0
        turns = None
        if vietnote:
            from .vietnote_stt import VietNoteSTT

            def observe_input(event, **fields):
                self.stt_observe(event, **fields)
                if event == "empty_utterance" and self.allowed():
                    self.application_event("voice.notice", self.authority.fences[1], ends_reply=False)

            self.vietnote = VietNoteSTT(
                self.ctx.proc.userdata["vietnote_recognizer"], observe_input,
                turn_decoder=self.ctx.proc.userdata.get("native_turn_decoder"),
            )
            options["stt"] = self.vietnote
            options["turn_handling"]["endpointing"] = {"min_delay": .5, "max_delay": 1.0}
            # On release the QA worker's one-second close fence takes precedence over trailing STT.
            options["session_close_transcript_timeout"] = 0
            turns = asyncio.Queue(maxsize=2)
            agent = RecordedTurnAgent(turns, options["stt"], graph_mode=self.config.native_graph)
        else:
            agent = agents.Agent(instructions="Provider-free local WAV QA.")
        if self.config.aoede:
            self.aoede = self.make_aoede()
            await self.aoede.prepare()
            options["tts"] = self.aoede
        webrtc_barge_in = os.environ.get("GSM_LIVEKIT_WEBRTC_BARGE_IN") == "1"
        if webrtc_barge_in:
            if not vietnote:
                raise ValueError("WebRTC barge-in requires native VietNote audio")
            # Keep normal VAD endpointing and completed-turn handling. In the
            # pinned SDK these gates suppress automatic audio/transcript barge-in.
            options["turn_handling"]["interruption"].update(
                min_duration=86_400, min_words=2**31 - 1, resume_false_interruption=False,
            )
        adaptive = (os.environ.get("GSM_LIVEKIT_ADAPTIVE_INTERRUPTION") == "1"
                    and barge and vietnote and not webrtc_barge_in)
        if adaptive:
            options["turn_handling"]["interruption"].update(
                mode="adaptive", backchannel_boundary=(0.25, 1.0),
            )
        self.session = agents.AgentSession(**options)
        if adaptive:
            logger.warning("ADAPT_DEMO runtime mode=adaptive boundary=%s", self.session.options.interruption["backchannel_boundary"])
        if webrtc_barge_in:
            from .webrtc_barge_in import WebRtcBargeIn

            agent.webrtc_barge_in = WebRtcBargeIn(
                self.session, protect_first_speech=False,
                on_interrupt=lambda: self.stt_observe("interrupt_auto", response_id=self.active_response),
            )
            logger.warning("Experimental WebRTC voice interruption enabled")
        if barge:
            self.session.on("user_state_changed", lambda ev: self.state_event("user", ev.new_state))
            self.session.on("agent_state_changed", lambda ev: self.state_event("agent", ev.new_state))
            self.session.on("agent_false_interruption", lambda ev: self.state_event("false-resumed", ev.resumed))
            self.session.on("error", lambda ev: self.state_event("error", type(ev.error).__name__))
        if vietnote:
            engine = options["stt"]

            @self.session.on("user_state_changed")
            def track_vad(event):
                if event.new_state == "speaking":
                    engine.mark_speech()
                    self.speech_start = (engine.speech_generation, time.monotonic_ns())
                    if self.allowed():
                        self.application_event("agent.transcribing", self.authority.fences[1])
                    self.stt_observe("vad_start", generation=engine.speech_generation)
                elif event.old_state == "speaking" and event.new_state == "listening":
                    self.stt_observe("vad_end", generation=engine.speech_generation)

            @self.session.on("user_input_transcribed")
            def transcript(event):
                if not engine.sealed:
                    self.stt_observe("final" if event.is_final else "interim", text=event.transcript)
                    if not event.is_final and self.scope.caption_enabled and self.allowed():
                        self.application_event("transcript.partial", self.authority.fences[1], text=event.transcript)
        room_options = room_io.RoomOptions(
            participant_identity=self.scope.participant_identity,
            audio_input=room_io.AudioInputOptions(
                sample_rate=RATE, num_channels=1, pre_connect_audio=False, auto_gain_control=False,
                frame_size_ms=20 if self.config.barge_fast_vad else 50,
                noise_cancellation=self.mic_ingress_processor(),
            ),
            audio_output=room_io.AudioOutputOptions(sample_rate=RATE, track_name="gsm08-agent-voice"),
            text_input=False, text_output=False, close_on_disconnect=False, delete_room_on_close=False,
        )
        with stage("agent_session_start"):
            await self.session.start(
                agent,
                room=self.ctx.room, session_host=False, record=False,
                room_options=room_options,
            )
        if vietnote:
            vad = self.session.vad
            self.stt_observe(
                "config", endpointing=dict(self.session.options.endpointing),
                interruption=dict(self.session.options.interruption),
                input_frame_ms=self.session.room_io._audio_input._frame_size_ms,
                vad_min_silence=vad.min_silence_duration, vad_min_speech=vad._opts.min_speech_duration,
                vad_activation_threshold=vad._opts.activation_threshold,
            )
        logger.warning("Native AgentSession started with RoomIO")
        async with asyncio.timeout(15):
            with stage("customer_mic_published"):
                await mic_published.wait()
            with stage("roomio_ready"):
                await self.session.room_io.wait_for_ready()
                self.stt_observe("roomio_ready")
            with stage("browser_agent_track_subscribed"):
                await self.session.room_io.subscribed_fut
        if not self.config.production:
            await asyncio.sleep(3)
        if not self.allowed():
            return
        if barge:
            cpu_start, elapsed_start = time.process_time(), time.monotonic()
            if self.config.native_graph:
                from .native_graph import run_graph

                try:
                    await run_graph(self, turns)
                except Exception:
                    if self.application_events_enabled and self.allowed():
                        await publish(self, "session.error", self.authority.fences[1])
                    raise
                finally:
                    self.observe_resources(cpu_start, elapsed_start)
            elif self.aoede is not None:
                await self.aoede_scenario(turns)
            else:
                await self.barge_scenario(pcm, turns=turns)
            if vietnote and not self.config.native_graph:
                self.observe_resources(cpu_start, elapsed_start)
            await asyncio.Future()
        started = asyncio.get_running_loop().time()
        speech = self.session.say("QA WAV", audio=self.frames(pcm), allow_interruptions=False, add_to_chat_ctx=False)
        await speech.wait_for_playout()
        complete = self.allowed() and not speech.interrupted and self.frames_sent * FRAME_BYTES == len(pcm)
        logger.warning("Native WAV playout: complete=%s frames=%d duration=%.2fs elapsed=%.2fs",
                       complete, self.frames_sent, len(pcm) / (2 * RATE),
                       asyncio.get_running_loop().time() - started)
        await asyncio.Future()

    @staticmethod
    def observe(event, value):
        logger.warning("BARGE %d %s %s", time.time_ns() // 1_000_000, event, value)

    def mic_ingress_processor(self):
        """Keep the QA sample-level meter out of the production RoomIO path."""
        try:
            telemetry = worker_telemetry.get()
            if telemetry is None or not telemetry.qa_grants:
                return None
            from .mic_ingress import MicIngressProcessor

            def context():
                engine = self.vietnote
                return {"generation": engine.speech_generation} if engine is not None else {}

            return MicIngressProcessor(self.scope, context=context)
        except Exception:
            logger.warning("mic_ingress_unavailable")
            return None

    def state_event(self, source, value):
        self.observe(source, value)
        worker_telemetry.observe(self.scope, "state", {"source": source, "value": value})

    def stt_observe(self, event, **fields):
        if self.authority is not None and self.authority.fences is not None:
            revision, epoch = self.authority.fences
            fields.setdefault("audio_epoch", epoch)
            fields.setdefault("context_revision", revision)
        worker_telemetry.observe(self.scope, event, fields)  # metadata-only OTel/semantic path; never raises
        if not self.config.production and self.config.vietnote_trace:
            # Explicit local fixture evidence. Never send transcripts through shared logging.
            data = {"event": event, "epoch_ms": time.time_ns() // 1_000_000,
                    "session_id": self.scope.session_id, **fields}
            with Path(self.config.vietnote_trace).open("a", encoding="utf-8") as trace:
                trace.write(json.dumps(data, ensure_ascii=False) + "\n")

    def observe_resources(self, cpu_start, elapsed_start):
        try:
            import psutil

            memory = psutil.Process().memory_info()
            self.stt_observe("resources", rss_bytes=memory.rss, peak_rss_bytes=getattr(memory, "peak_wset", None),
                             cpu_seconds=time.process_time() - cpu_start,
                             wall_seconds=time.monotonic() - elapsed_start,
                             logical_cpus=psutil.cpu_count())
        except Exception:
            pass

    def make_aoede(self):
        from src.services.voice_booking.tts import GoogleCloudTtsAdapter, OpeningPCMCache

        def response_context():
            return {**(self.response_observation if self.active_response else {}), "response_id": self.active_response}

        userdata = self.ctx.proc.userdata
        if (opening_audio := userdata.get('opening_audio')) is None:
            opening_audio = userdata['opening_audio'] = OpeningPCMCache()
        if (voice := self.ctx.proc.userdata.get("vieneu_voice")) is not None:
            from .vieneu_tts import VieNeuTTS

            return VieNeuTTS(voice, self.stt_observe, response_context=response_context, opening_audio=opening_audio)

        from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage

        from .aoede_tts import AoedeTTS

        settings = GoogleVoiceSettings.from_env(lambda name: os.environ.get(name, ""))
        if settings.tts_voice != GoogleVoiceSettings().tts_voice:
            raise ValueError("Aoede QA requires the existing vi-VN-Chirp3-HD-Aoede voice")
        if self.config.production:
            usage_path = Path(os.environ.get("GSM_VOICE_USAGE_DIR") or "/app/data") / "voice-booking/google-usage.jsonl"
        else:
            usage_path = Path(self.config.vietnote_trace).with_suffix(".tts-usage.jsonl")
        usage = GoogleVoiceUsage(usage_path, tts_characters=settings.tts_limit_characters,
                                 disable_tts_local_cap=settings.disable_tts_local_cap)
        voice = GoogleCloudTtsAdapter(settings, usage, static_texts=ROUTE_OPENINGS.values())
        return AoedeTTS(voice, self.stt_observe, response_context=response_context, opening_audio=opening_audio)

    async def aoede_scenario(self, turns):
        label = "greeting"
        output = self.session.output.audio
        output.on("playback_finished", lambda event: self.stt_observe(
            "tts_playout", label=label, interrupted=event.interrupted,
            playback_seconds=event.playback_position,
        ))

        async def play(text, generation=None):
            self.stt_observe("tts_response", label=label, generation=generation)
            speech = self.session.say(text, allow_interruptions=True, add_to_chat_ctx=False)
            await speech.wait_for_playout()
            self.stt_observe("tts_response_done", label=label, interrupted=speech.interrupted)

        if not self.allowed():
            return
        await play(_AOEDE_QA_GREETING)
        for index, text in enumerate(_AOEDE_QA_REPLIES, start=1):
            async with asyncio.timeout(17):
                generation = await turns.get()
            if not self.allowed():
                return
            label = f"reply-{index}"
            await play(text, generation)

    async def barge_scenario(self, pcm, *, turns=None):
        output = self.session.output.audio
        self.observe("min-duration", self.session.options.interruption["min_duration"])
        self.observe("resume-enabled", self.session.options.interruption["resume_false_interruption"])
        self.observe("can-pause", output.can_pause)
        output.on("playback_finished", lambda ev: self.observe(
            "output-interrupted", f"{ev.interrupted} {ev.playback_position:.3f}",
        ))
        short_clip = pcm[:2 * RATE * 2]
        responses = [("normal", short_clip), ("challenge", pcm), ("recovery", short_clip)]
        if turns is not None:
            responses.append(("second-reply", short_clip))
        for label, clip in responses:
            if turns is not None and label in {"recovery", "second-reply"}:
                async with asyncio.timeout(17):
                    generation = await turns.get()
                self.stt_observe("reply", generation=generation, label=label)
            if not self.allowed():
                return
            self.observe("say", label)
            speech = self.session.say("QA WAV", audio=self.frames(clip), allow_interruptions=True, add_to_chat_ctx=False)
            await speech.wait_for_playout()
            self.observe(label, "interrupted" if speech.interrupted else "finished")
            await asyncio.sleep(3 if label == "challenge" and turns is None else 1)
            async with asyncio.timeout(6):
                while self.session.user_state == "speaking":
                    await asyncio.sleep(.05)

    async def frames(self, pcm):
        # Bound WAV producer lookahead. RoomIO still owns its native playout queue.
        loop = asyncio.get_running_loop()
        next_frame = loop.time()
        for start in range(0, len(pcm), FRAME_BYTES):
            await asyncio.sleep(max(0, next_frame - loop.time()))
            if not self.allowed():
                return
            frame = pcm[start:start + FRAME_BYTES]
            self.frames_sent += 1
            next_frame = max(next_frame + .02, loop.time() - .08)
            yield rtc.AudioFrame(frame, RATE, 1, len(frame) // 2)

    async def stop_output(self):
        for task in tuple(self.application_tasks):
            task.cancel()
        session, self.session = self.session, None
        aoede, self.aoede = self.aoede, None
        try:
            if session is not None:
                if self.vietnote is not None:
                    self.vietnote.seal()
                await session.aclose()
                if self.vietnote is not None:
                    self.stt_observe("sdk_closed")
        finally:
            if aoede is not None:
                await aoede.aclose()
