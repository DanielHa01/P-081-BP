"""Geocoding and routing through VietMap or legacy Nominatim/OSRM."""

import math
import unicodedata
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config import get_settings
from src.gsm.auth import GsmError, unavailable
from src.gsm.coverage import NATIONAL_REGION, classify_vietnam, inside_box
from src.gsm.routing import RouteMetrics, RouteResult


def _request(url, params=None, *, token=""):
    if not url:
        raise unavailable()
    try:
        headers = {"User-Agent": "GSM08-project/1.1"}
        if token:
            headers["Authorization"] = "Bearer " + token
        response = httpx.get(url, params=params, timeout=get_settings().gsm_provider_timeout_s, headers=headers)
        data = response.json()
        if response.status_code == 400 and params == {"overview": "false"} and isinstance(data, dict):
            if data.get("code") in ("NoRoute", "NoSegment"):
                return data
        response.raise_for_status()
        return data
    except httpx.TimeoutException:
        raise GsmError(503, "TOOL_UNAVAILABLE", "Provider timed out.", "RETRY_SAME_REQUEST", True) from None
    except (httpx.HTTPError, ValueError):
        raise unavailable() from None


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lng: float = Field(ge=-180, le=180, allow_inf_nan=False)


class Address(BaseModel):
    display_address: str = Field(min_length=1, max_length=500)
    provider: str = Field(min_length=1, max_length=60)
    place_ref: str = Field(min_length=1, max_length=250)
    location: Location
    source: Literal["TEXT_SEARCH", "DEVICE_LOCATION", "REBOOK"] = "TEXT_SEARCH"


