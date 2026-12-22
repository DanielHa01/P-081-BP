"""Run against an expendable PostgreSQL server via GSM_TEST_DATABASE_URL."""

import asyncio
import csv
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from types import SimpleNamespace
from urllib.parse import quote
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from psycopg import sql
from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm import providers
from src.gsm.api import CONTRACT
from src.gsm.auth import GsmError, now
from src.gsm.bookings import decline_confirmation, get_booking
from src.gsm.db import connect, migrate, seed, seed_pilot_catalog
from src.gsm.dispatch import dispatch_one
from src.gsm.fleet import allocate, candidate
from src.gsm.fleet_import import import_snapshot
from src.gsm.state import digest, get_call
from src.gsm.voice import record_audio_presentation, record_final_confirmation
from src.main import app
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.gsm_turns import FinalTurn

CUSTOMER = "customer@example.test"
OPERATOR = "operator@example.test"
PASSWORD = str(uuid4())


@pytest.fixture
def client():
    url = os.getenv("GSM_TEST_DATABASE_URL")
    if not url:
        if os.getenv("GSM_REQUIRE_POSTGRES_TESTS") == "1":
            pytest.fail("GSM_TEST_DATABASE_URL is required by this test job")
        pytest.skip("GSM_TEST_DATABASE_URL is required for PostgreSQL transaction tests")
    namespace = "test_gsm_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
        try:
            with pytest.MonkeyPatch.context() as patch:
                separator = "&" if "?" in url else "?"
                patch.setenv("DATABASE_URL", url + separator + "options=" + quote(f"-csearch_path={namespace}"))
                patch.setenv("APP_ENV", "test")
                patch.setenv("SMTP_HOST", "")
                patch.setenv("OTP_HMAC_SECRET", "")
                patch.setenv("REDIS_URL", "")
                patch.setenv("GSM_PRODUCTION_SMS_ENABLED", "false")
                patch.setenv("CORS_ORIGINS", "http://127.0.0.1:5173")
                patch.setenv("GSM_GEOCODER_URL", "")
                patch.setenv("GSM_ROUTER_URL", "")
                patch.setenv("GSM_MAP_PROVIDER", "NOMINATIM_OSRM")
                patch.setenv("GSM_SERVICE_REGION", "HANOI")
                patch.setenv("GSM_MANUAL_INPUT_POLICY", "VOICE_FIRST")
                patch.setenv("GSM_VOICE_WS_URL", "")
                patch.setenv("GSM_ENABLE_MOCK", "true")
                patch.setenv("GSM_JWT_SECRET", str(uuid4()))
                patch.setenv("GSM_VOICE_SERVICE_SECRET", str(uuid4()))
                patch.setenv("GSM_VOICE_SERVICE_IPS", namespace)
                for role, email in [("CUSTOMER", CUSTOMER), ("OPERATOR", OPERATOR)]:
                    patch.setenv(f"GSM_SEED_{role}_EMAIL", email)
                    patch.setenv(f"GSM_SEED_{role}_PASSWORD", PASSWORD)
                get_settings.cache_clear()
                try:
                    migrate()
                    migrate()
                    seed()
                    seed()
                    with connect() as db:
                        assert db.execute("SELECT count(*) AS n FROM users").fetchone()["n"] == 2
                        # ECO demo + car/bike tiers, plus CAR5 and CAR7 demo tiers.
                        assert db.execute("SELECT count(*) AS n FROM pricing_policies").fetchone()["n"] == 5
                    with TestClient(app, client=(namespace, 50000)) as test_client:
                        yield test_client
                finally:
                    get_settings.cache_clear()
        finally:
            connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))


def validate(response, path, method="post"):
    spec = CONTRACT["paths"][path][method]["responses"][str(response.status_code)]
    if "$ref" in spec:
        spec = CONTRACT["components"]["responses"][spec["$ref"].split("/")[-1]]
    schema = spec["content"]["application/json"]["schema"]
    Draft202012Validator(
        {**schema, "components": CONTRACT["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    ).validate(response.json())
    return response.json()


def login(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + validate(response, "/auth/login")["data"]["access_token"]}


def post(client, path, auth, body=None, key=None):
    return client.post("/api/v1" + path, headers={**auth, "Idempotency-Key": key or str(uuid4())}, json=body)


def create_call(client, auth, mode="MOCK"):
    response = post(client, "/calls", auth, {"voice_mode": mode, "locale": "vi-VN"})
    assert response.status_code == 201, response.text
    return validate(response, "/calls")["data"]["call_session_id"]


def test_account_profile_owns_identity_and_persists_edits(client, monkeypatch):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    path = "/api/v1/auth/profile"
    monkeypatch.setattr(get_settings(), "vite_cloudinary_cloud_name", "gsm-profile-test")
    avatar = "https://res.cloudinary.com/gsm-profile-test/image/upload/v123/gsm-08/avatars/qa.webp"
    assert client.get(path).status_code == 401
    first = client.get(path, headers=customer)
    assert first.headers["Cache-Control"] == "no-store"
    initial = validate(first, "/auth/profile", "get")["data"]
    assert initial["email"] == CUSTOMER and initial["booked_trip_count"] == 0
    operator_profile = client.get(path, headers=operator).json()["data"]
    assert operator_profile["email"] == OPERATOR and operator_profile["booked_trip_count"] is None
    for changes in ({}, {"role": "OPERATOR"}, {"email": "other@example.test"}, {"user_id": operator_profile["user"]["user_id"]},
                    {"display_name": "   "}, {"avatar_url": "https://example.test/a.png"},
                    {"avatar_url": avatar.replace("gsm-profile-test", "other")}, {"avatar_url": avatar.replace("qa.webp", "%2e%2e/test.webp")}):
        assert client.patch(path, headers=customer, json=changes).status_code == 422
    saved = client.patch(path, headers=customer, json={"avatar_url": avatar})
    assert validate(saved, "/auth/profile", "patch")["data"]["user"]["avatar_url"] == avatar
    edited = client.patch(path, headers=customer, json={"display_name": "  Minh An  "}).json()["data"]
    assert edited["user"] == {**initial["user"], "display_name": "Minh An", "avatar_url": avatar}
    new_login = login(client, CUSTOMER)
    assert client.get(path, headers=new_login).json()["data"] == edited
    assert client.get("/api/v1/auth/me", headers=new_login).json()["data"] == edited["user"]
    assert client.get(path, headers=operator).json()["data"] == operator_profile


def build_confirmation(client, customer, *, confirmation_key=None, option_index=0):
    call = create_call(client, customer)
    route = {}
    for revision, (slot, query) in enumerate([("PICKUP", "ho guom"), ("DROPOFF", "ga ha noi")]):
        result = post(
            client,
            f"/calls/{call}/address-candidates",
            customer,
            {"slot": slot, "query": query, "expected_context_revision": revision},
        )
        assert result.status_code == 200, result.text
        data = validate(result, "/calls/{call_id}/address-candidates")["data"]
        route[slot.lower() + "_candidate_id"] = data["candidates"][0]["candidate_id"]
    confirmed = post(client, f"/calls/{call}/route-confirmations", customer, {**route, "expected_context_revision": 2})
    assert confirmed.status_code == 200, confirmed.text
    revision = validate(confirmed, "/calls/{call_id}/route-confirmations")["data"]["context_revision"]
    return call, revision, offer(client, customer, call, revision, confirmation_key=confirmation_key, option_index=option_index)


def test_production_livekit_join_enforces_owner_and_pins_transport(client, monkeypatch):
    from src.gsm import livekit_sessions
    from src.gsm.livekit_api import WorkerScope, worker_state

    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    rtc_call, ws_call = create_call(client, customer, "LIVE"), create_call(client, customer, "LIVE")
    settings = get_settings()
    secret = str(uuid4())
    for key, value in {
        'app_env': 'production', 'gsm_livekit_enabled': True, 'gsm_livekit_api_key': 'fixture',
        'gsm_livekit_api_secret': type(settings.gsm_livekit_api_secret)(secret),
        'gsm_livekit_url': 'wss://voice.example.test/', 'gsm_livekit_api_url': 'http://livekit:7880',
        'gsm_web_session_origins': 'https://voice.example.test',
        'gsm_voice_ws_url': 'wss://voice.example.test/api/v1/voice-stream',
    }.items():
        monkeypatch.setattr(settings, key, value)
    dispatches = []

    def dispatch(owner):
        dispatches.append(owner['owner_id'])
        return 'fixture-dispatch'

    monkeypatch.setattr(livekit_sessions, 'media_port', lambda: SimpleNamespace(dispatch=dispatch))
    session_id = uuid4()
    body = dict(request_id=str(session_id), expected_context_revision=0, expected_audio_epoch=0)
    rtc_join = f'/api/v1/calls/{rtc_call}/livekit/join'
    assert client.post(rtc_join, json=body).status_code == 401
    assert client.post(rtc_join, json=body, headers=operator).status_code == 403

    join = client.post(rtc_join, json=body, headers=customer)
    assert join.status_code == 200, join.text
    state = join.json()['data']
    assert state['server_url'] == 'wss://voice.example.test/'
    assert state['consent_enabled'] and state['audio_epoch'] == 1
    claims = jwt.decode(state['participant_token'], secret, algorithms=['HS256'])
    assert claims['video']['room'] == state['room_name']
    assert claims['video']['canPublishSources'] == ['microphone']
    assert not claims['video']['canPublishData']
    assert client.post(rtc_join, json=body, headers=customer).status_code == 200
    assert dispatches == [session_id]

    scope = WorkerScope(session_id=session_id, room_name=state['room_name'],
                        dispatch_id=state['dispatch_id'], participant_identity=state['participant_identity'])
    snapshot, _ = worker_state(UUID(rtc_call), scope)
    assert snapshot['native_graph'] and snapshot['consent_enabled'] and 'baseline_mode' not in snapshot
    with pytest.raises(GsmError):
        worker_state(UUID(rtc_call), scope.model_copy(update={'dispatch_id': 'other-dispatch'}))

    assert post(client, f'/calls/{rtc_call}/stream-tickets', customer).status_code == 409
    ticket = post(client, f'/calls/{ws_call}/stream-tickets', customer)
    assert ticket.status_code in (200, 201), ticket.text
    assert client.post(f'/api/v1/calls/{ws_call}/livekit/join', json={
        **body, 'request_id': str(uuid4()),
    }, headers=customer).status_code == 409


@pytest.mark.parametrize("production", [False, True], ids=["qa", "production"])
def test_native_rtc_booking_ack_and_single_postgres_receipt(client, monkeypatch, production):
    from src.gsm import livekit_sessions, voice
    from src.services.voice_booking.gsm_backend import GsmVoiceBackend
    from src.services.voice_booking.gsm_turns import FinalTurn, Presentation
    from src.services.voice_booking.native_dialogue import NativeDialogue, Readback

    customer = login(client, CUSTOMER)
    call, revision, confirmation = build_confirmation(client, customer)
    session_id, response_id, playback_id = uuid4(), uuid4(), uuid4()
    settings = get_settings()
    monkeypatch.setattr(settings, 'gsm_livekit_enabled', True)
    if production:
        monkeypatch.setattr(settings, 'app_env', 'production')
    else:
        for key, value in (('gsm_livekit_pipeline_qa', True), ('gsm_livekit_native_graph_qa', True),
                           ('gsm_livekit_consent_qa', True), ('gsm_livekit_baseline_mode', 'vietnote')):
            monkeypatch.setattr(settings, key, value)
    assert livekit_sessions.native_booking_enabled()
    with connect() as db:
        owner = db.execute('SELECT customer_id FROM call_sessions WHERE id=%s', (call,)).fetchone()['customer_id']
        db.execute("""INSERT INTO call_voice_owners(call_id,actor_id,transport,owner_id,generation,lease_expires_at,
                     worker_expires_at,room_name,dispatch_state) VALUES (%s,%s,'LIVEKIT',%s,1,now()+interval '45 seconds',
                     now()+interval '45 seconds','native-booking-test','READY')""", (call, owner, session_id))

    binding = {'purpose': 'BOOKING', 'confirmation_request_id': confirmation['confirmation_request_id'],
               'summary_hash': confirmation['summary_hash']}
    presentation = Presentation(revision, binding)
    turn = FinalTurn(owner, UUID(call), 0, uuid4(), 'Fixture chọn xe')
    backend = GsmVoiceBackend()
    receipts = []

    def playback_finished(scope, response, presented):
        receipts.append(backend.present(scope, response, presented))
        return True

    async def exercise_ack():
        packet = dict(response_id=str(response_id), playback_id=str(playback_id), audio_epoch=0,
                      context_revision=revision, confirmation_request_id=confirmation['confirmation_request_id'])
        state = dict(consent_enabled=True, interrupt_requested=False, audio_epoch=0, context_revision=revision)
        state['native_graph' if production else 'native_graph_qa'] = True
        dialogue = NativeDialogue(SimpleNamespace(playback_finished=playback_finished), UUID(call),
                                  SimpleNamespace(session_id=session_id), owner,
                                  lambda *_: (state, owner), booking_qa=True)
        dialogue.generation = 1
        dialogue.pending = Readback(response_id, turn, presentation, 0.0, packet=packet, generation=1)
        ack = SimpleNamespace(session_id=session_id, **packet, last_chunk_index=0)
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)
        assert receipts == []
        await dialogue.booking_drain(SimpleNamespace(response_id=response_id, frames=1))
        dialogue.pending.drained_at -= .03
        with pytest.raises(GsmError):
            await dialogue.booking_ack(uuid4(), ack)
        await dialogue.booking_ack(owner, ack)
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)

    asyncio.run(exercise_ack())
    receipt, = receipts
    final = FinalTurn(owner, UUID(call), 0, uuid4(), 'Đồng ý đặt chuyến')
    token = voice.native_route_session.set(session_id)
    try:
        booking = backend.confirm(final, presentation, receipt)
        assert backend.confirm(final, presentation, receipt) == booking
    finally:
        voice.native_route_session.reset(token)
    assert (booking['status'], booking['dispatch_mode'], booking['fare_vnd']) == (
        'CONFIRMED', 'SIMULATED', confirmation['amount_vnd'],
    )
    with connect() as db:
        record, = db.execute("SELECT * FROM bookings WHERE call_session_id=%s", (call,)).fetchall()
        command = db.execute('SELECT status FROM idempotency_records WHERE id=%s', (record['idempotency_record_id'],)).fetchone()
        assert command['status'] == 'SUCCEEDED'
        result = db.execute("SELECT payload_redacted FROM call_events WHERE id=%s", (receipt,)).fetchone()['payload_redacted']
        assert result['playback_source'] == 'NATIVE_RTC' and result['playback_id'] == str(playback_id)


def test_route_confirmation_reuses_saved_stop_without_candidate_id(client):
    customer = login(client, CUSTOMER)
    call = create_call(client, customer)
    path = f"/calls/{call}"
    pickup = post(client, path + "/address-candidates", customer, {
        "slot": "PICKUP", "query": "ho guom", "expected_context_revision": 0,
    }).json()["data"]["candidates"][0]
    draft = post(client, path + "/route-draft", customer, {
        "slot": "PICKUP", "candidate_id": pickup["candidate_id"], "expected_context_revision": 1,
    })
    assert draft.status_code == 200, draft.text
    destination = post(client, path + "/address-candidates", customer, {
        "slot": "DROPOFF", "query": "ga ha noi", "expected_context_revision": 2,
    }).json()["data"]["candidates"][0]
    endpoint = path + "/route-confirmations"
    assert post(client, endpoint, customer, {"expected_context_revision": 3}).status_code == 409
    body = {"dropoff_candidate_id": destination["candidate_id"], "expected_context_revision": 3}
    confirmed = post(client, endpoint, customer, body)
    assert confirmed.status_code == 200, confirmed.text
    route = validate(confirmed, "/calls/{call_id}/route-confirmations")["data"]["state_snapshot"]["route"]
    assert route["confirmed"] is True
    assert route["pickup"] == pickup["address"]
    assert route["dropoff"] == destination["address"]


def offer(client, actor, call, revision, *, confirmation_key=None, option_index=0):
    quote_response = post(client, f"/calls/{call}/quotes", actor, {"expected_context_revision": revision})
    assert quote_response.status_code == 201, quote_response.text
    quote_data = validate(quote_response, "/calls/{call_id}/quotes")["data"]
    confirmation = post(
        client,
        f"/calls/{call}/confirmation-requests",
        actor,
        {
            "quote_id": quote_data["quote_id"],
            "selected_option_id": quote_data["options"][option_index]["option_id"],
            "expected_context_revision": revision,
        },
        key=confirmation_key,
    )
    assert confirmation.status_code == 201, confirmation.text
    return validate(confirmation, "/calls/{call_id}/confirmation-requests")["data"]


def race(first, second):
    barrier = Barrier(2)

    def run(command):
        barrier.wait(timeout=5)
        return command()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, command) for command in (first, second)]
        return [future.result(timeout=20) for future in futures]


