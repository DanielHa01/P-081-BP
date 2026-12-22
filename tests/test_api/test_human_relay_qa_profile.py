"""Startup and readiness boundaries for the opt-in human relay QA host."""

from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from scripts.gsm_auth.preflight import release_capabilities
from src.config import Settings
from src.main import app
from src.services.voice_booking import host

ORIGIN = "http://127.0.0.1:5195"
RELAY = {
    "app_env": "test",
    "gsm_manual_input_policy": "NONVOICE_PILOT",
    "gsm_human_relay_qa": True,
    "gsm_voice_ws_url": "ws://127.0.0.1:5195/api/v1/voice-stream",
    "cors_origins": ORIGIN,
    "gsm_web_session_origins": ORIGIN,
}
LOCAL_ORIGINS = "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173"
LOCAL_RELAY = {
    **RELAY,
    "gsm_human_relay_qa": False,
    "gsm_human_relay_enabled": True,
    "gsm_voice_ws_url": "ws://localhost:8080/api/v1/voice-stream",
    "cors_origins": LOCAL_ORIGINS,
    "gsm_web_session_origins": LOCAL_ORIGINS,
}
RELEASE_ORIGIN = "https://release.example.test"
RELEASE = {
    "app_env": "production",
    "gsm_manual_input_policy": "NONVOICE_PILOT",
    "gsm_web_session_allow_http_loopback": False,
    "gsm_web_session_origins": RELEASE_ORIGIN,
    "cors_origins": RELEASE_ORIGIN,
    "gsm_voice_ws_url": "wss://release.example.test/api/v1/voice-stream",
    "gsm_map_provider": "VIETMAP",
    "vietmap_api_key": "fixture",
}


@pytest.mark.parametrize("overrides", [
    {"app_env": "test"}, {"gsm_enable_mock": True}, {"gsm_web_session_allow_http_loopback": True},
    {"gsm_voice_ws_url": "ws://release.example.test/api/v1/voice-stream"},
    {"gsm_voice_ws_url": "wss://release.example.test/wrong"},
    {"cors_origins": RELEASE_ORIGIN + ",https://other.example.test"},
    {"gsm_web_session_origins": "https://other.example.test"}, {"gsm_human_relay_qa": True},
    {"gsm_human_relay_enabled": True},
])
def test_release_rejects_incompatible_origins_and_development_flags(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **RELEASE | overrides, gsm_release_voice_mode="FULL")


@pytest.mark.parametrize("mode", ["FULL", "HUMAN_ONLY", "OFF"])
def test_release_web_acceptance_keeps_manual_pickup_for_every_audio_mode(monkeypatch, mode):
    settings = Settings(_env_file=None, **RELEASE, gsm_release_voice_mode=mode)
    monkeypatch.setattr("src.main.get_settings", lambda: settings)
    monkeypatch.setattr("src.main.check_readiness", lambda: None)
    monkeypatch.setattr("src.main.email_otp.available", lambda _: True)
    monkeypatch.setattr("src.main.web_session.ready", lambda _: True)
    runtime = Mock(human_only=False)
    runtime.stt.warmup = AsyncMock()
    runtime.tts.warmup = AsyncMock()
    runtime.prepare_capture = AsyncMock()
    agent_factory = Mock(return_value=runtime)
    monkeypatch.setattr(host, "configured_host", agent_factory)
    with TestClient(app) as client:
        ready = client.get("/ready")
        assert ready.status_code == 200
        caps = ready.json()["capabilities"]
        assert release_capabilities(caps, RELEASE_ORIGIN, mode)
        assert caps["voice_endpoint_origin"] == ("wss://release.example.test" if mode != "OFF" else None)
        assert caps["human_audio_available"] is (mode != "OFF")
        assert caps["ai_voice_available"] is (mode == "FULL")
        assert caps["pickup_location_can_start_call"] is True
        assert not release_capabilities({**caps, "maps_configured": False}, RELEASE_ORIGIN, mode)
    assert agent_factory.call_count == int(mode == "FULL")


@pytest.mark.parametrize("overrides", [
    {"app_env": "production"},
    {"gsm_manual_input_policy": "VOICE_FIRST"},
    {"gsm_voice_ws_url": "ws://10.0.0.2:5195/api/v1/voice-stream"},
    {"gsm_voice_ws_url": "ws://127.0.0.1:5195/wrong"},
    {"gsm_voice_ws_url": "ws://127.0.0.1:5195/api/v1/voice-stream?ticket=disallowed"},
    {"cors_origins": "http://127.0.0.1:5194"},
    {"cors_origins": f"{ORIGIN},http://127.0.0.1:5194"},
    {"gsm_web_session_origins": "http://127.0.0.1:5194"},
    {"gsm_web_session_allow_http_loopback": False},
])
def test_relay_qa_rejects_invalid_profile(overrides):
    with pytest.raises(ValidationError, match="Human relay QA"):
        Settings(_env_file=None, **{**RELAY, **overrides})


def test_relay_qa_accepts_matching_https_profile():
    https = "https://relay.example.test"
    settings = Settings(_env_file=None, **{
        **RELAY,
        "cors_origins": https,
        "gsm_web_session_origins": https,
        "gsm_web_session_allow_http_loopback": False,
        "gsm_voice_ws_url": "wss://relay.example.test/api/v1/voice-stream",
    })
    assert settings.gsm_human_relay_qa is True


