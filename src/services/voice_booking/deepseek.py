"""DeepSeek structured Responses transport for the MVP voice runtime."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from threading import Lock, local

import requests
from urllib3 import exceptions as urllib3_errors

from src.observability import semantic
from src.observability.runtime import provider_request
from src.services.voice_booking import timing
from src.services.voice_booking.support import ROOT, setting

_OPERATIONS = {
    "gsm_voice_turn": "interpret",
    "map_candidate_judgment": "map_judge",
    "gsm_booking_consent_verification": "consent_verifier",
    "gsm_route_consent_verification": "consent_verifier",
}
_REQUEST_ERRORS = (
    requests.ConnectTimeout, requests.ReadTimeout, requests.Timeout, requests.ConnectionError,
    requests.exceptions.SSLError, requests.exceptions.ProxyError, requests.exceptions.ChunkedEncodingError,
)
_TRANSPORT_CAUSES = {
    urllib3_errors.NewConnectionError: "connect",
    urllib3_errors.ConnectTimeoutError: "connect",
    urllib3_errors.ReadTimeoutError: "read",
    urllib3_errors.EmptyPoolError: "pool",
    urllib3_errors.ProtocolError: "unknown",
    urllib3_errors.SSLError: "unknown",
}
if (_dns_error := getattr(urllib3_errors, "NameResolutionError", None)) is not None:
    _TRANSPORT_CAUSES[_dns_error] = "dns"


def _report_transport_failure(observation, error, headers_received):
    if not observation.recording:
        return
    exception = type(error)
    phase = {requests.ConnectTimeout: "connect", requests.ReadTimeout: "read"}.get(exception, "unknown")
    cause = None
    nested = error
    for _ in range(4):
        inner = getattr(nested, "reason", None) if isinstance(nested, urllib3_errors.MaxRetryError) else None
        first_arg = nested.args[0] if nested.args and isinstance(nested.args[0], BaseException) else None
        nested = nested.__cause__ or inner or first_arg or nested.__context__
        if nested is None:
            break
        if type(nested) in _TRANSPORT_CAUSES:
            cause = type(nested).__name__
            phase = _TRANSPORT_CAUSES[type(nested)]
            break
    if headers_received and (phase == "read" or cause == "ProtocolError"):
        phase = "read_body"
    observation.transport_failure(exception.__name__ if exception in _REQUEST_ERRORS else "other", cause, phase)


@dataclass(frozen=True)
class Completion:
    status_code: int
    body: dict

    def json(self) -> dict:
        return self.body


class DeepSeekBookingClient:
    model = "deepseek-flash"

    def __init__(self, *, session=None, ledger=None):
        self.key = setting("DEEPSEEK_API_KEY")
        if not self.key:
            raise ValueError("Thiếu DEEPSEEK_API_KEY phía server")
        self.session = session or requests.Session()
        self.ledger = Path(ledger) if ledger is not None else ROOT / ".venv/deepseek-nlu-usage.jsonl"
        self._address_sessions = []
        self._address_session_lock = Lock()
        self._address_thread = local()
        self._request_session = ContextVar("deepseek_request_session", default=self.session)

    @contextmanager
    def parallel_address_requests(self):
        """Give the dedicated address worker its own reusable mutable requests session."""
        if not hasattr(self._address_thread, "session"):
            with self._address_session_lock:
                self._address_thread.session = requests.Session()
                self._address_sessions.append(self._address_thread.session)
        token = self._request_session.set(self._address_thread.session)
        try:
            yield
        finally:
            self._request_session.reset(token)

    def close(self):
        self.session.close()
        with self._address_session_lock:
            for session in self._address_sessions:
                session.close()
            self._address_sessions.clear()

    def complete(self, payload: dict) -> Completion:
        """Report the attempt's messages, raw output, usage and latency to QA telemetry, then delegate."""
        attempt = self._attempt(payload)
        try:
            completion = self._complete(payload)
        except BaseException as error:
            if attempt.active:
                try:
                    attempt.finish(error)
                except Exception:
                    pass
            raise
        if attempt.active:                  # nothing below runs, or can fail, unless QA telemetry is authorized
            try:
                body = completion.body if isinstance(completion.body, dict) else {}
                choices = body.get("choices") if isinstance(body.get("choices"), list) and body.get("choices") else [{}]
                choice = choices[0] if isinstance(choices[0], dict) else {}
                message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
                attempt.response(message.get("content"), status_code=completion.status_code, usage=body.get("usage"),
                                 finish_reason=choice.get("finish_reason"),
                                 error_kind=None if completion.status_code == 200 else "http")
                attempt.finish()
            except Exception:
                pass
        return completion

    def _attempt(self, payload):
        try:
            attempt = semantic.LlmAttempt(
                "deepseek", self.model, _OPERATIONS.get(payload["response_format"]["json_schema"]["name"]))
            attempt.request(payload.get("messages"))
            return attempt
        except Exception:
            return semantic.LlmAttempt.inactive()

    def _complete(self, payload: dict) -> Completion:
        spec = payload["response_format"]["json_schema"]
        body = {"model": self.model, "input": payload["messages"],
                "text": {"format": {"type": "json_schema", "name": spec["name"], "schema": spec["schema"]}},
                "reasoning": {"effort": "none"}, "stream": False, "tool_choice": "none"}
        if "max_completion_tokens" in payload:
            body["max_output_tokens"] = payload["max_completion_tokens"]
        with provider_request("deepseek", _OPERATIONS.get(spec["name"]), model=self.model) as observation:
            with timing.span("deepseek.rpc"):
                session = self._request_session.get()
                headers_received = False
                options = {}
                if observation.recording and isinstance(session, requests.Session):
                    def observe_headers(response, **_):
                        nonlocal headers_received
                        headers_received = True
                        try:
                            observation.transport_headers(
                                response.status_code, round(response.elapsed.total_seconds() * 1000, 2),
                            )
                        except Exception:
                            pass  # Response hooks must not change the request outcome.

                    options["hooks"] = {"response": [observe_headers, *session.hooks.get("response", ())]}
                try:
                    with observation.rpc():
                        response = session.post(
                            "https://api.deepseek.com/responses",
                            headers={"Authorization": f"Bearer {self.key}"},
                            json=body,
                            timeout=(5, 15), allow_redirects=False, **options,
                        )
                except requests.RequestException as error:
                    if isinstance(error, requests.Timeout):
                        observation.error("timeout")
                        timing.instant("deepseek.timeout")
                    else:
                        observation.error("transport")
                        timing.instant("deepseek.transport_error")
                    try:
                        _report_transport_failure(observation, error, headers_received)
                    except Exception:
                        pass  # Preserve the original transport exception.
                    raise
                timing.instant("deepseek.http_status", status_code=response.status_code)
            observation.status(response.status_code)
            if response.status_code != 200:
                observation.error("http")
                return Completion(response.status_code, {})
            with timing.span("deepseek.response_envelope"):
                try:
                    return self._decode(response, spec["name"], observation)
                except (ValueError, KeyError, TypeError):
                    observation.error("invalid_response")
                    raise

    @staticmethod
    def _decode(response, schema_name, observation):
        data = response.json()
        semantic.note_envelope(data)
        if isinstance(data, dict):
            observation.usage(data.get("usage"))
        if isinstance(data, dict) and data.get("status") == "incomplete":
            details = data.get("incomplete_details")
            if isinstance(details, dict) and details.get("reason") == "max_output_tokens":
                timing.instant(f"deepseek.output_token_limit.{schema_name}")
        if not isinstance(data, dict) or data.get("status") != "completed":
            raise ValueError("DeepSeek did not complete the structured response")
        messages = [item for item in data["output"] if item["type"] == "message"]
        if len(messages) != 1 or messages[0].get("role") != "assistant":
            raise ValueError("Expected one DeepSeek assistant message")
        content = messages[0]["content"]
        if len(content) != 1 or content[0].get("type") != "output_text":
            raise ValueError("Expected one DeepSeek structured output")
        text = content[0].get("text")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Empty DeepSeek output")
        usage = data.get("usage") or {}
        return Completion(200, {
            "choices": [{"finish_reason": "stop", "message": {"content": text}}],
            "usage": {"prompt_tokens": usage.get("input_tokens"), "completion_tokens": usage.get("output_tokens")},
        })
