"""Real PostgreSQL/REST workflows on VietMap v4 for addresses and both vehicle profiles.

All provider HTTP is synthetic and goes through the provider_http.send seam.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import quote as urlquote
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
from argon2 import PasswordHasher
from psycopg import sql
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from eval.release.transcript_driver import AnnotatedUnderstanding
from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph, VoiceScope
from src.config import get_settings
from src.gsm import auth, bookings, idempotency, provider_http, quotes, voice
from src.gsm.agent_tools import tools_for_turn
from src.gsm.auth import GsmError, now
from src.gsm.db import connect, migrate, migration_files, seed
from src.gsm.dispatch import dispatch_one
from src.gsm.state import digest, initial_snapshot
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.host import GsmVoiceStore
from tests.test_api.test_gsm_postgres import (
    CUSTOMER,
    OPERATOR,
    PASSWORD,
    create_call,
    handoff_for,
    login,
    post,
    single_car_class,
    validate,
)
from tests.test_api.test_gsm_postgres import (
    client as _postgres_client,
)

client = _postgres_client
CAR_LINE = [[105.85, 21.03], [105.855, 21.035], [105.86, 21.04]]
BIKE_LINE = [[105.85, 21.03], [105.853, 21.036], [105.86, 21.04]]


@pytest.fixture(autouse=True)
def _single_car_class(client):
    # These flow tests predate seat classes; test_gsm_postgres covers ECO/CAR5/CAR7 together.
    single_car_class()


class Maps(list):
    """Recorded provider calls as (kind, method, url, body, params); kind is
    SEARCH, REVERSE, DRIVE or TWO_WHEELER. ``fail[kind]`` returns a response instead."""

    def __init__(self):
        super().__init__()
        self.fail = {}
        self.places = {}

    def modes(self):
        return [call[0] for call in self if call[0] in ("DRIVE", "TWO_WHEELER")]


def _kind(url, params):
    if "/autocomplete/v4" in url:
        return "SEARCH"
    if "/place/v4" in url:
        return "PLACE"
    if "/reverse/v4" in url:
        return "REVERSE"
    assert url == "https://maps.vietmap.vn/api/route/v4"
    return {"car": "DRIVE", "motorcycle": "TWO_WHEELER"}[params["vehicle"]]


def _reply(method, url, status, data):
    return httpx.Response(status, json=data, request=httpx.Request(method, url))


def quota(method, url):
    return _reply(method, url, 429, {"message": "Too Many Requests"})


def no_route(method, url):
    return _reply(method, url, 200, {"code": "ZERO_RESULTS", "paths": []})


@pytest.fixture
def maps(monkeypatch, client):
    monkeypatch.setattr(auth, "_attempts", {})
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_map_provider", "VIETMAP")
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "NONVOICE_PILOT")
    monkeypatch.setattr(settings, "vietmap_api_key", SecretStr("pk.synthetic-test-only"))
    calls = Maps()

    def send(method, url, *, headers, body, params):
        kind = _kind(url, params)
        calls.append((kind, method, url, body, params))
        if kind in calls.fail:
            return calls.fail[kind](method, url)
        if kind == "SEARCH":
            query = params["text"]
            name = query if query in {"Hồ Gươm", "Ga Hà Nội"} else "Synthetic public place"
            ref = "auto:synthetic-place"
            calls.places[ref] = {"display": name, "city": "Thành phố Hà Nội", "lat": 21.03, "lng": 105.85}
            data = [{"ref_id": ref, "name": name, "display": name, "boundaries": [{"type": 0, "name": "Hà Nội"}]}]
        elif kind == "PLACE":
            data = calls.places[params["refid"]]
        elif kind == "REVERSE":
            data = [{"ref_id": "reverse:synthetic-nearby", "display": "Synthetic nearby label"}]
        else:
            car = kind == "DRIVE"
            route = {"distance": 9000 if car else 5000, "time": 1200000 if car else 600000,
                     "points_encoded": False, "points": [[lat, lng] for lng, lat in (CAR_LINE if car else BIKE_LINE)]}
            data = {"code": "OK", "paths": [route]}
        return _reply(method, url, 200, data)

    monkeypatch.setattr(provider_http, "send", send)
    return calls


def route_call(client, customer, *, booking_for="SELF"):
    call = create_call(client, customer, "LIVE")
    revision = 0
    if booking_for == "OTHER":
        context = post(
            client, f"/calls/{call}/booking-context", customer, {"booking_for": "OTHER", "expected_context_revision": 0}
        )
        assert context.status_code == 200, context.text
        revision += 1
    pair = {}
    for slot in ("PICKUP", "DROPOFF"):
        response = post(
            client,
            f"/calls/{call}/address-candidates",
            customer,
            {"slot": slot, "query": "synthetic public place", "expected_context_revision": revision},
        )
        assert response.status_code == 200, response.text
        data = validate(response, "/calls/{call_id}/address-candidates")["data"]
        revision = data["context_revision"]
        pair[slot.lower() + "_candidate_id"] = data["candidates"][0]["candidate_id"]
    response = post(
        client, f"/calls/{call}/route-confirmations", customer, {**pair, "expected_context_revision": revision}
    )
    assert response.status_code == 200, response.text
    return call, revision + 1


def quote_call(client, customer, call, revision, key=None):
    response = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": revision}, key)
    assert response.status_code == 201, response.text
    return validate(response, "/calls/{call_id}/quotes")["data"]


@pytest.mark.parametrize(("case_id", "provider_failure"), [
    ("offer-pickup-book-02-omitted", False),
    ("offer-dropoff-book-06-omitted", False),
    ("offer-dropoff-book-10-omitted", False),
    ("offer-vague-pickup-omitted", False),
    ("offer-pickup-book-02-omitted", True),
])
def test_frozen_offer_correction_on_postgres(client, maps, monkeypatch, case_id, provider_failure):
    root = Path(__file__).resolve().parents[2] / "eval"
    bundle = root / "voice/offer-corrections-deepseek"
    frozen = next(r for r in json.loads((bundle / "cases.json").read_bytes()) if r["case_id"] == case_id)
    outcomes = json.loads((bundle / "outcomes.json").read_bytes())
    observation = next(r for r in outcomes if r["case_id"] == case_id)
    outcome = observation["integrated"]
    dataset = root / "datasets/vn-transcript-v1/offer-corrections.jsonl"
    case = next(c for c in map(json.loads, dataset.read_bytes().splitlines()) if c["case_id"] == case_id)
    setup, correction = case["turns"][:3], case["turns"][3]
    assert (correction["id"], correction["text"]) == (frozen["final_turn_id"], frozen["transcript"])

    # Closed catalog with distinct provider references and locations. Route HTTP uses the maps fixture.
    def lookup(text, _slot, query):
        if provider_failure and text == correction["text"]:
            raise GsmError(503, "PROVIDER_UNAVAILABLE", "Fixture")
        index = case["places"].index(query)
        return [{"display_address": query, "provider": "VIETMAP", "place_ref": f"qa:{index}",
                 "location": {"lat": 21.03 + index * 0.004, "lng": 105.848 + index * 0.004}}], None

    monkeypatch.setattr(get_settings(), "gsm_manual_input_policy", "VOICE_FIRST")
    customer = login(client, CUSTOMER)
    actor = UUID(client.get("/api/v1/auth/me", headers=customer).json()["data"]["user_id"])
    call = UUID(create_call(client, customer, "LIVE"))
    annotations = AnnotatedUnderstanding()
    cached = Mock(return_value=frozen["interpretation"])

    def interpret(text, context):
        return cached(text, context) if text == correction["text"] else annotations(text, context)

    backend = GsmVoiceBackend()
    graph = VoiceBookingGraph(interpret, backend, address_lookup=lookup, verify_booking_consent=lambda *_: "UNCERTAIN")
    attempted = Mock(wraps=bookings.create_booking)
    monkeypatch.setattr(bookings, "create_booking", attempted)
    for step in setup:
        annotations.raw = step["input"]
        turn = FinalTurn(actor, call, 0, uuid4(), step["text"])
        reply = graph.run(turn)
        if reply.presentation:
            response_id = uuid4()
            assert graph.playback_finished(turn, response_id, reply.presentation)
    before = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    old = before["state_snapshot"]
    quote_id, offer_id = old["current_quote_id"], old["current_confirmation_request_id"]
    assert {s: old["route"][s]["display_address"] for s in ("pickup", "dropoff")} == observation["prior_endpoints"]
    assert reply.presentation.binding["purpose"] == "BOOKING"
    assert reply.presentation.binding["confirmation_request_id"] == offer_id
    old_presentation = reply.presentation
    with connect() as db:
        receipt, = db.execute(
            """SELECT payload_redacted FROM call_events WHERE call_session_id=%s
               AND event_type='internal.presentation.completed' AND payload_redacted->>'purpose'='BOOKING'""",
            (call,),
        ).fetchall()
    assert receipt["payload_redacted"] == {
        **reply.presentation.binding, "channel": "AUDIO", "completed": True, "response_id": str(response_id),
    }

    confirm = Mock(wraps=backend.confirm)
    monkeypatch.setattr(backend, "confirm", confirm)
    reply = graph.run(FinalTurn(actor, call, 0, uuid4(), correction["text"]))
    cached.assert_called_once()
    confirm.assert_not_called()
    attempted.assert_not_called()
    after = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    state = after["state_snapshot"]
    if provider_failure:
        assert reply.presentation is None
        assert after["context_revision"] == before["context_revision"]
        assert state == {**old, "current_confirmation_request_id": None, "workflow_state": "PRESENTING_OPTIONS"}
        scope = VoiceScope(actor, call, 0)
        rebuilt = VoiceBookingGraph(interpret, backend, address_lookup=lookup)
        assert rebuilt.screen_booking_reply(scope, after["context_revision"], offer_id) is None
        with pytest.raises(GsmError):
            backend.present(scope, uuid4(), old_presentation)
        saved_offer = client.get(f"/api/v1/confirmation-requests/{offer_id}", headers=customer).json()["data"]
        assert saved_offer["status"] == "INVALIDATED"
        with connect() as db:
            assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0
        return
    assert state["route"]["confirmed"] == outcome["route_confirmed"]
    if correction["id"] == "clarify":
        assert state == old and after["context_revision"] == before["context_revision"]
        assert reply.presentation is None
    else:
        assert state["current_confirmation_request_id"] is None and state["current_quote_id"] is None
        assert after["context_revision"] > before["context_revision"]
        assert reply.presentation.binding["purpose"] == "ROUTE"
    for slot, retained in outcome["retained"].items():
        candidates = state["candidate_sets"][slot]
        if reply.presentation:
            shown_id = reply.presentation.binding[f"{slot}_candidate_id"]
            shown, = (c for c in candidates["candidates"] if c["candidate_id"] == shown_id)
            assert shown["address"]["display_address"] == outcome[slot]
            if state["route"][slot]:
                assert state["route"][slot]["display_address"] == outcome[slot]
        if retained:
            assert candidates == old["candidate_sets"][slot] and state["route"][slot] == old["route"][slot]
        else:
            assert candidates["candidate_set_id"] != old["candidate_sets"][slot]["candidate_set_id"]
            assert [c["address"]["display_address"] for c in candidates["candidates"]] == [outcome[slot]]
    with connect() as db:
        quote = db.execute("SELECT status FROM quotes WHERE id=%s", (quote_id,)).fetchone()
        offer = db.execute("SELECT status FROM confirmation_requests WHERE id=%s", (offer_id,)).fetchone()
        assert (quote["status"], offer["status"]) == (outcome["old_quote_status"], outcome["old_offer_status"])
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0
    assert reply.text == outcome["reply"]


@pytest.mark.parametrize("with_booking_offer", [False, True])
def test_voice_fare_reads_maps_and_pricing_without_writing_the_booking_draft(client, maps, with_booking_offer):
    customer = login(client, CUSTOMER)
    offer = None
    if with_booking_offer:
        call, revision = route_call(client, customer)
        quote = quote_call(client, customer, call, revision)
        bike = next(i for i, option in enumerate(quote["options"]) if option["vehicle_category"] == "MOTORBIKE")
        offer = confirmation(client, customer, call, revision, quote, bike)
    else:
        call = create_call(client, customer, "LIVE")
    call_id = UUID(call)
    with connect() as db:
        before = db.execute("SELECT * FROM call_sessions WHERE id=%s", (call_id,)).fetchone()
    text = "Hỏi giá ô tô từ Hồ Gươm đến Ga Hà Nội"
    graph = VoiceBookingGraph(lambda transcript, _: {
        "evidence": transcript, "intent": "FARE", "action": "CONTINUE",
        "pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội",
        "booking_consent": {"act": "NONE", "target": None, "evidence": None},
        "vehicle_update": {"operation": "SET", "category": "CAR", "option_id": None, "evidence": "ô tô"},
    }, GsmVoiceBackend())
    if offer:
        scope = VoiceScope(before["customer_id"], call_id, before["audio_epoch"])
        readback = graph.screen_booking_reply(scope, revision, offer["confirmation_request_id"])
        assert graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation)
    maps.clear()
    reply = graph.run(FinalTurn(before["customer_id"], call_id, before["audio_epoch"], uuid4(), text))

    assert reply.presentation is None
    assert "khoảng tám mươi chín nghìn đồng" in reply.text
    assert [row[0] for row in maps] == ["SEARCH", "PLACE", "SEARCH", "PLACE", "DRIVE"]
    with connect() as db:
        assert db.execute("SELECT * FROM call_sessions WHERE id=%s", (call_id,)).fetchone() == before
        assert db.execute("SELECT count(*) AS n FROM quotes WHERE call_session_id=%s", (call_id,)).fetchone()["n"] == int(with_booking_offer)
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call_id,)).fetchone()["n"] == 0


def test_quote_after_bike_preview_and_requote_checks_current_fleet(client, maps):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    response = post(client, f"/calls/{call}/route-preview", customer,
                    {"vehicle_category": "MOTORBIKE", "expected_context_revision": revision})
    assert response.status_code == 200, response.text
    first = quote_call(client, customer, call, revision)
    assert {o["vehicle_category"] for o in first["options"]} == {"CAR", "MOTORBIKE"}
    assert sorted(maps.modes()) == ["DRIVE", "TWO_WHEELER", "TWO_WHEELER"]
    with connect() as db:
        db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_category='MOTORBIKE'")
        db.execute("""INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
                      SELECT gen_random_uuid(),id,'updated-test-fare','HANOI','{"base_vnd":21000,"per_km_vnd":0}',now()
                      FROM service_types WHERE vehicle_category='CAR'""")
    second = quote_call(client, customer, call, revision)
    assert second["quote_id"] != first["quote_id"]
    assert {o["vehicle_category"] for o in second["options"]} == {"CAR"}
    assert second["options"][0]["fare_vnd"] == 21000
    assert maps.modes().count("DRIVE") == 2 and maps.modes().count("TWO_WHEELER") == 3


def confirmation(client, customer, call, revision, quote, index):
    response = post(
        client,
        f"/calls/{call}/confirmation-requests",
        customer,
        {
            "quote_id": quote["quote_id"],
            "selected_option_id": quote["options"][index]["option_id"],
            "expected_context_revision": revision,
        },
    )
    assert response.status_code == 201, response.text
    return validate(response, "/calls/{call_id}/confirmation-requests")["data"]


def present(client, customer, data, revision):
    response = post(
        client,
        f"/confirmation-requests/{data['confirmation_request_id']}/presentations",
        customer,
        {"summary_hash": data["summary_hash"], "expected_context_revision": revision},
    )
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("first", ["decline", "button", "replacement"])
def test_voice_decline_and_desktop_use_the_same_current_offer(client, maps, first):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    offer = confirmation(client, customer, call, revision, quote, 0)
    key = offer["confirmation_request_id"]
    present(client, customer, offer, revision)
    before = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    with connect() as db:
        scope_row = db.execute("SELECT customer_id,audio_epoch FROM call_sessions WHERE id=%s", (call,)).fetchone()
        cursor = db.execute("SELECT max(seq) AS seq FROM call_events WHERE call_session_id=%s", (call,)).fetchone()["seq"]
    enter, resume = Event(), Event()

    def interpret(text, _):
        enter.set()
        assert resume.wait(8)
        return {
            "intent": "CONTINUE", "evidence": text,
            "booking_consent": {"act": "REJECT", "target": "BOOKING_OFFER", "evidence": text},
            "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None},
        }

    def desktop_click():
        return post(client, "/bookings", customer, {
            "confirmation_request_id": key, "expected_context_revision": revision,
        }, key)

    scope = VoiceScope(call_id=UUID(call), **scope_row)
    graph = VoiceBookingGraph(interpret, GsmVoiceBackend())
    presented = graph.screen_booking_reply(scope, revision, key)
    assert graph.screen_booking_playback_finished(scope, uuid4(), presented.presentation)
    turn = FinalTurn(turn_id=uuid4(), transcript="Thôi, đừng đặt chuyến này.", call_id=scope.call_id, **scope_row)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(graph.run, turn)
        try:
            assert enter.wait(5)
            if first == "button":
                clicked = desktop_click()
                assert clicked.status_code == 201, clicked.text
            elif first == "replacement":
                replacement = confirmation(client, customer, call, revision, quote, 1)
        finally:
            resume.set()
        reply = pending.result(timeout=12)

    current = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    state = current["state_snapshot"]
    assert current["context_revision"] == revision
    assert state["route"] == before["state_snapshot"]["route"]
    assert state["current_quote_id"] == quote["quote_id"]
    assert reply.presentation is None
    if first == "button":
        booking = clicked.json()["data"]
        assert state["current_booking_id"] == booking["booking_id"]
        assert "Mã chuyến đang hiện trên màn hình" in reply.text and "đã dừng" not in reply.text
        assert reply.completed_booking_id == booking["booking_id"]
        assert desktop_click().content == clicked.content
    elif first == "replacement":
        assert state["current_confirmation_request_id"] == replacement["confirmation_request_id"]
        assert state["current_booking_id"] is None and "đã dừng" not in reply.text
    else:
        assert state["current_confirmation_request_id"] is None
        assert state["workflow_state"] == "PRESENTING_OPTIONS" and "đã dừng" in reply.text
        assert client.get(f"/api/v1/quotes/{quote['quote_id']}", headers=customer).json()["data"]["status"] == "READY"
        assert client.get(f"/api/v1/confirmation-requests/{key}", headers=customer).json()["data"]["status"] == "INVALIDATED"
        clicked = desktop_click()
        assert clicked.status_code == 409 and clicked.json()["error"]["code"] == "STALE_CONTEXT"
        with connect() as db:
            state_events = db.execute(
                "SELECT payload_redacted FROM call_events WHERE call_session_id=%s AND seq>%s AND event_type=%s",
                (call, cursor, "server.state.updated"),
            ).fetchall()
            assert state_events == [{"payload_redacted": {
                "resource": "CALL", "context_revision": revision, "audio_epoch": scope.audio_epoch,
            }}]
            assert db.execute("SELECT 1 FROM idempotency_records WHERE operation='CREATE_BOOKING' AND key=%s",
                              (key,)).fetchone() is None
        second = confirmation(client, customer, call, revision, quote, 0)
        assert second["status"] == "PENDING" and second["confirmation_request_id"] != key
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == (
            1 if first == "button" else 0
        )


@pytest.mark.parametrize("fault", ["before-commit", "after-commit"])
def test_voice_can_distinguish_rollback_from_lost_commit_result(client, maps, monkeypatch, fault):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    offer = confirmation(client, customer, call, revision, quote, 0)
    key = offer["confirmation_request_id"]
    with connect() as db:
        scope_row = db.execute("SELECT customer_id,audio_epoch FROM call_sessions WHERE id=%s", (call,)).fetchone()
    scope = VoiceScope(call_id=UUID(call), **scope_row)
    graph = VoiceBookingGraph(lambda text, _: {
        "evidence": text, "intent": "CONTINUE", "action": "CONFIRM",
        "booking_consent": {"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": text},
        "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None},
    }, GsmVoiceBackend(), verify_booking_consent=lambda *_: "AUTHORIZE")
    readback = graph.screen_booking_reply(scope, revision, key)
    assert graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation)

    create = voice.create_booking
    get_operation = idempotency.get_operation
    attempts, lookups = [], []
    lose_result = False

    def record_booking(db, actor, body, receipt):
        nonlocal lose_result
        attempts.append(body["confirmation_request_id"])
        result = create(db, actor, body, receipt)
        if len(attempts) == 1:
            if fault == "before-commit":
                raise psycopg.OperationalError("Fixture connection lost before commit.")
            lose_result = True
        return result

    @contextmanager
    def booking_connection():
        nonlocal lose_result
        with connect() as db:
            yield db
        if lose_result:
            lose_result = False
            raise psycopg.OperationalError("Fixture acknowledgement lost after commit.")

    def check_operation(db, actor, operation, operation_key):
        lookups.append(operation_key)
        if len(lookups) == 1:
            raise psycopg.OperationalError("Fixture reconciliation connection unavailable once.")
        return get_operation(db, actor, operation, operation_key)

    monkeypatch.setattr("src.services.voice_booking.gsm_backend.connect", booking_connection)
    monkeypatch.setattr(voice, "create_booking", record_booking)
    monkeypatch.setattr(idempotency, "get_operation", check_operation)

    def booking_turn(text):
        return FinalTurn(turn_id=uuid4(), transcript=text, call_id=scope.call_id, **scope_row)

    first = graph.run(booking_turn("Có, đặt chuyến này."))
    assert first.presentation is None
    if fault == "before-commit":
        assert "chưa gửi được xác nhận" in first.text
        assert not lookups
        with connect() as db:
            assert db.execute("SELECT 1 FROM bookings WHERE call_session_id=%s", (call,)).fetchone() is None
            assert db.execute("SELECT 1 FROM idempotency_records WHERE operation='CREATE_BOOKING' AND key=%s",
                              (key,)).fetchone() is None
        retry = booking_turn("Có, đặt chuyến này.")
        renewed = graph.run(retry)
        assert renewed.presentation.binding == readback.presentation.binding
        assert graph.playback_finished(retry, uuid4(), renewed.presentation)
        final = graph.run(booking_turn("Có, đặt chuyến này."))
        assert attempts == [key, key]
    else:
        assert "đang kiểm tra kết quả" in first.text
        assert lookups == [key]
        final = graph.run(booking_turn("Chuyến xe đã đặt được chưa?"))
        assert lookups == [key, key] and attempts == [key]

    with connect() as db:
        saved, = db.execute("SELECT id,booking_code FROM bookings WHERE call_session_id=%s", (call,)).fetchall()
        assert db.execute("SELECT status FROM idempotency_records WHERE operation='CREATE_BOOKING' AND key=%s",
                          (key,)).fetchone() == {"status": "SUCCEEDED"}
    snapshot = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]["state_snapshot"]
    assert snapshot["current_booking_id"] == str(saved["id"])
    assert "Mã chuyến đang hiện trên màn hình" in final.text
    assert final.completed_booking_id == str(saved["id"])


@pytest.mark.parametrize("category", ["CAR", "MOTORBIKE"])
def test_quote_receipt_immediate_history_rebook_and_immutable_replay(client, maps, category):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer, booking_for="OTHER")
    key = str(uuid4())
    quote = quote_call(client, customer, call, revision, key)
    assert quote["booking_for"] == "OTHER"
    assert len(quote["options"]) == 2
    assert {a["vehicle_category"]: a["status"] for a in quote["availability"]} == {
        "CAR": "READY",
        "MOTORBIKE": "READY",
    }
    assert sorted(maps.modes()) == ["DRIVE", "TWO_WHEELER"]
    assert all(o["map_route"] is None for o in quote["options"])
    projected = client.get(f"/api/v1/quotes/{quote['quote_id']}", headers=customer)
    projection = validate(projected, "/quotes/{quote_id}", "get")["data"]
    drawn = [o["map_route"] for o in projection["options"]]
    assert [(m["provider"], m["profile"]) for m in drawn] == [
        ("VIETMAP", "vietmap/car"),
        ("VIETMAP", "vietmap/motorcycle"),
    ]
    assert [m["geometry"]["coordinates"] for m in drawn] == [CAR_LINE, BIKE_LINE]
    replay = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": revision}, key)
    assert replay.headers["Idempotency-Replayed"] == "true"
    assert replay.json()["data"] == quote
    assert len(maps) == 6  # two Autocomplete/Place pairs and two modes; no I/O on GET/replay
    chosen = next(i for i, o in enumerate(quote["options"]) if o["vehicle_category"] == category)
    data = confirmation(client, customer, call, revision, quote, chosen)
    assert data["booking_for"] == "OTHER" and data["vehicle_category"] == category
    present(client, customer, data, revision)
    booking_key = data["confirmation_request_id"]
    body = {"confirmation_request_id": booking_key, "expected_context_revision": revision}
    with connect() as db:
        # Booking must use the selected option's distance even if the deprecated summary differs.
        db.execute("UPDATE quotes SET distance_m=999999 WHERE id=%s", (quote["quote_id"],))
    pending = post(client, "/bookings", customer, body, booking_key)
    assert pending.status_code == 201, pending.text
    booking = validate(pending, "/bookings")["data"]
    operation = client.get(f"/api/v1/operations/{booking_key}?operation=CREATE_BOOKING", headers=customer)
    assert operation.json()["data"]["status"] == "SUCCEEDED"
    assert booking["status"] == "CONFIRMED"
    for suffix, edit in [("booking-context", {"booking_for": "SELF"}), ("location-candidates", location_body())]:
        edit["expected_context_revision"] = revision
        assert post(client, f"/calls/{call}/{suffix}", customer, edit).status_code == 409
    with connect() as db:
        payloads = db.execute("SELECT response_body FROM idempotency_records WHERE key=%s", (key,)).fetchone()
        assert "LineString" not in json.dumps(payloads)
    assert not dispatch_one()
    current = client.get(f"/api/v1/bookings/{booking['booking_id']}", headers=customer)
    saved = validate(current, "/bookings/{booking_id}", "get")["data"]
    assert saved["status"] == "CONFIRMED"
    with connect() as db:
        allocated = db.execute(
            "SELECT vehicle_category, available FROM fleet_vehicles WHERE vehicle_ref=%s",
            (saved["dispatch_snapshot"]["vehicle_ref"],),
        ).fetchone()
    assert (allocated["vehicle_category"], allocated["available"]) == (category, False)
    assert saved["route"] == quote["options"][chosen]["route"]
    assert post(client, "/bookings", customer, body, booking_key).content == pending.content
    historical_provider = "MAPBOX" if category == "CAR" else "VALHALLA"
    with connect() as db:
        if category == "CAR":
            db.execute(
                """UPDATE quotes SET pickup = pickup || %s::jsonb WHERE id = %s""",
                (Jsonb({"provider": "MAPBOX", "place_ref": "mapbox.legacy-pickup"}), quote["quote_id"]),
            )
        db.execute(
            "UPDATE quote_options SET route_metrics = route_metrics || %s::jsonb WHERE id = %s",
            (Jsonb({"provider": historical_provider}), quote["options"][chosen]["option_id"]),
        )
    old = client.get(f"/api/v1/bookings/{booking['booking_id']}", headers=customer)
    saved = validate(old, "/bookings/{booking_id}", "get")["data"]
    assert saved["route"]["provider"] == historical_provider
    assert saved["booking_code"] == booking["booking_code"] and saved["fare_vnd"] == booking["fare_vnd"]

    before_rebook = len(maps)
    target = create_call(client, customer, "LIVE")
    rebook = post(
        client,
        f"/bookings/{booking['booking_id']}/rebook",
        customer,
        {"call_session_id": target, "expected_context_revision": 0},
    )
    rebooking = validate(rebook, "/bookings/{booking_id}/rebook")["data"]
    state = rebooking["state_snapshot"]
    assert state["booking_for"] == "OTHER"
    assert not state["route"]["confirmed"] and state["current_quote_id"] is None
    assert state["route"]["pickup"]["source"] == "REBOOK"
    history = client.get("/api/v1/bookings", headers=customer).json()["data"]["items"]
    assert next(b for b in history if b["booking_id"] == booking["booking_id"])["route"] == saved["route"]
    if category == "CAR":
        assert state["route"]["pickup"]["place_ref"] == "mapbox.legacy-pickup"
        pair = {slot + "_candidate_id": items["candidates"][0]["candidate_id"]
                for slot, items in state["candidate_sets"].items()}
        rev = rebooking["context_revision"]
        confirmed = post(client, f"/calls/{target}/route-confirmations", customer, {**pair, "expected_context_revision": rev})
        assert confirmed.status_code == 200
        fresh = quote_call(client, customer, target, rev + 1)
        assert fresh["options"][0]["route"]["provider"] == "VIETMAP"
        assert sorted(kind for kind, *_ in maps[before_rebook:]) == ["DRIVE", "TWO_WHEELER"]


def location_body():
    return {
        "location": {"lat": 21.0301, "lng": 105.8501},
        "accuracy_m": 20,
        "observed_at": now().isoformat(),
        "expected_context_revision": 0,
    }


def test_location_proposal_reset_noop_replay_permissions_and_operation(client, maps):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, "LIVE")
    body, key = location_body(), str(uuid4())
    path = f"/calls/{call}/location-candidates"
    response = post(client, path, customer, body, key)
    assert response.status_code == 200, response.text
    data = validate(response, "/calls/{call_id}/location-candidates")["data"]
    assert data["slot"] == "PICKUP"
    assert data["candidates"][0]["address"]["location"] == body["location"]
    assert data["candidates"][0]["address"]["source"] == "DEVICE_LOCATION"
    assert post(client, path, customer, body, key).content == response.content
    assert post(client, path, customer, {**body, "accuracy_m": 10}, key).status_code == 409
    assert [call[0] for call in maps] == ["REVERSE"]
    operation = client.get(f"/api/v1/operations/{key}?operation=SUGGEST_PICKUP_LOCATION", headers=customer)
    assert operation.json()["data"]["resource_type"] == "CALL"
    context_path = f"/calls/{call}/booking-context"
    unchanged = post(client, context_path, customer, {"booking_for": "SELF", "expected_context_revision": 1})
    assert unchanged.json()["data"]["context_revision"] == 1
    assert unchanged.json()["data"]["state_snapshot"]["candidate_sets"]["pickup"]
    context_key = str(uuid4())
    edit = {"booking_for": "OTHER", "expected_context_revision": 1}
    changed = post(client, context_path, customer, edit, context_key)
    state = validate(changed, "/calls/{call_id}/booking-context")["data"]["state_snapshot"]
    assert state["candidate_sets"] == {"pickup": None, "dropoff": None}
    assert state["route"] == {"pickup": None, "dropoff": None, "confirmed": False, "confirmed_context_revision": None}
    assert state["current_quote_id"] is None and state["current_confirmation_request_id"] is None
    assert post(client, context_path, customer, edit, context_key).content == changed.content
    assert post(client, path, customer, {**body, "expected_context_revision": 2}).status_code == 409
    assert post(client, path, operator, {**body, "expected_context_revision": 2}).status_code == 404
    result = client.get(f"/api/v1/operations/{context_key}?operation=UPDATE_BOOKING_CONTEXT", headers=customer)
    assert result.json()["data"]["resource_type"] == "CALL"
    assert [call[0] for call in maps] == ["REVERSE"]


@pytest.mark.parametrize(
    "edit",
    [
        {"accuracy_m": 201},
        {"accuracy_m": float("inf")},
        {"observed_at": (now() - timedelta(seconds=121)).isoformat()},
        {"future_offset_s": 40},
        {"location": {"lat": 11.56, "lng": 104.93}},
        {"location": {"lat": 91, "lng": 105}},
    ],
)
def test_invalid_location_does_not_call_provider_or_mutate(client, maps, edit):
    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    if "future_offset_s" in edit:
        edit = {"observed_at": (now() + timedelta(seconds=edit["future_offset_s"])).isoformat()}
    response = client.post(
        f"/api/v1/calls/{call}/location-candidates",
        headers={**customer, "Idempotency-Key": str(uuid4()), "Content-Type": "application/json"},
        content=json.dumps({**location_body(), **edit}),
    )
    assert response.status_code == 422
    assert not maps
    assert client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]["context_revision"] == 0


@pytest.mark.parametrize(
    "kind,change", [("location", "edit"), ("location", "handoff"), ("quote", "edit"), ("quote", "handoff")]
)
def test_late_provider_result_cannot_win_context_or_handoff(client, maps, monkeypatch, kind, change):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer) if kind == "quote" else (create_call(client, customer, "LIVE"), 0)
    entered, release = Event(), Event()
    original = provider_http.send

    def delayed(*args, **kwargs):
        entered.set()
        assert release.wait(8)
        return original(*args, **kwargs)

    monkeypatch.setattr(provider_http, "send", delayed)
    body = {"expected_context_revision": revision} if kind == "quote" else location_body()
    suffix = "quotes" if kind == "quote" else "location-candidates"
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(post, client, f"/calls/{call}/{suffix}", customer, body)
        try:
            assert entered.wait(5)
            if change == "edit":
                edit = post(
                    client,
                    f"/calls/{call}/booking-context",
                    customer,
                    {"booking_for": "OTHER", "expected_context_revision": revision},
                )
            else:
                edit = post(
                    client,
                    f"/calls/{call}/handoffs",
                    customer,
                    {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": revision},
                )
            assert edit.status_code in {200, 201}, edit.text
        finally:
            release.set()
        response = future.result(timeout=12)
    assert response.status_code == 409, response.text
    with connect() as db:
        assert db.execute("SELECT count(*) n FROM quotes WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0
    current = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    assert current["state_snapshot"]["current_quote_id"] is None
    assert current["status"] == ("ACTIVE" if change == "edit" else "WAITING_HUMAN")


@pytest.mark.parametrize("race", ["before-provider", "during-provider"])
@pytest.mark.parametrize("expired_quote", [False, True])
def test_voice_quote_keeps_a_new_desktop_quote_and_selection(client, maps, monkeypatch, race, expired_quote):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    if expired_quote:
        old_quote = quote_call(client, customer, call, revision)
        with connect() as db:
            db.execute("UPDATE quotes SET expires_at=now() WHERE id=%s", (old_quote["quote_id"],))

    entered, release = Event(), Event()
    name = "prepare" if race == "before-provider" else "_quote_routes"
    original = getattr(quotes, name)

    def delayed(*args, **kwargs):
        if kwargs.get("trusted_voice") or (race == "during-provider" and args[3]):
            entered.set()
            assert release.wait(8)
        return original(*args, **kwargs)

    monkeypatch.setattr(quotes, name, delayed)
    with connect() as db:
        row = db.execute("SELECT customer_id,audio_epoch FROM call_sessions WHERE id=%s", (call,)).fetchone()
    graph = VoiceBookingGraph(lambda transcript, _: {
        "evidence": transcript, "intent": "BOOK", "action": "CONTINUE",
        "booking_consent": {"act": "NONE", "target": None, "evidence": None},
        "vehicle_update": {"operation": "SET", "category": "MOTORBIKE", "option_id": None,
                           "evidence": "xe máy"},
    }, GsmVoiceBackend())
    turn = FinalTurn(row["customer_id"], UUID(call), row["audio_epoch"], uuid4(), "Tôi muốn đặt xe máy.")
    modes_before = len(maps.modes())
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(graph.run, turn)
        try:
            assert entered.wait(5)
            desktop_quote = quote_call(client, customer, call, revision)
            car = next(i for i, option in enumerate(desktop_quote["options"]) if option["vehicle_category"] == "CAR")
            desktop_confirmation = confirmation(client, customer, call, revision, desktop_quote, car)
        finally:
            release.set()
        reply = pending.result(timeout=12)

    current = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    assert current["context_revision"] == revision
    assert current["state_snapshot"]["current_quote_id"] == desktop_quote["quote_id"]
    assert current["state_snapshot"]["current_confirmation_request_id"] == desktop_confirmation["confirmation_request_id"]
    assert reply.presentation is None
    assert "ô tô" in reply.text.casefold() and "xe máy" in reply.text.casefold()
    assert len(maps.modes()) - modes_before == (2 if race == "before-provider" else 4)
    with connect() as db:
        saved = db.execute("SELECT id,status FROM quotes WHERE call_session_id=%s", (call,)).fetchall()
        assert len(saved) == 1 + expired_quote
        assert {str(item["id"]) for item in saved if item["status"] == "READY"} == {desktop_quote["quote_id"]}
        saved_confirmation = db.execute(
            "SELECT status,selected_option_id FROM confirmation_requests WHERE id=%s",
            (desktop_confirmation["confirmation_request_id"],),
        ).fetchone()
        assert saved_confirmation == {"status": "PENDING", "selected_option_id": UUID(desktop_quote["options"][car]["option_id"])}
        assert db.execute("SELECT count(*) n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0


def test_concurrent_voice_quote_replays_the_same_turn_after_quote_pointer_changes(client, maps, monkeypatch):
    call, revision = route_call(client, login(client, CUSTOMER))
    with connect() as db:
        row = db.execute("SELECT customer_id,audio_epoch FROM call_sessions WHERE id=%s", (call,)).fetchone()
    tool = next(tool for tool in tools_for_turn(call_id=UUID(call), final_turn_id=uuid4(), **row)
                if tool.name == "quote_ride")
    arguments = {"expected_context_revision": revision, "expected_current_quote_id": None}
    entered, release = Event(), Event()
    original = quotes.prepare

    def delay_first(*args, **kwargs):
        if not entered.is_set():
            entered.set()
            assert release.wait(8)
        return original(*args, **kwargs)

    monkeypatch.setattr(quotes, "prepare", delay_first)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(tool.invoke, arguments)
        try:
            assert entered.wait(5)
            result = tool.invoke(arguments)
        finally:
            release.set()
        assert pending.result(timeout=12) == result
    assert sorted(maps.modes()) == ["DRIVE", "TWO_WHEELER"]


@pytest.mark.parametrize(
    "failed_modes,code",
    [
        (["DRIVE"], None),
        (["TWO_WHEELER"], None),
        (["DRIVE", "TWO_WHEELER"], "PROVIDER_QUOTA_EXCEEDED"),
    ],
)
def test_partial_and_total_provider_outage_are_not_no_vehicle(client, maps, failed_modes, code):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    maps.fail.update(dict.fromkeys(failed_modes, quota))
    response = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": revision})
    if code:
        assert response.status_code == 503 and response.json()["error"]["code"] == code
    else:
        data = validate(response, "/calls/{call_id}/quotes")["data"]
        assert len(data["options"]) == 1
        assert sorted(a["status"] for a in data["availability"]) == ["PROVIDER_UNAVAILABLE", "READY"]


@pytest.mark.parametrize(
    "car_available,provider_ok,status,code",
    [(True, True, 201, None), (False, True, 409, "NO_VEHICLE"), (True, False, 503, "PROVIDER_QUOTA_EXCEEDED")],
    ids=["car-available", "car-unavailable", "drive-provider-error"],
)
def test_car_only_quote_classifies_availability(client, maps, car_available, provider_ok, status, code):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    with connect() as db:
        db.execute("UPDATE service_types SET enabled=false WHERE vehicle_category='MOTORBIKE'")
        if not car_available:
            db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_category='CAR'")

    if not provider_ok:
        maps.fail["DRIVE"] = quota
    response = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": revision})
    assert response.status_code == status, response.text
    assert maps.modes() == ["DRIVE"]
    payload = validate(response, "/calls/{call_id}/quotes")
    if code:
        assert payload["error"]["code"] == code
        assert payload["error"]["recovery_action"] == (
            "RETURN_TO_CALL" if code == "NO_VEHICLE" else "RETRY_SAME_REQUEST"
        )
    else:
        options = payload["data"]["options"]
        assert len(options) == 1
        assert (options[0]["vehicle_category"], options[0]["fare_vnd"]) == ("CAR", 88500)
        assert options[0]["route"]["travel_mode"] == "DRIVE"
        assert payload["data"]["availability"] == [
            {"vehicle_category": "CAR", "status": "READY"},
            {"vehicle_category": "MOTORBIKE", "status": "NO_VEHICLE"},
        ]
    with connect() as db:
        assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (call,)).fetchone()["n"] == 0


def test_valid_motorcycle_route_is_not_enough_when_motorcycles_lack_range(client, maps):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    with connect() as db:
        db.execute("UPDATE fleet_vehicles SET remaining_range_m=1 WHERE vehicle_category='MOTORBIKE'")

    quote = quote_call(client, customer, call, revision)
    assert sorted(maps.modes()) == ["DRIVE", "TWO_WHEELER"]
    assert [option["vehicle_category"] for option in quote["options"]] == ["CAR"]
    assert quote["availability"] == [
        {"vehicle_category": "CAR", "status": "READY"},
        {"vehicle_category": "MOTORBIKE", "status": "NO_VEHICLE"},
    ]
    with connect() as db:
        assert db.execute("SELECT 1 FROM bookings WHERE call_session_id=%s", (call,)).fetchone() is None


def test_option_change_needs_new_receipt_and_summary_survives_rename(client, maps):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    first = confirmation(client, customer, call, revision, quote, 0)
    present(client, customer, first, revision)
    second = confirmation(client, customer, call, revision, quote, 1)
    for data in (first, second):
        key = data["confirmation_request_id"]
        response = post(
            client, "/bookings", customer, {"confirmation_request_id": key, "expected_context_revision": revision}, key
        )
        assert response.status_code == 409
    with connect() as db:
        db.execute("UPDATE service_types SET display_name='Renamed synthetic service' WHERE code='BIKE'")
    saved = client.get(f"/api/v1/confirmation-requests/{second['confirmation_request_id']}", headers=customer)
    assert saved.json()["data"]["summary_text"] == second["summary_text"]
    assert saved.json()["data"]["summary_hash"] == second["summary_hash"]
    present(client, customer, second, revision)
    key = second["confirmation_request_id"]
    with connect() as db:
        db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_category='MOTORBIKE'")
    rejected = post(
        client, "/bookings", customer, {"confirmation_request_id": key, "expected_context_revision": revision}, key
    )
    assert rejected.status_code == 409
    assert rejected.json()["error"]["code"] == "NO_VEHICLE"
    assert rejected.json()["error"]["recovery_action"] == "REQUOTE"
    with connect() as db:
        assert db.execute("SELECT id FROM bookings WHERE call_session_id=%s", (call,)).fetchone() is None


def test_missing_vietmap_key_keeps_core_ready_and_worker_available(client, maps, monkeypatch):
    customer = login(client, CUSTOMER)
    monkeypatch.setattr(get_settings(), "vietmap_api_key", SecretStr(""))
    call = create_call(client, customer, "LIVE")
    response = post(
        client,
        f"/calls/{call}/address-candidates",
        customer,
        {"slot": "PICKUP", "query": "synthetic", "expected_context_revision": 0},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"
    ready = client.get("/ready")
    capabilities = ready.json()["capabilities"]
    assert ready.status_code == 200 and not capabilities["maps_configured"]
    assert capabilities["map_provider"] == "VIETMAP" and not capabilities["vietmap_configured"]
    settings = get_settings()
    assert capabilities["pickup_location"] == {
        "max_age_s": settings.gsm_location_max_age_s,
        "max_accuracy_m": settings.gsm_location_max_accuracy_m,
        "future_skew_s": settings.gsm_location_future_skew_s,
    }
    assert capabilities["pickup_location_can_start_call"] is True
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "VOICE_FIRST")
    assert client.get("/ready").json()["capabilities"]["pickup_location_can_start_call"] is False
    assert not maps
    assert isinstance(dispatch_one(), bool)


def test_operator_queue_search_pagination_rank_and_historical_eta(client):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    tickets = []
    for reason in ("CUSTOMER_REQUEST", "ADDRESS_UNRESOLVED", "ADDRESS_UNRESOLVED"):
        call = create_call(client, customer, "LIVE")
        response = post(client, f"/calls/{call}/handoffs", customer, {
            "reason_code": reason, "expected_context_revision": 0,
        })
        assert response.status_code == 201, response.text
        tickets.append(response.json()["data"]["handoff_request_id"])
    first, middle, last = tickets

    def detail(ticket):
        return client.get(f"/api/v1/handoffs/{ticket}", headers=customer).json()["data"]

    def search(**params):
        return client.get("/api/v1/operator/handoffs", headers=operator, params=params)

    assert [detail(ticket)["queue_position"] for ticket in tickets] == [1, 2, 3]
    page = search(q="chua ro dia chi", limit=1).json()["data"]
    assert [item["handoff_request_id"] for item in page["items"]] == [middle]
    cursor = page["next_cursor"]
    assert search(q="CUSTOMER_REQUEST", cursor=cursor).status_code == 422
    assert search(cursor=cursor).status_code == 422
    assert post(client, f"/operator/handoffs/{middle}/claim", operator).status_code == 200
    assert search(q="Chưa rõ địa chỉ", cursor=cursor).json()["data"]["items"][0]["handoff_request_id"] == last
    assert search(q="#" + last[:8]).json()["data"]["items"][0]["handoff_request_id"] == last
    assert search(q="ADDRESS_UNRESOLVED").json()["data"]["items"][0]["handoff_request_id"] == last
    assert post(client, f"/handoffs/{first}/withdraw", customer, {"expected_context_revision": 0}).status_code == 200
    assert detail(last)["queue_position"] == 1
    assert [item["handoff_request_id"] for item in search().json()["data"]["items"]] == [last]
    with connect() as db:
        for seconds in (10, 20, 30, 40):
            db.execute(
                """INSERT INTO handoff_requests (id,call_session_id,reason_code,status,context_summary,requested_at,claimed_at)
                   SELECT %s,call_session_id,reason_code,'RESOLVED',context_summary,now()-interval '1 day',
                          now()-interval '1 day'+make_interval(secs => %s)
                   FROM handoff_requests WHERE id=%s""",
                (uuid4(), seconds, last),
            )
            if seconds == 30:
                db.commit()
                assert "estimated_wait_seconds" not in detail(last)  # Four samples including middle.
    assert detail(last)["estimated_wait_seconds"] == 20
    assert "estimated_wait_seconds" not in search().json()["data"]["items"][0]


def _shared_fix(**overrides):
    return {
        "share_id": str(uuid4()), "lat": 21.0301, "lng": 105.8501, "accuracy_m": 20,
        "measured_at_ms": int(now().timestamp() * 1000), **overrides,
    }


def _shared_pickup_body(fix, revision):
    observed = datetime.fromtimestamp(fix["measured_at_ms"] / 1000, tz=UTC)
    return {
        "location": {"lat": fix["lat"], "lng": fix["lng"]},
        "accuracy_m": fix["accuracy_m"], "observed_at": observed.isoformat(timespec="milliseconds"),
        "expected_context_revision": revision,
    }


def test_operator_resolves_latest_shared_pickup_before_explicit_draft_selection(client, maps, monkeypatch):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    offer = confirmation(client, customer, call, revision, quote, 0)
    support = handoff_for(client, customer, call, revision)
    handoff = support.rsplit("/", 1)[1]
    share_path = f"/handoffs/{handoff}/location"
    pickup_path = f"/calls/{call}/location-candidates"
    fix = _shared_fix()
    body = _shared_pickup_body(fix, revision)
    assert post(client, share_path, customer, fix).status_code == 200
    assert post(client, pickup_path, operator, body).status_code == 404
    assert post(client, support + "/claim", operator).status_code == 200
    assert post(client, pickup_path, customer, body).status_code == 409
    other_email = "other-operator-location@example.test"
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,'Other operator','OPERATOR' FROM users WHERE email=%s""",
            (uuid4(), other_email, OPERATOR),
        )
    other = login(client, other_email)
    assert post(client, pickup_path, other, body).status_code == 404
    for forged in (
        {**body, "location": {**body["location"], "lat": fix["lat"] + 0.000001}},
        {**body, "accuracy_m": fix["accuracy_m"] + 1},
        {**body, "observed_at": now().isoformat()},
    ):
        denied = post(client, pickup_path, operator, forged)
        assert denied.status_code == 409 and denied.json()["error"]["code"] == "STALE_CONTEXT"
    with monkeypatch.context() as limits:
        limits.setattr(get_settings(), "gsm_location_max_accuracy_m", 15)
        inaccurate = post(client, pickup_path, operator, body)
        assert inaccurate.status_code == 422
        assert inaccurate.json()["error"]["details"] == [{"field": "location", "reason": "LOW_ACCURACY"}]
    assert all(kind != "REVERSE" for kind, *_ in maps)
    read = f"/api/v1/calls/{call}"
    before = client.get(read, headers=operator).json()["data"]
    key = str(uuid4())
    reverse = post(client, pickup_path, operator, body, key)
    assert reverse.status_code == 200, reverse.text
    result = validate(reverse, "/calls/{call_id}/location-candidates")["data"]
    candidate, = result["candidates"]
    assert result["context_revision"] == revision
    assert candidate["address"]["location"] == body["location"]
    assert candidate["address"]["source"] == "DEVICE_LOCATION"
    assert client.get(read, headers=operator).json()["data"] == before
    assert before["state_snapshot"]["current_quote_id"] == quote["quote_id"]
    assert before["state_snapshot"]["current_confirmation_request_id"] == offer["confirmation_request_id"]
    assert post(client, pickup_path, operator, body, key).content == reverse.content
    assert sum(kind == "REVERSE" for kind, *_ in maps) == 1
    replacement = _shared_fix(measured_at_ms=fix["measured_at_ms"] + 1, lat=fix["lat"] + 0.0001)
    assert post(client, share_path, customer, replacement).status_code == 200
    assert client.get(read, headers=operator).json()["data"] == before
    assert post(client, pickup_path, operator, body, key).content == reverse.content
    assert post(client, pickup_path, operator, body).status_code == 409
    expired_selection = post(client, f"/calls/{call}/route-draft", operator, {
        "slot": "PICKUP", "candidate_id": candidate["candidate_id"], "expected_context_revision": revision,
    })
    assert expired_selection.status_code == 409 and expired_selection.json()["error"]["code"] == "STALE_CONTEXT"
    next_reverse = post(client, pickup_path, operator, _shared_pickup_body(replacement, revision))
    assert next_reverse.status_code == 200, next_reverse.text
    candidate, = next_reverse.json()["data"]["candidates"]
    assert candidate["address"]["location"] == {"lat": replacement["lat"], "lng": replacement["lng"]}
    selected = post(client, f"/calls/{call}/route-draft", operator, {
        "slot": "PICKUP", "candidate_id": candidate["candidate_id"], "expected_context_revision": revision,
    })
    assert selected.status_code == 200, selected.text
    after = client.get(read, headers=customer).json()["data"]
    assert after["context_revision"] == revision + 1
    assert after["state_snapshot"]["route"]["pickup"] == candidate["address"]
    assert after["state_snapshot"]["current_quote_id"] is None
    assert after["state_snapshot"]["current_confirmation_request_id"] is None
    pending_reverse = post(client, pickup_path, operator, _shared_pickup_body(replacement, revision + 1))
    assert pending_reverse.status_code == 200, pending_reverse.text
    unselected, = pending_reverse.json()["data"]["candidates"]
    assert post(client, support + "/resolve", operator, {"outcome": "RESUME_AGENT", "resolution_note": ""}).status_code == 200
    assert post(client, pickup_path, operator, body, key).status_code == 404
    next_support = handoff_for(client, customer, call, revision + 1)
    assert post(client, next_support + "/claim", operator).status_code == 200
    denied = post(client, pickup_path, operator, body, key)
    assert denied.status_code == 409 and denied.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    out_of_scope = post(client, f"/calls/{call}/route-draft", operator, {
        "slot": "PICKUP", "candidate_id": unselected["candidate_id"], "expected_context_revision": revision + 1,
    })
    assert out_of_scope.status_code == 409 and out_of_scope.json()["error"]["code"] == "CANDIDATE_INVALID"


