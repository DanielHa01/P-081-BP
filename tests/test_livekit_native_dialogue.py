import asyncio
import time
from threading import Event
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from src.gsm import voice
from src.gsm.auth import GsmError
from src.services.voice_booking.gsm_turns import Presentation, VoiceReply
from src.services.voice_booking.native_dialogue import NativeDialogue


def test_route_only_context_cannot_create_a_booking():
    token = voice.native_route_session.set(uuid4())
    try:
        with pytest.raises(GsmError):
            voice.create_booking(None, None, {}, None)
    finally:
        voice.native_route_session.reset(token)


def test_native_turn_is_not_replayed_and_interrupted_route_cannot_be_acked():
    async def run():
        owner, call, scope_id = uuid4(), uuid4(), uuid4()
        seen = []

        class Graph:
            def discard_playback(self, call_id, *, preserve_context=False):
                assert call_id == call
                assert preserve_context

            def run(self, turn):
                assert voice.native_route_session.get() == scope_id
                seen.append(turn.turn_id)
                return VoiceReply("Hai điểm đúng không?", Presentation(3, {"purpose": "ROUTE"}))

        state = dict(audio_epoch=2, context_revision=3, consent_enabled=False,
                     interrupt_requested=False, native_graph_qa=True)
        dialogue = NativeDialogue(Graph(), call, SimpleNamespace(session_id=scope_id), owner,
                                  lambda call_id, scope: (state, owner))
        dialogue.store = SimpleNamespace(final=lambda *args: True)
        message = SimpleNamespace(generation=1, transcript="Tôi muốn đi", audio_epoch=2)
        reply = await dialogue.turn(message)
        with pytest.raises(GsmError):
            await dialogue.turn(message)
        assert len(seen) == 1
        response_id = dialogue.pending.response_id
        assert reply["response_id"] == str(response_id)
        ack = SimpleNamespace(session_id=scope_id, response_id=response_id, audio_epoch=2, context_revision=3)
        with pytest.raises(GsmError):
            await dialogue.browser_ack(owner, ack)
        await dialogue.playout(SimpleNamespace(response_id=response_id, interrupted=True, playback_seconds=.5))
        with pytest.raises(GsmError):
            await dialogue.browser_ack(owner, ack)

    asyncio.run(run())


def test_booking_offer_seals_native_dialogue_without_a_playback_receipt():
    async def run():
        owner, call, scope_id = uuid4(), uuid4(), uuid4()
        finals = []
        dialogue = NativeDialogue(None, call, SimpleNamespace(session_id=scope_id), owner, None)

        def commit(message):
            finals.append(message.generation)
            turn = SimpleNamespace(turn_id=uuid4(), audio_epoch=2)
            reply = VoiceReply("Bác có muốn đặt chuyến này không?", Presentation(3, {"purpose": "BOOKING"}))
            return turn, reply, {"context_revision": 3}, 10

        dialogue._run = commit
        offer = await dialogue.turn(SimpleNamespace(generation=1, transcript="Tôi chọn xe máy"))
        assert offer["purpose"] == "BOOKING" and not offer["ack_required"]
        assert dialogue.pending is None
        with pytest.raises(GsmError):
            await dialogue.turn(SimpleNamespace(generation=2, transcript="Đồng ý đặt chuyến"))
        assert finals == [1]

    asyncio.run(run())


@pytest.mark.parametrize('frames', [0, 3])
def test_native_interrupted_finite_route_retains_only_dispatched_question(frames):
    async def run():
        discarded = []
        graph = SimpleNamespace(discard_playback=lambda call_id: discarded.append(call_id))
        call = uuid4()
        dialogue = NativeDialogue(graph, call, SimpleNamespace(session_id=uuid4()), uuid4(), None, booking_qa=True)
        dialogue._run = lambda _: (SimpleNamespace(turn_id=uuid4(), audio_epoch=2),
                                   VoiceReply('Tuyến này đúng không?', Presentation(3, {'purpose': 'ROUTE'})),
                                   {'context_revision': 3}, 10)
        await dialogue.turn(SimpleNamespace(generation=1, transcript='Chọn điểm đến'))
        await dialogue.cancel_booking_readback(dialogue.pending.response_id, frames=frames)
        assert discarded == ([] if frames else [call])
        assert dialogue.pending is None

    asyncio.run(run())


