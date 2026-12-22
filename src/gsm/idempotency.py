"""Idempotency records committed atomically with their business mutations."""

from uuid import uuid4

from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb

from src.gsm.auth import CommittedCommandError, GsmError, missing, now
from src.gsm.state import digest, row

_RESOURCES = {
    "call_session_id": ("CALL", "calls"),
    "quote_id": ("QUOTE", "quotes"),
    "confirmation_request_id": ("CONFIRMATION", "confirmation-requests"),
    "booking_id": ("BOOKING", "bookings"),
    "handoff_request_id": ("HANDOFF", "handoffs"),
}


def operation_data(record):
    resource = {"resource_type": None, "resource_id": None, "resource_url": None}
    if record["status"] == "SUCCEEDED":
        data = record["response_body"]["data"]
        key = {
            "CREATE_CALL": "call_session_id",
            "END_CALL": "call_session_id",
            "CONFIRM_ROUTE": "call_session_id",
            "CONFIRM_OPERATOR_ROUTE": "call_session_id",
            "SUGGEST_PICKUP_LOCATION": "call_session_id",
            "UPDATE_BOOKING_CONTEXT": "call_session_id",
            "UPDATE_ROUTE_DRAFT": "call_session_id",
            "REBOOK": "call_session_id",
            "CREATE_QUOTE": "quote_id",
            "CREATE_CONFIRMATION": "confirmation_request_id",
            "CREATE_BOOKING": "booking_id",
            "CREATE_OPERATOR_BOOKING": "booking_id",
            "CREATE_HANDOFF": "handoff_request_id",
            "CLAIM_HANDOFF": "handoff_request_id",
            "RESOLVE_HANDOFF": "handoff_request_id",
            "WITHDRAW_HANDOFF": "handoff_request_id",
        }.get(record["operation"])
        if key:
            resource_type, path = _RESOURCES[key]
            resource = {
                "resource_type": resource_type,
                "resource_id": data[key],
                "resource_url": f"/api/v1/{path}/{data[key]}",
            }
        elif record["operation"] == "RECORD_PRESENTATION":
            resource.update(resource_type="PRESENTATION", resource_id=data["event_id"])
    return {
        "kind": "OPERATION",
        "idempotency_key": record["key"],
        "operation": record["operation"],
        "status": record["status"],
        "original_http_status": record["http_status"],
        "retry_after_s": 1 if record["status"] in {"PROCESSING", "UNKNOWN"} else 0,
        **resource,
    }


def _lookup(db, actor, operation, key, *, lock=False):
    return row(
        db,
        "SELECT * FROM idempotency_records WHERE actor_id=%s AND operation=%s AND key=%s"
        + (" FOR UPDATE" if lock else ""),
        actor["id"],
        operation,
        key,
    )


def get_operation(db, actor, operation, key):
    record = _lookup(db, actor, operation, key)
    if not record:
        raise missing()
    return operation_data(record)


def replay(db, actor, operation, key, payload):
    """Check committed replay before provider I/O; execute rechecks atomically."""
    record = _lookup(db, actor, operation, key)
    if not record:
        return None
    if record["request_hash"] != digest(payload):
        raise GsmError(409, "IDEMPOTENCY_CONFLICT", "Key was used for a different request.", "RECONCILE")
    if record["response_body"] is not None:
        return record["http_status"], record["response_body"], {"Idempotency-Replayed": "true"}
    return (
        202,
        {
            "data": operation_data(record),
            "meta": {
                "trace_id": str(uuid4()),
                "server_time": now().isoformat(),
                "api_version": "1.0",
            },
        },
        {},
    )


def execute(db, actor, operation, key, payload, status, meta, command):
    """Serialize concurrent replays and persist the original status and envelope."""
    request_hash = digest(payload)
    record = row(
        db,
        """INSERT INTO idempotency_records (id,actor_id,operation,key,request_hash,expires_at)
               VALUES (%s,%s,%s,%s,%s,now()+interval '7 days')
               ON CONFLICT (actor_id,operation,key) DO NOTHING RETURNING *""",
        uuid4(),
        actor["id"],
        operation,
        key,
        request_hash,
    )
    if not record:
        record = _lookup(db, actor, operation, key, lock=True)
        if record["request_hash"] != request_hash:
            raise GsmError(409, "IDEMPOTENCY_CONFLICT", "Key was used for a different request.", "RECONCILE")
        if record["response_body"] is not None:
            return record["http_status"], record["response_body"], {"Idempotency-Replayed": "true"}
        return 202, {"data": operation_data(record), "meta": meta}, {}
    try:
        result = {"data": command(record["id"])}
        outcome = "SUCCEEDED"
    except CommittedCommandError as error:
        result = {"error": error.data}
        outcome = "FAILED"
        status = error.status
    envelope = jsonable_encoder({**result, "meta": meta})
    db.execute(
        """UPDATE idempotency_records SET status=%s,http_status=%s,response_body=%s,
           updated_at=now() WHERE id=%s""",
        (outcome, status, Jsonb(envelope), record["id"]),
    )
    return status, envelope, {}