@pytest.mark.parametrize("during_reverse", ["new_fix", "resolve"])
def test_operator_shared_pickup_rechecks_fix_and_handoff_after_provider_io(client, maps, during_reverse):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, "LIVE")
    support = handoff_for(client, customer, call, 0)
    handoff = support.rsplit("/", 1)[1]
    assert post(client, support + "/claim", operator).status_code == 200
    fix = _shared_fix()
    share_path = f"/handoffs/{handoff}/location"
    pickup_path = f"/calls/{call}/location-candidates"
    body = _shared_pickup_body(fix, 0)
    missing_fix = post(client, pickup_path, operator, body)
    assert missing_fix.status_code == 409 and missing_fix.json()["error"]["code"] == "STALE_CONTEXT"
    assert post(client, share_path, customer, fix).status_code == 200
    entered, finish = Event(), Event()

    def delayed_reverse(method, url):
        entered.set()
        assert finish.wait(6), "Provider lock was held during the request."
        return _reply(method, url, 200, [{"ref_id": "reverse:synthetic-nearby", "display": "Synthetic nearby label"}])

    maps.fail["REVERSE"] = delayed_reverse
    key = str(uuid4())
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(post, client, pickup_path, operator, body, key)
        assert entered.wait(6)
        try:
            if during_reverse == "new_fix":
                replacement = _shared_fix(measured_at_ms=fix["measured_at_ms"] + 1, lat=fix["lat"] + 0.0001)
                assert post(client, share_path, customer, replacement).status_code == 200
            else:
                resolve = post(client, support + "/resolve", operator, {"outcome": "END_CALL", "resolution_note": ""})
                assert resolve.status_code == 200, resolve.text
        finally:
            finish.set()
        stale = pending.result(timeout=8)
    assert stale.status_code == (409 if during_reverse == "new_fix" else 404), stale.text
    if during_reverse == "new_fix":
        assert stale.json()["error"]["code"] == "STALE_CONTEXT"
    with connect() as db:
        assert db.execute("SELECT id FROM idempotency_records WHERE key=%s", (key,)).fetchone() is None
        saved = db.execute("SELECT * FROM call_sessions WHERE id=%s", (call,)).fetchone()
        assert saved["context_revision"] == 0
        assert saved["state_snapshot"]["route"]["pickup"] is None
        assert "operator_shared_pickup" not in saved["state_snapshot"]["internal"]


