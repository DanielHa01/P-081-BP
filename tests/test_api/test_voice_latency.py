"""Timing regressions using the production quote preparation and PCM sender."""

import asyncio
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from src.agents.voice_booking_graph import VoiceReply
from src.gsm import provider_http, quotes
from src.services.voice_booking import host
from src.services.voice_booking.audio import SileroStream
from src.services.voice_booking.contracts import AudioReply, SttResult
from src.services.voice_booking.voice_pcm import pcm_to_wav, wav_to_pcm


@pytest.mark.asyncio
async def test_pause_between_clauses_keeps_both_in_one_live_turn():
    def factory():
        return SileroStream(online=True, score=lambda frame: .95 if frame.max() else .05)

    voice = host.VoiceHost(Mock(), Mock(), None, None, origins=set(), detector_factory=factory)
    call = host._VoiceCall(voice, SimpleNamespace(call_id=uuid4()), SimpleNamespace(send_json=AsyncMock()))
    call.submit = Mock()
    turn_id = str(uuid4())
    first, second, quiet = b'\x00\x04' * 320, b'\x00\x06' * 320, bytes(640)
    await call.handle('client.audio.start', {'turn_id': turn_id})
    frames = [first] * 16 + [quiet] * 48 + [second] * 16 + [quiet] * 72
    for index, frame in enumerate(frames):
        await call.handle('client.audio.append', dict(
            turn_id=turn_id, chunk_index=index, pcm_s16le_base64=base64.b64encode(frame).decode(),
        ))
        if index < 80:
            assert call.submit.call_count == 0

    call.submit.assert_called_once()
    _, pcm, _, _ = call.submit.call_args.args
    assert pcm.startswith(first * 16 + quiet * 48 + second * 16)


