"""Pinned System One HTTP transport for synchronous voice NLU requests."""

from threading import Lock, local

import requests

from src.observability import semantic
from src.observability.runtime import provider_request
from src.services.voice_booking import timing
from src.services.voice_booking.support import record_nlu_request, setting

MODEL = "jev-1.14.0"


def _attempt(payload):
    """Start observing one request; any failure yields an inactive observer and never reaches the caller."""
    try:
        questions = payload.get("questions", {})
        operation = "consent_verifier" if "decision" in questions else "map_judge"
        attempt = semantic.LlmAttempt("jev", payload.get("model"), operation)
        attempt.request(state=payload.get("state"), questions=questions)
        return attempt
    except Exception:
        return semantic.LlmAttempt.inactive()


class JevClient:
    """Share the request budget and reuse one requests session per worker thread."""

    model = MODEL

    def __init__(self, *, ledger):
        self.key = setting("TYPESAFE_API_KEY")
        if not self.key:
            raise ValueError("Thiếu TYPESAFE_API_KEY phía server")
        self.ledger = ledger
        self._thread = local()
        self._lock = Lock()
        self._sessions = []
        self._closed = False

    def _session(self):
        with self._lock:
            if self._closed:
                raise RuntimeError("Jev client is closed")
            if not hasattr(self._thread, "session"):
                self._thread.session = requests.Session()
                self._sessions.append(self._thread.session)
            return self._thread.session

    def post(self, payload: dict) -> requests.Response:
        """Report the attempt's request, raw answers, usage and latency to QA telemetry, then delegate."""
        attempt = _attempt(payload)
        try:
            response = self._post(payload)
        except BaseException as error:
            if attempt.active:
                try:
                    status = getattr(getattr(error, "response", None), "status_code", None)
                    attempt.response(None, status_code=status, error_kind="http" if status else None)
                    attempt.finish(error)
                except Exception:
                    pass
            raise
        if attempt.active:                  # nothing below runs, or can fail, unless QA telemetry is authorized
            try:
                try:
                    body = response.json()
                    usage = body.get("usage") if isinstance(body, dict) else None
                except Exception:
                    usage = None
                attempt.response(response.text, status_code=response.status_code, usage=usage)
                attempt.finish()
            except Exception:
                pass
        return response

    def _post(self, payload: dict) -> requests.Response:
        """Reserve one attempt and return only a successful HTTP response for parsing."""
        session = self._session()
        with timing.span("jev.ledger"):
            record_nlu_request(self.ledger)
        operation = "consent_verifier" if "decision" in payload.get("questions", {}) else "map_judge"
        with provider_request("jev", operation, model=payload.get("model")) as observation:
            with timing.span("jev.rpc"):
                try:
                    with observation.rpc():
                        response = session.post(
                            "https://api.typesafe.ai/v1/systemone",
                            headers={"Authorization": f"Bearer {self.key}"}, json=payload,
                            timeout=(5, 15), allow_redirects=False,
                        )
                except requests.Timeout:
                    observation.error("timeout")
                    timing.instant("jev.timeout")
                    raise
                except requests.RequestException:
                    observation.error("transport")
                    timing.instant("jev.transport_error")
                    raise
                timing.instant("jev.http_status", status_code=response.status_code)
            observation.status(response.status_code)
            if response.status_code != 200:
                observation.error("http")
                raise requests.HTTPError("Jev did not complete the request", response=response)
            if observation.recording:
                try:
                    body = response.json()
                except (ValueError, RecursionError):
                    observation.error("invalid_response")
                else:
                    if isinstance(body, dict):
                        observation.usage(body.get("usage"))
                    else:
                        observation.error("invalid_response")
            return response

    def close(self):
        """Close each worker's session at backend shutdown."""
        with self._lock:
            self._closed = True
            for session in self._sessions:
                session.close()
            self._sessions.clear()
