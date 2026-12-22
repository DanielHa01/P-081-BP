"""Groq interpretation for the backend-owned booking workflow."""

import json
from pathlib import Path

import requests

from src.agents.pii import PiiMask
from src.agents.voice_turn_semantics import (
    BOOKING_VERIFICATION_UNAVAILABLE,
    INTERPRETATION_UNAVAILABLE,
    ROUTE_VERIFICATION_UNAVAILABLE,
    SCHEMA,
    STRUCTURED_SCHEMA,
)
from src.gsm.auth import GsmError
from src.observability import semantic
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.groq import post_completion as post_groq_completion
from src.services.voice_booking.groq import structured_payload
from src.services.voice_booking.jev import MODEL as JEV_MODEL
from src.services.voice_booking.support import record_nlu_request
from src.services.voice_booking.timing import instant, span

_VERDICTS = ("AUTHORIZE", "DENY", "UNCERTAIN")
_JEV_CONSENT_CRITERIA = {
    "AUTHORIZE": "Clear unconditional consent to book the same offer now.",
    "DENY": "Clear refusal, deferral, approval of a detail only, conditional consent, edit, or reselection.",
    "UNCERTAIN": "Incomplete or ambiguous response with insufficient evidence for unchanged booking consent.",
}
_VERIFICATION_SCHEMA = {
    "type": "object", "properties": {"decision": {"type": "string", "enum": list(_VERDICTS)}},
    "required": ["decision"], "additionalProperties": False,
}


def post_completion(client, payload):
    if isinstance(client, DeepSeekBookingClient):
        return client.complete(payload)
    return post_groq_completion(client, payload)


def _single_verdict(pairs):
    if len(pairs) != 1 or pairs[0][0] != "decision":
        raise ValueError("Expected one verification decision")
    return dict(pairs)


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate interpretation key")
    return result


def _jev_consent_payload(data, prompt):
    return {"model": JEV_MODEL, "state": data, "questions": {"decision": {
        "type": "choice", "criteria": _JEV_CONSENT_CRITERIA,
        "instructions": prompt.replace("Return only the schema object with `decision`.\n", ""),
    }}}


def _jev_consent_verdict(result):
    answers = result["answers"]
    if not isinstance(answers, dict) or answers.keys() != {"decision"}:
        raise ValueError("Expected one Jev consent answer")
    answer = answers["decision"]
    if not isinstance(answer, dict) or answer["type"] != "choice" or answer["choice"] not in _VERDICTS:
        raise ValueError("Invalid Jev consent choice")
    return answer["choice"]


