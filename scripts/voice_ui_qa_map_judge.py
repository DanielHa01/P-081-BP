"""Read-only QA demo for judging raw VietMap suggestions."""

from src.agents import gsm_voice_understanding
from src.agents.voice_address_judge import _candidate_verdict as _candidate_verdict
from src.agents.voice_address_judge import _judge, analyze_addresses
from src.agents.voice_address_judge import judge_addresses as judge_addresses
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.support import ROOT, setting

_FRESH_CONTEXT = {
    "intent": "BOOK", "booking_for": "SELF", "waiting_for": None, "question": None, "clarification": None,
    "current_offer": None, "candidate_choices": [], "options": [],
}



def run_map_judge(transcript):
    """Use the configured voice interpreter and the same provider for a separate judge call."""
    usage = ROOT / (setting("GSM_VOICE_USAGE_DIR") or ".venv")
    client = DeepSeekBookingClient(ledger=usage / "deepseek-nlu-usage.jsonl")
    try:
        interpreter = gsm_voice_understanding.GsmVoiceUnderstanding(client)
        return analyze_addresses(transcript, interpreter(transcript, _FRESH_CONTEXT), lambda data: _judge(client, data))
    finally:
        client.close()
