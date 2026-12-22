"""Web cookie and bearer lifecycle against the actual auth routes and PostgreSQL."""

import base64
import hashlib
import json
import os
import socket
import ssl
import subprocess
import time
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from pathlib import Path
from threading import Thread
from urllib.request import urlopen
from uuid import UUID, uuid4

import jwt
import pytest
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.testclient import TestClient
from pydantic import SecretStr

from scripts.gsm_auth.preflight import https_boundary
from src.config import get_settings
from src.gsm import phone_auth, web_session
from src.gsm.api import router
from src.gsm.db import connect, grant_operator
from src.gsm.openapi import install_openapi
from src.main import app, ready
from tests.test_api.test_gsm_email_otp import clear_cooldown
from tests.test_api.test_gsm_email_otp import mail as smtp_fixture
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, PASSWORD
from tests.test_api.test_gsm_postgres import client as postgres_client

client = postgres_client
mail = smtp_fixture
SESSION = "/api/v1/auth/session"
VERIFY = "/api/v1/auth/otp/verify"
REQUEST = "/api/v1/auth/otp/request"
ME = "/api/v1/auth/me"
WEB = {"Origin": "https://pilot.example.test", web_session.HEADER: "1"}


def _bearer(response):
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["data"]["access_token"]}


def test_production_login_restore_and_revoke(client, mail, monkeypatch):
    _, outbox = mail
    config = get_settings()
    monkeypatch.setattr(config, "app_env", "production")
    monkeypatch.setattr(config, "gsm_web_session_origins", WEB["Origin"])
    with TestClient(app, base_url=WEB["Origin"]) as browser:
        assert browser.post(SESSION, headers={web_session.HEADER: "1"}).status_code == 403
        assert browser.post(SESSION, headers={**WEB, "Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert browser.post(SESSION, headers=WEB).status_code == 401
        address = "web-rider@example.test"
        sent = browser.post(REQUEST, json={"channel": "email", "email": address})
        assert sent.status_code == 200
        body = {"challenge_id": sent.json()["data"]["challenge_id"], "code": outbox[-1][1]}
        denied = browser.post(VERIFY, json=body, headers={**WEB, "Origin": "https://elsewhere.example.test"})
        assert denied.status_code == 403 and "set-cookie" not in denied.headers
        signed_in = browser.post(VERIFY, json=body, headers=WEB)
        first = _bearer(signed_in)
        cookie = signed_in.headers["set-cookie"]
        assert cookie.startswith("__Host-gsm08_session=")
        assert all(attr in cookie for attr in ("HttpOnly", "Secure", "SameSite=strict", "Max-Age=604800", "Path=/;"))
        assert "Domain=" not in cookie
        assert browser.get(ME).status_code == 401  # the cookie is not a business API credential
        with connect() as db:
            old = db.execute("SELECT id,expires_at,length(cookie_digest) AS digest_size FROM web_sessions").fetchone()
            assert old["digest_size"] == 32
            db.execute("UPDATE web_sessions SET expires_at=clock_timestamp()+interval '13 minutes' WHERE id=%s", (old["id"],))
        restored = browser.post(SESSION, headers=WEB)
        assert 0 < restored.json()["data"]["expires_in"] <= 780
        recovered = _bearer(restored)
        assert browser.get(ME, headers=recovered).status_code == 200
        assert browser.delete(SESSION, headers={**WEB, "Origin": "https://unknown.example.test"}).status_code == 403
        assert browser.get(ME, headers=recovered).status_code == 200
        logout = browser.delete(SESSION, headers=WEB)
        assert logout.status_code == 204 and logout.content == b"" and "Max-Age=0" in logout.headers["set-cookie"]
        assert browser.post(SESSION, headers=WEB).status_code == 401
        for auth in (first, recovered):
            assert browser.get(ME, headers=auth).status_code == 401
        assert browser.delete(SESSION, headers=WEB).status_code == 204


@pytest.mark.parametrize(("email", "lifetime"), [(CUSTOMER, 604800), (OPERATOR, 43200)])
def test_web_cookie_outlives_access_token(client, monkeypatch, email, lifetime):
    config = get_settings()
    monkeypatch.setattr(config, "gsm_web_session_origins", WEB["Origin"])
    with TestClient(app, base_url=WEB["Origin"]) as browser:
        login = browser.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}, headers=WEB)
        original = _bearer(login)
        assert f"Max-Age={lifetime};" in login.headers["set-cookie"]
        assert login.json()["data"]["expires_in"] == 900
        with connect() as db:
            expiry = db.execute("SELECT expires_at FROM web_sessions").fetchone()["expires_at"]
        assert lifetime - 5 <= (expiry - datetime.now(UTC)).total_seconds() <= lifetime

        future = datetime.now(UTC) + timedelta(minutes=16)

        class FutureClock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)

        with monkeypatch.context() as clock:
            clock.setattr(jwt.api_jwt, "datetime", FutureClock)
            assert browser.get(ME, headers=original).status_code == 401
        restored = browser.post(SESSION, headers=WEB)
        assert restored.json()["data"]["expires_in"] == 900
        assert "set-cookie" not in restored.headers
        assert browser.get(ME, headers=_bearer(restored)).status_code == 200
        with connect() as db:
            assert db.execute("SELECT expires_at FROM web_sessions").fetchone()["expires_at"] == expiry
            db.execute("UPDATE web_sessions SET expires_at=clock_timestamp()-interval '1 second'")
        assert browser.post(SESSION, headers=WEB).status_code == 401
        assert browser.get(ME, headers=_bearer(restored)).status_code == 401