def handoff_for(client, customer, call, revision):
    response = post(
        client, f"/calls/{call}/handoffs", customer,
        {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": revision},
    )
    assert response.status_code == 201, response.text
    return "/operator/handoffs/" + response.json()["data"]["handoff_request_id"]


def test_operator_verbal_consent_books_for_customer_without_customer_confirmation(client, monkeypatch):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    other_email = "other-operator@example.test"
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,'Other','OPERATOR' FROM users WHERE email=%s""",
            (uuid4(), other_email, OPERATOR),
        )
    other = login(client, other_email)
    call = create_call(client, customer)
    support = handoff_for(client, customer, call, 0)
    route_path = support + "/route-confirmations"
    route_schema = "/operator/handoffs/{handoff_id}/route-confirmations"
    assert post(client, route_path, operator, {"expected_context_revision": 0, "verbal_consent": True}).status_code == 404
    assert post(client, support + "/claim", operator).status_code == 200
    revision, candidates = 0, {}
    for slot, query in (("PICKUP", "ho guom"), ("DROPOFF", "ga ha noi")):
        found = post(client, f"/calls/{call}/address-candidates", operator, {
            "slot": slot, "query": query, "expected_context_revision": revision,
        }).json()["data"]
        candidate = found["candidates"][0]["candidate_id"]
        candidates[slot.lower() + "_candidate_id"] = candidate
        drafted = post(client, f"/calls/{call}/route-draft", operator, {
            "slot": slot, "candidate_id": candidate, "expected_context_revision": found["context_revision"],
        })
        assert drafted.status_code == 200, drafted.text
        revision = drafted.json()["data"]["context_revision"]

    route_body = {"expected_context_revision": revision, "verbal_consent": True}
    assert post(client, route_path, customer, route_body).status_code == 403
    assert post(client, route_path, other, route_body).status_code == 404
    assert post(client, route_path, operator, {"expected_context_revision": revision}).status_code == 422
    assert post(client, route_path, operator, {**route_body, "verbal_consent": False}).status_code == 422
    assert post(client, route_path, operator, {**route_body, "expected_context_revision": revision - 1}).status_code == 409
    route_key = str(uuid4())
    operator_result, customer_result = race(
        lambda: post(client, route_path, operator, route_body, route_key),
        lambda: post(client, f"/calls/{call}/route-confirmations", customer, {
            **candidates, "expected_context_revision": revision,
        }),
    )
    assert operator_result.status_code == 200, operator_result.text
    assert customer_result.status_code == 409, customer_result.text
    route = validate(operator_result, route_schema)["data"]
    assert route["state_snapshot"]["route"]["confirmed"] is True
    assert post(client, route_path, operator, route_body, route_key).content == operator_result.content
    route_operation = client.get(f"/api/v1/operations/{route_key}?operation=CONFIRM_OPERATOR_ROUTE", headers=operator)
    assert validate(route_operation, "/operations/{idempotency_key}", "get")["data"]["resource_id"] == call
    revision = route["context_revision"]
    confirmation = offer(client, operator, call, revision)
    key = confirmation["confirmation_request_id"]
    booking_path = support + "/bookings"
    booking_schema = "/operator/handoffs/{handoff_id}/bookings"
    customer_body = {"confirmation_request_id": key, "expected_context_revision": revision}
    booking_body = {**customer_body, "verbal_consent": True}
    assert post(client, booking_path, customer, booking_body, key).status_code == 403
    assert post(client, booking_path, other, booking_body, key).status_code == 404
    assert post(client, booking_path, operator, booking_body).status_code == 422
    assert post(client, booking_path, operator, customer_body, key).status_code == 422
    assert post(client, booking_path, operator, {**booking_body, "expected_context_revision": revision - 1}, key).status_code == 409
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": confirmation["summary_hash"], "expected_context_revision": revision,
    }).status_code == 409
    voice_attempt = post(
        client, "/internal/voice/booking-confirmations",
        {"X-Voice-Service-Token": get_settings().gsm_voice_service_secret.get_secret_value()},
        {
            **customer_body, "call_session_id": call, "audio_epoch": route["audio_epoch"],
            "customer_final_event_id": str(uuid4()), "presentation_event_id": str(uuid4()),
        },
        key,
    )
    assert voice_attempt.status_code == 409 and voice_attempt.json()["error"]["code"] == "CALL_NOT_ACTIVE"

    different_call = create_call(client, customer)
    different_support = handoff_for(client, customer, different_call, 0)
    assert post(client, different_support + "/claim", operator).status_code == 200
    assert post(client, different_support + "/bookings", operator, booking_body, key).status_code == 404
    operator_result, customer_result = race(
        lambda: post(client, booking_path, operator, booking_body, key),
        lambda: post(client, "/bookings", customer, customer_body, key),
    )
    assert operator_result.status_code == 201, operator_result.text
    assert customer_result.status_code == 409, customer_result.text
    booking = validate(operator_result, booking_schema)["data"]
    replay_a, replay_b = race(
        lambda: post(client, booking_path, operator, booking_body, key),
        lambda: post(client, booking_path, operator, booking_body, key),
    )
    assert replay_a.content == replay_b.content == operator_result.content
    assert replay_a.headers["Idempotency-Replayed"] == replay_b.headers["Idempotency-Replayed"] == "true"
    assert client.get("/api/v1/auth/profile", headers=customer).json()["data"]["booked_trip_count"] == 1
    conflict = post(client, booking_path, operator, {**booking_body, "expected_context_revision": revision - 1}, key)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    booking_operation = f"/api/v1/operations/{key}?operation=CREATE_OPERATOR_BOOKING"
    assert client.get(booking_operation, headers=customer).status_code == 404
    receipt = client.get(booking_operation, headers=operator)
    assert validate(receipt, "/operations/{idempotency_key}", "get")["data"]["resource_id"] == booking["booking_id"]
    book_url = f"/api/v1/bookings/{booking['booking_id']}"
    assert {k: v for k, v in client.get(book_url, headers=operator).json()["data"].items()
            if k != "cancellation_checked_at"} == booking
    assert client.get(book_url, headers=other).status_code == 404
    assert booking["fare_vnd"] == confirmation["amount_vnd"] and booking["dispatch_mode"] == "SIMULATED"
    history = client.get("/api/v1/bookings?status=CONFIRMED", headers=customer)
    assert [trip for trip in history.json()["data"]["items"] if trip["call_session_id"] == call] == [booking]
    assert booking["dispatch_snapshot"]["vehicle_source"] == "SIMULATED_CATALOG"

    with connect() as db:
        evidence = db.execute(
            """SELECT v.*,e.event_type,e.payload_redacted,u.email AS operator_email,c.email AS customer_email
               FROM operator_verbal_consents v JOIN call_events e ON e.id=v.event_id
               JOIN users u ON u.id=v.operator_id JOIN users c ON c.id=v.customer_id
               WHERE v.call_session_id=%s ORDER BY e.seq""",
            (call,),
        ).fetchall()
        route_consent, booking_consent = evidence
        for consent in evidence:
            assert consent["operator_email"] == OPERATOR and consent["customer_email"] == CUSTOMER
            assert str(consent["handoff_id"]) == support.rsplit("/", 1)[1]
            assert consent["attested_at"] is not None
            assert consent["event_type"] == "internal.operator.verbal_consent"
            assert consent["payload_redacted"] == {
                "purpose": consent["purpose"], "summary_hash": consent["summary_hash"],
                "channel": "OPERATOR_VERBAL", "decision": "CONFIRM",
            }
        assert route_consent["purpose"] == "ROUTE"
        assert route_consent["summary_hash"] == digest(route_consent["route_snapshot"])
        assert route_consent["context_revision"] == revision
        assert route_consent["route_snapshot"]["pickup"] == booking["pickup"]
        assert booking_consent["purpose"] == "BOOKING" and booking_consent["context_revision"] == revision
        assert booking_consent["summary_hash"] == confirmation["summary_hash"]
        saved = db.execute("SELECT * FROM confirmation_requests WHERE id=%s", (key,)).fetchone()
        assert saved["confirmed_via"] == "OPERATOR_VERBAL" and saved["presented_event_id"] is None
        assert saved["confirmed_event_id"] == booking_consent["event_id"]
        assert db.execute(
            "SELECT event_type FROM call_events WHERE call_session_id=%s AND event_type LIKE 'internal.%%'",
            (call,),
        ).fetchall() == [{"event_type": "internal.operator.verbal_consent"}] * 2

    approach_url = book_url + "/pickup-approach"
    operator_view = validate(client.get(approach_url, headers=operator), "/bookings/{booking_id}/pickup-approach", "get")["data"]
    assert operator_view["location_source"] == "CATALOG_SNAPSHOT" and operator_view["vehicle_location"]
    assert client.get(approach_url, headers=other).status_code == 404
    started, resume = Event(), Event()
    original_route = providers.route

    def wait_for_resolution(*args):
        started.set()
        assert resume.wait(15)
        return original_route(*args)

    with monkeypatch.context() as patch, ThreadPoolExecutor(1) as pool:
        patch.setattr(providers, "route", wait_for_resolution)
        inflight = pool.submit(client.get, approach_url, headers=operator)
        try:
            assert started.wait(15)
            resolve = post(client, support + "/resolve", operator, {"outcome": "END_CALL", "resolution_note": ""})
            assert resolve.status_code == 200, resolve.text
        finally:
            resume.set()
        assert inflight.result(timeout=15).status_code == 404
    assert client.get(approach_url, headers=customer).json()["data"] == operator_view
    assert post(client, booking_path, operator, booking_body, key).status_code == 409
    assert post(client, route_path, operator, route_body, route_key).status_code == 409
    assert client.get(book_url, headers=operator).status_code == 404
    assert {k: v for k, v in client.get(book_url, headers=customer).json()["data"].items()
            if k != "cancellation_checked_at"} == booking
    assert client.post(book_url + "/cancel", headers=operator, json={"confirmed": True}).status_code == 403
    assert client.post(book_url + "/cancel", headers=other, json={"confirmed": True}).status_code == 403
    assert client.post(book_url + "/cancel", headers=customer, json={"confirmed": True}).json()["data"]["status"] == "CANCELLED"


@pytest.mark.parametrize("change_stops", [False, True])
def test_operator_route_attestation_must_match_claim_and_confirmed_revision(client, change_stops):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision, confirmation = build_confirmation(client, customer)
    key = confirmation["confirmation_request_id"]
    body = {"confirmation_request_id": key, "expected_context_revision": revision, "verbal_consent": True}
    route_body = {"expected_context_revision": revision, "verbal_consent": True}
    for previous_claim in (False, True):
        support = handoff_for(client, customer, call, revision)
        handoff = support.rsplit("/", 1)[1]
        context_path = f"/api/v1/handoffs/{handoff}"
        assert post(client, support + "/claim", operator).status_code == 200
        missing_attestation = post(client, support + "/bookings", operator, body, key)
        assert missing_attestation.status_code == 409
        assert missing_attestation.json()["error"]["code"] == "CONSENT_PROOF_REQUIRED"
        assert client.get(context_path, headers=operator).json()["data"]["context"]["operator_route_consent_revision"] is None
        route_key = str(uuid4())
        affirmed = post(client, support + "/route-confirmations", operator, route_body, route_key)
        assert affirmed.status_code == 200, affirmed.text
        assert affirmed.json()["data"]["context_revision"] == revision
        assert post(client, support + "/route-confirmations", operator, route_body, route_key).content == affirmed.content
        assert post(client, support + "/route-confirmations", operator, route_body).status_code == 200
        detail = client.get(context_path, headers=operator)
        context = validate(detail, "/handoffs/{handoff_id}", "get")["data"]["context"]
        assert context["operator_route_consent_revision"] == revision
        assert context["quote_id"] == confirmation["quote_id"]
        assert context["confirmation_request_id"] == confirmation["confirmation_request_id"]
        if not previous_claim:
            assert post(client, support + "/resolve", operator, {
                "outcome": "RESUME_AGENT", "resolution_note": "",
            }).status_code == 200

    if change_stops:
        new_revision = revision
        for slot, query in (("PICKUP", "ga ha noi"), ("DROPOFF", "ho guom")):
            result = post(client, f"/calls/{call}/address-candidates", operator, {
                "slot": slot, "query": query, "expected_context_revision": new_revision,
            })
            assert result.status_code == 200, result.text
            found = result.json()["data"]
            drafted = post(client, f"/calls/{call}/route-draft", operator, {
                "slot": slot, "candidate_id": found["candidates"][0]["candidate_id"],
                "expected_context_revision": found["context_revision"],
            })
            assert drafted.status_code == 200, drafted.text
            new_revision = drafted.json()["data"]["context_revision"]
        context = client.get(context_path, headers=operator).json()["data"]["context"]
        assert context["operator_route_consent_revision"] is None and context["quote_id"] is None
        stale = post(client, support + "/bookings", operator, body, key)
        assert stale.status_code == 409 and stale.json()["error"]["code"] == "STALE_CONTEXT"
        confirmed = post(client, support + "/route-confirmations", operator, {
            "expected_context_revision": new_revision, "verbal_consent": True,
        })
        assert confirmed.status_code == 200, confirmed.text
        revision = confirmed.json()["data"]["context_revision"]
        context = client.get(context_path, headers=operator).json()["data"]["context"]
        assert context["operator_route_consent_revision"] == revision
        confirmation = offer(client, operator, call, revision)
        key = confirmation["confirmation_request_id"]
        body.update(expected_context_revision=revision, confirmation_request_id=key)

    booked = post(client, support + "/bookings", operator, body, key)
    assert booked.status_code == 201, booked.text
    assert booked.json()["data"]["quote_id"] == confirmation["quote_id"]
    with connect() as db:
        assert db.execute(
            "SELECT count(*) AS n FROM operator_verbal_consents WHERE purpose='ROUTE' AND call_session_id=%s",
            (call,),
        ).fetchone()["n"] == (3 if change_stops else 2)


def test_operator_cannot_use_changed_or_expired_offer_and_old_screen_proof_is_cleared(client):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision, old = build_confirmation(client, customer)
    old_id = old["confirmation_request_id"]
    screen = post(client, f"/confirmation-requests/{old_id}/presentations", customer, {
        "summary_hash": old["summary_hash"], "expected_context_revision": revision,
    })
    assert screen.status_code == 201, screen.text
    support = handoff_for(client, customer, call, revision)
    assert post(client, support + "/claim", operator).status_code == 200
    with connect() as db:
        assert db.execute("SELECT presented_event_id FROM confirmation_requests WHERE id=%s", (old_id,)).fetchone() == {
            "presented_event_id": None,
        }
        # A call already claimed when the API upgrades can still have an old presentation attached.
        db.execute(
            "UPDATE confirmation_requests SET presented_event_id=%s WHERE id=%s",
            (screen.json()["data"]["event_id"], old_id),
        )
    assert post(client, support + "/resolve", operator, {
        "outcome": "RESUME_AGENT", "resolution_note": "",
    }).status_code == 200
    obsolete_proof = post(client, "/bookings", customer, {
        "confirmation_request_id": old_id, "expected_context_revision": revision,
    }, old_id)
    assert obsolete_proof.status_code == 409 and obsolete_proof.json()["error"]["code"] == "CONSENT_PROOF_REQUIRED"

    old_support = support
    support = handoff_for(client, customer, call, revision)
    assert post(client, support + "/claim", operator).status_code == 200
    assert post(client, support + "/route-confirmations", operator, {
        "expected_context_revision": revision, "verbal_consent": True,
    }).status_code == 200
    current = offer(client, operator, call, revision)
    key = current["confirmation_request_id"]
    body = {"confirmation_request_id": key, "expected_context_revision": revision, "verbal_consent": True}
    assert post(client, old_support + "/bookings", operator, body, key).status_code == 409
    changed = post(client, support + "/bookings", operator, {**body, "confirmation_request_id": old_id}, old_id)
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "QUOTE_INVALIDATED", changed.text
    quote = client.get(f"/api/v1/quotes/{current['quote_id']}", headers=operator).json()["data"]
    replacement = post(client, f"/calls/{call}/confirmation-requests", operator, {
        "quote_id": quote["quote_id"], "selected_option_id": quote["options"][1]["option_id"],
        "expected_context_revision": revision,
    })
    assert replacement.status_code == 201 and replacement.json()["data"]["summary_hash"] != current["summary_hash"]
    superseded = post(client, support + "/bookings", operator, body, key)
    assert superseded.status_code == 409 and superseded.json()["error"]["code"] == "CONFIRMATION_INVALIDATED"
    key = replacement.json()["data"]["confirmation_request_id"]
    body["confirmation_request_id"] = key
    with connect() as db:
        db.execute("UPDATE quotes SET expires_at=now()-interval '1 second' WHERE id=%s", (current["quote_id"],))
    expired = post(client, support + "/bookings", operator, body, key)
    assert expired.status_code == 409 and expired.json()["error"]["code"] == "QUOTE_EXPIRED", expired.text
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0
        assert db.execute(
            "SELECT count(*) AS n FROM operator_verbal_consents WHERE purpose='BOOKING'",
        ).fetchone()["n"] == 0


def test_stale_customer_tab_cannot_replace_operator_offer_and_resumes_after_support(client):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision, original = build_confirmation(client, customer)
    base = f"/calls/{call}"
    support = handoff_for(client, customer, call, revision)
    assert post(client, support + "/claim", operator).status_code == 200
    quote = client.get(f"/api/v1/quotes/{original['quote_id']}", headers=operator).json()["data"]
    revision_body = {"expected_context_revision": revision}
    next_offer = {
        **revision_body, "quote_id": quote["quote_id"], "selected_option_id": quote["options"][1]["option_id"],
    }
    offered, replaced = race(
        lambda: post(client, base + "/confirmation-requests", operator, next_offer),
        lambda: post(client, base + "/quotes", customer, revision_body),
    )
    assert offered.status_code == 201, offered.text
    assert replaced.status_code == 409 and replaced.json()["error"]["code"] == "CALL_NOT_ACTIVE"
    current = offered.json()["data"]
    current_id = current["confirmation_request_id"]
    address = {**revision_body, "slot": "PICKUP", "query": "ga ha noi"}
    for path, payload in (
        ("/address-candidates", address),
        ("/route-draft", {**revision_body, "swap": True}),
        ("/booking-context", {**revision_body, "booking_for": "OTHER"}),
        ("/confirmation-requests", next_offer),
    ):
        denied = post(client, base + path, customer, payload)
        assert denied.status_code == 409 and denied.json()["error"]["code"] == "CALL_NOT_ACTIVE"
    with connect() as db:
        actor = db.execute("SELECT * FROM users WHERE email=%s", (CUSTOMER,)).fetchone()
        locked_call = get_call(db, actor, call, lock=True)
        with pytest.raises(GsmError) as blocked:
            decline_confirmation(db, actor, locked_call, revision, current_id, current["summary_hash"])
        assert blocked.value.data["code"] == "CALL_NOT_ACTIVE"
    before = client.get("/api/v1" + base, headers=customer).json()["data"]["state_snapshot"]
    assert before["current_confirmation_request_id"] == current_id and before["current_quote_id"] == quote["quote_id"]
    assert before["fallback"]["manual_input_allowed"] is False
    assert post(client, support + "/resolve", operator, {
        "outcome": "RESUME_AGENT", "resolution_note": "",
    }).status_code == 200
    approved = post(client, base + "/confirmation-requests", customer, next_offer)
    assert approved.status_code == 201, approved.text
    approved = approved.json()["data"]
    key = approved["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        **revision_body, "summary_hash": approved["summary_hash"],
    }).status_code == 201
    assert post(client, "/bookings", customer, {**revision_body, "confirmation_request_id": key}, key).status_code == 201


def test_voice_restart_invalidates_route_quote_and_screen_consent_once(client):
    customer = login(client, CUSTOMER)
    call_id, revision, offer_data = build_confirmation(client, customer)
    key = offer_data["confirmation_request_id"]
    quote_id = offer_data["quote_id"]
    path = f"/calls/{call_id}"
    old = client.get(f"/api/v1{path}", headers=customer).json()["data"]["state_snapshot"]
    old_candidates = {f"{role}_candidate_id": choices["candidates"][0]["candidate_id"]
                      for role, choices in old["candidate_sets"].items()}
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": offer_data["summary_hash"], "expected_context_revision": revision,
    }).status_code == 201
    with connect() as db:
        customer_id = db.execute("SELECT id FROM users WHERE email=%s", (CUSTOMER,)).fetchone()["id"]
    backend = GsmVoiceBackend()
    stale = FinalTurn(customer_id, UUID(call_id), 1, uuid4(), "Restart")
    with pytest.raises(GsmError) as error:
        backend.reset_draft(stale, revision)
    assert error.value.data["code"] == "CALL_NOT_ACTIVE"
    turn = FinalTurn(customer_id, UUID(call_id), 0, uuid4(), "Restart")
    assert race(lambda: backend.reset_draft(turn, revision),
                lambda: backend.reset_draft(turn, revision)) == [revision + 1, revision + 1]
    draft = client.get(f"/api/v1{path}", headers=customer).json()["data"]
    assert draft["context_revision"] == revision + 1
    state = draft["state_snapshot"]
    assert state["route"] == {"pickup": None, "dropoff": None, "confirmed": False, "confirmed_context_revision": None}
    assert state["candidate_sets"] == {"pickup": None, "dropoff": None}
    assert state["workflow_state"] == "COLLECTING_ROUTE"
    assert state["current_quote_id"] is state["current_confirmation_request_id"] is None
    old_confirmation = client.get(f"/api/v1/confirmation-requests/{key}", headers=customer).json()["data"]
    assert old_confirmation["status"] == "INVALIDATED"
    assert client.get(f"/api/v1/quotes/{quote_id}", headers=customer).json()["data"]["status"] == "INVALIDATED"
    assert post(client, path + "/route-confirmations", customer, {
        **old_candidates, "expected_context_revision": revision + 1,
    }).status_code == 409
    assert post(client, "/bookings", customer, {
        "confirmation_request_id": key, "expected_context_revision": revision + 1,
    }, key).status_code == 409
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0
        assert db.execute(
            "SELECT count(*) AS n FROM call_events WHERE call_session_id=%s AND context_revision=%s "
            "AND event_type='server.state.updated'", (call_id, revision + 1),
        ).fetchone()["n"] == 1


def test_voice_restart_cannot_displace_a_committed_booking(client):
    customer = login(client, CUSTOMER)
    call_id, revision, offer_data = build_confirmation(client, customer)
    key = offer_data["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": offer_data["summary_hash"], "expected_context_revision": revision,
    }).status_code == 201
    booking = post(client, "/bookings", customer, {
        "confirmation_request_id": key, "expected_context_revision": revision,
    }, key)
    assert booking.status_code == 201
    snapshot_url = f"/api/v1/calls/{call_id}"
    before = client.get(snapshot_url, headers=customer).json()["data"]
    with connect() as db:
        customer_id = db.execute("SELECT id FROM users WHERE email=%s", (CUSTOMER,)).fetchone()["id"]
    turn = FinalTurn(customer_id, UUID(call_id), before["audio_epoch"], uuid4(), "Restart")
    with pytest.raises(GsmError) as error:
        GsmVoiceBackend().reset_draft(turn, before["context_revision"])
    assert error.value.data["code"] == "BOOKING_ALREADY_CREATED"
    after = client.get(snapshot_url, headers=customer).json()["data"]
    assert after["context_revision"] == before["context_revision"]
    assert after["state_snapshot"] == before["state_snapshot"]


def test_booking_consent_single_receipt_reconciliation_and_worker(client):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    validate(client.get("/api/v1/auth/me", headers=customer), "/auth/me", "get")
    claims = jwt.decode(customer["Authorization"].split()[1], options={"verify_signature": False})
    assert claims["exp"] - claims["iat"] == 900
    claims["exp"] = claims["iat"] - 1
    expired_token = jwt.encode(claims, get_settings().gsm_jwt_secret.get_secret_value(), algorithm="HS256")
    expired = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401
    call, revision, confirmation = build_confirmation(client, customer)
    quote_id = confirmation["quote_id"]
    assert client.get(f"/api/v1/quotes/{quote_id}", headers=operator).status_code == 404
    other_email = "other@example.test"
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,'Other','CUSTOMER' FROM users WHERE email=%s""",
            (uuid4(), other_email, CUSTOMER),
        )
    other = login(client, other_email)
    assert client.get(f"/api/v1/quotes/{quote_id}", headers=other).status_code == 404
    assert client.get(f"/api/v1/calls/{call}", headers=other).status_code == 404
    key = confirmation["confirmation_request_id"]
    read_confirmation = client.get(f"/api/v1/confirmation-requests/{key}", headers=customer)
    assert validate(read_confirmation, "/confirmation-requests/{confirmation_id}", "get")["data"] == confirmation
    booking_body = {"confirmation_request_id": key, "expected_context_revision": revision}
    assert post(client, "/bookings", customer, booking_body, key).status_code == 409
    with connect() as db:
        assert db.execute("SELECT id FROM idempotency_records WHERE key=%s", (key,)).fetchone() is None
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0
    receipt = post(
        client,
        f"/confirmation-requests/{key}/presentations",
        customer,
        {
            "summary_hash": confirmation["summary_hash"],
            "expected_context_revision": revision,
        },
    )
    assert receipt.status_code == 201, receipt.text
    validate(receipt, "/confirmation-requests/{confirmation_id}/presentations")
    with connect() as db:
        actor = db.execute("SELECT * FROM users WHERE email=%s", (CUSTOMER,)).fetchone()
        presentation = record_audio_presentation(
            db,
            actor,
            call,
            revision,
            0,
            uuid4(),
            {
                "purpose": "BOOKING",
                "confirmation_request_id": key,
                "summary_hash": confirmation["summary_hash"],
            },
        )
        final = record_final_confirmation(db, actor, call, revision, 0, uuid4(), "CONFIRM", presentation)
    voice_auth = {"X-Voice-Service-Token": get_settings().gsm_voice_service_secret.get_secret_value()}
    voice_body = {
        **booking_body,
        "call_session_id": call,
        "audio_epoch": 0,
        "customer_final_event_id": str(final),
        "presentation_event_id": str(presentation),
    }
    assert post(client, "/internal/voice/booking-confirmations", customer, voice_body, key).status_code == 401
    button, spoken = race(
        lambda: post(client, "/bookings", customer, booking_body, key),
        lambda: post(client, "/internal/voice/booking-confirmations", voice_auth, voice_body, key),
    )
    assert button.status_code == spoken.status_code == 201, (button.text, spoken.text)
    assert button.json() == spoken.json()
    assert sum(r.headers.get("Idempotency-Replayed") == "true" for r in [button, spoken]) == 1
    booking = validate(button, "/bookings")["data"]
    assert booking["status"] == "CONFIRMED"
    assert booking["fare_vnd"] == confirmation["amount_vnd"]
    assert button.content == spoken.content
    assert post(client, "/bookings", customer, booking_body, key).content == button.content
    with connect() as db:
        allocated = db.execute(
            "SELECT fleet_vehicle_ref FROM bookings WHERE call_session_id=%s", (call,)
        ).fetchall()
        assert [item["fleet_vehicle_ref"] for item in allocated] == [booking["dispatch_snapshot"]["vehicle_ref"]]
    assert post(client, "/bookings", customer, {**booking_body, "expected_context_revision": 0}, key).status_code == 409
    operation = client.get(f"/api/v1/operations/{key}?operation=CREATE_BOOKING", headers=customer)
    assert validate(operation, "/operations/{idempotency_key}", "get")["data"]["status"] == "SUCCEEDED"
    subprocess.run([sys.executable, "-m", "src.gsm.dispatch", "--once"], check=True, timeout=15)
    booking_id = booking["booking_id"]
    confirmed = client.get(f"/api/v1/bookings/{booking_id}", headers=customer)
    confirmed_data = validate(confirmed, "/bookings/{booking_id}", "get")["data"]
    assert confirmed_data.pop("cancellation_checked_at")
    assert confirmed_data == booking
    snapshot = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]["state_snapshot"]
    assert snapshot["workflow_state"] == "BOOKING_CONFIRMED" and snapshot["current_booking_id"] == booking_id
    assert not dispatch_one()
    history = client.get("/api/v1/bookings?status=CONFIRMED", headers=customer)
    assert validate(history, "/bookings", "get")["data"]["items"][0]["booking_id"] == booking_id
    response = client.get(f"/api/v1/calls/{call}/events", headers=customer)
    event, = validate(response, "/calls/{call_id}/events", "get")["data"]["events"]
    assert event["event_type"] == "server.booking.updated"
    assert event["payload"] == {
        field: booking[field] for field in ("booking_id", "booking_code", "fare_vnd", "status", "dispatch_mode")
    }
    target = create_call(client, customer)
    copy = post(
        client, f"/bookings/{booking_id}/rebook", customer, {"call_session_id": target, "expected_context_revision": 0}
    )
    route = validate(copy, "/bookings/{booking_id}/rebook")["data"]["state_snapshot"]
    assert route["route"]["confirmed"] is False and route["current_quote_id"] is None


