"""Country coverage and the transition from Hanoi seed to national dispatch."""

import json

import pytest
from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm import fleet, providers, vietmap
from src.gsm.auth import GsmError, now
from src.gsm.coverage import classify_vietnam
from src.gsm.db import connect, seed_pilot_catalog
from src.gsm.fleet_import import import_snapshot
from src.gsm.routing import RouteMetrics, RouteResult
from src.gsm.seed_data.fleet.build_national_fleet import HUBS, build
from tests.test_api.test_gsm_postgres import (
    CUSTOMER,
    OPERATOR,
    build_confirmation,
    create_call,
    login,
    offer,
    post,
    validate,
)
from tests.test_api.test_gsm_postgres import client as _postgres_client

client = _postgres_client


@pytest.mark.parametrize(("lat", "lng", "expected"), [
    (21.0287, 105.8524, "inside"),  # Hanoi
    (16.0716, 108.2086, "inside"),  # Da Nang
    (10.7825, 106.6775, "inside"),  # Ho Chi Minh City
    (22.5008, 103.9613, "inside"),  # Vietnam side of the Lao Cai crossing
    (23.3642, 105.3151, "inside"),  # Lung Cu
    (21.9771, 106.7167, "unknown"),  # close to Huu Nghi, the two sources do not settle the point
    (22.092, 106.755, "outside"),  # Pingxiang, within the overall rectangle
    (16.556, 104.752, "outside"),  # Savannakhet
    (13.658, 102.568, "outside"),  # Poipet
    (10.17082, 103.99251, "inside"),  # Phu Quoc
    (8.73190, 106.62800, "inside"),  # Con Dao
    (15.37950, 109.11700, "inside"),  # Ly Son
    (14, 112, "unknown"),  # open water
    (35.68, 139.69, "outside"),
])
def test_vietnam_classification(lat, lng, expected):
    assert classify_vietnam({"lat": lat, "lng": lng}) == expected


