"""Real PostgreSQL/REST workflow on VietMap (address and both routing profiles).

All provider HTTP is synthetic. Covers the 1.5.0 MapRoute projection (GeoJSON for every
provider) and the existing retention rule (only customer-chosen candidates kept).
"""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Event
from uuid import UUID, uuid4

import httpx
import pytest
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from src.config import get_settings
from src.gsm import auth, quotes
from src.gsm.db import connect
from src.gsm.vietmap import place_ref
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.gsm_turns import FinalTurn
from tests.test_api.test_gsm_maps_postgres import location_body, quote_call, route_call
from tests.test_api.test_gsm_postgres import CUSTOMER, OPERATOR, create_call, login, post, single_car_class, validate
from tests.test_api.test_gsm_postgres import client as _postgres_client

client = _postgres_client
TOKEN = "pk.synthetic-postgres-test"
CAR_LINE = [[105.85, 21.03], [105.856, 21.034], [105.86, 21.04]]
BIKE_LINE = [[105.85, 21.03], [105.853, 21.036], [105.86, 21.04]]


@pytest.fixture(autouse=True)
def _single_car_class(client):
    # These flow tests predate seat classes; test_gsm_postgres covers ECO/CAR5/CAR7 together.
    single_car_class()


def feature(i, name, lat, lng):
    return {"ref_id": f"auto:synthetic.{i}", "name": name, "display": f"{name}, Hà Nội, Việt Nam",
            "lat": lat, "lng": lng}


def autocomplete_rows(places):
    return [{key: value for key, value in place.items() if key not in {"lat", "lng"}} for place in places]


@pytest.fixture
def vietmap(monkeypatch, client):
    monkeypatch.setattr(auth, "_attempts", {})
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_map_provider", "VIETMAP")
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "NONVOICE_PILOT")
    monkeypatch.setattr(settings, "vietmap_api_key", SecretStr(TOKEN))
    calls, state = [], {"motorcycle": "ok"}

    def request(_client, method, url, **kwargs):
        if "testserver" in url:  # never intercept the API under test
            return original(_client, method, url, **kwargs)
        calls.append((method, url))
        places = state.get("places", [feature(1, "Synthetic public place", 21.03, 105.85),
                                      feature(2, "Synthetic public place east entrance", 21.04, 105.86)])
        if "/autocomplete/v4" in url:
            state.setdefault("focuses", []).append(kwargs["params"].get("focus"))
            data = autocomplete_rows(places)
        elif "/place/v4" in url:
            data = next(p for p in places if p["ref_id"] == kwargs["params"]["refid"])
        elif "/reverse/v4" in url:
            data = [feature(3, "Synthetic street", 0, 0)]
        else:
            assert url == "https://maps.vietmap.vn/api/route/v4"
            vehicle = kwargs["params"]["vehicle"]
            assert vehicle in {"car", "motorcycle"}
            state.setdefault("routes", []).append((vehicle, kwargs["params"]["point"]))
            if before_route := state.get("before_route"):
                before_route()
            if state.get(vehicle) == "down":
                raise httpx.ConnectError("refused")
            car = vehicle == "car"
            data = {
                "code": "OK",
                "paths": [{"distance": 9000 if car else 5000, "time": 1200000 if car else 600000,
                           "points_encoded": False, "points": {"type": "LineString",
                           "coordinates": CAR_LINE if car else BIKE_LINE}}],
            }
        return httpx.Response(200, json=data, request=httpx.Request(method, url))

    original = httpx.Client.request
    monkeypatch.setattr(httpx.Client, "request", request)
    return calls, state


