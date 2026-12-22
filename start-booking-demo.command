#!/bin/bash
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
    echo "Khong tim thay Python trong .venv." >&2
    exit 1
fi

# Google STT V2 + Google TTS (ADC); seed places and LLM-only booking.
exec .venv/bin/python scripts/voice_booking_demo.py --port 8768 --address-provider seed --tts-provider google --tts-live-confirmed --nlu-free-tier-confirmed
