"""Provider timing and routing evidence bounded to server-defined values."""
from contextlib import contextmanager
from types import SimpleNamespace

import httpx
import pytest

from src.agents import voice_booking_graph as booking_graph
from src.config import Settings
from src.gsm import vietmap
from src.gsm.auth import GsmError
from src.observability import outcomes, runtime


@pytest.mark.parametrize(("intent", "unresolved", "offer", "edge", "reason"), [
    ("HANDOFF", True, True, "handoff", "explicit_handoff"),
    ("LOOKUP", True, True, "booking", "unresolved_booking"),
    ("LOOKUP", False, True, "booking", "booking_offer"),
    ("LOOKUP", False, False, "history", "history_intent"),
    ("REBOOK", False, False, "history", "history_intent"),
    ("BOOK", False, False, "booking", "default_booking"),
])
def test_routing_reason_matches_existing_precedence(monkeypatch, intent, unresolved, offer, edge, reason):
    observed = []
    monkeypatch.setattr(booking_graph, "_addresses_booking_offer", lambda *_: offer)
    monkeypatch.setattr(booking_graph, "graph_decision", lambda *args, **kw: observed.append((args, kw)))
    engine = booking_graph.VoiceBookingGraph.__new__(booking_graph.VoiceBookingGraph)
    state = {"decision": {"intent": intent, "action": "CONTINUE"},
             "call": SimpleNamespace(unresolved_booking_key=unresolved), "offer": None, "meaning": None}

    assert engine._observed_next(state) == edge
    assert observed == [((edge, intent, "CONTINUE"), {"reason": reason})]


@pytest.mark.parametrize(("endpoint", "timeout"), [("autocomplete", False), ("place", True), ("route", False)])
def test_vietmap_telemetry_omits_request_content(monkeypatch, endpoint, timeout):
    observed = []

    @contextmanager
    def span(name):
        observed.append(("span", name))
        yield

    def request(*args, **kwargs):
        if timeout:
            raise httpx.ReadTimeout("provider error with potentially sensitive input")
        return httpx.Response(200, json={"query": "synthetic-private-address"})

    settings = Settings(_env_file=None, vietmap_api_key="synthetic-secret")
    monkeypatch.setattr(vietmap, "get_settings", lambda: settings)
    monkeypatch.setattr(vietmap, "private_request", request)
    monkeypatch.setattr(vietmap, "span", span)
    monkeypatch.setattr(vietmap, "instant", lambda kind, **fields: observed.append((kind, fields)))

    if timeout:
        with pytest.raises(GsmError) as error:
            vietmap._get(endpoint, {"text": "synthetic-private-address"})
        assert error.value.data["code"] == "PROVIDER_TIMEOUT"
        action = ("vietmap.timeout", {})
    else:
        assert vietmap._get(endpoint, {"text": "synthetic-private-address"})["query"] == "synthetic-private-address"
        action = ("vietmap.http_status", {"status_code": 200})
    assert observed == [("span", f"vietmap.{endpoint}"), action]


def test_vietmap_cache_operational_event_uses_only_safe_fields(monkeypatch):
    observed = []
    monkeypatch.setattr(runtime, "_runtime", object())
    monkeypatch.setattr(runtime, "_emit", lambda kind, fields: observed.append((kind, fields)))
    outcomes.timing_event(
        "vietmap.autocomplete.cache.hit", lookup_ms=0.4, text="synthetic-private-address",
        key="synthetic-private-key", api_calls_avoided=99,
    )
    outcomes.timing_event("vietmap.place.cache.read_error", lookup_ms=12, fallback=True)
    assert observed == [
        ("provider.outcome", {"stage": "vietmap.autocomplete.cache.hit", "lookup_ms": 0.4, "api_calls_avoided": 1}),
        ("provider.outcome", {"stage": "vietmap.place.cache.read_error", "lookup_ms": 12, "fallback": True}),
    ]
