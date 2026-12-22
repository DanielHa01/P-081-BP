"""Exercise the OTP routes against PostgreSQL and Redis with in-memory SMTP."""

import os
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from secrets import token_hex
from threading import Event
from time import sleep
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from redis.exceptions import ConnectionError

from src.config import get_settings
from src.gsm import email_otp, otp_mail, otp_store
from src.gsm.db import connect, grant_operator, migrate
from src.main import app
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, _screen_command, login, post, validate
from tests.test_api.test_gsm_postgres import client as postgres_client

client = postgres_client
REQUEST = "/api/v1/auth/otp/request"
VERIFY = "/api/v1/auth/otp/verify"
MAILBOX = "rider@example.test"


@pytest.fixture
def mail(client, monkeypatch):
    url = os.getenv("GSM_TEST_REDIS_URL")
    if not url:
        if os.getenv("GSM_REQUIRE_REDIS_TESTS") == "1":
            pytest.fail("GSM_TEST_REDIS_URL is required by this test job")
        pytest.skip("GSM_TEST_REDIS_URL is required for Redis transaction tests")
    config = get_settings()
    for name, setting in {
        "smtp_host": "smtp.example.test", "smtp_user": "sender@example.test", "smtp_from_name": "GSM-08",
        "smtp_port": 465, "smtp_app_password": SecretStr(token_hex(16)), "otp_hmac_secret": SecretStr(token_hex(32)),
        "redis_url": SecretStr(url),
    }.items():
        monkeypatch.setattr(config, name, setting)
    prefix = "gsm08-test:" + uuid4().hex + ":"
    monkeypatch.setattr(otp_store, "NAMESPACE", prefix)
    cache = otp_store.connection(url)
    cache.ping()
    outbox = []
    monkeypatch.setattr(otp_mail, "send_code", lambda config, address, code: outbox.append((address, code)))
    yield cache, outbox
    for key in cache.scan_iter(prefix + "*"):
        cache.delete(key)


def send(client, address=MAILBOX):
    return client.post(REQUEST, json={"channel": "email", "email": address})


def verify(client, data, code):
    return client.post(VERIFY, json={"challenge_id": data["challenge_id"], "code": code})


def challenge(response):
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    return validate(response, "/auth/otp/request")["data"]


def bearer(response):
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    session = validate(response, "/auth/otp/verify")["data"]
    return session["user"], {"Authorization": "Bearer " + session["access_token"]}


def clear_cooldown(cache):
    keys = list(cache.scan_iter(otp_store.key("cooldown", "*")))
    if keys:
        cache.delete(*keys)


def test_email_login_defaults_to_customer_and_explicit_admin_grant(client, mail, monkeypatch):
    cache, outbox = mail
    monkeypatch.setattr(email_otp, "randbelow", lambda limit: 42)
    config = get_settings()
    monkeypatch.setattr(config, "app_env", "production")
    assert client.get("/ready").json()["capabilities"]["email_otp_ready"] is True
    assert client.get("/ready").json()["capabilities"]["phone_auth_mode"] == "DISABLED"
    response = send(client, " RIDER@Example.TEST ")
    data = challenge(response)
    assert data["resend_after_s"] == 60
    expires_in = datetime.fromisoformat(data["expires_at"]) - datetime.fromisoformat(response.json()["meta"]["server_time"])
    assert 180 <= expires_in.total_seconds() < 182
    address, code = outbox[-1]
    assert code.startswith("0") and address == MAILBOX
    stored = cache.hgetall(otp_store.key("challenge", data["challenge_id"]))
    assert code not in stored.values() and address not in stored.values()
    assert len(stored["digest"]) == 64 and cache.ttl(otp_store.key("challenge", data["challenge_id"])) > 0
    assert verify(client, data, int(code)).status_code == 422
    assert verify(client, data, code + "\n").status_code == 422
    user, auth = bearer(verify(client, data, code))
    assert user["role"] == "CUSTOMER"
    assert client.get("/api/v1/auth/me", headers=auth).json()["data"] == user
    assert client.get("/api/v1/operator/handoffs", headers=auth).status_code == 403
    assert verify(client, data, code).status_code == 401
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE id=%s", (user["user_id"],)).fetchone()
        assert row["email_otp_verified_at"] and row["email"] is row["password_hash"] is row["phone_subject"] is None
    grant_operator(user["user_id"])
    clear_cooldown(cache)
    operator, auth = bearer(verify(client, challenge(send(client)), outbox[-1][1]))
    assert operator["role"] == "OPERATOR" and operator["user_id"] == user["user_id"]
    assert client.get("/api/v1/operator/handoffs", headers=auth).status_code == 200


