"""Authentication and contract errors for GSM endpoints."""

from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from src.config import get_settings


class GsmError(Exception):
    """Error safe for an API client."""

    def __init__(self, status, code, message, recovery="REFRESH_SESSION", retryable=False):
        self.status = status
        self.data = {
            "code": code,
            "message": message,
            "recovery_action": recovery,
            "retryable": retryable,
            "details": [],
        }


class CommittedCommandError(GsmError):
    """A command has a deterministic error and a state change to preserve."""


def now():
    return datetime.now(UTC)


def forbidden():
    return GsmError(403, "FORBIDDEN", "Role is not authorized.")


def missing():
    return GsmError(404, "NOT_FOUND", "Resource not found.")


def unauthorized():
    return GsmError(401, "UNAUTHORIZED", "Invalid credentials or session.", "LOGIN")


def unavailable():
    return GsmError(503, "TOOL_UNAVAILABLE", "Provider is unavailable.", "RETRY_SAME_REQUEST", True)


_hasher = PasswordHasher()
_dummy_hash = _hasher.hash("unusable-dummy-password")
_attempts = {}
_lock = Lock()
SESSION_SECONDS = 900


def _rate_limit(client):
    current = monotonic()
    with _lock:
        for key in list(_attempts):
            if current - _attempts[key][0] >= 60:
                del _attempts[key]
        start, count = _attempts.get(client, (current, 0))
        if count >= 10 or (client not in _attempts and len(_attempts) >= 4096):
            raise GsmError(429, "RATE_LIMITED", "Try again in one minute.", "RETRY_SAME_REQUEST", True)
        _attempts[client] = (start, count + 1)


def _secret():
    secret = get_settings().gsm_jwt_secret.get_secret_value()
    if len(secret.encode()) < 32:
        raise unavailable()
    return secret


def public_user(user):
    identity = {"user_id": user["id"], "display_name": user["display_name"], "role": user["role"]}
    if user.get("avatar_url"):
        identity["avatar_url"] = user["avatar_url"]
    return identity


def login(db, body, client):
    """Verify an active account and issue an audience-bound JWT."""
    if get_settings().app_env == "production":
        raise forbidden()
    _rate_limit(client)
    user = db.execute("SELECT * FROM users WHERE email=%s", (body["email"].strip().lower(),)).fetchone()
    try:
        _hasher.verify(user["password_hash"] if user else _dummy_hash, body["password"])
    except (VerifyMismatchError, InvalidHashError):
        raise unauthorized() from None
    if not user or user["status"] != "ACTIVE":
        raise unauthorized()
    return issue_session(user)


def issue_session(user, web_session_id=None, expires_at=None):
    """Issue the common GSM session after an active account has been verified."""
    if user["status"] != "ACTIVE":
        raise unauthorized()
    issued = now()
    expires = issued + timedelta(seconds=SESSION_SECONDS)
    if expires_at is not None:
        expires = min(expires, expires_at)
    lifetime = int(expires.timestamp()) - int(issued.timestamp())
    if lifetime <= 0:
        raise unauthorized()
    claims = {"sub": str(user["id"]), "iss": "gsm08", "aud": "gsm08-web", "iat": issued, "exp": expires}
    if web_session_id is not None:
        claims["sid"] = str(web_session_id)
    token = jwt.encode(claims, _secret(), algorithm="HS256")
    return {"access_token": token, "token_type": "Bearer", "expires_in": lifetime, "user": public_user(user)}


def credential(authorization):
    """Verify the bearer signature and return its account and optional web session IDs."""
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 4096:
        raise unauthorized()
    try:
        claims = jwt.decode(
            token,
            _secret(),
            algorithms=["HS256"],
            issuer="gsm08",
            audience="gsm08-web",
            options={"require": ["iss", "aud", "sub", "iat", "exp"]},
        )
        user_id = UUID(claims["sub"])
        session_id = UUID(claims["sid"]) if "sid" in claims else None
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
        raise unauthorized() from None
    return user_id, session_id


def authenticate(db, authorization):
    """Resolve the current active identity without trusting a role claim."""
    user_id, session_id = credential(authorization)
    user = db.execute("SELECT * FROM users WHERE id=%s AND status='ACTIVE'", (user_id,)).fetchone()
    if not user:
        raise unauthorized()
    if session_id is not None and not db.execute(
        "SELECT 1 FROM web_sessions WHERE id=%s AND user_id=%s AND expires_at > clock_timestamp()",
        (session_id, user_id),
    ).fetchone():
        raise unauthorized()
    return user
