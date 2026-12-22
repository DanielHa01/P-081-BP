"""Private worker configuration, independent of the application settings."""

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit


def local_url(value: str, schemes: set[str], hosts: set[str]):
    parsed = urlsplit(value)
    if (parsed.scheme not in schemes or parsed.hostname not in hosts or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise ValueError("worker URLs must target isolated local QA services")
    return value.rstrip("/")


@dataclass(frozen=True)
class Config:
    server_url: str
    backend_url: str
    api_key: str = field(repr=False)
    api_secret: str = field(repr=False)
    worker_token: str = field(repr=False)
    agent_name: str = "gsm-transport-qa"
    consent_qa: bool = False
    baseline_mode: str = ""
    baseline_wav: str = ""
    barge_fast_vad: bool = False
    vietnote_model_dir: str = ""
    vietnote_trace: str = ""
    aoede_qa: bool = False
    native_graph_qa: bool = False
    production: bool = False

    @property
    def native_graph(self):
        return self.production or self.native_graph_qa

    @property
    def consent(self):
        return self.production or self.consent_qa

    @property
    def aoede(self):
        return self.production or self.aoede_qa

    @property
    def vietnote(self):
        return self.production or self.baseline_mode == "vietnote"

    @property
    def native_audio(self):
        return self.vietnote or self.baseline_mode in {"native", "barge", "barge-resume"}

    @property
    def barge(self):
        return self.vietnote or self.baseline_mode in {"barge", "barge-resume"}

    @classmethod
    def load(cls):
        production = os.environ.get("APP_ENV") == "production"
        if production:
            if os.environ.get("GSM_LIVEKIT_ENABLED", "").lower() not in {"1", "true"}:
                raise ValueError("production LiveKit requires explicit worker opt-in")
            if (any(os.environ.get(name) for name in (
                    "GSM_LIVEKIT_WORKER_QA", "GSM_LIVEKIT_BASELINE_MODE",
                    "GSM_LIVEKIT_BASELINE_WAV", "GSM_LIVEKIT_VIETNOTE_TRACE"))
                    or any(os.environ.get(name, "").lower() in {"1", "true"} for name in (
                        "GSM_LIVEKIT_NATIVE_GRAPH_QA", "GSM_LIVEKIT_CONSENT_QA", "GSM_LIVEKIT_AOEDE_QA",
                        "GSM_LIVEKIT_PIPECAT_SHADOW", "GSM_B3_SHADOW_RECOVERY"))):
                raise ValueError("production LiveKit cannot use QA fixtures, tracing or shadow mode")
        elif os.environ.get("GSM_LIVEKIT_WORKER_QA") != "isolated-voice":
            raise ValueError("explicit isolated voice QA opt-in required")
        if os.environ.get("GSM_VOICE_SERVICE_SECRET"):
            raise ValueError("general voice service credential must not be present in worker")
        server = local_url(os.environ["LIVEKIT_URL"], {"ws"}, {"127.0.0.1", "localhost", "livekit"})
        backend_hosts = {"127.0.0.1", "localhost"} if production else {"127.0.0.1", "localhost", "backend"}
        backend = local_url(os.environ["GSM_LIVEKIT_BACKEND_URL"], {"http"}, backend_hosts)
        config = cls(server, backend, os.environ["LIVEKIT_API_KEY"], os.environ["LIVEKIT_API_SECRET"],
                     os.environ["GSM_LIVEKIT_WORKER_TOKEN"], os.environ.get("GSM_LIVEKIT_AGENT_NAME", "gsm-transport-qa"),
                     os.environ.get("GSM_LIVEKIT_CONSENT_QA", "").lower() == "true",
                     os.environ.get("GSM_LIVEKIT_BASELINE_MODE", ""),
                     os.environ.get("GSM_LIVEKIT_BASELINE_WAV", ""),
                     production or os.environ.get("GSM_LIVEKIT_BARGE_FAST_VAD") == "1",
                     os.environ.get("GSM_LIVEKIT_VIETNOTE_MODEL_DIR", ""),
                     os.environ.get("GSM_LIVEKIT_VIETNOTE_TRACE", ""),
                     os.environ.get("GSM_LIVEKIT_AOEDE_QA") == "1",
                     os.environ.get("GSM_LIVEKIT_NATIVE_GRAPH_QA") == "1", production=production)
        if (not config.api_key or len(config.api_secret) < 32 or len(config.worker_token) < 32
                or not config.agent_name.strip()):
            raise ValueError("invalid LiveKit worker configuration")
        if production:
            if not os.environ.get("GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR") or os.environ.get("GOOGLE_TTS_STREAMING") != "1":
                raise ValueError("production LiveKit requires pinned ChunkFormer and streaming Aoede")
            return config
        if (config.baseline_mode not in {"", "legacy", "native", "barge", "barge-resume", "vietnote"}
                or (config.baseline_mode and (not config.baseline_wav
                                             or (config.consent_qa != (config.baseline_mode == "legacy")
                                                 and not config.native_graph_qa)))):
            raise ValueError("invalid QA baseline configuration")
        if config.barge_fast_vad and config.baseline_mode not in {"barge", "vietnote"}:
            raise ValueError("fast VAD requires true barge QA mode")
        if config.baseline_mode == "vietnote" and not config.vietnote_model_dir:
            raise ValueError("GSM_LIVEKIT_VIETNOTE_MODEL_DIR is required for VietNote FP32")
        if config.baseline_mode == "vietnote" and not config.barge_fast_vad:
            raise ValueError("VietNote QA requires the validated fast VAD")
        if config.aoede_qa and (config.baseline_mode != "vietnote" or not config.vietnote_trace):
            raise ValueError("Aoede QA requires VietNote QA and a local trace")
        if config.native_graph_qa and (not config.aoede_qa or os.environ.get("GOOGLE_TTS_STREAMING") != "1"):
            raise ValueError("Native graph QA requires VietNote and Aoede streaming")
        return config