@pytest.mark.parametrize("offset,allowed", [(-1, True), (0, False), (1, False)])
def test_booking_cancellation_deadline_and_duplicate(client, monkeypatch, offset, allowed):
    from src.gsm import api

    customer = login(client, CUSTOMER)
    draft = create_call(client, customer)
    ended = post(client, f"/calls/{draft}/end", customer, {"reason": "CUSTOMER_ENDED", "draft_only": True})
    assert ended.json()["data"]["status"] == "ENDED"
    assert client.get("/api/v1/bookings", headers=customer).json()["data"]["items"] == []
    call, revision, confirmation = build_confirmation(client, customer)
    key = confirmation["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": confirmation["summary_hash"], "expected_context_revision": revision,
    }).status_code == 201
    booking = post(client, "/bookings", customer, {
        "confirmation_request_id": key, "expected_context_revision": revision,
    }, key).json()["data"]
    assert booking["status"] == "CONFIRMED"
    refused = post(client, f"/calls/{call}/end", customer, {"reason": "CUSTOMER_ENDED", "draft_only": True})
    assert refused.json()["error"]["code"] == "BOOKING_ALREADY_CREATED"
    profile_url = "/api/v1/auth/profile"
    assert client.get(profile_url, headers=customer).json()["data"]["booked_trip_count"] == 1
    path = f"/api/v1/bookings/{booking['booking_id']}"
    with connect() as db:
        db.execute("""INSERT INTO users (id,email,password_hash,display_name,role)
            SELECT %s,'non-owner@example.test',password_hash,'Other','CUSTOMER' FROM users WHERE email=%s""",
            (uuid4(), CUSTOMER))
    other = login(client, "non-owner@example.test")
    assert client.get(path, headers=customer).json()["data"]["booking_code"] == booking["booking_code"]
    denied_read = client.get(path, headers=other)
    assert denied_read.status_code == 404 and denied_read.json()["error"]["code"] == "NOT_FOUND"
    assert "data" not in denied_read.json() and booking["booking_code"] not in denied_read.text
    assert client.post(path + "/cancel", headers=other, json={"confirmed": True}).status_code == 404
    def cancel():
        return client.post(path + "/cancel", headers=customer, json={"confirmed": True})

    assert client.post(path + "/cancel", headers=customer, json={"confirmed": False}).status_code == 422
    with connect() as db:
        at = db.execute("SELECT confirmed_at FROM bookings WHERE id=%s", (booking["booking_id"],)).fetchone()["confirmed_at"]
    deadline = at + timedelta(seconds=180)
    monkeypatch.setattr(api, "now", lambda: deadline + timedelta(microseconds=offset))
    if not allowed:
        assert cancel().json()["error"]["code"] == "BOOKING_CANCELLATION_EXPIRED"
        assert client.get(path, headers=customer).json()["data"]["status"] == "CONFIRMED"
        return
    first, repeated = race(cancel, cancel)
    result = validate(first, "/bookings/{booking_id}/cancel")["data"]
    assert result == repeated.json()["data"] and result["status"] == "CANCELLED"
    monkeypatch.setattr(api, "now", lambda: deadline + timedelta(seconds=5))
    assert cancel().json()["data"] == result
    assert client.get(path, headers=customer).json()["data"]["status"] == "CANCELLED"
    assert client.get(path, headers=other).status_code == 404
    assert client.get(profile_url, headers=customer).json()["data"]["booked_trip_count"] == 0
    assert client.get(profile_url, headers=other).json()["data"]["booked_trip_count"] == 0
    assert client.get("/api/v1/bookings", headers=customer).json()["data"]["items"] == [result]
    assert client.get("/api/v1/bookings", headers=other).json()["data"]["items"] == []
    assert client.get("/api/v1/bookings?status=CANCELLED", headers=customer).json()["data"]["items"] == [result]
    with connect() as db:
        vehicle = db.execute("SELECT available,allocated_at FROM fleet_vehicles WHERE vehicle_ref=%s",
                             (booking["dispatch_snapshot"]["vehicle_ref"],)).fetchone()
        assert vehicle == {"available": True, "allocated_at": None}
        events = db.execute("""SELECT count(*) AS total FROM call_events WHERE call_session_id=%s
            AND event_type='server.booking.updated' AND payload_redacted->>'status'='CANCELLED'""", (call,)).fetchone()
        assert events["total"] == 1


