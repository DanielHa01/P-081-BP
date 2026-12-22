"""Road-service coverage, independent of geocoder labels and fleet availability."""

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Literal

from src.gsm.vietnam import contains_point

NATIONAL_REGION = "VIETNAM"
BoundaryResult = Literal["inside", "outside", "unknown"]
_DATA = Path(__file__).with_name("seed_data") / "coverage" / "vietnam.json"
_EDGE_KM = 1.0


def _bounds(ring):
    xs, ys = zip(*ring)
    return min(xs), min(ys), max(xs), max(ys)


def inside_box(location, bounds):
    west, south, east, north = bounds
    return west <= location["lng"] <= east and south <= location["lat"] <= north


@lru_cache(maxsize=1)
def _boundary():
    data = json.loads(_DATA.read_text(encoding="utf-8"))
    return {
        layer: [(_bounds(polygon[0]), polygon) for polygon in data[layer]]
        for layer in ("domestic", "neighbors")
    }


def _inside_ring(x, y, ring):
    inside = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
            inside = not inside
    return inside


def _inside_polygon(location, rings):
    x, y = location["lng"], location["lat"]
    return _inside_ring(x, y, rings[0]) and not any(_inside_ring(x, y, ring) for ring in rings[1:])


def _near_domestic_edge(location, domestic):
    x, y = location["lng"], location["lat"]
    scale_x = 111.32 * math.cos(math.radians(y))
    scale_y = 110.57
    dx, dy = _EDGE_KM / scale_x, _EDGE_KM / scale_y
    for (west, south, east, north), polygon in domestic:
        if not west - dx <= x <= east + dx or not south - dy <= y <= north + dy:
            continue
        for ring in polygon:
            for (ax, ay), (bx, by) in zip(ring, ring[1:]):
                if not min(ax, bx) - dx <= x <= max(ax, bx) + dx or not min(ay, by) - dy <= y <= max(ay, by) + dy:
                    continue
                ux, uy = (x - ax) * scale_x, (y - ay) * scale_y
                vx, vy = (bx - ax) * scale_x, (by - ay) * scale_y
                norm = vx * vx + vy * vy
                t = max(0.0, min(1.0, (ux * vx + uy * vy) / norm)) if norm else 0.0
                if math.hypot(ux - t * vx, uy - t * vy) <= _EDGE_KM:
                    return True
    return False


def classify_vietnam(location: dict) -> BoundaryResult:
    """Return a positive land match, a verified foreign match, or an uncertain pin."""
    if contains_point(location["lng"], location["lat"]):
        return "inside"
    data = _boundary()
    # This envelope only rejects remote points quickly. It never admits a point.
    if not inside_box(location, (101.5, 6.5, 118.0, 24.5)):
        return "outside"
    if any(inside_box(location, bounds) and _inside_polygon(location, polygon)
           for bounds, polygon in data["neighbors"]) and not _near_domestic_edge(location, data["domestic"]):
        return "outside"
    return "unknown"