@pytest.mark.parametrize("booking_for", ["SELF", "OTHER"])
def test_dropoff_search_uses_stored_passenger_pickup(client, vietmap, booking_for):
    _, provider = vietmap
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer, booking_for=booking_for)
    provider["focuses"].clear()
    query = {"slot": "DROPOFF", "query": "Other", "expected_context_revision": revision}
    url = f"/api/v1/calls/{call}"
    preview = client.post(f"{url}/address-suggestions", headers=customer, json=query)
    assert preview.status_code == 200
    assert provider["focuses"] == ["21.030000,105.850000", None]
    particular = next(item for item in preview.json()["data"]["suggestions"] if item["place_ref"] == place_ref("auto:synthetic.2"))
    provider["focuses"].clear()
    direct = post(client, f"/calls/{call}/address-candidates", customer, query)
    assert direct.status_code == 200
    assert provider["focuses"] == ["21.030000,105.850000", None]
    revision = direct.json()["data"]["context_revision"]
    refreshed = client.post(f"{url}/address-suggestions", headers=customer, json={**query, "expected_context_revision": revision})
    picked = next(item for item in refreshed.json()["data"]["suggestions"] if item["place_ref"] == particular["place_ref"])
    provider["focuses"].clear()
    resolved = post(client, f"/calls/{call}/address-candidates", customer, {
        **query, "expected_context_revision": revision, "suggestion_token": picked["resolve_token"],
    })
    assert resolved.status_code == 200
    assert resolved.json()["data"]["candidates"][0]["address"]["place_ref"] == particular["place_ref"]
    assert provider["focuses"] == []


@pytest.mark.parametrize("slot", ["PICKUP", "DROPOFF"])
def test_same_name_vietmap_pins_have_distinct_labels_in_result_and_snapshot(client, vietmap, slot):
    _, provider = vietmap
    provider["places"] = [
        feature(1, "Nhà Hát Lớn Hà Nội", 21.024, 105.860),
        feature(2, "Nhà Hát Lớn Hà Nội", 21.024, 105.857),
        feature(3, "Nhà Hát Lớn Hà Nội", 21.024, 105.857),
    ]
    customer = login(client, CUSTOMER)
    call_id = create_call(client, customer, "LIVE")
    response = post(client, f"/calls/{call_id}/address-candidates", customer, {
        "slot": slot, "query": "Nhà Hát Lớn Hà Nội", "expected_context_revision": 0,
    })
    assert response.status_code == 200
    result = validate(response, "/calls/{call_id}/address-candidates")["data"]
    candidates = result["candidates"]
    assert len(candidates) == 2
    assert [item["label"].split(" — ")[-1] for item in candidates] == ["ghim phía đông", "ghim phía tây"]
    assert len({item["address"]["display_address"] for item in candidates}) == 1
    assert [item["address"]["place_ref"] for item in candidates] == [
        place_ref("auto:synthetic.1"), place_ref("auto:synthetic.2"),
    ]
    snapshot = client.get(f"/api/v1/calls/{call_id}", headers=customer).json()["data"]["state_snapshot"]
    assert snapshot["candidate_sets"][slot.lower()]["candidates"] == candidates