class GsmVoiceUnderstanding:
    """Interpret one final with the shared, ledger-backed Groq voice client."""

    def __init__(self, client, *, jev_consent=None):
        self._client = client
        self._jev_consent = jev_consent
        self._provider = "deepseek" if isinstance(client, DeepSeekBookingClient) else "groq"
        self._prompt = Path(__file__).with_name("gsm_voice_prompt.md").read_text(encoding="utf-8")
        self._structured_prompt = Path(__file__).with_name("gsm_voice_dialogue_control.md").read_text(encoding="utf-8")
        self._verification_prompt = Path(__file__).with_name("gsm_booking_consent_verifier.md").read_text(encoding="utf-8")
        self._route_verification_prompt = Path(__file__).with_name("gsm_route_consent_verifier.md").read_text(encoding="utf-8")

    def __call__(self, transcript: str, context: dict) -> dict:
        result = self._query({"conversation": context, "utterance": transcript})
        result["evidence"] = result.pop("utterance_evidence")
        return result

    def verify_booking_consent(self, transcript: str, context: dict[str, str | None]) -> str:
        """Classify the full final in booking context without the initial interpretation."""
        booking_for = context["booking_for"]
        data = {
            "utterance": transcript,
            "booking_for": booking_for if booking_for in ("SELF", "OTHER") else None,
            "presented_question": context["presented_question"],
            "presented_offer": context["presented_offer"],
        }
        return self._query(data, scope="BOOKING_OFFER")["decision"]

    def verify_route_consent(self, transcript: str, context: dict[str, str | None]) -> str:
        """Check a final against the exact in-scope route readback."""
        return self._query({
            "utterance": transcript,
            "presented_question": context["presented_question"],
            "presented_route": context["presented_route"],
        }, scope="ROUTE")["decision"]

    def _query(self, data, *, scope=None):
        verification = scope is not None
        jev = self._jev_consent if scope == "BOOKING_OFFER" else None
        provider = "jev" if jev is not None else self._provider
        if scope == "ROUTE":
            prompt, name, usage_stage = (
                self._route_verification_prompt, "gsm_route_consent_verification", "route_verification",
            )
            unavailable = ROUTE_VERIFICATION_UNAVAILABLE
        elif scope == "BOOKING_OFFER":
            prompt, name, usage_stage = (
                self._verification_prompt, "gsm_booking_consent_verification", "booking_verification",
            )
            unavailable = BOOKING_VERIFICATION_UNAVAILABLE
        else:
            prompt, name, usage_stage = self._prompt, "gsm_voice_turn", "interpretation"
            unavailable = INTERPRETATION_UNAVAILABLE
        schema, max_tokens = (_VERIFICATION_SCHEMA, 320) if verification else (SCHEMA, 768)
        if not verification and data["conversation"].get("structured_dialogue"):
            prompt, schema = prompt + "\n\n" + self._structured_prompt, STRUCTURED_SCHEMA
        # Interpretation can quote several spans of the utterance in the same JSON.
        if not verification and self._provider == "deepseek":
            max_tokens = None
        try:
            if jev is None:
                with span(f"{provider}.ledger"):
                    record_nlu_request(self._client.ledger)
            # Personal identifiers never leave the backend; the response gets the originals back.
            mask = PiiMask()
            data = mask.apply(data)
            if mask.counts:
                instant(f"{provider}.pii_masked", **{kind.lower(): count for kind, count in mask.counts.items()})
            if jev is not None:
                with span("jev.request"):
                    response = jev.post(_jev_consent_payload(data, prompt))
                with span("jev.parse"):
                    verdict = _jev_consent_verdict(response.json(object_pairs_hook=_unique_object))
                    semantic.parse_result("consent_verifier", ok=True, parsed={"decision": verdict})
                    return {"decision": verdict}
            payload = structured_payload(
                self._client.model, prompt=prompt, data=data, name=name, schema=schema, max_tokens=max_tokens,
            )
            with span(f"{self._provider}.request"):
                response = post_completion(self._client, payload)
            with span(f"{self._provider}.parse"):
                if response.status_code != 200:
                    raise ValueError("Unsuccessful interpretation response")
                body = response.json()
                usage = body.get("usage", {})
                if isinstance(usage, dict):
                    metrics = {key: value for key in ("prompt_tokens", "completion_tokens")
                               if type(value := usage.get(key)) is int and 0 <= value <= 100_000}
                    if metrics:
                        instant(f"{self._provider}.usage.{usage_stage}", **metrics)
                choices = body["choices"]
                if verification and len(choices) != 1:
                    raise ValueError("Expected one verification choice")
                choice = choices[0]
                result = json.loads(choice["message"]["content"], object_pairs_hook=_single_verdict if verification else _unique_object)
                if (choice["finish_reason"] != "stop" or not isinstance(result, dict)
                        or result.keys() != schema["properties"].keys()
                        or (verification and result["decision"] not in _VERDICTS)):
                    raise ValueError("Invalid interpretation response")
                if not verification:
                    evidence = result["utterance_evidence"]
                    if not isinstance(evidence, str) or not evidence.strip():
                        raise ValueError("Expected utterance evidence")
                    semantic.parse_result("interpret", ok=True, parsed=result)  # masked, as the model saw it
                    return mask.restore(result)
                semantic.parse_result("consent_verifier", ok=True, parsed=result)
                return result
        except (AttributeError, ValueError, KeyError, IndexError, TypeError, OSError, RuntimeError,
                requests.RequestException) as caught:
            semantic.parse_result("consent_verifier" if verification else "interpret", ok=False, error=caught)
            raise GsmError(503, unavailable, "Voice interpretation is unavailable.",
                           "RETRY_SAME_REQUEST", True) from None
