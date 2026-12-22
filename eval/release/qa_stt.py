"""QA driver for direct Google STT through a pinned GSM-08 product checkout."""

import asyncio
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import wave
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory


def run_stt_attempt(request, recognize):
    case = request["case"]
    if (request["mode"] != "audio" or request["browser"] or request["fixture"]
            or "reference_text" not in case or case.get("primary_group") == "noise_only"):
        raise ValueError("Unsupported case for direct STT")
    path = Path(request["audio"][case["audio_ref"]])
    with wave.open(str(path), "rb") as wav:
        seconds = math.ceil(wav.getnframes() / wav.getframerate())
    reserved = request["reservation"]
    usage = {"attempts": 1, "stt_requests": 0, "stt_seconds": 0}
    if reserved["stt_seconds"] < seconds or reserved["stt_requests"] < 1:
        return {"execution_status": "error", "failure_kind": "budget", "usage": usage,
                "reason": "Reserved audio seconds or STT requests are insufficient"}
    usage.update(stt_requests=1, stt_seconds=seconds)
    result = recognize(path, seconds)
    if result.get("failure_kind"):
        return {"execution_status": "error", "usage": usage, **result}
    observation = {"turns": [{"turn_id": "speech", "transcript": result["transcript"],
                              "rpc_latency_ms": result["latency_ms"]}], "provider_observed": True}
    return {"usage": usage, "observation": observation, "spans": [
        {"span_id": "direct-stt", "turn_id": "speech", "stage": "stt", "status": "observed",
         "at_ms": result["latency_ms"], "data": result}
    ]}


def _checkout_identity(checkout):
    def git(*args):
        return subprocess.run(["git", "-c", f"safe.directory={checkout.as_posix()}", *args], cwd=checkout,
                              capture_output=True, check=True).stdout

    if git("status", "--porcelain", "--", "src", "requirements.txt"):
        raise ValueError("Product source must be clean for direct STT")
    sha = git("rev-parse", "HEAD").decode().strip()
    product_tree = git("ls-tree", "HEAD", "src", "requirements.txt")
    if not product_tree:
        raise ValueError("Missing product source in the pinned checkout")
    return {"backend": {"git_sha": sha, "digest": hashlib.sha256(product_tree).hexdigest()}}


def main():
    request = json.load(sys.stdin)
    checkout = Path(os.environ["GSM_RELEASE_PRODUCT_CHECKOUT"]).resolve(strict=True)
    runtime = _checkout_identity(checkout)
    sys.path.insert(0, str(checkout))

    from src.services.voice_booking.contracts import ServiceError
    from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage
    from src.services.voice_booking.stt import GoogleCloudSttAdapter, normalize_audio
    from src.services.voice_booking.support import setting

    config = GoogleVoiceSettings.from_env(setting)
    qa_project = os.environ["GSM_RELEASE_GOOGLE_QA_PROJECT"]
    if not qa_project or config.project != qa_project or config.quota_project not in ("", qa_project):
        raise ValueError("Google STT project must match the approved QA-only project")
    conditions = {"workload": "direct-stt", "locale": "vi-VN", "python": platform.python_version(),
                  "speech_sdk": version("google-cloud-speech"), "audio_decoder": version("faster-whisper")}
    profile = {"stt_provider": "google", "stt_model": config.stt_model, "stt_region": config.stt_location}
    environment = os.environ["GSM_RELEASE_QA_ENVIRONMENT"]
    if request["environment"] != environment:
        raise ValueError("The requested QA environment does not match this driver")
    rate = os.getenv("GSM_RELEASE_STT_USD_PER_SECOND")
    if rate is not None:
        price = float(rate)
        revision = os.environ.get("GSM_RELEASE_STT_PRICE_REVISION")
        if not math.isfinite(price) or price < 0 or not revision:
            raise ValueError("Direct STT pricing requires a finite nonnegative rate and revision")
        conditions.update(stt_usd_per_second=price, price_revision=revision)

    def recognize(path, cap):
        with TemporaryDirectory(prefix="gsm08-direct-stt-") as directory:
            audio, _ = normalize_audio(path.read_bytes())
            usage = GoogleVoiceUsage(Path(directory) / "usage.jsonl", stt_seconds=min(cap, config.stt_limit_seconds))
            adapter = GoogleCloudSttAdapter(config, usage)
            try:
                result = asyncio.run(adapter.transcribe(audio))
            except ServiceError as error:
                kind = "budget" if error.code == "local_quota" else "provider"
                return {"failure_kind": kind, "reason": f"Direct STT error: {error.code}"}
            finally:
                adapter.close()
            return {"transcript": result.transcript, "latency_ms": result.latency_ms, "model": result.model}

    if request["action"] == "preflight":
        response = {"environment": environment, "qa_conditions": conditions, "qa_isolated": True,
                    "quota_enforced": True, "budget_dimensions": ["stt_seconds", "stt_requests"],
                    "modes": {"audio": {"measurements": ["speech", "rpc_latency_ms"]}}}
    elif request["action"] == "attempt":
        expected_release = request["release"]
        if (conditions != request["qa_conditions"] or expected_release["provider_profile"] != profile
                or expected_release["builds"]["backend"] != runtime["backend"]):
            raise ValueError("Product or STT conditions changed since preflight")
        response = run_stt_attempt(request, recognize)
        if response.get("observation"):
            turn = response["observation"]["turns"][0]
            turn["usage"] = response["usage"].copy()
            if rate is not None:
                turn["estimated_cost_usd"] = response["usage"]["stt_seconds"] * price
                turn["price_revision"] = revision
    else:
        raise ValueError("Unknown driver request")
    json.dump({**response, "runtime": runtime, "provider_profile": profile}, sys.stdout)


if __name__ == "__main__":
    main()
