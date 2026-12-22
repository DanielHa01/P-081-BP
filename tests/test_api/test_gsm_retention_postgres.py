"""Provider search results are purged after retention; confirmed points and replays stay valid."""

import asyncio
import json
from datetime import timedelta
from uuid import uuid4

from src.config import get_settings
from src.gsm import retention
from src.gsm.auth import now
from src.gsm.db import connect
from src.gsm.vietmap import place_ref
from tests.test_api.test_gsm_maps_postgres import quote_call, route_call
from tests.test_api.test_gsm_postgres import CUSTOMER, create_call, login, post, validate
from tests.test_api.test_gsm_vietmap_postgres import client, vietmap  # noqa: F401  (fixtures)


def stored_text():
    with connect() as db:
        rows = [
            db.execute("SELECT response_body FROM idempotency_records").fetchall(),
            db.execute("SELECT state_snapshot FROM call_sessions").fetchall(),
        ]
    return json.dumps(rows, default=str)


def test_purge_removes_expired_candidates_but_keeps_confirmed_route_and_valid_replay(client, vietmap, monkeypatch):  # noqa: F811
    customer = login(client, CUSTOMER)
    confirmed_call, revision = route_call(client, customer)  # two searches + confirmation
    abandoned_call = create_call(client, customer, "LIVE")
    search = {"slot": "PICKUP", "query": "synthetic public place", "expected_context_revision": 0}
    search_key = str(uuid4())
    original = post(client, f"/calls/{abandoned_call}/address-candidates", customer, search, search_key)
    assert original.status_code == 200, original.text
    unchosen_ref = place_ref("auto:synthetic.2")
    assert unchosen_ref in stored_text()

    # Within retention nothing is touched.
    assert retention.purge_provider_results() == {"receipts": 0, "snapshots": 0}

    # Two hours later: receipts (3 searches) and both calls' expired candidate sets are purged.
    monkeypatch.setattr(retention, "now", lambda: now() + timedelta(hours=2))
    assert retention.purge_provider_results() == {"receipts": 3, "snapshots": 2}
    assert retention.purge_provider_results() == {"receipts": 0, "snapshots": 0}  # idempotent
    assert unchosen_ref not in stored_text()

    # Late replay: same status, already expired set, no candidates, still valid per contract.
    replay = post(client, f"/calls/{abandoned_call}/address-candidates", customer, search, search_key)
    assert replay.status_code == 200 and replay.headers["Idempotency-Replayed"] == "true"
    replayed = validate(replay, "/calls/{call_id}/address-candidates")["data"]
    first = original.json()["data"]
    assert replayed["candidates"] == []
    assert {k: replayed[k] for k in ("candidate_set_id", "expires_at", "slot")} == {
        k: first[k] for k in ("candidate_set_id", "expires_at", "slot")
    }
    operation = client.get(f"/api/v1/operations/{search_key}?operation=SEARCH_ADDRESS", headers=customer)
    assert validate(operation, "/operations/{idempotency_key}", "get")["data"]["status"] == "SUCCEEDED"

    # The confirmed route is untouched and still quotes; revision did not move.
    call = validate(client.get(f"/api/v1/calls/{confirmed_call}", headers=customer), "/calls/{call_id}", "get")["data"]
    assert call["context_revision"] == revision
    assert call["state_snapshot"]["route"]["pickup"]["place_ref"] == place_ref("auto:synthetic.1")
    assert all(s["candidates"] == [] for s in call["state_snapshot"]["candidate_sets"].values())
    quote = quote_call(client, customer, confirmed_call, revision)
    assert {o["vehicle_category"] for o in quote["options"]} == {"CAR", "MOTORBIKE"}


def test_open_candidate_set_is_not_purged(client, vietmap, monkeypatch):  # noqa: F811
    customer = login(client, CUSTOMER)
    call = create_call(client, customer, "LIVE")
    search = {"slot": "DROPOFF", "query": "synthetic public place", "expected_context_revision": 0}
    assert post(client, f"/calls/{call}/address-candidates", customer, search).status_code == 200
    # Even with the shortest retention, a set that has not expired keeps its candidates.
    monkeypatch.setattr(retention, "now", lambda: now() + timedelta(minutes=1))
    counts = retention.purge_provider_results(timedelta(seconds=0))
    assert counts["snapshots"] == 0
    snapshot = client.get(f"/api/v1/calls/{call}", headers=customer).json()["data"]["state_snapshot"]
    assert len(snapshot["candidate_sets"]["dropoff"]["candidates"]) == 2


def test_periodic_job_is_disabled_by_zero_interval(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_provider_result_purge_interval_s", 0)
    assert asyncio.run(retention.run_periodically()) is None