@pytest.mark.parametrize("slot", ["PICKUP", "DROPOFF"])
def test_vietnam_accepts_domestic_match_and_rejects_foreign_only_without_mutating_draft(client, vietmap, slot, monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_service_region", "VIETNAM")
    _, provider = vietmap
    foreign = feature(1, "Synthetic public place", 16.556, 104.752)
    domestic = feature(2, "Synthetic public place", 16.0716, 108.2086)
    provider["places"] = [foreign]
    customer = login(client, CUSTOMER)
    call_id = create_call(client, customer, "LIVE")
    path = f"/calls/{call_id}/address-candidates"
    body = {"slot": slot, "query": "Synthetic public place", "expected_context_revision": 0}

    rejected = post(client, path, customer, body)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "OUTSIDE_VIETNAM"
    assert client.get(f"/api/v1/calls/{call_id}", headers=customer).json()["data"]["context_revision"] == 0

    provider["places"] = [foreign, domestic]
    selected = post(client, path, customer, body)
    assert selected.status_code == 200
    result = validate(selected, "/calls/{call_id}/address-candidates")["data"]
    assert [item["address"]["location"] for item in result["candidates"]] == [{"lat": 16.0716, "lng": 108.2086}]


def test_verified_voice_endpoint_batch_is_atomic_and_retry_safe(client, vietmap, monkeypatch):
    provider_requests, _ = vietmap
    customer = login(client, CUSTOMER)
    call_id = UUID(create_call(client, customer, "LIVE"))
    with connect() as db:
        call = db.execute("SELECT customer_id, audio_epoch FROM call_sessions WHERE id=%s", (call_id,)).fetchone()
    turn = FinalTurn(call["customer_id"], call_id, call["audio_epoch"], uuid4(), "Chọn điểm này")
    endpoints = {
        slot: [{"display_address": name, "provider": "VIETMAP", "place_ref": place_ref(f"auto:synthetic.{i}"),
                "location": {"lat": 21.03, "lng": lng}, "source": "TEXT_SEARCH"}]
        for i, (slot, name, lng) in enumerate((("pickup", "Ga Hà Nội", 105.85), ("dropoff", "Bạch Mai", 105.86)), 1)
    }
    backend = GsmVoiceBackend()
    store = quotes._store_candidates

    def fail_second(db, call, body, work, receipt):
        if body["slot"] == "DROPOFF":
            raise auth.GsmError(409, "STALE_CONTEXT", "Simulated failure storing the second endpoint")
        return store(db, call, body, work, receipt)

    with monkeypatch.context() as patch:
        patch.setattr(quotes, "_store_candidates", fail_second)
        with pytest.raises(auth.GsmError, match="Simulated failure"):
            backend.store_address_candidates(turn, 0, endpoints, booking_for="OTHER")
    path = f"/api/v1/calls/{call_id}"
    before = client.get(path, headers=customer).json()["data"]
    assert before["context_revision"] == 0 and not any(before["state_snapshot"]["candidate_sets"].values())
    assert before["state_snapshot"]["booking_for"] == "SELF"
    assert backend.store_address_candidates(turn, 0, endpoints, booking_for="OTHER") == 3
    assert backend.store_address_candidates(turn, 0, endpoints, booking_for="OTHER") == 3
    stale_turn = FinalTurn(turn.customer_id, call_id, turn.audio_epoch, uuid4(), "Chọn điểm này")
    with pytest.raises(auth.GsmError) as stale:
        backend.store_address_candidates(stale_turn, 0, endpoints)
    assert stale.value.data["code"] == "STALE_CONTEXT"
    after = client.get(path, headers=customer).json()["data"]
    assert after["context_revision"] == 3
    assert after["state_snapshot"]["booking_for"] == "OTHER"
    assert all(after["state_snapshot"]["candidate_sets"].values())
    assert after["state_snapshot"]["route"]["confirmed"] is False
    with connect() as db:
        events = db.execute(
            "SELECT payload_redacted FROM call_events WHERE call_session_id=%s AND event_type='server.state.updated'",
            (call_id,),
        ).fetchall()
    assert [event["payload_redacted"] for event in events] == [
        {"context_revision": 3, "audio_epoch": turn.audio_epoch, "resource": "CALL"},
    ]
    candidate_id = after["state_snapshot"]["candidate_sets"]["pickup"]["candidates"][0]["candidate_id"]
    selection = FinalTurn(turn.customer_id, call_id, turn.audio_epoch, uuid4(), "Số một")
    assert backend.store_address_candidates(selection, 3, {}, selections={"pickup": candidate_id}) == 4
    assert backend.store_address_candidates(selection, 3, {}, selections={"pickup": candidate_id}) == 4
    draft = client.get(path, headers=customer).json()["data"]["state_snapshot"]
    assert draft["route"]["pickup"] == endpoints["pickup"][0]
    assert draft["route"]["dropoff"] is None and draft["route"]["confirmed"] is False
    assert draft["current_quote_id"] is None
    assert draft["candidate_sets"] == after["state_snapshot"]["candidate_sets"]
    with connect() as db:
        revisions = db.execute(
            "SELECT context_revision FROM call_events WHERE call_session_id=%s AND event_type='server.state.updated' ORDER BY seq",
            (call_id,),
        ).fetchall()
    assert [event["context_revision"] for event in revisions] == [3, 4]
    assert provider_requests == []


def test_vietmap_quote_projects_geojson_and_keeps_only_chosen_candidates(client, vietmap):
    calls, _ = vietmap
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)

    # Temporary storage: after confirmation only the chosen candidate survives in each slot.
    snapshot = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]["state_snapshot"]
    for slot in ("pickup", "dropoff"):
        kept = snapshot["candidate_sets"][slot]["candidates"]
        assert [c["address"]["place_ref"] for c in kept] == [place_ref("auto:synthetic.1")]
        assert snapshot["route"][slot]["provider"] == "VIETMAP"

    key = str(uuid4())
    quote_path = f"/calls/{call}/quotes"
    created = post(client, quote_path, customer, {"expected_context_revision": revision}, key)
    quote = validate(created, "/calls/{call_id}/quotes")["data"]
    replayed = post(client, quote_path, customer, {"expected_context_revision": revision}, key)
    assert replayed.json() == created.json()
    assert datetime.fromisoformat(replayed.headers["X-GSM-Request-Time"]) > datetime.fromisoformat(created.headers["X-GSM-Request-Time"])
    assert {o["vehicle_category"]: o["route"]["provider"] for o in quote["options"]} == {
        "CAR": "VIETMAP",
        "MOTORBIKE": "VIETMAP",
    }
    assert all(o["map_route"] is None for o in quote["options"])  # durable POST response has no geometry

    projected = client.get(f"/api/v1/quotes/{quote['quote_id']}", headers=customer)
    assert projected.headers["Cache-Control"] == "no-store"
    assert datetime.fromisoformat(projected.headers["X-GSM-Request-Time"]) >= datetime.fromisoformat(replayed.headers["X-GSM-Request-Time"])
    options = validate(projected, "/quotes/{quote_id}", "get")["data"]["options"]
    maps = {o["vehicle_category"]: o["map_route"] for o in options}
    assert (maps["CAR"]["provider"], maps["CAR"]["profile"]) == ("VIETMAP", "vietmap/car")
    assert (maps["MOTORBIKE"]["provider"], maps["MOTORBIKE"]["profile"]) == ("VIETMAP", "vietmap/motorcycle")
    assert maps["CAR"]["geometry"] == {"type": "LineString", "coordinates": CAR_LINE}
    assert maps["MOTORBIKE"]["geometry"]["coordinates"] == [[105.85, 21.03], [105.853, 21.036], [105.86, 21.04]]
    assert all("encoded_polyline" not in m for m in maps.values())

    with connect() as db:
        quotes = json.dumps(
            db.execute(
                "SELECT pickup, dropoff, route_metrics FROM quotes q JOIN quote_options o ON o.quote_id=q.id"
            ).fetchall(),
            default=str,
        )
        receipts = json.dumps(db.execute("SELECT response_body FROM idempotency_records").fetchall(), default=str)
    # Durable quote rows hold only the confirmed points and metrics, never geometry or other candidates.
    assert place_ref("auto:synthetic.1") in quotes and place_ref("auto:synthetic.2") not in quotes
    assert "LineString" not in quotes + receipts and TOKEN not in quotes + receipts
    assert sum("/autocomplete/v4" in url for _, url in calls) == 2
    assert sum("/route/v4" in url for _, url in calls) == 2


