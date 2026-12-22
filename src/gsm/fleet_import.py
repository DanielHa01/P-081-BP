"""Validate and import an authorized fleet observation snapshot into simulated dispatch."""

import argparse
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from psycopg import Connection, Error
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from src.config import get_settings
from src.gsm.coverage import NATIONAL_REGION, classify_vietnam
from src.gsm.db import FLEET_DATASET, connect
from src.gsm.fleet import MEASUREMENT_IMPORT_LOCK, MEASUREMENT_MAX_AGE

MAX_FILE_BYTES = 10 * 1024 * 1024
Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")]
Meters = Annotated[int, Field(ge=0, le=2_147_483_647)]


class Observation(BaseModel):
    """One pseudonymous vehicle with a measured position, battery and operating status."""

    model_config = ConfigDict(extra="forbid", strict=True)

    vehicle_id: Identifier
    service_code: Literal["ECO", "CAR5", "CAR7", "BIKE"]
    model_code: Identifier
    observed_at: AwareDatetime
    status: Literal["AVAILABLE", "BUSY", "CHARGING", "OFFLINE"]
    battery_pct: Annotated[int, Field(ge=0, le=100)]
    remaining_range_m: Meters
    reserve_m: Meters
    lat: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    lng: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class Snapshot(BaseModel):
    """A complete region snapshot from one approved source, with metric units."""

    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]
    source_id: Identifier
    region_code: Identifier
    captured_at: AwareDatetime
    range_basis: Literal["SOURCE_ESTIMATE"]
    price_basis: Literal["PROJECT_DEMO"]
    vehicles: Annotated[list[Observation], Field(max_length=50_000)]


def load_snapshot(content: bytes) -> Snapshot:
    """Parse the import format without exposing identifiers or input values in errors."""
    try:
        snapshot = Snapshot.model_validate_json(content)
    except ValidationError as error:
        first = error.errors(include_input=False, include_context=False, include_url=False)[0]
        if first["loc"][:1] == ("vehicles",) and len(first["loc"]) > 1 and isinstance(first["loc"][1], int):
            raise ValueError(f"Invalid vehicle at index {first['loc'][1]} ({first['type']})") from None
        raise ValueError(f"Invalid fleet snapshot ({first['type']})") from None

    seen = set()
    for row in snapshot.vehicles:
        if row.vehicle_id in seen:
            raise ValueError("Duplicate vehicle identifier in snapshot")
        seen.add(row.vehicle_id)
    return snapshot


def import_snapshot(
    db: Connection, content: bytes, *, activate: bool = False, validate_only: bool = False
) -> str:
    """Validate and stage or activate an observation snapshot atomically."""
    snapshot = load_snapshot(content)
    region = get_settings().gsm_service_region
    if snapshot.region_code != region and not (region == NATIONAL_REGION and snapshot.region_code == "HANOI"):
        raise ValueError("Snapshot region does not match GSM_SERVICE_REGION")
    if region == NATIONAL_REGION:
        for vehicle in snapshot.vehicles:
            if classify_vietnam({"lat": vehicle.lat, "lng": vehicle.lng}) != "inside":
                raise ValueError("Snapshot contains an unverified vehicle position")
    fingerprint = hashlib.sha256(content).hexdigest()
    with db.transaction(force_rollback=validate_only):
        outcome = _import_snapshot(db, snapshot, fingerprint, activate=activate)
    return "validated" if validate_only else outcome