@pytest.mark.parametrize("overrides", [
    {"app_env": "production"},
    {"gsm_manual_input_policy": "VOICE_FIRST"},
    {"gsm_voice_ws_url": ""},
    {"gsm_voice_ws_url": "ws://localhost:8080/api/v1/voice-stream#unsafe"},
    {"gsm_voice_ws_url": "ws://example.test:8080/api/v1/voice-stream"},
    {"cors_origins": "http://127.0.0.1:8080"},
    {"gsm_web_session_origins": "http://127.0.0.1:8080"},
    {"cors_origins": f"{LOCAL_ORIGINS},http://example.test"},
    {"gsm_web_session_allow_http_loopback": False},
])
def test_local_relay_rejects_invalid_profile(overrides):
    with pytest.raises(ValidationError, match="Local human relay"):
        Settings(_env_file=None, **{**LOCAL_RELAY, **overrides})


def test_local_relay_does_not_relax_qa_origin_validation():
    with pytest.raises(ValidationError, match="Human relay QA"):
        Settings(_env_file=None, **{**LOCAL_RELAY, "gsm_human_relay_qa": True})


def test_local_relay_starts_human_only_with_existing_loopback_origins(monkeypatch):
    settings = Settings(_env_file=None, **LOCAL_RELAY)
    monkeypatch.setattr("src.main.get_settings", lambda: settings)
    monkeypatch.setattr("src.main.check_readiness", lambda: None)
    factory = Mock()
    factory.return_value.human_only = True
    graph_factory = Mock(side_effect=AssertionError("Agent host must stay disabled"))
    monkeypatch.setattr(host, "VoiceHost", factory)
    monkeypatch.setattr(host, "configured_host", graph_factory)
    with TestClient(app) as client:
        capabilities = client.get("/ready").json()["capabilities"]
        assert capabilities["human_relay_qa"] is False
        assert capabilities["human_audio_available"] is True
        assert capabilities["ai_voice_available"] is False
        assert capabilities["voice_configured"] is False
        assert capabilities["voice_endpoint_origin"] == "ws://localhost:8080"
        backend, graph, stt, tts = factory.call_args.args
        assert isinstance(backend, host.GsmVoiceStore)
        assert graph is stt is tts is None
        assert factory.call_args.kwargs == {"origins": set(LOCAL_ORIGINS.split(",")), "human_only": True}
    factory.return_value.close.assert_called_once()
    graph_factory.assert_not_called()


@pytest.mark.parametrize("relay_enabled, url_configured", [(False, False), (False, True), (True, True)])
def test_nonvoice_startup_and_readiness(relay_enabled, url_configured, monkeypatch):
    settings = Settings(_env_file=None, **{
        **RELAY, "gsm_human_relay_qa": relay_enabled,
        "gsm_voice_ws_url": RELAY["gsm_voice_ws_url"] if url_configured else "",
    })
    monkeypatch.setattr("src.main.get_settings", lambda: settings)
    monkeypatch.setattr("src.main.check_readiness", lambda: None)
    factory = Mock()
    factory.return_value.human_only = True
    graph_factory = Mock(side_effect=AssertionError("Agent host must stay disabled"))
    monkeypatch.setattr(host, "VoiceHost", factory)
    monkeypatch.setattr(host, "configured_host", graph_factory)
    with TestClient(app) as client:
        ready = client.get("/ready")
        assert ready.status_code == 200
        capabilities = ready.json()["capabilities"]
        assert capabilities["human_relay_qa"] is relay_enabled
        assert capabilities["voice_configured"] is False
        assert capabilities["ai_voice_available"] is False
        assert capabilities["human_audio_available"] is relay_enabled
        assert capabilities["pickup_location_can_start_call"] is True
        if relay_enabled:
            assert app.state.voice_host is factory.return_value
            backend, graph, stt, tts = factory.call_args.args
            assert isinstance(backend, host.GsmVoiceStore)
            assert graph is stt is tts is None
            assert factory.call_args.kwargs == {"origins": {ORIGIN}, "human_only": True}
        else:
            assert app.state.voice_host is None
            factory.assert_not_called()
    graph_factory.assert_not_called()
    if relay_enabled:
        factory.return_value.close.assert_called_once()


@pytest.mark.parametrize("endpoint, available", [
    ("wss://app.example.test/api/v1/voice-stream", True),
    ("ws://127.0.0.1:5195/api/v1/voice-stream", False),
    ("wss://app.example.test/wrong", False),
])
def test_voice_first_advertises_both_runtime_capabilities(monkeypatch, endpoint, available):
    settings = Settings(_env_file=None, app_env="production", gsm_manual_input_policy="VOICE_FIRST",
                        gsm_voice_ws_url=endpoint, cors_origins="https://app.example.test")
    monkeypatch.setattr("src.main.get_settings", lambda: settings)
    monkeypatch.setattr("src.main.check_readiness", lambda: None)
    monkeypatch.setattr("src.main.email_otp.available", lambda _: True)
    monkeypatch.setattr("src.main.web_session.ready", lambda _: True)
    runtime = Mock(human_only=False)
    runtime.stt.warmup = AsyncMock()
    runtime.tts.warmup = AsyncMock()
    runtime.prepare_capture = AsyncMock()
    monkeypatch.setattr(host, "configured_host", lambda _: runtime)
    with TestClient(app) as client:
        capabilities = client.get("/ready").json()["capabilities"]
        assert capabilities["ai_voice_available"] is available
        assert capabilities["human_audio_available"] is available
        assert capabilities["voice_endpoint_origin"] == ("wss://app.example.test" if available else None)
