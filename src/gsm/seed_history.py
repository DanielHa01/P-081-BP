"""Opt-in synthetic booking history using the same product services."""

from uuid import NAMESPACE_URL, uuid4, uuid5

from src.config import get_settings
from src.gsm import bookings, calls, idempotency, quotes
from src.gsm.auth import now
from src.gsm.db import connect
from src.gsm.state import row


def seed_history() -> None:
    """Create one sample confirmed booking per configured seed customer."""
    settings = get_settings()
    if settings.app_env == "production" or not settings.gsm_enable_mock:
        raise ValueError("Synthetic history requires explicitly enabled development/test mock mode")
    email = settings.gsm_seed_customer_email.strip().lower()
    with connect() as db:
        actor = row(db, "SELECT * FROM users WHERE email=%s AND status='ACTIVE' AND role='CUSTOMER'", email)
        if not actor:
            raise ValueError("Seed the customer identity first")
        meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
        call_key = uuid5(NAMESPACE_URL, "gsm08:seed-history:v1")
        _, response, headers = idempotency.execute(
            db,
            actor,
            "CREATE_CALL",
            call_key,
            {"seed_history": 1},
            201,
            meta,
            lambda _: calls.create_call(db, actor, {"voice_mode": "MOCK", "locale": "vi-VN"}),
        )
        if headers.get("Idempotency-Replayed"):
            return
        call_id = response["data"]["call_session_id"]
        candidate_ids = {}
        for revision, (slot, query) in enumerate((("PICKUP", "ho guom"), ("DROPOFF", "ga ha noi"))):
            data = quotes.search_address(
                db,
                actor,
                call_id,
                {
                    "slot": slot,
                    "query": query,
                    "expected_context_revision": revision,
                },
            )
            candidate_ids[f"{slot.lower()}_candidate_id"] = data["candidates"][0]["candidate_id"]
        confirmed = quotes.confirm_route(db, actor, call_id, {**candidate_ids, "expected_context_revision": 2})
        revision_body = {"expected_context_revision": confirmed["context_revision"]}
        quote = quotes.create_quote(db, actor, call_id, revision_body)
        confirmation = bookings.create_confirmation(
            db,
            actor,
            call_id,
            {
                **revision_body,
                "quote_id": quote["quote_id"],
                "selected_option_id": quote["options"][0]["option_id"],
            },
        )
        key = str(confirmation["confirmation_request_id"])
        bookings.record_screen(db, actor, key, {**revision_body, "summary_hash": confirmation["summary_hash"]})
        body = {**revision_body, "confirmation_request_id": key}
        idempotency.execute(
            db,
            actor,
            "CREATE_BOOKING",
            key,
            {"body": body, "scope": {}},
            201,
            meta,
            lambda receipt: bookings.create_booking(db, actor, body, receipt),
        )


if __name__ == "__main__":
    seed_history()
