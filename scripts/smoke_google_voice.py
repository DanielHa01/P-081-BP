"""Kiểm tra ADC offline/preflight hoặc một lượt TTS→STT thật khi có --live."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.services.voice_booking.contracts import ServiceError  # noqa: E402
from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage, create_google_client, google_error  # noqa: E402
from src.services.voice_booking.stt import GoogleCloudSttAdapter, normalize_audio  # noqa: E402
from src.services.voice_booking.support import setting  # noqa: E402
from src.services.voice_booking.tts import GoogleCloudTtsAdapter  # noqa: E402


async def smoke(settings):
    usage = GoogleVoiceUsage(stt_seconds=settings.stt_limit_seconds, tts_characters=settings.tts_limit_characters)
    tts, stt = GoogleCloudTtsAdapter(settings, usage), GoogleCloudSttAdapter(settings, usage)
    try:
        # Một audio tổng hợp, không dùng bản ghi người thật hoặc gọi LLM.
        text = 'Tôi muốn đi từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ.'
        reply = await tts.synthesize(text)
        folder = ROOT/'.venv/voice-booking/google-smoke'
        folder.mkdir(parents=True, exist_ok=True)
        (folder/'reply.wav').write_bytes(reply.data)
        value, _ = normalize_audio(reply.data)
        result = await stt.transcribe(value)
        return dict(status='success' if result.transcript else 'empty_transcript', source='synthetic_tts',
                    model=result.model, voice=settings.tts_voice, transcript=result.transcript,
                    duration_s=result.audio_duration_s, stt_latency_ms=result.latency_ms,
                    output='.venv/voice-booking/google-smoke/reply.wav', automatic_retries=0)
    finally:
        stt.close()
        tts.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Một request TTS và một STT qua ADC; tính vào cap Google, không retry')
    args = parser.parse_args()
    try:
        settings = GoogleVoiceSettings.from_env(setting)
        if args.live:
            result = asyncio.run(smoke(settings))
        else:
            # Không synthesize/recognize; xác minh ADC và project, không in token/path.
            client, project = create_google_client('stt', settings)
            client.transport.close()
            result = dict(status='adc_ready', project_available=bool(project), model=settings.stt_model,
                          location=settings.stt_location, voice=settings.tts_voice, inference_requests=0)
    except Exception as exc:
        code = exc.code if isinstance(exc, ServiceError) else google_error(exc)[0]
        result = dict(status='blocked', code=code, automatic_retries=0)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['status'] in ('success', 'adc_ready') else 1


if __name__ == '__main__':
    raise SystemExit(main())
