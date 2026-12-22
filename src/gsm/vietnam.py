"""Land boundary used by map lookups, device pins and route endpoints.

vietnam_boundary.json is the simplified GSO / OCHA COD-AB national boundary
(September 2025). See docs/project/vietmap/RUNBOOK.md for source and license.
"""

import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _polygons():
    geometry = json.loads(Path(__file__).with_name("vietnam_boundary.json").read_text(encoding="utf-8"))
    polygons = []
    for rings in geometry["coordinates"]:
        x, y = zip(*rings[0], strict=True)
        polygons.append(((min(x), min(y), max(x), max(y)), rings))
    return polygons


def _inside_ring(x, y, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def contains_point(lng: float, lat: float) -> bool:
    """Check outer rings and holes, including detached island polygons."""
    for (west, south, east, north), rings in _polygons():
        if west <= lng <= east and south <= lat <= north:
            if _inside_ring(lng, lat, rings[0]) and not any(_inside_ring(lng, lat, hole) for hole in rings[1:]):
                return True
    return False
