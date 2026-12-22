"""Recover pre-1.4 pending bookings with the persisted fleet."""

import argparse
from signal import SIGINT, SIGTERM, signal
from threading import Event

from psycopg import OperationalError
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from src.gsm import fleet, providers
from src.gsm.auth import now
from src.gsm.bookings import booking_event
from src.gsm.db import connect
from src.gsm.state import row, save_call


def _in_bounds_point(address) -> dict | None:
    if not isinstance(address, dict):
        return None
    try:
        location = providers.Location.model_validate(address.get("location")).model_dump()
    except ValidationError:
        return None
    return location if providers.in_bounds(location) else None


def dispatch_one() -> bool:
    """Process one pending booking, recoverable by any worker after rollback."""
    with connect() as db:
        call = row(
            db,
            """SELECT c.* FROM call_sessions c JOIN bookings b ON c.id=b.call_session_id
                          WHERE b.status='PENDING_DISPATCH' AND b.fleet_vehicle_ref IS NULL
                          ORDER BY b.created_at,b.id
                          LIMIT 1 FOR UPDATE OF c SKIP LOCKED""",
        )
        if not call:
            return False
        booking = row(
            db,
            """SELECT b.*,o.route_metrics,q.pickup,q.dropoff,s.code AS service_code FROM bookings b
               JOIN quote_options o ON o.id=b.selected_option_id AND o.quote_id=b.quote_id
               JOIN quotes q ON q.id=b.quote_id JOIN service_types s ON s.id=o.service_type_id
               WHERE b.call_session_id=%s AND b.status='PENDING_DISPATCH' AND b.fleet_vehicle_ref IS NULL
               FOR UPDATE OF b""",
            call["id"],
        )
        if not booking:
            return False
        pickup = _in_bounds_point(booking["pickup"])
        route = booking["route_metrics"]
        distance = route.get("distance_m") if isinstance(route, dict) else None
        vehicle = None
        if pickup and _in_bounds_point(booking["dropoff"]) and type(distance) is int and distance > 0:
            vehicle = fleet.allocate(db, distance, booking["service_code"], {"location": pickup})
        snapshot = Jsonb(fleet.dispatch_snapshot(vehicle, now())) if vehicle else None
        status = "CONFIRMED" if vehicle else "NO_VEHICLE"
        db.execute(
            """UPDATE bookings SET status=%s,fleet_vehicle_ref=%s,dispatch_snapshot=%s,failure_code=%s,
                      fleet_catalog_location=%s,updated_at=now(),
                      confirmed_at=CASE WHEN %s THEN clock_timestamp() END
                      WHERE id=%s AND status='PENDING_DISPATCH'""",
            (status, vehicle["vehicle_ref"] if vehicle else None, snapshot,
             None if vehicle else "NO_VEHICLE", Jsonb(fleet.catalog_location(vehicle)) if vehicle else None,
             vehicle is not None, booking["id"]),
        )
        if call["status"] == "ACTIVE":
            call["state_snapshot"]["workflow_state"] = "BOOKING_CONFIRMED" if snapshot else "COLLECTING_ROUTE"
            save_call(db, call)
        booking_event(db, call, {**booking, "booking_id": booking["id"], "status": status})
        return True


def run() -> None:
    """Run the worker as a separate process."""
    stopping = Event()

    def request_stop(_signum, _frame):
        stopping.set()

    signal(SIGTERM, request_stop)
    signal(SIGINT, request_stop)
    while not stopping.is_set():
        try:
            if dispatch_one():
                continue
        except OperationalError:
            stopping.wait(5)
            continue
        stopping.wait(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Process at most one pending booking")
    if parser.parse_args().once:
        dispatch_one()
    else:
        run()