def test_handoff_context_privacy_operator_context_and_customer_location(client, maps, monkeypatch):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call, revision = route_call(client, customer, booking_for="OTHER")
    quote = quote_call(client, customer, call, revision)
    chosen = confirmation(client, customer, call, revision, quote, 1)
    waiting = post(
        client,
        f"/calls/{call}/handoffs",
        customer,
        {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": revision},
    )
    data = validate(waiting, "/calls/{call_id}/handoffs")["data"]
    assert data["context"]["booking_for"] == "OTHER"
    assert data["context"]["selected_option_id"] == chosen["selected_option_id"]
    assert data["context"]["route"]["confirmed"]
    queue = client.get("/api/v1/operator/handoffs", headers=operator)
    assert queue.status_code == 200, queue.text
    assert all(
        "route" not in item["context"] and "selected_option_id" not in item["context"]
        for item in queue.json()["data"]["items"]
    )
    handoff = data["handoff_request_id"]
    waiting_detail = client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]
    assert waiting_detail["queue_position"] == 1
    assert "estimated_wait_seconds" not in waiting_detail
    share_path = f"/handoffs/{handoff}/location"
    fix = {
        "share_id": str(uuid4()), "lat": 21.03, "lng": 105.85, "accuracy_m": 24,
        "measured_at_ms": int(now().timestamp() * 1000),
    }
    sent = post(client, share_path, customer, fix)
    assert sent.status_code == 200, sent.text
    receipt = sent.json()["data"]
    assert post(client, share_path, customer, fix).json()["data"] == receipt
    assert post(client, share_path, operator, fix).status_code == 403
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=operator).status_code == 404
    assert all("shared_location" not in item for item in client.get("/api/v1/operator/handoffs", headers=operator).json()["data"]["items"])
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,'other-support@example.test',password_hash,'Other','CUSTOMER' FROM users WHERE email=%s""",
            (uuid4(), CUSTOMER),
        )
    other = login(client, "other-support@example.test")
    assert post(client, share_path, other, fix).status_code == 404
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=other).status_code == 404
    assert (
        post(
            client,
            f"/calls/{call}/booking-context",
            customer,
            {"booking_for": "SELF", "expected_context_revision": revision},
        ).status_code
        == 409
    )
    claimed = post(client, f"/operator/handoffs/{handoff}/claim", operator)
    assert claimed.status_code == 200, claimed.text
    other_rider = post(client, f"/calls/{call}/location-candidates", operator, _shared_pickup_body(fix, revision))
    assert other_rider.status_code == 409 and other_rider.json()["error"]["code"] == "DEVICE_LOCATION_NOT_ALLOWED"
    assert all(kind != "REVERSE" for kind, *_ in maps)
    assigned = client.get(f"/api/v1/handoffs/{handoff}", headers=operator).json()["data"]
    assert "queue_position" not in assigned
    assert assigned["voice_invitation"] is None
    invite = f"/operator/handoffs/{handoff}/voice-invitations"
    answer = f"/handoffs/{handoff}/voice-invitations/answer"
    assert post(client, answer, customer, {"invitation_id": str(uuid4()), "status": "ACCEPTED"}).status_code == 409
    assert post(client, invite, customer).status_code == 403
    assert post(client, invite, operator).status_code == 503
    from types import SimpleNamespace

    from src.config import get_settings

    runtime = SimpleNamespace(human_only=True)
    monkeypatch.setattr(get_settings(), "gsm_voice_ws_url", "ws://localhost:58082/api/v1/voice-stream")
    monkeypatch.setattr(client.app.state, "voice_host", runtime, raising=False)
    invite_key = {**operator, "Idempotency-Key": str(uuid4())}
    invitation = client.post(f"/api/v1{invite}", headers=invite_key)
    assert invitation.status_code == 200, invitation.text
    pending = invitation.json()["data"]
    assert pending["status"] == "PENDING"
    assert post(client, invite, operator).json()["data"] == pending
    decline = {**pending, "status": "DECLINED"}
    client.app.state.voice_host = None
    assert post(client, answer, other, decline).status_code == 404
    assert post(client, answer, customer, decline).json()["data"] == decline
    assert post(client, invite, operator).status_code == 503
    client.app.state.voice_host = runtime
    assert post(client, answer, customer, decline).json()["data"] == decline
    second = post(client, invite, operator).json()["data"]
    assert second["invitation_id"] != pending["invitation_id"]
    replay = client.post(f"/api/v1{invite}", headers=invite_key)
    assert replay.headers["Idempotency-Replayed"] == "true"
    assert replay.json()["data"] == pending
    assert post(client, answer, customer, decline).status_code == 409
    accept = {**second, "status": "ACCEPTED"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        first_answer = pool.submit(post, client, answer, customer, accept)
        second_answer = pool.submit(post, client, answer, customer, {**accept, "status": "DECLINED"})
        responses = [first_answer.result(), second_answer.result()]
    assert sorted(response.status_code for response in responses) == [200, 409]
    winner = next(response.json()["data"] for response in responses if response.status_code == 200)
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=operator).json()["data"]["voice_invitation"] == winner
    assert assigned["shared_location"] == receipt
    context = assigned["context"]
    assert context["route"]["pickup"]["display_address"] == "Synthetic public place"
    changed = post(
        client,
        f"/calls/{call}/booking-context",
        operator,
        {"booking_for": "SELF", "expected_context_revision": revision},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["data"]["context_revision"] == revision + 1
    assert client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]["context"]["booking_for"] == "SELF"
    assert post(client, share_path, customer, {**fix, "share_id": str(uuid4()), "measured_at_ms": fix["measured_at_ms"] - 1}).status_code == 409
    location = post(
        client,
        f"/calls/{call}/location-candidates",
        customer,
        {**location_body(), "expected_context_revision": revision + 1},
    )
    assert location.status_code == 409
    current_revision = revision + 1
    operator_revisions = [current_revision]
    for slot, address in (("PICKUP", "Ga Hà Nội"), ("DROPOFF", "Hồ Gươm")):
        candidates = post(client, f"/calls/{call}/address-candidates", operator, {
            "slot": slot, "query": address, "expected_context_revision": current_revision,
        })
        assert candidates.status_code == 200, candidates.text
        candidate = candidates.json()["data"]
        operator_revisions.append(candidate["context_revision"])
        drafted = post(client, f"/calls/{call}/route-draft", operator, {
            "slot": slot, "candidate_id": candidate["candidates"][0]["candidate_id"],
            "expected_context_revision": candidate["context_revision"],
        })
        assert drafted.status_code == 200, drafted.text
        current_revision = drafted.json()["data"]["context_revision"]
        operator_revisions.append(current_revision)
    latest = client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]
    assert latest["context"]["context_revision"] == current_revision
    assert latest["context"]["route"]["pickup"]["display_address"] == "Ga Hà Nội"
    assert latest["context"]["route"]["dropoff"]["display_address"] == "Hồ Gươm"
    assert latest["shared_location"] == receipt
    events = client.get(f"/api/v1/calls/{call}/events", headers=customer).json()["data"]["events"]
    state_revisions = {
        event["payload"]["context_revision"] for event in events if event["event_type"] == "server.state.updated"
    }
    assert set(operator_revisions) <= state_revisions
    assert post(client, f"/calls/{call}/route-draft", operator,
                {"swap": True, "expected_context_revision": current_revision}).status_code == 403
    assert post(client, f"/operator/handoffs/{handoff}/resolve", operator, {"outcome": "RESUME_AGENT", "resolution_note": ""}).status_code == 200
    assert "shared_location" not in client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]
    assert "voice_invitation" not in client.get(f"/api/v1/handoffs/{handoff}", headers=customer).json()["data"]
    assert post(client, answer, customer, accept).status_code == 409
    assert post(client, share_path, customer, fix).status_code == 409


@pytest.mark.parametrize(("modes", "no_bikes", "status", "code"), [
    (["DRIVE"], False, 201, None),
    (["DRIVE"], True, 409, "NO_VEHICLE"),
    (["DRIVE", "TWO_WHEELER"], False, 422, "NO_ROUTE"),
])
def test_no_route_availability_is_not_outage_or_cross_mode_fallback(client, maps, modes, no_bikes, status, code):
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    maps.fail.update(dict.fromkeys(modes, no_route))
    if no_bikes:
        with connect() as db:
            db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_category='MOTORBIKE'")
    response = post(client, f"/calls/{call}/quotes", customer, {"expected_context_revision": revision})
    assert response.status_code == status
    if code:
        assert response.json()["error"]["code"] == code
    else:
        data = response.json()["data"]
        assert len(data["options"]) == 1 and data["options"][0]["vehicle_category"] == "MOTORBIKE"
        assert data["availability"][0]["status"] == "NO_ROUTE"


def test_context_and_gps_enforce_owner_and_allow_explicit_gps_in_voice_first(client, maps, monkeypatch):
    customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
    call = create_call(client, customer, "LIVE")
    with connect() as db:
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
                      SELECT %s,'synthetic-other-maps@example.test',password_hash,'Other','CUSTOMER'
                      FROM users WHERE email=%s""",
            (uuid4(), CUSTOMER),
        )
    other = login(client, "synthetic-other-maps@example.test")
    context_path = f"/calls/{call}/booking-context"
    location_path = f"/calls/{call}/location-candidates"
    body = {"booking_for": "OTHER", "expected_context_revision": 0}
    monkeypatch.setattr(get_settings(), "gsm_manual_input_policy", "VOICE_FIRST")
    assert post(client, context_path, other, body).status_code == 404
    assert post(client, context_path, operator, body).status_code == 404
    assert post(client, context_path, customer, body).status_code == 403
    assert post(client, location_path, other, location_body()).status_code == 404
    assert not maps
    result = post(client, location_path, customer, location_body())
    assert result.status_code == 200, result.text
    proposal = result.json()["data"]
    assert post(client, f"/calls/{call}/route-draft", customer, {
        "slot": "PICKUP", "candidate_id": proposal["candidates"][0]["candidate_id"],
        "expected_context_revision": proposal["context_revision"],
    }).status_code == 200
    saved = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]
    snapshot = saved["state_snapshot"]
    assert snapshot["route"]["pickup"]["source"] == "DEVICE_LOCATION"
    assert snapshot["route"]["confirmed"] is False
    assert snapshot["fallback"]["manual_input_allowed"] is False
    with connect() as db:
        actor_id = db.execute("SELECT customer_id FROM call_sessions WHERE id=%s", (call,)).fetchone()["customer_id"]
    ticket = SimpleNamespace(call_id=call, actor_id=actor_id, role="CUSTOMER")
    voice_store = GsmVoiceStore()
    assert voice_store.claim_opening(ticket, saved["audio_epoch"]) == ("DEVICE_PICKUP", saved["context_revision"])
    assert voice_store.claim_opening(ticket, saved["audio_epoch"]) is None


