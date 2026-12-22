"""Purge temporary map-provider search results that outlived their use.

Search results are only useful while their candidate set is open (5 minutes). After the
retention window this job removes the provider candidates from:

1. idempotency receipts of SEARCH_ADDRESS / SUGGEST_PICKUP_LOCATION: the stored response
   keeps its HTTP status, call, revision, slot, set id and expiry, with ``candidates=[]``.
   A late replay therefore returns an already expired, empty set (valid per contract).
2. ``candidate_sets`` in call snapshots: expired sets keep their id/expiry, no candidates.
   Confirmed points live in ``route`` and are never touched; revision is not changed.

Customer-confirmed points in quotes/bookings are not provider caches and are kept.
"""

import argparse
import asyncio
import logging
from datetime import datetime, timedelta

from psycopg import Error as DatabaseError
from psycopg.types.json import Jsonb

from src.config import get_settings
from src.gsm.auth import now
from src.gsm.contract import snapshot_validator
from src.gsm.db import connect

log = logging.getLogger(__name__)
SEARCH_OPERATIONS = ("SEARCH_ADDRESS", "SUGGEST_PICKUP_LOCATION")
BATCH = 500


def purge_provider_results(retention: timedelta | None = None) -> dict:
    """Run one purge pass; safe to run concurrently from several processes."""
    if retention is None:
        retention = timedelta(seconds=get_settings().gsm_provider_result_retention_s)
    cutoff = now() - retention
    with connect() as db:
        receipts = db.execute(
            """UPDATE idempotency_records
               SET response_body=jsonb_set(response_body,'{data,candidates}','[]'::jsonb)
               WHERE operation = ANY(%s) AND status='SUCCEEDED' AND created_at < %s
                 AND jsonb_typeof(response_body->'data'->'candidates')='array'
                 AND jsonb_array_length(response_body->'data'->'candidates') > 0""",
            (list(SEARCH_OPERATIONS), cutoff),
        ).rowcount
        snapshots = 0
        calls = db.execute(
            """SELECT id, state_snapshot FROM call_sessions
               WHERE jsonb_path_exists_tz(
                 state_snapshot,
                 '$.candidate_sets.* ? (@.candidates.size() > 0 && @.expires_at.datetime() < $cutoff.datetime())',
                 jsonb_build_object('cutoff', %s::text))
               ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED""",
            (cutoff.isoformat(), BATCH),
        ).fetchall()
        for call in calls:
            snapshot, changed = call["state_snapshot"], False
            for candidate_set in (snapshot.get("candidate_sets") or {}).values():
                if (
                    candidate_set
                    and candidate_set["candidates"]
                    and datetime.fromisoformat(candidate_set["expires_at"]) < cutoff
                ):
                    candidate_set["candidates"] = []
                    changed = True
            if changed:
                snapshot_validator().validate(snapshot)
                db.execute("UPDATE call_sessions SET state_snapshot=%s WHERE id=%s", (Jsonb(snapshot), call["id"]))
                snapshots += 1
    return {"receipts": receipts, "snapshots": snapshots}


async def run_periodically() -> None:
    """Background loop started by the API lifespan; the first pass waits one interval."""
    interval = get_settings().gsm_provider_result_purge_interval_s
    while interval > 0:
        await asyncio.sleep(interval)
        try:
            counts = await asyncio.to_thread(purge_provider_results)
            if any(counts.values()):
                log.info("purged provider results: %s", counts)
        except DatabaseError as error:  # never stop the API; retry next interval
            log.warning("provider result purge failed: %s", type(error).__name__)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--once", action="store_true", help="Run one purge pass and exit")
    args = parser.parse_args()
    if args.once:
        print(purge_provider_results())
    else:
        asyncio.run(run_periodically())