class FareRules(BaseModel):
    """Versioned CONFIG values are validated before calculating integer VND."""

    model_config = ConfigDict(strict=True, extra="forbid")
    base_vnd: int = Field(ge=0, le=1_000_000)
    per_km_vnd: int | None = Field(default=None, ge=0, le=1_000_000)
    included_distance_m: int = Field(default=0, ge=0)
    bands: list["FareBand"] = Field(default_factory=list)
    rounding_vnd: int = Field(default=1, ge=1, le=10000)
    minimum_vnd: int = Field(default=0, ge=0)

    def fare(self, distance_m: int) -> int:
        if distance_m < 0:
            raise ValueError("Distance must be nonnegative")
        # Numerator in VND * metres/km: round only once, at final fare.
        total = self.base_vnd * 1000
        start = self.included_distance_m
        if self.bands:
            if self.per_km_vnd is not None or self.bands[-1].up_to_m is not None:
                raise ValueError("Tier rules need an unbounded final band and no flat rate")
            for band in self.bands:
                end = band.up_to_m
                if end is not None and end <= start:
                    raise ValueError("Band boundaries must increase after included distance")
                total += max(0, min(distance_m, end if end is not None else distance_m) - start) * band.per_km_vnd
                start = end if end is not None else distance_m
        elif self.per_km_vnd is not None:
            total += max(0, distance_m - start) * self.per_km_vnd
        else:
            raise ValueError("Fare requires bands or flat rate")
        unit = self.rounding_vnd * 1000
        return max(self.minimum_vnd, ((total + unit - 1) // unit) * self.rounding_vnd)


class FareBand(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    up_to_m: int | None = Field(ge=1)
    per_km_vnd: int = Field(ge=0, le=1_000_000)


def location_coverage(location):
    cfg = get_settings()
    if cfg.gsm_service_region == NATIONAL_REGION:
        return classify_vietnam(location)
    return "inside" if inside_box(location, cfg.gsm_service_bounds) else "outside"


def in_bounds(location):
    return location_coverage(location) == "inside"


def _coverage_error(result):
    if result == "outside":
        return GsmError(422, "OUTSIDE_VIETNAM", "The point is outside Vietnam.", "CLARIFY")
    return GsmError(422, "LOCATION_UNVERIFIED", "The point could not be verified in Vietnam.", "CLARIFY")


def require_service_location(location):
    if not isinstance(location, dict) or "lat" not in location or "lng" not in location:
        raise _coverage_error("unknown")
    result = location_coverage(location)
    if result == "inside":
        return
    if get_settings().gsm_service_region == NATIONAL_REGION:
        raise _coverage_error(result)
    raise GsmError(422, "OUTSIDE_SERVICE_AREA", "The point is outside the service area.", "CLARIFY")


def require_verified_search_match(coverage):
    if get_settings().gsm_service_region == NATIONAL_REGION and coverage and "inside" not in coverage:
        raise _coverage_error("outside" if coverage == {"outside"} else "unknown")


_VOICE_ALIASES = {
    "ho guom": "Hồ Hoàn Kiếm",
    "vinuni": "VinUniversity",
    "dai hoc vinuni": "VinUniversity",
}


def geocode(query, mode, *, require_relevance=False, focus=None, trusted_voice=False):
    """Resolve candidate addresses with a configured server-side geocoder."""
    if mode == "MOCK":
        samples = {
            "ho guom": ("Ho Guom, Ha Noi", 21.028, 105.852),
            "ga ha noi": ("Ga Ha Noi, Ha Noi", 21.025, 105.841),
        }
        normalized = unicodedata.normalize("NFKD", query.casefold().strip())
        lookup = "".join(char for char in normalized if not unicodedata.combining(char))
        value = samples.get(lookup)
        if not value:
            return []
        name, lat, lng = value
        return [
            {
                "display_address": name,
                "location": {"lat": lat, "lng": lng},
                "place_ref": lookup,
                "provider": "GSM08_MOCK",
            }
        ]
    cfg = get_settings()
    if cfg.gsm_map_provider == "VIETMAP":
        from src.gsm.address_labels import normalized_label
        from src.gsm.vietmap import search

        addresses = search(query, require_relevance=require_relevance, focus=focus)
        if not addresses and trusted_voice and cfg.gsm_service_region in {"HANOI", "VIETNAM"}:
            name = normalized_label(query)
            alternate = _VOICE_ALIASES.get(name)
            if cfg.gsm_service_region == "HANOI" and name == "nha hat lon":
                alternate = "Nhà Hát Lớn Hà Nội"
            if alternate:
                return search(alternate, require_relevance=True, focus=focus)
        return addresses
    west, south, east, north = cfg.gsm_service_bounds
    base = cfg.gsm_geocoder_url.rstrip("/")
    params = {"q": query, "format": "jsonv2", "limit": 5, "countrycodes": cfg.gsm_geocoder_country_codes}
    if cfg.gsm_service_region != NATIONAL_REGION:
        params.update(viewbox=",".join(map(str, (west, north, east, south))), bounded=1)
    results = _request(
        f"{base}/search" if base else "", params,
        token=cfg.gsm_geocoder_token.get_secret_value(),
    )
    if not isinstance(results, list):
        raise unavailable()
    try:
        addresses = [
            Address(
                display_address=item["display_name"],
                provider="NOMINATIM",
                place_ref=str(item["place_id"]),
                location=Location(lat=item["lat"], lng=item["lon"]),
            ).model_dump()
            for item in results[:5]
        ]
        classified = [(location_coverage(address["location"]), address) for address in addresses]
        require_verified_search_match({status for status, _ in classified})
        return [address for status, address in classified if status == "inside"]
    except (KeyError, ValidationError, TypeError):
        raise unavailable() from None


def reverse(location):
    """Address labels for a device GPS point with the configured provider (no OSRM/Nominatim reverse)."""
    require_service_location(location)
    provider = get_settings().gsm_map_provider
    if provider == "VIETMAP":
        from src.gsm.vietmap import reverse as vietmap_reverse

        return vietmap_reverse(location)
    from src.gsm.provider_http import provider_error

    raise provider_error("PROVIDER_NOT_CONFIGURED", retryable=False)


def route(pickup, dropoff, mode, travel_mode="DRIVE"):
    """Return road distance and travel time, in metres and seconds."""
    points = [p["location"] for p in (pickup, dropoff)]
    cfg = get_settings()
    for point in points:
        require_service_location(point)
    if mode == "MOCK":
        return RouteResult(
            metrics=RouteMetrics(
                provider="GSM08_MOCK",
                travel_mode=travel_mode,
                distance_m=3100 if travel_mode == "DRIVE" else 2700,
                duration_s=780 if travel_mode == "DRIVE" else 600,
            )
        )
    if cfg.gsm_map_provider == "VIETMAP":
        from src.gsm.vietmap import route as vietmap_route

        return vietmap_route(pickup, dropoff, travel_mode)
    if travel_mode != "DRIVE":
        raise GsmError(503, "PROVIDER_NOT_CONFIGURED", "Two-wheeler routing is not configured.", "CONTACT_SUPPORT")
    base = cfg.gsm_router_url.rstrip("/")
    coords = ";".join(f"{p['lng']},{p['lat']}" for p in points)
    data = _request(
        f"{base}/route/v1/driving/{coords}" if base else "",
        {"overview": "false"},
        token=cfg.gsm_router_token.get_secret_value(),
    )
    if isinstance(data, dict) and data.get("code") in ("NoRoute", "NoSegment"):
        raise GsmError(422, "NO_ROUTE", "A drivable route could not be found.", "CLARIFY")
    try:
        result = data["routes"][0]
        distance, duration = math.ceil(result["distance"]), math.ceil(result["duration"])
        if distance < 0 or duration < 0:
            raise ValueError
        return RouteResult(
            metrics=RouteMetrics(
                provider="NOMINATIM_OSRM", travel_mode=travel_mode, distance_m=distance, duration_s=duration
            )
        )
    except (KeyError, IndexError, ValueError, TypeError, OverflowError):
        raise unavailable() from None


FLEET_INPUTS = {
    "CAR": {"approach_m": 1800, "remaining_range_m": 44000, "reserve_m": 10000, "eta_s": 420},
    "MOTORBIKE": {"approach_m": 900, "remaining_range_m": 28000, "reserve_m": 5000, "eta_s": 240},
}


def fleet(distance_m, category="CAR"):
    """Deterministic feasibility on declared synthetic category inputs, not telemetry."""
    inputs = FLEET_INPUTS[category]
    return {
        "vehicle_ready": inputs["approach_m"] + distance_m + inputs["reserve_m"] <= inputs["remaining_range_m"],
        "eta_s": inputs["eta_s"],
    }
