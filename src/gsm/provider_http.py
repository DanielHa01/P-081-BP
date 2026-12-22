"""Shared, private HTTP path for map providers.

Never log or return upstream URLs, query strings or credentials: VietMap puts the
API key in the query string, so httpx/httpcore wire logs are suppressed for these
requests and errors carry only a stable code.
"""

import atexit
import logging
from contextlib import nullcontext
from contextvars import ContextVar
from http.cookiejar import CookieJar, DefaultCookiePolicy
from threading import BoundedSemaphore, Lock

import httpx

from src.config import get_settings
from src.gsm.auth import GsmError

_private_request = ContextVar("map_private_request", default=False)
_requests = BoundedSemaphore(4)
_client_lock = Lock()
_client = None


class _NoProviderCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False


def _http_client():
    global _client
    with _client_lock:
        if _client is None:
            _client = httpx.Client(
                limits=httpx.Limits(max_connections=4, max_keepalive_connections=4, keepalive_expiry=30),
                cookies=CookieJar(policy=_NoProviderCookies()),
            )
            # Each worker owns its pool; closing one ASGI app must not close a sibling's requests.
            atexit.register(_client.close)
        return _client


class _PrivateLogFilter(logging.Filter):
    def filter(self, record):
        return not _private_request.get()


def provider_error(code: str = "PROVIDER_UNAVAILABLE", *, retryable: bool = True) -> GsmError:
    """Build an upstream error containing no provider payload or private URL."""
    return GsmError(
        503, code, "Map provider is unavailable.", "RETRY_SAME_REQUEST" if retryable else "CONTACT_SUPPORT", retryable
    )


def send(method, url, *, headers, body, params) -> httpx.Response:
    """The single wire call to a map provider. Tests and the disposable integration
    harness replace this function (never product code)."""
    return _http_client().request(method, url, headers=headers, json=body, params=params,
                                  timeout=get_settings().gsm_provider_timeout_s)


def private_request(method, url, *, headers=None, body=None, params=None, measure=nullcontext) -> httpx.Response:
    """Send one bounded provider request with wire logging suppressed for this context only."""
    if not _requests.acquire(timeout=get_settings().gsm_provider_timeout_s):
        raise provider_error("PROVIDER_BUSY")
    try:
        for name in ["httpx", *list(logging.root.manager.loggerDict)]:
            if name == "httpx" or name.startswith("httpcore"):
                logger = logging.getLogger(name)
                if not any(isinstance(f, _PrivateLogFilter) for f in logger.filters):
                    logger.addFilter(_PrivateLogFilter())
        token = _private_request.set(True)
        try:
            with measure():
                return send(method, url, headers=headers or {}, body=body, params=params)
        finally:
            _private_request.reset(token)
    finally:
        _requests.release()
