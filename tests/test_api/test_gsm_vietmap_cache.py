import json
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from redis.exceptions import ConnectionError as RedisConnectionError

from src.agents import voice_address_judge
from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
from src.config import get_settings
from src.gsm import vietmap, vietmap_cache
from src.gsm.auth import GsmError
from tests.test_api.test_voice_booking_graph import Replay, address_update, booking_meaning


class RedisStub:
    def __init__(self):
        self.entries = {}
        self.seconds = 0

    def get(self, key):
        if key in self.entries:
            encoded, expiry = self.entries[key]
            if expiry > self.seconds:
                return encoded
            del self.entries[key]

    def set(self, key, value, *, ex):
        self.entries[key] = (value, self.seconds + ex)


PLACE = {"display": "Ga Hà Nội, Hà Nội", "lat": 21.024, "lng": 105.841}
ROWS = [
    {"ref_id": "ref-a", "display": "Ga Hà Nội, Hà Nội"},
    {"ref_id": "ref-b", "display": "Ga Hà Nội, Hà Nội"},
]
PARAMS = {"text": "Ga Hà Nội ở Quận Đống Đa", "focus": "21.020000,105.840000", "display_type": 5}


@pytest.fixture
def cache_io(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "vietmap_api_key", SecretStr("test-provider-key"))
    monkeypatch.setattr(settings, "redis_url", SecretStr("redis://cache"))
    monkeypatch.setattr(settings, "vietmap_autocomplete_cache_ttl_s", 30)
    monkeypatch.setattr(settings, "vietmap_place_cache_ttl_s", 60)
    store = RedisStub()
    monkeypatch.setattr(vietmap_cache, "_connection", lambda _: store)
    send = Mock(side_effect=lambda _, url, **kwargs: httpx.Response(
        200, json=ROWS if "/autocomplete/" in url else PLACE,
    ))
    monkeypatch.setattr(vietmap, "private_request", send)
    return store, send


def test_cache_returns_equivalent_results_and_avoids_autocomplete_and_place_calls(cache_io, monkeypatch):
    store, send = cache_io
    emit = Mock()
    monkeypatch.setattr(vietmap_cache, "instant", emit)

    cold = vietmap._get("autocomplete", PARAMS)
    assert cold == ROWS == vietmap._get("autocomplete", PARAMS)
    first = vietmap.resolve("ref-a", "Ga Hà Nội")
    assert first == vietmap.resolve("ref-a", "Ga Hà Nội")
    assert send.call_count == 2
    assert send.call_args_list[0].kwargs["params"]["display_type"] == 6
    assert len(store.entries) == 2
    assert all(key.startswith("gsm08:vietmap:v1:") for key in store.entries)
    assert all(
        sensitive not in key for key in store.entries
        for sensitive in ("Ga Hà Nội", "21.020000", "ref-a", "test-provider-key")
    )
    assert [entry.args[0] for entry in emit.call_args_list] == [
        "vietmap.autocomplete.cache.miss", "vietmap.autocomplete.cache.hit",
        "vietmap.place.cache.miss", "vietmap.place.cache.hit",
    ]
    assert sum(entry.kwargs.get("api_calls_avoided", 0) for entry in emit.call_args_list) == 2