def test_claim_and_withdraw_race_with_redacted_queue(client):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, "LIVE")
    assert client.get(f"/api/v1/calls/{call}", headers=operator).status_code == 404
    assert post(client, f"/calls/{call}/stream-tickets", customer).status_code == 503
    waiting = post(
        client, f"/calls/{call}/handoffs", customer, {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": 0}
    )
    handoff = validate(waiting, "/calls/{call_id}/handoffs")["data"]["handoff_request_id"]
    context_url = f"/api/v1/handoffs/{handoff}"
    assert client.get(context_url, headers=operator).status_code == 404
    assert (
        validate(client.get(context_url, headers=customer), "/handoffs/{handoff_id}", "get")["data"]["status"]
        == "WAITING"
    )
    queue = client.get("/api/v1/operator/handoffs", headers=operator)
    assert validate(queue, "/operator/handoffs", "get")["data"]["items"][0]["context"]["quote_id"] is None
    claimed, withdrawn = race(
        lambda: post(client, f"/operator/handoffs/{handoff}/claim", operator),
        lambda: post(client, f"/handoffs/{handoff}/withdraw", customer, {"expected_context_revision": 0}),
    )
    assert sorted([claimed.status_code, withdrawn.status_code]) == [200, 409], (claimed.text, withdrawn.text)
    if claimed.status_code == 200:
        validate(claimed, "/operator/handoffs/{handoff_id}/claim")
        outcome = post(
            client,
            f"/operator/handoffs/{handoff}/resolve",
            operator,
            {"outcome": "RESUME_AGENT", "resolution_note": ""},
        )
        validate(outcome, "/operator/handoffs/{handoff_id}/resolve")
    else:
        validate(withdrawn, "/handoffs/{handoff_id}/withdraw")
    snapshot = client.get(f"/api/v1/calls/{call}", headers=customer)
    assert validate(snapshot, "/calls/{call_id}", "get")["data"]["status"] == "ACTIVE"


def test_postgresql_rollback_after_booking_insert(client):
    customer = login(client, CUSTOMER)
    call, revision, confirmation = build_confirmation(client, customer)
    key = confirmation["confirmation_request_id"]
    quote_id = confirmation["quote_id"]
    receipt = post(
        client,
        f"/confirmation-requests/{key}/presentations",
        customer,
        {
            "summary_hash": confirmation["summary_hash"],
            "expected_context_revision": revision,
        },
    )
    assert receipt.status_code == 201
    with connect() as db:
        vehicles_before = db.execute("SELECT vehicle_ref, available FROM fleet_vehicles ORDER BY vehicle_ref").fetchall()
        db.execute("""
            CREATE FUNCTION fail_booking_event() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.event_type='server.booking.updated' THEN
                    RAISE EXCEPTION 'test rollback';
                END IF;
                RETURN NEW;
            END;
            $$;
            CREATE TRIGGER fail_booking_event BEFORE INSERT ON call_events
                FOR EACH ROW EXECUTE FUNCTION fail_booking_event();
        """)
    body = {"confirmation_request_id": key, "expected_context_revision": revision}
    try:
        response = post(client, "/bookings", customer, body, key)
        assert response.status_code == 503
        validate(response, "/bookings")
        with connect() as db:
            assert db.execute("SELECT status FROM quotes WHERE id=%s", (quote_id,)).fetchone()["status"] == "READY"
            assert (
                db.execute("SELECT status FROM confirmation_requests WHERE id=%s", (key,)).fetchone()["status"]
                == "PENDING"
            )
            assert db.execute("SELECT id FROM bookings WHERE call_session_id=%s", (call,)).fetchone() is None
            assert db.execute("SELECT id FROM idempotency_records WHERE key=%s", (key,)).fetchone() is None
            assert db.execute("SELECT vehicle_ref, available FROM fleet_vehicles ORDER BY vehicle_ref").fetchall() == (
                vehicles_before
            )
    finally:
        with connect() as db:
            db.execute("DROP TRIGGER fail_booking_event ON call_events; DROP FUNCTION fail_booking_event()")
    assert post(client, "/bookings", customer, body, key).status_code == 201
    assert not dispatch_one()


def _screen_command(client, customer):
    call, revision, confirmation = build_confirmation(client, customer)
    key = confirmation["confirmation_request_id"]
    receipt = post(
        client, f"/confirmation-requests/{key}/presentations", customer,
        {"summary_hash": confirmation["summary_hash"], "expected_context_revision": revision},
    )
    assert receipt.status_code == 201
    return call, key, {"confirmation_request_id": key, "expected_context_revision": revision}


@pytest.mark.parametrize("first", ["withdraw", "claim"])
def test_resume_handoff_preserves_pending_confirmation(client, first):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision, confirmation = build_confirmation(client, customer)
    assert confirmation["status"] == "PENDING"
    call_url = f"/api/v1/calls/{call}"
    before = client.get(call_url, headers=customer).json()["data"]["state_snapshot"]
    body = {"expected_context_revision": revision}
    waiting = post(client, f"/calls/{call}/handoffs", customer, {**body, "reason_code": "CUSTOMER_REQUEST"})
    assert waiting.status_code == 201
    handoff = waiting.json()["data"]["handoff_request_id"]
    claim = f"/operator/handoffs/{handoff}/claim"
    withdraw = f"/handoffs/{handoff}/withdraw"
    if first == "withdraw":
        assert post(client, withdraw, customer, body).status_code == 200
        assert post(client, claim, operator).status_code == 409
        terminal = "CANCELLED"
    else:
        assert post(client, claim, operator).status_code == 200
        assert post(client, withdraw, customer, body).status_code == 409
        assert client.get(call_url, headers=customer).json()["data"]["status"] == "HUMAN_ACTIVE"
        resumed = post(client, f"/operator/handoffs/{handoff}/resolve", operator,
                       {"outcome": "RESUME_AGENT", "resolution_note": ""})
        assert resumed.status_code == 200
        terminal = "RESOLVED"
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]["status"] == terminal
    after = client.get(call_url, headers=customer).json()["data"]
    assert after["status"] == "ACTIVE" and after["context_revision"] == revision
    state = after["state_snapshot"]
    assert state["workflow_state"] == "AWAITING_CONFIRMATION"
    assert state["route"] == before["route"] and state["current_quote_id"] == confirmation["quote_id"]
    confirmation_id = confirmation["confirmation_request_id"]
    assert state["current_confirmation_request_id"] == confirmation_id
    pending = client.get(f"/api/v1/confirmation-requests/{confirmation_id}", headers=customer)
    assert pending.json()["data"] == confirmation


