"""Lifecycle of the worker's single-reader native dialogue socket."""

import asyncio
from types import SimpleNamespace

import aiohttp
import pytest
from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer

from src.services.livekit_worker.authority import InvalidScopeError
from src.services.livekit_worker.native_graph import DialogueClosedError, DialogueSocket


async def _connect(handler, **server_options):
    app = web.Application()
    app.router.add_get("/ws", handler)
    server = TestServer(app)
    await server.start_server()
    session = aiohttp.ClientSession()
    raw = await session.ws_connect(server.make_url("/ws"), max_msg_size=16384)
    dialogue = DialogueSocket(raw)
    dialogue.start()
    return server, session, dialogue


async def _shutdown(server, session, dialogue):
    await dialogue.aclose()
    await session.close()
    await server.close()


def _echo(reply_for):
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            await ws.send_json(reply_for(message.json()))
        return ws
    return handler


async def test_ping_is_answered_while_the_worker_is_parked_in_playout():
    """The server demands a pong every 0.2 s; the worker sends nothing for a full second."""
    async def handler(request):
        ws = web.WebSocketResponse(heartbeat=0.2)
        await ws.prepare(request)
        async for message in ws:
            await ws.send_json({"ready": True})
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        await dialogue.guard(asyncio.sleep(1.0))
        assert not dialogue.closed.is_set()
        await dialogue.send_json({"hello": 1})
        assert await dialogue.receive_json(timeout=1) == {"ready": True}
    finally:
        await _shutdown(server, session, dialogue)


async def test_without_the_reader_the_same_server_drops_the_idle_socket():
    """Control for the test above: an unread aiohttp socket never answers the ping."""
    async def handler(request):
        ws = web.WebSocketResponse(heartbeat=0.2)
        await ws.prepare(request)
        try:
            async for _ in ws:
                pass
        finally:
            handler.closed.set()
        return ws

    handler.closed = asyncio.Event()
    app = web.Application()
    app.router.add_get("/ws", handler)
    server = TestServer(app)
    await server.start_server()
    async with aiohttp.ClientSession() as session:
        raw = await session.ws_connect(server.make_url("/ws"))
        await asyncio.wait_for(handler.closed.wait(), 2)
        assert raw is not None
    await server.close()


async def test_replies_correlate_sequentially_and_overlap_is_rejected():
    server, session, dialogue = await _connect(_echo(lambda message: {"echo": message["n"]}))
    try:
        await dialogue.send_json({"n": 1})
        with pytest.raises(DialogueClosedError, match="request_overlap"):
            await dialogue.send_json({"n": 2})
    finally:
        await _shutdown(server, session, dialogue)
    server, session, dialogue = await _connect(_echo(lambda message: {"echo": message["n"]}))
    try:
        for n in (1, 2, 3):
            await dialogue.send_json({"n": n})
            assert await dialogue.receive_json(timeout=1) == {"echo": n}
        with pytest.raises(InvalidScopeError):
            await dialogue.receive_json(timeout=1)
    finally:
        await _shutdown(server, session, dialogue)


async def test_unsolicited_reply_fails_closed():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json({"accepted": True})
        await asyncio.sleep(5)
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        with pytest.raises(DialogueClosedError, match="unsolicited"):
            await dialogue.guard(asyncio.sleep(5))
        with pytest.raises(DialogueClosedError):
            await dialogue.send_json({"type": "turn"})
    finally:
        await _shutdown(server, session, dialogue)


async def test_reply_timeout_is_preserved_and_closes_the_dialogue():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await asyncio.sleep(5)
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        await dialogue.send_json({"type": "turn"})
        with pytest.raises(TimeoutError):
            await dialogue.receive_json(timeout=0.05)
        assert dialogue.closed.is_set()
        with pytest.raises(DialogueClosedError):
            await dialogue.send_json({"type": "playout"})
    finally:
        await _shutdown(server, session, dialogue)


async def test_disconnect_while_parked_fails_promptly_with_numeric_code_and_fixed_label():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await asyncio.sleep(0.1)
        await ws.close(code=4001, message=b"token=secret-value private transcript")
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        started = asyncio.get_running_loop().time()
        with pytest.raises(DialogueClosedError):
            await dialogue.guard(asyncio.sleep(30))
        assert asyncio.get_running_loop().time() - started < 2
        assert dialogue.info() == {"code": 4001, "reason": "peer_close"}
        assert "secret" not in repr(dialogue.info())
        with pytest.raises(DialogueClosedError):
            await dialogue.send_json({"type": "playout"})
    finally:
        await _shutdown(server, session, dialogue)


async def test_fast_reply_is_retained_until_the_command_consumes_it():
    server, session, dialogue = await _connect(_echo(lambda message: {"echo": message["n"]}))
    try:
        await dialogue.send_json({"n": 7})
        await asyncio.sleep(0.2)  # The reply is already read; the command has not consumed it yet.
        assert await dialogue.receive_json(timeout=1) == {"echo": 7}
        await dialogue.send_json({"n": 8})
        assert await dialogue.receive_json(timeout=1) == {"echo": 8}
    finally:
        await _shutdown(server, session, dialogue)


