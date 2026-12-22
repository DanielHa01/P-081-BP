import hashlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI

from src.gsm import native_release as release
from src.services.livekit_worker.chunkformer_decoder import MODEL_REVISION, MODEL_SHA256

SHA = "ad7e948256a7be013e76116285dce0289fd796ca"
ORIGIN = "https://voice.example.test"
WSS = "wss://voice.example.test"
SFU_SECRET = "sfu-" + "s" * 32
WORKER_TOKEN = "worker-" + "w" * 32


@pytest.fixture
def runtime(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    for name in MODEL_SHA256:
        (model / name).touch()
    common = dict(
        APP_ENV="production", GSM_ENABLE_MOCK="0", GSM_LIVEKIT_ENABLED="1",
        GSM_LIVEKIT_APPLICATION_EVENTS="1", GOOGLE_TTS_STREAMING="1",
        GOOGLE_TTS_VOICE="vi-VN-Chirp3-HD-Aoede", GOOGLE_TTS_DISABLE_LOCAL_CAP="0",
        GSM_NATIVE_RELEASE_ENVIRONMENT="production", GSM_RELEASE_SHA=SHA, GSM_LIVEKIT_AGENT_NAME="gsm-native",
        GSM_NATIVE_WORKER_ATTESTATION=str(tmp_path / "worker.json"),
        GSM_VOICE_USAGE_DIR=str(tmp_path), GOOGLE_TTS_LIMIT_CHARACTERS="60000",
    )
    api = common | dict(
        GSM_RELEASE_VOICE_MODE="FULL", GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK="false", GSM_STRUCTURED_DIALOGUE="1",
        GSM_MANUAL_INPUT_POLICY="NONVOICE_PILOT", GSM_NLU_MAP_JUDGE_PROVIDER="DEEPSEEK",
        GSM_NLU_CONSENT_PROVIDER="JEV", GSM_MAP_PROVIDER="VIETMAP", CORS_ORIGINS=ORIGIN,
        GSM_WEB_SESSION_ORIGINS=ORIGIN, GSM_VOICE_PILOT_CAPTION_ORIGIN=ORIGIN,
        GSM_VOICE_WS_URL=WSS + "/api/v1/voice-stream", GSM_LIVEKIT_URL=WSS + "/",
        GSM_LIVEKIT_API_URL="http://livekit:7880", SMTP_HOST="smtp.example.test",
        DATABASE_URL="fixture", REDIS_URL="fixture", GSM_JWT_SECRET="fixture",
        OTP_HMAC_SECRET="fixture", SMTP_APP_PASSWORD="fixture", GSM_LIVEKIT_API_KEY="fixture",
        GSM_LIVEKIT_API_SECRET=SFU_SECRET, GSM_LIVEKIT_WORKER_TOKEN=WORKER_TOKEN,
        GSM_NLU_REQUESTS_PER_CALL="40", GSM_NLU_REQUESTS_PER_DAY="2000",
        DEEPSEEK_API_KEY="deepseek", TYPESAFE_API_KEY="jev", VIETMAP_API_KEY="maps",
    )
    worker = common | dict(
        GSM_LIVEKIT_WEBRTC_BARGE_IN="1", GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR=str(model),
        GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS="60", LIVEKIT_URL="ws://livekit:7880",
        GSM_LIVEKIT_BACKEND_URL="http://127.0.0.1:8000", LIVEKIT_API_KEY="fixture",
        LIVEKIT_API_SECRET=SFU_SECRET, GSM_LIVEKIT_WORKER_TOKEN=WORKER_TOKEN,
    )
    settings = SimpleNamespace(gsm_obs_enabled=False, **{key.lower(): value for key, value in api.items()})
    return api, worker, settings


def test_shared_contract_and_provenance(runtime):
    api, worker, settings = runtime
    assert release.validate_worker(worker) == release.validate_api(settings, api)
    artifact = release.release_manifest()["artifacts"]
    assert artifact["chunkformer_revision"] == MODEL_REVISION
    assert set(artifact["chunkformer_files"]) == set(MODEL_SHA256)


def test_native_observability_is_metadata_only_and_part_of_attestation(runtime, tmp_path):
    api, worker, settings = runtime
    for name in ("operational", "worker-operational"):
        (tmp_path / (name + ".jsonl")).touch()
    shared = {
        "GSM_OBS_OTLP_ENDPOINT": "http://172.29.251.1:4316/v1/traces", "GSM_OBS_ENVIRONMENT": "pilot",
        "GSM_OBS_GCP_PROJECT": "gsm-test", "GSM_OBS_SAMPLING_RATE": "0.1", "GSM_OBS_SPOOL_DIRECTORY": str(tmp_path),
    }
    settings.gsm_obs_enabled = True
    for key, value in shared.items():
        setattr(settings, key.lower(), float(value) if key == "GSM_OBS_SAMPLING_RATE" else value)
    api |= shared | {"GSM_OBS_ENABLED": "1"}
    worker |= shared | {"GSM_LIVEKIT_OTEL": "1"}
    expected = release.validate_api(settings, api)
    assert expected == release.validate_worker(worker)
    assert expected != release.validate_worker(worker | {"GSM_OBS_SAMPLING_RATE": "0.2"})
    for override in (
        {"GSM_OBS_OTLP_ENDPOINT": "https://public.example.test/v1/traces"},
        {"GSM_OBS_SAMPLING_RATE": "0.4"}, {"GSM_LIVEKIT_SEMANTIC_CONTENT": "1"},
        {"GSM_VOICE_TRACE": "1"},
    ):
        with pytest.raises(release.ReleaseConfigurationError):
            release.validate_worker(worker | override)


@pytest.mark.parametrize(("role", "key", "invalid"), [
    ("api", "GSM_LIVEKIT_APPLICATION_EVENTS", "true"),
    ("worker", "GSM_LIVEKIT_APPLICATION_EVENTS", ""),
    ("api", "GSM_MANUAL_INPUT_POLICY", "VOICE_FIRST"),
    ("api", "GSM_VOICE_PILOT_CAPTION_ORIGIN", "https://other.example.test"),
    ("api", "GSM_NLU_MAP_JUDGE_PROVIDER", "JEV"),
    ("api", "GSM_NLU_CONSENT_PROVIDER", "DEEPSEEK"),
    ("api", "TYPESAFE_API_KEY", ""),
    ("api", "GSM_RELEASE_SHA", "ad7e948"),
    ("api", "GSM_NLU_REQUESTS_PER_DAY", ""),
    ("api", "GSM_NLU_DISABLE_LOCAL_CAP", "1"),
    ("api", "GSM_LIVEKIT_API_URL", "http://other:7880"),
    ("worker", "GSM_LIVEKIT_AGENT_NAME", "gsm-transport-qa"),
    ("api", "GSM_OBS_QA_FULL_SAMPLE", "true"),
    ("worker", "GSM_LIVEKIT_WEBRTC_BARGE_IN", "0"),
    ("worker", "GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR", "relative/path"),
    ("worker", "GSM_B3_SHADOW_RECOVERY", "1"),
    ("worker", "GOOGLE_TTS_STREAMING", "0"),
    ("worker", "GOOGLE_TTS_LIMIT_CHARACTERS", "0"),
    ("worker", "GOOGLE_TTS_DISABLE_LOCAL_CAP", "1"),
    ("worker", "GOOGLE_TTS_VOICE", "vi-VN-Standard-A"),
    ("worker", "GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS", "0"),
    ("worker", "GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS", "Infinity"),
    ("worker", "DATABASE_URL", "do-not-echo"),
    ("worker", "GSM_LIVEKIT_BACKEND_URL", "http://backend:8000"),
    ("worker", "GSM_LIVEKIT_WORKER_QA", "isolated-voice"),
])
def test_misconfiguration_fails_closed(runtime, role, key, invalid):
    api, worker, settings = runtime
    with pytest.raises(release.ReleaseConfigurationError) as caught:
        if role == "api":
            release.validate_api(settings, api | {key: invalid})
        else:
            release.validate_worker(worker | {key: invalid})
    assert "do-not-echo" not in str(caught.value)


def test_staging_can_preserve_existing_zero_turn_cap(runtime):
    _, worker, _ = runtime
    assert release.validate_worker(worker | {
        "GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS": "0", "GSM_NATIVE_RELEASE_ENVIRONMENT": "staging",
    })["profile"] == "staging"


def test_vietnote_is_staging_only_and_changes_both_attestations(runtime, tmp_path):
    api, worker, settings = runtime
    for name in ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt"):
        (tmp_path / name).touch()
    model = {"GSM_LIVEKIT_STT_MODEL": "VIETNOTE_FP32"}
    staging = {"GSM_NATIVE_RELEASE_ENVIRONMENT": "staging"}
    with pytest.raises(release.ReleaseConfigurationError):
        release.validate_api(settings, api | model)
    with pytest.raises(release.ReleaseConfigurationError):
        release.validate_worker(worker | model)

    expected = release.validate_api(settings, api | staging | model)
    actual = release.validate_worker(worker | staging | model | {"GSM_LIVEKIT_VIETNOTE_MODEL_DIR": str(tmp_path)})
    assert actual == expected
    assert expected["model_revision"] == "vietnote-fp32-pinned"
    assert release.validate_api(settings, api | staging) != expected


def test_readiness_requires_worker_attestation_and_live_health(runtime, monkeypatch):
    api, worker, settings = runtime
    expected = release.validate_api(settings, api)
    port = Mock()
    port.getresponse.return_value.status = 200
    monkeypatch.setattr(release.http.client, "HTTPConnection", Mock(return_value=port))
    monkeypatch.setenv("GSM_NATIVE_WORKER_ATTESTATION", worker["GSM_NATIVE_WORKER_ATTESTATION"])
    assert not release.worker_ready(expected, api)
    release.attest_warmed_worker(release.validate_worker(worker | {"GSM_RELEASE_SHA": "b" * 40}))
    assert not release.worker_ready(expected, api)
    release.attest_warmed_worker(release.validate_worker(worker | {"GOOGLE_TTS_LIMIT_CHARACTERS": "60001"}))
    assert not release.worker_ready(expected, api)
    release.attest_warmed_worker(release.validate_worker(worker | {"LIVEKIT_API_SECRET": "wrong-secret-" + "x" * 32}))
    assert not release.worker_ready(expected, api)
    port.request.assert_not_called()
    release.attest_warmed_worker(release.validate_worker(worker))
    port.getresponse.return_value.status = 503
    assert not release.worker_ready(expected, api)
    port.getresponse.return_value.status = 200
    assert release.worker_ready(expected, api)
    release.clear_worker_attestation()
    assert not release.worker_ready(expected, api)


def test_ready_does_not_advertise_native_before_worker_warm(runtime, monkeypatch):
    from src import main

    _, _, settings = runtime
    settings = SimpleNamespace(**(vars(settings) | {
        "livekit_production_enabled": True, "vietmap_api_key": SimpleNamespace(get_secret_value=lambda: "test"),
        "gsm_human_relay_qa": False, "gsm_location_max_age_s": 120, "gsm_location_max_accuracy_m": 200,
        "gsm_location_future_skew_s": 30,
    }))
    app = FastAPI()
    app.state.voice_host = SimpleNamespace(human_only=False)
    app.state.native_release = {"release_sha": SHA}
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "check_readiness", lambda: None)
    monkeypatch.setattr(main.email_otp, "available", lambda _: True)
    monkeypatch.setattr(main.web_session, "ready", lambda _: True)
    monkeypatch.setattr(main.phone_auth, "effective_mode", lambda _: "DISABLED")
    monkeypatch.setattr(main, "native_worker_ready", lambda _: False)
    response = main.ready(SimpleNamespace(app=app))
    assert response["status"] == "ready"
    assert "ai_voice_transport" not in response["capabilities"]
    assert response["capabilities"]["ai_voice_available"] is False
    assert response["capabilities"]["human_audio_available"] is True
    monkeypatch.setattr(main, "native_worker_ready", lambda _: True)
    assert main.ready(SimpleNamespace(app=app))["capabilities"]["ai_voice_transport"] == "LIVEKIT"
    settings.livekit_production_enabled = False
    monkeypatch.setattr(main, "native_worker_ready", lambda _: pytest.fail("WS must not depend on the Native worker"))
    assert main.ready(SimpleNamespace(app=app))["status"] == "ready"


