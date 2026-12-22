"""Host-only browser cookies and revocable, short-lived API sessions."""

import re
from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

from starlette.responses import Response

from src.config import get_settings
from src.gsm.auth import GsmError, credential, issue_session, now, unauthorized

HEADER = "X-GSM-Web-Session"
COOKIE_PATH = "/api/v1/auth"
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def origin_allowed(origin, config):
    if not origin or origin not in {item.strip() for item in config.gsm_web_session_origins.split(",")}:
        return False
    try:
        parts = urlsplit(origin)
        parts.port  # Reject malformed port declarations.
        if not parts.hostname or parts.username or parts.password or parts.path or parts.query or parts.fragment:
            return False
        return parts.scheme == "https" or (
            parts.scheme == "http" and parts.hostname in _LOOPBACK and config.app_env != "production"
            and config.gsm_web_session_allow_http_loopback
        )
    except ValueError:
        return False


def ready(config):
    return any(origin_allowed(origin.strip(), config) for origin in config.gsm_web_session_origins.split(","))


def cookie_policy(request):
    """Cookie operations require a non-simple header and an explicit trusted Origin."""
    config = get_settings()
    origin = request.headers.get("origin")
    if (request.headers.get(HEADER) != "1" or not origin_allowed(origin, config)
            or request.headers.get("sec-fetch-site") == "cross-site"):
        raise _origin_denied()
    secure = request.url.scheme == "https"
    local_http = (
        request.url.hostname in _LOOPBACK and urlsplit(origin).scheme == "http"
    )  # origin_allowed already excludes HTTP outside the development loopback policy.
    if not (secure or local_http):
        raise _origin_denied()
    return ("__Host-gsm08_session" if secure else "gsm08_dev_session"), secure


def _origin_denied():
    return GsmError(403, "WEB_SESSION_ORIGIN_DENIED", "Browser origin is not allowed for this action.", "LOGIN")


def _digest(cookie):
    if not cookie or not re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie):
        return None
    return sha256(cookie.encode("ascii")).digest()


def _cookie_header(name, secure, value, age):
    response = Response()
    response.set_cookie(name, value, max_age=age, path="/" if secure else COOKIE_PATH,
                        secure=secure, httponly=True, samesite="strict")
    return {"Set-Cookie": response.headers["Set-Cookie"]}


def create(db, request, policy, user_id):
    name, secure = policy
    user = db.execute("SELECT * FROM users WHERE id=%s AND status='ACTIVE' FOR SHARE", (user_id,)).fetchone()
    if not user:
        raise unauthorized()
    config = get_settings()
    lifetime = (config.gsm_web_session_operator_ttl_seconds if user["role"] == "OPERATOR"
                else config.gsm_web_session_customer_ttl_seconds)
    cookie, session_id = token_urlsafe(32), uuid4()
    expires_at = now().replace(microsecond=0) + timedelta(seconds=lifetime)
    db.execute("""DELETE FROM web_sessions WHERE id IN (
                   SELECT id FROM web_sessions WHERE expires_at<=now()
                   ORDER BY expires_at LIMIT 128 FOR UPDATE SKIP LOCKED)""")
    revoke(db, request, policy)
    db.execute(
        "INSERT INTO web_sessions (id,user_id,cookie_digest,expires_at) VALUES (%s,%s,%s,%s)",
        (session_id, user_id, _digest(cookie), expires_at),
    )
    return issue_session(user, session_id, expires_at), _cookie_header(name, secure, cookie, lifetime)


def restore(db, request, policy):
    name, _ = policy
    digest = _digest(request.cookies.get(name))
    if digest is None:
        raise unauthorized()
    user = db.execute(
        """SELECT u.*,s.id AS web_session_id,s.expires_at FROM web_sessions s JOIN users u ON u.id=s.user_id
           WHERE s.cookie_digest=%s AND s.expires_at>clock_timestamp() AND u.status='ACTIVE'""", (digest,),
    ).fetchone()
    if not user:
        raise unauthorized()
    return issue_session(user, user["web_session_id"], user["expires_at"])


def revoke(db, request, policy):
    name, secure = policy
    digest = _digest(request.cookies.get(name))
    if digest is not None:
        db.execute("DELETE FROM web_sessions WHERE cookie_digest=%s", (digest,))
    return _cookie_header(name, secure, "", 0)


def logout(db, request, policy):
    """Also revoke the signed session in memory if the browser lost its cookie."""
    authorization = request.headers.get("authorization")
    if authorization:
        try:
            user_id, session_id = credential(authorization)
        except GsmError as error:
            if error.status != 401:
                raise
        else:
            if session_id:
                db.execute("DELETE FROM web_sessions WHERE id=%s AND user_id=%s", (session_id, user_id))
    return revoke(db, request, policy)
