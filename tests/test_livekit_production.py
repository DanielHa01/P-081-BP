import asyncio
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from src.config import Settings
from src.gsm import livekit_api, livekit_media, livekit_sessions
from src.gsm.auth import GsmError
from src.services.livekit_worker.config import Config

HOST = "voice.example.test"
TOKEN = "worker-token-" + "w" * 32
SFU_SECRET = "sfu-token-" + "s" * 32
WS_SECRET = "websocket-token-" + "v" * 32


def production_settings(**overrides):
    values = dict(
        app_env="production",
        gsm_release_voice_mode="FULL",
        gsm_enable_mock=False,
        gsm_web_session_allow_http_loopback=False,
        cors_origins=f"https://{HOST}",
        gsm_web_session_origins=f"https://{HOST}",
        gsm_voice_ws_url=f"wss://{HOST}/api/v1/voice-stream",
        gsm_livekit_enabled=True,
        gsm_livekit_url=f"wss://{HOST}/",
        gsm_livekit_api_url="http://livekit:7880",
        gsm_livekit_api_key="fixture",
        gsm_livekit_api_secret=SFU_SECRET,
        gsm_livekit_worker_token=TOKEN,
        gsm_voice_service_secret=WS_SECRET,
    )
    return Settings(_env_file=None, **(values | overrides))


@pytest.mark.parametrize("overrides", [
    {"gsm_release_voice_mode": "HUMAN_ONLY"},
    {"gsm_livekit_consent_qa": True},
    {"gsm_livekit_worker_token": WS_SECRET},
    {"gsm_livekit_worker_token": SFU_SECRET},
    {"gsm_livekit_baseline_wav": "fixture.wav"},
])
def test_production_livekit_rejects_unsafe_profile(overrides):
    with pytest.raises(ValidationError, match="Production LiveKit"):
        production_settings(**overrides)


def test_production_worker_authorization_is_loopback_and_token_bound(monkeypatch):
    settings = production_settings()
    monkeypatch.setattr(livekit_api, "get_settings", lambda: settings)

    def request(token, peer="127.0.0.1", *, forwarded=""):
        return SimpleNamespace(headers={"X-LiveKit-Worker-Token": token, "X-Forwarded-For": forwarded},
                               client=SimpleNamespace(host=peer))

    livekit_api.authorize_worker(request(TOKEN))
    for attempt in (request(WS_SECRET), request(SFU_SECRET), request(""),
                    request(TOKEN, "203.0.113.1", forwarded="127.0.0.1")):
        with pytest.raises(GsmError) as error:
            livekit_api.authorize_worker(attempt)
        assert error.value.status == 401
    settings.gsm_livekit_enabled = False
    with pytest.raises(GsmError):
        livekit_api.authorize_worker(request(TOKEN))


@pytest.mark.parametrize("endpoint", [
    "ws://voice.example.test/",
    "wss://other.example.test/",
    "wss://voice.example.test:443/",
    "wss://voice.example.test/rtc",
])
def test_production_browser_sfu_endpoint_requires_same_origin_wss(monkeypatch, endpoint):
    settings = production_settings()
    monkeypatch.setattr(livekit_media, "get_settings", lambda: settings)
    assert livekit_media.configured() is settings
    settings.gsm_livekit_url = endpoint
    with pytest.raises(GsmError):
        livekit_media.configured()


def test_production_graph_and_consent_do_not_depend_on_qa(monkeypatch):
    settings = production_settings()
    monkeypatch.setattr(livekit_sessions, "get_settings", lambda: settings)
    assert livekit_sessions.native_graph_enabled()
    assert livekit_sessions.native_booking_enabled()
    assert not livekit_sessions.consent_qa_enabled()
    settings.gsm_livekit_enabled = False
    assert not livekit_sessions.native_graph_enabled()
    assert not livekit_sessions.consent_enabled()


@pytest.fixture
def worker_environment(monkeypatch):
    for name in ("GSM_LIVEKIT_WORKER_QA", "GSM_LIVEKIT_BASELINE_MODE", "GSM_LIVEKIT_BASELINE_WAV",
                 "GSM_LIVEKIT_VIETNOTE_TRACE", "GSM_LIVEKIT_NATIVE_GRAPH_QA", "GSM_LIVEKIT_CONSENT_QA",
                 "GSM_LIVEKIT_AOEDE_QA", "GSM_LIVEKIT_PIPECAT_SHADOW", "GSM_B3_SHADOW_RECOVERY",
                 "GSM_VOICE_SERVICE_SECRET"):
        monkeypatch.delenv(name, raising=False)
    for name, value in {
        "APP_ENV": "production", "GSM_LIVEKIT_ENABLED": "true", "LIVEKIT_URL": "ws://livekit:7880",
        "GSM_LIVEKIT_BACKEND_URL": "http://127.0.0.1:8000", "LIVEKIT_API_KEY": "fixture",
        "LIVEKIT_API_SECRET": SFU_SECRET, "GSM_LIVEKIT_WORKER_TOKEN": TOKEN,
        "GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR": "/chunkformer-model", "GOOGLE_TTS_STREAMING": "1",
    }.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_production_worker_requires_no_wav_or_trace(worker_environment):
    worker = Config.load()
    assert worker.production and worker.vietnote and worker.native_graph and worker.aoede
    assert worker.consent and worker.barge and worker.barge_fast_vad
    assert not any((worker.baseline_mode, worker.baseline_wav, worker.vietnote_trace))