def test_end_while_waiting_preserves_confirmed_booking(client):
    customer = login(client, CUSTOMER)
    call, key, body = _screen_command(client, customer)
    booked = post(client, "/bookings", customer, body, key)
    assert booked.status_code == 201
    booking = booked.json()["data"]
    assert booking["status"] == "CONFIRMED"
    waiting = post(client, f"/calls/{call}/handoffs", customer,
                   {"expected_context_revision": body["expected_context_revision"], "reason_code": "CUSTOMER_REQUEST"})
    assert waiting.status_code == 201 and waiting.json()["data"]["status"] == "WAITING"
    handoff = waiting.json()["data"]["handoff_request_id"]
    ended = post(client, f"/calls/{call}/end", customer, {"reason": "CUSTOMER_ENDED"})
    assert ended.status_code == 200
    after = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    assert after["status"] == "ENDED" and after["state_snapshot"]["current_booking_id"] == booking["booking_id"]
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]["status"] == "CANCELLED"
    saved = client.get(f"/api/v1/bookings/{booking['booking_id']}", headers=customer).json()["data"]
    assert saved.pop("cancellation_checked_at")
    assert saved == booking


@pytest.mark.parametrize("region", ["HANOI", "VIETNAM"])
def test_two_customers_compete_for_the_last_vehicle(client, monkeypatch, region):
    other_email = "race-customer@example.test"
    monkeypatch.setattr(get_settings(), "gsm_service_region", region)
    seed_pilot_catalog()
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,'Synthetic customer','CUSTOMER' FROM users WHERE email=%s""",
            (uuid4(), other_email, CUSTOMER),
        )
        last_car = candidate(db, 3100, "ECO", {"location": {"lat": 21.028, "lng": 105.852}})
        assert last_car
        db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_ref<>%s", (last_car["vehicle_ref"],))
    identities = [login(client, CUSTOMER), login(client, other_email)]
    commands = [_screen_command(client, identity) for identity in identities]
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE available").fetchone()["n"] == 1

    def book(index):
        _, key, body = commands[index]
        return post(client, "/bookings", identities[index], body, key)

    results = race(lambda: book(0), lambda: book(1))
    assert sorted(response.status_code for response in results) == [201, 409]
    winner = next(index for index, response in enumerate(results) if response.status_code == 201)
    booking = validate(results[winner], "/bookings")["data"]
    loser = validate(results[1 - winner], "/bookings")["error"]
    assert (loser["code"], loser["recovery_action"]) == ("NO_VEHICLE", "REQUOTE")
    assert book(winner).content == results[winner].content
    code_path = f"/api/v1/bookings?booking_code={booking['booking_code']}"
    assert client.get(code_path, headers=identities[winner]).json()["data"]["items"] == [booking]
    assert client.get(code_path, headers=identities[1 - winner]).json()["data"]["items"] == []
    approach_url = f"/api/v1/bookings/{booking['booking_id']}/pickup-approach"
    approach = client.get(approach_url, headers=identities[winner]).json()["data"]
    assert approach["vehicle_location"] == {"lat": last_car["lat"], "lng": last_car["lng"]}
    assert client.get(approach_url, headers=identities[1 - winner]).status_code == 404
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 1
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE available").fetchone()["n"] == 0


def _slack(db, vehicle_ref):
    """Longest trip this vehicle can still serve: range minus approach and reserve."""
    return db.execute(
        "SELECT remaining_range_m-approach_m-reserve_m AS m FROM fleet_vehicles WHERE vehicle_ref=%s", (vehicle_ref,)
    ).fetchone()["m"]


def _widest_vehicle(db, category=None, service=None):
    """Available vehicle that can serve the longest trip, ties broken like fleet.candidate (static approach)."""
    return db.execute(
        """SELECT vehicle_ref FROM fleet_vehicles WHERE available
             AND (%(category)s::text IS NULL OR vehicle_category=%(category)s)
             AND (%(service)s::text IS NULL OR service_code=%(service)s)
           ORDER BY remaining_range_m-approach_m-reserve_m DESC, approach_m, vehicle_ref LIMIT 1""",
        {"category": category, "service": service},
    ).fetchone()["vehicle_ref"]


def single_car_class():
    """Flow tests written before seat classes expect ECO as the only car service."""
    with connect() as db:
        db.execute("UPDATE service_types SET enabled=false WHERE code IN ('CAR5','CAR7')")


def _haversine_m(a, b):
    from math import asin, cos, radians, sin, sqrt

    h = sin(radians(b[0] - a[0]) / 2) ** 2 + cos(radians(a[0])) * cos(radians(b[0])) * sin(radians(b[1] - a[1]) / 2) ** 2
    return 12_742_000 * asin(sqrt(h))


def _available_in_dataset():
    from src.gsm.db import FLEET_DATASET

    with open(FLEET_DATASET / "fleet_vehicles.csv", encoding="utf-8", newline="") as file:
        return sum(row["available"] == "true" for row in csv.DictReader(file))


def test_seed_loads_fleet_dataset(client):
    with connect() as db:
        rows = db.execute(
            """SELECT f.vehicle_category, s.code, s.enabled, count(*) AS n FROM fleet_vehicles f
               JOIN service_types s ON s.code=f.service_code GROUP BY 1,2,3 ORDER BY 1,2"""
        ).fetchall()
        assert [(r["vehicle_category"], r["code"], r["enabled"]) for r in rows] == [
            ("CAR", "CAR5", True), ("CAR", "CAR7", True), ("CAR", "ECO", True), ("MOTORBIKE", "BIKE", True),
        ]
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE vehicle_ref LIKE 'SIM-FLEET-%'").fetchone()[
            "n"
        ] == 0
        labelled = db.execute(
            """SELECT count(*) AS n FROM fleet_vehicles WHERE vehicle_label IS NOT NULL AND driver_display_name IS NOT NULL
               AND battery_pct IS NOT NULL AND lat IS NOT NULL"""
        ).fetchone()["n"]
        assert labelled == db.execute("SELECT count(*) AS n FROM fleet_vehicles").fetchone()["n"]


def test_fleet_choice_at_exact_battery_boundary(client):
    from src.gsm.fleet import candidate

    with connect() as db:
        # No pickup: the static seeded approach applies, so the boundary is exact.
        for service in ("ECO", "CAR5", "CAR7", "BIKE"):
            widest = _widest_vehicle(db, service=service)
            maximum = _slack(db, widest)
            assert candidate(db, maximum, service)["vehicle_ref"] == widest
            assert candidate(db, maximum + 1, service) is None
            runner_up = db.execute(
                """SELECT vehicle_ref FROM fleet_vehicles WHERE service_code=%s AND available AND vehicle_ref<>%s
                   ORDER BY vehicle_ref LIMIT 1""",
                (service, widest),
            ).fetchone()["vehicle_ref"]
            # Charge the other vehicle until it covers exactly one metre more.
            db.execute(
                "UPDATE fleet_vehicles SET remaining_range_m=approach_m+reserve_m+%s WHERE vehicle_ref=%s",
                (maximum + 1, runner_up),
            )
            assert candidate(db, maximum + 1, service)["vehicle_ref"] == runner_up
            assert candidate(db, maximum + 2, service) is None
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE available").fetchone()["n"] == (
            _available_in_dataset()
        )


def test_candidate_uses_pickup_position_and_seat_class(client):
    from src.gsm.fleet import CITY_SPEED_MPS, DETOUR_FACTOR, DISPATCH_OVERHEAD_S, candidate

    with connect() as db:
        target = db.execute(
            """SELECT vehicle_ref, lat, lng FROM fleet_vehicles WHERE service_code='CAR7' AND available
               ORDER BY vehicle_ref LIMIT 1"""
        ).fetchone()
        pickup = {"location": {"lat": target["lat"] + 0.001, "lng": target["lng"]}}
        chosen = candidate(db, 5000, "CAR7", pickup)
        assert chosen["vehicle_ref"] == target["vehicle_ref"]
        expected = round(DETOUR_FACTOR * _haversine_m((target["lat"], target["lng"]), (pickup["location"]["lat"],
                                                                                         pickup["location"]["lng"])))
        assert abs(chosen["approach_m"] - expected) <= 1
        assert chosen["eta_s"] == int(chosen["approach_m"] / CITY_SPEED_MPS["CAR"]) + DISPATCH_OVERHEAD_S
        assert chosen["vehicle_label"].startswith("VinFast Limo Green")
        # Another seat class never returns a 7-seat vehicle, however close it is.
        assert candidate(db, 5000, "ECO", pickup)["vehicle_ref"] != target["vehicle_ref"]


def test_quote_offers_each_seat_class_and_books_the_chosen_one(client):
    customer = login(client, CUSTOMER)
    _, revision, confirmation = build_confirmation(client, customer, option_index=2)
    with connect() as db:
        options = db.execute(
            """SELECT s.code, o.rank FROM quote_options o JOIN service_types s ON s.id=o.service_type_id
               WHERE o.quote_id=%s ORDER BY o.rank""",
            (confirmation["quote_id"],),
        ).fetchall()
    assert [(o["code"], o["rank"]) for o in options] == [("ECO", 1), ("CAR5", 2), ("CAR7", 3), ("BIKE", 4)]
    key = confirmation["confirmation_request_id"]
    receipt = post(
        client, f"/confirmation-requests/{key}/presentations", customer,
        {"summary_hash": confirmation["summary_hash"], "expected_context_revision": revision},
    )
    assert receipt.status_code == 201
    response = post(client, "/bookings", customer, {"confirmation_request_id": key, "expected_context_revision": revision}, key)
    assert response.status_code == 201, response.text
    snapshot = validate(response, "/bookings")["data"]["dispatch_snapshot"]
    with connect() as db:
        vehicle = db.execute(
            "SELECT service_code, vehicle_label, driver_display_name, available FROM fleet_vehicles WHERE vehicle_ref=%s",
            (snapshot["vehicle_ref"],),
        ).fetchone()
    assert (vehicle["service_code"], vehicle["available"]) == ("CAR7", False)
    assert (snapshot["vehicle_label"], snapshot["driver_display_name"]) == (
        vehicle["vehicle_label"], vehicle["driver_display_name"],
    )


def test_migration_005_preserves_pending_booking_and_202_replay(client):
    customer = login(client, CUSTOMER)
    call, key, body = _screen_command(client, customer)
    booking_id, receipt_id = uuid4(), uuid4()
    code = "GSM-DEMO-LEGACY-1"
    with connect() as db:
        # Restore the 004 booking DDL before inserting the 1.3 pending state.
        db.execute("ALTER TABLE bookings DROP COLUMN fleet_vehicle_ref, ALTER COLUMN status SET DEFAULT 'PENDING_DISPATCH'")
        db.execute("ALTER TABLE bookings DROP COLUMN fleet_catalog_location")
        db.execute("DROP TABLE fleet_vehicles, fleet_measurement_feeds")
        db.execute("""DELETE FROM gsm_migrations
                      WHERE version IN ('005_atomic_booking','008_fleet_dataset','013_fleet_measurements',
                                        '018_booking_catalog_location')""")
        original = db.execute(
            """SELECT c.customer_id,c.quote_id,c.selected_option_id,c.amount_vnd
               FROM confirmation_requests c WHERE c.id=%s""",
            (key,),
        ).fetchone()
        db.execute(
            """INSERT INTO idempotency_records
               (id,actor_id,operation,key,request_hash,status,http_status,expires_at)
               VALUES (%s,%s,'CREATE_BOOKING',%s,%s,'SUCCEEDED',202,now()+interval '7 days')""",
            (receipt_id, original["customer_id"], key, digest({"body": body, "scope": {}})),
        )
        db.execute(
            """INSERT INTO bookings (id,booking_code,call_session_id,customer_id,quote_id,selected_option_id,
                 confirmation_request_id,idempotency_record_id,fare_vnd) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                booking_id, code, call, original["customer_id"], original["quote_id"],
                original["selected_option_id"], key, receipt_id, original["amount_vnd"],
            ),
        )
        db.execute("UPDATE quotes SET status='CONSUMED' WHERE id=%s", (original["quote_id"],))
        db.execute(
            """UPDATE call_sessions SET state_snapshot=state_snapshot ||
               jsonb_build_object('current_booking_id',%s::text,'workflow_state','BOOKING_PENDING') WHERE id=%s""",
            (booking_id, call),
        )
    migrate()
    migrate()
    seed()
    seed()
    with connect() as db:
        assert db.execute("SELECT fleet_catalog_location IS NULL AS legacy FROM bookings WHERE id=%s",
                          (booking_id,)).fetchone()["legacy"]
        saved = jsonable_encoder({
            "data": get_booking(db, {"id": original["customer_id"], "role": "CUSTOMER"}, booking_id),
            "meta": {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"},
        })
        db.execute("UPDATE idempotency_records SET response_body=%s WHERE id=%s", (Jsonb(saved), receipt_id))
    before = client.get(f"/api/v1/bookings/{booking_id}", headers=customer).json()["data"]
    assert before == saved["data"] and before["status"] == "PENDING_DISPATCH"
    assert dispatch_one()
    after = client.get(f"/api/v1/bookings?booking_code={code}", headers=customer).json()["data"]["items"][0]
    assert after["status"] == "CONFIRMED"
    assert (after["booking_id"], after["booking_code"], after["fare_vnd"]) == (
        str(booking_id), code, original["amount_vnd"],
    )
    assert client.get("/api/v1/bookings?booking_code=gsm-legacy-1", headers=customer).json()["data"]["items"] == [after]
    assert client.get("/api/v1/bookings?booking_code=gsm-legacy-1", headers=login(client, OPERATOR)).status_code == 403
    assert after["dispatch_snapshot"]["vehicle_source"] == "SIMULATED_CATALOG"
    replay = post(client, "/bookings", customer, body, key)
    assert replay.status_code == 202 and replay.headers["Idempotency-Replayed"] == "true"
    assert validate(replay, "/bookings") == saved
    with connect() as db:
        allocated = db.execute("""SELECT b.fleet_vehicle_ref,b.fleet_catalog_location,v.lat,v.lng
            FROM bookings b JOIN fleet_vehicles v ON v.vehicle_ref=b.fleet_vehicle_ref WHERE b.id=%s""", (booking_id,)).fetchone()
        assert allocated["fleet_vehicle_ref"] == after["dispatch_snapshot"]["vehicle_ref"]
        assert allocated["fleet_catalog_location"] == {"lat": allocated["lat"], "lng": allocated["lng"]}
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE available").fetchone()["n"] == (
            _available_in_dataset() - 1
        )
    _, new_key, new_body = _screen_command(client, customer)
    new = post(client, "/bookings", customer, new_body, new_key)
    assert new.status_code == 201 and validate(new, "/bookings")["data"]["status"] == "CONFIRMED"
    assert not dispatch_one()
    seed()
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE available").fetchone()["n"] == (
            _available_in_dataset() - 2
        )