def test_search_tries_domestic_match_after_foreign_results(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_service_region", "VIETNAM")
    monkeypatch.setattr(vietmap, "suggest", lambda *args, **kwargs: [{"ref": str(i)} for i in range(4)])
    monkeypatch.setattr(vietmap, "resolve", lambda ref, query: {
        "display_address": "Synthetic POI", "location": {"lat": 16.0716, "lng": 108.2086} if ref == "3"
        else {"lat": 22.092, "lng": 106.755},
    })
    assert [address["location"]["lat"] for address in vietmap.search("Synthetic POI")] == [16.0716]
    with pytest.raises(GsmError) as error:
        providers.require_service_location({"lat": 22.092, "lng": 106.755})
    assert error.value.data["code"] == "OUTSIDE_VIETNAM"
    with pytest.raises(GsmError) as error:
        providers.require_service_location({"lat": 14, "lng": 112})
    assert error.value.data["code"] == "LOCATION_UNVERIFIED"


@pytest.mark.parametrize("provider", ["VIETMAP", "NOMINATIM_OSRM"])
@pytest.mark.parametrize(("points", "code"), [
    ([(22.092, 106.755), (16.556, 104.752)], "OUTSIDE_VIETNAM"),
    ([(22.092, 106.755), (21.9771, 106.7167)], "LOCATION_UNVERIFIED"),
    ([], None),
])
def test_text_search_reports_only_verified_foreign_matches(monkeypatch, provider, points, code):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_service_region", "VIETNAM")
    monkeypatch.setattr(settings, "gsm_map_provider", provider)
    monkeypatch.setattr(vietmap, "suggest", lambda *args, **kwargs: [{"ref": str(i)} for i in range(len(points))])
    monkeypatch.setattr(vietmap, "resolve", lambda ref, query: {
        "display_address": "Synthetic POI", "location": dict(zip(("lat", "lng"), points[int(ref)])),
    })
    monkeypatch.setattr(providers, "_request", lambda *args, **kwargs: [
        {"display_name": "Synthetic POI", "place_id": i, "lat": lat, "lon": lng}
        for i, (lat, lng) in enumerate(points)
    ])
    if code is None:
        assert providers.geocode("Synthetic POI", "LIVE") == []
    else:
        with pytest.raises(GsmError) as error:
            providers.geocode("Synthetic POI", "LIVE")
        assert error.value.data["code"] == code


def test_national_dataset_count_and_clusters():
    rows = build()
    assert len({row["vehicle_ref"] for row in rows}) == len(rows) == 3000
    assert len({(row["lat"], row["lng"]) for row in rows}) == len(HUBS) == 71
    assert {row["service_code"] for row in rows} == {"ECO", "BIKE", "CAR5", "CAR7"}
    assert len({row["model_code"] for row in rows}) == 6
    assert all(row["driver_display_name"] for row in rows)
    assert all(row["driver_display_name"].strip() for row in rows)


def pickup(lat, lng):
    return {"location": {"lat": lat, "lng": lng}}


def vehicle_count(db, region):
    return db.execute(
        "SELECT count(*) AS count FROM fleet_vehicles WHERE region_code=%s", (region,),
    ).fetchone()["count"]


@pytest.mark.parametrize(("rider", "category", "service", "rank"), [
    ("SELF", "CAR", "ECO", 0),
    ("OTHER", "MOTORBIKE", "BIKE", 3),
])
def test_national_booking_persists_selected_vehicle_and_reads_it_after_login(client, monkeypatch, rider, category, service, rank):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_service_region", "VIETNAM")
    monkeypatch.setattr(settings, "gsm_manual_input_policy", "NONVOICE_PILOT")
    seed_pilot_catalog()
    locations = {"Bảo tàng Chăm": (16.059, 108.223), "Chợ Hàn": (16.068, 108.224)}
    monkeypatch.setattr(providers, "geocode", lambda query, *_args, **_kwargs: [{
        "display_address": query, "place_ref": query, "provider": "SYNTHETIC_QA",
        **pickup(*locations[query]),
    }])
    monkeypatch.setattr(providers, "route", lambda _a, _b, _mode, travel_mode: RouteResult(
        metrics=RouteMetrics(provider="VIETMAP", travel_mode=travel_mode, distance_m=3000, duration_s=480),
    ))
    customer = login(client, CUSTOMER)
    call_id = create_call(client, customer, "LIVE")
    path = f"/calls/{call_id}"
    revision = 0
    if rider == "OTHER":
        context = post(client, f"{path}/booking-context", customer, {"booking_for": rider, "expected_context_revision": revision})
        assert context.status_code == 200
        revision = context.json()["data"]["context_revision"]
    pair = {}
    for slot, query in zip(("PICKUP", "DROPOFF"), locations):
        response = post(client, f"{path}/address-candidates", customer, {"slot": slot, "query": query, "expected_context_revision": revision})
        data = validate(response, "/calls/{call_id}/address-candidates")["data"]
        revision = data["context_revision"]
        pair[slot.lower() + "_candidate_id"] = data["candidates"][0]["candidate_id"]
    route = post(client, f"{path}/route-confirmations", customer, {**pair, "expected_context_revision": revision})
    revision = validate(route, "/calls/{call_id}/route-confirmations")["data"]["context_revision"]
    confirmation = offer(client, customer, call_id, revision, option_index=rank)
    assert "Tổng cước là " in confirmation["summary_text"]
    assert "thử nghiệm" not in confirmation["summary_text"] and "mô phỏng" not in confirmation["summary_text"]
    key = confirmation["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "expected_context_revision": revision, "summary_hash": confirmation["summary_hash"],
    }).status_code == 201
    with connect() as db:
        expected = fleet.candidate(db, 3000, service, pickup(*locations["Bảo tàng Chăm"]))
    body = {"expected_context_revision": revision, "confirmation_request_id": key}
    booked = post(client, "/bookings", customer, body, key)
    result = validate(booked, "/bookings")["data"]
    assert booked.status_code == 201 and result["booking_code"].startswith("GSM-")
    assert "DEMO" not in result["booking_code"] and result["vehicle_category"] == category and result["booking_for"] == rider
    assert booked.content == post(client, "/bookings", customer, body, key).content
    snapshot = result["dispatch_snapshot"]
    assert snapshot["vehicle_ref"] == expected["vehicle_ref"]
    assert snapshot["driver_display_name"] and snapshot["driver_display_name"] == expected["driver_display_name"]
    assert snapshot["plate_display"] is None and snapshot["catalog_vehicle_code"] == expected["plate_display"]
    assert snapshot["model_code"] == expected["model_code"] and snapshot["model_name"]
    assert snapshot["vehicle_source"] == "SIMULATED_CATALOG"
    assert not {"lat", "lng", "battery_pct", "observed_at", "source_id"} & snapshot.keys()
    booking_path = f"/api/v1/bookings/{result['booking_id']}"
    relogin = login(client, CUSTOMER)
    detail = client.get(booking_path, headers=relogin)
    assert validate(detail, "/bookings/{booking_id}", "get")["data"]["dispatch_snapshot"] == snapshot
    history = client.get(f"/api/v1/bookings?booking_code={result['booking_code'].lower()}", headers=relogin)
    assert validate(history, "/bookings", "get")["data"]["items"] == [result]
    alternate = "GSM-DEMO-" + result["booking_code"].removeprefix("GSM-")
    alias = client.get(f"/api/v1/bookings?booking_code={alternate}", headers=relogin)
    assert alias.json()["data"]["items"] == [result]
    assert client.get(booking_path, headers=login(client, OPERATOR)).status_code == 404
    with connect() as db:
        stored = db.execute("SELECT fleet_vehicle_ref,dispatch_snapshot FROM bookings WHERE id=%s", (result["booking_id"],)).fetchone()
        assert stored == {"fleet_vehicle_ref": expected["vehicle_ref"], "dispatch_snapshot": snapshot}

    # Old receipts omitted the projection fields and may have carried an English placeholder.
    legacy = {field: snapshot[field] for field in ("accepted_at", "vehicle_ref", "eta_s", "provider")}
    legacy.update(vehicle_label="Simulated " + category, driver_display_name="Simulated driver")
    with connect() as db:
        db.execute("UPDATE bookings SET dispatch_snapshot=%s WHERE id=%s", (Jsonb(legacy), result["booking_id"]))
    restored = client.get(booking_path, headers=relogin).json()["data"]["dispatch_snapshot"]
    assert restored == snapshot
    legacy["driver_display_name"] = "Tên hiển thị đã lưu"
    with connect() as db:
        db.execute("UPDATE bookings SET dispatch_snapshot=%s WHERE id=%s", (Jsonb(legacy), result["booking_id"]))
    restored = client.get(booking_path, headers=relogin).json()["data"]["dispatch_snapshot"]
    assert restored == {**snapshot, "driver_display_name": "Tên hiển thị đã lưu"}
    assert booked.content == post(client, "/bookings", customer, body, key).content


