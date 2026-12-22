"""Run with `python -m src.services.livekit_worker start` in the optional runtime."""

import logging
import os

from src.gsm.native_release import attest_warmed_worker, clear_worker_attestation, native_stt_model, validate_worker

from .config import Config
from .lifecycle import stage


def worker_options(config, entrypoint, request):
    """Allow directed playback data for the configured session mode."""
    from livekit import agents, rtc

    return agents.WorkerOptions(
        entrypoint_fnc=entrypoint, request_fnc=request, agent_name=config.agent_name,
        ws_url=config.server_url, api_key=config.api_key, api_secret=config.api_secret,
        permissions=agents.WorkerPermissions(can_publish=True, can_subscribe=True, can_publish_data=config.consent,
                                             can_update_metadata=False,
                                             can_publish_sources=[rtc.TrackSource.SOURCE_MICROPHONE]),
        host="127.0.0.1", port=17891, num_idle_processes=1,
        drain_timeout=3,
        prewarm_fnc=prewarm, initialize_process_timeout=90,
        session_end_timeout=3, shutdown_process_timeout=5, log_level="WARN",
    )


def prewarm(process):
    """Prepare process-local models before the SDK assigns an RTC job."""
    with stage("process_warmup", memory=True):
        _prewarm(process)


def _prewarm(process):
    config = Config.load()
    release = validate_worker() if config.production else None
    if config.native_graph:
        # Resolve imports before heartbeat grants are active in the job loop.
        from importlib import import_module

        for module in ('native_baseline', 'native_graph', 'aoede_tts'):
            import_module(f'.{module}', __package__)
        import_module('src.services.voice_booking.tts')
    if config.barge:
        from livekit.plugins import silero

        min_speech = .032 if config.barge_fast_vad else .05
        min_silence = .5
        if (raw_silence := os.environ.get("GSM_LIVEKIT_FP32_MIN_SILENCE_MS")) is not None:
            if (not config.vietnote or not release or release["profile"] != "staging"
                    or native_stt_model(os.environ) != "VIETNOTE_FP32"):
                raise ValueError("FP32 silence override requires the staging VietNote profile")
            silence_ms = int(raw_silence)
            if not 500 <= silence_ms <= 1000:
                raise ValueError("FP32 silence override must be between 500 and 1000 ms")
            min_silence = silence_ms / 1000
        options = {"min_silence_duration": min_silence} if config.vietnote else {}
        with stage("silero_load", memory=True):
            process.userdata["barge_vad"] = silero.VAD.load(
                min_speech_duration=min_speech, activation_threshold=.5, **options,
            )
        logging.getLogger(__name__).warning("QA Silero min_speech_duration=%s activation_threshold=0.5", min_speech)
        if config.vietnote:
            logging.getLogger(__name__).warning("VietNote Silero min_silence_duration=%s", min_silence)
    if config.vietnote:
        chunkformer_dir = os.environ.get("GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR")
        if chunkformer_dir and (not config.production or native_stt_model(os.environ) == "CHUNKFORMER"):
            from .chunkformer_decoder import MODEL_REVISION, ChunkFormerTurnDecoder, load_and_warm_chunkformer

            if release is not None and release["model_revision"] != MODEL_REVISION:
                raise ValueError("ChunkFormer model revision differs from the release manifest")
            process.userdata["vietnote_recognizer"] = load_and_warm_chunkformer(chunkformer_dir)
            process.userdata["native_turn_decoder"] = ChunkFormerTurnDecoder
            logging.getLogger(__name__).warning("Pinned ChunkFormer RNNT artifacts verified and decoder warmed")
        else:
            from .vietnote_decoder import load_and_warm

            process.userdata["vietnote_recognizer"] = load_and_warm(config.vietnote_model_dir)
            logging.getLogger(__name__).warning("Pinned VietNote FP32 artifacts verified and decoder warmed")
    tts_provider = os.environ.get("GSM_LIVEKIT_TTS_PROVIDER", "google")
    if tts_provider == "vieneu" and release and release["profile"] == "staging":
        from .vieneu_tts import load_and_warm

        process.userdata["vieneu_voice"] = load_and_warm(
            os.environ["GSM_LIVEKIT_VIENEU_MODEL_DIR"], os.environ.get("GSM_LIVEKIT_VIENEU_VOICE", ""),
        )
        logging.getLogger(__name__).warning("VieNeu v3 Nano CPU inference warmed")
    elif tts_provider != "google":
        raise ValueError("Unsupported native TTS provider for this release profile")
    if release is not None:
        from src.observability import worker as telemetry

        if release["telemetry"] is not None and telemetry.get() is None:
            raise ValueError("Native worker operational observability failed to initialize")
        attest_warmed_worker(release)
    logging.getLogger(__name__).warning("QA worker process warmed")


async def request(job_request):
    """Validate before accepting; module-level callbacks support process isolation."""
    from .authority import InvalidScopeError, Scope

    config = Config.load()
    try:
        job = job_request.job
        if job.agent_name != config.agent_name:
            raise InvalidScopeError("wrong agent")
        scope = Scope.parse(job.metadata, job.room.name, job.dispatch_id, job.agent_name)
        if (scope.consent_enabled and not config.consent) or (config.production and not scope.consent_enabled):
            raise InvalidScopeError("playback capability mismatch")
    except InvalidScopeError:
        logging.getLogger(__name__).warning("QA dispatch rejected: invalid named scope")
        await job_request.reject()
        return
    await job_request.accept(identity="qa-agent-" + job.dispatch_id)


async def entrypoint(ctx):
    """Run only this validated job, without default text or speech sessions."""
    import aiohttp

    from .authority import InvalidScopeError, Scope
    from .backend import Backend
    from .media import Media
    from .session import Session

    config = Config.load()
    job = ctx.job
    if job.agent_name != config.agent_name:
        ctx.shutdown("invalid dispatch")
        return
    try:
        scope = Scope.parse(job.metadata, job.room.name, job.dispatch_id, job.agent_name)
        if config.production and not scope.consent_enabled:
            raise InvalidScopeError("playback capability mismatch")
    except InvalidScopeError:
        ctx.shutdown("invalid dispatch")
        return
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=.2), trust_env=False) as client:
        backend = Backend(config, scope, client)
        session = Session(scope, None, backend)
        if config.native_audio:
            from .native_baseline import NativeBaseline

            media = NativeBaseline(ctx, scope, config, session.stop, backend, client)
        else:
            media = Media(ctx, scope, config, session.stop, backend, client)
        session.media = media

        async def shutdown(*_):
            session.stop()
            await session.finished.wait()

        ctx.add_shutdown_callback(shutdown)
        try:
            await session.run()
        finally:
            logging.getLogger(__name__).warning("QA media session closed: sent_frames=%d received_frames=%d reason=%s cleanup_failed=%s",
                                                media.frames_sent, media.frames_received,
                                                session.reason, session.cleanup_failed)
            if config.production:
                from src.observability import worker as telemetry

                await telemetry.flush_operational()
            ctx.shutdown("QA session closed")


def main():
    """Load verified settings before importing the optional worker SDK."""
    config = Config.load()
    if config.production:
        validate_worker()
        clear_worker_attestation()
    from livekit import agents
    if config.barge:
        # Windows SDK runs jobs in threads. Plugin registration requires the main thread.
        from livekit.plugins import silero  # noqa: F401

    try:
        agents.cli.run_app(worker_options(config, entrypoint, request))
    finally:
        if config.production:
            clear_worker_attestation()


if __name__ == "__main__":
    main()