def test_dev_loopback_and_bearer_only_clients(client, monkeypatch):
    config = get_settings()
    monkeypatch.setattr(config, "gsm_web_session_origins", "http://127.0.0.1:5189")
    monkeypatch.setattr(config, "gsm_web_session_allow_http_loopback", True)
    headers = {**WEB, "Origin": "http://127.0.0.1:5189"}
    body = {"email": CUSTOMER, "password": PASSWORD}
    with TestClient(app, base_url="http://127.0.0.1:58189") as browser:
        legacy = browser.post("/api/v1/auth/login", json=body)
        assert "set-cookie" not in legacy.headers
        signed_in = browser.post("/api/v1/auth/login", json=body, headers=headers)
        auth = _bearer(signed_in)
        assert signed_in.headers["set-cookie"].startswith("gsm08_dev_session=")
        assert "; Secure" not in signed_in.headers["set-cookie"]
        browser.cookies.clear()
        assert browser.delete(SESSION, headers={**headers, **auth}).status_code == 204
        assert browser.get(ME, headers=auth).status_code == 401
        assert browser.get(ME, headers=_bearer(legacy)).status_code == 200
        monkeypatch.setattr(config, "app_env", "production")
        assert browser.post(SESSION, headers=headers).status_code == 403


def test_operator_promotion_requires_new_web_session_but_repeated_grant_does_not(client, mail, monkeypatch):
    _, outbox = mail
    monkeypatch.setattr(get_settings(), "gsm_web_session_origins", WEB["Origin"])
    with TestClient(app, base_url=WEB["Origin"]) as browser:
        def login_with_otp():
            sent = browser.post(REQUEST, json={"channel": "email", "email": "web-promote@example.test"})
            assert sent.status_code == 200
            return browser.post(VERIFY, headers=WEB,
                                json={"challenge_id": sent.json()["data"]["challenge_id"], "code": outbox[-1][1]})

        original = login_with_otp()
        bearer = _bearer(original)
        user_id = UUID(original.json()["data"]["user"]["user_id"])
        grant_operator(user_id)
        assert browser.get(ME, headers=bearer).status_code == 401
        assert browser.post(SESSION, headers=WEB).status_code == 401
        clear_cooldown(mail[0])
        promoted = login_with_otp()
        assert promoted.json()["data"]["user"]["role"] == "OPERATOR"
        assert "Max-Age=43200;" in promoted.headers["set-cookie"]
        grant_operator(user_id)
        assert browser.get(ME, headers=_bearer(promoted)).status_code == 200
        assert browser.post(SESSION, headers=WEB).status_code == 200