def test_quote_caps_four_total_and_keeps_both_categories(client, maps):
    customer = login(client, CUSTOMER)
    service_id = uuid4()
    with connect() as db:
        db.execute("UPDATE service_types SET enabled=true WHERE code IN ('CAR5','CAR7')")
        # A fifth bookable class with its own vehicle, so five options compete for four slots.
        db.execute(
            """INSERT INTO service_types (id,code,display_name,sort_order)
                      VALUES (%s,'EXTRA_0','Synthetic extra car',55)""",
            (service_id,),
        )
        db.execute(
            """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
                      VALUES (%s,%s,'synthetic-extra-1','HANOI','{"base_vnd":14000,"per_km_vnd":9000}',now())""",
            (uuid4(), service_id),
        )
        db.execute(
            """INSERT INTO fleet_vehicles (vehicle_ref,vehicle_category,region_code,approach_m,remaining_range_m,
                      reserve_m,eta_s,service_code) VALUES ('SYNTHETIC-EXTRA-1','CAR','HANOI',500,300000,10000,120,'EXTRA_0')"""
        )
    try:
        call, revision = route_call(client, customer)
        data = quote_call(client, customer, call, revision)
        assert [o["rank"] for o in data["options"]] == [1, 2, 3, 4]
        assert {o["vehicle_category"] for o in data["options"]} == {"CAR", "MOTORBIKE"}
        assert len(maps.modes()) == 2
    finally:
        with connect() as db:
            db.execute("UPDATE service_types SET enabled=false WHERE id=%s", (service_id,))