@pytest.mark.parametrize("enabled", [False, True])
def test_parallel_booking_addresses_verify_each_role_with_cache_cold_and_warm(cache_io, monkeypatch, enabled):
    _, send = cache_io
    settings = get_settings()
    if not enabled:
        monkeypatch.setattr(settings, "vietmap_autocomplete_cache_ttl_s", 0)
        monkeypatch.setattr(settings, "vietmap_place_cache_ttl_s", 0)
    pickup, dropoff = "Ga Hà Nội", "Hồ Gươm"
    text = f"Đón ở {pickup}, đến {dropoff}"
    places = {
        "ref-a": {"display": pickup, "city": "Hà Nội", "lat": 21.024, "lng": 105.841},
        "ref-b": {"display": dropoff, "lat": 21.028, "lng": 105.852},
    }

    def provider(_method, url, *, params):
        if "/autocomplete/" in url:
            ref = {pickup: "ref-a", dropoff: "ref-b"}[params["text"]]
            return httpx.Response(200, json=[{"ref_id": ref, "display": places[ref]["display"]}])
        return httpx.Response(200, json=places[params["refid"]])

    judge_sync = Barrier(2, timeout=2)

    def judge(_client, data):
        judge_sync.wait()
        return {
            role: {"action": "PROPOSE", "ids": [endpoint["candidates"][0]["id"]]} if endpoint["candidates"]
            else {"action": "KEEP", "ids": []}
            for role, endpoint in data["endpoints"].items()
        }

    def interpret(_text, _context):
        return {"intent": "BOOK", "action": "CONTINUE", "evidence": text, **booking_meaning(),
                "route_updates": {
                    "pickup": address_update("SET", query=pickup, evidence=f"Đón ở {pickup}"),
                    "dropoff": address_update("SET", query=dropoff, evidence=f"đến {dropoff}"),
                }}

    def lookup(transcript, role, query):
        return voice_address_judge.checked_lookup(None, transcript, role, query)

    send.side_effect = provider
    monkeypatch.setattr(voice_address_judge, "_judge", judge)
    for _ in range(2):
        backend = Replay()
        backend.voice_mode = "LIVE"
        graph = VoiceBookingGraph(interpret, backend, bind_tools=lambda _: backend.tool,
                                  address_lookup=lookup, parallel_address_lookup=lookup)
        reply = graph.run(FinalTurn(uuid4(), uuid4(), backend.epoch, uuid4(), text))
        for role, address in (("pickup", places["ref-a"]), ("dropoff", places["ref-b"])):
            assert backend.candidates[role] is not None, reply
            candidate = backend.candidates[role]["candidates"][0]["address"]
            assert candidate["display_address"] == address["display"]
            assert candidate["location"] == {"lat": address["lat"], "lng": address["lng"]}
        assert not backend.bookings
    assert send.call_count == (4 if enabled else 8)


def test_request_focus_filters_and_region_remain_part_of_key(cache_io, monkeypatch):
    _, send = cache_io
    params = {"text": "Bệnh viện đa khoa", "display_type": 5}
    for request in (
        params, {**params, "focus": "21.020000,105.840000"},
        {**params, "focus": "10.760000,106.680000"}, {**params, "display_type": 6},
        {**params, "size": 3}, {**params, "text": "Benh vien da khoa"},
    ):
        assert vietmap._get("autocomplete", request) == ROWS
    assert vietmap._get("autocomplete", dict(reversed(list(params.items())))) == ROWS
    assert send.call_count == 6
    monkeypatch.setattr(get_settings(), "gsm_service_region", "HANOI")
    assert vietmap._get("autocomplete", params) == ROWS
    assert send.call_count == 7


def test_place_identity_and_provider_key_are_isolated(cache_io, monkeypatch):
    _, send = cache_io
    assert vietmap._get("place", {"refid": "ref-a"}) == PLACE
    assert vietmap._get("place", {"refid": "ref-b"}) == PLACE
    assert vietmap._get("place", {"refid": "ref-a", "display_type": 5}) == PLACE
    monkeypatch.setattr(get_settings(), "vietmap_api_key", SecretStr("another-provider-key"))
    assert vietmap._get("place", {"refid": "ref-a"}) == PLACE
    assert send.call_count == 4


def test_redis_expiry_uses_distinct_ttls(cache_io):
    store, send = cache_io
    vietmap._get("autocomplete", PARAMS)
    vietmap._get("place", {"refid": "ref-a"})
    store.seconds = 30
    vietmap._get("autocomplete", PARAMS)
    vietmap._get("place", {"refid": "ref-a"})
    assert send.call_count == 3
    store.seconds = 60
    vietmap._get("place", {"refid": "ref-a"})
    assert send.call_count == 4


def test_unavailable_redis_falls_back_without_second_redis_operation(cache_io, monkeypatch):
    _, send = cache_io
    store = Mock()
    store.get.side_effect = RedisConnectionError("internal detail")
    monkeypatch.setattr(vietmap_cache, "_connection", lambda _: store)
    assert vietmap._get("autocomplete", PARAMS) == ROWS
    store.get.assert_called_once()
    store.set.assert_not_called()
    send.assert_called_once()


