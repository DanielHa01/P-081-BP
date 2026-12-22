import asyncio
from threading import Event

import numpy as np
import pytest

from src.services.livekit_worker.vietnote_decoder import PadFinalizeDecoder, load_and_warm


def test_chunkformer_preserves_250ms_onset_once_and_clears_it_at_flush(monkeypatch):
    from src.services.livekit_worker import chunkformer_decoder

    decoded = []
    monkeypatch.setattr(chunkformer_decoder, "_decode", lambda _, pcm: decoded.append(pcm) or "onset")
    decoder = chunkformer_decoder.ChunkFormerTurnDecoder(object())
    audio = np.arange(4960, dtype=np.float32)

    # 10 ms frames before Silero's onset, then differently sized active frames.
    for offset in range(0, 4640, 160):
        decoder.push(audio[offset:offset + 160], speech=False)
    decoder.push(audio[4640:4670], speech=False)
    decoder.push(audio[4670:4720], speech=True)
    decoder.push(audio[4720:], speech=True)
    assert decoder.finish(speech=True) == "onset"
    np.testing.assert_array_equal(decoded[0], audio[670:])
    assert decoder.accepted == 0

    decoder.push(audio[:160], speech=False)
    assert decoder.finish(speech=False) == ""
    decoder.push(audio[-320:], speech=True)
    assert decoder.finish(speech=True) == "onset"
    np.testing.assert_array_equal(decoded[1], audio[-320:])


def test_chunkformer_queued_frames_keep_speech_state_from_ingress():
    pytest.importorskip("livekit.agents")
    from livekit import rtc

    from src.services.livekit_worker.vietnote_stt import VietNoteSTT

    async def run():
        decoding = Event()
        release = Event()
        pushed = []

        class Decoder:
            accepted = 0

            def __init__(self, _):
                pass

            def push(self, pcm, *, speech):
                pushed.append((int(pcm[0] * 32768), speech))
                self.accepted += len(pcm)

            def finish(self, *, speech):
                if speech and not decoding.is_set():
                    decoding.set()
                    assert release.wait(timeout=3)
                self.accepted = 0
                return ""

        engine = VietNoteSTT(object(), lambda *_args, **_fields: None, turn_decoder=Decoder)

        def frame(value):
            return rtc.AudioFrame(np.full(160, value, dtype="<i2").tobytes(), 16000, 1, 160)

        async with engine.stream() as stream:
            engine.mark_speech()
            stream.push_frame(frame(10))
            stream.flush()
            assert await asyncio.to_thread(decoding.wait, 3)
            try:
                stream.push_frame(frame(20))
                stream.push_frame(frame(30))
                engine.mark_speech()
                stream.push_frame(frame(40))
                stream.flush()
            finally:
                release.set()
            stream.end_input()
            assert [item async for item in stream] == []
        assert pushed == [(10, True), (20, False), (30, False), (40, True)]

    asyncio.run(run())


def test_vietnote_flush_keeps_only_recent_preroll_in_capture_order(monkeypatch):
    pytest.importorskip("livekit.agents")
    from livekit import rtc

    from src.services.livekit_worker import vietnote_stt as adapter

    turns = []

    class CaptureDecoder:
        def __init__(self, _):
            self.accepted = 0
            self.frames = []

        def push(self, pcm):
            self.accepted += pcm.size
            self.frames.append(pcm.copy())

        def finish(self, *, speech):
            if speech:
                turns.append(np.concatenate(self.frames))
            self.accepted = 0
            self.frames.clear()
            return "synthetic test final" if speech else ""

    monkeypatch.setattr(adapter, "PadFinalizeDecoder", CaptureDecoder)

    async def run():
        engine = adapter.VietNoteSTT(object(), lambda *_args, **_fields: None)

        def send(stream, pcm):
            stream.push_frame(rtc.AudioFrame(pcm.tobytes(), 16000, 1, pcm.size))

        async with engine.stream() as stream:
            for offset in (0, 12000):
                idle = np.arange(offset, offset + 5600, dtype="<i2")
                active = np.arange(offset + 5600, offset + 5920, dtype="<i2")
                for frame in np.split(idle, 35):
                    send(stream, frame)
                engine.mark_speech()
                send(stream, active)
                stream.flush()
                event = await asyncio.wait_for(anext(stream), timeout=3)
                assert engine.take_commit(event.alternatives[0].text) == engine.speech_generation
                expected = np.concatenate((np.zeros(4000, dtype="<i2"), idle[-4000:], active)).astype(np.float32) / 32768
                np.testing.assert_array_equal(turns[-1], expected)

        assert len(turns) == 2

    asyncio.run(run())


