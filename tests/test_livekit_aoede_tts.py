import asyncio

import pytest

from src.services.voice_booking.contracts import AudioReply, ServiceError
from src.services.voice_booking.voice_pcm import pcm_to_wav


def test_aoede_stream_emits_before_provider_finishes_and_closes_on_cancellation():
    pytest.importorskip("livekit.agents")
    from src.services.livekit_worker.aoede_tts import AoedeTTS

    async def run():
        continue_stream = asyncio.Event()
        closed = []

        class Provider:
            streaming_enabled = True

            async def stream_pcm(self, text):
                assert text == "Xin chào"
                try:
                    yield b"\x01\x00" * 640
                    await continue_stream.wait()
                    yield b"\x02\x00" * 640
                finally:
                    closed.append(text)

        events = []
        adapter = AoedeTTS(Provider(), lambda event, **fields: events.append(event))
        async with adapter.stream() as stream:
            stream.push_text("Xin ")
            stream.push_text("chào")
            stream.end_input()
            first = await asyncio.wait_for(anext(stream), timeout=2)
            assert first.frame.sample_rate == 16000
            assert bytes(first.frame.data.cast("B")) == b"\x01\x00" * first.frame.samples_per_channel
            assert not closed
            assert "tts_synthesis_done" not in events
        assert closed == ["Xin chào"]
        assert "tts_cancelled" in events
        assert "tts_synthesis_done" not in events

    asyncio.run(run())


def test_aoede_unary_respects_existing_provider_mode():
    pytest.importorskip("livekit.agents")
    from src.services.livekit_worker.aoede_tts import AoedeTTS

    async def run():
        class Provider:
            streaming_enabled = False

            async def synthesize(self, text):
                assert text == "Xin chào"
                return AudioReply(pcm_to_wav(b"\x20\x00" * 320).wav)

        adapter = AoedeTTS(Provider(), lambda event, **fields: None)
        assert not adapter.capabilities.streaming
        async with adapter.synthesize("Xin chào") as stream:
            frames = [part.frame async for part in stream]
        assert b"".join(bytes(frame.data.cast("B")) for frame in frames) == b"\x20\x00" * 320

    asyncio.run(run())


def test_empty_aoede_stream_finishes_without_synthesis():
    pytest.importorskip("livekit.agents")
    from src.services.livekit_worker.aoede_tts import AoedeTTS

    async def run():
        class Provider:
            streaming_enabled = True

        adapter = AoedeTTS(Provider(), lambda event, **fields: pytest.fail(event))
        async with adapter.stream() as stream:
            stream.end_input()
            assert [part async for part in stream] == []

    asyncio.run(run())


def test_aoede_partial_failure_cannot_replay_or_feed_the_next_response():
    pytest.importorskip("livekit.agents")
    from livekit.agents import APIError

    from src.services.livekit_worker.aoede_tts import AoedeTTS

    async def run():
        fail = asyncio.Event()
        requests = []

        class Provider:
            streaming_enabled = True

            async def stream_pcm(self, text):
                requests.append(text)
                if text == "Thứ nhất":
                    yield b"\x01\x00" * 640
                    await fail.wait()
                    raise ServiceError("TTS", "timeout", outcome_unknown=True)
                yield b"\x02\x00" * 640

        adapter = AoedeTTS(Provider(), lambda event, **fields: None)
        async with adapter.stream() as stream:
            stream.push_text("Thứ nhất")
            stream.end_input()
            await asyncio.wait_for(anext(stream), timeout=2)
            fail.set()
            with pytest.raises(APIError, match="Aoede TTS: timeout"):
                async for _ in stream:
                    pass
        async with adapter.stream() as stream:
            stream.push_text("Thứ hai")
            stream.end_input()
            received = b"".join([bytes(item.frame.data.cast("B")) async for item in stream])
        assert received == b"\x02\x00" * 640
        assert requests == ["Thứ nhất", "Thứ hai"]

    asyncio.run(run())