@pytest.mark.parametrize(("name", "value"), [
    ("GSM_LIVEKIT_ENABLED", "false"),
    ("GSM_LIVEKIT_WORKER_QA", "isolated-voice"),
    ("GSM_LIVEKIT_PIPECAT_SHADOW", "1"),
    ("GSM_B3_SHADOW_RECOVERY", "1"),
    ("GSM_LIVEKIT_BACKEND_URL", "http://backend:8000"),
    ("GSM_LIVEKIT_BASELINE_WAV", "fixture.wav"),
    ("GSM_LIVEKIT_VIETNOTE_TRACE", "trace.jsonl"),
    ("GOOGLE_TTS_STREAMING", "0"),
    ("GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR", ""),
])
def test_production_worker_fails_closed(worker_environment, name, value):
    worker_environment.setenv(name, value)
    with pytest.raises(ValueError):
        Config.load()


@pytest.mark.parametrize("enabled", [False, True])
def test_production_mounts_only_runtime_routes_on_opt_in(enabled):
    settings = production_settings(gsm_livekit_enabled=enabled)
    env = {**os.environ, **{
        name.upper(): value for name, value in settings.model_dump(mode="json").items()
        if isinstance(value, str) and not value.startswith("**********")
    }}
    env.update(
        GSM_LIVEKIT_ENABLED=str(enabled), GSM_ENABLE_MOCK="false", GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK="false",
        GSM_LIVEKIT_API_SECRET=SFU_SECRET, GSM_LIVEKIT_WORKER_TOKEN=TOKEN, GSM_VOICE_SERVICE_SECRET=WS_SECRET,
        LIVEKIT_EXPECTED_STATUS="422" if enabled else "404",
    )
    check = """
import os
from uuid import uuid4
from fastapi.testclient import TestClient
from src.main import app
http = TestClient(app)
call = uuid4()
base = f'/api/v1/calls/{call}/livekit'
assert http.post(base + '/join', json={}).status_code == int(os.environ['LIVEKIT_EXPECTED_STATUS'])
assert http.post(base + '/client-diagnostics', json={}).status_code == 404
assert http.get(f'/api/v1/internal/voice/livekit/{call}/semantic-grant').status_code == 404
assert http.post('/api/v1/chat', json={}).status_code == 404
"""
    result = subprocess.run([sys.executable, "-c", check], env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr

def test_production_lifespan_starts_native_authority_and_websocket_host(monkeypatch):
    from fastapi import FastAPI

    from src import main
    from src.services.voice_booking import host as voice_host

    settings = production_settings()
    authority = SimpleNamespace(prepare=AsyncMock(), close=AsyncMock())
    voice = SimpleNamespace(stt=SimpleNamespace(warmup=AsyncMock()), tts=SimpleNamespace(warmup=AsyncMock()),
                            prepare_capture=AsyncMock(), close=Mock(), human_only=False)
    configure = Mock()

    async def idle():
        await asyncio.Future()

    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "validate_native_api", Mock(return_value={"release_sha": "fixture"}))
    monkeypatch.setattr(main, "configure_livekit", configure)
    monkeypatch.setattr(main, "AuthorityReader", lambda _: authority)
    monkeypatch.setattr(main, "run_periodically", idle)
    monkeypatch.setattr(main, "reconcile_voice_sessions", idle)
    monkeypatch.setattr(voice_host, "configured_host", lambda _: voice)
    app = FastAPI()

    async def exercise():
        async with main.lifespan(app):
            assert app.state.voice_host is voice
            capabilities = main.voice_capabilities(app, settings)
            assert capabilities["ai_voice_transport"] == "LIVEKIT" and capabilities["human_audio_available"]

    asyncio.run(exercise())
    configure.assert_called_once()
    authority.prepare.assert_awaited_once()
    authority.close.assert_awaited_once()
    voice.stt.warmup.assert_awaited_once()
    voice.close.assert_called_once()
