"""PostgreSQL connection, schema migrations and developer seed."""

import argparse
import csv
import json
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from argon2 import PasswordHasher
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm.coverage import NATIONAL_REGION

FLEET_DATASET = Path(__file__).with_name("seed_data") / "fleet"
FLEET_COLUMNS = (
    "vehicle_ref", "vehicle_category", "region_code", "approach_m", "remaining_range_m", "reserve_m", "eta_s",
    "available", "service_code", "model_code", "vehicle_label", "plate_display", "driver_display_name",
    "battery_pct", "lat", "lng",
)


def connect():
    """Open one PostgreSQL connection with named result columns."""
    url = get_settings().database_url
    if not url.startswith(("postgresql://", "postgres://")):
        raise ValueError("GSM requires a PostgreSQL DATABASE_URL")
    db = psycopg.connect(url, row_factory=dict_row, connect_timeout=5)
    db.execute("SET TIME ZONE 'UTC'")
    return db


def migration_files():
    """List migrations in application order."""
    return sorted(Path(__file__).with_name("migrations").glob("*.sql"))


def check_readiness():
    """Check connectivity and schema compatibility without updating data."""
    with connect() as db:
        db.execute("SET LOCAL statement_timeout = 2000")
        applied = {row["version"] for row in db.execute("SELECT version FROM gsm_migrations")}
        if not {file.stem for file in migration_files()} <= applied:
            raise ValueError("Required database migrations are pending")


def migrate():
    """Apply each immutable numbered migration in a single transaction."""
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(810081)")
        db.execute("CREATE TABLE IF NOT EXISTS gsm_migrations (version text PRIMARY KEY)")
        applied = {row["version"] for row in db.execute("SELECT version FROM gsm_migrations")}
        for file in migration_files():
            if file.stem not in applied:
                db.execute(file.read_text(encoding="utf8"))
                db.execute("INSERT INTO gsm_migrations VALUES (%s)", (file.stem,))


def seed():
    """Provision local test identities, versioned project fare policies and the simulated EV fleet dataset."""
    settings = get_settings()
    if settings.app_env not in {"development", "test"}:
        raise ValueError("Seed is for development and test databases")
    identities = [
        (settings.gsm_seed_customer_email, settings.gsm_seed_customer_password, "Customer", "CUSTOMER"),
        (settings.gsm_seed_operator_email, settings.gsm_seed_operator_password, "Operator", "OPERATOR"),
    ]
    if any(not email or not 8 <= len(password.get_secret_value()) <= 128 for email, password, _, _ in identities):
        raise ValueError("Configure both seed emails and passwords")
    emails = {email.strip().lower() for email, _, _, _ in identities}
    if len(emails) != 2 or any("@" not in email for email in emails):
        raise ValueError("Configure distinct customer and operator email addresses")
    with connect() as db:
        for email, password, name, role in identities:
            db.execute(
                """INSERT INTO users (id,email,password_hash,display_name,role)
                   VALUES (%s,%s,%s,%s,%s) ON CONFLICT (email) DO NOTHING""",
                (uuid4(), email.strip().lower(), PasswordHasher().hash(password.get_secret_value()), name, role),
            )
        _load_pilot_catalog(db, refresh_legacy=True)


def seed_pilot_catalog():
    """Load the simulated pilot fleet and fares without creating users or re-enabling existing records."""
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(810081)")
        _load_pilot_catalog(db, refresh_legacy=False)