def test_motorbike_routing_unavailable_keeps_car_option(client, vietmap):
    _, state = vietmap
    state["motorcycle"] = "down"
    customer = login(client, CUSTOMER)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    assert {a["vehicle_category"]: a["status"] for a in quote["availability"]} == {
        "CAR": "READY",
        "MOTORBIKE": "PROVIDER_UNAVAILABLE",
    }
    assert [o["vehicle_category"] for o in quote["options"]] == ["CAR"]


def test_route_preview_is_scoped_read_only_and_uses_both_profiles(client, vietmap):
    _, provider = vietmap
    customer = login(client, CUSTOMER)
    operator = login(client, OPERATOR)
    call = create_call(client, customer, "LIVE")
    base = f"/api/v1/calls/{call}"
    revision = 0

    def preview(vehicle, expected, headers=customer):
        return client.post(
            f"{base}/route-preview",
            headers=headers,
            json={"vehicle_category": vehicle, "expected_context_revision": expected},
        )

    address = {"slot": "PICKUP", "query": "Synthetic public place", "expected_context_revision": revision}
    suggested = client.post(f"{base}/address-suggestions", headers=customer, json=address)
    assert suggested.status_code == 200, suggested.text
    assert (
        validate(suggested, "/calls/{call_id}/address-suggestions")["data"]["suggestions"][0]["place_ref"]
        == place_ref("auto:synthetic.1")
    )
    assert client.get(base, headers=customer).json()["data"]["context_revision"] == revision
    assert preview("CAR", revision).status_code == 422
    assert preview("CAR", revision, operator).status_code == 403
    assert preview("CAR", revision, {}).status_code == 401

    for index, slot in enumerate(("PICKUP", "DROPOFF")):
        issued = post(
            client,
            f"/calls/{call}/address-candidates",
            customer,
            {
                **address,
                "slot": slot,
                "expected_context_revision": revision,
            },
        )
        data = validate(issued, "/calls/{call_id}/address-candidates")["data"]
        revision = data["context_revision"]
        change = post(
            client,
            f"/calls/{call}/route-draft",
            customer,
            {
                "slot": slot,
                "candidate_id": data["candidates"][index]["candidate_id"],
                "expected_context_revision": revision,
            },
        )
        assert change.status_code == 200, change.text
        revision = validate(change, "/calls/{call_id}/route-draft")["data"]["context_revision"]

    before = client.get(base, headers=customer).json()["data"]
    assert before["state_snapshot"]["route"]["confirmed"] is False
    for vehicle, engine in (("CAR", "VIETMAP"), ("MOTORBIKE", "VIETMAP")):
        response = preview(vehicle, revision)
        assert response.status_code == 200, response.text
        result = validate(response, "/calls/{call_id}/route-preview")["data"]
        coordinates = result["map_route"]["geometry"]["coordinates"]
        assert result["map_route"]["provider"] == engine
        assert coordinates[0] == [105.85, 21.03]
        assert coordinates[-1] == [105.86, 21.04]

    assert preview("CAR", revision - 1).status_code == 409
    provider["motorcycle"] = "down"
    assert preview("MOTORBIKE", revision).status_code == 503
    assert client.get(base, headers=customer).json()["data"] == before
    with connect() as db:
        for table in ("quotes", "confirmation_requests", "bookings"):
            assert db.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0
        assert not db.execute("SELECT 1 FROM idempotency_records WHERE operation LIKE '%PREVIEW%'").fetchall()

    swapped = post(
        client, f"/calls/{call}/route-draft", customer, {"swap": True, "expected_context_revision": revision}
    )
    assert swapped.status_code == 200, swapped.text
    route = client.get(base, headers=customer).json()["data"]["state_snapshot"]["route"]
    assert route["pickup"]["place_ref"] == place_ref("auto:synthetic.2")
    assert route["dropoff"]["place_ref"] == place_ref("auto:synthetic.1")
    assert not route["confirmed"]