def test_stream_ticket_single_use_and_origin(client, monkeypatch):
    from uuid import UUID

    from src.gsm.auth import GsmError
    from src.gsm.tickets import consume_ticket

    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    monkeypatch.setattr(get_settings(), "gsm_voice_ws_url", "ws://127.0.0.1:8000/api/v1/voice-stream")
    response = post(client, f"/calls/{call}/stream-tickets", customer)
    assert response.status_code == 200
    token = validate(response, "/calls/{call_id}/stream-tickets")["data"]["ticket"]

    def consume(origin):
        with connect() as db:
            return consume_ticket(db, token, UUID(call), origin)

    with pytest.raises(GsmError):
        consume("https://unconfigured.example.test")
    assert consume("http://127.0.0.1:5173").role == "CUSTOMER"
    with pytest.raises(GsmError):
        consume("http://127.0.0.1:5173")


def test_seed_history_replays_without_creating_duplicate(client):
    from src.gsm.seed_history import seed_history

    with connect() as db:
        before = db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"]
    seed_history()
    seed_history()
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == before + 1
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE status='PENDING_DISPATCH'").fetchone()["n"] == 0
    assert not dispatch_one()


def test_live_adapters_and_voice_route_proof(client, monkeypatch):
    import httpx

    from src.gsm import providers
    from src.gsm.state import digest
    from src.gsm.voice import allow_manual_input

    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    search = {"slot": "PICKUP", "query": "sample one", "expected_context_revision": 0}
    assert post(client, f"/calls/{call}/address-candidates", customer, search).status_code == 403
    with connect() as db:
        actor = db.execute("SELECT * FROM users WHERE email=%s", (CUSTOMER,)).fetchone()
        allow_manual_input(db, actor, call, 0)
    assert post(client, f"/calls/{call}/address-candidates", customer, search).status_code == 503

    monkeypatch.setattr(get_settings(), "gsm_geocoder_url", "https://geocode.example.test")
    monkeypatch.setattr(get_settings(), "gsm_router_url", "https://route.example.test")

    def http_get(url, *, params, timeout, headers):
        assert timeout == 5 and headers["User-Agent"]
        if url == "https://geocode.example.test/search":
            is_pickup = params["q"] == "sample one"
            payload = [
                {
                    "display_name": params["q"],
                    "place_id": 1 if is_pickup else 2,
                    "lat": "21.028" if is_pickup else "21.025",
                    "lon": "105.85" if is_pickup else "105.84",
                }
            ]
        else:
            assert "/route/v1/driving/105.85,21.028;105.84,21.025" in url
            payload = {"code": "Ok", "routes": [{"distance": 3200.2, "duration": 801.1}]}
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(providers.httpx, "get", http_get)
    pair = {}
    for revision, (slot, query) in enumerate((("PICKUP", "sample one"), ("DROPOFF", "sample two"))):
        tried = post(
            client,
            f"/calls/{call}/address-candidates",
            customer,
            {"slot": slot, "query": query, "expected_context_revision": revision},
        )
        candidate = validate(tried, "/calls/{call_id}/address-candidates")["data"]["candidates"][0]
        assert candidate["address"]["provider"] == "NOMINATIM"
        pair[f"{slot.lower()}_candidate_id"] = candidate["candidate_id"]

    with connect() as db:
        presentation = record_audio_presentation(
            db,
            actor,
            call,
            2,
            0,
            uuid4(),
            {
                "purpose": "ROUTE",
                **pair,
                "summary_hash": digest(pair),
            },
        )
        rejected = record_final_confirmation(db, actor, call, 2, 0, uuid4(), "REJECT", presentation)
        final = record_final_confirmation(db, actor, call, 2, 0, uuid4(), "CONFIRM", presentation)
    voice_auth = {"X-Voice-Service-Token": get_settings().gsm_voice_service_secret.get_secret_value()}
    voice_body = {
        "call_session_id": call,
        **pair,
        "expected_context_revision": 2,
        "audio_epoch": 0,
        "customer_final_event_id": str(final),
        "presentation_event_id": str(presentation),
    }
    endpoint = "/internal/voice/route-confirmations"
    for changes in ({"audio_epoch": 1}, {"customer_final_event_id": str(rejected)}):
        response = post(client, endpoint, voice_auth, {**voice_body, **changes})
        assert response.status_code == 409
        assert validate(response, endpoint)["error"]["code"] == "CONSENT_PROOF_REQUIRED"
    confirmed = validate(post(client, endpoint, voice_auth, voice_body), endpoint)["data"]
    assert confirmed["state_snapshot"]["route"]["confirmed"]
    quote_res = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": 3})
    quote_id = validate(quote_res, "/calls/{call_id}/quotes")["data"]["quote_id"]
    read_quote = client.get(f"/api/v1/quotes/{quote_id}", headers=customer)
    quote_data = validate(read_quote, "/quotes/{quote_id}", "get")["data"]
    assert (quote_data["distance_m"], quote_data["duration_s"]) == (3201, 802)
    monkeypatch.setattr(get_settings(), "gsm_geocoder_url", "")
    edit_key = str(uuid4())
    edit = {**search, "query": "new pickup", "expected_context_revision": 3}
    candidate_url = f"/calls/{call}/address-candidates"
    unavailable = post(client, candidate_url, customer, edit, edit_key)
    assert unavailable.status_code == 503
    assert validate(unavailable, "/calls/{call_id}/address-candidates")["error"]["recovery_action"] == "REFRESH_SESSION"
    replay = post(client, candidate_url, customer, edit, edit_key)
    assert replay.headers["Idempotency-Replayed"] == "true" and replay.json() == unavailable.json()
    operation = client.get(f"/api/v1/operations/{edit_key}?operation=SEARCH_ADDRESS", headers=customer)
    assert validate(operation, "/operations/{idempotency_key}", "get")["data"]["status"] == "FAILED"
    old_quote = validate(client.get(f"/api/v1/quotes/{quote_id}", headers=customer), "/quotes/{quote_id}", "get")
    assert old_quote["data"]["status"] == "INVALIDATED"
    updated = validate(client.get(f"/api/v1/calls/{call}", headers=customer), "/calls/{call_id}", "get")["data"]
    assert updated["context_revision"] == 4
    assert (
        updated["state_snapshot"]["candidate_sets"]["dropoff"]["candidates"][0]["candidate_id"]
        == pair["dropoff_candidate_id"]
    )

    ended = post(client, f"/calls/{call}/end", customer, {"reason": "CUSTOMER_ENDED"})
    assert validate(ended, "/calls/{call_id}/end")["data"]["status"] == "ENDED"