async def test_duplicate_reply_voids_the_unconsumed_reply_and_fails_closed():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for _ in ws:
            await ws.send_json({"accepted": True})
            await ws.send_json({"accepted": True})
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        await dialogue.send_json({"type": "turn"})
        await asyncio.sleep(0.2)
        with pytest.raises(DialogueClosedError, match="unsolicited_reply"):
            await dialogue.receive_json(timeout=1)
        assert dialogue.closed.is_set()
        with pytest.raises(DialogueClosedError):
            await dialogue.send_json({"type": "turn"})
    finally:
        await _shutdown(server, session, dialogue)


async def test_close_after_a_delivered_reply_still_delivers_that_reply():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for _ in ws:
            await ws.send_json({"accepted": True})
            await ws.close(code=1000)
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        await dialogue.send_json({"type": "playout"})
        await asyncio.sleep(0.2)
        assert await dialogue.receive_json(timeout=1) == {"accepted": True}
        assert dialogue.info()["code"] == 1000 and dialogue.info()["reason"] == "peer_normal"
    finally:
        await _shutdown(server, session, dialogue)


async def test_close_during_a_booking_style_command_cancels_the_inflight_work():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.receive()
        await asyncio.sleep(0.1)
        await ws.close(code=1011)
        return ws

    server, session, dialogue = await _connect(handler)
    reached = []

    async def finite_playback():
        await dialogue.send_json({"type": "booking_drain"})
        await dialogue.receive_json(timeout=60)
        reached.append("after-reply")

    try:
        started = asyncio.get_running_loop().time()
        with pytest.raises(DialogueClosedError):
            await dialogue.guard(finite_playback())
        assert asyncio.get_running_loop().time() - started < 2 and not reached
        assert dialogue.info() == {"code": 1011, "reason": "peer_server_error"}
    finally:
        await _shutdown(server, session, dialogue)


async def test_terminal_wait_and_simultaneous_close_fail_closed():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await asyncio.sleep(0.1)
        await ws.close(code=1001)
        return ws

    server, session, dialogue = await _connect(handler)
    try:
        with pytest.raises(DialogueClosedError):
            await dialogue.guard(asyncio.Future())
        # Work that completes in the same tick as the close must not be reported as success.
        with pytest.raises(DialogueClosedError):
            await dialogue.guard(asyncio.sleep(0))
    finally:
        await _shutdown(server, session, dialogue)


async def test_reader_and_guarded_work_are_cancelled_and_awaited():
    server, session, dialogue = await _connect(_echo(lambda message: {}))
    try:
        reader = dialogue._reader
        inner = asyncio.ensure_future(asyncio.sleep(30))
        outer = asyncio.ensure_future(dialogue.guard(inner))
        await asyncio.sleep(0.05)
        outer.cancel()
        with pytest.raises(asyncio.CancelledError):
            await outer
        assert inner.cancelled()
    finally:
        await _shutdown(server, session, dialogue)
    assert reader.done() and dialogue._reader is None


class _FakeSocket:
    """Delivers queued frames back to back without yielding between them."""

    close_code = None

    def __init__(self):
        self.queue = []
        self.ready = asyncio.Event()

    async def receive(self):
        while not self.queue:
            self.ready.clear()
            await self.ready.wait()
        return self.queue.pop(0)

    async def send_json(self, data):
        return None

    def release(self, *texts):
        self.queue.extend(SimpleNamespace(type=WSMsgType.TEXT, data=text) for text in texts)
        self.ready.set()


async def test_waiting_consumer_never_returns_a_reply_followed_by_a_duplicate():
    fake = _FakeSocket()
    dialogue = DialogueSocket(fake)
    dialogue.start()
    try:
        await dialogue.send_json({"type": "turn"})
        consumer = asyncio.ensure_future(dialogue.receive_json(timeout=1))
        await asyncio.sleep(0)  # The consumer is now awaiting the original future.
        fake.release('{"accepted": true}', '{"accepted": true}')
        with pytest.raises(DialogueClosedError, match="unsolicited_reply"):
            await consumer
        with pytest.raises(DialogueClosedError):
            await dialogue.send_json({"type": "turn"})
    finally:
        await dialogue.aclose()


async def test_guard_does_not_start_work_when_already_closed():
    fake = _FakeSocket()
    dialogue = DialogueSocket(fake)
    dialogue.start()
    started = []

    async def work():
        started.append(True)

    try:
        fake.release('{"unsolicited": true}')
        await asyncio.sleep(0.05)
        with pytest.raises(DialogueClosedError):
            await dialogue.guard(work())
        assert started == []
    finally:
        await dialogue.aclose()
