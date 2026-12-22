"""Firebase SMS sign-in and bounded, single-use PostgreSQL login challenges."""

import hashlib
import hmac
import json
import math
import re
from datetime import timedelta
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from uuid import uuid4

import jwt

from src.config import get_settings
from src.gsm.auth import GsmError, _secret, issue_session, now, unauthorized


def _unavailable():
    return GsmError(503, "PHONE_AUTH_UNAVAILABLE", "Phone verification is unavailable.", "CONTACT_SUPPORT")


def _limited():
    return GsmError(429, "OTP_RATE_LIMITED", "Please wait before requesting another code.", "RETRY_SAME_REQUEST", True)


def effective_mode(cfg):
    if cfg.app_env == "production" and (
        not cfg.gsm_production_sms_enabled or cfg.gsm_phone_auth_mode != "FIREBASE" or not cfg.gsm_sms_daily_limit
    ):
        return "DISABLED"
    project = cfg.gsm_firebase_project_id
    if not re.fullmatch(r"[a-z][a-z0-9-]{3,61}[a-z0-9]", project):
        return "DISABLED"
    if cfg.app_env == "production" and project.startswith("demo-"):
        return "DISABLED"
    if cfg.gsm_phone_auth_mode == "EMULATOR" and cfg.app_env != "production" and project.startswith("demo-"):
        return "EMULATOR"
    if cfg.gsm_phone_auth_mode == "FIREBASE" and cfg.gsm_firebase_web_api_key.get_secret_value():
        return "FIREBASE"
    return "DISABLED"


def _provider():
    cfg = get_settings()
    mode = effective_mode(cfg)
    if mode != "DISABLED":
        return mode.lower() + ":" + cfg.gsm_firebase_project_id
    if cfg.app_env == "production":
        raise GsmError(403, "SMS_NOT_ENABLED", "SMS sign-in is disabled.", "LOGIN")
    raise _unavailable()


def _call(issuer, method, payload):
    """Call a fixed provider origin. No redirects, body logs or client-selected host."""
    cfg = get_settings()
    headers = {"Content-Type": "application/json"}
    if issuer.startswith("emulator:"):
        conn = HTTPConnection(cfg.gsm_auth_emulator_host, cfg.gsm_auth_emulator_port, timeout=5)
        path = "/identitytoolkit.googleapis.com/v1/accounts:" + method + "?key=local-demo"
    else:
        conn = HTTPSConnection("identitytoolkit.googleapis.com", timeout=5)
        headers["X-Goog-Api-Key"] = cfg.gsm_firebase_web_api_key.get_secret_value()
        path = "/v1/accounts:" + method
    try:
        conn.request("POST", path, body=json.dumps(payload).encode(), headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read(65536))
        if not isinstance(data, dict):
            raise _unavailable()
        if response.status == 200:
            return data
        error = data.get("error", {})
        reason = error.get("message", "") if isinstance(error, dict) else ""
        if response.status == 429 or reason in ("TOO_MANY_ATTEMPTS_TRY_LATER", "QUOTA_EXCEEDED"):
            raise _limited()
        if method == "signInWithPhoneNumber" and response.status in (400, 401):
            raise unauthorized()
        if reason in ("INVALID_APP_CREDENTIAL", "CAPTCHA_CHECK_FAILED", "MISSING_APP_CREDENTIAL"):
            raise GsmError(422, "APP_VERIFICATION_FAILED", "Verify this client and retry.", "CLARIFY")
        raise _unavailable()
    except (OSError, HTTPException, ValueError):
        raise _unavailable() from None
    finally:
        conn.close()


def _fingerprint(kind, value):
    return hmac.new(_secret().encode(), (kind + "|" + value).encode(), hashlib.sha256).hexdigest()


