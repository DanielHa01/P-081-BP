"""Verify phone sign-in and the voice agent boundary on isolated PostgreSQL schemas."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import jwt
import pytest

from src.config import get_settings
from src.gsm import phone_auth
from src.gsm.agent_tools import tools_for_turn
from src.gsm.auth import GsmError, unauthorized
from src.gsm.db import connect, grant_operator
from tests.test_api.test_gsm_maps_postgres import maps as maps_fixture
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, create_call, login, post
from tests.test_api.test_gsm_postgres import client as postgres_client

client = postgres_client
maps = maps_fixture
REQUEST = "/api/v1/auth/otp/request"
VERIFY = "/api/v1/auth/otp/verify"
PHONE = "+84900000000"


@pytest.fixture
def sms(client, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "gsm_phone_auth_mode", "EMULATOR")
    monkeypatch.setattr(cfg, "gsm_firebase_project_id", "demo-gsm08")
    number_by_session = {}

    def fake_call(issuer, method, payload):
        assert issuer == "emulator:demo-gsm08"
        if method == "sendVerificationCode":
            session = str(uuid4())
            number_by_session[session] = payload["phoneNumber"]
            return {"sessionInfo": session}
        if payload["code"] != "012345":
            raise unauthorized()
        number = number_by_session[payload["sessionInfo"]]
        uid = "synthetic-" + number[-2:]
        claims = {
            "sub": uid,
            "phone_number": number,
            "aud": "demo-gsm08",
            "iss": "https://securetoken.google.com/demo-gsm08",
            "firebase": {"sign_in_provider": "phone"},
        }
        return {
            "localId": uid,
            "idToken": jwt.encode(claims, "synthetic-phone-signature-fixture-only", algorithm="HS256"),
        }

    monkeypatch.setattr(phone_auth, "_call", fake_call)


def test_phone_otp_one_time_role_and_ownership(client, sms):
    response = client.post(REQUEST, json={"phone_number": PHONE})
    assert response.status_code == 200
    challenge = response.json()["data"]
    assert set(challenge) == {"challenge_id", "resend_after_s", "expires_at"}
    assert client.post(REQUEST, json={"phone_number": "0" + PHONE[3:]}).status_code == 429
    body = {"challenge_id": challenge["challenge_id"], "code": "012345"}
    assert client.post(VERIFY, json={**body, "role": "OPERATOR"}).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(VERIFY, json=body), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 401]
    session = next(r for r in responses if r.status_code == 200).json()["data"]
    auth = {"Authorization": "Bearer " + session["access_token"]}
    assert client.get("/api/v1/auth/me", headers=auth).json()["data"]["role"] == "CUSTOMER"
    assert client.get("/api/v1/operator/handoffs", headers=auth).status_code == 403
    with connect() as db:
        db.execute(
            "UPDATE phone_otp_challenges SET created_at=now()-interval '2 min' WHERE id=%s",
            (challenge["challenge_id"],),
        )
    grant_operator(UUID(session["user"]["user_id"]))
    fresh = client.post(REQUEST, json={"phone_number": PHONE}).json()["data"]["challenge_id"]
    again = client.post(VERIFY, json={**body, "challenge_id": fresh}).json()["data"]["user"]
    assert again["user_id"] == session["user"]["user_id"] and again["role"] == "OPERATOR"


def test_otp_attempts_expiry_and_default_sms_budget(client, sms, monkeypatch):
    def challenge(number):
        return client.post(REQUEST, json={"phone_number": number}).json()["data"]["challenge_id"]

    token = challenge("+84900000001")
    for _ in range(5):
        assert client.post(VERIFY, json={"challenge_id": token, "code": "654321"}).status_code == 401
    assert client.post(VERIFY, json={"challenge_id": token, "code": "012345"}).status_code == 401
    token = challenge("+84900000002")
    with connect() as db:
        db.execute("UPDATE phone_otp_challenges SET expires_at=now() WHERE id=%s", (token,))
    assert client.post(VERIFY, json={"challenge_id": token, "code": "012345"}).status_code == 401
    cfg = get_settings()
    monkeypatch.setattr(cfg, "app_env", "production")
    assert client.post(REQUEST, json={"phone_number": PHONE}).json()["error"]["code"] == "SMS_NOT_ENABLED"
    assert (
        client.post("/api/v1/auth/login", json={"email": "seed@example.test", "password": "seed-example"}).status_code
        == 403
    )
    from pydantic import SecretStr

    monkeypatch.setattr(cfg, "gsm_phone_auth_mode", "FIREBASE")
    monkeypatch.setattr(cfg, "gsm_firebase_web_api_key", SecretStr("test-only"))
    monkeypatch.setattr(cfg, "gsm_sms_daily_limit", 0)
    response = client.post(REQUEST, json={"phone_number": PHONE, "recaptcha_token": "test-only"})
    assert response.status_code == 403 and response.json()["error"]["code"] == "SMS_NOT_ENABLED"
    monkeypatch.setattr(cfg, "app_env", "development")
    response = client.post(REQUEST, json={"channel": "phone", "phone_number": PHONE, "recaptcha_token": "test-only"})
    assert response.status_code == 429 and response.json()["error"]["code"] == "SMS_BUDGET_REACHED"


def test_otp_resend_revokes_old_challenge_and_disabled_user(client, sms):
    def request():
        res = client.post(REQUEST, json={"phone_number": "+84900000003"})
        assert res.status_code == 200
        return res.json()["data"]["challenge_id"]

    def unlock(challenge):
        with connect() as db:
            db.execute("UPDATE phone_otp_challenges SET created_at=now()-interval '2 min' WHERE id=%s", (challenge,))

    def verify(challenge):
        return client.post(VERIFY, json={"challenge_id": challenge, "code": "012345"})

    first = request()
    unlock(first)
    second = request()
    assert verify(first).status_code == 401
    session = verify(second).json()["data"]
    with connect() as db:
        db.execute("UPDATE users SET status='DISABLED' WHERE id=%s", (session["user"]["user_id"],))
    unlock(second)
    assert verify(request()).status_code == 401
    auth = {"Authorization": "Bearer " + session["access_token"]}
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401


def test_bound_agent_quote_then_consent_and_history(client, maps, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "gsm_manual_input_policy", "VOICE_FIRST")
    auth = login(client, CUSTOMER)
    customer = UUID(client.get("/api/v1/auth/me", headers=auth).json()["data"]["user_id"])
    call = UUID(create_call(client, auth, "LIVE"))

    def bind(cid, who=customer, epoch=0):
        return {
            t.name: t for t in tools_for_turn(customer_id=who, call_id=cid, audio_epoch=epoch, final_turn_id=uuid4())
        }

    tools = bind(call)
    assert set(tools) == {
        "read_call",
        "search_address",
        "set_booking_for",
        "quote_ride",
        "prepare_summary",
        "lookup_bookings",
        "rebook_ride",
        "request_operator",
    }
    assert tools["read_call"].invoke({})["state_snapshot"]["fallback"]["manual_input_allowed"] is False
    ctx = tools["set_booking_for"].invoke({"booking_for": "OTHER", "expected_context_revision": 0})["data"]
    rev = ctx["context_revision"]
    pair = {}
    for slot in ("PICKUP", "DROPOFF"):
        args = {"slot": slot, "query": "synthetic public place", "expected_context_revision": rev}
        d = tools["search_address"].invoke(args)["data"]
        assert tools["search_address"].invoke(args)["data"] == d
        rev = d["context_revision"]
        pair[slot.lower() + "_candidate_id"] = d["candidates"][0]["candidate_id"]
    # The host supplies verified playback and final-turn evidence. No model tool can mint either.
    from src.gsm.state import digest
    from src.gsm.voice import record_audio_presentation, record_final_confirmation

    def proof(binding):
        with connect() as db:
            actor = db.execute("SELECT * FROM users WHERE id=%s", (customer,)).fetchone()
            pres = record_audio_presentation(db, actor, call, rev, 0, uuid4(), binding)
            final = record_final_confirmation(db, actor, call, rev, 0, uuid4(), "CONFIRM", pres)
        return {
            "call_session_id": str(call),
            "expected_context_revision": rev,
            "audio_epoch": 0,
            "presentation_event_id": str(pres),
            "customer_final_event_id": str(final),
        }

    service = {"X-Voice-Service-Token": cfg.gsm_voice_service_secret.get_secret_value()}
    route = post(
        client,
        "/internal/voice/route-confirmations",
        service,
        {**pair, **proof({"purpose": "ROUTE", **pair, "summary_hash": digest(pair)})},
    )
    assert route.status_code == 200
    rev = route.json()["data"]["context_revision"]
    q = tools["quote_ride"].invoke({"expected_context_revision": rev})["data"]
    assert {o["vehicle_category"] for o in q["options"]} == {"CAR", "MOTORBIKE"}
    assert tools["lookup_bookings"].invoke({})["items"] == []
    option = next(o for o in q["options"] if o["vehicle_category"] == "MOTORBIKE")
    cf = tools["prepare_summary"].invoke(
        {"quote_id": q["quote_id"], "selected_option_id": option["option_id"], "expected_context_revision": rev}
    )["data"]
    key = cf["confirmation_request_id"]
    body = {
        "confirmation_request_id": key,
        **proof({"purpose": "BOOKING", "confirmation_request_id": key, "summary_hash": cf["summary_hash"]}),
    }
    missing_receipt = post(
        client, "/internal/voice/booking-confirmations", service,
        {**body, "presentation_event_id": str(uuid4())}, key,
    )
    assert missing_receipt.status_code == 409
    assert missing_receipt.json()["error"]["code"] == "CONSENT_PROOF_REQUIRED"
    assert tools["lookup_bookings"].invoke({})["items"] == []
    booking = post(client, "/internal/voice/booking-confirmations", service, body, key)
    assert booking.status_code == 201
    b = booking.json()["data"]
    assert b["status"] == "CONFIRMED"
    assert (
        tools["lookup_bookings"].invoke({"booking_code": b["booking_code"].lower()})["items"][0]["booking_id"]
        == b["booking_id"]
    )
    fresh = UUID(create_call(client, auth, "LIVE"))
    new_tools = bind(fresh)
    draft = new_tools["rebook_ride"].invoke({"booking_id": b["booking_id"], "expected_context_revision": 0})["data"]
    assert draft["state_snapshot"]["route"]["confirmed"] is False
    new_tools["request_operator"].invoke(
        {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": draft["context_revision"]}
    )
    with pytest.raises(GsmError):
        new_tools["read_call"].invoke({})
    operator = login(client, OPERATOR)
    operator_id = UUID(client.get("/api/v1/auth/me", headers=operator).json()["data"]["user_id"])
    with pytest.raises(GsmError):
        bind(call, operator_id)["lookup_bookings"].invoke({})


def test_explicit_transcript_request_creates_waiting_handoff(client):
    from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
    from src.services.voice_booking.gsm_backend import GsmVoiceBackend

    auth = login(client, CUSTOMER)
    customer = UUID(client.get("/api/v1/auth/me", headers=auth).json()["data"]["user_id"])
    call = UUID(create_call(client, auth, "LIVE"))
    graph = VoiceBookingGraph(lambda text, context: {"intent": "HANDOFF", "evidence": text}, GsmVoiceBackend())
    reply = graph.run(FinalTurn(customer, call, 0, uuid4(), "Cho tôi gặp tổng đài viên."))
    assert reply.handoff and reply.text == ""
    events = client.get(f"/api/v1/calls/{call}/events", headers=auth).json()["data"]["events"]
    event, = [e for e in events if e["event_type"] == "server.handoff.updated"]
    assert event["payload"]["status"] == "WAITING"
    assert any(e["event_type"] == "server.state.updated" and e["seq"] > event["seq"] for e in events)
    handoff = event["payload"]["handoff_id"]
    ticket = client.get(f"/api/v1/handoffs/{handoff}", headers=auth).json()["data"]
    assert ticket["call_session_id"] == str(call)
    assert ticket["reason_code"] == "CUSTOMER_REQUEST" and ticket["status"] == "WAITING"
    after = client.get(f"/api/v1/calls/{call}", headers=auth).json()["data"]
    assert after["status"] == "WAITING_HUMAN" and after["audio_epoch"] == 1


def test_transcript_graph_checks_audio_proof_and_books_once(client, maps, monkeypatch):
    from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
    from src.services.voice_booking.gsm_backend import GsmVoiceBackend

    monkeypatch.setattr(get_settings(), "gsm_manual_input_policy", "VOICE_FIRST")
    auth = login(client, CUSTOMER)
    customer = UUID(client.get("/api/v1/auth/me", headers=auth).json()["data"]["user_id"])
    call = UUID(create_call(client, auth, "LIVE"))
    fare_only = "Tôi chỉ thấy giá đó hợp lý."
    decisions = {
        "Hồ Gươm đến Ga Hà Nội": {"intent": "BOOK", "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"},
        "đúng rồi": {"action": "CONFIRM"},
        "chọn xe máy": {},
        "vâng": {},
        fare_only: {},
    }

    def interpret(text, context):
        affirm = context["waiting_for"] == "BOOKING" and text in {"đúng rồi", "vâng", fare_only}
        select = text == "chọn xe máy"
        return {
            **decisions[text], "evidence": text,
            "booking_consent": {"act": "AFFIRM" if affirm else "NONE", "target": "BOOKING_OFFER" if affirm else None,
                                "evidence": text if affirm else None},
            "vehicle_update": {"operation": "SET" if select else "KEEP", "category": "MOTORBIKE" if select else None,
                               "option_id": None, "evidence": text if select else None},
        }

    verified_questions = []

    def verify_consent(text, context):
        verified_questions.append((text, context["presented_question"]))
        return "DENY" if text == fare_only else "AUTHORIZE"

    graph = VoiceBookingGraph(interpret, GsmVoiceBackend(), verify_booking_consent=verify_consent)

    def run(text):
        turn = FinalTurn(customer, call, 0, uuid4(), text)
        return turn, graph.run(turn)

    turn, route = run("Hồ Gươm đến Ga Hà Nội")
    assert route.presentation.binding["purpose"] == "ROUTE"
    assert graph.playback_finished(turn, uuid4(), route.presentation)
    _, quote = run("đúng rồi")
    assert quote.clarification == "vehicle" and "ba mươi nghìn" in quote.text
    assert {kind for kind, *_ in maps} == {"SEARCH", "PLACE", "DRIVE", "TWO_WHEELER"}
    first, summary = run("chọn xe máy")
    assert summary.presentation.binding["purpose"] == "BOOKING"
    assert "Bác đi xe máy" in summary.text
    assert "ba mươi nghìn đồng" in summary.text and "tổng cước" in summary.text
    assert "MOTORBIKE" not in summary.text and "PROJECT_DEMO" not in summary.text
    second, repeat = run("đúng rồi")
    assert repeat.presentation == summary.presentation
    assert not graph.playback_finished(first, uuid4(), summary.presentation)
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0
    assert graph.playback_finished(second, uuid4(), repeat.presentation)
    false_affirm, denied = run(fare_only)
    assert denied.presentation.binding == summary.presentation.binding
    assert denied.presentation.revision == summary.presentation.revision
    assert denied.presentation.question != summary.presentation.question
    assert denied.text.endswith(denied.presentation.question)
    assert not graph.playback_finished(second, uuid4(), repeat.presentation)
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0
    assert graph.playback_finished(false_affirm, uuid4(), denied.presentation)
    last, booked = run("vâng")
    assert graph.run(last) is None
    assert verified_questions == [(fare_only, repeat.presentation.question), ("vâng", denied.presentation.question)]
    with connect() as db:
        rows = db.execute(
            """SELECT b.id, b.booking_code, b.status, o.route_metrics->>'provider' AS provider
                 FROM bookings b JOIN quote_options o ON o.id=b.selected_option_id""",
        ).fetchall()
        assert len(rows) == 1 and rows[0]["status"] == "CONFIRMED"
        assert rows[0]["provider"] == "VIETMAP"
        assert "Mã chuyến đang hiện trên màn hình" in booked.text
        assert booked.completed_booking_id == str(rows[0]["id"])
        assert db.execute(
            "SELECT count(*) AS n FROM call_events WHERE event_type = 'internal.presentation.completed'",
        ).fetchone()["n"] == 3
