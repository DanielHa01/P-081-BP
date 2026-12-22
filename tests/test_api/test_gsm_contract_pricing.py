"""Contract examples, fleet feasibility and fare rules (provider independent)."""

import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from src.gsm import providers, quotes, state
from src.gsm.api import OPERATIONS, WEB_SESSION_OPERATIONS, router
from src.gsm.auth import now
from src.gsm.contract import CONTRACT, validator


def test_operations_and_all_examples_match_contract():
    from pathlib import Path

    specs = [spec for path in CONTRACT["paths"].values() for spec in path.values()]
    names = set(OPERATIONS) | set(WEB_SESSION_OPERATIONS)
    assert len(specs) == len(names)
    assert {s["operationId"] for s in specs} == names == {r.operation_id for r in router.routes}
    assert {s["operation_id"] for s in CONTRACT["x-operations-index"]} == names
    for fixture in json.loads(Path("docs/contracts/reference/examples.json").read_text("utf-8"))["fixtures"]:
        validator({"$ref": fixture["schema"]}).validate(fixture["value"])


@pytest.mark.parametrize("category", ["CAR", "MOTORBIKE"])
def test_category_feasibility_boundary(category):
    inputs = providers.FLEET_INPUTS[category]
    limit = inputs["remaining_range_m"] - inputs["approach_m"] - inputs["reserve_m"]
    assert providers.fleet(limit, category)["vehicle_ready"]
    assert not providers.fleet(limit + 1, category)["vehicle_ready"]


@pytest.mark.parametrize(
    "distance,expected",
    [
        (0, 10000),
        (1000, 10000),
        (1001, 10100),
        (5000, 30000),
        (5001, 30100),
        (6000, 34000),
    ],
)
def test_tier_fare_integer_rounding_and_included_distance(distance, expected):
    rules = providers.FareRules(
        base_vnd=10000,
        included_distance_m=1000,
        rounding_vnd=100,
        bands=[{"up_to_m": 5000, "per_km_vnd": 5000}, {"up_to_m": None, "per_km_vnd": 4000}],
    )
    assert rules.fare(distance) == expected


def test_invalid_bands_do_not_silently_undercharge():
    with pytest.raises(ValueError):
        providers.FareRules(base_vnd=10000, included_distance_m=1000, bands=[{"up_to_m": 500, "per_km_vnd": 100}]).fare(
            2000
        )


@pytest.mark.parametrize("trusted_voice", [True, False])
def test_voice_quote_notifies_call_subscribers(monkeypatch, trusted_voice):
    call_id, quote_id, customer_id = uuid4(), uuid4(), uuid4()
    call = {"id": call_id, "customer_id": customer_id, "context_revision": 5, "audio_epoch": 2, "voice_mode": "LIVE",
            "state_snapshot": {"current_quote_id": None, "route": {"pickup": {}, "dropoff": {}}}}
    persisted = {"id": quote_id, "expires_at": now() + timedelta(minutes=5)}
    metrics = Mock(distance_m=1200, duration_s=420)
    option = {"service_type_id": uuid4(), "id": uuid4(), "basis": "PROJECT_DEMO", "version": "v1",
              "display_name": "Eco", "code": "ECO", "vehicle_category": "CAR"}
    monkeypatch.setattr(quotes, "_recheck", lambda *args, **kwargs: call)
    monkeypatch.setattr(quotes, "_ready_options", lambda *args: ([(option, SimpleNamespace(metrics=metrics),
                                                               {"eta_s": 120})], []))
    monkeypatch.setattr(quotes, "_fare_amount", lambda *args: 25000)
    monkeypatch.setattr(quotes, "invalidate_quote", Mock())
    monkeypatch.setattr(quotes, "row", lambda *args: persisted)
    monkeypatch.setattr(quotes.map_projection, "put", Mock())
    monkeypatch.setattr(quotes, "save_call", Mock())
    monkeypatch.setattr(quotes, "_quote_data", lambda db, result: result)
    events = Mock()
    monkeypatch.setattr(state, "append_event", events)
    db = Mock()

    quotes.create_quote(db, {}, call_id, {"expected_current_quote_id": None},
                        prepared=SimpleNamespace(error=None), trusted_voice=trusted_voice)

    assert call["state_snapshot"]["current_quote_id"] == str(quote_id)
    assert call["state_snapshot"]["workflow_state"] == "PRESENTING_OPTIONS"
    if trusted_voice:
        events.assert_called_once_with(db, call, "server.state.updated", {
            "context_revision": 5, "audio_epoch": 2, "resource": "CALL",
        })
    else:
        events.assert_not_called()
