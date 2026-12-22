"""Configuration and readiness gates for the production-mode Native LiveKit release."""

import argparse
import hashlib
import hmac
import http.client
import json
import os
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from src.gsm.voice_capabilities import voice_endpoint_origin
from src.observability.exporter import validate_endpoint

MANIFEST = Path(__file__).with_name("native_release_manifest.json")
SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")


class ReleaseConfigurationError(ValueError):
    """Report the failing requirement without rendering credentials or environment values."""


def require(condition: bool, requirement: str) -> None:
    if not condition:
        raise ReleaseConfigurationError(f"Native release requires {requirement}")


@cache
def release_manifest():
    return json.loads(MANIFEST.read_bytes())


def _integer(env: Mapping[str, str], name: str) -> int:
    raw = env.get(name, "")
    require(bool(re.fullmatch(r"[0-9]{1,10}", raw)), name + " as an explicit non-negative integer")
    return int(raw)


def native_stt_model(env: Mapping[str, str]) -> str:
    model = env.get("GSM_LIVEKIT_STT_MODEL", "CHUNKFORMER")
    require(model == "CHUNKFORMER" or
            (model == "VIETNOTE_FP32" and env.get("GSM_NATIVE_RELEASE_ENVIRONMENT") == "staging"),
            "CHUNKFORMER or the staging-only VIETNOTE_FP32 decoder")
    return model


def validate_runtime(role: str, env: Mapping[str, str]) -> dict:
    manifest = release_manifest()
    require(role in {"api", "worker"}, "a known service role")
    for key, value in (manifest["fixed"]["shared"] | manifest["fixed"][role]).items():
        actual = env.get(key, "")
        if (key == "GSM_LIVEKIT_WEBRTC_BARGE_IN" and role == "worker"
                and env.get("GSM_NATIVE_RELEASE_ENVIRONMENT") == "staging" and actual == "0"):
            continue
        if key in {"GSM_LIVEKIT_ENABLED", "GSM_ENABLE_MOCK", "GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK"}:
            choices = {"true": {"true", "1"}, "false": {"false", "0"}}
            require(actual.lower() in choices[value], key + "=" + value)
        else:
            require(actual == value, key + "=" + value)
    for key in manifest["disabled_flags"]:
        require(env.get(key, "").lower() in {"", "0", "false"}, key + " disabled")
    for key in manifest["empty_for_release"]:
        require(not env.get(key), key + " unset")
    for key in (*manifest["environment_specific"]["shared"], *manifest["environment_specific"][role],
                *manifest["secret_references"][role]):
        require(bool(env.get(key, "").strip()), key + " configured")
    if role == "worker":
        for key in manifest["secret_references"]["worker_forbidden"]:
            require(not env.get(key), key + " excluded from the worker")

    profile = env["GSM_NATIVE_RELEASE_ENVIRONMENT"]
    require(profile in manifest["profiles"], "a declared staging or production profile")
    for key in manifest["profiles"][profile].get("disabled_flags", ()):
        require(env.get(key, "").lower() in {"", "0", "false"}, key + " disabled for the profile")
    require(bool(SHA.fullmatch(env["GSM_RELEASE_SHA"])), "GSM_RELEASE_SHA as a full clean commit SHA")
    require(env["GSM_LIVEKIT_AGENT_NAME"].strip() != "gsm-transport-qa", "an explicit release agent name")
    usage = Path(env["GSM_VOICE_USAGE_DIR"])
    marker = Path(env["GSM_NATIVE_WORKER_ATTESTATION"])
    require(usage.is_absolute() and usage.is_dir(), "an absolute GSM_VOICE_USAGE_DIR directory")
    require(marker.is_absolute() and marker.parent.is_dir() and not marker.is_dir() and not marker.is_symlink(),
            "an absolute GSM_NATIVE_WORKER_ATTESTATION file in a mounted directory")
    require(_integer(env, "GOOGLE_TTS_LIMIT_CHARACTERS") > 0, "a positive GOOGLE_TTS_LIMIT_CHARACTERS")
    sfu_prefix = "GSM_LIVEKIT" if role == "api" else "LIVEKIT"
    token = env["GSM_LIVEKIT_WORKER_TOKEN"]
    fields = [env["GSM_RELEASE_SHA"], env[sfu_prefix + "_API_KEY"], env[sfu_prefix + "_API_SECRET"]]
    require(len(token) >= 32 and len(fields[-1]) >= 32, "worker and SFU credentials at least 32 characters")
    telemetry_flag = "GSM_OBS_ENABLED" if role == "api" else "GSM_LIVEKIT_OTEL"
    if role == "worker":
        require(env.get(telemetry_flag, "") in {"", "0", "1"}, "GSM_LIVEKIT_OTEL set to 0 or 1")
    telemetry = None
    if env.get(telemetry_flag, "").lower() in {"1", "true"}:
        endpoint = env.get("GSM_OBS_OTLP_ENDPOINT", "")
        try:
            validate_endpoint(endpoint, production=True)
        except ValueError:
            require(False, "the private OTLP relay endpoint")
        project = env.get("GSM_OBS_GCP_PROJECT", "")
        require(bool(re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project)), "a Google Cloud telemetry project")
        raw_rate = env.get("GSM_OBS_SAMPLING_RATE", "")
        require(bool(re.fullmatch(r"0\.[0-9]{1,4}", raw_rate)) and 0 < float(raw_rate) <= .25,
                "an explicit telemetry sampling rate above 0 and at most 0.25")
        spool = Path(env.get("GSM_OBS_SPOOL_DIRECTORY", ""))
        channel = spool / ("operational.jsonl" if role == "api" else "worker-operational.jsonl")
        require(spool.is_absolute() and channel.is_file() and not channel.is_symlink()
                and os.access(channel, os.W_OK), "a writable precreated operational telemetry spool")
        require(env.get("GSM_OBS_ENVIRONMENT") == "pilot", "the production-safe pilot telemetry profile")
        telemetry = {"project": project, "rate": float(raw_rate), "endpoint": endpoint}
    return {
        "schema": manifest["schema"],
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "release_sha": env["GSM_RELEASE_SHA"],
        "profile": profile,
        "agent_name": env["GSM_LIVEKIT_AGENT_NAME"],
        "model_revision": (manifest["artifacts"]["chunkformer_revision"]
                           if native_stt_model(env) == "CHUNKFORMER" else "vietnote-fp32-pinned"),
        "usage_directory": str(usage),
        "tts_limit": int(env["GOOGLE_TTS_LIMIT_CHARACTERS"]),
        # The shared local volume proves both credentials agree across processes.
        # This proof never leaves the host in a readiness response.
        "credential_binding": hmac.new(token.encode(), json.dumps(fields).encode(), hashlib.sha256).hexdigest(),
        "telemetry": telemetry,
    }


