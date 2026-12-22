"""Call-scoped LangChain tools for the trusted voice host, after a final customer turn."""

from typing import Annotated, Literal
from uuid import UUID, uuid4, uuid5

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import tool
from pydantic import Field

from src.gsm import bookings, calls, idempotency, quotes
from src.gsm.auth import GsmError, now, unauthorized
from src.gsm.db import connect
from src.gsm.livekit_sessions import require_native_graph_owner
from src.gsm.state import get_call, public_call, row
from src.gsm.voice import native_route_session
from src.services.voice_booking.timing import span

Revision = Annotated[int, Field(ge=0)]


def tools_for_turn(*, customer_id: UUID, call_id: UUID, audio_epoch: int, final_turn_id: UUID):
    """Bind identities from the authenticated transport. Model arguments contain no principal or proof."""

    def context(db, *, active=True, lock=False):
        actor = row(db, "SELECT * FROM users WHERE id=%s AND status='ACTIVE' AND role='CUSTOMER'", customer_id)
        if not actor:
            raise unauthorized()
        call = get_call(db, actor, call_id, lock=lock)
        if (native := native_route_session.get()) is not None:
            require_native_graph_owner(db, call, native)
        if active and (call["status"] != "ACTIVE" or call["audio_epoch"] != audio_epoch):
            raise GsmError(409, "CALL_NOT_ACTIVE", "This voice turn no longer owns the conversation.")
        return actor, call

    def command(operation, body, handler, *, kind=None, suffix="", status=200, scope=None):
        key = uuid5(final_turn_id, f"{call_id}/{operation}/{suffix}")
        payload = {"body": body, "scope": scope if scope is not None else {"call_id": str(call_id)}}
        with connect() as db:
            actor, _ = context(db, active=False)
            replay = idempotency.replay(db, actor, operation, key, payload)
            if replay is not None:
                return replay[1]
            context(db)
            work = quotes.prepare(db, actor, call_id, body, kind, trusted_voice=True) if kind else None

            def apply(receipt):
                current_actor, _ = context(db, lock=True)
                return handler(db, current_actor, receipt, work)

            meta = {"trace_id": uuid4(), "server_time": now(), "api_version": "1.0"}
            with span("graph.db.tool_command"):
                return idempotency.execute(db, actor, operation, key, payload, status, meta, apply)[1]

    @tool
    def read_call():
        """Đọc snapshot phiên hiện tại để lấy revision, hai điểm và trạng thái xác nhận."""
        with span("graph.db.tool_read"), connect() as db:
            _, call = context(db)
            return jsonable_encoder(public_call(db, call))

    @tool
    def search_address(
        slot: Literal["PICKUP", "DROPOFF"],
        query: Annotated[str, Field(min_length=2, max_length=500)],
        expected_context_revision: Revision,
    ):
        """Tìm các ứng viên cho một điểm khách vừa nói. Hỏi khách chọn trước khi chốt."""
        body = {"slot": slot, "query": query, "expected_context_revision": expected_context_revision}
        return command(
            "SEARCH_ADDRESS",
            body,
            lambda db, a, receipt, work: quotes.search_address(
                db, a, call_id, body, trusted_voice=True, receipt_id=receipt, prepared=work
            ),
            kind="search",
            suffix=slot,
        )

    @tool
    def set_booking_for(booking_for: Literal["SELF", "OTHER"], expected_context_revision: Revision):
        """Chọn đặt cho mình hoặc đặt hộ theo lời khách. Khi đổi, cần xác nhận lại cả hai điểm."""
        body = {"booking_for": booking_for, "expected_context_revision": expected_context_revision}
        return command(
            "UPDATE_BOOKING_CONTEXT",
            body,
            lambda db, a, _, w: quotes.update_context(db, a, call_id, body, trusted_voice=True),
        )

    @tool
    def quote_ride(expected_context_revision: Revision, expected_current_quote_id: UUID | None = None):
        """Tính tuyến và cước sau khi khách chốt hai điểm. Hỏi cước dừng ở kết quả này."""
        body = {
            "expected_context_revision": expected_context_revision,
            "expected_current_quote_id": str(expected_current_quote_id) if expected_current_quote_id else None,
        }
        return command(
            "CREATE_QUOTE",
            body,
            lambda db, a, receipt, work: quotes.create_quote(
                db, a, call_id, body, receipt_id=receipt, prepared=work, trusted_voice=True,
            ),
            kind="quote",
            status=201,
        )

    @tool
    def prepare_summary(quote_id: UUID, selected_option_id: UUID, expected_context_revision: Revision):
        """Chuẩn bị đúng nội dung để đọc lại cho khách sau khi chọn xe. Chờ khách đồng ý."""
        body = {
            "quote_id": str(quote_id),
            "selected_option_id": str(selected_option_id),
            "expected_context_revision": expected_context_revision,
        }
        return command(
            "CREATE_CONFIRMATION",
            body,
            lambda db, a, _, w: bookings.create_confirmation(db, a, call_id, body),
            status=201,
        )

    @tool
    def lookup_bookings(booking_code: Annotated[str, Field(min_length=1, max_length=32)] | None = None):
        """Đọc lịch sử gần nhất của khách hoặc tìm chính xác mã booking khách cung cấp."""
        with span("graph.db.tool_read"), connect() as db:
            actor, _ = context(db)
            return jsonable_encoder(bookings.list_bookings(db, actor, None, 20, None, booking_code))

    @tool
    def rebook_ride(booking_id: UUID, expected_context_revision: Revision):
        """Sao chép hai điểm từ chuyến cũ do khách sở hữu. Khách phải xác nhận tuyến và nhận giá mới."""
        body = {"call_session_id": str(call_id), "expected_context_revision": expected_context_revision}
        return command(
            "REBOOK",
            body,
            lambda db, a, _, w: quotes.rebook(db, a, booking_id, body),
            scope={"booking_id": str(booking_id)},
        )

    @tool
    def request_operator(
        reason_code: Literal[
            "CUSTOMER_REQUEST", "ASR_UNCLEAR", "ADDRESS_UNRESOLVED", "TOOL_FAILURE", "COMPLEX_REQUEST"
        ],
        expected_context_revision: Revision,
    ):
        """Đưa khách vào hàng chờ hỗ trợ, chuyển kèm ngữ cảnh và dừng AI khi chờ."""
        body = {"reason_code": reason_code, "expected_context_revision": expected_context_revision}
        return command(
            "CREATE_HANDOFF", body, lambda db, a, _, w: calls.create_handoff(db, a, call_id, body), status=201
        )

    return [
        read_call,
        search_address,
        set_booking_for,
        quote_ride,
        prepare_summary,
        lookup_bookings,
        rebook_ride,
        request_operator,
    ]
