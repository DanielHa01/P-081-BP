"""Compare a WAV with Google STT without Chromium capture or endpoint trimming."""

import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.services.voice_booking.contracts import ServiceError  # noqa: E402
from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage  # noqa: E402
from src.services.voice_booking.stt import GoogleCloudSttAdapter, normalize_audio  # noqa: E402
from src.services.voice_booking.support import ROOT, setting  # noqa: E402


async def recognize(source: Path) -> dict:
    """Use the configured STT region/model and usage ledger for one WAV."""
    config = GoogleVoiceSettings.from_env(setting)
    usage_root = Path(setting("GSM_VOICE_USAGE_DIR") or ROOT / ".venv")
    usage = GoogleVoiceUsage(
        usage_root / "voice-booking/google-usage.jsonl",
        stt_seconds=config.stt_limit_seconds,
        tts_characters=config.tts_limit_characters,
        disable_stt_local_cap=config.disable_stt_local_cap,
        disable_tts_local_cap=config.disable_tts_local_cap,
    )
    audio, diagnostic = normalize_audio(source.read_bytes())
    adapter = GoogleCloudSttAdapter(config, usage)
    try:
        result = await adapter.transcribe(audio)
        return {
            "status": "ok", "mode": "direct_stt", "model": result.model, "location": config.stt_location,
            "duration_s": diagnostic["stt_audio_duration_s"], "latency_ms": result.latency_ms,
            "transcript": result.transcript,
        }
    finally:
        adapter.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    try:
        if not 44 <= args.audio.stat().st_size <= 8_000_000:
            parser.error("Audio size outside the replay bounds")
        result = asyncio.run(recognize(args.audio))
    except (OSError, ServiceError, ValueError) as error:
        code = error.code if isinstance(error, ServiceError) else type(error).__name__
        result = {"status": "failed", "mode": "direct_stt", "code": code}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"Direct STT: {result['status']}")
    return int(result["status"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