def test_upgrade_catalog_and_isolate_measured_fleet(client, monkeypatch):
    gia_lam = pickup(20.99036, 105.94537)
    da_nang = pickup(16.0716, 108.2086)
    remote = pickup(23.3642, 105.3151)
    with connect() as db:
        legacy = fleet.allocate(db, 3200, "BIKE", pickup(21.025, 105.841))
        assert legacy
    customer = login(client, CUSTOMER)
    _, revision, confirmation = build_confirmation(client, customer)
    key = confirmation["confirmation_request_id"]
    assert post(client, f"/confirmation-requests/{key}/presentations", customer, {
        "expected_context_revision": revision, "summary_hash": confirmation["summary_hash"],
    }).status_code == 201
    booking = post(client, "/bookings", customer, {
        "expected_context_revision": revision, "confirmation_request_id": key,
    }, key)
    assert booking.status_code == 201
    history_path = "/api/v1/bookings/" + booking.json()["data"]["booking_id"]
    before = client.get(history_path, headers=customer).json()["data"]
    monkeypatch.setattr(get_settings(), "gsm_service_region", "VIETNAM")
    seed_pilot_catalog()
    after = client.get(history_path, headers=customer).json()["data"]
    assert after.pop("cancellation_checked_at") >= before.pop("cancellation_checked_at")
    assert after == before
    with connect() as db:
        assert vehicle_count(db, "VIETNAM") == 3000
        assert vehicle_count(db, "HANOI") == 48
        assert db.execute("SELECT count(*) AS n FROM pricing_policies WHERE region_code='VIETNAM'").fetchone()["n"] == 4
        assert fleet.candidate(db, 5000, "BIKE", remote) is None
        bike = fleet.allocate(db, 5000, "BIKE", gia_lam)
        assert bike and bike["approach_m"] == 0 and bike["vehicle_ref"].startswith("SIMV-VN-")
        car = fleet.candidate(db, 10_000, "ECO", da_nang)
        assert car and car["approach_m"] == 0
        assert fleet.candidate(db, 600_000, "ECO", da_nang) is None
        db.execute("UPDATE fleet_vehicles SET driver_display_name=NULL WHERE vehicle_ref=%s", (bike["vehicle_ref"],))
        db.execute("UPDATE fleet_vehicles SET driver_display_name='Tên hồ sơ' WHERE vehicle_ref=%s", (car["vehicle_ref"],))
    seed_pilot_catalog()
    with connect() as db:
        assert vehicle_count(db, "VIETNAM") == 3000
        for vehicle, name in ((bike, bike["driver_display_name"]), (car, "Tên hồ sơ")):
            assert db.execute("SELECT driver_display_name FROM fleet_vehicles WHERE vehicle_ref=%s",
                              (vehicle["vehicle_ref"],)).fetchone()["driver_display_name"] == name
        for ref in (legacy["vehicle_ref"], bike["vehicle_ref"]):
            assert db.execute("SELECT available FROM fleet_vehicles WHERE vehicle_ref=%s", (ref,)).fetchone() == {"available": False}
        instant = now().isoformat()
        snapshot = {"schema_version": 1, "source_id": "qa-feed", "region_code": "VIETNAM", "captured_at": instant,
                    "range_basis": "SOURCE_ESTIMATE", "price_basis": "PROJECT_DEMO",
                    "vehicles": [{"vehicle_id": "qa-measured-1", "service_code": "BIKE", "model_code": "VF_FELIZ_S",
                                  "observed_at": instant, "status": "AVAILABLE", "battery_pct": 75,
                                  "remaining_range_m": 100_000, "reserve_m": 5000, **da_nang["location"]}]}
        import_snapshot(db, json.dumps(snapshot).encode(), activate=True)
        assert fleet.candidate(db, 5000, "BIKE", gia_lam) is None
        measured = db.execute("SELECT vehicle_ref FROM fleet_vehicles WHERE region_code='VIETNAM' AND observed_at IS NOT NULL").fetchone()
        assert fleet.candidate(db, 5000, "BIKE", da_nang)["vehicle_ref"] == measured["vehicle_ref"]
