"""Top up the local demo with four bookable vehicles per category."""

from urllib.parse import urlsplit
from uuid import uuid4

from src.config import get_settings
from src.gsm.db import connect
from src.gsm.providers import FLEET_INPUTS


def main():
    settings = get_settings()
    if settings.app_env not in {"development", "test"} or urlsplit(settings.database_url).hostname not in {
        "localhost", "127.0.0.1", "::1", "postgres"
    }:
        raise ValueError("Expected a local development or test database")
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(810085)")
        for category, data in FLEET_INPUTS.items():
            count = db.execute(
                """SELECT count(*) AS n FROM fleet_vehicles WHERE region_code=%s AND vehicle_category=%s
                   AND available AND remaining_range_m >= approach_m + 17000 + reserve_m""",
                (settings.catalog_region, category),
            ).fetchone()["n"]
            added = max(0, 4 - count)
            for _ in range(added):
                db.execute(
                    """INSERT INTO fleet_vehicles
                       (vehicle_ref, vehicle_category, region_code, approach_m, remaining_range_m, reserve_m, eta_s)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (f"QA-{category}-{uuid4().hex}", category, settings.catalog_region, data["approach_m"],
                     data["remaining_range_m"], data["reserve_m"], data["eta_s"]),
                )
            print(f"{category}: +{added} QA")


if __name__ == "__main__":
    main()