def validate_api(settings, env: Mapping[str, str] | None = None) -> dict:
    env = os.environ if env is None else env
    expected = validate_runtime("api", env)
    require(bool(expected["telemetry"]) == settings.gsm_obs_enabled, "matching API observability settings")
    if telemetry := expected["telemetry"]:
        require((settings.gsm_obs_gcp_project, settings.gsm_obs_otlp_endpoint, settings.gsm_obs_sampling_rate,
                 settings.gsm_obs_environment, settings.gsm_obs_spool_directory)
                == (telemetry["project"], telemetry["endpoint"], telemetry["rate"], "pilot",
                    env["GSM_OBS_SPOOL_DIRECTORY"]), "matching parsed API telemetry settings")
    if expected["profile"] == "production":
        for name in release_manifest()["environment_specific"]["api_quota"]:
            require(_integer(env, name) > 0, "a positive " + name)
    voice_origin = voice_endpoint_origin(settings)
    require(bool(voice_origin) and voice_origin.startswith("wss://"), "a secure human relay endpoint")
    origin = "https://" + voice_origin.removeprefix("wss://")
    require(settings.cors_origins == settings.gsm_web_session_origins == env["GSM_VOICE_PILOT_CAPTION_ORIGIN"] == origin,
            "the same exact HTTPS origin for captions, CORS, web sessions and human relay")
    require(settings.gsm_livekit_url in {voice_origin, voice_origin + "/"}, "same-origin Native LiveKit WSS")
    # Settings are also supported via dotenv, but runtime gates and deployments must
    # agree with the parsed values seen by the existing handlers.
    for name in ("GSM_MANUAL_INPUT_POLICY", "GSM_NLU_MAP_JUDGE_PROVIDER", "GSM_NLU_CONSENT_PROVIDER", "GSM_MAP_PROVIDER"):
        require(getattr(settings, name.lower()) == env[name], name + " matching API settings")
    return expected