def test_frontend_provenance_rejects_unknown_source_and_corrupt_bundle(tmp_path):
    bundle = "assets/CallPage-fixture.js"
    (tmp_path / "assets").mkdir()
    files = {"index.html": b"html", bundle: b"javascript"}
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    proof = {
        "release_sha": SHA, "vite_tile_key_configured": True, "frontend_archive_sha256": "a" * 64, "lock_sha256": "b" * 64,
        "build_flags": release.release_manifest()["fixed"]["frontend"] |
        {"VITE_VOICE_WS_ORIGIN": WSS, "VITE_GSM_RELEASE_SHA": SHA},
        "web": {name: hashlib.sha256(content).hexdigest() for name, content in files.items()},
    }
    assert release.verify_web_artifact(proof, tmp_path, SHA, ORIGIN) == 2
    with pytest.raises(release.ReleaseConfigurationError):
        release.verify_web_artifact(proof, tmp_path, "b" * 40, ORIGIN)
    unexpected = tmp_path / "unknown.js"
    unexpected.touch()
    with pytest.raises(release.ReleaseConfigurationError, match="exact manifest inventory"):
        release.verify_web_artifact(proof, tmp_path, SHA, ORIGIN)
    unexpected.unlink()
    (tmp_path / bundle).write_bytes(b"corrupt")
    with pytest.raises(release.ReleaseConfigurationError, match="asset SHA-256"):
        release.verify_web_artifact(proof, tmp_path, SHA, ORIGIN)
