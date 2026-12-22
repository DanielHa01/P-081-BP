"""Email proof of possession, using Redis for OTP and PostgreSQL for identity."""

import base64
import hmac
import re
from datetime import timedelta
from secrets import randbelow, token_bytes
from uuid import UUID, uuid4

import jwt
import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from redis.exceptions import RedisError

from src.config import get_settings
from src.gsm import otp_mail, otp_store
from src.gsm.auth import GsmError, _secret, issue_session, now, unauthorized
from src.gsm.db import connect


def normalize_email(value):
    address = value.strip(" \t\n\r\v\f").lower()
    local, separator, domain = address.partition("@")
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if (separator and len(address) <= 254 and len(local) <= 64 and value.isascii()
            and re.fullmatch(r"[a-z0-9_+!#$%&'*=/^`{|}~?-]+(?:\.[a-z0-9_+!#$%&'*=/^`{|}~?-]+)*", local)
            and re.fullmatch(rf"{label}(?:\.{label})+", domain)):
        return address
    raise GsmError(422, "INVALID_EMAIL", "Enter a valid email address.", "CLARIFY")


def _config(config):
    secret = config.otp_hmac_secret.get_secret_value()
    url = config.redis_url.get_secret_value()
    if (not re.fullmatch(r"[a-fA-F0-9]{64}", secret) or not url.startswith(("redis://", "rediss://"))
            or not config.smtp_host or not config.smtp_user or not config.smtp_app_password.get_secret_value()
            or any(char in config.smtp_from_name for char in "\r\n")):
        raise _unavailable()
    try:
        normalize_email(config.smtp_user)
    except GsmError:
        raise _unavailable() from None
    if config.smtp_user.strip() != config.smtp_user:
        raise _unavailable()
    return bytes.fromhex(secret), otp_store.connection(url)


def available(config):
    try:
        _, cache = _config(config)
        return len(config.gsm_jwt_secret.get_secret_value().encode()) >= 32 and bool(cache.ping())
    except (GsmError, RedisError, ValueError):
        return False


def configured(config):
    return bool(config.smtp_host or config.otp_hmac_secret.get_secret_value())


def _unavailable():
    return GsmError(503, "EMAIL_OTP_UNAVAILABLE", "Email verification is temporarily unavailable.",
                    "RETRY_SAME_REQUEST", True)


def _limited(wait):
    error = GsmError(429, "OTP_RATE_LIMITED", "Please wait before trying again.", "RETRY_SAME_REQUEST", True)
    error.data["details"] = [{"field": "retry_after_s", "reason": str(wait)}]
    return error


def _digest(secret, purpose, *parts):
    return hmac.digest(secret, b"\0".join((b"gsm08.email-otp", purpose, *parts)), "sha256")


def _cipher(secret):
    return AESGCM(_digest(secret, b"recipient-encryption"))


def _ticket():
    # Distinct from the existing Firebase UUIDv4 IDs. Both are opaque to clients.
    data = bytearray(uuid4().bytes)
    data[6] = (data[6] & 0x0F) | 0x80
    return UUID(bytes=bytes(data))


def request_code(address, client):
    address = normalize_email(address).encode("ascii")
    config = get_settings()
    ticket = _ticket()
    try:
        secret, cache = _config(config)
        recipient = _digest(secret, b"recipient", address).hex()
        ip = _digest(secret, b"ip", client.encode()).hex()
        wait = otp_store.reserve(cache, str(ticket), recipient, ip)
        if wait:
            raise _limited(wait)
        code = f"{randbelow(1_000_000):06d}"
        nonce = token_bytes(12)
        sealed = base64.b64encode(nonce + _cipher(secret).encrypt(nonce, address, ticket.bytes)).decode("ascii")
        digest = _digest(secret, b"login-code", ticket.bytes, address, code.encode()).hex()
        try:
            otp_mail.send_code(config, address.decode("ascii"), code)
        except otp_mail.DeliveryError as error:
            if not error.ambiguous:
                otp_store.decline(cache, str(ticket), recipient)
            raise _unavailable() from None
        issued = now()
        if not otp_store.publish(cache, str(ticket), recipient, sealed, digest):
            raise _unavailable()
    except (RedisError, ValueError):
        raise _unavailable() from None
    return {"challenge_id": ticket, "expires_at": issued + timedelta(seconds=otp_store.TTL),
            "resend_after_s": otp_store.COOLDOWN}


def _consume(ticket, code, client):
    try:
        secret, cache = _config(get_settings())
        recipient, sealed = otp_store.metadata(cache, str(ticket))
        ip = _digest(secret, b"ip", client.encode()).hex()
        address = b""
        if sealed:
            data = base64.b64decode(sealed, validate=True)
            address = _cipher(secret).decrypt(data[:12], data[12:], ticket.bytes)
        digest = _digest(secret, b"login-code", ticket.bytes, address, code.encode()).hex()
        result, wait = otp_store.verify(cache, str(ticket), recipient or "", ip, digest)
    except (RedisError, ValueError, InvalidTag):
        raise _unavailable() from None
    if result == "limited":
        raise _limited(wait)
    if result == "accepted":
        return address.decode("ascii")
    status, error, message = {
        "invalid": (401, "OTP_INVALID", "The code is invalid."),
        "expired": (401, "OTP_EXPIRED", "The code has expired or was used."),
        "superseded": (409, "OTP_SUPERSEDED", "Request a fresh sign-in code."),
        "exhausted": (401, "OTP_ATTEMPTS_EXHAUSTED", "Too many incorrect codes."),
    }[result]
    raise GsmError(status, error, message, "LOGIN")


def _resolve_identity(db, address):
    select = "SELECT * FROM users WHERE email_otp_address=%s FOR UPDATE"
    user = db.execute(select, (address,)).fetchone()
    if user is None:
        # Unverified legacy email never proves ownership of that account or its role.
        if db.execute(
            """SELECT 1 FROM users WHERE email IS NOT NULL
               AND lower(btrim(email COLLATE "C", E' \\t\\n\\r\\f\\013'))=%s LIMIT 1""",
            (address,),
        ).fetchone():
            raise unauthorized()
        db.execute(
            """INSERT INTO users (id,email_otp_address,display_name,role)
               VALUES (%s,%s,%s,'CUSTOMER') ON CONFLICT (email_otp_address) DO NOTHING""",
            (uuid4(), address, "Khách hàng"),
        )
        user = db.execute(select, (address,)).fetchone()
    if user["status"] != "ACTIVE":
        raise unauthorized()
    db.execute(
        """UPDATE users SET email_otp_verified_at=clock_timestamp(), updated_at=clock_timestamp()
           WHERE id=%s AND email_otp_verified_at IS NULL""", (user["id"],),
    )
    return user


def verify_code(ticket, code, client):
    _secret()  # Avoid burning a valid code when the JWT issuer is unconfigured.
    address = _consume(ticket, code, client)
    try:
        with connect() as db:
            return issue_session(_resolve_identity(db, address))
    except GsmError as error:
        if error.status < 500:
            raise
    except (psycopg.Error, ValueError, jwt.PyJWTError):
        pass
    raise GsmError(503, "OTP_RESTART_REQUIRED", "Request a new code once the resend timer allows it.", "LOGIN")