def test_device_location_uses_vietmap_reverse_and_keeps_gps_point(client, vietmap):
    calls, _ = vietmap
    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    body = location_body()
    response = post(client, f"/calls/{call}/location-candidates", customer, body)
    assert response.status_code == 200, response.text
    candidates = validate(response, "/calls/{call_id}/location-candidates")["data"]["candidates"]
    assert [c["address"]["display_address"] for c in candidates] == ["Synthetic street, Hà Nội, Việt Nam"]
    assert candidates[0]["address"]["location"] == body["location"]
    assert candidates[0]["address"]["provider"] == "VIETMAP"
    assert [url for _, url in calls] == ["https://maps.vietmap.vn/api/reverse/v4"]


def test_typing_suggestions_preserves_revision_until_explicit_selection(client, vietmap):
    calls, _ = vietmap
    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    body = {"slot": "PICKUP", "query": "Ga Ha Noi", "expected_context_revision": 0}
    for query in ("Ga Ha", "Ga Ha Noi"):
        response = client.post(
            f"/api/v1/calls/{call}/address-suggestions", json={**body, "query": query}, headers=customer
        )
        assert response.status_code == 200, response.text
        suggestion = validate(response, "/calls/{call_id}/address-suggestions")["data"]["suggestions"][0]
        assert set(suggestion) == {"label", "place_ref", "resolve_token"}
    assert len(calls) == 2 and all("/autocomplete/v4" in url for _, url in calls)
    token = suggestion["resolve_token"]
    for changed in ({"slot": "DROPOFF"}, {"query": "Other"}):
        stale = post(client, f"/calls/{call}/address-candidates", customer, {**body, **changed, "suggestion_token": token})
        assert stale.status_code == 409
    assert len(calls) == 2

    committed = post(client, f"/calls/{call}/address-candidates", customer, {**body, "suggestion_token": token})
    assert committed.status_code == 200
    assert committed.json()["data"]["context_revision"] == 1
    assert committed.json()["data"]["candidates"][0]["address"]["place_ref"] == suggestion["place_ref"]
    assert len(calls) == 3 and calls[-1][1].endswith("/place/v4")