def test_real_010_upgrade_preserves_claimed_support_and_enables_location(client, maps, monkeypatch):
    url = os.environ["GSM_TEST_DATABASE_URL"]
    namespace = "upgrade_support_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
        try:
            separator = "&" if "?" in url else "?"
            monkeypatch.setattr(
                get_settings(), "database_url", url + separator + "options=" + urlquote(f"-csearch_path={namespace}")
            )
            with connect() as db:
                db.execute("CREATE TABLE gsm_migrations (version text PRIMARY KEY)")
                for file in migration_files():
                    if file.stem == "011_support_location":
                        break
                    db.execute(file.read_text("utf-8"))
                    db.execute("INSERT INTO gsm_migrations VALUES (%s)", (file.stem,))
                # This pre-011 fixture has only the original fleet schema.
                password_hash = PasswordHasher().hash(PASSWORD)
                db.cursor().executemany(
                    "INSERT INTO users (id,email,password_hash,display_name,role) VALUES (%s,%s,%s,%s,%s)",
                    [(uuid4(), email, password_hash, name, role) for email, name, role in (
                        (CUSTOMER, "Customer", "CUSTOMER"),
                        (OPERATOR, "Operator", "OPERATOR"),
                    )],
                )
            customer, operator = login(client, CUSTOMER), login(client, OPERATOR)
            call = create_call(client, customer)
            created = post(
                client,
                f"/calls/{call}/handoffs",
                customer,
                {"reason_code": "CUSTOMER_REQUEST", "expected_context_revision": 0},
            )
            assert created.status_code == 201
            ticket = created.json()["data"]["handoff_request_id"]
            assert post(client, f"/operator/handoffs/{ticket}/claim", operator, {}).status_code == 200
            migrate()
            migrate()
            path = f"/api/v1/handoffs/{ticket}"
            detail = client.get(path, headers=operator)
            assert detail.status_code == 200
            claimed = detail.json()["data"]
            assert claimed["status"] == "CLAIMED" and claimed["shared_location"] is None
            assert claimed["call_session_id"] == call
            receipt = post(
                client,
                f"/handoffs/{ticket}/location",
                customer,
                {
                    "share_id": str(uuid4()),
                    "lat": 21.03,
                    "lng": 105.85,
                    "accuracy_m": 12,
                    "measured_at_ms": round(now().timestamp() * 1000),
                },
            )
            assert receipt.status_code == 200
            assert client.get(path, headers=operator).json()["data"]["shared_location"] == receipt.json()["data"]
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))