def test_production_sms_requires_opt_in_recaptcha_and_quota(client, monkeypatch):
    config = get_settings()
    for name, value in {
        "app_env": "production", "gsm_phone_auth_mode": "FIREBASE", "gsm_firebase_project_id": "gsm-pilot-fixture",
        "gsm_firebase_web_api_key": SecretStr("synthetic-fixture"), "gsm_sms_daily_limit": 1,
        "gsm_production_sms_enabled": False,
    }.items():
        monkeypatch.setattr(config, name, value)
    requests = []

    def provider(_issuer, method, payload):
        requests.append(method)
        assert "recaptchaToken" in payload
        return {"sessionInfo": "synthetic-firebase-session"}

    monkeypatch.setattr(phone_auth, "_call", provider)
    body = {"phone_number": "0900000000"}
    assert client.get("/ready").json()["capabilities"]["phone_auth_mode"] == "DISABLED"
    assert client.post(REQUEST, json=body).json()["error"]["code"] == "SMS_NOT_ENABLED"
    assert client.post(VERIFY, json={"challenge_id": str(uuid4()), "code": "000000"}).status_code == 403
    assert not requests
    monkeypatch.setattr(config, "gsm_production_sms_enabled", True)
    assert client.get("/ready").json()["capabilities"]["phone_auth_mode"] == "FIREBASE"
    assert client.post(REQUEST, json=body).json()["error"]["code"] == "APP_VERIFICATION_REQUIRED"
    assert client.post(REQUEST, json={**body, "recaptcha_token": "fixture"}).status_code == 200
    assert client.post(REQUEST, json={"phone_number": "0900000001", "recaptcha_token": "fixture"}).json()["error"]["code"] == "SMS_BUDGET_REACHED"
    assert requests == ["sendVerificationCode"]
    monkeypatch.setattr(config, "gsm_phone_auth_mode", "EMULATOR")
    assert client.post(REQUEST, json=body).status_code == 403


def _test_certificate(directory):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GSM test loopback")])
    now = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), critical=False)
            .sign(key, hashes.SHA256()))
    key_file, cert_file = directory / "loopback.key", directory / "loopback.crt"
    key_file.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    spki = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return cert_file, key_file, base64.b64encode(hashlib.sha256(spki).digest()).decode()


