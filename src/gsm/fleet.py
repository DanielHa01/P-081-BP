"""Fleet selection for quote feasibility and atomic booking allocation."""

import csv
import json
from datetime import datetime, timedelta
from functools import lru_cache

from psycopg import Connection

from src.config import get_settings
from src.gsm.coverage import NATIONAL_REGION, inside_box
from src.gsm.db import FLEET_DATASET

# Same assumptions as src/gsm/seed_data/fleet/build_fleet.py.
DETOUR_FACTOR = 1.35  # road distance / great-circle distance in the city
CITY_SPEED_MPS = {"CAR": 22 / 3.6, "MOTORBIKE": 20 / 3.6}
DISPATCH_OVERHEAD_S = 60
MEASUREMENT_MAX_AGE = timedelta(minutes=15)
MEASUREMENT_IMPORT_LOCK = 810086
MAX_APPROACH_M = {"CAR": 15_000, "MOTORBIKE": 10_000}

# Approach to this call's pickup when both points are known, else the static seeded value.
_APPROACH = """CASE WHEN %(lat)s::float8 IS NULL OR lat IS NULL THEN approach_m::bigint
    ELSE round(%(detour)s * 12742000 * asin(least(1, sqrt(
        power(sin(radians(lat - %(lat)s::float8) / 2), 2)
        + cos(radians(%(lat)s::float8)) * cos(radians(lat)) * power(sin(radians(lng - %(lng)s::float8) / 2), 2)
    ))))::bigint END"""


def _pickup(pickup: dict | None) -> tuple[float | None, float | None]:
    location = (pickup or {}).get("location") or {}
    lat, lng = location.get("lat"), location.get("lng")
    return (float(lat), float(lng)) if lat is not None and lng is not None else (None, None)


def _dispatch_region(db: Connection, pickup: dict | None) -> str:
    settings = get_settings()
    region = settings.gsm_service_region
    if region != NATIONAL_REGION or not pickup:
        return region
    location = pickup.get("location")
    if location and inside_box(location, settings.gsm_service_bounds):
        # Preserve the existing Hanoi feed after expanding coverage. A national feed takes precedence.
        active = db.execute(
            "SELECT region_code FROM fleet_measurement_feeds WHERE active AND region_code IN (%s, 'HANOI')",
            (NATIONAL_REGION,),
        ).fetchall()
        regions = {row["region_code"] for row in active}
        if "HANOI" in regions and NATIONAL_REGION not in regions:
            return "HANOI"
    return region


def candidate(
    db: Connection, distance_m: int, service_code: str, pickup: dict | None = None, *, lock: bool = False
) -> dict | None:
    """Nearest vehicle of this service that can reach the pickup, finish the trip and keep its reserve."""
    lat, lng = _pickup(pickup)
    region = _dispatch_region(db, pickup)
    query = f"""
        SELECT vehicle_ref, vehicle_category, vehicle_label, model_code, plate_display, driver_display_name, lat, lng,
               observed_at IS NOT NULL AS measured, {_APPROACH} AS approach_m,
               CASE WHEN %(lat)s::float8 IS NULL OR lat IS NULL THEN eta_s
                    ELSE floor(({_APPROACH}) / CASE vehicle_category WHEN 'CAR' THEN %(car_mps)s::float8
                                                     ELSE %(bike_mps)s::float8 END)::int + %(overhead)s
               END AS eta_s
        FROM fleet_vehicles
        WHERE region_code=%(region)s AND service_code=%(service)s AND available AND allocated_at IS NULL
          AND vehicle_ref NOT LIKE 'SIM-FLEET-%%'
          AND EXISTS (SELECT 1 FROM service_types s WHERE s.code=fleet_vehicles.service_code
                      AND s.vehicle_category=fleet_vehicles.vehicle_category AND s.enabled)
          AND (observed_at IS NOT NULL) = EXISTS (
              SELECT 1 FROM fleet_measurement_feeds WHERE region_code=%(region)s AND active
          )
          AND (observed_at IS NULL OR (
              %(lat)s::float8 IS NOT NULL
              AND observed_at > statement_timestamp() - %(max_age)s
          ))
          AND remaining_range_m::bigint >= {_APPROACH} + %(distance)s + reserve_m
          AND (NOT %(limit_approach)s OR (
              %(lat)s::float8 IS NOT NULL AND lat IS NOT NULL AND lng IS NOT NULL
              AND {_APPROACH} <= CASE vehicle_category WHEN 'CAR' THEN %(car_limit)s ELSE %(bike_limit)s END
          ))
        ORDER BY {_APPROACH}, vehicle_ref LIMIT 1
    """
    if lock:
        query += " FOR UPDATE"
    return db.execute(query, {
        "lat": lat, "lng": lng, "detour": DETOUR_FACTOR, "car_mps": CITY_SPEED_MPS["CAR"],
        "bike_mps": CITY_SPEED_MPS["MOTORBIKE"], "overhead": DISPATCH_OVERHEAD_S,
        "max_age": MEASUREMENT_MAX_AGE,
        "region": region, "service": service_code, "distance": distance_m,
        "limit_approach": get_settings().gsm_service_region == NATIONAL_REGION and pickup is not None,
        "car_limit": MAX_APPROACH_M["CAR"], "bike_limit": MAX_APPROACH_M["MOTORBIKE"],
    }).fetchone()


