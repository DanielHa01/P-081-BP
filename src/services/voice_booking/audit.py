"""Per-turn audit log for voice booking decisions, without storing what anyone said.

Each line records which model and prompt version handled a turn, what the graph decided and who
approved a booking. Transcripts and agent replies are stored only as SHA-256 hashes, so the log
stays consistent with the privacy page: an auditor holding a recording can prove a turn matches,
but the log alone does not reveal speech, addresses or phone numbers.
"""

from __future__ import annotations

import hashlib
import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from src.services.voice_booking.timing import instant

SCHEMA = "gsm08-voice-audit-v1"
PROMPTS = tuple(Path(__file__).resolve().parents[2] / "agents" / name for name in (
    "gsm_voice_prompt.md", "gsm_booking_consent_verifier.md",
    "gsm_route_consent_verifier.md", "voice_address_judge_prompt.md"))
logger = logging.getLogger(__name__)

# The graph fills one note per turn; wrappers around the LLM callables add to it.
TURN_NOTE: ContextVar[dict | None] = ContextVar("voice_audit_turn_note", default=None)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prompt_version(paths=PROMPTS) -> str:
    """One hash over every prompt that can shape a decision; changes whenever any prompt changes."""
    digest = hashlib.sha256()
    for path in paths:
        digest.update(Path(path).name.encode())
        digest.update(Path(path).read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:16]


def note(**values) -> None:
    current = TURN_NOTE.get()
    if current is not None:
        current.update(values)


def counted(fn, key):
    """Wrap an LLM-backed callable so the turn note counts how often it ran and keeps its verdict."""
    if fn is None:
        return None
    counter_lock = Lock()

    def wrapper(*args, **kwargs):
        current = TURN_NOTE.get()
        if current is not None:
            with counter_lock:
                current[key] = current.get(key, 0) + 1
        result = fn(*args, **kwargs)
        if key == "verifier_calls" and current is not None:
            current["verifier"] = result
        return result

    return wrapper


def reply_kind(reply) -> str:
    if reply is None:
        return "SILENT"
    if reply.handoff:
        return "HANDOFF"
    if reply.presentation is not None:
        return f"ASK_{reply.presentation.binding.get('purpose', 'CONFIRM')}"
    return "ANSWER"


class VoiceAuditLog:
    """Append-only JSONL. A failed write is logged and traced, never swallowed silently or fatal to the call."""

    def __init__(self, path, *, provider: str, model: str, prompts=PROMPTS):
        self.path = Path(path)
        self.model = {"provider": provider, "model": model, "prompt_version": prompt_version(prompts)}
        self._lock = Lock()

    def record(self, turn, turn_note: dict, reply) -> dict:
        decision = turn_note.get("decision") or {}
        booking_code = turn_note.get("booking_code")
        entry = {
            "schema": SCHEMA,
            "at_utc": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "call_ref": sha256(str(turn.call_id))[:16],
            "turn_id": str(turn.turn_id),
            "audio_epoch": turn.audio_epoch,
            "input_sha256": sha256(turn.transcript),
            "input_chars": len(turn.transcript),
            **self.model,
            "llm_calls": {key: turn_note.get(key, 0) for key in ("nlu_calls", "verifier_calls", "address_judge_calls")},
            "decision": {key: decision.get(key) for key in ("intent", "action", "booking_for")},
            "consent_act": turn_note.get("consent_act"),
            "verifier": turn_note.get("verifier"),
            "outcome": turn_note.get("outcome") or ("UNHANDLED_ERROR" if reply is None else "OK"),
            "error_code": turn_note.get("error_code"),
            "reply_kind": reply_kind(reply),
            "reply_sha256": sha256(reply.text) if reply is not None else None,
            "booking_code": booking_code,
            # A booking needs the customer's spoken consent after hearing the exact offer, then an
            # independent verifier verdict. A handoff is approved by whichever operator claims it.
            "approved_by": ("CUSTOMER_CONSENT+VERIFIER" if booking_code and turn_note.get("verifier") == "AUTHORIZE"
                            else "CUSTOMER_CONSENT" if booking_code
                            else "OPERATOR_QUEUE" if reply is not None and reply.handoff else None),
        }
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        try:
            with self._lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write(line)
        except OSError as error:
            instant("audit.write_failed")
            logger.error("FAILED voice audit write: %s", type(error).__name__)
        return entry