def test_redis_write_failure_returns_provider_response_once(cache_io, monkeypatch):
    _, send = cache_io
    store = Mock()
    store.get.return_value = None
    store.set.side_effect = RedisConnectionError("internal detail")
    monkeypatch.setattr(vietmap_cache, "_connection", lambda _: store)
    assert vietmap._get("place", {"refid": "ref-a"}) == PLACE
    send.assert_called_once()
    store.set.assert_called_once()


def test_redis_cache_connection_uses_small_budget_and_no_retries():
    client = vietmap_cache._connection("redis://cache/0?socket_timeout=20&socket_connect_timeout=20&retry_on_timeout=True")
    options = client.connection_pool.connection_kwargs
    assert options["socket_timeout"] == options["socket_connect_timeout"] == 0.05
    assert options["retry_on_timeout"] is False
    assert options["retry"].get_retries() == 0


def test_provider_errors_and_bad_responses_are_not_cached(cache_io):
    store, send = cache_io
    send.side_effect = [
        httpx.ReadTimeout("upstream internal detail"), httpx.Response(503),
        httpx.Response(200, json=[{"display": "bad", "ref_id": None}]),
        httpx.Response(200, json=ROWS),
    ]
    for error in ("PROVIDER_TIMEOUT", "PROVIDER_UNAVAILABLE"):
        with pytest.raises(GsmError) as exc:
            vietmap._get("autocomplete", PARAMS)
        assert exc.value.data["code"] == error
        assert not store.entries
    vietmap._get("autocomplete", PARAMS)
    assert not store.entries
    assert vietmap._get("autocomplete", PARAMS) == ROWS
    assert store.entries
    assert send.call_count == 4


def test_corrupt_entries_miss_and_place_business_validation_still_applies(cache_io):
    store, send = cache_io
    vietmap.resolve("ref-a", "Ga Hà Nội")
    key = next(iter(store.entries))
    store.entries[key] = (json.dumps({**PLACE, "lat": 120}).encode(), 60)
    assert vietmap.resolve("ref-a", "Ga Hà Nội")["location"]["lat"] == PLACE["lat"]
    assert send.call_count == 2
    with pytest.raises(GsmError) as exc:
        vietmap.resolve("ref-a", "1 Phố Huế")
    assert exc.value.data["code"] == "ADDRESS_NUMBER_UNVERIFIED"
    assert send.call_count == 2


@pytest.mark.parametrize("headers", [
    {"Cache-Control": "private"}, {"Cache-Control": "no-store"}, {"Cache-Control": "no-cache"},
    {"Vary": "*"}, {"Cache-Control": "max-age=5", "Age": "5"}, {"Cache-Control": "max-age=0, max-age=600"},
])
def test_provider_opt_out_headers_prevent_cache_writes(cache_io, headers):
    store, send = cache_io
    send.side_effect = None
    send.return_value = httpx.Response(200, json=PLACE, headers=headers)
    assert vietmap._get("place", {"refid": "ref-a"}) == PLACE
    assert not store.entries


def test_redis_ttl_does_not_exceed_provider_freshness(cache_io):
    store, send = cache_io
    send.side_effect = None
    send.return_value = httpx.Response(
        200, json=PLACE, headers={"Cache-Control": "max-age=20", "Age": "5", "Vary": "Accept-Encoding"},
    )
    assert vietmap._get("place", {"refid": "ref-a"}) == PLACE
    assert next(iter(store.entries.values()))[1] == 15


def test_cache_disabled_by_default_and_other_endpoints_bypass_it(cache_io, monkeypatch):
    _, send = cache_io
    from src.config import Settings

    defaults = Settings(_env_file=None)
    assert not defaults.vietmap_autocomplete_cache_ttl_s and not defaults.vietmap_place_cache_ttl_s
    monkeypatch.setattr(get_settings(), "vietmap_place_cache_ttl_s", defaults.vietmap_place_cache_ttl_s)
    connect = Mock(side_effect=AssertionError("disabled cache used Redis"))
    monkeypatch.setattr(vietmap_cache, "_connection", connect)
    for endpoint in ("place", "reverse", "route"):
        vietmap._get(endpoint, {})
    assert send.call_count == 3
    connect.assert_not_called()