def request_code(db, body, client):
    """Reserve one send before external I/O, including ambiguous delivery outcomes."""
    issuer = _provider()
    phone = body["phone_number"]
    if phone.startswith("0"):
        phone = "+84" + phone[1:]
    payload = {"phoneNumber": phone}
    if issuer.startswith("firebase:"):
        if not body.get("recaptcha_token"):
            raise GsmError(422, "APP_VERIFICATION_REQUIRED", "Complete reCAPTCHA first.", "CLARIFY")
        payload["recaptchaToken"] = body["recaptcha_token"]
    phone_hash = _fingerprint("phone", phone)
    client_hash = _fingerprint("client", client)
    db.execute("SELECT pg_advisory_xact_lock(810084)")
    db.execute("DELETE FROM phone_otp_challenges WHERE created_at < now() - interval '24 hours'")
    db.execute("UPDATE phone_otp_challenges SET session_info=NULL WHERE expires_at<=now() AND session_info IS NOT NULL")
    counts = db.execute(
        """SELECT count(*) AS total,
           extract(epoch from max(created_at) FILTER (WHERE phone_hash=%s) + interval '60 seconds' - now()) AS phone_wait,
           count(*) FILTER (WHERE client_hash=%s AND created_at > now()-interval '1 hour') AS per_client,
           extract(epoch from min(created_at) FILTER (WHERE client_hash=%s AND created_at > now()-interval '1 hour') + interval '1 hour' - now()) AS client_wait
           FROM phone_otp_challenges WHERE issuer=%s""",
        (phone_hash, client_hash, client_hash, issuer),
    ).fetchone()
    client_limit = get_settings().gsm_emulator_otp_hourly_limit if issuer.startswith("emulator:") else 10
    wait = max(counts["phone_wait"] or 0, counts["client_wait"] if counts["per_client"] >= client_limit else 0)
    if wait > 0:
        error = _limited()
        error.data["details"] = [{"field": "retry_after_s", "reason": str(math.ceil(wait))}]
        raise error
    if issuer.startswith("firebase:") and counts["total"] >= get_settings().gsm_sms_daily_limit:
        raise GsmError(429, "SMS_BUDGET_REACHED", "SMS send budget reached.", "CONTACT_SUPPORT")
    challenge = uuid4()
    expiry = now() + timedelta(minutes=5)
    db.execute(
        """UPDATE phone_otp_challenges SET session_info=NULL, expires_at=least(expires_at,clock_timestamp())
           WHERE issuer=%s AND phone_hash=%s""",
        (issuer, phone_hash),
    )
    db.execute(
        "INSERT INTO phone_otp_challenges (id,issuer,phone_hash,client_hash,expires_at) VALUES (%s,%s,%s,%s,%s)",
        (challenge, issuer, phone_hash, client_hash, expiry),
    )
    db.commit()
    session = _call(issuer, "sendVerificationCode", payload).get("sessionInfo")
    if not isinstance(session, str) or not session:
        raise _unavailable()
    updated = db.execute(
        "UPDATE phone_otp_challenges SET session_info=%s WHERE id=%s AND expires_at>clock_timestamp()",
        (session, challenge),
    )
    if updated.rowcount != 1:
        raise GsmError(409, "OTP_SUPERSEDED", "Request a fresh sign-in code.", "LOGIN")
    return {"challenge_id": challenge, "expires_at": expiry, "resend_after_s": 60}


def verify_code(db, body):
    """Exchange a verified OTP for a GSM session. Only the provider supplies the subject."""
    issuer = _provider()
    challenge = db.execute(
        """SELECT * FROM phone_otp_challenges WHERE id=%s AND issuer=%s FOR UPDATE""",
        (body["challenge_id"], issuer),
    ).fetchone()
    if not challenge or not challenge["session_info"] or challenge["expires_at"] <= now() or challenge["attempts"] >= 5:
        raise unauthorized()
    db.execute("UPDATE phone_otp_challenges SET attempts=attempts+1 WHERE id=%s", (challenge["id"],))
    try:
        identity = _call(
            issuer, "signInWithPhoneNumber", {"sessionInfo": challenge["session_info"], "code": body["code"]}
        )
    except GsmError:
        # Wrong codes and indeterminate provider responses both consume an attempt.
        db.commit()
        raise
    subject = identity.get("localId")
    # Only read tokens returned on the server-to-provider channel above. Verify the
    # project binding to catch a web API key configured for another Firebase project.
    project = get_settings().gsm_firebase_project_id
    try:
        claims = jwt.decode(identity["idToken"], options={"verify_signature": False})
    except (KeyError, jwt.PyJWTError):
        raise _unavailable() from None
    if claims.get("aud") != project or claims.get("iss") != f"https://securetoken.google.com/{project}":
        raise _unavailable()
    firebase = claims.get("firebase")
    if claims.get("sub") != subject or not isinstance(firebase, dict) or firebase.get("sign_in_provider") != "phone":
        raise _unavailable()
    phone = claims.get("phone_number")
    if not isinstance(subject, str) or not 1 <= len(subject) <= 128 or not isinstance(phone, str):
        raise _unavailable()
    if challenge["expires_at"] <= now() or not hmac.compare_digest(
        challenge["phone_hash"], _fingerprint("phone", phone)
    ):
        raise unauthorized()
    db.execute("UPDATE phone_otp_challenges SET session_info=NULL WHERE id=%s", (challenge["id"],))
    user = db.execute(
        """INSERT INTO users (id,phone_issuer,phone_subject,display_name,role)
           VALUES (%s,%s,%s,'Khách hàng','CUSTOMER') ON CONFLICT (phone_issuer,phone_subject)
           DO UPDATE SET phone_subject=EXCLUDED.phone_subject RETURNING *""",
        (uuid4(), issuer, subject),
    ).fetchone()
    if user["status"] != "ACTIVE":
        db.commit()
        raise unauthorized()
    return issue_session(user)
