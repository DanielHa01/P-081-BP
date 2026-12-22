"""Loopback-only voice trace for the local development profiles."""

from collections import deque
from http.client import HTTPConnection, HTTPException as HTTPClientError
import hmac
import json
import os
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from scripts.voice_trace import parse
from src.config import get_settings
from src.services.voice_booking.timing import set_inspector

URL = "/local-voice-inspector"
COOKIE = "gsm_voice_inspector_session"
DETAIL_FIELDS = {
    "voice.stt_detail": {"transcript"},
    "voice.rtc_reply_detail": {"text"},
    "voice.text_detail": {"transcript"},
    "graph.state_detail": {"intent", "booking_for", "waiting_for", "clarification", "preferred_vehicle",
                           "route_confirmed", "offered_count"},
    "graph.decision_detail": {"accepted", "intent", "action", "pickup", "dropoff", "vehicle", "booking_for",
                              "candidate_number"},
    "graph.slot_detail": {"outcome", "reason", "pickup", "dropoff", "proposal_confirmed_for_lookup"},
    "graph.selection_detail": {"by", "slot", "candidate_number", "ordinal"},
}
HEADERS = {
    "Cache-Control": "no-store",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
}


class Inspector:
    """Keep recent metrics and allowlisted turn details together, in memory."""

    def __init__(self, product_port):
        self._lock = Lock()
        self._rows = deque(maxlen=2000)
        self.profile = f"{product_port} live"

    def load_history(self, path, profile):
        if path is None or not path.is_file():
            return
        with path.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                if record := parse(line):
                    stage, millis, _, ids, metrics = record
                    self._rows.append({"stage": stage, "at_unix_ms": millis, "profile": profile, **ids, **metrics})

    def observe(self, event):
        with self._lock:
            self._rows.append({**event, "profile": self.profile})

    def observe_detail(self, event, fields):
        allowed = DETAIL_FIELDS.get(event["stage"])
        if not allowed or not event.get("call_id"):
            return
        values = {key: value[:2000] if isinstance(value, str) else value
                  for key, value in fields.items() if key in allowed and type(value) in (str, int, bool)}
        self.observe({**event, "details": values})

    def snapshot(self, *, live_only=False):
        with self._lock:
            return [row for row in self._rows if not live_only or row["profile"] == self.profile]


def install(app: FastAPI, *, port: int, history: Path | None = None, product_port: int = 5176,
            history_port: int = 5175, live_history: Path | None = None, dashboard_port: int | None = None,
            peer_port: int | None = None, peer_key: str = ""):
    """Install only on a dedicated loopback voice server. A second profile can feed the same dashboard."""
    if not peer_port and not dashboard_port:
        if (port, product_port) == (8005, 5176):
            peer_port = 8006
        elif (port, product_port) == (8006, 5177):
            dashboard_port = 8005
    if (peer_port or dashboard_port) and not peer_key:
        secret = get_settings().gsm_jwt_secret.get_secret_value()
        if secret:
            peer_key = hmac.digest(secret.encode(), b"gsm-local-voice-inspector-peer-v1", "sha256").hex()
    if (peer_port or dashboard_port) and len(peer_key) < 32:
        raise ValueError("Linking local voice profiles requires a shared inspector key")
    inspector = Inspector(product_port)
    inspector.load_history(history, f"{history_port} history")
    if live_history is None and (previous_log := os.getenv("GSM_INSPECTOR_LIVE_HISTORY")):
        live_history = Path(previous_log)
    inspector.load_history(live_history, inspector.profile)
    set_inspector(inspector.observe, inspector.observe_detail)
    origin = f"http://127.0.0.1:{port}"
    viewer = token_urlsafe(32)

    def check(request):
        if request.client is None or request.client.host != "127.0.0.1" or request.headers.get("host") != f"127.0.0.1:{port}":
            raise HTTPException(404)
        if request.headers.get("origin") not in (None, origin):
            raise HTTPException(403)
        if request.url.path != URL and request.headers.get("sec-fetch-site") not in (None, "same-origin"):
            raise HTTPException(403)

    @app.get(URL, include_in_schema=False)
    def index(request: Request):
        check(request)
        if dashboard_port:
            return RedirectResponse(f"http://127.0.0.1:{dashboard_port}{URL}", headers=HEADERS)
        response = HTMLResponse(Path(__file__).with_suffix(".html").read_text(encoding="utf-8"), headers=HEADERS)
        response.set_cookie(COOKIE, viewer, path=URL, httponly=True, samesite="strict")
        return response

    @app.get(URL + "/state", include_in_schema=False)
    def state(request: Request):
        check(request)
        if dashboard_port or not compare_digest(request.cookies.get(COOKIE, "").encode(), viewer.encode()):
            raise HTTPException(403)
        rows = inspector.snapshot()
        peer_online = None
        if peer_port:
            conn = HTTPConnection("127.0.0.1", peer_port, timeout=0.7)
            try:
                conn.request("GET", URL + "/source", headers={"X-Inspector-Key": peer_key})
                response = conn.getresponse()
                peer_online = response.status == 200
                if peer_online:
                    rows.extend(json.load(response)["rows"])
            except (OSError, ValueError, KeyError, HTTPClientError):
                peer_online = False
            finally:
                conn.close()
        return JSONResponse({"rows": rows, "automatic": True, "peer_online": peer_online}, headers=HEADERS)

    if dashboard_port:
        @app.get(URL + "/source", include_in_schema=False)
        def source(request: Request):
            check(request)
            if not compare_digest(request.headers.get("x-inspector-key", "").encode(), peer_key.encode()):
                raise HTTPException(403)
            return JSONResponse({"rows": inspector.snapshot(live_only=True)}, headers=HEADERS)

    return inspector
