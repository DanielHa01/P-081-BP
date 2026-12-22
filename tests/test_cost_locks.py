"""Chapter 11 checklist item 7: spending and abuse limits are enforced server-side, not in the browser."""

import pytest

from src.gsm import auth
from src.gsm.auth import GsmError
from src.services.voice_booking.contracts import ServiceError
from src.services.voice_booking.google import GoogleVoiceUsage
from src.services.voice_booking.tools import TrialBudget


@pytest.fixture(autouse=True)
def fresh_login_limiter(monkeypatch):
    monkeypatch.setattr(auth, "_attempts", {})


def test_eleventh_login_attempt_in_a_minute_is_rejected_with_429():
    for _ in range(10):
        auth._rate_limit("203.0.113.7")
    with pytest.raises(GsmError) as error:
        auth._rate_limit("203.0.113.7")
    assert error.value.data["code"] == "RATE_LIMITED" and error.value.status == 429
    auth._rate_limit("198.51.100.9")  # another client keeps its own budget


def test_login_limiter_cannot_be_exhausted_by_rotating_client_ids(monkeypatch):
    monkeypatch.setattr(auth, "_attempts", {f"client-{index}": (auth.monotonic(), 1) for index in range(4096)})
    with pytest.raises(GsmError):
        auth._rate_limit("new-client")


def test_tts_characters_over_the_local_cap_are_refused_before_calling_google(tmp_path):
    usage = GoogleVoiceUsage(tmp_path / "usage.jsonl", stt_seconds=60, tts_characters=100)
    usage.reserve("tts", 90, "vi-VN-Standard")
    with pytest.raises(ServiceError) as error:
        usage.reserve("tts", 20, "vi-VN-Standard")
    assert error.value.code == "quota"


def test_stt_seconds_over_the_local_cap_are_refused(tmp_path):
    usage = GoogleVoiceUsage(tmp_path / "usage.jsonl", stt_seconds=60, tts_characters=100)
    usage.reserve("stt", 59.2, "chirp")
    with pytest.raises(ServiceError):
        usage.reserve("stt", 1, "chirp")


def test_tampered_usage_ledger_fails_closed_instead_of_resetting(tmp_path):
    ledger = tmp_path / "usage.jsonl"
    ledger.write_text('{"service": "tts", "status": "reserved", "reserved_units": -500}\n', encoding="utf-8")
    with pytest.raises(ServiceError) as error:
        GoogleVoiceUsage(ledger).reserve("tts", 1, "vi-VN-Standard")
    assert error.value.code == "invalid_ledger"


def test_maps_trial_budget_stops_at_its_limit(tmp_path):
    budget = TrialBudget(tmp_path / "maps.jsonl", {"maps": 2})
    budget.reserve("maps")
    budget.reserve("maps")
    with pytest.raises(ServiceError) as error:
        budget.reserve("maps")
    assert error.value.code == "local_quota"