def test_provider_connections_are_reused_without_carrying_cookies():
    requests = []
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def do_GET(self):
            requests.append((self.client_address, self.headers.get("Cookie")))
            self.send_response(200)
            self.send_header("Set-Cookie", "fixture=first; Path=/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for path in ("first", "second"):
                provider_http.private_request("GET", f"http://127.0.0.1:{server.server_port}/{path}")
        finally:
            server.shutdown()
            thread.join()
    assert len(requests) == 2 and requests[0] == requests[1] and requests[1][1] is None


@pytest.mark.asyncio
async def test_recognize_receives_an_entire_long_turn_but_rejects_more_than_a_minute(tmp_path):
    from google.cloud import speech_v2

    from src.services.voice_booking.contracts import SttError
    from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage
    from src.services.voice_booking.stt import GoogleCloudSttAdapter

    client = Mock()
    client.recognize.return_value = speech_v2.RecognizeResponse()
    usage = GoogleVoiceUsage(tmp_path / 'usage.jsonl', stt_seconds=120)
    adapter = GoogleCloudSttAdapter(GoogleVoiceSettings(project='test-project'), usage, client=client)
    audio = pcm_to_wav(bytes(40 * 32000))
    await adapter.transcribe(audio)
    with pytest.raises(SttError):
        await adapter.transcribe(pcm_to_wav(bytes(60 * 32000 + 2)))
    client.recognize.assert_called_once()
    assert client.recognize.call_args.kwargs['request'].content == audio.wav


@pytest.mark.asyncio
@pytest.mark.parametrize(('seconds', 'manual_stop'), [(40, False), (70, False), (70, True)])
async def test_continuous_speech_waits_for_silence_without_submitting_a_fragment(seconds, manual_stop):
    def factory():
        return SileroStream(online=True, score=lambda frame: .95 if frame.max() else .05)
    voice = host.VoiceHost(Mock(), Mock(), None, None, origins=set(), detector_factory=factory)
    call = host._VoiceCall(voice, SimpleNamespace(call_id=uuid4()), SimpleNamespace(send_json=AsyncMock()))
    call.submit = Mock()
    tid = str(uuid4())
    await call.handle('client.audio.start', {'turn_id': tid})
    call.receipt = (tid, 0)
    frame = bytes([0, 4]) * 320
    encoded = base64.b64encode(frame).decode()
    quiet = base64.b64encode(bytes(640)).decode()
    peak = 0
    for index in range(seconds * 50):
        await call.handle('client.audio.append', dict(turn_id=tid, chunk_index=index, pcm_s16le_base64=encoded))
        peak = max(peak, call.capture.buffered_bytes)
    call.submit.assert_not_called()
    assert call.capture.active_turn_id == tid
    assert peak <= 60 * 32000
    if manual_stop:
        await call.handle('client.audio.commit', dict(turn_id=tid, last_chunk_index=seconds * 50 - 1))
    else:
        for index in range(seconds * 50, seconds * 50 + 72):
            await call.handle('client.audio.append', dict(turn_id=tid, chunk_index=index, pcm_s16le_base64=quiet))
    if seconds == 40:
        call.submit.assert_called_once()
        _, pcm, _, heard = call.submit.call_args.args
        assert pcm.startswith(frame * (seconds * 50)) and heard
    else:
        call.submit.assert_not_called()
        assert call.receipt is None
        assert call.ws.send_json.await_args.args[0]['payload']['code'] == 'REPEAT_UTTERANCE'


def test_independent_live_routes_can_complete_in_either_order(monkeypatch):
    db = Mock()
    db.execute.return_value.fetchall.return_value = [{"travel_mode": m} for m in ("DRIVE", "TWO_WHEELER")]
    route = {
        "confirmed": True,
        "confirmed_context_revision": 1,
        "pickup": {"location": {"lat": 21.025, "lng": 105.841}},  # Ga Hà Nội
        "dropoff": {"location": {"lat": 21.028, "lng": 105.852}},  # Hồ Hoàn Kiếm
    }
    call = {"status": "ACTIVE", "audio_epoch": 0, "context_revision": 1, "voice_mode": "LIVE",
            "state_snapshot": {"route": route, "current_quote_id": None}}
    monkeypatch.setattr(quotes, "_editable", lambda *args, **kwargs: call)
    second_started = Event()

    def route_provider(pickup, dropoff, mode, travel_mode):
        if travel_mode == "DRIVE":
            assert second_started.wait(2), "car routing blocked motorcycle routing"
        else:
            second_started.set()
        return travel_mode

    monkeypatch.setattr(quotes.providers, "route", route_provider)
    result = quotes.prepare(db, {}, uuid4(), {"expected_current_quote_id": None}, "quote", trusted_voice=True)
    assert result.routes == {"DRIVE": "DRIVE", "TWO_WHEELER": "TWO_WHEELER"}


@pytest.mark.asyncio
async def test_tts_prefetch_survives_a_scheduler_stall_without_delaying_first_sound(monkeypatch):
    clock = 0.0
    stalled = False
    arrivals = []

    async def sleep(delay):
        nonlocal clock, stalled
        clock += delay
        if clock >= 0.3 and not stalled:
            clock += 0.32
            stalled = True

    async def send(suffix, **kwargs):
        if suffix == "audio.chunk":
            arrivals.append(clock)
        return True

    tts = Mock(synthesize=AsyncMock(return_value=AudioReply(pcm_to_wav(bytes(640 * 90)).wav)))
    call = host._VoiceCall(host.VoiceHost(Mock(), Mock(), None, tts, origins=set()),
                           SimpleNamespace(call_id=uuid4()), None)
    call.send = send
    response = host._Response(uuid4(), 0, VoiceReply("Xin chào."))
    call.response = response
    monkeypatch.setattr(host, "time", SimpleNamespace(perf_counter=lambda: clock))
    monkeypatch.setattr(asyncio, "sleep", sleep)
    await call.play(response)
    assert stalled and len(arrivals) == 90 and arrivals[0] == 0
    # The browser already schedules the first sample 100 ms after receiving it.
    late = max(arrival - (0.1 + index * 0.02) for index, arrival in enumerate(arrivals))
    assert late <= 0, f"audio underrun of {late * 1000:.0f} ms"
    assert sum(arrival == 0 for arrival in arrivals) < 50


@pytest.mark.asyncio
@pytest.mark.parametrize("recovery", ["continuous", "fresh", "later_presentation"])
async def test_speech_after_a_false_endpoint_reaches_only_an_uninterrupted_capture(recovery):
    listening = asyncio.Event()
    finish = asyncio.Event()
    clips = []

    async def recognize(audio):
        clips.append(wav_to_pcm(audio.wav))
        if len(clips) == 1:
            listening.set()
            await finish.wait()
        return SttResult("", "vi", 1, 0, "fixture", "fixture")

    def factory():
        return SileroStream(online=True, score=lambda frame: 1.0 if frame.max() > 0.01 else 0.0)

    voice = host.VoiceHost(Mock(), Mock(), Mock(transcribe=recognize), None, origins=set(), detector_factory=factory)
    call = host._VoiceCall(voice, SimpleNamespace(call_id=uuid4()), SimpleNamespace(send_json=AsyncMock()))
    first, second = str(uuid4()), str(uuid4())

    async def append(tid, index, frame):
        await call.handle("client.audio.append", {"turn_id": tid, "chunk_index": index,
                          "pcm_s16le_base64": base64.b64encode(frame).decode()})

    await call.handle("client.audio.start", {"turn_id": first})
    index = 0
    while not call.awaiting_final and index < 100:
        await append(first, index, (b"\x00\x04" * 320) if index < 10 else bytes(640))
        index += 1
    await asyncio.wait_for(listening.wait(), 1)
    continuation = b"\x00\x06" * 320
    for i in range(index, index + 20):
        await append(first, i, continuation)
    finish.set()
    await asyncio.gather(*call.tasks)
    assert any(inv.args[0]["type"] == "server.input.retry" for inv in call.ws.send_json.await_args_list)
    start = {"turn_id": second}
    if recovery != "fresh":
        start["continuation_of"] = first
    await call.handle("client.audio.start", start)
    for i in range(12):
        await append(second, i, b"\x00\x08" * 320)
    if recovery == "later_presentation":
        # A presentation completing after the captured prefix cannot authorize this turn.
        call.receipt = (None, 0)
        call.submit = Mock(wraps=call.submit)
    await call.handle("client.audio.commit", {"turn_id": second, "last_chunk_index": 11})
    await asyncio.gather(*call.tasks)
    assert len(clips) == 2
    assert (continuation * 20 in clips[1]) == (recovery != "fresh")
    if recovery == "later_presentation":
        assert call.submit.call_args.args[3] is False