def test_pricing_snapshot_upgrade_preserves_history_consent_and_replay(client):
    single_car_class()
    customer = login(client, CUSTOMER)
    confirmation_key = str(uuid4())
    call_id, revision, pending = build_confirmation(client, customer, confirmation_key=confirmation_key)
    _, booked_revision, booked_confirmation = build_confirmation(client, customer)

    def present(confirmation, expected_revision):
        return post(
            client,
            f"/confirmation-requests/{confirmation['confirmation_request_id']}/presentations",
            customer,
            {"summary_hash": confirmation["summary_hash"], "expected_context_revision": expected_revision},
        )

    assert present(pending, revision).status_code == 201
    assert present(booked_confirmation, booked_revision).status_code == 201
    booking_key = booked_confirmation["confirmation_request_id"]
    booking_body = {"confirmation_request_id": booking_key, "expected_context_revision": booked_revision}
    booking_url = "/api/v1/bookings"
    original = post(client, "/bookings", customer, booking_body, booking_key)
    assert original.status_code == 201, original.text
    booking = validate(original, "/bookings")["data"]
    assert not dispatch_one()

    # Recreate the schema and saved response shape of migration 001.
    with connect() as db:
        db.execute("ALTER TABLE quote_options DROP COLUMN fare_basis, DROP COLUMN pricing_policy_version")
        db.execute("DELETE FROM gsm_migrations WHERE version='002_quote_option_pricing_snapshot'")
        db.execute(
            """UPDATE idempotency_records SET http_status=CASE WHEN operation='CREATE_BOOKING' THEN 202 ELSE http_status END,
                response_body=jsonb_set(response_body,'{data}',(response_body->'data')-'fare_basis'-'pricing_policy_version')
                WHERE key IN (%s,%s)""",
            (confirmation_key, booking_key),
        )
        legacy = db.execute(
            "SELECT key,response_body FROM idempotency_records WHERE key IN (%s,%s)", (confirmation_key, booking_key)
        ).fetchall()
        receipts = {str(row["key"]): row["response_body"] for row in legacy}
    migrate()
    migrate()

    # Publish a new price policy for subsequent quotes.
    with connect() as db:
        db.execute("UPDATE pricing_policies SET is_active=false WHERE version='gsm-demo-1'")
        db.execute(
            """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
               SELECT %s,id,'gsm-demo-2','HANOI','{"base_vnd":14000,"per_km_vnd":9000}',now()
               FROM service_types WHERE code='ECO'""",
            (uuid4(),),
        )

    pending_id = pending["confirmation_request_id"]
    get_confirm = client.get(f"/api/v1/confirmation-requests/{pending_id}", headers=customer)
    current = validate(get_confirm, "/confirmation-requests/{confirmation_id}", "get")["data"]
    quote_response = client.get(f"/api/v1/quotes/{pending['quote_id']}", headers=customer)
    options = validate(quote_response, "/quotes/{quote_id}", "get")["data"]["options"]
    for snapshot in (current, options[0], booking):
        assert snapshot["fare_basis"] == "PROJECT_DEMO"
        assert snapshot["pricing_policy_version"] == "gsm-car-tier-1"
    assert current["summary_text"] == pending["summary_text"]
    assert current["summary_hash"] == pending["summary_hash"] == digest(current["summary_text"])

    confirmation_body = {
        "quote_id": pending["quote_id"],
        "selected_option_id": pending["selected_option_id"],
        "expected_context_revision": revision,
    }
    confirmation_replay = post(
        client, f"/calls/{call_id}/confirmation-requests", customer, confirmation_body, confirmation_key
    )
    assert confirmation_replay.headers["Idempotency-Replayed"] == "true"
    assert validate(confirmation_replay, "/calls/{call_id}/confirmation-requests") == receipts[confirmation_key]

    booking_replay = post(client, "/bookings", customer, booking_body, booking_key)
    assert booking_replay.headers["Idempotency-Replayed"] == "true"
    assert validate(booking_replay, "/bookings") == receipts[booking_key]
    detail = client.get(f"{booking_url}/{booking['booking_id']}", headers=customer)
    history = client.get(booking_url, headers=customer)
    saved = validate(detail, "/bookings/{booking_id}", "get")["data"]
    assert saved.pop("cancellation_checked_at")
    entries = validate(history, "/bookings", "get")["data"]["items"]
    assert next(item for item in entries if item["booking_id"] == booking["booking_id"]) == saved
    assert saved["status"] == "CONFIRMED"
    for attribute in ("fare_basis", "pricing_policy_version", "fare_vnd", "selected_option_id"):
        assert saved[attribute] == booking[attribute]

    # An already presented confirmation can still book using its original proof.
    body = {"confirmation_request_id": pending_id, "expected_context_revision": revision}
    response = post(client, "/bookings", customer, body, pending_id)
    assert response.status_code == 201, response.text
    assert validate(response, "/bookings")["data"]["pricing_policy_version"] == "gsm-car-tier-1"
    replay = post(client, "/bookings", customer, body, pending_id)
    assert replay.headers["Idempotency-Replayed"] == "true"
    assert replay.json() == response.json()
    _, _, newest = build_confirmation(client, customer)
    assert newest["pricing_policy_version"] == "gsm-demo-2"
    assert newest["amount_vnd"] != pending["amount_vnd"]

    with connect() as db:
        service_id = uuid4()
        db.execute(
            "INSERT INTO service_types (id,code,display_name,sort_order) VALUES (%s,'VAN','Van',100)", (service_id,)
        )
        db.execute(
            """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
               VALUES (%s,%s,'gsm-van-1','HANOI','{"base_vnd":18000,"per_km_vnd":11000}',now())""",
            (uuid4(), service_id),
        )
        # Each service needs its own vehicle to be offered.
        db.execute(
            """INSERT INTO fleet_vehicles (vehicle_ref,vehicle_category,region_code,approach_m,remaining_range_m,
                      reserve_m,eta_s,service_code) VALUES ('SYNTHETIC-VAN-1','CAR','HANOI',500,300000,10000,120,'VAN')"""
        )
    _, chosen_revision, chosen = build_confirmation(client, customer, option_index=1)
    assert chosen["pricing_policy_version"] == "gsm-van-1"
    assert present(chosen, chosen_revision).status_code == 201
    chosen_id = chosen["confirmation_request_id"]
    selected = post(
        client,
        "/bookings",
        customer,
        {"confirmation_request_id": chosen_id, "expected_context_revision": chosen_revision},
        chosen_id,
    )
    assert selected.status_code == 201, selected.text
    selected_booking = validate(selected, "/bookings")["data"]
    assert selected_booking["selected_option_id"] == chosen["selected_option_id"]
    assert selected_booking["pricing_policy_version"] == "gsm-van-1"
    assert selected_booking["fare_vnd"] == chosen["amount_vnd"]


def test_nonvoice_pilot_public_permission_and_policy_switch(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "NONVOICE_PILOT")
    monkeypatch.setattr(settings, "gsm_geocoder_url", "https://fixture.invalid")
    monkeypatch.setattr("src.gsm.providers._request", lambda *_args, **_kwargs: [])
    customer = login(client, CUSTOMER)
    call_id = create_call(client, customer, mode="LIVE")
    call_path = f"/calls/{call_id}"
    snapshot = client.get("/api/v1" + call_path, headers=customer).json()["data"]["state_snapshot"]
    assert snapshot["fallback"] == {
        "manual_input_allowed": True,
        "manual_input_policy": "NONVOICE_PILOT",
        "retry_count": 0,
    }
    payload = {"slot": "PICKUP", "query": "ambiguous", "expected_context_revision": 0}
    result = post(client, call_path + "/address-candidates", customer, payload)
    assert result.status_code == 200
    assert result.json()["data"]["candidates"] == []

    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    restored = client.get("/api/v1" + call_path, headers=customer).json()["data"]["state_snapshot"]
    assert restored["fallback"]["manual_input_allowed"] is False
    payload["expected_context_revision"] = 1
    denied = post(client, call_path + "/address-candidates", customer, payload)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "MANUAL_INPUT_NOT_ALLOWED"
    assert client.get("/ready").status_code == 200
    assert denied.headers["X-Request-ID"] == denied.json()["meta"]["trace_id"]