def test_real_002_upgrade_preserves_old_screen_consent_and_receipt(client, maps, monkeypatch):
    """Build the actual pre-003 schema, including an already presented summary."""
    url = os.environ["GSM_TEST_DATABASE_URL"]
    namespace = "upgrade_maps_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(namespace)))
        try:
            separator = "&" if "?" in url else "?"
            monkeypatch.setattr(
                get_settings(), "database_url", url + separator + "options=" + urlquote(f"-csearch_path={namespace}")
            )
            ids = {
                k: str(uuid4())
                for k in (
                    "user",
                    "call",
                    "service",
                    "policy",
                    "quote",
                    "option",
                    "confirmation",
                    "presentation",
                    "receipt",
                    "key",
                )
            }
            address = {
                "display_address": "Synthetic legacy point",
                "provider": "GSM08_MOCK",
                "place_ref": "legacy",
                "location": {"lat": 21.03, "lng": 105.85},
            }
            summary = "Synthetic legacy point → Synthetic legacy point | Legacy Eco | 38,350 VND (PROJECT_DEMO)"
            expires = now() + timedelta(minutes=5)
            confirmation_body = {
                "quote_id": ids["quote"],
                "selected_option_id": ids["option"],
                "expected_context_revision": 3,
            }
            original = {
                "data": {
                    "confirmation_request_id": ids["confirmation"],
                    "call_session_id": ids["call"],
                    "quote_id": ids["quote"],
                    "selected_option_id": ids["option"],
                    "context_revision": 3,
                    "status": "PENDING",
                    "amount_vnd": 38350,
                    "summary_text": summary,
                    "summary_hash": digest(summary),
                    "idempotency_key": ids["confirmation"],
                    "expires_at": expires.isoformat(),
                },
                "meta": {"trace_id": str(uuid4()), "server_time": now().isoformat(), "api_version": "1.0"},
            }
            state = initial_snapshot(True)
            state.pop("booking_for")
            state.update(
                current_quote_id=ids["quote"],
                current_confirmation_request_id=ids["confirmation"],
                workflow_state="AWAITING_CONFIRMATION",
                route={"pickup": address, "dropoff": address, "confirmed": True, "confirmed_context_revision": 3},
            )
            with connect() as db:
                db.execute("CREATE TABLE gsm_migrations (version text PRIMARY KEY)")
                for file in migration_files()[:2]:
                    db.execute(file.read_text("utf-8"))
                    db.execute("INSERT INTO gsm_migrations VALUES (%s)", (file.stem,))
                db.execute(
                    """INSERT INTO users (id,email,password_hash,display_name,role)
                              VALUES (%s,%s,%s,'Legacy customer','CUSTOMER')""",
                    (ids["user"], CUSTOMER, PasswordHasher().hash(PASSWORD)),
                )
                db.execute(
                    "INSERT INTO service_types (id,code,display_name) VALUES (%s,'ECO','Legacy Eco')", (ids["service"],)
                )
                db.execute(
                    """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
                              VALUES (%s,%s,'gsm-demo-1','HANOI','{"base_vnd":12000,"per_km_vnd":8500}',now())""",
                    (ids["policy"], ids["service"]),
                )
                db.execute(
                    """INSERT INTO call_sessions (id,customer_id,voice_mode,context_revision,state_snapshot)
                              VALUES (%s,%s,'MOCK',3,%s)""",
                    (ids["call"], ids["user"], Jsonb(state)),
                )
                db.execute(
                    """INSERT INTO quotes (id,call_session_id,customer_id,context_revision,pickup,dropoff,
                              distance_m,duration_s,expires_at) VALUES (%s,%s,%s,3,%s,%s,3100,780,%s)""",
                    (ids["quote"], ids["call"], ids["user"], Jsonb(address), Jsonb(address), expires),
                )
                db.execute(
                    """INSERT INTO quote_options (id,quote_id,service_type_id,pricing_policy_id,rank,fare_vnd,
                              eta_s,vehicle_ready,fare_basis,pricing_policy_version,fare_breakdown)
                              VALUES (%s,%s,%s,%s,1,38350,420,true,'PROJECT_DEMO','gsm-demo-1',%s)""",
                    (
                        ids["option"],
                        ids["quote"],
                        ids["service"],
                        ids["policy"],
                        Jsonb(
                            {
                                "service_name": "Legacy Eco",
                                "included_fee_labels": [],
                                "excluded_or_unknown_fee_labels": [],
                            }
                        ),
                    ),
                )
                db.execute(
                    """INSERT INTO call_events (id,call_session_id,seq,event_type,context_revision,audio_epoch,payload_redacted)
                              VALUES (%s,%s,1,'internal.presentation.completed',3,0,%s)""",
                    (
                        ids["presentation"],
                        ids["call"],
                        Jsonb(
                            {
                                "channel": "SCREEN",
                                "completed": True,
                                "confirmation_request_id": ids["confirmation"],
                                "summary_hash": digest(summary),
                            }
                        ),
                    ),
                )
                db.execute(
                    """INSERT INTO confirmation_requests (id,call_session_id,customer_id,quote_id,selected_option_id,
                              context_revision,amount_vnd,summary_hash,expires_at,presented_event_id)
                              VALUES (%s,%s,%s,%s,%s,3,38350,%s,%s,%s)""",
                    (
                        ids["confirmation"],
                        ids["call"],
                        ids["user"],
                        ids["quote"],
                        ids["option"],
                        digest(summary),
                        expires,
                        ids["presentation"],
                    ),
                )
                db.execute(
                    """INSERT INTO idempotency_records (id,actor_id,operation,key,request_hash,status,http_status,response_body,expires_at)
                              VALUES (%s,%s,'CREATE_CONFIRMATION',%s,%s,'SUCCEEDED',201,%s,%s)""",
                    (
                        ids["receipt"],
                        ids["user"],
                        ids["key"],
                        digest({"body": confirmation_body, "scope": {"call_id": ids["call"]}}),
                        Jsonb(original),
                        expires,
                    ),
                )
            migrate()
            migrate()
            seed()
            seed()
            customer = login(client, CUSTOMER)
            current = client.get(f"/api/v1/confirmation-requests/{ids['confirmation']}", headers=customer).json()[
                "data"
            ]
            assert current["summary_text"] == summary and current["summary_hash"] == digest(summary)
            assert current["route"]["provider"] == "LEGACY_UNKNOWN"
            assert current["booking_for"] == "SELF"
            replay = post(
                client, f"/calls/{ids['call']}/confirmation-requests", customer, confirmation_body, ids["key"]
            )
            assert replay.status_code == 201 and replay.headers["Idempotency-Replayed"] == "true"
            assert replay.json() == original
            pending = post(
                client,
                "/bookings",
                customer,
                {"confirmation_request_id": ids["confirmation"], "expected_context_revision": 3},
                ids["confirmation"],
            )
            assert pending.status_code == 201, pending.text
            monkeypatch.setattr(get_settings(), "vietmap_api_key", SecretStr(""))
            assert not dispatch_one()
            with connect() as db:
                saved = db.execute(
                    "SELECT response_body FROM idempotency_records WHERE id=%s", (ids["receipt"],)
                ).fetchone()
                assert saved["response_body"] == original
                # ECO and BIKE once each, plus the disabled CAR5/CAR7 seat classes from the fleet dataset.
                assert db.execute("SELECT count(*) n FROM service_types").fetchone()["n"] == 4
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace)))


def test_distant_pickup_cannot_allocate_an_unlocated_hanoi_vehicle(client, monkeypatch):
    from src.gsm import fleet

    monkeypatch.setattr(get_settings(), "gsm_service_region", "VIETNAM")
    with connect() as db:
        db.execute("UPDATE fleet_vehicles SET available=false")
        db.execute(
            """INSERT INTO fleet_vehicles
               (vehicle_ref, vehicle_category, region_code, service_code, approach_m, remaining_range_m, reserve_m, eta_s)
               VALUES ('region-test', 'CAR', 'HANOI', 'ECO', 1000, 50000, 5000, 180)"""
        )
        nearby = {"location": {"lat": 21.03, "lng": 105.85}}
        distant = {"location": {"lat": 10.77, "lng": 106.70}}
        assert fleet.candidate(db, 2000, "ECO", nearby) is None
        assert fleet.allocate(db, 2000, "ECO", distant) is None
        db.execute(
            "UPDATE fleet_vehicles SET region_code='VIETNAM', lat=21.03, lng=105.85 WHERE vehicle_ref='region-test'"
        )
        assert fleet.candidate(db, 2000, "ECO", nearby)["vehicle_ref"] == "region-test"
        assert fleet.allocate(db, 2000, "ECO", distant) is None