def test_email_does_not_claim_legacy_or_unlock_users(client, mail):
    cache, outbox = mail
    legacy_key = uuid4()
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               VALUES (%s,%s,'fixture','Legacy','CUSTOMER')""", (legacy_key, "\t" + OPERATOR.upper() + "\r"),
        )
        db.execute(
            """INSERT INTO users (id,email_otp_address,display_name,role,status)
               VALUES (%s,%s,'Locked','OPERATOR','DISABLED')""", (uuid4(), MAILBOX),
        )
    for address in (OPERATOR, MAILBOX):
        data = challenge(send(client, address))
        assert verify(client, data, outbox[-1][1]).json()["error"]["code"] == "UNAUTHORIZED"
        clear_cooldown(cache)
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM users WHERE email_otp_verified_at IS NOT NULL").fetchone()["n"] == 0
        assert db.execute("SELECT role FROM users WHERE id=%s", (legacy_key,)).fetchone()["role"] == "CUSTOMER"
        prior_id = db.execute("UPDATE users SET email_otp_address=%s WHERE email=%s RETURNING id", (OPERATOR, OPERATOR)).fetchone()["id"]
    approved, _ = bearer(verify(client, challenge(send(client, OPERATOR)), outbox[-1][1]))
    assert approved["role"] == "OPERATOR" and approved["user_id"] == str(prior_id)


def test_parallel_send_resend_and_parallel_verify(client, mail, monkeypatch):
    cache, outbox = mail
    entered, release = Event(), Event()
    codes = iter((101, 102))
    monkeypatch.setattr(email_otp, "randbelow", lambda limit: next(codes))

    def queued_delivery(config, address, code):
        outbox.append((address, code))
        entered.set()
        assert release.wait(5)

    monkeypatch.setattr(otp_mail, "send_code", queued_delivery)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(send, client)
        try:
            assert entered.wait(5)
            rejected = pool.submit(send, client).result(timeout=5)
            assert rejected.status_code == 429
            assert rejected.headers["Retry-After"] == rejected.json()["error"]["details"][0]["reason"]
        finally:
            release.set()
        first_data = challenge(first.result(timeout=5))
    assert len(outbox) == 1
    clear_cooldown(cache)
    second_data = challenge(send(client))
    assert verify(client, first_data, outbox[0][1]).json()["error"]["code"] == "OTP_SUPERSEDED"
    assert verify(client, second_data, outbox[0][1]).json()["error"]["code"] == "OTP_INVALID"
    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(lambda _: verify(client, second_data, outbox[-1][1]), range(2)))
    assert sorted(response.status_code for response in outputs) == [200, 401]
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM users WHERE email_otp_address=%s", (MAILBOX,)).fetchone()["n"] == 1


def test_attempts_resend_budgets_expiry_and_ip(client, mail):
    cache, outbox = mail
    data = challenge(send(client))
    for index in range(5):
        code = outbox[-1][1]
        wrong = str((int(code) + 1) % 1_000_000).zfill(6)
        response = verify(client, data, wrong)
        assert response.json()["error"]["code"] == ("OTP_INVALID" if index < 4 else "OTP_ATTEMPTS_EXHAUSTED")
    assert verify(client, data, code).json()["error"]["code"] == "OTP_ATTEMPTS_EXHAUSTED"
    clear_cooldown(cache)
    data = challenge(send(client))
    for _ in range(4):
        wrong = str((int(outbox[-1][1]) + 1) % 1_000_000).zfill(6)
        assert verify(client, data, wrong).status_code == 401
    clear_cooldown(cache)
    data = challenge(send(client))
    assert verify(client, data, outbox[-1][1]).status_code == 429
    expiry = challenge(send(client, "expiry@example.test"))
    cache.pexpire(otp_store.key("challenge", expiry["challenge_id"]), 1)
    sleep(0.02)
    assert verify(client, expiry, outbox[-1][1]).json()["error"]["code"] == "OTP_EXPIRED"
    for _ in range(2):
        clear_cooldown(cache)
        challenge(send(client))
    clear_cooldown(cache)
    assert send(client).status_code == 429
    for index in range(9):
        challenge(send(client, f"separate-{index}@example.test"))
    assert send(client, "next@example.test").status_code == 429
    for _ in range(19):
        assert verify(client, expiry, outbox[-1][1]).status_code == 401
    assert verify(client, expiry, outbox[-1][1]).status_code == 429
    with TestClient(app, client=("192.0.2.9", 50000)) as other:
        assert send(other).status_code == 429
        assert send(other, "next@example.test").status_code == 200


@pytest.mark.parametrize("ambiguous", [False, True])
def test_smtp_failure_preserves_previous_code(client, mail, monkeypatch, ambiguous):
    cache, outbox = mail
    data = challenge(send(client))
    clear_cooldown(cache)

    def failure(*args):
        raise otp_mail.DeliveryError(ambiguous)

    monkeypatch.setattr(otp_mail, "send_code", failure)
    assert send(client).json()["error"]["code"] == "EMAIL_OTP_UNAVAILABLE"
    retry = int(send(client).headers["Retry-After"])
    assert (retry > 10) is ambiguous
    assert verify(client, data, outbox[-1][1]).status_code == 200


def test_redis_outage_and_post_consume_recovery(client, mail, monkeypatch):
    _, outbox = mail

    def redis_down(*args):
        raise ConnectionError("synthetic diagnostic")

    with monkeypatch.context() as patch:
        patch.setattr(otp_store, "connection", redis_down)
        assert send(client).json()["error"]["code"] == "EMAIL_OTP_UNAVAILABLE" and not outbox
        assert client.get("/ready").status_code == 503
    data = challenge(send(client))

    def database_down():
        raise psycopg.OperationalError("synthetic diagnostic")

    with monkeypatch.context() as patch:
        patch.setattr(email_otp, "connect", database_down)
        assert verify(client, data, outbox[-1][1]).json()["error"]["code"] == "OTP_RESTART_REQUIRED"
    assert verify(client, data, outbox[-1][1]).json()["error"]["code"] == "OTP_EXPIRED"


def test_006_preserves_booking_and_firebase_identity(client):
    customer = login(client, CUSTOMER)
    _, key, body = _screen_command(client, customer)
    booked = post(client, "/bookings", customer, body, key)
    assert booked.status_code == 201
    data = booked.json()["data"]
    firebase_id = uuid4()
    with connect() as db:
        db.execute("DROP INDEX users_legacy_email_normalized")
        db.execute("ALTER TABLE users DROP CONSTRAINT users_complete_identity, DROP email_otp_address, DROP email_otp_verified_at")
        db.execute("""ALTER TABLE users ADD CONSTRAINT users_complete_identity CHECK (
            ((email IS NULL) = (password_hash IS NULL)) AND ((phone_issuer IS NULL) = (phone_subject IS NULL))
            AND (email IS NOT NULL OR phone_subject IS NOT NULL))""")
        db.execute("DELETE FROM gsm_migrations WHERE version='006_email_otp'")
        db.execute("""INSERT INTO users (id,phone_issuer,phone_subject,display_name,role,status)
                      VALUES (%s,'firebase:test','fixture','Firebase','OPERATOR','DISABLED')""", (firebase_id,))
    migrate()
    migrate()
    viewed = client.get(f"/api/v1/bookings/{data['booking_id']}", headers=customer)
    assert viewed.status_code == 200 and viewed.json()["data"]["booking_code"] == data["booking_code"]
    assert viewed.json()["data"]["fare_vnd"] == data["fare_vnd"]
    with connect() as db:
        row = db.execute("SELECT * FROM users WHERE id=%s", (firebase_id,)).fetchone()
        assert (row["role"], row["status"], row["phone_subject"], row["email_otp_address"]) == (
            "OPERATOR", "DISABLED", "fixture", None,
        )


def test_smtp_465_uses_verified_implicit_tls(monkeypatch):
    config = get_settings().model_copy(update={
        "smtp_host": "smtp.example.test", "smtp_port": 465, "smtp_user": "sender@example.test",
        "smtp_app_password": SecretStr(token_hex(16)), "smtp_from_name": "GSM-08",
    })
    operations = []

    class MailCatcher:
        def __init__(self, host, port, timeout, context):
            assert (host, port, timeout) == ("smtp.example.test", 465, 5)
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
            operations.append("tls")

        def login(self, user, password):
            operations.append("auth")

        def send_message(self, message):
            assert str(message["To"]) == MAILBOX
            assert message.get_content_type() == "multipart/alternative"
            assert [part.get_content_type() for part in message.iter_parts()] == ["text/plain", "text/html"]
            for part in message.iter_parts():
                assert "000042" in part.get_content() and "3 phút" in part.get_content()
            operations.append("accepted")

        def close(self):
            operations.append("closed")

    monkeypatch.setattr(otp_mail.smtplib, "SMTP_SSL", MailCatcher)
    otp_mail.send_code(config, MAILBOX, "000042")
    assert operations == ["tls", "auth", "accepted", "closed"]


@pytest.mark.parametrize("stage", ["auth", "submission"])
def test_smtp_classifies_transport_failure(monkeypatch, stage):
    config = get_settings().model_copy(update={
        "smtp_host": "smtp.example.test", "smtp_port": 465, "smtp_user": "sender@example.test",
        "smtp_app_password": SecretStr(token_hex(16)), "smtp_from_name": "GSM-08",
    })

    class BrokenTransport:
        def __init__(self, *args, **kwargs):
            pass

        def login(self, *args):
            if stage == "auth":
                raise smtplib.SMTPAuthenticationError(535, b"Synthetic provider error")

        def send_message(self, message):
            raise TimeoutError("Synthetic provider timeout")

        def close(self):
            pass

    monkeypatch.setattr(otp_mail.smtplib, "SMTP_SSL", BrokenTransport)
    with pytest.raises(otp_mail.DeliveryError) as error:
        otp_mail.send_code(config, MAILBOX, "000042")
    assert error.value.ambiguous is (stage == "submission")
