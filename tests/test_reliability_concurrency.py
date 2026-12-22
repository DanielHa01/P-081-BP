"""Chapter 7.2 Scalable/Idempotent: parallel turns never double-process, parallel calls stay isolated."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
from tests.test_api.test_voice_booking_graph import Replay


def _handoff(text, context):
    return {"intent": "HANDOFF", "evidence": text,
            "booking_consent": {"act": "NONE", "target": None, "evidence": None},
            "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None, "evidence": None}}


def test_same_final_delivered_ten_times_in_parallel_is_processed_once():
    backend = Replay()
    graph = VoiceBookingGraph(_handoff, backend, bind_tools=lambda _turn: backend.tool)
    turn = FinalTurn(uuid4(), uuid4(), 0, uuid4(), "Cho tôi gặp tổng đài viên")
    start = Barrier(10)

    def deliver(_):
        start.wait()
        return graph.run(turn)

    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(deliver, range(10)))
    assert sum(reply is not None for reply in replies) == 1
    assert [name for name, _ in backend.commands].count("request_operator") == 1


def test_ten_parallel_calls_each_get_their_own_reply():
    backends = {}

    def tools(turn):
        return backends.setdefault(turn.call_id, Replay()).tool

    graph = VoiceBookingGraph(_handoff, Replay(), bind_tools=tools)
    turns = [FinalTurn(uuid4(), uuid4(), 0, uuid4(), "Cho tôi gặp tổng đài viên") for _ in range(10)]
    start = Barrier(10)

    def deliver(turn):
        start.wait()
        return graph.run(turn)

    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(deliver, turns))
    assert all(reply is not None and reply.handoff for reply in replies)
    assert len(backends) == 10
    assert all([name for name, _ in backend.commands].count("request_operator") == 1 for backend in backends.values())