def test_draft_keeps_shortlist_until_confirm_and_clear_rejects_stale_writes(client, vietmap):
    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    base = f"/calls/{call}"
    candidates = post(client, f"{base}/address-candidates", customer, {
        "slot": "PICKUP", "query": "Synthetic public place", "expected_context_revision": 0,
    }).json()["data"]["candidates"]
    for revision, item in enumerate(candidates[:2], start=1):
        write = post(client, f"{base}/route-draft", customer, {
            "slot": "PICKUP", "candidate_id": item["candidate_id"], "expected_context_revision": revision,
        })
        assert write.status_code == 200
    def read():
        return client.get(f"/api/v1{base}", headers=customer).json()["data"]
    assert read()["state_snapshot"]["route"]["pickup"] == candidates[1]["address"]
    cleared = post(client, f"{base}/route-draft", customer, {
        "slot": "PICKUP", "clear": True, "expected_context_revision": 3,
    })
    assert cleared.status_code == 200
    stale = post(client, f"{base}/route-draft", customer, {
        "slot": "PICKUP", "candidate_id": candidates[0]["candidate_id"], "expected_context_revision": 3,
    })
    assert stale.json()["error"]["code"] == "STALE_CONTEXT"
    snapshot = read()["state_snapshot"]
    assert snapshot["route"]["pickup"] is None and snapshot["candidate_sets"]["pickup"] is None


@pytest.mark.parametrize("category,line,profile", [("CAR", CAR_LINE, "vietmap/car"),
                                                 ("MOTORBIKE", BIKE_LINE, "vietmap/motorcycle")])
def test_booked_map_route_survives_expired_quote_and_projection_loss(client, vietmap, category, line, profile):
    from src.gsm import map_projection
    calls, provider = vietmap
    customer = login(client, CUSTOMER)
    operator = login(client, OPERATOR)
    call, revision = route_call(client, customer)
    quote = quote_call(client, customer, call, revision)
    option = next(o for o in quote["options"] if o["vehicle_category"] == category)
    confirmation = post(client, f"/calls/{call}/confirmation-requests", customer, {
        "quote_id": quote["quote_id"], "selected_option_id": option["option_id"],
        "expected_context_revision": revision,
    }).json()["data"]
    key = confirmation["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": confirmation["summary_hash"], "expected_context_revision": revision,
    }).status_code == 201
    booked = post(client, "/bookings", customer, {
        "confirmation_request_id": key, "expected_context_revision": revision,
    }, key)
    assert booked.status_code == 201, booked.text
    booking = booked.json()["data"]
    with connect() as db:
        db.execute("UPDATE quotes SET expires_at=now()-interval '1 hour' WHERE id=%s", (quote["quote_id"],))
        db.execute("UPDATE call_sessions SET status='ENDED',ended_at=now() WHERE id=%s", (call,))
    with map_projection._lock:
        map_projection._items.clear()
    url = f"/api/v1/bookings/{booking['booking_id']}/map-route"
    before = client.get(url.removesuffix('/map-route'), headers=customer).json()["data"]
    count = len(calls)
    with connect() as db:
        db.execute("""INSERT INTO users (id,email,password_hash,display_name,role)
            SELECT %s,'map-outsider@example.test',password_hash,'Other','CUSTOMER'
            FROM users WHERE email=%s""", (uuid4(), CUSTOMER))
    outsider = login(client, "map-outsider@example.test")
    assert client.get(url).status_code == 401
    assert client.get(url, headers=outsider).status_code == 404
    assert client.get(url, headers=operator).status_code == 404
    assert len(calls) == count
    for _ in range(2):
        response = client.get(url, headers=customer)
        assert response.status_code == 200, response.text
        data = validate(response, "/bookings/{booking_id}/map-route", "get")["data"]
        assert response.headers["cache-control"] == "no-store"
        assert data["map_route"]["profile"] == profile
        assert data["map_route"]["geometry"]["coordinates"] == line
    assert len(calls) == count + 2
    provider["car" if category == "CAR" else "motorcycle"] = "down"
    assert client.get(url, headers=customer).status_code == 503
    after = client.get(url.removesuffix('/map-route'), headers=customer).json()["data"]
    before.pop("cancellation_checked_at", None)
    after.pop("cancellation_checked_at", None)
    assert after == before
    with connect() as db:
        for table in ("quotes", "quote_options", "bookings", "idempotency_records"):
            saved = json.dumps(db.execute(f"SELECT to_jsonb(t) AS data FROM {table} t").fetchall(), default=str)
            assert "LineString" not in saved


