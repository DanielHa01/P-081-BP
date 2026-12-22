"""Provider-neutral route results shared by every routing engine."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TravelMode = Literal["DRIVE", "TWO_WHEELER"]


class RouteMetrics(BaseModel):
    """Business route snapshot, independent of optional map geometry (durable in quote_options)."""

    model_config = ConfigDict(extra="forbid", strict=True)
    # Older route provenance stays readable in booking history.
    provider: Literal["GOOGLE", "MAPBOX", "VIETMAP", "VALHALLA", "NOMINATIM_OSRM", "GSM08_MOCK", "LEGACY_UNKNOWN"]
    travel_mode: TravelMode
    distance_m: int = Field(gt=0)
    duration_s: int = Field(gt=0)


class RouteResult(BaseModel):
    """Transient provider output; geometry is never written to durable receipts."""

    metrics: RouteMetrics
    # Engine profile that produced the metrics, e.g. "vietmap/car" or "vietmap/motorcycle".
    profile: str | None = None
    # GeoJSON LineString, coordinates in [lng, lat] order.
    geometry: dict | None = None
    warnings: list[str] = Field(default_factory=list)


def line_string(coordinates: list[list[float]]) -> dict:
    """Validate a [lng, lat] coordinate list into a GeoJSON LineString with at least two points."""
    points = []
    for item in coordinates:
        lng, lat = float(item[0]), float(item[1])
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise ValueError("coordinate out of range")
        points.append([lng, lat])
    if len(points) < 2:
        raise ValueError("geometry needs two points")
    return {"type": "LineString", "coordinates": points}


def decode_polyline(encoded: str, precision: int = 6) -> list[list[float]]:
    """Decode an encoded polyline into [lng, lat] pairs at the provider's precision."""
    factor = 10**precision
    index = lat = lng = 0
    points = []
    while index < len(encoded):
        values = []
        for _ in range(2):
            shift = result = 0
            while True:
                if index >= len(encoded):
                    raise ValueError("truncated polyline")
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            values.append(~(result >> 1) if result & 1 else result >> 1)
        lat += values[0]
        lng += values[1]
        points.append([lng / factor, lat / factor])
    return points
