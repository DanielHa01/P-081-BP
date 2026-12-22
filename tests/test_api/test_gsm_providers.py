import httpx
import pytest

from src.config import get_settings
from src.gsm import providers
from src.gsm.auth import GsmError


@pytest.fixture(autouse=True)
def legacy_provider(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_map_provider", "NOMINATIM_OSRM")


@pytest.mark.parametrize("failure", ["timeout", "upstream"])
def test_provider_failure_uses_no_live_fixture(monkeypatch, failure):
    monkeypatch.setattr(get_settings(), "gsm_geocoder_url", "https://fixture.invalid")

    def fetch(url, **_options):
        request = httpx.Request("GET", url)
        if failure == "timeout":
            raise httpx.ReadTimeout("private address", request=request)
        return httpx.Response(503, json={"error": "private address"}, request=request)

    monkeypatch.setattr(httpx, "get", fetch)
    with pytest.raises(GsmError) as error:
        providers.geocode("ho guom", "LIVE")
    assert error.value.status == 503
    assert error.value.data["retryable"]
    assert "private address" not in str(error.value)


def test_osrm_http_400_no_segment_maps_to_invalid_route(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_router_url", "https://fixture.invalid")
    monkeypatch.setattr(
        httpx,
        "get",
        lambda url, **_options: httpx.Response(400, json={"code": "NoSegment"}, request=httpx.Request("GET", url)),
    )
    pickup = {"location": {"lat": 21.01, "lng": 105.8}}
    dropoff = {"location": {"lat": 21.02, "lng": 105.83}}
    with pytest.raises(GsmError) as error:
        providers.route(pickup, dropoff, "LIVE")
    assert error.value.status == 422
    assert error.value.data["code"] == "NO_ROUTE"

def test_geocoder_returns_distinct_candidates_for_customer_selection(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_service_region", "HANOI")
    monkeypatch.setattr(get_settings(), "gsm_geocoder_url", "https://fixture.invalid")

    def fetch(url, *, params, **_options):
        assert params["bounded"] == 1
        return httpx.Response(
            200,
            json=[
                {"display_name": "Synthetic option 1", "place_id": 1, "lat": "21.01", "lon": "105.8"},
                {"display_name": "Synthetic option 2", "place_id": 2, "lat": "21.02", "lon": "105.81"},
            ],
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", fetch)
    assert [item["place_ref"] for item in providers.geocode("ambiguous synthetic address", "LIVE")] == ["1", "2"]