def _book_approach(client, customer, category, rider="SELF"):
    call, revision = route_call(client, customer, booking_for=rider)
    quote = quote_call(client, customer, call, revision)
    option = next(item for item in quote["options"] if item["vehicle_category"] == category)
    prepared = post(client, f"/calls/{call}/confirmation-requests", customer, {
        "quote_id": quote["quote_id"], "selected_option_id": option["option_id"], "expected_context_revision": revision,
    })
    key = validate(prepared, "/calls/{call_id}/confirmation-requests")["data"]["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "summary_hash": prepared.json()["data"]["summary_hash"], "expected_context_revision": revision,
    }).status_code == 201
    booked = post(client, "/bookings", customer, {"confirmation_request_id": key, "expected_context_revision": revision}, key)
    assert booked.status_code == 201
    return validate(booked, "/bookings")["data"]


@pytest.mark.parametrize(("category", "rider", "profile", "line"), [
    ("CAR", "SELF", "car", CAR_LINE),
    ("MOTORBIKE", "OTHER", "motorcycle", BIKE_LINE),
])
def test_pickup_approach_uses_exact_frozen_catalog_vehicle(client, vietmap, category, rider, profile, line):
    _, provider = vietmap
    customer = login(client, CUSTOMER)
    booking = _book_approach(client, customer, category, rider)
    booking_id = booking["booking_id"]
    booking_url = f"/api/v1/bookings/{booking_id}"
    url = f"{booking_url}/pickup-approach"
    pickup = booking["pickup"]["location"]
    assert booking["booking_for"] == rider
    assert "fleet_catalog_location" not in booking and "vehicle_location" not in booking["dispatch_snapshot"]
    with connect() as db:
        expected = db.execute("""SELECT b.fleet_catalog_location,v.lat,v.lng,v.vehicle_ref
            FROM bookings b JOIN fleet_vehicles v ON v.vehicle_ref=b.fleet_vehicle_ref WHERE b.id=%s""", (booking_id,)).fetchone()
        db.execute("UPDATE quotes SET expires_at=now()-interval '1 hour' WHERE id=%s", (booking["quote_id"],))
        db.execute("UPDATE call_sessions SET status='ENDED',ended_at=now() WHERE id=%s", (booking["call_session_id"],))
        db.execute("""INSERT INTO users (id,email,password_hash,display_name,role)
            SELECT %s,'approach-outsider@example.test',password_hash,'Other','CUSTOMER' FROM users WHERE email=%s""", (uuid4(), CUSTOMER))
    vehicle = {key: expected[key] for key in ("lat", "lng")}
    assert expected["vehicle_ref"] == booking["dispatch_snapshot"]["vehicle_ref"]
    assert vehicle == expected["fleet_catalog_location"] and vehicle != pickup
    provider["routes"].clear()
    assert client.get(url).status_code == 401
    assert client.get(url, headers=login(client, OPERATOR)).status_code == 404
    assert client.get(url, headers=login(client, "approach-outsider@example.test")).status_code == 404
    assert client.get(f"/api/v1/bookings/{uuid4()}/pickup-approach", headers=customer).status_code == 404
    assert provider["routes"] == []

    def approach():
        result = client.get(url, headers=customer)
        assert result.status_code == 200 and result.headers["Cache-Control"] == "no-store"
        return validate(result, "/bookings/{booking_id}/pickup-approach", "get")["data"]

    with connect() as db:
        db.execute("UPDATE bookings SET fleet_catalog_location='null'::jsonb WHERE id=%s", (booking_id,))
    hidden = approach()
    assert hidden["status"] == "LOCATION_UNAVAILABLE" and hidden["vehicle_location"] is None
    assert hidden["map_route"] is None and provider["routes"] == []
    with connect() as db:
        db.execute("UPDATE bookings SET fleet_catalog_location=NULL WHERE id=%s", (booking_id,))
    assert approach()["location_source"] == "LEGACY_CATALOG"
    with connect() as db:
        db.execute("UPDATE fleet_vehicles SET lat=lat+0.01 WHERE vehicle_ref=%s", (expected["vehicle_ref"],))
    assert approach()["status"] == "LOCATION_UNAVAILABLE"
    with connect() as db:
        db.execute("UPDATE bookings SET fleet_catalog_location=%s WHERE id=%s", (Jsonb(vehicle), booking_id))

    provider[profile] = "down"
    fallback = approach()
    assert fallback == {"booking_id": booking_id, "status": "ROUTE_UNAVAILABLE", "vehicle_location": vehicle,
                        "pickup_location": pickup, "location_source": "CATALOG_SNAPSHOT", "map_route": None}
    provider[profile] = "ok"
    ready = approach()
    assert ready["status"] == "READY" and ready["vehicle_location"] == vehicle
    assert ready["map_route"]["profile"] == f"vietmap/{profile}"
    assert ready["map_route"]["geometry"]["coordinates"] == line
    assert provider["routes"][-1] == (profile, [f"{point['lat']:.6f},{point['lng']:.6f}" for point in (vehicle, pickup)])
    detail = client.get(booking_url, headers=customer).json()["data"]
    detail.pop("cancellation_checked_at", None)
    assert detail == booking
    with connect() as db:
        db.execute("UPDATE quotes SET pickup=jsonb_set(pickup,'{location}',%s) WHERE id=%s",
                   (Jsonb(vehicle), booking["quote_id"]))
    routed = len(provider["routes"])
    at_pickup = approach()
    assert at_pickup["status"] == "AT_PICKUP" and at_pickup["map_route"] is None
    assert at_pickup["vehicle_location"] == at_pickup["pickup_location"] == vehicle
    assert len(provider["routes"]) == routed


