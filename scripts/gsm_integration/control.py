"""Test-only access to the integration harness database."""

import json
import sys
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from src.config import get_settings
from src.gsm.db import connect
from src.gsm.voice import allow_manual_input

target = urlsplit(get_settings().database_url)
if target.hostname not in {"127.0.0.1", "localhost", "::1"} or not target.path.startswith("/gsm08_integration_"):
    raise SystemExit("Harness controls require a disposable loopback integration database")
cmd = sys.argv[1]
value = sys.argv[2] if len(sys.argv) > 2 else None
with connect() as db:
    if cmd in {"quote-fleet", "disable-fleet"}:
        rows = db.execute(
            """UPDATE fleet_vehicles SET available=false
                WHERE available AND (%s OR service_code IS DISTINCT FROM 'ECO') RETURNING vehicle_ref""",
            (cmd == "disable-fleet",),
        ).fetchall()
        print(json.dumps([row['vehicle_ref'] for row in rows]))
    elif cmd == "restore-fleet":
        db.execute("UPDATE fleet_vehicles SET available=true WHERE vehicle_ref=ANY(%s)", (json.loads(value),))
    elif cmd == "legacy-tiers":
        db.execute("UPDATE service_types SET enabled=%s WHERE code IN ('CAR5','CAR7')", (value == "restore",))
    elif cmd in {"second-operator", "second-customer"}:
        operator = cmd == "second-operator"
        db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               SELECT %s,%s,password_hash,%s,role FROM users
               WHERE email=%s AND role=%s ON CONFLICT (email) DO NOTHING""",
            (uuid4(), value, "Operator QA 2" if operator else "Customer QA 2",
             get_settings().gsm_seed_operator_email if operator else get_settings().gsm_seed_customer_email,
             "OPERATOR" if operator else "CUSTOMER"),
        )
    elif cmd == "grant":
        call = db.execute("SELECT * FROM call_sessions WHERE id=%s", (UUID(value),)).fetchone()
        actor = db.execute("SELECT * FROM users WHERE id=%s", (call["customer_id"],)).fetchone()
        allow_manual_input(db, actor, call["id"], call["context_revision"])
    elif cmd == "count":
        result = db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s", (UUID(value),)).fetchone()
        print(result["n"])
    elif cmd == "proof":
        result = db.execute(
            """SELECT event_type,payload_redacted->>'channel' AS channel FROM call_events
            WHERE call_session_id=%s AND event_type LIKE 'internal.%%' ORDER BY seq""",
            (UUID(value),),
        ).fetchall()
        print(json.dumps(result))
    elif cmd == "expire":
        db.execute("UPDATE quotes SET expires_at=now()-interval '1 second' WHERE id=%s", (UUID(value),))
        db.execute(
            "UPDATE confirmation_requests SET expires_at=now()-interval '1 second' WHERE quote_id=%s", (UUID(value),)
        )
