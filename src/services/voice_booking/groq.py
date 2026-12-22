"""Shared Groq transport for structured voice-booking requests."""

import json
from pathlib import Path

from src.services.voice_booking.support import ROOT, setting


class GroqBookingClient:
    """Own the request session and usage ledger for one voice runtime."""

    def __init__(self, *, session=None, ledger=None, free_tier_confirmed=False):
        if not free_tier_confirmed:
            raise ValueError("Cần xác nhận tài khoản Groq Free plan trước inference")
        self.key = setting("GROQ_API_KEY")
        if not self.key:
            raise ValueError("Thiếu GROQ_API_KEY phía server")
        import requests

        self.session = session or requests.Session()
        self.ledger = Path(ledger) if ledger is not None else ROOT / ".venv/nlu-trial-usage.jsonl"
        self.model = "openai/gpt-oss-20b"

    def close(self):
        self.session.close()


def structured_payload(model: str, *, prompt: str, data: dict, name: str, schema: dict, max_tokens: int | None) -> dict:
    """Build one strict JSON-schema completion request."""
    payload = {
        "model": model, "temperature": 0, "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": name, "schema": schema, "strict": True},
        },
    }
    if max_tokens is not None:
        payload["max_completion_tokens"] = max_tokens
    return payload


def post_completion(client, payload: dict):
    """Send once on the caller's session and return the response for adapter-specific handling."""
    return client.session.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {client.key}"}, json=payload,
        timeout=(2, 3), allow_redirects=False,
    )