def test_pickup_approach_discards_inflight_geometry_after_cancel(client, vietmap):
    _, provider = vietmap
    customer = login(client, CUSTOMER)
    booking = _book_approach(client, customer, "CAR")
    path = f"/api/v1/bookings/{booking['booking_id']}"
    started, resume = Event(), Event()

    def delay_route():
        started.set()
        assert resume.wait(15)

    provider["before_route"] = delay_route
    with ThreadPoolExecutor(1) as pool:
        inflight = pool.submit(client.get, path + "/pickup-approach", headers=customer)
        try:
            assert started.wait(15)
            cancelled = client.post(path + "/cancel", headers=customer, json={"confirmed": True})
            assert cancelled.status_code == 200 and cancelled.json()["data"]["status"] == "CANCELLED"
        finally:
            resume.set()
        result = inflight.result(timeout=15)
    inactive = validate(result, "/bookings/{booking_id}/pickup-approach", "get")["data"]
    assert inactive["status"] == "BOOKING_INACTIVE" and inactive["pickup_location"] == booking["pickup"]["location"]
    assert inactive["vehicle_location"] is None and inactive["map_route"] is None and inactive["location_source"] is None
    routed = len(provider["routes"])
    assert client.get(path + "/pickup-approach", headers=customer).json()["data"] == inactive
    assert len(provider["routes"]) == routed