def _wait(url, context, process=None):
    for _ in range(35):
        try:
            with urlopen(url, context=context, timeout=1) as response:
                assert response.status == 200
                return
        except OSError:
            if process and process.poll() is not None:
                pytest.fail("Vite exited before readiness")
            time.sleep(0.5)
    pytest.fail("Web session harness did not become ready")


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_browser_session_lifecycle(client, mail, monkeypatch, tmp_path, scheme):
    if os.getenv("GSM_TEST_WEB_SESSION_BROWSER") != "1":
        pytest.skip("Enable the local Chromium session test with GSM_TEST_WEB_SESSION_BROWSER=1")
    cache, outbox = mail
    def address(role):
        return f"web-{role}@example.test"

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as web_listener:
        web_listener.bind(("127.0.0.1", 0))
        web_port = web_listener.getsockname()[1]
    api, origin = f"{scheme}://127.0.0.1:{port}", f"{scheme}://127.0.0.1:{web_port}"
    config = get_settings()
    monkeypatch.setattr(config, "app_env", "production" if scheme == "https" else "test")
    monkeypatch.setattr(config, "vite_cloudinary_cloud_name", "gsm-profile-test")
    monkeypatch.setattr(config, "gsm_web_session_origins", origin)
    monkeypatch.setattr(config, "gsm_web_session_allow_http_loopback", True)
    monkeypatch.setattr(config, "gsm_phone_auth_mode", "DISABLED")
    with connect() as db:
        db.execute("INSERT INTO users (id,email_otp_address,display_name,role) VALUES (%s,%s,'Test operator','OPERATOR')",
                   (uuid4(), address("operator")))

    test_app = FastAPI()
    test_app.include_router(router, prefix="/api/v1")
    install_openapi(test_app, "/api/v1")
    test_app.add_api_route("/ready", ready, methods=["GET"])
    profile_missing = False

    @test_app.middleware("http")
    async def simulate_old_profile(request, call_next):
        if profile_missing and request.method == "GET" and request.url.path == "/api/v1/auth/profile":
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        return await call_next(request)

    test_app.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["*"], allow_headers=["*"], allow_credentials=True)

    @test_app.get("/fixture/code/{case}")
    def code(case: str):
        otp = next((otp for mailbox, otp in reversed(outbox) if mailbox == address(case)), None)
        return JSONResponse(otp, status_code=200 if otp else 404, headers={"Cache-Control": "no-store"})

    @test_app.post("/fixture/{action}/{case}")
    def state(action: str, case: str):
        nonlocal profile_missing
        if action in {"profile-missing", "profile-restored"} and case == "customer":
            profile_missing = action == "profile-missing"
            return Response(status_code=204)
        if action == "clear-cooldown" and case == "customer":
            clear_cooldown(cache)
            return Response(status_code=204)
        with connect() as db:
            if action == "expire":
                db.execute("UPDATE web_sessions SET expires_at=now()-interval '1 second' WHERE user_id=(SELECT id FROM users WHERE email_otp_address=%s)", (address(case),))
            elif action == "demote":
                db.execute("UPDATE users SET role='CUSTOMER' WHERE email_otp_address=%s", (address(case),))
            elif action in {"disable", "enable"}:
                db.execute("UPDATE users SET status=%s WHERE email_otp_address=%s",
                           ("DISABLED" if action == "disable" else "ACTIVE", address(case)))
            else:
                return Response(status_code=400)
        return Response(status_code=204)

    frontend = Path(__file__).resolve().parents[2] / "frontend"
    vite_config_path = None
    context, pin, tls = None, "", {}
    if scheme == "https":
        cert, key, pin = _test_certificate(tmp_path)
        context = ssl.create_default_context(cafile=cert)
        tls = {"ssl_certfile": str(cert), "ssl_keyfile": str(key)}
        vite_config = tmp_path / "vite-gsm-auth.mjs"
        vite_config.write_text(
            f"import {{ readFileSync }} from 'node:fs';\nimport base from {json.dumps((frontend / 'vite.config.ts').as_posix())};\n"
            f"const localProxy = {{target: {json.dumps(api)}, secure: false}};\n"
            f"export default {{...base, server: {{...base.server, https: {{cert: readFileSync({json.dumps(cert.as_posix())}),"
            f" key: readFileSync({json.dumps(key.as_posix())})}}, "
            "proxy: {'/api/v1': localProxy, '/ready': localProxy, '/openapi.json': localProxy}}};\n", encoding="utf8",
        )
        vite_config_path = vite_config.as_posix()
    vite = ["node", "--input-type=module", "-e",
            "import { createServer } from 'vite';"
            "const server = await createServer({configFile: process.env.GSM_TEST_VITE_CONFIG || undefined,"
            "logLevel: 'silent', server: {host: '127.0.0.1', port: Number(process.env.GSM_TEST_VITE_PORT), strictPort: true}});"
            "await server.listen(); console.log('gsm-test-vite-ready');"]
    server = uvicorn.Server(uvicorn.Config(test_app, host="127.0.0.1", port=port, access_log=False, log_level="warning", **tls))
    worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    worker.start()
    try:
        _wait(api + "/ready", context)
        env = {**os.environ, "VITE_API_BASE_URL": api, "VITE_GSM_WEB_SESSION": "1", "VITE_VIETMAP_TILEMAP_KEY": "",
               "VITE_CLOUDINARY_CLOUD_NAME": "gsm-profile-test", "VITE_CLOUDINARY_UPLOAD_PRESET": "profile-test",
               "VITE_CLOUDINARY_FOLDER": "profiles",
               "GSM_TEST_WEB_UI": origin, "GSM_TEST_WEB_API": api, "GSM_TEST_WEB_PIN": pin,
               "GSM_TEST_VITE_CONFIG": vite_config_path or "", "GSM_TEST_VITE_PORT": str(web_port)}
        with (tmp_path / "vite-started.log").open("w+", encoding="utf8") as startup, subprocess.Popen(
            vite, cwd=frontend, env=env, stdout=startup, stderr=subprocess.DEVNULL,
        ) as process:
            try:
                for _ in range(80):
                    startup.seek(0)
                    if "gsm-test-vite-ready" in startup.read():
                        break
                    if process.poll() is not None:
                        pytest.fail("The current Vite process exited before binding its loopback port")
                    time.sleep(0.25)
                else:
                    pytest.fail("The current Vite process did not report startup")
                _wait(origin + "/login", context, process)
                if scheme == "https":
                    monkeypatch.setenv("SSL_CERT_FILE", str(cert))
                    assert https_boundary(origin)
                result = subprocess.run(["node", "tests/live/real-web-session-check.mjs"], cwd=frontend, env=env,
                                        capture_output=True, text=True, encoding="utf8", timeout=85, check=False)
                assert result.returncode == 0, result.stderr
                print(f"Chromium {scheme.upper()} Vite {web_port}, FastAPI {port}: {result.stdout.strip()}")
            finally:
                process.terminate()
    finally:
        server.should_exit = True
        worker.join(timeout=10)
        listener.close()