def test_close_waits_for_the_graph_thread_after_caller_cancelled():
    async def run():
        running, finish = Event(), Event()
        closed = []

        class Graph:
            def close(self, call_id):
                closed.append(call_id)

        dialogue = NativeDialogue(Graph(), uuid4(), SimpleNamespace(session_id=uuid4()), uuid4(), None)

        def commit(_):
            running.set()
            if not finish.wait(2):
                raise TimeoutError

        dialogue._run = commit
        task = asyncio.create_task(dialogue.turn(SimpleNamespace(generation=1, transcript="Đi Hà Nội")))
        assert await asyncio.to_thread(running.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        cleanup = asyncio.create_task(dialogue.close())
        try:
            await asyncio.sleep(0)
            assert not cleanup.done()
            assert not closed
        finally:
            finish.set()
        await cleanup
        assert closed == [dialogue.call_id]

    asyncio.run(run())


def test_booking_ack_requires_exact_finite_playback_and_is_single_use():
    async def run():
        owner, session, call, offer = (uuid4() for _ in range(4))
        dialogue = NativeDialogue(None, call, SimpleNamespace(session_id=session), owner, None, booking_qa=True)
        turn = SimpleNamespace(turn_id=uuid4(), audio_epoch=2)
        presentation = Presentation(3, {"purpose": "BOOKING", "confirmation_request_id": str(offer)})
        dialogue._run = lambda _: (turn, VoiceReply("Bác đồng ý đặt chuyến không?", presentation),
                                   {"context_revision": 3}, 10)
        accepted = []
        dialogue._acknowledge = accepted.append
        result = await dialogue.turn(SimpleNamespace(generation=1, transcript="Tôi chọn xe máy"))
        packet = result["booking_playback"]
        body = SimpleNamespace(session_id=session, **{k: v for k, v in packet.items() if k != 'type'}, last_chunk_index=1)
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, body)
        await dialogue.booking_drain(SimpleNamespace(response_id=UUID(packet['response_id']), frames=2))
        dialogue.pending.drained_at -= .05
        with pytest.raises(GsmError):
            await dialogue.booking_ack(uuid4(), body)
        body.context_revision = 4
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, body)
        body.context_revision = 3
        await dialogue.booking_ack(owner, body)
        assert len(accepted) == 1
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, body)

    asyncio.run(run())


@pytest.mark.parametrize('before_ack', [True, False])
def test_booking_consent_turn_must_begin_after_the_browser_ack(before_ack):
    async def run():
        owner, session, call = (uuid4() for _ in range(3))
        dialogue = NativeDialogue(None, call, SimpleNamespace(session_id=session), owner, None, booking_qa=True)
        dialogue.booking_offer_returned = True
        now = time.monotonic_ns()
        dialogue.booking_ack_ns = now - 500_000_000
        prior_playback = []

        def graph_turn(_):
            prior_playback.append(dialogue.last_played)
            return SimpleNamespace(turn_id=uuid4(), audio_epoch=2), None, {"context_revision": 3}, 0

        dialogue._run = graph_turn
        onset = now - (600_000_000 if before_ack else 100_000_000)
        await dialogue.turn(SimpleNamespace(generation=2, transcript="Đồng ý đặt chuyến", speech_started_ns=onset))
        assert prior_playback == [not before_ack]
        assert dialogue.booking_ack_ns is None

    asyncio.run(run())


@pytest.mark.parametrize('timing', ['played', 'interrupted', 'speech_before_ack'])
def test_native_finite_menu_receipt_controls_next_turn(timing):
    async def run():
        owner, session, call = (uuid4() for _ in range(3))
        state = dict(audio_epoch=2, context_revision=3, consent_enabled=True,
                     interrupt_requested=False, native_graph_qa=True)
        dialogue = NativeDialogue(None, call, SimpleNamespace(session_id=session), owner,
                                  lambda *_: (state, owner), booking_qa=True)
        turn = SimpleNamespace(turn_id=uuid4(), audio_epoch=2)
        presentation = Presentation(3, {"purpose": "CANDIDATE_LIST"})
        prior_playback, accepted = [], []

        def graph_turn(_):
            prior_playback.append(dialogue.last_played)
            return turn, VoiceReply("Chọn số một hay số hai?", presentation), state, 10

        dialogue._run = graph_turn
        dialogue._acknowledge = accepted.append
        reply = await dialogue.turn(SimpleNamespace(generation=1, transcript="Đón ở Ga Hà Nội"))
        packet = reply["booking_playback"]
        assert packet is not None and packet["confirmation_request_id"] is None
        ack = SimpleNamespace(session_id=session, **{k: v for k, v in packet.items() if k != "type"},
                              last_chunk_index=1)
        response = UUID(packet["response_id"])
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)
        await dialogue.booking_drain(SimpleNamespace(response_id=response, frames=2))
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)
        dialogue.pending.drained_at -= 1
        ack.audio_epoch = 1
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)
        ack.audio_epoch = 2
        ack.last_chunk_index = 0
        with pytest.raises(GsmError):
            await dialogue.booking_ack(owner, ack)
        ack.last_chunk_index = 1
        if timing == 'interrupted':
            await dialogue.cancel_booking_readback(response)
            with pytest.raises(GsmError):
                await dialogue.booking_ack(owner, ack)
            assert not accepted
        else:
            await dialogue.booking_ack(owner, ack)
            assert len(accepted) == 1
            with pytest.raises(GsmError):
                await dialogue.booking_ack(owner, ack)

        # A real onset after ACK must be strictly later even on coarse test clocks.
        await asyncio.sleep(.001)
        onset = time.monotonic_ns() if timing != 'speech_before_ack' else time.monotonic_ns() - 1_000_000_000
        await dialogue.turn(SimpleNamespace(generation=2, transcript="Số một", speech_started_ns=onset))
        assert prior_playback == [False, timing == 'played']

    asyncio.run(run())