class Stream:
    def __init__(self):
        self.chunks = []
        self.finished = False
        self.drained = False

    def accept_waveform(self, rate, pcm):
        assert rate == 16000
        self.chunks.append(pcm)

    def input_finished(self):
        self.finished = True


class Recognizer:
    def __init__(self):
        self.streams = []

    def create_stream(self):
        stream = Stream()
        self.streams.append(stream)
        return stream

    def is_ready(self, stream):
        return stream.finished and not stream.drained

    def decode_stream(self, stream):
        stream.drained = True

    def get_result(self, stream):
        return "đã đến" if stream.drained else "đã"


def test_vad_gated_flush_pads_once_and_resets_each_utterance():
    recognizer = Recognizer()
    decoder = PadFinalizeDecoder(recognizer)
    assert decoder.push(np.zeros(320, np.float32)) == "đã"
    assert decoder.finish(speech=False) == ""
    assert not recognizer.streams[0].finished
    for index in (1, 3):
        assert decoder.push(np.ones(320, np.float32)) == "đã"
        assert decoder.finish(speech=True) == "đã đến"
        assert len(recognizer.streams[index].chunks[-1]) == 10240
        assert not recognizer.streams[index].chunks[-1].any()
        assert decoder.finish(speech=True) == ""
        assert not recognizer.streams[index + 1].finished


def test_missing_or_wrong_fp32_artifact_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="decoder.onnx"):
        load_and_warm(tmp_path)
    (tmp_path / "decoder.onnx").write_bytes(b"unexpected weights")
    with pytest.raises(ValueError, match="artifact hash mismatch: decoder.onnx"):
        load_and_warm(tmp_path)


@pytest.mark.parametrize("decode_before_next_onset", [False, True])
def test_stream_drops_superseded_final_and_keeps_the_active_generation(decode_before_next_onset):
    pytest.importorskip("livekit.agents")
    from livekit import rtc
    from livekit.agents import stt

    from src.services.livekit_worker.vietnote_stt import VietNoteSTT

    async def run():
        observed = []
        first_decoded = asyncio.Event()

        def observe(event, **data):
            observed.append((event, data))
            if event == "decoded" and data["generation"] == 1:
                first_decoded.set()

        engine = VietNoteSTT(Recognizer(), observe)
        engine.mark_speech()  # A new SDK stream may be created after the VAD onset.
        async with engine.stream() as stream:
            for generation in (1, 2):
                if generation == 2:
                    engine.mark_speech()
                stream.push_frame(rtc.AudioFrame(bytes(640), 16000, 1, 320))
                stream.flush()
                if generation == 1 and decode_before_next_onset:
                    await asyncio.wait_for(first_decoded.wait(), 2)
            stream.end_input()  # SDK's duplicate flush must neither pad nor emit a final.
            events = [event async for event in stream]
        assert [e.type for e in events] == [stt.SpeechEventType.FINAL_TRANSCRIPT]
        assert engine.take_commit("đã đến") == 2
        assert engine.take_commit("đã đến") is None
        assert [(data["generation"], data["active_generation"])
                for event, data in observed if event == "stale_final_dropped"] == [(1, 2)]
        assert [(data["generation"], data["pad_samples"]) for event, data in observed if event == "flush"] == [
            (1, 10240), (2, 10240), (2, 0),
        ]

    asyncio.run(run())


def test_stream_emits_new_utterance_interim_after_previous_final():
    pytest.importorskip("livekit.agents")
    from livekit import rtc
    from livekit.agents import stt

    from src.services.livekit_worker.vietnote_stt import VietNoteSTT

    async def run():
        engine = VietNoteSTT(Recognizer(), lambda *_args, **_fields: None)
        async with engine.stream() as stream:
            for generation in (1, 2):
                engine.mark_speech()
                stream.push_frame(rtc.AudioFrame(bytes(640), 16000, 1, 320))
                interim = await asyncio.wait_for(anext(stream), 2)
                assert interim.type == stt.SpeechEventType.INTERIM_TRANSCRIPT
                stream.flush()
                final = await asyncio.wait_for(anext(stream), 2)
                assert final.type == stt.SpeechEventType.FINAL_TRANSCRIPT
                assert engine.take_commit(final.alternatives[0].text) == generation
            engine.mark_speech()
            stream.push_frame(rtc.AudioFrame(bytes(640), 16000, 1, 320))
            engine.seal()
            stream.end_input()
            assert not [event async for event in stream]
            assert engine.take_commit("đã đến") is None

    asyncio.run(run())
