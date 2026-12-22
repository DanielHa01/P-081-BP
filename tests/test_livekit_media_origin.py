from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from src.gsm import livekit_media
from src.gsm.auth import GsmError


@pytest.fixture
def config(monkeypatch):
    settings = SimpleNamespace(
        app_env='test',
        livekit_production_enabled=False,
        gsm_livekit_pipeline_qa=True,
        gsm_web_session_origins='https://voice.example.test',
        gsm_livekit_url='wss://voice.example.test/',
        gsm_livekit_api_url='http://livekit:7880',
        gsm_livekit_api_key='fixture',
        gsm_livekit_api_secret=SecretStr('x' * 32),
        gsm_livekit_agent_name='gsm-transport-qa',
    )
    monkeypatch.setattr(livekit_media, 'get_settings', lambda: settings)
    return settings


def test_configured_accepts_the_allowlisted_web_origin_for_the_browser_only(config):
    assert livekit_media.configured() is config


def test_configured_preserves_local_urls(config):
    config.app_env = 'development'
    config.gsm_livekit_pipeline_qa = False
    config.gsm_livekit_url = 'ws://localhost:17880'
    assert livekit_media.configured() is config


@pytest.mark.parametrize(('field', 'value'), [
    ('gsm_livekit_api_url', 'https://voice.example.test/'),
    ('gsm_livekit_url', 'wss://voice.example.test.evil.test/'),
    ('gsm_livekit_url', 'ws://voice.example.test/'),
    ('gsm_livekit_url', 'wss://voice.example.test:443/'),
    ('gsm_livekit_url', 'wss://voice.example.test:invalid/'),
    ('gsm_livekit_url', 'wss://user@voice.example.test/'),
    ('gsm_livekit_url', 'wss://voice.example.test/rtc'),
    ('gsm_livekit_pipeline_qa', False),
    ('app_env', 'development'),
    ('app_env', 'production'),
])
def test_configured_rejects_external_sfu_outside_isolated_client_origin(config, field, value):
    setattr(config, field, value)
    with pytest.raises(GsmError):
        livekit_media.configured()