def _load_pilot_catalog(db, *, refresh_legacy):
    region = get_settings().gsm_service_region
    db.execute(
        """INSERT INTO service_types (id, code, display_name) VALUES (%s,'ECO','Ô tô 4 chỗ Eco')
           ON CONFLICT (code) DO NOTHING""",
        (uuid4(),),
    )
    db.execute(
        """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
           SELECT %s,id,'gsm-demo-1','HANOI',%s,now() FROM service_types WHERE code='ECO'
           ON CONFLICT (service_type_id, region_code, version) DO NOTHING""",
        (uuid4(), Jsonb({"base_vnd": 12000, "per_km_vnd": 8500})),
    )
    db.execute(
        """INSERT INTO service_types (id,code,display_name,sort_order,vehicle_category,travel_mode)
           VALUES (%s,'BIKE','Xe máy',200,'MOTORBIKE','TWO_WHEELER') ON CONFLICT (code) DO NOTHING""",
        (uuid4(),),
    )
    # Seat classes from the fleet dataset (CAR5, CAR7). Rows created disabled by 008-era seeds get enabled.
    for service in json.loads((FLEET_DATASET / "service_types.json").read_text(encoding="utf-8"))["service_types"]:
        if not service["in_current_seed"]:
            db.execute(
                """INSERT INTO service_types (id,code,display_name,enabled,sort_order,vehicle_category,travel_mode)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (code) DO NOTHING""",
                (uuid4(), service["code"], service["display_name"], service["enabled"], service["sort_order"],
                 service["vehicle_category"], service["travel_mode"]),
            )
            if refresh_legacy and service["enabled"]:
                db.execute("UPDATE service_types SET enabled=true WHERE code=%s AND NOT enabled", (service["code"],))
    # New versions, never UPDATE published policies. Equal first-tier rate
    # preserves the old short-trip example; later distances have explicit bands.
    for code, version, rules in [
        (
            "ECO",
            "gsm-car-tier-1",
            {
                "base_vnd": 12000,
                "included_distance_m": 0,
                "rounding_vnd": 1,
                "bands": [{"up_to_m": 10000, "per_km_vnd": 8500}, {"up_to_m": None, "per_km_vnd": 7000}],
            },
        ),
        (
            "BIKE",
            "gsm-bike-tier-1",
            {
                "base_vnd": 10000,
                "included_distance_m": 1000,
                "rounding_vnd": 100,
                "minimum_vnd": 10000,
                "bands": [{"up_to_m": 5000, "per_km_vnd": 5000}, {"up_to_m": None, "per_km_vnd": 4000}],
            },
        ),
        # Project demo fares for the 5- and 7-seat classes, same banding as ECO.
        (
            "CAR5",
            "gsm-car5-tier-1",
            {
                "base_vnd": 14000,
                "included_distance_m": 0,
                "rounding_vnd": 1,
                "bands": [{"up_to_m": 10000, "per_km_vnd": 10000}, {"up_to_m": None, "per_km_vnd": 8000}],
            },
        ),
        (
            "CAR7",
            "gsm-car7-tier-1",
            {
                "base_vnd": 18000,
                "included_distance_m": 0,
                "rounding_vnd": 1,
                "bands": [{"up_to_m": 10000, "per_km_vnd": 13000}, {"up_to_m": None, "per_km_vnd": 10500}],
            },
        ),
    ]:
        db.execute(
            """INSERT INTO pricing_policies (id,service_type_id,version,region_code,rules,effective_at)
               SELECT %s,id,%s,%s,%s,clock_timestamp() FROM service_types WHERE code=%s
               ON CONFLICT (service_type_id,region_code,version) DO NOTHING""",
            (uuid4(), version, region, Jsonb(rules), code),
        )
    # Vehicles seeded before 008 have identical synthetic inputs; keep them for history only.
    if refresh_legacy:
        db.execute("UPDATE fleet_vehicles SET available=false WHERE vehicle_ref LIKE 'SIM-FLEET-%' AND available")
    dataset = "fleet_vietnam.csv" if region == NATIONAL_REGION else "fleet_vehicles.csv"
    with open(FLEET_DATASET / dataset, encoding="utf-8", newline="") as file:
        vehicles = list(csv.DictReader(file))
    with db.cursor() as cursor:
        cursor.executemany(
            f"""INSERT INTO fleet_vehicles ({",".join(FLEET_COLUMNS)})
                VALUES ({",".join(["%s"] * len(FLEET_COLUMNS))})
                ON CONFLICT (vehicle_ref) DO UPDATE SET driver_display_name=EXCLUDED.driver_display_name
                WHERE fleet_vehicles.observed_at IS NULL
                  AND NULLIF(btrim(fleet_vehicles.driver_display_name), '') IS NULL
                  AND EXCLUDED.driver_display_name IS NOT NULL""",
            [
                tuple(row[column] == "true" if column == "available" else row[column] or None for column in FLEET_COLUMNS)
                for row in vehicles
            ],
        )


def grant_operator(user_id: UUID) -> None:
    """Promote an OTP-verified identity from a trusted database administration terminal."""
    with connect() as db:
        user = db.execute(
            """SELECT role FROM users
               WHERE id=%s AND status='ACTIVE' AND (phone_subject IS NOT NULL OR email_otp_verified_at IS NOT NULL)
               FOR UPDATE""",
            (user_id,),
        ).fetchone()
        if user is None:
            raise ValueError("Expected an active user who has signed in with OTP.")
        if user["role"] == "OPERATOR":
            return
        db.execute("UPDATE users SET role='OPERATOR',updated_at=now() WHERE id=%s", (user_id,))
        db.execute("DELETE FROM web_sessions WHERE user_id=%s", (user_id,))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    commands.add_parser("seed")
    commands.add_parser("seed-pilot-catalog")
    commands.add_parser("grant-operator").add_argument("user_id", type=UUID)
    args = parser.parse_args()
    if args.command == "grant-operator":
        grant_operator(args.user_id)
    else:
        {"migrate": migrate, "seed": seed, "seed-pilot-catalog": seed_pilot_catalog}[args.command]()