def validate_worker(env: Mapping[str, str] | None = None) -> dict:
    env = os.environ if env is None else env
    expected = validate_runtime("worker", env)
    manifest = release_manifest()
    require(env["GSM_LIVEKIT_BACKEND_URL"] == manifest["network"]["worker_backend"],
            "the loopback worker backend in the shared API network namespace")
    require(env["LIVEKIT_API_SECRET"] != env["GSM_LIVEKIT_WORKER_TOKEN"], "separate worker and SFU secrets")
    if native_stt_model(env) == "VIETNOTE_FP32":
        model = Path(env["GSM_LIVEKIT_VIETNOTE_MODEL_DIR"])
        require(model.is_absolute() and all((model / filename).is_file() for filename in
                ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt")),
                "the four pinned VietNote FP32 artifacts in an absolute model directory")
        return expected
    limits = manifest["profiles"][expected["profile"]]
    turn = _integer(env, "GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS")
    require(turn >= limits["min_chunkformer_turn_seconds"], "GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS within the profile bounds")
    model = Path(env["GSM_LIVEKIT_CHUNKFORMER_MODEL_DIR"])
    require(model.is_absolute() and all((model / filename).is_file() for filename in manifest["artifacts"]["chunkformer_files"]),
            "the four pinned ChunkFormer artifacts in an absolute model directory")
    return expected


def clear_worker_attestation() -> None:
    Path(os.environ["GSM_NATIVE_WORKER_ATTESTATION"]).unlink(missing_ok=True)


def attest_warmed_worker(expected: dict) -> None:
    path = Path(os.environ["GSM_NATIVE_WORKER_ATTESTATION"])
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        scratch = Path(temporary.name)
        try:
            json.dump(expected, temporary)
            temporary.close()
            scratch.chmod(0o644)
            scratch.replace(path)
        finally:
            scratch.unlink(missing_ok=True)


def worker_ready(expected: dict, env: Mapping[str, str] | None = None) -> bool:
    env = os.environ if env is None else env
    try:
        path = Path(env["GSM_NATIVE_WORKER_ATTESTATION"])
        with path.open("rb") as proof:
            if json.loads(proof.read(4096)) != expected:
                return False
        port = release_manifest()["artifacts"]["worker_health_port"]
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
        try:
            conn.request("GET", "/")
            return conn.getresponse().status == 200
        finally:
            conn.close()
    except (OSError, KeyError, ValueError, http.client.HTTPException):
        return False


def verify_web_artifact(provenance: dict, web: Path, sha: str, origin: str) -> int:
    require(bool(SHA.fullmatch(sha)) and provenance.get("release_sha") == sha, "frontend release SHA matching the candidate")
    host = urlsplit(origin)
    require(host.scheme == "https" and bool(host.hostname) and not any((host.path, host.query, host.fragment,
            host.username, host.password)), "an exact frontend HTTPS origin")
    flags = provenance.get("build_flags", {})
    manifest = release_manifest()
    for name, value in manifest["fixed"]["frontend"].items():
        require(flags.get(name, "0" if name.startswith("VITE_QA_") else None) == value, name + " matching the release")
    require(flags.get("VITE_VOICE_WS_ORIGIN") == "wss://" + host.netloc, "frontend WSS matching the web origin")
    require(flags.get("VITE_GSM_RELEASE_SHA") == sha, "the frontend build release SHA")
    require(provenance.get("vite_tile_key_configured") is True, "browser tile key configured in the build")
    for name in ("lock_sha256", "frontend_archive_sha256"):
        require(bool(SHA256.fullmatch(provenance.get(name, ""))), name + " in frontend provenance")
    files = provenance.get("web", {})
    require("index.html" in files and any(name.startswith("assets/CallPage-") and name.endswith(".js") for name in files),
            "HTML and CallPage bundle hashes")
    root = web.resolve()
    on_disk = {asset.relative_to(root).as_posix() for asset in root.rglob("*") if asset.is_file()}
    require(on_disk == files.keys(), "an exact manifest inventory of frontend files")
    for name, digest in files.items():
        artifact = (root / name).resolve()
        require(artifact.is_relative_to(root) and artifact.is_file(), "a manifest asset inside the web artifact")
        with artifact.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, "matching frontend asset SHA-256")
    return len(files)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify the Native release frontend artifact without exposing build secrets.")
    parser.add_argument("provenance", type=Path)
    parser.add_argument("web", type=Path)
    parser.add_argument("sha")
    parser.add_argument("origin")
    args = parser.parse_args()
    print(f"Verified frontend asset hashes: {verify_web_artifact(json.loads(args.provenance.read_bytes()), args.web, args.sha, args.origin)}")


if __name__ == "__main__":
    main()