def _import_snapshot(db: Connection, snapshot: Snapshot, fingerprint: str, *, activate: bool) -> str:
    db.execute("SELECT pg_advisory_xact_lock(%s)", (MEASUREMENT_IMPORT_LOCK,))

    now = db.execute("SELECT clock_timestamp() AS current_time").fetchone()["current_time"]
    if not now - MEASUREMENT_MAX_AGE < snapshot.captured_at <= now:
        raise ValueError("Snapshot capture time is stale or in the future")
    catalog = json.loads((FLEET_DATASET / "service_types.json").read_text(encoding="utf-8"))
    models = {item["code"]: item["model_codes"] for item in catalog["service_types"]}
    services = {
        item["code"]: item["vehicle_category"]
        for item in db.execute("SELECT code,vehicle_category FROM service_types WHERE enabled")
    }
    for index, row in enumerate(snapshot.vehicles):
        if not now - MEASUREMENT_MAX_AGE < row.observed_at <= snapshot.captured_at:
            raise ValueError(f"Vehicle at index {index} has a stale or future observation")
        if row.battery_pct == 0 and row.remaining_range_m > 0:
            raise ValueError(f"Vehicle at index {index} has positive range at zero battery")
        if row.service_code not in services or row.model_code not in models[row.service_code]:
            raise ValueError(f"Vehicle at index {index} has an invalid service/model mapping")
        expected_category = "MOTORBIKE" if row.service_code == "BIKE" else "CAR"
        if services[row.service_code] != expected_category:
            raise ValueError(f"Vehicle at index {index} has a mismatched service category")

    previous = db.execute(
        """SELECT source_id,captured_at,content_sha256,active
           FROM fleet_measurement_feeds WHERE region_code=%s""",
        (snapshot.region_code,),
    ).fetchone()
    if previous:
        if previous["source_id"] != snapshot.source_id:
            raise ValueError("Region already has a different fleet source")
        if snapshot.captured_at < previous["captured_at"]:
            raise ValueError("Snapshot predates the current fleet snapshot")
        if snapshot.captured_at == previous["captured_at"] and fingerprint != previous["content_sha256"]:
            raise ValueError("Fleet source reused a snapshot timestamp with different content")

    active = activate or bool(previous and previous["active"])
    if previous and fingerprint == previous["content_sha256"]:
        if active and not previous["active"]:
            db.execute("UPDATE fleet_measurement_feeds SET active=true WHERE region_code=%s", (snapshot.region_code,))
            return "activated"
        return "unchanged"

    incoming = []
    with db.cursor() as cursor:
        for index, row in enumerate(snapshot.vehicles):
            key = f"{snapshot.region_code}/{snapshot.source_id}/{row.vehicle_id}"
            vehicle_ref = "OBS-" + hashlib.sha256(key.encode()).hexdigest()
            incoming.append(vehicle_ref)
            updated = cursor.execute(
                """INSERT INTO fleet_vehicles
                   (vehicle_ref,vehicle_category,region_code,approach_m,remaining_range_m,reserve_m,eta_s,
                    available,service_code,model_code,battery_pct,lat,lng,observed_at,observed_status)
                   VALUES (%s,%s,%s,0,%s,%s,0,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (vehicle_ref) DO UPDATE
                   SET vehicle_category=EXCLUDED.vehicle_category, service_code=EXCLUDED.service_code,
                       model_code=EXCLUDED.model_code, remaining_range_m=EXCLUDED.remaining_range_m,
                       reserve_m=EXCLUDED.reserve_m, battery_pct=EXCLUDED.battery_pct,
                       lat=EXCLUDED.lat, lng=EXCLUDED.lng, observed_at=EXCLUDED.observed_at,
                       observed_status=EXCLUDED.observed_status,
                       available=CASE WHEN fleet_vehicles.observed_at = EXCLUDED.observed_at
                                      THEN fleet_vehicles.available
                                      ELSE EXCLUDED.available AND fleet_vehicles.allocated_at IS NULL END
                   WHERE fleet_vehicles.observed_at < EXCLUDED.observed_at
                      OR (fleet_vehicles.observed_at = EXCLUDED.observed_at
                          AND (fleet_vehicles.service_code,fleet_vehicles.model_code,
                               fleet_vehicles.remaining_range_m,fleet_vehicles.reserve_m,fleet_vehicles.battery_pct,
                               fleet_vehicles.lat,fleet_vehicles.lng,fleet_vehicles.observed_status) =
                              (EXCLUDED.service_code,EXCLUDED.model_code,
                               EXCLUDED.remaining_range_m,EXCLUDED.reserve_m,EXCLUDED.battery_pct,
                               EXCLUDED.lat,EXCLUDED.lng,EXCLUDED.observed_status))
                   RETURNING 1""",
                (
                    vehicle_ref, services[row.service_code], snapshot.region_code, row.remaining_range_m, row.reserve_m,
                    row.status == "AVAILABLE" and row.battery_pct > 0,
                    row.service_code, row.model_code, row.battery_pct, row.lat, row.lng,
                    row.observed_at, row.status,
                ),
            ).fetchone()
            if updated is None:
                raise ValueError(f"Vehicle at index {index} has a stale or conflicting observation")
    db.execute(
        """UPDATE fleet_vehicles SET available=false
           WHERE region_code=%s AND observed_at IS NOT NULL AND available AND NOT (vehicle_ref=ANY(%s::text[]))""",
        (snapshot.region_code, incoming),
    )
    db.execute(
        """INSERT INTO fleet_measurement_feeds VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT (region_code) DO UPDATE
           SET captured_at=EXCLUDED.captured_at, content_sha256=EXCLUDED.content_sha256, active=EXCLUDED.active""",
        (snapshot.region_code, snapshot.source_id, snapshot.captured_at, fingerprint, active),
    )
    return "imported and active" if active else "staged"


def main() -> None:
    """Read a private local JSON file and report only the aggregate import outcome."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate-only", action="store_true", help="check format and database mapping without writing")
    mode.add_argument("--activate", action="store_true", help="switch this region to the verified measurement feed")
    args = parser.parse_args()

    try:
        with args.snapshot.open("rb") as stream:
            content = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        parser.exit(1, "Fleet snapshot could not be read.\n")
    if len(content) > MAX_FILE_BYTES:
        parser.exit(1, "Fleet snapshot exceeds the size limit.\n")
    try:
        with connect() as db:
            outcome = import_snapshot(db, content, activate=args.activate, validate_only=args.validate_only)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    except Error:
        parser.exit(1, "Fleet snapshot database operation failed. Check connectivity and required migrations.\n")
    print(f"Fleet snapshot {outcome}.")


if __name__ == "__main__":
    main()