def allocate(db: Connection, distance_m: int, service_code: str, pickup: dict | None = None) -> dict | None:
    """Allocate within the caller's transaction. Wait for competing writes or rollback."""
    db.execute("SELECT pg_advisory_xact_lock_shared(%s)", (MEASUREMENT_IMPORT_LOCK,))
    vehicle = candidate(db, distance_m, service_code, pickup, lock=True)
    if vehicle is not None:
        db.execute(
            "UPDATE fleet_vehicles SET available=false,allocated_at=statement_timestamp() WHERE vehicle_ref=%s",
            (vehicle["vehicle_ref"],),
        )
    return vehicle


@lru_cache(maxsize=1)
def _model_names() -> dict[str, str]:
    catalog = json.loads((FLEET_DATASET / "vehicle_models.json").read_text(encoding="utf-8"))
    return {model["model_code"]: model["display_name"] for model in catalog["models"]}


@lru_cache(maxsize=1)
def _catalog_points() -> dict[str, tuple[float, float]]:
    points = {}
    for file in ("fleet_vehicles.csv", "fleet_vietnam.csv"):
        with (FLEET_DATASET / file).open(encoding="utf-8", newline="") as stream:
            for vehicle in csv.DictReader(stream):
                points[vehicle["vehicle_ref"]] = (float(vehicle["lat"]), float(vehicle["lng"]))
    return points


def catalog_location(vehicle: dict) -> dict | None:
    """Permit only the static location of this exact catalog vehicle, never a live observation."""
    if vehicle.get("measured") is not False:
        return None
    point = _catalog_points().get(vehicle.get("vehicle_ref"))
    if point is None or (vehicle.get("lat"), vehicle.get("lng")) != point:
        return None
    return {"lat": point[0], "lng": point[1]}


def public_vehicle_details(vehicle: dict) -> dict:
    """Project only the display fields supplied by the catalog or the vetted model mapping."""
    model_code = vehicle["model_code"]
    model_name = _model_names().get(model_code)
    measured = vehicle["measured"]
    category_label = "Xe máy" if vehicle["vehicle_category"] == "MOTORBIKE" else "Ô tô"
    return {
        "vehicle_label": (None if measured else vehicle["vehicle_label"]) or model_name or category_label,
        "model_code": model_code,
        "model_name": model_name,
        "catalog_vehicle_code": None if measured else vehicle["plate_display"] or None,
        "plate_display": None,
        "driver_display_name": None if measured else vehicle["driver_display_name"] or None,
        "vehicle_source": "MEASURED_FLEET" if measured else "SIMULATED_CATALOG",
    }


def dispatch_snapshot(vehicle: dict, accepted_at: datetime) -> dict:
    """Freeze public facts from the allocated vehicle without exposing observations or private identifiers."""
    return {
        "accepted_at": accepted_at.isoformat(),
        "vehicle_ref": vehicle["vehicle_ref"],
        "eta_s": vehicle["eta_s"],
        "provider": "SIMULATOR",
        **public_vehicle_details(vehicle),
    }


def release_simulated(db: Connection, vehicle_ref: str) -> None:
    """Release the reservation without changing availability reported by a measurement feed."""
    db.execute("SELECT pg_advisory_xact_lock_shared(%s)", (MEASUREMENT_IMPORT_LOCK,))
    db.execute(
        """UPDATE fleet_vehicles SET allocated_at=NULL,
           available=CASE WHEN observed_at IS NULL THEN vehicle_ref NOT LIKE 'SIM-FLEET-%%' ELSE available END
           WHERE vehicle_ref=%s""",
        (vehicle_ref,),
    )