def test_operator_workspace_ownership_notes_and_vietnam_day(client):
    customer = login(client, CUSTOMER)
    operator = login(client, OPERATOR)
    other_email = "other-operator@example.test"
    with connect() as db:
        db.execute(
            """INSERT INTO users(id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,'Operator QA 2',role FROM users WHERE email=%s""",
            (uuid4(), other_email, OPERATOR),
        )
    other = login(client, other_email)

    def get(path, auth, **params):
        return client.get("/api/v1" + path, headers=auth, params=params)

    def claim():
        call = create_call(client, customer)
        created = post(client, f"/calls/{call}/handoffs", customer, {
            "reason_code": "CUSTOMER_REQUEST", "expected_context_revision": 0,
        })
        assert created.status_code == 201
        ticket = created.json()["data"]["handoff_request_id"]
        assert post(client, f"/operator/handoffs/{ticket}/claim", operator).status_code == 200
        return call, ticket

    call, ticket = claim()
    details = f"/handoffs/{ticket}"
    assert get(details, operator).json()["data"]["status"] == "CLAIMED"
    denied = get(details, other)
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "NOT_FOUND"
    assert "data" not in denied.json()
    conflict = post(client, f"/operator/handoffs/{ticket}/claim", other)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "HANDOFF_ALREADY_CLAIMED"
    assert "data" not in conflict.json()
    assert get(details, operator).json()["data"]["status"] == "CLAIMED"
    assert get(details, other).status_code == 404
    _, earlier = claim()
    assigned_path = "/operator/handoffs/assigned"
    page = get(assigned_path, operator, limit=1).json()["data"]
    assert len(page["items"]) == 1 and page["next_cursor"]
    follow = get(assigned_path, operator, cursor=page["next_cursor"], limit=1).json()["data"]
    assert {page["items"][0]["handoff_request_id"], follow["items"][0]["handoff_request_id"]} == {ticket, earlier}
    assert get(assigned_path, other, cursor=page["next_cursor"]).json()["data"]["items"] == []
    assert get(assigned_path, customer).status_code == 403
    assert "context" not in page["items"][0]

    notes = f"/operator/handoffs/{ticket}/notes"
    sample = {"note_id": str(uuid4()), "body": "Ghi chú QA tổng hợp."}
    assert get(notes, other).status_code == 404
    assert post(client, notes, other, sample).status_code == 404
    assert get(notes, customer).status_code == 403
    assert post(client, notes, customer, sample).status_code == 403
    ready = Barrier(2)
    def store():
        ready.wait(timeout=10)
        return post(client, notes, operator, sample)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(store)
        second = pool.submit(store)
        one, two = first.result(), second.result()
    assert one.status_code == two.status_code == 200
    assert one.json()["data"] == two.json()["data"]
    assert one.headers["Cache-Control"] == "no-store"
    assert post(client, notes, operator, {**sample, "body": "Khác"}).status_code == 409
    assert post(client, notes, operator, {"note_id": str(uuid4()), "body": "  "}).status_code == 422
    assert len(get(notes, operator).json()["data"]["items"]) == 1
    extra = {"note_id": str(uuid4()), "body": "Ghi chú QA thứ hai."}
    assert post(client, notes, operator, extra).status_code == 200
    note_page = get(notes, operator, limit=1).json()["data"]
    note_follow = get(notes, operator, cursor=note_page["next_cursor"], limit=1).json()["data"]
    assert [note["note_id"] for note in note_page["items"] + note_follow["items"]] == [extra["note_id"], sample["note_id"]]
    assert note_follow["next_cursor"] is None
    assert sample["body"] not in get(f"/calls/{call}", customer).text
    assert sample["body"] not in get(f"/handoffs/{ticket}", customer).text

    for item in (earlier, ticket):
        assert post(client, f"/operator/handoffs/{item}/resolve", operator, {
            "outcome": "RESUME_AGENT", "resolution_note": "",
        }).status_code == 200
    with connect() as db:
        db.execute(
            """UPDATE handoff_requests SET resolved_at=
               (((now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh')
               - interval '1 second' WHERE id=%s""", (earlier,),
        )
        db.execute(
            """UPDATE handoff_requests SET resolved_at=
               (((now() AT TIME ZONE 'Asia/Ho_Chi_Minh')::date)::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh')
               WHERE id=%s""", (ticket,),
        )
    history = get(assigned_path, operator, status="RESOLVED").json()["data"]["items"]
    assert [item["handoff_request_id"] for item in history] == [ticket, earlier]
    assert get("/operator/handoffs/today", operator).json()["data"]["resolved_count"] == 1
    assert get("/operator/handoffs/today", other).json()["data"]["resolved_count"] == 0
    assert get(notes, operator).json()["data"]["items"][-1] == one.json()["data"]
    assert post(client, notes, operator, sample).json()["data"] == one.json()["data"]
    assert post(client, notes, operator, {**sample, "note_id": str(uuid4())}).status_code == 409


def _measurement_snapshot():
    captured = now() - timedelta(seconds=10)
    return {
        "schema_version": 1,
        "source_id": "fixture",
        "region_code": get_settings().gsm_service_region,
        "captured_at": captured.isoformat(),
        "range_basis": "SOURCE_ESTIMATE",
        "price_basis": "PROJECT_DEMO",
        "vehicles": [{
            "vehicle_id": "synthetic-001",
            "service_code": "ECO",
            "model_code": "VF_MINIO_GREEN",
            "observed_at": captured.isoformat(),
            "status": "AVAILABLE",
            "battery_pct": 15,
            "remaining_range_m": 10_000,
            "reserve_m": 2_000,
            "lat": 21.02,
            "lng": 105.85,
        }],
    }


def _snapshot_bytes(snapshot):
    return json.dumps(snapshot).encode()


@pytest.mark.parametrize("case,message", [
    ("duplicate", "Duplicate vehicle"),
    ("future", "Snapshot capture time"),
    ("stale", "stale or future observation"),
    ("model", "invalid service/model"),
    ("status", "Invalid vehicle"),
    ("percent", "Invalid vehicle"),
    ("zero_battery", "positive range at zero battery"),
    ("range_units", "Invalid vehicle"),
    ("price_basis", "Invalid fleet snapshot"),
])
def test_fleet_import_rejects_invalid_observations(client, case, message):
    snapshot = _measurement_snapshot()
    vehicle = snapshot["vehicles"][0]
    if case == "duplicate":
        snapshot["vehicles"].append(vehicle)
    elif case == "future":
        snapshot["captured_at"] = (now() + timedelta(minutes=1)).isoformat()
    elif case == "stale":
        vehicle["observed_at"] = (now() - timedelta(minutes=16)).isoformat()
    elif case == "model":
        vehicle["model_code"] = "VF_FELIZ_S"
    elif case == "status":
        vehicle["status"] = "UNKNOWN"
    elif case == "percent":
        vehicle["battery_pct"] = 101
    elif case == "zero_battery":
        vehicle["battery_pct"] = 0
    elif case == "range_units":
        vehicle["remaining_range_m"] = "10 km"
    else:
        snapshot["price_basis"] = "PUBLIC_REFERENCE_ESTIMATE"
    with pytest.raises(ValueError, match=message), connect() as db:
        import_snapshot(db, _snapshot_bytes(snapshot), activate=True)
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM fleet_measurement_feeds").fetchone()["n"] == 0


def test_fleet_import_cutover_range_and_allocation_retry(client):
    snapshot = _measurement_snapshot()
    content = _snapshot_bytes(snapshot)
    pickup = {"location": {"lat": 21.03, "lng": 105.85}}
    with connect() as db:
        assert import_snapshot(db, content, validate_only=True) == "validated"
        assert db.execute("SELECT count(*) AS n FROM fleet_measurement_feeds").fetchone()["n"] == 0
        assert import_snapshot(db, content) == "staged"
        assert not candidate(db, 1, "ECO", pickup)["vehicle_ref"].startswith("OBS-")
        assert import_snapshot(db, content, activate=True) == "activated"
        assert candidate(db, 1, "ECO") is None
        assert candidate(db, 1, "BIKE", pickup) is None
        measured = candidate(db, 1, "ECO", pickup)
        assert measured["vehicle_ref"].startswith("OBS-")
        assert measured["approach_m"] > 0
        threshold = 10_000 - 2_000 - measured["approach_m"]
        assert candidate(db, threshold + 1, "ECO", pickup) is None
        assert allocate(db, threshold, "ECO", pickup) == measured

    with connect() as db:
        assert import_snapshot(db, content) == "unchanged"
        captured = now() - timedelta(seconds=1)
        snapshot["captured_at"] = captured.isoformat()
        snapshot["vehicles"][0]["observed_at"] = captured.isoformat()
        assert import_snapshot(db, _snapshot_bytes(snapshot)) == "imported and active"
        assert candidate(db, 1, "ECO", pickup) is None


def test_fleet_import_status_expiry_retirement_and_atomic_conflict(client):
    snapshot = _measurement_snapshot()
    primary = snapshot["vehicles"][0]
    secondary = {**primary, "vehicle_id": "synthetic-002", "status": "CHARGING"}
    snapshot["vehicles"].append(secondary)
    pickup = {"location": {"lat": 21.03, "lng": 105.85}}
    with connect() as db:
        assert import_snapshot(db, _snapshot_bytes(snapshot), activate=True) == "imported and active"
        assert candidate(db, 1, "ECO", pickup) is not None

    conflict = {**snapshot, "captured_at": (now() - timedelta(seconds=5)).isoformat(), "vehicles": [
        {**primary, "vehicle_id": "rollback-me"}, {**primary, "status": "BUSY"},
    ]}
    with connect() as db:
        with pytest.raises(ValueError, match="conflicting observation"):
            import_snapshot(db, _snapshot_bytes(conflict), validate_only=True)
        with pytest.raises(ValueError, match="conflicting observation"):
            import_snapshot(db, _snapshot_bytes(conflict))
        assert db.execute("SELECT count(*) AS n FROM fleet_vehicles WHERE observed_at IS NOT NULL").fetchone()["n"] == 2
        db.execute("""UPDATE fleet_vehicles SET observed_at=now()-interval '16 minutes'
                      WHERE observed_at IS NOT NULL AND available""")
        assert candidate(db, 1, "ECO", pickup) is None
        updated = {**snapshot, "captured_at": (now() - timedelta(seconds=1)).isoformat(), "vehicles": []}
        assert import_snapshot(db, _snapshot_bytes(updated)) == "imported and active"
        assert db.execute(
            "SELECT count(*) AS n FROM fleet_vehicles WHERE observed_at IS NOT NULL AND available"
        ).fetchone()["n"] == 0


def test_fleet_import_rechecks_no_vehicle_at_booking(client):
    customer = login(client, CUSTOMER)
    _, key, body = _screen_command(client, customer)
    snapshot = _measurement_snapshot()
    snapshot["vehicles"][0]["status"] = "OFFLINE"
    with connect() as db:
        import_snapshot(db, _snapshot_bytes(snapshot), activate=True)
    response = post(client, "/bookings", customer, body, key)
    assert response.status_code == 409
    assert validate(response, "/bookings")["error"]["code"] == "NO_VEHICLE"
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings").fetchone()["n"] == 0


def test_pickup_approach_keeps_measured_vehicle_position_private(client, monkeypatch):
    customer = login(client, CUSTOMER)
    _, key, body = _screen_command(client, customer)
    with connect() as db:
        import_snapshot(db, _snapshot_bytes(_measurement_snapshot()), activate=True)
    made = post(client, "/bookings", customer, body, key)
    assert made.status_code == 201, made.text
    booking = validate(made, "/bookings")["data"]
    assert booking["dispatch_snapshot"]["vehicle_source"] == "MEASURED_FLEET"
    with connect() as db:
        frozen = db.execute("""SELECT fleet_catalog_location IS NOT NULL AS frozen,fleet_catalog_location
            FROM bookings WHERE id=%s""", (booking["booking_id"],)).fetchone()
        assert frozen == {"frozen": True, "fleet_catalog_location": None}

    def no_provider(*_args):
        pytest.fail("Measured vehicle position must never be sent for routing")

    monkeypatch.setattr(providers, "route", no_provider)
    url = f"/api/v1/bookings/{booking['booking_id']}/pickup-approach"
    for legacy in (False, True):
        if legacy:
            with connect() as db:
                db.execute("UPDATE bookings SET fleet_catalog_location=NULL WHERE id=%s", (booking["booking_id"],))
        data = validate(client.get(url, headers=customer), "/bookings/{booking_id}/pickup-approach", "get")["data"]
        assert data == {"booking_id": booking["booking_id"], "status": "LOCATION_UNAVAILABLE", "vehicle_location": None,
                        "location_source": None, "map_route": None, "pickup_location": booking["pickup"]["location"]}
