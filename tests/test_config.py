import pytest
from pydantic import ValidationError

from src.config import Settings
from src.services.livekit_worker.config import Config as WorkerConfig


def test_agent_max_iterations_default_matches_env_example():
    assert Settings(_env_file=None).agent_max_iterations == 8


def test_env_example_value_is_accepted(monkeypatch):
    monkeypatch.setenv("AGENT_MAX_ITERATIONS", "8")
    assert Settings(_env_file=None).agent_max_iterations == 8


@pytest.mark.parametrize(
    ("app_env", "mode", "consent", "allowed"),
    [
        ("test", "legacy", True, True),
        ("test", "native", False, True),
        ("test", "native", True, False),
        ("test", "barge", False, True),
        ("test", "vietnote", False, True),
        ("test", "barge-resume", True, False),
        ("production", "barge-resume", False, False),
        ("production", "vietnote", False, False),
        ("test", "legacy", False, False),
        ("development", "native", False, False),
        ("production", "legacy", True, False),
    ],
)
def test_livekit_audio_baseline_is_test_only(app_env, mode, consent, allowed):
    settings = dict(app_env=app_env, gsm_livekit_enabled=True, gsm_livekit_pipeline_qa=True,
                    gsm_livekit_consent_qa=consent, gsm_livekit_baseline_mode=mode,
                    gsm_livekit_baseline_wav="fixture.wav")
    if allowed:
        assert Settings(_env_file=None, **settings).gsm_livekit_baseline_mode == mode
    else:
        with pytest.raises(ValidationError, match="LiveKit baseline requires isolated test settings"):
            Settings(_env_file=None, **settings)


@pytest.mark.parametrize("mode,fast,allowed", [
    ("barge", "1", True), ("barge", "0", True), ("barge-resume", "1", False), ("native", "1", False),
])
def test_fast_barge_detection_is_scoped_to_true_interruption(monkeypatch, mode, fast, allowed):
    values = {
        "GSM_LIVEKIT_WORKER_QA": "isolated-voice",
        "LIVEKIT_URL": "ws://127.0.0.1:17880",
        "GSM_LIVEKIT_BACKEND_URL": "http://127.0.0.1:18081",
        "LIVEKIT_API_KEY": "local",
        "LIVEKIT_API_SECRET": "a" * 32,
        "GSM_LIVEKIT_WORKER_TOKEN": "b" * 32,
        "GSM_LIVEKIT_CONSENT_QA": "false",
        "GSM_LIVEKIT_BASELINE_MODE": mode,
        "GSM_LIVEKIT_BASELINE_WAV": "fixture.wav",
        "GSM_LIVEKIT_BARGE_FAST_VAD": fast,
    }
    monkeypatch.delenv("GSM_VOICE_SERVICE_SECRET", raising=False)
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    if allowed:
        assert WorkerConfig.load().barge_fast_vad is (fast == "1")
    else:
        with pytest.raises(ValueError, match="true barge"):
            WorkerConfig.load()
